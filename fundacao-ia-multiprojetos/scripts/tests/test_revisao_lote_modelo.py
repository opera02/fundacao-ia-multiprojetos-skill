"""Modelo `assets/templates/REVISAO-LOTE.md` (1.7.12, E2 e ideia I1 do estudo do elephant-goldfish-model) e o campo de
risco do lote em `assets/templates/PASSAGEM.md`.

O modelo traz a rubrica C1 a C6 com nota 0, 1 ou 2, os três vereditos por regra fixa, os campos de seguimento, a tabela
de risco (que tem de concordar com `scripts/risco_do_lote.py`), o teto de 2 rodadas e a resposta do autor em quatro
categorias com a lista de assentados. Confere também o item 8 de `references/capacidades/02-agentes-subagentes.md`
(fase 4): cita o modelo, o script, o teto de 2 rodadas e o que a prova retroativa mediu.
"""

from __future__ import annotations

import importlib.util
import re
import unittest

from apoio import SCRIPTS, SKILL
from test_referencias_decisoes import secao

MODELO = SKILL / "assets" / "templates" / "REVISAO-LOTE.md"
PASSAGEM = SKILL / "assets" / "templates" / "PASSAGEM.md"


def plano(texto: str) -> str:
    return " ".join(texto.replace("\n> ", "\n").split())


def tabela(texto: str, cabecalho: str) -> list[list[str]]:
    """Linhas (células) da tabela Markdown cujo cabeçalho começa por `cabecalho`, sem o cabeçalho e o separador."""
    linhas = texto.splitlines()
    inicio = next(i for i, l in enumerate(linhas) if l.startswith(cabecalho))
    saida = []
    for l in linhas[inicio + 2:]:
        if not l.startswith("|"):
            break
        saida.append([c.strip() for c in l.strip().strip("|").split("|")])
    return saida


class TestModeloDeRevisaoDeLote(unittest.TestCase):
    def setUp(self):
        self.bruto = MODELO.read_bytes().decode("utf-8")
        self.texto = plano(self.bruto)

    def test_arquivo_em_lf_e_curto(self):
        self.assertNotIn("\r", self.bruto)
        self.assertLessEqual(len(self.bruto.splitlines()), 90)

    def test_rubrica_de_seis_criterios_com_notas_0_1_2(self):
        linhas = tabela(self.bruto, "| Critério | 0 | 1 | 2 |")
        self.assertEqual([l[0] for l in linhas],
                         ["C1 Correção", "C2 Verificação", "C3 Escopo", "C4 Repetição", "C5 Manutenção", "C6 Passagem"])
        for linha in linhas:
            self.assertEqual(len(linha), 4, linha)
            self.assertTrue(all(linha), linha)
        c2 = " ".join(linhas[1])
        for trecho in ("falhava antes", "test_fronteiras_codigo", "test_revisao_seguranca_177c_atualizador",
                       "de nome igual ao arquivo", "linha final do unittest"):
            self.assertIn(trecho, c2)
        self.assertIn("enfraqueceu teste", " ".join(linhas[2]))
        self.assertIn("350 linhas", " ".join(linhas[4]))
        self.assertIn("SHA-256", " ".join(linhas[5]))
        self.assertIn("nota 0, 1 ou 2", self.texto)
        self.assertIn("arquivo:linha", self.texto)

    def test_tres_vereditos_por_regra_fixa(self):
        for trecho in ("**Bloquear:** C1, C2 ou C3 = 0, ou defeito alto",
                       "**Revisar:** sem Bloquear, e algum de C4 a C6 = 0, ou C1, C2 ou C3 = 1, ou defeito médio",
                       "**Aceitar:** C1, C2 e C3 = 2, nenhum 0 e só defeitos baixos",
                       "vai também à revisão de segurança", "correções exigidas",
                       "o coordenador confere o diff contra a lista, sem nova rodada de revisão",
                       "pela regra, não por opinião"):
            self.assertIn(trecho, self.texto)

    def test_campos_de_seguimento(self):
        for trecho in ("Evidência que falta:", "Correções exigidas (numeradas):", "Gatilho da próxima revisão:"):
            self.assertIn(trecho, self.texto)

    def test_tabela_de_risco_concorda_com_o_script(self):
        spec = importlib.util.spec_from_file_location("risco_do_lote_modelo", SCRIPTS / "risco_do_lote.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        linhas = {l[0]: l for l in tabela(self.bruto, "| Classe | Revisores |")}
        self.assertEqual(sorted(linhas), ["Alto", "Baixo", "Médio"])
        for classe, esperado in mod.REVISORES.items():
            _, quantos, modelo = linhas[classe][:3]
            self.assertEqual(int(quantos), esperado["quantidade"], classe)
            self.assertIn(esperado["modelo"], modelo)
            self.assertIn("esforço alto", modelo)
            self.assertEqual("foco em segurança" in modelo, esperado["foco_seguranca"], classe)
        self.assertEqual(mod.RODADAS_MAXIMAS, 2)
        self.assertIn("scripts/risco_do_lote.py", self.texto)
        for trecho in ("pelo pior arquivo do diff", "no máximo 2 rodadas",
                       "não abre 3ª rodada automática", "o coordenador decide"):
            self.assertIn(trecho, self.texto)

    def test_lote_da_liberacao_e_alto_a_mao_porque_a_pasta_nao_e_repositorio(self):
        for trecho in ("`ferramentas-liberacao/` não está em repositório Git", "o script não mede",
                       "lote só dessa pasta é Alto, à mão"):
            self.assertIn(trecho, self.texto)
        spec = importlib.util.spec_from_file_location("risco_do_lote_aviso", SCRIPTS / "risco_do_lote.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertIn("não está em repositório Git", " ".join(mod.__doc__.split()))

    def test_resposta_do_autor_em_quatro_categorias(self):
        linhas = tabela(self.bruto, "| Resposta | Quando |")
        self.assertEqual([l[0] for l in linhas], ["CONTESTA", "LEVA AO TITULAR", "CORRIGE", "ANOTA"])
        self.assertTrue(all(len(l) == 3 and all(l) for l in linhas), linhas)
        self.assertIn("`arquivo:linha` que o revisor podia ler", " ".join(linhas[0]))
        for trecho in ("Cada defeito recebe uma só resposta", "A gravidade não muda na resposta",
                       "Contestação sem evidência que se confira vira CORRIGE ou LEVA AO TITULAR"):
            self.assertIn(trecho, self.texto)

    def test_lista_de_assentados_e_laco_que_para(self):
        for trecho in ("**Assentados**", "não reabrem sem evidência nova",
                       "Defeito dado como corrigido que volta no mesmo ponto reabre: a correção falhou",
                       "vai-e-volta", "o laço para e o coordenador decide", "tema novo só se for defeito alto"):
            self.assertIn(trecho, self.texto)
        self.assertIn("| # | Defeito | Resposta | Evidência | Rodada |", self.bruto)

    def test_o_modelo_cita_o_muda_limite(self):
        """Lote s-fecho (sugestão do dono do texto, t-leigo-agentes; METODO-4): o modelo manda rodar o script com
        `--muda-limite` quando o diff muda comando que o titular cola, permissão ou limite declarado."""
        self.assertIn("rode o script com `--muda-limite`", self.texto)

    def test_origens_citadas_so_como_ideia_com_commit(self):
        for trecho in ("learn-harness-engineering", "elephant-goldfish-model", "`a9342ff`", "`67353fc`",
                       "Nenhum texto copiado"):
            self.assertIn(trecho, self.texto)
        # rótulos que o teste de avisos de terceiros leria como proposta ou origem sem entrada: nenhum
        self.assertIsNone(re.search(r"(?i)análise d[oa] |método adaptado de |\[Decisão; ", self.texto))
        self.assertIsNone(re.search(r"[a-z]-[a-z0-9-]+,\s+(?:[Pp]ropostas?\s+\d|P\d)", self.texto))


class TestCapacidade02CitaARevisaoDeLote(unittest.TestCase):
    def setUp(self):
        texto = (SKILL / "references" / "capacidades" / "02-agentes-subagentes.md").read_text(encoding="utf-8")
        self.impl = plano(secao(texto, "Implementação"))
        self.verificacao = plano(secao(texto, "Verificação"))

    def test_item_8_cita_o_modelo_o_script_e_o_teto(self):
        for trecho in ("`assets/templates/REVISAO-LOTE.md`", "scripts/risco_do_lote.py",
                       "Teto de 2 rodadas por lote", "não abre 3ª rodada automática", "CONTESTA", "LEVA AO TITULAR",
                       "lista de assentados", "a mensagem final do revisor e do executor é a entrega",
                       "`ferramentas-liberacao/` não está em repositório Git",
                       "learn-harness-engineering", "elephant-goldfish-model", "everything-claude-code"):
            self.assertIn(trecho, self.impl)
        # os dois nomes de arquivo citados existem na árvore: texto não promete o que o código não tem
        self.assertTrue((SKILL / "assets" / "templates" / "REVISAO-LOTE.md").is_file())
        self.assertTrue((SCRIPTS / "risco_do_lote.py").is_file())

    def test_item_8_diz_o_que_a_prova_mediu_com_o_rotulo_e_o_limite(self):
        for trecho in ("6 a 9 dos 15 defeitos médios teriam passado",
                       "[Medido em 10/11/2026, leitura retroativa, sem juiz independente]",
                       "Risco médio e alto seguem com dois revisores"):
            self.assertIn(trecho, self.impl)

    def test_item_8_cita_o_muda_limite(self):
        """Lote s-fecho (sugestão do dono do texto, t-leigo-agentes; METODO-4, CONSOLIDADO-R2 §4 item 9)."""
        self.assertIn("se você não passar `--muda-limite`, que sobe a Alto o que sairia Baixo", self.impl)

    def test_tabela_de_verificacao_nao_abre_terceira_rodada(self):
        self.assertIn("| Lote com Revisar ou Bloquear na 2ª rodada | não abre 3ª rodada automática; o coordenador "
                      "decide e registra |", self.verificacao)


class TestPassagemTemRiscoDoLote(unittest.TestCase):
    def test_campo_de_risco_e_veredito_e_ainda_cabe_em_30_linhas(self):
        bruto = PASSAGEM.read_bytes().decode("utf-8")
        texto = plano(bruto)
        self.assertIn("Risco do lote (classe e o arquivo que a define, de `scripts/risco_do_lote.py`) e veredito de "
                      "cada rodada:", texto)
        self.assertIn("modelo lido do rastro", texto)  # o campo antigo da mesma linha continua
        self.assertLessEqual(len(bruto.splitlines()), 30)
        self.assertNotIn("\r", bruto)


if __name__ == "__main__":
    unittest.main()
