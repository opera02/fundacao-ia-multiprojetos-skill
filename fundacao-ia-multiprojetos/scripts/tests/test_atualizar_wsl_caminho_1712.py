"""atualizar_fundacao.wsl_em_uso chama o wsl.exe pelo caminho completo da pasta de sistema (1.7.12, H4a, lote c-atualizador).

O nome nu ("wsl.exe") deixa o CreateProcess procurar na pasta atual: um `wsl.exe` plantado lá venceria o do sistema, e o
atualizador veria "nenhuma distribuição em execução" com o Ubuntu aberto. Como o kit (core/wsl_estado.py), o caminho vem
de `SystemRoot` (ou `windir`) e só vale se o arquivo existir. Os testes passam `nome_sistema="nt"` e uma pasta de
sistema de ensaio, então rodam em qualquer sistema; nenhum wsl.exe de verdade é executado.
Fundações e pastas fictícias; nenhum dado real."""

from __future__ import annotations

import importlib.util
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from apoio import SCRIPTS


def carregar():
    spec = importlib.util.spec_from_file_location("_atualizar_wsl_1712", SCRIPTS / "atualizar_fundacao.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _Saida:
    stdout = "Ubuntu\ndocker-desktop\n".encode("utf-16-le")


class TestWslPeloCaminhoCompleto(unittest.TestCase):
    def setUp(self):
        self.mod = carregar()
        self.base = Path(tempfile.mkdtemp(prefix="wsl-1712-"))
        self.addCleanup(shutil.rmtree, self.base, ignore_errors=True)
        self.sistema = self.base / "Windows"
        (self.sistema / "System32").mkdir(parents=True)
        self.exe = self.sistema / "System32" / "wsl.exe"
        self.exe.write_bytes(b"")  # arquivo de ensaio: nunca é executado
        self.atual = self.base / "pasta-atual"
        self.atual.mkdir()
        self.plantado = self.atual / "wsl.exe"
        self.plantado.write_bytes(b"")
        self.chamadas, self.opcoes = [], []

    def rodar(self, args, **kw):
        self.chamadas.append(args)
        self.opcoes.append(kw)
        return _Saida()

    def consultar(self, ambiente: dict) -> list:
        def nao_pelo_nome(_nome):
            raise AssertionError("o wsl.exe não pode ser buscado pelo nome (shutil.which)")

        with mock.patch.dict(os.environ, ambiente, clear=True), \
                mock.patch.object(self.mod.subprocess, "run", self.rodar), \
                mock.patch.object(self.mod.shutil, "which", nao_pelo_nome):
            return self.mod.wsl_em_uso(nome_sistema="nt")

    def test_chama_o_wsl_do_sistema_pelo_caminho_absoluto(self):
        self.assertEqual(self.consultar({"SystemRoot": str(self.sistema)}), ["Ubuntu"])
        self.assertEqual(len(self.chamadas), 1)
        comando = self.chamadas[0]
        self.assertEqual(comando[0], str(self.exe))
        self.assertTrue(os.path.isabs(comando[0]))
        self.assertEqual(comando[1:], ["-l", "--running", "-q"])

    def test_windir_vale_quando_falta_o_systemroot(self):
        self.assertEqual(self.consultar({"windir": str(self.sistema)}), ["Ubuntu"])
        self.assertEqual(self.chamadas[0][0], str(self.exe))

    def test_wsl_exe_plantado_na_pasta_atual_nao_e_usado(self):
        """Mesmo que o `which` achasse o arquivo plantado (a busca do Windows começa pela pasta atual), a chamada vai
        para o do sistema."""
        with mock.patch.dict(os.environ, {"SystemRoot": str(self.sistema)}, clear=True), \
                mock.patch.object(self.mod.subprocess, "run", self.rodar), \
                mock.patch.object(self.mod.shutil, "which", lambda _n: str(self.plantado)):
            self.mod.wsl_em_uso(nome_sistema="nt")
        self.assertEqual(self.chamadas[0][0], str(self.exe))
        self.assertNotEqual(self.chamadas[0][0], str(self.plantado))

    def test_sem_o_arquivo_do_sistema_nao_chama_nada(self):
        self.exe.unlink()
        self.assertEqual(self.consultar({"SystemRoot": str(self.sistema)}), [])
        self.assertEqual(self.chamadas, [])  # nem o plantado, nem o nome nu

    def test_sem_systemroot_nem_windir_e_nao_medido_e_nao_chama_nada(self):
        """Revisão r1-2, B1: no Windows, sem a pasta de sistema não se sabe onde está o wsl.exe: "não medido", nunca
        "nenhuma distribuição em execução" (o kit trata assim: core/wsl_estado.py)."""
        self.assertEqual(self.consultar({}), ["(não foi possível consultar o WSL)"])
        self.assertEqual(self.chamadas, [])

    def test_a_entrada_do_wsl_exe_fica_fechada(self):
        """Revisão r1-2, B2: o `wsl.exe` não pode esperar entrada do console (regra dos programas dos testes e do kit)."""
        self.consultar({"SystemRoot": str(self.sistema)})
        self.assertIs(self.opcoes[0].get("stdin"), self.mod.subprocess.DEVNULL)

    def test_falha_ao_consultar_continua_sendo_avisada(self):
        def falha(args, **kw):
            raise OSError("sem acesso")

        with mock.patch.dict(os.environ, {"SystemRoot": str(self.sistema)}, clear=True), \
                mock.patch.object(self.mod.subprocess, "run", falha):
            self.assertEqual(self.mod.wsl_em_uso(nome_sistema="nt"), ["(não foi possível consultar o WSL)"])

    def test_fora_do_windows_nao_consulta(self):
        def nao_chamar(*a, **k):
            raise AssertionError("não pode consultar o wsl.exe fora do Windows")

        with mock.patch.dict(os.environ, {"SystemRoot": str(self.sistema)}), \
                mock.patch.object(self.mod.subprocess, "run", nao_chamar):
            self.assertEqual(self.mod.wsl_em_uso(nome_sistema="posix"), [])


if __name__ == "__main__":
    unittest.main()
