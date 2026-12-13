"""Executáveis filhos não são escolhidos pela pasta de trabalho no Windows nem nos outros sistemas."""

from __future__ import annotations

import os
import subprocess
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from helpers import KIT  # noqa: F401 — põe o kit no caminho de importação

from fundacao.core import decisoes, executaveis, processo


class TestResolucaoSegura(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="executaveis-seguros-")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.atual, self.confiavel = self.base / "repositorio", self.base / "programas"
        self.atual.mkdir()
        self.confiavel.mkdir()

    def test_busca_recusa_resultado_da_pasta_atual_e_preserva_o_path_confiavel(self):
        plantado, real = self.atual / "git.exe", self.confiavel / "git.exe"
        path = os.pathsep.join((str(self.atual), "", "relativa", str(self.confiavel)))
        with mock.patch.object(executaveis.shutil, "which", return_value=str(plantado)) as which:
            self.assertIsNone(executaveis.localizar("git", path=path, pasta_atual=str(self.atual)))
        usado = which.call_args.kwargs["path"].split(os.pathsep)
        self.assertNotIn(str(self.atual), usado)
        self.assertNotIn("", usado)
        self.assertNotIn("relativa", usado)
        with mock.patch.object(executaveis.shutil, "which", return_value=str(real)):
            self.assertEqual(executaveis.localizar("git", path=path, pasta_atual=str(self.atual)), str(real))

    def test_executor_recusa_nome_nu_antes_de_iniciar_processo(self):
        with self.assertRaises(FileNotFoundError):
            processo.executar(["codex"], b"", 1, str(self.atual), {"PATH": str(self.confiavel)})
        with self.assertRaises(FileNotFoundError):
            processo.executar([str(self.atual / "codex.exe")], b"", 1, str(self.atual),
                              {"PATH": str(self.confiavel)})

    def test_sondas_windows_usam_caminho_do_sistema(self):
        esperado = r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
        concluido = subprocess.CompletedProcess([], 0, "TITULAR\n", "")
        with mock.patch.object(decisoes.executaveis, "exigir_do_sistema_windows", return_value=esperado), \
                mock.patch.object(decisoes.subprocess, "run", return_value=concluido) as run:
            self.assertEqual(decisoes._dono_windows(Path(r"C:\ancora")), "TITULAR")
        self.assertEqual(run.call_args.args[0][0], esperado)
        self.assertTrue(executaveis.caminho_absoluto(run.call_args.args[0][0]))

    def test_fallback_de_encerramento_usa_taskkill_do_sistema(self):
        esperado = r"C:\Windows\System32\taskkill.exe"

        class Filho:
            pid = 123

            def __init__(self):
                self.morto = False

            def kill(self):
                self.morto = True

        filho = Filho()
        with mock.patch.object(processo, "os", types.SimpleNamespace(name="nt")), \
                mock.patch.object(processo.executaveis, "exigir_do_sistema_windows", return_value=esperado), \
                mock.patch.object(processo.subprocess, "run") as run:
            processo._encerrar_descendentes(filho, None)
        self.assertEqual(run.call_args.args[0][0], esperado)
        self.assertTrue(filho.morto)


if __name__ == "__main__":
    unittest.main()
