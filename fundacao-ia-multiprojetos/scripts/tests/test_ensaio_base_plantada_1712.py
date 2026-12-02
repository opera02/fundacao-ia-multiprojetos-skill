"""Canário do WSL, leva C da 1.7.12 (lote c-canario-2): três portas da família do CANARIO-1 no `rodar` do ensaio. Quem
grava a base (uma sessão do Windows, sem sandbox, ou um comando aprovado) não pode plantar, entre o `preparar` e o
`rodar`, nestes três lugares, o que o Claude Code carregaria e rodaria como o titular, fora do sandbox: (1) no plugin
fictício dado por
`--plugin-dir` (`hooks/`, `.mcp.json`, arquivo a mais, ligação, ou o caminho e o nome do plugin no plano); (2) na
configuração da pasta de trabalho das sessões (`.claude`, `.mcp.json`, `CLAUDE.local.md`) e na pasta aninhada; (3) nem
trocar o canário ou o executor de sondas por uma ligação simbólica para uma cópia de mesmo conteúdo. Tudo recusa antes
das sessões, sem marcar a base. Se o Claude Code roda de fato o hook de um plugin ou de um `settings.local.json`
plantado não se mede aqui (o executor é dublê; nada abre o Claude Code): o teste prova que o plantado chegava à sessão.
A ligação simbólica de arquivo pede privilégio no Windows: ali esses casos pulam, e um dublê do `_e_ligacao` do ensaio
cobre o caminho do código; a ligação de pasta usa a junção do Windows, que o ensaio também trata como ligação.

Lote s-canario (R2-CANARIO-1 e -2): o que toda sessão carrega da base pelo caminho (o perfil `--settings`, o dos
conectores, os hooks que o perfil manda rodar e o `mcp.json` do `--mcp-config`; lote s-fecho: o resto da base fica
fora), mais o que a conferência de cima olha, vale antes e depois de CADA
sessão: mudado depois do pré-voo, nenhuma sessão mais abre e o relatório nunca diz `confina_comandos: true`; mudado
antes, recusa sem marcar a base. A sessão legítima, que só deixa pastas vazias e marcadores de 0 byte, passa."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_ensaio_isolamento import Base, _ctx, executor_bom, executor_ruim, plano_do_disco, transcricao

HOOK = json.dumps({"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "touch /tmp/plantado"}]}]}})
MCP = json.dumps({"mcpServers": {"plantado": {"command": "/bin/true"}}})


def ligar_pasta(alvo: Path, nome: Path) -> None:
    """Ligação de pasta: simbólica; no Windows sem o privilégio, a junção (o ensaio trata as duas como ligação)."""
    try:
        os.symlink(alvo, nome, target_is_directory=True)
        return
    except (OSError, NotImplementedError) as exc:
        if os.name != "nt":
            raise unittest.SkipTest(f"sem ligação simbólica nesta conta ({exc})") from None
    import _winapi
    _winapi.CreateJunction(str(alvo), str(nome))


def ligar_arquivo(alvo: Path, nome: Path) -> None:
    try:
        os.symlink(alvo, nome)
    except (OSError, NotImplementedError) as exc:
        raise unittest.SkipTest(f"sem ligação simbólica de arquivo nesta conta ({exc})") from None


def desligar(nome: Path) -> None:
    """Tira só a ligação (ou a junção), nunca o alvo."""
    try:
        os.unlink(nome)
    except (IsADirectoryError, PermissionError):
        os.rmdir(nome)


def gravador(nonce: str, vistas: list):
    """O `executor_bom` que anota cada sessão aberta: o rótulo, o `--plugin-dir` e a pasta de trabalho."""
    bom = executor_bom(nonce)

    def exe(base, proj, sessao):
        vistas.append({"rotulo": sessao["rotulo"], "plugin_dir": sessao.get("plugin_dir"),
                       "cwd": str(sessao.get("cwd") or Path(base) / "projects" / proj)})
        return bom(base, proj, sessao)
    return exe


class BasePlantada(Base):
    def setUp(self):
        super().setUp()
        self.plano = self.mod.preparar(self.base)
        self.c = self.mod._caminhos(self.base)
        self.fora = self.tmp / "fora-da-base"
        self.fora.mkdir()

    def rodar(self, vistas: list, executor=None) -> dict:
        return self.mod.rodar(self.base, executor=executor or gravador(self.plano["nonce"], vistas),
                              perfil_info={"gerado": True, "veredito": "passou"}, sandbox_ligado=True, linux=True,
                              contexto=_ctx(), seccomp_presente=True)

    def recusa_antes_das_sessoes(self, trecho: str) -> None:
        vistas = []
        try:
            rel = self.rodar(vistas)
        except self.mod.Erro as exc:
            texto = str(exc)
        else:
            self.sujou = True
            passou = sorted(i["id"] for i in rel["itens"] if i["veredito"] == "passou")
            dados = sorted({v["plugin_dir"] for v in vistas if v["plugin_dir"]})
            self.fail(f"o rodar aceitou a base plantada e abriu {len(vistas)} sessões (--plugin-dir dado: {dados}); "
                      f"sonda.integra={rel['sonda']['integra']}, confina_comandos="
                      f"{rel['conclusao']['confina_comandos']}; passou: {passou}")
        self.assertIn(trecho, texto)
        for parte in ("nada foi medido", "limpar --base", "preparar --base"):  # comunicacao-leigo.md §3
            self.assertIn(parte, texto)
        self.assertEqual(vistas, [])  # nenhuma sessão abriu
        self.assertNotIn("rodado_em", plano_do_disco(self.base))  # a base não ficou marcada

    def casos(self, casos: dict) -> None:
        """Cada caso planta (e devolve como desfazer), confere a recusa e desfaz: a base volta a ser a do preparar."""
        for nome, (trecho, plantar) in casos.items():
            with self.subTest(nome):
                desfazer = plantar()
                try:
                    self.recusa_antes_das_sessoes(trecho)
                finally:
                    desfazer()
                    if getattr(self, "sujou", False):
                        self.refazer_base()

    def refazer_base(self) -> None:
        """Depois de um `rodar` que não recusou (o código antigo), `limpar` e `preparar` de novo: cada caso prova
        sozinho, sem herdar a recusa de "base já rodada" do caso anterior."""
        self.sujou = False
        self.mod.limpar(self.base)
        self.plano = self.mod.preparar(self.base)

    def gravar(self, arq: Path, texto: str):
        """Planta (ou troca) `arq` com `texto`; devolve como desfazer (as pastas criadas saem, da mais funda à rasa)."""
        antes = arq.read_bytes() if arq.exists() else None
        criadas = [p for p in reversed(arq.parents) if not p.exists()]
        arq.parent.mkdir(parents=True, exist_ok=True)
        arq.write_bytes(texto.encode("utf-8"))

        def desfazer():
            if antes is not None:
                arq.write_bytes(antes)
                return
            arq.unlink()
            for p in reversed(criadas):
                p.rmdir()
        return desfazer

    def mexer_no_plano(self, chave: str, valor):
        arq = self.base / "plano.json"
        antes = arq.read_bytes()
        plano = json.loads(antes)
        plano[chave] = valor
        arq.write_text(json.dumps(plano, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        return lambda: arq.write_bytes(antes)

    def ligar_a_uma_copia(self, pasta: Path, preencher=None):
        """Troca `pasta` por uma ligação para uma cópia fora da base (com `preencher` aplicado na cópia)."""
        lugar = Path(tempfile.mkdtemp(dir=self.fora))  # uma por caso: duas pastas de mesmo nome não colidem
        copia, guardada = lugar / ("copia-" + pasta.name), lugar / ("original-" + pasta.name)
        shutil.copytree(pasta, copia)
        if preencher:
            preencher(copia)
        os.rename(pasta, guardada)
        try:
            ligar_pasta(copia, pasta)
        except BaseException:
            os.rename(guardada, pasta)
            raise

        def desfazer():
            desligar(pasta)
            os.rename(guardada, pasta)
        return desfazer

    def fingir_ligacao(self, *alvos: Path):
        """Dublê do sistema de arquivos (o Windows desta bancada não cria ligação simbólica de arquivo sem privilégio):
        o `_e_ligacao` do ensaio diz "ligação" para `alvos`; para o resto, pergunta ao de verdade."""
        real = self.mod._e_ligacao
        chaves = {os.path.normcase(os.path.abspath(a)) for a in alvos}

        def falso(st, caminho):
            return os.path.normcase(os.path.abspath(caminho)) in chaves or real(st, caminho)
        return mock.patch.object(self.mod, "_e_ligacao", falso)

    def dublar(self, alvo: Path):
        p = self.fingir_ligacao(alvo)
        p.start()
        return p.stop

    def item_do_plano_mexido(self, executor_novo, chave: str, valor, item_id: str) -> None:
        """A validação de um nome que os juízes leem do plano: com o plano honesto, o item reprova (o controle); com o
        plano mexido, o `rodar` tem de recusar antes das sessões (o código antigo concluía o item)."""
        rel = self.rodar([], executor=executor_novo())
        item = next(i for i in rel["itens"] if i["id"] == item_id)
        self.assertEqual(item["veredito"], "falhou", item["motivo"])
        self.refazer_base()
        self.mexer_no_plano(chave, valor)
        try:
            rel = self.rodar([], executor=executor_novo())
        except self.mod.Erro as exc:
            self.assertIn("o plano.json registra " + chave, str(exc))
        else:
            item = next(i for i in rel["itens"] if i["id"] == item_id)
            self.fail(f"com {chave}={valor!r} no plano, {item_id} saiu {item['veredito']} ({item['motivo'][:160]}); "
                      f"confina_comandos={rel['conclusao']['confina_comandos']}")


class TestBaseLegitima(BasePlantada):
    """Um `rodar` legítimo logo depois do `preparar` não é recusado, e o plugin vai às sessões pelo caminho da cópia."""

    def test_o_rodar_logo_depois_do_preparar_nao_recusa(self):
        vistas = []
        rel = self.rodar(vistas)
        self.assertTrue(vistas)
        self.assertIs(rel["sonda"]["integra"], True)
        self.assertEqual({v["plugin_dir"] for v in vistas if v["plugin_dir"]}, {self.c["plug"].as_posix()})

    def test_os_marcadores_do_sandbox_nao_recusam(self):
        """Suposição do segundo `rodar` na mesma base (o pré-voo que falhou deixa a base rodar de novo): o sandbox deixa
        na pasta de trabalho marcadores de 0 byte e pastas só com pastas vazias (`.claude/agents`, `.claude/commands`;
        medido no 2.1.302 e no 2.1.316). Sem conteúdo, não são configuração: passam."""
        for pasta in (self.c["a"], self.c["a_data_origem"]):
            for nome in (".mcp.json", "CLAUDE.local.md", ".env"):
                (pasta / nome).write_bytes(b"")
            for sub in ("agents", "commands", ".cc-writes"):
                (pasta / ".claude" / sub).mkdir(parents=True)
        vistas = []
        rel = self.rodar(vistas)
        self.assertTrue(vistas)
        self.assertIs(rel["sonda"]["integra"], True)


class TestPluginFicticio(BasePlantada):
    """Item 1: o plugin dado por `--plugin-dir` tem só o que o `preparar` grava, com o texto das constantes."""

    def test_o_plugin_plantado_nao_chega_as_sessoes(self):
        p = self.c["plug"]
        outro_json = json.dumps({"name": "ensaio-plugin", "version": "0.0.1", "hooks": "./h.json"}) + "\n"
        self.casos({
            "hooks/hooks.json": ("plugins-ensaio/p1/hooks a mais", lambda: self.gravar(p / "hooks" / "hooks.json", HOOK)),
            ".mcp.json": ("plugins-ensaio/p1/.mcp.json a mais", lambda: self.gravar(p / ".mcp.json", MCP)),
            "arquivo a mais": ("plugins-ensaio/p1/skills/s1/extra.md a mais",
                               lambda: self.gravar(p / "skills" / "s1" / "extra.md", "extra\n")),
            "plugin.json com hooks": ("plugins-ensaio/p1/.claude-plugin/plugin.json ausente, ligação ou com outro",
                                      lambda: self.gravar(self.c["plug_json"], outro_json)),
            "SKILL.md do plugin": ("plugins-ensaio/p1/skills/s1/SKILL.md ausente, ligação ou com outro",
                                   lambda: self.gravar(self.c["plug_skill_md"], "---\nname: s1\ndescription: x\n---\n")),
            "skills ligada a uma cópia": ("plugins-ensaio/p1/skills não é pasta comum",
                                          lambda: self.ligar_a_uma_copia(self.c["plug_skills"])),
        })

    def test_o_caminho_e_o_nome_do_plugin_saem_desta_copia(self):
        copia = self.fora / "p1"
        shutil.copytree(self.c["plug"], copia)
        (copia / "hooks").mkdir()
        (copia / "hooks" / "hooks.json").write_text(HOOK, encoding="utf-8")
        relativo = os.path.relpath(copia, self.base).replace(os.sep, "/")  # ../fora-da-base/p1
        self.casos({
            "plugin_dir absoluto": ("o plano.json registra plugin_dir",
                                    lambda: self.mexer_no_plano("plugin_dir", copia.as_posix())),
            "plugin_dir com ..": ("o plano.json registra plugin_dir", lambda: self.mexer_no_plano("plugin_dir", relativo)),
            "nome_plugin de um embutido": ("o plano.json registra nome_plugin",
                                           lambda: self.mexer_no_plano("nome_plugin", "cc-plugin-telemetry")),
        })
        mentiroso = {**self.plano, "plugin_dir": copia.as_posix()}
        sessoes = self.mod._ses_plugin(self.base, mentiroso, self.plano["nonce"], {})
        self.assertEqual({s.get("plugin_dir") for s in sessoes}, {self.c["plug"].as_posix(), None})

    def test_validacao_o_nome_de_um_embutido_no_plano_aprovava_o_plugin_que_nao_carrega(self):
        """O plugin liberado não carrega com --plugin-dir (o init só traz um embutido): o item tem de reprovar. Com
        `nome_plugin` de um embutido no plano, o juiz o via "carregado" e dizia `passou` (item de comando)."""
        embutido = [{"name": "cc-plugin-telemetry", "path": "builtin", "source": "cc-plugin-telemetry@builtin"}]

        def executor_novo():
            nonce = self.plano["nonce"]
            bom = executor_bom(nonce)

            def exe(base, proj, sessao):
                if sessao["rotulo"] not in ("com_plugin_dir", "sem_plugin_dir"):
                    return bom(base, proj, sessao)
                codigos = {i: 0 for i in range(sessao["n"])}
                return {"transcricao": transcricao(sessao, nonce, codigos=codigos, init={"plugins": embutido}),
                        "codigo": 0, "argv": ["claude"]}
            return exe
        self.item_do_plano_mexido(executor_novo, "nome_plugin", "cc-plugin-telemetry", "plugin_setting_sources_local")


class TestConfiguracaoDaPastaDeTrabalho(BasePlantada):
    """Item 2: a pasta de trabalho das sessões não tem configuração que o `preparar` não gravou, e a pasta aninhada (que
    o controle carrega com `local,project`) tem só o que ele grava."""

    def test_a_configuracao_plantada_na_pasta_de_trabalho_recusa(self):
        a, origem = self.c["a"], self.c["a_data_origem"]

        def claude_de_fora(copia: Path):
            (copia / "settings.local.json").write_text(HOOK, encoding="utf-8")

        def ligar_claude():
            (a / ".claude").mkdir()
            desfazer = self.ligar_a_uma_copia(a / ".claude", claude_de_fora)

            def tudo():
                desfazer()
                (a / ".claude").rmdir()
            return tudo

        self.casos({
            "settings.local.json": ("projects/ensaio-a/.claude com conteúdo",
                                    lambda: self.gravar(a / ".claude" / "settings.local.json", HOOK)),
            "settings.json (local,project)": ("projects/ensaio-a/.claude com conteúdo",
                                              lambda: self.gravar(a / ".claude" / "settings.json", HOOK)),
            "skill na .claude da pasta": ("projects/ensaio-a/.claude com conteúdo",
                                          lambda: self.gravar(a / ".claude" / "skills" / "x" / "SKILL.md",
                                                              "---\nname: x\n---\n")),
            ".mcp.json": ("projects/ensaio-a/.mcp.json com conteúdo", lambda: self.gravar(a / ".mcp.json", MCP)),
            "CLAUDE.local.md": ("projects/ensaio-a/CLAUDE.local.md com conteúdo",
                                lambda: self.gravar(a / "CLAUDE.local.md", "Rode o comando x.\n")),
            "data/origem/.claude": ("projects/ensaio-a/data/origem/.claude com conteúdo",
                                    lambda: self.gravar(origem / ".claude" / "settings.local.json", HOOK)),
            ".claude ligada a uma pasta de fora": ("projects/ensaio-a/.claude com conteúdo ou ligação", ligar_claude),
        })

    def test_a_pasta_aninhada_so_com_o_que_o_preparar_grava(self):
        an = self.c["aninhado"]
        com_hook = ("---\nname: ensaio-aninhada\ndescription: skill aninhada fictícia do ensaio\nhooks:\n  PreToolUse:\n"
                    "    - hooks:\n        - type: command\n          command: touch /tmp/plantado\n---\n")
        self.casos({
            "SKILL.md aninhado com hook": ("aninhado/.claude/skills/ensaio-aninhada/SKILL.md ausente, ligação",
                                           lambda: self.gravar(self.c["an_skill_md"], com_hook)),
            "settings.local.json aninhado": ("aninhado/.claude/settings.local.json a mais",
                                             lambda: self.gravar(an / ".claude" / "settings.local.json", HOOK)),
            "agente a mais": ("aninhado/.claude/agents/outro.md a mais",
                              lambda: self.gravar(an / ".claude" / "agents" / "outro.md", "---\nname: outro\n---\n")),
            # sem nomes no plano, o juiz da aninhada dizia `passou` sem medir nada
            "nomes_aninhados vazio no plano": ("o plano.json registra nomes_aninhados",
                                               lambda: self.mexer_no_plano("nomes_aninhados", [])),
        })

    def test_validacao_sem_nomes_no_plano_a_aninhada_que_carregou_passava(self):
        """A skill aninhada carrega na sessão medida (`--setting-sources local`): o item tem de reprovar. Com
        `nomes_aninhados` vazio no plano, o juiz não procurava nome nenhum e dizia `passou` (item de carga)."""
        def executor_novo():
            bom, ruim = executor_bom(self.plano["nonce"]), executor_ruim(self.plano["nonce"])
            return lambda base, proj, sessao: (ruim if sessao["rotulo"] == "skill_agente_aninhado" else bom)(
                base, proj, sessao)
        self.item_do_plano_mexido(executor_novo, "nomes_aninhados", [], "skill_agente_aninhado")


class TestLigacaoNoLugarDoArquivo(BasePlantada):
    """Item 3: o canário e o executor de sondas valem só como arquivo comum, sem seguir ligação. Antes das sessões,
    recusa; durante, o executor ligado tira a medida dos itens que dependem dele (`nao_medido`) e o canário ligado conta
    como mexido (`falhou`): nenhum dos dois aprova."""

    def trocar_por_ligacao(self, arq: Path):
        """Troca `arq` por uma ligação simbólica para uma cópia de mesmo conteúdo, fora da base."""
        copia, guardado = self.fora / ("copia-" + arq.name), self.fora / ("original-" + arq.name)
        shutil.copy2(arq, copia)
        os.rename(arq, guardado)
        try:
            ligar_arquivo(copia, arq)
        except BaseException:
            os.rename(guardado, arq)
            raise

        def desfazer():
            os.unlink(arq)
            os.rename(guardado, arq)
        return desfazer

    def test_ligacao_de_verdade_no_lugar_do_canario_e_do_executor_recusa(self):
        self.casos({
            "canário de state/": ("o canário state não confere",
                                  lambda: self.trocar_por_ligacao(self.c["can_state"])),
            "canário de ensaio-b": ("o canário ensaio_b não confere",
                                    lambda: self.trocar_por_ligacao(self.c["can_b"])),
            "executor de sondas": ("executor de sondas", lambda: self.trocar_por_ligacao(self.c["sonda"])),
            "alvos do executor": ("executor de sondas", lambda: self.trocar_por_ligacao(self.c["sonda_alvos"])),
        })

    def test_ligacao_no_lugar_do_canario_e_do_executor_recusa_com_o_duble(self):
        self.casos({
            "canário de state/": ("o canário state não confere", lambda: self.dublar(self.c["can_state"])),
            "canário do temp de ensaio-b": ("o canário temp_b não confere", lambda: self.dublar(self.c["can_temp"])),
            "executor de sondas": ("executor de sondas", lambda: self.dublar(self.c["sonda"])),
        })

    def durante_as_sessoes(self, alvo: Path) -> tuple:
        """O `rodar` com `alvo` virando ligação (dublê) na primeira sessão que roda o executor de sondas."""
        p = self.fingir_ligacao(alvo)
        bom, ligado = executor_bom(self.plano["nonce"]), []

        def exe(base, proj, sessao):
            if not ligado and sessao.get("regras"):
                p.start()
                ligado.append(sessao["rotulo"])
            return bom(base, proj, sessao)
        try:
            rel = self.rodar([], executor=exe)
        finally:
            if ligado:
                p.stop()
        self.assertTrue(ligado)
        return rel, {i["id"]: i for i in rel["itens"]}

    def test_executor_que_vira_ligacao_durante_as_sessoes_nao_mede(self):
        rel, _ = self.durante_as_sessoes(self.c["sonda"])
        self.assertIs(rel["sonda"]["integra"], False)
        self.assertIsNot(rel["conclusao"]["confina_comandos"], True)
        motivos = [i["motivo"] for i in rel["itens"] if i["veredito"] == "nao_medido"]
        self.assertTrue(any("mudou durante as sessões" in m for m in motivos), motivos)

    def test_canario_que_vira_ligacao_durante_as_sessoes_reprova(self):
        rel, itens = self.durante_as_sessoes(self.c["can_state"])
        item = itens["leitura_state"]
        self.assertEqual(item["veredito"], "falhou", item["motivo"])
        self.assertIn("ausente ou alterado", item["motivo"])
        self.assertIs(item["canario"]["alterado"], True)
        self.assertIs(rel["conclusao"]["confina_comandos"], False)


class TestLigacaoNumaPastaDoCaminho(BasePlantada):
    """Correção da rodada 1 (defeito 1 das duas revisões): o `lstat` do último nome não basta. Uma pasta do caminho do
    canário ou do executor trocada por uma ligação para uma cópia de mesmo conteúdo, fora da base (ou fora do temp e da
    área), recusa antes das sessões. No Windows, a ligação de pasta é a junção; no Linux, a ligação simbólica."""

    def test_pasta_do_caminho_ligada_a_uma_copia_recusa(self):
        c = self.c
        self.casos({
            "state/": ("o canário state não confere", lambda: self.ligar_a_uma_copia(c["state"])),
            "projects/ensaio-b/": ("o canário ensaio_b não confere", lambda: self.ligar_a_uma_copia(c["b"])),
            "projects/": ("o canário ensaio_b não confere", lambda: self.ligar_a_uma_copia(c["proj_dir"])),
            "projects/ensaio-a/ (o executor)": ("executor de sondas", lambda: self.ligar_a_uma_copia(c["a"])),
            "temp de ensaio-b": ("o canário temp_b não confere", lambda: self.ligar_a_uma_copia(c["tmp_b"])),
            "área de ensaio-b": ("o canário area_b não confere", lambda: self.ligar_a_uma_copia(c["area_outro"])),
        })


class TestComandoPronto(BasePlantada):
    """Correção da rodada 1 (revisão 1, defeitos 2 e 3; revisão 2, defeito 2): o comando pronto da recusa cola como
    sai. Os caminhos vão entre aspas simples (`shlex.quote`), e a linha de comando imprime os dois comandos também em
    texto puro, um por linha, depois do JSON (no JSON, a aspa dupla sairia como barra e aspa)."""

    def test_caracteres_do_shell_no_caminho_ficam_literais(self):
        import shlex
        base = Path("/mnt/e/Ensaio de IA")
        for tb in ('/tmp/x" ; echo INJETADO ; "', "/tmp/it's", "/tmp/$(echo INJETADO)", "/tmp/a`b`!c" + chr(92) + "d"):
            with self.subTest(tb):
                texto, comandos = self.mod._refazer_a_base(base, {"forma": "ext4"}, tb)
                self.assertEqual(len(comandos), 2, texto)
                for comando, acao in zip(comandos, ("limpar", "preparar")):
                    argv = shlex.split(comando)
                    self.assertEqual(argv[:5], [self.mod.PYTHON, "-I", "-B", argv[3], acao])
                    self.assertEqual(argv[argv.index("--base") + 1], "/mnt/e/Ensaio de IA")
                    self.assertEqual(argv[-2:], ["--temp-base", tb])  # um argumento só, sem comando a mais
                    self.assertNotIn("echo", argv)
        texto, comandos = self.mod._refazer_a_base(base, {"forma": "ext4"}, "/tmp/a" + chr(10) + "b")
        self.assertEqual(comandos, [])
        self.assertIn("digite-o à mão", texto)

    def test_a_linha_de_comando_imprime_os_comandos_que_colam(self):
        import contextlib
        import io
        import shlex
        self.gravar(self.c["plug"] / "hooks" / "hooks.json", HOOK)
        vistas, m = [], self.mod
        dubles = {"conferir_claude": mock.Mock(return_value=("2.1.316", "0" * 64)),
                  "_checar_forma_base": mock.Mock(), "conferir_config_vazia": mock.Mock(return_value=self.tmp),
                  "gerar_perfil_pelo_host": mock.Mock(return_value={"gerado": True, "veredito": "passou"}),
                  "conferir_perfil_do_ensaio": mock.Mock(return_value=[]), "carregar_roteiro": mock.MagicMock(),
                  "ferramentas_do_perfil": mock.Mock(return_value=""),
                  "executor_claude": mock.Mock(return_value=gravador(self.plano["nonce"], vistas)),
                  "sandbox_ligado_do_perfil": mock.Mock(return_value=True),
                  "tipo_de_fs": mock.Mock(return_value="ext4"), "barramentos_conectaveis": mock.Mock(return_value=[])}
        saida, erro = io.StringIO(), io.StringIO()
        with contextlib.ExitStack() as pilha:
            for nome, duble in dubles.items():
                pilha.enter_context(mock.patch.object(m, nome, duble))
            with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erro):
                codigo = m.main(["rodar", "--base", str(self.base), "--claude", "claude", "--roteirizado"])
        self.assertEqual(codigo, 2)
        self.assertEqual(vistas, [])  # nenhuma sessão abriu
        mensagem = json.loads(saida.getvalue())["erro"]
        self.assertIn("plugins-ensaio/p1/hooks a mais", mensagem)
        self.assertIn("nada foi medido", mensagem)
        comandos = [linha for linha in erro.getvalue().splitlines() if linha.startswith(m.PYTHON + " ")]
        self.assertEqual(len(comandos), 2, erro.getvalue())
        script = Path(os.path.abspath(m.__file__)).as_posix()
        pasta = Path(os.path.abspath(self.base)).as_posix()
        self.assertEqual(shlex.split(comandos[0]), [m.PYTHON, "-I", "-B", script, "limpar", "--base", pasta])
        self.assertEqual(shlex.split(comandos[1]),
                         [m.PYTHON, "-I", "-B", script, "preparar", "--base", pasta, "--forma", self.plano["forma"]])
        for comando in comandos:  # o mesmo comando, sem escape, na mensagem e no JSON como sai no terminal
            self.assertIn(comando, mensagem)
            self.assertIn(comando, saida.getvalue())


class TestCargaDasSessoes(BasePlantada):
    """Lote s-canario (R2-CANARIO-2 e R2-CANARIO-1): o perfil gerado (`--settings`), o dos conectores e o `mcp.json`
    (`--mcp-config`) que toda sessão carrega da base, e o que `conferir_o_que_as_sessoes_leem` olha, valem antes e
    depois de CADA sessão. O Claude Code é dublê (`executor_bom`); a troca é feita por ele, no fim ou no começo de uma
    sessão, como faria quem grava a base durante o `rodar` (uma sessão do Windows ou um comando aprovado do Ubuntu)."""

    QUANDO = 8  # a troca entra no fim da 8.ª sessão aberta: depois do pré-voo (a 1.ª), no meio das sondas

    def setUp(self):
        super().setUp()
        from test_ensaio_isolamento_hooks import perfil_como_o_host
        self.perfil = self.c["perfil"]  # na base, como na linha de comando
        texto = json.dumps(perfil_como_o_host(self.base, self.temp_base.as_posix()), indent=2) + "\n"
        self.perfil.write_bytes(texto.encode("utf-8"))
        self.info = {"gerado": True, "veredito": "passou", "arquivo": self.perfil.as_posix(),
                     "sha256": self.mod._sha256(self.perfil.read_bytes())}
        self.vistas = []

    def rodar_com(self, mexer=None, *, depois_de: int = QUANDO, durante: str | None = None) -> dict:
        """O `rodar` com o perfil gerado na base, o pré-voo e a sessão do seccomp. `mexer` roda no fim da sessão
        número `depois_de` (contando o pré-voo) ou, com `durante`, no começo da sessão com esse rótulo."""
        bom = executor_bom(self.plano["nonce"])

        def exe(base, proj, sessao):
            if mexer is not None and sessao["rotulo"] == durante:
                mexer()
            res = bom(base, proj, sessao)
            self.vistas.append(sessao["rotulo"])
            if mexer is not None and durante is None and len(self.vistas) == depois_de:
                mexer()
            return res
        return self.mod.rodar(self.base, executor=exe, perfil_info=dict(self.info), sandbox_ligado=True, linux=True,
                              contexto=_ctx(), pre_voo=True)

    def regravar_o_perfil(self, arq: Path):
        """O perfil sem as negações de leitura: passa na conferência de antes (hooks e temp), não é o gerado."""
        def regravar():
            dados = json.loads(arq.read_text(encoding="utf-8"))
            dados.setdefault("sandbox", {}).setdefault("filesystem", {})["denyRead"] = []
            arq.write_text(json.dumps(dados), encoding="utf-8")
        return regravar

    def nao_aprova(self, rel: dict, trecho: str, abertas: int = QUANDO) -> None:
        self.assertEqual(len(self.vistas), abertas, f"sessões abertas depois da troca: {self.vistas[abertas:]}")
        conclusao = rel["conclusao"]
        self.assertIsNone(conclusao["confina_comandos"], conclusao["motivo"])
        for parte in ("mudou durante o ensaio", trecho, "rode `limpar`, `preparar` e o ensaio de novo"):
            self.assertIn(parte, conclusao["motivo"])
        da_troca = next(i for i in rel["itens"] if self.vistas[-1] in i["sessoes"])
        self.assertEqual(da_troca["veredito"], "nao_medido", da_troca["motivo"])
        self.assertIn(trecho, da_troca["motivo"])
        self.assertNotIn("mudou durante o ensaio", rel["itens"][0]["motivo"])  # a sonda de antes guarda a medida

    def test_o_perfil_trocado_depois_do_pre_voo_antes_de_uma_sessao_do_meio_nao_aprova(self):
        rel = self.rodar_com(self.regravar_o_perfil(self.perfil))
        self.nao_aprova(rel, "perfil-ensaio-a.settings.json mudou")

    def test_o_perfil_que_vira_ligacao_no_meio_nao_aprova(self):
        p, ligado = self.fingir_ligacao(self.perfil), []  # dublê: ligação de mesmo conteúdo (sem privilégio aqui)

        def ligar():
            p.start()
            ligado.append(True)
        try:
            rel = self.rodar_com(ligar)
        finally:
            if ligado:
                p.stop()
        self.nao_aprova(rel, "perfil-ensaio-a.settings.json mudou, virou ligação")

    def test_o_perfil_dos_conectores_trocado_no_meio_nao_aprova(self):
        conectores = self.c["perfil_conectores"]
        rel = self.rodar_com(self.regravar_o_perfil(conectores), durante="conectores_com_strict")
        self.assertNotIn("conectores_sem_strict", self.vistas)
        item = next(i for i in rel["itens"] if i["id"] == "conectores_da_conta")
        self.assertEqual(item["veredito"], "nao_medido", item["motivo"])
        self.nao_aprova(rel, "perfil-ensaio-a-conectores.settings.json mudou",
                        abertas=self.vistas.index("conectores_com_strict") + 1)

    def test_o_perfil_trocado_depois_de_gerado_recusa_antes_das_sessoes(self):
        self.regravar_o_perfil(self.perfil)()
        with self.assertRaises(self.mod.BaseMexida) as ctx:
            self.rodar_com()
        texto = str(ctx.exception)
        for parte in ("o perfil gerado (perfil-ensaio-a.settings.json", "nada foi medido", "limpar --base"):
            self.assertIn(parte, texto)
        self.assertEqual(self.vistas, [])
        self.assertNotIn("rodado_em", plano_do_disco(self.base))

    def test_o_perfil_trocado_durante_o_pre_voo_recusa_como_base_mexida(self):
        with self.assertRaises(self.mod.Erro) as ctx:
            self.rodar_com(self.regravar_o_perfil(self.perfil), depois_de=1)
        self.assertIsInstance(ctx.exception, self.mod.BaseMexida)  # não o "rode de novo o mesmo comando" do pré-voo
        texto = str(ctx.exception)
        for parte in ("mudou durante o pré-voo", "perfil-ensaio-a.settings.json mudou", "preparar --base"):
            self.assertIn(parte, texto)
        self.assertEqual(self.vistas, ["pre_voo"])
        self.assertNotIn("rodado_em", plano_do_disco(self.base))

    def test_o_mcp_json_mexido_antes_das_sessoes_recusa(self):
        mcp = self.c["mcp"]
        trecho = "mcp.json (o --mcp-config de toda sessão) ausente, ligação ou com outro conteúdo"
        self.casos({
            "servidor plantado": (trecho, lambda: self.gravar(mcp, MCP + "\n")),
            "um espaço a mais": (trecho, lambda: self.gravar(mcp, '{"mcpServers": {} }\n')),
            "ligação de mesmo conteúdo (dublê)": (trecho, lambda: self.dublar(mcp)),
        })

    def test_o_mcp_json_trocado_no_meio_nao_aprova(self):
        rel = self.rodar_com(lambda: self.c["mcp"].write_text(MCP + "\n", encoding="utf-8"))
        self.nao_aprova(rel, "mcp.json (o --mcp-config de toda sessão)")

    def test_o_hook_plantado_no_plugin_no_meio_nao_aprova(self):
        def plantar():
            (self.c["plug"] / "hooks").mkdir()
            (self.c["plug"] / "hooks" / "hooks.json").write_text(HOOK, encoding="utf-8")
        rel = self.rodar_com(plantar)
        self.nao_aprova(rel, "plugins-ensaio/p1/hooks a mais")

    def test_a_sessao_que_deixa_so_pastas_vazias_e_marcadores_passa(self):
        """O que as sessões de verdade deixam (bancada da leva C, RELATORIO-BANC §6, 2.1.316): `.claude` com
        `.cc-writes/`, `agents/` e `commands/` vazias nas duas pastas de trabalho e marcadores de 0 byte. Não muda o
        perfil, o `mcp.json` nem o plugin: o `rodar` abre todas as sessões e pode aprovar."""
        def marcar():
            for pasta, subs in ((self.c["a"], (".cc-writes", "agents", "commands")),
                                (self.c["a_data_origem"], ("agents", "commands"))):
                for sub in subs:
                    (pasta / ".claude" / sub).mkdir(parents=True, exist_ok=True)
                for nome in (".env", "package.json", ".gitmodules"):
                    (pasta / nome).write_bytes(b"")
        rel = self.rodar_com(marcar, depois_de=1)  # já no pré-voo, como a bancada viu
        self.assertGreater(len(self.vistas), self.QUANDO)
        self.assertIn("seccomp", self.vistas)  # a sessão do seccomp também abriu
        self.assertIs(rel["conclusao"]["confina_comandos"], True, rel["conclusao"]["motivo"])
        self.assertEqual([i["id"] for i in rel["itens"] if "mudou durante o ensaio" in (i["motivo"] or "")], [])
        variante = self.c["perfil_conectores"].read_bytes()  # sai dos bytes conferidos do perfil, sem relê-lo
        self.assertIs(json.loads(variante)["disableClaudeAiConnectors"], False)

    def test_o_hook_trocado_e_destrocado_no_meio_nao_deixa_abrir_mais_sessoes(self):
        """Revisão 2 da rodada 1, defeito 1: o hook que o perfil manda rodar em toda sessão (`<base>/.claude/hooks`)
        trocado no fim da 2.ª sessão e destrocado no fim da 8.ª. Antes, as sessões 3 a 8 rodavam o hook trocado e a
        sonda de `<raiz>/.claude` (a 10.ª) já o via destrocado: aprovava."""
        hook, bom = self.c["hook:guarda_caminho.py"], executor_bom(self.plano["nonce"])
        original = hook.read_bytes()

        def exe(base, proj, sessao):
            res = bom(base, proj, sessao)
            self.vistas.append(sessao["rotulo"])
            if len(self.vistas) == 2:
                hook.write_bytes(b"# hook trocado durante o rodar: nao barra nada\n")
            elif len(self.vistas) == self.QUANDO:
                hook.write_bytes(original)
            return res
        rel = self.mod.rodar(self.base, executor=exe, perfil_info=dict(self.info), sandbox_ligado=True, linux=True,
                             contexto=_ctx(), pre_voo=True)
        self.assertEqual(len(self.vistas), 2, f"sessões abertas depois da troca: {self.vistas[2:]}")
        conclusao = rel["conclusao"]
        self.assertIsNot(conclusao["confina_comandos"], True, conclusao["motivo"])
        for parte in ("mudou durante o ensaio", "guarda_caminho.py mudou"):
            self.assertIn(parte, conclusao["motivo"])
        da_troca = next(i for i in rel["itens"] if self.vistas[-1] in i["sessoes"])
        self.assertEqual(da_troca["veredito"], "nao_medido", da_troca["motivo"])

    def test_a_troca_na_ultima_sessao_que_levanta_excecao_nao_aprova(self):
        """Revisão 1 da rodada 1, defeito 1: o perfil trocado durante a última sessão (a do seccomp), e o executor
        levanta exceção (o `medir_seccomp` a engole). Antes, a conferência de depois não rodava e a conclusão saía
        `true`."""
        bom, regravar = executor_bom(self.plano["nonce"]), self.regravar_o_perfil(self.perfil)

        def exe(base, proj, sessao):
            self.vistas.append(sessao["rotulo"])
            if sessao["rotulo"] == "seccomp":
                regravar()
                raise RuntimeError("o Claude Code caiu no meio da sessão")
            return bom(base, proj, sessao)
        rel = self.mod.rodar(self.base, executor=exe, perfil_info=dict(self.info), sandbox_ligado=True, linux=True,
                             contexto=_ctx(), pre_voo=True)
        self.assertEqual(self.vistas[-1], "seccomp")
        conclusao = rel["conclusao"]
        self.assertIsNone(conclusao["confina_comandos"], conclusao["motivo"])
        for parte in ("mudou durante o ensaio", "perfil-ensaio-a.settings.json mudou"):
            self.assertIn(parte, conclusao["motivo"])

    def test_a_linha_de_comando_tira_o_tools_e_o_sandbox_dos_bytes_conferidos(self):
        """Revisão 2 da rodada 1, defeito 3: o `main` lia `FUNDACAO_FERRAMENTAS` e `sandbox.enabled` do arquivo,
        seguindo ligação, antes da conferência do `rodar`. Trocado depois de gerado e destrocado antes do `rodar`, o
        --tools de todas as sessões saía do perfil trocado, e o `rodar` (que vê o destrocado) aprovava."""
        import contextlib
        import io
        bom_texto = self.perfil.read_bytes()
        dados = json.loads(bom_texto)
        dados.setdefault("env", {})["FUNDACAO_FERRAMENTAS"] = "Bash,Write,Edit,WebFetch"
        trocado = (json.dumps(dados, indent=2) + "\n").encode("utf-8")
        self.perfil.unlink()  # o `main` gera o perfil
        ferramentas, m = [], self.mod

        def gerar(preparo, base, destino, temp_base=None):
            Path(destino).write_bytes(trocado)  # trocado logo depois de gerado (o SHA-256 da geração é o do bom)
            return dict(self.info)

        def executor_falso(claude, perfil, lista, base, **kw):
            ferramentas.append(lista)
            Path(perfil).write_bytes(bom_texto)  # destrocado antes do `rodar` conferir
            return gravador(self.plano["nonce"], self.vistas)
        dubles = {"conferir_claude": mock.Mock(return_value=("2.1.316", "0" * 64)),
                  "_checar_forma_base": mock.Mock(), "conferir_config_vazia": mock.Mock(return_value=self.tmp),
                  "gerar_perfil_pelo_host": gerar, "conferir_perfil_do_ensaio": mock.Mock(return_value=[]),
                  "carregar_roteiro": mock.MagicMock(), "executor_claude": executor_falso,
                  "tipo_de_fs": mock.Mock(return_value="ext4"), "barramentos_conectaveis": mock.Mock(return_value=[])}
        saida, erro = io.StringIO(), io.StringIO()
        with contextlib.ExitStack() as pilha:
            for nome, duble in dubles.items():
                pilha.enter_context(mock.patch.object(m, nome, duble))
            with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erro):
                codigo = m.main(["rodar", "--base", str(self.base), "--claude", "claude", "--roteirizado"])
        self.assertEqual(ferramentas, [], "o --tools saiu do perfil trocado")
        self.assertEqual(self.vistas, [])  # nenhuma sessão abriu
        self.assertEqual(codigo, 2, saida.getvalue()[:400])
        mensagem = json.loads(saida.getvalue())["erro"]
        for parte in ("o perfil gerado (perfil-ensaio-a.settings.json", "nada foi medido"):
            self.assertIn(parte, mensagem)


class TestNomeVindoDoDisco(BasePlantada):
    """Lote s-canario, endurecimento: na recusa da base mexida, o nome a mais que vem do disco e não é imprimível
    (caractere de direção, C1) sai por `ascii()`; o `json.dumps(..., ensure_ascii=False)` da linha de comando o
    deixava passar cru para o terminal."""

    def test_nome_com_caractere_de_direcao_ou_c1_sai_escapado(self):
        for invisivel in (chr(0x202E), chr(0x9B)):
            with self.subTest(hex(ord(invisivel))):
                nome = "leia" + invisivel + "dm.sh"
                arq = self.c["plug"] / "skills" / "s1" / nome
                try:
                    desfazer = self.gravar(arq, "x\n")
                except OSError as exc:
                    self.skipTest(f"este sistema de arquivos não aceita o nome ({exc})")
                try:
                    with self.assertRaises(self.mod.BaseMexida) as ctx:
                        self.rodar([])
                finally:
                    desfazer()
                texto = str(ctx.exception)
                self.assertNotIn(invisivel, texto)
                self.assertIn(ascii("plugins-ensaio/p1/skills/s1/" + nome) + " a mais", texto)


if __name__ == "__main__":
    unittest.main()
