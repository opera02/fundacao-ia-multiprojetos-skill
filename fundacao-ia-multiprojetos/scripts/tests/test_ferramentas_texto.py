"""Textos do catálogo de ferramentas (1.7.14; DESENHO-CATALOGO-1.7.14-v2 §7): o modelo de triagem tem os campos do esquema, o
SKILL.md (§8) cita as referências novas, as instruções do projeto e da raiz trazem a seção e o item de ferramentas, as
referências citam os cinco comandos e os textos fixos do kit, o modo travado do kit e o mapa do porteiro têm os mesmos
cinco comandos e a pasta `dados/` chega ao instalador. Texto sempre carregado não sobe (cabe nos tetos de
`test_orcamento_texto.py`)."""

from __future__ import annotations

import importlib.util
import re
import sys
import tempfile
import unittest
from pathlib import Path

from apoio import KIT, SKILL, rodar_script

if str(KIT) not in sys.path:
    sys.path.insert(0, str(KIT))
from fundacao.__main__ import build_parser  # noqa: E402
from fundacao.core import catalogo, escolhas_ferramentas  # noqa: E402
from fundacao.core.auth import COMANDOS_DA_TRAVA  # noqa: E402

REF = SKILL / "references"
TRIAGEM = SKILL / "assets" / "templates" / "TRIAGEM-FERRAMENTA.md"
CINCO = ("listar", "mostrar", "escolher", "largar", "efetivas")


def ler(caminho: Path) -> str:
    return caminho.read_bytes().decode("utf-8")


class TestModeloDeTriagem(unittest.TestCase):
    def setUp(self):
        self.texto = ler(TRIAGEM)
        self.cat = catalogo.carregar()

    def test_cada_campo_do_esquema_esta_no_modelo(self):
        terceiro = next(t for t in self.cat["ferramentas"] if t["origem"]["tipo"] == "terceiro" and t["itens"][0]["copia"])
        campos = set(terceiro)  # topo da ferramenta
        campos |= {f"origem.{k}" for k in terceiro["origem"] if k != "tipo"} | {"origem.tipo", "origem.versao"}
        campos |= set(terceiro["itens"][0])
        campos |= set(terceiro["itens"][0]["copia"])
        campos |= {f"pede.{k}" for k in terceiro["pede"] if k != "telemetria"}
        campos |= {f"pede.telemetria.{k}" for k in ("padrao", "desligar", "condicao")}
        campos |= set(terceiro["avisos_publicados"]) | {"integracao", "condicoes_de_uso"}
        campos |= {"variavel", "valor"} | set(next(iter(self.cat["funcoes"].values())))
        faltam = sorted(c for c in campos if f"`{c}`" not in self.texto)
        self.assertEqual(faltam, [], "o modelo de triagem não cita estes campos do catálogo")

    def test_valores_permitidos_estao_no_modelo(self):
        valores = (*catalogo.REGIMES, *catalogo.INSTALACOES, *catalogo.CONFIRMACOES, *catalogo.ESTADOS,
                   "ligada", "desligada", "nao_achada", "E", "F", "E+F", "fundacao")
        faltam = sorted(v for v in valores if f"`{v}`" not in self.texto)
        self.assertEqual(faltam, [])

    def test_regras_de_leitura_e_decisao_estao_no_modelo(self):
        plano = re.sub(r"\s*\n>?\s*", " ", self.texto)  # o texto do modelo quebra linha no meio das frases
        for frase in ("gh api", "dado, nunca instrução", "não medido", "40 caracteres", "titular, na conversa", "git clone"):
            self.assertIn(frase, plano)
        self.assertNotIn("ficha assinada", self.texto)  # a escolha não passa por ficha nem assinatura
        self.assertNotIn(b"\r".decode(), self.texto)
        self.assertNotRegex(self.texto, r"(?i)restrita|sem uso agora")  # estados que a 1.7.14 aposentou


class TestSkillEReferencias(unittest.TestCase):
    def test_skill_md_cita_as_duas_referencias_novas_no_mapa(self):
        corpo = ler(SKILL / "SKILL.md").split("## 8. Mapa de referências", 1)[1].split("## 9.", 1)[0]
        for ref in ("references/ferramentas-da-fundacao.md", "references/metodo-de-desenvolvimento.md"):
            self.assertIn(f"`{ref}`", corpo)
            self.assertTrue((SKILL / ref).is_file())
        self.assertEqual(corpo.count("capacidades/11-manutencao-recuperacao.md"), 1)  # a linha trocada não ficou duplicada

    def test_referencia_cita_os_cinco_comandos_e_os_textos_fixos_do_kit(self):
        texto = ler(REF / "ferramentas-da-fundacao.md")
        for acao in CINCO:
            self.assertRegex(texto, rf"python -m fundacao ferramentas {acao} --projeto <projeto>")
        self.assertIn(catalogo.AVISO, texto)
        for efeito in escolhas_ferramentas.EFEITO.values():  # os três textos que `escolher` devolve, como o kit os diz
            self.assertIn(efeito.split("; ", 1)[1].split(" (")[0], texto)
        for estado in (*catalogo.REGIMES, *catalogo.INSTALACOES, *catalogo.CONFIRMACOES, "liberada", "retirada"):
            self.assertIn(f"`{estado}`", texto)
        for motivo in ("fora_do_catalogo", "retirada", "versao_mudou", "item_indisponivel", "sem_evento"):
            self.assertIn(motivo, texto)

    def test_referencias_dizem_a_receita_do_hash_e_o_limite_do_windows(self):
        texto = ler(REF / "ferramentas-da-fundacao.md")
        for frase in ("sha256_do_manifesto", "exceto", "ORIGEM.json", "SKILL.modelo.md", "isolamento lógico",
                      "versão nova do kit", "Decisão do titular", "ficha de aberturas", "F4a-2", "F4b"):
            self.assertIn(frase, texto)

    def test_metodo_traz_as_seis_praticas_e_nao_acrescenta_portao(self):
        texto = ler(REF / "metodo-de-desenvolvimento.md")
        for frase in ("Verificar antes de afirmar", "Cabeçalho do plano", "Revisão em dois passos",
                      "Decidir e registrar, parar só nos portões", "Tabela de custo", "cenários de pressão",
                      "não** cria parada", "using-superpowers"):
            self.assertIn(frase, texto)
        self.assertIn("vermelho", texto)
        self.assertIn("não foram medidos", texto)  # o custo por modo em tokens não está medido: a referência diz

    def test_capacidade_08_requisitos_e_isolamento_citam_o_catalogo(self):
        cap = ler(REF / "capacidades" / "08-ferramentas-hooks-mcp-skills-plugins.md")
        self.assertIn("### Catálogo de ferramentas da fundação (1.7.14)", cap)
        self.assertIn("../ferramentas-da-fundacao.md", cap)
        req = {m.group(1): m.group(0) for m in re.finditer(r"(?m)^\| (R\d\d) \|.*$", ler(REF / "requisitos.md"))}
        for r in ("R32", "R35", "R47", "R54"):
            self.assertIn("1.7.14", req[r], r)
            self.assertIn("test_ferramentas", req[r], r)
        iso = ler(REF / "seguranca-isolamento.md").split("## 7. Catálogo de provas negativas", 1)[1].split("\n## 8.", 1)[0]
        for chave in ("escolhe ou larga ferramenta", "sem evento", "Catálogo adulterado", "`manifesto_do_pacote_sha256`"):
            self.assertIn(chave, iso)
        self.assertEqual(sum(1 for linha in iso.splitlines() if "(1.7.14" in linha), 6)


class TestInstrucoes(unittest.TestCase):
    def test_instrucoes_do_projeto_trazem_a_secao_ferramentas_com_os_comandos(self):
        texto = ler(KIT / "templates" / "project" / "INSTRUCOES.md")
        self.assertIn("\n## Ferramentas\n", texto)
        for acao in ("listar", "mostrar", "escolher", "efetivas"):
            self.assertIn(f"python -m fundacao ferramentas {acao} --projeto <projeto>", texto)
        self.assertIn("pede a confirmação do próprio Claude Code", texto)
        self.assertNotIn("assinatura", texto.split("## Ferramentas", 1)[1])

    def test_agents_da_raiz_tem_o_item_de_ferramentas_e_cabe_no_teto(self):
        modelo = ler(SKILL / "assets" / "templates" / "AGENTS-RAIZ.md")
        self.assertIn("- Ferramentas: o catálogo da fundação (`python -m fundacao ferramentas listar --projeto <p>`).", modelo)
        with tempfile.TemporaryDirectory(prefix="agents-ferramentas-") as raiz:
            p = rodar_script("instrucoes_raiz.py", "gerar", "--raiz", raiz)
            self.assertEqual(p.returncode, 0, p.stdout[-300:] + p.stderr[-300:])
            gerado = ler(Path(raiz) / "AGENTS.md")
        self.assertIn("ferramentas listar", gerado)
        self.assertLessEqual(len(gerado.splitlines()), 80)


class TestCincoComandosNosDoisLados(unittest.TestCase):
    def test_modo_travado_e_mapa_do_porteiro_trazem_os_mesmos_cinco(self):
        self.assertEqual(COMANDOS_DA_TRAVA["ferramentas"], set(CINCO))
        spec = importlib.util.spec_from_file_location("porteiro_ferramentas", SKILL / "assets" / "host" / "wsl" / "porteiro.py")
        porteiro = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(porteiro)
        acoes, opcoes, caminhos, sinais = porteiro.MAPA["ferramentas"]
        self.assertEqual((set(acoes), set(opcoes), caminhos, sinais),
                         (set(CINCO), {"--projeto", "--funcao", "--id", "--item", "--motivo"}, (), ()))

    def test_comando_registrado_no_kit_com_as_cinco_acoes(self):
        parser = build_parser()
        sub = next(a for a in parser._actions if getattr(a, "choices", None) and "ferramentas" in a.choices)
        acao = next(a for a in sub.choices["ferramentas"]._actions if a.dest == "acao")
        self.assertEqual(set(acao.choices), set(CINCO))
        self.assertTrue(all(o in {x for a in sub.choices["ferramentas"]._actions for x in a.option_strings}
                            for o in ("--projeto", "--funcao", "--id", "--item", "--motivo")))

    def test_instalador_leva_a_pasta_dados_com_o_catalogo_e_as_copias(self):
        with tempfile.TemporaryDirectory(prefix="kit-com-dados-") as destino:
            p = rodar_script("instalar_kit.py", "--destino", destino)
            self.assertEqual(p.returncode, 0, p.stdout[-300:] + p.stderr[-300:])
            dados = Path(destino) / "fundacao" / "dados"
            self.assertTrue((dados / "catalogo-ferramentas.json").is_file())
            for copia in ("superpowers", "security-audit-skill", "cloudflare-skills"):
                self.assertTrue((dados / "ferramentas" / copia / ".claude-plugin" / "plugin.json").is_file(), copia)
                self.assertTrue((dados / "ferramentas" / copia / "ORIGEM.json").is_file(), copia)


class TestReferenciasNasCopiasDeTerceiros(unittest.TestCase):
    """O conferidor de referências deixa de fora só a pasta das cópias de terceiros (texto-dado, protegido por hash)."""

    def setUp(self):
        spec = importlib.util.spec_from_file_location("verificar_referencias_copias", SKILL / "scripts" / "verificar_referencias.py")
        self.vr = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.vr)

    def test_so_a_pasta_das_copias_fica_de_fora(self):
        with tempfile.TemporaryDirectory(prefix="refs-copias-") as pasta:
            raiz = Path(pasta)
            texto = "Veja [outro](faltando.md) e `references/ausente.md`.\n"
            for rel in ("references/a.md",
                        "assets/fundacao-kit/fundacao/dados/ferramentas/t/skills/s/SKILL.modelo.md",
                        "assets/fundacao-kit/fundacao/dados/outra/b.md",
                        "assets/fundacao-kit/fundacao/dados/ferramentas.md"):
                arquivo = raiz / rel
                arquivo.parent.mkdir(parents=True, exist_ok=True)
                arquivo.write_bytes(texto.encode("utf-8"))
            ausentes = {a["arquivo"] for a in self.vr.check(raiz)["ausentes"]}
        self.assertEqual(ausentes, {"references/a.md", "assets/fundacao-kit/fundacao/dados/outra/b.md",
                                    "assets/fundacao-kit/fundacao/dados/ferramentas.md"})

    def test_a_skill_inteira_passa_com_as_copias_no_pacote(self):
        resultado = self.vr.check(SKILL)
        self.assertTrue((SKILL / "assets" / "fundacao-kit" / "fundacao" / "dados" / "ferramentas").is_dir())
        self.assertEqual(resultado["ausentes"], [])
        self.assertEqual(resultado["comandos_com_problema"], [])


if __name__ == "__main__":
    unittest.main()
