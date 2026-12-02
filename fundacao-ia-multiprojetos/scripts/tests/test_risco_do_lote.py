"""`risco_do_lote.py` (1.7.12, E2): classe de risco do lote pelo pior arquivo do diff e quantos revisores abrir.

Repositórios Git descartáveis com arquivos fictícios. A classe sai só dos caminhos que o diff mudou: hook, host,
liberação e identidade do kit são Alto; outro código é Médio; texto, modelo e teste novo são Baixo; o pior arquivo
decide. Só lê: a árvore, o índice e o histórico ficam como estavam; a base e o head são validados antes de qualquer
comando.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from apoio import SCRIPTS

spec = importlib.util.spec_from_file_location("risco_do_lote_teste", SCRIPTS / "risco_do_lote.py")
MOD = importlib.util.module_from_spec(spec)
spec.loader.exec_module(MOD)

GIT = shutil.which("git")
SKILL = "fundacao-ia-multiprojetos/"
KIT_RAIZ = SKILL + "assets/fundacao-kit/"
KIT = KIT_RAIZ + "fundacao/"
INICIAL = {
    SKILL + "assets/hooks/guarda.py": "x = 1\n",
    SKILL + "references/exemplo.md": "texto\n",
    KIT + "core/events.py": "y = 1\n",
    KIT + "core/db.py": "z = 1\n",
    KIT + "porteiro_cliente.py": "p = 1\n",
    SKILL + "scripts/outro.py": "o = 1\n",
    SKILL + "scripts/tests/test_antigo.py": "a = 1\n",
    SKILL + "scripts/tests/test_seguranca_antigo.py": "s = 1\n",
    SKILL + "scripts/tests/test_hooks_leitura.py": "h = 1\n",
    SKILL + "scripts/tests/test_regras_de_segredo.py": "r = 1\n",
    KIT_RAIZ + "tests/test_cifra_copia.py": "c = 1\n",
    "ferramentas-liberacao/liberar.py": "l = 1\n",
}


def escrever(base: Path, arquivos: dict) -> None:
    for rel, texto in arquivos.items():
        alvo = base / rel
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_bytes(texto.encode("utf-8"))


@unittest.skipUnless(GIT, "git não está instalado neste ambiente")
class RiscoDoLote(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="risco-do-lote-"))
        self.addCleanup(shutil.rmtree, self.base, ignore_errors=True)
        self.repo = self.base / "repo"
        self.repo.mkdir()
        sem_sessao = {k: v for k, v in os.environ.items() if not k.startswith(("FUNDACAO_", "GIT_"))}
        patcher = mock.patch.dict(os.environ, sem_sessao, clear=True)  # a sessão de quem roda os testes sai do ambiente
        patcher.start()
        self.addCleanup(patcher.stop)
        self.env = {**sem_sessao, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}
        self.git("init", "-q", "-b", "principal")
        escrever(self.repo, INICIAL)
        self.base_sha = self.commitar("inicial")

    def git(self, *args: str) -> str:
        r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=" + "t" + "@" + "t.invalid", "-c", "commit.gpgsign=false",
                            "-C", str(self.repo), *args], capture_output=True, text=True, encoding="utf-8",
                           stdin=subprocess.DEVNULL, env=self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def commitar(self, msg: str) -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", msg)
        return self.git("rev-parse", "HEAD")

    def mudar(self, arquivos: dict) -> str:
        escrever(self.repo, arquivos)
        return self.commitar("mudança")

    def classe(self, arquivos: dict, **opcoes) -> dict:
        self.git("reset", "-q", "--hard", self.base_sha)  # cada caso parte da base, sem somar a mudança do anterior
        head = self.mudar(arquivos)
        return MOD.risco(self.repo, self.base_sha, head, **opcoes)

    def classe_apagando(self, *rels: str) -> dict:
        self.git("reset", "-q", "--hard", self.base_sha)
        for rel in rels:
            (self.repo / rel).unlink()
        return MOD.risco(self.repo, self.base_sha, self.commitar("apaga"))

    def test_hook_que_muda_e_alto_com_dois_revisores_e_um_de_seguranca(self):
        res = self.classe({SKILL + "assets/hooks/guarda.py": "x = 2\n"})
        self.assertEqual(res["classe"], "Alto")
        self.assertEqual(res["arquivos_que_definem"], [SKILL + "assets/hooks/guarda.py"])
        self.assertEqual(res["revisores"], {"quantidade": 2, "modelo": "Opus", "esforco": "alto",
                                            "foco_seguranca": True})
        self.assertEqual(res["rodadas_maximas"], 2)

    def test_so_texto_de_references_e_baixo_com_um_revisor(self):
        res = self.classe({SKILL + "references/exemplo.md": "texto novo\n", SKILL + "assets/templates/NOVO.md": "m\n"})
        self.assertEqual(res["classe"], "Baixo")
        self.assertEqual(res["revisores"], {"quantidade": 1, "modelo": "Sonnet", "esforco": "alto",
                                            "foco_seguranca": False})
        self.assertEqual(res["arquivos_mudados"], 2)

    def test_codigo_do_kit_fora_da_lista_e_medio(self):
        res = self.classe({KIT + "core/events.py": "y = 2\n"})
        self.assertEqual(res["classe"], "Médio")
        self.assertEqual(res["revisores"]["quantidade"], 2)
        self.assertFalse(res["revisores"]["foco_seguranca"])

    def test_o_pior_arquivo_vence_e_so_ele_define(self):
        res = self.classe({SKILL + "references/exemplo.md": "b\n", KIT + "core/events.py": "y = 3\n",
                           SKILL + "assets/hooks/guarda.py": "x = 9\n"})
        self.assertEqual(res["classe"], "Alto")
        self.assertEqual(res["arquivos_que_definem"], [SKILL + "assets/hooks/guarda.py"])
        self.assertEqual(res["por_classe"], {"Baixo": 1, "Médio": 1, "Alto": 1})

    def test_identidade_banco_e_porteiro_do_kit_sao_alto(self):
        for rel in (KIT + "core/db.py", KIT + "porteiro_cliente.py"):
            with self.subTest(rel=rel):
                self.assertEqual(self.classe({rel: "mudou " + rel + "\n"})["classe"], "Alto")

    def test_liberacao_ci_e_script_de_shell_sao_alto(self):
        for rel in ("ferramentas-liberacao/liberar.py", ".github/workflows/ci.yml", SKILL + "assets/host/preparar.ps1",
                    SKILL + "scripts/instalar.sh"):
            with self.subTest(rel=rel):
                self.assertEqual(self.classe({rel: "mudou " + rel + "\n"})["classe"], "Alto")

    def test_caminho_sem_o_prefixo_da_skill_tambem_vale(self):
        # repositório que é a própria pasta da skill: o git mostra `assets/hooks/...` sem o prefixo
        self.assertEqual(MOD.classificar("assets/hooks/guarda.py", "M")[0], "Alto")
        self.assertEqual(MOD.classificar("references/exemplo.md", "M")[0], "Baixo")

    def test_teste_novo_e_baixo_mas_teste_existente_mudado_nao(self):
        self.assertEqual(self.classe({SKILL + "scripts/tests/test_novo.py": "n = 1\n"})["classe"], "Baixo")
        self.assertEqual(MOD.classificar(SKILL + "scripts/tests/test_antigo.py", "M")[0], "Médio")
        self.assertEqual(MOD.classificar(SKILL + "scripts/tests/test_seguranca_antigo.py", "M")[0], "Alto")
        self.assertEqual(MOD.classificar(SKILL + "scripts/tests/test_seguranca_antigo.py", "D")[0], "Alto")
        self.assertEqual(MOD.classificar(SKILL + "scripts/tests/test_seguranca_novo.py", "A")[0], "Baixo")

    def test_teste_de_seguranca_existente_mudado_pelo_diff_e_alto(self):
        res = self.classe({SKILL + "scripts/tests/test_seguranca_antigo.py": "s = 2\n"})
        self.assertEqual(res["classe"], "Alto")

    def test_teste_existente_de_area_alta_mudado_ou_apagado_e_alto(self):
        # o teste do guarda, do segredo e da cifra sai Alto mesmo sem `seguranca` no nome (defeito 1 da rodada 1)
        hooks, segredo = SKILL + "scripts/tests/test_hooks_leitura.py", SKILL + "scripts/tests/test_regras_de_segredo.py"
        cifra = KIT_RAIZ + "tests/test_cifra_copia.py"
        for rel in (hooks, segredo, cifra):
            with self.subTest(muda=rel):
                res = self.classe({rel: "mudou\n"})
                self.assertEqual((res["classe"], res["arquivos_que_definem"]), ("Alto", [rel]))
        for rels in ((hooks,), (segredo,), (cifra,), (segredo, SKILL + "scripts/tests/test_antigo.py")):
            with self.subTest(apaga=rels):
                self.assertEqual(self.classe_apagando(*rels)["classe"], "Alto")
        for nome in ("test_hooks_1710_leitura", "test_hooks", "test_regras_de_segredo", "test_segredos",
                     "test_titular_copia_cifrada", "test_trava_banco_x", "test_navegador", "test_host_projeto_perfil",
                     "test_plugin_candidato_regras", "test_atualizar_fundacao_cifrada", "test_pedido_pelo_servico_179",
                     "test_aceite_risco_canario", "test_aberturas_fluxo", "test_porteiro_fila", "test_backup_sqlite_trava"):
            with self.subTest(nome=nome):
                self.assertEqual(MOD.classificar(SKILL + f"scripts/tests/{nome}.py", "M")[0], "Alto")
        self.assertEqual(MOD.classificar(KIT_RAIZ + "tests/test_fronteiras_codigo.py", "M")[0], "Alto")

    def test_teste_existente_fora_de_area_alta_e_medio_e_apagado_sobe_a_alto(self):
        antigo = SKILL + "scripts/tests/test_antigo.py"
        self.assertEqual(MOD.classificar(antigo, "M")[0], "Médio")
        self.assertEqual(MOD.classificar(SKILL + "scripts/tests/test_matriz.py", "T")[0], "Médio")
        self.assertEqual(MOD.classificar(antigo, "D")[0], "Alto")
        res = self.classe_apagando(antigo)
        self.assertEqual(res["classe"], "Alto")
        self.assertIn("apagado", " ".join(res["motivos"].values()))

    def test_arquivo_novo_so_e_baixo_se_for_test_py_fora_de_hooks_e_host(self):
        esperado = {
            SKILL + "scripts/tests/test_novo.py": "Baixo",
            KIT_RAIZ + "tests/test_novo_do_kit.py": "Baixo",
            SKILL + "assets/hooks/test_x.py": "Alto",
            SKILL + "assets/host/tests/test_y.py": "Alto",
            "ferramentas-liberacao/testes/test_z.py": "Alto",
            SKILL + "scripts/tests/apoio_novo.py": "Médio",  # código que todo teste importa
            SKILL + "scripts/tests/fixture.ps1": "Alto",
            SKILL + "scripts/tests/test_x.sh": "Alto",
        }
        for rel, classe in esperado.items():
            with self.subTest(rel=rel):
                self.assertEqual(MOD.classificar(rel, "A")[0], classe)
        self.assertEqual(self.classe({SKILL + "assets/hooks/test_x.py": "t = 1\n"})["classe"], "Alto")

    def test_apoio_que_todo_teste_importa_mudado_ou_apagado_e_alto(self):
        for rel in (SKILL + "scripts/tests/apoio.py", KIT_RAIZ + "tests/helpers.py"):
            for status in ("M", "D"):
                with self.subTest(rel=rel, status=status):
                    classe, motivo = MOD.classificar(rel, status)
                    self.assertEqual(classe, "Alto")
                    self.assertIn("apoio", motivo)
        self.assertEqual(MOD.classificar(SKILL + "scripts/tests/apoio_outro.py", "M")[0], "Médio")  # só os da lista

    def test_lista_de_alto_cobre_cifra_backup_segredos_e_atualizador(self):
        for rel in (KIT + "core/leia_me_cifrada.py", KIT + "core/backup.py", SKILL + "scripts/segredos.py",
                    SKILL + "scripts/atualizar_fundacao.py"):
            with self.subTest(rel=rel):
                self.assertEqual(MOD.classificar(rel, "M")[0], "Alto")
        self.assertEqual(MOD.classificar(KIT + "core/events.py", "M")[0], "Médio")  # o resto do núcleo não sobe

    def test_motivo_de_codigo_fora_do_kit_nao_fala_do_kit(self):
        fora = MOD.classificar("entrega/gerar_arvore.py", "M")
        dentro = MOD.classificar(KIT + "core/events.py", "M")
        self.assertEqual((fora[0], dentro[0]), ("Médio", "Médio"))
        self.assertNotEqual(fora[1], dentro[1])
        self.assertIn("fora do kit", fora[1])
        self.assertNotIn("fora do kit", dentro[1])

    def test_arquivo_que_o_python_importa_ou_roda_nao_e_texto_sem_codigo(self):  # METODO-2; falha antes da leva C
        # `.pyw` é fonte importável no Windows (`SOURCE_SUFFIXES`), `.pyc` roda sem fonte, e o resto é módulo, pacote
        # ou executável: nenhum é "texto, modelo ou dado sem código" e nenhum fica com um revisor só.
        medio = ("scripts/tests/json.pyw", "scripts/tests/tempfile.pyc", "scripts/modulo.pyd", "scripts/usercustomize.pth",
                 "scripts/lancar", "assets/plugins/x/lancador", "scripts/programa.exe", "scripts/biblioteca.dll",
                 "assets/fundacao-kit/fundacao/core/novo.pyw", "assets/fundacao-kit/tests/test_zz.pyc")
        alto = ("scripts/modulo.psm1", "scripts/modulo.psd1", "scripts/rodar.vbs", "entrega/dist/qualquer.md",
                "entrega/dist/fundacao-ia-multiprojetos-1.7.12.zip", "entrega/dist/anteriores/1.3.4/pacote.skill",
                "scripts/pacote.skill", "scripts/pacote.zip", "scripts/pacote.whl")
        for status in ("A", "M", "T"):
            for rel in medio:
                with self.subTest(rel=rel, status=status):
                    classe, motivo = MOD.classificar(SKILL + rel, status)
                    self.assertEqual(classe, "Médio")
                    self.assertNotIn("sem código", motivo)
            for rel in alto:
                with self.subTest(rel=rel, status=status):
                    classe, motivo = MOD.classificar(SKILL + rel if not rel.startswith("entrega/") else rel, status)
                    self.assertEqual(classe, "Alto")
                    self.assertNotIn("sem código", motivo)
        res = self.classe({SKILL + "scripts/tests/json.pyw": "x = 1\n", SKILL + "references/exemplo.md": "t\n"})
        self.assertEqual((res["classe"], res["arquivos_que_definem"]), ("Médio", [SKILL + "scripts/tests/json.pyw"]))
        res = self.classe({"entrega/dist/pacote.zip": "PK\n"})
        self.assertEqual((res["classe"], res["revisores"]["foco_seguranca"]), ("Alto", True))

    def test_so_texto_de_lista_fechada_e_baixo(self):  # METODO-2; falha antes da leva C
        baixo = ("references/novo.md", "assets/templates/MODELO.md", "assets/templates/LISTA.txt", "scripts/notas.txt",
                 "entrega/auditoria/ROTEIRO.md", "assets/fundacao-kit/README.md")
        for rel in baixo:
            with self.subTest(rel=rel):
                self.assertEqual(MOD.classificar(SKILL + rel, "M")[0], "Baixo")
        medio = ("assets/fundacao-kit/requirements.txt", "assets/fundacao-kit/dados.txt", "assets/host/wsl/config.toml",
                 "scripts/ligacao.lock", "scripts/pagina.html", "scripts/aplicar.patch", "scripts/saida.log",
                 "scripts/.env", "scripts/relatorio.sarif", "assets/templates/MATRIZ.csv", "assets/templates/modelo.json",
                 "assets/plugins/codigo-enxuto/.claude-plugin/plugin.json", "assets/plugins/x/.mcp.json",
                 "assets/plugins/x/hooks/hooks.json", "entrega/dados/fila.jsonl")
        for rel in medio:
            with self.subTest(rel=rel):
                classe, motivo = MOD.classificar(SKILL + rel, "M")
                self.assertIn(classe, ("Médio", "Alto"), rel)
                self.assertNotIn("sem código", motivo)

    def test_troca_de_tipo_nunca_e_baixo(self):  # METODO-2 (estado T); falha antes da leva C
        # o diff não mostra o conteúdo de um arquivo que virou ligação (ou o contrário): texto não é mais só texto
        for rel in ("references/exemplo.md", "assets/templates/NOVO.md", "scripts/notas.txt",
                    "scripts/tests/test_novo.py"):
            with self.subTest(rel=rel):
                self.assertEqual(MOD.classificar(SKILL + rel, "T")[0], "Médio")
        self.assertEqual(MOD.classificar(SKILL + "references/exemplo.md", "M")[0], "Baixo")
        self.assertEqual(MOD.classificar(SKILL + "assets/hooks/guarda.py", "T")[0], "Alto")
        res = self.classe({SKILL + "references/exemplo.md": "t2\n"})
        self.assertEqual(res["classe"], "Baixo")

    def test_area_nao_depende_da_caixa_das_letras(self):  # METODO-2; falha antes da leva C
        esperado = {
            "ASSETS/HOOKS/guarda_novo.py": "Alto",
            "ASSETS/HOOKS/test_guarda.py": "Alto",
            "Assets/Host/wsl/x.py": "Alto",
            "FERRAMENTAS-LIBERACAO/liberar.py": "Alto",
            ".GitHub/Workflows/ci.yml": "Alto",
            "Scripts/Segredos.py": "Alto",
            "SCRIPTS/ATUALIZAR_FUNDACAO.PY": "Alto",
            "References/Seguranca-Isolamento.md": "Alto",
            "Assets/Templates/AGENTS-RAIZ.md": "Alto",
            "assets/templates/AGENTS-RAIZ.md": "Alto",
            "ASSETS/FUNDACAO-KIT/FUNDACAO/PORTEIRO_CLIENTE.PY": "Alto",
            "ASSETS/FUNDACAO-KIT/FUNDACAO/CORE/DB.PY": "Alto",
            "ENTREGA/DIST/pacote.zip": "Alto",
            "Scripts/Tests/Apoio.py": "Alto",
            "Scripts/Outro.py": "Médio",
            "REFERENCES/EXEMPLO.MD": "Baixo",
        }
        for rel, classe in esperado.items():
            for prefixo in ("", SKILL.upper(), "Fundacao-IA-Multiprojetos/"):
                with self.subTest(rel=rel, prefixo=prefixo):
                    self.assertEqual(MOD.classificar(prefixo + rel, "M")[0], classe)
        self.assertEqual(MOD.classificar("ASSETS/HOOKS/test_guarda.py", "A")[0], "Alto")

    def test_scripts_do_metodo_e_da_copia_entram_na_lista_de_alto(self):  # item 3; falha antes da leva C
        for nome in ("leitura_conferida", "modelo_roteirizado", "copia_segura"):
            for status in ("A", "M"):
                with self.subTest(nome=nome, status=status):
                    classe, motivo = MOD.classificar(SKILL + f"scripts/{nome}.py", status)
                    self.assertEqual(classe, "Alto")
                    self.assertIn("segurança", motivo)
            self.assertEqual(MOD.classificar(f"scripts/{nome}.py", "M")[0], "Alto")
            self.assertIn(f"scripts/{nome}.py", MOD.SCRIPTS_ALTO)
        self.assertEqual(MOD.classificar(SKILL + "scripts/tests/test_copia_segura.py", "A")[0], "Baixo")
        self.assertEqual(MOD.classificar(SKILL + "scripts/medir_gasto.py", "M")[0], "Médio")  # o resto não sobe

    def test_base_e_head_sao_validados_antes_de_qualquer_comando(self):
        head = self.mudar({SKILL + "references/exemplo.md": "e\n"})
        chamadas = []
        with mock.patch.object(MOD.CA.subprocess, "run", side_effect=lambda *a, **k: chamadas.append(a)):
            for base, topo in (("HEAD;ls", head), (self.base_sha, "a b"), ("-x", "--help")):
                with self.subTest(base=base, head=topo):
                    with self.assertRaises(MOD.Recusado):
                        MOD.risco(self.repo, base, topo)
        self.assertEqual(chamadas, [])

    def test_muda_limite_sobe_um_lote_de_texto_para_alto(self):
        res = self.classe({SKILL + "references/exemplo.md": "agora o limite é outro\n"}, muda_limite=True)
        self.assertEqual(res["classe"], "Alto")
        self.assertIn("limite", " ".join(res["motivos"].values()))

    def test_muda_limite_nao_rebaixa_nem_soma_ao_codigo(self):
        res = self.classe({SKILL + "references/exemplo.md": "limite novo\n", KIT + "core/events.py": "y = 4\n"},
                          muda_limite=True)
        self.assertEqual((res["classe"], res["arquivos_que_definem"]), ("Alto", [SKILL + "references/exemplo.md"]))
        self.assertEqual(res["por_classe"], {"Baixo": 0, "Médio": 1, "Alto": 1})
        sem = self.classe({SKILL + "references/exemplo.md": "limite novo\n", KIT + "core/events.py": "y = 4\n"})
        self.assertEqual(sem["classe"], "Médio")

    def test_texto_que_declara_limite_e_alto_sem_a_opcao(self):
        res = self.classe({SKILL + "references/seguranca-isolamento.md": "texto\n"})
        self.assertEqual(res["classe"], "Alto")

    def test_diff_vazio_e_base_invalida_sao_recusados(self):
        with self.assertRaises(MOD.Recusado):
            MOD.risco(self.repo, self.base_sha, self.base_sha)
        head = self.mudar({SKILL + "references/exemplo.md": "c\n"})
        for ruim in ("", "-x", "--help", "nao-existe", "0" * 40, "a b", "HEAD;ls"):
            with self.subTest(base=ruim):
                with self.assertRaises(MOD.Recusado):
                    MOD.risco(self.repo, ruim, head)
                with self.assertRaises(MOD.Recusado):
                    MOD.risco(self.repo, self.base_sha, ruim)

    def test_pasta_que_nao_e_repositorio_e_recusada(self):
        vazia = self.base / "vazia"
        vazia.mkdir()
        with self.assertRaises(MOD.Recusado):
            MOD.risco(vazia, "HEAD", "HEAD")

    def test_so_le_sem_shell_e_deixa_a_arvore_como_estava(self):
        head = self.mudar({SKILL + "assets/hooks/guarda.py": "x = 5\n"})
        antes = (self.git("status", "--porcelain"), self.git("rev-parse", "HEAD"), self.git("stash", "list"))
        chamadas = []
        real = subprocess.run

        def espia(*args, **kw):
            chamadas.append((args, kw))
            return real(*args, **kw)

        with mock.patch.object(MOD.CA.subprocess, "run", side_effect=espia):
            MOD.risco(self.repo, self.base_sha, head)
        self.assertTrue(chamadas)
        for args, kw in chamadas:
            self.assertFalse(kw.get("shell"))
            self.assertIsInstance(args[0], list)
            self.assertEqual(args[0][0], "git")
            self.assertEqual(kw.get("stdin"), subprocess.DEVNULL)
            self.assertTrue(set(args[0]) & {"diff", "rev-parse"}, args[0])
        self.assertEqual(antes, (self.git("status", "--porcelain"), self.git("rev-parse", "HEAD"),
                                 self.git("stash", "list")))

    def test_na_sessao_de_projeto_repositorio_de_fora_e_recusado(self):
        head = self.mudar({SKILL + "references/exemplo.md": "d\n"})
        with mock.patch.dict(os.environ, {"FUNDACAO_" + "PROJECT": "outro-projeto"}):
            with self.assertRaises(MOD.Recusado):
                MOD.risco(self.repo, self.base_sha, head)

    def cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-B", str(SCRIPTS / "risco_do_lote.py"), *args], capture_output=True,
                              text=True, encoding="utf-8", env=self.env, stdin=subprocess.DEVNULL, timeout=120)

    def test_linha_de_comando_imprime_json_e_usa_head_por_padrao(self):
        head = self.mudar({SKILL + "assets/hooks/guarda.py": "x = 7\n"})
        p = self.cli("--repositorio", str(self.repo), "--base", self.base_sha, "--head", head)
        self.assertEqual(p.returncode, 0, p.stderr)
        saida = json.loads(p.stdout)
        self.assertEqual(saida["classe"], "Alto")
        self.assertEqual(saida["head"], head)
        p2 = self.cli("--repositorio", str(self.repo), "--base", self.base_sha)
        self.assertEqual((p2.returncode, json.loads(p2.stdout)["head"]), (0, head))
        self.assertTrue(p.stdout.endswith("\n") and "\r" not in p.stdout)

    def test_linha_de_comando_recusa_com_codigo_2_e_sem_json(self):
        p = self.cli("--repositorio", str(self.repo), "--base", "nao-existe")
        self.assertEqual((p.returncode, p.stdout), (2, ""))
        self.assertIn("risco_do_lote:", p.stderr)
        p = self.cli("--repositorio", str(self.repo))
        self.assertEqual((p.returncode, p.stdout), (2, ""))


if __name__ == "__main__":
    unittest.main()
