"""O alias do `.git/config` que roda programa (revisão de segurança da 1.7.10, KIT-F3, resíduo; 1.7.12, B14).

Um alias sem `!` ainda chama um subcomando do git, e alguns subcomandos rodam o programa que o alias manda: `rebase
--exec`, `difftool --extcmd`, `submodule foreach`, `bisect run`, `filter-branch`. A regra é por lista de PERMITIDOS, não
de proibidos (uma lista de proibidos esquece um subcomando e deixa o programa voltar na restauração): só entra na cópia
o alias cujo primeiro subcomando está em LEITURA. O que não está na lista fica fora e volta sem o alias; o titular o
refaz, se quiser. Um alias que chama outro alias também sai (o outro é conferido à parte).

`motivo_do_alias` é copiada em scripts/git_projeto.py (o kit não importa os scripts da skill e eles não importam o kit):
scripts/tests/test_regras_da_copia_iguais.py confere que as duas dão o mesmo resultado.
"""

from __future__ import annotations

# Subcomandos que só leem o repositório, salvo a opção --output (abaixo). Ficam de fora branch, tag e checkout (gravam
# ou abrem editor), grep (-O abre um programa), reflog, whatchanged e todo o resto: a lista é curta de propósito.
LEITURA = frozenset({"status", "log", "diff", "show", "shortlog", "describe", "blame", "ls-files", "ls-tree",
                     "rev-parse", "rev-list", "name-rev", "cat-file", "for-each-ref", "show-ref", "diff-tree"})
# Opções que mandam o git rodar um programa ou GRAVAR um arquivo, mesmo num subcomando da lista. Levantamento da 1.7.12
# (git 2.56.0.windows.2: `git <sub> -h` dos 16 e ensaio com o git real): a única opção que grava arquivo nos 16 é
# --output (log, show, diff, diff-tree, rev-list, shortlog e blame; `--outp` e as outras abreviações o git recusa),
# e com --format o conteúdo é livre: dá para reescrever o .git/config ou criar um gancho. --ext-diff, --textconv e
# --show-signature só rodam programa que o config já traz (barrado à parte); as de programa do grep não estão na lista.
# A regra vale para TODA palavra depois do subcomando, antes ou depois do `--` (rodada 3: no blame, `-- arquivo.txt
# --output=x` ainda grava; não se tenta adivinhar onde cada subcomando para de ler opções). Formas curtas: nenhum dos
# 16 tem (grep -O, rebase -x e difftool -x estão fora da lista; se a lista crescer, acrescente-as aqui).
# --help (r3-r1-1): `<sub> --help` vira `git help <sub>`, que roda o visualizador do config (navegador, man,
# man.<x>.cmd); --help-all só imprime o uso (ensaio com o git real). Recusa em qualquer posição, como as outras.
OPCOES_QUE_RODAM = ("--exec", "--extcmd", "--open-files-in-pager", "--upload-pack", "--receive-pack", "--output",
                    "--help")


def _opcao_que_roda(palavra: str) -> bool:
    """Uma das OPCOES_QUE_RODAM, inteira ou abreviada (qualquer começo dela, como o git aceita), com ou sem `=valor`
    (o valor na palavra seguinte também conta: a palavra é a opção inteira), em qualquer caixa."""
    nome = palavra.split("=", 1)[0].lower()
    return len(nome) > 2 and nome.startswith("--") and any(o.startswith(nome) for o in OPCOES_QUE_RODAM)


def _palavras(texto: str) -> list[str] | None:
    """As palavras do alias como o split_cmdline do git: só espaço, tab, \\n e \\r separam (\\v e \\f não); aspas simples
    ou duplas; a barra invertida tira o sentido do próximo caractere, menos dentro de aspas simples (lá é literal).
    None com aspas abertas ou barra no fim (o git recusa o alias)."""
    palavras, atual, aspa, barra = [], None, "", False
    for c in texto:
        if barra:
            atual, barra = (atual or "") + c, False
        elif c == "\\" and aspa != "'":
            barra = True
        elif aspa:
            if c == aspa:
                aspa = ""
            else:
                atual = (atual or "") + c
        elif c in "\"'":
            aspa, atual = c, atual or ""
        elif c in " \t\n\r":
            if atual is not None:
                palavras.append(atual)
            atual = None
        else:
            atual = (atual or "") + c
    if aspa or barra:
        return None
    return palavras + ([] if atual is None else [atual])


def motivo_do_alias(texto: str) -> str | None:
    """Por que o alias (o valor, sem os espaços das pontas) roda programa ou não é de leitura; None se entra na cópia."""
    if texto.startswith("!"):
        return "alias com ! roda comando do shell"
    if texto.lstrip("\"'\\").startswith("-"):  # o git trata -c, --exec-path... como no comando
        return "alias com opção global do git (-c, --config-env, --exec-path) roda programa"
    palavras = _palavras(texto)
    if palavras is None:
        return "alias com aspas abertas ou barra no fim: o git não o lê"
    if not palavras:
        return None
    if palavras[0] not in LEITURA:
        return "alias com subcomando fora da lista de leitura (rebase --exec, difftool --extcmd, submodule foreach, " \
               "bisect run e outros rodam programa)"
    if any(_opcao_que_roda(p) for p in palavras[1:]):  # em qualquer posição, antes ou depois do `--`
        return "alias com opção que roda programa ou grava arquivo (--exec, --extcmd, --open-files-in-pager, --output, " \
               "--help)"
    return None
