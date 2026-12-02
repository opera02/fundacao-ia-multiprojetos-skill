"""1.7.12 (leva C, lote c-trava; desenho OPERAÇÃO, item O1) — `python -m fundacao manutencao situacao|destravar`.

- `situacao` só lê: diz se a trava é viva, velha ou indeterminada e, se velha, "trava velha, pode tirar" com o comando
  pronto;
- `destravar` sem `--confirmar` só mostra; com `--confirmar` tira só a trava velha e só a mesma que acabou de ler;
  trava viva e indeterminada são recusadas (código 2) e ficam;
- sem banco e sem identidade, como o `banco situacao|destravar`; no modo travado (sessão de projeto), recusado.
A CLI roda em processo (`__main__.main`), com as sondas do processo, da partida e do WSL dubladas. Dados fictícios.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

import helpers  # noqa: F401 — põe o kit no sys.path
from test_trava_velha_1712 import AGORA, HOST, iso, sondas

from fundacao import __main__ as principal
from fundacao import cli_manutencao, porteiro_cliente
from fundacao.core import manutencao, trava_velha
from fundacao.core.auth import ENV_PRINCIPAL, ENV_RAIZ, ENV_TRAVA
from fundacao.core.contracts import FundacaoError

VIVA = {"processo": lambda pid: {"existe": True, "inicio": AGORA - timedelta(hours=3)}}
INDETERMINADA = {"host": lambda: "outro-pc"}


class Base(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(tempfile.mkdtemp(prefix="fundacao-cli-manutencao-")).resolve()
        self.addCleanup(shutil.rmtree, self.raiz, True)
        (self.raiz / "state").mkdir()  # sem state.sqlite: o comando não abre banco
        self.arquivo = self.raiz / "state" / "manutencao.json"

    def gravar(self, **trocas) -> dict:
        trava = {"motivo": "backup criar (fictício)", "pid": 4242, "host": HOST,
                 "desde": iso(AGORA - timedelta(hours=1))}
        trava.update(trocas)
        self.arquivo.write_text(json.dumps(trava, ensure_ascii=False) + "\n", encoding="utf-8")
        return trava

    def cli(self, *argv, ambiente=None, **trocas_das_sondas) -> tuple[int, dict]:
        saida, erro = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, {}), \
                mock.patch.object(trava_velha, "sondas_padrao", lambda: sondas(**trocas_das_sondas)), \
                contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erro):
            for nome in (ENV_PRINCIPAL, ENV_TRAVA, ENV_RAIZ, porteiro_cliente.ENV_FILA):
                os.environ.pop(nome, None)
            os.environ.update(ambiente or {})
            codigo = principal.main(["--raiz", str(self.raiz), "manutencao", *argv])
        texto = saida.getvalue() if codigo == 0 else erro.getvalue()
        return codigo, json.loads(texto)


class TestParser(Base):
    def test_acoes_e_funcao_sem_banco(self):
        p = principal.build_parser()
        for argv in (["manutencao", "situacao"], ["manutencao", "destravar"],
                     ["manutencao", "destravar", "--confirmar"]):
            with self.subTest(argv=argv):
                args = p.parse_args(argv)
                self.assertIs(args.func, cli_manutencao.cmd_manutencao, "vence o `func` do laço (que abre o banco)")
        self.assertTrue(p.parse_args(["manutencao", "destravar", "--confirmar"]).confirmar)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            p.parse_args(["manutencao", "situacao", "--confirmar"])

    def test_sem_banco_e_sem_identidade(self):
        codigo, r = self.cli("situacao")
        self.assertEqual((codigo, r["estado"]), (0, "ausente"))
        self.assertFalse((self.raiz / "state" / "state.sqlite").exists())


class TestSituacao(Base):
    def test_velha_traz_a_frase_e_o_comando(self):
        trava = self.gravar()
        codigo, r = self.cli("situacao")
        self.assertEqual((codigo, r["estado"], r["conteudo"]), (0, "velha", trava))
        self.assertIn("trava velha, pode tirar", r["para_o_titular"])
        self.assertIn(f'--raiz "{self.raiz}" manutencao destravar --confirmar', r["para_o_titular"])
        self.assertTrue(self.arquivo.exists(), "situacao só lê")

    def test_viva_e_indeterminada_sem_comando_de_tirar(self):
        for trocas, estado, trecho in ((VIVA, "viva", "não tire"), (INDETERMINADA, "indeterminada", "não tire")):
            with self.subTest(estado=estado):
                self.gravar()
                codigo, r = self.cli("situacao", **trocas)
                self.assertEqual((codigo, r["estado"]), (0, estado))
                self.assertNotIn("para_o_titular", r)
                self.assertIn(trecho, r["o_que_fazer"])
                self.assertTrue(self.arquivo.exists())


class TestRaizNaoCitavel(unittest.TestCase):
    """B2 (revisão de segurança 1): raiz com caractere que o PowerShell ou o bash interpretaria entre aspas duplas
    ($, crase, aspas, também as tipográficas, ! e a barra invertida dobrada ou no fim) não ganha comando pronto."""

    def test_caracteres_recusados(self):
        barra = chr(92)
        for raiz in ("C:/raiz$x", "C:/raiz`x", "C:/raiz!x", 'C:/raiz"x', "C:/raiz" + chr(0x201C) + "x",
                     "C:/raiz" + chr(0x201E), "C:/raiz" + chr(10) + "x", "C:" + barra * 2 + "raiz", "C:" + barra):
            with self.subTest(raiz=raiz):
                self.assertIsNone(cli_manutencao._citada(raiz))
                self.assertNotIn("python -m fundacao", cli_manutencao._comando(raiz))
        self.assertEqual(cli_manutencao._citada("E:/Raiz de exemplo"), '"E:/Raiz de exemplo"')

    def test_situacao_numa_raiz_com_cifrao_nao_traz_o_comando(self):
        raiz = Path(tempfile.mkdtemp(prefix="fundacao-cli-$x-")).resolve()
        self.addCleanup(shutil.rmtree, raiz, True)
        (raiz / "state").mkdir()
        (raiz / "state" / "manutencao.json").write_text(json.dumps(
            {"motivo": "backup criar (fictício)", "pid": 4242, "host": HOST, "desde": iso(AGORA - timedelta(hours=1))}),
            encoding="utf-8")
        velha, indeterminada = (cli_manutencao.situacao(raiz, sondas()),
                                cli_manutencao.situacao(raiz, sondas(**INDETERMINADA)))
        self.assertEqual((velha["estado"], indeterminada["estado"]), ("velha", "indeterminada"))
        for r in (velha, indeterminada):
            with self.subTest(estado=r["estado"]):
                self.assertNotIn("python -m fundacao", r["o_que_fazer"])
                self.assertIn("escreva-o à mão", r["o_que_fazer"])
        self.assertIn("trava velha, pode tirar", velha["para_o_titular"])
        self.assertNotIn("python -m fundacao", velha["para_o_titular"])


class TestDestravar(Base):
    def test_sem_confirmar_so_mostra(self):
        self.gravar()
        codigo, r = self.cli("destravar")
        self.assertEqual((codigo, r["estado"], r["removida"]), (0, "velha", False))
        self.assertIn("--confirmar", r["para_o_titular"])
        self.assertTrue(self.arquivo.exists())

    def test_confirmar_tira_a_velha(self):
        trava = self.gravar()
        codigo, r = self.cli("destravar", "--confirmar")
        self.assertEqual((codigo, r["removida"], r["trava_removida"]), (0, True, trava))
        self.assertFalse(self.arquivo.exists())

    def test_confirmar_recusa_viva_e_indeterminada(self):
        for trocas, estado in ((VIVA, "viva"), (INDETERMINADA, "indeterminada")):
            with self.subTest(estado=estado):
                trava = self.gravar()
                codigo, r = self.cli("destravar", "--confirmar", **trocas)
                self.assertEqual(codigo, 2)
                self.assertEqual((r["error"]["code"], r["error"]["estado"]), ("E_TRAVA_NAO_TIRADA", estado))
                self.assertIn("nada foi tirado", r["error"]["message"])
                self.assertEqual(manutencao.ler(self.raiz), trava)

    def test_confirmar_sem_trava(self):
        codigo, r = self.cli("destravar", "--confirmar")
        self.assertEqual((codigo, r["removida"], r["estado"]), (0, False, "ausente"))

    def test_trava_que_muda_entre_ler_e_apagar_fica(self):
        self.gravar()
        nova = {"motivo": "operação nova (fictícia)", "pid": 5151, "host": HOST, "desde": iso(AGORA)}
        remover = trava_velha.remover

        def troca_antes(raiz, lida):
            self.arquivo.write_text(json.dumps(nova) + "\n", encoding="utf-8")
            return remover(raiz, lida)
        with mock.patch.object(trava_velha, "remover", troca_antes):
            codigo, r = self.cli("destravar", "--confirmar")
        self.assertEqual((codigo, r["error"]["code"]), (2, "E_TRAVA_NAO_TIRADA"))
        self.assertIn("mudou", r["error"]["message"])
        self.assertEqual(manutencao.ler(self.raiz), nova)

    def test_recusado_no_modo_travado(self):
        trava = self.gravar()
        codigo, r = self.cli("destravar", "--confirmar", ambiente={ENV_TRAVA: "juridico-lab", ENV_RAIZ: str(self.raiz)})
        self.assertEqual((codigo, r["error"]["code"], r["error"].get("comando")), (2, "E_ACCESS_DENIED", "manutencao"))
        self.assertEqual(manutencao.ler(self.raiz), trava)


class TestFuncoes(Base):
    def test_funcoes_diretas_e_executar(self):
        self.gravar()
        self.assertEqual(cli_manutencao.situacao(self.raiz, sondas(**VIVA))["estado"], "viva")
        with self.assertRaises(FundacaoError):
            cli_manutencao.destravar(self.raiz, confirmar=True, sondas=sondas(**VIVA))
        self.assertTrue(self.arquivo.exists())


class TestAvisoDaTravaNoBackupSituacao(Base):
    """Lote c-ponteiros, item 2: o aviso da trava do `backup situacao` (`core/manutencao.situacao`) não manda apagar a
    trava à mão; termina com o comando que confere se ela é velha, com a raiz conferida (`comando_titular.citar_raiz`),
    ou, se a raiz não se cita, manda conferir à mão, sem comando."""

    def test_aviso_termina_com_o_comando_que_confere(self):
        trava = self.gravar()
        aviso = manutencao.situacao(self.raiz)["aviso_trava"]
        self.assertIn(trava["desde"], aviso)
        self.assertIn(f'python -m fundacao --raiz "{self.raiz}" manutencao situacao', aviso)
        self.assertNotIn("apague state/manutencao.json", aviso)
        self.assertNotIn("destravar", aviso)  # o comando de tirar vem do `situacao`, só para a trava velha

    def test_raiz_que_nao_se_cita_manda_conferir_a_mao(self):
        raiz = Path(tempfile.mkdtemp(prefix="fundacao-aviso-$x-")).resolve()
        self.addCleanup(shutil.rmtree, raiz, True)
        (raiz / "state").mkdir()
        (raiz / "state" / "manutencao.json").write_text(json.dumps(
            {"motivo": "backup criar (fictício)", "pid": 4242, "host": HOST, "desde": iso(AGORA - timedelta(hours=1))}),
            encoding="utf-8")
        aviso = manutencao.situacao(raiz)["aviso_trava"]
        self.assertNotIn("python -m fundacao", aviso)
        self.assertIn("confira à mão", aviso)
        self.assertIn("manutencao situacao", aviso)
        self.assertNotIn("apague state/manutencao.json", aviso)


if __name__ == "__main__":
    unittest.main()
