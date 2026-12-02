"""Diagnóstico da montagem da raiz da fundação no Ubuntu (WSL2): disco caído ou montagens empilhadas (1.7.12, L6).

Com o disco USB da raiz caído (19 e 20/11/2026), a pasta `/mnt/<letra>` fica morta ("No such device") ou, com o disco
religado sem reiniciar o Ubuntu, com duas ou mais montagens empilhadas no mesmo ponto; a sessão abre quebrada (o sandbox
não consegue montar `/mnt/<letra>`) e o titular não sabe o que fazer. A abertura do lançador
(`preparo_host.conferir_abertura`) chama `diagnostico` logo depois de ler o hashes.json e, com problema, recusa com uma
mensagem só, que diz o que fazer, no lugar da lista de arquivos "mudados" que a queda causaria.

Só biblioteca padrão e só leitura: o `stat` da raiz e da pasta do projeto e o texto de `/proc/self/mountinfo`. Recusa
quando:
  (a) o `stat` da raiz dá qualquer erro (ENODEV, EIO, ENOTCONN, ESTALE, ENOENT...), ou o da pasta do projeto dá erro que
      não seja "não existe" (a pasta ausente num disco bom fica com a recusa de sempre da abertura, "ausente");
  (b) a raiz fica sob a pasta das montagens do Windows (`montagem`, padrão `/mnt/`) e o ponto de montagem dela (o mais
      longo do mountinfo que é prefixo da raiz) aparece em mais de uma linha (montagens empilhadas).
Fora de `montagem`, só (a). Sem `/proc/self/mountinfo` legível: aviso, sem recusa.

Não medido: o mountinfo do Ubuntu do titular em estado bom (espera-se uma linha só em `/mnt/<letra>`; o coordenador
confere depois de um `wsl --shutdown`), o erro exato do `stat` com o disco caído (por isso qualquer erro recusa) e a
montagem feita à mão pelo titular com opções (aí a pilha poderia ser normal). A sessão já aberta quando o disco cai não
passa por aqui: os hooks moram no disco e negam tudo.
"""

from __future__ import annotations

import errno
import os
import posixpath
import re

MOUNTINFO = "/proc/self/mountinfo"
TETO_MOUNTINFO = 4 * 1024 * 1024
MONTAGEM = "/mnt/"
_ESCAPE = re.compile(r"\\([0-7]{3})")


def ler_mountinfo(caminho: str = MOUNTINFO) -> str | None:
    """O texto do mountinfo (até 4 MiB), ou None quando não se lê (sem /proc, fora do Linux, maior que o teto)."""
    try:
        with open(caminho, "rb") as arquivo:
            dados = arquivo.read(TETO_MOUNTINFO + 1)
    except OSError:
        return None
    if len(dados) > TETO_MOUNTINFO:
        return None
    return dados.decode("utf-8", "surrogateescape")


def decodificar(campo: str) -> str:
    """O campo do mountinfo com os escapes do kernel desfeitos (`\\040` espaço, `\\011` tab, `\\012` quebra de linha,
    `\\134` barra invertida)."""
    return _ESCAPE.sub(lambda m: chr(int(m.group(1), 8)), campo)


def pontos_de_montagem(texto: str) -> list[str]:
    """O ponto de montagem (5º campo) de cada linha bem formada do mountinfo, decodificado. Linha sem o separador `-`
    depois dos seis campos fixos fica de fora. Separa só por `\\n` (o kernel escapa a quebra de linha do nome)."""
    pontos = []
    for linha in str(texto).split("\n"):
        campos = linha.split(" ")
        if len(campos) < 10 or "-" not in campos[6:]:
            continue
        pontos.append(decodificar(campos[4]))
    return pontos


def _sob(caminho: str, ponto: str) -> bool:
    return ponto == "/" or caminho == ponto or caminho.startswith(ponto.rstrip("/") + "/")


def montagens_de(texto: str, caminho: str) -> tuple[str | None, int]:
    """(o ponto de montagem mais longo que é prefixo de `caminho`, quantas linhas do mountinfo têm esse mesmo ponto).
    Sem nenhum: (None, 0)."""
    caminho = posixpath.normpath(str(caminho))
    pontos = [posixpath.normpath(p) for p in pontos_de_montagem(texto) if p.startswith("/")]
    candidatos = [p for p in pontos if _sob(caminho, p)]
    if not candidatos:
        return None, 0
    ponto = max(candidatos, key=len)
    return ponto, pontos.count(ponto)


def _limpo(texto) -> str:
    """Para a mensagem no terminal do titular: sem caractere de controle nem invisível."""
    return "".join(c if c.isprintable() else "?" for c in str(texto))[:200]


def _nome_do_erro(exc: OSError) -> str:
    return errno.errorcode.get(exc.errno or 0) or type(exc).__name__


def _letra(raiz: str, montagem: str) -> str | None:
    m = re.fullmatch(re.escape(montagem.rstrip("/")) + r"/([a-z])(?:/.*)?", raiz)
    return m.group(1).upper() + ":" if m else None


def mensagem(raiz: str, montagem: str, detalhe: str, projeto: str | None = None) -> str:
    """A recusa em linguagem de leigo: o que houve e os quatro passos."""
    letra = _letra(raiz, montagem)
    lancador = f"abrir-fundacao-{projeto}" if projeto else "o lançador do projeto (abrir-fundacao-<projeto>)"
    if letra is None and not _sob(raiz, montagem.rstrip("/") or "/"):
        return (f"A pasta da fundação não se lê agora ({_limpo(detalhe)}): a sessão não abre assim. Confira se a pasta "
                f"existe e se o disco dela está ligado; depois abra de novo com {lancador}.")
    disco = f"O disco da fundação ({letra})" if letra else "O disco da fundação"
    return (f"{disco} caiu ou foi religado sem reiniciar o Ubuntu ({_limpo(detalhe)}): a sessão não abre assim. Faça "
            "nesta ordem: 1) feche esta janela do Ubuntu; 2) no Windows, abra o PowerShell e rode: wsl --shutdown; "
            "3) ligue o disco de novo, de preferência direto numa porta USB do computador, sem hub; 4) abra o Ubuntu de "
            f"novo e rode {lancador}.")


def diagnostico(raiz, montagem: str = MONTAGEM, *, projeto: str | None = None, stat=os.stat, mountinfo: str | None = None,
                ler=ler_mountinfo) -> dict:
    """{ok, problema, aviso, ponto, montagens} da raiz (ver o módulo). `stat`, `mountinfo` e `ler` são trocáveis no
    teste; `mountinfo` dado dispensa a leitura."""
    texto_raiz = posixpath.normpath(os.fspath(raiz).replace(os.sep, "/"))
    montagem = str(montagem or MONTAGEM)
    saida = {"ok": True, "problema": None, "aviso": None, "ponto": None, "montagens": None}
    alvos = [("a pasta da raiz", os.fspath(raiz), False)]
    if projeto:
        alvos.append(("a pasta do projeto", os.path.join(os.fspath(raiz), "projects", projeto), True))
    for rotulo, caminho, ausente_ok in alvos:
        try:
            stat(caminho)
        except FileNotFoundError:
            if ausente_ok:
                continue
            return {**saida, "ok": False, "problema": mensagem(texto_raiz, montagem, f"{rotulo} deu ENOENT", projeto)}
        except OSError as exc:
            return {**saida, "ok": False,
                    "problema": mensagem(texto_raiz, montagem, f"{rotulo} deu {_nome_do_erro(exc)}", projeto)}
    if not _sob(texto_raiz, montagem.rstrip("/") or "/") or montagem.rstrip("/") in ("", "/"):
        return saida
    texto = mountinfo if mountinfo is not None else ler()
    if texto is None:
        return {**saida, "aviso": f"não li {MOUNTINFO}: a conferência das montagens empilhadas da raiz ficou de fora"}
    ponto, quantas = montagens_de(texto, texto_raiz)
    saida.update(ponto=ponto, montagens=quantas)
    if quantas > 1:
        return {**saida, "ok": False,
                "problema": mensagem(texto_raiz, montagem, f"{quantas} montagens empilhadas em {_limpo(ponto)}", projeto)}
    return saida
