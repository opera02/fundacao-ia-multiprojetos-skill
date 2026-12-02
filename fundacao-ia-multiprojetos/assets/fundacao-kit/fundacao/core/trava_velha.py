"""Trava de manutenção velha (1.7.12, leva C, lote c-trava; desenho OPERAÇÃO, item O1).

Em 20/11/2026 uma cópia morreu no meio (o disco caiu) e deixou `state/manutencao.json` para trás; o lançador do Ubuntu
recusa abrir sessão com ela. Aqui se decide, só lendo, se a trava é `ausente`, `viva` (o processo dela existe: não
tirar), `velha` (pode tirar) ou `indeterminada` (não dá para saber: não tirar). A trava não ganha campo (dois testes
fixam o formato `motivo, pid, host, desde`). Regras, nesta ordem:
1. ilegível, fora da forma, de outro computador (host sem caixa) ou com `desde` mais de FUTURO_S no futuro:
   indeterminada (o disco pode ter ido para outro computador; o relógio pode estar errado);
2. dentro do Ubuntu do WSL: indeterminada (o WSL não enxerga os processos do Windows); confere-se e tira-se pelo
   Windows;
3. o processo do pid existe e começou antes de `desde` mais REUSO_FOLGA_S: viva, mesmo contra a regra 4 (relógio
   mudado entre a trava e agora); 3a. fora do Windows, processo que existe e não se prova de outro programa (a linha
   de comando cita `fundacao` ou não se lê) não vira velha pelas regras 4 e 5: lá o início (`btime` + starttime) e a
   partida andam com todo passo do relógio (NTP incluído), e o `desde` não; sem início legível, viva; senão,
   indeterminada. Também fora do Windows, pid que o sistema não deixa consultar (o `os.kill` falhou por outro
   `OSError`: `existe` None) fica sob a 3a: indeterminada, nunca velha pela partida;
4. `desde` anterior à última partida do sistema menos PARTIDA_FOLGA_S: velha (reiniciar mata os processos do Windows e
   o Ubuntu inteiro). No Windows, partida = agora menos GetTickCount64; com o Fast Startup o contador não zera ao
   desligar, e então vale a regra 5. No Linux, `btime` de /proc/stat;
5. o pid: sem medida, indeterminada; existe e o início não se lê, viva; não existe ou já saiu (zumbi no Linux): velha;
   existe e começou depois de `desde` mais REUSO_FOLGA_S: pid reaproveitado por outro programa, velha.
   No Windows nunca `os.kill(pid, 0)` (lá ele encerra o processo): OpenProcess, GetExitCodeProcess e GetProcessTimes;
6. no Windows, "velha" pelo pid só com o WSL medido e nenhuma distribuição em execução (a trava pode ser de um processo
   do Ubuntu: o formato não diz o lado); senão indeterminada ("feche o Ubuntu e repita").
`remover` tira só a trava lida, sem corrida entre ler e apagar: troca o nome do arquivo (operação atômica), relê o de
nome novo e só então o apaga; se não for a mesma, devolve o nome sem sobrescrever trava que tenha surgido no meio.
Limites: a trava é arquivo comum da raiz (quem grava state/ a forja); qualquer passo do relógio (NTP incluído) entre a
trava e agora pesa nas regras 4 e 5 (no Windows a regra 3 cobre o processo vivo, salvo um passo para trás maior que
REUSO_FOLGA_S entre a partida dele e a gravação da trava: aí ele parece pid reaproveitado e a regra 5 dá a trava
como velha, R2-COPIA-3, não medido; fora do Windows, a 3a); no Windows,
`wsl -l` só vê as distribuições do usuário que o roda; no Linux com disco sem vínculo físico (FAT, exFAT), a devolução
do `remover` confere o lugar vago e depois troca o nome, e uma trava nova criada entre as duas coisas (microssegundos)
seria sobrescrita. Só biblioteca padrão.
"""

from __future__ import annotations

import os
import secrets
import socket
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from . import manutencao, preparo, trava_banco
from .contracts import ValidationError
from .manutencao import TRAVA, ler

CAMPOS = frozenset({"motivo", "pid", "host", "desde"})
FUTURO_S = 300
PARTIDA_FOLGA_S = 120
REUSO_FOLGA_S = 10
PID_MAXIMO = 2 ** 32
_EPOCA_WINDOWS = datetime(1601, 1, 1, tzinfo=timezone.utc)


def _data(texto) -> datetime | None:
    """Data da trava: a do `manutencao.travar` (`manutencao._data`) ou a do atualizador (20261120T093005Z)."""
    data = manutencao._data(texto)
    if data is not None or not isinstance(texto, str):
        return data
    try:
        return datetime.strptime(texto, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


# ------------------------------------------------------------------ sondas reais
def _lado_de(nome_os: str, versao: str) -> str:
    if nome_os == "nt":
        return "windows"
    return "wsl" if "microsoft" in versao.lower() else "linux"


def _lado() -> str:
    versao = ""
    if os.name != "nt":
        try:
            versao = Path("/proc/version").read_text(encoding="utf-8", errors="replace")
        except OSError:
            pass
    return _lado_de(os.name, versao)


def _kernel32():
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype, k32.OpenProcess.argtypes = wintypes.HANDLE, (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    k32.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    k32.GetProcessTimes.argtypes = (wintypes.HANDLE, *[ctypes.POINTER(wintypes.FILETIME)] * 4)
    k32.CloseHandle.argtypes = (wintypes.HANDLE,)
    k32.GetTickCount64.restype = ctypes.c_uint64
    return ctypes, wintypes, k32


def _partida_windows() -> datetime:
    _, _, k32 = _kernel32()
    return datetime.now(timezone.utc) - timedelta(milliseconds=k32.GetTickCount64())


def _processo_windows(pid: int) -> dict:
    ctypes, wintypes, k32 = _kernel32()
    alca = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION: só consulta
    if not alca:
        erro = ctypes.get_last_error()
        if erro == 87:  # ERROR_INVALID_PARAMETER: não há processo com esse pid
            return {"existe": False, "motivo": "não há processo com esse pid"}
        if erro == 5:  # ERROR_ACCESS_DENIED: existe, de outro usuário ou protegido
            return {"existe": True, "inicio": None, "motivo": "acesso negado ao processo"}
        return {"existe": None, "motivo": f"OpenProcess falhou (erro {erro})"}
    try:
        codigo = wintypes.DWORD()
        if not k32.GetExitCodeProcess(alca, ctypes.byref(codigo)):
            return {"existe": None, "motivo": f"GetExitCodeProcess falhou (erro {ctypes.get_last_error()})"}
        if codigo.value != 259:  # STILL_ACTIVE (quem sai com 259 parece vivo: o lado seguro)
            return {"existe": False, "motivo": f"o processo já saiu (código {codigo.value})"}
        tempos = [wintypes.FILETIME() for _ in range(4)]
        if not k32.GetProcessTimes(alca, *[ctypes.byref(t) for t in tempos]):
            return {"existe": True, "inicio": None, "motivo": "o início do processo não se lê"}
        cem_ns = (tempos[0].dwHighDateTime << 32) | tempos[0].dwLowDateTime
        return {"existe": True, "inicio": _EPOCA_WINDOWS + timedelta(microseconds=cem_ns // 10)}
    finally:
        k32.CloseHandle(alca)


def _partida_linux() -> datetime:
    for linha in Path("/proc/stat").read_text(encoding="ascii", errors="replace").splitlines():
        if linha.startswith("btime "):
            return datetime.fromtimestamp(int(linha.split()[1]), timezone.utc)
    raise ValueError("sem btime em /proc/stat")


def _da_fundacao(pid: int) -> bool | None:
    """Se a linha de comando do pid cita `fundacao` (o kit ou o atualizador); None se ela não se lê."""
    try:
        linha = Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ")
    except OSError:
        return None
    return "fundacao" in linha.decode("utf-8", "replace").casefold()


def _processo_linux(pid: int) -> dict:
    try:
        os.kill(pid, 0)  # sinal 0 só confere (no Linux; no Windows encerraria o processo)
    except ProcessLookupError:
        return {"existe": False, "motivo": "não há processo com esse pid"}
    except PermissionError:
        pass  # existe, de outro usuário
    except (OSError, OverflowError) as exc:  # OverflowError: pid acima do pid_t (2^31 - 1)
        return {"existe": None, "motivo": f"os.kill falhou ({type(exc).__name__})"}
    try:
        campos = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8", errors="replace").rsplit(")", 1)[1].split()
        if campos[0] in ("Z", "X"):
            return {"existe": False, "motivo": "o processo já saiu (zumbi)"}
        inicio = _partida_linux() + timedelta(seconds=int(campos[19]) / os.sysconf("SC_CLK_TCK"))
    except FileNotFoundError:  # saiu entre as duas leituras, ou não há /proc: confere de novo pelo sinal 0
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return {"existe": False, "motivo": "o processo saiu durante a conferência"}
        except OSError:
            pass
        return {"existe": True, "inicio": None, "motivo": "o início do processo não se lê (sem /proc)"}
    except (OSError, ValueError, IndexError):
        return {"existe": True, "inicio": None, "motivo": "o início do processo não se lê"}
    return {"existe": True, "inicio": inicio, "da_fundacao": _da_fundacao(pid)}


def _partida() -> datetime | None:
    lado = _lado()
    return _partida_windows() if lado == "windows" else _partida_linux() if lado == "linux" else None


def _processo(pid: int) -> dict:
    return _processo_windows(pid) if os.name == "nt" else _processo_linux(pid)


def _agora() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Sondas:
    """O que `avaliar` mede, trocável nos testes (dublês do processo, da partida, do relógio, do host e do WSL)."""
    lado: Callable[[], str] = _lado
    host: Callable[[], str] = socket.gethostname
    agora: Callable[[], datetime] = _agora
    partida: Callable[[], datetime | None] = _partida
    processo: Callable[[int], dict] = _processo
    wsl: Callable[[], dict] = trava_banco.wsl_em_execucao


def sondas_padrao() -> Sondas:
    return Sondas()


# ------------------------------------------------------------------ avaliar
def _forma_valida(trava: dict) -> bool:
    pid = trava.get("pid")
    return (set(trava) == CAMPOS and isinstance(trava["motivo"], str) and isinstance(trava["host"], str)
            and type(pid) is int and 0 < pid < PID_MAXIMO and _data(trava["desde"]) is not None)


def avaliar(raiz, sondas: Sondas | None = None) -> dict:
    """{"estado": ausente|viva|velha|indeterminada, "trava": a lida, "motivos": [...], "medidas": {...}}. Só lê."""
    s = sondas or sondas_padrao()
    trava = ler(raiz)
    medidas: dict = {}

    def veredito(estado: str, *motivos: str) -> dict:
        return {"estado": estado, "trava": trava, "motivos": list(motivos), "medidas": medidas}

    if trava is None:
        return veredito("ausente", "não há trava de manutenção")
    if "ilegivel" in trava:
        return veredito("indeterminada", f"a trava está ilegível ({trava['ilegivel']})")
    if not _forma_valida(trava):
        return veredito("indeterminada", "a trava está fora da forma de sempre (motivo, pid, host e desde)")
    host = s.host()
    if trava["host"].strip().casefold() != host.strip().casefold():
        return veredito("indeterminada", f"a trava é de outro computador (host {trava['host']}; este é {host})")
    agora, desde, pid = s.agora(), _data(trava["desde"]), trava["pid"]
    medidas["agora"] = agora.isoformat()
    if desde > agora + timedelta(seconds=FUTURO_S):
        return veredito("indeterminada", f"a data da trava ({trava['desde']}) está no futuro: o relógio pode "
                        "estar errado")
    lado = medidas["lado"] = s.lado()
    if lado == "wsl":
        return veredito("indeterminada", "no Ubuntu do WSL não se veem os processos do Windows: confira e tire a trava "
                        "pelo Windows")
    try:
        partida = s.partida()
    except (OSError, ValueError, AttributeError) as exc:
        partida, medidas["partida_sem_medida"] = None, type(exc).__name__
    medidas["partida"] = partida and partida.isoformat()
    try:
        processo = s.processo(pid)
    except (OSError, ValueError, AttributeError, OverflowError) as exc:
        processo = {"existe": None, "motivo": type(exc).__name__}
    medidas["processo"] = {k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in processo.items()}
    inicio = processo.get("inicio") if processo.get("existe") else None
    if inicio is not None and inicio <= desde + timedelta(seconds=REUSO_FOLGA_S):  # vence a partida: relógio mudado
        return veredito("viva", f"o processo {pid} da trava ainda existe e começou antes dela ({inicio.isoformat()})")
    existe = processo.get("existe")
    # regra 3a, fora do Windows: processo que existe sem prova de ser de outro programa, ou que o sistema não deixa
    # consultar (`existe` None): nunca velho pelas regras 4 e 5
    sem_prova = lado != "windows" and (existe is None or (bool(existe) and processo.get("da_fundacao") is not False))
    if sem_prova and inicio is not None:  # (sem início legível, a regra 5 dá viva)
        return veredito("indeterminada", f"o processo {pid} existe e a medida diz que começou depois da trava "
                        f"({inicio.isoformat()}), mas fora do Windows um passo do relógio (NTP incluído) desloca essa "
                        "medida, e a linha de comando dele " + ("cita a fundação" if processo.get("da_fundacao")
                                                                else "não se lê") + ": confira à mão se ele é a "
                        "operação da trava")
    if not sem_prova and partida is not None and desde < partida - timedelta(seconds=PARTIDA_FOLGA_S):
        return veredito("velha", f"a trava ({trava['desde']}) é anterior à última partida do sistema "
                        f"({partida.isoformat()}): a operação dela não sobreviveu ao reinício")
    if processo.get("existe") is None:
        return veredito("indeterminada", f"não deu para saber se o processo {pid} existe "
                        f"({processo.get('motivo', 'sem medida')})")
    if processo["existe"]:
        if inicio is None:
            return veredito("viva", f"o processo {pid} da trava ainda existe (o início não se lê: "
                            f"{processo.get('motivo')}; tratado como vivo)")
        motivo = (f"o pid {pid} foi reaproveitado: o processo que o usa agora começou em {inicio.isoformat()}, depois "
                  "da trava")
    else:
        motivo = f"o processo {pid} da trava não existe mais ({processo.get('motivo', 'saiu')})"
    if lado == "windows":
        wsl = medidas["wsl"] = s.wsl()
        if not wsl.get("medido"):
            return veredito("indeterminada", motivo, f"não deu para ver se o Ubuntu está ligado ({wsl.get('motivo')}): "
                            "a trava pode ser de um processo de lá; feche o Ubuntu (wsl --shutdown) e repita")
        if wsl.get("em_execucao"):
            return veredito("indeterminada", motivo, "o Ubuntu está ligado (" + ", ".join(wsl["em_execucao"]) + "): a "
                            "trava pode ser de um processo de lá; feche o Ubuntu (wsl --shutdown) e repita")
    return veredito("velha", motivo)


# ------------------------------------------------------------------ remover
def _devolver(de: Path, para: Path, windows: bool = os.name == "nt") -> str:
    """Põe `de` de volta no nome `para` sem sobrescrever (no Windows a troca de nome já recusa; no Linux, vínculo e
    depois tira o nome provisório). "voltou"; "ocupado" se outra trava já ocupou o nome (nada sobrescrito); "dois_nomes"
    se voltou pelo vínculo, mas o nome provisório não saiu. Sem vínculo físico (FAT, exFAT, só no Linux), confere o
    lugar vago e troca o nome: não é atômico (limite na docstring do módulo)."""
    try:
        if windows:
            os.rename(de, para)
            return "voltou"
        try:
            os.link(de, para, follow_symlinks=False)
        except FileExistsError:
            raise
        except OSError:  # sistema de arquivos sem vínculo físico (FAT, exFAT): troca de nome se o lugar está vazio
            if os.path.lexists(para):
                return "ocupado"
            os.rename(de, para)
            return "voltou"
    except FileExistsError:
        return "ocupado"
    try:
        os.unlink(de)
    except OSError:
        return "dois_nomes"
    return "voltou"


def remover(raiz, lida: dict) -> dict:
    """Tira `state/manutencao.json` só se ele ainda for `lida`. {"removida": bool, "motivo": str, "sobra"?: caminho}."""
    arquivo = Path(raiz) / TRAVA
    ligada = preparo.ligacao_no_caminho(arquivo.parent)
    if ligada:
        raise ValidationError("o caminho da trava passa por ligação (link simbólico ou junção): recusado",
                              caminho=ligada)
    provisorio = arquivo.with_name(f"{arquivo.name}.destravando-{secrets.token_hex(6)}")
    try:
        os.rename(arquivo, provisorio)  # atômico: daqui em diante só se compara e apaga o que saiu do nome
    except FileNotFoundError:
        return {"removida": False, "ja_saiu": True, "motivo": "a trava já tinha saído"}
    if manutencao._json_do_arquivo(provisorio) == lida:  # o leitor da trava; ilegível nunca é igual à lida
        os.unlink(provisorio)
        return {"removida": True, "motivo": "a trava lida saiu"}
    try:
        devolvida = _devolver(provisorio, arquivo)
    except OSError as exc:
        return {"removida": False, "sobra": str(provisorio),
                "motivo": f"a trava mudou entre a leitura e a remoção e não voltou ao nome ({type(exc).__name__}): "
                          f"renomeie {provisorio.name} de volta para {arquivo.name} antes de qualquer coisa"}
    if devolvida == "voltou":
        return {"removida": False, "motivo": "a trava mudou entre a leitura e a remoção: ficou como estava"}
    if devolvida == "dois_nomes":
        return {"removida": False, "sobra": str(provisorio),
                "motivo": f"a trava mudou entre a leitura e a remoção e voltou ao nome {arquivo.name}, mas o nome "
                          f"provisório ficou (é o mesmo arquivo com dois nomes): apague só {provisorio.name}"}
    return {"removida": False, "sobra": str(provisorio),
            "motivo": "a trava mudou entre a leitura e a remoção e outra trava surgiu no lugar: as duas ficaram (a "
                      f"trocada em {provisorio.name}); confira antes de qualquer coisa"}
