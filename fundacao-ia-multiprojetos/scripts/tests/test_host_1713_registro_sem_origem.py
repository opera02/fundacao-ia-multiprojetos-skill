"""1.7.13, o registro do projeto sem origem (`registrar-projeto --sem-origem`) e a recusa do `--registrar-aninhadas` sem
nomes (parte 4 do desenho; JULGAMENTO-V3 D5, D7, D8 e D15).

O projeto que nasceu dentro da fundação, sem pasta de origem fora dela, não entrava no registro de projetos (o
`registrar-projeto` exigia `--origem`), e sem o registro o preparo não soma os nomes das skills e dos agentes aninhados.
Agora a declaração do titular tem duas portas, as duas num comando que ele digita: `--origem <pasta>` ou `--sem-origem`.
O que este arquivo prova, com a prova negativa de cada recusa (código 2, nada gravado):
- `registrar_projeto(..., sem_origem=True)` cria o item com as quatro listas vazias, não combina com `--origem`, não vale
  para o projeto que já tem origem (o registro só cresce) e aceita o que já está registrado sem origem; uma `--origem`
  depois soma a pasta ao mesmo item; o esquema não ganha chave;
- os leitores do registro (`vagas_do_registro`, `perfil_windows`, `fora_do_registro`, `importar.py plano`, a abertura e o
  preparar-projeto.ps1) convivem com o item sem origem: nenhuma pasta a mais, e a origem que falta segue recusada;
- a barreira do achado A3 não enfraquece: o `--registrar-aninhadas` continua recusando o projeto fora do registro (na
  simulação e na execução real, no Windows e no Ubuntu), e nenhum caminho faz o registro nascer sozinho;
- a recusa e o aviso trazem os DOIS comandos curtos e nenhum nome de skill nem de agente; a frase de "onde rodar" e o
  Python do comando seguem o sistema em que o preparo roda, nos três textos.
Os testes que rodam o `preparar-wsl.sh` o fazem em ensaio (`--area-raiz` e `--bin`), sem sudo. Pastas descartáveis e dados
fictícios; nada é executado fora delas.
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

from apoio import ENV, SKILL, rodar_script
from test_host_1713_registro_teto import encher, nome as nome_longo
from test_host_projeto_apoio import LINUX, carregar_preparo
from test_host_registro_aninhadas_1711 import AGENTE_MD, SKILL_MD, com_aninhadas, escrever, rodar

WINDOWS = sys.platform == "win32"
MOTIVO_LINUX = "só no Linux: a regra de ligação do projeto, as linhas e a leitura por descritor são do Ubuntu"
MOTIVO_WINDOWS = "só no Windows: aqui o Windows não confere ligação nem cria linha"

LISTAS_VAZIAS = {"origens": [], "somente_leitura": [], "aninhadas_negadas": [], "agentes_negados": []}
# O que a recusa e o aviso do projeto fora do registro NÃO podem trazer (parte 3, seção 2: a lista única).
NOMES_PROIBIDOS = ("scrapling-juridico", "revisor-arquivo", "revisor-externo", "--negar-skill", "--negar-agente")
ONDE_UBUNTU = "no terminal do Ubuntu"
ONDE_WINDOWS = "no PowerShell"


class Base(unittest.TestCase):
    def setUp(self):
        self.m = carregar_preparo()
        self.base = Path(tempfile.mkdtemp(prefix="registro-sem-origem-")).resolve()
        self.addCleanup(shutil.rmtree, self.base, ignore_errors=True)
        self.raiz = self.base / "Fundacao Ensaio"
        for nome in ("caso-real", "lab-a"):
            (self.raiz / "projects" / nome).mkdir(parents=True)
        self.origem = self.base / "Origem Registrada"
        self.origem.mkdir()
        self.arquivo = self.raiz / "registry" / "projetos-host.json"

    def registro(self) -> dict:
        return json.loads(self.arquivo.read_text(encoding="utf-8"))

    def nomes(self, chave: str) -> set:
        return {n for i in self.registro()["projetos"].values() for n in i[chave]}

    def sem_origem(self, projeto: str = "caso-real", **kw) -> dict:
        return self.m.registrar_projeto(self.raiz, projeto, [], sem_origem=True, **kw)

    def recusa_sem_gravar(self, erro_esperado, chamada, trechos=()) -> None:
        """A chamada recusa com a mensagem que traz os trechos, e os bytes do registro (ou a ausência dele) ficam iguais."""
        antes = self.arquivo.read_bytes() if self.arquivo.exists() else None
        with self.assertRaises(erro_esperado) as e:
            chamada()
        for trecho in trechos:
            self.assertIn(trecho, str(e.exception))
        if antes is None:
            self.assertFalse(self.arquivo.exists())
        else:
            self.assertEqual(self.arquivo.read_bytes(), antes)
        self.assertEqual(list(self.raiz.joinpath("registry").glob(".*.tmp")), [])  # nada de temporário sobrando

    def texto_do_projeto_fora_do_registro(self, aviso: bool, sem_comando: bool = False) -> str:
        """Um dos textos do projeto fora do registro, para G21 e G22: a recusa do `--registrar-aninhadas` (2.3 e) ou o
        aviso sem a opção (2.3 f); `sem_comando`: sem os dois comandos montados (a citação para o terminal indisponível)."""
        com_aninhadas(self.raiz)
        real = self.m._carregar_script

        def sem_citacao(nome):
            if nome == "codigo_do_plano":
                raise OSError("ausente")
            return real(nome)

        with unittest.mock.patch.object(self.m, "_carregar_script", sem_citacao) if sem_comando \
                else contextlib.nullcontext():
            if aviso:
                res = self.m.aninhadas_fora_do_registro(self.raiz, "caso-real")
                self.assertEqual(len(res["avisos_de_recusa"]), 1, res["avisos"])
                return res["avisos_de_recusa"][0]
            with self.assertRaises(self.m.EntradaInvalida) as e:
                self.m.aninhadas_fora_do_registro(self.raiz, "caso-real", registrar=True, simular=True)
        return str(e.exception)


class OItemSemOrigem(Base):
    def test_registrar_sem_origem_cria_o_item_com_as_listas_vazias(self):  # G01
        dados = self.m.registrar_projeto(self.raiz, "caso-real", [], sem_origem=True)
        self.assertEqual(dados["projetos"]["caso-real"], LISTAS_VAZIAS)
        gravado = self.registro()
        self.assertEqual(set(gravado), {"schema_version", "projetos"})  # o esquema não ganhou chave
        self.assertEqual(gravado["schema_version"], "fundacao.projetos_host/2")
        self.assertEqual(gravado["projetos"], {"caso-real": LISTAS_VAZIAS})
        self.assertEqual(set(gravado["projetos"]["caso-real"]), set(LISTAS_VAZIAS))
        self.assertEqual(self.m.ler_projetos_host(self.raiz), gravado)  # o leitor o lê igual
        bruto = self.arquivo.read_bytes()
        self.assertNotIn(b"\r", bruto)
        self.assertTrue(bruto.endswith(b"\n"))
        self.assertEqual(list(self.raiz.joinpath("registry").glob(".*.tmp")), [])

    def test_sem_origem_com_origem_recusa_e_nao_grava(self):  # G02
        chamada = lambda: self.m.registrar_projeto(self.raiz, "caso-real", [str(self.origem)], sem_origem=True)
        self.recusa_sem_gravar(self.m.EntradaInvalida, chamada, ("--sem-origem não combina com --origem", "Nada foi gravado"))
        self.assertFalse(self.arquivo.exists())  # nem o arquivo nasceu
        self.m.registrar_projeto(self.raiz, "lab-a", [str(self.origem)])  # com um registro já existente: os bytes não mudam
        self.recusa_sem_gravar(self.m.EntradaInvalida, lambda: self.m.registrar_projeto(
            self.raiz, "lab-a", [str(self.origem)], negar=["squad-x"], sem_origem=True), ("não combina",))
        self.recusa_sem_gravar(self.m.EntradaInvalida, chamada, ("não combina",))
        self.assertNotIn("caso-real", self.registro()["projetos"])

    def test_sem_declaracao_recusa_e_a_mensagem_traz_sem_origem(self):  # G03
        casos = {"lista vazia": dict(origens=[]), "tupla vazia": dict(origens=()), "nada": dict(origens=None),
                 "com pasta só de leitura": dict(origens=[], somente_leitura=[str(self.origem)]),
                 "com nome a negar": dict(origens=[], negar=["squad-a"])}
        for nome, kw in casos.items():
            with self.subTest(nome):
                self.recusa_sem_gravar(self.m.EntradaInvalida, lambda: self.m.registrar_projeto(
                    self.raiz, "caso-real", kw["origens"], kw.get("somente_leitura", ()), kw.get("negar", ())),
                    ("--origem", "--sem-origem", "Nada foi gravado"))
        self.m.registrar_projeto(self.raiz, "lab-a", [str(self.origem)])  # com registro: os bytes não mudam
        self.recusa_sem_gravar(self.m.EntradaInvalida, lambda: self.m.registrar_projeto(self.raiz, "lab-a", []),
                               ("--sem-origem",))

    def test_sem_origem_em_projeto_com_origem_recusa_e_o_registro_nao_muda(self):  # G04
        self.m.registrar_projeto(self.raiz, "caso-real", [str(self.origem)], negar=["squad-a"])
        antes = self.arquivo.read_bytes()
        outra = self.base / "Outra Pasta"
        outra.mkdir()
        casos = {"sem nada": dict(), "com nome": dict(negar=["squad-b"]), "com agente": dict(negar_agente=["ag-b"]),
                 "com pasta só de leitura": dict(somente_leitura=[str(outra)])}
        for nome, kw in casos.items():
            with self.subTest(nome):
                self.recusa_sem_gravar(self.m.EntradaInvalida, lambda: self.m.registrar_projeto(
                    self.raiz, "caso-real", [], sem_origem=True, **kw),
                    ("já tem 1 pasta(s) de origem", "--sem-origem não vale para ele", "Nada foi gravado"))
                self.assertEqual(self.arquivo.read_bytes(), antes)
        self.assertEqual(len(self.registro()["projetos"]["caso-real"]["origens"]), 1)  # a origem de antes segue lá
        self.assertEqual(self.registro()["projetos"]["caso-real"]["aninhadas_negadas"], ["squad-a"])

    def test_sem_origem_em_projeto_ja_sem_origem_aceita_e_so_cresce(self):  # G05
        self.sem_origem(negar=["squad-a"])
        outra = self.base / "Pasta So de Leitura"
        outra.mkdir()
        dados = self.m.registrar_projeto(self.raiz, "caso-real", [], [str(outra)], ["squad-a", "squad-b"], ["ag-a"],
                                         sem_origem=True)
        item = dados["projetos"]["caso-real"]
        self.assertEqual((item["origens"], item["aninhadas_negadas"], item["agentes_negados"]),
                         ([], ["squad-a", "squad-b"], ["ag-a"]))
        self.assertEqual(len(item["somente_leitura"]), 1)
        gravado = self.arquivo.read_bytes()
        self.sem_origem(negar=["squad-a"])  # só cresce: com menos nomes, nada some e o arquivo nem é regravado
        self.assertEqual(self.arquivo.read_bytes(), gravado)
        self.sem_origem()  # nem sem nome nenhum
        self.assertEqual(self.arquivo.read_bytes(), gravado)
        depois = self.sem_origem(negar_agente=["ag-b"])["projetos"]["caso-real"]
        self.assertEqual((depois["aninhadas_negadas"], depois["agentes_negados"], depois["origens"]),
                         (["squad-a", "squad-b"], ["ag-a", "ag-b"], []))
        self.recusa_sem_gravar(self.m.EntradaInvalida, lambda: self.sem_origem(negar=["com espaco"]),
                               ("nome de skill inválido",))  # as regras de nome valem como antes

    def test_origem_depois_de_sem_origem_soma_a_origem_ao_mesmo_item(self):  # G06
        r = rodar("registrar-projeto", "--raiz", self.raiz, "--projeto", "caso-real", "--sem-origem", "--negar-skill",
                  "squad-a")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.registro()["projetos"]["caso-real"]["origens"], [])
        r = rodar("registrar-projeto", "--raiz", self.raiz, "--projeto", "caso-real", "--origem", self.origem)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        saida = json.loads(r.stdout)
        self.assertEqual(len(saida["origens"]), 1)
        self.assertNotIn("aviso", saida)  # com origem, o aviso do "sem origem" não se aplica
        item = self.registro()["projetos"]["caso-real"]
        self.assertEqual(sorted(self.registro()["projetos"]), ["caso-real"])  # o MESMO item: nenhum item novo
        self.assertEqual((item["aninhadas_negadas"], set(item)), (["squad-a"], set(LISTAS_VAZIAS)))
        self.assertIn(self.m._absoluto_registrado(str(self.origem)), item["origens"])
        antes = self.arquivo.read_bytes()  # agora ele TEM origem: o --sem-origem não vale mais
        r = rodar("registrar-projeto", "--raiz", self.raiz, "--projeto", "caso-real", "--sem-origem")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertEqual(self.arquivo.read_bytes(), antes)

    def test_linha_de_comando_sem_origem_codigos_e_json(self):  # G07
        base = ("registrar-projeto", "--raiz", self.raiz, "--projeto", "caso-real")
        r = rodar(*base, "--sem-origem")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        saida = json.loads(r.stdout)
        self.assertEqual((saida["projeto"], saida["origens"]), ("caso-real", []))
        self.assertIn("registrado sem pasta de origem", saida["aviso"])
        self.assertIn("--registrar-aninhadas", saida["aviso"])
        self.assertIn("--origem", saida["aviso"])
        self.assertEqual(saida["aviso"], self.m.AVISO_SEM_ORIGEM)
        self.assertEqual({k: saida[k] for k in LISTAS_VAZIAS}, LISTAS_VAZIAS)
        antes = self.arquivo.read_bytes()
        r = rodar("registrar-projeto", "--raiz", self.raiz, "--projeto", "lab-a", "--origem", self.origem,
                  "--sem-origem")  # os dois: recusa, em português, e nada é gravado
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("não combina", json.loads(r.stdout)["erro"])
        self.assertEqual(self.arquivo.read_bytes(), antes)
        r = rodar("registrar-projeto", "--raiz", self.raiz, "--projeto", "lab-a")  # nenhum dos dois: recusa
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        erro = json.loads(r.stdout)["erro"]
        self.assertIn("informe ao menos uma --origem", erro)
        self.assertIn("--sem-origem", erro)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        self.assertNotIn("usage:", r.stdout + r.stderr)  # não é mais o argparse que recusa
        self.assertEqual(self.arquivo.read_bytes(), antes)
        r = rodar("registrar-projeto", "--raiz", self.raiz, "--projeto", "lab-a", "--origem", self.origem)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)  # com --origem, o código e o JSON de sempre...
        saida = json.loads(r.stdout)
        self.assertEqual((saida["projeto"], len(saida["origens"])), ("lab-a", 1))
        self.assertNotIn("aviso", saida)  # ...e sem o aviso do "sem origem"

    def test_sem_origem_de_projeto_inexistente_recusa(self):  # G08
        r = rodar("registrar-projeto", "--raiz", self.raiz, "--projeto", "nao-existe", "--sem-origem")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("não existe", json.loads(r.stdout)["erro"])
        self.assertFalse(self.arquivo.exists())
        r = rodar("registrar-projeto", "--raiz", self.raiz, "--projeto", "..", "--sem-origem")  # nome fora da regra
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertFalse(self.arquivo.exists())
        self.recusa_sem_gravar(self.m.EntradaInvalida, lambda: self.sem_origem("nao-existe"), ("não existe",))
        self.m.registrar_projeto(self.raiz, "lab-a", [str(self.origem)])  # com registro: bytes iguais
        self.recusa_sem_gravar(self.m.EntradaInvalida, lambda: self.sem_origem("nao-existe"), ("não existe",))

    def test_sem_origem_acima_do_teto_do_registro_recusa(self):  # G09
        self.m.registrar_projeto(self.raiz, "lab-a", [str(self.origem)])
        encher(self.m, self.raiz, "lab-a", self.origem, folga=300)  # o registro a 300 bytes do teto
        nomes = [nome_longo(i) for i in range(5)]  # cinco nomes de 128 letras: passam do teto
        self.recusa_sem_gravar(self.m.EntradaInvalida, lambda: self.sem_origem(negar_agente=nomes),
                               (self.m.RECUSA_DO_TETO, "Nada foi gravado", str(self.m.TETO_REGISTRO)))
        self.assertNotIn("caso-real", self.registro()["projetos"])
        self.sem_origem()  # o item vazio, sozinho, cabe: a recusa era dos nomes
        self.assertEqual(self.registro()["projetos"]["caso-real"], LISTAS_VAZIAS)
        self.assertLessEqual(self.arquivo.stat().st_size, self.m.TETO_REGISTRO)
        r = rodar("registrar-projeto", "--raiz", self.raiz, "--projeto", "caso-real", "--sem-origem",
                  *[x for n in nomes for x in ("--negar-agente", n)])
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn(self.m.RECUSA_DO_TETO, json.loads(r.stdout)["erro"])

    def test_leitores_do_registro_com_item_sem_origem(self):  # G10
        self.sem_origem(negar=["squad-a"], negar_agente=["ag-a"])
        reg = self.m.ler_projetos_host(self.raiz)
        reg["projetos"]["lab-a"] = {"origens": ["/mnt/d/Origem Lab"], "somente_leitura": [], "aninhadas_negadas": ["squad-b"],
                                    "agentes_negados": []}
        sozinho = {"schema_version": reg["schema_version"], "projetos": {"lab-a": reg["projetos"]["lab-a"]}}
        # vagas_do_registro: nenhuma pasta só de leitura por causa do item vazio; os nomes dele negados, nos dois projetos
        vagas = self.m.vagas_do_registro(reg, "caso-real")
        self.assertEqual(vagas["somente_leitura"], [])
        self.assertEqual((vagas["negar"], vagas["negar_agente"]), (["squad-a", "squad-b"], ["ag-a"]))
        da_outra = self.m.vagas_do_registro(reg, "lab-a")
        self.assertEqual(len(da_outra["somente_leitura"]), 1)  # só a do próprio lab-a
        self.assertEqual((da_outra["negar"], da_outra["negar_agente"]), (["squad-a", "squad-b"], ["ag-a"]))
        # perfil do Windows: o mesmo Edit negado com ou sem o item vazio, e os nomes dele negados
        kw = dict(raiz=r"E:\Fundacao Exemplo", python=r"C:\Python\python.exe", projeto="caso-real")
        com = self.m.perfil_windows(**kw, registro=reg, negar=vagas["negar"], negar_agente=vagas["negar_agente"])
        sem = self.m.perfil_windows(**kw, registro=sozinho)
        edicao = lambda perfil: [d for d in perfil["permissions"]["deny"] if d.startswith("Edit(")]
        self.assertEqual(edicao(com), edicao(sem))
        self.assertTrue(edicao(com))  # a do lab-a (D:\Origem Lab) está lá; nenhuma a mais
        for regra in ("Skill(squad-a)", "Skill(squad-b)", "Agent(ag-a)"):
            self.assertIn(regra, com["permissions"]["deny"])
        # fora_do_registro: o item vazio não cobre pasta nenhuma, e os nomes dele contam como registrados
        fora = self.m.fora_do_registro(reg, ["D:\\Origem Lab", "D:\\Outra Pasta"], ["squad-a", "squad-b", "squad-solta"],
                                       ["ag-a", "ag-solta"])
        self.assertEqual(fora, {"somente_leitura": ["D:\\Outra Pasta"], "negar_skill": ["squad-solta"],
                                "negar_agente": ["ag-solta"]})
        so_o_vazio = {"schema_version": reg["schema_version"], "projetos": {"caso-real": reg["projetos"]["caso-real"]}}
        self.assertEqual(self.m.fora_do_registro(so_o_vazio, ["D:\\Qualquer"], [], [])["somente_leitura"], ["D:\\Qualquer"])

    def pasta_de_fora(self, nome: str) -> Path:
        pasta = self.base / nome
        pasta.mkdir()
        return pasta

    def entregues_as_sessoes(self, projeto: str = "caso-real") -> list:
        return self.m.vagas_do_registro(self.m.ler_projetos_host(self.raiz), projeto)["somente_leitura"]

    def test_aviso_do_sem_origem_com_pasta_so_de_leitura_nao_diz_que_nenhuma_fica(self):  # G23
        um = self.pasta_de_fora("Referencia Um")
        r = rodar("registrar-projeto", "--raiz", self.raiz, "--projeto", "caso-real", "--sem-origem",
                  "--somente-leitura", um)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        saida = json.loads(r.stdout)
        self.assertEqual((saida["origens"], len(saida["somente_leitura"])), ([], 1))
        aviso = saida["aviso"]
        self.assertTrue(aviso.startswith("registrado sem pasta de origem"), aviso)
        for trecho in ("--registrar-aninhadas", "-RegistrarAninhadas", "--origem", "1 pasta registrada"):
            self.assertIn(trecho, aviso)
        self.assertNotIn("nenhuma pasta de fora", aviso)
        self.assertNotEqual(aviso, self.m.AVISO_SEM_ORIGEM)
        self.assertNotIn("\n", aviso)  # uma linha
        self.assertNotIn(str(um), aviso)  # a quantidade, não o caminho: ele já está em `somente_leitura`
        # o fato com que o texto concorda: as sessões recebem a pasta
        self.assertEqual(self.entregues_as_sessoes(), [self.m.caminho_wsl(c) for c in saida["somente_leitura"]])
        self.assertEqual(len(self.entregues_as_sessoes()), 1)
        # com duas pastas, a quantidade é 2
        dois = self.pasta_de_fora("Referencia Dois")
        r = rodar("registrar-projeto", "--raiz", self.raiz, "--projeto", "caso-real", "--sem-origem",
                  "--somente-leitura", dois)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        saida = json.loads(r.stdout)
        self.assertEqual(len(saida["somente_leitura"]), 2)
        self.assertIn("2 pastas registradas", saida["aviso"])
        self.assertNotIn("nenhuma pasta de fora", saida["aviso"])
        self.assertEqual(len(self.entregues_as_sessoes()), 2)
        # a pasta que não vale como origem não muda: a origem segue vazia, e nenhuma outra aparece
        self.assertEqual(self.registro()["projetos"]["caso-real"]["origens"], [])

    def test_o_aviso_do_sem_origem_segue_o_item_e_nao_o_comando(self):  # G24
        antes = self.pasta_de_fora("Referencia Antiga")
        r = rodar("registrar-projeto", "--raiz", self.raiz, "--projeto", "caso-real", "--sem-origem",
                  "--somente-leitura", antes)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # um segundo comando, sem --somente-leitura: o item já traz a pasta de um comando anterior
        r = rodar("registrar-projeto", "--raiz", self.raiz, "--projeto", "caso-real", "--sem-origem")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        saida = json.loads(r.stdout)
        self.assertEqual((saida["origens"], len(saida["somente_leitura"])), ([], 1))
        self.assertTrue(saida["aviso"].startswith("registrado sem pasta de origem"), saida["aviso"])
        self.assertIn("1 pasta registrada", saida["aviso"])
        self.assertNotIn("nenhuma pasta de fora", saida["aviso"])
        self.assertNotEqual(saida["aviso"], self.m.AVISO_SEM_ORIGEM)
        self.assertEqual(len(self.entregues_as_sessoes()), 1)  # o texto concorda com o que as sessões recebem
        # o controle: item sem origem e sem pasta só de leitura segue com o aviso de sempre, byte a byte
        r = rodar("registrar-projeto", "--raiz", self.raiz, "--projeto", "lab-a", "--sem-origem")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        saida = json.loads(r.stdout)
        self.assertEqual((saida["origens"], saida["somente_leitura"]), ([], []))
        self.assertEqual(saida["aviso"], self.m.AVISO_SEM_ORIGEM)
        self.assertEqual(self.entregues_as_sessoes("lab-a"), [])


class ARecusaDoRegistrarAninhadas(Base):
    def test_registrar_aninhadas_fora_do_registro_recusa_com_dois_comandos_e_sem_nomes(self):  # G11
        com_aninhadas(self.raiz)
        self.m.registrar_projeto(self.raiz, "lab-a", [str(self.origem)])  # com um registro que não é o do projeto
        antes = self.arquivo.read_bytes()
        com, sem = self.m._comandos_de_registro(self.raiz, "caso-real")
        for simular in (True, False):
            with self.subTest(simular=simular):
                with self.assertRaises(self.m.EntradaInvalida) as e:
                    self.m.aninhadas_fora_do_registro(self.raiz, "caso-real", registrar=True, simular=simular)
                texto = str(e.exception)
                for trecho in ("ainda não está no registro", "registrar-projeto", "--origem", "--sem-origem",
                               "--registrar-aninhadas", "Nada foi gravado", "1 skill(s) e 2 agente(s)", com, sem,
                               "'<pasta de origem do projeto>'"):
                    self.assertIn(trecho, texto)
                for nome in NOMES_PROIBIDOS:
                    self.assertNotIn(nome, texto)
                self.assertEqual(self.arquivo.read_bytes(), antes)  # nada gravado: nem o item do projeto
                self.assertNotIn("caso-real", self.registro()["projetos"])
        for extra in ((), ("--simular",)):  # a linha de comando do ajudante (o preparar-projeto.ps1): código 2
            r = rodar("aninhadas-fora-do-registro", "--raiz", self.raiz, "--projeto", "caso-real", "--registrar", *extra)
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            erro = json.loads(r.stdout)["erro"]
            for trecho in ("registrar-projeto", "--sem-origem", "--origem"):
                self.assertIn(trecho, erro)
            for nome in NOMES_PROIBIDOS:
                self.assertNotIn(nome, erro)
            self.assertEqual(self.arquivo.read_bytes(), antes)
        self.m.aninhadas_fora_do_registro(self.raiz, "caso-real")  # só conferir (sem registrar) segue valendo
        # cada valor posto num comando pronto passa por `citar_no_terminal`: pasta com espaço, cifrão, crase e ponto e
        # vírgula vai inteira entre aspas simples, e o comando só tem DOIS argumentos de fora (raiz e projeto) citados
        estranha = self.base / "Fund $x `y`;z (a)"
        (estranha / "projects" / "caso-real").mkdir(parents=True)
        com_aninhadas(estranha)
        with self.assertRaises(self.m.EntradaInvalida) as e:
            self.m.aninhadas_fora_do_registro(estranha, "caso-real", registrar=True, simular=True)
        texto = str(e.exception)
        com, sem = self.m._comandos_de_registro(estranha, "caso-real")
        self.assertEqual(texto.count("--raiz '" + str(estranha) + "'"), 2, texto)  # a raiz entre aspas, nos dois
        self.assertIn(" --projeto 'caso-real' ", com + " ")
        self.assertTrue(com.endswith("--origem '<pasta de origem do projeto>'"))
        self.assertTrue(sem.endswith("--projeto 'caso-real' --sem-origem"))
        self.assertIn("registrar-projeto", com)
        self.assertEqual((self.m._onde_rodar("nt"), self.m._python_do_terminal("nt")), (ONDE_WINDOWS, "python"))
        self.assertEqual((self.m._onde_rodar("posix"), self.m._python_do_terminal("posix")),
                         (ONDE_UBUNTU, "/usr/bin/python3"))  # a frase de "onde rodar" segue a conta do Python do comando

    def test_comando_do_registro_do_projeto_sem_origem_segue_com_o_marcador_e_o_aviso_traz_as_duas_formas(self):  # G13
        com_aninhadas(self.raiz)
        self.m.registrar_projeto(self.raiz, "lab-a", [str(self.origem)])
        marcador = "--origem '<pasta de origem do projeto>'"
        fora = self.m.aninhadas_fora_do_registro(self.raiz, "caso-real")  # fora do registro
        self.assertIn(marcador, fora["comando"])
        self.sem_origem()
        res = self.m.aninhadas_fora_do_registro(self.raiz, "caso-real")  # registrado sem origem
        self.assertIn(marcador, res["comando"])  # o código de `_comando_do_registro` não muda (D16)
        self.assertNotIn("--sem-origem", res["comando"])
        item = self.m.ler_projetos_host(self.raiz)["projetos"]["caso-real"]
        self.assertIn(marcador, self.m._comando_do_registro(self.raiz, "caso-real", item, ["x"], ["y"]))
        self.assertIn(marcador, self.m._comando_do_registro(self.raiz, "caso-real", {}, [], ["y"]))
        texto = "\n".join(res["avisos"])
        for trecho in (res["comando"], "troque o marcador por ela", "troque --origem <pasta de origem do projeto> por "
                       "--sem-origem", "se ele nasceu na fundação ou a pasta não existe mais", "--registrar-aninhadas"):
            self.assertIn(trecho, texto)
        self.assertEqual(len(res["avisos_de_recusa"]), 1)
        # com a origem registrada, o comando traz a pasta e o aviso não fala do marcador nem do --sem-origem
        self.m.registrar_projeto(self.raiz, "caso-real", [str(self.origem)])
        com_origem = self.m.aninhadas_fora_do_registro(self.raiz, "caso-real")
        self.assertIn(str(self.origem), com_origem["comando"])
        self.assertNotIn("--sem-origem", "\n".join(com_origem["avisos"]))
        self.assertNotIn("<pasta de origem do projeto>", "\n".join(com_origem["avisos"]))

    def test_aviso_sem_a_opcao_de_projeto_fora_do_registro_traz_os_dois_comandos(self):  # G14
        com_aninhadas(self.raiz)
        self.m.registrar_projeto(self.raiz, "lab-a", [str(self.origem)])
        antes = self.arquivo.read_bytes()
        res = self.m.aninhadas_fora_do_registro(self.raiz, "caso-real")
        self.assertEqual((res["skills"], res["agentes"]), (["scrapling-juridico"], ["revisor-arquivo", "revisor-externo"]))
        com, sem = self.m._comandos_de_registro(self.raiz, "caso-real")
        texto = "\n".join(res["avisos"])
        for trecho in ("scrapling-juridico", "revisor-externo", "registrar-projeto", "--negar-skill", "--negar-agente",
                       "--registrar-aninhadas", "-RegistrarAninhadas", "ainda não está no registro de projetos", com, sem,
                       "--sem-origem", "--origem '<pasta de origem do projeto>'"):  # os trechos de hoje e os novos
            self.assertIn(trecho, texto)
        self.assertLess(texto.index(sem), texto.index(res["comando"]))  # os dois curtos vêm ANTES do comando com os nomes
        self.assertLess(texto.index(com), texto.index(res["comando"]))
        self.assertEqual(res["avisos_de_recusa"], [res["avisos"][0]])  # a abertura o mostra como recusa
        self.assertEqual(self.arquivo.read_bytes(), antes)  # só avisou

    def test_recusa_sem_o_codigo_do_plano_traz_o_texto_generico_com_sem_origem(self):  # G15
        com_aninhadas(self.raiz)
        real = self.m._carregar_script

        def sem_citacao(nome):
            if nome == "codigo_do_plano":
                raise OSError("ausente")
            return real(nome)

        with unittest.mock.patch.object(self.m, "_carregar_script", sem_citacao):
            self.assertEqual(self.m._comandos_de_registro(self.raiz, "caso-real"), (None, None))
            for simular in (True, False):
                with self.subTest(simular=simular):
                    with self.assertRaises(self.m.EntradaInvalida) as e:
                        self.m.aninhadas_fora_do_registro(self.raiz, "caso-real", registrar=True, simular=simular)
                    texto = str(e.exception)
                    for trecho in ("ainda não está no registro", "registrar-projeto", "--origem", "--sem-origem",
                                   "--registrar-aninhadas", "<preparo_host.py da skill instalada>",
                                   "--raiz R --projeto P --origem <pasta de origem>", "Nada foi gravado"):
                        self.assertIn(trecho, texto)
                    for nome in NOMES_PROIBIDOS:
                        self.assertNotIn(nome, texto)
                    self.assertFalse(self.arquivo.exists())
        if os.name != "nt":  # no sh, uma aspa simples no nome da pasta não se cita: sem comando pronto, o texto genérico
            aspa = self.base / "Fund 'x'"
            (aspa / "projects" / "caso-real").mkdir(parents=True)
            com_aninhadas(aspa)
            self.assertEqual(self.m._comandos_de_registro(aspa, "caso-real"), (None, None))
            with self.assertRaises(self.m.EntradaInvalida) as e:
                self.m.aninhadas_fora_do_registro(aspa, "caso-real", registrar=True, simular=True)
            self.assertIn("<preparo_host.py da skill instalada>", str(e.exception))
            self.assertIn("--sem-origem", str(e.exception))


class OndeRodar(Base):
    """JULGAMENTO-V3 D8 (N3): a frase de 'onde rodar' e o Python do comando seguem o sistema em que o preparo roda
    (`os.name`, a conta de `_python_do_terminal`), nos três textos do projeto fora do registro."""

    @unittest.skipUnless(LINUX, MOTIVO_LINUX)
    def test_recusa_manda_rodar_no_terminal_do_ubuntu_com_o_python_do_sistema(self):  # G21
        texto = self.texto_do_projeto_fora_do_registro(aviso=False)
        self.assertIn("Registre-o antes, no terminal do Ubuntu, com UM destes comandos,", texto)
        self.assertIn("troque <pasta de origem do projeto> por ela: /usr/bin/python3 -I -B ", texto)
        self.assertIn("a pasta de origem não existe mais: /usr/bin/python3 -I -B ", texto)
        self.assertNotIn(ONDE_WINDOWS, texto)
        self.assertNotIn(" python -I -B", texto)
        # subcaso: o ramo sem comando (2.3 e), sem os dois comandos montados
        sem = self.texto_do_projeto_fora_do_registro(aviso=False, sem_comando=True)
        self.assertIn("Registre-o antes, no terminal do Ubuntu, com /usr/bin/python3 -I -B <preparo_host.py", sem)
        self.assertNotIn(ONDE_WINDOWS, sem)
        self.assertNotIn(" python -I -B", sem)
        # subcaso: o aviso sem a opção (2.3 f), com os comandos e sem eles
        for sem_comando in (False, True):
            aviso = self.texto_do_projeto_fora_do_registro(aviso=True, sem_comando=sem_comando)
            self.assertIn("registre-o antes, no terminal do Ubuntu", aviso, sem_comando)
            self.assertIn("/usr/bin/python3 -I -B", aviso, sem_comando)
            self.assertNotIn(ONDE_WINDOWS, aviso, sem_comando)
            self.assertNotIn(" python -I -B", aviso, sem_comando)

    @unittest.skipUnless(WINDOWS, MOTIVO_WINDOWS)
    def test_recusa_manda_rodar_no_powershell_com_o_python_do_windows(self):  # G22
        texto = self.texto_do_projeto_fora_do_registro(aviso=False)
        self.assertIn("Registre-o antes, no PowerShell, com UM destes comandos,", texto)
        self.assertIn("troque <pasta de origem do projeto> por ela: python -I -B ", texto)
        self.assertIn("a pasta de origem não existe mais: python -I -B ", texto)
        self.assertNotIn("terminal do Ubuntu", texto)
        self.assertNotIn("/usr/bin/python3", texto)
        # subcaso: o ramo sem comando (2.3 e)
        sem = self.texto_do_projeto_fora_do_registro(aviso=False, sem_comando=True)
        self.assertIn("Registre-o antes, no PowerShell, com python -I -B <preparo_host.py", sem)
        self.assertNotIn("terminal do Ubuntu", sem)
        self.assertNotIn("/usr/bin/python3", sem)
        # subcaso: o aviso sem a opção (2.3 f), com os comandos e sem eles
        for sem_comando in (False, True):
            aviso = self.texto_do_projeto_fora_do_registro(aviso=True, sem_comando=sem_comando)
            self.assertIn("registre-o antes, no PowerShell", aviso, sem_comando)
            self.assertIn("python -I -B", aviso, sem_comando)
            self.assertNotIn("terminal do Ubuntu", aviso, sem_comando)
            self.assertNotIn("/usr/bin/python3", aviso, sem_comando)


class ImportarComItemSemOrigem(Base):
    def test_importar_plano_de_projeto_sem_origem_recusa_com_o_comando_origem(self):  # G16
        (self.raiz / "fundacao").mkdir(parents=True, exist_ok=True)  # os marcadores de uma raiz de fundação
        (self.raiz / "fundacao" / "__main__.py").write_text("# raiz de fundação de teste\n", encoding="utf-8")
        (self.raiz / "state").mkdir(exist_ok=True)
        (self.origem / "a.txt").write_text("texto fictício\n", encoding="utf-8")
        self.sem_origem()
        antes = self.arquivo.read_bytes()
        plano = self.base / "planos" / "plano.json"
        destino = self.raiz / "projects" / "caso-real" / "data" / "origem" / "parte1"
        p = rodar_script("importar.py", "plano", "--origem", self.origem, "--destino", destino, "--raiz-fundacao",
                         self.raiz, "--saida", plano)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        erro = json.loads(p.stderr.strip().splitlines()[-1])["erro"]
        for trecho in ("não lista esta origem para o projeto caso-real", "registrar-projeto", "--origem",
                       str(self.origem)):
            self.assertIn(trecho, erro)
        self.assertNotIn("--sem-origem", erro)  # importar exige origem declarada: o comando é o da origem
        self.assertFalse(plano.exists())  # nenhum plano nasceu
        self.assertEqual(self.arquivo.read_bytes(), antes)
        # a contraprova: com a origem registrada (a mesma pasta), o plano sai
        self.m.registrar_projeto(self.raiz, "caso-real", [str(self.origem)])
        p = rodar_script("importar.py", "plano", "--origem", self.origem, "--destino", destino, "--raiz-fundacao",
                         self.raiz, "--saida", plano)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertTrue(plano.is_file())


def rodar_projeto_ps1(w, caso, *args):
    """O `preparar-projeto.ps1` como o titular o roda, em pastas descartáveis (a mesma chamada dos testes de 1711)."""
    caso.n += 1
    rel = caso.base / f"projeto-{caso.n}.json"
    cmd = [w.POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
           str(caso.ps1.parent / "preparar-projeto.ps1"), "-Raiz", str(caso.raiz), "-Titular", "titular", "-Projeto",
           "caso-real", "-Chave", str(caso.chave), "-Ancora", str(caso.ancora), "-Ferramentas", str(caso.ferramentas),
           "-Python", sys.executable, "-Distribuicao", "Ensaio-Sem-Distro", "-SemBackups", "-Relatorio", str(rel),
           *map(str, args)]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=ENV, timeout=300,
                       stdin=subprocess.DEVNULL)
    return p, (json.loads(rel.read_text(encoding="utf-8")) if rel.is_file() else None)


def caso_do_windows(teste: unittest.TestCase):
    """O ambiente de ensaio do `preparar-maquina.ps1` (teste_host_windows), com a skill e o projeto de ensaio."""
    import test_host_windows as w
    if not (w.POWERSHELL and w.TEM_SSH):
        teste.skipTest("PowerShell do Windows ou OpenSSH do sistema indisponível")
    if w.ELEVADO:
        teste.skipTest("o script recusa rodar elevado (código 2), por desenho")
    caso = w._Base("setUp")
    caso.setUp()
    teste.addCleanup(caso.tearDown)
    w.gerar_chave(caso.chave, w.SENHA_DE_ENSAIO)  # a chave do titular pronta: nada espera entrada
    com_aninhadas(caso.raiz)
    return w, caso


def deny_do_windows(caso) -> list:
    return json.loads((caso.raiz / ".claude" / "settings.json").read_text(encoding="utf-8"))["permissions"]["deny"]


class DepoisDoRegistroSemOrigem(unittest.TestCase):
    def test_depois_do_registro_sem_origem_registrar_aninhadas_soma_e_o_perfil_nega(self):  # G12
        """No Ubuntu, pelo `instalar-projeto`; no Windows, pelo `preparar-projeto.ps1 -RegistrarAninhadas` (o ramo vem do
        sistema em que o teste roda)."""
        if os.name == "nt":
            w, caso = caso_do_windows(self)
            r = rodar("registrar-projeto", "--raiz", caso.raiz, "--projeto", "caso-real", "--sem-origem")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            registro = caso.raiz / "registry" / "projetos-host.json"
            p, rel = rodar_projeto_ps1(w, caso, "-SemUAC", "-RegistrarAninhadas")
            self.assertEqual(p.returncode, 3, p.stdout + p.stderr)  # 3: o UAC da âncora pede um passo do titular
            item = json.loads(registro.read_text(encoding="utf-8"))["projetos"]["caso-real"]
            self.assertEqual((item["origens"], item["aninhadas_negadas"], item["agentes_negados"]),
                             ([], ["scrapling-juridico"], ["revisor-arquivo", "revisor-externo"]))
            for regra in ("Skill(scrapling-juridico)", "Agent(revisor-arquivo)", "Agent(revisor-externo)"):
                self.assertIn(regra, deny_do_windows(caso))
            self.assertIn("somados ao registro", "\n".join(rel["avisos"]))
            return
        if not LINUX:
            self.skipTest(MOTIVO_LINUX)
        from test_host_projeto_area import _Base as BaseDaArea
        caso = BaseDaArea("setUp")
        caso.setUp()
        self.addCleanup(caso.tearDown)
        com_aninhadas(caso.raiz)
        caso.m.registrar_projeto(caso.raiz, "caso-real", [], sem_origem=True)
        registro = caso.raiz / "registry" / "projetos-host.json"
        rel = caso.instalar("--registrar-aninhadas")
        self.assertEqual(rel["aninhadas"]["registrado"],
                         {"skills": ["scrapling-juridico"], "agentes": ["revisor-arquivo", "revisor-externo"]})
        item = json.loads(registro.read_text(encoding="utf-8"))["projetos"]["caso-real"]
        self.assertEqual((item["origens"], item["aninhadas_negadas"], item["agentes_negados"]),
                         ([], ["scrapling-juridico"], ["revisor-arquivo", "revisor-externo"]))
        deny = json.loads((caso.area / "settings.wsl.json").read_text(encoding="utf-8"))["permissions"]["deny"]
        for regra in ("Skill(scrapling-juridico)", "Agent(revisor-arquivo)", "Agent(revisor-externo)"):
            self.assertIn(regra, deny)
        self.assertIn("somados ao registro", "\n".join(rel["avisos"]))

    @unittest.skipUnless(WINDOWS, MOTIVO_WINDOWS)
    def test_preparar_projeto_ps1_com_projeto_sem_origem_nao_avisa_e_nao_soma_pasta(self):  # G17
        w, caso = caso_do_windows(self)
        aviso = "não está em registry"
        p, rel = rodar_projeto_ps1(w, caso, "-Simular")  # antes: fora do registro, o aviso existe (a afirmação pode falhar)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn(aviso, "\n".join(rel["avisos"]))
        self.assertFalse(rel["registro"]["registrado"])
        r = rodar("registrar-projeto", "--raiz", caso.raiz, "--projeto", "caso-real", "--sem-origem")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        registro = caso.raiz / "registry" / "projetos-host.json"
        antes = registro.read_bytes()
        p, rel = rodar_projeto_ps1(w, caso, "-SemUAC")
        self.assertIn(p.returncode, (0, 3), p.stdout + p.stderr)
        self.assertNotIn(aviso, "\n".join(rel["avisos"]))  # sem o aviso "não está no registro"
        self.assertTrue(rel["registro"]["registrado"])
        self.assertEqual(list(rel["somente_leitura"] or []), [])  # nenhuma pasta somada
        self.assertEqual(list(rel["somente_leitura_ausente"] or []), [])
        self.assertEqual(registro.read_bytes(), antes)  # o preparo não mexe no registro (sem -RegistrarAninhadas)


@unittest.skipUnless(LINUX, MOTIVO_LINUX)
class NaAberturaDoUbuntu(unittest.TestCase):
    def test_abertura_de_projeto_sem_origem_com_nomes_somados_nao_tem_problema_de_aninhadas(self):  # G18
        from test_host_projeto_area import _Base as BaseDaArea
        caso = BaseDaArea("setUp")
        caso.setUp()
        self.addCleanup(caso.tearDown)
        com_aninhadas(caso.raiz)
        caso.m.registrar_projeto(caso.raiz, "caso-real", [], sem_origem=True)
        problemas, avisos = caso.m._aninhadas_na_abertura(caso.raiz, "caso-real", True)  # item vazio, sem os nomes
        self.assertEqual(len(problemas), 1, problemas)  # a abertura recusa: faltam os nomes no registro
        self.assertIn("a abertura não segue com isso", problemas[0])
        for nome in ("scrapling-juridico", "revisor-externo", "--registrar-aninhadas"):
            self.assertIn(nome, problemas[0])
        caso.instalar("--registrar-aninhadas")  # o preparo soma os nomes ao item sem origem
        item = caso.m.ler_projetos_host(caso.raiz)["projetos"]["caso-real"]
        self.assertEqual(item["origens"], [])
        self.assertEqual(item["aninhadas_negadas"], ["scrapling-juridico"])
        self.assertEqual(caso.m._aninhadas_na_abertura(caso.raiz, "caso-real", True), ([], []))  # nenhum problema
        self.assertEqual(caso.m._aninhadas_na_abertura(caso.raiz, "caso-real", False), ([], []))


class EnsaioDoPreparo:
    """O `preparar-wsl.sh` num ambiente descartável, como o `test_host_wsl.PrepararWslNoBash`: casa, wsl.conf, área do
    titular e Claude Code falsos, sem sudo (o ensaio chama o ajudante direto) e sem rede."""

    def __init__(self):
        from test_host_wsl import BLOCO, DPKG_INSTALADO, VAZIO, montar_raiz
        self.base = Path(tempfile.mkdtemp(prefix="registro-sem-origem-wsl-")).resolve()
        self.skill, self.raiz = montar_raiz(self.base)
        self.m = carregar_preparo(self.skill)
        self.preparar_wsl_sh = self.skill / "assets" / "host" / "wsl" / "preparar-wsl.sh"
        self.home = self.base / "home"
        versoes = self.home / ".local" / "share" / "claude" / "versions"
        versoes.mkdir(parents=True)
        self.binario = versoes / "2.1.302"
        self.binario.write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8", newline=chr(10))
        self.binario.chmod(0o755)
        self.falsos = self.base / "bin-falso"
        self.falsos.mkdir()
        for nome in ("bwrap", "socat", "npm", "corepack"):
            (self.falsos / nome).write_text(VAZIO, encoding="utf-8", newline=chr(10))
            (self.falsos / nome).chmod(0o755)
        (self.falsos / "dpkg-query").write_text(DPKG_INSTALADO, encoding="utf-8", newline=chr(10))
        (self.falsos / "dpkg-query").chmod(0o755)
        (self.base / "tmp").mkdir()
        self.conf = self.base / "tmp" / "wsl.conf"
        self.conf.write_text("[boot]" + chr(10) + "systemd=true" + chr(10) + (chr(10) + BLOCO) * 3, encoding="utf-8",
                             newline=chr(10))
        self.registro = self.raiz / "registry" / "projetos-host.json"

    def limpar(self) -> None:
        for p in sorted(self.base.rglob("*"), reverse=True):  # cópias 0444/0555 da área: o rmtree precisa da escrita
            try:
                if not p.is_symlink():
                    os.chmod(p, 0o700 if p.is_dir() else 0o600)
            except OSError:
                pass
        shutil.rmtree(self.base, ignore_errors=True)

    def preparar(self, projetos, *extra, simular: bool = False) -> subprocess.CompletedProcess:
        from test_host_wsl import rodar_bash, sha
        env = {"HOME": str(self.home), "PATH": str(self.falsos) + os.pathsep + "/usr/bin:/bin",
               "WSL_DISTRO_NAME": "Ensaio"}
        args = ["--raiz", self.raiz]
        for projeto in projetos:
            args += ["--projeto", projeto]
        args += ["--titular", "titular", "--wsl-conf", self.conf, "--python", "/usr/bin/python3", "--claude-versao",
                 "2.1.302", "--claude-sha256", sha(self.binario), "--perfil-windows", "/mnt/c/Users/<usuario>",
                 "--area-raiz", self.base / "area", "--bin", self.base / "bin", "--temp-base", self.base / "tmp",
                 "--sonda-interop-cmd", self.base / "sem-interop", "--sonda-interop-binfmt", self.base / "sem-interop",
                 *extra]
        if simular:
            args.append("--simular")
        return rodar_bash(self.preparar_wsl_sh, *args, env_extra=env)

    def deny(self, projeto: str) -> list:
        perfil = self.base / "area" / "projetos" / projeto / "settings.wsl.json"
        return json.loads(perfil.read_text(encoding="utf-8"))["permissions"]["deny"]

    def planta(self, projeto: str, skill: str) -> None:
        escrever(self.raiz / "projects" / projeto / "data", f".claude/skills/{skill}/SKILL.md", SKILL_MD.format(skill))

    def erros(self, r: subprocess.CompletedProcess) -> list:
        return [linha.strip() for linha in r.stdout.splitlines() if linha.strip().startswith("[erro]")]


@unittest.skipUnless(LINUX, MOTIVO_LINUX)
class NoPreparoDoUbuntu(unittest.TestCase):
    def ensaio(self) -> EnsaioDoPreparo:
        from test_host_wsl import PODE
        if not PODE:
            self.skipTest("o preparar-wsl.sh roda no Linux (bash, flock e /usr/bin/python3)")
        e = EnsaioDoPreparo()
        self.addCleanup(e.limpar)
        return e

    def test_preparar_wsl_com_registrar_aninhadas_continua_recusando_projeto_fora_do_registro(self):  # G19
        e = self.ensaio()
        com_aninhadas(e.raiz)
        lancador = e.base / "bin" / "abrir-fundacao-caso-real"
        for simular in (True, False):
            with self.subTest(simular=simular):
                r = e.preparar(["caso-real"], "--registrar-aninhadas", simular=simular)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)  # o código do script: parou
                erros = e.erros(r)
                self.assertEqual(len(erros), 1, r.stdout)
                for trecho in ("[erro] projeto caso-real: o preparo recusou:", "ainda não está no registro",
                               "registrar-projeto", "--origem", "--sem-origem"):
                    self.assertIn(trecho, erros[0])
                for nome in NOMES_PROIBIDOS:
                    self.assertNotIn(nome, erros[0])
                self.assertIn("Resultado (código 1)", r.stdout.strip().splitlines()[-1])
                self.assertFalse(e.registro.exists())  # o registro não nasceu
                self.assertFalse((e.base / "area" / "projetos" / "caso-real").exists())  # nem a área do projeto
                self.assertFalse(lancador.exists())
        # a contraprova: com a declaração do titular (um comando à parte), o MESMO preparo segue e soma os nomes
        e.m.registrar_projeto(e.raiz, "caso-real", [], sem_origem=True)
        r = e.preparar(["caso-real"], "--registrar-aninhadas")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(e.erros(r), [])
        item = json.loads(e.registro.read_text(encoding="utf-8"))["projetos"]["caso-real"]
        self.assertEqual((item["origens"], item["aninhadas_negadas"]), ([], ["scrapling-juridico"]))
        self.assertIn("Skill(scrapling-juridico)", e.deny("caso-real"))

    def test_ordem_do_preparo_so_o_primeiro_projeto_nega_os_nomes_somados(self):  # G20
        # (1) um projeto soma nomes (lab-a), o outro (caso-real) não soma nada: a ordem decide quem nega
        for ordem, primeiro_nega in ((["caso-real", "lab-a"], False), (["lab-a", "caso-real"], True)):
            with self.subTest(ordem=ordem):
                e = self.ensaio()
                e.planta("lab-a", "squad-b")
                for projeto in ordem:
                    e.m.registrar_projeto(e.raiz, projeto, [], sem_origem=True)
                r = e.preparar(ordem, "--registrar-aninhadas")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual(e.erros(r), [])
                self.assertEqual(e.m.ler_projetos_host(e.raiz)["projetos"]["lab-a"]["aninhadas_negadas"], ["squad-b"])
                self.assertIn("Skill(squad-b)", e.deny("lab-a"))  # quem soma os nomes sempre os nega
                nega = "Skill(squad-b)" in e.deny("caso-real")
                self.assertEqual(nega, primeiro_nega, (ordem, e.deny("caso-real")))  # o limite que a ordem contorna
        # (2) JULG3 D7: os dois projetos somam nomes no mesmo preparo: uma rodada não basta, a segunda (a mesma linha SEM
        # --registrar-aninhadas) deixa os dois perfis negando os nomes dos dois, qualquer que seja a ordem
        for ordem in (["caso-real", "lab-a"], ["lab-a", "caso-real"]):
            with self.subTest(dois_somam=ordem):
                e = self.ensaio()
                e.planta("caso-real", "squad-a")
                e.planta("lab-a", "squad-b")
                for projeto in ordem:
                    e.m.registrar_projeto(e.raiz, projeto, [], sem_origem=True)
                r = e.preparar(ordem, "--registrar-aninhadas")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                primeiro, segundo = ordem
                outro = {"caso-real": "Skill(squad-a)", "lab-a": "Skill(squad-b)"}
                self.assertNotIn(outro[segundo], e.deny(primeiro))  # o primeiro não nega o que o segundo somou
                self.assertIn(outro[primeiro], e.deny(primeiro))
                self.assertIn(outro[segundo], e.deny(segundo))
                self.assertIn(outro[primeiro], e.deny(segundo))  # o segundo já leu o registro com os nomes do primeiro
                r = e.preparar(ordem)  # a segunda rodada: sem --registrar-aninhadas
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual(e.erros(r), [])
                for projeto in ordem:
                    for regra in outro.values():
                        self.assertIn(regra, e.deny(projeto), (ordem, projeto))
                self.assertEqual(e.m.ler_projetos_host(e.raiz)["projetos"]["caso-real"]["aninhadas_negadas"], ["squad-a"])
                self.assertEqual(e.m.ler_projetos_host(e.raiz)["projetos"]["lab-a"]["aninhadas_negadas"], ["squad-b"])


if __name__ == "__main__":
    unittest.main()
