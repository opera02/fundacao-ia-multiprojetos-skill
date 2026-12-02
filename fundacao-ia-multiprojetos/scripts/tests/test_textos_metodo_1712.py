"""Textos de método da 1.7.12 (fase 4): o passo do titular com "onde, o que esperar, se falhar" e o comando de desfazer
em `references/comunicacao-leigo.md` (ideia I3 do estudo do elephant-goldfish-model), e o roteiro de divergência entre
texto e código em `entrega/auditoria/ROTEIRO-DIVERGENCIA.md` (ideia I2). O item 8 do `02-agentes-subagentes.md` é
conferido em `test_revisao_lote_modelo.py`.

Os testes prendem o que os textos prometem: as palavras que o leitor novo procura, o rótulo de evidência com o limite
medido e, onde o texto cita uma saída do código, que o código a imprime.
"""

from __future__ import annotations

import unittest

from apoio import SCRIPTS, SKILL
from test_referencias_decisoes import secao

LEIGO = SKILL / "references" / "comunicacao-leigo.md"
ROTEIRO = SKILL.parent / "entrega" / "auditoria" / "ROTEIRO-DIVERGENCIA.md"


def plano(texto: str) -> str:
    return " ".join(texto.split())


class TestComunicacaoLeigoPassoDoTitular(unittest.TestCase):
    def setUp(self):
        self.texto = LEIGO.read_text(encoding="utf-8")
        self.s6 = plano(secao(self.texto, "6. Passo do titular"))

    def test_todo_passo_diz_onde_o_que_esperar_e_se_falhar(self):
        for trecho in ("**Onde rodar:**", "**O que esperar:**", "**Se falhar:**",
                       "Todo passo que a folha ou a mensagem pede ao titular traz três linhas"):
            self.assertIn(trecho, self.s6)

    def test_procedimento_do_leitor_sem_contexto_antes_de_entregar_a_folha(self):
        for trecho in ("Antes de entregar a folha, um leitor sem contexto", "marca NAO DIZ",
                       "paráfrase errada também é achado", "A folha só sai depois de fechar as lacunas reais"):
            self.assertIn(trecho, self.s6)

    def test_medida_com_rotulo_e_limite(self):
        self.assertIn("[Medido em 10/11/2026, leitura sem execução, leitor modelo e não o titular", self.s6)
        self.assertIn("9 lacunas reais", self.s6)
        self.assertIn("A prova não mede se um leigo de verdade erraria", self.s6)

    def test_o_exemplo_cita_uma_linha_que_o_codigo_imprime(self):
        self.assertIn("relatório gravado em", self.s6)
        codigo = (SCRIPTS / "ensaio_isolamento_wsl.py").read_text(encoding="utf-8")
        self.assertIn('print(f"relatório gravado em {destino}', codigo)

    def test_comando_de_desfazer_nunca_vai_junto_dos_comandos_a_rodar(self):
        s3 = plano(secao(self.texto, "3. Comando que o titular precisa rodar"))
        for trecho in ("**Comando de desfazer**", "nunca vai na mesma mensagem dos comandos a rodar",
                       "nem num bloco com botão de rodar", '"só se quiser desfazer"'):
            self.assertIn(trecho, s3)

    def test_comando_do_ubuntu_por_caminho_fixo(self):
        """Lote s-fecho (sugestão do dono do texto, t-leigo-agentes; CANARIO-2 e HOST-4): o comando que o titular cola
        no terminal do Ubuntu começa por caminho fixo."""
        s3 = plano(secao(self.texto, "3. Comando que o titular precisa rodar"))
        self.assertIn("**Comando para o terminal do Ubuntu** começa por caminho fixo: `/usr/bin/python3 -I -B`", s3)

    def test_o_exemplo_da_queda_de_disco_diz_nunca_no_mesmo_hub(self):
        """Lote s-fecho (sugestão do dono do texto, t-leigo-agentes, S05-1): a frase vem do kit
        (`core/tentativa_copia.py`), e o exemplo a repete."""
        frase = "nunca no mesmo hub sem fonte própria"
        self.assertIn(frase, plano(secao(self.texto, "5. Exemplos")))
        kit = SKILL / "assets" / "fundacao-kit" / "fundacao" / "core" / "tentativa_copia.py"
        self.assertIn(frase, plano(kit.read_text(encoding="utf-8")))

    def test_as_secoes_antigas_continuam(self):
        for titulo in ("1. Não pare sem motivo", "2. Cartão de parada", "3. Comando que o titular precisa rodar",
                       "4. Linguagem", "5. Exemplos"):
            self.assertTrue(secao(self.texto, titulo), titulo)


class TestFerramentasMcpSemAVariavel(unittest.TestCase):
    def test_a_08_diz_que_sem_a_variavel_nenhuma_mcp_passa(self):
        """Lote s-fecho (sugestão do dono do texto, t-leigo-agentes, S15-2; MS1): a frase da 08 segue o guarda
        (`assets/hooks/guarda_ferramentas.py`: sem `FUNDACAO_MCP_FERRAMENTAS`, nenhuma MCP vale)."""
        oito = SKILL / "references" / "capacidades" / "08-ferramentas-hooks-mcp-skills-plugins.md"
        self.assertIn("Sem a variável no ambiente, nenhuma MCP passa (1.7.12; antes valia o servidor inteiro).",
                      plano(oito.read_text(encoding="utf-8")))
        guarda = (SKILL / "assets" / "hooks" / "guarda_ferramentas.py").read_text(encoding="utf-8")
        self.assertIn("nenhuma MCP vale", guarda)


@unittest.skipUnless(ROTEIRO.parent.is_dir(),
                     "sem entrega/auditoria/ (pacote instalado ou cópia pública): o roteiro não vai nela")
class TestRoteiroDeDivergencia(unittest.TestCase):
    def setUp(self):
        self.assertTrue(ROTEIRO.is_file(), "a árvore de desenvolvimento tem de ter entrega/auditoria/ROTEIRO-DIVERGENCIA.md")
        self.bruto = ROTEIRO.read_bytes().decode("utf-8")
        self.texto = plano(self.bruto)

    def test_pedido_ao_revisor_cego_so_le_e_lista_divergencia(self):
        for trecho in ("revisor cego", "Você é um revisor sem a conversa", "Só leia. Não corrija, não rode teste nem "
                       "programa da árvore", "Liste só divergência", "Sem divergência: \"sem divergência\"",
                       "código não localizado", "Sem linha conferida, não é achado", "Não ponha gravidade"):
            self.assertIn(trecho, self.texto)

    def test_os_seis_tipos_e_o_formato_da_saida(self):
        for tipo in ("T1 Recurso descrito e ausente", "T2 Modelo sem o campo descrito", "T3 Valor fixo onde se prometeu",
                     "T4 Arquitetura diferente da descrita", "T5 Promete medida ou prova que nenhuma sonda ou teste faz",
                     "T6 Estado declarado acima do medido"):
            self.assertIn(tipo, self.texto)
        self.assertIn("- D<n> [T1..T6] texto <arquivo:linha>", self.bruto)
        self.assertIn("efeito:", self.bruto)

    def test_criterio_e_limites_da_medida(self):
        for trecho in ("achou a divergência que já se conhecia", "os falsos positivos ficaram abaixo dos verdadeiros",
                       "[Medido em 10/11/2026, leitura sem executar nada", "achou o F13", "7 achados, 6 verdadeiros",
                       "O gabarito tinha um item só", "não mede a taxa de acerto", "não houve juiz independente",
                       "Tokens e tempo do revisor: não medidos"):
            self.assertIn(trecho, self.texto)

    def test_arquivos_que_o_roteiro_cita_existem(self):
        self.assertTrue((SCRIPTS / "verificar_referencias.py").is_file())
        self.assertTrue((SKILL / "assets" / "templates" / "REVISAO-LOTE.md").is_file())
        self.assertIn("`scripts/verificar_referencias.py`", self.texto)
        self.assertIn("`assets/templates/REVISAO-LOTE.md`", self.texto)

    def test_sem_cr_e_sem_caractere_de_controle(self):
        self.assertNotIn("\r", self.bruto)
        self.assertEqual([c for c in self.bruto if ord(c) < 32 and c != "\n"], [])


if __name__ == "__main__":
    unittest.main()
