"""A tentativa de cópia: o disco que some, a tentativa registrada e as sobras antigas (1.7.12; DESENHO-OPERACAO, O2 e O4).

Em 19 e 20/11/2026 o HD USB caiu no meio do `backup criar`: o titular viu "E_ARQUIVO, Errno 22" sem saber que o disco
tinha sumido, a trava ficou sem aviso, a pasta de preparo morta ficou fora da vista e o lembrete da cópia semanal não
sabia da tentativa. `registrada(raiz, destino, avisar)` embrulha o `criar` (cli_backup):
- no começo: grava `ultima_tentativa` em_andamento em registry/ultima-copia.json (só se já há registro válido: o formato
  exige `criada_em`), lista as sobras antigas de preparo na pasta das cópias (W_SOBRA_DE_COPIA_ANTERIOR, só nomes e
  datas: contar bytes percorreria um HD USB inteiro) e confere o destino (destino_disco.conferir, antes da trava);
- na falha (também KeyboardInterrupt): se a raiz ou a pasta acima do destino que existia no começo não respondem mais (a
  SONDA decide, não o número do erro), o OSError, o erro do banco ou o E_PROMOCAO viram DiscoSumiu (E_DISCO_SUMIU,
  mesmo código de saída 2, `from exc`, com `qual`, a unidade e a `sobra_do_preparo`); se os dois respondem, o erro segue
  como está. Grava a tentativa `falhou` com o código (lista fechada CODIGOS) e, se a trava deste processo ficou,
  W_TRAVA_DE_MANUTENCAO. Com a raiz fora, a gravação falha em silêncio: a frase do E_DISCO_SUMIU já diz o que fazer;
- no sucesso: `manutencao.registrar_copia` reescreve o registro e a tentativa some (fica só a posterior à cópia).
Só código vai ao registro, nunca texto livre nem caminho: o lembrete (assets/hooks/aviso_copia.py) mostra frase própria.
"""

from __future__ import annotations

import json
import os
import re
import socket
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from . import destino_disco, manutencao, publicacao
from .antivirus import AMEACA_REAL
from .comando_titular import _aspas_bash, _aspas_powershell
from .contracts import FundacaoError
from .db import utcnow

CAMPOS = frozenset({"iniciada_em", "estado", "terminada_em", "codigo"})
ESTADOS = ("em_andamento", "falhou")
CODIGOS = ("E_DISCO_SUMIU", "E_DESTINO_AUSENTE", "E_SEM_ESPACO", "E_ANTIVIRUS", "E_PROMOCAO", "E_ARQUIVO", "E_BANCO",
           "E_VALIDATION", "E_INTERROMPIDA", "E_OUTRO")
_CHAVES_DO_REGISTRO = ("schema_version", "rotulo", "criada_em", "verificada_em", "destino", "cifrada", "sem_cifra")
SOBRA = re.compile(r"\..+\.preparo-[0-9a-f]{8}\Z")  # preparo.criar_preparo: .<rótulo>.preparo-<8 hex>
LIMITE_SOBRAS = 20
# Lote s-pequenos (COPIA-1, R2-HOOKS-1): a frase E_ANTIVIRUS leva ao C9 com o aviso canônico (core/antivirus.py) e o
# padrão; o hook do lembrete (assets/hooks/aviso_copia.py) traz os dois trechos iguais (teste de contrato).
SEM_O_ARQUIVO = "O padrão é seguir sem o arquivo. Excluir uma pasta da verificação do antivírus pede a mesma certeza."
FRASES = {"E_DISCO_SUMIU": "parou porque um disco deixou de responder: religue os dois discos direto no computador, nunca "
                           "no mesmo hub sem fonte própria, confira a trava de manutenção e só então repita",
          "E_DESTINO_AUSENTE": "não começou: o disco das cópias não estava ligado",
          "E_SEM_ESPACO": "não começou: falta espaço no disco das cópias",
          "E_ANTIVIRUS": ("parou porque o antivírus bloqueou a leitura de arquivos. " + AMEACA_REAL + " "
                          + SEM_O_ARQUIVO + " Veja 'Cópia e antivírus' (fluxo C9) antes de repetir"),
          "E_PROMOCAO": "não conseguiu pôr a cópia no lugar final (o Windows recusou a troca de nome)",
          "E_INTERROMPIDA": "foi interrompida antes do fim"}


class DiscoSumiu(FundacaoError):
    """A raiz ou o disco das cópias deixou de responder no meio do `backup criar`: nada foi promovido."""

    code = "E_DISCO_SUMIU"


def _responde(pasta) -> bool:
    """A sonda (injetável nos testes): a pasta ainda existe e se deixa listar (a primeira entrada basta)."""
    try:
        if not os.path.isdir(pasta):
            return False
        with os.scandir(pasta) as entradas:
            next(entradas, None)
        return True
    except OSError:
        return False


def tentativa_valida(t) -> bool:
    """A forma exata de `ultima_tentativa` (veja CAMPOS, ESTADOS e CODIGOS); qualquer outra coisa não vale."""
    if not isinstance(t, dict) or set(t) != CAMPOS or manutencao._data(t["iniciada_em"]) is None:
        return False
    if t["estado"] == "em_andamento":
        return t["terminada_em"] is None and t["codigo"] is None
    return (t["estado"] == "falhou" and isinstance(t["codigo"], str) and t["codigo"] in CODIGOS
            and manutencao._data(t["terminada_em"]) is not None)


def aviso_da_tentativa(t: dict) -> str:
    """A frase fixa de uma tentativa válida, pelo estado e pelo código (nenhum texto do registro entra)."""
    quando = manutencao._data(t["iniciada_em"]).strftime("%d/%m/%Y %H:%M UTC")
    if t["estado"] == "em_andamento":
        return (f"a última tentativa de cópia ({quando}) não terminou: o processo pode ter caído no meio (energia, "
                "disco); confira a trava de manutenção e a pasta das cópias antes de repetir")
    frase = FRASES.get(t["codigo"], f"falhou (código {t['codigo']}): veja a saída dela")
    return f"a última tentativa de cópia ({quando}) {frase}"


def _anotar(raiz: Path, tentativa: dict) -> bool:
    """Grava `ultima_tentativa` no registro válido que já existe (temporário e troca atômica, em LF); falha em silêncio."""
    try:
        registro = manutencao.ler_ultima_copia(raiz)
        if not isinstance(registro, dict) or "ilegivel" in registro:
            return False
        novo = {**{k: registro[k] for k in _CHAVES_DO_REGISTRO if k in registro}, "ultima_tentativa": tentativa}
        arquivo = manutencao._sem_ligacao(Path(raiz) / manutencao.ULTIMA_COPIA)
        publicacao.publicar(arquivo, (json.dumps(novo, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        return True
    except (OSError, FundacaoError):
        return False


def codigo_da_falha(exc: BaseException) -> str:
    if isinstance(exc, (KeyboardInterrupt, SystemExit)):
        return "E_INTERROMPIDA"
    if isinstance(exc, FundacaoError):
        return exc.code if exc.code in CODIGOS else "E_OUTRO"
    if isinstance(exc, sqlite3.DatabaseError):
        return "E_BANCO"
    return "E_ARQUIVO" if isinstance(exc, (OSError, json.JSONDecodeError)) else "E_OUTRO"


def _comando(raiz: Path, *acao: str) -> str:
    aspas, python = (_aspas_powershell, "python") if os.name == "nt" else (_aspas_bash, "python3")
    return f"{python} -m fundacao --raiz {aspas(str(raiz))} " + " ".join(acao)


def _mensagem(qual: str, raiz: Path, ponto: Path | None) -> str:
    conferir = f"confira a trava de manutenção ({_comando(raiz, 'manutencao', 'situacao')})"
    if qual == "destino":
        u = destino_disco.unidade(ponto)
        return (f"A cópia parou porque o disco das cópias ({u}) deixou de responder no meio do trabalho. Nada foi trocado: "
                "a última cópia boa continua valendo. Não tente de novo ainda. 1) Tire o disco das cópias do hub e ligue-o "
                "direto numa porta do computador. 2) Se a cópia deixou nele uma pasta escondida (nome começado por ponto, "
                "com 'preparo'), ela não é apagada sozinha: quem apaga é você, pela Lixeira, depois de conferir. 3) Se "
                f"a trava ficou, {conferir}.")
    u = destino_disco.unidade(raiz) + (f" e o das cópias, {destino_disco.unidade(ponto)}" if qual == "ambos" else "")
    return (f"A cópia parou porque o disco da fundação ({u}) deixou de responder no meio do trabalho. Nada foi trocado: a "
            "última cópia boa continua valendo. Não tente de novo ainda. 1) Feche as sessões do Claude e do Ubuntu. "
            "2) Deixe cada disco ligado direto numa porta do computador, nunca no mesmo hub sem fonte própria, e espere o "
            f"Windows mostrá-lo normal. 3) Abra uma sessão e peça: {conferir}.")


def disco_sumiu(exc: BaseException, raiz: Path, ponto: Path | None) -> DiscoSumiu | None:
    """O DiscoSumiu que troca `exc` quando a raiz ou o `ponto` do destino não respondem mais; None: o erro segue."""
    if not (isinstance(exc, (OSError, sqlite3.DatabaseError))
            or (isinstance(exc, FundacaoError) and exc.code == "E_PROMOCAO")):
        return None
    origem_ok, destino_ok = _responde(raiz), ponto is None or _responde(ponto)
    if origem_ok and destino_ok:
        return None
    qual = "destino" if origem_ok else "origem" if destino_ok else "ambos"
    sobra = getattr(exc, "sobra_do_preparo", None) or (getattr(exc, "details", None) or {}).get("sobra_do_preparo")
    return DiscoSumiu(_mensagem(qual, Path(raiz), ponto), qual=qual,
                      unidade=destino_disco.unidade(ponto if qual == "destino" else raiz), erro=type(exc).__name__,
                      **({"sobra_do_preparo": sobra} if sobra else {}))


def sobras(pasta) -> list[dict]:
    """As pastas de preparo de cópia ou restauração que não terminaram em `pasta`, só nome e data (até LIMITE_SOBRAS)."""
    achadas = []
    try:
        with os.scandir(pasta) as entradas:
            for e in entradas:
                if SOBRA.match(e.name):
                    try:
                        data = datetime.fromtimestamp(e.stat(follow_symlinks=False).st_mtime, timezone.utc)
                    except (OSError, ValueError, OverflowError):
                        data = None
                    achadas.append({"nome": e.name, "modificada_em": data and data.strftime("%Y-%m-%dT%H:%M:%SZ")})
    except OSError:
        return []
    return sorted(achadas, key=lambda s: s["nome"])[:LIMITE_SOBRAS]


def aviso_das_sobras(pasta, lista: list[dict]) -> str:
    nomes = ", ".join(s["nome"] for s in lista)
    return (f"{len(lista)} pasta(s) de preparo de uma cópia ou restauração que não terminou, em {pasta}: {nomes}. A cópia "
            "nova não as usa nem as apaga (podem ter a fundação inteira em claro); apagar é do titular, pela Lixeira, "
            "depois de conferir")


def sobras_da_ultima(res: dict) -> str | None:
    """`backup situacao`: as sobras na pasta das cópias da última cópia, em `res["sobras_de_copia_anterior"]`."""
    destino = (res.get("ultima_copia") or {}).get("destino")
    if not isinstance(destino, str) or not destino or "\0" in destino:
        return None
    pasta = Path(destino).parent
    res["sobras_de_copia_anterior"] = lista = sobras(pasta)
    return aviso_das_sobras(pasta, lista) if lista else None


def _avisar_trava(raiz: Path, avisar) -> None:
    try:
        trava = manutencao.ler(raiz)
    except (OSError, FundacaoError):
        return
    if isinstance(trava, dict) and trava.get("pid") == os.getpid() and trava.get("host") == socket.gethostname():
        avisar("W_TRAVA_DE_MANUTENCAO", "a cópia falhou e a trava de manutenção (state/manutencao.json) ficou: as sessões "
               "do Ubuntu não abrem enquanto ela existir. Para conferir se ela é velha: "
               + _comando(raiz, "manutencao", "situacao"))


@contextmanager
def registrada(raiz, destino, avisar):
    """Embrulha o `backup criar` (veja o módulo); entrega a lista de textos dos avisos do começo (já escritos)."""
    raiz, destino, iniciada = Path(raiz), Path(destino), utcnow()
    _anotar(raiz, {"iniciada_em": iniciada, "estado": "em_andamento", "terminada_em": None, "codigo": None})
    # A pasta de cima que respondia no começo (a sonda a confere na falha): não o destino, que a promoção apaga se vazio.
    ponto = destino_disco.ponto_existente(destino.parent)
    try:  # as sobras antes da conferência: com E_SEM_ESPACO, elas podem ser o que ocupa o disco
        lista = sobras(destino.parent)
        avisos = [("W_SOBRA_DE_COPIA_ANTERIOR", aviso_das_sobras(destino.parent, lista))] if lista else []
        for codigo, texto in avisos:
            avisar(codigo, texto)
        do_destino = destino_disco.conferir(raiz, destino, manutencao.ler_ultima_copia(raiz))
        for codigo, texto in do_destino:
            avisar(codigo, texto)
        yield [texto for _, texto in avisos + do_destino]
    except BaseException as exc:
        trocado = disco_sumiu(exc, raiz, ponto)
        _anotar(raiz, {"iniciada_em": iniciada, "estado": "falhou", "terminada_em": utcnow(),
                       "codigo": codigo_da_falha(trocado or exc)})
        _avisar_trava(raiz, avisar)
        if trocado is not None:
            raise trocado from exc
        raise
