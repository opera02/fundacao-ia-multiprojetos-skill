"""Programa de ensaio no lugar das CLIs do Claude e do Codex (1.7.12, lote ROT-R3).

Roda como processo de verdade (o executor `core/processo.py` o inicia), mas só imprime o JSON documentado de cada CLI:
- `--tipo claude`: um objeto JSON (`claude -p ... --output-format json`) com `result`, `is_error`, `session_id`,
  `total_cost_usd`, `usage` e `modelUsage` (um modelo por chave);
- `--tipo codex`: JSONL (`codex exec --json -`) com `thread.started`, `item.completed` (`agent_message`) e
  `turn.completed` (`usage`). O Codex NÃO informa o modelo: nada aqui o diz.

Nunca usa rede, nunca chama outro programa e não importa nada além de `json`, `os` e `sys`. Cada partida acrescenta
uma linha ao arquivo de `--registro` (tipo, argumentos recebidos depois de `--` e tamanho da entrada padrão): é a
prova de quantos processos iniciaram. Opções do ensaio vêm antes do `--`; o que vem depois é a linha de comando que
o adaptador montou (o teste troca só o primeiro item, o executável).

Uso (feito pelo teste): python -I cli_falsa_rotas.py --tipo claude --registro R [--modelos a,b] [--custo 0.0012] -- ARGS
"""

import json
import os
import sys


def opcoes(argv):
    """Separa as opções do ensaio (antes de `--`) dos argumentos que o adaptador montou (depois)."""
    corte = argv.index("--") if "--" in argv else len(argv)
    feitas, i = {}, 0
    while i < corte:
        feitas[argv[i].lstrip("-")] = argv[i + 1]
        i += 2
    return feitas, argv[corte + 1:]


def saida_claude(modelos, custo):
    return {"type": "result", "subtype": "success", "is_error": False, "num_turns": 1,
            "result": "Resposta ficticia de ensaio", "session_id": "sessao-de-ensaio", "total_cost_usd": custo,
            "usage": {"input_tokens": 10, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0,
                      "output_tokens": 5},
            "modelUsage": {m: {"inputTokens": 10, "outputTokens": 5, "costUSD": custo} for m in modelos}}


def saida_codex():
    eventos = [{"type": "thread.started", "thread_id": "fio-de-ensaio"}, {"type": "turn.started"},
               {"type": "item.completed", "item": {"id": "item_0", "type": "agent_message",
                                                   "text": "Resposta ficticia de ensaio"}},
               {"type": "turn.completed", "usage": {"input_tokens": 10, "cached_input_tokens": 0, "output_tokens": 5,
                                                    "reasoning_output_tokens": 0}}]
    return "\n".join(json.dumps(e) for e in eventos) + "\n"


def main(argv):
    feitas, recebidos = opcoes(argv)
    entrada = sys.stdin.buffer.read()
    with open(feitas["registro"], "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps({"tipo": feitas["tipo"], "args": recebidos, "bytes_de_entrada": len(entrada),
                            "pid": os.getpid()}) + "\n")
    if feitas["tipo"] == "claude":
        modelos = [m for m in feitas.get("modelos", "").split(",") if m]
        texto = json.dumps(saida_claude(modelos, float(feitas.get("custo", "0.0012")))) + "\n"
    else:
        texto = saida_codex()
    sys.stdout.write(texto)
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
