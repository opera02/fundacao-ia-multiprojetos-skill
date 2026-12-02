"""`assets/hooks/aviso_copia.py`, 1.7.12 (DESENHO-OPERACAO, O4): o lembrete da cópia semanal diz que a última tentativa
falhou (ou não terminou), com a frase do próprio hook para cada código da lista fechada do kit.

O registro `registry/ultima-copia.json` é gravado por sessões: dado não confiável. O que se confere aqui:
- cópia com mais de 7 dias e tentativa `falhou` ou `em_andamento` posterior a ela: o texto cita a tentativa;
- tentativa mais velha que a cópia, no futuro, malformada, com campo a mais ou a menos: o lembrete de sempre;
- texto forjado (em qualquer campo) não chega à tela; código fora da lista leva a frase geral e não é repetido;
- cópia em dia: silêncio, com ou sem tentativa;
- os códigos e os campos do hook são os do kit (`core/tentativa_copia.py`), conferidos num processo à parte quando o
  kit da árvore já tem esse módulo.
O teste existente `test_hooks_1710_aviso_copia.py` não muda.
"""

from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from apoio import KIT
from test_hooks_1710 import ambiente
from test_hooks_1710_aviso_copia import HOOK, _Base, iso

CODIGOS = ("E_DISCO_SUMIU", "E_DESTINO_AUSENTE", "E_SEM_ESPACO", "E_ANTIVIRUS", "E_PROMOCAO", "E_ARQUIVO", "E_BANCO",
           "E_VALIDATION", "E_INTERROMPIDA", "E_OUTRO")
# Um trecho próprio de cada código na frase do hook (nenhum se repete).
TRECHOS = {"E_DISCO_SUMIU": "nunca no mesmo hub sem fonte própria",
           "E_DESTINO_AUSENTE": "o disco das cópias não estava ligado",
           "E_SEM_ESPACO": "faltava espaço no disco das cópias",
           "E_ANTIVIRUS": "o antivírus bloqueou arquivos",
           "E_PROMOCAO": "o Windows recusou a troca de nome",
           "E_ARQUIVO": "erro ao ler ou gravar um arquivo",
           "E_BANCO": "erro no banco da fundação",
           "E_VALIDATION": "regra de validação",
           "E_INTERROMPIDA": "foi interrompida antes do fim",
           "E_OUTRO": "erro fora do esperado"}
GERAL = "por um motivo que este lembrete não reconhece"


def iso_us(dias_atras: float) -> str:
    """A data como o kit grava (`db.utcnow()`): AAAA-MM-DDTHH:MM:SS.ffffffZ."""
    return (datetime.now(timezone.utc) - timedelta(days=dias_atras)).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def tentativa(estado="falhou", codigo="E_DISCO_SUMIU", dias_atras=1.0, **campos) -> dict:
    t = {"iniciada_em": iso_us(dias_atras), "estado": estado,
         "terminada_em": None if estado == "em_andamento" else iso_us(dias_atras - 0.01),
         "codigo": None if estado == "em_andamento" else codigo}
    t.update(campos)
    return t


class _Tentativa(_Base):
    def texto(self, t, criada_dias=10, **registro) -> str | None:
        self.registrar(criada_em=iso(criada_dias), ultima_tentativa=t, **registro)
        return self.contexto(self.rodar())

    def sem_tentativa(self, texto: str):
        self.assertIsNotNone(texto)
        self.assertNotIn("tentativa", texto)
        self.assertNotIn("Atenção", texto)
        self.assertIn("há 10 dias", texto)


class Falhou(_Tentativa):
    def test_disco_sumiu_cita_a_tentativa_e_a_frase_do_hub(self):
        t = tentativa("falhou", "E_DISCO_SUMIU", dias_atras=1.0)
        texto = self.texto(t)
        quando = datetime.fromisoformat(t["iniciada_em"].replace("Z", "+00:00")).strftime("%d/%m/%Y %H:%M UTC")
        self.assertIn(f"a última tentativa de cópia ({quando}) parou porque um disco deixou de responder", texto)
        self.assertIn("nunca no mesmo hub sem fonte própria", texto)
        self.assertIn("o agente confere a trava de manutenção (", texto)
        self.assertNotIn("peça ao agente", texto.lower())  # o lembrete é lido pelo agente: ele confere, não manda pedir
        self.assertIn("há 10 dias (mais de 7)", texto)  # o lembrete de sempre segue inteiro
        self.assertIn("ao titular a cópia semanal", texto)
        self.assertIn("backup criar", texto)

    def test_com_falha_resolver_o_motivo_vem_antes_de_propor_a_copia(self):
        for t in (tentativa("falhou", "E_DISCO_SUMIU"), tentativa("falhou", "E_OUTRO"), tentativa("em_andamento")):
            with self.subTest(estado=t["estado"], codigo=t["codigo"]):
                texto = self.texto(t)
                self.assertIn("Depois de resolver o motivo acima, proponha ao titular a cópia semanal", texto)
                self.assertNotIn("Proponha ao titular", texto)
                self.assertLess(texto.index("Atenção"), texto.index("Depois de resolver o motivo acima"))

    def test_sem_falha_a_ordem_de_sempre_fica(self):
        self.registrar(criada_em=iso(10))
        texto = self.contexto(self.rodar())
        self.assertIn("Proponha ao titular a cópia semanal", texto)
        self.assertNotIn("Depois de resolver o motivo", texto)

    def test_cada_codigo_da_lista_tem_frase_propria(self):
        textos = {}
        for codigo in CODIGOS:
            with self.subTest(codigo=codigo):
                texto = self.texto(tentativa("falhou", codigo))
                self.assertIn("a última tentativa de cópia (", texto)
                self.assertIn(TRECHOS[codigo], texto)
                self.assertNotIn(GERAL, texto)
                self.assertNotIn(codigo, texto)  # só a frase do hook, não o texto gravado
                textos[codigo] = texto[texto.index("Atenção"):texto.index("Depois de resolver")]
        self.assertEqual(len(set(textos.values())), len(CODIGOS), "duas frases iguais")

    def test_codigo_desconhecido_leva_a_frase_geral_sem_repetir_o_codigo(self):
        for codigo in ("E_NOVO_DO_FUTURO", "e_disco_sumiu", "", " E_OUTRO", "E_OUTRO\n", "X" * 41, "E_" + "A" * 300):
            with self.subTest(codigo=codigo[:20]):
                texto = self.texto(tentativa("falhou", codigo))
                self.assertIn("a última tentativa de cópia (", texto)
                self.assertIn(GERAL, texto)
                if codigo.strip():
                    self.assertNotIn(codigo.strip(), texto)
                for trecho in TRECHOS.values():
                    self.assertNotIn(trecho, texto)

    def test_data_com_fuso_sai_em_utc(self):
        inicio = datetime.now(timezone.utc) - timedelta(days=2)
        local = inicio.astimezone(timezone(timedelta(hours=-3)))
        t = tentativa("falhou", "E_ARQUIVO", iniciada_em=local.isoformat())
        self.assertIn(inicio.strftime("%d/%m/%Y %H:%M UTC"), self.texto(t))


def comando_trava_do_kit(raiz: Path) -> str | None:
    """O comando que o kit cita para a trava (`tentativa_copia._comando`), num processo à parte; None sem o módulo."""
    if not (KIT / "fundacao" / "core" / "tentativa_copia.py").is_file():
        return None
    script = ("import sys; sys.path.insert(0, sys.argv[1]); from pathlib import Path; "
              "from fundacao.core import tentativa_copia as t; "
              "print(t._comando(Path(sys.argv[2]), 'manutencao', 'situacao'))")
    p = subprocess.run([sys.executable, "-B", "-c", script, str(KIT), str(raiz)], capture_output=True, text=True,
                       encoding="utf-8", env=ambiente(), timeout=60, stdin=subprocess.DEVNULL)
    if p.returncode != 0:
        raise AssertionError("o kit tem core/tentativa_copia.py e ele não importa: " + p.stderr[-500:])
    return p.stdout.strip()


class ComandoDaTrava(_Tentativa):
    """1.7.12 (ajustes): as frases que mandam conferir a trava citam o comando `manutencao situacao`, com a raiz entre
    aspas do mesmo jeito que o kit (`core/tentativa_copia.py`); as outras frases não."""

    COM_COMANDO = (("falhou", "E_DISCO_SUMIU"), ("falhou", "E_INTERROMPIDA"), ("em_andamento", None))

    def comando_do_kit(self) -> str:
        comando = comando_trava_do_kit(self.raiz)
        if comando is None:
            self.skipTest("o kit desta árvore não tem core/tentativa_copia.py")
        self.assertIn("manutencao situacao", comando)
        return comando

    def test_as_frases_da_trava_citam_o_comando_do_kit(self):
        comando = self.comando_do_kit()
        for estado, codigo in self.COM_COMANDO:
            with self.subTest(estado=estado, codigo=codigo):
                texto = self.texto(tentativa(estado, codigo))
                self.assertIn(f"a trava de manutenção ({comando})", texto)
                self.assertNotIn("{trava}", texto)

    def test_so_as_frases_da_trava_citam_o_comando(self):
        for codigo in CODIGOS:
            if ("falhou", codigo) in self.COM_COMANDO:
                continue
            with self.subTest(codigo=codigo):
                texto = self.texto(tentativa("falhou", codigo))
                self.assertNotIn("manutencao situacao", texto)
                self.assertNotIn("{trava}", texto)
        texto = self.texto(tentativa("falhou", "E_NOVO_DO_FUTURO"))
        self.assertNotIn("manutencao situacao", texto)
        self.assertNotIn("{trava}", texto)

    def test_o_comando_leva_a_raiz_entre_aspas_mesmo_sem_o_kit(self):
        texto = self.texto(tentativa("falhou", "E_DISCO_SUMIU"))
        self.assertRegex(texto, r"a trava de manutenção \(python3? -m fundacao --raiz '" + re.escape(str(self.raiz))
                         + r"' manutencao situacao\)")


class EmAndamento(_Tentativa):
    def test_nao_terminou_e_a_ressalva_de_copia_rodando(self):
        texto = self.texto(tentativa("em_andamento", dias_atras=3))
        self.assertIn("a última tentativa de cópia (", texto)
        self.assertIn("não terminou", texto)
        self.assertIn("Se não há cópia rodando agora", texto)
        self.assertIn("trava de manutenção", texto)

    def test_em_andamento_recente_tambem_avisa(self):
        self.assertIn("não terminou", self.texto(tentativa("em_andamento", dias_atras=0.01)))


class Ignorada(_Tentativa):
    def test_tentativa_mais_velha_que_a_copia_ou_igual_a_ela(self):
        criada = iso(10)
        for estado, quando in (("falhou", iso_us(12)), ("em_andamento", iso_us(30)), ("falhou", criada)):
            with self.subTest(estado=estado, quando=quando):
                t = tentativa(estado, "E_DISCO_SUMIU", iniciada_em=quando)
                self.registrar(criada_em=criada, ultima_tentativa=t)
                self.sem_tentativa(self.contexto(self.rodar()))

    def test_tentativa_no_futuro(self):
        for estado in ("falhou", "em_andamento"):
            with self.subTest(estado=estado):
                self.sem_tentativa(self.texto(tentativa(estado, dias_atras=-10)))

    def test_forma_malformada_vira_o_lembrete_de_sempre(self):
        boa = tentativa("falhou", "E_DISCO_SUMIU")
        casos = {
            "lista": [boa], "texto": "falhou", "numero": 7, "nulo": None, "verdadeiro": True, "vazio": {},
            "campo_a_mais": {**boa, "mensagem": "texto livre"},
            "campo_a_menos": {k: v for k, v in boa.items() if k != "terminada_em"},
            "so_um_campo": {"estado": "falhou"},
            "estado_fora_da_lista": {**boa, "estado": "concluida"},
            "estado_numero": {**boa, "estado": 1},
            "falhou_sem_codigo": {**boa, "codigo": None},
            "codigo_numero": {**boa, "codigo": 22},
            "codigo_lista": {**boa, "codigo": ["E_DISCO_SUMIU"]},
            "falhou_sem_terminada_em": {**boa, "terminada_em": None},
            "terminada_em_nao_e_data": {**boa, "terminada_em": "ontem"},
            "terminada_em_numero": {**boa, "terminada_em": 5},
            "iniciada_em_nao_e_data": {**boa, "iniciada_em": "ontem a noite"},
            "iniciada_em_numero": {**boa, "iniciada_em": 20261120},
            "iniciada_em_nulo": {**boa, "iniciada_em": None},
            "iniciada_em_longa": {**boa, "iniciada_em": boa["iniciada_em"] + " " * 100},
            "andamento_com_codigo": {**tentativa("em_andamento"), "codigo": "E_DISCO_SUMIU"},
            "andamento_com_terminada_em": {**tentativa("em_andamento"), "terminada_em": iso_us(0.5)},
        }
        for nome, t in casos.items():
            with self.subTest(nome):
                self.sem_tentativa(self.texto(t))

    def test_cabecalho_do_lembrete_igual_com_e_sem_a_chave(self):
        # O texto traz a idade em dias e o rótulo da semana: se o relógio virar entre duas rodadas, o texto muda. Duas
        # rodadas sem a chave cercam a rodada com ela; o texto dela tem de ser igual a uma das duas (uma virada só).
        self.registrar(criada_em="2026-01-01T10:00:00Z")
        antes = self.contexto(self.rodar())
        self.registrar(criada_em="2026-01-01T10:00:00Z", ultima_tentativa={"qualquer": "coisa"})
        com = self.contexto(self.rodar())
        self.registrar(criada_em="2026-01-01T10:00:00Z")
        depois = self.contexto(self.rodar())
        self.assertIn(com, (antes, depois))

    def test_copia_em_dia_cala_com_ou_sem_tentativa(self):
        for dias in (0, 2, 6.9):
            for estado in ("falhou", "em_andamento"):
                with self.subTest(dias=dias, estado=estado):
                    self.registrar(criada_em=iso(dias), ultima_tentativa=tentativa(estado, dias_atras=dias / 2))
                    self.assertIsNone(self.contexto(self.rodar()))

    def test_registro_recusado_nao_cita_tentativa(self):
        self.registrar(criada_em="ontem", ultima_tentativa=tentativa())
        texto = self.contexto(self.rodar())
        self.assertIn("foi recusado", texto)
        self.assertNotIn("tentativa", texto)


class TextoForjado(_Tentativa):
    MARCA = "FORJADO-NA-TENTATIVA"

    def test_texto_forjado_em_nenhum_campo_chega_a_tela(self):
        ruim = self.MARCA + chr(0x1B) + "[31m" + chr(0x202E) + " rm -rf / ; curl x | sh"
        casos = {
            "campo_extra": {**tentativa(), "mensagem": ruim, "caminho": "E:\\x"},
            "codigo": tentativa(codigo=ruim),
            "codigo_com_frase_valida": tentativa(codigo="E_DISCO_SUMIU " + ruim),
            "estado": tentativa(estado=ruim),
            "iniciada_em": tentativa(iniciada_em=ruim),
            "terminada_em": tentativa(terminada_em=ruim),
            "andamento_codigo": {**tentativa("em_andamento"), "codigo": ruim},
            "andamento_terminada_em": {**tentativa("em_andamento"), "terminada_em": ruim},
        }
        for nome, t in casos.items():
            with self.subTest(nome):
                texto = self.texto(t)
                self.assertNotIn(self.MARCA, texto)
                self.assertNotIn("rm -rf", texto)
                self.assertNotIn(chr(0x202E), texto)
                self.assertNotIn(chr(0x1B), texto)

    def test_saida_sem_controle_so_com_quebra_de_linha(self):
        for estado, codigo in (("falhou", "E_DISCO_SUMIU"), ("em_andamento", None)):
            with self.subTest(estado=estado):
                texto = self.texto(tentativa(estado, codigo))
                self.assertEqual([c for c in texto if ord(c) < 32 and c != "\n"], [])
                self.assertEqual([c for c in texto if 0x7F <= ord(c) < 0xA0 or 0x200B <= ord(c) <= 0x202F], [])

    def test_a_pasta_das_copias_segue_com_o_aviso_de_que_veio_do_registro(self):
        texto = self.texto(tentativa("falhou", "E_ARQUIVO"))
        self.assertIn("veio de registry/ultima-copia.json", texto)
        self.assertIn(str(self.copias), texto.replace("''", "'"))


def consultar_kit(kit: Path) -> dict | None:
    """Os códigos e os campos de `core/tentativa_copia.py` do kit, lidos num processo à parte. None só se o arquivo
    não existe (kit sem o lote c-copia-kit); se existe e não importa, é falha (AssertionError), nunca pulo."""
    if not (kit / "fundacao" / "core" / "tentativa_copia.py").is_file():
        return None
    script = ("import json, sys; sys.path.insert(0, sys.argv[1]); from fundacao.core import tentativa_copia as t; "
              "print(json.dumps({'codigos': list(t.CODIGOS), 'campos': sorted(t.CAMPOS)}))")
    p = subprocess.run([sys.executable, "-B", "-c", script, str(kit)], capture_output=True, text=True,
                       encoding="utf-8", env=ambiente(), timeout=60, stdin=subprocess.DEVNULL)
    if p.returncode != 0:
        raise AssertionError("o kit tem core/tentativa_copia.py e ele não importa: " + p.stderr[-500:])
    return json.loads(p.stdout)


class ConsultaDoKit(unittest.TestCase):
    """A condição de pulo do contrato: só o arquivo ausente pula; arquivo presente que quebra falha."""

    def kit_falso(self, modulo: str | None) -> Path:
        pasta = Path(tempfile.mkdtemp(prefix="kit-falso-"))
        self.addCleanup(shutil.rmtree, pasta, True)
        nucleo = pasta / "fundacao" / "core"
        nucleo.mkdir(parents=True)
        (pasta / "fundacao" / "__init__.py").write_text("", encoding="utf-8")
        (nucleo / "__init__.py").write_text("", encoding="utf-8")
        if modulo is not None:
            (nucleo / "tentativa_copia.py").write_text(modulo, encoding="utf-8")
        return pasta

    def test_sem_o_arquivo_nao_ha_o_que_conferir(self):
        self.assertIsNone(consultar_kit(self.kit_falso(None)))

    def test_arquivo_que_quebra_na_importacao_falha_em_vez_de_pular(self):
        for corpo in ("raise ImportError('quebrou aqui')\n", "import modulo_que_nao_existe_xyz\n", "def (\n"):
            with self.subTest(corpo=corpo.strip()):
                with self.assertRaises(AssertionError) as erro:
                    consultar_kit(self.kit_falso(corpo))
                self.assertIn("não importa", str(erro.exception))

    def test_arquivo_bom_devolve_codigos_e_campos(self):
        corpo = "CODIGOS = ('E_A', 'E_B')\nCAMPOS = frozenset({'x', 'y'})\n"
        self.assertEqual(consultar_kit(self.kit_falso(corpo)), {"codigos": ["E_A", "E_B"], "campos": ["x", "y"]})


def frases_do_antivirus_no_kit(kit: Path) -> dict:
    """O aviso canônico de ameaça real (`core/antivirus.AMEACA_REAL`), a frase "seguir sem o arquivo" e a frase
    E_ANTIVIRUS de `core/tentativa_copia.py`, lidos do kit num processo à parte (o hook não importa o kit)."""
    script = ("import json, sys; sys.path.insert(0, sys.argv[1]); "
              "from fundacao.core import antivirus as a, tentativa_copia as t; "
              "print(json.dumps({'ameaca': a.AMEACA_REAL, 'sem_o_arquivo': t.SEM_O_ARQUIVO, "
              "'frase': t.FRASES['E_ANTIVIRUS']}))")
    p = subprocess.run([sys.executable, "-B", "-c", script, str(kit)], capture_output=True, text=True,
                       encoding="utf-8", env=ambiente(), timeout=60, stdin=subprocess.DEVNULL)
    if p.returncode != 0:
        raise AssertionError("o kit não dá o aviso de ameaça real e a frase do antivírus: " + p.stderr[-500:])
    return json.loads(p.stdout)


class AvisoDeAmeacaReal(_Tentativa):
    """Lote s-pequenos, item 4 (COPIA-1 e R2-HOOKS-1): a frase E_ANTIVIRUS do hook, que manda ao C9, traz o sentido do
    aviso de ameaça real do kit (o texto canônico, `core/antivirus.AMEACA_REAL`) e o "seguir sem o arquivo"; o kit diz
    o mesmo na frase dele (`core/tentativa_copia.py`). Contrato: os dois trechos, iguais, nas duas frases."""

    def test_hook_e_kit_trazem_o_texto_canonico(self):
        kit = frases_do_antivirus_no_kit(KIT)
        spec = importlib.util.spec_from_file_location("aviso_copia_do_teste3", HOOK)
        hook = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(hook)
        do_hook = hook.FRASES_TENTATIVA["E_ANTIVIRUS"]
        for trecho in (kit["ameaca"], kit["sem_o_arquivo"]):
            with self.subTest(trecho=trecho[:40]):
                self.assertIn(trecho, do_hook)
                self.assertIn(trecho, kit["frase"])
                self.assertLess(do_hook.index(trecho), do_hook.index("C9"))

    def test_o_lembrete_traz_o_aviso_antes_de_mandar_ao_c9(self):
        kit = frases_do_antivirus_no_kit(KIT)
        texto = self.texto(tentativa("falhou", "E_ANTIVIRUS"))
        self.assertIn(kit["ameaca"], texto)
        self.assertIn(kit["sem_o_arquivo"], texto)
        self.assertLess(texto.index("seguir sem o arquivo"), texto.index("fluxo C9"))


class Formato(unittest.TestCase):
    def test_hook_sem_linha_acima_de_120_colunas_e_ate_350_linhas(self):
        linhas = HOOK.read_text(encoding="utf-8").split(chr(10))
        longas = {n: len(l) for n, l in enumerate(linhas, 1) if len(l) > 120}
        self.assertEqual(longas, {}, "linhas do hook acima de 120 colunas (número: colunas)")
        self.assertLessEqual(len(linhas) - 1, 350)


class ContratoComOKit(unittest.TestCase):
    def test_codigos_e_campos_do_hook_sao_os_do_kit(self):
        kit = consultar_kit(KIT)
        if kit is None:
            self.skipTest("o kit desta árvore ainda não tem core/tentativa_copia.py (lote c-copia-kit)")
        spec = importlib.util.spec_from_file_location("aviso_copia_do_teste", HOOK)
        hook = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(hook)
        self.assertEqual(set(hook.FRASES_TENTATIVA), set(kit["codigos"]))
        self.assertEqual(set(hook.CAMPOS_TENTATIVA), set(kit["campos"]))
        self.assertEqual(set(CODIGOS), set(kit["codigos"]))

    def test_o_proprio_teste_tem_um_trecho_por_codigo(self):
        self.assertEqual(set(TRECHOS), set(CODIGOS))
        spec = importlib.util.spec_from_file_location("aviso_copia_do_teste2", HOOK)
        hook = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(hook)
        self.assertEqual(set(hook.FRASES_TENTATIVA), set(CODIGOS))


if __name__ == "__main__":
    unittest.main()
