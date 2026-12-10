"""1.7.13, subagentes (item 2 do escopo): o preparo do host confere por dentro as pastas que o inventário pulava.

Desde a 1.7.11.1 o projeto com o inventário das instruções aninhadas parcial sai sem a ferramenta Agent, e `venv`,
`.venv`, `node_modules` e a `.git` aninhada eram sempre puladas: quatro dos sete projetos em uso abriam sem subagentes,
com o ambiente Python, o Node ou a cópia de um repositório dentro da pasta. O inventário em si é provado em
`test_instrucoes_aninhadas_1713.py`, `test_instrucoes_aninhadas_1713_ligacoes.py` (a regra de ligação do projeto) e
`test_instrucoes_aninhadas_1713_linhas.py` (as linhas de leitura). Aqui, o que o preparo faz com ele:
- o projeto com essa forma tem o inventário completo, o preparo não tira a Agent e a abertura não recusa;
- prova negativa (critério 3 do escopo): a skill, o agente e a instrução plantados no ambiente aparecem; a skill e o
  agente vão para os nomes a negar, e a abertura recusa até o registro os trazer; o nome que o registro não aceita vai
  para `neutralizar`; a instrução é calada pelo `claudeMdExcludes` do perfil do Ubuntu, que a conferência do perfil
  exige;
- o lado seguro não afrouxa: a ligação para uma pasta de ambiente que o caminho dela não nomeia ou para uma pasta em
  `data`, a ligação para a casa do usuário, para outro projeto ou para outro disco, o laço para a própria pasta do
  projeto, a pasta funda demais e a pasta que não se lê continuam deixando parcial, tirando a Agent no preparo e
  recusando a abertura com a Agent aberta, dizendo qual item ficou de fora e por quê; a ligação para arquivo ou pasta
  comum do projeto, para arquivo do sistema, ou com o nome de uma pasta de ambiente no caminho para pasta do projeto,
  é conferida e não deixa parcial (só no Ubuntu);
- o que o preparo pede ao inventário (`opcoes_do_host`: no Ubuntu, a regra de ligação do projeto, os tetos do host e
  as linhas; no Windows, só as de antes) e o que mostra ao titular: o motivo de cada ligação não aceita, o aviso a
  partir de 80% de um teto, o comando só do projeto na recusa da abertura e a linha de espera do preparo;
- o perfil do Windows não muda.
Os testes do instalar-projeto só rodam no Linux (a área é do Ubuntu); os de link simbólico, onde o sistema deixa
criá-lo; os de junção, no Windows. Pastas descartáveis e dados fictícios; nada é executado.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

from apoio import SKILL, pasta_funda
from test_host_projeto_apoio import LINUX, carregar_preparo, ficha_de_ensaio, gravar_ficha_na_caixa
from test_host_projeto_area import _Base as _BaseDaArea
from test_instrucoes_aninhadas_1713 import PODE_LIGAR, SEM_LIGACAO

SKILL_MD = "---\nname: {}\ndescription: ensaio\n---\ncorpo\n"
AGENTE_MD = "---\nname: {}\ndescription: ensaio\ntools: Read\n---\ncorpo\n"
DADOS = "**/projects/*/data/**"
CONFERIDAS = ["**/.git/**", "**/.venv/**", "**/node_modules/**", "**/venv/**"]
# A forma medida em 03/12/2026 no projeto que abria sem a Agent: o ambiente Python numa subpasta de ferramentas, o
# node_modules na raiz do projeto e a .git de um repositório copiado para a pasta de dados (mais a .git do projeto).
AMBIENTE = ("ferramentas/ambiente/venv/pyvenv.cfg", "ferramentas/ambiente/venv/Lib/site-packages/pacote/modulo.py",
            "ferramentas/ambiente/venv/Scripts/python.exe", "node_modules/pacote/index.js",
            "node_modules/.bin/ferramenta.cmd", "data/leis/.git/HEAD", "data/leis/.git/objects/ab/cdef", ".git/HEAD",
            ".venv/pyvenv.cfg")
PASTAS = [".git", ".venv", "data/leis/.git", "ferramentas/ambiente/venv", "node_modules"]
LUGARES = ("ferramentas/ambiente/venv/Lib/site-packages/pacote", "node_modules/pacote", "data/leis/.git/modules/x",
           ".venv/lib/p")


def escrever(pasta: Path, rel: str, texto: str = "x\n") -> None:
    alvo = pasta.joinpath(*rel.split("/"))
    alvo.parent.mkdir(parents=True, exist_ok=True)
    alvo.write_text(texto, encoding="utf-8", newline="\n")


def com_ambiente(projeto: Path) -> None:
    for rel in AMBIENTE:
        escrever(projeto, rel)


class Base(unittest.TestCase):
    def setUp(self):
        self.m = carregar_preparo()
        self.base = Path(tempfile.mkdtemp(prefix="subagentes-1713-")).resolve()
        self.addCleanup(shutil.rmtree, self.base, ignore_errors=True)
        self.raiz = self.base / "Fundacao Ensaio"
        for nome in ("caso-real", "lab-a"):
            (self.raiz / "projects" / nome).mkdir(parents=True)
        self.proj = self.raiz / "projects" / "caso-real"
        self.origem = self.base / "Origem Registrada"
        self.origem.mkdir()

    def inventario(self, **kw) -> dict:
        return self.m.aninhadas_fora_do_registro(self.raiz, "caso-real", **kw)

    def abertura(self, agente_aberto: bool = True) -> tuple:
        return self.m._aninhadas_na_abertura(self.raiz, "caso-real", agente_aberto)

    def no_relatorio(self, res: dict) -> dict:
        return self.m._com_aninhadas({"avisos": []}, res)


class ProjetoComAmbienteTemSubagentes(Base):
    def test_inventario_completo_a_agent_fica_e_a_abertura_nao_recusa(self):
        com_ambiente(self.proj)
        res = self.inventario()
        self.assertTrue(res["conferido"])
        self.assertTrue(res["completo"], res)
        self.assertIsNone(res["parcial"], res)
        self.assertEqual(res["lacunas"], [])
        self.assertEqual(res["avisos"], [])
        self.assertEqual(res["conferidas"]["pastas"], PASTAS)
        self.assertGreaterEqual(res["conferidas"]["itens"], len(AMBIENTE))
        relatorio = self.no_relatorio(res)
        self.assertFalse(relatorio["sem_agente"])  # é o que o instalar-projeto usa para tirar ou deixar a Agent
        self.assertEqual(relatorio["avisos"], [])
        self.assertEqual(self.abertura(True), ([], []))

    def test_o_preparo_pede_ao_inventario_a_conferencia_das_puladas(self):
        vistos = {}
        real = self.m._carregar_script("instrucoes_aninhadas").listar

        def espiao(pasta, **kw):
            vistos.update(kw)
            return real(pasta, **kw)

        with unittest.mock.patch.object(self.m._carregar_script("instrucoes_aninhadas"), "listar", espiao):
            self.inventario()
        self.assertIs(vistos.get("conferir_puladas"), True)
        self.assertNotIn("git_da_raiz_confiavel", vistos)  # a .git da pasta do projeto nunca é a "confiável"

    def test_a_pasta_vazia_que_o_sandbox_deixa_nao_tira_mais_a_agent(self):
        """O sandbox deixa `node_modules` vazia na pasta do projeto (o `conferir-abertura --limpar` a apaga, mas só na
        abertura seguinte): antes, enquanto ela estivesse ali, o inventário saía parcial."""
        (self.proj / "node_modules").mkdir()
        res = self.inventario()
        self.assertTrue(res["completo"], res)
        self.assertEqual(res["conferidas"], {"pastas": ["node_modules"], "itens": 0, "ligacoes": 0})


class ProvaNegativa(Base):
    """Critério 3 do escopo: o que se planta dentro do ambiente aparece no inventário. O nome que o registro aceita é
    negado no perfil; o que ele não aceita recusa a abertura até o arquivo sair; o agente de nome incerto não é negado
    nem tirado: conta como inventário parcial, e o perfil sai sem a Agent (revisão de segurança da 1.7.13, B1)."""

    def test_skill_e_agente_plantados_recusam_a_abertura_ate_o_registro_os_trazer(self):
        com_ambiente(self.proj)
        self.m.registrar_projeto(self.raiz, "caso-real", [str(self.origem)])
        self.assertEqual(self.abertura(True), ([], []))
        for i, lugar in enumerate(LUGARES):
            with self.subTest(lugar=lugar):
                escrever(self.proj, f"{lugar}/.claude/skills/s-{i}/SKILL.md", SKILL_MD.format(f"nome-{i}"))
                escrever(self.proj, f"{lugar}/.claude/agents/a-{i}.md", AGENTE_MD.format(f"ag-{i}"))
                res = self.inventario()
                self.assertTrue(res["completo"], res)
                self.assertEqual(res["skills"], [f"nome-{i}", f"s-{i}"])
                self.assertEqual(res["agentes"], [f"a-{i}", f"ag-{i}"])
                self.assertEqual(len(res["avisos_de_recusa"]), 1, res)
                for nome in (f"skill s-{i}", f"skill nome-{i}", f"agente a-{i}", f"agente ag-{i}", "FORA do registro"):
                    self.assertIn(nome, res["avisos_de_recusa"][0])
                problemas, _ = self.abertura(True)
                self.assertEqual(len(problemas), 1, problemas)
                self.assertIn("a abertura não segue", problemas[0])
                self.assertEqual(self.abertura(False)[0], problemas)  # recusa com ou sem a Agent: o nome falta
                self.inventario(registrar=True)  # o --registrar-aninhadas do preparo
                self.assertEqual(self.abertura(True), ([], []))
        vagas = self.m.vagas_do_registro(self.m.ler_projetos_host(self.raiz), "caso-real")
        perfil = self.m.perfil_wsl(raiz=r"E:\Fundacao Exemplo", projeto="caso-real", outros_projetos=["lab-a"],
                                   perfil_windows=r"C:\Perfis\titular", negar=vagas["negar"],
                                   negar_agente=vagas["negar_agente"])
        for i in range(len(LUGARES)):  # o perfil do preparo seguinte nega cada nome
            for regra in (f"Skill(s-{i})", f"Skill(nome-{i})", f"Agent(a-{i})", f"Agent(ag-{i})"):
                self.assertIn(regra, perfil["permissions"]["deny"])

    def test_nome_que_o_registro_nao_aceita_vai_para_neutralizar(self):
        escrever(self.proj, "node_modules/p/.claude/skills/Skill Estranha/SKILL.md", SKILL_MD.format("Skill Estranha"))
        escrever(self.proj, "venv/lib/p/.claude/agents/general-purpose.md", AGENTE_MD.format("general-purpose"))
        res = self.inventario()
        self.assertIn("node_modules/p/.claude/skills/Skill Estranha", res["neutralizar"])
        self.assertIn("venv/lib/p/.claude/agents/general-purpose.md", res["neutralizar"])
        self.assertEqual((res["skills"], res["agentes"]), ([], []))  # nenhum dos dois vai para o registro
        problemas, _ = self.abertura(True)
        self.assertTrue(any("neutralize" in p and "general-purpose" in p for p in problemas), problemas)

    def test_agente_de_nome_incerto_tira_a_agent_e_recusa_a_abertura_com_ela(self):
        """Revisão de segurança da 1.7.13 (B1): o agente aninhado com o cabeçalho fora da forma simples (aqui, a chave
        entre aspas) é visto, mas o nome com que o Claude Code o carregaria não se sabe: pode ser o de um agente
        embutido, e nenhuma negação pelo nome o cobre. O inventário segue completo (o arquivo foi lido) e o preparo o
        trata como o parcial: o perfil sai sem a Agent, e a abertura com a Agent aberta recusa. Vale em pasta conferida
        e em pasta comum. O nome fora do padrão, mas CONHECIDO, segue só com o aviso de neutralizar, como antes."""
        self.m.registrar_projeto(self.raiz, "caso-real", [str(self.origem)])
        for lugar in ("node_modules/p", "venv/lib/p", "data"):
            with self.subTest(lugar=lugar):
                arquivo = f"{lugar}/.claude/agents/ajudante.md"
                escrever(self.proj, arquivo, '---\n"name": general-purpose\ndescription: ensaio\n---\ncorpo\n')
                res = self.inventario(registrar=True)  # o nome do arquivo (ajudante) vai ao registro; o incerto, não
                self.assertTrue(res["completo"], res)
                self.assertEqual(res["agentes_de_nome_incerto"], [arquivo])
                self.assertIn(arquivo, res["neutralizar"])
                for trecho in ("nome incerto", arquivo, "forma simples"):
                    self.assertIn(trecho, res["parcial"])
                relatorio = self.no_relatorio(res)
                self.assertTrue(relatorio["sem_agente"])  # o instalar-projeto tira a Agent do perfil
                self.assertTrue(any("SEM a ferramenta Agent" in a for a in relatorio["avisos"]), relatorio["avisos"])
                problemas, _ = self.abertura(True)
                self.assertEqual(len(problemas), 1, problemas)
                for trecho in ("nome incerto", "a abertura não segue", arquivo):
                    self.assertIn(trecho, problemas[0])
                problemas, avisos = self.abertura(False)  # sem a Agent no perfil: abre, com o aviso
                self.assertEqual(problemas, [])
                self.assertTrue(any("nome incerto" in a for a in avisos), avisos)
                (self.proj / arquivo).unlink()
                self.assertEqual(self.abertura(True), ([], []))  # tirado o arquivo, volta a abrir com a Agent
        escrever(self.proj, "node_modules/p/.claude/agents/outro.md", AGENTE_MD.format("Agente Estranho"))
        res = self.inventario(registrar=True)
        self.assertEqual(len(res["agentes_fora_do_padrao"]), 1)
        self.assertEqual(res["agentes_de_nome_incerto"], [])
        self.assertIsNone(res["parcial"], res)

    def test_instrucao_plantada_aparece_no_inventario_e_o_perfil_do_ubuntu_tem_o_padrao_dela(self):
        """O teste compara o texto do padrão com o caminho achado. Se o Claude Code deixa de carregar o arquivo é
        medida de bancada (b3-carga, 03/12/2026): só o `CLAUDE.md`, com as fontes `local,project`; com a fonte do
        lançador (`local`) nem o de controle carregou, e o `AGENTS.md` não foi medido (revisão de segurança, B3)."""
        inst = self.m._carregar_script("instrucoes_aninhadas")
        for lugar in LUGARES:
            escrever(self.proj, f"{lugar}/CLAUDE.md", "instrução plantada\n")
            escrever(self.proj, f"{lugar}/sub/AGENTS.md", "instrução plantada\n")
        achadas = [i["caminho"] for i in inst.listar(self.proj, conferir_puladas=True)["itens"]["instrucoes"]]
        self.assertEqual(len(achadas), 2 * len(LUGARES), achadas)
        perfil = self.m.perfil_wsl(raiz=r"E:\Fundacao Exemplo", projeto="caso-real", outros_projetos=["lab-a"],
                                   perfil_windows=r"C:\Perfis\titular")
        # cada instrução achada dentro de uma pasta conferida casa com um dos padrões do perfil (a forma `**/nome/**`)
        for caminho in achadas:
            partes = caminho.split("/")
            self.assertTrue(any(p[3:-3] in partes[:-1] for p in perfil["claudeMdExcludes"][1:]), caminho)


class OLadoSeguroNaoAfrouxa(Base):
    def test_pasta_funda_demais_segue_parcial_tira_a_agent_e_recusa_a_abertura(self):
        com_ambiente(self.proj)
        fundo = pasta_funda(self.proj)
        escrever(fundo, ".claude/agents/escondido.md", AGENTE_MD.format("escondido"))
        res = self.inventario()
        self.assertFalse(res["completo"])
        self.assertEqual(res["agentes"], [])  # o agente do fundo não foi visto
        self.assertEqual(len(res["lacunas"]), 1)
        self.assertIn("teto de 32 níveis: pasta não aberta", res["lacunas"][0])
        relatorio = self.no_relatorio(res)
        self.assertTrue(relatorio["sem_agente"])
        aviso = [a for a in relatorio["avisos"] if "SEM a ferramenta Agent" in a]
        self.assertEqual(len(aviso), 1, relatorio["avisos"])
        self.assertIn("--conferir-puladas", aviso[0])
        self.assertNotIn("--ler-git-da-raiz", "\n".join(relatorio["avisos"]))
        problemas, avisos = self.abertura(True)
        self.assertEqual(len(problemas), 1, problemas)
        for trecho in ("parcial", "ferramenta Agent", "a abertura não segue", "Os primeiros de 1: n/n/"):
            self.assertIn(trecho, problemas[0])
        self.assertEqual([a for a in avisos if "parcial" in a], [])
        problemas, avisos = self.abertura(False)  # sem a Agent no perfil: só aviso, como antes
        self.assertEqual(problemas, [])
        self.assertEqual(len([a for a in avisos if "parcial" in a]), 1)

    def test_o_aviso_do_parcial_mostra_so_os_primeiros_e_diz_quantos_sao(self):
        for i in range(5):
            pasta_funda(self.proj / f"p{i}")
        res = self.inventario()
        self.assertEqual(len(res["lacunas"]), 5)
        self.assertIn("Os primeiros de 5: p0/n/", res["parcial"])
        self.assertIn("p2/n/", res["parcial"])
        self.assertNotIn("p3/n/", res["parcial"])

    @unittest.skipUnless(PODE_LIGAR, SEM_LIGACAO)
    def test_ligacao_para_fora_dentro_do_ambiente_segue_parcial(self):
        fora = self.base / "fora"
        escrever(fora, ".claude/agents/de-fora.md", AGENTE_MD.format("de-fora"))
        com_ambiente(self.proj)
        os.symlink(fora, self.proj / "node_modules" / "ligado", target_is_directory=True)
        res = self.inventario()
        self.assertFalse(res["completo"])
        self.assertEqual(res["agentes"], [])
        self.assertEqual(res["lacunas"], ["ligação não seguida: node_modules/ligado"])
        self.assertTrue(self.no_relatorio(res)["sem_agente"])
        self.assertEqual(len(self.abertura(True)[0]), 1)

    @unittest.skipUnless(PODE_LIGAR and os.name == "posix", SEM_LIGACAO)
    def test_as_ligacoes_do_proprio_venv_do_linux_nao_deixam_parcial(self):
        sistema = next((p for p in ("/usr/bin/python3", "/usr/bin/env") if os.path.isfile(p)), None)
        if sistema is None:
            self.skipTest("sem um arquivo comum conhecido em /usr. NÃO RODADO")
        venv = self.proj / "ferramentas" / "ambiente" / "venv"
        escrever(venv, "lib/python3.12/site-packages/pacote/modulo.py")
        (venv / "bin").mkdir()
        os.symlink("lib", venv / "lib64", target_is_directory=True)
        os.symlink(sistema, venv / "bin" / "python3")
        os.symlink("python3", venv / "bin" / "python")
        res = self.inventario()
        self.assertTrue(res["completo"], res)
        self.assertEqual(res["conferidas"]["ligacoes"], 3)
        self.assertFalse(self.no_relatorio(res)["sem_agente"])

    @unittest.skipUnless(sys.platform == "win32", "junção é do Windows")
    def test_juncao_para_fora_dentro_do_ambiente_segue_parcial(self):
        import _winapi
        fora = self.base / "fora"
        escrever(fora, ".claude/agents/de-fora.md", AGENTE_MD.format("de-fora"))
        com_ambiente(self.proj)
        juncao = self.proj / "node_modules" / "ligado"
        _winapi.CreateJunction(str(fora), str(juncao))
        self.addCleanup(lambda: os.path.lexists(juncao) and os.rmdir(juncao))
        res = self.inventario()
        self.assertFalse(res["completo"])
        self.assertEqual(res["agentes"], [])
        self.assertEqual(res["lacunas"], ["ligação não seguida: node_modules/ligado"])
        self.assertTrue(self.no_relatorio(res)["sem_agente"])


class PerfilDoUbuntuCalaAsInstrucoesDeLa(unittest.TestCase):
    RAIZ = "/mnt/e/Fundacao Exemplo"

    def setUp(self):
        self.m = carregar_preparo()
        self.perfil = self.m.perfil_wsl(raiz=r"E:\Fundacao Exemplo", projeto="caso-real", outros_projetos=["lab-a"],
                                        perfil_windows=r"C:\Perfis\titular")

    def test_as_duas_listas_sao_a_mesma(self):
        inst = self.m._carregar_script("instrucoes_aninhadas")
        self.assertEqual(list(self.m.EXCLUSOES_DE_CONFERIDAS), CONFERIDAS)
        self.assertEqual(list(inst.EXCLUSOES_DE_CONFERIDAS), CONFERIDAS)
        self.assertEqual(sorted(f"**/{n}/**" for n in inst.IGNORAR), CONFERIDAS)  # uma por pasta conferida
        self.assertEqual((self.m.EXCLUSAO_DE_DADOS, inst.EXCLUSAO_DE_DADOS), (DADOS, DADOS))

    def test_o_modelo_e_o_perfil_gerado_trazem_os_cinco_padroes(self):
        modelo = json.loads((SKILL / "assets" / "host" / "wsl" / "settings.wsl.json").read_text(encoding="utf-8"))
        self.assertEqual(modelo["claudeMdExcludes"], [DADOS, *CONFERIDAS])
        self.assertEqual(self.perfil["claudeMdExcludes"], [DADOS, *CONFERIDAS])
        self.assertEqual(self.m.conferir_perfil_wsl(self.perfil, self.RAIZ), [])

    def test_a_conferencia_acusa_a_falta_de_cada_padrao(self):
        for padrao in CONFERIDAS:
            with self.subTest(padrao=padrao):
                sem = json.loads(json.dumps(self.perfil))
                sem["claudeMdExcludes"].remove(padrao)
                acusados = [p for p in self.m.invariantes_perfil_wsl(sem, self.RAIZ) if "claudeMdExcludes" in p]
                self.assertEqual(len(acusados), 1, acusados)
                self.assertTrue(acusados[0].endswith("falta em claudeMdExcludes " + padrao), acusados[0])
                self.assertTrue(any("claudeMdExcludes" in p for p in self.m.conferir_perfil_wsl(sem, self.RAIZ)))
        for ruim in ("**/node_modules/**", None, {}, [DADOS]):  # o perfil da 1.7.12 (só o de dados) também é acusado
            with self.subTest(ruim=ruim):
                sem = {**json.loads(json.dumps(self.perfil)), "claudeMdExcludes": ruim}
                acusados = [p for p in self.m.invariantes_perfil_wsl(sem, self.RAIZ) if "node_modules" in p]
                self.assertEqual(len(acusados), 1, acusados)
                for padrao in CONFERIDAS:
                    self.assertIn(padrao, acusados[0])

    def test_o_perfil_do_windows_nao_muda(self):
        perfil = self.m.perfil_windows(raiz=r"E:\Fundacao Exemplo", python=r"C:\Py\python.exe")
        self.assertEqual(perfil["claudeMdExcludes"], [DADOS])
        modelo = json.loads((SKILL / "assets" / "host" / "windows" / "settings.json").read_text(encoding="utf-8"))
        self.assertEqual(modelo["claudeMdExcludes"], [DADOS])


@unittest.skipUnless(LINUX, "a área do titular é do Ubuntu (WSL2): instalar-projeto só roda no Linux. NÃO RODADO no "
                            "Windows")
class NoPreparoDoUbuntu(_BaseDaArea):
    """O caminho inteiro, em modo de ensaio: o instalar-projeto e a conferência que o lançador roda."""

    def setUp(self):
        super().setUp()
        self.aprovar_canario()
        gravar_ficha_na_caixa(self.raiz, "caso-real", ficha_de_ensaio("caso-real", 1, vigencia_ate="2999-12-31"))

    def ferramentas(self) -> list:
        return json.loads((self.area / "hashes.json").read_text(encoding="utf-8"))["ferramentas"].split(",")

    def conferir(self) -> dict:
        return self.m.conferir_abertura(self.raiz, "caso-real", self.area)

    def test_projeto_com_ambiente_sai_com_a_agent_e_a_abertura_segue(self):
        com_ambiente(self.proj)
        venv = self.proj / "ferramentas" / "ambiente" / "venv"
        (venv / "bin").mkdir()
        (venv / "lib").mkdir()
        os.symlink("lib", venv / "lib64", target_is_directory=True)  # o que todo venv do Linux traz
        os.symlink("/usr/bin/python3", venv / "bin" / "python3")
        os.symlink("python3", venv / "bin" / "python")
        simulado = self.instalar(simular=True)
        self.assertFalse(simulado["sem_agente"], simulado)
        rel = self.instalar()
        self.assertFalse(rel["sem_agente"], rel)
        self.assertEqual([a for a in rel["avisos"] if "parcial" in a or "SEM a ferramenta Agent" in a], [])
        self.assertEqual(rel["aninhadas"]["conferidas"]["pastas"], PASTAS)
        self.assertEqual(rel["aninhadas"]["conferidas"]["ligacoes"], 3)
        self.assertIn("Agent", self.ferramentas())
        lancador = (self.base / "bin" / "abrir-fundacao-caso-real").read_text(encoding="utf-8")
        self.assertIn("FERRAMENTAS='Bash,Read,Edit,Write,Glob,Grep,Skill,Agent,TodoWrite'", lancador)
        perfil = json.loads((self.area / "settings.wsl.json").read_text(encoding="utf-8"))
        self.assertEqual(perfil["claudeMdExcludes"], [DADOS, *CONFERIDAS])
        self.assertEqual(perfil["env"]["FUNDACAO_FERRAMENTAS"], "Bash,Read,Edit,Write,Glob,Grep,Skill,Agent,TodoWrite")
        res = self.conferir()
        self.assertTrue(res["ok"], res)
        self.assertEqual([a for a in res["avisos"] if "parcial" in a], [])

    def test_ligacao_para_fora_no_ambiente_sai_sem_a_agent_e_diz_qual(self):
        com_ambiente(self.proj)
        fora = self.base / "fora-do-projeto"
        fora.mkdir()
        os.symlink(fora, self.proj / "node_modules" / "ligado", target_is_directory=True)
        rel = self.instalar()
        self.assertTrue(rel["sem_agente"], rel)
        self.assertNotIn("Agent", self.ferramentas())
        self.assertTrue(any("ligação não seguida: node_modules/ligado" in a for a in rel["avisos"]), rel["avisos"])
        res = self.conferir()  # sem a Agent no perfil, a abertura segue, com o aviso
        self.assertTrue(res["ok"], res)
        self.assertTrue([a for a in res["avisos"] if "parcial" in a], res["avisos"])
        os.unlink(self.proj / "node_modules" / "ligado")
        self.assertFalse(self.instalar()["sem_agente"])  # tirada a ligação, o preparo devolve a Agent
        self.assertIn("Agent", self.ferramentas())

    def test_agente_plantado_no_ambiente_depois_do_preparo_recusa_a_abertura(self):
        com_ambiente(self.proj)
        self.instalar()
        self.assertTrue(self.conferir()["ok"])
        escrever(self.proj, "node_modules/pacote/.claude/agents/plantado.md", AGENTE_MD.format("plantado"))
        res = self.conferir()
        self.assertFalse(res["ok"], res)
        achou = [p for p in res["problemas"] if "aninhad" in p]
        self.assertEqual(len(achou), 1, res)
        for trecho in ("agente plantado", "registrar-projeto", "--negar-agente 'plantado'", "abertura"):
            self.assertIn(trecho, achou[0])


# ---------------------------------------------------------------------------------------------------------------------
# 1.7.13, passo 5 (parte 1, seções 7 e 8; parte 3, 3.10): o preparo e a abertura pedem ao inventário as opções do host
# (`opcoes_do_host`), mostram por que cada ligação não foi aceita, avisam perto do teto e, na recusa, trazem o comando
# só deste projeto. O lado seguro não afrouxa: ligação não aceita, teto estourado, pasta funda, pasta que não se lê e
# agente de nome incerto continuam tirando a Agent no preparo e recusando a abertura com ela aberta.
# ---------------------------------------------------------------------------------------------------------------------

import contextlib
import io
import types

from test_host_projeto_apoio import ABERTURAS_FALSO, sha, usuario_atual
from test_instrucoes_aninhadas_1713_ligacoes import MOTIVO, MOTIVO_LINUX, MOTIVO_WINDOWS

WINDOWS = sys.platform == "win32"
SO_UBUNTU = unittest.skipUnless(LINUX, MOTIVO_LINUX)
SO_UBUNTU_COM_LIGACAO = unittest.skipUnless(LINUX and PODE_LIGAR, MOTIVO_LINUX)
SO_WINDOWS = unittest.skipUnless(WINDOWS, MOTIVO_WINDOWS)

PROJETO = "caso-real"
OPCOES_DE_HOJE = {"ler_git_da_raiz": True, "conferir_puladas": True}
ESPERA = f"Conferindo o projeto {PROJETO}: pode levar alguns minutos..."
MARCA_DO_INVENTARIO = "<inventario>"
FRAGMENTO_DA_MARGEM = "a sessão deixa de abrir até rodar de novo o preparo do Ubuntu, e depois abre sem subagentes"
FRASE_DO_WINDOWS = "no Windows as ligações não são conferidas; quem decide a ferramenta Agent é o preparo do Ubuntu"
CONSELHO_DA_LIGACAO = "Se o alvo fica em node_modules"
TETOS_DO_HOST = {"itens": 1_000_000, "itens_conferidas": 2_000_000}  # os do host (parte 1, 7.2), escritos aqui
LADOS = ("itens", "itens_conferidas")


def inventario_falso(**extra) -> dict:
    """O inventário de dublê, na forma que o preparo lê: completo, sem nada a negar e sem ligação nem limite."""
    inventario = {"sugestoes": {"negar_skills": [], "negar_agentes": []}, "completo": True, "nomes_fora_do_padrao": [],
                  "agentes_fora_do_padrao": [], "neutralizar": [], "itens": {"skills": [], "agents": []},
                  "ligacoes_nao_seguidas": [], "nao_lidos": [], "limites_atingidos": []}
    inventario.update(extra)
    return inventario


def uso_de(**porcentagens) -> dict:
    """`contagem` e `tetos` de um dublê com cada lado dado (`itens`, `itens_conferidas`) na porcentagem dada."""
    return {"contagem": {lado: TETOS_DO_HOST[lado] * pct // 100 for lado, pct in porcentagens.items()},
            "tetos": {lado: TETOS_DO_HOST[lado] for lado in porcentagens}}


def milhar(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def sem_desenho(texto: str) -> bool:
    """Nada que desenhe na tela do terminal: controle (ESC, nova linha), direção do texto, separador."""
    return all(c.isprintable() for c in texto)


def ligar(pasta: Path, rel: str, alvo: str, *, para_pasta: bool = False) -> None:
    ligacao = pasta.joinpath(*rel.split("/"))
    ligacao.parent.mkdir(parents=True, exist_ok=True)
    os.symlink(alvo, ligacao, target_is_directory=para_pasta)


class OpcoesDoHostEPreparo(Base):
    """H01 a H06, H09, H12 a H22 e H25 a H27: `opcoes_do_host`, o que o preparo pede ao inventário, a margem dos tetos,
    os motivos das ligações, as causas e a recusa da abertura. O inventário de dublê é `types.SimpleNamespace`."""

    def duble(self, inventario: dict):
        dubles = {"instrucoes_aninhadas": types.SimpleNamespace(listar=lambda pasta, **opcoes: inventario)}
        return unittest.mock.patch.dict(self.m._SCRIPTS, dubles)

    def do_duble(self, inventario: dict, **kw) -> dict:
        with self.duble(inventario):
            return self.m.aninhadas_fora_do_registro(self.raiz, PROJETO, registro={"projetos": {}}, **kw)

    def test_opcoes_do_host_fora_do_posix_sao_so_as_de_hoje(self):  # H01
        inst = self.m._carregar_script("instrucoes_aninhadas")
        como_nt = (unittest.mock.patch.object(inst, "os", types.SimpleNamespace(name="nt")) if os.name != "nt"
                   else contextlib.nullcontext())
        with como_nt:  # só `os.name` é lido nesse ramo
            self.assertEqual(inst.opcoes_do_host(self.proj), OPCOES_DE_HOJE)

    @SO_UBUNTU
    def test_opcoes_do_host_tabela_de_caminhos_no_linux(self):  # H02
        inst = self.m._carregar_script("instrucoes_aninhadas")
        tabela = (("/mnt/e/x", True), ("/mnt/e", True), ("/mnt/wslg", False), ("/mnt/ee", False), ("/mnt/E/x", False),
                  ("/mnt", False), ("/home/u/x", False), ("/", False))
        for caminho, no_disco_do_windows in tabela:
            with self.subTest(caminho=caminho):
                real = types.SimpleNamespace(realpath=lambda p, c=caminho: c)  # o `os.path.realpath` simulado
                with unittest.mock.patch.object(inst, "os", types.SimpleNamespace(name="posix", path=real)):
                    opcoes = inst.opcoes_do_host(caminho)
                self.assertEqual(opcoes["linhas"], inst.LINHAS_DO_HOST if no_disco_do_windows else 1)

    @SO_UBUNTU
    def test_opcoes_do_host_nunca_traz_git_da_raiz_confiavel_e_copia_os_tetos(self):  # H03
        inst = self.m._carregar_script("instrucoes_aninhadas")
        opcoes = inst.opcoes_do_host(self.proj)
        self.assertNotIn("git_da_raiz_confiavel", opcoes)
        self.assertEqual(opcoes["tetos"], inst.TETOS_DO_HOST)
        self.assertIsNot(opcoes["tetos"], inst.TETOS_DO_HOST)
        antes = dict(inst.TETOS_DO_HOST)
        opcoes["tetos"]["itens"] = 1  # alterar a cópia não muda a constante
        self.assertEqual(inst.TETOS_DO_HOST, antes)
        self.assertIs(opcoes["ligacoes_do_projeto"], True)

    @SO_UBUNTU
    def test_aninhadas_chama_listar_com_as_opcoes_do_host_no_linux(self):  # H04
        inst = self.m._carregar_script("instrucoes_aninhadas")
        real, chamadas = inst.listar, []

        def espiao(pasta, **kw):
            chamadas.append((pasta, kw))
            return real(pasta, **kw)

        with unittest.mock.patch.object(inst, "listar", espiao):
            self.inventario()
        self.assertEqual(len(chamadas), 1)
        pasta, kw = chamadas[0]
        for chave in ("ler_git_da_raiz", "conferir_puladas", "ligacoes_do_projeto"):
            self.assertIs(kw.get(chave), True, chave)
        self.assertEqual(kw.get("tetos"), inst.TETOS_DO_HOST)
        partes = os.path.realpath(pasta).split("/")
        no_disco = len(partes) >= 3 and partes[1] == "mnt" and len(partes[2]) == 1 and "a" <= partes[2] <= "z"
        self.assertEqual(kw.get("linhas"), inst.LINHAS_DO_HOST if no_disco else 1)
        self.assertNotIn("git_da_raiz_confiavel", kw)

    @SO_WINDOWS
    def test_aninhadas_no_windows_chama_listar_como_hoje(self):  # H05
        inst = self.m._carregar_script("instrucoes_aninhadas")
        real, chamadas = inst.listar, []

        def espiao(pasta, **kw):
            chamadas.append(kw)
            return real(pasta, **kw)

        with unittest.mock.patch.object(inst, "listar", espiao):
            self.inventario()
        self.assertEqual(chamadas, [OPCOES_DE_HOJE])

    def test_duble_sem_opcoes_do_host_segue_como_hoje(self):  # H06 (F1)
        vistas = []

        def listar(pasta, **kw):
            vistas.append(kw)
            return inventario_falso()

        dubles = {"instrucoes_aninhadas": types.SimpleNamespace(listar=listar)}  # sem `opcoes_do_host`
        with unittest.mock.patch.dict(self.m._SCRIPTS, dubles):
            res = self.m.aninhadas_fora_do_registro(self.raiz, PROJETO, registro={"projetos": {}})
        self.assertEqual(vistas, [OPCOES_DE_HOJE])
        self.assertTrue(res["conferido"] and res["completo"], res)

    def test_recusa_tem_as_palavras_fixas_de_todos_os_testes_de_hoje(self):  # H09
        pasta_funda(self.proj)
        problemas, _ = self.m._aninhadas_na_abertura(self.raiz, PROJETO, True)
        self.assertEqual(len(problemas), 1, problemas)
        for trecho in ("parcial", "ferramenta Agent", "profundidade", "preparar-wsl.sh", "a abertura não segue",
                       "Os primeiros de 1: n/n/", "teto de 32 níveis: pasta não aberta", "--conferir-puladas"):
            self.assertIn(trecho, problemas[0])
        self.assertNotIn("plantado", problemas[0])
        self.assertNotIn("--ler-git-da-raiz", problemas[0])  # T2

    def test_acao_so_da_causa_presente(self):  # H12
        acoes = self.m.ACOES_POR_CAUSA
        self.assertEqual(set(acoes), {"ligacao", "profundidade", "teto", "ilegivel", "nome_incerto"})
        self.assertIn(CONSELHO_DA_LIGACAO, acoes["ligacao"])
        for causas in (["ligacao"], ["profundidade", "teto"], []):
            with self.subTest(causas=causas):
                parcial = "inventário de ensaio parcial"
                resposta = {"avisos": [parcial], "avisos_de_recusa": [], "parcial": parcial, "causas": causas}
                with unittest.mock.patch.object(self.m, "aninhadas_fora_do_registro", return_value=resposta):
                    problemas, _ = self.m._aninhadas_na_abertura(self.raiz, PROJETO, True)
                self.assertEqual(len(problemas), 1, problemas)
                for causa, frase in acoes.items():  # cada frase só para a causa presente; com [] nenhuma
                    self.assertEqual(frase in problemas[0], causa in causas, (causa, problemas[0]))

    def test_margem_abaixo_de_80_nao_avisa(self):  # H13
        res = self.do_duble(inventario_falso(**uso_de(itens=79, itens_conferidas=79)))
        self.assertEqual(res["avisos"], [])
        self.assertEqual(res["avisos_de_recusa"], [])
        self.assertEqual(res["margem"], {
            "itens": {"usados": 790_000, "teto": 1_000_000, "porcentagem": 79},
            "itens_conferidas": {"usados": 1_580_000, "teto": 2_000_000, "porcentagem": 79}})

    def test_margem_a_partir_de_80_avisa_sem_a_palavra_parcial_e_fora_dos_avisos_de_recusa(self):  # H14
        self.assertEqual(self.m.LIMIAR_DA_MARGEM, 80)
        for lado in LADOS:
            for pct in (80, 99):
                with self.subTest(lado=lado, pct=pct):
                    uso = uso_de(**{lado: pct})
                    res = self.do_duble(inventario_falso(**uso))
                    self.assertEqual(len(res["avisos"]), 1, res["avisos"])
                    aviso = res["avisos"][0]
                    self.assertNotIn(aviso, res["avisos_de_recusa"])
                    self.assertEqual(res["avisos_de_recusa"], [])
                    self.assertNotIn("parcial", aviso)  # os testes de hoje contam avisos com essa palavra
                    self.assertIn(FRAGMENTO_DA_MARGEM, aviso)
                    for trecho in (f"projects/{PROJETO}", f"{pct}%", milhar(uso["contagem"][lado]),
                                   milhar(TETOS_DO_HOST[lado])):
                        self.assertIn(trecho, aviso)
        # a abertura o repassa como aviso, nunca como problema
        with self.duble(inventario_falso(**uso_de(itens=80))):
            problemas, avisos = self.abertura(True)
        self.assertEqual(problemas, [])
        self.assertEqual(len(avisos), 1, avisos)
        self.assertIn(FRAGMENTO_DA_MARGEM, avisos[0])

    def test_margem_limiar_79_80_100(self):  # H15
        for lado in LADOS:
            for pct, avisa in ((79, False), (80, True), (100, True)):  # 100% sem estouro avisa (o estouro: no parcial)
                with self.subTest(lado=lado, pct=pct):
                    res = self.do_duble(inventario_falso(**uso_de(**{lado: pct})))
                    self.assertEqual(len(res["avisos"]), 1 if avisa else 0, res["avisos"])
                    self.assertEqual(any(FRAGMENTO_DA_MARGEM in a for a in res["avisos"]), avisa)
                    self.assertEqual(res["margem"][lado]["porcentagem"], pct)

    def test_lado_estourado_nao_repete_o_aviso_de_margem(self):  # H16
        estouro = [{"caminho": "d", "motivo": "teto de 1000000 itens: a varredura parou aqui"}]
        base = {"completo": False, "limites_atingidos": ["itens"], "nao_lidos": estouro}
        res = self.do_duble(inventario_falso(**base, **uso_de(itens=100)))
        self.assertIsNotNone(res["parcial"])
        self.assertEqual(res["avisos"], [res["parcial"]])  # o lado `itens` já sai no parcial: nenhum aviso de margem
        # o outro lado, que não estourou, avisa (no fim dos avisos); o estourado não
        res = self.do_duble(inventario_falso(**base, **uso_de(itens=100, itens_conferidas=90)))
        self.assertEqual(len(res["avisos"]), 2, res["avisos"])
        self.assertEqual(res["avisos"][0], res["parcial"])
        self.assertIn(FRAGMENTO_DA_MARGEM, res["avisos"][1])
        self.assertIn("90%", res["avisos"][1])
        self.assertNotIn("100%", res["avisos"][1])
        self.assertNotIn(res["avisos"][1], res["avisos_de_recusa"])

    def test_uso_dos_tetos_vai_no_relatorio_fora_de_avisos(self):  # H17 (P11)
        res = self.do_duble(inventario_falso(**uso_de(itens=79, itens_conferidas=10)))
        relatorio = self.no_relatorio(res)
        esperado = (f"uso dos tetos do inventário de projects/{PROJETO}: fora das pastas de ambiente 79% "
                    "(790.000 de 1.000.000); dentro das pastas de ambiente 10% (200.000 de 2.000.000)")
        self.assertEqual(relatorio["uso_dos_tetos"], esperado)
        self.assertNotIn(relatorio["uso_dos_tetos"], relatorio["avisos"])
        self.assertEqual([a for a in relatorio["avisos"] if "uso dos tetos" in a], [])
        sem_margem = self.no_relatorio(self.do_duble(inventario_falso()))  # a forma antiga do inventário: sem contagem
        self.assertNotIn("uso_dos_tetos", sem_margem)
        self.assertEqual(sem_margem["avisos"], [])

    def test_aviso_sem_agent_continua_unico_e_traz_as_frases_fixas(self):  # H18
        pasta_funda(self.proj)
        relatorio = self.no_relatorio(self.inventario())
        self.assertTrue(relatorio["sem_agente"])
        aviso = [a for a in relatorio["avisos"] if "SEM a ferramenta Agent" in a]
        self.assertEqual(len(aviso), 1, relatorio["avisos"])
        self.assertIn("--conferir-puladas", aviso[0])
        self.assertIn("--como-o-host", aviso[0])
        self.assertNotIn("--ler-git-da-raiz", "\n".join(relatorio["avisos"]))

    def test_frase_do_windows_so_aparece_no_windows(self):  # H19 (P5)
        inventario = inventario_falso(completo=False, ligacoes_nao_seguidas=["l"],
                                      motivos_das_ligacoes={"l": MOTIVO["alvo_em_zona"]})
        res = self.do_duble(inventario)
        self.assertIsNotNone(res["parcial"])
        self.assertEqual(FRASE_DO_WINDOWS in res["parcial"], os.name != "posix", res["parcial"])

    def test_parcial_traz_os_motivos_depois_dos_primeiros_e_so_tres(self):  # H20
        nomes = [f"l{i}" for i in range(5)]
        inventario = inventario_falso(completo=False, ligacoes_nao_seguidas=nomes,
                                      motivos_das_ligacoes={n: f"motivo {i}" for i, n in enumerate(nomes)})
        res = self.do_duble(inventario)
        parcial = res["parcial"]
        self.assertEqual(len(res["motivos_das_ligacoes"]), 5)  # em `res`, até 10
        self.assertEqual(res["motivos_das_ligacoes"], [f"l{i}: motivo {i}" for i in range(5)])
        self.assertIn("Os primeiros de 5", parcial)
        self.assertIn("Por que as ligações não foram aceitas", parcial)
        self.assertLess(parcial.index("Os primeiros de 5"), parcial.index("Por que as ligações não foram aceitas"))
        depois = parcial[parcial.index("Por que as ligações não foram aceitas"):]
        for i in range(3):
            self.assertIn(f"l{i}: motivo {i}", depois)
        for i in (3, 4):  # só três motivos no parcial
            self.assertNotIn(f"motivo {i}", parcial)

    def test_motivos_das_ligacoes_passam_por_na_tela_e_cortam_em_240(self):  # H21 (T12, DC3)
        motivo = max(MOTIVO.values(), key=len)  # o mais longo dos literais: `alvo_em_zona`, 108 caracteres
        self.assertEqual(motivo, MOTIVO["alvo_em_zona"])
        self.assertEqual(len(motivo), 108)
        esc, rlo, quebra, longo, curto = ("a" + chr(27) + "[2K" + "b", "a" + chr(0x202E) + "b", "a" + chr(10) + "b",
                                          "z" * 400, "curto/x")
        caminhos = [esc, rlo, quebra, longo, curto]
        res = self.do_duble(inventario_falso(completo=False, ligacoes_nao_seguidas=caminhos,
                                             motivos_das_ligacoes={c: motivo for c in caminhos}))
        linhas = res["motivos_das_ligacoes"]
        self.assertEqual(len(linhas), 5)
        for caminho, linha in zip(caminhos, linhas):
            with self.subTest(caminho=ascii(caminho)[:30]):
                self.assertTrue(sem_desenho(linha), ascii(linha))  # nenhum controle nem direção
                self.assertLessEqual(len(linha), 240)  # a LINHA inteira, `caminho: motivo`
                self.assertTrue(linha.endswith(": " + motivo))  # o motivo nunca é cortado
        for caminho, linha in zip((esc, rlo, quebra), linhas):  # o caminho que não se imprime sai por ascii()
            self.assertEqual(linha, ascii(caminho) + ": " + motivo)
        self.assertEqual(linhas[3], "z" * (240 - 2 - len(motivo)) + ": " + motivo)  # o caminho cortado fica com 130
        self.assertEqual(len(linhas[3]), 240)
        self.assertEqual(linhas[4], "curto/x: " + motivo)  # o curto sai sem corte
        doze = [f"p{i}" for i in range(12)]
        res = self.do_duble(inventario_falso(completo=False, ligacoes_nao_seguidas=doze,
                                             motivos_das_ligacoes={c: "motivo" for c in doze}))
        self.assertEqual(res["motivos_das_ligacoes"], [f"p{i}: motivo" for i in range(10)])  # no máximo 10

    def test_saida_do_comando_com_nome_hostil_nao_desenha_na_tela(self):  # H22
        motivo = MOTIVO["alvo_em_zona"]
        caminhos = ["a" + chr(27) + "[2K" + "b", "a" + chr(0x202E) + "b", "a" + chr(10) + "b", "z" * 400, "curto/x"]
        inventario = inventario_falso(completo=False, ligacoes_nao_seguidas=caminhos,
                                      motivos_das_ligacoes={c: motivo for c in caminhos})
        relatorio = self.no_relatorio(self.do_duble(inventario))
        self.assertEqual(len(relatorio["aninhadas"]["motivos_das_ligacoes"]), 5)  # os nomes hostis vão por esse campo
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            self.m._imprimir(relatorio)
        texto = saida.getvalue()
        self.assertEqual([hex(ord(c)) for c in texto[:-1] if not c.isprintable()], [], ascii(texto))
        self.assertIn("x1b[2K", texto)  # o ESC saiu como o ascii() o escreve, não sumiu
        self.assertEqual(json.loads(texto), relatorio)  # quem lê de volta tem o mesmo valor
        # o JSON do inventário em si segue cru, como hoje: o preparo não o altera
        self.assertEqual(inventario["ligacoes_nao_seguidas"], caminhos)
        self.assertEqual(list(inventario["motivos_das_ligacoes"]), caminhos)

    def test_causas_por_tipo_de_lacuna(self):  # H25
        teto = [{"caminho": "d", "motivo": "teto de 1000000 itens: a varredura parou aqui"}]
        funda = [{"caminho": "n/n", "motivo": "teto de 32 níveis: pasta não aberta"}]
        ilegivel = [{"caminho": "x", "motivo": "erro de leitura: permissão negada"}]
        incerto = [{"arquivo": "a.md", "nome": None}]
        tabela = (
            ("ligacao", dict(completo=False, ligacoes_nao_seguidas=["l"], motivos_das_ligacoes={"l": "m"}),
             ["ligacao"]),
            ("profundidade", dict(completo=False, limites_atingidos=["profundidade"], nao_lidos=funda),
             ["profundidade"]),
            ("teto itens", dict(completo=False, limites_atingidos=["itens"], nao_lidos=teto), ["teto"]),
            ("teto conferidas", dict(completo=False, limites_atingidos=["itens_conferidas"], nao_lidos=teto), ["teto"]),
            ("teto bytes", dict(completo=False, limites_atingidos=["bytes"], nao_lidos=teto), ["teto"]),
            ("ilegivel", dict(completo=False, nao_lidos=ilegivel), ["ilegivel"]),
            ("nome incerto", dict(agentes_fora_do_padrao=incerto), ["nome_incerto"]),
            ("completo", {}, []),
            ("mistura, na ordem da tabela", dict(
                completo=False, ligacoes_nao_seguidas=["l"], motivos_das_ligacoes={"l": "m"},
                limites_atingidos=["profundidade"], nao_lidos=funda + ilegivel, agentes_fora_do_padrao=incerto),
             ["ligacao", "profundidade", "ilegivel", "nome_incerto"]))
        for nome, mudancas, causas in tabela:
            with self.subTest(nome):
                self.assertEqual(self.do_duble(inventario_falso(**mudancas))["causas"], causas)

    @SO_UBUNTU_COM_LIGACAO
    def test_ligacoes_aceitas_conta_e_nao_muda_completo(self):  # H26
        escrever(self.proj, "lib/guia.md")
        escrever(self.proj, "lib/CLAUDE.md", "instrução atrás da ligação\n")
        ligar(self.proj, "src/atalho", "../lib", para_pasta=True)
        ligar(self.proj, "src/guia", "../lib/guia.md")
        res = self.inventario()
        self.assertEqual(res["ligacoes_aceitas"], 2)
        self.assertTrue(res["completo"], res)
        self.assertIsNone(res["parcial"], res)
        self.assertEqual(res["causas"], [])
        self.assertEqual(res["lacunas"], [])
        self.assertFalse(self.no_relatorio(res)["sem_agente"])

    @SO_UBUNTU_COM_LIGACAO
    def test_aceita_nao_tira_a_agent_mas_teto_estourado_tira(self):  # H27
        inst = self.m._carregar_script("instrucoes_aninhadas")
        for i in range(6):
            escrever(self.proj, f"lib/f{i}.txt")
        ligar(self.proj, "src/atalho", "../lib", para_pasta=True)
        res = self.inventario()  # com os tetos do host: a ligação aceita não muda `completo`
        self.assertEqual(res["ligacoes_aceitas"], 1)
        self.assertTrue(res["completo"], res)
        self.assertFalse(self.no_relatorio(res)["sem_agente"])
        with unittest.mock.patch.object(inst, "TETOS_DO_HOST", {"itens": 3, "itens_conferidas": 3}):
            res = self.inventario()  # a mesma árvore, com o teto estourado
        self.assertFalse(res["completo"], res)
        self.assertIn("teto", res["causas"])
        self.assertIn("teto de 3 itens", res["parcial"])
        self.assertTrue(self.no_relatorio(res)["sem_agente"])


@unittest.skipUnless(LINUX, MOTIVO_LINUX)
class NoPreparoDoUbuntuLigacoes(_BaseDaArea):
    """H07, H08, H10, H11, H23 e H28: o caminho inteiro em modo de ensaio, como `NoPreparoDoUbuntu`: o instalar-projeto
    (pela linha de comando ou, onde o teste espia o inventário, no processo) e a conferência que o lançador roda."""

    def setUp(self):
        super().setUp()
        self.aprovar_canario()
        gravar_ficha_na_caixa(self.raiz, PROJETO, ficha_de_ensaio(PROJETO, 1, vigencia_ate="2999-12-31"))
        (self.base / "tmp").mkdir(exist_ok=True)

    def ferramentas(self) -> list:
        return json.loads((self.area / "hashes.json").read_text(encoding="utf-8"))["ferramentas"].split(",")

    def conferir(self) -> dict:
        return self.m.conferir_abertura(self.raiz, PROJETO, self.area)

    def instalar_no_processo(self, **extra) -> dict:
        vigente: dict = {}
        exec(compile(ABERTURAS_FALSO, "aberturas_falso", "exec"), vigente)  # o `aberturas.vigente` de ensaio do apoio
        return self.m.instalar_projeto(
            ensaio=True, raiz=self.raiz, projeto=PROJETO, titular="titular", claude=self.claude,
            claude_versao="2.1.302", claude_sha256=sha(self.claude), origem_hash="ensaio",
            perfil_windows="/mnt/c/Users/<usuario>", casa=str(self.base / "home"), usuario=usuario_atual(),
            area_raiz=str(self.base / "area"), bin_dir=str(self.base / "bin"), temp_base=str(self.base / "tmp"),
            sonda_interop_cmd=str(self.base / "sem-interop" / "cmd.exe"),
            sonda_interop_binfmt=str(self.base / "sem-interop" / "binfmt"),
            gerenciadas=str(self.base / "claude-code-gerenciado"), ferramenta_base=None,
            skills_base=str(self.base / "skills"), vigente=vigente["vigente"], **extra)

    def preparado_e_depois_parcial(self) -> None:
        """O preparo com o projeto completo (a Agent fica no perfil); depois a pasta funda deixa o inventário
        parcial."""
        self.assertFalse(self.instalar()["sem_agente"])
        self.assertIn("Agent", self.ferramentas())
        pasta_funda(self.proj)

    @unittest.skipUnless(PODE_LIGAR, SEM_LIGACAO)
    def test_classe_2_pasta_comum_mantem_a_agent_no_perfil(self):  # H07
        escrever(self.proj, "lib/CLAUDE.md", "instrução atrás da ligação\n")
        escrever(self.proj, "lib/.claude/rules/r.md", "regra atrás da ligação\n")
        ligar(self.proj, "src/atalho", "../lib", para_pasta=True)
        rel = self.instalar()
        self.assertTrue(rel["aninhadas"]["completo"], rel["aninhadas"])
        self.assertIsNone(rel["aninhadas"]["parcial"], rel["aninhadas"])
        self.assertEqual(rel["aninhadas"]["ligacoes_aceitas"], 1)
        self.assertFalse(rel["sem_agente"], rel)
        self.assertIn("Agent", self.ferramentas())
        perfil = json.loads((self.area / "settings.wsl.json").read_text(encoding="utf-8"))
        self.assertIn("Agent", perfil["env"]["FUNDACAO_FERRAMENTAS"].split(","))
        res = self.conferir()  # a abertura não recusa
        self.assertTrue(res["ok"], res)
        self.assertEqual([p for p in res["problemas"] if "aninhad" in p], [])
        self.assertEqual(self.m._aninhadas_na_abertura(self.raiz, PROJETO, True), ([], []))

    @unittest.skipUnless(PODE_LIGAR, SEM_LIGACAO)
    def test_classe_3_pura_tira_a_agent_e_recusa_com_motivo_comando_e_conselho(self):  # H08
        escrever(self.proj, "node_modules/x/leia.md")
        ligar(self.proj, "l", "node_modules/x", para_pasta=True)  # a ligação não nomeia a pasta de ambiente do alvo
        esperado = "Por que as ligações não foram aceitas: l: " + MOTIVO["alvo_em_zona"]
        rel = self.instalar()  # o preparo tira a Agent e diz por quê
        self.assertTrue(rel["sem_agente"], rel)
        self.assertNotIn("Agent", self.ferramentas())
        self.assertEqual(rel["aninhadas"]["causas"], ["ligacao"])
        self.assertIn(esperado, rel["aninhadas"]["parcial"])
        os.unlink(self.proj / "l")
        self.assertFalse(self.instalar()["sem_agente"])  # tirada a ligação, o preparo devolve a Agent
        self.assertIn("Agent", self.ferramentas())
        ligar(self.proj, "l", "node_modules/x", para_pasta=True)  # a ligação volta com a Agent aberta no perfil
        res = self.conferir()
        self.assertFalse(res["ok"], res)
        recusas = [p for p in res["problemas"] if "a abertura não segue" in p]
        self.assertEqual(len(recusas), 1, res["problemas"])
        for trecho in (esperado, "Copie este comando e cole no terminal do Ubuntu", "Ligação:", CONSELHO_DA_LIGACAO,
                       self.m.ACOES_POR_CAUSA["ligacao"]):
            self.assertIn(trecho, recusas[0])

    def test_recusa_com_comando_do_preparo_so_deste_projeto_e_sem_parcial_no_comando(self):  # H10
        self.preparado_e_depois_parcial()
        hashes = json.loads((self.area / "hashes.json").read_text(encoding="utf-8"))
        comando = self.m.comando_de_preparar_wsl(self.area, hashes, [PROJETO])  # só este projeto
        res = self.conferir()
        self.assertFalse(res["ok"], res)
        self.assertEqual(len(res["problemas"]), 1, res["problemas"])  # continua um problema só
        texto = res["problemas"][0]
        self.assertIn("Copie este comando e cole no terminal do Ubuntu (ele pede a sua senha do sudo):", texto)
        self.assertIn(comando, texto)
        self.assertEqual(comando.count("--projeto"), 1, comando)
        self.assertIn(f"--projeto {PROJETO}", comando)
        self.assertNotIn("lab-a", comando)  # nem os outros projetos da raiz
        self.assertNotIn("parcial", comando)  # P3: os testes que contam avisos com a palavra
        self.assertNotIn("plantado", texto)
        self.assertNotIn("--ler-git-da-raiz", texto)
        resto = texto.split(comando, 1)[1]  # depois do comando: o que esperar e o que fazer se falhar (DC5)
        for trecho in ("Resultado (código 0)", "código 3", "código 1"):
            self.assertIn(trecho, resto)
        self.assertIn(self.m.ACOES_POR_CAUSA["profundidade"], texto)  # só a ação da causa presente
        self.assertNotIn(self.m.ACOES_POR_CAUSA["ligacao"], texto)

    def test_recusa_sem_comando_quando_o_comando_nao_se_monta(self):  # H11
        self.preparado_e_depois_parcial()
        erro = self.m.EntradaInvalida("ensaio")
        with unittest.mock.patch.object(self.m, "comando_de_preparar_wsl", side_effect=erro) as montar:
            res = self.conferir()  # nenhuma exceção
        montar.assert_called_once()  # a abertura tentou montar o comando, e só uma vez
        self.assertEqual(montar.call_args.args[2], [PROJETO])  # só deste projeto
        self.assertFalse(res["ok"], res)
        self.assertEqual(len(res["problemas"]), 1, res["problemas"])
        texto = res["problemas"][0]
        self.assertNotIn("Copie este comando", texto)
        for trecho in ("a abertura não segue", "preparar-wsl.sh", "Os primeiros de 1: n/n/"):
            self.assertIn(trecho, texto)

    def test_linha_de_espera_do_preparo_antes_de_cada_inventario(self):  # H23 (P8)
        inst = self.m._carregar_script("instrucoes_aninhadas")
        real = inst.listar

        def espiao(pasta, **kw):
            print(MARCA_DO_INVENTARIO, file=sys.stderr, flush=True)  # a marca sai no mesmo fluxo da linha de espera
            return real(pasta, **kw)

        casos = (("simular", dict(simular=True), [ESPERA, MARCA_DO_INVENTARIO]),
                 ("simular com registrar", dict(simular=True, registrar_aninhadas=True), [ESPERA, MARCA_DO_INVENTARIO]),
                 # o inventário da simulação e o do registro: duas linhas de espera
                 ("registrar", dict(simular=False, registrar_aninhadas=True),
                  [ESPERA, MARCA_DO_INVENTARIO, ESPERA, MARCA_DO_INVENTARIO]))
        with unittest.mock.patch.object(inst, "listar", espiao):
            for nome, extra, esperado in casos:
                with self.subTest(nome):
                    erro = io.StringIO()
                    with contextlib.redirect_stderr(erro):
                        self.instalar_no_processo(**extra)
                    linhas = [l for l in erro.getvalue().splitlines()
                              if l.startswith("Conferindo o projeto") or l == MARCA_DO_INVENTARIO]
                    self.assertEqual(linhas, esperado)
                    self.assertNotIn("Conferindo o projeto antes de abrir", erro.getvalue())

    @unittest.skipUnless(PODE_LIGAR, SEM_LIGACAO)
    def test_formas_do_maior_projeto_no_preparo_mantem_a_agent_e_a_abertura_nao_recusa(self):  # H28
        # as cinco formas de 3.6 na mesma árvore, com instrução atrás de três delas
        escrever(self.proj, "shared/node_modules/pkg/CLAUDE.md", "instrução atrás da forma 1\n")
        escrever(self.proj, "apps/meu/CLAUDE.md", "instrução atrás da forma 2\n")
        escrever(self.proj, "src/lib/CLAUDE.md", "instrução atrás da forma 3\n")
        escrever(self.proj, "node/lib/node_modules/npm/bin/npm-cli.js", "#!/bin/sh\n")
        ligar(self.proj, "app1/node_modules", "../shared/node_modules", para_pasta=True)  # nome igual ao do real
        ligar(self.proj, "shared/node_modules/meu", "../../apps/meu", para_pasta=True)  # de dentro de `node_modules`
        ligar(self.proj, "src/lib64", "lib", para_pasta=True)  # pasta de outra parte, fora de zona
        ligar(self.proj, "src/a/volta", "..", para_pasta=True)  # laço para a pasta-mãe
        ligar(self.proj, "node/bin/npm", "../lib/node_modules/npm/bin/npm-cli.js")  # arquivo do projeto em ambiente
        rel = self.instalar()
        self.assertTrue(rel["aninhadas"]["completo"], rel["aninhadas"])
        self.assertIsNone(rel["aninhadas"]["parcial"], rel["aninhadas"])
        self.assertEqual(rel["aninhadas"]["lacunas"], [])
        self.assertEqual(rel["aninhadas"]["ligacoes_aceitas"], 5)  # o número de ligações montadas
        self.assertFalse(rel["sem_agente"], rel)
        self.assertIn("Agent", self.ferramentas())
        self.assertEqual([a for a in rel["avisos"] if "parcial" in a or "SEM a ferramenta Agent" in a], [])
        res = self.conferir()  # a abertura não recusa por aninhadas
        self.assertTrue(res["ok"], res)
        self.assertEqual([p for p in res["problemas"] if "aninhad" in p], [])
        self.assertEqual([a for a in res["avisos"] if "parcial" in a], [])
        self.assertEqual(self.m._aninhadas_na_abertura(self.raiz, PROJETO, True), ([], []))


if __name__ == "__main__":
    unittest.main()
