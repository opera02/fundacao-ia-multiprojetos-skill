"""1.7.12, lote c-wsl-sh (H1): a falta do `corepack` no Ubuntu é aviso, não pendência.

Nada da fundação usa o corepack; o preparo do Ubuntu terminava com o código 3 só por ele. Agora o relato é
`[aviso] corepack`, com a versão e o comando, e o código só é 3 por outra pendência (por exemplo, node sem npm).
Também confere o texto do aviso do `--canario`, que antes contradizia `fundacao_titular.py`.

A parte (a) é de texto e roda em qualquer sistema. As partes (b) e (c) rodam o bash de verdade e só valem no Linux
(no Windows pulam, como o resto do `test_host_wsl.py`).
"""

from __future__ import annotations

import re
import shutil
import tempfile
import unittest
from pathlib import Path

from apoio import SKILL
from test_host_wsl import DPKG_INSTALADO, PODE, VAZIO, montar_raiz, rodar_bash

PREPARAR = SKILL / "assets" / "host" / "wsl" / "preparar-wsl.sh"
BLOCO = "[interop]" + chr(10) + "enabled=false" + chr(10) + "appendWindowsPath=false" + chr(10)
CAMINHO_SISTEMA = "/usr/bin:/bin"


class TextoDoPreparo(unittest.TestCase):
    def setUp(self):
        self.texto = PREPARAR.read_text(encoding="utf-8")

    def test_corepack_ausente_e_aviso_com_a_versao_fixada(self):
        self.assertFalse("relata pendente corepack" in self.texto, msg="o corepack voltou a ser pendência")
        linha = next((l for l in self.texto.splitlines() if 'relata aviso corepack "' in l), "")
        self.assertTrue(linha, msg="falta o aviso do corepack")
        self.assertIn("cd / && sudo npm install -g --ignore-scripts corepack@$COREPACK_VERSAO", linha,
                      msg="o comando do aviso perdeu o cd / ou o --ignore-scripts")
        self.assertRegex(self.texto, re.compile(r"^COREPACK_VERSAO=0\.36\.0(?:\s|$)", re.MULTILINE))

    def test_cabecalho_nao_da_o_corepack_como_causa_do_codigo_3(self):
        codigos = self.texto.split("# Códigos:", 1)[1].split("\n\n", 1)[0]
        self.assertIn("só aviso", codigos, msg="o cabeçalho dos códigos não diz que o corepack é só aviso")
        sem_aviso = codigos.replace("a falta do corepack é só aviso", "")
        self.assertNotIn("corepack", sem_aviso, msg="o corepack aparece nos códigos fora da frase do aviso")

    def test_aviso_sem_canario_diz_o_que_o_codigo_faz(self):
        """`fundacao_titular.py` manda rodar "sem --canario, se ele já está instalado": o aviso do preparo diz que vale
        o relatório já instalado, e só sem ele nenhuma abertura vale."""
        linha = next(l for l in self.texto.splitlines() if "relata aviso canario" in l)
        self.assertIn("já instalado", linha, msg="o aviso não fala do relatório já instalado")
        self.assertIn("SHA-256", linha, msg="o aviso não diz que o portão confere o SHA-256")
        self.assertIn("sondas", linha, msg="o aviso não diz que o portão confere as sondas")
        self.assertIn("aceite de risco", linha, msg="o aviso não diz do aceite de risco")
        self.assertNotIn("'sem --canario: nenhuma abertura", linha, msg="o aviso voltou ao texto antigo")


@unittest.skipUnless(PODE, "1.7.12: roda o preparar-wsl.sh no bash do Linux (com flock e /usr/bin/python3)")
class PreparoNoBash(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="preparar-wsl-corepack-")).resolve()
        self.skill, self.raiz = montar_raiz(self.base)
        self.home = self.base / "home"
        versoes = self.home / ".local" / "share" / "claude" / "versions"
        versoes.mkdir(parents=True)
        binario = versoes / "2.1.302"
        binario.write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8", newline=chr(10))
        binario.chmod(0o755)
        self.falsos = self.base / "bin-falso"
        self.falsos.mkdir()
        (self.base / "tmp").mkdir()
        self.conf = self.base / "tmp" / "wsl.conf"
        self.conf.write_text("[boot]" + chr(10) + "systemd=true" + chr(10) + BLOCO, encoding="utf-8", newline=chr(10))

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def falso(self, nome: str, conteudo: str = VAZIO):
        (self.falsos / nome).write_text(conteudo, encoding="utf-8", newline=chr(10))
        (self.falsos / nome).chmod(0o755)

    def simular(self, versao: str = "2.1.302"):
        """Roda o preparar-wsl.sh da skill de ensaio (como `test_host_wsl.PrepararWslNoBash`): o kit da raiz de ensaio
        é cópia do dela. Com o da skill de verdade, o preparo recusava "o kit da raiz difere do kit da skill" (Ubuntu,
        28/11/2026: código 1 no teste do corepack)."""
        env = {"HOME": str(self.home), "PATH": str(self.falsos) + ":" + CAMINHO_SISTEMA}
        sem = self.base / "sem-interop"
        preparar = self.skill / "assets" / "host" / "wsl" / "preparar-wsl.sh"
        return rodar_bash(preparar, "--raiz", self.raiz, "--projeto", "caso-real", "--titular", "titular",
                          "--wsl-conf", self.conf, "--python", "/usr/bin/python3", "--claude-versao", versao,
                          "--perfil-windows", "/mnt/c/Users/<usuario>", "--area-raiz", self.base / "area",
                          "--bin", self.base / "bin", "--temp-base", self.base / "tmp", "--sonda-interop-cmd", sem,
                          "--sonda-interop-binfmt", sem, "--simular", env_extra=env)

    def test_sem_corepack_o_preparo_avisa_e_nao_termina_com_pendencia(self):
        if any(Path(p).exists() for p in ("/usr/bin/corepack", "/bin/corepack")):
            self.skipTest("o corepack existe neste Linux: não dá para simular a falta")
        for nome in ("bwrap", "socat", "npm"):
            self.falso(nome)
        self.falso("dpkg-query", DPKG_INSTALADO)
        r = self.simular()
        saida = r.stdout + r.stderr
        self.assertEqual(r.returncode, 0, saida)
        # Só a linha do item "corepack": o caminho temporário do teste também traz a palavra (aviso da skill em /mnt).
        linha = next(l for l in r.stdout.splitlines()
                     if l.lstrip().startswith(("[aviso] corepack", "[pendente] corepack", "[erro] corepack")))
        self.assertIn("[aviso] corepack", linha)
        self.assertIn("corepack@0.36.0", linha)
        self.assertNotIn("[pendente]", r.stdout)

    def test_outra_pendencia_continua_dando_codigo_3_sem_depender_do_npm_do_sistema(self):
        """Com o npm falso e sem corepack, o Claude Code de uma versão ausente é pendência: código 3, e o corepack
        segue só aviso. Não depende de o Linux ter ou não o /usr/bin/npm."""
        if any(Path(p).exists() for p in ("/usr/bin/corepack", "/bin/corepack")):
            self.skipTest("o corepack existe neste Linux: não dá para simular a falta")
        for nome in ("bwrap", "socat", "npm"):
            self.falso(nome)
        self.falso("dpkg-query", DPKG_INSTALADO)
        r = self.simular("2.1.303")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("[pendente] claude", r.stdout)
        self.assertIn("[aviso] corepack", r.stdout)
        self.assertNotIn("[pendente] corepack", r.stdout)


if __name__ == "__main__":
    unittest.main()
