"""`assets/host/windows/preparar-maquina.ps1`: chave do titular, âncora das decisões assinadas, hooks e perfis.

Na implantação real de 2026-10-20 a âncora `allowed_signers` levou cinco voltas: `(OI)(CI)` aplicado ao arquivo o
deixou ilegível; depois do `/reset`, o dono era o próprio usuário, que tem `WRITE_DAC` implícito e trocaria as
permissões sem UAC (a sondagem antiga, só de escrita, dizia "protegida"); só com o dono Administradores (`takeown
/A`) ela ficou protegida. Hooks e perfis foram copiados à mão.

Estes testes rodam o script num PowerShell de verdade, em pastas descartáveis, com chaves de ensaio (`-N` só aqui,
no teste: o script nunca recebe nem repassa senha). O que exige administrador não é simulado como real: roda-se a
simulação (`-Simular`/`-WhatIf`), o modo `-SemUAC` (a âncora fica pendente, código 3) e as peças que não exigem
administrador (sondagem sem alterar nada, ACL sem a troca de dono, recusa da etapa elevada sem administrador).

Desde a 1.7.7 o script confere o python.exe antes de rodá-lo (auditoria Codex Security da 1.7.6, #3): o Python que
roda estes testes, passado em -Python, tem de ser o do instalador oficial (python.org), assinado pela Python Software
Foundation. O python.exe falso dos testes é compilado aqui, sem assinatura, e deixa uma marca se chegar a rodar.
"""

from __future__ import annotations

import base64
import ctypes
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path

from apoio import ENV, SKILL, criar_ligacao_dir

PS1 = SKILL / "assets" / "host" / "windows" / "preparar-maquina.ps1"
POWERSHELL = shutil.which("powershell.exe") if os.name == "nt" else None
SSH_KEYGEN = (str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "OpenSSH" / "ssh-keygen.exe")
              if os.name == "nt" else None)
TEM_SSH = bool(SSH_KEYGEN and Path(SSH_KEYGEN).is_file())
ELEVADO = bool(os.name == "nt" and ctypes.windll.shell32.IsUserAnAdmin())
SENHA_DE_ENSAIO = "ensaio-nao-e-credencial-123"


def gerar_chave(destino: Path, senha: str) -> str:
    """Chave descartável do teste; devolve a linha pública."""
    subprocess.run([SSH_KEYGEN, "-q", "-t", "ed25519", "-N", senha, "-C", "ensaio-decisoes", "-f", str(destino)],
                   check=True, capture_output=True, timeout=60)
    return Path(str(destino) + ".pub").read_text(encoding="ascii").strip()


def impressao(linha_publica: str) -> str:
    blob = base64.b64decode(linha_publica.split()[1])
    return "SHA256:" + base64.b64encode(hashlib.sha256(blob).digest()).decode().rstrip("=")


def sha(caminho: Path) -> str:
    return hashlib.sha256(Path(caminho).read_bytes()).hexdigest()


def fotografia(*pastas: Path) -> dict:
    """Arquivos e hashes sob as pastas (para provar que nada mudou)."""
    out = {}
    for pasta in pastas:
        if pasta.exists():
            for p in sorted(pasta.rglob("*")):
                out[str(p)] = sha(p) if p.is_file() else "<pasta>"
    return out


def linhas_da_reproducao(publica: str, outra: str) -> dict:
    """As âncoras da reprodução do R2-ANCORA-1 (seguranca/r2/fatia-ancora.md, casos A, B e E, e A só com o NBSP): a
    linha plantada traz a chave do titular separada por NBSP (U+00A0), onde o preparo antigo a lia, e a outra chave
    onde o OpenSSH a lê; o RS (U+001E) e o VT (U+000B) a quebravam em duas para o kit antigo (splitlines)."""
    nbsp, rs, vt = chr(0xA0), chr(0x1E), chr(0x0B)
    ns = 'namespaces="fundacao-decisao,fundacao-abertura,fundacao-copia"'
    tit, atk = publica.split()[1], outra.split()[1]
    boa = f"titular {ns} {publica}"
    a = f"titular{nbsp}ssh-ed25519{nbsp}{tit}{nbsp},titular {ns} ssh-ed25519 {atk} {rs}titular ssh-ed25519 {atk}"
    so_nbsp = f"titular{nbsp}ssh-ed25519{nbsp}{tit}{nbsp},titular {ns} ssh-ed25519 {atk}"
    e = f"revisor{vt},titular {ns} ssh-ed25519 {atk}"
    return {"A": [boa, a], "B": [a], "E": [boa, e], "A-so-NBSP": [boa, so_nbsp]}


def pode_criar_link() -> bool:
    """A conta cria link simbólico de arquivo? Sem o modo de desenvolvedor (ou administrador), o Windows recusa."""
    if os.name != "nt":
        return False
    pasta = Path(tempfile.mkdtemp(prefix="preparar-maquina-teste-link-"))
    try:
        (pasta / "alvo").write_bytes(b"x")
        os.symlink(pasta / "alvo", pasta / "link")
        return True
    except OSError:
        return False
    finally:
        shutil.rmtree(pasta, ignore_errors=True)


PODE_CRIAR_LINK = pode_criar_link()


class ScriptSemEscondidoCru(unittest.TestCase):
    def test_script_sem_caractere_escondido_cru(self):
        """Revisão s-ancora r1-2, defeito 3: um NBSP (U+00A0) cru entrou num comentário do preparo (a armadilha do Edit
        da leva A). Fora o BOM do começo, o .ps1 não tem caractere de controle, de formatação nem espaço que não seja o
        comum: o que precisa aparecer se escreve como \\uXXXX ou [char]."""
        texto = PS1.read_text(encoding="utf-8")
        achados = [(texto.count("\n", 0, i) + 1, f"U+{ord(c):04X}") for i, c in enumerate(texto)
                   if c not in "\n " and not (i == 0 and c == chr(0xFEFF))
                   and unicodedata.category(c) in ("Cc", "Cf", "Zs", "Zl", "Zp")]
        self.assertEqual(achados, [])


@unittest.skipUnless(POWERSHELL and TEM_SSH, "PowerShell do Windows ou OpenSSH do sistema indisponível")
class _Base(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="preparar-maquina-teste-")).resolve()  # nome longo (TEMP curto no GitHub)
        self.raiz = self.base / "Fundacao Teste"
        for pasta in ("registry", "projects/caso-real", "projects/lab-a"):
            (self.raiz / pasta).mkdir(parents=True)
        self.chave = self.base / "ssh" / "fundacao_titular"
        self.chave.parent.mkdir()
        self.ancora = self.base / "ProgramData" / "FundacaoIA" / "confianca" / "allowed_signers"
        # 1.7.10 (I11): a cópia protegida da ferramenta do titular também vai para a pasta de ensaio, nunca para a
        # C:\ProgramData real (como a âncora).
        self.ferramentas = self.base / "ProgramData" / "FundacaoIA" / "ferramentas"
        self.n = 0
        # 1.7.10: o script copia os 7 hooks dos perfis; os 4 novos são do pacote HOOKS do lote 2 e, até a integração,
        # entram na cópia de ensaio da skill como substitutos (os 3 de antes são os da skill, byte a byte).
        from test_host_projeto_apoio import skill_de_ensaio
        self.ps1 = skill_de_ensaio(self.base) / "assets" / "host" / "windows" / "preparar-maquina.ps1"

    def tearDown(self):
        subprocess.run(["icacls", str(self.base), "/reset", "/T", "/C", "/Q"], capture_output=True, timeout=120)
        shutil.rmtree(self.base, ignore_errors=True)

    def rodar(self, *args, relatorio: bool = True, python: str | Path | None = sys.executable, copias=None):
        """`copias`: o que vai sobre as cópias de segurança. Sem -Backups nem -SemBackups, o script recusa antes de
        gravar (revisão da terceira rodada da integração, defeito 1, o portão da I21 b no preparar-maquina.ps1): por
        padrão, -SemBackups quando o teste não passa -Backups (o que os testes de antes testavam: nada das cópias);
        `()` não passa nenhum dos dois."""
        if copias is None:
            copias = () if "-Backups" in map(str, args) else ("-SemBackups",)
        self.n += 1
        rel = self.base / f"relatorio-{self.n}.json"
        cmd = [POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(self.ps1),
               "-Raiz", str(self.raiz), "-Titular", "titular", "-Chave", str(self.chave), "-Ancora", str(self.ancora),
               "-Ferramentas", str(self.ferramentas), *(["-Python", str(python)] if python else []),
               *map(str, copias), *map(str, args)]
        if relatorio:
            cmd += ["-Relatorio", str(rel)]
        p = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", env=ENV,
                           timeout=300)
        dados = json.loads(rel.read_text(encoding="utf-8")) if rel.is_file() else None
        return p, dados

    def item(self, relatorio: dict, ident: str) -> dict:
        return next(i for i in relatorio["itens"] if i["id"] == ident)

    def ps(self, codigo: str, env: dict | None = None):
        """Funções do script (carregado com ponto, sem rodar o principal) num PowerShell novo."""
        arq = self.base / f"trecho-{self.n}.ps1"
        self.n += 1
        prelude = "try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }"  # saída em UTF-8
        arq.write_text(prelude + chr(10) + f". '{PS1}'" + chr(10) + codigo + chr(10), encoding="utf-8-sig")
        p = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
                            str(arq)], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
                           env=env)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return json.loads(p.stdout.strip().splitlines()[-1])

    def python_falso(self) -> Path:
        """python.exe sem assinatura que, se rodar, grava `executado.txt` ao lado (prova de que foi executado)."""
        exe = self.base / "falso" / "python.exe"
        exe.parent.mkdir(exist_ok=True)
        fonte = ('public static class Programa { public static int Main(string[] a) { System.IO.File.WriteAllText('
                 'System.IO.Path.Combine(System.AppDomain.CurrentDomain.BaseDirectory, "executado.txt"), '
                 'string.Join(" ", a)); return 0; } }')
        self.ps(f"Add-Type -TypeDefinition '{fonte}' -OutputAssembly '{exe}' -OutputType ConsoleApplication\n"
                "@{ ok = $true } | ConvertTo-Json -Compress")
        self.assertTrue(exe.is_file())
        return exe


@unittest.skipIf(ELEVADO, "o script recusa rodar elevado (código 2), por desenho: este ensaio exige a conta comum")
class Simulacao(_Base):
    def test_simulacao_mostra_o_plano_e_nao_grava_nada(self):
        antes = fotografia(self.raiz, self.chave.parent, self.base / "ProgramData")
        p, rel = self.rodar("-Simular", "-Projeto", "caso-real")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(fotografia(self.raiz, self.chave.parent, self.base / "ProgramData"), antes)
        self.assertTrue(rel["simulacao"])
        self.assertFalse(rel["nada_a_fazer"])
        acoes = {i["id"]: i["acao"] for i in rel["itens"]}
        self.assertEqual(acoes["chave"], "criar")
        self.assertEqual(acoes["ancora"], "criar")
        for ident in ("hook:guarda_caminho.py", "hook:guarda_identidade.py", "settings.json",
                      "settings.local.json"):  # 1.7.10: o settings.wsl.json único saiu (cada projeto tem o seu)
            self.assertEqual(acoes[ident], "criar", ident)
        self.assertNotIn("settings.wsl.json", acoes)
        ancora = self.item(rel, "ancora")
        self.assertTrue(ancora["exige_admin"])
        self.assertIn("confirmação", ancora["detalhe"])  # acento certo: o .ps1 é lido como UTF-8 (BOM)
        self.assertFalse(self.item(rel, "chave")["exige_admin"])

    def test_whatif_equivale_a_simulacao(self):
        antes = fotografia(self.raiz, self.chave.parent, self.base / "ProgramData")
        p, rel = self.rodar("-WhatIf")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertTrue(rel["simulacao"])
        self.assertEqual(fotografia(self.raiz, self.chave.parent, self.base / "ProgramData"), antes)

    def test_raiz_que_nao_e_fundacao_e_recusada(self):
        outra = self.base / "qualquer"
        outra.mkdir()
        p = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
                            str(PS1), "-Raiz", str(outra), "-Titular", "titular", "-Simular"], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", env=ENV, timeout=300)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertFalse((outra / ".claude").exists())


@unittest.skipIf(ELEVADO, "o script recusa rodar elevado (código 2), por desenho: este ensaio exige a conta comum")
class SemUac(_Base):
    """Modo real sem o UAC: tudo o que não exige administrador é feito; a âncora fica pendente (código 3)."""

    def setUp(self):
        super().setUp()
        self.publica = gerar_chave(self.chave, SENHA_DE_ENSAIO)

    def test_instala_hooks_e_perfis_e_deixa_a_ancora_pendente(self):
        (self.base / "Backups").mkdir()  # 1.7.10: as pastas informadas são conferidas antes de gravar
        p, rel = self.rodar("-SemUAC", "-Projeto", "caso-real", "-Backups", str(self.base / "Backups"))
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertEqual(rel["python_conferencia"]["versao"], "3.12.10")
        self.assertEqual(rel["python_conferencia"]["certificado_thumbprint"],
                         "DE01DAAE82D04F466A576E178F6B07A839238953")
        claude = self.raiz / ".claude"
        for nome in ("guarda_caminho.py", "guarda_identidade.py", "sinais_sessao.py", "regras_codigo.py",
                     "modo_sem_perguntas.py"):
            self.assertEqual(sha(claude / "hooks" / nome), sha(SKILL / "assets" / "hooks" / nome))
        win = json.loads((claude / "settings.json").read_text(encoding="utf-8"))
        # 1.7.11 (ponytail, P7): o hook das regras de código enxuto é copiado para a raiz (o perfil do Ubuntu o usa), mas
        # não é registrado no perfil do Windows: nada lá liga o campo.
        self.assertNotIn("regras_codigo", json.dumps(win))
        # 1.7.13: o mesmo com o hook do modo sem perguntas (copiado para o Ubuntu usar, sem registro no Windows).
        self.assertNotIn("modo_sem_perguntas", json.dumps(win))
        self.assertNotIn("PermissionRequest", win["hooks"])
        self.assertNotIn("SubagentStart", win["hooks"])
        self.assertNotIn("FUNDACAO_REGRAS_CODIGO", win["env"])
        gancho = win["hooks"]["PreToolUse"][0]["hooks"][0]
        self.assertEqual(gancho["command"], sys.executable)
        self.assertEqual(gancho["args"], ["-I", "-B", str(claude / "hooks" / "guarda_caminho.py")])  # 1.7.10: -I -B
        # 1.7.10: o projeto vai ao env do settings.json, o outro projeto e as cópias ficam negados à leitura, e o
        # perfil do Ubuntu sai da área do titular (preparar-wsl.sh), não daqui.
        self.assertEqual(win["env"]["FUNDACAO_PROJECT"], "caso-real")
        self.assertIn("Read(./projects/lab-a/**)", win["permissions"]["deny"])
        self.assertTrue(any(r.startswith("Read(//") and r.endswith("/Backups/**)") for r in win["permissions"]["deny"]))
        self.assertTrue(any(r.startswith("Edit(//") and r.endswith("/Backups/**)") for r in win["permissions"]["deny"]))
        self.assertFalse((claude / "settings.wsl.json").exists())
        local = json.loads((claude / "settings.local.json").read_text(encoding="utf-8"))
        self.assertEqual(local["env"], {"FUNDACAO_PRINCIPAL": "titular"})  # 1.7.10: o projeto saiu do local
        chave = self.item(rel, "chave")
        self.assertEqual((chave["acao"], chave["estado_da_senha"]), ("igual", "presente"))
        self.assertEqual(chave["impressao_digital"], impressao(self.publica))
        self.assertEqual(self.item(rel, "ancora")["acao"], "pendente_admin")
        self.assertFalse(self.ancora.exists())

    def test_skills_aninhadas_negadas_por_nome_no_perfil_do_windows(self):
        """1.7.0 (proposta 2): -NegarSkill, com nomes separados por vírgula, vira Skill(<nome>) nas negações. Na 1.7.10
        o perfil do Ubuntu é de cada projeto e soma as negações de registry/projetos-host.json (test_host_projeto_*)."""
        p, _rel = self.rodar("-SemUAC", "-Projeto", "caso-real", "-NegarSkill", "skill-da-copia,outra-skill")
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        for perfil in ("settings.json",):
            negadas = json.loads((self.raiz / ".claude" / perfil).read_text(encoding="utf-8"))["permissions"]["deny"]
            self.assertLessEqual({"Skill(skill-da-copia)", "Skill(outra-skill)"}, set(negadas), perfil)

    def test_segunda_execucao_nao_altera_nada(self):
        self.rodar("-SemUAC", "-Projeto", "caso-real")
        antes = fotografia(self.raiz)
        p, rel = self.rodar("-SemUAC", "-Projeto", "caso-real")
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        acoes = {i["id"]: i["acao"] for i in rel["itens"]}
        for ident in ("hook:guarda_caminho.py", "hook:guarda_identidade.py", "settings.json",
                      "settings.local.json", "projeto"):  # 1.7.10: sem o settings.wsl.json único
            self.assertEqual(acoes[ident], "igual", ident)
        depois = {k: v for k, v in fotografia(self.raiz).items() if "evidence" not in k}
        self.assertEqual(depois, {k: v for k, v in antes.items() if "evidence" not in k})
        self.assertFalse((self.raiz / ".claude" / "anteriores").exists())

    def test_hook_alterado_e_guardado_antes_de_ser_trocado(self):
        self.rodar("-SemUAC")
        destino = self.raiz / ".claude" / "hooks" / "guarda_caminho.py"
        destino.write_text("# hook alterado\n", encoding="utf-8")
        p, rel = self.rodar("-SemUAC")
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertEqual(sha(destino), sha(SKILL / "assets" / "hooks" / "guarda_caminho.py"))
        item = self.item(rel, "hook:guarda_caminho.py")
        self.assertEqual(item["acao"], "atualizar")
        self.assertEqual(Path(item["anterior"]).read_text(encoding="utf-8"), "# hook alterado\n")
        self.assertIn(str(self.raiz / ".claude" / "anteriores"), item["anterior"])

    def test_identidade_diferente_nao_e_sobrescrita(self):
        local = self.raiz / ".claude" / "settings.local.json"
        local.parent.mkdir()
        local.write_text('{"env": {"FUNDACAO_PRINCIPAL": "outra-pessoa"}}' + chr(10), encoding="utf-8")
        antes = local.read_bytes()
        p, rel = self.rodar("-SemUAC")
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertEqual(self.item(rel, "settings.local.json")["acao"], "conflito")
        self.assertEqual(local.read_bytes(), antes)

    def test_settings_local_sem_identidade_ganha_so_a_identidade(self):
        local = self.raiz / ".claude" / "settings.local.json"
        local.parent.mkdir()
        local.write_text('{"sandbox": {"enabled": true}}' + chr(10), encoding="utf-8")
        p, rel = self.rodar("-SemUAC")
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        dados = json.loads(local.read_text(encoding="utf-8"))
        self.assertEqual(dados, {"sandbox": {"enabled": True}, "env": {"FUNDACAO_PRINCIPAL": "titular"}})
        self.assertEqual(self.item(rel, "settings.local.json")["acao"], "atualizar")

    def test_com_projeto_o_settings_local_fica_so_com_a_identidade(self):
        """Auditoria Codex Security da 1.7.6, #5: com -Projeto, a sessão de dados reais do WSL carrega este arquivo;
        o preparo deixa nele só a identidade e o projeto (o anterior fica em .claude/anteriores)."""
        local = self.raiz / ".claude" / "settings.local.json"
        local.parent.mkdir()
        local.write_text('{"permissions": {"allow": ["Bash(curl:*)"]}, "env": {"FUNDACAO_PRINCIPAL": "titular", '
                         '"FUNDACAO_PERMITIR_TROCA_IDENTIDADE": "1"}}' + chr(10), encoding="utf-8")
        p, rel = self.rodar("-SemUAC", "-Projeto", "caso-real")
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertEqual(json.loads(local.read_text(encoding="utf-8")),
                         {"env": {"FUNDACAO_PRINCIPAL": "titular"}})  # 1.7.10: o projeto vai ao env do settings.json
        item = self.item(rel, "settings.local.json")
        self.assertEqual(item["acao"], "atualizar")
        self.assertIn("FUNDACAO_PERMITIR_TROCA_IDENTIDADE", Path(item["anterior"]).read_text(encoding="utf-8"))

    def test_o_que_o_windows_grava_passa_na_conferencia_do_wsl(self):
        """1.7.7: o preparar-wsl.sh só fixa o perfil igual ao que o modelo gera e o settings.local.json só com a
        identidade; o que este script grava (com backups, pasta só de leitura e skill negada) tem de passar. Na 1.7.10
        o perfil do projeto é gerado da raiz e do registro que o Windows deixa (gerar-perfil-projeto)."""
        for pasta in ("Backups", "Origem"):
            (self.base / pasta).mkdir()  # 1.7.10: as pastas informadas são conferidas antes de gravar
        p, _rel = self.rodar("-SemUAC", "-Projeto", "caso-real", "-Backups", str(self.base / "Backups"),
                             "-SomenteLeitura", str(self.base / "Origem"), "-NegarSkill", "skill-da-copia")
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        claude = self.raiz / ".claude"
        ajudante = str(SKILL / "assets" / "host" / "preparo_host.py")
        perfil = self.base / "settings.wsl.json"
        vagas = ("--raiz", self.raiz, "--perfil-windows", "/mnt/c/Users/<usuario>", "--area-raiz",
                 self.base / "area-inexistente")
        r = subprocess.run([sys.executable, "-I", "-B", ajudante, "gerar-perfil-projeto", *map(str, vagas), "--saida",
                            str(perfil), "--projeto", "caso-real"], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for args in (("conferir-perfil-wsl", "--perfil", perfil, *vagas),
                     ("conferir-identidade", "--arquivo", claude / "settings.local.json", "--titular", "titular")):
            with self.subTest(args[0]):
                r = subprocess.run([sys.executable, "-I", "-B", ajudante, *map(str, args), "--projeto", "caso-real"],
                                   capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_interpretador_do_perfil_existente_nao_e_usado_nem_executado(self):
        """Auditoria Codex Security da 1.7.6, #3: sem -Python, o preparo rodava o python.exe que um hook do
        .claude/settings.json existente apontasse, justamente o arquivo que ele existe para refazer pelo modelo."""
        falso = self.python_falso()
        claude = self.raiz / ".claude"
        claude.mkdir()
        gancho = {"type": "command", "command": str(falso), "args": ["-B", "x.py"]}
        (claude / "settings.json").write_text(
            json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [gancho]}]}}), encoding="utf-8")
        p, rel = self.rodar("-SemUAC", python=None)
        self.assertFalse((falso.parent / "executado.txt").exists(), "o python.exe do perfil foi executado")
        if p.returncode == 2:  # máquina sem Python oficial registrado nem no PATH: para, sem usar o do perfil
            self.assertIn("Python", rel["mensagem"])
            return
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        novo = json.loads((claude / "settings.json").read_text(encoding="utf-8"))
        comandos = {h["command"] for g in novo["hooks"]["PreToolUse"] for h in g["hooks"]}
        self.assertEqual(comandos, {rel["python"]})
        self.assertNotIn(str(falso), comandos)
        self.assertIn(str(falso), self.item(rel, "settings.json")["detalhe"])  # o relatório mostra o que foi trocado

    def test_python_informado_sem_assinatura_e_recusado_sem_executar(self):
        """Auditoria Codex Security da 1.7.6, #3: -Python só era conferido quanto a existir."""
        falso = self.python_falso()
        p, rel = self.rodar("-SemUAC", "-Projeto", "caso-real", python=falso)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertFalse((falso.parent / "executado.txt").exists(), "o python.exe informado foi executado")
        self.assertFalse((self.raiz / ".claude").exists())
        self.assertIn("assinatura", rel["mensagem"])


@unittest.skipIf(ELEVADO, "o script recusa rodar elevado (código 2), por desenho: este ensaio exige a conta comum")
class ChaveSemSenha(_Base):
    def test_chave_sem_senha_e_recusada_antes_de_qualquer_escrita(self):
        gerar_chave(self.chave, "")
        p, rel = self.rodar("-SemUAC")
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertEqual(self.item(rel, "chave")["estado_da_senha"], "ausente")
        self.assertFalse((self.raiz / ".claude").exists())


@unittest.skipIf(ELEVADO, "o script recusa rodar elevado (código 2), por desenho: este ensaio exige a conta comum")
class ChaveAusenteSemConsole(_Base):
    def test_chave_ausente_sem_console_recusa_sem_chamar_o_ssh_keygen(self):
        cmd = [POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(self.ps1),
               "-Raiz", str(self.raiz), "-Titular", "titular", "-Chave", str(self.chave), "-Ancora", str(self.ancora),
               "-Ferramentas", str(self.ferramentas), "-Python", sys.executable, "-SemBackups", "-SemUAC",
               "-Relatorio", str(self.base / "rel-sem-console.json")]
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, encoding="utf-8", errors="replace", env=ENV)
        try:
            saida, erro = proc.communicate(timeout=90)
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, timeout=30)
            proc.communicate()
            self.fail("o script esperou entrada: o ssh-keygen foi chamado sem console")
        rel = json.loads((self.base / "rel-sem-console.json").read_text(encoding="utf-8"))
        self.assertEqual(proc.returncode, 1, saida + erro)
        self.assertEqual(self.item(rel, "chave")["acao"], "erro")
        self.assertIn("ssh-keygen -t ed25519", self.item(rel, "chave")["detalhe"])
        self.assertFalse(self.chave.exists())
        self.assertFalse((self.raiz / ".claude").exists())


@unittest.skipIf(ELEVADO, "teste da recusa sem administrador: este processo está elevado")
class EtapaElevada(_Base):
    def test_etapa_da_ancora_recusa_sem_administrador(self):
        publica = gerar_chave(self.chave, SENHA_DE_ENSAIO)
        p = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
                            str(PS1), "-EtapaAncora", "-Ancora", str(self.ancora), "-Titular", "titular",
                            "-ChavePublica", str(self.chave) + ".pub", "-ImpressaoEsperada", impressao(publica)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env=ENV, timeout=300)
        self.assertEqual(p.returncode, 4, p.stdout + p.stderr)
        self.assertFalse(self.ancora.exists())
        self.assertFalse(self.ancora.parent.exists())


@unittest.skipIf(ELEVADO, "o script recusa rodar elevado (código 2), por desenho: este ensaio exige a conta comum")
class AncoraComCuringa(_Base):
    """1.7.12, HOST-1, no script inteiro (simulação: nada exige administrador nem é gravado)."""

    def setUp(self):
        super().setUp()
        self.publica = gerar_chave(self.chave, SENHA_DE_ENSAIO)
        self.outra = gerar_chave(self.base / "ssh" / "outra", SENHA_DE_ENSAIO)
        self.ancora.parent.mkdir(parents=True)

    def test_linha_plantada_com_curinga_e_conflito_e_cada_chave_vai_ao_relatorio(self):
        """A âncora criada antes do preparo com a linha do titular e `* <outra chave>`: antes dava 'atualizar' (e a
        etapa elevada a protegeria com as duas linhas); agora é conflito (código 1, como o de cert-authority em
        test_host_projeto_windows), o arquivo não muda, e o relatório lista o nome e a impressão digital de cada
        linha, com a de curinga marcada. Simulado e com -SemUAC; sem elevar e sem esperar entrada."""
        boa = 'titular namespaces="fundacao-decisao,fundacao-abertura,fundacao-copia" ' + self.publica
        self.ancora.write_bytes((boa + "\n* " + self.outra + "\n").encode("ascii"))
        antes = fotografia(self.base / "ProgramData")
        for args in (("-Simular",), ("-SemUAC",)):
            with self.subTest(args=args):
                p, rel = self.rodar(*args, "-Projeto", "caso-real")
                self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
                self.assertEqual(fotografia(self.base / "ProgramData"), antes)
                item = self.item(rel, "ancora")
                self.assertEqual((item["acao"], item["conteudo_confere"]), ("conflito", False), item)
                self.assertIn("curinga", item["detalhe"])
                self.assertEqual(
                    [(c["principal"], c["impressao_digital"], c["curinga"]) for c in item["chaves_na_ancora"]],
                    [("titular", impressao(self.publica), False), ("*", impressao(self.outra), True)])

    def test_ancora_legitima_continua_igual_e_listada(self):
        """Contraprova: a âncora de hoje (uma linha, principal igual ao titular, namespaces) não vira conflito."""
        boa = 'titular namespaces="fundacao-decisao,fundacao-abertura,fundacao-copia" ' + self.publica
        self.ancora.write_text(boa + "\n", encoding="ascii", newline="\n")
        p, rel = self.rodar("-Simular")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        item = self.item(rel, "ancora")
        self.assertTrue(item["conteudo_confere"], item)
        self.assertNotEqual(item["acao"], "conflito")
        self.assertEqual([(c["principal"], c["impressao_digital"]) for c in item["chaves_na_ancora"]],
                         [("titular", impressao(self.publica))])

    def test_linha_plantada_com_separador_escondido_e_conflito_no_script(self):
        """1.7.12, R2-ANCORA-1, no script inteiro (simulação e -SemUAC): a âncora do caso A da reprodução (a linha do
        titular e a plantada, com NBSP e RS) dava 'atualizar' e listava a plantada como a do titular; agora é conflito
        (código 1), o arquivo não muda, e o texto mostra a linha estranha por extenso, nunca crua."""
        self.ancora.write_bytes(("\n".join(linhas_da_reproducao(self.publica, self.outra)["A"]) + "\n").encode("utf-8"))
        antes = fotografia(self.base / "ProgramData")
        for args in (("-Simular",), ("-SemUAC",)):
            with self.subTest(args=args):
                p, rel = self.rodar(*args, "-Projeto", "caso-real")
                self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
                self.assertEqual(fotografia(self.base / "ProgramData"), antes)
                item = self.item(rel, "ancora")
                self.assertEqual((item["acao"], item["conteudo_confere"]), ("conflito", False), item)
                for parte in ("linha 2", "\\u00a0", "\\u001e", "-TrocarChave", "cópia ao lado"):
                    self.assertIn(parte, item["detalhe"])
                for escondido in (chr(0xA0), chr(0x1E)):
                    self.assertNotIn(escondido, item["detalhe"])
                    self.assertNotIn(escondido, p.stdout)


class Funcoes(_Base):
    """Peças do script carregadas com ponto (o principal não roda)."""

    def setUp(self):
        super().setUp()
        self.publica = gerar_chave(self.chave, SENHA_DE_ENSAIO)

    def test_impressao_digital_igual_a_do_ssh_keygen(self):
        r = subprocess.run([SSH_KEYGEN, "-l", "-E", "sha256", "-f", str(self.chave) + ".pub"], capture_output=True,
                           text=True, timeout=60)
        dados = self.ps(f"@{{ fp = Get-ImpressaoDigital -LinhaPublica '{self.publica}' }} | ConvertTo-Json -Compress")
        self.assertEqual(dados["fp"], r.stdout.split()[1])
        self.assertEqual(dados["fp"], impressao(self.publica))

    def test_linha_da_ancora_no_formato_da_barreira(self):
        dados = self.ps(f"@{{ l = Get-LinhaAncora -Titular 'titular' -LinhaPublica '{self.publica}' }} | "
                        "ConvertTo-Json -Compress")
        # 1.7.10: a ficha de aberturas é assinada em fundacao-abertura (contratos do lote 2, §5) e o livro de cópias
        # assinado confere em fundacao-copia contra a mesma âncora (folha da integração, I22).
        self.assertEqual(dados["l"], 'titular namespaces="fundacao-decisao,fundacao-abertura,fundacao-copia" '
                         + self.publica)

    def test_mesclar_a_ancora_sem_perder_nem_trocar_em_silencio(self):
        outra = gerar_chave(self.base / "ssh" / "outra", SENHA_DE_ENSAIO)
        nova = 'titular namespaces="fundacao-decisao" ' + self.publica
        velha = 'titular namespaces="fundacao-decisao" ' + outra
        alheia = 'revisor namespaces="fundacao-decisao" ' + outra
        sem_comentario = 'titular namespaces="fundacao-decisao" ' + " ".join(self.publica.split()[:2])
        casos = [("igual", [sem_comentario], False, [sem_comentario]),
                 ("acrescentar", [alheia], False, [alheia, nova]),
                 ("conflito", [velha], False, [velha]),
                 ("trocar", ["# comentário", velha, alheia], True, ["# comentário", nova, alheia])]
        for acao, linhas, trocar, esperado in casos:
            with self.subTest(acao=acao):
                lista = ", ".join("'" + l.replace("'", "''") + "'" for l in linhas)
                extra = " -Trocar" if trocar else ""
                dados = self.ps(f"$r = Merge-Ancora -Linhas @({lista}) -Titular 'titular' -LinhaNova '{nova}'{extra}\n"
                                "@{ acao = $r.Acao; motivo = $r.Motivo; linhas = @($r.Linhas) } | ConvertTo-Json -Compress")
                self.assertEqual(dados["acao"], acao)
                # 1.7.12, F10b: outra chave do titular é conflito/troca com Motivo 'chave'; sem conflito, sem Motivo.
                self.assertEqual(dados["motivo"], "chave" if acao in ("conflito", "trocar") else None)
                self.assertEqual(dados["linhas"], esperado)

    def test_linha_antiga_com_opcao_alem_de_namespaces_e_conflito(self):
        """1.7.12, F10b: no allowed_signers, `cert-authority` faz a chave valer como autoridade e `valid-before` ou
        `valid-after` a tornam vencida ou futura. A linha antiga com a mesma chave e o mesmo principal mas com uma
        opção além de `namespaces` não é "igual" à linha nova (só com `namespaces`): é conflito, e só -Trocar a
        substitui. Palavra igual no comentário, depois da chave, não é opção. Contraprova: antes, todas davam 'igual'."""
        outra = gerar_chave(self.base / "ssh" / "outra", SENHA_DE_ENSAIO)
        nova = 'titular namespaces="fundacao-decisao" ' + self.publica
        alheia = 'revisor namespaces="fundacao-decisao" ' + outra
        com_ca = 'titular cert-authority,namespaces="fundacao-decisao" ' + self.publica
        com_validade = 'titular namespaces="fundacao-decisao",valid-before="20300101" ' + self.publica
        so_validade = 'titular valid-after="20200101" ' + " ".join(self.publica.split()[:2])
        maiuscula = 'titular CERT-AUTHORITY,namespaces="fundacao-decisao" ' + self.publica
        so_ca = 'titular cert-authority ' + self.publica
        boa = 'titular namespaces="fundacao-decisao" ' + self.publica
        com_comentario = 'titular namespaces="fundacao-decisao" ' + self.publica + " cert-authority valid-before"
        # vírgula dentro das aspas da opção: a divisão não pode cortar o valor ao meio
        com_virgula = 'titular namespaces="fundacao-decisao",valid-after="2020,01" ' + self.publica
        # O OpenSSH não diferencia maiúsculas no nome da opção (ensaio com o ssh-keygen: NAMESPACES="outro" nega
        # fundacao-decisao e NAMESPACES="fundacao-decisao" a aceita): é a opção namespaces, não "outra opção".
        ns_maiusculo_outro = 'titular NAMESPACES="outro" ' + self.publica
        ns_maiusculo_igual = 'titular NAMESPACES="fundacao-decisao" ' + self.publica
        # (acao, motivo, linhas, -Trocar, linhas esperadas)
        casos = [("conflito", "opcoes", [com_ca], False, [com_ca]),
                 ("conflito", "opcoes", [alheia, com_validade], False, [alheia, com_validade]),
                 ("conflito", "opcoes", [so_validade], False, [so_validade]),
                 ("conflito", "opcoes", [maiuscula], False, [maiuscula]),
                 ("conflito", "opcoes", [so_ca], False, [so_ca]),
                 ("conflito", "opcoes", [boa, com_ca], False, [boa, com_ca]),  # uma boa não apaga a de opção
                 ("trocar", "opcoes", ["# comentário", com_ca, alheia], True, ["# comentário", nova, alheia]),
                 ("igual", None, [boa], False, [boa]),
                 ("igual", None, [com_comentario], False, [com_comentario]),
                 ("conflito", "opcoes", [com_virgula], False, [com_virgula]),
                 ("trocar", "opcoes", [com_virgula], True, [nova]),
                 ("namespaces", None, [ns_maiusculo_outro], False, [nova]),  # lido como namespaces="outro"
                 ("igual", None, [ns_maiusculo_igual], False, [ns_maiusculo_igual])]
        for acao, motivo, linhas, trocar, esperado in casos:
            with self.subTest(acao=acao, motivo=motivo, linhas=linhas):
                lista = ", ".join("'" + l.replace("'", "''") + "'" for l in linhas)
                extra = " -Trocar" if trocar else ""
                dados = self.ps(f"$r = Merge-Ancora -Linhas @({lista}) -Titular 'titular' -LinhaNova '{nova}'{extra}\n"
                                "@{ acao = $r.Acao; motivo = $r.Motivo; linhas = @($r.Linhas) } | ConvertTo-Json -Compress")
                self.assertEqual(dados["acao"], acao)
                self.assertEqual(dados["motivo"], motivo)
                self.assertEqual(dados["linhas"], esperado)

    def test_partes_da_linha_separam_as_opcoes_de_namespaces(self):
        """`Get-PartesAncora` lê as opções que vêm antes da chave (não as do comentário) e as devolve sem o
        `namespaces=`; a linha só com `namespaces` não tem opção alguma."""
        casos = [('titular namespaces="a,b" ' + self.publica, None, "a,b"),
                 ('titular ' + self.publica, None, None),
                 ('titular cert-authority,namespaces="a" ' + self.publica, 'cert-authority', "a"),
                 ('titular namespaces="a",valid-before="20300101" ' + self.publica, 'valid-before="20300101"', "a"),
                 ('titular namespaces="a",valid-after="2020,01" ' + self.publica, 'valid-after="2020,01"', "a"),
                 ('titular valid-after="2020,01",namespaces="a,b" ' + self.publica, 'valid-after="2020,01"', "a,b"),
                 ('titular NAMESPACES="a" ' + self.publica, None, "a"),
                 ('titular namespaces="a" ' + self.publica + ' cert-authority', None, "a")]
        for linha, esperado, ns in casos:
            with self.subTest(linha=linha.split()[:2]):
                dados = self.ps(f"$p = Get-PartesAncora '{linha}'\n"
                                "@{ opcoes = $p.OutrasOpcoes; ns = $p.Namespaces } | ConvertTo-Json -Compress")
                self.assertEqual(dados["opcoes"], esperado)
                self.assertEqual(dados["ns"], ns)

    def test_texto_do_conflito_da_ancora_diz_a_causa(self):
        """1.7.12, F10b: o leigo que ler "outra chave" quando a chave é a mesma procura o que não existe. O texto do
        conflito (usado no relatório do preparo e no erro da etapa de administrador) segue o Motivo: 'chave' fala de
        outra chave; 'opcoes' fala da opção além de namespaces. Os dois dizem como trocar (-TrocarChave)."""
        for motivo, quer, nao_quer in (("chave", "outra chave", "opção"),
                                       ("opcoes", "uma opção além de namespaces", "outra chave")):
            with self.subTest(motivo=motivo):
                dados = self.ps(f"@{{ t = Get-DetalheConflitoAncora -Titular 'titular' -Motivo '{motivo}' }} | "
                                "ConvertTo-Json -Compress")
                self.assertIn(quer, dados["t"])
                self.assertNotIn(nao_quer, dados["t"])
                self.assertIn("-TrocarChave", dados["t"])
                self.assertIn("titular", dados["t"])
        dados = self.ps("@{ t = Get-DetalheConflitoAncora -Titular 'titular' -Motivo $null } | ConvertTo-Json -Compress")
        self.assertIn("outra chave", dados["t"])  # sem Motivo (chamador antigo): o texto de sempre

    def test_principal_com_curinga_ou_aspas_e_conflito(self):
        """1.7.12, HOST-1: no allowed_signers o primeiro campo é uma lista de padrões (`*`, `?`, `!`) e pode vir entre
        aspas; `* <outra chave>` faz o OpenSSH aceitar a assinatura da outra chave como do titular. Antes, a mescla
        só via a linha de principal igual ao titular: `* <outra>` dava 'acrescentar' ou 'igual' e a etapa elevada a
        protegia. Agora toda linha assim é conflito (Motivo 'principal'), que vence 'chave' e 'opcoes'; a âncora não é
        tocada, e só -Trocar a substitui (as linhas com padrão saem; as de outro principal sem padrão ficam)."""
        outra = gerar_chave(self.base / "ssh" / "outra", SENHA_DE_ENSAIO)
        nova = 'titular namespaces="fundacao-decisao" ' + self.publica
        alheia = 'revisor namespaces="fundacao-decisao" ' + outra
        velha = 'titular namespaces="fundacao-decisao" ' + outra
        estrela = '* ' + outra
        estrela_mesma = '* namespaces="fundacao-decisao" ' + self.publica  # a mesma chave, com padrão: também
        interrogacao = 'tit?lar ' + outra
        aspas = '"titular" ' + outra
        negacao = '!revisor,* namespaces="fundacao-decisao" ' + outra
        padrao_alheio = 'revi* namespaces="fundacao-decisao" ' + outra  # não casa com o titular: ainda conflito
        com_opcao = 'titular cert-authority,namespaces="fundacao-decisao" ' + self.publica
        # (acao, motivo, linhas, -Trocar, linhas esperadas)
        casos = [("conflito", "principal", [nova, estrela], False, [nova, estrela]),
                 ("conflito", "principal", [estrela], False, [estrela]),
                 ("conflito", "principal", [estrela_mesma], False, [estrela_mesma]),
                 ("conflito", "principal", [interrogacao], False, [interrogacao]),
                 ("conflito", "principal", [aspas], False, [aspas]),
                 ("conflito", "principal", [negacao], False, [negacao]),
                 ("conflito", "principal", [alheia, padrao_alheio], False, [alheia, padrao_alheio]),
                 ("conflito", "principal", [estrela, velha], False, [estrela, velha]),  # vence 'chave'
                 ("conflito", "principal", [estrela, com_opcao], False, [estrela, com_opcao]),  # vence 'opcoes'
                 ("trocar", "principal", ["# comentário", nova, estrela, alheia], True, ["# comentário", nova, alheia]),
                 ("trocar", "principal", [estrela], True, [nova]),
                 ("igual", None, [nova, alheia], False, [nova, alheia]),  # a âncora legítima continua valendo
                 ("acrescentar", None, [alheia], False, [alheia, nova])]
        blocos = []
        for _acao, _motivo, linhas, trocar, _esperado in casos:
            lista = ", ".join("'" + l.replace("'", "''") + "'" for l in linhas)
            extra = " -Trocar" if trocar else ""
            blocos.append(f"$r = Merge-Ancora -Linhas @({lista}) -Titular 'titular' -LinhaNova '{nova}'{extra}\n"
                          "$saida.Add(@{ acao = $r.Acao; motivo = $r.Motivo; linhas = @($r.Linhas) })")
        dados = self.ps("$saida = New-Object System.Collections.Generic.List[object]\n" + "\n".join(blocos) + "\n"
                        "ConvertTo-Json -InputObject @($saida.ToArray()) -Compress -Depth 4")
        self.assertEqual(len(dados), len(casos))
        for (acao, motivo, linhas, trocar, esperado), obtido in zip(casos, dados):
            with self.subTest(acao=acao, linhas=[l.split()[0] for l in linhas], trocar=trocar):
                self.assertEqual(obtido["acao"], acao)
                self.assertEqual(obtido["motivo"], motivo)
                self.assertEqual(obtido["linhas"], esperado)

    def test_texto_do_conflito_de_principal_com_curinga(self):
        """1.7.12, HOST-1: o conflito de Motivo 'principal' diz ao leigo que a âncora tem uma linha com curinga ou
        aspas no nome (não "outra chave sua") e como sair dele (-TrocarChave, com a cópia ao lado)."""
        dados = self.ps("@{ t = Get-DetalheConflitoAncora -Titular 'titular' -Motivo 'principal' } | "
                        "ConvertTo-Json -Compress")
        self.assertIn("curinga", dados["t"])
        self.assertIn("aspas", dados["t"])
        self.assertIn("-TrocarChave", dados["t"])
        self.assertIn("cópia", dados["t"])
        self.assertIn("titular", dados["t"])

    def test_chaves_da_ancora_com_nome_e_impressao_digital(self):
        """1.7.12, HOST-1: o preparo lista cada linha da âncora (nome e impressão digital), não só a do titular; a linha
        com curinga sai marcada. O que o teste confere é a lista que o preparo monta; que ela baste ao titular para
        achar uma chave de terceiro depende de ele conhecer cada impressão (lote s-fecho, item 15 da revisão R2)."""
        outra = gerar_chave(self.base / "ssh" / "outra", SENHA_DE_ENSAIO)
        linhas = ["# comentário", "", 'titular namespaces="fundacao-decisao" ' + self.publica, "* " + outra]
        lista = ", ".join("'" + l.replace("'", "''") + "'" for l in linhas)
        dados = self.ps(f"ConvertTo-Json -InputObject @(Get-ChavesDaAncora -Linhas @({lista})) -Compress")
        self.assertEqual([(c["principal"], c["impressao_digital"], c["curinga"]) for c in dados],
                         [("titular", impressao(self.publica), False), ("*", impressao(outra), True)])

    def test_nome_com_caractere_de_controle_sai_como_escape(self):
        """Revisões c-ancora r1-1 e r1-2, defeito 2: o nome de cada linha ia cru ao console antes do UAC; um ESC no
        primeiro campo (sequência de terminal) podia apagar ou forjar a lista que o titular confere. Fora de
        0x21-0x7E, o nome sai como escape \\uXXXX (no relatório e na tela). Lote s-fecho (critério aceito pelo
        coordenador): as duas linhas são fora da gramática, e a impressão delas é nula (antes, a da leitura antiga)."""
        outra = gerar_chave(self.base / "ssh" / "outra", SENHA_DE_ENSAIO)
        linhas = [chr(27) + "[2Kfalso " + outra, "revis" + chr(0x7F) + "or " + outra]
        lista = ", ".join("'" + l.replace("'", "''") + "'" for l in linhas)
        dados = self.ps(f"ConvertTo-Json -InputObject @(Get-ChavesDaAncora -Linhas @({lista})) -Compress")
        self.assertEqual([(c["principal"], c["impressao_digital"]) for c in dados],
                         [("\\u001b[2Kfalso", None), ("revis\\u007for", None)])

    def test_linha_fora_da_forma_nao_leva_chave_alguma(self):
        """Revisões s-fecho r1-1 e r1-2, defeito 1: depois que a impressão da linha fora da gramática ficou nula, o
        campo ChaveAparente (a chave achada por uma busca solta na linha) não tinha mais uso e carregava uma chave
        não conferida. Agora o objeto de `Get-PartesAncora` para essa linha não leva chave nenhuma: só o porquê."""
        outra = gerar_chave(self.base / "ssh" / "outra", SENHA_DE_ENSAIO)
        corpo = outra.split()[1]
        for linha in (chr(27) + "[2Kfalso " + outra, "revis" + chr(0x7F) + "or " + outra):
            with self.subTest(linha=repr(linha[:8])):
                texto = linha.replace("'", "''")
                dados = self.ps(f"$p = Get-PartesAncora '{texto}'\n"
                                "@{ json = ($p | ConvertTo-Json -Compress); invalida = $p.Invalida } | "
                                "ConvertTo-Json -Compress")
                self.assertTrue(dados["invalida"])
                self.assertNotIn(corpo, dados["json"])

    def test_etapa_elevada_recusa_ancora_diferente_da_mostrada(self):
        """Revisão c-ancora r1-2, defeito 4: a lista mostrada antes do UAC vem da leitura sem elevação, e a etapa
        elevada relia a âncora: uma linha posta no intervalo seria gravada e protegida sem ter sido mostrada. Agora a
        etapa recebe o SHA-256 da âncora mostrada (-AncoraEsperada) e, se o arquivo mudou (ou sumiu), devolve código 7
        sem gravar. Ensaio sem UAC: as funções carregadas com ponto, Test-Elevado e Get-FundacaoQueContem trocadas por
        dublês; com o SHA-256 igual, a etapa segue até o conflito da linha com curinga (código 6), que também não grava."""
        outra = gerar_chave(self.base / "ssh" / "outra", SENHA_DE_ENSAIO)
        self.ancora.parent.mkdir(parents=True)
        self.ancora.write_bytes(("* " + outra + "\n").encode("ascii"))
        mostrada = sha(self.ancora)
        antes = fotografia(self.base / "ProgramData")
        prepara = ("function Test-Elevado { $true }\nfunction Get-FundacaoQueContem([string] $Pasta) { $null }\n"
                   f"$Ancora = '{self.ancora}'; $Titular = 'titular'; $ChavePublica = '{self.chave}.pub'\n"
                   f"$ImpressaoEsperada = '{impressao(self.publica)}'\n"
                   "$saida = New-Object System.Collections.Generic.List[object]\n")
        roda = ("foreach ($e in @({})) {{ $AncoraEsperada = $e\n"
                "  $r = Invoke-EtapaAncoraInterna (New-Object System.Collections.Generic.List[string])\n"
                "  $saida.Add(@{{ codigo = $r.codigo; erro = $r.erro }}) }}\n"
                "ConvertTo-Json -InputObject @($saida.ToArray()) -Compress")
        dados = self.ps(prepara + roda.format(f"'{mostrada}', '{'0' * 64}', 'ausente', ''"))
        self.assertEqual([d["codigo"] for d in dados], [6, 7, 7, 7], dados)
        self.assertIn("curinga", dados[0]["erro"])
        self.assertIn("mudou", dados[1]["erro"])
        self.assertEqual(fotografia(self.base / "ProgramData"), antes)
        self.ancora.unlink()  # a âncora mostrada sumiu antes do UAC: a etapa não cria outra
        dados = self.ps(prepara + roda.format(f"'{mostrada}'"))
        self.assertEqual([d["codigo"] for d in dados], [7], dados)
        self.assertFalse(self.ancora.exists())
        texto = PS1.read_text(encoding="utf-8-sig")  # o preparo passa o SHA-256 mostrado e não o põe no comando pronto
        self.assertIn("'-AncoraEsperada', $lida.sha256", texto)
        self.assertIn("'ImpressaoEsperada', 'AncoraEsperada'", texto)

    def _conferencia_uac(self):
        """Peças comuns dos ensaios da conferência depois do UAC (c-ancora-2): sem UAC, Get-SondagemAncora é dublê
        ("protegida", que sem administrador não se consegue); os bytes de cada estado vêm daqui (b64, grava)."""
        self.outra = gerar_chave(self.base / "ssh" / "outra", SENHA_DE_ENSAIO)
        self.ancora.parent.mkdir(parents=True)

        def b64(*linhas):
            return base64.b64encode("".join(l + "\r\n" for l in linhas).encode("utf-8")).decode("ascii")

        def grava(*linhas):
            return f"[IO.File]::WriteAllBytes($a, [Convert]::FromBase64String('{b64(*linhas)}'))\n"

        prepara = (
            "function Get-SondagemAncora([string] $Ancora) {\n"
            "  [pscustomobject]@{ existe = (Test-Path -LiteralPath $Ancora -PathType Leaf); protegida = $true; motivos = @() } }\n"
            f"$a = '{self.ancora}'; $nova = Get-LinhaAncora 'titular' '{self.publica}'\n"
            "$saida = New-Object System.Collections.Generic.List[object]\n"
            "function Get-Esperada([switch] $Trocar) { $l = Get-AncoraLida $a\n"
            "  $m = Merge-Ancora -Linhas @($l.linhas) -Titular 'titular' -LinhaNova $nova -Trocar:$Trocar\n"
            "  $saida.Add(@{ mescla = $m.Acao; mostrada = $l.sha256; esperada = (Get-Sha256AncoraEsperada $l $m) })\n"
            "  Get-Sha256AncoraEsperada $l $m }\n"
            "function Confere($Codigo, $Esperada) {\n"
            "  $i = [ordered]@{ acao = $null; detalhe = $null; protegida = $false; conteudo_confere = $false; sha256 = $null; sondagem = $null\n"
            "                   chaves_na_ancora = @() }\n"
            "  Set-AncoraConferidaDepoisDoUac -Item $i -CodigoEtapa $Codigo -Acao 'atualizar' -Ancora $a -Titular 'titular' "
            "-LinhaNova $nova -Esperada $Esperada\n"
            "  $saida.Add(@{ acao = $i.acao; detalhe = $i.detalhe; confere = $i.conteudo_confere; sha = $i.sha256\n"
            "                chaves = @(@($i.chaves_na_ancora) | ForEach-Object { [string]$_.principal + ' ' + [string]$_.impressao_digital }) }) }\n")
        return prepara, b64, grava

    def test_conferencia_depois_do_uac_exige_a_ancora_esperada(self):
        """Revisão c-ancora r2-2, defeito 1: depois do UAC, a conferência desta conta relia a âncora e só refazia a
        mescla. No caso 'igual' (nada a gravar), uma linha de outro nome, sem curinga, posta entre a leitura elevada e
        a proteção ficava protegida e o item saía feito. Agora o SHA-256 relido tem de ser o esperado: o da âncora
        mostrada ('igual') ou o do conteúdo que a etapa elevada grava (calculado antes do UAC, sem elevação). O esperado
        da gravação é conferido contra o conteúdo montado aqui, à parte do script."""
        prepara, b64, grava = self._conferencia_uac()
        outra = self.outra
        boa = 'titular namespaces="fundacao-decisao,fundacao-abertura,fundacao-copia" ' + self.publica
        alheia = 'revisor namespaces="fundacao-decisao" ' + outra
        plantada = 'outro namespaces="fundacao-decisao" ' + outra  # outro nome, sem curinga: a mescla segue 'igual'
        roteiro = (grava(boa) + "$e1 = Get-Esperada\n"
                   "Confere 0 $e1\n"                       # 'igual' sem mudança: feito
                   + grava(boa, plantada) + "Confere 0 $e1\n"  # linha posta na janela: não sai feito
                   "Confere 7 $e1\n"                       # a etapa já recusou (código 7): erro, como antes
                   + grava(alheia) + "$e2 = Get-Esperada\n"
                   + grava(alheia, boa) + "Confere 0 $e2\n"    # a gravação esperada: feito
                   + grava(alheia, boa, plantada) + "Confere 0 $e2\n"
                   "ConvertTo-Json -InputObject @($saida.ToArray()) -Compress")
        d = self.ps(prepara + roteiro)
        self.assertEqual(len(d), 7, d)
        e1, igual, janela, cod7, e2, gravada, janela2 = d
        self.assertEqual((e1["mescla"], e1["esperada"]), ("igual", e1["mostrada"]), e1)
        self.assertEqual(e2["mescla"], "acrescentar", e2)
        self.assertEqual(e2["esperada"], hashlib.sha256(base64.b64decode(b64(alheia, boa))).hexdigest(), e2)
        self.assertEqual(igual["acao"], "atualizar", igual)
        self.assertEqual(gravada["acao"], "atualizar", gravada)
        for caso in (janela, janela2):
            self.assertTrue(caso["confere"], caso)  # a mescla sozinha não acusa: era o que deixava sair feito
            self.assertEqual(caso["acao"], "erro", caso)
            self.assertIn("mudou depois de mostrada", caso["detalhe"])
            # Revisões c-ancora-2 r1-1 e r1-2, defeito 1: "rode o preparo de novo" levava a um 'igual' silencioso.
            self.assertNotIn("rode o preparo de novo", caso["detalhe"])
        self.assertEqual(janela["sha"], hashlib.sha256(base64.b64decode(b64(boa, plantada))).hexdigest())
        self.assertEqual(cod7["acao"], "erro", cod7)
        self.assertIn("código 7", cod7["detalhe"])
        texto = PS1.read_text(encoding="utf-8-sig")  # o preparo usa a conferência e a etapa grava os mesmos bytes
        self.assertIn("$esperadaDepois = Get-Sha256AncoraEsperada $lida $mescla", texto)
        self.assertIn("-Esperada $esperadaDepois", texto)
        self.assertIn("[IO.File]::WriteAllBytes($Ancora, [byte[]](Get-BytesAncoraGravada $m))", texto)

    def test_ancora_mudada_depois_do_uac_mostra_as_linhas_relidas(self):
        """Revisões c-ancora-2 r1-1 e r1-2, defeito 1: quando a âncora mudou depois de mostrada, a etapa elevada já a
        protegeu com a linha alheia; rodar o preparo de novo dá 'igual' sem mostrar a lista (ela só aparece antes do
        UAC). O item tem de levar as linhas relidas (relatório e detalhe, nome e impressão digital) e não mandar rodar de
        novo como se fosse uma nova conferência."""
        prepara, b64, grava = self._conferencia_uac()
        boa = 'titular namespaces="fundacao-decisao,fundacao-abertura,fundacao-copia" ' + self.publica
        plantada = 'outro namespaces="fundacao-decisao" ' + self.outra
        roteiro = (grava(boa) + "$e1 = Get-Esperada\n"
                   + grava(boa, plantada) + "Confere 0 $e1\n"
                   "ConvertTo-Json -InputObject @($saida.ToArray()) -Compress")
        d = self.ps(prepara + roteiro)
        self.assertEqual(len(d), 2, d)
        janela = d[1]
        self.assertEqual(janela["acao"], "erro", janela)
        linha_outro = "outro " + impressao(self.outra)
        self.assertEqual(janela["chaves"], ["titular " + impressao(self.publica), linha_outro], janela)
        self.assertIn(linha_outro, janela["detalhe"])
        self.assertIn("já está protegida", janela["detalhe"])
        self.assertIn("não use a fundação e peça ajuda", janela["detalhe"])
        self.assertIn("não mostra esta lista", janela["detalhe"])
        # Lote s-fecho (s-ancora r2-2, defeito 2): a regra da linha por extenso num lugar só; o ramo "mudou" usa a
        # mesma função da tela, com o formato de uma linha.
        self.assertIn("Get-LinhasDaTelaAncora @($Item.chaves_na_ancora) -Recuo '' -Entre ' '",
                      PS1.read_text(encoding="utf-8"))

    def test_esperada_depois_do_uac_cobre_namespaces_trocar_e_vazia(self):
        """Revisões c-ancora-2 r1-1 (defeito 2) e r1-2 (defeitos 2 e 3): o esperado com gravação também em 'namespaces'
        e em 'trocar' (-TrocarChave), conferido contra o conteúdo montado aqui; e sem esperado (vazio) a conferência
        falha fechada, mesmo com a âncora certa, com o motivo dito."""
        prepara, b64, grava = self._conferencia_uac()
        boa = 'titular namespaces="fundacao-decisao,fundacao-abertura,fundacao-copia" ' + self.publica
        alheia = 'revisor namespaces="fundacao-decisao" ' + self.outra
        curta = 'titular namespaces="fundacao-decisao" ' + self.publica  # a mesma chave sem dois namespaces
        velha = 'titular namespaces="fundacao-decisao,fundacao-abertura,fundacao-copia" ' + self.outra  # outra chave
        roteiro = (grava(boa) + "Confere 0 ''\n"
                   + grava(alheia, curta) + "$e3 = Get-Esperada\n"
                   + grava(alheia, boa) + "Confere 0 $e3\n"
                   + grava(velha, alheia) + "$e4 = Get-Esperada -Trocar\n"
                   + grava(boa, alheia) + "Confere 0 $e4\n"
                   "ConvertTo-Json -InputObject @($saida.ToArray()) -Compress")
        d = self.ps(prepara + roteiro)
        self.assertEqual(len(d), 5, d)
        vazia, e3, ns, e4, troca = d
        self.assertEqual(vazia["acao"], "erro", vazia)
        self.assertIn("não tem o SHA-256", vazia["detalhe"])
        self.assertEqual(e3["mescla"], "namespaces", e3)
        self.assertEqual(e3["esperada"], hashlib.sha256(base64.b64decode(b64(alheia, boa))).hexdigest(), e3)
        self.assertEqual(ns["acao"], "atualizar", ns)
        self.assertEqual(e4["mescla"], "trocar", e4)
        self.assertEqual(e4["esperada"], hashlib.sha256(base64.b64decode(b64(boa, alheia))).hexdigest(), e4)
        self.assertEqual(troca["acao"], "atualizar", troca)

    def test_ancora_que_sumiu_ou_ficou_vazia_depois_do_uac_tem_texto_proprio(self):
        """Revisão c-ancora-2 r2-1, defeito 1 (lote c-ponteiros, item 6): no ramo "mudou", a lista relida vazia saía
        "com estas linhas (nome e impressão digital): ." e "Se uma delas não for sua"; agora diz que a âncora sumiu ou
        ficou vazia depois do UAC, e continua erro."""
        prepara, _b64, grava = self._conferencia_uac()
        boa = 'titular namespaces="fundacao-decisao,fundacao-abertura,fundacao-copia" ' + self.publica
        roteiro = (grava(boa) + "$e1 = Get-Esperada\n"
                   "[IO.File]::WriteAllBytes($a, [byte[]]@())\n"
                   "Confere 0 $e1\n"
                   "Remove-Item -LiteralPath $a\n"
                   "Confere 0 $e1\n"
                   "ConvertTo-Json -InputObject @($saida.ToArray()) -Compress")
        d = self.ps(prepara + roteiro)
        self.assertEqual(len(d), 3, d)
        for caso in d[1:]:
            with self.subTest(detalhe=caso["detalhe"]):
                self.assertEqual(caso["acao"], "erro", caso)
                self.assertFalse(caso["chaves"], caso)
                self.assertIn("mudou depois de mostrada", caso["detalhe"])
                self.assertIn("sumiu ou ficou vazia", caso["detalhe"])
                self.assertIn("não use a fundação e peça ajuda", caso["detalhe"])
                self.assertNotIn("com estas linhas", caso["detalhe"])
                self.assertNotIn("Se uma delas", caso["detalhe"])
                self.assertNotIn(": .", caso["detalhe"])

    def test_ancora_vazia_na_falha_fechada_nao_acusa_mexida(self):
        """Revisão c-ponteiros r1-1, defeito 2: sem o SHA-256 esperado (falha fechada), a lista relida vazia não
        sustenta "alguém ou algum programa mexeu nela" nem "sumiu ou ficou vazia depois do UAC": o texto diz só o que
        foi lido, e é erro."""
        prepara, _b64, _grava = self._conferencia_uac()
        roteiro = ("[IO.File]::WriteAllBytes($a, [byte[]]@())\n"
                   "Confere 0 ''\n"
                   "Remove-Item -LiteralPath $a\n"
                   "Confere 0 ''\n"
                   "ConvertTo-Json -InputObject @($saida.ToArray()) -Compress")
        d = self.ps(prepara + roteiro)
        self.assertEqual(len(d), 2, d)
        for caso in d:
            with self.subTest(detalhe=caso["detalhe"]):
                self.assertEqual(caso["acao"], "erro", caso)
                self.assertIn("falha fechada", caso["detalhe"])
                self.assertIn("ausente ou vazia", caso["detalhe"])
                self.assertIn("não use a fundação e peça ajuda", caso["detalhe"])
                for proibido in ("mexeu", "sumiu", "com estas linhas", ": ."):
                    self.assertNotIn(proibido, caso["detalhe"])

    def test_linha_fora_da_forma_relida_depois_do_uac_vai_por_extenso(self):
        """1.7.12, R2-ANCORA-1: no ramo "mudou", a lista relida mostrava a linha plantada do caso A como `titular <a
        impressão do titular>` (a leitura antiga), e a mescla dava 'igual'. Agora a mescla não confere, e a linha fora
        da forma vai ao detalhe por extenso, com o escondido escrito por código, nunca cru."""
        prepara, _b64, grava = self._conferencia_uac()
        boa, plantada = linhas_da_reproducao(self.publica, self.outra)["A"]
        roteiro = (grava(boa) + "$e1 = Get-Esperada\n" + grava(boa, plantada) + "Confere 0 $e1\n"
                   "ConvertTo-Json -InputObject @($saida.ToArray()) -Compress")
        d = self.ps(prepara + roteiro)
        self.assertEqual(len(d), 2, d)
        janela = d[1]
        self.assertEqual((janela["acao"], janela["confere"]), ("erro", False), janela)
        for parte in ("linha 2", "\\u00a0", "\\u001e", "não use a fundação e peça ajuda"):
            self.assertIn(parte, janela["detalhe"])
        for escondido in (chr(0xA0), chr(0x1E)):
            self.assertNotIn(escondido, janela["detalhe"])

    def test_sondagem_acusa_arquivo_do_proprio_usuario(self):
        self.ancora.parent.mkdir(parents=True)
        self.ancora.write_text("x\n", encoding="ascii", newline="\n")
        s = self.ps(f"Get-SondagemAncora -Ancora '{self.ancora}' | ConvertTo-Json -Compress -Depth 6")
        self.assertFalse(s["protegida"])
        self.assertTrue(s["arquivo"]["direitos"]["GENERIC_WRITE"])
        acusa_dono = any("dono" in m for m in s["motivos"])
        if ELEVADO and s["arquivo"]["dono_administradores"]:
            # Processo elevado no Windows Server (CI pública da 1.7.2): o arquivo novo nasce com o grupo
            # Administradores como dono, e a sondagem acusa só pelos direitos de escrita desta conta.
            self.assertFalse(acusa_dono, s["motivos"])
        else:
            self.assertTrue(acusa_dono, s["motivos"])


    def test_chamado_de_um_powershell_7_ainda_carrega_o_get_acl(self):
        """Aberto a partir de um PowerShell 7 (como faz o GitHub Actions, ou um terminal do pwsh), o Windows PowerShell
        herda os caminhos de módulo do 7 e o Get-Acl não carrega (CI pública da 1.7.1). O script limpa esses caminhos."""
        modulo = self.base / "PowerShell" / "7" / "Modules" / "Microsoft.PowerShell.Security"
        modulo.mkdir(parents=True)
        (modulo / "Microsoft.PowerShell.Security.psd1").write_text(
            "@{ ModuleVersion = '7.0.0.0'; GUID = 'a94c8c7e-9810-47c0-b8af-65089c13a35a'; PowerShellVersion = '7.0'; "
            "CompatiblePSEditions = @('Core'); CmdletsToExport = @('Get-Acl', 'Set-Acl') }" + chr(10), encoding="utf-8")
        env = {**os.environ, "PSModulePath": str(modulo.parent) + os.pathsep + os.environ.get("PSModulePath", "")}
        dados = self.ps(f"@{{ dono = (Get-Acl -LiteralPath '{self.base}').Owner }} | ConvertTo-Json -Compress", env=env)
        self.assertTrue(dados["dono"])


class AncoraForaDaForma(_Base):
    """1.7.12, R2-ANCORA-1: uma gramática só para a linha da âncora, a do kit (decisoes._LINHA_RE). O preparo, o kit e
    o OpenSSH separavam campos e linhas de jeitos diferentes: a linha plantada aparecia como a do titular, a mescla
    dava 'igual', e o kit e o OpenSSH aceitavam a outra chave. Agora a linha com caractere fora de 0x20-0x7E (salvo o
    CR do fim) ou fora de `principal[,principal] [opções] tipo base64 [comentário]`, separada só por espaço, é
    conflito de Motivo 'forma', que só -Trocar tira. Peças carregadas com ponto, sem UAC e sem gravar a âncora real."""

    def setUp(self):
        super().setUp()
        self.publica = gerar_chave(self.chave, SENHA_DE_ENSAIO)
        self.outra = gerar_chave(self.base / "ssh" / "outra", SENHA_DE_ENSAIO)
        self.ancora.parent.mkdir(parents=True)
        self.nova = 'titular namespaces="fundacao-decisao,fundacao-abertura,fundacao-copia" ' + self.publica

    def mesclar(self, conteudos: list, trocar: bool = False) -> list:
        """Grava cada conteúdo (bytes) na âncora de ensaio, lê com Get-AncoraLida e mescla com a linha do titular;
        devolve ação, motivo, linhas da mescla e linhas lidas (só o que o código de antes também tinha)."""
        extra = " -Trocar" if trocar else ""
        blocos = [f"[IO.File]::WriteAllBytes($a, [Convert]::FromBase64String('{base64.b64encode(b).decode()}'))\n"
                  f"$l = Get-AncoraLida $a\n$m = Merge-Ancora -Linhas @($l.linhas) -Titular 'titular' -LinhaNova $nova{extra}\n"
                  "$saida.Add(@{ acao = $m.Acao; motivo = $m.Motivo; linhas = @($m.Linhas); lidas = @($l.linhas) })"
                  for b in conteudos]
        return self.ps(f"$a = '{self.ancora}'; $nova = Get-LinhaAncora 'titular' '{self.publica}'\n"
                       "$saida = New-Object System.Collections.Generic.List[object]\n" + "\n".join(blocos) + "\n"
                       "ConvertTo-Json -InputObject @($saida.ToArray()) -Compress -Depth 4")

    def test_ancora_legitima_de_hoje_continua_igual(self):
        """Contraprova, que a tarefa pede primeiro: a âncora de hoje (uma linha, o nome e a chave, com ou sem o
        comentário), com LF ou CRLF, e com uma linha de comentário com acento e uma vazia, continua 'igual'."""
        sem = 'titular namespaces="fundacao-decisao,fundacao-abertura,fundacao-copia" ' + " ".join(self.publica.split()[:2])
        conteudos = [self.nova + "\n", self.nova + "\r\n", sem + "\r\n", "# âncora do titular\r\n" + self.nova + "\r\n\r\n"]
        esperadas = [[self.nova], [self.nova], [sem], ["# âncora do titular", self.nova, ""]]
        dados = self.mesclar([c.encode("utf-8") for c in conteudos])
        self.assertEqual(len(dados), len(conteudos))
        for d, lidas in zip(dados, esperadas):
            with self.subTest(lidas=lidas[0][:20]):
                self.assertEqual((d["acao"], d["motivo"], d["lidas"]), ("igual", None, lidas), d)

    def test_linha_plantada_da_reproducao_e_conflito_e_so_trocar_a_tira(self):
        """Casos A, B, E e A só com o NBSP, com LF, e A com CRLF: antes, todos davam 'igual' (também com -Trocar, que
        voltava antes de trocar). Agora conflito de Motivo 'forma'; com -Trocar, as linhas fora da forma saem e fica só a
        do titular. As linhas lidas são as do arquivo, separadas só pelo \\n."""
        casos = [(nome, linhas, "\n") for nome, linhas in linhas_da_reproducao(self.publica, self.outra).items()]
        casos.append(("A-CRLF", casos[0][1], "\r\n"))
        conteudos = [(fim.join(linhas) + fim).encode("utf-8") for _n, linhas, fim in casos]
        for trocar in (False, True):
            dados = self.mesclar(conteudos, trocar)
            self.assertEqual(len(dados), len(casos))
            for (nome, linhas, _fim), d in zip(casos, dados):
                with self.subTest(caso=nome, trocar=trocar):
                    self.assertEqual(d["lidas"], linhas)
                    esperado = ("trocar", "forma", [self.nova]) if trocar else ("conflito", "forma", linhas)
                    self.assertEqual((d["acao"], d["motivo"], d["linhas"]), esperado, d)

    def test_cr_no_meio_bom_tabulacao_e_opcao_estranha_sao_conflito(self):
        """Fora da gramática também sem disfarce da reprodução: um CR no meio (o OpenSSH não quebra a linha ali, o
        ReadLine quebrava), o BOM (o OpenSSH lê o nome com ele), a tabulação depois do nome, uma opção que o
        allowed_signers não tem e o valor com barra invertida antes das aspas (o OpenSSH lê a aspa como escapada)."""
        casos = [self.nova + chr(13) + "titular " + self.outra, chr(0xFEFF) + self.nova,
                 self.nova.replace(" ", chr(9), 1), "titular permit-pty " + self.publica,
                 'titular namespaces="fundacao-decisao' + chr(92) + '" ' + self.publica + ' "']
        dados = self.mesclar([(c + "\n").encode("utf-8") for c in casos])
        self.assertEqual(len(dados), len(casos))
        for c, d in zip(casos, dados):
            with self.subTest(linha=ascii(c[:24])):
                self.assertEqual((d["acao"], d["motivo"]), ("conflito", "forma"), d)

    def test_texto_do_conflito_e_lista_mostram_a_linha_estranha_por_extenso(self):
        """O texto do conflito 'forma' (relatório e erro da etapa de administrador) e a lista de chaves mostram cada
        linha estranha com o número e por extenso: o que não é 0x20-0x7E (e a barra invertida) sai como \\uXXXX."""
        reproducao = linhas_da_reproducao(self.publica, self.outra)
        blocos = []
        for nome in ("A", "E"):
            b64 = base64.b64encode(("\n".join(reproducao[nome]) + "\n").encode("utf-8")).decode()
            blocos.append(f"[IO.File]::WriteAllBytes($a, [Convert]::FromBase64String('{b64}'))\n"
                          "$l = Get-AncoraLida $a\n$m = Merge-Ancora -Linhas @($l.linhas) -Titular 'titular' -LinhaNova $nova\n"
                          "$saida.Add(@{ texto = (Get-DetalheConflitoAncora -Titular 'titular' -Motivo $m.Motivo "
                          "-Estranhas $m.Estranhas); chaves = @(Get-ChavesDaAncora @($l.linhas) | ForEach-Object { "
                          "@{ principal = $_.principal; fora = $_.fora_da_forma } }) })")
        dados = self.ps(f"$a = '{self.ancora}'; $nova = Get-LinhaAncora 'titular' '{self.publica}'\n"
                        "$saida = New-Object System.Collections.Generic.List[object]\n" + "\n".join(blocos) + "\n"
                        "ConvertTo-Json -InputObject @($saida.ToArray()) -Compress -Depth 4")
        for d, escondidos in zip(dados, (("\\u00a0", "\\u001e"), ("\\u000b",))):
            with self.subTest(escondidos=escondidos):
                for parte in ("linha 2", "-TrocarChave", "cópia ao lado", "titular", *escondidos):
                    self.assertIn(parte, d["texto"])
                self.assertIsNone(d["chaves"][0]["fora"])
                self.assertIn("linha 2", d["chaves"][1]["fora"])
                for escondido in escondidos:
                    self.assertIn(escondido, d["chaves"][1]["fora"])
                for cru in (chr(0xA0), chr(0x1E), chr(0x0B)):
                    self.assertNotIn(cru, d["texto"])
                    self.assertNotIn(cru, d["chaves"][1]["fora"])

    def test_linha_nova_fica_na_gramatica_com_comentario_estranho_no_pub(self):
        """NA6 da fatia: o comentário do .pub ia cru à linha que o administrador protege (um RS nele criava, para o kit
        antigo, outra linha). Agora sai dele o que não é 0x21-0x7E; a chave e a mescla não mudam."""
        partes = self.publica.split()[:2]
        pub = " ".join(partes) + " coment" + chr(0x1E) + "titular ssh-ed25519 X" + chr(0xE1)
        dados = self.ps(f"$l = Get-LinhaAncora -Titular 'titular' -LinhaPublica '{pub}'\n"
                        "$m = Merge-Ancora -Linhas @($l) -Titular 'titular' -LinhaNova $l\n"
                        "@{ l = $l; acao = $m.Acao } | ConvertTo-Json -Compress")
        self.assertEqual(dados["l"], 'titular namespaces="fundacao-decisao,fundacao-abertura,fundacao-copia" '
                         + " ".join(partes) + " comenttitular ssh-ed25519 X")
        self.assertEqual(dados["acao"], "igual")

    def test_escondido_antes_do_cerquilha_nao_vira_comentario(self):
        """Revisão s-ancora r1-1, defeito 1: o StartsWith('#') do .NET Framework compara pela cultura e ignora U+00AD e
        U+FEFF. A linha `<U+00AD>#,titular ... <outra chave>` passava por comentário só no preparo (o kit e o OpenSSH a
        leem como linha): 'igual', fora da lista, e o -Trocar não a tirava. Agora é conflito 'forma', a lista a mostra
        por extenso, e o -Trocar a tira. Também com o U+FEFF no começo do arquivo, antes do '#'."""
        ns = 'namespaces="fundacao-decisao,fundacao-abertura,fundacao-copia"'
        plantada = f"#,titular {ns} ssh-ed25519 {self.outra.split()[1]}"
        casos = [[self.nova, chr(0xAD) + plantada], [self.nova, chr(0xFEFF) + plantada],
                 [chr(0xFEFF) + plantada, self.nova]]
        conteudos = [("\n".join(c) + "\n").encode("utf-8") for c in casos]
        for trocar in (False, True):
            dados = self.mesclar(conteudos, trocar)
            self.assertEqual(len(dados), len(casos))
            for linhas, d in zip(casos, dados):
                with self.subTest(trocar=trocar, linhas=ascii(linhas)[-30:]):
                    self.assertEqual(d["lidas"], linhas)
                    esperado = ("trocar", "forma", [self.nova]) if trocar else ("conflito", "forma", linhas)
                    self.assertEqual((d["acao"], d["motivo"], d["linhas"]), esperado, d)
        b64 = base64.b64encode(conteudos[0]).decode()
        lista = self.ps(f"[IO.File]::WriteAllBytes('{self.ancora}', [Convert]::FromBase64String('{b64}'))\n"
                        f"$l = Get-AncoraLida '{self.ancora}'\n"
                        "ConvertTo-Json -InputObject @(Get-ChavesDaAncora @($l.linhas) | ForEach-Object { "
                        "@{ fora = $_.fora_da_forma } }) -Compress")
        self.assertEqual(len(lista), 2, lista)
        self.assertIn("\\u00ad", lista[1]["fora"])

    def test_tela_antes_do_uac_mostra_a_linha_estranha_por_extenso(self):
        """Revisões s-ancora r1-1 (defeito 2) e r1-2 (defeito 1): com -TrocarChave a mescla dá 'trocar', não conflito, e
        a tela antes do UAC mostrava a linha plantada do caso A como `titular <impressão do titular>` (o nome e a chave
        da leitura antiga), o engano do R2-ANCORA-1. Agora a tela (Get-LinhasDaTelaAncora) mostra a linha estranha com
        o número e por extenso; a linha legítima segue com o nome e a impressão."""
        b64 = base64.b64encode(("\n".join(linhas_da_reproducao(self.publica, self.outra)["A"]) + "\n")
                               .encode("utf-8")).decode()
        tela = self.ps(f"[IO.File]::WriteAllBytes('{self.ancora}', [Convert]::FromBase64String('{b64}'))\n"
                       f"$l = Get-AncoraLida '{self.ancora}'\n"
                       "ConvertTo-Json -InputObject @(Get-LinhasDaTelaAncora @(Get-ChavesDaAncora @($l.linhas))) -Compress")
        self.assertEqual(len(tela), 2, tela)
        self.assertEqual(tela[0], "  titular  " + impressao(self.publica))
        for parte in ("linha 2", "\\u00a0", "\\u001e"):
            self.assertIn(parte, tela[1])
        self.assertNotIn(impressao(self.publica), tela[1])
        for cru in (chr(0xA0), chr(0x1E)):
            self.assertNotIn(cru, tela[1])
        # A tela do preparo usa essa função (o ramo interativo pede o UAC e não roda no ensaio).
        self.assertIn("Get-LinhasDaTelaAncora @($item.chaves_na_ancora)", PS1.read_text(encoding="utf-8"))
        # Lote s-fecho (s-ancora r2-1, defeito 3): o cabeçalho da tela diz que a linha estranha sai em outro formato.
        self.assertIn("A âncora já tem estas linhas (nome e impressão digital; a linha fora da forma, com o número e "
                      "por extenso).", PS1.read_text(encoding="utf-8"))


class AncoraComLigacao(_Base):
    """1.7.12, R2-ANCORA-2: com junção no caminho da âncora (a pasta base ou a da âncora), a etapa elevada protegia a
    junção, não a pasta onde o arquivo fica, e a sondagem olhava a junção. Agora a etapa recusa (código 2) antes de
    proteger ou gravar qualquer coisa, e a sondagem acusa a ligação. Sem UAC: Test-Elevado e Get-FundacaoQueContem são
    dublês, como no ensaio do código 7; as junções são de ensaio (`mklink /J`, sem administrador)."""

    def setUp(self):
        super().setUp()
        self.publica = gerar_chave(self.chave, SENHA_DE_ENSAIO)
        self.boa = ('titular namespaces="fundacao-decisao,fundacao-abertura,fundacao-copia" ' + self.publica
                    + "\r\n").encode("ascii")

    def etapa(self, esperada: str, reais: list, dubles: str = "") -> dict:
        """Roda a etapa elevada (com os dublês, mais os `dubles` do teste) e a sondagem; devolve código, erro, ações, se
        o SDDL das pastas reais ficou igual e os motivos da sondagem."""
        lista = ", ".join(f"'{p}'" for p in reais)
        return self.ps(
            "function Test-Elevado { $true }\nfunction Get-FundacaoQueContem([string] $Pasta) { $null }\n" + dubles +
            f"$Ancora = '{self.ancora}'; $Titular = 'titular'; $ChavePublica = '{self.chave}.pub'\n"
            f"$ImpressaoEsperada = '{impressao(self.publica)}'; $AncoraEsperada = '{esperada}'\n"
            f"$reais = @({lista}); $antes = @($reais | ForEach-Object {{ (Get-Acl -LiteralPath $_).Sddl }})\n"
            "$acoes = New-Object System.Collections.Generic.List[string]\n"
            "$r = Invoke-EtapaAncoraInterna $acoes\n"
            "$depois = @($reais | ForEach-Object { (Get-Acl -LiteralPath $_).Sddl })\n"
            "$s = Get-SondagemAncora $Ancora\n"
            "@{ codigo = $r.codigo; erro = $r.erro; acoes = @($acoes); acl_igual = (($antes -join '|') -ceq ($depois -join '|'))\n"
            "   motivos = @($s.motivos); protegida = $s.protegida } | ConvertTo-Json -Compress -Depth 4")

    def test_juncao_na_pasta_ou_na_base_recusa_sem_proteger_nem_gravar(self):
        base, pasta = self.ancora.parent.parent, self.ancora.parent
        alvo = self.base / "alvo"
        alvo.mkdir()
        (alvo / "allowed_signers").write_bytes(self.boa)
        base.mkdir(parents=True)
        criar_ligacao_dir(pasta, alvo)  # confianca -> uma pasta que esta conta controla
        antes = fotografia(alvo)
        d = self.etapa(hashlib.sha256(self.boa).hexdigest(), [str(base), str(alvo)])
        self.assertEqual((d["codigo"], d["acoes"], d["acl_igual"]), (2, [], True), d)
        self.assertIn("ligação", d["erro"])
        self.assertIn(str(pasta), d["erro"])
        self.assertEqual(fotografia(alvo), antes)
        self.assertFalse(d["protegida"])
        self.assertTrue(any("ligação" in m and str(pasta) in m for m in d["motivos"]), d["motivos"])
        # A base inteira como junção (FundacaoIA -> outra pasta com confianca\allowed_signers dentro).
        os.rmdir(pasta)  # tira só a junção; o alvo fica
        base.rmdir()
        alvo_base = self.base / "alvo-base"
        (alvo_base / "confianca").mkdir(parents=True)
        (alvo_base / "confianca" / "allowed_signers").write_bytes(self.boa)
        criar_ligacao_dir(base, alvo_base)
        antes = fotografia(alvo_base)
        d = self.etapa(hashlib.sha256(self.boa).hexdigest(), [str(alvo_base), str(alvo_base / "confianca")])
        self.assertEqual((d["codigo"], d["acoes"], d["acl_igual"]), (2, [], True), d)
        self.assertIn(str(base), d["erro"])
        self.assertEqual(fotografia(alvo_base), antes)
        self.assertTrue(any("ligação" in m and str(base) in m for m in d["motivos"]), d["motivos"])

    def test_juncao_quebrada_na_pasta_tambem_recusa(self):
        """A junção cujo alvo sumiu: Test-Path não a vê como pasta, e a etapa tentava criá-la; agora recusa igual."""
        base, pasta = self.ancora.parent.parent, self.ancora.parent
        base.mkdir(parents=True)
        sumiu = self.base / "sumiu"
        sumiu.mkdir()
        criar_ligacao_dir(pasta, sumiu)
        sumiu.rmdir()
        d = self.etapa("ausente", [str(base)])
        self.assertEqual((d["codigo"], d["acoes"], d["acl_igual"]), (2, [], True), d)
        self.assertIn(str(pasta), d["erro"])
        self.assertFalse(self.ancora.exists())

    def test_ligacao_posta_depois_da_conferencia_recusa_antes_de_gravar(self):
        """Revisão s-ancora r1-2, defeito 2: a recusa da ligação era conferir-e-depois-usar. Quem criou a base (a conta
        comum pode) troca a pasta da âncora por uma junção entre a conferência e a proteção; a etapa gravava a âncora
        pela junção, numa pasta que essa conta controla. Agora a etapa confere de novo depois de proteger cada pasta e
        antes de gravar: recusa (código 2) e não grava. Dublês: Set-AclProtegida faz a troca na chamada N (1, a base; 2,
        a pasta) e anota cada chamada nas ações, e Set-AclArquivoHerdada só anota (sem icacls). Lote s-fecho
        (s-ancora r2-1, defeito 1): depois da troca, nenhuma pasta mais é protegida (o número de chamadas é N); na
        chamada 1, a pasta trocada não aparece como protegida (é a reconferência depois de proteger a base que pega)."""
        base, pasta = self.ancora.parent.parent, self.ancora.parent
        for chamada in (1, 2):
            with self.subTest(chamada=chamada):
                pasta.mkdir(parents=True)  # a âncora ainda não existe: a etapa a criaria ('acrescentar')
                alvo = self.base / f"alvo-{chamada}"
                alvo.mkdir()
                dubles = (
                    "$script:chamadas = 0\n"
                    "function Set-AclProtegida { param([string] $Pasta, [switch] $SemDono)\n"
                    "    $acoes.Add(\"dublê: Set-AclProtegida em $Pasta\")\n"
                    f"    $script:chamadas++; if ($script:chamadas -eq {chamada}) {{\n"
                    f"        Rename-Item -LiteralPath '{pasta}' -NewName 'confianca-velha'\n"
                    f"        New-Item -ItemType Junction -Path '{pasta}' -Target '{alvo}' | Out-Null }} }}\n"
                    "function Set-AclArquivoHerdada { param([string] $Arquivo, [switch] $SemDono) }\n")
                try:
                    d = self.etapa("ausente", [], dubles)
                    self.assertEqual(d["codigo"], 2, d)
                    self.assertIn(str(pasta), d["erro"])
                    self.assertIn("não foi gravada", d["erro"])
                    self.assertEqual(list(alvo.iterdir()), [])
                    self.assertFalse(any("gravada" in a or "herdando" in a for a in d["acoes"]), d["acoes"])
                    protegidas = [a for a in d["acoes"] if a.startswith("dublê: Set-AclProtegida em ")]
                    self.assertEqual(len(protegidas), chamada, d["acoes"])  # depois da troca, nada mais é protegido
                    if chamada == 1:
                        self.assertFalse([a for a in d["acoes"] if a.startswith("dono Administradores e herança "
                                                                                "cortada: " + str(pasta))], d["acoes"])
                finally:
                    try:
                        os.rmdir(pasta)  # a junção (só o link; o alvo fica)
                    except OSError:
                        pass
                    shutil.rmtree(base, ignore_errors=True)

    def troca_na_reconferencia(self, depois_da: int, alvo: Path) -> dict:
        """Lote s-fecho (s-ancora r2-2, defeito 1): a etapa com a âncora ausente ('acrescentar'), Set-AclProtegida e
        Set-AclArquivoHerdada mudos (anotam a chamada nas ações), e a troca da pasta por uma junção feita por um dublê
        de Get-LigacaoNoCaminho logo DEPOIS da chamada número `depois_da` (1: a conferência de antes; 2 e 3: as de
        depois de proteger a base e a pasta; 4: a de antes de gravar). A troca entra entre duas reconferências, sem
        passar pela proteção."""
        pasta = self.ancora.parent
        pasta.mkdir(parents=True)
        dubles = (
            "$script:ligOriginal = ${function:Get-LigacaoNoCaminho}\n"
            "$script:ligChamadas = 0\n"
            "function Get-LigacaoNoCaminho([string[]] $Caminhos) {\n"
            "    $script:ligChamadas++; $r = & $script:ligOriginal $Caminhos\n"
            f"    if ($script:ligChamadas -eq {depois_da}) {{\n"
            f"        Rename-Item -LiteralPath '{pasta}' -NewName 'confianca-velha'\n"
            f"        New-Item -ItemType Junction -Path '{pasta}' -Target '{alvo}' | Out-Null }}\n"
            "    $r }\n"
            "function Set-AclProtegida { param([string] $Pasta, [switch] $SemDono)\n"
            "    $acoes.Add(\"dublê: Set-AclProtegida em $Pasta\") }\n"
            "function Set-AclArquivoHerdada { param([string] $Arquivo, [switch] $SemDono)\n"
            "    $acoes.Add(\"dublê: Set-AclArquivoHerdada em $Arquivo\") }\n")
        try:
            return self.etapa("ausente", [], dubles)
        finally:
            try:
                os.rmdir(pasta)  # a junção (só o link; o alvo fica)
            except OSError:
                pass

    def test_ligacao_posta_entre_a_protecao_e_a_gravacao_recusa_antes_de_gravar(self):
        """A troca entra depois da reconferência que segue a proteção da pasta e antes da de antes de gravar
        (`preparar-maquina.ps1`, a reconferência 'antes de gravar a âncora'): recusa (código 2), nada gravado no alvo da
        junção, nenhum ajuste de permissão do arquivo. Sem essa reconferência, a âncora seria gravada pela junção."""
        alvo = self.base / "alvo-gravar"
        alvo.mkdir()
        d = self.troca_na_reconferencia(3, alvo)
        self.assertEqual(d["codigo"], 2, d)
        self.assertIn("achada antes de gravar a âncora", d["erro"])
        self.assertIn("não foi gravada", d["erro"])
        self.assertEqual(list(alvo.iterdir()), [])
        self.assertFalse([a for a in d["acoes"] if "gravada" in a or "Set-AclArquivoHerdada" in a], d["acoes"])

    def test_ligacao_posta_depois_da_gravacao_recusa_antes_do_icacls(self):
        """A troca entra depois da reconferência de antes de gravar: a âncora é gravada pela junção, no alvo, e a
        reconferência de antes de ajustar as permissões do arquivo (a do `icacls`) pega: código 2, o texto diz que o
        arquivo não ficou protegido, e Set-AclArquivoHerdada não é chamada. Sem essa reconferência, a etapa ajustaria
        as permissões pela junção e terminaria com 0."""
        alvo = self.base / "alvo-icacls"
        alvo.mkdir()
        d = self.troca_na_reconferencia(4, alvo)
        self.assertEqual(d["codigo"], 2, d)
        self.assertIn("achada antes de ajustar as permissões do arquivo", d["erro"])
        self.assertIn("não ficou protegido", d["erro"])
        self.assertEqual([p.name for p in alvo.iterdir()], ["allowed_signers"])  # gravada pela junção (o que se vê)
        self.assertFalse([a for a in d["acoes"] if "Set-AclArquivoHerdada" in a or "herdando" in a], d["acoes"])

    def test_arquivo_da_ancora_como_ligacao_recusa(self):
        """Revisões s-ancora r1-1 (defeito 3) e r1-2 (defeito 5): o próprio arquivo como ligação. Esta conta não cria link
        simbólico sem o modo de desenvolvedor: o dublê de Test-LigacaoSemSeguir acusa só o arquivo e prova que a etapa o
        confere também (o link de verdade está no teste seguinte, pulado onde não dá para criar)."""
        self.ancora.parent.mkdir(parents=True)
        self.ancora.write_bytes(self.boa)
        antes = fotografia(self.ancora.parent)
        dubles = ("function Test-LigacaoSemSeguir([string] $Caminho) {\n"
                  f"    if ($Caminho -eq '{self.ancora}') {{ \"$Caminho é uma ligação (junção ou link simbólico)\" }} }}\n")
        d = self.etapa(hashlib.sha256(self.boa).hexdigest(), [str(self.ancora.parent.parent), str(self.ancora.parent)],
                       dubles)
        self.assertEqual((d["codigo"], d["acoes"], d["acl_igual"]), (2, [], True), d)
        self.assertIn(str(self.ancora), d["erro"])
        self.assertEqual(fotografia(self.ancora.parent), antes)

    @unittest.skipUnless(PODE_CRIAR_LINK, "esta conta não cria link simbólico de arquivo (sem o modo de desenvolvedor)")
    def test_arquivo_da_ancora_como_link_simbolico_de_verdade_recusa(self):
        alvo = self.base / "alvo" / "allowed_signers"
        alvo.parent.mkdir()
        alvo.write_bytes(self.boa)
        self.ancora.parent.mkdir(parents=True)
        os.symlink(alvo, self.ancora)
        d = self.etapa(hashlib.sha256(self.boa).hexdigest(), [str(self.ancora.parent.parent), str(self.ancora.parent)])
        self.assertEqual((d["codigo"], d["acoes"], d["acl_igual"]), (2, [], True), d)
        self.assertIn(str(self.ancora), d["erro"])
        self.assertEqual(alvo.read_bytes(), self.boa)
        self.assertTrue(any("ligação" in m and str(self.ancora) in m for m in d["motivos"]), d["motivos"])

    def test_erro_ao_conferir_a_ligacao_falha_fechada(self):
        """Revisão s-ancora r1-2, defeito 4: o catch tratava qualquer erro do GetAttributes (acesso negado, caminho
        inválido) como "não é ligação": falha aberta. Agora só o caminho ausente vale como "não é"; outro erro (aqui,
        caractere inválido no caminho) conta como ligação, com o porquê. O teste chama só Test-LigacaoSemSeguir; que a
        etapa recuse com esse texto vem de ela tratar todo porquê como ligação (lote s-fecho, s-ancora r2-1 defeito 2)."""
        d = self.ps(f"$aus = Test-LigacaoSemSeguir '{self.base / 'nao-existe' / 'x'}'\n"
                    f"$aus2 = Test-LigacaoSemSeguir '{self.base / 'nao-existe'}'\n"
                    "$inv = Test-LigacaoSemSeguir 'C:\\x\\a|b'\n"
                    "@{ ausente = [bool]$aus; ausente2 = [bool]$aus2; invalido = [bool]$inv; texto = [string]$inv } | "
                    "ConvertTo-Json -Compress")
        self.assertEqual((d["ausente"], d["ausente2"], d["invalido"]), (False, False, True), d)
        self.assertIn("não deu para conferir", d["texto"])


class Interpretador(_Base):
    """Auditoria Codex Security da 1.7.6, #3: o python.exe que roda o ajudante (e os hooks das sessões do Windows) é
    conferido antes de rodar: o próprio python.exe, sem ligação no caminho, assinado pela Python Software
    Foundation e sem escrita para qualquer conta comum. A conferência não executa nada."""

    def conferir(self, caminho) -> dict:
        return self.ps(f"Test-Interpretador -Caminho '{caminho}' | ConvertTo-Json -Compress -Depth 4")

    def copia_do_python(self) -> Path:
        """Cópia do python.exe que roda os testes (a assinatura vai junto) numa pasta só desta conta."""
        pasta = self.base / "py-copia"
        pasta.mkdir()
        shutil.copy2(sys.executable, pasta / "python.exe")
        return pasta / "python.exe"

    def test_python_oficial_e_aceito(self):
        dados = self.conferir(self.copia_do_python())
        self.assertEqual(dados["Motivos"], [], dados)
        self.assertEqual(dados["Assinante"], "Python Software Foundation")
        self.assertEqual(dados["Versao"], "3.12.10")
        self.assertEqual(dados["CertificadoThumbprint"], "DE01DAAE82D04F466A576E178F6B07A839238953")
        self.assertRegex(dados["Sha256"], r"^[0-9a-f]{64}$")

    def test_python_sem_assinatura_e_recusado_sem_rodar(self):
        falso = self.python_falso()
        dados = self.conferir(falso)
        self.assertTrue(any("assinatura" in m for m in dados["Motivos"]), dados)
        self.assertFalse((falso.parent / "executado.txt").exists())

    def test_pasta_gravavel_por_qualquer_conta_e_recusada(self):
        exe = self.copia_do_python()
        subprocess.run(["icacls", str(exe.parent), "/grant", "*S-1-5-11:(OI)(CI)M"], check=True, capture_output=True,
                       timeout=60)  # Usuários autenticados: o clássico C:\Python3xx, herdado da raiz do disco
        dados = self.conferir(exe)
        self.assertTrue(any("S-1-5-11" in m for m in dados["Motivos"]), dados)

    def test_ligacao_no_caminho_e_recusada(self):
        exe = self.copia_do_python()
        ligada = self.base / "ligada"
        criar_ligacao_dir(ligada, exe.parent)
        dados = self.conferir(ligada / "python.exe")
        self.assertTrue(any("ligação" in m for m in dados["Motivos"]), dados)

    def test_outro_nome_ou_caminho_relativo_e_recusado(self):
        exe = self.copia_do_python()
        outro = exe.with_name("pythonw-falso.exe")
        shutil.copy2(exe, outro)
        for caminho in (outro, "python.exe"):
            with self.subTest(caminho=str(caminho)):
                self.assertTrue(self.conferir(caminho)["Motivos"])

    def test_sem_python_informado_so_sai_interpretador_conferido(self):
        dados = self.ps("$r = Find-Python -Indicado ''\n"
                        "@{ achou = [bool]($r -and $r.Caminho); motivos = @(if ($r) { $r.Motivos }); "
                        "assinante = $(if ($r) { $r.Assinante }); origem = $(if ($r) { $r.Origem }) } | "
                        "ConvertTo-Json -Compress")
        if dados["achou"]:  # depende da máquina: instalação registrada ou no PATH
            self.assertEqual(dados["motivos"], [], dados)
            self.assertEqual(dados["assinante"], "Python Software Foundation")
            self.assertIn(dados["origem"], ("registro do Windows (HKLM)", "registro do Windows (HKCU)", "PATH"))

    def test_fonte_nao_le_o_interpretador_do_perfil(self):
        texto = PS1.read_text(encoding="utf-8-sig")
        escolha = texto[texto.index("function Get-SshKeygen"):texto.index("function Invoke-Ajudante")]
        self.assertIn("function Find-Python", escolha)
        self.assertNotIn("settings.json", escolha)
        self.assertNotIn("ConvertFrom-Json", escolha)


@unittest.skipUnless(ELEVADO, "só num processo elevado: a recusa do script quando roda como administrador")
class Elevado(_Base):
    def test_rodar_elevado_e_recusado_sem_escrever(self):
        antes = fotografia(self.raiz)
        p, _rel = self.rodar("-SemUAC", "-Projeto", "caso-real")
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn("PowerShell comum", p.stdout + p.stderr)
        self.assertEqual(fotografia(self.raiz), antes)


@unittest.skipIf(ELEVADO, "as provas de ACL sem administrador não valem num processo elevado")
class AclSemTrocaDeDono(_Base):
    """Reproduz a volta do `/reset`: herança cortada e só leitura para Usuários, mas o dono ainda é o usuário."""

    def setUp(self):
        super().setUp()
        self.ancora.parent.mkdir(parents=True)
        self.ancora.write_text("x\n", encoding="ascii", newline="\n")
        base, pasta = self.ancora.parent.parent, self.ancora.parent
        self.sondagem = self.ps(
            f"Set-AclProtegida -Pasta '{base}' -SemDono; Set-AclProtegida -Pasta '{pasta}' -SemDono\n"
            f"Set-AclArquivoHerdada -Arquivo '{self.ancora}' -SemDono\n"
            f"Get-SondagemAncora -Ancora '{self.ancora}' | ConvertTo-Json -Compress -Depth 6")

    def test_escrita_fechada_mas_o_dono_ainda_troca_as_permissoes(self):
        s = self.sondagem
        self.assertFalse(s["arquivo"]["direitos"]["GENERIC_WRITE"])
        self.assertFalse(s["pasta"]["direitos"]["ADD_FILE"])
        self.assertFalse(s["pasta"]["direitos"]["DELETE_CHILD"])
        self.assertTrue(s["pasta"]["heranca_cortada"])
        self.assertTrue(s["base"]["heranca_cortada"])
        self.assertTrue(s["arquivo"]["direitos"]["WRITE_DAC"])
        self.assertFalse(s["protegida"])
        self.assertTrue(any("dono" in m for m in s["motivos"]))

    def test_arquivo_herda_da_pasta_sem_regra_de_heranca_e_continua_legivel(self):
        dados = self.ps(f"$acl = Get-Acl -LiteralPath '{self.ancora}'\n"
                        "@{ protegido = $acl.AreAccessRulesProtected; "
                        "explicitas = @($acl.Access | Where-Object { -not $_.IsInherited }).Count; "
                        "com_heranca = @($acl.Access | Where-Object { [int]$_.InheritanceFlags -ne 0 }).Count; "
                        f"texto = [IO.File]::ReadAllText('{self.ancora}') }} | ConvertTo-Json -Compress")
        self.assertEqual((dados["protegido"], dados["explicitas"], dados["com_heranca"]), (False, 0, 0))
        self.assertEqual(dados["texto"], "x\n")


class Fonte(unittest.TestCase):
    def test_script_em_utf8_com_bom(self):
        self.assertTrue(PS1.read_bytes().startswith(b"\xef\xbb\xbf"))  # o PowerShell 5.1 lê sem BOM como ANSI

    def test_script_nunca_recebe_nem_repassa_senha(self):
        texto = PS1.read_text(encoding="utf-8-sig")
        self.assertNotRegex(texto, r"(?<![\w-])-N\b")
        for proibido in ("Read-Host", "ConvertTo-SecureString", "-AsSecureString"):
            self.assertNotIn(proibido, texto)


    def test_host_sem_falso_positivo_na_varredura_de_segredos_do_pacote(self):
        """A montagem da transferência recusa o pacote com `senha|token|... = '<8 ou mais caracteres>'`; em 2026-10-21
        o campo com o estado da senha da chave no relatório, com o valor 'presente', parou a liberação da 1.6.0."""
        padrao = re.compile(r"(?i)\b(?:password|senha|passwd|secret|api[_-]?key|token)\s*[:=]\s*['\"][^'\"\s]{8,}['\"]")
        arquivos = [a for a in (SKILL / "assets" / "host").rglob("*") if a.is_file() and a.suffix != ".pyc"]
        arquivos += sorted((SKILL / "scripts" / "tests").glob("test_host_*.py"))
        for arq in arquivos:
            with self.subTest(arquivo=arq.name):
                self.assertIsNone(padrao.search(arq.read_text(encoding="utf-8-sig")))


if __name__ == "__main__":
    unittest.main()
