# Revisão de lote — <lote> — rodada <1 ou 2> de no máximo 2

> Modelo do revisor de um lote de implementação e da resposta do autor. A rubrica de seis critérios com nota 0 a 2 e
> veredito por regra é ideia do learn-harness-engineering (github.com/walkinglabs/learn-harness-engineering, MIT,
> commit `a9342ff`, `docs/en/resources/templates/evaluator-rubric.md`); a resposta do autor em quatro categorias e a
> lista de assentados são ideia do elephant-goldfish-model (github.com/google/elephant-goldfish-model, Apache-2.0,
> commit `67353fc`). As duas vêm reescritas com palavras próprias: Nenhum texto copiado (`AVISOS-DE-TERCEIROS.md`).
> O revisor só lê, roda só os testes do lote, um de cada vez, e não re-delega: a mensagem final é a entrega.

Lote: | Worktree: | Base e head: | Passagem do autor: | Item do escopo:
Risco do lote (classe e arquivo que a define, de `scripts/risco_do_lote.py`): | Rodada:

## Nota por critério
Dê nota 0, 1 ou 2 a cada um, com a evidência: `arquivo:linha`, comando ou a linha final do unittest que o revisor rodou.

| Critério | 0 | 1 | 2 |
|---|---|---|---|
| C1 Correção | não faz o que o item pede, ou quebra outro | faz em parte | faz, com caso de borda do item testado |
| C2 Verificação | sem teste ou sem a linha final do unittest | teste sem prova de que falhava antes, ou faltou obrigatório (o de nome igual ao arquivo; test_fronteiras_codigo no kit; test_revisao_seguranca_177c_atualizador nos scripts) | teste que falhava antes e passa depois; obrigatórios rodados; saída colada |
| C3 Escopo | mexeu fora do lote, ou enfraqueceu teste (apagou, pulou, afrouxou asserção, ampliou prazo ou exceção) | arquivo a mais, sem efeito | só os arquivos do lote |
| C4 Repetição | depende de carga, relógio, rede ou ordem | testes do Linux não listados | passa de novo; testes do Linux escritos e listados |
| C5 Manutenção | passou de 350 linhas no kit, ou duplicou lógica | FINALIDADE não listada, ou chamadores_abertos com saída | limpo |
| C6 Passagem | sem passagem | sem SHA-256 ou sem "real x simulado" | completa, com o que não foi feito e as armadilhas novas |

Defeitos (um por linha): gravidade (alta = segurança · média · baixa) · `arquivo:linha` · prova · correção.

## Veredito, pela regra, não por opinião
- **Bloquear:** C1, C2 ou C3 = 0, ou defeito alto (de segurança: vai também à revisão de segurança final).
- **Revisar:** sem Bloquear, e algum de C4 a C6 = 0, ou C1, C2 ou C3 = 1, ou defeito médio.
- **Aceitar:** C1, C2 e C3 = 2, nenhum 0 e só defeitos baixos. Os baixos e as notas 1 de C4 a C6 viram correções
  exigidas: o autor corrige e o coordenador confere o diff contra a lista, sem nova rodada de revisão.

Seguimento. Evidência que falta: | Correções exigidas (numeradas): | Gatilho da próxima revisão:

## Quantos revisores e quantas rodadas
A classe sai pelo pior arquivo do diff (`scripts/risco_do_lote.py`), não pelo lote como ele parece. A pasta
`ferramentas-liberacao/` não está em repositório Git: o script não mede, e um lote só dessa pasta é Alto, à mão.
Se o diff muda comando que o titular cola (UAC, sudo), permissão ou limite declarado, rode o script com `--muda-limite`:
sem a opção, um lote só de texto sai Baixo, com um revisor. Dos que não são `.md` nem `.txt`, `.json`, sem extensão,
`.pyw` e `.pyc` saem Médio; script de shell (`.ps1`, `.sh`) e o pacote de `entrega/dist/`, Alto.

| Classe | Revisores | Modelo e esforço |
|---|---|---|
| Baixo | 1 | Sonnet, esforço alto |
| Médio | 2 | Opus, esforço alto |
| Alto | 2 | Opus, esforço alto; um com foco em segurança |

Teto: no máximo 2 rodadas por lote. Na 2ª, o revisor confere só as correções exigidas, os defeitos da 1ª e as contestações;
tema novo só se for defeito alto. Depois da 2ª com Revisar ou Bloquear, o coordenador não abre 3ª rodada automática: o
coordenador decide (corrige ele, adia, ou leva ao titular se custar).

## Resposta do autor (o coordenador, antes da rodada seguinte)
Cada defeito recebe uma só resposta. A gravidade não muda na resposta: quem a muda é o revisor, na rodada seguinte.

| Resposta | Quando | O que escrever |
|---|---|---|
| CONTESTA | o defeito não existe ou já está tratado | `arquivo:linha` que o revisor podia ler; prova que só o autor tem não vale |
| LEVA AO TITULAR | a prova ou a escolha está fora do alcance do revisor (senha, custo, dado dele) | item da folha, em frase de leigo, com a ação e o comando pronto |
| CORRIGE | o defeito existe | o que mudou e o teste que o cobre |
| ANOTA | detalhe menor, sem correção agora | por que fica e onde fica anotado |

Contestação sem evidência que se confira vira CORRIGE ou LEVA AO TITULAR.

**Assentados** (os contestados e os anotados do lote) não reabrem sem evidência nova: linha, comando ou saída que o
revisor ainda não tinha. Defeito dado como corrigido que volta no mesmo ponto reabre: a correção falhou. Defeito novo no
ponto de uma correção, que some quando a correção é desfeita, é vai-e-volta: o laço para e o coordenador decide.

| # | Defeito | Resposta | Evidência | Rodada |
|---|---|---|---|---|
