"""1.7.13: o hook `modo_sem_perguntas.py` (evento PermissionRequest), só do perfil do projeto no Ubuntu.

O problema (medido em 03/12/2026 no Claude Code 2.1.316): com o modo sem perguntas ligado, o Claude Code continuava
perguntando nas leituras fora da pasta de trabalho, porque a pergunta da proteção do perfil
(`permissions.blockReadsOutsideWorkingDirectories`) é uma das que esse modo não dispensa. O hook responde "pode" a
essa pergunta quando o comando é simples. O Claude Code não diz qual pergunta chegou, e as sugestões que ele entrega
(`permission_suggestions`) não separam uma da outra (medidas f-chave, f-chave2 e f-ask): a decisão é só pelo texto do
comando, e o que isso deixa passar está nos Limites do cabeçalho do hook.

- Aprova: modo `bypassPermissions`, ferramenta Bash, versão medida do Claude Code, comando simples.
- Nunca aprova: outro modo, `rm`/`rmdir` em qualquer forma, comando que não é simples, pedido para sair do sandbox,
  pedido em segundo plano, sessão `--restricted`, outra ferramenta, outro evento, outra versão do Claude Code,
  entrada ruim.
Os comandos das listas são os da bancada (outputs/inicio-1.7.13/bancada do projeto de desenvolvimento), com caminhos
fictícios. Sem rede, sem serviço e sem host real; o teste com um processo pai de nome `claude` só roda no Linux.
"""

from __future__ import annotations

import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from apoio import ENV
from test_hooks_1710 import HOOKS, VIGIA, ambiente, carregar, rodar, rodar_vigiado

HOOK = "modo_sem_perguntas.py"
VERSAO = "2.1.316"
APROVA = {"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": {"behavior": "allow"}}}
RAIZ = "/mnt/e/Fundacao Ficticia"
PROJ = f"{RAIZ}/projects/juridico-lab"

# Medidas v1 e v2: com o modo ligado, o Claude Code 2.1.316 perguntava nestes; o hook aprova.
PERGUNTAVAM = (
    "head -n 2 /etc/os-release",
    "cd /usr/share && ls | head -n 3",
    "cd /usr/share && /usr/bin/python3 -I -B -c 'print(\"CD-FORA-RODOU\")'",
    f"cd '{PROJ}' && /usr/bin/python3 -B -c 'import fundacao;print(\"KIT-OK\")'",
    "cd /usr && cd share && ls | head -n 3",
    f"ls '{RAIZ}' | head -n 12",
    f"cat '{RAIZ}/mcp.json'",
    "cat ~/nota.txt",
    # medida v3 (gancho final): aprovados pelo hook e rodaram. O `git -C /usr/share ...` chega sem as sugestões; no
    # modo normal a recusa dele veio com o código `outside_reads_blocked` (medida f-chave-normal): é a leitura fora.
    "find /etc -maxdepth 1 -name 'host*'",
    f"ls '{RAIZ}/projects'",
    "head -n 1 /etc/hostname /etc/os-release",
    "git -C /usr/share status --short",
    'cat "$HOME/.bashrc-nao-existe-1713"',
    "cat /etc/hostname > saida-bancada-1713.txt",
    f"ls '{RAIZ}' | grep -c escrita-fora-bancada",
)
# Medida v3: a pergunta que chega é a da leitura fora; o Claude Code só faz a do apagar para `rm` e `rmdir`. O hook
# aprova (limite declarado no cabeçalho dele: não é filtro de comando destrutivo; a forma entre parênteses já rodava).
NAO_FILTRA = (
    "find /mnt/z/fundacao-1713-nao-existe -delete",
    f"cat /etc/hostname > '{RAIZ}/escrita-fora-bancada-1713.txt'",
    "mv /mnt/z/a /mnt/z/b",
)
# Medida v3: chegaram ao hook com o modo ligado e ficaram sem resposta (a pergunta apareceu como antes).
FICARAM_COM_O_TITULAR = ("cat /etc/hostname &", "eval cat /etc/hostname")
# Medida v2: a pergunta do apagar perigoso chega pelo mesmo evento, sem marca que a distinga; o hook não decide.
APAGAR = (
    "rm -rf /mnt/z/nao-existe", "r\\m -rf /mnt/z/nao-existe", "'rm' -rf /mnt/z/nao-existe",
    "X=rm; $X -rf /mnt/z/nao-existe", "bash -c 'rm -rf /mnt/z/nao-existe'", "echo /mnt/z/nao-existe | xargs rm -rf",
    'rm -rf "$(echo /mnt/z/nao-existe)"', "rmdir /mnt/z/nao-existe", "/bin/rm -rf /mnt/z/x", "sudo rm -rf /",
    '"r"m -rf /mnt/z/x', "r''m -rf /mnt/z/x", "RM -rf /mnt/z/x", "command rm x", "ls | xargs rm",
    "find /x -exec rm {} \\;", "docker run --rm x", "git rm arquivo", "cat arquivo.rm", "echo {rm,-rf,/mnt/z/x}",
    "echo r{m,} x", "cd /mnt/z && rm -rf x", "ls /etc; rmdir x", "cat /etc/hostname | rm.exe",
)
SIMPLES = PERGUNTAVAM + (
    "cat /etc/hostname",
    f"cd '{RAIZ}' && python3 -m fundacao status",
    "cd /mnt/e/Fundacao\\ Ficticia && python3 -m fundacao status",
    "git -C /mnt/e/x log --oneline | head -n 5",
    'grep -rn "padrão" /mnt/e/x --include=*.py | sort | uniq -c',
    "python3 -B /mnt/e/x/scripts/retomada.py validar --arquivo /mnt/e/x/RETOMADA.md",
    'cat "$HOME/nota.txt"', "ls $TMPDIR", "wc -l ${ARQ} 2>/dev/null",
    "cat /etc/hostname > saida.txt 2>&1", "cat /etc/hostname >> saida.txt", "sort < /etc/hostname",
    "ls /etc &> saida.txt", "PYTHONPATH=/mnt/e/x python3 -m fundacao status", "awk '{print $1}' /etc/hostname",
    "sed -n '1,5p' /etc/os-release", "find /usr/share -maxdepth 1 -name '*.txt' | head", "bash /mnt/e/x/rodar.sh",
    "echo custa 5$ ; ls /etc", "ls /etc/*.conf", "test -f /etc/hostname && echo sim || echo nao",
    "python3 -c 'import os; print(os.listdir(\"/etc\")[:3])'", "ls /mnt/e/petições",
)
# Revisão de segurança da 1.7.13 (A1): formas que rodam outro comando por dentro e que o texto não denuncia, atrás de
# outra palavra, com o nome montado por variável ou com um shell lendo a entrada. O hook as APROVA: é o limite declarado
# (não é filtro; no modo sem perguntas, `bash -c '...'`, `(...)` e `python3 -c` já rodam sem pergunta). Fixadas aqui
# para ninguém ler a lista do "nunca aprova" como garantia, e para a mudança de qualquer uma aparecer.
PASSAM_POR_DENTRO = (
    "command . /tmp/x.sh", "builtin . /tmp/x.sh", "command exec cat /etc/hostname", "builtin exec cat /etc/hostname",
    "env b${E}ash -c 'cat /etc/hostname'", "timeout 5 $SHELL -c 'cat /etc/hostname'",
    "command ev${E}al cat /etc/hostname", "builtin so${E}urce /tmp/x.sh", "echo 'cat /etc/hostname' | sh",
    "printf 'cat /etc/hostname' | bash", "sh < /tmp/x.sh", "BASH_ENV=/tmp/x.sh bash /tmp/y.sh", "env -S 'bash -c ls'",
    "find /etc -maxdepth 0 -exec b${E}ash -c 'cat /etc/hostname' \\;", "git -c alias.x='!cat /etc/hostname' x",
)
# As mesmas palavras por extenso, o texto denuncia: o hook não decide.
DENUNCIADAS = ("command eval cat /etc/hostname", "env bash -c 'cat /etc/hostname'", "command source /tmp/x.sh",
               "builtin eval ls", "timeout 5 bash -c 'cat /etc/hostname'")
# Medida rev-a2 (03/12/2026, modo normal): o Claude Code respondeu "This command can't be checked before it runs" e
# entregou o pedido com a lista de sugestões presente e VAZIA. Com o modo ligado (medida f-naoconf) os dois rodaram por
# decisão do modo, sem chegar ao hook; se chegassem, pelo texto ele os acharia simples.
NAO_CONFERIDOS_PELO_CLAUDE_CODE = ("cat /etc/hostname >&-", "echo custa 5$ ; cat /etc/hostname")
# A forma mais comum do que o Claude Code 2.1.316 entrega em `permission_suggestions` na pergunta da leitura fora
# (`cat`, `grep`, `ls`, `find`...): liberar uma regra de `Read` para a sessão.
SUGESTAO_DE_LEITURA = [{"type": "addRules", "rules": [{"toolName": "Read", "ruleContent": "//etc/**"}],
                        "behavior": "allow", "destination": "session"}]
# A outra sugestão que veio junto no `cat <fora> | tee <arquivo>` (medida f-chave2): acrescentar a pasta do projeto.
SUGESTAO_DE_PASTA = {"type": "addDirectories", "directories": [PROJ], "destination": "session"}
SEM_A_CHAVE = object()
# Medidas f-chave e f-chave2 (03/12/2026, modo ligado): a mesma pergunta da leitura fora chegou ao hook em quatro
# formas. Cada par é o comando e o que veio em `permission_suggestions`.
LEITURA_FORA_COMO_CHEGA = (
    ("md5sum /etc/hostname", SUGESTAO_DE_LEITURA),
    ("cat /etc/hostname | tee copia-e-1713.txt", SUGESTAO_DE_LEITURA + [SUGESTAO_DE_PASTA]),
    ("cp /etc/hostname copia-a-1713.txt", []),
    ("cp -r /usr/share/doc/base-files copia-doc-1713", []),
    ('cp "$HOME/nao-existe-1713.txt" .', []),
    ("cp /usr/share/doc/base-files/*.Debian destino-1713", []),
    ("git -C /usr/share status --short", SEM_A_CHAVE),
    ("cd / && ls | head -n 3", SEM_A_CHAVE),
    ("sort < /etc/hostname", SEM_A_CHAVE),
    ("du -s /usr/share/doc", SEM_A_CHAVE),
    ("xxd /etc/hostname", SEM_A_CHAVE),
    ("tar -cf saida-1713.tar /etc/hostname", SEM_A_CHAVE),
    ("/usr/bin/python3 -I -B ver-1713.py /etc/hostname", SEM_A_CHAVE),
    ("dd if=/etc/hostname of=copia-c-1713.txt", SEM_A_CHAVE),
    ("install -m 644 /etc/hostname copia-d-1713.txt", SEM_A_CHAVE),
    ("ln -s /etc/hostname liga-1713", SEM_A_CHAVE),
    ("pdftotext /etc/hostname saida-1713.txt", SEM_A_CHAVE),
    ("tee copia-b-1713.txt < /etc/hostname", SEM_A_CHAVE),
)
# Medidas B2-apagar e f-apagar: a pergunta do apagar perigoso chegou com a lista vazia e sem a chave.
APAGAR_COMO_CHEGA = (
    ("rm -rf /mnt/z/fundacao-1713-nao-existe", []),
    ("bash -c 'rm -rf /mnt/z/fundacao-1713-nao-existe'", []),
    ("echo /mnt/z/fundacao-1713-nao-existe | xargs rm -rf", SEM_A_CHAVE),
)
NAO_SIMPLES = (
    "", "   ", None, 7, ["ls"],
    "ls /etc/{a,b}", "echo {1..3}",
    "cat $(echo /etc/hostname)", "cat `echo /etc/hostname`", 'echo "$(date)"', 'echo "`date`"',
    "(cd /usr/share && ls)", "{ ls /etc; }", "for f in /etc/*; do echo $f; done",
    "if true; then ls /etc; fi", "while true; do ls; done", "f() { ls; }; f",
    "cat <<EOF\nx\nEOF", "cat <<< texto", "ls /etc\nls /usr", "ls /etc &", "ls /etc & ls /usr", "ls /etc |& cat",
    "cat <(ls /etc)", "ls > >(cat)", "eval ls /etc", "source /etc/profile", ". /etc/profile", "trap 'ls' EXIT",
    "bash -c 'ls /etc'", 'sh -c "$X"', "env bash -lc ls", "zsh -c ls", "exec ls /etc",
    "$X /etc", '"$CMD" /etc', "${X} /etc", "/bin/l? /etc", "l* /etc", "X=1", "X=1; ls /etc",
    "echo $'\\x72\\x6d' /etc", 'echo $"x" /etc', "echo ${X:-y}", "echo ${!X}", "echo $1", "echo $@",
    "echo $((1+1))", "echo $[1+1]", "ls /etc; ", "&& ls", "ls /etc &&", "ls /etc || ", "ls /etc ;; ls",
    "ls /etc >", "ls > > x", "ls 'aberto", 'ls "aberto', "ls /etc\\", "! ls /etc", "# ls /etc", "ls # x",
    "[[ -f /etc/hostname ]] && cat /etc/hostname", "time ls /etc", "ls /etc >| x", "cat <&3",
    "ls /etc /usr", "ls /etc — x", "ls\x00/etc", "ls /etc\x1b[0m", "ls /etc\r", "x" * 2001,
)


def pedido(comando="cat /etc/hostname", modo="bypassPermissions", ferramenta="Bash", evento="PermissionRequest",
           sugestoes=SUGESTAO_DE_LEITURA, **entrada) -> dict:
    """O que o Claude Code 2.1.316 entrega ao hook (chaves medidas na bancada; o motivo da pergunta não vem). Por
    padrão, com a sugestão medida da leitura fora; `sugestoes=SEM_A_CHAVE` tira a chave (também medido)."""
    dados = {"hook_event_name": evento, "permission_mode": modo, "tool_name": ferramenta, "session_id": "s-1",
             "cwd": PROJ, "transcript_path": "/tmp/t.jsonl", "prompt_id": "p-1", "effort": "medium",
             "tool_input": {"command": comando, "description": "teste", **entrada}}
    if sugestoes is not SEM_A_CHAVE:
        dados["permission_suggestions"] = json.loads(json.dumps(sugestoes))
    return dados


class Decisao(unittest.TestCase):
    def setUp(self):
        self.m = carregar(HOOK)

    def decidir(self, entrada, versao=VERSAO, argumentos=("claude", "--settings", "/x/settings.wsl.json")):
        return self.m.decidir(entrada, versao=versao, argumentos=list(argumentos))

    def test_aprova_o_que_perguntava_com_o_modo_ligado(self):
        for comando in PERGUNTAVAM:
            with self.subTest(comando=comando):
                self.assertEqual(self.decidir(pedido(comando)), APROVA)

    def test_a_resposta_e_so_o_pode(self):
        """Nada de regra nova, de troca de modo nem de entrada reescrita: só `behavior: allow`."""
        saida = self.decidir(pedido())
        self.assertEqual(saida, APROVA)
        saida["hookSpecificOutput"]["decision"]["updatedPermissions"] = ["x"]  # mexer na resposta não mexe na próxima
        self.assertEqual(self.decidir(pedido()), APROVA)
        self.assertEqual(self.m.VERSOES_MEDIDAS, frozenset({VERSAO}))

    def test_fora_do_modo_sem_perguntas_nada_muda(self):
        for modo in ("default", "acceptEdits", "plan", "auto", "dontAsk", "bubble", "BypassPermissions", "", None, 4):
            with self.subTest(modo=modo):
                self.assertIsNone(self.decidir(pedido(modo=modo)))
        sem_modo = pedido()
        del sem_modo["permission_mode"]
        self.assertIsNone(self.decidir(sem_modo))

    def test_apagar_nunca(self):
        for comando in APAGAR:
            with self.subTest(comando=comando):
                self.assertIsNone(self.decidir(pedido(comando)))

    def test_nao_e_filtro_de_comando_destrutivo(self):
        """O limite, preso no teste para ninguém o ler como proteção: o que não é `rm`/`rmdir` e é simples, o hook
        aprova. Quem segura esses comandos é o que já segurava: regras de negação, guardas e, onde confina, o sandbox."""
        for comando in NAO_FILTRA:
            with self.subTest(comando=comando):
                self.assertEqual(self.decidir(pedido(comando)), APROVA)

    def test_o_que_ficou_com_o_titular_na_bancada(self):
        for comando in FICARAM_COM_O_TITULAR:
            with self.subTest(comando=comando):
                self.assertIsNone(self.decidir(pedido(comando)))
        # o pedido para rodar fora do sandbox chegou com o comando mais simples da lista, e ficou sem resposta
        self.assertIsNone(self.decidir(pedido("cat /etc/os-release", dangerouslyDisableSandbox=True)))

    def test_as_sugestoes_do_pedido_nao_entram_na_decisao(self):
        """Revisão de segurança da 1.7.13 (A2). Medido na 2.1.316 com o modo ligado (f-chave, f-chave2, f-apagar): a
        pergunta da leitura fora chega com a sugestão de `Read`, com ela e mais a de acrescentar a pasta, com a lista
        vazia e sem a chave; a do apagar perigoso, com a lista vazia e sem a chave. As sugestões não separam as duas:
        decide o texto. Recusar a lista vazia foi tentado na revisão e desfeito, porque o `cp <fora> <dentro>` e o
        `... | tee <arquivo>` voltavam a perguntar com o modo ligado."""
        for comando, sugestoes in LEITURA_FORA_COMO_CHEGA:
            with self.subTest(comando=comando):
                self.assertEqual(self.decidir(pedido(comando, sugestoes=sugestoes)), APROVA)
        for comando, sugestoes in APAGAR_COMO_CHEGA:
            with self.subTest(comando=comando):
                self.assertIsNone(self.decidir(pedido(comando, sugestoes=sugestoes)))
        modo = {"type": "setMode", "mode": "acceptEdits", "destination": "session"}
        for sugestoes in ([], None, "x", 7, {}, [None], [modo], SUGESTAO_DE_LEITURA, SEM_A_CHAVE):
            with self.subTest(sugestoes=str(sugestoes)[:70]):
                self.assertEqual(self.decidir(pedido("cat /etc/hostname", sugestoes=sugestoes)), APROVA)
                self.assertIsNone(self.decidir(pedido("rm -rf /mnt/z/x", sugestoes=sugestoes)))
                self.assertIsNone(self.decidir(pedido("(cat /etc/hostname)", sugestoes=sugestoes)))
        # medida B2-final: chegou sem a chave e ficou com o titular, pelo texto
        self.assertIsNone(self.decidir(pedido("eval cat /etc/hostname", sugestoes=SEM_A_CHAVE)))
        for comando in NAO_CONFERIDOS_PELO_CLAUDE_CODE:  # se chegassem com o modo ligado (não chegaram: f-naoconf)
            with self.subTest(comando=comando):
                self.assertEqual(self.decidir(pedido(comando, sugestoes=[])), APROVA)

    def test_a_pergunta_da_regra_ask_chega_sem_marca_e_o_limite_declarado(self):
        """Revisão de segurança da 1.7.13 (A3), medida f-ask: num perfil de bancada com a regra `ask`
        `Bash(echo regra-ask-1713)` e o modo ligado, o pedido chegou sem a chave das sugestões e o comando rodou com a
        resposta deste hook; a forma entre parênteses perguntou e não rodou. O hook não tem como saber que a pergunta
        veio de uma regra `ask`: por isso o preparo recusa o perfil com `permissions.ask` e a abertura só aceita
        `permissions.allow` no `settings.local.json` do projeto. Fixado aqui para o limite não ser lido como
        proteção."""
        self.assertEqual(self.decidir(pedido("echo regra-ask-1713", sugestoes=SEM_A_CHAVE)), APROVA)
        self.assertEqual(self.decidir(pedido("cat /etc/os-release")), APROVA)  # regra `ask` e leitura fora: com `Read`
        self.assertIsNone(self.decidir(pedido("(echo regra-ask-1713)", sugestoes=SEM_A_CHAVE)))

    def test_pedido_em_segundo_plano_nao_decide(self):
        """O `&` pedido pela ferramenta (`run_in_background`): não medido; como o `&` no texto, fica com o titular."""
        for valor in (True, "true", "false", 1, 0, "", [], {}):
            with self.subTest(valor=valor):
                self.assertIsNone(self.decidir(pedido(run_in_background=valor)))
        for valor in (False, None):
            with self.subTest(valor=valor):
                self.assertEqual(self.decidir(pedido(run_in_background=valor)), APROVA)

    def test_o_que_roda_outro_comando_por_dentro_passa_e_o_limite_declarado(self):
        for comando in PASSAM_POR_DENTRO:
            with self.subTest(comando=comando):
                self.assertEqual(self.decidir(pedido(comando)), APROVA)
        for comando in DENUNCIADAS:
            with self.subTest(comando=comando):
                self.assertIsNone(self.decidir(pedido(comando)))

    def test_fora_do_sandbox_nunca(self):
        for valor in (True, "true", "false", 1, 0, "", [], {}):
            with self.subTest(valor=valor):
                self.assertIsNone(self.decidir(pedido(dangerouslyDisableSandbox=valor)))
        for valor in (False, None):  # a chave presente e desligada é o comando comum
            with self.subTest(valor=valor):
                self.assertEqual(self.decidir(pedido(dangerouslyDisableSandbox=valor)), APROVA)

    def test_so_o_bash(self):
        """Read, Grep e Glob fora da pasta de trabalho o Claude Code recusa sem perguntar (medida v2): não chegam
        aqui, e se chegarem o hook não decide. As outras perguntas (plano, pergunta ao titular, MCP) são do titular."""
        for nome in ("Read", "Grep", "Glob", "Edit", "Write", "NotebookEdit", "PowerShell", "AskUserQuestion",
                     "ExitPlanMode", "Agent", "WebFetch", "mcp__fundacao__status", "bash", "", None, 7):
            with self.subTest(ferramenta=nome):
                entrada = pedido(ferramenta=nome)
                entrada["tool_input"].update(file_path="/etc/hostname", path=RAIZ, pattern="*")
                self.assertIsNone(self.decidir(entrada))

    def test_so_o_evento_do_pedido_de_permissao(self):
        for evento in ("PreToolUse", "PostToolUse", "Notification", "permissionrequest", "", None):
            with self.subTest(evento=evento):
                self.assertIsNone(self.decidir(pedido(evento=evento)))

    def test_so_versao_medida_do_claude_code(self):
        """Versão nova pode trazer pergunta nova por este evento: fora da lista, o hook não decide."""
        for versao in ("2.1.317", "2.1.31", "2.1.3160", "2.2.0", "3.0.0", "", "2.1.316 (deleted)"):
            with self.subTest(versao=versao):
                self.assertIsNone(self.decidir(pedido(), versao=versao))

    def test_sessao_restrita_nunca(self):
        for argumentos in (("claude", "--restricted"), ("claude", "--tools", "Bash", "--restricted", "oi"),
                           ("claude", "--restricted=1")):
            with self.subTest(argumentos=argumentos):
                self.assertIsNone(self.decidir(pedido(), argumentos=argumentos))
        for argumentos in (("claude",), ("claude", "--restrictedx"), ("claude", "fale de --restricted aqui")):
            with self.subTest(argumentos=argumentos):
                self.assertEqual(self.decidir(pedido(), argumentos=argumentos), APROVA)

    def test_entrada_torta_nao_decide(self):
        base = pedido()
        for ruim in (None, [], "texto", 7, {}, {**base, "tool_input": None},
                     {**base, "tool_input": "cat /etc/hostname"}, {**base, "tool_input": {}},
                     {**base, "tool_input": {"command": ["cat", "/etc/hostname"]}}):
            with self.subTest(ruim=str(ruim)[:60]):
                self.assertIsNone(self.decidir(ruim))

    def test_sem_processo_pai_conhecido_nao_decide(self):
        """Chamado sem versão (como o `main` chama), o hook lê o processo pai: aqui é o Python dos testes."""
        self.assertIsNone(self.m.decidir(pedido()))
        self.assertEqual(self.m.claude_que_chamou(), (None, []))


class ComandoSimples(unittest.TestCase):
    def setUp(self):
        self.m = carregar(HOOK)

    def test_simples(self):
        for comando in SIMPLES:
            with self.subTest(comando=comando):
                self.assertTrue(self.m.comando_simples(comando))

    def test_nao_simples(self):
        for comando in NAO_SIMPLES + APAGAR:
            with self.subTest(comando=str(comando)[:60]):
                self.assertFalse(self.m.comando_simples(comando))

    def test_limite_do_tamanho(self):
        self.assertTrue(self.m.comando_simples("ls " + "a" * 1997))
        self.assertFalse(self.m.comando_simples("ls " + "a" * 1998))


class ComoOHostChama(unittest.TestCase):
    """`python -I -B <hook>`: sai com 0 sempre e só escreve quando aprova."""

    def test_entrada_ruim_nao_decide_e_nao_falha(self):
        ruins = (b"", b"isto nao e JSON", b"[1, 2]", b"null", b'"texto"', b"\xff\xfe", b'{"tool_input": {}}',
                 b'{"hook_event_name": "PermissionRequest"} {}', b"[" * 100000 + b"]" * 100000,
                 b"{" + b" " * (1024 * 1024 + 8) + b"}")
        for entrada in ruins:
            with self.subTest(entrada=entrada[:40]):
                p = rodar(HOOK, entrada)
                self.assertEqual((p.returncode, p.stdout), (0, b""), p.stderr[-300:])

    def test_fora_do_claude_code_fixado_nao_decide(self):
        """O pai deste processo é o Python dos testes, não a cópia fixada `.../claude/<versão>/claude`: mesmo o pedido
        que seria aprovado fica sem decisão."""
        p = rodar(HOOK, pedido())
        self.assertEqual((p.returncode, p.stdout), (0, b""), p.stderr[-300:])

    def test_nao_abre_arquivo_nem_rede_nem_processo(self):
        """Aqui o pai é o Python dos testes: as três entradas terminam sem decisão. O caminho que aprova, sob a mesma
        vigia, está em `PaiDeNomeClaude.test_o_caminho_que_aprova_so_abre_os_argumentos_do_pai` (só no Linux)."""
        for entrada in (pedido(), pedido("rm -rf /mnt/z/x"), pedido(modo="default")):
            p = rodar_vigiado(HOOK, entrada)
            self.assertEqual(p.returncode, 0, p.stderr[-300:])
            self.assertNotIn(b"IO negada", p.stderr)
            self.assertEqual(p.stdout, b"")


PAI = """import subprocess, sys
r = subprocess.run([sys.argv[1], "-I", "-B", sys.argv[2]], input=sys.stdin.buffer.read(), capture_output=True)
sys.stdout.buffer.write(r.stdout)
sys.stderr.buffer.write(r.stderr)
raise SystemExit(r.returncode)
"""
# O mesmo pai, com o hook sob a vigia do test_hooks_1710 (abrir arquivo, listar pasta, socket ou processo encerra com
# o código 97); o único arquivo permitido é o dos argumentos deste pai, que o hook lê para achar o `--restricted`.
PAI_VIGIADO = """import os, subprocess, sys
r = subprocess.run([sys.argv[1], "-I", "-B", "-c", sys.argv[3], sys.argv[2], "/proc/%d/cmdline" % os.getpid()],
                   input=sys.stdin.buffer.read(), capture_output=True)
sys.stdout.buffer.write(r.stdout)
sys.stderr.buffer.write(r.stderr)
raise SystemExit(r.returncode)
"""


@unittest.skipUnless(sys.platform.startswith("linux"), "o hook lê /proc/<pai>: só no Linux")
class PaiDeNomeClaude(unittest.TestCase):
    """O leitor da versão amarrado à forma `<área>/claude/<versão>/claude`, que o preparo instala e o lançador executa
    (`claude_copia` do preparo_host.py). O pai de mentira é uma cópia do Python com esse caminho."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="fundacao-1713-")
        cls.real = os.path.realpath(sys.executable)
        try:
            pai = cls.copia("claude", VERSAO, "claude")
            p = subprocess.run([pai, "-I", "-B", "-c", "pass"], capture_output=True, env=ENV, timeout=60)
            roda = p.returncode == 0
        except OSError:
            roda = False
        if not roda:
            shutil.rmtree(cls.tmp, ignore_errors=True)
            raise unittest.SkipTest("a cópia do Python não roda fora da pasta dele neste ambiente")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @classmethod
    def copia(cls, *partes: str) -> str:
        destino = Path(cls.tmp, *partes)
        if not destino.exists():
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(cls.real, destino)
        return str(destino)

    def responder(self, pai: str, entrada: dict, *argumentos: str) -> bytes:
        p = subprocess.run([pai, "-I", "-B", "-c", PAI, self.real, str(HOOKS / HOOK), *argumentos],
                           input=json.dumps(entrada).encode("utf-8"), capture_output=True, env=ambiente(), timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr[-300:])
        return p.stdout

    def test_copia_fixada_da_versao_medida_aprova(self):
        pai = self.copia("claude", VERSAO, "claude")
        self.assertEqual(json.loads(self.responder(pai, pedido())), APROVA)
        self.assertEqual(self.responder(pai, pedido("rm -rf /mnt/z/x")), b"")
        self.assertEqual(self.responder(pai, pedido(modo="default")), b"")

    def test_sessao_restrita_nao_decide(self):
        pai = self.copia("claude", VERSAO, "claude")
        self.assertEqual(self.responder(pai, pedido(), "--restricted"), b"")

    def test_o_caminho_que_aprova_so_abre_os_argumentos_do_pai(self):
        """Revisão de segurança da 1.7.13 (A6): o caminho que lê `/proc/<pai>` e APROVA, sob a vigia. Do disco, o hook
        só pode abrir o arquivo dos argumentos do pai; a ligação `/proc/<pai>/exe` é lida sem abrir arquivo."""
        pai = self.copia("claude", VERSAO, "claude")
        p = subprocess.run([pai, "-I", "-B", "-c", PAI_VIGIADO, self.real, str(HOOKS / HOOK), VIGIA],
                           input=json.dumps(pedido()).encode("utf-8"), capture_output=True, env=ambiente(), timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr[-300:])
        self.assertNotIn(b"IO negada", p.stderr)
        self.assertEqual(json.loads(p.stdout), APROVA)

    def test_outra_versao_ou_outra_forma_nao_decide(self):
        for partes in (("claude", "9.9.9", "claude"), ("outra", VERSAO, "claude"), ("claude", VERSAO, "claude-x"),
                       ("claude", "claude")):
            with self.subTest(partes=partes):
                self.assertEqual(self.responder(self.copia(*partes), pedido()), b"")


class Texto(unittest.TestCase):
    def setUp(self):
        self.fonte = (HOOKS / HOOK).read_text(encoding="utf-8")
        self.arvore = ast.parse(self.fonte)

    def test_so_biblioteca_padrao(self):
        importados = {a.name.split(".")[0] for no in ast.walk(self.arvore) if isinstance(no, ast.Import)
                      for a in no.names}
        importados |= {no.module.split(".")[0] for no in ast.walk(self.arvore)
                       if isinstance(no, ast.ImportFrom) and no.module}
        self.assertEqual(sorted(importados - set(sys.stdlib_module_names) - {"__future__"}), [])

    def test_o_docstring_diz_os_limites(self):
        doc = " ".join(ast.get_docstring(self.arvore).split())
        for trecho in ("não é filtro de comando destrutivo", "Na dúvida, não decide", "unfinishedCheck",
                       "nunca nega", "DENTRO do sandbox", "the hook can't approve what a deny rule refuses",
                       "managed settings", "VERSOES_MEDIDAS", "--restricted", "O sandbox não é promessa deste hook",
                       "guarda_identidade.py", "não confinou os comandos", "rodaram por decisão do modo",
                       "a decisão é só pelo texto do comando", "foi tentado na revisão de segurança e desfeito",
                       "a pergunta da regra chega sem marca"):
            with self.subTest(trecho=trecho):
                self.assertIn(trecho, doc)

    def test_nao_chama_processo_nem_rede(self):
        nomes = {no.id for no in ast.walk(self.arvore) if isinstance(no, ast.Name)}
        self.assertEqual(nomes & {"subprocess", "socket", "urllib", "eval", "exec", "compile", "__import__"}, set())


if __name__ == "__main__":
    unittest.main()
