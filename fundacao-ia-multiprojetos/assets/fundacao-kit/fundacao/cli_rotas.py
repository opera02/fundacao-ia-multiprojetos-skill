"""Comandos de rota; a CLI principal fornece conexão e identidade do lançador.

- `rota gasto --rota <r>`: gasto de uma rota (auditoria ou administração).
- `rota custo --rota <r> --tentativa <id> --custo-usd <v> --fonte <onde>`: reconcilia o custo de uma tentativa
  (administração).
- `rota migrar --simular | --aplicar --sha-esperado <sha> | --desfazer --referencia <arq>` (1.7.12, só a
  administração): migra registry/route_policy.json de fundacao.route/1 para /2 (core/migracao_rotas.py).
- `rota montar-decisao --citacao <palavras do titular> --rota <r> --provedor-b codex-cli|local --chamadas <n>
  --max-calls <n> --roteiro curto|piloto --modelo A:pequeno=<ID> ... --desligar-no-fim sim|nao [--saida <arq>]`
  (1.7.12): monta o registro da decisão (decisao_rotas.py); quem grava e guarda é o coordenador.
- `rota ensaio --roteiro curto|piloto --decisao <registro.json> [--real]` e `rota provar` (1.7.12): ensaios e provas
  de 0 despacho (ensaios_rotas.py). Só `rota ensaio --real` chama provedor, pelo roteador e pelos adaptadores do kit.
A identidade vem do lançador (FUNDACAO_PRINCIPAL), nunca de argumento.
Até a 1.7.11 o `cmd_rota` ficava no __main__.py; saiu para cá com os comandos novos (teto de tamanho do __main__)."""

from __future__ import annotations

from pathlib import Path

from . import decisao_rotas, ensaios_rotas
from .core import migracao_rotas, routing
from .core.auth import Policy
from .core.contracts import FundacaoError


def registrar_parser(sub):
    rota = sub.add_parser("rota", help="rotas de provedor: gasto, custo, migração, ensaios e provas")
    rota.add_argument("acao", choices=["gasto", "custo", "migrar", "montar-decisao", "ensaio", "provar"])
    rota.add_argument("--rota", help="gasto, custo e montar-decisao: a rota")
    rota.add_argument("--tentativa", help="custo: event_id da tentativa")
    rota.add_argument("--custo-usd", help="custo: valor conferido, em dólares (decimal)")
    rota.add_argument("--fonte", help="custo: onde o custo foi conferido (painel, fatura)")
    modo = rota.add_mutually_exclusive_group()
    modo.add_argument("--simular", action="store_true", help="migrar: mostra o que mudaria, sem gravar a política")
    modo.add_argument("--aplicar", action="store_true", help="migrar: troca a política (exige --sha-esperado)")
    modo.add_argument("--desfazer", action="store_true", help="migrar: restaura a política de uma referência")
    rota.add_argument("--sha-esperado", help="migrar --aplicar: SHA-256 da política atual que a simulação mostrou")
    rota.add_argument("--referencia", type=Path, help="migrar --desfazer: cópia em evidence/provedores/preparo/")
    rota.add_argument("--roteiro", choices=sorted(decisao_rotas.ROTEIROS), help="ensaio e montar-decisao")
    rota.add_argument("--decisao", type=Path, help="ensaio: o registro da decisão (fundacao.decisao_rotas/1)")
    rota.add_argument("--real", action="store_true", help="ensaio: chama os provedores (sem ela, só dublês)")
    rota.add_argument("--citacao", help="montar-decisao: as palavras literais do titular")
    rota.add_argument("--provedor-b", choices=list(decisao_rotas.PROVEDORES_B), help="montar-decisao")
    rota.add_argument("--chamadas", type=int, help="montar-decisao: chamadas novas autorizadas na rota")
    rota.add_argument("--max-calls", type=int, help="montar-decisao: teto resultante da rota")
    rota.add_argument("--modelo", action="append", default=[], help="montar-decisao: A:<rótulo>=<ID> (repita)")
    rota.add_argument("--desligar-no-fim", choices=["sim", "nao"], help="montar-decisao: desligar a rota no fim")
    rota.add_argument("--data", help="montar-decisao: data com fuso (padrão: agora)")
    rota.add_argument("--isolamento-leitura", help="montar-decisao: isolamento externo do Codex (provedor-b codex-cli)")
    rota.add_argument("--saida", type=Path, help="montar-decisao: arquivo novo para o registro")
    return rota


def exigir(con, me, *permissoes: tuple[str, str]) -> None:
    """Exige ao menos uma das permissões (ação, recurso); a negativa fica registrada. É a ÚNICA definição: o
    `__main__.py` a importa daqui (um teste confere que não há cópia)."""
    policy = Policy(con)
    if not any(policy.allowed(me.principal_id, acao, recurso) for acao, recurso in permissoes):
        policy.require(me, *permissoes[0])


def _migrar(args, con, me) -> dict:
    exigir(con, me, ("admin", "foundation"))
    if not (args.simular or args.aplicar or args.desfazer):
        raise FundacaoError("informe --simular, --aplicar ou --desfazer")
    if args.simular:
        return migracao_rotas.simular(args.raiz)
    if args.aplicar:
        if not args.sha_esperado:
            raise FundacaoError("informe --sha-esperado (o SHA-256 que a simulação mostrou)", faltam=["--sha-esperado"])
        return migracao_rotas.aplicar(args.raiz, args.sha_esperado)
    if not args.referencia:
        raise FundacaoError("informe --referencia (a cópia gravada pela migração)", faltam=["--referencia"])
    return migracao_rotas.desfazer(args.raiz, args.referencia)


def _montar_decisao(args) -> dict:
    faltam = [o for o in ("citacao", "rota", "provedor_b", "chamadas", "max_calls", "roteiro", "desligar_no_fim")
              if getattr(args, o) in (None, "")]
    if faltam or not args.modelo:
        nomes = ["--" + o.replace("_", "-") for o in faltam] + ([] if args.modelo else ["--modelo"])
        raise FundacaoError("informe " + ", ".join(nomes), faltam=nomes)
    modelos: dict = {}
    for item in args.modelo:
        letra, _, resto = item.partition(":")
        rotulo, _, ident = resto.partition("=")
        if letra not in ("A", "B") or not rotulo or not ident:
            raise FundacaoError("--modelo no formato A:<rótulo>=<ID> ou B:<rótulo>=<ID>", modelo=item)
        modelos.setdefault(letra, {})[rotulo] = ident
    reg = decisao_rotas.montar_registro(
        citacao=args.citacao, rota=args.rota, provedor_b=args.provedor_b, chamadas=args.chamadas,
        max_calls=args.max_calls, roteiro=args.roteiro, modelos=modelos, desligar_no_fim=args.desligar_no_fim == "sim",
        data=args.data, isolamento_leitura=args.isolamento_leitura)
    if args.saida:
        with open(args.saida, "xb") as f:  # arquivo novo: nunca sobrescreve um registro
            f.write(decisao_rotas.json_bytes(reg))
        return {"registro": reg, "gravado_em": str(args.saida)}
    return {"registro": reg}


def executar(args, con, principal, tombstone_log=None):
    if args.acao == "migrar":
        return _migrar(args, con, principal)
    if args.acao == "montar-decisao":
        return _montar_decisao(args)
    if args.acao == "ensaio":
        if not (args.roteiro and args.decisao):
            raise FundacaoError("informe --roteiro e --decisao", faltam=["--roteiro", "--decisao"])
        return ensaios_rotas.ensaio(args.raiz, con, principal, args.decisao, args.roteiro, real=args.real)
    if args.acao == "provar":
        exigir(con, principal, ("admin", "foundation"), ("audit", "foundation"))
        return ensaios_rotas.provar(args.raiz, con, principal)
    if not args.rota:
        raise FundacaoError("informe --rota", faltam=["--rota"])
    if args.acao == "gasto":
        exigir(con, principal, ("audit", "foundation"), ("admin", "foundation"))
        return routing.spending_report(con, args.rota)
    if not (args.tentativa and args.custo_usd is not None and args.fonte):
        raise FundacaoError("informe --tentativa, --custo-usd e --fonte")
    return routing.reconcile_cost(con, principal, args.rota, args.tentativa, args.custo_usd, args.fonte)
