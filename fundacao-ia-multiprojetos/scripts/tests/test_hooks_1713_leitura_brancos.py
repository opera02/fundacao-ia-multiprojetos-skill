"""1.7.13, passo S: o guarda de leitura (`assets/hooks/guarda_leitura.py`) julga o caminho que o programa abre.

O Claude Code passa o `file_path` do Read, o `path` do Grep e do Glob e o trecho literal de um padrão ABSOLUTO do Glob
por `expandPath` antes de abrir: `trim()` do JavaScript (os brancos das duas pontas), `~` e `~/x` viram a casa (e só
esses: `~nome/x` é um nome relativo), absoluto por `path.normalize` e relativo por `path.resolve(base, ...)`. O hook
recebe o `path` do Grep e do Glob cru; por isso julga também o caminho aparado, dobra o nome terminado em branco como
ponto e espaço e julga o que começa com `~` como a casa e como nome relativo (nega quem alcançar numa das leituras).
O padrão absoluto do Glob vale também como o programa o abre (revisão R1, F1 a F3): o trecho literal aparado, com o
`..` resolvido pelo texto, é a pasta da busca, e o resto vai ao ripgrep como `--glob` (sem barra, desce).

Fundação fictícia em pasta temporária (a `_Base` de test_hooks_1710_leitura.py, com `projects/juridico-lab/data`); os
brancos vêm da constante do hook (`BRANCOS`); onde a casa importa, `os.path.expanduser` é trocado por dublê (o teste
não depende dos usuários da máquina).
"""

from __future__ import annotations

import json
import os
import unittest
from unittest import mock

from apoio import criar_ligacao_dir
from test_hooks_1710 import ferramenta, rodar
from test_hooks_1710_leitura import HOOK
from test_hooks_1710_leitura import _Base as _BaseLeitura

# O `trim()` do JavaScript tira WhiteSpace e LineTerminator do ECMAScript: estes 25 pontos de código.
TRIM_DO_JS = [0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x20, 0xA0, 0x1680, *range(0x2000, 0x200B), 0x2028, 0x2029, 0x202F,
              0x205F, 0x3000, 0xFEFF]
SO_DO_PYTHON = [0x1C, 0x1D, 0x1E, 0x1F, 0x85]  # o `str.strip()` do Python também tira; o `trim()` do JS, não
ESPACO_JS_DE_HOJE = "[\t\n\x0b\x0c\r \xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]+"  # o `\s` do JS
B = chr(92)  # barra invertida
VOLUME = "Volume{00000000-0000-0000-0000-000000000000}"
REDE = (B * 2 + "srv" + B + "c$" + B + "x", B * 2 + "?" + B + "UNC" + B + "srv" + B + "c$" + B + "x",
        B * 2 + "?" + B + VOLUME + B + "x")
ROTULOS = {"state": "state/ da fundação", "outro projeto": "outro projeto",
           "dados": "pasta de dados (FUNDACAO_SEM_DADOS=1)"}


class _BaseBrancos(_BaseLeitura):
    def setUp(self):
        super().setUp()
        (self.jur / "data").mkdir()
        # Contra um hook sem a constante (o de antes do passo S), a lista deste arquivo: o teste roda antes e depois.
        self.brancos = getattr(self.m, "BRANCOS", "".join(map(chr, TRIM_DO_JS + SO_DO_PYTHON)))
        self.cwds = (self.raiz, self.jur)
        self.zonas = {"state": (self.raiz / "state", {}), "outro projeto": (self.rev, {}),
                      "dados": (self.jur / "data", {"FUNDACAO_SEM_DADOS": "1"})}

    def casos(self):
        """(branco, rótulo da zona, pasta da zona, ambiente a mais, cwd) para cada branco, zona e pasta atual."""
        for branco in self.brancos:
            for rotulo, (zona, env) in self.zonas.items():
                for cwd in self.cwds:
                    yield branco, rotulo, zona, env, cwd

    def dubl(self, casa: os.PathLike, casa_de_nome: os.PathLike):
        """`os.path.expanduser` de mentira: `~` e `~/x` vão para `casa`; `~nome/x`, para `casa_de_nome`."""
        original = os.path.expanduser

        def expanduser(texto):
            if not isinstance(texto, str) or not texto.startswith("~"):
                return original(texto)
            corte = min((i for i in (texto.find("/"), texto.find(B)) if i >= 0), default=len(texto))
            return str(casa_de_nome if corte > 1 else casa) + texto[corte:]

        return mock.patch.object(self.m.os.path, "expanduser", expanduser)


class BrancosNasPontas(_BaseBrancos):
    def test_branco_no_comeco_do_path_nega(self):
        for branco, rotulo, zona, env, cwd in self.casos():
            for tool, entrada in (("Grep", {"pattern": "x"}), ("Glob", {"pattern": "*.md"})):
                with self.subTest(branco=hex(ord(branco)), zona=rotulo, cwd=cwd.name, ferramenta=tool):
                    self.assertEqual(self.decide(tool, cwd=cwd, env=env, path=branco + str(zona), **entrada), "deny")

    def test_branco_no_fim_do_path_nega(self):
        for branco, rotulo, zona, env, cwd in self.casos():
            for tool, entrada in (("Grep", {"pattern": "x"}), ("Glob", {"pattern": "*.md"})):
                with self.subTest(branco=hex(ord(branco)), zona=rotulo, cwd=cwd.name, ferramenta=tool):
                    self.assertEqual(self.decide(tool, cwd=cwd, env=env, path=str(zona) + branco, **entrada), "deny")

    def test_branco_antes_da_barra_do_curinga_no_padrao_absoluto_nega(self):
        for branco, rotulo, zona, env, cwd in self.casos():
            with self.subTest(branco=hex(ord(branco)), zona=rotulo, cwd=cwd.name):
                self.assertEqual(self.decide("Glob", cwd=cwd, env=env, pattern=zona.as_posix() + branco + "/*"),
                                 "deny")

    def test_padrao_absoluto_do_glob_vale_como_o_programa_o_abre(self):
        # S03b (revisão R1-F1): o programa apara o trecho literal do padrão absoluto (até a última barra antes do
        # primeiro curinga) e resolve o `..` pelo texto; um nome só de brancos, `.`+branco e `..`+branco somem ali.
        # Cada branco sozinho, repetido e misturado com o espaço; RG-1: `<meu>/<branco>/../../<outro>/*`, o espaço
        # inclusive (o `_dividir` descarta o nome ` ` e o `..` subia um nível a mais: furo RG-6).
        raiz, meu = self.raiz.as_posix(), self.jur.as_posix()
        for branco in self.brancos:
            for b in (branco, branco * 2, branco + " ", " " + branco * 2 + " "):
                for padrao, rotulo, env in ((f"{raiz}/{b}/*", "state", {}), (f"{raiz}/{b}/**/*", "state", {}),
                                            (f"{raiz}/.{b}/*", "state", {}), (f"{raiz}/x/..{b}/*", "state", {}),
                                            (f"{meu}/..{b}/*", "outro projeto", {}),
                                            (f"{meu}/{b}/../../reversa-lab/*", "outro projeto", {}),
                                            (f"{meu}/{b}/*", "dados", {"FUNDACAO_SEM_DADOS": "1"})):
                    for cwd in self.cwds:
                        with self.subTest(branco=[hex(ord(c)) for c in b], zona=rotulo, cwd=cwd.name, padrao=padrao):
                            self.assertEqual(self.decide("Glob", cwd=cwd, env=env, pattern=padrao), "deny")
                for padrao in (f"{meu}/{b}/*", f"{raiz}/registry/{b}/*.md", f"{meu}/minutas/..{b}/*.md"):
                    with self.subTest(branco=[hex(ord(c)) for c in b], padrao=padrao, esperado="sem_decisao"):
                        self.assertEqual(self.decide("Glob", cwd=self.jur, pattern=padrao), "sem_decisao")

    def test_componente_descartado_antes_de_ponto_ponto_no_padrao_absoluto_nega(self):
        # S03c (revisão R1-F2): ` `, `...` e `. .` são nomes para o `normalize` do programa; o `..` seguinte volta só
        # eles. O `_dividir` os descarta, e o `..` subia um nível a mais.
        raiz, meu = self.raiz.as_posix(), self.jur.as_posix()
        for nome in (" ", "  ", "...", ". .", " .", ".. "):
            for padrao, rotulo in ((f"{raiz}/registry/{nome}/../../state/*", "state"),
                                   (f"{raiz}/{nome}/../state/*", "state"),
                                   (f"{meu}/{nome}/../../reversa-lab/*", "outro projeto")):
                for cwd in self.cwds:
                    with self.subTest(nome=nome, zona=rotulo, cwd=cwd.name, padrao=padrao):
                        self.assertEqual(self.decide("Glob", cwd=cwd, pattern=padrao), "deny")

    def test_resto_sem_barra_do_padrao_absoluto_desce_como_o_relativo(self):
        # S03d (revisão R1-F3): o resto do padrão absoluto vai ao ripgrep como `--glob`; sem barra, casa o nome em
        # qualquer nível (desce), como o padrão relativo sem pasta (E9).
        raiz, meu = self.raiz.as_posix(), self.jur.as_posix()
        for cwd in self.cwds:
            for padrao, env in ((f"{raiz}/*.txt", {}), (f"{raiz}/*.json", {}), (f"{raiz}/a*", {}),
                                (f"{raiz}/{{a,b}}.txt", {}), (f"{self.base.as_posix()}/*", {}),
                                (f"{meu}/*.txt", {"FUNDACAO_SEM_DADOS": "1"})):
                with self.subTest(cwd=cwd.name, padrao=padrao, env=env):
                    self.assertEqual(self.decide("Glob", cwd=cwd, env=env, pattern=padrao), "deny")
            for padrao in (f"{meu}/*.md", f"{meu}/minutas/*.md", f"{raiz}/registry/*.md"):
                with self.subTest(cwd=cwd.name, padrao=padrao, esperado="sem_decisao"):
                    self.assertEqual(self.decide("Glob", cwd=cwd, env={"FUNDACAO_SEM_DADOS": "1"} if "minutas" in
                                                 padrao else {}, pattern=padrao), "sem_decisao")

    def test_padrao_absoluto_de_uso_normal_segue(self):
        # Controles da volta de conserto: a pasta da busca do programa não é mãe de zona, então nada a negar.
        raiz, meu, fora = self.raiz.as_posix(), self.jur.as_posix(), (self.base / "fora").as_posix()
        sem_dados = {"FUNDACAO_SEM_DADOS": "1"}
        for cwd in self.cwds:
            for padrao, env in ((f"{meu}/src/*.py", {}), (f"{meu}/src/*.py", sem_dados), (f"{meu}/src/**/*.py", {}),
                                (f"{meu}/src/**/*.py", sem_dados), (f"{meu}/minutas/*.md", sem_dados),
                                (f"{meu}/*.txt", {}), (f"{meu}/**/*.txt", {}), (f"{raiz}/registry/*.json", {}),
                                (f"{raiz}/registry/**/*.json", {}), (f"{fora}/*.md", {}), (f"{fora}/**/*", sem_dados)):
                with self.subTest(cwd=cwd.name, padrao=padrao, env=env):
                    self.assertEqual(self.decide("Glob", cwd=cwd, env=env, pattern=padrao), "sem_decisao")

    def test_branco_nas_pontas_de_caminho_permitido_segue(self):
        # Prova de que não nega a mais do que deve: o próprio projeto, registry/ e uma pasta fora da raiz.
        for branco in self.brancos:
            for pasta in (self.jur, self.raiz / "registry", self.base / "fora"):
                for cwd in self.cwds:
                    for texto, arquivo in ((branco + str(pasta), branco + str(pasta / "a.md")),
                                           (str(pasta) + branco, str(pasta / "a.md") + branco)):
                        for tool, entrada in (("Read", {"file_path": arquivo}),
                                              ("Grep", {"pattern": "x", "path": texto}),
                                              ("Glob", {"pattern": "*.md", "path": texto})):
                            with self.subTest(branco=hex(ord(branco)), pasta=pasta.name, cwd=cwd.name, entrada=entrada):
                                self.assertEqual(self.decide(tool, cwd=cwd, **entrada), "sem_decisao")

    @unittest.skipUnless(os.name == "nt", "caminho de rede ou de dispositivo: só no Windows")
    def test_branco_no_comeco_de_caminho_de_rede_nega_no_windows(self):
        for branco in self.brancos:
            for alvo in REDE:
                for tool, entrada in (("Read", {"file_path": branco + alvo}),
                                      ("Grep", {"pattern": "x", "path": branco + alvo}),
                                      ("Glob", {"pattern": "*.md", "path": branco + alvo})):
                    with self.subTest(branco=hex(ord(branco)), alvo=alvo, ferramenta=tool):
                        self.assertEqual(self.decide(tool, cwd=self.jur, **entrada), "deny")

    def test_read_com_branco_nas_pontas_se_chegasse_cru(self):
        # Robustez: hoje o programa entrega ao hook o `file_path` do Read já aparado (backfillObservableInput).
        for branco, rotulo, zona, env, cwd in self.casos():
            for alvo in (branco + str(zona / "a.txt"), str(zona / "a.txt") + branco, branco + str(zona) + branco):
                with self.subTest(branco=hex(ord(branco)), zona=rotulo, cwd=cwd.name, alvo=alvo):
                    self.assertEqual(self.decide("Read", cwd=cwd, env=env, file_path=alvo), "deny")

    def test_path_so_de_brancos_vale_como_a_pasta_atual(self):
        for branco in self.brancos:
            for brancos in (branco, branco * 2 + " "):
                with self.subTest(brancos=[hex(ord(c)) for c in brancos]):
                    self.assertEqual(self.decide("Glob", cwd=self.raiz, path=brancos, pattern="state/*"), "deny")
                    self.assertEqual(self.decide("Grep", cwd=self.raiz, path=brancos, pattern="x", glob="state/*"),
                                     "deny")
                    self.assertEqual(self.decide("Glob", cwd=self.jur, path=brancos, pattern="*.md"), "sem_decisao")
                    self.assertEqual(self.decide("Grep", cwd=self.jur, path=brancos, pattern="x", glob="*.md"),
                                     "sem_decisao")

    def test_nome_terminado_em_branco_dobra_como_ponto_e_espaco(self):
        for branco in self.brancos:
            for alvo, esperado in ((str(self.raiz / "state") + branco + "/x", "deny"),
                                   (str(self.rev) + branco + "/x", "deny"),
                                   (str(self.raiz / "stateX") + branco, "sem_decisao"),
                                   (str(self.raiz / "registry") + branco + "/x", "sem_decisao")):
                with self.subTest(branco=hex(ord(branco)), alvo=alvo):
                    self.assertEqual(self.decide("Read", file_path=alvo), esperado)
                    self.assertEqual(self.decide("Grep", cwd=self.jur, pattern="x", path=alvo), esperado)

    def test_a_constante_cobre_o_trim_do_javascript(self):
        self.assertEqual(len(TRIM_DO_JS), 25)
        brancos = self.m.BRANCOS
        for codigo in TRIM_DO_JS + SO_DO_PYTHON:
            with self.subTest(codigo=hex(codigo)):
                self.assertIn(chr(codigo), brancos)
        self.assertEqual(set(brancos), {chr(c) for c in TRIM_DO_JS + SO_DO_PYTHON})
        do_python = {chr(c) for c in range(0x110000) if chr(c).isspace()}  # o que o `str.strip()` tira
        self.assertEqual(do_python - {chr(c) for c in TRIM_DO_JS}, {chr(c) for c in SO_DO_PYTHON})
        self.assertLessEqual(do_python, set(brancos))
        self.assertEqual(self.m.ESPACO_JS.pattern, ESPACO_JS_DE_HOJE)  # o `\s` do filtro do Grep não muda

    def test_processo_do_hook_nega_branco_no_comeco(self):
        for branco in self.brancos:
            for rotulo, (zona, env) in self.zonas.items():
                evento = {**ferramenta("Grep", pattern="x", path=branco + str(zona)), "cwd": str(self.raiz)}
                with self.subTest(branco=hex(ord(branco)), zona=rotulo):
                    p = rodar(HOOK, evento, **self.env, **env)
                    self.assertEqual(p.returncode, 0, p.stderr[-200:])
                    self.assertTrue(p.stdout.strip(), "o hook não decidiu (saída vazia)")
                    self.assertTrue(p.stdout.isascii())
                    saida = json.loads(p.stdout)["hookSpecificOutput"]
                    self.assertEqual(saida["hookEventName"], "PreToolUse")
                    self.assertEqual(saida["permissionDecision"], "deny")
                    self.assertIn(ROTULOS[rotulo], saida["permissionDecisionReason"])


class TilNoComeco(_BaseBrancos):
    def test_til_com_nome_e_julgado_tambem_como_nome_relativo(self):
        with self.dubl(self.base / "fora" / "casa", self.base / "fora" / "casa-de-nome"):
            for rotulo, (zona, env) in self.zonas.items():
                for cwd in self.cwds:
                    til = "~nome/../" + os.path.relpath(zona, cwd).replace(B, "/")
                    self.assertNotIn(str(self.raiz), os.path.expanduser(til))  # a casa de `nome` fica fora da raiz
                    for tool, entrada in (("Grep", {"pattern": "x", "path": til}),
                                          ("Glob", {"pattern": "*.md", "path": til}),
                                          ("Read", {"file_path": til + "/a.txt"})):
                        with self.subTest(zona=rotulo, cwd=cwd.name, ferramenta=tool, til=til):
                            self.assertEqual(self.decide(tool, cwd=cwd, env=env, **entrada), "deny")

    def test_til_e_til_barra_seguem_valendo_como_a_casa(self):
        entradas = (("Read", {"file_path": "~"}), ("Read", {"file_path": "~/x"}),
                    ("Grep", {"pattern": "x", "path": "~"}), ("Grep", {"pattern": "x", "path": "~/x"}),
                    ("Glob", {"pattern": "*.md", "path": "~"}), ("Glob", {"pattern": "*.md", "path": "~/x"}))
        with self.dubl(self.base / "fora", self.base / "fora" / "nome"):
            for cwd in self.cwds:
                for tool, entrada in entradas:
                    with self.subTest(casa="fora da raiz", cwd=cwd.name, ferramenta=tool, entrada=entrada):
                        self.assertEqual(self.decide(tool, cwd=cwd, **entrada), "sem_decisao")
        for rotulo, (zona, env) in self.zonas.items():
            with self.dubl(zona, self.base / "fora" / "nome"):
                for cwd in self.cwds:
                    for tool, entrada in entradas:
                        with self.subTest(casa=rotulo, cwd=cwd.name, ferramenta=tool, entrada=entrada):
                            self.assertEqual(self.decide(tool, cwd=cwd, env=env, **entrada), "deny")

    def test_padrao_com_til_julgado_nas_duas_leituras(self):
        with self.dubl(self.base / "fora" / "casa", self.base / "fora" / "casa-de-nome"):
            for rotulo, (zona, env) in self.zonas.items():
                padrao = "~nome/../" + os.path.relpath(zona, self.raiz).replace(B, "/") + "/*"
                with self.subTest(zona=rotulo, padrao=padrao):
                    self.assertEqual(self.decide("Glob", cwd=self.raiz, env=env, pattern=padrao), "deny")


class PadraoComoORipgrepOLe(_BaseBrancos):
    """Passo S2 (reconferência rs12, achados T, B, N e R): o padrão do Glob, do texto do evento ao `--glob` que o
    programa passa ao ripgrep (`--files --null --glob <padrão>`), e o filtro do Grep, pedaço a pedaço."""

    SEM_DADOS = {"FUNDACAO_SEM_DADOS": "1"}

    def test_padrao_absoluto_sem_curinga_com_barra_no_fim_nega(self):
        # S14 (RS12-T): sem curinga, o programa corta com o `dirname` e o `basename` do Node, que não contam as barras
        # do fim: `<raiz>/a.txt/` busca em `<raiz>` com `--glob a.txt`, que, sem barra, desce até state/.
        # A raiz do sistema ou da unidade (`/`, `C:\`): o `dirname` é ela mesma e o `basename`, vazio (vale tudo).
        raiz = self.raiz.as_posix()
        padroes = [f"{raiz}/a.txt/", f"{raiz}/a.txt//", f"{raiz}/x/../a.txt/"]
        if os.name == "nt":
            r = str(self.raiz)
            padroes += [r + B + "a.txt" + B, r + B + "a.txt" + B * 2, r + B + "x" + B + ".." + B + "a.txt" + B,
                        self.raiz.anchor, self.raiz.anchor.replace(B, "/")]
        else:
            padroes.append("/")
        for cwd in self.cwds:
            for padrao in padroes:
                with self.subTest(cwd=cwd.name, padrao=padrao):
                    self.assertEqual(self.decide("Glob", cwd=cwd, pattern=padrao), "deny")
            padrao = self.jur.as_posix() + "/c.txt/"
            with self.subTest(cwd=cwd.name, padrao=padrao, env=self.SEM_DADOS):
                self.assertEqual(self.decide("Glob", cwd=cwd, env=self.SEM_DADOS, pattern=padrao), "deny")

    @unittest.skipUnless(os.name == "posix", "fora do Windows o programa só corta na `/`: a barra invertida é escape")
    def test_barra_invertida_no_padrao_absoluto_e_escape_fora_do_windows(self):
        # S15 (RS12-B): `<raiz>/a\.txt` busca em `<raiz>` com `--glob a\.txt`, que o ripgrep lê como `a.txt` e desce.
        raiz = self.raiz.as_posix()
        for cwd in self.cwds:
            for resto in ("a" + B + ".txt", "a" + B + ".*", "x" + B + "a*.txt", "s" + B + "egredo.txt"):
                with self.subTest(cwd=cwd.name, padrao=f"{raiz}/{resto}"):
                    self.assertEqual(self.decide("Glob", cwd=cwd, pattern=f"{raiz}/{resto}"), "deny")
            padrao = self.jur.as_posix() + "/x" + B + "a*.txt"
            with self.subTest(cwd=cwd.name, padrao=padrao, env=self.SEM_DADOS):
                self.assertEqual(self.decide("Glob", cwd=cwd, env=self.SEM_DADOS, pattern=padrao), "deny")

    def test_padrao_que_o_ripgrep_nao_le_como_positivo_vale_tudo(self):
        # S16 (RS12-N e E3): `!` no começo só exclui, `#` no começo é comentário e o padrão vazio sem os brancos do fim
        # é linha vazia (regra do gitignore): sem padrão positivo, o ripgrep lista tudo a partir da pasta da busca.
        fixos = ("!x/y", "!state/*", "!a/b/c", "!/x", "!./x/y", "#x/y", "#")
        for cwd, env in ((self.raiz, {}), (self.jur, self.SEM_DADOS)):
            pasta = str(cwd)
            for padroes, caminhos in ((fixos, [None, "", pasta] + [b + pasta for b in self.brancos]),
                                      (tuple(self.brancos), [None, "", pasta, " " + pasta])):
                for padrao in padroes:
                    for path in caminhos:
                        entrada = {"pattern": padrao} if path is None else {"pattern": padrao, "path": path}
                        with self.subTest(cwd=cwd.name, env=env, entrada=entrada):
                            self.assertEqual(self.decide("Glob", cwd=cwd, env=env, **entrada), "deny")
        raiz = self.raiz.as_posix()
        for cwd in self.cwds:
            for resto in ("!x*/y", "!*/y", "!{q,w}/y", "#x*/y"):
                with self.subTest(cwd=cwd.name, padrao=f"{raiz}/{resto}"):
                    self.assertEqual(self.decide("Glob", cwd=cwd, pattern=f"{raiz}/{resto}"), "deny")
            with self.subTest(cwd=cwd.name, ferramenta="Grep", glob="#x/y"):
                self.assertEqual(self.decide("Grep", cwd=cwd, env=self.SEM_DADOS, pattern="x", glob="#x/y",
                                             path=str(self.jur)), "deny")
        # O filtro do Grep composto (por branco e por vírgula): cada pedaço vai ao ripgrep como um `--glob`, e o `#`
        # vale no pedaço, não só no filtro inteiro. O controle, `src/*.py` sozinho, segue sem decisão.
        for cwd in self.cwds:
            for glob, esperado in (("src/*.py #x/y", "deny"), ("src/*.py,#x/y", "deny"), ("#x/y src/*.py", "deny"),
                                   ("src/*.py", "sem_decisao")):
                with self.subTest(cwd=cwd.name, ferramenta="Grep", glob=glob, esperado=esperado):
                    self.assertEqual(self.decide("Grep", cwd=cwd, env=self.SEM_DADOS, pattern="x", glob=glob,
                                                 path=str(self.jur)), esperado)
        # O padrão só de brancos com cada branco + a pasta no `path` (o produto inteiro, não só o espaço).
        for cwd, env in ((self.raiz, {}), (self.jur, self.SEM_DADOS)):
            for padrao in self.brancos:
                for branco in self.brancos:
                    with self.subTest(cwd=cwd.name, env=env, padrao=hex(ord(padrao)), path=hex(ord(branco)) + "+pasta"):
                        self.assertEqual(self.decide("Glob", cwd=cwd, env=env, pattern=padrao, path=branco + str(cwd)),
                                         "deny")

    def test_padrao_relativo_que_repete_o_fim_da_pasta_vale_ancorado_nela(self):
        # S17 (RS12-R): o programa (rHo/C2o) troca o padrão relativo que começa pelos nomes do fim da pasta da busca D
        # por `/<resto>`, ancorado em D, se a pasta `D/<esses nomes>` não existir. O hook julga as duas leituras.
        raiz, meu, outro = self.raiz.name, self.jur.name, self.rev.name
        casos = ((self.jur, self.SEM_DADOS, ([meu], "data/*"), (["projects", meu], "data/*"),
                  ([raiz, "projects", meu], "data/*")),
                 (self.raiz, {}, ([raiz], "state/*"), ([raiz], f"projects/{outro}/*")))
        for cwd, env, *formas in casos:
            pasta = str(cwd)
            caminhos = list(dict.fromkeys([None, pasta, pasta + "/", pasta + os.sep]))
            caminhos += [b + pasta for b in self.brancos]
            for nomes, resto in formas:
                for caixa in (str, str.upper, str.swapcase):
                    padrao = "/".join(caixa(n) for n in nomes) + "/" + resto
                    for path in caminhos:
                        entrada = {"pattern": padrao} if path is None else {"pattern": padrao, "path": path}
                        with self.subTest(cwd=cwd.name, entrada=entrada):
                            self.assertEqual(self.decide("Glob", cwd=cwd, env=env, **entrada), "deny")
        # O resto ancorado vale também na leitura do ripgrep (escape: `s\tate` é `state`), como o padrão inteiro.
        for cwd, env, padrao in ((self.raiz, {}, f"{raiz}/s{B}tate/*"), (self.jur, self.SEM_DADOS, f"{meu}/d{B}ata/*")):
            for path in (None, str(cwd)):
                entrada = {"pattern": padrao} if path is None else {"pattern": padrao, "path": path}
                with self.subTest(cwd=cwd.name, entrada=entrada, leitura="escape"):
                    self.assertEqual(self.decide("Glob", cwd=cwd, env=env, **entrada), "deny")
        # A pasta da busca com outra caixa que a do padrão (o nome real pode ter maiúsculas): compara sem caixa.
        for pasta, env, padrao in ((self.raiz.parent / raiz.swapcase(), {}, f"{raiz}/state/*"),
                                   (self.raiz / "projects" / meu.swapcase(), self.SEM_DADOS, f"{meu}/data/*")):
            self.assertNotEqual(pasta.name, padrao.split("/")[0])
            for cwd in self.cwds:
                with self.subTest(cwd=cwd.name, path=str(pasta), padrao=padrao, caixa="pasta"):
                    self.assertEqual(self.decide("Glob", cwd=cwd, env=env, path=str(pasta), pattern=padrao), "deny")
        # Cada quantidade de nomes que casa, não só a maior: a pasta da busca `B/b`, com a raiz `B/b/b` dentro; em
        # `b/b/state/*`, dois nomes casam sem caixa (`/state/*`, fora de zona) e um casa com caixa (`/b/state/*`).
        raiz2 = self.base / "B" / "b" / "b"
        (raiz2 / "state").mkdir(parents=True)
        with self.subTest(cwd="B/b", padrao="b/b/state/*"):
            self.assertEqual(self.decide("Glob", cwd=raiz2.parent, env={"FUNDACAO_RAIZ": str(raiz2)},
                                         pattern="b/b/state/*"), "deny")
        # O par: na pasta `B/b/b` (a raiz), só a quantidade MAIOR leva a `state/` (dois nomes: `/state/*`; um nome dá
        # `/b/state/*`); na pasta `B/b`, só a MENOR (um nome: `/b/state/*`). Os dois são negados.
        for pasta, quantidade in ((raiz2, "maior"), (raiz2.parent, "menor")):
            for path in (None, str(pasta)):
                entrada = {"pattern": "b/b/state/*"} if path is None else {"pattern": "b/b/state/*", "path": path}
                with self.subTest(pasta=pasta.relative_to(self.base).as_posix(), quantidade=quantidade, path=path):
                    self.assertEqual(self.decide("Glob", cwd=pasta, env={"FUNDACAO_RAIZ": str(raiz2)}, **entrada),
                                     "deny")
        # Cauda literal, sem curinga: o programa reescreve também `fund/state` (o nome escrito sem `*`).
        for env, padroes, caminhos in (
                ({}, (f"{raiz}/state", f"{raiz.upper()}/STATE", f"{raiz}/state/a.json"),
                 ((self.raiz, None), (self.raiz, str(self.raiz)), (self.jur, str(self.raiz)))),
                (self.SEM_DADOS, (f"{meu}/data", f"{meu}/data/x.csv", f"projects/{meu}/data"),
                 ((self.jur, None), (self.jur, str(self.jur))))):
            for padrao in padroes:
                for cwd, path in caminhos:
                    entrada = {"pattern": padrao} if path is None else {"pattern": padrao, "path": path}
                    with self.subTest(cwd=cwd.name, entrada=entrada, cauda="literal"):
                        self.assertEqual(self.decide("Glob", cwd=cwd, env=env, **entrada), "deny")

    def test_padroes_de_uso_normal_seguem_sem_decisao(self):
        # S18: controles (o conserto não nega o que não alcança zona); também sem decisão com o hook da cabeça.
        raiz, meu = self.raiz.as_posix(), self.jur.as_posix()
        padroes = ["!x/y", "#x/y", f"{self.jur.name}/src/*.py", f"projects/{self.jur.name}/src/*.py", "src/*.py",
                   f"{meu}/src/a.py/"]
        if os.name == "posix":
            padroes.append(f"{meu}/x" + B + "a*.txt")
        for padrao in padroes:
            with self.subTest(cwd=self.jur.name, padrao=padrao):
                self.assertEqual(self.decide("Glob", cwd=self.jur, pattern=padrao), "sem_decisao")
        with self.subTest(cwd=self.raiz.name, padrao=f"{raiz}/registry/a.json/"):
            self.assertEqual(self.decide("Glob", cwd=self.raiz, pattern=f"{raiz}/registry/a.json/"), "sem_decisao")
        # O `/resto` do rHo vale só a partir da pasta da busca: nem como caminho absoluto, nem descendo.
        for padrao, env in ((f"{self.jur.name}/**/*.py", {}), (f"{self.jur.name}/a.py", self.SEM_DADOS)):
            with self.subTest(cwd=self.jur.name, padrao=padrao, env=env):
                self.assertEqual(self.decide("Glob", cwd=self.jur, env=env, pattern=padrao), "sem_decisao")


class BarraInvertidaEPastaDaSessao(_BaseBrancos):
    """Passo S3: fora do Windows o `normalize` do programa (expandPath) só divide na `/`, e o `..` volta só o nome com
    barra invertida (RT12-F2 e PROXIMA-PATH); o filtro com barra vale também a partir da pasta atual da sessão, onde o
    programa roda o ripgrep quando a pasta da busca está dentro dela (PROXIMA-ANCORA)."""

    SEM_DADOS = {"FUNDACAO_SEM_DADOS": "1"}

    @unittest.skipUnless(os.name == "posix", "fora do Windows o `normalize` do programa só divide na `/`")
    def test_barra_invertida_antes_de_ponto_ponto_no_padrao_absoluto_nega_fora_do_windows(self):
        # S19: `\.`, `\\`, `.\.` e `a\b` são nomes para o `normalize`; o `..` seguinte volta só eles, e a pasta da
        # busca é `<raiz>/state` (o `_barras` os lia como separador, e o `..` subia um nível a mais ou a menos).
        raiz, meu = self.raiz.as_posix(), self.jur.as_posix()
        padroes = [f"{raiz}/{nome}/../state/*" for nome in (B + ".", B * 2, "." + B + ".", "a" + B + "b")]
        padroes += [f"{raiz}/{B}./../state/a.txt", f"{meu}/{B}./../../{self.rev.name}/*"]
        for cwd in self.cwds:
            for padrao in padroes:
                with self.subTest(cwd=cwd.name, padrao=padrao):
                    self.assertEqual(self.decide("Glob", cwd=cwd, pattern=padrao), "deny")

    @unittest.skipUnless(os.name == "posix", "fora do Windows o `normalize` do programa só divide na `/`")
    def test_barra_invertida_antes_de_ponto_ponto_no_caminho_nega_fora_do_windows(self):
        # S20: o `path` do Glob e do Grep passa pelo mesmo `normalize` (`<raiz>/\./..` é a raiz, não a pasta mãe
        # dela); o `file_path` do Read também (robustez: hoje o programa o entrega ao hook já tratado).
        raiz, meu, outro = self.raiz.as_posix(), self.jur.as_posix(), self.rev.name
        for nome in (B + ".", "a" + B + "b"):
            pontas = [("", "")] + [(b, "") for b in self.brancos] + [("", b) for b in self.brancos]
            for antes, depois in pontas:
                casos = [("Glob", {"pattern": "state/*", "path": antes + f"{raiz}/{nome}/.." + depois})]
                for alvo in (f"{raiz}/x/{nome}/../../state", f"{meu}/{nome}/../../{outro}"):
                    casos += [("Grep", {"pattern": "x", "path": antes + alvo + depois}),
                              ("Read", {"file_path": antes + alvo + depois}),
                              ("Read", {"file_path": antes + alvo + "/a.txt" + depois})]
                for cwd in self.cwds:
                    for tool, entrada in casos:
                        with self.subTest(cwd=cwd.name, ferramenta=tool, entrada=entrada):
                            self.assertEqual(self.decide(tool, cwd=cwd, **entrada), "deny")
        # Com `~/` (revisão R1-S3A-N1-TIL): o programa faz join com a casa e só depois normaliza, então `~/a\b/..` é a
        # casa e os `..` seguintes sobem a partir dela. A casa fica fora da raiz, cinco nomes abaixo da pasta
        # temporária: nem a leitura de antes (o `..` desfazia o `~` como nome e subia a partir do `cwd`, que fica um ou
        # três nomes abaixo) nem o `abspath` (que para na `/`) chegam à zona por acaso.
        casa = self.base / "fora" / "x" / "y" / "z" / "w"
        pontas = [("", "")] + [(b, "") for b in self.brancos] + [("", b) for b in self.brancos]
        with self.dubl(casa, self.base / "fora" / "casa-de-nome"):
            for rotulo, (zona, env) in self.zonas.items():
                volta = os.path.relpath(zona, casa).replace(B, "/")
                for nome in ("a" + B + "b", B + "."):
                    til = f"~/{nome}/../{volta}"
                    self.assertNotIn(str(self.raiz), os.path.expanduser(til))
                    for antes, depois in pontas:
                        for cwd in self.cwds:
                            for tool, entrada in (("Grep", {"pattern": "x", "path": antes + til + depois}),
                                                  ("Glob", {"pattern": "*", "path": antes + til + depois}),
                                                  ("Read", {"file_path": antes + til + depois}),
                                                  ("Read", {"file_path": antes + til + "/a.txt" + depois})):
                                with self.subTest(zona=rotulo, cwd=cwd.name, ferramenta=tool, entrada=entrada):
                                    self.assertEqual(self.decide(tool, cwd=cwd, env=env, **entrada), "deny")
            # Controle: a mesma forma que chega ao próprio projeto segue sem decisão.
            til = "~/a" + B + "b/../" + os.path.relpath(self.jur / "src", casa).replace(B, "/")
            for cwd in self.cwds:
                for tool, entrada in (("Grep", {"pattern": "x", "path": til}), ("Glob", {"pattern": "*", "path": til}),
                                      ("Read", {"file_path": til + "/a.py"})):
                    with self.subTest(controle="próprio projeto", cwd=cwd.name, ferramenta=tool, entrada=entrada):
                        self.assertEqual(self.decide(tool, cwd=cwd, **entrada), "sem_decisao")

    def test_filtro_com_barra_vale_tambem_a_partir_da_pasta_da_sessao(self):
        # S21: com a sessão na raiz e a busca na pasta do projeto, o filtro escrito a partir da raiz alcança data/
        # (literal; curinga no primeiro nome; chaves; no Grep, em pedaços separados por vírgula e por branco).
        meu, jur, absoluto = self.jur.name, str(self.jur), self.jur.as_posix()
        casos = []
        for filtro in (f"projects/{meu}/data/a.txt", f"proj*/{meu}/data/*", f"projects/{{{meu},q}}/data/*"):
            casos += [(self.raiz, "Grep", {"pattern": "x", "glob": filtro, "path": jur}),
                      (self.raiz, "Glob", {"pattern": filtro, "path": jur})]
        for glob in (f"src/*.py,projects/{meu}/data/*", f"src/*.py projects/{meu}/data/*"):
            casos.append((self.raiz, "Grep", {"pattern": "x", "glob": glob, "path": jur}))
        casos.append((self.raiz, "Glob", {"pattern": f"pro{B}jects/{meu}/data/*", "path": jur}))  # escape do ripgrep
        # O resto do padrão absoluto, a partir da raiz; e a sessão em projects/ com `<meu>/data/*`.
        for padrao in (f"{absoluto}/{{projects,q}}/{meu}/data/*", f"{absoluto}/*rojects/{meu}/data/a.txt"):
            casos.append((self.raiz, "Glob", {"pattern": padrao}))
        casos += [(self.raiz / "projects", "Grep", {"pattern": "x", "glob": f"{meu}/data/*", "path": jur}),
                  (self.raiz / "projects", "Glob", {"pattern": f"{meu}/data/*", "path": jur})]
        if os.name == "posix":  # a pasta da busca com `a\b/..`, que o `normalize` do programa lê como a do projeto
            casos += [(self.raiz, "Glob", {"pattern": f"{absoluto}/a{B}b/../{{projects,q}}/{meu}/data/*"}),
                      (self.raiz, "Grep", {"pattern": "x", "glob": f"projects/{meu}/data/*",
                                           "path": f"{absoluto}/a{B}b/.."})]
        # A pasta da busca por uma ligação para o projeto: vale também o caminho real dela.
        atalho = self.raiz / "atalho"
        try:
            criar_ligacao_dir(atalho, self.jur)
        except unittest.SkipTest as exc:
            with self.subTest(ligacao="indisponível"):
                self.skipTest(str(exc))
        else:
            for glob in ("atalho/data/*", f"projects/{meu}/data/*"):
                casos.append((self.raiz, "Grep", {"pattern": "x", "glob": glob, "path": str(atalho)}))
        for cwd, tool, entrada in casos:
            with self.subTest(cwd=cwd.name, ferramenta=tool, entrada=entrada):
                self.assertEqual(self.decide(tool, cwd=cwd, env=self.SEM_DADOS, **entrada), "deny")

    def test_controles_da_barra_invertida_e_da_pasta_da_sessao_seguem_sem_decisao(self):
        # S22: controles, também sem decisão com o hook de antes do passo S3.
        meu = self.jur.as_posix()
        if os.name == "posix":
            for cwd in self.cwds:
                for tool, entrada in (("Glob", {"pattern": f"{meu}/src/{B}./../*.py"}),
                                      ("Read", {"file_path": f"{meu}/src/{B}./../a.py"}),
                                      ("Grep", {"pattern": "x", "path": f"{meu}/src/{B}./../a.py"})):
                    with self.subTest(cwd=cwd.name, ferramenta=tool, entrada=entrada):
                        self.assertEqual(self.decide(tool, cwd=cwd, **entrada), "sem_decisao")
        # Sessão na raiz: a pasta da busca sem zona abaixo dela não é negada pelo filtro lido a partir da sessão.
        sub, nome = self.jur / "minutas", self.jur.name
        for env in ({}, self.SEM_DADOS):
            for pasta, filtro in ((sub, "**/*.py"), (sub, "sub/*.py"), (sub, f"projects/{nome}/minutas/*.py"),
                                  (self.jur, "src/*.py")):
                for tool, entrada in (("Grep", {"pattern": "x", "glob": filtro, "path": str(pasta)}),
                                      ("Glob", {"pattern": filtro, "path": str(pasta)})):
                    with self.subTest(env=env, ferramenta=tool, entrada=entrada):
                        self.assertEqual(self.decide(tool, cwd=self.raiz, env=env, **entrada), "sem_decisao")
        # A pasta da busca tem zona abaixo dela (com FUNDACAO_SEM_DADOS=1, o data/ do próprio projeto), mas o filtro
        # lido a partir da sessão alcança OUTRA zona, que não está abaixo da pasta da busca (revisão R2-R3-S22): o
        # ripgrep só lista o que está abaixo do alvo, então nada a negar.
        jur, outro = str(self.jur), self.rev.name
        for cwd, tool, entrada in ((self.raiz, "Grep", {"pattern": "x", "glob": "state/*", "path": jur}),
                                   (self.raiz, "Glob", {"pattern": "state/*", "path": jur}),
                                   (self.raiz / "projects", "Grep", {"pattern": "x", "glob": "src/*.py", "path": jur}),
                                   (self.raiz / "projects", "Glob", {"pattern": f"{outro}/src/*.py", "path": jur})):
            with self.subTest(cwd=cwd.name, ferramenta=tool, entrada=entrada, zona="outra"):
                self.assertEqual(self.decide(tool, cwd=cwd, env=self.SEM_DADOS, **entrada), "sem_decisao")


class OrcamentoEUnidadeSemBarra(_BaseBrancos):
    """Passo 13 (revisão de segurança da 1.7.13, rodada 2): o estouro do orçamento `LIMITE_TRABALHO` nega em qualquer
    ponto da decisão e nunca deixa a raiz nem a pasta da busca só com a forma escrita (G2: com a raiz por ligação, a
    busca pelo caminho real passava); no Windows, a unidade sem barra (`E:`) vale também como a pasta atual da sessão,
    para onde o programa a resolve (G1: `path.win32.resolve(<pasta atual>, "E:")` é a pasta atual)."""

    SEM_DADOS = {"FUNDACAO_SEM_DADOS": "1"}

    def ligacao(self, link, alvo):
        try:
            criar_ligacao_dir(link, alvo)
        except unittest.SkipTest as exc:
            self.skipTest(str(exc))
        return link

    @staticmethod
    def decidir(m, tool, cwd, env, entrada) -> str:
        """Com o ambiente inteiro (sem o `self.env`): para tirar FUNDACAO_RAIZ."""
        evento = {"tool_name": tool, "tool_input": entrada, "cwd": str(cwd)}
        return "deny" if m.decide(evento, dict(env)) else "sem_decisao"

    def varredura(self, m, tool, cwd, env, entrada) -> tuple[str, list]:
        """A decisão com o limite folgado e, depois, em cada limite em volta de cada beira. O trabalho acumulado depois
        de cada `_real` da decisão é medido na hora (nada depende da profundidade da pasta temporária); com o limite
        igual a esse valor menos um, aquele `_real` é o primeiro a estourar (nos candidatos, na pasta da busca ou na
        raiz). Devolve a decisão folgada e os limites em que a decisão não foi `deny`."""
        original, marcas = m._real, []

        def espia(caminho):
            try:
                return original(caminho)
            finally:
                marcas.append(m._TRABALHO[0])

        with mock.patch.object(m, "_real", espia), mock.patch.object(m, "LIMITE_TRABALHO", 10 ** 12):
            folgado = self.decidir(m, tool, cwd, env, entrada)
        self.assertTrue(marcas, "a decisão não chamou o _real")
        deixados = []
        for limite in sorted({0, *marcas, *(t - 1 for t in marcas if t)}):
            with mock.patch.object(m, "LIMITE_TRABALHO", limite):
                if self.decidir(m, tool, cwd, env, entrada) != "deny":
                    deixados.append(limite)
        return folgado, deixados

    def entradas(self, zona):
        return [("Grep", {"pattern": "x", "path": str(zona)}),
                ("Grep", {"pattern": "x", "path": str(zona), "glob": "*.py"}),
                ("Grep", {"pattern": "x", "path": str(zona), "glob": "{o0,o1}/a/a/*.py *"}),
                ("Glob", {"pattern": "*.txt", "path": str(zona)}),
                ("Read", {"file_path": str(zona / "a.txt")})]

    def test_raiz_por_ligacao_nega_em_toda_a_beira_do_orcamento(self):
        # S23: FUNDACAO_RAIZ pela ligação (junção no Windows) e a busca pelo caminho real de state/ e de outro projeto;
        # o estouro nas formas da raiz caía na forma escrita (a da ligação), e o molde não casava o caminho real.
        # Também a raiz pelo caminho real (controle) e a zona pelo caminho da ligação.
        atalho = self.ligacao(self.base / "atalho-da-raiz", self.raiz)
        for raiz_env in (atalho, self.raiz):
            env = {**self.env, "FUNDACAO_RAIZ": str(raiz_env)}
            cwd = raiz_env / "projects" / self.jur.name
            for base in (self.raiz, atalho):
                for zona in (base / "state", base / "projects" / self.rev.name):
                    for tool, entrada in self.entradas(zona):
                        with self.subTest(raiz=raiz_env.name, zona=zona.relative_to(self.base).as_posix(),
                                          ferramenta=tool, entrada=entrada):
                            self.assertEqual(self.decide(tool, cwd=cwd, env=env, **entrada), "deny")
                            folgado, deixados = self.varredura(self.m, tool, cwd, env, entrada)
                            self.assertEqual(folgado, "deny")
                            self.assertEqual(deixados, [], "limites em que a decisão deixou")

    def test_estouro_na_pasta_da_busca_e_nas_raizes_sem_fundacao_raiz_nega(self):
        # S24 (a): as formas da pasta da busca em `filtro_na_sessao` (a pasta por ligação para o projeto, a sessão na
        # raiz e o filtro escrito a partir dela, como no S21).
        atalho = self.ligacao(self.raiz / "atalho", self.jur)
        env = {**self.env, **self.SEM_DADOS}
        filtro = f"projects/{self.jur.name}/data/*"
        for tool, entrada in (("Grep", {"pattern": "x", "glob": filtro, "path": str(atalho)}),
                              ("Glob", {"pattern": filtro, "path": str(atalho)})):
            with self.subTest(ponto="pasta da busca", ferramenta=tool, entrada=entrada):
                self.assertEqual(self.varredura(self.m, tool, self.raiz, env, entrada), ("deny", []))
        # (b) sem FUNDACAO_RAIZ: a raiz vem do `cwd` e de CLAUDE_PROJECT_DIR, os dois pela ligação.
        atalho_raiz = self.ligacao(self.base / "atalho-da-raiz", self.raiz)
        cwd = atalho_raiz / "projects" / self.jur.name
        so_projeto = {"FUNDACAO_PROJECT": self.jur.name}
        for env in (so_projeto, {**so_projeto, "CLAUDE_PROJECT_DIR": str(cwd)}):
            for zona in (self.raiz / "state", self.rev):
                for tool, entrada in self.entradas(zona):
                    with self.subTest(ponto="raiz sem FUNDACAO_RAIZ", env=env, ferramenta=tool, entrada=entrada):
                        self.assertEqual(self.varredura(self.m, tool, cwd, env, entrada), ("deny", []))
        # (c) sem FUNDACAO_RAIZ: a raiz vem da pasta da instalação (`<raiz>/.claude/hooks/`), aberta pela ligação; a
        # sessão fora da raiz. Uma cópia do hook carregado, instalada na raiz fictícia.
        import importlib.util

        hooks = self.raiz / ".claude" / "hooks"
        hooks.mkdir(parents=True)
        with open(self.m.__file__, "rb") as carregado:
            (hooks / "guarda_leitura.py").write_bytes(carregado.read())
        spec = importlib.util.spec_from_file_location("guarda_leitura_instalado_p13",
                                                      atalho_raiz / ".claude" / "hooks" / "guarda_leitura.py")
        instalado = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(instalado)
        for zona in (self.raiz / "state", self.rev):
            for tool, entrada in self.entradas(zona):
                with self.subTest(ponto="pasta da instalação", ferramenta=tool, entrada=entrada):
                    self.assertEqual(self.varredura(instalado, tool, self.base / "fora", so_projeto, entrada),
                                     ("deny", []))

    @unittest.skipUnless(os.name == "nt", "a unidade sem barra (`E:`) só existe no Windows")
    def test_unidade_sem_barra_vale_tambem_como_a_pasta_da_sessao(self):
        # S25: o programa resolve `E:` (sem barra) para a pasta atual quando ela está na unidade; o rHo corta os nomes
        # do fim dela. As outras formas relativas à unidade (`E:.`, `E:nome\..`) o hook já lia assim (controle).
        unidade = os.path.splitdrive(str(self.raiz))[0]
        self.assertRegex(unidade, r"\A[A-Za-z]:\Z")
        caminhos = [unidade.upper(), unidade.lower(), " " + unidade + " ", "\t" + unidade, unidade + "　",
                    unidade + ".", unidade + "nome" + B + ".."]
        meu, raiz, outro = self.jur.name, self.raiz.name, self.rev.name
        casos = [(self.jur, self.SEM_DADOS, p) for p in (f"{meu}/data/*", f"{meu}/data/c.txt",
                                                         f"projects/{meu}/data/*", f"{meu}/data/**")]
        casos += [(self.raiz, {}, p) for p in (f"{raiz}/state/*", f"{raiz}/projects/{outro}/*")]
        for cwd, env, padrao in casos:
            for path in caminhos:
                with self.subTest(cwd=cwd.name, path=path, padrao=padrao):
                    self.assertEqual(self.decide("Glob", cwd=cwd, env=env, path=path, pattern=padrao), "deny")
        # Outra unidade: o programa lê a pasta atual DAQUELA unidade (que o hook não conhece) ou a raiz dela; vale
        # também a da sessão, como em qualquer `X:` (nega a mais).
        outra = "Q:" if unidade.upper() != "Q:" else "R:"
        with self.subTest(cwd=self.jur.name, path=outra, padrao=f"{meu}/data/*", unidade="outra"):
            self.assertEqual(self.decide("Glob", cwd=self.jur, env=self.SEM_DADOS, path=outra, pattern=f"{meu}/data/*"),
                             "deny")
        # A leitura de hoje (a raiz da unidade) fica: o padrão escrito a partir dela até state/.
        da_unidade = os.path.splitdrive(str(self.raiz))[1].strip(B).replace(B, "/") + "/state/*"
        for path in caminhos[:3]:
            with self.subTest(cwd=self.jur.name, path=path, padrao=da_unidade, leitura="raiz da unidade"):
                self.assertEqual(self.decide("Glob", cwd=self.jur, path=path, pattern=da_unidade), "deny")
        # O Read (robustez): `E:` com a sessão dentro de uma zona é a zona.
        for cwd in (self.raiz / "state", self.rev):
            for path in caminhos[:3]:
                with self.subTest(ferramenta="Read", cwd=cwd.name, file_path=path):
                    self.assertEqual(self.decide("Read", cwd=cwd, file_path=path), "deny")

    def test_controles_do_orcamento_e_da_unidade_seguem_sem_decisao(self):
        # S26: uso comum, com orçamento de sobra e a raiz por ligação: a busca no próprio projeto, sem zona, pelo
        # caminho da ligação e pelo real; no Windows, `E:` com um padrão que fica no próprio projeto.
        atalho = self.ligacao(self.base / "atalho-da-raiz", self.raiz)
        env = {"FUNDACAO_RAIZ": str(atalho)}
        for raiz_cwd in (atalho, self.raiz):
            cwd = raiz_cwd / "projects" / self.jur.name
            for base in (atalho, self.raiz):
                pasta = base / "projects" / self.jur.name / "minutas"
                for tool, entrada in (("Grep", {"pattern": "x", "path": str(pasta)}),
                                      ("Grep", {"pattern": "x", "path": str(pasta), "glob": "*.md"}),
                                      ("Glob", {"pattern": "*.md", "path": str(pasta)}),
                                      ("Glob", {"pattern": "**/*.md", "path": str(pasta)}),
                                      ("Read", {"file_path": str(pasta / "a.md")})):
                    with self.subTest(cwd=cwd.relative_to(self.base).as_posix(), ferramenta=tool, entrada=entrada):
                        self.assertEqual(self.decide(tool, cwd=cwd, env=env, **entrada), "sem_decisao")
        if os.name == "nt":
            unidade = os.path.splitdrive(str(self.raiz))[0]
            meu = self.jur.name
            for path in (unidade, unidade.lower(), " " + unidade + " "):
                for env in ({}, self.SEM_DADOS):
                    for padrao in (f"{meu}/src/*.py", f"{meu}/minutas/*.md", "src/*.py"):
                        with self.subTest(path=path, env=env, padrao=padrao):
                            self.assertEqual(self.decide("Glob", cwd=self.jur, env=env, path=path, pattern=padrao),
                                             "sem_decisao")
        else:  # fora do Windows `C:` é um nome relativo (a pasta `C:` dentro da atual, que aqui não existe): sem R2
            for padrao in (f"{self.jur.name}/data/*", f"projects/{self.jur.name}/data/*"):
                with self.subTest(path="C:", padrao=padrao, sistema=os.name):
                    self.assertEqual(self.decide("Glob", cwd=self.jur, env=self.SEM_DADOS, path="C:", pattern=padrao),
                                     "sem_decisao")


if __name__ == "__main__":
    unittest.main()
