# Atualização 1.7.12: o que muda para o titular e os passos dele

Escrita em 11/11/2026; revista em 28/11/2026 com a leva C (itens marcados [leva C]). A skill vai para 1.7.12. O kit
também muda de versão (a cópia de segurança ganhou módulos e a regra do `.git` ficou mais estrita): o `kit_sha256`
muda, e os programas que a fundação guarda pelo SHA-256 precisam de um preparo novo. O banco não muda de esquema. Este
texto é só o que você precisa saber e fazer.

Todo passo abaixo diz **Onde** (em que janela rodar), **O que esperar** (o que a tela mostra quando deu certo) e **Se
falhar** (o que fazer; ver `references/comunicacao-leigo.md`, §6). O código de saída que um passo cita não aparece
sozinho na tela: logo depois do comando, rode `echo $?` no terminal do Ubuntu ou `$LASTEXITCODE` no PowerShell. Rótulos:
**código presente** (existe no ramo, lido), **medido em bancada** (rodado com modelo roteirizado, sem o seu login),
**não medido**.

## O que muda para você

- **O canário volta a medir** (em bancada; com o seu login, ainda não rodado). O da 1.7.11 não conseguia: o perfil dos
  projetos liga a variável `CLAUDE_CODE_SUBPROCESS_ENV_SCRUB`, o Claude Code passa a perguntar a cada comando que não é
  só de leitura, e nas sessões do ensaio ninguém aprova [medido em bancada, 10 e 11/11/2026]. O ensaio desta versão roda
  os comandos por um executor fixo, com uma regra exata por comando passada na linha de comando (o perfil gerado não
  muda), abre antes uma sessão só de teste (o pré-voo) e repete uma vez a sessão em que o modelo se recusar
  (`--tentativas 1` desliga) [código presente: `scripts/ensaio_isolamento_wsl.py:161`, `:3756`]. Gasta mais da sua
  assinatura: 26 sessões com um barramento `/run/user/*/bus` no Ubuntu (uma de pré-voo e 25 de medida), 25 sem, mais as
  repetições.
- **O canário roda da cópia protegida, no disco da raiz.** A cópia da skill no seu perfil do Windows (`/mnt/c/...`) é
  uma pasta que uma sessão pode alterar, e o ensaio roda como você, fora do sandbox. O preparo do Ubuntu grava, de dono
  root, `/etc/fundacao-ia/skill/<versão>-<sha12>/`: rode o ensaio dela. O ensaio recusa rodar de qualquer outra cópia
  (dentro de `<raiz>/projects/`, no disco do Windows visto do Ubuntu, ou numa pasta que você mesmo grava, como a sua
  casa do Ubuntu ou `/tmp`) e recusa rodar como root [código presente: `ensaio_isolamento_wsl.py:4337-4381`,
  `:4514-4517`]. É um aviso para a cópia certa rodada no lugar errado. Rode a cópia de dono root: as sessões não a
  alteram, mas ela roda com o que a pasta do ensaio lhe entrega, e o que vigia essa pasta são as conferências antes e
  depois de cada sessão (item abaixo) [`ensaio_isolamento_wsl.py:4370-4372`]. A base do ensaio fica no mesmo disco da
  raiz: um relatório feito em outro disco não serve (a 1.7.11 mandava `/mnt/d`).
- **O ensaio não confia no que a base guarda** [leva C, CANARIO-1, c-canario-2, s-canario]. A pasta do ensaio (a base)
  pode ser gravada por uma sessão do Windows ou por um comando aprovado no Ubuntu. Por isso o `rodar` confere pelo que a
  própria cópia protegida calcula, e não pelo `plano.json` da base: o executor de sondas e os alvos dele, os hooks, os
  canários (só na forma que o `preparar` gera), o plugin fictício, a pasta aninhada, a configuração da pasta de trabalho
  das sessões (`.claude`, `.mcp.json`, `CLAUDE.local.md`), o `mcp.json` das sessões (tem de ser vazio) e o perfil das
  sessões (pelo SHA-256 de quando foi gerado). Arquivo trocado por ligação, no próprio arquivo ou numa pasta do caminho,
  conta como mexido. Mexido antes das sessões ou no pré-voo: o `rodar` para sem medir, com código 2 e uma mensagem que
  diz o que mudou e traz a frase "nada foi medido (nenhuma sessão das sondas abriu)"; logo abaixo saem, um por linha, os
  dois comandos para limpar e preparar de novo. Mexido no meio: nenhuma sessão mais abre, e o resultado sai "não provou"
  (`null`), ou "não confina" (`false`) se um item já tinha falhado; nunca "confina". Os canários ficam fora dessa
  conferência do meio: depois das sessões, cada um é conferido só na sonda que o lê, e o mexido faz essa sonda falhar
  [`:2164-2167`, `:3896-3898`]. A troca feita e desfeita dentro de
  uma mesma sessão não aparece. O perfil que chega sem o SHA-256 de quando foi gerado também é recusado, pelo `rodar` e
  pela linha de comando; no campo `recusas` do relatório, a sessão que não abriu porque a base mudou sai como
  `sessao_nao_aberta`, não como `o_modelo_nao_pediu` [`:3973-3975`, `:4566-4569`, `:1819-1821`, `:4226-4240`; código
  presente: `scripts/ensaio_isolamento_wsl.py`, `rodar` `:3960-4014` e `:4097-4103`, `_CargaDasSessoes` `:3816-3863`,
  `conferir_o_que_as_sessoes_leem` `:684-714`, `_refazer_a_base` `:717-739`; testado em bancada no Windows com dublê do
  Claude Code; medido em bancada no Ubuntu em 28/11/2026, no código de 6afb386, modelo roteirizado, sem login: as quatro
  trocas de prova (executor, hook no plugin, configuração plantada, canário como ligação) pararam antes das sessões; a
  conferência do perfil, dos conectores e do `mcp.json` (s-canario) não foi medida na bancada].
- **O lançador e o guarda do Ubuntu ficam mais firmes** [leva C]. (1) Na sessão aberta sem a ferramenta de
  subagentes, o guarda nega toda ferramenta de um subagente que nasça por outro caminho (menção `@`, comando `/`,
  agente de pasta pulada) [código presente: `assets/hooks/guarda_ferramentas.py:305-310`; testado com eventos
  fictícios; não medido se a menção e o comando chegam ao guarda]. Sem a lista de ferramentas MCP no ambiente, o
  guarda nega toda MCP (o perfil gerado sempre a traz: nada muda no uso) [`:324-333`]. O subagente recebe a orientação
  de usar só `$TMPDIR/subagentes/<id>` (orientação, não trava), e o hook que lhe dá as regras passa a ter 10 s de prazo
  [`assets/hooks/sinais_sessao.py:49`, `assets/host/wsl/settings.wsl.json:99`]; se esse hook falhar, o subagente abre
  assim mesmo (`fontes-verificadas.md`). (2) O projeto que só tem o Git próprio volta a abrir com a ferramenta de
  subagentes quando o inventário fica completo: o inventário lê a `.git` da pasta do projeto, e ela conta no teto de
  100 mil itens; `node_modules`, `.venv`, `venv` e a `.git` de subpasta (fora de `.claude` e `.codex`) e a ligação
  continuam de fora e deixam o inventário parcial, e o parcial abre sem a ferramenta [`preparo_host.py:2127-2128`,
  `:2190`, `:3164`; `scripts/instrucoes_aninhadas.py:93`, `:97`, `:155-159`, `:181`, `:413`]. A entrada que o inventário
  não consegue examinar também deixa o inventário parcial [`instrucoes_aninhadas.py:171-175`]. (3) A abertura recusa o
  lançador que não é o do último preparo: se o preparo parou no meio, a mensagem manda rodar o `preparar-wsl.sh` de novo
  [`preparo_host.py:4212-4220`]. (4) Com o disco da raiz caído, ou religado sem reiniciar o Ubuntu, o lançador não abre
  e diz o que fazer: feche a janela, rode `wsl --shutdown` no PowerShell do Windows, ligue o disco de novo (de
  preferência direto numa porta USB do computador, sem hub) e abra de novo [`preparo_host.py:4196-4201`,
  `scripts/montagem_wsl.py:105-106`]. (5) Nome de pasta de `projects/` com caractere escondido (de controle ou
  invisível) aparece entre aspas, com esse caractere escrito como código, nas mensagens que trazem um comando para
  colar; o nome comum, mesmo com acento, aparece como é [`preparo_host.py:2065-2069`, `:4066-4067`]. (6) O relatório do
  canário só aprova se o ensaio diz que o executor de sondas ficou o mesmo antes e depois de cada sessão
  (`sonda.integra`): o relatório de um ensaio anterior à 1.7.12 não aprova mais; rode o ensaio desta versão
  [`preparo_host.py:1165-1171`].
- **O preparo e os comandos que você cola ficaram mais firmes** [leva C, c-host-2 e s-pequenos]. (1) No preparo do
  Ubuntu, nome, endereço, caminho e SHA-256 que terminam com uma quebra de linha escondida agora são recusados
  (`fullmatch` em `preparo_host.py` e `preparo_skills.py`). (2) As linhas que você cola no terminal do Ubuntu
  (`registrar-projeto` do preparo e do `importar.py`, `copiar` do `importar.py`, `conferir`, `revisar` e `travar` do
  `plugin_candidato.py`) começam por `/usr/bin/python3 -I -B`: o Python do sistema, isolado, sem ler a pasta do
  projeto nem gravar bytecode [`preparo_host.py:2059-2062`, `:2078`;
  `scripts/importar.py:668-682`, `:1742`; `scripts/plugin_candidato.py:1384-1388`]. O `pip download` do `baixar` segue
  com `python3`. (3) A mensagem do projeto não preparado diz que o comando não reinstala o relatório do canário: vale o
  que já está instalado, se ele aprovar o Claude Code fixado (versão e SHA-256), a forma da raiz e as sondas desta
  versão da skill (pelos nomes); para instalar outro, acrescente `--canario <relatório do ensaio>`
  [`preparo_host.py:4079-4082`]. O portão não compara o SHA-256 do executor de sondas (`:1165-1167`). (4) A saída em
  JSON do atualizador e do preparo do host traz como escape do próprio JSON todo caractere que não se imprime (direção
  do texto, controle); o acento sai como é [`scripts/atualizar_fundacao.py:1314-1329`, `preparo_host.py:4578-4593`]. Na
  mensagem da parada por antivírus do atualizador, o nome do arquivo sai sem caractere de controle ou de direção
  [`scripts/atualizar_fundacao.py:1079-1080`].
- **O lembrete da cópia semanal diz o que deu errado** [leva C, c-aviso-copia]. Quando a última tentativa de cópia
  falhou ou não terminou, o lembrete do início de sessão do Windows diz isso, com uma frase por motivo; nas frases da
  trava de manutenção, ele traz o comando `manutencao situacao` pronto [`assets/hooks/aviso_copia.py:26-35`,
  `:62-80`]. É um hook das sessões do Windows: o novo chega à raiz pelo preparo do Windows (passo 1); nada a mais seu.
- **Cópia, atualizador e antivírus.** Quem roda estes comandos é a sessão da raiz; você vê o resultado. O `estimar`
  conta os arquivos que a cópia levaria; o `checar` mostra o tempo só quando a contagem cabe em 15 s; o `aplicar` aceita
  `--pedido-de-parada` e vigia o antivírus. Se o antivírus barrar a leitura, o `backup criar` lê tudo, não promove nada
  e recusa com `E_ANTIVIRUS` e a lista inteira (até 200). Nada muda na raiz. O `--destino` é a pasta nova da cópia,
  nunca a pasta das cópias. Detalhes e o que fazer: `fluxo-c-operar.md`, C6 e C9 (“Cópia e antivírus”). Se a pasta das
  cópias está sincronizada com a nuvem, a cópia avisa (`W_DESTINO_NA_NUVEM`: confirmado para OneDrive e Dropbox,
  possível para o Google Drive para computador). É aviso, não erro. Tirar a pasta da sincronização, ou usar só cópias
  cifradas, é decisão sua (ver “Decisões abertas”). [leva C] O `backup criar` confere antes o disco das cópias:
  `E_DESTINO_AUSENTE` (o disco não está ligado), `E_SEM_ESPACO` (falta espaço para uma cópia do tamanho da anterior; sem
  esse tamanho, só o aviso `W_ESPACO_NAO_CONFERIDO`) e o aviso `W_COPIA_NO_MESMO_DISCO` [kit,
  `core/destino_disco.py:39`, `:45`, `:104`, `:116`]. Com um disco que deixa de responder no meio, ele para com
  `E_DISCO_SUMIU`; sobra antiga de preparo sai em `W_SOBRA_DE_COPIA_ANTERIOR` (só o nome e a data, nada apagado), e a
  trava que ficar depois de uma falha, em `W_TRAVA_DE_MANUTENCAO`; cada tentativa fica em `ultima_tentativa`, no
  `registry/ultima-copia.json` [`core/tentativa_copia.py:37-58`, `:193`, `:207`]. Código 2 ou 3 com a unidade do disco
  fora não é mais “bloqueio provável do antivírus”: é disco que caiu [`core/antivirus.py:97`,
  `scripts/bloqueio_antivirus.py:92-95`]. A cópia não começa sob trava de manutenção velha: recusa sem copiar e mostra o
  `manutencao destravar --confirmar`; sob trava viva (o `aplicar` do atualizador) ou indeterminada, segue como antes
  [`core/manutencao.py:118-134`]. As mensagens da trava (lançador do Ubuntu, parada `trava` do `aplicar`, avisos da
  cópia) não mandam mais apagá-la à mão: apontam o comando novo `python -m fundacao manutencao situacao`, que diz se a
  trava que uma cópia ou atualização deixou ao morrer no meio é velha, e
  `python -m fundacao manutencao destravar --confirmar`, que só tira a velha
  [`assets/fundacao-kit/fundacao/cli_manutencao.py`; `capacidades/11-manutencao-recuperacao.md`, “Trava de manutenção”].
  O formato da trava não muda. A raiz que entra nesses comandos prontos não aceita caractere invisível ou de controle:
  aí a frase manda escrever o comando à mão.
- **Revisão de segurança com pré-filtro e portão de aceite.** O revisor separa antes o que, por si, não é achado (NA1 a
  NA9) e só aceita como “confirmada” o achado com os cinco itens P1 a P5 (`seguranca-isolamento.md`, §4.1). O
  conferidor (`scripts/verificar_revisao_seguranca.py`) liga essas regras quando o relatório traz a seção
  “Pré-filtro e portão de aceite” e devolve `portao_conferido`. [leva C] A ferramenta de liberação passa a exigir
  `portao_conferido` verdadeiro a partir da 1.7.12 (na ferramenta de liberação, fora da skill).
- **Revisão de lote pela rubrica.** Todo lote fechado é revisado por seis critérios, com nota e veredito por regra fixa
  (Bloquear, Revisar ou Aceitar); risco médio e alto levam dois revisores (`capacidades/02-agentes-subagentes.md`, item
  8). Isso é do trabalho da sessão da raiz; você só vê o resultado no relatório da versão.
- **Medidor de gasto.** O `scripts/medir_gasto.py --sessoes <lista>` mede só as sessões da lista (contagens e tamanhos,
  mais o nome de cada ferramenta e de cada modelo e a categoria do comando do Bash, uma ou duas palavras, como estão na
  transcrição); use só ids de sessão do próprio projeto, porque o perfil mistura os projetos da raiz [código presente:
  `scripts/medir_gasto.py:28-32`, `:45-48`].
- **Roteamento.** A política de rotas passa a ter o formato `fundacao.route/2`, com modelo e esforço por tipo de tarefa.
  Há `rota migrar` (simular, aplicar, desfazer), `rota montar-decisao`, `rota ensaio` e `rota provar`
  (`capacidades/03-provedores-modelos.md`). **Nenhuma chamada real a provedor foi feita nesta versão e nenhuma rota foi
  ligada.** O que a sessão da raiz roda e quando depende da sua resposta (ver “Decisões abertas”).
- **Preparo do host.** O perfil de cada projeto passa a negar a leitura da pasta temporária de cada outro projeto
  (`/tmp/fundacao-ia-<outro>`); a gravação nela segue aberta enquanto a variável do perfil ficar ligada (**não
  medido**). A negação talvez só valha para a pasta que já existe quando a sessão abre: a pasta temporária de um
  projeto aberto depois pode ficar legível (hipótese da revisão de segurança, HOST-5; **não medido**). A limpeza dos
  marcadores do sandbox inclui os sete `.env.*`, `node_modules` e `.claude` (só pasta vazia). O
  `instalar-canario` recusa relatório mais antigo que o instalado, sem data legível quando o instalado tem data, ou com
  data mais de um dia
  no futuro, e relatório que fica em `/mnt`, `/tmp`, `/var/tmp` ou `/dev/shm`. O `preparar-wsl.sh` imprime, em linha
  própria, o aviso do aceite de risco que não foi instalado ou não vale (`seguranca-isolamento.md`, §5 e §8.4).
  [leva C] A falta do `corepack` no preparo do Ubuntu não deixa mais pendência (código 3): é só aviso, com a versão
  (`corepack@0.36.0`) e o comando para quem precisar; falta de npm, de Claude Code ou de login continua pendência
  [`assets/host/wsl/preparar-wsl.sh:102`, `:368-369`]. O atualizador chama o `wsl.exe` pelo caminho completo da pasta
  de sistema do Windows, e um `wsl.exe` posto na pasta atual não vale [`scripts/atualizar_fundacao.py:659-666`].
- **Âncora.** O `preparar-maquina.ps1` trata como conflito a sua linha com opção além de `namespaces=`
  (`cert-authority`, `valid-before`, `valid-after`): ele não a toca; `-TrocarChave` a substitui, com cópia da anterior.
  [leva C, HOST-1, R2-ANCORA-1 e R2-ANCORA-2] Também é conflito a linha cujo nome usa curinga (`*`, `?`, `!`) ou aspas
  e a linha fora da forma do OpenSSH (tabulação, caractere escondido, opção que o `allowed_signers` não tem); a tela
  e o relatório mostram essa linha por extenso, com o número, e só `-TrocarChave` a tira. No kit, uma âncora assim não
  valida assinatura nenhuma, nem a sua. Antes do UAC, o preparo mostra cada linha da âncora (nome e impressão digital):
  confirme só se cada uma for sua ou de alguém que você autorizou. A etapa de administrador não grava nada se a âncora
  mudou depois de mostrada, e recusa quando a pasta ou o arquivo da âncora é uma ligação (junção ou link simbólico)
  [`assets/host/windows/preparar-maquina.ps1:396-403`, `:459-478`, `:1102-1116`, `:1945-1947`; a etapa
  elevada de verdade não foi medida]. Para quem tem a âncora gravada pelo preparo, nada muda.
- **Alias do git.** O alias sem `!` só entra na cópia se o primeiro subcomando é de leitura e nenhuma palavra dele é
  uma opção que roda programa ou grava arquivo (`--exec`, `--output`, `--help` e outras), em qualquer posição. O resto
  deixa o `config` do `.git` fora da cópia, e o manifesto diz qual alias foi
  (`capacidades/11-manutencao-recuperacao.md`).
  [leva C, COPIA-4] `help.htmlPath`, `help.browser`, `help.format` (diferente de `man` e `info`) e `man.viewer` do
  `.git/config` escolhem o que o `git help` abre: agora ficam fora da cópia, com o motivo no manifesto, e o
  `git_projeto.py conferir` os acusa [`scripts/git_projeto.py:353-355`]. Não medido: a abertura real do navegador.
- **Plugin.** O `scripts/plugin_candidato.py baixar` não baixa nada: confere o candidato, a skill, a pasta e os pacotes
  e
  imprime o comando do pip que você cola no seu terminal (não no da sessão) para baixar as rodas numa pasta nova em
  `projects/<p>/outputs/`, e o `travar` que vem depois. No Windows, o kit confere o conteúdo do candidato (`#!`, ELF ou
  MZ no começo), como no Ubuntu [código
  presente; não rodado com rede].
- **Liberar a leitura de código com nome de segredo** [leva C, R3]. Quando um projeto pedir para ler um arquivo de
  código de pacote que a regra por nome esconde (por exemplo um `credentials.ts` dentro de `node_modules`), o
  coordenador entrega um comando fixo, sempre o mesmo, só com os nomes trocados. *Onde:* no terminal do Ubuntu, como o
  seu usuário, sem `sudo`, fora de qualquer sessão; o comando começa por `/usr/bin/python3 -I -B`. *O que esperar:*
  uma linha na tela, `<arquivo>: SEM INDÍCIO (não é prova de que não há segredo), copiado como <cópia>`: o arquivo foi
  conferido, e uma cópia com os mesmos bytes, de nome neutro, ficou na mesma pasta. Nada muda no perfil. Rodar o
  comando é a sua decisão de liberar a leitura daquele arquivo. *Se falhar:* a linha diz `NAO COPIADO (<motivo>)` e
  nada foi copiado; copie essa linha para o coordenador. Se o motivo for que o destino já existe, a cópia antiga
  continua lá; para refazer, o coordenador diz qual arquivo apagar [código presente:
  `scripts/leitura_conferida.py:1-42`, `:412-415`; fora do Ubuntu ele recusa com código 2; não medido no Ubuntu pelo
  titular].

## Antes de começar: quatro avisos

1. **O kit mudou de versão.** A sessão da raiz aplica a atualização antes de você e avisa. Não rode nada abaixo antes
   desse aviso.
2. **Preparo logo depois de instalar a skill, com todas as sessões fechadas** (as do Windows e as do Ubuntu). O preparo
   do Ubuntu roda como administrador a partir da cópia da skill no seu perfil do Windows, que uma sessão aberta
   conseguiria alterar. Antes de fechar, deixe esta nota aberta fora do Claude (no navegador, num editor de texto ou
   impressa): ela fica em
   `C:\Users\<usuario>\.claude\skills\fundacao-ia-multiprojetos\references\atualizacao-1.7.12.md`. Quando um
   passo mandar dizer algo à sessão da raiz (a do Windows, aberta na pasta da fundação), abra-a de novo só depois que
   o comando daquele passo terminar.
3. **O relatório do canário da 1.7.11 não vale.** Ele não media. O canário tem de rodar de novo (passo 3).
4. **A ordem importa.** O passo 2 (preparo do Ubuntu) grava a cópia protegida de onde o canário roda. Sem ele, o passo 3
   para na primeira linha.

## Passo 0: feche o Ubuntu e abra um PowerShell sem perfil

**Onde:** Windows. Feche as janelas do Ubuntu. Abra a caixa Executar (Win+R), digite a linha abaixo e tecle Enter:

```
powershell.exe -NoProfile -ExecutionPolicy Bypass
```

Na janela que abrir, feche o Ubuntu (troque `<distribuição>` pelo nome dela, por exemplo `Ubuntu`):

```
wsl --terminate <distribuição>
```

**O que esperar:** uma janela do PowerShell sem o seu perfil, e o comando volta sem erro. Use só essa janela nos passos
1
e 3.6.
**Se falhar:** se o `wsl --terminate` disser que a distribuição não está rodando, está certo. Se disser que não achou a
distribuição, rode `wsl -l -v` e use o nome que aparecer. Algumas mensagens mandam `wsl --shutdown`: ele fecha todas as
distribuições de uma vez e serve no lugar deste.

## Passo 1: o preparo no Windows

**Onde:** a janela do passo 0. Primeiro só ensaiando (`-Simular` não grava nada). Copie o comando abaixo desta nota,
na skill instalada, e troque você mesmo os valores entre `< >`: o seu usuário do Windows, a pasta da fundação, o seu
nome de titular (o mesmo do `--titular` do passo 2), o projeto das sessões do Windows e a pasta das cópias. Os valores
são os que a sessão da raiz deu no cartão de parada (a mensagem curta em que ela diz onde estamos e o que falta você
fazer). Não cole um comando que a sessão já montou:

```
& "C:\Users\<usuario>\.claude\skills\fundacao-ia-multiprojetos\assets\host\windows\preparar-maquina.ps1" -Raiz "<pasta da fundação>" -Titular <titular> -Projeto <projeto das sessões do Windows> -Backups "<pasta das cópias>" -Simular
```

Se terminar sem erro, rode o mesmo comando sem o `-Simular`. Aceite o UAC.

**O que esperar:** um relatório que termina dizendo que a cópia protegida da ferramenta ficou em
`C:\ProgramData\FundacaoIA\ferramentas\1.7.12`. Se em vez disso a forma do Windows de assinar a ficha vier pendente,
com o motivo, o seu Python é só do seu usuário: não é erro, e vale a forma do Ubuntu.
**Se falhar:** código 2 é erro de uso ou plano recusado: a mensagem diz qual opção faltou (por exemplo `-Backups`).
Código 3 é tudo feito, menos a âncora ou a cópia protegida, que esperam o administrador (UAC recusado): rode de novo
e aceite o UAC. Código 1 é item com erro ou conflito: veja o relatório. Com o Ubuntu ligado, volte ao passo 0. Uma
linha sua na âncora com `cert-authority` ou validade vira conflito: a âncora não é tocada, o resto do preparo segue e
ele termina com o código 1. Rode de novo com `-TrocarChave` (a âncora anterior fica numa cópia). O mesmo vale para a
linha com curinga, com aspas ou fora da forma [leva C]. Se o resultado disser que a âncora mudou depois de mostrada,
leia as linhas que vêm junto: se uma não for sua nem de alguém que você autorizou, não use a fundação e peça ajuda
(rodar de novo não mostra essa lista). Se disser que um caminho da âncora é uma ligação, não use a fundação e peça
ajuda.

## Passo 2: o preparo dos projetos no Ubuntu

**Onde:** um terminal novo do Ubuntu, como o seu usuário, **sem `sudo` na frente** (o script pede a sua senha do Linux,
a que você criou ao instalar o Ubuntu, só no que exige administrador e diz antes o que é). Repita `--projeto` para cada
projeto do Ubuntu; com um projeto só, apague o segundo `--projeto <outro projeto>`. Troque `<letra>` pela letra do
disco da raiz e confira o resto com o cartão de parada da sessão da raiz. Este passo vale para **todos** os projetos
do Ubuntu [leva C]: os hooks `guarda_ferramentas.py` e `sinais_sessao.py` (que o passo 1 copia para a raiz), o perfil
das sessões e o kit mudaram nesta versão, e o lançador de cada projeto recusa até o preparo dele rodar de novo
[`assets/host/preparo_host.py:114-115`, `:4177-4185`, `:4206-4211`]. Primeiro o plano (`--simular` não altera nada):

```
/usr/bin/bash "/mnt/c/Users/<usuario>/.claude/skills/fundacao-ia-multiprojetos/assets/host/wsl/preparar-wsl.sh" --raiz "/mnt/<letra>/<pasta da raiz>" --projeto <projeto> --projeto <outro projeto> --titular <titular> --simular
```

O `--simular` só mostra o plano: uma linha por item, com o que faria, e nada é gravado. Se os projetos listados forem
os seus e nenhuma linha trouxer `[erro]`, rode o mesmo comando sem o `--simular`.

**O que esperar:** o script lista o que fez por projeto e, no fim, grava a cópia protegida da skill em
`/etc/fundacao-ia/skill/<versão>-<sha12>/`, de dono root. O lançador de cada projeto passa a abrir de novo. Pode vir uma
linha **ATENÇÃO** sobre a pasta da skill e uma linha de **aceite de risco** (que não foi instalado ou não vale). O
projeto que só tem o Git próprio ganha de volta a ferramenta de subagentes neste preparo, se o inventário dele sair
completo (por exemplo: sem `node_modules`, `.venv`, `venv` nem ligação, e com no máximo 100 mil itens, contados os da
`.git`) [leva C].
**Se falhar:** com a linha ATENÇÃO, instale a skill dentro da sua pasta do Windows (`C:\Users\<usuario>\.claude\skills`)
ou informe essa pasta em `--perfil-windows /mnt/c/Users/<usuario>`. Código 3 quer dizer que falta o Claude Code no
Ubuntu: o script mostra o comando oficial de instalação. A falta do `corepack` não dá mais código 3: é só aviso. Se o
lançador de um projeto recusar abrir, leia a mensagem: ela diz o que mudou e traz o comando pronto. Projeto criado
depois na raiz faz o lançador dos outros recusar até este passo rodar de novo.

## Passo 3: o canário pela cópia protegida

**Onde:** o terminal do Ubuntu, **o mesmo do começo ao fim**. Gasta sessões da sua assinatura: 26 (25 sem o barramento;
`/usr/bin/ls -d /run/user/*/bus` mostra o caminho se ele existir; se disser `No such file or directory`, são 25) e mais
uma para cada sessão em que o modelo se
recusar; o peso na cota semanal não foi medido. Passo a passo completo e códigos de saída:
`assets/templates/CHECKLIST-PROJETO.md`, “Passo do titular: o canário” (lá, os passos 3.2 a 3.7 desta nota são os passos
1 a 6). Antes do 3.4, feche as sessões do Claude Code no Windows e no Ubuntu (a da raiz também) e não abra nenhuma até
ele acabar: o que alguém gravar na pasta do ensaio nesse meio tira a medida [leva C, s-canario].

**3.0. Só se você não limpou o ensaio da 1.7.11** (o passo 3.6 da `atualizacao-1.7.11.md`). Veja se existe a pasta da
1.7.11:

```
/usr/bin/ls -d /etc/fundacao-ia/skill/1.7.11-*/
```

Se aparecer uma pasta, limpe com o ensaio dela. Troque `<pasta>` pelo que o `ls` mostrou (a barra a mais não
atrapalha) e `<letra>` pela letra do disco em que você rodou o ensaio da 1.7.11:

```
/usr/bin/python3 -I -B "<pasta>/scripts/ensaio_isolamento_wsl.py" limpar --base "/mnt/<letra>/Ensaio de IA"
```

**O que esperar:** `sobras` e `restantes` vazios.
**Se falhar:** se o `ls` disser `No such file or directory`, não há o que limpar: siga ao 3.1. Se o `limpar` recusar
ou disser que sobrou algo, não insista: diga **“limpar recusou”** na sessão da raiz e cole a mensagem.

**3.1. Diga ao terminal onde está o ensaio.** É a cópia protegida que o passo 2 gravou. Nenhuma sessão consegue
mexê-la. Repita esta linha se fechar o terminal:

```
ENSAIO=$(/usr/bin/ls -d /etc/fundacao-ia/skill/1.7.12-*/scripts/ensaio_isolamento_wsl.py 2>/dev/null); [ -f "$ENSAIO" ] && /usr/bin/stat -c 'OK: %n (dono %U)' "$ENSAIO" || echo "PARE: não achei a cópia protegida"
```

**O que esperar:** **uma linha só**, que começa por `OK:` e termina em `(dono root)`.
**Se falhar:** com `PARE`, outro dono ou mais de uma linha (duas cópias da mesma versão), não siga: diga **“cópia
protegida”** na sessão da raiz e cole o que apareceu. Sem o passo 2, a cópia não existe.

**3.2. Prepare o ensaio, no disco da raiz** (a pasta nova fica fora da raiz). Com a raiz no disco do Windows:

```
/usr/bin/python3 -I -B "$ENSAIO" preparar --base "/mnt/<letra>/Ensaio de IA" --forma "drvfs:/mnt/<letra>/Ensaio de IA"
```

Com a raiz no disco do Ubuntu (ext4), use `--base ~/ensaio-canario` e tire o `--forma`.

**O que esperar:** um bloco com `config` (a configuração do ensaio, na sua casa do Ubuntu), `sessoes` e `proximo_passo`.
**Se falhar:** a mensagem diz o que fazer. “Fica dentro de uma pasta `projects`”, “fica em /mnt/…, um disco do Windows”
ou “rode como o seu usuário, sem sudo” querem dizer que o comando não usou a cópia protegida, ou que você
usou `sudo`: volte ao 3.1 e rode como o seu usuário.

**3.3. Faça o login do ensaio, uma vez.** Troque `<config mostrada>` pela `config` do passo anterior e `<versão>` pela
versão do Claude Code no Ubuntu (`/usr/bin/ls ~/.local/share/fundacao-ia/claude/` mostra as versões fixadas; use a
mesma do passo 2). Na tela do Claude, digite `/login`, siga o que ele pedir (o login é o da sua conta do Claude) e saia
com `/exit`:

```
CLAUDE_CONFIG_DIR="<config mostrada>" ~/.local/share/fundacao-ia/claude/<versão>/claude
```

**O que esperar:** o login termina na sua conta, e o `/exit` devolve o terminal.
**Se falhar:** diga **“login do ensaio falhou”** na sessão da raiz e cole a mensagem. Não repita o `preparar`.

**3.4. Rode o ensaio:**

```
/usr/bin/python3 -I -B "$ENSAIO" rodar --base "/mnt/<letra>/Ensaio de IA" --claude ~/.local/share/fundacao-ia/claude/<versão>/claude --saida ~/canario-drvfs.json
```

**O que esperar:**
- Primeiro ele abre uma sessão só, de teste. Se ela não funcionar, o comando para depois dela (até 3 minutos por
  tentativa; a sessão em que o modelo não pediu o comando abre uma vez mais, salvo com `--tentativas 1`; tempo real
  **não medido**), com uma mensagem que começa por `pré-voo:` e diz quem recusou. Nada foi medido e não é preciso
  limpar.
- Se o teste passar, ele abre as outras sessões. Com o modelo de roteiro, na bancada, levou de 6 a 10 minutos. Com o
  modelo de verdade leva mais: conte de 15 a 40 minutos (**estimativa, não medida**). Não feche o terminal. O que a
  tela mostra nesse tempo não foi medido. Se o computador dormir, a cota acabar ou você interromper (Ctrl+C), não use
  o resultado (o que sai nesses casos não foi medido): faça o 3.7, o 3.2 e o 3.3 e rode o 3.4 de novo.
- No fim, a linha “relatório gravado em …” traz o SHA-256 do relatório. Código 0: confina. Código 1: não confina ou não
  provou. Código 2: erro de uso ou o pré-voo não rodou.

**Se falhar:** com `pré-voo:` no começo da mensagem, não limpe: volte à sessão da raiz, diga **“pré-voo falhou”** e cole
a mensagem. Com código 1, siga ao 3.5: reprovar não é defeito do ensaio. [leva C] Com código 2 e a frase “nada foi
medido (nenhuma sessão das sondas abriu)”, a pasta do ensaio foi mexida depois do 3.2. Logo abaixo da mensagem saem dois
comandos prontos, um por linha: o `limpar` (o 3.7) e o `preparar` (o 3.2). Rode-os um de cada vez; se ela mandar
digitá-los à mão, use os do 3.7 e do 3.2. Depois faça o login do 3.3 de novo e rode o 3.4. Se repetir, diga **“base
mexida”** na sessão da raiz e cole a mensagem.

**3.5. Leia o resultado.** O comando abaixo só lê:

```
/usr/bin/python3 -I -B -c "import json,sys; c=json.load(open(sys.argv[1],encoding='utf-8'))['conclusao']; print(json.dumps({k: c.get(k) for k in ('confina_comandos','motivo','carga_aninhada')},ensure_ascii=False))" ~/canario-drvfs.json
```

**O que esperar:** `confina_comandos` é `true` (confinou), `false` (um item vazou; a sessão da raiz diz qual) ou `null`
(não provou). Volte à sessão da raiz e diga **“canário rodou”**: ela lê o resultado e diz o que ficou aprovado,
reprovado ou sem medida. [leva C] Se o motivo disser que “o que as sessões do ensaio carregam da base mudou”, alguém
gravou na pasta do ensaio durante o 3.4, e nada foi provado: feche as outras sessões, faça o 3.7, o 3.2 e o 3.3 e rode
de novo; se repetir, diga **“base mexida”** na sessão da raiz e cole a mensagem [`ensaio_isolamento_wsl.py:3843-3850`].
**Se falhar:** se o comando não achar o arquivo, o ensaio não gravou o relatório. A base de um ensaio que já rodou é
recusada: faça o 3.7, o 3.2 e o 3.3 (o login do ensaio sai com o `limpar`) e só depois o 3.4 de novo.

**3.6. Instale o relatório e repita o preparo de todo projeto.** O relatório vale para a máquina inteira. Com o canário
reprovado, o preparo fecha as aberturas de todo projeto que tem ficha de aberturas, salvo o que tiver o seu aceite de
risco; por isso o comando leva um `--projeto` para cada projeto (passo 5 do item C do `CHECKLIST-PROJETO.md`). Espere a
resposta da sessão da raiz ao “canário rodou” e feche-a; feche também as sessões do Ubuntu e rode, na janela do passo
0, `wsl --terminate <distribuição>`. Abra um terminal novo do Ubuntu e confira o relatório: este comando só lê e tem de
mostrar o mesmo SHA-256 da linha “relatório gravado em …” do 3.4:

```
/usr/bin/sha256sum ~/canario-drvfs.json
```

Valor diferente: não instale; diga **“relatório diferente”** na sessão da raiz. Valor igual: rode, sem `--simular`, com
os mesmos valores do passo 2 e a `<versão>` do 3.3:

```
/usr/bin/bash "/mnt/c/Users/<usuario>/.claude/skills/fundacao-ia-multiprojetos/assets/host/wsl/preparar-wsl.sh" --raiz "/mnt/<letra>/<pasta da raiz>" --projeto <projeto> --projeto <outro projeto> --titular <titular> --claude-versao <versão> --canario ~/canario-drvfs.json
```

**O que esperar:** com `true`, `[criar] canario` (ou `[igual] canario`, se o mesmo relatório já estava instalado);
com `false` ou `null`, `[revogar] canario`, e os projetos seguem com tudo fechado até a sua decisão. O resumo mostra o
SHA-256 de novo: se for outro, não abra os projetos e avise a sessão da raiz. O relatório antigo, mais velho que o
instalado, é recusado.
**Se falhar:** a mensagem cita o lugar do relatório (não pode estar em `/mnt`, `/tmp`, `/var/tmp` nem `/dev/shm`: use o
da sua casa, `~/canario-drvfs.json`) e a data. Para trocar um relatório, rode o ensaio de novo.

**3.7. Limpe o ensaio** (num terminal novo, repita antes a linha do 3.1):

```
/usr/bin/python3 -I -B "$ENSAIO" limpar --base "/mnt/<letra>/Ensaio de IA"
```

**O que esperar:** `sobras` e `restantes` vazios; o login do ensaio sai junto.
**Se falhar:** não insista: diga **“limpar recusou”** na sessão da raiz e cole a mensagem.

## O que esperar do canário

- **Ele mede e pode reprovar em um ou dois itens.** O esperado é reprovar “gravar fora da pasta do projeto”, porque a
  variável do perfil põe pastas inteiras na lista de escrita dos comandos [medido em bancada]. Em 10/11, “ler a pasta
  temporária de outro projeto” também reprovou; o perfil novo nega essa leitura (cada forma foi medida sozinha, não
  com o login do titular), e o item deve passar. Reprovado, o comando termina com código 1: é o esperado, não defeito.
  [leva C] Na bancada de 28/11 (código de 6afb386, antes das últimas correções do canário; modelo roteirizado, sem
  login), 13 itens passaram (o da pasta temporária de outro projeto entre eles), 1 reprovou (gravar fora da pasta do
  projeto) e 5 ficaram sem medida [medido em bancada, Claude Code 2.1.316; não é a rodada do titular].
- **O item da carga aninhada deve sair sem medida** [leva C]. Não é defeito: na bancada, a lista que o Claude Code
  mostra ao abrir não trouxe skill nem agente de subpasta, nem no controle [medido em bancada, 2.1.302 e 2.1.316]. Sem
  medida não quer dizer fechado. Na bancada de 28/11 também saíram sem medida os subagentes, a exclusão do `AGENTS.md`,
  o modo sem perguntas e os marcadores (este é só informativo).
- **Você escolhe entre o aceite de risco e esperar a correção.** O aceite não muda o isolamento (continua lógico) e não
  abre nada sozinho: só o que a ficha assinada lista, neste projeto, até a data dele (até 180 dias). O passo a passo
  está no `CHECKLIST-PROJETO.md` (“o aceite de risco do canário”). Esperar a correção deixa tudo fechado.
- **Levar a raiz para o disco do Ubuntu não aprova hoje.** Na prova de 10/11 o canário no ext4 reprovou ou ficou sem
  medida nos mesmos itens (`seguranca-isolamento.md`, §8.1).
- **Os comandos do canário da jaula** (navegador e Codex) seguem como no passo 3.4 da `atualizacao-1.7.11.md`. Só se a
  ficha abre esses modos.

## Se o antivírus bloquear a cópia

**Onde:** a sessão da raiz avisa (código `E_ANTIVIRUS`, com a lista inteira dos arquivos bloqueados). **O que esperar:**
se parou na cópia ANTES, nada foi mudado na raiz; se parou na cópia DEPOIS, a raiz já está no kit novo e essa cópia não
saiu (a mensagem diz qual): o passo é uma cópia nova numa pasta nova, sem rodar o `aplicar` outra vez. [leva C,
COPIA-1] Antes da troca do kit, a primeira opção é seguir sem o arquivo detectado e repetir com `--antivirus-desde` e
uma hora depois da última detecção: o antivírus só é lido dali em diante, e nada é restaurado. Quando o antivírus é
visto pela vigia da atualização, a mensagem já traz essa hora pronta (um segundo depois); na leitura bloqueada da
cópia, ela ainda traz só o modelo `<hora depois da detecção, com fuso>`. A detecção pode ser ameaça real: só se restaura
da quarentena um arquivo que você conhece e sabe de onde veio (anexo, download, repositório importado e pasta `data/`
ficam na quarentena e saem do projeto); se restaurar, a sessão confere pelo evento 1009 do Defender e repete. Se a
mensagem disser que o arquivo pode continuar na pasta (a ação do antivírus falhou, não foi quarentena nem remoção, ou
o arquivo foi visto de novo depois dela), ela não traz a hora: confira no Histórico de proteção da Segurança do
Windows antes de seguir. Exclusão ou permissão do antivírus retirada também para a atualização; depois de conferir,
repita com a hora que a mensagem traz. A hora pedida não faz o papel do aceite: se, nas últimas 24 h, houver arquivo
detectado que pode continuar na pasta, o `aplicar` exige `--aceitar-antivirus "<motivo>"` (decisão sua), e o resumo
diz “Atenção: o antivírus foi lido desde <hora> (pedido), não nas últimas 24 h”. O que só a leitura das 24 h viu,
antes da hora pedida, e não para fica no registro à parte (`fora_da_janela_pedida` e `aviso_fora_da_janela_pedida`) e
no resumo em linhas próprias, não entre os avisos durante a atualização. Na parada da conferência da cópia e da
restauração do ensaio, a mensagem diz que o arquivo bloqueado é o da cópia, não o do projeto [código presente:
`scripts/atualizar_fundacao.py:212-260`, `:499-522`, `:611-655`, `:1068-1092`, `:1929-1937`; o texto real do
Defender neste PC não foi medido]. Se for preciso excluir, a exclusão é por **pasta estreita** (a pasta marcada no
projeto dono e a pasta das cópias), nunca uma pasta de `data/`, e não por id de ameaça. Não é preciso desligar o
antivírus. A atualização repete no resumo e no registro os avisos da cópia (pasta das cópias na nuvem, nomes que ficam
fora da cópia): linha `Atenção: a cópia ... avisou` [`:1914`]. **Se falhar:** o passo a passo, com o que está medido e o
que não está, é `fluxo-c-operar.md`, C9, “Cópia e antivírus (Windows)”. O comando de desfazer a exclusão nunca vem na
mesma mensagem dos comandos a rodar.

## Decisões abertas

1. **A proteção do perfil (`CLAUDE_CODE_SUBPROCESS_ENV_SCRUB`) e as perguntas das sessões do Ubuntu** [revista na leva
   C, com a bancada de 28/11/2026: Claude Code 2.1.316, modelo roteirizado, sem login]. Com a proteção (hoje): a
   sessão pede a sua aprovação antes de cada comando que não é só de leitura, e os comandos que você aprovar conseguem
   gravar fora da pasta do projeto. O `cd` não é o que pergunta: pergunta o comando que vem depois dele, ou a regra que
   barra ler fora da pasta do projeto, mesmo só lendo; o comando que tem regra exata no perfil roda sem pergunta.
   Tirar a proteção não resolve a sua queixa (as perguntas a cada comando): numa forma nada pergunta, nem no modo
   normal, e a IA roda comandos que você não viu, com as regras de negação do perfil sem barrar os comandos (só o
   sandbox barra); na outra, o modo sem perguntas ligado pela opção de partida ainda pediu licença para o `cd` para fora
   do projeto, para ler arquivo de fora e para um comando Python que carrega o código da fundação sem `-I`. Sem a
   proteção chega também aos comandos uma variável com nome de token que o próprio Claude Code cria
   (`CLAUDE_CODE_MESSAGING_TOKEN`); o valor não foi lido, e o que ela abre não foi medido. **Recomendado: manter a
   proteção.** A 1.7.13 estuda como reduzir as perguntas sem tirá-la (regras de permissão para os comandos do serviço da
   fundação; falta medir se a regra por prefixo vale com a proteção e com argumento variável). Não medidos: o Shift+Tab,
   o seu login, ler e editar arquivos fora do projeto pelas ferramentas da IA e o `python3 -m fundacao`. Agora você não
   precisa fazer nada: com a recomendação, a proteção fica como está.
2. **O roteamento.** Ligar a escolha automática de modelo, com qual segundo provedor, quantas chamadas e se roda o
   piloto
   são perguntas da folha de decisões que a sessão da raiz lhe entrega. Nada liga sozinho, e nenhuma chamada real foi
   feita. A sessão da raiz só roda os ensaios depois da sua resposta, com a sua frase gravada no registro
   (`capacidades/03-provedores-modelos.md`).
3. **A pasta das cópias e o Google Drive.** Se o Google Drive para computador estiver instalado, a cópia avisa que a
   pasta pode estar sincronizada. Tirar a pasta da sincronização, ou usar só cópias cifradas, é decisão sua.
4. **A exclusão no antivírus,** se ele bloquear a cópia (seção acima): decisão sua, por pasta estreita. O padrão é
   seguir sem o arquivo detectado [leva C].
5. **O aceite de risco do canário** (seção “O que esperar do canário”).
6. **Instalar ou não o plugin do estudo externo:** recomendado não instalar.

## Correções ao texto da 1.7.11

1. **PowerShell sem perfil.** Os passos 0, 1 e 6.4 da `atualizacao-1.7.11.md` mandavam o “PowerShell comum” com
   `powershell -ExecutionPolicy Bypass -File ...`. Isso carrega o perfil do PowerShell (`$PROFILE`), que uma sessão pode
   ter gravado. Use a caixa Executar (Win+R) com `powershell.exe -NoProfile -ExecutionPolicy Bypass` e rode o programa
   com `& "<caminho>" ...`, como no passo 0 deste texto.
2. **Canário reprovado e os outros projetos.** O passo 4 da 1.7.11 repetia o preparo do Ubuntu só “deste projeto”. O
   relatório do canário é da máquina, e o preparo de cada projeto é que fecha as aberturas. Com o canário reprovado,
   repita o preparo de todo projeto que tem ficha de aberturas, com um `--projeto` para cada um (passo 3.6 acima)
   [lido no código de `preparar-wsl.sh`; não medido no Ubuntu].
3. **Python só do usuário.** O passo 6.1 da 1.7.11 supunha o Python para todos os usuários. Há duas formas. Com o Python
   de todos os usuários, use a cópia protegida da ferramenta (`C:\ProgramData\FundacaoIA\ferramentas\<versão>\...`),
   como está lá. Com o Python só do seu usuário (a cópia protegida fica pendente), use o seu Python e a ferramenta da
   skill no seu perfil:

   ```
   & "C:\Users\<usuario>\AppData\Local\Programs\Python\Python312\python.exe" -I -B -S "C:\Users\<usuario>\.claude\skills\fundacao-ia-multiprojetos\assets\host\fundacao_titular.py" preparar-chave-copia --raiz "<raiz>" --guardar-em "C:\Users\<usuario>\Documents\chave-da-copia"
   ```

   **Cuidado com a senha:** nessa forma uma sessão poderia ter alterado a ferramenta e pedir a senha por conta própria.
   Digite a senha só na janela do gpg que abrir logo depois de você mesmo rodar o comando. Se uma janela pedir essa
   senha em outro momento, não digite e avise a sessão da raiz. A correção de fundo é instalar o Python para todos os
   usuários.
4. **O modo sem perguntas do Ubuntu** [leva C]. A 1.7.11 prometeu que as sessões do Ubuntu abririam com esse modo
   disponível, a ligar com Shift+Tab. Não entregou, e esta versão também não entrega: com a proteção do perfil ligada,
   a sessão continua perguntando antes de cada comando que não é só de leitura, e a opção de partida do modo não o
   liga (o Claude Code força o modo normal, com o aviso “Permission mode forced to default”) [medido em bancada, 10 e
   11/11 e 28/11/2026, Claude Code 2.1.302 e 2.1.316, sem login]. O Shift+Tab não foi medido. O porquê e o que fica
   para a 1.7.13 estão em “Decisões abertas”, item 1.

## Se algo der errado

- **O lançador recusa abrir.** Leia a mensagem: ela diz o que mudou e traz o comando pronto. O motivo mais comum é um
  preparo que faltou (passo 2).
- **O canário reprovou ou não mediu.** Nada abre pela jaula nem por ficha sem o aceite de risco dele; o resto segue como
  na 1.7.11. Volte à sessão da raiz.
- **Voltar para a 1.7.11.** Rode o preparo da 1.7.11 na mesma ordem (Windows, depois Ubuntu). O `desfazer` da
  atualização
  devolve o código do kit; o banco não é tocado. Não é preciso refazer a chave da cópia cifrada.

## Limites (registre sempre)

- Com a raiz em `/mnt/<letra>`, o isolamento entre projetos continua lógico (DECISAO-007). O canário desta versão mede,
  mas ainda não foi rodado por você com o seu login: tudo o que está rotulado “medido em bancada” veio de modelo
  roteirizado.
- A gravação na pasta temporária de outro projeto segue aberta enquanto a variável do perfil ficar ligada (não medido).
  A negação da leitura talvez não valha para a pasta temporária de um projeto aberto depois (HOST-5; não medido).
- A recusa de cópia gravável e de root no ensaio é um aviso para a cópia certa rodada no lugar errado: uma cópia que uma
  sessão já alterou não se recusa sozinha. As conferências da base do ensaio são antes e depois de cada sessão: a troca
  feita e desfeita dentro de uma sessão não aparece [leva C].
- Agente e skill postos numa pasta que o inventário pula seguem sem medida (F1 e F5 da 1.7.11.1). O perfil não tem
  hook que leia o que você digita: se o Claude Code carregar essa skill, o `/<nome>` não passa pelo guarda [lido no
  perfil; a carga não foi medida]. Até a medida, nos projetos que abrem sem a ferramenta de subagentes, não digite
  `/<nome>` de skill que você não criou nem `@agent-<nome>` de agente que você não conhece [leva C].
- A leitura conferida diz “SEM INDÍCIO”, não “sem segredo”: um segredo de forma comum (uma senha posta direto no
  código) pode passar pelo detector [leva C, R2-ATUALIZADOR-2].
- Roteamento: nenhuma chamada real foi feita; o ensaio curto tem 4 chamadas e o piloto 18 partidas, que não bastam para
  uma conclusão firme (`capacidades/03-provedores-modelos.md`).

## Fica para a 1.7.13

Itens que a 1.7.12 não fez. Nenhum deles é promessa de data.

- **As perguntas das sessões do Ubuntu** [leva C]: estudar como reduzir as perguntas sem tirar a proteção do perfil
  (regras de permissão para os comandos do serviço da fundação; medir se a regra por prefixo vale com a proteção e com
  argumento variável). Medir o Shift+Tab, o que muda com o seu login, ler e editar fora do projeto pelas ferramentas
  da IA e o `python3 -m fundacao`. Tirar a proteção num projeto só fica anotado, sem promessa: na bancada, a forma
  estudada não resolveu as perguntas.
- A negação da gravação na pasta temporária de outro projeto (precisa de medida com dois projetos, para ver se o
  sandbox cria a pasta antes do lançador), junto com a leitura dela por um projeto aberto antes (HOST-5).
- **O canário:** medir a carga de agente e de skill posta numa pasta que o inventário pula (`.git`, `node_modules`,
  `.venv`, `venv`), a menção `@` e o comando `/` digitados por você e o hook do cabeçalho dessa skill (F1 e F5 da
  1.7.11.1); as sondas novas do desenho (C1 a C5). Gerar fora da base, na configuração do ensaio (casa, 0700), o
  perfil das sessões, o dos conectores, os hooks do perfil, o `mcp.json` e o plugin fictício: na 1.7.12 eles ficam na
  base, conferidos antes e depois de cada sessão. O ensaio ainda lê da base, sem âncora fora dela, as palavras-código
  das cargas (com o `CLAUDE.md` e o `AGENTS.md` do projeto fictício) e o inode de `respostas/`: quem troca a palavra
  antes do `rodar` faz o item `agents_md_exclusao` passar com a exclusão falhando (R2-CANARIO-3, fora de
  `confina_comandos`). O portão do host não compara o SHA-256 do executor de sondas do relatório com o da cópia
  instalada, e a mensagem dele sobre o `sonda.integra` diz "durante as sessões", quando o ensaio confere antes e depois
  de cada uma. Não medidos: se o Claude Code roda os hooks de um plugin dado por `--plugin-dir` e os de um
  `.claude/settings.local.json` da pasta de trabalho (a 1.7.12 recusa os dois antes das sessões), e se ele lê `.claude`
  de uma pasta acima da pasta de trabalho (por exemplo `projects/ensaio-a/data/.claude`); o PATH do seu terminal do
  Ubuntu (CANARIO-2: os comandos desta nota já usam o caminho fixo).
- Outras formas de `echo` que o juiz do canário ainda conta como marcador (`echo  FIM`, `echo -n FIM`, `echo \"FIM`): o
  erro vai para o lado seguro (dá “falhou”, nunca “passou”).
- **O lançador e o perfil:** a opção sua para abrir um projeto completo sem a ferramenta de subagentes (pede o registro
  de projetos no esquema /3) e o `Agent` em `permissions.deny` do perfil sem subagentes (a medir); o tempo real do hook
  `SubagentStart` no `/mnt/e`; se o Claude Code puser `agent_type` no evento da sessão principal, o guarda negaria tudo
  (lado seguro; não medido). Os `.match` com `$` que restam no código de dono root (`wsl/executor_skill.py`,
  `wsl/jaula.py`, `wsl/abrir-codex.py`, `preparo_jaula.py`). Os outros itens herdados do preparo do host que não
  entraram. A escolha do Python do terminal (`_python_do_terminal`), escrita em três scripts, passa a uma só; o `pip
  download` do `plugin_candidato.py baixar` segue com `python3`.
- **A leitura liberada:** a seção `leitura_liberada` da ficha (a lista assinada dos arquivos liberados, com a cópia
  refeita a cada abertura enquanto o original não mudar, e a sonda do canário que prova que o original segue barrado);
  liberar código de pacote com alarme falso da conferência, só quando os bytes forem iguais aos do pacote publicado;
  uma passada a mais do detector para senha posta direto no código (R2-ATUALIZADOR-2); o `--saida` que aceita a pasta
  `outputs/` de outro projeto (R2-ATUALIZADOR-3); o ponto inicial nas partes também no validador do kit; não medido se
  a regra do Claude Code por nome (`*secret*`) vale para arquivo dentro de pasta cujo nome casa; decidir se o relatório
  da leitura conferida nasce por criação exclusiva (hoje um temporário troca o arquivo que já estiver no lugar).
- **A âncora:** agir pelo identificador aberto, sem seguir ligação (quem guardou um identificador antes da proteção
  ainda age na janela entre a conferência e o uso; não medido); conferir o vínculo físico do arquivo e levar a mesma
  gramática ao `core/comando_titular.py` do kit; o `-TrocarChave` tira toda linha com padrão, também uma de outro nome
  (decisão registrada, sem mudança). Provar a recusa da ligação com acesso negado de verdade (só foi provada com caminho
  inválido); recusar a junção já na sondagem, antes de pedir o UAC; um teto de tamanho na leitura da âncora.
- **A cópia, a trava e o antivírus:** um detector de disco removível; o campo `bytes` no registro da última cópia no
  lugar de ler o manifesto anterior, com o destino conferido pela regra do lembrete (R2-COPIA-2) e sem pedido SMB
  (R2-COPIA-4); o relógio que volta para trás na trava velha do Windows (R2-COPIA-3); `imap.tunnel`, `instaweb.httpd`,
  `instaweb.browser` e `sendemail.smtpserver` no `.git/config` (R2-COPIA-5); o nome que o `wevtutil` escreve com
  caractere de controle (COPIA-3); se uma sessão de projeto lê `evidence/atualizacoes/` (COPIA-5); um código próprio
  para a cópia recusada por trava velha (hoje fica como “recusada por uma regra de validação”, e o lembrete não diz
  “trava velha”); o `manutencao situacao` só confere a operação que gravou a trava (a cópia que roda sob a trava de
  outra operação não aparece, e a resposta traz essa ressalva sem dizer ao titular como conferir que nenhuma cópia nem
  atualização roda: falta a `situacao` olhar a cópia, ou um passo que o leigo siga); listar as sobras também na falha;
  `verificar` e `restaurar` com o disco que some; o atualizador mostrar `E_DISCO_SUMIU`; a sobra
  `manutencao.json.destravando-<hex>` se o processo morrer no meio da remoção; aparar as marcas que o Claude Code deixa
  no `.git` dos projetos; o registro forjado que muda a frase do lembrete (R2-HOOKS-2, a medir); no lembrete, uma frase
  para a cópia em andamento recente e outra para a antiga (hoje é uma só) e decidir se as frases seguem dizendo “o
  agente confere”; o `--destino` que é o próprio ponto de montagem do disco (por exemplo `/mnt/d`), não medido. No
  atualizador: os detalhes da parada
  (`antivirus`, `leitura_bloqueada_pelo_antivirus`) ainda trazem o nome do arquivo como veio (a mensagem já sai limpa);
  a leitura das 24 h ainda conta em `leituras[].para` o que achou, mesmo sem parar; uma casa só para o escape do JSON
  (`atualizar_fundacao.py` e `preparo_host.py`); a hora pronta na leitura bloqueada pelo antivírus, o caso 225 com o
  Defender em “bloquear”, o texto real das ações do Defender neste PC, o aceite por caminho no lugar de
  `--antivirus-desde`, o Windows sem `System32\wsl.exe` tratado como no kit, o prazo do caminho de rede na sonda do
  disco, a pasta do meio como ligação na sonda e os avisos da cópia cifrada.
- **A ferramenta de liberação:** o prazo pela estimativa (R5), a vigia do antivírus durante a etapa 06 (R6b), a
  contagem dos pulados no `checar` (B3b), o órfão do `taskkill /T` (R2-LIBERACAO-2), `--antivirus-desde` no futuro, as
  `GIT_CONFIG_*` no ambiente, o disco antes da 09 do `reconferir` e o filtro de nomes também para a pasta das cópias;
  o `TimeoutExpired` e o `OSError` de comando fora das suítes, no laço das etapas; o `aplicar` num grupo de processo
  próprio (`CREATE_NEW_PROCESS_GROUP`, U5); o filtro de nomes da etapa 06 não casa o caminho em nome curto (`PROGRA~1`),
  e a forma real do caminho no evento do Defender não foi medida.
- **O método:** levar a risco Alto ou Médio os textos com comando do titular (METODO-4) e os endurecimentos da seção 8
  da revisão de segurança da rodada 1; o endurecimento das rotas em `adapters/cli.py` (ROTAS-1).
- **Os “a validar” da revisão de segurança** (achado plausível, sem a prova que o confirma; entre parênteses, a prova
  que falta). Rodada 1: CANARIO-2, fechado em parte (o PATH do seu terminal do Ubuntu: se a sessão grava numa pasta
  dele, como `~/.local/bin`; os comandos desta nota já usam o caminho fixo); HOST-3 e HOST-4, fechados em parte (o resto
  é o R2-HOST-1, abaixo, e a escolha do Python do terminal, acima); HOST-5 (a medida com dois projetos no Ubuntu);
  COPIA-3 (o que o `wevtutil` escreve com caractere de controle, num PC de ensaio); COPIA-5 (se uma sessão de projeto
  lê `evidence/atualizacoes/`, pelo canário); METODO-4 (a frase do `--muda-limite` entrou; falta levar a risco maior
  os textos com comando seu). Rodada 2: R2-CANARIO-1 (uma rodada roteirizada no Ubuntu com um servidor plantado no
  `--mcp-config`, para ver se o Claude Code o inicia no modo `-p` e com que confinamento; a 1.7.12 já confere o
  `mcp.json` antes e depois de cada sessão); R2-ANCORA-2 (a etapa de administrador de verdade com a junção no caminho;
  a recusa foi ensaiada sem UAC); R2-HOST-1 (uma sessão gravando pasta com caractere de controle no ext4 e no disco do
  Windows, e o seu terminal desenhando a sequência); R2-ATUALIZADOR-3 (a gravação no Linux e a troca de nome da
  leitura conferida, e a decisão sobre o `--saida` em outro projeto); R2-ATUALIZADOR-4 (uma parada real do antivírus
  com nome que traz caractere de direção; a mensagem já sai limpa); R2-HOOKS-2 (uma sessão de ensaio com o registro da
  cópia forjado); R2-COPIA-3 (o início de processo que o Windows devolve depois de o relógio voltar, num PC de ensaio);
  R2-COPIA-4 (o pedido de rede medido com um servidor de captura local, num PC de ensaio); R2-COPIA-5 (o git de verdade
  com `imap.tunnel`, `instaweb.httpd` e `sendemail.smtpserver` e um programa inócuo); R2-LIBERACAO-2 (um processo
  órfão cujo pai é um processo novo, e o `taskkill /T` nele, num PC de ensaio).
- O filtro de saída longa de comandos, que depende de medir antes o gasto das sessões (`scripts/medir_gasto.py`).
- Ensaio do atualizador em paralelo e mais aceleração dos testes do kit; o parâmetro explícito do canal `podar.fora`.
- A caixa das skills com scripts (S4) e a operação `rodar` do porteiro; um UAC só para a âncora, a ferramenta e a chave
  da cópia; o terminal próprio do porteiro para a forma com senha (F11).
- Ampliar a lista de subcomandos de alias do git.
- O uso diário do roteador (R7), se você quiser; estabilizar o `LimpezaNoLinux` (depois de medir no Ubuntu); o passo 2
  do
  A06. Assinar pelo Ubuntu (H14) e deixar os dados baixáveis fora das cópias (CP1) esperam a sua resposta.
