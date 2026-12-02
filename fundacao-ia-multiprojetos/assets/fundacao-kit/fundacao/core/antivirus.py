"""Leitura bloqueada pelo antivírus na cópia de segurança (1.7.12; desenho DESENHO-COPIA-ATUALIZADOR-1.7.12, K1 a K3).

Em 09 e 10/11/2026 a cópia ANTES parou no primeiro arquivo que o Defender bloqueou, com "[Errno 22] Invalid argument".
O `os.open` do Windows passa pelo CRT, que não traduz o 225 (ERROR_VIRUS_INFECTED) nem o 226 (ERROR_VIRUS_DELETED) e os
entrega como EINVAL (22), sem `winerror`. Aqui:
- `motivo_do_bloqueio(exc, caminho)`: `winerror` 225 ou 226 vale direto. No Windows, EINVAL sem `winerror` dispara a
  sonda `_winerror_real`, que abre o arquivo de novo pelo `_winapi.CreateFile` (sem seguir ponto de nova análise) e lê o
  código do Windows: 225 ou 226 é bloqueio CONFIRMADO; 2 ou 3 (o arquivo listado sumiu logo depois da leitura, como na
  quarentena) é bloqueio PROVÁVEL; qualquer outro caso é None, e o erro segue como antes. Sem `_winapi` (fora do
  CPython do Windows), a sonda não mede: None, e o erro sai como não reconhecido, nunca como antivírus. Fora do Windows
  vale só o `winerror`, que lá não existe: nada muda.
- `LeituraBloqueada` (um arquivo) e `CopiaBloqueada` (a lista de uma passada), com o código E_ANTIVIRUS. NÃO herdam de
  ValidationError: se herdassem, a cópia anotaria o arquivo como ligação e o `.git` como "mudou durante a cópia".
- `conferir_hashes`: a conferência da cópia continua nos demais arquivos e devolve os bloqueados à parte.
1.7.12 (DESENHO-OPERACAO, O2b): o "provável" (2 ou 3) só vale com a unidade do caminho existindo; com ela fora (o HD
USB que caiu) é None, e o erro segue para o `backup criar` trocá-lo por E_DISCO_SUMIU (core/tentativa_copia.py). As
mensagens que falam de restaurar da quarentena trazem AMEACA_REAL (COPIA-1).
A sonda abre o arquivo mais uma vez (só no erro e só no Windows) e pode provocar outra leitura pelo antivírus. Os
caminhos vão inteiros na saída e no registro, como nos registros de falha de hoje (a cópia é operação do administrador).
"""

from __future__ import annotations

import errno
import os
from pathlib import Path

from .contracts import FundacaoError

VIRUS = {225: "ERROR_VIRUS_INFECTED", 226: "ERROR_VIRUS_DELETED"}
SUMIU = frozenset({2, 3})  # arquivo ou caminho não encontrado: listado agora há pouco, sumiu (quarentena)
LIMITE_DA_LISTA = 200
_WINDOWS = os.name == "nt"  # injetável nos testes
_ABRIR_SEM_SEGUIR = 0x80 | 0x00200000  # FILE_ATTRIBUTE_NORMAL | FILE_FLAG_OPEN_REPARSE_POINT
ORIENTACAO = "veja a orientação 'Cópia e antivírus' (fluxo C9)"
# COPIA-1 (revisão de segurança da 1.7.12): toda mensagem que fala de restaurar da quarentena ou de exclusão traz isto.
AMEACA_REAL = ("A detecção pode ser ameaça real. Só restaure da quarentena um arquivo que você conhece e sabe de onde veio. "
               "Arquivo que veio de fora (anexo, download, repositório importado, pasta data/) fica na quarentena e sai do "
               "projeto.")
TEXTO_CONFERENCIA = ("estes arquivos da cópia estão bloqueados pelo antivírus (bloqueados_pelo_antivirus). " + AMEACA_REAL
                     + " Os que você conhece: com a pasta das cópias excluída da verificação, restaure-os da quarentena e "
                     "confira de novo; " + ORIENTACAO)
TEXTO_RESTAURACAO = ("o antivírus do Windows bloqueou a leitura de arquivos da cópia (bloqueados): nada foi restaurado no "
                     "destino. " + AMEACA_REAL + " Os que você conhece: com a pasta das cópias excluída da verificação, "
                     "restaure-os da quarentena e repita; " + ORIENTACAO + "; não liberar")


class LeituraBloqueada(FundacaoError):
    """O antivírus barrou a leitura de um arquivo (confirmado pelo código do Windows, ou provável)."""

    code = "E_ANTIVIRUS"


class CopiaBloqueada(FundacaoError):
    """A cópia leu tudo o que pôde e o antivírus barrou a leitura de um ou mais arquivos: nada foi promovido."""

    code = "E_ANTIVIRUS"


def _winerror_real(caminho) -> int | None:
    """O código do Windows ao abrir `caminho` para leitura (0 = abriu); None sem `_winapi` (não medido)."""
    try:
        import _winapi
    except ImportError:
        return None
    try:
        alca = _winapi.CreateFile(str(caminho), _winapi.GENERIC_READ, 7, 0, _winapi.OPEN_EXISTING, _ABRIR_SEM_SEGUIR, 0)
    except OSError as exc:
        return getattr(exc, "winerror", None)
    _winapi.CloseHandle(alca)
    return 0


_sondar = _winerror_real  # injetável nos testes: nenhum teste usa arquivo de vírus de verdade


def _unidade_responde(caminho) -> bool:
    """A unidade (âncora) de `caminho` existe (O2b, 1.7.12); âncora vazia (caminho de outro sistema) não se confere."""
    ancora = Path(caminho).anchor
    return not ancora or os.path.exists(ancora)


_unidade = _unidade_responde  # injetável nos testes


def motivo_do_bloqueio(exc: OSError, caminho) -> dict | None:
    """{"winerror", "certeza": "confirmado"|"provavel", "nome"} quando a falha de `exc` ao ler `caminho` é do antivírus;
    None quando não é (ou não se mede): quem chama relança o erro como antes."""
    codigo = getattr(exc, "winerror", None)
    if codigo in VIRUS:
        return {"winerror": codigo, "certeza": "confirmado", "nome": VIRUS[codigo]}
    if not _WINDOWS or codigo is not None or exc.errno != errno.EINVAL:
        return None
    real = _sondar(caminho)
    if real in VIRUS:
        return {"winerror": real, "certeza": "confirmado", "nome": VIRUS[real]}
    if real in SUMIU and _unidade(caminho):  # O2b: com a unidade fora, o disco sumiu (não é quarentena): None
        return {"winerror": real, "certeza": "provavel", "nome": "o arquivo sumiu logo depois da leitura (quarentena?)"}
    return None


def bloqueio(exc: OSError, caminho) -> LeituraBloqueada | None:
    """A LeituraBloqueada que `preparo._abrir` levanta no lugar de `exc`, ou None (o erro segue como antes)."""
    motivo = motivo_do_bloqueio(exc, caminho)
    if motivo is None:
        return None
    certeza = "confirmado pelo código " if motivo["certeza"] == "confirmado" else "provável: código "
    return LeituraBloqueada(f"o antivírus bloqueou a leitura de {caminho} ({certeza}{motivo['winerror']})",
                            caminho=str(caminho), **motivo)


def copia_bloqueada(bloqueados: list[str], certezas: dict | None = None) -> CopiaBloqueada:
    """A recusa da cópia com a lista inteira de uma passada (até LIMITE_DA_LISTA caminhos, mais o total)."""
    n = len(bloqueados)
    return CopiaBloqueada(
        f"o antivírus do Windows bloqueou a leitura de {n} arquivo(s) (lista em `bloqueados`); nenhuma cópia foi "
        "promovida e nada mudou na raiz. Atenção: a cópia leu todos os arquivos de uma vez, e o antivírus pode ter agido "
        "sobre todos os da lista (quarentena: eles podem ter saído da pasta do projeto). " + AMEACA_REAL + " Não repita "
        "antes de resolver; " + ORIENTACAO, bloqueados=bloqueados[:LIMITE_DA_LISTA], total=n, **({"certezas": certezas} if certezas else {}))


def conferir_hashes(arquivos: list[dict], comuns: dict, resumo) -> tuple[list[str], list[str]]:
    """(os caminhos relativos cujo SHA-256 difere do manifesto, os caminhos inteiros que o antivírus barrou) entre os
    `arquivos` do manifesto presentes em `comuns` (relativo -> (caminho, lstat)); `resumo` é o `preparo.resumo`."""
    mudados, bloqueados = [], []
    for f in arquivos:
        if f["path"] not in comuns:
            continue
        try:
            if resumo(*comuns[f["path"]]) != f["sha256"]:
                mudados.append(f["path"])
        except LeituraBloqueada:
            bloqueados.append(str(comuns[f["path"]][0]))
    return mudados, bloqueados
