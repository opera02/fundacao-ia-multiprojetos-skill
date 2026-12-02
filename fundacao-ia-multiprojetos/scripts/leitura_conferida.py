#!/usr/bin/env python3
"""Cópia conferida de código com nome de segredo (1.7.12, leva C; DESENHO-LEITURA-LIBERADA, R3).

  python3 -I -B leitura_conferida.py liberar --pasta <raiz>/projects/<projeto> --arquivo <relativo> \
          --como <nome novo> --saida <raiz>/projects/<p>/outputs/[<pastas>/]leitura-conferida-<nome>.json

Quem roda é o titular, no terminal dele, no Ubuntu, com o usuário dele (nunca root), pela cópia root da skill. Rodar
é a decisão dele de liberar à sessão do projeto a leitura de UM arquivo de código que a regra por nome do perfil barra
(`*credentials*` ou `*secret*`). Sem rodar, nada muda: o perfil, o kit, o lançador e os outros scripts não mudam.

O que o comando faz, nesta ordem:
1. Recusa fora do POSIX com abertura por descritor de pasta (Windows: código 2, "só no Ubuntu") e como root.
2. Confere só pela forma: `--pasta` absoluta, `<algo>/projects/<id>`, sem `..` nem barra no fim (e, no disco, sem
   ligação: o caminho real é o dado); `--arquivo` relativo, com `/`, sem `.`, `..`, parte vazia, curinga, espaço,
   barra invertida, controle, parte terminada em ponto, `.git` ou 1ª parte protegida, até 16 níveis e 400
   caracteres; o nome casa `*credentials*` ou `*secret*` e o caminho não casa nenhuma outra regra (outro nome forte,
   nome fraco, exemplo ou pasta de segredo); extensão de código da lista `EXTENSOES`; `--como` um nome só, com a
   mesma extensão, diferente do original (sem caixa) e sem regra nenhuma; `--saida` só dentro de
   `<raiz>/projects/<p>/outputs/`, na mesma raiz de `--pasta`, com o nome `leitura-conferida-<x>.json` (nunca perfil,
   configuração nem arquivo de outra ferramenta). O `<p>` não precisa ser o projeto de `--pasta`: o relatório pode ir
   para o `outputs/` de outro projeto da raiz, e quem cola o comando confere (lote s-fecho; R2-ATUALIZADOR-3). Nada é
   gravado, nem o relatório, antes de tudo isso conferir.
3. Abre a pasta do projeto e desce pasta a pasta por descritor (`O_DIRECTORY|O_NOFOLLOW`); abre o arquivo com
   `O_NOFOLLOW|O_NONBLOCK` pelo descritor da pasta. Recusa ligação (na origem ou numa pasta acima), arquivo que não é
   comum (FIFO, pasta), vínculo físico e destino que já existe (arquivo, ligação ou pasta).
4. Lê tudo para a memória, até `TETO_BYTES` (o do `segredos.py`); acima dele ou binário (byte nulo no começo): não
   examina e não copia (código 1).
5. Confere ESSES bytes com `segredos.examinar_texto`, com o veredito do `segredos.py`. Qualquer indício: não copia,
   código 1; o relatório traz detector, linha, chave e força, nunca o valor.
6. Sem indício: grava OS MESMOS bytes com criação exclusiva (`O_CREAT|O_EXCL|O_NOFOLLOW`) pelo descritor da pasta,
   `fsync`, relê pelo próprio descritor e confere o SHA-256, e confere que o nome ainda é o arquivo gravado.
7. Uma linha na tela: `<arquivo>: SEM INDÍCIO (não é prova de que não há segredo), copiado como <copia>` ou
   `<arquivo>: NAO COPIADO (<motivo>)`; e o relatório
   (`fundacao.leitura_conferida/1`: projeto, arquivo, cópia, resultado, veredito, achados, SHA-256 e bytes só quando
   copiou, o aviso do `segredos.py`), sem conteúdo, gravado por temporário exclusivo e renomeação pelo descritor da
   pasta do relatório, aberta pasta a pasta a partir de `<raiz>/projects/<p>` (sem ligação no caminho). A renomeação
   só pode trocar um relatório anterior desta ferramenta (o nome tem o prefixo `leitura-conferida-`).

Códigos: 0 copiado; 1 indício, não examinado (binário, teto, ilegível) ou relatório não gravado; 2 recusado (uso, forma,
plataforma, root, ligação, vínculo físico, não comum, inexistente, destino que já existe). "Sem indício" não é prova de
que não há segredo (o `AVISO` do `segredos.py` vai no relatório). Carrega pelo caminho, ao lado deste arquivo, o
`segredos.py`, o `copia_segura.py` e o `regras_de_segredo.py`; só biblioteca padrão.
"""

from __future__ import annotations

import argparse
import errno
import hashlib
import importlib.util
import json
import os
import posixpath
import re
import stat
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

ESQUEMA = "fundacao.leitura_conferida/1"
LARGOS = ("*credentials*", "*secret*")  # os dois nomes fortes que esta ferramenta pode liberar; nenhum outro
EXTENSOES = (".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs", ".py", ".rb", ".go", ".rs", ".java", ".kt",
             ".cs", ".php")
PASTAS_PROTEGIDAS = ("data", ".claude", ".porteiro", ".git", "decisoes")  # as de core/aberturas_regras.py (o kit)
ID_PROJETO = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?")  # a de core/paths.validate_id (e sem "--")
RESERVADOS = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
PARTE = re.compile(r"[A-Za-z0-9@._+-]{1,128}")  # o "@" dos escopos do npm; o "." inicial de pastas como .tools
NOME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")
TETO_NIVEIS, TETO_CARACTERES = 16, 400
PREFIXO_TEMP = ".leitura-conferida-"
PREFIXO_SAIDA = "leitura-conferida-"  # o relatório só troca outro relatório desta ferramenta
O_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
O_CLOEXEC = getattr(os, "O_CLOEXEC", 0)
O_NONBLOCK = getattr(os, "O_NONBLOCK", 0)
O_DIRECTORY = getattr(os, "O_DIRECTORY", 0)


def _carregar(nome: str):
    """`<nome>.py` ao lado deste arquivo, pelo caminho (com `-I` a pasta do script não entra no `sys.path`)."""
    arquivo = Path(__file__).resolve().with_name(f"{nome}.py")
    spec = importlib.util.spec_from_file_location(f"_leitura_conferida_{nome}", arquivo)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


_SEG = _carregar("segredos")
_COPIA = _carregar("copia_segura")
_REGRAS = _carregar("regras_de_segredo")
TETO_BYTES = _SEG.TETO_BYTES


class Recusa(Exception):
    """Nada foi copiado. `codigo` 2: recusado; 1: não examinado ou com indício."""

    def __init__(self, motivo: str, codigo: int = 2):
        super().__init__(motivo)
        self.motivo, self.codigo = motivo, codigo


def _motivo(exc: OSError) -> str:
    return exc.strerror or str(exc)


def _tem_controle(texto: str) -> bool:
    return any(unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp") for c in texto)


def _caminho_absoluto(texto: str) -> bool:
    return (texto.startswith("/") and posixpath.normpath(texto) == texto and "\\" not in texto
            and not _tem_controle(texto))


def validar_pasta(texto: str) -> str:
    """O id do projeto de `--pasta` (`<algo>/projects/<id>`), só pela forma; senão, `Recusa`."""
    mae, ident = posixpath.split(texto)
    if (not _caminho_absoluto(texto) or posixpath.basename(mae) != "projects" or not ID_PROJETO.fullmatch(ident)
            or "--" in ident or ident in RESERVADOS):
        raise Recusa("--pasta: use o caminho absoluto da pasta do projeto, <raiz>/projects/<projeto>, sem '..' nem "
                     "barra no fim")
    return ident


def validar_arquivo(texto: str) -> list[str]:
    """As partes de `--arquivo`, dentro dos tetos (forma, nome largo, nenhuma outra regra, extensão); senão, `Recusa`."""
    partes = texto.split("/")
    if (_tem_controle(texto) or len(texto) > TETO_CARACTERES or not 1 <= len(partes) <= TETO_NIVEIS
            or any(p in (".", "..") or p.endswith(".") or not PARTE.fullmatch(p) for p in partes)):
        raise Recusa("--arquivo: caminho relativo à pasta do projeto, com '/', sem '..', '.', parte vazia, curinga, "
                     "espaço nem barra invertida, até 16 níveis e 400 caracteres")
    protegidas = {p.casefold() for p in PASTAS_PROTEGIDAS}
    if partes[0].casefold() in protegidas or any(p.casefold() == ".git" for p in partes):
        raise Recusa("--arquivo: fica numa pasta protegida (data, .claude, .porteiro, .git ou decisoes)")
    nome = partes[-1]
    if any(g not in _REGRAS.NOMES_FORTES for g in LARGOS):
        raise Recusa("a regra única de segredo mudou e esta ferramenta não confere com ela: nada foi feito")
    if _REGRAS.classificar(texto, fortes=LARGOS, fracos=(), exemplos=(), pastas=()) != "forte":
        if _REGRAS.classificar(texto) is None:
            raise Recusa(f"{nome}: o nome não é barrado pela regra de segredo: leia direto")
        raise Recusa(f"{nome}: fora desta ferramenta, que só libera nomes com credentials ou secret")
    outros = tuple(g for g in _REGRAS.NOMES_FORTES if g not in LARGOS)
    if _REGRAS.classificar(texto, fortes=outros) is not None:
        raise Recusa(f"{nome}: o caminho também casa outra regra de segredo (pasta de segredo, outro nome forte, "
                     "nome fraco ou exemplo): fora desta ferramenta")
    if posixpath.splitext(nome)[1] not in EXTENSOES:
        raise Recusa(f"{nome}: a extensão não é de código da lista ({' '.join(EXTENSOES)}): fora desta ferramenta")
    return partes


def validar_como(como: str, partes: list[str]) -> str:
    """`--como`: um nome só, na mesma pasta, mesma extensão, diferente do original e sem regra de segredo."""
    nome = partes[-1]
    extensao = posixpath.splitext(nome)[1]
    if (not NOME.fullmatch(como) or como.endswith(".") or posixpath.splitext(como)[1] != extensao
            or como.casefold() == nome.casefold() or como.split(".")[0].casefold() in RESERVADOS):
        raise Recusa(f"--como: um nome só, com letras, dígitos, '.', '_' ou '-', a mesma extensão ({extensao}) e "
                     "diferente do original")
    if _REGRAS.classificar("/".join([*partes[:-1], como])) is not None:
        raise Recusa("--como: o nome novo casa uma regra de segredo: escolha um nome neutro")
    return como


def validar_saida(texto: str, pasta: str) -> tuple[str, list[str], str]:
    """`--saida` (com `pasta` já validada): `<raiz>/projects/<p>/outputs/[<pastas>/]leitura-conferida-<x>.json`, na
    mesma raiz de `pasta`, nome neutro (lição de 26/11). Devolve a pasta do projeto do relatório, as pastas abaixo dela
    (`outputs`...) e o nome; senão, `Recusa`. Assim o relatório nunca cai num perfil (`.claude/settings.json`), numa
    configuração (`package.json`) nem num arquivo de outra ferramenta."""
    projetos = posixpath.dirname(pasta) + "/"
    partes = (texto[len(projetos):] if texto.startswith(projetos) else "").split("/")
    nome, protegidas = partes[-1], {p.casefold() for p in PASTAS_PROTEGIDAS}
    if (not _caminho_absoluto(texto) or not 3 <= len(partes) <= TETO_NIVEIS or not ID_PROJETO.fullmatch(partes[0])
            or "--" in partes[0] or partes[0] in RESERVADOS or partes[1] != "outputs"
            or any(p in (".", "..") or p.endswith(".") or not PARTE.fullmatch(p) or p.casefold() in protegidas
                   for p in partes[2:-1])
            or not NOME.fullmatch(nome) or not nome.startswith(PREFIXO_SAIDA) or not nome.endswith(".json")
            or _REGRAS.classificar(texto) is not None):
        raise Recusa(f"--saida: use <raiz>/projects/<projeto>/outputs/.../{PREFIXO_SAIDA}<nome>.json, na mesma raiz "
                     "de --pasta e com nome neutro: o relatório não vai para perfil, configuração nem outro arquivo")
    return projetos + partes[0], partes[1:-1], nome


def conferir_bytes(dados: bytes, nome: str) -> dict:
    """O veredito do `segredos.py` (`conferir_arquivo`) sobre ESTES bytes: binário, sem indício ou indício."""
    if b"\x00" in dados[:_SEG.AMOSTRA_BINARIO]:
        return {"veredito": "binario"}
    achados, exemplos, alem = _SEG.examinar_texto(dados.decode("utf-8", errors="replace"), nome)
    forcas = {a["forca"] for a in achados}
    veredito = "indicio-forte" if "forte" in forcas else "indicio-fraco" if achados else "sem-indicio"
    item = {"veredito": veredito, "achados": achados, "exemplos": exemplos}
    if alem:
        item["achados_alem_do_teto"] = alem
    return item


def _plataforma() -> None:
    if not _COPIA._POR_DESCRITOR:
        raise Recusa("só no Ubuntu, com o seu usuário: aqui não há abertura sem seguir ligação por pasta")
    if os.geteuid() == 0:
        raise Recusa("não rode como root (sudo): rode com o seu usuário")


def _pasta_sem_ligacao(caminho: str, rotulo: str) -> int:
    """Descritor da pasta `caminho`, que não pode ter ligação em parte nenhuma (o caminho real é o dado)."""
    if os.path.realpath(caminho) != caminho:
        raise Recusa(f"{rotulo}: há ligação no caminho da pasta")
    try:
        return os.open(caminho, os.O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC)
    except FileNotFoundError:
        raise Recusa(f"{rotulo}: a pasta não existe") from None
    except OSError as exc:
        raise Recusa(f"{rotulo}: a pasta não abriu sem seguir ligação ({_motivo(exc)})") from None


def _destino_livre(fd_pasta: int, nome: str) -> None:
    try:
        os.stat(nome, dir_fd=fd_pasta, follow_symlinks=False)
    except FileNotFoundError:
        return
    raise Recusa(f"{nome}: o destino já existe (arquivo, ligação ou pasta): apague-o antes ou escolha outro nome")


def _ler(fd_pasta: int, nome: str) -> bytes:
    """Os bytes do arquivo, aberto sem seguir ligação pelo descritor da pasta: comum, um nome só, até o teto."""
    try:
        fd = os.open(nome, os.O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC, dir_fd=fd_pasta)
    except FileNotFoundError:
        raise Recusa(f"{nome}: não existe") from None
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise Recusa(f"{nome}: é ligação, que não é seguida") from None
        raise Recusa(f"{nome}: não abriu sem seguir ligação ({_motivo(exc)})") from None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise Recusa(f"{nome}: não é arquivo comum")
        if st.st_nlink != 1:
            raise Recusa(f"{nome}: tem vínculo físico (mais de um nome): o conteúdo pode ser de um arquivo de fora")
        if st.st_size > TETO_BYTES:
            raise Recusa(f"{nome}: acima do teto de {TETO_BYTES} bytes: não examinado", 1)
        blocos, lidos = [], 0
        try:
            while bloco := os.read(fd, min(1 << 20, TETO_BYTES + 1 - lidos)):
                blocos.append(bloco)
                lidos += len(bloco)
                if lidos > TETO_BYTES:
                    raise Recusa(f"{nome}: acima do teto de {TETO_BYTES} bytes: não examinado", 1)
        except OSError as exc:
            raise Recusa(f"{nome}: ilegível ({_motivo(exc)})", 1) from None
        return b"".join(blocos)
    finally:
        os.close(fd)


def _gravar_copia(fd_pasta: int, como: str, dados: bytes, sha: str) -> None:
    """Grava `dados` em `como` com criação exclusiva pelo descritor da pasta e confere o que ficou no disco."""
    try:
        saida = os.open(como, os.O_RDWR | os.O_CREAT | os.O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0o644, dir_fd=fd_pasta)
    except FileExistsError:
        raise Recusa(f"{como}: o destino apareceu durante a conferência: nada foi gravado") from None
    except OSError as exc:
        raise Recusa(f"{como}: não deu para criar a cópia ({_motivo(exc)})", 1) from None
    try:
        gravado = os.fstat(saida)
        try:
            vista = memoryview(dados)
            while vista:
                vista = vista[os.write(saida, vista):]
            os.fsync(saida)
            os.lseek(saida, 0, os.SEEK_SET)
            relido = b"".join(iter(lambda: os.read(saida, 1 << 20), b""))
            depois = os.fstat(saida)
            no_nome = os.stat(como, dir_fd=fd_pasta, follow_symlinks=False)
        except OSError as exc:
            _apagar_se_for(fd_pasta, como, gravado)
            raise Recusa(f"{como}: a gravação falhou ({_motivo(exc)}): a cópia foi apagada", 1) from None
        except BaseException:  # Ctrl+C no meio: não fica um pedaço que trave o próximo `liberar` ("já existe")
            _apagar_se_for(fd_pasta, como, gravado)
            raise
        if (no_nome.st_dev, no_nome.st_ino) != (gravado.st_dev, gravado.st_ino):
            raise Recusa(f"{como}: o nome foi trocado logo depois da gravação: confira a pasta", 1)
        if (not stat.S_ISREG(depois.st_mode) or depois.st_nlink != 1
                or hashlib.sha256(relido).hexdigest() != sha):
            _apagar_se_for(fd_pasta, como, gravado)
            raise Recusa(f"{como}: a cópia gravada não confere com os bytes conferidos: foi apagada", 1)
    finally:
        os.close(saida)


def _apagar_se_for(fd_pasta: int, nome: str, nosso: os.stat_result) -> None:
    try:
        atual = os.stat(nome, dir_fd=fd_pasta, follow_symlinks=False)
        if (atual.st_dev, atual.st_ino) == (nosso.st_dev, nosso.st_ino):
            os.unlink(nome, dir_fd=fd_pasta)
    except OSError:
        pass


def liberar(pasta: str, partes: list[str], como: str) -> dict:
    """Confere e copia (já validados `pasta`, `partes` e `como`); devolve o resultado, com `codigo`."""
    fd_projeto = _pasta_sem_ligacao(pasta, "--pasta")
    try:
        fd_pasta = _COPIA.descer_pastas(fd_projeto, partes[:-1])
    except FileNotFoundError:
        raise Recusa(f"{partes[-1]}: uma pasta do caminho não existe") from None
    except OSError as exc:
        raise Recusa(f"{partes[-1]}: uma pasta do caminho é ligação ou não é pasta ({_motivo(exc)})") from None
    finally:
        os.close(fd_projeto)
    try:
        _destino_livre(fd_pasta, como)
        dados = _ler(fd_pasta, partes[-1])
        item = conferir_bytes(dados, partes[-1])
        if item["veredito"] == "binario":
            return {**item, "copiado": False, "codigo": 1, "motivo": "binário: não examinado"}
        if item["veredito"] != "sem-indicio":
            return {**item, "copiado": False, "codigo": 1,
                    "motivo": f"{item['veredito']}: veja o relatório (sem valores)"}
        sha = hashlib.sha256(dados).hexdigest()
        _gravar_copia(fd_pasta, como, dados, sha)
        return {**item, "copiado": True, "codigo": 0, "sha256": sha, "bytes": len(dados)}
    finally:
        os.close(fd_pasta)


def _abrir_pasta_da_saida(destino: tuple[str, list[str], str]) -> int:
    """Descritor da pasta do relatório: `<raiz>/projects/<p>` sem ligação e, dela, pasta a pasta (`O_NOFOLLOW`)."""
    pasta_projeto, abaixo, _nome = destino
    fd_projeto = _pasta_sem_ligacao(pasta_projeto, "--saida")
    try:
        return _COPIA.descer_pastas(fd_projeto, abaixo)
    except FileNotFoundError:
        raise Recusa("--saida: uma pasta do caminho do relatório não existe") from None
    except OSError as exc:
        raise Recusa(f"--saida: uma pasta do caminho do relatório é ligação ou não é pasta ({_motivo(exc)})") from None
    finally:
        os.close(fd_projeto)


def gravar_relatorio(destino: tuple[str, list[str], str], relatorio: dict) -> None:
    """Temporário exclusivo e renomeação pelo descritor da pasta do relatório (sem ligação no caminho)."""
    nome = destino[2]
    fd = _abrir_pasta_da_saida(destino)
    temp = f"{PREFIXO_TEMP}{os.urandom(6).hex()}.tmp"
    try:
        saida = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0o644, dir_fd=fd)
        try:
            vista = memoryview((json.dumps(relatorio, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
            while vista:
                vista = vista[os.write(saida, vista):]
            os.fsync(saida)
        except BaseException:
            os.close(saida)
            os.unlink(temp, dir_fd=fd)
            raise
        os.close(saida)
        try:
            os.rename(temp, nome, src_dir_fd=fd, dst_dir_fd=fd)  # troca ligação ou arquivo velho sem segui-los
        except BaseException:
            os.unlink(temp, dir_fd=fd)
            raise
    finally:
        os.close(fd)


def _pasta_da_saida_pronta(destino: tuple[str, list[str], str]) -> None:
    nome = destino[2]
    fd = _abrir_pasta_da_saida(destino)
    try:
        st = os.stat(nome, dir_fd=fd, follow_symlinks=False)
        if stat.S_ISDIR(st.st_mode):
            raise Recusa("--saida: já existe uma pasta com esse nome")
    except FileNotFoundError:
        pass
    finally:
        os.close(fd)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="leitura_conferida.py", allow_abbrev=False,
                                 description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="acao", required=True)
    lib = sub.add_parser("liberar", allow_abbrev=False, help="confere e copia os mesmos bytes para um nome neutro")
    lib.add_argument("--pasta", required=True, help="<raiz>/projects/<projeto>, absoluta")
    lib.add_argument("--arquivo", required=True, help="o arquivo de código, relativo à pasta do projeto")
    lib.add_argument("--como", required=True, help="o nome neutro da cópia, na mesma pasta")
    lib.add_argument("--saida", required=True,
                     help=f"o relatório JSON (sem conteúdo): <raiz>/projects/<p>/outputs/.../{PREFIXO_SAIDA}<x>.json")
    args = ap.parse_args(argv)
    exibido = ascii(posixpath.basename(args.arquivo))
    relatorio = {"schema_version": ESQUEMA}
    destino = None  # só depois de conferir --pasta, --arquivo, --como e --saida: antes disso, nada é gravado
    try:
        _plataforma()
        relatorio["projeto"] = validar_pasta(args.pasta)
        partes = validar_arquivo(args.arquivo)
        exibido = partes[-1]
        relatorio["arquivo"] = args.arquivo
        como = validar_como(args.como, partes)
        relatorio["copia"] = "/".join([*partes[:-1], como])
        conferido = validar_saida(args.saida, args.pasta)
        _pasta_da_saida_pronta(conferido)
        destino = conferido
        res = liberar(args.pasta, partes, como)
    except Recusa as r:
        res = {"copiado": False, "codigo": r.codigo, "motivo": r.motivo}
    except OSError as exc:  # erro do sistema fora das recusas previstas: nada a mais é tentado
        res = {"copiado": False, "codigo": 1, "motivo": f"erro do sistema ({type(exc).__name__}: {_motivo(exc)})"}
    codigo = res.pop("codigo")
    resultado = "copiado" if res["copiado"] else "recusado" if codigo == 2 else "nao-copiado"
    if res["copiado"]:
        print(f"{exibido}: SEM INDÍCIO (não é prova de que não há segredo), copiado como "  # lote s-pequenos
              f"{posixpath.basename(relatorio['copia'])}")
    else:
        print(f"{exibido}: NAO COPIADO ({res['motivo']})")
    if destino is not None:
        relatorio.update(resultado=resultado, **res, criado_em=datetime.now(timezone.utc).isoformat(),
                         aviso=_SEG.AVISO)
        try:
            gravar_relatorio(destino, relatorio)
        except (Recusa, OSError) as exc:
            motivo = exc.motivo if isinstance(exc, Recusa) else _motivo(exc)
            print(f"relatório não gravado ({motivo})", file=sys.stderr)
            codigo = max(codigo, 1)
    return codigo


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    raise SystemExit(main())
