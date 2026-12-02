"""1.7.12, B14 (resíduo do R1710-KIT-F3): o alias do `.git/config` sem `!` que chama subcomando que roda programa.

Até a 1.7.11 a conferência do config recusava o alias com `!` e o que começa por opção global do git (-c). Um alias
como `rebase --exec <comando>`, `difftool --extcmd <programa>`, `submodule foreach <comando>` ou `bisect run <comando>`
entrava na cópia de segurança e voltava na restauração: o primeiro uso do alias rodava o programa. A regra agora é por
lista de PERMITIDOS (config_git_alias.py): só o alias cujo subcomando é de leitura entra; o resto fica fora da cópia e
volta sem o alias (o titular o refaz, se quiser). O que a lista decide é o mesmo nas duas regras (kit e
scripts/git_projeto.py): scripts/tests/test_regras_da_copia_iguais.py confere.
Dados fictícios; o git, quando usado, roda sem a configuração do sistema e do usuário.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from helpers import KIT  # noqa: F401 — põe o kit no caminho de importação

from fundacao.core import config_git, manutencao

GIT = shutil.which("git")

RODAM = {
    "rebase --exec programa-ficticio --root": "alias.zz",
    "rebase -x programa-ficticio --root": "alias.zz",
    "rebase -i --exec programa-ficticio HEAD~1": "alias.zz",
    "difftool --extcmd=programa-ficticio": "alias.zz",
    "difftool -y --extcmd programa-ficticio": "alias.zz",
    "submodule foreach programa-ficticio": "alias.zz",
    "bisect run programa-ficticio": "alias.zz",
    "filter-branch --tree-filter programa-ficticio": "alias.zz",
    '"rebase" --exec programa-ficticio': "alias.zz",          # a forma entre aspas: o git tira as aspas
    "'rebase' --exec programa-ficticio": "alias.zz",
    "rebase\\ --exec programa-ficticio": "alias.zz",          # com barra: uma palavra só, não é subcomando de leitura
    "  rebase --exec programa-ficticio": "alias.zz",
    "log --exec programa-ficticio": "alias.zz",               # opção que roda programa, mesmo num subcomando de leitura
    "diff --extcmd=programa-ficticio": "alias.zz",
    # fora da lista de leitura: sai da cópia (lista de permitidos)
    "br branch -vv": "alias.zz",
    "branch -vv": "alias.zz",
    "checkout main": "alias.zz",
    # alias que chama alias: a lista decide, o outro é conferido à parte
    "outro-alias": "alias.zz",
    "log 'aspas abertas": "alias.zz",                         # o git não lê: fica fora
    "log barra-no-fim\\": "alias.zz",
}
# Rodada 2 (D1): a opção --output grava o que o git imprime em qualquer arquivo (o .git/config, um gancho): o alias
# que a traz não é "de leitura". Vale para os sete subcomandos da lista que a aceitam (conferido com o git 2.56.0
# real: cada valor de GRAVAM cria saida.txt; o TestComOGitReal confere isso de novo a cada rodada).
GRAVAM = [
    "log -1 --output=saida.txt", "log --output saida.txt", "show -s --output=saida.txt", "diff --output=saida.txt",
    "diff-tree --output=saida.txt HEAD", "rev-list --output=saida.txt HEAD", "shortlog --output=saida.txt",
    "blame --output=saida.txt arquivo.txt",
    # O `--` só encerra as opções quando nenhuma opção veio antes: no shortlog e no blame, `-S --` leva o `--` como
    # valor e o `--output` seguinte ainda é opção (o git real gravou).
    "shortlog -S -- --output=saida.txt", "blame -G -- --output=saida.txt arquivo.txt",
    # D2: aspas simples não tiram o sentido da barra (o git as mantém literais); o kit via 3 palavras e escondia
    # o --output.
    "log -1 '--format=%B\\' --output=saida.txt '--format=%B\\'",
    # Rodada 3 (r2-2, defeito 1): no blame o `--` não encerra as opções: `-- arquivo.txt --output=x` cria ou ZERA o
    # arquivo (o git real gravou; com --output=.git/config o config fica com 0 bytes). Idem shortlog e blame com a opção
    # depois do caminho, sem `--` (o arquivo nasce antes do erro).
    "blame -- arquivo.txt --output=saida.txt", "shortlog HEAD arquivo.txt --output=saida.txt",
    "blame arquivo.txt arquivo.txt --output=saida.txt",
]
# Mais os que gravam o .git/config (não rodam no git real aqui: reescrevem o config do ensaio) e os que o git não grava
# mas a regra recusa de propósito (rodada 3: a regra não depende da posição; qualquer palavra, antes ou depois do `--`,
# que seja uma das opções, inteira, abreviada, em outra caixa ou com o valor na palavra seguinte, recusa o alias).
RODAM.update({v: "alias.zz" for v in GRAVAM + [
    "log -1 --output=.git/config", "log -1 --format=%B --output=.git/config", "log --oneline -- --output=x",
    "blame -- arquivo.txt --output=.git/config", "blame HEAD -- arquivo.txt --output=x", "diff -- --output=x",
    "diff HEAD -- --output=x", "log HEAD -- --output=x", "shortlog HEAD -- --output=x", "status -- --output=x",
    "log -- arquivo.txt --output x", "diff -- --exec", "blame -- arquivo.txt --exec=x", "log --outpu=x",
    "log --o=x", "log --OUTPUT=x", "diff -- arquivo.txt --Output", "show --ext=x", "log --open=x", "log --upload=x",
    "log --rec=x",
    # Correção da r3 (r3-r1-1, defeito 1): `<sub> --help` vira `git help <sub>`, que roda o visualizador de ajuda que o
    # config escolhe (navegador, man, man.<x>.cmd). Recusa em qualquer posição e abreviada, como as outras.
    "log --help", "status --help", "blame --help", "rev-parse --help", "log -1 --help", "diff -- --help",
    "blame -- arquivo.txt --help", "log --hel", "show --he", "log --h", "log --HELP"]})
# Só pela regra de palavras (o texto cru de um arquivo de config não leva \v com segurança): \v e \f não separam
# palavras no git (só espaço, tab, \n e \r), então "log\v-1" é uma palavra só, que não é subcomando.
RODAM_SO_PELA_REGRA = ["log\x0b-1", "log\x0c-1", "status\x0b--output=x"]
NAO_RODAM = ["log --oneline --graph", "status -sb", "diff --stat", "diff -- -c", "show --stat HEAD",
             "log -1 --format=%H", "shortlog -sn", "describe --tags", "blame -L 1,5 arquivo.txt", "ls-files -m",
             "rev-parse --short HEAD", '"log" --oneline', "log --pretty=format:'%h %s' -20", "", "  ",
             # D1: parecida com --output, mas outra opção (o git não a trata como gravação). Rodada 3: caminho depois do
             # `--` entra; "--output" depois do `--` passou para RODAM (a regra não depende da posição).
             "log --output-indicator-new=+", "diff --output-indicator-old=- --stat", "log --oneline -- arquivo.txt",
             "blame -- arquivo.txt", "log --exclude=x --all", "diff --ext-diff",
             "log --help-all", "diff --histogram",  # r3-r1-1: parecidas com --help, mas o git não abre a ajuda
             "log '--format=%B\\'"]  # D2: barra dentro de aspas simples é literal: o git lê (palavra --format=%B\)


def config(valor: str) -> str:
    return "[alias]\n\tzz = " + valor + "\n"


class TestAliasPorListaDePermitidos(unittest.TestCase):
    def test_alias_que_roda_programa_fica_fora(self):
        for valor, chave in RODAM.items():
            with self.subTest(valor=valor):
                entre_aspas = '"' + valor.replace("\\", "\\\\").replace('"', '\\"') + '"'
                self.assertEqual(manutencao.motivo_do_config(config(entre_aspas)),
                                 f"programa configurado ({chave})")
                self.assertIsNotNone(config_git.motivo_da_chave("alias.zz", valor))

    def test_alias_de_leitura_entra(self):
        for valor in NAO_RODAM:
            with self.subTest(valor=valor):
                self.assertIsNone(config_git.motivo_da_chave("alias.zz", valor))
        self.assertIsNone(manutencao.motivo_do_config("[alias]\n\tlg = log --oneline --graph\n\tst = status -sb\n"))
        self.assertIsNone(config_git.motivo_da_chave("alias.zz", None))  # chave sem valor: o git não a roda

    def test_o_que_a_regra_de_antes_ja_recusava_continua_recusado(self):
        for valor in ("!programa-ficticio", " !programa-ficticio", "-c diff.external=x diff", '"-c" x', "\\-c x",
                      "--exec-path=/x zz", "--config-env=core.pager=V log", " -p log"):
            with self.subTest(valor=valor):
                self.assertIsNotNone(config_git.motivo_da_chave("alias.zz", valor))

    def test_v_e_f_nao_separam_palavras_como_no_git(self):
        for valor in RODAM_SO_PELA_REGRA:
            with self.subTest(valor=valor):
                self.assertIsNotNone(config_git.motivo_da_chave("alias.zz", valor))

    def test_o_motivo_cita_o_alias_que_causou_a_recusa(self):
        """Decisão do coordenador (dúvida 1): `co = checkout` deixa o config fora; o motivo diz qual alias foi."""
        texto = "[alias]\n\tst = status -sb\n\tco = checkout\n\tlg = log --oneline\n"
        self.assertEqual(manutencao.motivo_do_config(texto), "programa configurado (alias.co)")
        self.assertEqual(manutencao.motivo_do_config("[alias]\n\tsaida = blame -- a.txt --output=b.txt\n"),
                         "programa configurado (alias.saida)")

    def test_subsecao_do_alias_de_texto_livre_nao_sai_no_motivo(self):
        """r3-r2-1: a subseção do alias é texto livre do config; com cara de endereço ou senha, o motivo mostra <x>."""
        # em partes: a varredura de segredo lê o texto
        com_cara_de_endereco = "joao:" + "senha" + "123" + "@" + "servidor"
        for sub in (com_cara_de_endereco, "a/b", "com espaco", "x" * 41, "esc" + chr(27) + "[31m"):
            with self.subTest(sub=sub):
                texto = f'[alias "{sub}"]\n\tcommand = checkout\n'
                self.assertEqual(manutencao.motivo_do_config(texto), "programa configurado (alias.<x>)")

    def test_alias_por_subsecao_cita_o_nome_do_alias(self):
        """r3-r1-1, defeito 2: o git 2.56 aceita `[alias "l"] command = ...`; o motivo diz alias.l, não
        alias.command."""
        self.assertEqual(manutencao.motivo_do_config('[alias "l"]\n\tcommand = log -1 --output=saida.txt\n'),
                         "programa configurado (alias.l)")

    def test_a_mensagem_diz_o_motivo_sem_o_valor(self):
        motivo = config_git.motivo_da_chave("alias.zz", "rebase --exec segredo-ficticio-123")
        self.assertIn("subcomando", motivo)
        self.assertNotIn("segredo-ficticio-123", motivo)


class TestChavesDeAjudaDoGit(unittest.TestCase):
    """1.7.12, COPIA-4: `help.format`, `help.htmlPath`, `help.browser` e `man.viewer` escolhem o que o `git help` abre
    (arquivo, endereço ou visualizador); ficam fora da cópia como as outras chaves que rodam programa."""

    FORA = {
        "help.htmlpath": ("C:/pasta-ficticia/docs", "//servidor-ficticio/docs", "https://exemplo.invalid/docs", "x"),
        "help.browser": ("navegador-ficticio",),
        "help.format": ("html", "web", "HTML", "Web", " html ", "", "outro"),
        "man.viewer": ("man", "navegador-ficticio"),
        "man.x.cmd": ("c",), "man.x.path": ("p",),  # controle: já eram barradas
    }
    ENTRA = {"help.format": ("man", "info", "MAN", " info "), "help.autocorrect": ("20", "prompt"),
             "help.x": ("1",), "man.x.y": ("z",), "manual.viewer": ("x",)}

    def test_chave_de_ajuda_que_abre_programa_ou_endereco_fica_fora(self):
        for chave, valores in self.FORA.items():
            for valor in valores:
                with self.subTest(chave=chave, valor=valor):
                    self.assertIsNotNone(config_git.motivo_da_chave(chave, valor))

    def test_ajuda_em_man_ou_info_e_as_outras_chaves_help_entram(self):
        for chave, valores in self.ENTRA.items():
            for valor in valores:
                with self.subTest(chave=chave, valor=valor):
                    self.assertIsNone(config_git.motivo_da_chave(chave, valor))

    def test_o_config_inteiro_fica_fora_com_o_motivo_e_sem_o_valor(self):
        casos = {("[help]\n\tformat = html\n\thtmlPath = //servidor-ficticio/docs\n", "help.format"),
                 ("[help]\n\thtmlPath = https://exemplo.invalid/docs\n", "help.htmlpath"),
                 ("[help]\n\tbrowser = navegador-ficticio\n", "help.browser"),
                 ("[man]\n\tviewer = navegador-ficticio\n", "man.viewer"),
                 ('[Help]\n\tHTMLPATH = x\n', "help.htmlpath")}
        for texto, chave in casos:
            with self.subTest(chave=chave):
                motivo = manutencao.motivo_do_config(texto)
                self.assertEqual(motivo, f"programa configurado ({chave})")
                self.assertNotIn("servidor-ficticio", motivo)
        self.assertIsNone(manutencao.motivo_do_config("[help]\n\tformat = man\n\tautocorrect = 20\n[man]\n"))


@unittest.skipUnless(GIT, "git ausente: a parte com o git real fica pulada")
class TestComOGitReal(unittest.TestCase):
    """Guarda: o alias que a regra recusa roda de verdade no git (senão o teste acima não provaria nada)."""

    def setUp(self):
        self.pasta = Path(tempfile.mkdtemp(prefix="alias-git-1712-"))
        self.addCleanup(shutil.rmtree, self.pasta, True)
        self.env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_TERMINAL_PROMPT": "0", "GIT_AUTHOR_NAME": "t",
                    "GIT_AUTHOR_EMAIL": "t" + "@" + "exemplo.invalid",
                    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t" + "@" + "exemplo.invalid"}

    def git(self, *args):
        return subprocess.run([GIT, "-C", str(self.pasta), *args], env=self.env, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=120)

    def test_rebase_exec_roda_na_origem_e_o_config_fica_fora_da_copia(self):
        self.assertEqual(self.git("init", "-q").returncode, 0)
        self.assertEqual(self.git("commit", "-q", "--allow-empty", "-m", "um").returncode, 0)
        valor = "rebase --exec 'echo rodou > marca-rodou.txt' --root"
        self.assertEqual(self.git("config", "alias.zz", valor).returncode, 0)
        self.git("zz")
        self.assertTrue((self.pasta / "marca-rodou.txt").exists(),
                        "o alias não rodou na origem: o teste não prova nada")
        texto = (self.pasta / ".git" / "config").read_bytes()
        self.assertEqual(manutencao.motivo_do_config(texto), "programa configurado (alias.zz)")

    def test_help_htmlpath_do_repositorio_manda_no_git_help_e_o_kit_o_recusa(self):
        """COPIA-4: o git real usa o `help.htmlPath` do config do repositório (caminho que não existe: o git recusa com
        o caminho e não abre navegador nenhum); a regra tem de deixar a chave fora da cópia."""
        self.assertEqual(self.git("init", "-q").returncode, 0)
        alvo = (self.pasta / "docs-inexistente").as_posix()
        self.assertEqual(self.git("config", "help.htmlPath", alvo).returncode, 0)
        r = self.git("help", "-w", "log")
        self.assertEqual(r.returncode, 128, r.stderr)
        self.assertIn("docs-inexistente", r.stderr, "o git não usou o help.htmlPath: o caso não prova nada")
        self.assertEqual(manutencao.motivo_do_config((self.pasta / ".git" / "config").read_bytes()),
                         "programa configurado (help.htmlpath)")

    def _repositorio(self):
        self.assertEqual(self.git("init", "-q").returncode, 0)
        (self.pasta / "arquivo.txt").write_text("x\n")
        self.assertEqual(self.git("add", "arquivo.txt").returncode, 0)
        self.assertEqual(self.git("commit", "-q", "-m", "um").returncode, 0)

    def test_alias_com_output_grava_na_origem_e_o_kit_o_recusa(self):
        """D1 (rodada 2): o git real GRAVA o arquivo que o alias manda; a regra de 'leitura' tem de recusar cada um."""
        self._repositorio()
        marca = self.pasta / "saida.txt"
        for valor in GRAVAM:
            marca.unlink(missing_ok=True)
            with self.subTest(valor=valor):
                self.assertEqual(self.git("config", "alias.zz", valor).returncode, 0)
                self.git("zz")
                self.assertTrue(marca.exists(), "o git não gravou: o caso não prova nada (ou o git mudou)")
                self.assertIsNotNone(config_git.motivo_da_chave("alias.zz", valor))
                self.assertEqual(manutencao.motivo_do_config((self.pasta / ".git" / "config").read_bytes()),
                                 "programa configurado (alias.zz)")

    def test_alias_que_reescreve_o_config_com_fsmonitor_e_recusado(self):
        """O caso dos revisores: `log --output=.git/config --format=...` troca o config por um com core.fsmonitor."""
        self._repositorio()
        valor = "log -1 --output=.git/config --format='[core]%nfsmonitor=echo rodou'"
        self.assertEqual(self.git("config", "alias.zz", valor).returncode, 0)
        antes = (self.pasta / ".git" / "config").read_bytes()
        self.assertIsNotNone(manutencao.motivo_do_config(antes), "o alias gravador ficou na cópia")
        self.git("zz")
        depois = (self.pasta / ".git" / "config").read_bytes()
        self.assertIn(b"fsmonitor", depois, "o git não reescreveu o config: o caso não prova nada")
        self.assertEqual(manutencao.motivo_do_config(depois), "programa configurado (core.fsmonitor)")

    def test_o_que_a_regra_aceita_com_o_nome_output_nao_grava(self):
        """O reverso: o que a regra deixa passar com o nome output (--output-indicator-*) o git real não grava.
        (Rodada 3: o `--output` depois do `--` a regra agora recusa em qualquer posição; esses casos foram para
        RODAM.)"""
        self._repositorio()
        marca = self.pasta / "saida.txt"
        for valor in ("log -1 --output-indicator-new=+", "diff --output-indicator-old=- HEAD",
                      "show --output-indicator-context=x HEAD", "blame --output-indicator-new=+ arquivo.txt",
                      "blame -- arquivo.txt"):
            marca.unlink(missing_ok=True)
            with self.subTest(valor=valor):
                self.assertEqual(self.git("config", "alias.zz", valor).returncode, 0)
                self.git("zz")
                self.assertFalse(marca.exists(), "o git gravou o que a regra aceita")
                self.assertIsNone(manutencao.motivo_do_config((self.pasta / ".git" / "config").read_bytes()))

    def test_alias_com_help_roda_o_visualizador_e_o_kit_o_recusa(self):
        """r3-r1-1, defeito 1: `<sub> --help` vira `git help <sub>`, que roda o visualizador que o config escolhe. Sem
        navegador: help.format=man e um man.<x>.cmd que só cria marca.txt, num config global do ensaio (o do repositório
        fica só com o alias). No Windows o git não acha o /bin/sh e avisa "failed to exec": a tentativa também conta."""
        self._repositorio()
        fora = Path(tempfile.mkdtemp(prefix="alias-git-1712-global-"))
        self.addCleanup(shutil.rmtree, fora, True)
        (fora / "config").write_text('[help]\n\tformat = man\n[man]\n\tviewer = marca\n'
                                     '[man "marca"]\n\tcmd = echo rodou > marca.txt\n')
        self.env["GIT_CONFIG_GLOBAL"] = str(fora / "config")
        marca = self.pasta / "marca.txt"
        for valor, roda in (("log --help", True), ("status --help", True), ("blame --help", True),
                            ("rev-parse --help", True), ("log --help-all", False), ("diff --histogram", False)):
            marca.unlink(missing_ok=True)
            with self.subTest(valor=valor):
                self.assertEqual(self.git("config", "alias.zz", valor).returncode, 0)
                saida = self.git("zz")
                tentou = marca.exists() or "failed to exec 'echo rodou" in saida.stderr
                self.assertEqual(tentou, roda, "o git mudou: o caso não prova o que diz")
                motivo = manutencao.motivo_do_config((self.pasta / ".git" / "config").read_bytes())
                self.assertEqual(motivo, "programa configurado (alias.zz)" if roda else None)

    def test_alias_por_subsecao_grava_na_origem_e_o_kit_o_recusa(self):
        """r3-r1-1, defeito 2, com o git real: `[alias "l"] command = log -1 --output=saida.txt` grava (git 2.56)."""
        self._repositorio()
        with (self.pasta / ".git" / "config").open("a") as arquivo:
            arquivo.write('[alias "l"]\n\tcommand = log -1 --output=saida.txt\n')
        self.git("l")
        if not (self.pasta / "saida.txt").exists():
            self.skipTest("este git não conhece alias por subseção (anterior ao 2.5x)")
        self.assertEqual(manutencao.motivo_do_config((self.pasta / ".git" / "config").read_bytes()),
                         "programa configurado (alias.l)")


if __name__ == "__main__":
    unittest.main()
