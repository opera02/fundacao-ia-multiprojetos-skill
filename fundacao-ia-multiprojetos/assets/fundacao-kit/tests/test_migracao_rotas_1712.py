"""Migração da política de rotas de /1 para /2 (1.7.12, lote ROT-R1). Fundação temporária de ensaio, dados fictícios,
adaptadores espiões: nenhum provedor é chamado e nenhuma fundação viva é tocada."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from helpers import FoundationTestCase

from fundacao import __main__ as principal
from fundacao import cli_rotas
from fundacao.core import migracao_rotas, politica_rotas
from fundacao.core.contracts import ValidationError
from fundacao.core.migracao_rotas import NOTA, aplicar, desfazer, plano, simular, texto_migrado
from fundacao.core.politica_rotas import validar_politica
from fundacao.core.routing import DEFAULT_POLICY, DESVIO_IGNORADO, load_policy

DATA = "2026-11-10"
TITULAR = "titular-ensaio"


def sha(bruto: bytes) -> str:
    return hashlib.sha256(bruto).hexdigest()


def politica_da_fundacao() -> dict:
    """Formato da política da fundação deste PC: /1, titular, teto de chamadas e desvio da rota sigilosa."""
    p = copy.deepcopy(DEFAULT_POLICY)
    p["titular"] = TITULAR
    p["observacao"] = "texto livre do titular"
    p["routes"]["cli_assinatura"]["max_calls"] = 12
    p["task_routes"]["sigiloso"] = ["cli_assinatura", "local"]
    return p


class Base(FoundationTestCase):
    def setUp(self):
        super().setUp()
        self.arquivo = self.root / "registry" / "route_policy.json"
        self.gravar(politica_da_fundacao())

    def gravar(self, politica: dict) -> bytes:
        bruto = (json.dumps(politica, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        self.arquivo.write_bytes(bruto)
        return bruto

    def evidencias(self) -> list[str]:
        pasta = self.root / "evidence" / "provedores"
        return sorted(p.name for p in pasta.glob("*.json")) if pasta.is_dir() else []


class TestTextoMigrado(Base):
    def test_so_o_formato_e_a_observacao_mudam(self):
        antiga = politica_da_fundacao()
        nova = json.loads(texto_migrado(antiga))
        self.assertEqual(nova["schema_version"], "fundacao.route/2")
        self.assertEqual(nova["observacao"], "texto livre do titular " + NOTA)
        for chave in ("titular", "routes", "task_routes"):
            self.assertEqual(nova[chave], antiga[chave])
        self.assertNotIn("task_models", nova)
        self.assertEqual(validar_politica(nova), [])
        self.assertEqual(list(nova), list(antiga))  # a ordem das chaves não muda

    def test_sem_observacao_a_nota_entra_e_nao_se_repete(self):
        p = politica_da_fundacao()
        del p["observacao"]
        self.assertEqual(json.loads(texto_migrado(p))["observacao"], NOTA)
        p["observacao"] = NOTA
        self.assertEqual(json.loads(texto_migrado(p))["observacao"], NOTA)

    def test_so_o_1_valido_migra(self):
        ja_no_2 = politica_da_fundacao()
        ja_no_2["schema_version"] = "fundacao.route/2"
        invalida = politica_da_fundacao()
        invalida["routes"]["api_paga"]["enabled"] = "false"
        for ruim in (ja_no_2, invalida, [], {"schema_version": "outra"}):
            with self.subTest(ruim=str(ruim)[:40]):
                with self.assertRaises(ValidationError):
                    texto_migrado(ruim)


class TestSimulacao(Base):
    def test_simulacao_nao_grava_a_politica_mostra_tudo_e_grava_a_evidencia(self):
        antes = self.arquivo.read_bytes()
        r = simular(self.root, data=DATA)
        self.assertEqual(self.arquivo.read_bytes(), antes)
        self.assertEqual((r["estado"], r["equivalente"], r["problemas"], r["despachos"]), ("simulada", True, [], 0))
        self.assertEqual(r["sha256_atual"], sha(antes))
        self.assertEqual(r["sha256_novo"], sha(r["texto_novo"].encode("utf-8")))
        self.assertNotEqual(r["sha256_atual"], r["sha256_novo"])
        self.assertEqual(r["validacao_do_novo"], [])
        self.assertIn("fundacao.route/2", r["texto_novo"])
        self.assertTrue(any("SHA-256 da política muda" in a for a in r["avisos"]))
        self.assertEqual(r["triagem_antes"]["tipos"], r["triagem_depois"]["tipos"])
        self.assertEqual(sorted(r["triagem_antes"]["tipos"]), ["default", "sigiloso"])
        self.assertEqual(r["evidencia"], f"evidence/provedores/migracao-politica-{DATA}.json")
        registro = json.loads((self.root / r["evidencia"]).read_text(encoding="utf-8"))
        self.assertEqual((registro["schema_version"], registro["estado"]), ("fundacao.migracao_rotas/1", "simulada"))
        self.assertNotIn("bytes_atuais", registro)
        self.assertEqual(self.evidencias(), [f"migracao-politica-{DATA}.json"])

    def test_triagem_mostra_rota_desligada_titular_e_desvio_sigiloso_ignorado(self):
        tipos = simular(self.root, data=DATA)["triagem_antes"]["tipos"]
        motivos = dict(tipos["default"]["titular"])
        self.assertEqual(motivos["cli_assinatura"], "rota desabilitada na política")
        self.assertEqual(tipos["sigiloso"]["alvos"], ["local"])  # a DECISAO-003 sem aceite assinado: só local
        self.assertIn(["cli_assinatura", "desvio da rota sigilosa sem decisão assinada: ignorado"],
                      tipos["sigiloso"]["titular"])

    def test_rota_ligada_com_teto_e_restrita_ao_titular_na_triagem_dos_dois_lados(self):
        p = politica_da_fundacao()
        p["routes"]["cli_assinatura"]["enabled"] = True
        self.gravar(p)
        r = simular(self.root, data=DATA)
        self.assertTrue(r["equivalente"])
        default = r["triagem_depois"]["tipos"]["default"]
        self.assertEqual(dict(default["titular"])["cli_assinatura"], "ok")
        self.assertEqual(dict(default["outra_pessoa"])["cli_assinatura"], "rota restrita ao titular")
        self.assertEqual(r["despachos"], 0)

    def test_desvio_aprovado_pelo_hash_antigo_perde_o_efeito_e_a_migracao_recusa(self):
        antigo = sha(self.arquivo.read_bytes())
        with mock.patch.object(politica_rotas, "hashes_decididos", return_value={antigo}):
            with self.assertRaises(ValidationError) as ctx:
                simular(self.root, data=DATA)
        self.assertIn("sigiloso", str(ctx.exception))
        self.assertEqual(ctx.exception.details["tipos_diferentes"], ["sigiloso"])
        self.assertEqual(sha(self.arquivo.read_bytes()), antigo)
        self.assertEqual(self.evidencias(), [f"migracao-politica-{DATA}.json"])
        registro = json.loads((self.root / ctx.exception.details["evidencia"]).read_text(encoding="utf-8"))
        self.assertEqual(registro["estado"], "recusada")

    def test_mudanca_alem_do_formato_e_recusada_na_simulacao_e_na_aplicacao(self):
        antes = self.arquivo.read_bytes()

        original = migracao_rotas.texto_migrado

        def com_rota_ligada(politica):
            nova = json.loads(original(politica))
            nova["routes"]["cli_assinatura"]["enabled"] = True
            return (json.dumps(nova, ensure_ascii=False, indent=2) + "\n").encode("utf-8")

        with mock.patch.object(migracao_rotas, "texto_migrado", com_rota_ligada):
            p = plano(self.root)
            self.assertFalse(p["equivalente"])
            self.assertTrue(any("algo além do formato" in x for x in p["problemas"]))
            self.assertIn("default", p["tipos_diferentes"])
            with self.assertRaises(ValidationError):
                simular(self.root, data=DATA)
            with self.assertRaises(ValidationError):
                aplicar(self.root, sha(antes), data=DATA)
        self.assertEqual(self.arquivo.read_bytes(), antes)
        self.assertFalse((self.root / "evidence" / "provedores" / "preparo").exists())

    def test_politica_que_e_ligacao_simbolica_nao_migra(self):  # só roda onde há permissão para criar a ligação
        alvo = self.root / "registry" / "alvo-da-ligacao.json"
        alvo.write_bytes(self.arquivo.read_bytes())
        self.arquivo.unlink()
        try:
            os.symlink(alvo, self.arquivo)
        except (OSError, NotImplementedError):
            self.skipTest("sem permissão para criar ligação simbólica (Windows sem privilégio)")
        with self.assertRaises(ValidationError):
            simular(self.root, data=DATA)
        with self.assertRaises(ValidationError):
            aplicar(self.root, sha(alvo.read_bytes()), data=DATA)

    def test_sem_arquivo_de_politica_nao_ha_o_que_migrar(self):
        self.arquivo.unlink()
        with self.assertRaises(ValidationError):
            simular(self.root, data=DATA)


class TestAplicarEDesfazer(Base):
    def test_aplicar_troca_guarda_a_referencia_e_registra(self):
        antes = self.arquivo.read_bytes()
        r = simular(self.root, data=DATA)
        resultado = aplicar(self.root, r["sha256_atual"], data=DATA)
        depois = self.arquivo.read_bytes()
        self.assertEqual((resultado["estado"], resultado["sha256_antes"], resultado["sha256_depois"]),
                         ("aplicada", sha(antes), sha(depois)))
        self.assertEqual(sha(depois), r["sha256_novo"])
        self.assertEqual(json.loads(depois)["schema_version"], "fundacao.route/2")
        ref = self.root / resultado["referencia"]["arquivo"]
        self.assertEqual(ref.name, f"route_policy.{DATA}-antes-v2.json")
        self.assertEqual(ref.read_bytes(), antes)
        registro = json.loads((self.root / resultado["evidencia"]).read_text(encoding="utf-8"))
        self.assertEqual((registro["estado"], registro["referencia"]["sha256"], registro["sha256_novo"]),
                         ("aplicada", sha(antes), sha(depois)))
        self.assertEqual([p.name for p in (self.root / "registry").glob(".route_policy*")], [])  # sem temporário
        carregada = load_policy(self.root)  # o roteador lê a política nova e a validação passa
        self.assertEqual(carregada["schema_version"], "fundacao.route/2")
        self.assertEqual(carregada["routes"], politica_da_fundacao()["routes"])

    def test_hash_esperado_ausente_malformado_ou_velho_recusa_sem_gravar(self):
        antes = self.arquivo.read_bytes()
        for ruim in (None, "", "abc", "g" * 64, sha(b"outra coisa")):
            with self.subTest(ruim=ruim):
                with self.assertRaises(ValidationError):
                    aplicar(self.root, ruim, data=DATA)
        self.assertEqual(self.arquivo.read_bytes(), antes)
        self.assertFalse((self.root / "evidence" / "provedores" / "preparo").exists())

    def test_arquivo_que_mudou_entre_a_simulacao_e_a_aplicacao_recusa(self):
        mostrado = simular(self.root, data=DATA)["sha256_atual"]
        p = politica_da_fundacao()
        p["routes"]["cli_assinatura"]["max_calls"] = 13  # outra sessão editou
        mudado = self.gravar(p)
        with self.assertRaises(ValidationError) as ctx:
            aplicar(self.root, mostrado, data=DATA)
        self.assertIn("mudou desde a simulação", str(ctx.exception))
        self.assertEqual(self.arquivo.read_bytes(), mudado)

    def test_aplicar_de_novo_recusa_porque_ja_esta_no_2(self):
        r = simular(self.root, data=DATA)
        aplicar(self.root, r["sha256_atual"], data=DATA)
        with self.assertRaises(ValidationError):
            aplicar(self.root, sha(self.arquivo.read_bytes()), data=DATA)

    def test_desfazer_restaura_os_bytes_de_antes_e_registra(self):
        antes = self.arquivo.read_bytes()
        r = aplicar(self.root, simular(self.root, data=DATA)["sha256_atual"], data=DATA)
        d = desfazer(self.root, self.root / r["referencia"]["arquivo"], data=DATA)
        self.assertEqual(self.arquivo.read_bytes(), antes)
        self.assertEqual((d["estado"], d["sha256_restaurado"]), ("desfeita", sha(antes)))
        self.assertEqual(json.loads((self.root / d["evidencia"]).read_text(encoding="utf-8"))["estado"], "desfeita")
        self.assertEqual(json.loads(self.arquivo.read_text(encoding="utf-8"))["schema_version"], "fundacao.route/1")
        self.assertEqual(sorted(x for x in self.evidencias() if x.startswith("migracao-politica-")),
                         [f"migracao-politica-{DATA}-aplicada.json", f"migracao-politica-{DATA}-desfeita.json",
                          f"migracao-politica-{DATA}.json"])
        aplicar(self.root, sha(antes), data=DATA)  # migrar de novo no mesmo dia não sobrescreve nada
        self.assertIn(f"migracao-politica-{DATA}-aplicada-2.json", self.evidencias())

    def test_desfazer_recusa_referencia_que_nao_confere_ou_fora_da_pasta_de_preparo(self):
        r = aplicar(self.root, simular(self.root, data=DATA)["sha256_atual"], data=DATA)
        depois = self.arquivo.read_bytes()
        ref = self.root / r["referencia"]["arquivo"]
        adulterada = ref.parent / "route_policy.adulterada.json"
        adulterada.write_bytes(ref.read_bytes().replace(b"12", b"99"))
        fora = self.root / "registry" / "copia-fora.json"
        fora.write_bytes(ref.read_bytes())
        for ruim in (adulterada, fora, ref.parent / "nao-existe.json", self.root / "..", ref.parent):
            with self.subTest(ruim=str(ruim)):
                with self.assertRaises(ValidationError):
                    desfazer(self.root, ruim, data=DATA)
        self.assertEqual(self.arquivo.read_bytes(), depois)

    def test_desfazer_recusa_se_a_politica_mudou_depois_da_migracao(self):
        r = aplicar(self.root, simular(self.root, data=DATA)["sha256_atual"], data=DATA)
        nova = json.loads(self.arquivo.read_text(encoding="utf-8"))
        nova["routes"]["cli_assinatura"]["max_calls"] = 5
        mudada = self.gravar(nova)
        with self.assertRaises(ValidationError) as ctx:
            desfazer(self.root, self.root / r["referencia"]["arquivo"], data=DATA)
        self.assertIn("não é a que a migração gravou", str(ctx.exception))
        self.assertEqual(self.arquivo.read_bytes(), mudada)


class TestParidadeComLoadPolicy(Base):
    """A triagem repete o efeito do desvio sigiloso de `routing.load_policy`: as duas têm de dar a mesma política
    para os mesmos bytes, com e sem aceite vigente (se o `load_policy` mudar, estes testes acusam)."""

    def efetiva_e_carregada(self, aceita: bool):
        bruto = self.arquivo.read_bytes()
        aprovados = {sha(bruto)} if aceita else set()
        with mock.patch.object(politica_rotas, "hashes_decididos", return_value=aprovados):
            return (migracao_rotas._politica_efetiva(self.root, json.loads(bruto), sha(bruto)),
                    load_policy(self.root))

    def test_com_desvio_sem_aceite_as_duas_ignoram_a_ordem_local(self):
        efetiva, carregada = self.efetiva_e_carregada(aceita=False)
        self.assertEqual(efetiva, carregada)
        self.assertIn(DESVIO_IGNORADO, carregada)
        self.assertEqual(carregada["task_routes"]["sigiloso"], DEFAULT_POLICY["task_routes"]["sigiloso"])

    def test_com_desvio_e_aceite_vigente_as_duas_mantem_a_ordem_local(self):
        efetiva, carregada = self.efetiva_e_carregada(aceita=True)
        self.assertEqual(efetiva, carregada)
        self.assertNotIn(DESVIO_IGNORADO, carregada)
        self.assertEqual(carregada["task_routes"]["sigiloso"], ["cli_assinatura", "local"])

    def test_sem_desvio_as_duas_nao_mudam_nada(self):
        p = politica_da_fundacao()
        p["task_routes"]["sigiloso"] = list(DEFAULT_POLICY["task_routes"]["sigiloso"])
        self.gravar(p)
        for aceita in (False, True):
            with self.subTest(aceita=aceita):
                efetiva, carregada = self.efetiva_e_carregada(aceita)
                self.assertEqual(efetiva, carregada)
                self.assertNotIn(DESVIO_IGNORADO, carregada)

    def test_a_politica_ja_migrada_para_o_2_tambem_casa(self):
        self.arquivo.write_bytes(texto_migrado(politica_da_fundacao()))
        for aceita in (False, True):
            with self.subTest(aceita=aceita):
                efetiva, carregada = self.efetiva_e_carregada(aceita)
                self.assertEqual(efetiva, carregada)
                self.assertEqual(carregada["schema_version"], "fundacao.route/2")

    def test_a_comparacao_acusa_uma_divergencia(self):
        """Prova de sensibilidade: se a triagem deixasse de ignorar o desvio, a comparação teria de falhar."""
        with mock.patch.object(migracao_rotas, "desvio_sem_decisao", return_value=None):
            efetiva, carregada = self.efetiva_e_carregada(aceita=False)
        self.assertNotEqual(efetiva, carregada)


class TestEvidenciaNaoSobrescreve(Base):
    def recusar(self, funcao):
        original = migracao_rotas.texto_migrado

        def com_rota_ligada(politica):
            nova = json.loads(original(politica))
            nova["routes"]["cli_assinatura"]["enabled"] = True
            return (json.dumps(nova, ensure_ascii=False, indent=2) + "\n").encode("utf-8")

        with mock.patch.object(migracao_rotas, "texto_migrado", com_rota_ligada):
            with self.assertRaises(ValidationError) as ctx:
                funcao()
        return ctx.exception.details["evidencia"]

    def estado(self, nome: str) -> str:
        return json.loads((self.root / "evidence" / "provedores" / nome).read_text(encoding="utf-8"))["estado"]

    def test_duas_simulacoes_no_mesmo_dia_ficam_em_dois_arquivos(self):
        primeira, segunda = simular(self.root, data=DATA)["evidencia"], simular(self.root, data=DATA)["evidencia"]
        self.assertEqual((primeira, segunda), (f"evidence/provedores/migracao-politica-{DATA}.json",
                                               f"evidence/provedores/migracao-politica-{DATA}-2.json"))

    def test_a_recusa_da_simulacao_nao_apaga_a_simulacao_do_mesmo_dia(self):
        simular(self.root, data=DATA)
        recusada = self.recusar(lambda: simular(self.root, data=DATA))
        self.assertEqual(recusada, f"evidence/provedores/migracao-politica-{DATA}-2.json")
        self.assertEqual(self.estado(f"migracao-politica-{DATA}.json"), "simulada")
        self.assertEqual(self.estado(f"migracao-politica-{DATA}-2.json"), "recusada")

    def test_duas_recusas_da_aplicacao_no_mesmo_dia_ficam_em_dois_arquivos(self):
        mostrado = sha(self.arquivo.read_bytes())
        primeira = self.recusar(lambda: aplicar(self.root, mostrado, data=DATA))
        segunda = self.recusar(lambda: aplicar(self.root, mostrado, data=DATA))
        self.assertEqual((primeira, segunda), (f"evidence/provedores/migracao-politica-{DATA}-recusada.json",
                                               f"evidence/provedores/migracao-politica-{DATA}-recusada-2.json"))


class TestConferenciasDaTroca(Base):
    def test_registro_aplicado_sem_o_hash_novo_recusa_pelo_contrato_e_nao_por_traceback(self):
        r = aplicar(self.root, simular(self.root, data=DATA)["sha256_atual"], data=DATA)
        registro = self.root / r["evidencia"]
        dados = json.loads(registro.read_text(encoding="utf-8"))
        del dados["sha256_novo"]
        registro.write_text(json.dumps(dados), encoding="utf-8")
        depois = self.arquivo.read_bytes()
        with self.assertRaises(ValidationError):
            desfazer(self.root, self.root / r["referencia"]["arquivo"], data=DATA)
        self.assertEqual(self.arquivo.read_bytes(), depois)

    def test_desfazer_reconfere_a_politica_logo_antes_de_trocar(self):
        r = aplicar(self.root, simular(self.root, data=DATA)["sha256_atual"], data=DATA)
        outra = json.loads(self.arquivo.read_text(encoding="utf-8"))
        outra["routes"]["cli_assinatura"]["max_calls"] = 5
        escrito, original = [], migracao_rotas.validar_politica

        def valida_e_outra_sessao_edita(politica):
            escrito.append(self.gravar(outra))  # a edição cai entre a conferência e a troca
            return original(politica)

        with mock.patch.object(migracao_rotas, "validar_politica", valida_e_outra_sessao_edita):
            with self.assertRaises(ValidationError) as ctx:
                desfazer(self.root, self.root / r["referencia"]["arquivo"], data=DATA)
        self.assertIn("mudou", str(ctx.exception))
        self.assertEqual(self.arquivo.read_bytes(), escrito[0])  # a edição da outra sessão não foi pisada

    def gravar_estragado(self, so_a_primeira: bool):
        original, vezes = migracao_rotas._gravar, []

        def estraga(destino, dados):
            if destino.name == "route_policy.json":
                vezes.append(1)
                if not so_a_primeira or len(vezes) == 1:
                    dados = b"lixo"
            original(destino, dados)

        return mock.patch.object(migracao_rotas, "_gravar", estraga)

    def test_aplicar_que_estragou_e_restaurou_diz_que_restaurou(self):
        antes = self.arquivo.read_bytes()
        with self.gravar_estragado(so_a_primeira=True):
            with self.assertRaises(ValidationError) as ctx:
                aplicar(self.root, sha(antes), data=DATA)
        self.assertIn("restaurada a de antes", str(ctx.exception))
        self.assertEqual(self.arquivo.read_bytes(), antes)

    def test_aplicar_que_nao_conseguiu_restaurar_nao_diz_que_restaurou(self):
        antes = self.arquivo.read_bytes()
        with self.gravar_estragado(so_a_primeira=False):
            with self.assertRaises(ValidationError) as ctx:
                aplicar(self.root, sha(antes), data=DATA)
        texto = str(ctx.exception)
        self.assertNotIn("restaurada a de antes", texto)
        self.assertIn("não foi possível restaurar", texto)
        self.assertIn("route_policy." + DATA + "-antes-v2.json", texto)  # onde está a cópia de antes


class TestDesfazerRecusaRegistroForjado(Base):
    """ROTAS-2: o desfazer confere que o registro é o da migração e que a referência é a política de antes."""

    def aplicada(self):
        r = aplicar(self.root, simular(self.root, data=DATA)["sha256_atual"], data=DATA)
        return self.root / r["referencia"]["arquivo"], self.root / r["evidencia"]

    def forjar(self, ref: Path, registro: Path, conteudo: bytes, **campos) -> dict:
        """Troca a referência por `conteudo` e reescreve o registro com o hash dela (e `campos` por cima)."""
        ref.write_bytes(conteudo)
        dados = json.loads(registro.read_text(encoding="utf-8"))
        dados["referencia"] = {"arquivo": ref.relative_to(self.root).as_posix(), "sha256": sha(conteudo)}
        dados["sha256_atual"] = sha(conteudo)
        dados.update(campos)
        dados = {k: v for k, v in dados.items() if v is not None}
        registro.write_text(json.dumps(dados), encoding="utf-8")
        return dados

    def recusa_sem_mudar(self, ref: Path):
        depois = self.arquivo.read_bytes()
        antes_evidencias = self.evidencias()
        with self.assertRaises(ValidationError):
            desfazer(self.root, ref, data=DATA)
        self.assertEqual(self.arquivo.read_bytes(), depois)
        self.assertEqual(self.evidencias(), antes_evidencias)  # nenhum "...-desfeita.json"

    def politica_forjada(self, schema: str) -> bytes:
        p = politica_da_fundacao()
        p["schema_version"] = schema
        p["routes"]["cli_assinatura"].update(enabled=True, max_calls=1000)
        return self.gravar_texto(p)

    @staticmethod
    def gravar_texto(politica: dict) -> bytes:
        return (json.dumps(politica, ensure_ascii=False, indent=2) + "\n").encode("utf-8")

    def test_registro_de_tres_campos_com_referencia_2_e_rota_ligada_e_recusado(self):
        ref, registro = self.aplicada()
        atual = sha(self.arquivo.read_bytes())
        self.forjar(ref, registro, self.politica_forjada("fundacao.route/2"), sha256_novo=atual, sha256_atual=None)
        self.recusa_sem_mudar(ref)

    def test_registro_completo_com_referencia_2_e_recusado_pelo_formato(self):
        ref, registro = self.aplicada()
        self.forjar(ref, registro, self.politica_forjada("fundacao.route/2"))
        self.recusa_sem_mudar(ref)

    def test_politica_de_antes_trocada_por_outra_1_que_nao_migra_para_a_atual_e_recusada(self):
        ref, registro = self.aplicada()
        self.forjar(ref, registro, self.politica_forjada("fundacao.route/1"))  # /1 válida, mas não é a de antes
        self.recusa_sem_mudar(ref)

    def test_registro_sem_o_hash_de_antes_e_recusado(self):
        ref, registro = self.aplicada()
        self.forjar(ref, registro, ref.read_bytes(), sha256_atual=None)
        self.assertNotIn("sha256_atual", json.loads(registro.read_text(encoding="utf-8")))
        self.recusa_sem_mudar(ref)

    def test_registro_com_hash_de_antes_diferente_e_recusado(self):
        ref, registro = self.aplicada()
        self.forjar(ref, registro, ref.read_bytes(), sha256_atual=sha(b"outra coisa"))
        self.recusa_sem_mudar(ref)

    def test_registro_que_aponta_para_outro_arquivo_e_recusado(self):
        ref, registro = self.aplicada()
        outra = ref.parent / "route_policy.outra-copia.json"
        outra.write_bytes(ref.read_bytes())  # mesmos bytes, mas o registro fala de `ref`
        self.recusa_sem_mudar(outra)

    def test_registro_forjado_mais_novo_com_o_mesmo_hash_nao_esconde_o_legitimo(self):
        antes = self.arquivo.read_bytes()
        ref, registro = self.aplicada()
        forjado = json.loads(registro.read_text(encoding="utf-8"))
        del forjado["sha256_atual"]
        (registro.parent / "migracao-politica-2026-11-11-aplicada.json").write_text(json.dumps(forjado), encoding="utf-8")
        d = desfazer(self.root, ref, data=DATA)  # o forjado vem primeiro na ordem, o legítimo ainda vale
        self.assertEqual((d["estado"], self.arquivo.read_bytes()), ("desfeita", antes))

    def referencia_fora_da_forma(self, valor):
        """Revisão c-rotas r2-c, nota 1 (lote c-ponteiros, item 7): registro forjado com `referencia` em texto ou em
        lista dava AttributeError (traceback); agora é registro que não descreve a referência: ValidationError se for
        o único, e não esconde o legítimo."""
        antes = self.arquivo.read_bytes()
        ref, registro = self.aplicada()
        legitimo = json.loads(registro.read_text(encoding="utf-8"))
        registro.write_text(json.dumps({**legitimo, "referencia": valor}), encoding="utf-8")
        self.recusa_sem_mudar(ref)
        registro.write_text(json.dumps(legitimo), encoding="utf-8")
        (registro.parent / "migracao-politica-2026-11-11-aplicada.json").write_text(
            json.dumps({**legitimo, "referencia": valor}), encoding="utf-8")  # mais novo: vem primeiro na ordem
        d = desfazer(self.root, ref, data=DATA)
        self.assertEqual((d["estado"], self.arquivo.read_bytes()), ("desfeita", antes))

    def test_referencia_em_texto_recusa_com_validation_error(self):
        self.referencia_fora_da_forma("evidence/provedores/preparo/x.json")

    def test_referencia_em_lista_recusa_com_validation_error(self):
        self.referencia_fora_da_forma(["x", "y"])

    def test_o_desfazer_legitimo_continua_restaurando_exatamente_a_politica_de_antes(self):
        antes = self.arquivo.read_bytes()
        ref, registro = self.aplicada()
        dados = json.loads(registro.read_text(encoding="utf-8"))
        self.assertEqual((dados["sha256_atual"], dados["referencia"]["sha256"]), (sha(antes), sha(antes)))
        d = desfazer(self.root, ref, data=DATA)
        self.assertEqual((d["estado"], self.arquivo.read_bytes()), ("desfeita", antes))


class TestUmaSoDefinicaoDeExigir(unittest.TestCase):
    def test_o_main_usa_a_funcao_do_cli_rotas_e_nao_tem_copia(self):
        self.assertIs(principal._exigir, cli_rotas.exigir)
        for modulo in (principal, cli_rotas):
            self.assertNotIn("def _exigir(", Path(modulo.__file__).read_text(encoding="utf-8"))


class TestComandoDaCLI(Base):
    def rodar(self, quem: str, *args: str):
        env = {k: v for k, v in os.environ.items() if k != "FUNDACAO_PRINCIPAL"}
        env.update({"FUNDACAO_PRINCIPAL": quem, "PYTHONDONTWRITEBYTECODE": "1"})
        return subprocess.run([sys.executable, "-m", "fundacao", "--raiz", str(self.root), "rota", *args],
                              capture_output=True, text=True, encoding="utf-8", cwd=str(self.root), env=env,
                              stdin=subprocess.DEVNULL, timeout=300)

    def test_so_a_administracao_roda_e_o_ciclo_completo_funciona(self):
        antes = self.arquivo.read_bytes()
        negado = self.rodar("operador-juridico", "migrar", "--simular")
        self.assertEqual(negado.returncode, 2)
        self.assertIn("E_ACCESS_DENIED", negado.stderr)
        self.assertEqual(self.arquivo.read_bytes(), antes)
        simulada = self.rodar("operador-lab", "migrar", "--simular")
        self.assertEqual(simulada.returncode, 0, simulada.stderr)
        mostrado = json.loads(simulada.stdout)
        self.assertEqual((mostrado["estado"], mostrado["equivalente"]), ("simulada", True))
        self.assertEqual(self.arquivo.read_bytes(), antes)
        aplicada = self.rodar("operador-lab", "migrar", "--aplicar", "--sha-esperado", mostrado["sha256_atual"])
        self.assertEqual(aplicada.returncode, 0, aplicada.stderr)
        resultado = json.loads(aplicada.stdout)
        self.assertEqual(json.loads(self.arquivo.read_text(encoding="utf-8"))["schema_version"], "fundacao.route/2")
        desfeita = self.rodar("operador-lab", "migrar", "--desfazer", "--referencia", resultado["referencia"]["arquivo"])
        self.assertEqual(desfeita.returncode, 0, desfeita.stderr)
        self.assertEqual(self.arquivo.read_bytes(), antes)

    def test_opcoes_que_faltam_ou_se_excluem_saem_com_codigo_2(self):
        antes = self.arquivo.read_bytes()
        for args, texto in ((("migrar",), "--simular"), (("migrar", "--aplicar"), "--sha-esperado"),
                            (("migrar", "--desfazer"), "--referencia"),
                            (("migrar", "--simular", "--aplicar"), "not allowed"), (("gasto",), "--rota"),
                            (("custo", "--rota", "cli_assinatura"), "--tentativa")):
            with self.subTest(args=args):
                r = self.rodar("operador-lab", *args)
                self.assertEqual(r.returncode, 2)
                self.assertIn(texto, r.stderr)
        self.assertEqual(self.arquivo.read_bytes(), antes)

    def test_gasto_e_custo_seguem_no_comando_rota(self):
        self.assertEqual(self.rodar("operador-juridico", "gasto", "--rota", "api_creditos").returncode, 2)
        ok = self.rodar("operador-lab", "gasto", "--rota", "api_creditos")
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertEqual(json.loads(ok.stdout)["chamadas"], 0)


if __name__ == "__main__":
    unittest.main()
