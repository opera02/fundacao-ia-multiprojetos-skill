"""Registro da decisão do titular para os ensaios de rota e os roteiros do kit (1.7.12, lote ROT-R4).

O registro (`fundacao.decisao_rotas/1`) é montado a partir de argumentos e gravado pelo COORDENADOR, depois da
resposta do titular: a citação literal dele é obrigatória e nunca é inventada aqui. Ele traz a data com fuso, a
rota, o provedor B, as chamadas novas autorizadas, o teto resultante (`max_calls`), os tipos de tarefa, o roteiro, o
SHA-256 do roteiro e do gabarito, os IDs de modelo (só daqui: o código não traz ID de modelo) e se a rota volta a
desligar no fim.

Roteiros: `fundacao/roteiros/ensaio-curto.json` e `piloto.json` (tarefas fictícias e gabarito). Hash do roteiro =
SHA-256 do texto canônico do arquivo (core/canon.py: sem BOM, LF, NFC; o mesmo no Windows e no WSL); hash do gabarito
= SHA-256 do JSON canônico da seção `gabarito`. O tipo `sigiloso` nunca entra num roteiro.
Este módulo não chama provedor nem abre o banco."""

from __future__ import annotations

import copy
import json
import os
import re
from datetime import datetime
from pathlib import Path

from .adapters.base import ProviderRequest, ProviderResult
from .core import routing
from .core.canon import canonical_text, sha256_json, sha256_text
from .core.contracts import ValidationError
from .core.modelos_tarefa import ID_MODELO

SCHEMA = "fundacao.decisao_rotas/1"
SCHEMA_ROTEIRO = "fundacao.roteiro_rotas/1"
PASTA_ROTEIROS = Path(__file__).resolve().parent / "roteiros"
ROTEIROS = {"curto": "ensaio-curto.json", "piloto": "piloto.json"}
PROJETO_DOS_ENSAIOS = "fundacao-de-ia"  # dados fictícios só no projeto da própria fundação; nunca juridico-lab
PROVEDOR_A = "claude-cli"
PROVEDORES_B = ("codex-cli", "local")
ROTAS_PAGAS = ("cli_assinatura", "api_creditos", "api_paga")
TIPO_PROIBIDO = "sigiloso"
_CHAVES = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_API_KEY", "OPENAI_API_KEY", "CODEX_API_KEY")
CAMPOS = {"schema_version", "data", "citacao_titular", "projeto", "rota", "provedor_a", "provedor_b",
          "chamadas_autorizadas", "max_calls", "tipos_de_tarefa", "roteiro", "sha256_roteiro", "sha256_gabarito",
          "modelos", "desligar_no_fim", "isolamento_leitura"}
_SHA = re.compile(r"[0-9a-f]{64}")
_MARCA = re.compile(r"\{(\w+)\}")
_CRIAR = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)


class Duble:
    """Dublê do ensaio sem --real: devolve o eco do pedido, rotulado como simulado."""

    def __init__(self, route: str, provider_id: str):
        self.route, self.provider_id, self.chamadas = route, provider_id, 0

    def call(self, request: ProviderRequest) -> ProviderResult:
        self.chamadas += 1
        partes = [request.objective] + [f"{c['id']} {c['sha256'][:12]} {c['text']}" for c in request.context]
        return ProviderResult(self.provider_id, self.route, "succeeded", text="[DUBLÊ: eco do pedido] " +
                              "\n".join(partes), model="dublê", simulated=True)


class Espiao:
    """Adaptador das provas: conta as chamadas e não despacha nada."""

    def __init__(self, route: str, provider_id: str):
        self.route, self.provider_id, self.chamadas = route, provider_id, 0

    def call(self, request: ProviderRequest) -> ProviderResult:
        self.chamadas += 1
        return ProviderResult(self.provider_id, self.route, "failed", dispatched=False, simulated=True,
                              diagnostic="espião: nada saiu")


def rotas_permitidas(policy: dict, tipo: str, pessoa: str, esgotadas: set[str]) -> set[str]:
    """O esperado das provas, montado só da política (sem o roteador): as rotas da ordem do tipo que estão ligadas,
    sem o teto de chamadas atingido e, se restritas ao titular, só para ele. Desvio sigiloso sem aceite: só a ordem
    distribuída."""
    ordem = policy["task_routes"].get(tipo) or []
    if tipo == TIPO_PROIBIDO and policy.get(routing.DESVIO_IGNORADO):
        ordem = [r for r in ordem if r in routing.DEFAULT_POLICY["task_routes"][TIPO_PROIBIDO]]
    return {r for r in ordem if (policy["routes"].get(r) or {}).get("enabled") is True and r not in esgotadas
            and not (policy["routes"][r].get("only_titular") and pessoa != policy.get("titular"))}


def _inteiro(valor) -> bool:
    return isinstance(valor, int) and not isinstance(valor, bool)


def validar_roteiro(roteiro) -> list[str]:
    """Problemas do roteiro; lista vazia = válido. Tipo `sigiloso` é sempre problema."""
    if not isinstance(roteiro, dict) or roteiro.get("schema_version") != SCHEMA_ROTEIRO:
        return ["roteiro fora do formato " + SCHEMA_ROTEIRO]
    tarefas, gabarito, passos = roteiro.get("tarefas"), roteiro.get("gabarito"), roteiro.get("passos")
    if not (isinstance(tarefas, dict) and tarefas and isinstance(gabarito, dict) and isinstance(passos, list)
            and passos):
        return ["roteiro sem tarefas, gabarito ou passos"]
    problemas = []
    for nome, t in tarefas.items():
        tipo = t.get("tipo") if isinstance(t, dict) else None
        if not isinstance(tipo, str) or not tipo:
            problemas.append(f"tarefa {nome}: sem tipo")
        elif tipo == TIPO_PROIBIDO:
            problemas.append(f"tarefa {nome}: o tipo sigiloso nunca entra num roteiro")
        if not isinstance((gabarito.get(nome) or {}).get("exigidos"), list):
            problemas.append(f"tarefa {nome}: sem gabarito (exigidos)")
    for i, p in enumerate(passos, start=1):
        if not (isinstance(p, dict) and p.get("n") == i and p.get("tarefa") in tarefas
                and p.get("provedor") in ("A", "B") and isinstance(p.get("modelo"), str)):
            problemas.append(f"passo {i}: fora do formato (n em ordem, tarefa conhecida, provedor A ou B, modelo)")
    return problemas


def carregar_roteiro(nome: str) -> tuple[dict, str, str]:
    """(roteiro, sha256_roteiro, sha256_gabarito) do roteiro do kit; roteiro inválido levanta ValidationError."""
    if nome not in ROTEIROS:
        raise ValidationError("roteiro desconhecido", roteiro=nome, conhecidos=sorted(ROTEIROS))
    texto = canonical_text((PASTA_ROTEIROS / ROTEIROS[nome]).read_text(encoding="utf-8"))
    roteiro = json.loads(texto)
    problemas = validar_roteiro(roteiro)
    if problemas:
        raise ValidationError("roteiro do kit inválido", problemas=problemas)
    return roteiro, sha256_text(texto), sha256_json(roteiro["gabarito"])


def rota_do_provedor(rota: str, provedor_b: str, letra: str) -> tuple[str, str]:
    """(rota, provider_id) do provedor A ou B do registro."""
    if letra == "A":
        return rota, PROVEDOR_A
    return ("local", "local") if provedor_b == "local" else (rota, provedor_b)


def passos_na_rota(roteiro: dict, rota: str, provedor_b: str) -> int:
    """Quantos passos do roteiro gastam o teto da rota do registro (a rota `local` não tem teto)."""
    return sum(1 for p in roteiro["passos"] if rota_do_provedor(rota, provedor_b, p["provedor"])[0] == rota)


def rotulos_usados(roteiro: dict) -> set[tuple[str, str]]:
    return {(p["provedor"], p["modelo"]) for p in roteiro["passos"]}


def tipos_do_roteiro(roteiro: dict) -> list[str]:
    return sorted({t["tipo"] for t in roteiro["tarefas"].values()})


def _data_com_fuso(valor) -> bool:
    try:
        return isinstance(valor, str) and datetime.fromisoformat(valor).tzinfo is not None
    except ValueError:
        return False


def validar_registro(reg) -> list[str]:
    """Problemas do registro da decisão (só o formato; o confronto com o kit e a política fica no ensaio)."""
    if not isinstance(reg, dict):
        return ["o registro da decisão não é um objeto JSON"]
    problemas = [f"campo desconhecido no registro: {c}" for c in sorted(set(reg) - CAMPOS)]
    problemas += [f"campo ausente no registro: {c}" for c in sorted(CAMPOS - set(reg))]
    if problemas:
        return problemas
    citacao = reg["citacao_titular"]
    checagens = [
        (reg["schema_version"] == SCHEMA, f"schema_version deve ser {SCHEMA}"),
        (_data_com_fuso(reg["data"]), "data deve ser ISO 8601 com fuso (ex.: 2026-11-12T10:00:00-03:00)"),
        (isinstance(citacao, str) and len(citacao.strip()) >= 3, "citacao_titular: as palavras literais do titular"),
        (reg["projeto"] == PROJETO_DOS_ENSAIOS, f"projeto dos ensaios deve ser {PROJETO_DOS_ENSAIOS}"),
        (reg["rota"] in ROTAS_PAGAS, "rota deve ser " + ", ".join(ROTAS_PAGAS)),
        (reg["provedor_a"] == PROVEDOR_A, f"provedor_a deve ser {PROVEDOR_A}"),
        (reg["provedor_b"] in PROVEDORES_B, "provedor_b deve ser " + " ou ".join(PROVEDORES_B)),
        (_inteiro(reg["chamadas_autorizadas"]) and reg["chamadas_autorizadas"] > 0,
         "chamadas_autorizadas deve ser inteiro maior que zero"),
        (_inteiro(reg["max_calls"]) and _inteiro(reg["chamadas_autorizadas"])
         and reg["max_calls"] >= reg["chamadas_autorizadas"], "max_calls deve ser inteiro >= chamadas_autorizadas"),
        (isinstance(reg["tipos_de_tarefa"], list) and reg["tipos_de_tarefa"]
         and all(isinstance(t, str) for t in reg["tipos_de_tarefa"]), "tipos_de_tarefa: lista de nomes"),
        (not (isinstance(reg["tipos_de_tarefa"], list) and TIPO_PROIBIDO in reg["tipos_de_tarefa"]),
         "o tipo sigiloso nunca entra num ensaio"),
        (reg["roteiro"] in ROTEIROS, "roteiro deve ser " + " ou ".join(sorted(ROTEIROS))),
        (isinstance(reg["sha256_roteiro"], str) and bool(_SHA.fullmatch(reg["sha256_roteiro"])),
         "sha256_roteiro: 64 hexadecimais minúsculos"),
        (isinstance(reg["sha256_gabarito"], str) and bool(_SHA.fullmatch(reg["sha256_gabarito"])),
         "sha256_gabarito: 64 hexadecimais minúsculos"),
        (isinstance(reg["desligar_no_fim"], bool), "desligar_no_fim deve ser true ou false"),
        (reg["isolamento_leitura"] is None or (isinstance(reg["isolamento_leitura"], str)
                                               and reg["isolamento_leitura"].strip()),
         "isolamento_leitura: texto ou null"),
        (reg["provedor_b"] != "codex-cli" or bool(reg["isolamento_leitura"]),
         "provedor_b codex-cli exige isolamento_leitura (o adaptador do Codex não roda sem ele)"),
    ]
    problemas = [msg for ok, msg in checagens if not ok]
    modelos = reg["modelos"]
    if not (isinstance(modelos, dict) and set(modelos) <= {"A", "B"}
            and all(isinstance(m, dict) for m in modelos.values())):
        return problemas + ["modelos: objeto {\"A\": {rótulo: ID}, \"B\": {rótulo: ID}}"]
    for letra, rotulos in modelos.items():
        for rotulo, ident in rotulos.items():
            if not (isinstance(ident, str) and ID_MODELO.fullmatch(ident)):
                problemas.append(f"modelos.{letra}.{rotulo}: ID de modelo inválido")
    return problemas


def conferir_com_roteiro(reg: dict, roteiro: dict) -> list[str]:
    """Coerência entre o registro e o roteiro do kit (tipos, modelos e chamadas)."""
    problemas = []
    if sorted(reg["tipos_de_tarefa"]) != tipos_do_roteiro(roteiro):
        problemas.append("tipos_de_tarefa difere dos tipos do roteiro: " + ", ".join(tipos_do_roteiro(roteiro)))
    faltam = sorted(f"{a}:{r}" for a, r in rotulos_usados(roteiro) if r not in reg["modelos"].get(a, {}))
    if faltam:
        problemas.append("modelos sem ID no registro: " + ", ".join(faltam))
    exigido = roteiro.get("provedor_b_exigido")
    if exigido and reg["provedor_b"] != exigido:
        problemas.append(f"este roteiro exige provedor_b = {exigido}")
    n = passos_na_rota(roteiro, reg["rota"], reg["provedor_b"])
    if reg["chamadas_autorizadas"] != n:
        problemas.append(f"chamadas_autorizadas ({reg['chamadas_autorizadas']}) difere dos passos do roteiro na "
                         f"rota {reg['rota']} ({n})")
    return problemas


def montar_registro(*, citacao: str, rota: str, provedor_b: str, chamadas: int, max_calls: int, roteiro: str,
                    modelos: dict, desligar_no_fim: bool, data: str | None = None,
                    isolamento_leitura: str | None = None) -> dict:
    """Registro a partir dos argumentos (todos vindos do coordenador, com a citação literal do titular); os tipos e os
    hashes vêm do roteiro do kit. Problema = ValidationError com a lista; nada é gravado aqui."""
    dados, sha_r, sha_g = carregar_roteiro(roteiro)
    reg = {"schema_version": SCHEMA, "data": data or datetime.now().astimezone().isoformat(timespec="seconds"),
           "citacao_titular": citacao, "projeto": PROJETO_DOS_ENSAIOS, "rota": rota, "provedor_a": PROVEDOR_A,
           "provedor_b": provedor_b, "chamadas_autorizadas": chamadas, "max_calls": max_calls,
           "tipos_de_tarefa": tipos_do_roteiro(dados), "roteiro": roteiro, "sha256_roteiro": sha_r,
           "sha256_gabarito": sha_g, "modelos": modelos, "desligar_no_fim": desligar_no_fim,
           "isolamento_leitura": isolamento_leitura}
    problemas = validar_registro(reg)
    problemas += [] if problemas else conferir_com_roteiro(reg, dados)
    if problemas:
        raise ValidationError("registro da decisão inválido", problemas=problemas)
    return reg


def ler_registro(caminho: Path) -> tuple[dict | None, str | None, list[str]]:
    """(registro, SHA-256 do JSON canônico, problemas). O canônico (e não os bytes) faz uma cópia reformatada da
    mesma decisão contar como o mesmo registro: ela também não serve de novo."""
    try:
        bruto = Path(caminho).read_bytes()
        reg = json.loads(bruto.decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return None, None, ["registro da decisão ausente ou ilegível (esperado JSON em UTF-8)"]
    problemas = validar_registro(reg)
    return reg, (None if problemas else sha256_json(reg)), problemas


def json_bytes(dados) -> bytes:
    return (json.dumps(dados, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def reservar_arquivo(pasta: Path, base: str) -> Path:
    """Cria `<base>.json` (ou `-2`, `-3`...) de forma EXCLUSIVA: nenhum registro anterior é sobrescrito, nem por
    duas execuções ao mesmo tempo."""
    pasta.mkdir(parents=True, exist_ok=True)
    n = 1
    while True:
        caminho = pasta / (base + ("" if n == 1 else f"-{n}") + ".json")
        try:
            os.close(os.open(caminho, _CRIAR))
            return caminho
        except FileExistsError:
            n += 1


def preencher(texto: str, valores: dict) -> str:
    """Troca as marcas `{nome}` pelos valores do passo; marca sem valor fica como está (e o gabarito falha)."""
    return _MARCA.sub(lambda m: str(valores.get(m.group(1), m.group(0))), texto)


def confere(texto: str, exigidos: list[str], valores: dict) -> list[str]:
    """Os termos exigidos que faltam na resposta (sem diferença de caixa)."""
    baixo = (texto or "").casefold()
    return [t for t in (preencher(e, valores) for e in exigidos) if t.casefold() not in baixo]


def chaves_no_ambiente(ambiente) -> list[str]:
    """Nomes (nunca valores) de chaves de API no ambiente; na rota de assinatura, a CLI cobraria créditos de API."""
    return sorted(n for n, v in ambiente.items() if v and (n.upper() in _CHAVES or (
        n.upper().startswith(("ANTHROPIC_", "OPENAI_", "CODEX_")) and ("KEY" in n.upper() or "TOKEN" in n.upper()))))


def registro_ja_usado(raiz: Path, sha_reg: str) -> bool:
    """Um ensaio real já gravou evidência com este registro (mesmo SHA-256): ele não serve de novo."""
    for arquivo in (Path(raiz) / "evidence" / "provedores").glob("*-1712-*.json"):
        try:
            dados = json.loads(arquivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(dados, dict) and dados.get("modo") == "real" and dados.get("registro_sha256") == sha_reg:
            return True
    return False


def politica_do_passo(policy: dict, reg: dict, roteiro: dict, passo: dict) -> tuple[dict, dict, str]:
    """Política do passo: a da raiz (rotas, tetos e titular iguais) com um só alvo para o tipo do passo; o ID do
    modelo vem do registro."""
    tarefa = roteiro["tarefas"][passo["tarefa"]]
    rota, pid = rota_do_provedor(reg["rota"], reg["provedor_b"], passo["provedor"])
    alvo = {"route": rota, "provider_id": pid, "model": reg["modelos"][passo["provedor"]][passo["modelo"]],
            "effort": None if pid == "local" else tarefa.get("esforco")}
    p = copy.deepcopy({k: v for k, v in policy.items() if k != routing.DESVIO_IGNORADO})
    p.update(task_routes={tarefa["tipo"]: [rota]}, task_models={tarefa["tipo"]: [alvo]})
    return p, alvo, tarefa["tipo"]


def proposta_do_piloto(roteiro: dict, reg: dict, passos: list[dict]) -> dict | None:
    """Por tipo: o modelo mais barato que acertou todas as repetições vira o primeiro alvo; o maior, a alternativa."""
    ordem = [tuple(o) for o in roteiro.get("ordem_de_custo") or []]
    if not ordem:
        return None
    proposta = {}
    for tipo in tipos_do_roteiro(roteiro):
        plano = {o: [p for p in roteiro["passos"] if (p["provedor"], p["modelo"]) == o
                     and roteiro["tarefas"][p["tarefa"]]["tipo"] == tipo] for o in ordem}
        feitos = {o: [i.get("acertou") for i in passos
                      if i["tipo"] == tipo and (i["provedor"], i["modelo_rotulo"]) == o] for o in ordem}
        vencedor = next((o for o in ordem if plano[o] and len(feitos[o]) == len(plano[o]) and all(feitos[o])), None)
        proposta[tipo] = {"acertos": {f"{a}:{r}": f"{sum(1 for x in feitos[(a, r)] if x)}/{len(plano[(a, r)])}"
                                      for a, r in ordem},
                          "primeiro": f"{vencedor[0]}:{reg['modelos'][vencedor[0]][vencedor[1]]}" if vencedor else None,
                          "alternativa": f"{ordem[-1][0]}:{reg['modelos'][ordem[-1][0]][ordem[-1][1]]}"}
    return {"por_tipo": proposta, "nota": "proposta, não aplicada; n pequeno (2 por modelo) não firma conclusão"}
