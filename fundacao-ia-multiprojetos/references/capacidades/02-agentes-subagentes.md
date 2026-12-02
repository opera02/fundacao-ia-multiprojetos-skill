# 02 — Agentes e subagentes: papéis, delegação, paralelismo e revisão

Requisitos: R09, R10, R11. Aula: A10 [Livro p48–51]. Trilha: essencial.

## Objetivo operacional
Dividir trabalho entre executores com responsabilidades distintas e consolidar uma
entrega **atribuída e revisada contra as fontes** — sabendo quando a divisão ajuda e
quando só multiplica mensagens, tempo e consumo.

## Fatos e correções
- Claude Code: subagentes em `.claude/agents/<nome>.md` ou `~/.claude/agents/<nome>.md`;
  `name` e `description` obrigatórios; `tools` opcional (sem ele, herda todas);
  `model` opcional; cada subagente faz suas próprias requisições, que contam nos
  mesmos limites da conta [Verificado 2026-10-18]. Restringir ferramentas no arquivo
  não substitui a autorização de projeto [Livro p49].
- Codex tem subagentes próprios; formatos não são intercambiáveis com os do Claude
  Code [Livro p48] (conferir na versão instalada).
- Custo: sistemas multiagentes podem consumir muitas vezes os tokens de um chat;
  paralelize leitura/amplitude, mantenha cadeias com revisor sequenciais [3.0 R3.4 —
  número citado de fonte secundária, não verificado nesta skill].
- Segundo provedor como verificador independente com rubrica fixa [3.0 R3.5].

## Implementação
1. **Pacote de delegação** por papel: objetivo, arquivos permitidos, papel, limites,
   prazo, orçamento, formato de entrega e **o que fazer quando faltar evidência**
   (registrar ausência, nunca preencher com narrativa plausível) [Livro p48]. Leva também a
   lista de **armadilhas já conhecidas**, copiada na íntegra em cada instrução (cada subagente só
   vê a sua) e acrescida ao longo do trabalho [análise do vibe-coding-toolkit, 21/10/2026].
   O formato de entrega é a **passagem** (`assets/templates/PASSAGEM.md`): arquivos tocados com caminho real e
   SHA-256, o que foi real e o que foi simulado, o que não foi feito e as armadilhas novas, que entram na lista
   acima. O coordenador confere os arquivos e os hashes antes de registrar [Decisão; everything-claude-code,
   proposta 5 — ideia adaptada; caso: na nova execução da E10, a comparação usou um script temporário da sessão e a
   RETOMADA citou outro arquivo].
2. **Papéis didáticos:** extrator (fatos explícitos + referência) · conferente
   (entradas ausentes + motivo) · consolidador (achados compatíveis, mantendo origem) ·
   revisor (confere o relatório **nas fontes originais**, não só no resumo) [Livro p48].
3. **Paralelismo só entre tarefas independentes**, com fontes somente leitura e
   destinos de saída separados; um único responsável pela consolidação [Livro p49–50].
4. **Contrato distingue** ausência de resultado × resultado vazio válido; participante
   bloqueado deixa lacuna identificada, sem marcar o fluxo integral como concluído [Livro p51].
5. **Divergência resolve-se na evidência**, não por votação nem pelo nome mais
   especializado; rodada de correção limitada [Livro p49–50].
6. Registre `run_id`, papel, provedor, entradas, saídas e vínculo das afirmações às fontes.
7. **Tarefa de código** [Decisão; ponytail, P3 — ideia adaptada]: o pacote de delegação cita a regra de
   `references/codigo-enxuto.md` §1. Com o campo `regras_codigo` do projeto ligado, o hook `assets/hooks/regras_codigo.py`
   a entrega a cada subagente; sem o campo, copie o §1 na instrução, porque o subagente não vê a conversa. A passagem
   diz o que ficou sem fazer ou sem conferir. No fechamento do lote, o coordenador roda
   `python <skill>/scripts/chamadores_abertos.py --repositorio <worktree> --base <ref>` para achar a definição
   removida que ainda é chamada.
8. **Revisão de lote** [Decisão 1.7.12; ideias adaptadas do learn-harness-engineering, do elephant-goldfish-model e do
   everything-claude-code, sem texto copiado]: o lote fechado é revisado pelo modelo `assets/templates/REVISAO-LOTE.md`,
   com seis critérios (correção, verificação, escopo, repetição, manutenção e passagem), nota 0, 1 ou 2 com a evidência
   de cada nota, e veredito por regra fixa (Bloquear, Revisar ou Aceitar), não por opinião. O coordenador classifica o
   risco pelo pior arquivo do diff, com `python <skill>/scripts/risco_do_lote.py --repositorio <worktree> --base <sha>
   [--head <sha>]`: Baixo, um revisor; Médio ou Alto, dois revisores independentes (no Alto, um com foco em segurança).
   O script não lê o conteúdo do arquivo: um texto que muda comando que o titular cola (UAC, sudo), permissão ou limite
   declarado sai Baixo se você não passar `--muda-limite`, que sobe a Alto o que sairia Baixo (só dois textos já saem
   Alto sozinhos: `references/seguranca-isolamento.md` e `assets/templates/AGENTS-RAIZ.md`). Passe a opção sempre que o
   diff mexer num texto assim. Só `.md` e `.txt` fora do kit são Baixo (no kit, só `.md`), e o `test_*.py` novo também
   (`risco_do_lote.py:126-128`, fora das pastas que já são Alto); `.json`, `.jsonl` e `.csv` (manifesto de plugin,
   `.mcp.json`, `hooks.json`), arquivo sem extensão, `.pyw`, `.pyc` e o que o script não conhece saem Médio;
   `entrega/dist/` e o pacote (`.zip`, `.skill`) saem Alto.
   Risco médio e alto seguem com dois revisores porque um só deixaria passar defeito: no lote A da 1.7.10, com um
   revisor só, 6 a 9 dos 15 defeitos médios teriam passado [Medido em 10/11/2026, leitura retroativa, sem juiz
   independente]. A pasta `ferramentas-liberacao/` não está em repositório Git e o script não a mede: lote só dela é
   Alto, à mão. Teto de 2 rodadas por lote: na 2ª o revisor confere só as correções exigidas, os defeitos da 1ª e as
   contestações; depois da 2ª com Revisar ou Bloquear não abre 3ª rodada automática, e o coordenador decide (corrige
   ele, adia, ou leva ao titular se custar). Antes da rodada seguinte o coordenador responde a cada defeito com uma só
   categoria: CONTESTA (cita `arquivo:linha` que o revisor podia ler), LEVA AO TITULAR (a prova está fora do alcance do
   revisor; vira item da folha), CORRIGE ou ANOTA (detalhe menor, sem correção). A gravidade não muda na resposta, e
   contestação sem evidência que se confira vira CORRIGE ou LEVA AO TITULAR. Os contestados e os anotados ficam numa
   lista de assentados que não reabre sem evidência nova; defeito corrigido que volta no mesmo ponto reabre (a correção
   falhou), e defeito novo no ponto de uma correção, que some quando ela é desfeita, é vai-e-volta: o laço para.
   Contrato de conclusão: a mensagem final do revisor e do executor é a entrega; quem recebeu a tarefa não a re-delega;
   estouro do teto é decisão do coordenador, não rodada nova.

## Paralelismo em ondas: quem escreve, quem lê
[Decisão; análise do vibe-coding-toolkit, 21/10/2026 — regra de ondas do toolkit, adaptada.] Antes de rodar
tarefas ao mesmo tempo, cada uma declara três coisas:
- **Arquivos:** os caminhos exatos que cria ou altera (na dúvida, liste mais, nunca menos);
- **Depende de:** as tarefas cuja saída usa, ou "nenhuma";
- **Recursos:** o que é compartilhado e muda — na fundação, `state/state.sqlite` (nunca aberto pelo Windows e
  pelo WSL ao mesmo tempo), a `RETOMADA.md`, `registry/requisitos.csv`, a pasta de backups, o índice do Git,
  portas e pastas temporárias.

Regras:
1. Duas tarefas entram na mesma onda só se nenhuma depende da outra (nem por uma terceira), os arquivos não se
   repetem e os recursos que mudam são independentes. Declaração faltando ou duvidosa = a tarefa depende de
   todas as anteriores e roda em série. Arquivo em comum, mesmo em trechos diferentes, separa as tarefas.
2. Um escritor por arquivo. RETOMADA, matriz, evidências e commits ficam com o coordenador: um commit por
   tarefa, na ordem da onda, conferindo o HEAD na hora; executor não faz commit. Duas sessões na mesma árvore
   Git dividem o índice — um `git add -A` de uma leva os arquivos da outra.
3. Revisor só lê; a correção volta para quem escreveu. Verificação que grava (porta, banco de ensaio, pasta de
   saída) precisa de recurso próprio ou roda em série.
4. Agente que falhou: confirmar que parou antes de assumir os arquivos dele, inspecionar o que ficou pela metade
   e retomar do ponto conferido; não repetir a mesma tentativa sem evidência nova.

## Verificação
| Caso | Esperado |
|---|---|
| Defeitos plantados (afirmação sem fonte; data de emissão usada como data do evento) | revisor encontra ambos, com arquivo, trecho e correção [Livro p49] |
| Paralelismo | horários/eventos de início e fim com sobreposição real (dois arquivos no fim não provam) [Livro p50] |
| Duas tarefas que gravam no mesmo banco ou arquivo | rodam em série (ou com recurso isolado), e o registro mostra a ordem |
| Saída incompleta / executor indisponível | consolidado não esconde a falta |
| Passagem que cita arquivo ausente, da pasta temporária da sessão ou com SHA-256 diferente do disco | o coordenador não registra e devolve ao executor |
| Lote com Revisar ou Bloquear na 2ª rodada | não abre 3ª rodada automática; o coordenador decide e registra |
| Fonte de outro projeto | negativa antes da leitura |
| Gabarito do teste | fica fora do contexto do revisor |
| Utilidade | comparação com versão sequencial equivalente (tempo, tentativas, defeitos); sem ganho → fluxo simples [Livro p50] |

## Critério de aceite
Entrega atribuída; defeitos conhecidos detectados; pendências visíveis. A revisão
humana de entrega jurídica é marco próprio e nunca é registrada como feita por agente
[Livro p50].

## Antipadrões
"Squad" no arquivo tratado como coordenação executável; agentes sobrescrevendo o
mesmo arquivo; revisor que repete o texto sem localizar fontes; debate sem limite;
inventar retorno de subagente ausente [Livro p48–51].

## Com o kit
O `Coordinator` executa etapas independentes e consolida por dependências; papéis
são *handlers* com contratos próprios. Exemplo de agente revisor do livro (formato
Claude Code) [Livro p49]: nome `revisor-evidencias`, ferramentas `Read, Glob, Grep`,
instrução de localizar suporte para cada afirmação e indicar ausência, contradição
e troca de significado, sem alterar fontes.
