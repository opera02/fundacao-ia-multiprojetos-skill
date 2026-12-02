"""O código que a raiz restaurada vai executar, comparado com o kit que está restaurando (#8).

Saiu de backup.py na 1.7.12 (divisão por responsabilidade: backup.py estava no teto de 796 linhas e a cópia ganhou o
reconhecimento do antivírus e os nomes fora da cópia). O comportamento é o de antes; quem chama passa as exclusões da
cópia (`ignorar` e `copiavel`), que continuam em backup.py.
"""

from __future__ import annotations

import re
import stat
from pathlib import Path

from . import preparo
from .canon import sha256_file


def diferente_do_kit(manifest: dict, ignorar, copiavel) -> list[str]:
    """Arquivos de `fundacao/` em que a cópia difere do kit que está restaurando (#8). A raiz restaurada
    executa o código da cópia; sem âncora, nada prova que ele é o código que foi copiado (e nem o código
    igual dispensa a decisão explícita: a cópia pode ter banco e permissões forjados — #2)."""
    kit = Path(__file__).resolve().parents[1]
    proprio = {f"fundacao/{p.relative_to(kit).as_posix()}": sha256_file(p)
               for p, ligacao, st in preparo.percorrer(kit, ignorar)
               if not ligacao and stat.S_ISREG(st.st_mode) and copiavel(p.name)}
    da_copia = {f["path"]: f["sha256"] for f in manifest["files"] if f["path"].startswith("fundacao/")}
    return sorted(p for p in proprio.keys() | da_copia.keys() if proprio.get(p) != da_copia.get(p))


def versao_do_kit(raiz: Path) -> str | None:
    """KIT_VERSION do `fundacao/__init__.py` de `raiz` (a raiz restaurada traz o kit da cópia); None sem ele."""
    init = Path(raiz) / "fundacao" / "__init__.py"
    if not init.is_file():
        return None
    m = re.search(r'KIT_VERSION\s*=\s*"([^"]+)"', init.read_text(encoding="utf-8"))
    return m.group(1) if m else None
