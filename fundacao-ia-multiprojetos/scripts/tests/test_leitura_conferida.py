"""leitura_conferida.py (1.7.12, leva C, R3): a cópia conferida de código com nome de segredo copia os MESMOS bytes
que foram conferidos, sem seguir ligação na origem, numa pasta acima nem no destino, e recusa o que fica fora do teto.

Os nomes com "credentials" e "secret" e o valor fictício de senha são montados por partes: o fonte deste teste não
guarda nada com essa forma (varredura `test_pacote_sem_segredo_aparente.py`). Os casos com ligação, FIFO, vínculo
físico e abertura por descritor só rodam no POSIX (pulam no Windows)."""

from __future__ import annotations

import ast
import contextlib
import errno
import hashlib
import importlib.util
import io
import json
import os
import shutil
import stat
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from apoio import SCRIPTS, rodar_script


def carregar(nome: str, apelido: str):
    spec = importlib.util.spec_from_file_location(apelido, SCRIPTS / f"{nome}.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


MOD = carregar("leitura_conferida", "leitura_conferida_teste")
CRED = "cred" + "entials"
SEGR = "sec" + "ret"
LIMPO = b"export const nome = 'pacote';\nexport function soma(a: number, b: number) { return a + b; }\n"
VALOR = "Ver" + "ao2026xyz"
INDICIO = ("export const pass" + "word = \"" + VALOR + "\";\n").encode("utf-8")
POSIX = bool(MOD._COPIA._POR_DESCRITOR) and hasattr(os, "geteuid") and os.geteuid() != 0
HYPIT = ".tools/linux/media/node_modules/@hypit"
RAIZ = "/mnt/e/Raiz de exemplo"
KIT_CORE = SCRIPTS.parent / "assets" / "fundacao-kit" / "fundacao" / "core"


def recusa(funcao, *args) -> str:
    try:
        funcao(*args)
    except MOD.Recusa as r:
        return r.motivo
    raise AssertionError(f"não recusou: {args!r}")


class TestTetos(unittest.TestCase):
    """Rodam em qualquer sistema: só a forma, sem tocar no disco."""

    def test_aceita_os_tres_arquivos_do_hypit(self):
        for rel in (f"{HYPIT}/hypit/packages/runtime/src/{CRED}.ts", f"{HYPIT}/hypit/packages/cli/src/{SEGR}-input.ts",
                    f"{HYPIT}/runtime-local/dist/{CRED}.js", f"{HYPIT}/runtime-local/dist/{CRED}.d.ts"):
            self.assertEqual(MOD.validar_arquivo(rel), rel.split("/"))
        partes = MOD.validar_arquivo(f"src/{CRED}.ts")
        self.assertEqual(MOD.validar_como("credenciais.ts", partes), "credenciais.ts")

    def test_recusa_nome_fora_da_regra(self):
        self.assertIn("leia direto", recusa(MOD.validar_arquivo, "src/util.ts"))
        self.assertIn("leia direto", recusa(MOD.validar_arquivo, f"src/{CRED}-x/index.ts"))

    def test_recusa_extensao_fora_da_lista(self):
        for nome in (f"{CRED}.json", f"{SEGR}.yaml", f"{CRED}.sh", f"{SEGR}.md", f"{CRED}.txt", f"{CRED}.TS",
                     f"{SEGR}", f"{SEGR}.toml", f"{CRED}.ini"):
            self.assertIn("extensão", recusa(MOD.validar_arquivo, f"src/{nome}"), nome)

    def test_recusa_outra_regra_de_segredo_no_caminho(self):
        for rel in (f"secrets/{CRED}.ts", f"src/.ssh/{CRED}.ts", f"credentials/{SEGR}.ts", f"src/{SEGR}.pem",
                    f"src/{SEGR}-tok" + "en.ts", f"src/{CRED}.example", f"src/{SEGR}-pass" + "word.js"):
            self.assertIn("também casa outra regra de segredo", recusa(MOD.validar_arquivo, rel), rel)
        for rel in (".env", "src/id_rsa.ts"):  # barrados por outra regra, sem credentials nem secret no nome
            self.assertIn("só libera nomes com credentials ou secret", recusa(MOD.validar_arquivo, rel), rel)

    def test_recusa_caminho_fora_da_forma(self):
        nome = f"{CRED}.ts"
        for rel in (f"../x/{nome}", f"/abs/{nome}", f"a\\{nome}", f"a//{nome}", f"./{nome}", f"a/./{nome}",
                    f"src/*/{nome}", f"a?/{nome}", f"[a]/{nome}", f"{{a}}/{nome}", f"~/{nome}", f"C:/{nome}",
                    f"a b/{nome}", f"a./{nome}", f"a{chr(7)}/{nome}", f"a{chr(0x200B)}/{nome}",
                    "/".join(["a"] * 16 + [nome]), "a" * 395 + "/" + nome, f"data/{nome}", f".claude/{nome}",
                    f"x/.git/{nome}", f".GIT/{nome}", f"decisoes/{nome}", "", f"{nome}/"):
            recusa(MOD.validar_arquivo, rel)
        self.assertEqual(len(MOD.validar_arquivo("/".join(["a"] * 15 + [nome]))), 16)

    def test_recusa_como_fora_da_forma(self):
        partes = MOD.validar_arquivo(f"src/{CRED}.ts")
        for como in (f"x-{CRED}.ts", f"{SEGR}2.ts", "tok" + "en.ts", "a/b.ts", "b.js", f"{CRED}.ts",
                     f"{CRED.upper()}.ts", "con.ts", ".oculto.ts", "a.ts.", "a b.ts", "", "x.ts.example",
                     f"a{chr(0x202E)}.ts", "credenciais.d.js"):
            recusa(MOD.validar_como, como, partes)

    def test_recusa_pasta_fora_da_forma(self):
        self.assertEqual(MOD.validar_pasta("/mnt/e/Raiz de exemplo/projects/estudio-de-video"), "estudio-de-video")
        for pasta in ("relativo/projects/p", "/x/projects/P", "/x/projects/a--b", "/x/proj/p", "/x/projects/p/",
                      "/x/projects/../projects/p", "/x//projects/p", "/x/projects/con", "/x/projects/-p",
                      "C:\\x\\projects\\p", f"/x/projects/p{chr(10)}", "/x/projects/" + "a" * 41):
            recusa(MOD.validar_pasta, pasta)

    def test_recusa_saida_fora_da_forma(self):
        pasta = f"{RAIZ}/projects/estudio-de-video"
        self.assertEqual(MOD.validar_saida(f"{RAIZ}/projects/coord/outputs/leitura-conferida-x.json", pasta),
                         (f"{RAIZ}/projects/coord", ["outputs"], "leitura-conferida-x.json"))
        for saida in ("relativo.json", "/x/rel.txt", f"/x/{CRED}.json", f"/x/{SEGR}-rel.json", "/x/tok" + "en.json",
                      "/x/../rel.json", "/x/secrets/rel.json", "/x/rel.json/"):
            recusa(MOD.validar_saida, saida, pasta)

    def test_saida_presa_a_outputs_de_projeto_da_mesma_raiz(self):
        """Revisão de segurança c-leitura r1-2, defeito 1: o `--saida` não pode trocar perfil nem configuração."""
        pasta = f"{RAIZ}/projects/estudio-de-video"
        self.assertEqual(
            MOD.validar_saida(f"{RAIZ}/projects/coord/outputs/inicio-1.7.12/leitura-conferida-x.json", pasta),
            (f"{RAIZ}/projects/coord", ["outputs", "inicio-1.7.12"], "leitura-conferida-x.json"))
        for saida in (f"{RAIZ}/.claude/settings.json", "/home/usuario/.claude/settings.json",
                      f"{RAIZ}/projects/outro/package.json", f"{RAIZ}/projects/outro/tsconfig.json",
                      f"{RAIZ}/projects/outro/.claude/settings.json", f"{RAIZ}/projects/coord/outputs/rel.json",
                      f"{RAIZ}/projects/coord/leitura-conferida-x.json",
                      f"{RAIZ}/projects/coord/outputs/data/leitura-conferida-x.json",
                      f"{RAIZ}/projects/coord/outputs/.claude/leitura-conferida-x.json",
                      f"{RAIZ}/projects/coord/outputs/../.claude/leitura-conferida-x.json",
                      f"{RAIZ}/projects/coord/outputs/a b/leitura-conferida-x.json",
                      f"{RAIZ}/projects/Coord/outputs/leitura-conferida-x.json",
                      f"{RAIZ}/projects/coord/outputs/leitura-conferida-x.txt",
                      f"{RAIZ}/projects/coord/outputs/leitura-conferida-{SEGR}.json",
                      "/outra/raiz/projects/coord/outputs/leitura-conferida-x.json",
                      f"{RAIZ}/projectsx/coord/outputs/leitura-conferida-x.json"):
            self.assertIn("outputs", recusa(MOD.validar_saida, saida, pasta), saida)

    def _main_sem_disco(self, arquivo: str, saida: str):
        """`main` com a plataforma liberada e o disco proibido: o que tocar no disco faz o teste falhar."""
        tocou = AssertionError("tocou no disco antes de conferir a entrada")
        gravar = mock.Mock(side_effect=tocou)
        tela = io.StringIO()
        with mock.patch.multiple(MOD, _plataforma=mock.Mock(return_value=None),
                                 _pasta_sem_ligacao=mock.Mock(side_effect=tocou),
                                 liberar=mock.Mock(side_effect=tocou), gravar_relatorio=gravar), \
                contextlib.redirect_stdout(tela), contextlib.redirect_stderr(io.StringIO()):
            codigo = MOD.main(["liberar", "--pasta", f"{RAIZ}/projects/proj-teste", "--arquivo", arquivo,
                               "--como", "credenciais.ts", "--saida", saida])
        gravar.assert_not_called()
        return codigo, tela.getvalue()

    def test_saida_fora_da_pasta_fixa_recusa_antes_de_tocar_no_disco(self):
        codigo, tela = self._main_sem_disco(f"src/{CRED}.ts", f"{RAIZ}/.claude/settings.json")
        self.assertEqual(codigo, 2, tela)
        self.assertIn("NAO COPIADO (--saida:", tela)

    def test_recusa_de_forma_nao_grava_relatorio(self):
        """Revisão de segurança c-leitura r1-2, defeito 1: nada gravado antes de conferir `--pasta` e `--arquivo`."""
        saida = f"{RAIZ}/projects/coord/outputs/leitura-conferida-x.json"
        codigo, tela = self._main_sem_disco("src/util.ts", saida)
        self.assertEqual(codigo, 2, tela)
        self.assertIn("leia direto", tela)
        codigo, tela = self._main_sem_disco(f"../{CRED}.ts", saida)
        self.assertEqual(codigo, 2, tela)
        self.assertIn("--arquivo", tela)

    def test_listas_iguais_as_do_kit(self):
        """`PASTAS_PROTEGIDAS` e `ID_PROJETO` copiam o kit (`core/aberturas_regras.py`, `core/paths.py`): se o kit
        mudar, este teste acusa (lido pela árvore de sintaxe, sem importar o kit)."""
        def atribuicoes(arquivo: Path) -> dict:
            achadas = {}
            for no in ast.parse(arquivo.read_text(encoding="utf-8")).body:
                if isinstance(no, ast.Assign) and len(no.targets) == 1 and isinstance(no.targets[0], ast.Name):
                    achadas[no.targets[0].id] = no.value
            return achadas

        regras, caminhos = atribuicoes(KIT_CORE / "aberturas_regras.py"), atribuicoes(KIT_CORE / "paths.py")
        self.assertEqual(MOD.PASTAS_PROTEGIDAS, ast.literal_eval(regras["PASTAS_PROTEGIDAS"]))
        self.assertEqual(MOD.ID_PROJETO.pattern, ast.literal_eval(regras["ID_PROJETO"].args[0]))
        self.assertEqual(f"^{MOD.ID_PROJETO.pattern}$", ast.literal_eval(caminhos["ID_RE"].args[0]))

    def test_veredito_igual_ao_do_segredos_conferir(self):
        seg = carregar("segredos", "segredos_para_leitura_conferida")
        base = Path(tempfile.mkdtemp(prefix="leitura-conferida-veredito-"))
        self.addCleanup(shutil.rmtree, base, True)
        for nome, dados in ((f"{CRED}.ts", LIMPO), (f"{CRED}.ts", INDICIO), (f"{SEGR}-x.js", b"\x00bin\n")):
            arquivo = base / nome
            arquivo.write_bytes(dados)
            esperado = seg.conferir(arquivo)["arquivos"][0]
            obtido = MOD.conferir_bytes(dados, nome)
            for campo in ("veredito", "achados", "exemplos"):
                self.assertEqual(obtido.get(campo), esperado.get(campo), (nome, campo))
        self.assertEqual(MOD.conferir_bytes(INDICIO, f"{CRED}.ts")["veredito"], "indicio-forte")
        self.assertNotIn(VALOR, json.dumps(MOD.conferir_bytes(INDICIO, f"{CRED}.ts")))

    def test_caracterizacao_a_composicao_de_antes_copia_os_bytes_novos(self):
        """O que o R3 fecha: conferir (segredos.py) e depois copiar (copia_segura.py) relê a origem, e nada no
        relatório prende os bytes conferidos."""
        seg = carregar("segredos", "segredos_caracterizacao")
        copia = carregar("copia_segura", "copia_segura_caracterizacao")
        base = Path(os.path.realpath(tempfile.mkdtemp(prefix="leitura-conferida-antes-")))
        self.addCleanup(shutil.rmtree, base, True)
        origem = base / f"{CRED}.ts"
        origem.write_bytes(LIMPO)
        relatorio = seg.conferir(origem)
        self.assertEqual(relatorio["arquivos"][0]["veredito"], "sem-indicio")
        self.assertNotIn("sha256", json.dumps(relatorio))
        origem.write_bytes(INDICIO)  # a sessão troca o arquivo entre a conferência e a cópia
        copia.copiar_conferindo(origem, base / "credenciais.ts", modo=None)
        self.assertEqual((base / "credenciais.ts").read_bytes(), INDICIO)

    @unittest.skipIf(POSIX, "no POSIX a ferramenta roda; a recusa vale fora dele")
    def test_fora_do_posix_recusa_sem_tocar_em_nada(self):
        base = Path(tempfile.mkdtemp(prefix="leitura-conferida-win-"))
        self.addCleanup(shutil.rmtree, base, True)
        proj = base / "projects" / "proj-teste"
        proj.mkdir(parents=True)
        (proj / f"{CRED}.ts").write_bytes(LIMPO)
        r = rodar_script("leitura_conferida.py", "liberar", "--pasta", proj.as_posix(), "--arquivo", f"{CRED}.ts",
                         "--como", "credenciais.ts", "--saida", (base / "rel.json").as_posix(), timeout=60)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("NAO COPIADO", r.stdout)
        self.assertIn("só no Ubuntu", r.stdout)
        self.assertEqual(sorted(p.name for p in proj.iterdir()), [f"{CRED}.ts"])
        self.assertFalse((base / "rel.json").exists())


class DiscoFalso:
    """Dublê do `os` que `_gravar_copia` e `_apagar_se_for` usam: nomes -> inode, inode -> bytes, descritores.
    Grava aos pedaços de 7 bytes (como um `write` curto). Os ganchos simulam o que outro processo faria no meio."""

    O_RDWR, O_CREAT, O_EXCL, SEEK_SET = os.O_RDWR, os.O_CREAT, os.O_EXCL, os.SEEK_SET

    def __init__(self):
        self.nomes, self.dados, self.abertos, self._ino = {}, {}, {}, 100
        self.ao_gravar = self.depois_do_fsync = self.ao_reler = None

    def novo(self, nome: str, dados: bytes) -> int:
        self._ino += 1
        self.nomes[nome], self.dados[self._ino] = self._ino, bytearray(dados)
        return self._ino

    @staticmethod
    def _st(ino: int):
        return types.SimpleNamespace(st_dev=1, st_ino=ino, st_mode=stat.S_IFREG | 0o644, st_nlink=1)

    def open(self, nome, flags, modo=0o777, *, dir_fd=None):
        if flags & os.O_EXCL and nome in self.nomes:
            raise FileExistsError(errno.EEXIST, "existe", nome)
        fd = 1000 + self.novo(nome, b"")
        self.abertos[fd] = [self._ino, 0]
        return fd

    def fstat(self, fd):
        return self._st(self.abertos[fd][0])

    def write(self, fd, vista):
        if self.ao_gravar:
            self.ao_gravar()
        pedaco = bytes(vista[:7])
        self.dados[self.abertos[fd][0]] += pedaco
        return len(pedaco)

    def fsync(self, fd):
        if self.depois_do_fsync:
            self.depois_do_fsync()

    def lseek(self, fd, pos, _de):
        self.abertos[fd][1] = pos
        return pos

    def read(self, fd, n):
        ino, pos = self.abertos[fd]
        bloco = bytes(self.dados[ino][pos:pos + n])
        self.abertos[fd][1] = pos + len(bloco)
        return self.ao_reler(bloco) if self.ao_reler and bloco else bloco

    def stat(self, nome, *, dir_fd=None, follow_symlinks=True):
        if nome not in self.nomes:
            raise FileNotFoundError(errno.ENOENT, "não existe", nome)
        return self._st(self.nomes[nome])

    def unlink(self, nome, *, dir_fd=None):
        del self.nomes[nome]

    def close(self, fd):
        del self.abertos[fd]


class TestGravarCopiaComDiscoFalso(unittest.TestCase):
    """Os ramos de `_gravar_copia` que o disco de verdade não reproduz sob comando (revisão r1-1, defeitos 2 e 3).
    Rodam em qualquer sistema: o `os` do módulo vira o `DiscoFalso` só durante a chamada."""

    COMO = "credenciais.ts"
    SHA = hashlib.sha256(LIMPO).hexdigest()

    def setUp(self):
        self.disco = DiscoFalso()

    def gravar(self):
        with mock.patch.object(MOD, "os", self.disco):
            return MOD._gravar_copia(7, self.COMO, LIMPO, self.SHA)

    def recusa_da_gravacao(self) -> "MOD.Recusa":
        with self.assertRaises(MOD.Recusa) as ctx:
            self.gravar()
        self.assertEqual(self.disco.abertos, {})  # nenhum descritor esquecido
        return ctx.exception

    def test_grava_os_mesmos_bytes(self):
        self.gravar()
        self.assertEqual(bytes(self.disco.dados[self.disco.nomes[self.COMO]]), LIMPO)
        self.assertEqual(self.disco.abertos, {})

    def test_interrompida_no_meio_apaga_o_pedaco_e_repassa(self):
        vezes = []

        def ctrl_c():
            vezes.append(1)
            if len(vezes) == 3:
                raise KeyboardInterrupt

        self.disco.ao_gravar = ctrl_c
        with self.assertRaises(KeyboardInterrupt):
            self.gravar()
        self.assertNotIn(self.COMO, self.disco.nomes)  # o próximo `liberar` não esbarra em "já existe"
        self.assertEqual(self.disco.abertos, {})

    def test_destino_que_aparece_antes_da_criacao_recusa_e_fica_intacto(self):
        ino = self.disco.novo(self.COMO, b"de outro\n")
        r = self.recusa_da_gravacao()
        self.assertEqual(r.codigo, 2)
        self.assertIn("apareceu durante a conferência", r.motivo)
        self.assertEqual((self.disco.nomes[self.COMO], bytes(self.disco.dados[ino])), (ino, b"de outro\n"))

    def test_releitura_diferente_apaga_a_copia(self):
        self.disco.ao_reler = lambda bloco: bloco.replace(b"soma", b"SOMA")
        r = self.recusa_da_gravacao()
        self.assertEqual(r.codigo, 1)
        self.assertIn("não confere com os bytes conferidos", r.motivo)
        self.assertNotIn(self.COMO, self.disco.nomes)

    def test_nome_trocado_depois_da_gravacao_nao_apaga_o_de_outro(self):
        trocado = []
        self.disco.depois_do_fsync = lambda: trocado.append(self.disco.novo(self.COMO, b"de outro\n"))
        r = self.recusa_da_gravacao()
        self.assertEqual(r.codigo, 1)
        self.assertIn("nome foi trocado", r.motivo)
        self.assertEqual(self.disco.nomes[self.COMO], trocado[0])
        self.assertEqual(bytes(self.disco.dados[trocado[0]]), b"de outro\n")


@unittest.skipUnless(POSIX, "abertura por descritor, ligação, FIFO e vínculo físico: só no POSIX, sem root")
class TestLiberarPosix(unittest.TestCase):
    def setUp(self):
        self.base = Path(os.path.realpath(tempfile.mkdtemp(prefix="leitura-conferida-")))
        self.addCleanup(shutil.rmtree, self.base, True)
        self.proj = self.base / "raiz" / "projects" / "proj-teste"
        self.rel_pasta = "node_modules/@escopo/pacote/src"
        self.pkg = self.proj / self.rel_pasta
        self.pkg.mkdir(parents=True)
        self.fora = self.base / "fora"
        self.fora.mkdir()
        self.outputs = self.base / "raiz" / "projects" / "coord" / "outputs"
        self.outputs.mkdir(parents=True)
        self.saida = self.outputs / "leitura-conferida-relatorio.json"
        self.nome = f"{CRED}.ts"
        self.origem = self.pkg / self.nome
        self.copia = self.pkg / "credenciais.ts"

    def rodar(self, *, pasta: Path | None = None, como: str = "credenciais.ts"):
        tela = io.StringIO()
        with contextlib.redirect_stdout(tela), contextlib.redirect_stderr(io.StringIO()):
            codigo = MOD.main(["liberar", "--pasta", str(pasta or self.proj), "--arquivo",
                               f"{self.rel_pasta}/{self.nome}", "--como", como, "--saida", str(self.saida)])
        rel = json.loads(self.saida.read_text(encoding="utf-8")) if self.saida.is_file() else None
        return codigo, tela.getvalue(), rel

    def test_caminho_feliz_copia_os_mesmos_bytes(self):
        self.origem.write_bytes(LIMPO)
        codigo, tela, rel = self.rodar()
        self.assertEqual(codigo, 0, tela)
        # Lote s-pequenos, item 3 (R2-ATUALIZADOR-2): "sem indício" não é "limpo"; a tela não promete mais.
        self.assertEqual(tela.strip(), f"{self.nome}: SEM INDÍCIO (não é prova de que não há segredo), copiado como "
                                       "credenciais.ts")
        self.assertNotIn("LIMPO", tela)
        self.assertEqual(self.copia.read_bytes(), LIMPO)
        self.assertTrue(stat.S_ISREG(os.lstat(self.copia).st_mode))
        self.assertEqual(rel["sha256"], hashlib.sha256(LIMPO).hexdigest())
        self.assertEqual((rel["resultado"], rel["copiado"], rel["bytes"]), ("copiado", True, len(LIMPO)))
        self.assertEqual((rel["projeto"], rel["copia"]), ("proj-teste", f"{self.rel_pasta}/credenciais.ts"))
        self.assertEqual(rel["schema_version"], "fundacao.leitura_conferida/1")
        self.assertIn("não é prova", rel["aviso"])
        self.assertNotIn("soma", self.saida.read_text(encoding="utf-8"))
        self.assertEqual([p.name for p in self.outputs.iterdir()], [self.saida.name])

    def test_troca_durante_a_conferencia_copia_os_bytes_conferidos(self):
        self.origem.write_bytes(LIMPO)
        real = MOD._SEG.examinar_texto

        def trocando(texto, nome):
            self.origem.write_bytes(INDICIO)
            return real(texto, nome)

        with mock.patch.object(MOD._SEG, "examinar_texto", side_effect=trocando):
            codigo, tela, rel = self.rodar()
        self.assertEqual(codigo, 0, tela)
        self.assertEqual(self.origem.read_bytes(), INDICIO)
        self.assertEqual(self.copia.read_bytes(), LIMPO)
        self.assertEqual(rel["sha256"], hashlib.sha256(LIMPO).hexdigest())

    def test_com_indicio_nao_copia_nem_mostra_o_valor(self):
        self.origem.write_bytes(INDICIO)
        codigo, tela, rel = self.rodar()
        self.assertEqual(codigo, 1, tela)
        self.assertIn("NAO COPIADO", tela)
        self.assertFalse(os.path.lexists(self.copia))
        self.assertEqual((rel["veredito"], rel["resultado"], rel["copiado"]), ("indicio-forte", "nao-copiado", False))
        self.assertEqual(rel["achados"][0]["chave"], "pass" + "word")
        self.assertNotIn("sha256", rel)
        self.assertNotIn(VALOR, self.saida.read_text(encoding="utf-8") + tela)

    def test_origem_ligacao_recusa(self):
        alvo = self.fora / "alvo.ts"
        alvo.write_bytes(LIMPO)
        self.origem.symlink_to(alvo)
        codigo, tela, rel = self.rodar()
        self.assertEqual(codigo, 2, tela)
        self.assertIn("ligação", tela)
        self.assertFalse(os.path.lexists(self.copia))
        self.assertEqual(rel["resultado"], "recusado")

    def test_pasta_acima_ligacao_recusa(self):
        (self.fora / "src").mkdir()
        (self.fora / "src" / self.nome).write_bytes(LIMPO)
        self.pkg.rmdir()
        self.pkg.symlink_to(self.fora / "src", target_is_directory=True)
        codigo, tela, _rel = self.rodar()
        self.assertEqual(codigo, 2, tela)
        self.assertIn("pasta do caminho", tela)
        self.assertEqual(sorted(p.name for p in (self.fora / "src").iterdir()), [self.nome])

    def test_pasta_do_projeto_ligacao_recusa(self):
        self.origem.write_bytes(LIMPO)
        ligada = self.proj.parent / "outro"
        ligada.symlink_to(self.proj, target_is_directory=True)
        codigo, tela, _rel = self.rodar(pasta=ligada)
        self.assertEqual(codigo, 2, tela)
        self.assertFalse(os.path.lexists(self.copia))

    def test_destino_ligacao_recusa_e_o_alvo_fica_intacto(self):
        self.origem.write_bytes(LIMPO)
        alvo = self.fora / "alvo.ts"
        alvo.write_bytes(b"de fora\n")
        self.copia.symlink_to(alvo)
        codigo, tela, _rel = self.rodar()
        self.assertEqual(codigo, 2, tela)
        self.assertIn("já existe", tela)
        self.assertTrue(os.path.islink(self.copia))
        self.assertEqual(alvo.read_bytes(), b"de fora\n")

    def test_destino_que_ja_existe_recusa(self):
        self.origem.write_bytes(LIMPO)
        self.copia.write_bytes(b"velho\n")
        codigo, tela, _rel = self.rodar()
        self.assertEqual(codigo, 2, tela)
        self.assertEqual(self.copia.read_bytes(), b"velho\n")

    def test_vinculo_fisico_recusa(self):
        alvo = self.fora / "alvo.ts"
        alvo.write_bytes(LIMPO)
        os.link(alvo, self.origem)
        codigo, tela, _rel = self.rodar()
        self.assertEqual(codigo, 2, tela)
        self.assertIn("vínculo físico", tela)
        self.assertFalse(os.path.lexists(self.copia))

    def test_fifo_nao_trava(self):
        try:
            os.mkfifo(self.origem)
        except OSError as exc:  # 28/11 no Ubuntu: pasta temporária num disco do Windows (drvfs) não aceita FIFO
            if exc.errno not in {errno.EOPNOTSUPP, getattr(errno, "ENOTSUP", errno.EOPNOTSUPP)}:
                raise
            self.skipTest(f"o disco da pasta temporária não aceita FIFO ({exc}): sem FIFO, nada a conferir aqui")
        r = rodar_script("leitura_conferida.py", "liberar", "--pasta", self.proj, "--arquivo",
                         f"{self.rel_pasta}/{self.nome}", "--como", "credenciais.ts", "--saida", self.saida,
                         timeout=60)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("não é arquivo comum", r.stdout)
        self.assertFalse(os.path.lexists(self.copia))

    def test_acima_do_teto_e_binario_nao_copiam(self):
        self.origem.write_bytes(b"x" * 11)
        with mock.patch.object(MOD, "TETO_BYTES", 10):
            codigo, tela, _rel = self.rodar()
        self.assertEqual(codigo, 1, tela)
        self.assertIn("teto", tela)
        self.origem.write_bytes(b"\x00binario\n")
        codigo, tela, rel = self.rodar()
        self.assertEqual(codigo, 1, tela)
        self.assertEqual(rel["veredito"], "binario")
        self.assertFalse(os.path.lexists(self.copia))

    def test_inexistente_recusa(self):
        codigo, tela, _rel = self.rodar()
        self.assertEqual(codigo, 2, tela)
        self.assertIn("não existe", tela)

    def test_root_recusado(self):
        self.origem.write_bytes(LIMPO)
        with mock.patch.object(MOD.os, "geteuid", return_value=0):
            codigo, tela, rel = self.rodar()
        self.assertEqual(codigo, 2, tela)
        self.assertIn("root", tela)
        self.assertIsNone(rel)
        self.assertFalse(os.path.lexists(self.copia))

    def test_relatorio_troca_ligacao_sem_segui_la(self):
        self.origem.write_bytes(LIMPO)
        alvo = self.fora / "alvo.json"
        alvo.write_bytes(b"{}\n")
        self.saida.symlink_to(alvo)
        codigo, tela, rel = self.rodar()
        self.assertEqual(codigo, 0, tela)
        self.assertFalse(os.path.islink(self.saida))
        self.assertEqual(rel["resultado"], "copiado")
        self.assertEqual(alvo.read_bytes(), b"{}\n")

    def test_saida_com_ligacao_no_caminho_recusa_sem_copiar(self):
        self.origem.write_bytes(LIMPO)
        (self.fora / "outputs").mkdir()
        self.outputs.rmdir()
        self.outputs.symlink_to(self.fora / "outputs", target_is_directory=True)
        codigo, tela, rel = self.rodar()
        self.assertEqual(codigo, 2, tela)
        self.assertIn("--saida", tela)
        self.assertIsNone(rel)
        self.assertFalse(os.path.lexists(self.copia))
        self.assertEqual(list((self.fora / "outputs").iterdir()), [])

    def test_saida_em_outputs_que_nao_existe_recusa_sem_copiar(self):
        self.origem.write_bytes(LIMPO)
        self.outputs.rmdir()
        codigo, tela, _rel = self.rodar()
        self.assertEqual(codigo, 2, tela)
        self.assertIn("não existe", tela)
        self.assertFalse(os.path.lexists(self.copia))


class TextoDaTela(unittest.TestCase):
    """Lote s-pequenos, item 3 (R2-ATUALIZADOR-2, só o texto): a linha da tela e o docstring dizem "SEM INDÍCIO (não é
    prova de que não há segredo)", nunca "LIMPO". Lê o código (a tela de verdade só roda no POSIX: TestLiberarPosix)."""

    def test_a_tela_e_o_docstring_nao_dizem_limpo(self):
        texto = (SCRIPTS / "leitura_conferida.py").read_text(encoding="utf-8")
        self.assertNotIn("LIMPO", texto)
        self.assertGreaterEqual(texto.count("SEM INDÍCIO (não é prova de que não há segredo)"), 2, "tela e docstring")
        self.assertIn("SEM INDÍCIO", MOD.__doc__)


if __name__ == "__main__":
    unittest.main()
