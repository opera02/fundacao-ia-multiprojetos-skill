"""1.7.13, subagentes: o motor de linhas do `instrucoes_aninhadas.py` (parte 2 do desenho; testes B01 a B30).

Com `linhas` maior que 1, no Linux, linhas ajudantes adiantam o `lstat` das entradas e a listagem das pastas, e a
principal anda a árvore na mesma ordem de hoje e decide tudo ela mesma: o resultado é o de `linhas=1`. Numa pasta que
muda durante a varredura vale o contrato P (JULGAMENTO-V3, D3): cada fato registrado foi observado, no caminho que ele
cita, durante a varredura; a leitura abre cada componente por descritor, recusa uma ligação ainda não aberta e fica
presa à pasta já aberta (B10); a entrada que some é pulada calada. Trocar a pasta por uma ligação ainda pode mudar os
nomes listados, mas B10 prova que não muda para fora o inode lido.

Os testes que chamam `listar` ou `percorrer` com `linhas` maior que 1 são do Linux (no Windows nenhuma linha nasce). Os
que montam o motor `_Adiantador` direto, com dublê (B19, B20, B22, B27 e B28), rodam nos dois sistemas; o B23 é só do
Windows. Pastas descartáveis; nada é executado. Todo teste com espera tem prazo próprio de 10 s.

Marcas: B25 tem sete casos, de (a) a (g): a ordem que o exame novo da principal garante é provada em (b) e (g); em
(f) quem barra a troca é a regra de que a listagem adiantada só serve para a mesma pasta. Os limites de B01 (30 s) e
de B26 (0,7) foram conferidos com medidas (08/12/2026: de 3,9 a 5,8 s e de 0,14 a 0,15): são folga contra a máquina
ocupada, não meta de velocidade.
"""

from __future__ import annotations

import collections
import contextlib
import hashlib
import heapq
import importlib.util
import io
import json
import os
import random
import shutil
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from apoio import SCRIPTS
from test_instrucoes_aninhadas_1712 import scandir_com_falhas
from test_instrucoes_aninhadas_1713 import PODE_LIGAR

_spec = importlib.util.spec_from_file_location("_instrucoes_aninhadas_1713_linhas", SCRIPTS / "instrucoes_aninhadas.py")
MOD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(MOD)

# 3.1: as contas e as frases do motivo do pulo, iguais em todos os testes do mesmo tipo.
LINUX = os.name == "posix" and sys.platform.startswith("linux")
WINDOWS = sys.platform == "win32"
MOTIVO_LINUX = "só no Linux: a regra de ligação do projeto, as linhas e a leitura por descritor são do Ubuntu"
MOTIVO_WINDOWS = "só no Windows: aqui o Windows não confere ligação nem cria linha"
SEM_LIGACAO_AQUI = "pulado: o sistema não deixa criar link simbólico aqui (no Windows, sem o modo de desenvolvedor)"

PRAZO = 10               # segundos: o prazo próprio de todo teste com espera (3.1)
LIMITE_B01 = 30          # segundos; medido em 08/12/2026: de 3,9 a 5,8 s (N5)
LIMITE_B26 = 0.7         # fração do tempo de `linhas=1`; medido em 08/12/2026: de 0,14 a 0,15 (N5)
NOME_DA_LINHA = "aninhadas-adiante"
CONTADORES = ("exames_das_ajudantes", "listagens_das_ajudantes", "exames_pela_principal", "listagens_pela_principal")
AGENTE_MD = "---\nname: {}\ndescription: ensaio\ntools: Read\n---\ncorpo\n"
SKILL_MD = "---\nname: {}\ndescription: ensaio\n---\ncorpo\n"

_TRAVA = threading.Lock()


def sha(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


class EntradaLenta:
    """Dublê de `os.DirEntry` (3.1, N1): delega ao `DirEntry` de verdade, conta cada `stat` por caminho e dorme `atraso`
    segundos nele. `falha(nome, n)` devolve a exceção do n-ésimo `stat` daquele caminho (ou None); `antes(entrada)` roda
    antes do `stat`; `registro` guarda (caminho, nome da linha) de cada `stat`. O tipo vem do `readdir` de verdade."""

    def __init__(self, real, contagem, atraso=0.0, *, falha=None, antes=None, registro=None):
        self._real, self._contagem, self._atraso = real, contagem, atraso
        self._falha, self._antes, self._registro = falha, antes, registro
        self.name, self.path = real.name, real.path
        self.chamadas = 0

    def stat(self, *, follow_symlinks=True):
        with _TRAVA:
            self.chamadas += 1
            self._contagem[self.path] += 1
            n = self._contagem[self.path]
            if self._registro is not None:
                self._registro.append((self.path, threading.current_thread().name))
        if self._antes is not None:
            self._antes(self)
        if self._atraso:
            time.sleep(self._atraso)
        if self._falha is not None:
            exc = self._falha(self.name, n)
            if exc is not None:
                raise exc
        return self._real.stat(follow_symlinks=follow_symlinks)

    def is_symlink(self):
        return self._real.is_symlink()

    def is_dir(self, *, follow_symlinks=True):
        return self._real.is_dir(follow_symlinks=follow_symlinks)

    def is_file(self, *, follow_symlinks=True):
        return self._real.is_file(follow_symlinks=follow_symlinks)

    def inode(self):
        return self._real.inode()


def scandir_lento(contagem, atraso=0.0, *, falha=None, antes=None, registro=None, pasta_ruim=None):
    """Troca o `os.scandir` por um que embrulha cada entrada em `EntradaLenta` (as pastas continuam as de verdade).
    `pasta_ruim`: nome da pasta cujo `scandir` falha com EIO."""
    real = os.scandir

    @contextlib.contextmanager
    def falso(pasta):
        if pasta_ruim is not None and os.fspath(pasta).endswith("/" + pasta_ruim):
            raise OSError(5, "Input/output error")
        with real(pasta) as it:
            yield iter([EntradaLenta(e, contagem, atraso, falha=falha, antes=antes, registro=registro) for e in it])

    return mock.patch.object(os, "scandir", falso)


def espiar_lstat(registro, falhas=None):
    """Espia o `os.lstat`: cada chamada vira ("lstat", caminho, linha) no registro; `falhas` {nome: exceção} faz o
    `lstat` do caminho com esse nome falhar."""
    real = os.lstat

    def falso(p, *a, **k):
        caminho = os.fspath(p)
        registro.append(("lstat", caminho, threading.current_thread()))
        if falhas and os.path.basename(caminho) in falhas:
            raise falhas[os.path.basename(caminho)]
        return real(p, *a, **k)

    return mock.patch.object(os, "lstat", falso)


def linhas_vivas() -> list:
    return [t for t in threading.enumerate() if t.name == NOME_DA_LINHA and t.is_alive()]


def esperar(condicao, prazo=PRAZO) -> bool:
    fim = time.monotonic() + prazo
    while time.monotonic() < fim:
        if condicao():
            return True
        time.sleep(0.001)
    return False


def exame_feito(motor, partes) -> bool:
    """O exame adiantado da entrada já saiu (`pronto` ou `refazer`)? Lê o estado do motor sob a trava dele."""
    with motor.cv:
        s = motor.exames.get(partes)
        return s is not None and s[0] in ("pronto", "refazer")


class EmMaosQueFalha:
    """Dublê da lista `em_maos` de uma ajudante (B30, R3A-1): delega à lista de verdade, mas o primeiro `append` de
    todas as ajudantes juntas (`falhou`, mexida sob a trava do motor) levanta MemoryError, como a falta de memória."""

    def __init__(self, real, falhou):
        self._real, self._falhou = real, falhou

    def append(self, item):
        if not self._falhou:
            self._falhou.append(item)
            raise MemoryError("sem memória no append de em_maos")
        self._real.append(item)

    def remove(self, item):
        self._real.remove(item)


def motor_de_teste(*, atraso=0.0, antes_de_andar=None, resposta=None, antes_de_listar=None, depois_de_lista=None,
                   depois_de_publicar=None, publicar=None, amostrar=False, em_maos=None):
    """Uma subclasse de `_Adiantador` (posta no lugar dele por `mock.patch.object(MOD, "_Adiantador", classe)`) com os
    ganchos dos testes. Devolve (classe, instâncias criadas). `resposta(motor, partes, e, r)` troca o que `andar`
    devolve; `depois_de_lista(motor, partes, e, r)` troca o que `lista` devolve; `publicar(motor, tipo, k, resposta,
    e)` roda no lugar de `_publicar` (devolve True se tratou a publicação). `amostrar` guarda o maior `guardados`
    visto em cada `andar` e em cada `lista` (B13, B21). `em_maos(motor, onde, lista)` devolve a lista `em_maos` que
    `_examinar` e `_pegar_listagem` recebem (`onde` é o nome do método; B30)."""
    instancias = []

    class Dubla(MOD._Adiantador):
        def __init__(self, *a, **k):
            self.maior_guardado = 0
            self.chamadas_de_andar = 0
            super().__init__(*a, **k)
            instancias.append(self)

        def _ver(self):
            if amostrar:
                with self.cv:
                    self.maior_guardado = max(self.maior_guardado, self.guardados)

        def andar(self, partes, e):
            self.chamadas_de_andar += 1
            if atraso:
                time.sleep(atraso)
            if antes_de_andar is not None:
                antes_de_andar(self, partes, e)
            self._ver()
            r = super().andar(partes, e)
            self._ver()
            if resposta is not None:
                r = resposta(self, partes, e, r)
            return r

        def lista(self, partes, e):
            self._ver()
            r = super().lista(partes, e)
            self._ver()
            if depois_de_lista is not None:
                r = depois_de_lista(self, partes, e, r)
            return r

        def _listar(self, chave, *a, **k):
            if antes_de_listar is not None:
                antes_de_listar(self, chave)
            return super()._listar(chave, *a, **k)

        def _examinar(self, pegos, lista):
            if em_maos is not None:
                lista = em_maos(self, "_examinar", lista)
            return super()._examinar(pegos, lista)

        def _pegar_listagem(self, chave, pedido, lista):
            if em_maos is not None:
                lista = em_maos(self, "_pegar_listagem", lista)
            return super()._pegar_listagem(chave, pedido, lista)

        def _publicar(self, tipo, k, resposta_, e):
            if publicar is not None and publicar(self, tipo, k, resposta_, e):
                return None
            r = super()._publicar(tipo, k, resposta_, e)
            if depois_de_publicar is not None:
                depois_de_publicar(self, tipo, k)
            return r

    return Dubla, instancias


class BaseLinhas(unittest.TestCase):
    """`<tmp>/projects/p` é o projeto (`self.raiz`); `<tmp>/fora` é uma pasta de fora dele."""

    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="linhas-1713-")).resolve()
        self.addCleanup(shutil.rmtree, self.base, ignore_errors=True)
        self.raiz = self.base / "projects" / "p"
        self.fora = self.base / "fora"
        self.raiz.mkdir(parents=True)
        self.fora.mkdir()

    def criar(self, rel: str, texto: str = "x", raiz: Path | None = None) -> Path:
        p = (raiz or self.raiz) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texto, encoding="utf-8")
        return p

    def ligar(self, rel: str, alvo, pasta: bool = False, raiz: Path | None = None) -> None:
        p = (raiz or self.raiz) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(alvo, p, target_is_directory=pasta)

    def listar(self, **kw) -> dict:
        return MOD.listar(self.raiz, **kw)

    def caminhos(self, res: dict, tipo: str) -> list:
        return [i["caminho"] for i in res["itens"][tipo]]

    def igual(self, a: dict, b: dict, rotulo: str = "") -> None:
        """O resultado igual ao de `linhas=1`, com `json.dumps(sort_keys=True)`."""
        if json.dumps(a, sort_keys=True) != json.dumps(b, sort_keys=True):
            chaves = sorted(k for k in set(a) | set(b)
                            if json.dumps(a.get(k), sort_keys=True) != json.dumps(b.get(k), sort_keys=True))
            dif = [(a.get(k), b.get(k)) for k in chaves][:1]
            self.fail(f"{rotulo}: resultado diferente do de linhas=1 nas chaves {chaves}: {dif!r:.700}")

    def rodar(self, fn, prazo=PRAZO):
        """Roda `fn` numa linha à parte com prazo: espera sem fim vira falha, não trava a suíte."""
        saida = {}

        def alvo():
            try:
                saida["valor"] = fn()
            except BaseException as exc:      # a interrupção do B17 também volta para o teste
                saida["erro"] = exc

        t = threading.Thread(target=alvo, name="teste-linhas", daemon=True)
        t.start()
        t.join(prazo)
        if t.is_alive():
            self.fail(f"não terminou em {prazo} s (espera sem fim?)")
        if "erro" in saida:
            raise saida["erro"]
        return saida["valor"]

    def com_motor(self, classe):
        return mock.patch.object(MOD, "_Adiantador", classe)


def arvore_sorteada(raiz: Path, fora: Path, semente: int) -> None:
    """Árvore sorteada com semente fixa, de até 400 entradas: pastas, arquivos comuns, instruções, skills e agentes,
    `node_modules`, `venv`, `.venv`, `.git` da raiz e aninhada e ligações das duas famílias (a de nome `node_modules`
    fora das pastas de ambiente e a de dentro delas), as aceitas e as recusadas."""
    rnd = random.Random(semente)
    fora.mkdir(parents=True, exist_ok=True)
    (fora / "CLAUDE.md").write_text("de fora", encoding="utf-8")
    (fora / "sub").mkdir(exist_ok=True)
    (fora / "sub" / "x.md").write_text("de fora", encoding="utf-8")
    contados = 0

    def novo(rel: str, texto: str = "x") -> None:
        nonlocal contados
        p = raiz / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texto, encoding="utf-8")
        contados += 1

    def ligar(rel: str, alvo, pasta: bool = False) -> None:
        p = raiz / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(alvo, p, target_is_directory=pasta)

    raiz.mkdir(parents=True, exist_ok=True)
    novo("CLAUDE.md", f"raiz {semente}")
    novo(".git/HEAD")
    novo("sub/.git/HEAD")
    novo("node_modules/p0/CLAUDE.md", f"p0 {semente}")
    novo("node_modules/p0/index.js")
    novo("node_modules/p1/.claude/agents/z.md", AGENTE_MD.format(f"z{semente}"))
    novo("node_modules/a/lib/x.js")
    novo("venv/lib/python3/site-packages/q/m.py")
    novo(".venv/pyvenv.cfg")
    ligar("node_modules/a/lib64", "lib", True)                   # aceita pela regra de dentro das pastas de ambiente
    ligar("venv/bin/python3", "/usr/bin/env")                    # arquivo do sistema
    ligar("venv/bin/fora", str(fora), True)                      # recusada: pasta de fora
    ligar("node_modules/quebrada", "nao_existe")                 # recusada: não existe
    novo("app/main.py")
    ligar("app/node_modules", "../node_modules", True)           # família I: o nome `node_modules`, para o real
    ligar("ln_fora", str(fora), True)
    ligar("ln_quebrada", "nao_existe")
    ligar("ln_arquivo", "CLAUDE.md")
    ligar("ln_instrucao", str(fora / "CLAUDE.md"))
    pastas = [""]
    vocabulario = ["src", "lib", "docs", "app", "util", "dados", "teste", "web", "api", "core", "x1", "x2"]
    for i in range(rnd.randint(25, 45)):
        pai = rnd.choice(pastas)
        if pai.count("/") < 3:
            pastas.append((pai + "/" if pai else "") + f"{rnd.choice(vocabulario)}{i}")
    for pasta in pastas:
        base = pasta + "/" if pasta else ""
        if pasta:
            (raiz / pasta).mkdir(parents=True, exist_ok=True)
        for j in range(rnd.randint(1, 6)):
            if contados >= 300:
                break
            novo(base + rnd.choice([f"f{j}.txt", f"m{j}.py", f"d{j}.json", f"n{j}.md"]))
        sorte = rnd.random()
        if sorte < 0.2:
            novo(base + rnd.choice(["CLAUDE.md", "AGENTS.md", "CLAUDE.local.md"]), f"{pasta} {semente}")
        elif sorte < 0.3:
            novo(base + f".claude/skills/s{rnd.randint(0, 99)}/SKILL.md", SKILL_MD.format(f"s{rnd.randint(0, 99)}"))
        elif sorte < 0.4:
            novo(base + f".claude/agents/a{rnd.randint(0, 99)}.md", AGENTE_MD.format(f"a{rnd.randint(0, 99)}"))
        elif sorte < 0.5 and pasta:
            ligar(base + "para_fora", str(fora), True)
        elif sorte < 0.6 and pasta:
            ligar(base + "para_dentro", str(raiz / "CLAUDE.md"))


@unittest.skipUnless(LINUX, MOTIVO_LINUX)
@unittest.skipUnless(PODE_LIGAR, SEM_LIGACAO_AQUI)
class TestEquivalenciaComAFila(BaseLinhas):
    """Numa pasta que não muda, `linhas` 2, 3 e 8 dão o resultado de `linhas=1` (parte 2, 5(a))."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._inicio = time.monotonic()

    @classmethod
    def tearDownClass(cls):                                  # B01: a classe inteira em menos de LIMITE_B01
        gasto = time.monotonic() - cls._inicio
        super().tearDownClass()
        if gasto >= LIMITE_B01:
            raise AssertionError(f"a classe levou {gasto:.1f} s, o limite é {LIMITE_B01} s")

    def test_linhas_igual_a_fila_em_arvores_sorteadas(self):  # B01
        inicio = time.monotonic()
        combinacoes = ({}, {"conferir_puladas": True}, {"conferir_puladas": True, "ligacoes_do_projeto": True})
        for semente in range(10):
            raiz = self.base / f"t{semente}" / "projects" / "p"
            arvore_sorteada(raiz, self.base / f"t{semente}" / "fora", semente)
            for opcoes in combinacoes:
                fila = MOD.listar(raiz, **opcoes, linhas=1)
                for n in (2, 3, 8):
                    with self.subTest(semente=semente, opcoes=sorted(opcoes), linhas=n):
                        res = self.rodar(lambda: MOD.listar(raiz, **opcoes, linhas=n))
                        self.igual(res, fila, f"semente {semente}, linhas {n}")
                        self.assertEqual(set(res), set(fila))          # `linhas` não gera chave (F9)
                        self.assertNotIn("linhas", res)
        self.assertLess(time.monotonic() - inicio, LIMITE_B01)

    def test_linhas_com_falhas_iguais(self):  # B02
        for rel in ("CLAUDE.md", "a/CLAUDE.md", "ruim/CLAUDE.md", "some/CLAUDE.md", "lista_ruim/CLAUDE.md",
                    "leitura_ruim/CLAUDE.md", "leitura_ruim/x.txt", "node_modules/m/a.js", "node_modules/m/CLAUDE.md"):
            self.criar(rel)
        self.ligar("ligacao", self.fora, True)
        erro = PermissionError(13, "Permission denied")
        sumiu = FileNotFoundError(2, "No such file or directory")
        # (1) `DirEntry.stat` que falha pelo nome, com o `scandir_com_falhas` de hoje; o disco falso falha igual no
        # `os.lstat` (a principal refaz o exame de uma entrada que a ajudante não conseguiu examinar, R2)
        for n in (2, 3, 8):
            with self.subTest(dubla="scandir_com_falhas", linhas=n):
                with scandir_com_falhas({"ruim": erro, "some": sumiu}), espiar_lstat([], {"ruim": erro, "some": sumiu}):
                    fila = self.listar(linhas=1)
                    res = self.rodar(lambda: self.listar(linhas=n))
                self.igual(res, fila, f"linhas {n}")
                self.assertIn({"caminho": "ruim", "motivo": "entrada sem exame (lstat): PermissionError"},
                              res["nao_lidos"])
                self.assertEqual(res["nao_lidos"], fila["nao_lidos"])
                self.assertEqual(res["ligacoes_nao_seguidas"], fila["ligacoes_nao_seguidas"])
        # (2) `EntradaLenta` sem atraso, `os.scandir` e `os.lstat` que falham igual, pelo nome
        def falha(nome, n):
            return {"ruim": erro, "some": sumiu}.get(nome)

        for n in (2, 3, 8):
            with self.subTest(dubla="EntradaLenta", linhas=n):
                lstat_ruim = {"ruim": erro, "some": sumiu}
                with scandir_lento(collections.Counter(), falha=falha, pasta_ruim="lista_ruim"), \
                        espiar_lstat([], lstat_ruim):
                    fila = self.listar(linhas=1, conferir_puladas=True)
                    res = self.rodar(lambda: self.listar(linhas=n, conferir_puladas=True))
                self.igual(res, fila, f"linhas {n}")
                motivos = {(i["caminho"], i["motivo"]) for i in res["nao_lidos"]}
                self.assertIn(("ruim", "entrada sem exame (lstat): PermissionError"), motivos)
                self.assertIn(("lista_ruim", "pasta ilegível: OSError"), motivos)
                self.assertEqual(res["nao_lidos"], fila["nao_lidos"])
                self.assertEqual(res["ligacoes_nao_seguidas"], fila["ligacoes_nao_seguidas"])
        # (3) o `os.lstat` do arquivo de instrução que falha: o `ler` de hoje registra o mesmo
        for n in (2, 3, 8):
            with self.subTest(dubla="os.lstat", linhas=n):
                with espiar_lstat([], {"CLAUDE.md": erro}):
                    fila = self.listar(linhas=1)
                    res = self.rodar(lambda: self.listar(linhas=n))
                self.igual(res, fila, f"linhas {n}")
                self.assertIn({"caminho": "CLAUDE.md", "motivo": "ilegível: PermissionError"}, res["nao_lidos"])

    def test_pasta_grande_demais_e_listada_pela_principal(self):  # B03
        for i in range(50):
            self.criar(f"grande/f{i:02d}.txt")
        self.criar("grande/CLAUDE.md")
        for nome in ("peq1", "peq2", "peq3"):
            self.criar(f"{nome}/CLAUDE.md", nome)
            self.criar(f"{nome}/a.txt")
        fila = self.listar(linhas=1)
        for n in (2, 3):
            with self.subTest(linhas=n), mock.patch.object(MOD, "MAXIMO_ADIANTADO", 8), \
                    mock.patch.object(MOD, "LOTE_DE_EXAMES", 1):
                limite = min(MOD.TETO_ITENS + 1, 8 // n)
                aceitas, estados, guardados = [], [], []
                leituras = collections.Counter()

                def depois_de_lista(motor, partes, e, r):
                    if r is not MOD._REFAZER:
                        aceitas.append((partes, len(r[1])))
                    return r

                def depois_de_publicar(motor, tipo, k):
                    if tipo and k == ("grande",):
                        s = motor.listas.get(k)
                        estados.append(None if s is None else s[0])

                def antes_de_andar(motor, partes, e):
                    if partes == ("grande",):                # a principal só chega à pasta grande depois do abandono
                        self.assertTrue(esperar(lambda: bool(estados)), "a ajudante não chegou a listar a pasta grande")

                classe, motores = motor_de_teste(atraso=0.002, antes_de_andar=antes_de_andar,
                                                 depois_de_lista=depois_de_lista,
                                                 depois_de_publicar=depois_de_publicar, amostrar=True)
                real = os.scandir

                @contextlib.contextmanager
                def contando(pasta):
                    with real(pasta) as it:
                        # o exame das pastas pequenas demora: o pedido de listagem da grande sai antes dos delas, e o
                        # guardado não enche antes de a ajudante pegar a listagem da grande
                        entradas = [EntradaLenta(e, collections.Counter(), 0.05) if e.name.startswith("peq") else e
                                    for e in it]
                    if os.fspath(pasta).endswith("/grande"):
                        quem = "ajudante" if threading.current_thread().name == NOME_DA_LINHA else "principal"
                        leituras[quem] += len(entradas)
                    yield iter(entradas)

                with self.com_motor(classe), mock.patch.object(os, "scandir", contando):
                    res = self.rodar(lambda: self.listar(linhas=n))
                self.igual(res, fila, f"linhas {n}")
                self.assertTrue(motores)
                for partes, tamanho in aceitas:                  # nenhuma listagem acima do limite foi aceita
                    self.assertLessEqual(tamanho, limite, partes)
                    self.assertNotEqual(partes, ("grande",))
                self.assertIn("refazer", estados)               # a ajudante abandonou a listagem da pasta grande
                for estado in estados:                           # e ela nunca ficou `pronto`
                    self.assertIn(estado, ("refazer", None))
                teto = 8 + 8 // n + 2 * n * 1
                self.assertLessEqual(motores[0].maior_guardado, teto)
                self.assertGreaterEqual(leituras["principal"], 51)   # a principal leu a pasta (51 entradas)

    def test_teto_cai_na_mesma_entrada_com_linhas(self):  # B04
        for i in range(40):
            self.criar(f"a/f{i:02d}.txt")
        for i in range(40):
            self.criar(f"b/f{i:02d}.txt")
        self.criar("c/CLAUDE.md")
        for i in range(10):
            self.criar(f"c/g{i}.txt")
        for i in range(30):
            self.criar(f"node_modules/m/j{i:02d}.js")
        self.criar("node_modules/m/CLAUDE.md")
        for opcoes in ({"tetos": {"itens": 30}},
                       {"tetos": {"itens_conferidas": 12}, "conferir_puladas": True},
                       {"tetos": {"itens": 30, "itens_conferidas": 12}, "conferir_puladas": True}):
            fila = self.listar(**opcoes, linhas=1)
            self.assertTrue(fila["limites_atingidos"], opcoes)               # o teto cortou de verdade
            self.assertIn("contagem", fila)
            for n in (2, 3, 8):
                with self.subTest(opcoes=opcoes, linhas=n):
                    res = self.rodar(lambda: self.listar(**opcoes, linhas=n))
                    self.assertEqual(res["nao_lidos"], fila["nao_lidos"])
                    self.assertEqual(res["limites_atingidos"], fila["limites_atingidos"])
                    self.assertEqual(res["contagem"], fila["contagem"])
                    self.assertEqual(res.get("conferidas"), fila.get("conferidas"))
                    self.igual(res, fila, f"linhas {n}")

    def test_cada_entrada_examinada_uma_vez(self):  # B05 (N1, F3)
        for i in range(10):
            for j in range(15):
                self.criar(f"d{i}/f{j}.txt")
            if i % 3 == 0:
                self.criar(f"d{i}/CLAUDE.md", f"d{i}")
        self.criar("node_modules/m/a.js")
        self.criar("node_modules/m/CLAUDE.md")
        self.criar("node_modules/a/lib/x.js")
        self.ligar("node_modules/a/lib64", "lib", True)
        for j in range(28):                                  # 14 a mais em d0 e em d1: a árvore de 200 da tabela 3.9
            self.criar(f"d{j % 2}/g{j:02d}.txt")
        montadas = sum(len(pastas) + len(nomes) for _, pastas, nomes in os.walk(self.raiz))   # sem seguir ligação
        self.assertEqual(montadas, 200)
        comuns = {str(p) for p in self.raiz.rglob("*") if p.is_file() and not p.is_symlink()
                  and p.name != "CLAUDE.md"}
        fila = self.listar(linhas=1, conferir_puladas=True)
        for rodada in range(20):
            contagem, lstats = collections.Counter(), []
            with scandir_lento(contagem), espiar_lstat(lstats):
                res = self.rodar(lambda: self.listar(linhas=8, conferir_puladas=True))
            with self.subTest(rodada=rodada):
                self.igual(res, fila, f"rodada {rodada}")
                excesso = {c: n for c, n in contagem.items() if n > 1}
                self.assertEqual(excesso, {})                     # ajudantes e principal juntos: no máximo 1 `stat`
                vistos = {c for _, c, _ in lstats}
                self.assertEqual(vistos & comuns, set())          # o `os.lstat` nunca vê um arquivo comum sem instrução
                # só vê pasta (o vizinho da listagem e os componentes do `realpath`), ligação (o exame novo, V2) e
                # arquivo de instrução (o `lstat` do `ler`)
                outros = sorted(c for c in vistos if not (os.path.islink(c) or os.path.isdir(c)
                                                          or os.path.basename(c) == "CLAUDE.md"))
                self.assertEqual(outros, [])

    def test_velocidade_com_atraso_simulado(self):  # B26 (N1, N3)
        for i in range(10):
            for j in range(30):
                self.criar(f"p{i}/a{j:02d}.txt")
        fila = self.listar(linhas=1)

        def melhor(n):
            tempos = []

            def medir():                                     # o tempo é medido dentro da linha de `rodar`
                inicio = time.perf_counter()
                res = self.listar(linhas=n)
                return time.perf_counter() - inicio, res

            for _ in range(3):
                with scandir_lento(collections.Counter(), atraso=0.002):
                    gasto, res = self.rodar(medir)
                    tempos.append(gasto)
                self.igual(res, fila, f"linhas {n}")
            return min(tempos)

        em_fila, com_linhas = melhor(1), melhor(8)
        self.assertLess(com_linhas, LIMITE_B26 * em_fila,
                        f"linhas=8 {com_linhas:.3f} s contra linhas=1 {em_fila:.3f} s")


def espiar(modulo, nome, registro):
    """Espia `modulo.nome` (os.scandir, os.open, os.read): cada chamada grava o primeiro argumento (caminho ou
    descritor) e segue para a função de verdade."""
    real = getattr(modulo, nome)

    def falso(primeiro, *a, **k):
        registro.append(os.fspath(primeiro) if nome != "read" else primeiro)
        return real(primeiro, *a, **k)

    return mock.patch.object(modulo, nome, falso)


@unittest.skipUnless(LINUX, MOTIVO_LINUX)
@unittest.skipUnless(PODE_LIGAR, SEM_LIGACAO_AQUI)
class TestPastaQueMuda(BaseLinhas):
    """Parte 2, 5(b): a pasta muda durante a varredura. A régua é o contrato P, não o resultado da fila."""

    def projeto(self, nome: str) -> Path:
        raiz = self.base / nome / "projects" / "p"
        raiz.mkdir(parents=True)
        return raiz

    def trocavel(self, *, trocar, nome="pkg"):
        """O gancho do motor que troca a pasta `nome` DEPOIS do exame dela e ANTES da listagem (a ajudante que vai
        listar a troca) e que segura a principal até a troca: assim a ordem não depende da corrida. Devolve a classe
        do motor, o `Event` da troca e o registro de `lista` (partes, foi `_REFAZER`)."""
        trocou, recusas = threading.Event(), []

        def antes_de_andar(motor, partes, e):
            if partes == (nome,):
                self.assertTrue(trocou.wait(PRAZO), "a ajudante não chegou a listar a pasta")

        def antes_de_listar(motor, chave):
            if chave == (nome,) and not trocou.is_set():
                trocar()
                trocou.set()

        def depois_de_lista(motor, partes, e, r):
            recusas.append((partes, r is MOD._REFAZER))
            return r

        classe, _ = motor_de_teste(antes_de_andar=antes_de_andar, antes_de_listar=antes_de_listar,
                                   depois_de_lista=depois_de_lista)
        return classe, trocou, recusas

    def test_pasta_trocada_por_ligacao_entre_o_exame_e_a_listagem(self):  # B06
        self.criar("CLAUDE.md", "raiz")
        self.criar("pkg/CLAUDE.md", "da pasta")
        self.criar("pkg/sub/CLAUDE.md", "da sub")
        self.criar("zz/CLAUDE.md", "zz")
        self.criar("CLAUDE.md", "de fora", raiz=self.fora)
        self.criar("marca_de_fora.md", "de fora", raiz=self.fora)
        self.criar("sub/CLAUDE.md", "de fora sub", raiz=self.fora)
        pkg, guardada = self.raiz / "pkg", self.base / "guardada"

        def trocar():
            os.rename(pkg, guardada)
            os.symlink(self.fora, pkg, target_is_directory=True)

        classe, trocou, recusas = self.trocavel(trocar=trocar)
        pastas, lstats = [], []
        with self.com_motor(classe), espiar(os, "scandir", pastas), espiar_lstat(lstats):
            res = self.rodar(lambda: self.listar(linhas=4))
        self.assertTrue(trocou.is_set())
        self.assertIn((("pkg",), True), recusas)             # o vizinho viu a ligação: a listagem foi `refazer`
        self.assertEqual(res["ligacoes_nao_seguidas"], ["pkg"])              # julgada pela principal, com exame novo
        self.assertTrue(any(c == str(pkg) and t.name == "teste-linhas" for _, c, t in lstats))   # o `os.lstat` novo
        self.assertEqual(self.caminhos(res, "instrucoes"), ["CLAUDE.md", "zz/CLAUDE.md"])
        de_fora = {sha("de fora"), sha("de fora sub")}
        self.assertEqual([i for i in res["itens"]["instrucoes"] if i["sha256"] in de_fora], [])
        # nenhum `scandir` passou pelo caminho da ligação nem pela pasta de fora
        self.assertEqual([c for c in pastas if c.startswith((str(pkg), str(self.fora)))], [])
        self.igual(res, self.listar(linhas=1), "depois da troca")

    def test_pasta_trocada_por_outra_pasta(self):  # B07
        self.criar("CLAUDE.md", "raiz")
        self.criar("pkg/CLAUDE.md", "da pasta velha")
        self.criar("zz/CLAUDE.md", "zz")
        pkg, guardada = self.raiz / "pkg", self.base / "guardada"

        def trocar():
            os.rename(pkg, guardada)
            self.criar("pkg/CLAUDE.md", "da pasta nova")
            self.criar("pkg/AGENTS.md", "so da nova")

        classe, trocou, recusas = self.trocavel(trocar=trocar)
        comparacoes, real = [], MOD._mesma_pasta

        def comparar(viz, st):
            comparacoes.append(real(viz, st))
            return comparacoes[-1]

        with self.com_motor(classe), mock.patch.object(MOD, "_mesma_pasta", comparar):
            res = self.rodar(lambda: self.listar(linhas=4))
        self.assertTrue(trocou.is_set())
        self.assertIn(False, comparacoes)                    # a identidade do vizinho não é a do exame adiantado
        shas = {i["caminho"]: i["sha256"] for i in res["itens"]["instrucoes"]}
        self.assertEqual(shas["pkg/CLAUDE.md"], sha("da pasta nova"))      # a principal listou a pasta de agora
        self.assertEqual(shas["pkg/AGENTS.md"], sha("so da nova"))
        self.assertNotIn(sha("da pasta velha"), shas.values())
        self.assertEqual(res["nao_lidos"], [])
        self.igual(res, self.listar(linhas=1), "depois da troca")

    def test_entrada_que_some_depois_do_exame_e_pulada_calada(self):  # B08
        # o texto novo de F9 (parte 3, 5.1) está na docstring do módulo: o que este teste prova está dito lá
        doc = " ".join(MOD.__doc__.split())
        for frase in ("`linhas` não gera chave e não muda o resultado numa pasta que não muda durante a varredura",
                      "o retrato pode ser tirado em outro instante",
                      "a entrada que some é pulada calada, como antes"):
            self.assertIn(frase, doc)

        def esperar_exame(partes, depois):
            vezes = []                        # a ligação volta à pilha: o `andar` da 2ª volta não espera nem muda nada

            def antes_de_andar(motor, p, e):
                if p == partes and not vezes:
                    vezes.append(1)
                    self.assertTrue(esperar(lambda: exame_feito(motor, partes)), "a ajudante não examinou a entrada")
                    depois()
            return antes_de_andar

        # (1) pasta: some entre o exame e a listagem (o vizinho dá FileNotFoundError)
        raiz = self.projeto("c1")
        for rel in ("CLAUDE.md", "pkg/CLAUDE.md", "zz/CLAUDE.md"):
            self.criar(rel, rel, raiz=raiz)
        classe, trocou, _ = self.trocavel(trocar=lambda: shutil.rmtree(raiz / "pkg"))
        with self.subTest(caso="pasta"):
            with self.com_motor(classe):
                res = self.rodar(lambda: MOD.listar(raiz, linhas=4))
            self.assertTrue(trocou.is_set())
            self.assertEqual(res["nao_lidos"], [])
            self.assertTrue(res["completo"], res)
            self.assertEqual(self.caminhos(res, "instrucoes"), ["CLAUDE.md", "zz/CLAUDE.md"])
            self.igual(res, MOD.listar(raiz, linhas=1), "pasta")
        # (2) ligação: some depois do exame (a ligação volta à pilha e o `os.lstat` novo dá FileNotFoundError)
        raiz = self.projeto("c2")
        self.criar("CLAUDE.md", "raiz", raiz=raiz)
        self.criar("x/a.txt", raiz=raiz)
        self.ligar("x/lnk", self.fora, True, raiz=raiz)
        classe, _ = motor_de_teste(antes_de_andar=esperar_exame(("x", "lnk"), lambda: os.unlink(raiz / "x" / "lnk")))
        with self.subTest(caso="ligação"):
            with self.com_motor(classe):
                res = self.rodar(lambda: MOD.listar(raiz, linhas=4))
            self.assertEqual(res["ligacoes_nao_seguidas"], [])
            self.assertEqual(res["nao_lidos"], [])
            self.assertTrue(res["completo"], res)
            self.igual(res, MOD.listar(raiz, linhas=1), "ligação")
        # (3) arquivo de instrução: some depois do exame, antes do `ler` (R6: pulo calado)
        raiz = self.projeto("c3")
        self.criar("CLAUDE.md", "raiz", raiz=raiz)
        self.criar("y/CLAUDE.md", "y", raiz=raiz)
        classe, _ = motor_de_teste(antes_de_andar=esperar_exame(("y", "CLAUDE.md"),
                                                                lambda: os.unlink(raiz / "y" / "CLAUDE.md")))
        with self.subTest(caso="instrução"):
            with self.com_motor(classe):
                res = self.rodar(lambda: MOD.listar(raiz, linhas=4))
            self.assertEqual(res["nao_lidos"], [])
            self.assertTrue(res["completo"], res)
            self.assertEqual(self.caminhos(res, "instrucoes"), ["CLAUDE.md"])
            self.igual(res, MOD.listar(raiz, linhas=1), "instrução")

    def test_erro_adiantado_e_observado_pela_principal(self):  # B09
        for rel in ("CLAUDE.md", "pasta/aaa.txt", "pasta/fragil.txt", "pasta/ruim.txt", "pasta/zzz.txt",
                    "pasta/CLAUDE.md"):
            self.criar(rel)
        fragil = str(self.raiz / "pasta" / "fragil.txt")
        erro = PermissionError(13, "Permission denied")
        fila = self.listar(linhas=1)
        for n in (2, 8):
            # só na primeira vez: a ajudante falha, a principal refaz o exame (`os.lstat` novo) e dá certo
            contagem, registro = collections.Counter(), []

            def antes_de_andar(motor, partes, e):
                if partes == ("pasta", "fragil.txt"):
                    self.assertTrue(esperar(lambda: exame_feito(motor, partes)), "a ajudante não examinou a entrada")

            classe, _ = motor_de_teste(antes_de_andar=antes_de_andar)
            with self.subTest(falha="só na primeira vez", linhas=n):
                with scandir_lento(contagem, registro=registro,
                                   falha=lambda nome, k: erro if nome == "fragil.txt" and k == 1 else None), \
                        self.com_motor(classe):
                    res = self.rodar(lambda: self.listar(linhas=n))
                self.assertEqual(res["nao_lidos"], [])
                self.assertTrue(res["completo"], res)
                self.assertEqual(contagem[fragil], 1)           # só a ajudante chamou o `stat` dele
                self.igual(res, fila, f"linhas {n}")
            # sempre: o registro é o de hoje (a principal vê o mesmo erro, no `stat` ou no `os.lstat`)
            with self.subTest(falha="sempre", linhas=n):
                with scandir_lento(collections.Counter(), falha=lambda nome, k: erro if nome == "ruim.txt" else None), \
                        espiar_lstat([], {"ruim.txt": erro}):
                    hoje = self.listar(linhas=1)
                    res = self.rodar(lambda: self.listar(linhas=n))
                self.assertIn({"caminho": "pasta/ruim.txt", "motivo": "entrada sem exame (lstat): PermissionError"},
                              res["nao_lidos"])
                self.assertFalse(res["completo"])
                self.igual(res, hoje, f"linhas {n}")

    def test_ler_ancora_cada_pasta_e_nao_abre_o_arquivo_de_fora(self):  # B10
        raiz_real = self.raiz.resolve()
        self.criar("a/b/CLAUDE.md", "original de a")
        dentro = self.criar("a2/.claude/skills/s/SKILL.md", SKILL_MD.format("nome-de-dentro"))
        # A ligação que já está no caminho antes da abertura é recusada, com e sem `exato`.
        os.rename(self.raiz / "a", self.raiz / "movida")
        os.symlink(self.raiz / "movida", self.raiz / "a", target_is_directory=True)
        p = self.raiz / "a" / "b" / "CLAUDE.md"
        exato = raiz_real / "a" / "b" / "CLAUDE.md"
        abertos, lidos = [], []
        with espiar(os, "open", abertos), espiar(os, "read", lidos):
            with self.assertRaises(MOD.Trocado) as ctx:
                MOD.ler(p, raiz_real, 1000, exato=exato)
        self.assertEqual(f"ilegível: {type(ctx.exception).__name__}", "ilegível: Trocado")
        self.assertIn("mudou entre o exame e a leitura", str(ctx.exception))
        self.assertNotIn(str(p), abertos)                    # nunca abre a folha pelo caminho completo
        self.assertEqual(lidos, [])
        with self.assertRaises(MOD.Trocado):
            MOD.ler(p, raiz_real, 1000)

        os.unlink(self.raiz / "a")
        shutil.rmtree(self.raiz / "movida")
        # A troca para FORA cai no inventário depois de abrir `a2`, antes de abrir o `SKILL.md`: o descritor continua
        # na pasta original e só o inode dela pode fornecer soma, começo do conteúdo e `name`.
        fora = self.criar(".claude/skills/s/SKILL.md", SKILL_MD.format("nome-de-fora"), raiz=self.fora)
        original = os.stat(dentro)
        externo = os.stat(fora)
        real_open, folhas, trocou = os.open, [], []

        def abrir_e_trocar(caminho, *a, **k):
            fd = real_open(caminho, *a, **k)
            nome = os.fspath(caminho)
            if nome == "a2" and k.get("dir_fd") is not None and not trocou:
                os.rename(self.raiz / "a2", self.raiz / "movida2")
                os.symlink(self.fora, self.raiz / "a2", target_is_directory=True)
                trocou.append(1)
            if nome == "SKILL.md" and k.get("dir_fd") is not None:
                st = os.fstat(fd)
                folhas.append((st.st_dev, st.st_ino))
            return fd

        with mock.patch.object(os, "open", abrir_e_trocar):
            res = MOD.listar(self.raiz)
        self.assertTrue(trocou)
        item = next(i for i in res["itens"]["skills"] if i["caminho"] == "a2/.claude/skills/s/SKILL.md")
        self.assertEqual(item["sha256"], sha(SKILL_MD.format("nome-de-dentro")))
        self.assertEqual(item["nome"], "nome-de-dentro")
        self.assertEqual(folhas, [(original.st_dev, original.st_ino)])
        self.assertNotEqual(folhas[0], (externo.st_dev, externo.st_ino))

    def test_exame_adiantado_so_do_mesmo_direntry(self):  # B11 (R2, V7)
        self.criar("pasta/a.txt")
        self.criar("pasta/b.txt")
        alvo, caminho = ("pasta", "a.txt"), str(self.raiz / "pasta" / "a.txt")
        fila = self.listar(linhas=1)

        def esperar_a_ajudante(motor, partes):
            self.assertTrue(esperar(lambda: exame_feito(motor, partes)), "a ajudante não examinou a entrada")

        # (1) `pronto` do mesmo DirEntry: a principal usa o guardado e não chama o `stat` dele
        contagem, registro = collections.Counter(), []
        classe, _ = motor_de_teste(antes_de_andar=lambda m, p, e: esperar_a_ajudante(m, p) if p == alvo else None)
        with self.subTest(caso="pronto"):
            with scandir_lento(contagem, registro=registro), self.com_motor(classe):
                res = self.rodar(lambda: self.listar(linhas=2))
            self.assertEqual([q for c, q in registro if c == caminho], [NOME_DA_LINHA])
            self.igual(res, fila)
        # (2) estado de OUTRO DirEntry de mesmo nome: a principal chama o `stat` do DirEntry dela
        contagem, registro, outros = collections.Counter(), [], []

        def trocar_o_direntry(motor, partes, e):
            if partes == alvo:
                esperar_a_ajudante(motor, partes)
                with motor.cv:
                    outro = EntradaLenta(e._real, contagem, registro=registro)
                    outros.append(outro)
                    motor.exames[partes][2] = outro

        classe, _ = motor_de_teste(antes_de_andar=trocar_o_direntry)
        with self.subTest(caso="outro DirEntry"):
            with scandir_lento(contagem, registro=registro), self.com_motor(classe):
                res = self.rodar(lambda: self.listar(linhas=2))
            self.assertEqual([q for c, q in registro if c == caminho], [NOME_DA_LINHA, "teste-linhas"])
            self.assertEqual(outros[0].chamadas, 0)          # o estado de outro DirEntry nunca foi usado
            self.igual(res, fila)
        # (3) `refazer`: a principal chama `os.lstat` e não o `stat` do DirEntry (V7)
        contagem, registro, lstats = collections.Counter(), [], []
        classe, _ = motor_de_teste(antes_de_andar=lambda m, p, e: esperar_a_ajudante(m, p) if p == alvo else None)
        with self.subTest(caso="refazer"):
            with scandir_lento(contagem, registro=registro,
                               falha=lambda nome, k: PermissionError(13, "negado") if nome == "a.txt" and k == 1
                               else None), espiar_lstat(lstats), self.com_motor(classe):
                res = self.rodar(lambda: self.listar(linhas=2))
            self.assertEqual([q for c, q in registro if c == caminho], [NOME_DA_LINHA])
            self.assertTrue(any(c == caminho and t.name == "teste-linhas" for _, c, t in lstats))
            self.assertEqual(res["nao_lidos"], [])
            self.igual(res, fila)

    def test_ligacao_que_some_depois_do_exame_e_pulada_calada(self):  # B12 (P2, R5 (a), R6)
        real_ler = MOD.ler

        def ler_que_apaga(p, *a, **k):
            if p.parent.name == "y" and p.exists():
                os.unlink(p)                                  # some entre o exame e o `ler`
            return real_ler(p, *a, **k)

        for n in (1, 2, 8):
            # a ligação some depois do exame (com `linhas` 1 depois do listagem, antes do `stat` da fila)
            raiz = self.projeto(f"l{n}")
            self.criar("CLAUDE.md", "raiz", raiz=raiz)
            self.criar("x/a.txt", raiz=raiz)
            self.ligar("x/lnk", self.fora, True, raiz=raiz)
            lnk = raiz / "x" / "lnk"

            def sumir(entrada):
                if entrada.name == "lnk" and os.path.lexists(lnk):
                    os.unlink(lnk)

            vezes = []                                # a 2ª volta da ligação (R5 (a)) não espera outro exame

            def antes_de_andar(motor, partes, e, vezes=vezes):
                if partes == ("x", "lnk") and not vezes:
                    vezes.append(1)
                    self.assertTrue(esperar(lambda: exame_feito(motor, partes)), "a ajudante não examinou a entrada")
                    sumir(e)

            classe, _ = motor_de_teste(antes_de_andar=antes_de_andar)
            with self.subTest(caso="ligação", linhas=n):
                if n == 1:
                    with scandir_lento(collections.Counter(), antes=sumir):
                        res = self.rodar(lambda: MOD.listar(raiz, linhas=1))
                else:
                    with self.com_motor(classe):
                        res = self.rodar(lambda: MOD.listar(raiz, linhas=n))
                self.assertEqual(res["ligacoes_nao_seguidas"], [])
                self.assertEqual(res["nao_lidos"], [])
                self.assertTrue(res["completo"], res)
            # o arquivo de instrução some entre o exame e o `ler`: calado só com `linhas` maior que 1
            raiz = self.projeto(f"i{n}")
            self.criar("CLAUDE.md", "raiz", raiz=raiz)
            self.criar("y/CLAUDE.md", "y", raiz=raiz)
            with self.subTest(caso="instrução", linhas=n), mock.patch.object(MOD, "ler", ler_que_apaga):
                res = self.rodar(lambda: MOD.listar(raiz, linhas=n))
                if n == 1:                                    # hoje: o `FileNotFoundError` do `ler` é lacuna
                    self.assertEqual(res["nao_lidos"], [{"caminho": "y/CLAUDE.md",
                                                         "motivo": "ilegível: FileNotFoundError"}])
                    self.assertFalse(res["completo"])
                else:
                    self.assertEqual(res["nao_lidos"], [])
                    self.assertTrue(res["completo"], res)
                    self.assertEqual(self.caminhos(res, "instrucoes"), ["CLAUDE.md"])


@unittest.skipUnless(LINUX, MOTIVO_LINUX)
class TestMotorEmPercorrer(BaseLinhas):
    """Parte 2, 5(c): travas, fim e memória do motor, com `percorrer` de verdade (só no Linux)."""

    def setUp(self):
        super().setUp()
        self.assertEqual(linhas_vivas(), [], "uma linha de outro teste ainda está viva")

    def arvore(self, pastas: int, arquivos: int, instrucao: bool = True) -> None:
        for i in range(pastas):
            for j in range(arquivos):
                self.criar(f"p{i:02d}/f{j:02d}.txt")
            if instrucao:
                self.criar(f"p{i:02d}/CLAUDE.md", f"p{i:02d}")

    def test_sem_bloqueio_com_maximo_minimo(self):  # B13 (V3)
        self.arvore(10, 29)                                  # 300 arquivos e 10 pastas
        fila = self.listar(linhas=1)
        classe, motores = motor_de_teste(atraso=0.001)       # a principal atrasada dá tempo às ajudantes
        with mock.patch.object(MOD, "MAXIMO_ADIANTADO", 3), mock.patch.object(MOD, "LOTE_DE_EXAMES", 1), \
                self.com_motor(classe):
            res = self.rodar(lambda: self.listar(linhas=8))   # termina em menos de 10 s: nenhuma espera sem fim
        self.igual(res, fila)
        self.assertEqual(len(motores), 1)
        self.assertGreater(motores[0].exames_das_ajudantes, 0)   # com 1 o teste passava sem ajudante trabalhar

    def test_nenhuma_linha_sobrevive(self):  # B14 (T11)
        self.arvore(5, 6)
        fila = self.listar(linhas=1)
        with self.subTest(caso="fim normal"):
            self.igual(self.rodar(lambda: self.listar(linhas=4)), fila)
            self.assertEqual(linhas_vivas(), [])
        with self.subTest(caso="teto estourado"):
            res = self.rodar(lambda: self.listar(linhas=4, tetos={"itens": 15}))
            self.assertIn("itens", res["limites_atingidos"])
            self.assertEqual(linhas_vivas(), [])
        with self.subTest(caso="exceção da principal"):
            real, chamadas = MOD.ler, []

            def ler_que_falha(*a, **k):
                chamadas.append(1)
                if len(chamadas) == 3:
                    raise RuntimeError("falha da principal")
                return real(*a, **k)

            with mock.patch.object(MOD, "ler", ler_que_falha), self.assertRaises(RuntimeError):
                self.rodar(lambda: self.listar(linhas=4))
            self.assertEqual(linhas_vivas(), [])
        with self.subTest(caso="Thread.start falha na segunda linha"):
            real_start, iniciadas = threading.Thread.start, []

            def start_que_falha_na_segunda(t, *a, **k):
                if t.name == NOME_DA_LINHA:
                    iniciadas.append(1)
                    if len(iniciadas) == 2:
                        raise RuntimeError("can't start new thread")
                return real_start(t, *a, **k)

            with mock.patch.object(threading.Thread, "start", start_que_falha_na_segunda):
                res = self.rodar(lambda: self.listar(linhas=4))
            self.assertEqual(len(iniciadas), 2)
            self.igual(res, fila)
            self.assertEqual(linhas_vivas(), [])

    def test_excecao_na_ajudante_vira_refazer(self):  # B15
        for rel in ("CLAUDE.md", "pasta/a.txt", "pasta/estranha.txt", "pasta/m.txt", "outra/CLAUDE.md", "outra/b.txt"):
            self.criar(rel)
        real = MOD.dispensa_exame

        def dispensa_que_levanta(e, partes):
            if threading.current_thread().name == NOME_DA_LINHA and e.name == "estranha.txt":
                raise RuntimeError("falha do programa")
            return real(e, partes)

        fila = self.listar(linhas=1, conferir_puladas=True)

        def esperar_a_falha(motor, partes, e):
            if partes == ("pasta", "estranha.txt"):
                self.assertTrue(esperar(lambda: motor.falhas >= 1), "a ajudante não chegou a falhar")

        vistos = []

        def guardar(motor, partes, e, r):                    # o que `andar` devolve para a entrada atingida
            if partes == ("pasta", "estranha.txt"):
                vistos.append(r)
            return r

        classe, motores = motor_de_teste(antes_de_andar=esperar_a_falha, resposta=guardar)
        erro = io.StringIO()
        with mock.patch.object(MOD, "dispensa_exame", dispensa_que_levanta), contextlib.redirect_stderr(erro), \
                self.com_motor(classe):
            res = self.rodar(lambda: self.listar(linhas=4, conferir_puladas=True))
        self.igual(res, fila)
        self.assertGreaterEqual(motores[0].falhas, 1)
        self.assertEqual(len(vistos), 1)
        self.assertIs(vistos[0], MOD._REFAZER)               # o estado virou refazer: a principal faz o trabalho
        self.assertEqual(erro.getvalue(), "")                # a linha acaba sem escrever na saída de erro
        self.assertEqual(linhas_vivas(), [])
        # a falha em todas as linhas: a fila não cresce depois da última falha (3.6)
        self.criar("pasta/sub/c.txt")
        self.criar("outra/sub/d.txt")
        fila = self.listar(linhas=1, conferir_puladas=True)

        def dispensa_que_sempre_levanta(e, partes):
            if threading.current_thread().name == NOME_DA_LINHA:
                raise RuntimeError("falha do programa")
            return real(e, partes)

        classe, motores = motor_de_teste()
        violacoes, esperou = [], []

        class Observadora(classe):
            def andar(self, partes, e):
                if not esperou:                              # segura a principal até todas as linhas falharem
                    esperou.append(1)
                    assert esperar(lambda: self.falhas >= self.linhas), "as linhas não falharam"
                return super().andar(partes, e)

            def prever(self, pasta, filhas):
                with self.cv:
                    acabaram, antes = self.falhas >= self.linhas, len(self.heap)
                r = super().prever(pasta, filhas)
                if acabaram:
                    with self.cv:
                        if len(self.heap) > antes:
                            violacoes.append((pasta, antes, len(self.heap)))
                return r

        erro = io.StringIO()
        with mock.patch.object(MOD, "dispensa_exame", dispensa_que_sempre_levanta), contextlib.redirect_stderr(erro), \
                self.com_motor(Observadora):
            res = self.rodar(lambda: self.listar(linhas=2, conferir_puladas=True))
        self.igual(res, fila)
        self.assertGreaterEqual(motores[0].falhas, motores[0].linhas)
        self.assertEqual(violacoes, [])
        self.assertEqual(erro.getvalue(), "")
        self.assertEqual(linhas_vivas(), [])

    def test_sem_linhas_criadas_segue_em_fila(self):  # B16
        self.arvore(4, 5)
        fila = self.listar(linhas=1)
        real_start = threading.Thread.start

        def start_que_falha(t, *a, **k):
            if t.name == NOME_DA_LINHA:
                raise RuntimeError("can't start new thread")
            return real_start(t, *a, **k)

        classe, motores = motor_de_teste()
        with mock.patch.object(threading.Thread, "start", start_que_falha), self.com_motor(classe):
            res = self.rodar(lambda: self.listar(linhas=8))
        self.igual(res, fila)
        self.assertEqual(len(motores), 1)
        self.assertEqual((motores[0].linhas, motores[0].vivas), (0, []))
        self.assertEqual(motores[0].chamadas_de_andar, 0)    # o motor foi descartado: a varredura é a de hoje
        self.assertEqual(linhas_vivas(), [])

    def test_interrupcao_na_principal_para_o_motor(self):  # B17
        self.arvore(5, 6)
        real, chamadas = MOD.ler, []

        def ler_que_interrompe(*a, **k):
            chamadas.append(1)
            if len(chamadas) == 2:
                raise KeyboardInterrupt
            return real(*a, **k)

        with mock.patch.object(MOD, "ler", ler_que_interrompe), self.assertRaises(KeyboardInterrupt):
            self.rodar(lambda: self.listar(linhas=4))
        self.assertEqual(linhas_vivas(), [])                 # o motor parou e nenhuma linha sobrou
        self.assertEqual(self.rodar(lambda: self.listar(linhas=4)), self.listar(linhas=1))   # e nada ficou preso

    def test_pastas_abertas_no_maximo_linhas_mais_uma(self):  # B18
        self.arvore(12, 12)
        fila = self.listar(linhas=1)
        for n in (2, 3, 8):
            estado, trava, real = {"abertas": 0, "maximo": 0}, threading.Lock(), os.scandir

            def devagar(it):
                for e in it:
                    time.sleep(0.0003)                       # a pasta fica aberta tempo bastante para sobrepor
                    yield e

            @contextlib.contextmanager
            def contando(pasta):
                with trava:
                    estado["abertas"] += 1
                    estado["maximo"] = max(estado["maximo"], estado["abertas"])
                try:
                    with real(pasta) as it:
                        yield devagar(it)
                finally:
                    with trava:
                        estado["abertas"] -= 1

            with self.subTest(linhas=n), mock.patch.object(os, "scandir", contando):
                res = self.rodar(lambda: self.listar(linhas=n))
            self.igual(res, fila, f"linhas {n}")
            self.assertEqual(estado["abertas"], 0)           # toda pasta aberta foi fechada
            self.assertGreaterEqual(estado["maximo"], 1)
            self.assertLessEqual(estado["maximo"], n + 1)

    def test_guardado_nunca_passa_do_teto(self):  # B21 (F2)
        # primeiro caso: listagens ABANDONADAS (o limite por listagem é 60 // 8 = 7, abaixo dos 40 de cada pasta)
        self.arvore(8, 40, instrucao=False)                  # 8 pastas planas de 40 entradas: 328 entradas
        fila = self.listar(linhas=1)
        classe, motores = motor_de_teste(atraso=0.001, amostrar=True)
        with mock.patch.object(MOD, "MAXIMO_ADIANTADO", 60), mock.patch.object(MOD, "LOTE_DE_EXAMES", 1), \
                self.com_motor(classe):
            res = self.rodar(lambda: self.listar(linhas=8))
            teto = MOD.MAXIMO_ADIANTADO + MOD.MAXIMO_ADIANTADO // 8 + 2 * 8 * MOD.LOTE_DE_EXAMES
        self.assertEqual(teto, 83)
        self.igual(res, fila)
        self.assertLessEqual(motores[0].maior_guardado, teto)
        # segundo caso: listagens ACEITAS (o limite por listagem é 30, acima das 25 de cada pasta)
        raiz = self.base / "aceitas" / "projects" / "p"
        for i in range(8):
            for j in range(25):
                self.criar(f"p{i:02d}/f{j:02d}.txt", raiz=raiz)
        fila = MOD.listar(raiz, linhas=1)
        aceitas = []

        def depois_de_lista(motor, partes, e, r):
            aceitas.append(r is not MOD._REFAZER)
            return r

        classe, motores = motor_de_teste(atraso=0.001, amostrar=True, depois_de_lista=depois_de_lista)
        with mock.patch.object(MOD, "MAXIMO_ADIANTADO", 60), mock.patch.object(MOD, "LOTE_DE_EXAMES", 1), \
                self.com_motor(classe):
            res = self.rodar(lambda: MOD.listar(raiz, linhas=2))
            teto = MOD.MAXIMO_ADIANTADO + MOD.MAXIMO_ADIANTADO // 2 + 2 * 2 * MOD.LOTE_DE_EXAMES
        self.assertEqual(teto, 94)
        self.igual(res, fila)
        self.assertLessEqual(motores[0].maior_guardado, teto)
        self.assertIn(True, aceitas)                         # o motor guardou listagens à frente de verdade
        self.assertGreater(motores[0].maior_guardado, 0)

    def test_publicacao_interrompida_nao_deixa_estado_andando(self):  # B30 (V6; JULG3 D9)
        self.criar("CLAUDE.md")
        for i in range(4):
            for rel in ("CLAUDE.md", "b.txt", "sub/a.txt", "sub/CLAUDE.md"):
                self.criar(f"p{i}/{rel}", f"p{i}{rel}")
        fila = self.listar(linhas=1)
        injetado = threading.Event()

        def publicar(motor, tipo, k, resposta, e):
            if injetado.is_set() or threading.current_thread().name != NOME_DA_LINHA:
                return False
            injetado.set()                                   # a primeira publicação de uma ajudante falha no meio
            s = (motor.listas if tipo else motor.exames).get(k)
            if s is not None:                                # a primeira publicação de ajudante é sempre de exame:
                s[1] = resposta                              # mexe em parte do estado (guarda o exame) e não o muda
            raise RuntimeError("falha no meio de _publicar")

        esperou = []

        def antes_de_andar(motor, partes, e):
            if not esperou:                                  # a principal só anda depois da falha injetada
                esperou.append(1)
                self.assertTrue(esperar(injetado.is_set), "nenhuma ajudante publicou")

        classe, motores = motor_de_teste(publicar=publicar, antes_de_andar=antes_de_andar)
        erro = io.StringIO()
        with contextlib.redirect_stderr(erro), self.com_motor(classe):
            res = self.rodar(lambda: self.listar(linhas=4))
        self.assertTrue(injetado.is_set())
        self.igual(res, fila)                                # a principal recebeu `_REFAZER` ou fez ela mesma
        self.assertEqual(erro.getvalue(), "")
        motor = motores[0]
        self.assertGreaterEqual(motor.falhas, 1)
        with motor.cv:
            andando = [k for tabela in (motor.exames, motor.listas) for k, s in tabela.items() if s[0] == "andando"]
            esperado = len(motor.heap) + len(motor.exames) + sum(
                1 + (len(s[2]) if s[0] == "pronto" else 0) + s[3] for s in motor.listas.values())
            guardados = motor.guardados
        self.assertEqual(andando, [])                        # nenhum estado fica `andando`
        self.assertEqual(guardados, esperado)                # as unidades da publicação interrompida voltaram

        def retratar(m):                                     # cópia das duas tabelas de estado e do guardado
            return ({k: list(s) for k, s in m.exames.items()}, {k: list(s) for k, s in m.listas.items()}, m.guardados)

        with motor.cv:                                       # R3-A3: a segunda publicação não faz nada
            retrato = retratar(motor)
            for k in list(motor.exames):
                motor._publicar(0, k, MOD._REFAZER, None)
            for k in list(motor.listas):
                motor._publicar(1, k, MOD._REFAZER, None)
            depois = retratar(motor)
        self.assertEqual(depois, retrato)
        motor.andar(("\U0010ffff",), None)                   # a limpeza tira o que sobrou
        with motor.cv:
            self.assertEqual((motor.exames, motor.listas), ({}, {}))
            self.assertEqual(motor.guardados, len(motor.heap))

        def conta(m):                                        # a mesma conta de cima, recalculada do zero
            with m.cv:
                andando = [k for tabela in (m.exames, m.listas) for k, s in tabela.items() if s[0] == "andando"]
                esperado = len(m.heap) + len(m.exames) + sum(
                    1 + (len(s[2]) if s[0] == "pronto" else 0) + s[3] for s in m.listas.values())
                return andando, esperado, m.guardados

        def segurar_ate(condicao, motivo):
            """`antes_de_andar` que segura a principal na primeira entrada até a falha injetada acontecer."""
            esperou = []

            def antes(m, partes, e):
                if not esperou:
                    esperou.append(1)
                    self.assertTrue(esperar(lambda: condicao(m)), motivo)

            return antes

        def sem_trava(classe, motores, rotulo):
            """`listar(linhas=4)` volta no prazo, igual à fila, sem saída de erro, com a falha contada, sem estado
            `andando` e sem linha viva. Se travou, solta as ajudantes que esperam (a principal presa é `daemon`)."""
            erro = io.StringIO()
            try:
                with contextlib.redirect_stderr(erro), self.com_motor(classe):
                    res = self.rodar(lambda: self.listar(linhas=4))
                self.igual(res, fila, rotulo)
                self.assertEqual(erro.getvalue(), "", rotulo)
                self.assertGreaterEqual(motores[0].falhas, 1, rotulo)
                self.assertEqual(conta(motores[0])[0], [], rotulo)
                self.assertEqual(linhas_vivas(), [], rotulo)
                return motores[0]
            finally:
                for m in motores:
                    m.parar()

        # R3-A3 com estados que existem: no fim do `listar` as tabelas costumam estar vazias, então a principal espera,
        # na primeira entrada, até as ajudantes publicarem exames e listagens `pronto` sem nada `andando`; aí, com a
        # trava presa, publica de novo cada estado e o retrato não pode mudar
        with self.subTest(caso="segunda publicação de estados prontos"):
            retratos = []

            def publicar_de_novo(m):
                with m.cv:
                    estados = [s[0] for tabela in (m.exames, m.listas) for s in tabela.values()]
                    if (m.heap or "andando" in estados or not any(s[0] == "pronto" for s in m.exames.values())
                            or not any(s[0] == "pronto" for s in m.listas.values())):
                        return False
                    antes = retratar(m)
                    for k in list(m.exames):
                        m._publicar(0, k, MOD._REFAZER, None)
                    for k in list(m.listas):
                        m._publicar(1, k, MOD._REFAZER, None)
                    retratos.append((antes, retratar(m)))
                    return True

            classe, motores = motor_de_teste(antes_de_andar=segurar_ate(publicar_de_novo, "nada ficou pronto"))
            erro = io.StringIO()
            with contextlib.redirect_stderr(erro), self.com_motor(classe):
                res = self.rodar(lambda: self.listar(linhas=4))
            self.assertEqual(len(retratos), 1)
            self.assertEqual(retratos[0][1], retratos[0][0])
            self.assertTrue(retratos[0][0][0] and retratos[0][0][1])   # havia exames e listagens para publicar
            self.igual(res, fila, "segunda publicação")
            self.assertEqual(erro.getvalue(), "")
            self.assertEqual(linhas_vivas(), [])
        # R3A-1: o primeiro `append` de `em_maos` feito por uma ajudante falha, em `_examinar` e em `_pegar_listagem`;
        # com o `append` antes de marcar `andando`, o estado fica `fila` e a principal o resolve sozinha
        for onde in ("_examinar", "_pegar_listagem"):
            with self.subTest(caso=f"append de em_maos que falha em {onde}"):
                falhou = []
                classe, motores = motor_de_teste(
                    em_maos=lambda m, metodo, lista, _o=onde, _f=falhou: (EmMaosQueFalha(lista, _f) if metodo == _o
                                                                          else lista),
                    antes_de_andar=segurar_ate(lambda m, _f=falhou: bool(_f), "o append de em_maos não falhou"))
                sem_trava(classe, motores, onde)
                self.assertTrue(falhou)
        # R3A-3: toda publicação de ajudante falha, inclusive a do `finally` de `_trabalhar` (a falha dupla)
        with self.subTest(caso="falha dupla na publicação"):
            duplas = []

            def publicar_sempre_falha(m, tipo, k, resposta_, e):
                if threading.current_thread().name != NOME_DA_LINHA:
                    return False
                if tipo == 0 and e is None:                  # só o `finally` publica exame sem o DirEntry
                    duplas.append(k)
                raise MemoryError("sem memória em toda publicação da ajudante")

            classe, motores = motor_de_teste(publicar=publicar_sempre_falha,
                                             antes_de_andar=segurar_ate(lambda m: m.falhas >= 1, "nenhuma falha"))
            sem_trava(classe, motores, "falha dupla")
            self.assertTrue(duplas)                          # a publicação do `finally` também falhou
        # R3A-4: a soma das entradas de uma listagem pronta falha no `_publicar` de verdade
        with self.subTest(caso="soma do guardado que falha na listagem pronta"):
            injetada = []
            classe, motores = motor_de_teste(antes_de_andar=segurar_ate(lambda m: bool(injetada), "nada injetado"))

            class ContaQueFalha(classe):
                """`guardados` vira propriedade: na listagem pronta que uma ajudante publica, a segunda atribuição (a
                primeira devolve a reserva) levanta MemoryError, uma vez só."""

                def _ler(self):
                    return self.__dict__["_guardados"]

                def _gravar(self, valor):
                    if self.__dict__.get("_alvo") is not None:
                        self._alvo += 1
                        if self._alvo == 2:
                            self._alvo = None
                            injetada.append(1)
                            raise MemoryError("sem memória na soma das entradas")
                    self.__dict__["_guardados"] = valor

                guardados = property(_ler, _gravar)

                def _publicar(self, tipo, k, resposta_, e):    # com a trava: `posicao` não muda até o fim
                    s = self.listas.get(k) if tipo else None
                    if (not injetada and s is not None and s[0] == "andando" and resposta_ is not MOD._REFAZER
                            and not k < self.posicao and threading.current_thread().name == NOME_DA_LINHA):
                        self._alvo = 0
                    try:
                        return super()._publicar(tipo, k, resposta_, e)
                    finally:
                        self._alvo = None

            motor = sem_trava(ContaQueFalha, motores, "conta")
            self.assertTrue(injetada)
            _, esperado, guardados = conta(motor)
            self.assertEqual(guardados, esperado)            # a falha não deixou unidade de fora
            motor.andar(("\U0010ffff",), None)
            with motor.cv:
                self.assertEqual(motor.guardados, len(motor.heap))

        def estado_de(m, tabela, chave):                     # o estado de `chave` em `m.exames` ou em `m.listas`
            with m.cv:
                s = getattr(m, tabela).get(chave)
                return None if s is None else s[0]

        def principal_esperando(motores, principal, partes):
            """A principal (`principal[0]`, a linha de `rodar`) está dentro de `threading.Condition.wait`, com `posicao`
            em `partes`? Pelos quadros de `sys._current_frames()`, como `esperando()` da sonda do revisor (R3A2-1)."""
            if not (motores and principal):
                return False
            with motores[0].cv:
                if motores[0].posicao != partes:
                    return False
            f = sys._current_frames().get(principal[0].ident)
            while f is not None:
                if f.f_code.co_name == "wait" and os.path.basename(f.f_code.co_filename) == "threading.py":
                    return True
                f = f.f_back
            return False

        def rodar_e_parar(classe, motores, fn, *outros):
            """`rodar(fn)` com o motor dublê, os `outros` patches e a saída de erro guardada; devolve (resultado, saída
            de erro). Se travou, `parar` solta a principal presa (ela é `daemon`) e as ajudantes que esperam."""
            erro = io.StringIO()
            try:
                with contextlib.ExitStack() as pilha:
                    for c in (contextlib.redirect_stderr(erro), self.com_motor(classe), *outros):
                        pilha.enter_context(c)
                    return self.rodar(fn), erro.getvalue()
            finally:
                for m in motores:
                    m.parar()

        # R3A2-1: os dois avisos de que a principal depende quando JÁ está esperando, o `notify_all` do `finally` de
        # `_trabalhar` (a ajudante falhou) e o de `_listar` (a listagem ficou pronta). A ajudante só resolve o estado
        # depois de ver a principal dentro de `Condition.wait`, parada na entrada; os 0,2 s são só a folga para as
        # outras ajudantes dormirem. Sem o aviso, ninguém acorda a principal e `rodar` estoura o prazo
        with self.subTest(caso="falha da ajudante com a principal esperando"):
            raiz, alvo = self.base / "aviso-falha" / "projects" / "p", ("node_modules", "alvo.txt")
            self.criar("CLAUDE.md", raiz=raiz)
            self.criar("node_modules/alvo.txt", raiz=raiz)
            (raiz / "pasta").mkdir()
            fila_a = MOD.listar(raiz, linhas=1, conferir_puladas=True)
            principal, viu, real_dispensa = [], [], MOD.dispensa_exame

            def ate_a_ajudante_examinar(m, partes, e):       # a principal só chega a `alvo.txt` com o exame em curso
                principal[:] = [threading.current_thread()]
                if partes == alvo:
                    self.assertTrue(esperar(lambda: estado_de(m, "exames", alvo) == "andando"),
                                    "nenhuma ajudante examinou `alvo.txt`")

            classe, motores = motor_de_teste(antes_de_andar=ate_a_ajudante_examinar)

            def dispensa_que_falha(e, partes):               # só na ajudante e só no `alvo.txt`
                if threading.current_thread().name == NOME_DA_LINHA and partes == alvo:
                    viu.append(esperar(lambda: principal_esperando(motores, principal, alvo)))
                    time.sleep(0.2)
                    raise RuntimeError("falha da ajudante com a principal esperando")
                return real_dispensa(e, partes)

            res, erro = rodar_e_parar(classe, motores, lambda: MOD.listar(raiz, linhas=2, conferir_puladas=True),
                                      mock.patch.object(MOD, "dispensa_exame", dispensa_que_falha))
            self.assertEqual(viu, [True], "a ajudante não viu a principal esperando")
            self.igual(res, fila_a, "falha da ajudante com a principal esperando")
            self.assertEqual(erro, "")
            self.assertEqual(motores[0].falhas, 1)
            self.assertEqual(linhas_vivas(), [])
        with self.subTest(caso="listagem pronta com a principal esperando"):
            raiz, chave = self.base / "aviso-listagem" / "projects" / "p", ("vazia",)
            self.criar("CLAUDE.md", raiz=raiz)
            (raiz / "vazia").mkdir()
            fila_b = MOD.listar(raiz, linhas=1)
            principal, viu = [], []

            def ate_a_ajudante_listar(m, partes, e):         # a principal só chega a `vazia` com a listagem em curso
                principal[:] = [threading.current_thread()]
                if partes == chave:
                    self.assertTrue(esperar(lambda: estado_de(m, "listas", chave) == "andando"),
                                    "nenhuma ajudante listou `vazia`")

            def publicar_com_a_principal_esperando(m, k):    # a ajudante só lista depois de a principal esperar
                if k == chave:
                    viu.append(esperar(lambda: principal_esperando([m], principal, chave)))
                    time.sleep(0.2)

            classe, motores = motor_de_teste(antes_de_andar=ate_a_ajudante_listar,
                                             antes_de_listar=publicar_com_a_principal_esperando)
            res, erro = rodar_e_parar(classe, motores, lambda: MOD.listar(raiz, linhas=2))
            self.assertEqual(viu, [True], "a ajudante não viu a principal esperando")
            self.igual(res, fila_b, "listagem pronta com a principal esperando")
            self.assertEqual(motores[0].listagens_das_ajudantes, 1)
            self.assertEqual(erro, "")
            self.assertEqual(linhas_vivas(), [])
        # R3A2-2: a guarda da limpeza de `andar` (`s[0] != "andando"`). O teto (5 itens; 4 na raiz) estoura quando a
        # principal lê `a`; a listagem de `b` já está com uma ajudante, presa até a principal passar de `b`. A principal
        # fecha o lado em `a`, passa por `b` sem pedir a listagem e chega a `c.txt`, onde a limpeza encontra `andando`.
        # Sem a guarda, o estado some e a reserva da listagem nunca volta: a conta do guardado fica acima da verdade
        with self.subTest(caso="limpeza com a listagem em curso"):
            raiz, b, tetos = self.base / "limpeza" / "projects" / "p", ("b",), {"itens": 5}
            for rel in ("CLAUDE.md", "a/f1.txt", "a/f2.txt", "a/f3.txt", "b/g.txt", "c.txt"):
                self.criar(rel, raiz=raiz)
            fila_l = MOD.listar(raiz, linhas=1, tetos=tetos)
            self.assertIn("itens", fila_l["limites_atingidos"])          # o teto cortou de verdade
            segurou, passou, em_c = [], [], []

            def passou_de_b(m):
                with m.cv:
                    return m.posicao > b

            def segurar_em_a(m, partes, e):
                if partes == ("a",):                         # a principal só lê `a` com a listagem de `b` em curso
                    self.assertTrue(esperar(lambda: bool(segurou)), "nenhuma ajudante chegou a listar `b`")
                elif partes == ("c.txt",):                   # o que a limpeza de `andar` vai encontrar
                    em_c.append(estado_de(m, "listas", b))

            def segurar_b(m, k):                             # a ajudante só lista `b` depois de a principal passar
                if k == b:
                    segurou.append(1)
                    passou.append(esperar(lambda: passou_de_b(m)))

            classe, motores = motor_de_teste(antes_de_andar=segurar_em_a, antes_de_listar=segurar_b)
            res, erro = rodar_e_parar(classe, motores, lambda: MOD.listar(raiz, linhas=2, tetos=tetos))
            self.assertEqual((segurou, passou), ([1], [True]))
            self.assertEqual(em_c, ["andando"])
            self.igual(res, fila_l, "limpeza com a listagem em curso")
            self.assertEqual(erro, "")
            self.assertEqual(linhas_vivas(), [])
            motor = motores[0]
            for momento in ("antes", "depois"):              # com o motor parado, antes e depois da limpeza final
                if momento == "depois":
                    motor.andar(("\U0010ffff",), None)
                andando, esperado, guardados = conta(motor)
                self.assertEqual(andando, [], momento)
                self.assertEqual(guardados, esperado, momento)


class _EntradaDeMentira:
    """Uma entrada de pasta que não existe no disco: só o nome e o caminho (as listagens dublês de 1.000 entradas)."""

    def __init__(self, nome, caminho):
        self.name, self.path = nome, caminho

    def is_symlink(self):
        return False

    def is_dir(self, *, follow_symlinks=True):
        return False


class TestMotorDireto(BaseLinhas):
    """O motor `_Adiantador(linhas, abriria, lado_de, teto_de, dispensa)` montado direto, com dublê de `os.scandir`:
    não passa por `percorrer` e roda nos dois sistemas (B19, B20, B22, B27 e B28; marcação DEDUZIDA, 3.1)."""

    def setUp(self):
        super().setUp()
        self.pasta = self.base / "d"
        self.pasta.mkdir()
        (self.base / "e").mkdir()
        with os.scandir(self.base) as it:
            self.entradas = {e.name: e for e in it}

    def motor(self, linhas: int = 1, dispensa=None):
        m = MOD._Adiantador(linhas, lambda partes: True, lambda partes: "itens", lambda lado: 10 ** 9, dispensa)
        self.addCleanup(m.parar)
        return m

    def mil_entradas(self, consumido: list, atraso: float = 0.0, entrou=None, liberar=None):
        """O `os.scandir` da pasta `d` devolve 1.000 entradas de mentira, uma a cada `atraso` s; `consumido` anota cada
        uma na hora em que sai. Com `liberar`, a primeira espera o `Event` (a ajudante fica presa no disco)."""
        real, alvo = os.scandir, str(self.pasta)

        @contextlib.contextmanager
        def falso(pasta):
            if os.fspath(pasta) != alvo:
                with real(pasta) as it:
                    yield it
                return

            def gerar():
                for i in range(1000):
                    if i == 0 and liberar is not None:
                        entrou.set()
                        liberar.wait(PRAZO)
                    time.sleep(atraso)
                    consumido.append(i)
                    yield _EntradaDeMentira(f"e{i:04d}", os.path.join(alvo, f"e{i:04d}"))

            yield gerar()

        return mock.patch.object(os, "scandir", falso)

    def pedir_listagem(self, m, nome: str = "d") -> None:
        m.prever((), [((nome,), self.entradas[nome])])

    @staticmethod
    def estado(m, tabela: str, chave):
        with m.cv:
            s = getattr(m, tabela).get(chave)
            return None if s is None else s[0]

    def test_parar_confere_a_cada_entrada(self):  # B19 (F4)
        consumido, m = [], self.motor()
        with self.mil_entradas(consumido, atraso=0.005):
            self.pedir_listagem(m)
            self.assertTrue(esperar(lambda: len(consumido) >= 3), "a ajudante não começou a listar")
            antes = len(consumido)
            m.parar()
            depois = len(consumido)
        self.assertLessEqual(depois - antes, 1)              # no máximo uma entrada a mais
        self.assertLess(depois, 1000)                        # a ajudante saiu antes de terminar a listagem
        self.assertEqual([t for t in m.vivas if t.is_alive()], [])

    def test_fila_com_chaves_iguais_nao_compara_dados(self):  # B20 (F3c)
        m = self.motor()
        e1, e2 = self.entradas["d"], self.entradas["e"]
        with m.cv:                                           # com a trava presa as ajudantes não tiram nada da fila
            m._por(("x",), 0, [("x",), [e1], 0])
            m._por(("x",), 0, [("x",), [e2], 0])
            m._por(("x",), 1, (Path("a"), e1))
            m._por(("x",), 1, (Path("b"), e2))
            saidas = [heapq.heappop(m.heap) for _ in range(4)]    # sem TypeError: o contador desempata antes dos dados
            m.guardados -= 4
        self.assertEqual([(s[0], s[1]) for s in saidas], [(("x",), 0)] * 2 + [(("x",), 1)] * 2)
        self.assertEqual([s[2] for s in saidas], sorted(s[2] for s in saidas))        # na ordem em que entraram
        self.assertIs(saidas[0][3][1][0], e1)
        self.assertIs(saidas[1][3][1][0], e2)

    def test_parar_espera_as_linhas(self):  # B22 (T11)
        entrou, liberar, consumido = threading.Event(), threading.Event(), []
        m = self.motor()
        self.addCleanup(liberar.set)                         # roda antes do `parar` do motor: nada fica preso
        with self.mil_entradas(consumido, atraso=0.001, entrou=entrou, liberar=liberar):
            self.pedir_listagem(m)
            self.assertTrue(entrou.wait(PRAZO), "a ajudante não chegou ao `scandir`")
            terminou = threading.Event()

            def parar():
                m.parar()
                terminou.set()

            t = threading.Thread(target=parar, daemon=True)
            t.start()
            self.assertFalse(terminou.wait(0.3))             # `parar()` espera a ajudante presa: join sem prazo
            self.assertTrue(m.vivas[0].is_alive())
            liberar.set()
            self.assertTrue(terminou.wait(PRAZO), "parar() não voltou depois de a ajudante ser liberada")
        t.join(PRAZO)
        self.assertEqual([x for x in m.vivas if x.is_alive()], [])

    def test_contadores_so_de_medida(self):  # B27 (V4)
        pasta = self.base / "vinte"
        pasta.mkdir()
        for i in range(20):
            (pasta / f"f{i:02d}.txt").write_text("x", encoding="utf-8")
        with os.scandir(pasta) as it:
            entradas = sorted(it, key=lambda e: e.name, reverse=True)       # a listagem de `percorrer`: decrescente
        filhas = [(("vinte", e.name), e) for e in entradas]
        m = self.motor(linhas=2)
        m.prever(("vinte",), filhas)
        self.assertTrue(esperar(lambda: m.exames_das_ajudantes >= 1), "nenhuma ajudante examinou")
        for partes, e in reversed(filhas):                   # a principal, na ordem crescente
            r = m.andar(partes, e)
            if r is None or r is MOD._REFAZER:
                m.exames_pela_principal += 1                 # como faz `percorrer`
        m.parar()
        self.assertEqual(m.exames_das_ajudantes + m.exames_pela_principal, 20)    # as entradas pedidas
        self.assertEqual((m.listagens_pela_principal, m.listagens_das_ajudantes), (1, 0))
        for nome in CONTADORES:
            valor = getattr(m, nome)
            self.assertTrue(isinstance(valor, int) and not isinstance(valor, bool) and valor >= 0, nome)
        # nenhum contador entra no resultado de `listar`, nem existe fora do motor
        self.criar("CLAUDE.md")
        self.criar("a/CLAUDE.md")
        res = self.rodar(lambda: self.listar(linhas=2))
        texto = json.dumps(res)
        for nome in CONTADORES:
            self.assertNotIn(nome, texto)
            self.assertFalse(hasattr(MOD, nome))
        self.igual(res, self.listar(linhas=1))

    def test_fechar_para_a_listagem_do_lado_estourado(self):  # B28
        consumido, m = [], self.motor()
        with self.mil_entradas(consumido, atraso=0.003):
            self.pedir_listagem(m)
            self.assertTrue(esperar(lambda: len(consumido) >= 3), "a ajudante não começou a listar")
            m.fechar("itens")                                # o teto daquele lado estourou
            self.assertTrue(esperar(lambda: self.estado(m, "listas", ("d",)) == "refazer"),
                            "a listagem não virou `refazer`")
            parada = len(consumido)
            time.sleep(0.05)
            self.assertEqual(len(consumido), parada)         # parou na próxima entrada
            with m.cv:
                self.assertEqual(m.listas[("d",)][3], 0)     # a reserva voltou
            # `_publicar` não pede mais listagem daquele lado: o exame de `e` sai e nenhum pedido nasce
            m.prever((), [(("e",), self.entradas["e"])])
            self.assertTrue(esperar(lambda: exame_feito(m, ("e",))), "a ajudante não examinou `e`")
            with m.cv:
                self.assertNotIn(("e",), m.listas)
                andando = [k for t in (m.exames, m.listas) for k, s in t.items() if s[0] == "andando"]
            self.assertEqual(andando, [])                    # nenhum estado fica `andando`
        m.andar(("zz",), None)                               # os estados que sobram saem pela limpeza
        with m.cv:
            self.assertEqual((m.exames, m.listas), ({}, {}))
            self.assertEqual(m.guardados, len(m.heap))       # as unidades voltaram


@unittest.skipUnless(WINDOWS, MOTIVO_WINDOWS)
class TestNoWindows(BaseLinhas):
    def test_no_windows_linhas_nao_cria_linha(self):  # B23
        for rel in ("CLAUDE.md", "a/CLAUDE.md", "a/b.txt", "c/d.txt", "c/AGENTS.md"):
            self.criar(rel)
        fila = self.listar(linhas=1)
        antes, vistas, real = sorted(t.name for t in threading.enumerate()), [], MOD.ler

        def ler_espiando(*a, **k):
            vistas.append(len(linhas_vivas()))
            return real(*a, **k)

        with mock.patch.object(MOD, "ler", ler_espiando):
            res = self.listar(linhas=8)
        self.assertEqual(sorted(t.name for t in threading.enumerate()), antes)    # nenhuma linha nasceu
        self.assertTrue(vistas)
        self.assertEqual(set(vistas), {0})                   # nem durante a varredura
        self.igual(res, fila)


@unittest.skipUnless(LINUX, MOTIVO_LINUX)
@unittest.skipUnless(PODE_LIGAR, SEM_LIGACAO_AQUI)
class TestRetratoDeAntes(BaseLinhas):
    """A janela aceita (V1) e o exame novo da principal (V2, R5): o motor devolve um exame velho e a principal não
    julga com ele."""

    def projeto(self, nome: str) -> tuple:
        raiz = self.base / nome / "projects" / "p"
        fora = self.base / nome / "fora"
        raiz.mkdir(parents=True)
        fora.mkdir()
        return raiz, fora

    def retrato_de_antes(self, pkg: Path, destino: Path, guardada: Path):
        """O dublê de V1 (parte 2, 5(b)): `andar` chama o de verdade e devolve o `os.lstat` de antes da troca; `lista`
        chama o de verdade (para manter as contas), faz o `lstat` vizinho e o `scandir` (a listagem de antes), troca
        `src/pkg` por uma ligação para `destino` e devolve `(vizinho, entradas)`."""
        trocou = []

        def resposta(motor, partes, e, r):
            return os.lstat(pkg) if partes == ("src", "pkg") and not trocou else r

        def depois_de_lista(motor, partes, e, r):
            if partes != ("src", "pkg") or trocou:
                return r
            viz = os.lstat(pkg)
            with os.scandir(pkg) as it:
                entradas = list(it)
            os.rename(pkg, guardada)
            os.symlink(destino, pkg, target_is_directory=True)
            trocou.append(1)
            return viz, entradas

        classe, _ = motor_de_teste(resposta=resposta, depois_de_lista=depois_de_lista)
        return classe, trocou

    def test_pasta_trocada_por_ligacao_depois_da_listagem_adiantada(self):  # B24 (V1, janela aceita)
        raiz, fora = self.projeto("com-instrucao")
        for rel, texto in (("src/pkg/a.py", "a"), ("src/pkg/CLAUDE.md", "da pasta"),
                           ("src/pkg/sub/CLAUDE.md", "da sub")):
            self.criar(rel, texto, raiz=raiz)
        for rel, texto in (("x/a.py", "a de fora"), ("x/CLAUDE.md", "de fora"), ("x/sub/CLAUDE.md", "de fora sub")):
            self.criar(rel, texto, raiz=fora)
        pkg = raiz / "src" / "pkg"
        classe, trocou = self.retrato_de_antes(pkg, fora / "x", self.base / "guardada")
        abertos = []
        with self.com_motor(classe), espiar(os, "open", abertos):
            res = self.rodar(lambda: MOD.listar(raiz, linhas=4))           # nenhuma exceção sai de `listar`
        self.assertTrue(trocou)
        motivos = {(i["caminho"], i["motivo"]) for i in res["nao_lidos"]}
        self.assertIn(("src/pkg/CLAUDE.md", "ilegível: Trocado"), motivos)
        self.assertIn(("src/pkg/sub/CLAUDE.md", "ilegível: Trocado"), motivos)
        self.assertFalse(res["completo"])
        de_fora = {sha("a de fora"), sha("de fora"), sha("de fora sub")}
        self.assertEqual([i for tipo in res["itens"].values() for i in tipo if i["sha256"] in de_fora], [])
        # nenhum arquivo foi aberto pelo caminho trocado nem fica sob a pasta de fora
        self.assertEqual([c for c in abertos if c.startswith((str(pkg) + "/", str(fora)))], [])
        # segundo caso (JULG3 D3): sem instrução em `src/pkg`; só a lista de itens e a de ligações, sem as contagens
        raiz, fora = self.projeto("sem-instrucao")
        self.criar("CLAUDE.md", "raiz", raiz=raiz)
        for rel in ("src/pkg/a.py", "src/pkg/sub/b.py"):
            self.criar(rel, raiz=raiz)
        for rel in ("x/a.py", "x/sub/b.py"):
            self.criar(rel, "de fora", raiz=fora)
        pkg = raiz / "src" / "pkg"
        classe, trocou = self.retrato_de_antes(pkg, fora / "x", self.base / "guardada2")
        with self.com_motor(classe):
            res = self.rodar(lambda: MOD.listar(raiz, linhas=4))
        self.assertTrue(trocou)
        # comportamento ACEITO: a ligação não é vista nesta abertura (a próxima abertura a vê)
        self.assertEqual({tipo: self.caminhos(res, tipo) for tipo in res["itens"] if res["itens"][tipo]},
                         {"instrucoes": ["CLAUDE.md"]})
        self.assertEqual(res["ligacoes_nao_seguidas"], [])

    def caso_de_v2(self, nome: str, alvo: tuple, montar, mudar, tarde: bool = False, **opcoes) -> tuple:
        """Monta o disco, tira o exame velho (o `os.lstat` da entrada), muda o disco (antes da rodada, ou, com `tarde`,
        no momento em que o dublê de `andar` devolve o velho: a entrada ainda consta da listagem) e roda com o dublê
        que devolve o velho na primeira chamada da entrada. O REGISTRO único e em ordem espia só `os.lstat`,
        `ligacao_conferida` e `ligacao_do_projeto`. Devolve (resultado, eventos da entrada, o que o registro tem
        dela)."""
        raiz, fora = self.projeto(nome)
        montar(raiz, fora)
        caminho = raiz.joinpath(*alvo)
        velho = os.lstat(caminho)
        if not tarde:
            mudar(raiz, fora)
        registro, usado, real, real_do_projeto = [], [], MOD.ligacao_conferida, MOD.ligacao_do_projeto

        def conferida(c, *a, **k):
            registro.append(("conferida", str(c), threading.current_thread()))
            return real(c, *a, **k)

        def do_projeto(partes, *a, **k):
            registro.append(("do_projeto", str(raiz.joinpath(*partes)), threading.current_thread()))
            return real_do_projeto(partes, *a, **k)

        def resposta(motor, partes, e, r):
            if partes == alvo and not usado:
                usado.append(1)
                if tarde:
                    mudar(raiz, fora)
                return velho
            return r

        classe, _ = motor_de_teste(resposta=resposta)
        with espiar_lstat(registro), mock.patch.object(MOD, "ligacao_conferida", conferida), \
                mock.patch.object(MOD, "ligacao_do_projeto", do_projeto), self.com_motor(classe):
            res = self.rodar(lambda: MOD.listar(raiz, conferir_puladas=True, linhas=4, **opcoes))
        self.assertTrue(usado)
        eventos = [(tipo, t.name) for tipo, c, t in registro if c == str(caminho)]
        primeira = next((i for i, (tipo, _) in enumerate(eventos) if tipo in ("conferida", "do_projeto")), None)
        if primeira is not None:              # só de ORDEM: o julgamento vem depois de um `os.lstat` da principal
            self.assertTrue(any(tipo == "lstat" and quem == "teste-linhas" for tipo, quem in eventos[:primeira]),
                            eventos)
        return res, eventos, [tipo for tipo, _ in eventos]

    def test_ligacao_julgada_so_com_exame_novo_da_principal(self):  # B25 (V2)
        # (a) ligação aceita pela regra de hoje vira pasta com uma skill: a skill entra e a ligação não é contada
        def montar_a(raiz, fora):
            self.criar("node_modules/a/lib/x.js", raiz=raiz)
            self.ligar("node_modules/a/lib64", "lib", True, raiz=raiz)

        def mudar_a(raiz, fora):
            os.unlink(raiz / "node_modules" / "a" / "lib64")
            self.criar("node_modules/a/lib64/.claude/skills/x/SKILL.md", SKILL_MD.format("x"), raiz=raiz)

        with self.subTest(caso="a"):
            res, eventos, tipos = self.caso_de_v2("a", ("node_modules", "a", "lib64"), montar_a, mudar_a)
            self.assertIn("node_modules/a/lib64/.claude/skills/x/SKILL.md", self.caminhos(res, "skills"))
            self.assertEqual(res["conferidas"]["ligacoes"], 0)
            self.assertEqual(res["ligacoes_nao_seguidas"], [])
            self.assertEqual(res["nao_lidos"], [])
            self.assertIn(("lstat", "teste-linhas"), eventos)   # o exame novo da principal

        def julgada_depois_do_exame_novo(eventos):
            """Há pelo menos um julgamento (`ligacao_do_projeto` ou `ligacao_conferida`) depois de um `os.lstat` da
            principal."""
            exame = next((i for i, ev in enumerate(eventos) if ev == ("lstat", "teste-linhas")), None)
            self.assertIsNotNone(exame, eventos)
            self.assertTrue(any(tipo in ("conferida", "do_projeto") for tipo, _ in eventos[exame + 1:]), eventos)

        # (b) a ligação `node_modules` da família I que passa a apontar para fora: lacuna com o motivo `fora`
        def montar_b(raiz, fora):
            self.criar("node_modules/pkg/index.js", raiz=raiz)
            self.ligar("app/node_modules", "../node_modules", True, raiz=raiz)

        def mudar_b(raiz, fora):
            os.unlink(raiz / "app" / "node_modules")
            os.symlink(fora, raiz / "app" / "node_modules", target_is_directory=True)

        with self.subTest(caso="b"):
            res, eventos, tipos = self.caso_de_v2("b", ("app", "node_modules"), montar_b, mudar_b,
                                                  ligacoes_do_projeto=True)
            self.assertEqual(res["ligacoes_nao_seguidas"], ["app/node_modules"])
            self.assertEqual(res["motivos_das_ligacoes"], {
                "app/node_modules": "o alvo, ou um salto da cadeia, fica fora do projeto (não examinado)"})
            self.assertEqual(res["ligacoes_aceitas"], [])
            julgada_depois_do_exame_novo(eventos)
        # (c) ligação para fora (recusada) vira arquivo comum: nenhuma lacuna
        def montar_c(raiz, fora):
            self.criar("x/a.txt", raiz=raiz)
            self.ligar("x/out", fora, True, raiz=raiz)

        def mudar_c(raiz, fora):
            os.unlink(raiz / "x" / "out")
            self.criar("x/out", "agora é arquivo comum", raiz=raiz)

        with self.subTest(caso="c"):
            res, eventos, tipos = self.caso_de_v2("c", ("x", "out"), montar_c, mudar_c)
            self.assertEqual(res["ligacoes_nao_seguidas"], [])
            self.assertEqual(res["nao_lidos"], [])
            self.assertTrue(res["completo"], res)
            self.assertIn(("lstat", "teste-linhas"), eventos)
        # (d) ligação que some: calada (some depois da listagem, quando a principal recebe o exame velho)
        with self.subTest(caso="d"):
            res, eventos, tipos = self.caso_de_v2("d", ("x", "out"), montar_c,
                                                  lambda raiz, fora: os.unlink(raiz / "x" / "out"), tarde=True)
            self.assertEqual(res["ligacoes_nao_seguidas"], [])
            self.assertEqual(res["nao_lidos"], [])
            self.assertTrue(res["completo"], res)
            self.assertIn(("lstat", "teste-linhas"), eventos)
        # (e) arquivo sem tipo de inventário que vira ligação para fora: a ligação NÃO é registrada e o inventário
        # sai completo. É o comportamento aceito (parte 2, 5(b): janela do exame adiantado, limitada por
        # MAXIMO_ADIANTADO; a próxima abertura vê a mudança) e fica escrito aqui.
        def montar_e(raiz, fora):
            self.criar("CLAUDE.md", "raiz", raiz=raiz)
            self.criar("docs/notas.txt", "notas", raiz=raiz)
            self.criar("dentro/CLAUDE.md", "de fora", raiz=fora)

        def mudar_e(raiz, fora):
            os.unlink(raiz / "docs" / "notas.txt")
            os.symlink(fora, raiz / "docs" / "notas.txt", target_is_directory=True)

        with self.subTest(caso="e"):
            res, eventos, tipos = self.caso_de_v2("e", ("docs", "notas.txt"), montar_e, mudar_e)
            self.assertEqual(res["ligacoes_nao_seguidas"], [])
            self.assertTrue(res["completo"], res)
            self.assertEqual(self.caminhos(res, "instrucoes"), ["CLAUDE.md"])
            self.assertNotIn("conferida", tipos)             # nenhum julgamento de ligação
            self.assertNotIn("do_projeto", tipos)
        # (f) a entrada é uma ligação para fora e o dublê devolve um exame velho de PASTA: lacuna com o motivo `fora`,
        # nenhuma listagem pelo caminho dela e nada de fora no inventário
        def montar_f(raiz, fora):
            self.criar("x/pasta/a.txt", "de dentro", raiz=raiz)
            self.criar("CLAUDE.md", "de fora", raiz=fora)

        def mudar_f(raiz, fora):
            os.rename(raiz / "x" / "pasta", raiz.parent.parent / "pasta-guardada")
            os.symlink(fora, raiz / "x" / "pasta", target_is_directory=True)

        listados, real_scandir = [], os.scandir

        def scandir_espiao(p=".", *a, **k):        # aceita o descritor inteiro (a regra lista por descritor)
            try:
                listados.append(os.readlink(f"/proc/self/fd/{p}") if isinstance(p, int) else os.fsdecode(os.fspath(p)))
            except OSError:
                listados.append(repr(p))
            return real_scandir(p, *a, **k)

        with self.subTest(caso="f"):
            with mock.patch.object(os, "scandir", scandir_espiao):
                res, eventos, tipos = self.caso_de_v2("f", ("x", "pasta"), montar_f, mudar_f,
                                                      ligacoes_do_projeto=True)
            raiz, fora = self.base / "f" / "projects" / "p", self.base / "f" / "fora"
            self.assertTrue(os.path.islink(raiz / "x" / "pasta"))
            self.assertEqual(res["ligacoes_nao_seguidas"], ["x/pasta"])
            self.assertEqual(res["motivos_das_ligacoes"],
                             {"x/pasta": "o alvo, ou um salto da cadeia, fica fora do projeto (não examinado)"})
            self.assertEqual(res["ligacoes_aceitas"], [])
            self.assertTrue(listados)                       # controle: o espião viu listagens
            pela_ligacao = str(raiz / "x" / "pasta")
            self.assertEqual([c for c in listados if c == pela_ligacao or c.startswith(pela_ligacao + "/")
                              or c == str(fora) or c.startswith(str(fora) + "/")], [])
            self.assertEqual([i for tipo in res["itens"].values() for i in tipo if i["sha256"] == sha("de fora")], [])
            self.assertEqual(self.caminhos(res, "instrucoes"), [])
            julgada_depois_do_exame_novo(eventos)
        # (g) a entrada é uma ligação da família II para dentro, que vira ligação para fora depois do exame velho: o
        # exame velho é de LIGAÇÃO, e só a linha de D12 (o exame novo da principal) faz o julgamento vir depois dele.
        # Em (f) o exame velho é de pasta e quem barra a troca é o R4; a ordem com a linha de D12 é provada em (b) e
        # (g).
        def montar_g(raiz, fora):
            self.criar("x/pasta/a.txt", "de dentro", raiz=raiz)
            self.criar("CLAUDE.md", "de fora", raiz=fora)
            self.ligar("x/lk", "pasta", True, raiz=raiz)

        def mudar_g(raiz, fora):
            os.unlink(raiz / "x" / "lk")
            os.symlink(fora, raiz / "x" / "lk", target_is_directory=True)

        with self.subTest(caso="g"):
            res, eventos, tipos = self.caso_de_v2("g", ("x", "lk"), montar_g, mudar_g, ligacoes_do_projeto=True)
            self.assertEqual(res["ligacoes_nao_seguidas"], ["x/lk"])
            self.assertEqual(res["motivos_das_ligacoes"],
                             {"x/lk": "o alvo, ou um salto da cadeia, fica fora do projeto (não examinado)"})
            self.assertEqual(res["ligacoes_aceitas"], [])
            julgada_depois_do_exame_novo(eventos)

    def test_git_confiavel_com_exame_adiantado_volta_para_a_pilha(self):  # B29 (R5 (b))
        raiz, fora = self.projeto("git")
        self.criar("CLAUDE.md", "raiz", raiz=raiz)
        self.criar(".git/HEAD", "ref: refs/heads/main", raiz=raiz)
        self.criar("dentro/CLAUDE.md", "de fora", raiz=fora)
        velho = os.lstat(raiz / ".git")                      # o exame de PASTA, de antes de trocar `.git`
        os.rename(raiz / ".git", self.base / "git-guardada")
        os.symlink(fora, raiz / ".git", target_is_directory=True)
        usado, registro = [], []

        def resposta(motor, partes, e, r):
            if partes == (".git",) and not usado:
                usado.append(1)
                return velho
            return r

        classe, _ = motor_de_teste(resposta=resposta)
        with espiar_lstat(registro), self.com_motor(classe):
            res = self.rodar(lambda: MOD.listar(raiz, git_da_raiz_confiavel=True, linhas=8))
        self.assertTrue(usado)
        fila = MOD.listar(raiz, git_da_raiz_confiavel=True, linhas=1)
        self.igual(res, fila, "depois da troca")
        self.assertEqual(res["ligacoes_nao_seguidas"], [".git"])       # julgada e registrada, não pulada calada
        self.assertEqual(self.caminhos(res, "instrucoes"), ["CLAUDE.md"])   # nada de fora entra no resultado
        self.assertTrue(any(c == str(raiz / ".git") and t.name == "teste-linhas" for _, c, t in registro))
