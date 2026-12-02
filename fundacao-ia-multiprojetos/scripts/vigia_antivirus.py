#!/usr/bin/env python3
r"""Vigia do antivírus do Windows (Microsoft Defender) nas execuções longas da fundação (1.7.12, item U6 do desenho
DESENHO-COPIA-ATUALIZADOR-1.7.12).

Lê, sem administrador, o registro operacional do Defender (`wevtutil qe`, só leitura, por lista de argumentos, sem
shell, com a entrada fechada e prazo de 60 s) desde uma hora dada, e avalia os eventos contra as pastas vigiadas (a
raiz da fundação, a pasta das cópias, o preparo local e o ensaio). Decisão do coordenador da 1.7.12:

- PARA (quem chama decide parar, e só antes de tocar a raiz):
  - detecção (eventos 1116 a 1119) com o caminho dentro de uma pasta vigiada, sem restauração da quarentena (1009)
    posterior do mesmo caminho;
  - exclusão de pasta retirada (5007, `Exclusions\Paths`) que cobre uma pasta vigiada (a própria, uma de cima ou uma
    de dentro, como a pasta marcada de um projeto);
  - permissão de ameaça retirada ou mudada (5007, `Threats\ThreatIDDefaultAction`): a proteção de que a execução
    depende para não pôr em quarentena um arquivo já liberado.
- SÓ AVISA (vai para o registro): os demais 5007 (exclusão acrescentada, exclusão temporária, de processo ou de
  extensão, chaves de proteção), a proteção em tempo real desligada (5001), a restauração da quarentena (1009), a
  detecção fora das pastas vigiadas (sem o caminho, que não é da fundação), a detecção já restaurada e a leitura que
  chegou ao teto de eventos. Detecção cujo processo é um programa de sincronização com a nuvem (Google Drive, OneDrive,
  Dropbox) acrescenta o serviço em `nuvem`: é a prova de que a pasta é sincronizada. Privacidade: exclusão que não
  cobre pasta vigiada vai sem o caminho (só o tipo), e a chave de configuração vai só pelo nome final.
- NÃO MEDIDO: fora do Windows, sem `wevtutil`, com erro, prazo ou XML ilegível. Não medido nunca vira "nenhum
  evento", e não para nada.
- MEDIDO EM PARTE: a leitura chegou ao teto (MAXIMO eventos, os mais novos primeiro); os mais antigos da janela
  ficaram fora. Vai com `parcial` e o `motivo`; o `codigo` diz só o que foi lido.

Limites (registre sempre): o formato do valor do campo `Path` dos eventos 1116 e 1117 (prefixo `file:_`, vários
caminhos separados por `;`, `->` para o que está dentro de um arquivo compactado) e o do 5007 (`<chave> = <valor>`)
vêm de conhecimento geral, não conferidos num evento real deste PC; a mensagem e os campos mudam entre versões do
Defender, e campo ausente vira aviso, nunca parada. Sem `/uni:true` (não medido), um nome de arquivo fora do ASCII pode
chegar com `?`; o começo do caminho (a pasta vigiada) continua a casar.

Nenhum teste lê os eventos reais: a execução do `wevtutil` é injetável (`executar`). O `wevtutil` roda pelo caminho
completo da pasta do sistema (`%SystemRoot%\System32`), nunca pelo nome solto, que o Windows procuraria antes na pasta
atual. Só biblioteca padrão.

Linha de comando, saída JSON; códigos: 0 nada que pare (no que foi lido) · 1 achado que para · 3 não medido · 2 uso
incorreto. A hora tem de trazer o fuso (`Z` ou `-03:00`): sem ele, é recusada (hora local lida como UTC perderia
horas de eventos):
  python vigia_antivirus.py situacao --desde <ISO com fuso> --vigiar <pasta> [--vigiar <pasta> ...]
"""

from __future__ import annotations

import argparse
import json
import locale
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

CANAL = "Microsoft-Windows-Windows Defender/Operational"
DETECCOES = (1116, 1117, 1118, 1119)
RESTAURACAO, TEMPO_REAL_DESLIGADO, CONFIGURACAO = 1009, 5001, 5007
IDS = (RESTAURACAO, *DETECCOES, TEMPO_REAL_DESLIGADO, CONFIGURACAO)
PRAZO_S = 60
MAXIMO = 2000  # eventos por leitura (os mais novos primeiro); no teto, aviso de leitura truncada
SINCRONIZADORES = {"googledrivefs.exe": "Google Drive", "onedrive.exe": "OneDrive", "dropbox.exe": "Dropbox"}
NAO_MEDIDO, PARA, NADA = 3, 1, 0
_NS = re.compile(r"^\{[^}]*\}")
_DECLARACAO = re.compile(r"<\?xml[^>]*\?>")
_PREFIXO = re.compile(r"^[A-Za-z]+:_")
_HORA = re.compile(r"(\d{4})-(\d\d)-(\d\d)[T ](\d\d):(\d\d):(\d\d)(?:\.(\d+))?")
_EXCLUSAO = re.compile(r"\\Exclusions\\(?P<tipo>[^\\]+)\\(?P<valor>.+)$", re.I)
_PERMISSAO = re.compile(r"\\ThreatIDDefaultAction\\(?P<valor>[^\\]+)$", re.I)
BARRA = chr(92)


def utc(valor) -> datetime:
    """`datetime` com fuso UTC a partir de um `datetime` ou de texto ISO (sem fuso: UTC). ValueError se inválido."""
    if isinstance(valor, datetime):
        data = valor
    else:
        data = datetime.fromisoformat(str(valor).strip().replace("Z", "+00:00"))
    return (data if data.tzinfo else data.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)


def utc_com_fuso(texto) -> datetime:
    """A hora digitada (linha de comando) em UTC; ValueError se for inválida ou vier sem fuso: a hora local do Windows
    (UTC-3 no Brasil) lida como UTC deixaria de fora as primeiras horas de eventos."""
    data = datetime.fromisoformat(str(texto).strip().replace("Z", "+00:00"))
    if data.tzinfo is None:
        raise ValueError("hora sem fuso")
    return data.astimezone(timezone.utc)


EXEMPLO_DE_HORA = "2026-11-10T09:00:00-03:00 (hora de Brasília) ou 2026-11-10T12:00:00Z (UTC)"


def wevtutil() -> str:
    """O `wevtutil.exe` da pasta do sistema, pelo caminho completo (o nome solto passaria pela pasta atual)."""
    return os.path.join(os.environ.get("SYSTEMROOT") or r"C:\Windows", "System32", "wevtutil.exe")


def iso(data: datetime) -> str:
    """Hora UTC no formato das comparações (texto ordenável): 2026-11-10T09:24:13.123456Z."""
    return utc(data).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _hora_do_evento(texto) -> str | None:
    m = _HORA.match(texto or "")
    if not m:
        return None
    a, mes, d, h, mi, s, fracao = m.groups()
    return f"{a}-{mes}-{d}T{h}:{mi}:{s}.{(fracao or '0')[:6].ljust(6, '0')}Z"


def consulta(desde) -> str:
    """O XPath do `wevtutil qe`: os eventos vigiados desde a hora dada (UTC, em milissegundos)."""
    ids = " or ".join("EventID=" + str(i) for i in IDS)
    return ("*[System[(" + ids + ") and TimeCreated[@SystemTime>='" + utc(desde).strftime("%Y-%m-%dT%H:%M:%S.")
            + f"{utc(desde).microsecond // 1000:03d}" + "Z']]]")


def argumentos(desde) -> list:
    """A lista de argumentos do `wevtutil` (sem shell, pelo caminho completo): os mais novos primeiro, até MAXIMO,
    em XML."""
    return [wevtutil(), "qe", CANAL, "/q:" + consulta(desde), "/f:xml", "/rd:true", "/c:" + str(MAXIMO)]


def _decodificar(bruto: bytes) -> str:
    if bruto.count(b"\x00") > len(bruto) // 4:
        return bruto.decode("utf-16-le", "replace")
    try:
        return bruto.decode("utf-8")
    except UnicodeDecodeError:
        return bruto.decode(locale.getpreferredencoding(False) or "latin-1", "replace")


def _executar(args: list) -> tuple:
    r = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, timeout=PRAZO_S)
    return r.returncode, _decodificar(r.stdout or b"")


def _local(tag: str) -> str:
    return _NS.sub("", tag or "")


def interpretar(texto: str) -> list:
    """Os eventos da saída XML do `wevtutil` (uma sequência de <Event> sem raiz): {"id", "hora", "dados"}. Evento sem
    id ou sem hora legível fica fora. ValueError (ou ET.ParseError) se o XML não for legível."""
    raiz = ET.fromstring("<Eventos>" + _DECLARACAO.sub("", texto or "") + "</Eventos>")
    eventos = []
    for ev in raiz:
        if _local(ev.tag) != "Event":
            continue
        ident, hora, dados = None, None, {}
        for bloco in ev:
            nome = _local(bloco.tag)
            if nome == "System":
                for campo in bloco:
                    if _local(campo.tag) == "EventID" and (campo.text or "").strip().isdigit():
                        ident = int(campo.text.strip())
                    elif _local(campo.tag) == "TimeCreated":
                        hora = _hora_do_evento(campo.get("SystemTime"))
            elif nome == "EventData":
                for campo in bloco:
                    if _local(campo.tag) == "Data" and campo.get("Name"):
                        dados[campo.get("Name")] = (campo.text or "").strip()
        if ident is not None and hora:
            eventos.append({"id": ident, "hora": hora, "dados": dados})
    return eventos


def normalizar(caminho) -> str:
    r"""Caminho do Windows comparável: barras invertidas, sem o prefixo `\\?\`, sem barra no fim, sem caixa."""
    texto = str(caminho or "").strip().replace("/", BARRA)
    if texto.startswith(BARRA * 2 + "?" + BARRA):
        texto = texto[4:]
    return texto.rstrip(BARRA).casefold()


def dentro(caminho: str, pasta: str) -> bool:
    r"""Os dois já normalizados: `caminho` é `pasta` ou fica dentro dela (`E:\raiz` não contém `E:\raiz2`)."""
    return bool(pasta) and (caminho == pasta or caminho.startswith(pasta + BARRA))


def caminhos(valor) -> list:
    """Os caminhos do campo `Path` de um evento: sem o prefixo do tipo (`file:_`), um por `;`, e de um arquivo
    compactado só o próprio arquivo (antes de `->`)."""
    saida = []
    for parte in re.split(r";\s*", str(valor or "")):
        parte = _PREFIXO.sub("", parte.strip()).split("->", 1)[0].strip()
        if parte:
            saida.append(parte)
    return saida


def _chave(valor) -> tuple:
    r"""`HKLM\...\Paths\E:\X = 0x0` -> (chave, valor); vazio -> (None, None)."""
    texto = str(valor or "").strip()
    if not texto:
        return None, None
    chave, _sep, dado = texto.rpartition(" = ") if " = " in texto else (texto, "", "")
    return chave.strip(), dado.strip()


def _processo(valor) -> str:
    return str(valor or "").replace("/", BARRA).rsplit(BARRA, 1)[-1].strip().casefold()


def _cobre(tipo: str, pasta: str, vigiadas: list) -> bool:
    """A exclusão de pasta (`Paths`) é uma pasta vigiada, uma de cima ou uma de dentro dela."""
    return tipo.casefold() == "paths" and any(dentro(normalizar(pasta), v) or dentro(v, normalizar(pasta))
                                              for v in vigiadas)


def _nome_da_chave(chave: str) -> str:
    r"""Só o nome final da chave do registro (`...\Real-Time Protection\DisableRealtimeMonitoring` ->
    `DisableRealtimeMonitoring`); de uma exclusão, só o tipo (`Exclusions\Paths`): o valor dela é um caminho."""
    exc = _EXCLUSAO.search(chave or "")
    if exc:
        return "Exclusions" + BARRA + exc.group("tipo")[:40]
    return (chave or "").rsplit(BARRA, 1)[-1][:80]


def _configuracao(base: dict, dados: dict, vigiadas: list) -> tuple:
    """(PARA ou None, achado) de um evento 5007. O caminho de uma exclusão só vai para o achado quando ela cobre uma
    pasta vigiada (é da fundação); a de fora vai só com o tipo, e a chave mudada, só com o nome final."""
    velha, valor_velho = _chave(dados.get("Old Value"))
    nova, valor_novo = _chave(dados.get("New Value"))
    if velha is None and nova is None:
        return None, {**base, "regra": "configuracao_sem_valores"}
    exc_velha = _EXCLUSAO.search(velha or "")
    if exc_velha and velha != nova:
        tipo, pasta = exc_velha.group("tipo"), exc_velha.group("valor")
        if _cobre(tipo, pasta, vigiadas):
            return PARA, {**base, "regra": "exclusao_retirada", "tipo": tipo, "exclusao": pasta}
        return None, {**base, "regra": "exclusao_retirada_fora", "tipo": tipo}
    perm_velha = _PERMISSAO.search(velha or "")
    if perm_velha and (velha != nova or valor_velho != valor_novo):
        return PARA, {**base, "regra": "permissao_de_ameaca_mudada", "ameaca_id": perm_velha.group("valor"),
                      "valor_antes": valor_velho, "valor_depois": valor_novo if nova == velha else None}
    exc_nova = _EXCLUSAO.search(nova or "")
    if exc_nova and velha != nova:
        tipo, pasta = exc_nova.group("tipo"), exc_nova.group("valor")
        return None, {**base, "regra": "exclusao_acrescentada", "tipo": tipo,
                      **({"exclusao": pasta} if _cobre(tipo, pasta, vigiadas) else {})}
    return None, {**base, "regra": "configuracao_mudada", "chave": _nome_da_chave(nova or velha or "")}


def avaliar(eventos: list, vigiadas) -> dict:
    """{"para": [...], "avisos": [...], "nuvem": [serviços]} dos eventos contra as pastas vigiadas (veja o
    cabeçalho). Detecção fora das pastas vigiadas vai sem o caminho: ele não é da fundação."""
    vig = [normalizar(v) for v in vigiadas if str(v or "").strip()]
    restauradas: dict = {}
    for e in eventos:
        if e["id"] == RESTAURACAO:
            for c in caminhos(e["dados"].get("Path")):
                restauradas.setdefault(normalizar(c), []).append(e["hora"])
    para, avisos, nuvem = [], [], set()
    for e in sorted(eventos, key=lambda x: x["hora"]):
        ident, dados, base = e["id"], e["dados"], {"id": e["id"], "hora": e["hora"]}
        if ident in DETECCOES:
            processo = _processo(dados.get("Process Name"))
            if processo in SINCRONIZADORES:
                nuvem.add(SINCRONIZADORES[processo])
            lista = caminhos(dados.get("Path"))
            nossos = [c for c in lista if any(dentro(normalizar(c), v) for v in vig)]
            if not lista:
                avisos.append({**base, "regra": "deteccao_sem_caminho"})
                continue
            if not nossos:
                avisos.append({**base, "regra": "deteccao_fora_das_pastas", "processo": processo or None})
                continue
            item = {**base, "ameaca": dados.get("Threat Name") or None, "processo": processo or None,
                    "acao": dados.get("Action Name") or None}
            pendentes = [c for c in nossos if not any(h > e["hora"] for h in restauradas.get(normalizar(c), []))]
            if pendentes:
                para.append({**item, "regra": "deteccao_na_pasta_vigiada", "caminhos": pendentes})
            else:
                avisos.append({**item, "regra": "deteccao_ja_restaurada", "caminhos": nossos})
        elif ident == CONFIGURACAO:
            decisao, achado = _configuracao(base, dados, vig)
            (para if decisao == PARA else avisos).append(achado)
        elif ident == TEMPO_REAL_DESLIGADO:
            avisos.append({**base, "regra": "tempo_real_desligado"})
        elif ident == RESTAURACAO:
            nossos = [c for c in caminhos(dados.get("Path")) if any(dentro(normalizar(c), v) for v in vig)]
            avisos.append({**base, "regra": "restaurado_da_quarentena", **({"caminhos": nossos} if nossos else {})})
    return {"para": para, "avisos": avisos, "nuvem": sorted(nuvem)}


def ler(desde, executar=None, sistema: str | None = None) -> dict:
    """Os eventos vigiados desde `desde`: {"medido": True, "eventos", "truncado"} ou {"medido": False, "motivo"}."""
    if (sistema or os.name) != "nt":
        return {"medido": False, "motivo": "fora do Windows: o Defender não é lido aqui (não medido)"}
    args = argumentos(desde)
    try:
        if executar is None:
            if not os.path.isfile(args[0]):
                return {"medido": False, "motivo": "wevtutil não encontrado na pasta do sistema (não medido)"}
            codigo, texto = _executar(args)
        else:
            codigo, texto = executar(args)
    except subprocess.TimeoutExpired:
        return {"medido": False, "motivo": f"o wevtutil não respondeu em {PRAZO_S} s (não medido)"}
    except OSError as exc:
        return {"medido": False, "motivo": f"o wevtutil não rodou ({type(exc).__name__}; não medido)"}
    if codigo != 0:
        return {"medido": False, "motivo": f"o wevtutil terminou com o código {codigo} (não medido)"}
    try:
        eventos = interpretar(texto)
    except (ValueError, ET.ParseError):
        return {"medido": False, "motivo": "a saída do wevtutil não é XML legível (não medido)"}
    limite = iso(desde)
    return {"medido": True, "truncado": len(eventos) >= MAXIMO,
            "eventos": [e for e in eventos if e["hora"] >= limite]}


def situacao(desde, vigiar, executar=None, sistema: str | None = None) -> dict:
    """A leitura avaliada, com `codigo`: 0 nada que pare no que foi lido, 1 achado que para, 3 não medido. No teto de
    eventos, `parcial` e o `motivo` dizem "medido em parte": os mais antigos da janela ficaram fora."""
    res = {"desde": iso(desde), "lido_em": iso(datetime.now(timezone.utc)), "vigiadas": [str(v) for v in vigiar]}
    leitura = ler(desde, executar, sistema)
    if not leitura["medido"]:
        return {**res, "medido": False, "motivo": leitura["motivo"], "para": [], "avisos": [], "nuvem": [],
                "codigo": NAO_MEDIDO}
    av = avaliar(leitura["eventos"], vigiar)
    parcial = {}
    if leitura["truncado"]:
        av["avisos"].append({"regra": "leitura_truncada", "maximo": MAXIMO})
        mais_antigo = min((e["hora"] for e in leitura["eventos"]), default=None)
        parcial = {"parcial": True, "motivo": "medido em parte: a leitura chegou ao teto de " + str(MAXIMO)
                   + " eventos, e os anteriores a " + str(mais_antigo) + " ficaram fora (uma detecção ali não seria "
                   "vista)"}
    return {**res, "medido": True, **parcial, "eventos": len(leitura["eventos"]), **av,
            "codigo": PARA if av["para"] else NADA}


def frase(achado: dict) -> str:
    """Um achado em português simples (para a mensagem de parada)."""
    regra, quando = achado.get("regra"), " (evento " + str(achado.get("id")) + ", " + str(achado.get("hora")) + ")"
    if regra == "deteccao_na_pasta_vigiada":
        return ("o antivírus detectou " + str(achado.get("ameaca") or "uma ameaça") + " em "
                + "; ".join(achado.get("caminhos", [])[:3]) + quando)
    if regra == "exclusao_retirada":
        return "a exclusão do antivírus para " + str(achado.get("exclusao")) + " foi retirada" + quando
    if regra == "permissao_de_ameaca_mudada":
        return ("a permissão do antivírus para a ameaça " + str(achado.get("ameaca_id")) + " foi retirada ou mudada"
                + quando)
    return str(regra) + quando


def main(argv: list | None = None) -> int:
    for fluxo in (sys.stdout, sys.stderr):
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="vigia_antivirus.py", allow_abbrev=False,
                                 description="Lê e avalia os eventos do antivírus do Windows (só leitura).")
    sub = ap.add_subparsers(dest="acao", required=True)
    s = sub.add_parser("situacao", allow_abbrev=False)
    s.add_argument("--desde", required=True, help="hora ISO com fuso a partir da qual os eventos contam, por exemplo "
                   + EXEMPLO_DE_HORA)
    s.add_argument("--vigiar", action="append", required=True, help="pasta vigiada (repita para várias)")
    args = ap.parse_args(argv)
    try:
        desde = utc_com_fuso(args.desde)
    except ValueError:
        ap.error("--desde precisa ser uma hora ISO com fuso, por exemplo " + EXEMPLO_DE_HORA)
    res = situacao(desde, args.vigiar)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return res["codigo"]


if __name__ == "__main__":
    raise SystemExit(main())
