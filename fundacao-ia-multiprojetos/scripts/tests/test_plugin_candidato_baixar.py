"""O subcomando `baixar` do scripts/plugin_candidato.py (1.7.12, D14): o comando do download das rodas para o titular.

A biblioteca de uma skill não está na ficha de domínios (o PyPI não está nela): quem baixa as rodas é o titular, no
terminal dele, com um Python limpo, e a instalação sem rede já existe (assets/host/preparo_skills.py). Antes, o `travar`
só mandava "usar pip download --only-binary=:all:", sem dar o comando, e o subcomando não existia. Provas:
- positiva: o comando impresso (`python -I -m pip download --isolated --only-binary=:all: --dest <pasta nova em outputs/>`
  e os pacotes), sem `--no-deps`; com `--python-versao` e `--plataforma`, as opções do pip para outro Python e sistema;
  a pasta que o comando cria é a que o `travar` lê;
- nada roda: sem subprocesso, sem `os.system` e sem criar a pasta de destino;
- negativas: pacote sem versão fixa ou com caractere de shell, repetido, sem nenhum; Python e plataforma fora da forma;
  destino fora de outputs/, em data/, no candidato, com espaço, com arquivo dentro ou com ligação; skill sem script,
  candidato fora do lugar e sessão de outro projeto; caminho com aspas, `$`, crase, `%`, `!` ou `^`.
Pastas descartáveis com dados fictícios; o pip não é executado.
"""

from __future__ import annotations

import json
import os
import subprocess
import unittest
from pathlib import PurePosixPath
from unittest import mock

from apoio import criar_ligacao_dir
from test_plugin_candidato import MOD, rodar
from test_plugin_candidato_scripts import RODAS, Base

PACOTES = ["alfa==1.0", "Beta_Pacote==2.1.post1"]
PYTHON = "python" if os.name == "nt" else "python3"  # o `pip download`, que pode rodar no terminal de cada sistema
# Lote s-pequenos, item 7 (HOST-4): a linha do `travar` que o titular cola no Ubuntu leva o Python do sistema pelo
# caminho (forma fixa, como o lançador); no Windows, `python`.
PYTHON_FIXO = "python" if os.name == "nt" else "/usr/bin/python3"


class Baixar(Base, unittest.TestCase):
    def baixar(self, **kw) -> dict:
        pasta = kw.pop("pasta", None) or self.candidato_com_scripts()
        return MOD.baixar(pasta, kw.pop("skill", "busca"), kw.pop("rodas", RODAS), kw.pop("pacotes", PACOTES),
                          kw.pop("python_versao", None), kw.pop("plataformas", None))

    def recusa(self, trecho: str, **kw) -> list[str]:
        with self.assertRaises(MOD.CandidatoRecusado) as ctx:
            self.baixar(**kw)
        motivos = ctx.exception.motivos
        self.assertTrue(any(trecho in m for m in motivos), f"{trecho!r} não está em {motivos}")
        self.assertFalse((self.proj / RODAS).exists(), "recusou, mas criou a pasta")
        return motivos

    def test_imprime_o_comando_do_download_sem_baixar_nem_criar_nada(self):
        pasta = self.candidato_com_scripts()
        proibido = AssertionError("o baixar só imprime: não roda programa")
        with mock.patch.object(subprocess, "Popen", side_effect=proibido), \
                mock.patch.object(os, "system", side_effect=proibido):
            res = self.baixar(pasta=pasta)
        destino = (self.proj / RODAS).as_posix()
        self.assertEqual(res["comando"], f'{PYTHON} -I -m pip download --isolated --only-binary=:all: '
                                         f'--disable-pip-version-check --dest "{destino}" alfa==1.0 Beta_Pacote==2.1.post1')
        self.assertNotIn("--no-deps", res["comando"])  # o preparo instala sem dependências: o lock precisa de todas as rodas
        self.assertEqual((res["feito"], res["nada_foi_baixado"], res["rodas_pasta"], res["pacotes"]),
                         ("baixar", True, RODAS, PACOTES))
        self.assertFalse((self.proj / RODAS).exists(), "o comando só imprime: a pasta é do pip, no terminal do titular")
        self.assertTrue(any("terminal dele" in p for p in res["proximos_passos"]), res["proximos_passos"])
        travar = [p for p in res["proximos_passos"] if " travar --pasta " in p]
        self.assertEqual(len(travar), 1, res["proximos_passos"])
        self.assertTrue(travar[0].startswith(f"{PYTHON_FIXO} -I -B "), travar[0])  # HOST-4: isolado, sem bytecode
        self.assertIn(f'--skill busca --rodas {RODAS}', travar[0])
        self.assertIn(f'--pasta "{pasta.as_posix()}"', travar[0])

    def test_sem_plataforma_avisa_que_as_rodas_vem_do_sistema_de_quem_cola(self):
        # Sem --plataforma o pip baixa para o sistema do titular (no Windows, win_amd64) e a venv é do Ubuntu: o preparo
        # recusaria as rodas. Com --plataforma o aviso não aparece.
        sem = self.baixar()["proximos_passos"]
        self.assertTrue(any("--plataforma" in p and "sistema de quem" in p for p in sem), sem)
        com = self.baixar(python_versao="3.12", plataformas=["manylinux2014_x86_64"])["proximos_passos"]
        self.assertFalse(any("sistema de quem" in p for p in com), com)

    def test_a_pasta_que_o_pip_cria_e_a_que_o_travar_le(self):
        pasta = self.candidato_com_scripts()
        res = self.baixar(pasta=pasta)
        destino = self.proj / res["rodas_pasta"]
        self.rodas(pasta=res["rodas_pasta"])  # o que o pip faria no terminal do titular
        self.assertTrue(destino.is_dir())
        self.assertEqual(MOD.travar(pasta, "busca", res["rodas_pasta"])["pacotes"], 2)

    def test_pasta_nova_ou_vazia_vale_e_com_rodas_dentro_nao(self):
        pasta = self.candidato_com_scripts()
        (self.proj / "outputs" / "vazia").mkdir(parents=True)
        self.assertEqual(self.baixar(pasta=pasta, rodas="outputs/vazia")["rodas_pasta"], "outputs/vazia")
        absoluto = str(self.proj / "outputs" / "rodas-abs")
        self.assertEqual(self.baixar(pasta=pasta, rodas=absoluto)["rodas_pasta"], "outputs/rodas-abs")
        self.rodas(pasta="outputs/cheia")
        with self.assertRaises(MOD.CandidatoRecusado) as ctx:
            self.baixar(pasta=pasta, rodas="outputs/cheia")
        self.assertIn("não está vazia", " ".join(ctx.exception.motivos))
        (self.proj / "outputs" / "arquivo").write_bytes(b"x")
        with self.assertRaises(MOD.CandidatoRecusado):
            self.baixar(pasta=pasta, rodas="outputs/arquivo")

    def test_python_e_plataforma_do_ubuntu(self):
        res = self.baixar(python_versao="3.12", plataformas=["manylinux2014_x86_64", "manylinux_2_28_x86_64"])
        self.assertIn("--disable-pip-version-check --python-version 3.12 --implementation cp --abi cp312 "
                      "--platform manylinux2014_x86_64 --platform manylinux_2_28_x86_64 --dest ", res["comando"])
        so_python = self.baixar(python_versao="3.12")["comando"]
        self.assertIn("--python-version 3.12 --dest ", so_python)
        self.assertNotIn("--platform", so_python)

    def test_pacote_fora_da_forma_repetido_ou_ausente_recusa(self):
        ruins = ("alfa", "alfa>=1.0", "alfa==", "alfa==1.0;rm", "alfa==1.0 beta", "$(x)==1", "alfa==1.0\n", "alfa==1!2.0",
                 "--index-url", "-rx.txt", "../x==1", "alfa==1.0|x", "alfa==`x`", "==1.0", "alfa==1.0&x", 'a"==1')
        for ruim in ruins:
            with self.subTest(pacote=ruim):
                self.recusa("use nome==versão", pacotes=["gama==1.0", ruim])
        self.recusa("aparece duas vezes", pacotes=["Alfa_X==1.0", "alfa-x==2.0"])
        self.recusa("de 1 a 50 pacotes", pacotes=[])
        self.recusa("de 1 a 50 pacotes", pacotes=None)
        self.recusa("de 1 a 50 pacotes", pacotes=[f"p{i}==1.0" for i in range(51)])

    def test_python_e_plataforma_fora_da_forma_recusam(self):
        for versao in ("3", "4.0", "3.12; x", "3.12.1", "python3.12", ""):
            with self.subTest(versao=versao):
                self.recusa("use X.Y", python_versao=versao)
        self.recusa("pede --python-versao", plataformas=["manylinux2014_x86_64"])
        for plataforma in ("manylinux 2014", "A;b", "x$y", "", "linux-x86_64", "a" * 65):
            with self.subTest(plataforma=plataforma):
                self.recusa("minúsculas, números e sublinhado", python_versao="3.12", plataformas=[plataforma])
        self.recusa("até 6", python_versao="3.12", plataformas=[f"p{i}" for i in range(7)])

    def test_destino_fora_de_outputs_em_data_no_candidato_ou_fora_da_forma_recusa(self):
        (self.proj / "data" / "rodas").mkdir(parents=True)
        for rodas in ("../outro", "data/rodas", "plugins-candidatos/novo", "plugins-candidatos/demo-kit", "outputs", ".",
                      str(self.base), str(self.outro), "outros/rodas", "outputs/rodas com espaço", "outputs/rodas$x",
                      "outputs/rodas`x", "outputs/rodas%x", "outputs/rodas!x", "outputs/rodas^x", "outputs/../data/x",
                      "outputs/rodas;x", "outputs/ro~1", "outputs/a\nb", "OUTPUTS/rodas", "Outputs/rodas"):  # no Ubuntu, outra pasta
            with self.subTest(rodas=rodas):
                with self.assertRaises(MOD.CandidatoRecusado):
                    self.baixar(rodas=rodas)

    def test_destino_com_ligacao_no_caminho_recusa(self):
        fora = self.base / "fora"
        fora.mkdir()
        (self.proj / "outputs").mkdir()
        criar_ligacao_dir(self.proj / "outputs" / "atalho", fora)
        with self.assertRaises(MOD.CandidatoRecusado) as ctx:
            self.baixar(rodas="outputs/atalho/rodas")
        self.assertIn("ligação", " ".join(ctx.exception.motivos))
        self.assertFalse((fora / "rodas").exists())

    def test_skill_candidato_e_sessao_recusam_como_o_travar(self):
        pasta = self.candidato_com_scripts()
        for skill in ("nao-existe", "Busca", "../busca", "", "ola/x"):
            with self.subTest(skill=skill), self.assertRaises(MOD.CandidatoRecusado):
                self.baixar(pasta=pasta, skill=skill)
        with self.assertRaises(MOD.CandidatoRecusado) as sem_script:  # a skill ola é só Markdown
            self.baixar(pasta=pasta, skill="ola")
        self.assertIn("sem skills/ola/scripts/*.py", " ".join(sem_script.exception.motivos))
        solto = self.base / "solto"
        solto.mkdir()
        with self.assertRaises(MOD.CandidatoRecusado) as ctx:
            self.baixar(pasta=solto)
        self.assertIn("baixar só para candidato em projects/<p>/plugins-candidatos/", " ".join(ctx.exception.motivos))
        with mock.patch.dict(os.environ, {"FUNDACAO_" + "PROJECT": "outro"}), self.assertRaises(MOD.CandidatoRecusado):
            self.baixar(pasta=pasta)  # a sessão de outro projeto não prepara o download do candidato deste

    def test_caminho_com_caractere_que_o_terminal_expande_recusa(self):
        for ruim in ('E:/a"b', "E:/a$b", "E:/a`b", "E:/a%PATH%b", "E:/a!b", "E:/a^b", "E:/a\nb", "E:/a\u202eb", "E:/a\u200bb"):
            with self.subTest(caminho=ruim), self.assertRaises(MOD.CandidatoRecusado):
                MOD._para_o_terminal(ruim)
        self.assertEqual(MOD._para_o_terminal("E:/Meu Projeto/fundação (2)/x"), '"E:/Meu Projeto/fundação (2)/x"')

    def test_aspas_tipograficas_que_o_powershell_trata_como_aspas_duplas_recusam(self):
        # U+201C, U+201D e U+201E fecham as aspas no PowerShell (terminal padrão do titular no Windows); as de uma
        # letra só (U+2018 a U+201B) e a U+201F entram junto: nenhuma aspa tipográfica cabe num caminho que se cola.
        for codigo in (0x2018, 0x2019, 0x201A, 0x201B, 0x201C, 0x201D, 0x201E, 0x201F):
            ruim = "E:/r/projects/demo/plugins-candidatos/demo-x" + chr(codigo) + "; Write-Output INJETADO; " + chr(codigo) + "y"
            with self.subTest(codigo=hex(codigo)), self.assertRaises(MOD.CandidatoRecusado):
                MOD._para_o_terminal(ruim)

    def test_barra_invertida_fora_do_windows_recusa(self):
        # No Linux o `as_posix()` mantém a barra invertida, e `"x\"` não fecha as aspas no bash: o comando ficaria preso.
        # No Windows ela já vira barra normal. Aqui o `Path` do módulo vira o do Linux (vale nos dois sistemas).
        barra = chr(92)
        with mock.patch.object(MOD, "Path", PurePosixPath):
            for ruim in ("/m/projects/demo/plugins-candidatos/x" + barra, "/m/a" + barra + "b"):
                with self.subTest(caminho=ruim), self.assertRaises(MOD.CandidatoRecusado):
                    MOD._para_o_terminal(ruim)
            self.assertEqual(MOD._para_o_terminal("/m/a/b"), '"/m/a/b"')

    def test_candidato_de_nome_fora_do_nome_de_plugin_recusa_ponta_a_ponta(self):
        # A pasta do candidato é escolhida por quem cria pastas no projeto: o nome tem de ser o do `montar` (minúsculas,
        # números e hífen), senão ele iria para o `travar` impresso, que o titular cola fora da sessão.
        for nome in ("demo-kit" + chr(0x201D) + ";Write-Output-INJETADO;#", "demo" + chr(0x201C) + "kit", "Demo-Kit",
                     "demo kit", "demo_kit", "demo-kit" + chr(0x201E)):
            with self.subTest(nome=nome):
                pasta = self.candidato_com_scripts(nome=nome)
                with self.assertRaises(MOD.CandidatoRecusado) as ctx:
                    self.baixar(pasta=pasta)
                self.assertIn("nome do candidato", " ".join(ctx.exception.motivos))
                self.assertFalse((self.proj / RODAS).exists())

    def test_pela_linha_de_comando(self):
        pasta = self.candidato_com_scripts()
        r = rodar("baixar", "--pasta", pasta, "--skill", "busca", "--rodas", RODAS, "--pacote", "alfa==1.0", "--pacote",
                  "beta==2.0", "--python-versao", "3.12", "--plataforma", "manylinux2014_x86_64")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        saida = json.loads(r.stdout)
        self.assertTrue(saida["nada_foi_baixado"])
        self.assertIn("--platform manylinux2014_x86_64", saida["comando"])
        self.assertTrue(saida["comando"].endswith(" alfa==1.0 beta==2.0"), saida["comando"])
        self.assertFalse((self.proj / RODAS).exists())
        base = ("--pasta", pasta, "--skill", "busca")
        for ruim in (base + ("--rodas", RODAS, "--pacote", "alfa"), base + ("--rodas", "data/x", "--pacote", "alfa==1.0"),
                     base + ("--rodas", RODAS)):
            with self.subTest(ruim=ruim[3:]):
                recusa = rodar("baixar", *ruim)
                self.assertEqual(recusa.returncode, 2, recusa.stdout + recusa.stderr)
                self.assertIn("recusado", recusa.stdout)


if __name__ == "__main__":
    unittest.main()
