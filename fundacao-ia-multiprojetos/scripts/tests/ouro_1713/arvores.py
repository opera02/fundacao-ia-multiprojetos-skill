"""Árvores e normalização do ouro da 1.7.13 (compatibilidade do `instrucoes_aninhadas.py`).

Este módulo é dado de teste: o gerador do ouro (`gerar-ouro-1713.py`, fora da skill) e o teste de compatibilidade
(`test_instrucoes_aninhadas_1713_ligacoes.py`) o importam pelo caminho e montam, com o mesmo código, as mesmas árvores.
O ouro são as saídas de referência da cabeça `3e49dbb`, geradas e não escritas à mão; ele vale só para árvores sem a
forma em que o passo 1b da versão muda o resultado de `classificar` (uma `.claude` debaixo de uma `.codex`): nenhuma
árvore montada aqui tem essa forma, e `claude_sob_codex` a procura para o gerador e para o teste recusarem.

Tudo é fictício e neutro (ensaio, exemplo). Os arquivos são gravados em bytes, com LF, para o conteúdo e o SHA-256
serem os mesmos em qualquer sistema.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

SKILL_MD = "---\nname: {}\ndescription: ensaio\n---\ncorpo\n"
AGENTE_MD = "---\nname: {}\ndescription: ensaio\ntools: Read\n---\ncorpo\n"

# Os casos do ouro, na ordem do catálogo. Cada sistema grava `<caso>.<sistema>.<extensão>`; o caso das ligações só
# existe no Linux (o Windows de hoje não cria link simbólico nos testes e a junção tem teste à parte).
CASOS = ("portatil_listar", "portatil_conferir_puladas", "host_do_windows", "clone", "linha_de_comando",
         "com_ligacoes")
SO_LINUX = ("com_ligacoes",)
SISTEMAS = ("windows", "linux")


def nome_do_arquivo(caso: str, sistema: str) -> str:
    """O nome do arquivo de ouro: o texto bruto da linha de comando é `.txt`; os outros, `.json`."""
    return f"{caso}.{sistema}.{'txt' if caso == 'linha_de_comando' else 'json'}"


def casos_do_sistema(sistema: str) -> tuple:
    return tuple(c for c in CASOS if sistema == "linux" or c not in SO_LINUX)


def escrever(raiz: Path, rel: str, texto: str | bytes = "x\n") -> Path:
    """Grava o arquivo em bytes (sem a tradução de fim de linha do Windows)."""
    p = Path(raiz) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(texto if isinstance(texto, bytes) else texto.encode("utf-8"))
    return p


def preparar_base(base: Path) -> Path:
    """A forma do arquivo de ligações da suíte: `<base>/fundacao/projects/p`, a pasta do projeto. Devolve a raiz."""
    raiz = Path(base) / "fundacao" / "projects" / "p"
    raiz.mkdir(parents=True)
    return raiz


def montar_portatil(raiz: Path) -> None:
    """A árvore portátil, sem ligação: instruções, `.claude` com skills e agentes de nomes válidos, sem nome, fora do
    padrão e incertos, `.codex`, `.mcp.json`, `node_modules` com agente e skill, `.venv`, `venv` e a `.git`, a da
    raiz e a aninhada."""
    e = lambda rel, texto="x\n": escrever(raiz, rel, texto)  # noqa: E731
    e("CLAUDE.md", "instrucoes do ensaio\n")
    e("AGENTS.md", "instrucoes do ensaio\n")
    e("docs/CLAUDE.local.md")
    e("docs/Agents.md")
    e("sub/CLAUDE.md")
    e("sub/.mcp.json", "{}\n")
    e(".mcp.json", "{}\n")
    e("lib/modulo.py", "x = 1\n")
    e(".claude/settings.json", "{}\n")
    e(".claude/settings.local.json", "{}\n")
    e(".claude/commands/ensaio.md")
    e(".claude/rules/regra.md")
    e(".claude/skills/ensaio/SKILL.md", SKILL_MD.format("ensaio"))
    e(".claude/skills/exemplo/SKILL.md", "---\ndescription: ensaio\n---\ncorpo\n")
    e(".claude/skills/fora-do-padrao/SKILL.md", SKILL_MD.format("ensaio com espaco"))
    e(".claude/skills/venv/SKILL.md", SKILL_MD.format("exemplo-venv"))
    e(".claude/skills/incerta/SKILL.md", b"\xef\xbb\xbf" + SKILL_MD.format("incerta").encode("utf-8"))
    e(".claude/agents/revisor.md", AGENTE_MD.format("revisor"))
    e(".claude/agents/sem-nome.md", "corpo\n")
    e(".claude/agents/incerto.md", "---\nname: exemplo # comentario\ndescription: ensaio\n---\ncorpo\n")
    e(".codex/config.toml", "# ensaio\n")
    e(".codex/prompts/p.md")
    e("node_modules/pacote/index.js", "module.exports = 1\n")
    e("node_modules/pacote/CLAUDE.md", "instrucoes do pacote\n")
    e("node_modules/pacote/.claude/agents/exemplo.md", AGENTE_MD.format("exemplo-pacote"))
    e("node_modules/pacote/.claude/skills/pacote/SKILL.md", SKILL_MD.format("pacote"))
    e(".venv/bin/ativar", "# ensaio\n")
    e("venv/lib/AGENTS.md")
    e(".git/HEAD", "ref: refs/heads/principal\n")
    e(".git/CLAUDE.md", "instrucoes dentro da .git\n")
    e("sub/.git/HEAD", "ref: refs/heads/principal\n")
    e("sub/.git/CLAUDE.md", "instrucoes dentro da .git aninhada\n")


def montar_dos_tetos(raiz: Path) -> None:
    """A árvore de 12 entradas do teste dos tetos (A06): 6 na raiz, 2 em `sub`, 2 em `node_modules` e 2 em
    `node_modules/m`. A pasta `node_modules` só é aberta com `conferir_puladas`."""
    for rel in ("CLAUDE.md", "a.txt", "b.txt", "c.txt", "sub/d.txt", "sub/e.txt", "node_modules/x.js",
                "node_modules/m/y.js", "node_modules/m/z.js"):
        escrever(raiz, rel)


def _ligar(raiz: Path, rel: str, alvo: str, pasta: bool = False) -> None:
    p = Path(raiz) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    os.symlink(alvo, p, target_is_directory=pasta)


def montar_com_ligacoes(raiz: Path) -> None:
    """Só onde o sistema cria link simbólico (Linux). Ligações de dentro de `node_modules` e `.venv` (as de alvo da
    mesma pasta e a de arquivo do sistema que a conferência aceita; as que ela deixa como lacuna, por alvo ou por nome)
    e as de fora das pastas conferidas (para arquivo do projeto, para pasta, para o `env` do sistema, quebrada, laço e
    para fora do projeto). O arquivo de fora fica ao lado da pasta do projeto."""
    escrever(raiz, "dados/leia.md", "dado do ensaio\n")
    escrever(raiz, "dados/sub/x.txt")
    escrever(raiz.parent, "fora-do-projeto.txt", "fora do ensaio\n")
    escrever(raiz, "node_modules/typescript/bin/tsc", "#!/bin/sh\n")
    escrever(raiz, "node_modules/typescript/lib/a.js", "x = 1\n")
    escrever(raiz, ".venv/lib/b.py", "x = 2\n")
    # aceitas: alvo da mesma pasta conferida (pasta e arquivo) e arquivo comum do sistema
    _ligar(raiz, "node_modules/.bin/tsc", "../typescript/bin/tsc")
    _ligar(raiz, "node_modules/typescript/lib64", "lib", pasta=True)
    _ligar(raiz, "node_modules/.bin/env", "/usr/bin/env")
    _ligar(raiz, ".venv/lib64", "lib", pasta=True)
    # lacunas de dentro: alvo de fora, de outra parte do projeto, pasta do projeto, quebrada, laço
    _ligar(raiz, "node_modules/p/fora.txt", "../../../fora-do-projeto.txt")
    _ligar(raiz, "node_modules/p/projeto.md", "../../dados/leia.md")
    _ligar(raiz, "node_modules/p/dados-dir", "../../dados", pasta=True)
    _ligar(raiz, "node_modules/p/quebrada", "nao-existe")
    _ligar(raiz, "node_modules/p/laco", "laco")
    # lacunas de dentro por causa do nome: alvo aceitável, mas o caminho é de instrução ou passa por `.claude`
    _ligar(raiz, "node_modules/typescript/CLAUDE.md", "bin/tsc")
    _ligar(raiz, "node_modules/typescript/.claude/atalho", "../bin/tsc")
    # de fora das pastas conferidas: toda ligação é lacuna
    _ligar(raiz, "docs/atalho-arquivo.md", "../dados/leia.md")
    _ligar(raiz, "docs/atalho-pasta", "../dados", pasta=True)
    _ligar(raiz, "docs/env", "/usr/bin/env")
    _ligar(raiz, "docs/quebrada", "nao-existe.txt")
    _ligar(raiz, "docs/fora.txt", "../../fora-do-projeto.txt")


def claude_sob_codex(raiz: Path) -> list:
    """Os caminhos da árvore com uma `.claude` debaixo de uma `.codex` (comparadas sem caixa). O ouro da cabeça não
    pode ter nenhum: é a única forma em que o resultado de `classificar` muda no passo 1b."""
    achados = []
    for atual, pastas, nomes in os.walk(raiz, followlinks=False):
        rel = Path(atual).relative_to(raiz)
        for n in (*pastas, *nomes):
            partes = [p.lower() for p in (*rel.parts, n)]
            if ".codex" in partes and ".claude" in partes[partes.index(".codex") + 1:]:
                achados.append("/".join((*rel.parts, n)))
    return sorted(achados)


def como_json(resultado: dict) -> str:
    """O texto do ouro de uma chamada de biblioteca: chaves em ordem, UTF-8, LF."""
    return json.dumps(resultado, sort_keys=True, ensure_ascii=False, indent=1) + "\n"


def normalizar(texto: str, raiz: Path) -> str:
    """Troca por `{RAIZ}` o caminho da raiz nas formas `str(raiz)` e `raiz.as_posix()` e nas duas com a barra escapada
    de JSON, e `\\r\\n` por `\\n`. O gerador e o teste a aplicam, os dois, ao texto vivo; o teste a aplica também ao
    arquivo de ouro, que pode chegar com CRLF num checkout do Windows."""
    texto = texto.replace("\r\n", "\n")
    formas = set()
    for forma in (str(raiz), Path(raiz).as_posix()):
        formas.add(forma)
        formas.add(json.dumps(forma, ensure_ascii=False)[1:-1])
        formas.add(json.dumps(forma)[1:-1])
    for forma in sorted(formas, key=len, reverse=True):
        texto = texto.replace(forma, "{RAIZ}")
    return texto
