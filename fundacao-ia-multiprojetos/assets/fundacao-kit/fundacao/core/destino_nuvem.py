"""Para onde vai a cópia: pasta sincronizada com a nuvem e pasta nova das cópias (1.7.12; desenho
DESENHO-COPIA-ATUALIZADOR-1.7.12, K6 e K7).

K6. Em 09/11/2026 o Google Drive para computador lia a pasta das cópias, com as cópias em claro de todos os projetos.
`detectar(destino)` diz se o destino fica numa pasta sincronizada, só por marcadores de pasta e de caminho — o kit não
roda `tasklist` nem outro programa e não adivinha pelo nome da pasta:
- confirmado (OneDrive): o destino fica sob a pasta das variáveis `OneDrive`, `OneDriveConsumer` ou `OneDriveCommercial`,
  ou sob o `UserFolder` de uma conta em HKCU\\Software\\Microsoft\\OneDrive\\Accounts (winreg, só leitura);
- confirmado (Dropbox): o destino fica sob o `path` de uma conta em `%LOCALAPPDATA%\\Dropbox\\info.json` ou
  `%APPDATA%\\Dropbox\\info.json`;
- possível (Google Drive para computador): a pasta `%LOCALAPPDATA%\\Google\\DriveFS` existe (o programa está instalado) e
  a lista das "Pastas do computador" dele não é lida (o lugar dela não foi conferido);
- não medido: um marcador ilegível (info.json malformado, registro que não abre) e nada acima — nunca "não sincronizado";
  fora do Windows, sempre não medido, sem aviso. Sem marcador nenhum: `nenhum_marcador` (não prova que não sincroniza).
Os lugares do registro do OneDrive e do info.json do Dropbox vêm de conhecimento geral, NÃO conferidos na web: confirme
num PC com cada serviço antes de confiar no "confirmado".
K7. Primeira cópia numa pasta das cópias (sem registro da anterior, ou com outra pasta de cima): aviso para proteger a
pasta das sessões dos projetos com o `preparar-maquina.ps1 -Backups`. Só no Windows: o preparar-wsl.sh não tem o
equivalente.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from .comando_titular import _aspas_powershell

NIVEIS = ("confirmado", "possivel", "nao_medido", "nenhum_marcador")  # do mais forte ao mais fraco
_WINDOWS = os.name == "nt"  # injetável nos testes
_CHAVE_ONEDRIVE = r"Software\Microsoft\OneDrive\Accounts"
_TETO_INFO = 1 << 20
# Controle C0 e C1 (inclui CR, LF e o nulo), largura zero, BOM, separadores de linha e controles de direção: num
# comando que o titular cola, quebrariam a linha ou esconderiam parte dela.
_CONTROLE = re.compile(r"[\x00-\x1f\x7f-\x9f\u200b-\u200f\u2028\u2029\u202a-\u202e\u2066-\u2069\ufeff]")


def _sob(destino, pasta) -> bool:
    """`destino` é `pasta` ou fica dentro dela, sem caixa no Windows (pelo caminho absoluto, sem resolver ligação)."""
    a, b = (os.path.normcase(os.path.abspath(str(x))) for x in (destino, pasta))
    try:
        return os.path.commonpath([a, b]) == b
    except ValueError:  # unidades diferentes
        return False


def _pastas_onedrive_do_registro() -> list[str]:
    """`UserFolder` de cada conta do OneDrive (HKCU). Chave ausente: lista vazia; outro erro sobe (não medido)."""
    import winreg
    pastas = []
    try:
        contas = winreg.OpenKey(winreg.HKEY_CURRENT_USER, _CHAVE_ONEDRIVE)
    except FileNotFoundError:
        return pastas
    with contas:
        for i in range(64):
            try:
                nome = winreg.EnumKey(contas, i)
            except OSError:
                break
            try:
                with winreg.OpenKey(contas, nome) as conta:
                    valor = winreg.QueryValueEx(conta, "UserFolder")[0]
            except FileNotFoundError:
                continue
            if isinstance(valor, str) and valor.strip():
                pastas.append(valor)
    return pastas


def _ler(caminho: Path) -> bytes:
    with open(caminho, "rb") as f:
        return f.read(_TETO_INFO + 1)


def _pastas_dropbox(info: bytes) -> list[str]:
    """O `path` de cada conta do info.json do Dropbox; formato inesperado levanta ValueError (não medido)."""
    if len(info) > _TETO_INFO:
        raise ValueError("info.json grande demais")
    dados = json.loads(info.decode("utf-8"))
    if not isinstance(dados, dict):
        raise ValueError("info.json sem contas")
    pastas = [c.get("path") for c in dados.values() if isinstance(c, dict)]
    if not pastas or not all(isinstance(p, str) and p.strip() for p in pastas):
        raise ValueError("info.json sem o campo path")
    return pastas


def detectar(destino, **leitores) -> dict:
    """{"nivel", "servico", "fonte"} do marcador mais forte para `destino` (NIVEIS), mais `outros` (os demais achados).
    Os leitores são injetáveis (`_detectar`). Erro inesperado ao ler um marcador é "não medido": o aviso nunca derruba
    uma cópia que já foi feita."""
    try:
        return _detectar(destino, **leitores)
    except Exception as exc:  # noqa: BLE001 — só o aviso fica sem medida
        return {"nivel": "nao_medido", "servico": None, "fonte": f"erro ao ler os marcadores ({type(exc).__name__})"}


def _detectar(destino, *, ambiente=None, registro=None, ler=None, existe=None, windows: bool | None = None) -> dict:
    """`ambiente` (as variáveis), `registro()` (pastas do OneDrive no registro), `ler` (bytes de um arquivo) e `existe`
    (pasta existe)."""
    if not (_WINDOWS if windows is None else windows):
        return {"nivel": "nao_medido", "servico": None, "fonte": "fora do Windows"}
    amb = os.environ if ambiente is None else ambiente
    registro = registro or _pastas_onedrive_do_registro
    ler, existe = ler or _ler, existe or os.path.isdir
    achados, nao_medidos = [], []
    for var in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        if amb.get(var) and _sob(destino, amb[var]):
            achados.append(("confirmado", "OneDrive", f"variável {var}"))
    try:
        if any(_sob(destino, p) for p in registro()):
            achados.append(("confirmado", "OneDrive", f"registro HKCU\\{_CHAVE_ONEDRIVE}"))
    except (OSError, ImportError) as exc:
        nao_medidos.append(f"OneDrive pelo registro ({type(exc).__name__})")
    for var in ("LOCALAPPDATA", "APPDATA"):
        info = Path(amb[var]) / "Dropbox" / "info.json" if amb.get(var) else None
        if info is None:
            continue
        try:
            bruto = ler(info)
        except FileNotFoundError:
            continue
        except OSError as exc:
            nao_medidos.append(f"Dropbox em %{var}% ({type(exc).__name__})")
            continue
        try:
            if any(_sob(destino, p) for p in _pastas_dropbox(bruto)):
                achados.append(("confirmado", "Dropbox", f"%{var}%\\Dropbox\\info.json"))
        except (ValueError, UnicodeDecodeError):
            nao_medidos.append(f"Dropbox em %{var}% (info.json malformado)")
    if amb.get("LOCALAPPDATA") and existe(Path(amb["LOCALAPPDATA"]) / "Google" / "DriveFS"):
        achados.append(("possivel", "Google Drive para computador", "%LOCALAPPDATA%\\Google\\DriveFS existe; a lista das "
                        "pastas do computador que ele sincroniza não foi lida"))
    if nao_medidos:
        achados.append(("nao_medido", None, "; ".join(nao_medidos)))
    nivel, servico, fonte = min(achados, key=lambda a: NIVEIS.index(a[0]), default=("nenhum_marcador", None, None))
    return {"nivel": nivel, "servico": servico, "fonte": fonte,
            **({"outros": [{"nivel": n, "servico": s} for n, s, _ in achados if (n, s) != (nivel, servico)]}
               if len(achados) > 1 else {})}


def aviso_nuvem(deteccao: dict, *, cifrada: bool, chave_instalada: bool) -> str | None:
    """O texto de W_DESTINO_NA_NUVEM (só para confirmado e possível), com a proposta da cópia cifrada."""
    if deteccao.get("nivel") not in ("confirmado", "possivel"):
        return None
    if deteccao["nivel"] == "confirmado":
        inicio = f"a pasta das cópias é sincronizada com {deteccao['servico']} (confirmado: {deteccao['fonte']})"
    else:
        inicio = (f"a pasta das cópias pode ser sincronizada com {deteccao['servico']} (possível: {deteccao['fonte']})")
    meio = ("; as cópias em claro de todos os projetos sobem para a nuvem, e o programa de sincronização lê cada "
            "arquivo, o que faz o antivírus agir")
    if cifrada:
        fim = "; esta cópia já saiu cifrada"
    elif chave_instalada:
        fim = "; esta cópia saiu em claro (--sem-cifra): refaça-a sem --sem-cifra para ela sair cifrada"
    else:
        fim = ("; proposta: instale a chave da cópia (preparar-maquina.ps1, etapa da chave da 1.7.11) para as cópias "
               "saírem cifradas; tirar a pasta da sincronização é decisão sua")
    return inicio + meio + fim


def aviso_pasta_nova(anterior: dict | None, destino, *, windows: bool | None = None) -> str | None:
    """O texto de W_PROTEGER_PASTA_DAS_COPIAS quando esta é a primeira cópia nesta pasta das cópias: sem registro da
    cópia anterior (ou ilegível), ou com outra pasta de cima. Só no Windows. O titular cola o comando no PowerShell:
    a pasta vai entre aspas simples (`_aspas_powershell`, sem `$(...)` nem crase avaliados); com caractere de controle,
    quebra de linha ou de direção no nome, o aviso sai sem o comando pronto (revisão copia-kit r1-2, defeito 1)."""
    if not (_WINDOWS if windows is None else windows):
        return None
    pasta = Path(os.path.abspath(str(destino))).parent
    antes = (anterior or {}).get("destino")
    if isinstance(antes, str) and antes and _sob(pasta, Path(antes).parent) and _sob(Path(antes).parent, pasta):
        return None
    inicio = "primeira cópia nesta pasta: para as sessões dos projetos não lerem as cópias, rode o preparar-maquina.ps1 "
    if _CONTROLE.search(str(pasta)):
        return (inicio + "da skill com -Backups e a pasta das cópias (o nome dela tem caractere de controle: o comando "
                "pronto não é mostrado; confira o nome da pasta) (fluxo C9)")
    return inicio + f"da skill com -Backups {_aspas_powershell(str(pasta))} (fluxo C9)"
