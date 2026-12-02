"""bloqueio_antivirus: a queda do disco não vira "antivírus provável" (1.7.12, O2b, lado dos scripts, lote
c-atualizador).

Os códigos 2 e 3 (arquivo ou caminho não encontrado) lidos pela sonda são "provável" bloqueio, porque o arquivo da lista
sumiu logo depois: é o que a quarentena faz. Com a unidade inteira ausente (o HD USB que caiu), o mesmo código 3 vinha
como "provável" e a orientação mandava restaurar da quarentena. Agora "provável" só vale se a âncora do caminho (a
unidade, ou a raiz) existe; com ela ausente o achado é None e o erro segue como erro de arquivo (disco fora). O 225 e o 226
seguem "confirmado" com qualquer unidade. Âncora vazia (caminho do Windows lido no Linux) não é checada.
Pastas descartáveis e dublês da sonda e da unidade; nenhum evento real do antivírus."""

from __future__ import annotations

import importlib
import importlib.util
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from apoio import SCRIPTS


def carregar():
    spec = importlib.util.spec_from_file_location("_atualizar_disco_1712", SCRIPTS / "atualizar_fundacao.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def erro_antigo(caminho) -> str:
    exc = OSError(22, "Invalid argument", str(caminho))
    return json.dumps({"error": {"code": "E_ARQUIVO", "message": str(exc), "tipo": "OSError"}}, ensure_ascii=False)


class TestUnidadeAusente(unittest.TestCase):
    def setUp(self):
        carregar()  # põe a pasta dos scripts no caminho de importação
        self.b = importlib.import_module("bloqueio_antivirus")
        self.base = Path(tempfile.mkdtemp(prefix="disco-1712-"))
        self.addCleanup(shutil.rmtree, self.base, ignore_errors=True)

    def test_sonda_3_ou_2_com_a_unidade_ausente_nao_e_antivirus(self):
        for codigo in (2, 3):
            with self.subTest(sonda=codigo):
                self.assertIsNone(self.b.classificar("Z:/raiz/x.md", None, lambda _c, n=codigo: n,
                                                     unidade=lambda _c: False))

    def test_sonda_3_ou_2_com_a_unidade_presente_segue_provavel(self):
        for codigo in (2, 3):
            with self.subTest(sonda=codigo):
                achado = self.b.classificar("Z:/raiz/x.md", None, lambda _c, n=codigo: n, unidade=lambda _c: True)
                self.assertEqual((achado["nivel"], achado["winerror"]), ("provavel", codigo))

    def test_sonda_225_e_226_e_confirmado_com_qualquer_unidade(self):
        for codigo in (225, 226):
            for presente in (True, False):
                with self.subTest(sonda=codigo, unidade=presente):
                    achado = self.b.classificar("Z:/raiz/x.md", None, lambda _c, n=codigo: n,
                                                unidade=lambda _c, p=presente: p)
                    self.assertEqual((achado["nivel"], achado["winerror"]), ("confirmado", codigo))

    def test_sem_a_unidade_injetada_a_funcao_do_modulo_decide(self):
        with mock.patch.object(self.b, "_unidade_responde", lambda _c: False):
            self.assertIsNone(self.b.classificar("a", None, lambda _c: 3))
        with mock.patch.object(self.b, "_unidade_responde", lambda _c: True):
            self.assertEqual(self.b.classificar("a", None, lambda _c: 3)["nivel"], "provavel")

    def test_a_unidade_so_e_conferida_no_codigo_2_ou_3(self):
        nunca = mock.Mock(side_effect=AssertionError("a unidade não precisa ser conferida"))
        self.assertEqual(self.b.classificar("a", None, lambda _c: 225, unidade=nunca)["nivel"], "confirmado")
        self.assertIsNone(self.b.classificar("a", None, lambda _c: 5, unidade=nunca))
        self.assertIsNone(self.b.classificar("a", None, lambda _c: 0, unidade=nunca))

    def test_unidade_responde_pela_ancora_do_caminho(self):
        existente = self.base / "x" / "y.md"  # a âncora (unidade ou raiz) existe; o arquivo, não
        self.assertTrue(self.b._unidade_responde(existente))
        with mock.patch.object(self.b.os.path, "exists", lambda _p: False):
            self.assertFalse(self.b._unidade_responde(existente))
        self.assertTrue(self.b._unidade_responde("relativo/sem/ancora.md"))  # âncora vazia: não é checada

    def test_ancora_vazia_nunca_consulta_o_sistema(self):
        with mock.patch.object(self.b.os.path, "exists", side_effect=AssertionError("não pode consultar")):
            self.assertTrue(self.b._unidade_responde("relativo/x.md"))

    @unittest.skipUnless(os.name == "nt", "W: a letra de unidade livre e o os.path.exists do Windows")
    def test_letra_de_unidade_inexistente_no_windows(self):
        livres = [c for c in "ZYXWVUTSRQPONMLKJIHGFED" if not os.path.exists(c + ":\\")]
        if not livres:
            self.skipTest("todas as letras de unidade estão em uso neste Windows")
        self.assertFalse(self.b._unidade_responde(livres[0] + ":\\raiz\\x.md"))
        self.assertIsNone(self.b.classificar(livres[0] + ":\\raiz\\x.md", None, lambda _c: 3))

    def test_erro_antigo_do_kit_com_o_disco_fora_segue_como_erro_de_arquivo(self):
        alvo = self.base / "raiz" / "x.md"
        texto = erro_antigo(alvo)
        with mock.patch.object(self.b, "_unidade_responde", lambda _c: False):
            self.assertIsNone(self.b.do_erro_da_cli(texto, (self.base,), lambda _c: 3))
        with mock.patch.object(self.b, "_unidade_responde", lambda _c: True):
            achado = self.b.do_erro_da_cli(texto, (self.base,), lambda _c: 3)
        self.assertEqual(achado["bloqueados"][0]["nivel"], "provavel")

    def test_atualizador_com_o_disco_fora_nao_culpa_o_antivirus(self):
        mod = carregar()
        raiz, destino = self.base / "raiz", self.base / "backups" / "antes-kit-9.9.9-x"
        alvo = raiz / "projects" / "p" / "data" / "x.md"
        respostas = [(2, None, erro_antigo(alvo))]

        def fundacao(codigo, r, *args, prazo=None):
            return respostas.pop(0)

        with mock.patch.object(mod, "fundacao", fundacao), mock.patch.object(mod, "sonda_antivirus", lambda _c: 3), \
                mock.patch.object(mod.bloqueio, "_unidade_responde", lambda _c: False):
            with self.assertRaises(mod.Parada) as ctx:
                mod._backup(Path("codigo"), raiz, destino, destino.name, tentar_de_novo=True)
        self.assertIn("`backup criar` falhou", ctx.exception.motivo)
        self.assertNotIn("antivírus", ctx.exception.motivo)
        self.assertNotIn("leitura_bloqueada_pelo_antivirus", ctx.exception.detalhes)


if __name__ == "__main__":
    unittest.main()
