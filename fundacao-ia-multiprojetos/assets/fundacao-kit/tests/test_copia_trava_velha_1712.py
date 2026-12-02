"""1.7.12, leva C, lote s-pequenos — a cópia e a trava de manutenção que já existe (R2-COPIA-1, itens 8d e 8e).

- R2-COPIA-1: com trava existente, o `backup criar` a avalia (`core/trava_velha.avaliar`). Trava velha: a cópia recusa
  antes de copiar, e a mensagem manda tirar a trava velha antes, com o comando; a trava fica como estava. Trava viva
  (o `aplicar` do atualizador que chama a cópia) ou indeterminada: a cópia segue como hoje, sem trocá-la.
- 8d: as mensagens do `backup criar` sobre a trava não mandam apagá-la à mão; apontam o `manutencao situacao`.
- 8e: o `desde` da trava que entra nos avisos é dado: só a forma de data e hora do kit ou do atualizador aparece; o
  resto vira "data ilegível".
Dublês do processo, da partida, do relógio, do host e do WSL (`trava_velha.Sondas`); a cópia que dá certo é de verdade.
Hosts, pids, motivos e datas fictícios.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import shutil
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from helpers import FoundationTestCase

from fundacao import cli_backup
from fundacao.__main__ import _con
from fundacao.core import backup, manutencao, trava_velha
from fundacao.core.auth import ENV_PRINCIPAL
from fundacao.core.contracts import ValidationError

AGORA = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)
HOST = "pc-ficticio"


def iso(data: datetime) -> str:
    return data.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def sondas(estado: str) -> trava_velha.Sondas:
    """Velha: o pid não existe e o Ubuntu está desligado. Viva: o processo existe e começou antes da trava.
    Indeterminada: o Ubuntu está ligado (no Windows, a trava pode ser de um processo de lá)."""
    processo = ((lambda pid: {"existe": True, "inicio": AGORA - timedelta(hours=2)}) if estado == "viva"
                else (lambda pid: {"existe": False}))
    em_execucao = ["Ubuntu"] if estado == "indeterminada" else []
    return trava_velha.Sondas(lado=lambda: "windows", host=lambda: HOST, agora=lambda: AGORA,
                              partida=lambda: AGORA - timedelta(days=1), processo=processo,
                              wsl=lambda: {"medido": True, "em_execucao": em_execucao, "registradas": ["Ubuntu"]})


def gravar_trava(raiz: Path, **trocas) -> dict:
    trava = {"motivo": "backup criar (fictício)", "pid": 4242, "host": HOST, "desde": iso(AGORA - timedelta(hours=1))}
    trava.update(trocas)
    (raiz / "state").mkdir(exist_ok=True)
    (raiz / "state" / "manutencao.json").write_text(json.dumps(trava, ensure_ascii=False) + "\n", encoding="utf-8")
    return trava


class TestTravadaComTravaQueJaExiste(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(tempfile.mkdtemp(prefix="fundacao-copia-trava-")).resolve()
        self.addCleanup(shutil.rmtree, self.raiz, True)
        self.trava = gravar_trava(self.raiz)

    def test_trava_velha_recusa_antes_do_bloco_e_fica(self):
        corpo = mock.Mock()
        with self.assertRaises(ValidationError) as ctx:
            with manutencao.travada(self.raiz, "backup criar (ensaio)", sondas=sondas("velha")):
                corpo()
        corpo.assert_not_called()
        texto = str(ctx.exception)
        self.assertIn("velha", texto)
        self.assertIn(f'python -m fundacao --raiz "{self.raiz}" manutencao destravar --confirmar', texto)
        self.assertIn("Nada foi copiado", texto)
        self.assertNotIn("apague", texto)
        self.assertEqual(manutencao.ler(self.raiz), self.trava, "a trava velha ficou como estava")

    def test_trava_velha_com_raiz_que_nao_se_cita_recusa_sem_comando_pronto(self):
        raiz = Path(tempfile.mkdtemp(prefix="fundacao-copia-trava-$x-")).resolve()
        self.addCleanup(shutil.rmtree, raiz, True)
        gravar_trava(raiz)
        with self.assertRaises(ValidationError) as ctx:
            with manutencao.travada(raiz, "backup criar (ensaio)", sondas=sondas("velha")):
                pass
        self.assertNotIn("python -m fundacao", str(ctx.exception))
        self.assertIn("manutencao destravar --confirmar", str(ctx.exception))

    def test_trava_viva_ou_indeterminada_segue_como_hoje(self):
        for estado in ("viva", "indeterminada"):
            with self.subTest(estado=estado):
                with manutencao.travada(self.raiz, "backup criar (ensaio)", sondas=sondas(estado)) as trava:
                    self.assertIsNone(trava)
                self.assertEqual(manutencao.ler(self.raiz), self.trava, "a trava alheia não foi trocada nem tirada")

    def test_sem_trava_nao_avalia(self):
        (self.raiz / "state" / "manutencao.json").unlink()
        with mock.patch.object(trava_velha, "avaliar", side_effect=AssertionError("não devia avaliar")):
            with manutencao.travada(self.raiz, "backup criar (ensaio)") as trava:
                self.assertEqual(manutencao.ler(self.raiz), trava)
        self.assertIsNone(manutencao.ler(self.raiz))


class TestDesdeComoDado(unittest.TestCase):
    """8e: o `desde` da trava é dado (quem tem o disco grava o arquivo)."""

    def setUp(self):
        self.raiz = Path(tempfile.mkdtemp(prefix="fundacao-copia-desde-")).resolve()
        self.addCleanup(shutil.rmtree, self.raiz, True)

    def aviso(self, desde) -> str:
        gravar_trava(self.raiz, desde=desde)
        return manutencao.situacao(self.raiz)["aviso_trava"]

    def test_forma_de_data_e_hora_aparece(self):
        for desde in ("2026-11-20T09:30:05.123456Z", "2026-11-20T09:30:05Z", "2026-11-20T09:30:05+00:00",
                      "20261120T093005Z"):
            with self.subTest(desde=desde):
                self.assertIn(f"desde {desde}:", self.aviso(desde))

    def test_o_resto_vira_data_ilegivel(self):
        for desde in ("2026-11-20T09:30:05Z" + chr(0x202E) + "x", "2026-11-20T09:30:05Z" + chr(10) + "rode isto",
                      "ontem", "", 20261120, None, ["2026-11-20T09:30:05Z"], "2026-11-20T09:30:05Z ",
                      "２０２６-11-20T09:30:05Z"):
            with self.subTest(desde=ascii(desde)):
                texto = self.aviso(desde)
                self.assertIn("desde data ilegível:", texto)
                self.assertNotIn(chr(0x202E), texto)
                self.assertNotIn("rode isto", texto)


class TestCopiaComTravaQueJaExiste(FoundationTestCase):
    def setUp(self):
        super().setUp()
        (self.root / "registry" / "ultima-copia.json").unlink(missing_ok=True)
        self.raiz = self.root.resolve()
        self.copias = self.root.parent / f"{self.root.name}-copias"
        self.addCleanup(shutil.rmtree, self.copias, True)
        self.copias.mkdir()

    def cli(self, estado: str, *argv: str) -> dict:
        p = argparse.ArgumentParser(prog="fundacao")
        p.add_argument("--raiz", type=Path, default=Path.cwd())
        cli_backup.registrar_parser(p.add_subparsers(dest="comando", required=True))
        args = p.parse_args(["--raiz", str(self.raiz), "backup", *argv])
        with mock.patch.dict(os.environ, {ENV_PRINCIPAL: "operador-lab"}), \
                mock.patch.object(trava_velha, "sondas_padrao", lambda: sondas(estado)), \
                mock.patch("sys.stderr", new_callable=io.StringIO):
            return cli_backup.executar(args, _con)

    def test_backup_criar_com_trava_velha_recusa_sem_copiar(self):
        trava = gravar_trava(self.raiz)
        destino = self.copias / "s1"
        with mock.patch.object(backup, "create_backup", side_effect=AssertionError("não devia copiar")):
            with self.assertRaises(ValidationError) as ctx:
                self.cli("velha", "criar", "--destino", str(destino))
        self.assertIn("manutencao destravar --confirmar", str(ctx.exception))
        self.assertFalse(destino.exists())
        self.assertEqual(manutencao.ler(self.raiz), trava, "a trava velha ficou como estava")

    def test_backup_criar_com_trava_viva_segue_e_o_aviso_aponta_o_situacao(self):
        trava = gravar_trava(self.raiz, motivo="atualizar_fundacao aplicar (fictício)")
        res = self.cli("viva", "criar", "--destino", str(self.copias / "s1"))
        aviso = [a for a in res["avisos"] if "já havia uma trava de manutenção" in a]
        self.assertEqual(len(aviso), 1, res["avisos"])
        self.assertIn(trava["desde"], aviso[0])
        self.assertNotIn("apague", aviso[0])
        self.assertIn(f'python -m fundacao --raiz "{self.raiz}" manutencao situacao', aviso[0])
        self.assertEqual(manutencao.ler(self.raiz), trava, "a trava alheia não foi trocada nem removida")

    def test_trava_alheia_com_texto_forjado_sai_como_dado(self):
        gravar_trava(self.raiz, motivo="x" + chr(0x202E) + "y", host=HOST, desde="ontem" + chr(0x1B) + "[2K")
        res = self.cli("indeterminada", "criar", "--destino", str(self.copias / "s1"))
        aviso = next(a for a in res["avisos"] if "já havia uma trava de manutenção" in a)
        self.assertNotIn(chr(0x202E), aviso)
        self.assertNotIn(chr(0x1B), aviso)
        self.assertIn("desde: data ilegível", aviso)

    def test_trava_que_nao_saiu_nao_manda_apagar(self):
        with mock.patch.object(manutencao, "destravar", side_effect=PermissionError(13, "negado (simulado)")):
            res = self.cli("viva", "criar", "--destino", str(self.copias / "s1"))
        aviso = next(a for a in res["avisos"] if "não saiu" in a)
        self.assertNotIn("apague", aviso)
        self.assertIn("manutencao situacao", aviso)
        self.assertIsNotNone(manutencao.ler(self.raiz), "a trava desta cópia ficou (o lado seguro)")


if __name__ == "__main__":
    unittest.main()
