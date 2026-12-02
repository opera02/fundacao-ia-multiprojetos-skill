"""atualizar_fundacao.py na 1.7.12 (itens U1 a U7 do desenho DESENHO-COPIA-ATUALIZADOR-1.7.12).

- U1: só a falha de PROMOÇÃO da cópia ANTES tenta de novo (E_PROMOCAO ou WinError 5); o E_ARQUIVO de leitura, não.
- U2: a leitura bloqueada pelo antivírus para na primeira tentativa, com o caminho e "antivírus" no motivo, no formato
  novo do kit (E_ANTIVIRUS com a lista) e no antigo (E_ARQUIVO com Errno 22, o do kit 1.7.11 da raiz), pela sonda;
  também na conferência da cópia e na restauração do ensaio.
- U3: o `checar` traz a estimativa; `estimar` só conta (sem banco e sem identidade); o total pela medida de 10/11; o
  registro guarda os tempos de cada etapa, na ordem.
- U4: o prazo estourado encerra o processo e vira parada na etapa `prazo`, com registro, trava retirada e sobra contada.
- U5: o pedido de parada para antes da promoção e é ignorado (e anotado) depois dela.
- U6: a vigia do antivírus para no início e entre as etapas antes da promoção; depois dela, só avisa.
- U7: o marcador do banco do outro lado para o `checar` antes da cadeia de eventos, com o que fazer.
- Revisão, rodada 1: a contagem do `checar` tem prazo; a última fronteira vem antes da conferência dos GRAVADOS; o
  taskkill pelo caminho completo; a sonda não segue ligação; `--antivirus-desde` exige fuso; o teto de eventos é
  "medido em parte".
Fundações fictícias em pastas descartáveis, dublês no lugar das cópias, das suítes e do antivírus; nenhum dado real e
nenhum evento real do antivírus."""

from __future__ import annotations

import contextlib
import importlib
import importlib.util
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from apoio import KIT, SCRIPTS

IDENTIDADE = "FUNDACAO_" + "PRINCIPAL"
OUTRO = "ubuntu" if os.name == "nt" else "windows"


def carregar():
    spec = importlib.util.spec_from_file_location("_atualizar_1712", SCRIPTS / "atualizar_fundacao.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def erro_antigo(caminho: Path) -> str:
    """O erro do kit 1.7.11 (core/__main__.py) na leitura bloqueada: E_ARQUIVO com o OSError do CRT."""
    exc = OSError(22, "Invalid argument", str(caminho))
    return json.dumps({"error": {"code": "E_ARQUIVO", "message": str(exc), "tipo": "OSError"}}, ensure_ascii=False)


def achado_para(caminho: str) -> dict:
    """Detecção que tirou o arquivo (1117, quarentena). Rodada 3 (B4): sem a ação que tira o arquivo, a orientação é
    outra (o arquivo pode continuar na pasta), por isso o dado de ensaio diz a ação."""
    return {"id": 1117, "hora": "2026-11-10T10:00:00.000000Z", "regra": "deteccao_na_pasta_vigiada",
            "caminhos": [caminho], "ameaca": "HackTool:Ficticio", "processo": None, "acao": "Quarantine"}


def leitura(para=(), avisos=(), medido=True) -> dict:
    if not medido:
        return {"medido": False, "motivo": "fora do Windows: o Defender não é lido aqui (não medido)", "para": [],
                "avisos": [], "codigo": 3}
    return {"medido": True, "eventos": len(para) + len(avisos), "para": list(para), "avisos": list(avisos),
            "nuvem": [], "codigo": 1 if para else 0, "desde": "x", "lido_em": "2026-11-10T10:00:00.000000Z"}


class TestFalhaDePromocao(unittest.TestCase):
    def test_so_a_promocao_tenta_de_novo(self):
        f = carregar().falha_de_promocao
        self.assertFalse(f(2, json.dumps({"error": {"code": "E_ARQUIVO", "message": "[Errno 22] Invalid argument: 'x'"}})))
        self.assertFalse(f(2, json.dumps({"error": {"code": "E_ARQUIVO", "message": "[WinError 50] outra coisa"}})))
        self.assertTrue(f(2, json.dumps({"error": {"code": "E_ARQUIVO", "message": "[WinError 5] Acesso negado"}})))
        self.assertTrue(f(2, json.dumps({"error": {"code": "E_PROMOCAO", "message": "x"}})))


class TestBloqueioAntivirus(unittest.TestCase):
    """scripts/bloqueio_antivirus.py, usado pelo atualizador e pelo copia_segura.py (U2 e U8)."""

    def setUp(self):
        carregar()  # põe a pasta dos scripts no caminho de importação
        self.b = importlib.import_module("bloqueio_antivirus")

    def test_classificar(self):
        class Erro(OSError):
            pass

        def erro(errno_, winerror=None):
            e = Erro(errno_, "x")
            e.winerror = winerror
            return e

        nunca = mock.Mock(side_effect=AssertionError("a sonda não pode rodar"))
        self.assertEqual(self.b.classificar("a", erro(22, 225), nunca)["nivel"], "confirmado")  # o 225 direto
        self.assertEqual(self.b.classificar("a", erro(22, 226), nunca)["winerror"], 226)
        self.assertIsNone(self.b.classificar("a", erro(2), nunca))  # não é o Errno 22: nem sonda
        self.assertIsNone(self.b.classificar("a", erro(22, 87), nunca))  # Errno 22 com outro winerror real
        for codigo, nivel in ((225, "confirmado"), (226, "confirmado"), (2, "provavel"), (3, "provavel"),
                              (5, None), (0, None), (None, None)):
            with self.subTest(sonda=codigo):
                achado = self.b.classificar("a", erro(22), lambda _c, n=codigo: n)
                self.assertEqual(achado and achado["nivel"], nivel)
        self.assertIsNone(self.b.classificar("a", erro(22), mock.Mock(side_effect=OSError("falhou"))))
        if os.name != "nt":
            self.assertIsNone(self.b.classificar("a", erro(22)))  # fora do Windows, sem sonda: nada muda

    def test_formatos_do_erro_do_kit(self):
        base = Path(tempfile.gettempdir()) / "raiz-exemplo"
        alvo = base / "projects" / "p" / "a b's.md"  # com espaço e aspa: o repr do Python usa aspas duplas
        achado = self.b.do_erro_da_cli("aviso solto\n" + erro_antigo(alvo), (base,), lambda _c: 225)
        self.assertEqual((achado["formato"], achado["bloqueados"][0]["caminho"]), ("antigo", str(alvo)))
        self.assertIsNone(self.b.do_erro_da_cli(erro_antigo(alvo), (base / "outra",), lambda _c: 225))
        self.assertIsNone(self.b.do_erro_da_cli(json.dumps({"error": {"code": "E_VALIDATION", "message": "x"}})))
        self.assertIsNone(self.b.do_erro_da_cli("Traceback sem JSON"))
        cortado = '..."message": "o antivírus", "code": "E_ANTIVIRUS", "bloqueados": ["x"'
        self.assertEqual(self.b.do_erro_da_cli(cortado), {"formato": "novo", "bloqueados": [], "total": None,
                                                          "truncado": True})
        lista = [{"caminho": "a"}, {"path": "b", "winerror": 225}, "c", {"sem": "caminho"}]
        novo = self.b.do_erro_da_cli(json.dumps({"error": {"code": "E_ANTIVIRUS", "message": "m", "bloqueados": lista,
                                                           "total": 250}}))
        self.assertEqual(([i["caminho"] for i in novo["bloqueados"]], novo["total"]), (["a", "b", "c"], 250))
        # um arquivo só (fora da lista da cópia, por exemplo o manifesto na conferência): `caminho` e `certeza`
        um = self.b.do_erro_da_cli(json.dumps({"error": {"code": "E_ANTIVIRUS", "message": "m", "caminho": "m.json",
                                                         "winerror": 225, "certeza": "confirmado", "nome": "m.json"}}))
        self.assertEqual((um["bloqueados"], um["total"]),
                         ([{"caminho": "m.json", "winerror": 225, "nivel": "confirmado"}], 1))
        parada = carregar()._parada_do_bloqueio("backup", "a conferência da cópia ANTES", um)
        self.assertIn("parou ao ler m.json: o antivírus bloqueou a leitura (código 225)", parada.motivo)

    @unittest.skipUnless(os.name == "nt", "W: a sonda pela API do Windows (_winapi.CreateFile) é do Windows")
    def test_sonda_real_no_windows(self):
        with tempfile.TemporaryDirectory() as t:
            existe = Path(t) / "existe.txt"
            existe.write_text("x", encoding="utf-8")
            self.assertEqual(self.b.winerror_real(existe), 0)
            self.assertEqual(self.b.winerror_real(Path(t) / "nao-existe.txt"), 2)
            self.assertEqual(self.b.winerror_real(Path(t) / "nao" / "existe.txt"), 3)

    @unittest.skipUnless(os.name == "nt", "W: a sonda pela API do Windows (_winapi.CreateFile) é do Windows")
    def test_sonda_nao_segue_ligacao(self):
        """Revisão da 1.7.12, rodada 1: um arquivo da mensagem trocado por ligação simbólica não leva a sonda ao
        destino (que podia ser um caminho de rede): ela abre a própria ligação. Com o destino ausente, seguir daria 2
        (bloqueio "provável"); sem seguir, abre (0) e não é bloqueio."""
        vistos = []

        def criar(caminho, acesso, compartilhar, seguranca, disposicao, flags, modelo):
            vistos.append(flags)
            raise OSError(22, "x")

        with mock.patch("_winapi.CreateFile", criar):
            self.b.winerror_real("qualquer.md")
        self.assertTrue(vistos and vistos[0] & 0x00200000, vistos)  # FILE_FLAG_OPEN_REPARSE_POINT

    @unittest.skipUnless(os.name == "nt", "W: a sonda pela API do Windows (_winapi.CreateFile) é do Windows")
    def test_sonda_nao_segue_ligacao_simbolica_de_verdade(self):
        """O mesmo, com uma ligação simbólica real (pede o privilégio de ligação, por exemplo o modo de
        desenvolvedor; sem ele, pula)."""
        with tempfile.TemporaryDirectory() as t:
            ligacao = Path(t) / "trocado.md"
            try:
                os.symlink(Path(t) / "destino-ausente.md", ligacao)
            except OSError as exc:
                self.skipTest("sem privilégio para criar ligação simbólica neste Windows: " + type(exc).__name__)
            self.assertEqual(self.b.winerror_real(ligacao), 0)
            self.assertIsNone(self.b.classificar(ligacao, OSError(22, "Invalid argument")))


class _Copia(unittest.TestCase):
    def setUp(self):
        self.mod = carregar()
        self.base = Path(tempfile.mkdtemp(prefix="atualizar-1712-"))
        self.addCleanup(shutil.rmtree, self.base, ignore_errors=True)
        self.raiz = self.base / "raiz"
        (self.raiz / "projects" / "p" / "data").mkdir(parents=True)
        self.backups = self.base / "backups"
        self.backups.mkdir()
        self.destino = self.backups / "antes-kit-9.9.9-20261110T000000Z"
        self.bloqueado = self.raiz / "projects" / "p" / "data" / "xss-ficticio.md"

    def copia(self, respostas: list):
        chamadas = []

        def fundacao(codigo, raiz, *args, prazo=None):
            chamadas.append(args[1])
            return respostas.pop(0)

        return chamadas, mock.patch.object(self.mod, "fundacao", fundacao)

    def sonda(self, codigo: int):
        vistos = []

        def sondar(caminho):
            vistos.append(str(caminho))
            return codigo

        return vistos, mock.patch.object(self.mod, "sonda_antivirus", sondar)


class TestLeituraBloqueada(_Copia):
    def test_erro_antigo_confirmado_para_na_primeira_tentativa(self):
        chamadas, p = self.copia([(2, None, erro_antigo(self.bloqueado))])
        vistos, s = self.sonda(225)
        with p, s, self.assertRaises(self.mod.Parada) as ctx:
            self.mod._backup(Path("codigo"), self.raiz, self.destino, self.destino.name, tentar_de_novo=True)
        self.assertEqual(chamadas, ["criar"])
        self.assertEqual(vistos, [str(self.bloqueado)])
        motivo = ctx.exception.motivo
        for trecho in (str(self.bloqueado), "antivírus", "código 225", "a cópia ANTES", "nada mudou na raiz"):
            self.assertIn(trecho, motivo)
        self.assertNotIn("não repita", motivo.lower())  # rodada 3: a primeira opção é repetir com --antivirus-desde
        self.assertEqual(len(ctx.exception.detalhes["tentativas"]), 1)
        achado = ctx.exception.detalhes["leitura_bloqueada_pelo_antivirus"]
        self.assertEqual((achado["formato"], achado["bloqueados"][0]["nivel"]), ("antigo", "confirmado"))
        self.assertIn("sobra_do_preparo", ctx.exception.detalhes)

    def test_erro_antigo_com_o_arquivo_sumido_e_provavel(self):
        _chamadas, p = self.copia([(2, None, erro_antigo(self.bloqueado))])
        _vistos, s = self.sonda(2)
        with p, s, self.assertRaises(self.mod.Parada) as ctx:
            self.mod._backup(Path("codigo"), self.raiz, self.destino, self.destino.name, tentar_de_novo=True)
        self.assertIn("provavelmente o antivírus", ctx.exception.motivo)

    def test_erro_novo_lista_os_bloqueados(self):
        outro = self.raiz / "projects" / "p" / "data" / "waf-ficticio.md"
        erro = json.dumps({"error": {"code": "E_ANTIVIRUS", "message": "o antivírus do Windows bloqueou 2",
                                     "bloqueados": [str(self.bloqueado), {"caminho": str(outro), "winerror": 225}],
                                     "total": 2}})
        chamadas, p = self.copia([(2, None, erro)])
        _vistos, s = self.sonda(5)
        with p, s, self.assertRaises(self.mod.Parada) as ctx:
            self.mod._backup(Path("codigo"), self.raiz, self.destino, self.destino.name, tentar_de_novo=True)
        self.assertEqual(chamadas, ["criar"])
        for trecho in (str(self.bloqueado), str(outro), "bloqueou a leitura de 2 arquivo(s)"):
            self.assertIn(trecho, ctx.exception.motivo)

    def test_errno_22_que_nao_e_do_antivirus_nao_tenta_de_novo_nem_culpa_o_antivirus(self):
        chamadas, p = self.copia([(2, None, erro_antigo(self.bloqueado))])
        _vistos, s = self.sonda(5)
        with p, s, self.assertRaises(self.mod.Parada) as ctx:
            self.mod._backup(Path("codigo"), self.raiz, self.destino, self.destino.name, tentar_de_novo=True)
        self.assertEqual(chamadas, ["criar"])
        self.assertNotIn("antivírus", ctx.exception.motivo)
        self.assertIn("`backup criar` falhou", ctx.exception.motivo)

    def test_caminho_fora_das_pastas_nao_e_sondado(self):
        fora = self.base / "outro-lugar" / "x.md"
        _chamadas, p = self.copia([(2, None, erro_antigo(fora))])
        vistos, s = self.sonda(225)
        with p, s, self.assertRaises(self.mod.Parada) as ctx:
            self.mod._backup(Path("codigo"), self.raiz, self.destino, self.destino.name, tentar_de_novo=True)
        self.assertEqual(vistos, [])
        self.assertNotIn("antivírus", ctx.exception.motivo)

    def test_conferencia_da_copia_nos_dois_formatos(self):
        na_copia = self.destino / "files" / "projects" / "p" / "data" / "x.md"
        novo = {"ok": False, "bloqueados_pelo_antivirus": [str(na_copia)]}
        for nome, resposta in (("antigo", (2, None, erro_antigo(na_copia))), ("novo", (3, novo, ""))):
            with self.subTest(formato=nome):
                _chamadas, p = self.copia([(0, {"sha256_manifesto": "a" * 64, "arquivos": 3}, ""), resposta])
                _vistos, s = self.sonda(225)
                with p, s, self.assertRaises(self.mod.Parada) as ctx:
                    self.mod._backup(Path("codigo"), self.raiz, self.destino, self.destino.name)
                self.assertIn("a conferência da cópia ANTES", ctx.exception.motivo)
                self.assertIn(str(na_copia), ctx.exception.motivo)
                self.assertIn("antivírus", ctx.exception.motivo)
                # lote s-fecho (CONSOLIDADO-R2 §4, item 18): o bloqueado é o arquivo da cópia, não o do projeto
                self.assertIn("Aqui o arquivo bloqueado é o da cópia, na pasta das cópias, não o que está no projeto.", ctx.exception.motivo)

    def test_copia_depois_diz_que_a_raiz_ja_foi_promovida(self):
        _chamadas, p = self.copia([(2, None, erro_antigo(self.bloqueado))])
        _vistos, s = self.sonda(225)
        with p, s, self.assertRaises(self.mod.Parada) as ctx:
            self.mod._backup(Path("kit"), self.raiz, self.destino, self.destino.name, momento="DEPOIS")
        self.assertIn("a raiz já está no kit novo", ctx.exception.motivo)
        self.assertNotIn("nada mudou na raiz", ctx.exception.motivo)
        self.assertNotIn("o da cópia, na pasta das cópias", ctx.exception.motivo)  # lote s-fecho: aqui é o da raiz

    def test_restauracao_do_ensaio(self):
        tmp = self.base / "ensaio"
        tmp.mkdir()
        antes = {"pasta": str(self.destino), "sha256_manifesto": "a" * 64, "ancora_pelo_kit": True}
        na_copia = self.destino / "files" / "x.md"
        rest = {"released": False, "motivo": "arquivos da cópia bloqueados pelo antivírus", "bloqueados": [str(na_copia)]}
        with mock.patch.object(self.mod, "sem_wsl", lambda *a: {}), \
                mock.patch.object(self.mod, "fundacao", lambda *a, **k: (3, rest, "")), \
                mock.patch.object(self.mod, "_instalar_kit", side_effect=AssertionError("não pode seguir")):
            with self.assertRaises(self.mod.Parada) as ctx:
                self.mod._ensaio_na_copia(self.raiz, Path("codigo"), antes, "test_*.py", {}, tmp)
        self.assertEqual(ctx.exception.etapa, "ensaio")
        self.assertIn("a restauração do ensaio parou ao ler " + str(na_copia), ctx.exception.motivo)
        self.assertIn("Aqui o arquivo bloqueado é o da cópia, na pasta das cópias, não o que está no projeto.", ctx.exception.motivo)  # lote s-fecho, item 18


class _Aplicar(unittest.TestCase):
    """O `aplicar` inteiro com dublês nas cópias, nas suítes, na promoção e no registro: o que roda de verdade é a
    ordem das etapas, as fronteiras, os tempos, a trava e o tratamento das paradas."""

    def setUp(self):
        self.mod = carregar()
        self.base = Path(tempfile.mkdtemp(prefix="aplicar-1712-"))
        self.addCleanup(shutil.rmtree, self.base, ignore_errors=True)
        self.raiz, self.backups, self.ensaio = self.base / "raiz", self.base / "backups", self.base / "ensaio"
        for pasta in (self.raiz / "state", self.backups, self.ensaio):
            pasta.mkdir(parents=True)
        self.chamadas, self.gravados = [], {}
        self.pre = {"pode_aplicar": True, "nada_a_fazer": False, "kit_na_raiz": "1.0.0", "kit_da_skill": "9.9.9",
                    "identidade": "titular-ensaio", "mudancas": {}, "user_version": 1, "motivos": [],
                    "instrucoes_raiz": {}}

    @contextlib.contextmanager
    def dubles(self, ao_copiar=None, instrucoes=None, fundacao=None, copia_verdadeira=False):
        def backup(codigo, raiz, destino, rotulo, prazo=None, tentar_de_novo=False, sem_cifra=None, momento="ANTES"):
            self.chamadas.append("copia_" + momento.lower())
            if ao_copiar:
                ao_copiar(momento)
            return {"pasta": str(destino), "rotulo": rotulo, "sha256_manifesto": "a" * 64, "ancora_pelo_kit": True,
                    "arquivos": 3}

        def suite(origem, arquivos, padrao, copia, prazo=None):
            self.chamadas.append("suite")
            return {"total": 2, "falhas": [], "ids": ["t1", "t2"], "pulados": 0}

        def restaurar(codigo, raiz, *args, prazo=None):
            self.chamadas.append(" ".join(args[:2]))
            return 0, {"released": True}, ""

        def promover(raiz, registro):
            self.chamadas.append("promocao")
            registro["promocao"] = {"instalar_kit": {}, "bytecode_apagado": [], "bytecode_nao_apagado": []}
            return registro["promocao"]

        def gravar(raiz, nome, registro, ancorar=False):
            self.gravados[nome] = json.loads(json.dumps(registro, default=str))
            return self.base / nome

        trocas = {"_codigo_conferido": lambda raiz, conf, destino: destino, "_backup": backup, "suite": suite,
                  "fundacao": fundacao or restaurar, "sem_wsl": lambda *a: {}, "_instalar_kit": lambda d: {},
                  "_init_e_cadeia": lambda r, e: (self.chamadas.append("init:" + e) or
                                                  {"init": {"user_version": 1}, "cadeia_de_eventos": {}}),
                  "_promover": promover, "_conferir_antes_da_promocao": lambda r: None, "user_version": lambda r: 1,
                  "_instrucoes_raiz": instrucoes or (lambda r, c: {"gerado": False, "erro": "dublê"}),
                  "politica_de_backup": lambda r: {"mudou": False}, "gravar": gravar,
                  "_inventario_host": lambda r: None, "versao_do_kit": lambda b: "9.9.9",
                  "retiradas_declaradas": lambda: {}, "arquivos_do_kit": lambda kit=None: {}}
        if copia_verdadeira:  # a cópia ANTES do próprio atualizador (_backup), só com o kit (fundacao) trocado
            del trocas["_backup"]
        with contextlib.ExitStack() as pilha:
            for nome, valor in trocas.items():
                pilha.enter_context(mock.patch.object(self.mod, nome, valor))
            yield

    def rodar(self, fronteiras=None) -> dict:
        extras = {"wsl": {}, "trava": {}, "estimativa": {}, "prazo_por_etapa": 900, "cifra": {"modo": "claro"}}
        return self.mod._aplicar(self.raiz, self.backups, "test_*.py", False, self.ensaio, 900, self.pre, {},
                                 "20261110T000000Z", extras, fronteiras)

    def falha(self) -> dict:
        nomes = [n for n in self.gravados if n.startswith("falha-")]
        self.assertEqual(len(nomes), 1, list(self.gravados))
        return self.gravados[nomes[0]]

    def aplicar_inteiro(self, **kw):
        with mock.patch.dict(os.environ, {IDENTIDADE: "titular-ensaio"}), \
                mock.patch.object(self.mod, "_inspecionar", lambda r: (dict(self.pre), {})):
            return self.mod.aplicar(self.raiz, self.backups, "test_*.py", pasta_ensaio=self.ensaio, prazo=900, **kw)


class TestTempos(_Aplicar):
    def test_registro_guarda_cada_etapa_na_ordem(self):
        with self.dubles():
            res = self.rodar()
        self.assertTrue(res["ok"])
        reg = self.gravados["atualizacao-kit-9.9.9-20261110T000000Z.json"]
        self.assertEqual([t["etapa"] for t in reg["tempos"]],
                         ["copia_antes", "suite_antes", "restaurar_ensaio", "instalar_e_init_no_ensaio", "suite_depois",
                          "limpeza_do_ensaio", "promocao", "init", "copia_depois", "limpeza_do_codigo"])
        for t in reg["tempos"]:
            self.assertLessEqual({"inicio", "fim", "segundos"}, set(t))
            self.assertGreaterEqual(t["segundos"], 0)
        self.assertEqual(self.chamadas, ["copia_antes", "suite", "backup restaurar", "init:ensaio", "suite",
                                         "promocao", "init:promocao", "copia_depois"])


class TestPrazo(_Aplicar):
    def test_rodar_encerra_o_processo_e_para_na_etapa_prazo(self):
        comeco = time.monotonic()
        with self.assertRaises(self.mod.Parada) as ctx:
            self.mod.rodar([sys.executable, "-c", "import time; time.sleep(120)"], cwd=self.base, timeout=2)
        self.assertLess(time.monotonic() - comeco, 60)
        self.assertEqual((ctx.exception.etapa, ctx.exception.detalhes["prazo_s"]), ("prazo", 2))
        self.assertIn("passou do prazo de 2 s", ctx.exception.motivo)

    @unittest.skipUnless(os.name == "nt", "W: a árvore inteira encerrada pelo taskkill é do Windows")
    def test_no_windows_o_neto_que_segura_os_canos_tambem_sai(self):
        pid_do_neto = self.base / "neto.pid"
        programa = ("import subprocess, sys, time\n"
                    "neto = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\n"
                    "open(sys.argv[1], 'w').write(str(neto.pid))\n"
                    "time.sleep(120)\n")
        self.neto_talvez_vivo = True
        self.addCleanup(self.matar, pid_do_neto)
        comeco = time.monotonic()
        with self.assertRaises(self.mod.Parada):
            self.mod.rodar([sys.executable, "-c", programa, str(pid_do_neto)], cwd=self.base, timeout=5)
        self.assertLess(time.monotonic() - comeco, 50, "o neto segurou os canos: a árvore não foi encerrada")
        self.neto_talvez_vivo = False  # a árvore saiu: o PID não é mais dele e não se mata nada

    @unittest.skipUnless(os.name == "nt", "W: o taskkill é do Windows")
    def test_taskkill_pelo_caminho_completo_da_pasta_do_sistema(self):
        """Revisão da 1.7.12, rodada 1: o nome solto `taskkill` passaria pela pasta atual e pela do python.exe antes
        da System32; vai pelo caminho completo, e só com o PID aberto pelo próprio script."""
        vistos = []

        class Processo:
            pid = 4242

            def kill(self):
                vistos.append("kill")

        def run(cmd, **kw):
            vistos.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, b"", b"")

        with mock.patch.object(self.mod.subprocess, "run", run):
            self.mod._matar_arvore(Processo())
        cmd = vistos[0]
        self.assertTrue(os.path.isabs(cmd[0]), cmd[0])
        self.assertEqual(Path(cmd[0]).parts[-2:], ("System32", "taskkill.exe"))
        self.assertEqual(cmd[1:], ["/T", "/F", "/PID", "4242"])
        self.assertEqual(vistos[-1], "kill")

    def matar(self, arquivo: Path) -> None:
        if self.neto_talvez_vivo and arquivo.is_file():  # só o PID que o próprio teste abriu, e só se falhou
            subprocess.run(["taskkill", "/F", "/PID", arquivo.read_text().strip()], capture_output=True,
                           stdin=subprocess.DEVNULL, timeout=60)

    def test_prazo_antes_da_promocao_registra_conta_a_sobra_e_tira_a_trava(self):
        def fundacao(codigo, raiz, *args, prazo=None):
            raise self.mod.Parada("prazo", "python backup criar passou do prazo de 900 s, e o processo foi encerrado",
                                  comando="python backup criar", prazo_s=900)

        # a cópia ANTES do próprio atualizador (_backup), com o kit trocado por um que estoura o prazo
        with self.dubles(fundacao=fundacao, copia_verdadeira=True), \
                mock.patch.object(self.mod, "sobra_do_preparo", lambda d: {"arquivos": 1, "pastas": 1}):
            with self.assertRaises(self.mod.Parada) as ctx:
                self.aplicar_inteiro()
        p = ctx.exception
        self.assertEqual(p.etapa, "prazo")
        self.assertIn("a raiz NÃO foi alterada", p.motivo)
        self.assertEqual(p.detalhes["sobra_do_preparo"], {"arquivos": 1, "pastas": 1})
        self.assertEqual(p.detalhes["trava"], {"removida": True})
        self.assertFalse((self.raiz / "state" / "manutencao.json").exists())
        self.assertEqual(self.falha()["falha"]["etapa"], "prazo")
        self.assertNotIn("promocao", self.chamadas)

    def test_prazo_depois_da_promocao_manda_ao_desfazer(self):
        def instrucoes(raiz, carimbo):
            raise self.mod.Parada("prazo", "instrucoes_raiz.py passou do prazo de 900 s, e o processo foi encerrado")

        with self.dubles(instrucoes=instrucoes), self.assertRaises(self.mod.Parada) as ctx:
            self.rodar()
        self.assertIn("a raiz pode estar no kit novo", ctx.exception.motivo)
        self.assertIn("para_voltar", ctx.exception.detalhes)


class TestOrdemAntesDaPromocao(_Aplicar):
    def test_fronteira_antes_da_conferencia_e_a_conferencia_logo_antes_da_promocao(self):
        """Revisão da 1.7.12, rodada 1: a leitura do antivírus (até 60 s) da última fronteira vem ANTES da conferência
        R177B-B-05 (ligação ou vínculo físico nos GRAVADOS), que fica imediatamente antes da promoção."""
        fronteiras = self.mod.Fronteiras([self.raiz, self.backups], ativa=True)
        real = fronteiras.passar

        def passar(momento, promovida=False):
            self.chamadas.append("fronteira:" + momento)
            return real(momento, promovida)

        with self.dubles(), mock.patch.object(self.mod, "antivirus", lambda d, v: leitura()), \
                mock.patch.object(fronteiras, "passar", passar), \
                mock.patch.object(self.mod, "_conferir_antes_da_promocao",
                                  lambda r: self.chamadas.append("conferir")):
            res = self.rodar(fronteiras)
        self.assertTrue(res["ok"])
        i = self.chamadas.index("promocao")
        self.assertEqual(self.chamadas[i - 2:i + 1], ["fronteira:antes da promoção", "conferir", "promocao"])


class TestPedidoDeParada(_Aplicar):
    def test_antes_da_promocao_para_com_a_raiz_intacta(self):
        pedido = self.base / "parar.txt"

        def criar_pedido(momento):
            if momento == "ANTES":
                pedido.write_text("parar", encoding="utf-8")

        with self.dubles(ao_copiar=criar_pedido), self.assertRaises(self.mod.Parada) as ctx:
            self.aplicar_inteiro(pedido_de_parada=pedido)
        self.assertEqual(ctx.exception.etapa, "pedido de parada")
        self.assertIn("NÃO foi alterada", ctx.exception.motivo)
        self.assertEqual(self.chamadas, ["copia_antes"])  # nem o ensaio nem a promoção
        self.assertEqual(self.falha()["pedido_de_parada"]["visto"], "antes do ensaio")
        self.assertFalse((self.raiz / "state" / "manutencao.json").exists())

    def test_depois_da_promocao_e_anotado_e_ignorado(self):
        pedido = self.base / "parar.txt"

        def instrucoes(raiz, carimbo):
            pedido.write_text("parar", encoding="utf-8")
            return {"gerado": False, "erro": "dublê"}

        with self.dubles(instrucoes=instrucoes):
            res = self.aplicar_inteiro(pedido_de_parada=pedido)
        self.assertTrue(res["ok"])
        self.assertIn("copia_depois", self.chamadas)
        reg = next(v for n, v in self.gravados.items() if n.startswith("atualizacao-kit-"))
        self.assertIn("ignorado", reg["pedido_de_parada"])
        self.assertTrue(any("pedido de parada chegou depois da promoção" in linha for linha in res["resumo"]))

    def test_pedido_dentro_da_raiz_ou_que_ja_existe_recusa_antes_de_tudo(self):
        existente = self.base / "ja-existe.txt"
        existente.write_text("x", encoding="utf-8")
        for pedido, etapa in ((self.raiz / "parar.txt", "checar"), (existente, "pedido de parada")):
            with self.subTest(etapa=etapa), self.dubles(), self.assertRaises(self.mod.Parada) as ctx:
                self.aplicar_inteiro(pedido_de_parada=pedido)
            self.assertEqual(ctx.exception.etapa, etapa)
            self.assertEqual(self.chamadas, [])
            self.assertFalse((self.raiz / "state" / "manutencao.json").exists())

    def test_linha_de_comando_passa_as_opcoes_novas(self):
        with mock.patch.object(self.mod, "aplicar", return_value={"ok": True}) as ap, \
                contextlib.redirect_stdout(io.StringIO()):
            self.mod.main(["aplicar", "--raiz", str(self.raiz), "--backups", str(self.backups), "--pedido-de-parada",
                           str(self.base / "p.txt"), "--antivirus-desde", "2026-11-10T09:00:00Z",
                           "--aceitar-antivirus", "conferido pelo titular"])
        kw = ap.call_args.kwargs
        self.assertEqual(kw["pedido_de_parada"], self.base / "p.txt")
        self.assertEqual(kw["antivirus_desde"], datetime(2026, 11, 10, 9, tzinfo=timezone.utc))
        self.assertEqual(kw["aceitar_antivirus"], "conferido pelo titular")

    def test_antivirus_desde_sem_fuso_e_recusado(self):
        """Revisão da 1.7.12, rodada 1: a hora local sem fuso, lida como UTC, perderia 3 h de eventos em Brasília."""
        erro = io.StringIO()
        with mock.patch.object(self.mod, "aplicar", side_effect=AssertionError("não pode começar")), \
                contextlib.redirect_stderr(erro), self.assertRaises(SystemExit) as ctx:
            self.mod.main(["aplicar", "--raiz", str(self.raiz), "--backups", str(self.backups), "--antivirus-desde",
                           "2026-11-10T06:00:00"])
        self.assertEqual(ctx.exception.code, 2)
        self.assertIn("com fuso", erro.getvalue())
        with mock.patch.object(self.mod, "aplicar", return_value={"ok": True}) as ap, \
                contextlib.redirect_stdout(io.StringIO()):
            self.mod.main(["aplicar", "--raiz", str(self.raiz), "--backups", str(self.backups), "--antivirus-desde",
                           "2026-11-10T06:00:00-03:00"])
        self.assertEqual(ap.call_args.kwargs["antivirus_desde"], datetime(2026, 11, 10, 9, tzinfo=timezone.utc))


class TestVigiaNoAtualizador(_Aplicar):
    def fronteiras(self):
        return self.mod.Fronteiras([self.raiz, self.backups], ativa=True)

    def test_deteccao_entre_a_copia_antes_e_o_ensaio_para_antes_da_promocao(self):
        alvo = str(self.raiz / "projects" / "p" / "data" / "a.md")
        with self.dubles(), mock.patch.object(self.mod, "antivirus", lambda d, v: leitura([achado_para(alvo)])):
            with self.assertRaises(self.mod.Parada) as ctx:
                self.rodar(self.fronteiras())
        self.assertEqual(ctx.exception.etapa, "antivirus")
        self.assertIn("antes do ensaio", ctx.exception.motivo)
        self.assertIn("A raiz NÃO foi alterada", ctx.exception.motivo)
        self.assertEqual(self.chamadas, ["copia_antes"])
        av = self.falha()["antivirus"]
        self.assertEqual((av["leituras"][0]["momento"], av["achados"][0]["nivel"]), ("antes do ensaio", "para"))

    def test_achado_depois_da_promocao_so_avisa(self):
        exclusao = {"id": 5007, "hora": "2026-11-10T10:00:00.000000Z", "regra": "exclusao_retirada", "tipo": "Paths",
                    "exclusao": str(self.backups)}

        def ler(desde, vigiadas):
            return leitura([exclusao]) if "promocao" in self.chamadas else leitura()

        with self.dubles(), mock.patch.object(self.mod, "antivirus", ler):
            res = self.rodar(self.fronteiras())
        self.assertTrue(res["ok"])
        self.assertIn("copia_depois", self.chamadas)
        av = self.gravados["atualizacao-kit-9.9.9-20261110T000000Z.json"]["antivirus"]
        self.assertEqual([x["momento"] for x in av["leituras"]],
                         ["antes do ensaio", "antes da promoção", "antes da cópia DEPOIS", "no fim"])
        self.assertEqual([(a["regra"], a["nivel"]) for a in av["achados"]],
                         [("exclusao_retirada", "aviso_depois_da_promocao")])
        self.assertTrue(any(linha.startswith("Antivírus: 1 aviso") for linha in res["resumo"]), res["resumo"])

    def test_nao_medido_nao_para_e_aparece_no_resumo(self):
        with self.dubles(), mock.patch.object(self.mod, "antivirus", lambda d, v: leitura(medido=False)):
            res = self.rodar(self.fronteiras())
        self.assertTrue(res["ok"])
        self.assertTrue(any("não medido" in linha for linha in res["resumo"]), res["resumo"])

    def test_medido_em_parte_vai_ao_registro_e_ao_resumo(self):
        """Revisão da 1.7.12, rodada 1: a leitura no teto de eventos não passa por medida inteira."""
        parcial = {**leitura(), "parcial": True, "motivo": "medido em parte: a leitura chegou ao teto de 2000 eventos"}
        with self.dubles(), mock.patch.object(self.mod, "antivirus", lambda d, v: parcial):
            res = self.rodar(self.fronteiras())
        self.assertTrue(res["ok"])
        av = self.gravados["atualizacao-kit-9.9.9-20261110T000000Z.json"]["antivirus"]
        self.assertTrue(all(x.get("parcial") for x in av["leituras"]), av["leituras"])
        self.assertTrue(any("medido em parte" in linha for linha in res["resumo"]), res["resumo"])

    def test_no_inicio_recusa_sem_o_aceite_e_registra_o_aceite(self):
        alvo = str(self.raiz / "x.md")
        desdes = []

        def ler(desde, vigiadas):
            desdes.append(desde)
            return leitura([achado_para(alvo)])

        with mock.patch.object(self.mod, "em_pasta_temporaria", lambda r: False), \
                mock.patch.object(self.mod, "antivirus", ler):
            with self.assertRaises(self.mod.Parada) as ctx:
                self.mod._fronteiras(self.raiz, [self.raiz, self.backups], None, None, None)
            self.assertEqual(ctx.exception.etapa, "antivirus")
            self.assertIn("--aceitar-antivirus", ctx.exception.motivo)
            self.assertIn("Nada foi alterado", ctx.exception.motivo)
            atras = datetime.now(timezone.utc) - desdes[0]
            self.assertTrue(timedelta(hours=23) < atras < timedelta(hours=25), atras)  # as últimas 24 h
            dada = datetime(2026, 11, 10, 9, tzinfo=timezone.utc)
            f = self.mod._fronteiras(self.raiz, [self.raiz], None, dada, "conferido pelo titular às 9h")
        self.assertEqual(desdes[-1], dada)
        self.assertEqual(f.registro["aceito"], {"motivo": "conferido pelo titular às 9h", "achados": 1})

    def test_raiz_na_pasta_temporaria_nao_le_o_antivirus(self):
        with mock.patch.object(self.mod, "antivirus", side_effect=AssertionError("não pode ler")):
            f = self.mod._fronteiras(self.raiz, [self.raiz], None, None, None)
            f.passar("antes do ensaio")
        self.assertIn("nao_lido", f.registro)


AMEACA_REAL = ("A detecção pode ser ameaça real. Só restaure da quarentena um arquivo que você conhece e sabe de onde "
               "veio. Arquivo que veio de fora (anexo, download, repositório importado, pasta data/) fica na "
               "quarentena e sai do projeto.")
AVISO_NUVEM = ("a pasta das cópias pode ser sincronizada com Google Drive para computador (possível: x); as cópias em "
               "claro de todos os projetos sobem para a nuvem")


class TestOrientacaoDoAntivirus(_Aplicar):
    """COPIA-1 (lote c-atualizador): toda mensagem que fala de restaurar ou de excluir traz o texto canônico (a detecção
    pode ser ameaça real), a primeira opção é seguir sem o arquivo e nenhuma manda excluir pasta da verificação."""

    def confere(self, motivo: str) -> None:
        self.assertIn(AMEACA_REAL, motivo)
        self.assertIn("seguir sem o arquivo", motivo)
        self.assertLess(motivo.index("seguir sem o arquivo"), motivo.index(AMEACA_REAL))  # a primeira opção
        resto = motivo.replace(AMEACA_REAL, "").lower()
        for proibido in ("restaure", "exclusão", "excluir", "exclua"):
            self.assertNotIn(proibido, resto)

    def test_o_texto_canonico_e_o_do_lote_da_copia(self):
        self.assertEqual(self.mod.AVISO_AMEACA_REAL, AMEACA_REAL)

    def test_o_codigo_nao_guarda_a_orientacao_antiga(self):
        fonte = (SCRIPTS / "atualizar_fundacao.py").read_text(encoding="utf-8")
        for antigo in ("restaure da quarentena e confira", "ou refaça a exclusão"):
            self.assertNotIn(antigo, fonte)

    def test_parada_entre_etapas(self):
        alvo = str(self.raiz / "projects" / "p" / "data" / "a.md")
        fronteiras = self.mod.Fronteiras([self.raiz, self.backups], ativa=True)
        with self.dubles(), mock.patch.object(self.mod, "antivirus", lambda d, v: leitura([achado_para(alvo)])):
            with self.assertRaises(self.mod.Parada) as ctx:
                self.rodar(fronteiras)
        self.confere(ctx.exception.motivo)
        self.assertIn("A raiz NÃO foi alterada", ctx.exception.motivo)

    def test_parada_no_inicio(self):
        alvo = str(self.raiz / "x.md")
        with mock.patch.object(self.mod, "em_pasta_temporaria", lambda r: False), \
                mock.patch.object(self.mod, "antivirus", lambda d, v: leitura([achado_para(alvo)])):
            with self.assertRaises(self.mod.Parada) as ctx:
                self.mod._fronteiras(self.raiz, [self.raiz, self.backups], None, None, None)
        self.confere(ctx.exception.motivo)
        self.assertIn("--aceitar-antivirus", ctx.exception.motivo)  # a decisão do titular segue sendo dele
        self.assertIn("Nada foi alterado", ctx.exception.motivo)

    def test_parada_da_leitura_bloqueada_antes_e_depois_da_promocao(self):
        achado = {"formato": "novo", "bloqueados": [{"caminho": str(self.raiz / "a.md"), "nivel": "confirmado",
                                                     "winerror": 225}], "total": 1}
        for promovida in (False, True):
            with self.subTest(promovida=promovida):
                parada = self.mod._parada_do_bloqueio("backup", "a cópia ANTES (x)", achado, promovida)
                self.confere(parada.motivo)
                self.assertIn("fluxo C9", parada.motivo)


class _VigiaDeVerdade(_Aplicar):
    """A vigia real (`vigia.avaliar`) sobre eventos de ensaio, com `vigia.ler` trocado por um filtro de hora igual ao
    de verdade: o que se testa é se o passo que a mensagem dá deixa seguir."""

    def setUp(self):
        super().setUp()
        base = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(hours=3)  # dentro da janela das 24 h
        self.hora = lambda horas=0: self.mod.vigia.iso(base + timedelta(hours=horas))
        self.depois = lambda horas=0: (base + timedelta(hours=horas, seconds=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.HORA, self.inicio = self.hora(), base - timedelta(hours=1)  # a atualização começou antes da detecção

    def eventos(self):
        alvo = str(self.raiz / "x.md")
        return [{"id": 1116, "hora": self.HORA, "dados": {"Path": "file:_" + alvo, "Threat Name": "HackTool:Ficticio",
                                                          "Action Name": "Quarantine"}}]

    def ler_de_verdade(self, eventos):
        """`vigia.ler` sem o wevtutil: só os eventos da hora pedida em diante, como o filtro de verdade."""
        def ler(desde, executar=None, sistema=None):
            return {"medido": True, "truncado": False,
                    "eventos": [e for e in eventos if e["hora"] >= self.mod.vigia.iso(desde)]}
        return mock.patch.object(self.mod.vigia, "ler", ler)

    def iniciar(self, desde=None):
        with mock.patch.object(self.mod, "em_pasta_temporaria", lambda r: False):
            return self.mod._fronteiras(self.raiz, [self.raiz, self.backups], None, desde, None)


class TestSeguirSemOArquivoDeVerdade(_VigiaDeVerdade):
    """Revisão c-atualizador, rodada 1 (r1-1 defeito 1; r1-2 M1): a primeira opção tem de funcionar. A vigia continua
    parando enquanto a detecção estiver na janela lida e sem restauração (1009) depois dela; "seguir sem o arquivo e
    repetir" parava de novo. O passo que funciona é repetir com `--antivirus-desde` depois da detecção, sem restaurar e
    sem o aceite de tudo. Exclusão ou permissão retirada não têm arquivo: a orientação é outra."""

    def test_a_primeira_opcao_cita_o_parametro_e_repetir_com_ele_segue(self):
        with self.ler_de_verdade(self.eventos()):
            with self.assertRaises(self.mod.Parada) as ctx:
                self.iniciar()
            motivo = ctx.exception.motivo
            self.assertIn("seguir sem o arquivo", motivo)
            achou = re.search(r"--antivirus-desde (\S+):", motivo)
            self.assertIsNotNone(achou, motivo)
            self.assertEqual(achou.group(1), self.depois())  # um segundo depois da detecção
            self.assertLess(motivo.index("--antivirus-desde"), motivo.index("--aceitar-antivirus"))  # antes do aceite
            self.assertNotIn("<hora", motivo)  # a hora vem pronta
            repetido = self.iniciar(self.mod.vigia.utc_com_fuso(achou.group(1)))  # a cena: seguiu sem o arquivo e repetiu
        self.assertNotIn("aceito", repetido.registro)  # nada foi aceito em bloco

    def test_uma_nova_deteccao_depois_da_hora_para_de_novo(self):
        nova = {**self.eventos()[0], "hora": self.hora(0.5)}
        with self.ler_de_verdade(self.eventos() + [nova]):
            with self.assertRaises(self.mod.Parada):
                self.iniciar(self.mod.vigia.utc_com_fuso(self.depois()))

    def test_parada_entre_etapas_traz_a_mesma_hora(self):
        fronteiras = self.mod.Fronteiras([self.raiz, self.backups], inicio=self.inicio, ativa=True)
        with self.dubles(), self.ler_de_verdade(self.eventos()):
            with self.assertRaises(self.mod.Parada) as ctx:
                self.rodar(fronteiras)
        self.assertIn("--antivirus-desde " + self.depois(), ctx.exception.motivo)

    def test_varios_achados_pedem_conferir_cada_um(self):
        outra = {**self.eventos()[0], "hora": self.hora(1)}
        with self.ler_de_verdade(self.eventos() + [outra]):
            with self.assertRaises(self.mod.Parada) as ctx:
                self.iniciar()
        self.assertIn("--antivirus-desde " + self.depois(1), ctx.exception.motivo)  # depois da última
        self.assertIn("Vale para os 2 achados", ctx.exception.motivo)

    def test_exclusao_ou_permissao_retirada_nao_manda_deixar_arquivo_de_lado(self):
        achado = {"id": 5007, "hora": self.HORA, "regra": "exclusao_retirada", "tipo": "Paths",
                  "exclusao": str(self.raiz)}
        with mock.patch.object(self.mod, "em_pasta_temporaria", lambda r: False), \
                mock.patch.object(self.mod, "antivirus", lambda d, v: leitura([achado])):
            with self.assertRaises(self.mod.Parada) as ctx:
                self.mod._fronteiras(self.raiz, [self.raiz, self.backups], None, None, None)
        motivo = ctx.exception.motivo
        self.assertIn(AMEACA_REAL, motivo)
        self.assertNotIn("seguir sem o arquivo", motivo)
        # Rodada 3 (M2, decisão do coordenador): a mensagem dá o passo que deixa seguir, com a hora pronta depois da
        # última mudança de configuração (antes, a hora não vinha e "repetir" parava de novo).
        self.assertIn("--antivirus-desde " + self.depois(), motivo)
        self.assertIn("nunca inclua pasta de data/", motivo)
        self.assertIn("--aceitar-antivirus", motivo)
        self.assertNotIn("restaure da quarentena e confira", motivo)

    def test_deteccao_e_configuracao_juntas_resolvem_a_configuracao_primeiro(self):
        achados = [achado_para(str(self.raiz / "x.md")),
                   {"id": 5007, "hora": self.HORA, "regra": "permissao_de_ameaca_mudada", "ameaca_id": "1"}]
        texto = self.mod._orientacao_do_antivirus(achados)
        # Rodada 3 (M2): no misto a hora vem depois do último achado (aqui a permissão, de hoje; a detecção de
        # achado_para é de 10/11), com o aviso de que vale para os dois tipos.
        self.assertIn("--antivirus-desde " + self.depois(), texto)
        self.assertIn("vale para os dois", texto)
        self.assertLess(texto.index("permissão"), texto.index("seguir sem o arquivo"))
        self.assertTrue(texto.endswith(AMEACA_REAL))

    def test_achado_sem_hora_legivel_fica_com_o_modelo_da_hora(self):
        texto = self.mod._orientacao_do_antivirus([{"regra": "deteccao_na_pasta_vigiada", "hora": "ontem",
                                                    "caminhos": ["x.md"], "acao": "Quarantine"}])
        self.assertIn(self.mod.HORA_DEPOIS_DA_DETECCAO, texto)


B = chr(92)


def chave_da_exclusao(pasta) -> str:
    """O valor do 5007 para uma exclusão de pasta (`HKLM\\...\\Exclusions\\Paths\\<pasta> = 0x0`)."""
    return B.join(("HKLM", "SOFTWARE", "Microsoft", "Windows Defender", "Exclusions", "Paths", str(pasta))) + " = 0x0"


def exclusao_retirada(hora: str, pasta) -> dict:
    return {"id": 5007, "hora": hora, "dados": {"Old Value": chave_da_exclusao(pasta), "New Value": ""}}


def exclusao_refeita(hora: str, pasta) -> dict:
    return {"id": 5007, "hora": hora, "dados": {"Old Value": "", "New Value": chave_da_exclusao(pasta)}}


def deteccao(hora: str, alvo: str, ident: int = 1117, acao: str | None = "Quarantine") -> dict:
    dados = {"Path": "file:_" + alvo, "Threat Name": "HackTool:Ficticio"}
    if acao is not None:
        dados["Action Name"] = acao
    return {"id": ident, "hora": hora, "dados": dados}


class TestPassoQueSegueRodada3(_VigiaDeVerdade):
    """Revisão c-atualizador, rodada 2 (r2-1 defeito 1, r2-2 M2 e B4, r2-1 baixa): a orientação do antivírus dá um
    passo que de fato segue. Exclusão ou permissão retirada continua PARA na janela mesmo refeita (a regra da vigia não
    muda, decisão do coordenador); o passo é `--antivirus-desde` depois do último evento. Ação do Defender que falhou ou
    não tirou o arquivo não ganha a hora. A leitura bloqueada não diz "Não repita" junto de "repetir"."""

    def motivo_do_inicio(self, desde=None) -> str:
        with self.assertRaises(self.mod.Parada) as ctx:
            self.iniciar(desde)
        return ctx.exception.motivo

    def hora_da_mensagem(self, motivo: str) -> str:
        achou = re.search(r"--antivirus-desde (\d\S+):", motivo)
        self.assertIsNotNone(achou, motivo)
        return achou.group(1)

    def test_conferiu_a_configuracao_e_repetiu_com_o_passo_segue_sem_ele_para(self):
        eventos = [exclusao_retirada(self.HORA, self.raiz)]
        with self.ler_de_verdade(eventos):
            motivo = self.motivo_do_inicio()
        self.assertEqual(self.hora_da_mensagem(motivo), self.depois())  # um segundo depois da última mudança
        self.assertIn("para de novo", motivo)  # repetir sem o passo para de novo enquanto o evento estiver na janela
        passo = motivo.index("--antivirus-desde " + self.depois())
        self.assertLess(motivo.index("confere"), passo)  # o que conferir vem antes do passo
        aceite = motivo.index("--aceitar-antivirus")
        self.assertLess(passo, aceite)  # o aceite vem depois do passo
        self.assertIn("todos os achados da janela", motivo[aceite:])  # com a consequência dita
        self.assertIn(AMEACA_REAL, motivo)
        # A cena: o titular conferiu e refez a exclusão (evento novo, depois da mensagem) e repetiu.
        eventos.append(exclusao_refeita(self.hora(0.5), self.raiz))
        with self.ler_de_verdade(eventos):
            repetido = self.iniciar(self.mod.vigia.utc_com_fuso(self.hora_da_mensagem(motivo)))
            self.assertNotIn("aceito", repetido.registro)  # seguiu sem aceitar nada em bloco
            self.motivo_do_inicio()  # sem o passo, para de novo (a retirada continua na janela)

    def test_permissao_mudada_tambem_ganha_o_passo(self):
        achado = {"id": 5007, "hora": self.HORA, "regra": "permissao_de_ameaca_mudada", "ameaca_id": "1"}
        texto = self.mod._orientacao_do_antivirus([achado])
        self.assertIn("--antivirus-desde " + self.depois(), texto)
        self.assertNotIn("seguir sem o arquivo", texto)

    def test_misto_a_hora_vem_depois_do_ultimo_achado_e_vale_para_os_dois(self):
        alvo = str(self.raiz / "x.md")
        eventos = [exclusao_retirada(self.HORA, self.raiz), deteccao(self.hora(1), alvo)]
        with self.ler_de_verdade(eventos):
            motivo = self.motivo_do_inicio()
            hora = self.hora_da_mensagem(motivo)
            self.assertEqual(hora, self.depois(1))  # depois do último achado, a detecção
            self.assertIn("vale para os dois", motivo)
            self.assertLess(motivo.index("seguir sem o arquivo"), motivo.index("--antivirus-desde " + hora))
            self.iniciar(self.mod.vigia.utc_com_fuso(hora))  # com o passo, segue
            self.motivo_do_inicio(self.mod.vigia.utc_com_fuso(self.depois()))  # depois só da configuração: para

    def test_acao_que_falhou_ou_nao_tirou_o_arquivo_nao_ganha_a_hora(self):
        alvo = str(self.raiz / "x.md")
        for ident, acao in ((1118, "Quarantine"), (1119, "Remove"), (1117, "Allow"), (1117, "Clean"),
                            (1116, "Not Applicable"), (1116, None)):
            with self.subTest(evento=ident, acao=acao), self.ler_de_verdade([deteccao(self.HORA, alvo, ident, acao)]):
                motivo = self.motivo_do_inicio()
                self.assertIsNone(re.search(r"--antivirus-desde \d", motivo), motivo)  # sem a hora pronta
                self.assertNotIn("sai do projeto", motivo.replace(AMEACA_REAL, ""))
                self.assertIn("pode continuar na pasta", motivo)
                self.assertIn("confere", motivo)
                self.assertIn(AMEACA_REAL, motivo)

    def test_deteccao_seguida_da_quarentena_ganha_a_hora_e_a_falha_depois_tira(self):
        alvo = str(self.raiz / "x.md")
        par = [deteccao(self.HORA, alvo, 1116, "Not Applicable"), deteccao(self.hora(0.1), alvo, 1117, "Quarantine")]
        with self.ler_de_verdade(par):
            self.assertEqual(self.hora_da_mensagem(self.motivo_do_inicio()), self.depois(0.1))
        with self.ler_de_verdade(par + [deteccao(self.hora(0.2), alvo, 1118, "Quarantine")]):
            self.assertIsNone(re.search(r"--antivirus-desde \d", self.motivo_do_inicio()))

    def test_misto_com_arquivo_que_pode_continuar_nao_da_a_hora(self):
        alvo = str(self.raiz / "x.md")
        with self.ler_de_verdade([exclusao_retirada(self.HORA, self.raiz), deteccao(self.hora(1), alvo, 1119)]):
            motivo = self.motivo_do_inicio()
        self.assertIsNone(re.search(r"--antivirus-desde \d", motivo), motivo)
        self.assertIn("pode continuar na pasta", motivo)

    def test_leitura_bloqueada_sem_nao_repita_e_promovida_pede_copia_nova(self):
        achado = {"formato": "novo", "bloqueados": [{"caminho": str(self.raiz / "a.md"), "nivel": "confirmado",
                                                     "winerror": 225}], "total": 1}
        antes = self.mod._parada_do_bloqueio("backup", "a cópia ANTES (x)", achado, False).motivo
        self.assertNotIn("não repita", antes.lower())
        self.assertIn("--antivirus-desde", antes)  # o passo é repetir o `aplicar`, sem dizer o contrário ao lado
        depois = self.mod._parada_do_bloqueio("backup", "a cópia DEPOIS (x)", achado, True).motivo
        self.assertIn("cópia nova", depois)
        self.assertNotIn("--antivirus-desde", depois)  # a raiz já foi promovida: não se repete o `aplicar`
        self.assertNotIn("repet", depois.lower())
        self.assertIn("seguir sem o arquivo", depois)

    def test_nenhuma_orientacao_manda_excluir_pasta_e_todas_trazem_o_aviso(self):
        alvo = str(self.raiz / "x.md")
        casos = [[achado_para(alvo)], [achado_para(alvo), achado_para(alvo)],
                 [{**achado_para(alvo), "id": 1118}],
                 [{"id": 5007, "hora": self.HORA, "regra": "exclusao_retirada", "exclusao": str(self.raiz)}],
                 [achado_para(alvo), {"id": 5007, "hora": self.HORA, "regra": "permissao_de_ameaca_mudada"}]]
        for para in casos:
            texto = self.mod._orientacao_do_antivirus(para)
            with self.subTest(para=[a.get("regra") for a in para]):
                self.assertTrue(texto.endswith(AMEACA_REAL), texto)
                for proibido in ("exclua", "excluir", "refaça a exclusão", "restaure"):
                    self.assertNotIn(proibido, texto.replace(AMEACA_REAL, "").lower())
                if "seguir sem o arquivo" in texto and "restaur" in texto:
                    self.assertLess(texto.index("seguir sem o arquivo"), texto.index("restaur"))


class TestCorrecaoDaRodada3(_VigiaDeVerdade):
    """Correção da rodada 3 (r3-r1-2 B1, B2 e B3; r3-r1-1 defeito 2): detecção sem caminho e redetecção depois da
    quarentena não contam como "o arquivo saiu"; sem passo, o aceite não fala "de outro jeito"; a hora pedida com
    `--antivirus-desde` fica no registro, com a janela que valeria sem ela."""

    def motivo_do_inicio(self, desde=None) -> str:
        with self.assertRaises(self.mod.Parada) as ctx:
            self.iniciar(desde)
        return ctx.exception.motivo

    def achado(self, ident: int, hora: str, acao: str, caminhos: list) -> dict:
        return {"id": ident, "hora": hora, "regra": "deteccao_na_pasta_vigiada", "caminhos": caminhos, "acao": acao}

    def test_deteccao_sem_caminho_nao_conta_como_saiu(self):
        achado = self.achado(1117, self.HORA, "Quarantine", [])
        self.assertFalse(self.mod._arquivos_sairam([achado]))
        texto = self.mod._orientacao_do_antivirus([achado])
        self.assertIsNone(re.search(r"--antivirus-desde \d", texto), texto)  # sem a hora pronta
        self.assertIn("pode continuar na pasta", texto)

    def test_redeteccao_depois_da_quarentena_nao_conta_como_saiu(self):
        alvo = str(self.raiz / "x.md")
        quarentena = self.achado(1117, self.HORA, "Quarantine", [alvo])
        redeteccao = self.achado(1116, self.hora(0.5), "Not Applicable", [alvo])
        self.assertFalse(self.mod._arquivos_sairam([redeteccao, quarentena]))  # a hora decide, não a ordem da lista
        self.assertFalse(self.mod._arquivos_sairam([quarentena, redeteccao]))
        self.assertTrue(self.mod._arquivos_sairam([dict(quarentena, hora=self.hora(1)), redeteccao]))  # tirou depois
        eventos = [deteccao(self.HORA, alvo, 1117, "Quarantine"),
                   deteccao(self.hora(0.5), alvo, 1116, "Not Applicable")]  # o arquivo voltou e foi visto de novo
        with self.ler_de_verdade(eventos):
            motivo = self.motivo_do_inicio()
        self.assertIsNone(re.search(r"--antivirus-desde \d", motivo), motivo)
        self.assertIn("pode continuar na pasta", motivo)

    def test_sem_passo_o_aceite_nao_fala_de_outro_jeito(self):
        with self.ler_de_verdade([deteccao(self.HORA, str(self.raiz / "x.md"), 1118)]):
            motivo = self.motivo_do_inicio()
        self.assertNotIn("de outro jeito", motivo)  # a mensagem não deu um primeiro jeito
        aceite = motivo.index("--aceitar-antivirus")
        self.assertLess(motivo.index("pode continuar na pasta"), aceite)  # conferir vem antes do aceite
        self.assertIn("todos os achados da janela", motivo[aceite:])  # com a consequência dita

    def test_hora_pedida_fica_no_registro_com_a_janela_padrao(self):
        with self.ler_de_verdade([]):
            padrao = self.iniciar()
            pedido = self.iniciar(self.mod.vigia.utc_com_fuso(self.depois()))
        self.assertNotIn("desde_pedido", padrao.registro)
        registro = pedido.registro["desde_pedido"]
        self.assertEqual(registro["desde"], pedido.registro["desde_no_inicio"])
        self.assertEqual(registro["janela_padrao_h"], self.mod.JANELA_DO_ANTIVIRUS_H)
        self.assertTrue(registro["encurta"])  # a hora pedida é depois do início da janela padrão
        self.assertLess(registro["desde_padrao"], registro["desde"])


class TestAvisosDaCopia(_Copia):
    """COPIA-2 (lote c-atualizador): o `_backup` guarda os avisos que o `backup criar` devolve."""

    def criar(self, **extra) -> dict:
        return {"sha256_manifesto": "a" * 64, "arquivos": 3, **extra}

    def rodar_backup(self, criar: dict) -> dict:
        _chamadas, p = self.copia([(0, criar, ""), (0, {"ok": True}, "")])
        with p:
            return self.mod._backup(Path("codigo"), self.raiz, self.destino, self.destino.name)

    def test_guarda_avisos_nuvem_e_nomes_fora_da_copia(self):
        nuvem = {"nivel": "possivel", "servico": "Google Drive para computador", "fonte": "x"}
        res = self.rodar_backup(self.criar(avisos=[AVISO_NUVEM], destino_nuvem=nuvem,
                                           nomes_fora_da_copia=["projects/p/data/a ", "projects/p/b."]))
        self.assertEqual(res["avisos"], [AVISO_NUVEM])
        self.assertEqual(res["destino_nuvem"], nuvem)
        self.assertEqual(res["nomes_fora_da_copia"], ["projects/p/data/a ", "projects/p/b."])
        self.assertEqual((res["rotulo"], res["arquivos"]), (self.destino.name, 3))

    def test_kit_antigo_sem_avisos_nao_acrescenta_campo(self):
        res = self.rodar_backup(self.criar())
        for campo in ("avisos", "destino_nuvem", "nomes_fora_da_copia"):
            self.assertNotIn(campo, res)

    def test_texto_do_kit_e_dado_sem_caractere_de_controle_nem_de_direcao(self):
        sujo = "aviso" + chr(0x202E) + "\x1b[31m com\ncontrole" + chr(0x200B)
        res = self.rodar_backup(self.criar(avisos=[sujo, 7, None, "x" * 5000], destino_nuvem="texto",
                                           nomes_fora_da_copia=["n" + chr(0x202E)]))
        for texto in res["avisos"] + res["nomes_fora_da_copia"]:
            self.assertTrue(texto.isprintable(), repr(texto))
        self.assertEqual(len(res["avisos"]), 2)  # só o que é texto
        self.assertEqual(len(res["avisos"][1]), 1001)  # o teto de 1.000 e a marca do corte
        self.assertTrue(res["avisos"][1].endswith(chr(0x2026)))
        self.assertNotIn("destino_nuvem", res)  # não é um objeto

    def test_o_aviso_real_da_nuvem_nao_e_cortado(self):
        """Revisão r1-1, defeito 2: o `aviso_nuvem` do kit (possível, sem a chave) tem 485 caracteres, e o teto de 400
        cortava o fim ("tirar a pasta da sincronização é decisão sua"), sem marca de corte."""
        real = aviso_nuvem_do_kit()
        self.assertGreater(len(real), 400)
        res = self.rodar_backup(self.criar(avisos=[real]))
        self.assertEqual(res["avisos"], [real])
        self.assertTrue(res["avisos"][0].endswith("decisão sua"))


def aviso_nuvem_do_kit() -> str:
    """O texto de verdade do kit (core/destino_nuvem.py, aviso_nuvem), pedido a um processo do kit: possível, sem chave."""
    fonte = ("%LOCALAPPDATA%" + chr(92) + "Google" + chr(92) + "DriveFS existe; a lista das pastas do computador que "
             "ele sincroniza não foi lida")
    codigo = ("import sys; sys.stdout.reconfigure(encoding='utf-8'); from fundacao.core import destino_nuvem as d; "
              "sys.stdout.write(d.aviso_nuvem({'nivel': 'possivel', 'servico': 'Google Drive para computador', "
              "'fonte': sys.argv[1]}, cifrada=False, chave_instalada=False))")
    r = subprocess.run([sys.executable, "-B", "-c", codigo, fonte], cwd=str(KIT), capture_output=True, timeout=60,
                       stdin=subprocess.DEVNULL)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    return r.stdout.decode("utf-8")


class TestAvisosDaCopiaNoResumo(_Aplicar):
    def backup_com_aviso(self, codigo, raiz, destino, rotulo, prazo=None, tentar_de_novo=False, sem_cifra=None,
                         momento="ANTES"):
        return {"pasta": str(destino), "rotulo": rotulo, "sha256_manifesto": "a" * 64, "ancora_pelo_kit": True,
                "arquivos": 3, "avisos": [AVISO_NUVEM + " (" + momento + ")"],
                "destino_nuvem": {"nivel": "possivel", "servico": "Google Drive para computador", "fonte": "x"},
                "nomes_fora_da_copia": ["projects/p/a "]}

    def test_resumo_e_registro_trazem_os_avisos_das_duas_copias(self):
        with self.dubles(), mock.patch.object(self.mod, "_backup", self.backup_com_aviso):
            res = self.rodar()
        reg = self.gravados["atualizacao-kit-9.9.9-20261110T000000Z.json"]
        for quando in ("antes", "depois"):
            self.assertEqual(reg[quando]["avisos"], [AVISO_NUVEM + " (" + quando.upper() + ")"])
            self.assertEqual(reg[quando]["destino_nuvem"]["nivel"], "possivel")
            self.assertEqual(reg[quando]["nomes_fora_da_copia"], ["projects/p/a "])
        linhas = [x for x in res["resumo"] if x.startswith("Atenção: ") and "cópia" in x and "nuvem" in x]
        self.assertEqual(len(linhas), 2, res["resumo"])
        self.assertIn("ANTES", linhas[0])
        self.assertIn("DEPOIS", linhas[1])
        self.assertTrue(any("não entram na cópia" in x for x in res["resumo"]), res["resumo"])  # o nome fora da cópia

    def test_copia_sem_aviso_nao_acrescenta_linha(self):
        with self.dubles():
            res = self.rodar()
        self.assertFalse(any("nuvem" in x or "não entram na cópia" in x for x in res["resumo"]), res["resumo"])

    def test_lista_no_teto_diz_pelo_menos(self):
        """Revisão r1-1, defeito 3: a contagem usa a lista já cortada em 50; no teto, o número é um mínimo."""
        curta = self.mod._resumo_copias({"antes": {"nomes_fora_da_copia": ["a "] * 49}})
        cheia = self.mod._resumo_copias({"antes": {"nomes_fora_da_copia": ["a "] * 50}})
        self.assertIn("49 arquivo(s)", curta[0])
        self.assertNotIn("pelo menos", curta[0])
        self.assertIn("pelo menos 50 arquivo(s)", cheia[0])

    def test_cifrada_le_a_copia_local_do_preparo(self):
        registro = {"antes": {"pasta": "p", "cifrada": True, "copia_local": {"avisos": ["aviso do preparo"]}},
                    "depois": {"pasta": "q", "cifrada": True}}
        linhas = self.mod._resumo_copias(registro)
        self.assertEqual(len(linhas), 1)
        self.assertTrue(linhas[0].startswith("Atenção: ") and "aviso do preparo" in linhas[0], linhas)


class TestEstimativaEChecar(unittest.TestCase):
    def setUp(self):
        self.mod = carregar()
        self.base = Path(tempfile.mkdtemp(prefix="checar-1712-"))
        self.addCleanup(shutil.rmtree, self.base, ignore_errors=True)
        self.raiz = self.base / "raiz"
        for rel in ("fundacao/__init__.py", "projects/p/data/a.md", "projects/p/data/b.md"):
            (self.raiz / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.raiz / rel).write_text('KIT_VERSION = "1.0.0"\n' if rel.startswith("fundacao") else "x\n",
                                         encoding="utf-8")
        (self.raiz / "state").mkdir()
        with contextlib.closing(sqlite3.connect(self.raiz / "state" / "state.sqlite")) as con:
            con.execute("PRAGMA user_version = 3")
            con.commit()

    def leve(self, cadeia=lambda r: (True, {})):
        pilha = contextlib.ExitStack()
        for nome, valor in (("cadeia_de_eventos", cadeia), ("_plano_instrucoes", lambda r: {}),
                            ("rota_sigilosa", lambda r: {"conferida": True})):
            pilha.enter_context(mock.patch.object(self.mod, nome, valor))
        return pilha

    def test_checar_traz_a_estimativa(self):
        with self.leve():
            res = self.mod.checar(self.raiz)
        self.assertEqual(res["estimativa"]["arquivos"], 3)
        self.assertIn("total_com_suites_s", res["estimativa"])
        self.assertEqual(res["banco_trava"]["conferida"], True)

    def test_checar_conta_com_prazo_e_diz_quando_nao_terminou(self):
        """Revisão da 1.7.12, rodada 1: o `verificar_fundacao.py` chama o `checar` com 60 s por subprocesso, e a
        contagem de 376 mil arquivos leva minutos. No `checar`, a contagem tem prazo; passando dele, a estimativa é
        "não medido" (sem número inventado), e o `estimar` continua contando sem prazo."""
        self.assertLessEqual(self.mod.PRAZO_DA_CONTAGEM_NO_CHECAR_S, 20)
        with self.leve(), mock.patch.object(self.mod, "PRAZO_DA_CONTAGEM_NO_CHECAR_S", 0):
            res = self.mod.checar(self.raiz)
        est = res["estimativa"]
        self.assertEqual((est["completa"], est["arquivos"], est["prazo_da_contagem_s"]), (False, None, 0))
        self.assertNotIn("total_com_suites_s", est)
        self.assertIn("não medido", est["motivo"])
        self.assertIn("estimar --raiz", est["motivo"])
        self.assertIn("contagem_s", est)
        inteira = self.mod.estimar(self.raiz.resolve())
        self.assertEqual((inteira["completa"], inteira["arquivos"]), (True, 3))
        self.assertIn("contagem_s", inteira)

    def test_estimar_so_conta_sem_banco_e_sem_identidade(self):
        saida = io.StringIO()
        proibido = mock.Mock(side_effect=AssertionError("o estimar não abre o banco nem confere a raiz"))
        with mock.patch.dict(os.environ), mock.patch.object(self.mod, "cadeia_de_eventos", proibido), \
                mock.patch.object(self.mod, "user_version", proibido), \
                mock.patch.object(self.mod, "_inspecionar", proibido), contextlib.redirect_stdout(saida):
            os.environ.pop(IDENTIDADE, None)
            codigo = self.mod.main(["estimar", "--raiz", str(self.raiz)])
        dados = json.loads(saida.getvalue())
        self.assertEqual((codigo, dados["ok"], dados["estimativa"]["arquivos"]), (0, True, 3))
        self.assertIn("contagem_s", dados)

    def test_total_pela_medida_de_10_de_novembro(self):
        with mock.patch.object(self.mod, "contar_arquivos", return_value=376_302):
            est = self.mod.estimar(Path("."))
        self.assertEqual(est["total_com_suites_s"], 23_876)
        self.assertEqual(est["minutos_com_suites"], 398)
        for trecho in ("10/11/2026", "provisória", "tempo real"):
            self.assertIn(trecho, est["base_do_total"])
        self.assertIn("31/10/2026", est["base"])  # o detalhe por etapa continua com a base de 31/10

    def test_marcador_do_banco_do_outro_lado_para_antes_da_cadeia(self):
        velho = (datetime.now(timezone.utc) - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
        (self.raiz / "state" / "banco.trava").write_text(json.dumps(
            {"lado": OUTRO, "host": "maquina-ficticia", "pid": 4242, "desde": velho, "renovada_em": velho}),
            encoding="utf-8")
        trava = importlib.import_module("registro_atualizacao")._trava_banco()
        medida = {"medido": True, "em_execucao": [], "registradas": ["Ubuntu"]}
        with self.leve(cadeia=mock.Mock(side_effect=AssertionError("a cadeia não pode rodar"))), \
                mock.patch.object(trava, "wsl_em_execucao", return_value=medida):
            with self.assertRaises(self.mod.Parada) as ctx:
                self.mod.checar(self.raiz)
        p = ctx.exception
        self.assertEqual((p.etapa, p.detalhes["situacao"], p.detalhes["lado"]), ("banco", "velho", OUTRO))
        self.assertIn("banco destravar --confirmar", p.motivo)
        self.assertIn("O que fazer:", p.motivo)
        self.assertNotIn("cadeia de eventos", p.motivo)
        self.assertIn("banco destravar --confirmar", p.detalhes["para_o_titular"])
        self.assertEqual(p.detalhes["banco_trava"]["situacao"], "velho")


class TestPonteirosDaLevaC(unittest.TestCase):
    """Lote c-ponteiros da leva C. Item 3: a parada da trava que já existe não manda apagá-la à mão; manda rodar o
    `manutencao situacao` (pelo kit da skill, que tem o comando mesmo quando o kit da raiz é anterior à 1.7.12) e seguir
    o que ele disser. Item 5 (revisão c-atualizador-r3-r2-2, N1): no misto com ação que falhou, a mensagem não cita
    `--antivirus-desde` ao lado de "esta mensagem não traz a hora para repetir"."""

    def setUp(self):
        self.mod = carregar()
        self.base = Path(tempfile.mkdtemp(prefix="atualizar-ponteiros-")).resolve()
        self.addCleanup(shutil.rmtree, self.base, True)

    def parada_da_trava(self, raiz: Path, trava: dict):
        (raiz / "state").mkdir(parents=True)
        (raiz / "state" / "manutencao.json").write_text(json.dumps(trava), encoding="utf-8")
        with self.assertRaises(self.mod.Parada) as ctx:
            self.mod.travar(raiz, "aplicar (ensaio)")
        self.assertEqual(ctx.exception.etapa, "trava")
        self.assertEqual(json.loads((raiz / "state" / "manutencao.json").read_text(encoding="utf-8")), trava)
        return ctx.exception.motivo

    def test_trava_que_ja_existe_aponta_o_manutencao_situacao(self):
        raiz = self.base / "Fundacao Ensaio"
        trava = {"motivo": "backup criar (fictício)", "pid": 4242, "host": "outra-maquina",
                 "desde": "2026-11-20T09:30:05.000000+00:00"}
        motivo = self.parada_da_trava(raiz, trava)
        self.assertNotIn("apague", motivo)
        self.assertIn("nada foi alterado", motivo)
        self.assertIn("siga o que ele disser", motivo)
        # Revisão c-ponteiros r1-2, M1: dois passos, um de cada vez; o `cd` que falha não deixa o python rodar o pacote
        # da pasta atual (o kit vivo da raiz), porque o titular para antes do segundo.
        self.assertNotIn("; python", motivo)
        self.assertIn("se ele der erro, pare aqui e não rode o segundo", motivo)
        achado = re.search(r'Primeiro: cd "(?P<kit>[^"]+)" .*Depois: python -B -m fundacao --raiz "(?P<raiz>[^"]+)" '
                           r'manutencao situacao', motivo)
        self.assertTrue(achado, motivo)
        self.assertEqual((Path(achado["kit"]), Path(achado["raiz"])), (self.mod.KIT, raiz))
        # O comando da mensagem roda de verdade (o kit da skill sobre a raiz de ensaio): só lê, e a trava de outro
        # computador sai "indeterminada" sem medir processo nem WSL.
        env = {k: v for k, v in os.environ.items() if not k.startswith("FUNDACAO_")}
        r = subprocess.run([sys.executable, "-B", "-m", "fundacao", "--raiz", achado["raiz"], "manutencao", "situacao"],
                           cwd=achado["kit"], env=env, capture_output=True, text=True, encoding="utf-8", timeout=120,
                           stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(json.loads(r.stdout)["estado"], "indeterminada")
        self.assertTrue((raiz / "state" / "manutencao.json").exists())

    def test_raiz_que_nao_se_cita_nao_vira_comando(self):
        raiz = self.base / "Fundacao $x"
        motivo = self.parada_da_trava(raiz, {"motivo": "x", "pid": 1, "host": "h", "desde": "2026-11-20T09:30:05Z"})
        self.assertNotIn("python -B -m fundacao", motivo)
        self.assertIn("manutencao situacao", motivo)
        self.assertIn("à mão", motivo)
        self.assertNotIn("apague", motivo)
        self.assertIn("nada foi alterado", motivo)

    def test_kit_com_curinga_ou_caminho_invisivel_nao_vira_comando(self):
        """Revisão c-ponteiros r1-2: M1 (no PowerShell 5.1, `cd` é Set-Location -Path e lê `[`, `]`, `*` e `?` como
        curinga, mesmo entre aspas: entraria em outra pasta) e B1 no comando novo (caractere da categoria Unicode C,
        como RLO, largura zero ou DEL, na raiz ou no kit, não vira comando para colar)."""
        raiz_boa = self.base / "Fundacao Ensaio"
        casos = [(self.base / "kit[1]", raiz_boa), (self.base / "kit*", raiz_boa), (self.base / "kit?", raiz_boa),
                 (self.base / ("kit" + chr(0x202E) + "x"), raiz_boa), (self.mod.KIT, self.base / ("R" + chr(0x200B))),
                 (self.mod.KIT, self.base / ("R" + chr(0x7F))), (self.mod.KIT, self.base / ("R" + chr(0x85)))]
        for kit, raiz in casos:
            with self.subTest(kit=ascii(str(kit)), raiz=ascii(str(raiz))), mock.patch.object(self.mod, "KIT", kit):
                texto = self.mod.conferir_a_trava(raiz)
                self.assertNotIn("python -B -m fundacao", texto)
                self.assertNotIn("cd ", texto)
                self.assertIn("à mão", texto)
                self.assertIn("manutencao situacao", texto)
        with mock.patch.object(self.mod, "KIT", self.base / "kit [x] (1)"):  # colchete com espaço: o mesmo
            self.assertNotIn("cd ", self.mod.conferir_a_trava(raiz_boa))
        self.assertIn("Primeiro: cd ", self.mod.conferir_a_trava(raiz_boa))  # o kit de verdade continua com comando

    @unittest.skipUnless(os.name == "nt" and shutil.which("powershell"), "o primeiro passo no PowerShell do Windows")
    def test_primeiro_passo_entra_no_kit_no_powershell(self):
        """Revisão c-ponteiros r1-2, evidência que falta 2: o primeiro passo, como texto, num PowerShell de verdade
        (o que o titular cola), deixa a pasta atual no kit da skill."""
        texto = self.mod.conferir_a_trava(self.base / "Fundacao Ensaio")
        passo = re.search(r'Primeiro: (?P<cd>cd "[^"]+") ', texto)
        self.assertTrue(passo, texto)
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                            passo["cd"] + "; [Console]::Out.Write((Get-Location).ProviderPath)"],
                           cwd=str(self.base), capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(Path(r.stdout.strip()).resolve(), Path(self.mod.KIT).resolve(), r.stdout + r.stderr)

    def test_misto_com_acao_que_falhou_nao_cita_antivirus_desde(self):
        alvo = str(self.base / "x.md")
        configuracao = {"id": 5007, "hora": "2026-11-10T09:00:00.000000Z", "regra": "exclusao_retirada",
                        "exclusao": str(self.base)}
        for ident in self.mod.ACAO_FALHOU:
            deteccao = {**achado_para(alvo), "id": ident}
            with self.subTest(evento=ident):
                texto = self.mod._orientacao_do_antivirus([configuracao, deteccao])
                self.assertIn("pode continuar na pasta", texto)
                self.assertIn("não traz a hora para repetir", texto)
                self.assertNotIn("--antivirus-desde", texto)
                self.assertIn("confere", texto)  # o que conferir na configuração continua
                self.assertIn("até " + str(self.mod.JANELA_DO_ANTIVIRUS_H) + " h", texto)
                self.assertTrue(texto.endswith(self.mod.AVISO_AMEACA_REAL), texto)
        so_configuracao = self.mod._orientacao_do_antivirus([configuracao])  # sem detecção: o passo com a hora fica
        self.assertIn("Repetir sem --antivirus-desde", so_configuracao)
        self.assertIn("repita com --antivirus-desde", so_configuracao)


class TestHoraPedidaNaoFazOPapelDoAceite(_VigiaDeVerdade):
    """Lote s-pequenos, item 2 (R2-ATUALIZADOR-1): quando `--antivirus-desde` encurta a janela padrão, o início lê
    também a padrão; achado que para e cujo arquivo pode continuar na pasta (ação que falhou ou que não o tirou) exige
    o `--aceitar-antivirus`, como sem a hora. A hora pronta do arquivo que foi para a quarentena segue sem aceite. O
    resumo diz que a janela foi a pedida."""

    def linha_do_resumo(self, desde) -> str:
        return ("Atenção: o antivírus foi lido desde " + self.mod.vigia.iso(desde) + " (pedido), não nas últimas "
                + str(self.mod.JANELA_DO_ANTIVIRUS_H) + " h.")

    def eventos_que_falharam(self):
        alvo = str(self.raiz / "x.md")
        return [deteccao(self.HORA, alvo, 1116, "Not Applicable"), deteccao(self.hora(0.1), alvo, 1118, "Quarantine")]

    def iniciar_com(self, desde, aceitar=None):
        with mock.patch.object(self.mod, "em_pasta_temporaria", lambda r: False):
            return self.mod._fronteiras(self.raiz, [self.raiz, self.backups], None, desde, aceitar)

    def test_hora_pedida_depois_da_falha_ainda_exige_o_aceite(self):
        desde = self.mod.vigia.utc_com_fuso(self.depois(0.1))  # um segundo depois do 1118
        with self.ler_de_verdade(self.eventos_que_falharam()):
            with self.assertRaises(self.mod.Parada) as ctx:
                self.iniciar_com(desde)
            motivo = ctx.exception.motivo
            self.assertIn("--aceitar-antivirus", motivo)
            self.assertIn("pode continuar na pasta", motivo)
            self.assertIn("a hora pedida, " + self.mod.vigia.iso(desde), motivo)
            self.assertIsNone(re.search(r"--antivirus-desde \d", motivo), motivo)  # nenhuma hora pronta de novo
            f = self.iniciar_com(desde, "conferido pelo titular no Histórico de proteção")
        self.assertEqual(f.registro["aceito"]["motivo"], "conferido pelo titular no Histórico de proteção")
        linhas = self.mod._resumo_antivirus({"antivirus": f.registro})
        self.assertIn(self.linha_do_resumo(desde), linhas)
        self.assertTrue(any("--aceitar-antivirus" in x for x in linhas), linhas)

    def test_hora_pronta_da_quarentena_segue_sem_aceite_e_o_resumo_diz_a_janela(self):
        alvo = str(self.raiz / "x.md")
        par = [deteccao(self.HORA, alvo, 1116, "Not Applicable"), deteccao(self.hora(0.1), alvo, 1117, "Quarantine")]
        desde = self.mod.vigia.utc_com_fuso(self.depois(0.1))
        with self.ler_de_verdade(par):
            f = self.iniciar_com(desde)
        self.assertNotIn("aceito", f.registro)
        self.assertIn(self.linha_do_resumo(desde), self.mod._resumo_antivirus({"antivirus": f.registro}))

    def test_hora_que_nao_encurta_a_janela_nao_muda_nada(self):
        with self.ler_de_verdade([]):
            f = self.iniciar_com(self.inicio - timedelta(days=3))
        self.assertFalse(f.registro["desde_pedido"]["encurta"])
        self.assertFalse([x for x in self.mod._resumo_antivirus({"antivirus": f.registro}) if "(pedido)" in x])

    def test_caso_misto_diz_a_janela_padrao_e_mostra_a_deteccao_primeiro(self):
        """Revisão s-pequenos r1-2, B2: a janela pedida também para (três exclusões retiradas depois da hora) e a
        padrão acrescenta a detecção cujo arquivo pode continuar. A mensagem diz a janela padrão, e a detecção está
        entre as três frases (antes, só as três exclusões viravam frase, e a janela dita era a pedida)."""
        desde = self.mod.vigia.utc_com_fuso(self.depois(0.1))
        eventos = self.eventos_que_falharam() + [exclusao_retirada(self.hora(h), self.raiz) for h in (1, 1.1, 1.2)]
        with self.ler_de_verdade(eventos):
            with self.assertRaises(self.mod.Parada) as ctx:
                self.iniciar_com(desde)
        motivo = ctx.exception.motivo
        self.assertIn("(a janela padrão, de " + str(self.mod.JANELA_DO_ANTIVIRUS_H) + " h; a hora pedida, "
                      + self.mod.vigia.iso(desde), motivo)
        self.assertNotIn("registrou, desde " + self.mod.vigia.iso(desde), motivo)
        frases = motivo[:motivo.index(". Nada foi alterado")]
        self.assertIn("o antivírus detectou HackTool:Ficticio em " + str(self.raiz / "x.md"), frases)
        self.assertIn("--aceitar-antivirus", motivo)

    def test_o_que_a_janela_padrao_deixa_de_fora_nao_fica_como_para_no_registro(self):
        """Revisão s-pequenos r1-2, B4: a segunda leitura acha uma exclusão retirada antes da hora pedida e uma
        detecção cujo arquivo foi para a quarentena; nada disso para. No registro eles ficam com o nível próprio, não
        "para", e o resumo os conta à parte (não como aviso durante a atualização)."""
        alvo = str(self.raiz / "x.md")
        eventos = [exclusao_retirada(self.hora(-0.5), self.raiz), deteccao(self.HORA, alvo, 1116, "Not Applicable"),
                   deteccao(self.hora(0.1), alvo, 1117, "Quarantine")]
        desde = self.mod.vigia.utc_com_fuso(self.depois(0.1))
        with self.ler_de_verdade(eventos):
            f = self.iniciar_com(desde)
        self.assertNotIn("aceito", f.registro)
        niveis = [(a["regra"], a["nivel"]) for a in f.registro["achados"]]
        self.assertEqual(len(niveis), 3, niveis)
        self.assertEqual({n for _, n in niveis}, {self.mod.FORA_DA_JANELA_PEDIDA}, niveis)
        linhas = self.mod._resumo_antivirus({"antivirus": f.registro})
        self.assertIn("Antivírus: 3 achado(s) de antes da hora pedida, que ela deixou de fora sem parar (veja "
                      "`antivirus` no registro).", linhas)
        self.assertFalse([x for x in linhas if "durante a atualização" in x], linhas)

    def test_o_aviso_que_so_a_janela_padrao_viu_tem_rotulo_proprio(self):
        """Lote s-fecho (revisão s-pequenos r2-2, B5): uma detecção fora das pastas vigiadas antes da hora pedida é
        aviso, e só a segunda leitura (a janela padrão) a vê. Antes ela ficava "aviso" no registro, e o resumo a
        contava como "aviso(s) durante a atualização"; agora tem nível e linha próprios. Nada para."""
        fora = str(Path(self.raiz).parent / "fora-da-fundacao" / "x.md")
        desde = self.mod.vigia.utc_com_fuso(self.depois(0.1))
        with self.ler_de_verdade([deteccao(self.hora(-0.5), fora, 1116, "Quarantine")]):
            f = self.iniciar_com(desde)
        self.assertNotIn("aceito", f.registro)
        linhas = self.mod._resumo_antivirus({"antivirus": f.registro})
        self.assertFalse([x for x in linhas if "durante a atualização" in x], linhas)
        self.assertIn("Antivírus: 1 aviso(s) de antes da hora pedida, lidos na janela padrão, sem parar (veja "
                      "`antivirus` no registro).", linhas)
        self.assertEqual([(a["regra"], a["nivel"]) for a in f.registro["achados"]],
                         [("deteccao_fora_das_pastas", "aviso_fora_da_janela_pedida")])
        self.assertEqual(self.mod.AVISO_FORA_DA_JANELA_PEDIDA, "aviso_fora_da_janela_pedida")

    def test_o_que_entra_pela_janela_padrao_fica_como_para_no_registro(self):
        desde = self.mod.vigia.utc_com_fuso(self.depois(0.1))
        with self.ler_de_verdade(self.eventos_que_falharam()):
            f = self.iniciar_com(desde, "conferido pelo titular")
        self.assertEqual([a["nivel"] for a in f.registro["achados"]], ["para", "para"])
        self.assertEqual(f.registro["aceito"]["achados"], 2)


class TestPequenosDaLevaC(unittest.TestCase):
    """Lote s-pequenos: item 6 (R2-ATUALIZADOR-4, o nome de arquivo do projeto na parada do antivírus sai como dado),
    8a (o comando da trava separado da explicação: quem copia a linha inteira não leva texto que o shell recusa) e 8c
    (o `citar` geral recusa a categoria Unicode C e os separadores de linha e de parágrafo)."""

    def setUp(self):
        self.mod = carregar()
        self.base = Path(tempfile.mkdtemp(prefix="atualizar-pequenos-")).resolve()
        self.addCleanup(shutil.rmtree, self.base, True)
        self.ruim = str(self.base / ("a" + chr(0x202E) + "fdp.exe" + chr(0x1B) + "[2K" + chr(0x200F)))

    def sem_controle(self, texto: str):
        self.assertEqual([hex(ord(c)) for c in texto if not c.isprintable()], [], texto[:300])

    def test_parada_do_bloqueio_leva_o_caminho_como_dado(self):
        longo = str(self.base / ("b" * 2000))
        achado = {"formato": "novo", "total": 2,
                  "bloqueados": [{"caminho": self.ruim, "nivel": "confirmado", "winerror": 225},
                                 {"caminho": longo, "nivel": "confirmado", "winerror": 225}]}
        for promovida in (False, True):
            with self.subTest(promovida=promovida):
                motivo = self.mod._parada_do_bloqueio("backup", "a cópia ANTES (x)", achado, promovida).motivo
                self.sem_controle(motivo)
                self.assertIn("fdp.exe", motivo)
                self.assertNotIn("b" * 1000, motivo)  # cada caminho tem teto
                self.assertIn("…", motivo)

    def test_parada_da_vigia_leva_o_caminho_e_a_ameaca_como_dado(self):
        achado = {**achado_para(self.ruim), "ameaca": "HackTool:" + chr(0x202E) + "x"}
        with mock.patch.object(self.mod, "em_pasta_temporaria", lambda r: False), \
                mock.patch.object(self.mod, "antivirus", lambda d, v: leitura([achado])):
            with self.assertRaises(self.mod.Parada) as ctx:
                self.mod._fronteiras(self.base, [self.base], None, None, None)
            self.sem_controle(ctx.exception.motivo)
            self.assertIn("fdp.exe", ctx.exception.motivo)
            fronteiras = self.mod.Fronteiras([self.base], ativa=True)
            with self.assertRaises(self.mod.Parada) as ctx:
                fronteiras.passar("antes da promoção")
            self.sem_controle(ctx.exception.motivo)

    def test_saida_da_parada_leva_os_detalhes_como_dado(self):
        """Revisão s-pequenos r1-1 defeito 1 e r1-2 B1: o JSON impresso da parada não leva cru o que não se imprime
        (RLO, C1, DEL, substituto solto, caractere de etiqueta) nos detalhes; o acento sai como é e o valor lido de
        volta é o mesmo."""
        estranho = self.ruim + chr(0x85) + chr(0x7F) + chr(0xDCFF) + chr(0xE0001) + chr(0x2028) + "ação"
        detalhes = {"antivirus": [{"regra": "deteccao_na_pasta_vigiada", "caminhos": [estranho]}],
                    "leitura_bloqueada_pelo_antivirus": {"bloqueados": [{"caminho": estranho}]}}
        saida = io.StringIO()
        parada = self.mod.Parada("antivirus", "o antivírus parou", **detalhes)
        with mock.patch.object(self.mod, "aplicar", mock.Mock(side_effect=parada)), \
                contextlib.redirect_stdout(saida):
            codigo = self.mod.main(["aplicar", "--raiz", str(self.base), "--backups", str(self.base / "c")])
        texto = saida.getvalue()
        self.assertEqual(codigo, 1)
        self.sem_controle(texto.replace("\n", ""))
        self.assertIn("ação", texto)
        dados = json.loads(texto)
        self.assertEqual(dados["antivirus"], detalhes["antivirus"])
        self.assertEqual(dados["leitura_bloqueada_pelo_antivirus"], detalhes["leitura_bloqueada_pelo_antivirus"])
        self.assertEqual(dados["motivo"], "o antivírus parou")

    def test_citar_recusa_categoria_c_e_separadores(self):
        for codigo in (0x7F, 0x85, 0x9B, 0x202E, 0x200B, 0xAD, 0xFEFF, 0x2028, 0x2029):
            with self.subTest(codigo=hex(codigo)):
                with self.assertRaises(ValueError):
                    self.mod.citar("E:/Fundacao de exemplo" + chr(codigo) + "x")
        self.assertEqual(self.mod.citar("E:/Instalação de exemplo/x y"), '"E:/Instalação de exemplo/x y"')

    def motivo_da_trava(self) -> str:
        raiz = self.base / "Fundacao Ensaio"
        (raiz / "state").mkdir(parents=True)
        (raiz / "state" / "manutencao.json").write_text(json.dumps(
            {"motivo": "x", "pid": 4242, "host": "outra-maquina", "desde": "2026-11-20T09:30:05Z"}), encoding="utf-8")
        with self.assertRaises(self.mod.Parada) as ctx:
            self.mod.travar(raiz, "aplicar (ensaio)")
        return ctx.exception.motivo

    def test_comando_da_trava_separado_da_explicacao(self):
        motivo = self.motivo_da_trava()
        self.assertNotIn('" (a pasta', motivo)  # o parêntese colado ao comando (revisão c-ponteiros r2-1, defeito 1)
        self.assertNotIn("situacao (só lê)", motivo)
        for passo in ("cd ", "python -B -m fundacao"):
            resto = motivo[motivo.index(passo):]
            self.assertRegex(resto, r'^(cd "[^"]+"|python -B -m fundacao --raiz "[^"]+" manutencao situacao) # ')

    @unittest.skipUnless(os.name == "nt" and shutil.which("powershell"), "o PowerShell do Windows")
    def test_a_linha_inteira_a_partir_de_cada_comando_roda_no_powershell(self):
        """Quem copia de `cd` (ou de `python`) até o fim da linha: o PowerShell lê sem erro, e o que vem depois do
        comando é comentário. Do `cd`: só o `cd` roda (a pasta atual fica no kit da skill; o python não roda)."""
        motivo = self.motivo_da_trava()
        script = ("$e = $null; [void][System.Management.Automation.Language.Parser]::ParseInput($env:LINHA_DO_TESTE, "
                  "[ref]$null, [ref]$e); if ($e.Count) { [Console]::Out.Write('ERROS ' + $e.Count); exit 3 }; "
                  "if ($env:RODAR_DO_TESTE) { Invoke-Expression $env:LINHA_DO_TESTE; "
                  "[Console]::Out.Write((Get-Location).ProviderPath) }")
        for passo, rodar in (("cd ", "1"), ("python -B -m fundacao", "")):
            with self.subTest(passo=passo):
                env = {**os.environ, "LINHA_DO_TESTE": motivo[motivo.index(passo):], "RODAR_DO_TESTE": rodar}
                r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], env=env,
                                   cwd=str(self.base), capture_output=True, text=True, timeout=120,
                                   stdin=subprocess.DEVNULL)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                if rodar:
                    self.assertEqual(Path(r.stdout.strip()).resolve(), Path(self.mod.KIT).resolve(), r.stdout)

    @unittest.skipUnless(os.name != "nt" and shutil.which("bash"), "o bash do Linux (no Windows, bash abriria o WSL)")
    def test_a_linha_inteira_a_partir_de_cada_comando_e_bash_valido(self):
        motivo = self.motivo_da_trava()
        for passo in ("cd ", "python -B -m fundacao"):
            with self.subTest(passo=passo):
                r = subprocess.run(["bash", "-n", "-c", motivo[motivo.index(passo):]], capture_output=True, text=True,
                                   timeout=60, stdin=subprocess.DEVNULL)
                self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
