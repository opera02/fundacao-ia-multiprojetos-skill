#!/usr/bin/env python3
"""Medidor de gasto a partir das transcrições JSONL do Claude Code (1.7.11, degrau 0 da 1.7.12): só leitura, só
biblioteca padrão.

  python medir_gasto.py <arquivo ou pasta> [<arquivo ou pasta> ...] [--saida <arquivo.json>]
  python medir_gasto.py --sessoes <lista.txt> [--raiz <pasta da raiz>] [--saida <arquivo.json>]

Devolve um JSON com:
- `tokens`: entrada, saída, cache lido e cache criado, somados UMA vez por `message.id` (o host grava a mesma resposta
  em várias linhas, uma por bloco; somar por linha infla o total de 2,5 a 3 vezes). De várias linhas com o mesmo
  `message.id` vale a última com `usage` legível. Totais, por modelo e por arquivo (o arquivo é o da linha vencedora).
- `resultados_de_ferramenta`: tamanho, em caracteres, dos resultados de ferramenta, por nome da ferramenta (liga o
  `tool_use_id` ao nome do `tool_use`); para `Bash`, também por comando: a primeira palavra do primeiro comando de
  fato, e a segunda de `gh`, `git`, `python` e das outras do `_COM_SUBCOMANDO`, quando têm forma de palavra (começam
  por letra; até 32 caracteres de letras, dígitos, `_` e `-`); o que não tem essa forma vira `(outro)`. A segunda palavra
  pode ser um argumento (`python <palavra>`); o resto do comando, o caminho e o texto não saem. Caracteres, não tokens: a
  razão de ~4 caracteres por token é só uma ordem de grandeza.
- `degrau0` (só contagens): por ferramenta e por categoria do Bash, (1) faixas de tamanho do resultado (até 2 mil
  caracteres, até 8 mil, até 30 mil, acima); (2) permanência, a soma de caracteres x número de respostas seguintes no
  mesmo arquivo (ordem de grandeza do que o resultado custa relido do cache); (3) quantos resultados o host já guardou
  em arquivo (só o começo do texto é comparado com `MARCADORES_GUARDADO`); (4) os que passam de 4 mil caracteres sem o
  marcador (o que um filtro de saída poderia encurtar); e `repeticao`: chamadas seguidas idênticas (nome da ferramenta
  mais o SHA-256 da entrada em JSON canônico, que nunca é impresso), contando sequências de 3 ou mais.
- `nao_lido`: o que não deu para ler, em contagens (linha que não é JSON, linha grande demais, `usage` ausente ou
  malformado, resposta sem `message.id`, arquivo ausente ou ilegível, resultado de ferramenta sem nome). `usage`
  ausente ou malformado nunca vira zero: a resposta entra só em `nao_lido`.

Lê em fluxo, linha a linha (a linha acima de `LIMITE_LINHA` bytes é descartada e contada). Não imprime o texto das
mensagens, o comando inteiro nem a saída das ferramentas: só números, tamanhos, o nome do arquivo (sem a pasta) e
textos curtos que vêm da transcrição sem filtro de conteúdo: o nome de cada ferramenta e de cada modelo, como estão na
linha (um nome inventado ou com texto sai inteiro), e a categoria do `Bash` acima (uma ou duas palavras; se o comando
começa por quebra de linha, vale a primeira palavra do primeiro comando de fato, que pode estar numa linha seguinte).
Não procura transcrição sozinho: só abre o que for nomeado; numa pasta, os `.jsonl` e `.output` dela, em qualquer
profundidade.

Modo `--sessoes <lista.txt>`: a lista traz uma sessão por linha (36 caracteres de a a f, dígitos e hífen, e depois um
comentário livre; linha em branco ou começada por `#` é ignorada). O medidor monta sozinho a pasta do perfil (pasta
do usuário, `.claude`, `projects`, o nome da raiz com cada caractere que não é letra nem dígito trocado por `-`: a raiz
`C:\\Raiz de Exemplo` vira `C--Raiz-de-Exemplo`; a raiz é o diretório atual, ou `--raiz`) e abre SÓ `<id>.jsonl` e
`<id>/subagents/**/*.jsonl` de cada id da lista. Nunca lista nem abre a pasta do perfil, nem arquivo de id fora da
lista; ignora link simbólico e junção; recusa id fora do formato e a mistura com caminhos soltos; diz quantos ids não
tinham arquivo e quantas linhas da lista repetiam um id. `--raiz` aceita barra final e caminho relativo. Só a pasta do
perfil da raiz informada é procurada (`sessoes.nao_medido`). Não mostra a pasta do perfil nem o texto das mensagens.

AVISO: a pasta do perfil mistura as conversas de TODOS os projetos abertos a partir da mesma raiz (o perfil é um por
raiz, não um por projeto). Passe só ids de sessão do próprio projeto; não passe a pasta do perfil como caminho solto.
Com id de outro projeto na lista, nome de ferramenta, de modelo e a primeira palavra de comando dele entram no JSON: não o
grave na área do projeto que mede, nem o cole na retomada, sem olhar essas chaves.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

LIMITE_LINHA = 64 * 1024 * 1024
CAMPOS_USAGE = (
    ("input_tokens", "entrada"),
    ("output_tokens", "saida"),
    ("cache_read_input_tokens", "cache_lido"),
    ("cache_creation_input_tokens", "cache_criado"),
)
SUFIXOS = {".jsonl", ".output"}
_PALAVRA = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,31}$")
_COM_SUBCOMANDO = {"gh", "git", "python", "python3", "pip", "npm", "cargo", "wsl", "docker"}
_VAZIO = {k: 0 for _, k in CAMPOS_USAGE}

# Faixas de tamanho (caracteres): o resultado cai na primeira faixa cujo teto ele não passa.
FAIXAS = (("ate_2k", 2000), ("2k_a_8k", 8000), ("8k_a_30k", 30000), ("acima_30k", None))
LIMITE_FILTRAVEL = 4000
# Começo do resultado quando o host guardou a saída longa em arquivo. Formato por conferir na prova real.
MARCADORES_GUARDADO = ("<persisted-output>", "Output too large")
SEQUENCIA_MINIMA = 3
ID_SESSAO = re.compile(r"^[0-9a-f-]{36}$")
LIMITE_LISTA = 1_000_000  # bytes da lista de sessões
_ABSOLUTO = re.compile(r"^(?:[A-Za-z]:)?[\\/]")  # começa por barra, com ou sem unidade


def _nao_lido() -> dict:
    return {
        "arquivo_ausente_ou_ilegivel": 0,
        "linha_nao_json": 0,
        "linha_grande": 0,
        "resposta_sem_message_id": 0,
        "resposta_sem_usage_legivel": 0,
        "resultado_sem_tool_use_id": 0,
        "resultado_de_ferramenta_sem_nome": 0,
    }


def _linhas(caminho: Path):
    """Linhas do arquivo em fluxo; `None` no lugar da linha maior que o limite (o resto dela é descartado)."""
    with open(caminho, "rb") as f:
        while True:
            bruta = f.readline(LIMITE_LINHA + 1)
            if not bruta:
                return
            if len(bruta) > LIMITE_LINHA and not bruta.endswith(b"\n"):
                while True:
                    resto = f.readline(LIMITE_LINHA)
                    if not resto or resto.endswith(b"\n"):
                        break
                yield None
                continue
            yield bruta


def _usage(u) -> dict | None:
    """Os quatro contadores como inteiros, ou `None` se algum falta ou não é inteiro não negativo."""
    if not isinstance(u, dict):
        return None
    saida = {}
    for campo, chave in CAMPOS_USAGE:
        v = u.get(campo)
        if isinstance(v, bool) or not isinstance(v, int) or v < 0:
            return None
        saida[chave] = v
    return saida


def _tamanho(conteudo) -> int:
    """Caracteres do resultado de ferramenta: texto direto ou a soma dos blocos de texto (imagem não conta)."""
    if isinstance(conteudo, str):
        return len(conteudo)
    total = 0
    if isinstance(conteudo, list):
        for b in conteudo:
            if isinstance(b, str):
                total += len(b)
            elif isinstance(b, dict) and isinstance(b.get("text"), str):
                total += len(b["text"])
    return total


def _guardado(conteudo) -> bool:
    """O resultado começa com o marcador de saída guardada pelo host? Compara só o começo; nada é impresso."""
    if isinstance(conteudo, list):
        conteudo = next((b if isinstance(b, str) else b.get("text") for b in conteudo
                         if isinstance(b, str) or (isinstance(b, dict) and isinstance(b.get("text"), str))), "")
    return isinstance(conteudo, str) and conteudo[:200].lstrip().startswith(MARCADORES_GUARDADO)


_ASPAS = re.compile(r'"(?:\\.|[^"\\])*"' + r"|'[^']*'", re.S)
_CORTE = re.compile(r"&&|\|\||;|\||\n|\(|\)|`")
_PULA = re.compile(r"^(cd|pushd|popd|set|export|true|false|unset|source|\.|:)(\s|$)")
_ATRIB = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=\S*(\s+|$)")


def _comando(entrada) -> str:
    """Categoria segura de um comando do Bash: a primeira palavra do primeiro comando de fato (sem `cd`, `export` e
    atribuições de variável; sem o conteúdo de aspas) e, p/ ferramentas conhecidas, a segunda palavra se tiver forma de
    palavra (`_PALAVRA`: letra, depois letras, dígitos, `_` e `-`, até 32 caracteres)."""
    cmd = entrada.get("command") if isinstance(entrada, dict) else None
    if not isinstance(cmd, str):
        return "(sem comando)"
    cmd = _ASPAS.sub('""', cmd).replace("\\", "/")
    for trecho in _CORTE.split(cmd):
        trecho = trecho.strip()
        while _ATRIB.match(trecho):
            trecho = _ATRIB.sub("", trecho, count=1).strip()
        if not trecho or _PULA.match(trecho):
            continue
        partes = trecho.split()
        primeira = partes[0].rsplit("/", 1)[-1]
        if primeira.lower().endswith(".exe"):
            primeira = primeira[:-4]
        if not _PALAVRA.match(primeira):
            return "(outro)"
        if primeira in _COM_SUBCOMANDO and len(partes) > 1 and _PALAVRA.match(partes[1]):
            return f"{primeira} {partes[1]}"
        return primeira
    return "(vazio)"


def _somar(dest: dict, usage: dict) -> None:
    for k, v in usage.items():
        dest[k] = dest.get(k, 0) + v


# ---- degrau 0: faixas, permanência, saída guardada pelo host e repetição (só contagens) -------------------------

def _acum() -> dict:
    return {
        "permanencia": 0,
        "faixas": {nome: {"resultados": 0, "caracteres": 0} for nome, _ in FAIXAS},
        "guardado_pelo_host": {"resultados": 0, "caracteres": 0},
        "acima_4k_sem_marcador": {"resultados": 0, "caracteres": 0, "permanencia": 0},
    }


def _faixa(n: int) -> str:
    for nome, teto in FAIXAS:
        if teto is None or n <= teto:
            return nome
    return FAIXAS[-1][0]  # inalcançável


def _acumular(bloco: dict, n: int, permanencia: int, guardado: bool) -> None:
    f = bloco["faixas"][_faixa(n)]
    f["resultados"] += 1
    f["caracteres"] += n
    bloco["permanencia"] += permanencia
    if guardado:
        g = bloco["guardado_pelo_host"]
        g["resultados"] += 1
        g["caracteres"] += n
    elif n >= LIMITE_FILTRAVEL:
        a = bloco["acima_4k_sem_marcador"]
        a["resultados"] += 1
        a["caracteres"] += n
        a["permanencia"] += permanencia


def _novo_degrau0() -> dict:
    return {"total": _acum(), "por_ferramenta": {}, "bash_por_comando": {},
            "repeticao": {"sequencias": 0, "chamadas_em_sequencias": 0, "maior_sequencia": 0, "por_ferramenta": {}}}


def _fechar_resultados(deg: dict, pendentes: list, total_respostas: int) -> None:
    """Fim do arquivo: aplica faixas e permanência. `antes` = respostas já vistas quando o resultado apareceu."""
    for nome, cat, n, guardado, antes in pendentes:
        perm = n * (total_respostas - antes)
        _acumular(deg["total"], n, perm, guardado)
        _acumular(deg["por_ferramenta"].setdefault(nome, _acum()), n, perm, guardado)
        if nome == "Bash":
            _acumular(deg["bash_por_comando"].setdefault(cat, _acum()), n, perm, guardado)


class _Sequencias:
    """Chamadas seguidas idênticas num arquivo: (nome, SHA-256 da entrada em JSON canônico). Nada disso é impresso."""

    def __init__(self, destino: dict):
        self._d = destino
        self._chave = None
        self._nome = ""
        self._n = 0

    def ver(self, nome: str, entrada) -> None:
        canonica = json.dumps(entrada, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        chave = (nome, hashlib.sha256(canonica.encode("utf-8", "surrogatepass")).digest())
        if chave == self._chave:
            self._n += 1
            return
        self.fechar()
        self._chave, self._nome, self._n = chave, nome, 1

    def fechar(self) -> None:
        if self._n >= SEQUENCIA_MINIMA:
            d = self._d
            d["sequencias"] += 1
            d["chamadas_em_sequencias"] += self._n
            d["maior_sequencia"] = max(d["maior_sequencia"], self._n)
            f = d["por_ferramenta"].setdefault(self._nome, {"sequencias": 0, "chamadas": 0})
            f["sequencias"] += 1
            f["chamadas"] += self._n
        self._chave, self._n = None, 0


def _degrau0_saida(deg: dict) -> dict:
    ordem = lambda kv: (-kv[1]["permanencia"], kv[0])  # noqa: E731
    return {
        "limites_das_faixas": [t for _, t in FAIXAS if t is not None],
        "limite_filtravel": LIMITE_FILTRAVEL,
        "marcadores_de_saida_guardada": list(MARCADORES_GUARDADO),
        "unidade_da_permanencia": "caracteres x respostas seguintes no mesmo arquivo",
        "nao_medido": ["a compactação do contexto corta a permanência (o formato da linha de compactação não foi "
                       "conferido)", "o formato do marcador de saída guardada do Bash não foi conferido na prova real"],
        "total": deg["total"],
        "por_ferramenta": dict(sorted(deg["por_ferramenta"].items(), key=ordem)),
        "bash_por_comando": dict(sorted(deg["bash_por_comando"].items(), key=ordem)),
        "repeticao": deg["repeticao"],
    }


# ---- leitura --------------------------------------------------------------------------------------------------

def _expandir(caminhos: list[Path]) -> list[tuple[Path, str | None]]:
    arquivos: list[tuple[Path, str | None]] = []
    for c in caminhos:
        if c.is_dir():
            arquivos.extend((p, None) for p in sorted(p for p in c.rglob("*") if p.is_file() and p.suffix.lower() in SUFIXOS))
        else:
            arquivos.append((c, None))
    return arquivos


def medir(caminhos: list[Path]) -> dict:
    return _medir(_expandir(caminhos))


def _medir(arquivos: list[tuple[Path, str | None]]) -> dict:
    nao_lido = _nao_lido()
    respostas: dict[str, tuple[str, str, dict]] = {}  # message.id -> (modelo, arquivo, usage) da última linha legível
    resultados: dict[str, dict] = {}
    bash: dict[str, dict] = {}
    vistos_resultado: set[str] = set()
    sem_usage: set[str] = set()
    por_arquivo_info: list[dict] = []
    nomes_usados: dict[str, int] = {}
    deg = _novo_degrau0()

    for caminho, nome_dado in arquivos:
        base = nome_dado or caminho.name
        nomes_usados[base] = nomes_usados.get(base, 0) + 1
        rotulo = base if nomes_usados[base] == 1 else f"{base}#{nomes_usados[base]}"
        info = {"arquivo": rotulo, "linhas": 0}
        ferramentas: dict[str, tuple[str, str]] = {}  # tool_use_id -> (nome, categoria de comando)
        ids_arquivo: set[str] = set()  # respostas (message.id) já vistas neste arquivo
        pendentes: list[tuple[str, str, int, bool, int]] = []  # (nome, categoria, tamanho, guardado, respostas antes)
        sequencias = _Sequencias(deg["repeticao"])
        try:
            for bruta in _linhas(caminho):
                info["linhas"] += 1
                if bruta is None:
                    nao_lido["linha_grande"] += 1
                    continue
                if not bruta.strip():
                    continue
                try:
                    obj = json.loads(bruta)
                except (ValueError, UnicodeDecodeError, RecursionError):
                    nao_lido["linha_nao_json"] += 1
                    continue
                msg = obj.get("message") if isinstance(obj, dict) else None
                if not isinstance(msg, dict):
                    continue
                conteudo = msg.get("content")
                if obj.get("type") == "assistant":  # as linhas "api-request-*" repetem mensagens: não valem
                    if isinstance(conteudo, list):
                        for b in conteudo:
                            if isinstance(b, dict) and b.get("type") == "tool_use" and isinstance(b.get("id"), str):
                                nome = b.get("name") if isinstance(b.get("name"), str) else "(sem nome)"
                                if b["id"] not in ferramentas:
                                    sequencias.ver(nome, b.get("input"))
                                ferramentas[b["id"]] = (nome, _comando(b.get("input")) if nome == "Bash" else "")
                    mid = msg.get("id")
                    if not isinstance(mid, str) or not mid:
                        nao_lido["resposta_sem_message_id"] += 1
                        continue
                    ids_arquivo.add(mid)
                    u = _usage(msg.get("usage"))
                    if u is None:
                        sem_usage.add(mid)
                        continue
                    modelo = msg.get("model") if isinstance(msg.get("model"), str) else "(sem modelo)"
                    respostas[mid] = (modelo, rotulo, u)
                elif obj.get("type") == "user" and isinstance(conteudo, list):
                    for b in conteudo:
                        if not (isinstance(b, dict) and b.get("type") == "tool_result"):
                            continue
                        tid = b.get("tool_use_id")
                        if not isinstance(tid, str) or not tid:
                            nao_lido["resultado_sem_tool_use_id"] += 1
                            continue
                        chave_unica = f"{rotulo}\0{tid}"
                        if chave_unica in vistos_resultado:
                            continue
                        vistos_resultado.add(chave_unica)
                        nome, cat = ferramentas.get(tid, (None, ""))
                        if nome is None:
                            nao_lido["resultado_de_ferramenta_sem_nome"] += 1
                            nome = "(sem nome)"
                        n = _tamanho(b.get("content"))
                        r = resultados.setdefault(nome, {"resultados": 0, "caracteres": 0, "maior": 0})
                        r["resultados"] += 1
                        r["caracteres"] += n
                        r["maior"] = max(r["maior"], n)
                        if nome == "Bash":
                            c = bash.setdefault(cat, {"resultados": 0, "caracteres": 0, "maior": 0})
                            c["resultados"] += 1
                            c["caracteres"] += n
                            c["maior"] = max(c["maior"], n)
                        pendentes.append((nome, cat, n, _guardado(b.get("content")), len(ids_arquivo)))
        except OSError:
            nao_lido["arquivo_ausente_ou_ilegivel"] += 1
            info["erro"] = "ausente ou ilegível"
        sequencias.fechar()
        _fechar_resultados(deg, pendentes, len(ids_arquivo))
        por_arquivo_info.append(info)

    nao_lido["resposta_sem_usage_legivel"] = len(sem_usage - respostas.keys())
    total = dict(_VAZIO)
    por_modelo: dict[str, dict] = {}
    por_arquivo: dict[str, dict] = {i["arquivo"]: {**_VAZIO, "respostas": 0} for i in por_arquivo_info}
    for modelo, rotulo, u in respostas.values():
        _somar(total, u)
        m = por_modelo.setdefault(modelo, {**_VAZIO, "respostas": 0})
        _somar(m, u)
        m["respostas"] += 1
        a = por_arquivo[rotulo]
        _somar(a, u)
        a["respostas"] += 1

    caracteres = sum(r["caracteres"] for r in resultados.values())
    return {
        "arquivos": por_arquivo_info,
        "tokens": {
            "respostas_contadas": len(respostas),
            "total": total,
            "por_modelo": dict(sorted(por_modelo.items())),
            "por_arquivo": por_arquivo,
        },
        "resultados_de_ferramenta": {
            "caracteres_total": caracteres,
            "por_ferramenta": dict(sorted(resultados.items(), key=lambda kv: -kv[1]["caracteres"])),
            "bash_por_comando": dict(sorted(bash.items(), key=lambda kv: -kv[1]["caracteres"])),
        },
        "degrau0": _degrau0_saida(deg),
        "nao_lido": nao_lido,
    }


# ---- modo --sessoes: abre só os arquivos dos ids da lista ----------------------------------------------------

def nome_do_perfil(raiz) -> str:
    """Nome da pasta do perfil para a raiz: cada caractere que não é letra nem dígito vira hífen.

    A raiz é normalizada antes: caminho relativo vira absoluto (`abspath`) e a barra final some (menos na raiz de uma
    unidade, `C:\\`). Caminho que começa por barra ou por unidade conta como absoluto em qualquer sistema, para o nome
    não depender de onde o medidor roda."""
    texto = os.fspath(raiz)
    if not _ABSOLUTO.match(texto):
        texto = os.path.abspath(texto)
    sem_barra = texto.rstrip("\\/")
    if sem_barra and not sem_barra.endswith(":"):
        texto = sem_barra
    return re.sub(r"[^A-Za-z0-9]", "-", texto)


def ler_lista_sessoes(caminho: Path) -> tuple[list[str], int]:
    """Ids da lista (sem repetição, na ordem) e quantas linhas repetiam um id. `ValueError` se algo não for válido;
    a mensagem cita só o número da linha, nunca o texto dela."""
    try:
        if caminho.stat().st_size > LIMITE_LISTA:
            raise ValueError("a lista de sessões passa de 1 MB")
        texto = caminho.read_bytes().decode("utf-8-sig")
    except OSError:
        raise ValueError("não consegui ler a lista de sessões") from None
    except UnicodeDecodeError:
        raise ValueError("a lista de sessões não está em UTF-8") from None
    ids: list[str] = []
    vistos: set[str] = set()  # a busca em lista seria quadrática numa lista de 1 MB
    repetidos = 0
    for numero, linha in enumerate(texto.splitlines(), 1):
        linha = linha.strip()
        if not linha or linha.startswith("#"):
            continue
        token = linha.split(None, 1)[0]
        if not ID_SESSAO.fullmatch(token):
            raise ValueError(f"linha {numero} da lista não começa com um identificador de sessão válido")
        if token in vistos:
            repetidos += 1
        else:
            vistos.add(token)
            ids.append(token)
    if not ids:
        raise ValueError("a lista de sessões não tem nenhum identificador")
    return ids, repetidos


def _e_ligacao(p: Path) -> bool:
    return p.is_symlink() or bool(getattr(os.path, "isjunction", lambda _: False)(p))


def _arquivos_da_sessao(perfil: Path, sid: str) -> tuple[list[tuple[Path, str]], int]:
    """`<id>.jsonl` e `<id>/subagents/**/*.jsonl`, com o rótulo de cada um, e quantas ligações foram ignoradas."""
    achados: list[tuple[Path, str]] = []
    ligacoes = 0
    principal = perfil / f"{sid}.jsonl"
    if _e_ligacao(principal):
        ligacoes += 1
    elif principal.is_file():
        achados.append((principal, f"{sid}.jsonl"))
    raiz_sub = perfil / sid / "subagents"
    if _e_ligacao(perfil / sid) or _e_ligacao(raiz_sub):
        return achados, ligacoes + 1
    if raiz_sub.is_dir():
        for pasta, subpastas, nomes in os.walk(raiz_sub, followlinks=False):
            vivas = [d for d in subpastas if not _e_ligacao(Path(pasta) / d)]
            ligacoes += len(subpastas) - len(vivas)
            subpastas[:] = sorted(vivas)
            for nome in sorted(nomes):
                p = Path(pasta) / nome
                if p.suffix.lower() != ".jsonl":
                    continue
                if _e_ligacao(p):
                    ligacoes += 1
                    continue
                rel = p.relative_to(raiz_sub).as_posix()
                achados.append((p, f"{sid}/subagents/{rel}"))
    return achados, ligacoes


NAO_MEDIDO_SESSOES = (
    "só a pasta do perfil da raiz informada: sessão aberta com diretório atual diferente (por exemplo uma worktree) "
    "fica em pasta distinta do perfil e entra em ids_sem_arquivo, sem distinção de id errado",
)


def medir_sessoes(ids: list[str], raiz, home: Path | None = None, linhas_repetidas: int = 0) -> dict:
    """Mede só as sessões de `ids` (já validados) do perfil da `raiz`. Nunca abre nem lista outro arquivo do perfil.
    `linhas_repetidas` é o que `ler_lista_sessoes` contou; só entra no resultado."""
    for sid in ids:
        if not ID_SESSAO.fullmatch(sid):
            raise ValueError("identificador de sessão fora do formato")
    perfil = (home or Path.home()) / ".claude" / "projects" / nome_do_perfil(raiz)
    arquivos: list[tuple[Path, str]] = []
    sem_arquivo = ligacoes = com_subagentes = 0
    for sid in ids:
        achados, ign = _arquivos_da_sessao(perfil, sid)
        ligacoes += ign
        if not achados:
            sem_arquivo += 1
        com_subagentes += sum(1 for _, r in achados if "/subagents/" in r)
        arquivos.extend(achados)
    r = _medir(arquivos)
    r["sessoes"] = {"ids_na_lista": len(ids), "linhas_repetidas": linhas_repetidas, "ids_sem_arquivo": sem_arquivo,
                    "arquivos_de_subagente": com_subagentes, "ligacoes_ignoradas": ligacoes,
                    "perfil_encontrado": perfil.is_dir(), "nao_medido": list(NAO_MEDIDO_SESSOES)}
    return r


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stderr, "reconfigure"):  # mensagens de recusa com acento, também quando a saída de erro é um cano
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="Mede o gasto (tokens por message.id e tamanho dos resultados de ferramenta).")
    p.add_argument("caminhos", nargs="*", help="arquivos JSONL de transcrição ou pastas com eles")
    p.add_argument("--sessoes", metavar="LISTA", help="arquivo com um id de sessão por linha: abre só as sessões listadas "
                   "do perfil do Claude (não aceita caminhos soltos)")
    p.add_argument("--raiz", help="raiz da fundação, para achar o perfil (padrão: o diretório atual); só com --sessoes")
    p.add_argument("--saida", help="grava o JSON neste arquivo (UTF-8) em vez de imprimir")
    a = p.parse_args(argv)
    if a.sessoes:
        if a.caminhos:
            p.error("--sessoes não se mistura com caminhos soltos")
        try:
            ids, repetidos = ler_lista_sessoes(Path(a.sessoes))
        except ValueError as exc:
            p.error(str(exc))
        resultado = medir_sessoes(ids, a.raiz or os.getcwd(), linhas_repetidas=repetidos)
    else:
        if a.raiz:
            p.error("--raiz só vale com --sessoes")
        if not a.caminhos:
            p.error("informe arquivos ou pastas, ou --sessoes")
        resultado = medir([Path(c) for c in a.caminhos])
    texto = json.dumps(resultado, ensure_ascii=False, indent=2) + "\n"
    if a.saida:
        Path(a.saida).write_bytes(texto.encode("utf-8"))
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stdout.write(texto)
    return 0


if __name__ == "__main__":
    sys.exit(main())
