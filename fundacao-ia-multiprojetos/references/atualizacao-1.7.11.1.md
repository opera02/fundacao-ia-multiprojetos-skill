# Correção 1.7.11.1: o lançador do Ubuntu com o inventário das aninhadas parcial

Escrita em 19/11/2026, a pedido do titular, depois de um projeto real não abrir pelo lançador do Ubuntu. A abertura da
1.7.11 refaz o inventário das skills e dos agentes aninhados na pasta do projeto (F8 da revisão final). Com a ferramenta
`Agent` no perfil, o inventário parcial recusa a abertura: um agente posto na parte não vista não seria negado pelo
nome. Esse inventário pula pelo nome exato a `.git`, a `node_modules`, a `.venv` e a `venv`, não segue ligação e para nos
tetos de 100 mil itens e 32 níveis. O perfil sempre levava a `Agent`. Por isso, um projeto com Git próprio, dependências de
Node ou Python dentro dele ou muitos arquivos nunca abria. O projeto que revelou o caso tinha a própria `.git`, cerca de
440 mil itens e ligações para ferramentas do Linux. Tirar isso do projeto quebraria o trabalho dele.

A skill vai para 1.7.11.1. O kit continua 1.7.11: o banco, o kit da raiz, os hooks e o perfil do Windows não mudam.
Mudam o preparo do Ubuntu (`assets/host/preparo_host.py`), os testes dele e os textos.

## O que muda

| Peça | 1.7.11 | 1.7.11.1 |
|---|---|---|
| Lista do `--tools`, de `FUNDACAO_FERRAMENTAS` e do `hashes.json` | sempre com `Agent` | sem `Agent` quando o inventário das aninhadas do projeto ficou parcial no preparo (ou não pôde ser feito); com ele completo, como antes |
| Abertura com o inventário parcial | recusa (a `Agent` estava sempre no perfil) | aviso, quando o perfil saiu sem `Agent`; recusa, quando o perfil tem `Agent` (o projeto ficou parcial depois do preparo), e a mensagem manda rodar o preparo de novo |
| Relatório do preparo | avisa o inventário parcial | também `"sem_agente": true` e o aviso de que a sessão abre sem a ferramenta de subagentes |
| Conferência do perfil (`conferir-perfil-wsl` e a do preparo) | lista exatamente igual à base | aceita a lista sem `Agent`, lida do próprio perfil; tirar outra ferramenta ou pôr uma fora da lista continua acusado |
| Regra `Agent(...)` no `settings.local.json` do projeto | aceita | recusada quando o perfil saiu sem `Agent` (a regra só vale para ferramenta da lista) |

**Por que tirar a ferramenta, e não ler mais.** Ler a parte pulada não resolve. Uma `node_modules` passa fácil dos tetos,
e o inventário roda a cada abertura, sobre `/mnt/<x>`, onde ler cada item custa caro. Os tetos foram postos pela
auditoria Codex Security da 1.7.6. O código da 1.7.11 já tratava o inventário parcial sem a ferramenta `Agent` como aviso.
A revisão final, porém, fechou o caso pela recusa, que esta correção deixa de aplicar ao projeto parcial. Sem a `Agent`, o
modelo da sessão não chama subagente pela ferramenta. Dois caminhos não foram medidos: se o Claude Code carrega um agente
de uma pasta que o inventário pula, e se a menção `@` ou o comando `/` digitados pelo titular chamam esse agente sem passar
pelo guarda (revisão de segurança da 1.7.11.1, F1). Para a skill aninhada, o `FUNDACAO_SKILLS` nega a ferramenta
Skill ao modelo e o `disableSkillShellExecution` tira o `!` do corpo; se o binário carrega uma skill de pasta pulada e se
o comando `/` digitado pelo titular passa pelo guarda também não foi medido (F5). As instruções aninhadas (`CLAUDE.md` de
subpasta) seguem como conteúdo externo, como antes. Esta correção liga essa saída no preparo, sem pedir ao titular que
tire pastas do projeto.

**O guarda.** O `guarda_ferramentas.py` não muda: sem `Agent` e `Task` em `FUNDACAO_FERRAMENTAS`, a ferramenta de
subagentes e o `SubagentHandback` caem na negação da lista fechada. O `--tools` do lançador também não a oferece.
Desde a 1.7.12, o guarda também nega as ferramentas de todo subagente nessa sessão.

## Ordem numa fundação em uso

1. **Executor:** a liberação da 1.7.11.1 (publicada, instalada no perfil e aplicada na fundação, com o kit igual).
2. **Titular, no Ubuntu, com as sessões do Ubuntu fechadas:** o `preparar-wsl.sh` para cada projeto que o lançador
   recusava pelo inventário parcial. Os outros não precisam: o perfil deles continua igual, e a cópia da skill na
   área continua a da 1.7.11. O preparo copia a skill nova para a área quando roda.
3. **Sessão do projeto:** abre sem a ferramenta de subagentes. O modelo não chama nela os agentes da ficha, e a prova 13 do
   `assets/templates/CHECKLIST-PROJETO.md` não se aplica. Para ter a ferramenta de volta, tire do projeto o que impede
   a leitura inteira e rode o preparo de novo: o `scripts/instrucoes_aninhadas.py listar --raiz <pasta>` mostra o quê.

## Retorno

Voltar para a 1.7.11: o `preparar-wsl.sh` dela, para os mesmos projetos. A lista volta a ter `Agent`, e o projeto parcial
volta a não abrir. Nada no banco muda.

## Limites (registre sempre)

- Os limites da revisão final da 1.7.11 continuam ([segurança e isolamento](seguranca-isolamento.md)): os hooks são
  guarda-corpos do processo do Claude Code, e com a raiz em `/mnt/e` o isolamento entre projetos é lógico.
- A decisão é tomada no preparo. Se o projeto ficar parcial depois, a abertura recusa até o preparo rodar de novo. Se
  ele ficar completo, a `Agent` só volta com o preparo.
- Sem a ferramenta de subagentes, o trabalho que o projeto dividia entre eles roda na própria sessão: mais contexto
  ocupado, nenhuma permissão a mais.
- Revisão de segurança da versão (`liberar com limites`; cinco achados baixos):
  - F1: no projeto parcial, um agente posto numa pasta que o inventário pula, em qualquer sessão, fica fora da
    conferência da abertura. O guarda aceita as ferramentas de um subagente de tipo embutido mesmo sem a `Agent` na
    lista. Não foi medido se o Claude Code carrega esse agente nem se a menção `@` ou o comando `/` do titular o chamam.
  - F3 (anterior a esta versão): o inventário pula sem registro a entrada cujo `lstat` falha. Na abertura, que roda como
    o usuário, uma pasta sem permissão de busca pode passar por completa.
  - F4 (anterior a esta versão): o preparo grava o `hashes.json` antes do lançador, e a abertura não compara as
    ferramentas do lançador com o `hashes.json`. Num preparo interrompido entre as duas gravações, o `--tools` pode
    oferecer a `Agent`, que o guarda nega.
  - F5: o mesmo do F1 para a skill posta numa pasta pulada: a carga dela e o comando `/` do titular não foram medidos,
    e o hook do cabeçalho de uma skill roda fora do sandbox.
  - F2 eram estes textos, corrigidos na versão.
- Ficam para a 1.7.12:
  - no guarda, negar o evento de subagente quando a lista não tem `Agent` nem `Task` (F1), o que pede o preparo de todos
    os projetos, porque o lançador confere os hooks da raiz — feito na 1.7.12 (`guarda_ferramentas.py`, `decide`);
  - medir no canário a carga de agente e de skill de pasta pulada, a menção `@` e o comando `/` (F1 e F5) — movido para
    a 1.7.13 (a 1.7.12 não pôs sonda nova no canário);
  - o `lstat` que falha como não lido (F3) — feito na 1.7.12 (`instrucoes_aninhadas.py`, `percorrer`);
  - o lançador gravado antes do `hashes.json`, ou comparado com ele (F4) — feito na 1.7.12: a abertura compara o
    lançador com o SHA-256 que o `hashes.json` fixou (`preparo_host.py`, `conferir_abertura`);
  - conferir a `.git` da pasta do projeto pelo conteúdo, em vez de pulá-la (ela costuma ser pequena), o que devolveria a
    `Agent` aos projetos que só têm o Git próprio — feito na 1.7.12 (`instrucoes_aninhadas.py`, `ler_git_da_raiz`,
    ligado no preparo do Ubuntu);
  - uma opção do titular para pedir o perfil sem `Agent` mesmo com o inventário completo — movido para a 1.7.13 (pede
    esquema novo no registro dos projetos).
