# Comunicação com o titular leigo

[Decisão; auditoria da implantação real de 2026-10-19/20: 66 intervenções do titular em ~23 h,
19 evitáveis — "siga para o B2", "registre", "em que etapa estamos?" — e 10 causadas por
instruções que não se executavam como escritas.] Vale para toda parada e todo relato de
progresso, salvo quando o usuário pedir o detalhe técnico.

## 1. Não pare sem motivo

- Encadeie as etapas autorizadas. "Posso seguir?", "registro o resultado?" e "comece a
  próxima" não são decisões do usuário: o que `autonomia-e-escalonamento.md` §2 manda resolver
  sem perguntar (RETOMADA, matriz, evidências, testes, próxima etapa autorizada) segue sozinho.
- Pare só em três casos: portão de aprovação do fluxo (fluxo B: dois portões; fluxo A: o
  formulário inicial e as ações do titular), decisão da faixa média (§3 da autonomia) e
  bloqueio (§4). Junte o que puder num único momento.
- Pergunta com várias decisões vira **uma** folha (`assets/templates/FOLHA-DE-DECISOES.md`),
  com a opção recomendada primeiro e "se não responder: <padrão seguro>" em cada item.
- O que só lê e o agente já pode fazer (conferir a trava, ler o estado da fundação) ele faz. O lembrete que o hook
  entrega ao agente diz "o agente confere X", nunca "peça ao agente" [Decisão 1.7.12; `assets/hooks/aviso_copia.py:67`,
  `:77`, `:79`, `:81`, `:244`]. A mensagem que o titular lê na saída da cópia pode dizer "abra uma sessão e peça"
  (`core/tentativa_copia.py:135`).

## 2. Cartão de parada (até ~120 palavras)

1. **Onde estamos:** "Etapa X de Y — <nome simples>" e o que ficou pronto, com o resultado
   concreto (número, arquivo, teste) e não o processo.
2. **O que depende de você — uma coisa:** a ação ou decisão, a opção recomendada primeiro e a
   consequência de cada opção em uma linha; tempo estimado quando for uma tarefa.
3. **Depois:** o que a IA faz sozinha em seguida e o que acontece se não houver resposta
   (segue no que não depende dela, ou espera).

Códigos (R51, B3, M2) só entre parênteses, depois do nome simples. Nome de projeto parecido
com "fundação": escreva sempre "o projeto <nome>" × "a fundação".

## 3. Comando que o titular precisa rodar

- Um bloco por comando, pronto para copiar, **no shell em que ele vai rodar**: PowerShell
  usa `E:\pasta`; o bash do WSL usa `/mnt/e/pasta`. Diga onde abrir (PowerShell comum ou como
  administrador; terminal do Ubuntu) e o que deve aparecer no fim.
- O comando roda colado de qualquer pasta: script com o caminho completo e todo caminho entre
  aspas duplas (o caminho da raiz costuma ter espaços); `;` entre comandos, nunca `&&`
  (não existe no PowerShell 5.1). Os comandos que o `atualizar_fundacao.py` sugere já vêm assim;
  caminho com `$`, crase, `!` ou aspas não vira comando (cite-o à mão) [revisão de segurança da
  1.7.7, terceira passada].
- **Comando para o terminal do Ubuntu** começa por caminho fixo: `/usr/bin/python3 -I -B`, `/usr/bin/ls`,
  `/usr/bin/stat` ou `/usr/bin/bash` [Decisão 1.7.12; revisão de segurança, CANARIO-2 e HOST-4]. O PATH do titular
  pode ter uma pasta que a sessão grava (por exemplo `~/.local/bin`; não medido), e `python3` ou `ls` soltos rodariam
  o programa de lá. O comando do PowerShell do Windows fica como está.
- Nunca dentro de uma pergunta ("rodou o /reset como administrador?"): primeiro o comando e o
  resultado esperado; a pergunta, se houver, vem depois.
- **Comando de desfazer** (religar uma proteção, retirar uma exclusão, apagar o que a IA criou) nunca vai na mesma
  mensagem dos comandos a rodar, nem num bloco com botão de rodar: fica no registro, com o aviso "só se quiser
  desfazer" [Decisão 1.7.12; desenho da cópia e do atualizador]. Assim um clique a mais não desfaz o que acabou de
  ser feito.
- Mais de dois passos seguidos → um script único da skill (versionado, com hash conferível),
  não uma lista para digitar.
- Peça a saída só quando ela decidir algo; prefira que o script grave o resultado num arquivo
  que a IA lê.
- **Assinatura de decisão** (barreira de `seguranca-isolamento.md` §2): copie os dois comandos de
  `para_o_titular` (saída do `decisao preparar`), cada um num bloco, no shell dele — no Windows e no WSL, o
  PowerShell comum, porque a chave e a âncora ficam no Windows. `assinar` pede a senha da chave e termina
  com `Write signature to …sig`; `conferir` (opcional: é a prova independente) termina com
  `Good "fundacao-decisao" signature for <titular>`. Diga em uma linha o que ele assina (tipo, entrega, o
  início do hash e, se houver, a decisão que ela substitui: `anterior_sha256`, a vigente da tarefa quando foi
  preparada) e peça só a resposta "assinado". Nunca peça a senha, a chave nem a saída; depois do
  "assinado", registre e conclua sozinho (`decisao registrar`, `tarefa concluir`) e relate o resultado.

## 4. Linguagem

Português simples; termo técnico com explicação curta na primeira vez; resultado antes do
processo; números com unidade. Simulação sempre rotulada; "não medido" nunca vira zero;
"pronto" só com a evidência citada (`principios-e-evidencias.md`).

## 5. Exemplos

Ruim: "Rodou o /reset no allowed_signers como administrador? Se sim, me passe a saída do icacls."

Bom: "Etapa 3 de 6 — proteção das assinaturas. Falta um passo seu (1 minuto): abra o
PowerShell **como administrador** e rode o comando abaixo; no fim deve aparecer `protegida`.
Depois eu sigo sozinho para a etapa 4 (backup)."

Bom: "Portão 1 de 2 — análise e plano prontos (relatório com 5 arquivos presos por hash, 7d2f…). Falta
sua assinatura do aceite (1 minuto): abra o PowerShell comum e rode o comando abaixo; ele pede a senha da
sua chave e termina com `Write signature to …`. Responda "assinado": eu registro e sigo para o portão 2."

Ruim: "B2 concluído. Posso iniciar o B3?"

Bom: (nenhuma mensagem: o B3 começa sozinho; o titular vê o mapa, a compatibilidade e o plano
juntos no portão 1, com a folha de decisões.)

Bom (a cópia parou porque o disco da fundação deixou de responder; o kit escreve esta mensagem, em
`core/tentativa_copia.py:132-135`, e você a repete sem enfeite): "A cópia parou porque o disco da fundação (E:) deixou
de responder no meio do trabalho. Nada foi trocado: a última cópia boa continua valendo. Não tente de novo ainda.
1) Feche as sessões do Claude e do Ubuntu. 2) Deixe cada disco ligado direto numa porta do computador, nunca no mesmo
hub sem fonte própria, e espere o Windows mostrá-lo normal. 3) Abra uma sessão e peça: confira a trava de manutenção
(`python -m fundacao --raiz '<raiz>' manutencao situacao`)." O kit põe a pasta de verdade no lugar de `<raiz>`
(`:117-119`, `:123`); o titular não cola esse comando, só pede à sessão. Se quem caiu foi o disco das cópias
(`:126-130`), os passos são: tirar o disco do hub e ligá-lo direto numa porta do computador; a pasta escondida que a
cópia deixou nele não é apagada sozinha (quem apaga é o titular, pela Lixeira, depois de conferir); e, se a trava
ficou, conferi-la.

Bom (a cópia ou a atualização parou no meio e deixou uma trava; o Ubuntu diz "espere terminar", mas não enxerga os
processos do Windows, por isso quem confere é o Windows): "A trava de manutenção pode ter ficado de uma cópia que caiu.
Se nenhuma cópia nem atualização está rodando (feche antes as sessões do Claude e do Ubuntu), abra o PowerShell do
Windows na pasta da fundação e rode `python -m fundacao manutencao situacao`: se ele disser 'Trava velha, pode tirar',
rode o comando que ele mostra; se disser outra coisa, não tire a trava e me mande a resposta." (O texto do comando:
`cli_manutencao.py:45-50`; sem `--raiz` vale a pasta atual, `__main__.py:255`; a mensagem do Ubuntu e o motivo de a
conferência ser no Windows: `assets/host/preparo_host.py:4266-4276`, `core/trava_velha.py:9-10`. O comando julga só
o processo que gravou a trava. Uma cópia nova não começa sob trava velha (`core/manutencao.py:118-145`), mas a que
roda sob a trava de outra operação não aparece, e a própria resposta traz a ressalva "se nenhuma cópia nem
atualização estiver rodando agora" (`cli_manutencao.py:29-30`) [revisão de segurança da 1.7.12]: por isso o "se
nenhuma cópia nem atualização está rodando" vem primeiro.)

## 6. Passo do titular: onde, o que esperar, se falhar

[Decisão 1.7.12; ideia adaptada do elephant-goldfish-model (o revisor leitor novato parafraseia antes de apontar
falha), sem texto copiado.] Todo passo que a folha ou a mensagem pede ao titular traz três linhas:
- **Onde rodar:** a janela exata (PowerShell comum, PowerShell como administrador, terminal do Ubuntu, caixa Executar,
  o site). O leitor nunca adivinha entre o Windows e o Ubuntu.
- **O que esperar:** como saber que terminou, com a última linha ou tela que aparece e quando fechar a janela. Confira
  no código o que ele imprime; não escreva de memória.
- **Se falhar:** o que fazer com um erro: se repetir é seguro, o que não rodar em seguida e o que levar à sessão da
  raiz.

Antes de entregar a folha, um leitor sem contexto (outra sessão ou um subagente barato, que não viu a construção) lê só
a folha. Para cada passo ele escreve com palavras dele o que faz, onde, o que deve aparecer no fim e o que acontece se
falhar, e marca NAO DIZ no que o texto não responde. O coordenador compara com a intenção e com o código: lacuna real
vira frase no passo; paráfrase errada também é achado; marca que é só falta de atenção do leitor, ou informação que não
é passo, é descartada com o motivo. A folha só sai depois de fechar as lacunas reais.

[Medido em 10/11/2026, leitura sem execução, leitor modelo e não o titular: na folha da 1.7.11, 41 marcas NAO DIZ; o
coordenador confirmou 9 lacunas reais (uma de peso baixo): 3 de "como saber que terminou", 4 de "se falhar", 1 de "onde
rodar" e 1 de onde fica uma tela.] A prova não mede se um leigo de verdade erraria nesses pontos.

Ruim: "Rode o ensaio e confira se terminou sem erro."

Bom: "**Onde:** terminal do Ubuntu, não a caixa Executar. **O que esperar:** o fim do ensaio é a linha 'relatório
gravado em ...'; quando ela aparecer, está pronto. **Se falhar:** se aparecer um erro, não rode de novo: copie a
mensagem e leve à sessão da raiz."
