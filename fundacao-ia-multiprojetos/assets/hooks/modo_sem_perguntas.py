#!/usr/bin/env python3
"""Hook PermissionRequest do modo sem perguntas no Ubuntu (1.7.13).

Registro (HOST, só no perfil WSL de projeto): evento `PermissionRequest`, matcher `Bash`, `/usr/bin/python3 -I -B
<hook>`, `onFailure: continue`. O Claude Code chama este hook quando vai PERGUNTAR ao titular se uma chamada pode
rodar. A resposta "pode" dispensa a pergunta; sem resposta, a pergunta aparece como sempre. Este hook nunca nega e nunca
muda regra, modo nem entrada da ferramenta.

Por que existe (medido em 03/12/2026 no Claude Code 2.1.316; bancada e leitura dos bytes em outputs/inicio-1.7.13): o
perfil do projeto liga `permissions.blockReadsOutsideWorkingDirectories`, e a pergunta dessa proteção é uma das que o
modo sem perguntas (`bypassPermissions`, que o titular liga com Shift+Tab) NÃO dispensa. Por isso `cd <fora da pasta>
&& ...`, `ls <raiz>`, `cat /etc/...` e o `cd <pasta> && python3 -c ...` continuavam perguntando com o modo ligado (o
`python3 -c ...` sozinho, sem ler fora, já rodava pelo modo). A mesma leitura
entre parênteses já rodava sem pergunta (o Claude Code não decompõe essa forma e a deixa ao sandbox): no modo sem
perguntas a pergunta não era barreira, só interrupção. Read, Grep e Glob fora da pasta de trabalho não chegam aqui: o
Claude Code os recusa sem perguntar, e isso não muda.

Perguntas do Bash que sobrevivem ao modo sem perguntas na 2.1.316 (tabela `bypassImmune` e função de decisão, lidas
nos bytes) e o que este hook faz com cada uma:
- leitura fora da pasta de trabalho (`outsideReadsBlocked`): APROVA, se o comando for simples (abaixo);
- apagar perigoso (`dangerousRemoval`: `rm` e `rmdir` e, pelos bytes lidos, também o comando que o Claude Code não
  consegue ler para fazer essa conferência): nunca quando o texto cita `rm` ou `rmdir`, em qualquer lugar; a forma sem
  essas palavras no texto está nos Limites;
- rodar fora do sandbox (`dangerouslyDisableSandbox`): nunca;
- sessão `--restricted`: nunca (o lançador da fundação não a usa; conferido nos argumentos do processo pai);
- regra `ask` de configuração: o perfil da fundação não tem nenhuma (o preparo recusa o perfil com `permissions.ask`
  enquanto este hook estiver registrado) e o `settings.local.json` do projeto só pode ter `permissions.allow`; a regra
  criada depois da abertura está nos Limites;
- conferência que não terminou (`unfinishedCheck`, falha interna do Claude Code): não se distingue; ver Limites.
O Claude Code não diz ao hook qual pergunta chegou, e as sugestões que ele entrega (`permission_suggestions`) não
separam uma da outra. Medido em 03/12/2026 (medidas f-chave, f-chave2, f-ask e B2-apagar): a pergunta da leitura fora
chega com a sugestão de liberar regra de `Read` (`cat`, `grep`, `ls`, `find`...), com essa sugestão e mais a de
acrescentar a pasta (`cat <fora> | tee <arquivo>`), com a lista vazia (`cp <fora> <dentro>`) e sem a chave (`git -C
<fora>`, `cd / && ...`, `sort < <fora>`, `du`, `tar`, `dd`, `install`, `ln -s`, programa que ele não conhece); a do
apagar perigoso, com a lista vazia (`rm -rf <pasta no topo de uma unidade>`) e sem a chave (`... | xargs rm -rf`); a
da regra `ask`, sem a chave. Por isso a decisão é só pelo texto do comando.

O que aprova, e só isto: evento `PermissionRequest`, ferramenta `Bash`, modo `bypassPermissions`, versão do Claude Code
em VERSOES_MEDIDAS, sem `--restricted`, sem `dangerouslyDisableSandbox`, sem `run_in_background`, e o comando é
SIMPLES: uma linha, palavras e aspas comuns, `$NOME`, `&&`, `||`, `;`, `|` e redirecionamento. O comando aprovado
continua DENTRO do sandbox do Claude Code, como qualquer outro (este hook nunca aprova o pedido de sair dele, e o
perfil tem `allowUnsandboxedCommands: false`), e as regras de negação e os guardas PreToolUse valem antes, em qualquer
modo: o `guarda_identidade.py` nega o comando que cita outro projeto, sobe até ele com `..` ou percorre a raiz, e este
hook não aprova o que uma regra nega (documentação dos hooks, PermissionRequest: "the hook can't approve what a deny
rule refuses").

O que NUNCA aprova (a pergunta aparece como antes):
- fora do modo sem perguntas: no modo normal nada muda;
- comando com `rm` ou `rmdir` em qualquer lugar do texto, com ou sem aspas e barras;
- comando que não é simples: substituição `$(...)` ou crase, parênteses, chaves, laço, `if`, função, documento
  embutido `<<`, mais de uma linha, `&` de segundo plano (medida 3: `cat /etc/hostname &` chega aqui com a pergunta
  da leitura fora e fica com o titular; `(...)`, `bash -c '...'` e `cat $(...)` nem perguntam, o modo já os roda);
- `eval`, `source` e `trap` escritos por extenso, em qualquer posição; `.`, `exec` e as palavras de controle como
  PRIMEIRA palavra de um comando; um shell escrito por extenso e seguido de opção (`bash -c ...`); nome de comando
  calculado (`$X ...`) ou com curinga na primeira palavra; expansão por chaves (`{a,b}`); aspas `$'...'`. É uma lista
  de formas do texto, não uma garantia: ver o primeiro dos Limites;
- pedido em segundo plano (`run_in_background` na entrada da ferramenta), como o `&` no texto: não medido;
- qualquer outra ferramenta (Read, Edit, Write, AskUserQuestion, ExitPlanMode, MCP...), entrada ilegível ou erro.
Na dúvida, não decide. Falha deste hook também é "não decide" (`onFailure: continue`).

Limites (honestidade):
- Isto não é filtro de comando destrutivo. No modo sem perguntas o titular escolheu não ver os comandos antes; o que
  segura é o que já segurava: regras de negação, guardas, sandbox e a lista de ferramentas. Para todo comando que este
  hook aprova, a forma entre parênteses já rodava sem pergunta nesse modo. Exemplo medido (medida 3): `find
  /mnt/z/<pasta que não existe> -delete` foi aprovado; a pergunta era a da leitura fora, não a do apagar, que o Claude
  Code faz para `rm` e `rmdir`. A lista do "nunca aprova" olha o texto palavra por palavra e não alcança o que roda
  outro comando por dentro: atrás de `command`, `builtin`, `env`, `timeout`, `find -exec` ou `git -c alias...`, com o
  nome montado por variável (`b${E}ash -c`, `$SHELL -c`), ou com um shell lendo a entrada ou um arquivo (`... | sh`,
  `sh < arquivo`, `bash arquivo.sh`), o comando é aprovado (15 formas fixadas no teste; revisão de segurança, A1).
- "A forma entre parênteses já rodava sem pergunta" foi medido com a raiz em `/mnt/<letra>`, sem login e com o sandbox
  ligado; pelos bytes lidos, depende do estado do Claude Code (sandbox ligado, entre outros). O controle é o próprio
  comando: com o modo ligado, `(cat /etc/hostname)` roda sem pergunta; se perguntar, a premissa não vale ali.
- O apagar perigoso sem `rm` no texto. Pelos bytes lidos, o Claude Code também levanta essa pergunta quando não
  consegue ler o comando ("This command could not be checked for dangerous rm operations"). Se ela chegar para um
  comando simples e sem `rm`/`rmdir` no texto, é aprovada. Não reproduzido: os nove comandos de forma incomum da medida
  rev-a2 não a levantaram (dois deles deram "This command can't be checked before it runs" no modo normal e, com o modo
  ligado, rodaram por decisão do modo, sem chegar aqui: medida f-naoconf). Recusar o pedido de lista vazia, a forma
  medida dessa pergunta, foi tentado na revisão de segurança e desfeito: o `cp <fora> <dentro>` chega igual (medida
  f-chave) e voltaria a perguntar. Para apagar com `rm` sem a palavra no texto, o comando teria de montá-la ao rodar, e
  essa forma o modo já roda sem pergunta (`X=rm; $X -rf ...`, abaixo).
- Regra `ask`. Medido num perfil de bancada com `permissions.ask` (medida f-ask): com o modo ligado, a pergunta da
  regra chega sem marca e este hook a aprova quando o comando é simples (`echo <texto da regra>` rodou); a forma entre
  parênteses do mesmo comando perguntou e não rodou. Por isso as travas do preparo e da abertura (acima). A regra `ask`
  criada depois da abertura (pelo `/permissions` da sessão) não passa por elas: enquanto o modo estiver ligado, este
  hook responde por ela nos comandos simples. Não medido: se o `/permissions` deste perfil cria a regra e onde a grava.
- O sandbox não é promessa deste hook. Com a raiz em `/mnt/<letra>` ele não confinou os comandos (achado de 31/10/2026,
  `references/seguranca-isolamento.md` §8; repetido na medida 3: a gravação fora do projeto fictício chegou ao disco com
  este hook e, sem ele, na forma entre parênteses). Nessa forma de raiz, com o modo sem perguntas ligado, a separação
  entre projetos é a das regras de negação e dos guardas, como já era antes deste hook. O `guarda_identidade.py` lê o
  texto do comando: não vê o caminho montado em tempo de execução. Medida rev-a5 (03/12/2026, base fictícia em
  `/mnt/e`): com o caminho montado assim, a pasta de outro projeto e a de estado apareceram VAZIAS para o comando, e o
  que ele gravou nelas não chegou ao disco, igual na forma direta (aprovada por este hook) e entre parênteses (que
  roda pelo modo). O mecanismo não foi isolado, e não é promessa.
- A análise do texto é mais ampla que a do Claude Code para `rm`/`rmdir` (qualquer menção recusa), não mais esperta.
- `rm` e `rmdir`: este hook não responde por eles, mas o modo sem perguntas roda sozinho os que o Claude Code não trata
  como apagar perigoso. Medida B2-apagar (03/12/2026, alvos que não existem): `rm -rf` de pasta no topo de uma unidade
  e `bash -c 'rm -rf ...'` pediram aprovação; `rm -f` de um arquivo, `rmdir` de pasta no topo de uma unidade e
  `X=rm; $X -rf ...` rodaram por decisão do modo, sem passar por aqui.
- `unfinishedCheck`: se a segunda conferência do Claude Code falhar por erro interno num comando simples e sem `rm`, a
  pergunta "the permission check did not finish" chega aqui sem marca que a distinga e é aprovada. As regras de negação
  já passaram pela primeira conferência, e os guardas PreToolUse já rodaram.
- Regra `ask` em managed settings (`/etc/claude-code`): este hook não a enxerga; o preparo fixa e mostra essas
  configurações ao titular.
- Versão do Claude Code fora de VERSOES_MEDIDAS: não decide (uma versão nova pode trazer pergunta nova por este
  evento; a lista só cresce depois de repetidas a bancada e a leitura da tabela).
Só biblioteca padrão; do disco lê só /proc/<pai>/exe (ligação) e /proc/<pai>/cmdline.
"""

from __future__ import annotations

import json
import os
import re
import sys

EVENTO = "PermissionRequest"
MODO = "bypassPermissions"
VERSOES_MEDIDAS = frozenset({"2.1.316"})  # onde a bancada do modo sem perguntas foi feita (outputs/inicio-1.7.13)
APROVA = {"hookSpecificOutput": {"hookEventName": EVENTO, "decision": {"behavior": "allow"}}}

LIMITE_ENTRADA = 1024 * 1024
LIMITE_COMANDO = 2000
LIMITE_ARGUMENTOS = 256 * 1024
SESSAO_RESTRITA = "--restricted"  # a sessão em que o Claude Code confina mais: aqui o hook não decide
VERSAO = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+\Z")
NOME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
ATRIBUICAO = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\+?=")
# `rm` e `rmdir` como palavra, sem olhar a caixa: antes e depois, nada de letra, número ou `_`. Mais larga que a do
# Claude Code 2.1.316 (lida nos bytes: `(?:^|[^\w.-]|\$\{[^{}:-]*:?-)rm(?:dir)?(?:\.exe)?(?![\w.-])`): aqui `--rm`,
# `x.rm` e `rm.exe` também recusam.
REMOCAO = re.compile(r"(?<![A-Za-z0-9_])rm(?:dir)?(?![A-Za-z0-9_])", re.IGNORECASE)
CHAVES = re.compile(r"\{[^\s]*(?:,|\.\.)")  # expansão por chaves, como o Claude Code a procura (`{a,b}`, `{1..3}`)
PALAVRA_LIVRE = frozenset("_@%+=:,./~^-")  # caracteres de palavra sem significado para o shell
CURINGAS = frozenset("*?[]")
SHELLS = frozenset({"sh", "bash", "zsh", "dash", "ksh", "fish", "csh", "tcsh", "ash", "busybox"})
# Em qualquer posição do comando: rodam texto como comando.
ESCONDEM = frozenset({"eval", "source", "trap"})
# Como nome do comando: controle de fluxo e formas que o Claude Code não decompõe.
CONTROLE = frozenset({"if", "then", "else", "elif", "fi", "for", "while", "until", "do", "done", "case", "esac",
                      "select", "function", "time", "coproc", "exec", ".", "[[", "((", "{", "}", "!"})


class Recusa(Exception):
    """O comando não é da forma simples: o hook não decide."""


def claude_que_chamou() -> tuple:
    """(versão, argumentos) do Claude Code que chamou este hook. O lançador roda a cópia fixada
    `<área>/claude/<versão>/claude` (hash conferido antes), e o hook é filho direto dela (registro com `command` e
    `args`, sem shell). Fora dessa forma, ou sem conseguir ler os argumentos: (None, [])."""
    pai = os.getppid()
    try:
        partes = os.readlink(f"/proc/{pai}/exe").split("/")
        if len(partes) < 4 or partes[-1] != "claude" or partes[-3] != "claude" or not VERSAO.match(partes[-2]):
            return None, []
        with open(f"/proc/{pai}/cmdline", "rb") as fh:
            bruto = fh.read(LIMITE_ARGUMENTOS + 1)
    except (OSError, ValueError):
        return None, []
    if not bruto or len(bruto) > LIMITE_ARGUMENTOS:
        return None, []
    return partes[-2], bruto.decode("utf-8", "replace").split("\x00")


def sessao_restrita(argumentos) -> bool:
    return any(a == SESSAO_RESTRITA or a.startswith(SESSAO_RESTRITA + "=") for a in argumentos if isinstance(a, str))


# ------------------------------------------------------------------ o comando simples do Bash
def _cifrao(texto: str, i: int, entre_aspas: bool) -> int:
    """`$NOME` ou `${NOME}` a partir de texto[i] == "$": devolve o índice depois da expansão. Cifrão literal (antes de
    espaço, `/`, fim ou do fecho das aspas duplas) devolve i + 1. Qualquer outra forma (`$(`, `${x:-y}`, `$'`, `$"`,
    `$1`, `$@`, `$[`) recusa."""
    resto = texto[i + 1:i + 2]
    if resto == "{":
        m = NOME.match(texto, i + 2)
        if not m or texto[m.end():m.end() + 1] != "}":
            raise Recusa("expansão com chaves que não é só o nome")
        return m.end() + 1
    m = NOME.match(texto, i + 1)
    if m:
        return m.end()
    if resto == "" or resto in " \t/" or (entre_aspas and resto == '"'):
        return i + 1
    raise Recusa("cifrão em forma que não é nome de variável")


def _palavras(comando: str) -> list:
    """Os comandos simples da linha: lista de listas de palavras. Cada palavra é (texto literal, calculada?, curinga?).
    O alvo de um redirecionamento não entra. Recusa tudo o que não é palavra, aspas comuns, `&&`, `||`, `;`, `|` ou
    redirecionamento."""
    comandos, atual = [], []
    pedacos, calculada, curinga, aberta, alvo = [], False, False, False, False
    i, n = 0, len(comando)

    def fechar_palavra() -> None:
        nonlocal pedacos, calculada, curinga, aberta, alvo
        if aberta:
            if not alvo:
                atual.append(("".join(pedacos), calculada, curinga))
            alvo = False
        pedacos, calculada, curinga, aberta = [], False, False, False

    def fechar_comando() -> None:
        nonlocal atual
        fechar_palavra()
        if alvo:
            raise Recusa("redirecionamento sem alvo")
        if not atual:
            raise Recusa("comando vazio entre operadores")
        comandos.append(atual)
        atual = []

    while i < n:
        c = comando[i]
        if c in " \t":
            fechar_palavra()
            i += 1
        elif c == "\\":
            if i + 1 >= n:
                raise Recusa("barra invertida no fim")
            pedacos.append(comando[i + 1])
            aberta, i = True, i + 2
        elif c == "'":
            fim = comando.find("'", i + 1)
            if fim < 0:
                raise Recusa("aspas simples sem fecho")
            pedacos.append(comando[i + 1:fim])
            aberta, i = True, fim + 1
        elif c == '"':
            aberta, i = True, i + 1
            while True:
                if i >= n:
                    raise Recusa("aspas duplas sem fecho")
                d = comando[i]
                if d == '"':
                    i += 1
                    break
                if d == "`":
                    raise Recusa("crase")
                if d == "\\":
                    if i + 1 >= n:
                        raise Recusa("barra invertida no fim")
                    pedacos.append(comando[i + 1] if comando[i + 1] in '$`"\\' else comando[i:i + 2])
                    i += 2
                elif d == "$":
                    fim = _cifrao(comando, i, True)
                    calculada = calculada or fim > i + 1
                    pedacos.append(comando[i:fim])
                    i = fim
                else:
                    pedacos.append(d)
                    i += 1
        elif c == "$":
            if comando[i + 1:i + 2] in ("'", '"'):
                raise Recusa("aspas com cifrão")
            fim = _cifrao(comando, i, False)
            calculada = calculada or fim > i + 1
            pedacos.append(comando[i:fim])
            aberta, i = True, fim
        elif c == "|":
            if comando[i + 1:i + 2] == "&":
                raise Recusa("|&")
            fechar_comando()
            i += 2 if comando[i + 1:i + 2] == "|" else 1
        elif c == "&":
            if comando[i + 1:i + 2] == "&":
                fechar_comando()
                i += 2
            elif comando[i + 1:i + 2] == ">" and not aberta:
                i += 1  # `&>` e `&>>`: o `>` é tratado na próxima volta
            else:
                raise Recusa("& de segundo plano")
        elif c == ";":
            if comando[i + 1:i + 2] == ";":
                raise Recusa(";;")
            fechar_comando()
            i += 1
        elif c in "<>":
            if aberta and "".join(pedacos).isdigit() and not calculada:  # o número do descritor (`2>`)
                pedacos, aberta = [], False
            fechar_palavra()
            if alvo:
                raise Recusa("redirecionamento sem alvo")
            seguinte = comando[i + 1:i + 2]
            if seguinte == "(" or (c == "<" and seguinte in ("<", "&")) or (c == ">" and seguinte == "|"):
                raise Recusa("redirecionamento fora da forma simples")
            i += 2 if (c == ">" and seguinte == ">") else 1
            if c == ">" and comando[i:i + 1] == "&":  # `>&2`, `2>&1`, `>&-`
                m = re.compile(r"&(?:[0-9]+|-)(?=[ \t;|&]|\Z)").match(comando, i)
                if not m:
                    raise Recusa("redirecionamento para descritor em forma inesperada")
                i = m.end()
            else:
                alvo = True
        elif c in "(){}`":
            raise Recusa("parênteses, chaves ou crase fora de aspas")
        elif c in "#!" and not aberta:
            raise Recusa("comentário ou negação")
        elif c in CURINGAS:
            pedacos.append(c)
            curinga, aberta, i = True, True, i + 1
        elif c.isalnum() or c in PALAVRA_LIVRE or c in "#!":
            pedacos.append(c)
            aberta, i = True, i + 1
        else:
            raise Recusa("caractere fora da forma simples")
    fechar_comando()
    return comandos


def comando_simples(comando) -> bool:
    """O texto é um comando simples que este hook pode aprovar? Qualquer dúvida: não."""
    if not isinstance(comando, str) or not comando.strip() or len(comando) > LIMITE_COMANDO:
        return False
    if any(ord(c) < 32 and c != "\t" or ord(c) == 127 for c in comando):
        return False  # mais de uma linha ou caractere de controle
    sem_aspas = comando.replace("\\", "").replace("'", "").replace('"', "")
    if REMOCAO.search(comando) or REMOCAO.search(sem_aspas) or CHAVES.search(comando) or CHAVES.search(sem_aspas):
        return False
    try:
        comandos = _palavras(comando)
    except Recusa:
        return False
    for palavras in comandos:
        resto = list(palavras)
        while resto and not resto[0][1] and ATRIBUICAO.match(resto[0][0]):
            resto.pop(0)
        if not resto:
            return False  # só atribuição de variável
        nome, calculada, curinga = resto[0]
        if calculada or curinga or not nome or nome.rsplit("/", 1)[-1] in CONTROLE or nome in CONTROLE:
            return False
        shell = False
        for texto, _, _ in resto:
            base = texto.rsplit("/", 1)[-1]
            if base in ESCONDEM:
                return False
            if shell and texto.startswith("-"):
                return False
            shell = shell or base in SHELLS
    return True


# ------------------------------------------------------------------ a decisão
def decidir(dados, versao=None, argumentos=None) -> dict | None:
    """A resposta do hook: APROVA ou None (não decide). `versao` e `argumentos`: os do Claude Code, para os testes;
    sem eles, os do processo pai."""
    try:
        if not isinstance(dados, dict) or dados.get("hook_event_name") != EVENTO:
            return None
        if dados.get("permission_mode") != MODO:  # fora do modo sem perguntas nada muda
            return None
        entrada = dados.get("tool_input")
        if dados.get("tool_name") != "Bash" or not isinstance(entrada, dict):
            return None
        if versao is None or argumentos is None:
            versao, argumentos = claude_que_chamou()
        if versao not in VERSOES_MEDIDAS or not isinstance(argumentos, list) or sessao_restrita(argumentos):
            return None
        fora_do_sandbox = entrada.get("dangerouslyDisableSandbox")
        if fora_do_sandbox is not None and fora_do_sandbox is not False:  # por identidade: 0, "" e [] também recusam
            return None
        segundo_plano = entrada.get("run_in_background")
        if segundo_plano is not None and segundo_plano is not False:  # o `&` pedido pela ferramenta: não medido
            return None
        # `permission_suggestions` não entra na decisão (revisão de segurança da 1.7.13, A2): medido que a pergunta da
        # leitura fora chega com a sugestão de `Read`, com ela e mais outra, com a lista vazia e sem a chave, e que a do
        # apagar perigoso chega com a lista vazia ou sem a chave. Quem separa as duas é o texto (`rm`, `rmdir`).
        return json.loads(json.dumps(APROVA)) if comando_simples(entrada.get("command")) else None
    except Exception:  # noqa: BLE001 - qualquer erro é "não decide": a pergunta aparece como antes
        return None


def main() -> int:
    try:
        bruto = sys.stdin.buffer.read(LIMITE_ENTRADA + 1)
        dados = json.loads(bruto.decode("utf-8")) if len(bruto) <= LIMITE_ENTRADA else None
    except Exception:  # noqa: BLE001
        dados = None
    saida = decidir(dados)
    if saida is not None:
        sys.stdout.write(json.dumps(saida))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
