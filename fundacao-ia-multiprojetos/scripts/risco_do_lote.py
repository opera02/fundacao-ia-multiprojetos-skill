#!/usr/bin/env python3
"""Risco do lote: a classe (Baixo, Médio ou Alto) pelo pior arquivo do diff e quantos revisores abrir.

  python risco_do_lote.py --repositorio PASTA --base REF [--head REF] [--muda-limite]

[Decisão 1.7.12, E2] Lê `git diff --name-status base head` e dá a cada arquivo uma classe só pelo caminho (e pelo
estado: teste novo ou existente). O pior arquivo decide; os que o definem saem na resposta, com o motivo. Imprime JSON:
`classe`, `arquivos_que_definem`, `motivos`, `revisores` (quantos, modelo, esforço, foco em segurança),
`rodadas_maximas`, `por_classe` e `arquivos_mudados`. A tabela de quantos revisores vale para a revisão de lote de
`assets/templates/REVISAO-LOTE.md`.

Honestidade: não lê o conteúdo dos arquivos. Código que não está na lista de Alto é Médio mesmo quando só lê (a regra
de Baixo para script só de leitura é do coordenador, à mão); texto que muda comando do titular, permissão ou limite
declarado só sobe para Alto pelos dois arquivos que declaram limite ou pela opção `--muda-limite`. Teste existente que
mudou é Médio, e Alto se o nome citar uma área Alta (hook, host, segurança, segredo, cifra, cópia, trava, porteiro,
isolamento e as de `RADICAIS_DE_TESTE_ALTO`); teste existente apagado é sempre Alto; o diff não diz qual asserção mudou.
Só `test_*.py` novo é Baixo, e só fora de `assets/hooks/` e `assets/host/`; apoio de teste e shell seguem a regra do código.
O caminho vale com ou sem o prefixo `fundacao-ia-multiprojetos/`, e sem distinguir maiúscula de minúscula.
[Leva C, METODO-2] Só texto de lista fechada (`TEXTO`: .md, .txt; no kit, só .md) é Baixo. `.json`, `.jsonl` e `.csv` são
Médio: o manifesto de plugin, o `.mcp.json` e o `hooks.json` declaram comando que roda no host.
Arquivo sem extensão, `.pyw`, `.pyc`, `.pth`, `.pyd`, `.exe`, `.dll` e extensão que o script não conhece são Médio (o
Python os importa ou rodam); `.psm1`, `.psd1` e `.vbs`, como o `.ps1`, são Alto; `entrega/dist/` e o pacote (`.zip`,
`.skill`, `.whl`) são Alto; troca de tipo (`T`) nunca é Baixo. Quem acrescenta uma extensão de texto à lista decide, à mão.
`ferramentas-liberacao/` não está em repositório Git: este script não tem diff para medir um lote só dessa pasta, que é
Alto, à mão (a pasta também é Alto pelo caminho, se um dia o diff a incluir).
Só lê: roda `git diff` e `git rev-parse` com argumentos fixos, sem shell (a mesma chamada de `chamadores_abertos.py`),
não grava no repositório e não usa rede. Códigos: 0 classe calculada; 2 recusado (base ou head que não é commit, diff
vazio, pasta fora da regra da sessão de projeto, uso incorreto).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
BAIXO, MEDIO, ALTO = "Baixo", "Médio", "Alto"
ORDEM = {BAIXO: 0, MEDIO: 1, ALTO: 2}
REVISORES = {
    BAIXO: {"quantidade": 1, "modelo": "Sonnet", "esforco": "alto", "foco_seguranca": False},
    MEDIO: {"quantidade": 2, "modelo": "Opus", "esforco": "alto", "foco_seguranca": False},
    ALTO: {"quantidade": 2, "modelo": "Opus", "esforco": "alto", "foco_seguranca": True},
}
RODADAS_MAXIMAS = 2
PREFIXO_DA_SKILL = "fundacao-ia-multiprojetos/"
NA_RAIZ = (("ferramentas-liberacao/", "ferramenta de liberação"), (".github/", "CI e fluxos do repositório"))
DA_SKILL = (("assets/hooks/", "hook"), ("assets/host/", "preparo, perfil, lançador ou jaula do host"))
SCRIPTS_ALTO = frozenset({
    "scripts/verificar_revisao_seguranca.py", "scripts/regras_de_segredo.py", "scripts/plugin_candidato.py",
    "scripts/ensaio_isolamento_wsl.py", "scripts/navegador.py", "scripts/pedido_jaula.py",
    "scripts/execucao_isolada.py", "scripts/perfil_execucao.py", "scripts/segredos.py",
    "scripts/atualizar_fundacao.py", "scripts/leitura_conferida.py", "scripts/modelo_roteirizado.py",
    "scripts/copia_segura.py"})
# Em minúsculas: o caminho é comparado com casefold.
TEXTOS_DE_LIMITE = frozenset({"references/seguranca-isolamento.md", "assets/templates/agents-raiz.md"})
NUCLEO_DO_KIT = "assets/fundacao-kit/fundacao/"
NUCLEO_ALTO = frozenset({
    "auth", "ids", "paths", "projects", "db", "trava_banco", "registro_protegido", "livro_assinado", "comando_titular",
    "titular_copia", "ancora_copia", "cifra_copia", "copia_cifrada", "decifra_copia", "regras_da_copia", "git_na_copia",
    "backup_cifrado", "politica_cifra", "canario", "wsl_estado", "leia_me_cifrada", "backup"})
KIT_ALTO = frozenset({NUCLEO_DO_KIT + "porteiro_cliente.py", NUCLEO_DO_KIT + "mcp_servidor.py"})
# `.psm1`, `.psd1` e `.vbs` são da família do `.ps1`: o titular pode rodá-los com permissão elevada.
SHELL = frozenset({".ps1", ".sh", ".bat", ".cmd", ".psm1", ".psd1", ".vbs"})
CODIGO = frozenset({".py", ".js", ".mjs", ".cjs", ".ts", ".sql"}) | SHELL
# [Leva C, METODO-2] Só estas extensões são texto que o Python e o shell não rodam: Baixo, e só fora do kit (no kit,
# só `.md`), como manda o consolidado. O resto não é "sem código": `.pyw` e `.pyc` o Python importa, `.pth`, `.pyd`,
# `.exe`, `.dll`, o arquivo sem extensão e o desconhecido (`.toml`, `.lock`, `.html`, `.patch`) podem rodar ou mudar o
# que roda, e o pacote leva código.
TEXTO = frozenset({".md", ".txt"})
PACOTE = frozenset({".zip", ".skill", ".whl", ".egg", ".pyz", ".pyzw"})
# Teste existente que muda ou some é Alto quando o nome cita uma área Alta: uma palavra do nome que começa por um destes
# radicais (ou, nos curtos, é igual a ele). O nome vem dos arquivos Alto acima e das áreas do desenho (hook, host, cifra,
# cópia, segredo, trava, âncora, abertura, decisão); o diff por nome não diz qual asserção afrouxou.
RADICAIS_DE_TESTE_ALTO = (
    "hook", "host", "seguranca", "isolamento", "jaula", "identidade", "porteiro", "segredo", "fronteira", "canario",
    "cifr", "copia", "trava", "titular", "auth", "navegador", "plugin", "perfil", "execucao", "pedido", "aberturas",
    "decisoes", "ancora", "wsl", "atualizar", "ensaio", "registro", "livro", "backup")
PALAVRAS_CURTAS_ALTO = frozenset({"db", "ids", "paths", "projects"})
# Apoio que todos os testes importam: mudar ou apagar um deles pode calar muitas verificações de uma vez, e o diff por
# nome não diz quais. Apoio novo (status A) segue a regra do código.
APOIO_DE_TESTE = frozenset({"scripts/tests/apoio.py", "assets/fundacao-kit/tests/helpers.py"})


def _carregar(nome: str):
    """Um script ao lado deste, pelo caminho (sem mexer no `sys.path`)."""
    spec = importlib.util.spec_from_file_location(f"_risco_do_lote_{nome}", AQUI / f"{nome}.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


CA = _carregar("chamadores_abertos")  # a chamada do git sem shell, a validação de ref e a regra da sessão de projeto
Recusado = CA.Recusado


def _de_area_alta(radical_do_teste: str) -> bool:
    """O nome do teste (sem `test_` e sem a extensão) cita uma área Alta: ver `RADICAIS_DE_TESTE_ALTO`."""
    palavras = radical_do_teste.lower().split("_")
    return any(p in PALAVRAS_CURTAS_ALTO or p.startswith(RADICAIS_DE_TESTE_ALTO) for p in palavras)


def classificar(caminho: str, status: str = "M") -> tuple[str, str]:
    """(classe, motivo) de um arquivo do diff; `status` é a letra do git (A, M, D, T).

    Troca de tipo (`T`: o arquivo virou ligação, ou o contrário) nunca é Baixo: o diff não mostra o conteúdo que passa a valer."""
    classe, motivo = _classe_do_caminho(caminho, status)
    if status == "T" and classe == BAIXO:
        return MEDIO, "troca de tipo do arquivo (ligação por arquivo, ou o contrário): o diff não mostra o que passa a valer"
    return classe, motivo


def _classe_do_caminho(caminho: str, status: str) -> tuple[str, str]:
    rel = caminho.replace("\\", "/").casefold()  # a área não depende da caixa (`ASSETS/HOOKS/` é `assets/hooks/`)
    rel = rel[len(PREFIXO_DA_SKILL):] if rel.startswith(PREFIXO_DA_SKILL) else rel
    nome = rel.rsplit("/", 1)[-1]
    ext = os.path.splitext(nome)[1]
    for prefixo, motivo in NA_RAIZ + DA_SKILL:  # a área vale antes do teste: `assets/hooks/test_x.py` vai para o host
        if rel.startswith(prefixo):
            return ALTO, motivo
    if rel.startswith("entrega/dist/") or ext in PACOTE:
        return ALTO, "pacote da liberação ou arquivo compactado: leva código que o diff não mostra"
    if ext == ".py" and nome.startswith("test_"):  # só `test_*.py`; apoio de teste e shell seguem a regra do código
        if status == "A":
            return BAIXO, "teste novo"
        if status == "D":
            return ALTO, "teste existente apagado: sumiu uma verificação e o diff não diz qual"
        if _de_area_alta(nome[len("test_"):-len(ext)]):
            return ALTO, "teste existente mudado, de área Alta (guarda, segredo, cifra, cópia, host): o diff não diz o quê"
        return MEDIO, "teste existente mudado: o diff não diz se uma asserção afrouxou"
    if rel in APOIO_DE_TESTE and status != "A":
        return ALTO, "apoio que todos os testes importam, mudado ou apagado: pode calar muitas verificações de uma vez"
    if rel in SCRIPTS_ALTO or rel in KIT_ALTO:
        return ALTO, "script de segurança, de jaula ou da cadeia de liberação, ou porta de entrada do kit"
    if rel in TEXTOS_DE_LIMITE:
        return ALTO, "texto que declara limite ou comando do titular"
    if rel.startswith(NUCLEO_DO_KIT + "core/") and ext == ".py":
        radical = nome[:-3]
        if radical in NUCLEO_ALTO or radical.startswith(("aberturas", "decisoes")):
            return ALTO, "núcleo do kit (identidade, banco, trava, cópia, cifra, âncora, decisão ou abertura)"
    if ext in SHELL:
        return ALTO, "script de shell ou de preparo, que o titular pode rodar com permissão elevada"
    if rel.startswith("assets/fundacao-kit/") and ext != ".md":
        return MEDIO, "código ou dado do kit: o script não lê o conteúdo e supõe que grava ou roda processo"
    if ext in CODIGO:
        return MEDIO, "script ou código fora do kit (scripts, entrega, apoio de teste): supõe que grava ou roda processo"
    if ext in TEXTO:
        return BAIXO, "texto ou modelo (md, txt)"
    return MEDIO, ("arquivo que o script não conhece como texto (sem extensão, .pyw, .pyc, .pth, .toml, .lock...): pode ser "
                   "importado, rodar ou mudar o que roda")


def _nome_de_ref(ref: str, opcao: str) -> None:
    """Recusa, sem rodar comando nenhum, o que não tem forma de nome de ramo, etiqueta ou commit."""
    if not CA.REFERENCIA.fullmatch(ref or ""):
        raise Recusado(f"{opcao} {ref!r}: nome de ramo, etiqueta ou commit (letras, números e . _ / ~ ^ @ {{ }} -)")


def _commit(pasta: Path, ref: str, opcao: str) -> str:
    r = CA._git(pasta, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    if r.returncode != 0:
        raise Recusado(f"{opcao} {ref}: não é um commit deste repositório")
    return CA._texto(r).strip()


def risco(repositorio, base: str, head: str = "HEAD", muda_limite: bool = False) -> dict:
    """A classe do lote entre `base` e `head`, os arquivos que a definem e os revisores."""
    _nome_de_ref(base, "--base")  # as duas refs são validadas antes de qualquer comando
    _nome_de_ref(head, "--head")
    pasta = CA._pasta_de_repositorio(repositorio)
    sha_base, sha_head = _commit(pasta, base, "--base"), _commit(pasta, head, "--head")
    r = CA._git(pasta, "diff", "--name-status", "--no-renames", "--no-ext-diff", "--no-textconv", "-z",
                sha_base, sha_head, "--")
    if r.returncode != 0:
        raise Recusado("git diff falhou")
    campos = CA._texto(r).split("\0")
    mudados = [(campos[i + 1], campos[i][:1]) for i in range(0, len(campos) - 1, 2) if campos[i + 1]]
    if not mudados:
        raise Recusado(f"nenhum arquivo mudou entre {base} e {head}: não há lote para revisar")
    classes = {c: classificar(c, s) for c, s in mudados}
    if muda_limite:  # o texto sobe a Alto; o código e o teste ficam como a regra de caminho os deu
        classes = {c: (ALTO, "o coordenador declarou que o diff muda comando do titular, permissão ou limite declarado")
                   if v[0] == BAIXO else v for c, v in classes.items()}
    pior = max((v[0] for v in classes.values()), key=ORDEM.get)
    definem = [c for c, v in classes.items() if v[0] == pior]
    por_classe = {k: sum(1 for v in classes.values() if v[0] == k) for k in ORDEM}
    return {"base": sha_base, "head": sha_head, "classe": pior, "arquivos_que_definem": definem[:50],
            "mais_arquivos_que_definem": max(0, len(definem) - 50),
            "motivos": {c: classes[c][1] for c in definem[:50]}, "revisores": dict(REVISORES[pior]),
            "rodadas_maximas": RODADAS_MAXIMAS, "por_classe": por_classe, "arquivos_mudados": len(mudados)}


def main(argv: list | None = None) -> int:
    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding="utf-8", newline="\n")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="Classe de risco do lote pelo pior arquivo do diff (só lê).")
    ap.add_argument("--repositorio", required=True, help="pasta do repositório Git")
    ap.add_argument("--base", required=True, help="commit, ramo ou etiqueta de onde o lote partiu")
    ap.add_argument("--head", default="HEAD", help="commit do lote (padrão HEAD)")
    ap.add_argument("--muda-limite", action="store_true",
                    help="o diff muda comando do titular, permissão ou limite declarado: sobe um lote só de texto a Alto")
    try:
        args = ap.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    try:
        res = risco(args.repositorio, args.base, args.head, args.muda_limite)
    except Recusado as exc:
        print(f"risco_do_lote: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
