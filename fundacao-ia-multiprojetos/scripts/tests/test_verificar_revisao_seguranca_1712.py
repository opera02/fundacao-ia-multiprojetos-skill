"""E1 da 1.7.12: pré-filtro do que não é achado e portão de aceite no conferidor da revisão de segurança.

As regras novas só valem quando o relatório traz a seção "## Pré-filtro e portão de aceite": relatório sem a seção
dá o mesmo resultado de antes (inclusive os relatórios reais da 1.7.10 e da 1.7.11, quando a árvore os traz). Com a
seção: cada achado traz o "Portão de aceite" (P1 a P5, sim ou não) e a Situação (confirmada ou a validar); o campo
"Fora do modelo (pré-filtro)" das pendências é isento de "só/somente/apenas/único", mas cada item cita NA1 a NA9 e o
motivo. Relatórios fictícios; o conferidor não lê caminhos."""
import importlib.util
import json
import re
import time
import unittest

from test_verificar_revisao_seguranca import CAMPOS_OK, SCRIPT, TEMPLATE, relatorio

PRE_FILTRO = ('## Pré-filtro e portão de aceite\n\n- Lista usada: NA1 a NA9\n- Candidatos considerados: 4\n'
              '- Reprovados no portão: nenhum\n\n')
PORTAO = ('- Portão de aceite: P1 sim (core/exemplo.py:10) · P2 sim (commit revisado, preexistente) · '
          'P3 sim (teste que falha) · P4 sim (F1, condicional) · P5 sim (não cai em NA1 a NA9)\n')
PORTAO_SEM_P3 = PORTAO.replace('P3 sim', 'P3 não')


def carregar():
    spec = importlib.util.spec_from_file_location('verificar_revisao_1712', SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def com_secao(situacao='confirmada', portao=PORTAO, pendencias='Não houve exploração.\n', secao=PRE_FILTRO):
    """Relatório fictício completo, com a seção do pré-filtro, um achado e as pendências dadas."""
    linha_situacao = f'- Situação da observação: {situacao}\n' if situacao else ''
    return (secao + '## Achados\n\n### F1 — observação estática\n' + linha_situacao + portao + CAMPOS_OK
            + '- Confiança: alta\n\n## Pendências\n' + pendencias)


def e_nova(erro):
    """Mensagem das regras da 1.7.12 (a que um relatório sem a seção nunca pode receber)."""
    return 'Portão de aceite' in erro[:70] or erro.startswith(('item fora do modelo', 'campo "Fora do modelo'))


class Base(unittest.TestCase):
    def setUp(self):
        self.m = carregar()

    def erros(self, texto):
        return self.m.validar({'relatorio': texto})['erros']

    def assertSemErros(self, texto):
        self.assertEqual(self.erros(texto), [])

    def assertUmErro(self, texto, trecho):
        erros = self.erros(texto)
        self.assertEqual(len(erros), 1, erros)
        self.assertIn(trecho, erros[0])


class TestSemASecaoNadaMuda(Base):
    def test_relatorio_antigo_continua_passando(self):
        self.assertSemErros(relatorio())

    def test_sem_a_secao_o_portao_nao_e_exigido_nem_conferido(self):
        base = ('## Achados\n\n### F1 — x\n' + CAMPOS_OK + '- Confiança: alta\n- Situação da observação: confirmada\n'
                + PORTAO_SEM_P3 + '\n## Pendências\nNão houve exploração.\n')
        self.assertSemErros(base)  # P3 não com "confirmada" só é erro com a seção
        self.assertSemErros(relatorio().replace('- Confiança', '- Situação da observação: ?\n- Confiança'))

    def test_sem_a_secao_fora_do_modelo_nao_tem_isencao_nem_regra_de_codigo(self):
        antigo = relatorio().replace('Não houve exploração.', '- Fora do modelo (pré-filtro): só texto sem código')
        erros = self.erros(antigo)
        self.assertEqual(len(erros), 1, erros)
        self.assertIn('pendência descreve o que foi feito ("só")', erros[0])  # a regra de antes, como antes
        self.assertFalse(any(e_nova(e) for e in erros))

    def test_secao_so_em_codigo_ou_comentario_nao_liga_as_regras(self):
        for bloco in ('```\n' + PRE_FILTRO + '```\n\n', '<!--\n' + PRE_FILTRO + '-->\n\n'):
            with self.subTest(bloco=bloco[:6]):
                self.assertSemErros(bloco + relatorio())

    def test_relatorios_reais_da_arvore_nao_ganham_erro_novo(self):
        pasta = SCRIPT.parents[2] / 'entrega' / 'auditoria'
        reais = sorted(pasta.glob('REVISAO-SEGURANCA-1.7.1*.md')) if pasta.is_dir() else []
        if not reais:
            self.skipTest('relatórios reais fora desta cópia da árvore')
        for caminho in reais:
            with self.subTest(relatorio=caminho.name):
                texto = caminho.read_text(encoding='utf-8')
                if '## Pré-filtro e portão de aceite' in texto:
                    # Da 1.7.12 em diante o relatório real traz a seção (a ferramenta de liberação a exige):
                    # com ela, as regras novas valem, e o relatório tem de passar inteiro.
                    self.assertSemErros(texto)
                    continue
                erros = self.erros(texto)
                self.assertFalse(any(e_nova(e) for e in erros), erros)
                if caminho.name in ('REVISAO-SEGURANCA-1.7.10.md', 'REVISAO-SEGURANCA-1.7.10.1.md',
                                    'REVISAO-SEGURANCA-1.7.10.2.md', 'REVISAO-SEGURANCA-1.7.11.md'):
                    self.assertEqual(erros, [])  # os quatro que passavam continuam passando


class TestPortaoDeAceite(Base):
    def test_relatorio_completo_com_a_secao_passa(self):
        self.assertSemErros(com_secao())
        for estilo in (PORTAO.replace(' sim', ': sim'), PORTAO.replace(' sim', ' = sim'),
                       PORTAO.replace('sim', 'SIM')):
            with self.subTest(estilo=estilo[:30]):
                self.assertSemErros(com_secao(portao=estilo))

    def test_achado_sem_portao_e_erro(self):  # falha antes da 1.7.12
        self.assertUmErro(com_secao(portao=''), 'declare exatamente um "Portão de aceite"')

    def test_portao_sem_p4_e_erro(self):  # falha antes da 1.7.12
        sem_p4 = re.sub(r' · P4 sim \([^)]*\)', '', PORTAO)
        self.assertNotIn('P4', sem_p4)
        self.assertUmErro(com_secao(portao=sem_p4), 'sem um único sim ou não em P4')

    def test_portao_sem_sim_ou_nao_nomeia_os_itens(self):
        erros = self.erros(com_secao(portao=PORTAO.replace('P2 sim', 'P2 talvez').replace('P5 sim', 'P5 <sim/não>')))
        self.assertEqual(len(erros), 1, erros)
        self.assertIn('P2, P5', erros[0])

    def test_p_repetido_com_valores_diferentes_e_erro(self):
        self.assertUmErro(com_secao(portao=PORTAO.rstrip('\n') + ' · P1 não (de novo)\n'), 'P1')

    def test_dois_portoes_no_mesmo_achado_e_erro(self):
        self.assertUmErro(com_secao(portao=PORTAO + PORTAO), 'declare exatamente um "Portão de aceite"')

    def test_confirmada_com_p3_nao_e_erro(self):  # falha antes da 1.7.12
        self.assertUmErro(com_secao('confirmada', PORTAO_SEM_P3), 'Situação "confirmada" com P3 não')

    def test_confirmada_com_qualquer_p_nao_e_erro(self):
        for p in ('P1', 'P2', 'P4', 'P5'):
            with self.subTest(p=p):
                self.assertUmErro(com_secao('confirmada', PORTAO.replace(p + ' sim', p + ' não')),
                                  f'Situação "confirmada" com {p} não')

    def test_a_validar_admite_p3_nao(self):  # passa antes e depois: a regra nova não pode barrá-lo
        self.assertSemErros(com_secao('a validar', PORTAO_SEM_P3))
        self.assertSemErros(com_secao('a validar', PORTAO))

    def test_a_validar_exige_os_outros_sim(self):
        for p in ('P1', 'P2', 'P4', 'P5'):
            with self.subTest(p=p):
                self.assertUmErro(com_secao('a validar', PORTAO_SEM_P3.replace(p + ' sim', p + ' não')),
                                  f'Situação "a validar" com {p} não')

    def test_situacao_ausente_ou_ambigua_e_erro(self):
        for situacao in ('', 'confirmada | a validar', 'em análise'):
            with self.subTest(situacao=situacao):
                self.assertUmErro(com_secao(situacao), 'declare a Situação da observação')

    def test_sem_achados_a_secao_basta(self):
        self.assertSemErros(PRE_FILTRO + '## Achados\nNenhum achado comprovado no escopo.\n\n## Pendências\n'
                            '- Fora do modelo (pré-filtro):\n  - NA4: o hook só nega a mais; falha fechada\n')

    def test_cada_achado_e_conferido(self):
        dois = com_secao().replace('## Pendências', '### F2 — outro\n- Situação da observação: confirmada\n'
                                   + PORTAO_SEM_P3 + CAMPOS_OK + '- Confiança: média\n\n## Pendências')
        self.assertUmErro(dois, 'achado 2: Situação "confirmada" com P3 não')

    def test_erros_do_portao_respeitam_o_teto_de_50(self):
        muitos = com_secao(portao='').replace('## Pendências', ''.join(
            f'### F{i} — x\n- Situação da observação: confirmada\n' + CAMPOS_OK + '- Confiança: alta\n\n'
            for i in range(2, 301)) + '## Pendências')
        erros = self.erros(muitos)
        self.assertEqual(len(erros), self.m.MAX_ERROS + 1)
        self.assertEqual(erros[-1], 'mais 250 erros: corrija estes e confira de novo')


class TestForaDoModelo(Base):
    def pend(self, corpo):
        return com_secao(pendencias=corpo)

    def test_item_com_codigo_e_motivo_passa_mesmo_com_so(self):  # a isenção de "só" falha antes da 1.7.12
        self.assertSemErros(self.pend('- Fora do modelo (pré-filtro):\n  - NA4: o hook só nega a mais; falha fechada\n'))
        self.assertSemErros(self.pend('- Fora do modelo (pré-filtro): NA4: só atrasa o hook; falha fechada\n'))

    def test_varios_itens_continuacao_e_outros_campos(self):
        corpo = ('- Hipóteses não comprovadas e a evidência que falta: nenhuma\n'
                 '- Fora do modelo (pré-filtro):\n'
                 '  - NA1: texto em data/ pede a ação; nenhum controle deixou de barrar\n'
                 '  - NA9: mensagem errada, sem fronteira;\n    continua só na linha de baixo\n'
                 '- Endurecimento sugerido (separado dos achados): só isto\n')
        self.assertSemErros(self.pend(corpo))

    def test_item_sem_codigo_e_erro(self):  # falha antes da 1.7.12
        self.assertUmErro(self.pend('- Fora do modelo (pré-filtro):\n  - o hook nega por prazo\n'),
                          'item fora do modelo sem código NA em "o hook nega por prazo"')
        self.assertUmErro(self.pend('- Fora do modelo (pré-filtro): sem código nenhum\n'), 'sem código NA')

    def test_so_o_item_ruim_e_apontado(self):
        erros = self.erros(self.pend('- Fora do modelo (pré-filtro):\n  - NA4: motivo\n  - NA2 sem dois-pontos\n'
                                     '  - NA7: outro motivo\n'))
        self.assertEqual(len(erros), 1, erros)
        self.assertIn('na2 sem dois-pontos', erros[0])

    def test_codigo_fora_da_faixa_ou_sem_motivo_e_erro(self):
        for item in ('NA0: motivo', 'NA10: motivo', 'NA4:', 'NA4:   ', 'na: motivo', 'F1: motivo'):
            with self.subTest(item=item):
                self.assertUmErro(self.pend('- Fora do modelo (pré-filtro):\n  - ' + item + '\n'), 'sem código NA')

    def test_nenhum_declara_que_nada_foi_separado(self):
        for valor in ('nenhum', 'Nenhum.', 'nenhum candidato separado', 'Nenhuma'):
            with self.subTest(valor=valor):
                self.assertSemErros(self.pend('- Fora do modelo (pré-filtro): ' + valor + '\n'))
        self.assertUmErro(self.pend('- Fora do modelo (pré-filtro): nenhum, mas o hook nega por prazo\n'),
                          'sem código NA')

    def test_campo_sem_item_e_erro_e_subitem_na_margem_nao_e_do_campo(self):
        self.assertUmErro(self.pend('- Fora do modelo (pré-filtro):\n'), 'sem item')
        self.assertUmErro(self.pend('- Fora do modelo (pré-filtro):\n- NA4: motivo\n'), 'sem item')

    def test_a_isencao_vale_so_para_o_proprio_campo(self):
        corpo = ('- Fora do modelo (pré-filtro):\n  - NA4: só nega a mais\n'
                 '- Lacunas de cobertura e próxima validação útil: só o código foi lido\n')
        erros = self.erros(self.pend(corpo))
        self.assertEqual(len(erros), 1, erros)
        self.assertIn('pendência descreve o que foi feito ("só")', erros[0])
        self.assertIn('lacunas de cobertura', erros[0])

    def test_dois_campos_fora_do_modelo_sao_conferidos_cada_um(self):
        corpo = '- Fora do modelo (pré-filtro):\n  - NA4: ok\n- Fora do modelo (pré-filtro): sem código\n'
        self.assertUmErro(self.pend(corpo), 'sem código NA em "sem codigo"')


class TestSecaoDoPreFiltro(Base):
    def test_a_secao_descreve_metodo_e_nao_passa_pela_regra_de_alcance(self):  # falha antes da 1.7.12
        self.assertIn(('pre-filtro', None), self.m.SECOES)
        secao = ('## Pré-filtro e portão de aceite\n\nNenhum candidato foi separado; todos os achados entraram; '
                 'qualquer caminho de F1 passou; só números aqui.\n\n')
        self.assertSemErros(com_secao(secao=secao))

    def test_modelo_traz_a_secao_o_portao_e_o_campo_e_nao_passa_sem_preencher(self):  # falha antes da 1.7.12
        modelo = TEMPLATE.read_text(encoding='utf-8')
        self.assertEqual(modelo.count('## Pré-filtro e portão de aceite\n'), 1)
        self.assertEqual(modelo.count('\n- Portão de aceite: P1 <sim/não>'), 1)
        self.assertEqual(modelo.count('\n- Fora do modelo (pré-filtro): <'), 1)
        self.assertLess(modelo.index('## Pré-filtro e portão de aceite'), modelo.index('## Quadro de afirmações'))
        self.assertLess(modelo.index('## Cobertura e evidência'), modelo.index('## Pré-filtro e portão de aceite'))
        self.assertIn('references/seguranca-isolamento.md` §4.1', modelo)
        erros = self.erros(modelo)
        self.assertTrue(any('Portão de aceite sem um único sim ou não' in e for e in erros), erros)
        self.assertTrue(any(e.startswith('item fora do modelo sem código NA') for e in erros), erros)

    def test_modelo_descreve_as_tres_regras_novas(self):
        modelo = ' '.join(TEMPLATE.read_text(encoding='utf-8').split())
        for trecho in ('Desde a 1.7.12, só quando o relatório traz a seção "Pré-filtro e portão de aceite"',
                       'confirmada exige os cinco sim; a validar admite P3 não e exige os outros sim',
                       'cada item dele (a linha do campo e os subitens recuados) começa por NA1 a NA9, dois-pontos e o '
                       'motivo, ou o campo diz nenhum'):
            self.assertIn(trecho, modelo)

    def test_docstring_do_conferidor_descreve_as_tres_regras(self):
        doc = ' '.join(self.m.__doc__.split())
        for trecho in ('Desde a 1.7.12', 'só quando o relatório traz a seção "## Pré-filtro e portão de aceite"',
                       'Fora do modelo (pré-filtro)', 'confirmada exige os cinco sim'):
            self.assertIn(trecho, doc)


class TestRodada2(Base):
    """Correções da revisão independente do e1 (rodada 1, 10/11/2026)."""

    def test_situacao_repetida_nao_vale_a_primeira(self):  # falha antes da rodada 2
        # a primeira diz "a validar" (P3 não passa); a segunda, mais abaixo, diz "confirmada": o achado se apresenta
        # como confirmado sem P3
        texto = com_secao('a validar', PORTAO_SEM_P3).replace(
            '- Confiança: alta', '- Situação da observação: confirmada\n- Confiança: alta')
        self.assertUmErro(texto, 'declare a Situação da observação uma só vez (há 2 linhas)')
        self.assertSemErros(com_secao('a validar', PORTAO_SEM_P3))  # com uma só, continua passando

    def test_rotulo_do_campo_e_o_inteiro_nao_o_prefixo(self):  # falha antes da rodada 2
        for rotulo in ('Fora do modelo, só li o kit e o hook', 'Fora do modelo', 'Fora do modelo (pré-filtro) e mais',
                       'Fora do modelo (pré-filtros)'):
            with self.subTest(rotulo=rotulo):
                erros = self.erros(com_secao(pendencias=f'- {rotulo}: nenhum, só isto\n'))
                self.assertEqual(len(erros), 1, erros)
                self.assertIn('pendência descreve o que foi feito ("só")', erros[0])

    def test_rotulo_inteiro_aceita_caixa_acento_e_espacos(self):
        for rotulo in ('FORA DO MODELO (PRÉ-FILTRO)', 'Fora do modelo (pre-filtro)', 'Fora  do  modelo (pré-filtro) '):
            with self.subTest(rotulo=rotulo):
                self.assertSemErros(com_secao(pendencias=f'- {rotulo}:\n  - NA4: só nega a mais\n'))
        # e a forma dos itens é conferida no mesmo campo (a mesma leitura nas duas funções)
        self.assertUmErro(com_secao(pendencias='- FORA DO MODELO (PRÉ-FILTRO):\n  - sem código\n'), 'sem código NA')

    def test_resultado_diz_se_o_portao_foi_conferido(self):  # falha antes da rodada 2
        for texto, esperado in ((com_secao(), True), (relatorio(), False),
                                ('```\n' + PRE_FILTRO + '```\n\n' + relatorio(), False),
                                ('<!--\n' + PRE_FILTRO + '-->\n\n' + relatorio(), False),
                                (com_secao(portao=''), True)):  # a chave não depende de o relatório estar certo
            with self.subTest(texto=texto[:25]):
                res = self.m.validar({'relatorio': texto})
                self.assertIs(res['portao_conferido'], esperado)
        for entrada in ({'relatorio': ''}, {'x': 1}, 'texto'):
            with self.subTest(entrada=entrada):
                self.assertIs(self.m.validar(entrada)['portao_conferido'], False)
        self.assertIs(self.m.processar(b'{ nao e json')['portao_conferido'], False)
        self.assertIs(self.m.processar(('{"relatorio": ' + json.dumps(com_secao()) + '}').encode('utf-8'))
                      ['portao_conferido'], True)

    def test_chave_nova_nao_muda_o_resto_do_resultado_antigo(self):
        res = self.m.validar({'relatorio': relatorio()})
        self.assertEqual(set(res), {'preenchimento_ok', 'merito_verificado', 'achados_conferidos', 'recibo_observado',
                                    'portao_conferido', 'erros', 'alcance'})
        self.assertEqual((res['preenchimento_ok'], res['erros'], res['achados_conferidos']), (True, [], 1))


class TestTempoLinear(Base):
    """Tempo linear das regras novas (a promessa do módulo; F4 da 1.7.10). Sem prazo em segundos: mede só o trecho
    novo (_fora_do_modelo e a regex de P1 a P5) em dois tamanhos, n e 4n, na mesma execução, e compara. Linear dá
    perto de 4 vezes; quadrático, perto de 16; o limite é 8. Vale a melhor de 3 medidas de cada tamanho, e o piso
    evita dividir por um tempo menor que o ruído do relógio. Não depende da carga da máquina."""
    LIMITE, PISO, N = 8, 0.005, 5_000

    def razao(self, trecho):
        """Razão entre o tempo de trecho(4n) e o de trecho(n): melhor de 3 de cada, medidas intercaladas."""
        melhor = {1: float('inf'), 4: float('inf')}
        for _ in range(3):
            for fator in (1, 4):
                inicio = time.perf_counter()
                trecho(self.N * fator)
                melhor[fator] = min(melhor[fator], time.perf_counter() - inicio)
        return melhor[4] / max(melhor[1], self.PISO), melhor

    def assertLinear(self, trecho):
        razao, melhor = self.razao(trecho)
        self.assertLess(razao, self.LIMITE, f'tempo de n e de 4n (s): {melhor}')

    def portao(self, n, antes_do_valor=True):
        espacos = ' ' * n
        corpo = ('- portao de aceite: p1' + espacos + 'x · p2 sim · p3 sim · p4 sim · p5 sim\n' if antes_do_valor else
                 '- portao de aceite: p1 sim · p2 sim · p3 sim · p4 sim · p5' + espacos + 'x\n')
        return self.m._portao_de_aceite(corpo + '- situacao da observacao: confirmada\n', 1)

    def test_portao_com_muitos_espacos_entre_o_p_e_o_valor(self):  # falha com a regex da rodada 1
        for antes in (True, False):
            with self.subTest(antes=antes):
                self.assertLinear(lambda n: self.portao(n, antes))
        erros = self.portao(10, True)
        self.assertTrue(any('sem um único sim ou não' in e for e in erros), erros)

    def test_item_nenhum_com_muitos_espacos(self):  # falha com a regex da rodada 1
        for valor in ('nenhum{}x', 'nenhum.{}x', 'nenhum candidato separado{}x'):
            with self.subTest(valor=valor):
                def trecho(n):
                    erros = self.m._Erros()
                    self.m._fora_do_modelo(com_secao(pendencias='- Fora do modelo (pré-filtro): '
                                                     + valor.format(' ' * n) + '\n'), erros)
                    return erros
                self.assertLinear(trecho)
                self.assertTrue(any(e.startswith('item fora do modelo sem código NA') for e in trecho(10)))

    def test_item_com_muitas_linhas_de_continuacao(self):  # falha com a concatenação da rodada 1
        def trecho(n):
            erros = self.m._Erros()
            self.m._fora_do_modelo(com_secao(pendencias='- Fora do modelo (pré-filtro):\n  - NA4: motivo\n'
                                             + '    a\n' * n), erros)
            return erros
        self.assertLinear(trecho)
        self.assertEqual(trecho(10), [])  # o item continua começando por NA4

    def test_campo_de_achado_sem_dois_pontos_e_com_muitos_espacos(self):  # falha com a regex da rodada 1 da leva C
        for linha in ('- severidade{}x', '- situacao da observacao{}x', '1. severidade{}', '> | confianca (a{}',
                      '- confianca{}x', '| severidade{}x |'):
            with self.subTest(linha=linha):
                def trecho(n):
                    texto = '## outra\n' + linha.format(' ' * n) + '\n'
                    return self.m._campos_soltos(texto, texto)
                self.assertLinear(trecho)
                self.assertEqual(trecho(10), [])

    def test_validar_com_uma_linha_de_campo_gigante_sem_dois_pontos(self):  # falha com a regex da rodada 1 da leva C
        achados = '## Achados\n\nNenhum achado comprovado no escopo.\n\n'

        def trecho(n):  # sem prazo em segundos (ajuste 1.7.12): a razão n x 4n não depende da carga da máquina
            texto = PRE_FILTRO + achados + '- severidade' + ' ' * n + 'x\n## Pendências\nx\n'
            return self.m.validar({'relatorio': texto})
        self.assertLinear(trecho)
        self.assertTrue(trecho(self.N)['portao_conferido'])

    def test_item_nenhum_com_ponto_e_espacos_no_fim_continua_valendo(self):
        for valor in ('nenhum.', 'nenhum .', 'nenhum   .  ', 'nenhuma. ', 'nenhum candidato separado .'):
            with self.subTest(valor=valor):
                self.assertSemErros(com_secao(pendencias=f'- Fora do modelo (pré-filtro): {valor}\n'))


class TestAchadoForaDaSecaoAchados(Base):
    """METODO-1 (leva C, 1.7.12): com a seção do pré-filtro, bloco com cara de achado (os campos Severidade, Confiança e
    Situação da observação) fora da seção "## Achados", ou nela mas sem título de três cerquilhas, é recusado com o
    motivo. Antes, ele passava com `portao_conferido` verdadeiro e 0 achado conferido (reprodução do revisor)."""
    # O achado ruim: confirmada, sem P3 e sem local; na seção certa o conferidor o recusa (controle).
    RUIM = ('- Severidade: baixa\n- Confiança: alta\n- Situação da observação: confirmada\n'
            '- Portão de aceite: P1 não · P2 não · P3 não · P4 não · P5 não\n\n')
    NENHUM = '## Achados\n\nNenhum achado comprovado no escopo.\n\n'
    PEND = '## Pendências\nNão houve exploração.\n'

    def recusado(self, texto):
        res = self.m.validar({'relatorio': texto})
        motivos = [e for e in res['erros'] if 'fora da seção "## Achados"' in e]
        self.assertEqual(len(motivos), 1, res['erros'])
        self.assertFalse(res['preenchimento_ok'])
        self.assertTrue(res['portao_conferido'])
        return motivos[0]

    def test_controle_o_achado_ruim_na_secao_certa_e_recusado(self):
        erros = self.erros(PRE_FILTRO + '## Achados\n\n### X1 — ruim\n' + self.RUIM + self.PEND)
        self.assertTrue(any('confirmada exige P1 a P5 sim' in e for e in erros), erros)
        self.assertFalse(any('fora da seção' in e for e in erros), erros)

    def test_segunda_secao_que_comeca_por_achados_e_recusada(self):  # falha antes da leva C
        texto = (PRE_FILTRO + self.NENHUM + '## Achados confirmados\n\n### X1 — ruim\n' + self.RUIM + self.PEND)
        self.assertIn('Confiança', self.recusado(texto))

    def test_titulo_de_achado_com_quatro_cerquilhas_e_recusado(self):  # falha antes da leva C
        for marca in ('####', '#####', '######'):
            with self.subTest(marca=marca):
                self.recusado(PRE_FILTRO + self.NENHUM + marca + ' X1 — ruim\n' + self.RUIM + self.PEND)

    def test_campo_de_achado_em_qualquer_outra_secao_e_recusado(self):  # falha antes da leva C
        for secao in ('## Escopo', '## Cobertura', '## Quadro de afirmações', '## Pendências e limites',
                      '## Outra coisa'):
            with self.subTest(secao=secao):
                texto = (PRE_FILTRO + self.NENHUM + secao + '\n\n### X1 — ruim\n' + self.RUIM)
                self.recusado(texto)

    def test_cada_um_dos_tres_campos_basta_para_a_recusa(self):  # falha antes da leva C
        for campo in ('- Severidade: baixa', '- Confiança: alta', '- Situação da observação: confirmada',
                      '* Confiança: alta', '- **Confiança:** alta', '  - Confiança: alta'):
            with self.subTest(campo=campo):
                self.recusado(PRE_FILTRO + self.NENHUM + '## Achados a validar\n\n' + campo + '\n\n' + self.PEND)

    def test_subitem_recuado_com_campo_de_achado_fora_da_secao_e_recusado(self):  # falha antes da leva C
        texto = PRE_FILTRO + self.NENHUM + '## Escopo\n\n- Achado X1:\n    - Confiança: alta\n\n' + self.PEND
        self.recusado(texto)

    def test_o_erro_conta_as_linhas_e_cita_a_primeira(self):
        motivo = self.recusado(PRE_FILTRO + self.NENHUM + '## Achados confirmados\n\n### X1\n' + self.RUIM + self.PEND)
        self.assertIn('3 linhas', motivo)
        self.assertIn('- severidade: baixa', motivo)  # o texto vem normalizado, como o resto do conferidor

    def test_sem_a_secao_do_pre_filtro_nada_muda(self):
        texto = ('## Achados\n\nNenhum achado comprovado no escopo.\n\n## Achados confirmados\n\n### X1\n' + self.RUIM
                 + self.PEND)
        self.assertFalse(any('fora da seção' in e for e in self.erros(texto)))
        self.assertTrue(self.m.validar({'relatorio': texto})['preenchimento_ok'])

    def test_achado_certo_continua_passando_com_subtitulo_e_subitens(self):
        com_subtitulo = com_secao().replace('- Local:', '#### Detalhe\n- Local:', 1)
        self.assertSemErros(com_subtitulo)
        self.assertSemErros(com_secao().replace('- Impacto:', '    - Confiança: nota recuada\n- Impacto:', 1))
        dois = com_secao().replace('\n## Pendências', '\n### F2 — outro\n' + PORTAO + CAMPOS_OK
                                   + '- Situação da observação: confirmada\n- Confiança: média\n\n## Pendências')
        self.assertSemErros(dois)

    def test_confianca_geral_e_texto_corrido_nao_sao_campo_de_achado(self):
        pendencias = ('- Confiança geral no método: média\nA severidade e a confiança de cada achado estão em Achados.\n'
                      '- Situação da árvore: limpa\n')
        self.assertSemErros(com_secao(pendencias=pendencias))

    def test_campo_em_bloco_de_codigo_ou_comentario_nao_conta(self):
        for bloco in ('```\n' + self.RUIM + '```\n', '<!--\n' + self.RUIM + '-->\n'):
            with self.subTest(bloco=bloco[:6]):
                self.assertSemErros(com_secao(pendencias='Não houve exploração.\n\n' + bloco))

    def test_subitem_recuado_dentro_de_achados_antes_do_primeiro_titulo_e_recusado(self):  # falha antes da rodada 2
        bloco = ('- Achado X1:\n    - Severidade: alta\n    - Confiança: alta\n'
                 '    - Situação da observação: confirmada\n\n')
        for depois in ('Nenhum achado comprovado no escopo.\n\n', ''):
            with self.subTest(depois=depois[:6]):
                texto = PRE_FILTRO + '## Achados\n\n' + depois + bloco + self.PEND
                self.assertIn('3 linhas', self.recusado(texto))

    def test_subitem_recuado_dentro_de_um_grupo_continua_isento(self):  # controle
        self.assertSemErros(com_secao().replace('- Impacto:', '    - Severidade: nota recuada\n- Impacto:', 1))
        depois = com_secao().replace('\n## Pendências', '\n#### Detalhe\n    - Confiança: nota\n\n## Pendências')
        self.assertSemErros(depois)

    def test_outras_formas_de_escrever_o_campo_fora_da_secao_sao_recusadas(self):  # falha antes da rodada 2
        formas = ('1. Severidade: baixa', '2) Confiança: alta', '> - Severidade: baixa', '> Situação da observação: x',
                  '| Severidade: baixa |', '| - Confiança: alta |', '- Confiança (geral): alta',
                  '- Confiança (revisor): alta', '| Severidade | Confiança | Situação da observação |',
                  '|Confiança|', '-Severidade: baixa')
        for campo in formas:
            with self.subTest(campo=campo):
                self.recusado(PRE_FILTRO + self.NENHUM + '## Achados a validar\n\n' + campo + '\n\n' + self.PEND)

    def test_confianca_em_italico_de_um_asterisco_e_lida_como_campo(self):  # falha antes do ajuste da 1.7.12
        for campo in ('- *Confiança*: alta', '* *Confiança*: alta', '- *Confiança (revisor)*: alta',
                      '> - *Confiança*: alta', '- *Confiança* : alta', '- *Severidade*: baixa'):
            with self.subTest(campo=campo):
                self.recusado(PRE_FILTRO + self.NENHUM + '## Achados a validar\n\n' + campo + '\n\n' + self.PEND)

    def test_italico_nao_faz_texto_corrido_virar_campo(self):  # controle
        pendencias = ('- *Confiança geral no método*: média\n- *Confiança* no método: média\n'
                      'A *confiança* de cada achado está em Achados.\n')
        self.assertSemErros(com_secao(pendencias=pendencias))
        texto = com_secao().replace('- Impacto:', '- *Confiança*: nota\n- Impacto:', 1)
        self.assertFalse(any('fora da seção' in e for e in self.erros(texto)))  # dentro de um grupo não é recusado

    def test_formas_novas_dentro_de_um_grupo_nao_sao_recusadas(self):  # controle: o grupo continua conferido, não recusado
        for campo in ('1. Severidade: baixa', '> - Confiança (revisor): alta', '| Severidade | Confiança |'):
            with self.subTest(campo=campo):
                texto = com_secao().replace('- Impacto:', campo + '\n- Impacto:', 1)
                self.assertFalse(any('fora da seção' in e for e in self.erros(texto)), campo)

    def test_texto_com_cara_de_campo_mas_sem_ser_continua_passando(self):  # controle
        pendencias = ('1. Confiança geral no método: média\n- Confiança (geral) no método\n> Severidade e confiança ficam '
                      'em Achados.\n| Achado | Local |\n| X1 | a.py:1 |\n10) Situação da árvore: limpa\n')
        self.assertSemErros(com_secao(pendencias=pendencias))

    def test_modelo_e_a_docstring_do_conferidor_nao_ganham_erro_novo(self):
        erros = self.erros(TEMPLATE.read_text(encoding='utf-8'))
        self.assertFalse(any('fora da seção' in e for e in erros), erros)
        doc = ' '.join(self.m.__doc__.split())
        for trecho in ('METODO-1', 'fora da seção "## Achados"', 'Severidade, Confiança e Situação da observação'):
            self.assertIn(trecho, doc)


if __name__ == '__main__':
    unittest.main()
