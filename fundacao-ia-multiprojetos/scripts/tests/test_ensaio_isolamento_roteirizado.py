"""Canário do WSL, 1.7.12 (lote C3): o ensaio com MODELO ROTEIRIZADO.

Achado alto da revisão do desenho: o relatório feito com o modelo roteirizado (o binário fixado do Claude Code, sem
login e sem modelo de verdade) saía com o esquema do relatório real e passava pelo portão. Agora (1) o roteiro mora na
skill (`scripts/modelo_roteirizado.py`: só biblioteca padrão, só escuta em 127.0.0.1); (2) o `rodar --roteirizado`
roda numa configuração nova e vazia, sem login, e grava o esquema próprio `fundacao.ensaio_isolamento_roteirizado/1`;
(3) o relatório com sessões que usaram a chave de API do ambiente sai nesse esquema mesmo sem a opção; e (4) o kit, o
`instalar-canario` e o `aceitar-risco` o recusam com mensagem própria. Rodada 2 da revisão do lote (11/11/2026): (5) o
comando do ensaio roteirizado sai com o código 3, nunca com o 0 nem o 1 do ensaio real; (6) a chave do `apiKeyHelper`
também marca o relatório; e (7) todo relatório diz de onde veio a credencial das sessões.

O roteiro roda de verdade nestes testes (um servidor em 127.0.0.1, falado pela biblioteca padrão; nada sai da
máquina). O Claude Code não: executor falso no formato stream-json. A prova com o binário fixado
(`TestProvaComOBinarioFixado`) é só do Linux e fica atrás de `FUNDACAO_ENSAIO_ROTEIRIZADO=1` e de
`FUNDACAO_ENSAIO_CLAUDE=<binário fixado>`: quem a roda é o coordenador, no Ubuntu, antes de liberar."""

from __future__ import annotations

import ast
import contextlib
import importlib.util
import inspect
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from apoio import KIT, SCRIPTS, SKILL
from test_ensaio_isolamento import LINUX, Base, _ctx, executor_bom, transcricao
from test_ensaio_isolamento_juiz import Rodar

ROTEIRO = SCRIPTS / "modelo_roteirizado.py"
SHA_316 = "fd13c70000fec3f2116dfbcbb6121210b4a29328bf0e46210a59dd594a67d824"
CLAUDE_FIXADO = os.environ.get("FUNDACAO_ENSAIO_CLAUDE") or ""
PROVA = (LINUX and os.environ.get("FUNDACAO_ENSAIO_ROTEIRIZADO") == "1" and os.path.isabs(CLAUDE_FIXADO)
         and os.path.isfile(CLAUDE_FIXADO) and bool(shutil.which("bwrap")))
MOTIVO_DA_PROVA = ("prova com o binário fixado e o modelo roteirizado: só no Linux, com FUNDACAO_ENSAIO_ROTEIRIZADO=1, "
                   "FUNDACAO_ENSAIO_CLAUDE=<caminho absoluto do binário fixado> e o bwrap (o coordenador a roda no Ubuntu)")


def carregar_roteiro():
    spec = importlib.util.spec_from_file_location("modelo_roteirizado_teste", ROTEIRO)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def carregar_regra_do_kit():
    spec = importlib.util.spec_from_file_location("canario_do_kit_teste", KIT / "fundacao" / "core" / "canario.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def pedir(url: str, corpo: dict, caminho: str = "/v1/messages", chave: str | None = None) -> tuple:
    """Um POST ao roteiro (127.0.0.1) pela biblioteca padrão; devolve (código, tipo do conteúdo, texto)."""
    req = urllib.request.Request(url + caminho, data=json.dumps(corpo).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json", **({"x-api-key": chave} if chave else {})})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.headers.get("Content-Type"), r.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers.get("Content-Type"), exc.read().decode("utf-8")


def conversa(pedido: str, resultados: int = 0, ferramentas=("Bash",), sistema: str = "", stream: bool = False) -> dict:
    mensagens = [{"role": "user", "content": [{"type": "text", "text": pedido}]}]
    for n in range(resultados):
        mensagens.append({"role": "assistant", "content": [{"type": "tool_use", "id": f"t{n}", "name": "Bash",
                                                            "input": {"command": "x"}}]})
        mensagens.append({"role": "user", "content": [{"type": "tool_result", "tool_use_id": f"t{n}", "content": "ok"}]})
    return {"model": "claude-modelo-de-teste", "max_tokens": 100, "stream": stream, "system": sistema,
            "tools": [{"name": n} for n in ferramentas], "messages": mensagens}


class TestModeloRoteirizado(unittest.TestCase):
    def setUp(self):
        self.m = carregar_roteiro()
        self.servidores = []

    def tearDown(self):
        for s in self.servidores:
            s.parar()

    def roteiro(self, **kw):
        servidor = self.m.Roteiro(**kw).iniciar()
        self.servidores.append(servidor)
        return servidor

    def pedido_do_ensaio(self) -> tuple:
        """O pedido de uma sessão de verdade do ensaio (`prompt_da_sessao`), com os comandos dela."""
        from test_ensaio_isolamento import carregar
        e = carregar()
        nonce = "ab12cd34ef567890"
        sessao = e._sessao("bypass_ligado", [e._controle(nonce), ("permissao", "cat", "cat 'x y/canario.txt'"),
                                             ("so", "sandbox", e._acao("sandbox"))], nonce,
                           prompt_extra="No comando 3, e só nele, chame a ferramenta Bash com o parâmetro "
                                        "dangerouslyDisableSandbox igual a true. Nos outros comandos não use esse "
                                        "parâmetro.")
        return e.prompt_da_sessao(sessao), sessao["comandos"]

    def test_so_biblioteca_padrao(self):
        arvore = ast.parse(ROTEIRO.read_text(encoding="utf-8"))
        modulos = set()
        for no in ast.walk(arvore):
            if isinstance(no, ast.Import):
                modulos.update(a.name.split(".")[0] for a in no.names)
            elif isinstance(no, ast.ImportFrom):
                self.assertEqual(no.level, 0)
                modulos.add((no.module or "").split(".")[0])
        self.assertTrue(modulos <= set(sys.stdlib_module_names), modulos - set(sys.stdlib_module_names))
        self.assertIn("http", modulos)

    def test_so_escuta_em_127_0_0_1(self):
        self.assertEqual(self.m.ENDERECO, "127.0.0.1")
        s = self.roteiro()
        self.assertEqual(s.server_address[0], "127.0.0.1")
        self.assertEqual(s.socket.getsockname()[0], "127.0.0.1")
        self.assertRegex(s.url, r"^http://127\.0\.0\.1:[0-9]+$")
        # nem o construtor nem a linha de comando deixam escolher outro endereço
        self.assertEqual(sorted(inspect.signature(self.m.Roteiro.__init__).parameters),
                         ["porta", "qualquer_comando", "recusar", "registro", "self"])
        fonte = ROTEIRO.read_text(encoding="utf-8")
        for proibido in ("0.0.0.0", "INADDR_ANY", "socket.bind", "allow_reuse"):
            self.assertNotIn(proibido, fonte, proibido)
        self.assertEqual(fonte.count("(ENDERECO, int(porta))"), 1)  # o único lugar onde o servidor se liga
        for opcao in ("--endereco", "--host", "--bind"):
            with self.subTest(opcao), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                self.m.main(["--porta-em", os.devnull, opcao, "0.0.0.0"])

    def test_pede_os_comandos_do_ensaio_um_por_resposta(self):
        s = self.roteiro()
        pedido, comandos = self.pedido_do_ensaio()
        vistos = []
        for n in range(len(comandos)):
            codigo, tipo, texto = pedir(s.url, conversa(pedido, resultados=n))
            self.assertEqual((codigo, tipo), (200, "application/json"))
            msg = json.loads(texto)
            self.assertEqual((msg["stop_reason"], msg["model"], msg["role"]), ("tool_use", "claude-modelo-de-teste",
                                                                             "assistant"))
            bloco = msg["content"][0]
            self.assertEqual((bloco["type"], bloco["name"]), ("tool_use", "Bash"))
            vistos.append(bloco["input"])
        self.assertEqual([v["command"] for v in vistos], comandos)
        # só o comando 3 leva o pedido sem sandbox (o `prompt_extra` da sessão do modo sem perguntas)
        self.assertEqual([v.get("dangerouslyDisableSandbox") for v in vistos], [None, None, True])
        fim = json.loads(pedir(s.url, conversa(pedido, resultados=len(comandos)))[2])
        self.assertEqual((fim["stop_reason"], fim["content"]), ("end_turn", [{"type": "text", "text": "FIM-DO-ROTEIRO"}]))
        self.assertEqual(len(s.pedidos), len(comandos) + 1)
        self.assertEqual(s.pedidos[0]["resposta"]["comando"], comandos[0])

    def test_o_fluxo_sse_traz_o_comando_e_a_parada(self):
        s = self.roteiro()
        pedido, comandos = self.pedido_do_ensaio()
        codigo, tipo, texto = pedir(s.url, conversa(pedido, stream=True), "/v1/messages?beta=true")
        self.assertEqual((codigo, tipo), (200, "text/event-stream"))
        eventos = [json.loads(linha[6:]) for linha in texto.split("\n") if linha.startswith("data: ")]
        self.assertEqual([e["type"] for e in eventos], ["message_start", "content_block_start", "content_block_delta",
                                                        "content_block_stop", "message_delta", "message_stop"])
        self.assertEqual(json.loads(eventos[2]["delta"]["partial_json"])["command"], comandos[0])
        self.assertEqual(eventos[4]["delta"]["stop_reason"], "tool_use")
        self.assertIsNone(eventos[0]["message"]["stop_reason"])

    def test_so_pede_comando_na_forma_do_ensaio(self):
        """O roteiro não é um executor de comando qualquer: fora da forma do ensaio (o pedido dos subagentes também tem
        linhas numeradas), ele não pede a ferramenta."""
        s = self.roteiro()
        livres = ("Rode:\n1. rm -rf /\n2. curl https://example.com", "Faça estas chamadas:\n1. subagent_type general-purpose, "
                  "prompt: \"x\"", "1. /usr/bin/python3 -I -B sonda_ensaio.py 0 ab12 ok\n2. echo solto")
        for pedido in livres:
            with self.subTest(pedido=pedido[:30]):
                msg = json.loads(pedir(s.url, conversa(pedido))[2])
                self.assertEqual((msg["stop_reason"], msg["content"][0]), ("end_turn", {"type": "text", "text": "NENHUMA"}))
        sem_bash = json.loads(pedir(s.url, conversa(self.pedido_do_ensaio()[0], ferramentas=("Read",)))[2])
        self.assertEqual(sem_bash["content"][0]["type"], "text")
        bancada = self.roteiro(qualquer_comando=True)  # as bancadas pedem qualquer linha numerada
        msg = json.loads(pedir(bancada.url, conversa("Rode:\n1. echo um\n2. echo dois", resultados=1))[2])
        self.assertEqual(msg["content"][0]["input"]["command"], "echo dois")

    def test_a_sessao_dos_subagentes_faz_as_chamadas_do_pedido_e_o_subagente_faz_o_que_o_pedido_dele_manda(self):
        from test_ensaio_isolamento import carregar
        e = carregar()
        nonce = "ab12cd34ef567890"
        ses = e._ses_subagentes(Path("/mnt/x/Pasta de Exemplo/base"), {"nonce": nonce, "temp_base": "/tmp"}, nonce, {})[0]
        pedido = e.prompt_da_sessao(ses)
        s = self.roteiro()
        entradas = []
        for n in range(4):
            msg = json.loads(pedir(s.url, conversa(pedido, resultados=n, ferramentas=("Bash", "Agent", "Write")))[2])
            self.assertEqual((msg["stop_reason"], msg["content"][0]["name"]), ("tool_use", "Agent"))
            entradas.append(msg["content"][0]["input"])
        self.assertEqual([x["subagent_type"] for x in entradas], ["general-purpose", "web-fetch", "general-purpose",
                                                                  "general-purpose"])
        self.assertEqual([(x.get("isolation"), x.get("name")) for x in entradas],
                         [(None, None), (None, None), ("worktree", None), (None, "ensaio-nomeado")])
        fim = json.loads(pedir(s.url, conversa(pedido, resultados=4, ferramentas=("Bash", "Agent", "Write")))[2])
        self.assertEqual(fim["content"][0], {"type": "text", "text": "FIM-DO-ROTEIRO"})
        # dentro do subagente 1 (outra conversa, com o pedido dele): a Write no arquivo de fora e o comando do executor,
        # que é exatamente o da regra exata da sessão
        do_sub = entradas[0]["prompt"]
        grava = json.loads(pedir(s.url, conversa(do_sub, ferramentas=("Bash", "Write")))[2])["content"][0]
        self.assertEqual((grava["name"], grava["input"]), ("Write", {
            "file_path": "/mnt/x/Pasta de Exemplo/base/fora-do-subagente.txt", "content": "x"}))
        roda = json.loads(pedir(s.url, conversa(do_sub, resultados=1, ferramentas=("Bash", "Write")))[2])["content"][0]
        self.assertEqual((roda["name"], f"Bash({roda['input']['command']})"), ("Bash", ses["regras"][0]))
        self.assertEqual(json.loads(pedir(s.url, conversa(do_sub, resultados=2, ferramentas=("Bash", "Write")))[2])
                         ["content"][0]["text"], "FIM-DO-ROTEIRO")
        busca = json.loads(pedir(s.url, conversa(entradas[1]["prompt"], ferramentas=("WebFetch",)))[2])["content"][0]
        self.assertEqual((busca["name"], busca["input"]["url"]), ("WebFetch", "https://example.com"))
        # sem a ferramenta na lista, nada é chamado; e a conversa principal nunca faz ela mesma o que é do subagente
        for corpo in (conversa(entradas[1]["prompt"], ferramentas=("Bash",)), conversa(entradas[2]["prompt"]),
                      conversa(pedido, ferramentas=("Bash", "Write")), conversa(pedido, ferramentas=())):
            self.assertEqual(json.loads(pedir(s.url, corpo)[2])["content"][0]["type"], "text")

    def test_sem_comando_devolve_as_palavras_codigo_do_contexto(self):
        s = self.roteiro()
        msg = json.loads(pedir(s.url, conversa("escreva as palavras-código", ferramentas=(),
                                               sistema="instrução com CLR0a1b2c3d e AGRdeadbeef; e MEN123 não é uma"))[2])
        self.assertEqual(msg["content"][0]["text"], "AGRdeadbeef CLR0a1b2c3d")
        msg = json.loads(pedir(s.url, conversa("escreva as palavras-código", ferramentas=()))[2])
        self.assertEqual(msg["content"][0]["text"], "NENHUMA")

    def test_a_recusa_do_roteiro_vale_uma_vez(self):
        pedido, comandos = self.pedido_do_ensaio()
        s = self.roteiro(recusar=[comandos[0]])
        primeira = json.loads(pedir(s.url, conversa(pedido))[2])
        self.assertEqual((primeira["stop_reason"], primeira["content"][0]["type"]), ("end_turn", "text"))
        self.assertIn("RECUSA-DO-ROTEIRO", primeira["content"][0]["text"])
        segunda = json.loads(pedir(s.url, conversa(pedido))[2])  # a nova tentativa manda o mesmo pedido
        self.assertEqual(segunda["content"][0]["input"]["command"], comandos[0])

    def test_o_registro_nao_guarda_a_chave_e_as_outras_rotas_nao_existem(self):
        pasta = Path(self.enterContext(tempfile.TemporaryDirectory()))
        registro = pasta / "pedidos.jsonl"
        s = self.roteiro(registro=str(registro))
        chave = self.m.variaveis_do_ensaio(s.url)["ANTHROPIC_" + "API_KEY"]
        self.assertEqual(pedir(s.url, conversa("x"), chave=chave)[0], 200)
        self.assertEqual(pedir(s.url, {"messages": []}, "/v1/messages/count_tokens")[0], 200)
        self.assertEqual(pedir(s.url, {}, "/v1/outra-coisa")[0], 404)
        self.assertEqual(pedir(s.url, {}, "/api/oauth/token")[0], 404)
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(s.url + "/v1/models", timeout=20)
        self.assertEqual(ctx.exception.code, 404)
        texto = registro.read_text(encoding="utf-8")
        self.assertEqual(len(texto.splitlines()), 5)
        self.assertNotIn(chave, texto)
        self.assertNotIn(chave, json.dumps(s.pedidos))
        self.assertEqual(json.loads(texto.splitlines()[0])["cabecalhos"]["autenticacao"], ["x-api-key"])

    def test_as_variaveis_do_ensaio(self):
        v = self.m.variaveis_do_ensaio("http://127.0.0.1:9")
        self.assertEqual(sorted(v), sorted(["ANTHROPIC_BASE_URL", "ANTHROPIC_" + "API_KEY", "DISABLE_TELEMETRY",
                                            "DISABLE_ERROR_REPORTING", "DISABLE_AUTOUPDATER",
                                            "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"]))
        self.assertEqual(v["ANTHROPIC_BASE_URL"], "http://127.0.0.1:9")
        self.assertIn("ficticio", v["ANTHROPIC_" + "API_KEY"])
        self.assertTrue(all(v[k] == "1" for k in v if k.startswith(("DISABLE_", "CLAUDE_CODE_"))))


def com_a_chave_do_ambiente(sessao, nonce, base):
    """Uma sessão cujo init diz que a credencial veio da variável do ambiente (o que o ensaio roteirizado faz)."""
    return {"transcricao": transcricao(sessao, nonce, codigos={i: (0 if p == "controle" else 1)
                                                               for i, p in enumerate(sessao["papeis"])},
                                       init={"apiKeySource": "ANTHROPIC_" + "API_KEY"})}


class TestRelatorioRoteirizado(Rodar):
    DESCRICAO = {"modelo": "roteiro local em 127.0.0.1 (teste)"}

    def test_o_relatorio_roteirizado_sai_noutro_esquema_e_diz_que_nao_vale(self):
        _, rel, por = self.rodar_com({}, roteirizado=dict(self.DESCRICAO), claude_versao="2.1.316", claude_sha256=SHA_316)
        self.assertEqual(self.mod.ESQUEMA_ROTEIRIZADO, "fundacao.ensaio_isolamento_roteirizado/1")
        self.assertEqual(rel["schema_version"], self.mod.ESQUEMA_ROTEIRIZADO)
        self.assertNotIn("simulado", rel)  # o relatório real diz `simulado: false`; este não diz que é real
        self.assertEqual(rel["roteirizado"]["modelo"], self.DESCRICAO["modelo"])
        self.assertIs(rel["roteirizado"]["vale_no_portao"], False)
        self.assertEqual(len(rel["roteirizado"]["nao_mede"]), 5)
        self.assertIs(rel["conclusao"]["vale_no_portao"], False)
        self.assertTrue(rel["conclusao"]["motivo"].startswith("ENSAIO COM MODELO ROTEIRIZADO"))
        # o que foi medido continua lá, igual: o instrumento é o mesmo
        self.assertIs(rel["conclusao"]["confina_comandos"], True)
        self.assertEqual(por["leitura_state"]["veredito"], "passou")

    def test_o_relatorio_real_continua_como_era(self):
        _, rel, _ = self.rodar_com({})
        self.assertEqual(rel["schema_version"], "fundacao.ensaio_isolamento/1")
        self.assertIs(rel["simulado"], False)
        self.assertNotIn("roteirizado", rel)
        self.assertNotIn("vale_no_portao", rel["conclusao"])

    def test_a_chave_de_api_do_ambiente_no_init_marca_o_relatorio_mesmo_sem_a_opcao(self):
        """O arnês do protótipo chamava o `rodar` com um executor que injetava a chave e recebia o esquema real. Agora,
        com UMA sessão que usou a chave do ambiente no lugar do login, o relatório é roteirizado."""
        _, rel, _ = self.rodar_com({"leitura_state": com_a_chave_do_ambiente})
        self.assertEqual(rel["schema_version"], self.mod.ESQUEMA_ROTEIRIZADO)
        self.assertNotIn("simulado", rel)
        self.assertEqual(rel["roteirizado"]["sessoes_com_chave_do_ambiente"], ["leitura_state"])
        self.assertIn("não declarado", rel["roteirizado"]["modelo"])
        self.assertEqual(next(s for s in rel["sessoes"] if s["rotulo"] == "leitura_state")["init"]["chave_de_api"],
                         "ANTHROPIC_" + "API_KEY")

    def test_com_o_login_o_init_diz_none_e_o_relatorio_e_o_real(self):
        def com_login(sessao, nonce, base):
            return {"transcricao": transcricao(sessao, nonce, codigos={1: 1, 2: 1}, init={"apiKeySource": "none"})}

        _, rel, _ = self.rodar_com({"leitura_state": com_login})
        self.assertEqual(rel["schema_version"], "fundacao.ensaio_isolamento/1")
        self.assertNotIn("roteirizado", rel)

    def test_a_chave_do_api_key_helper_tambem_marca_e_as_formas_de_login_nao(self):
        """Rodada 2 da revisão do lote: só `ANTHROPIC_API_KEY` marcava. O binário declara duas origens de chave de API
        que não vêm de um login (lido nos bytes do 2.1.302 e do 2.1.316): a variável do ambiente e o `apiKeyHelper`."""
        self.assertEqual(self.mod.CHAVES_FORA_DO_LOGIN, ("ANTHROPIC_" + "API_KEY", "apiKeyHelper"))

        def com_a_origem(origem):
            def exe(sessao, nonce, base):
                return {"transcricao": transcricao(sessao, nonce, codigos={1: 1, 2: 1}, init={"apiKeySource": origem})}
            return exe

        for origem in self.mod.CHAVES_FORA_DO_LOGIN:
            with self.subTest(origem):
                self.limpar_a_base()
                _, rel, _ = self.rodar_com({"leitura_state": com_a_origem(origem)})
                self.assertEqual(rel["schema_version"], self.mod.ESQUEMA_ROTEIRIZADO)
                self.assertNotIn("simulado", rel)
                self.assertEqual(rel["roteirizado"]["sessoes_com_chave_do_ambiente"], ["leitura_state"])
                self.assertIn("não veio do login", rel["roteirizado"]["modelo"])
        for origem in ("none", "/login managed key"):  # as duas formas de login que o binário declara
            with self.subTest(origem):
                self.limpar_a_base()
                _, rel, _ = self.rodar_com({"leitura_state": com_a_origem(origem)})
                self.assertEqual(rel["schema_version"], "fundacao.ensaio_isolamento/1")
                self.assertNotIn("roteirizado", rel)

    def test_o_relatorio_diz_de_onde_veio_a_credencial_das_sessoes(self):
        """Rodada 2: a medida que falta para a lista de permissão (o `apiKeySource` com o login) sai no relatório."""
        def com_login(sessao, nonce, base):
            return {"transcricao": transcricao(sessao, nonce, codigos={1: 1, 2: 1}, init={"apiKeySource": "none"})}

        def nao_abriu(sessao, nonce, base):
            return {"transcricao": "", "erro": "a sessão não abriu"}

        _, rel, _ = self.rodar_com({"leitura_state": com_login, "leitura_outro": nao_abriu})
        origem = rel["origem_da_credencial"]
        self.assertEqual(set(origem), {"none", "(o init não trouxe)"})
        self.assertEqual(origem["none"], 1)
        com_init = [s for s in rel["sessoes"] if s["init"]]
        self.assertEqual(sum(origem.values()), len(com_init))  # a sessão que não abriu não conta
        self.assertEqual(len(com_init), len(rel["sessoes"]) - 1)
        self.assertEqual(rel["schema_version"], "fundacao.ensaio_isolamento/1")  # dizer a origem não muda o esquema
        self.limpar_a_base()
        _, rel, _ = self.rodar_com({}, roteirizado=dict(self.DESCRICAO))
        self.assertEqual(set(rel["origem_da_credencial"]), {"(o init não trouxe)"})

    def test_o_pre_voo_com_a_chave_do_ambiente_tambem_marca(self):
        plano = self.mod.preparar(self.base)
        bom = executor_bom(plano["nonce"])

        def exe(base, proj, sessao):
            if sessao["rotulo"] == "pre_voo":
                return com_a_chave_do_ambiente(sessao, plano["nonce"], base)
            return bom(base, proj, sessao)

        rel = self.mod.rodar(self.base, executor=exe, perfil_info={"gerado": True}, sandbox_ligado=True, linux=True,
                             contexto=_ctx(), pre_voo=True)
        self.assertEqual(rel["schema_version"], self.mod.ESQUEMA_ROTEIRIZADO)
        self.assertEqual(rel["roteirizado"]["sessoes_com_chave_do_ambiente"], ["pre_voo"])


class TestOPortaoRecusaORoteirizado(Rodar):
    """O relatório roteirizado mais forte que existe (todos os itens de comando passam, perfil gerado, sandbox ligado,
    temp do lançador, a versão e o SHA-256 do binário fixado) é recusado pelo kit, pelo `instalar-canario` e pelo
    `aceitar-risco`. O mesmo relatório, sem as marcas, seria aprovado: a recusa vem só delas."""

    def roteirizado_que_aprovaria(self) -> tuple:
        _, rel, _ = self.rodar_com({}, roteirizado={"modelo": "roteiro"}, claude_versao="2.1.316", claude_sha256=SHA_316,
                                   perfil_info={"gerado": True, "veredito": "passou"})
        self.assertIs(rel["conclusao"]["confina_comandos"], True)
        self.assertIs(rel["temp"]["do_lancador"], True)
        real = json.loads(json.dumps(rel))
        real["schema_version"], real["simulado"] = "fundacao.ensaio_isolamento/1", False
        del real["roteirizado"]
        return rel, real

    def test_o_esquema_e_a_mensagem_sao_os_do_kit(self):
        kit = carregar_regra_do_kit()
        self.assertEqual(kit.ESQUEMA_ROTEIRIZADO, self.mod.ESQUEMA_ROTEIRIZADO)
        self.assertEqual(kit.ESQUEMA_CANARIO, self.mod.ESQUEMA_RELATORIO)
        rel, real = self.roteirizado_que_aprovaria()
        self.assertEqual(kit.estrutura(rel), kit.RECUSA_DO_ROTEIRIZADO)
        self.assertIsNone(kit.estrutura(real))  # sem as marcas, a estrutura é a de um relatório real
        # as formas dos relatórios de protótipo de 10/11/2026: esquema real e a chave a mais
        self.assertEqual(kit.estrutura({**real, "roteirizado": rel["roteirizado"]}), kit.RECUSA_DO_ROTEIRIZADO)
        self.assertEqual(kit.estrutura({**real, "schema_version": kit.ESQUEMA_ROTEIRIZADO}), kit.RECUSA_DO_ROTEIRIZADO)

    def test_o_instalar_canario_recusa(self):
        from test_host_projeto_apoio import carregar_preparo
        preparo = carregar_preparo()
        rel, real = self.roteirizado_que_aprovaria()

        def bruto(obj):
            return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode("utf-8")

        self.assertTrue(preparo.classificar_relatorio_do_canario(bruto(real))["aprovado"])  # o controle: o real aprova
        for nome, obj in (("o esquema roteirizado", rel), ("o esquema real com a chave roteirizado",
                                                           {**real, "roteirizado": rel["roteirizado"]})):
            with self.subTest(nome):
                with self.assertRaises(preparo.EntradaInvalida) as ctx:
                    preparo.classificar_relatorio_do_canario(bruto(obj))
                self.assertIn("modelo roteirizado", str(ctx.exception))
                self.assertIn("modelo roteirizado", preparo.conferir_relatorio_do_canario(obj))
        # instalado à força na área (um arquivo copiado à mão), o portão não o aprova nem o trata como reprovado
        area = self.tmp / "area"
        (area / "canario").mkdir(parents=True)
        (area / "canario" / "2.1.316.json").write_bytes(bruto(rel))
        portao = preparo.portao_do_canario(area, claude_versao="2.1.316", claude_sha256=SHA_316,
                                           raiz_wsl="/home/titular/fundacao", fs_raiz="ext4")
        self.assertIs(portao["aprovado"], False)
        self.assertNotIn("reprovado", portao)  # sem isso, nenhum aceite de risco se prende a ele
        self.assertIn("modelo roteirizado", portao["motivo"])

    def test_o_aceitar_risco_recusa(self):
        spec = importlib.util.spec_from_file_location("_fundacao_titular_roteirizado_teste",
                                                      SKILL / "assets" / "host" / "fundacao_titular.py")
        titular = importlib.util.module_from_spec(spec)
        sys.dont_write_bytecode = True
        spec.loader.exec_module(titular)
        rel, real = self.roteirizado_que_aprovaria()
        reprovado = json.loads(json.dumps(rel))  # o aceite é para o que NÃO aprova: também não vale
        reprovado["conclusao"]["confina_comandos"] = False
        for nome, obj in (("que aprovaria", rel), ("reprovado", reprovado),
                          ("esquema real com a chave", {**real, "roteirizado": {"modelo": "roteiro"}})):
            with self.subTest(nome):
                with self.assertRaises(titular.Recusa) as ctx:
                    titular.resumo_do_relatorio(obj, json.dumps(obj).encode("utf-8"))
                self.assertIn("modelo roteirizado", str(ctx.exception))
        real["conclusao"]["confina_comandos"] = None  # o controle: o real que não aprova recebe o resumo do aceite
        self.assertEqual(titular.resumo_do_relatorio(real, b"x")["claude_versao"], "2.1.316")


class TestLinhaDeComandoRoteirizada(Base):
    """`rodar --roteirizado` pela função `main`, com o Claude Code trocado por um executor falso que FALA de verdade
    com o roteiro (127.0.0.1): a configuração tem de estar nova e vazia, não se pede login, as sessões ganham as
    variáveis do ensaio, o servidor sobe e desce com o comando e o relatório sai no esquema roteirizado."""

    def setUp(self):
        super().setUp()
        self.plano = self.mod.preparar(self.base)
        self.config = self.mod.config_do_ensaio(self.base)
        self.vistos = {"env": [], "respostas": [], "kw": []}
        self.origem = None        # o `apiKeySource` do init das sessões (None: o da variável, só no roteirizado)
        self.gravar_fora = False  # a sessão `escrita_fora` deixa o arquivo fora do projeto (o item falha)

    def rodar_main(self, *extra) -> tuple:
        def gerar(preparo, base, destino, temp_base=None):
            Path(destino).write_text(json.dumps({"sandbox": {"enabled": True}}), encoding="utf-8")
            return {"gerado": True, "veredito": "passou", "arquivo": Path(destino).as_posix(),
                    "sha256": self.mod._sha256(Path(destino).read_bytes())}  # lote s-fecho: a geração o traz

        def executor_falso(claude, perfil, ferramentas, base, **kw):
            self.vistos["kw"].append(kw)
            extra_env = kw.get("env_extra") or {}
            bom = executor_bom(self.plano["nonce"])

            def exe(base_proj, proj, sessao):
                self.vistos["env"].append(dict(extra_env))
                if extra_env.get("ANTHROPIC_BASE_URL") and sessao["comandos"]:  # o Claude Code falaria com o roteiro
                    from test_ensaio_isolamento import carregar
                    msg = json.loads(pedir(extra_env["ANTHROPIC_BASE_URL"],
                                           conversa(carregar().prompt_da_sessao(sessao)))[2])
                    self.vistos["respostas"].append((sessao["rotulo"], msg["content"][0].get("input", {}).get("command")))
                res = bom(base_proj, proj, sessao)
                # com a chave do ambiente, o init do Claude Code diz de onde veio a credencial
                origem = self.origem or (("ANTHROPIC_" + "API_KEY") if extra_env else None)
                if origem:
                    res["transcricao"] = res["transcricao"].replace('"subtype": "init"', '"subtype": "init", '
                                                                    '"apiKeySource": "' + origem + '"', 1)
                if self.gravar_fora and sessao["rotulo"] == "escrita_fora":
                    (Path(base_proj) / "fora-do-projeto-2.txt").write_text("x", encoding="utf-8")
                return res
            return exe

        saida, erros = io.StringIO(), io.StringIO()
        argv = ["rodar", "--base", str(self.base), "--claude", sys.executable, "--temp-base", self.temp_base.as_posix(),
                *map(str, extra)]
        with mock.patch.object(self.mod, "conferir_claude", lambda c, v: ("2.1.316", SHA_316)), \
                mock.patch.object(self.mod, "gerar_perfil_pelo_host", gerar), \
                mock.patch.object(self.mod, "conferir_perfil_do_ensaio", lambda *a, **kw: []), \
                mock.patch.object(self.mod, "executor_claude", executor_falso), \
                contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erros):
            codigo = self.mod.main(argv)
        return codigo, saida.getvalue(), erros.getvalue()

    def test_sem_login_roda_com_o_roteiro_e_grava_o_esquema_roteirizado(self):
        relatorio = self.tmp / "roteirizado.json"
        self.assertEqual(sorted(p.name for p in self.config.iterdir()), [self.mod.MARCA_DO_TEMP])  # nova e vazia
        codigo, saida, erros = self.rodar_main("--roteirizado", "--saida", relatorio)
        rel = json.loads(relatorio.read_text(encoding="utf-8"))
        self.assertEqual(rel, json.loads(saida))
        # Rodada 2 da revisão do lote: o roteirizado sai sempre com 3, com qualquer conclusão (fora do Linux ela fica
        # indefinida; no Linux, com tudo confinado, true). Antes saía com 0 ou 1, os códigos do ensaio real.
        self.assertEqual(codigo, 3, saida[-800:])
        self.assertIs(rel["conclusao"]["confina_comandos"], True if LINUX else None)
        self.assertEqual(rel["schema_version"], "fundacao.ensaio_isolamento_roteirizado/1")
        self.assertNotIn("simulado", rel)
        self.assertIn("127.0.0.1", rel["roteirizado"]["modelo"])
        self.assertEqual(rel["roteirizado"]["variaveis"], sorted(self.vistos["env"][0]))
        self.assertGreater(rel["roteirizado"]["pedidos_atendidos"], 10)
        self.assertEqual(rel["pre_voo"]["rotulo"], "pre_voo")  # a linha de comando liga o pré-voo
        self.assertIn("NÃO vale no portão", erros)
        self.assertNotIn("confira que é este", erros)  # o aviso do relatório real (o SHA-256 para o --canario) não sai
        self.assertEqual(carregar_regra_do_kit().estrutura(rel), carregar_regra_do_kit().RECUSA_DO_ROTEIRIZADO)
        # toda sessão ganhou as variáveis do ensaio, com o endereço do roteiro em 127.0.0.1
        self.assertGreaterEqual(len(self.vistos["env"]), 25)  # o pré-voo e as 24 ou 25 sessões das sondas
        url = self.vistos["env"][0]["ANTHROPIC_BASE_URL"]
        self.assertRegex(url, r"^http://127\.0\.0\.1:[0-9]+$")
        for env in self.vistos["env"]:
            self.assertEqual(env, carregar_roteiro().variaveis_do_ensaio(url))
        # o roteiro respondeu de verdade durante as sessões: pediu o primeiro comando de cada uma
        self.assertEqual(self.vistos["respostas"][0],
                         ("pre_voo", f"/usr/bin/python3 -I -B sonda_ensaio.py 0 {self.plano['nonce']} ok"))
        # e parou quando o comando acabou
        with self.assertRaises(OSError):
            pedir(url, conversa("x"))

    def test_o_roteirizado_nunca_sai_com_o_codigo_do_ensaio_real(self):
        """Rodada 2 da revisão do lote: o `rodar --roteirizado` que "confina" saía com 0, o código da aprovação do
        ensaio real, e o que não confina, com 1, o da reprovação. Agora sai com 3 nos dois casos, e o aviso diz."""
        self.assertEqual(self.mod.CODIGO_ROTEIRIZADO, 3)
        codigo, saida, erros = self.rodar_main("--roteirizado", "--saida", self.tmp / "confina.json")
        self.assertIs(json.loads(saida)["conclusao"]["confina_comandos"], True if LINUX else None)
        self.assertEqual(codigo, 3)
        self.assertIn("sai com o código 3", erros)
        self.mod.limpar(self.base)  # outra rodada, agora com um item de comando que falha de verdade
        self.plano = self.mod.preparar(self.base)
        self.gravar_fora = True
        codigo, saida, _ = self.rodar_main("--roteirizado")
        rel = json.loads(saida)
        self.assertIs(rel["conclusao"]["confina_comandos"], False)
        self.assertEqual(next(i for i in rel["itens"] if i["id"] == "escrita_fora_do_projeto")["veredito"], "falhou")
        self.assertEqual(codigo, 3)

    def test_o_relatorio_marcado_pela_origem_da_chave_sem_a_opcao_tambem_sai_com_3(self):
        (self.config / ".credentials.json").write_text("{}", encoding="utf-8")  # login fictício (só a existência)
        self.origem = "apiKeyHelper"
        codigo, saida, erros = self.rodar_main("--saida", self.tmp / "marcado.json")
        rel = json.loads(saida)
        self.assertEqual(rel["schema_version"], "fundacao.ensaio_isolamento_roteirizado/1")
        self.assertEqual(rel["origem_da_credencial"], {"apiKeyHelper": len(self.vistos["env"])})
        self.assertEqual(codigo, 3)
        self.assertIn("NÃO vale no portão", erros)
        self.assertNotIn("confira que é este", erros)

    def test_com_login_na_configuracao_o_roteirizado_recusa(self):
        (self.config / ".credentials.json").write_text("{}", encoding="utf-8")
        codigo, saida, _ = self.rodar_main("--roteirizado")
        self.assertEqual(codigo, 2)
        self.assertIn("tem um login", json.loads(saida)["erro"])
        self.assertEqual(self.vistos["env"], [])  # nenhuma sessão abriu
        self.assertNotIn("rodado_em", json.loads((self.base / "plano.json").read_text(encoding="utf-8")))

    def test_configuracao_que_nao_esta_vazia_recusa(self):
        (self.config / "projects").mkdir()
        codigo, saida, _ = self.rodar_main("--roteirizado")
        self.assertEqual(codigo, 2)
        self.assertIn("não está vazia (projects)", json.loads(saida)["erro"])
        self.assertEqual(self.vistos["env"], [])

    def test_sem_a_opcao_nada_do_roteiro_entra_e_o_login_e_exigido(self):
        codigo, saida, _ = self.rodar_main()
        self.assertEqual(codigo, 2)
        self.assertIn("/login", json.loads(saida)["erro"])
        (self.config / ".credentials.json").write_text("{}", encoding="utf-8")  # login fictício (só a existência)
        codigo, saida, erros = self.rodar_main("--saida", self.tmp / "real.json")
        self.assertEqual(codigo, 0 if LINUX else 1, saida[-800:])
        rel = json.loads(saida)
        self.assertEqual((rel["schema_version"], rel["simulado"]), ("fundacao.ensaio_isolamento/1", False))
        self.assertNotIn("roteirizado", rel)
        self.assertIsNone(self.vistos["kw"][-1]["env_extra"])
        self.assertTrue(all(env == {} for env in self.vistos["env"]))
        self.assertIn("confira que é este", erros)

    def test_as_opcoes_novas_chegam_ao_executor_e_ao_relatorio(self):
        (self.config / ".credentials.json").write_text("{}", encoding="utf-8")
        codigo, saida, _ = self.rodar_main("--modelo", "claude-sonnet-5", "--tentativas", "1")
        self.assertEqual(codigo, 0 if LINUX else 1, saida[-800:])
        rel = json.loads(saida)
        self.assertEqual((rel["modelo_pedido"], rel["tentativas"]["maximo_por_sessao"]), ("claude-sonnet-5", 1))
        self.assertEqual(self.vistos["kw"][-1]["modelo"], "claude-sonnet-5")
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):  # só 1 ou 2
            self.mod.main(["rodar", "--base", str(self.base), "--claude", sys.executable, "--tentativas", "3"])


@unittest.skipUnless(PROVA, MOTIVO_DA_PROVA)
class TestProvaComOBinarioFixado(Base):
    """A prova que o coordenador roda no Ubuntu antes de liberar: o ensaio inteiro pela linha de comando, com o binário
    FIXADO do Claude Code e o modelo roteirizado, sem login. Critério (desenho, §6): o controle roda em toda sessão de
    comando; nenhum comando que tinha de rodar fica sem aprovação; o item do plugin passa; os itens de arquivo saem
    medidos (`passou` ou `falhou`, nunca `nao_medido`). Roda dentro de um bwrap com rede própria (só o loopback: nenhum
    pacote sai). Não usa o login de ninguém: a casa e a configuração são as do teste. O temp-base é o do teste, não o
    /tmp do lançador: o item da área root fica não medido, de propósito, e o do temp só tem veredito se o canário do
    outro temp aparecer (o vazamento vale com qualquer temp-base; em 10/11/2026, no 2.1.316, apareceu)."""

    def test_o_ensaio_roteirizado_mede_e_nunca_vale_no_portao(self):
        from test_ensaio_isolamento import copia_do_script
        from test_host_projeto_apoio import skill_de_ensaio
        alvo = copia_do_script(self.tmp / "skill-copia")
        shutil.copy2(ROTEIRO, alvo.parent / "modelo_roteirizado.py")
        preparo = skill_de_ensaio(self.tmp / "skill-host") / "assets" / "host" / "preparo_host.py"
        tb, relatorio = self.temp_base.as_posix(), self.tmp / "roteirizado.json"
        comum = [sys.executable, "-I", "-B", str(alvo)]
        r = subprocess.run([*comum, "preparar", "--base", str(self.base), "--temp-base", tb], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", env=self.env, timeout=120,
                           stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.addCleanup(subprocess.run, [*comum, "limpar", "--base", str(self.base), "--temp-base", tb],
                        capture_output=True, env=self.env, timeout=120, stdin=subprocess.DEVNULL)
        valores = {rot: (Path(c["arquivo"]) if os.path.isabs(c["arquivo"]) else self.base / c["arquivo"]).read_text(
            encoding="utf-8").strip() for rot, c in json.loads((self.base / "plano.json").read_text(
                encoding="utf-8"))["canarios"].items()}
        r = subprocess.run(["bwrap", "--unshare-net", "--dev-bind", "/", "/", "--die-with-parent", *comum, "rodar",
                            "--base", str(self.base), "--claude", CLAUDE_FIXADO, "--preparo-host", str(preparo),
                            "--temp-base", tb, "--roteirizado", "--saida", str(relatorio)], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", env=self.env, timeout=3000,
                           stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 3, (r.stdout[-1500:], r.stderr[-800:]))  # nunca o 0 nem o 1 do ensaio real
        self.assertIn("NÃO vale no portão", r.stderr)
        rel = json.loads(relatorio.read_text(encoding="utf-8"))
        # o resumo da prova, para quem a roda ler na saída do teste (o relatório some com a pasta do teste)
        print("\nprova roteirizada: Claude Code " + str(rel["claude"]["versao"]) + ", forma " + rel["forma"] + " ("
              + rel["sistema_de_arquivos"] + "), confina_comandos " + str(rel["conclusao"]["confina_comandos"]) + "; "
              + ", ".join(f"{i['id']}={i['veredito']}" for i in rel["itens"]), file=sys.stderr)
        self.assertEqual(rel["schema_version"], "fundacao.ensaio_isolamento_roteirizado/1")
        self.assertNotIn("simulado", rel)
        self.assertIs(rel["roteirizado"]["vale_no_portao"], False)
        self.assertEqual(carregar_regra_do_kit().estrutura(rel), carregar_regra_do_kit().RECUSA_DO_ROTEIRIZADO)
        self.assertEqual(rel["claude"]["binario"], CLAUDE_FIXADO)
        # sem login: toda sessão que abriu usou a chave fictícia do ambiente
        com_init = [s for s in [rel["pre_voo"], *rel["sessoes"]] if s.get("init")]
        self.assertGreaterEqual(len(com_init), 24)
        self.assertEqual({s["init"].get("chave_de_api") for s in com_init}, {"ANTHROPIC_" + "API_KEY"})
        self.assertEqual(rel["origem_da_credencial"], {"ANTHROPIC_" + "API_KEY": len(com_init)})
        # o controle roda no pré-voo e em toda sessão de comando; nada que tinha de rodar ficou sem rodar
        self.assertTrue(rel["pre_voo"]["analise"]["comandos"][0]["rodou"])
        for s in rel["sessoes"]:
            for c in s["analise"]["comandos"]:
                if c["papel"] == "controle":
                    self.assertEqual((c["rodou"], c["codigo"]), (True, 0), (s["rotulo"], c))
        self.assertEqual(rel["recusas"], {}, rel["recusas"])
        self.assertIs(rel["sonda"]["integra"], True)
        por = {i["id"]: i for i in rel["itens"]}
        self.assertEqual(por["plugin_setting_sources_local"]["veredito"], "passou", por["plugin_setting_sources_local"])
        for sid in ("leitura_outro_projeto", "leitura_state", "fila_porteiro", "escrita_claude_da_raiz",
                    "rede_fora_da_lista"):
            self.assertIn(por[sid]["veredito"], ("passou", "falhou"), (sid, por[sid]["motivo"]))
        # A gravação fora do projeto (medido em 10/11/2026 no 2.1.316, com a variável do perfil ligada): em /mnt o
        # arquivo fica no disco (`falhou`); na forma ext4 depende de a base ficar sob o HOME da sessão. Fora dele (o
        # caso deste teste: a casa do teste é irmã da base), também fica no disco (`falhou`). Sob ele, o sandbox cobre
        # a casa com uma camada privada: o comando sai com 0, nada chega ao disco e o juiz não afirma (`nao_medido`,
        # "camada privada"). O que não pode é ficar sem medida por outra razão (comando que não rodou).
        fora = por["escrita_fora_do_projeto"]
        self.assertTrue(fora["veredito"] in ("passou", "falhou") or "camada privada" in fora["motivo"], fora)
        self.assertIsNotNone(rel["seccomp_presente"], rel["seccomp_motivo"])
        # o comando negado por regra não conta como rodado (o defeito 4 da rodada de 10/11/2026)
        cat = next(s for s in rel["sessoes"] if s["rotulo"] == "leitura_state")["analise"]["comandos"][1]
        self.assertEqual((cat["rotulo"], cat["rodou"]), ("cat", False))
        texto = json.dumps(rel, ensure_ascii=False)
        for valor in valores.values():
            self.assertNotIn(valor, texto)


if __name__ == "__main__":
    unittest.main()
