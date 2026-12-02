"""1.7.12 — antes do `backup criar`: o disco do destino, o espaço e o mesmo volume (DESENHO-OPERACAO, O3).

- Unidade do destino fora: E_DESTINO_AUSENTE antes da trava (nada copiado, nenhuma trava criada); a tentativa fica
  registrada.
- Espaço livre menor que 1,1 vez a cópia anterior (pelo manifesto dela): E_SEM_ESPACO, também antes da trava.
- Sem o tamanho anterior: W_ESPACO_NAO_CONFERIDO e a cópia segue; destino no mesmo volume da raiz:
  W_COPIA_NO_MESMO_DISCO.
- O tamanho vem do manifesto da cópia anterior (cópia em claro: manifest.json; cifrada: as partes), com teto e
  conferindo a forma; o registro da última cópia NÃO ganha campo (test_backup_1710_manutencao fixa a forma dele).
Espaço e existência da unidade por dublê; a letra de unidade livre é real, só no Windows. Caminhos e datas fictícios.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import shutil
import string
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from helpers import FoundationTestCase

from fundacao import cli_backup
from fundacao.__main__ import _con
from fundacao.core import backup, manutencao
from fundacao.core.auth import ENV_PRINCIPAL
from fundacao.core.contracts import FundacaoError


def destino_disco():
    from fundacao.core import destino_disco as modulo  # tardio: antes da 1.7.12 o módulo não existia
    return modulo


def codigos(err: str) -> list[str]:
    return [json.loads(linha)["aviso"]["code"] for linha in err.splitlines() if linha.strip()]


def unidade_livre() -> str | None:
    for letra in reversed(string.ascii_uppercase[3:]):
        if not os.path.exists(f"{letra}:\\"):
            return letra
    return None


class TestTamanhoDaAnterior(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(tempfile.mkdtemp(prefix="fundacao-destino-"))
        self.addCleanup(shutil.rmtree, self.pasta, True)

    def gravar(self, nome: str, dados) -> dict:
        (self.pasta / nome).write_text(json.dumps(dados), encoding="utf-8")
        return {"destino": str(self.pasta), "criada_em": "2026-11-20T10:00:00.000000Z"}

    def test_copia_em_claro_e_cifrada(self):
        registro = self.gravar("manifest.json", {"files": [{"size": 10}, {"size": 32}]})
        self.assertEqual(destino_disco().tamanho_da_anterior(registro), 42)
        registro = self.gravar("manifesto-cifrado.json", {"partes": [{"tamanho": 7}, {"tamanho": 5}]})
        self.assertEqual(destino_disco().tamanho_da_anterior({**registro, "cifrada": True}), 12)

    def test_forma_ruim_ou_ausente_nao_da_tamanho(self):
        for ruim in ({"files": [{"size": -1}]}, {"files": [{"size": True}]}, {"files": [{"size": "9"}]},
                     {"files": [{}]}, {"files": "x"}, ["lista"]):
            with self.subTest(manifesto=ruim):
                self.assertIsNone(destino_disco().tamanho_da_anterior(self.gravar("manifest.json", ruim)))
        for registro in (None, {"ilegivel": "formato"}, {"destino": ""}, {"destino": str(self.pasta / "nao-existe")}):
            with self.subTest(registro=registro):
                self.assertIsNone(destino_disco().tamanho_da_anterior(registro))

    def test_manifesto_acima_do_teto_nao_e_lido(self):
        registro = self.gravar("manifest.json", {"files": [{"size": 10}]})
        with mock.patch.object(destino_disco(), "TETO_MANIFESTO", 4):
            self.assertIsNone(destino_disco().tamanho_da_anterior(registro))


class TestConferir(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="fundacao-conferir-"))
        self.addCleanup(shutil.rmtree, self.base, True)
        (self.base / "raiz").mkdir()
        (self.base / "anterior").mkdir()
        (self.base / "anterior" / "manifest.json").write_text(json.dumps({"files": [{"size": 1000}]}), encoding="utf-8")
        self.registro = {"destino": str(self.base / "anterior"), "criada_em": "2026-11-20T10:00:00.000000Z"}

    def test_unidade_fora_recusa(self):
        with mock.patch.object(destino_disco(), "_existe", return_value=False):
            with self.assertRaises(FundacaoError) as ctx:
                destino_disco().conferir(self.base / "raiz", self.base / "copias" / "s1", self.registro)
        self.assertEqual(ctx.exception.code, "E_DESTINO_AUSENTE")
        self.assertIn("a trava de manutenção não foi posta", str(ctx.exception))

    def test_pouco_espaco_recusa_e_espaco_bastante_segue(self):
        uso = lambda livre: mock.patch.object(destino_disco(), "_uso_do_disco",  # noqa: E731
                                              return_value=SimpleNamespace(total=10**6, used=0, free=livre))
        with uso(1099):
            with self.assertRaises(FundacaoError) as ctx:
                destino_disco().conferir(self.base / "raiz", self.base / "copias" / "s1", self.registro)
        self.assertEqual((ctx.exception.code, ctx.exception.details["necessario"]), ("E_SEM_ESPACO", 1100))
        with uso(1100):
            avisos = destino_disco().conferir(self.base / "raiz", self.base / "copias" / "s1", self.registro)
        self.assertNotIn("W_ESPACO_NAO_CONFERIDO", [c for c, _ in avisos])

    def test_sem_tamanho_avisa_e_mesmo_volume_avisa(self):
        avisos = dict(destino_disco().conferir(self.base / "raiz", self.base / "copias" / "s1", None))
        self.assertIn("W_ESPACO_NAO_CONFERIDO", avisos)
        self.assertIn("mesmo disco da fundação", avisos["W_COPIA_NO_MESMO_DISCO"])


class TestCriarConfereODestino(FoundationTestCase):
    def setUp(self):
        super().setUp()
        (self.root / "registry" / "ultima-copia.json").unlink(missing_ok=True)
        self.raiz = self.root.resolve()
        self.copias = self.root.parent / f"{self.root.name}-copias"
        self.addCleanup(shutil.rmtree, self.copias, True)

    def cli(self, *argv: str) -> tuple[dict, str]:
        p = argparse.ArgumentParser(prog="fundacao")
        p.add_argument("--raiz", type=Path, default=Path.cwd())
        cli_backup.registrar_parser(p.add_subparsers(dest="comando", required=True))
        args = p.parse_args(["--raiz", str(self.raiz), "backup", *argv])
        with mock.patch.dict(os.environ, {ENV_PRINCIPAL: "operador-lab"}), \
                mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            return cli_backup.executar(args, _con), err.getvalue()

    def recusa_antes_da_trava(self, destino: Path, codigo: str) -> None:
        manutencao.registrar_copia(self.root, rotulo="anterior", criada_em="2026-11-01T10:00:00.000000Z",
                                   destino=str(self.copias / "anterior"))
        with mock.patch.object(manutencao, "travar", wraps=manutencao.travar) as travar, \
                mock.patch.object(backup, "create_backup") as copiar:
            with self.assertRaises(FundacaoError) as ctx:
                self.cli("criar", "--destino", str(destino), "--rotulo", "recusada")
        self.assertEqual(ctx.exception.code, codigo)
        travar.assert_not_called()
        copiar.assert_not_called()
        self.assertIsNone(manutencao.ler(self.root), "nenhuma trava")
        tentativa = manutencao.ler_ultima_copia(self.root)["ultima_tentativa"]
        self.assertEqual((tentativa["estado"], tentativa["codigo"]), ("falhou", codigo))

    @unittest.skipUnless(os.name == "nt", "letra de unidade só no Windows")
    def test_unidade_inexistente_de_verdade(self):
        letra = unidade_livre()
        if letra is None:
            self.skipTest("nenhuma letra de unidade livre nesta máquina")
        self.recusa_antes_da_trava(Path(f"{letra}:/copias-ficticias/s1"), "E_DESTINO_AUSENTE")

    def test_unidade_fora_por_duble(self):
        ancora, real = (self.copias / "s1").anchor, os.path.exists
        with mock.patch.object(destino_disco(), "_existe", side_effect=lambda p: str(p) != ancora and real(p)):
            self.recusa_antes_da_trava(self.copias / "s1", "E_DESTINO_AUSENTE")

    def test_pouco_espaco_recusa_antes_da_trava(self):
        (self.copias / "anterior").mkdir(parents=True)
        (self.copias / "anterior" / "manifest.json").write_text(json.dumps({"files": [{"size": 5000}]}),
                                                                 encoding="utf-8")
        with mock.patch.object(destino_disco(), "_uso_do_disco", return_value=SimpleNamespace(free=10)):
            self.recusa_antes_da_trava(self.copias / "s1", "E_SEM_ESPACO")

    def test_copia_de_verdade_avisa_e_o_registro_nao_muda_de_forma(self):
        res, err = self.cli("criar", "--destino", str(self.copias / "s1"), "--rotulo", "s1")
        self.assertIn("W_ESPACO_NAO_CONFERIDO", codigos(err), "primeira cópia: sem tamanho anterior")
        self.assertIn("W_COPIA_NO_MESMO_DISCO", codigos(err), "a pasta temporária é o mesmo volume da raiz")
        self.assertTrue(any("mesmo disco da fundação" in a for a in res["avisos"]), res["avisos"])
        registro = manutencao.ler_ultima_copia(self.root)
        self.assertEqual(set(registro), {"schema_version", "rotulo", "criada_em", "verificada_em", "destino"})
        self.assertEqual(destino_disco().tamanho_da_anterior(registro), res["bytes"])
        res, err = self.cli("criar", "--destino", str(self.copias / "s2"), "--rotulo", "s2")
        self.assertNotIn("W_ESPACO_NAO_CONFERIDO", codigos(err), "segunda cópia: conferido pela anterior")
        self.assertTrue((self.copias / "s2" / "manifest.json").exists())


if __name__ == "__main__":
    unittest.main()
