"""1.7.12, H03: todo nome minificado do binário do Claude Code, citado num comentário ou num texto do kit e dos testes,
diz de qual binário e de qual versão ele vem.

Os nomes (yJr, KIn, J8t, FAe, hi, Lk) foram lidos no binário do Claude Code 2.1.302 para Linux (a pasta de versões do
Ubuntu), como texto e sem executar. O binário do Windows usa outros nomes minificados: quem lê o comentário e procura o
nome no `claude.exe` não o acha, e pode concluir que a regra mudou. Cada linha com um desses nomes tem, na mesma
passagem (até QUATRO linhas antes ou depois), a expressão "binário do Linux" e a versão "2.1.302".
Os nomes ficam montados por partes aqui, para este arquivo não precisar da própria marca.
"""

from __future__ import annotations

import re
import unittest

from apoio import KIT, SCRIPTS

NOMES = re.compile(r"\b(?:" + "|".join(["yJ" + "r", "KI" + "n", "J8" + "t", "FA" + "e", "h" + "i", "L" + "k"]) + r")\b")
ARQUIVOS = (KIT / "fundacao" / "core" / "aberturas_markdown.py",
            KIT / "tests" / "test_aberturas_plugins_i16.py",
            SCRIPTS / "tests" / "test_plugin_regra_unica_1710.py")
JANELA = 4


class TestNomesMinificadosDizemDeOndeVem(unittest.TestCase):
    def test_cada_nome_tem_a_marca_do_binario_e_da_versao_por_perto(self):
        achados = 0
        for arquivo in ARQUIVOS:
            linhas = arquivo.read_text(encoding="utf-8").splitlines()
            for i, linha in enumerate(linhas):
                if not NOMES.search(linha):
                    continue
                achados += 1
                perto = "\n".join(linhas[max(0, i - JANELA):i + JANELA + 1])
                with self.subTest(arquivo=arquivo.name, linha=i + 1):
                    self.assertIn("binário do Linux", perto, f"{arquivo.name}:{i + 1}: {linha.strip()[:90]}")
                    self.assertIn("2.1.302", perto, f"{arquivo.name}:{i + 1}")
        self.assertGreaterEqual(achados, 9, "a varredura não achou os nomes que devia (a regra dos nomes ficou frouxa?)")

    def test_a_varredura_acusa_um_nome_sem_a_marca(self):
        sem_marca = "# o 2.1.302 lê pela " + "KI" + "n\n"
        self.assertTrue(NOMES.search(sem_marca))
        self.assertNotIn("binário do Linux", sem_marca)


if __name__ == "__main__":
    unittest.main()
