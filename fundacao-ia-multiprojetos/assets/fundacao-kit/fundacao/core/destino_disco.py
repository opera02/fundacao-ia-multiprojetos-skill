"""Antes do `backup criar`: o disco do destino, o espaço e o mesmo volume (1.7.12; desenho DESENHO-OPERACAO, O3).

Em 19 e 20/11/2026 o disco das cópias (HD USB) estava fora e o titular só viu um erro cru, depois de a trava de
manutenção ter sido posta; o espaço nunca era conferido na cópia em claro; cópia no mesmo disco da fundação não protege
de nada. Agora, antes de travar (`tentativa_copia.registrada` chama `conferir`):
- a unidade (âncora) do destino não existe: DestinoAusente (E_DESTINO_AUSENTE), sem trava e sem gravar nada;
- espaço livre menor que 1,1 vez (FOLGA_DECIMOS) o tamanho da cópia anterior: SemEspaco (E_SEM_ESPACO), idem. O tamanho vem do
  manifesto da cópia anterior (manifest.json; na cifrada, as partes do manifesto-cifrado.json), lido com teto e sem
  seguir ligação; a raiz não é contada (levaria minutos num HD USB). Sem o tamanho (primeira cópia, cópia anterior em
  disco desligado, manifesto ilegível ou acima do teto): W_ESPACO_NAO_CONFERIDO, e a cópia segue;
- o destino no mesmo volume da raiz (`st_dev` igual): W_COPIA_NO_MESMO_DISCO.
Limites: não dá para saber se o disco é HD USB nem se está num hub (a biblioteca padrão não mostra); no Linux a âncora
é "/" e um ponto de montagem vazio (/mnt/d sem o disco) passa como pasta comum. A pasta da cópia anterior vem do
`destino` de registry/ultima-copia.json (uma sessão do Windows o grava) e o manifesto é lido dela: quem grava o
registro ou o disco das cópias muda a estimativa (no máximo recusa a cópia, nunca a libera sem conferir o resto; lote
s-fecho).
"""

from __future__ import annotations

import json
import os
import shutil
import stat
from pathlib import Path

from . import preparo
from .contracts import FundacaoError

FOLGA_DECIMOS = 11  # a cópia nova pede 1,1 vez a anterior
TETO_MANIFESTO = 16 << 20  # acima disto o tamanho não é lido: "espaço não conferido"
_uso_do_disco = shutil.disk_usage  # injetáveis nos testes
_existe = os.path.exists


class DestinoAusente(FundacaoError):
    """A unidade do destino da cópia não está ligada (ou não responde): nada foi gravado, sem trava."""

    code = "E_DESTINO_AUSENTE"


class SemEspaco(FundacaoError):
    """O disco das cópias não tem espaço para uma cópia do tamanho da anterior: nada foi gravado, sem trava."""

    code = "E_SEM_ESPACO"


def unidade(caminho) -> str:
    """A letra da unidade (E:) no Windows; fora dele, o próprio caminho."""
    caminho = Path(caminho)
    return caminho.drive or str(caminho)


def ponto_existente(destino) -> Path | None:
    """O destino ou a primeira pasta acima dele que existe (onde a cópia vai nascer); None se nem a âncora existe."""
    destino = Path(destino)
    for pasta in (destino, *destino.parents):
        if _existe(pasta):
            return pasta
    return None


def _inteiro(valor) -> int:
    if not isinstance(valor, int) or isinstance(valor, bool) or valor < 0:
        raise ValueError("tamanho que não é inteiro não negativo")
    return valor


def _json_com_teto(arquivo: Path):
    listado = os.lstat(arquivo)
    if not stat.S_ISREG(listado.st_mode) or listado.st_size > TETO_MANIFESTO:
        raise ValueError("manifesto que não é arquivo comum ou acima do teto")
    return json.loads(preparo.ler(arquivo, listado))


def tamanho_da_anterior(registro) -> int | None:
    """Bytes da cópia anterior pelo manifesto dela (registro = o de registry/ultima-copia.json); None se não se sabe."""
    destino = registro.get("destino") if isinstance(registro, dict) and "ilegivel" not in registro else None
    if not isinstance(destino, str) or not destino or "\0" in destino:
        return None
    try:
        if registro.get("cifrada") is True:
            from .backup_cifrado import MANIFESTO  # tardio: a cifra só entra quando a anterior foi cifrada
            return sum(_inteiro(p["tamanho"]) for p in _json_com_teto(Path(destino) / MANIFESTO)["partes"])
        return sum(_inteiro(f["size"]) for f in _json_com_teto(Path(destino) / "manifest.json")["files"])
    except (OSError, ValueError, TypeError, KeyError, FundacaoError):
        return None


def conferir(raiz, destino, registro) -> list[tuple[str, str]]:
    """Recusa (DestinoAusente, SemEspaco) ou devolve os avisos (código, texto) da conferência do destino."""
    destino = Path(destino)
    ponto = ponto_existente(destino)
    if ponto is None or (destino.anchor and not _existe(destino.anchor)):
        raise DestinoAusente(f"o disco {unidade(destino)} do destino da cópia não está ligado (ou não responde): ligue-o "
                             "direto numa porta do computador, espere o Windows mostrá-lo e repita; nada foi gravado e a "
                             "trava de manutenção não foi posta", unidade=unidade(destino), destino=str(destino))
    avisos, precisa = [], tamanho_da_anterior(registro)
    try:
        livre = _uso_do_disco(ponto).free
    except OSError:
        livre = None
    if precisa is None or livre is None:
        avisos.append(("W_ESPACO_NAO_CONFERIDO", "o espaço no disco das cópias não foi conferido (sem o tamanho da cópia "
                       "anterior: primeira cópia, ou a anterior está num disco desligado): a cópia segue"))
    elif livre < (necessario := -(-precisa * FOLGA_DECIMOS // 10)):  # em inteiros, arredondado para cima
        raise SemEspaco(f"falta espaço no disco {unidade(ponto)}: há {livre} bytes livres e a cópia anterior tinha "
                        f"{precisa} bytes (esta pede uns {necessario}); libere espaço ou use outro disco; nada foi "
                        "gravado e a trava de manutenção não foi posta", livre=livre, necessario=necessario,
                        unidade=unidade(ponto))
    try:
        mesmo = os.stat(raiz).st_dev == os.stat(ponto).st_dev
    except OSError:
        mesmo = False
    if mesmo:
        avisos.append(("W_COPIA_NO_MESMO_DISCO", f"a cópia vai para o mesmo disco da fundação ({unidade(ponto)}): se "
                       "esse disco falhar, a fundação e a cópia somem juntas; use uma pasta das cópias em outro disco"))
    return avisos
