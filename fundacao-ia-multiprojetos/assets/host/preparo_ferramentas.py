"""Ferramentas de texto do catálogo no preparo e em cada abertura (1.7.14, etapa F4a-2; DESENHO-CATALOGO-1.7.14-v2, §5).

Princípio: a ferramenta do catálogo está liberada a todo projeto; o projeto só escolhe (evento na trilha, `python -m
fundacao ferramentas escolher`). Esta peça leva a escolha até a sessão, sem ficha e sem assinatura, em dois momentos:

1. No preparo (`instalar-projeto`, com sudo; este módulo só roda ligado a ele, por `configurar`): toda ferramenta de
   TEXTO instalada do catálogo do kit desta cópia da skill (regime `texto`, instalação `instalada`, item liberado) é
   conferida e copiada para `<área>/ferramentas/<id>/`, de dono root, como um plugin de ficha em `<área>/plugins/`.
   - O pacote tem de bater com o `manifesto_do_pacote_sha256` do catálogo (a receita única do kit,
     `aberturas_plugins.sha256_do_manifesto`, sobre todos os arquivos menos o ORIGEM.json) e com o ORIGEM.json (os mesmos
     arquivos, bytes e SHA-256; sem arquivo a mais nem a menos). Ligação, vínculo físico, tipo especial e os tetos do
     plugin (500 arquivos, 1 MiB por arquivo, 16 MiB, 12 níveis) recusam.
   - O `SKILL.modelo.md` de cada skill vira `SKILL.md` na área (a cópia do kit não pode ter `SKILL.md`: CEN-11); a
     árvore resultante passa pelo mesmo validador do kit dos plugins de ficha (lista positiva, sem hook nem executável,
     `name` do plugin.json igual ao id). O ORIGEM.json não vai para a área.
   - O SHA-256 da árvore da área e o do pacote, com as skills (`<id>:<skill>`), entram no hashes.json, na chave
     `ferramentas_de_texto` (a chave `ferramentas` do hashes.json é a lista do `--tools` do Claude Code). Ela só existe
     quando há ferramenta instalada. Fora do laço `arvores` da conferência de abertura de propósito: ferramenta adulterada
     na área não trava o projeto, só deixa de ser carregada (item 2).
   - Ferramenta que não passa na conferência, ou cujo nome é o de um plugin da ficha deste projeto, não é instalada,
     e o preparo diz por quê (aviso). O preparo do projeto não para por causa dela.
2. A cada abertura (o lançador chama `ferramentas-da-sessao`, com o porteiro já de pé): pede ao porteiro
   `ferramentas efetivas --projeto <p>` (a identidade `sessao-<p>` é a do porteiro; a trilha é a prova, nunca o espelho
   `ferramentas-escolhidas.json`, nem dado que a sessão grave) e devolve, para cada escolha efetiva de regime `texto` e
   instalação `instalada`, o id e as skills, só se a área tem a ferramenta, o pacote do catálogo vigente é o que o preparo
   conferiu e a árvore da área ainda tem o SHA-256 do preparo. O lançador passa `--plugin-dir <área>/ferramentas/<id>` e,
   ao hook das skills, `FUNDACAO_SKILLS_FERRAMENTAS` (só estas). Qualquer falha (porteiro sem resposta, resposta fora da
   forma, hashes.json ilegível): nenhuma ferramenta e uma linha de aviso; o projeto abre do mesmo jeito.
   Sem ferramenta no hashes.json não há pedido ao porteiro. `largar` tira a ferramenta na abertura seguinte.

Não prende: o conteúdo é de terceiro e é texto que o modelo lê (o hash prova que é o examinado, não que é seguro); por isso
cada ferramenta tem condições de uso no catálogo e a escolha tem motivo. Só biblioteca padrão.
"""

from __future__ import annotations

import importlib
import json
import os
import re
import secrets
import shutil
import tempfile
from pathlib import Path

H = None  # o preparo_host (classe de erro, árvores conferidas, pastas de dono root): ligado por `configurar`
PASTA = "ferramentas"  # em <área>/
CHAVE = "ferramentas_de_texto"  # no hashes.json
ESQUEMA_ORIGEM = "fundacao.origem_de_copia/1"
ORIGEM = "ORIGEM.json"
PLUGIN_JSON = ".claude-plugin/plugin.json"
MODELO, SKILL_MD = "SKILL.modelo.md", "SKILL.md"
TETO_ORIGEM = 256 * 1024
PRAZO_S, SEM_VIDA_S, TENTATIVAS = 60.0, 20.0, 2  # o pedido ao porteiro (o primeiro paga a cópia do kit)
ID = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,18}[a-z0-9])?")  # o `catalogo.ID` do kit
SHA256 = re.compile(r"[0-9a-f]{64}")
SKILL_NOME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}:[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
CAMPOS_DO_REGISTRO = {"caminho", "sha256", "pacote_sha256", "skills"}


def erro(mensagem: str) -> Exception:
    return (H.EntradaInvalida if H is not None else ValueError)(mensagem)


def configurar(host) -> None:
    """Liga o módulo ao preparo_host (a classe de erro que o main dele trata e as leituras e cópias conferidas)."""
    global H
    H = host


def _linha(texto) -> str:
    """O texto numa linha só, sem controle (o lançador lê a saída por linha)."""
    return " ".join("".join(c if c.isprintable() else "?" for c in str(texto)).split())


def _sem_ligacao(destino: Path) -> None:
    """Tira o que está no caminho (pasta, arquivo ou ligação), sem seguir ligação."""
    if os.path.islink(destino) or not os.path.isdir(destino):
        os.unlink(destino)
    else:
        shutil.rmtree(destino)


# ------------------------------------------------------------------ o catálogo do kit e o pacote
def do_catalogo(skill) -> tuple[list[dict], list[str]]:
    """([{id, item, caminho, pacote_sha256}], avisos): as ferramentas de texto instaladas do catálogo do kit desta cópia
    da skill. Catálogo que não carrega: nenhuma, com o aviso (a conferência do kit já diz o resto)."""
    kit = H.modulos_do_kit(skill)
    base = kit.plugins.__name__.rsplit(".core.", 1)[0]
    try:
        cat = importlib.import_module(base + ".core.catalogo").carregar(kit.pasta / "dados" / "catalogo-ferramentas.json")
    except Exception as exc:  # noqa: BLE001 - catálogo ilegível ou adulterado: sem ferramenta, com o motivo
        return [], [f"o catálogo de ferramentas do kit não carregou ({type(exc).__name__}): nenhuma ferramenta de texto "
                    "foi instalada"]
    saida, vistos = [], set()
    for t in cat["ferramentas"]:
        if t["estado"] != "liberada" or t["id"] in vistos:
            continue
        for item in t["itens"]:
            c = item["copia"]
            if item["regime"] == "texto" and item["estado"] == "liberada" and item["instalacao"] == "instalada" and c:
                vistos.add(t["id"])
                saida.append({"id": t["id"], "item": item["id"], "caminho": c["caminho"],
                              "pacote_sha256": c["manifesto_do_pacote_sha256"]})
                break
    return saida, []


def _rel_na_area(rel: str) -> str:
    """O caminho do arquivo na área: o `SKILL.modelo.md` vira `SKILL.md`."""
    pai, _, nome = rel.rpartition("/")
    return (pai + "/" if pai else "") + SKILL_MD if nome == MODELO else rel


def _origem_conferida(origem: Path, manifesto: dict, tid: str) -> dict:
    """O ORIGEM.json da cópia contra o manifesto lido do disco: o mesmo esquema e id, os mesmos arquivos (todos menos o
    ORIGEM.json e o plugin.json), com os mesmos bytes e SHA-256. Devolve o documento."""
    try:
        doc = H._ler_json_seguro(origem / ORIGEM, TETO_ORIGEM)
    except (OSError, ValueError) as exc:
        raise erro(f"{ORIGEM} ilegível ({type(exc).__name__})") from None
    if not isinstance(doc, dict) or doc.get("schema_version") != ESQUEMA_ORIGEM or doc.get("id") != tid:
        raise erro(f"{ORIGEM} fora do esquema {ESQUEMA_ORIGEM} ou de outra ferramenta")
    listados = {}
    for a in doc.get("arquivos") if isinstance(doc.get("arquivos"), list) else []:
        rel = a.get("caminho") if isinstance(a, dict) else None
        if not H._rel_da_copia(rel) or rel in listados or rel in (ORIGEM, PLUGIN_JSON):
            raise erro(f"{ORIGEM} lista um caminho fora da forma, repetido ou reservado: {str(rel)[:80]!r}")
        listados[rel] = a
    esperados = set(manifesto) - {ORIGEM, PLUGIN_JSON}
    if not listados or set(listados) != esperados:
        diferentes = sorted(set(listados) ^ esperados)[:3]
        raise erro(f"os arquivos da cópia não são os do {ORIGEM} (diferem: {', '.join(diferentes)})")
    for rel, a in listados.items():
        m = manifesto[rel]
        if a.get("sha256") != m["sha256"] or type(a.get("bytes")) is not int or a["bytes"] != m["bytes"]:
            raise erro(f"{rel} difere do {ORIGEM} (bytes ou SHA-256)")
    return doc


def _copiar(origem: Path, manifesto: dict, destino: Path, raiz_dono: bool) -> None:
    """Copia cada arquivo do manifesto da origem (menos o ORIGEM.json) para `destino`, pelo nome da área, pela cópia
    única conferida (`copiar_conferindo`: o SHA-256 do manifesto de novo, sem seguir ligação)."""
    copia = H._carregar_script("copia_segura")
    H._pasta_area(destino, raiz_dono)
    for rel, m in sorted(manifesto.items()):
        if rel == ORIGEM:
            continue
        alvo = destino.joinpath(*_rel_na_area(rel).split("/"))
        H._pasta_area(alvo.parent, raiz_dono)
        copia.copiar_conferindo(origem.joinpath(*rel.split("/")), alvo, sha256_esperado=m["sha256"], modo=0o644,
                                dentro_de=origem)
        H._dono(alvo, raiz_dono)


def verificar(tid: str, origem: Path, pacote_esperado: str, skill) -> dict:
    """Confere uma cópia do kit e devolve o plano: {id, origem, manifesto (o da origem), manifesto_area, pacote_sha256,
    arvore_sha256, skills, skills_fora}. Qualquer problema: EntradaInvalida, com o motivo."""
    ap = H.modulos_do_kit(skill).plugins
    teto = ap.TETO_PLUGIN
    manifesto = H.manifesto_de_arvore(origem, pastas_ignoradas=(), sufixos_ignorados=(), teto=teto["arquivos"] + 1)
    if ORIGEM not in manifesto or PLUGIN_JSON not in manifesto:
        raise erro(f"a cópia não tem {ORIGEM} e {PLUGIN_JSON}")
    corpo = {rel: m for rel, m in manifesto.items() if rel != ORIGEM}
    if (len(corpo) > teto["arquivos"] or sum(m["bytes"] for m in corpo.values()) > teto["bytes"]
            or any(m["bytes"] > teto["bytes_arquivo"] for m in corpo.values())):
        raise erro("a cópia passa dos tetos de um plugin (arquivos, bytes ou bytes por arquivo)")
    pacote = H.sha256_do_plugin(corpo, skill)  # a receita única do kit, sobre tudo menos o ORIGEM.json
    if pacote != pacote_esperado:
        raise erro("o pacote difere do manifesto_do_pacote_sha256 do catálogo")
    _origem_conferida(origem, manifesto, tid)
    area = {}
    for rel, m in corpo.items():
        nome = _rel_na_area(rel)
        if nome in area:
            raise erro(f"{nome} existe duas vezes depois de trocar o {MODELO} por {SKILL_MD}")
        area[nome] = m
    temporario = Path(tempfile.mkdtemp(prefix="fundacao-ferramenta-"))
    try:  # a árvore como vai para a área, no validador dos plugins de ficha do kit (name == id, lista positiva)
        palco = temporario / tid
        _copiar(origem, manifesto, palco, False)
        res = ap.conferir_pasta_do_plugin(palco, tid)
        if res["erros"]:
            raise erro("o validador de plugins do kit recusou: " + "; ".join(
                f"{e.get('campo')}: {e.get('motivo')}" for e in res["erros"][:3]))
        lista = [{"caminho": r, "bytes": m["bytes"], "sha256": m["sha256"]} for r, m in sorted(area.items())]
        if (res["manifesto_sha256"] != ap.sha256_do_manifesto(lista)
                or sorted(a["caminho"] for a in res["arquivos"]) != sorted(area)):
            raise erro("a árvore preparada difere do manifesto conferido")
        arvore = H.sha256_manifesto(area)
        if H.sha256_arvore(palco, pastas_ignoradas=(), sufixos_ignorados=()) != arvore:
            raise erro("a árvore preparada difere do manifesto conferido (SHA-256 da árvore)")
    finally:
        shutil.rmtree(temporario, ignore_errors=True)
    return {"id": tid, "origem": origem, "manifesto": manifesto, "manifesto_area": area, "pacote_sha256": pacote,
            "arvore_sha256": arvore, "skills": H.skills_do_manifesto(tid, area),
            "skills_fora": H.skills_fora_do_guarda(tid, area)}


def planejar(skill, nomes_ocupados=()) -> tuple[list[dict], list[str]]:
    """(planos, avisos) das ferramentas de texto do catálogo do kit desta cópia da skill. Não grava nada (um temporário
    do sistema, apagado). A que não passa, ou que tem o nome de um plugin da ficha, fica de fora, com o aviso."""
    candidatas, avisos = do_catalogo(skill)
    kit = H.modulos_do_kit(skill)
    gravacao = H._carregar_script("gravacao_segura")
    planos = []
    for c in candidatas:
        tid = c["id"]
        if tid in nomes_ocupados:
            avisos.append(f"ferramenta {tid}: o nome é o de um plugin da ficha deste projeto (o plugin da ficha vale); a "
                          "ferramenta do catálogo não foi instalada aqui")
            continue
        try:
            if c["caminho"] != f"dados/ferramentas/{tid}" or gravacao.com_ligacao(kit.pasta, c["caminho"]):
                raise erro("a cópia está fora de dados/ferramentas/<id> ou passa por ligação")
            planos.append(verificar(tid, kit.pasta.joinpath(*c["caminho"].split("/")), c["pacote_sha256"], skill))
        except Exception as exc:  # noqa: BLE001 - ferramenta opcional: recusa a ela, com o motivo, sem parar o preparo
            avisos.append(f"ferramenta {tid}: não instalada ({_linha(exc)})")
            continue
        if planos[-1]["skills_fora"]:
            avisos.append(f"ferramenta {tid}: skill com nome que o guarda não lê, que não abre: "
                          + ", ".join(planos[-1]["skills_fora"]))
    return planos, avisos


def registro_dos_hashes(planos: list[dict], area) -> dict:
    """A chave `ferramentas_de_texto` do hashes.json: por id, onde a cópia fica na área, o SHA-256 da árvore (a conta do
    host), o do pacote (o do catálogo) e as skills."""
    return {p["id"]: {"caminho": (Path(area) / PASTA / p["id"]).as_posix(), "sha256": p["arvore_sha256"],
                      "pacote_sha256": p["pacote_sha256"], "skills": list(p["skills"])}
            for p in sorted(planos, key=lambda p: p["id"])}


def resumo(planos: list[dict]) -> list[dict]:
    return [{"id": p["id"], "arquivos": len(p["manifesto_area"]), "pacote_sha256": p["pacote_sha256"],
             "arvore_sha256": p["arvore_sha256"], "skills": p["skills"]} for p in planos]


def gravar(planos: list[dict], area, raiz_dono: bool) -> list[dict]:
    """Grava `<área>/ferramentas/<id>/`: o que já está igual fica ("igual"), o que difere é refeito, o que não é mais do
    catálogo sai. A árvore nova é montada num temporário ao lado, conferida contra o SHA-256 do plano e só então trocada
    de nome. Sem ferramenta e sem a pasta, nada é criado."""
    base = Path(area) / PASTA
    acoes = []
    if not planos and not os.path.lexists(base):
        return acoes
    H._pasta_area(base, raiz_dono)
    desejados = {p["id"] for p in planos}
    for nome in sorted(os.listdir(base)):
        if nome not in desejados:
            _sem_ligacao(base / nome)
            acoes.append({"item": f"ferramenta:{nome}", "caminho": (base / nome).as_posix(), "acao": "remover"})
    for p in planos:
        destino = base / p["id"]
        if os.path.lexists(destino):
            try:
                igual = H.sha256_arvore(destino, pastas_ignoradas=(), sufixos_ignorados=()) == p["arvore_sha256"]
            except (H.EntradaInvalida, OSError):
                igual = False
            if igual:
                acoes.append({"item": f"ferramenta:{p['id']}", "caminho": destino.as_posix(), "acao": "igual"})
                continue
            _sem_ligacao(destino)
        temporario = base / f".novo-{p['id']}-{secrets.token_hex(6)}"
        try:
            _copiar(p["origem"], p["manifesto"], temporario, raiz_dono)
            if H.sha256_arvore(temporario, pastas_ignoradas=(), sufixos_ignorados=()) != p["arvore_sha256"]:
                raise erro(f"ferramenta {p['id']}: a cópia gravada difere do manifesto conferido: nada foi trocado")
            os.rename(temporario, destino)
        except BaseException:
            shutil.rmtree(temporario, ignore_errors=True)
            raise
        acoes.append({"item": f"ferramenta:{p['id']}", "caminho": destino.as_posix(), "acao": "criar"})
    return acoes


# ------------------------------------------------------------------ a abertura
def _entrada_valida(tid: str, reg, area) -> bool:
    """Uma entrada de `ferramentas_de_texto` na forma que o preparo grava, para esta área."""
    return (isinstance(reg, dict) and set(reg) == CAMPOS_DO_REGISTRO
            and reg["caminho"] == (Path(area) / PASTA / tid).as_posix()
            and all(isinstance(reg[k], str) and SHA256.fullmatch(reg[k]) for k in ("sha256", "pacote_sha256"))
            and isinstance(reg["skills"], list)
            and all(isinstance(s, str) and SKILL_NOME.fullmatch(s) and s.startswith(tid + ":") for s in reg["skills"]))


def selecionar(registro, saida, projeto: str, area) -> tuple[list[dict], list[str]]:
    """([{id, caminho, skills}], avisos): das escolhas efetivas do projeto (`saida`, o JSON de `ferramentas efetivas`),
    as que o lançador pode carregar. Só regime `texto` com instalação `instalada` (os outros regimes e as não instaladas
    não têm o que carregar, sem aviso). Cada uma precisa: estar no `registro` do hashes.json (o preparo a conferiu);
    ter o pacote do catálogo vigente igual ao do preparo; e a árvore na área com o SHA-256 do preparo. Ordem por id."""
    if not isinstance(saida, dict) or saida.get("projeto") != projeto or not isinstance(saida.get("efetivas"), list):
        return [], ["a resposta do porteiro sobre as ferramentas do projeto veio fora da forma"]
    escolhidas, avisos = {}, []
    for e in saida["efetivas"]:
        if not isinstance(e, dict) or e.get("regime") != "texto" or e.get("instalacao") != "instalada":
            continue
        tid = e.get("id")
        if not (isinstance(tid, str) and ID.fullmatch(tid)):
            avisos.append("uma escolha efetiva veio com id fora da forma: ignorada")
            continue
        reg = registro.get(tid) if isinstance(registro, dict) else None
        if not _entrada_valida(tid, reg, area):
            avisos.append(f"ferramenta {tid}: escolhida, mas a área do projeto não tem a cópia conferida no preparo "
                          "(ou o registro dela está fora da forma): rode o preparo do projeto de novo")
        elif (e.get("caminho_da_copia") != f"dados/ferramentas/{tid}"
              or e.get("manifesto_do_pacote_sha256") != reg["pacote_sha256"]):
            avisos.append(f"ferramenta {tid}: o pacote do catálogo vigente não é o que o preparo conferiu: rode o preparo "
                          "do projeto de novo")
        else:
            try:
                atual = H.sha256_arvore(reg["caminho"], pastas_ignoradas=(), sufixos_ignorados=())
            except (H.EntradaInvalida, OSError) as exc:
                atual = f"(recusada: {exc})"
            if atual != reg["sha256"]:
                avisos.append(f"ferramenta {tid}: a cópia na área mudou desde o preparo; não foi carregada")
            else:
                escolhidas[tid] = {"id": tid, "caminho": reg["caminho"], "skills": list(reg["skills"])}
    return [escolhidas[t] for t in sorted(escolhidas)], avisos


def pedir_efetivas(fila, projeto: str, skill, pedir=None):
    """O JSON de `ferramentas efetivas --projeto <p>` pelo porteiro (cliente do kit desta cópia da skill). O pedido é
    leitura: repete uma vez se o porteiro diz que não rodou (a primeira vez paga a cópia conferida do kit). Falha:
    EntradaInvalida."""
    if pedir is None:
        kit = H.modulos_do_kit(skill)
        cliente = importlib.import_module(kit.plugins.__name__.rsplit(".core.", 1)[0] + ".porteiro_cliente")

        def pedir(argv):
            return cliente.pedir(fila, argv, prazo=PRAZO_S, sem_vida=SEM_VIDA_S)
        indisponivel = cliente.PorteiroIndisponivel
    else:
        indisponivel = Exception
    resposta = None
    for _ in range(TENTATIVAS):
        try:
            resposta = pedir(["ferramentas", "efetivas", "--projeto", projeto])
        except indisponivel as exc:
            raise erro(f"o porteiro não respondeu: {_linha(exc)}") from None
        if resposta.get("codigo") == 0 or "não rodou" not in str(resposta.get("stderr")):
            break
    if resposta.get("codigo") != 0 or resposta.get("truncado"):
        raise erro("o porteiro recusou o pedido das ferramentas do projeto: " + _linha(resposta.get("stderr"))[:200])
    try:
        return json.loads(resposta["stdout"])
    except (KeyError, TypeError, ValueError):
        raise erro("a resposta do porteiro não é JSON") from None


def da_sessao(raiz, projeto: str, area, fila, skill=None, pedir=None) -> list[str]:
    """As linhas que o lançador lê (`ferramentas-da-sessao`): `ferramenta<TAB><id><TAB><skills separadas por vírgula>` por
    ferramenta a carregar e `aviso: ...` por problema. Nunca levanta por causa da seleção: a falha é aviso, e a lista
    fica vazia. Sem `ferramentas_de_texto` no hashes.json, nada é pedido ao porteiro."""
    skill = skill if skill is not None else H.SKILL
    try:
        hashes = H._ler_json_seguro(Path(area) / "hashes.json", H.TETO_HASHES)
    except (OSError, ValueError) as exc:
        return [f"aviso: hashes.json da área ilegível ({type(exc).__name__}): nenhuma ferramenta do catálogo carregada"]
    if not isinstance(hashes, dict) or hashes.get("projeto") != projeto:
        return ["aviso: hashes.json da área não é deste projeto: nenhuma ferramenta do catálogo carregada"]
    registro = hashes.get(CHAVE)
    if registro is None or registro == {}:
        return []
    try:
        escolhidas, avisos = selecionar(registro, pedir_efetivas(fila, projeto, skill, pedir), projeto, area)
    except Exception as exc:  # noqa: BLE001 - a seleção nunca trava a abertura
        return [f"aviso: {_linha(exc)}; nenhuma ferramenta do catálogo foi carregada nesta sessão"]
    return [f"aviso: {_linha(a)}" for a in avisos] + [
        "ferramenta\t" + e["id"] + "\t" + ",".join(e["skills"]) for e in escolhidas]
