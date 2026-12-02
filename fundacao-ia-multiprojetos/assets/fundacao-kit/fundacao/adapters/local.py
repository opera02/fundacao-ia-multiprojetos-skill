"""Adaptador da rota `local`: um modelo que roda neste PC, sem rede e sem provedor (1.7.12, lote ROT-R2).

No formato `fundacao.route/2` o roteador só despacha se o adaptador tiver o mesmo `provider_id` e a mesma rota do
alvo de `task_models` (core/modelos_tarefa.py). O provedor da rota `local` chama-se `local`; o adaptador da raiz
deste PC (`ferramentas/adaptador_local.py`, do kit 1.4.1) usa outro nome e seria recusado no `/2`.

- O gerador é injetado: `LocalModelProvider(gerador=f)`, com `f(prompt, max_novos) -> dict` (chaves `texto`,
  `tokens_entrada`, `tokens_saida`, `segundos`, `modelo`). O kit não carrega modelo nem importa biblioteca de
  terceiros (`torch`, `transformers`): a lista do que o kit importa de fora é conferida pelo atualizador
  (scripts/codigo_conferido.py). Quem habilita a rota monta o gerador fora do kit (na raiz deste PC, em
  `ferramentas/modelo_local.py`) e o entrega a este adaptador. Os testes usam um gerador falso.
- Manifesto opcional (`pasta=`, `manifesto=`, juntos): antes da primeira geração, confere tamanho e SHA-256 de cada
  arquivo do manifesto contra a pasta do modelo; divergência ou ausência = nada roda (`dispatched=False`). A
  conferência vale uma vez por adaptador e NÃO prova que o gerador carregou aquela pasta: ela registra a decisão de
  quem monta o gerador.
- Modelo observado: o que o gerador informa; sem isso, o do manifesto conferido (`repo_id@revisão`); sem nada,
  `unknown`. Nunca o modelo pedido pela política: a trilha mostra pedido e observado lado a lado.
- Esforço: o `/2` exige `effort` nulo na rota local; o adaptador não usa esforço.
- Sem custo de provedor: `custo_usd` fica nulo (não medido), como no adaptador da raiz. A rota local não tem
  `max_usd` (o roteador pularia um provedor sem `max_budget_usd`).
- Prazo: a geração roda no processo do chamador; `max_seconds` NÃO é imposto (limite conhecido, não medido).
- `dispatched=False` só quando nada rodou (gerador ausente, manifesto que não confere); erro depois de o gerador
  começar conta como chamada que saiu. A mensagem do erro do gerador não vai para o diagnóstico (só o tipo): o texto
  pode conter trechos do pedido."""

from __future__ import annotations

import hashlib
import json
import uuid
from pathlib import Path

from .base import ProviderRequest, ProviderResult, Timer, build_prompt


class ModeloIndisponivel(Exception):
    """Nada rodou: modelo não configurado ou divergente do manifesto (texto fixo do kit)."""


def conferir_manifesto(manifesto: Path, pasta: Path) -> dict:
    """Confere tamanho e SHA-256 de cada arquivo do manifesto contra a pasta do modelo; devolve o manifesto."""
    try:
        man = json.loads(Path(manifesto).read_text(encoding="utf-8"))
        itens = man["arquivos"]
        man["repo_id"], man["revision"]  # noqa: B018 — as duas chaves são exigidas
        if not isinstance(itens, list) or not itens or not all(isinstance(i, dict) for i in itens):
            raise TypeError("arquivos")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ModeloIndisponivel("manifesto do modelo local ausente ou fora do formato") from exc
    base = Path(pasta).resolve()
    for item in itens:
        caminho = (base / str(item.get("path", ""))).resolve()
        if not item.get("path") or not caminho.is_relative_to(base) or not caminho.is_file():
            raise ModeloIndisponivel("arquivo do manifesto ausente ou fora da pasta do modelo")
        resumo = hashlib.sha256()
        try:
            with open(caminho, "rb") as f:
                for bloco in iter(lambda: f.read(1 << 20), b""):
                    resumo.update(bloco)
            tamanho = caminho.stat().st_size
        except OSError as exc:  # arquivo travado ou sem permissão: nada rodou
            raise ModeloIndisponivel("um arquivo do modelo não pôde ser lido: modelo não carregado") from exc
        if tamanho != item.get("bytes") or resumo.hexdigest() != item.get("sha256"):
            raise ModeloIndisponivel("um arquivo do modelo difere do manifesto: modelo não carregado")
    return man


def identificacao(manifesto: dict) -> str:
    return f"{manifesto['repo_id']}@{str(manifesto['revision'])[:12]}"


def _inteiro(valor):
    return valor if isinstance(valor, int) and not isinstance(valor, bool) else None


class LocalModelProvider:
    provider_id = "local"
    route = "local"

    def __init__(self, gerador=None, *, pasta: Path | None = None, manifesto: Path | None = None,
                 max_novos: int = 160):
        self._gerar = gerador
        self._pasta, self._manifesto, self._conferido = pasta, manifesto, None
        self.max_novos = max_novos

    def _preparar(self):
        if self._gerar is None:
            raise ModeloIndisponivel("modelo local não configurado: entregue um gerador ao adaptador")
        if (self._pasta is None) != (self._manifesto is None):
            raise ModeloIndisponivel("informe a pasta e o manifesto do modelo juntos")
        if self._manifesto is not None and self._conferido is None:
            self._conferido = conferir_manifesto(Path(self._manifesto), Path(self._pasta))  # só na 1ª chamada
        return self._gerar

    def call(self, request: ProviderRequest) -> ProviderResult:
        with Timer() as t:
            try:
                gerar = self._preparar()  # só aqui "nada rodou": gerador ausente ou manifesto que não confere
            except ModeloIndisponivel as exc:
                return ProviderResult(self.provider_id, self.route, "failed", dispatched=False, diagnostic=str(exc)[:300])
            try:
                g = gerar(build_prompt(request), self.max_novos)
            except Exception as exc:  # noqa: BLE001 — o gerador começou: conta como chamada que saiu; só o tipo
                return ProviderResult(self.provider_id, self.route, "failed", dispatched=True,
                                      diagnostic=f"falha do gerador local ({type(exc).__name__})")
        texto = g.get("texto") if isinstance(g, dict) else None
        if not isinstance(texto, str) or not texto.strip():
            return ProviderResult(self.provider_id, self.route, "invalid_output", duration_ms=t.ms,
                                  diagnostic="o gerador local não devolveu texto")
        modelo, segundos = g.get("modelo"), g.get("segundos")
        if not (isinstance(modelo, str) and modelo.strip()):
            modelo = identificacao(self._conferido) if self._conferido else "unknown"
        return ProviderResult(
            provider_id=self.provider_id, route=self.route, state="succeeded", text=texto, model=modelo,
            call_id="local-" + uuid.uuid4().hex[:12],
            duration_ms=int(segundos * 1000) if isinstance(segundos, (int, float)) and not isinstance(segundos, bool)
            else t.ms,
            usage={"tokens_entrada": _inteiro(g.get("tokens_entrada")), "tokens_saida": _inteiro(g.get("tokens_saida")),
                   "regime": "local", "custo_usd": None})
