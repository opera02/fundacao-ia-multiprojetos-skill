"""1.7.13: o registro do hook `modo_sem_perguntas.py` no preparo do host e no perfil do projeto no Ubuntu.

O hook em si é provado em `test_hooks_1713_modo_sem_perguntas.py`. Aqui:
- o perfil que o modelo gera o registra no evento PermissionRequest (matcher `Bash`, `python3 -I -B`, sem bloquear),
  só no Ubuntu, e continua sem ligar o modo (DECISAO-010: o titular o liga na sessão);
- o preparo o trata como os outros hooks do perfil (copiado pelo roteiro do Windows, conferido e fixado no Ubuntu), e
  o canário usa a mesma lista;
- o perfil com regra `ask`, com `defaultMode`, com outro hook de PermissionRequest, com `excludedCommands` ou sem o
  sandbox é recusado: são as travas de que a resposta automática do hook depende;
- o relatório do preparo diz ao titular o que o modo faz e avisa quando o Claude Code fixado não é de versão medida.

Só biblioteca padrão; nenhum arquivo do host é lido ou alterado.
"""

from __future__ import annotations

import importlib.util
import json
import re
import runpy
import unittest
from pathlib import Path

from apoio import SCRIPTS, SKILL
from test_host_perfis import carregar

HOOK = "modo_sem_perguntas.py"
RAIZ = "/mnt/e/Fundacao Exemplo"
ALVO = RAIZ + "/.claude/hooks/" + HOOK
GRUPO = {"matcher": "Bash", "hooks": [{
    "type": "command", "command": "/usr/bin/python3", "args": ["-I", "-B", ALVO], "timeout": 10,
    "onFailure": "continue", "statusMessage": "modo_sem_perguntas: só responde com o modo sem perguntas ligado"}]}
OUTROS = ["lab-a", "lab-b"]


def perfil_de_ensaio(m) -> dict:
    return m.perfil_wsl(raiz=r"E:\Fundacao Exemplo", projeto="caso-real",
                        perfil_windows=r"C:\Perfis\titular.PC-EXEMPLO", outros_projetos=OUTROS)


class Registro(unittest.TestCase):
    def setUp(self):
        self.m = carregar()
        self.perfil = perfil_de_ensaio(self.m)

    def test_listas_do_preparo(self):
        m = self.m
        self.assertIn(HOOK, m.HOOKS_WSL)  # conferido na raiz e fixado no hashes.json do projeto, como os outros
        self.assertIn(HOOK, m.HOOKS)  # o preparar-maquina.ps1 o copia para <raiz>/.claude/hooks
        self.assertNotIn(HOOK, m.HOOKS_WINDOWS)  # o perfil do Windows não o registra
        self.assertIn(HOOK, m.HOOKS_QUE_NAO_BLOQUEIAM)  # falha dele é "não decide": a pergunta aparece
        do_evento = [g for g in m.GANCHOS_WSL if g[0] == "PermissionRequest"]
        self.assertEqual(do_evento, [("PermissionRequest", "Bash", HOOK)])
        self.assertEqual([g for g in m.GANCHOS_WSL if g[2] == HOOK], do_evento)
        self.assertEqual(set(m.MARCADOR_DO_HOOK), set(m.HOOKS))
        self.assertEqual(len(set(m.MARCADOR_DO_HOOK.values())), len(m.MARCADOR_DO_HOOK))
        self.assertTrue(set(m.HOOKS_WSL) | set(m.HOOKS_WINDOWS) <= set(m.HOOKS))

    def test_versoes_medidas_iguais_as_do_hook(self):
        """O aviso do preparo e a decisão do hook falam das mesmas versões: mude as duas listas juntas."""
        hook = runpy.run_path(str(SKILL / "assets" / "hooks" / HOOK), run_name="modo_sem_perguntas_teste")
        self.assertIsInstance(self.m.MODO_SEM_PERGUNTAS_MEDIDO, tuple)
        self.assertEqual(sorted(self.m.MODO_SEM_PERGUNTAS_MEDIDO), sorted(hook["VERSOES_MEDIDAS"]))
        self.assertTrue(self.m.MODO_SEM_PERGUNTAS_MEDIDO)

    def test_perfil_do_ubuntu_registra_o_hook_sem_bloquear(self):
        self.assertEqual(self.perfil["hooks"]["PermissionRequest"], [GRUPO])
        self.assertEqual(self.m.conferir_perfil_wsl(self.perfil, RAIZ), [])
        self.assertEqual(self.m.conferir_perfil_wsl(self.perfil, RAIZ, projeto="caso-real", outros_projetos=OUTROS), [])
        self.assertNotIn("{{", self.m.texto_json(self.perfil))

    def test_perfil_continua_sem_ligar_o_modo_e_com_o_que_segura_os_comandos(self):
        """DECISAO-010, item 1: o modo fica disponível pela opção do lançador e desligado; quem liga é o titular. E o
        que vale com ele ligado continua no perfil: sandbox obrigatório, sem saída dele, leitura fora barrada."""
        texto = self.m.texto_json(self.perfil)
        for proibido in ("bypassPermissions", "defaultMode", "dangerously", "disableBypassPermissionsMode"):
            self.assertNotIn(proibido, texto)
        permissoes, sandbox = self.perfil["permissions"], self.perfil["sandbox"]
        self.assertNotIn("ask", permissoes)
        self.assertIs(permissoes["blockReadsOutsideWorkingDirectories"], True)
        self.assertIs(sandbox["enabled"], True)
        self.assertIs(sandbox["failIfUnavailable"], True)
        self.assertIs(sandbox["allowUnsandboxedCommands"], False)
        self.assertNotIn("excludedCommands", sandbox)

    def test_perfil_do_windows_nao_registra(self):
        win = self.m.perfil_windows(raiz=r"E:\Fundacao Exemplo", python=r"C:\Py\python.exe")
        self.assertNotIn("PermissionRequest", win["hooks"])
        self.assertNotIn("modo_sem_perguntas", self.m.texto_json(win))


class Travas(unittest.TestCase):
    """O hook responde "pode" sem saber qual pergunta chegou (o Claude Code não a entrega). Por isso o perfil em que
    ele está registrado não pode trazer outra fonte de pergunta nem outro respondedor, e tem de manter o que segura os
    comandos quando ninguém pergunta."""

    def setUp(self):
        self.m = carregar()
        self.perfil = perfil_de_ensaio(self.m)

    def conferir(self, mudanca) -> list:
        perfil = json.loads(json.dumps(self.perfil))
        mudanca(perfil)
        return self.m.conferir_perfil_wsl(perfil, RAIZ, projeto="caso-real", outros_projetos=OUTROS)

    def test_enfraquecimentos_sao_acusados_pelo_nome(self):
        def pedidos(p):
            return p["hooks"]["PermissionRequest"]

        def gancho(p):
            return pedidos(p)[0]["hooks"][0]

        alheio = {"type": "command", "command": "/tmp/x"}
        casos = {  # nome: (mudança, trecho que tem de aparecer num dos problemas)
            "regra ask": (lambda p: p["permissions"].update(ask=["Bash(git push:*)"]), "permissions.ask"),
            "regra ask vazia": (lambda p: p["permissions"].update(ask=[]), "permissions.ask"),
            "modo ligado pelo perfil": (lambda p: p["permissions"].update(defaultMode="bypassPermissions"),
                                        "permissions.defaultMode"),
            "outro respondedor, em outro grupo": (lambda p: pedidos(p).append({"matcher": "*", "hooks": [alheio]}),
                                                  "hooks.PermissionRequest"),
            "outro respondedor, no mesmo grupo": (lambda p: pedidos(p)[0]["hooks"].append(alheio),
                                                  "hooks.PermissionRequest"),
            "o hook duas vezes": (lambda p: pedidos(p).append(json.loads(json.dumps(pedidos(p)[0]))),
                                  "hooks.PermissionRequest"),
            "hook trocado": (lambda p: gancho(p).update(args=["-I", "-B", "/tmp/x.py"]), "hooks.PermissionRequest"),
            "python trocado": (lambda p: gancho(p).update(command="/bin/true"), "hooks.PermissionRequest"),
            "para todas as ferramentas": (lambda p: pedidos(p)[0].update(matcher="*"), "hooks.PermissionRequest"),
            "bloqueando": (lambda p: gancho(p).update(onFailure="block"), "modo_sem_perguntas.py"),
            "tirado": (lambda p: p["hooks"].pop("PermissionRequest"), "modo_sem_perguntas.py"),
            "prazo trocado": (lambda p: gancho(p).update(timeout=600), "perfil diferente"),
            "comando fora do sandbox por exceção": (lambda p: p["sandbox"].update(excludedCommands=["git"]),
                                                    "excludedCommands"),
            "sandbox desligado": (lambda p: p["sandbox"].update(enabled=False), "sandbox desligado"),
            "sandbox opcional": (lambda p: p["sandbox"].update(failIfUnavailable=False), "sandbox desligado"),
            "saída do sandbox permitida": (lambda p: p["sandbox"].update(allowUnsandboxedCommands=True),
                                           "allowUnsandboxedCommands"),
            "leitura fora liberada": (lambda p: p["permissions"].update(blockReadsOutsideWorkingDirectories=False),
                                      "blockReadsOutsideWorkingDirectories"),
        }
        for nome, (mudanca, trecho) in casos.items():
            with self.subTest(nome):
                problemas = self.conferir(mudanca)
                self.assertTrue(any(trecho in p for p in problemas), problemas)

    def test_o_modelo_com_regra_ask_nao_gera_perfil(self):
        """As travas valem também ao gerar: um modelo alterado não vira perfil."""
        for chave, valor in (("ask", ["Bash(git push:*)"]), ("defaultMode", "bypassPermissions")):
            with self.subTest(chave):
                modelo = self.m.ler_modelo(self.m.MODELO_WSL)
                modelo["permissions"][chave] = valor
                with self.assertRaises(ValueError) as ctx:
                    self.m.perfil_wsl(raiz=r"E:\Fundacao Exemplo", projeto="caso-real", modelo=modelo,
                                      perfil_windows=r"C:\Perfis\titular.PC-EXEMPLO", outros_projetos=OUTROS)
                self.assertIn("permissions." + chave, str(ctx.exception))


class RelatorioDoPreparo(unittest.TestCase):
    def avisos(self, versao) -> list:
        m = carregar()
        claude = {} if versao is None else {"versao": versao, "sha256": "ab" * 32, "origem_hash": "ensaio"}
        plano = {"raiz_wsl": RAIZ, "projeto": "caso-real", "area": Path("/etc/fundacao-ia/x"),
                 "bin": Path("/usr/local/bin"), "plugins": [], "seccomp": {"instalado": True},
                 "aberturas": {"valida": False, "motivo": "m", "versao": None, "rede": [], "webfetch": [],
                               "websearch": False},
                 "canario": {"aprovado": True, "motivo": "canário aprovado", "arquivo": "/x", "forma": "drvfs:/mnt/e"},
                 "hashes": {"arvores": {}, "ferramentas": "Bash", "claude": claude}}
        if versao is None:
            del plano["hashes"]["claude"]
        return [a for a in m._relatorio(plano, {}, simular=True)["avisos"] if "modo sem perguntas" in a]

    def test_na_versao_medida_diz_o_que_o_modo_faz_e_o_que_ele_nao_e(self):
        m = carregar()
        for versao in m.MODO_SEM_PERGUNTAS_MEDIDO:
            with self.subTest(versao):
                avisos = self.avisos(versao)
                self.assertEqual(len(avisos), 1, avisos)
                for trecho in ("Shift+Tab", "leitura fora da pasta do projeto", "rm, rmdir", "fora do sandbox",
                               "não é filtro de comando destrutivo", "regras de negação",
                               "roda sem perguntar parte dos comandos que apagam",
                               # revisão de segurança da 1.7.13 (A3), medida f-ask: o limite dito a quem liga o modo
                               "regra de perguntar sempre (ask) criada na sessão"):
                    self.assertIn(trecho, avisos[0])
                self.assertNotIn("volta a perguntar", avisos[0])
                # Bancada B2-apagar (03/12/2026): o próprio modo roda rmdir e rm -f sem pergunta; o aviso não pode
                # prometer que rm e rmdir "continuam perguntando".
                self.assertNotIn("continuam perguntando", avisos[0])

    def test_em_versao_nao_medida_avisa_que_o_modo_volta_a_perguntar(self):
        m = carregar()
        for versao in ("2.1.302", "2.1.317", "9.9.9", None):
            with self.subTest(versao):
                self.assertNotIn(versao, m.MODO_SEM_PERGUNTAS_MEDIDO)
                avisos = self.avisos(versao)
                self.assertEqual(len(avisos), 1, avisos)
                self.assertIn("volta a perguntar", avisos[0])
                self.assertIn(versao or "versão não informada", avisos[0])
                for medida in m.MODO_SEM_PERGUNTAS_MEDIDO:
                    self.assertIn(medida, avisos[0])


class RoteirosECanario(unittest.TestCase):
    def test_roteiro_do_windows_copia_os_hooks_do_preparo(self):
        """O preparar-maquina.ps1 copia para <raiz>/.claude/hooks a lista HOOKS do preparo, o hook novo inclusive: sem
        ele na raiz, o preparo do Ubuntu para ("rode o preparar-maquina.ps1 no Windows")."""
        texto = (SKILL / "assets" / "host" / "windows" / "preparar-maquina.ps1").read_text(encoding="utf-8-sig")
        achado = re.search(r"^\$HOOKS = @\(([^)]*)\)", texto, re.M)
        self.assertIsNotNone(achado)
        nomes = re.findall(r"'([^']+)'", achado.group(1))
        self.assertEqual(sorted(nomes), sorted(carregar().HOOKS))
        self.assertEqual(len(nomes), len(set(nomes)))

    def test_canario_usa_os_hooks_do_perfil(self):
        """O canário copia para a base fictícia os hooks que o perfil gerado registra: a mesma lista, na mesma ordem."""
        spec = importlib.util.spec_from_file_location("ensaio_isolamento_1713", SCRIPTS / "ensaio_isolamento_wsl.py")
        ensaio = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ensaio)
        self.assertEqual(tuple(ensaio.HOOKS_DO_PERFIL), tuple(carregar().HOOKS_WSL))


if __name__ == "__main__":
    unittest.main()
