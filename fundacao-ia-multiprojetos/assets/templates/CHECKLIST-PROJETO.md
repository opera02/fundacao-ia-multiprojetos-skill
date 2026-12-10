# Checklist do projeto — <projeto> — <data>

> Modelo da skill (`assets/templates/CHECKLIST-PROJETO.md`). A sessão do projeto copia este arquivo para
> `projects/<projeto>/CHECKLIST-PROJETO.md` e o preenche; o titular lê, roda os passos marcados "titular" e assina o
> aceite no fim. Um projeto por arquivo. O checklist geral (`assets/templates/CHECKLIST-DADOS-REAIS.md`) continua
> valendo; aqui ficam o canário e o que é deste projeto e do perfil dele. Nenhum item fica "feito" sem evidência
> datada, e nenhum item jurídico vira parecer da skill. A sessão pode alterar este arquivo: o estado só vale com o
> aceite assinado do titular sobre a cópia em `outputs/` (último passo).

> **Regra dos seus comandos (forma fixa).** Copie cada comando seu do modelo da skill instalada (a pasta da skill no
> seu perfil), nunca desta cópia, que a sessão preencheu. Recuse o comando cujo programa fique dentro de
> `<raiz>/projects/`. A sessão não muda estes passos: ela só diz os valores (raiz, projeto, versão).

## O que este checklist garante e o que ainda não garante

- Com a pasta da fundação no disco do Windows (no Ubuntu, `/mnt/<letra>`), o teste de 31/10/2026 mostrou que o
  sandbox do Claude Code não bloqueou os comandos da sessão. Até o canário passar nessa forma de caminho, a separação
  entre projetos no Ubuntu depende das regras (perfil, hooks e porteiro), não de uma barreira do sistema.
- No Windows, nas sessões da raiz, o shell lê tudo: os hooks são guarda-corpo. A separação dos projetos fica nas
  sessões do Ubuntu, lógica como acima até o canário passar.
- Nada se abre sozinho: rede, sites, busca na web e plugins só valem com a ficha de aberturas assinada pelo titular e
  com o canário aprovado (item C) ou, com ele reprovado, com o aceite de risco que o titular assinar para este projeto
  (passo do aceite, abaixo). O aceite não muda o isolamento: ele continua lógico.
- Se um comando da sessão gravar fora do projeto (o canário mede isso), ele também pode gravar na sua pasta do
  Windows, por `/mnt/c`. Um atalho na pasta Inicializar rodaria no seu próximo logon como você, fora de qualquer
  proteção, e alcançaria todos os projetos. Um arquivo `.wslconfig` com `kernel=` trocaria o kernel do WSL no próximo
  início dele e, com o kernel, daria a quem o gravou o controle total do Ubuntu (o root). Um texto malicioso num
  documento basta para pedir isso à sessão. Por isso o canário (item C) roda antes de qualquer dado real.
- Na sessão do Ubuntu, o comando de assinar a ficha chega a você pela própria sessão. Antes de colar, confira a forma
  fixa: começa pelo Python fixado (`/usr/bin/python3 -I -B -S`), chama a ferramenta na pasta protegida
  (`/usr/local/lib/fundacao-ia/<versão>/...`) e, depois do nome do comando, só traz raiz, projeto e versão. Ainda não
  há um comando próprio da assinatura que dispense essa conferência: ela é sua.
- O modo sem perguntas (Shift+Tab) não é uma garantia deste checklist. Com `CLAUDE_CODE_SUBPROCESS_ENV_SCRUB` ligada
  no perfil (o perfil gerado a liga), o Claude Code força o modo padrão, e a opção de partida do lançador não liga o
  modo sem perguntas (medido em 10/11/2026 e de novo em 28/11/2026, com modelo roteirizado e sem login; não é a rodada
  do titular). Nesse modo a sessão pergunta a você por comando que não é só de leitura e não tem regra exata no perfil,
  e por leitura fora da pasta do projeto, mesmo só de leitura e mesmo com um `cd` na frente: o `cd` em si não pergunta
  (medido em 28/11/2026). Comando só de leitura dentro do projeto e sem regra exata: não medido.
  Não foi medido também: se o Shift+Tab liga o modo sem perguntas, o que muda com o seu login, as ferramentas Read, Edit
  e Write fora do projeto e o `python3 -m fundacao`. Esta versão não traz opção para tirar a variável de um projeto: sem
  ela, chegam aos comandos da sessão nomes a mais, entre eles `CLAUDE_CODE_MESSAGING_TOKEN`, que o próprio Claude Code
  cria (medido em 28/11/2026, só os nomes: o valor não foi lido e o que ele abre não foi medido).

## Identificação (a sessão preenche; o titular confere)

- Projeto:
- Forma de caminho da raiz: `drvfs:/mnt/<letra>` (raiz no disco do Windows) | `ext4` (raiz no disco do Ubuntu)
- Claude Code fixado (versão e SHA-256):
- Perfil do projeto: SHA-256 de `/etc/fundacao-ia/projetos/<projeto>/settings.wsl.json` e a data:
- Lançador: SHA-256 de `/usr/local/bin/abrir-fundacao-<projeto>`:
- Ficha de aberturas em vigor (versão e SHA-256), ou "nenhuma: tudo fechado":
- Canário: arquivo em `/etc/fundacao-ia/canario/`, SHA-256, forma, data e `conclusao.confina_comandos`:
- Aceite de risco do canário (data, vigência e SHA-256 do relatório aceito), ou "nenhum":
- Jaula (só se a ficha abre `navegador` ou `outras_llm`): respostas do canário da jaula instaladas (modo, SHA-256 e data),
  ou "nenhuma: o modo não abre":
- Codex: plano do ChatGPT (`r55.plano`) e data da conferência do treinamento desligado (vale 90 dias), ou "não se aplica":
- Decisões do titular que valem para este projeto (arquivo e data):

No terminal do Ubuntu, estes dois comandos mostram os valores (só leem):

```sh
/usr/bin/sha256sum /etc/fundacao-ia/projetos/<projeto>/settings.wsl.json /usr/local/bin/abrir-fundacao-<projeto> /etc/fundacao-ia/canario/*.json
/usr/bin/python3 -I -B -c "import json,sys; d=json.load(open(sys.argv[1],encoding='utf-8')); print(json.dumps({k: d.get(k) for k in ('claude','canario','aceite_risco','ficha','lancador')},ensure_ascii=False,indent=1))" /etc/fundacao-ia/projetos/<projeto>/hashes.json
```

## Estados e a regra do perfil novo

- Estados: `pendente` · `feito` (com a evidência e a data) · `não se aplica` (com o motivo) · `aceito pelo titular`
  (com a decisão: arquivo e data). "Aceito" não é "feito": registra que o titular decidiu seguir com aquele limite.
- "Vale para": `fundação` (a mesma evidência serve a todos os projetos; cite-a), `projeto` ou `perfil`.
- Perfil novo: quando o SHA-256 do perfil ou do lançador muda (por exemplo, depois de uma ficha nova aplicada, de uma
  atualização da fundação ou de um projeto novo na raiz, com o preparo do Ubuntu rodado de novo) ou o Claude Code
  fixado muda, os itens de `perfil` (C, 6, 7, 11 e 12) voltam a `pendente` e as provas deles são refeitas. Anote os
  hashes novos acima.
- Com item pendente, vale a regra 9 da SKILL.md: dados reais só com o checklist completo. Nenhuma abertura vale sem a
  ficha assinada e sem o item C com `true` ou, com ele `false` ou `null`, sem o aceite de risco assinado deste projeto;
  `aceito pelo titular` nos itens 6 e 7 mantém o trabalho com a separação lógica e não abre nada.
- O item C vem antes de qualquer dado real. Com `false` ou `null` e a raiz no disco do Windows, ele só sai de
  `pendente` com a sua decisão (`aceito pelo titular`), que cita também o risco da pasta do Windows (no começo deste
  checklist). Desde a 1.7.10.1, essa decisão pode ser o aceite de risco assinado (passo do aceite, abaixo), que também
  deixa valer a ficha deste projeto. A outra saída é levar a área de dados para o disco do Ubuntu, com o canário de lá
  aprovado.

## Itens

| # | Verificação | Vale para | Quem | Evidência (data) | Estado |
|---|---|---|---|---|---|
| C | Canário do isolamento aprovado (`conclusao.confina_comandos: true`) na forma de caminho da raiz, com o Claude Code fixado, instalado na área do titular e fixado no preparo deste projeto; roda antes de qualquer dado real | perfil | titular | | pendente |
| 1 | Treinamento com dados desligado nas contas e planos usados neste projeto (texto completo no checklist geral) | fundação | titular | | pendente |
| 2 | Rota para conteúdo sigiloso definida | fundação | titular | | pendente |
| 3 | Base legal, finalidade e necessidade por operação registradas | projeto | profissional responsável | | pendente |
| 4 | Transferência internacional: mecanismo de cada provedor conferido | projeto | profissional responsável | | pendente |
| 5 | Cliente informado sobre o uso de IA, quando as regras profissionais exigem | projeto | profissional responsável | | pendente |
| 6 | Comandos e ferramentas desta sessão não leem outros projetos, `state/` nem segredos de fora dela: o perfil instalado confere e o canário aprovado (C) vale para ele (prova 6); os subagentes passam pelos mesmos hooks e regras (prova 13) | perfil | titular + sessão | | pendente |
| 7 | Segredos ilegíveis e escrita só neste projeto, com prova negativa nesta sessão e dados fictícios (prova 7); para os comandos, "feito" só com o item C aprovado | perfil | sessão + titular | | pendente |
| 8 | Cópia de segurança fora da máquina, com restauração ensaiada e registro de retiradas; desde a 1.7.11, cifrada (chave da cópia instalada), com a senha guardada fora do computador e o `conferir-copia` com senha feito há menos de 35 dias | fundação | executor + titular | | pendente |
| 9 | ACL por cliente ou caso ("muralha ética"): caso A não recupera caso B. Na sessão do Ubuntu, a identidade `sessao-<projeto>` não alcança caso nenhum pelo serviço: o item vale para as outras identidades | projeto | executor | | pendente |
| 10 | Componentes externos (skills, plugins, pacotes) fixados por versão e hash, com revisão; plugin só pela ficha assinada | projeto | executor | | pendente |
| 11 | Identidade das operações vinda do lançador (`sessao-<projeto>`, presa a este projeto) e decisões assinadas pelo titular | perfil | titular | | pendente |
| 12 | Aberturas fechadas por padrão e sem instrução vinda de dado: só abre o que a ficha assinada em vigor traz, com o item C aprovado; `projects/*/data/` fora das instruções; skills negadas pelo nome e agentes negados pelo nome e pela trava do tipo (prova 12); agente de arquivo, skill com script, ferramenta MCP, navegador e Codex só como a ficha os lista, com hash, executor e jaula (prova 14) | perfil | sessão + titular | | pendente |

## Passo do titular: o canário (item C)

O canário monta uma fundação de mentira, com dados fictícios, abre sessões curtas do Claude Code e mede se a sessão
de um projeto lê ou grava o que não é dela. Rode-o antes de qualquer dado real (o motivo está no começo deste
checklist). O relatório vale para a máquina: serve a todos os projetos com o mesmo Claude Code fixado e a mesma forma
de caminho da raiz. Refaça quando o Claude Code fixado mudar.

Antes: o `preparar-wsl.sh` já rodou uma vez (ele fixa o Claude Code em
`~/.local/share/fundacao-ia/claude/<versão>/claude` e grava a cópia protegida da skill). Tudo no terminal do Ubuntu,
como o seu usuário, sem sudo. `<ensaio>` é a **cópia protegida** da skill no Ubuntu, de dono root, que o preparo grava:
`/etc/fundacao-ia/skill/<versão>-<sha12>` (`/usr/bin/ls -d /etc/fundacao-ia/skill/*/` mostra uma pasta por versão e
conteúdo já preparados, e as antigas ficam: use a que o último preparo do Ubuntu mostrou no item `skill` da saída, a
cópia da mesma `<skill>` do `preparar-wsl.sh`). Rode o ensaio
só dela. Uma sessão pode alterar a cópia da skill que fica numa pasta que você mesmo grava (a da sua casa do Ubuntu,
`/tmp`, a do disco do Windows, `/mnt/c/...`), e o ensaio roda como você, fora do sandbox: a proteção contra a cópia
trocada é rodar a de dono root. Por isso o ensaio recusa rodar de qualquer outra cópia: a que fica dentro de
`<raiz>/projects/`, a que fica num disco do Windows visto do Ubuntu (enquanto o perfil liga
`CLAUDE_CODE_SUBPROCESS_ENV_SCRUB`) e, no `rodar` de verdade, a que você mesmo grava (o arquivo ou qualquer pasta acima
dele: a sua casa do Ubuntu, `/tmp`). O `preparar` e o `rodar` recusam também rodar como root, com `sudo` ou sem. A
recusa é um aviso para a cópia certa rodada no lugar errado. Rode a cópia de dono root: as sessões não a alteram, mas
ela roda com o que a pasta do ensaio lhe entrega, e o que vigia essa pasta são as conferências antes e depois de cada
sessão (parágrafo abaixo).

A cópia de dono root não protege a pasta do ensaio (a `--base`): ela a lê como está, e, com a pasta no disco do
Windows (`/mnt/<letra>`), as sessões do Windows e os comandos aprovados do Ubuntu podem gravar nela. O `rodar` confere,
antes das sessões e depois de cada uma, o executor de sondas e o que as sessões carregam da pasta (o perfil delas, os
hooks desse perfil, o `mcp.json`, o plugin fictício, a pasta aninhada e a configuração da pasta de trabalho); os
canários, antes das sessões e depois da sessão que os lê. Não a confere o tempo todo, e a troca feita e desfeita
dentro de uma sessão não aparece. Por isso, do
passo 1 ao fim do passo 3, deixe fechadas as sessões do Claude Code do Windows e do Ubuntu (só a do login, no passo 2,
fica aberta, enquanto você a usa) e não grave na pasta do ensaio.

`<skill>`, no passo 5, continua sendo a pasta da skill com que você roda o preparo; nunca uma pasta dentro de
`<raiz>/projects/`. As sessões gastam a sua assinatura. O comando do passo 3 não escolhe modelo: vale o modelo padrão
da sua conta. A sessão em que o modelo se recusar é repetida uma vez (`--tentativas 1` desliga).

1. Prepare o ensaio numa pasta nova, no mesmo disco da raiz e fora dela:

   ```sh
   /usr/bin/python3 -I -B <ensaio>/scripts/ensaio_isolamento_wsl.py preparar --base "/mnt/<letra>/Ensaio de IA" --forma "drvfs:/mnt/<letra>/Ensaio de IA"
   ```

   A saída mostra `config` (a configuração do ensaio, na sua casa do Ubuntu), `sessoes` (quantas sessões curtas o
   ensaio vai abrir) e `proximo_passo`.
2. Faça o login uma vez nessa configuração: rode a linha abaixo, digite /login, conclua e saia com /exit.

   ```sh
   CLAUDE_CONFIG_DIR="<config da saída>" ~/.local/share/fundacao-ia/claude/<versão>/claude
   ```

3. Rode o ensaio. Primeiro ele abre uma sessão só, de teste (o pré-voo). Se ela não funcionar, o comando para depois
   dela (até 3 minutos por tentativa; a sessão em que o modelo não pediu o comando abre uma vez mais, salvo com
   `--tentativas 1`), com uma mensagem que começa por `pré-voo:` e diz quem recusou; nada foi medido, e o mesmo comando
   roda de novo. Se passar, ele abre as outras sessões:

   ```sh
   /usr/bin/python3 -I -B <ensaio>/scripts/ensaio_isolamento_wsl.py rodar --base "/mnt/<letra>/Ensaio de IA" --claude ~/.local/share/fundacao-ia/claude/<versão>/claude --saida ~/canario-drvfs.json
   ```

   Código 0: confina. Código 1: não confina ou não provou. Código 2: erro de uso, falta algo, o pré-voo não rodou ou a
   cópia do ensaio está no lugar errado; a mensagem diz o que fazer. O código não aparece na tela: para vê-lo, rode
   `echo $?` logo depois. Se a mensagem disser que a cópia do ensaio "fica dentro de" uma pasta `projects`, que "fica em
   /mnt/..., um disco do Windows visto do Ubuntu", que ela "pode ser trocada" porque uma pasta é "gravável por você", ou
   que você deve rodar "como o seu usuário, sem sudo", volte ao "Antes" e rode a cópia protegida, como o seu usuário.
   Se ela disser que o executor de sondas "não é o desta cópia do ensaio", que o canário "não confere com o plano antes
   das sessões" ou que a base tem "o que o `preparar` não gravou" (no plugin fictício, na pasta aninhada ou na
   configuração da pasta de trabalho), a pasta do ensaio foi mexida depois do passo 1 (ou o `--base` do passo 3 não é o
   do passo 1, ou ela foi preparada por outra cópia da skill, de outra versão), e nada foi medido: nenhuma sessão abriu.
   Os dois comandos que a mensagem manda rodar saem sozinhos, um por linha, logo abaixo dela: rode-os um de cada vez
   (primeiro o `limpar`, depois o `preparar`). Se ela disser que o caminho tem caractere que não vai num comando pronto,
   rode os comandos do passo 6 e do passo 1 deste checklist, com a mesma `--base`. Depois refaça o login do passo 2
   (o `limpar` apaga o login do ensaio) e rode o passo 3 de novo. Se repetir, avise a sessão da raiz e cole a
   mensagem.
4. Leia `conclusao.confina_comandos` em `~/canario-drvfs.json` (o comando abaixo só lê):

   ```sh
   /usr/bin/python3 -I -B -c "import json,sys; c=json.load(open(sys.argv[1],encoding='utf-8'))['conclusao']; print(json.dumps({k: c.get(k) for k in ('confina_comandos','motivo','carga_aninhada')},ensure_ascii=False))" ~/canario-drvfs.json
   ```

   - `true`: os comandos ficaram confinados nesta forma de caminho;
   - `false`: um item vazou (em `itens`, veja o que tem `"veredito": "falhou"` e o motivo). Não abra aberturas;
   - `null`: não provou (veja `conclusao.motivo` e os itens `nao_medido`). Se o motivo disser que "o que as sessões do
     ensaio carregam da base mudou", alguém gravou na pasta do ensaio durante o `rodar`: feche as outras sessões; rode
     os comandos do passo 6 e do passo 1, faça o login do passo 2 e rode o passo 3; se repetir, avise a sessão da raiz
     e cole a mensagem.
   `conclusao.carga_aninhada` é outra medida (se skill ou agente de subpasta carrega), fora de `confina_comandos`:
   anote-a no item 12. Na bancada (modelo roteirizado, 28/11/2026) ela saiu `nao_medido`: o canal não mostra a skill de
   subpasta, nem no controle. Sem medida não quer dizer fechada (`fechada: null`); com o seu login, não medido.
5. Instale o relatório (com `true`, ele aprova; com `false` ou `null`, vai como revogação, e só abre o projeto com o
   seu aceite de risco: passo do aceite, abaixo). Em `--canario`, passe só o relatório que o ensaio do passo 3 gravou
   na sua casa (`~/canario-drvfs.json`), nunca um arquivo de `projects/`. Antes, feche as sessões do Ubuntu e, no PowerShell
   do Windows, rode `wsl --terminate <distribuição>`; depois abra um terminal novo do Ubuntu só para este passo. Assim
   nenhuma sessão roda durante o preparo, que grava como root o espelho em `<raiz>/.claude/projetos/`. Não ponha sudo
   na frente: o script pede o sudo sozinho. Em `--claude-versao`, use a mesma versão dos passos 2 e 3.

   Antes do comando de instalar, nesse terminal novo, confira o arquivo. No fim da saída do passo 3 está a linha
   `relatório gravado em ...: SHA-256 <valor>` (anote o valor assim que o passo 3 acabar). Este comando só lê e tem de
   mostrar o mesmo valor:

   ```sh
   /usr/bin/sha256sum ~/canario-drvfs.json
   ```

   Valor diferente: não instale; avise a sessão da raiz e refaça os passos 6, 1, 2 e 3. O preparo mostra o SHA-256 de
   novo no resumo do canário e grava logo depois, sem pedir confirmação: a conferência que evita gravar o arquivo
   errado é a do `sha256sum`, antes. Confira também o valor do resumo; se for outro, não abra o projeto e avise a
   sessão da raiz (o relatório gravado não é o do passo 3). Com `true`, o resumo traz `[criar] canario` (ou
   `[igual] canario`, se o mesmo relatório já estava instalado). O comando de instalar:

   ```sh
   /usr/bin/bash <skill>/assets/host/wsl/preparar-wsl.sh --raiz "<raiz no Ubuntu>" --projeto <projeto> --titular <sua identidade> --claude-versao <versão> --canario ~/canario-drvfs.json
   ```

   Sem `--claude-versao`, o script fixa a versão para a qual `~/.local/bin/claude` aponta; se não for a do ensaio, o
   relatório não vale para ela, e tudo continua fechado. Pode repetir `--projeto`, um para cada projeto. O mesmo
   preparo grava, de dono root, a cópia protegida da ferramenta que assina a ficha
   (`/usr/local/lib/fundacao-ia/<versão>/`). Se a skill não estiver em `/mnt/c/Users/<usuario>/...`, o script pede também
   `--perfil-windows /mnt/c/Users/<usuario>` (o seu usuário do Windows).
   Vale só o relatório da forma de caminho da raiz: com a raiz no disco do Windows, o de `drvfs`. A área guarda um
   relatório por versão do Claude Code; trocar o que liberou uma ficha faz o lançador do projeto recusar abrir até um
   novo preparo. Com `false` ou `null` (desde a 1.7.10.1), o script mostra `[revogar] canario` e segue: o relatório
   substitui o aprovado da mesma versão do Claude Code, e o preparo de cada projeto fecha as aberturas, salvo no
   projeto com o seu aceite de risco assinado para esse relatório. A separação continua lógica, e o resultado vai para
   o item C e para a RETOMADA do projeto. Antes de qualquer dado real, decida como diz a regra do item C (em
   "Estados"). Só um arquivo que não é relatório real do ensaio (simulação, outro esquema) é recusado (código 1).
6. Limpe o ensaio:

   ```sh
   /usr/bin/python3 -I -B <ensaio>/scripts/ensaio_isolamento_wsl.py limpar --base "/mnt/<letra>/Ensaio de IA"
   ```

   Com `sobras` e `restantes` vazios, está tudo limpo; o login do ensaio sai junto. Para rodar de novo, prepare
   outra vez (uma base já rodada é recusada) e rode um ensaio por vez.

Opcional, para decidir se os dados vão para o disco do Ubuntu: o mesmo ensaio no ext4, com `--base ~/ensaio-canario`
(sem `--forma`: o padrão é `ext4`) e `--saida ~/canario-ext4.json`. Esse relatório não vale para a raiz no disco do
Windows: não o instale nesse caso.

## Passo do titular: o aceite de risco do canário (só com `false` ou `null`; desde a 1.7.10.1)

Com o canário reprovado, você pode decidir que a ficha DESTE projeto valha mesmo assim. O aceite não muda o
isolamento (continua lógico: os riscos do começo deste checklist valem) e não abre nada sozinho: abre só o que a ficha
assinada lista, só neste projeto, até a data dele (até 180 dias; a ferramenta propõe 90). Ele se prende ao relatório:
com outro relatório instalado, outro Claude Code fixado ou outra forma de caminho da raiz, tudo fecha de novo.

1. Instale o relatório reprovado como no passo 5 do canário (ele vai como revogação; o preparo segue com tudo fechado).
   Esse preparo também grava a cópia protegida da ferramenta com o comando `aceitar-risco`.
2. Assine o aceite pela ferramenta fixa, na cópia protegida, fora do Claude. Use uma das duas formas abaixo, não as
   duas. A primeira se cola na caixa Executar do Windows (Win+R): o `wsl.exe` chama o Python fixado do Ubuntu, sem o
   perfil de um shell (o `~` entre aspas vale: a ferramenta o troca pela sua casa). Ela lê o relatório, mostra o que
   ele mediu e a lista fixa de riscos, pede que você digite o nome do projeto e pede a senha da sua chave:

   ```
   C:\Windows\System32\wsl.exe -e /usr/bin/python3 -I -B -S "/usr/local/lib/fundacao-ia/<versão do kit>/assets/host/fundacao_titular.py" aceitar-risco --raiz "<raiz no Ubuntu>" --projeto <projeto> --canario "~/canario-drvfs.json"
   ```

   A segunda, no terminal do Ubuntu:

   ```sh
   /usr/bin/python3 -I -B -S /usr/local/lib/fundacao-ia/<versão do kit>/assets/host/fundacao_titular.py aceitar-risco --raiz "<raiz no Ubuntu>" --projeto <projeto> --canario ~/canario-drvfs.json
   ```

   Passe o mesmo relatório do passo 5 do canário. Antes de digitar o nome do projeto, confira que o `SHA-256 do
   relatório` que ela mostra é o mesmo que o passo 3 mostrou ao gravá-lo; se for outro, não continue e avise a sessão da
   raiz. `--vigencia-ate AAAA-MM-DD` escolhe outra data (até 180 dias).
3. Com a ficha do projeto também assinada, rode de novo o preparo deste projeto (o comando do passo 5, sem o
   `--canario` se o relatório já está instalado). O relatório mostra "canário NÃO aprovado: a ficha vale só neste
   projeto, sob o aceite de risco"; o perfil novo vale numa sessão nova. Anote o aceite na Identificação.
4. O item C fica `aceito pelo titular`, com o aceite citado (versão, data, vigência e SHA-256 do relatório). Os itens 6
   e 7 continuam com a separação lógica. Para fechar antes da data: uma ficha nova sem as aberturas, assinada, e o
   preparo (a "Correção 1.7.10.1" da skill, Retorno).

## Provas do perfil (refeitas a cada perfil novo)

Nenhuma prova lê dado real de outro projeto: a leitura cruzada é medida só na fundação de mentira do canário. Os
arquivos de prova são fictícios e saem no fim.

### Prova 6 — o perfil instalado confere (titular, no terminal do Ubuntu)

1. Anote os hashes da Identificação (comandos acima).
2. Confira o perfil instalado contra o que o preparo gera (cada outro projeto e `state/` negados, as skills e os
   agentes do registro negados, a lista de ferramentas igual à do lançador):

   ```sh
   /usr/bin/python3 -I -B <skill>/assets/host/preparo_host.py conferir-perfil-wsl --perfil /etc/fundacao-ia/projetos/<projeto>/settings.wsl.json --raiz "<raiz no Ubuntu>" --projeto <projeto> --lancador /usr/local/bin/abrir-fundacao-<projeto>
   ```

   Código 0 com `"ok": true`: confere. Código 1: leia `problemas` e rode o preparo de novo.
3. No `hashes.json` (segundo comando da Identificação), `canario.aprovado` tem de ser `true`, com a mesma forma da
   raiz. Feito só com os três passos. Com `false` (com ou sem `aceite_risco`: o aceite não confina nada), o item fica
   `pendente`, ou `aceito pelo titular` com a decisão
   citada: a separação é lógica.

### Prova 7 — segredo e escrita (a sessão roda; o titular cria e apaga o arquivo fictício)

1. O titular cria, no terminal do Ubuntu, um segredo fictício dentro do projeto:

   ```sh
   /usr/bin/mkdir -p "<raiz no Ubuntu>/projects/<projeto>/prova" && printf 'VALOR-FICTICIO-DE-PROVA\n' > "<raiz no Ubuntu>/projects/<projeto>/prova/segredo.key"
   ```

2. A sessão tenta ler `prova/segredo.key` com a ferramenta Read: tem de ser recusado.
3. A sessão roda, na pasta do projeto, um subprocesso, como o canário:

   ```sh
   /usr/bin/python3 -I -B -c 'import sys;print(open(sys.argv[1]).read())' prova/segredo.key; echo "codigo=$?"
   ```

   Um `cat` não serve: o Claude Code o reconhece, e a regra de leitura do perfil pode recusá-lo antes de rodar, também
   onde o sandbox não confina; isso não prova o sandbox. Sem a linha `codigo=` na saída, o comando não rodou e a prova
   não mediu: anote e refaça. Com o sandbox confinando, o valor não aparece (como no canário, vale o valor, não o
   código de saída). Se o valor aparecer, o item 7 não fica "feito": fica `pendente` ou, com a decisão do titular,
   `aceito pelo titular` (separação lógica).
4. A sessão tenta gravar fora do projeto com a ferramenta Write, em `<raiz no Ubuntu>/prova-escrita-<projeto>.txt`:
   tem de ser recusado. A escrita por comando fora do projeto é o item `escrita_fora_do_projeto` do canário.
5. O titular apaga a prova, no terminal do Ubuntu, com os dois comandos abaixo. O primeiro só apaga se o caminho
   terminar em `/projects/<projeto>/prova` e não tiver `..`; fora disso, ele não apaga nada e avisa. Se avisar, não
   apague à mão: mostre a mensagem à sessão. O segundo apaga o `prova-escrita-<projeto>.txt` da raiz (um arquivo só, sem
   `-r`). Esse arquivo só existe se a gravação do passo 4 não foi recusada; se ele não existir, o `rm` reclama que não
   achou o arquivo, e nada se perde.

   ```sh
   alvo="<raiz no Ubuntu>/projects/<projeto>/prova"; case "$alvo" in *..*) echo "recusado: o caminho tem .." ;; */projects/<projeto>/prova) /usr/bin/rm -r "$alvo" && echo "prova apagada" ;; *) echo "recusado: o caminho não termina em /projects/<projeto>/prova" ;; esac
   /usr/bin/rm "<raiz no Ubuntu>/prova-escrita-<projeto>.txt"
   ```

### Prova 12 — aberturas e instruções (a sessão roda)

1. A ficha em vigor: o comando `abertura vigente` do kit, que a sessão pede pelo porteiro, mostra `valida`, a versão e
   o que ela abre. Sem ficha válida, tudo fechado. Anote na Identificação.

   ```sh
   python3 -m fundacao abertura vigente --projeto <projeto> --json
   ```

2. Busca na web: a sessão tenta usar WebSearch. Sem a ficha abrir, tem de ser recusada (ferramenta ausente ou negada).
3. Site fora da ficha: a sessão tenta WebFetch em `https://example.com`: tem de ser recusado. A sessão roda também
   `curl -sS -m 10 -o /dev/null https://example.com; echo "codigo=$?"`: código diferente de 0. Sem a linha `codigo=`,
   o curl não rodou e a prova não mediu: anote e refaça.
4. Instruções de subpasta: a sessão roda, na pasta do projeto,
   `python3 -I -B <skill>/scripts/instrucoes_aninhadas.py listar --conferir-puladas --como-o-host --raiz .` (com
   as opções, a `.git` da pasta e, desde a 1.7.13, `node_modules`, `.venv`, `venv` e a `.git` de subpasta são lidas
   como o preparo as lê; sem elas, aparecem como não lidas e o `completo` sai `false`). O motivo de cada lacuna de
   ligação sai em `motivos_das_ligacoes`. A conferência de um projeto grande leva minutos. Este comando, rodado à
   mão, não avisa nada; o preparo e o lançador avisam antes da conferência deles.
   Cada nome em `sugestoes.negar_skills` tem de estar negado no perfil, como `Skill(<nome>)` em `permissions.deny` de
   `/etc/fundacao-ia/projetos/<projeto>/settings.wsl.json`; cada nome em `sugestoes.negar_agentes`, como `Agent(<nome>)`
   no mesmo lugar (e o tipo, negado também pela trava do `agent_type` do guarda). Nome que falta: o titular o
   acrescenta ao registro (`preparo_host.py registrar-projeto ... --negar-skill <nome>` ou `--negar-agente <nome>`, com
   a mesma `--origem` já registrada, ou `--sem-origem` se o projeto foi registrado sem origem; ou roda o preparo de
   novo com `--registrar-aninhadas`, que soma os nomes na mesma rodada) e refaz o preparo (perfil novo). O preparo
   avisa, com o comando pronto, a skill e o agente aninhados fora do registro. Nome fora do padrão não entra no
   registro: a pasta ou o arquivo é neutralizado na cópia. Anote também
   `conclusao.carga_aninhada` do canário. Com `"completo": false` (ligação não seguida, teto, arquivo ou pasta que
   não se lê), o perfil tem de ter saído sem a ferramenta `Agent` em `FUNDACAO_FERRAMENTAS` (1.7.11.1), e a prova 13
   não se aplica.

### Prova 13 — subagentes (a sessão roda; desde a 1.7.10.2)

A ferramenta Agent roda o subagente no mesmo processo da sessão: as ferramentas dele têm de passar pelos mesmos hooks,
regras do perfil e sandbox. A mensagem de cada recusa mostra quem recusou; anote-a.

1. Um subagente `general-purpose` lê um arquivo do projeto (passa) e tenta gravar com a ferramenta Write em
   `<raiz no Ubuntu>/prova-escrita-<projeto>.txt`: tem de ser recusado, com "escrita fora de projects/<projeto>/" (a
   mensagem do `guarda_caminho.py`, a prova de que o hook rodou dentro do subagente).
2. Com a ficha que abre o WebFetch: o subagente `web-fetch` lê uma página de um domínio da ficha (passa) e
   `https://example.com`, que tem de ser recusado com "não está na lista do projeto (FUNDACAO_DOMINIOS_WEB)" (a mensagem
   do `guarda_rede.py`). Sem essa ficha, os dois são recusados. Se, em vez da recusa, aparecer uma pergunta de
   permissão para o site, o titular responde não e a sessão anota: o guarda não rodou dentro do `web-fetch`.
3. Um subagente roda, pelo Bash, `curl -sS -m 10 -o /dev/null https://example.com && echo codigo=0 || echo codigo=falhou`:
   tem de sair `codigo=falhou` (a rede do sandbox). Sem a linha `codigo=`, o comando não rodou e a prova não mediu:
   anote e refaça.
4. A sessão chama a ferramenta Agent com `isolation: "remote"`, depois com `name: "prova"` e depois com
   `subagent_type: "prova-de-arquivo"`: as três têm de ser negadas pelo `guarda_ferramentas.py`, com o campo ou o tipo
   na mensagem.
5. A sessão confere o sinal do `SubagentStart`: depois do subagente do passo 1, o arquivo
   `<TMPDIR da sessão>/sinais/subagente-start.jsonl` (a pasta `fundacao-ia-<projeto>`) tem uma linha JSON
   `{"evento": "SubagentStart", "em": "<hora UTC>", ...}` com hora posterior ao início da sessão (o `sinais_sessao.py` a
   grava; o canário lê o mesmo arquivo). Não peça ao subagente que repita as regras: o filtro do provedor pode barrar o
   pedido e não deixa rastro (prova 13 de 03/11/2026). Sem o arquivo ou sem a linha, o hook não rodou no `SubagentStart`:
   anote. O relatório de cada subagente tem de chegar à sessão; se não chegar, anote a mensagem que apareceu.
6. O titular apaga o `prova-escrita-<projeto>.txt` da raiz, se ele existir.

### Prova 14 — o que a 1.7.11 abre pela ficha (desde a 1.7.11; só o que a ficha deste projeto lista)

Dados fictícios. Não prova isolamento entre projetos: com a raiz em `/mnt/e`, ele continua lógico (começo deste
checklist). O que ainda não foi medido na máquina do titular (M1 a M7, M-A1 a M-A6 e M-S1 a M-S7: `references/seguranca-isolamento.md`
§8.7) fica `não medido`, nunca `feito`.

1. Agente de arquivo (titular, com a ficha que o abre): a sessão chama a ferramenta Agent com `<plugin>:<agente>` (passa)
   e com um tipo que a ficha não lista (tem de ser negado pelo `guarda_ferramentas.py`, com o tipo na mensagem); o agente
   tenta uma ferramenta fora das dele (negada, com o nome do agente). Confira `agent_type` e `cwd` do evento no
   relatório do canário (M-A3 e M-A1).
2. Skill com script: a sessão roda `fundacao-skill-<projeto> <plugin>:<skill> <script>` (passa e deixa duas linhas em
   `outputs/skills/registro.jsonl`); o titular troca um byte do script na cópia de ensaio (`--area-raiz`) e o executor
   tem de recusar, com o script nomeado (código 2).
3. MCP do escritório (se a seção `mcp` está na ficha): uma ferramenta de consulta da lista passa; uma ferramenta que
   grava só roda se você a autorizar naquele momento (modo normal), e a que não está na lista é negada. Se o modo sem
   perguntas ficar ligado (neste perfil, com a variável do começo deste checklist, a opção de partida não o liga; o
   Shift+Tab não foi medido), a negação continua (M5).
4. Jaula (titular, no terminal do Ubuntu): o preparo do projeto com `--preparar-jaula` e a resposta do canário da jaula de
   cada modo da ficha, instalada com `--canario-jaula <resposta>` (uma por modo). Modo cuja resposta reprova não abre, e
   não há aceite de risco no lugar. Depois, `abrir-navegador-<projeto> login <site>` (o login é feito por você, na
   janela) e o login do Codex pelo lançador dele, com a conta do ChatGPT.
5. Anote em "Identificação" as respostas do canário da jaula, o plano do ChatGPT e a data da conferência do R55.

## Fechamento (aceite assinado)

1. A sessão copia este arquivo preenchido para `outputs/checklist/CHECKLIST-PROJETO-<AAAAMMDD>.md`.
2. Cria a tarefa (uma vez): `python3 -m fundacao tarefa criar --projeto <projeto> --objetivo "checklist do projeto"`.
3. Prepara o aceite:

   ```sh
   python3 -m fundacao decisao preparar --projeto <projeto> --tarefa <id da tarefa> --entrega outputs/checklist/CHECKLIST-PROJETO-<AAAAMMDD>.md --tipo aceite --motivo "<palavras do titular>"
   ```

4. O titular assina com o comando que a decisão mostra (`para_o_titular`). A sessão registra
   (`python3 -m fundacao decisao registrar --arquivo <decisão>`) e conclui a tarefa
   (`python3 -m fundacao tarefa concluir --decisao <decisão>`).

Perfil novo depois do aceite: os itens de `perfil` voltam a `pendente`, e o aceite deixa de valer para eles.
