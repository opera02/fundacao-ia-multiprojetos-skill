"""Modelos (`assets/templates/*.md`): todo passo do titular que roda programa com poder (sudo, preparo, importar, apagar
pasta, registrar projeto) leva a regra "Regra dos seus comandos (forma fixa)" no arquivo, e o comando do titular chama o
Python isolado (`-I -B`). R1710-CI-F1 (B13 da 1.7.12): a 1.7.10 pôs a regra nos modelos, mas nada percorria os modelos
para acusar o que escapasse; `ROTEIRO-CORTE.md` mandava `python3 ... registrar-projeto` sem `-I -B`, e o
`CHECKLIST-PROJETO.md` mandava `rm -r` num caminho preenchido pela sessão, sem conferir o fim dele.

O que se acusa, em cada modelo:
- comando de titular (bloco de código, ou trecho entre crases que começa por um programa e traz argumentos) com sudo,
  `preparar-*`, `importar.py copiar`, `rm -r` ou `registrar-projeto`, num arquivo sem a regra de forma fixa;
- chamada de `python`, `python3`, `python3.N` ou `py -3` nesse comando, ou num comando que roda script da skill
  (`<skill>/`), sem `-I` e `-B`;
- apagar pasta com recursão (`rm -r`, `rm -f -r`, `rm --recursive`, `Remove-Item -Recurse`, `rmdir /s`) sem DUAS
  coisas: a frase de que o caminho tem de terminar no fim esperado, no mesmo parágrafo (ou no que antecede o bloco), e
  a conferência no próprio comando, com o `rm -r` dentro dela: braço de `case` com glob que termina em texto fixo,
  `[[ x == */fim ]] && ...`, ou `-like "*\\fim"`/`.EndsWith(...)` no PowerShell.
Os blocos de código podem ser cercados por três crases ou três til. Os testes de baixo também rodam o verificador contra
textos de exemplo, para provar que ele acusa de verdade.

Limites assumidos (verificação por texto, não por execução): o teste não prova que a conferência está certa, só que
existe e que o `rm -r` está dentro dela (o texto do modelo de hoje é conferido por `test_os_dois_residuos_do_b13_...`);
outro programa de poder (`doas`, por exemplo) entra em `PROGRAMAS`/`GATILHO`; o número de linha de um comando depois de
uma continuação por barra invertida sai deslocado. Também ficam de fora: `rm -r` noutra variável que a conferida
(`case "$a" in */prova) rm -r "$b"` passa); Python com o caminho entre aspas e com espaço (`"C:\\Program Files\\...\\python.exe"
<skill>/scripts/x.py` não é lido); e bloco de código indentado sem cerca (só as cercas de três crases ou três til valem).
Condição negada (`!`, `-not`) e glob só de barra (`*/`) não valem como conferência do fim.
"""

from __future__ import annotations

import re
import unittest
from dataclasses import dataclass

from apoio import SKILL

TEMPLATES = SKILL / "assets" / "templates"
FORMA_FIXA = "Regra dos seus comandos (forma fixa)"
# Apagar pasta com recursão, em qualquer grafia: `rm` com a opção -r/-R/-rf em qualquer posição (ou --recursive), o
# `Remove-Item -Recurse` do PowerShell e o `rmdir /s` (ou `rd /s`) do cmd.
RM_R = re.compile(r"(?<![\w/.-])(?:[\w.~/-]*/)?rm\s+(?:[^\s;&|]+\s+)*?(?:-[a-zA-Z]*[rR][a-zA-Z]*|--recursive)(?=\s|$)"
                  r"|(?i:\bRemove-Item\b[^\n;|]*?\s-Recurse\b)"
                  r"|(?i:\b(?:rmdir|rd)\s+(?:/\w+\s+)*?/s\b)")
GATILHO = re.compile(r"\bsudo\b|preparar-[a-z]|importar\.py\s+copiar|registrar-projeto|" + RM_R.pattern)
PROGRAMAS = {"sudo", "bash", "sh", "rm", "python", "python3", "py", "powershell", "pwsh", "wsl", "wsl.exe",
             "remove-item", "rmdir", "rd"}
EXTENSOES = (".py", ".sh", ".ps1")
CONFERE_FIM = re.compile(r"termin(a|ar|e) em")
NOME_PYTHON = r"python(?:3(?:\.\d+)?)?|py"
PYTHON = re.compile(r"(?:^|[\s;&|(=])(?:[\w.:~/\\-]*[/\\])?(" + NOME_PYTHON + r")(?:\.exe)?(?=\s)((?:\s+\S+)*)")
OPCAO_COM_ARGUMENTO = {"-X", "-W"}
VERSAO_DO_LANCADOR = re.compile(r"-\d+(?:\.\d+)?(?:-\d+)?")  # `py -3`, `py -3.12`: escolhe o Python, não é opção dele
# Onde o fim do caminho é conferido no próprio comando (e o `rm -r` tem de estar dentro): braço de `case` cujo padrão
# é um glob sem aspas que termina em texto fixo (`*/prova)`); `[[ x == */prova ]] && ...` ou `...; then ...`; e o
# `-like "*\prova"` / `.EndsWith(...)` seguidos de chave, no PowerShell.
BRACO_CASE = re.compile(r"(?<=[\s(|])\*(?=[^\s)]*[^\s*)/\\]\))[^\s)]*\)[^;]*")
TESTE_FIM = re.compile(r"(?<!!\s)\[\[\s[^\]\n!]*?==\s*\*[/\\]*[^\s\]\"'*/\\][^\s\]\"'*]*\s*\]\]\s*(?:&&|;\s*then\b)[^;\n]*")
TESTE_FIM_PS = re.compile(r"(?i:\((?!\s*(?:!|-not\b))[^()\n]*?(?:-like\s+[\"']\*[/\\]*[^\"'*/\\][^\"'*]*[\"']"
                          r"|\.EndsWith\([^)]*\)))\s*\)\s*\{[^}]*")
ABRE_CASE = re.compile(r"\bcase\s+\S+\s+in\b")


@dataclass(frozen=True)
class Comando:
    linha: int
    texto: str
    contexto: str
    unidade: str = ""  # o bloco de código inteiro (ou o próprio trecho), para ver se o comando está dentro de um case
    desloc: int = 0  # onde `texto` começa dentro de `unidade`


def _segmentos(texto: str):
    """(linha inicial, é bloco de código, conteúdo) de cada trecho do Markdown, separando os blocos cercados.
    Reconhece as duas cercas (três crases ou três til); o bloco só fecha com a cerca que o abriu."""
    linhas, saida, atual, em_bloco, inicio, cerca = texto.split("\n"), [], [], False, 1, ""
    for n, linha in enumerate(linhas, 1):
        marca = linha.lstrip()[:3]
        marca = marca if marca in ("```", "~~~") else ""
        if marca and (not em_bloco or marca == cerca):
            if atual:
                saida.append((inicio, em_bloco, "\n".join(atual)))
            atual, em_bloco, inicio, cerca = [], not em_bloco, n + 1, marca
            continue
        atual.append(linha)
    if atual:
        saida.append((inicio, em_bloco, "\n".join(atual)))
    return saida


def _comando_inline(trecho: str) -> bool:
    palavras = trecho.split()
    if len(palavras) < 2:
        return False
    primeira = re.split(r"[\\/]", palavras[0])[-1].lower()
    return (primeira in PROGRAMAS or primeira.endswith(EXTENSOES)
            or re.fullmatch(NOME_PYTHON + r"(?:\.exe)?", primeira) is not None)


def comandos(texto: str) -> list[Comando]:
    """Comandos do titular que o modelo traz: linhas de bloco de código (com a continuação por barra invertida
    unida) e trechos entre crases que parecem comando. Cada um leva o parágrafo em volta, e, no bloco, o anterior."""
    achados: list[Comando] = []
    anterior = ""
    for inicio, em_bloco, corpo in _segmentos(texto):
        if em_bloco:
            unido = re.sub(r"\\\n\s*", " ", corpo)
            desloc = 0
            for i, linha in enumerate(unido.split("\n")):
                if linha.strip():
                    achados.append(Comando(inicio + i, linha.strip(), anterior + "\n" + corpo, unido,
                                           desloc + len(linha) - len(linha.lstrip())))
                desloc += len(linha) + 1
            continue
        paragrafos = re.split(r"\n\s*\n", corpo)
        posicao = 0
        for par in paragrafos:
            achado_em = corpo.find(par, posicao)
            posicao = achado_em + len(par)
            base = inicio + corpo[:achado_em].count("\n")
            for m in re.finditer(r"`([^`]+)`", par):
                trecho = " ".join(m.group(1).split())
                if _comando_inline(trecho):
                    achados.append(Comando(base + par[:m.start()].count("\n"), trecho, par, trecho, 0))
        anterior = paragrafos[-1] if paragrafos else ""
    return achados


def _opcoes_do_python(resto: str, lancador: bool = False) -> set[str]:
    letras: set[str] = set()
    palavras = resto.split()
    i = 0
    while lancador and i < len(palavras) and VERSAO_DO_LANCADOR.fullmatch(palavras[i]):
        i += 1
    while i < len(palavras) and re.fullmatch(r"-[A-Za-z]+", palavras[i]):
        letras.update(palavras[i][1:])
        if palavras[i] in OPCAO_COM_ARGUMENTO:
            i += 1
        i += 1
    return letras


def _fim_conferido(c: Comando, inicio: int, fim: int) -> bool:
    """O `rm -r` (de `inicio` a `fim` no comando) está dentro de um braço que confere o fim do caminho?"""
    u, a, b = c.unidade, c.desloc + inicio, c.desloc + fim
    for m in BRACO_CASE.finditer(u):
        if m.start() <= a and b <= m.end() and ABRE_CASE.search(u[:m.start()]):
            return True
    return any(m.start() <= a and b <= m.end() for rx in (TESTE_FIM, TESTE_FIM_PS) for m in rx.finditer(u))


def acusar(nome: str, texto: str) -> list[str]:
    """Defeitos de forma fixa de um modelo, cada um com `arquivo:linha`."""
    defeitos: list[str] = []
    todos = comandos(texto)
    de_poder = [c for c in todos if GATILHO.search(c.texto)]
    if de_poder and FORMA_FIXA not in texto:
        defeitos.append(f"{nome}:{de_poder[0].linha}: passo do titular sem a regra '{FORMA_FIXA}' no arquivo")
    for c in todos:
        if not (GATILHO.search(c.texto) or "<skill>/" in c.texto):
            continue
        for m in PYTHON.finditer(c.texto):
            falta = {"I", "B"} - _opcoes_do_python(m.group(2), lancador=m.group(1) == "py")
            if falta:
                defeitos.append(f"{nome}:{c.linha}: python sem {' e '.join('-' + x for x in sorted(falta))}: "
                                f"{c.texto[:80]}")
    for c in todos:
        faltas: list[str] = []
        for m in RM_R.finditer(c.texto):
            if not _fim_conferido(c, m.start(), m.end()):
                faltas.append("falta o case ou o teste do fim no próprio comando")
                break
        if RM_R.search(c.texto) and not CONFERE_FIM.search(c.contexto):
            faltas.append("falta a frase de que o caminho termina em tal lugar")
        if faltas:
            defeitos.append(f"{nome}:{c.linha}: rm -r sem a conferência do fim do caminho antes de apagar "
                            f"({'; '.join(faltas)}): {c.texto[:80]}")
    return defeitos


class ModelosDeHoje(unittest.TestCase):
    def test_os_modelos_existem(self):
        nomes = {p.name for p in TEMPLATES.glob("*.md")}
        self.assertIn("CHECKLIST-PROJETO.md", nomes)
        self.assertIn("ROTEIRO-CORTE.md", nomes)

    def test_nenhum_modelo_traz_passo_do_titular_sem_a_forma_fixa(self):
        defeitos: list[str] = []
        for arquivo in sorted(TEMPLATES.glob("*.md")):
            defeitos += acusar(arquivo.name, arquivo.read_text(encoding="utf-8"))
        self.assertEqual([], defeitos, "\n".join(defeitos))

    def test_os_modelos_com_passo_do_titular_trazem_a_regra_inteira(self):
        for nome in ("CHECKLIST-PROJETO.md", "ROTEIRO-CORTE.md"):
            with self.subTest(nome=nome):
                texto = (TEMPLATES / nome).read_text(encoding="utf-8")
                self.assertTrue([c for c in comandos(texto) if GATILHO.search(c.texto)],
                                "o modelo deixou de ter passo de poder: tire o modelo desta lista")
                resto = texto.split(FORMA_FIXA, 1)[1].split("\n\n", 1)[0]
                for trecho in ("modelo da skill instalada", "nunca desta cópia", "Recuse o comando",
                               "<raiz>/projects/", "A sessão não muda estes passos"):
                    self.assertIn(trecho, " ".join(resto.split()))

    def test_o_arquivo_avulso_da_prova_11_tem_comando_e_nao_so_a_promessa(self):
        checklist = " ".join((TEMPLATES / "CHECKLIST-PROJETO.md").read_text(encoding="utf-8").split())
        self.assertIn('rm "<raiz no Ubuntu>/prova-escrita-<projeto>.txt"', checklist)
        self.assertNotIn("também se apaga", checklist)

    def test_os_dois_residuos_do_b13_estao_fechados(self):
        roteiro = (TEMPLATES / "ROTEIRO-CORTE.md").read_text(encoding="utf-8")
        self.assertRegex(roteiro, r"python3 -I -B <skill>/assets/host/preparo_host\.py registrar-projeto")
        checklist = (TEMPLATES / "CHECKLIST-PROJETO.md").read_text(encoding="utf-8")
        apaga = [c for c in comandos(checklist) if RM_R.search(c.texto)]
        self.assertTrue(apaga, "o passo que apaga a prova sumiu")
        for c in apaga:
            self.assertRegex(c.texto, r"case .*/projects/<projeto>/prova\)", "o comando tem de conferir o fim")
            self.assertIn("..", c.texto)


class VerificadorAcusaDeVerdade(unittest.TestCase):
    """Textos de exemplo: o verificador tem de acusar o defeito e calar quando o modelo está certo."""

    REGRA = f"> **{FORMA_FIXA}.** Copie do modelo.\n\n"

    def test_acusa_python_sem_isolamento_no_registrar_projeto(self):
        texto = self.REGRA + "```sh\npython3 <skill>/assets/host/preparo_host.py registrar-projeto --raiz x\n```\n"
        defeitos = acusar("X.md", texto)
        self.assertEqual(1, len(defeitos), defeitos)
        self.assertIn("X.md:4:", defeitos[0])
        self.assertIn("-B e -I", defeitos[0])

    def test_acusa_so_a_opcao_que_falta(self):
        texto = self.REGRA + "```sh\npython3 -I <skill>/scripts/importar.py copiar --plano p\n```\n"
        defeitos = acusar("X.md", texto)
        self.assertEqual(1, len(defeitos), defeitos)
        self.assertIn("sem -B:", defeitos[0])

    def test_calar_com_isolamento_inclusive_depois_de_outra_opcao(self):
        texto = self.REGRA + ("```sh\npython3 -I -B <skill>/scripts/importar.py copiar --plano p\n"
                              "python -X utf8 -I -B <skill>/scripts/x.py\n```\n")
        self.assertEqual([], acusar("X.md", texto))

    def test_acusa_passo_de_poder_sem_a_regra_no_arquivo(self):
        texto = "```sh\nbash <skill>/assets/host/wsl/preparar-wsl.sh --raiz x\n```\n"
        defeitos = acusar("X.md", texto)
        self.assertEqual(1, len(defeitos), defeitos)
        self.assertIn("sem a regra", defeitos[0])

    def test_acusa_sudo_em_trecho_entre_crases_sem_a_regra(self):
        defeitos = acusar("X.md", "Rode `sudo apt update` e volte.\n")
        self.assertEqual(1, len(defeitos), defeitos)

    def test_mencao_solta_nao_e_comando(self):
        texto = "O preparo roda com `sudo` e com `assets/host/wsl/preparar-wsl.sh` no Ubuntu, sem `rm`.\n"
        self.assertEqual([], acusar("X.md", texto))

    def test_acusa_rm_r_sem_conferir_o_caminho(self):
        for texto in (self.REGRA + '5. O titular apaga: `rm -r "<raiz>/projects/<projeto>/prova"`.\n',
                      self.REGRA + '```sh\nrm -rf "<raiz>/projects/<projeto>/prova"\n```\n'):
            with self.subTest(texto=texto[-40:]):
                defeitos = acusar("X.md", texto)
                self.assertEqual(1, len(defeitos), defeitos)
                self.assertIn("rm -r sem a conferência", defeitos[0])

    def test_acusa_rm_r_em_outras_grafias(self):
        grafias = ('rm -f -r "$a"', 'rm --recursive "$a"', 'rm -fr "$a"', 'rm "$a" -r', 'rm -f --recursive "$a"',
                   'Remove-Item -Recurse -Force "$a"', 'Remove-Item "$a" -recurse', 'rmdir /s /q "$a"')
        for grafia in grafias:
            with self.subTest(grafia=grafia):
                defeitos = acusar("X.md", self.REGRA + f"```sh\n{grafia}\n```\n")
                self.assertEqual(1, len(defeitos), defeitos)
                self.assertIn("rm -r sem a conferência", defeitos[0])

    def test_rm_sem_recursao_nao_e_rm_r(self):
        for texto in ('```sh\nrm -f "$a"\nrm -- "$a"\nls -r /x && rm "$a"\n```\n',
                      "Rode `rm arquivo.txt` e `Remove-Item arquivo.txt`.\n"):
            with self.subTest(texto=texto[:30]):
                self.assertEqual([], acusar("X.md", texto))

    def test_a_frase_sozinha_nao_basta_para_o_rm_r(self):
        """A frase "termina em" no parágrafo não vale como conferência: o comando tem de conferir o fim."""
        for texto in (self.REGRA + 'O caminho termina em /prova.\n\n```sh\nrm -r "$alvo"\n```\n',
                      self.REGRA + '5. Apague só se o caminho terminar em /prova: `rm -r "$alvo"`.\n'):
            with self.subTest(texto=texto[-40:]):
                defeitos = acusar("X.md", texto)
                self.assertEqual(1, len(defeitos), defeitos)
                self.assertIn("rm -r sem a conferência", defeitos[0])
                self.assertIn("no próprio comando", defeitos[0])

    def test_acusa_rm_r_fora_do_braco_que_confere(self):
        incondicional = 'alvo="$r"; case "$alvo" in */prova) echo ok ;; esac\nrm -r "$alvo"\n'
        braco_errado = 'case "$a" in *..*) rm -r "$a" ;; */prova) echo ok ;; esac\n'
        so_o_fim_no_texto = 'echo "(*.x)"; rm -r "$a"\n'
        for corpo in (incondicional, braco_errado, so_o_fim_no_texto):
            with self.subTest(corpo=corpo[:30]):
                defeitos = acusar("X.md", self.REGRA + "O caminho termina em /prova.\n\n```sh\n" + corpo + "```\n")
                self.assertEqual(1, len(defeitos), defeitos)

    def test_calar_rm_r_com_o_fim_conferido_no_proprio_comando(self):
        frase = self.REGRA + "O caminho tem de terminar em /prova.\n\n"
        corpos = ('case "$a" in *..*) echo recusado ;; */projects/p/prova) rm -r "$a" ;; *) echo recusado ;; esac\n',
                  'case "$a" in\n  */prova)\n    rm -rf "$a"\n    ;;\nesac\n',
                  '[[ "$a" == */prova ]] && rm -r "$a"\n',
                  'if [[ "$a" == */prova ]]; then rm -r "$a"; fi\n',
                  'if ($a -like "*\\prova") { Remove-Item -Recurse -Force $a }\n',
                  'if ($a.EndsWith("\\prova")) { Remove-Item -Recurse $a }\n')
        for corpo in corpos:
            with self.subTest(corpo=corpo[:40]):
                self.assertEqual([], acusar("X.md", frase + "```sh\n" + corpo + "```\n"))

    def test_acusa_rm_chamado_com_prefixo_de_caminho(self):
        for grafia in ('/bin/rm -rf "$a"', '/usr/bin/rm -r "$a"', '/bin/rm -f --recursive "$a"'):
            with self.subTest(grafia=grafia):
                defeitos = acusar("X.md", self.REGRA + f"```sh\n{grafia}\n```\n")
                self.assertEqual(1, len(defeitos), defeitos)
                self.assertIn("rm -r sem a conferência", defeitos[0])

    def test_condicao_negada_nao_confere_o_fim_do_caminho(self):
        negadas = ('[[ ! "$a" == */prova ]] && rm -r "$a"\n',
                   'if ! [[ "$a" == */prova ]]; then rm -r "$a"; fi\n',
                   'if (!$a.EndsWith("\\prova")) { Remove-Item -Recurse $a }\n',
                   'if (-not $a.EndsWith("\\prova")) { Remove-Item -Recurse $a }\n',
                   'if (-not ($a -like "*\\prova")) { Remove-Item -Recurse $a }\n')
        for corpo in negadas:
            with self.subTest(corpo=corpo[:40]):
                defeitos = acusar("X.md", self.REGRA + "O caminho termina em /prova.\n\n```sh\n" + corpo + "```\n")
                self.assertEqual(1, len(defeitos), defeitos)
                self.assertIn("no próprio comando", defeitos[0])

    def test_glob_so_de_barra_nao_confere_o_fim_do_caminho(self):
        so_barra = ('case "$a" in */) rm -r "$a" ;; esac\n',
                    '[[ "$a" == */ ]] && rm -r "$a"\n',
                    'if ($a -like "*\\") { Remove-Item -Recurse $a }\n')
        for corpo in so_barra:
            with self.subTest(corpo=corpo[:40]):
                defeitos = acusar("X.md", self.REGRA + "O caminho termina em /prova.\n\n```sh\n" + corpo + "```\n")
                self.assertEqual(1, len(defeitos), defeitos)
                self.assertIn("no próprio comando", defeitos[0])

    def test_acusa_python_pelos_outros_nomes(self):
        casos = {"py -3 <skill>/scripts/importar.py copiar --plano p": "-B e -I",
                 "py <skill>/scripts/importar.py copiar --plano p": "-B e -I",
                 "python3.12 <skill>/scripts/importar.py copiar --plano p": "-B e -I",
                 "py -3 -I <skill>/scripts/x.py": "sem -B:",
                 "python3.12 -B <skill>/scripts/x.py": "sem -I:"}
        for comando, esperado in casos.items():
            with self.subTest(comando=comando):
                defeitos = acusar("X.md", self.REGRA + f"```sh\n{comando}\n```\n")
                self.assertEqual(1, len(defeitos), defeitos)
                self.assertIn(esperado, defeitos[0])

    def test_calar_python_pelos_outros_nomes_isolados(self):
        texto = self.REGRA + ("```sh\npy -3 -I -B <skill>/scripts/x.py\npy -3.12 -I -B <skill>/scripts/x.py\n"
                              "python3.12 -I -B <skill>/scripts/x.py\n```\n")
        self.assertEqual([], acusar("X.md", texto))

    def test_le_bloco_cercado_por_til(self):
        sem_regra = acusar("X.md", "~~~sh\nsudo apt update\n~~~\n")
        self.assertEqual(1, len(sem_regra), sem_regra)
        self.assertIn("X.md:2:", sem_regra[0])
        com_regra = acusar("X.md", self.REGRA + '~~~sh\npython3 <skill>/scripts/x.py\nrm -r "$a"\n~~~\n')
        self.assertEqual(2, len(com_regra), com_regra)

    def test_cerca_de_crase_dentro_do_bloco_de_til_nao_fecha_o_bloco(self):
        texto = "~~~md\n```\nsudo apt update\n```\n~~~\n"
        defeitos = acusar("X.md", texto)
        self.assertEqual(1, len(defeitos), defeitos)
        self.assertIn("X.md:3:", defeitos[0])

    def test_comando_com_continuacao_por_barra_invertida_e_lido_inteiro(self):
        texto = self.REGRA + "```sh\npython3 " + chr(92) + "\n  <skill>/scripts/importar.py copiar --plano p\n```\n"
        defeitos = acusar("X.md", texto)
        self.assertEqual(1, len(defeitos), defeitos)


if __name__ == "__main__":
    unittest.main()
