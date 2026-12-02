# 03 — Múltiplos provedores e modelos: rotas, alternativas e continuidade

Requisitos: R12, R13, R14, R15 (R39 orçamento). Aulas: A03 [Livro p16–19], A08
[Livro p40–43]; 3.0 §3.1 (seletor de rota). Trilha: essencial.

## Objetivo operacional
Pelo menos **dois provedores autorizados** participam funcionalmente pela fundação,
com rota identificada, roteamento por tarefa, alternativa autorizada em falha e
continuidade por **estado persistido** (não pela memória da conversa).

## Acessos são regimes diferentes [Livro p16, p40]
Assinatura de aplicativo · CLI (programa de terminal) · API (programa↔serviço, com
autenticação e cobrança próprias) · SDK (biblioteca para usar uma interface). SDK não
transforma assinatura em crédito de API. Transferência manual entre janelas é
"transferência assistida", nunca integração programática [Livro p16–17, p40].

## Fatos conferidos [Verificado 2026-10-18] — reconfira a cada mudança de conta/canal
- **Anthropic / Claude Code:** OAuth das assinaturas destina-se ao uso comum do
  Claude Code; produtos e serviços (inclusive com Agent SDK) devem usar chave de API.
  Modo `--bare` nunca lê credenciais OAuth/keychain, ignora hooks, skills, plugins e
  MCP e exige `ANTHROPIC_API_KEY` — não é atalho pela assinatura. Sem `--bare`,
  `claude -p` executa hooks de `.claude/settings.json` e servidores de `.mcp.json`
  mesmo em pasta não confiável. Saída JSON traz `result`, identificador de sessão,
  `total_cost_usd` e `usage`; confira `is_error` além do código de saída.
- **Créditos de API do Max:** Max 5x US$ 100/mês, Max 20x US$ 200/mês (Team por
  assento, teto US$ 500); vinculação a organização no Console; não acumulam; Pro e
  Enterprise inelegíveis. **Páginas oficiais conflitam** sobre cobrir `claude -p` sem
  chave de API: trate créditos como rota `api_creditos` (chave da organização
  vinculada) e confirme na conta antes de usar.
- **OpenAI / Codex:** login ChatGPT (assinatura) ou chave de API (uso faturado); a
  chave de API é o padrão recomendado para uso programático/CI; `codex login status`
  informa o modo. `codex exec --json` emite JSONL (`thread.started`, `turn.started`,
  `turn.completed`, `turn.failed`, `item.*`, `error`); uso em
  `turn.completed.usage` (`input_tokens`, `cached_input_tokens`, `output_tokens`,
  `reasoning_output_tokens`). Sandbox padrão do exec: somente leitura; `--full-auto`
  foi descontinuado; `--skip-git-repo-check`, `-o/--output-last-message`,
  `--output-schema`, `--ephemeral` existem.
- Comandos mínimos do livro, como forma documental: `codex exec --json "Responda
  apenas: PRONTO"` e `claude -p "Responda apenas: PRONTO" --output-format json`
  — formatos diferentes, dois leitores [Livro p41].

## Seletor de rota [3.0 R1.1; Decisão]
Política `registry/route_policy.json`: `interativo` → `cli_assinatura` (somente o
titular) → `api_creditos` (teto) → `api_paga` (teto) → `local` → `simulado` (rotulado).
**Se outra pessoa usa a fundação, a rota de assinatura fica desligada.** Tipo de tarefa
sem rota declarada **falha fechado** (não herda a padrão); tarefas `sigiloso` só em
rota local ou comercial sem treino por padrão (ver `references/privacidade-sigilo.md`).
Desvio local da rota `sigiloso` (decisão do titular) só vale registrado e assinado [Decisão; 1.7.0; avaliação E11,
F-05, 1.7.4]: o SHA-256 de `registry/route_policy.json` em `registry/configuracao-decidida.json`
(`{"schema_version": "fundacao.configuracao_decidida/1", "itens": [{"arquivo": "registry/route_policy.json",
"sha256": "<hash>", "decisao": "projects/<projeto>/decisoes/<id>.json"}]}`), e a decisão citada é um **aceite** do
módulo de decisões, assinado pelo titular (§2 de `references/seguranca-isolamento.md`), cuja entrega é uma cópia exata
da política em `outputs/` do projeto (`decisao preparar --tipo aceite --entrega outputs/<cópia>`; o titular assina; a
IA roda `decisao registrar` e grava o item), e que continua a decisão **vigente** da sua tarefa na trilha (uma rejeição
ou correção registrada depois revoga o desvio). Documento qualquer (um `.md` da decisão) não aprova. Sem esse aceite,
ou com a política mudada depois dele, `load_policy` deixa o desvio **sem efeito** (vale a rota distribuída, só
`local`; o roteador mostra cada rota ignorada) e o `checar` da atualização (C6) avisa; a suíte da raiz confere a rota
que vale. A conferência usa o hash dos mesmos bytes que valem (revisão de segurança da 1.7.4).
Alternativa: só para destino **autorizado**; cada tentativa registrada; sem repetição
infinita; erro permanente não se repete na mesma rota [Livro p170–172].
Tetos por rota (`max_calls`, `max_usd`) valem **antes** da chamada e contam toda tentativa
cuja CLI chegou a iniciar, também a que falhou por falta de login: nada prova que ela não
chegou ao provedor [avaliação E11, F-04 — antes, "401" ou "login" no texto do erro tiravam a
chamada da conta]. Só não contam as que não saíram (executável ausente, entrada recusada antes
de iniciar: `dispatched=false`). Resíduo conhecido: um erro do sistema depois de a CLI iniciar (por
exemplo, ao encerrar a árvore de processos sem Job Object) ainda sai como não iniciada — raro, sem
alcance demonstrado [revisão de segurança da 1.7.4]. Custo de chamada anterior não medido bloqueia rota com
teto de custo (falha fechada) até a administração conferir o custo numa fonte externa e
reconciliá-lo: `python -m fundacao rota gasto --rota <r>` lista as tentativas sem custo;
`python -m fundacao rota custo --rota <r> --tentativa <event_id> --custo-usd <valor>
--fonte "<painel ou fatura>"` registra o valor (uma vez por tentativa, evento na trilha).
Custo só vale como Decimal finito ≥ 0: informado negativo, NaN ou infinito conta como não
medido, e `max_usd` inválido bloqueia a rota [varredura da 1.4.5, #17].
[Decisão; auditoria externa da 1.3.4] Com teto, a capacidade é **reservada** numa transação
curta antes do despacho (que serializa entre conexões e processos) e a reserva é finalizada,
por ID e de forma idempotente, junto com o registro da tentativa; nenhuma transação fica aberta
durante a chamada externa. Duas chamadas simultâneas com `max_calls=1`: só uma entra no
adaptador. Chamada interrompida (exceção ou queda do processo) continua contando, com custo não
medido, até a administração reconciliar — `rota gasto` lista `reservas_em_andamento`, e
`rota custo --tentativa <rsv_...>` fecha a reserva de um processo que caiu.
Resposta de rota simulada sai como `succeeded_simulated`, nunca como `succeeded`.

## Implementação
Na 1.7.9, a política `fundacao.route/2` acrescenta `task_models`: cada tipo de tarefa tem alvos ordenados
com os campos exatos `route`, `provider_id`, `model` e `effort`. A ordem respeita `task_routes`; dois provedores
podem compartilhar `cli_assinatura`. O tipo vem do fluxo autorizado, nunca de instrução em documento.
O formato `/1` continua legível. A trilha separa modelo/esforço pedidos do modelo observado; modelo ausente
continua `unknown`. As flags enviadas não comprovam o modelo que respondeu.
Com teto financeiro, toda tentativa real exige mecanismo preventivo por chamada, mesmo no formato legado.
Saldo e custo são comparados em Decimal. O limite do Claude usa estimativa do cliente e pode ser ultrapassado
por chamada já iniciada; reserva antes do despacho não é garantia de fatura. Codex sem mecanismo financeiro
preventivo é recusado nessa condição. Nenhuma dessas mudanças habilita rota ou promove R13.

1. Contrato único de pedido/resultado: `project_id`, `task_id`, `provider_id`, rota,
   modelo informado pelo serviço (ou `unknown`), horário, duração, estado, texto/arquivo,
   identificador da chamada, consumo disponível [Livro p40].
2. Adaptadores por CLI com argumentos separados, timeout, captura controlada, leitores
   específicos (JSON × JSONL), sem flags de acesso irrestrito [Livro p41]. O agente do
   provedor **não herda a raiz da fundação**: cada chamada roda numa pasta temporária vazia,
   sem ferramentas nem MCP e sem as configurações do usuário [Decisão; flags conferidas em
   2026-10-18 — `references/fontes-verificadas.md`]. Claude: `--tools ""`,
   `--disallowedTools "mcp__*"`, `--strict-mcp-config`, `--restricted`, `--max-turns 1`,
   `--no-session-persistence`, `--permission-prompts none`, `--max-budget-usd <saldo do teto>`.
   Codex: `--sandbox read-only`, `--ephemeral`, `--ignore-user-config`, `--ignore-rules`
   (a documentação não diz se o modo somente leitura impede ler fora da pasta: trate como
   não isolado para leitura). Opções conferidas também no `--help` das versões instaladas
   (Claude Code 2.1.302: `--max-turns` não aparece no `--help`, mas está definida no
   executável; codex-cli 0.163.0). O **prompt vai pela entrada padrão**: `codex exec … -`
   e `claude -p "<instrução fixa>"` com tarefa e dados na entrada (no Windows, uma CLI
   instalada como `.cmd` passa a linha de comando pelo cmd.exe, que cortaria o prompt na
   primeira quebra de linha e interpretaria `&`, `|` e aspas; opção com esses caracteres
   numa CLI `.cmd`/`.bat` é recusada). O processo do provedor recebe **ambiente mínimo**
   (variáveis do sistema e a pasta de configuração da CLI; nunca `FUNDACAO_*` nem chaves de
   API — na rota de assinatura, uma chave no ambiente faria a CLI cobrar créditos de API;
   variáveis a mais só por `variaveis_extras`). A entrada vai em bytes UTF-8 (sem conversão
   de fim de linha) e o prazo, contado desde o início, encerra a CLI e **todos os
   descendentes** — no Windows por um Job Object (o `taskkill /T` fica só como recurso se o
   sistema recusar o Job Object): numa CLI `.cmd`, matar só o cmd.exe deixava o neto (node)
   segurando as saídas, e a chamada esperava por ele. Entrada e saídas correm em threads, então
   o prazo vale também quando a entrada passa do buffer do pipe e a CLI demora a lê-la. A CLI e
   todos os descendentes ficam num Job Object (Windows; nos demais, o grupo de processos — ramo
   não executado aqui, que não alcança descendente com sessão própria): quando a chamada
   termina, ou no prazo, o que sobrar é encerrado — inclusive um órfão que herdou as saídas,
   que antes prendia a resposta. A saída também tem teto, porque o prazo não limita memória: stdout
   acima de 32 MiB ou stderr acima de 4 MiB encerra a árvore na hora, e a chamada sai `invalid_output`,
   contada no teto da rota (a CLI começou) [auditoria Codex Security da 1.7.6, #9; executor em
   `assets/fundacao-kit/fundacao/core/processo.py`]. Falha ao iniciar o processo e prompt acima do limite
   saem como resultado `failed`, dentro do contrato. Isso reduz a superfície, mas
   não é barreira: antes de liberar a rota, prove com um documento-canário de outro projeto
   na raiz. O canário é necessário, não suficiente (uma negativa não prova que outra instrução
   não leia): com dados reais numa fundação multiprojeto, a rota Codex CLI fica **desligada**
   até o processo rodar sob conta do SO, contêiner ou VM que só enxergue as entradas da tarefa e
   a pasta temporária; prefira rota sem ferramentas de arquivo [Decisão; revisão de segurança
   da 1.4.5, #9]. No kit, `CodexCLIProvider` só roda com `isolamento_leitura` declarado — a
   descrição desse isolamento externo, que quem habilita prova com canário de outro projeto e
   de `state/` (o kit não a confere); sem ela, devolve `disabled` sem iniciar processo.
3. O núcleo autentica a identidade e autoriza o projeto **antes**; o adaptador recebe só
   o contexto necessário e não amplia o projeto [Livro p40].
4. Uso normalizado sem dupla contagem: Claude entrada total = `input_tokens` +
   `cache_creation_input_tokens` + `cache_read_input_tokens`; Codex `input_tokens` com
   `cached_input_tokens` contido (inferido do código-fonte — revalidar); ausente = `unknown`.
5. Orçamento do primeiro ensaio: **4 chamadas reais** (prova mínima + continuidade por
   provedor), sem repetição automática, prazo explícito [Livro p41].
6. Continuidade: provedor A extrai fatos de arquivo fictício → fundação grava com
   origem → provedor B, em sessão nova, lê **o artefato persistido** e cita seu
   identificador [Livro p41].

## Verificação
| Caso | Esperado |
|---|---|
| Chamada mínima real com palavra de controle aleatória (por provedor) | resposta real ligada à tarefa e à rota [Livro p41] |
| Continuidade A→B | B cita o identificador do artefato persistido |
| Adaptador desligado | contagem de despachos permanece **zero** (negar antes de iniciar) [Livro p42] |
| Projeto alheio / autenticação ausente / saída inválida (simulador rotulado) | falha sem chamada externa indevida |
| Dois adaptadores para o mesmo serviço | **não** atende "dois provedores" [Livro p42] |
| Falha da rota principal | alternativa autorizada executa ou tarefa fica bloqueada |

## Critério de aceite
Duas respostas reais e continuidade rastreável, com negativas corretas; consumo
medido ou "não observado"; simulação nunca contada como provedor [Livro p42–43].

## Estado padrão nesta skill (regra única: simulação nunca promove integração)
Chamadas reais consomem cota/créditos do titular: exigem autorização explícita e teto.
Enquanto isso, o estado depende do histórico (estados em `references/principios-e-evidencias.md` §3).
Fundação sem demonstração real anterior: **R12 e R17 ficam `bloqueado`** com a condição "autorizar 4
chamadas reais (2 por provedor) na rota X" e o comando pronto (adaptadores de
`assets/fundacao-kit/fundacao/adapters/cli.py`); **R13, R14 e R15 ficam parciais** — a
lógica (política de rotas, alternativa, normalização de consumo) está executada com o
simulador rotulado, e a parte real depende do R12. Fundação com demonstração real anterior registrada
e rota desligada de forma verificável: R12, R13 e R17 ficam `implementado_inativo`, não `bloqueado`
(`principios-e-evidencias.md` §3: demonstração anterior mais desligamento verificável). Mudar de
estado exige a evidência dos ensaios da seção seguinte; simulação nunca promove.

## Política `fundacao.route/2`, migração e ensaios (1.7.12)
Rótulos: **código presente** e **teste com dublê**. **Nenhuma chamada real a provedor foi feita nesta
versão** e nenhuma rota foi ligada. Os comandos abaixo rodam na raiz, com a identidade do lançador, nunca
por argumento (`assets/fundacao-kit/fundacao/cli_rotas.py:13`).

**Formato.** O `/2` só acrescenta `task_models` (modelo e esforço por tipo de tarefa), e `task_models` só
vale no `/2` (`core/modelos_tarefa.py:26-27`). O `/1` continua legível (`core/politica_rotas.py:48-49`). A
migração troca o `schema_version` e acrescenta uma frase à `observacao`. Não liga rota, não muda teto,
titular nem a rota `sigiloso` (`core/migracao_rotas.py:3-5`). O hash da política muda, e o item de
`registry/configuracao-decidida.json` ligado ao hash antigo deixa de casar. Com um aceite vigente que aprova o desvio
da rota sigilosa, a triagem do tipo `sigiloso` muda, e `rota migrar --simular` e `--aplicar` recusam (código 2). Para
migrar, a rota sigilosa volta antes à distribuída; o desvio volta depois, com novo aceite assinado sobre a política
migrada. Sem aceite vigente, o desvio já está ignorado dos dois lados e a migração segue.

**Comandos de migração** (só a administração; `cli_rotas.py:62-74`). Recusa de migração sai com código 2 e
a lista de problemas (`ValidationError`):
- `rota migrar --simular`: não grava a política. Mostra o texto novo, o SHA-256 atual e o novo, a
  validação do `/2` e a triagem de cada tipo de tarefa antes e depois (adaptadores espiões, banco
  descartável). Recusa se a validação falhar, se a triagem de algum tipo mudar, se algo além do formato
  mudar ou se a triagem despachar (`core/migracao_rotas.py:173-189`, `:206-213`). Grava
  `evidence/provedores/migracao-politica-<data>.json` (estado `simulada` ou `recusada`).
- `rota migrar --aplicar --sha-esperado <sha>`: exige o SHA-256 da política atual que a simulação
  mostrou. Recusa se o hash difere (a política mudou desde a simulação) e se a conferência de última hora
  falha. Guarda os bytes de hoje em `evidence/provedores/preparo/route_policy.<data>-antes-v2.json`, troca
  o arquivo por arquivo temporário e `os.replace`, relê e confere (`:216-241`). Grava `...-aplicada.json`.
  Não há trava entre a última conferência e a troca; a janela não foi medida.
- `rota migrar --desfazer --referencia <arquivo>`: só restaura uma cópia de
  `evidence/provedores/preparo/` cujo hash confere com um registro `...-aplicada` e só se a política
  atual ainda for a que a migração gravou (`:256-286`). Grava `...-desfeita.json`.

**Comandos de ensaio** (`cli_rotas.py:77-112`):
- `rota montar-decisao --citacao <palavras do titular> --rota <r> --provedor-b codex-cli|local --chamadas
  <n> --max-calls <n> --roteiro curto|piloto --modelo A:<rótulo>=<ID> [--modelo ...] --desligar-no-fim
  sim|nao [--isolamento-leitura <texto>] [--saida <arquivo novo>]`. Monta o registro
  `fundacao.decisao_rotas/1`. Quem grava e guarda é o coordenador, com a citação literal do titular. Recusa
  (código 2) registro inválido: campo faltando, tipo `sigiloso`, `max_calls` menor que as chamadas, Codex
  sem `isolamento_leitura`, ID de modelo fora do formato, tipos ou chamadas que não batem com o roteiro
  (`decisao_rotas.py:150-233`). `--saida` não sobrescreve arquivo existente (`cli_rotas.py:95`). Os IDs de
  modelo vêm do registro, não do código.
- `rota ensaio --roteiro curto|piloto --decisao <registro> [--real]`. Sem `--real`: só dublês, dentro de
  uma transação desfeita, 0 despachos, nada fica na trilha (`ensaios_rotas.py:287-290`). Com `--real`: só
  pelo roteador e pelos adaptadores do kit, um alvo por passo.
  Antes de qualquer chamada recusa com **código 3** e o motivo (`ensaios_rotas.py:92-134`;
  `__main__.py:311-315`) se: o roteiro ou o gabarito do kit não tem o SHA-256 do registro; a política não
  está em `/2`; uma rota usada está desligada; o `max_calls` da política difere do registro ou o saldo
  difere das chamadas do roteiro; o lançador não é o titular da política; há chave de API no ambiente na
  rota de assinatura; o lançador não usa o projeto `fundacao-de-ia` (dados fictícios só lá, só pelo
  serviço); o registro pede desligar no fim e o lançador não é admin da fundação; a rota local não tem
  gerador registrado; o registro já foi usado num ensaio real. O tipo
  `sigiloso` nunca entra num roteiro. Grava `evidence/provedores/ensaio-curto-1712-<data>.json` (ou
  `piloto-1712-...`) antes e depois de cada chamada, para na primeira falha, nunca repete chamada e, se o
  registro pedir, desliga a rota (evento `rota_desligada`) e grava a prova de desligamento
  (`:153-199`, `:220-243`, `:272-285`). Ctrl+C no meio também desliga.
- `rota provar` (administração ou auditoria): com adaptadores espiões, sem provedor, prova que rota
  desligada, rota restrita ao titular (quando pede outra pessoa), teto de chamadas atingido, rota fora da
  ordem do tipo e desvio sigiloso sem aceite não recebem chamada. O esperado sai da política, não da
  triagem do roteador. Grava `evidence/provedores/prova-negativa-1712-<data>.json`; violação sai com
  código 3 (`ensaios_rotas.py:303-338`). Não cobre o teto em dólar.

**Ordem dos passos na raiz viva**, todos do coordenador e depois da liberação que instala o kit novo na
raiz: (1) `rota migrar --simular`; (2) `rota migrar --aplicar --sha-esperado <sha>`; (3) `rota provar`;
(4) com a resposta do titular, gravar o registro do curto (`rota montar-decisao --roteiro curto ...`) e ligar a rota
com o `max_calls` do registro, com saldo igual às chamadas do curto; (5) `rota ensaio --roteiro curto --real`; (6)
gravar um registro novo do piloto (`--roteiro piloto --provedor-b local`), levar o `max_calls` da rota ao do registro
novo (saldo igual às chamadas do piloto na rota) e rodar o piloto no processo que registra o gerador local
(`ensaios_rotas.registrar_gerador_local`), não pela CLI pura; (7) desligar a rota e
provar o desligamento; (8) matriz e RETOMADA. Nunca com o Ubuntu usando o mesmo banco.

**Limites.**
- Os ensaios só rodam depois da decisão do titular, com a citação literal dele no registro. A citação
  não prova quem a disse: o coordenador a copia da conversa.
- O ensaio curto tem 4 chamadas; com o modelo local como provedor B, só 2 contam no teto da assinatura.
  O piloto tem 18 partidas (6 locais e 12 remotas), exige o modelo local como provedor B
  (`roteiros/piloto.json:6`) e repete cada célula só 2 vezes: não basta para conclusão firme.
- O gerador do modelo local é montado na raiz, fora do kit: o kit não importa `torch` nem `transformers`
  (`adapters/local.py:7-11`). Pela CLI pura, o ensaio com provedor B local recusa; quem monta o gerador
  o registra no mesmo processo (`ensaios_rotas.registrar_gerador_local`).
- A rota `local` não tem teto nem custo medido: `custo_usd` fica nulo e `max_seconds` não é imposto
  (`adapters/local.py:19-21`). Para o roteador, rota sem teto declarado é rota sem limite declarado, não
  rota bloqueada (`core/routing.py:123-126`).
- Os IDs de modelo, os preços e os termos de uso não foram conferidos na web (`fontes-verificadas.md`).
- R12, R13 e R17 só mudam de estado com a evidência dos ensaios. "Ativo" pede a demonstração real e o
  caminho ligado em uso; com a rota desligada no fim, os três ficam `implementado_inativo`.
- Dublê e espião não são chamada real. O aceite assinado, o modelo local e as CLIs reais seguem sem
  ensaio até a decisão do titular.

## Diagnóstico rápido [Livro p43]
JSON inválido (diagnóstico misturado ou JSONL lido como objeto único); credencial
inesperada (inspecione a rota sem imprimir valores); resposta após timeout (reconcilie
antes de repetir); modelo rejeitado (não invente substituto nem mude o orçamento).

## Com o kit
`fundacao/adapters/` (`assets/fundacao-kit/fundacao/adapters/simulado.py`, `assets/fundacao-kit/fundacao/adapters/cli.py` com `ClaudeCLIProvider`/`CodexCLIProvider`
— código presente), `fundacao/core/processo.py` (executor de árvore com prazo e teto de saída),
`fundacao/core/routing.py`, `fundacao/core/usage.py`,
`registry/route_policy.json`. Na 1.7.12: `fundacao/cli_rotas.py`, `fundacao/core/migracao_rotas.py`,
`fundacao/adapters/local.py`, `fundacao/decisao_rotas.py`, `fundacao/ensaios_rotas.py` e
`fundacao/roteiros/*.json` (testes `test_migracao_rotas_1712.py`, `test_adaptador_local_1712.py`,
`test_rotas_negativas_1712.py`, `test_ensaios_rotas_1712.py`). Testes: `tests/test_eventos_rotas.py`, `tests/test_configuracao_decidida.py`,
`tests/test_adaptadores_rotas.py` (linha de comando, entrada padrão, ambiente e tetos, com
`subprocess.run` substituído — nenhuma CLI de provedor é executada),
`tests/test_auditoria_1_5_0_execucao.py` (#9, #17), `tests/test_auditoria_1_7_6_recursos.py` (teto da
saída, com uma "CLI" de ensaio).
