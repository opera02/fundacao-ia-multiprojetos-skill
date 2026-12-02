"""1.7.12, A07 (a): a pasta `fundacao-teste-*` que o `tearDown` do FoundationTestCase deixava sem aviso.

O `tearDown` apagava a raiz do ensaio com `rmtree(..., ignore_errors=True)`: se o Windows ainda segurava o SQLite
(antivírus, indexador, conexão que o gc ainda não soltou), a pasta ficava em %TEMP% e ninguém sabia. Agora o `tearDown`
repete o `rmtree` (até 3 vezes, com espera curta no Windows) e, se a pasta ainda sobrar, escreve o caminho no stderr; a
sobra não derruba o teste (ela não é do que o teste prova).
O `rmtree` recusado é simulado com unittest.mock (a recusa de verdade depende do Windows e do momento): o que se prova
é a repetição e o aviso, não o comportamento do antivírus.
"""

from __future__ import annotations

import contextlib
import io
import shutil
import time
import unittest
from unittest import mock

from helpers import FoundationTestCase

PREFIXO = "fundacao-teste-"


def novo_caso(raizes: list) -> type:
    """O caso que o teste roda por baixo (criado aqui para a descoberta de testes não o rodar sozinho): guarda a raiz."""
    class Caso(FoundationTestCase):
        def test_qualquer(self):
            raizes.append(self.root)
    return Caso


def rodar_com_rmtree_recusado(recusas: int) -> tuple[list, str, unittest.TestResult]:
    """Roda `Caso` com o rmtree da raiz do ensaio recusando (sem apagar) as primeiras `recusas` chamadas."""
    real = shutil.rmtree
    chamadas = []

    def rmtree(caminho, *args, **kw):
        if PREFIXO in str(caminho):
            chamadas.append(str(caminho))
            if len(chamadas) <= recusas:
                return None  # o Windows segurou a pasta: ignore_errors engole e a pasta fica
        return real(caminho, *args, **kw)

    raizes = []
    erro = io.StringIO()
    suite = unittest.TestLoader().loadTestsFromTestCase(novo_caso(raizes))
    with mock.patch.object(shutil, "rmtree", rmtree), mock.patch.object(time, "sleep"), \
            contextlib.redirect_stderr(erro):
        resultado = unittest.TextTestRunner(stream=io.StringIO()).run(suite)
    return raizes, erro.getvalue(), resultado


class TestTearDownDoFoundationTestCase(unittest.TestCase):
    def rodar(self, recusas: int):
        raizes, aviso, resultado = rodar_com_rmtree_recusado(recusas)
        for raiz in raizes:  # o rmtree de verdade (fora do mock): o que o tearDown deixar, o teste apaga
            self.addCleanup(shutil.rmtree, raiz, True)
        return raizes, aviso, resultado

    def test_pasta_segurada_so_na_primeira_vez_sai_na_repeticao(self):
        raizes, aviso, resultado = self.rodar(recusas=1)
        self.assertTrue(resultado.wasSuccessful(), resultado.errors + resultado.failures)
        self.assertEqual(len(raizes), 1)
        self.assertFalse(raizes[0].exists(), "o tearDown desistiu depois de uma recusa e a pasta ficou")
        self.assertEqual(aviso, "", "a pasta saiu: não há o que avisar")

    def test_pasta_que_ainda_sobra_e_anunciada_e_nao_derruba_o_teste(self):
        raizes, aviso, resultado = self.rodar(recusas=99)
        self.assertTrue(resultado.wasSuccessful(), resultado.errors + resultado.failures)
        self.assertEqual(len(raizes), 1)
        self.assertTrue(raizes[0].exists(), "o ensaio não prendeu a pasta: o teste não prova nada")
        self.assertIn(str(raizes[0]), aviso)

    def test_pasta_que_sai_de_primeira_nao_espera_nem_avisa(self):
        raizes, aviso, resultado = self.rodar(recusas=0)
        self.assertTrue(resultado.wasSuccessful())
        self.assertFalse(raizes[0].exists())
        self.assertEqual(aviso, "")


if __name__ == "__main__":
    unittest.main()
