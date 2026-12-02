"""1.7.12, lote c-host-2 (H2): o `$` de uma expressão aceita uma quebra de linha no fim do texto.

`PADRAO.match("nome\\n")` com o padrão terminado em `$` aceita o nome com a quebra no fim; `fullmatch` (ou `\\Z`) não.
O `preparo_host.py` e o `preparo_skills.py` conferem nomes, endereços, caminhos e SHA-256 que depois vão para o perfil,
para a ficha e para comandos: a quebra de linha escondida no fim não pode passar.

- Estrutural: nenhum `.match(` dos dois arquivos tem padrão terminado em `$` (o detector tem prova própria, para o teste
  não ficar vazio).
- Comportamento: a entrada com quebra de linha no fim é recusada onde antes passava (a mesma entrada sem a quebra
  continua aceita: prova de controle).

Nada é gravado fora de pastas temporárias; nenhum programa roda.
"""

from __future__ import annotations

import ast
import os
import re
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from test_host_projeto_apoio import carregar_preparo

SKILL = Path(__file__).resolve().parents[2]
ARQUIVOS = (SKILL / "assets" / "host" / "preparo_host.py", SKILL / "assets" / "host" / "preparo_skills.py")
HEX64 = "a" * 64
NL = chr(10)


def _texto_final(no, textos=None) -> str | None:
    """O texto fixo do padrão: uma constante, uma variável de texto já vista (`textos`) ou a soma de textos (as partes
    desconhecidas contam como vazias, então o `$` no fim de uma parte conhecida é visto, de propósito)."""
    if isinstance(no, ast.Constant) and isinstance(no.value, str):
        return no.value
    if isinstance(no, ast.Name):
        return (textos or {}).get(no.id)
    if isinstance(no, ast.BinOp) and isinstance(no.op, ast.Add):
        esquerda, direita = _texto_final(no.left, textos), _texto_final(no.right, textos)
        return None if esquerda is None and direita is None else (esquerda or "") + (direita or "")
    return None


def _cifrao_no_fim(padrao: str | None) -> bool:
    """`$` sem barra antes, no fim do padrão, antes de `)` ou antes de `|`: em todos o `$` aceita a quebra de linha."""
    return bool(padrao) and re.search("(?<!" + chr(92) * 2 + r")\$(?=[)|]|\Z)", padrao) is not None


def _e_re_compile(no) -> bool:
    return (isinstance(no, ast.Call) and isinstance(no.func, ast.Attribute) and no.func.attr == "compile"
            and isinstance(no.func.value, ast.Name) and no.func.value.id == "re" and bool(no.args))


def match_com_cifrao(fonte: str) -> list[int]:
    """As linhas com `.match(` cujo padrão termina em `$` (que não seja `\\$`): `re.match("...$", x)`, `PADRAO.match(x)`
    com `PADRAO = re.compile("...$")` e `re.compile("...$").match(x)`."""
    arvore = ast.parse(fonte)
    atribuicoes = sorted((n for n in ast.walk(arvore) if isinstance(n, ast.Assign)), key=lambda n: n.lineno)
    textos, compilados = {}, {}
    for no in atribuicoes:  # em ordem de linha: `PARTE = ...` antes de `re.compile(PARTE)`
        for alvo in no.targets:
            if not isinstance(alvo, ast.Name):
                continue
            if _e_re_compile(no.value):
                compilados[alvo.id] = _texto_final(no.value.args[0], textos)
            elif (texto := _texto_final(no.value, textos)) is not None:
                textos[alvo.id] = texto
    achadas = []
    for no in ast.walk(arvore):
        if not (isinstance(no, ast.Call) and isinstance(no.func, ast.Attribute) and no.func.attr == "match"):
            continue
        dono, padrao = no.func.value, None
        if isinstance(dono, ast.Name) and dono.id == "re" and no.args:
            padrao = _texto_final(no.args[0], textos)
        elif isinstance(dono, ast.Name):
            padrao = compilados.get(dono.id)
        elif isinstance(dono, ast.Attribute):  # `modulo.PADRAO.match(...)`: vale o nome do compilado
            padrao = compilados.get(dono.attr)
        elif _e_re_compile(dono):
            padrao = _texto_final(dono.args[0], textos)
        # `$` no fim, antes de `)` ou de `|` (como em `(?:/|$)`): todos aceitam a quebra de linha no fim
        if _cifrao_no_fim(padrao):
            achadas.append(no.lineno)
    return sorted(achadas)


class DetectorDeCifrao(unittest.TestCase):
    """O teste estrutural só vale se o detector acusa o que tem de acusar."""

    def test_acusa_as_tres_formas(self):
        fonte = ('import re\nP = re.compile(r"^a$")\nQ = re.compile(r"^b" + r"c$")\n'
                 'def f(x):\n    return re.match(r"^a$", x), P.match(x), Q.match(x), re.compile("z$").match(x)\n')
        self.assertEqual(match_com_cifrao(fonte), [5, 5, 5, 5])

    def test_acusa_o_cifrao_dentro_de_grupo(self):
        fonte = 'import re' + chr(10) + 're.match(r"^/mnt/([a-z])(?:/|$)", x)' + chr(10)
        self.assertEqual(match_com_cifrao(fonte), [2])

    def test_acusa_o_compilado_de_outro_modulo_a_variavel_de_texto_e_o_cifrao_antes_de_parenteses(self):
        barra = chr(92)
        fonte = ('import re\nP = re.compile(r"^a$")\nTEXTO = r"^b$"\nPARTE = r"^c" + r"d$"\nQ = re.compile(PARTE)\n'
                 'def f(x, mod):\n    return (mod.P.match(x), re.match(TEXTO, x), Q.match(x), re.match(r"^(a$)", x),\n'
                 '            re.match(r"^(?:a$|b)", x), re.match(r"^(?:a|b$)c", x))\n')
        # a última (`b$` no meio, antes de `)`) e a penúltima (`a$|`) também aceitam a quebra de linha no fim do ramo
        self.assertEqual(match_com_cifrao(fonte), [7, 7, 7, 7, 8, 8])
        sem = ('import re\nTEXTO = r"^b' + barra + '$"\ndef f(x):\n    return (re.match(TEXTO, x), '
               're.match(r"^(a' + barra + '$)", x), re.match(r"^(a' + barra + '$)", x))\n')
        self.assertEqual(match_com_cifrao(sem), [])

    def test_nao_acusa_fullmatch_nem_fim_absoluto_nem_padrao_sem_cifrao(self):
        fonte = ('import re\nP = re.compile(r"^a$")\ndef f(x):\n    return (P.fullmatch(x), re.fullmatch(r"a$", x), '
                 're.match(r"^a(?:/|' + chr(92) + 'Z)", x), re.match(r"^[A-Za-z]:", x), re.match(r"a' + chr(92) + '$", x))\n')
        self.assertEqual(match_com_cifrao(fonte), [])


class SemMatchComCifrao(unittest.TestCase):
    def test_nenhum_match_dos_dois_arquivos_termina_em_cifrao(self):
        for arquivo in ARQUIVOS:
            with self.subTest(arquivo=arquivo.name):
                achadas = match_com_cifrao(arquivo.read_text(encoding="utf-8"))
                self.assertEqual(achadas, [], f"{arquivo.name}: `.match(` com padrão terminado em `$` nas linhas {achadas}: "
                                             "use fullmatch, ou \\Z no meio do padrão")

    def test_os_dois_arquivos_existem_e_tem_fullmatch(self):
        for arquivo in ARQUIVOS:
            self.assertIn(".fullmatch(", arquivo.read_text(encoding="utf-8"), arquivo.name)


class QuebraDeLinhaNoFim(unittest.TestCase):
    """Cada entrada com a quebra de linha no fim era aceita pelo `.match` + `$`; agora é recusada."""

    @classmethod
    def setUpClass(cls):
        cls.m = carregar_preparo()
        cls.ps = cls.m.preparo_skills()

    def test_nome_de_skill_e_de_agente_com_quebra_no_fim(self):
        self.m.negar_skills({}, ["boa"])
        self.m.negar_agentes({}, ["boa"])
        with self.assertRaises(self.m.EntradaInvalida):
            self.m.negar_skills({}, ["boa" + NL])
        with self.assertRaises(self.m.EntradaInvalida):
            self.m.negar_agentes({}, ["boa" + NL])

    def _item_mcp(self, **mudancas) -> dict:
        item = {"nome": "escritorio", "origem": "url", "url": "https://a.example/x", "ferramentas": ["consulta"]}
        return {"mcp": [{**item, **mudancas}]}

    def test_url_do_mcp_com_quebra_no_fim(self):
        self.assertEqual(self.m.mcp_da_ficha(self._item_mcp())["url"], "https://a.example/x")  # controle
        with self.assertRaises(self.m.EntradaInvalida) as ctx:
            self.m.mcp_da_ficha(self._item_mcp(url="https://a.example/x" + NL))
        self.assertIn("URL do servidor", str(ctx.exception))

    def test_ferramenta_do_mcp_com_quebra_no_fim(self):
        self.assertEqual(self.m.mcp_da_ficha(self._item_mcp())["ferramentas"], ["mcp__escritorio__consulta"])  # controle
        for campo in ("ferramentas", "ocultar"):
            with self.subTest(campo=campo):
                item = self._item_mcp(**({"ocultar": ["apaga" + NL]} if campo == "ocultar" else
                                         {"ferramentas": ["consulta" + NL]}))
                with self.assertRaises(self.m.EntradaInvalida) as ctx:
                    self.m.mcp_da_ficha(item)
                self.assertIn("nome de ferramenta", str(ctx.exception))

    def test_nome_de_ficha_com_quebra_no_fim_nao_entra_na_lista_da_pasta(self):
        with tempfile.TemporaryDirectory() as pasta:
            with mock.patch.object(self.m.os, "listdir", return_value=["ficha-v1.json", "ficha-v2.json" + NL]):
                self.assertEqual(self.m._fichas_na_pasta(Path(pasta)), ["ficha-v1.json"])

    def test_caminho_do_registro_com_quebra_no_fim(self):
        self.assertEqual(self.m.pasta_do_windows("/mnt/e/origem"), "E:\\origem")  # controle
        self.assertIsNone(self.m.pasta_do_windows("/mnt/e/origem" + NL))

    @unittest.skipUnless(os.name == "nt", "o ramo de /mnt/<x> em _visao_local é o do Windows")
    def test_visao_local_do_caminho_do_ubuntu_com_quebra_no_fim(self):
        self.assertEqual(self.m._visao_local("/mnt/e/origem"), Path("E:\\origem"))  # controle
        self.assertEqual(self.m._visao_local("/mnt/e/origem" + NL), Path("/mnt/e/origem" + NL))  # não é lido como E:\

    def test_forma_do_caminho_no_drvfs_com_quebra_no_fim(self):
        self.assertEqual(self.m.forma_do_caminho("/mnt/e", next(iter(self.m.FS_DRVFS))), "drvfs:/mnt/e")  # controle
        self.assertIsNone(self.m.forma_do_caminho("/mnt/e" + NL, next(iter(self.m.FS_DRVFS))))

    def test_sha256_do_plugin_com_quebra_no_fim(self):
        def skill(sha_md: str) -> list[dict]:
            return [{"skill": "busca", "skill_md_sha256": sha_md,
                     "scripts": [{"nome": "a.py", "caminho": "scripts/a.py", "sha256": HEX64, "modo": "0644"}]}]
        self.assertEqual(len(self.ps.scripts_do_plugin("kit", skill(HEX64))), 1)  # controle
        with self.assertRaises(self.m.EntradaInvalida):
            self.ps.scripts_do_plugin("kit", skill(HEX64 + NL))
        outra = skill(HEX64)
        outra[0]["scripts"][0]["sha256"] = HEX64 + NL
        with self.assertRaises(self.m.EntradaInvalida):
            self.ps.scripts_do_plugin("kit", outra)

    def test_nome_de_roda_com_quebra_no_fim(self):
        with tempfile.TemporaryDirectory() as pasta:
            real = Path(pasta) / "pacote-1.0-py3-none-any.whl"
            real.write_bytes(b"roda de ensaio")
            st = real.stat()

            def entrada(nome: str):
                return types.SimpleNamespace(name=nome, path=str(real), stat=lambda follow_symlinks=True: st)

            for nome, recusa in (("pacote-1.0-py3-none-any.whl", False), ("pacote-1.0-py3-none-any.whl" + NL, True)):
                with self.subTest(nome=nome), mock.patch.object(self.ps.os, "scandir", return_value=[entrada(nome)]):
                    if recusa:
                        with self.assertRaises(self.m.EntradaInvalida) as ctx:
                            self.ps.listar_rodas(pasta)
                        self.assertIn("nome de roda", str(ctx.exception))
                    else:
                        self.assertEqual([r["nome"] for r in self.ps.listar_rodas(pasta)], [nome])

    def test_conferir_rodas_recusa_nome_fora_da_forma_com_entrada_invalida(self):
        # Antes: RODA.fullmatch dava None e m["dist"] levantava TypeError em vez de EntradaInvalida.
        pacotes = {"pacote": {"versao": "1.0", "hashes": [HEX64]}}
        boa = {"nome": "pacote-1.0-py3-none-any.whl", "sha256": HEX64}
        self.ps.conferir_rodas(pacotes, [boa])  # controle: roda do lock confere
        for nome in ("pacote-1.0-py3-none-any.whl" + NL, "isto-nao-e-roda.txt"):
            with self.subTest(nome=nome):
                with self.assertRaises(self.m.EntradaInvalida) as ctx:
                    self.ps.conferir_rodas(pacotes, [{**boa, "nome": nome}])
                self.assertIn("nome de roda", str(ctx.exception))

    def test_sha256_do_interpretador_da_skill_com_quebra_no_fim(self):
        absoluto = os.path.join(tempfile.gettempdir(), "python3")  # absoluto em qualquer sistema
        registro = {"interpretador": {"caminho": absoluto, "sha256": HEX64 + NL}, "venv": None}
        problemas = self.ps.problemas_da_skill("busca", registro)
        self.assertEqual(len(problemas), 1, problemas)
        self.assertIn("não tem o interpretador na forma esperada", problemas[0])


if __name__ == "__main__":
    unittest.main()
