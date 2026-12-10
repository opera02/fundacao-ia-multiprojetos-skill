"""1.7.13, subagentes: a regra de ligação do projeto, as linhas e a compatibilidade do `instrucoes_aninhadas.py`.

Este arquivo recebe, passo a passo da implementação, os testes do catálogo (parte 3 do desenho). Hoje traz o passo 1: os
testes de COMPATIBILIDADE contra o ouro, as saídas de referência da cabeça `3e49dbb` geradas ANTES de qualquer mudança
no módulo (A01 a A06 e A17). Sem a opção nova, o resultado do módulo é o de hoje, byte a byte, em toda árvore sem uma
`.claude` debaixo de uma `.codex` (JULGAMENTO-V3, D1: o passo 1b muda só essa forma, e nenhuma árvore do ouro a tem).

O ouro fica em `ouro_1713/` (dado de teste): `arvores.py` monta cada árvore e traz `normalizar`; os arquivos
`<caso>.windows.json|txt` e `<caso>.linux.json|txt` são as saídas; `ORIGEM.txt` diz de onde vieram. O gerador fica fora
da skill. O teste compara depois de trocar o caminho da raiz por `{RAIZ}` e o fim de linha por LF, dos DOIS lados: o
arquivo pode chegar com CRLF num checkout do Windows.

Como continuar: acrescente a classe do passo seguinte no fim, sob o cabeçalho do grupo (A: ouro e compatibilidade;
B: linhas; C: regra de ligação; X: `.claude` sob `.codex`, passo 1b), com as convenções de 3.1 (os motivos de pulo e
as contas `LINUX` e `WINDOWS` abaixo) e a `BaseProjetos` de 3.2. Pastas descartáveis; nada é executado.
"""

from __future__ import annotations

import collections
import contextlib
import errno
import getpass
import importlib.util
import itertools
import json
import os
import pathlib
import re
import shutil
import stat
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path, PurePosixPath
from unittest import mock

from apoio import SCRIPTS, rodar_script
from test_instrucoes_aninhadas_1713 import PODE_LIGAR, scandir_contado  # noqa: F401  (o segundo é dos passos 3 e 4)

_spec = importlib.util.spec_from_file_location("_instrucoes_aninhadas_1713_ligacoes", SCRIPTS / "instrucoes_aninhadas.py")
MOD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(MOD)

OURO = SCRIPTS / "tests" / "ouro_1713"
_spec_arv = importlib.util.spec_from_file_location("_arvores_ouro_1713", OURO / "arvores.py")
ARV = importlib.util.module_from_spec(_spec_arv)
_spec_arv.loader.exec_module(ARV)

# 3.1: as contas e as frases do motivo do pulo, iguais em todos os testes do mesmo tipo.
LINUX = os.name == "posix" and sys.platform.startswith("linux")
WINDOWS = sys.platform == "win32"
MOTIVO_LINUX = "só no Linux: a regra de ligação do projeto, as linhas e a leitura por descritor são do Ubuntu"
MOTIVO_WINDOWS = "só no Windows: aqui o Windows não confere ligação nem cria linha"
SEM_LIGACAO_AQUI = "pulado: o sistema não deixa criar link simbólico aqui (no Windows, sem o modo de desenvolvedor)"
SEM_ENV = "pulado: /usr/bin/env não existe nesta máquina"
SO_CAIXA_SENSIVEL = "pulado: a pasta temporária do teste está num disco que não distingue maiúsculas"
SO_CAIXA_INSENSIVEL = "pulado: a pasta temporária do teste está num disco que distingue maiúsculas"
SISTEMA_DO_OURO = "windows" if WINDOWS else "linux" if LINUX else None


class BaseProjetos(unittest.TestCase):
    """3.2: `<tmp>/fundacao/projects/p` é a pasta do projeto (`self.raiz`); `q` é outro projeto; `state` é o estado da
    fundação; `casa` é uma casa fictícia. `q-2` NÃO é criado aqui: só dentro do teste de disco que distingue a caixa,
    depois da sonda."""

    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="ligacoes-1713-")).resolve()
        self.addCleanup(shutil.rmtree, self.base, ignore_errors=True)
        self.fundacao = self.base / "fundacao"
        self.raiz = self.fundacao / "projects" / "p"
        self.casa = self.base / "casa"
        self.outro = self.fundacao / "projects" / "q"
        self.vizinho = self.fundacao / "projects" / "q-2"
        self.estado = self.fundacao / "state"
        for pasta in (self.raiz, self.casa, self.outro, self.estado):
            pasta.mkdir(parents=True)

    def criar(self, rel: str, texto: str = "x") -> Path:
        p = self.raiz / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texto, encoding="utf-8")
        return p

    def ligar(self, rel: str, alvo, pasta: bool = False) -> None:
        p = self.raiz / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(alvo, p, target_is_directory=pasta)

    def listar_projeto(self, **kw) -> dict:
        """A chamada do host com a regra nova (passo 4 em diante)."""
        return MOD.listar(self.raiz, conferir_puladas=True, ligacoes_do_projeto=True, **kw)

    def caminhos(self, res: dict, tipo: str) -> list:
        return [i["caminho"] for i in res["itens"][tipo]]


class BaseOuro(BaseProjetos):
    """A base dos testes do ouro: a árvore nasce em `self.raiz`, e a comparação é a do texto normalizado."""

    def setUp(self):
        super().setUp()
        if SISTEMA_DO_OURO is None:
            self.skipTest(f"sem ouro para este sistema ({sys.platform})")

    def ouro(self, caso: str) -> str:
        """O texto do arquivo de ouro do sistema, com o fim de linha em LF (o arquivo pode chegar com CRLF)."""
        arquivo = OURO / ARV.nome_do_arquivo(caso, SISTEMA_DO_OURO)
        return arquivo.read_bytes().decode("utf-8").replace("\r\n", "\n")

    def igual_ao_ouro(self, caso: str, vivo: str) -> None:
        with self.subTest(caso=caso):
            self.assertEqual(self.ouro(caso), ARV.normalizar(vivo, self.raiz))

    def montar_portatil(self) -> None:
        ARV.montar_portatil(self.raiz)
        self.assertEqual(ARV.claude_sob_codex(self.raiz), [])


class TestOuroCompatibilidade(BaseOuro):
    """Grupo A, passo 1: sem a opção nova, o resultado é o de hoje, byte a byte."""

    def test_ouro_arvore_portatil_listar_e_conferir_puladas(self):  # A01
        self.montar_portatil()
        self.igual_ao_ouro("portatil_listar", ARV.como_json(MOD.listar(self.raiz)))
        self.igual_ao_ouro("portatil_conferir_puladas", ARV.como_json(MOD.listar(self.raiz, conferir_puladas=True)))

    def test_ouro_chamada_do_host_no_windows(self):  # A02
        self.montar_portatil()
        vivo = MOD.listar(self.raiz, ler_git_da_raiz=True, conferir_puladas=True)
        self.igual_ao_ouro("host_do_windows", ARV.como_json(vivo))

    def test_ouro_chamada_do_clone(self):  # A03
        self.montar_portatil()
        vivo = MOD.listar(self.raiz, git_da_raiz_confiavel=True)  # a chamada de git_projeto.py:771
        self.igual_ao_ouro("clone", ARV.como_json(vivo))

    def test_ouro_texto_bruto_da_linha_de_comando(self):  # A04
        self.montar_portatil()
        p = rodar_script("instrucoes_aninhadas.py", "listar", "--raiz", self.raiz)
        self.assertEqual((p.returncode, p.stderr), (1, ""))  # inventário parcial: a .git e as pastas puladas
        # SEM sort_keys: a ordem das chaves e o texto da saída são os de `main` (json.dumps sem `sort_keys`)
        self.igual_ao_ouro("linha_de_comando", p.stdout)

    @unittest.skipUnless(LINUX, MOTIVO_LINUX)
    @unittest.skipUnless(PODE_LIGAR, SEM_LIGACAO_AQUI)
    @unittest.skipUnless(os.path.isfile("/usr/bin/env"), SEM_ENV)
    def test_ouro_com_ligacoes_dentro_e_fora_sem_opcao(self):  # A05
        ARV.montar_com_ligacoes(self.raiz)
        self.assertEqual(ARV.claude_sob_codex(self.raiz), [])
        vivo = MOD.listar(self.raiz, conferir_puladas=True)  # exerce o ramo editado de `percorrer`, sem a opção
        self.igual_ao_ouro("com_ligacoes", ARV.como_json(vivo))

    def test_tetos_de_hoje_com_patch_continuam_valendo(self):  # A06
        ARV.montar_dos_tetos(self.raiz)
        # sem conferir_puladas: 6 entradas na raiz contra o teto de 5; a pasta de dentro nem é aberta
        with mock.patch.object(MOD, "TETO_ITENS", 5):
            res = MOD.listar(self.raiz)
        self.assertEqual(res["limites_atingidos"], ["itens"])
        self.assertFalse(res["completo"])
        self.assertIn({"caminho": ".", "motivo": "teto de 5 itens: a varredura parou aqui"}, res["nao_lidos"])
        self.assertEqual(res["tetos"]["itens"], 5)
        # com conferir_puladas: 4 entradas dentro de `node_modules` contra o teto próprio de 3
        with mock.patch.object(MOD, "TETO_ITENS_CONFERIDAS", 3):
            res = MOD.listar(self.raiz, conferir_puladas=True)
        self.assertEqual(res["limites_atingidos"], ["itens_conferidas"])
        self.assertFalse(res["completo"])
        self.assertEqual(res["nao_lidos"], [{
            "caminho": "node_modules/m",
            "motivo": "teto de 3 itens nas pastas conferidas: a varredura delas parou aqui"}])
        self.assertEqual(res["conferidas"]["itens"], 3)
        self.assertEqual(res["tetos"]["itens_conferidas"], 3)
        # os valores de hoje, sem patch: nenhum teto estoura
        res = MOD.listar(self.raiz, conferir_puladas=True)
        self.assertEqual((res["limites_atingidos"], res["completo"]), ([], True))


class TestOuroOrigem(unittest.TestCase):
    """A17: a pasta do ouro traz a origem e nenhum dado desta máquina (a liberação varre dados pessoais)."""

    ABSOLUTO = re.compile(r"(?<![\w.*\-}/])/[\w.\-]+(?:/[\w.\-]+)*")
    CLAUDE_SOB_CODEX = re.compile(r"\.codex/(?:[^\"\n]*/)?\.claude/", re.IGNORECASE)
    NOME_DO_OURO = re.compile(r"(?:" + "|".join(ARV.CASOS) + r")\.(?:windows|linux)\.(?:json|txt)")

    def arquivos(self) -> list:
        return sorted(p for p in OURO.rglob("*") if p.is_file() and "__pycache__" not in p.parts)

    def test_ouro_traz_origem_e_nenhum_caminho_da_maquina(self):  # A17
        arquivos = self.arquivos()
        nomes = [p.name for p in arquivos]
        self.assertEqual([p.parent for p in arquivos], [OURO] * len(arquivos), "o ouro não tem subpastas")
        self.assertIn("ORIGEM.txt", nomes)
        self.assertIn("arvores.py", nomes)
        self.assertEqual(sorted(n for n in nomes if n not in ("ORIGEM.txt", "arvores.py")),
                         sorted(n for n in nomes if self.NOME_DO_OURO.fullmatch(n)),
                         "só ORIGEM.txt, arvores.py e os arquivos de ouro")
        origem = (OURO / "ORIGEM.txt").read_bytes().decode("utf-8")
        self.assertIn("3e49dbb", origem)
        self.assertRegex(origem, r"(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])")
        self.assertIn("gerar-ouro-1713.py --cabeca", origem)
        proibidos = {"/mnt/": "caminho do Linux sobre o Windows", "/home/": "casa do Linux",
                     tempfile.gettempdir(): "pasta temporária desta máquina", getpass.getuser(): "o usuário"}
        for arquivo in arquivos:
            texto = arquivo.read_bytes().decode("utf-8")
            for fragmento, o_que in proibidos.items():
                with self.subTest(arquivo=arquivo.name, proibido=o_que):
                    self.assertTrue(fragmento)
                    self.assertNotIn(fragmento, texto)
            with self.subTest(arquivo=arquivo.name, proibido="letra de unidade"):
                self.assertIsNone(re.search(r"(?<![A-Za-z])[A-Za-z]:[\\/]", texto))
            with self.subTest(arquivo=arquivo.name, proibido="uma .claude debaixo de uma .codex (JULGAMENTO-V3, D1)"):
                self.assertIsNone(self.CLAUDE_SOB_CODEX.search(texto))
            if arquivo.name.endswith((".json", ".txt")) and arquivo.name != "ORIGEM.txt":
                for achado in self.ABSOLUTO.findall(texto):
                    with self.subTest(arquivo=arquivo.name, absoluto=achado):
                        self.assertTrue(any(achado == s or achado.startswith(s + "/") for s in MOD.SISTEMA),
                                        f"caminho absoluto fora de {{RAIZ}} e do sistema: {achado}")


class TestClaudeSobCodex(BaseProjetos):
    """Grupo X, passo 1b (JULGAMENTO-V3, D1): uma `.claude` debaixo de uma `.codex` é classificada pela `.claude`. Não
    precisa de ligação: roda no Windows e no Ubuntu."""

    @staticmethod
    def com_nome(nome: str) -> str:
        return f"---\nname: {nome}\n---\ncorpo\n"

    def test_x2_claude_sob_codex_entra_nas_negacoes(self):  # X01
        self.criar(".codex/x/.claude/skills/s/SKILL.md", self.com_nome("s"))
        self.criar(".codex/x/.claude/agents/a.md", self.com_nome("a"))
        self.criar("node_modules/p/.codex/y/.claude/agents/b.md", self.com_nome("b"))
        res = MOD.listar(self.raiz, conferir_puladas=True)
        self.assertEqual(self.caminhos(res, "skills"), [".codex/x/.claude/skills/s/SKILL.md"])
        self.assertEqual(self.caminhos(res, "agents"),
                         [".codex/x/.claude/agents/a.md", "node_modules/p/.codex/y/.claude/agents/b.md"])
        self.assertEqual(self.caminhos(res, "codex"), [])
        self.assertEqual(res["sugestoes"]["negar_skills"], ["s"])
        self.assertEqual(res["sugestoes"]["negacoes"], ["Skill(s)"])
        self.assertEqual(res["sugestoes"]["negar_agentes"], ["a", "b"])
        self.assertEqual(res["sugestoes"]["negacoes_agentes"], ["Agent(a)", "Agent(b)"])
        self.assertTrue(res["completo"])

    def test_x2_codex_sem_claude_segue_codex(self):  # X02
        casos = {
            (".codex", "skills", "s", "SKILL.md"): "codex",
            (".codex", "x", ".claude", "settings.json"): "codex",
            (".claude", "x", ".codex", "y.md"): "codex",
            (".CODEX", "config.toml"): "codex",
            (".codex", "x", ".claude", "commands", "c.md"): "commands",
            (".codex", "x", ".claude", "rules", "r.md"): "rules",
            (".claude", "agents", "x", ".codex", "y.md"): "agents",  # o sentido inverso: a `.claude` também manda
            (".claude", "skills", "s", ".codex", "SKILL.md"): "skills",
            (".claude", "skills", "s", ".codex", "outro.md"): "codex",
        }
        for partes, esperado in casos.items():
            with self.subTest(partes=partes):
                self.assertEqual(MOD.classificar(partes), esperado)


class TestOpcoesNovas(BaseProjetos):
    """Grupo A, passo 2: os parâmetros novos, só por nome, e as recusas de `_validar_opcoes` (parte 1, 8.1)."""

    INVALIDAS = (
        ("ligacoes_do_projeto sem conferir_puladas", {"ligacoes_do_projeto": True}),
        ("ligacoes_do_projeto com git_da_raiz_confiavel",
         {"ligacoes_do_projeto": True, "conferir_puladas": True, "git_da_raiz_confiavel": True}),
        ("tetos que não é dicionário", {"tetos": [("itens", 6)]}),
        ("tetos com chave fora das duas", {"tetos": {"profundidade": 6}}),
        ("teto True", {"tetos": {"itens": True}}),
        ("teto 0", {"tetos": {"itens": 0}}),
        ("teto -1", {"tetos": {"itens_conferidas": -1}}),
        ("teto em texto", {"tetos": {"itens": "6"}}),
        ("linhas 0", {"linhas": 0}),
        ("linhas 33", {"linhas": 33}),
        ("linhas True", {"linhas": True}),
        ("linhas em texto", {"linhas": "8"}),
    )

    def test_opcoes_invalidas_dao_value_error(self):  # A08
        for regra, kw in self.INVALIDAS:
            with self.subTest(regra=regra, funcao="listar"):
                with self.assertRaises(ValueError):
                    MOD.listar(self.raiz, **kw)
            with self.subTest(regra=regra, funcao="percorrer"):
                situacao = {"ligacoes": [], "nao_lidos": [], "limites": set()}
                with self.assertRaises(ValueError):
                    list(MOD.percorrer(self.raiz, situacao, **kw))  # gerador: a recusa vem no começo do percurso
        with self.subTest(regra="o parâmetro da rota B não existe"):
            with self.assertRaises(TypeError):
                MOD.listar(self.raiz, exclusoes_de_ligacoes=[])


class TestTetosComoParametro(BaseProjetos):
    """Grupo A, passo 2: os tetos como parâmetro e a contagem (parte 1, 7.1 a 7.3; parte 3, 3.4)."""

    def montar(self, fora: int, dentro: int = 0) -> None:
        """`fora` entradas na raiz (`node_modules` conta como uma, quando há `dentro`) e `dentro` arquivos nela."""
        for i in range(fora - (1 if dentro else 0)):
            self.criar(f"f{i:02d}.txt")
        for i in range(dentro):
            self.criar(f"node_modules/m{i:02d}.js")

    def test_tetos_vencem_a_constante_e_ausente_le_a_constante(self):  # A11
        self.montar(20, 20)
        res = MOD.listar(self.raiz, tetos={"itens": 6})
        self.assertEqual(res["limites_atingidos"], ["itens"])
        self.assertIn({"caminho": ".", "motivo": "teto de 6 itens: a varredura parou aqui"}, res["nao_lidos"])
        self.assertEqual(res["tetos"]["itens"], 6)
        res = MOD.listar(self.raiz, conferir_puladas=True, tetos={"itens_conferidas": 6})
        self.assertEqual(res["limites_atingidos"], ["itens_conferidas"])
        self.assertEqual((res["tetos"]["itens"], res["tetos"]["itens_conferidas"]), (MOD.TETO_ITENS, 6))
        for tetos in ({}, None):
            with self.subTest(tetos=tetos):
                res = MOD.listar(self.raiz, conferir_puladas=True, tetos=tetos)
                self.assertEqual((res["limites_atingidos"], res["completo"]), ([], True))
                self.assertEqual((res["tetos"]["itens"], res["tetos"]["itens_conferidas"]),
                                 (MOD.TETO_ITENS, MOD.TETO_ITENS_CONFERIDAS))
                # as constantes são lidas na hora da chamada, cada lado num patch (o corte de fora pode deixar
                # `node_modules` sem abrir)
                with mock.patch.object(MOD, "TETO_ITENS", 6):
                    res = MOD.listar(self.raiz, conferir_puladas=True, tetos=tetos)
                self.assertEqual(res["limites_atingidos"], ["itens"])
                self.assertEqual((res["tetos"]["itens"], res["tetos"]["itens_conferidas"]),
                                 (6, MOD.TETO_ITENS_CONFERIDAS))
                with mock.patch.object(MOD, "TETO_ITENS_CONFERIDAS", 5):
                    res = MOD.listar(self.raiz, conferir_puladas=True, tetos=tetos)
                self.assertEqual(res["limites_atingidos"], ["itens_conferidas"])
                self.assertEqual((res["tetos"]["itens"], res["tetos"]["itens_conferidas"]), (MOD.TETO_ITENS, 5))
        # itens_conferidas sem conferir_puladas: aceito e não usado
        res = MOD.listar(self.raiz, tetos={"itens_conferidas": 1})
        self.assertEqual(res["limites_atingidos"], [])
        self.assertNotIn("itens_conferidas", res["tetos"])
        self.assertEqual(res["contagem"], {"itens": 20})

    def test_contagem_itens_e_o_minimo_de_vistos_e_teto(self):  # A12
        self.montar(20)
        res = MOD.listar(self.raiz, tetos={"itens": 6})
        self.assertEqual(res["contagem"], {"itens": 6})  # `vistos` chega a 7: o mínimo corta
        situacao = {"ligacoes": [], "nao_lidos": [], "limites": set()}
        list(MOD.percorrer(self.raiz, situacao, tetos={"itens": 6}))
        self.assertEqual(situacao["contagem"], {"itens": 6})
        res = MOD.listar(self.raiz, tetos={"itens": 100})
        self.assertEqual(res["contagem"], {"itens": 20})
        self.assertNotIn("contagem", MOD.listar(self.raiz))
        self.assertNotIn("contagem", MOD.listar(self.raiz, conferir_puladas=True))

    def test_contagem_itens_conferidas_so_com_conferir_puladas(self):  # A13
        self.montar(3, 10)
        self.assertEqual(MOD.TETOS_DO_HOST, {"itens": 1_000_000, "itens_conferidas": 2_000_000})
        res = MOD.listar(self.raiz, conferir_puladas=True, tetos=dict(MOD.TETOS_DO_HOST))
        self.assertEqual(res["contagem"], {"itens": 3, "itens_conferidas": 10})
        self.assertEqual(res["conferidas"]["itens"], 10)
        res = MOD.listar(self.raiz, tetos=dict(MOD.TETOS_DO_HOST))
        self.assertEqual(res["contagem"], {"itens": 3})
        # no corte, a contagem de dentro é o teto
        res = MOD.listar(self.raiz, conferir_puladas=True, tetos={"itens_conferidas": 4})
        self.assertEqual(res["contagem"], {"itens": 3, "itens_conferidas": 4})

    def test_tetos_sem_conferir_puladas_nao_da_keyerror(self):  # A14
        self.montar(20)
        res = MOD.listar(self.raiz, tetos={"itens": 6})
        self.assertEqual(res["contagem"], {"itens": 6})
        self.assertNotIn("conferidas", res)
        self.assertFalse(res["completo"])

    def test_estouro_com_tetos_pequenos_igual_ao_de_hoje_com_constantes_patchadas(self):  # A15
        self.montar(30, 10)
        campos = ("limites_atingidos", "nao_lidos", "completo")
        for kw in ({}, {"conferir_puladas": True}):
            with self.subTest(**kw):
                com_parametro = MOD.listar(self.raiz, tetos={"itens": 6}, **kw)
                with mock.patch.object(MOD, "TETO_ITENS", 6):
                    com_patch = MOD.listar(self.raiz, **kw)
                self.assertEqual([com_parametro[c] for c in campos], [com_patch[c] for c in campos])
                self.assertIn({"caminho": ".", "motivo": "teto de 6 itens: a varredura parou aqui"},
                              com_parametro["nao_lidos"])
                self.assertFalse(com_parametro["completo"])
        com_parametro = MOD.listar(self.raiz, conferir_puladas=True, tetos={"itens_conferidas": 3})
        with mock.patch.object(MOD, "TETO_ITENS_CONFERIDAS", 3):
            com_patch = MOD.listar(self.raiz, conferir_puladas=True)
        self.assertEqual([com_parametro[c] for c in campos], [com_patch[c] for c in campos])
        self.assertEqual(com_parametro["nao_lidos"], [{
            "caminho": "node_modules",
            "motivo": "teto de 3 itens nas pastas conferidas: a varredura delas parou aqui"}])

    def test_res_tetos_traz_os_valores_usados(self):  # A16
        self.montar(3, 2)
        fixos = {"profundidade": MOD.TETO_PROFUNDIDADE, "bytes_por_arquivo": MOD.TETO_ARQUIVO,
                 "bytes_no_total": MOD.TETO_TOTAL}
        res = MOD.listar(self.raiz)
        self.assertEqual(res["tetos"], {"itens": MOD.TETO_ITENS, **fixos})
        self.assertEqual(list(res["tetos"]), ["itens", "profundidade", "bytes_por_arquivo", "bytes_no_total"])
        res = MOD.listar(self.raiz, conferir_puladas=True)
        self.assertEqual(res["tetos"], {"itens": MOD.TETO_ITENS, **fixos,
                                        "itens_conferidas": MOD.TETO_ITENS_CONFERIDAS})
        self.assertEqual(list(res["tetos"])[-1], "itens_conferidas")
        res = MOD.listar(self.raiz, tetos={"itens": 7})
        self.assertEqual(res["tetos"], {"itens": 7, **fixos})
        res = MOD.listar(self.raiz, conferir_puladas=True, tetos=dict(MOD.TETOS_DO_HOST))
        self.assertEqual(res["tetos"], {"itens": 1_000_000, **fixos, "itens_conferidas": 2_000_000})
        self.assertEqual(list(res)[-1], "contagem")  # a chave nova entra depois das de hoje


# ----------------------------------------------------------------------------------------------------------------------
# Grupo C, passo 4: a regra de ligação do projeto. A interface (A07, A09, A10), as 22 classes (parte 3, 3.5) e as formas
# do maior projeto em uso (3.6). As afirmações são as do catálogo; os textos dos motivos, letra por letra, os de
# `MOTIVOS` (parte 1, 3.1).
# ----------------------------------------------------------------------------------------------------------------------

# O texto exato de cada motivo, escrito aqui e não lido do módulo: o teste que compara o motivo com `MOTIVOS[...]`
# compararia o código com ele mesmo (T4). Se o texto de `MOTIVOS` mudar, estes testes caem de propósito.
MOTIVO = {
    "windows": "no Windows a ligação que a regra de dentro das pastas de ambiente não aceita segue lacuna",
    "sem_identidade": "sem a identidade da pasta do projeto e das pastas acima dela: a ligação segue lacuna",
    "instrucao": "o caminho dela é de instrução ou passa por .claude/.codex",
    "ligacao_em_zona": ("a ligação fica em data, tem o nome data ou projects, ou tem nome de pasta de ambiente com "
                        "outra caixa"),
    "caminho_mudou": "o caminho da ligação mudou durante o exame",
    "quebrada": "quebrada: o alvo, ou uma pasta do caminho dele, não existe",
    "ilegivel": "ligação ilegível",
    "saltos": "laço ou cadeia sem fim (mais de 40 saltos)",
    "passos": "cadeia longa demais",
    "fora": "o alvo, ou um salto da cadeia, fica fora do projeto (não examinado)",
    "alvo_acima": "o alvo fica fora da pasta do projeto",
    "salto_fora": "um salto da cadeia fica fora do projeto",
    "nome_do_disco": "o nome escrito na ligação não é o nome do disco",
    "pasta_grande": "pasta grande demais para conferir o nome",
    "sistema_nao_arquivo": "pasta ou outro tipo do sistema",
    "outro_tipo": "o alvo não é pasta nem arquivo comum",
    "laco": "o alvo é a própria pasta do projeto (laço)",
    "alvo_em_zona": ("o alvo fica em data ou sob uma pasta projects, ou numa pasta de ambiente que o caminho da "
                     "ligação não nomeia"),
}


def disco_distingue_caixa(pasta: Path) -> bool:
    """A sonda de caixa (3.1): cria `a` na pasta temporária do teste e consulta `A`. Nunca por variável de ambiente."""
    sonda = Path(tempfile.mkdtemp(prefix="sonda-de-caixa-", dir=pasta))
    try:
        (sonda / "a").write_text("x", encoding="utf-8")
        return not (sonda / "A").exists()
    finally:
        shutil.rmtree(sonda, ignore_errors=True)


def so_no_ubuntu(classe):
    """3.5: todo teste de classe e de forma é só do Ubuntu (`LINUX` e `PODE_LIGAR`)."""
    return unittest.skipUnless(LINUX, MOTIVO_LINUX)(unittest.skipUnless(PODE_LIGAR, SEM_LIGACAO_AQUI)(classe))


class BaseClasses(BaseProjetos):
    """A base das classes: chama a regra e confere, para cada ligação, a decisão e o texto exato do motivo (T4)."""

    def rodar(self, **kw) -> dict:
        res = self.listar_projeto(**kw)
        # 8.2: cada item de `ligacoes_nao_seguidas` tem o seu motivo, e só ele
        self.assertEqual(sorted(res["motivos_das_ligacoes"]), sorted(res["ligacoes_nao_seguidas"]))
        return res

    def aceita(self, res: dict, rel: str, alvo: str, tipo: str) -> None:
        self.assertIn({"caminho": rel, "alvo": alvo, "tipo": tipo}, res["ligacoes_aceitas"], rel)
        self.assertNotIn(rel, res["ligacoes_nao_seguidas"])
        self.assertNotIn(rel, res["motivos_das_ligacoes"])

    def lacuna(self, res: dict, rel: str, motivo: str) -> None:
        self.assertIn(rel, res["ligacoes_nao_seguidas"])
        self.assertEqual(res["motivos_das_ligacoes"].get(rel), MOTIVO[motivo], rel)
        self.assertNotIn(rel, [i["caminho"] for i in res["ligacoes_aceitas"]])

    def sem_aceitas(self, res: dict) -> None:
        self.assertEqual(res["ligacoes_aceitas"], [])


# ---------------------------------------------------------------------------------------------------------------------
# A07, A09 e A10 (parte 3, 3.3)
# ---------------------------------------------------------------------------------------------------------------------

@unittest.skipUnless(WINDOWS, MOTIVO_WINDOWS)
class TestInterfaceNoWindows(BaseProjetos):
    """A07: no Windows a opção não aceita nada. A junção não exige o modo de desenvolvedor: não usa `PODE_LIGAR`."""

    def juncao(self, rel: str, alvo: Path) -> None:
        import _winapi
        p = self.raiz / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        _winapi.CreateJunction(str(alvo), str(p))
        self.addCleanup(lambda: os.path.lexists(p) and os.rmdir(p))

    def test_no_windows_a_opcao_nao_aceita_nada(self):  # A07
        self.criar("lib/modulo.py")
        self.criar("pacotes/meu/index.js")
        self.criar("venv/Lib/site-packages/p/modulo.py")
        self.juncao("docs/atalho", self.raiz / "lib")                        # fora das pastas de ambiente
        self.juncao("node_modules/meu", self.raiz / "pacotes" / "meu")       # a regra de hoje não aceita
        self.juncao("venv/Lib64", self.raiz / "venv" / "Lib")                # a regra de hoje aceita
        res = self.listar_projeto()
        self.assertEqual(res["ligacoes_nao_seguidas"], ["docs/atalho", "node_modules/meu"])
        self.assertEqual(res["motivos_das_ligacoes"], {"docs/atalho": MOTIVO["windows"],
                                                       "node_modules/meu": MOTIVO["windows"]})
        self.assertEqual(res["ligacoes_aceitas"], [])
        self.assertEqual(res["conferidas"]["ligacoes"], 1)  # a de hoje segue contada à parte, não é da regra nova
        self.assertFalse(res["completo"])


class TestInterfaceLinhaDeComando(BaseProjetos):
    """A09: as três opções novas da linha de comando (parte 1, 8.8)."""

    def cli(self, *args):
        return rodar_script("instrucoes_aninhadas.py", "listar", "--raiz", self.raiz, *args)

    def test_linha_de_comando_ligacoes_sem_conferir_puladas_da_erro_2(self):  # A09
        sozinho = self.cli("--ligacoes-do-projeto")
        self.assertEqual(sozinho.returncode, 2)  # `ap.error`
        self.assertEqual(sozinho.stdout, "")
        self.assertNotEqual(sozinho.stderr, "")
        for junto in ("--conferir-puladas", "--como-o-host"):
            with self.subTest(junto=junto):
                p = self.cli("--ligacoes-do-projeto", junto)
                self.assertEqual((p.returncode, p.stderr), (0, ""))
                res = json.loads(p.stdout)
                self.assertEqual(res["ligacoes_aceitas"], [])
                self.assertEqual(res["motivos_das_ligacoes"], {})
        # o `ValueError` da chamada vira `{"erro": ...}` com código 2 (só alcançável com as opções novas)
        for argumentos in (("--linhas", "0"), ("--linhas", "33"), ("--conferir-puladas", "--linhas", "0")):
            with self.subTest(argumentos=argumentos):
                p = self.cli(*argumentos)
                self.assertEqual(p.returncode, 2)
                saida = json.loads(p.stdout)
                self.assertEqual(list(saida), ["erro"])
                self.assertIn("linhas", saida["erro"])


class TestInterfaceComoOHost(BaseOuro):
    """A10: sem opção nova a saída é a de hoje; `--como-o-host` é o que o preparo do host pede (P5)."""

    def test_linha_de_comando_sem_opcao_igual_e_como_o_host(self):  # A10
        self.montar_portatil()
        p = rodar_script("instrucoes_aninhadas.py", "listar", "--raiz", self.raiz)
        self.assertEqual((p.returncode, p.stderr), (1, ""))
        self.igual_ao_ouro("linha_de_comando", p.stdout)  # a saída de A04, sem `sort_keys`
        p = rodar_script("instrucoes_aninhadas.py", "listar", "--raiz", self.raiz, "--como-o-host")
        if os.name == "posix":  # no Ubuntu: as opções do host, a regra nova incluída
            vivo = MOD.listar(self.raiz, **MOD.opcoes_do_host(self.raiz))
            # 8.2 e a revisão do passo 2 (N2): as três chaves novas, nesta ordem, depois das de hoje
            self.assertEqual(list(vivo)[-3:], ["ligacoes_aceitas", "motivos_das_ligacoes", "contagem"])
            self.assertEqual(list(json.loads(p.stdout))[-3:], ["ligacoes_aceitas", "motivos_das_ligacoes", "contagem"])
        else:  # no Windows: igual ao preparo do Windows (P5)
            vivo = MOD.listar(self.raiz, ler_git_da_raiz=True, conferir_puladas=True)
            for chave in ("ligacoes_aceitas", "motivos_das_ligacoes", "contagem"):
                self.assertNotIn(chave, vivo)
        esperado = json.dumps(vivo, ensure_ascii=False, indent=1) + "\n"  # o texto de `main`, sem `sort_keys`
        self.assertEqual(ARV.normalizar(p.stdout, self.raiz), ARV.normalizar(esperado, self.raiz))
        limpo = vivo["completo"] and not vivo["nomes_fora_do_padrao"] and not vivo["agentes_fora_do_padrao"]
        codigo = 0 if limpo else 1
        self.assertEqual((p.returncode, p.stderr), (codigo, ""))


# ---------------------------------------------------------------------------------------------------------------------
# As classes de ligação (parte 3, 3.5): 17 testes de classe. A raiz é `<tmp>/fundacao/projects/p`; cada alvo é criado de
# verdade, com a caixa escrita; onde a tabela escreve um alvo relativo (`..`, `../x`), a ligação fica numa pasta de um
# nível dentro do projeto (`ligas/`), de modo que `..` é a raiz do projeto.
# ---------------------------------------------------------------------------------------------------------------------

@so_no_ubuntu
class TestClassesDeLigacao(BaseClasses):

    def test_classe_01_arquivo_do_projeto_e_aceito(self):
        self.criar("docs/guia.md")
        self.criar("node_modules/typescript/bin/tsc", "#!/bin/sh\n")
        self.ligar("docs/copia.md", "guia.md")
        self.ligar("ferramentas/tsc", "../node_modules/typescript/bin/tsc")
        res = self.rodar()
        self.assertEqual(res["ligacoes_aceitas"], [
            {"caminho": "docs/copia.md", "alvo": "docs/guia.md", "tipo": "arquivo"},
            {"caminho": "ferramentas/tsc", "alvo": "node_modules/typescript/bin/tsc", "tipo": "arquivo"}])
        self.assertEqual(res["ligacoes_nao_seguidas"], [])
        self.assertTrue(res["completo"], res)

    def test_classe_02_pasta_comum_aceita_e_o_que_ha_atras_aparece_uma_vez(self):
        self.criar("lib/.claude/agents/x.md", ARV.AGENTE_MD.format("x"))
        self.criar("src/.claude/agents/y.md", ARV.AGENTE_MD.format("y"))
        self.ligar("src/atalho", "../lib", pasta=True)
        # o caso X1: `.claude` debaixo de `.codex` (JULGAMENTO-V3, D1; parte 1, 4.3 item 5)
        self.criar(".codex/plugins/p/.claude/skills/s/SKILL.md", ARV.SKILL_MD.format("s"))
        self.ligar("tools/cx", "../.codex/plugins", pasta=True)
        res = self.rodar()
        self.aceita(res, "src/atalho", "lib", "pasta")
        self.aceita(res, "tools/cx", ".codex/plugins", "pasta")
        # o agente de `lib/.claude/agents` aparece uma vez, pelo caminho real, não pelo atalho
        self.assertEqual(self.caminhos(res, "agents"), ["lib/.claude/agents/x.md", "src/.claude/agents/y.md"])
        # a skill atrás de `tools/cx` aparece uma vez, pelo caminho real, como skill (não como `codex`), e é negada
        self.assertEqual(self.caminhos(res, "skills"), [".codex/plugins/p/.claude/skills/s/SKILL.md"])
        self.assertEqual(self.caminhos(res, "codex"), [])
        self.assertEqual(res["sugestoes"]["negar_skills"], ["s"])
        self.assertEqual(res["sugestoes"]["negar_agentes"], ["x", "y"])
        self.assertEqual(res["ligacoes_nao_seguidas"], [])
        self.assertTrue(res["completo"], res)

    def test_classe_03_pasta_em_ambiente_alcancada_de_fora_segue_lacuna(self):
        for rel in ("node_modules/x", "Venv/x", "sub/.git/y"):  # todos os alvos existem (T4)
            self.criar(f"{rel}/f.txt")
        self.ligar("ligas/a", "../node_modules/x", pasta=True)
        self.ligar("ligas/b", "../Venv/x", pasta=True)  # criado com a caixa `Venv`
        self.ligar("ligas/c", "../sub/.git/y", pasta=True)
        res = self.rodar()
        for rel in ("ligas/a", "ligas/b", "ligas/c"):
            with self.subTest(ligacao=rel):
                self.lacuna(res, rel, "alvo_em_zona")
                self.assertNotEqual(res["motivos_das_ligacoes"][rel], MOTIVO["quebrada"])  # T4
        self.sem_aceitas(res)
        self.assertFalse(res["completo"])

    def test_classe_04_pasta_em_data_alcancada_de_fora_segue_lacuna(self):
        for rel in ("data/caso", "DATA/caso", "x/projects/y/data/z"):  # `x/projects/y` nasce com o último
            self.criar(f"{rel}/f.txt")
        self.ligar("ligas/d1", "../data/caso", pasta=True)
        self.ligar("ligas/d2", "../DATA/caso", pasta=True)  # criado com a caixa `DATA`
        self.ligar("ligas/d3", "../x/projects/y/data/z", pasta=True)
        self.ligar("ligas/d4", "../x/projects/y", pasta=True)  # a ponta: termina em `projects/<x>`
        self.ligar("node_modules/d", "../data/caso", pasta=True)  # na família I
        res = self.rodar()
        for rel in ("ligas/d1", "ligas/d2", "ligas/d3", "ligas/d4", "node_modules/d"):
            with self.subTest(ligacao=rel):
                self.lacuna(res, rel, "alvo_em_zona")
        self.sem_aceitas(res)
        self.assertFalse(res["completo"])

    def test_classe_05_ligacao_de_dentro_de_data_segue_lacuna(self):
        self.criar("src/f.txt")
        self.ligar("data/x/l", "../../src", pasta=True)
        self.ligar("data/x/node_modules/l", "../../../src", pasta=True)
        res = self.rodar()
        self.lacuna(res, "data/x/l", "ligacao_em_zona")
        self.lacuna(res, "data/x/node_modules/l", "ligacao_em_zona")
        self.sem_aceitas(res)
        self.assertFalse(res["completo"])

    def test_classe_06_de_dentro_do_ambiente_com_a_opcao(self):
        # a árvore de test_instrucoes_aninhadas_1713.py:466-477
        self.criar("pacotes/meu/index.js")
        self.criar("data/origem/CLAUDE.md", "instrução de dado")
        self.criar("notas.txt")
        self.ligar("node_modules/meu", "../pacotes/meu", pasta=True)
        self.ligar("node_modules/dados", "../data/origem", pasta=True)
        self.ligar("dados/repo/.git/atalho", "../../../pacotes", pasta=True)
        self.ligar("venv/notas", "../notas.txt")
        res = self.rodar()
        self.assertEqual(res["ligacoes_aceitas"], [
            {"caminho": "dados/repo/.git/atalho", "alvo": "pacotes", "tipo": "pasta"},
            {"caminho": "node_modules/meu", "alvo": "pacotes/meu", "tipo": "pasta"},
            {"caminho": "venv/notas", "alvo": "notas.txt", "tipo": "arquivo"}])
        self.assertEqual(res["ligacoes_nao_seguidas"], ["node_modules/dados"])
        self.lacuna(res, "node_modules/dados", "alvo_em_zona")
        self.assertFalse(res["completo"])
        # sem a opção, o resultado é o de hoje: as quatro são lacuna
        antes = MOD.listar(self.raiz, conferir_puladas=True)
        self.assertEqual(sorted(antes["ligacoes_nao_seguidas"]),
                         ["dados/repo/.git/atalho", "node_modules/dados", "node_modules/meu", "venv/notas"])
        self.assertEqual(antes["conferidas"]["ligacoes"], 0)
        self.assertNotIn("ligacoes_aceitas", antes)
        self.assertNotIn("motivos_das_ligacoes", antes)

    def test_classe_07_alvo_pasta_do_projeto_segue_lacuna(self):
        self.criar("sub/f.txt")
        self.ligar("sub/l", "..", pasta=True)                     # a pasta do projeto
        self.ligar("m", str(self.raiz), pasta=True)               # na raiz do projeto, pelo caminho absoluto
        self.ligar("node_modules/r", "..", pasta=True)            # família I; `node_modules` fica na raiz
        res = self.rodar()
        for rel in ("sub/l", "m", "node_modules/r"):
            with self.subTest(ligacao=rel):
                self.lacuna(res, rel, "laco")
        self.sem_aceitas(res)
        self.assertFalse(res["completo"])

    def test_classe_08_laco_para_pasta_mae_abaixo_do_projeto_e_aceito(self):
        self.criar("venv/lib/m.py")
        self.ligar("src/a/volta", "..", pasta=True)               # alvo `src`
        self.ligar("venv/volta", ".", pasta=True)                 # segue aceita pela regra de hoje
        insensivel = not disco_distingue_caixa(self.base)         # a grafia `SRC` só vale onde o disco não distingue
        if insensivel:
            self.ligar("src/a/b/volta", "../../../SRC", pasta=True)
        res = self.rodar()
        self.aceita(res, "src/a/volta", "src", "pasta")
        if insensivel:
            self.aceita(res, "src/a/b/volta", "src", "pasta")    # com o nome do disco
        # `venv/volta` é da regra de hoje: contada em `conferidas`, nem aceita pela nova nem lacuna
        self.assertEqual(res["conferidas"]["ligacoes"], 1)
        self.assertNotIn("venv/volta", [i["caminho"] for i in res["ligacoes_aceitas"]])
        self.assertEqual(res["ligacoes_nao_seguidas"], [])
        self.assertTrue(res["completo"], res)

    @unittest.skipUnless(os.path.isfile("/usr/bin/env"), SEM_ENV)
    def test_classe_09_arquivo_do_sistema_fora_do_ambiente_e_aceito(self):
        self.ligar("bin/env", "/usr/bin/env")
        res = self.rodar()
        self.aceita(res, "bin/env", "(sistema)", "arquivo")
        self.assertEqual(res["ligacoes_nao_seguidas"], [])
        self.assertTrue(res["completo"], res)

    def test_classe_10_pasta_do_sistema_segue_lacuna(self):
        self.ligar("l", "/usr/bin", pasta=True)
        res = self.rodar()
        self.lacuna(res, "l", "sistema_nao_arquivo")
        self.sem_aceitas(res)
        self.assertFalse(res["completo"])

    def test_classe_11_casa_do_usuario_segue_lacuna_e_nao_e_tocada(self):
        (self.casa / "x").write_text("x", encoding="utf-8")
        self.ligar("l", str(self.casa / "x"))
        with Espiao() as espiao:
            res = self.rodar()
        self.lacuna(res, "l", "fora")
        self.sem_aceitas(res)
        self.assertTrue(espiao.sob(self.raiz), "controle: o espião registrou chamadas no projeto")
        self.assertEqual(espiao.sob(self.casa), [])

    def test_classe_12_outro_projeto_state_e_fundacao_seguem_lacuna(self):
        self.vizinho.mkdir()  # `q-2` só aqui; `Q-2` NÃO é criado (só no teste de disco que distingue a caixa)
        for pasta in (self.outro, self.vizinho, self.estado):
            (pasta / "x.md").write_text("x", encoding="utf-8")
        (self.fundacao / "leia.md").write_text("x", encoding="utf-8")
        self.ligar("ligas/outro", "../../q", pasta=True)
        self.ligar("ligas/vizinho", "../../q-2/x.md")
        self.ligar("ligas/estado", "../../../state/x.md")
        self.ligar("ligas/fundacao", str(self.fundacao / "leia.md"))
        self.ligar("ligas/acima", "../..", pasta=True)                # `projects`: uma pasta acima do projeto
        self.ligar("ligas/acima_da_fundacao", "../../..", pasta=True)  # a raiz da fundação
        with Espiao() as espiao:
            res = self.rodar()
        for rel in ("ligas/outro", "ligas/vizinho", "ligas/estado", "ligas/fundacao"):
            with self.subTest(ligacao=rel):
                self.lacuna(res, rel, "fora")
        for rel in ("ligas/acima", "ligas/acima_da_fundacao"):
            with self.subTest(ligacao=rel):
                self.lacuna(res, rel, "alvo_acima")
        self.sem_aceitas(res)
        self.assertTrue(espiao.sob(self.raiz), "controle: o espião registrou chamadas no projeto")
        for vizinho in (self.outro, self.vizinho, self.estado):  # S3: nenhum lstat em `q`, em `q-2` nem em `state`
            with self.subTest(vizinho=vizinho.name):
                self.assertEqual(espiao.sob(vizinho), [])

    def test_classe_13_outro_disco_nao_e_tocado(self):
        self.ligar("l", "/mnt/zz/x")
        with Espiao() as espiao:
            res = self.rodar()
        self.lacuna(res, "l", "fora")
        self.sem_aceitas(res)
        self.assertTrue(espiao.sob(self.raiz), "controle: o espião registrou chamadas no projeto")
        self.assertEqual(espiao.sob("/mnt/zz"), [])

    def test_classe_14_quebrada_laco_cadeia_longa_e_fifo_seguem_lacuna(self):
        self.criar("docs/arq.md")
        self.criar("docs/guia.md")
        self.ligar("ligas/sumiu", "../docs/guia.md")
        os.unlink(self.raiz / "docs" / "guia.md")                        # o alvo some
        self.ligar("ligas/pasta_falta", "../docs/falta/x")               # uma pasta do caminho do alvo não existe
        for nome, texto in (("barra", "../docs/arq.md/"), ("ponto", "../docs/arq.md/."),   # A3: depois de um arquivo,
                            ("dentro", "../docs/arq.md/x"), ("sobe", "../docs/arq.md/.."),  # qualquer componente é
                            ("meio", "../docs/arq.md/x/y")):                                # ENOTDIR no núcleo
            self.ligar(f"ligas/{nome}", texto)
        self.ligar("ligas/la", "lb")                                     # laço de dois
        self.ligar("ligas/lb", "la")
        for i in range(41):                                              # cadeia de 41 saltos: c00 a c40
            self.ligar(f"cadeia/c{i:02d}", f"c{i + 1:02d}" if i < 40 else "fim.txt")
        self.criar("cadeia/fim.txt")
        for i in range(3):                                               # cadeia de 3 saltos dentro do projeto
            self.ligar(f"curta/m{i}", f"m{i + 1}" if i < 2 else "fim.txt")
        self.criar("curta/fim.txt")
        os.mkfifo(self.raiz / "docs" / "fifo")
        self.ligar("ligas/fifo", "../docs/fifo")
        self.ligar("ligas/longa", "/".join(["."] * 25 + ["..", "docs", "arq.md"]))  # 28 componentes
        self.ligar("ligas/ilegivel", "../docs/arq.md")
        self.ligar("troca/l", "../docs/arq.md")
        res = self.rodar()
        for rel in ("ligas/sumiu", "ligas/pasta_falta", "ligas/barra", "ligas/ponto", "ligas/dentro", "ligas/sobe",
                    "ligas/meio"):
            with self.subTest(ligacao=rel):
                self.lacuna(res, rel, "quebrada")
        for rel in ("ligas/la", "ligas/lb", "cadeia/c00"):
            with self.subTest(ligacao=rel):
                self.lacuna(res, rel, "saltos")
        with self.subTest(ligacao="o limite exato: 40 saltos ainda é aceito"):
            self.aceita(res, "cadeia/c01", "cadeia/fim.txt", "arquivo")
        with self.subTest(ligacao="cadeia de 3 saltos"):
            self.aceita(res, "curta/m0", "curta/fim.txt", "arquivo")
        with self.subTest(ligacao="FIFO"):
            self.lacuna(res, "ligas/fifo", "outro_tipo")
        with self.subTest(ligacao="sem o limite patchado a cadeia longa é aceita"):
            self.aceita(res, "ligas/longa", "docs/arq.md", "arquivo")
        self.assertFalse(res["completo"])
        with self.subTest(erro="cadeia longa demais"):  # o limite de 4096 passos, patchado para 20
            with mock.patch.object(MOD, "LIMITE_DE_PASSOS", 20):
                res = self.rodar()
            self.lacuna(res, "ligas/longa", "passos")
        with self.subTest(erro="ligação ilegível"):
            real = os.readlink

            def readlink_com_erro(caminho, *args, **kw):
                if os.fspath(caminho) == str(self.raiz / "ligas" / "ilegivel"):
                    raise OSError(errno.EIO, "Input/output error")
                return real(caminho, *args, **kw)

            with mock.patch.object(os, "readlink", readlink_com_erro):
                res = self.rodar()
            self.lacuna(res, "ligas/ilegivel", "ilegivel")
        with self.subTest(erro="o caminho da ligação mudou"):  # a pasta `troca` vira ligação entre o exame e o uso
            real = os.lstat
            pasta, como_ligacao = str(self.raiz / "troca"), self.raiz / "troca" / "l"

            def lstat_trocado(caminho, *args, **kw):
                if kw.get("dir_fd") is None and os.fspath(caminho) == pasta:
                    return real(como_ligacao)  # o lstat de uma ligação: a pasta deixou de ser pasta
                return real(caminho, *args, **kw)

            with mock.patch.object(os, "lstat", lstat_trocado):
                res = self.rodar()
            self.lacuna(res, "troca/l", "caminho_mudou")

    def test_classe_15_nome_de_instrucao_claude_e_codex_seguem_lacuna_com_a_opcao(self):
        self.criar("texto.txt", "vira instrução pelo nome da ligação")
        self.criar("servidores.json", "{}")
        self.criar("coisas/skills/s/SKILL.md", ARV.SKILL_MD.format("s"))  # sob a ligação `.claude`, viraria skill
        self.ligar("CLAUDE.md", "texto.txt")
        self.ligar("AGENTS.md", "texto.txt")
        self.ligar(".mcp.json", "servidores.json")
        self.ligar(".claude/l", "../texto.txt")                        # ligação em `.claude/`
        self.ligar(".codex/l", "../texto.txt")                         # ligação em `.codex/`
        self.ligar("p/.claude", "../coisas", pasta=True)               # ligação chamada `.claude`
        self.ligar("q/.claude/skills", "../../coisas/skills", pasta=True)  # ligação para dentro de `.claude`
        self.ligar(".claude/node_modules/l", "../../texto.txt")
        res = self.rodar()
        for rel in ("CLAUDE.md", "AGENTS.md", ".mcp.json", ".claude/l", ".codex/l", "p/.claude", "q/.claude/skills",
                    ".claude/node_modules/l"):
            with self.subTest(ligacao=rel):
                self.lacuna(res, rel, "instrucao")
        self.sem_aceitas(res)
        self.assertEqual(self.caminhos(res, "skills"), [])  # o caminho real não é de skill; o da ligação seria
        self.assertFalse(res["completo"])

    def test_classe_17_cadeia_com_salto_fora_segue_lacuna(self):
        self.criar("docs/guia.md")
        os.symlink(self.raiz / "docs" / "guia.md", self.casa / "salto")   # o salto do meio vai à casa e volta
        self.ligar("ligas/c1", str(self.casa / "salto"))
        # a cadeia que passa por /usr/lib e volta ao projeto: o `..` sobe pelo caminho já resolvido
        self.ligar("ligas/c2", "/usr/lib/../.." + str(self.raiz / "docs" / "guia.md"))
        with Espiao() as espiao:
            res = self.rodar()
        self.lacuna(res, "ligas/c1", "fora")
        self.lacuna(res, "ligas/c2", "salto_fora")
        self.sem_aceitas(res)
        self.assertTrue(espiao.sob(self.raiz), "controle: o espião registrou chamadas no projeto")
        self.assertEqual(espiao.sob(self.casa), [])  # o espião não vê o salto

    def test_classe_18_ligacao_com_nome_de_zona_segue_lacuna(self):
        self.criar("b/f.txt")
        self.criar("x/Venv/f.txt")
        nomes = ("Node_Modules", "VENV", ".Git", "data", "projects")
        esperadas = []
        for nome in nomes:
            for pasta, alvo in (("a", "../b"), ("a/n2", "../../b")):  # em dois níveis
                self.ligar(f"{pasta}/{nome}", alvo, pasta=True)
                esperadas.append(f"{pasta}/{nome}")
        self.ligar("x/Venv/l", "../../b", pasta=True)
        esperadas.append("x/Venv/l")
        res = self.rodar()
        for rel in esperadas:
            with self.subTest(ligacao=rel):
                self.lacuna(res, rel, "ligacao_em_zona")
        self.sem_aceitas(res)
        self.assertFalse(res["completo"])


# ---------------------------------------------------------------------------------------------------------------------
# A classe 16 (parte 3, 3.5): o alvo escrito com outra caixa ou com outro nome. A costura `_consultar_pasta` é trocada
# nos que dizem "dublê", para valerem em qualquer disco (N2).
# ---------------------------------------------------------------------------------------------------------------------

@so_no_ubuntu
class TestClassesDaCaixaEDoNome(BaseClasses):

    def test_s1_nome_curto_simulado_e_lacuna(self):  # D1
        self.criar("src/f.txt")
        self.ligar("ligas/l", "../SRC~1", pasta=True)
        real = MOD._consultar_pasta

        def com_nome_curto(pasta, ident, nome, ids):
            if nome == "SRC~1":  # o disco simulado resolve o nome curto para a pasta `src`, que ele lista como `src`
                nomes, exames = real(pasta, ident, "src", ids)
                return nomes, {"SRC~1": exames["src"]}
            return real(pasta, ident, nome, ids)

        with mock.patch.object(MOD, "_consultar_pasta", com_nome_curto):
            res = self.rodar()
        self.lacuna(res, "ligas/l", "nome_do_disco")
        self.sem_aceitas(res)
        self.assertFalse(res["completo"])

    def test_s1_caixa_trocada_onde_o_disco_distingue_e_quebrada(self):  # D2
        if not disco_distingue_caixa(self.base):
            self.skipTest(SO_CAIXA_SENSIVEL)
        self.criar("src/f.txt")
        self.vizinho.mkdir()                                  # `q-2` e `Q-2` lado a lado, só aqui, depois da sonda
        maiusculo = self.fundacao / "projects" / "Q-2"
        maiusculo.mkdir()
        (maiusculo / "x").write_text("x", encoding="utf-8")
        self.ligar("ligas/l", "../SRC", pasta=True)           # a pasta `SRC` não existe: só `src`
        self.ligar("ligas/q2", "../../Q-2/x")
        with Espiao() as espiao:
            res = self.rodar()
        self.lacuna(res, "ligas/l", "quebrada")
        self.lacuna(res, "ligas/q2", "fora")
        self.sem_aceitas(res)
        self.assertTrue(espiao.sob(self.raiz), "controle: o espião registrou chamadas no projeto")
        for pasta in (self.vizinho, maiusculo):               # S3 e S4: nenhum lstat em `q-2` nem em `Q-2`
            with self.subTest(pasta=pasta.name):
                self.assertEqual(espiao.sob(pasta), [])

    def test_s1_caixa_trocada_com_a_mesma_identidade_e_aceita_com_o_nome_do_disco(self):  # D3
        self.criar("src/f.txt")
        self.ligar("ligas/l", "../SRC", pasta=True)
        real = os.lstat

        def disco_que_nao_distingue(caminho, *args, dir_fd=None, **kw):
            if dir_fd is not None and caminho == "SRC":  # N4: o exame pela pasta aberta dá a mesma identidade de `src`
                return real("src", *args, dir_fd=dir_fd, **kw)
            return real(caminho, *args, dir_fd=dir_fd, **kw)

        with mock.patch.object(os, "lstat", disco_que_nao_distingue):
            res = self.rodar()
        self.aceita(res, "ligas/l", "src", "pasta")  # o `alvo` traz o nome do disco, não o escrito
        self.assertEqual(res["ligacoes_nao_seguidas"], [])
        self.assertTrue(res["completo"], res)
        # N5: a grafia escrita tem a mesma forma de `src`, mas o exame dela dá OUTRA identidade (a de `outra`): lacuna
        self.criar("outra/f.txt")

        def disco_com_outra_identidade(caminho, *args, dir_fd=None, **kw):
            if dir_fd is not None and caminho == "SRC":
                return real("outra", *args, dir_fd=dir_fd, **kw)
            return real(caminho, *args, dir_fd=dir_fd, **kw)

        with self.subTest(identidade="outra"):
            with mock.patch.object(os, "lstat", disco_com_outra_identidade):
                res = self.rodar()
            self.lacuna(res, "ligas/l", "nome_do_disco")
            self.sem_aceitas(res)
            self.assertFalse(res["completo"])

    def test_s1_caixa_trocada_onde_o_disco_nao_distingue(self):  # D4: a prova extra, com o disco de verdade
        if disco_distingue_caixa(self.base):
            self.skipTest(SO_CAIXA_INSENSIVEL)
        self.criar("src/f.txt")
        self.ligar("ligas/l", "../SRC", pasta=True)
        res = self.rodar()
        self.aceita(res, "ligas/l", "src", "pasta")
        self.assertTrue(res["completo"], res)

    def test_s4_caixa_so_pela_identidade_nivel_a_nivel(self):  # D5
        ids = MOD._identidades(str(self.raiz))
        self.assertIsNotNone(ids)
        raiz = ids["raiz"]
        n = len(raiz)
        self.assertEqual(raiz[n - 2:], ("projects", "p"))
        cand = raiz[:n - 2] + ("PROJECTS", "p", "src")        # `<tmp>/fundacao/PROJECTS/p/src`: a caixa trocada
        real = os.lstat
        nivel_projects = "/" + "/".join(cand[1:n - 1])               # `<tmp>/fundacao/PROJECTS`
        nivel_p = "/" + "/".join(cand[1:n])                   # `<tmp>/fundacao/PROJECTS/p`
        verdadeiros = {nivel_projects: self.raiz.parent, nivel_p: self.raiz}

        def com_caixa_trocada(identidades, pedidos):
            def falso(caminho, *args, **kw):
                pedidos.append(os.fspath(caminho))
                if os.fspath(caminho) in identidades:         # o disco simulado devolve o lstat de outra pasta
                    return real(identidades[os.fspath(caminho)])
                return real(caminho, *args, **kw)
            return falso

        # a mesma identidade em todos os níveis: `projeto`, com o texto canônico
        pedidos = []
        with mock.patch.object(os, "lstat", com_caixa_trocada(verdadeiros, pedidos)):
            canonico, lugar = MOD._lugar(cand, ids)
        self.assertEqual((lugar, canonico), ("projeto", raiz + ("src",)))
        self.assertEqual(pedidos, [nivel_projects, nivel_p])  # só os níveis diferentes, nenhum fora dos prefixos
        # uma identidade diferente no último nível: lugar fora
        pedidos = []
        with mock.patch.object(os, "lstat", com_caixa_trocada({**verdadeiros, nivel_p: self.outro}, pedidos)):
            self.assertEqual(MOD._lugar(cand, ids), (cand, None))
        self.assertEqual(pedidos, [nivel_projects, nivel_p])
        # uma identidade diferente no primeiro nível diferente: lugar fora, sem examinar o nível de baixo
        pedidos = []
        with mock.patch.object(os, "lstat", com_caixa_trocada({**verdadeiros, nivel_projects: self.outro}, pedidos)):
            self.assertEqual(MOD._lugar(cand, ids), (cand, None))
        self.assertEqual(pedidos, [nivel_projects])


# ---------------------------------------------------------------------------------------------------------------------
# As formas do maior projeto em uso (parte 3, 3.6; parte 1, 4.9): uma prova positiva e uma negativa por forma, e o teste
# que monta as formas juntas. Raiz em `<tmp>/fundacao/projects/p`, alvo criado de verdade.
# ---------------------------------------------------------------------------------------------------------------------

@so_no_ubuntu
class TestFormasDoMaiorProjeto(BaseClasses):

    def test_v3_nome_node_modules_para_node_modules_real_e_aceita(self):
        self.criar("b/node_modules/pkg/CLAUDE.md", "instrução do pacote")
        self.ligar("a/node_modules", "../b/node_modules", pasta=True)
        res = self.rodar()
        self.aceita(res, "a/node_modules", "b/node_modules", "pasta")  # família I
        self.assertEqual(self.caminhos(res, "instrucoes"), ["b/node_modules/pkg/CLAUDE.md"])  # uma vez, pelo real
        self.assertTrue(res["completo"], res)

    def test_v3_nome_node_modules_para_fora_do_projeto_e_lacuna(self):
        fora = self.base / "fora" / "node_modules"
        fora.mkdir(parents=True)
        (fora / "CLAUDE.md").write_text("instrução de fora", encoding="utf-8")
        self.ligar("a/node_modules", str(fora), pasta=True)
        with Espiao() as espiao:
            res = self.rodar()
        self.lacuna(res, "a/node_modules", "fora")
        self.sem_aceitas(res)
        self.assertEqual(self.caminhos(res, "instrucoes"), [])
        self.assertTrue(espiao.sob(self.raiz), "controle: o espião registrou chamadas no projeto")
        self.assertEqual(espiao.sob(self.base / "fora"), [])  # sem exame do alvo

    def test_v3_de_dentro_de_node_modules_para_pasta_comum_e_aceita(self):
        self.criar("apps/y/f.txt")
        self.ligar("x/node_modules/y", "../../apps/y", pasta=True)
        res = self.rodar()
        self.aceita(res, "x/node_modules/y", "apps/y", "pasta")
        self.assertTrue(res["completo"], res)

    def test_v3_de_dentro_de_node_modules_para_data_e_lacuna(self):
        self.criar("data/caso/f.txt")
        self.ligar("x/node_modules/d", "../../data/caso", pasta=True)
        res = self.rodar()
        self.lacuna(res, "x/node_modules/d", "alvo_em_zona")
        self.sem_aceitas(res)
        self.assertFalse(res["completo"])

    def test_v3_laco_para_a_pasta_do_projeto_e_lacuna(self):
        self.criar("src/a/f.txt")
        self.ligar("src/a/volta", "../..", pasta=True)
        self.ligar("src/a/volta_absoluta", str(self.raiz), pasta=True)
        res = self.rodar()
        self.lacuna(res, "src/a/volta", "laco")
        self.lacuna(res, "src/a/volta_absoluta", "laco")
        self.sem_aceitas(res)
        self.assertFalse(res["completo"])

    def test_v3_nome_Node_Modules_e_lacuna(self):
        self.criar("b/node_modules/pkg/f.txt")
        self.ligar("a/Node_Modules", "../b/node_modules", pasta=True)
        res = self.rodar()
        self.lacuna(res, "a/Node_Modules", "ligacao_em_zona")  # a outra caixa não é coberta pelo padrão do perfil
        self.sem_aceitas(res)
        self.assertFalse(res["completo"])

    def test_v3_classe_3_pura_e_lacuna_com_o_conselho(self):
        self.criar("node_modules/x/f.txt")
        self.ligar("tools/n", "../node_modules/x", pasta=True)
        res = self.rodar()
        # o conselho (`ACOES_POR_CAUSA["ligacao"]`) é do host e é provado em H08 e H12 (parte 3, 3.10)
        self.lacuna(res, "tools/n", "alvo_em_zona")
        self.sem_aceitas(res)
        self.assertFalse(res["completo"])

    def test_v3_pasta_de_outra_parte_e_aceita_e_para_ambiente_e_lacuna(self):
        self.criar("src/lib/f.txt")
        self.criar("node_modules/m/f.js")
        self.ligar("src/lib64", "lib", pasta=True)
        self.ligar("src/x/y/lib64", "../../lib", pasta=True)  # profundidade diferente: não entra na regra
        self.ligar("src/m", "../node_modules/m", pasta=True)
        res = self.rodar()
        self.aceita(res, "src/lib64", "src/lib", "pasta")
        self.aceita(res, "src/x/y/lib64", "src/lib", "pasta")
        self.lacuna(res, "src/m", "alvo_em_zona")
        self.assertEqual(res["ligacoes_nao_seguidas"], ["src/m"])
        self.assertFalse(res["completo"])

    def test_v3_arquivo_do_projeto_em_ambiente_e_aceito_e_de_fora_e_lacuna(self):
        self.criar("node/lib/node_modules/npm/bin/npm-cli.js", "#!/bin/sh\n")
        fora = self.base / "fora"
        fora.mkdir()
        (fora / "x").write_text("de fora", encoding="utf-8")
        self.ligar("node/bin/npm", "../lib/node_modules/npm/bin/npm-cli.js")
        self.ligar("node/bin/x", str(fora / "x"))
        res = self.rodar()
        self.aceita(res, "node/bin/npm", "node/lib/node_modules/npm/bin/npm-cli.js", "arquivo")
        self.lacuna(res, "node/bin/x", "fora")
        self.assertEqual(res["ligacoes_nao_seguidas"], ["node/bin/x"])
        self.assertFalse(res["completo"])

    def test_v3_formas_do_maior_projeto_juntas_dao_inventario_completo(self):
        # as cinco formas de 4.9 da parte 1, na mesma árvore, com `CLAUDE.md` atrás de três delas
        self.criar("shared/node_modules/pkg/CLAUDE.md", "instrução atrás da forma 1")
        self.criar("apps/meu/CLAUDE.md", "instrução atrás da forma 2")
        self.criar("src/lib/CLAUDE.md", "instrução atrás da forma 3")
        self.criar("node/lib/node_modules/npm/bin/npm-cli.js", "#!/bin/sh\n")
        self.ligar("app1/node_modules", "../shared/node_modules", pasta=True)  # nome `node_modules` para a pasta real
        self.ligar("shared/node_modules/meu", "../../apps/meu", pasta=True)    # de dentro de `node_modules`
        self.ligar("src/lib64", "lib", pasta=True)                              # pasta de outra parte, fora de zona
        self.ligar("src/a/volta", "..", pasta=True)                             # laço para a pasta-mãe
        self.ligar("node/bin/npm", "../lib/node_modules/npm/bin/npm-cli.js")   # arquivo do projeto em ambiente
        res = self.rodar()
        self.assertTrue(res["completo"], res)
        self.assertEqual(res["ligacoes_nao_seguidas"], [])
        self.assertEqual(sorted(res["ligacoes_aceitas"], key=lambda i: i["caminho"]), [
            {"caminho": "app1/node_modules", "alvo": "shared/node_modules", "tipo": "pasta"},
            {"caminho": "node/bin/npm", "alvo": "node/lib/node_modules/npm/bin/npm-cli.js", "tipo": "arquivo"},
            {"caminho": "shared/node_modules/meu", "alvo": "apps/meu", "tipo": "pasta"},
            {"caminho": "src/a/volta", "alvo": "src", "tipo": "pasta"},
            {"caminho": "src/lib64", "alvo": "src/lib", "tipo": "pasta"}])
        self.assertEqual(self.caminhos(res, "instrucoes"), ["apps/meu/CLAUDE.md", "shared/node_modules/pkg/CLAUDE.md",
                                                            "src/lib/CLAUDE.md"])  # cada uma uma vez, pelo real
        # contraprova na mesma árvore: trocar uma das cinco por ligação para fora deixa o inventário parcial
        fora = self.base / "fora"
        fora.mkdir()
        (fora / "x").write_text("de fora", encoding="utf-8")
        os.unlink(self.raiz / "node" / "bin" / "npm")
        self.ligar("node/bin/npm", str(fora / "x"))
        res = self.rodar()
        self.assertFalse(res["completo"])
        self.assertEqual(res["ligacoes_nao_seguidas"], ["node/bin/npm"])
        self.lacuna(res, "node/bin/npm", "fora")
        self.assertEqual(len(res["ligacoes_aceitas"]), 4)


# ---------------------------------------------------------------------------------------------------------------------
# Grupo C, passo 4: os testes da regra que não são de uma classe só (parte 3, 3.7: RG01 a RG21). Os motivos são
# comparados pelo texto literal de `MOTIVO` (acima). Só RG01, RG02 e RG17 rodam no Windows; o resto é do Ubuntu.
# ---------------------------------------------------------------------------------------------------------------------

ERRO_TYPEERROR = "erro ao examinar (TypeError)"
PERFIL_DO_UBUNTU = SCRIPTS.parent / "assets" / "host" / "wsl" / "settings.wsl.json"

# RG02: o vocabulário da força bruta (T15d: o tamanho fica escrito no teste) e o limite de tempo (N5). Medido em
# 08/12/2026: de 3,9 a 6,1 s com a máquina livre, nos dois sistemas, e até 12,9 s com ela ocupada; o limite é folga
# contra a máquina ocupada, não meta de velocidade.
VOCABULARIO = (".git", "node_modules", ".venv", "venv", "data", "projects",   # os 6 nomes de zona, como no perfil
               ".GIT", "Node_Modules", ".VENV", "Venv", "DATA", "Projects",   # os mesmos, com outra caixa
               ".codex", ".claude",                                          # JULGAMENTO-V3, D1
               "src", "x")                                                   # dois nomes comuns
LIMITE_RG02 = 30  # segundos
# Os sufixos s com que o oráculo compara os dois caminhos (R+L+s e R+A+s): todos os de 1 a 3 componentes sobre `x`,
# `data` e `projects`. Um padrão do perfil só depende do que vem antes de s pelos dois últimos componentes (o
# `projects/*/data` que atravessa a emenda) ou por um nome de ambiente com algo depois; o casamento que fica todo dentro
# de s é o mesmo pelos dois caminhos.
SUFIXOS_DO_ORACULO = tuple(s for k in (1, 2, 3) for s in itertools.product(("x", "data", "projects"), repeat=k))
# 4.3 item 5: os sufixos que dão skills, agents, commands ou rules pelo caminho da ligação (sem `.claude` nem `.codex`).
SUFIXOS_DE_TIPO = ((".claude", "agents", "a.md"), (".claude", "skills", "s", "SKILL.md"),
                   (".claude", "commands", "c.md"), (".claude", "rules", "r.md"),
                   (".codex", "y", ".claude", "agents", "a.md"))

# As funções que os espiões trocam, guardadas antes de qualquer troca (o espião segue para elas).
_REAL = {"lstat": os.lstat, "stat": os.stat, "readlink": os.readlink, "scandir": os.scandir, "open": os.open,
         "listdir": os.listdir, "realpath": os.path.realpath, "resolve": pathlib.Path.resolve}
_DONO = {"lstat": (os, "lstat"), "stat": (os, "stat"), "readlink": (os, "readlink"), "scandir": (os, "scandir"),
         "open": (os, "open"), "listdir": (os, "listdir"), "realpath": (os.path, "realpath"),
         "resolve": (pathlib.Path, "resolve")}

Chamada = collections.namedtuple("Chamada", "funcao caminho escopo bruto dir_fd")


def regex_do_padrao(padrao: str) -> str:
    """O ORÁCULO do RG02, escrito só do TEXTO do padrão do perfil (picomatch com `dot: true` e caixa exata, parte 1,
    4.1), como expressão regular sobre o caminho escrito com '/', sem a '/' do começo: `**` no começo é zero ou mais
    componentes; `**` no fim, um ou mais (parte 1, 4.2 B.2: "com algo depois"); `*` é um componente qualquer; o resto,
    o texto exato. Padrão de outra forma derruba o teste: o oráculo não o conhece. Não usa nada da regra."""
    partes = padrao.split("/")
    if len(partes) < 3 or partes[0] != "**" or partes[-1] != "**" or "**" in partes[1:-1]:
        raise AssertionError(f"padrão que o oráculo não conhece: {padrao}")
    if any("*" in p and p != "*" for p in partes[1:-1]):
        raise AssertionError(f"padrão que o oráculo não conhece: {padrao}")
    meio = "/".join("[^/]+" if p == "*" else re.escape(p) for p in partes[1:-1])
    return r"(?:[^/]+/)*" + meio + r"(?:/[^/]+)+"


class OsDoLinux:
    """O `os` do módulo com `name == "posix"`; o resto é o de verdade. O RG02 prova a lógica de zona da regra (que não
    depende do sistema) também no Windows, com `_seguir` trocado: nada do disco é examinado."""

    name = "posix"

    def __getattr__(self, nome):
        return getattr(os, nome)


def ids_do(raiz: Path) -> dict | None:
    """As identidades da pasta do projeto, como `percorrer` as pede (o caminho real, em texto)."""
    return MOD._identidades(os.path.realpath(raiz))


def ligar_em(raiz: Path, rel: str, alvo, pasta: bool = False) -> Path:
    p = raiz / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    os.symlink(alvo, p, target_is_directory=pasta)
    return p


def criar_em(raiz: Path, rel: str, texto: str = "x") -> Path:
    p = raiz / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(texto, encoding="utf-8")
    return p


def dentro_de(caminho: str, pasta: str) -> bool:
    """O caminho é a pasta ou fica abaixo dela, por componentes do texto (não por começo de texto)."""
    return caminho == pasta or caminho.startswith(pasta.rstrip("/") + "/")


class Espiao:
    """Espião amplo (T5): troca as funções pedidas por outras que registram a chamada e seguem para a de verdade. Cada
    registro é `Chamada(funcao, caminho, escopo, bruto, dir_fd)`: `caminho` é o absoluto (o descritor e o `dir_fd` são
    lidos em /proc/self/fd, só no Linux); `escopo` são as funções marcadas de dentro das quais a chamada veio (a
    regra), na linha que chamou."""

    def __init__(self, funcoes=tuple(_REAL), escopo=("ligacao_do_projeto", "_identidades")):
        self.registro, self.funcoes, self.escopo = [], funcoes, escopo
        self._local = threading.local()

    @staticmethod
    def caminho(bruto, dir_fd=None) -> str:
        ler = _REAL["readlink"]
        if isinstance(bruto, int):
            return ler(f"/proc/self/fd/{bruto}")
        p = os.fsdecode(os.fspath(bruto))
        if dir_fd is not None:
            return ler(f"/proc/self/fd/{dir_fd}") + "/" + p
        return p if p.startswith("/") else os.getcwd() + "/" + p

    def _ativos(self) -> list:
        if not hasattr(self._local, "ativos"):
            self._local.ativos = []
        return self._local.ativos

    def _falso(self, nome):
        real = _REAL[nome]

        def falso(*a, **k):
            bruto = a[0] if a else k.get("path", ".")
            try:
                caminho = self.caminho(bruto, k.get("dir_fd"))
            except (OSError, TypeError, ValueError):
                caminho = repr(bruto)
            self.registro.append(Chamada(nome, caminho, frozenset(self._ativos()), bruto, k.get("dir_fd")))
            return real(*a, **k)

        return falso

    def _marcado(self, nome, real):
        def embrulho(*a, **k):
            self._ativos().append(nome)
            try:
                return real(*a, **k)
            finally:
                self._ativos().pop()

        return embrulho

    def __enter__(self):
        self._pilha = contextlib.ExitStack()
        try:
            for nome in self.escopo:
                self._pilha.enter_context(mock.patch.object(MOD, nome, self._marcado(nome, getattr(MOD, nome))))
            for nome in self.funcoes:
                dono, atributo = _DONO[nome]
                self._pilha.enter_context(mock.patch.object(dono, atributo, self._falso(nome)))
        except BaseException:
            self._pilha.close()
            raise
        return self

    def __exit__(self, *exc):
        return self._pilha.__exit__(*exc)

    def de(self, escopo: str) -> list:
        return [c for c in self.registro if escopo in c.escopo]

    def sob(self, pasta) -> list:
        """As chamadas cujo caminho absoluto (o descritor incluído) é a pasta ou fica abaixo dela."""
        return [c for c in self.registro if dentro_de(c.caminho, str(pasta))]


class BaseRegra(BaseProjetos):
    """A base de 3.2, com os ajudantes dos testes da regra."""

    def motivos(self, res: dict) -> dict:
        return res["motivos_das_ligacoes"]

    def aceitas(self, res: dict) -> dict:
        return {a["caminho"]: a for a in res["ligacoes_aceitas"]}

    def projeto(self, nome: str) -> Path:
        """Outro projeto na mesma fundação de teste (`projects/<nome>`), para uma rodada à parte."""
        raiz = self.fundacao / "projects" / nome
        raiz.mkdir(parents=True)
        return raiz

    def listar_em(self, raiz: Path, **kw) -> dict:
        return MOD.listar(raiz, conferir_puladas=True, ligacoes_do_projeto=True, **kw)


def metodos_de_teste(*modulos) -> set:
    """Os nomes dos métodos de teste das classes de teste dos módulos dados."""
    nomes = set()
    for modulo in modulos:
        for obj in vars(modulo).values():
            if isinstance(obj, type) and issubclass(obj, unittest.TestCase):
                nomes |= {n for n in dir(obj) if n.startswith("test")}
    return nomes


# Parte 3, 3.8 (RG17): cada condição numerada da regra e os testes que só ela recusa. Os nomes são os do catálogo.
CLASSE_01 = "test_classe_01_arquivo_do_projeto_e_aceito"
CLASSE_02 = "test_classe_02_pasta_comum_aceita_e_o_que_ha_atras_aparece_uma_vez"
CLASSE_03 = "test_classe_03_pasta_em_ambiente_alcancada_de_fora_segue_lacuna"
CLASSE_04 = "test_classe_04_pasta_em_data_alcancada_de_fora_segue_lacuna"
CLASSE_05 = "test_classe_05_ligacao_de_dentro_de_data_segue_lacuna"
CLASSE_07 = "test_classe_07_alvo_pasta_do_projeto_segue_lacuna"
CLASSE_08 = "test_classe_08_laco_para_pasta_mae_abaixo_do_projeto_e_aceito"
CLASSE_09 = "test_classe_09_arquivo_do_sistema_fora_do_ambiente_e_aceito"
CLASSE_10 = "test_classe_10_pasta_do_sistema_segue_lacuna"
CLASSE_11 = "test_classe_11_casa_do_usuario_segue_lacuna_e_nao_e_tocada"
CLASSE_12 = "test_classe_12_outro_projeto_state_e_fundacao_seguem_lacuna"
CLASSE_13 = "test_classe_13_outro_disco_nao_e_tocado"
CLASSE_14 = "test_classe_14_quebrada_laco_cadeia_longa_e_fifo_seguem_lacuna"
CLASSE_15 = "test_classe_15_nome_de_instrucao_claude_e_codex_seguem_lacuna_com_a_opcao"
CLASSE_17 = "test_classe_17_cadeia_com_salto_fora_segue_lacuna"
CLASSE_18 = "test_classe_18_ligacao_com_nome_de_zona_segue_lacuna"
D1 = "test_s1_nome_curto_simulado_e_lacuna"
D2 = "test_s1_caixa_trocada_onde_o_disco_distingue_e_quebrada"
D3 = "test_s1_caixa_trocada_com_a_mesma_identidade_e_aceita_com_o_nome_do_disco"
D4 = "test_s1_caixa_trocada_onde_o_disco_nao_distingue"
D5 = "test_s4_caixa_so_pela_identidade_nivel_a_nivel"
A07 = "test_no_windows_a_opcao_nao_aceita_nada"
RG02 = "test_c5_forca_bruta"
RG03 = "test_s5_ponto_ponto_depois_de_ligacao_segue_o_nucleo"
RG04 = "test_s5_alvo_igual_ao_realpath"
RG05 = "test_s1_nenhuma_pasta_de_fora_e_listada"
RG06 = "test_caminho_da_ligacao_que_vira_ligacao_e_lacuna"
RG08 = "test_p10_erro_inesperado_vira_lacuna"
RG09 = "test_t5_espiao_amplo"
RG13 = "test_l1_l2_texto_exato_sem_lstat"
RG14 = "test_n1_consulta_por_descritor_com_identidade_trocada"
RG15 = "test_n6_pasta_grande_por_pasta_e_somada"
RG16 = "test_s1_s2_do_seguir_caminho_mudou_e_ilegivel"
RG18 = "test_a2_listagem_guardada_por_identidade"
RG19 = "test_a2_exame_da_filha_pela_pasta_aberta"
RG20 = "test_n2_costura_unica"
RG21 = "test_a4_fundacao_sob_o_sistema_nao_e_sistema"
TABELA_DAS_CONDICOES = (
    ("I.0 e II.0, windows", (A07,)),
    ("I.0 e II.0, sem_identidade", (RG08,)),
    ("I.1 e II.1 (instrução, .claude, .codex)", (CLASSE_15,)),
    ("I.2 e II.2 (ligação em zona, nome de zona, nome de ambiente em outra caixa)",
     (CLASSE_05, CLASSE_18, "test_v3_nome_Node_Modules_e_lacuna")),
    ("_seguir S1 (pasta do caminho continua pasta)", (RG06, RG16)),
    ("_seguir S2 (a ligação continua ligação; readlink)", (RG16, CLASSE_14)),
    ("_seguir S3a (. e .. sobem pelo caminho feito)", (RG03, RG04)),
    ("_seguir S3b (fora: lacuna, sem exame)",
     (CLASSE_11, CLASSE_12, CLASSE_13, CLASSE_17, "test_v3_nome_node_modules_para_fora_do_projeto_e_lacuna")),
    ("_seguir S3c (nome do disco dentro do projeto)", (D1, D2, D3, D4, D5)),
    ("_seguir S3d (40 saltos, 4096 passos)", (CLASSE_14,)),
    ("_seguir S3e (componente do meio que não é pasta; guia.md/, A3)", (CLASSE_14,)),
    ("_seguir S3f (passar pelo sistema e voltar)", (CLASSE_17,)),
    ("_seguir S4 (o fim no projeto ou no sistema)", (CLASSE_12,)),
    ("_lugar L1, L2", (RG13,)),
    ("_lugar L3 (outra caixa, nível a nível)", (D5, D3)),
    ("_lugar L4 (sistema)", (CLASSE_09, CLASSE_10)),
    ("_lugar L5 (fora, sem exame)", (CLASSE_11, CLASSE_12, CLASSE_13, RG09)),
    ("_lugar L6 (a fundação e projects só de passagem; A4)", (CLASSE_12, RG21)),
    ("Nome do disco N1 (por descritor, identidade igual)", (RG05, RG14, RG18, RG19)),
    ("N2 (nome que não existe é quebrada; costura única)", (CLASSE_14, D2, RG20)),
    ("N3 (nome igual byte a byte)", (CLASSE_01,)),
    ("N4 (uma grafia, mesma forma e mesma identidade)", (D3, D4)),
    ("N5 (nome_do_disco)", (D1,)),
    ("N6 (pasta_grande)", (RG15,)),
    ("I.4 e II.4 (sistema só arquivo comum)", (CLASSE_09, CLASSE_10)),
    ("I.5 e II.5 (arquivo comum do projeto)",
     (CLASSE_01, "test_v3_arquivo_do_projeto_em_ambiente_e_aceito_e_de_fora_e_lacuna")),
    ("I.6 e II.6 (FIFO e afins)", (CLASSE_14,)),
    ("I.7 e II.7 (a própria pasta do projeto: laco; a pasta-mãe abaixo do projeto é aceita)",
     (CLASSE_07, "test_v3_laco_para_a_pasta_do_projeto_e_lacuna", CLASSE_08)),
    ("I.8 e II.8 (alvo em zona, C5)",
     (CLASSE_03, CLASSE_04, RG02, "test_v3_de_dentro_de_node_modules_para_data_e_lacuna",
      "test_v3_classe_3_pura_e_lacuna_com_o_conselho")),
    ("I.9 e II.9 (pasta aceita)",
     (CLASSE_02, "test_v3_nome_node_modules_para_node_modules_real_e_aceita",
      "test_v3_de_dentro_de_node_modules_para_pasta_comum_e_aceita",
      "test_v3_pasta_de_outra_parte_e_aceita_e_para_ambiente_e_lacuna")),
    ("P10 (erro de exame)", (RG08,)),
)


class TestRegraNosDoisSistemas(unittest.TestCase):
    """RG01, RG02 e RG17: não montam ligação; rodam no Windows e no Ubuntu."""

    def test_em_zona_amarrada_aos_padroes_do_perfil(self):  # RG01
        norm = MOD.REGRAS.normalizar
        # os padrões do módulo são os do perfil do Ubuntu, na ordem dele
        perfil = json.loads(PERFIL_DO_UBUNTU.read_text(encoding="utf-8"))["claudeMdExcludes"]
        self.assertEqual(perfil, [MOD.EXCLUSAO_DE_DADOS, *MOD.EXCLUSOES_DE_CONFERIDAS])
        # os nomes, tirados do TEXTO dos padrões
        de_ambiente = set()
        for padrao in MOD.EXCLUSOES_DE_CONFERIDAS:
            m = re.fullmatch(r"\*\*/([^/*]+)/\*\*", padrao)
            self.assertIsNotNone(m, padrao)
            de_ambiente.add(m.group(1))
        m = re.fullmatch(r"\*\*/([^/*]+)/\*/([^/*]+)/\*\*", MOD.EXCLUSAO_DE_DADOS)
        self.assertIsNotNone(m, MOD.EXCLUSAO_DE_DADOS)
        projects, data = m.groups()
        self.assertEqual(de_ambiente, set(MOD.IGNORAR))
        self.assertEqual(MOD.ZONA_DE_AMBIENTE, frozenset(norm(n) for n in de_ambiente))
        self.assertEqual(MOD.NOMES_DE_ZONA, frozenset(norm(n) for n in (*de_ambiente, projects, data)))
        # e `em_zona` lê os mesmos nomes: cada nome de ambiente, e o `projects/*/data` com algo depois
        for nome in sorted(de_ambiente):
            with self.subTest(nome=nome):
                self.assertTrue(MOD.em_zona(("a", norm(nome), "b"), ponta=False))
        self.assertTrue(MOD.em_zona(("a", norm(projects), "p", norm(data), "b"), ponta=False))
        self.assertFalse(MOD.em_zona(("a", norm(projects), "p", "src", "b"), ponta=False))
        self.assertFalse(MOD.em_zona(("a", "src", "b"), ponta=False))

    def test_c5_forca_bruta(self):  # RG02
        """Parte 1, 4.2 e 4.3 por força bruta. O SUJEITO é a regra de verdade (`ligacao_do_projeto`, com `_seguir`
        trocado para devolver o alvo pedido, e `classificar`); o ORÁCULO é escrito do texto dos padrões do perfil
        (`regex_do_padrao`) e não chama `em_zona` nem nenhuma função da regra."""
        inicio = time.monotonic()
        self.assertEqual(len(VOCABULARIO), 16)
        caminhos = [c for k in range(1, 5) for c in itertools.product(VOCABULARIO, repeat=k)]
        self.assertEqual(len(caminhos), 69_904)
        rx_ambiente = re.compile("|".join(f"(?:{regex_do_padrao(p)})" for p in MOD.EXCLUSOES_DE_CONFERIDAS))
        rx_dados = re.compile(regex_do_padrao(MOD.EXCLUSAO_DE_DADOS))
        self.assertEqual([bool(rx.fullmatch(t)) for rx, t in ((rx_ambiente, "a/node_modules/b"),
                                                                (rx_ambiente, "a/node_modules"),
                                                                (rx_ambiente, "a/Node_Modules/b"),
                                                                (rx_dados, "projects/p/data/x"),
                                                                (rx_dados, "a/projects/p/data"))],
                         [True, False, False, True, False])   # pede algo depois do nome (`/**` do fim); caixa exata
        prefixo = "b/projects/p/"            # R: a pasta do projeto em `projects/<p>` (o perfil é absoluto)
        sufixos = ["/" + "/".join(s) for s in SUFIXOS_DO_ORACULO]
        # Os sufixos não têm nome de ambiente: o padrão de ambiente dá o mesmo com qualquer um deles, e basta conferir
        # os de um componente (o de dados atravessa a emenda e pede todos os 39).
        sufixos_ambiente = [s for s in sufixos if s.count("/") == 1]
        memoria = {}

        def assinatura(x: tuple) -> tuple:
            """O que o perfil exclui abaixo de R+x: os sufixos que casam com um padrão de ambiente e os que casam com o
            padrão de dados."""
            if x not in memoria:
                base = prefixo + "/".join(x)
                memoria[x] = (frozenset(s for s in sufixos_ambiente if rx_ambiente.fullmatch(base + s)),
                              frozenset(s for s in sufixos if rx_dados.fullmatch(base + s)))
            return memoria[x]

        neutra = assinatura(("x",))
        self.assertEqual(neutra, (frozenset(), frozenset()))  # nada de x depende dele: só s decidiria
        self.assertFalse({n for s in SUFIXOS_DO_ORACULO for n in s} & set(MOD.IGNORAR))
        todos = frozenset(sufixos_ambiente)
        # o sujeito: a regra, com o alvo pedido no lugar do disco
        ids = {"raiz": ("/", "b", "projects", "p"), "normal": ("/", "b", "projects", "p"),
               "prefixo": ("b", "projects", "p"), "ids": {}, "pastas": {}, "nomes": {}, "guardados": 0}
        pasta = os.stat_result((stat.S_IFDIR | 0o755,) + (0,) * 9)
        pedido = [("src",)]
        AMBIENTE, LIG_I, LIG_II = ("node_modules", "x"), ("node_modules", "l"), ("src", "l")
        familia, recusas_l, alvo_ok, recusas_a, separados = {}, collections.Counter(), {"I": set(), "II": set()}, \
            collections.Counter(), []
        with mock.patch.object(MOD, "_seguir", lambda partes, ids_: ("projeto", pedido[0], pasta)), \
                mock.patch.object(MOD, "os", OsDoLinux()):
            regra, forma_errada = MOD.ligacao_do_projeto, []

            def julgar(lig: tuple, alvo: tuple) -> str:
                pedido[0] = alvo
                aceita, motivo = regra(lig, ids)
                if aceita:
                    if aceita != {"caminho": "/".join(lig), "alvo": "/".join(alvo), "tipo": "pasta"}:
                        forma_errada.append(aceita)
                    return "aceita"
                return motivo

            # a família de cada ligação: a I aceita alvo em pasta de ambiente; a II o recusa (I.8 e II.8)
            self.assertEqual(julgar(LIG_I, AMBIENTE), "aceita")
            self.assertEqual(julgar(LIG_II, AMBIENTE), MOTIVO["alvo_em_zona"])
            for c in caminhos:                   # cada caminho como o caminho da ligação
                v = julgar(c, AMBIENTE)
                if v == "aceita":
                    familia[c] = "I"
                elif v == MOTIVO["alvo_em_zona"]:
                    familia[c] = "II"
                else:
                    recusas_l[v] += 1
            for c in caminhos:                   # cada caminho como o alvo, nas duas famílias
                for fam, lig in (("I", LIG_I), ("II", LIG_II)):
                    v = julgar(lig, c)
                    if v == "aceita":
                        alvo_ok[fam].add(c)
                    else:
                        recusas_a[v] += 1
            # a decisão da ligação e a do alvo são independentes (o que a conta abaixo supõe): amostra
            curtos = [c for c in caminhos if len(c) <= 2]
            amostra = ([c for c in caminhos if familia.get(c) == "I"][:40]
                       + [c for c in caminhos if familia.get(c) == "II"][:40])
            for lig in amostra:
                for alvo in curtos:
                    esperado = "aceita" if alvo in alvo_ok[familia[lig]] else MOTIVO["alvo_em_zona"]
                    if julgar(lig, alvo) != esperado:
                        separados.append((lig, alvo))
        self.assertEqual(separados[:5], [])
        self.assertEqual(forma_errada[:5], [])
        # nada de vazio: as duas famílias aceitam e recusam, e só pelos motivos de zona e de instrução
        self.assertEqual(set(recusas_l), {MOTIVO["instrucao"], MOTIVO["ligacao_em_zona"]})
        self.assertEqual(set(recusas_a), {MOTIVO["alvo_em_zona"]})
        self.assertTrue(all(alvo_ok.values()))
        self.assertEqual(set(familia.values()), {"I", "II"})
        # O ORÁCULO. Família I (4.2, parte A): o caminho pela ligação casa com `**/<nome>/**`, qualquer que seja s.
        sem_padrao = [lig for lig, f in familia.items() if f == "I" and assinatura(lig)[0] != todos]
        self.assertEqual(sem_padrao[:5], [], "família I sem o padrão de ambiente pelo caminho da ligação")
        # Família I, alvo (I.8, A.6): fora da zona de dados.
        em_dados = [a for a in alvo_ok["I"] if assinatura(a)[1]]
        self.assertEqual(em_dados[:5], [], "alvo da família I na zona de dados")
        # Família II (4.2, parte B): o mesmo resultado pelos dois caminhos, para toda ligação e todo alvo aceitos.
        diferentes = ([("ligação", lig) for lig, f in familia.items() if f == "II" and assinatura(lig) != neutra]
                      + [("alvo", a) for a in sorted(alvo_ok["II"]) if assinatura(a) != neutra])
        self.assertEqual(diferentes[:5], [], "família II com resultado diferente pelos dois caminhos")
        # O laço com o trecho repetido (4.2 B.8): L = A + m + nome, A aceito; o caminho pela ligação dentro do laço é
        # R+L+m+nome+s = R+A+(m+nome)*2+s.
        lacos, no_laco = 0, []
        for lig, f in familia.items():
            if f != "II":
                continue
            for corte in range(1, len(lig)):
                alvo, trecho = lig[:corte], lig[corte:]
                if alvo not in alvo_ok["II"]:
                    continue
                lacos += 1
                if assinatura(alvo + trecho * 2) != neutra:
                    no_laco.append((lig, corte))
        self.assertGreater(lacos, 0)
        self.assertEqual(no_laco[:5], [], "o laço com o trecho repetido muda o resultado")
        # 4.3 item 5 (com a ordem de D1): quando o caminho da ligação dá skills, agents, commands ou rules, o caminho
        # real dá o mesmo tipo, com o alvo com `.codex`, com `.claude` ou sem. Só as ligações e os alvos aceitos.
        ligacoes, alvos = sorted(familia), sorted(alvo_ok["I"] | alvo_ok["II"])
        self.assertTrue(any(EXT in a for a in alvos for EXT in (".claude", ".codex")))   # o caso de D1 está lá
        for s in SUFIXOS_DE_TIPO:
            with self.subTest(sufixo="/".join(s)):
                pela_ligacao = {MOD.classificar(lig + s) for lig in ligacoes}
                self.assertEqual(len(pela_ligacao), 1, pela_ligacao)
                tipo = pela_ligacao.pop()
                self.assertIn(tipo, ("skills", "agents", "commands", "rules"))
                errados = [a for a in alvos if MOD.classificar(a + s) != tipo]
                self.assertEqual(errados[:5], [])
        decorrido = time.monotonic() - inicio
        self.assertLess(decorrido, LIMITE_RG02, f"RG02 levou {decorrido:.1f} s")

    def test_tabela_das_condicoes_aponta_para_testes_que_existem(self):  # RG17
        existentes = metodos_de_teste(sys.modules[__name__])  # as classes de teste deste arquivo
        self.assertEqual(len(TABELA_DAS_CONDICOES), 31)
        faltam = [(condicao, nome) for condicao, nomes in TABELA_DAS_CONDICOES for nome in nomes
                  if nome not in existentes]
        self.assertEqual(faltam, [])


@unittest.skipUnless(LINUX, MOTIVO_LINUX)
@unittest.skipUnless(PODE_LIGAR, SEM_LIGACAO_AQUI)
class TestRegraCaminhos(BaseRegra):
    """O `..`, o alvo igual ao do núcleo, a zona de `data` fora de `projects/<p>`, os motivos exatos e os vizinhos de
    nome parecido (RG03, RG04, RG10, RG11 e RG12)."""

    def test_s5_ponto_ponto_depois_de_ligacao_segue_o_nucleo(self):  # RG03
        for rel in ("node_modules/pkg/sub", "node_modules/lib", "apps/pkg/sub", "apps/lib", "lib"):
            (self.raiz / rel).mkdir(parents=True, exist_ok=True)
        self.ligar("src/d", "../node_modules/pkg/sub", pasta=True)
        self.ligar("src/l", "d/../../lib", pasta=True)          # o núcleo: node_modules/lib (em zona)
        self.ligar("src/d2", "../apps/pkg/sub", pasta=True)
        self.ligar("src/l2", "d2/../../lib", pasta=True)        # o núcleo: apps/lib (pasta comum)
        # o texto normalizado daria `lib` (pasta comum) nas duas: quem decide é o núcleo, não o texto
        self.assertEqual(os.path.normpath("src/d/../../lib"), "lib")
        self.assertEqual(os.path.realpath(self.raiz / "src" / "l"), str(self.raiz / "node_modules" / "lib"))
        self.assertEqual(os.path.realpath(self.raiz / "src" / "l2"), str(self.raiz / "apps" / "lib"))
        ids = ids_do(self.raiz)
        for rel in ("src/l", "src/l2"):
            with self.subTest(rel=rel):
                r = MOD._seguir(tuple(rel.split("/")), ids)
                self.assertIsInstance(r, tuple, r)
                lugar, alvo, st = r
                self.assertEqual(lugar, "projeto")
                self.assertEqual(os.path.join(str(self.raiz), *alvo), os.path.realpath(self.raiz / rel))
                self.assertTrue(stat.S_ISDIR(st.st_mode))
        res = self.listar_projeto()
        self.assertEqual(self.motivos(res), {"src/d": MOTIVO["alvo_em_zona"], "src/l": MOTIVO["alvo_em_zona"]})
        self.assertEqual(self.aceitas(res), {
            "src/d2": {"caminho": "src/d2", "alvo": "apps/pkg/sub", "tipo": "pasta"},
            "src/l2": {"caminho": "src/l2", "alvo": "apps/lib", "tipo": "pasta"}})

    def test_s5_alvo_igual_ao_realpath(self):  # RG04
        self.criar("docs/guia.md")
        self.criar("node_modules/pkg/index.js")
        for rel in ("docs/sub", "y", "apps/y", "src/a"):
            (self.raiz / rel).mkdir(parents=True, exist_ok=True)
        ligacoes = {
            "a1": ("docs", True),                                   # relativa
            "sub/a2": ("../docs/guia.md", False),                   # com `..`, para arquivo
            "a3": (str(self.raiz / "docs" / "sub"), True),           # absoluta
            "x/a4": ("../y/../docs", True),                          # `..` no meio
            "c1": ("c2", True),                                      # cadeia: c1 -> c2 -> docs
            "c2": ("docs", True),
            "app/node_modules": ("../node_modules", True),           # família I, alvo em pasta de ambiente
            "node_modules/x/l": ("../../apps/y", True),              # família I, de dentro de node_modules
            "src/a/volta": ("..", True),                             # laço para a pasta-mãe abaixo do projeto
            "c3": (str(self.raiz / "c2"), True),                     # absoluta para uma ligação
            "d/f": ("../docs/./guia.md", False),                     # com `.`
            "sub/l12": ("../../p/docs", True),                       # passa por `projects`, acima, e volta
        }
        if os.path.isfile("/usr/bin/env"):
            ligacoes["bin/env"] = ("/usr/bin/env", False)            # para o sistema
        for rel, (alvo, pasta) in ligacoes.items():
            self.ligar(rel, alvo, pasta=pasta)
        distingue = disco_distingue_caixa(self.base)
        res = self.listar_projeto()
        self.assertEqual(res["ligacoes_nao_seguidas"], [])
        self.assertEqual(sorted(self.aceitas(res)), sorted(ligacoes))
        self.assertTrue(res["completo"], res)
        for rel, aceita in self.aceitas(res).items():
            real = os.path.realpath(self.raiz / rel)
            with self.subTest(rel=rel):
                if aceita["alvo"] == "(sistema)":
                    self.assertTrue(any(dentro_de(real, s) for s in MOD.SISTEMA), real)
                    self.assertTrue(os.path.isfile(real))
                elif distingue:
                    self.assertEqual(os.path.join(str(self.raiz), aceita["alvo"]), real)
                else:
                    self.assertTrue(os.path.samefile(os.path.join(str(self.raiz), aceita["alvo"]), real))

    def test_t3_pasta_fora_de_projects_nao_tem_zona_de_data(self):  # RG10
        raiz = self.base / "projeto"                                  # sem `projects/<p>` acima
        criar_em(raiz, "data/caso/CLAUDE.md", "instrução")
        ligar_em(raiz, "sub/l", "../data/caso", pasta=True)           # alvo <tmp>/projeto/data/caso, DENTRO da raiz
        res = self.listar_em(raiz)
        # o `data` do primeiro nível não é zona: a regra pede `projects` dois níveis antes. O fato fica registrado.
        self.assertEqual(res["ligacoes_aceitas"], [{"caminho": "sub/l", "alvo": "data/caso", "tipo": "pasta"}])
        self.assertEqual(res["ligacoes_nao_seguidas"], [])
        self.assertEqual(self.caminhos(res, "instrucoes"), ["data/caso/CLAUDE.md"])
        self.assertTrue(res["completo"], res)
        # igual ao perfil, que também não exclui `data` ali (o padrão pelo texto dele)
        rx = re.compile(regex_do_padrao(MOD.EXCLUSAO_DE_DADOS))
        for caminho in (raiz / "data" / "caso" / "CLAUDE.md", raiz / "sub" / "l" / "CLAUDE.md"):
            self.assertIsNone(rx.fullmatch(caminho.as_posix().lstrip("/")), caminho)

    def test_t4_alvo_criado_e_motivo_exato_nunca_quebrada(self):  # RG11
        fora = self.base / "fora"
        for rel in ("node_modules/x", "Venv/x", "s/.git/y", "data/caso", "DATA/caso", "x/projects/y/data/z", "docs"):
            (self.raiz / rel).mkdir(parents=True, exist_ok=True)
        (fora / "node_modules").mkdir(parents=True)
        (fora / "x").write_text("de fora", encoding="utf-8")
        os.symlink(self.raiz / "docs", self.casa / "ponte", target_is_directory=True)   # o salto de fora volta
        sistema_e_volta = "/usr/lib/../../" + str(self.raiz / "docs").lstrip("/")
        esperado = {
            "sub/a": ("../node_modules/x", "alvo_em_zona"),          # classe 3
            "sub/b": ("../Venv/x", "alvo_em_zona"),
            "sub/c": ("../s/.git/y", "alvo_em_zona"),
            "sub/d1": ("../data/caso", "alvo_em_zona"),              # classe 4
            "sub/d2": ("../DATA/caso", "alvo_em_zona"),
            "sub/d3": ("../x/projects/y/data/z", "alvo_em_zona"),
            "sub/d4": ("../x/projects/y", "alvo_em_zona"),
            "node_modules/d": ("../data/caso", "alvo_em_zona"),      # classe 4, família I
            "sub/l": ("..", "laco"),                                 # classe 7
            "m": (str(self.raiz), "laco"),
            "node_modules/r": ("..", "laco"),
            "c1": (str(self.casa / "ponte"), "fora"),                # classe 17
            "c2": (sistema_e_volta, "salto_fora"),
            "a/node_modules": (str(fora / "node_modules"), "fora"),  # as formas `fora`
            "node/bin/x": (str(fora / "x"), "fora"),
        }
        for rel, (alvo, _) in esperado.items():
            self.ligar(rel, alvo, pasta=rel != "node/bin/x")
        for rel in esperado:                      # T4: todo alvo existe de verdade (o núcleo chega a ele)
            self.assertTrue(os.path.exists(self.raiz / rel), rel)
        res = self.listar_projeto()
        self.assertEqual(self.motivos(res), {rel: MOTIVO[chave] for rel, (_, chave) in esperado.items()})
        self.assertNotIn(MOTIVO["quebrada"], self.motivos(res).values())
        self.assertEqual(res["ligacoes_aceitas"], [])

    def test_s3_lugar_por_componentes_nome_com_prefixo_igual(self):  # RG12
        for projeto, vizinho in (("video", "video-old"), ("video", "video2"), ("video2", "video")):
            with self.subTest(projeto=projeto, vizinho=vizinho):
                projects = self.base / f"{projeto}-e-{vizinho}" / "fundacao" / "projects"
                raiz, outro = projects / projeto, projects / vizinho
                (outro / "x").mkdir(parents=True)
                ligar_em(raiz, "src/l", str(outro / "x"), pasta=True)   # o texto absoluto do vizinho
                with Espiao(("lstat", "stat", "readlink", "open", "scandir")) as espiao:
                    res = self.listar_em(raiz)
                self.assertEqual(self.motivos(res), {"src/l": MOTIVO["fora"]})
                self.assertEqual([c for c in espiao.registro if dentro_de(c.caminho, str(outro))], [])
                self.assertTrue(espiao.de("ligacao_do_projeto"))       # controle: o espião viu a regra


@unittest.skipUnless(LINUX, MOTIVO_LINUX)
@unittest.skipUnless(PODE_LIGAR, SEM_LIGACAO_AQUI)
class TestRegraExame(BaseRegra):
    """O que a regra examina, o caminho que muda, os tetos e o erro inesperado (RG05 a RG09 e RG16)."""

    def test_s1_nenhuma_pasta_de_fora_e_listada(self):  # RG05
        self.criar("docs/guia.md")
        (self.casa / "x").mkdir()
        (self.outro / "x").mkdir()
        self.ligar("fora_casa", str(self.casa / "x"), pasta=True)
        self.ligar("fora_q", str(self.outro / "x"), pasta=True)
        self.ligar("fora_etc", "/etc", pasta=True)
        self.ligar("sub/ok", "../docs/guia.md")
        with Espiao(("scandir", "listdir")) as espiao:
            res = self.listar_projeto()
        self.assertEqual(self.motivos(res), {"fora_casa": MOTIVO["fora"], "fora_etc": MOTIVO["fora"],
                                             "fora_q": MOTIVO["fora"]})
        self.assertEqual(sorted(self.aceitas(res)), ["sub/ok"])
        raiz = str(self.raiz)
        self.assertEqual([c for c in espiao.registro if not dentro_de(c.caminho, raiz)], [])
        da_regra = espiao.de("ligacao_do_projeto")
        self.assertTrue(da_regra)                                  # controle: a regra listou
        self.assertEqual([c for c in da_regra if not isinstance(c.bruto, int)], [])   # só por descritor

    def test_caminho_da_ligacao_que_vira_ligacao_e_lacuna(self):  # RG06
        self.criar("docs/guia.md")
        self.ligar("sub/l", "../docs", pasta=True)
        sub, guardada = str(self.raiz / "sub"), str(self.base / "sub-guardada")
        trocou, real = [], os.lstat

        def lstat_que_troca(p, *a, **k):          # na hora do exame da pasta do caminho, ela vira ligação
            if not a and not k and os.fspath(p) == sub and not trocou:
                trocou.append(1)
                os.rename(sub, guardada)
                os.symlink(guardada, sub, target_is_directory=True)
            return real(p, *a, **k)

        with mock.patch.object(os, "lstat", lstat_que_troca):
            res = self.listar_projeto()
        self.assertTrue(trocou)
        self.assertEqual(self.motivos(res), {"sub/l": MOTIVO["caminho_mudou"]})
        self.assertEqual(res["ligacoes_aceitas"], [])

    def test_aceita_nao_esconde_teto_nem_erro(self):  # RG07
        def conferir(raiz, rotulo, contexto=contextlib.nullcontext, **kw):
            with contexto():
                res = self.listar_em(raiz, **kw)
            with contexto():
                hoje = MOD.listar(raiz, conferir_puladas=True, **kw)
            with self.subTest(caso=rotulo):
                self.assertFalse(res["completo"])
                self.assertEqual(res["ligacoes_aceitas"], [{"caminho": "a", "alvo": "docs", "tipo": "pasta"}])
                self.assertEqual(res["ligacoes_nao_seguidas"], [])
                self.assertEqual(res["limites_atingidos"], hoje["limites_atingidos"])
                self.assertEqual(res["nao_lidos"], hoje["nao_lidos"])
                self.assertTrue(res["nao_lidos"])
            return res

        # além de 32 níveis
        raiz = self.projeto("fundo")
        criar_em(raiz, "docs/guia.md")
        ligar_em(raiz, "a", "docs", pasta=True)
        criar_em(raiz, "fundo/" + "d/" * 33 + "f.txt")
        self.assertEqual(conferir(raiz, "profundidade")["limites_atingidos"], ["profundidade"])
        # teto de itens: a ligação é julgada antes do corte (a raiz tem 3 entradas; o corte cai em docs)
        raiz = self.projeto("teto")
        criar_em(raiz, "docs/guia.md")
        ligar_em(raiz, "a", "docs", pasta=True)
        for i in range(5):
            criar_em(raiz, f"muitos/f{i}.txt")
        self.assertEqual(conferir(raiz, "teto", tetos={"itens": 3})["limites_atingidos"], ["itens"])
        # pasta que não se lê (dublê: o scandir dela falha; o por descritor segue o de verdade)
        raiz = self.projeto("ilegivel")                    # o nome do projeto não termina em `ruim`
        criar_em(raiz, "docs/guia.md")
        ligar_em(raiz, "a", "docs", pasta=True)
        criar_em(raiz, "ruim/x.txt")
        real = os.scandir

        def scandir_ruim(p=".", *a, **k):
            if not isinstance(p, int) and os.fspath(p).endswith("/ruim"):
                raise PermissionError(13, "Permission denied")
            return real(p, *a, **k)

        res = conferir(raiz, "pasta ilegível", lambda: mock.patch.object(os, "scandir", scandir_ruim))
        self.assertEqual(res["nao_lidos"], [{"caminho": "ruim", "motivo": "pasta ilegível: PermissionError"}])

    def test_p10_erro_inesperado_vira_lacuna(self):  # RG08
        self.criar("docs/guia.md")
        self.ligar("sub/l", "../docs", pasta=True)
        self.criar("node_modules/a/lib/x.js")
        self.ligar("node_modules/a/lib64", "lib", pasta=True)      # aceita pela regra de hoje, que vem antes
        with mock.patch.object(MOD, "_seguir", side_effect=TypeError):
            res = self.listar_projeto()                           # nenhuma exceção sai de `listar`
        self.assertEqual(res["ligacoes_nao_seguidas"], ["sub/l"])
        self.assertEqual(self.motivos(res), {"sub/l": ERRO_TYPEERROR})
        self.assertEqual(res["conferidas"]["ligacoes"], 1)
        self.assertFalse(res["completo"])
        for excecao in (KeyboardInterrupt, SystemExit):
            with self.subTest(sobe=excecao.__name__, onde="_seguir"):
                with mock.patch.object(MOD, "_seguir", side_effect=excecao), self.assertRaises(excecao):
                    self.listar_projeto()
        # `_identidades` que falha: toda ligação que a regra de hoje não aceitou fica sem identidade
        with mock.patch.object(MOD, "_identidades", side_effect=RuntimeError("qualquer")):
            res = self.listar_projeto()
        self.assertEqual(self.motivos(res), {"sub/l": MOTIVO["sem_identidade"]})
        self.assertEqual(res["ligacoes_aceitas"], [])
        self.assertEqual(res["conferidas"]["ligacoes"], 1)
        with self.subTest(sobe="KeyboardInterrupt", onde="_identidades"):
            with mock.patch.object(MOD, "_identidades", side_effect=KeyboardInterrupt), \
                    self.assertRaises(KeyboardInterrupt):
                self.listar_projeto()

    def test_t5_espiao_amplo(self):  # RG09
        fora_do_projeto = {}
        for rel, alvo in (("casa", self.casa / "x"), ("q", self.outro / "x"), ("state", self.estado / "x")):
            alvo.mkdir()
            fora_do_projeto[f"fora/{rel}"] = str(alvo)
        fora_do_projeto.update({"fora/rel_q": "../../q/x", "fora/disco": "/mnt/zz/x", "fora/etc": "/etc/hostname"})
        for rel, alvo in fora_do_projeto.items():
            self.ligar(rel, alvo, pasta=not alvo.startswith("/etc"))
        self.ligar("sis/bin", "/usr/bin", pasta=True)
        aceitas = {"atalho", "a/node_modules", "x/node_modules/y", "src/lib64", "src/a/volta", "node/bin/npm"}
        if os.path.isfile("/usr/bin/env"):
            self.ligar("sis/env", "/usr/bin/env")
            aceitas.add("sis/env")
        # as formas do maior projeto em uso (parte 1, 4.9) e uma aceita comum
        self.criar("docs/guia.md")
        self.ligar("atalho", "docs", pasta=True)
        self.criar("b/node_modules/pkg/CLAUDE.md", "pacote")
        self.ligar("a/node_modules", "../b/node_modules", pasta=True)
        self.criar("apps/y/CLAUDE.md", "app")
        self.ligar("x/node_modules/y", "../../apps/y", pasta=True)
        self.criar("src/lib/m.py")
        self.ligar("src/lib64", "lib", pasta=True)
        self.ligar("src/a/volta", "..", pasta=True)
        self.criar("node/lib/node_modules/npm/bin/npm-cli.js")
        self.ligar("node/bin/npm", "../lib/node_modules/npm/bin/npm-cli.js")
        with Espiao() as espiao:
            res = self.listar_projeto()
        self.assertEqual(set(self.aceitas(res)), aceitas)
        self.assertEqual(self.motivos(res), {**{rel: MOTIVO["fora"] for rel in fora_do_projeto},
                                             "sis/bin": MOTIVO["sistema_nao_arquivo"]})
        # O conjunto permitido (parte 1, 4.7): a pasta do projeto e o que fica abaixo dela; as pastas acima dela, só
        # lstat; os cinco prefixos do sistema, só lstat e readlink. Dentro da regra, nenhum stat, realpath, resolve
        # nem listdir.
        raiz = str(self.raiz)
        acima = {str(p) for p in self.raiz.parents}

        def conjunto(c: Chamada) -> str | None:
            if dentro_de(c.caminho, raiz):
                return "projeto"
            if c.caminho in acima and c.funcao == "lstat":
                return "acima"
            if any(dentro_de(c.caminho, s) for s in MOD.SISTEMA) and c.funcao in ("lstat", "readlink"):
                return "sistema"
            return None

        fora = [(c.funcao, c.caminho, sorted(c.escopo)) for c in espiao.registro if conjunto(c) is None]
        self.assertEqual(fora, [], "chamadas fora do conjunto permitido")
        proibidas = [(c.funcao, c.caminho) for c in espiao.registro
                     if c.escopo and c.funcao in ("stat", "realpath", "resolve", "listdir")]
        self.assertEqual(proibidas, [], "stat, realpath, resolve ou listdir dentro da regra")
        # controle: o espião viu a regra chamar nos três conjuntos
        vistos = {conjunto(c) for c in espiao.registro if c.escopo}
        self.assertEqual(vistos, {"projeto", "acima", "sistema"})

    def test_s1_s2_do_seguir_caminho_mudou_e_ilegivel(self):  # RG16
        self.criar("docs/guia.md")
        self.ligar("sub/virou", "../docs", pasta=True)
        self.ligar("sub/ilegivel", "../docs", pasta=True)
        self.ligar("sub2/l", "../docs", pasta=True)
        arquivo = os.lstat(self.raiz / "docs" / "guia.md")
        virou, ilegivel, pasta = (str(self.raiz / "sub" / "virou"), str(self.raiz / "sub" / "ilegivel"),
                                  str(self.raiz / "sub2"))
        real_lstat, real_readlink = os.lstat, os.readlink

        def lstat_falso(p, *a, **k):
            if not a and not k and os.fspath(p) in (virou, pasta):   # S2: a ligação virou arquivo; S1: a pasta também
                return arquivo
            return real_lstat(p, *a, **k)

        def readlink_falso(p, *a, **k):
            if os.fspath(p) == ilegivel:
                raise PermissionError(13, "Permission denied")
            return real_readlink(p, *a, **k)

        with mock.patch.object(os, "lstat", lstat_falso), mock.patch.object(os, "readlink", readlink_falso):
            res = self.listar_projeto()
        self.assertEqual(self.motivos(res), {"sub/ilegivel": MOTIVO["ilegivel"], "sub/virou": MOTIVO["caminho_mudou"],
                                             "sub2/l": MOTIVO["caminho_mudou"]})
        self.assertEqual(res["ligacoes_aceitas"], [])


@unittest.skipUnless(LINUX, MOTIVO_LINUX)
@unittest.skipUnless(PODE_LIGAR, SEM_LIGACAO_AQUI)
class TestRegraNomeDoDisco(BaseRegra):
    """`_lugar`, a consulta por descritor, os tetos de nomes, a listagem guardada, a costura única e a fundação sob o
    sistema (RG13 a RG15 e RG18 a RG21)."""

    def test_l1_l2_texto_exato_sem_lstat(self):  # RG13
        ids = ids_do(self.raiz)
        raiz = ids["raiz"]
        norm, real, contagem = MOD.REGRAS.normalizar, os.lstat, []

        def lstat_contado(p, *a, **k):          # a mesma identidade da pasta guardada, para o nível sem caixa
            contagem.append(os.fspath(p))
            partes = PurePosixPath(os.fspath(p)).parts
            if len(partes) <= len(raiz) and tuple(norm(x) for x in partes) == ids["normal"][:len(partes)]:
                return real(MOD._texto(raiz[:len(partes)]))
            raise FileNotFoundError(2, "No such file or directory", os.fspath(p))

        casa = PurePosixPath(self.casa).parts + ("x",)
        casos = (
            ("L1: abaixo do projeto", raiz + ("x", "y"), (raiz + ("x", "y"), "projeto"), 0),
            ("L1: a própria pasta", raiz, (raiz, "projeto"), 0),
            ("L2: uma pasta acima", raiz[:3], (raiz[:3], "acima"), 0),
            ("L2: a raiz do disco", ("/",), (("/",), "acima"), 0),
            ("L3: um nível com outra caixa", raiz[:-1] + (raiz[-1].upper(), "x"), (raiz + ("x",), "projeto"), 1),
            ("L3: dois níveis", raiz[:-2] + (raiz[-2].upper(), raiz[-1]), (raiz, "projeto"), 2),
            ("L5: fora", ("/", "etc", "x"), (("/", "etc", "x"), None), 0),
            ("L5: a casa", casa, (casa, None), 0),
        )
        for rotulo, cand, esperado, lstats in casos:
            with self.subTest(rotulo):
                contagem.clear()
                with mock.patch.object(os, "lstat", lstat_contado):
                    self.assertEqual(MOD._lugar(cand, ids), esperado)
                self.assertEqual(len(contagem), lstats, contagem)

    def test_n1_consulta_por_descritor_com_identidade_trocada(self):  # RG14
        self.criar("sub/x.txt")
        ids = ids_do(self.raiz)
        raiz = ids["raiz"]
        ident = ids["ids"][raiz]
        real_fstat = os.fstat

        def fstat_trocado(fd):
            st = real_fstat(fd)
            return os.stat_result((st.st_mode, st.st_ino + 1, *tuple(st)[2:10]))

        with Espiao(("open", "scandir", "lstat")) as espiao, mock.patch.object(os, "fstat", fstat_trocado):
            self.assertEqual(MOD._consultar_pasta(raiz, ident, "sub", ids), MOTIVO["caminho_mudou"])
        self.assertEqual([c.funcao for c in espiao.registro], ["open"])     # abriu, conferiu e não listou
        self.assertEqual(ids["nomes"], {})
        # nunca lista pasta que não é do projeto já resolvida (fora dele, ou dentro sem identidade guardada)
        for pasta in (raiz[:-1], raiz + ("sub",)):
            with self.subTest(pasta=MOD._texto(pasta)), Espiao(("open", "scandir", "lstat")) as espiao:
                self.assertEqual(MOD._nome_do_disco(pasta, "x.txt", ids), MOTIVO["caminho_mudou"])
                self.assertEqual(espiao.registro, [])
        # controle, sem o dublê: a mesma consulta lista e acha `sub`
        r = MOD._consultar_pasta(raiz, ident, "sub", ids)
        self.assertIsInstance(r, tuple, r)
        self.assertIn("sub", r[0])

    def test_n6_pasta_grande_por_pasta_e_somada(self):  # RG15
        por_pasta = self.projeto("pa")                     # a raiz tem 2 nomes; `alvo`, 4
        for nome in "abcd":
            criar_em(por_pasta, f"alvo/{nome}")
        ligar_em(por_pasta, "sub/l", "../alvo/a")
        somada = self.projeto("pb")                        # a raiz e `um`, 3 nomes cada: 6 guardados
        for nome in "abc":
            criar_em(somada, f"um/{nome}")
        criar_em(somada, "z.txt")
        ligar_em(somada, "sub/l", "../um/a")
        # só o teto por pasta: o somado fica alto, e `alvo` (4 nomes) passa do teto por pasta (3)
        with mock.patch.object(MOD, "TETO_NOMES_POR_PASTA", 3), mock.patch.object(MOD, "TETO_NOMES_GUARDADOS", 1000):
            with self.subTest(projeto="pa", tetos="so por pasta"):
                res = self.listar_em(por_pasta)
                self.assertEqual(self.motivos(res), {"sub/l": MOTIVO["pasta_grande"]})
        with mock.patch.object(MOD, "TETO_NOMES_POR_PASTA", 3), mock.patch.object(MOD, "TETO_NOMES_GUARDADOS", 5):
            for raiz in (por_pasta, somada):
                with self.subTest(projeto=raiz.name, tetos="pequenos"):
                    res = self.listar_em(raiz)
                    self.assertEqual(self.motivos(res), {"sub/l": MOTIVO["pasta_grande"]})
        for raiz, alvo in ((por_pasta, "alvo/a"), (somada, "um/a")):
            with self.subTest(projeto=raiz.name, tetos="de verdade"):
                res = self.listar_em(raiz)
                self.assertEqual(res["ligacoes_aceitas"], [{"caminho": "sub/l", "alvo": alvo, "tipo": "arquivo"}])
                self.assertEqual(res["ligacoes_nao_seguidas"], [])

    def test_a2_listagem_guardada_por_identidade(self):  # RG18
        for nome in ("x", "y"):
            self.criar(f"alvo/{nome}")
        self.ligar("l1", "alvo/x")
        self.ligar("l2", "alvo/y")
        alvo, real = self.raiz / "alvo", MOD.ligacao_do_projeto
        for trocar, listagens_do_alvo in ((False, 1), (True, 2)):
            def entre_as_duas(partes, ids, trocar=trocar):
                r = real(partes, ids)
                if trocar and tuple(partes) == ("l1",):   # `alvo` vira outra pasta de mesmo nome (outra identidade)
                    os.rename(alvo, self.base / "alvo-velha")
                    for nome in ("x", "y"):
                        self.criar(f"alvo/{nome}")
                return r

            with self.subTest(trocar=trocar):
                with mock.patch.object(MOD, "ligacao_do_projeto", entre_as_duas), Espiao(("scandir",)) as espiao:
                    res = self.listar_projeto()
                por_descritor = [c.caminho for c in espiao.registro if isinstance(c.bruto, int)]
                self.assertEqual(por_descritor.count(str(alvo)), listagens_do_alvo, por_descritor)
                self.assertEqual(por_descritor.count(str(self.raiz)), 1, por_descritor)   # a raiz não mudou
                self.assertEqual(sorted(self.aceitas(res)), ["l1", "l2"])
                self.assertEqual(res["ligacoes_nao_seguidas"], [])

    def test_a2_exame_da_filha_pela_pasta_aberta(self):  # RG19
        self.criar("docs/guia.md")
        self.criar("docs/sub/x.md")
        self.ligar("sub/l", "../docs/guia.md")
        self.ligar("sub/m", "../docs/sub", pasta=True)
        self.ligar("sub/n", "../docs/nao-existe")
        with Espiao(("lstat",), escopo=("_nome_do_disco",)) as espiao:
            res = self.listar_projeto()
        self.assertEqual(sorted(self.aceitas(res)), ["sub/l", "sub/m"])
        self.assertEqual(self.motivos(res), {"sub/n": MOTIVO["quebrada"]})
        da_regra = espiao.de("_nome_do_disco")
        self.assertTrue(da_regra)                                   # controle: o espião viu a regra do nome do disco
        pelo_caminho = [(c.bruto, c.dir_fd) for c in da_regra
                        if c.dir_fd is None or "/" in os.fsdecode(os.fspath(c.bruto))]
        self.assertEqual(pelo_caminho, [])

    def test_n2_costura_unica(self):  # RG20
        self.criar("docs/guia.md")
        self.ligar("sub/l", "../docs/guia.md")
        norm, real_listdir, real_lstat = MOD.REGRAS.normalizar, os.listdir, os.lstat
        chamadas = []

        def costura_falsa(pasta, ident, nome, ids):     # anota e responde sem passar pelas funções espiadas
            chamadas.append((pasta, nome))
            caminho = MOD._texto(pasta)
            nomes = frozenset(real_listdir(caminho))
            exames = {}
            for g in {nome, *(x for x in nomes if norm(x) == norm(nome))}:
                try:
                    exames[g] = real_lstat(caminho + "/" + g)
                except FileNotFoundError:
                    exames[g] = None
            return nomes, exames

        with mock.patch.object(MOD, "_consultar_pasta", costura_falsa), \
                Espiao(escopo=("_nome_do_disco", "ligacao_do_projeto")) as espiao:
            res = self.listar_projeto()
        self.assertTrue(chamadas)                                   # controle: a costura foi usada
        self.assertEqual(res["ligacoes_aceitas"], [{"caminho": "sub/l", "alvo": "docs/guia.md", "tipo": "arquivo"}])
        self.assertEqual([(c.funcao, c.caminho) for c in espiao.de("_nome_do_disco")], [])
        self.assertEqual([(c.funcao, c.caminho) for c in espiao.de("ligacao_do_projeto")
                          if c.funcao in ("scandir", "listdir")], [])

    def test_a4_fundacao_sob_o_sistema_nao_e_sistema(self):  # RG21
        norm = MOD.REGRAS.normalizar
        raiz = ("/", "usr", "local", "fundacao", "projects", "p")
        ids = {"raiz": raiz, "normal": tuple(norm(p) for p in raiz), "prefixo": tuple(norm(p) for p in raiz[1:]),
               "ids": {raiz[:k]: (1, k) for k in range(1, len(raiz) + 1)}, "pastas": {}, "nomes": {}, "guardados": 0}
        self.assertIsNone(MOD._lugar(("/", "usr", "local", "fundacao", "state", "x"), ids)[1])
        self.assertIsNone(MOD._lugar(("/", "usr", "local", "fundacao", "projects", "q", "x"), ids)[1])
        self.assertEqual(MOD._lugar(("/", "usr", "bin", "env"), ids)[1], "sistema")
        # pela regra: a ligação `l` do projeto (dublê de lstat e readlink) para um arquivo sob o `state` da fundação
        os.symlink("qualquer", self.base / "uma-ligacao")
        ligacao, lig = os.lstat(self.base / "uma-ligacao"), "/usr/local/fundacao/projects/p/l"
        real_lstat, texto = os.lstat, []

        def lstat_falso(p, *a, **k):
            return ligacao if os.fspath(p) == lig else real_lstat(p, *a, **k)

        def readlink_falso(p, *a, **k):
            if os.fspath(p) != lig:
                raise AssertionError(f"readlink fora da ligação: {p}")
            return texto[0]

        casos = [("/usr/local/fundacao/state/x", MOTIVO["fora"]), ("../../state/x", MOTIVO["fora"]),
                 ("/usr/local/fundacao/projects/q/x", MOTIVO["fora"])]
        if os.path.isfile("/usr/bin/env"):
            casos.append(("/usr/bin/env", None))          # controle: o sistema de verdade segue aceito
        for alvo, motivo in casos:
            with self.subTest(alvo=alvo):
                texto[:] = [alvo]
                with mock.patch.object(os, "lstat", lstat_falso), mock.patch.object(os, "readlink", readlink_falso):
                    aceita, recusa = MOD.ligacao_do_projeto(("l",), ids)
                if motivo is None:
                    self.assertEqual(aceita, {"caminho": "l", "alvo": "(sistema)", "tipo": "arquivo"})
                else:
                    self.assertEqual((aceita, recusa), (None, motivo))


if __name__ == "__main__":
    unittest.main()
