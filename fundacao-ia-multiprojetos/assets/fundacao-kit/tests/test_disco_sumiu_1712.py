"""1.7.12 — o disco que some no meio do `backup criar` (DESENHO-OPERACAO, O2).

Em 20/11/2026 o HD USB caiu no meio da cópia e a saída foi "E_ARQUIVO, Errno 22". Agora a SONDA do disco decide: se a
raiz ou a pasta do destino que respondia no começo não respondem mais, o erro vira E_DISCO_SUMIU (FundacaoError, código
de saída 2), com `qual`, a unidade, a frase para leigo e a `sobra_do_preparo`; se os dois respondem, o erro segue como
antes (nenhum código existente muda). A trava deste processo que ficou gera W_TRAVA_DE_MANUTENCAO.
A cópia é dublada (`backup.create_backup` levanta o erro); a pasta do destino que some é real (o dublê a apaga); a raiz
que some é por dublê da sonda, porque o banco do teste fica aberto. Caminhos fictícios.
"""

from __future__ import annotations

import argparse
import errno
import io
import json
import os
import shutil
import unittest
from pathlib import Path
from unittest import mock

from helpers import FoundationTestCase

from fundacao import cli_backup
from fundacao.__main__ import _con
from fundacao.core import backup, manutencao, preparo
from fundacao.core.auth import ENV_PRINCIPAL
from fundacao.core.contracts import FundacaoError


def tentativa_copia():
    from fundacao.core import tentativa_copia as modulo  # tardio: antes da 1.7.12 o módulo não existia
    return modulo


def codigos(err: str) -> list[str]:
    return [json.loads(linha)["aviso"]["code"] for linha in err.splitlines() if linha.strip()]


class TestDiscoSumiu(FoundationTestCase):
    def setUp(self):
        super().setUp()
        self.raiz = self.root.resolve()
        self.copias = self.root.parent / f"{self.root.name}-copias"
        self.addCleanup(shutil.rmtree, self.copias, True)
        self.copias.mkdir()
        self.err = ""

    def criar(self, erro, *, antes=None):
        """`backup criar` com a cópia dublada: `antes()` roda no meio dela e depois `erro` sobe."""
        def copia(*args, **kwargs):
            if antes:
                antes()
            raise erro
        p = argparse.ArgumentParser(prog="fundacao")
        p.add_argument("--raiz", type=Path, default=Path.cwd())
        cli_backup.registrar_parser(p.add_subparsers(dest="comando", required=True))
        args = p.parse_args(["--raiz", str(self.raiz), "backup", "criar", "--destino", str(self.copias / "s1")])
        with mock.patch.dict(os.environ, {ENV_PRINCIPAL: "operador-lab"}), \
                mock.patch("sys.stderr", new_callable=io.StringIO) as err, \
                mock.patch.object(backup, "create_backup", side_effect=copia):
            try:
                return cli_backup.executar(args, _con)
            finally:
                self.err = err.getvalue()

    def sumir_destino(self):
        shutil.rmtree(self.copias)

    def test_destino_que_some_de_verdade_vira_disco_sumiu(self):
        with self.assertRaises(FundacaoError) as ctx:
            self.criar(OSError(errno.EINVAL, "Invalid argument"), antes=self.sumir_destino)
        erro = ctx.exception.as_dict()["error"]
        self.assertEqual((erro["code"], erro["qual"], erro["erro"]), ("E_DISCO_SUMIU", "destino", "OSError"))
        self.assertIn("disco das cópias", erro["message"])
        self.assertIn("Não tente de novo ainda", erro["message"])
        self.assertIn("pela Lixeira", erro["message"])
        self.assertIsInstance(ctx.exception.__cause__, OSError, "o erro original fica no from")
        json.dumps(ctx.exception.as_dict(), ensure_ascii=False)  # a entrada principal escreve isto no stderr
        self.assertIsNone(manutencao.ler(self.root), "a trava saiu (a raiz responde)")

    def test_raiz_que_nao_responde_vira_disco_sumiu_de_origem(self):
        modulo = tentativa_copia()
        sonda = lambda pasta: Path(pasta).resolve() != self.raiz  # noqa: E731
        with mock.patch.object(modulo, "_responde", side_effect=sonda), self.assertRaises(FundacaoError) as ctx:
            self.criar(OSError(errno.EIO, "I/O error"))
        erro = ctx.exception.as_dict()["error"]
        self.assertEqual((erro["code"], erro["qual"]), ("E_DISCO_SUMIU", "origem"))
        self.assertIn("disco da fundação", erro["message"])
        self.assertIn("manutencao situacao", erro["message"])
        self.assertIn("nunca no mesmo hub", erro["message"])

    def test_com_os_dois_discos_respondendo_o_erro_segue_como_antes(self):
        for erro in (OSError(errno.EINVAL, "Invalid argument"), FileExistsError(errno.EEXIST, "ocupado"),
                     OSError(28, "disco cheio (simulado)")):
            with self.subTest(erro=erro), self.assertRaises(OSError) as ctx:
                self.criar(erro)
            self.assertIs(ctx.exception, erro, "nenhum código existente muda")
            self.assertNotIsInstance(ctx.exception, FundacaoError)

    def test_promocao_recusada_com_o_destino_fora(self):
        with self.assertRaises(FundacaoError) as ctx:
            self.criar(preparo.PromocaoRecusada("recusada (simulado)"))
        self.assertEqual(ctx.exception.code, "E_PROMOCAO", "destino presente: segue como antes")
        with self.assertRaises(FundacaoError) as ctx:
            self.criar(preparo.PromocaoRecusada("recusada (simulado)"), antes=self.sumir_destino)
        self.assertEqual(ctx.exception.code, "E_DISCO_SUMIU")

    def test_destino_vazio_de_antes_apagado_pela_promocao_nao_e_disco_sumiu(self):
        """Revisão r1-1, defeito 1: o destino vazio criado antes (R177-KIT-05) some no `rmdir` da promoção; a sonda olha
        a pasta de cima, que responde, e o erro segue; com a pasta de cima apagada, vira E_DISCO_SUMIU."""
        destino = self.copias / "s1"
        for erro, tipo in ((preparo.PromocaoRecusada("recusada (simulado)"), FundacaoError),
                           (OSError(errno.EACCES, "negado (simulado)"), OSError)):
            with self.subTest(erro=type(erro).__name__):
                destino.mkdir()
                with self.assertRaises(tipo) as ctx:
                    self.criar(erro, antes=destino.rmdir)
                self.assertIs(ctx.exception, erro, "os dois discos respondem: o erro segue como antes")
                destino.mkdir()
                with self.assertRaises(FundacaoError) as ctx:
                    self.criar(erro, antes=self.sumir_destino)
                self.assertEqual((ctx.exception.code, ctx.exception.details["qual"]), ("E_DISCO_SUMIU", "destino"))
                self.copias.mkdir()

    def test_sobra_do_preparo_vai_junto(self):
        sobra = {"limpa": False, "pasta": str(self.copias / ".s1.preparo-0123abcd"), "arquivos": 3, "pastas": 1,
                 "ligacoes": 0, "bytes": 30, "erros": ["OSError"]}
        erro = OSError(errno.EIO, "I/O error")
        erro.sobra_do_preparo = sobra
        with self.assertRaises(FundacaoError) as ctx:
            self.criar(erro, antes=self.sumir_destino)
        self.assertEqual(ctx.exception.details["sobra_do_preparo"], sobra)
        self.assertIn("W_SOBRA_DO_PREPARO", codigos(self.err))

    def test_trava_que_ficou_avisa_com_o_comando(self):
        trava = self.root / "state" / "manutencao.json"
        self.addCleanup(trava.unlink, missing_ok=True)
        with mock.patch.object(manutencao, "destravar", side_effect=OSError(errno.EACCES, "negado (simulado)")), \
                self.assertRaises(OSError):
            self.criar(OSError(28, "disco cheio (simulado)"))
        self.assertEqual(manutencao.ler(self.root)["pid"], os.getpid())
        self.assertIn("W_TRAVA_DE_MANUTENCAO", codigos(self.err))
        self.assertIn("manutencao situacao", self.err)

    def test_trava_alheia_nao_gera_o_aviso(self):
        alheia = manutencao.travar(self.root, "atualizar_fundacao aplicar (fictício)")
        manutencao.destravar(self.root, alheia)
        alheia = {**alheia, "pid": -1}
        (self.root / "state" / "manutencao.json").write_text(json.dumps(alheia), encoding="utf-8")
        self.addCleanup((self.root / "state" / "manutencao.json").unlink, missing_ok=True)
        with self.assertRaises(OSError):
            self.criar(OSError(28, "disco cheio (simulado)"))
        self.assertNotIn("W_TRAVA_DE_MANUTENCAO", codigos(self.err))
        self.assertEqual(manutencao.ler(self.root), alheia)


if __name__ == "__main__":
    unittest.main()
