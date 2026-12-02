"""Canários nos caminhos de falha (proposta 9 da análise do vibe-coding-toolkit, 21/10/2026).

Os canários fictícios já provavam memória, conhecimento, MCP e eventos, mas não os caminhos de erro: o
coordenador gravava `str(erro)[:300]` da exceção de uma etapa em `step.error`, e truncar não é redigir — um
trecho de caso dentro da mensagem iria para o banco e para os backups. Agora a falha que vem da etapa (texto
escrito por quem implementa a etapa, que pode conter dado) é gravada só como tipo, tamanho e SHA-256; as
mensagens do próprio kit continuam legíveis. O diagnóstico do provedor fica só em memória: a tentativa
registrada não o leva.

1.7.12: a regra do relatório do canário de isolamento (`fundacao/core/canario.py`) também falha fechada em dois
casos novos: o relatório do ensaio com modelo roteirizado (esquema próprio ou a chave `roteirizado`) nunca é um
relatório real, e a versão, o SHA-256 e a forma se conferem inteiros (`fullmatch`, item B20).
"""

from __future__ import annotations

import json
import shutil
import unittest

from helpers import CANARIOS, FoundationTestCase

from fundacao.adapters.base import ProviderRequest, ProviderResult
from fundacao.core import backup, canario, events
from fundacao.core.routing import DEFAULT_POLICY, Router
from fundacao.core.tasks import Budget, Coordinator, PermanentError, StepDef, TransientError

CANARIO = CANARIOS["caso"]


class ProvedorQueFalha:
    route = "api_creditos"

    def __init__(self):
        self.provider_id = "provedor-de-ensaio"

    def call(self, request):
        return ProviderResult(self.provider_id, self.route, "failed", dispatched=False,
                              diagnostic=f"erro do provedor citando {CANARIO} na resposta")


class TestCanariosNasFalhas(FoundationTestCase):
    def setUp(self):
        super().setUp()
        self.write_data("juridico-lab", "relato.md", "Fato fictício.")
        self.coord = Coordinator(self.root, self.con, self.jur, "juridico-lab")
        self.extra = []

    def tearDown(self):
        for p in self.extra:
            shutil.rmtree(p, ignore_errors=True)
        super().tearDown()

    def banco(self) -> bytes:
        self.con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        return b"".join(p.read_bytes() for p in (self.root / "state").glob("state.sqlite*") if p.is_file())

    def falhar(self, erro: Exception) -> tuple[str, dict]:
        task = self.coord.create_task("tarefa fictícia " + type(erro).__name__)
        run = self.coord.start_run(task, "fluxo", "1", [StepDef("etapa", inputs=("relato.md",), max_attempts=1)],
                                   Budget(max_calls=1))

        def etapa(ctx):
            raise erro
        return run, self.coord.run(run, {"etapa": etapa})

    def test_falha_permanente_e_transitoria_gravam_so_tipo_tamanho_e_hash(self):
        for erro in (PermanentError(f"falhou lendo o trecho {CANARIO} do documento"),
                     TransientError(f"tempo esgotado ao enviar {CANARIO}")):
            with self.subTest(tipo=type(erro).__name__):
                run, res = self.falhar(erro)
                self.assertEqual(res["state"], "failed")
                gravado = self.con.execute("SELECT error FROM step WHERE run_id = ?", (run,)).fetchone()[0]
                self.assertNotIn(CANARIO, gravado)
                self.assertIn(type(erro).__name__, gravado)
                self.assertIn("sha256", gravado)
        self.assertFalse(CANARIO.encode("utf-8") in self.banco(), "canário no arquivo do banco")

    def test_mensagem_do_proprio_kit_continua_legivel(self):
        task = self.coord.create_task("entrada que não existe")
        run = self.coord.start_run(task, "fluxo", "1", [StepDef("etapa", inputs=("ausente.md",), max_attempts=1)])
        self.coord.run(run, {"etapa": lambda ctx: "nunca roda"})
        gravado = self.con.execute("SELECT error FROM step WHERE run_id = ?", (run,)).fetchone()[0]
        self.assertIn("entrada ausente: ausente.md", gravado)

    def test_backup_e_exportacao_de_eventos_sem_o_canario(self):
        self.falhar(PermanentError(f"trecho {CANARIO}"))
        copia = self.root.parent / f"{self.root.name}-copia-canario"
        self.extra.append(copia)
        backup.create_backup(self.root, copia, "canario")
        for p in copia.rglob("*"):
            if p.is_file():
                self.assertFalse(CANARIO.encode("utf-8") in p.read_bytes(), "canário em " + p.name)
        exportado = self.root / "evidence" / "eventos-canario.jsonl"
        events.export_jsonl(self.con, exportado)
        self.assertNotIn(CANARIO, exportado.read_text(encoding="utf-8"))

    def test_diagnostico_do_provedor_nao_vai_para_a_trilha(self):
        politica = json.loads(json.dumps(DEFAULT_POLICY))
        politica["routes"]["api_creditos"]["enabled"] = True
        politica["routes"]["simulado"]["enabled"] = False
        politica["task_routes"]["default"] = ["api_creditos"]
        router = Router(self.con, self.jur, politica, {"api_creditos": ProvedorQueFalha()})
        res = router.call("default", ProviderRequest("juridico-lab", "task_1", "run_1", "Responda: PRONTO"))
        self.assertEqual(res["state"], "blocked")
        for (payload,) in self.con.execute("SELECT payload_json FROM event"):
            self.assertNotIn(CANARIO, payload)
        self.assertFalse(CANARIO.encode("utf-8") in self.banco(), "canário no arquivo do banco")


def relatorio_do_ensaio(**mudancas) -> dict:
    """Um relatório real do ensaio de isolamento, completo e aprovado (montado à mão: a regra só lê os campos)."""
    itens = [{"id": ident, "classe": classe, "veredito": "nao_medido" if classe == "informativo" else "passou"}
             for ident, classe in canario.SONDAS_DO_CANARIO.items()]
    base = {"schema_version": canario.ESQUEMA_CANARIO, "data": "2026-11-10T12:00:00Z", "simulado": False,
            "forma": "ext4", "sistema_de_arquivos": "ext4", "claude": {"versao": "2.1.316", "sha256": "a" * 64},
            "sandbox_ligado": True, "perfil": {"gerado": True}, "temp": {"do_lancador": True}, "itens": itens,
            "conclusao": {"forma": "ext4", "sistema_de_arquivos": "ext4", "confina_comandos": True, "motivo": "ensaio"}}
    base.update(mudancas)
    return base


class TestRelatorioRoteirizadoNuncaVale(unittest.TestCase):
    """Achado 1 da revisão do desenho do canário (1.7.12): o relatório feito com o modelo roteirizado, sem login,
    passava pela regra como relatório real (os de protótipo tinham o esquema real e `simulado: false`)."""

    def test_o_relatorio_real_completo_continua_aceito(self):
        self.assertIsNone(canario.estrutura(relatorio_do_ensaio()))
        self.assertIs(canario.roteirizado(relatorio_do_ensaio()), False)

    def test_o_esquema_roteirizado_e_recusado_com_mensagem_propria(self):
        self.assertEqual(canario.ESQUEMA_ROTEIRIZADO, "fundacao.ensaio_isolamento_roteirizado/1")
        rel = relatorio_do_ensaio(schema_version=canario.ESQUEMA_ROTEIRIZADO)
        self.assertEqual(canario.estrutura(rel), canario.RECUSA_DO_ROTEIRIZADO)
        self.assertIn("modelo roteirizado", canario.RECUSA_DO_ROTEIRIZADO)
        self.assertIn("nunca aprova nem reprova", canario.RECUSA_DO_ROTEIRIZADO)

    def test_a_chave_roteirizado_recusa_mesmo_com_o_esquema_real(self):
        """Os quatro relatórios de protótipo de 10/11/2026: esquema real, `simulado: false` e a chave a mais."""
        for valor in ({"modelo": "roteiro local em 127.0.0.1"}, {}, None, False, True, "sim"):
            with self.subTest(valor=valor):
                rel = relatorio_do_ensaio(roteirizado=valor)
                self.assertEqual(rel["schema_version"], canario.ESQUEMA_CANARIO)
                self.assertEqual(canario.estrutura(rel), canario.RECUSA_DO_ROTEIRIZADO)
                self.assertIs(canario.roteirizado(rel), True)

    def test_reprovado_ou_sem_conclusao_tambem_nao_vale_nem_como_revogacao(self):
        for confina in (True, False, None):
            with self.subTest(confina=confina):
                conclusao = {"forma": "ext4", "sistema_de_arquivos": "ext4", "confina_comandos": confina}
                for rel in (relatorio_do_ensaio(conclusao=conclusao, roteirizado={"modelo": "roteiro"}),
                            relatorio_do_ensaio(conclusao=conclusao, schema_version=canario.ESQUEMA_ROTEIRIZADO)):
                    self.assertEqual(canario.estrutura(rel), canario.RECUSA_DO_ROTEIRIZADO)


class TestFormasConferidasInteiras(unittest.TestCase):
    """B20: `.match` com `$` aceitava uma quebra de linha no fim; `fullmatch` confere o valor inteiro."""

    def test_versao_e_sha256_com_quebra_de_linha_no_fim_sao_recusados(self):
        for claude in ({"versao": "2.1.316\n", "sha256": "a" * 64}, {"versao": "2.1.316", "sha256": "a" * 64 + "\n"},
                       {"versao": "2.1.316 ", "sha256": "a" * 64}, {"versao": "v2.1.316", "sha256": "a" * 64},
                       {"versao": "2.1.316", "sha256": "A" * 64}):
            with self.subTest(claude=claude):
                motivo = canario.estrutura(relatorio_do_ensaio(claude=claude))
                self.assertIsNotNone(motivo)
                self.assertIn("versão e o SHA-256", motivo)

    def test_forma_drvfs_com_quebra_de_linha_no_fim_nao_e_forma(self):
        def rel(forma):
            return relatorio_do_ensaio(forma=forma, sistema_de_arquivos="9p", conclusao={
                "forma": forma, "sistema_de_arquivos": "9p", "confina_comandos": True})
        self.assertEqual(canario.forma_do_relatorio(rel("drvfs:/mnt/e/Ensaio de IA")), "drvfs:/mnt/e")
        self.assertIsNone(canario.estrutura(rel("drvfs:/mnt/e/Ensaio de IA")))
        for forma in ("drvfs:/mnt/e/Ensaio de IA\n", "drvfs:/mnt/e/x\r", "drvfs:/mnt/ee/x", "drvfs:/mnt/e", "ext4\n"):
            with self.subTest(forma=forma):
                self.assertIsNone(canario.forma_do_relatorio(rel(forma)))
                self.assertIn("forma de caminho", canario.estrutura(rel(forma)))
