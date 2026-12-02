"""1.7.12 — pasta das cópias sincronizada com a nuvem e primeira cópia numa pasta (desenho
DESENHO-COPIA-ATUALIZADOR-1.7.12, K6 e K7).

- K6: `destino_nuvem.detectar` diz, só por marcadores de pasta e de caminho, se o destino fica numa pasta do OneDrive
  (variáveis e registro), do Dropbox (info.json) — confirmado — ou se o Google Drive para computador está instalado —
  possível; marcador ilegível é "não medido", nunca "não sincronizado"; fora do Windows, não medido. O `backup criar`
  avisa W_DESTINO_NA_NUVEM (com a proposta da cópia cifrada) e o `backup situacao` repete.
- K7: a primeira cópia numa pasta das cópias avisa W_PROTEGER_PASTA_DAS_COPIAS (preparar-maquina.ps1 -Backups); a
  segunda na mesma pasta não; outra pasta avisa de novo. Só no Windows (simulado nos testes).
- F09 na CLI: W_NOME_FORA_DA_COPIA no stderr.
Leitores injetados (ambiente, registro, arquivo, pasta): nenhum teste lê o registro, o OneDrive, o Dropbox ou o Google
Drive desta máquina. Caminhos e contas fictícios.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from helpers import FoundationTestCase

from fundacao import cli_backup
from fundacao.__main__ import _con
from fundacao.core import destino_nuvem
from fundacao.core.auth import ENV_PRINCIPAL


def sem_arquivo(caminho):
    raise FileNotFoundError(2, "ausente (fictício)")


class TestDetectar(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="fundacao-nuvem-"))
        self.addCleanup(shutil.rmtree, self.base, True)
        self.nuvem = self.base / "Nuvem-ficticia"
        self.destino = self.nuvem / "copias" / "semanal-ficticia"
        self.fora = self.base / "disco-local" / "copias" / "semanal-ficticia"

    def detectar(self, destino, ambiente=None, registro=lambda: [], ler=sem_arquivo, existe=lambda p: False,
                 windows=True):
        return destino_nuvem.detectar(destino, ambiente=ambiente or {}, registro=registro, ler=ler, existe=existe,
                                      windows=windows)

    def test_onedrive_pelas_variaveis(self):
        for var in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
            with self.subTest(var=var):
                res = self.detectar(self.destino, {var: str(self.nuvem)})
                self.assertEqual((res["nivel"], res["servico"]), ("confirmado", "OneDrive"))
                self.assertIn(var, res["fonte"])
                self.assertEqual(self.detectar(self.fora, {var: str(self.nuvem)})["nivel"], "nenhum_marcador")

    def test_onedrive_pelo_registro(self):
        res = self.detectar(self.destino, registro=lambda: [str(self.nuvem)])
        self.assertEqual((res["nivel"], res["servico"]), ("confirmado", "OneDrive"))

        def quebrado():
            raise PermissionError(5, "negado (fictício)")
        res = self.detectar(self.destino, registro=quebrado)
        self.assertEqual(res["nivel"], "nao_medido", "registro ilegível não vira 'não sincronizado'")

    def test_dropbox(self):
        local = self.base / "AppData-Local"
        info = local / "Dropbox" / "info.json"
        conta = json.dumps({"personal": {"path": str(self.nuvem), "host": 1}}).encode("utf-8")

        def ler(caminho):
            if Path(caminho) == info:
                return conta
            raise FileNotFoundError(2, "ausente")
        res = self.detectar(self.destino, {"LOCALAPPDATA": str(local)}, ler=ler)
        self.assertEqual((res["nivel"], res["servico"]), ("confirmado", "Dropbox"))
        self.assertEqual(self.detectar(self.fora, {"LOCALAPPDATA": str(local)}, ler=ler)["nivel"], "nenhum_marcador")
        for ruim in (b"{isto nao e json", b"[]", b'{"personal": {"host": 1}}', b"\xff\xfe"):
            with self.subTest(info=ruim):
                res = self.detectar(self.destino, {"APPDATA": str(local)}, ler=lambda c, r=ruim: r)
                self.assertEqual(res["nivel"], "nao_medido", "info.json malformado é não medido")

    def test_google_drive_possivel(self):
        local = self.base / "AppData-Local"
        drivefs = local / "Google" / "DriveFS"
        res = self.detectar(self.fora, {"LOCALAPPDATA": str(local)}, existe=lambda p: Path(p) == drivefs)
        self.assertEqual((res["nivel"], res["servico"]), ("possivel", "Google Drive para computador"))
        res = self.detectar(self.destino, {"LOCALAPPDATA": str(local), "OneDrive": str(self.nuvem)},
                            existe=lambda p: Path(p) == drivefs)
        self.assertEqual(res["nivel"], "confirmado", "o confirmado vence o possível")
        self.assertEqual(res["outros"], [{"nivel": "possivel", "servico": "Google Drive para computador"}])

    def test_erro_inesperado_nao_derruba_a_copia(self):
        def explode():
            raise RuntimeError("inesperado (fictício)")
        res = self.detectar(self.destino, registro=explode)
        self.assertEqual((res["nivel"], res["servico"]), ("nao_medido", None))
        self.assertIn("RuntimeError", res["fonte"])

    def test_sem_marcador_e_fora_do_windows(self):
        self.assertEqual(self.detectar(self.destino)["nivel"], "nenhum_marcador")
        res = self.detectar(self.destino, {"OneDrive": str(self.nuvem)}, windows=False)
        self.assertEqual(res["nivel"], "nao_medido")

    def test_textos(self):
        confirmado = {"nivel": "confirmado", "servico": "OneDrive", "fonte": "variável OneDrive"}
        possivel = {"nivel": "possivel", "servico": "Google Drive para computador", "fonte": "DriveFS existe"}
        texto = destino_nuvem.aviso_nuvem(confirmado, cifrada=False, chave_instalada=False)
        self.assertIn("sincronizada com OneDrive (confirmado", texto)
        self.assertIn("o antivírus agir", texto)
        self.assertIn("proposta: instale a chave da cópia", texto)
        self.assertIn("decisão sua", texto)
        self.assertIn("já saiu cifrada", destino_nuvem.aviso_nuvem(possivel, cifrada=True, chave_instalada=True))
        self.assertIn("pode ser sincronizada", destino_nuvem.aviso_nuvem(possivel, cifrada=True, chave_instalada=True))
        self.assertIn("--sem-cifra", destino_nuvem.aviso_nuvem(confirmado, cifrada=False, chave_instalada=True))
        for nivel in ("nao_medido", "nenhum_marcador"):
            self.assertIsNone(destino_nuvem.aviso_nuvem({"nivel": nivel}, cifrada=False, chave_instalada=False))

    def test_pasta_nova(self):
        destino = self.base / "copias" / "s2"
        self.assertIn("-Backups '" + str(self.base / "copias") + "' (fluxo C9)",
                      destino_nuvem.aviso_pasta_nova(None, destino, windows=True))
        self.assertIsNotNone(destino_nuvem.aviso_pasta_nova({"ilegivel": "formato"}, destino, windows=True))
        mesma = {"destino": str(self.base / "copias" / "s1")}
        self.assertIsNone(destino_nuvem.aviso_pasta_nova(mesma, destino, windows=True))
        outra = {"destino": str(self.base / "outras" / "s1")}
        self.assertIsNotNone(destino_nuvem.aviso_pasta_nova(outra, destino, windows=True))
        self.assertIsNone(destino_nuvem.aviso_pasta_nova(None, destino, windows=False), "o preparar-wsl.sh não tem")

    def test_pasta_nova_sem_injecao_no_powershell(self):
        """Revisão copia-kit r1-2, defeito 1: o titular cola o comando no PowerShell. Entre aspas duplas, `$(...)` e a
        crase seriam avaliados; entre aspas simples, não. A aspa simples (ASCII ou tipográfica) se dobra."""
        crase, tipografica = chr(0x60), chr(0x2019)
        nome = "copias$(Get-Date)" + crase + "x'y" + tipografica + "z"
        pasta = Path(os.path.abspath(str(self.base / nome)))
        texto = destino_nuvem.aviso_pasta_nova(None, pasta / "s1", windows=True)
        dobrado = str(pasta).replace("'", "''").replace(tipografica, tipografica * 2)
        self.assertIn("-Backups '" + dobrado + "' (fluxo C9)", texto)
        self.assertNotIn('"', texto, "nada entre aspas duplas")

    def test_pasta_nova_com_controle_sai_sem_comando(self):
        for codigo in (10, 13, 0, 0x1B, 0x85, 0x2028, 0x202E, 0x200B):
            with self.subTest(codigo=hex(codigo)):
                nome = "copias" + chr(codigo) + "x"
                texto = destino_nuvem.aviso_pasta_nova(None, self.base / nome / "s1", windows=True)
                self.assertIn("comando pronto não é mostrado", texto)
                self.assertNotIn(chr(codigo), texto)
                self.assertNotIn("copias", texto)


class TestCli(FoundationTestCase):
    def setUp(self):
        super().setUp()
        (self.root / "registry" / "ultima-copia.json").unlink(missing_ok=True)
        self.raiz = self.root.resolve()
        self.copias = self.root.parent / f"{self.root.name}-nuvem"
        self.addCleanup(shutil.rmtree, self.copias, True)
        self.copias.mkdir()
        dubles = mock.patch.multiple(destino_nuvem, _WINDOWS=True,
                                     _pastas_onedrive_do_registro=lambda: [str(self.copias)])
        dubles.start()
        self.addCleanup(dubles.stop)
        # As pastas de dados apontam para uma pasta temporária vazia (sem Google\DriveFS nem Dropbox\info.json): só o
        # registro dublado conta, e o `backup situacao` não lê o perfil real (revisão copia-kit r1-1, defeito 3).
        dados = Path(tempfile.mkdtemp(prefix="fundacao-nuvem-dados-"))
        self.addCleanup(shutil.rmtree, dados, True)
        ambiente = mock.patch.dict(os.environ, {ENV_PRINCIPAL: "operador-lab", "LOCALAPPDATA": str(dados),
                                                "APPDATA": str(dados), "XDG_DATA_HOME": str(dados)})
        ambiente.start()
        self.addCleanup(ambiente.stop)
        for var in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
            os.environ.pop(var, None)  # devolvidas pelo patch.dict

    def cli(self, *argv: str) -> tuple[dict, str]:
        p = argparse.ArgumentParser(prog="fundacao")
        p.add_argument("--raiz", type=Path, default=Path.cwd())
        cli_backup.registrar_parser(p.add_subparsers(dest="comando", required=True))
        args = p.parse_args(["--raiz", str(self.raiz), "backup", *argv])
        with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            return cli_backup.executar(args, _con), err.getvalue()

    def codigos(self, err: str) -> list[str]:
        return [json.loads(linha)["aviso"]["code"] for linha in err.splitlines() if linha.strip()]

    def test_criar_avisa_nuvem_e_pasta_nova(self):
        res, err = self.cli("criar", "--destino", str(self.copias / "s1"), "--rotulo", "s1")
        self.assertIn("W_DESTINO_NA_NUVEM", self.codigos(err))
        self.assertIn("W_PROTEGER_PASTA_DAS_COPIAS", self.codigos(err))
        self.assertEqual((res["destino_nuvem"]["nivel"], res["destino_nuvem"]["servico"]), ("confirmado", "OneDrive"))
        self.assertTrue(any("proposta: instale a chave da cópia" in a for a in res["avisos"]), res["avisos"])
        self.assertTrue(any(str(self.copias) in a and "-Backups" in a for a in res["avisos"]), res["avisos"])
        _, err = self.cli("criar", "--destino", str(self.copias / "s2"), "--rotulo", "s2")
        self.assertNotIn("W_PROTEGER_PASTA_DAS_COPIAS", self.codigos(err), "a segunda cópia na mesma pasta não avisa")
        outra = self.root.parent / f"{self.root.name}-outra"
        self.addCleanup(shutil.rmtree, outra, True)
        _, err = self.cli("criar", "--destino", str(outra / "s3"), "--rotulo", "s3")
        self.assertIn("W_PROTEGER_PASTA_DAS_COPIAS", self.codigos(err), "outra pasta das cópias avisa de novo")
        self.assertNotIn("W_DESTINO_NA_NUVEM", self.codigos(err), "fora da pasta sincronizada")

    def test_situacao_repete_o_aviso_da_nuvem(self):
        self.cli("criar", "--destino", str(self.copias / "s1"), "--rotulo", "s1")
        res, err = self.cli("situacao")
        self.assertIn("W_DESTINO_NA_NUVEM", self.codigos(err))
        self.assertIn("OneDrive", res["aviso_nuvem"])

    def test_nomes_fora_da_copia_no_stderr(self):
        res = {"nomes_fora_da_copia": ["projects/p/a.", "projects/p/b "]}
        with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            avisos = cli_backup._avisos_do_destino(self.root.parent / "fora-ficticio" / "s1", res,
                                                   {"destino": str(self.root.parent / "fora-ficticio" / "s0")})
        self.assertEqual(self.codigos(err.getvalue()), ["W_NOME_FORA_DA_COPIA"])
        self.assertIn("2 arquivo(s)", err.getvalue())
        self.assertEqual(avisos, [], "o aviso F09 já vem na lista de avisos da cópia")


if __name__ == "__main__":
    unittest.main()
