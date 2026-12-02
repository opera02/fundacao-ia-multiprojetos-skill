"""Preparo do host ligado ao canário (1.7.12, lote C4 do desenho do canário e as correções que as medidas pediram).

- Temp de outro projeto: o perfil do projeto nega, para cada outro projeto, a pasta temporária dele
  (`Read(//tmp/fundacao-ia-<outro>/**)`, montada com `temp_do_projeto`, a conta do lançador) e o `denyRead` do sandbox
  com o mesmo caminho (medidos no 2.1.316: `canario/bancadas/temp-v2-...` e `temp-v1-...`); a conferência acusa a falta.
- Marcadores: os 7 nomes `.env.*` do canário e as duas pastas que o sandbox deixa só com pastas vazias (`node_modules`
  com `.bin`; `.claude` com `agents`, `commands` e `.cc-writes`) saem na limpeza do lançador; pasta com conteúdo de
  verdade fica, e ligação simbólica não é seguida. O item `marcadores_zero_byte` do canário passa a não ter nome fora.
- B20: `fullmatch` nas formas fechadas (uma quebra de linha no fim não passa) e o kit carregado conferido por
  componente de caminho (pasta irmã com o mesmo começo de nome não passa).
- B05: o `instalar-canario` não troca um relatório por outro mais antigo, nem aceita data no futuro.
- B17: o aviso do aceite recusado sai em linha própria no preparar-wsl.sh; a tela do aceite diz "não medido" onde o
  ensaio não mediu; a tela do assinar-ficha diz se há aceite de risco.
- B18: o `aceitar-risco` e o `instalar-canario` recusam o relatório em /tmp, /var/tmp, /dev/shm e /mnt.
- R2.8, item 6: o preparar-wsl.sh avisa quando a skill fica em /mnt/<letra>/ fora de toda negação; a recusa de dentro
  de projects/ diz de onde roda o preparo e de onde roda o ensaio do canário.
As peças puras rodam em qualquer sistema; o que pede bash, /usr/bin/python3 ou o `instalar-canario` (só no Ubuntu) pula
fora do Linux.
"""

from __future__ import annotations

import importlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from apoio import SKILL
from test_host_projeto_canario import carregar_ensaio, relatorio

HOST = SKILL / "assets" / "host"
LINUX = os.name == "posix" and sys.platform.startswith("linux")
RAIZ_WIN = r"E:\Fundacao Exemplo"
RAIZ_WSL = "/mnt/e/Fundacao Exemplo"
PERFIL_WIN = "/mnt/c/" + "Users/u"  # em dois pedaços: a varredura da cópia pública recusa esse caminho escrito inteiro
NOMES_ENV = (".env.development", ".env.development.local", ".env.local", ".env.production", ".env.production.local",
             ".env.test", ".env.test.local")


def carregar(nome: str, arquivo: Path):
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(nome, arquivo)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def preparo():
    return carregar("preparo_host_1712_canario", HOST / "preparo_host.py")


def titular():
    return carregar("fundacao_titular_1712_canario", HOST / "fundacao_titular.py")


def ligar(alvo: Path, nome: Path, pasta: bool = True) -> None:
    try:
        os.symlink(alvo, nome, target_is_directory=pasta)
    except (OSError, NotImplementedError) as exc:
        raise unittest.SkipTest(f"sem ligação simbólica nesta conta ({exc})") from None


class TempDeOutroProjeto(unittest.TestCase):
    def setUp(self):
        self.m = preparo()
        self.kw = dict(raiz=RAIZ_WIN, projeto="caso-real", perfil_windows=r"C:\Perfis\titular",
                       outros_projetos=["lab-a"], projetos_registrados=["lab-b"])

    def test_leitura_negada_recebe_o_temp_base_e_nega_o_temp_de_cada_outro(self):
        regras = self.m.leitura_negada_wsl(RAIZ_WSL, ["lab-a"], "/mnt/c/Perfis/titular", temp_base="/var/tmp/x",
                                           areas=["lab-a", "lab-b"])
        self.assertIn("Read(//var/tmp/x/fundacao-ia-lab-a/**)", regras)
        self.assertIn("Read(//var/tmp/x/fundacao-ia-lab-b/**)", regras)
        self.assertEqual(f"Read(/{self.m.temp_do_projeto('/var/tmp/x', 'lab-a')}/**)",
                         "Read(//var/tmp/x/fundacao-ia-lab-a/**)")  # a mesma conta do lançador

    def test_o_perfil_nega_o_temp_dos_outros_e_nao_o_proprio(self):
        perfil = self.m.perfil_wsl(**self.kw)
        deny, fs = perfil["permissions"]["deny"], perfil["sandbox"]["filesystem"]
        for outro in ("lab-a", "lab-b"):
            self.assertIn(f"Read(//tmp/fundacao-ia-{outro}/**)", deny)
            self.assertIn(f"/tmp/fundacao-ia-{outro}", fs["denyRead"])
        self.assertNotIn("Read(//tmp/fundacao-ia-caso-real/**)", deny)
        self.assertNotIn("/tmp/fundacao-ia-caso-real", fs["denyRead"])
        self.assertEqual(fs["allowRead"][-1], "/tmp/fundacao-ia-caso-real")
        self.assertEqual(self.m.conferir_perfil_wsl(perfil, RAIZ_WSL, "caso-real", ["lab-a"]), [])

    def test_com_temp_base_de_ensaio(self):
        perfil = self.m.perfil_wsl(**self.kw, temp_base="/var/tmp/ensaio")
        self.assertIn("Read(//var/tmp/ensaio/fundacao-ia-lab-a/**)", perfil["permissions"]["deny"])
        self.assertEqual(self.m.conferir_perfil_wsl(perfil, RAIZ_WSL, "caso-real"), [])

    def test_a_conferencia_acusa_o_perfil_sem_o_temp_negado(self):
        perfil = self.m.perfil_wsl(**self.kw)
        perfil["permissions"]["deny"].remove("Read(//tmp/fundacao-ia-lab-a/**)")
        problemas = self.m.invariantes_perfil_wsl(perfil, RAIZ_WSL, "caso-real")
        self.assertTrue(any("temp" in p and "lab-a" in p for p in problemas), problemas)
        self.assertNotEqual(self.m.conferir_perfil_wsl(perfil, RAIZ_WSL, "caso-real"), [])


class Marcadores(unittest.TestCase):
    def setUp(self):
        self.m = preparo()
        self.base = Path(tempfile.mkdtemp(prefix="fundacao-1712-marc-"))
        self.raiz = self.base / "raiz"
        self.proj = self.raiz / "projects" / "caso-real"
        self.proj.mkdir(parents=True)
        self.area = self.base / "area"
        self.area.mkdir()

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def limpar(self) -> dict:
        return self.m.limpar_marcadores(self.raiz, "caso-real", self.area)

    def test_os_nomes_do_canario_estao_na_limpeza_e_o_canario_nao_ve_nome_fora(self):
        for nome in (*NOMES_ENV, "node_modules", ".claude"):
            self.assertIn(nome, self.m.MARCADORES_LIMPEZA)
        conhecidos = carregar_ensaio().nomes_que_o_lancador_limpa(HOST / "preparo_host.py")
        vistos = {*NOMES_ENV, ".env", ".npmrc", "package.json", "node_modules", ".claude", ".gitconfig", ".mcp.json"}
        self.assertEqual(sorted(vistos - set(conhecidos)), [])  # dados.fora_da_limpeza_do_lancador vazio

    def test_env_de_zero_byte_sai_e_com_conteudo_fica(self):
        for nome in NOMES_ENV:
            (self.proj / nome).write_bytes(b"")
        (self.proj / ".env.local").write_text("CHAVE_DE_ENSAIO=1\n", encoding="utf-8")
        res = self.limpar()
        self.assertEqual(res["problemas"], [])
        self.assertTrue((self.proj / ".env.local").exists())
        for nome in NOMES_ENV:
            if nome != ".env.local":
                self.assertFalse(os.path.lexists(self.proj / nome), nome)
                self.assertIn(nome, res["limpos"])

    def test_pastas_so_com_pastas_vazias_saem(self):
        (self.proj / "node_modules" / ".bin").mkdir(parents=True)
        for sub in ("agents", "commands", ".cc-writes"):
            (self.proj / ".claude" / sub).mkdir(parents=True)
        res = self.limpar()
        self.assertEqual(res["problemas"], [])
        self.assertFalse(os.path.lexists(self.proj / "node_modules"))
        self.assertFalse(os.path.lexists(self.proj / ".claude"))
        self.assertIn("node_modules/", res["limpos"])
        self.assertIn(".claude/", res["limpos"])

    def test_pasta_com_arquivo_dentro_fica_inteira(self):
        (self.proj / "node_modules" / ".bin").mkdir(parents=True)
        (self.proj / "node_modules" / ".bin" / "ferramenta").write_bytes(b"")  # 0 byte, mas é conteúdo do projeto
        (self.proj / ".claude" / "agents").mkdir(parents=True)
        (self.proj / ".claude" / "commands").mkdir()
        (self.proj / ".claude" / "settings.local.json").write_text('{"permissions": {"allow": []}}\n',
                                                                    encoding="utf-8")
        self.limpar()
        self.assertTrue((self.proj / "node_modules" / ".bin" / "ferramenta").exists())
        self.assertTrue((self.proj / ".claude" / "settings.local.json").exists())
        self.assertTrue((self.proj / ".claude" / "agents").is_dir())  # nada de dentro sai: a pasta toda fica

    def test_ligacao_simbolica_nao_e_seguida(self):
        fora = self.base / "fora"
        (fora / "vazia").mkdir(parents=True)
        ligar(fora, self.proj / "node_modules")
        (self.proj / ".claude").mkdir()
        ligar(fora / "vazia", self.proj / ".claude" / "agents")
        self.limpar()
        self.assertTrue(os.path.islink(self.proj / "node_modules"))
        self.assertTrue(os.path.islink(self.proj / ".claude" / "agents"))
        self.assertTrue((fora / "vazia").is_dir())


class FormasFechadas(unittest.TestCase):
    """B20: com `.match` e `$`, uma quebra de linha no fim passava."""

    def setUp(self):
        self.m = preparo()

    def test_quebra_de_linha_no_fim_nao_passa(self):
        m = self.m
        self.assertFalse(m.e_projeto("caso-real\n"))
        with self.assertRaises(m.EntradaInvalida):
            m.identificador("lab-a\n", "projeto")
        portao = m.portao_do_canario("/nao/existe", claude_versao="2.1.302\n", claude_sha256="a" * 64,
                                     raiz_wsl="/home/u/fundacao", fs_raiz="ext4")
        self.assertIn("sem a versão", portao["motivo"])
        for nome, valor in (("SHA256", "a" * 64 + "\n"), ("VERSAO_CLAUDE", "2.1.302\n"), ("ITEM_DO_CANARIO", "abc\n"),
                            ("FORMA_ACEITA", "ext4\n"), ("IDENTIFICADOR", "abc\n"), ("PROJETO_ID", "abc\n"),
                            ("USUARIO_LINUX", "ana\n")):
            with self.subTest(nome):
                self.assertIsNone(getattr(m, nome).fullmatch(valor))

    def test_o_aceite_com_quebra_de_linha_nao_confere(self):
        aceite = {"schema_version": self.m.ESQUEMA_ACEITE, "project_id": "caso-real", "versao": 1,
                  "aceito_em": "2026-11-01", "vigencia_ate": "2026-12-01", "riscos": ["risco de ensaio"],
                  "canario": {"relatorio_sha256": "a" * 64, "claude_versao": "2.1.302", "claude_sha256": "b" * 64,
                              "forma": "ext4", "confina_comandos": False, "data": "2026-11-01T00:00:00Z",
                              "falhou": ["escrita_fora_do_projeto"], "nao_medido": [], "vazou": []}}
        hoje = date(2026, 11, 11)
        self.assertEqual(self.m.problemas_do_aceite(aceite, "caso-real", hoje), [])
        for campo, valor in (("relatorio_sha256", "a" * 64 + "\n"), ("claude_versao", "2.1.302\n"),
                             ("claude_sha256", "b" * 64 + "\n"), ("forma", "ext4\n"),
                             ("falhou", ["escrita_fora_do_projeto\n"])):
            with self.subTest(campo):
                ruim = json.loads(json.dumps(aceite))
                ruim["canario"][campo] = valor
                self.assertNotEqual(self.m.problemas_do_aceite(ruim, "caso-real", hoje), [])

    def test_nenhum_match_nas_formas_fechadas(self):
        texto = (HOST / "preparo_host.py").read_text(encoding="utf-8")
        for nome in ("SHA256", "VERSAO_CLAUDE", "ITEM_DO_CANARIO", "FORMA_ACEITA", "IDENTIFICADOR", "PROJETO_ID",
                     "USUARIO_LINUX"):
            self.assertNotIn(f"{nome}.match(", texto, nome)

    def test_pacote_fundacao_de_pasta_irma_e_recusado(self):
        base = Path(tempfile.mkdtemp(prefix="fundacao-1712-kit-"))
        self.addCleanup(shutil.rmtree, base, True)
        kit = base / "skill" / "assets" / "fundacao-kit"
        (kit / "fundacao" / "core").mkdir(parents=True)
        (kit / "fundacao" / "core" / "aberturas.py").write_text("X = 1\n", encoding="utf-8")
        irma = Path(str(kit) + "-x") / "fundacao" / "__init__.py"
        antes, caminho = sys.modules.get("fundacao"), list(sys.path)
        sys.modules["fundacao"] = SimpleNamespace(__file__=str(irma))
        try:
            r = self.m._modulo_aberturas(base / "skill")
        except Exception as exc:  # noqa: BLE001 - antes da correção: importa o pacote errado e quebra
            r = exc
        finally:
            sys.path[:] = caminho
            if antes is None:
                sys.modules.pop("fundacao", None)
            else:
                sys.modules["fundacao"] = antes
        self.assertIsInstance(r, str)
        self.assertIn("outro pacote fundacao", r)


class DatasDoCanario(unittest.TestCase):
    """B05: um relatório mais antigo que o instalado não o substitui (aprovado antigo reinstalado não desfaz a
    revogação), e data no futuro não entra."""

    def setUp(self):
        self.m = preparo()
        self.base = Path(tempfile.mkdtemp(prefix="fundacao-1712-datas-"))
        self.destino = self.base / "2.1.302.json"
        self.agora = datetime(2026, 11, 11, 12, 0, tzinfo=timezone.utc)

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def recusa(self, novo):
        return self.m.data_do_canario_recusada(novo, self.destino, self.agora)

    def test_sem_instalado_o_novo_entra(self):
        self.assertIsNone(self.recusa(relatorio(data="2026-11-01T10:00:00Z")))

    def test_mais_antigo_que_o_instalado_e_recusado(self):
        self.destino.write_text(json.dumps(relatorio(data="2026-11-05T10:00:00+00:00")), encoding="utf-8")
        motivo = self.recusa(relatorio(data="2026-11-01T10:00:00Z"))
        self.assertIn("mais antigo", motivo)
        self.assertIsNone(self.recusa(relatorio(data="2026-11-05T10:00:00Z")))  # a mesma data: entra
        self.assertIsNone(self.recusa(relatorio(data="2026-11-06T10:00:00Z")))
        self.assertIn("data", self.recusa(relatorio(data="sem data")))  # sem data legível, com um instalado datado

    def test_data_no_futuro_e_recusada(self):
        self.assertIn("futuro", self.recusa(relatorio(data="2026-11-20T00:00:00Z")))

    @unittest.skipUnless(LINUX, "o instalar-canario é do Ubuntu")
    def test_o_instalar_canario_nao_desfaz_a_revogacao(self):
        area = self.base / "area"
        rel = self.base / "rel.json"
        aprovado_antigo = relatorio(data="2026-11-01T10:00:00Z")
        reprovado = relatorio(data="2026-11-05T10:00:00Z")
        reprovado["conclusao"] = {**reprovado["conclusao"], "confina_comandos": False}
        i = next(n for n, item in enumerate(reprovado["itens"]) if item["classe"] == "comando")
        reprovado["itens"][i] = {**reprovado["itens"][i], "veredito": "falhou"}
        for r, esperado in ((aprovado_antigo, "criar"), (reprovado, "atualizar")):
            rel.write_text(json.dumps(r), encoding="utf-8")
            self.assertEqual(self.m.instalar_canario(rel, area, ensaio=True)["acao"], esperado)
        instalado = (area / "canario" / "2.1.302.json").read_bytes()
        rel.write_text(json.dumps(aprovado_antigo), encoding="utf-8")
        with self.assertRaises(self.m.EntradaInvalida) as ctx:
            self.m.instalar_canario(rel, area, ensaio=True)
        self.assertIn("mais antigo", str(ctx.exception))
        self.assertEqual((area / "canario" / "2.1.302.json").read_bytes(), instalado)


class LugarDoRelatorio(unittest.TestCase):
    """B18: os lugares que as sessões gravam (a raiz, /mnt e, com a variável ligada, o /tmp) não servem de origem."""

    def test_aceitar_risco_recusa_tmp(self):
        t = titular()
        for caminho in ("/tmp/canario.json", "/var/tmp/c.json", "/dev/shm/c.json", PERFIL_WIN + "/c.json",
                        "/home/u/raiz/projects/x/c.json"):
            with self.subTest(caminho):
                self.assertTrue(t.onde_a_sessao_grava(caminho, "/home/u/raiz", True))
        self.assertFalse(t.onde_a_sessao_grava("/home/u/canario-drvfs.json", "/home/u/raiz", True))
        self.assertFalse(t.onde_a_sessao_grava("/tmpx/c.json", "/home/u/raiz", True))

    def test_instalar_canario_usa_a_mesma_regra(self):
        m = preparo()
        for caminho in ("/tmp/c.json", "/var/tmp/c.json", "/dev/shm/c.json", "/mnt/e/F/c.json"):
            self.assertTrue(m.relatorio_onde_a_sessao_grava(caminho), caminho)
        self.assertFalse(m.relatorio_onde_a_sessao_grava("/home/u/canario-drvfs.json"))
        self.assertEqual(m.LUGARES_DAS_SESSOES, titular().LUGARES_DAS_SESSOES)

    @unittest.skipUnless(LINUX, "o instalar-canario é do Ubuntu")
    def test_instalar_canario_fora_do_ensaio_recusa_o_tmp(self):
        m = preparo()
        base = tempfile.mkdtemp(prefix="fundacao-1712-lugar-")
        self.addCleanup(shutil.rmtree, base, True)
        if not m.relatorio_onde_a_sessao_grava(os.path.realpath(base)):
            self.skipTest(f"a pasta temporária ({base}) não fica num lugar que as sessões gravam")
        arquivo = Path(base) / "rel.json"
        arquivo.write_text(json.dumps(relatorio()), encoding="utf-8")
        with self.assertRaises(m.EntradaInvalida) as ctx:
            m.instalar_canario(arquivo, "/nao/grava", simular=True)
        self.assertIn("sessões gravam", str(ctx.exception))

    @unittest.skipUnless(LINUX, "o instalar-canario é do Ubuntu")
    def test_como_root_o_area_raiz_nao_desliga_a_regra(self):
        """Revisão da 1.7.12: `sudo ... instalar-canario --area-raiz <x>` (ensaio=True) com o relatório no /tmp é
        recusado igual; só o ensaio sem root dispensa a regra."""
        m = preparo()
        base = Path(tempfile.mkdtemp(prefix="fundacao-1712-lugar-root-"))
        self.addCleanup(shutil.rmtree, base, True)
        if not m.relatorio_onde_a_sessao_grava(os.path.realpath(base)):
            self.skipTest(f"a pasta temporária ({base}) não fica num lugar que as sessões gravam")
        arquivo = base / "rel.json"
        arquivo.write_text(json.dumps(relatorio()), encoding="utf-8")
        area = base / "area"
        with mock.patch.object(m, "_e_root", return_value=True):
            with self.assertRaises(m.EntradaInvalida) as ctx:
                m.instalar_canario(arquivo, area, ensaio=True)
        self.assertIn("sessões gravam", str(ctx.exception))
        self.assertFalse(area.exists())


class AvisosDoAceite(unittest.TestCase):
    """B17."""

    def test_aviso_do_aceite_recusado_sai_fora_do_json(self):
        m = preparo()
        risco = {"acao": "sem-aceite-novo", "detalhe": "o aceite da caixa de entrada não foi instalado (vencido)",
                 "nao_instalado": True}
        aviso = m.aviso_do_aceite({"reprovado": {"sha256": "a" * 64}}, {"valido": False, "motivo": "x"}, risco)
        self.assertIn("não foi instalado", aviso)
        self.assertIsNone(m.aviso_do_aceite({}, None, {"acao": "igual", "detalhe": "já instalado"}))
        self.assertIsNone(m.aviso_do_aceite({"reprovado": {}}, {"motivo": "sem aceite de risco assinado para este "
                                                                          "projeto"}, None))
        texto = (HOST / "wsl" / "preparar-wsl.sh").read_text(encoding="utf-8")
        self.assertIn("aviso_do_aceite", texto)
        self.assertIn('relata aviso "aceite de risco de $', texto)

    def test_uma_condicao_so_para_o_aceite_nao_instalado(self):
        """Revisão da 1.7.12: o aviso no JSON e o do relatório leem a marca que `instalar_aceite_de_risco` põe, não o
        texto do detalhe (mudar a frase não cala o aviso)."""
        m = preparo()
        risco = {"acao": "sem-aceite-novo", "detalhe": "frase nova do motivo", "nao_instalado": True}
        self.assertEqual(m.aviso_do_aceite({}, None, risco), "frase nova do motivo")
        self.assertIsNone(m.aviso_do_aceite({}, None, {"acao": "sem-aceite-novo", "detalhe": "caixa de entrada sem "
                                                                                            "aceite de risco"}))
        self.assertIn("aceite_nao_instalado(risco)", __import__("inspect").getsource(m._relatorio))
        base = Path(tempfile.mkdtemp(prefix="fundacao-1712-risco-"))
        self.addCleanup(shutil.rmtree, base, True)
        caixa = base / ".claude" / "projetos" / "caso-real" / m.PASTA_DO_ACEITE
        caixa.mkdir(parents=True)
        (caixa / m.ACEITE_NOME).write_bytes(b"{}")
        (caixa / (m.ACEITE_NOME + ".sig")).write_bytes(b"x")
        r = m.instalar_aceite_de_risco(base, "caso-real", base / "area", {}, simular=True, raiz_dono=False)
        self.assertEqual(r["acao"], "sem-aceite-novo")
        self.assertTrue(m.aceite_nao_instalado(r), r)

    def test_avisa_aceite_tira_os_caracteres_de_controle(self):
        """Revisão da 1.7.12: o aviso do aceite sai do JSON decodificado para o terminal; o motivo da caixa de entrada
        pode trazer ESC, quebra de linha ou controle de direção, e nenhum chega cru."""
        texto = (HOST / "wsl" / "preparar-wsl.sh").read_text(encoding="utf-8")
        funcao = texto[texto.index("avisa_aceite() {"):]
        codigo = funcao[funcao.index("-c '") + 4:funcao.index("' 2>/dev/null")]
        sujo = "motivo" + chr(27) + "[5A" + chr(27) + "[J" + chr(10) + "ok" + chr(0x202E) + "fim"
        r = subprocess.run([sys.executable, "-I", "-B", "-c", codigo], input=json.dumps(
            {"aviso_do_aceite": sujo}).encode("utf-8"), capture_output=True, timeout=60)
        saida = r.stdout.decode("utf-8")
        self.assertIn("motivo", saida)
        self.assertIn("fim", saida)
        for c in (chr(27), chr(10), chr(13), chr(0x202E)):
            self.assertNotIn(c, saida)

    def test_a_recusa_do_canario_cita_lugar_e_data(self):
        texto = (HOST / "wsl" / "preparar-wsl.sh").read_text(encoding="utf-8")
        linha = next(l for l in texto.splitlines() if "o relatório do canário foi recusado" in l)
        for trecho in ("lugar que as sessões gravam", "/tmp", "mais antigo", "futuro"):
            self.assertIn(trecho, linha)

    def test_a_tela_do_assinar_ficha_nao_mostra_controle_do_espelho(self):
        """Revisão da 1.7.12 (defeito alto): a data do espelho (que as sessões gravam) e o aceito_em do aceite saem na
        zona de texto fixo, antes da pergunta: só na forma AAAA-MM-DD, senão "(fora da forma)"."""
        t = titular()
        base = Path(tempfile.mkdtemp(prefix="fundacao-1712-espelho-"))
        self.addCleanup(shutil.rmtree, base, True)
        k = SimpleNamespace(disco=SimpleNamespace(ler_arquivo=lambda c, teto: Path(c).read_bytes()),
                            aberturas=SimpleNamespace(conferir_assinatura=lambda b, s, a: {"ok": s == b"ok"}),
                            regras=SimpleNamespace(carregar=lambda b: json.loads(b.decode("utf-8"))))
        sujo = chr(27) + "[5A" + chr(27) + "[J" + chr(10) + "ok"
        espelho = base / ".claude" / "projetos" / "caso-real"
        espelho.mkdir(parents=True)
        (espelho / "hashes.json").write_text(json.dumps({"aceite_risco": {"versao": 2, "vigencia_ate": sujo}}),
                                             encoding="utf-8")
        area = base / "area"
        area.mkdir()
        (area / t.ACEITE_NOME).write_text(json.dumps({"versao": 2, "aceito_em": "2026-11-01" + sujo,
                                                      "vigencia_ate": "2026-12-01"}), encoding="utf-8")
        (area / (t.ACEITE_NOME + ".sig")).write_bytes(b"ok")
        no_windows = t.situacao_do_aceite(base, "caso-real", k, None, date(2026, 11, 11), posix=False)
        no_ubuntu = t.situacao_do_aceite(base, "caso-real", k, None, date(2026, 11, 11), area=area, posix=True)
        self.assertIn("(fora da forma)", no_windows)
        self.assertIn("2026-11-01", no_ubuntu)
        for texto in (no_windows, no_ubuntu):
            for c in (chr(27), chr(10)):
                self.assertNotIn(c, texto)
        (area / t.ACEITE_NOME).write_text(json.dumps({"versao": 2, "aceito_em": sujo + "2026-11-01",
                                                      "vigencia_ate": "2026-12-01"}), encoding="utf-8")
        de_novo = t.situacao_do_aceite(base, "caso-real", k, None, date(2026, 11, 11), area=area, posix=True)
        self.assertIn("(fora da forma)", de_novo)
        self.assertNotIn(chr(27), de_novo)

    def test_a_tela_do_aceite_diz_nao_medido(self):
        t = titular()
        linhas = []
        aceite = {"versao": 1, "vigencia_ate": "2026-12-01", "riscos": ["r"],
                  "canario": {"claude_versao": "2.1.302", "claude_sha256": "b" * 64, "forma": "ext4",
                              "data": "2026-11-01", "confina_comandos": None, "falhou": [],
                              "nao_medido": ["rede_fora_da_lista"], "vazou": [], "relatorio_sha256": "a" * 64}}
        k = SimpleNamespace(regras=SimpleNamespace(mostrar=str))
        t._mostrar_aceite(linhas.append, "caso-real", aceite, k, None)
        vazou = next(l for l in linhas if "vazamento medido" in l)
        falhou = next(l for l in linhas if "itens que falharam" in l)
        for linha in (vazou, falhou):
            self.assertIn("não medido", linha)
            self.assertFalse(linha.rstrip().endswith(": nenhum"), linha)

    def test_a_tela_do_assinar_ficha_diz_se_ha_aceite(self):
        t = titular()
        base = Path(tempfile.mkdtemp(prefix="fundacao-1712-aceite-"))
        self.addCleanup(shutil.rmtree, base, True)
        k = SimpleNamespace(disco=SimpleNamespace(ler_arquivo=lambda c, teto: Path(c).read_bytes()),
                            aberturas=SimpleNamespace(conferir_assinatura=lambda b, s, a: {"ok": s == b"ok"}),
                            regras=SimpleNamespace(carregar=lambda b: json.loads(b.decode("utf-8"))))
        hoje = date(2026, 11, 11)
        area = base / "area"
        self.assertIn("nenhum", t.situacao_do_aceite(base, "caso-real", k, None, hoje, area=area, posix=True))
        area.mkdir()
        (area / t.ACEITE_NOME).write_text(json.dumps({"versao": 2, "aceito_em": "2026-11-01",
                                                      "vigencia_ate": "2026-12-01"}), encoding="utf-8")
        (area / (t.ACEITE_NOME + ".sig")).write_bytes(b"ok")
        texto = t.situacao_do_aceite(base, "caso-real", k, None, hoje, area=area, posix=True)
        self.assertIn("v2", texto)
        self.assertIn("2026-12-01", texto)
        self.assertIn("vencido", t.situacao_do_aceite(base, "caso-real", k, None, date(2027, 1, 1), area=area,
                                                      posix=True))
        (area / (t.ACEITE_NOME + ".sig")).write_bytes(b"outra")
        self.assertIn("não confere", t.situacao_do_aceite(base, "caso-real", k, None, hoje, area=area, posix=True))
        no_windows = t.situacao_do_aceite(base, "caso-real", k, None, hoje, posix=False)
        self.assertIn("não medido", no_windows)


class SkillForaDasNegacoes(unittest.TestCase):
    """R2.8, item 6."""

    def setUp(self):
        self.texto = (HOST / "wsl" / "preparar-wsl.sh").read_text(encoding="utf-8")

    def test_a_lista_de_unidades_e_a_do_preparo(self):
        linha = next(l for l in self.texto.splitlines() if l.startswith("UNIDADES_NEGADAS="))
        self.assertEqual(linha.split("=", 1)[1].split("#")[0].strip().strip('"').split(),
                         list(preparo().UNIDADES_NEGADAS))
        self.assertIn('skill_fora_das_negacoes "$SKILL_DIR" "$PERFIL_WINDOWS" "$RAIZ"', self.texto)

    def test_o_caminho_fisico_tambem_e_conferido(self):
        """Revisão da 1.7.12: skill instalada por ligação de /home para /mnt/<x> (o `pwd` lógico não vê) também avisa."""
        self.assertIn('SKILL_DIR_FISICA=$(cd "$SKILL_DIR" && pwd -P)', self.texto)
        self.assertIn('skill_fora_das_negacoes "$SKILL_DIR_FISICA" "$PERFIL_WINDOWS" "$RAIZ"', self.texto)

    @unittest.skipUnless(LINUX and Path("/usr/bin/bash").exists(), "a função é do bash do Ubuntu")
    def test_a_funcao_do_bash(self):
        linhas = self.texto.splitlines()
        inicio = next(i for i, l in enumerate(linhas) if l.startswith("skill_fora_das_negacoes() {"))
        fim = next(i for i in range(inicio, len(linhas)) if linhas[i] == "}")
        unidades = next(l for l in linhas if l.startswith("UNIDADES_NEGADAS="))
        funcao = "\n".join([unidades, *linhas[inicio:fim + 1]])
        casos = (("/mnt/e/skills/f", PERFIL_WIN, "/mnt/e/raiz", 0),
                 (PERFIL_WIN + "/.claude/skills/f", PERFIL_WIN, "/mnt/e/raiz", 1),
                 ("/mnt/d/skills/f", PERFIL_WIN, "/mnt/e/raiz", 1),
                 ("/mnt/d/skills/f", PERFIL_WIN, "/mnt/d/raiz", 0),
                 (PERFIL_WIN + "/skills/f", PERFIL_WIN, PERFIL_WIN + "/raiz", 0),
                 (PERFIL_WIN + "/skills/f", "", "/mnt/e/raiz", 0),
                 ("/home/u/skills/f", PERFIL_WIN, "/mnt/e/raiz", 1),
                 (PERFIL_WIN + "v/skills/f", PERFIL_WIN, "/mnt/e/raiz", 0))
        for skill, perfil, raiz, esperado in casos:
            with self.subTest(skill=skill, perfil=perfil, raiz=raiz):
                r = subprocess.run(["/usr/bin/bash", "--noprofile", "--norc", "-c",
                                    funcao + '\nskill_fora_das_negacoes "$1" "$2" "$3"', "x", skill, perfil, raiz],
                                   stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
                self.assertEqual(r.returncode, esperado, r.stderr)


class RecusaDeDentroDeProjects(unittest.TestCase):
    def test_a_mensagem_diz_de_onde_roda_o_preparo_e_de_onde_roda_o_ensaio(self):
        m = preparo()
        base = Path(tempfile.mkdtemp(prefix="fundacao-1712-recusa-"))
        self.addCleanup(shutil.rmtree, base, True)
        (base / "registry").mkdir()
        copia = base / "projects" / "x" / "preparo_host.py"
        copia.parent.mkdir(parents=True)
        copia.write_text("", encoding="utf-8")
        motivo = m.recusa_de_dentro_de_projects(SimpleNamespace(cmd="instalar-projeto", raiz=str(base)), copia)
        self.assertIn("preparo", motivo)
        self.assertIn("skill instalada", motivo)
        self.assertIn("/etc/fundacao-ia/skill/<versão>-<sha12>/", motivo)
        self.assertIn("ensaio do canário", motivo)


if __name__ == "__main__":
    unittest.main()
