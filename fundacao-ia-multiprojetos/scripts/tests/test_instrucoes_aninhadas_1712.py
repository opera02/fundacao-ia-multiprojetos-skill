"""1.7.12, lote c-inventario: o inventário das aninhadas não esconde o que não leu (DESENHO-LANCADOR, L2 e L4).

L2 (achado F3 da revisão de segurança da 1.7.11.1): a entrada cujo `lstat` falha deixava de existir no inventário, e a
abertura, que roda como o usuário, podia tomar por completo um projeto com uma pasta sem permissão de busca. Agora só o
`FileNotFoundError` (a entrada sumiu entre o `scandir` e o `lstat`) segue calado; qualquer outro `OSError` vai para
`nao_lidos` e o inventário sai parcial.

L4 (só o argumento): `ler_git_da_raiz` (padrão: pular, como antes) lê a `.git` da RAIZ pelo conteúdo. A `.git` aninhada,
`node_modules`, `.venv` e `venv` seguem puladas, e os tetos de itens e de profundidade seguem valendo dentro dela.

Pastas descartáveis; nada é executado. O teste do `chmod` de verdade só roda no Linux, fora do root.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from apoio import SCRIPTS, rodar_script

_spec = importlib.util.spec_from_file_location("_instrucoes_aninhadas_1712", SCRIPTS / "instrucoes_aninhadas.py")
MOD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(MOD)

MOTIVO_GIT_PULADA = ("pasta pulada (.git): não inventariada (instruções e skills de dentro dela não foram "
                     "conferidas)")


class EntradaQueFalha:
    """Dublê de `os.DirEntry`: o `stat` levanta a exceção escolhida para os nomes marcados; o resto vai ao real."""

    def __init__(self, real: os.DirEntry, falhas: dict):
        self._real, self._falhas = real, falhas
        self.name, self.path = real.name, real.path

    def stat(self, *, follow_symlinks: bool = True):
        if self.name in self._falhas:
            raise self._falhas[self.name]
        return self._real.stat(follow_symlinks=follow_symlinks)


def scandir_com_falhas(falhas: dict):
    """Troca o `os.scandir` por um que embrulha cada entrada no dublê (as pastas continuam as de verdade)."""
    real = os.scandir

    @contextlib.contextmanager
    def falso(pasta):
        with real(pasta) as it:
            yield iter([EntradaQueFalha(e, falhas) for e in it])

    return mock.patch.object(os, "scandir", falso)


class Base(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(tempfile.mkdtemp(prefix="aninhadas-1712-"))
        self.addCleanup(shutil.rmtree, self.raiz, ignore_errors=True)

    def criar(self, rel: str, texto: str = "x") -> Path:
        p = self.raiz / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texto, encoding="utf-8")
        return p


class TestL2LstatQueFalha(Base):
    def setUp(self):
        super().setUp()
        self.criar("CLAUDE.md", "instrução")
        self.criar("x/notas.md", "dado")

    def test_oserror_no_lstat_vai_para_nao_lidos_e_o_inventario_sai_parcial(self):
        for exc in (PermissionError(13, "Permission denied"), OSError(5, "Input/output error")):
            with self.subTest(exc=type(exc).__name__), scandir_com_falhas({"x": exc}):
                res = MOD.listar(self.raiz)
                self.assertFalse(res["completo"])
                self.assertEqual(res["nao_lidos"], [{"caminho": "x",
                                                     "motivo": f"entrada sem exame (lstat): {type(exc).__name__}"}])
                self.assertEqual([i["caminho"] for i in res["itens"]["instrucoes"]], ["CLAUDE.md"])

    def test_linha_de_comando_sai_com_codigo_1_quando_ha_entrada_sem_exame(self):
        with scandir_com_falhas({"x": PermissionError(13, "Permission denied")}), \
                contextlib.redirect_stdout(io.StringIO()):
            codigo = MOD.main(["listar", "--raiz", str(self.raiz)])
        self.assertEqual(codigo, 1)

    def test_filenotfound_segue_calado_e_o_inventario_continua_completo(self):
        with scandir_com_falhas({"x": FileNotFoundError(2, "No such file or directory")}):
            res = MOD.listar(self.raiz)
        self.assertTrue(res["completo"])
        self.assertEqual(res["nao_lidos"], [])
        self.assertEqual([i["caminho"] for i in res["itens"]["instrucoes"]], ["CLAUDE.md"])

    @unittest.skipIf(os.name == "nt", "chmod de busca só vale no Linux")
    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "o root atravessa a permissão")
    def test_pasta_sem_permissao_de_busca_de_verdade(self):
        self.criar("proj/.claude/agents/a.md", "agente")
        proj = self.raiz / "proj"
        os.chmod(proj, 0o644)  # lê os nomes, mas não faz lstat dos filhos
        self.addCleanup(os.chmod, proj, 0o755)
        res = MOD.listar(self.raiz)
        self.assertFalse(res["completo"])
        self.assertIn("proj/.claude", [n["caminho"] for n in res["nao_lidos"]])
        self.assertEqual(res["itens"]["agents"], [])


class TestL4GitDaRaiz(Base):
    def setUp(self):
        super().setUp()
        self.criar(".git/HEAD", "ref: refs/heads/main\n")
        self.criar(".git/objects/ab/cd", "objeto")
        self.criar("CLAUDE.md", "instrução")

    def test_padrao_pula_a_git_da_raiz_como_antes(self):
        esperado = [{"caminho": ".git", "motivo": MOTIVO_GIT_PULADA}]
        sem = MOD.listar(self.raiz)
        self.assertEqual(sem["nao_lidos"], esperado)
        self.assertFalse(sem["completo"])
        explicito = MOD.listar(self.raiz, ler_git_da_raiz=False)
        self.assertEqual(json.dumps(sem, sort_keys=True), json.dumps(explicito, sort_keys=True))

    def test_ligado_le_a_git_da_raiz_e_o_inventario_fica_completo(self):
        res = MOD.listar(self.raiz, ler_git_da_raiz=True)
        self.assertTrue(res["completo"])
        self.assertEqual(res["nao_lidos"], [])
        self.assertEqual([i["caminho"] for i in res["itens"]["instrucoes"]], ["CLAUDE.md"])

    def test_agente_e_skill_dentro_da_git_da_raiz_aparecem_so_com_o_argumento(self):
        self.criar(".git/x/.claude/agents/y.md", "agente")
        self.criar(".git/x/.claude/skills/z/SKILL.md", "---\nname: z-skill\n---\n")
        sem = MOD.listar(self.raiz)
        self.assertEqual(sem["itens"]["agents"], [])
        self.assertEqual(sem["itens"]["skills"], [])
        com = MOD.listar(self.raiz, ler_git_da_raiz=True)
        self.assertEqual([i["caminho"] for i in com["itens"]["agents"]], [".git/x/.claude/agents/y.md"])
        self.assertEqual(com["sugestoes"]["negar_agentes"], ["y"])
        self.assertEqual(com["sugestoes"]["negar_skills"], ["z", "z-skill"])

    def test_git_aninhada_e_as_pastas_de_dependencia_seguem_puladas(self):
        for rel in ("sub/.git/HEAD", "node_modules/m/a.js", ".venv/b.py", "venv/c.py",
                    ".git/node_modules/n/d.js", ".git/sub/.git/HEAD"):
            self.criar(rel)
        res = MOD.listar(self.raiz, ler_git_da_raiz=True)
        puladas = sorted(n["caminho"] for n in res["nao_lidos"])
        self.assertEqual(puladas, [".git/node_modules", ".git/sub/.git", ".venv", "node_modules", "sub/.git", "venv"])
        self.assertFalse(res["completo"])

    def test_git_da_raiz_confiavel_tem_prioridade_e_segue_sem_registro(self):
        self.criar(".git/x/.claude/agents/y.md", "agente")
        res = MOD.listar(self.raiz, git_da_raiz_confiavel=True, ler_git_da_raiz=True)
        self.assertEqual(res["nao_lidos"], [])
        self.assertTrue(res["completo"])
        self.assertEqual(res["itens"]["agents"], [])

    def test_so_a_git_com_o_nome_exato_e_lida(self):
        self.criar("GIT/x/.claude/agents/y.md", "agente")  # nome comum: sempre percorrido
        res = MOD.listar(self.raiz, ler_git_da_raiz=True)
        self.assertEqual([i["caminho"] for i in res["itens"]["agents"]], ["GIT/x/.claude/agents/y.md"])

    def test_teto_de_itens_vale_dentro_da_git(self):
        for i in range(10):
            self.criar(f".git/refs/r{i}")
        with mock.patch.object(MOD, "TETO_ITENS", 6):
            res = MOD.listar(self.raiz, ler_git_da_raiz=True)
        self.assertIn("itens", res["limites_atingidos"])
        self.assertFalse(res["completo"])

    def test_teto_de_profundidade_vale_dentro_da_git(self):
        self.criar(".git/a/b/c/d/e.txt")
        with mock.patch.object(MOD, "TETO_PROFUNDIDADE", 3):
            res = MOD.listar(self.raiz, ler_git_da_raiz=True)
        self.assertIn("profundidade", res["limites_atingidos"])
        self.assertIn(".git/a/b/c", [n["caminho"] for n in res["nao_lidos"]])

    def test_linha_de_comando_expoe_a_opcao(self):
        sem = rodar_script("instrucoes_aninhadas.py", "listar", "--raiz", self.raiz)
        self.assertEqual(sem.returncode, 1, sem.stderr)
        self.assertEqual([n["caminho"] for n in json.loads(sem.stdout)["nao_lidos"]], [".git"])
        com = rodar_script("instrucoes_aninhadas.py", "listar", "--raiz", self.raiz, "--ler-git-da-raiz")
        self.assertEqual(com.returncode, 0, com.stderr)
        self.assertTrue(json.loads(com.stdout)["completo"])


class TestPadraoIgualAoDa1711(Base):
    """Árvore fixa e resultado fixo (gravado do código da 1.7.11.1): o padrão não muda um byte do que `listar` dá."""

    NAO_LIDOS = [
        {"caminho": ".git", "motivo": MOTIVO_GIT_PULADA},
        {"caminho": "node_modules", "motivo": "pasta pulada (node_modules): não inventariada (instruções e skills de "
                                              "dentro dela não foram conferidas)"},
        {"caminho": "sub/.git", "motivo": MOTIVO_GIT_PULADA},
    ]
    ITENS = {
        "agents": [{"caminho": ".claude/agents/a.md", "nome": "a",
                    "sha256": "afb812d3ea7146079bebf27a371a3b30d695c8e7a5f532170fca6dc2068267ec"}],
        "codex": [], "commands": [], "configuracoes": [],
        "instrucoes": [{"caminho": "CLAUDE.md",
                        "sha256": "09a3495a655609100da1af3b2619ad5b3f51a59e5b0863c27dd8d363eef3dd97"}],
        "mcp": [], "rules": [], "skills": [],
    }
    SUGESTOES = {"claudeMdExcludes": ["**/projects/*/data/**"], "negacoes": [], "negacoes_agentes": ["Agent(a)"],
                 "negar_agentes": ["a"], "negar_skills": []}

    def setUp(self):
        super().setUp()
        self.criar(".git/x/.claude/agents/y.md", "agente")
        self.criar("sub/.git/HEAD", "x")
        self.criar("node_modules/m/a.js", "x")
        self.criar("CLAUDE.md", "instrucao")
        self.criar(".claude/agents/a.md", "agente")

    def confere(self, res: dict):
        self.assertEqual(res["nao_lidos"], self.NAO_LIDOS)
        self.assertEqual(res["itens"], self.ITENS)
        self.assertEqual(res["sugestoes"], self.SUGESTOES)
        self.assertEqual((res["completo"], res["encontrados"], res["limites_atingidos"]), (False, 2, []))
        for chave in ("agentes_fora_do_padrao", "ligacoes_nao_seguidas", "neutralizar", "nomes_fora_do_padrao"):
            self.assertEqual(res[chave], [], chave)

    def test_sem_o_argumento_o_resultado_e_o_de_antes(self):
        self.confere(MOD.listar(self.raiz))

    def test_com_o_argumento_desligado_o_resultado_e_o_mesmo(self):
        self.confere(MOD.listar(self.raiz, ler_git_da_raiz=False))


if __name__ == "__main__":
    unittest.main()
