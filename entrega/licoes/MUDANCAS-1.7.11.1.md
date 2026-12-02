# Mudanças da 1.7.11.1

Versão: 1.7.11.1 · Anterior: 1.7.11 · Registro: 2026-11-19. Correção pedida pelo titular depois que o lançador do Ubuntu
recusou um projeto real ("corrige o lançador do Ubuntu pra eu editar o vídeo real", repassado pela sessão do projeto; na
sessão da raiz, a escolha "Correção 1.7.11.1"). O kit continua 1.7.11. Revisão de segurança:
`entrega/auditoria/REVISAO-SEGURANCA-1.7.11.1.md`.

## Mudanças

| # | Componente | O que mudou | Motivo observado (onde) | Efeito observado (onde) | Veredito |
|---|---|---|---|---|---|
| M1 | `fundacao-ia-multiprojetos/assets/host/preparo_host.py` | o `instalar-projeto` passa o resultado do inventário das aninhadas ao plano: inventário parcial (ou não conferido) gera a lista do `--tools`, de `FUNDACAO_FERRAMENTAS`, do `aberturas.json` e do `hashes.json` sem `Agent`; o relatório traz `sem_agente` e o aviso | em 18/11/2026 o `conferir-abertura` de um projeto real recusou pelo inventário parcial (a `.git` do próprio projeto, `node_modules`, ligações e o teto de itens; cerca de 440 mil itens): com a `Agent` sempre no perfil, nenhum projeto com Git próprio abria | testes novos da área no Ubuntu (perfil, lançador, `aberturas.json` e `hashes.json` sem `Agent`; a `Agent` volta com o inventário completo); em 19/11/2026 o titular rodou o preparo real do Ubuntu para um projeto real com a 1.7.11.1, o lançador abriu a sessão e ele colou o pedido de reforma (RETOMADA da fundação, entrada de 19/11/2026 14:34; antes, a simulação das 05:43 já dava o plano sem `Agent`, `sem_agente` verdadeiro); é o relato do titular, e o relatório do preparo real não foi lido | ajudou |
| M2 | `fundacao-ia-multiprojetos/assets/host/preparo_host.py` | a conferência do perfil aceita a lista sem `Agent`, lida do próprio perfil, e continua acusando outra ferramenta tirada ou posta | sem isso, o perfil gerado sem `Agent` seria recusado pela conferência do preparo e pela do lançador | teste novo do perfil nos dois sistemas | sem efeito observado |
| M3 | `fundacao-ia-multiprojetos/assets/host/preparo_host.py` | a recusa da abertura pelo inventário parcial com `Agent` no perfil passa a mandar rodar o `preparar-wsl.sh`, que tira a ferramenta | a mensagem da 1.7.11 só mandava tirar do projeto o que impede a leitura inteira, o que quebraria o projeto real | testes da abertura no Ubuntu (recusa, preparo de novo, abertura com aviso) | sem efeito observado |
| M4 | `fundacao-ia-multiprojetos/references/`, `assets/templates/CHECKLIST-PROJETO.md` e `entrega/gerar_arvore.py` | a correção 1.7.11.1; o fluxo C; segurança §8 (agentes e skills da ficha); a prova 4 do checklist; a finalidade do arquivo novo; o SKILL.md muda só a versão | os textos diziam que o parcial recusava sempre | o verificador de referências passa | ajudou |

## O que a versão traz

- O projeto com Git próprio, dependências dentro dele ou muitos arquivos abre pelo lançador do Ubuntu, sem a ferramenta
  de subagentes, com aviso. O projeto com o inventário completo continua como antes.

## Estado da liberação e limites conhecidos

- O titular roda o `preparar-wsl.sh` só para os projetos que o lançador recusava pelo inventário parcial.
- A decisão é do preparo: o projeto que ficar parcial depois volta a ser recusado até o preparo rodar de novo, e o
  que ficar completo só recebe a `Agent` de volta com o preparo.
- A revisão de segurança da versão deu `liberar com limites`, com cinco achados baixos:
  - F1: no projeto parcial, o agente posto numa pasta pulada fica fora da conferência da abertura, e a carga dele e a
    menção `@` do titular não foram medidas.
  - F2: textos que prometiam mais do que o código, corrigidos.
  - F5: o mesmo do F1 para a skill posta numa pasta pulada (a carga e o comando `/` do titular não medidos).
  - F3 e F4, anteriores a esta versão: o `lstat` que falha sem registro no inventário e a ordem de gravação do
    `hashes.json` antes do lançador.
- Ficam para a 1.7.12:
  - no guarda, negar o evento de subagente sem a `Agent` na lista (F1);
  - as medidas do F1 e do F5 no canário;
  - as correções do F3 e do F4;
  - conferir a `.git` da pasta do projeto pelo conteúdo, em vez de pulá-la;
  - uma opção do titular para pedir o perfil sem `Agent` mesmo com o inventário completo.

## Lições

### L1 — Uma trava que recusa por padrão precisa ser medida contra um projeto real
- Gatilho: uma conferência de segurança nova recusa a abertura numa condição (aqui, o inventário parcial com a ferramenta Agent) que o projeto de ensaio não tem e quase todo projeto real tem (Git próprio, dependências, muitos arquivos).
- Lição: antes de liberar uma recusa nova, rode-a, só lendo, contra os projetos reais da fundação e diga quantos ela fecharia; se fechar todos, a versão precisa trazer o caminho de saída (aqui, o perfil sem a ferramenta) junto com a trava.
- Evidência: M1, M3; o `conferir-abertura` do projeto real em 18/11/2026 recusou pela `.git` do próprio projeto; os projetos de ensaio dos testes não tinham `.git`.
- Confiança: alta
