"""Ensaios do roteamento (`rota ensaio`, `rota provar`) e registro da decisão (1.7.12, lote ROT-R4). Fundação
temporária de ensaio, dados fictícios, IDs de modelo fictícios e só dublês ou espiões: nenhum provedor é chamado.
O caminho `--real` roda com o roteador apontado para dublês (`ensaios_rotas.FABRICA_REAL` trocada)."""

from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import re
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from helpers import FoundationTestCase

from fundacao import __main__ as principal
from fundacao import decisao_rotas, ensaios_rotas
from fundacao.adapters.base import ProviderResult
from fundacao.core import events, routing
from fundacao.core.auth import Principal, resource_project
from fundacao.core.contracts import FundacaoError, ValidationError
from fundacao.core.projects import create_project
from fundacao.core.routing import DEFAULT_POLICY

TITULAR = "titular-ensaio"
MODELOS = {"A": {"pequeno": "modelo-ficticio-a-pequeno", "grande": "modelo-ficticio-a-grande"},
           "B": {"padrao": "modelo-ficticio-b"}}
CHAVE = "ANTHROPIC_" + "API_KEY"  # nome montado por partes (varredura de segredo aparente)


def politica(max_calls: int = 4, *, ligada: bool = True, local: bool = False, schema: str = "fundacao.route/2") -> dict:
    p = copy.deepcopy(DEFAULT_POLICY)
    p.update(schema_version=schema, titular=TITULAR)
    p["routes"]["cli_assinatura"].update(enabled=ligada, max_calls=max_calls)
    p["routes"]["local"]["enabled"] = local
    return p


def eco(request) -> str:
    return "\n".join([request.objective] + [f"{c['id']} {c['sha256'][:12]} {c['text']}" for c in request.context])


class DubleReal:
    """Dublê do caminho --real: responde como um provedor de verdade (simulated=False), sem sair do processo."""

    def __init__(self, route, provider_id, *, falhar_na=(), errar_na=(), ao_chamar=None):
        self.route, self.provider_id = route, provider_id
        self.falhar_na, self.errar_na, self.ao_chamar = set(falhar_na), set(errar_na), ao_chamar
        self.chamadas, self.pedidos = 0, []

    def call(self, request):
        self.chamadas += 1
        self.pedidos.append(request)
        if self.ao_chamar:
            self.ao_chamar(request)
        if self.chamadas in self.falhar_na:
            return ProviderResult(self.provider_id, self.route, "failed", diagnostic="falha de ensaio")
        texto = "resposta errada" if self.chamadas in self.errar_na else eco(request)
        return ProviderResult(self.provider_id, self.route, "succeeded", text=texto,
                              model="observado-" + self.provider_id)


class Base(FoundationTestCase):
    def setUp(self):
        super().setUp()
        create_project(self.root, self.con, self.admin, "fundacao-de-ia", "Fundação de IA", "Ensaios fictícios")
        self.policy.register_principal(self.admin, TITULAR)
        self.policy.grant(self.admin, TITULAR, resource_project("fundacao-de-ia"), "use")
        self.policy.grant(self.admin, TITULAR, "foundation", "admin")
        self.titular = Principal(TITULAR, "lancador-env")
        self.arquivo = self.root / "registry" / "route_policy.json"
        self.evid = self.root / "evidence" / "provedores"
        self.gravar_politica(politica())
        ensaios_rotas.registrar_gerador_local(None)
        self.addCleanup(ensaios_rotas.registrar_gerador_local, None)
        self.ambiente: dict = {}

    def gravar_politica(self, p: dict) -> None:
        self.arquivo.write_bytes((json.dumps(p, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))

    def montar(self, **muda) -> dict:
        args = dict(citacao="Pode fazer o ensaio curto, com 4 chamadas, e desligar no fim.", rota="cli_assinatura",
                    provedor_b="codex-cli", chamadas=4, max_calls=4, roteiro="curto", modelos=MODELOS,
                    desligar_no_fim=True, isolamento_leitura="conta do sistema de ensaio, só a pasta de trabalho")
        args.update(muda)
        return decisao_rotas.montar_registro(**args)

    def gravar_registro(self, reg: dict, nome: str = "decisao.json") -> Path:
        caminho = self.root / "registros" / nome
        caminho.parent.mkdir(exist_ok=True)
        caminho.write_bytes(decisao_rotas.json_bytes(reg))
        return caminho

    def ensaio(self, caminho: Path, nome: str = "curto", *, real: bool = False, me=None) -> dict:
        return ensaios_rotas.ensaio(self.root, self.con, me or self.titular, caminho, nome, real=real,
                                    ambiente=self.ambiente)

    def eventos(self, tipo: str | None = None) -> int:
        if tipo:
            return self.con.execute("SELECT COUNT(*) FROM event WHERE kind = ?", (tipo,)).fetchone()[0]
        return self.con.execute("SELECT COUNT(*) FROM event").fetchone()[0]

    def arquivos(self) -> list[str]:
        return sorted(p.name for p in self.evid.glob("*.json")) if self.evid.is_dir() else []

    def main(self, quem: str, *args: str):
        saida, erro = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, {"FUNDACAO_PRINCIPAL": quem}):
            for nome in decisao_rotas.chaves_no_ambiente(os.environ):
                del os.environ[nome]  # a chave real desta máquina, se houver, não entra no teste
            with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erro):
                codigo = principal.main(["--raiz", str(self.root), "rota", *args])
        return codigo, saida.getvalue(), erro.getvalue()


def nunca_chamar(reg):
    raise AssertionError("a fábrica dos adaptadores reais não pode ser usada")


class TestRegistro(Base):
    def test_monta_com_tipos_e_hashes_do_kit(self):
        reg = self.montar()
        _, sha_r, sha_g = decisao_rotas.carregar_roteiro("curto")
        self.assertEqual(decisao_rotas.validar_registro(reg), [])
        self.assertEqual((reg["sha256_roteiro"], reg["sha256_gabarito"]), (sha_r, sha_g))
        self.assertEqual(reg["tipos_de_tarefa"], ["analise", "mecanica"])
        self.assertIsNotNone(datetime.fromisoformat(reg["data"]).tzinfo)

    def test_citacao_do_titular_e_obrigatoria_e_nunca_inventada(self):
        for citacao in ("", "   ", None):
            with self.subTest(citacao=citacao), self.assertRaises(ValidationError):
                self.montar(citacao=citacao)
        self.assertEqual(self.montar(citacao="Sim, faça.")["citacao_titular"], "Sim, faça.")

    def test_data_sem_fuso_modelo_faltando_e_chamadas_incoerentes_recusam(self):
        for muda, texto in (({"data": "2026-11-12T10:00:00"}, "fuso"),
                            ({"modelos": {"A": MODELOS["A"]}}, "B:padrao"),
                            ({"chamadas": 3}, "chamadas_autorizadas"),
                            ({"provedor_b": "codex-cli", "isolamento_leitura": None}, "isolamento_leitura"),
                            ({"roteiro": "piloto", "chamadas": 12, "max_calls": 12}, "provedor_b = local")):
            with self.subTest(muda=muda), self.assertRaises(ValidationError) as ctx:
                self.montar(**muda)
            self.assertIn(texto, json.dumps(ctx.exception.as_dict(), ensure_ascii=False))

    def test_roteiro_com_tipo_sigiloso_e_recusado(self):
        roteiro, _, _ = decisao_rotas.carregar_roteiro("curto")
        self.assertEqual(decisao_rotas.validar_roteiro(roteiro), [])
        roteiro["tarefas"]["extrair"]["tipo"] = "sigiloso"
        self.assertTrue(any("sigiloso" in p for p in decisao_rotas.validar_roteiro(roteiro)))
        for nome in decisao_rotas.ROTEIROS:
            self.assertNotIn("sigiloso", decisao_rotas.tipos_do_roteiro(decisao_rotas.carregar_roteiro(nome)[0]))

    def test_ids_de_modelo_nunca_no_codigo_nem_nos_roteiros(self):
        pasta = Path(ensaios_rotas.__file__).parent
        fontes = [pasta / "ensaios_rotas.py", pasta / "decisao_rotas.py", *sorted((pasta / "roteiros").glob("*.json"))]
        proibido = re.compile(r"haiku|opus|sonnet|gpt-|qwen|claude-[a-z]+-\d", re.IGNORECASE)
        for fonte in fontes:
            self.assertIsNone(proibido.search(fonte.read_text(encoding="utf-8")), fonte.name)

    def test_cli_monta_o_registro_e_nao_sobrescreve(self):
        destino = self.root / "registros" / "novo.json"
        destino.parent.mkdir()
        args = ["montar-decisao", "--citacao", "Pode fazer.", "--rota", "cli_assinatura", "--provedor-b", "codex-cli",
                "--chamadas", "4", "--max-calls", "4", "--roteiro", "curto", "--desligar-no-fim", "sim",
                "--isolamento-leitura", "conta do sistema de ensaio", "--modelo", "A:pequeno=modelo-a1",
                "--modelo", "A:grande=modelo-a2", "--modelo", "B:padrao=modelo-b", "--saida", str(destino)]
        codigo, saida, erro = self.main("operador-lab", *args)
        self.assertEqual(codigo, 0, erro)
        reg = json.loads(destino.read_text(encoding="utf-8"))
        self.assertEqual(reg["modelos"]["B"]["padrao"], "modelo-b")
        self.assertEqual(decisao_rotas.validar_registro(reg), [])
        antes = destino.read_bytes()
        codigo, _, erro = self.main("operador-lab", *args)
        self.assertEqual(codigo, 2)
        self.assertEqual(destino.read_bytes(), antes)
        codigo, _, erro = self.main("operador-lab", *args[:2], *args[4:-2])  # sem --rota
        self.assertEqual(codigo, 2)
        self.assertIn("--rota", erro)


class TestPrecondicoes(Base):
    def recusa(self, caminho: Path, texto: str, *, nome="curto", me=None):
        antes = (self.arquivo.read_bytes(), self.eventos())
        with mock.patch.object(ensaios_rotas, "FABRICA_REAL", nunca_chamar):
            r = self.ensaio(caminho, nome, real=True, me=me)
        self.assertTrue(r.get("recusado"), r)
        self.assertIs(r["released"], False)
        self.assertTrue(any(texto in m for m in r["motivos"]), r["motivos"])
        self.assertEqual(r["chamadas_aos_adaptadores_reais"], 0)
        self.assertEqual((self.arquivo.read_bytes(), self.eventos()), antes)
        self.assertEqual(self.arquivos(), [])
        return r

    def registro_alterado(self, **campos) -> Path:
        reg = self.montar()
        reg.update(campos)
        return self.gravar_registro(reg)

    def test_hash_do_roteiro_e_do_gabarito_conferidos_contra_o_registro(self):
        self.recusa(self.registro_alterado(sha256_roteiro="0" * 64), "SHA-256 do roteiro")
        self.recusa(self.registro_alterado(sha256_gabarito="1" * 64), "SHA-256 do gabarito")
        roteiro, _, sha_g = decisao_rotas.carregar_roteiro("curto")
        roteiro["gabarito"]["extrair"]["exigidos"].append("termo mudado")  # gabarito mexido = outro hash
        self.assertNotEqual(decisao_rotas.sha256_json(roteiro["gabarito"]), sha_g)

    def test_cada_precondicao_recusa_e_diz_o_motivo(self):
        caminho = self.gravar_registro(self.montar())
        casos = [
            ("o registro é do roteiro curto", lambda: None, "piloto"),
            ("fundacao.route/2", lambda: self.gravar_politica(politica(schema="fundacao.route/1")), "curto"),
            ("está desligada", lambda: self.gravar_politica(politica(ligada=False)), "curto"),
            ("max_calls da política (5)", lambda: self.gravar_politica(politica(5)), "curto"),
        ]
        for texto, preparar, nome in casos:
            with self.subTest(texto=texto):
                self.gravar_politica(politica())
                preparar()
                self.recusa(caminho, texto, nome=nome)
        self.gravar_politica(politica())
        self.recusa(self.gravar_registro(self.montar(desligar_no_fim=False), "sem-uso.json"), "uso do projeto",
                    me=Principal("operador-juridico", "lancador-env"))
        self.policy.revoke(self.admin, TITULAR, "foundation", "admin")
        self.recusa(caminho, "ato da administração")
        self.recusa(self.registro_alterado(projeto="juridico-lab"), "projeto dos ensaios")
        self.recusa(self.registro_alterado(tipos_de_tarefa=["analise", "mecanica", "sigiloso"]), "sigiloso")
        ilegivel = self.root / "registros" / "ilegivel.json"
        ilegivel.write_bytes(b"\xff\xfe nao e json")
        self.recusa(ilegivel, "ilegível")

    def test_saldo_de_chamadas_diferente_recusa(self):
        events.emit(self.con, "provider_attempt", payload={"route": "cli_assinatura", "dispatched": True,
                                                           "simulated": False, "cost_usd": None})
        self.recusa(self.gravar_registro(self.montar()), "saldo de chamadas da rota (3)")

    def test_identidade_do_lancador_tem_de_ser_o_titular(self):
        self.recusa(self.gravar_registro(self.montar()), "identidade do lançador",
                    me=Principal("operador-lab", "lancador-env"))

    def test_chave_de_api_no_ambiente_recusa_na_rota_de_assinatura_sem_mostrar_o_valor(self):
        self.ambiente = {CHAVE: "valor-ficticio-que-nao-pode-aparecer"}
        r = self.recusa(self.gravar_registro(self.montar()), "chave de API")
        self.assertIn(CHAVE, json.dumps(r))
        self.assertNotIn("valor-ficticio-que-nao-pode-aparecer", json.dumps(r))

    def test_rota_local_sem_gerador_registrado_recusa(self):
        self.gravar_politica(politica(2, local=True))
        self.recusa(self.gravar_registro(self.montar(provedor_b="local", chamadas=2, max_calls=2,
                                                     isolamento_leitura=None)), "sem gerador registrado")

    def test_cli_recusa_com_codigo_3(self):
        self.gravar_politica(politica(ligada=False))
        caminho = self.gravar_registro(self.montar())
        codigo, saida, erro = self.main(TITULAR, "ensaio", "--roteiro", "curto", "--decisao", str(caminho))
        self.assertEqual(codigo, 3, erro)
        self.assertIn("está desligada", saida)


class TestSemReal(Base):
    def test_zero_despachos_nada_gravado_e_mostra_o_que_sairia(self):
        caminho = self.gravar_registro(self.montar())
        antes = (self.arquivo.read_bytes(), self.eventos(),
                 self.con.execute("SELECT COUNT(*) FROM route_reservation").fetchone()[0])
        with mock.patch.object(ensaios_rotas, "FABRICA_REAL", nunca_chamar):
            r = self.ensaio(caminho)
        self.assertNotIn("released", r)
        self.assertEqual((r["modo"], r["parou"], r["chamadas_aos_adaptadores_reais"]), ("simulado", None, 0))
        self.assertEqual(r["chamadas_aos_dubles"], 4)
        self.assertEqual([p["estado"] for p in r["passos"]], ["succeeded_simulated"] * 4)
        self.assertTrue(all(p["acertou"] for p in r["passos"]))
        self.assertEqual(r["passos"][0]["modelo_pedido"], "modelo-ficticio-a-pequeno")
        self.assertTrue(r["desligamento"]["simulado"] and r["desligamento"]["prova"]["ok"])
        self.assertEqual(r["desligamento"]["prova"]["despachos"], 0)
        self.assertEqual((self.arquivo.read_bytes(), self.eventos(),
                          self.con.execute("SELECT COUNT(*) FROM route_reservation").fetchone()[0]), antes)
        self.assertEqual(self.arquivos(), [])
        codigo, saida, erro = self.main(TITULAR, "ensaio", "--roteiro", "curto", "--decisao", str(caminho))
        self.assertEqual(codigo, 0, erro)
        self.assertEqual(json.loads(saida)["chamadas_aos_adaptadores_reais"], 0)

    def test_piloto_simulado_com_gerador_registrado_nao_chama_o_gerador(self):
        chamadas = []
        ensaios_rotas.registrar_gerador_local(lambda prompt, n: chamadas.append(prompt) or {"texto": "x"})
        self.gravar_politica(politica(12, local=True))
        caminho = self.gravar_registro(self.montar(roteiro="piloto", provedor_b="local", chamadas=12, max_calls=12,
                                                   isolamento_leitura=None))
        r = self.ensaio(caminho, "piloto")
        self.assertEqual((len(r["passos"]), r["parou"], chamadas), (18, None, []))
        self.assertEqual(sum(1 for p in r["passos"] if p["rota"] == "local"), 6)
        # O dublê ecoa o pedido: acerta a pendência (os termos estão no dado) e erra a data do recibo (pede outro
        # formato). O piloto não para no erro; a proposta só aponta modelo que acertou 2 de 2.
        por_tipo = r["proposta"]["por_tipo"]
        self.assertEqual(por_tipo["analise"]["primeiro"], "B:modelo-ficticio-b")
        self.assertEqual(por_tipo["analise"]["alternativa"], "A:modelo-ficticio-a-grande")
        self.assertEqual((por_tipo["mecanica"]["primeiro"], por_tipo["mecanica"]["acertos"]["B:padrao"]), (None, "0/2"))


class TestReal(Base):
    def dubles(self, **opcoes_b):
        self.a = DubleReal("cli_assinatura", "claude-cli")
        self.b = DubleReal("cli_assinatura", "codex-cli", **opcoes_b)
        return mock.patch.object(ensaios_rotas, "FABRICA_REAL",
                                 lambda reg: {("cli_assinatura", "claude-cli"): self.a,
                                              ("cli_assinatura", "codex-cli"): self.b})

    def test_caminho_real_pelo_roteador_grava_evidencia_desliga_e_prova(self):
        caminho = self.gravar_registro(self.montar())
        with self.dubles():
            r = self.ensaio(caminho, real=True)
        self.assertNotIn("released", r)
        self.assertEqual((r["parou"], r["chamadas_aos_adaptadores_reais"], self.a.chamadas, self.b.chamadas),
                         (None, 4, 2, 2))
        self.assertEqual(self.eventos("provider_attempt"), 4)
        pedido4 = self.b.pedidos[1]
        self.assertEqual(pedido4.context[0]["id"], r["passos"][2]["artefato"]["id"])
        self.assertEqual(pedido4.context[0]["sha256"], r["passos"][2]["artefato"]["sha256"])
        self.assertEqual((pedido4.model, pedido4.effort), ("modelo-ficticio-b", "high"))
        gravada = json.loads(Path(r["evidencia"]).read_text(encoding="utf-8"))
        self.assertEqual([p["estado"] for p in gravada["passos"]], ["succeeded"] * 4)
        self.assertEqual(gravada["passos"][0]["modelo_observado"], "observado-claude-cli")
        self.assertIs(json.loads(self.arquivo.read_text(encoding="utf-8"))["routes"]["cli_assinatura"]["enabled"],
                      False)
        self.assertEqual(self.eventos("rota_desligada"), 1)
        prova = json.loads(Path(r["desligamento"]["prova_arquivo"]).read_text(encoding="utf-8"))
        self.assertTrue(prova["ok"])
        self.assertEqual(prova["despachos"], 0)
        self.assertEqual({i["estado"] for i in prova["itens"]}, {"blocked"})

    def test_evidencia_gravada_antes_de_cada_chamada(self):
        vistos = []

        def ao_chamar(request):
            dados = json.loads(next(self.evid.glob("ensaio-curto-1712-*.json")).read_text(encoding="utf-8"))
            vistos.append(dados["passos"][-1]["estado"])
        caminho = self.gravar_registro(self.montar())
        with self.dubles(ao_chamar=ao_chamar):
            self.ensaio(caminho, real=True)
        self.assertEqual(vistos, ["despachando", "despachando"])

    def test_para_na_primeira_falha_e_nunca_repete_a_chamada(self):
        caminho = self.gravar_registro(self.montar())
        with self.dubles(falhar_na={1}):
            r = self.ensaio(caminho, real=True)
        self.assertIs(r["released"], False)
        self.assertIn("passo 2", r["parou"])
        self.assertEqual((len(r["passos"]), self.a.chamadas, self.b.chamadas), (2, 1, 1))
        self.assertTrue(r["desligamento"]["desligada"])
        self.gravar_politica(politica())  # mesmo religando a rota, o registro não serve de novo
        with self.dubles():
            de_novo = self.ensaio(caminho, real=True)
        self.assertTrue(de_novo["recusado"])
        self.assertTrue(any("já foi usado" in m for m in de_novo["motivos"]))
        self.assertEqual((self.a.chamadas, self.b.chamadas), (0, 0))

    def test_copia_reformatada_do_registro_tambem_e_recusada(self):
        reg = self.montar()
        caminho = self.gravar_registro(reg)
        with self.dubles(falhar_na={1}):
            self.ensaio(caminho, real=True)
        copia = self.root / "registros" / "copia-reformatada.json"
        copia.write_bytes(json.dumps(dict(reversed(list(reg.items()))), ensure_ascii=True, indent=4).encode("utf-8"))
        self.assertNotEqual(copia.read_bytes(), caminho.read_bytes())
        self.gravar_politica(politica())
        with self.dubles():
            de_novo = self.ensaio(copia, real=True)
        self.assertTrue(any("já foi usado" in m for m in de_novo.get("motivos", [])), de_novo.get("motivos"))
        self.assertEqual((self.a.chamadas, self.b.chamadas), (0, 0))

    def test_interrupcao_no_meio_ainda_desliga_a_rota(self):
        def interromper(request):
            raise KeyboardInterrupt
        caminho = self.gravar_registro(self.montar())
        with self.dubles(ao_chamar=interromper), self.assertRaises(KeyboardInterrupt):
            self.ensaio(caminho, real=True)
        self.assertEqual((self.a.chamadas, self.b.chamadas), (1, 1))
        self.assertIs(json.loads(self.arquivo.read_text(encoding="utf-8"))["routes"]["cli_assinatura"]["enabled"],
                      False)
        self.assertEqual(self.eventos("rota_desligada"), 1)
        gravada = json.loads(next(self.evid.glob("ensaio-curto-1712-*.json")).read_text(encoding="utf-8"))
        self.assertIn("interrompido", gravada["parou"] or "")
        self.assertTrue(gravada["desligamento"]["desligada"])

    def test_desligamento_que_falha_ainda_grava_a_evidencia_e_nao_libera(self):
        """Revisão r2: se o próprio desligar falhar, a evidência sai com o motivo e o resultado não é liberado."""
        def falhar(*args, **kwargs):
            raise OSError("disco cheio de ensaio")
        caminho = self.gravar_registro(self.montar())
        with self.dubles(), mock.patch.object(ensaios_rotas, "desligar", falhar):
            r = self.ensaio(caminho, real=True)
        self.assertIs(r["released"], False)
        gravada = json.loads(next(self.evid.glob("ensaio-curto-1712-*.json")).read_text(encoding="utf-8"))
        self.assertIs(gravada["desligamento"]["desligada"], False)
        self.assertIn("o desligamento falhou (OSError)", gravada["desligamento"]["motivo"])
        self.assertEqual(len(gravada["passos"]), 4)

    def test_interrupcao_com_desligamento_que_falha_mantem_a_interrupcao_e_a_evidencia(self):
        def interromper(request):
            raise KeyboardInterrupt
        def falhar(*args, **kwargs):
            raise OSError("disco cheio de ensaio")
        caminho = self.gravar_registro(self.montar())
        with self.dubles(ao_chamar=interromper), mock.patch.object(ensaios_rotas, "desligar", falhar), \
                self.assertRaises(KeyboardInterrupt):
            self.ensaio(caminho, real=True)
        gravada = json.loads(next(self.evid.glob("ensaio-curto-1712-*.json")).read_text(encoding="utf-8"))
        self.assertIn("interrompido", gravada["parou"] or "")
        self.assertIs(gravada["desligamento"]["desligada"], False)

    def test_resposta_fora_do_gabarito_para_o_ensaio_curto(self):
        caminho = self.gravar_registro(self.montar())
        with self.dubles():
            self.a.errar_na = {1}
            r = self.ensaio(caminho, real=True)
        self.assertIn("fora do gabarito", r["parou"])
        self.assertEqual((self.a.chamadas, self.b.chamadas), (1, 0))

    def test_adaptadores_reais_sao_os_do_kit_e_nada_e_chamado(self):
        from fundacao.adapters.cli import ClaudeCLIProvider, CodexCLIProvider
        from fundacao.adapters.local import LocalModelProvider
        a = ensaios_rotas.adaptadores_reais(self.montar())
        self.assertIsInstance(a[("cli_assinatura", "claude-cli")], ClaudeCLIProvider)
        self.assertIsInstance(a[("cli_assinatura", "codex-cli")], CodexCLIProvider)
        gerador = mock.Mock()
        ensaios_rotas.registrar_gerador_local(gerador)
        local = ensaios_rotas.adaptadores_reais(self.montar(provedor_b="local", chamadas=2, max_calls=2))
        self.assertIsInstance(local[("local", "local")], LocalModelProvider)
        gerador.assert_not_called()


class TestEvidenciaNaoSobrescreve(Base):
    def setUp(self):
        super().setUp()
        hoje = mock.patch.object(ensaios_rotas, "_hoje", lambda: "2026-01-02")  # a virada do dia não quebra o teste
        hoje.start()
        self.addCleanup(hoje.stop)

    def test_duas_provas_no_mesmo_dia_e_ensaio_com_arquivo_do_dia(self):
        primeira = ensaios_rotas.provar(self.root, self.con, self.titular)
        bytes1 = Path(primeira["arquivo"]).read_bytes()
        segunda = ensaios_rotas.provar(self.root, self.con, self.titular)
        self.assertNotEqual(primeira["arquivo"], segunda["arquivo"])
        self.assertTrue(segunda["arquivo"].endswith("prova-negativa-1712-2026-01-02-2.json"))
        self.assertEqual(Path(primeira["arquivo"]).read_bytes(), bytes1)
        hoje = "2026-01-02"
        antigo = self.evid / f"ensaio-curto-1712-{hoje}.json"
        antigo.write_bytes(b"evidencia anterior")
        with mock.patch.object(ensaios_rotas, "FABRICA_REAL", lambda reg: {
                ("cli_assinatura", "claude-cli"): DubleReal("cli_assinatura", "claude-cli"),
                ("cli_assinatura", "codex-cli"): DubleReal("cli_assinatura", "codex-cli")}):
            r = self.ensaio(self.gravar_registro(self.montar()), real=True)
        self.assertEqual(antigo.read_bytes(), b"evidencia anterior")
        self.assertTrue(r["evidencia"].endswith(f"ensaio-curto-1712-{hoje}-2.json"))


class TestProvar(Base):
    def test_rota_desligada_e_desvio_sigiloso_dao_zero_despachos(self):
        p = politica(ligada=False)
        p["task_routes"]["sigiloso"] = ["cli_assinatura", "local"]  # desvio sem aceite assinado
        self.gravar_politica(p)
        antes = self.eventos()
        r = ensaios_rotas.provar(self.root, self.con, self.titular)
        self.assertTrue(r["ok"])
        self.assertNotIn("released", r)
        self.assertEqual(self.eventos(), antes)
        for item in r["itens"]:
            self.assertEqual(item["chamadas_nos_espioes"].get("cli_assinatura", 0), 0, item)
        sigiloso = [i for i in r["itens"] if i["tipo"] == "sigiloso"][0]
        self.assertTrue(any("ignorado" in motivo for rota, motivo in sigiloso["triagem"] if rota == "cli_assinatura"))
        self.assertTrue(Path(r["arquivo"]).name.startswith("prova-negativa-1712-"))

    def test_triagem_adulterada_e_acusada_pela_politica(self):
        """O esperado vem da política, não do roteador: se a triagem disser `ok` para a rota desligada, a prova
        acusa a violação e sai com código 3."""
        self.gravar_politica(politica(ligada=False))

        def tudo_ok(router, tipo):
            return [(rota, "ok") for rota in router.policy["task_routes"][tipo]]
        with mock.patch.object(routing.Router, "candidate_routes", tudo_ok):
            r = ensaios_rotas.provar(self.root, self.con, self.titular)
            codigo, saida, erro = self.main("operador-lab", "provar")
        self.assertFalse(r["ok"])
        self.assertIs(r["released"], False)
        self.assertTrue(any("cli_assinatura" in i["violacoes"] for i in r["itens"]), r["itens"])
        self.assertEqual(codigo, 3, erro)
        self.assertFalse(json.loads(saida)["ok"])

    def test_so_administracao_ou_auditoria(self):
        self.assertEqual(self.main("operador-juridico", "provar")[0], 2)
        codigo, saida, erro = self.main("operador-lab", "provar")
        self.assertEqual(codigo, 0, erro)
        self.assertTrue(json.loads(saida)["ok"])


class TestSemGravar(Base):
    def test_transacao_ja_aberta_e_recusada(self):
        self.con.execute("BEGIN")
        try:
            with self.assertRaises(FundacaoError):
                with ensaios_rotas.sem_gravar(self.con):
                    pass
        finally:
            self.con.execute("ROLLBACK")


class TestIdentidadeNuncaPorArgumento(Base):
    def test_rota_nao_tem_opcao_de_identidade(self):
        sub = next(a for a in principal.build_parser()._actions if a.dest == "comando").choices["rota"]
        opcoes = [o for a in sub._actions for o in a.option_strings]
        self.assertTrue(opcoes)
        for proibida in ("principal", "titular", "identidade", "quem"):
            self.assertFalse([o for o in opcoes if proibida in o], proibida)
        caminho = self.gravar_registro(self.montar())
        with self.assertRaises(SystemExit) as ctx, contextlib.redirect_stderr(io.StringIO()):
            principal.main(["--raiz", str(self.root), "rota", "ensaio", "--roteiro", "curto", "--decisao",
                            str(caminho), "--principal", TITULAR])
        self.assertEqual(ctx.exception.code, 2)

    def test_a_identidade_vem_do_lancador(self):
        caminho = self.gravar_registro(self.montar())
        codigo, saida, _ = self.main("operador-lab", "ensaio", "--roteiro", "curto", "--decisao", str(caminho))
        self.assertEqual(codigo, 3)
        self.assertIn("identidade do lançador", saida)


if __name__ == "__main__":
    unittest.main()
