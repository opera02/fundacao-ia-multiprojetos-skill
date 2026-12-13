"""Resolução de executáveis sem deixar a pasta de trabalho participar da busca.

Os scripts desta pasta também rodam sozinhos, antes de o kit estar instalado; por isso este apoio não importa
``fundacao``. Todo programa filho recebe um caminho absoluto. No Windows, a busca implícita na pasta atual é
desligada antes do primeiro ``shutil.which``; entradas vazias, relativas ou que apontem para a pasta atual saem do
PATH usado na busca e nos filhos.
"""

from __future__ import annotations

import ntpath
import os
import shutil
from pathlib import Path


SEM_PASTA_ATUAL = "NoDefaultCurrentDirectoryInExePath"


def proteger_busca_windows() -> None:
    """Desliga a busca na pasta atual e fixa PATH, SystemRoot e COMSPEC antes de qualquer criação de processo."""
    if os.name == "nt":
        os.environ[SEM_PASTA_ATUAL] = "1"
        os.environ["PATH"] = path_seguro(os.environ.get("PATH", ""))
        sistema = diretorio_do_sistema_windows()
        if sistema:
            os.environ["SYSTEMROOT"] = os.environ["WINDIR"] = os.path.dirname(sistema)
        os.environ.pop("COMSPEC", None)
        comspec = do_sistema_windows("cmd.exe")
        if comspec:
            os.environ["COMSPEC"] = comspec


def caminho_absoluto(caminho: str) -> bool:
    """Aceita caminho absoluto na sintaxe do sistema atual ou na do Windows."""
    return os.path.isabs(caminho) or ntpath.isabs(caminho)


def _dentro(caminho: str, pasta: str) -> bool:
    """O caminho real está na pasta real (só quando ambos usam a sintaxe deste sistema)."""
    if not os.path.isabs(caminho) or not os.path.isabs(pasta):
        return False
    try:
        alvo = os.path.normcase(os.path.realpath(caminho))
        base = os.path.normcase(os.path.realpath(pasta))
        return os.path.commonpath((alvo, base)) == base
    except (OSError, ValueError):
        return True  # caminho que não se consegue classificar não entra na busca


def caminho_fora_da_pasta(caminho: str, pasta_atual: str | None = None) -> bool:
    """O executável é absoluto e não está na pasta de trabalho nem abaixo dela."""
    if not caminho_absoluto(caminho):
        return False
    atual = os.path.abspath(pasta_atual or os.getcwd())
    return not _dentro(caminho, atual)


def path_seguro(path: str | None = None, *, pasta_atual: str | None = None) -> str:
    """PATH só de pastas absolutas, sem a pasta atual, seus descendentes, entradas relativas ou vazias."""
    atual = os.path.abspath(pasta_atual or os.getcwd())
    partes: list[str] = []
    for parte in (os.environ.get("PATH", "") if path is None else path).split(os.pathsep):
        if not parte or not caminho_absoluto(parte) or _dentro(parte, atual):
            continue
        if parte not in partes:
            partes.append(parte)
    return os.pathsep.join(partes)


def localizar(nome: str, *, path: str | None = None, pasta_atual: str | None = None) -> str | None:
    """Resolve ``nome`` para caminho absoluto fora da pasta atual; falha fechada com caminho relativo ou ausente."""
    proteger_busca_windows()
    if not isinstance(nome, str) or not nome or "\0" in nome:
        return None
    tem_pasta = bool(os.path.dirname(nome) or ntpath.dirname(nome))
    if tem_pasta and not caminho_absoluto(nome):
        return None
    busca = None if tem_pasta else path_seguro(path, pasta_atual=pasta_atual)
    if not tem_pasta and not busca:
        return None
    achado = shutil.which(nome, path=busca)
    if not achado or not caminho_absoluto(achado):
        return None
    return achado if caminho_fora_da_pasta(achado, pasta_atual) else None


def ambiente_seguro(base: dict[str, str] | None = None, *, pasta_atual: str | None = None) -> dict[str, str]:
    """Cópia do ambiente com PATH saneado e, no Windows, sem busca implícita na pasta atual."""
    ambiente = dict(os.environ if base is None else base)
    ambiente["PATH"] = path_seguro(ambiente.get("PATH", ""), pasta_atual=pasta_atual)
    if os.name == "nt":
        ambiente[SEM_PASTA_ATUAL] = "1"
        sistema = diretorio_do_sistema_windows()
        if sistema:
            ambiente["SYSTEMROOT"] = ambiente["WINDIR"] = os.path.dirname(sistema)
        ambiente.pop("COMSPEC", None)
        comspec = do_sistema_windows("cmd.exe")
        if comspec:
            ambiente["COMSPEC"] = comspec
    return ambiente


def diretorio_do_sistema_windows() -> str | None:
    """System32 pela API do Windows, sem confiar em variável de ambiente."""
    if os.name != "nt":
        return None
    import ctypes

    buf = ctypes.create_unicode_buffer(32768)
    tamanho = ctypes.windll.kernel32.GetSystemDirectoryW(buf, len(buf))
    return buf.value if 0 < tamanho < len(buf) else None


def do_sistema_windows(*partes: str) -> str | None:
    """Executável existente sob System32, por componentes literais sem separador."""
    if not partes or any(not p or p in (".", "..") or any(c in p for c in "\\/:\0") for p in partes):
        return None
    raiz = diretorio_do_sistema_windows()
    candidato = os.path.join(raiz, *partes) if raiz else ""
    return candidato if candidato and Path(candidato).is_file() else None


def exigir_do_sistema_windows(*partes: str) -> str:
    """Como ``do_sistema_windows``, mas falha sem tentar nome nu ou PATH."""
    caminho = do_sistema_windows(*partes)
    if caminho is None:
        raise FileNotFoundError("executável do sistema Windows não encontrado: " + "/".join(partes))
    return caminho


proteger_busca_windows()  # antes de qualquer chamador poder consultar um executável
