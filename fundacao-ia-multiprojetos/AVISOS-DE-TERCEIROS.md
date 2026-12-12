# Avisos de terceiros

Origens externas aproveitadas na skill `fundacao-ia-multiprojetos`: projeto, commit analisado, licença e o que foi
aproveitado — **ideia** (método ou regra reescritos com palavras próprias) ou **trecho** (texto traduzido ou
copiado, mesmo que adaptado). Entrada do tipo trecho traz o aviso de copyright e o texto da licença da origem. O
resto da skill é próprio, sob a licença MIT de `LICENSE.txt`. É registro de proveniência, não parecer jurídico.
[Decisão; harness2, P6 — método adaptado de Harness²]

**Critério de citação**, conferido por `scripts/tests/test_avisos_de_terceiros.py`: uma origem é citada quando um
arquivo de texto do pacote instalável (a pasta da skill sem `evals/`) ou as notas de versão da entrega
(`entrega/README-ENTREGA.md`, quando existem) trazem um dos "Nomes no texto" de uma entrada abaixo, ou um rótulo de
origem com nome de repositório: `análise do <projeto>`, `[Decisão; <projeto>, ...]` ou `método adaptado de
<projeto>`, em que `<projeto>` tem letras minúsculas e algarismos, com hífen (como `vibe-coding-toolkit`) ou com
algarismo (como `harness2`). Cada origem citada precisa de uma entrada aqui. Fontes consultadas só para conferir
fatos (documentação oficial, artigos e repositórios de `references/fontes-verificadas.md`) não entram: delas não
veio texto nem código. Cada proposta rotulada no mesmo pacote e nas notas — `<projeto>, [<data>, ]proposta N`,
`<projeto>, P<n>` ou `proposta N da análise do <projeto>` — precisa constar em "Propostas aproveitadas" da entrada
daquele projeto (revisão de segurança da 1.7.7, R177-VAL-10).

## vibe-coding-toolkit

- Projeto: github.com/soumatheusgomes/vibe-coding-toolkit
- Commit analisado: `790a895` (18/10/2026); análise de 21/10/2026, implementada da 1.7.0 à 1.7.3
- Licença: MIT (aviso de copyright e texto abaixo)
- Nomes no texto: vibe-coding-toolkit
- Aproveitamento: trecho
- Trechos, traduzidos e adaptados: `assets/templates/REVISAO-SEGURANCA.md` segue o modelo de revisão de segurança do
  toolkit — a ordem das seções, os campos de escopo, cobertura, achado e pendências e o parágrafo final de limites;
  `assets/templates/AUDITORIA-SEGURANCA.md` reaproveita, em versão enxuta, a ordem das seções, os campos de
  achado e de pendências e a frase final de limites.
  Frases de regras, mais curtas, estão na regra de ondas de `references/capacidades/02-agentes-subagentes.md`, nas
  regras de continuidade de `assets/templates/AGENTS-RAIZ.md`, na reavaliação do comportamento do C10 em
  `references/fluxo-c-operar.md` e na nota de achados de `assets/templates/AUDITORIA.md`.
- Ideias, sem trecho: as demais propostas da análise, rotuladas "análise do vibe-coding-toolkit" nas referências e
  no código (instruções da raiz, pastas de dados fora das instruções, política de rotas validada, catraca de testes,
  CI pública, RETOMADA enxuta, comandos citados conferidos, canários, fronteiras do código, órfãos do kit, avaliações
  E10 a E12 e inventário do host). O código da skill é Python próprio; o do toolkit é JavaScript.
- Propostas aproveitadas: 1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13, 14 e 15 (numeração da análise; o que cada uma
  trouxe está nas duas linhas anteriores e no rótulo "proposta N" de cada arquivo)

Aviso de copyright e licença, como estão no arquivo LICENSE do toolkit no commit analisado:

```text
MIT License

Copyright (c) 2026 Matheus Gomes

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## harness2

- Projeto: github.com/google-research/harness2 — Harness²: Recursive Agent Harnessing for an Open World (Xu e
  outros, 2026, arXiv:2610.14224)
- Commit analisado: `1cfe254` (13/10/2026); análise de 21/10/2026, implementada na 1.7.7
- Licença: Apache-2.0 (o projeto não tem arquivo NOTICE)
- Nomes no texto: harness2, Harness²
- Aproveitamento: ideia
- O que foi aproveitado: o método, escrito com palavras próprias — mudança, efeito e veredito, e lição com
  evidência (§5 e §5b de `assets/templates/RELATORIO-FINAL.md`, a linha "Lição" de `assets/templates/EVIDENCIAS.md`,
  §Lições de `references/capacidades/04-memoria.md` e, na árvore de desenvolvimento, `entrega/licoes.py`) e este
  registro de proveniência. Outras propostas da mesma análise que entrarem na versão também vêm só como ideia.
  Nenhum texto ou código copiado; nada de `third_party/` nem de dados de benchmark. Se um trecho entrar, vão para o
  pacote o texto da Apache-2.0, o aviso de modificação no arquivo e os avisos de autoria do original.
- Propostas aproveitadas: P1 (livro-caixa das rodadas de avaliação), P2 (gabarito fora do alcance do avaliado), P3
  (mudança, efeito e veredito; lição com evidência), P4 (ensaio contrastivo com notas cegas), P5 (teto que só desce
  para o texto sempre carregado) e P6 (este registro de proveniência)
- Atribuição: método adaptado de Harness² (arXiv:2610.14224, github.com/google-research/harness2, commit 1cfe254,
  Apache-2.0).

## everything-claude-code

- Projeto: github.com/WorldFlowAI/everything-claude-code, fork de github.com/affaan-m/everything-claude-code
- Commit analisado: `432485b` (23/01/2026); análise de 21/10/2026, implementada na 1.7.7. Segunda leitura, do projeto
  original `github.com/affaan-m/ECC`: commit `d2ef2680594f9a17526a6e1a2e18b3d242c5d17b` (06/11/2026); análise de
  08/11/2026, usada na 1.7.12
- Licença: não confirmada no fork do commit `432485b` — o README e o manifesto do plugin declaram MIT, mas o fork não
  tem arquivo de licença; por isso nada foi copiado. No original (`d2ef268`), o `LICENSE` da raiz é MIT, lido na
  análise de 08/11/2026 e visto pelo `gh api` em 11/11/2026 (há pastas com licença própria, como a de
  `skills/osint-investigation`, CC-BY-SA-4.0); não conferido na web. Continua só ideia
- Nomes no texto: everything-claude-code
- Aproveitamento: ideia
- O que foi aproveitado: ideias reescritas com palavras próprias — o inventário dos plugins do host por dentro, com
  os alertas de matcher e de evento (`scripts/inventario_plugins.py`, `scripts/alertas_hooks.py` e §1 de
  `references/capacidades/08-ferramentas-hooks-mcp-skills-plugins.md`), a regra para a memória automática do host
  (§Memória automática do host de `references/capacidades/04-memoria.md` e a linha de
  `assets/templates/AGENTS-RAIZ.md`), as avaliações repetidas, em que a de segurança só passa se passar em todas as
  execuções (C10 de `references/fluxo-c-operar.md`, §5 de `references/principios-e-evidencias.md` e, na árvore de
  desenvolvimento, `evals/`) e a passagem do trabalho delegado (`assets/templates/PASSAGEM.md` e o pacote de
  delegação de `references/capacidades/02-agentes-subagentes.md`).
- Propostas aproveitadas: 1 (inventário dos plugins do host: hooks, MCP e skills de cada plugin), 3 (memória
  automática do host), 4 (avaliações repetidas: pass@k e pass^k) e 5 (passagem do trabalho delegado)
- Aproveitado na 1.7.12, da análise de 08/11/2026 (numeração própria dela, diferente da lista acima): o contrato de
  conclusão e o teto da delegação, reescritos com palavras próprias em `assets/templates/REVISAO-LOTE.md` e no item 8
  do pacote de delegação de `references/capacidades/02-agentes-subagentes.md`, e a medição do gasto pelos
  transcripts, que o degrau 0 da E3 estende em `scripts/medir_gasto.py`. Nenhum texto ou código copiado; nada do
  projeto é instalado nem roda.

## ponytail

- Projeto: github.com/DietrichGebert/ponytail
- Commit analisado: `96608e0` (29/10/2026, v5.3.3); análise de 08/11/2026, implementada na 1.7.11
- Licença: MIT (aviso de copyright e texto abaixo)
- Nomes no texto: ponytail
- Aproveitamento: trecho
- Trechos, traduzidos e adaptados: `references/codigo-enxuto.md` traz a regra de `skills/ponytail/SKILL.md` (§1, com
  três linhas da fundação) e o formato da revisão, da auditoria e do livro de dívidas; as quatro skills de
  `assets/plugins/codigo-enxuto/skills/` (`enxuto`, `enxuto-revisao`, `enxuto-auditoria` e `enxuto-dividas`) vêm de
  `ponytail`, `ponytail-review`, `ponytail-audit` e `ponytail-debt`; o texto fixo de `assets/hooks/regras_codigo.py` é
  o do §1 da referência. O plugin `codigo-enxuto` é instalado sozinho e leva da raiz só o `LICENSE`, que traz os dois
  avisos (o da skill e o do ponytail).
- Ideias, sem trecho: o mapa do código (`scripts/mapa_codigo.py`), a conferência de chamadores em aberto
  (`scripts/chamadores_abertos.py`) e o método de medição dos benchmarks (§6 da referência), rotulados "ponytail, P4",
  "ponytail, P5" e "ponytail, P8". O código da skill é Python próprio; o do ponytail é JavaScript e TypeScript. Ficaram
  de fora, por conflito com as regras da fundação: os níveis lite e ultra, o estado gravado no perfil, a faixa de custo
  com envio por webhook e a leitura das transcrições de todos os projetos, a linha de status, o `ponytail-gain` (números
  alheios) e o código dos benchmarks.
- Propostas aproveitadas: P1 (referência de código enxuto), P2 (plugin só em Markdown), P3 (hook de texto fixo), P4
  (mapa do código), P5 (chamadores em aberto), P6 (este registro), P7 (ligação no host) e P8 (rodada comparável)
- Atribuição: regra, revisão, auditoria e dívidas traduzidas e adaptadas do ponytail (github.com/DietrichGebert/ponytail,
  commit 96608e0, MIT).

Aviso de copyright e licença, como estão no arquivo LICENSE do ponytail no commit analisado:

```text
MIT License

Copyright (c) 2026 DietrichGebert

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## openclaw

- Projeto: github.com/openclaw/openclaw
- Commit analisado: `61093f1d32cb0042c858796f87f86920f910bd6d` (08/11/2026); análise de 08/11/2026 (ideia P16-A),
  desenhada para a 1.7.12 (E1)
- Licença: MIT, visto pelo `gh api` em 11/11/2026; não conferido na web
- Nomes no texto: openclaw
- Aproveitamento: ideia
- O que foi aproveitado: a ideia de uma lista do que, por si, não é achado de segurança e de um portão de aceite do
  relato (caminho exato, versão ou commit, fronteira atravessada), lida no `SECURITY.md` pelo `gh api`, reescrita com
  palavras próprias no §4.1 de `references/seguranca-isolamento.md` e no modelo e no conferidor da revisão de
  segurança. Nenhum texto ou código copiado; nada do projeto é instalado nem roda.

## learn-harness-engineering

- Projeto: github.com/walkinglabs/learn-harness-engineering
- Commit analisado: `a9342ff471f2c0e60be0c08b9f4a7c502df4e442` (22/10/2026); análise de 10/11/2026 (ideia P1-A),
  implementada na 1.7.12 (E2)
- Licença: MIT, visto pelo `gh api` em 11/11/2026; não conferido na web
- Nomes no texto: learn-harness-engineering
- Aproveitamento: ideia
- O que foi aproveitado: a ideia da rubrica de avaliação, lida em `docs/en/resources/templates/evaluator-rubric.md`
  pelo `gh api` e reescrita com palavras próprias (seis critérios, nota 0 a 2 com evidência e veredito por regra), em
  `assets/templates/REVISAO-LOTE.md` e no item 8 do pacote de delegação de
  `references/capacidades/02-agentes-subagentes.md`. Nenhum texto ou código copiado; nada do projeto é instalado nem
  roda.

## elephant-goldfish-model

- Projeto: github.com/google/elephant-goldfish-model (sem endosso do autor)
- Commit analisado: `67353fc4374383f69e61a6f375891e9797c82066` (10/11/2026); análise de 10/11/2026, ideias I1 a I3
  implementadas na 1.7.12
- Licença: Apache-2.0, visto pelo `gh api` em 11/11/2026 (sem arquivo NOTICE a repassar, pela análise); não conferido
  na web
- Nomes no texto: elephant-goldfish-model
- Aproveitamento: ideia
- O que foi aproveitado: três ideias, reescritas com palavras próprias, lidas só pelo `gh api` — a resposta do autor em
  quatro categorias e a lista de assentados (I1, em `assets/templates/REVISAO-LOTE.md` e no item 8 do pacote de
  delegação de `references/capacidades/02-agentes-subagentes.md`); o roteiro de divergência entre texto e código (I2,
  `entrega/auditoria/ROTEIRO-DIVERGENCIA.md`, fora do pacote instalável); e o teste do leitor novo na folha do titular
  (I3, §6 de `references/comunicacao-leigo.md`). Nenhum texto ou código copiado; nada do plugin é instalado nem roda.

## superpowers

- Projeto: github.com/obra/superpowers
- Commit analisado: `22f0b463e7a5e579904dd6211a520321035526f7` (v7.0.2); triagem de 11/12/2026, implementada na 1.7.14
- Licença: MIT (aviso de copyright e texto abaixo)
- Nomes no texto: superpowers
- Aproveitamento: trecho
- Trechos copiados, sem edição: a cópia de texto `assets/fundacao-kit/fundacao/dados/ferramentas/superpowers/` (11 das 15
  skills, em Markdown, com `SKILL.md` renomeado para `SKILL.modelo.md`, e o `LICENSE`), baixada pelo `gh api` no commit
  acima; o `ORIGEM.json` da cópia lista o que saiu e por quê, e o SHA-1 do blob e o SHA-256 de cada arquivo mantido.
- Ideias, sem trecho: as seis práticas de `references/metodo-de-desenvolvimento.md` (verificação antes de afirmar, cabeçalho
  do plano, revisão em dois passos, decidir e registrar, tabela de custo do modo da versão e teste da skill com cenários de
  pressão), reescritas com palavras próprias e ajustadas aos portões da fundação. Nada do pacote roda nem é instalado no
  perfil do usuário; a escolha por projeto é `python -m fundacao ferramentas escolher`.
- Atribuição: cópia de texto e práticas do superpowers (github.com/obra/superpowers, commit 22f0b463e7a5, MIT).

Aviso de copyright e licença, como estão no arquivo LICENSE do superpowers no commit analisado:

```text
MIT License

Copyright (c) 2025 Jesse Vincent

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## security-audit-skill

- Projeto: github.com/cloudflare/security-audit-skill
- Commit analisado: `b76cf16b6b6b9d386f37ca15dbc8b4d292c9a7f6` (sem etiqueta; lido em 11/12/2026); triagem de 11/12/2026,
  implementada na 1.7.14
- Licença: MIT (aviso de copyright e texto abaixo)
- Nomes no texto: security-audit-skill
- Aproveitamento: trecho
- Trechos copiados, sem edição: a cópia de texto `assets/fundacao-kit/fundacao/dados/ferramentas/security-audit-skill/`
  (a skill `security-audit` em Markdown, sem os arquivos que acendem o varredor de injeção da CI e sem a definição de
  agente, com `SKILL.md` renomeado para `SKILL.modelo.md`, e o `LICENSE`), baixada pelo `gh api` no commit acima; o
  `ORIGEM.json` da cópia lista o que saiu e por quê.
- Ideias, sem trecho: o piloto na revisão de segurança de uma versão (modelo de ameaças que declara os limites aceitos,
  linha de base com identificadores estáveis, auditoria incremental, segunda verificação por agente que não fez o achado),
  de `references/ferramentas-da-fundacao.md`; só os prompts em Markdown, orquestrados pelos subagentes da fundação.
- Atribuição: cópia de texto da security-audit-skill (github.com/cloudflare/security-audit-skill, commit b76cf16b6b6b,
  MIT).

Aviso de copyright e licença, como estão no arquivo LICENSE da security-audit-skill no commit analisado:

```text
MIT License

Copyright (c) 2025-2026 Cloudflare, Inc.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## cloudflare-skills

- Projeto: github.com/cloudflare/skills
- Commit analisado: `a1a43d22585ad23bc4e51dc45dd70be030315939` (sem etiqueta; lido em 11/12/2026); triagem de 11/12/2026,
  implementada na 1.7.14
- Licença: Apache-2.0 (texto integral no `LICENSE` da cópia, indicado abaixo)
- Nomes no texto: cloudflare-skills
- Aproveitamento: trecho
- Trechos copiados, sem edição: a cópia de texto `assets/fundacao-kit/fundacao/dados/ferramentas/cloudflare-skills/` (15 das
  24 skills, em Markdown, com `SKILL.md` renomeado para `SKILL.modelo.md`, e o `LICENSE`), baixada pelo `gh api` no commit
  acima; o `ORIGEM.json` da cópia lista o que saiu e por quê. Nenhum arquivo foi modificado além do nome do `SKILL.md`.
- Texto da licença: `assets/fundacao-kit/fundacao/dados/ferramentas/cloudflare-skills/LICENSE` (Apache License 2.0,
  texto integral, como está no repositório; a licença é entregue com a cópia, como o item 4(a) dela pede)
- Aviso de copyright: o `LICENSE` da origem traz só o modelo "Copyright [yyyy] [name of copyright owner]", sem titular
  nomeado, e o repositório não tem arquivo NOTICE na raiz (conferido pelo `gh api` no commit acima); o repositório é da
  organização Cloudflare. Nenhum aviso de copyright, de patente ou de atribuição dos arquivos de origem foi removido.
- Ideias, sem trecho: nenhuma.
