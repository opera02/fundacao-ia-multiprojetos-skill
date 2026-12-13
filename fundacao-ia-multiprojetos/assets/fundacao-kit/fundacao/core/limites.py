"""Tetos de recursos dos componentes (auditoria Codex Security da 1.7.6, #9).

Prazo e autorização não limitam memória: um pedido enorme, um arquivo enorme ou um filho que escreve sem parar
enchem a memória antes do prazo. O registro do componente (`registry/components/<id>.json`) pode declarar
`limits`; o que ele não declara vale pelo padrão abaixo, e nome desconhecido ou valor que não seja inteiro positivo
torna o registro inválido (erro de digitação não desliga um teto em silêncio). Quem aplica:
- o despacho (`core/components.py`) calcula o tamanho do JSON antes de materializá-lo, inicia o processo somente se
  ele couber e passa os tetos de stdout, stderr, resultado e memória ao executor (`core/processo.py`); o resultado
  decodificado é o JSON de stdout, limitado pelo menor teto de saída/resultado;
- os de arquivo vão no pedido (`limits`) ao componente que lê arquivos: o `source_manifest` recusa antes de ler
  (pelo tamanho no disco) e lê em blocos, sem passar do teto.
"""

from __future__ import annotations

import json
from typing import Any

from .contracts import ValidationError

_MIB = 1024 * 1024
PADRAO = {
    "request_bytes": 1 * _MIB,        # pedido serializado (JSON) que vai ao componente pela entrada padrão
    "stdout_bytes": 4 * _MIB,         # resultado: o JSON que o componente escreve em stdout
    "stderr_bytes": 1 * _MIB,         # diagnóstico
    "result_bytes": 4 * _MIB,         # JSON entregue ao decodificador no processo da fundação
    "memory_bytes": 512 * _MIB,       # espaço de endereçamento do componente e de cada descendente
    "max_files": 1000,                # documentos por pedido
    "file_bytes": 1024 * _MIB,        # bytes de cada arquivo lido
    "total_file_bytes": 4096 * _MIB,  # bytes somados dos arquivos lidos num pedido
}


def _tamanho_string_json(texto: str, teto: int) -> int:
    """Bytes da string no JSON ASCII padrão; devolve `teto + 1` assim que prova que não cabe."""
    total = 2  # aspas
    if total > teto:
        return teto + 1
    for caractere in texto:
        codigo = ord(caractere)
        if caractere in ('"', "\\", "\b", "\f", "\n", "\r", "\t"):
            total += 2
        elif codigo < 0x20 or codigo > 0x7E:
            total += 6 if codigo <= 0xFFFF else 12  # \uXXXX ou par substituto
        else:
            total += 1
        if total > teto:
            return teto + 1
    return total


def _tamanho_inteiro_json(valor: int, teto: int) -> int:
    """Tamanho decimal sem criar uma string potencialmente maior que o orçamento restante."""
    sinal = 1 if valor < 0 else 0
    restante = teto - sinal
    if restante < 1:
        return teto + 1
    bits = int.bit_length(valor)
    # log10(2) > 0,301: este limite inferior só recusa quando os algarismos certamente não cabem.
    algarismos_minimos = 1 if bits == 0 else ((bits - 1) * 301) // 1000 + 1
    if algarismos_minimos > restante:
        return teto + 1
    tamanho = len(int.__repr__(valor))
    return tamanho if tamanho <= teto else teto + 1


def _tamanho_chave_json(chave: Any, teto: int) -> int:
    if isinstance(chave, str):
        return _tamanho_string_json(chave, teto)
    if chave is True:
        return 6 if teto >= 6 else teto + 1  # "true"
    if chave is False:
        return 7 if teto >= 7 else teto + 1  # "false"
    if chave is None:
        return 6 if teto >= 6 else teto + 1  # "null"
    if isinstance(chave, int):
        if teto < 2:
            return teto + 1
        interno = _tamanho_inteiro_json(chave, teto - 2)
        return interno + 2 if interno <= teto - 2 else teto + 1
    if isinstance(chave, float):
        tamanho = len(json.dumps(chave)) + 2  # números usados como chave também recebem aspas
        return tamanho if tamanho <= teto else teto + 1
    raise TypeError(f"keys must be str, int, float, bool or None, not {type(chave).__name__}")


def _tamanho_json(valor: Any, teto: int, marcadores: set[int]) -> int:
    """Tamanho exato do `json.dumps` padrão, interrompido quando passa de `teto`."""
    if isinstance(valor, str):
        return _tamanho_string_json(valor, teto)
    if valor is None:
        return 4 if teto >= 4 else teto + 1
    if valor is True:
        return 4 if teto >= 4 else teto + 1
    if valor is False:
        return 5 if teto >= 5 else teto + 1
    if isinstance(valor, int):
        return _tamanho_inteiro_json(valor, teto)
    if isinstance(valor, float):
        tamanho = len(json.dumps(valor))
        return tamanho if tamanho <= teto else teto + 1
    if isinstance(valor, (list, tuple)):
        identidade = id(valor)
        if identidade in marcadores:
            raise ValueError("Circular reference detected")
        total = 2  # colchetes
        if total > teto:
            return teto + 1
        marcadores.add(identidade)
        try:
            for indice, item in enumerate(valor):
                total += 2 if indice else 0  # separador padrão: vírgula e espaço
                if total > teto:
                    return teto + 1
                tamanho = _tamanho_json(item, teto - total, marcadores)
                if tamanho > teto - total:
                    return teto + 1
                total += tamanho
        finally:
            marcadores.remove(identidade)
        return total
    if isinstance(valor, dict):
        identidade = id(valor)
        if identidade in marcadores:
            raise ValueError("Circular reference detected")
        total = 2  # chaves
        if total > teto:
            return teto + 1
        marcadores.add(identidade)
        try:
            for indice, (chave, item) in enumerate(valor.items()):
                total += 2 if indice else 0
                if total > teto:
                    return teto + 1
                tamanho_chave = _tamanho_chave_json(chave, teto - total)
                if tamanho_chave > teto - total:
                    return teto + 1
                total += tamanho_chave + 2  # separador padrão: dois-pontos e espaço
                if total > teto:
                    return teto + 1
                tamanho_item = _tamanho_json(item, teto - total, marcadores)
                if tamanho_item > teto - total:
                    return teto + 1
                total += tamanho_item
        finally:
            marcadores.remove(identidade)
        return total
    raise TypeError(f"Object of type {type(valor).__name__} is not JSON serializable")


def json_com_teto(valor: Any, teto: int) -> bytes | None:
    """Serializa somente depois de provar que o JSON inteiro cabe em `teto` bytes.

    O `json.dumps` padrão usa somente ASCII; a contagem acima pode, portanto, limitar bytes sem criar primeiro a
    string/bytes irrestrita. `None` significa que o valor ultrapassa o teto.
    """
    if _tamanho_json(valor, teto, set()) > teto:
        return None
    serializado = json.dumps(valor).encode("utf-8")
    return serializado if len(serializado) <= teto else None  # defesa contra mudança futura no formato


def limites_do_componente(entry: dict) -> dict:
    """Tetos do componente: os declarados em `limits` sobre o padrão. Declaração inválida: ValidationError."""
    declarados = entry.get("limits", {})
    if not isinstance(declarados, dict):
        raise ValidationError("limits deve ser um objeto", component_id=entry.get("component_id"))
    desconhecidos = sorted(set(declarados) - set(PADRAO))
    if desconhecidos:
        raise ValidationError("limits com nome desconhecido", component_id=entry.get("component_id"),
                              nomes=desconhecidos, conhecidos=sorted(PADRAO))
    for nome, valor in declarados.items():
        if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
            raise ValidationError(f"limits.{nome} deve ser inteiro positivo (bytes ou quantidade)",
                                  component_id=entry.get("component_id"))
    return {**PADRAO, **declarados}
