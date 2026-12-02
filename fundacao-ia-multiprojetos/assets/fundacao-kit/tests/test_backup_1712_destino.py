"""1.7.12 — o destino da cópia e os nomes que não entram nela (desenho DESENHO-COPIA-ATUALIZADOR-1.7.12, K4 e K5).

- K4 (A14): o titular informou a pasta das cópias como --destino e leu só "destino de backup não vazio". Agora a recusa
  diz que o --destino é a pasta NOVA desta cópia, nas três entradas (cópia em claro, cópia cifrada e `backup cifrar`).
- K5 (F09): no Windows, o nome com espaço ou ponto no fim (`a.`, `b `) é aberto pelo Win32 sem o fim: o arquivo sumia
  da cópia sem aviso, ou ia o conteúdo de `a` com o nome `a.`. Agora fica fora, listado em `nomes_fora_da_copia`, com
  o aviso. A listagem é testada em qualquer sistema (com o Windows simulado); a cópia inteira, só no Windows, com os
  nomes criados pelo prefixo `\\\\?\\`.
Conteúdos e caminhos fictícios.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from helpers import FoundationTestCase

from fundacao.core import backup, backup_cifrado, copia_cifrada, preparo


def longo(caminho: Path) -> str:
    """O caminho (já absoluto) com o prefixo `\\\\?\\` no Windows (cria e apaga nome com espaço ou ponto no fim); igual
    fora dele. Sem `os.path.abspath`: no Windows, ele mesmo tira o espaço e o ponto do fim."""
    texto = str(caminho)
    return "\\\\?\\" + texto if os.name == "nt" and not texto.startswith("\\\\") else texto


def escrever(caminho: Path, texto: str) -> None:
    with open(longo(caminho), "w", encoding="utf-8", newline="\n") as f:
        f.write(texto)


class TestDestinoOcupado(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="fundacao-destino-"))
        self.addCleanup(shutil.rmtree, self.base, True)
        self.ocupado = self.base / "copias"
        self.ocupado.mkdir()
        (self.ocupado / "semanal-ficticia").mkdir()  # a pasta das cópias, com uma cópia anterior
        (self.base / "raiz").mkdir()

    def conferir(self, exc: FileExistsError) -> None:
        texto = str(exc)
        self.assertIn("pasta NOVA", texto)
        self.assertIn("não a pasta das cópias", texto)
        self.assertIn("<rótulo>", texto)

    def test_copia_em_claro(self):
        with self.assertRaises(FileExistsError) as ctx:
            backup.create_backup(self.base / "raiz", self.ocupado, "ocupado")
        self.conferir(ctx.exception)

    def test_copia_cifrada(self):
        with self.assertRaises(FileExistsError) as ctx:
            copia_cifrada.criar_cifrada(self.base / "raiz", self.ocupado, "ocupado", None,
                                        preparo_local=self.base / "preparo-local")
        self.conferir(ctx.exception)

    def test_backup_cifrar(self):
        with self.assertRaises(FileExistsError) as ctx:
            backup_cifrado.cifrar_copia(self.base / "origem", self.ocupado, None)
        self.conferir(ctx.exception)


class TestListagemSemNomeComFim(unittest.TestCase):
    """`percorrer(..., fora=)` com o Windows simulado: o nome com espaço ou ponto no fim vai para `fora`, sem `lstat`."""

    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="fundacao-f09-"))
        self.addCleanup(shutil.rmtree, longo(self.base), True)
        for nome in ("a", "a.", "b ", "c.md"):
            escrever(self.base / nome, f"conteúdo de {nome!r}")
        os.mkdir(longo(self.base / "pasta."))
        escrever(self.base / "pasta." / "dentro.md", "não é listado: a pasta fica fora")

    def test_fora_com_windows(self):
        fora = []
        with mock.patch.object(preparo, "_WINDOWS", True):
            nomes = [p.name for p, _lig, _st in preparo.percorrer(self.base, fora=fora)]
        self.assertEqual(sorted(nomes), ["a", "c.md"])
        self.assertEqual(sorted(p.name for p in fora), ["a.", "b ", "pasta."])

    def test_sem_lista_ou_fora_do_windows_nada_muda(self):
        with mock.patch.object(preparo, "_WINDOWS", False):
            fora = []
            nomes = {p.name for p, _lig, _st in preparo.percorrer(self.base, fora=fora)}
        self.assertEqual(fora, [])
        if os.name != "nt":  # no Windows, o lstat de "a." cai em "a" (é o defeito): a listagem antiga é só o contraste
            self.assertEqual(nomes, {"a", "a.", "b ", "c.md", "pasta.", "dentro.md"})


@unittest.skipUnless(os.name == "nt", "F09 é do Win32: fora do Windows esses nomes entram na cópia normalmente")
class TestCopiaSemNomeComFim(FoundationTestCase):
    def setUp(self):
        super().setUp()
        self.notas = self.root / "projects" / "juridico-lab" / "notas-f09"
        self.notas.mkdir(parents=True)
        escrever(self.notas / "x", "conteúdo de x\n")
        escrever(self.notas / "x.", "conteúdo de x-ponto\n")
        escrever(self.notas / "b ", "conteúdo de b-espaço\n")
        self.addCleanup(shutil.rmtree, longo(self.root), True)  # depois do tearDown, que não apaga esses nomes
        self.snap = self.root.parent / f"{self.root.name}-snap"
        self.addCleanup(shutil.rmtree, self.snap, True)

    def test_nomes_fora_da_copia_com_aviso(self):
        res = backup.create_backup(self.root, self.snap, "f09-1712")
        base = "projects/juridico-lab/notas-f09/"
        self.assertEqual(res["nomes_fora_da_copia"], [base + "b ", base + "x."])
        caminhos = {f["path"]: f["sha256"] for f in res["files"]}
        self.assertNotIn(base + "x.", caminhos, "o conteúdo de x não vai com o nome x.")
        self.assertNotIn(base + "b ", caminhos)
        self.assertEqual(caminhos[base + "x"], hashlib.sha256(b"conte\xc3\xbado de x\n").hexdigest())
        self.assertTrue(any("espaço ou ponto no fim" in a for a in res["avisos"]), res.get("avisos"))
        self.assertTrue(backup.verify_backup(self.snap, sha256_manifesto=res["sha256_manifesto"])["ok"])


if __name__ == "__main__":
    unittest.main()
