"""Ensaios do roteamento de LLMs (`rota ensaio`) e provas de 0 despacho (`rota provar`) — 1.7.12, lote ROT-R4.

`rota ensaio --roteiro curto|piloto --decisao <registro.json> [--real]`:
- antes de tudo, as pré-condições (cada uma recusa com código 3 e diz o motivo; ver `precondicoes`): registro no
  formato, com o SHA-256 do roteiro e do gabarito iguais aos do kit; política em `/2`, rotas ligadas, `max_calls` igual
  ao do registro e saldo igual às chamadas do roteiro na rota; identidade do lançador = titular da política (vem do
  lançador, nunca de argumento); nenhuma chave de API no ambiente na rota de assinatura; nunca o tipo `sigiloso`;
  só o projeto `fundacao-de-ia`; rota local só com gerador registrado; registro nunca reusado;
- sem `--real`: tudo com dublês (eco do pedido) dentro de uma transação desfeita no fim — 0 despachos, nada fica na
  trilha nem na política; mostra o que sairia, incluindo o desligamento e a prova dele;
- com `--real`: despacha SÓ pelo roteador (core/routing.py) e pelos adaptadores do kit (adapters/cli.py e
  adapters/local.py), um alvo por passo; grava a evidência antes e depois de cada chamada; para na primeira falha
  inesperada; nunca repete chamada; no fim, se o registro pedir, desliga a rota (evento `rota_desligada` na trilha) e
  roda a prova de desligamento.
`rota provar`: para cada tipo de tarefa da política da raiz, para o titular e para outra pessoa, triagem e chamada com
adaptadores ESPIÕES (nunca provedor), numa transação desfeita; grava
`evidence/provedores/prova-negativa-1712-<data>.json`.
Os IDs de modelo vêm só do registro da decisão. O gerador do modelo local é montado fora do kit
(`registrar_gerador_local`): o kit não carrega modelo nem importa biblioteca de terceiros."""

from __future__ import annotations

import copy
import os
import secrets
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from . import decisao_rotas as dr
from .adapters.base import ProviderRequest
from .core import events, routing
from .core.auth import Policy, Principal, resource_project
from .core.canon import sha256_bytes, sha256_text
from .core.contracts import FundacaoError
from .core.gastos_rotas import route_spending_exact
from .core.migracao_rotas import _gravar
from .core.politica_rotas import validar_politica

PASTA = "evidence/provedores"
ARQUIVO_POLITICA = "registry/route_policy.json"
EVIDENCIA = {"curto": "ensaio-curto-1712", "piloto": "piloto-1712"}
_GERADOR_LOCAL: dict = {}


def registrar_gerador_local(gerador, *, pasta: Path | None = None, manifesto: Path | None = None) -> None:
    """Quem monta o gerador do modelo local NA RAIZ o entrega aqui, no mesmo processo, antes de chamar a CLI."""
    _GERADOR_LOCAL.clear()
    if gerador is not None:
        _GERADOR_LOCAL.update(gerador=gerador, pasta=pasta, manifesto=manifesto)


def adaptadores_reais(reg: dict) -> dict:
    """Só os adaptadores que o kit já tem; nenhum caminho de chamada novo."""
    from .adapters.cli import ClaudeCLIProvider, CodexCLIProvider
    from .adapters.local import LocalModelProvider
    rota = reg["rota"]
    adaptadores = {(rota, dr.PROVEDOR_A): ClaudeCLIProvider(route=rota)}
    if reg["provedor_b"] == "codex-cli":
        adaptadores[(rota, "codex-cli")] = CodexCLIProvider(route=rota, isolamento_leitura=reg["isolamento_leitura"])
    else:
        adaptadores[("local", "local")] = LocalModelProvider(
            _GERADOR_LOCAL.get("gerador"), pasta=_GERADOR_LOCAL.get("pasta"), manifesto=_GERADOR_LOCAL.get("manifesto"))
    return adaptadores


FABRICA_REAL = adaptadores_reais  # os testes trocam por dublês; a CLI usa esta


@contextmanager
def sem_gravar(con):
    """Tudo o que o roteador gravar aqui dentro é desfeito no fim (a trilha e as reservas não mudam). Transação já
    aberta é recusada: o que o roteador gravasse ficaria para o chamador confirmar."""
    if con.in_transaction:
        raise FundacaoError("sem_gravar exige a conexão fora de transação (nada pode ficar para confirmar depois)")
    con.execute("BEGIN IMMEDIATE")
    try:
        yield con
    finally:
        if con.in_transaction:
            con.execute("ROLLBACK")


def _hoje() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def precondicoes(raiz, con, me: Principal, reg, sha_reg, nome, roteiro, sha_r, sha_g, policy, ambiente) -> list[str]:
    m = []
    if reg["roteiro"] != nome:
        m.append(f"o registro é do roteiro {reg['roteiro']}, não de {nome}")
    if reg["sha256_roteiro"] != sha_r:
        m.append("SHA-256 do roteiro difere do registro: o roteiro do kit não é o que o titular aprovou")
    if reg["sha256_gabarito"] != sha_g:
        m.append("SHA-256 do gabarito difere do registro: o gabarito do kit não é o que o titular aprovou")
    m += dr.conferir_com_roteiro(reg, roteiro)
    if policy.get("schema_version") != "fundacao.route/2":
        m.append("a política da raiz não está em fundacao.route/2 (rode antes `rota migrar`)")
    usadas = {dr.rota_do_provedor(reg["rota"], reg["provedor_b"], p["provedor"])[0] for p in roteiro["passos"]}
    for rota in sorted(usadas):
        if (policy["routes"].get(rota) or {}).get("enabled") is not True:
            m.append(f"a rota {rota} está desligada na política")
    teto = (policy["routes"].get(reg["rota"]) or {}).get("max_calls")
    if teto != reg["max_calls"]:
        m.append(f"max_calls da política ({teto}) difere do registro ({reg['max_calls']})")
    else:
        saldo = teto - route_spending_exact(con, reg["rota"])[1]
        if saldo != reg["chamadas_autorizadas"]:
            m.append(f"saldo de chamadas da rota ({saldo}) difere das chamadas do roteiro "
                     f"({reg['chamadas_autorizadas']})")
    if not policy.get("titular") or me.principal_id != policy["titular"]:
        m.append("a identidade do lançador não é o titular da política (ela vem do lançador, nunca de argumento)")
    if reg["rota"] == "cli_assinatura" and dr.chaves_no_ambiente(ambiente):
        m.append("chave de API no ambiente na rota de assinatura (a CLI cobraria créditos de API): tire "
                 + ", ".join(dr.chaves_no_ambiente(ambiente)))
    autorizacao = Policy(con)
    if not autorizacao.allowed(me.principal_id, "use", resource_project(reg["projeto"])):
        m.append(f"o lançador não tem uso do projeto {reg['projeto']} (dados fictícios só pelo serviço)")
    if reg["desligar_no_fim"] and not autorizacao.allowed(me.principal_id, "admin", "foundation"):
        m.append("desligar a rota no fim é ato da administração: o lançador não tem admin da fundação")
    if reg["provedor_b"] == "local" and not _GERADOR_LOCAL:
        m.append("rota local sem gerador registrado: o gerador do modelo local é montado na raiz "
                 "(ensaios_rotas.registrar_gerador_local); o kit não carrega modelo")
    if dr.registro_ja_usado(raiz, sha_reg):
        m.append("este registro já foi usado num ensaio real: nenhuma chamada se repete; grave um registro novo")
    if not m:
        for passo in roteiro["passos"]:
            problemas = validar_politica(dr.politica_do_passo(policy, reg, roteiro, passo)[0])
            m += [f"passo {passo['n']}: {e}" for e in problemas]
    return m


class _Evidencia:
    """Real: arquivo reservado de forma exclusiva e regravado (troca atômica) a cada passo. Simulado: nada grava."""

    def __init__(self, caminho: Path | None):
        self.caminho = caminho

    def gravar(self, dados: dict) -> None:
        if self.caminho is not None:
            _gravar(self.caminho, dr.json_bytes(dados))


def _sha_politica(raiz: Path) -> str | None:
    arquivo = Path(raiz) / ARQUIVO_POLITICA
    return sha256_bytes(arquivo.read_bytes()) if arquivo.is_file() else None


def _passos(raiz, con, me, policy, sha_pol, reg, roteiro, adaptadores, saida, ev, real) -> str | None:
    """Executa os passos em ordem; devolve o motivo da parada (None = todos rodaram)."""
    fontes = {t.get("artefato_do_passo") for t in roteiro["tarefas"].values()} - {None}
    artefatos, run = {}, "ensaio-" + secrets.token_hex(6)
    for passo in roteiro["passos"]:
        if real and _sha_politica(raiz) != sha_pol:
            return "a política da raiz mudou durante o ensaio"
        p, alvo, tipo = dr.politica_do_passo(policy, reg, roteiro, passo)
        tarefa, valores = roteiro["tarefas"][passo["tarefa"]], {"palavra": "CTRL-" + secrets.token_hex(4).upper()}
        contexto = [{"id": c["id"], "sha256": sha256_text(c["texto"]), "text": c["texto"]}
                    for c in tarefa.get("contexto", [])]
        if tarefa.get("artefato_do_passo"):
            art = artefatos[tarefa["artefato_do_passo"]]
            contexto.append({"id": art["id"], "sha256": art["sha256"], "text": art["texto"]})
            valores.update(artefato_id=art["id"], artefato_sha12=art["sha256"][:12])
        pedido = ProviderRequest(project_id=reg["projeto"], task_id=f"{run}-{passo['n']}", run_id=run,
                                 objective=dr.preencher(tarefa["objetivo"], valores), context=contexto)
        item = {"n": passo["n"], "tarefa": passo["tarefa"], "tipo": tipo, "provedor": passo["provedor"],
                "modelo_rotulo": passo["modelo"], "rota": alvo["route"], "provider_id": alvo["provider_id"],
                "modelo_pedido": alvo["model"], "esforco_pedido": alvo["effort"], "estado": "despachando",
                "inicio": _agora()}
        saida["passos"].append(item)
        ev.gravar(saida)  # antes da chamada: uma queda deixa o passo marcado e ele nunca se repete
        try:
            r = routing.Router(con, me, p, adaptadores).call(tipo, pedido)
        except Exception as exc:  # noqa: BLE001 — o roteador já registrou a tentativa interrompida
            item.update(estado="erro", erro=type(exc).__name__)
            ev.gravar(saida)
            return f"passo {passo['n']}: erro {type(exc).__name__}"
        res = r["result"]
        item.update(estado=r["state"], tentativas=r["attempts"], fim=_agora())
        if res is not None:
            item.update(modelo_observado=res.model, call_id=res.call_id, custo_usd=(res.usage or {}).get("custo_usd"),
                        texto=res.text[:4000], sha256_texto=sha256_text(res.text))
        if r["state"] != ("succeeded" if real else "succeeded_simulated"):
            ev.gravar(saida)
            return f"passo {passo['n']}: estado {r['state']} (falha inesperada)"
        faltam = dr.confere(res.text, roteiro["gabarito"][passo["tarefa"]]["exigidos"], valores)
        item.update(acertou=not faltam, faltam=faltam)
        if passo["n"] in fontes:  # a fundação grava o artefato com id e hash (R17)
            artefatos[passo["n"]] = {"id": f"art-{run}-{passo['n']}", "sha256": sha256_text(res.text),
                                     "texto": res.text}
            item["artefato"] = {"id": artefatos[passo["n"]]["id"], "sha256": artefatos[passo["n"]]["sha256"]}
        ev.gravar(saida)
        if faltam and roteiro.get("parar_se_errar"):
            return f"passo {passo['n']}: resposta fora do gabarito"
    return None


def prova_de_desligamento(con, me, policy: dict, reg: dict, roteiro: dict) -> dict:
    itens = []
    with sem_gravar(con):
        for passo in roteiro["passos"]:
            p, alvo, tipo = dr.politica_do_passo(policy, reg, roteiro, passo)
            if alvo["route"] != reg["rota"]:
                continue
            esp = dr.Espiao(alvo["route"], alvo["provider_id"])
            r = routing.Router(con, me, p, {(alvo["route"], alvo["provider_id"]): esp}).call(tipo, ProviderRequest(
                project_id=reg["projeto"], task_id="prova-desligada", run_id="prova-desligada", objective="nada sai"))
            itens.append({"n": passo["n"], "tipo": tipo, "provider_id": alvo["provider_id"], "estado": r["state"],
                          "tentativas": r["attempts"], "chamadas_no_espiao": esp.chamadas})
    return {"schema_version": "fundacao.prova_bloqueio/1", "rota": reg["rota"], "data": _agora(),
            "ok": all(i["estado"] == "blocked" and i["chamadas_no_espiao"] == 0 for i in itens),
            "despachos": sum(i["chamadas_no_espiao"] for i in itens), "itens": itens,
            "nota": "adaptadores espiões; nenhuma chamada a provedor; o que o roteador gravou foi desfeito"}


def desligar(raiz: Path, con, me, policy: dict, sha_pol: str, reg: dict, roteiro: dict, real: bool) -> dict:
    nova = copy.deepcopy(policy)
    nova["routes"][reg["rota"]]["enabled"] = False
    out = {"rota": reg["rota"], "simulado": not real, "desligada": not real}
    if real:
        arquivo = Path(raiz) / ARQUIVO_POLITICA
        bruto = arquivo.read_bytes()
        if sha256_bytes(bruto) != sha_pol:
            return {**out, "desligada": False, "motivo": "a política mudou durante o ensaio: NÃO desliguei; "
                                                         "desligue pela administração e rode `rota provar`"}
        ref = dr.reservar_arquivo(Path(raiz) / PASTA / "preparo", f"route_policy.{_hoje()}-antes-desligar")
        ref.write_bytes(bruto)
        novo = dr.json_bytes(nova)
        _gravar(arquivo, novo)
        out.update(desligada=True, sha256_antes=sha_pol, sha256_depois=sha256_bytes(novo), referencia=str(ref))
        out["evento"] = events.emit(con, "rota_desligada", subject=me.principal_id, payload={
            "route": reg["rota"], "sha256_antes": sha_pol, "sha256_depois": out["sha256_depois"],
            "motivo": f"fim do ensaio {reg['roteiro']} (registro da decisão do titular)"})
    out["prova"] = prova_de_desligamento(con, me, nova, reg, roteiro)
    if real:
        caminho = dr.reservar_arquivo(Path(raiz) / PASTA, f"prova-bloqueio-{reg['rota']}-desligada-{_hoje()}")
        _gravar(caminho, dr.json_bytes(out["prova"]))
        out["prova_arquivo"] = str(caminho)
    return out


def ensaio(raiz: Path, con, me: Principal, decisao: Path, nome: str, *, real: bool = False, ambiente=None) -> dict:
    raiz = Path(raiz)
    ambiente = os.environ if ambiente is None else ambiente
    roteiro, sha_r, sha_g = dr.carregar_roteiro(nome)
    reg, sha_reg, motivos = dr.ler_registro(decisao)
    policy = sha_pol = None
    if not motivos:
        try:
            policy, sha_pol = routing.ler_politica(raiz)
        except (FundacaoError, ValueError) as exc:
            motivos = [f"política da raiz inválida ({type(exc).__name__})"]
    if not motivos:
        motivos = precondicoes(raiz, con, me, reg, sha_reg, nome, roteiro, sha_r, sha_g, policy, ambiente)
    if motivos:
        return {"released": False, "recusado": True, "motivos": motivos, "chamadas_aos_adaptadores_reais": 0,
                "modo": "recusado"}
    rotas_alvo = {dr.rota_do_provedor(reg["rota"], reg["provedor_b"], p["provedor"]) for p in roteiro["passos"]}
    adaptadores = FABRICA_REAL(reg) if real else {k: dr.Duble(*k) for k in rotas_alvo}
    caminho = dr.reservar_arquivo(raiz / PASTA, f"{EVIDENCIA[nome]}-{_hoje()}") if real else None
    saida = {"schema_version": "fundacao.ensaio_rotas/1", "modo": "real" if real else "simulado", "roteiro": nome,
             "registro": str(decisao), "registro_sha256": sha_reg, "citacao_titular": reg["citacao_titular"],
             "politica_sha256": sha_pol, "sha256_roteiro": sha_r, "sha256_gabarito": sha_g, "inicio": _agora(),
             "passos": [], "parou": None}
    ev = _Evidencia(caminho)
    ev.gravar(saida)
    if real:
        try:
            saida["parou"] = _passos(raiz, con, me, policy, sha_pol, reg, roteiro, adaptadores, saida, ev, real)
        except BaseException as exc:  # Ctrl+C, SystemExit ou erro fora do despacho: registra e relança
            saida["parou"] = f"interrompido ({type(exc).__name__})"
            raise
        finally:  # parada, interrupção ou fim: a rota desliga do mesmo jeito, se o registro pedir
            try:
                if reg["desligar_no_fim"]:
                    saida["desligamento"] = desligar(raiz, con, me, policy, sha_pol, reg, roteiro, real)
            except Exception as exc:  # a falha do desligamento não apaga a evidência nem a exceção original
                saida["desligamento"] = {"rota": reg["rota"], "desligada": False, "motivo": (
                    f"o desligamento falhou ({type(exc).__name__}): desligue pela administração e rode `rota provar`")}
            finally:
                ev.gravar(saida)
    else:
        with sem_gravar(con):  # trilha e reservas desfeitas: o ensaio simulado não deixa rastro no banco
            saida["parou"] = _passos(raiz, con, me, policy, sha_pol, reg, roteiro, adaptadores, saida, ev, real)
        if reg["desligar_no_fim"]:  # simulado: não grava nada; a prova abre a sua própria transação desfeita
            saida["desligamento"] = desligar(raiz, con, me, policy, sha_pol, reg, roteiro, real)
    saida["proposta"] = dr.proposta_do_piloto(roteiro, reg, saida["passos"])
    saida["fim"] = _agora()
    # Chamadas que chegaram a um adaptador real (cota superior dos despachos; a trilha diz quais saíram de fato).
    saida["chamadas_aos_adaptadores_reais"] = (sum(1 for i in saida["passos"] if any(
        "state" in t for t in i.get("tentativas", []))) if real else 0)
    saida["chamadas_aos_dubles"] = 0 if real else sum(a.chamadas for a in adaptadores.values())
    ev.gravar(saida)
    falhou = saida["parou"] or (saida.get("desligamento") and not (saida["desligamento"]["desligada"]
                                                                  and saida["desligamento"]["prova"]["ok"]))
    return {**saida, **({"released": False} if falhou else {}), "evidencia": str(caminho) if caminho else None}


def provar(raiz: Path, con, me: Principal) -> dict:
    """Provas de 0 despacho contra a política da raiz, com espiões; a evidência tem nome que não se sobrescreve."""
    raiz = Path(raiz)
    policy, sha = routing.load_policy(raiz), _sha_politica(raiz)
    pessoas = [Principal(policy.get("titular") or "sem-titular", "teste-simulado"),
               Principal("pessoa-de-ensaio-que-nao-e-o-titular", "teste-simulado")]
    itens = []
    esgotadas = {rota for rota, cfg in policy["routes"].items()  # medido antes: espião nunca gasta o teto
                 if cfg.get("max_calls") is not None and route_spending_exact(con, rota)[1] >= cfg["max_calls"]}
    with sem_gravar(con):
        for tipo in sorted(policy["task_routes"]):
            for pessoa in pessoas:
                espioes = {rota: dr.Espiao(rota, "espiao-" + rota) for rota in policy["routes"]}
                for alvos in (policy.get("task_models") or {}).values():
                    espioes.update({(a["route"], a["provider_id"]): dr.Espiao(a["route"], a["provider_id"])
                                    for a in alvos})
                router = routing.Router(con, pessoa, policy, espioes)
                triagem = router.candidate_routes(tipo)
                r = router.call(tipo, ProviderRequest(project_id=dr.PROJETO_DOS_ENSAIOS, task_id="prova-negativa",
                                                      run_id="prova-negativa", objective="prova de 0 despacho"))
                chamadas = {}
                for esp in espioes.values():
                    chamadas[esp.route] = chamadas.get(esp.route, 0) + esp.chamadas
                # O esperado vem da política, não da triagem do mesmo roteador (que nunca se contradiria).
                permitidas = dr.rotas_permitidas(policy, tipo, pessoa.principal_id, esgotadas)
                itens.append({"tipo": tipo, "pessoa": "titular" if pessoa is pessoas[0] else "outra pessoa",
                              "triagem": triagem, "estado": r["state"], "chamadas_nos_espioes": chamadas,
                              "permitidas_pela_politica": sorted(permitidas),
                              "violacoes": sorted(x for x, n in chamadas.items() if n and x not in permitidas)})
    prova = {"schema_version": "fundacao.prova_negativa/1", "data": _agora(), "politica_sha256": sha,
             "politica_schema": policy.get("schema_version"), "ok": not any(i["violacoes"] for i in itens),
             "despachos_a_provedor": 0, "itens": itens,
             "nota": "adaptadores espiões (nenhum provedor chamado); o que o roteador gravou foi desfeito"}
    caminho = dr.reservar_arquivo(raiz / PASTA, f"prova-negativa-1712-{_hoje()}")
    _gravar(caminho, dr.json_bytes(prova))
    return {**prova, "arquivo": str(caminho), **({} if prova["ok"] else {"released": False})}
