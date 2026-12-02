"""1.7.12 — a tentativa de cópia registrada e as sobras antigas (DESENHO-OPERACAO, O2 item 3 e O4, lado do kit).

- `registry/ultima-copia.json` ganha `ultima_tentativa` {iniciada_em, estado, terminada_em, codigo}: em_andamento
  durante a cópia, falhou com o código (lista fechada) na falha, também no Ctrl+C; o sucesso reescreve o registro e a
  chave some. Sem registro válido (primeira cópia da vida), nada é gravado.
- `registrar_verificacao` (cópia velha ou a mesma) não apaga a tentativa posterior.
- `backup situacao` mostra `ultima_tentativa` e `aviso_tentativa` (frase fixa por código); tentativa forjada, de código
  desconhecido ou mais velha que a cópia não aparece.
- Pastas de preparo antigas na pasta das cópias saem em W_SOBRA_DE_COPIA_ANTERIOR (só nome e data) e não são apagadas.
A cópia que falha é dublada; as que dão certo são de verdade. Datas, rótulos e caminhos fictícios.
"""

from __future__ import annotations

import argparse
import errno
import io
import json
import os
import shutil
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from helpers import FoundationTestCase

from fundacao import cli_backup
from fundacao.__main__ import _con
from fundacao.core import backup, manutencao
from fundacao.core.auth import ENV_PRINCIPAL
from fundacao.core.contracts import FundacaoError


def tentativa_copia():
    from fundacao.core import tentativa_copia as modulo  # tardio: antes da 1.7.12 o módulo não existia
    return modulo


def data_iso(dias_atras: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=dias_atras)).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def codigos(err: str) -> list[str]:
    return [json.loads(linha)["aviso"]["code"] for linha in err.splitlines() if linha.strip()]


class TestTentativa(FoundationTestCase):
    def setUp(self):
        super().setUp()
        (self.root / "registry" / "ultima-copia.json").unlink(missing_ok=True)
        self.raiz = self.root.resolve()
        self.copias = self.root.parent / f"{self.root.name}-copias"
        self.addCleanup(shutil.rmtree, self.copias, True)
        self.copias.mkdir()

    def cli(self, *argv: str, falha=None) -> tuple[dict, str]:
        p = argparse.ArgumentParser(prog="fundacao")
        p.add_argument("--raiz", type=Path, default=Path.cwd())
        cli_backup.registrar_parser(p.add_subparsers(dest="comando", required=True))
        args = p.parse_args(["--raiz", str(self.raiz), "backup", *argv])
        dubles = mock.patch.object(backup, "create_backup", side_effect=falha) if falha else mock.MagicMock()
        with mock.patch.dict(os.environ, {ENV_PRINCIPAL: "operador-lab"}), dubles, \
                mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            try:
                return cli_backup.executar(args, _con), err.getvalue()
            finally:
                self.err = err.getvalue()

    def anterior(self, dias: float = 10) -> str:
        criada = data_iso(dias)
        manutencao.registrar_copia(self.root, rotulo="anterior", criada_em=criada, destino=str(self.copias / "anterior"))
        return criada

    def registro(self) -> dict:
        return json.loads((self.root / "registry" / "ultima-copia.json").read_text(encoding="utf-8"))

    def test_falha_grava_a_tentativa_e_o_sucesso_a_tira(self):
        criada, vistas = self.anterior(), []

        def falhar(*args, **kwargs):
            vistas.append(self.registro().get("ultima_tentativa"))
            raise OSError(28, "disco cheio (simulado)")
        with self.assertRaises(OSError):
            self.cli("criar", "--destino", str(self.copias / "s1"), falha=falhar)
        self.assertEqual((vistas[0]["estado"], vistas[0]["codigo"], vistas[0]["terminada_em"]),
                         ("em_andamento", None, None), "durante a cópia: em andamento")
        registro = self.registro()
        tentativa = registro["ultima_tentativa"]
        self.assertEqual(set(tentativa), {"iniciada_em", "estado", "terminada_em", "codigo"})
        self.assertEqual((tentativa["estado"], tentativa["codigo"]), ("falhou", "E_ARQUIVO"))
        self.assertEqual(tentativa["iniciada_em"], vistas[0]["iniciada_em"])
        self.assertGreaterEqual(tentativa["terminada_em"], tentativa["iniciada_em"])
        self.assertEqual((registro["rotulo"], registro["criada_em"]), ("anterior", criada), "a cópia boa continua valendo")
        self.assertNotIn(b"\r", (self.root / "registry" / "ultima-copia.json").read_bytes())
        res, _ = self.cli("criar", "--destino", str(self.copias / "s2"), "--rotulo", "s2")
        self.assertEqual(set(self.registro()), {"schema_version", "rotulo", "criada_em", "verificada_em", "destino"},
                         "o sucesso reescreve o registro e a tentativa some")
        self.assertEqual(self.registro()["rotulo"], "s2")

    def test_ctrl_c_grava_interrompida_e_sobe_de_novo(self):
        self.anterior()
        with self.assertRaises(KeyboardInterrupt):
            self.cli("criar", "--destino", str(self.copias / "s1"), falha=KeyboardInterrupt)
        self.assertEqual(self.registro()["ultima_tentativa"]["codigo"], "E_INTERROMPIDA")
        self.assertIsNone(manutencao.ler(self.root), "a trava saiu")

    def test_sem_registro_valido_nao_grava(self):
        with self.assertRaises(OSError):
            self.cli("criar", "--destino", str(self.copias / "s1"), falha=OSError(errno.EINVAL, "Invalid argument"))
        self.assertFalse((self.root / "registry" / "ultima-copia.json").exists())

    def test_verificacao_nao_apaga_a_tentativa_posterior(self):
        criada = self.anterior()
        with self.assertRaises(OSError):
            self.cli("criar", "--destino", str(self.copias / "s1"), falha=OSError(28, "disco cheio (simulado)"))
        tentativa = self.registro()["ultima_tentativa"]
        texto = manutencao.registrar_verificacao(self.root, rotulo="mais-velha", criada_em=data_iso(20),
                                                 destino=str(self.copias / "mais-velha"))
        self.assertIn("mais antiga", texto)
        self.assertEqual(self.registro()["ultima_tentativa"], tentativa)
        manutencao.registrar_verificacao(self.root, rotulo="anterior", criada_em=criada,
                                         destino=str(self.copias / "anterior"))
        self.assertIsNotNone(self.registro()["verificada_em"])
        self.assertEqual(self.registro()["ultima_tentativa"], tentativa, "a verificação da mesma cópia preserva")
        manutencao.registrar_copia(self.root, rotulo="nova", criada_em=data_iso(0), destino=str(self.copias / "nova"))
        self.assertNotIn("ultima_tentativa", self.registro(), "cópia posterior à tentativa: a chave some")

    def test_situacao_mostra_a_tentativa_com_frase_fixa(self):
        self.anterior()
        sonda = lambda pasta: Path(pasta).resolve() != self.copias.resolve()  # noqa: E731
        with mock.patch.object(tentativa_copia(), "_responde", side_effect=sonda), self.assertRaises(Exception):
            self.cli("criar", "--destino", str(self.copias / "s1"), falha=OSError(errno.EIO, "I/O error"))
        res, _ = self.cli("situacao")
        self.assertEqual(res["ultima_tentativa"]["codigo"], "E_DISCO_SUMIU")
        self.assertIn("nunca no mesmo hub", res["aviso_tentativa"])
        base = self.registro()
        forjadas = [{**base["ultima_tentativa"], "texto": "FORJADO-1712"},
                    {**base["ultima_tentativa"], "codigo": "FORJADO-1712"},
                    {**base["ultima_tentativa"], "iniciada_em": data_iso(30), "terminada_em": data_iso(30)}]
        for forjada in forjadas:
            with self.subTest(tentativa=forjada):
                (self.root / "registry" / "ultima-copia.json").write_text(
                    json.dumps({**base, "ultima_tentativa": forjada}), encoding="utf-8")
                res, _ = self.cli("situacao")
                self.assertNotIn("ultima_tentativa", res)
                self.assertNotIn("aviso_tentativa", res)
                fora_do_eco = {k: v for k, v in res.items() if k != "registro"}  # `registro` é o eco cru (1.7.10)
                self.assertNotIn("FORJADO-1712", json.dumps(fora_do_eco, ensure_ascii=False, default=str))

    def test_sobras_antigas_listadas_e_nao_apagadas(self):
        velha = self.copias / ".semanal-ficticia.preparo-0123abcd"
        (velha / "files").mkdir(parents=True)
        (velha / "files" / "nota.md").write_text("conteúdo fictício", encoding="utf-8")
        (self.copias / ".outra-pasta-oculta").mkdir()
        res, err = self.cli("criar", "--destino", str(self.copias / "s1"), "--rotulo", "s1")
        self.assertIn("W_SOBRA_DE_COPIA_ANTERIOR", codigos(err))
        self.assertIn(velha.name, err)
        self.assertNotIn(".outra-pasta-oculta", err)
        self.assertTrue(any(velha.name in a for a in res["avisos"]))
        self.assertTrue((velha / "files" / "nota.md").exists(), "a sobra não é apagada")
        res, err = self.cli("situacao")
        self.assertEqual([s["nome"] for s in res["sobras_de_copia_anterior"]], [velha.name])
        self.assertIn("W_SOBRA_DE_COPIA_ANTERIOR", codigos(err))
        self.assertTrue(velha.exists())

    def test_sem_espaco_ainda_lista_as_sobras(self):
        """Revisão r1-2, D1: com E_SEM_ESPACO a sobra antiga (o que pode ocupar o disco) também sai no stderr."""
        self.anterior()
        (self.copias / "anterior").mkdir()
        (self.copias / "anterior" / "manifest.json").write_text(json.dumps({"files": [{"size": 5000}]}),
                                                                 encoding="utf-8")
        velha = self.copias / ".semanal-ficticia.preparo-0123abcd"
        velha.mkdir()
        with mock.patch("fundacao.core.destino_disco._uso_do_disco", return_value=SimpleNamespace(free=10)), \
                self.assertRaises(FundacaoError) as ctx:
            self.cli("criar", "--destino", str(self.copias / "s1"), "--rotulo", "s1")
        self.assertEqual(ctx.exception.code, "E_SEM_ESPACO")
        self.assertIn("W_SOBRA_DE_COPIA_ANTERIOR", codigos(self.err))
        self.assertIn(velha.name, self.err)
        self.assertTrue(velha.exists(), "a sobra não é apagada")


class TestFraseDoAntivirus(unittest.TestCase):
    """Lote s-pequenos, item 4 (COPIA-1, R2-HOOKS-1): a frase da tentativa E_ANTIVIRUS, que leva ao C9, traz o aviso de
    ameaça real do kit (`core/antivirus.AMEACA_REAL`, o texto canônico) e diz que o padrão é seguir sem o arquivo."""

    def test_a_frase_traz_o_texto_canonico_antes_do_c9(self):
        from fundacao.core import antivirus
        t = tentativa_copia()
        frase = t.FRASES["E_ANTIVIRUS"]
        self.assertIn(antivirus.AMEACA_REAL, frase)
        self.assertIn(t.SEM_O_ARQUIVO, frase)
        self.assertIn("seguir sem o arquivo", t.SEM_O_ARQUIVO)
        self.assertLess(frase.index(antivirus.AMEACA_REAL), frase.index("C9"))
        self.assertLess(frase.index(t.SEM_O_ARQUIVO), frase.index("C9"))
        aviso = t.aviso_da_tentativa({"iniciada_em": data_iso(1), "estado": "falhou", "terminada_em": data_iso(0.9),
                                      "codigo": "E_ANTIVIRUS"})
        self.assertIn(antivirus.AMEACA_REAL, aviso)


if __name__ == "__main__":
    unittest.main()
