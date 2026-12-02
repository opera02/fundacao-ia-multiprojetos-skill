# Correção 1.7.12.1: a CI pública da 1.7.12 vermelha por três causas em testes

Escrita em 02/12/2026, a pedido do titular, que respondeu "Pode liberar a 1.7.12.1" à pergunta sobre corrigir agora ou
na 1.7.13. A 1.7.12 foi publicada, instalada no perfil e aplicada na fundação nesse dia, sem a CI rodar antes num ramo
de teste. A CI pública (workflow `validar`, execução 46877061842, 5 rodadas no Ubuntu e 5 no Windows) saiu vermelha:
9 tarefas com falha e 1 cancelada no limite de 75 minutos (Windows, rodada 1, durante os cenários). As outras quatro
tarefas do Windows levaram de 47 a 72 minutos. São três causas, todas em testes:

- **A, nos dois sistemas.** O passo dos testes dos scripts falhou em 5 testes, todos no `setUp` da classe
  `TestRoteiroDeDivergencia` de `scripts/tests/test_textos_metodo_1712.py`. O teste lê
  `entrega/auditoria/ROTEIRO-DIVERGENCIA.md`, que existe na árvore de desenvolvimento e não vai para a cópia pública (a
  pasta `entrega/auditoria/` fica fora dela por decisão do titular). A classe só se pulava quando faltava a pasta
  `entrega/` inteira, que é o caso do pacote instalado; a cópia pública tem `entrega/` sem `entrega/auditoria/`.
  Medido: no clone da cópia pública, 5 falhas; na árvore de desenvolvimento, os 14 testes do módulo sem falha; na skill
  instalada, 5 pulados.
- **B, só no Windows da CI.** A suíte do kit (1429 testes) falhou em 2 testes de `tests/test_backup_1712_nuvem.py`:
  `TestCli.test_criar_avisa_nuvem_e_pasta_nova` e `TestCli.test_situacao_repete_o_aviso_da_nuvem`. No executor
  hospedado do Windows, a pasta temporária vem com nome curto 8.3. O teste passa esse caminho ao `backup criar`; o kit
  grava o destino já resolvido (`fundacao/cli_backup.py` e `fundacao/core/backup.py`) e compara sem resolver
  (`fundacao/core/destino_nuvem.py`, função `_sob`). Com as duas formas do mesmo caminho, o aviso
  `W_PROTEGER_PASTA_DAS_COPIAS` se repete na segunda cópia e o aviso `W_DESTINO_NA_NUVEM` falta no `backup situacao`
  (esta é a variante da CI; as outras estão em "O que o contorno não corrige").
  Medido: as 2 falhas se reproduziram na máquina de desenvolvimento com a pasta temporária numa forma equivalente do
  mesmo caminho; o nome curto em si não se reproduz nela. No Windows da máquina de desenvolvimento, a suíte do kit passa
  inteira.
- **C, só no Windows da CI.** O cenário CEN-12 (conformidade do kit em instalação limpa) instala o kit numa pasta
  temporária e roda a suíte do kit: falha pelo mesmo motivo de B. Na máquina de desenvolvimento ele passa (1/1). Não há
  prova direta de que, na CI, ele falhou só por essas 2 falhas: a CI não publica a saída dos cenários.

Uma quarta falha apareceu no ramo de teste desta correção. Ela não é causa do vermelho da 1.7.12:

- **D, intermitente, só no Windows da CI.** Na segunda execução completa do ramo de teste (46920527011), 1 das 5
  tarefas do Windows falhou no passo dos testes da entrega, em 1 de 367 testes:
  `test_consulta_que_passa_do_limite_e_interrompida_e_vira_fato`, de
  `entrega/testes/test_revisao_1_7_7_livro_e_banco.py`. O mesmo teste passou nas outras 9 tarefas dessa execução, nas
  10 da primeira (46911557120) e nas 10 da execução vermelha da 1.7.12. O teste punha em zero o tempo limite do banco
  avaliado e esperava a interrupção da consulta. Com zero, o limite só vence quando o relógio anda, e o relógio que o
  Python 3.12 usa no Windows (`time.monotonic()`) anda em passos de cerca de 15,6 ms: quando as consultas terminam
  antes do passo seguinte, não há interrupção e o teste falha.
  Medido na máquina de desenvolvimento, com o verificador chamado como o teste o chama: com o relógio parado, o
  limite zero não interrompeu em 5 de 5 vezes e o limite negativo interrompeu em 5 de 5; com o relógio real, o limite
  zero deixou de interromper em 2 de 40 vezes e o negativo interrompeu em 40 de 40.

A skill vai para 1.7.12.1. O kit continua 1.7.12: o banco, o kit da raiz, os hooks e o preparo do host não mudam. Mudam
um teste da skill, um arquivo de teste das ferramentas de entrega (um teste corrigido e um novo), o workflow da CI
pública (estes dois não vão no pacote) e os textos.

## O que muda

| Peça | 1.7.12 | 1.7.12.1 |
|---|---|---|
| Teste `scripts/tests/test_textos_metodo_1712.py` (classe `TestRoteiroDeDivergencia`) | pulava-se só sem a pasta `entrega/` | pula-se sem `entrega/auditoria/` (pacote instalado ou cópia pública); na árvore de desenvolvimento continua rodando e reprova se o roteiro sumir de `entrega/auditoria/` (sem a pasta inteira, a classe se pula) |
| Teste `entrega/testes/test_revisao_1_7_7_livro_e_banco.py` (`test_consulta_que_passa_do_limite_e_interrompida_e_vira_fato`; não vai no pacote) | punha em zero o tempo limite do banco avaliado e dependia de o relógio andar | põe o limite já vencido (negativo): a interrupção vem na primeira conferência, com qualquer relógio, e cai na abertura do banco, antes das consultas de leitura; entra o teste `test_limite_vencido_durante_a_leitura_interrompe_e_vira_fato`, que usa um relógio falso e vence o limite quando a leitura das tabelas começa; as asserções do teste antigo e o verificador (`evals/banco_avaliado.py`) não mudam |
| CI pública no Windows (`.github/workflows/validar.yml`, que não vai no pacote) | a pasta temporária vinha com o nome curto do executor | um passo só do Windows põe `TEMP` e `TMP` na forma longa da mesma pasta antes das suítes; é contorno, não correção |
| Prazo de cada tarefa da CI | 75 minutos | 120 minutos |
| Kit | 1.7.12 | 1.7.12 |

**O passo novo da CI.** Ele roda antes da suíte do kit e só no Windows. Lê a pasta temporária atual, calcula a forma
longa dela e, se for a mesma pasta, grava `TEMP` e `TMP` nessa forma para os passos seguintes. Se não puder (variável
`TMPDIR` definida, forma longa com o prefixo de caminho longo do Windows ou pasta diferente), ele avisa na CI, deixa
`TEMP` e `TMP` como estavam e não falha. Qualquer outro erro também só gera aviso, sem falhar, para não pular a suíte
do kit; se o erro vier depois da gravação, o aviso diz que o contorno foi aplicado e que só a conferência falhou.

**O que o contorno não corrige.** O kit 1.7.12 tem uma incoerência pequena, que continua nesta versão: ele grava o
destino da cópia já resolvido e, nos avisos, compara os caminhos como foram escritos, sem resolver. Só mudam os avisos
e o campo `destino_nuvem` do resultado do `backup criar` (que guarda a mesma detecção), e só quando o destino da cópia
ou a pasta sincronizada chega ao kit por um apelido do caminho: um nome curto 8.3 ou, no caso da pasta sincronizada,
também uma ligação (junção ou link simbólico). Destino que passa por ligação o `backup criar` recusa. O aviso de
proteger a pasta das cópias pode se repetir. O aviso da nuvem pode faltar no
`backup criar`, no `backup situacao` ou nos dois, conforme o lado que vem pelo apelido: com a pasta sincronizada pelo
caminho real e o destino pelo apelido, falta no `criar` e aparece no `situacao`; com os dois pelo mesmo apelido, que
foi o caso da CI, aparece no `criar` e falta no `situacao`; com a pasta sincronizada pelo apelido e o destino pelo
caminho real, falta nos dois. A primeira e a terceira variantes foram medidas só nas funções do kit; o comando inteiro
com nome curto não foi rodado. Onde um dos dois caminhos é um apelido, não conte só com esse aviso. Unidade criada com
`subst` e unidade de rede mapeada não foram medidas. Com o destino e a pasta sincronizada pelo caminho real (sem nome
curto, junção ou link simbólico), nada muda. A cópia, a verificação e os dados não são afetados.

**Por que não corrigir o kit agora.** Corrigir a comparação muda o kit, e kit novo pede a atualização da fundação: duas
cópias e o ensaio, 11 h 20 min medidos em 02/12/2026. A correção fica para a próxima versão do kit.

**A CI passa a rodar antes num ramo de teste.** Na 1.7.12, a CI num ramo de teste não rodou antes de publicar, e o
vermelho só apareceu com tudo aplicado. Na 1.7.12.1, ela roda num ramo de teste antes do main. Foi nele que a falha D
apareceu.

## Ordem numa fundação em uso

1. **Executor:** a liberação da 1.7.12.1, com a CI num ramo de teste antes do main; depois, publicada, instalada no
   perfil e, na fundação, com o kit igual, só as instruções da raiz são regeneradas. O `liberar.py` (ferramenta de
   liberação, fora da skill) espera a CI por 4500 s (75 minutos) por padrão: com o prazo de 120 minutos, a liberação
   passa `--espera-ci` acima de 7200 (segundos), com folga para a fila da CI.
2. **Titular:** nada a refazer se os preparos do Windows e do Ubuntu e o canário da 1.7.12 já foram feitos. Pelo
   código (não medido com o seu login), instalar a 1.7.12.1 só no perfil do Windows não faz nenhum lançador do Ubuntu
   recusar e não invalida o canário: o lançador de cada projeto usa a cópia protegida da skill gravada no último
   preparo daquele projeto (`/etc/fundacao-ia/skill/<versão>-<sha12>/`), e o canário se prende à versão e ao SHA-256
   do Claude Code, à forma da raiz e às sondas do kit, não à versão da skill.

   Se você ainda vai fazer, ou vai repetir, os passos da nota da 1.7.12
   ([atualização 1.7.12](atualizacao-1.7.12.md)) com a 1.7.12.1 já no perfil, o preparo do Ubuntu grava a cópia
   protegida com o nome `1.7.12.1-<12 dígitos hexadecimais>`. Siga os passos de lá com uma troca no passo 3.1: rode
   primeiro este comando, que procura a cópia protegida da 1.7.12.1:

   ```
   ENSAIO=$(/usr/bin/ls -d /etc/fundacao-ia/skill/1.7.12.1-*/scripts/ensaio_isolamento_wsl.py 2>/dev/null); [ -f "$ENSAIO" ] && /usr/bin/stat -c 'OK: %n (dono %U)' "$ENSAIO" || echo "PARE: não achei a cópia protegida"
   ```

   Vale para ele o mesmo que o passo 3.1 de lá diz: com `PARE`, outro dono ou mais de uma linha (duas cópias da mesma
   versão), não siga e diga **"cópia protegida"** na sessão da raiz. Ela confere se o seu preparo é anterior à
   1.7.12.1 (aí vale o comando de lá, sem troca) ou se há mais de uma cópia.
3. **Sessão do projeto:** nada muda.

## Retorno

Voltar para a 1.7.12 é instalar de novo o pacote dela no perfil, com o `atualizar` do instalador
(`entrega/instalar_skill.py atualizar --origem <pacote da 1.7.12> --sha256 <hash dele>`), com o SHA-256 recebido de
quem publicou a 1.7.12. O `instalar` recusa quando a skill já está no lugar. O instalador guarda a versão que sai (a
1.7.12.1) em `~/.agents/skills-anteriores/`, numa pasta com a data e a hora; ele não tem comando para voltar sozinho
nem compara números de versão. Nada no banco nem no kit da raiz muda: o kit é o mesmo nas duas. As instruções da raiz
regeneradas pela 1.7.12.1 ficam com esse número até o `aplicar` da 1.7.12 rodar, que as regenera com 1.7.12 (o modelo
delas não muda nesta versão). No Ubuntu, o lançador de cada projeto segue com a cópia protegida do último preparo dele;
para ele usar a da 1.7.12, depois de reinstalá-la no perfil, rode para os projetos o comando do passo 2 da
[atualização 1.7.12](atualizacao-1.7.12.md).

## Limites (registre sempre)

- Os limites da 1.7.12 continuam ([atualização 1.7.12](atualizacao-1.7.12.md), "Limites", e
  [segurança e isolamento](seguranca-isolamento.md)).
- O contorno esconde, na CI, o caso do nome curto; a incoerência do kit continua, em todas as variantes (veja "O que o
  contorno não corrige").
- Não há prova direta de que o CEN-12 falhou só pelas duas falhas do kit: a CI não publica a saída dos cenários.
- O nome curto não se reproduz na máquina de desenvolvimento: o efeito do contorno foi observado só no ramo de teste
  da CI. Nas 10 tarefas do Windows das duas execuções completas (46911557120 e 46920527011), o passo trocou
  `TEMP` e `TMP` do nome curto para a forma longa, e a suíte do kit e o CEN-12 passaram.
- A falha D é intermitente. A correção do teste foi medida só na máquina de desenvolvimento (relógio parado, relógio
  real e o teste corrigido 30 vezes seguidas). As execuções 46911557120 e 46920527011 do ramo de teste rodaram antes
  dela e, na CI, uma execução sem a falha não prova a correção de um teste intermitente. Outros testes intermitentes
  que não falharam nessas execuções não estão descartados.
- O teste corrigido prova a interrupção na abertura do banco; um teste novo, com relógio falso, prova o limite
  durante a leitura das tabelas.
- A revisão de segurança da diferença fica em `entrega/auditoria/REVISAO-SEGURANCA-1.7.12.1.md`, na árvore de
  desenvolvimento; ela não vai no pacote.
- Ficam para a próxima versão do kit: a correção do teste `tests/test_backup_1712_nuvem.py` e a da comparação de
  caminhos em `core/destino_nuvem.py` (função `_sob`).
- Ficam para a 1.7.13, nas ferramentas de liberação: rodar as suítes sobre a cópia pública montada antes de publicar e
  tornar obrigatória a CI em ramo de teste.
