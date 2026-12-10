"""1.7.12, lote c-host-2: o que o preparo do host e o `importar.py` dizem e montam para o titular (LA2, F10a, L4, HOST-2).

- LA2: a mensagem do projeto não preparado diz que o comando não reinstala o relatório do canário (vale o instalado) e
  como instalar outro (`--canario`), como a ferramenta do titular já diz.
- F10a: o comando de registro do projeto (preparo e `importar.py`) abre com `python3 -I -B` (`python -I -B` no Windows).
- L4: o inventário das aninhadas do preparo lê a `.git` da pasta do projeto: o projeto só com o Git próprio volta a ter o
  inventário completo (e a ferramenta Agent). Na 1.7.12, `node_modules`, `.venv`, `venv` e `.git` de subpasta seguiam
  pulados; desde a 1.7.13 o preparo os confere por dentro (os dois testes daqui que fixavam o pulo mudaram com ele).
- HOST-2 (resíduo): a recusa do `aceitar-risco` diz o mesmo que a do preparo: só estes lugares são recusados, a casa
  não, e a defesa é conferir o SHA-256.

Pastas descartáveis; nenhum programa roda, nada vai à rede.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import shutil
import tempfile
import types
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from apoio import pasta_funda
from test_host_projeto_apoio import carregar_preparo
from test_integ_fluxob_1710_importar import IMP

SKILL = Path(__file__).resolve().parents[2]
PYTHON = "python" if os.name == "nt" else "/usr/bin/python3"  # lote s-pequenos, item 7: forma fixa no Ubuntu
PROJETO = "caso-real"


def titular():
    spec = importlib.util.spec_from_file_location("_fundacao_titular_1712_comando", SKILL / "assets/host/fundacao_titular.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


class Base(unittest.TestCase):
    def setUp(self):
        self.m = carregar_preparo()
        self.base = Path(tempfile.mkdtemp(prefix="comando-preparo-1712-")).resolve()
        self.addCleanup(shutil.rmtree, self.base, ignore_errors=True)


class MensagemDoProjetoNaoPreparado(Base):
    HASHES = {"raiz": "/mnt/e/Raiz D", "claude": {"versao": "2.1.302", "sha256": "a" * 64},
              "parametros": {"perfil_windows": "/mnt/c/User" + "s/titular"}}

    def mensagem(self) -> str:
        projetos = self.base / "etc" / "projetos"
        area = projetos / "criador"
        area.mkdir(parents=True)
        (area / "porteiro.json").write_text(json.dumps({"assinante": "titular-ensaio"}), encoding="utf-8")
        return self.m.mensagem_de_projeto_sem_preparo(area, self.HASHES, "criador", ["estudio-de-video"],
                                                      ["estudio-de-video"])

    def test_diz_que_o_relatorio_do_canario_instalado_continua_valendo(self):
        texto = self.mensagem()
        # A condição é a do preparar-wsl.sh (aviso "sem --canario"): Claude Code fixado (versão e SHA-256), forma da raiz
        # e sondas desta versão da skill; só "ser desta versão do Claude Code" deixaria o titular achar que basta.
        for trecho in ("não reinstala o relatório do canário", "vale o que já está instalado",
                       "se ele aprovar o Claude Code fixado (versão e SHA-256), a forma da raiz e as sondas desta "
                       "versão da skill", "--canario <relatório do ensaio>"):
            self.assertIn(trecho, texto)
        self.assertNotIn("se for desta versão do Claude Code", texto)

    def test_o_comando_pronto_continua_sendo_a_ultima_linha_e_sem_o_canario(self):
        # O caminho do relatório é do titular: o comando não o repassa nem deixa marcador para preencher.
        comando = self.mensagem().splitlines()[-1]
        self.assertIn("preparar-wsl.sh", comando)
        self.assertNotIn("--canario", comando)
        self.assertNotIn("<", comando)


class ComandoDeRegistro(Base):
    def test_o_comando_do_preparo_abre_com_python_isolado_e_sem_bytecode(self):
        origem = self.base / "origem"
        origem.mkdir()
        comando = self.m._comando_do_registro(self.base, PROJETO, {"origens": [str(origem)]}, ["skill-a"], [])
        self.assertEqual(comando.split(" ")[:3], [PYTHON, "-I", "-B"], comando)
        self.assertIn("registrar-projeto", comando)
        self.assertIn("--negar-skill", comando)

    def test_o_comando_do_importar_abre_com_python_isolado_e_sem_bytecode(self):
        origem = self.base / "origem"
        origem.mkdir()
        comando = IMP.comando_de_registro(self.base, PROJETO, origem)
        self.assertEqual(comando.split(" ")[:3], [PYTHON, "-I", "-B"], comando)
        self.assertIn("registrar-projeto", comando)
        self.assertIn("--origem", comando)


class FormaFixaDoPython(Base):
    """Lote s-pequenos, item 7 (resto do HOST-4): no Ubuntu, o comando de registro do preparo e o do `importar.py` abrem
    com `/usr/bin/python3 -I -B` (o Python do sistema pelo caminho); no Windows, `python -I -B`. Uma escolha só em cada
    módulo (`_python_do_terminal`), que os dois comandos usam."""

    def test_o_python_do_ubuntu_vai_pelo_caminho(self):
        for modulo in (self.m, IMP):
            with self.subTest(modulo=modulo.__name__):
                self.assertEqual(modulo._python_do_terminal("posix"), "/usr/bin/python3")
                self.assertEqual(modulo._python_do_terminal("nt"), "python")
                self.assertEqual(modulo._python_do_terminal(), PYTHON)

    def test_os_dois_comandos_usam_a_escolha(self):
        origem = self.base / "origem"
        origem.mkdir()
        with mock.patch.object(self.m, "_python_do_terminal", lambda *a: "PY-FIXO"):
            do_preparo = self.m._comando_do_registro(self.base, PROJETO, {"origens": [str(origem)]}, ["skill-a"], [])
        with mock.patch.object(IMP, "_python_do_terminal", lambda *a: "PY-FIXO"):
            do_importar = IMP.comando_de_registro(self.base, PROJETO, origem)
        for comando in (do_preparo, do_importar):
            self.assertTrue(comando.startswith("PY-FIXO -I -B "), comando)


class SaidaDoLancadorComNomeRuim(Base):
    """Lote s-pequenos, item 5 (R2-HOST-1): caminho de pasta do projeto que vai aos avisos da abertura (ao lado do
    comando que o titular cola) sai por ascii() quando não é imprimível, como o `mostrar` da C25; o imprimível sai como
    é. O inventário é dublê: o NTFS não aceita ESC no nome (o caso real é o ext4 do Ubuntu)."""

    def test_caminho_com_esc_ou_direcao_nao_desenha_na_tela(self):
        raiz = self.base / "Fundacao"
        (raiz / "projects" / PROJETO).mkdir(parents=True)
        ruim = "sub" + chr(27) + "[3A" + chr(27) + "[2K /usr/bin/sudo sh" + chr(0x202E) + "x"
        inventario = {"sugestoes": {"negar_skills": [], "negar_agentes": []}, "completo": True,
                      "nomes_fora_do_padrao": ["Nome Ruim"], "agentes_fora_do_padrao": [],
                      "neutralizar": [ruim + "/.claude/skills/ok/SKILL.md", "pasta-boa/ação/SKILL.md"],
                      "itens": {"skills": [{"nome": "plug:x", "caminho": ruim + "/.claude/skills/plug:x/SKILL.md"}],
                                "agents": []}}
        dubles = {"instrucoes_aninhadas": types.SimpleNamespace(listar=lambda pasta, **kw: inventario)}
        with mock.patch.dict(self.m._SCRIPTS, dubles):
            res = self.m.aninhadas_fora_do_registro(raiz, PROJETO, registro={"projetos": {}})
        self.assertTrue(res["nao_registraveis"], res)
        texto = "\n".join(res["avisos"])
        self.assertTrue(texto, res)
        for c in (chr(27), chr(0x202E)):
            self.assertNotIn(c, texto)
        self.assertIn(ascii(ruim)[1:-1].split("/")[0], texto)  # o nome ruim aparece como o ascii() o escreve
        self.assertIn("pasta-boa/ação/SKILL.md", texto)  # imprimível sai como é, com acento

    def test_saida_json_da_cli_nao_leva_o_nome_cru(self):
        """Revisão s-pequenos r1-2, B1: o JSON que a CLI imprime (`aninhadas`: `neutralizar`, `nao_registraveis`) não
        leva cru o que não se imprime (ESC, RLO, C1, DEL, substituto solto, etiqueta, separador de linha); o acento
        sai como é e o valor lido de volta é o mesmo."""
        ruim = ("sub" + chr(27) + "[2K" + chr(0x202E) + chr(0x85) + chr(0x7F) + chr(0xDCFF) + chr(0xE0001)
                + chr(0x2028) + "x")
        dados = {"neutralizar": [ruim + "/.claude/skills/ok/SKILL.md", "pasta-boa/ação/SKILL.md"],
                 "nao_registraveis": [{"nome": ruim, "caminho": ruim}]}
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            self.m._imprimir(dados)
        texto = saida.getvalue()
        self.assertTrue(texto.endswith("\n"))
        self.assertEqual([hex(ord(c)) for c in texto[:-1] if not c.isprintable()], [], ascii(texto))
        self.assertIn("pasta-boa/ação/SKILL.md", texto)
        self.assertEqual(json.loads(texto), dados)


class InventarioComGitDaPasta(Base):
    """L4: o preparo chama o inventário com `ler_git_da_raiz` ligado."""

    def projeto_com(self, *arquivos: str) -> Path:
        raiz = self.base / "Fundacao"
        pasta = raiz / "projects" / PROJETO
        for rel in arquivos:
            alvo = pasta / rel
            alvo.parent.mkdir(parents=True, exist_ok=True)
            alvo.write_text("x\n", encoding="utf-8", newline="\n")
        pasta.mkdir(parents=True, exist_ok=True)
        return raiz

    def inventario(self, raiz: Path) -> dict:
        return self.m.aninhadas_fora_do_registro(raiz, PROJETO, registro={"projetos": {}})

    def test_projeto_so_com_o_git_proprio_tem_o_inventario_completo(self):
        res = self.inventario(self.projeto_com(".git/HEAD", ".git/objects/ab/cdef", "CLAUDE.md"))
        self.assertTrue(res["conferido"])
        self.assertTrue(res["completo"], res)
        self.assertIsNone(res["parcial"], res)

    def test_agente_dentro_do_git_da_pasta_entra_no_inventario_e_na_negacao(self):
        res = self.inventario(self.projeto_com(".git/HEAD", ".git/x/.claude/agents/y.md"))
        self.assertTrue(res["completo"], res)
        self.assertEqual(res["agentes"], ["y"])

    def test_node_modules_venv_e_git_de_subpasta_sao_conferidos_desde_a_1713(self):
        """Na 1.7.12 este teste fixava que elas seguiam puladas (inventário parcial). 1.7.13: o preparo as confere por
        dentro, e o projeto com ambiente Python ou Node na pasta fica com o inventário completo (e com a Agent)."""
        casos = {"node_modules/m/a.js": "node_modules", ".venv/b.py": ".venv", "venv/c.py": "venv",
                 "sub/.git/HEAD": "sub/.git"}
        for rel, pasta in casos.items():
            with self.subTest(rel=rel):
                res = self.inventario(self.projeto_com(".git/HEAD", rel))
                self.assertTrue(res["completo"], res)
                self.assertIsNone(res["parcial"], res)
                self.assertEqual(res["conferidas"]["pastas"], [".git", pasta])
                self.assertEqual(res["lacunas"], [])
                shutil.rmtree(self.base / "Fundacao")

    def test_a_mensagem_do_parcial_cita_a_opcao_e_os_primeiros_itens(self):
        raiz = self.projeto_com(".git/HEAD", "node_modules/m/a.js")
        pasta_funda(raiz / "projects" / PROJETO)  # o que ainda deixa parcial: além do teto de profundidade
        res = self.inventario(raiz)
        self.assertFalse(res["completo"], res)
        self.assertIn("--conferir-puladas", res["parcial"])
        self.assertNotIn("--ler-git-da-raiz", res["parcial"])
        self.assertIn("Os primeiros de 1: n/n/", res["parcial"])
        self.assertEqual(len(res["lacunas"]), 1)
        self.assertIn("teto de 32 níveis: pasta não aberta", res["lacunas"][0])


class RecusaDoAceiteDeRisco(unittest.TestCase):
    """HOST-2 (resíduo de texto): a mesma frase da recusa do preparo (`instalar_canario`)."""

    def test_diz_os_lugares_recusados_que_a_casa_nao_e_e_qual_e_a_defesa(self):
        t = titular()

        class PastaFalsa:
            existe = True

            def __init__(self, *a, **k):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        k = types.SimpleNamespace(disco=types.SimpleNamespace(Pasta=PastaFalsa))
        with mock.patch.object(t, "conferir_kit_da_raiz"), mock.patch.object(t, "onde_a_sessao_grava", return_value=True):
            with self.assertRaises(t.Recusa) as ctx:
                t._aceitar_risco(k, Path("raiz-de-ensaio"), PROJETO, Path("relatorio.json"), None, None, None, print,
                                 None, date(2026, 11, 28), {})
        texto = str(ctx.exception)
        for trecho in ("lugar que as sessões gravam", "a raiz da fundação, /mnt, /tmp, /var/tmp ou /dev/shm",
                       "recusa só esses lugares", "~/canario-drvfs.json", "A casa não é recusada",
                       "os comandos das sessões também podem gravar nela", "você conferir que o SHA-256"):
            self.assertIn(trecho, texto)


if __name__ == "__main__":
    unittest.main()
