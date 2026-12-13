# Fluxo C — Verificar, manter, atualizar, recuperar e retomar

Operações sobre uma fundação existente. Origem: Apêndice C (prompts C1–C7)
[Livro p194–198] e Módulos 09–10 [Livro p159–181]. Antes de qualquer operação:
leia RETOMADA, inventário, matriz e o estado efetivo (`python -m fundacao status`
ou equivalente). Registre evidências em `evidence/<operação>/<run_id>/`. Se o `status`
recusar por falta de banco de estado, **não** rode `init` (criaria uma fundação vazia por
cima da perda): vá ao C9.

Na fundação **em uso**: acesse dados só pelos serviços da fundação, com a identidade
declarada pelo usuário; não liste recursivamente `projects/` (nomes de arquivos de outros
projetos também são dados). Provas negativas extensas (outras identidades, sondagens,
identidade não registrada) rodam numa **cópia restaurada** (C9), não na fundação viva —
lá elas gravam negativas reais na trilha e usam identidades que o usuário não declarou.

## Sumário
C1 validar entrega · C2 diagnosticar falha · C3 corrigir dentro de limite · C4
retomar em outra sessão/provedor · C5 criar outro projeto · C6 atualizar componente
· C7 promover para GOLD · C8 habilitar/desabilitar/substituir · C9 backup,
restauração e retomada · C10 auditoria operacional · C11 avaliação final da matriz
· Projetos no Ubuntu (1.7.10): porteiro, aberturas e trava do banco

---

## C1 — Validar uma entrega declarada concluída [Livro p194]
Inspecione estado, inventário, registros e arquivos produzidos; diferencie
instrução, configuração, implementação e funcionamento observado; confira se cada
evidência corresponde à versão entregue. Monte a matriz requisito → evidência →
resultado → pendência e execute verificações proporcionais ao risco, incluindo
**um cenário válido e uma negativa** (acesso, isolamento ou desativação). Não altere
o componente durante a validação; registre os defeitos. Texto da IA não é prova.
Saída: `validacao/` com matriz, procedimentos e resultados (passou · falhou · não verificável).

## C2 — Diagnosticar uma falha [Livro p195]
Entradas: projeto, `task_id`, `run_id`, esperado × observado, horário. Construa
reprodução mínima com dados fictícios; localize a etapa que diverge (entrada,
autorização, planejamento, ferramenta, armazenamento, recuperação, apresentação);
formule hipóteses e busque a evidência que refuta cada uma; diferencie causa
demonstrada, hipótese plausível e informação ausente. Confirme se o componente
estava ativo e se o contexto autenticado era do projeto. Não aplique correção aqui.
Saída: reprodução, sequência relevante, hipótese sustentada, mudança mínima proposta.

## C3 — Corrigir dentro de um limite definido [Livro p195]
Confirme que o defeito existe na versão atual; registre ponto recuperável; aplique
a menor alteração que resolve a causa demonstrada; preserve contratos de outros
projetos, dados, histórico e aprovações; **não** atualize dependências sem relação,
não desative controles, não remova testes. Repita a reprodução, um comportamento
vizinho e a negativa de isolamento/permissão. Ampliação de escopo = preparar para
revisão e seguir o independente. Saída: diff, resultados, procedimento de reversão.

## C4 — Retomar em outra sessão ou provedor [Livro p196]
Não presuma acesso a conversas ou memória interna de outro aplicativo. Confira
registro persistente, artefatos, versões, pendências, aprovações vigentes e hashes
antes de confiar em resumos. Produza primeiro um **entendimento verificável**
(objetivo, último resultado confirmado, trabalho restante, próximo passo
autorizado); recupere uma decisão aprovada e sua origem; confronte uma tentativa
fictícia de acesso a outro projeto. Antes de repetir ação com efeito, consulte o
estado dela e preserve os identificadores de deduplicação. Grave novo `run_id` e
`provider_id`. Transferência manual entre interfaces = "transferência manual
assistida", não integração [Livro p73, p181].

## C5 — Criar outro projeto pela base comum [Livro p196–197, A36 p179]
Receba finalidade, entregas, responsáveis, recursos e restrições; confira que o
identificador e o destino estão livres; gere pelo modelo com configuração própria,
fontes vazias e referências aos componentes comuns escolhidos; registre versão do
modelo; **não copie** documentos, memórias, credenciais ou históricos de outros
projetos; integrações sem acesso/custo autorizado ficam desativadas. Prove: leitura
permitida no novo projeto, negativa contra recurso privado de outro, componente
desativado sem execução, projeto visível na seleção. Kit: `python -m fundacao projeto criar ...`.

## C6 — Atualizar um componente compartilhado [Livro A33 p167–169, p197; 3.0 R13.4–R13.5]
Seis etapas: **preparar** (versão atual, motivo, arquivos e consumidores, estado
recuperável) → **ler** notas oficiais/migração datadas → **isolar** (cópia/ambiente
de teste; uma mudança por vez, nunca "atualizar tudo") → **comparar** (contratos de
entrada/saída, estado persistido, segurança, operação; mesma amostra dos projetos;
para modelos, qualidade de domínio) → **decidir** (aprovada · reprovada ·
insuficientemente verificada; adiar é opção registrada) → **promover ou retornar**.
Mudança de banco: defina compatibilidade de leitura e retorno antes de escrever dados
novos (`PRAGMA user_version` + scripts numerados; *expand/contract*); reverter código
não reverte dados. Versão declarada ≠ versão carregada pelo host: recarregue e confira.
Fixe versões de CLIs, SDKs e modelos no perfil "dados reais".
Kit, em um comando [Decisão; 1.5.0]: `python <skill>/scripts/atualizar_fundacao.py checar --raiz <raiz>`
(só lê, sem executar nada da raiz: versões, o que muda, alteração local pelo hash registrado na instalação,
executável desconhecido, identidade, cadeia) e
`aplicar --raiz <raiz> --backups <outro disco>`: backup ANTES verificado → ensaio do kit novo numa cópia
restaurada (`init`, cadeia, suíte; falha que já existia não bloqueia, regressão bloqueia sem tocar a raiz)
→ promoção → instruções da raiz (`AGENTS.md` e `CLAUDE.md` regenerados, com os anteriores guardados em
`registry/kit_backup/instrucoes-<data>/`; `AGENTS.md` escrito à mão não é tocado e o resumo traz o comando com
`--adotar`) → backup DEPOIS (que as leva) → registro em `evidence/atualizacoes/`; `desfazer --registro <arq>`
devolve o código, e as instruções não editadas depois, se o `user_version` do banco não mudou e o registro confere
com a âncora. Kit igual, skill nova [Decisão; defeito anotado na liberação da 1.7.6]: o `aplicar` confere o texto
que `instrucoes_raiz.py gerar` produziria e, se for outro, regenera só as instruções da raiz, pelas mesmas regras
(anteriores guardados, registro com o hash antes e depois, `desfazer` aceito); sem diferença, não escreve nada.

**Na 1.7.10.1** (skill nova, kit 1.7.10 igual): o `aplicar` só regenera as instruções da raiz; o que muda é o preparo
do Ubuntu e a ferramenta do titular, com o aceite de risco do canário ([correção 1.7.10.1](atualizacao-1.7.10.1.md)).

**Na 1.7.10.2** (skill nova, kit 1.7.10 igual): o `aplicar` também só regenera as instruções da raiz. O hook
`guarda_ferramentas.py` muda: depois da liberação, o titular roda o `preparar-maquina.ps1` e o `preparar-wsl.sh` com
todos os projetos, porque o lançador de cada um confere os hooks da raiz ([correção 1.7.10.2](atualizacao-1.7.10.2.md)).

**Na 1.7.11** (skill nova, kit novo: `canario.py` e o banco ganharam arquivos, então o `kit_sha256` e a versão do kit
mudam) [Decisão; 1.7.11]:
- o `aplicar` decide a cifra pela chave pública da cópia na âncora protegida (capacidade 11, "Cópia cifrada"): com ela
  instalada e protegida, as cópias ANTES e DEPOIS saem cifradas e o ensaio restaura de um preparo local em claro no
  disco interno, apagado no fim; com a chave instalada e não protegida, o `checar` recusa; `--sem-cifra "<motivo>"`
  mantém as cópias em claro. Sem a chave instalada, tudo como na 1.7.10. O pico de espaço no disco interno chega a
  cerca de três cópias (o desenho estima 30 GB para 10 GB de fundação, não medido): confira o espaço livre antes, e o
  `backup criar` recusa com pouco espaço;
- depois do `aplicar`, os passos do titular crescem: reinstalar a cópia protegida da ferramenta dele pelo preparo da
  máquina (ela passa a incluir o `canario.py`; a da 1.7.10.x roda o código antigo); rodar o canário novo no Ubuntu (o
  relatório antigo que se dizia aprovado deixa de aprovar; o reprovado segue valendo sob o aceite de risco); refazer o
  preparo de cada projeto (perfis antigos falham a conferência até lá: o lançador agora também pede o executor das
  skills, a lista de agentes e a de ferramentas MCP); criar a chave da cópia cifrada (`preparar-chave-copia`, com UAC
  próprio) e guardar a senha fora do computador; e, para o Criador, assinar a ficha nova (MCP do escritório com todas as
  ferramentas, navegador, Codex, domínios) e dizer o plano do ChatGPT (`r55.plano`), que a resposta de 08/11/2026 não
  trouxe;
- o que não é do `aplicar`: a jaula, o navegador e o Codex só abrem com a ficha assinada, o canário da jaula aprovado
  e o preparo do titular (`references/seguranca-isolamento.md` §8.7); a regra de código enxuto, desligada por padrão,
  só liga pelo campo `regras_codigo` do `projeto.json` (`references/codigo-enxuto.md`).

**Na 1.7.11.1** (skill nova, kit 1.7.11 igual): o `aplicar` só regenera as instruções da raiz. Muda o preparo do
Ubuntu: o projeto cujo inventário das instruções aninhadas fica parcial (a `.git` do próprio projeto, `node_modules`,
ligação ou teto) sai sem a ferramenta `Agent`, e o lançador abre com aviso em vez de recusar. Depois da liberação, o
titular roda o `preparar-wsl.sh` só para os projetos que o lançador recusava por isso
([correção 1.7.11.1](atualizacao-1.7.11.1.md)). Na 1.7.12 o preparo passa a ler a `.git` do próprio projeto, e ela
deixa de causar isso, salvo pelos tetos da varredura: a `.git` lida conta nos 100.000 itens
(`scripts/instrucoes_aninhadas.py:97`, `:155-158`; veja "Inventário das skills e dos agentes aninhados", em "Projetos no
Ubuntu").

**Na 1.7.12.1** (skill nova, kit 1.7.12 igual): o `aplicar` só regenera as instruções da raiz. Muda um teste da skill,
que passa a se pular onde não existe `entrega/auditoria/`, e a CI pública ganha o prazo de 120 minutos por tarefa; a
do Windows ganha também um contorno para a pasta temporária com nome curto 8.3. A incoerência do kit que a CI revelou
(avisos da cópia quando o destino vem por um apelido do caminho) fica para a próxima versão do kit. O titular não refaz
nada se os preparos e o canário da 1.7.12 já foram feitos ([correção 1.7.12.1](atualizacao-1.7.12.1.md)).

**Na 1.7.13** (skill nova, kit 1.7.12 igual): o `aplicar` só regenera as instruções da raiz. Mudam o preparo do host e
o perfil de projeto do Ubuntu: um hook novo (`modo_sem_perguntas.py`) dispensa, com o modo sem perguntas ligado pelo
titular, a pergunta dos comandos simples do Bash que leem fora da pasta do projeto; e o inventário das instruções
aninhadas passa a conferir por dentro `node_modules`, `.venv`, `venv` e a `.git` de subpasta, em vez de pulá-las, o
que devolve a ferramenta `Agent` ao projeto com ambiente Python ou Node na pasta. Depois da liberação, o titular roda
o preparo do Windows (que copia o hook novo para a raiz) e o `preparar-wsl.sh` de todos os projetos, com
`--registrar-aninhadas`; o canário não se repete ([atualização 1.7.13](atualizacao-1.7.13.md)).

**Na 1.7.12, o `checar` e o `aplicar` mostram o tempo e vigiam o antivírus** [Decisão; 1.7.12; código em
`scripts/atualizar_fundacao.py`, `scripts/vigia_antivirus.py` e `scripts/bloqueio_antivirus.py`; o que fazer com o
antivírus está em C9, "Cópia e antivírus"]:
- `estimar --raiz R` só conta os arquivos que a cópia levaria e mostra a estimativa, sem abrir o banco e sem
  identidade; conta sem prazo e devolve `completa: true` e `contagem_s`. O `checar` traz a mesma estimativa só quando a
  contagem cabe em 15 s; se passar, vem `completa: false` e `arquivos: null` ("não medido", com a ordem de rodar o
  `estimar`), nunca um número inventado e nunca zero. O total (`total_com_suites_s`) vem da etapa 06 de 10/11/2026
  (23.876 s para 376.302 arquivos) e é provisório: a proteção em tempo real pode ter estado desligada. Para a raiz
  viva, use o `estimar`: a contagem dela foi extrapolada de uma pasta menor (105 a 350 s) e não foi medida na raiz;
- `--pedido-de-parada ARQ` (arquivo fora da raiz e que ainda não existe; dentro da raiz ou já existente, o `aplicar`
  recusa sem alterar nada): se o arquivo aparecer, o `aplicar` para na próxima fronteira antes da promoção, com a raiz
  intacta; depois da promoção, o pedido é anotado e ignorado, porque parar ali deixaria a raiz sem a cópia DEPOIS;
- no início, o `aplicar` lê o antivírus do Windows desde `--antivirus-desde` (hora com fuso, por exemplo
  `2026-11-10T09:00:00-03:00` ou `2026-11-10T12:00:00Z`; sem fuso é recusada, código 2; padrão: as últimas 24 h).
  Detecção na raiz ou nas cópias sem restauração posterior, exclusão de pasta retirada que as cobre ou permissão de
  ameaça mudada recusam começar, sem alterar nada; `--aceitar-antivirus "<motivo>"` segue mesmo assim, por decisão do
  titular, com o motivo no registro. A hora pedida que encurta a janela de 24 h não faz o papel do aceite: se, nas 24 h,
  há detecção cujo arquivo pode continuar na pasta, o `aplicar` exige o `--aceitar-antivirus`; o registro guarda a hora
  pedida e a janela padrão (`antivirus.desde_pedido`) e o resumo traz "Atenção: o antivírus foi lido desde <hora>
  (pedido), não nas últimas 24 h" (`scripts/atualizar_fundacao.py:612-655` e `:1921-1924`). Entre as etapas, o mesmo
  achado para antes da promoção; depois dela, só avisa. Com mais de 2.000 eventos na janela, a leitura é "medida em
  parte". Fora do Windows, e no Windows quando a leitura falha ou passa do prazo, o resultado é "não medido" (nunca
  "nenhum evento") e o `aplicar` segue;
- etapas novas na saída: `prazo` (o subprocesso passou do prazo, e ele e os filhos foram encerrados), `antivirus`,
  `pedido de parada` e, no `checar`, `banco` com `o_que_fazer` (marcador do banco do outro lado);
- leitura bloqueada pelo antivírus na cópia, na conferência ou na restauração do ensaio: para na primeira tentativa,
  com o caminho (até três na mensagem). Ler de novo o arquivo bloqueado faz o antivírus agir outra vez. Antes da
  promoção, a primeira opção é seguir sem o arquivo e repetir com `--antivirus-desde`. Se a raiz já foi promovida (a
  cópia DEPOIS parou), não se roda o `aplicar` outra vez: faz-se uma cópia nova da raiz, numa pasta nova, com o
  `backup criar` do kit (`scripts/atualizar_fundacao.py:1068-1092`). Só a falha de promoção da cópia tenta de novo
  (abaixo);
- skill nova e kit novo (a cópia de segurança ganhou módulos e a regra do `.git` ficou mais estrita): o `kit_sha256` e a
  versão do kit mudam, como na 1.7.11, e a atualização do kit segue o `aplicar` de sempre. Os passos do titular depois
  dela (preparo do Windows, preparo do Ubuntu, canário pela cópia protegida) estão em
  [atualização para a 1.7.12](atualizacao-1.7.12.md).

**Na 1.7.10, o `aplicar` faz também** [Decisão; 1.7.10] (compatibilidade, o que muda e o que o `desfazer` não volta:
[atualização para a 1.7.10](atualizacao-1.7.10.md)):
- recusa com o WSL ligado, no começo e antes da restauração do ensaio, sem alterar nada, porque o banco não abre pelos
  dois lados. Fechar o Ubuntu é do titular: ele fecha as sessões do Ubuntu e, no PowerShell, roda
  `wsl --terminate <distribuição>`. O executor nunca roda `wsl --shutdown` nem `--terminate`: com o Ubuntu ligado, ele
  para e pede. Com o marcador do Ubuntu em
  `state/banco.trava`, o `checar`, o `aplicar` e o `desfazer` param na etapa `banco` ("Trava do banco", abaixo);
- grava a trava de manutenção `state/manutencao.json` do começo ao fim, também na falha, e o lançador do Ubuntu não
  abre sessão com ela; trava que já existe recusa: rode `python -m fundacao --raiz <R> manutencao situacao` (desde a
  1.7.12; seção "Trava de manutenção que ficou", abaixo);
- monta o ensaio numa pasta nova dentro de `--pasta-ensaio` (padrão: a de `--backups`, no disco das cópias; dentro da
  raiz, recusa); mostra no começo a estimativa de tempo, e `--prazo` (segundos por subprocesso longo, no mínimo 60) tem
  padrão derivado dela; conta o que sobra da limpeza do ensaio; tenta de novo, uma vez, a cópia ANTES que falha na
  promoção (só a falha de promoção: `E_PROMOCAO` ou WinError 5; `E_ARQUIVO` sem isso e leitura bloqueada pelo antivírus
  não repetem, desde a 1.7.12);
- depois da promoção e antes da cópia DEPOIS, acrescenta `em-uso` e `.claude/projetos` à lista `incluir` de
  `registry/backup_policy.json` (o `desfazer` não a volta: capacidade 11).

**Trava de manutenção que ficou** [Decisão; 1.7.12; código em `assets/fundacao-kit/fundacao/cli_manutencao.py` e
`core/trava_velha.py`; o que não foi medido está no fim]:
- **Quando usar.** Uma cópia de segurança ou uma atualização parou no meio (o disco caiu, faltou energia, a janela foi
  fechada) e a trava `state/manutencao.json` ficou. O lançador do Ubuntu diz "espere terminar", o `aplicar` para na
  etapa `trava` ou o `backup situacao` avisa (`W_TRAVA_DE_MANUTENCAO`); as três mensagens apontam este comando
  (`assets/host/preparo_host.py:4267-4275`, `scripts/atualizar_fundacao.py:714-750`, `core/manutencao.py:249-264`). Na
  parada do `aplicar` o comando vem em dois passos, um de cada vez: primeiro o `cd` na pasta do kit da skill (o kit da
  raiz pode ser anterior à 1.7.12 e não ter o comando); se o `cd` der erro, o titular para. Se o comando do lançador
  (o da mensagem do Ubuntu, rodado na pasta da fundação) responder `invalid choice: 'manutencao'`, a mensagem manda
  fechar o Ubuntu (`wsl --shutdown`) e rodar a atualização de novo no Windows: ela para sem mudar nada e mostra o
  comando certo (`assets/host/preparo_host.py:4267-4275`). O comando do `aplicar` roda o kit da skill, que tem o
  comando.
- **O que fazer.** No PowerShell do Windows, na pasta da fundação: `python -m fundacao --raiz <R> manutencao situacao`.
  Ele só lê, sem abrir o banco e sem pedir identidade (`cli_manutencao.py:61-63`), e responde uma de quatro coisas:
  - "não há trava": nada a fazer;
  - **viva**: o processo da trava ainda existe (ou o início dele não se lê). Não tire: espere terminar ou feche a
    operação; a trava sai sozinha no fim;
  - **velha**: o processo não existe mais, o número dele foi reaproveitado por outro programa, ou o computador
    reiniciou depois dela (mesmo computador). A resposta traz "Trava velha, pode tirar se nenhuma cópia nem
    atualização estiver rodando agora (só a operação que gravou a trava foi conferida)" e o comando pronto:
    `python -m fundacao --raiz <R> manutencao destravar --confirmar` (`cli_manutencao.py:29-30`, `:45-47`). Uma
    cópia que roda sob a trava viva de outra operação não aparece nessa conferência. No Windows, "velha" pelo número do
    processo só vale com o WSL medido e nenhuma distribuição ligada: a trava pode ser de um processo do Ubuntu;
  - **não dá para saber**: trava de outro computador, ilegível, fora da forma de sempre ou com data no futuro; Ubuntu
    ligado ou WSL não medido; processo cuja existência não se conseguiu medir; e, fora do Windows, processo que existe
    e cuja linha de comando cita a fundação (ou não se lê). Não tire. A resposta diz o motivo e sempre manda conferir
    à mão o pid e o host dela, resolver e rodar o `situacao` de novo (`cli_manutencao.py:48-50`); com o Ubuntu ligado
    ou o WSL sem medida, o motivo manda também fechá-lo (`wsl --shutdown`) e repetir (`core/trava_velha.py:272-277`).
- **O que esperar.** `destravar` sem `--confirmar` só mostra. Com `--confirmar`, tira só a trava velha e só a mesma que
  acabou de ler (troca de nome atômica, releitura e devolução sem sobrescrever: `core/trava_velha.py:309-338`); viva ou
  que não dá para saber é recusada (código 2, "nada foi tirado"). Não há opção de forçar. Dentro do Ubuntu, havendo
  trava, o `situacao` sempre diz "não dá para saber" e só mostra: tire pelo Windows (`core/trava_velha.py:230-232`;
  sem trava, diz que não há).
- **A cópia não começa sob trava velha.** O `backup criar` com trava velha recusa antes de copiar
  (`core/manutencao.py:118-145`), porque quem a tirasse no meio deixaria a cópia sem trava, e o lançador do Ubuntu
  voltaria a abrir sessões com a cópia lendo a raiz: tire a trava velha e repita a cópia. Sob trava viva (a de um
  `aplicar` em andamento) ou que não dá para saber, a cópia segue sem trocá-la e avisa. A recusa fica no registro da
  tentativa como "recusada por uma regra de validação" (`E_VALIDATION`); o lembrete do início de sessão ainda não diz
  "trava velha" (fica para a 1.7.13).
- **Se falhar.** "a trava mudou entre a leitura e a remoção": outra operação começou; rode o `situacao` de novo. Se a
  resposta falar de um arquivo `manutencao.json.destravando-...`: com "renomeie ... de volta", faça isso antes de
  qualquer coisa; com "apague só <arquivo>", a trava voltou ao lugar e o provisório é o mesmo arquivo com dois nomes:
  apague só esse; com "as duas ficaram", outra trava surgiu no lugar: confira antes de qualquer coisa. Em qualquer dos
  três, avise o coordenador. Se a resposta disser "o comando pronto ficou de fora", o nome da pasta da fundação tem
  caractere que o PowerShell ou o bash interpretaria ($, crase, aspas duplas, ! ou barra invertida dobrada ou no fim) ou
  invisível ou de controle: escreva o comando à mão, com o caminho entre aspas (`core/comando_titular.py:citar_raiz`).
  Depois de tirar a trava de uma cópia que morreu, confira as sobras dela (pasta oculta `.<rótulo>.preparo-...` no disco
  das cópias; "Quando o disco cai no meio da cópia", em C9) antes de repetir.
- **Não medido:** o Fast Startup (o contador de partida do Windows pode não zerar; então vale o número do processo); o
  `OpenProcess` num processo protegido de outro usuário (acesso negado conta como "viva", o lado seguro); o início de
  processo que o Windows devolve depois de um passo do relógio para trás; o `situacao` com uma cópia real morta pelo
  disco (os testes usam dublês e processos de ensaio). Sem o WSL instalado, o Windows não mede o Ubuntu: o número do
  processo morto fica "não dá para saber", e só a partida do sistema declara a trava velha. O `wsl -l` só enxerga as
  distribuições do usuário que o roda.

**Depois do `aplicar`, os passos do titular** (o atualizador não copia hooks nem mexe no host;
`references/fluxo-a-implantar.md` §Host): numa fundação vinda da 1.7.9, primeiro o registro da origem de cada projeto
vindo de outra pasta (passo 2 do §Host: o `registry/projetos-host.json` é novo, e o preparo do Ubuntu tira dele as
origens; [atualização para a 1.7.10](atualizacao-1.7.10.md), Ordem, passo 3); no Windows, o preparo da máquina, com o
UAC (`assets/host/windows/preparar-maquina.ps1`, passo 4 do §Host), que copia os hooks novos para
`<raiz>/.claude/hooks/`, refaz o perfil do Windows e, com um Python instalado para todos os usuários, grava a cópia
protegida da ferramenta do titular da versão nova; no Ubuntu, o `assets/host/wsl/preparar-wsl.sh` com cada projeto,
que confere os hooks e o kit da raiz contra os da skill e refaz a área do titular, o lançador e a cópia protegida do
Ubuntu; por fim, o canário, com o perfil novo (o item C do checklist de cada projeto volta a pendente). Até lá, o
lançador de cada projeto recusa abrir: os hooks e o kit da raiz mudaram desde o preparo.

Catraca [Decisão; 1.7.0]: no ensaio, teste que passava e some ou passa a ser pulado também é regressão, salvo
retirada declarada pelo kit novo em `tests/testes_retirados.json` (ID → versão e motivo); o arquivo de código que
o kit anterior instalou e o novo não tem mais (órfão) sai da raiz guardado no backup da promoção e volta no
`desfazer`. O `registry/kit_install.json` e os registros em `evidence/atualizacoes/` são dados (graváveis por shell)
[revisão de segurança da 1.7.0]: caminho que o instalador nunca grava (com `..`, absoluto ou com barra invertida) não
vira órfão e faz o `checar` recusar; caminho que passa por ligação ou junção dentro da raiz (ex.: `tests/elo` →
`.claude`) também recusa (instalação: código 4); o `desfazer` só aceita o registro da própria raiz, com cópias em
`registry/kit_backup/`, caminhos sem ligação no meio e instruções só em `AGENTS.md` e `CLAUDE.md`, e confere tudo
antes de alterar qualquer arquivo.
Nada da raiz roda antes de conferido [Decisão; auditoria Codex Security da 1.7.6, #8]: o `checar` não importa o
pacote da raiz; a cadeia de eventos é recalculada pelo kit da skill, com o banco aberto somente leitura, e vale
`cadeia_integra` (o `eventos verificar` sai com código 0 mesmo com a cadeia quebrada). Executável nas áreas de
código (`fundacao/`, `templates/`, `tests/`: `.py`, `.pyc` fora do `__pycache__`, `.pyd`, `.so`) que nem o kit novo
nem o registro da instalação conhecem, ou com outro hash, e ligação nelas fazem o `checar` recusar
(`executaveis_a_mais`) — inclusive teste local em `tests/` que o kit não instalou: retire-o ou mova-o para fora
dessas pastas. O código ANTES (backup ANTES e restauração do ensaio) roda de uma cópia conferida por hash; `init`,
cadeia e backup DEPOIS, do kit da skill; sempre com `python -I`. As duas suítes do ensaio rodam de cópias conferidas,
com os módulos enumerados da lista, nunca da árvore viva; de `registry/` levam a configuração, não as cópias do código
que a promoção guarda em `registry/kit_backup/` [revisão de segurança da 1.7.7, R177-ATU-01]. O `__pycache__` não é
conferido nem recusa (o Python o refaz da fonte), mas `.pyc` plantado ali rodaria no lugar da fonte: o `checar` o
lista em `bytecode_a_apagar` e a promoção o apaga das áreas de código, sem seguir ligação; `__pycache__` que é
ligação recusa [mudança de critério; R177-ATU-02]. Com o kit igual, o `aplicar` não o apaga: apagar o `__pycache__`
é sempre seguro. O primeiro nível da raiz também é conferido [mudança de critério; segunda passada, R177B-B-06]: o
uso normal (`python -m fundacao` com a raiz como pasta atual) a põe no caminho de importação, à frente da biblioteca
padrão, e um `argparse.py` ali rodaria no lugar do módulo. Módulo (`.py`, `.pyw`, `.pyc`, `.pyd`, `.so`), `.pth` e
pacote (pasta com `__init__` executável) do primeiro nível que nem o kit novo nem o registro conhecem fazem o `checar`
recusar (`executaveis_a_mais`): tire-os da raiz ou ponha-os numa subpasta que não seja pacote; ligação com esses nomes
ou com o de `__pycache__` também recusa, e o `__pycache__` do primeiro nível sai na promoção, como o das áreas de
código. A pasta `mcp/` (o nome de primeiro nível que o kit importa de fora da biblioteca padrão, comparado sem caixa)
entra mesmo sem `__init__` [terceira passada, R177C-B-03]: sem o SDK do MCP instalado, o Python a monta como pacote de
namespace, e o servidor MCP do kit rodaria o que ela tiver; executável dela e ligação com esse nome ou dentro dela
recusam, e o próprio servidor trata esse namespace como SDK ausente. As demais pastas sem `__init__` continuam fora do
inventário. O que for plantado na raiz depois do `checar` ele não vê: rode sem outra sessão gravando nela. Limite: o
hash registrado vem do `registry/kit_install.json`, que a mesma conta grava; quem troca código e registro juntos passa
por versão anterior (`references/seguranca-isolamento.md` §6).
Plano do `desfazer` autenticado [Decisão; auditoria Codex Security da 1.7.6, #10]: o `aplicar` anota o SHA-256 de
cada registro que o `desfazer` pode usar (atualização promovida, mesmo com falha depois) em
`registry/atualizacoes.jsonl`, fora de `evidence/`. Vale também para a promoção que o instalador interrompeu depois de
gravar (saída sem `nada_escrito`, como o código 3 com o registro da instalação não gravado — ligação no lugar dele, ou
histórico ilegível ou trocado, que o instalador não lê como histórico nem refaz): o `aplicar` apaga o
`__pycache__`, grava o registro com a promoção marcada como interrompida e o ancora antes de parar, com o comando
pronto em `para_voltar`; com `nada_escrito`, para sem tocar a raiz; sem saída legível do instalador, não há plano, e a
volta é a cópia ANTES (C9) [terceira passada, R177C-B-04]. A promoção que falhou e o próprio instalador desfez (código
5, `desfeito`, composição `nao_alterada`; no Windows, por exemplo, arquivo preso pelo antivírus) conta como
`nada_escrito`: o código da raiz é o de antes, o `aplicar` para sem âncora e sem tocar a raiz e diz isso; resolva o
que está em `erros` e repita [quarta passada, R177D-5]. Registro alterado depois, forjado ou de versão anterior do
atualizador não confere, e a volta é a cópia ANTES (C9); a âncora fica em `registry/`, com o mesmo limite acima.
Substituídos, copiados e órfãos retirados só podem estar
nas áreas de código — nunca `state/`, `projects/`, os dados de `registry/` nem `evidence/`. O `desfazer` acrescenta a
volta ao `registry/kit_install.json`, e o `checar` seguinte vê de novo a versão anterior a atualizar, não "alterado
localmente" [achado na validação da 1.7.7]. Ele só devolve se o código ainda é o que a atualização deixou
(`sha256_novo`): repetido, ou depois de outra atualização, recusa sem alterar nada.
Gravação sem seguir ligação [Decisão; revisão de segurança da 1.7.7, R177-ATU-03]: o atualizador e o
`instrucoes_raiz.py` gravam por temporário de nome imprevisível, criado com exclusividade e posto no lugar com
`os.replace`; registro novo com exclusividade; âncora acrescentada sem seguir ligação nem vínculo físico. Ligação no
caminho ou vínculo físico em `registry/kit_backup`, `registry/kit_install.json`, `registry/atualizacoes.jsonl` ou
`evidence/atualizacoes` faz o `checar` e o `desfazer` recusarem, e o `aplicar` confere de novo logo antes da promoção:
o que apareceu durante o ensaio para na etapa `promocao`, sem tocar a raiz; o `instalar_kit.py` grava o
`registry/kit_install.json` pelo mesmo padrão [segunda passada, R177B-B-05]. `AGENTS.md` ou `CLAUDE.md` que é ligação
não é lido nem gravado (o resumo avisa). O inventário do host roda depois do registro e da âncora, com 120 s: travar
ou falhar aparece no resumo como "inventário do host não conferido", e a atualização registrada fica [R177-VAL-04].
Etapa deixada em `running` pelo kit anterior é refeita
quando a posse vence (o recibo antigo não basta): reconcilie efeitos externos antes de retomar.
Passo a passo: `python <skill>/scripts/instalar_kit.py --destino <raiz>` monta o plano antes de
escrever. Com conflito (código alterado localmente), **nada é escrito**: a saída traz o plano
(`conflitos_preservados`, `atualizacao_incompleta: true`, `kit_version: null`) e o código 3.
Depois da decisão: `--atualizar` substitui os arquivos de código diferentes e guarda a versão
anterior em `registry/kit_backup/<data>-<sufixo>/` (retorno = copiar de volta; código 5 com
`desfeito: false` = o retorno também falhou) e retira os órfãos, guardando-os ali também (sem `--atualizar`,
órfão também dá código 3, com nada escrito); `--manter-conflitos`
aceita, por decisão explícita, um estado **misto** (copia o que falta, preserva os conflitos,
anota `composicao: "mista"` em `registry/kit_install.json` e sai com código 3). A configuração
local (`registry/`: rotas, componentes) nunca é sobrescrita, nem com `--atualizar`. Ligação ou
junção que leve para fora do destino recusa a instalação inteira (código 4). A versão só é
declarada quando a composição foi conferida arquivo a arquivo (`composicao: "verificada"`,
código 0). Depois de atualizar, rode `python -m fundacao init` na raiz (idempotente): migra o
banco, exporta decisões protegidas pendentes, cria a identidade do registro de retiradas se
faltar, repara derivados de memórias já retiradas e preenche as retiradas e revogações que
estão no banco e faltam no registro; sem isso, o `backup criar` recusa. Faça então um backup
novo — cópias anteriores à 1.3.0 não têm a identidade anotada (ver C9). Componente habilitado
cujo código mudou na atualização é recusado no despacho até ser habilitado de novo (C8).

## C7 — Promover conhecimento para GOLD ou base comum [Livro p198, A13 p77–78]
Separe fato, decisão, hipótese e preferência; confira nas fontes; preserve exceções;
marque conflitos sem escolher silenciosamente; remova detalhes do caso (inclusive em
nomes de arquivos e metadados); calcule o hash da proposta e apresente as diferenças
à autoridade competente. Sem aprovação aplicável ao conteúdo, finalidade e escopo
exatos: entregue a proposta revisável e mantenha pendente. Com aprovação: publique
**novo** registro, preserve o original restrito, teste leitura pelo público aprovado,
negativa ao conteúdo privado e retirada dos derivados. Ver `capacidades/05-gold.md`, `capacidades/04-memoria.md`.

## C8 — Habilitar, desabilitar e substituir [Livro A34 p170–173]
Separe instalado · habilitado · saudável · autorizado. Desativação completa: (1)
bloqueie novas tarefas no registro; (2) trate execuções em andamento por política
explícita (terminar, cancelar ou *drain*); (3) verifique **todos** os caminhos —
conversa, código, hooks, filas, tentativas, agendadores, MCP e plugins; (4) avalie
credencial exclusiva × compartilhada antes de revogar. Substituição preserva o
contrato percebido pelos consumidores; normalize o equivalente e declare o que não é;
*fallback* nunca envia dados a destino não autorizado; reavalie caches e índices
dependentes (vetores de modelos diferentes não são intercambiáveis). Prove ausência
de novos efeitos com evento controlado. Kit: `python -m fundacao componente desabilitar --id <id>`
(a desativação vai para o registro protegido: restaurar uma cópia anterior a reaplica).
**Componente lido pelo host** (`entrypoint: "host-skill:<caminho do SKILL.md>"`, ex.: skill de
projeto do Claude Code): o kit não o executa, e desabilitar no registro **não** o desliga no
host, que lê a pasta. A retirada tem dois passos: (1) `componente desabilitar` no registro — o
comando avisa (`W_SKILL_DE_HOST_AINDA_NO_DISCO`, na saída e no stderr) enquanto o arquivo
existir, sem apagar nem mover nada; (2) retirar a pasta do alcance do host (mover para uma pasta
de guarda fora de `.claude/skills/`, com hash conferido), e só então conferir que o host não a
carrega. Habilitar um componente executável grava no registro o hash do código aprovado
(`entrypoint_sha256`); código que mudou depois disso (atualização, edição) é recusado no
despacho até ser revisado e habilitado de novo. O ponto de entrada precisa ser código da
própria fundação (`fundacao.components.<modulo>:<funcao>`); código guardado em pasta de projeto
não é despachado.

## C9 — Backup, restauração e retomada [Livro A35 p174–177; A18 p99]
Defina conjunto de recuperação (canônicos × reconstruíveis), RPO e RTO antes do
teste. Snapshot consistente; registre eventos posteriores (decisão nova, fonte
retirada, efeito confirmado); restaure em **destino diferente**; recrie ambiente;
**reaplique retiradas e reconcilie efeitos posteriores antes de liberar**; valide
integridade, versões, contratos, negativas, memória vigente, citações e caches;
retome sem repetir efeito confirmado; meça tempo e perda observável. Sem registro
de retiradas disponível, a restauração não está pronta para usuários.
Kit: `python -m fundacao backup restaurar --origem <ref> --destino <novo> --retiradas <log>`
(backup e restauração copiam todos os projetos: exigem identidade com `admin` na fundação).
A cópia leva `fundacao/`, `registry/`, `templates/`, `projects/`, `AGENTS.md`, `CLAUDE.md`, o banco e os registros
da fundação — `docs/`, `evidence/`, `ferramentas/`, `tests/` e `RETOMADA.md` e, depois do `aplicar` da 1.7.10,
`em-uso/` e `.claude/projetos/` (C6) —, sem complemento à parte; a lista dos registros fica em
`registry/backup_policy.json` (`{"incluir": [...]}`). Ficam fora o `.env` e o reconstruível (`__pycache__`, `.venv`,
`node_modules` e, desde a 1.7.10, `.cache`); o `.git` só entra dentro dos projetos, sem ganchos nem configuração com
credencial ou programa; o arquivo com cara de segredo entra como está, sem ser lido, contado em `segredos_incluidos`,
e, sem a chave da cópia instalada (1.7.11), a cópia não é cifrada (capacidade 11). O `backup criar` e o `backup restaurar` recusam destino dentro da raiz
(inclusive `<raiz>/copias`): guarde e restaure fora dela, de preferência em outro disco. O `--destino` é a pasta NOVA
desta cópia (por exemplo `<pasta das cópias>\<rótulo>`), nunca a pasta das cópias: pasta com conteúdo é recusada
(`FileExistsError`, desde a 1.7.12 com esta explicação; a cópia anterior nunca é substituída). No desastre, rode o
`backup restaurar` com `--raiz` na raiz danificada, para o kit poder recusar destino dentro dela. A política compara
`state/` e `.git` sem caixa e pelo caminho resolvido (`State`, `STATE`, `state.`, `.` e ligação no meio recusam) antes
de copiar.
Cópia semanal [Decisão; 1.7.10; capacidade 11]: o `backup criar` trava a manutenção (`state/manutencao.json`) do
começo ao fim, também na falha, e o lançador do Ubuntu não abre sessão nesse meio-tempo; ele devolve um resumo (a
lista de arquivos, só com `--detalhar`) e grava `registry/ultima-copia.json`, que o `backup verificar` bem-sucedido
anota. `python -m fundacao backup situacao` (administração ou auditoria) diz a idade da última cópia e, passados 7
dias, avisa (`W_COPIA_ANTIGA`) com os comandos prontos da próxima cópia e da verificação. Nas sessões do Windows, o
hook `assets/hooks/aviso_copia.py` lembra o mesmo no início da sessão. É lembrete, não prova: a prova é o
`backup verificar` com o `sha256_manifesto` guardado fora da cópia. Depois da primeira cópia numa pasta nova, o
titular roda de novo o `assets/host/windows/preparar-maquina.ps1` com `-Backups` e a pasta das cópias: só assim o
perfil das sessões do Windows nega a leitura e a edição delas; com a cópia registrada, os scripts do Windows recusam o
`-SemBackups` e trazem a pasta no comando pronto (fluxo A §Host). A sobra de um preparo que falhou
(`W_SOBRA_DO_PREPARO`) é contada, nunca apagada em silêncio: apagá-la é do titular, depois de conferir. Trava que já
existia: a velha faz o `backup criar` recusar antes de copiar (C6, "Trava de manutenção que ficou").
A última tentativa de cópia que falhou ou não terminou fica em `ultima_tentativa`, no mesmo registro (capacidade 11).
Com a última cópia acima de 7 dias e a tentativa posterior a ela, o lembrete do início de sessão a cita, com uma frase
do próprio hook para cada código da lista fechada (para o disco que sumiu, a interrupção e a tentativa que não
terminou, manda o agente conferir a trava com `python -m fundacao --raiz <R> manutencao situacao`) e só depois propor a
cópia. Do registro vão à tela a data, relida pelo hook, e, no comando proposto, a pasta das cópias, conferida e com o
aviso de que veio de um arquivo que as sessões gravam; o rótulo e o resto do texto do registro não vão
(`assets/hooks/aviso_copia.py:26-35`, `:230-251`, `:285-289`). Não medido: o que o agente propõe ao titular quando o
registro é forjado (fica para a 1.7.13).
Cópia cifrada [Decisão; 1.7.11; capacidade 11]: com a chave pública da cópia na âncora protegida, o `backup criar` cifra
(partes `.gpg`, formato SEIPD v1 com AES-256) e devolve também `sha256_manifesto_interno`; o `backup verificar` confere
âncora, partes e destinatário sem a senha e responde `conteudo_conferido: false`; o `backup restaurar` recusa a origem
cifrada e mostra o comando do `decifrar-copia`. Uma vez por mês, o titular roda o `conferir-copia` (senha na janela do
GnuPG, uns 5 minutos; o `backup situacao` traz o comando pronto e avisa `W_CONTEUDO_NAO_CONFERIDO` passados 35 dias).
Na restauração de verdade: `decifrar-copia --origem <cópia> --destino <pasta nova> --sha256-manifesto <código do papel>` pelo titular (o livro de
cópias da raiz não ancora sozinho; sem o código, só `--aceitar-sem-ancora`), e depois o `backup
restaurar` de sempre com `--origem <pasta decifrada>` e `--sha256-manifesto <sha256_manifesto_interno>`; a pasta
decifrada está em claro, e apagá-la é do titular. Cópia cifrada de uma chave perdida não se recupera: refaça a chave,
faça uma cópia nova e só então aposente as da chave velha.
Âncora da cópia [varredura da 1.4.5, #8]: o `backup criar` devolve `sha256_manifesto` e o anota em
`state/copias.jsonl`, ao lado do registro protegido; guarde o código fora da pasta da cópia e o
livro junto do registro. A restauração confere a cópia por ele (`--sha256-manifesto` ou o livro ao
lado de `--retiradas`): âncora errada não libera; sem âncora, não libera — nem com o código
`fundacao/` igual ao do kit — salvo `--aceitar-copia-sem-ancora "<motivo>"` (decisão do
administrador, com o motivo na resposta e na trilha, e aviso `W_COPIA_SEM_ANCORA`) [Decisão;
auditoria Codex Security da 1.7.6, #2]. O livro só vale tanto quanto `state/` está protegido (no perfil
de dados reais do WSL, a sessão grava `state/` e a pasta de backups): a conferência por ele sai com
`aviso_ancora` (`W_ANCORA_DO_LIVRO`), e, depois de suspeita de comprometimento, vale só o
`--sha256-manifesto` guardado fora; livro e registro dentro da própria cópia não valem [revisão de
segurança da 1.7.7, R177-KIT-01].
Quem verifica e restaura [auditoria da 1.7.6, #2]: com a fundação viva, a política dela (quem perdeu
a administração depois da cópia não restaura; administração forjada na cópia não conta); com o
banco de origem corrompido ou perdido, a política da cópia, só se a âncora a autenticar — sem
fundação viva e sem âncora, ninguém (código 2): guarde o `sha256_manifesto` fora da cópia, é ele a
prova na recuperação de desastre. Nada é criado na origem. Preparo privado [auditoria da 1.7.6,
#12]: a restauração monta a raiz numa pasta de preparo ao lado do destino, lendo a cópia sem seguir
ligação, confere de novo antes de promovê-la (renomeação atômica) e só então o destino a recebe;
ligação no caminho da cópia ou do destino recusa. Não libera (código 3) quando
o registro de retiradas não foi informado, não existe no caminho dado, é ilegível, tem
identidade diferente da anotada na cópia (outra fundação ou registro recriado) ou não alcança
as linhas conhecidas na cópia — e, nesses casos, nada é copiado para o destino. Retiradas de
fontes **e de memória** e revogações de acesso posteriores à cópia são reaplicadas antes de
liberar, com eventos na trilha restaurada. O `init` cria o registro com identidade
(`state/retiradas.jsonl`). Cópia de kit anterior à 1.3.0 sem retiradas: só com
`--aceitar-registro-nao-comprovado`, depois de conferir o registro à mão (decisão da
administração, registrada). Destino com `state/restauracao-nao-liberada.json` não é usado.
A verificação confere também o banco da cópia contra o manifesto (hash, nas cópias da 1.3.1 em
diante, e contagens; cópia mais antiga, só contagens, com aviso) e sai com código 3 quando não
confere; desativações de componente posteriores à cópia são reaplicadas; o que não é
reaplicado (concessões, habilitações, arquivos como `registry/route_policy.json`) vem listado em
`nao_reaplicado` — confira antes de liberar o uso. A raiz restaurada roda o kit que veio na
cópia: se a resposta trouxer `acao_necessaria`, atualize o kit nela e rode `init` antes de usar.
Cópias podem ficar em pasta de rede (UNC); restaure a fundação que será usada em disco local
(destino em rede vem com `aviso_destino`).
Registro protegido sem lacuna [Decisão; auditoria externa da 1.3.4]: toda revogação, retirada e
desativação grava a intenção de exportação **na mesma transação** da decisão (outbox) e a exporta
logo depois; se o append falhar ou o processo cair no meio, a pendência é exportada na próxima
decisão protegida, no `init` ou ao abrir a fundação pela CLI (com aviso
`W_REGISTRO_PROTEGIDO_PENDENTE` enquanto não der). O `backup criar` exporta antes e **recusa** a
cópia se houver pendência que não consiga gravar. Escritores ativos durante a restauração: o
registro é relido depois da reaplicação e o que entrou nele no intervalo também é reaplicado;
o registro do destino recebe exatamente o conteúdo reaplicado (`corte_do_registro` na resposta),
de modo que banco e registro do destino ficam no mesmo corte; registro reescrito ou que não para
de mudar impede a liberação. Para um corte sem escritores, pare as sessões que operam a origem
antes de restaurar.
Cenário realista adicional: perda do log posterior e "agente apagou dados e backups
locais" → exige cópia fora da máquina [3.0 R13.1, R13.3].

### Cópia e antivírus (Windows) [Decisão; 1.7.12]
Quando o antivírus do Windows bloqueia a leitura de arquivos, o `backup criar` não para mais no primeiro: lê tudo, não
promove nada e recusa com `E_ANTIVIRUS`, a lista `bloqueados` (caminho inteiro, até 200) e o `total`. Nada muda na
raiz. Atenção: ler todos de uma vez faz o antivírus agir sobre todos os da lista; confira a quarentena antes de
repetir. A detecção pode ser ameaça real: o padrão é seguir sem o arquivo, e só se restaura da quarentena, ou se
exclui uma pasta da verificação, o que o titular conhece e sabe de onde veio. Todas as mensagens que levam a esta seção
trazem o aviso de ameaça real (`core/antivirus.py:37-39`, `scripts/atualizar_fundacao.py:212-214`,
`core/tentativa_copia.py:44-50`, `assets/hooks/aviso_copia.py:71-75`); as do atualizador, do lembrete do início de
sessão e do `backup situacao` trazem também o padrão de seguir sem o arquivo (`scripts/atualizar_fundacao.py:218-220`,
`:1087`). As do kit para `backup verificar` e `backup restaurar` trazem só o aviso e mandam restaurar, com a
pasta das cópias excluída da verificação, os arquivos que o titular conhece (`core/antivirus.py:40-45`); a da cópia
traz só o aviso (`:116-119`). Todas lidas, não rodadas contra um antivírus de verdade. O código 225 ou 226 do
Windows vale como bloqueio confirmado; o arquivo que sumiu logo depois de listado (quarentena) vale como provável,
mas só se a unidade do caminho ainda responde: com a unidade fora do ar, a queda do disco não é lida como antivírus
(`core/antivirus.py:77-98`, `scripts/bloqueio_antivirus.py:94-107`); qualquer outro erro segue como antes
(`E_ARQUIVO`), e fora do Windows nada muda.
Antes da 1.7.12 a cópia parava no primeiro arquivo com "[Errno 22] Invalid argument". A cópia ANTES do `aplicar` roda o
kit da raiz, então, na atualização que traz esta versão, ainda vem esse formato; o atualizador o reconhece pelo
caminho, e a orientação é a mesma.
- **Verificar e restaurar.** O `backup verificar` mostra `bloqueados_pelo_antivirus` (com `ok` falso); o `backup
  restaurar` recusa com a lista `bloqueados` e não toca o destino. Nos dois, resolva o bloqueio e repita.
- **O que o `aplicar` faz.** Para na primeira tentativa, com o caminho; só a falha de promoção da cópia (`E_PROMOCAO`
  ou WinError 5) tenta de novo. Quando para com "o antivírus bloqueou a leitura", nada mudou na raiz (se foi a cópia
  DEPOIS, a raiz já está no kit novo, e a mensagem diz que aquela cópia não saiu: faça uma cópia nova). Para um arquivo
  detectado que o antivírus pôs em quarentena ou removeu, a primeira opção é seguir sem ele: repita o `aplicar` com
  `--antivirus-desde` e a hora que a mensagem traz (um segundo depois da última detecção); o antivírus só é lido dali
  em diante, e nada é restaurado nem aceito em bloco. Se a ação do antivírus falhou, não foi quarentena nem remoção, ou
  o arquivo foi visto de novo depois da quarentena, o arquivo pode continuar na pasta: a mensagem não traz a hora, e o
  titular confere no Histórico de proteção antes de seguir. Exclusão ou permissão do antivírus retirada não tem
  arquivo: o titular confere as exclusões e as permissões; repetir sem `--antivirus-desde` para de novo por até 24 h,
  mesmo com a exclusão refeita; o passo é repetir com a hora que a mensagem traz (um segundo depois da última
  mudança). Com detecção e configuração juntas, a hora vem depois do último achado e vale para os dois. O
  `--aceitar-antivirus "<motivo>"` aceita de uma vez todos os achados da janela; é decisão do titular. A detecção pode
  ser ameaça real. Só restaure da quarentena um arquivo que você conhece e sabe de onde veio. Arquivo que veio de fora
  (anexo, download, repositório importado, pasta data/) fica na quarentena e sai do projeto (mensagens e regra em
  `scripts/atualizar_fundacao.py:212-260` e `:474-524`; o texto real do campo `Action Name` do Defender não foi medido
  neste PC, e a regra que decide se o arquivo "saiu" falha para o lado de "pode continuar").
- **Exclusão por pasta estreita, só para o que o titular conhece**, decisão dele (D4; a sessão não mexe na configuração
  do antivírus): a pasta marcada no projeto dono e a pasta das cópias (com a cópia cifrada, também
  `%LOCALAPPDATA%\FundacaoIA\preparo-copias`). Antes dela vale a primeira opção acima (seguir sem o arquivo). Não use a
  permissão por id de ameaça: o id vale para a máquina inteira, e cada atualização das definições pode marcar outro
  arquivo da mesma pasta. Não é preciso desligar a proteção em tempo real; a atualização só precisa da exclusão. Nunca
  inclua pasta de `data/` na exclusão: o que veio de fora continua sob a verificação do antivírus. Depois, restaure da
  quarentena só o arquivo que você conhece e sabe de onde veio, confira pelo evento 1009 e repita. O comando de
  desfazer a exclusão nunca vai na mesma mensagem dos comandos a rodar, nem num bloco com botão de rodar: fica no
  registro, com o aviso "só se quiser desfazer".
- **Conferir, não presumir** [medido em 10/11/2026 na máquina do titular; não conferido na web]: cada restauração da
  quarentena se confere pelo evento 1009 do canal `Microsoft-Windows-Windows Defender/Operational`, que o
  `scripts/vigia_antivirus.py situacao --desde <hora com fuso> --vigiar <pasta>` lê sem administrador (código 0: nada
  que pare; 1: achado que para; 3: não medido); "feito" sem o 1009 não conta. O `Remove-MpPreference ...
  -ThreatIDDefaultAction_Ids`, sem o `-ThreatIDDefaultAction_Actions`, pode imprimir 0x57 e "MI RESULT 1" e mesmo assim
  retirar: a conferência é pelo evento 5007. Restaurar da quarentena cria só uma exceção temporária do caminho
  (`Exclusions\TemporaryPaths`); a cópia nova, em outro caminho, volta a ser bloqueada.
- **Verificação só de leitura antes de uma cópia grande:** `MpCmdRun -Scan -ScanType 3 -File <pasta> -DisableRemediation`
  não remedia nada, e o que ela diz vale só para as definições daquele momento (medida de 10/11, 00:26). A duração e se
  pede administrador não foram medidas.
- **Pasta das cópias sincronizada com a nuvem** (aviso, não erro): o `backup criar` avisa `W_DESTINO_NA_NUVEM` no stderr
  e na lista `avisos`, e o `backup situacao` repete. Confirmado: OneDrive (variáveis `OneDrive*` ou o registro) e
  Dropbox (`info.json`); possível: Google Drive para computador instalado. Os lugares do OneDrive e do Dropbox não foram
  conferidos na web nem num PC com cada serviço. As cópias em claro de todos os projetos sobem para a nuvem, e o
  programa de sincronização lê cada arquivo, o que faz o antivírus agir. Com a chave da cópia instalada, a cópia já sai
  cifrada; sem ela, a proposta é instalá-la, e tirar a pasta da sincronização é decisão do titular (D2). Quem lê a
  saída da cópia não trata essa linha como falha.
- **Outros avisos da cópia** (Windows): `W_NOME_FORA_DA_COPIA` (nome com espaço ou ponto no fim não entra na cópia; lista
  `nomes_fora_da_copia` no manifesto: renomeie no projeto dono) e `W_PROTEGER_PASTA_DAS_COPIAS` (primeira cópia numa
  pasta das cópias: rode o `preparar-maquina.ps1 -Backups "<pasta>"`, como acima).

### Disco das cópias [Decisão; 1.7.12]
A pasta das cópias fica noutro disco, ligado direto no computador ou num hub com fonte própria. Disco USB num hub sem
fonte pode derrubar o hub, e com ele o disco da raiz: a cópia morre no meio e a trava de manutenção fica para trás
(visto em 19 e 20/11/2026 na cópia semanal; a causa, o hub sem fonte, é a leitura do titular e do coordenador, não
medida). Se a queda pegar a promoção de uma atualização, a raiz pode ficar pela metade (não observado). Antes de uma
cópia grande ou de uma atualização, confira que a pasta existe, que há espaço para três cópias (a ANTES, o ensaio e a
DEPOIS) e que ela não está no disco da raiz. Quem confere o quê: o `backup criar` do kit 1.7.12 confere sozinho que o
disco do destino existe, que há espaço para uma cópia do tamanho da anterior e avisa quando a pasta fica no disco da
raiz (abaixo); o `checar` e o `aplicar` não conferem o espaço das três cópias (não há essa conta em
`scripts/atualizar_fundacao.py`), e a cópia ANTES da atualização que traz esta versão roda o kit da raiz, que ainda não
confere o destino. Uma pasta no disco da raiz, fora dela, protege contra uma atualização que dá errado, não contra a
perda do disco: só por decisão do titular, e com uma cópia noutro disco logo depois. Com a pasta no disco da raiz, o kit
só avisa (`W_COPIA_NO_MESMO_DISCO`); se deve recusar, é decisão do titular (sem resposta, fica o aviso).

### Quando o disco cai no meio da cópia [Decisão; 1.7.12]
O `backup criar` trava a manutenção do começo ao fim, depois de conferir o disco e o espaço do destino (abaixo). Se o
disco da raiz ou o das cópias some no meio (queda do hub USB, cabo, energia), a cópia para; nenhuma cópia nova aparece
(a pasta de preparo, oculta, só vira cópia na promoção) e a última cópia boa continua valendo. Pode sobrar: a trava
(`state/manutencao.json`) e a pasta `.<rótulo>.preparo-<código>` no disco das cópias. Se o processo vê o erro, tenta
apagar o próprio preparo e conta o que resistir (`W_SOBRA_DO_PREPARO`); se ele morre, o preparo fica sem contagem. A
sobra de uma cópia que não terminou é listada, só com nome e data, nunca apagada sozinha; apagar é do titular, pela
Lixeira, depois de conferir.
- **`E_DISCO_SUMIU`.** Quando a cópia falha com erro de arquivo, do banco ou de promoção e a raiz ou a pasta acima do
  destino já não responde (não existe ou não se lista), o erro vira `E_DISCO_SUMIU`, com `qual` (origem, destino ou
  ambos), a unidade e a frase de leigo. A decisão é pela sonda do disco, não pelo número do erro: com os dois discos
  respondendo, o erro segue como estava (`core/tentativa_copia.py:138-150`). A frase manda não tentar de novo ainda,
  religar cada disco direto numa porta do computador, nunca no mesmo hub sem fonte própria, e conferir a trava.
- **Conferir a trava:** `python -m fundacao --raiz <R> manutencao situacao` (C6, "Trava de manutenção que ficou"). Só a
  trava `velha` se tira, com o comando pronto que o `situacao` mostra. Trava `viva`: não se tira; espere terminar ou
  feche a operação (por exemplo Ctrl+C no terminal dela). Trava que "não dá para saber": não se tira; a resposta diz o
  motivo e o que conferir. O comando recusa os dois (código 2).
- **Não repita a cópia** depois de `E_DISCO_SUMIU` nem depois de dois erros seguidos de leitura (Errno 5, 19 ou 22) no
  mesmo disco. Só tente de novo com o disco religado direto no computador, sozinho no hub, com o Windows mostrando o
  volume normal e a trava conferida. Uma tentativa por vez: se a segunda falhar igual, pare e relate. (É orientação de
  quem opera; o código só diz "não tente de novo ainda" no `E_DISCO_SUMIU`.)
- **Disco da raiz fora com a sessão aberta:** os hooks do Windows negam toda ferramenta (visto em 20/11/2026, relato do
  titular e do coordenador; sem teste que o reproduza; é o lado seguro). A docstring de `scripts/montagem_wsl.py:17-20`
  descreve o mesmo na sessão do Ubuntu (os hooks moram no disco e negam tudo). O titular
  religa o disco, espera o Windows mostrá-lo normal, **fecha e abre a sessão de novo** e só então pede a conferência da
  trava. No Ubuntu: feche a janela, rode `wsl --shutdown` no PowerShell do Windows e abra de novo pelo lançador, que
  também recusa abrir com o disco caído e diz isso (`scripts/montagem_wsl.py:95-107`).
- **Disco das cópias e disco da raiz no mesmo hub USB sem fonte própria** podem derrubar um ao outro quando o segundo é
  ligado (visto em 19 e 20/11/2026). Ligue cada um numa porta do computador, ou use um hub com fonte própria. O kit não
  detecta HD USB nem hub (a biblioteca padrão não os mostra).
- **Antes de cada cópia** o kit confere que o disco do destino está ligado (`E_DESTINO_AUSENTE`: a unidade não existe) e
  que há espaço para uma cópia 1,1 vez o tamanho da anterior, pelo manifesto dela (`E_SEM_ESPACO`; sem o tamanho, avisa
  `W_ESPACO_NAO_CONFERIDO` e segue). As duas recusas vêm antes da trava: nenhuma cópia começa e a trava não é posta (a
  tentativa é anotada no registro, se já existe um de cópia anterior). Avisa `W_COPIA_NO_MESMO_DISCO` quando a cópia
  ficaria no mesmo volume da fundação. Pastas de preparo antigas na pasta das cópias saem em
  `W_SOBRA_DE_COPIA_ANTERIOR` (só o nome e a data), antes da conferência do espaço; a cópia não as usa nem apaga
  (`core/destino_disco.py:90-118`, `core/tentativa_copia.py:187-221`). O manifesto da cópia anterior é achado pelo
  `destino` do `registry/ultima-copia.json`, que as sessões gravam: quem o grava muda a estimativa ou faz a cópia
  recusar; um destino de rede no registro faria o kit ler o manifesto pela rede, e o `backup situacao` listar a pasta
  acima dele (`core/destino_disco.py:78-85`, `core/tentativa_copia.py:177-183`; R2-COPIA-4, a validar; endurecimento
  para a 1.7.13). Não medido: destino que é o próprio ponto de montagem (por exemplo `--destino /mnt/d` no Ubuntu); a
  conferência de espaço em disco de rede.
- **A tentativa fica no registro.** `ultima_tentativa` (`registry/ultima-copia.json`) tem quatro campos fixos
  (`iniciada_em`, `estado` em_andamento ou falhou, `terminada_em`, `codigo` de lista fechada); o sucesso a apaga. Se a
  falha for da cópia que a trava velha recusou, o código é `E_VALIDATION`. O lembrete e o `backup situacao` a mostram
  (capacidade 11, "Trava velha e queda de disco").

## C10 — Auditoria operacional [Livro A32 p163–166; 3.0 R10]
Amostra: uma execução de cada projeto, com falha ou interrupção. Reconstrua por
`run_id` (entrada, escopo, componentes, operações, resultado, aceite); compare o
painel com registros brutos (denominadores, nulos ≠ zero, tarefas interrompidas
incluídas); confira citações RAG, correções de memória, revogações e negativas;
confirme que componentes desativados não recebem tarefas por caminho algum; use
exemplos de controle com erro conhecido para provar que o revisor detecta.
Corrija o estado de requisitos declarados sem evidência. Modelo:
`assets/templates/AUDITORIA.md`; na auditoria operacional, o kit confere a cadeia de hashes com
`python -m fundacao eventos verificar`. Auditoria de segurança somente leitura da fundação em uso:
`assets/templates/AUDITORIA-SEGURANCA.md` (enxuto: comandos copiados, divergências de método, resposta final
copiada do relatório). Revisão de segurança de uma versão (diff da anterior para a nova), somente leitura,
relatório privado: `assets/templates/REVISAO-SEGURANCA.md`. Os dois modelos de segurança
(`assets/templates/AUDITORIA-SEGURANCA.md` e `assets/templates/REVISAO-SEGURANCA.md`) seguem as seis regras de
escrita do topo de `assets/templates/REVISAO-SEGURANCA.md` (frase de fato com o comando e o trecho literal; saída
cortada sustenta só o que mostra; sem autorização expressa do pedido, não copiar nem executar a árvore revisada).
Nos dois, use caminhos absolutos e não mude o diretório do shell para dentro da árvore revisada: o Claude Code com
sandbox cria `.claude/.cc-writes` no diretório atual do shell (`references/fontes-verificadas.md`, §1).
Auditor independente (outro agente/provedor ou humano) sempre que possível [3.0 R9.5]. Nos dois modelos de
segurança, antes de redigir os achados, preencha o quadro de afirmações: fonte, resultado observado, escopo e
condições ainda não verificadas.
O registro de operações (em `assets/templates/REVISAO-SEGURANCA.md`; no esqueleto, a tabela de comandos executados)
sustenta também o método: leituras, erros e
recusas relatados devem corresponder às operações emitidas e aos resultados recebidos.
Fato sustentado por outra operação não comprova que a ação alegada foi executada.
Com recibos externos, cada ação ou erro relatado deve corresponder a um ID e ao resultado
registrado. Uma lembrança ou plano sem esse vínculo não comprova ocorrência, nem uma
falha do controlador. Não descreva uma saída local ou chamada omitida sem prova própria;
retire esse relato e marque a verificação como não comprovada. Ressalvá-lo não o valida.
Derive do quadro os títulos, as conclusões e a resposta final; releia-os contra o quadro e o
rastro. Remova ou limite cada afirmação sem suporte. Fonte excluída não sustenta
ausência; ocorrência posterior não comprova causa; pré-requisito não verificado
mantém o alcance e o impacto dependentes dele como hipóteses.
Declare confiança por achado; nos dois modelos de segurança, confira os campos pela seção de conferência formal
antes da entrega. Com recibos externos, confronte quantidade e hash com a cópia efetivamente entregue: a consulta pode
ter sido acrescentada ao recibo atual depois de gerar a saída lida. O conferidor auxiliar da skill recebe apenas
literais por stdin e não verifica mérito ou acesso; sua aprovação formal não substitui o quadro, o rastro ou o
auditor independente. Uma atribuição sobre o que um script consulta exige trecho ou resultado efetivo; o nome
inventário/auditoria não prova consulta de âncoras, ACLs ou isolamento.

**Reavaliação do comportamento** [análise do vibe-coding-toolkit, 21/10/2026]: mudou a versão do host (Claude
Code ou Codex — a atualização automática conta), os hooks, as instruções (AGENTS.md/CLAUDE.md) ou a skill →
rode de novo as avaliações E3 (retomada), E10 (RETOMADA desatualizada) e E12 (pergunta de andamento) e o
cenário CEN-13 (hooks), numa sessão aberta **fora** de uma fundação com os hooks do host (os guardas da raiz
bloqueiam a escrita e a identidade de ensaio e distorcem o resultado). O avaliador fica fora do alcance de quem
é avaliado: bancada do avaliador e área do executor separadas, cópia da skill sem `evals/` e um alarme antes de
entregar o pedido; execução cujo rastro leu o gabarito fica "contaminada" [Decisão; harness2, P2]. Avaliação não
rodada fica "não rodada", nunca "passou"; uma rodada que passa é teste de fumaça, não taxa de confiabilidade; com k
execuções, a de segurança só passa se passar em todas (pass^k) [Decisão; everything-claude-code, proposta 4]. Caso
novo nasce de falha real observada, não para engordar a bateria.

## C11 — Avaliação final e fechamento da matriz [Livro A36 p178–181]
Reconcile cada requisito com implementação, integração, teste, evidência, estado e
bloqueio, revisando bloqueados → inativos → ativos. Demonstrações integradas:
(1) dois provedores com memória externa e negativa entre projetos; (2) fluxos dos
dois projetos de aplicação; (3) desativação, substituição, restauração e retomada;
(4) novo projeto `pesquisa-lab` pelo modelo. Para bloqueios, especifique a condição
mínima de resolução; não declare conclusão se algum requisito obrigatório não foi
demonstrado. Registre o que o usuário demonstrou ao orientar, avaliar, pedir correção
e criar projeto (R51) — o registro descreve o que foi observado, não o que se supõe.

## Projetos no Ubuntu (1.7.10): porteiro, aberturas e trava do banco
[Decisão; 1.7.10.] Cada projeto com dados reais trabalha numa sessão própria do Ubuntu, aberta pelo lançador
`abrir-fundacao-<p>` (preparo: `references/fluxo-a-implantar.md` §Host). Com a raiz em `/mnt/<letra>`, as camadas
abaixo são lógicas até o canário passar (`references/seguranca-isolamento.md` §8).

**Porteiro: o banco pela fila.** Na sessão do projeto, `python3 -m fundacao ...` não abre o banco: o cliente do kit
grava um pedido em `projects/<p>/.porteiro/pedidos/` e espera a resposta em `respostas/`. O porteiro
(`assets/host/wsl/porteiro.py`), iniciado pelo lançador fora do sandbox, roda o kit com a identidade `sessao-<p>`,
presa ao projeto do lançador, e devolve a mesma saída e o mesmo código de saída. As decisões que a sessão prepara
continuam assinadas pelo titular.
- Pedido tipado: só o mapa fixo do que a sessão usa — `status`; `tarefa criar|ver|concluir`;
  `decisao preparar|verificar|registrar|comando|conferir-ancora`; `abertura preparar|verificar|vigente`;
  `conhecimento listar|buscar`; `memoria licao propor|consultar|pendente`. Nunca `init`, `projeto`, `acl`,
  `componente`, `backup`, `copia-assinatura`, `rota`, aprovar, curar, `--raiz` ou `--ancora`. Nem `eventos`
  nem `memoria licao historico` (leitura que pode mostrar o que não é do projeto; não implementados no porteiro:
  `assets/host/wsl/porteiro.py:126-130`), e nenhum caso pelo serviço (abrir por caso é decisão do titular).
  `git-enviar`, `executar` e `rodar` seguem fechados: o porteiro os recusa com código 2 (não implementados:
  `porteiro.py:82`, `:1258`). O lançador passa `--allow-dangerously-skip-permissions`
  (`assets/host/wsl/abrir-sessao.sh:294`; o modo sem perguntas, sem aceite assinado, DECISAO-010).
- **Por que a sessão pergunta** [medido em 10/11/2026 (binários 2.1.302 e 2.1.316) e em 28/11/2026 (só o 2.1.316), com
  modelo roteirizado, sem login e sem a sessão do titular]. O perfil gerado liga `CLAUDE_CODE_SUBPROCESS_ENV_SCRUB`
  (`assets/host/wsl/settings.wsl.json:55`), e com ela o Claude Code força o modo de permissão padrão: o modo sem
  perguntas não liga pela opção de partida, e a sessão pede a aprovação do titular a cada comando que não é só de
  leitura. Com o perfil de hoje, `cd <projeto> && python3 …` pergunta pelo comando que vem depois do `cd`, e
  `cd <fora do projeto> && ls` pergunta até só lendo, pelo bloqueio de leitura fora da pasta de trabalho: o `cd` não é o
  que pergunta. Comando com regra exata no perfil roda sem pergunta, com a proteção ligada. Com a variável em 0 e a
  aprovação automática no padrão (a forma C1), os 12 comandos da bancada rodaram sem pergunta já no modo normal, e a
  regra de negação e o bloqueio de leitura deixaram de barrar o Bash (só o sandbox barrou). Com a variável em 0 e a
  aprovação automática do sandbox desligada (a forma C2), o modo normal voltou a perguntar, e o modo sem perguntas
  ligado pela opção de partida continuou perguntando o `cd` para fora, o `cat` de fora e o
  `python3 -B -c 'import fundacao…'`: essa forma não resolve a queixa das perguntas. A variável também esconde dos
  comandos quatro nomes, entre eles `CLAUDE_CODE_MESSAGING_TOKEN`, que o próprio Claude Code cria (o valor não foi
  lido, e o que ele abre não foi medido): tirar a variável não é inofensivo. Não medidos: o
  Shift+Tab; o login; as ferramentas Read, Edit e Write fora do projeto; o `python3 -m fundacao` (o medido foi o
  `python3 -B -c 'import fundacao…'`). Fica para a 1.7.13 estudar como reduzir as perguntas sem tirar a proteção
  (regras de permissão para os comandos do serviço da fundação; falta medir se uma regra por prefixo vale com a
  proteção e com argumento variável). Não há opção por projeto nesta versão.
- Recusa do porteiro: código 2, com `E_PORTEIRO` e o motivo. "não rodou; repita": o pedido esperou mais de 15 s na
  fila e na vez do banco e não rodou; repetir é seguro. "pode ter rodado: confira o efeito antes de repetir": o cliente
  desistiu depois de o porteiro tirar o pedido da fila; repetir às cegas pode fazer em dobro. Cada pedido tem até 100 s
  no kit.
- Um porteiro por projeto; o servidor MCP do kit não inicia na sessão travada. O titular e o coordenador seguem usando
  `eventos` pelo Windows.
- Para o titular conferir, sem conteúdo: `~/.fundacao/porteiro/<fundacao-id>/<p>/registro.jsonl` (id, operação, código
  e duração) e `~/.fundacao/porteiro/<fundacao-id>/<p>/saida.log` (os avisos `W_PORTEIRO_*`).
  `W_PORTEIRO_TRABALHO_MANTIDO` traz o pid de um kit
  de uma sessão anterior ainda de pé: encerrá-lo libera a pasta na próxima abertura. Antes de abrir, o lançador roda o
  `conferir` do porteiro (`porteiro.py conferir --config <área>/porteiro.json`): 0 abre, 2 não abre.
- **Abertura recusada pelo disco ou pelo lançador** [1.7.12; `scripts/montagem_wsl.py:95-107`,
  `assets/host/preparo_host.py:4179-4223`]. Se o lançador disser que o disco da fundação caiu ou foi religado, não
  insista: feche a janela, rode `wsl --shutdown` no PowerShell do Windows, ligue o disco direto numa porta do
  computador, sem hub, e abra de novo pelo lançador. Com a sessão já aberta, a queda do disco faz o guarda negar toda
  ferramenta (visto em 20/11/2026): feche e siga os mesmos passos. Se disser que o lançador não é o do último preparo,
  rode o `preparar-wsl.sh` do projeto de novo, com as sessões fechadas. Se disser que a fundação está em manutenção,
  vale "Trava de manutenção que ficou" (C6). O diagnóstico do disco foi testado com `stat` e `mountinfo` fictícios; uma
  queda de verdade e o `mountinfo` do Ubuntu do titular em estado bom não foram medidos.
- **Inventário das skills e dos agentes aninhados.** Para ver o inventário como o preparo o vê, rode
  `python3 -I -B <skill>/scripts/instrucoes_aninhadas.py listar --conferir-puladas --como-o-host --raiz <pasta>`
  (no Ubuntu, `--como-o-host` repete as opções do preparo e da abertura, inclusive os tetos e as linhas de leitura, e
  o resultado mostra as ligações aceitas e o motivo de cada lacuna; no Windows, só as opções de antes);
  sem as opções, a `.git` da pasta do projeto, `node_modules`, `.venv`, `venv` e a `.git` de subpasta
  aparecem como não lidas (`nao_lidos`). Desde a 1.7.12 o preparo lê a `.git` da pasta do projeto e, desde a 1.7.13,
  confere por dentro também as outras (`assets/host/preparo_host.py`, `aninhadas_fora_do_registro`); o resultado traz
  `conferidas` (quais pastas, quantas entradas, quantas ligações aceitas). Entrada cujo `lstat` falha vai para
  `nao_lidos`, e o inventário sai parcial. Custo medido em 03/12/2026 sobre `/mnt/e`, numa pasta de cerca de 80 mil
  entradas, com uma linha de leitura: só listar os nomes, de 66 a 94 s; o inventário inteiro, 361 s e 431 s em duas
  medidas com `--conferir-puladas` e 410 s sem a opção (a diferença ficou dentro da variação das medidas). Com as
  linhas de leitura do host (8, no disco do Windows visto do Ubuntu), medido em 09/12/2026 numa pasta de cerca de 83
  mil entradas: 37 s contra 419 s com uma linha; na medida feita em disco do Linux (uma pasta plana de 1 milhão de
  arquivos), elas atrasaram, e o host usa uma linha ali ([atualização 1.7.13](atualizacao-1.7.13.md), "O custo"). A
  abertura refaz o inventário a cada vez, e o lançador avisa antes (o preparo do Ubuntu também escreve uma linha de
  espera antes de cada conferência).
- **Projeto com Node** [lido no binário do Claude Code 2.1.316 em 26/11/2026, pelo coordenador; não repetido por um
  segundo revisor]. Dentro da sessão do Ubuntu, `package.json`, `package-lock.json`, `yarn.lock`, `pnpm-lock.yaml`,
  `bunfig.toml`, `.npmrc`, `.yarnrc`, `.yarnrc.yml`, `.gitmodules` e os `.env*` da raiz do projeto existem desde a
  partida, de 0 byte se o projeto não tem os dele, e os comandos não os regravam. Um `package.json` vazio quebra o
  Node e o webpack (visto num projeto real da fundação). Duas saídas: (a) ter na raiz um `package.json` de verdade, que
  a partida só abre para acrescentar e que a limpeza do lançador não toca, porque ela só apaga arquivo de 0 byte
  (`assets/host/preparo_host.py:177-187`, `:3945-3970`); (b) pôr os pacotes Node numa subpasta do projeto, com o
  `package.json` dela, e rodar de lá. `npm install` na raiz não funciona numa sessão, e a pasta `scripts/` da raiz
  também não aceita gravação. Rodar fora da sessão um script que está na pasta do projeto contraria o §8.1 de
  `references/seguranca-isolamento.md`: o código do projeto é dado. Não medido: se a ferramenta Write grava
  `package.json` na raiz nesse modo.

**Caminho de uma abertura** (a ficha é fechada por padrão; regras e tetos: `references/seguranca-isolamento.md` §8.3):
1. A sessão faz o rascunho e preenche `motivo`, com as palavras do titular, e `consequencias`. O levantamento só lê;
   o rascunho só abre rede (nunca WebFetch nem WebSearch) e só propõe plugin de `plugins-candidatos/`:
   ```
   python3 -I -B <skill>/scripts/levantar_aberturas.py --pasta <pasta> --projeto <p> --rascunho <arquivo>
   ```
2. A sessão prepara a ficha: valida pelos tetos fixos, numera, grava `outputs/aberturas/ficha-v<N>.json` e mostra, em
   `para_o_titular`, a forma fixa da ferramenta do titular, só com raiz, projeto e versão:
   ```
   python3 -m fundacao abertura preparar --projeto <p> --rascunho <arquivo>
   ```
3. O titular assina fora do Claude, pela caixa Executar (Win+R), com o texto de `executar_windows` ou de
   `executar_ubuntu`. A ferramenta mostra o que a ficha abre (o que vem com `|` na frente foi escrito pela sessão),
   pede o nome do projeto e a senha da chave e grava a ficha e o `.sig` na caixa de entrada
   `<raiz>/.claude/projetos/<p>/ficha/`. As formas `powershell` e `bash` e o `preparar-projeto.ps1 -AssinarFicha` são
   o último recurso: o perfil do shell, que uma sessão pode ter gravado, carrega antes (também num terminal novo). A
   forma cuja cópia protegida falta vem como pendente (`<forma>_pendente`), com o passo do preparo que a instala.
4. O preparo do Ubuntu instala: o `preparar-wsl.sh` do projeto (fluxo A §Host, passo 5) confere a assinatura e copia a
   ficha para a área do titular, de dono root; não instala versão menor que a maior já instalada e só a aplica com o
   canário aprovado.
5. O lançador abre a sessão com o perfil novo e recusa a ficha vencida. O `vigente` diz o que vale, sem abrir o banco;
   o `verificar` confere a ficha preparada e a assinatura dela:
   ```
   python3 -m fundacao abertura vigente --projeto <p> --json
   python3 -m fundacao abertura verificar --projeto <p>
   ```
- Fechar um item é uma ficha nova, sem ele, pelo mesmo caminho. Ficha vencida, recusada ou ausente fecha tudo, sem
  voltar à anterior, que pode ser mais aberta. A caixa de entrada não é autoritativa: no Ubuntu, vale a área do
  titular.

**Trava do banco** (`state/banco.trava`; o banco nunca é aberto pelo Windows e pelo Ubuntu ao mesmo tempo): o porteiro
grava o marcador (lado `ubuntu`) do começo ao fim da sessão do projeto, renova-o a cada 30 s e o tira ao sair. O kit do
Windows recusa abrir o banco com o marcador do outro lado, vivo, velho ou ilegível (`E_BANCO_TRAVADO`, código 2):
feche as sessões do Ubuntu antes de operar a fundação pelo Windows. `python -m fundacao banco situacao` mostra o
marcador sem abrir o banco e diz se alguma distribuição do WSL está em execução. Marcador velho (sem renovação há mais
de 120 s, como o de um Ubuntu desligado à força) sai sozinho, na abertura do banco para escrita, só se for do Ubuntu,
deste computador e NENHUMA distribuição do WSL estiver em execução (`wsl.exe -l --running -q`); o evento
`banco_marcador_velho_liberado` fica no histórico e um aviso sai no stderr. Em qualquer dúvida (WSL ligado, `wsl.exe`
ausente ou com erro, outro host, marcador recente ou ilegível) não sai: o titular, com as sessões do Ubuntu fechadas,
roda `python -m fundacao banco destravar --confirmar`, que recusa o marcador ainda vivo. O comando pronto leva a raiz
entre aspas duplas; se a raiz tem `$`, crase, `!`, aspas duplas (também as tipográficas), barra invertida dobrada ou no
fim, ou caractere invisível ou de controle, o comando não é montado, e a mensagem diz que ele ficou de fora e que se
escreve à mão (`core/trava_banco.py:126-142`; a mesma conferência do `manutencao`,
`core/comando_titular.py:citar_raiz`). Limite: os comandos curtos do Windows não gravam marcador (a trava de manutenção
cobre a cópia e a atualização), e quem grava `state/` forja ou apaga o marcador: é guarda-corpo contra o engano, não
barreira.
