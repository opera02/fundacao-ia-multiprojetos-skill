"""1.7.12 — a queda do disco não vira "antivírus provável" (DESENHO-OPERACAO, O2b) e as mensagens de quarentena avisam
que a detecção pode ser real (revisão de segurança da 1.7.12, COPIA-1).

- O2b: o código 2 ou 3 da sonda só vale "provável" com a unidade do caminho existindo; unidade fora: None (o erro segue,
  e o `backup criar` o troca por E_DISCO_SUMIU); 225 vale "confirmado" com qualquer unidade.
- COPIA-1: as três mensagens do kit que mandam restaurar da quarentena (ou à orientação C9) trazem o texto canônico.
Tudo por dublê: a sonda é injetada e a existência da unidade é trocada; o único caso real é uma letra de unidade livre,
só no Windows. Caminhos fictícios.
"""

from __future__ import annotations

import errno
import os
import string
import unittest
from unittest import mock

import helpers  # noqa: F401 — põe o kit no sys.path

from fundacao.core import antivirus

CANONICO = ("A detecção pode ser ameaça real. Só restaure da quarentena um arquivo que você conhece e sabe de onde veio. "
            "Arquivo que veio de fora (anexo, download, repositório importado, pasta data/) fica na quarentena e sai do "
            "projeto.")
CAMINHO = "Q:/raiz-ficticia/projects/p/x.md" if os.name == "nt" else "/raiz-ficticia/projects/p/x.md"


def erro_einval() -> OSError:
    return OSError(errno.EINVAL, "Invalid argument")


def no_windows(codigo):
    return mock.patch.multiple(antivirus, _WINDOWS=True, _sondar=lambda caminho: codigo)


def unidade_livre() -> str | None:
    for letra in reversed(string.ascii_uppercase[3:]):
        if not os.path.exists(f"{letra}:\\"):
            return letra
    return None


class TestUnidadeFora(unittest.TestCase):
    def test_sonda_2_ou_3_com_a_unidade_fora_nao_e_antivirus(self):
        for codigo in (2, 3):
            with self.subTest(sonda=codigo), no_windows(codigo), mock.patch("os.path.exists", return_value=False):
                self.assertIsNone(antivirus.motivo_do_bloqueio(erro_einval(), CAMINHO))
                self.assertIsNone(antivirus.bloqueio(erro_einval(), CAMINHO))

    def test_sonda_3_com_a_unidade_presente_segue_provavel(self):
        with no_windows(3), mock.patch("os.path.exists", return_value=True):
            motivo = antivirus.motivo_do_bloqueio(erro_einval(), CAMINHO)
        self.assertEqual((motivo["winerror"], motivo["certeza"]), (3, "provavel"))

    def test_sonda_225_vale_com_qualquer_unidade(self):
        for existe in (True, False):
            with self.subTest(unidade_existe=existe), no_windows(225), mock.patch("os.path.exists", return_value=existe):
                self.assertEqual(antivirus.motivo_do_bloqueio(erro_einval(), CAMINHO)["certeza"], "confirmado")

    @unittest.skipUnless(os.name == "nt", "letra de unidade só no Windows")
    def test_letra_livre_de_verdade(self):
        letra = unidade_livre()
        if letra is None:
            self.skipTest("nenhuma letra de unidade livre nesta máquina")
        with no_windows(3):
            self.assertIsNone(antivirus.motivo_do_bloqueio(erro_einval(), f"{letra}:/raiz-ficticia/x.md"))


class TestAmeacaReal(unittest.TestCase):
    def test_mensagens_de_quarentena_trazem_o_texto_canonico(self):
        erro = antivirus.copia_bloqueada(["C:/raiz-ficticia/p/a.md"], {"confirmado": 1}).as_dict()["error"]["message"]
        for nome, texto in (("conferência", antivirus.TEXTO_CONFERENCIA), ("restauração", antivirus.TEXTO_RESTAURACAO),
                            ("cópia bloqueada", erro)):
            with self.subTest(mensagem=nome):
                self.assertIn(CANONICO, texto)
                self.assertIn("Cópia e antivírus", texto)


if __name__ == "__main__":
    unittest.main()
