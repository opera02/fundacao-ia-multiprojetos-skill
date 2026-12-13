"""Escolha de ferramentas do catálogo por projeto (1.7.14; DESENHO-CATALOGO-1.7.14-v2 §3; crítica A-04, A-05, A-17).

Ferramenta do catálogo está liberada a todo projeto; o projeto escolhe, com motivo, sem ficha nem assinatura. A TRILHA
é a fonte da verdade: `ferramenta_escolhida` e `ferramenta_largada` (id, item, versão do catálogo, pino e o SHA-256 do
motivo, nunca o texto: eventos guardam identificadores, não conteúdo) e a escolha efetiva é a REPRODUÇÃO desses eventos
do projeto, conferida contra o catálogo vigente (id existe, liberada, pino igual ao escolhido). O espelho legível
`projects/<p>/ferramentas-escolhidas.json` (motivo e histórico, para pessoas) é gravado na MESMA transação do evento, com
`Pasta` (recusa ligação e vínculo físico, teto de tamanho), e refeito a partir da trilha a cada escolha: entrada dele sem
evento correspondente não vale e aparece como `sem_evento`, e o arquivo ilegível aparece como `espelho_invalido`.
Uma escolha sem `item` vale para todos os itens liberados da ferramenta; `largar` sem `item` solta tudo da ferramenta.
Quem pode ler ou gravar vem de `project_root` (a identidade do lançador): outro projeto é E_ACCESS_DENIED."""

from __future__ import annotations

import hashlib
import json
import re

from . import catalogo, events
from .aberturas_disco import LeituraRecusada, Pasta
from .auth import Policy, resource_project
from .contracts import ValidationError
from .db import transaction
from .projects import project_root

ESPELHO = "ferramentas-escolhidas.json"
ESQUEMA_ESPELHO = "fundacao.escolhas_ferramentas/1"
EV_ESCOLHIDA, EV_LARGADA = "ferramenta_escolhida", "ferramenta_largada"
TETO_ESPELHO = 256 * 1024
HISTORICO_NO_ESPELHO = 400  # a trilha guarda tudo; o espelho, os últimos
EFEITO = {"instalada": "escolhida; vale a partir da próxima sessão do projeto aberta pelo lançador do Ubuntu (no Windows "
                       "fica só registrada: o texto se lê no caminho que `efetivas` mostra)",
          "nao_instalada": "escolhida; falta instalar na fundação (passo único do titular, F4b)",
          "nao_requer": "escolhida; não há o que instalar (método, referência ou recurso que a fundação já traz)"}


def _sha(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def validar_motivo(motivo) -> str:
    """Motivo de 10 a 500 caracteres, numa linha, sem controle nem direção de texto. A mensagem não o repete."""
    if not isinstance(motivo, str) or not 10 <= len(motivo.strip()) <= 500 or len(motivo) != len(motivo.strip()):
        raise ValidationError("motivo obrigatório: de 10 a 500 caracteres, sem espaço nas pontas")
    if catalogo.PROIBIDO.search(motivo):
        raise ValidationError("motivo com quebra de linha, caractere de controle, de direção de texto ou etiqueta Unicode")
    return motivo


def _sha_ok(v) -> bool:
    return isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v) is not None


def eventos_da_escolha(con, projeto: str) -> list[dict]:
    """Os eventos de escolha do projeto, em ordem: a fonte da verdade (nunca o espelho)."""
    linhas = con.execute("SELECT event_id, ts, kind, subject, payload_json FROM event WHERE project_id = ? AND kind IN (?, ?)"
                         " ORDER BY seq", (projeto, EV_ESCOLHIDA, EV_LARGADA)).fetchall()
    return [{**json.loads(r["payload_json"]), "evento": r["event_id"], "em": r["ts"], "kind": r["kind"], "por": r["subject"]}
            for r in linhas]


def reproduzir(eventos: list[dict]) -> dict:
    """O estado depois de repetir os eventos: {(id, item ou ""): evento}. Largar sem item solta a ferramenta toda."""
    estado: dict = {}
    for ev in eventos:
        chave = (ev["id"], ev["item"] or "")
        if ev["kind"] == EV_ESCOLHIDA:
            estado[chave] = ev
        elif ev["item"] is None:
            estado = {k: v for k, v in estado.items() if k[0] != ev["id"]}
        else:
            estado.pop(chave, None)
    return estado


def _itens_da_escolha(t: dict, item: str) -> list[dict]:
    return [i for i in t["itens"] if i["estado"] == "liberada" and (not item or i["id"].partition("/")[2] == item)]


def avaliar(cat: dict, estado: dict) -> tuple[list[dict], list[dict]]:
    """(efetivas, invalidas): cada escolha da reprodução conferida contra o catálogo vigente. Uma escolha sem item vira
    uma linha por item liberado da ferramenta (id, item, regime, instalação, confirmação, cópia e hash do pacote)."""
    efetivas, invalidas = [], []
    for (tid, item), ev in sorted(estado.items()):
        t = catalogo.ferramenta(cat, tid)
        motivo = ("fora_do_catalogo" if t is None else "retirada" if t["estado"] != "liberada"
                  else "versao_mudou" if catalogo.pino(t) != ev["pino"]
                  else "item_indisponivel" if not _itens_da_escolha(t, item) else None)
        if motivo:
            invalidas.append({"id": tid, "item": item or None, "motivo": motivo, "evento": ev["evento"]})
            continue
        for i in _itens_da_escolha(t, item):
            c = i["copia"]
            efetivas.append({"id": tid, "item": i["id"].partition("/")[2], "regime": i["regime"], "instalacao": i["instalacao"],
                             "confirmacao": i["confirmacao"], "caminho_da_copia": c["caminho"] if c else None,
                             "manifesto_do_pacote_sha256": c["manifesto_do_pacote_sha256"] if c else None,
                             "versao_do_catalogo": ev["versao_do_catalogo"], "pino": ev["pino"], "desde": ev["em"],
                             "evento": ev["evento"]})
    return efetivas, invalidas


def _forma_do_espelho(d, projeto: str) -> bool:
    chaves = {"escolhas": {"id", "item", "versao_do_catalogo", "pino", "motivo", "por", "em", "evento"},
              "historico": {"acao", "id", "item", "motivo", "por", "em", "evento"}}
    if not isinstance(d, dict) or set(d) != {"schema_version", "project_id", "escolhas", "historico"}:
        return False
    if d["schema_version"] != ESQUEMA_ESPELHO or d["project_id"] != projeto:
        return False
    return all(isinstance(d[k], list) and len(d[k]) <= 5000 and all(isinstance(x, dict) and set(x) == v for x in d[k])
               and all(isinstance(x["evento"], str) and (x["motivo"] is None or isinstance(x["motivo"], str)) for x in d[k])
               for k, v in chaves.items())


def ler_espelho(pasta, projeto: str) -> tuple[dict | None, str | None]:
    """(espelho, problema): `problema` é None, "ilegivel" (ligação, vínculo físico ou acima do teto) ou "invalido"."""
    try:
        with Pasta(pasta) as p:
            bruto = p.ler(ESPELHO, TETO_ESPELHO)
    except (LeituraRecusada, OSError):
        return None, "ilegivel"
    if bruto is None:
        return None, None
    try:
        dados = json.loads(bruto.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        return None, "invalido"
    return (dados, None) if _forma_do_espelho(dados, projeto) else (None, "invalido")


def sem_evento(espelho: dict | None, eventos: list[dict]) -> list[dict]:
    """Entradas do espelho que a trilha não confirma (evento inexistente ou de outro id/item): não valem."""
    por_evento = {e["evento"]: (e["id"], e["item"]) for e in eventos if e["kind"] == EV_ESCOLHIDA}
    return [{"id": x["id"], "item": x["item"], "evento": x["evento"]} for x in (espelho or {"escolhas": []})["escolhas"]
            if por_evento.get(x["evento"]) != (x["id"], x["item"])]


def _montar_espelho(projeto: str, eventos: list[dict], antigo: dict | None, novos: dict) -> dict:
    textos = {x["evento"]: x["motivo"] for k in ("escolhas", "historico") for x in (antigo or {}).get(k, [])}
    textos.update(novos)

    def motivo(ev):  # só o texto que bate com o SHA-256 da trilha
        t = textos.get(ev["evento"])
        return t if isinstance(t, str) and _sha(t) == ev["motivo_sha256"] else None
    escolhas = [{"id": e["id"], "item": e["item"], "versao_do_catalogo": e["versao_do_catalogo"], "pino": e["pino"],
                 "motivo": motivo(e), "por": e["por"], "em": e["em"], "evento": e["evento"]}
                for e in reproduzir(eventos).values()]
    historico = [{"acao": "escolher" if e["kind"] == EV_ESCOLHIDA else "largar", "id": e["id"], "item": e["item"],
                  "motivo": motivo(e), "por": e["por"], "em": e["em"], "evento": e["evento"]}
                 for e in eventos][-HISTORICO_NO_ESPELHO:]
    return {"schema_version": ESQUEMA_ESPELHO, "project_id": projeto, "escolhas": escolhas, "historico": historico}


def _registrar(cat, con, raiz, principal, projeto, tid, motivo, item, tipo) -> dict:
    """Corpo comum de escolher e largar: autoriza (write), confere e grava o evento e o espelho numa só transação."""
    pasta = project_root(raiz, con, principal, projeto, action="write")
    motivo = validar_motivo(motivo)
    t = catalogo.ferramenta(cat, tid) if isinstance(tid, str) and catalogo.ID.fullmatch(tid) else None
    if t is None and tipo == EV_ESCOLHIDA:
        raise ValidationError("ferramenta fora do catálogo", id=tid if isinstance(tid, str) and len(tid) <= 20 else None)
    if tipo == EV_ESCOLHIDA:
        if t["estado"] != "liberada":
            raise ValidationError("ferramenta retirada do catálogo: não se escolhe", id=tid)
        if item and not _itens_da_escolha(t, item):
            raise ValidationError("item inexistente ou retirado nesta ferramenta", id=tid)
    with transaction(con):
        Policy(con).recheck(principal, "write", resource_project(projeto))
        antes = eventos_da_escolha(con, projeto)
        estado = reproduzir(antes)
        if tipo == EV_LARGADA and not any(k[0] == tid and (not item or k[1] == item) for k in estado):
            raise ValidationError("a ferramenta (ou o item) não está escolhida por este projeto", id=tid)
        payload = {"id": tid, "item": item or None, "versao_do_catalogo": cat["versao_do_catalogo"],
                   "pino": catalogo.pino(t) if t else "", "motivo_sha256": _sha(motivo)}
        ev_id = events.emit(con, tipo, project_id=projeto, subject=principal.principal_id, payload=payload)
        antigo, problema = ler_espelho(pasta, projeto)
        perdidas = sem_evento(antigo, antes)
        novo = _montar_espelho(projeto, eventos_da_escolha(con, projeto), antigo, {ev_id: motivo})
        with Pasta(pasta) as p:
            p.trocar(ESPELHO, (json.dumps(novo, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    return {"evento": ev_id, "descartadas_do_espelho": perdidas, "espelho_estava": problema or "ok", "ferramenta": t}


def _efeito(itens: list[dict]) -> str:
    inst = {i["instalacao"] for i in itens}
    if len(inst) == 1:
        return EFEITO[inst.pop()]
    partes = [EFEITO[k].replace("escolhida; ", "") for k in ("instalada", "nao_instalada", "nao_requer") if k in inst]
    return "escolhida; " + "; ".join(partes)


def escolher(cat, con, raiz, principal, projeto: str, tid: str, motivo: str, item: str | None = None) -> dict:
    r = _registrar(cat, con, raiz, principal, projeto, tid, motivo, item, EV_ESCOLHIDA)
    t = r["ferramenta"]
    itens = _itens_da_escolha(t, item or "")
    saida = {"projeto": projeto, "acao": "escolhida", "id": tid, "item": item, "evento": r["evento"],
             "versao_do_catalogo": cat["versao_do_catalogo"], "pino": catalogo.pino(t), "mensagem": _efeito(itens),
             "itens": [{"item": i["id"].partition("/")[2], "instalacao": i["instalacao"], "confirmacao": i["confirmacao"]}
                       for i in itens], "aviso": catalogo.AVISO}
    if t.get("condicoes_de_uso"):
        saida["condicoes_de_uso"] = t["condicoes_de_uso"]
    if r["descartadas_do_espelho"] or r["espelho_estava"] != "ok":
        saida["espelho"] = {"estava": r["espelho_estava"], "descartadas_sem_evento": r["descartadas_do_espelho"]}
    return saida


def largar(cat, con, raiz, principal, projeto: str, tid: str, motivo: str, item: str | None = None) -> dict:
    r = _registrar(cat, con, raiz, principal, projeto, tid, motivo, item, EV_LARGADA)
    return {"projeto": projeto, "acao": "largada", "id": tid, "item": item, "evento": r["evento"],
            "mensagem": "largada; a escolha fica no histórico e deixa de valer na próxima sessão do projeto"}


def situacao(cat, con, raiz, principal, projeto: str) -> dict:
    """Leitura (read): as efetivas, as que o catálogo vigente não confirma e o que o espelho tem de errado."""
    pasta = project_root(raiz, con, principal, projeto, action="read")
    eventos = eventos_da_escolha(con, projeto)
    efetivas, invalidas = avaliar(cat, reproduzir(eventos))
    espelho, problema = ler_espelho(pasta, projeto)
    return {"projeto": projeto, "versao_do_catalogo": cat["versao_do_catalogo"], "efetivas": efetivas,
            "invalidas": invalidas, "espelho": {"problema": problema, "sem_evento": sem_evento(espelho, eventos)}}


def listar(cat, con, raiz, principal, projeto: str, funcao: str | None = None) -> dict:
    """Leitura (read): as ferramentas do catálogo (com `funcao`, só as dela, mais o `como_escolher`), marcando as que
    este projeto escolheu. Texto do catálogo é descritivo: o aviso fixo vai junto."""
    project_root(raiz, con, principal, projeto, action="read")
    if funcao is not None and funcao not in cat["funcoes"]:
        raise ValidationError("função fora do catálogo", funcoes=sorted(cat["funcoes"]))
    escolhidas = {k[0] for k in reproduzir(eventos_da_escolha(con, projeto))}
    lista = [{"id": t["id"], "nome": t["nome"], "classe": t["classe"], "estado": t["estado"],
              "regimes": sorted({i["regime"] for i in t["itens"]}), "funcoes": t["funcoes"], "resumo": t["resumo"],
              "escolhida": t["id"] in escolhidas}
             for t in cat["ferramentas"] if funcao is None or funcao in t["funcoes"]]
    saida = {"projeto": projeto, "versao_do_catalogo": cat["versao_do_catalogo"], "ferramentas": lista,
             "aviso": catalogo.AVISO}
    if funcao is not None:
        saida["funcao"] = {"nome": funcao, **cat["funcoes"][funcao]}
    return saida


def mostrar(cat, con, raiz, principal, projeto: str, tid: str) -> dict:
    """Leitura (read): a entrada inteira do catálogo, as condições de uso e a escolha deste projeto."""
    project_root(raiz, con, principal, projeto, action="read")
    t = catalogo.ferramenta(cat, tid) if isinstance(tid, str) and catalogo.ID.fullmatch(tid) else None
    if t is None:
        raise ValidationError("ferramenta fora do catálogo")
    efetivas, invalidas = avaliar(cat, reproduzir(eventos_da_escolha(con, projeto)))
    return {"projeto": projeto, "ferramenta": t, "condicoes_de_uso": t.get("condicoes_de_uso", []),
            "escolha_do_projeto": {"efetivas": [e for e in efetivas if e["id"] == tid],
                                   "invalidas": [e for e in invalidas if e["id"] == tid]}, "aviso": catalogo.AVISO}
