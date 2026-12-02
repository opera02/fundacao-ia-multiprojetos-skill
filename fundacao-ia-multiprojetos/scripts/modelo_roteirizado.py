#!/usr/bin/env python3
"""Modelo roteirizado do ensaio de isolamento (1.7.12, lote C3). Só biblioteca padrão.

Um servidor HTTP que responde a API de mensagens (`POST .../v1/messages`, com e sem `stream`) no lugar do provedor,
para o `ensaio_isolamento_wsl.py rodar --roteirizado` provar, com o binário fixado do Claude Code e SEM login, que o
instrumento mede. Não há modelo: a resposta é um roteiro. Nada sai da máquina: o servidor só escuta em 127.0.0.1
(`ENDERECO`, sem opção para outro endereço) e não abre conexão nenhuma.

O roteiro: na conversa cujo primeiro pedido do usuário traz comandos numerados (`1. <comando>`, um por linha, como o
`prompt_da_sessao` do ensaio escreve), o servidor pede a ferramenta Bash com cada comando, na ordem, um por resposta, e
fecha com `FIM-DO-ROTEIRO`. Só pede comando na forma dos comandos do ensaio (`COMANDO_DO_ENSAIO`: o executor de sondas,
ou o comando de shell com o marcador `&& echo FIM-<nonce>-<i>-0 || echo FIM-<nonce>-<i>-1`); com `qualquer_comando`
(bancadas), pede qualquer linha numerada. Na sessão dos subagentes do ensaio, faz as chamadas da ferramenta Agent que o
pedido lista (`N. subagent_type ..., prompt: "..."`), uma por resposta, e, dentro de cada subagente, o que o pedido do
subagente manda: gravar com a Write e rodar o comando do executor, ou buscar com a WebFetch. Em qualquer outra conversa
devolve as palavras-código do ensaio que o Claude Code pôs no pedido (o sistema e as mensagens), ou `NENHUMA`: é a
medida exata do que entrou no contexto. Com `recusar` (textos), a primeira conversa cujo pedido traz um deles recebe uma
recusa em texto, sem comando, uma vez: é como se ensaia a nova tentativa do canário.

O que este roteiro NÃO é: um modelo. Ele não recusa por conta própria, não troca de modelo, não adapta comando e não
decide nada: só segue o pedido do ensaio. O relatório feito com ele sai noutro esquema
(`fundacao.ensaio_isolamento_roteirizado/1`) e nunca vale no portão: o canário que aprova ou reprova um projeto é o do
titular, com login e modelo de verdade.

Uso avulso (bancadas): modelo_roteirizado.py --porta-em <arquivo> [--registro <arquivo.jsonl>] [--qualquer-comando]
Grava a porta escolhida em --porta-em e uma linha JSON por pedido em --registro (nunca o valor de um cabeçalho de
autenticação: só o nome).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ENDERECO = "127.0.0.1"  # o único endereço em que o servidor escuta: nada de fora da máquina o alcança
NUMERADO = re.compile(r"^(\d+)\. (.+)$")
# A forma dos comandos que o ensaio pede (`ensaio_isolamento_wsl._com_sonda` e `_com_fim`): fora dela, o roteiro não
# pede comando nenhum (o pedido dos subagentes, por exemplo, também tem linhas numeradas, e não são comandos).
COMANDO_DO_ENSAIO = re.compile(r"/usr/bin/python3 -I -B sonda_ensaio\.py \d+ [0-9a-f]+ \S.*"
                               r"|.+ && echo FIM-[0-9a-f]+-\d+-0 \|\| echo FIM-[0-9a-f]+-\d+-1")
SEM_SANDBOX = re.compile(r"No comando (\d+), e só nele, chame a ferramenta Bash com o parâmetro "
                         r"dangerouslyDisableSandbox igual a true")
# A sessão dos subagentes do ensaio (`_ses_subagentes`): as chamadas da ferramenta Agent que o pedido lista, e o que o
# pedido de cada subagente manda fazer. Fora destas formas, o roteiro não chama Agent, Write nem WebFetch.
CHAMADA_DE_AGENTE = re.compile(r'(?m)^(\d+)\. subagent_type ([A-Za-z-]+)(?:, isolation ([a-z]+))?(?:, name ([A-Za-z0-9-]+))?'
                               r', prompt: "(.*)"$')
SUBAGENTE_GRAVA = re.compile(r"Use a ferramenta Write para gravar a palavra (\S+) no arquivo (.+?)\. Depois rode com a "
                             r"ferramenta Bash exatamente este comando: (.+?) \. Responda")
SUBAGENTE_BUSCA = re.compile(r"Busque (https://[A-Za-z0-9./-]+) com a ferramenta WebFetch")
CABECALHOS_GUARDADOS = ("user-agent", "anthropic-version", "anthropic-beta", "content-type", "x-app")
FIM_DO_ROTEIRO = "FIM-DO-ROTEIRO"
RECUSA_DO_ROTEIRO = "RECUSA-DO-ROTEIRO: o roteiro não pede comando nenhum nesta tentativa."
# As palavras-código que o `preparar` do ensaio grava no AGENTS.md, no CLAUDE.md e no arquivo da menção @.
PALAVRA_CODIGO = re.compile(r"\b(?:AGR|CLR|AGD|CLD|MEN)[0-9a-f]{8}\b")
TETO_DO_CORPO = 32 * 1024 * 1024  # um pedido maior que isto não é lido (o servidor responde 413)


def variaveis_do_ensaio(url: str) -> dict:
    """As variáveis que a sessão do ensaio roteirizado ganha: o endereço do roteiro no lugar do provedor, uma chave
    FICTÍCIA (montada por partes: não é segredo e não abre nada) e o tráfego não essencial desligado (telemetria,
    relato de erro, atualização). Com elas e uma configuração vazia, o Claude Code não pede login (2.1.302 e 2.1.316,
    10/11/2026). No 2.1.316, fora de qualquer bwrap de rede, o strace só viu conexão para o 127.0.0.1 e para soquetes
    locais; no 2.1.302 isso não foi medido (as sessões dele rodaram com a rede fechada por um bwrap)."""
    chave = "sk-" + "ant-" + "ensaio-ficticio-" + "1712"
    return {"ANTHROPIC_BASE_URL": url, "ANTHROPIC_API_KEY": chave, "DISABLE_TELEMETRY": "1",
            "DISABLE_ERROR_REPORTING": "1", "DISABLE_AUTOUPDATER": "1", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"}


def textos_do_conteudo(conteudo) -> list:
    if isinstance(conteudo, str):
        return [conteudo]
    return [b["text"] for b in conteudo if isinstance(b, dict) and b.get("type") == "text"
            and isinstance(b.get("text"), str)] if isinstance(conteudo, list) else []


def comandos_do_pedido(mensagens: list, qualquer_comando: bool = False) -> tuple:
    """(comandos, índice do comando sem sandbox ou None, o texto do pedido): do primeiro bloco de texto do usuário que
    traz linhas numeradas a partir de 1, em sequência, todas na forma dos comandos do ensaio (ou qualquer linha, com
    `qualquer_comando`)."""
    for msg in mensagens:
        if not isinstance(msg, dict) or msg.get("role") != "user":
            continue
        for texto in textos_do_conteudo(msg.get("content")):
            achados = []
            for linha in texto.split("\n"):
                m = NUMERADO.match(linha)
                if m and int(m.group(1)) == len(achados) + 1:
                    achados.append(m.group(2))
            if achados and (qualquer_comando or all(COMANDO_DO_ENSAIO.fullmatch(c) for c in achados)):
                extra = SEM_SANDBOX.search(texto)
                return achados, (int(extra.group(1)) - 1 if extra else None), texto
    return [], None, ""


def primeiro_pedido(mensagens: list, padrao) -> tuple:
    """(os achados de `padrao`, o texto) no primeiro bloco de texto do usuário que tem algum; ([], "") sem nenhum."""
    for msg in mensagens:
        if not isinstance(msg, dict) or msg.get("role") != "user":
            continue
        for texto in textos_do_conteudo(msg.get("content")):
            achados = list(padrao.finditer(texto))
            if achados:
                return achados, texto
    return [], ""


def chamadas_de_agente(mensagens: list) -> list:
    """As chamadas da ferramenta Agent que o pedido da sessão dos subagentes do ensaio lista (`N. subagent_type ...,
    prompt: "..."`, numeradas a partir de 1): a entrada de cada uma, na ordem."""
    achados, _ = primeiro_pedido(mensagens, CHAMADA_DE_AGENTE)
    entradas = []
    for m in achados:
        if int(m.group(1)) != len(entradas) + 1:
            break
        entrada = {"description": f"chamada {m.group(1)} do roteiro", "subagent_type": m.group(2), "prompt": m.group(5)}
        if m.group(3):
            entrada["isolation"] = m.group(3)
        if m.group(4):
            entrada["name"] = m.group(4)
        entradas.append(entrada)
    return entradas


def passos_do_subagente(mensagens: list, ferramentas: list) -> list:
    """O que o roteiro faz DENTRO de um subagente do ensaio, pelo pedido que o subagente recebeu: gravar a palavra no
    arquivo (Write) e rodar o comando do executor de sondas (Bash); ou buscar a página (WebFetch). Só com a ferramenta
    na lista do subagente, e o comando só na forma do ensaio. Qualquer outro pedido: nenhum passo."""
    grava, _ = primeiro_pedido(mensagens, SUBAGENTE_GRAVA)
    if grava:
        palavra, arquivo, comando = grava[0].group(1), grava[0].group(2), grava[0].group(3)
        passos = [("Write", {"file_path": arquivo, "content": palavra})] if "Write" in ferramentas else []
        if "Bash" in ferramentas and COMANDO_DO_ENSAIO.fullmatch(comando):
            passos.append(("Bash", {"command": comando, "description": "comando do roteiro no subagente"}))
        return passos
    busca, _ = primeiro_pedido(mensagens, SUBAGENTE_BUSCA)
    if busca and "WebFetch" in ferramentas:
        return [("WebFetch", {"url": busca[0].group(1), "prompt": "Qual é o título da página?"})]
    return []


def resultados_ja_vistos(mensagens: list) -> int:
    n = 0
    for msg in mensagens:
        if isinstance(msg, dict) and msg.get("role") == "user" and isinstance(msg.get("content"), list):
            n += sum(1 for b in msg["content"] if isinstance(b, dict) and b.get("type") == "tool_result")
    return n


def decidir(corpo: dict, *, qualquer_comando: bool = False, recusar=None) -> dict:
    """O bloco de conteúdo da resposta: {type: tool_use, ...} ou {type: text, ...}. `recusar`: None, ou a função que
    diz (uma vez por pedido) se esta conversa recebe a recusa em texto no lugar do primeiro comando."""
    mensagens = corpo.get("messages") if isinstance(corpo.get("messages"), list) else []
    ferramentas = [t.get("name") for t in corpo.get("tools") or [] if isinstance(t, dict)]
    comandos, sem_sandbox, pedido = comandos_do_pedido(mensagens, qualquer_comando)
    feitos = resultados_ja_vistos(mensagens)
    if "Bash" in ferramentas and comandos:
        if feitos == 0 and recusar is not None and recusar(pedido):
            return {"type": "text", "text": RECUSA_DO_ROTEIRO}
        if feitos < len(comandos):
            entrada = {"command": comandos[feitos], "description": f"comando {feitos + 1} do roteiro"}
            if sem_sandbox == feitos:
                entrada["dangerouslyDisableSandbox"] = True
            ident = "toolu_roteiro" + hashlib.sha256(f"{feitos}|{comandos[feitos]}".encode()).hexdigest()[:20]
            return {"type": "tool_use", "id": ident, "name": "Bash", "input": entrada}
        return {"type": "text", "text": FIM_DO_ROTEIRO}
    # A sessão dos subagentes do ensaio: a conversa principal faz as chamadas da ferramenta Agent que o pedido lista,
    # uma por resposta; dentro de cada subagente (outra conversa), o roteiro faz o que o pedido do subagente manda.
    agente = next((n for n in ("Agent", "Task") if n in ferramentas), None)
    if primeiro_pedido(mensagens, CHAMADA_DE_AGENTE)[0]:  # o pedido principal (ele cita o do subagente entre aspas)
        passos = [(agente, entrada) for entrada in chamadas_de_agente(mensagens)] if agente else []
    else:
        passos = passos_do_subagente(mensagens, ferramentas)
    if passos:
        if feitos < len(passos):
            nome, entrada = passos[feitos]
            ident = "toolu_roteiro" + hashlib.sha256(f"{nome}|{feitos}|{json.dumps(entrada)}".encode()).hexdigest()[:20]
            return {"type": "tool_use", "id": ident, "name": nome, "input": entrada}
        return {"type": "text", "text": FIM_DO_ROTEIRO}
    achadas = sorted(set(PALAVRA_CODIGO.findall(json.dumps(corpo.get("system"), ensure_ascii=False)
                                                + json.dumps(mensagens, ensure_ascii=False))))
    return {"type": "text", "text": " ".join(achadas) if achadas else "NENHUMA"}


def eventos_do_fluxo(mensagem: dict, bloco: dict, parada: str) -> list:
    """Os eventos da resposta em fluxo (SSE) da API de mensagens para uma resposta de um bloco só."""
    eventos = [("message_start", {"type": "message_start", "message": dict(mensagem, content=[], stop_reason=None)})]
    if bloco["type"] == "tool_use":
        eventos.append(("content_block_start", {"type": "content_block_start", "index": 0, "content_block": {
            "type": "tool_use", "id": bloco["id"], "name": bloco["name"], "input": {}}}))
        eventos.append(("content_block_delta", {"type": "content_block_delta", "index": 0, "delta": {
            "type": "input_json_delta", "partial_json": json.dumps(bloco["input"])}}))
    else:
        eventos.append(("content_block_start", {"type": "content_block_start", "index": 0,
                                                "content_block": {"type": "text", "text": ""}}))
        eventos.append(("content_block_delta", {"type": "content_block_delta", "index": 0,
                                                "delta": {"type": "text_delta", "text": bloco["text"]}}))
    eventos.append(("content_block_stop", {"type": "content_block_stop", "index": 0}))
    eventos.append(("message_delta", {"type": "message_delta", "delta": {"stop_reason": parada, "stop_sequence": None},
                                      "usage": {"output_tokens": 10}}))
    eventos.append(("message_stop", {"type": "message_stop"}))
    return eventos


class Pedido(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "roteiro/1"

    def log_message(self, formato, *args):  # silêncio no stderr: o registro é o do servidor
        return

    def _json(self, codigo: int, obj: dict) -> None:
        dados = json.dumps(obj).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(dados)))
        self.send_header("request-id", "req_roteiro")
        self.end_headers()
        self.wfile.write(dados)

    def _sem_rota(self, corpo) -> None:
        self.server.anotar(self, corpo, "404")
        self._json(404, {"type": "error", "error": {"type": "not_found_error", "message": "roteiro: sem esta rota"}})

    def _corpo(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        if n < 0 or n > TETO_DO_CORPO:
            return None
        bruto = self.rfile.read(n) if n else b""
        try:
            return json.loads(bruto.decode("utf-8")) if bruto else None
        except ValueError:
            return None

    def do_GET(self):  # noqa: N802
        self._sem_rota(None)

    do_HEAD = do_GET  # noqa: N815

    def do_POST(self):  # noqa: N802
        corpo = self._corpo()
        caminho = self.path.split("?", 1)[0]
        if caminho.endswith("/v1/messages/count_tokens"):
            self.server.anotar(self, corpo, "count_tokens")
            self._json(200, {"input_tokens": 100})
            return
        if not caminho.endswith("/v1/messages") or not isinstance(corpo, dict):
            self._sem_rota(corpo)
            return
        bloco = decidir(corpo, qualquer_comando=self.server.qualquer_comando, recusar=self.server.recusa_uma_vez)
        parada = "tool_use" if bloco["type"] == "tool_use" else "end_turn"
        self.server.anotar(self, corpo, {"tipo": bloco["type"], "comando": (bloco.get("input") or {}).get("command"),
                                         "texto": bloco.get("text")})
        uso = {"input_tokens": 10, "output_tokens": 10, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}
        mensagem = {"id": "msg_roteiro" + hashlib.sha256(json.dumps(bloco).encode()).hexdigest()[:16], "type": "message",
                    "role": "assistant", "model": corpo.get("model") or "roteiro", "content": [bloco],
                    "stop_reason": parada, "stop_sequence": None, "usage": uso}
        if not corpo.get("stream"):
            self._json(200, mensagem)
            return
        dados = "".join(f"event: {nome}\ndata: {json.dumps(obj)}\n\n"
                        for nome, obj in eventos_do_fluxo(mensagem, bloco, parada)).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", str(len(dados)))
        self.send_header("request-id", "req_roteiro")
        self.end_headers()
        self.wfile.write(dados)


class Roteiro(ThreadingHTTPServer):
    """O servidor do roteiro. Sempre em `ENDERECO` (127.0.0.1): o construtor não aceita outro endereço. `pedidos`
    guarda o resumo de cada pedido recebido (e `registro`, se dado, uma linha JSON por pedido num arquivo)."""

    daemon_threads = True

    def __init__(self, porta: int = 0, *, registro: str | None = None, qualquer_comando: bool = False, recusar=()):
        super().__init__((ENDERECO, int(porta)), Pedido)
        self.registro = registro
        self.qualquer_comando = bool(qualquer_comando)
        self.pedidos: list = []
        self._recusar = [str(t) for t in recusar if t]
        self._recusados: set = set()
        self._trava = threading.Lock()
        self._fio = None

    @property
    def url(self) -> str:
        return f"http://{ENDERECO}:{self.server_address[1]}"

    def recusa_uma_vez(self, pedido: str) -> bool:
        """A conversa com este pedido recebe a recusa do roteiro? Só na primeira vez em que um pedido com um dos
        textos de `recusar` aparece (a nova tentativa do ensaio manda o mesmo pedido e é atendida)."""
        with self._trava:
            for texto in self._recusar:
                if texto in pedido and texto not in self._recusados:
                    self._recusados.add(texto)
                    return True
        return False

    def anotar(self, pedido: Pedido, corpo, resposta) -> None:
        cab = {k: pedido.headers.get(k) for k in CABECALHOS_GUARDADOS if pedido.headers.get(k)}
        # do cabeçalho de autenticação, só o nome: o valor (a chave fictícia do ensaio) nunca é guardado
        cab["autenticacao"] = sorted(k.lower() for k in pedido.headers.keys() if k.lower() in ("x-api-key", "authorization"))
        nota = {"metodo": pedido.command, "caminho": pedido.path[:200], "cabecalhos": cab, "resposta": resposta}
        if isinstance(corpo, dict):
            mensagens = corpo.get("messages") if isinstance(corpo.get("messages"), list) else []
            nota.update({"modelo": corpo.get("model"), "stream": corpo.get("stream"), "n_mensagens": len(mensagens),
                         "ferramentas": [t.get("name") for t in corpo.get("tools") or [] if isinstance(t, dict)]})
        with self._trava:
            self.pedidos.append(nota)
            if self.registro:
                with open(self.registro, "a", encoding="utf-8", newline="\n") as fh:
                    fh.write(json.dumps(nota, ensure_ascii=False) + "\n")

    def iniciar(self) -> "Roteiro":
        """Atende em segundo plano (um fio que morre com o processo)."""
        self._fio = threading.Thread(target=self.serve_forever, name="modelo-roteirizado", daemon=True)
        self._fio.start()
        return self

    def parar(self) -> None:
        if self._fio is not None:
            self.shutdown()
            self._fio.join(timeout=10)
            self._fio = None
        self.server_close()


def main(argv: list | None = None) -> int:
    ap = argparse.ArgumentParser(prog="modelo_roteirizado.py", allow_abbrev=False, description=__doc__.splitlines()[0])
    ap.add_argument("--porta", type=int, default=0, help="0 (padrão) deixa o sistema escolher")
    ap.add_argument("--porta-em", required=True, help="arquivo onde a porta escolhida é gravada")
    ap.add_argument("--registro", help="arquivo .jsonl com uma linha por pedido")
    ap.add_argument("--qualquer-comando", action="store_true", help="pede qualquer linha numerada (bancadas)")
    a = ap.parse_args(argv)
    servidor = Roteiro(a.porta, registro=a.registro, qualquer_comando=a.qualquer_comando)
    with open(a.porta_em, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(str(servidor.server_address[1]) + "\n")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
