"""1.7.12, L6: o diagnóstico da montagem da raiz no Ubuntu (`scripts/montagem_wsl.py`).

No Windows, o leitor e o diagnóstico com texto de mountinfo fictício e `stat` falso (montagem única, empilhada,
ausente, com espaço escrito `\\040`, raiz fora de `/mnt/`, disco caído). Só no Linux, o `/proc/self/mountinfo` de
verdade numa pasta temporária (montagem única, sem recusa). Só biblioteca padrão; nada da raiz real.
"""

from __future__ import annotations

import errno
import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path

from apoio import SCRIPTS

LINUX = os.name == "posix" and sys.platform.startswith("linux")
RAIZ = "/mnt/e/Fundacao Exemplo"

RAIZ_DO_SISTEMA = "22 1 8:48 / / rw,relatime shared:1 - ext4 /dev/sdd rw,discard,errors=remount-ro"
UMA_DRVFS = "85 22 0:58 / /mnt/e rw,noatime shared:40 - 9p drvfs rw,dirsync,aname=drvfs;path=E:;uid=1000;gid=1000"
OUTRA_DRVFS = "91 22 0:61 / /mnt/c rw,noatime shared:44 - 9p drvfs rw,dirsync,aname=drvfs;path=C:;uid=1000;gid=1000"


def carregar():
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("montagem_wsl_1712", SCRIPTS / "montagem_wsl.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def texto(*linhas) -> str:
    return "\n".join(linhas) + "\n"


def stat_ok(_caminho):
    return os.stat_result((0o40755, 0, 0, 1, 0, 0, 0, 0, 0, 0))


def stat_que_falha(excecao, so_no=None):
    def stat(caminho):
        if so_no is None or os.fspath(caminho).replace(os.sep, "/").endswith(so_no):
            raise excecao
        return stat_ok(caminho)
    return stat


class LeitorDoMountinfo(unittest.TestCase):
    def setUp(self):
        self.m = carregar()

    def test_pontos_decodificados_e_linha_torta_fora(self):
        bruto = texto(RAIZ_DO_SISTEMA, "93 85 0:62 / /mnt/e/Fundacao\\040Exemplo rw - 9p drvfs rw",
                      "linha torta sem separador", "1 2 3 4 /mnt/x 6 7 8 9")
        self.assertEqual(self.m.pontos_de_montagem(bruto), ["/", "/mnt/e/Fundacao Exemplo"])
        self.assertEqual(self.m.decodificar("a\\040b\\011c\\134d"), "a b" + chr(9) + "c" + chr(92) + "d")

    def test_prefixo_mais_longo_e_contagem(self):
        self.assertEqual(self.m.montagens_de(texto(RAIZ_DO_SISTEMA, UMA_DRVFS, OUTRA_DRVFS), RAIZ), ("/mnt/e", 1))
        self.assertEqual(self.m.montagens_de(texto(RAIZ_DO_SISTEMA, UMA_DRVFS, UMA_DRVFS, UMA_DRVFS), RAIZ),
                         ("/mnt/e", 3))
        # /mnt/ee não é prefixo de /mnt/e/...: a pilha em /mnt/ee não conta
        ee = UMA_DRVFS.replace("/mnt/e ", "/mnt/ee ")
        self.assertEqual(self.m.montagens_de(texto(RAIZ_DO_SISTEMA, UMA_DRVFS, ee, ee), RAIZ), ("/mnt/e", 1))
        # a montagem mais funda (com espaço escrito \040) ganha da de /mnt/e
        funda = "93 85 0:62 / /mnt/e/Fundacao\\040Exemplo rw - 9p drvfs rw"
        self.assertEqual(self.m.montagens_de(texto(RAIZ_DO_SISTEMA, UMA_DRVFS, UMA_DRVFS, funda), RAIZ + "/projects"),
                         ("/mnt/e/Fundacao Exemplo", 1))
        self.assertEqual(self.m.montagens_de("", RAIZ), (None, 0))

    def test_ler_mountinfo_ausente_da_none(self):
        with tempfile.TemporaryDirectory() as pasta:
            self.assertIsNone(self.m.ler_mountinfo(os.path.join(pasta, "nao-existe")))
            arquivo = os.path.join(pasta, "mountinfo")
            with open(arquivo, "w", encoding="utf-8", newline="\n") as f:
                f.write(texto(RAIZ_DO_SISTEMA, UMA_DRVFS))
            self.assertEqual(self.m.montagens_de(self.m.ler_mountinfo(arquivo), RAIZ), ("/mnt/e", 1))


class Diagnostico(unittest.TestCase):
    def setUp(self):
        self.m = carregar()

    def diag(self, raiz=RAIZ, *, stat=stat_ok, mountinfo=None, ler=None, projeto="caso-real"):
        kw = {"ler": ler} if ler is not None else {}
        return self.m.diagnostico(raiz, "/mnt/", projeto=projeto, stat=stat, mountinfo=mountinfo, **kw)

    def test_montagem_unica_abre(self):
        d = self.diag(mountinfo=texto(RAIZ_DO_SISTEMA, UMA_DRVFS, OUTRA_DRVFS))
        self.assertTrue(d["ok"], d)
        self.assertEqual((d["problema"], d["aviso"], d["ponto"], d["montagens"]), (None, None, "/mnt/e", 1))

    def test_montagens_empilhadas_recusam_com_o_que_fazer(self):
        d = self.diag(mountinfo=texto(RAIZ_DO_SISTEMA, UMA_DRVFS, UMA_DRVFS, UMA_DRVFS))
        self.assertFalse(d["ok"], d)
        for trecho in ("(E:)", "3 montagens empilhadas em /mnt/e", "feche esta janela", "PowerShell",
                       "wsl --shutdown", "ligue o disco de novo", "abrir-fundacao-caso-real"):
            self.assertIn(trecho, d["problema"])

    def test_disco_caido_recusa_por_qualquer_erro_do_stat_da_raiz(self):
        casos = {"ENODEV": OSError(errno.ENODEV, "No such device"), "EIO": OSError(errno.EIO, "I/O error"),
                 "ENOENT": FileNotFoundError(errno.ENOENT, "No such file or directory"),
                 "ENOTCONN": OSError(errno.ENOTCONN, "not connected")}
        for nome, exc in casos.items():
            with self.subTest(nome):
                lidos = []
                d = self.diag(stat=stat_que_falha(exc), ler=lambda: lidos.append(1) or texto(UMA_DRVFS))
                self.assertFalse(d["ok"], d)
                # o nome do errno é o da plataforma (no Windows, ENOTCONN sai WSAENOTCONN)
                self.assertIn(f"a pasta da raiz deu {errno.errorcode[exc.errno]}", d["problema"])
                self.assertIn(nome, d["problema"])
                self.assertIn("wsl --shutdown", d["problema"])
                self.assertEqual(lidos, [], "com o stat da raiz falhando, o mountinfo nem é lido")

    def test_pasta_do_projeto(self):
        ausente = self.diag(stat=stat_que_falha(FileNotFoundError(errno.ENOENT, "x"), "projects/caso-real"),
                            mountinfo=texto(UMA_DRVFS))
        self.assertTrue(ausente["ok"], "pasta ausente num disco bom: a recusa de sempre da abertura ('ausente')")
        morta = self.diag(stat=stat_que_falha(OSError(errno.EIO, "x"), "projects/caso-real"), mountinfo=texto(UMA_DRVFS))
        self.assertFalse(morta["ok"], morta)
        self.assertIn("a pasta do projeto deu EIO", morta["problema"])

    def test_raiz_fora_de_mnt_nao_le_o_mountinfo(self):
        def nao_leia():
            raise AssertionError("fora de /mnt/ o mountinfo não é lido")
        d = self.diag("/home/titular/fundacao", ler=nao_leia)
        self.assertTrue(d["ok"], d)
        d = self.diag("/home/titular/fundacao", mountinfo=texto(UMA_DRVFS, UMA_DRVFS))
        self.assertTrue(d["ok"], "a pilha em /mnt/e não diz nada da raiz em ext4")
        caida = self.diag("/home/titular/fundacao", stat=stat_que_falha(OSError(errno.EIO, "x")))
        self.assertFalse(caida["ok"], caida)
        self.assertIn("A pasta da fundação não se lê agora", caida["problema"])
        self.assertNotIn("wsl --shutdown", caida["problema"])

    def test_sem_mountinfo_legivel_e_aviso(self):
        d = self.diag(ler=lambda: None)
        self.assertTrue(d["ok"], d)
        self.assertIn("/proc/self/mountinfo", d["aviso"])

    def test_mensagem_sem_controle(self):
        ponto = "/mnt/e" + chr(27) + "[8m"
        linha = UMA_DRVFS.replace("/mnt/e ", ponto + " ")
        d = self.diag(RAIZ.replace("/mnt/e", ponto), mountinfo=texto(linha, linha))
        self.assertFalse(d["ok"], d)
        self.assertNotIn(chr(27), d["problema"])
        self.assertNotIn(chr(10), d["problema"])


@unittest.skipUnless(LINUX and os.path.exists("/proc/self/mountinfo"), "o /proc/self/mountinfo de verdade é do Linux. "
                     "NÃO RODADO no Windows")
class NoLinux(unittest.TestCase):
    def test_mountinfo_de_verdade(self):
        m = carregar()
        texto_real = m.ler_mountinfo()
        self.assertIsNotNone(texto_real)
        self.assertIn("/", m.pontos_de_montagem(texto_real))
        with tempfile.TemporaryDirectory() as pasta:
            (Path(pasta) / "projects" / "caso-real").mkdir(parents=True)
            d = m.diagnostico(pasta, "/mnt/", projeto="caso-real")
            self.assertTrue(d["ok"], d)


if __name__ == "__main__":
    unittest.main()
