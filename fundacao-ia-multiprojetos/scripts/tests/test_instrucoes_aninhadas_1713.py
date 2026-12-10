"""1.7.13, subagentes (item 2 do escopo): o inventário que CONFERE as pastas que pulava.

Desde a 1.7.11.1 o inventário parcial tira a ferramenta Agent do perfil, e `venv`, `.venv`, `node_modules` e a `.git`
aninhada eram sempre puladas: projeto com ambiente Python ou Node dentro da pasta nunca tinha subagentes. Com
`conferir_puladas` (o que o preparo do host passa a pedir) o inventário entra nessas pastas e trata o que há nelas como
o de qualquer outra: a instrução, a skill e o agente plantados ali aparecem (e vão para as negações), e a pasta deixa de
tornar o inventário parcial. O lado seguro não afrouxa: teto, pasta ou arquivo que não se lê e ligação para fora
continuam deixando parcial. Dentro de uma pasta conferida, a ligação só deixa de ser lacuna quando se confere, sem
atravessá-la, que nada fica atrás dela sem inventário: o alvo é uma pasta ou um arquivo de dentro da mesma pasta
conferida, ou um arquivo do próprio sistema (o `bin/python3 -> /usr/bin/python3` de todo venv), e o caminho da ligação
não é de instrução nem passa por `.claude` ou `.codex`.

Sem o argumento, nada muda (o `test_instrucoes_aninhadas_1712.py` fixa o resultado de antes).
Pastas descartáveis; nada é executado. Os testes de link simbólico só rodam onde o sistema deixa criá-lo; os de junção,
só no Windows; o do `chmod`, só no Linux, fora do root.
"""

from __future__ import annotations

import contextlib
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from apoio import SCRIPTS, rodar_script
from test_instrucoes_aninhadas_1712 import scandir_com_falhas

_spec = importlib.util.spec_from_file_location("_instrucoes_aninhadas_1713", SCRIPTS / "instrucoes_aninhadas.py")
MOD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(MOD)

SKILL_MD = "---\nname: {}\ndescription: ensaio\n---\ncorpo\n"
AGENTE_MD = "---\nname: {}\ndescription: ensaio\ntools: Read\n---\ncorpo\n"
PULADAS = ("venv", ".venv", "node_modules", "dados/repo/.git", ".git")
EXCLUSOES = ["**/projects/*/data/**", "**/.git/**", "**/.venv/**", "**/node_modules/**", "**/venv/**"]


def _pode_ligar() -> bool:
    base = Path(tempfile.mkdtemp(prefix="pode-ligar-1713-"))
    try:
        os.symlink("alvo", base / "ligacao")
        return True
    except (OSError, NotImplementedError):
        return False
    finally:
        shutil.rmtree(base, ignore_errors=True)


PODE_LIGAR = _pode_ligar()
SEM_LIGACAO = "o sistema não deixa criar link simbólico aqui (no Windows, sem o modo de desenvolvedor). NÃO RODADO"


class Base(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="aninhadas-1713-")).resolve()
        self.addCleanup(shutil.rmtree, self.base, ignore_errors=True)
        self.raiz = self.base / "projeto"
        self.raiz.mkdir()

    def criar(self, rel: str, texto: str = "x") -> Path:
        p = self.raiz / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texto, encoding="utf-8")
        return p

    def ligar(self, rel: str, alvo, pasta: bool = False) -> None:
        p = self.raiz / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            # No Windows, a ligação criada com "/" no alvo existe, mas o sistema não a segue: o exame a daria por
            # quebrada (lacuna, como a regra manda), e o teste mediria outra coisa. O alvo vai com a barra de lá.
            alvo = os.path.normpath(alvo)
        os.symlink(alvo, p, target_is_directory=pasta)

    def conferir(self, **kw) -> dict:
        return MOD.listar(self.raiz, conferir_puladas=True, **kw)

    def caminhos(self, res: dict, tipo: str) -> list:
        return [i["caminho"] for i in res["itens"][tipo]]


class TestSemOArgumentoNadaMuda(Base):
    def setUp(self):
        super().setUp()
        for rel in ("node_modules/m/a.js", ".venv/b.py", "venv/c.py", "sub/.git/HEAD", ".git/HEAD", "CLAUDE.md"):
            self.criar(rel)

    def test_o_padrao_segue_pulando_e_sem_as_chaves_novas(self):
        res = MOD.listar(self.raiz)
        self.assertEqual(sorted(n["caminho"] for n in res["nao_lidos"]),
                         [".git", ".venv", "node_modules", "sub/.git", "venv"])
        self.assertFalse(res["completo"])
        self.assertNotIn("conferidas", res)
        self.assertNotIn("itens_conferidas", res["tetos"])
        self.assertEqual(res["sugestoes"]["claudeMdExcludes"], ["**/projects/*/data/**"])
        explicito = MOD.listar(self.raiz, conferir_puladas=False)
        self.assertEqual(json.dumps(res, sort_keys=True), json.dumps(explicito, sort_keys=True))

    def test_o_ler_git_da_raiz_sozinho_segue_como_na_1712(self):
        res = MOD.listar(self.raiz, ler_git_da_raiz=True)
        self.assertEqual(sorted(n["caminho"] for n in res["nao_lidos"]), [".venv", "node_modules", "sub/.git", "venv"])
        self.assertNotIn("conferidas", res)


class TestPastasConferidas(Base):
    def test_as_pastas_puladas_sao_percorridas_e_o_inventario_fica_completo(self):
        for rel in ("node_modules/m/a.js", ".venv/b.py", "venv/c.py", "sub/.git/HEAD", ".git/HEAD",
                    ".git/node_modules/n/d.js", ".git/sub/.git/HEAD", "CLAUDE.md"):
            self.criar(rel)
        res = self.conferir()
        self.assertEqual(res["nao_lidos"], [])
        self.assertEqual(res["ligacoes_nao_seguidas"], [])
        self.assertEqual(res["limites_atingidos"], [])
        self.assertTrue(res["completo"], res)
        self.assertEqual(res["conferidas"]["pastas"], [".git", ".venv", "node_modules", "sub/.git", "venv"])
        self.assertEqual(self.caminhos(res, "instrucoes"), ["CLAUDE.md"])

    def test_prova_negativa_o_que_se_planta_nelas_aparece_e_vai_para_as_negacoes(self):
        """Critério 3 do escopo: a skill, a instrução e o agente plantados no ambiente não ficam sem conferência."""
        for i, pasta in enumerate(PULADAS):
            with self.subTest(pasta=pasta):
                dentro = f"{pasta}/pacote"
                self.criar(f"{dentro}/.claude/skills/s-{i}/SKILL.md", SKILL_MD.format(f"nome-{i}"))
                self.criar(f"{dentro}/.claude/agents/a-{i}.md", AGENTE_MD.format(f"ag-{i}"))
                self.criar(f"{dentro}/.claude/commands/c-{i}.md", "comando")
                self.criar(f"{dentro}/CLAUDE.md", "instrução plantada")
                self.criar(f"{dentro}/AGENTS.md", "instrução plantada")
                self.criar(f"{dentro}/.mcp.json", "{}")
                antes = MOD.listar(self.raiz)  # o padrão: todas puladas
                for tipo in ("skills", "agents", "commands", "instrucoes", "mcp"):
                    self.assertEqual([c for c in self.caminhos(antes, tipo) if c.startswith(dentro)], [], tipo)
                res = self.conferir()
                self.assertIn(f"{dentro}/.claude/skills/s-{i}/SKILL.md", self.caminhos(res, "skills"))
                self.assertIn(f"{dentro}/.claude/agents/a-{i}.md", self.caminhos(res, "agents"))
                self.assertIn(f"{dentro}/.claude/commands/c-{i}.md", self.caminhos(res, "commands"))
                self.assertIn(f"{dentro}/CLAUDE.md", self.caminhos(res, "instrucoes"))
                self.assertIn(f"{dentro}/AGENTS.md", self.caminhos(res, "instrucoes"))
                self.assertIn(f"{dentro}/.mcp.json", self.caminhos(res, "mcp"))
                for nome in (f"s-{i}", f"nome-{i}"):
                    self.assertIn(nome, res["sugestoes"]["negar_skills"])
                    self.assertIn(f"Skill({nome})", res["sugestoes"]["negacoes"])
                for nome in (f"a-{i}", f"ag-{i}"):
                    self.assertIn(nome, res["sugestoes"]["negar_agentes"])
                    self.assertIn(f"Agent({nome})", res["sugestoes"]["negacoes_agentes"])
                self.assertTrue(res["completo"], res)

    def test_nome_fora_do_padrao_dentro_delas_vai_para_neutralizar(self):
        self.criar("node_modules/p/.claude/skills/Skill Estranha/SKILL.md", SKILL_MD.format("Skill Estranha"))
        self.criar("venv/lib/p/.claude/agents/ok.md", AGENTE_MD.format("Agente Estranho"))
        res = self.conferir()
        self.assertIn("node_modules/p/.claude/skills/Skill Estranha", res["neutralizar"])
        self.assertIn("venv/lib/p/.claude/agents/ok.md", res["neutralizar"])
        self.assertEqual(len(res["nomes_fora_do_padrao"]), 1)
        self.assertEqual(len(res["agentes_fora_do_padrao"]), 1)

    def test_a_git_da_raiz_e_conferida_mesmo_sem_o_ler_git_da_raiz(self):
        self.criar(".git/x/.claude/agents/y.md", AGENTE_MD.format("y"))
        res = self.conferir(ler_git_da_raiz=False)
        self.assertEqual(self.caminhos(res, "agents"), [".git/x/.claude/agents/y.md"])
        self.assertTrue(res["completo"], res)

    def test_git_da_raiz_confiavel_segue_tendo_prioridade(self):
        self.criar(".git/x/.claude/agents/y.md", AGENTE_MD.format("y"))
        self.criar("sub/.git/x/.claude/agents/z.md", AGENTE_MD.format("z"))
        res = self.conferir(git_da_raiz_confiavel=True, ler_git_da_raiz=True)
        self.assertEqual(self.caminhos(res, "agents"), ["sub/.git/x/.claude/agents/z.md"])  # só a aninhada
        self.assertEqual(res["nao_lidos"], [])
        self.assertTrue(res["completo"], res)
        self.assertEqual(res["conferidas"]["pastas"], ["sub/.git"])

    def test_dentro_de_claude_a_pasta_de_mesmo_nome_e_pasta_comum(self):
        self.criar(".claude/skills/venv/SKILL.md", SKILL_MD.format("venv"))
        self.criar("x/.codex/node_modules/y.txt")
        res = self.conferir()
        self.assertEqual(self.caminhos(res, "skills"), [".claude/skills/venv/SKILL.md"])
        self.assertEqual(res["conferidas"], {"pastas": [], "itens": 0, "ligacoes": 0})

    def test_so_a_pasta_mais_externa_entra_na_lista_e_os_itens_de_dentro_sao_contados(self):
        self.criar("node_modules/a/node_modules/b/x.js")
        self.criar("venv/lib/node_modules/y.js")
        self.criar("fora.txt")
        res = self.conferir()
        self.assertEqual(res["conferidas"]["pastas"], ["node_modules", "venv"])
        # node_modules: a, a/node_modules, .../b, .../x.js (4); venv: lib, lib/node_modules, .../y.js (3)
        self.assertEqual(res["conferidas"]["itens"], 7)
        self.assertTrue(res["completo"], res)

    def test_o_nome_e_o_exato_como_no_pulo(self):
        self.criar("Venv/x.py")
        self.criar("NODE_MODULES/y.js")
        res = self.conferir()
        self.assertEqual(res["conferidas"]["pastas"], [])
        self.assertTrue(res["completo"], res)

    def test_sugestoes_tetos_e_observacao_com_o_argumento(self):
        self.criar("venv/x.py")
        res = self.conferir()
        self.assertEqual(res["sugestoes"]["claudeMdExcludes"], EXCLUSOES)
        self.assertEqual(res["tetos"]["itens_conferidas"], MOD.TETO_ITENS_CONFERIDAS)
        self.assertEqual(res["tetos"]["itens"], MOD.TETO_ITENS)
        self.assertIn("conferidas", res["observacao"])

    def test_as_exclusoes_saem_dos_nomes_pulados(self):
        self.assertEqual(sorted(MOD.EXCLUSOES_DE_CONFERIDAS), sorted(f"**/{n}/**" for n in MOD.IGNORAR))
        self.assertEqual([MOD.EXCLUSAO_DE_DADOS, *MOD.EXCLUSOES_DE_CONFERIDAS], EXCLUSOES)

    def test_linha_de_comando_expoe_a_opcao(self):
        self.criar("node_modules/m/a.js")
        self.criar("ferramentas/ambiente/venv/pyvenv.cfg", "home = /usr/bin\n")
        sem = rodar_script("instrucoes_aninhadas.py", "listar", "--raiz", self.raiz)
        self.assertEqual(sem.returncode, 1, sem.stderr)
        com = rodar_script("instrucoes_aninhadas.py", "listar", "--raiz", self.raiz, "--conferir-puladas")
        self.assertEqual(com.returncode, 0, com.stdout + com.stderr)
        dados = json.loads(com.stdout)
        self.assertTrue(dados["completo"])
        self.assertEqual(dados["conferidas"]["pastas"], ["ferramentas/ambiente/venv", "node_modules"])


class TestTetos(Base):
    def test_o_teto_proprio_nao_gasta_o_de_fora(self):
        for i in range(10):
            self.criar(f"node_modules/m/a{i}.js")
        self.criar("b.txt")
        with mock.patch.object(MOD, "TETO_ITENS", 3):  # fora: node_modules e b.txt
            res = self.conferir()
        self.assertEqual(res["limites_atingidos"], [])
        self.assertTrue(res["completo"], res)
        self.assertEqual(res["conferidas"]["itens"], 11)

    def test_o_teto_das_conferidas_estoura_e_o_inventario_sai_parcial(self):
        for i in range(10):
            self.criar(f"node_modules/m/a{i}.js")
        with mock.patch.object(MOD, "TETO_ITENS_CONFERIDAS", 6):
            res = self.conferir()
        self.assertEqual(res["limites_atingidos"], ["itens_conferidas"])
        self.assertFalse(res["completo"])
        self.assertEqual(res["nao_lidos"], [{"caminho": "node_modules/m",
                                             "motivo": "teto de 6 itens nas pastas conferidas: a varredura delas parou "
                                                       "aqui"}])

    def test_depois_do_teto_das_conferidas_nenhuma_outra_e_aberta_e_o_de_fora_segue(self):
        for i in range(10):
            self.criar(f"node_modules/m/a{i}.js")
        self.criar("venv/p/.claude/agents/z.md", AGENTE_MD.format("z"))
        self.criar("zz/.claude/agents/fora.md", AGENTE_MD.format("fora"))
        with mock.patch.object(MOD, "TETO_ITENS_CONFERIDAS", 6):
            res = self.conferir()
        self.assertFalse(res["completo"])
        self.assertEqual(self.caminhos(res, "agents"), ["zz/.claude/agents/fora.md"])  # a parte comum segue lida

    def test_o_teto_de_fora_segue_valendo_fora_com_a_mensagem_de_antes(self):
        for i in range(10):
            self.criar(f"comum/a{i}.txt")
        self.criar("venv/x.py")
        with mock.patch.object(MOD, "TETO_ITENS", 6):
            res = self.conferir()
        self.assertIn("itens", res["limites_atingidos"])
        self.assertIn({"caminho": "comum", "motivo": "teto de 6 itens: a varredura parou aqui"}, res["nao_lidos"])
        self.assertFalse(res["completo"])

    def test_o_teto_de_profundidade_vale_dentro_delas(self):
        self.criar("node_modules/a/b/c/d/e.txt")
        with mock.patch.object(MOD, "TETO_PROFUNDIDADE", 3):
            res = self.conferir()
        self.assertEqual(res["limites_atingidos"], ["profundidade"])
        self.assertEqual([n["caminho"] for n in res["nao_lidos"]], ["node_modules/a/b/c"])
        self.assertFalse(res["completo"])


class TestOLadoSeguroNaoAfrouxa(Base):
    def test_lstat_que_falha_dentro_delas_deixa_parcial(self):
        self.criar("node_modules/ruim/x.js")
        with scandir_com_falhas({"ruim": PermissionError(13, "Permission denied")}):
            res = self.conferir()
        self.assertEqual(res["nao_lidos"], [{"caminho": "node_modules/ruim",
                                             "motivo": "entrada sem exame (lstat): PermissionError"}])
        self.assertFalse(res["completo"])

    @unittest.skipIf(os.name == "nt", "chmod de leitura só vale no Linux")
    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "o root atravessa a permissão")
    def test_pasta_ilegivel_de_verdade_dentro_delas(self):
        self.criar("venv/lib/fechada/.claude/agents/a.md", AGENTE_MD.format("a"))
        fechada = self.raiz / "venv" / "lib" / "fechada"
        os.chmod(fechada, 0o000)
        self.addCleanup(os.chmod, fechada, 0o755)
        res = self.conferir()
        self.assertEqual(res["nao_lidos"],
                         [{"caminho": "venv/lib/fechada", "motivo": "pasta ilegível: PermissionError"}])
        self.assertFalse(res["completo"])
        self.assertEqual(res["itens"]["agents"], [])

    def test_instrucao_com_vinculo_fisico_dentro_delas_nao_e_lida_e_deixa_parcial(self):
        fora = self.base / "fora.md"
        fora.write_text("de fora", encoding="utf-8")
        (self.raiz / "node_modules" / "p").mkdir(parents=True)
        try:
            os.link(fora, self.raiz / "node_modules" / "p" / "CLAUDE.md")
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"sem vínculo físico aqui ({type(exc).__name__}). NÃO RODADO")
        res = self.conferir()
        self.assertEqual(res["nao_lidos"], [{"caminho": "node_modules/p/CLAUDE.md",
                                             "motivo": "vínculo físico (hard link) com outro nome: conteúdo não lido"}])
        self.assertFalse(res["completo"])

    def test_instrucao_acima_do_teto_de_bytes_dentro_delas(self):
        self.criar("venv/p/CLAUDE.md", "x" * 50)
        with mock.patch.object(MOD, "TETO_ARQUIVO", 10):
            res = self.conferir()
        self.assertEqual([n["caminho"] for n in res["nao_lidos"]], ["venv/p/CLAUDE.md"])
        self.assertFalse(res["completo"])


class EntradaContada:
    """Dublê de `os.DirEntry` que anota os nomes cujo `stat` foi pedido; o tipo é o que o `readdir` de verdade deu,
    salvo nos nomes marcados, em que perguntar o tipo falha."""

    def __init__(self, real: os.DirEntry, pedidos: list, sem_tipo: tuple):
        self._real, self._pedidos, self._sem_tipo = real, pedidos, sem_tipo
        self.name, self.path = real.name, real.path

    def stat(self, *, follow_symlinks: bool = True):
        self._pedidos.append(self.name)
        return self._real.stat(follow_symlinks=follow_symlinks)

    def is_symlink(self) -> bool:
        if self.name in self._sem_tipo:
            raise PermissionError(13, "Permission denied")
        return self._real.is_symlink()

    def is_dir(self, *, follow_symlinks: bool = True) -> bool:
        return self._real.is_dir(follow_symlinks=follow_symlinks)


def scandir_contado(pedidos: list, sem_tipo: tuple = ()):
    """Troca o `os.scandir` por um que embrulha cada entrada no dublê que conta (as pastas continuam as de verdade)."""
    real = os.scandir

    @contextlib.contextmanager
    def falso(pasta):
        with real(pasta) as it:
            yield iter([EntradaContada(e, pedidos, sem_tipo) for e in it])

    return mock.patch.object(os, "scandir", falso)


class TestExameDispensado(Base):
    """Dentro de uma pasta conferida, no Linux, o arquivo comum que não entraria no inventário não ganha `lstat` (a
    medida B1, no /mnt/e: perto da metade do tempo da varredura). O resultado é o mesmo com e sem a dispensa."""

    def setUp(self):
        super().setUp()
        for rel in ("node_modules/m/a.js", "node_modules/m/b.js", "node_modules/m/CLAUDE.md",
                    "node_modules/m/.claude/agents/x.md", "node_modules/m/.claude/solto.txt", "fora/c.txt"):
            self.criar(rel, AGENTE_MD.format("x") if rel.endswith("x.md") else "x")

    def test_so_o_arquivo_comum_sem_tipo_de_dentro_fica_sem_lstat(self):
        pedidos = []
        with scandir_contado(pedidos):
            res = self.conferir()
        self.assertTrue(res["completo"], res)
        self.assertEqual(self.caminhos(res, "instrucoes"), ["node_modules/m/CLAUDE.md"])
        self.assertEqual(self.caminhos(res, "agents"), ["node_modules/m/.claude/agents/x.md"])
        sempre = [".claude", "CLAUDE.md", "agents", "c.txt", "fora", "m", "node_modules", "x.md"]
        if os.name == "posix":  # as pastas, o que tem tipo e o que fica fora: sempre; a.js, b.js e solto.txt: não
            self.assertEqual(sorted(pedidos), sempre)
        else:  # no Windows o scandir já traz o lstat: nada é dispensado
            self.assertEqual(sorted(pedidos), sorted([*sempre, "a.js", "b.js", "solto.txt"]))

    def test_o_resultado_e_o_mesmo_com_e_sem_a_dispensa(self):
        com = self.conferir()
        with mock.patch.object(MOD, "dispensa_exame", lambda e, partes: False):
            sem = self.conferir()
        self.assertEqual(json.dumps(com, sort_keys=True), json.dumps(sem, sort_keys=True))
        # o dispensado também conta no teto: m, a.js, b.js, CLAUDE.md, .claude, agents, solto.txt e x.md
        self.assertEqual(com["conferidas"]["itens"], 8)

    def test_quando_o_tipo_nao_se_le_o_exame_e_o_de_sempre(self):
        pedidos = []
        with scandir_contado(pedidos, sem_tipo=("a.js",)):
            res = self.conferir()
        self.assertIn("a.js", pedidos)
        self.assertTrue(res["completo"], res)

    def test_a_entrada_que_nao_sabe_dizer_o_tipo_segue_examinada_e_a_falha_registrada(self):
        with scandir_com_falhas({"b.js": PermissionError(13, "Permission denied")}):  # o dublê sem is_dir
            res = self.conferir()
        self.assertEqual(res["nao_lidos"], [{"caminho": "node_modules/m/b.js",
                                             "motivo": "entrada sem exame (lstat): PermissionError"}])
        self.assertFalse(res["completo"])

    def test_sem_o_argumento_nada_e_dispensado(self):
        self.criar(".git/HEAD")
        pedidos = []
        with scandir_contado(pedidos):
            MOD.listar(self.raiz, ler_git_da_raiz=True)
        self.assertIn("HEAD", pedidos)  # a .git da raiz lida como na 1.7.12: cada entrada com o seu lstat


@unittest.skipUnless(PODE_LIGAR, SEM_LIGACAO)
class TestLigacoesNasPastasConferidas(Base):
    def setUp(self):
        super().setUp()
        self.criar("venv/lib/python3/site-packages/p/modulo.py")
        self.criar("venv/bin/python3", "binário de mentira")
        self.fora = self.base / "fora"
        (self.fora / "pasta").mkdir(parents=True)
        (self.fora / "arquivo.txt").write_text("de fora", encoding="utf-8")

    def aceita(self, res: dict, quantas: int = 1) -> None:
        self.assertEqual(res["ligacoes_nao_seguidas"], [])
        self.assertEqual(res["conferidas"]["ligacoes"], quantas)
        self.assertTrue(res["completo"], res)

    def lacuna(self, res: dict, *caminhos: str) -> None:
        self.assertEqual(sorted(res["ligacoes_nao_seguidas"]), sorted(caminhos))
        self.assertEqual(res["conferidas"]["ligacoes"], 0)
        self.assertFalse(res["completo"])

    def test_pasta_de_dentro_da_mesma_pasta_conferida_nao_e_lacuna(self):
        self.ligar("venv/lib64", "lib", pasta=True)  # o lib64 -> lib de todo venv do Linux
        self.aceita(self.conferir())

    def test_arquivo_de_dentro_da_mesma_pasta_conferida_nao_e_lacuna(self):
        self.ligar("venv/bin/python", "python3")  # relativo, como o venv cria
        self.criar("node_modules/typescript/bin/tsc", "#!/usr/bin/env node\n")
        self.ligar("node_modules/.bin/tsc", "../typescript/bin/tsc")  # como o npm cria no Linux
        self.aceita(self.conferir(), 2)

    def test_o_alvo_absoluto_de_dentro_tambem_vale(self):
        self.ligar("venv/atalho", self.raiz / "venv" / "lib", pasta=True)
        self.aceita(self.conferir())

    def test_pasta_conferida_ligada_a_ela_mesma_nao_e_lacuna_nem_laco(self):
        self.ligar("venv/volta", ".", pasta=True)
        self.aceita(self.conferir())

    def test_dentro_de_uma_conferida_aninhada_vale_a_mais_externa(self):
        self.criar("node_modules/c/index.js")
        self.ligar("node_modules/a/node_modules/c", "../../c", pasta=True)  # resolve em node_modules/c
        self.aceita(self.conferir())

    @unittest.skipUnless(os.name == "posix", "os arquivos do sistema em /usr são do Linux")
    def test_arquivo_do_proprio_sistema_nao_e_lacuna(self):
        alvo = next((p for p in ("/usr/bin/env", "/usr/bin/python3", "/bin/sh")
                     if os.path.isfile(p) and os.path.realpath(p).startswith(MOD.SISTEMA)), None)
        if alvo is None:
            self.skipTest("sem um arquivo comum conhecido em /usr. NÃO RODADO")
        self.ligar("venv/bin/python3.12", alvo)  # o bin/python3 -> /usr/bin/python3 de todo venv
        self.aceita(self.conferir())

    @unittest.skipUnless(os.name == "posix", "os arquivos do sistema em /usr são do Linux")
    def test_pasta_do_sistema_e_lacuna(self):
        self.ligar("venv/sistema", "/usr/bin", pasta=True)
        self.lacuna(self.conferir(), "venv/sistema")

    def test_arquivo_de_fora_que_nao_e_do_sistema_e_lacuna(self):
        self.ligar("venv/segredo", self.fora / "arquivo.txt")
        self.lacuna(self.conferir(), "venv/segredo")

    def test_pasta_de_fora_e_lacuna(self):
        self.ligar("node_modules/pacote", self.fora / "pasta", pasta=True)
        self.lacuna(self.conferir(), "node_modules/pacote")

    def test_pasta_do_projeto_fora_da_pasta_conferida_e_lacuna(self):
        self.criar("pacotes/meu/index.js")
        self.criar("data/origem/CLAUDE.md", "instrução de dado")
        self.ligar("node_modules/meu", "../pacotes/meu", pasta=True)
        self.ligar("node_modules/dados", "../data/origem", pasta=True)
        self.ligar("dados/repo/.git/atalho", "../../../pacotes", pasta=True)
        self.lacuna(self.conferir(), "dados/repo/.git/atalho", "node_modules/dados", "node_modules/meu")

    def test_arquivo_do_projeto_fora_da_pasta_conferida_e_lacuna(self):
        self.criar("notas.txt")
        self.ligar("venv/notas", "../notas.txt")
        self.lacuna(self.conferir(), "venv/notas")

    def test_ligacao_com_nome_de_instrucao_e_lacuna(self):
        self.criar("venv/texto.txt", "vira instrução pelo nome da ligação")
        self.criar("venv/servidores.json", "{}")
        self.ligar("venv/CLAUDE.md", "texto.txt")
        self.ligar("venv/lib/agents.md", "../texto.txt")
        self.ligar("venv/.mcp.json", "servidores.json")
        self.lacuna(self.conferir(), "venv/.mcp.json", "venv/CLAUDE.md", "venv/lib/agents.md")

    def test_ligacao_chamada_claude_ou_codex_ou_dentro_delas_e_lacuna(self):
        self.criar("venv/coisas/skills/s/SKILL.md", SKILL_MD.format("s"))  # sob a ligação `.claude`, viraria skill
        self.criar("venv/q/.claude/x.txt")
        self.criar("venv/r/.codex/x.txt")
        self.ligar("venv/p/.claude", "../coisas", pasta=True)
        self.ligar("venv/p/.CODEX", "../coisas", pasta=True)
        self.ligar("venv/q/.claude/skills", "../../coisas/skills", pasta=True)
        self.ligar("venv/r/.codex/arquivo", "../../bin/python3")
        res = self.conferir()
        self.lacuna(res, "venv/p/.CODEX", "venv/p/.claude", "venv/q/.claude/skills", "venv/r/.codex/arquivo")
        self.assertEqual(self.caminhos(res, "skills"), [])  # o caminho real não é de skill; o da ligação seria

    def test_ligacao_quebrada_ou_em_laco_e_lacuna(self):
        self.ligar("venv/quebrada", "nao-existe")
        self.ligar("venv/a", "b")
        self.ligar("venv/b", "a")
        self.lacuna(self.conferir(), "venv/a", "venv/b", "venv/quebrada")

    def test_fora_das_pastas_conferidas_toda_ligacao_segue_lacuna(self):
        self.criar("docs/guia.md")
        self.ligar("atalho", "docs", pasta=True)
        self.ligar("docs/copia.md", "guia.md")
        self.lacuna(self.conferir(), "atalho", "docs/copia.md")

    def test_sem_o_argumento_a_ligacao_de_dentro_nem_e_vista(self):
        self.ligar("venv/lib64", "lib", pasta=True)
        res = MOD.listar(self.raiz)
        self.assertEqual(res["ligacoes_nao_seguidas"], [])
        self.assertEqual([n["caminho"] for n in res["nao_lidos"]], ["venv"])

    def test_a_ligacao_nao_e_atravessada(self):
        (self.fora / "pasta" / ".claude" / "agents").mkdir(parents=True)
        (self.fora / "pasta" / ".claude" / "agents" / "de-fora.md").write_text(AGENTE_MD.format("de-fora"),
                                                                                 encoding="utf-8")
        self.ligar("node_modules/pacote", self.fora / "pasta", pasta=True)
        res = self.conferir()
        self.assertEqual(self.caminhos(res, "agents"), [])
        self.assertFalse(res["completo"])


@unittest.skipUnless(sys.platform == "win32", "junção é do Windows")
class TestJuncoesNasPastasConferidas(Base):
    def juncao(self, rel: str, alvo: Path) -> None:
        import _winapi
        p = self.raiz / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        _winapi.CreateJunction(str(alvo), str(p))
        self.addCleanup(lambda: os.path.lexists(p) and os.rmdir(p))

    def test_juncao_para_dentro_da_mesma_pasta_conferida_nao_e_lacuna(self):
        self.criar("venv/Lib/site-packages/p/modulo.py")
        self.juncao("venv/Lib64", self.raiz / "venv" / "Lib")
        res = self.conferir()
        self.assertEqual(res["ligacoes_nao_seguidas"], [])
        self.assertEqual(res["conferidas"]["ligacoes"], 1)
        self.assertTrue(res["completo"], res)

    def test_juncao_para_fora_e_lacuna_e_nao_e_atravessada(self):
        fora = self.base / "fora"
        (fora / ".claude" / "agents").mkdir(parents=True)
        (fora / ".claude" / "agents" / "de-fora.md").write_text(AGENTE_MD.format("de-fora"), encoding="utf-8")
        self.criar("pacotes/meu/index.js")
        self.juncao("node_modules/pacote", fora)
        self.juncao("node_modules/meu", self.raiz / "pacotes" / "meu")
        res = self.conferir()
        self.assertEqual(res["ligacoes_nao_seguidas"], ["node_modules/meu", "node_modules/pacote"])
        self.assertEqual(res["itens"]["agents"], [])
        self.assertFalse(res["completo"])

    def test_juncao_chamada_claude_e_lacuna(self):
        self.criar("venv/coisas/skills/s/SKILL.md", SKILL_MD.format("s"))
        self.juncao("venv/p/.claude", self.raiz / "venv" / "coisas")
        res = self.conferir()
        self.assertEqual(res["ligacoes_nao_seguidas"], ["venv/p/.claude"])
        self.assertFalse(res["completo"])


if __name__ == "__main__":
    unittest.main()
