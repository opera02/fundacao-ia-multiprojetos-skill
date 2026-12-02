"""1.7.12, lote c-hooks: três ajustes pequenos nos hooks e no perfil do projeto no Ubuntu.

- MS1 (decisão 12 do escopo, endurece): o `guarda_ferramentas.py` nega toda ferramenta MCP quando FUNDACAO_MCP_FERRAMENTAS
  falta no ambiente. Até a 1.7.11.1, sem a variável valia o servidor inteiro (o comportamento da 1.7.10). O perfil gerado
  sempre a traz (`settings.wsl.json`), então o efeito prático hoje é nenhum: é defesa em camadas.
- B26: as regras que o `sinais_sessao.py` dá ao subagente no SubagentStart dizem para usar só `$TMPDIR/subagentes/<id>`
  e não apagar o resto do temporário. É orientação, não barreira: nada no host impede o subagente de apagar.
- B24: no perfil do Ubuntu, os dois hooks do SubagentStart ganham prazo de 10 s (o disco `/mnt/e` é lento); os do
  SessionStart ficam em 3 s. O tempo real do hook no `/mnt/e` não foi medido: o 10 é o da decisão 12.
Eventos fictícios; sem rede, sem serviço e sem host real.
"""

from __future__ import annotations

import json
import subprocess
import sys
import unittest

from apoio import ENV, SKILL
from test_hooks_1710 import FERRAMENTAS, carregar, decisao, ferramenta, motivo

GUARDA = "guarda_ferramentas.py"
SERVIDOR = "fundacao"
NOME_MCP = f"mcp__{SERVIDOR}__status"
PERFIL_WSL = SKILL / "assets" / "host" / "wsl" / "settings.wsl.json"
SINAIS = SKILL / "assets" / "hooks" / "sinais_sessao.py"


class Ms1McpSemAListaDeFerramentas(unittest.TestCase):
    def setUp(self):
        self.m = carregar(GUARDA)

    def negativa(self, nome=NOME_MCP, **env):
        return self.m.decide(ferramenta(nome), {"FUNDACAO_FERRAMENTAS": FERRAMENTAS, **env})

    def test_servidor_liberado_sem_a_variavel_nega(self):
        """Falhava antes: sem FUNDACAO_MCP_FERRAMENTAS o servidor liberado passava inteiro."""
        for nome in (NOME_MCP, f"mcp__{SERVIDOR}__excluir_tudo", f"mcp__{SERVIDOR}__x"):
            with self.subTest(nome=nome):
                self.assertTrue(self.negativa(nome, FUNDACAO_MCP_PERMITIDAS=SERVIDOR))
        texto = self.negativa(FUNDACAO_MCP_PERMITIDAS=SERVIDOR)["hookSpecificOutput"]["permissionDecisionReason"]
        for trecho in ("FUNDACAO_MCP_FERRAMENTAS", "ausente", "nenhuma MCP vale", "titular"):
            self.assertIn(trecho, texto)
        self.assertNotIn("malformada", texto)

    def test_com_a_variavel_nada_muda(self):
        """Prova negativa: com o nome exato na lista, passa como antes; fora dela, vazia ou malformada, nega."""
        self.assertIsNone(self.negativa(FUNDACAO_MCP_PERMITIDAS=SERVIDOR, FUNDACAO_MCP_FERRAMENTAS=NOME_MCP))
        for lista in ("", f"mcp__{SERVIDOR}__outra", "mcp__*"):
            with self.subTest(lista=lista):
                self.assertTrue(self.negativa(FUNDACAO_MCP_PERMITIDAS=SERVIDOR, FUNDACAO_MCP_FERRAMENTAS=lista))
        texto = self.negativa(FUNDACAO_MCP_PERMITIDAS=SERVIDOR, FUNDACAO_MCP_FERRAMENTAS="mcp__*")
        self.assertIn("malformada", texto["hookSpecificOutput"]["permissionDecisionReason"])

    def test_ferramenta_que_nao_e_mcp_nao_depende_da_variavel(self):
        for nome in ("Read", "Bash", "TodoWrite"):
            with self.subTest(nome=nome):
                self.assertIsNone(self.negativa(nome, FUNDACAO_MCP_PERMITIDAS=SERVIDOR))

    def test_subagente_embutido_sem_a_variavel_tambem_e_negado(self):
        raiz = "/mnt/q/IA/fundacao"
        e = ferramenta(NOME_MCP) | {"agent_id": "ag-1", "agent_type": "general-purpose",
                                    "cwd": f"{raiz}/projects/juridico-lab"}
        env = {"FUNDACAO_FERRAMENTAS": FERRAMENTAS, "FUNDACAO_RAIZ": raiz, "FUNDACAO_PROJECT": "juridico-lab",
               "FUNDACAO_MCP_PERMITIDAS": SERVIDOR}
        self.assertTrue(self.m.decide(e, env))
        self.assertIsNone(self.m.decide(e, {**env, "FUNDACAO_MCP_FERRAMENTAS": NOME_MCP}))

    def test_pela_linha_de_comando(self):
        self.assertEqual(decisao(GUARDA, ferramenta(NOME_MCP), FUNDACAO_FERRAMENTAS=FERRAMENTAS,
                                 FUNDACAO_MCP_PERMITIDAS=SERVIDOR), "deny")
        self.assertIn("ausente", motivo(GUARDA, ferramenta(NOME_MCP), FUNDACAO_FERRAMENTAS=FERRAMENTAS,
                                        FUNDACAO_MCP_PERMITIDAS=SERVIDOR))
        self.assertEqual(decisao(GUARDA, ferramenta(NOME_MCP), FUNDACAO_FERRAMENTAS=FERRAMENTAS,
                                 FUNDACAO_MCP_PERMITIDAS=SERVIDOR, FUNDACAO_MCP_FERRAMENTAS=NOME_MCP), "sem_decisao")


class B26TemporarioDoSubagente(unittest.TestCase):
    TRECHOS = ("$TMPDIR/subagentes/<id>", "não apague", "resto de $TMPDIR")

    def test_as_regras_do_subagente_falam_do_temporario(self):
        """Falhava antes: o texto não dizia nada do temporário (um subagente apagou o de outro)."""
        texto = carregar("sinais_sessao.py").regras_do_subagente("ensaio-ficticio")
        for trecho in self.TRECHOS:
            self.assertIn(trecho, texto)

    def test_o_codigo_diz_que_e_orientacao_e_nao_barreira(self):
        doc = carregar("sinais_sessao.py").regras_do_subagente.__doc__
        self.assertIn("orientação, não barreira", doc)

    def test_pelo_hook_como_o_host_chama(self):
        env = {k: v for k, v in ENV.items() if not k.startswith("FUNDACAO_")}
        env["FUNDACAO_PROJECT"] = "ensaio-ficticio"
        entrada = {"hook_event_name": "SubagentStart", "agent_id": "SEGREDO-id", "agent_type": "Explore"}
        r = subprocess.run([sys.executable, "-I", "-B", str(SINAIS)], input=json.dumps(entrada).encode(),
                           capture_output=True, env=env, timeout=10)
        self.assertEqual((r.returncode, r.stderr), (0, b""))
        texto = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
        for trecho in self.TRECHOS:
            self.assertIn(trecho, texto)
        self.assertNotIn("SEGREDO", texto)  # o id do evento não volta no texto
        self.assertLess(len(r.stdout), 1500)


class B24PrazoDoSubagentStart(unittest.TestCase):
    def setUp(self):
        self.perfil = json.loads(PERFIL_WSL.read_text(encoding="utf-8"))

    def prazos(self, evento: str) -> list:
        return [(g["matcher"], h["args"][-1], h["timeout"]) for g in self.perfil["hooks"][evento] for h in g["hooks"]]

    def test_subagentstart_tem_prazo_de_10_s_nos_dois_hooks(self):
        """Falhava antes: os dois tinham 3 s."""
        prazos = self.prazos("SubagentStart")
        self.assertEqual([p[1] for p in prazos], ["{{HOOK_SINAIS}}", "{{HOOK_REGRAS}}"])
        self.assertEqual([p[2] for p in prazos], [10, 10])

    def test_sessionstart_fica_em_3_s_e_o_pretooluse_em_10(self):
        self.assertEqual([p[2] for p in self.prazos("SessionStart")], [3, 3])
        self.assertEqual({p[2] for p in self.prazos("PreToolUse")}, {10})

    def test_o_hook_do_subagente_segue_bloqueando_ao_falhar(self):
        """Confere só o campo `onFailure` do perfil (`block` no hook de sinais, `continue` no de regras). Que o
        subagente pare quando o hook falha não se mede aqui: o host faz da falha um aviso, e o SubagentStart que falha
        não para o subagente (references/fontes-verificadas.md; lote s-fecho, item 26 da revisão R2)."""
        grupos = self.perfil["hooks"]["SubagentStart"]
        self.assertEqual([g["hooks"][0]["onFailure"] for g in grupos], ["block", "continue"])


if __name__ == "__main__":
    unittest.main()
