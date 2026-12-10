"""Apoio aos testes dos scripts da skill (pastas descartáveis; só biblioteca padrão)."""

from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
SKILL = SCRIPTS.parent
KIT = SKILL / "assets" / "fundacao-kit"
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}
ENV.pop("FUNDACAO_PRINCIPAL", None)
ENV.pop("FUNDACAO_RAIZ", None)  # testes com raiz de fundação temporária: não herdar a raiz da fundação viva


def rodar_script(nome: str, *args, cwd: Path | None = None, timeout: int = 180) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-B", str(SCRIPTS / nome), *map(str, args)], capture_output=True,
                          text=True, encoding="utf-8", errors="replace", env=ENV, timeout=timeout,
                          cwd=str(cwd) if cwd else None)


def criar_ligacao_dir(link: Path, alvo: Path) -> str:
    """Junção no Windows (`mklink /J`, sem administrador); link simbólico nos demais sistemas."""
    if os.name == "nt":
        r = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(alvo)], capture_output=True, text=True,
                           errors="replace")
        if r.returncode != 0:
            raise unittest.SkipTest(f"junção indisponível neste ambiente: {r.stdout.strip()} {r.stderr.strip()}")
        return "juncao"
    try:
        link.symlink_to(alvo, target_is_directory=True)
    except OSError as exc:
        raise unittest.SkipTest(f"link simbólico indisponível neste ambiente: {exc}") from None
    return "link-simbolico"


def pasta_funda(base: Path, niveis: int = 34) -> Path:
    """Uma pasta além do teto de profundidade do inventário das instruções aninhadas (32 níveis): o gatilho de
    inventário PARCIAL que vale em todo sistema. Até a 1.7.12 os testes do preparo usavam `node_modules` para isso;
    desde a 1.7.13 ela, `venv`, `.venv` e a `.git` aninhada são conferidas por dentro e não deixam mais parcial.
    Devolve a pasta do fundo; a primeira (a que se apaga para o inventário voltar a completo) é `base / "n"`."""
    fundo = base.joinpath(*(["n"] * niveis))
    fundo.mkdir(parents=True)
    return fundo


def versao_do_kit(base: Path) -> str:
    for linha in (base / "fundacao" / "__init__.py").read_text(encoding="utf-8").splitlines():
        if linha.startswith("KIT_VERSION"):
            return linha.split("=", 1)[1].strip().strip('"')
    raise AssertionError("KIT_VERSION não encontrado")
