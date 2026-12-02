"""Migração da política de rotas de `fundacao.route/1` para `fundacao.route/2` (1.7.12, lote ROT-R1).

O `/2` só acrescenta `task_models` (modelo e esforço por tipo de tarefa). A migração muda SÓ o formato: troca o
`schema_version` e acrescenta uma frase à `observacao`. Não liga rota, não muda teto, titular nem a rota `sigiloso`;
`task_models` entra depois, por decisão do titular.

Três passos, todos pela administração (a CLI confere):
- simular: mostra o texto novo, o SHA-256 dos dois textos, a validação e a TRIAGEM de cada tipo de tarefa antes e
  depois (adaptadores espiões, banco de triagem descartável: nenhum despacho, nenhuma gravação na política). A prova
  de equivalência recusa a migração se a triagem mudar em qualquer tipo, para qualquer das duas pessoas ensaiadas
  (a titular e uma outra), ou se algo além do formato mudar. O hash da política muda: se o aceite do titular sobre
  `registry/configuracao-decidida.json` aprovava o desvio sigiloso do hash antigo, a triagem muda e a migração
  recusa (o desvio perderia o efeito); sem aceite vigente, o desvio já está ignorado dos dois lados.
- aplicar: exige o SHA-256 da política atual que a simulação mostrou (outra sessão pode ter mudado o arquivo entre
  as duas), guarda os bytes de hoje em `evidence/provedores/preparo/` e troca o arquivo de forma atômica
  (temporário na mesma pasta + `os.replace`). Limite: não há trava entre a conferência final e a troca; a janela é de
  milissegundos e não foi medida.
- desfazer: restaura só uma referência cujo hash e arquivo conferem com o registro da migração aplicada, que é um
  `/1` válido e que, migrada, dá exatamente a política atual (a que a migração gravou). O registro forjado que falhe uma
  dessas conferências recusa; o forjado com um `/1` equivalente (outra `observacao` ou outra formatação, que migrado dá
  a mesma política) passa e restaura esse `/1`, não o de antes (lote s-fecho).

Registros em `evidence/provedores/`: `migracao-politica-<data>.json` (simulação), `...-aplicada.json` e
`...-desfeita.json`, e `...-recusada.json` (a aplicação recusada). Nome livre: repetir no mesmo dia acrescenta `-2`,
`-3`; nenhum registro é sobrescrito. Este módulo não chama provedor nem LLM."""

from __future__ import annotations

import json
import os
import re
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .auth import Principal
from .canon import sha256_bytes
from .contracts import ValidationError
from .db import connect
from .modelos_tarefa import alvos_da_tarefa
from .politica_rotas import desvio_sem_decisao, validar_politica
from .routing import DEFAULT_POLICY, DESVIO_IGNORADO, Router

ARQUIVO = "registry/route_policy.json"
PASTA_REGISTROS = "evidence/provedores"
PASTA_REFERENCIAS = "evidence/provedores/preparo"
SCHEMA_REGISTRO = "fundacao.migracao_rotas/1"
V1, V2 = "fundacao.route/1", "fundacao.route/2"
NOTA = ("Migrada de fundacao.route/1 para fundacao.route/2 sem mudar rotas, tetos nem a rota sigilosa; "
        "task_models só entra por decisão do titular.")
AVISO_HASH = ("O SHA-256 da política muda com a migração: um item de registry/configuracao-decidida.json ligado ao "
              "hash antigo deixa de casar. Para valer um desvio da rota sigilosa, o titular assina de novo um aceite "
              "sobre a política migrada.")
_SHA = re.compile(r"[0-9a-f]{64}")
_DATA = re.compile(r"\d{4}-\d{2}-\d{2}")


class _Espiao:
    """Adaptador de triagem: se alguém o chamar, o teste e a simulação falham alto."""

    def __init__(self, rota: str):
        self.route, self.provider_id, self.chamadas = rota, "espiao-" + rota, 0

    def call(self, request):
        self.chamadas += 1
        raise AssertionError("a triagem nunca despacha")


@contextmanager
def banco_de_triagem():
    """Banco vazio e descartável (tabelas da fundação) para a triagem; fecha e apaga ao sair."""
    with tempfile.TemporaryDirectory(prefix="fundacao-triagem-", ignore_cleanup_errors=True) as pasta:
        con = connect(Path(pasta) / "triagem.sqlite")
        try:
            yield con
        finally:
            con.close()


def _data(data: str | None) -> str:
    if data is None:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if not _DATA.fullmatch(data):
        raise ValidationError("data fora do formato AAAA-MM-DD")
    return data


def _json(dados) -> bytes:
    return (json.dumps(dados, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _gravar(destino: Path, dados: bytes) -> None:
    """Troca atômica: arquivo temporário na mesma pasta, fsync e `os.replace`."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(destino.parent), prefix="." + destino.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(dados)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, destino)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def _nome_livre(pasta: Path, base: str, sufixo: str = ".json") -> Path:
    n = 1
    while (pasta / (base + ("" if n == 1 else f"-{n}") + sufixo)).exists():
        n += 1
    return pasta / (base + ("" if n == 1 else f"-{n}") + sufixo)


def _arquivo_da_politica(raiz: Path) -> Path:
    caminho = Path(raiz) / ARQUIVO
    if caminho.is_symlink() or not caminho.is_file():
        raise ValidationError("registry/route_policy.json ausente ou não é arquivo comum: não há o que migrar "
                              "(sem o arquivo vale a política distribuída)")
    return caminho


def _ler(raiz: Path) -> tuple[bytes, dict, str]:
    bruto = _arquivo_da_politica(raiz).read_bytes()
    try:
        politica = json.loads(bruto.decode("utf-8"))
    except ValueError as exc:
        raise ValidationError("registry/route_policy.json não é JSON válido em UTF-8") from exc
    return bruto, politica, sha256_bytes(bruto)


def texto_migrado(politica: dict) -> bytes:
    """Bytes da política em `/2`: só `schema_version` e `observacao` mudam. Recusa o que não for `/1` válido."""
    if not isinstance(politica, dict) or politica.get("schema_version") != V1:
        raise ValidationError("só a política em fundacao.route/1 migra (a atual já está em /2 ou é desconhecida)")
    problemas = validar_politica(politica)
    if problemas:
        raise ValidationError("a política atual é inválida; corrija antes de migrar: " + "; ".join(problemas))
    novo = json.loads(json.dumps(politica))
    novo["schema_version"] = V2
    antiga = novo.get("observacao", "")
    novo["observacao"] = antiga if NOTA in antiga else (antiga + " " + NOTA).strip()
    return _json(novo)


def _politica_efetiva(raiz: Path, politica: dict, sha: str) -> dict:
    """A política como `routing.load_policy` a entrega: sem aceite vigente, a ordem sigilosa local fica ignorada."""
    efetiva = json.loads(json.dumps(politica))
    if "sigiloso" in efetiva["task_routes"] and (motivo := desvio_sem_decisao(raiz, efetiva, sha)):
        efetiva[DESVIO_IGNORADO] = {"ordem_local": efetiva["task_routes"]["sigiloso"], "motivo": motivo}
        efetiva["task_routes"]["sigiloso"] = list(DEFAULT_POLICY["task_routes"]["sigiloso"])
    return efetiva


def triagem(raiz: Path, politica: dict, sha: str, con) -> dict:
    """Para cada tipo de tarefa e para a titular e uma outra pessoa ensaiadas: cada rota e o motivo (`ok` ou a
    exclusão), mais a ordem dos alvos. Adaptadores espiões: `despachos` tem de ser 0."""
    efetiva = _politica_efetiva(raiz, politica, sha)
    espioes = {rota: _Espiao(rota) for rota in efetiva["routes"]}
    pessoas = {"titular": efetiva.get("titular") or "titular-ensaiada", "outra_pessoa": "outra-pessoa-ensaiada"}
    tipos = {}
    for tipo in sorted(efetiva["task_routes"]):
        tipos[tipo] = {"alvos": [r for r, _a, _p in alvos_da_tarefa(efetiva, tipo, espioes, None)]}
        for rotulo, quem in pessoas.items():
            roteador = Router(con, Principal(quem, "teste-simulado"), efetiva, espioes)
            tipos[tipo][rotulo] = [[rota, motivo] for rota, motivo in roteador.candidate_routes(tipo)]
    return {"tipos": tipos, "despachos": sum(e.chamadas for e in espioes.values())}


def _so_o_formato(antes: dict, depois: dict) -> bool:
    return ({k: v for k, v in antes.items() if k not in ("schema_version", "observacao")}
            == {k: v for k, v in depois.items() if k not in ("schema_version", "observacao")})


def plano(raiz: Path) -> dict:
    """Tudo o que a simulação mostra, sem gravar nada. Não decide: `problemas` diz o que impede."""
    bruto, antiga, sha = _ler(raiz)
    novo_bytes = texto_migrado(antiga)
    nova, sha_novo = json.loads(novo_bytes), sha256_bytes(novo_bytes)
    with banco_de_triagem() as con:
        antes, depois = triagem(raiz, antiga, sha, con), triagem(raiz, nova, sha_novo, con)
    diferencas = [t for t in sorted(set(antes["tipos"]) | set(depois["tipos"]))
                  if antes["tipos"].get(t) != depois["tipos"].get(t)]
    problemas = [f"validação do /2: {p}" for p in validar_politica(nova)]
    problemas += [f"a triagem do tipo de tarefa {t} muda com a migração" for t in diferencas]
    problemas += ["algo além do formato mudou (rotas, tetos, titular ou ordens)"] * (not _so_o_formato(antiga, nova))
    problemas += ["a triagem despachou chamada"] * bool(antes["despachos"] + depois["despachos"])
    return {"arquivo": ARQUIVO, "sha256_atual": sha, "sha256_novo": sha_novo, "texto_novo": novo_bytes.decode("utf-8"),
            "bytes_atuais": bruto, "validacao_do_novo": validar_politica(nova), "triagem_antes": antes,
            "triagem_depois": depois, "tipos_diferentes": diferencas, "equivalente": not problemas,
            "problemas": problemas, "despachos": 0, "avisos": [AVISO_HASH]}


def _registro(raiz: Path, nome: Path, estado: str, dados: dict) -> str:
    corpo = {k: v for k, v in dados.items() if k != "bytes_atuais"}
    _gravar(nome, _json({"schema_version": SCHEMA_REGISTRO, "estado": estado,
                         "registrado_em": datetime.now(timezone.utc).isoformat(), **corpo}))
    return nome.relative_to(raiz).as_posix()


def _recusar_se_houver_problema(raiz: Path, p: dict, nome: Path) -> None:
    if p["problemas"]:
        evidencia = _registro(raiz, nome, "recusada", p)
        raise ValidationError("migração recusada: " + "; ".join(p["problemas"]), evidencia=evidencia,
                              tipos_diferentes=p["tipos_diferentes"])


def simular(raiz: Path, *, data: str | None = None) -> dict:
    raiz, data = Path(raiz), _data(data)
    p = plano(raiz)
    nome = _nome_livre(raiz / PASTA_REGISTROS, f"migracao-politica-{data}")  # simulação ou recusa: nunca por cima
    _recusar_se_houver_problema(raiz, p, nome)
    resultado = {"estado": "simulada", **{k: v for k, v in p.items() if k != "bytes_atuais"}}
    resultado["evidencia"] = _registro(raiz, nome, "simulada", p)
    return resultado


def aplicar(raiz: Path, sha_esperado: str, *, data: str | None = None) -> dict:
    raiz, data = Path(raiz), _data(data)
    if not _SHA.fullmatch(str(sha_esperado or "").lower()):
        raise ValidationError("--sha-esperado deve ser o SHA-256 (64 hexadecimais) que a simulação mostrou")
    p = plano(raiz)
    _recusar_se_houver_problema(raiz, p, _nome_livre(raiz / PASTA_REGISTROS, f"migracao-politica-{data}-recusada"))
    if p["sha256_atual"] != sha_esperado.lower():
        raise ValidationError("a política mudou desde a simulação (outra sessão?): simule de novo", sha256_atual=p["sha256_atual"])
    referencia = _nome_livre(raiz / PASTA_REFERENCIAS, f"route_policy.{data}-antes-v2")
    _gravar(referencia, p["bytes_atuais"])
    if sha256_bytes(referencia.read_bytes()) != p["sha256_atual"]:
        raise ValidationError("a referência gravada não confere com a política atual: nada foi trocado")
    destino = _arquivo_da_politica(raiz)
    if sha256_bytes(destino.read_bytes()) != p["sha256_atual"]:  # última conferência antes da troca
        raise ValidationError("a política mudou durante a migração (outra sessão?): nada foi trocado")
    _gravar(destino, p["texto_novo"].encode("utf-8"))
    if sha256_bytes(destino.read_bytes()) != p["sha256_novo"]:
        _gravar(destino, p["bytes_atuais"])
        if sha256_bytes(destino.read_bytes()) != p["sha256_atual"]:  # a restauração também se confere
            raise ValidationError("a política gravada não confere com o texto novo e não foi possível restaurar a de "
                                  "antes: restaure a cópia " + referencia.relative_to(raiz).as_posix())
        raise ValidationError("a política gravada não confere com o texto novo: restaurada a de antes")
    dados = {**p, "referencia": {"arquivo": referencia.relative_to(raiz).as_posix(), "sha256": p["sha256_atual"]}}
    evidencia = _registro(raiz, _nome_livre(raiz / PASTA_REGISTROS, f"migracao-politica-{data}-aplicada"), "aplicada", dados)
    return {"estado": "aplicada", "sha256_antes": p["sha256_atual"], "sha256_depois": p["sha256_novo"],
            "referencia": dados["referencia"], "evidencia": evidencia, "avisos": p["avisos"]}


def _referencia(registro: dict) -> dict:
    """A `referencia` do registro; texto, lista ou outra coisa que não é o objeto esperado conta como vazia (revisão
    c-rotas r2-c: o registro forjado assim dava AttributeError e agora não descreve referência nenhuma)."""
    ref = registro.get("referencia")
    return ref if isinstance(ref, dict) else {}


def _registros_aplicados(raiz: Path, sha_referencia: str) -> list[dict]:
    achados = []
    for caminho in sorted((raiz / PASTA_REGISTROS).glob("migracao-politica-*-aplicada*.json"), reverse=True):
        try:
            dados = json.loads(caminho.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if (isinstance(dados, dict) and dados.get("estado") == "aplicada"
                and _referencia(dados).get("sha256") == sha_referencia):
            achados.append(dados)
    return achados


def desfazer(raiz: Path, referencia: Path, *, data: str | None = None) -> dict:
    raiz, data = Path(raiz).resolve(), _data(data)
    informado = Path(referencia) if Path(referencia).is_absolute() else raiz / referencia
    caminho = informado.resolve()
    if informado.is_symlink() or not caminho.is_file() or not caminho.is_relative_to((raiz / PASTA_REFERENCIAS).resolve()):
        raise ValidationError("a referência deve ser um arquivo de evidence/provedores/preparo/ da fundação")
    bytes_ref = caminho.read_bytes()
    sha_ref = sha256_bytes(bytes_ref)
    candidatos = _registros_aplicados(raiz, sha_ref)
    if not candidatos:
        raise ValidationError("nenhum registro de migração aplicada tem o hash desta referência: nada foi restaurado")
    rel = caminho.relative_to(raiz).as_posix()
    # um registro forjado que case o hash não esconde o legítimo: vale o primeiro que descreve esta referência
    registro = next((c for c in candidatos if c.get("sha256_atual") == sha_ref
                     and _referencia(c).get("arquivo") == rel), None)
    if registro is None:
        raise ValidationError("o registro da migração não descreve esta referência (hash de antes ou arquivo "
                              "diferentes): nada foi restaurado")
    destino = _arquivo_da_politica(raiz)
    atual = sha256_bytes(destino.read_bytes())
    if atual != registro.get("sha256_novo"):
        raise ValidationError("a política atual não é a que a migração gravou (mudou depois?): nada foi restaurado",
                              sha256_atual=atual)
    try:
        restaurada = json.loads(bytes_ref.decode("utf-8"))
    except ValueError as exc:
        raise ValidationError("a referência não é JSON válido em UTF-8") from exc
    try:
        migrada = texto_migrado(restaurada)  # só um /1 válido; confere abaixo que migra para a atual
    except ValidationError as exc:
        raise ValidationError("a referência não é uma política /1 válida: nada foi restaurado") from exc
    if sha256_bytes(migrada) != atual:
        raise ValidationError("a referência migrada não dá a política atual: não é a política de antes desta "
                              "migração; nada foi restaurado")
    if sha256_bytes(destino.read_bytes()) != atual:  # última conferência antes da troca, como no aplicar
        raise ValidationError("a política mudou durante o desfazer (outra sessão?): nada foi restaurado")
    _gravar(destino, bytes_ref)
    if sha256_bytes(destino.read_bytes()) != sha_ref:
        raise ValidationError("a política restaurada não confere com a referência")
    dados = {"sha256_antes_de_desfazer": atual, "sha256_restaurado": sha_ref,
             "referencia": caminho.relative_to(raiz).as_posix()}
    evidencia = _registro(raiz, _nome_livre(raiz / PASTA_REGISTROS, f"migracao-politica-{data}-desfeita"), "desfeita", dados)
    return {"estado": "desfeita", **dados, "evidencia": evidencia}
