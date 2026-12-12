"""Catálogo de ferramentas da fundação e a escolha de cada projeto, na CLI (1.7.14; DESENHO-CATALOGO-1.7.14-v2).

  ferramentas listar   --projeto P [--funcao F]            as ferramentas (ou só as de uma função), marcando as de P
  ferramentas mostrar  --projeto P --id I                  a entrada inteira, as condições de uso e a escolha de P
  ferramentas escolher --projeto P --id I --motivo M [--item X]   registra a escolha na trilha (e no espelho de P)
  ferramentas largar   --projeto P --id I --motivo M [--item X]   retira a escolha (fica no histórico)
  ferramentas efetivas --projeto P                         o que vale para P: a lista que os lançadores usam

O trabalho está em core/catalogo.py (esquema) e core/escolhas_ferramentas.py (trilha, espelho e leituras); aqui só o
parser e a escolha da ação. Ferramenta do catálogo está liberada a todo projeto: escolher não pede ficha nem assinatura
e não abre nada além do que o catálogo diz (a confirmação por uso é a pergunta de permissão do próprio Claude Code).
Quem pode ler ou gravar as escolhas de um projeto é decidido pela identidade do lançador (project_root)."""

from .core import catalogo, escolhas_ferramentas as escolhas
from .core.contracts import ValidationError

PRECISA_ID = {"mostrar", "escolher", "largar"}
PRECISA_MOTIVO = {"escolher", "largar"}


def registrar_parser(subparsers):
    p = subparsers.add_parser("ferramentas", help="catálogo de ferramentas da fundação e a escolha de cada projeto")
    p.add_argument("acao", choices=("listar", "mostrar", "escolher", "largar", "efetivas"))
    p.add_argument("--projeto", required=True)
    p.add_argument("--funcao", help="listar: só as ferramentas desta função, com o como_escolher")
    p.add_argument("--id", help="mostrar, escolher e largar: o id da ferramenta no catálogo")
    p.add_argument("--item", help="escolher e largar: um item da ferramenta (sem ele, todos os itens liberados)")
    p.add_argument("--motivo", help="escolher e largar: o motivo, de 10 a 500 caracteres, numa linha")
    return p


def executar(args, con, principal, tombstone_log=None):
    for opcao, acoes in (("id", PRECISA_ID), ("motivo", PRECISA_MOTIVO)):
        if args.acao in acoes and not getattr(args, opcao):
            raise ValidationError(f"ferramentas {args.acao} precisa de --{opcao}")
    cat = catalogo.carregar()  # o catálogo do kit; adulterado ou ilegível, recusa com código 2
    argumentos = (cat, con, args.raiz, principal, args.projeto)
    if args.acao == "listar":
        return escolhas.listar(*argumentos, args.funcao)
    if args.acao == "mostrar":
        return escolhas.mostrar(*argumentos, args.id)
    if args.acao == "escolher":
        return escolhas.escolher(*argumentos, args.id, args.motivo, args.item)
    if args.acao == "largar":
        return escolhas.largar(*argumentos, args.id, args.motivo, args.item)
    return escolhas.situacao(*argumentos)
