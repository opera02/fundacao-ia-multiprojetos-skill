"""Adaptador da rota `local` no formato fundacao.route/2 (1.7.12, lote ROT-R2). Gerador falso: nenhum modelo roda,
nenhuma biblioteca de terceiros é importada e nenhum provedor é chamado."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from helpers import KIT, FoundationTestCase

from fundacao.adapters import local
from fundacao.adapters.base import ProviderRequest, ProviderResult
from fundacao.adapters.local import LocalModelProvider, ModeloIndisponivel, conferir_manifesto
from fundacao.core.contracts import ValidationError
from fundacao.core.politica_rotas import validar_politica
from fundacao.core.routing import DEFAULT_POLICY, Router

MODELO_PEDIDO = "modelo-local-ficticio"
MODELO_OBSERVADO = "org-ficticia/modelo@0123456789ab"


class GeradorFalso:
    def __init__(self, resposta=None, erro=None):
        self.resposta = resposta if resposta is not None else {
            "texto": "resposta fictícia", "tokens_entrada": 12, "tokens_saida": 3, "segundos": 0.25,
            "modelo": MODELO_OBSERVADO}
        self.erro, self.pedidos = erro, []

    def __call__(self, pedido, max_novos):
        self.pedidos.append((pedido, max_novos))
        if self.erro:
            raise self.erro
        return self.resposta


def pedido(objetivo: str = "Tarefa fictícia") -> ProviderRequest:
    return ProviderRequest("juridico-lab", "task-ficticia", "run-ficticia", objetivo,
                           [{"id": "juridico-lab/DADO-1", "sha256": "b" * 64, "text": "Dado fictício."}])


class TestAdaptadorLocal(FoundationTestCase):
    def politica(self, **rota_local) -> dict:
        p = copy.deepcopy(DEFAULT_POLICY)
        p["schema_version"] = "fundacao.route/2"
        p["titular"] = self.admin.principal_id
        p["routes"]["local"].update(enabled=True, **rota_local)
        p["task_routes"]["mecanica"] = ["local"]
        p["task_models"] = {"mecanica": [
            {"route": "local", "provider_id": "local", "model": MODELO_PEDIDO, "effort": None}]}
        return p

    def trilha(self) -> list[dict]:
        return [json.loads(x[0]) for x in self.con.execute(
            "SELECT payload_json FROM event WHERE kind='provider_attempt' ORDER BY seq")]

    def test_identidade_do_provedor_casa_com_o_alvo_local_do_2(self):
        a = LocalModelProvider(GeradorFalso())
        self.assertEqual((a.provider_id, a.route), ("local", "local"))
        p = self.politica()
        self.assertEqual(validar_politica(p), [])
        g = GeradorFalso()
        r = Router(self.con, self.admin, p, {("local", "local"): LocalModelProvider(g)}).call("mecanica", pedido())
        self.assertEqual(r["state"], "succeeded")
        self.assertEqual(r["attempts"], [{"route": "local", "state": "succeeded", "simulated": False}])
        self.assertEqual(len(g.pedidos), 1)
        self.assertIn("Dado fictício.", g.pedidos[0][0])
        evento = self.trilha()[0]
        self.assertEqual((evento["provider_id"], evento["route"], evento["dispatched"], evento["simulated"]),
                         ("local", "local", True, False))
        self.assertEqual(evento["model_requested"], MODELO_PEDIDO)
        self.assertEqual(evento["model"], MODELO_OBSERVADO)  # o observado, não o pedido
        self.assertEqual(evento["effort_requested"], "unknown")  # esforço nulo na rota local
        self.assertIsNone(evento["cost_usd"])

    def test_esforco_na_rota_local_e_recusado_pela_politica(self):
        p = self.politica()
        p["task_models"]["mecanica"][0]["effort"] = "high"
        self.assertTrue(any("esforço" in x for x in validar_politica(p)))

    def test_adaptador_com_o_nome_antigo_da_raiz_viva_e_recusado_no_2(self):
        antigo = LocalModelProvider(GeradorFalso())
        antigo.provider_id = "local-qwen3"  # o nome do adaptador do kit 1.4.1
        with self.assertRaises(ValidationError):
            Router(self.con, self.admin, self.politica(), {("local", "local"): antigo}).call("mecanica", pedido())

    def test_resultado_do_gerador_sem_modelo_fica_unknown_e_resposta_vazia_e_invalida(self):
        sem_modelo = LocalModelProvider(GeradorFalso({"texto": "ok"})).call(pedido())
        self.assertEqual((sem_modelo.state, sem_modelo.model), ("succeeded", "unknown"))
        self.assertIsNone(sem_modelo.usage["tokens_entrada"])
        for vazio in ({"texto": "  "}, {"texto": 5}, "texto solto", []):
            with self.subTest(vazio=vazio):
                r = LocalModelProvider(GeradorFalso(vazio)).call(pedido())
                self.assertEqual((r.state, r.text), ("invalid_output", ""))

    def test_erro_do_gerador_conta_como_saida_e_nao_vaza_a_mensagem(self):
        r = LocalModelProvider(GeradorFalso(erro=RuntimeError("TRECHO-DO-PEDIDO-FIC"))).call(pedido())
        self.assertEqual((r.state, r.dispatched), ("failed", True))
        self.assertIn("RuntimeError", r.diagnostic)
        self.assertNotIn("TRECHO-DO-PEDIDO-FIC", r.diagnostic)

    def test_modelo_indisponivel_levantado_pelo_proprio_gerador_conta_como_saida(self):
        """Só a preparação (gerador ausente, manifesto) pode dar `dispatched=False`; depois que o gerador começa, a
        chamada saiu, qualquer que seja a exceção (inclusive uma `ModeloIndisponivel` dele)."""
        g = GeradorFalso(erro=ModeloIndisponivel("o gerador não achou os pesos"))
        r = LocalModelProvider(g).call(pedido())
        self.assertEqual((r.state, r.dispatched, len(g.pedidos)), ("failed", True, 1))
        self.assertIn("ModeloIndisponivel", r.diagnostic)
        self.assertNotIn("pesos", r.diagnostic)  # só o tipo, nunca a mensagem
        p = self.politica(max_calls=1)
        roteador = Router(self.con, self.admin, p, {("local", "local"): LocalModelProvider(g)})
        roteador.call("mecanica", pedido())
        self.assertEqual(roteador.call("mecanica", pedido())["attempts"],  # a primeira gastou o teto de 1 chamada
                         [{"route": "local", "skipped": "teto de chamadas da rota atingido"}])

    def test_modelo_nao_configurado_nao_sai_e_nao_conta_no_teto(self):
        a = LocalModelProvider()
        r = a.call(pedido())
        self.assertEqual((r.state, r.dispatched), ("failed", False))
        p = self.politica(max_calls=1)
        roteador = Router(self.con, self.admin, p, {("local", "local"): a})
        for _ in range(2):  # a tentativa que não saiu não gasta o teto de 1 chamada: a segunda também é tentada
            self.assertEqual(roteador.call("mecanica", pedido())["attempts"][0]["state"], "failed")

    def test_prazo_nao_e_imposto_mas_a_duracao_vem_do_gerador(self):
        r = LocalModelProvider(GeradorFalso()).call(pedido())
        self.assertEqual(r.duration_ms, 250)
        self.assertEqual(r.usage, {"tokens_entrada": 12, "tokens_saida": 3, "regime": "local", "custo_usd": None})


class TestManifestoDoModelo(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="fundacao-modelo-fic-", ignore_cleanup_errors=True)
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(self._tmp.name)
        self.pasta = self.base / "modelo"
        self.pasta.mkdir()
        self.arquivos = {"config.json": b'{"fic": true}\n', "pesos.bin": bytes(range(200)) * 3}
        for nome, dados in self.arquivos.items():
            (self.pasta / nome).write_bytes(dados)
        self.manifesto = self.base / "modelo.manifesto.json"
        self.gravar_manifesto()

    def gravar_manifesto(self, **troca):
        itens = [{"path": n, "bytes": len(d), "sha256": hashlib.sha256(d).hexdigest()}
                 for n, d in self.arquivos.items()]
        man = {"repo_id": "org-ficticia/modelo", "revision": "0123456789abcdef", "arquivos": itens, **troca}
        self.manifesto.write_text(json.dumps(man), encoding="utf-8")

    def test_manifesto_que_confere_vale_e_a_identificacao_vem_dele(self):
        man = conferir_manifesto(self.manifesto, self.pasta)
        self.assertEqual(local.identificacao(man), "org-ficticia/modelo@0123456789ab")

    def test_arquivo_alterado_ausente_ou_fora_da_pasta_recusa_antes_de_gerar(self):
        (self.pasta / "pesos.bin").write_bytes(b"alterado")
        g = GeradorFalso()
        r = LocalModelProvider(g, pasta=self.pasta, manifesto=self.manifesto).call(pedido())
        self.assertEqual((r.state, r.dispatched), ("failed", False))
        self.assertIn("difere do manifesto", r.diagnostic)
        self.assertEqual(g.pedidos, [])  # o gerador não foi chamado
        (self.pasta / "pesos.bin").unlink()
        with self.assertRaises(ModeloIndisponivel):
            conferir_manifesto(self.manifesto, self.pasta)
        self.arquivos = {"../fora.bin": b"x"}
        (self.base / "fora.bin").write_bytes(b"x")
        self.gravar_manifesto()
        with self.assertRaises(ModeloIndisponivel):
            conferir_manifesto(self.manifesto, self.pasta)

    def test_arquivo_do_modelo_que_nao_abre_nao_sai_e_nao_conta_no_teto(self):
        """Arquivo travado ou sem permissão durante a conferência: nada rodou (`dispatched=False`, reserva liberada)."""
        g = GeradorFalso()
        a = LocalModelProvider(g, pasta=self.pasta, manifesto=self.manifesto)
        with mock.patch.object(local, "open", create=True, side_effect=PermissionError("travado")):
            r = a.call(pedido())
            with self.assertRaises(ModeloIndisponivel):
                conferir_manifesto(self.manifesto, self.pasta)
        self.assertEqual((r.state, r.dispatched, g.pedidos), ("failed", False, []))
        self.assertIn("não pôde ser lido", r.diagnostic)
        self.assertNotIn("travado", r.diagnostic)
        # destravado, a mesma instância confere e roda (a falha não ficou gravada como conferida)
        self.assertEqual(a.call(pedido()).state, "succeeded")

    def test_manifesto_ausente_ou_malformado_recusa(self):
        for conteudo in (None, "não é json", json.dumps({"repo_id": "x"}), json.dumps(
                {"repo_id": "x", "revision": "y", "arquivos": []})):
            with self.subTest(conteudo=conteudo):
                if conteudo is None:
                    self.manifesto.unlink()
                else:
                    self.manifesto.write_text(conteudo, encoding="utf-8")
                with self.assertRaises(ModeloIndisponivel):
                    conferir_manifesto(self.manifesto, self.pasta)

    def test_manifesto_que_confere_libera_a_geracao_e_vale_uma_vez_por_adaptador(self):
        g = GeradorFalso({"texto": "ok sem modelo informado"})
        a = LocalModelProvider(g, pasta=self.pasta, manifesto=self.manifesto)
        with mock.patch.object(local, "conferir_manifesto", wraps=local.conferir_manifesto) as conferir:
            primeira, segunda = a.call(pedido()), a.call(pedido())
        self.assertEqual((primeira.state, segunda.state), ("succeeded", "succeeded"))
        self.assertEqual(primeira.model, "org-ficticia/modelo@0123456789ab")  # sem modelo do gerador: o do manifesto
        self.assertEqual(conferir.call_count, 1)
        informado = LocalModelProvider(GeradorFalso(), pasta=self.pasta, manifesto=self.manifesto).call(pedido())
        self.assertEqual(informado.model, MODELO_OBSERVADO)  # o que o gerador informa prevalece

    def test_pasta_sem_manifesto_ou_manifesto_sem_pasta_nao_roda(self):
        for juntos in ({"pasta": self.pasta}, {"manifesto": self.manifesto}):
            g = GeradorFalso()
            r = LocalModelProvider(g, **juntos).call(pedido())
            self.assertEqual((r.state, r.dispatched, g.pedidos), ("failed", False, []))


class TestCarregamentoSemTerceiros(unittest.TestCase):
    def test_importar_o_adaptador_nao_importa_torch_nem_transformers(self):
        codigo = ("import sys; import fundacao.adapters.local as m; "
                  "print(sorted(n for n in ('torch', 'transformers') if n in sys.modules))")
        env = {**os.environ, "PYTHONPATH": str(KIT), "PYTHONDONTWRITEBYTECODE": "1"}
        r = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True, env=env,
                           cwd=str(KIT), stdin=subprocess.DEVNULL, timeout=120)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "[]"), r.stderr)

    def test_o_codigo_do_adaptador_nao_carrega_biblioteca_por_nome(self):
        fonte = Path(local.__file__).read_text(encoding="utf-8")
        for proibido in ("import_module", "__import__", "import torch", "import transformers"):
            self.assertNotIn(proibido, fonte)

    def test_resultado_segue_o_contrato_do_provedor(self):
        r = LocalModelProvider(GeradorFalso()).call(pedido())
        self.assertIsInstance(r, ProviderResult)
        self.assertFalse(r.simulated)
        self.assertTrue(r.call_id.startswith("local-"))


if __name__ == "__main__":
    unittest.main()
