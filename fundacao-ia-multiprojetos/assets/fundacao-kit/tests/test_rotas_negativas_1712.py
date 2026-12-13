"""Provas negativas do roteamento de LLMs (1.7.12, lote ROT-R3): o que NÃO pode sair, em fundação de laboratório.

Política no formato da raiz viva (`fundacao.route/1`, titular de ensaio, `max_calls` 12, rota sigilosa desviada para
`["cli_assinatura", "local"]`), migrada para `/2` pela ferramenta do lote R1. Dublês: espiões que contam chamadas e o
programa `cli_falsa_rotas.py`, que o executor real de processos inicia no lugar das CLIs (só a linha de comando muda).
Nenhum provedor, rede ou binário real. Cada prova de "nada saiu" confere duas contagens independentes (os espiões e o
registro do processo falso) e tem um controle que mostra a contagem subindo quando a rota está liberada."""

from __future__ import annotations

import ast
import contextlib
import copy
import json
import os
import sys
import unittest
from decimal import Decimal
from pathlib import Path
from unittest import mock

from helpers import FoundationTestCase

from fundacao.adapters import cli
from fundacao.adapters.base import ProviderRequest, ProviderResult
from fundacao.adapters.cli import ClaudeCLIProvider, CodexCLIProvider
from fundacao.adapters.local import LocalModelProvider
from fundacao.core import events, migracao_rotas, politica_rotas, processo
from fundacao.core.canon import sha256_bytes
from fundacao.core.contracts import ValidationError
from fundacao.core.modelos_tarefa import alvos_da_tarefa
from fundacao.core.politica_rotas import validar_politica
from fundacao.core.routing import DEFAULT_POLICY, DESVIO_IGNORADO, Router, load_policy

FALSA = Path(__file__).with_name("cli_falsa_rotas.py")
DATA = "2026-11-11"
TITULAR = "operador-lab"  # a identidade administradora do laboratório faz o papel do titular
IGNORADO = "desvio da rota sigilosa sem decisão assinada: ignorado"
DESLIGADA = "rota desabilitada na política"
CLAUDE = {"route": "cli_assinatura", "provider_id": "claude-cli", "model": "modelo-pedido-claude", "effort": "high"}
CODEX = {"route": "cli_assinatura", "provider_id": "codex-cli", "model": "modelo-pedido-codex", "effort": "medium"}


def politica_viva_1() -> dict:
    p = copy.deepcopy(DEFAULT_POLICY)
    p["titular"] = TITULAR
    p["observacao"] = "texto livre do titular"
    p["routes"]["cli_assinatura"]["max_calls"] = 12
    p["task_routes"]["sigiloso"] = ["cli_assinatura", "local"]
    return p


class Espiao:
    """Adaptador que só conta: devolve uma resposta fictícia e guarda o pedido."""

    def __init__(self, rota, provider_id=None, *, state="succeeded", simulated=False):
        self.route, self.state, self.simulated = rota, state, simulated
        self.provider_id = provider_id or "espiao-" + rota
        self.requests = []

    def call(self, request):
        self.requests.append(request)
        return ProviderResult(self.provider_id, self.route, self.state, text="fictício", model="modelo-do-espiao",
                              simulated=self.simulated)


class Laboratorio(FoundationTestCase):
    def setUp(self):
        super().setUp()
        self.arquivo = self.root / "registry" / "route_policy.json"
        self.registro = self.root / "ensaio-processos.jsonl"
        self.lancamentos, self.modelos = 0, ("modelo-que-respondeu",)
        self.salvar(politica_viva_1())
        antes = migracao_rotas.simular(self.root, data=DATA)
        migracao_rotas.aplicar(self.root, antes["sha256_atual"], data=DATA)  # a ferramenta do lote R1
        self.assertEqual(self.ler()["schema_version"], "fundacao.route/2")

    def ler(self) -> dict:
        return json.loads(self.arquivo.read_text(encoding="utf-8"))

    def salvar(self, politica: dict) -> None:
        self.arquivo.write_bytes((json.dumps(politica, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))

    def mudar(self, alteracao) -> None:
        p = self.ler()
        alteracao(p)
        self.salvar(p)

    def roteador(self, adaptadores, principal=None) -> Router:
        return Router(self.con, principal or self.admin, load_policy(self.root), adaptadores)

    def pedido(self) -> ProviderRequest:
        return ProviderRequest("juridico-lab", "tarefa-ficticia", "run-ficticia", "Objetivo fictício")

    @contextlib.contextmanager
    def cli_falsa(self):
        """Troca só a linha de comando: o executor real inicia o programa de ensaio no lugar da CLI."""
        def executor(args, entrada, prazo, cwd, env):
            self.lancamentos += 1
            tipo = "claude" if os.path.basename(args[0]).startswith("claude") else "codex"
            extra = ["--modelos", ",".join(self.modelos)] if tipo == "claude" else []
            comando = [sys.executable, "-I", str(FALSA), "--tipo", tipo, "--registro", str(self.registro), *extra,
                       "--", *args[1:]]
            return processo.executar(comando, entrada, prazo, cwd, env)

        with mock.patch.object(cli.shutil, "which", lambda nome, *a, **k: "/opt/ficticio/" + nome + "-ensaio"), \
                mock.patch.object(cli, "_processo", executor):
            yield

    def processos(self) -> list[dict]:
        if not self.registro.exists():
            return []
        return [json.loads(linha) for linha in self.registro.read_text(encoding="utf-8").splitlines() if linha]

    def eventos(self, tipo: str) -> list[dict]:
        return [json.loads(x[0]) for x in self.con.execute(
            "SELECT payload_json FROM event WHERE kind = ? ORDER BY seq", (tipo,))]

    def semear(self, quantas: int, custo="0.010000") -> None:
        for _ in range(quantas):
            events.emit(self.con, "provider_attempt", payload={
                "route": "cli_assinatura", "simulated": False, "dispatched": True, "cost_usd": custo})

    def nada_saiu(self, *espioes) -> None:
        self.assertEqual((self.processos(), self.lancamentos), ([], 0))
        self.assertEqual([e.requests for e in espioes], [[] for _ in espioes])

    def com_aceite(self):
        """Dublê do aceite assinado: o SHA-256 exato da política atual passa a valer como decidido."""
        sha = sha256_bytes(self.arquivo.read_bytes())
        return mock.patch.object(politica_rotas, "hashes_decididos", return_value={sha})


class TestRotaDesligada(Laboratorio):
    def test_sigiloso_com_tudo_desligado_fica_blocked_sem_despacho(self):
        espioes = {r: Espiao(r) for r in ("api_creditos", "api_paga", "local", "simulado")}
        with self.cli_falsa():
            r = self.roteador({"cli_assinatura": ClaudeCLIProvider(), **espioes}).call("sigiloso", self.pedido())
        self.assertEqual((r["state"], r["attempts"]), ("blocked", [{"route": "local", "skipped": DESLIGADA}]))
        self.nada_saiu(*espioes.values())
        self.assertEqual((len(self.eventos("provider_blocked")), len(self.eventos("provider_attempt"))), (1, 0))

    def test_default_com_a_cli_desligada_cai_no_simulado_e_nao_inicia_processo(self):
        espioes = {r: Espiao(r, simulated=r == "simulado") for r in ("api_creditos", "local", "simulado")}
        with self.cli_falsa():
            r = self.roteador({"cli_assinatura": ClaudeCLIProvider(), **espioes}).call("default", self.pedido())
        self.assertEqual(r["state"], "succeeded_simulated")
        self.assertEqual([a.get("skipped") for a in r["attempts"][:3]], [DESLIGADA] * 3)
        self.nada_saiu(espioes["api_creditos"], espioes["local"])
        self.assertEqual(len(espioes["simulado"].requests), 1)

    def test_task_models_com_a_rota_desligada_nao_inicia_processo_nem_do_claude_nem_do_codex(self):
        self.mudar(lambda p: p.update(task_models={"default": [CLAUDE, CODEX]}))
        codex = CodexCLIProvider(isolamento_leitura="ensaio: processo de ensaio")
        adaptadores = {("cli_assinatura", "claude-cli"): ClaudeCLIProvider(),
                       ("cli_assinatura", "codex-cli"): codex}
        with self.cli_falsa():
            r = self.roteador(adaptadores).call("default", self.pedido())
        self.assertEqual((r["state"], [a["skipped"] for a in r["attempts"]]), ("blocked", [DESLIGADA, DESLIGADA]))
        self.nada_saiu()

    def test_outra_pessoa_nao_usa_a_rota_de_assinatura_ligada(self):
        self.mudar(lambda p: p["routes"]["cli_assinatura"].update(enabled=True))
        with self.cli_falsa():
            r = self.roteador({"cli_assinatura": ClaudeCLIProvider()}, self.jur).call("default", self.pedido())
        self.assertEqual(r["state"], "blocked")
        self.assertEqual(r["attempts"][0], {"route": "cli_assinatura", "skipped": "rota restrita ao titular"})
        self.nada_saiu()

    def test_controle_rota_ligada_inicia_um_processo_com_a_entrada_e_as_opcoes_fixas(self):
        self.mudar(lambda p: p["routes"]["cli_assinatura"].update(enabled=True))
        with self.cli_falsa():
            r = self.roteador({"cli_assinatura": ClaudeCLIProvider()}).call("default", self.pedido())
        self.assertEqual(r["state"], "succeeded")
        (partida,) = self.processos()
        self.assertEqual((partida["tipo"], self.lancamentos), ("claude", 1))
        self.assertGreater(partida["bytes_de_entrada"], 0)
        self.assertIn("--restricted", partida["args"])


class TestSigilosoForaDaDecisao003(Laboratorio):
    def test_a_desvio_sem_aceite_vale_so_local(self):
        self.mudar(lambda p: p["routes"]["cli_assinatura"].update(enabled=True))
        politica = load_policy(self.root)
        self.assertEqual(politica["task_routes"]["sigiloso"], ["local"])
        self.assertEqual(politica[DESVIO_IGNORADO]["ordem_local"], ["cli_assinatura", "local"])
        local = Espiao("local", "local")
        roteador = self.roteador({"cli_assinatura": ClaudeCLIProvider(), "local": local})
        self.assertIn(("cli_assinatura", IGNORADO), roteador.candidate_routes("sigiloso"))
        with self.cli_falsa():
            self.assertEqual(roteador.call("sigiloso", self.pedido())["state"], "blocked")  # local está desligada
            self.nada_saiu(local)
            self.mudar(lambda p: p["routes"]["local"].update(enabled=True))
            self.assertEqual(self.roteador({"cli_assinatura": ClaudeCLIProvider(), "local": local})
                             .call("sigiloso", self.pedido())["state"], "succeeded")
        self.assertEqual((len(local.requests), self.processos()), (1, []))

    def test_a_controle_com_aceite_vigente_a_cli_e_alcancada(self):
        self.mudar(lambda p: p["routes"]["cli_assinatura"].update(enabled=True))
        with self.com_aceite(), self.cli_falsa():
            r = self.roteador({"cli_assinatura": ClaudeCLIProvider()}).call("sigiloso", self.pedido())
        self.assertEqual((r["state"], len(self.processos())), ("succeeded", 1))

    def test_b_task_models_sigiloso_para_a_cli_sem_aceite_e_recusado(self):
        self.mudar(lambda p: (p["routes"]["cli_assinatura"].update(enabled=True),
                              p.update(task_models={"sigiloso": [CLAUDE]})))
        local = Espiao("local", "local")
        adaptadores = {("cli_assinatura", "claude-cli"): ClaudeCLIProvider(), ("local", "local"): local}
        with self.cli_falsa(), self.assertRaises(ValidationError):
            self.roteador(adaptadores).call("sigiloso", self.pedido())
        self.nada_saiu(local)
        self.assertEqual(len(self.eventos("provider_attempt")), 0)

    def test_b_controle_com_aceite_o_mesmo_pedido_sai(self):
        self.mudar(lambda p: (p["routes"]["cli_assinatura"].update(enabled=True),
                              p.update(task_models={"sigiloso": [CLAUDE]})))
        with self.com_aceite(), self.cli_falsa():
            r = self.roteador({("cli_assinatura", "claude-cli"): ClaudeCLIProvider()}).call("sigiloso", self.pedido())
        self.assertEqual((r["state"], len(self.processos())), ("succeeded", 1))

    def _api_paga_e_local_falhando(self, ordem):
        def alteracao(p):
            p["routes"]["api_paga"].update(enabled=True)
            p["routes"]["local"].update(enabled=True)
            p["task_routes"]["sigiloso"] = ordem
        self.mudar(alteracao)
        paga, local = Espiao("api_paga"), Espiao("local", "local", state="failed")
        return paga, local, {"cli_assinatura": ClaudeCLIProvider(), "api_paga": paga, "local": local}

    def test_c_api_paga_ligada_e_local_falhando_nao_recebe_dado_sigiloso(self):
        for rotulo, ordem in (("ordem desviada da viva", ["cli_assinatura", "local"]),
                              ("desvio que inclui a paga", ["cli_assinatura", "local", "api_paga"])):
            with self.subTest(rotulo), self.cli_falsa():
                paga, local, adaptadores = self._api_paga_e_local_falhando(ordem)
                roteador = self.roteador(adaptadores)
                r = roteador.call("sigiloso", self.pedido())
                self.assertEqual(r["state"], "blocked")
                self.assertEqual(len(local.requests), 1)  # a local foi tentada e falhou: o teste não é vazio
                self.nada_saiu(paga)
                if "api_paga" in ordem:
                    self.assertIn(("api_paga", IGNORADO), roteador.candidate_routes("sigiloso"))

    def test_c_controle_com_aceite_o_desvio_chegaria_a_paga(self):
        paga, local, adaptadores = self._api_paga_e_local_falhando(["cli_assinatura", "local", "api_paga"])
        with self.com_aceite():
            r = self.roteador(adaptadores).call("sigiloso", self.pedido())
        self.assertEqual((r["state"], len(paga.requests)), ("succeeded", 1))


class TestTetoEstouradoParaAntes(Laboratorio):
    def preparar(self, **rota):
        self.mudar(lambda p: (p["routes"]["cli_assinatura"].update(enabled=True, **rota),
                              p["task_routes"].update(analise=["cli_assinatura"])))

    def tentar(self, adaptador=None):
        with self.cli_falsa():
            return self.roteador({"cli_assinatura": adaptador or ClaudeCLIProvider()}).call("analise", self.pedido())

    def confere_parada(self, resultado, motivo, tentativas_antes):
        self.assertEqual(resultado["state"], "blocked")
        self.assertEqual(resultado["attempts"], [{"route": "cli_assinatura", "skipped": motivo}])
        self.assertEqual(self.eventos("provider_blocked")[-1]["attempts"], resultado["attempts"])  # o motivo na trilha
        self.assertEqual(len(self.eventos("provider_attempt")), tentativas_antes)  # nenhuma tentativa nova
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM route_reservation").fetchone()[0], 0)
        self.nada_saiu()

    def test_max_calls_igual_as_chamadas_feitas(self):
        self.preparar(max_calls=12)
        self.semear(12)
        self.confere_parada(self.tentar(), "teto de chamadas da rota atingido", 12)

    def test_max_calls_a_ultima_chamada_sai_e_a_seguinte_nao(self):
        self.preparar(max_calls=12)
        self.semear(11)
        self.assertEqual(self.tentar()["state"], "succeeded")
        self.assertEqual(len(self.processos()), 1)
        segunda = self.tentar()
        esperado = [{"route": "cli_assinatura", "skipped": "teto de chamadas da rota atingido"}]
        self.assertEqual(segunda["attempts"], esperado)
        self.assertEqual((len(self.processos()), self.lancamentos), (1, 1))

    def test_max_usd_com_saldo_zero(self):
        self.preparar(max_usd=0.5)
        self.semear(1, custo="0.500000")
        self.confere_parada(self.tentar(), "teto de custo da rota atingido", 1)

    def test_max_usd_com_saldo_sai_com_o_limite_por_chamada_igual_ao_saldo(self):
        self.preparar(max_usd=0.5)
        self.semear(1, custo="0.100000")
        self.assertEqual(self.tentar()["state"], "succeeded")
        args = self.processos()[0]["args"]
        self.assertEqual(Decimal(args[args.index("--max-budget-usd") + 1]), Decimal("0.4"))

    def test_max_usd_com_chamada_antiga_sem_custo_medido(self):
        self.preparar(max_usd=0.5)
        self.semear(1, custo=None)
        self.confere_parada(self.tentar(), "custo de chamada anterior não medido: teto não verificável", 1)

    def test_codex_com_max_usd_nao_sai_porque_nao_ha_limite_por_chamada(self):
        self.preparar(max_usd=0.5)
        codex = CodexCLIProvider(isolamento_leitura="ensaio: processo de ensaio")
        self.confere_parada(self.tentar(codex), "provedor sem teto financeiro por chamada verificável", 0)


class TestTrilhaComOModeloQueRespondeu(Laboratorio):
    def configurar(self, alvo):
        self.mudar(lambda p: (p["routes"]["cli_assinatura"].update(enabled=True),
                              p["task_routes"].update(analise=["cli_assinatura"]),
                              p.update(task_models={"analise": [alvo]})))

    def chamar(self, adaptador):
        with self.cli_falsa():
            r = self.roteador({("cli_assinatura", adaptador.provider_id): adaptador}).call("analise", self.pedido())
        self.assertEqual(r["state"], "succeeded")
        return self.eventos("provider_attempt")[-1], self.processos()[-1]["args"]

    def test_claude_com_um_modelo_registra_o_que_respondeu_e_o_que_foi_pedido(self):
        self.configurar(CLAUDE)
        evento, args = self.chamar(ClaudeCLIProvider())
        self.assertEqual((evento["model"], evento["model_requested"], evento["effort_requested"]),
                         ("modelo-que-respondeu", "modelo-pedido-claude", "high"))
        self.assertEqual((evento["provider_id"], evento["route"], evento["dispatched"], evento["simulated"]),
                         ("claude-cli", "cli_assinatura", True, False))
        self.assertEqual((args[args.index("--model") + 1], args[args.index("--effort") + 1]),
                         ("modelo-pedido-claude", "high"))

    def test_claude_com_dois_modelos_no_uso_fica_unknown(self):
        self.configurar(CLAUDE)
        self.modelos = ("modelo-a", "modelo-b")
        evento, _ = self.chamar(ClaudeCLIProvider())
        self.assertEqual((evento["model"], evento["model_requested"]), ("unknown", "modelo-pedido-claude"))

    def test_claude_sem_modelo_no_uso_fica_unknown(self):
        self.configurar(CLAUDE)
        self.modelos = ()
        evento, _ = self.chamar(ClaudeCLIProvider())
        self.assertEqual(evento["model"], "unknown")

    def test_codex_nunca_informa_o_modelo_e_o_pedido_nao_vira_observado(self):
        self.configurar(CODEX)
        evento, args = self.chamar(CodexCLIProvider(isolamento_leitura="ensaio: processo de ensaio"))
        self.assertEqual((evento["model"], evento["model_requested"], evento["effort_requested"]),
                         ("unknown", "modelo-pedido-codex", "medium"))
        self.assertEqual(evento["provider_id"], "codex-cli")
        self.assertEqual(args[args.index("--model") + 1], "modelo-pedido-codex")
        self.assertIn("model_reasoning_effort='medium'", args)


class TestAdaptadorLocalNoFormato2(Laboratorio):
    def configurar(self, esforco=None):
        self.mudar(lambda p: (p["routes"]["local"].update(enabled=True), p.update(task_models={"sigiloso": [
            {"route": "local", "provider_id": "local", "model": "modelo-local-pedido", "effort": esforco}]})))

    def gerador(self):
        chamadas = []

        def gerar(prompt, max_novos):
            chamadas.append(prompt)
            return {"texto": "resposta fictícia", "modelo": "modelo-local-ensaio",
                    "tokens_entrada": 3, "tokens_saida": 2}
        gerar.chamadas = chamadas
        return gerar

    def test_casa_com_o_alvo_local_e_o_esforco_e_nulo(self):
        self.configurar()
        self.assertEqual((validar_politica(self.ler()), self.ler()["task_models"]["sigiloso"][0]["effort"]), ([], None))
        gerar = self.gerador()
        r = self.roteador({("local", "local"): LocalModelProvider(gerar)}).call("sigiloso", self.pedido())
        self.assertEqual((r["state"], len(gerar.chamadas)), ("succeeded", 1))
        evento = self.eventos("provider_attempt")[-1]
        campos = (evento["provider_id"], evento["route"], evento["model"], evento["model_requested"],
                  evento["effort_requested"])
        self.assertEqual(campos, ("local", "local", "modelo-local-ensaio", "modelo-local-pedido", "unknown"))
        self.nada_saiu()

    def test_esforco_na_rota_local_e_recusado_ao_carregar_a_politica(self):
        self.configurar(esforco="high")
        self.assertTrue(any("esforço não suportado" in p for p in validar_politica(self.ler())))
        with self.assertRaises(ValidationError):
            load_policy(self.root)

    def test_o_nome_antigo_do_adaptador_da_raiz_nao_casa_e_nada_roda(self):
        self.configurar()
        gerar = self.gerador()
        antigo = LocalModelProvider(gerar)
        antigo.provider_id = "local-qwen3"
        with self.assertRaises(ValidationError):
            self.roteador({("local", "local"): antigo}).call("sigiloso", self.pedido())
        self.assertEqual(gerar.chamadas, [])


class TestMigracaoEquivalente(Laboratorio):
    def triagem(self):
        """Triagem feita aqui, sem a ferramenta de migração: rota, motivo e ordem dos alvos, por tipo e pessoa."""
        politica = load_policy(self.root)
        espioes = {r: Espiao(r) for r in politica["routes"]}
        resultado = {}
        for tipo in sorted(politica["task_routes"]):
            for quem in (self.admin, self.jur):
                resultado[(tipo, quem.principal_id)] = (
                    Router(self.con, quem, politica, espioes).candidate_routes(tipo),
                    [r for r, _a, _p in alvos_da_tarefa(politica, tipo, espioes, self.pedido())])
        self.assertEqual([e.requests for e in espioes.values()], [[] for _ in espioes])
        return resultado

    def variantes(self):
        def a_cli_ligada(p): p["routes"]["cli_assinatura"]["enabled"] = True

        def tudo_ligado(p):
            for rota in ("cli_assinatura", "local", "api_paga"):
                p["routes"][rota]["enabled"] = True
            p["routes"]["api_paga"]["max_usd"] = 2.5
            p["task_routes"].update(analise=["cli_assinatura", "api_paga"], revisao=["local", "simulado"])

        def sem_desvio_e_sem_titular(p):
            p["titular"], p["task_routes"]["sigiloso"] = None, ["local"]
        return (("como a raiz viva", lambda p: None), ("cli ligada", a_cli_ligada), ("tudo ligado", tudo_ligado),
                ("sem desvio e sem titular", sem_desvio_e_sem_titular))

    def test_triagem_igual_antes_e_depois_em_todos_os_tipos(self):
        for rotulo, alteracao in self.variantes():
            with self.subTest(rotulo):
                velha = politica_viva_1()
                alteracao(velha)
                self.salvar(velha)
                antes = self.triagem()
                resumo = migracao_rotas.simular(self.root, data=DATA)
                migracao_rotas.aplicar(self.root, resumo["sha256_atual"], data=DATA)
                nova = self.ler()
                self.assertEqual(nova["schema_version"], "fundacao.route/2")
                self.assertEqual(self.triagem(), antes)
                self.assertGreaterEqual(len({tipo for tipo, _ in antes}), 2)
                self.assertEqual({k: v for k, v in nova.items() if k not in ("schema_version", "observacao")},
                                 {k: v for k, v in velha.items() if k not in ("schema_version", "observacao")})


class TestProgramaDeEnsaioNaoUsaRedeNemBinario(unittest.TestCase):
    def test_so_importa_json_os_e_sys_e_do_os_so_o_pid(self):
        arvore = ast.parse(FALSA.read_text(encoding="utf-8"))
        importados = {a.name for n in ast.walk(arvore) if isinstance(n, ast.Import) for a in n.names}
        importados |= {n.module for n in ast.walk(arvore) if isinstance(n, ast.ImportFrom)}
        self.assertEqual(importados, {"json", "os", "sys"})
        usos_do_os = {n.attr for n in ast.walk(arvore) if isinstance(n, ast.Attribute)
                      and isinstance(n.value, ast.Name) and n.value.id == "os"}
        self.assertEqual(usos_do_os, {"getpid"})
