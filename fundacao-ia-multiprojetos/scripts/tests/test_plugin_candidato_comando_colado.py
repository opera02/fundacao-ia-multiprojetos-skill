"""Os comandos que o `travar` e o `montar` do scripts/plugin_candidato.py imprimem para o titular colar (1.7.12).

Antes, o `travar` e o `montar` imprimiam `conferir --pasta "<caminho>"` com o caminho cru entre aspas: uma pasta de
candidato com aspa tipográfica (U+201C, U+201D, U+201E: o PowerShell as trata como aspas duplas), `$`, crase ou `!`
no nome partia a linha e deixava o que vinha depois rodar no terminal do titular. O `baixar` já passava tudo por
`_para_o_terminal`; agora os três passam. Provas:
- positiva: a linha do `travar` e as do `montar` saem com barra normal e aspas, no formato que o `baixar` usa;
- negativas: o `travar` exige para a pasta do candidato o nome de plugin do `montar`, e o `travar` e o `montar`
  recusam caminho de script ou de raiz com caractere que o terminal expande, ANTES de gravar o lock ou o candidato.
Pastas descartáveis com dados fictícios; nada é baixado nem executado.
"""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest import mock

from test_plugin_candidato import MOD
from test_plugin_candidato_scripts import RODAS, Base

PYTHON = "python" if os.name == "nt" else "/usr/bin/python3"  # lote s-pequenos, item 7: forma fixa no Ubuntu
# U+2018 a U+201F (aspas tipográficas) e os caracteres que o terminal expande, escritos por código (regra do 177c).
PERIGOSOS = [chr(c) for c in range(0x2018, 0x2020)] + ["$", "`", "!", "%", "^", chr(0x2028), chr(0x2029)]


def script_do_modulo() -> str:
    return Path(MOD.__file__).resolve().as_posix()


class ComandoDoTravar(Base, unittest.TestCase):
    def lock(self, pasta: Path) -> Path:
        return pasta / "skills" / "busca" / "requirements.lock"

    def test_conferir_impresso_leva_script_e_pasta_entre_aspas_com_barra_normal(self):
        pasta = self.candidato_com_scripts()
        self.rodas()
        res = MOD.travar(pasta, "busca", RODAS)
        self.assertEqual(res["proximos_passos"][0],
                         f'{PYTHON} -I -B "{script_do_modulo()}" conferir --pasta "{pasta.as_posix()}" --com-scripts')

    def test_pasta_de_candidato_fora_do_nome_de_plugin_recusa_antes_de_gravar_o_lock(self):
        # A pasta do candidato é escolhida por quem cria pastas no projeto: o nome tem de ser o do `montar` (minúsculas,
        # números e hífen), senão ele iria para a linha impressa, que o titular cola fora da sessão.
        self.rodas()
        nomes = ["demo-kit" + chr(0x201D) + ";Write-Output-INJETADO;#", "demo" + chr(0x201C) + "kit", "Demo-Kit",
                 "demo kit", "demo_kit", "demo-kit" + chr(0x201E), "demo-kit$x", "demo-kit`x", "demo-kit!x"]
        for nome in nomes:
            with self.subTest(nome=nome):
                pasta = self.candidato_com_scripts(nome=nome)
                with self.assertRaises(MOD.CandidatoRecusado) as ctx:
                    MOD.travar(pasta, "busca", RODAS)
                self.assertIn("nome do candidato", " ".join(ctx.exception.motivos))
                self.assertFalse(self.lock(pasta).exists(), "recusou, mas gravou o lock")

    def test_script_com_caractere_que_o_terminal_expande_recusa_antes_de_gravar_o_lock(self):
        pasta = self.candidato_com_scripts()
        self.rodas()
        for ruim in PERIGOSOS:
            with self.subTest(caractere=hex(ord(ruim))):
                falso = "E:/x/a" + ruim + "b/plugin_candidato.py"
                with mock.patch.object(MOD, "__file__", falso), self.assertRaises(MOD.CandidatoRecusado) as ctx:
                    MOD.travar(pasta, "busca", RODAS)
                self.assertIn("caractere que o terminal trataria como comando", " ".join(ctx.exception.motivos))
                self.assertFalse(self.lock(pasta).exists(), "recusou, mas gravou o lock")

    @unittest.skipIf(os.name == "nt", "no Windows a barra invertida já vira barra normal (só do Linux)")
    def test_barra_invertida_no_script_recusa_no_linux(self):
        # O candidato do `travar` tem outro nome que o do `montar` (demo-kit): a preparação do teste não pode criar a
        # pasta que o `montar` ainda não gravou, nem fazê-lo recusar por "já existe" em vez de pela barra invertida.
        pasta = self.candidato_com_scripts(nome="outro-kit")
        self.rodas()
        falso = "/x/a" + chr(92) + "b/plugin_candidato.py"
        with mock.patch.object(MOD, "__file__", falso), self.assertRaises(MOD.CandidatoRecusado) as ctx:
            MOD.travar(pasta, "busca", RODAS)
        self.assertIn("caractere que o terminal trataria como comando", " ".join(ctx.exception.motivos))
        self.assertFalse(self.lock(pasta).exists())
        origem = self.origem_arvore()
        with mock.patch.object(MOD, "__file__", falso), self.assertRaises(MOD.CandidatoRecusado) as ctx:
            MOD.montar(self.raiz, "demo", "kit", origem)
        self.assertIn("caractere que o terminal trataria como comando", " ".join(ctx.exception.motivos))
        self.assertFalse((self.proj / "plugins-candidatos" / "demo-kit").exists())

    def test_quebra_de_linha_no_script_recusa(self):
        pasta = self.candidato_com_scripts()
        self.rodas()
        with mock.patch.object(MOD, "__file__", "E:/x/a\nb/plugin_candidato.py"), self.assertRaises(MOD.CandidatoRecusado):
            MOD.travar(pasta, "busca", RODAS)
        self.assertFalse(self.lock(pasta).exists())


class ComandoDoMontar(Base, unittest.TestCase):
    def test_conferir_e_revisar_impressos_levam_script_pasta_e_saida_entre_aspas(self):
        res = MOD.montar(self.raiz, "demo", "kit", self.origem_arvore())
        destino = self.proj / "plugins-candidatos" / "demo-kit"
        revisao = self.proj / "outputs" / "plugins" / "kit" / "REVISAO.md"
        script = script_do_modulo()
        self.assertEqual(res["proximos_passos"][:2],
                         [f'{PYTHON} -I -B "{script}" conferir --pasta "{destino.as_posix()}"',
                          f'{PYTHON} -I -B "{script}" revisar --pasta "{destino.as_posix()}" --saida "{revisao.as_posix()}"'])

    def test_com_scripts_o_pedido_vai_nas_duas_linhas(self):
        res = MOD.montar(self.raiz, "demo", "kit", self.origem_arvore(), com_scripts=True)
        self.assertTrue(all(p.endswith(" --com-scripts") for p in res["proximos_passos"][:2]), res["proximos_passos"])

    def test_raiz_com_caractere_que_o_terminal_expande_recusa_antes_de_montar(self):
        atual = self.raiz
        for ruim in PERIGOSOS:
            with self.subTest(caractere=hex(ord(ruim))):
                novo = self.base / ("fund" + ruim + "acao")
                atual.rename(novo)
                atual, self.proj = novo, novo / "projects" / "demo"
                origem = self.proj / "importado" / ".claude"
                if not origem.exists():
                    self.origem_arvore()
                with self.assertRaises(MOD.CandidatoRecusado) as ctx:
                    MOD.montar(novo, "demo", "kit", origem)
                self.assertIn("caractere que o terminal trataria como comando", " ".join(ctx.exception.motivos))
                self.assertFalse((self.proj / "plugins-candidatos" / "demo-kit").exists(), "recusou, mas montou")

    def test_script_com_caractere_que_o_terminal_expande_recusa_antes_de_montar(self):
        origem = self.origem_arvore()
        for ruim in PERIGOSOS:
            with self.subTest(caractere=hex(ord(ruim))):
                falso = "E:/x/a" + ruim + "b/plugin_candidato.py"
                with mock.patch.object(MOD, "__file__", falso), self.assertRaises(MOD.CandidatoRecusado):
                    MOD.montar(self.raiz, "demo", "kit", origem)
                self.assertFalse((self.proj / "plugins-candidatos" / "demo-kit").exists(), "recusou, mas montou")


class FormaFixaDoPython(Base, unittest.TestCase):
    """Lote s-pequenos, item 7 (resto do HOST-4 e do CANARIO-2): as linhas que o titular cola no Ubuntu começam por
    `/usr/bin/python3 -I -B` (o Python do sistema pelo caminho, como o lançador e o executor), não pelo PATH; no
    Windows, `python`. A escolha é uma só (`_python_do_terminal`), e o `montar`, o `travar` e o `baixar` a usam."""

    def test_o_python_do_ubuntu_vai_pelo_caminho(self):
        self.assertEqual(MOD._python_do_terminal("posix"), "/usr/bin/python3")
        self.assertEqual(MOD._python_do_terminal("nt"), "python")
        self.assertEqual(MOD._python_do_terminal(), PYTHON)

    def test_montar_travar_e_baixar_usam_a_forma_fixa(self):
        with mock.patch.object(MOD, "_python_do_terminal", lambda *a: "PY-FIXO"):
            montados = MOD.montar(self.raiz, "demo", "kit", self.origem_arvore())["proximos_passos"][:2]
            pasta = self.candidato_com_scripts(nome="outro-kit")  # o demo-kit é o que o `montar` acabou de gravar
            baixado = MOD.baixar(pasta, "busca", RODAS, ["alfa==1.0"], None, None)  # antes das rodas: o pip as baixaria
            self.rodas()
            travados = MOD.travar(pasta, "busca", RODAS)["proximos_passos"][:1]
        travar_depois = [p for p in baixado["proximos_passos"] if " travar --pasta " in p]
        for linha in montados + travados + travar_depois:
            with self.subTest(linha=linha[:60]):
                self.assertTrue(linha.startswith("PY-FIXO -I -B "), linha)
        self.assertFalse(baixado["comando"].startswith("PY-FIXO"), "o `pip download` não muda neste lote")


if __name__ == "__main__":
    unittest.main()
