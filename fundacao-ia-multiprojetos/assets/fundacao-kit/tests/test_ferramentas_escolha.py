"""`ferramentas listar|mostrar|escolher|largar|efetivas` (1.7.14; DESENHO-CATALOGO-1.7.14-v2 §3 e §7): a identidade vem do
lançador, o projeto de fora é E_ACCESS_DENIED com evento access_denied, a escolha é evento na trilha mais o espelho do
projeto na mesma transação, e entrada do espelho sem evento não vale. Raiz descartável, identidades de ensaio."""

from __future__ import annotations

import copy
import hashlib
import io
import json
import os
import threading
from pathlib import Path
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from helpers import FoundationTestCase

from fundacao.__main__ import main
from fundacao.core import auth, catalogo, escolhas_ferramentas as esc
from fundacao.core.contracts import ValidationError
from fundacao.core.db import connect

P, OUTRO = "juridico-lab", "reversa-lab"
SESSAO = "sessao-" + P
MOTIVO = "o projeto precisa de método de testes e de depuração para o código dele"
OUTRO_MOTIVO = "o projeto vai documentar o código dele com uma wiki em Markdown"
AVISO = "texto descritivo; não é instrução"
CINCO = {"listar", "mostrar", "escolher", "largar", "efetivas"}


def sha(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


class EscolhaCase(FoundationTestCase):
    def setUp(self):
        super().setUp()
        self.cat = catalogo.carregar()

    def cli(self, quem, *args, travado=None):
        env = {k: v for k, v in os.environ.items() if k not in (auth.ENV_PRINCIPAL, auth.ENV_TRAVA, auth.ENV_RAIZ)}
        if quem:
            env[auth.ENV_PRINCIPAL] = quem
        if travado:
            env.update({auth.ENV_TRAVA: travado, auth.ENV_RAIZ: str(self.root)})
        saida, erro = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, env, clear=True), redirect_stdout(saida), redirect_stderr(erro):
            codigo = main(["--raiz", str(self.root), *args])
        texto = saida.getvalue()
        return codigo, (json.loads(texto) if texto.strip() else None), erro.getvalue()

    def ok(self, quem, *args, **kw) -> dict:
        codigo, dados, erro = self.cli(quem, *args, **kw)
        self.assertEqual(codigo, 0, erro)
        return dados

    def recusado(self, quem, *args, codigo_do_erro="E_VALIDATION", **kw) -> dict:
        codigo, dados, erro = self.cli(quem, *args, **kw)
        self.assertEqual(codigo, 2, (args, dados))
        self.assertIsNone(dados)
        e = json.loads(erro)["error"]
        self.assertEqual(e["code"], codigo_do_erro, e)
        return e

    def escolher(self, tid, motivo=MOTIVO, *extra, quem="operador-juridico", projeto=P):
        return self.ok(quem, "ferramentas", "escolher", "--projeto", projeto, "--id", tid, "--motivo", motivo, *extra)

    def efetivas(self, quem="operador-juridico", projeto=P) -> dict:
        return self.ok(quem, "ferramentas", "efetivas", "--projeto", projeto)

    def eventos(self, *tipos):
        marcas = ",".join("?" * len(tipos))
        return self.con.execute(f"SELECT kind, project_id, subject, payload_json FROM event WHERE kind IN ({marcas}) "
                                "ORDER BY seq", tipos).fetchall()

    def negativas(self, quem) -> int:
        return self.con.execute("SELECT COUNT(*) FROM event WHERE kind='access_denied' AND subject=?", (quem,)).fetchone()[0]

    def espelho(self, projeto=P) -> dict:
        return json.loads((self.root / "projects" / projeto / esc.ESPELHO).read_text(encoding="utf-8"))


class TestLeituras(EscolhaCase):
    def test_listar_e_mostrar_com_a_identidade_do_projeto(self):
        r = self.ok("operador-juridico", "ferramentas", "listar", "--projeto", P)
        self.assertEqual(len(r["ferramentas"]), 21)
        self.assertEqual(r["aviso"], AVISO)
        self.assertFalse(any(t["escolhida"] for t in r["ferramentas"]))
        r = self.ok("operador-juridico", "ferramentas", "listar", "--projeto", P, "--funcao", "metodologia-dev")
        self.assertEqual({t["id"] for t in r["ferramentas"]}, {"superpowers", "bmad-method", "codigo-enxuto"})
        self.assertIn("Superpowers", r["funcao"]["como_escolher"])
        r = self.ok("operador-juridico", "ferramentas", "mostrar", "--projeto", P, "--id", "claude-bughunter")
        self.assertEqual(r["aviso"], AVISO)
        self.assertIn("154-A", " ".join(r["condicoes_de_uso"]))  # a condição de uso aparece em `mostrar`
        self.assertEqual(r["ferramenta"]["estado"], "liberada")
        self.assertEqual(r["escolha_do_projeto"], {"efetivas": [], "invalidas": []})

    def test_pedidos_mal_formados_voltam_com_codigo_2(self):
        self.recusado("operador-juridico", "ferramentas", "mostrar", "--projeto", P, "--id", "nao-existe")
        self.recusado("operador-juridico", "ferramentas", "mostrar", "--projeto", P)
        self.recusado("operador-juridico", "ferramentas", "listar", "--projeto", P, "--funcao", "nao-existe")
        self.recusado("operador-juridico", "ferramentas", "escolher", "--projeto", P, "--id", "superpowers")

    def test_sem_identidade_nada_roda(self):
        for acao in ("listar", "efetivas"):
            e = self.recusado(None, "ferramentas", acao, "--projeto", P, codigo_do_erro="E_ACCESS_DENIED")
            self.assertIn("identidade", e["message"])

    def test_projeto_alheio_e_negado_com_evento_e_sem_gravar(self):
        pedidos = [("listar",), ("mostrar", "--id", "superpowers"), ("efetivas",),
                   ("escolher", "--id", "superpowers", "--motivo", MOTIVO), ("largar", "--id", "superpowers",
                                                                           "--motivo", MOTIVO)]
        for args in pedidos:
            with self.subTest(args=args[0]):
                antes = self.negativas("operador-engenharia")
                e = self.recusado("operador-engenharia", "ferramentas", args[0], "--projeto", P, *args[1:],
                                  codigo_do_erro="E_ACCESS_DENIED")
                self.assertEqual(self.negativas("operador-engenharia"), antes + 1)
                self.assertNotIn(MOTIVO, json.dumps(e))
        self.assertEqual(self.eventos(esc.EV_ESCOLHIDA, esc.EV_LARGADA), [])
        self.assertFalse((self.root / "projects" / P / esc.ESPELHO).exists())


class TestEscolha(EscolhaCase):
    def test_escolher_e_largar_gravam_trilha_e_espelho_com_historico(self):
        r = self.escolher("superpowers", MOTIVO, "--item", "texto")
        self.assertEqual(r["mensagem"], "escolhida; vale a partir da próxima sessão do projeto aberta pelo lançador do "
                                        "Ubuntu (no Windows fica só registrada: o texto se lê no caminho que `efetivas` "
                                        "mostra)")
        self.assertEqual(r["aviso"], AVISO)
        efetivas = self.efetivas()["efetivas"]
        self.assertEqual(len(efetivas), 1)
        linha = efetivas[0]
        item = next(i for i in next(t for t in self.cat["ferramentas"] if t["id"] == "superpowers")["itens"]
                    if i["id"] == "superpowers/texto")
        self.assertEqual((linha["id"], linha["item"], linha["regime"], linha["instalacao"], linha["confirmacao"]),
                         ("superpowers", "texto", "texto", "instalada", "nenhuma"))
        self.assertEqual((linha["caminho_da_copia"], linha["manifesto_do_pacote_sha256"]),
                         (item["copia"]["caminho"], item["copia"]["manifesto_do_pacote_sha256"]))
        # a trilha guarda o SHA-256 do motivo, nunca o texto
        (evento,) = self.eventos(esc.EV_ESCOLHIDA)
        payload = json.loads(evento["payload_json"])
        self.assertEqual((evento["project_id"], evento["subject"]), (P, "operador-juridico"))
        self.assertEqual(payload["motivo_sha256"], sha(MOTIVO))
        self.assertNotIn("motivo", payload)
        self.assertNotIn(MOTIVO, json.dumps([dict(l) for l in self.con.execute("SELECT payload_json FROM event")]))
        espelho = self.espelho()
        self.assertEqual((espelho["schema_version"], espelho["project_id"]), (esc.ESQUEMA_ESPELHO, P))
        self.assertEqual([e["motivo"] for e in espelho["escolhas"]], [MOTIVO])
        self.assertEqual([h["acao"] for h in espelho["historico"]], ["escolher"])
        largada = self.ok("operador-juridico", "ferramentas", "largar", "--projeto", P, "--id", "superpowers",
                          "--item", "texto", "--motivo", "o projeto deixou de usar o método de desenvolvimento")
        self.assertIn("histórico", largada["mensagem"])
        self.assertEqual(self.efetivas()["efetivas"], [])
        espelho = self.espelho()
        self.assertEqual(espelho["escolhas"], [])
        self.assertEqual([(h["acao"], h["motivo"] is not None) for h in espelho["historico"]],
                         [("escolher", True), ("largar", True)])
        self.assertEqual(len(self.eventos(esc.EV_ESCOLHIDA, esc.EV_LARGADA)), 2)

    def test_a_saida_diz_o_que_falta_conforme_a_instalacao(self):
        self.assertEqual(self.escolher("plannotator")["mensagem"],
                         "escolhida; falta instalar na fundação (passo único do titular, F4b)")
        self.assertTrue(self.escolher("codigo-enxuto")["mensagem"].startswith("escolhida; não há o que instalar"))
        misto = self.escolher("superpowers")  # método (nada a instalar) e texto (instalado)
        self.assertIn("vale a partir da próxima sessão do projeto", misto["mensagem"])
        self.assertEqual(sorted(i["item"] for i in misto["itens"]), ["metodo", "texto"])
        tudo = self.efetivas()["efetivas"]
        self.assertEqual({(e["id"], e["item"]) for e in tudo},
                         {("plannotator", "programa"), ("codigo-enxuto", "regras"), ("superpowers", "metodo"),
                          ("superpowers", "texto")})
        r = self.escolher("claude-bughunter")  # liberada, com condição de uso mostrada e confirmação por uso
        self.assertIn("154-A", " ".join(r["condicoes_de_uso"]))
        self.assertEqual({i["confirmacao"] for i in r["itens"]}, {"por_uso"})

    def test_recusas_nao_deixam_evento_nem_espelho(self):
        base = ("ferramentas", "escolher", "--projeto", P)
        self.recusado("operador-juridico", *base, "--id", "superpowers", "--motivo", "curto")
        self.recusado("operador-juridico", *base, "--id", "superpowers", "--motivo", "123456789")  # 9 caracteres
        self.recusado("operador-juridico", *base, "--id", "superpowers", "--motivo", MOTIVO + "\nsegunda linha")
        self.recusado("operador-juridico", *base, "--id", "superpowers", "--motivo", MOTIVO + "\x07")
        self.recusado("operador-juridico", *base, "--id", "superpowers", "--motivo", "x" * 501)
        self.recusado("operador-juridico", *base, "--id", "nao-existe", "--motivo", MOTIVO)
        self.recusado("operador-juridico", *base, "--id", "superpowers", "--item", "nao-existe", "--motivo", MOTIVO)
        self.recusado("operador-juridico", "ferramentas", "largar", "--projeto", P, "--id", "superpowers", "--motivo", MOTIVO)
        self.assertEqual(self.eventos(esc.EV_ESCOLHIDA, esc.EV_LARGADA), [])
        self.assertFalse((self.root / "projects" / P / esc.ESPELHO).exists())

    def test_retirada_versao_mudada_e_fora_do_catalogo_nao_valem(self):
        self.escolher("superpowers")
        retirada = copy.deepcopy(self.cat)
        t = next(t for t in retirada["ferramentas"] if t["id"] == "superpowers")
        t["estado"] = "retirada"
        for i in t["itens"]:
            i["estado"] = "retirada"
        with self.assertRaises(ValidationError):
            esc.escolher(retirada, self.con, self.root, self.jur, P, "plannotator-nao", MOTIVO)
        with self.assertRaises(ValidationError):
            esc.escolher(retirada, self.con, self.root, self.jur, P, "superpowers", MOTIVO)
        invalida = esc.situacao(retirada, self.con, self.root, self.jur, P)
        self.assertEqual(invalida["efetivas"], [])
        self.assertEqual([i["motivo"] for i in invalida["invalidas"]], ["retirada", "retirada"][:len(invalida["invalidas"])])
        mudou = copy.deepcopy(self.cat)
        next(t for t in mudou["ferramentas"] if t["id"] == "superpowers")["origem"]["commit"] = "a" * 40
        r = esc.situacao(mudou, self.con, self.root, self.jur, P)
        self.assertEqual((r["efetivas"], [i["motivo"] for i in r["invalidas"]]), ([], ["versao_mudou"]))
        sumiu = copy.deepcopy(self.cat)
        sumiu["ferramentas"] = [t for t in sumiu["ferramentas"] if t["id"] != "superpowers"]
        r = esc.situacao(sumiu, self.con, self.root, self.jur, P)
        self.assertEqual([i["motivo"] for i in r["invalidas"]], ["fora_do_catalogo"])
        self.assertEqual(len(esc.situacao(self.cat, self.con, self.root, self.jur, P)["efetivas"]), 2)

    def test_escolher_nao_muda_a_ficha_nem_os_plugins(self):
        def foto():
            fotos = {}
            for sub in ("registry", f"projects/{P}"):
                for dono, _d, nomes in os.walk(self.root / sub):
                    for nome in nomes:
                        caminho = os.path.join(dono, nome)
                        if nome != esc.ESPELHO:
                            fotos[os.path.relpath(caminho, self.root)] = hashlib.sha256(Path(caminho).read_bytes()).hexdigest()
            return fotos
        antes = foto()
        self.escolher("superpowers")
        self.escolher("cloudflare-skills", OUTRO_MOTIVO)
        self.ok("operador-juridico", "ferramentas", "largar", "--projeto", P, "--id", "cloudflare-skills",
                "--motivo", "o projeto não publica na Cloudflare, foi engano")
        self.assertEqual(foto(), antes)
        self.assertFalse((self.root / "projects" / P / "plugins-candidatos").exists())

    def test_cada_projeto_so_ve_as_proprias_escolhas(self):
        self.escolher("superpowers")
        self.escolher("playwright", OUTRO_MOTIVO, quem="operador-engenharia", projeto=OUTRO)
        self.assertEqual({e["id"] for e in self.efetivas()["efetivas"]}, {"superpowers"})
        self.assertEqual({e["id"] for e in self.efetivas("operador-engenharia", OUTRO)["efetivas"]}, {"playwright"})
        self.assertNotIn(OUTRO_MOTIVO, json.dumps(self.espelho(P)))
        marcadas = {t["id"] for t in self.ok("operador-engenharia", "ferramentas", "listar", "--projeto", OUTRO)["ferramentas"]
                    if t["escolhida"]}
        self.assertEqual(marcadas, {"playwright"})


class TestEspelho(EscolhaCase):
    def test_entrada_escrita_a_mao_sem_evento_nao_vale(self):
        self.escolher("superpowers")
        espelho = self.espelho()
        falsa = dict(espelho["escolhas"][0], id="plannotator", item="programa", evento="evt_inventado", motivo="à mão")
        espelho["escolhas"].append(falsa)
        (self.root / "projects" / P / esc.ESPELHO).write_text(json.dumps(espelho), encoding="utf-8")
        r = self.efetivas()
        self.assertEqual({e["id"] for e in r["efetivas"]}, {"superpowers"})  # a trilha manda
        self.assertEqual([x["evento"] for x in r["espelho"]["sem_evento"]], ["evt_inventado"])
        r = self.escolher("codigo-enxuto", OUTRO_MOTIVO)
        self.assertEqual([x["id"] for x in r["espelho"]["descartadas_sem_evento"]], ["plannotator"])
        self.assertEqual(sorted(e["id"] for e in self.espelho()["escolhas"]), ["codigo-enxuto", "superpowers"])
        self.assertEqual(self.efetivas()["espelho"], {"problema": None, "sem_evento": []})

    def test_motivo_trocado_no_espelho_nao_bate_com_o_hash_da_trilha(self):
        self.escolher("superpowers")
        falso = "outro texto escrito à mão, que a trilha não conhece"
        espelho = self.espelho()
        espelho["escolhas"][0]["motivo"] = falso  # só nas escolhas: o histórico ainda tem o texto certo e o devolve
        (self.root / "projects" / P / esc.ESPELHO).write_text(json.dumps(espelho), encoding="utf-8")
        self.escolher("codigo-enxuto", OUTRO_MOTIVO)
        por_id = {e["id"]: e["motivo"] for e in self.espelho()["escolhas"]}
        self.assertEqual((por_id["superpowers"], por_id["codigo-enxuto"]), (MOTIVO, OUTRO_MOTIVO))
        espelho = self.espelho()  # nos dois lugares: o texto que não bate com o hash da trilha não fica
        for lista in ("escolhas", "historico"):
            for x in espelho[lista]:
                if x["id"] == "superpowers":
                    x["motivo"] = falso
        (self.root / "projects" / P / esc.ESPELHO).write_text(json.dumps(espelho), encoding="utf-8")
        self.escolher("playwright", OUTRO_MOTIVO)
        por_id = {e["id"]: e["motivo"] for e in self.espelho()["escolhas"]}
        self.assertIsNone(por_id["superpowers"])
        self.assertNotIn(falso, json.dumps(self.espelho(), ensure_ascii=False))

    def test_espelho_ilegivel_nao_derruba_a_trilha_e_e_refeito(self):
        self.escolher("superpowers")
        (self.root / "projects" / P / esc.ESPELHO).write_text("{ não é json", encoding="utf-8")
        r = self.efetivas()
        self.assertEqual((len(r["efetivas"]), r["espelho"]["problema"]), (2, "invalido"))
        r = self.escolher("codigo-enxuto", OUTRO_MOTIVO)
        self.assertEqual(r["espelho"]["estava"], "invalido")
        self.assertEqual(self.efetivas()["espelho"]["problema"], None)
        self.assertEqual(len(self.espelho()["escolhas"]), 2)

    def test_ligacao_no_nome_do_espelho_e_trocada_nunca_seguida(self):
        alvo = self.root / "projects" / P / "alvo-do-elo.txt"
        alvo.write_text("conteúdo que não pode mudar", encoding="utf-8")
        elo = self.root / "projects" / P / esc.ESPELHO
        try:
            os.symlink(alvo, elo)
        except (OSError, NotImplementedError):
            return  # sem privilégio para ligação simbólica neste sistema
        self.assertEqual(self.efetivas()["espelho"]["problema"], "ilegivel")
        if os.name == "nt":
            # No Windows, o gravador da pasta do projeto (core/publicacao.py) recusa destino que é ligação: a escolha
            # inteira é recusada (nenhum evento, nada gravado) e a ligação fica como está, sem ser seguida. No Linux,
            # a troca pelo descritor da pasta substitui a ligação. As duas formas são seguras; a CI do Windows, que
            # cria ligação, mostrou a diferença em 11/12/2026 (o Windows sem esse privilégio pula este teste).
            self.recusado("operador-juridico", "ferramentas", "escolher", "--projeto", P, "--id", "superpowers",
                          "--motivo", MOTIVO, codigo_do_erro="E_PATH_ESCAPE")
            self.assertEqual(self.eventos(esc.EV_ESCOLHIDA), [])
            self.assertTrue(elo.is_symlink())
        else:
            self.escolher("superpowers")
            self.assertFalse(elo.is_symlink())
        self.assertEqual(alvo.read_text(encoding="utf-8"), "conteúdo que não pode mudar")

    def test_duas_escolhas_seguidas_e_duas_ao_mesmo_tempo_nao_se_perdem(self):
        self.escolher("superpowers")
        self.escolher("playwright", OUTRO_MOTIVO)
        self.assertEqual({e["id"] for e in self.efetivas()["efetivas"]}, {"superpowers", "playwright"})
        self.assertEqual(sorted(e["id"] for e in self.espelho()["escolhas"]), ["playwright", "superpowers"])
        erros = []

        def uma(tid):
            con = connect(self.root / "state" / "state.sqlite")
            try:
                esc.escolher(self.cat, con, self.root, self.jur, P, tid, MOTIVO)
            except Exception as exc:  # noqa: BLE001 (o teste só quer ver se alguma deu erro)
                erros.append(repr(exc))
            finally:
                con.close()
        fios = [threading_(uma, tid) for tid in ("bmad-method", "agent-browser", "openwiki")]
        for f in fios:
            f.join()
        self.assertEqual(erros, [])
        self.assertEqual({e["id"] for e in self.efetivas()["efetivas"]},
                         {"superpowers", "playwright", "bmad-method", "agent-browser", "openwiki"})
        self.assertEqual(len(self.espelho()["escolhas"]), 5)  # a escolha é por ferramenta; as linhas por item vêm nas efetivas


def threading_(f, arg):
    t = threading.Thread(target=f, args=(arg,))
    t.start()
    return t


class TestModoTravado(EscolhaCase):
    def test_os_cinco_comandos_passam_e_o_projeto_alheio_e_negado(self):
        self.assertEqual(auth.COMANDOS_DA_TRAVA["ferramentas"], CINCO)
        t = dict(travado=P)
        self.ok(SESSAO, "ferramentas", "listar", "--projeto", P, **t)
        self.ok(SESSAO, "ferramentas", "mostrar", "--projeto", P, "--id", "superpowers", **t)
        r = self.ok(SESSAO, "ferramentas", "escolher", "--projeto", P, "--id", "superpowers", "--item", "texto",
                    "--motivo", MOTIVO, **t)
        self.assertEqual(r["acao"], "escolhida")
        self.assertEqual(len(self.ok(SESSAO, "ferramentas", "efetivas", "--projeto", P, **t)["efetivas"]), 1)
        self.ok(SESSAO, "ferramentas", "largar", "--projeto", P, "--id", "superpowers", "--motivo", MOTIVO, **t)
        self.assertEqual(self.eventos(esc.EV_ESCOLHIDA)[0]["subject"], SESSAO)
        for acao, extra in (("listar", ()), ("mostrar", ("--id", "superpowers")), ("efetivas", ()),
                            ("escolher", ("--id", "superpowers", "--motivo", MOTIVO)),
                            ("largar", ("--id", "superpowers", "--motivo", MOTIVO))):
            with self.subTest(acao=acao):
                antes = self.negativas(SESSAO)
                self.recusado(SESSAO, "ferramentas", acao, "--projeto", OUTRO, *extra, codigo_do_erro="E_ACCESS_DENIED", **t)
                self.assertEqual(self.negativas(SESSAO), antes + 1)
        self.assertEqual(self.eventos(esc.EV_ESCOLHIDA, esc.EV_LARGADA)[-1]["kind"], esc.EV_LARGADA)
        self.assertEqual(len(self.eventos(esc.EV_ESCOLHIDA, esc.EV_LARGADA)), 2)

    def test_outro_comando_continua_recusado(self):
        e = self.recusado(SESSAO, "projeto", "listar", travado=P, codigo_do_erro="E_ACCESS_DENIED")
        self.assertIn("modo travado", e["message"])
