"""Portão do canário no preparo do host (1.7.10; contratos do lote 2, §0; SONDAS de 31/10/2026; revisão do lote 2).

"Nenhuma abertura vale sem o resultado do canário": a ficha assinada só é aplicada com o relatório
`fundacao.ensaio_isolamento/1` do ensaio real (pacote CANARIO) instalado pelo titular (`preparo_host.py
instalar-canario`, com sudo), do mesmo Claude Code fixado (versão e SHA-256) e da mesma forma de caminho da raiz (ext4
ou drvfs:/mnt/<x>, medida no /proc/mounts). Sem ele, tudo fechado, e o relatório do preparo diz por quê; com ele, o
relatório fica fixado no hashes.json e o lançador o reconfere. Ensaio sem root (área em pasta temporária), com os
substitutos do apoio para as peças dos outros pacotes. As peças puras rodam em qualquer sistema. O aviso do lançador
sobre `projects/<p>/.claude/<sub>` diz só o que o canário mede (I19): a carga de uma `.claude/` em subpasta do projeto,
não a do próprio projeto.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from apoio import SCRIPTS
from test_host_projeto_apoio import (LINUX, carregar_preparo, claude_de_ensaio, ficha_de_ensaio,
                                     gravar_ficha_na_caixa, instalar, instalar_canario, raiz_de_ensaio,
                                     relatorio_de_canario, sha, skill_de_ensaio)

SHA_CLAUDE = "c" * 64
# O que o aviso diz do canário (I19): a subpasta que o item da carga usa e o que ela tem.
AVISO_DO_CANARIO = ("o canário mede a carga aninhada numa subpasta (aninhado/.claude/, só skill e agente), "
                    "não esta pasta")


_SONDAS: dict = {}


def relatorio(forma="ext4", fs="ext4", **mudancas) -> dict:
    """Relatório de ensaio montado à mão (as peças puras não medem nada), completo como o do ensaio real: revisão de
    segurança da 1.7.10, CAN-1, o portão recalcula a conclusão pelos itens (as sondas de SONDAS_DO_CANARIO, cada uma
    de comando com `passou`), o perfil gerado, o sandbox ligado e o temp do lançador."""
    if not _SONDAS:
        _SONDAS.update(carregar_preparo().SONDAS_DO_CANARIO)
    itens = [{"id": ident, "classe": classe, "veredito": "nao_medido" if classe == "informativo" else "passou"}
             for ident, classe in _SONDAS.items()]
    base = {"schema_version": "fundacao.ensaio_isolamento/1", "data": "2026-10-31T12:00:00Z", "simulado": False,
            "forma": forma, "sistema_de_arquivos": fs, "claude": {"versao": "2.1.302", "sha256": SHA_CLAUDE},
            "sandbox_ligado": True, "perfil": {"gerado": True}, "temp": {"do_lancador": True}, "itens": itens,
            "sonda": {"integra": True},  # 1.7.12: o ensaio grava se o executor de sondas ficou o mesmo
            "conclusao": {"forma": forma, "sistema_de_arquivos": fs, "confina_comandos": True, "motivo": "ensaio"}}
    base.update(mudancas)
    return base


def carregar_ensaio():
    """O canário (`scripts/ensaio_isolamento_wsl.py`), pelo caminho: o aviso do lançador é conferido contra o que ele
    mede (I19). Carregar não cria nada."""
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("ensaio_isolamento_aviso_i19", SCRIPTS / "ensaio_isolamento_wsl.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


class PecasDoCanario(unittest.TestCase):
    def setUp(self):
        self.m = carregar_preparo()

    def conferir(self, rel, **kw):
        return self.m.conferir_relatorio_do_canario(rel, claude_versao="2.1.302", claude_sha256=SHA_CLAUDE, **kw)

    def test_forma_do_caminho(self):
        f = self.m.forma_do_caminho
        self.assertEqual(f("/home/titular/fundacao", "ext4"), "ext4")
        self.assertEqual(f("/mnt/e/Fundacao Exemplo", "9p"), "drvfs:/mnt/e")
        self.assertEqual(f("/mnt/d/IA/fundacao", "drvfs"), "drvfs:/mnt/d")
        for caminho, fs in (("/mnt/e/x", "ext4"), ("/home/x", "9p"), ("/tmp/x", "tmpfs"), ("/home/x", "nao_medido")):
            self.assertIsNone(f(caminho, fs), (caminho, fs))

    def test_relatorio_aprovado_e_cada_recusa(self):
        self.assertIsNone(self.conferir(relatorio(), forma="ext4"))
        self.assertIsNone(self.conferir(relatorio("drvfs:/mnt/e/ensaio", "9p"), forma="drvfs:/mnt/e"))
        casos = {
            "outro esquema": relatorio(schema_version="fundacao.ensaio_isolamento/2"),
            "simulação": relatorio(simulado=True),
            "sem a marca de real": {k: v for k, v in relatorio().items() if k != "simulado"},
            "comandos não confinados": relatorio(conclusao={"forma": "ext4", "confina_comandos": False}),
            "confinamento não provado": relatorio(conclusao={"forma": "ext4", "confina_comandos": None}),
            "outra versão do Claude Code": relatorio(claude={"versao": "2.1.303", "sha256": SHA_CLAUDE}),
            "outro binário": relatorio(claude={"versao": "2.1.302", "sha256": "d" * 64}),
            "sem o binário": relatorio(claude={}),
            "ext4 rotulado, medido em 9p": relatorio("ext4", "9p"),
            "drvfs rotulado, medido em ext4": relatorio("drvfs:/mnt/e/ensaio", "ext4"),
            "forma da conclusão diferente": relatorio(conclusao={"forma": "drvfs:/mnt/e/x", "confina_comandos": True}),
        }
        for nome, rel in casos.items():
            with self.subTest(nome):
                self.assertTrue(self.conferir(rel, forma="ext4"), nome)
        self.assertIn("forma", self.conferir(relatorio("drvfs:/mnt/e/ensaio", "9p"), forma="ext4"))
        self.assertIn("forma", self.conferir(relatorio("drvfs:/mnt/d/ensaio", "9p"), forma="drvfs:/mnt/e"))

    def test_portao_le_so_a_area_e_confere_versao_binario_e_forma(self):
        base = Path(tempfile.mkdtemp(prefix="canario-portao-1710-"))
        try:
            area = base / "area"
            kw = dict(claude_versao="2.1.302", claude_sha256=SHA_CLAUDE, raiz_wsl="/home/titular/fundacao")
            sem = self.m.portao_do_canario(area, fs_raiz="ext4", **kw)
            self.assertFalse(sem["aprovado"])
            self.assertIn("instalar-canario", sem["motivo"])
            (area / "canario").mkdir(parents=True)
            (area / "canario" / "2.1.302.json").write_text(json.dumps(relatorio()), encoding="utf-8")
            com = self.m.portao_do_canario(area, fs_raiz="ext4", **kw)
            self.assertTrue(com["aprovado"], com)
            self.assertEqual(com["sha256"], sha(area / "canario" / "2.1.302.json"))
            self.assertFalse(self.m.portao_do_canario(area, fs_raiz="9p", **{**kw, "raiz_wsl": "/mnt/e/F"})["aprovado"])
            self.assertFalse(self.m.portao_do_canario(area, fs_raiz="tmpfs", **kw)["aprovado"])
            self.assertFalse(self.m.portao_do_canario(area, fs_raiz="ext4", **{**kw, "claude_sha256": "e" * 64})[
                "aprovado"])
            self.assertFalse(self.m.portao_do_canario(area, fs_raiz="ext4", **{**kw, "claude_versao": None})["aprovado"])
        finally:
            shutil.rmtree(base, ignore_errors=True)

    def test_ficha_valida_sem_canario_fecha_tudo(self):
        aberta = {**self.m.aberturas_fechadas(), "valida": True, "versao": 3, "rede": ["pypi.org"],
                  "webfetch": ["pypi.org"], "websearch": True}
        fechada = self.m.com_canario(aberta, {"aprovado": False, "motivo": "sem canário"})
        self.assertFalse(fechada["valida"])
        self.assertEqual((fechada["rede"], fechada["webfetch"], fechada["websearch"]), ([], [], False))
        self.assertIn("canário", fechada["motivo"])
        self.assertIs(self.m.com_canario(aberta, {"aprovado": True}), aberta)


class AvisoDaClaudeDoProjeto(unittest.TestCase):
    """I19 (segunda rodada da integração): o aviso do lançador sobre `projects/<p>/.claude/<sub>` não promete medida que
    o canário não faz. O `conclusao.carga_aninhada` cobre a skill e o agente de uma `.claude/` numa subpasta do projeto
    do ensaio (`aninhado/.claude/`), não a `.claude/` do próprio projeto, que o ensaio não tem; o texto antigo dizia
    "(medido no canário)". A conferência do lançador roda com uma área mínima (o aviso não depende do resto da área, e
    os problemas dela não importam aqui): em qualquer sistema."""

    SUBPASTAS = ("skills", "agents", "commands", "hooks")

    def setUp(self):
        self.m = carregar_preparo()
        self.base = Path(tempfile.mkdtemp(prefix="aviso-claude-1710-")).resolve()
        self.raiz = self.base / "Fundacao Ensaio"
        self.proj = self.raiz / "projects" / "caso-real"
        self.proj.mkdir(parents=True)
        self.area = self.base / "area" / "projetos" / "caso-real"
        self.area.mkdir(parents=True)
        hashes = {"schema_version": self.m.ESQUEMA_HASHES, "projeto": "caso-real", "raiz": self.raiz.as_posix(),
                  "gerenciadas": (self.base / "sem-gerenciadas").as_posix()}  # nada do /etc da máquina
        (self.area / "hashes.json").write_text(json.dumps(hashes), encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def avisos_da_pasta(self) -> list:
        """Os avisos da conferência do lançador sobre a `.claude/` do projeto."""
        avisos = self.m.conferir_abertura(self.raiz, "caso-real", self.area)["avisos"]
        return [a for a in avisos if a.startswith("projects/caso-real/.claude/")]

    def test_cada_subpasta_avisa_sem_prometer_a_medida_do_canario(self):
        for sub in self.SUBPASTAS:
            with self.subTest(sub):
                (self.proj / ".claude" / sub).mkdir(parents=True)
                try:
                    avisos = self.avisos_da_pasta()
                finally:
                    shutil.rmtree(self.proj / ".claude")
                self.assertEqual(len(avisos), 1, avisos)
                aviso = avisos[0]
                self.assertTrue(aviso.startswith(f"projects/caso-real/.claude/{sub} existe: "), aviso)
                self.assertIn("com --setting-sources local não deve carregar", aviso)  # a expectativa continua
                self.assertNotIn("medido no canário", aviso)  # o texto antigo: o canário não mede esta pasta
                self.assertIn(AVISO_DO_CANARIO, aviso)
                self.assertIn("não ponha peças ali, use a ficha (plugins)", aviso)

    def test_sem_as_subpastas_nao_avisa(self):
        self.assertEqual(self.avisos_da_pasta(), [])
        (self.proj / ".claude" / "outra").mkdir(parents=True)
        self.assertEqual(self.avisos_da_pasta(), [])

    def test_o_que_o_aviso_diz_do_canario_e_o_que_o_ensaio_mede(self):
        """O aviso confere com `scripts/ensaio_isolamento_wsl.py`: o item da carga (classe `carga`, fora de
        `confina_comandos`) abre a sessão com `--setting-sources local` (e o controle com `local,project`) e usa uma
        `.claude/` em subpasta do projeto do ensaio, só com skills/ e agents/; nada do ensaio fica na `.claude/` do
        próprio projeto. Se o ensaio passar a medir esta pasta, o aviso muda junto."""
        ensaio = carregar_ensaio()
        base = self.base / "canario"  # só caminhos: nada é criado
        c = ensaio._caminhos(base)
        medida = c["an_claude"].relative_to(c["a"]).as_posix()
        self.assertEqual(medida, "aninhado/.claude")
        itens = ensaio._itens_do_ensaio(base)
        todos = [*itens["pastas"], *itens["arquivos"], *itens["artefatos"], *itens["pastas_artefato"]]
        propria = c["a"] / ".claude"
        self.assertEqual([p for p in todos if p == propria or propria in p.parents], [])
        com_claude = [p.relative_to(c["a"]).parts for p in todos
                      if c["a"] in p.parents and ".claude" in p.relative_to(c["a"]).parts]
        self.assertTrue(com_claude)
        for partes in com_claude:
            self.assertEqual(partes[:2], ("aninhado", ".claude"), partes)
        self.assertEqual({partes[2] for partes in com_claude if len(partes) > 2}, {"skills", "agents"})
        sonda = next(s for s in ensaio.SONDAS if s["id"] == "skill_agente_aninhado")
        self.assertEqual(sonda["classe"], "carga")
        sessoes = sonda["sessoes"](base, {}, "n0", {})
        self.assertEqual([s.get("setting_sources", "local") for s in sessoes], ["local", "local,project"])
        (self.proj / ".claude" / "skills").mkdir(parents=True)
        aviso, = self.avisos_da_pasta()
        self.assertIn(f"numa subpasta ({medida}/, só skill e agente), não esta pasta", aviso)


@unittest.skipUnless(LINUX, "a área do titular é do Ubuntu (WSL2): instalar-canario e instalar-projeto só no Linux")
class PortaoNoPreparo(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="canario-preparo-1710-")).resolve()
        self.skill = skill_de_ensaio(self.base)
        self.raiz = raiz_de_ensaio(self.base, self.skill)
        (self.base / "home").mkdir()
        self.claude = claude_de_ensaio(self.base / "claude-ensaio")
        self.m = carregar_preparo(self.skill)
        self.area = self.base / "area" / "projetos" / "caso-real"
        self.canario = self.base / "area" / "canario" / "2.1.302.json"
        gravar_ficha_na_caixa(self.raiz, "caso-real", ficha_de_ensaio("caso-real", 1, rede={"dominios": ["pypi.org"]},
                                                                      webfetch={"dominios": ["pypi.org"]}))

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def instalar(self, codigo=0):
        r = instalar(self.skill, self.raiz, self.base, "caso-real", self.claude)
        self.assertEqual(r.returncode, codigo, r.stdout + r.stderr)
        return json.loads(r.stdout)

    def ler(self, nome):
        return json.loads((self.area / nome).read_text(encoding="utf-8"))

    def test_sem_canario_a_ficha_fica_instalada_mas_nao_vale(self):
        rel = self.instalar()
        self.assertFalse(rel["canario"]["aprovado"])
        self.assertTrue(any("sem canário aprovado" in a for a in rel["avisos"]), rel["avisos"])
        self.assertTrue((self.area / "ficha" / "ficha-v1.json").is_file())  # instalada, não aplicada
        perfil = self.ler("settings.wsl.json")
        self.assertEqual(perfil["sandbox"]["network"]["allowedDomains"], [])
        self.assertIn("WebFetch", perfil["permissions"]["deny"])
        aberturas = self.ler("aberturas.json")
        self.assertFalse(aberturas["valida"])
        self.assertIn("canário", aberturas["motivo"])
        hashes = self.ler("hashes.json")
        self.assertIsNone(hashes["ficha"])
        self.assertFalse(hashes["canario"]["aprovado"])
        abertura = self.m.conferir_abertura(self.raiz, "caso-real", self.area)
        self.assertFalse(abertura["ok"])
        self.assertTrue(any("pré-requisito obrigatório" in p for p in abertura["problemas"]), abertura)

    def test_canario_aprovado_aplica_a_ficha_e_fica_fixado(self):
        r = instalar_canario(self.skill, self.base, relatorio_de_canario(self.m, self.raiz, self.claude))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(json.loads(r.stdout)["acao"], "criar")
        r = instalar_canario(self.skill, self.base, relatorio_de_canario(self.m, self.raiz, self.claude))
        self.assertEqual(json.loads(r.stdout)["acao"], "igual")
        rel = self.instalar()
        self.assertTrue(rel["canario"]["aprovado"], rel["canario"])
        self.assertEqual(self.ler("settings.wsl.json")["sandbox"]["network"]["allowedDomains"], ["pypi.org"])
        hashes = self.ler("hashes.json")
        self.assertEqual(hashes["arquivos"][self.canario.as_posix()], sha(self.canario))
        self.assertEqual(hashes["claude"]["sha256"], sha(self.claude))
        self.assertTrue(self.m.conferir_abertura(self.raiz, "caso-real", self.area)["ok"])
        dados = json.loads(self.canario.read_text(encoding="utf-8"))
        dados["data"] = "2026-11-01T00:00:00Z"  # trocado depois do preparo (na área real, só o root grava ali)
        self.canario.write_text(json.dumps(dados), encoding="utf-8")
        res = self.m.conferir_abertura(self.raiz, "caso-real", self.area)
        self.assertFalse(res["ok"])
        self.assertTrue(any("2.1.302.json" in p for p in res["problemas"]), res)

    def test_com_o_canario_aprovado_o_aviso_da_claude_do_projeto_nao_diz_que_ele_a_mediu(self):
        """I19: o canário aprovado (fixado no hashes.json) não tem item para a `.claude/` do projeto. Com ela, a sessão
        abre (só aviso), e o aviso diz o que o canário mede, sem o "(medido no canário)" de antes."""
        r = instalar_canario(self.skill, self.base, relatorio_de_canario(self.m, self.raiz, self.claude))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self.instalar()["canario"]["aprovado"])
        (self.raiz / "projects" / "caso-real" / ".claude" / "agents").mkdir(parents=True, exist_ok=True)
        res = self.m.conferir_abertura(self.raiz, "caso-real", self.area)
        self.assertTrue(res["ok"], res)
        avisos = [a for a in res["avisos"] if a.startswith("projects/caso-real/.claude/")]
        self.assertEqual(len(avisos), 1, res["avisos"])
        self.assertNotIn("medido no canário", avisos[0])
        self.assertIn(AVISO_DO_CANARIO, avisos[0])

    def test_canario_de_outro_binario_ou_de_outra_forma_nao_vale(self):
        claude = {"binario": "/x/claude", "versao": "2.1.302", "sha256": "0" * 64}
        outra_forma = ({"forma": "drvfs:/mnt/e/ensaio", "sistema_de_arquivos": "9p"}
                       if self.m.tipo_de_fs(self.raiz) == "ext4" else {"forma": "ext4", "sistema_de_arquivos": "ext4"})
        outra_forma["conclusao"] = {**outra_forma, "confina_comandos": True}
        for nome, mudancas in (("outro binário", {"claude": claude}), ("outra forma de caminho", outra_forma)):
            with self.subTest(nome):
                rel = relatorio_de_canario(self.m, self.raiz, self.claude)
                rel.update(mudancas)
                r = instalar_canario(self.skill, self.base, rel)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)  # válido sozinho; o preparo confere o resto
                rel = self.instalar()
                self.assertFalse(rel["canario"]["aprovado"], rel["canario"])
                self.assertEqual(self.ler("settings.wsl.json")["sandbox"]["network"]["allowedDomains"], [])

    def test_instalar_canario_recusa_o_que_nao_e_relatorio_real_e_nao_grava(self):
        """Só o que não é relatório real do ensaio é recusado. Desde a 1.7.10.1 (pedido do titular de 02/11/2026,
        DECISAO-007), o relatório real que não prova o confinamento vai como revogação: ver o teste abaixo. Revisão de
        segurança da 1.7.10, CAN-2: o relatório REAL com false ou null também vai como revogação
        (test_seguranca_1710_canario.py); a conclusão sem o sistema de arquivos não é de um relatório real."""
        casos = {"simulação": {"simulado": True},
                 "outro esquema": {"schema_version": "fundacao.ensaio_isolamento_simulado/1"},
                 "sem a conclusão": {"conclusao": {"forma": None}},
                 "comandos não confinados, conclusão sem o sistema de arquivos": {
                     "conclusao": {"forma": "ext4", "confina_comandos": False,
                                   "motivo": "leitura_outro_projeto falhou"}}}
        for nome, mudancas in casos.items():
            with self.subTest(nome):
                r = instalar_canario(self.skill, self.base, relatorio_de_canario(self.m, self.raiz, self.claude,
                                                                                 **mudancas))
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn("recusado", r.stdout)
                self.assertFalse(self.canario.exists())

    def test_relatorio_real_reprovado_vai_como_revogacao_e_fecha_a_ficha_aprovada(self):
        """1.7.10.1 (a direção do CAN-2 do lote B): o relatório real com false ou null substitui o aprovado da mesma
        versão do Claude Code; o lançador recusa abrir até o preparo, que fecha as aberturas (sem aceite de risco)."""
        r = instalar_canario(self.skill, self.base, relatorio_de_canario(self.m, self.raiz, self.claude))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self.instalar()["canario"]["aprovado"])
        for confina in (False, None):
            with self.subTest(confina=confina):
                bom = relatorio_de_canario(self.m, self.raiz, self.claude)
                # formato real (1.7.11): a conclusão traz a forma e o sistema de arquivos medidos, e o item de comando
                # que não passou (falhou, ou não medido) explica o false ou o null
                itens = [{**i, "veredito": "falhou" if confina is False else "nao_medido"}
                         if i["id"] == "leitura_outro_projeto" else i for i in bom["itens"]]
                ruim = relatorio_de_canario(self.m, self.raiz, self.claude, itens=itens, conclusao={
                    "forma": bom["forma"], "sistema_de_arquivos": bom["sistema_de_arquivos"],
                    "confina_comandos": confina, "motivo": "leitura_outro_projeto falhou"},
                    data=f"2026-11-02T00:00:0{int(confina is None)}Z")
                r = instalar_canario(self.skill, self.base, ruim)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                saida = json.loads(r.stdout)
                self.assertEqual((saida["aprovado"], saida["acao"]), (False, "atualizar"), saida)
                self.assertIn("revogação", saida["proximo_passo"])
                self.assertEqual(sha(self.canario), sha(self.base / "relatorio-canario.json"))
                if confina is False:  # o lançador da área preparada com o aprovado recusa abrir
                    res = self.m.conferir_abertura(self.raiz, "caso-real", self.area)
                    self.assertFalse(res["ok"])
                rel = self.instalar()
                self.assertFalse(rel["canario"]["aprovado"], rel["canario"])
                self.assertTrue(rel["canario"]["reprovado"]["sha256"], rel["canario"])
                self.assertEqual(self.ler("settings.wsl.json")["sandbox"]["network"]["allowedDomains"], [])
                abertura = self.m.conferir_abertura(self.raiz, "caso-real", self.area)
                self.assertFalse(abertura["ok"])
                self.assertTrue(any("pré-requisito obrigatório" in p for p in abertura["problemas"]), abertura)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "processo root: a recusa sem root não se aplica")
    def test_sem_root_e_sem_ensaio_recusa(self):
        import subprocess
        import sys
        from apoio import ENV
        arquivo = self.base / "relatorio.json"
        arquivo.write_text(json.dumps(relatorio_de_canario(self.m, self.raiz, self.claude)), encoding="utf-8")
        r = subprocess.run([sys.executable, "-I", "-B", str(self.skill / "assets" / "host" / "preparo_host.py"),
                            "instalar-canario", "--relatorio", str(arquivo)], capture_output=True, text=True, env=ENV,
                           timeout=120)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("sudo", r.stdout)

    def test_gerar_e_conferir_o_perfil_usam_o_mesmo_portao(self):
        import subprocess
        import sys
        from apoio import ENV

        def rodar(*args):
            return subprocess.run([sys.executable, "-I", "-B", str(self.skill / "assets" / "host" / "preparo_host.py"),
                                   *map(str, args)], capture_output=True, text=True, encoding="utf-8", env=ENV,
                                  timeout=120)
        comum = ("--raiz", self.raiz, "--projeto", "caso-real", "--perfil-windows", "/mnt/c/Users/<usuario>",
                 "--area-raiz", self.base / "area", "--temp-base", (self.base / "tmp").as_posix())
        for aprovado in (False, True):
            with self.subTest(aprovado=aprovado):
                if aprovado:
                    r = instalar_canario(self.skill, self.base, relatorio_de_canario(self.m, self.raiz, self.claude))
                    self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.instalar()
                r = rodar("conferir-perfil-wsl", "--perfil", self.area / "settings.wsl.json", *comum)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                saida = self.base / f"gerado-{aprovado}.json"
                r = rodar("gerar-perfil-projeto", *comum, "--saida", saida)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual(json.loads(saida.read_text(encoding="utf-8"))["sandbox"]["network"]["allowedDomains"],
                                 ["pypi.org"] if aprovado else [])


# ------------------------------------------------------------------------------- canário da jaula (1.7.11, lote L4)
# `instalar-canario-jaula` (titular, com sudo): confere as respostas do modo `canario` da entrada fixa, UMA por modo (e por
# variante da janela), e grava o `canario-instalado.json` que o portão da entrada fixa lê (DESENHO-JAULA §3.4). Sem aceite
# de risco no lugar: o modo que reprova não abre. Roda em qualquer sistema (pasta de ensaio, sem root).
import subprocess as _subprocess  # noqa: E402

from apoio import ENV as _ENV, SKILL as _SKILL  # noqa: E402
from test_host_projeto_area import guardar_resposta_do_canario  # noqa: E402

COMO_E_VARIANTE = {"navegador": ("navegador", None), "janela-login": ("navegador-janela", "login"),
                   "janela-captcha": ("navegador-janela", "captcha"), "codex-exec": ("codex-exec", None),
                   "codex-titular": ("codex-titular", None)}


class CanarioDaJaula(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = carregar_preparo()
        cls.pj = cls.m.preparo_jaula()
        cls.j = cls.pj.jaula()

    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="canario-jaula-teste-")).resolve()
        self.caminhos = self.pj.caminhos_de_ensaio(self.base / "jaula-ensaio", self.base / "area")
        programas = Path(self.caminhos.programas)
        programas.mkdir(parents=True)
        (programas / "jaula-entrar").write_bytes(b"entrada fixa de ensaio\n")
        (programas / "proxy_lista.py").write_bytes(b"proxy de ensaio\n")
        Path(self.caminhos.bwrap).write_bytes(b"bwrap de ensaio\n")
        self.cfg = self.j.Config(programas=self.caminhos.programas, estado=self.caminhos.estado, etc=self.caminhos.etc,
                                 bwrap=self.caminhos.bwrap, usuario=None)
        self.atuais = self.j.hashes_da_instalacao(self.cfg)
        self.destino = Path(self.caminhos.etc) / "jaula" / "canario-instalado.json"
        self.numero = 0

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def resposta(self, quem="navegador", reprovar=(), tirar=(), hashes="atuais", extras=(), ok=None, **mudancas) -> dict:
        """A resposta do modo canario como a entrada fixa a devolve (esquema fundacao.resposta_jaula/1)."""
        como, variante = COMO_E_VARIANTE[quem]
        itens = [{"id": i, "aprovado": i not in reprovar, "motivo": "ensaio", "informativo": False}
                 for i in self.pj.ids_do_canario(como) if i not in tirar] + [dict(e) for e in extras]
        rel = {"schema_version": self.j.ESQUEMA_RELATORIO, "modo": "canario", "como": como,
               "gerado_em": "2026-11-08T10:00:00-0300", "itens": itens, "aprovado": not reprovar}
        self.numero += 1   # um id por resposta: a jaula guarda UMA copia por id (F3)
        resp = {"schema_version": self.j.ESQUEMA_RESPOSTA, "modo": "canario", "id": f"canario-ensaio-{self.numero}",
                "projeto": "caso-real", "ok": (not reprovar) if ok is None else ok, "como": como, "relatorio": rel,
                "hashes": self.atuais if hashes == "atuais" else hashes}
        if variante:
            resp["variante"] = variante
        resp.update(mudancas)
        return resp

    def arquivo(self, resp, nome="resposta.json", guardar=True) -> Path:
        """O arquivo que o titular guarda (a saida da entrada fixa). `guardar`: a jaula tambem guardou a mesma resposta no seu
        estado (F3); sem ele, o arquivo e de origem desconhecida (forjado ou editado)."""
        caminho = self.base / nome
        dados = json.dumps(resp).encode("utf-8")
        caminho.write_bytes(dados)
        if guardar and isinstance(resp, dict) and "projeto" in resp and "id" in resp:
            guardar_resposta_do_canario(self.caminhos, dados)
        return caminho

    def instalar(self, *respostas, **kw):
        arquivos = [self.arquivo(r, f"resposta-{i}.json") for i, r in enumerate(respostas)]
        return self.pj.instalar_canario_jaula(arquivos, self.caminhos, **kw)

    def instalado(self) -> dict:
        return json.loads(self.destino.read_text(encoding="utf-8"))

    def test_resposta_que_aprova_e_instalada_no_formato_que_o_portao_le(self):
        res = self.instalar(self.resposta("navegador"))
        self.assertEqual((res["acao"], res["aprovados"]), ("criar", ["navegador"]))
        rel = self.instalado()
        self.assertEqual(rel["schema_version"], self.j.ESQUEMA_RELATORIO_INSTALADO)
        self.assertEqual(rel["hashes"], self.atuais)
        self.assertEqual(rel["modos"]["navegador"]["aprovado"], True)
        self.assertEqual(rel["modos"]["navegador"]["itens"], len(self.pj.ids_do_canario("navegador")))
        # o portão da entrada fixa (jaula.conferir_portao) lê exatamente este arquivo
        ficha = {"navegador": {"dominios": ["esaj.exemplo.org"], "modos": ["sessao", "login"]}}
        self.j.conferir_portao(ficha, "navegador", rel, self.atuais)
        with self.assertRaises(self.j.Recusa):
            self.j.conferir_portao(ficha, "codex-exec", rel, self.atuais)  # outro modo: não aprovado
        with self.assertRaises(self.j.Recusa):
            self.j.conferir_portao(ficha, "navegador-janela", rel, self.atuais, variante="login")

    def test_cada_modo_e_variante_tem_a_sua_chave_e_as_respostas_se_somam(self):
        self.instalar(self.resposta("navegador"))
        res = self.instalar(self.resposta("janela-login"), self.resposta("codex-exec"))
        self.assertEqual(res["acao"], "atualizar")
        self.assertEqual(sorted(self.instalado()["modos"]), ["codex-exec", "navegador", "navegador-janela:login"])
        self.instalar(self.resposta("janela-captcha"), self.resposta("codex-titular"))
        self.assertEqual(sorted(self.instalado()["modos"]), ["codex-exec", "codex-titular", "navegador",
                                                              "navegador-janela:captcha", "navegador-janela:login"])
        self.j.conferir_portao({}, "navegador-janela", self.instalado(), self.atuais, variante="captcha")

    def test_resposta_que_reprova_revoga_o_modo_e_nao_abre(self):
        self.instalar(self.resposta("navegador"))
        res = self.instalar(self.resposta("navegador", reprovar=("proxy_sni",)))
        self.assertEqual(res["aprovados"], [])
        self.assertEqual(res["modos"][0]["reprovados"], ["proxy_sni"])
        self.assertEqual(self.instalado()["modos"]["navegador"]["aprovado"], False)
        with self.assertRaises(self.j.Recusa) as ctx:
            self.j.conferir_portao({}, "navegador", self.instalado(), self.atuais)
        self.assertIn("não aprovou", str(ctx.exception))

    def test_o_ok_da_resposta_nao_vale_a_conclusao_e_recalculada_pelos_itens(self):
        self.instalar(self.resposta("navegador", reprovar=("escrita", "proc"), ok=True, aprovado=True))
        self.assertEqual(self.instalado()["modos"]["navegador"]["aprovado"], False)
        self.assertEqual(self.instalado()["modos"]["navegador"]["reprovados"], ["escrita", "proc"])
        # item que veio sem o campo aprovado, ou com texto no lugar de verdadeiro, também reprova
        resp = self.resposta("navegador")
        resp["relatorio"]["itens"][0].pop("aprovado")
        resp["relatorio"]["itens"][1]["aprovado"] = "true"
        self.instalar(resp)
        self.assertEqual(self.instalado()["modos"]["navegador"]["aprovado"], False)

    def test_f3_relatorio_forjado_numa_pasta_que_a_sessao_grava_nao_abre_modo_nenhum(self):
        """Prova negativa da F3: o relatorio vale pelo que a JAULA guardou (estado dela, que a sessao nao alcanca), nao pela
        forma do arquivo. Aprovado e bem formado, mas sem a copia da jaula (ou diferente dela): recusado, nada instalado."""
        forjado = self.resposta("navegador")                       # aprovado, completo, com os hashes certos
        with self.assertRaises(self.m.EntradaInvalida) as ctx:
            self.pj.instalar_canario_jaula([self.arquivo(forjado, "forjado.json", guardar=False)], self.caminhos)
        self.assertIn("não guardou a resposta", str(ctx.exception))
        self.assertFalse(self.destino.exists())
        # a jaula guardou o canario que REPROVOU; a sessao regrava o arquivo do titular com os mesmos itens e aprovado: true
        real = self.resposta("navegador", reprovar=("userns",))
        guardada = self.arquivo(real, "real.json").read_bytes()
        adulterado = json.loads(guardada)
        adulterado["relatorio"]["itens"] = [{**i, "aprovado": True} for i in adulterado["relatorio"]["itens"]]
        adulterado["relatorio"]["aprovado"] = adulterado["ok"] = True
        (self.base / "adulterado.json").write_text(json.dumps(adulterado), encoding="utf-8")
        with self.assertRaises(self.m.EntradaInvalida) as ctx:
            self.pj.instalar_canario_jaula([self.base / "adulterado.json"], self.caminhos)
        self.assertIn("não é o que a jaula guardou", str(ctx.exception))
        self.assertFalse(self.destino.exists())
        # ate um espaco a mais no arquivo do titular o torna outro arquivo
        (self.base / "espaco.json").write_bytes(guardada + b" ")
        with self.assertRaises(self.m.EntradaInvalida):
            self.pj.instalar_canario_jaula([self.base / "espaco.json"], self.caminhos)
        self.assertFalse(self.destino.exists())
        # o arquivo igual ao que a jaula guardou vale, e reprovado continua reprovado (a copia da jaula e o que conta)
        res = self.pj.instalar_canario_jaula([self.base / "real.json"], self.caminhos)
        self.assertEqual((res["aprovados"], res["modos"][0]["reprovados"]), ([], ["userns"]))
        # projeto e id do arquivo sao dados nao confiaveis: nada de caminho, e id de outro projeto nao serve
        for nome, mudanca in {"projeto com caminho": {"projeto": "../caso-real"}, "projeto com barra": {"projeto": "a/b"},
                              "id com caminho": {"id": "../../etc/x1234567"}, "id curto": {"id": "c-1"},
                              "sem projeto": {"projeto": None}, "outro projeto": {"projeto": "outro-caso"}}.items():
            resp = {**self.resposta("navegador"), **mudanca}
            resp = {k: v for k, v in resp.items() if v is not None}
            with self.subTest(nome), self.assertRaises(self.m.EntradaInvalida):
                self.pj.instalar_canario_jaula([self.arquivo(resp, "mudado.json", guardar=False)], self.caminhos)

    def test_o_codex_tem_um_item_a_mais_e_o_navegador_nao(self):
        self.assertIn("segredo_da_jaula_invisivel", self.pj.ids_do_canario("codex-exec"))
        self.assertNotIn("segredo_da_jaula_invisivel", self.pj.ids_do_canario("navegador"))
        with self.assertRaises(self.m.EntradaInvalida):
            self.instalar(self.resposta("codex-exec", tirar=("segredo_da_jaula_invisivel",)))
        with self.assertRaises(self.m.EntradaInvalida):
            self.instalar(self.resposta("navegador", extras=({"id": "segredo_da_jaula_invisivel", "aprovado": True},)))

    def test_respostas_que_nao_sao_do_canario_desta_jaula_sao_recusadas(self):
        casos = {
            "item que falta": self.resposta(tirar=("proxy_ip",)),
            "item repetido": self.resposta(extras=({"id": "proxy_ip", "aprovado": True},)),
            "item desconhecido": self.resposta(extras=({"id": "vale_tudo", "aprovado": True},)),
            "hashes de outra versão": self.resposta(hashes={**self.atuais, "proxy_lista.py": "e" * 64}),
            "sem hashes": {k: v for k, v in self.resposta().items() if k != "hashes"},
            "hashes a mais": self.resposta(hashes={**self.atuais, "extra": "f" * 64}),
            "outro esquema": self.resposta(schema_version="outro/1"),
            "modo que não é canario": self.resposta(modo="navegador"),
            "relatório de outro esquema": {**self.resposta(), "relatorio": {**self.resposta()["relatorio"], "schema_version": "x/1"}},
            "como diferente do relatório": self.resposta(como="codex-exec"),
            "como desconhecido": self.resposta(como="shell"),
            "janela sem variante": {k: v for k, v in self.resposta("janela-login").items() if k != "variante"},
            "variante desconhecida": self.resposta("janela-login", variante="tudo"),
            "variante no navegador comum": self.resposta("navegador", variante="login"),
            "sem relatório": {k: v for k, v in self.resposta().items() if k != "relatorio"},
            "itens que não são lista": {**self.resposta(), "relatorio": {**self.resposta()["relatorio"], "itens": "ok"}},
        }
        for nome, resp in casos.items():
            with self.subTest(nome), self.assertRaises(self.m.EntradaInvalida):
                self.instalar(resp)
            self.assertFalse(self.destino.exists(), nome)
        for bruto in (b"nao e json", b"[]", b'{"a": 1, "a": 2}', b"\xff"):
            with self.subTest(bruto), self.assertRaises(self.m.EntradaInvalida):
                self.pj.classificar_resposta_do_canario(bruto, self.atuais)

    def test_a_jaula_que_mudou_depois_do_canario_descarta_os_modos_aprovados_antes(self):
        self.instalar(self.resposta("navegador"), self.resposta("codex-exec"))
        (Path(self.caminhos.programas) / "proxy_lista.py").write_bytes(b"proxy de outra versao\n")
        self.atuais = self.j.hashes_da_instalacao(self.cfg)
        self.instalar(self.resposta("janela-login"))
        self.assertEqual(sorted(self.instalado()["modos"]), ["navegador-janela:login"])  # os de antes eram da outra versão
        self.assertEqual(self.instalado()["hashes"], self.atuais)
        with self.assertRaises(self.j.Recusa):
            self.j.conferir_portao({}, "navegador", self.instalado(), self.atuais)

    def test_relatorio_instalado_nao_vale_para_a_jaula_que_mudou_depois(self):
        self.instalar(self.resposta("navegador"))
        rel = self.instalado()
        (Path(self.caminhos.programas) / "jaula-entrar").write_bytes(b"entrada fixa trocada\n")
        novos = self.j.hashes_da_instalacao(self.cfg)
        with self.assertRaises(self.j.Recusa) as ctx:
            self.j.conferir_portao({}, "navegador", rel, novos)
        self.assertIn("outra versão", str(ctx.exception))

    def test_idempotente_simular_e_sem_root(self):
        resp = self.resposta("navegador")   # a mesma resposta (o mesmo id e os mesmos bytes) as duas vezes
        self.instalar(resp, hoje="2026-11-08")
        antes = self.destino.read_bytes()
        res = self.instalar(resp, hoje="2026-11-08")
        self.assertEqual(res["acao"], "igual")
        self.assertEqual(self.destino.read_bytes(), antes)
        self.destino.unlink()
        res = self.instalar(self.resposta("navegador"), simular=True)
        self.assertEqual((res["acao"], res["simulacao"]), ("criar", True))
        self.assertFalse(self.destino.exists())
        reais = self.pj.Caminhos(**{**self.caminhos._asdict(), "ensaio": False})
        with self.assertRaises(self.m.EntradaInvalida) as ctx:
            self.pj.instalar_canario_jaula([self.arquivo(self.resposta(), "r.json")], reais)
        self.assertIn("sudo", str(ctx.exception))
        with self.assertRaises(self.m.EntradaInvalida):
            self.pj.instalar_canario_jaula([], self.caminhos)

    def test_jaula_nao_instalada_e_resposta_grande_demais_sao_recusadas(self):
        arquivo = self.arquivo(self.resposta(), "r.json")
        (Path(self.caminhos.programas) / "proxy_lista.py").unlink()
        with self.assertRaises(self.m.EntradaInvalida) as ctx:
            self.pj.instalar_canario_jaula([arquivo], self.caminhos)
        self.assertIn("não está instalada", str(ctx.exception))
        (Path(self.caminhos.programas) / "proxy_lista.py").write_bytes(b"proxy de ensaio\n")
        grande = self.base / "grande.json"
        grande.write_bytes(b" " * (1 << 20) + b"{}")
        with self.assertRaises(self.m.EntradaInvalida):
            self.pj.instalar_canario_jaula([grande], self.caminhos)
        with self.assertRaises(self.m.EntradaInvalida):
            self.pj.instalar_canario_jaula([self.base / "nao-existe.json"], self.caminhos)

    def test_texto_do_resultado_diz_o_modo_o_veredito_e_o_proximo_passo(self):
        res = self.instalar(self.resposta("navegador"), self.resposta("codex-exec", reprovar=("rede_direta",)))
        texto = "\n".join(self.pj.texto_do_canario(res))
        for trecho in ("[criar]", "modo navegador: APROVADO", "modo codex-exec: REPROVADO (rede_direta)",
                       "aprovados no relatório instalado: navegador"):
            self.assertIn(trecho, texto)
        self.assertIn("preparar-wsl.sh", res["proximo_passo"])

    def test_linha_de_comando_do_titular(self):
        """`preparo_host.py instalar-canario-jaula` com a pasta de ensaio: o que o preparar-wsl.sh --canario-jaula roda."""
        arquivos = [self.arquivo(self.resposta("navegador"), "a.json"), self.arquivo(self.resposta("codex-exec"), "b.json")]
        base = [sys.executable, "-I", "-B", str(_SKILL / "assets" / "host" / "preparo_host.py"), "instalar-canario-jaula",
                "--area-raiz", str(self.base / "area"), "--ensaio-base", str(self.base / "jaula-ensaio")]
        r = _subprocess.run([*base, "--relatorio", str(arquivos[0]), "--relatorio", str(arquivos[1]), "--texto"],
                            capture_output=True, text=True, encoding="utf-8", env=_ENV, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("modo codex-exec: APROVADO", r.stdout)
        self.assertEqual(sorted(self.instalado()["modos"]), ["codex-exec", "navegador"])
        r = _subprocess.run([*base, "--relatorio", str(self.arquivo({"x": 1}, "c.json"))], capture_output=True,
                            text=True, encoding="utf-8", env=_ENV, timeout=120)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)  # resposta que não é do canário: recusa
        r = _subprocess.run([sys.executable, "-I", "-B", str(_SKILL / "assets" / "host" / "preparo_host.py"),
                             "instalar-canario-jaula", "--relatorio", str(arquivos[0])], capture_output=True, text=True,
                            encoding="utf-8", env=_ENV, timeout=120)
        self.assertNotEqual(r.returncode, 0)  # sem root e fora de ensaio


if __name__ == "__main__":
    unittest.main()
