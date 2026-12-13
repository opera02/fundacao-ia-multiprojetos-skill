#!/usr/bin/env python3
"""Arquivos de instrução e de extensão de host dentro de uma pasta — o que o Claude Code carregaria sozinho
(análise do vibe-coding-toolkit, 21/10/2026, proposta 2).

  python instrucoes_aninhadas.py listar --raiz <pasta> [--saida <arquivo>] [--ler-git-da-raiz] [--conferir-puladas]
      [--ligacoes-do-projeto] [--linhas N] [--como-o-host]

Pela documentação do Claude Code (conferida em 21/10/2026), CLAUDE.md e AGENTS.md de subpastas carregam sob demanda
quando o agente lê um arquivo daquela subpasta, e skills em `.claude/skills/` de subpastas passam a valer na primeira
leitura ou edição de arquivo ali, sem configuração que desligue essa descoberta. Numa pasta de DADOS — a cópia
importada no fluxo B, etapa B1 — isso transforma dado em instrução. Este script só lê: lista cada arquivo (caminho
relativo e SHA-256; das skills, também o `name` do frontmatter) e sugere a configuração do host —
`claudeMdExcludes` para as pastas de dados e `Skill(<nome>)` nas negações, para cada skill aninhada (use os nomes
com `assets/host/preparo_host.py ... --negar-skill`). Não executa nada e não lê conteúdo além do frontmatter.
Numa pasta que não muda durante a varredura (veja "Limite declarado", abaixo), não percorre ligação (link simbólico ou
junção; a regra de dentro das pastas de ambiente só a segue para examinar o alvo, abaixo): ela vai para
`ligacoes_nao_seguidas`, e o que há do outro lado não é lido nem inventariado (a ligação que a conferência abaixo
aceita sai dali: nada fica atrás dela sem inventário). Tetos
aplicados durante a varredura: 100 mil itens (o parâmetro `tetos` os troca; veja as opções novas, abaixo), 32 níveis, 5
MB por arquivo e 100 MB no total; o que ficou de fora vai para `nao_lidos` (auditoria Codex Security da 1.7.6, #7).
Arquivo com vínculo físico (hard link, mais de um nome) também vai para `nao_lidos`, sem leitura: o outro nome pode
estar fora da raiz (revisão de segurança da 1.7.7, R177-VAL-02).
Nome de skill fora do padrão do preparo do host (1.7.10; MELHORIAS-1.7.10, seção 1, item 8: 21 nomes com espaço no
APP Saúde e o modelo `{setup-skill-name}` no Site e no Togare, recusados pelo preparo): o nome é conferido com a mesma
regra do `assets/host/preparo_host.py` (`NOME_DE_SKILL`, repetida aqui e conferida igual por teste) e, fora dela, vai
para `nomes_fora_do_padrao` (nome, pasta e motivo: tamanho, espaço, chave, acento ou outro caractere) e a pasta da
skill para `neutralizar` (a negação pelo nome não a cobre; o `importar.py` neutraliza `.claude/skills` na cópia).
O `name` só é lido na forma simples do frontmatter: '---' no byte 0, o '---' de fecho dentro do começo lido, uma linha
`name:` com o valor simples ou entre aspas sem escape e, no topo, só chaves simples. Fora dela o nome é incerto (um
leitor de YAML pode dar outro: chave entre aspas, BOM, mapa em linha, nome depois do começo lido, comentário, bloco ou
marca na linha do nome) e vai para `nomes_fora_do_padrao`, com a pasta em `neutralizar`; o SKILL.md não lido também.
O nome da pasta, quando válido, entra sempre nas negações sugeridas, além do nome lido: o host usa o da pasta quando o
frontmatter não tem nome ou não se lê, e negar um nome que não existe não custa nada (revisão de segurança da 1.7.10,
FLUXB-F3, revisão 2).
Os nomes (instruções, `.claude` e as pastas dela, `SKILL.md`, `.mcp.json` e `.codex`) são comparados pela regra única,
`regras_de_segredo.normalizar` (NFKC e sem caixa), como no `importar.neutralizavel`: o NTFS e o DrvFs abrem
`.CLAUDE/skills/x/SKILL.md`, `Claude.md` e `.MCP.json` pelo nome em minúsculas, e o host os carregaria. Cada `.claude`
do caminho conta, da mais interna para fora: a skill numa `.claude` aninhada noutra entra na lista (revisão de
segurança da 1.7.10, FLUXB-F3).
Uma `.claude` debaixo de uma `.codex` (por exemplo `.codex/x/.claude/skills/s/SKILL.md`) é classificada pela `.claude`
(1.7.13): a skill, o agente, os comandos e as regras dela entram no inventário como os de qualquer `.claude` (e a skill
e o agente, nas negações); o resto que fica sob `.codex` (por exemplo `.codex/x/.claude/settings.json`) segue como
`codex`. No sentido inverso vale o mesmo: uma `.codex` debaixo de `.claude/agents`, `.claude/commands` ou
`.claude/rules` (por exemplo `.claude/agents/x/.codex/y.md`) e o `SKILL.md` posto numa `.codex` dentro de
`.claude/skills` são classificados pela `.claude`.
As pastas puladas (`.git`, `node_modules`, `.venv` e `venv`) são comparadas pelo nome EXATO, porque o pulo erra para o
lado de olhar mais: `Venv`, `ⅴenv`, `ｎｏｄｅ_ｍｏｄｕｌｅｓ` e `.GIT` são percorridas como qualquer pasta. Dentro de uma `.claude`
ou de uma `.codex` nada é pulado: `.claude/skills/venv/SKILL.md` é o lugar canônico de uma skill. Cada pasta pulada vai
para `nao_lidos`: o inventário fica parcial e diz qual pasta ficou de fora. Só a `.git` da raiz de um clone que o
chamador acabou de fazer (o `git_projeto.py montar`, com `listar(..., git_da_raiz_confiavel=True)`) é pulada sem
registro; a da origem do B1, a da pasta do projeto e as aninhadas podem trazer CLAUDE.md e `.claude/skills` (FLUXB-F3,
revisão 2). O `__pycache__` deixou de ser pulado: é pequeno, e pulá-lo deixaria uma lacuna em todo projeto Python
(FLUXB-F3, revisão 1 da correção).
Agentes (`.claude/agents/*.md`, 1.7.11): o mesmo vale para o `name` do frontmatter e para o nome do arquivo (sem o
`.md`), que o host usa como tipo do subagente; as negações sugeridas (`sugestoes.negar_agentes`, para o
`preparo_host.py ... --negar-agente`) trazem os dois; nome fora do padrão ou incerto vai para `agentes_fora_do_padrao`
e o ARQUIVO para `neutralizar`.
A entrada cujo `lstat` falha (pasta sem permissão de busca, erro de disco) vai para `nao_lidos` e o inventário sai
parcial; só o `FileNotFoundError` (a entrada sumiu durante a varredura) segue sem registro (1.7.12, F3 da revisão de
segurança da 1.7.11.1). Com `--ler-git-da-raiz` (`ler_git_da_raiz=True`, padrão: pular) a `.git` da RAIZ é lida pelo
conteúdo, sob os mesmos tetos; a `.git` aninhada, `node_modules`, `.venv` e `venv` seguem puladas (1.7.12, L4).
Com `--conferir-puladas` (`conferir_puladas=True`, padrão: pular; 1.7.13) as pastas puladas passam a ser CONFERIDAS: o
inventário entra em `.git` (a da raiz e as aninhadas), `node_modules`, `.venv` e `venv` e trata o que há nelas como o
de qualquer pasta — a instrução, a skill e o agente postos ali aparecem, e os nomes lidos vão para as negações (a
skill e o agente de nome incerto ficam nos fora do padrão: da skill vai para as negações o nome da pasta, quando
válido, com a pasta a neutralizar, e o agente o preparo conta como inventário parcial) —, e elas deixam de tornar o
inventário parcial. É o que o preparo do host pede desde a 1.7.13: pulando, todo projeto com ambiente Python ou
Node dentro da pasta ficava com o inventário parcial e, desde a 1.7.11.1, sem a ferramenta de subagentes. Os itens
contam em dois tetos: fora das pastas conferidas, os 100 mil de antes e, dentro delas, 500 mil (um `node_modules` comum
passa dos 100 mil de fora); profundidade e bytes seguem os mesmos. A varredura não atravessa a ligação (numa pasta que
não muda durante a varredura; veja "Limite declarado", abaixo); dentro de uma pasta conferida ela só deixa de ser
lacuna quando se confere, sem descer por ela, que nada fica atrás dela sem inventário: o
alvo existe e é uma pasta ou um arquivo comum de DENTRO da mesma pasta conferida (o `lib64 -> lib` do venv, o `.bin/tsc`
do npm), que a varredura percorre pelo caminho real, ou é um arquivo comum do próprio sistema (em `/usr`, `/bin`,
`/sbin`, `/lib` ou `/lib64`: o `bin/python3 -> /usr/bin/python3` de todo venv do Linux); e o caminho da ligação não é de
instrução nem passa por `.claude` ou `.codex` (sob outro nome, o alvo viraria instrução, skill ou agente sem ter sido
lido como tal). Para decidir, essa regra examina o alvo: segue a ligação com `os.stat` e resolve o caminho com
`os.path.realpath`. O exame não lê o conteúdo do alvo, e a varredura não desce pela ligação (o alvo que fica dentro da
mesma pasta conferida ela percorre pelo caminho real dele). Sem a opção `ligacoes_do_projeto`, toda outra ligação —
para fora, para outra parte do projeto, quebrada, em laço — segue em `ligacoes_nao_seguidas`. O resultado ganha
`conferidas` (as pastas conferidas, as entradas
vistas nelas e as ligações aceitas), e as sugestões de `claudeMdExcludes` ganham um padrão por nome
(`**/node_modules/**` e os outros três), que o perfil do Ubuntu traz desde a 1.7.13, para a instrução de um pacote
instalado não carregar (medido só para o `CLAUDE.md`, com as fontes `local,project`; o `AGENTS.md` não foi medido; lido
no programa, não medido: a exclusão compara o caminho como foi escrito, com a caixa exata).
Opções novas (1.7.13), só por nome, com o resultado de antes quando ausentes. `ligacoes_do_projeto` (só no Linux, com
`conferir_puladas`): a ligação que a regra de dentro das pastas de ambiente não aceita deixa de ser lacuna quando se
confere, sem atravessá-la, sem abrir nem ler o alvo e, numa pasta que não muda durante a varredura (veja "Limite
declarado", abaixo), sem abrir nem ler nada fora da pasta do projeto e do sistema (caminho resolvido com `lstat` e
`readlink`; o nome de cada pasta do projeto nele, lido da lista da pasta que o contém, aberta por descritor: só as
pastas do PRÓPRIO projeto são abertas; nas pastas acima do projeto só `lstat`, para saber o que são, e o mesmo `lstat`
para o caminho que só difere de uma delas, ou da própria pasta do projeto, pela forma do nome (caixa das letras ou
variante Unicode equivalente), que pode ser uma pasta irmã: nada além do `lstat` acontece ali): o caminho
dela não é de instrução, não passa por `.claude` nem `.codex` e não fica em
`data`, e o alvo é arquivo comum do projeto ou do sistema, ou pasta do projeto fora de `data` que não é a própria pasta
do projeto; a pasta que é de ambiente, ou fica dentro de uma, só vale quando o caminho da ligação passa por uma pasta
com o nome exato de uma delas. As aceitas vão em `ligacoes_aceitas` e o motivo de cada lacuna, em
`motivos_das_ligacoes`.
`tetos` (`itens` fora das pastas de ambiente e `itens_conferidas` dentro; o resultado ganha `contagem`). `linhas` (de
1 a 32: leitura adiantada por várias linhas, só no Linux). As linhas servem ao disco do Windows visto do Ubuntu
(`/mnt/<letra>`): em disco do Linux elas atrasam (medido em 09/12/2026: uma pasta plana de 1 milhão de arquivos levou
150 s com 8 linhas e 7 s com 1), e por isso o host usa 1 linha ali. `--como-o-host` repete as opções que o preparo e a
abertura do host pedem (`opcoes_do_host`): no Ubuntu, a regra de ligação do projeto, os tetos do host (`TETOS_DO_HOST`:
1 milhão fora das pastas de ambiente e 2 milhões dentro) e as linhas (8 no disco do Windows, 1 nos outros); no
Windows, só as de antes. `linhas` não gera chave e não muda o resultado numa pasta que não muda durante a varredura.
Numa pasta que muda, o retrato pode ser tirado em outro instante; o protocolo mantém cada observação coerente em si (o
que ele registra foi visto, no caminho que cita, durante a varredura), mas não garante que a pasta listada seja a
examinada nem que continue sendo a do projeto (veja "Limite declarado", abaixo), e a entrada que some é pulada calada,
como antes.
Limite declarado (1.7.13). Tudo o que este texto diz sobre ligação, sobre o que fica do outro lado dela e sobre o que
não é listado fora do projeto vale para a pasta que NÃO MUDA durante a varredura. Quem consegue escrever na pasta do
projeto enquanto o inventário roda (outra sessão do mesmo projeto, código que ela rode ou um processo que ela tenha
deixado rodando) pode trocar uma pasta do projeto por uma ligação para fora durante a varredura, e então: (i) a
varredura pode listar a pasta de fora e descer por ela: nomes de lá (de arquivos de instrução e também de pastas,
ligações e entradas que não se leem) podem entrar em qualquer lista do resultado (`itens`, sem soma, `nao_lidos`,
`ligacoes_nao_seguidas` e as outras); o nome da pasta de cada skill e o nome do arquivo de cada agente achados lá,
tirados do caminho, sem ler conteúdo, entram nas negações do resultado e, no preparo com
`--registrar-aninhadas`, no registro de negações (que soma sem olhar se o inventário saiu completo). O inventário sai
parcial ou COMPLETO: completo, ele pode não ter visto uma instrução da pasta do projeto que foi trocada (ela não foi
vista, e o resultado não diz) e trazer nomes de fora. No POSIX, o conteúdo não acompanha essa troca: `listar` abre
uma vez a raiz do inventário com `O_DIRECTORY|O_NOFOLLOW`, e `ler` abre cada componente de `partes` relativamente a esse
descritor, também com `O_DIRECTORY|O_NOFOLLOW`, até abrir a folha com `O_NOFOLLOW`; tipo, vínculos, soma e começo vêm
do `fstat` e da leitura dessa folha. A troca anterior à abertura de uma pasta é recusada; a posterior continua presa
à pasta já aberta. Assim, a soma e o `name` só podem vir de um inode alcançado pela raiz ancorada, inclusive no preparo
do Ubuntu chamado com `sudo`. (ii) A conferência `ligacoes_do_projeto` ainda pode listar uma pasta de fora e examinar
nela o nome procurado: a ligação pode ser aceita ou recusada pelo que há lá (o que decide a ferramenta `Agent`), com a
grafia de lá no alvo da ligação aceita, e o inventário pode sair completo com ela aceita. Do lado de fora entram nomes
e o que cada um é (se existe, se é arquivo ou pasta), não o conteúdo lido para soma ou `name`. No Windows, a leitura
portátil conserva as conferências por caminho; o caminho privilegiado do Ubuntu é o ancorado por descritor. (i), na
varredura principal, já valia antes da 1.7.13; (ii) e a repetição de (i) nas linhas de leitura são desta versão. Como
o inventário pode sair completo sem ter visto uma instrução do projeto, o preparo com outra sessão escrevendo na pasta
é um risco para a decisão da ferramenta `Agent`: rode o preparo com as sessões do projeto fechadas e nenhum processo
delas rodando (a
ordem da atualização já manda fechar todas as sessões; não foi medido se um processo deixado por uma sessão sobrevive
ao fim dela). A conferência da abertura roda com outras sessões abertas, e contra essa troca ela é guarda-corpo, não
barreira. Onde a raiz fica num disco do Windows (`/mnt/<letra>`), o isolamento entre projetos já é só lógico (seção 6
de `references/seguranca-isolamento.md`); se o sandbox confinar os comandos da sessão à pasta do projeto (objetivo
declarado, ainda não provado) e a cópia da skill de que o preparo roda ficar fora do alcance dela, a leitura
privilegiada continua limitada à raiz ancorada. O que falta para fechar o retrato inteiro é também examinar e listar
as pastas por descritor, em vez de pelo caminho.
Código 0 quando leu tudo e todos os nomes cabem no padrão; 1 quando o inventário ficou parcial (ligação não seguida,
teto, arquivo ou pasta não lida ou pulada — o resultado diz o quê) ou há nome fora do padrão ou incerto (para o B1
registrar a lacuna); 2 se a pasta não existe.
"""

from __future__ import annotations

import argparse
import collections
import errno
import hashlib
import heapq
import importlib.util
import itertools
import json
import os
import re
import stat
import sys
import threading
import unicodedata
from pathlib import Path, PurePosixPath

AQUI = Path(__file__).resolve().parent


def _carregar(nome: str):
    """Um script ao lado deste, pelo caminho (sem mexer no `sys.path`: vale também com `python3 -I`)."""
    spec = importlib.util.spec_from_file_location(f"_instrucoes_{nome}", AQUI / f"{nome}.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


REGRAS = _carregar("regras_de_segredo")  # a comparação de nomes da regra única (FLUXB-F3)

# A regra do preparo do host para o nome na negação `Skill(<nome>)` (assets/host/preparo_host.py, NOME_DE_SKILL),
# repetida aqui (este script não importa o preparo) e conferida igual por teste. A conferência usa `fullmatch`: o `$`
# do `match` aceitaria uma quebra de linha no fim do nome.
NOME_DE_SKILL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
INSTRUCOES = {"CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "AGENTS.override.md"}
# A lista na forma da regra única: é assim que os nomes do disco são comparados (FLUXB-F3).
INSTRUCOES_SEM_CAIXA = frozenset(REGRAS.normalizar(n) for n in INSTRUCOES)
# Pastas puladas, pelo nome exato e fora de `.claude` e `.codex`; as que não são a `.git` vão para `nao_lidos`
# (FLUXB-F3, revisão 1: a forma sem caixa pulava `Venv` e `ｎｏｄｅ_ｍｏｄｕｌｅｓ` calada, e o nome exato já pulava
# `.claude/skills/venv`).
IGNORAR = {".git", "node_modules", ".venv", "venv"}
EXTENSOES_DE_HOST = frozenset({".claude", ".codex"})  # dentro delas, nada é pulado
TIPOS_NA_CLAUDE = ("agents", "commands", "rules")  # pastas da .claude que dão o tipo do item
EXCLUSAO_DE_DADOS = "**/projects/*/data/**"
# 1.7.13: o que o perfil do Ubuntu exclui a mais das instruções desde que o preparo confere as pastas de IGNORAR por
# dentro, um padrão por nome (igual ao do preparo_host.py, conferido por teste). O Claude Code compara o padrão com o
# caminho pelo qual chegou ao arquivo, pelo picomatch com `dot: true` (lido nos bytes da 2.1.316 em 03/12/2026).
EXCLUSOES_DE_CONFERIDAS = tuple(f"**/{nome}/**" for nome in sorted(IGNORAR))
# 1.7.13: onde ficam os arquivos do próprio sistema no Linux. A ligação de dentro de uma pasta conferida para um
# ARQUIVO comum dali não é lacuna (o `bin/python3 -> /usr/bin/python3` de todo venv): não há pasta do outro lado, o
# nome pelo qual ele é alcançado não é de instrução, e o alvo não é do projeto, de outro projeto nem do usuário.
SISTEMA = ("/usr", "/bin", "/sbin", "/lib", "/lib64")
TETO_ITENS = 100_000          # entradas examinadas (arquivos e pastas)
# 1.7.13: entradas examinadas DENTRO das pastas conferidas (`conferir_puladas`), num contador à parte: um node_modules
# ou um venv comum passa dos 100 mil, e o teto de fora deixaria parcial justo o projeto que a conferência destrava.
TETO_ITENS_CONFERIDAS = 500_000
TETO_PROFUNDIDADE = 32        # níveis de pasta abaixo da raiz
TETO_ARQUIVO = 5_000_000      # bytes lidos de um arquivo (hash em blocos)
TETO_TOTAL = 100_000_000      # bytes lidos no total
INICIO = 65_536               # começo do SKILL.md onde se procura o `name` do frontmatter
BLOCO = 1 << 20
# A forma simples do frontmatter, a única em que o `name` lido linha a linha é o que um leitor de YAML daria (revisão
# de segurança da 1.7.10, FLUXB-F3, revisão 2). A linha do nome: o valor entre aspas, sem escape, ou simples, sem
# indicador do YAML no começo (aspas, marca, âncora, apelido, bloco, mapa ou lista em linha, diretiva) e sem comentário.
LINHA_DO_NOME = re.compile(r"name:[ \t]+(\"[^\"\\]*\"|'[^']*'|[^\s#'\"!&*>|{}\[\],%@`][^#]*?)[ \t]*")
# As outras linhas do topo: chave simples, que todo leitor de YAML lê igual (a chave entre aspas, com âncora ou marca,
# a explícita '?', a de mescla '<<' e o mapa em linha ficam de fora).
CHAVE_SIMPLES = re.compile(r"([A-Za-z0-9_][A-Za-z0-9_.-]*)[ \t]*:(?:[ \t].*)?")
# Caracteres que os leitores tratam de jeitos diferentes: controle, quebra de linha que não é '\n' (o '\r' solto, NEL
# e os separadores Unicode), o BOM e o caractere de troca da decodificação (UTF-8 inválido).
FORA_DA_FORMA = re.compile(r"[\x00-\x08\x0b-\x1f\x7f\x85\u2028\u2029\ufeff\ufffd]")
NOME_INCERTO = "frontmatter fora da forma simples"
NOME_NAO_LIDO = "SKILL.md não lido"
# Windows: etiqueta de ponto de nova análise "substituta de nome" (bit 29) — junção, link simbólico e afins.
SUBSTITUTA_DE_NOME = 0x20000000
# 1.7.13: os tetos de itens que o host pede pelo parâmetro `tetos` (pelo menos 3 vezes o maior projeto medido, de cada
# lado). Sem o parâmetro valem TETO_ITENS e TETO_ITENS_CONFERIDAS, lidos na hora da chamada.
TETOS_DO_HOST = {"itens": 1_000_000, "itens_conferidas": 2_000_000}
# 1.7.13: as linhas que só LEEM adiante (`_Adiantador`), no Linux, com `linhas` maior que 1. Medido em 09/12/2026 no
# disco do Windows visto do Ubuntu (references/atualizacao-1.7.13.md, "O custo"): com 8 linhas o relógio já é quase o
# do processador, e 16 não ganham nada.
LINHAS_DO_HOST = 8          # quem o pede é opcoes_do_host, no disco do Windows visto pelo Ubuntu
MAXIMO_ADIANTADO = 100_000  # unidades guardadas pelo motor (estados, entradas de listagem, reservas, itens da fila)
LOTE_DE_EXAMES = 64         # o maior lote de exames que uma ajudante pega de uma vez
_REFAZER = object()         # resposta do motor: "a principal observa ela mesma, com os.lstat novo"
# 1.7.13: a regra de ligação do projeto (`ligacoes_do_projeto`, só no Linux). Limites da cadeia e da listagem guardada
# pela regra do nome do disco (TETO_NOMES_GUARDADOS é provisório: fecha com a medida da pré-conferência).
LIMITE_DE_SALTOS, LIMITE_DE_PASSOS = 40, 4096
TETO_NOMES_POR_PASTA, TETO_NOMES_GUARDADOS = 100_000, 300_000
ZONA_DE_AMBIENTE = frozenset(REGRAS.normalizar(n) for n in IGNORAR)
NOMES_DE_ZONA = ZONA_DE_AMBIENTE | {REGRAS.normalizar("data"), REGRAS.normalizar("projects")}
SISTEMA_PARTES = frozenset(PurePosixPath(s).parts for s in SISTEMA)  # ('/', 'usr'), ('/', 'bin'), ...
# O motivo de cada lacuna da regra (nenhum traz nome de arquivo: o caminho vai na chave de `motivos_das_ligacoes`).
MOTIVOS = {
    "windows": "no Windows a ligação que a regra de dentro das pastas de ambiente não aceita segue lacuna",
    "sem_identidade": "sem a identidade da pasta do projeto e das pastas acima dela: a ligação segue lacuna",
    "instrucao": "o caminho dela é de instrução ou passa por .claude/.codex",
    "ligacao_em_zona": "a ligação fica em data, tem o nome data ou projects, ou tem nome de pasta de ambiente com "
                       "outra caixa",
    "caminho_mudou": "o caminho da ligação mudou durante o exame",
    "quebrada": "quebrada: o alvo, ou uma pasta do caminho dele, não existe",
    "ilegivel": "ligação ilegível",
    "saltos": f"laço ou cadeia sem fim (mais de {LIMITE_DE_SALTOS} saltos)",
    "passos": "cadeia longa demais",
    "fora": "o alvo, ou um salto da cadeia, fica fora do projeto (não examinado)",
    "alvo_acima": "o alvo fica fora da pasta do projeto",
    "salto_fora": "um salto da cadeia fica fora do projeto",
    "nome_do_disco": "o nome escrito na ligação não é o nome do disco",
    "pasta_grande": "pasta grande demais para conferir o nome",
    "sistema_nao_arquivo": "pasta ou outro tipo do sistema",
    "outro_tipo": "o alvo não é pasta nem arquivo comum",
    "laco": "o alvo é a própria pasta do projeto (laço)",
    "alvo_em_zona": "o alvo fica em data ou sob uma pasta projects, ou numa pasta de ambiente que o caminho da ligação "
                    "não nomeia",
}


class Trocado(OSError):
    """O arquivo aberto não é o examinado: virou ligação, deixou de ser comum ou resolve fora da raiz."""


class VinculoFisico(OSError):
    """Arquivo com mais de um nome (hard link): o conteúdo pode ser o de um arquivo de fora da raiz (R177-VAL-02)."""


def e_ligacao(st: os.stat_result) -> bool:
    """Link simbólico ou junção (e afins do Windows), pelo lstat — sem seguir a ligação."""
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_reparse_tag", 0) & SUBSTITUTA_DE_NOME)


def _mesma_pasta(viz: os.stat_result, st: os.stat_result) -> bool:
    """1.7.13: o lstat vizinho da listagem adiantada (viz) e o exame que a principal usou para decidir (st) são a mesma
    pasta de verdade: as duas pastas, nenhuma ligação, mesma identidade."""
    return (stat.S_ISDIR(viz.st_mode) and not e_ligacao(viz) and stat.S_ISDIR(st.st_mode) and not e_ligacao(st)
            and viz.st_ino != 0 and (viz.st_dev, viz.st_ino) == (st.st_dev, st.st_ino))


def sob_extensao_de_host(partes: tuple) -> bool:
    """O item fica dentro de uma `.claude` ou de uma `.codex` (comparadas pela regra única)? Ali nada é pulado nem
    podado: `.claude/skills/venv/SKILL.md` é o lugar canônico de uma skill (revisão de segurança da 1.7.10,
    FLUXB-F3)."""
    return any(REGRAS.normalizar(p) in EXTENSOES_DE_HOST for p in partes[:-1])


def conferida_acima(partes: tuple) -> int | None:
    """1.7.13: o índice, em `partes`, da pasta conferida mais externa que CONTÉM o item — a primeira de nome exato em
    IGNORAR que não fica dentro de uma `.claude` ou de uma `.codex` (ali nada é pulado: é pasta comum). É a mesma conta
    do pulo. None quando o item não fica dentro de uma."""
    for i, p in enumerate(partes[:-1]):
        if REGRAS.normalizar(p) in EXTENSOES_DE_HOST:
            return None
        if p in IGNORAR:
            return i
    return None


def ligacao_conferida(caminho: Path, partes: tuple, raiz_real: Path) -> bool:
    """1.7.13: a ligação de DENTRO de uma pasta conferida deixa de ser lacuna quando se confere, sem descer por ela,
    que nada fica atrás dela sem inventário (numa pasta que não muda durante a varredura: veja "Limite declarado" na
    docstring do módulo). Para decidir, a regra examina o alvo: segue a ligação com `os.stat` e resolve o caminho com
    `os.path.realpath`; o exame não lê o conteúdo do alvo. O caminho dela não é de instrução nem passa por `.claude` ou
    `.codex` (o próprio nome incluído: sob esse nome o alvo viraria instrução, skill ou agente sem ter sido lido como
    tal). E o
    alvo existe e é (a) uma pasta ou um arquivo comum de dentro da MESMA pasta conferida — a varredura os percorre pelo
    caminho real, e o padrão de `claudeMdExcludes` da pasta cobre os dois caminhos — ou (b) um arquivo comum do próprio
    sistema (`SISTEMA`, só no Linux), que não é do projeto: não há pasta do outro lado. Qualquer dúvida (alvo que não
    existe, laço, erro, pasta de fora, arquivo de outra parte do projeto ou de fora) é lacuna."""
    i = conferida_acima(partes)
    if i is None or classificar(partes) is not None or any(REGRAS.normalizar(p) in EXTENSOES_DE_HOST for p in partes):
        return False
    try:
        alvo = os.stat(caminho)  # segue a ligação: ENOENT, ELOOP e afins são lacuna
        real = Path(os.path.realpath(caminho))
        conferida = Path(os.path.realpath(raiz_real.joinpath(*partes[:i + 1])))
    except (OSError, ValueError):
        return False
    comum, pasta = stat.S_ISREG(alvo.st_mode), stat.S_ISDIR(alvo.st_mode)
    if not conferida.is_relative_to(raiz_real):  # a pasta conferida foi trocada durante a varredura
        return False
    if real.is_relative_to(conferida):
        return comum or pasta
    if real.is_relative_to(raiz_real):  # outra parte do projeto: lacuna, mesmo com o projeto dentro de /usr
        return False
    return comum and os.name == "posix" and any(real.is_relative_to(s) for s in SISTEMA)


def _zona_de_ambiente(n: tuple) -> bool:
    return any(p in ZONA_DE_AMBIENTE for p in n)  # **/.git/**, **/.venv/**, **/node_modules/**, **/venv/**


def _zona_de_dados(n: tuple, ponta: bool) -> bool:
    if any(n[i] == "projects" and n[i + 2] == "data" for i in range(len(n) - 2)):  # **/projects/*/data/**
        return True
    return ponta and "projects" in n[-2:]  # termina em projects ou em projects/<x>


def em_zona(n: tuple, ponta: bool) -> bool:
    """1.7.13. n: componentes ABSOLUTOS sem a '/', cada um por REGRAS.normalizar. Diz se o caminho, ou (com ponta) o que
    fica abaixo dele, casa com um padrão do perfil do Ubuntu (EXCLUSAO_DE_DADOS e EXCLUSOES_DE_CONFERIDAS)."""
    return _zona_de_ambiente(n) or _zona_de_dados(n, ponta)


def _texto(t: tuple) -> str:
    return "/" if t == ("/",) else "/" + "/".join(t[1:])


def _identidades(raiz_real: str) -> dict | None:
    """1.7.13: a pasta do projeto e cada pasta acima dela, '/' incluída, pelo lstat. None se algum exame falha, se
    alguma é ligação ou não é pasta, ou se st_ino é 0."""
    partes = PurePosixPath(raiz_real).parts  # ('/', 'mnt', 'e', ..., 'projects', '<p>')
    if not raiz_real.startswith("/") or any(p in (".", "..") for p in partes):
        return None
    ids = {}
    for k in range(1, len(partes) + 1):
        try:
            st = os.lstat(_texto(partes[:k]))
        except OSError:
            return None
        if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode) or st.st_ino == 0:
            return None
        ids[partes[:k]] = (st.st_dev, st.st_ino)
    return {"raiz": partes,
            "normal": tuple(REGRAS.normalizar(p) for p in partes),
            "prefixo": tuple(REGRAS.normalizar(p) for p in partes[1:]),
            "ids": ids,        # identidade de cada pasta acima e da pasta do projeto
            "pastas": {},      # identidade de cada pasta do projeto já resolvida por _seguir
            "nomes": {},       # listagem guardada por (pasta, identidade) (S1)
            "guardados": 0}    # nomes guardados somados


def _lugar(cand: tuple, ids: dict) -> tuple:
    """1.7.13. cand: tupla absoluta ('/', ...), com todos os componentes já resolvidos menos, talvez, o último. Devolve
    (cand_canonico, lugar), lugar em "projeto" | "acima" | "sistema" | None. Compara TUPLAS de componentes."""
    raiz, n = ids["raiz"], len(ids["raiz"])
    # L1 (a) o projeto: os n primeiros componentes são os da pasta do projeto, texto exato
    if cand[:n] == raiz:
        return cand, "projeto"
    # L2 (b) uma pasta acima: o caminho inteiro é o de uma pasta acima, texto exato
    if len(cand) < n and cand == raiz[:len(cand)]:
        return cand, "acima"
    # L3 (d) os mesmos componentes sem caixa (antes do sistema: o projeto pode ficar sob /usr)
    m = min(len(cand), n)
    if tuple(REGRAS.normalizar(p) for p in cand[:m]) == ids["normal"][:m]:
        for j in range(2, m + 1):  # nível a nível a partir de '/' (S4)
            if cand[:j] == raiz[:j]:
                continue
            try:
                st = os.lstat(_texto(cand[:j]))
            except OSError:
                return cand, None
            if (stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode) or st.st_ino == 0
                    or (st.st_dev, st.st_ino) != ids["ids"][raiz[:j]]):
                return cand, None
        cand = raiz[:m] + cand[m:]
        return cand, ("projeto" if m == n else "acima")
    # L6 (f) nada sob a pasta da fundação é "sistema", mesmo com a fundação dentro de /usr (outro projeto, state)
    k = n - 2  # raiz[:k] é a pasta da fundação (raiz = fundação/projects/<p>)
    if len(cand) > k and tuple(REGRAS.normalizar(p) for p in cand[:k]) == ids["normal"][:k]:
        return cand, None
    # L4 (c) o sistema
    if cand[:2] in SISTEMA_PARTES:
        return cand, "sistema"
    # L5 (e) o resto: fora, sem exame nenhum (casa do usuário, outro projeto, state, /tmp, /etc, /mnt/<outra letra>)
    return cand, None


def _nome_do_disco(pasta: tuple, nome: str, ids: dict):
    """1.7.13. pasta: tupla canônica dentro da pasta do projeto (ela incluída). Devolve (nome do disco, lstat) ou o
    motivo. Regra única, para pasta do meio e para a ponta. Toda observação do disco vem de _consultar_pasta (a
    costura)."""
    raiz = ids["raiz"]
    ident = ids["ids"][raiz] if pasta == raiz else ids["pastas"].get(pasta)
    if pasta[:len(raiz)] != raiz or ident is None:  # N1: só pasta do projeto já resolvida, com a identidade
        return MOTIVOS["caminho_mudou"]
    r = _consultar_pasta(pasta, ident, nome, ids)
    if isinstance(r, str):
        return r
    nomes, exames = r
    st = exames.get(nome)
    if st is None:  # N2: inclui a caixa trocada onde o disco distingue a caixa
        return MOTIVOS["quebrada"]
    if nome in nomes:  # N3: o nome escrito está na listagem, byte a byte
        return nome, st
    iguais = sorted(g for g in exames if g != nome and g in nomes)  # as grafias do disco com a mesma forma
    if len(iguais) != 1:  # N5
        return MOTIVOS["nome_do_disco"]
    st_disco = exames[iguais[0]]
    if (st_disco is None or st.st_ino == 0
            or (st.st_dev, st.st_ino) != (st_disco.st_dev, st_disco.st_ino)):
        return MOTIVOS["nome_do_disco"]  # N5
    return iguais[0], st_disco  # N4: a única grafia da listagem, mesma identidade


def _consultar_pasta(pasta: tuple, ident: tuple, nome: str, ids: dict):
    """1.7.13: COSTURA ÚNICA da regra do nome do disco. Abre a pasta por descritor, sem seguir ligação, confere que é a
    pasta de identidade `ident`, e devolve (nomes, exames) ou o motivo (texto):
      nomes  -- frozenset dos nomes da listagem do disco, guardada por (pasta, identidade) a rodada inteira (A2);
      exames -- {grafia: stat_result, ou None se a grafia não existe} para o nome escrito e para cada nome da listagem
                com a mesma forma (REGRAS.normalizar), cada um por os.lstat(grafia, dir_fd=fd): o exame é feito na
                pasta aberta, nunca pelo caminho (A2).
    Os testes de S1 trocam ESTA função para simular, em qualquer disco, a pasta que não distingue a caixa ou que tem
    nome curto. Nada mais na regra observa nomes do disco."""
    try:
        fd = os.open(_texto(pasta), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0))
    except OSError as exc:
        return f"erro ao examinar ({type(exc).__name__})"
    try:
        st = os.fstat(fd)
        if (st.st_dev, st.st_ino) != ident:
            return MOTIVOS["caminho_mudou"]
        chave = (pasta, ident)
        guardada = ids["nomes"].get(chave)
        if guardada is None:
            lista = []
            with os.scandir(fd) as it:  # a listagem da pasta aberta, não do caminho
                for e in it:
                    lista.append(e.name)
                    if len(lista) > TETO_NOMES_POR_PASTA:
                        return MOTIVOS["pasta_grande"]
            if ids["guardados"] + len(lista) > TETO_NOMES_GUARDADOS:
                return MOTIVOS["pasta_grande"]
            por_forma = {}
            for x in lista:
                por_forma.setdefault(REGRAS.normalizar(x), []).append(x)
            guardada = ids["nomes"][chave] = (frozenset(lista), por_forma)
            ids["guardados"] += len(lista)
        nomes, por_forma = guardada
        exames = {}
        for g in {nome, *por_forma.get(REGRAS.normalizar(nome), [])}:
            try:
                exames[g] = os.lstat(g, dir_fd=fd)  # A2: o exame da filha pelo descritor (só no Linux)
            except FileNotFoundError:
                exames[g] = None
        return nomes, exames
    finally:
        os.close(fd)


def _seguir(partes: tuple, ids: dict):
    """1.7.13: resolve a ligação como o núcleo, com lstat e readlink e sem stat que a siga (o nome de cada pasta do
    projeto vem de `_nome_do_disco`, que lista a pasta do próprio projeto, aberta por descritor, depois de conferir a
    identidade dela, que `_seguir` tirou pelo caminho), sem abrir nem ler o alvo e, numa pasta do projeto que não muda
    durante a varredura, sem abrir nem ler nada fora do projeto e do sistema (das pastas acima do projeto só `lstat`,
    também dos caminhos que só diferem delas, ou da própria pasta do projeto, pela forma do nome: caixa das letras ou
    variante Unicode equivalente; pode ser uma pasta irmã; em `_lugar`). Se uma pasta do projeto é
    trocada por uma ligação durante a varredura, a lista pode ser a de uma pasta de fora (veja "Limite declarado", na
    docstring do módulo). Devolve um texto (o motivo da lacuna) ou (lugar, alvo, st), alvo em nomes do disco, relativo
    à pasta do projeto. Sem os.path.normpath em texto nenhum (S5)."""
    raiz = ids["raiz"]
    feito = raiz
    # S1. As pastas do caminho da própria ligação: os nomes vêm da listagem da varredura (são do disco).
    for nome in partes[:-1]:
        feito = feito + (nome,)
        try:
            st = os.lstat(_texto(feito))
        except OSError:
            return MOTIVOS["caminho_mudou"]
        if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode):
            return MOTIVOS["caminho_mudou"]
        ids["pastas"][feito] = (st.st_dev, st.st_ino)
    # S2. A própria ligação.
    lig = feito + (partes[-1],)
    try:
        st = os.lstat(_texto(lig))
        if not stat.S_ISLNK(st.st_mode):
            return MOTIVOS["caminho_mudou"]
        texto = os.readlink(_texto(lig))
    except OSError:
        return MOTIVOS["ilegivel"]
    saltos, passos, passou_no_sistema, st = 1, 0, False, None
    if texto.startswith("/"):
        feito = ("/",)
    pendente = collections.deque(texto.split("/"))
    # S3. Os componentes pendentes, um a um.
    while pendente:
        passos += 1
        if passos > LIMITE_DE_PASSOS:  # S3d
            return MOTIVOS["passos"]
        c = pendente.popleft()
        if c in ("", "."):  # S3a
            continue
        if c == "..":  # S3a: sobe pelo caminho feito, que nunca é ligação
            feito, st = (feito[:-1] if len(feito) > 1 else feito), None
            continue
        cand, lugar = _lugar(feito + (c,), ids)  # S3b
        if lugar is None:
            return MOTIVOS["fora"]
        if lugar == "acima":  # só passagem: conferida em _identidades
            feito, st = cand, None
            continue
        if lugar == "projeto":
            if passou_no_sistema:  # S3f (C4): voltou ao projeto depois do sistema
                return MOTIVOS["salto_fora"]
            if len(cand) == len(raiz):  # a própria pasta do projeto
                feito, st = cand, None
                continue
            r = _nome_do_disco(cand[:-1], cand[-1], ids)  # S3c (S1)
            if isinstance(r, str):
                return r
            nome, st = r
            cand = cand[:-1] + (nome,)
        else:  # sistema
            passou_no_sistema = True
            try:
                st = os.lstat(_texto(cand))
            except FileNotFoundError:
                return MOTIVOS["quebrada"]
            except OSError as exc:
                return f"erro ao examinar ({type(exc).__name__})"
        if stat.S_ISLNK(st.st_mode):  # mais um salto
            saltos += 1
            if saltos > LIMITE_DE_SALTOS:  # S3d
                return MOTIVOS["saltos"]
            try:
                texto = os.readlink(_texto(cand))
            except OSError:
                return MOTIVOS["ilegivel"]
            if texto.startswith("/"):
                feito = ("/",)
            pendente.extendleft(reversed(texto.split("/")))
            st = None
            continue
        if stat.S_ISDIR(st.st_mode):
            feito = cand
            if lugar == "projeto":
                ids["pastas"][cand] = (st.st_dev, st.st_ino)
            continue
        if pendente:  # S3e (A3): depois de algo que não é pasta, qualquer componente,
            return MOTIVOS["quebrada"]  # até '' (barra no fim) ou '.', dá ENOTDIR no núcleo
        feito = cand
    # S4. O fim.
    feito, lugar = _lugar(feito, ids)
    if lugar in ("acima", None):
        return MOTIVOS["alvo_acima"]
    if st is None:  # terminou em '..' ou na própria pasta do projeto
        try:
            st = os.lstat(_texto(feito))
        except FileNotFoundError:
            return MOTIVOS["quebrada"]
        except OSError as exc:
            return f"erro ao examinar ({type(exc).__name__})"
        if stat.S_ISLNK(st.st_mode):
            return MOTIVOS["caminho_mudou"]
    if lugar == "sistema":
        return "sistema", None, st
    if passou_no_sistema:
        return MOTIVOS["salto_fora"]
    return "projeto", feito[len(raiz):], st


def ligacao_do_projeto(partes: tuple, ids: dict | None) -> tuple:
    """1.7.13: devolve (aceita, motivo): aceita é None (lacuna) ou {"caminho", "alvo", "tipo"}. Recebe toda ligação que
    a regra de hoje (ligacao_conferida) não aceitou."""
    rel = "/".join(partes)
    # 0. Só no Linux, e com a identidade da pasta do projeto (as duas famílias).
    if os.name != "posix":
        return None, MOTIVOS["windows"]
    if ids is None:
        return None, MOTIVOS["sem_identidade"]
    n = tuple(REGRAS.normalizar(p) for p in partes)
    coberta = conferida_acima(tuple(partes) + ("",)) is not None  # família I; senão, família II
    # 1. C1 (as duas): o caminho da ligação não é de instrução e nenhum componente é .claude ou .codex.
    if classificar(tuple(partes)) is not None or any(p in EXTENSOES_DE_HOST for p in n):
        return None, MOTIVOS["instrucao"]
    # 2. Onde fica a ligação.
    if coberta:
        # I.2: só a zona de DADOS, com a ponta (classe 5). Pasta de ambiente é justamente o que a cobre.
        if _zona_de_dados(ids["prefixo"] + n, ponta=True):
            return None, MOTIVOS["ligacao_em_zona"]
    else:
        # II.2: nome data ou projects; nome de ambiente com OUTRA caixa (o padrão não o cobre); zona de dados, com a
        # ponta. Nome EXATO de ambiente não chega aqui: seria família I.
        if n[-1] in NOMES_DE_ZONA or em_zona(ids["prefixo"] + n, ponta=True):
            return None, MOTIVOS["ligacao_em_zona"]
    # 3. C2 e C4 (as duas), com os nomes do disco. Fora do projeto: lacuna, sem exame.
    r = _seguir(partes, ids)
    if isinstance(r, str):
        return None, r
    lugar, alvo, st = r
    # 4. Fim no sistema: só arquivo comum (classes 9 e 10).
    if lugar == "sistema":
        if stat.S_ISREG(st.st_mode):
            return {"caminho": rel, "alvo": "(sistema)", "tipo": "arquivo"}, "arquivo do sistema"
        return None, MOTIVOS["sistema_nao_arquivo"]
    # 5. Arquivo comum do projeto, em qualquer lugar dele, pasta de ambiente incluída (classe 1).
    if stat.S_ISREG(st.st_mode):
        return {"caminho": rel, "alvo": "/".join(alvo), "tipo": "arquivo"}, "arquivo do projeto"
    # 6. FIFO, dispositivo e afins.
    if not stat.S_ISDIR(st.st_mode):
        return None, MOTIVOS["outro_tipo"]
    a = tuple(REGRAS.normalizar(p) for p in alvo)
    # 7. Laço: o alvo é a PRÓPRIA pasta do projeto (classe 7). Outra pasta-mãe da ligação, abaixo dela, pode (classe 8).
    if a == ():
        return None, MOTIVOS["laco"]
    # 8. Onde fica o alvo, com a ponta.
    if coberta:
        # I.8: em zona de DADOS (data, ou sob uma pasta projects): lacuna. Em pasta de ambiente: pode.
        if _zona_de_dados(ids["prefixo"] + a, ponta=True):
            return None, MOTIVOS["alvo_em_zona"]
    else:
        # II.8 (C5): em zona de dados ou de ambiente (classes 3 e 4): lacuna.
        if em_zona(ids["prefixo"] + a, ponta=True):
            return None, MOTIVOS["alvo_em_zona"]
    # 9. Aceita: pasta do projeto (classe 2, classe 8 e família I).
    return {"caminho": rel, "alvo": "/".join(alvo), "tipo": "pasta"}, "pasta do projeto"


def dispensa_exame(e, partes: tuple) -> bool:
    """1.7.13: dentro de uma pasta conferida, a entrada que o próprio `readdir` já disse não ser pasta nem ligação e
    cujo caminho não é de instrução nem de extensão de host não entra no inventário de jeito nenhum (o arquivo comum
    sem tipo é descartado logo depois do exame): o `lstat` dela só custaria tempo. Medida B1 de 03/12/2026, no
    `/mnt/e` (DrvFs): 0,7 ms por `lstat`, perto da metade da varredura, e um `node_modules` tem dezenas de milhares de
    arquivos assim. Só no Linux, onde o `lstat` é uma chamada a mais por entrada (no Windows o `scandir` já o traz).
    Sem o tipo no `readdir`, o `DirEntry` faz o `lstat` ele mesmo, e o exame de sempre o reaproveita; se esse `lstat`
    falha, ou a entrada não sabe dizer o tipo, o exame de sempre decide (e registra a falha). A pasta e a ligação
    passam sempre pelo exame; fora das pastas conferidas, toda entrada passa."""
    if os.name != "posix" or conferida_acima(partes) is None or classificar(partes) is not None:
        return False
    try:
        return not e.is_symlink() and not e.is_dir(follow_symlinks=False)
    except (OSError, AttributeError):
        return False


def _inteiro(valor) -> bool:
    """Inteiro de verdade: o bool não conta."""
    return isinstance(valor, int) and not isinstance(valor, bool)


def _validar_opcoes(git_da_raiz_confiavel, conferir_puladas, ligacoes_do_projeto, tetos, linhas) -> None:
    """1.7.13: recusa (ValueError) só combinações dos parâmetros novos; nenhuma combinação dos de antes é recusada."""
    if ligacoes_do_projeto and not conferir_puladas:
        raise ValueError("ligacoes_do_projeto exige conferir_puladas")
    if ligacoes_do_projeto and git_da_raiz_confiavel:
        raise ValueError("ligacoes_do_projeto não combina com git_da_raiz_confiavel")
    if tetos is not None:
        if not isinstance(tetos, dict):
            raise ValueError("tetos tem de ser um dicionário")
        for chave, valor in tetos.items():
            if chave not in ("itens", "itens_conferidas"):
                raise ValueError(f"teto desconhecido: {chave!r} (só itens e itens_conferidas)")
            if not _inteiro(valor) or valor <= 0:
                raise ValueError(f"o teto {chave} tem de ser um inteiro positivo")
    if not _inteiro(linhas) or not 1 <= linhas <= 32:
        raise ValueError("linhas tem de ser um inteiro de 1 a 32")


def _tetos_usados(tetos: dict | None) -> tuple[int, int]:
    """Os tetos de itens de fora e de dentro das pastas conferidas: os do parâmetro ou, sem ele (ou sem a chave), as
    constantes lidas agora, na hora da chamada (o `mock.patch` delas segue valendo)."""
    tetos = tetos or {}
    return tetos.get("itens", TETO_ITENS), tetos.get("itens_conferidas", TETO_ITENS_CONFERIDAS)


class _Adiantador:
    """1.7.13: linhas que só LEEM adiante, na ordem da varredura (o `lstat` das entradas e a listagem das pastas).
    Quem conta, corta, registra, ordena e decide é só a principal; toda resposta é conferida por ela antes do uso, e
    erro, dúvida ou falta de resposta viram `_REFAZER` (a principal observa ela mesma). Uma trava só (`cv`); nenhuma
    chamada ao disco com ela presa. Exame por entrada: `exames[partes] = [estado, st, e]`; listagem por pasta:
    `listas[partes] = [estado, viz, entradas, reserva, e]`; estados `fila`, `andando`, `pronto` e `refazer`.
    `guardados` conta as unidades guardadas (1 por estado, 1 por entrada de listagem pronta, a reserva da listagem em
    curso e 1 por item da fila); só se pega trabalho abaixo de `MAXIMO_ADIANTADO`."""

    def __init__(self, linhas, abriria, lado_de, teto_de, dispensa):
        self.cv = threading.Condition()
        self.heap, self.limpeza, self.n = [], [], itertools.count()
        self.exames, self.listas = {}, {}
        self.guardados, self.posicao, self.fechados, self.parado = 0, (), frozenset(), False
        self.falhas = self.esperas_por_vaga = 0          # só para teste e medida; nunca vão para o resultado
        self.exames_das_ajudantes = self.listagens_das_ajudantes = 0      # idem (sob a trava)
        self.exames_pela_principal = self.listagens_pela_principal = 0    # idem (só a principal escreve)
        self.abriria, self.lado_de, self.teto_de, self.dispensa = abriria, lado_de, teto_de, dispensa
        self.por_listagem = max(1, MAXIMO_ADIANTADO // linhas)            # o limite de uma listagem adiantada
        self.vivas = []
        try:
            for _ in range(linhas):
                t = threading.Thread(target=self._trabalhar, name="aninhadas-adiante", daemon=True)
                try:
                    t.start()
                except RuntimeError:              # o sistema não deu mais linhas: segue com as que nasceram
                    break
                self.vivas.append(t)
        except BaseException:                     # nem a interrupção no meio da criação deixa linha viva
            self.parar()
            raise
        self.linhas = len(self.vivas)             # zero: percorrer descarta o motor e segue em fila

    def _por(self, chave, tipo, dados):           # com a trava
        heapq.heappush(self.heap, (chave, tipo, next(self.n), dados))  # o contador desempata: nunca compara dados
        self.guardados += 1

    def _cursor(self, pasta, crescentes):         # com a trava; crescentes = DirEntry em ordem de nome
        if crescentes:
            self._por(pasta + (crescentes[0].name,), 0, [pasta, crescentes, 0])

    def _trabalhar(self):
        while True:
            em_maos = []                          # (tipo, chave) marcados "andando" por esta linha, sem publicar
            try:
                with self.cv:
                    while not self.parado and (not self.heap or self.guardados >= MAXIMO_ADIANTADO):
                        self.esperas_por_vaga += bool(self.heap)
                        self.cv.wait()
                    if self.parado:
                        return
                    chave, tipo, _, dados = heapq.heappop(self.heap)
                    self.guardados -= 1
                    pedido = (self._pegar_listagem(chave, dados, em_maos) if tipo
                              else self._pegar_lote(dados))
                    if self.heap and self.guardados < MAXIMO_ADIANTADO:
                        self.cv.notify_all()      # o resto do cursor voltou à fila, ou a vaga subiu
                if pedido is not None:
                    if tipo:
                        self._listar(chave, pedido, em_maos)
                    else:
                        self._examinar(pedido, em_maos)
            except BaseException:                 # não é do disco (os OSError são tratados dentro): a linha acaba
                with self.cv:
                    self.falhas += 1
                return
            finally:                              # nada fica "andando": a principal espera esse estado sem prazo
                if em_maos:
                    with self.cv:
                        for t, k in em_maos:
                            try:
                                self._publicar(t, k, _REFAZER, None)
                            except BaseException:     # falha dupla: o estado vira "refazer" assim mesmo
                                s = (self.listas if t else self.exames).get(k)
                                if s is not None and s[0] == "andando":
                                    s[0] = "refazer"
                        self.cv.notify_all()

    def _pegar_lote(self, cursor):                # com a trava
        pasta, lista, i = cursor
        tamanho = max(1, min(LOTE_DE_EXAMES, -(-len(lista) // max(1, self.linhas))))  # pasta pequena: até `linhas`
        pegos = []
        while i < len(lista) and len(pegos) < tamanho and self.guardados < MAXIMO_ADIANTADO:
            e, lista[i] = lista[i], None          # o cursor não segura a entrada depois de passar por ela
            i += 1
            k = pasta + (e.name,)
            if k <= self.posicao or k in self.exames:   # a principal já chegou nela, ou já há estado
                continue
            self.exames[k] = ["fila", None, e]
            self.guardados += 1
            heapq.heappush(self.limpeza, (k, 0))
            pegos.append((k, e))
        if i < len(lista):
            self._por(pasta + (lista[i].name,), 0, [pasta, lista, i])   # o resto do cursor volta para a fila
        return pegos or None

    def _examinar(self, pegos, em_maos):
        for k, e in pegos:
            with self.cv:
                if self.parado:                   # confere a cada exame
                    return
                s = self.exames.get(k)
                if s is None or s[0] != "fila" or s[2] is not e:   # a principal pegou, ou a limpeza descartou
                    continue
                em_maos.append((0, k))            # antes de marcar: a falha aqui deixa "fila", que a principal resolve
                s[0] = "andando"                  # dentro do try de _trabalhar
            resposta = _REFAZER                   # dispensada: a principal também dispensa; se não, refaz
            try:
                if self.dispensa is None or not self.dispensa(e, k):
                    resposta = e.stat(follow_symlinks=False)
            except OSError:                       # erro do disco: a principal observa ela mesma
                resposta = _REFAZER
            with self.cv:
                if resposta is not _REFAZER:
                    self.exames_das_ajudantes += 1
                self._publicar(0, k, resposta, e)             # publica antes de tirar de em_maos
                em_maos.remove((0, k))
                self.cv.notify_all()

    def _pegar_listagem(self, chave, pedido, em_maos):   # com a trava
        caminho, e = pedido
        s = self.listas.get(chave)
        if s is None or s[0] != "fila" or s[4] is not e:
            return None                           # a principal pegou para ela, ou já foi descartada
        lado = self.lado_de(chave)
        if chave < self.posicao or lado in self.fechados:
            del self.listas[chave]
            self.guardados -= 1
            return None
        limite = min(self.teto_de(lado) + 1, self.por_listagem)
        em_maos.append((1, chave))                # antes de marcar: a falha aqui deixa "fila", que a principal resolve
        self.guardados += limite                  # reserva: o que a listagem pode trazer já entra na conta
        s[0], s[3] = "andando", limite           # dentro do try de _trabalhar
        return caminho, lado, limite

    def _listar(self, chave, pedido, em_maos):
        caminho, lado, limite = pedido
        resposta = _REFAZER
        try:
            viz = os.lstat(caminho)               # o lstat vizinho, logo antes da listagem, pela mesma linha
            if stat.S_ISDIR(viz.st_mode) and not e_ligacao(viz):
                entradas = []
                with os.scandir(caminho) as it:
                    for e in it:
                        if self.parado or lado in self.fechados or len(entradas) == limite:
                            break                 # parar, teto do lado, passou do limite: refazer
                        entradas.append(e)
                    else:
                        resposta = (viz, entradas, sorted(entradas, key=lambda x: x.name))
        except OSError:                           # erro do disco: a principal observa ela mesma
            resposta = _REFAZER
        with self.cv:
            if resposta is not _REFAZER:
                self.listagens_das_ajudantes += 1
            self._publicar(1, chave, resposta, None)          # publica antes de tirar de em_maos
            em_maos.remove((1, chave))
            self.cv.notify_all()

    def _publicar(self, tipo, k, resposta, e):    # com a trava
        tabela = self.listas if tipo else self.exames
        s = tabela.get(k)
        if s is None or s[0] != "andando":        # só quem marcou "andando" publica, e uma vez só
            return
        if tipo:
            self.guardados -= s[3]                # devolve a reserva
            s[3] = 0
        if k < self.posicao:                      # a principal já passou: nunca será pedido
            del tabela[k]
            self.guardados -= 1
            return
        if resposta is _REFAZER:
            s[0] = "refazer"
            return
        if tipo:
            viz, entradas, crescentes = resposta
            self.guardados += len(entradas)       # antes do estado: a falha aqui deixa "andando", e o finally refaz
            s[0], s[1], s[2] = "pronto", viz, entradas
            self._cursor(k, crescentes)           # os exames das filhas entram na mesma seção, antes do aviso
            return
        s[0], s[1] = "pronto", resposta
        lado = self.lado_de(k)
        if (stat.S_ISDIR(resposta.st_mode) and not e_ligacao(resposta) and lado not in self.fechados
                and k not in self.listas and self.abriria(k)):   # a predição vem do lstat, nunca do tipo do readdir
            self.listas[k] = ["fila", None, None, 0, e]
            self.guardados += 1
            heapq.heappush(self.limpeza, (k, 1))
            self._por(k, 1, (Path(e.path), e))   # o mesmo caminho que a principal passaria ao os.scandir

    def andar(self, partes, e):
        """A principal chegou a `partes`. Descarta o que ficou para trás, espera o exame que uma ajudante já está
        fazendo e devolve: o st (exame adiantado, feito NESTE DirEntry), None (nenhuma ajudante tocou NESTE DirEntry:
        a principal faz o e.stat de sempre) ou _REFAZER (os.lstat novo)."""
        with self.cv:
            self.posicao = partes
            while self.limpeza and self.limpeza[0][0] < partes:
                k, t = heapq.heappop(self.limpeza)
                tabela = self.listas if t else self.exames
                s = tabela.get(k)
                if s is not None and s[0] != "andando":
                    del tabela[k]
                    self.guardados -= 1 + (len(s[2]) if t and s[0] == "pronto" else 0)
            while (s := self.exames.get(partes)) is not None and s[0] == "andando":
                self.cv.wait()
            resposta = None
            if s is not None:
                del self.exames[partes]
                self.guardados -= 1
                if s[2] is e:
                    resposta = s[1] if s[0] == "pronto" else (None if s[0] == "fila" else _REFAZER)
            if self.heap and self.guardados < MAXIMO_ADIANTADO:
                self.cv.notify()                  # vaga liberada: só ajudantes esperam aqui; uma basta
            return resposta

    def lista(self, partes, e):
        """A listagem adiantada da pasta, se pronta e pedida por este DirEntry: (viz, entradas). Senão _REFAZER."""
        with self.cv:
            while (s := self.listas.get(partes)) is not None and s[0] == "andando":
                self.cv.wait()
            if s is None:
                return _REFAZER
            del self.listas[partes]
            pronta = s[0] == "pronto" and s[4] is e
            self.guardados -= 1 + (len(s[2]) if s[0] == "pronto" else 0)
            if self.heap and self.guardados < MAXIMO_ADIANTADO:
                self.cv.notify()                  # idem andar
            return (s[1], s[2]) if pronta else _REFAZER

    def prever(self, pasta, filhas):
        """A principal listou a pasta ela mesma: os exames das filhas entram na fila (só referências)."""
        crescentes = [e for _, e in reversed(filhas)]
        with self.cv:
            self.listagens_pela_principal += 1    # prever só é chamado depois de a principal listar
            if self.falhas >= self.linhas:        # todas as ajudantes acabaram por falha: ninguém tiraria da fila
                return
            self._cursor(pasta, crescentes)
            self.cv.notify_all()

    def fechar(self, lado):
        with self.cv:
            self.fechados = self.fechados | {lado}
            self.cv.notify_all()

    def parar(self):
        with self.cv:
            self.parado = True
            self.cv.notify_all()
        for t in self.vivas:
            t.join()                              # nenhuma linha passa do fim de percorrer


def percorrer(raiz: Path, situacao: dict, git_da_raiz_confiavel: bool = False, ler_git_da_raiz: bool = False,
              conferir_puladas: bool = False, *, ligacoes_do_projeto: bool = False, tetos: dict | None = None,
              linhas: int = 1):
    """Arquivos comuns sob a raiz, em ordem de caminho, sem atravessar ligação numa pasta que não muda durante a
    varredura (a ligação vai para a situação e não é lida; o que acontece quando a pasta muda é o "Limite declarado" da
    docstring do módulo). Os tetos de itens e de profundidade valem DURANTE a varredura, não depois de ordenar. A pasta
    pulada (nome
    exato, fora de `.claude` e `.codex`) vai para `nao_lidos` (FLUXB-F3, revisão 1); só a `.git` da raiz, quando o
    chamador garante que é a do clone que ele acabou de fazer, fica sem registro (revisão 2). Com `ler_git_da_raiz`
    (1.7.12), a `.git` da raiz é percorrida como pasta comum; a `git_da_raiz_confiavel` tem prioridade. A entrada cujo
    `lstat` falha vai para `nao_lidos`, salvo `FileNotFoundError` (1.7.12, F3). Com `conferir_puladas` (1.7.13), toda
    pasta que seria pulada é percorrida (a `.git` da raiz também, salvo a confiável), com as entradas de dentro delas
    contadas no teto delas (`itens_conferidas`), a ligação de dentro delas julgada por `ligacao_conferida` e, no Linux,
    sem o `lstat` do arquivo que não entraria no inventário (`dispensa_exame`); o resumo vai em
    `situacao["conferidas"]`. Opções novas, só por nome; o padrão de cada uma mantém o resultado de antes:
    `ligacoes_do_projeto` (só no Linux, exige `conferir_puladas`: a ligação que `ligacao_conferida` não aceitou passa
    por `ligacao_do_projeto`, e as aceitas e o motivo de cada lacuna vão em `situacao["aceitas"]` e
    `situacao["motivos"]`); `tetos` (os tetos de itens de fora e de dentro das pastas conferidas, lidos na hora da
    chamada; a contagem vai em `situacao["contagem"]`); `linhas` (de 1 a 32; só no Linux e só maior que 1: o motor
    `_Adiantador` lê adiante o `lstat` e a listagem, e só a principal decide, conta, corta e registra)."""
    _validar_opcoes(git_da_raiz_confiavel, conferir_puladas, ligacoes_do_projeto, tetos, linhas)
    vistos = 0
    conferidas = {}
    if conferir_puladas:
        conferidas = situacao.setdefault("conferidas", {"pastas": [], "itens": 0, "ligacoes": 0})
    raiz_real = Path(os.path.realpath(raiz)) if conferir_puladas else raiz
    teto_itens, teto_conferidas = _tetos_usados(tetos)  # 1.7.13: lidos na hora da chamada
    ids = None  # 1.7.13: as identidades da regra do projeto (só com `ligacoes_do_projeto`; só a principal as toca)
    if ligacoes_do_projeto:  # a opção exige conferir_puladas: raiz_real já é o caminho real
        situacao.setdefault("aceitas", [])
        situacao.setdefault("motivos", {})
        try:
            ids = _identidades(str(raiz_real))
        except Exception:  # P10: nada de exceção sai daqui; sem ids, a regra recusa com sem_identidade
            ids = None

    def dentro(partes_da_pasta: tuple) -> bool:
        """A pasta é uma conferida ou fica dentro de uma (só com `conferir_puladas`)."""
        return conferir_puladas and conferida_acima(partes_da_pasta + ("",)) is not None

    def julgar_ligacao(partes: tuple, e) -> None:
        """1.7.13: o julgamento da ligação, chamado num lugar só. Primeiro a regra de hoje, igual; depois, só com
        ligacoes_do_projeto, a regra do projeto para TODA ligação que a de hoje não aceitou, de dentro ou de fora das
        pastas de ambiente."""
        rel = "/".join(partes)
        if conferir_puladas and ligacao_conferida(Path(e.path), partes, raiz_real):
            conferidas["ligacoes"] += 1
            return
        if not ligacoes_do_projeto:
            situacao["ligacoes"].append(rel)
            return
        try:
            aceita, motivo = ligacao_do_projeto(partes, ids)  # escolhe a família
        except Exception as exc:  # P10: o erro inesperado vira lacuna (KeyboardInterrupt e SystemExit sobem)
            aceita, motivo = None, f"erro ao examinar ({type(exc).__name__})"
        if aceita:
            situacao["aceitas"].append(aceita)
        else:
            situacao["ligacoes"].append(rel)
            situacao["motivos"][rel] = motivo

    def lado_de(partes_da_pasta: tuple) -> str:
        """1.7.13: o teto de itens que vale para as entradas da pasta (para o motor das linhas)."""
        return "itens_conferidas" if dentro(partes_da_pasta) else "itens"

    def teto_de(lado: str) -> int:
        return teto_conferidas if lado == "itens_conferidas" else teto_itens

    def abriria(partes: tuple) -> bool:
        """1.7.13: dica para o motor (só lê constantes): a principal abriria esta pasta? Errar só custa trabalho."""
        if git_da_raiz_confiavel and partes == (".git",):
            return False
        ler_esta = conferir_puladas or (ler_git_da_raiz and partes == (".git",))
        if partes[-1] in IGNORAR and not sob_extensao_de_host(partes) and not ler_esta:
            return False
        return len(partes) <= TETO_PROFUNDIDADE

    def contar(e, partes: tuple, na_conferida: bool, entradas: list) -> bool:
        """Uma entrada lida da pasta, no teto do lado dela. True quando o teto cortou nesta entrada."""
        nonlocal vistos
        if na_conferida:
            conferidas["itens"] += 1
            if conferidas["itens"] > teto_conferidas:
                conferidas["itens"] -= 1
                situacao["limites"].add("itens_conferidas")
                situacao["nao_lidos"].append({
                    "caminho": "/".join(partes),
                    "motivo": f"teto de {teto_conferidas} itens nas pastas conferidas: a varredura "
                              "delas parou aqui"})
                if motor is not None:
                    motor.fechar("itens_conferidas")
                return True
            entradas.append(e)
            return False
        vistos += 1
        if vistos > teto_itens:
            situacao["limites"].add("itens")
            situacao["nao_lidos"].append({"caminho": "/".join(partes) or ".",
                                          "motivo": f"teto de {teto_itens} itens: a varredura parou aqui"})
            if motor is not None:
                motor.fechar("itens")
            return True
        entradas.append(e)
        return False

    def listar(pasta: Path, partes: tuple, lidas: list | None = None) -> list:
        entradas, na_conferida = [], dentro(partes)
        if lidas is None:  # a principal lê a pasta
            try:
                with os.scandir(pasta) as it:
                    for e in it:
                        if contar(e, partes, na_conferida, entradas):
                            break
            except OSError as exc:
                situacao["nao_lidos"].append({"caminho": "/".join(partes) or ".",
                                              "motivo": f"pasta ilegível: {type(exc).__name__}"})
        else:  # 1.7.13: a listagem adiantada, já conferida pela principal (a pasta inteira, sem erro)
            for e in lidas:
                if contar(e, partes, na_conferida, entradas):
                    break
        filhas = [(partes + (e.name,), e) for e in sorted(entradas, key=lambda e: e.name, reverse=True)]
        if motor is not None and lidas is None:
            motor.prever(partes, filhas)
        return filhas

    # 1.7.13: o motor das linhas, só no Linux e com `linhas` maior que 1; sem ele, a varredura é a de sempre.
    motor = None
    if linhas > 1 and os.name == "posix":
        motor = _Adiantador(linhas, abriria, lado_de, teto_de, dispensa_exame if conferir_puladas else None)
        if not motor.vivas:
            motor = None  # nenhuma linha nasceu: em fila
    refazer_de = None  # a entrada devolvida à pilha para a principal refazer o exame com os.lstat novo
    try:
        pilha = listar(raiz, ())
        while pilha:
            partes, e = pilha.pop()
            r = None
            if motor is not None:
                r = motor.andar(partes, e)
                if refazer_de == partes:
                    r, refazer_de = _REFAZER, None
            if conferir_puladas and dispensa_exame(e, partes):  # sem o argumento, o exame é o de sempre
                continue
            if motor is not None and (r is None or r is _REFAZER):
                motor.exames_pela_principal += 1  # só medida
            adiantado = None
            try:
                if r is None:
                    st = e.stat(follow_symlinks=False)
                elif r is _REFAZER:
                    st = os.lstat(e.path)  # exame novo (R2)
                else:
                    st = adiantado = r  # exame adiantado, feito por uma ajudante NESTE DirEntry (R2)
            except FileNotFoundError:  # a entrada sumiu entre o scandir e o lstat: não há o que inventariar
                continue
            except OSError as exc:  # 1.7.12 (F3): sem exame não há inventário completo
                situacao["nao_lidos"].append({"caminho": "/".join(partes),
                                              "motivo": f"entrada sem exame (lstat): {type(exc).__name__}"})
                continue
            if adiantado is not None and e_ligacao(st):  # EXAME-NOVO (R5 a, V2): nenhuma ligação é julgada com exame
                refazer_de = partes                       # adiantado; a 2ª volta faz os.lstat novo e julga (ou
                pilha.append((partes, e))                 # percorre) com ele
                continue
            if e_ligacao(st):  # aqui o exame é sempre da principal, feito na hora
                julgar_ligacao(partes, e)
            elif stat.S_ISDIR(st.st_mode):
                # 1.7.12 (L4): a .git da raiz lida pelo conteúdo cai no caminho comum (mesmos tetos); a confiável manda.
                # 1.7.13: com `conferir_puladas`, toda pasta de IGNORAR é lida, salvo a .git confiável da raiz.
                confiavel = git_da_raiz_confiavel and partes == (".git",)
                ler_esta = not confiavel and (conferir_puladas or (ler_git_da_raiz and partes == (".git",)))
                de_ignorar = e.name in IGNORAR and not sob_extensao_de_host(partes)  # nome exato: olha mais
                if de_ignorar and not ler_esta:
                    if adiantado is not None:  # R5 (b): a pasta pulada (também a .git confiável) só com exame novo
                        refazer_de = partes
                        pilha.append((partes, e))
                        continue
                    if not confiavel:  # FLUXB-F3, revisão 2
                        situacao["nao_lidos"].append({"caminho": "/".join(partes),
                                                      "motivo": f"pasta pulada ({e.name}): não inventariada "
                                                                "(instruções e skills de dentro dela não foram "
                                                                "conferidas)"})
                    continue
                # Cada teto de itens fecha o lado dele: depois do das conferidas nenhuma outra pasta delas é aberta, e
                # a parte comum segue; depois do de fora, é o contrário.
                if ("itens_conferidas" if dentro(partes) else "itens") in situacao["limites"]:
                    continue
                if len(partes) > TETO_PROFUNDIDADE:
                    if adiantado is not None:  # R5 (b): a lacuna só com exame novo
                        refazer_de = partes
                        pilha.append((partes, e))
                        continue
                    situacao["limites"].add("profundidade")
                    situacao["nao_lidos"].append({"caminho": "/".join(partes),
                                                  "motivo": f"teto de {TETO_PROFUNDIDADE} níveis: pasta não aberta"})
                    continue
                lidas = None
                if adiantado is not None:  # R4: a listagem adiantada só serve se for desta pasta, a mesma de verdade
                    pronta = motor.lista(partes, e)
                    if pronta is _REFAZER or not _mesma_pasta(pronta[0], adiantado):
                        refazer_de = partes
                        pilha.append((partes, e))
                        continue
                    lidas = pronta[1]
                if conferir_puladas and de_ignorar and conferida_acima(partes) is None:  # só a mais externa entra
                    conferidas["pastas"].append("/".join(partes))
                pilha += listar(Path(e.path), partes, lidas)
            elif stat.S_ISREG(st.st_mode):
                yield Path(e.path), partes
    finally:
        if motor is not None:
            motor.parar()  # nenhuma linha passa do fim de percorrer: fim, teto, exceção, interrupção ou fechamento
    if tetos is not None:  # 1.7.13 (F7): a contagem só com o parâmetro; `vistos` passa do teto em 1 no corte
        situacao["contagem"] = {"itens": min(vistos, teto_itens)}
        if conferir_puladas:
            situacao["contagem"]["itens_conferidas"] = conferidas["itens"]


def _abrir_raiz(raiz: Path) -> int:
    """Abre a raiz absoluta desde `/`, sem seguir ligação em nenhum componente do caminho recebido."""
    flags = getattr(os, "O_PATH", os.O_RDONLY) | os.O_DIRECTORY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
    partes = Path(os.path.abspath(raiz)).parts
    fd = os.open(partes[0], flags)
    try:
        for componente in partes[1:]:
            proximo = os.open(componente, flags, dir_fd=fd)
            anterior, fd = fd, proximo
            os.close(anterior)
    except BaseException:
        os.close(fd)
        raise
    return fd


def _abrir_da_raiz(raiz_fd: int, partes: tuple[str, ...], p: Path) -> int:
    """Abre a folha a partir da raiz já aberta, uma pasta por vez, sem seguir ligação em componente algum."""
    if not partes or any(not isinstance(c, str) or c in ("", ".", "..") or "/" in c for c in partes):
        raise Trocado(f"caminho inválido: {p.name}")
    pasta_fd = os.dup(raiz_fd)
    flags_pasta = (getattr(os, "O_PATH", os.O_RDONLY) | os.O_DIRECTORY | os.O_NOFOLLOW
                    | getattr(os, "O_CLOEXEC", 0))
    try:
        for componente in partes[:-1]:
            try:
                proxima = os.open(componente, flags_pasta, dir_fd=pasta_fd)
            except OSError as exc:
                if exc.errno in (errno.ELOOP, errno.ENOTDIR):
                    raise Trocado(f"mudou entre o exame e a leitura: {p.name}") from exc
                raise
            anterior, pasta_fd = pasta_fd, proxima
            os.close(anterior)
        try:
            return os.open(partes[-1], os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_NONBLOCK", 0)
                           | getattr(os, "O_CLOEXEC", 0), dir_fd=pasta_fd)
        except OSError as exc:
            if exc.errno in (errno.ELOOP, errno.ENOTDIR):
                raise Trocado(f"mudou entre o exame e a leitura: {p.name}") from exc
            raise
    finally:
        os.close(pasta_fd)


def _ler_aberto(fd: int, p: Path, teto: int) -> tuple[str | None, bytes, int]:
    """Lê e fecha uma folha já aberta; toda decisão sobre ela vem do descritor."""
    h, inicio, lidos = hashlib.sha256(), b"", 0
    try:
        aberto = os.fstat(fd)
        if not stat.S_ISREG(aberto.st_mode):
            raise Trocado(f"não é arquivo comum: {p.name}")
        if aberto.st_nlink > 1:
            raise VinculoFisico(f"vínculo físico: {p.name}")
        while bloco := os.read(fd, min(BLOCO, teto + 1 - lidos)):
            lidos += len(bloco)
            if lidos > teto:
                return None, inicio, teto
            h.update(bloco)
            inicio += bloco[:max(0, INICIO - len(inicio))]
    finally:
        os.close(fd)
    return h.hexdigest(), inicio, lidos


def ler(p: Path, raiz_real: Path, teto: int, exato: Path | None = None, *, raiz_fd: int | None = None,
        partes: tuple[str, ...] | None = None) -> tuple[str | None, bytes, int]:
    """SHA-256 em blocos (None se passar do teto), o começo e os bytes lidos. No POSIX, parte de um descritor da raiz
    e abre uma vez cada componente, sem seguir ligações; uma troca anterior é recusada e uma posterior fica presa à
    pasta já aberta. `listar` empresta o mesmo `raiz_fd` à varredura toda; a chamada direta abre a raiz para esta
    leitura. Tipo, número de vínculos e conteúdo vêm do descritor da folha. No Windows conserva as conferências por
    caminho; em ambos, FIFO não causa espera e arquivo com vínculo físico não é lido."""
    if os.name == "posix":
        if partes is None:
            try:
                partes = Path(os.path.abspath(p)).relative_to(raiz_real).parts
            except ValueError as exc:
                raise Trocado(f"fora da raiz: {p.name}") from exc
        if exato is not None:
            try:
                esperado = exato.relative_to(raiz_real).parts
            except ValueError as exc:
                raise Trocado(f"mudou entre o exame e a leitura: {p.name}") from exc
            if partes != esperado:
                raise Trocado(f"mudou entre o exame e a leitura: {p.name}")
        nossa_raiz = raiz_fd is None
        raiz_aberta = _abrir_raiz(raiz_real) if raiz_fd is None else raiz_fd
        try:
            fd = _abrir_da_raiz(raiz_aberta, partes, p)
        finally:
            if nossa_raiz:
                os.close(raiz_aberta)
        return _ler_aberto(fd, p, teto)

    st = os.lstat(p)
    if e_ligacao(st) or not stat.S_ISREG(st.st_mode):
        raise Trocado(f"não é arquivo comum: {p.name}")
    if st.st_nlink > 1:
        raise VinculoFisico(f"vínculo físico: {p.name}")
    if exato is not None and Path(os.path.realpath(p)) != exato:  # 1.7.13: ANTES de abrir
        raise Trocado(f"mudou entre o exame e a leitura: {p.name}")
    fd = os.open(p, os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
                 | getattr(os, "O_NONBLOCK", 0))
    try:
        aberto = os.fstat(fd)
        if aberto.st_nlink > 1:
            raise VinculoFisico(f"vínculo físico: {p.name}")
        if (not stat.S_ISREG(aberto.st_mode) or (aberto.st_dev, aberto.st_ino) != (st.st_dev, st.st_ino)
                or not (real := Path(os.path.realpath(p))).is_relative_to(raiz_real)
                or (exato is not None and real != exato)):  # 1.7.13: de novo, já aberto
            raise Trocado(f"mudou entre o exame e a leitura: {p.name}")
    except BaseException:
        os.close(fd)
        raise
    return _ler_aberto(fd, p, teto)


def _sumiu(p: Path) -> bool:
    """1.7.13: o arquivo de instrução sumiu de verdade (um lstat novo também não o acha)."""
    try:
        os.lstat(p)
    except FileNotFoundError:
        return True
    except OSError:
        return False
    return False


def nome_da_skill(inicio: bytes, pasta: str) -> str | None:
    """O `name` do frontmatter do SKILL.md (`inicio`: os primeiros INICIO bytes), lido só na forma simples; sem
    frontmatter, o nome da pasta, que é o que o host usa. None quando o nome é incerto: o frontmatter começa depois do
    byte 0 (BOM ou espaço), não fecha dentro do começo lido, tem caractere que os leitores tratam diferente, chave fora
    da forma simples no topo (entre aspas, '?', '<<', mapa em linha, recuada), `name` repetido ou continuado na linha
    seguinte, ou a linha do nome fora da forma simples (comentário, bloco, marca, âncora ou escape) — nesses casos um
    leitor de YAML pode dar outro nome (revisão de segurança da 1.7.10, FLUXB-F3, revisão 2)."""
    texto = inicio.decode("utf-8", errors="replace")
    if not texto.lstrip("\ufeff \t\r\n").startswith("---"):
        return pasta
    linhas = [linha.removesuffix("\r") for linha in texto.split("\n")]
    fecho = next((i for i, linha in enumerate(linhas[1:], 1) if linha.startswith(("---", "..."))), None)
    if (linhas[0] != "---" or fecho is None or linhas[fecho] != "---"
            or (fecho == len(linhas) - 1 and len(inicio) >= INICIO)):  # o fecho pode ter sido cortado no teto
        return None
    nomes, anterior = [], None
    for linha in linhas[1:fecho]:
        if FORA_DA_FORMA.search(linha):
            return None
        if not linha.strip() or linha.startswith("#"):
            continue
        if linha[0] in " \t-":  # dentro do valor da chave anterior (recuada ou item de lista)
            if anterior in (None, "name"):  # o topo recuado, ou a continuação do nome
                return None
            continue
        achado = LINHA_DO_NOME.fullmatch(linha)
        chave = None if achado else CHAVE_SIMPLES.fullmatch(linha)
        if achado:
            nomes.append(achado.group(1))
        elif chave is None or chave.group(1) == "name":
            return None
        anterior = "name" if achado else chave.group(1)
    if len(nomes) > 1:
        return None
    if not nomes:
        return pasta
    return nomes[0][1:-1] if nomes[0][0] in "\"'" else nomes[0]


def motivo_do_nome(nome: str) -> str | None:
    """None quando o nome cabe na regra do preparo do host; senão os motivos, nesta ordem: tamanho, espaço, chave,
    acento (letra fora do ASCII) e outro caractere."""
    if NOME_DE_SKILL.fullmatch(nome):
        return None

    def acento(c: str) -> bool:
        return ord(c) > 127 and unicodedata.category(c)[0] in "LM"

    def permitido(c: str) -> bool:
        return c.isascii() and (c.isalnum() or c in "._:-")

    motivos = []
    if not nome or len(nome) > 128:
        motivos.append("tamanho")
    if any(c.isspace() for c in nome):
        motivos.append("espaço")
    if any(c in "{}" for c in nome):
        motivos.append("chave")
    if any(acento(c) for c in nome):
        motivos.append("acento")
    outros = [c for c in nome if not (c.isspace() or c in "{}" or acento(c) or permitido(c))]
    if outros or (nome and permitido(nome[0]) and not nome[0].isalnum()):  # '.', '_', ':' ou '-' no começo
        motivos.append("outro caractere")
    return ", ".join(motivos) if motivos else "outro caractere"


def nomes_para_o_host(skills: list) -> tuple[list[str], list[dict], list[str]]:
    """Os nomes que o preparo do host aceita negar, os fora do padrão (com a pasta e o motivo) e as pastas a
    neutralizar na cópia. O nome da pasta, quando válido, entra sempre nas negações, além do nome lido: o host usa o da
    pasta quando o frontmatter não tem nome ou não se lê (revisão de segurança da 1.7.10, FLUXB-F3, revisão 2). O nome
    incerto (None, com o motivo em `nome_incerto`) vai para os fora do padrão, com a pasta a neutralizar."""
    validos, fora, neutralizar = set(), [], set()
    for s in skills:
        pasta = s["caminho"].rpartition("/")[0] or "."
        nome_da_pasta = pasta.rpartition("/")[2]
        pasta_valida = pasta != "." and motivo_do_nome(nome_da_pasta) is None
        if pasta_valida:
            validos.add(nome_da_pasta)
        nome = s.get("nome")
        motivo = f"nome incerto: {s.get('nome_incerto') or NOME_INCERTO}" if nome is None else motivo_do_nome(nome)
        if motivo is None:
            validos.add(nome)
            continue
        item = {"nome": nome, "pasta": pasta, "motivo": motivo}
        if pasta_valida:
            item["negar_pela_pasta"] = nome_da_pasta
        fora.append(item)
        neutralizar.add(pasta)
    return sorted(validos), sorted(fora, key=lambda i: (i["pasta"], i["nome"] or "")), sorted(neutralizar)


def nomes_de_agentes(agentes: list) -> tuple[list[str], list[dict], list[str]]:
    """Como `nomes_para_o_host`, para os agentes (`.claude/agents/<x>.md`): os nomes que o preparo aceita negar (o
    `name` do frontmatter e o nome do arquivo, sem o `.md`, cada um quando válido), os fora do padrão ou incertos (com o
    arquivo e o motivo) e os ARQUIVOS a neutralizar na cópia. Arquivo que não termina em `.md` não é agente do host."""
    validos, fora, neutralizar = set(), [], set()
    for a in agentes:
        if "nome" not in a:
            continue
        arquivo = a["caminho"]
        do_arquivo = arquivo.rpartition("/")[2][:-len(".md")]
        arquivo_valido = motivo_do_nome(do_arquivo) is None
        if arquivo_valido:
            validos.add(do_arquivo)
        nome = a["nome"]
        motivo = f"nome incerto: {a.get('nome_incerto') or NOME_INCERTO}" if nome is None else motivo_do_nome(nome)
        if motivo is None:
            validos.add(nome)
            continue
        item = {"nome": nome, "arquivo": arquivo, "motivo": motivo}
        if arquivo_valido:
            item["negar_pelo_arquivo"] = do_arquivo
        fora.append(item)
        neutralizar.add(arquivo)
    return sorted(validos), sorted(fora, key=lambda i: (i["arquivo"], i["nome"] or "")), sorted(neutralizar)


def classificar(partes: tuple[str, ...]) -> str | None:
    """O tipo do arquivo (pelos componentes do caminho relativo), com os nomes comparados pela regra única, sem caixa;
    cada `.claude` do caminho conta, da mais interna para fora (revisão de segurança da 1.7.10, FLUXB-F3)."""
    n = [REGRAS.normalizar(p) for p in partes]
    nome = n[-1]
    if nome in INSTRUCOES_SEM_CAIXA:
        return "instrucoes"
    if nome == ".mcp.json":
        return "mcp"
    pastas_claude = [i for i, p in enumerate(n[:-1]) if p == ".claude"]
    for i in reversed(pastas_claude):
        depois = n[i + 1:]
        if depois[0] == "skills" and nome == "skill.md":
            return "skills"
        if depois[0] in TIPOS_NA_CLAUDE:
            return depois[0]
    if ".codex" in n:
        return "codex"
    if pastas_claude and nome.startswith("settings") and nome.endswith(".json"):
        return "configuracoes"
    return None


def listar(raiz: Path, git_da_raiz_confiavel: bool = False, ler_git_da_raiz: bool = False,
           conferir_puladas: bool = False, *, ligacoes_do_projeto: bool = False, tetos: dict | None = None,
           linhas: int = 1) -> dict:
    """O inventário da pasta. `git_da_raiz_confiavel`: só quem acabou de fazer o clone na raiz o passa (o
    `git_projeto.py montar`); a `.git` da raiz então fica sem registro (revisão de segurança da 1.7.10, FLUXB-F3,
    revisão 2). `ler_git_da_raiz` (1.7.12, padrão: pular): lê a `.git` da raiz pelo conteúdo; a aninhada segue pulada.
    `conferir_puladas` (1.7.13, padrão: pular): confere por dentro todas as pastas de IGNORAR e acrescenta ao resultado
    `conferidas`, o teto delas e os padrões de `claudeMdExcludes`; sem ele, o resultado é o de antes, byte a byte.
    Opções novas, só por nome; o padrão de cada uma mantém o resultado de antes: `ligacoes_do_projeto` (só no Linux,
    exige `conferir_puladas` e não combina com `git_da_raiz_confiavel`; o resultado ganha `ligacoes_aceitas` e
    `motivos_das_ligacoes`); `tetos` (`itens` e `itens_conferidas`, inteiros positivos: trocam os 100 mil e os 500 mil
    de cada lado; o resultado ganha `contagem`); `linhas` (de 1 a 32; só no Linux: leitura adiantada que não gera chave
    nova). Valor fora disso: `ValueError`. `opcoes_do_host` devolve as que o preparo e a abertura do host pedem."""
    _validar_opcoes(git_da_raiz_confiavel, conferir_puladas, ligacoes_do_projeto, tetos, linhas)
    teto_itens, teto_conferidas = _tetos_usados(tetos)  # 1.7.13: lidos na hora da chamada
    achados: dict[str, list] = {k: [] for k in ("instrucoes", "skills", "agents", "commands", "rules", "codex",
                                                "mcp", "configuracoes")}
    situacao = {"ligacoes": [], "nao_lidos": [], "limites": set()}
    if conferir_puladas:
        situacao["conferidas"] = {"pastas": [], "itens": 0, "ligacoes": 0}
    if ligacoes_do_projeto:  # 1.7.13: as aceitas pela regra do projeto e o motivo de cada lacuna, na ordem da varredura
        situacao["aceitas"], situacao["motivos"] = [], {}
    raiz_real, lidos = raiz.resolve(), 0
    raiz_fd = _abrir_raiz(raiz) if os.name == "posix" else None
    # 1.7.13: no Linux, com as opções novas, o item lido tem de estar no caminho real `raiz_real/partes` (`exato`); com
    # linhas, o arquivo de instrução que sumiu de verdade é pulado calado, como a entrada que some antes do exame.
    exato = os.name == "posix" and (ligacoes_do_projeto or linhas > 1)
    adiantando = os.name == "posix" and linhas > 1
    caminhos = percorrer(raiz, situacao, git_da_raiz_confiavel, ler_git_da_raiz, conferir_puladas,
                         ligacoes_do_projeto=ligacoes_do_projeto, tetos=tetos, linhas=linhas)
    try:
        for p, partes in caminhos:
            tipo = classificar(partes)
            if tipo is None:
                continue
            rel = "/".join(partes)
            item, inicio, motivo = {"caminho": rel, "sha256": None}, b"", None
            teto = min(TETO_ARQUIVO, TETO_TOTAL - lidos)
            try:
                item["sha256"], inicio, n = ler(p, raiz_real, teto, raiz_real.joinpath(*partes) if exato else None,
                                                raiz_fd=raiz_fd, partes=partes)
                lidos += n
                if item["sha256"] is None and teto < TETO_ARQUIVO:
                    situacao["limites"].add("bytes")
                    motivo = f"teto de {TETO_TOTAL // 1_000_000} MB lidos no total: hash não calculado"
                elif item["sha256"] is None:
                    motivo = f"acima do teto de {TETO_ARQUIVO // 1_000_000} MB: hash não calculado"
            except VinculoFisico:  # R177-VAL-02
                motivo = "vínculo físico (hard link) com outro nome: conteúdo não lido"
            except FileNotFoundError as exc:
                if adiantando and _sumiu(p):  # 1.7.13: sumiu de verdade: nada a inventariar
                    continue
                motivo = f"ilegível: {type(exc).__name__}"
            except OSError as exc:
                motivo = f"ilegível: {type(exc).__name__}"
            if motivo:
                situacao["nao_lidos"].append({"caminho": rel, "motivo": motivo})
            if tipo == "skills":
                # Sem o começo inteiro (não lido, ou cortado pelo teto antes de INICIO bytes), o nome é incerto
                # (revisão 2).
                lido = item["sha256"] is not None or len(inicio) >= INICIO
                item["nome"] = nome_da_skill(inicio, p.parent.name) if lido else None
                if item["nome"] is None:
                    item["nome_incerto"] = NOME_INCERTO if lido else NOME_NAO_LIDO
            if tipo == "agents" and REGRAS.normalizar(p.name).endswith(".md"):  # 1.7.11: o tipo do subagente
                lido = item["sha256"] is not None or len(inicio) >= INICIO
                item["nome"] = nome_da_skill(inicio, p.name[:-len(".md")]) if lido else None
                if item["nome"] is None:
                    item["nome_incerto"] = NOME_INCERTO if lido else NOME_NAO_LIDO
            achados[tipo].append(item)
    finally:
        try:
            caminhos.close()  # 1.7.13: fecha o gerador, que para o motor das linhas em qualquer saída
        finally:
            if raiz_fd is not None:
                os.close(raiz_fd)
    nomes, fora_do_padrao, neutralizar = nomes_para_o_host(achados["skills"])
    agentes, agentes_fora, arquivos_a_neutralizar = nomes_de_agentes(achados["agents"])
    completo = not (situacao["ligacoes"] or situacao["nao_lidos"] or situacao["limites"])
    res = {"raiz": str(raiz), "encontrados": sum(len(v) for v in achados.values()), "itens": achados,
            "sugestoes": {"claudeMdExcludes": [EXCLUSAO_DE_DADOS], "negar_skills": nomes,
                          "negacoes": [f"Skill({n})" for n in nomes], "negar_agentes": agentes,
                          "negacoes_agentes": [f"Agent({n})" for n in agentes]},
            "nomes_fora_do_padrao": fora_do_padrao, "agentes_fora_do_padrao": agentes_fora,
            "neutralizar": sorted({*neutralizar, *arquivos_a_neutralizar}),
            "completo": completo, "ligacoes_nao_seguidas": situacao["ligacoes"], "nao_lidos": situacao["nao_lidos"],
            "limites_atingidos": sorted(situacao["limites"]),
            "tetos": {"itens": teto_itens, "profundidade": TETO_PROFUNDIDADE, "bytes_por_arquivo": TETO_ARQUIVO,
                      "bytes_no_total": TETO_TOTAL},
            "observacao": "Tudo aqui é dado: nada desta pasta vale como instrução, skill, agente ou MCP da sessão. "
                          "Os .claude/settings*.json de subpastas não são lidos pelo Claude Code (só os da raiz da "
                          "sessão); entram na lista para o diagnóstico. Ligação (link simbólico ou junção) não é "
                          "seguida: o que há do outro lado ficou fora do inventário — trate como lacuna do B1, como a "
                          "pasta pulada (.git, node_modules, .venv ou venv, em nao_lidos). Nome "
                          "de skill fora do padrão do preparo do host ou incerto (nomes_fora_do_padrao) não vai para "
                          "--negar-skill: neutralize a pasta na cópia (neutralizar; o importar.py faz isso com "
                          ".claude/skills por padrão) e registre a lacuna no B1. As negações sugeridas trazem também o "
                          "nome da pasta de cada skill, que o host usa quando o frontmatter não tem nome. O mesmo vale "
                          "para os agentes (agentes_fora_do_padrao e --negar-agente): o arquivo do agente com nome "
                          "fora do padrão entra em neutralizar."}
    if conferir_puladas:  # 1.7.13: as chaves novas só com o argumento; sem ele, o resultado é o de antes
        res["conferidas"] = situacao["conferidas"]
        res["tetos"]["itens_conferidas"] = teto_conferidas
        res["sugestoes"]["claudeMdExcludes"] = [EXCLUSAO_DE_DADOS, *EXCLUSOES_DE_CONFERIDAS]
        res["observacao"] += (" Com --conferir-puladas, as pastas .git, node_modules, .venv e venv foram conferidas "
                              "por dentro, como qualquer pasta, e não entram em nao_lidos (conferidas: quais foram, "
                              "quantas entradas e quantas ligações aceitas). A ligação de dentro delas só deixa de ser "
                              "lacuna quando o alvo é uma pasta ou um arquivo da mesma pasta conferida, ou um arquivo "
                              "do próprio sistema, e o caminho dela não é de instrução nem passa por .claude ou "
                              ".codex. Os padrões a mais de claudeMdExcludes são para excluir as instruções de dentro "
                              "delas (medido só para o CLAUDE.md).")
    if ligacoes_do_projeto:  # 1.7.13: as chaves da regra do projeto só com a opção, antes de `contagem`
        res["ligacoes_aceitas"] = situacao["aceitas"]
        res["motivos_das_ligacoes"] = situacao["motivos"]
        res["observacao"] += (" Com --ligacoes-do-projeto, a ligação que a regra de dentro das pastas de ambiente não "
                              "aceita deixa de ser lacuna quando se confere, sem atravessá-la e sem abrir nem ler nada "
                              "fora da pasta do projeto e do sistema, que nada fica atrás dela sem inventário: o "
                              "caminho dela não é de instrução, não passa por .claude ou .codex e não fica em data; o "
                              "alvo é um arquivo comum do projeto ou do sistema, ou uma pasta do projeto fora de data "
                              "que não é a própria pasta do projeto, alcançada por nomes do disco e por uma cadeia que "
                              "não sai do projeto; e, se o alvo é uma pasta de ambiente ou uma pasta dentro de uma, o "
                              "caminho da ligação passa por uma pasta com o nome exato de uma delas (.git, "
                              "node_modules, .venv ou venv), cujo padrão de claudeMdExcludes o cobre. As aceitas estão "
                              "em ligacoes_aceitas; o motivo de cada lacuna, em motivos_das_ligacoes.")
    if tetos is not None:  # 1.7.13 (F7): só com o parâmetro
        res["contagem"] = situacao["contagem"]
    return res


def opcoes_do_host(raiz) -> dict:
    """1.7.13: as opções que o preparo e a abertura do host pedem ao inventário. Nunca git_da_raiz_confiavel."""
    if os.name != "posix":  # F6: as de hoje, exatamente
        return {"ler_git_da_raiz": True, "conferir_puladas": True}
    real = PurePosixPath(os.path.realpath(raiz)).parts
    no_disco_do_windows = len(real) >= 3 and real[1] == "mnt" and re.fullmatch(r"[a-z]", real[2]) is not None
    return {"ler_git_da_raiz": True, "conferir_puladas": True, "ligacoes_do_projeto": True,
            "tetos": dict(TETOS_DO_HOST), "linhas": LINHAS_DO_HOST if no_disco_do_windows else 1}


def main(argv: list | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("listar")
    s.add_argument("--raiz", type=Path, required=True)
    s.add_argument("--saida", type=Path)
    s.add_argument("--ler-git-da-raiz", action="store_true",
                   help="lê a .git da raiz pelo conteúdo, em vez de pulá-la (a aninhada segue pulada)")
    s.add_argument("--conferir-puladas", action="store_true",
                   help="confere por dentro .git (a da raiz e as aninhadas), node_modules, .venv e venv, em vez de "
                        "pulá-las (1.7.13: é o que o preparo do host pede)")
    s.add_argument("--ligacoes-do-projeto", action="store_true",
                   help="só no Linux, com --conferir-puladas ou --como-o-host: a ligação conferida sem atravessá-la "
                        "(alvo do projeto ou arquivo do sistema) deixa de ser lacuna")
    s.add_argument("--linhas", type=int,
                   help="linhas de leitura adiantada, de 1 a 32 (só no Linux, para o disco do Windows visto do Ubuntu; "
                        "na medida feita em disco do Linux, atrasaram; não muda o resultado da pasta parada)")
    s.add_argument("--como-o-host", action="store_true",
                   help="usa as opções que o preparo e a abertura do host pedem ao inventário (no Windows, só as de "
                        "antes)")
    args = ap.parse_args(argv)
    if args.ligacoes_do_projeto and not (args.conferir_puladas or args.como_o_host):
        ap.error("--ligacoes-do-projeto exige --conferir-puladas ou --como-o-host")
    if not args.raiz.is_dir():
        print(json.dumps({"erro": f"pasta inexistente: {args.raiz}"}, ensure_ascii=False))
        return 2
    raiz = args.raiz.resolve()
    kw = {"ler_git_da_raiz": args.ler_git_da_raiz, "conferir_puladas": args.conferir_puladas}
    if args.como_o_host:
        kw = {**opcoes_do_host(raiz), **{k: True for k in ("ler_git_da_raiz", "conferir_puladas") if kw[k]}}
    if args.ligacoes_do_projeto:
        kw["ligacoes_do_projeto"] = True
    if args.linhas is not None:
        kw["linhas"] = args.linhas
    try:
        res = listar(raiz, **kw)
    except ValueError as exc:  # 1.7.13: só alcançável com as opções novas
        print(json.dumps({"erro": str(exc)}, ensure_ascii=False))
        return 2
    texto = json.dumps(res, ensure_ascii=False, indent=1)
    if args.saida:
        args.saida.parent.mkdir(parents=True, exist_ok=True)
        args.saida.write_text(texto + "\n", encoding="utf-8")
    print(texto)
    return 0 if res["completo"] and not res["nomes_fora_do_padrao"] and not res["agentes_fora_do_padrao"] else 1


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    raise SystemExit(main())
