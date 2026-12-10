"""1.7.13, revisão de segurança (B2): o registro de negações não é gravado acima do tamanho que o leitor aceita.

O registro (`registry/projetos-host.json`) é um só para todos os projetos e só cresce. Desde a 1.7.13 o inventário
confere por dentro `node_modules`, `.venv`, `venv` e `.git`, e o `--registrar-aninhadas` soma os nomes achados ali. Um
pacote com centenas de arquivos em `.claude/agents` levava o registro acima do teto de leitura (256 KiB), e daí em
diante nenhum projeto abria, era preparado ou registrado, sem comando de saída: os arquivos de um projeto paravam os
outros. Aqui:
- a gravação recusa o que passaria do teto, sem gravar, e o registro segue legível (no teto exato grava e lê);
- a simulação faz a mesma conta e recusa como a execução real;
- o projeto que tem os arquivos fica sem abrir por eles, e os outros seguem abrindo;
- a mensagem da recusa diz o tamanho de hoje, o que sobra, quanto o comando somaria e quais itens ocupam o registro: o
  projeto que não soma nome nenhum não tem o que diminuir, e a saída dele é do titular, no arquivo (revisão de
  segurança, C1). Diz ainda o que o cético do C1 mediu: tirar os arquivos não tira os nomes já gravados, e apagar o
  arquivo não é saída;
- do nome tirado do arquivo à mão que ainda esteja num arquivo de um projeto, a mensagem diz os dois lados (segunda
  releitura dos commits): no Ubuntu a abertura desse projeto recusa até o nome ser registrado de novo; no Windows
  nada recusa, a conferência que o preparo roda só avisa, e a negação acumulada, de onde saem os perfis, deixa de
  trazer o nome. E manda manter a forma do arquivo;
- a soma do comando é contada sobre o registro de hoje regravado na forma do preparo (o arquivo acertado à mão pode
  ter outro espaçamento; quando regravado ele já passa do limite, a mensagem diz que o limite conta nessa forma), e
  nada do que só serve à mensagem troca a recusa por outro erro (releitura dos commits);
- o preparar-projeto.ps1 reconhece a recusa e para (no Windows, com o PowerShell de verdade);
- o arquivo posto acima do teto por fora do preparo: a abertura recusa sem mandar repetir o preparo.
Pastas descartáveis e dados fictícios; nada é executado.
"""

from __future__ import annotations

import json
import os
import re
import unittest
from unittest import mock

import test_host_registro_aninhadas_1711 as a3
from apoio import SKILL
from test_host_1713_subagentes import AGENTE_MD, Base, escrever
from test_host_projeto_apoio import carregar_preparo


# O que a mensagem acrescenta quando o registro de hoje cabe no disco e, regravado na forma do preparo, já não cabe.
NA_FORMA = "(o preparo regrava o arquivo inteiro na forma dele, e é nela que o limite conta: tire nomes até caber nela)"


def nome(i: int, tamanho: int = 128) -> str:
    return (f"n{i:06d}-" + "k" * tamanho)[:tamanho]


def numeros(texto: str) -> tuple[int, int]:
    """Da mensagem da recusa: o tamanho com que o registro ficaria e quanto o comando somaria."""
    ficaria = re.search(r"ficaria com (\d+) bytes", texto)
    soma = re.search(r"este comando somaria (\d+) bytes", texto)
    assert ficaria and soma, texto
    return int(ficaria.group(1)), int(soma.group(1))


def tamanho_com(m, raiz, projeto: str, nomes) -> int:
    """O tamanho que o registro teria com estes agentes negados a mais no projeto, pela conta do próprio preparo."""
    dados = m.ler_projetos_host(raiz)
    item = dados["projetos"][projeto]
    item["agentes_negados"] = [*item["agentes_negados"], *nomes]
    return len(m.texto_json(dados).encode("utf-8"))


def encher(m, raiz, projeto: str, origem, folga: int) -> bytes:
    """Soma agentes negados ao projeto (já registrado) até o registro ficar a exatamente `folga` bytes do teto: nomes de
    128 caracteres e dois nomes finais com o tamanho que falta. Devolve os bytes gravados."""
    alvo = m.TETO_REGISTRO - folga
    por_nome = tamanho_com(m, raiz, projeto, [nome(0), nome(1)]) - tamanho_com(m, raiz, projeto, [nome(0)])
    quantos = (alvo - tamanho_com(m, raiz, projeto, ["y", "z"])) // por_nome

    def com(q: int) -> int:
        return tamanho_com(m, raiz, projeto, [*(nome(i) for i in range(q)), "y", "z"])

    while com(quantos) > alvo:
        quantos -= 1
    while com(quantos + 1) <= alvo:
        quantos += 1
    resto = alvo - com(quantos)  # letras a mais nos dois nomes finais (menos que o custo de um nome inteiro)
    a = min(127, resto)
    nomes = [*(nome(i) for i in range(quantos)), "y" * (1 + a), "z" * (1 + resto - a)]
    m.registrar_projeto(raiz, projeto, [str(origem)], negar_agente=nomes)
    gravado = (raiz / "registry" / "projetos-host.json").read_bytes()
    assert len(gravado) == alvo, (len(gravado), alvo)
    return gravado


class OTetoDoRegistro(Base):
    def setUp(self):
        super().setUp()
        self.arquivo = self.raiz / "registry" / "projetos-host.json"
        self.origem2 = self.base / "Outra Origem"
        self.origem2.mkdir()
        self.m.registrar_projeto(self.raiz, "caso-real", [str(self.origem)])
        self.m.registrar_projeto(self.raiz, "lab-a", [str(self.origem2)])
        self.teto = self.m.TETO_REGISTRO

    def test_no_teto_exato_grava_e_le_e_um_nome_a_mais_recusa_sem_gravar(self):
        antes = encher(self.m, self.raiz, "lab-a", self.origem2, folga=0)
        self.assertEqual(len(antes), self.teto)
        self.assertEqual(sorted(self.m.ler_projetos_host(self.raiz)["projetos"]), ["caso-real", "lab-a"])
        with self.assertRaises(self.m.EntradaInvalida) as erro:  # o nome mais curto que há, somado por OUTRO projeto
            self.m.registrar_projeto(self.raiz, "caso-real", [str(self.origem)], negar_agente=["a"])
        for trecho in (self.m.RECUSA_DO_TETO, "Nada foi gravado", str(self.teto), "registry/projetos-host.json"):
            self.assertIn(trecho, str(erro.exception))
        self.assertEqual(self.arquivo.read_bytes(), antes)
        self.assertEqual(sorted(self.m.ler_projetos_host(self.raiz)["projetos"]), ["caso-real", "lab-a"])

    def test_os_nomes_de_um_pacote_nao_levam_o_registro_acima_do_teto(self):
        """O caminho do B2: os agentes de dentro de `node_modules` de um projeto, somados pelo `--registrar-aninhadas`.
        A simulação recusa como a execução real; nada é gravado; o outro projeto segue abrindo, e o que tem os arquivos
        recusa a abertura por eles."""
        antes = encher(self.m, self.raiz, "lab-a", self.origem2, folga=200)
        for i in range(3):
            escrever(self.proj, f"node_modules/pacote/.claude/agents/ag-{i}.md", AGENTE_MD.format(nome(900000 + i)))
        self.assertTrue(self.inventario()["completo"])
        for simular in (True, False):
            with self.subTest(simular=simular):
                with self.assertRaises(self.m.EntradaInvalida) as erro:
                    self.inventario(registrar=True, simular=simular)
                self.assertIn(self.m.RECUSA_DO_TETO, str(erro.exception))
                self.assertEqual(self.arquivo.read_bytes(), antes)
        self.assertEqual(self.m._aninhadas_na_abertura(self.raiz, "lab-a", True), ([], []))
        problemas, _ = self.abertura(True)
        self.assertEqual(len(problemas), 1, problemas)
        self.assertIn("FORA do registro", problemas[0])

    def test_a_recusa_diz_quem_ocupa_o_registro_e_a_saida_de_quem_nao_soma_nome(self):
        """Revisão de segurança (C1): com o registro perto do teto pelos nomes de UM projeto, o projeto novo, que não
        soma nome nenhum, também é recusado, e não tem o que diminuir. A mensagem diz o tamanho de hoje, quanto este
        comando somaria, quais itens ocupam o registro e que a saída é do titular, no arquivo."""
        antes = encher(self.m, self.raiz, "lab-a", self.origem2, folga=10)
        (self.raiz / "projects" / "novo").mkdir()
        origem3 = self.base / "Origem Nova"
        origem3.mkdir()
        with self.assertRaises(self.m.EntradaInvalida) as erro:
            self.m.registrar_projeto(self.raiz, "novo", [str(origem3)])
        texto = str(erro.exception)
        self.assertEqual(self.arquivo.read_bytes(), antes)
        self.assertNotIn("novo", self.m.ler_projetos_host(self.raiz)["projetos"])
        for trecho in (self.m.RECUSA_DO_TETO, "Nada foi gravado",
                       f"Hoje ele tem {len(antes)} bytes, sobram 10 até o limite, e este comando",
                       "não tira do registro os nomes que já foram gravados", "nenhum comando tira nomes do registro",
                       "a saída é do titular", "mantendo a forma do arquivo", "ler-projetos-host --raiz",
                       "registrado depois dela", "Não tire nome que ainda esteja num arquivo de um projeto",
                       "no Ubuntu, a abertura desse projeto recusa até o nome ser registrado de novo",
                       "no Windows nada recusa (só o preparo desse projeto avisa)",
                       "deixa de negá-lo no próximo preparo", "Apagar o arquivo não é saída"):
            self.assertIn(trecho, texto)
        ficaria, soma = numeros(texto)
        self.assertEqual(ficaria, len(antes) + soma)  # a soma é a do comando: o item do projeto novo, sem nome nenhum
        self.assertTrue(10 < soma < 1000, soma)
        maiores = texto[texto.index("Os itens maiores"):]
        self.assertLess(maiores.index("lab-a ("), maiores.index("novo ("), texto)  # o maior vem primeiro
        do_cheio = re.search(r"lab-a \(cerca de (\d+) bytes, [1-9]\d* nome\(s\) negado\(s\)\)", maiores)
        self.assertTrue(do_cheio and int(do_cheio.group(1)) > self.teto * 9 // 10, maiores)
        self.assertRegex(maiores, r"novo \(cerca de \d+ bytes, 0 nome\(s\) negado\(s\)\)")

    def test_a_recusa_da_soma_grande_continua_mandando_diminuir_a_soma(self):
        antes = encher(self.m, self.raiz, "lab-a", self.origem2, folga=200)
        with self.assertRaises(self.m.EntradaInvalida) as erro:
            self.m.registrar_projeto(self.raiz, "caso-real", [str(self.origem)],
                                     negar_agente=[nome(900000 + i) for i in range(3)])
        texto = str(erro.exception)
        for trecho in ("diminua-a", ".claude/agents", "Os itens maiores"):
            self.assertIn(trecho, texto)
        ficaria, soma = numeros(texto)
        self.assertEqual(ficaria, len(antes) + soma)
        self.assertGreater(soma, 3 * 128)  # os três nomes de 128 caracteres

    def test_no_arquivo_acertado_a_mao_a_soma_e_a_do_comando_e_nao_a_do_espacamento(self):
        """O arquivo acertado à mão (a saída que a própria mensagem indica) pode ficar com outro espaçamento. Regravado
        na forma do preparo ele cresce, e essa diferença não é soma do comando: a mensagem diz os dois tamanhos e conta
        a soma sobre o regravado."""
        regravado = encher(self.m, self.raiz, "lab-a", self.origem2, folga=10)
        compacto = json.dumps(json.loads(regravado.decode("utf-8")), ensure_ascii=False,
                              separators=(",", ":")).encode("utf-8")
        self.assertLess(len(compacto), len(regravado) - 1000)
        self.arquivo.write_bytes(compacto)
        self.assertEqual(sorted(self.m.ler_projetos_host(self.raiz)["projetos"]), ["caso-real", "lab-a"])
        (self.raiz / "projects" / "novo").mkdir()
        origem3 = self.base / "Origem Nova"
        origem3.mkdir()
        with self.assertRaises(self.m.EntradaInvalida) as erro:
            self.m.registrar_projeto(self.raiz, "novo", [str(origem3)])
        texto = str(erro.exception)
        self.assertEqual(self.arquivo.read_bytes(), compacto)
        self.assertIn(f"Hoje ele tem {len(compacto)} bytes (regravado como está, na forma do preparo, teria "
                      f"{len(regravado)}), sobram 10 até o limite, e este comando", texto)
        ficaria, soma = numeros(texto)
        self.assertEqual(ficaria, len(regravado) + soma)
        self.assertTrue(10 < soma < 1000, soma)

    def test_sem_arquivo_a_soma_e_o_registro_inteiro(self):
        """Sem o arquivo, o registro vale vazio para todos (é por isso que apagá-lo não é saída: as origens e as
        negações de todos os projetos vão junto), e a soma do comando é o registro inteiro."""
        self.assertEqual(
            len(self.m.vagas_do_registro(self.m.ler_projetos_host(self.raiz), "lab-a")["somente_leitura"]), 1)
        self.arquivo.unlink()
        self.assertEqual(self.m.ler_projetos_host(self.raiz)["projetos"], {})
        self.assertEqual(self.m.vagas_do_registro(self.m.ler_projetos_host(self.raiz), "lab-a")["somente_leitura"], [])
        with self.assertRaises(self.m.EntradaInvalida) as erro:
            self.m.registrar_projeto(self.raiz, "caso-real", [str(self.origem)],
                                     negar_agente=[nome(i) for i in range(2100)])
        texto = str(erro.exception)
        self.assertFalse(self.arquivo.exists())
        self.assertIn(f"Hoje ele tem 0 bytes, sobram {self.teto} até o limite, e este comando", texto)
        ficaria, soma = numeros(texto)
        self.assertEqual(ficaria, soma)
        self.assertGreater(ficaria, self.teto)

    def test_a_mensagem_nao_troca_a_recusa_por_outro_erro(self):
        """O que só serve à mensagem (o tamanho de hoje e o do registro regravado) não troca a recusa por outro erro:
        sem um deles, sem os dois, ou com um número que não fecha a conta, a recusa é a mesma, com o que deu para
        dizer (sem soma negativa e sem sobra negativa)."""
        encher(self.m, self.raiz, "lab-a", self.origem2, folga=10)
        with mock.patch.object(self.m, "ler_projetos_host", side_effect=RuntimeError("leitura")):
            self.assertEqual(self.m._registro_de_hoje(self.raiz), (self.teto - 10, None))
        with mock.patch.object(self.m.os, "lstat", side_effect=PermissionError("medida")):
            self.assertIsNone(self.m._registro_de_hoje(self.raiz)[0])
        dados = self.m.ler_projetos_host(self.raiz)
        dados["projetos"]["lab-a"]["agentes_negados"].append(nome(999999))
        forma = "(regravado como está, na forma do preparo, teria"
        casos = (
            ((None, None), "O tamanho de hoje no disco não foi medido. Os itens maiores", ("somaria", "sobram")),
            ((None, self.teto - 10), f"O tamanho de hoje no disco não foi medido {forma} {self.teto - 10}), sobram 10 "
                                     "até o limite, e este comando somaria", ("Hoje ele",)),
            ((self.teto - 5000, self.teto + 7), f"Hoje ele tem {self.teto - 5000} bytes {forma} {self.teto + 7}), o "
                                                f"que já passa do limite {NA_FORMA}, e este comando somaria",
             ("sobram",)),
            ((self.teto + 5000, None), f"Hoje ele tem {self.teto + 5000} bytes, o que já passa do limite. Os itens "
                                       "maiores", ("somaria", "sobram")),
        )
        for de_hoje, esperado, ausentes in casos:
            with self.subTest(de_hoje=de_hoje), mock.patch.object(self.m, "_registro_de_hoje", return_value=de_hoje):
                with self.assertRaises(self.m.EntradaInvalida) as erro:
                    self.m._gravar_registro(self.raiz, dados)
                for trecho in (self.m.RECUSA_DO_TETO, "Nada foi gravado", esperado):
                    self.assertIn(trecho, str(erro.exception))
                for ausente in ausentes:
                    self.assertNotIn(ausente, str(erro.exception))

    def test_arquivo_que_regravado_ja_passa_do_limite_a_mensagem_diz_onde_o_limite_conta(self):
        """O arquivo acertado à mão com outro espaçamento pode caber no disco e, regravado na forma do preparo, já
        passar do limite. Aí todo `registrar-projeto` é recusado, até o que não soma nada, e não há soma a diminuir:
        a mensagem diz que o limite conta na forma do preparo e manda tirar nomes até caber nela. A abertura segue (o
        arquivo no disco está abaixo do teto de leitura)."""
        encher(self.m, self.raiz, "lab-a", self.origem2, folga=0)
        dados = self.m.ler_projetos_host(self.raiz)
        dados["projetos"]["lab-a"]["agentes_negados"].append(nome(999999))
        regravado = len(self.m.texto_json(dados).encode("utf-8"))
        compacto = json.dumps(dados, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.assertGreater(regravado, self.teto)
        self.assertLess(len(compacto), self.teto)
        self.arquivo.write_bytes(compacto)
        with self.assertRaises(self.m.EntradaInvalida) as erro:  # o mesmo projeto, a mesma origem: não soma nada
            self.m.registrar_projeto(self.raiz, "lab-a", [str(self.origem2)])
        texto = str(erro.exception)
        self.assertEqual(self.arquivo.read_bytes(), compacto)
        self.assertIn(f"Hoje ele tem {len(compacto)} bytes (regravado como está, na forma do preparo, teria "
                      f"{regravado}), o que já passa do limite {NA_FORMA}, e este comando somaria 0 bytes", texto)
        self.assertEqual(numeros(texto), (regravado, 0))
        self.assertEqual(self.m._aninhadas_na_abertura(self.raiz, "lab-a", True), ([], []))

    def negados_no_perfil(self, projeto: str) -> list:
        """Os agentes que o perfil do projeto negaria agora: a negação acumulada do registro, de todos os projetos. É
        a mesma conta do perfil do Ubuntu e do perfil das sessões do Windows (`vagas_do_registro`)."""
        return self.m.vagas_do_registro(self.m.ler_projetos_host(self.raiz), projeto)["negar_agente"]

    def test_tirar_os_arquivos_do_projeto_nao_tira_os_nomes_do_registro(self):
        """O que a mensagem diz de quem já gravou: o registro só cresce. Tirado do projeto o arquivo que trouxe os
        nomes, eles continuam no registro e na negação dos perfis, e a conferência seguinte não os tira."""
        escrever(self.proj, "node_modules/pacote/.claude/agents/ag-0.md", AGENTE_MD.format("ag-zero"))
        somados = {"skills": [], "agentes": ["ag-0", "ag-zero"]}
        self.assertEqual(self.inventario(registrar=True)["registrado"], somados)
        antes = self.arquivo.read_bytes()
        (self.proj / "node_modules" / "pacote" / ".claude" / "agents" / "ag-0.md").unlink()
        depois = self.inventario(registrar=True)
        self.assertEqual((depois["agentes"], depois["registrado"]), ([], None))
        self.assertEqual(self.arquivo.read_bytes(), antes)
        self.assertEqual(self.negados_no_perfil("lab-a"), somados["agentes"])

    def test_nome_tirado_a_mao_a_abertura_do_ubuntu_recusa_e_a_negacao_some_dos_perfis(self):
        """A saída manual que a mensagem indica, e o aviso dela. Tirado do arquivo um nome que ainda está num arquivo
        do projeto: a abertura desse projeto (só o lançador do Ubuntu a roda) recusa até o nome ser registrado de
        novo, e o outro projeto segue abrindo. No Windows nenhuma abertura confere: a conferência que o preparo do
        projeto roda só devolve o aviso, e a negação acumulada, de onde saem os perfis, já não traz o nome."""
        escrever(self.proj, "node_modules/pacote/.claude/agents/ag-0.md", AGENTE_MD.format("ag-zero"))
        somados = {"skills": [], "agentes": ["ag-0", "ag-zero"]}
        self.assertEqual(self.inventario(registrar=True)["registrado"], somados)
        self.assertEqual(self.abertura(True), ([], []))
        self.assertEqual(self.negados_no_perfil("lab-a"), somados["agentes"])
        dados = self.m.ler_projetos_host(self.raiz)
        dados["projetos"]["caso-real"]["agentes_negados"] = []
        self.arquivo.write_bytes(json.dumps(dados, ensure_ascii=False).encode("utf-8"))
        problemas, _ = self.abertura(True)
        self.assertEqual(len(problemas), 1, problemas)
        self.assertIn("FORA do registro", problemas[0])
        self.assertEqual(self.m._aninhadas_na_abertura(self.raiz, "lab-a", True), ([], []))
        so_aviso = self.inventario()  # o que o preparar-projeto.ps1 roda sem -RegistrarAninhadas: avisa e não recusa
        self.assertEqual((so_aviso["agentes"], so_aviso["registrado"]), (somados["agentes"], None))
        self.assertIn("FORA do registro", "\n".join(so_aviso["avisos"]))
        for projeto in ("caso-real", "lab-a"):
            self.assertEqual(self.negados_no_perfil(projeto), [])
        self.assertEqual(self.inventario(registrar=True)["registrado"], somados)
        self.assertEqual(self.abertura(True), ([], []))
        self.assertEqual(self.negados_no_perfil("lab-a"), somados["agentes"])

    def test_a_soma_que_cabe_continua_passando_na_simulacao_e_na_execucao(self):
        encher(self.m, self.raiz, "lab-a", self.origem2, folga=2000)
        escrever(self.proj, "node_modules/pacote/.claude/agents/ag-0.md", AGENTE_MD.format("ag-zero"))
        antes = self.arquivo.read_bytes()
        simulado = self.inventario(registrar=True, simular=True)
        self.assertIsNone(simulado["registrado"])
        self.assertIn("execução real", "\n".join(simulado["avisos"]))
        self.assertEqual(self.arquivo.read_bytes(), antes)  # a simulação não grava
        self.assertEqual(self.inventario(registrar=True)["registrado"], {"skills": [], "agentes": ["ag-0", "ag-zero"]})
        self.assertLessEqual(len(self.arquivo.read_bytes()), self.teto)
        self.assertEqual(self.abertura(True), ([], []))

    def test_arquivo_acima_do_teto_por_fora_a_abertura_recusa_sem_mandar_repetir_o_preparo(self):
        dados = self.m.ler_projetos_host(self.raiz)
        dados["projetos"]["lab-a"]["agentes_negados"] = [nome(i) for i in range(1900)]
        self.arquivo.write_bytes(self.m.texto_json(dados).encode("utf-8"))
        self.assertGreater(len(self.arquivo.read_bytes()), self.teto)
        for projeto in ("caso-real", "lab-a"):
            problemas, _ = self.m._aninhadas_na_abertura(self.raiz, projeto, True)
            self.assertEqual(len(problemas), 1, problemas)
            for trecho in ("ilegível", "acima do teto", "conserta o arquivo", "nenhum comando tira nomes"):
                self.assertIn(trecho, problemas[0])
            self.assertNotIn("rode de novo o preparo", problemas[0])

    def test_o_preparo_do_windows_reconhece_as_palavras_da_recusa(self):
        ps1 = (SKILL / "assets" / "host" / "windows" / "preparar-projeto.ps1").read_text(encoding="utf-8")
        self.assertIn(f"-match 'registrar-projeto|{self.m.RECUSA_DO_TETO}'", ps1)


@unittest.skipUnless(os.name == "nt", "o PowerShell dos scripts do titular é o do Windows")
class PowerShellRecusaOTeto(unittest.TestCase):
    """O preparar-projeto.ps1 de verdade, com -RegistrarAninhadas e o registro sem espaço para os nomes do projeto: para
    com o código 2, na simulação e na execução real, sem gravar o registro nem refazer o perfil."""

    setUp = a3.PowerShellDoRegistro.setUp
    projeto = a3.PowerShellDoRegistro.projeto
    registrar_o_projeto = a3.PowerShellDoRegistro.registrar_o_projeto

    def test_a_soma_acima_do_teto_para_o_preparo_sem_gravar(self):
        self.registrar_o_projeto()
        m = carregar_preparo()
        antes = encher(m, self.caso.raiz, "caso-real", self.caso.base / "Origem Registrada", folga=20)
        fotografia = self.w.fotografia(self.caso.raiz)
        for opcoes in (("-Simular",), ("-SemUAC",)):
            with self.subTest(opcoes=opcoes):
                p, rel = self.projeto(*opcoes, "-RegistrarAninhadas")
                self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
                for trecho in (m.RECUSA_DO_TETO, "nada foi alterado"):
                    self.assertIn(trecho, rel["mensagem"])
                self.assertEqual(self.registro.read_bytes(), antes)
                self.assertEqual(self.w.fotografia(self.caso.raiz), fotografia)


if __name__ == "__main__":
    unittest.main()
