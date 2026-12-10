# Atualização 1.7.13: o modo sem perguntas do Ubuntu e os subagentes nos projetos com ambiente na pasta

Escrita em 03/12/2026, a pedido do titular, que pediu uma versão só com os dois problemas mais urgentes das sessões de
projeto no Ubuntu. Os outros itens previstos ficam para a versão seguinte.

- **A. O modo sem perguntas continuava perguntando.** O titular liga o modo sem perguntas na sessão (Shift+Tab; a
  sessão abre com ele desligado, DECISAO-010) e o Claude Code continuava pedindo permissão a cada comando do Bash que
  lê fora da pasta do projeto: `cd <fora da pasta> && ...`, `ls <raiz>`, `cat /etc/...`, `cd <pasta> && python3 -c
  ...` (o `python3 -c ...` sozinho, sem ler fora, já rodava pelo modo). Causa, medida em 03/12/2026 no Claude Code
  2.1.316 (bancada e leitura do programa, sem executá-lo): o perfil de cada projeto liga
  `permissions.blockReadsOutsideWorkingDirectories`, e a pergunta dessa proteção é uma das que o modo sem perguntas não
  dispensa (classe `outsideReadsBlocked`, marcada `bypassImmune`). Na mesma bancada (raiz em `/mnt/<letra>`, sem login,
  sandbox ligado), a mesma leitura escrita entre parênteses, com `bash -c '...'` ou com `$(...)` rodou sem pergunta:
  nesse estado a pergunta não era barreira, só interrupção.
- **B. Quatro de sete projetos abriam sem a ferramenta de subagentes.** Desde a 1.7.11.1, o projeto cujo inventário
  das instruções aninhadas fica parcial sai sem a ferramenta `Agent`. E o inventário pulava sempre `node_modules`,
  `.venv`, `venv` e a `.git` de subpasta; cada pasta pulada deixava o inventário parcial. Projeto com ambiente Python
  ou Node dentro da pasta nunca tinha subagentes. Medido em 03/12/2026 nos perfis em uso: quatro de sete sem a
  ferramenta. A causa foi conferida pasta a pasta em um deles; nos outros três, a mesma regra explica.

A skill vai para 1.7.13. O kit continua 1.7.12: o banco e o kit da raiz não mudam. Mudam um hook novo, o guarda de
leitura (`guarda_leitura.py`, na tabela abaixo), o preparo do host, o modelo do perfil do Ubuntu, o lançador (uma linha
de aviso), o inventário das instruções aninhadas, a lista de hooks do ensaio do canário, os testes e os textos. Os
outros hooks que já existiam e o perfil do Windows não mudam.

## O que muda

| Peça | 1.7.12.1 | 1.7.13 |
|---|---|---|
| Hook `assets/hooks/modo_sem_perguntas.py` | não existia | hook do evento `PermissionRequest`: com o modo sem perguntas ligado, responde "pode" à pergunta de um comando simples do Bash, decidindo só pelo texto do comando; nunca nega e nunca muda regra, modo nem o comando |
| Perfil de projeto do Ubuntu (`assets/host/wsl/settings.wsl.json`) | sem o evento `PermissionRequest`; `claudeMdExcludes` só com `**/projects/*/data/**` | o hook registrado no `PermissionRequest`, só para o Bash, com prazo de 10 s e falha que não bloqueia; `claudeMdExcludes` ganha `**/.git/**`, `**/.venv/**`, `**/node_modules/**` e `**/venv/**` |
| Conferência do perfil do Ubuntu (`assets/host/preparo_host.py`) | recusa `excludedCommands`, o comando fora do sandbox e a leitura fora da pasta liberada | recusa também `permissions.ask`, `permissions.defaultMode`, outro hook no `PermissionRequest` e a falta de um dos quatro padrões novos de `claudeMdExcludes` |
| Relatório do preparo do Ubuntu | não fala do modo | um aviso sobre o modo sem perguntas: o que ele passa a fazer na versão medida do Claude Code, ou que volta a perguntar na versão não medida |
| `preparar-maquina.ps1` | copia 8 hooks para `<raiz>/.claude/hooks` | copia 9, o novo incluído; o perfil do Windows não o registra |
| Inventário das instruções aninhadas (`scripts/instrucoes_aninhadas.py`) | pula `node_modules`, `.venv`, `venv` e a `.git` de subpasta; cada uma deixa o inventário parcial | com `--conferir-puladas`, que o preparo e a abertura passam a pedir, percorre essas pastas como qualquer outra; no Ubuntu, o preparo e a abertura pedem também `--ligacoes-do-projeto`, os tetos do host e, em disco do Windows montado, várias linhas de leitura (`--como-o-host` repete tudo); sem as opções, o resultado é o de antes |
| Projeto com ambiente Python ou Node na pasta | inventário sempre parcial: perfil sem a ferramenta `Agent` | inventário completo quando nada mais impede: perfil com a `Agent`, depois do preparo do projeto |
| Projeto com ligação para arquivo ou pasta comum do próprio projeto, ou para arquivo do sistema, ou com o nome de uma pasta de ambiente no caminho | inventário parcial: perfil sem a ferramenta `Agent` | inventário completo no Ubuntu: perfil com a `Agent`; no Windows a ligação segue lacuna |
| Guarda de leitura (`assets/hooks/guarda_leitura.py`): o caminho e o padrão de Read, Grep e Glob | em algumas formas de escrever o caminho ou o padrão (as da coluna ao lado), o guarda julgava um caminho e o programa abria outro, que podia ficar em `state/`, em outro projeto ou em `data/`. O estouro do orçamento de trabalho do guarda, ao calcular as formas da raiz da fundação (ou da pasta da busca), era engolido e a raiz ficava só com a forma escrita: com a raiz configurada por uma ligação ou junção, uma busca na pasta real de `state/` ou de outro projeto, com um pedido montado para gastar o orçamento, passava. E, no Windows, o caminho que é só a letra da unidade com dois-pontos (`E:`, sem barra) era julgado só como a raiz da unidade, e o programa o resolve para a pasta atual da sessão, quando a unidade é a dela: um Glob com ele e um padrão relativo listava nomes de pasta protegida (a `data/` do próprio projeto, no perfil que a fecha). Os defeitos já existiam na 1.7.12.1 | o guarda julga também o que o programa lê: o caminho sem os brancos das pontas; o `~nome` como nome relativo; o padrão absoluto do Glob como o programa o abre (o trecho sem curinga é a pasta, e o resto vale a partir dela); o padrão relativo do Glob que repete o fim da pasta da busca, também sem ele; o padrão que o programa de busca não lê como positivo (começa com `!` ou `#`, ou fica vazio) como "tudo" a partir da pasta da busca; o filtro com barra também a partir da pasta da sessão; o caminho que é só a letra da unidade (`E:`), no Windows, também como a pasta atual da sessão (a leitura de antes, a raiz da unidade, fica); e, fora do Windows, a barra invertida antes de `..` como parte de um nome. O estouro do orçamento de trabalho do guarda, em qualquer ponto da decisão, passa a negar (a negação de sempre, "padrão sem leitura simples"), e a raiz e a pasta da busca nunca ficam só com a forma escrita. É mudança intencional: alguns pedidos de busca passam a ser negados (por exemplo, o Glob de caminho absoluto sem curinga numa pasta que contém pasta protegida, como a raiz da fundação (`<raiz>/AGENTS.md`): para um arquivo certo, use Read). O que o guarda passa a liberar a mais é o que ele declara como limite aceito: `projects/<projeto da sessão><branco>`, nome que a fundação não cria, é lido como o do próprio projeto (como já ocorria com ponto e espaço) |
| Agente aninhado de nome incerto (arquivo de `.claude/agents` com o cabeçalho fora da forma simples) | só aviso; o perfil saía com a ferramenta `Agent` | conta como inventário parcial: o perfil sai sem a `Agent` e, com ela aberta, a abertura recusa |
| Registro de negações (`registry/projetos-host.json`) | a soma de nomes era gravada mesmo acima do teto de leitura (262144 bytes); acima dele nenhum projeto abria nem era preparado | o que passaria do teto não é gravado: o comando para, com o tamanho, o limite e os itens que mais ocupam o registro, e o `--simular` faz a mesma conta |
| Recusa da abertura e relatório do preparo, com o inventário parcial | a recusa mandava rodar de novo o preparo do Ubuntu e listava todas as causas possíveis, sem o comando pronto e sem dizer por que cada ligação não foi aceita | a recusa traz o comando do preparo só deste projeto, com o que esperar dele, o motivo das primeiras ligações não aceitas e a orientação da causa que está presente (ligação, profundidade, teto, arquivo que não se lê, agente de nome incerto); o relatório do preparo ganha a linha `uso_dos_tetos` (quanto de cada teto o projeto usa, fora dos avisos); e o preparo do Ubuntu escreve, antes de cada conferência, "Conferindo o projeto <nome>: pode levar alguns minutos..." |
| Lançador (`assets/host/wsl/abrir-sessao.sh`) | sem aviso de demora | uma linha de aviso antes da conferência da abertura, que demora mais nos projetos com ambiente grande |
| Kit | 1.7.12 | 1.7.12 |

### A. O modo sem perguntas

**O que o hook aprova.** Só quando tudo isto vale: o evento é o `PermissionRequest`; a ferramenta é o Bash; o modo da
sessão é o sem perguntas (`bypassPermissions`); o Claude Code que chamou é de versão medida (hoje só a 2.1.316, lida
do processo pai); a sessão não é `--restricted`; o pedido não é para rodar fora do sandbox nem em segundo plano; e o
comando é simples: uma linha, palavras e aspas comuns, `$NOME`, `&&`, `||`, `;`, `|` e redirecionamento, sem `rm` nem
`rmdir` em nenhum lugar do texto. O comando aprovado roda dentro do sandbox do Claude Code, como qualquer outro. As
regras de negação e os guardas valem antes, em qualquer modo: o hook não aprova o que uma regra nega (documentação dos
hooks, lida em 03/12/2026: "the hook can't approve what a deny rule refuses").

**O que o hook nunca aprova.** Fora do modo sem perguntas, nada: no modo normal a sessão pergunta como antes. Com o
modo ligado, ele não responde por: comando com `rm` ou `rmdir`; pedido de rodar fora do sandbox ou em segundo plano;
comando que não é simples (substituição `$(...)` ou crase, parênteses, chaves, laço, `if`, função, `<<`, mais de uma
linha, `&` de segundo plano, nome de comando calculado; `eval`, `source` e `trap` escritos por extenso; `.`, `exec` e
as palavras de controle como primeira palavra; um shell escrito por extenso e seguido de opção, como `bash -c`); e as
outras ferramentas. Quando o Claude Code pergunta por um desses, a pergunta aparece ao titular. `Read`, `Grep` e `Glob`
fora da pasta do projeto continuam recusados sem pergunta. Na dúvida ou em erro, o hook não decide.

**O que passa, apesar da lista.** A lista acima olha o texto do comando, palavra por palavra; não é garantia. O
comando que roda outro por dentro sem a palavra escrita por extenso é aprovado: atrás de `command`, `builtin`, `env`,
`timeout`, `find -exec` ou `git -c alias...`, com o nome montado por variável (`b${E}ash -c`, `$SHELL -c`), ou com um
shell lendo a entrada ou um arquivo (`... | sh`, `sh < arquivo`, `bash arquivo.sh`). São 15 formas fixadas no teste do
hook (revisão de segurança, A1). No estado medido, o que elas fazem o modo já fazia sem pergunta: `bash -c '...'` e a
forma entre parênteses rodam por decisão do próprio modo.

**O que o próprio modo já rodava sem perguntar, e continua.** O hook só responde à pergunta que chega a ele; o que o
modo sem perguntas do Claude Code decide sozinho não muda nesta versão. Medido na 2.1.316, com alvos que não existem:
`rm -rf <pasta no topo de um disco>` e `bash -c 'rm -rf ...'` caíram na pergunta do apagar perigoso, e
`... | xargs rm -rf` na pergunta do comando composto; `rm -f <arquivo dentro de uma pasta>`, `rmdir <pasta no topo de
um disco>` e `X=rm; $X -rf ...` rodaram sem pergunta, por decisão do próprio modo. As formas entre parênteses,
`bash -c '...'` e `cat $(...)` também rodam sem pergunta nesse modo. O modo sem perguntas não é filtro de comando
destrutivo, com este hook ou sem ele: com o modo ligado, o que segura os comandos são as regras de negação, os guardas
e a lista de ferramentas.

**As travas do perfil.** O hook responde sem saber qual pergunta chegou: o Claude Code não a entrega, e as sugestões
que vêm no pedido não separam uma da outra. Medido em 03/12/2026: a pergunta da leitura fora da pasta chega com a
sugestão de liberar uma regra de leitura (`cat`, `grep`, `ls`), com a lista de sugestões vazia (`cp <fora> <dentro>`)
e sem sugestão nenhuma (`git -C <fora>`, `cd / && ...`, `tar`, `dd`); a do apagar perigoso, com a lista vazia e sem
sugestão; a de uma regra `ask`, sem sugestão. Por isso o hook decide só pelo texto do comando, e o preparo recusa o
perfil do Ubuntu com `permissions.ask` (o hook responderia por essa pergunta: na bancada, com uma regra `ask` posta
no perfil, o comando da regra rodou sem pergunta), com `permissions.defaultMode` (quem liga o modo é o titular, na
sessão) e com outro hook no `PermissionRequest`. Na pasta do projeto, a abertura só aceita o `settings.local.json`
que tenha só `permissions.allow`.

**Medida com o perfil gerado pelo preparo** (03/12/2026, Claude Code 2.1.316, casa fictícia, modelo roteirizado, sem
login; o modo foi ligado por um hook de bancada, não pelo Shift+Tab). No modo normal, 6 pedidos e nenhum decidido pelo
hook. Com o modo ligado, 14 pedidos: o primeiro foi o que o hook de bancada respondeu para ligar o modo; dos 13
seguintes, este hook aprovou 10, e `cat /etc/hostname &`, `eval cat /etc/hostname` e o pedido de rodar fora do sandbox
ficaram sem resposta e não rodaram. Em mais duas rodadas com o modo ligado, de 20 e de 21 comandos comuns, quase
todos lendo fora da pasta (`git -C`, `grep`, `wc`, `cp`, `tar`, `dd`, `tee`, `ln -s`), todos rodaram: 32 com a
resposta deste hook e 7 por decisão do próprio modo (os outros 2 são os que ligaram o modo).

### B. Os subagentes

**O que o inventário passa a fazer.** Com `--conferir-puladas`, as pastas de nome exato `.git`, `node_modules`,
`.venv` e `venv` são percorridas como qualquer outra, em qualquer nível. A instrução, a skill e o agente postos nelas
aparecem no inventário e seguem o caminho de sempre: o preparo com `--registrar-aninhadas` soma os nomes ao registro
de negações e o perfil os nega (`Skill(<nome>)`, `Agent(<nome>)`); nome que falta no registro faz a abertura recusar,
com o comando pronto; nome com `:` ou de agente embutido faz a abertura recusar até o arquivo sair do projeto. O
agente de nome incerto (arquivo de `.claude/agents` com o cabeçalho fora da forma simples: o nome com que o Claude
Code o carregaria não se sabe, e nenhuma negação pelo nome o cobre) conta como inventário parcial, em qualquer pasta
do projeto: o perfil sai sem a ferramenta `Agent` e, com ela aberta, a abertura recusa, até o arquivo sair ou o
cabeçalho ser escrito na forma simples (uma linha `name: <nome>`). O nome conhecido e fora do padrão segue como antes:
aviso, com a pasta a neutralizar. As entradas de dentro dessas pastas contam num teto à parte. Sem as opções do host,
500 mil dentro e 100 mil fora; o preparo e a abertura do Ubuntu pedem 2 milhões dentro e 1 milhão fora (escolhidos
como pelo menos 3 vezes o maior projeto medido: o maior projeto em uso na fundação em que a versão foi medida, com
189.144 entradas dentro e 264.340 fora, medido pelo titular em 08/12/2026).

**O registro tem teto.** O registro de negações (`registry/projetos-host.json`) é um só para todos os projetos, só
cresce, e o leitor o recusa acima de 262144 bytes. A soma de nomes que passaria desse tamanho não é gravada: o
comando para, com o tamanho, o limite e os itens que mais ocupam o registro, e o `--simular` faz a mesma conta. Antes,
a soma era gravada e, acima do teto, nenhum projeto abria nem era preparado: os arquivos de um projeto paravam os
outros (revisão de segurança, B2). O teto é comum, sem cota por projeto: o que isso deixa de fora está nos limites.

**A ligação não é atravessada, mas pode ser conferida.** Tudo o que este parágrafo diz vale para a pasta que não muda
enquanto o inventário roda; o que acontece quando ela muda está em "Limites", no item da pasta trocada durante a
varredura. Dentro das pastas de ambiente vale a regra de antes (e, no preparo e na abertura do Ubuntu, a conferência
abaixo julga também a ligação que ela não aceitou): a ligação deixa de ser lacuna quando o alvo existe e é pasta ou
arquivo comum da mesma pasta conferida, ou, no Linux, arquivo comum do sistema. Para decidir, essa regra examina o
alvo (segue a ligação para saber o que ele é e resolve o caminho dela); o exame não lê o conteúdo do alvo, e a
varredura não desce pela ligação (o alvo que fica dentro da mesma pasta conferida ela percorre pelo caminho real dele).
Fora delas, no Ubuntu, o preparo e a abertura conferem a ligação sem atravessá-la e sem abrir nem ler nada fora da
pasta do projeto e do sistema. O caminho dela é resolvido passo a passo com `lstat` e `readlink`, que só olham o que
cada nome é e para onde a ligação aponta; para valer como está escrito no disco, o nome de cada pasta do projeto no
caminho é lido da lista da pasta que o contém (a pasta é aberta por descritor para ler essa lista, e só as pastas do
próprio projeto são abertas). Das pastas acima do projeto só se olha, com `lstat`, que são pastas e quais são; o mesmo
`lstat` vale para o caminho que só difere de uma delas, ou da própria pasta do projeto, pela forma do nome (a caixa das
letras ou uma variante Unicode equivalente), que pode ser uma pasta irmã. Nada além do `lstat` acontece ali. O alvo não
é aberto nem lido. A ligação
deixa de ser lacuna quando o caminho dela não é de instrução, não passa por `.claude` nem `.codex` e não fica em
`data`, e o alvo é arquivo comum do projeto, arquivo comum do sistema ou pasta do projeto fora de `data` que não é a
própria pasta do projeto (inclusive uma pasta-mãe da ligação abaixo do projeto). Se o alvo é uma pasta de ambiente ou
uma pasta dentro de uma, a ligação só é conferida quando ela mesma tem o nome exato de uma delas (`.git`,
`node_modules`, `.venv` ou `venv`) ou fica dentro de uma. Seguem lacuna, com o motivo dito em cada item: a pasta em
`data` ou numa pasta de ambiente que o caminho da ligação não nomeia; o alvo na casa do usuário, em outro projeto, em
`state`, na fundação ou em outro disco; a pasta do sistema; o laço para a própria pasta do projeto; a ligação quebrada;
a cadeia que sai do projeto. No Windows toda ligação de fora das pastas de ambiente segue lacuna: quem decide a
ferramenta `Agent` é o preparo do Ubuntu.

**As instruções de dentro dessas pastas.** O perfil exclui dos arquivos de instrução os caminhos `**/.git/**`,
`**/.venv/**`, `**/node_modules/**` e `**/venv/**`. Medido com o perfil gerado pelo preparo (03/12/2026, 2.1.316, casa
fictícia), com a sessão aberta dentro de cada uma dessas pastas. Com a fonte de configuração que o lançador usa
(`--setting-sources local`), nenhum `CLAUDE.md` entrou no contexto, nem o de uma pasta de controle fora das exclusões:
nessa forma, a exclusão é uma segunda camada, sem controle positivo. Com as fontes `local,project`, o `CLAUDE.md`
posto na pasta excluída não entrou e o da pasta de controle entrou. Lido no programa, não medido: a exclusão compara
o caminho como foi escrito, com a caixa exata do nome da pasta. O perfil do Windows não traz esses padrões.

**O custo.** A conferência da abertura percorre a pasta do projeto a cada abertura, agora com o ambiente dentro e com
as ligações conferidas. Quando a pasta fica num disco do Windows visto pelo Ubuntu (`/mnt/<letra>`), o inventário lê
com várias linhas de leitura, que adiantam o trabalho sem decidir nada: numa pasta que não muda durante a
varredura, o resultado é o mesmo.

Medido em 09/12/2026, das 09:41 às 10:01, no Ubuntu, com a máquina parada, no projeto em que a skill é desenvolvida, em
`/mnt/e` (saídas guardadas no projeto de desenvolvimento): 79.877 entradas fora das pastas de ambiente, 3.601 dentro,
151 itens de instrução e nenhuma ligação. O inventário saiu completo e com o mesmo resultado nas oito rodadas no
projeto.

- Com as opções do host (8 linhas): 37,2 s. A primeira rodada do dia levou 66,9 s, e a da prova de igualdade, 36,0 s. A
  faixa medida neste projeto é, então, de 36 a 67 s.
- Com 1 linha, em fila (como a varredura era antes das linhas): 418,7 s, cerca de 11 vezes mais.
- Com 4 linhas: 49,1 s. Com 16 linhas: 38,7 s. Com 8 linhas o tempo de relógio (37,2 s) já é quase o do processador
  (34,8 s): 16 linhas não ganham nada e gastam mais memória.
- A saída com 1 linha e a saída com 8 linhas, pela linha de comando do módulo, são iguais byte a byte (35.860 bytes).
- Memória: pico de 25 MB em fila e de 55 MB com 8 linhas.
- Pré-conferência do mesmo projeto, às 10:06, com a máquina parada: 44 s o projeto e 56 s a chamada inteira.

As linhas servem ao disco do Windows visto do Ubuntu: em disco do Linux, mais linhas atrasam. Medido em 09/12/2026 numa
pasta plana fictícia de 1 milhão de arquivos vazios em `/tmp` (ext4): 150 s com 8 linhas contra 7 s com 1 (pico de
memória de 504 MB e de 392 MB). Por isso o host usa 1 linha ali.

O maior projeto em uso tinha 453.484 entradas no diagnóstico de 08/12/2026. Com o código novo há uma só medida dele: 7
minutos, medido pelo titular em 09/12/2026 na pré-conferência, com a máquina ocupada por outro trabalho. A estimativa
feita antes dessa medida é de 4,9 a 8,7 minutos por abertura e de 9,9 a 17,3 minutos no preparo com
`--registrar-aninhadas` (estimado, não medido). O que vale é o tempo que a pré-conferência medir.

A linha de aviso do lançador diz "alguns minutos", sem número: a única medida do maior projeto em uso é de 7 minutos, e
a estimativa vai a 8,7. O preparo do Ubuntu também avisa antes de cada conferência. Não medido: o maior projeto em uso
com a máquina parada; a abertura de verdade de uma sessão com a ferramenta `Agent` (essa prova é do titular, depois da
liberação); o Windows (lá as linhas de leitura não nascem). A medida de 03/12/2026, antes das linhas, está em
[fontes verificadas](fontes-verificadas.md).

### O projeto sem pasta de origem

O projeto que nasceu na fundação, ou cuja pasta de origem não existe mais, entra no registro de projetos com
`preparo_host.py registrar-projeto --sem-origem` (no lugar de `--origem`); sem `--origem`, não há pasta de origem só
de leitura. As pastas dadas com `--somente-leitura`, neste comando ou num anterior, ficam só de leitura para as
sessões do mesmo jeito. Sem esse registro, o preparo com `--registrar-aninhadas` recusa o projeto e mostra os dois
comandos.

## Ordem numa fundação em uso

1. **Executor:** a liberação da 1.7.13, com a CI num ramo de teste antes do main; depois, publicada e instalada no
   perfil. Na fundação, com o kit igual, só as instruções da raiz são regeneradas.
2. **Titular, com todas as sessões fechadas** (as do Windows e as do Ubuntu), nesta ordem:
   1. No Windows, o preparo da máquina: os passos 0 e 1 da [atualização 1.7.12](atualizacao-1.7.12.md), com os
      mesmos valores. Ele copia o hook novo para `<raiz>/.claude/hooks`. Sem isso, o preparo do Ubuntu para com
      "hook modo_sem_perguntas.py ausente na raiz ou na skill".
   2. No Ubuntu, o preparo de **todos** os projetos: o comando do passo 2 de lá, com `--registrar-aninhadas` no fim.
      Primeiro com `--simular`, depois sem. O relatório traz o aviso do modo sem perguntas. Se o inventário de um
      projeto ficar parcial, o relatório avisa que o perfil dele saiu SEM a ferramenta `Agent`, com os primeiros itens
      que impediram; sem esse aviso, o perfil saiu com ela. Se o seu `~/.local/bin/claude` já aponta para uma versão
      mais nova que a medida, acrescente `--claude-versao 2.1.316`: o canário e o aceite de risco valem por versão do
      Claude Code.

   Pelo código (não medido com o seu login): entre um passo e outro, os lançadores continuam abrindo como antes,
   porque cada um usa a cópia protegida da skill do último preparo do projeto e os hooks que já existiam não mudam.
   O canário aprovado e o aceite de risco continuam valendo: eles se prendem ao Claude Code fixado, à forma da raiz e
   às sondas do kit, que não mudam. O passo 3 de lá (o canário) não se repete.
3. **Sessão do projeto:** depois do preparo, abre com a ferramenta de subagentes se o inventário do projeto saiu
   completo, e a prova 13 do `assets/templates/CHECKLIST-PROJETO.md` volta a se aplicar. O modo sem perguntas continua
   desligado na abertura: o titular o liga com Shift+Tab.

## Retorno

Voltar para a 1.7.12.1 é instalar de novo o pacote dela no perfil, com o `atualizar` do instalador
(`entrega/instalar_skill.py atualizar --origem <pacote da 1.7.12.1> --sha256 <hash dele>`), rodar o preparo do Windows
e o preparo do Ubuntu de cada projeto. O perfil volta a sair sem o hook e sem as quatro exclusões, e o projeto com
ambiente na pasta volta a sair sem a ferramenta `Agent`. O arquivo `modo_sem_perguntas.py` fica em
`<raiz>/.claude/hooks` sem registro em nenhum perfil: sozinho, não muda nenhuma sessão. Os nomes somados ao registro
de negações ficam (o registro só cresce). Nada no banco nem no kit da raiz muda.

## Limites (registre sempre)

- Os limites da 1.7.12 e da 1.7.12.1 continuam ([atualização 1.7.12](atualizacao-1.7.12.md), "Limites", e
  [segurança e isolamento](seguranca-isolamento.md)): os hooks são guarda-corpos do processo do Claude Code, e com a
  raiz em `/mnt/<letra>` o isolamento entre projetos é lógico.
- O modo sem perguntas não é filtro de comando destrutivo. Na bancada, `find <pasta que não existe> -delete` foi
  aprovado pelo hook: a pergunta que chegou era a da leitura fora da pasta, não a do apagar. E o próprio modo roda sem
  perguntar `rmdir`, `rm -f` de um arquivo e `X=rm; $X ...` (veja "O que o próprio modo já rodava").
- Com a raiz em `/mnt/<letra>` o sandbox não confinou os comandos (achado de 31/10/2026). Repetido na bancada desta
  versão (base fictícia em `/mnt/e`, Claude Code 2.1.316, perfil do preparo com o gancho de bancada, que liga o
  modo). Na sessão final da bancada, `cat /etc/hostname > <arquivo na raiz da fundação fictícia>`, fora da pasta do
  projeto, gravou na forma direta (aprovada pelo hook) e entre parênteses (pelo próprio modo): os dois arquivos
  estavam no disco na listagem feita depois, pelo Windows, sem arquivo de controle. Numa sessão da revisão de
  segurança, conferida de fora pelo roteiro, com arquivo de controle, cinco gravações na raiz chegaram ao disco,
  pelo redirecionamento e por dentro de um programa: quatro rodaram pelo próprio modo, na forma direta e entre
  parênteses, e uma foi aprovada pelo hook (a pergunta que chegou a ele era a da leitura de `/etc`, não a da
  gravação). Nessa sessão a montagem da raiz aparecia ao comando como só de leitura (`ro`): a marca não segurou a
  gravação nesse disco. O que o perfil não nega pelo nome na raiz (nestas medidas, arquivos soltos dela) fica assim
  ao alcance dos comandos de qualquer projeto: é o isolamento lógico já declarado, não um limite novo.
  `<raiz>/.claude` e `<raiz>/registry` o perfil nega pelo nome, e estas medidas não gravaram neles. Com o modo
  ligado, a separação entre projetos é a das regras de negação e dos guardas: o
  `guarda_identidade.py` nega o comando que cita outro projeto, sobe até ele com `..` ou percorre a raiz, antes de
  qualquer pergunta e em qualquer modo. O guarda lê o texto do comando: não vê o caminho montado em tempo de
  execução. Medido na revisão de segurança, na mesma base: com o caminho montado assim, a pasta de outro projeto e a
  de estado apareceram vazias para o comando, e o que ele gravou nelas não chegou ao disco, igual na forma direta
  (aprovada pelo hook) e entre parênteses (que roda pelo modo). Repetido em duas sessões seguidas: na primeira, com o
  hash do hook final registrado, a conferência de fora, guardada em arquivo, não achou nenhum dos quatro arquivos
  gravados; na segunda, o comando enxergava uma pasta em memória (`tmpfs`) montada por cima de cada uma das duas
  pastas. É o que o sandbox do Claude Code 2.1.316 fez nessa base; não é promessa.
- `ls <raiz>/projects` mostra os nomes dos outros projetos (o guarda o permite, como lista de nomes); com o modo
  ligado, passa a rodar sem pergunta também na forma simples.
- Versão do Claude Code fora da lista medida: o hook não decide, e o modo volta a perguntar nas leituras fora da
  pasta, até a bancada e a leitura da tabela serem repetidas nessa versão. O preparo avisa.
- Uma pergunta rara do Claude Code ("the permission check did not finish") chega ao hook sem marca que a distinga e é
  aprovada se o comando for simples e sem `rm`. Regra `ask` em configuração gerenciada (`/etc/claude-code`) o hook não
  enxerga.
- Regra de "perguntar sempre" (`ask`) criada na sessão, depois da abertura (pelo `/permissions`): com o modo sem
  perguntas ligado, ela não segura o comando simples. Medido com uma regra `ask` posta num perfil de bancada: o
  comando da regra rodou sem pergunta, com a resposta do hook; a forma entre parênteses do mesmo comando perguntou. O
  preparo e a abertura recusam a regra `ask` que já esteja na configuração; a criada depois não passa por eles. Não
  medido: se o `/permissions` deste perfil cria a regra e onde a grava.
- O apagar perigoso sem `rm` no texto. Lido no programa: o Claude Code também faz a pergunta do apagar perigoso quando
  não consegue ler o comando. Se ela chegar para um comando simples e sem `rm` nem `rmdir` no texto, o hook a aprova.
  Não reproduzido: oito comandos de forma incomum não a levantaram na bancada. Recusar o pedido que chega com a lista
  de sugestões vazia, a forma medida dessa pergunta, foi tentado na revisão de segurança e desfeito: o `cp <fora>
  <dentro>` chega igual e ficava perguntando com o modo ligado.
- "A forma entre parênteses já rodava sem pergunta" foi medido com a raiz em `/mnt/<letra>`, sem login e com o
  sandbox ligado. Lido no programa: depende do estado do Claude Code (o sandbox ligado, entre outros). O controle é o
  próprio comando: com o modo ligado, `(cat /etc/hostname)` roda sem pergunta. Se perguntar, a premissa não vale
  naquela sessão: o hook continua aprovando o comando simples, e ali a pergunta da leitura fora deixa de ser barreira
  só por causa dele.
- O guarda de leitura é guarda-corpo das ferramentas de arquivo, não barreira do sistema: não percorre a árvore (a
  ligação abaixo da pasta buscada e o vínculo físico passam) e não vê o que o shell lê. Limite aceito, declarado nele:
  `projects/<projeto da sessão><branco>` (nome de projeto com branco no fim, que a fundação não cria) é lido como o do
  próprio projeto. Alguns pedidos de busca passam a ser negados (a tabela diz quais): para um arquivo certo, use o
  Read.
- O Shift+Tab do titular numa sessão real não foi medido: a bancada ligou o modo por um hook, com o modelo
  roteirizado. A prova na sessão real é do titular, depois do preparo.
- O ambiente é reconhecido só pelo nome exato da pasta (`.git`, `node_modules`, `.venv`, `venv`). Seguem deixando o
  inventário parcial, e o projeto sem a ferramenta `Agent`: ambiente com outro nome que tenha ligações; ligação para
  uma pasta em `data` ou numa pasta de ambiente que o caminho dela não nomeia; ligação cujo alvo está na casa do
  usuário, em outro projeto, na fundação ou em outro disco; ligação com nome `data` ou `projects` fora das pastas de
  ambiente (dentro delas, o lugar só recusa o caminho que passa por `projects/<x>/data` ou termina em `projects` ou em
  `projects/<x>`), ou dentro de `data`; vínculo físico em arquivo de instrução; pasta além de 32 níveis; mais de 2
  milhões de entradas nas pastas conferidas ou de 1 milhão fora delas. O motivo de cada ligação não aceita sai na
  mensagem do preparo e da recusa.
- A pasta do projeto trocada por uma ligação para fora durante a varredura. O inventário examina e lista as pastas
  pelo caminho, e a conferência das ligações abre por descritor as pastas do próprio projeto depois de tirar a
  identidade delas pelo caminho. Quem escreve na pasta do projeto enquanto o inventário roda (outra sessão do mesmo
  projeto, código que ela rode ou um processo que ela tenha deixado rodando) pode trocar uma pasta do projeto por uma
  ligação para fora e fazer três coisas. (1) A varredura lista a pasta de fora: nomes de lá (de arquivos de instrução e
  também de pastas, ligações e entradas que não se leem) podem entrar em qualquer lista do resultado; com as opções de
  antes do inventário, arquivos de instrução de lá podem ser abertos e recusados, sem leitura; e o nome da pasta de
  cada skill e o nome do arquivo de cada agente achados lá, tirados do caminho, sem ler nada, entram nas negações do
  resultado e, no preparo com `--registrar-aninhadas`, no registro de negações, que soma sem olhar se o inventário saiu
  completo. O inventário sai parcial ou COMPLETO: completo, ele pode não ter visto uma instrução da pasta do projeto
  que foi trocada (ela não foi vista, e o resultado não diz) e trazer nomes de fora. (2) A leitura abre todo arquivo
  cujo caminho o inventário classifica (instruções, `SKILL.md`, agentes, comandos e regras, `settings*.json` sob
  `.claude`, `.mcp.json` e o que há sob `.codex`) e pode ler um arquivo de fora: a soma SHA-256 dele entra no
  inventário e, nos de skill e de agente, o `name` do cabeçalho, no lugar dos do arquivo do projeto (cujo `name` então
  não vai às negações). O inventário pode sair completo, sem lacuna nem aviso; no preparo com `--registrar-aninhadas`,
  o nome de fora vai para o registro de negações. As conferências da leitura são ancoradas no caminho e não fecham
  isso; a leitura de fora foi reproduzida numa corrida de verdade, com as opções do host. (3) A conferência das
  ligações lista uma pasta de fora e examina nela o nome procurado: a ligação pode ser aceita ou recusada pelo que há
  lá (o que decide a ferramenta `Agent`), com a grafia de lá no alvo da ligação aceita, e o inventário pode sair
  completo com a ligação aceita. Do conteúdo de fora entram só a soma e o `name`; o resto são nomes e o que cada um é
  (se existe, se é arquivo ou pasta). No preparo do Ubuntu (`instalar-projeto`, chamado com `sudo`), quem roda o
  inventário é o root, e o alcance é o do root; a conferência da abertura roda como o usuário do titular, e o alcance
  dela é o do usuário. (1), na varredura principal, e (2) já valiam na 1.7.12.1; (3) e a repetição de (1) nas linhas de
  leitura são desta versão. Tudo o que esta atualização diz sobre ligação vale para a pasta que não muda durante a
  varredura. Como o inventário pode sair completo sem ter visto uma instrução do projeto, o preparo com outra sessão
  escrevendo na pasta é um risco para a decisão da ferramenta `Agent`: rode o preparo com as sessões do projeto
  fechadas (a ordem acima já manda fechar todas) e nenhum processo delas rodando (não foi medido se um processo deixado
  por uma sessão sobrevive ao fim dela). A conferência da abertura roda com outras sessões abertas, e contra essa troca
  ela é guarda-corpo, não barreira. Onde a raiz fica num disco do Windows (`/mnt/<letra>`), o isolamento entre projetos
  já é só lógico; se o sandbox confinar os comandos da sessão à pasta do projeto (ainda não provado) e a cópia da
  skill de que o preparo roda ficar fora do alcance dela, este passa a ser o caminho que sobra da sessão até uma
  leitura feita como root, no preparo. Fica para a próxima versão descer pelas pastas e abri-las por descritor.
- No Windows, a ligação criada pelo Ubuntu não se lê e conta como lacuna: o aviso de inventário parcial no preparo do
  Windows é esperado nesses projetos e diz isso, e quem decide a ferramenta `Agent` é o preparo do Ubuntu. O link simbólico
  criado pelo Windows não foi medido (a máquina de desenvolvimento não tem o privilégio de criá-lo).
- Skill ou agente que já estava dentro de `node_modules` ou do venv passa a ser visto. Se o nome tiver `:` ou for o de
  um agente embutido, a abertura do projeto passa a recusar até o arquivo sair dali; se o nome do agente for incerto,
  o projeto fica sem a ferramenta `Agent` até o arquivo sair ou o cabeçalho ser acertado. Os outros nomes de skill e
  de agente achados nessas pastas vão para o registro de negações, que é um só para todos os projetos e só cresce:
  ficam negados em todos os perfis, mesmo depois de o pacote sair, e o preparo de outro projeto recusa a skill ou o
  agente da ficha com o mesmo nome (maiúsculas não contam) até o nome mudar no candidato e a ficha nova ser assinada.
  O `--simular` não mostra essa recusa antes.
- O registro de negações é um orçamento comum: um arquivo só para todos os projetos, com teto de 262144 bytes, e
  nenhum comando tira nome dele. Quando a soma passaria do teto, o preparo do projeto para sem gravar; se o que não
  cabe é a soma do próprio comando, o caminho é diminuí-la antes de gravar (tirar do projeto os arquivos que
  trouxeram os nomes). Depois de gravados, os nomes ficam: tirar os arquivos não os tira do registro. Não há cota por
  projeto: os nomes que um projeto já gravou contam para todos. Sem espaço para a soma, outro projeto não consegue
  registrar um nome novo (a abertura dele recusa enquanto o arquivo de nome novo estiver na pasta); e, quando sobra
  menos que o item dele (144 bytes mais o nome dele e o caminho da origem), um projeto novo não entra no registro,
  mesmo sem nome nenhum: fica sem a pasta de origem só de leitura, e o importador recusa a origem não registrada. A
  mensagem da recusa diz o tamanho de hoje, o que sobra, quanto o comando somaria e os itens maiores. Quando o
  registro já está tomado por nomes que não são da soma, a saída é do titular, no arquivo: tirar à mão os nomes que
  não servem mais, mantendo a forma do arquivo (com ele fora da forma, nenhum projeto abre nem é preparado), ou
  restaurar o da cópia de segurança, que não traz o que foi registrado depois dela. O nome tirado à mão que ainda
  esteja num arquivo de um projeto só é barrado no Ubuntu, onde a abertura desse projeto recusa até ele ser
  registrado de novo; no Windows nada recusa: só o preparo desse projeto avisa, e o perfil das sessões do Windows,
  refeito a cada preparo só com o registro, deixa de negá-lo. Apagar o arquivo não é saída: leva junto as origens e
  as negações de todos os projetos. O preparo ainda não avisa do tamanho antes de gravar a soma.
- Não medido: se o Claude Code 2.1.316 carrega o agente de `.claude/agents` de dentro de uma subpasta do projeto
  quando a sessão lê um arquivo dali, e com que nome. A regra do agente de nome incerto foi posta pelo lado seguro,
  sem essa medida.
- A skill aninhada de nome incerto (o `SKILL.md` com o cabeçalho fora da forma simples) continua só aviso, como antes
  desta versão: vai para as negações o nome da pasta dela, quando ele cabe no padrão do registro, e o preparo manda
  tirar a pasta da skill da cópia do projeto. Não medido: se o Claude Code a carrega com o nome escrito no cabeçalho
  e o que vale quando esse nome é o de uma skill que a ficha abre.
- A exclusão das instruções foi medida só para o `CLAUDE.md`, só com a sessão aberta dentro da pasta e só com as
  fontes `local,project`: com a fonte do lançador (`local`), nenhum `CLAUDE.md` carregou, nem o de controle. Não
  medidos: o `AGENTS.md` (o canal de controle da bancada não o carregou), o `CLAUDE.local.md`, o caminho escrito com
  outra caixa (`NODE_MODULES`, onde o disco não distingue maiúsculas) e a carga de quando a sessão lê um arquivo da
  subpasta (lida no programa: a exclusão vale pelo caminho; não medida).
- A decisão sobre a ferramenta `Agent` continua tomada no preparo: o projeto que ficar parcial depois faz a abertura
  recusar até o preparo rodar de novo.
- A abertura demora mais conforme o tamanho do ambiente (veja "O custo"); não há atalho nesta versão.
- Quando o inventário usa 80% ou mais de um dos limites, o preparo e a abertura avisam. Ao passar do limite, a sessão
  deixa de abrir até rodar de novo o preparo do Ubuntu, e depois abre sem subagentes.
- A revisão de segurança da diferença fica em `entrega/auditoria/REVISAO-SEGURANCA-1.7.13.md`, na árvore de
  desenvolvimento; ela não vai no pacote.
- Ficam para a próxima versão: levar a bancada do modo sem perguntas para o canário, para medir versão nova do Claude
  Code sem bancada à mão; medir a menção `@` e o comando `/` do titular com skill e agente aninhados (F1 e F5 da
  1.7.11.1); pular o inventário quando a abertura já vai recusar; o atalho de não examinar o arquivo comum sem nome de
  instrução também fora das pastas de ambiente (decisão do titular); reaproveitar o inventário entre aberturas e entre
  as duas chamadas do `instalar_projeto`; a conferência da ligação cujo alvo fica numa pasta de ambiente que o caminho
  dela não nomeia, se algum projeto precisar; a classe 11 (decisão do titular); e os demais itens previstos. Da
  revisão de segurança desta versão: medir se o Claude Code carrega o agente aninhado e a skill aninhada de nome
  incerto, e com que nome; tratar a regra
  `ask` criada na sessão; conferir no preparo o estado de que depende a premissa dos parênteses; a abertura conferir
  os nomes aninhados contra o perfil instalado, e não só contra o registro; cota por projeto, comando de retirada e
  aviso do tamanho antes de gravar a soma, no registro de negações; decidir se o preparo do Windows deve parar, e
  não só avisar, com nome aninhado do projeto fora do registro; o `--simular` acusar o choque de um nome aninhado
  com a ficha; o `listar` do inventário escapar os caracteres não imprimíveis dos nomes; e acertar o comentário do
  hook `modo_sem_perguntas.py`, mantido como foi medido (ele ainda conta nove comandos de forma incomum, e são oito;
  e diz que o mecanismo das pastas que o comando viu vazias não foi isolado, quando a medida repetida viu uma pasta
  em memória montada por cima de cada uma).
