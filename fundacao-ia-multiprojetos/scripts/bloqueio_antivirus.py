#!/usr/bin/env python3
"""Leitura bloqueada pelo antivírus do Windows (1.7.12, itens U2 e U8 do desenho DESENHO-COPIA-ATUALIZADOR-1.7.12).

No Windows, `os.open` passa pelo CRT, que traduz o erro do sistema. O 225 (ERROR_VIRUS_INFECTED) e o 226
(ERROR_VIRUS_DELETED) não têm tradução e chegam como `[Errno 22] Invalid argument`, sem `winerror` (medido em 10/11
no Python 3.12.10). Para saber o código real, a sonda abre o arquivo de novo pela API do Windows
(`_winapi.CreateFile`, só leitura), que devolve o `winerror`:

- 225 ou 226: bloqueio CONFIRMADO;
- 2 ou 3 (o arquivo listado sumiu logo depois da leitura, o que acontece na quarentena): bloqueio PROVÁVEL, mas só se a
  âncora do caminho (a unidade, ou a raiz) existe; com a unidade inteira ausente (o HD que caiu) não é antivírus: é disco
  fora, e o erro segue como erro de arquivo (1.7.12, O2b);
- qualquer outro caso (abriu, ou outro código): não é bloqueio, e o erro segue como antes.
A sonda é uma abertura a mais, só no erro e só no Windows; fora dele, só o `winerror` (que lá não existe) vale.

`do_erro_da_cli` reconhece os dois formatos do erro do `backup criar` / `verificar` / `restaurar` do kit:
- novo (kit 1.7.12 em diante): `{"error": {"code": "E_ANTIVIRUS", "message": ..., "bloqueados": [...], "total": N}}`
  ou, com um arquivo só (fora da lista da cópia, por exemplo o manifesto), `caminho`, `winerror` e `certeza`;
- antigo (kit 1.7.11, que a cópia ANTES da próxima liberação ainda roda, porque roda o código da raiz):
  `{"error": {"code": "E_ARQUIVO", "message": "[Errno 22] Invalid argument: '<caminho>'", "tipo": "OSError"}}`. O
  caminho é tirado da mensagem e sondado, só se ficar dentro das pastas dadas.
Se nada casar, devolve None: quem chama segue como antes.

Usado pelo atualizar_fundacao.py e pelo copia_segura.py (que o carrega pelo caminho, só no erro, e segue sem ele se o
arquivo não estiver ao lado). Só biblioteca padrão.
"""

from __future__ import annotations

import ast
import errno
import json
import os
import re
from pathlib import Path

VIRUS = {225: "ERROR_VIRUS_INFECTED", 226: "ERROR_VIRUS_DELETED"}
SUMIU = (2, 3)  # ERROR_FILE_NOT_FOUND, ERROR_PATH_NOT_FOUND: o arquivo listado sumiu (quarentena)
GENERIC_READ, OPEN_EXISTING, ATRIBUTO_NORMAL, COMPARTILHAR_TUDO = 0x80000000, 3, 0x80, 7
# FILE_FLAG_OPEN_REPARSE_POINT: abre a própria ligação, sem segui-la. Um arquivo da mensagem trocado por ligação (para
# um caminho de rede, por exemplo) não leva a sonda para o destino. Num arquivo sem ligação, a flag não deveria mudar
# a abertura (0, 2 e 3 medidos com ela); o 225 com ela, num arquivo de fato bloqueado, não foi medido. Revisão da
# 1.7.12, rodada 1.
SEM_SEGUIR_LIGACAO = 0x00200000
CONFIRMADO, PROVAVEL = "confirmado", "provavel"
MAX_BLOQUEADOS = 200
_ERRNO22 = re.compile(r"\[Errno 22\][^:]*:\s*(?P<q>'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\")")


def winerror_real(caminho) -> int | None:
    """O código do Windows ao abrir `caminho` para leitura pela API do sistema, sem seguir ligação: 0 se abriu (e
    fecha na hora; uma ligação abre a si mesma), o `winerror` se não abriu, None fora do Windows ou sem `_winapi`."""
    if os.name != "nt":
        return None
    try:
        import _winapi
    except ImportError:
        return None
    try:
        alca = _winapi.CreateFile(str(caminho), GENERIC_READ, COMPARTILHAR_TUDO, 0, OPEN_EXISTING,
                                  ATRIBUTO_NORMAL | SEM_SEGUIR_LIGACAO, 0)
    except OSError as exc:
        return getattr(exc, "winerror", None)
    _winapi.CloseHandle(alca)
    return 0


def _achado(caminho, nivel: str, codigo) -> dict:
    return {"caminho": str(caminho), "nivel": nivel, "winerror": codigo}


def classificar(caminho, exc: OSError | None = None, sonda=None, unidade=None) -> dict | None:
    """O bloqueio de leitura de `caminho`, se houver: {"caminho", "nivel" (confirmado | provavel), "winerror"}.
    `exc` é o erro da abertura (None quando só se sabe que foi `[Errno 22]`, como na mensagem do kit antigo). `sonda`
    substitui `winerror_real` e `unidade` substitui `_unidade_responde` (testes); sem a sonda, só no Windows. O código 2
    ou 3 só é bloqueio provável se a unidade do caminho responde: sem ela, o disco caiu (None)."""
    winerror = getattr(exc, "winerror", None) if exc is not None else None
    if winerror in VIRUS:
        return _achado(caminho, CONFIRMADO, winerror)
    if exc is not None and (getattr(exc, "errno", None) != errno.EINVAL or winerror):
        return None
    if sonda is None:
        sonda = winerror_real if os.name == "nt" else None
    if sonda is None:
        return None
    try:
        codigo = sonda(caminho)
    except Exception:  # noqa: BLE001 — a sonda é só diagnóstico: falhar nela não muda o erro original
        return None
    if codigo in VIRUS:
        return _achado(caminho, CONFIRMADO, codigo)
    if codigo in SUMIU:
        try:
            presente = (unidade or _unidade_responde)(caminho)
        except Exception:  # noqa: BLE001 — conferir a unidade é só diagnóstico: sem resposta, não se afirma o antivírus
            presente = False
        return _achado(caminho, PROVAVEL, codigo) if presente else None
    return None


def _unidade_responde(caminho) -> bool:
    """A âncora de `caminho` (a unidade, a raiz ou o compartilhamento) existe. Âncora vazia (um caminho do Windows lido no
    Linux, ou relativo) não é checada: vale como existente. Só existência, sem abrir nem ler (1.7.12, O2b)."""
    ancora = Path(str(caminho)).anchor
    return not ancora or os.path.exists(ancora)


def frase(achado: dict) -> str:
    """O bloqueio em português simples, sem o caminho."""
    if achado.get("nivel") == CONFIRMADO:
        return "o antivírus bloqueou a leitura (código " + str(achado.get("winerror")) + ")"
    if achado.get("nivel") == PROVAVEL:
        return ("provavelmente o antivírus bloqueou a leitura (o arquivo sumiu logo depois: código "
                + str(achado.get("winerror")) + ")")
    return "o antivírus bloqueou a leitura"


def _normal(caminho) -> str:
    return os.path.normcase(os.path.abspath(str(caminho)))


def dentro(caminho, pastas) -> bool:
    """`caminho` é uma das `pastas` ou fica dentro de uma delas (pelo texto do caminho absoluto, sem seguir ligação)."""
    alvo = _normal(caminho)
    for pasta in pastas or ():
        base = _normal(pasta)
        if alvo == base or alvo.startswith(base.rstrip(os.sep) + os.sep):
            return True
    return False


def _ultimo_erro(texto: str):
    """O último objeto JSON com `error` nas linhas do stderr; None se nenhuma linha for JSON assim."""
    for linha in reversed((texto or "").strip().splitlines()):
        try:
            dados = json.loads(linha)
        except ValueError:
            continue
        if isinstance(dados, dict) and "error" in dados:
            return dados["error"]
    return None


def _caminho_do_item(item) -> str | None:
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        for chave in ("caminho", "path", "rel", "arquivo"):
            if isinstance(item.get(chave), str):
                return item[chave]
    return None


def bloqueados_do_kit(lista, total=None) -> dict:
    """A lista `bloqueados` do kit novo (texto ou objeto por item), normalizada e com o total."""
    itens = []
    for item in (lista if isinstance(lista, list) else [])[:MAX_BLOQUEADOS]:
        caminho = _caminho_do_item(item)
        if caminho:
            extra = {k: item[k] for k in ("winerror", "nivel") if isinstance(item, dict) and k in item}
            itens.append({"caminho": caminho, **extra})
    return {"formato": "novo", "bloqueados": itens,
            "total": total if isinstance(total, int) else len(lista if isinstance(lista, list) else [])}


def do_erro_da_cli(texto: str, dentro_de=(), sonda=None) -> dict | None:
    """O bloqueio pelo antivírus no stderr do kit, nos dois formatos (veja o cabeçalho); None se não for isso.
    `dentro_de`: as únicas pastas onde a sonda pode abrir o caminho tirado da mensagem antiga."""
    info = _ultimo_erro(texto)
    if info is None:
        if '"E_ANTIVIRUS"' in (texto or ""):  # a linha foi cortada no começo: o código aparece, a lista não
            return {"formato": "novo", "bloqueados": [], "total": None, "truncado": True}
        return None
    if not isinstance(info, dict):
        return None
    if info.get("code") == "E_ANTIVIRUS":
        lista = info.get("bloqueados")
        if not isinstance(lista, list) and isinstance(info.get("caminho"), str):  # um arquivo só (ex.: o manifesto)
            lista = [{"caminho": info["caminho"], **({"winerror": info["winerror"]} if "winerror" in info else {}),
                      **({"nivel": info["certeza"]} if info.get("certeza") in (CONFIRMADO, PROVAVEL) else {})}]
        return {**bloqueados_do_kit(lista, info.get("total")), "mensagem": str(info.get("message") or "")[:600]}
    if info.get("code") != "E_ARQUIVO":
        return None
    m = _ERRNO22.search(str(info.get("message") or ""))
    if not m:
        return None
    try:
        caminho = ast.literal_eval(m.group("q"))
    except (ValueError, SyntaxError):
        return None
    if not isinstance(caminho, str) or not os.path.isabs(caminho) or not dentro(caminho, dentro_de):
        return None
    achado = classificar(caminho, None, sonda)
    if achado is None:
        return None
    return {"formato": "antigo", "bloqueados": [achado], "total": 1}
