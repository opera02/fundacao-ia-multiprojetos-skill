"""1.7.12, lote c-hooks, item L1 (F1 da revisão de segurança da 1.7.11.1): o guarda nega o subagente sem a ferramenta.

Na sessão aberta sem `Agent` nem `Task` em FUNDACAO_FERRAMENTAS, todo evento PreToolUse que traz `agent_id` ou
`agent_type` (o de uma ferramenta chamada por um subagente) é negado, de qualquer tipo, embutido inclusive: o subagente
nasceu por um caminho que a sessão não abriu (menção `@`, comando `/`, agente de pasta pulada). Até a 1.7.11.1, o `Read`
de um subagente `Explore` passava nessa sessão. Provas negativas: com `Agent` ou só `Task` na lista, o mesmo evento passa
como antes; a sessão principal sem `Agent` não perde ferramenta.
O que não se mede aqui (canário do titular): se a menção `@` e o comando `/` chegam mesmo ao PreToolUse com essas chaves.
Eventos fictícios; raiz fictícia `/mnt/q/IA/fundacao`; o guarda segue sem abrir arquivo nem criar processo.
"""

from __future__ import annotations

import unittest

from test_hooks_1710 import carregar, decisao, ferramenta, motivo, rodar_vigiado

HOOK = "guarda_ferramentas.py"
RAIZ = "/mnt/q/IA/fundacao"
PROJETO = "juridico-lab"
PASTA = f"{RAIZ}/projects/{PROJETO}"
SEM_AGENTE = "Bash,Read,Edit,Write,Glob,Grep,Skill,TodoWrite"  # o perfil do projeto parcial (sem subagentes)
BASE = {"FUNDACAO_FERRAMENTAS": SEM_AGENTE, "FUNDACAO_RAIZ": RAIZ, "FUNDACAO_PROJECT": PROJETO}
EMBUTIDOS = ("general-purpose", "web-fetch", "Explore", "Plan")
REDATOR = "juridico-lab-redacao:redator"
AGENTES = f"{REDATOR}=Read|Grep|Glob|Write|Edit"
TRECHO = "sem a ferramenta de subagentes"
FERRAMENTAS_DO_SUBAGENTE = (("Read", {"file_path": "x"}), ("Bash", {"command": "ls"}), ("Grep", {"pattern": "x"}),
                            ("Write", {"file_path": "x"}), ("TodoWrite", {}), ("Skill", {"skill": "a:b"}),
                            ("SubagentHandback", {}), ("Agent", {"prompt": "x"}), ("mcp__fundacao__status", {}))


def evento(nome: str, tipo="Explore", agent_id="ag-1", cwd=PASTA, **entrada) -> dict:
    """A ferramenta chamada por um subagente (chaves `agent_id`, `agent_type` e `cwd` do 2.1.302)."""
    e = ferramenta(nome, **entrada)
    if agent_id is not None:
        e["agent_id"] = agent_id
    if tipo is not None:
        e["agent_type"] = tipo
    if cwd is not None:
        e["cwd"] = cwd
    return e


class _Base(unittest.TestCase):
    def setUp(self):
        self.m = carregar(HOOK)

    def negativa(self, event: dict, **variaveis):
        return self.m.decide(event, {**BASE, **variaveis})

    def decide(self, event: dict, **variaveis) -> str:
        return "deny" if self.negativa(event, **variaveis) else "sem_decisao"

    def motivo(self, event: dict, **variaveis) -> str:
        negativa = self.negativa(event, **variaveis)
        return negativa["hookSpecificOutput"]["permissionDecisionReason"] if negativa else ""


class SubagenteSemAFerramentaENegado(_Base):
    def test_embutido_sem_agent_nem_task_e_negado_em_toda_ferramenta(self):
        """Falhava antes: o `Read`, o `Bash` e as demais do embutido passavam (só as travas do tipo e do cwd)."""
        for tipo in EMBUTIDOS:
            for nome, entrada in FERRAMENTAS_DO_SUBAGENTE:
                with self.subTest(tipo=tipo, ferramenta=nome):
                    self.assertEqual(self.decide(evento(nome, tipo, **entrada), FUNDACAO_MCP_PERMITIDAS="fundacao",
                                                 FUNDACAO_MCP_FERRAMENTAS="mcp__fundacao__status",
                                                 FUNDACAO_SKILLS="a:b"), "deny")
                    self.assertIn(TRECHO, self.motivo(evento(nome, tipo, **entrada)))

    def test_agente_de_arquivo_da_ficha_tambem_e_negado(self):
        for nome in ("Read", "Grep", "Write"):
            with self.subTest(ferramenta=nome):
                e = evento(nome, REDATOR, file_path="x")
                self.assertEqual(self.decide(e, FUNDACAO_AGENTES=AGENTES), "deny")
                self.assertIn(TRECHO, self.motivo(e, FUNDACAO_AGENTES=AGENTES))

    def test_basta_uma_das_chaves_do_subagente(self):
        """Só `agent_type` (sem `agent_id`) ou só `agent_id`: também é evento de subagente, e é negado com a mensagem."""
        for e in (evento("Read", "Explore", agent_id=None, file_path="x"), evento("Read", None, file_path="x"),
                  evento("Read", "Plan", agent_id="", file_path="x"), evento("Read", "Plan", cwd=None, file_path="x")):
            with self.subTest(evento=sorted(e)):
                self.assertEqual(self.decide(e), "deny")
                self.assertIn(TRECHO, self.motivo(e))

    def test_a_mensagem_diz_o_que_houve_e_o_que_fazer(self):
        texto = self.motivo(evento("Read", "Explore", file_path="x"))
        for trecho in (TRECHO, "'Read'", "FUNDACAO_FERRAMENTAS", "menção @", "comando /", "titular"):
            self.assertIn(trecho, texto)

    def test_a_mensagem_nao_leva_controle_nem_texto_longo_do_evento(self):
        texto = self.motivo(evento("Read" + "x" * 5000 + "\n\x1b[31m", "Explore"))
        self.assertIn(TRECHO, texto)
        self.assertLess(len(texto), 1500)
        self.assertNotIn("\x1b", texto)
        self.assertNotIn("\n", texto)

    def test_variante_de_caixa_ou_sufixo_nao_conta_como_a_ferramenta(self):
        """O nome tem de ser exato: `agent`, `Agents`, `TASK` ou `Agent*` não contam como a ferramenta."""
        for lista in (SEM_AGENTE + ",agent", SEM_AGENTE + ",Agents", SEM_AGENTE + ",TASK", SEM_AGENTE + ",Agent*"):
            with self.subTest(lista=lista):
                self.assertEqual(self.decide(evento("Read", "Explore", file_path="x"), FUNDACAO_FERRAMENTAS=lista),
                                 "deny")


class ComAFerramentaNadaMuda(_Base):
    """Provas negativas: passavam antes e passam depois."""

    def test_com_agent_ou_so_task_o_embutido_passa_como_antes(self):
        for lista in (SEM_AGENTE + ",Agent", SEM_AGENTE + ",Task", " Task , " + SEM_AGENTE):
            for tipo in EMBUTIDOS:
                with self.subTest(lista=lista, tipo=tipo):
                    self.assertEqual(self.decide(evento("Read", tipo, file_path="x"), FUNDACAO_FERRAMENTAS=lista),
                                     "sem_decisao")
                    self.assertEqual(self.decide(evento("Bash", tipo, command="ls"), FUNDACAO_FERRAMENTAS=lista),
                                     "sem_decisao")

    def test_com_agent_as_outras_travas_seguem(self):
        com = SEM_AGENTE + ",Agent"
        self.assertEqual(self.decide(evento("Read", "fantasma", file_path="x"), FUNDACAO_FERRAMENTAS=com), "deny")
        self.assertEqual(self.decide(evento("Read", "Plan", cwd="/tmp", file_path="x"), FUNDACAO_FERRAMENTAS=com),
                         "deny")
        self.assertEqual(self.decide(evento("Read", REDATOR, file_path="x"), FUNDACAO_FERRAMENTAS=com,
                                     FUNDACAO_AGENTES=AGENTES), "sem_decisao")
        self.assertNotIn(TRECHO, self.motivo(evento("Read", "fantasma", file_path="x"), FUNDACAO_FERRAMENTAS=com))

    def test_a_sessao_principal_sem_agent_nao_perde_ferramenta(self):
        for nome, entrada in (("Read", {"file_path": "x"}), ("Bash", {"command": "ls"}), ("Write", {"file_path": "x"}),
                              ("TodoWrite", {})):
            with self.subTest(ferramenta=nome):
                principal = ferramenta(nome, **entrada)
                self.assertEqual(self.decide(principal), "sem_decisao")
                self.assertEqual(self.decide({**principal, "cwd": "/tmp"}), "sem_decisao")
        # e a própria ferramenta Agent da sessão principal segue negada, como antes (fora da lista)
        self.assertEqual(self.decide(ferramenta("Agent", prompt="x")), "deny")
        self.assertNotIn(TRECHO, self.motivo(ferramenta("Agent", prompt="x")))


class ComoOHostChama(_Base):
    def test_pela_linha_de_comando_e_sem_abrir_arquivo(self):
        """O hook de verdade (`python -I -B`): negativa em JSON só com ASCII; o vigia de auditoria não vê E/S."""
        self.assertEqual(decisao(HOOK, evento("Read", "Explore", file_path="x"), **BASE), "deny")
        self.assertIn(TRECHO, motivo(HOOK, evento("Read", "Explore", file_path="x"), **BASE))
        self.assertEqual(decisao(HOOK, evento("Read", "Explore", file_path="x"),
                                 **{**BASE, "FUNDACAO_FERRAMENTAS": SEM_AGENTE + ",Agent"}), "sem_decisao")
        self.assertEqual(decisao(HOOK, ferramenta("Read", file_path="x"), **BASE), "sem_decisao")
        p = rodar_vigiado(HOOK, evento("Read", "Explore", file_path="x"), **BASE)
        self.assertEqual(p.returncode, 0, p.stderr[-300:])
        self.assertTrue(p.stdout.isascii())
        self.assertIn(b'"deny"', p.stdout)


if __name__ == "__main__":
    unittest.main()
