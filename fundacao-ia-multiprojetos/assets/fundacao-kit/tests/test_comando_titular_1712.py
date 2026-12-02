"""1.7.12, leva C, lote c-ponteiros (revisão c-ajustes r2-2, correções 1 a 3): uma casa só para o comando que o
titular cola com a raiz da fundação (`core/comando_titular.py`: `citar_raiz`, `NAO_CITAVEIS` e `SEM_COMANDO`).

- A conferência recusa também DEL, os controles C1 e todo caractere da categoria Unicode C (controle, formato,
  substituto, uso privado, não atribuído): raiz assim não vira comando para colar.
- O `manutencao` (`cli_manutencao.py`) e o `banco destravar` (`core/trava_banco.py`) usam a mesma conferência e o mesmo
  texto; o `trava_banco` não importa mais a CLI, e o motivo de `A_MAO` é o texto de `SEM_COMANDO` (barra invertida
  incluída).
Só funções puras e o texto do código; nada da raiz real.
"""

from __future__ import annotations

import ast
import unicodedata
import unittest
from pathlib import Path

import helpers  # noqa: F401 — põe o kit no sys.path

from fundacao import cli_manutencao
from fundacao.core import comando_titular, trava_banco

PACOTE = Path(comando_titular.__file__).resolve().parents[1]  # a pasta fundacao/ do kit
RAIZ = "E:/Raiz de exemplo"
CATEGORIA_C = {"DEL": 0x7F, "C1 NEL": 0x85, "C1 CSI": 0x9B, "tabulação": 0x09, "formato RLO": 0x202E,
               "formato de largura zero": 0x200B, "formato BOM": 0xFEFF, "substituto": 0xDC80, "uso privado": 0xE000,
               "não atribuído": 0x0378}


class TestCitarRaiz(unittest.TestCase):
    def test_categoria_c_nao_vira_comando(self):
        for nome, codigo in CATEGORIA_C.items():
            c = chr(codigo)
            with self.subTest(nome=nome):
                self.assertTrue(unicodedata.category(c).startswith("C"), "o dado de ensaio é da categoria C")
                raiz = RAIZ + c + "x"
                self.assertIsNone(comando_titular.citar_raiz(raiz))
                self.assertEqual(cli_manutencao._comando(Path(raiz)), comando_titular.SEM_COMANDO)
                self.assertIsNone(trava_banco._comando(Path(raiz) / "state"))

    def test_separador_de_linha_e_de_paragrafo_nao_vira_comando(self):
        # Lote s-pequenos (revisão c-ponteiros r2, item 8c): U+2028 e U+2029 (categorias Zl e Zp) quebram a linha em
        # alguns terminais e editores; não são da categoria C, mas também não vão a um comando de colar.
        for codigo in (0x2028, 0x2029):
            c = chr(codigo)
            with self.subTest(codigo=hex(codigo)):
                self.assertIn(unicodedata.category(c), ("Zl", "Zp"))
                self.assertIsNone(comando_titular.citar_raiz(RAIZ + c + "x"))
                self.assertEqual(cli_manutencao._comando(Path(RAIZ + c + "x")), comando_titular.SEM_COMANDO)

    def test_o_que_o_shell_interpretaria_continua_recusado(self):
        barra = chr(92)
        for raiz in (RAIZ + "$x", RAIZ + "`x", RAIZ + "!x", RAIZ + '"x', RAIZ + chr(0x201C), RAIZ + chr(0x201E),
                     "E:" + barra * 2 + "raiz", "E:" + barra + "raiz" + barra):
            with self.subTest(raiz=raiz):
                self.assertIsNone(comando_titular.citar_raiz(raiz))

    def test_raiz_comum_com_acento_e_espaco_sai_entre_aspas(self):
        raiz = "E:/Instalação de exemplo/raiz"
        self.assertEqual(comando_titular.citar_raiz(raiz), '"' + raiz + '"')
        self.assertEqual(comando_titular.citar_raiz(Path(raiz)), '"' + str(Path(raiz)) + '"')

    def test_o_motivo_cita_o_que_a_conferencia_recusa(self):
        for trecho in ("barra invertida", "invisível", "escreva-o à mão"):
            self.assertIn(trecho, comando_titular.SEM_COMANDO)


class TestUmaCasaSo(unittest.TestCase):
    def nomes_definidos(self, arquivo: Path) -> set:
        arvore = ast.parse(arquivo.read_text(encoding="utf-8"))
        nomes = {n.name for n in ast.walk(arvore) if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
        for n in ast.walk(arvore):
            if isinstance(n, ast.Assign):
                nomes |= {t.id for t in n.targets if isinstance(t, ast.Name)}
        return nomes

    def importacoes(self, arquivo: Path) -> list:
        arvore = ast.parse(arquivo.read_text(encoding="utf-8"))
        return [n.module or "" for n in ast.walk(arvore) if isinstance(n, ast.ImportFrom)]

    def test_a_cli_e_o_trava_banco_usam_o_comando_titular(self):
        self.assertIs(cli_manutencao.SEM_COMANDO, comando_titular.SEM_COMANDO)
        self.assertIs(cli_manutencao._citada, comando_titular.citar_raiz)
        for nome in ("NAO_CITAVEIS", "SEM_COMANDO", "_citada"):
            self.assertNotIn(nome, self.nomes_definidos(PACOTE / "cli_manutencao.py"), "a definição saiu da CLI")
            self.assertNotIn(nome, self.nomes_definidos(PACOTE / "core" / "trava_banco.py"))

    def test_o_trava_banco_nao_importa_a_cli(self):
        origens = self.importacoes(PACOTE / "core" / "trava_banco.py")
        self.assertFalse([m for m in origens if "cli_manutencao" in m], origens)
        self.assertIn("comando_titular", origens)

    def test_o_motivo_de_a_mao_e_o_de_sem_comando(self):
        self.assertTrue(trava_banco.A_MAO.startswith("pelo comando `banco destravar --confirmar`"), trava_banco.A_MAO)
        self.assertIn(comando_titular.SEM_COMANDO, trava_banco.A_MAO)
        self.assertIn("barra invertida", trava_banco.A_MAO)


if __name__ == "__main__":
    unittest.main()
