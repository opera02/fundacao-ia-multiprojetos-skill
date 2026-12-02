"""`python -m fundacao manutencao situacao|destravar [--confirmar]` (1.7.12, leva C, lote c-trava; desenho OPERAÇÃO,
item O1).

A trava de manutenção (`state/manutencao.json`) que uma cópia ou atualização deixou ao morrer no meio. `situacao` só lê
e diz se a operação DONA da trava é viva, velha ou se não dá para saber (core/trava_velha.py); se velha, "trava velha,
pode tirar" com a ressalva de que nenhuma cópia ou atualização pode estar rodando (só a dona é conferida: a cópia que
roda sob a trava de outra não aparece; lote s-fecho) e o comando pronto. `destravar` sem `--confirmar` só mostra; com
`--confirmar`, tira só a trava velha e só a mesma que acabou de ler; trava viva e indeterminada são recusadas (código
2) e ficam. Sem opção de forçar. Como o `banco situacao|destravar`: sem abrir o banco e sem exigir identidade (a trava
é arquivo da raiz, e o comando serve justamente quando a operação morreu). Fora de COMANDOS_DA_TRAVA (core/auth.py):
o porteiro do modo travado (a sessão de projeto do Ubuntu) o recusa; na do Windows, a revisão não achou o que o barre.
"""

from __future__ import annotations

from pathlib import Path

from .core import trava_velha
from .core.comando_titular import SEM_COMANDO, citar_raiz as _citada  # a conferência da raiz (lote c-ponteiros)
from .core.contracts import FundacaoError


class TravaNaoTirada(FundacaoError):
    """A trava não é velha (ou mudou no meio): nada foi tirado. Sai pelo contrato da CLI (código 2)."""

    code = "E_TRAVA_NAO_TIRADA"


# Lote s-fecho (R2-COPIA-1, texto): só a operação que gravou a trava é conferida, não a cópia que roda sob ela.
_SO = "se nenhuma cópia nem atualização estiver rodando agora (só a operação que gravou a trava foi conferida): "


def _comando(raiz: Path, acao: str = "destravar --confirmar") -> str:
    citada = _citada(raiz)
    return SEM_COMANDO if citada is None else f"python -m fundacao --raiz {citada} manutencao {acao}"


def _o_que_fazer(raiz: Path, r: dict) -> str:
    estado, trava = r["estado"], r["trava"] or {}
    if estado == "ausente":
        return "Não há trava de manutenção: nada a fazer."
    if estado == "viva":
        return (f"A operação da trava ainda roda (pid {trava.get('pid')}, {trava.get('motivo')}, desde "
                f"{trava.get('desde')}): não tire a trava. Espere ela terminar ou feche-a; a trava sai sozinha no fim.")
    if estado == "velha":
        return ("A operação da trava não roda mais (" + "; ".join(r["motivos"]) + "). Trava velha, pode tirar "
                + _SO + _comando(raiz))
    return ("Não dá para saber se a operação da trava terminou (" + "; ".join(r["motivos"]) + "): não tire a trava. "
            "Confira à mão o pid e o host dela; depois de resolver o que está acima, rode de novo: "
            + _comando(raiz, "situacao"))


def _descrever(raiz: Path, r: dict) -> dict:
    res = {"trava": str(raiz / trava_velha.TRAVA), "estado": r["estado"], "conteudo": r["trava"],
           "motivos": r["motivos"], "medidas": r["medidas"], "o_que_fazer": _o_que_fazer(raiz, r)}
    if r["estado"] == "velha":
        res["para_o_titular"] = "trava velha, pode tirar " + _SO + _comando(raiz)
    return res


def situacao(raiz, sondas: trava_velha.Sondas | None = None) -> dict:
    """`manutencao situacao`: só lê."""
    return _descrever(Path(raiz), trava_velha.avaliar(raiz, sondas))


def destravar(raiz, *, confirmar: bool, sondas: trava_velha.Sondas | None = None) -> dict:
    """`manutencao destravar [--confirmar]`: tira só a trava velha, e só a mesma que acabou de ler."""
    raiz = Path(raiz)
    r = trava_velha.avaliar(raiz, sondas)
    trava, estado = r["trava"], r["estado"]
    if not confirmar:
        return {**_descrever(raiz, r), "removida": False,
                "mensagem": "sem --confirmar nada foi tirado" + ("" if estado != "velha" else
                                                                 ": para tirar a trava velha, repita com --confirmar")}
    if estado == "ausente":
        return {"estado": estado, "removida": False, "mensagem": "não há trava de manutenção: nada a fazer"}
    if estado != "velha":
        raise TravaNaoTirada(("a trava é de uma operação que ainda roda: feche a operação dela e espere terminar"
                              if estado == "viva" else "não dá para saber se a operação da trava terminou")
                             + "; nada foi tirado (" + "; ".join(r["motivos"]) + ")", estado=estado, conteudo=trava)
    feito = trava_velha.remover(raiz, trava)
    if feito["removida"]:
        return {"estado": estado, "removida": True, "trava_removida": trava, "motivos": r["motivos"],
                "mensagem": "trava velha tirada"}
    if feito.get("ja_saiu"):
        return {"estado": "ausente", "removida": False, "mensagem": feito["motivo"]}
    raise TravaNaoTirada(feito["motivo"] + "; nada foi tirado: rode `manutencao situacao` de novo", estado="mudou",
                         **({"sobra": feito["sobra"]} if "sobra" in feito else {}))


def cmd_manutencao(args) -> dict:
    """O `func` de cada ação: vence o `cmd_extensao` que o laço do __main__ põe no `manutencao` (ele abriria o
    banco)."""
    return executar(args)


def executar(args, con=None, principal=None, tombstone_log=None):
    if args.acao == "situacao":
        return situacao(args.raiz)
    if args.acao == "destravar":
        return destravar(args.raiz, confirmar=args.confirmar)
    raise FundacaoError("ação desconhecida")


def registrar_parser(subparsers):
    p = subparsers.add_parser("manutencao", allow_abbrev=False,
                              help="trava de manutenção (state/manutencao.json): conferir e tirar a velha")
    acoes = p.add_subparsers(dest="acao", required=True)
    a = acoes.add_parser("situacao", allow_abbrev=False,
                         help="diz, só lendo, se a trava é viva, velha ou se não dá para saber")
    a.set_defaults(func=cmd_manutencao)
    a = acoes.add_parser("destravar", allow_abbrev=False, help="tira só a trava velha; sem --confirmar, só mostra")
    a.add_argument("--confirmar", action="store_true", help="tira de fato (só a trava velha, e só a mesma lida)")
    a.set_defaults(func=cmd_manutencao)
    return p
