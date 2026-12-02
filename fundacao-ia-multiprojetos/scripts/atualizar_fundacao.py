#!/usr/bin/env python3
"""Atualiza uma fundação para o kit desta skill num só comando, com ensaio antes e registro depois (fluxo C6).

  checar   --raiz R                    só lê: versões, o que muda arquivo a arquivo, identidade e cadeia de eventos
  aplicar  --raiz R --backups PASTA    ensaia numa cópia e só então atualiza a raiz
  desfazer --registro ARQ.json         devolve o código anterior, se o banco não mudou de esquema

`aplicar`, em sequência, parando no primeiro problema (nada é escrito na raiz antes do passo 4):
  1. `checar`: recusa se algum arquivo de código foi ALTERADO LOCALMENTE desde a instalação (difere do kit
     novo e do hash registrado em registry/kit_install.json) — isso é decisão C6 à parte —, se houver nas áreas de
     código, ou no primeiro nível da raiz (módulo, pacote ou `.pth` que o uso normal importaria; segunda passada da
     revisão de segurança da 1.7.7, R177B-B-06; e a pasta `mcp/` mesmo sem `__init__`, que sem o SDK do MCP vira
     pacote de namespace; terceira passada, R177C-B-03), executável que nenhum dos dois conhece ou ligação, ou se
     faltar a identidade da administração ou a cadeia de eventos não conferir. O `checar` não executa nada da raiz: a
     cadeia é conferida pelo kit da skill, com o banco aberto somente leitura (auditoria Codex Security da 1.7.6, #8).
     Também recusa ligação ou vínculo físico onde a atualização grava (GRAVADOS; revisão de segurança da 1.7.7,
     R177-ATU-03);
  2. backup ANTES (código atual da raiz, rodado de uma cópia conferida por hash): `backup criar` + `backup
     verificar`, em PASTA/antes-kit-<versão>-<data>;
  3. ensaio: restaura essa cópia numa pasta temporária, aplica o kit novo (`instalar_kit.py --atualizar`), roda
     `init`, `eventos verificar` e a suíte de conformidade NELA. A suíte roda de cópias conferidas por hash (a do
     código da raiz antes, a da cópia atualizada depois), com os módulos enumerados da lista, nunca da árvore viva.
     Falha de teste que já acontecia antes da atualização é relatada, mas não bloqueia; falha nova (regressão)
     bloqueia;
  4. promoção na raiz: onde a atualização grava, conferido de novo (ligação ou vínculo físico criado durante o ensaio
     recusa; revisão de segurança da 1.7.7, segunda passada, R177B-B-05); `instalar_kit.py --atualizar` (guarda os
     arquivos substituídos), o `__pycache__` das áreas de código e do primeiro nível apagado sem seguir ligação
     (bytecode não conferido; R177-ATU-02, R177B-B-06), `init` e `eventos verificar`; depois, as instruções da raiz
     (AGENTS.md e CLAUDE.md, `instrucoes_raiz.py gerar`), sem bloquear. O instalador que para depois de gravar (saída
     sem `nada_escrito`) deixa a promoção interrompida: o `__pycache__` sai do mesmo jeito, e o registro é gravado e
     ancorado antes de parar, para o `desfazer` (terceira passada, R177C-B-04); a promoção que falhou e o próprio
     instalador desfez (código 5, `desfeito`, composição `nao_alterada`) conta como `nada_escrito`: para sem tocar a
     raiz (quarta passada, R177D-5);
  5. backup DEPOIS (código novo, com âncora) + `backup verificar`;
  6. registro em <raiz>/evidence/atualizacoes/, com a âncora, e resumo em linguagem simples; só então, sem bloquear
     e com tempo limite, o inventário do host (R177-VAL-04).
Do passo 4 em diante, o código que roda é o do kit da skill (o mesmo que acabou de ser conferido na raiz).
Com o kit da raiz já igual ao da skill, o `aplicar` só regenera as instruções da raiz se o texto que a skill geraria
for outro (skill nova com o mesmo kit), guardando as anteriores e com registro; sem diferença, não escreve nada.
`desfazer` devolve os arquivos substituídos (registry/kit_backup/...) e apaga os criados pela atualização (as
instruções da raiz também, salvo se editadas depois), só se o
`user_version` do banco não mudou; se mudou, a volta é restaurar a cópia ANTES numa pasta nova (C9). O registro só
vale com o SHA-256 que o `aplicar` anotou em registry/atualizacoes.jsonl, e cada caminho dele fica nas áreas de
código do kit (auditoria Codex Security da 1.7.6, #10). E só devolve se o código ainda é o que a atualização deixou
(`sha256_novo`): repetido, ou depois de outra atualização, recusa (revisão de segurança da 1.7.7). O registro, a
âncora e o `desfazer` moram em `registro_atualizacao.py`; a gravação sem seguir ligação, em `gravacao_segura.py`.
Os comandos que a saída sugere ao titular (voltar o código ou as instruções, conferir o host, gerar as instruções)
trazem o caminho completo do script e os caminhos entre aspas duplas: colados no PowerShell ou no bash, de qualquer
pasta, rodam como estão; caminho que não pode ir entre aspas com segurança não vira comando (`comando`).

Identidade: FUNDACAO_PRINCIPAL vem do lançador (administração da fundação); este script não a define.
Saída em JSON; códigos: 0 ok · 1 recusado ou falhou (com `etapa` e `motivo`) · 2 uso incorreto.

Aplicar na fundação viva com dados reais (1.7.10; a raiz passou a ter cerca de 130 mil arquivos e 6,2 GB):
- antes de começar e antes da restauração do ensaio, nenhuma distribuição do WSL pode estar rodando (o banco não é
  aberto pelos dois lados); raiz de ensaio na pasta temporária do sistema (os testes) só registra;
- durante o `aplicar`, a trava de manutenção `state/manutencao.json` ({"motivo", "pid", "host", "desde"}, o formato do
  `core/manutencao.py` do kit novo, gravado direto porque o kit da raiz pode ser o anterior) faz o lançador do Ubuntu
  não abrir; ela sai no fim, também na falha; trava que já existe recusa;
- o ensaio nasce numa pasta nova dentro de `--pasta-ensaio` (padrão: a pasta das cópias, `--backups`), no disco das
  cópias, e não na pasta temporária do C:; dentro da raiz, recusa — e a pasta das cópias também, com ou sem
  `--pasta-ensaio` (revisão de segurança da 1.7.10, KIT-F7); a política de backup que o kit novo recusaria (KIT-F2)
  recusa no `checar`, antes de qualquer cópia;
- a limpeza do ensaio e do código conferido é contada (arquivos, pastas, ligações e bytes que sobraram, com os erros) e
  vai para o registro; no Windows, a marca somente leitura sai só dentro da pasta criada pelo próprio atualizador; a
  ligação sai como ligação, sem tocar o destino; antes, `shutil.rmtree(..., ignore_errors=True)` escondia a sobra;
- cópia cifrada (1.7.11, lote 5 do desenho DESENHO-COPIA-CIFRADA-1.7.11): com a chave pública da cópia instalada e protegida
  na âncora (core/politica_cifra.py, decidida pelo kit da skill), as cópias ANTES e DEPOIS saem CIFRADAS no disco das
  cópias. A ANTES nasce em claro num preparo local (disco interno, fora da raiz e do disco das cópias) pelo código da
  raiz, é verificada, e o kit da skill a cifra para `--backups`; o ensaio restaura DESSE preparo local, que é apagado
  (limpeza contada) logo depois; a DEPOIS é o `criar` cifrado do kit novo (core/copia_cifrada.py). O padrão de
  `--pasta-ensaio` passa a ser local: com a chave instalada, um ensaio no disco das cópias deixaria uma raiz restaurada em
  claro lá, e recusa. `--sem-cifra "<motivo>"` mantém as cópias em claro, com o motivo no registro. Chave instalada e
  não protegida recusa no `checar`, antes de qualquer cópia. Raiz na pasta temporária (os testes) fica em claro;
- se a cópia ANTES falha na promoção (código 2 com E_PROMOCAO, ou WinError 5 — o kit da raiz pode não tentar de
  novo), a sobra do preparo é contada (sem apagar: ela tem os dados da fundação), o destino é conferido ausente e a
  cópia é tentada de novo UMA vez, com rótulo novo; as duas tentativas vão para o registro. Até a 1.7.11, qualquer
  E_ARQUIVO tentava de novo, e a leitura bloqueada pelo antivírus custava mais um arquivo em quarentena (1.7.12, U1);
- leitura bloqueada pelo antivírus do Windows (1.7.12, U2; scripts/bloqueio_antivirus.py), na cópia, na conferência
  ou na restauração do ensaio: para na primeira tentativa, com o caminho e "antivírus" no motivo. Reconhece o erro
  novo do kit (E_ANTIVIRUS, com a lista `bloqueados`) e o antigo (E_ARQUIVO com "[Errno 22] Invalid argument: '<x>'",
  o do kit 1.7.11 da raiz, que a cópia ANTES ainda roda), este pela sonda do código real do Windows (225 ou 226:
  confirmado; 2 ou 3, o arquivo sumiu: provável);
- o tempo é estimado pelo número de arquivos do que a cópia leva (medido em 31/10/2026: cerca de 17 min para criar e
  12 para verificar uma cópia de 130 mil arquivos, 27 para restaurar) e mostrado no início (stderr), com o total da
  etapa 06 da liberação da 1.7.11 (23.876 s para 376.302 arquivos, com as suítes; base provisória: a proteção em
  tempo real pode ter estado desligada); `--prazo` (por subprocesso longo) tem padrão derivado da estimativa. O
  `checar` traz a estimativa com a contagem limitada a 15 s (passando disso, "não medido"), e `estimar --raiz R` só
  conta, sem prazo (sem banco e sem identidade). O registro guarda início,
  fim e segundos de cada etapa (`tempos`; 1.7.12, U3);
- prazo estourado (1.7.12, U4): a árvore do subprocesso é encerrada (no Windows, `taskkill /T /F`) e vira parada na
  etapa `prazo`, com registro, trava retirada e sobra do preparo contada; antes da promoção, a raiz não foi alterada;
- `--pedido-de-parada ARQ` (1.7.12, U5; arquivo fora da raiz): se ele existe numa fronteira antes da promoção (depois
  da cópia ANTES, logo antes da promoção), o `aplicar` para com a raiz intacta; depois da promoção, é anotado e
  ignorado (parar ali deixaria a raiz sem cópia DEPOIS);
- vigia do antivírus (1.7.12, U6; scripts/vigia_antivirus.py): no início, desde `--antivirus-desde` (hora com fuso;
  sem ele, recusada) ou nas últimas 24 h, e em cada fronteira, desde o início. Para (antes da promoção, nunca
  depois) com detecção nova (1116 a 1119) na raiz, nas cópias, no preparo ou no ensaio, exclusão retirada que cobre
  uma delas ou permissão de ameaça mudada;
  os demais eventos viram aviso no registro (`antivirus`). No início, `--aceitar-antivirus "<motivo>"` (decisão do
  titular) segue mesmo assim, com o motivo no registro. A hora que encurta as 24 h não faz o papel do aceite: o início
  lê também as 24 h, e a detecção cujo arquivo pode continuar na pasta para, salvo com o aceite (lote s-pequenos).
  Fora do Windows, ou sem leitura, "não medido", sem parar; raiz na pasta temporária (os testes) não lê o antivírus;
- o `checar` confere o marcador state/banco.trava antes da cadeia de eventos (1.7.12, U7): com o do outro lado, para
  na etapa `banco`, com o que fazer e o comando do titular, sem rodar a cadeia.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import re
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import time
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:  # carregado por caminho (testes): o módulo vizinho também tem de ser achado
    sys.path.append(str(AQUI))
import bloqueio_antivirus as bloqueio  # noqa: E402  (leitura bloqueada pelo antivírus; 1.7.12, U2)
import codigo_conferido as conferido  # noqa: E402  (inventário, cópia conferida e execução isolada; #8)
import gravacao_segura as gravacao  # noqa: E402  (gravação sem seguir ligação nem vínculo físico; R177-ATU-03)
import vigia_antivirus as vigia  # noqa: E402  (eventos do Defender entre as etapas; 1.7.12, U6)
from registro_atualizacao import (GRAVADOS, Parada, _trava_banco, agora, caminho_do_registro_valido,  # noqa: E402
                                  com_ligacao, desfazer, desvio, gravar, sha, user_version,
                                  versao_do_kit)  # registro e volta

KIT = AQUI.parent / "assets" / "fundacao-kit"
INSTALAR_KIT = AQUI / "instalar_kit.py"
INVENTARIAR_HOST = AQUI / "inventariar_host.py"
INVENTARIO_HOST = Path("registry") / "inventario-host.json"  # R54: skills, plugins, MCP e hooks do host
INSTRUCOES_RAIZ = AQUI / "instrucoes_raiz.py"  # AGENTS.md e CLAUDE.md gerados na raiz (proposta 1)
CONFIGURACAO = "registry"
IGNORAR = {"__pycache__", ".pytest_cache"}
VARIAVEL_IDENTIDADE = "FUNDACAO_" + "PRINCIPAL"
TEMPO = 3600
TEMPO_INVENTARIO = 120  # inventário do host: informativo, roda depois do registro (R177-VAL-04)
MOTIVO_CLARO_LOCAL = "atualizador: cópia em claro no preparo local, cifrada logo em seguida"
# Programas do kit da skill (python_isolado; sem banco): a decisão de cifrar e a cópia cifrada (core/politica_cifra.py,
# core/backup_cifrado.py e core/copia_cifrada.py). Os argumentos vêm só deste script.
DECIDIR = """import json
from fundacao.core import politica_cifra
from fundacao.core.contracts import FundacaoError
try:
    d = politica_cifra.decidir(sys.argv[1] or None)
except FundacaoError as exc:
    print(json.dumps({"recusa": str(exc)}))
    sys.exit(1)
print(json.dumps({"modo": d["modo"], "chave": str(d["chave"]) if d.get("chave") else None, "sem_cifra": d.get("sem_cifra"),
                  "preparo_base": str(politica_cifra.pasta_de_dados() / "FundacaoIA" / "preparo-copias")}))
"""
CIFRAR = """import json
from pathlib import Path
from fundacao.core import backup_cifrado, copia_cifrada, manutencao
from fundacao.core.contracts import FundacaoError
modo, raiz, destino, rotulo, chave, extra = (sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4],
                                             Path(sys.argv[5]), Path(sys.argv[6]))
try:
    if modo == "converter":
        res = backup_cifrado.cifrar_copia(extra, destino, chave, label=rotulo, livro=raiz / "state" / "copias.jsonl")
    else:
        res = copia_cifrada.criar_cifrada(raiz, destino, rotulo, chave, preparo_local=extra)
    ver = backup_cifrado.verificar_cifrada(destino, sha256_manifesto=res["sha256_manifesto"],
                                           destinatario_esperado=res["destinatario"]["principal"])
    if not ver["ok"]:
        raise FundacaoError("a cópia cifrada não passou na conferência sem senha")
    manutencao.registrar_copia(raiz, rotulo=rotulo, criada_em=res["created_at"], destino=str(destino), cifrada=True)
except Exception as exc:
    print(json.dumps({"erro": {"tipo": type(exc).__name__, "mensagem": str(exc)[:600]}}))
    sys.exit(1)
print(json.dumps({"sha256_manifesto": res["sha256_manifesto"], "sha256_manifesto_interno": res["sha256_manifesto_interno"],
                  "destinatario": res["destinatario"]["principal"], "partes": len(res["partes"]),
                  "arquivos": len(res["files"]) if "files" in res else res["arquivos"], "created_at": res["created_at"]}))
"""
AREAS_DE_CODIGO = conferido.AREAS_DE_CODIGO  # fundacao/, templates/, tests/
RETIRADAS = "tests/testes_retirados.json"  # no kit novo: ID do teste retirado de propósito -> versão e motivo
NAO_LIBERADA = Path("state") / "restauracao-nao-liberada.json"  # marca do kit (backup.MARCA_NAO_LIBERADA)
# Dentro de aspas duplas, o PowerShell interpreta `$`, a crase e as aspas (também as tipográficas); o bash, `$`, a
# crase, as aspas, `!` (histórico) e a barra invertida antes delas ou dobrada (terceira passada).
NAO_CITAVEIS = frozenset('"$`!' + chr(0x201C) + chr(0x201D) + chr(0x201E))  # aspas, $, crase, ! e as tipográficas
TRAVA = Path("state") / "manutencao.json"  # trava de manutenção (contrato da 1.7.10; references/atualizacao-1.7.10.md)
# Medido em 31/10/2026 na raiz com os projetos migrados (cerca de 130 mil arquivos): 17,5 min para criar a cópia, 12
# para verificar e 27 para restaurar. As suítes do ensaio não foram medidas.
MEDIDO = {"arquivos": 130_000, "criar": 17.5 * 60, "verificar": 12 * 60, "restaurar": 27 * 60}
# Medido em 10/11/2026 na etapa 06 da liberação da 1.7.11 (LIBERACAO.json, tempos.06-fundacao): a atualização inteira,
# com as suítes, a instalação e a limpeza. Base PROVISÓRIA (1.7.12, U3): é um ponto só, e a proteção em tempo real do
# antivírus foi desligada às 09:24 desse dia, antes da etapa; não se mediu se voltou durante ela.
MEDIDO_1711 = {"arquivos": 376_302, "etapa_06_s": 23_876}
RESSALVA_1711 = ("medido em 10/11/2026 na etapa 06 da liberação da 1.7.11: 23.876 s para 376.302 arquivos, com as "
                 "suítes, a instalação e a limpeza; base provisória: a proteção em tempo real do antivírus foi desligada "
                 "às 09:24 desse dia, antes da etapa, e não se mediu se voltou durante ela")
# Prazo da contagem dos arquivos no `checar` (revisão da 1.7.12, rodada 1): o `verificar_fundacao.py` o chama com 60 s
# por subprocesso, e a contagem medida em 11/11/2026 neste PC, numa pasta do projeto no mesmo disco da raiz, andou entre
# 1.067 e 3.568 arquivos por segundo (fria e quente): 376 mil levariam de 105 a 350 s. Passando dele, a estimativa do
# `checar` sai como não medida, e o `estimar` conta sem prazo.
PRAZO_DA_CONTAGEM_NO_CHECAR_S = 15
JANELA_DO_ANTIVIRUS_H = 24  # sem --antivirus-desde, o início do `aplicar` lê o antivírus das últimas 24 h (U6)
CAUDA_DO_KIT = 64_000  # caracteres do stderr do kit guardados: a lista E_ANTIVIRUS pode passar de 2.000 (U2)
sonda_antivirus = None  # sonda do código real do Windows (bloqueio_antivirus.winerror_real); os testes a trocam
# O que toda mensagem que fala de restaurar ou de excluir diz sobre a detecção (1.7.12, COPIA-1). O texto canônico é o
# mesmo do kit (core/antivirus.py, lote c-copia-kit); a primeira opção é seguir sem o arquivo; nenhuma mensagem manda
# excluir pasta de `data/` da verificação do antivírus.
AVISO_AMEACA_REAL = ("A detecção pode ser ameaça real. Só restaure da quarentena um arquivo que você conhece e sabe de "
                     "onde veio. Arquivo que veio de fora (anexo, download, repositório importado, pasta data/) fica na "
                     "quarentena e sai do projeto.")
# Seguir sem o arquivo de verdade: a vigia continua parando enquanto a detecção estiver na janela lida e sem restauração
# (1009) depois dela; o passo que a tira da janela, sem restaurar nem aceitar tudo, é repetir com --antivirus-desde.
HORA_DEPOIS_DA_DETECCAO = "<hora depois da detecção, com fuso>"
SEGUIR_SEM_O_ARQUIVO = ("Primeira opção: seguir sem o arquivo detectado (ele fica na quarentena e sai do projeto) e "
                        "repetir com --antivirus-desde " + HORA_DEPOIS_DA_DETECCAO + ": o antivírus só é lido dali em "
                        "diante, e o arquivo não é restaurado.")
# Exclusão ou permissão retirada continua PARA na janela lida mesmo depois de refeita (vigia_antivirus.py:228-231,
# :276-278; a regra não muda): repetir sem a hora para de novo. O passo que segue é --antivirus-desde depois do último
# evento de configuração (rodada 3, M2).
HORA_DEPOIS_DA_MUDANCA = "<hora depois da última mudança, com fuso>"
_O_QUE_CONFERIR = ("A exclusão ou a permissão do antivírus foi retirada ou mudada: não há arquivo a deixar de lado. O "
                   "titular confere, na Segurança do Windows (Proteção contra vírus e ameaças), se as exclusões e as "
                   "permissões de ameaça estão como ele quer (nunca inclua pasta de data/ na exclusão).")
CONFERIR_A_CONFIGURACAO = (_O_QUE_CONFERIR + " Repetir sem --antivirus-desde para de novo enquanto a mudança estiver "
                           "na janela lida (até " + str(JANELA_DO_ANTIVIRUS_H) + " h), mesmo com a exclusão refeita.")
# Lote c-ponteiros (revisão c-atualizador-r3-r2-2, N1): no misto com ação que falhou, a mensagem não traz a hora; citar
# `--antivirus-desde` ao lado disso insinuaria escolher uma hora à mão e pular um arquivo que pode estar na pasta.
CONFERIR_SEM_A_HORA = (_O_QUE_CONFERIR + " Repetir do mesmo jeito para de novo enquanto a mudança estiver na janela "
                       "lida (até " + str(JANELA_DO_ANTIVIRUS_H) + " h), mesmo com a exclusão refeita.")
PASSO_DA_CONFIGURACAO = ("Depois de conferir, repita com --antivirus-desde {hora}: um segundo depois da última mudança; "
                         "o antivírus só é lido dali em diante.")
PASSO_DO_MISTO = ("Quanto ao arquivo detectado, a primeira opção é seguir sem o arquivo detectado (ele fica na "
                  "quarentena e sai do projeto). Depois de conferir a configuração, repita com --antivirus-desde "
                  "{hora}: um segundo depois do último achado. A hora vale para os dois tipos: a mudança de "
                  "configuração e a detecção saem juntas da leitura.")
# B4 (rodada 3): o Defender só tirou o arquivo se a ação foi quarentena ou remoção (`acao`, vigia_antivirus.py:270) e
# nenhum evento do mesmo caminho diz que a ação falhou (1118, 1119) ou foi outra (Clean, Allow, No action, Block...).
# Vazio ou "não se aplica" (o 1116, antes da ação) não decide; ação desconhecida conta como "pode continuar".
ACOES_QUE_TIRAM = {"quarantine", "quarentena", "remove", "remover", "remoção", "remocao", "delete"}
ACOES_NEUTRAS = {"", "not applicable", "n/a", "não aplicável", "nao aplicavel"}
ACAO_FALHOU = (1118, 1119)
ARQUIVO_PODE_CONTINUAR = ("O antivírus pode não ter tirado o arquivo detectado (a ação falhou, não foi quarentena nem "
                          "remoção, ou o arquivo foi visto de novo depois dela): ele pode continuar na pasta. O titular confere, na Segurança do Windows (Histórico "
                          "de proteção), o que aconteceu com cada arquivo antes de seguir; por isso esta mensagem não "
                          "traz a hora para repetir.")
ACEITE_DE_TUDO = ("Se, depois de conferir, quiser seguir de outro jeito, o titular decide e passa --aceitar-antivirus "
                  "\"<motivo>\", que aceita de uma vez todos os achados da janela.")
ACEITE_SEM_PASSO = ("Depois de conferir, para seguir, o titular decide e passa --aceitar-antivirus \"<motivo>\", que "
                    "aceita de uma vez todos os achados da janela.")  # sem passo dado antes (correção da rodada 3)
MAX_AVISOS_DA_COPIA, MAX_NOMES_FORA_DA_COPIA, MAX_TEXTO_DA_COPIA = 10, 50, 1000  # texto do kit é dado: tamanho limitado
MAX_CAMINHO_NA_PARADA = 300  # cada caminho de arquivo bloqueado na mensagem de parada (lote s-pequenos)
FORA_DA_JANELA_PEDIDA = "fora_da_janela_pedida"  # achado da janela padrão que a hora pedida deixa de fora e não para
# Lote s-fecho (revisão s-pequenos r2-2, B5): o aviso que só a janela padrão viu (antes da hora pedida), à parte dos
# avisos durante a atualização.
AVISO_FORA_DA_JANELA_PEDIDA = "aviso_fora_da_janela_pedida"
# O que a cópia do kit leva e deixa fora (fundacao/core/backup.py: FILE_DIRS e as exclusões;
# fundacao/core/regras_da_copia.py: REGISTROS_PADRAO).
NA_COPIA = ("fundacao", "registry", "templates", "projects", "AGENTS.md", "CLAUDE.md")
REGISTROS_NA_COPIA = ("docs", "evidence", "ferramentas", "tests", "RETOMADA.md")
FORA_DA_COPIA = {"__pycache__", ".venv", "node_modules", ".git", ".cache"}  # igual ao EXCLUDE_PARTS do kit (há teste)
# Áreas da 1.7.10 que a política de backup da raiz passa a levar (crítica do desenho, §5.1): `em-uso/`, de onde rodam as
# tarefas fora da sessão, e `.claude/projetos/`, a área do titular por projeto; depois do corte, são a única cópia.
POLITICA_1710 = ("em-uso", ".claude/projetos")
# Código 2 do `backup criar` que vale uma nova tentativa (com o WinError 5 da renomeação final, também em E_ARQUIVO).
# O E_ARQUIVO sem ele não tenta de novo: era a leitura bloqueada pelo antivírus, e cada tentativa punha mais um arquivo
# em quarentena (09 e 10/11/2026; 1.7.12, U1).
FALHA_DE_PROMOCAO = ("E_PROMOCAO",)
MAX_ERROS_DA_LIMPEZA = 20


def citar(caminho) -> str:
    """O caminho entre aspas duplas, que o PowerShell e o bash leem como um argumento só, com espaços e acentos.
    Recusa (ValueError) o que algum dos dois interpretaria dentro das aspas (NAO_CITAVEIS e caractere de controle), a
    barra invertida dobrada (o bash a reduz a uma) e a final (no bash ela escaparia a aspa de fechamento; no PowerShell
    5.1, a passagem para o programa também). Lote s-pequenos (revisão c-ponteiros r2, 8c): "controle" é toda a
    categoria Unicode C (DEL, C1, formato como RLO e largura zero, substituto, uso privado, não atribuído) e os
    separadores de linha e de parágrafo (Zl, Zp), como o `citar_raiz` do kit: o que não se vê não vai a comando."""
    texto = str(caminho)
    if (any(c in NAO_CITAVEIS or unicodedata.category(c)[0] == "C" or unicodedata.category(c) in ("Zl", "Zp")
            for c in texto) or "\\\\" in texto or texto.endswith("\\")):
        raise ValueError("caminho com caractere que o PowerShell ou o bash interpretaria entre aspas: " + texto[:200])
    return '"' + texto + '"'


def comando(script: Path, *argumentos) -> str:
    """Comando pronto para o titular colar no PowerShell ou no bash, de qualquer pasta: `python`, o caminho completo do
    script e cada caminho (`Path`) entre aspas duplas; texto passa como está. Caminho que não pode ir entre aspas com
    segurança não vira comando: volta o aviso, e o caminho fica na saída para ser citado à mão (terceira passada)."""
    try:
        partes = ["python", citar(Path(script).resolve())]
        return " ".join(partes + [citar(a) if isinstance(a, Path) else str(a) for a in argumentos])
    except ValueError as exc:
        return "(comando não montado: " + str(exc) + "; cite-o à mão)"


def tupla(v: str | None) -> tuple:
    return tuple(int(x) if x.isdigit() else x for x in re.split(r"[.\-]", v or "0"))


def arquivos_do_kit(kit: Path = KIT) -> dict[str, str]:
    """Código e modelos do kit (fora de registry/, que é configuração local): caminho -> sha256."""
    out = {}
    for p in sorted(kit.rglob("*")):
        rel = p.relative_to(kit)
        if p.is_file() and not set(rel.parts) & IGNORAR and p.suffix not in (".pyc", ".sqlite") \
                and rel.parts[0] != CONFIGURACAO:
            out[rel.as_posix()] = sha(p)
    return out


def hashes_instalados(raiz: Path) -> dict[str, str]:
    """Último hash que o `instalar_kit.py` registrou para cada arquivo (copiado ou substituído)."""
    arq = Path(raiz) / "registry" / "kit_install.json"
    conhecidos: dict[str, str] = {}
    try:
        historico = json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):  # ilegível ou trocado (R177C-B-04): o `checar` recusa o que difere
        return conhecidos
    for reg in historico if isinstance(historico, list) else []:
        if not isinstance(reg, dict):
            continue
        for chave, campo in (("copiados", "sha256"), ("identicos_registrados", "sha256"),
                             ("substituidos", "sha256_novo")):
            for item in reg.get(chave) or []:
                if isinstance(item, dict) and item.get("path") and item.get(campo):
                    conhecidos[item["path"]] = item[campo]
        for item in reg.get("orfaos_retirados") or []:  # já guardados no backup por uma atualização
            if isinstance(item, dict):
                conhecidos.pop(item.get("path"), None)
    return conhecidos


def retiradas_declaradas(kit: Path = KIT) -> dict:
    """Testes que o kit novo retirou de propósito (`tests/testes_retirados.json`): ID -> versão e motivo."""
    arq = Path(kit) / RETIRADAS
    try:
        dados = json.loads(arq.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        raise Parada("checar", "a declaração de testes retirados do kit não é JSON válido", erro=str(exc))
    if not isinstance(dados, dict) or not all(isinstance(v, dict) and str(v.get("motivo", "")).strip()
                                              for v in dados.values()):
        raise Parada("checar", "a declaração de testes retirados precisa de ID -> {versao, motivo}")
    return dados


def ambiente() -> dict:
    return {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}


def _rotulo_do_comando(cmd: list) -> str:
    """O comando em poucas palavras, sem caminho nem código: o script e as palavras do subcomando."""
    partes = [str(c) for c in cmd[1:]]
    script = next((Path(p).name for p in partes if p.endswith(".py") and "\n" not in p), None)
    return " ".join([script or "python", *[p for p in partes if re.fullmatch(r"[a-z_]+", p)][:3]])


def taskkill() -> str:
    """O `taskkill.exe` da pasta do sistema, pelo caminho completo: o nome solto passaria pela pasta atual e pela do
    python.exe antes da System32 (revisão da 1.7.12, rodada 1)."""
    return os.path.join(os.environ.get("SYSTEMROOT") or r"C:\Windows", "System32", "taskkill.exe")


def _matar_arvore(proc: subprocess.Popen) -> None:
    """No estouro do prazo: no Windows, a árvore inteira (`taskkill /T /F` pelo PID que este script abriu; um neto que
    segure os canos de saída deixaria a leitura presa); fora dele, o processo."""
    if os.name == "nt":
        try:
            subprocess.run([taskkill(), "/T", "/F", "/PID", str(proc.pid)], stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=60)
        except (OSError, subprocess.SubprocessError):
            pass
    try:
        proc.kill()
    except OSError:
        pass


def rodar(cmd: list, cwd: Path, timeout: int = TEMPO, cauda: int = 2000) -> tuple:
    """(código, JSON da saída ou None, fim do stderr, até `cauda` caracteres). A entrada fica fechada. Prazo estourado
    (1.7.12, U4): a árvore do processo é encerrada e vira Parada("prazo"), que o `aplicar` registra (antes, a exceção
    escapava sem registro, com a trava retirada só pelo `finally` e a sobra do preparo sem contar)."""
    with subprocess.Popen([str(c) for c in cmd], cwd=str(cwd), env=ambiente(), stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                          errors="replace") as proc:
        try:
            saida, erro = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            _matar_arvore(proc)
            try:
                _saida, erro = proc.communicate(timeout=60)
            except (subprocess.TimeoutExpired, OSError, ValueError):
                erro = ""
            rotulo = _rotulo_do_comando(cmd)
            raise Parada("prazo", rotulo + " passou do prazo de " + str(timeout) + " s, e o processo foi encerrado",
                         comando=rotulo, prazo_s=timeout, stderr=(erro or "")[-600:]) from None
        except BaseException:
            proc.kill()
            raise
    texto = (saida or "").strip()
    dados = None
    for inicio in (0, texto.rfind("\n{") + 1):
        try:
            dados = json.loads(texto[inicio:])
            break
        except ValueError:
            continue
    return proc.returncode, dados, (erro or "")[-cauda:]


def fundacao(codigo: Path, raiz: Path, *args: str, prazo: int = TEMPO) -> tuple:
    """CLI do kit sobre a `raiz`, rodando o código de `codigo`: o kit da skill ou uma cópia conferida do código da
    raiz, nunca a árvore viva dela (auditoria Codex Security da 1.7.6, #8)."""
    return rodar(conferido.python_isolado(codigo, conferido.CLI, "--raiz", raiz, *args), cwd=raiz, timeout=prazo,
                 cauda=CAUDA_DO_KIT)


def _hora() -> str:
    return vigia.iso(datetime.now(timezone.utc))


class Tempos(list):
    """Início, fim e segundos de cada etapa do `aplicar`, na ordem em que rodaram (1.7.12, U3): o registro passa a
    guardar o tempo de cada uma, para a próxima liberação trocar a base da estimativa pela medida."""

    @contextlib.contextmanager
    def etapa(self, nome: str):
        item, comeco = {"etapa": nome, "inicio": _hora()}, time.monotonic()
        self.append(item)
        try:
            yield item
        finally:
            item["fim"], item["segundos"] = _hora(), round(time.monotonic() - comeco, 1)


class _TemposAtuais:
    """Os `Tempos` do `aplicar` em curso, para o `_ensaio` anotar as partes dele sem mudar a assinatura (que os testes
    espiam com os nove argumentos de sempre)."""

    def __init__(self):
        self.atual: Tempos | None = None

    @contextlib.contextmanager
    def usando(self, tempos: Tempos):
        anterior, self.atual = self.atual, tempos
        try:
            yield tempos
        finally:
            self.atual = anterior


_TEMPOS_DO_APLICAR = _TemposAtuais()


def antivirus(desde: datetime, vigiadas: list) -> dict:
    """A leitura avaliada do antivírus (vigia_antivirus.situacao); os testes a trocam por um dublê."""
    return vigia.situacao(desde, vigiadas)


def _hora_depois(achados: list) -> str | None:
    """Um segundo depois do último achado, em UTC com `Z` (a vigia lê `hora >= desde`, vigia_antivirus.py:309-311);
    None sem hora legível."""
    try:
        return (max(vigia.utc(a["hora"]) for a in achados) + timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (KeyError, TypeError, ValueError):
        return None


def _arquivos_sairam(deteccoes: list) -> bool:
    """Cada caminho detectado tem, como último evento (pela hora), um cuja ação tirou o arquivo (quarentena ou remoção),
    e nenhum que diga que a ação falhou (1118, 1119) ou foi outra. Sem caminho, sem ação conhecida, redetecção depois
    da quarentena ou hora ilegível com mais de um evento: False (o arquivo pode continuar)."""
    por_caminho: dict = {}
    for achado in deteccoes:
        if not achado.get("caminhos"):
            return False  # correção da rodada 3 (r3-r1-2 B1): sem caminho não há como saber se saiu
        for caminho in achado["caminhos"]:
            por_caminho.setdefault(vigia.normalizar(caminho), []).append(achado)
    for achados in por_caminho.values():
        if len(achados) > 1:  # r3-r1-2 B2: decide o último evento do caminho, pela hora (empate: a ordem da vigia)
            try:
                achados = sorted(achados, key=lambda a: vigia.utc(a["hora"]))
            except (KeyError, TypeError, ValueError):
                return False
        acoes = [str(a.get("acao") or "").strip().casefold() for a in achados]
        if any(a.get("id") in ACAO_FALHOU for a in achados) or any(x not in ACOES_QUE_TIRAM | ACOES_NEUTRAS
                                                                   for x in acoes):
            return False
        if acoes[-1] not in ACOES_QUE_TIRAM:  # nenhuma ação que tira, ou o arquivo foi visto de novo depois dela
            return False
    return bool(por_caminho)


def _orientacao_do_antivirus(para: list | None = None) -> str:
    """O que o titular faz diante do que a vigia achou, por tipo de achado (1.7.12, COPIA-1; rodada 3, M2 e B4).
    Detecção cujo arquivo saiu: a primeira opção é seguir sem ele, repetindo com `--antivirus-desde` logo depois da
    última detecção. Exclusão ou permissão retirada: o que conferir, que repetir sem a hora para de novo, e a hora
    depois da última mudança; no misto, a hora depois do último achado, que vale para os dois. Ação que falhou ou não
    tirou o arquivo: sem hora; o arquivo pode continuar na pasta. Depois, o aceite de tudo (decisão do titular), e no
    fim o texto canônico (a detecção pode ser ameaça real)."""
    para = [a for a in (para or []) if isinstance(a, dict)]
    deteccoes = [a for a in para if a.get("regra") == "deteccao_na_pasta_vigiada"]
    configuracao = [a for a in para if a.get("regra") != "deteccao_na_pasta_vigiada"]
    sairam = not deteccoes or _arquivos_sairam(deteccoes)
    partes = [CONFERIR_A_CONFIGURACAO if sairam else CONFERIR_SEM_A_HORA] if configuracao else []
    if not sairam:
        partes.append(ARQUIVO_PODE_CONTINUAR)
    elif configuracao:
        modelo = HORA_DEPOIS_DA_DETECCAO if deteccoes else HORA_DEPOIS_DA_MUDANCA
        hora = _hora_depois(para) or modelo
        partes.append((PASSO_DO_MISTO if deteccoes else PASSO_DA_CONFIGURACAO).format(hora=hora))
    else:
        partes.append(SEGUIR_SEM_O_ARQUIVO.replace(HORA_DEPOIS_DA_DETECCAO,
                                                   _hora_depois(para) or HORA_DEPOIS_DA_DETECCAO))
    if len(para) > 1:
        partes.append("Vale para os " + str(len(para)) + " achados da janela: confira cada um antes.")
    return " ".join(partes + [ACEITE_DE_TUDO if sairam else ACEITE_SEM_PASSO, AVISO_AMEACA_REAL])


class Fronteiras:
    """O que se confere entre as etapas do `aplicar` (1.7.12, U5 e U6): o arquivo do pedido de parada e os eventos do
    antivírus desde o início. Antes da promoção, o pedido ou um achado que para viram `Parada` com a raiz intacta;
    depois dela, nunca param: viram anotação no registro (`antivirus` e `pedido_de_parada`)."""

    def __init__(self, vigiadas: list, inicio: datetime | None = None, ativa: bool = False,
                 pedido: Path | None = None):
        self.inicio, self.ativa, self.pedido = inicio or datetime.now(timezone.utc), ativa, pedido
        self.vigiadas = list(dict.fromkeys(str(v) for v in vigiadas))
        self.registro = {"inicio": vigia.iso(self.inicio), "vigiadas": self.vigiadas, "leituras": [], "achados": []}
        self.pedido_registro = None if pedido is None else {"arquivo": str(pedido)}
        self._vistos: set = set()

    def ler(self, momento: str, desde: datetime | None = None, promovida: bool = False,
            rotulo_para: str = "para", rotulo_aviso: str = "aviso") -> dict:
        try:
            res = antivirus(desde or self.inicio, self.vigiadas)
        except Exception as exc:  # noqa: BLE001 — a vigia é diagnóstico: falhar nela é "não medido", não queda
            res = {"medido": False, "motivo": "a leitura falhou (" + type(exc).__name__ + "; não medido)",
                   "para": [], "avisos": [], "codigo": vigia.NAO_MEDIDO}
        leitura = {"momento": momento, "lido_em": res.get("lido_em") or _hora(), "medido": res.get("medido"),
                   "codigo": res.get("codigo")}
        if res.get("medido"):
            leitura.update(eventos=res.get("eventos"), para=len(res.get("para", [])),
                           avisos=len(res.get("avisos", [])))
            if res.get("parcial"):  # no teto de eventos: "medido em parte"
                leitura.update(parcial=True, motivo=res.get("motivo"))
        else:
            leitura["motivo"] = res.get("motivo")
        self.registro["leituras"].append(leitura)
        for nivel in ("para", "avisos"):
            for achado in res.get(nivel, []):
                chave = json.dumps(achado, sort_keys=True, ensure_ascii=False, default=str)
                if chave not in self._vistos:
                    self._vistos.add(chave)
                    rotulo = (rotulo_aviso if nivel == "avisos"
                              else "aviso_depois_da_promocao" if promovida else rotulo_para)
                    self.registro["achados"].append({**achado, "nivel": rotulo, "momento": momento})
        if res.get("nuvem"):
            self.registro["nuvem"] = sorted(set(self.registro.get("nuvem", [])) | set(res["nuvem"]))
        return res

    def passar(self, momento: str, promovida: bool = False) -> None:
        """Uma fronteira entre etapas: `momento` diz onde (por exemplo, "antes da promoção")."""
        if self.pedido is not None and os.path.lexists(self.pedido):
            if not promovida:
                self.pedido_registro["visto"] = momento
                raise Parada("pedido de parada", "parada pedida entre etapas (" + momento + "): a atualização parou, "
                             "e a raiz NÃO foi alterada", pedido_de_parada=str(self.pedido))
            if "ignorado" not in self.pedido_registro:
                self.pedido_registro.update(visto=momento, ignorado="depois da promoção a atualização segue até a "
                                            "cópia DEPOIS: parar ali deixaria a raiz sem cópia DEPOIS")
        if not self.ativa:
            return
        res = self.ler(momento, promovida=promovida)
        if res.get("para") and not promovida:
            raise Parada("antivirus", "o antivírus registrou, durante a atualização, o que a faz parar " + momento
                         + ": " + "; ".join(_frase_da_vigia(a) for a in res["para"][:3]) + ". A raiz NÃO foi alterada. "
                         + _orientacao_do_antivirus(res["para"]), antivirus=res["para"][:20])

    def eventos_de(self, caminhos: list) -> list:
        """Os achados de detecção já lidos que citam um destes caminhos (ameaça, hora e processo; U2 com U6)."""
        alvo = {vigia.normalizar(c) for c in caminhos}
        return [a for a in self.registro["achados"]
                if any(vigia.normalizar(c) in alvo for c in a.get("caminhos", []))][:20]


def _fronteiras(raiz: Path, vigiadas: list, pedido: Path | None, desde: datetime | None,
                aceitar: str | None) -> Fronteiras:
    """As fronteiras do `aplicar`, com a primeira leitura do antivírus (o início, T0), antes de qualquer escrita:
    desde `--antivirus-desde` ou nas últimas JANELA_DO_ANTIVIRUS_H horas. Achado que para recusa começar, salvo com
    `--aceitar-antivirus "<motivo>"` (decisão do titular, registrada). O arquivo do pedido de parada tem de ficar fora
    da raiz e ainda não existir. Raiz na pasta temporária (os testes) não lê o antivírus."""
    if pedido is not None:
        pedido = Path(os.path.abspath(pedido))
        if _dentro_da_raiz(pedido, raiz):
            raise Parada("checar", "o arquivo do pedido de parada (" + str(pedido) + ") fica dentro da raiz: use um "
                         "fora dela; nada foi alterado")
        if os.path.lexists(pedido):
            raise Parada("pedido de parada", "o arquivo do pedido de parada já existe antes de começar (" + str(pedido)
                         + "): apague-o ou use outro; nada foi alterado")
    ativa = not em_pasta_temporaria(raiz)
    fronteiras = Fronteiras([Path(os.path.abspath(v)) for v in vigiadas], ativa=ativa, pedido=pedido)
    if not ativa:
        fronteiras.registro["nao_lido"] = "raiz de ensaio na pasta temporária: o antivírus não é lido"
        return fronteiras
    padrao = fronteiras.inicio - timedelta(hours=JANELA_DO_ANTIVIRUS_H)
    encurta = desde is not None and vigia.utc(desde) > vigia.utc(padrao)
    if desde is not None:  # correção da rodada 3 (r3-r1-2 B3): quem audita vê que a janela foi a pedida, não a padrão
        fronteiras.registro["desde_pedido"] = {"desde": vigia.iso(desde), "janela_padrao_h": JANELA_DO_ANTIVIRUS_H,
                                               "desde_padrao": vigia.iso(padrao), "encurta": encurta}
    desde = desde or padrao
    fronteiras.registro["desde_no_inicio"] = vigia.iso(desde)
    res = fronteiras.ler("no início", desde)
    para, quando = list(res.get("para") or []), "desde " + vigia.iso(desde)
    if encurta:  # lote s-pequenos (R2-ATUALIZADOR-1): a hora pedida não faz o papel do aceite
        para, quando = _janela_padrao_no_inicio(fronteiras, padrao, desde, para, quando)
    if para:
        if not aceitar:
            raise Parada("antivirus", "o antivírus registrou, " + quando + ", o que impede começar: "
                         + "; ".join(_frase_da_vigia(a) for a in para[:3]) + ". Nada foi alterado. "
                         + _orientacao_do_antivirus(para), antivirus=para[:20])  # o aceite vai nela
        fronteiras.registro["aceito"] = {"motivo": aceitar, "achados": len(para)}
    return fronteiras


def _janela_padrao_no_inicio(fronteiras: Fronteiras, padrao: datetime, desde: datetime, para: list,
                             quando: str) -> tuple:
    """Lote s-pequenos (R2-ATUALIZADOR-1): com `--antivirus-desde` que encurta a janela padrão, o início lê também a
    padrão. Detecção que para e cujo arquivo pode continuar na pasta (`_arquivos_sairam` falso: a ação falhou, não o
    tirou ou ele foi visto de novo) entra nos achados que exigem `--aceitar-antivirus`, como sem a hora. A hora pronta
    que a mensagem dá para o arquivo que saiu (quarentena ou remoção) continua seguindo sem aceite.
    Correção da revisão s-pequenos r1-2: B4, o que esta leitura acha e não entra (mudança de configuração anterior à
    hora pedida, detecção cujo arquivo saiu) fica no registro com o nível FORA_DA_JANELA_PEDIDA, não "para"; B2, no
    caso misto (a janela pedida também para), a mensagem diz a janela padrão e as detecções acrescentadas vêm primeiro
    (só as 3 primeiras viram frase)."""
    momento = "no início, janela padrão (a hora pedida a encurta)"
    antes = fronteiras.ler(momento, padrao, rotulo_para=FORA_DA_JANELA_PEDIDA,
                           rotulo_aviso=AVISO_FORA_DA_JANELA_PEDIDA)
    deteccoes = [a for a in antes.get("para") or [] if isinstance(a, dict)
                 and a.get("regra") == "deteccao_na_pasta_vigiada"]
    novas = [] if not deteccoes or _arquivos_sairam(deteccoes) else [a for a in deteccoes if a not in para]
    if not novas:
        return para, quando
    for item in fronteiras.registro["achados"]:  # B4: só o que entra nos achados que exigem o aceite fica "para"
        if item.get("momento") == momento and {k: v for k, v in item.items() if k not in ("nivel", "momento")} in novas:
            item["nivel"] = "para"
    quando = ("desde " + vigia.iso(padrao) + " (a janela padrão, de " + str(JANELA_DO_ANTIVIRUS_H) + " h; a hora "
              "pedida, " + vigia.iso(desde) + ", deixa de fora um arquivo que pode continuar na pasta e não vale "
              "como aceite)")
    return novas + para, quando


# --------------------------------------------------------------------- fundação viva com dados reais (1.7.10)
def _wsl_do_sistema() -> str | None:
    """Caminho absoluto do wsl.exe da pasta de sistema do Windows (`SystemRoot` ou `windir`, `System32`), como o kit faz
    em core/wsl_estado.py (não o importa: o atualizador pode rodar com kit antigo). Nunca o nome nu, que o CreateProcess
    buscaria primeiro na pasta atual (1.7.12, H4a). None sem a variável ou sem o arquivo."""
    raiz = os.environ.get("SystemRoot") or os.environ.get("windir")
    if not raiz:
        return None
    exe = Path(raiz) / "System32" / "wsl.exe"
    return str(exe) if exe.is_file() else None


def _pasta_de_sistema_definida() -> bool:
    """`SystemRoot` ou `windir` existe no ambiente. No Windows, sem as duas não se sabe onde está o wsl.exe: é "não
    medido", nunca "nenhuma distribuição" (a regra da medida; o kit também trata assim)."""
    return bool(os.environ.get("SystemRoot") or os.environ.get("windir"))


def wsl_em_uso(nome_sistema: str = os.name) -> list:
    """Distribuições do WSL em execução (fora o docker-desktop), como no liberar.py: o banco da fundação não pode ser
    aberto pelo Windows e pelo WSL ao mesmo tempo (RETOMADA da fundação). Só no Windows: dentro do Ubuntu, o wsl.exe
    do Windows aparece pela interop e listaria a própria distribuição, derrubando a sessão (1.7.10). O wsl.exe é o da
    pasta de sistema, pelo caminho completo (1.7.12, H4a)."""
    if nome_sistema != "nt":
        return []
    if not _pasta_de_sistema_definida():
        return ["(não foi possível consultar o WSL)"]
    exe = _wsl_do_sistema()
    if exe is None:
        return []
    try:
        r = subprocess.run([exe, "-l", "--running", "-q"], capture_output=True, timeout=60, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return ["(não foi possível consultar o WSL)"]
    texto = r.stdout.decode("utf-16-le", "replace") if b"\x00" in r.stdout else r.stdout.decode("utf-8", "replace")
    return [n.strip() for n in texto.replace("\x00", "").splitlines() if n.strip() and "docker" not in n.lower()]


def em_pasta_temporaria(caminho: Path) -> bool:
    """Raiz de ensaio na pasta temporária do sistema (a dos testes): nenhuma sessão do Ubuntu abre o banco dela."""
    try:
        return Path(os.path.realpath(caminho)).is_relative_to(Path(os.path.realpath(tempfile.gettempdir())))
    except (OSError, ValueError):
        return False


def sem_wsl(etapa: str, raiz: Path) -> dict:
    em_uso = wsl_em_uso()
    if em_uso and not em_pasta_temporaria(raiz):
        raise Parada(etapa, "WSL em execução (" + ", ".join(em_uso) + "): feche-o (wsl --shutdown) e repita; o banco "
                     "da fundação não pode ser aberto pelos dois lados, e nada foi alterado nesta etapa",
                     wsl_em_uso=em_uso)
    return {"em_uso": em_uso, "conferido_em": agora(), **({"so_registrado": "raiz de ensaio na pasta temporária"}
                                                           if em_uso else {})}


def conferir_a_trava(raiz: Path) -> str:
    """Como o titular confere a trava que já existe (1.7.12, lote c-ponteiros): o `manutencao situacao`, que só lê e
    diz se ela é viva, velha ou se não dá para saber, e mostra o segundo comando só para a velha. Roda pelo kit da skill
    (`cd` na pasta dele): o kit da raiz é o de antes da atualização e pode não ter o comando (veio na 1.7.12). A raiz
    vai pela mesma citação dos outros comandos (`citar`); sem ela, a conferência é à mão.
    Revisão c-ponteiros r1-2: dois passos, um de cada vez (M1: com `cd x; y`, o `cd` que falha deixa o python rodar o
    pacote da pasta atual); o kit com curinga do Set-Location (`[`, `]`, `*`, `?`, M1) e a raiz ou o kit com caractere
    da categoria Unicode C (B1; desde o lote s-pequenos, o `citar` geral também a recusa) não viram comando.
    Lote s-pequenos (revisão c-ponteiros r2-1, defeito 1): a explicação de cada passo vem depois de `#`, que o
    PowerShell e o bash leem como comentário: quem copia a linha inteira a partir do comando não leva texto que o shell
    recusaria (o parêntese colado ao comando fazia o PowerShell recusar a linha)."""
    try:
        if any(c in "[]*?" for c in str(KIT)):
            raise ValueError("curinga no caminho do kit")
        kit, alvo = citar(KIT), citar(raiz)
    except ValueError:
        return ("não a tire à mão: confira à mão o pid e o host dela, ou rode o `manutencao situacao` do kit da "
                "skill (só lê; o comando pronto ficou de fora: o caminho tem caractere que o PowerShell ou o bash "
                "interpretaria entre aspas)")
    return ("não a tire à mão: confira-a em dois passos, um comando de cada vez (o que vem depois de # é só "
            "explicação: o terminal o ignora). Primeiro: cd " + kit + " # a pasta do kit da skill; se ele der erro, "
            "pare aqui e não rode o segundo. Depois: python -B -m fundacao --raiz " + alvo + " manutencao situacao "
            "# só lê; siga o que ele disser")


def travar(raiz: Path, motivo: str) -> dict:
    """Grava a trava de manutenção (arquivo novo, sem seguir ligação). Trava que já existe recusa: outra manutenção em
    andamento ou uma trava que ficou de uma que caiu no meio, que o titular confere pelo `manutencao situacao`."""
    dados = {"motivo": motivo, "pid": os.getpid(), "host": socket.gethostname(), "desde": agora()}
    bruto = (json.dumps(dados, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
    if gravacao.com_ligacao(raiz, TRAVA.as_posix()):
        raise Parada("trava", "state/ ou a trava de manutenção é ligação (link simbólico ou junção): nada foi alterado")
    try:
        gravacao.criar(raiz / TRAVA, bruto)
    except FileExistsError:
        raise Parada("trava", "já há uma trava de manutenção em " + TRAVA.as_posix() + " (outra manutenção em andamento "
                     "ou uma que caiu no meio e deixou a trava): " + conferir_a_trava(raiz) + "; depois repita; nada "
                     "foi alterado") from None
    except OSError as exc:
        raise Parada("trava", "a trava de manutenção não foi gravada (" + type(exc).__name__ + "): nada foi alterado")
    return {"arquivo": TRAVA.as_posix(), "sha256": hashlib.sha256(bruto).hexdigest(), **dados}


def destravar(raiz: Path, trava: dict) -> dict:
    """Tira a trava que este `aplicar` gravou — a mesma, pelo hash, sem seguir ligação —, também na falha. A trava
    trocada no meio do caminho fica, com o motivo."""
    alvo = raiz / TRAVA
    try:
        st = os.lstat(alvo)
        if gravacao.e_ligacao(st) or not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
            return {"removida": False, "motivo": "a trava virou ligação, pasta ou vínculo físico: confira"}
        if hashlib.sha256(alvo.read_bytes()).hexdigest() != trava["sha256"]:
            return {"removida": False, "motivo": "a trava foi trocada durante o aplicar: confira antes de apagar"}
        os.unlink(alvo)
    except FileNotFoundError:
        return {"removida": False, "motivo": "a trava já não existia"}
    except OSError as exc:
        return {"removida": False, "motivo": "a trava não saiu (" + type(exc).__name__ + "): apague " + str(alvo)}
    return {"removida": True}


def _rel_incluida_segura(rel, raiz: Path | None = None) -> bool:
    """O mesmo filtro do kit (core/regras_da_copia.py, motivo_da_politica; revisão de segurança da 1.7.10, KIT-F2):
    caminho relativo não vazio, sem unidade, raiz, `:` nem `..`, que não é a própria raiz (`.`); a primeira parte, sem
    caixa e sem ponto ou espaço no fim (`State`, `state.`, `state `), não é `state` nem `.git`; com `raiz`, o caminho
    resolvido fica dentro dela e fora de `<raiz>/state` e `<raiz>/.git` (a ligação do fim a cópia não segue: passa).
    Há teste de igualdade com o kit."""
    if not isinstance(rel, str) or not rel.strip() or ":" in rel or "\0" in rel:
        return False
    p, partes = Path(rel), [x for x in rel.replace("\\", "/").split("/") if x not in ("", ".")]
    if (p.is_absolute() or p.drive or p.root or not partes or any(not x.rstrip(". ") for x in partes)
            or partes[0].rstrip(". ").casefold() in ("state", ".git")):
        return False
    if raiz is None:
        return True
    try:
        if gravacao.e_ligacao(os.lstat(raiz / rel)):
            return True  # a cópia do kit não segue a ligação do fim: nada de lá entra (e contar_arquivos a pula)
    except OSError:
        pass
    real, alvo = Path(os.path.realpath(raiz)), Path(os.path.realpath(raiz / rel))
    protegidas = [Path(os.path.realpath(raiz / nome)) for nome in ("state", ".git")]
    return alvo != real and alvo.is_relative_to(real) and not any(alvo == x or alvo.is_relative_to(x)
                                                                   for x in protegidas)


def _incluidos(raiz: Path) -> list:
    """O que a cópia do kit leva além do kit e do banco: a lista `incluir` de registry/backup_policy.json (com o mesmo
    filtro do kit: `_rel_incluida_segura`) ou o padrão."""
    try:
        incluir = json.loads((raiz / "registry" / "backup_policy.json").read_text(encoding="utf-8")).get("incluir")
    except (OSError, ValueError, AttributeError):
        incluir = None
    return ([x for x in incluir if _rel_incluida_segura(x, raiz)] if isinstance(incluir, list)
            else list(REGISTROS_NA_COPIA))


def _politica_recusada(raiz: Path) -> str | None:
    """O que o kit novo recusaria em registry/backup_policy.json — já com as áreas que `politica_de_backup` acrescenta
    antes da cópia DEPOIS —, como o `registros_incluidos` dele: ilegível, fora do formato ou com caminho que
    `_rel_incluida_segura` recusa. Revisão de segurança da 1.7.10 (KIT-F2, correções da revisão 1): a cópia ANTES e o
    ensaio rodam com o kit da raiz, que pode aceitar `state ` ou `.GIT`; a recusa só viria na cópia DEPOIS, com a raiz
    já promovida. O `checar` a mostra antes de qualquer cópia; None se não há o que recusar."""
    arq = raiz / "registry" / "backup_policy.json"
    try:
        dados = json.loads(arq.read_text(encoding="utf-8")) if arq.is_file() else {"incluir": list(REGISTROS_NA_COPIA)}
    except (OSError, ValueError) as exc:
        return "registry/backup_policy.json ilegível (" + type(exc).__name__ + "): corrija o JSON"
    incluir = dados.get("incluir") if isinstance(dados, dict) else None
    if not isinstance(incluir, list) or not all(isinstance(x, str) and x.strip() for x in incluir):
        return "registry/backup_policy.json fora do formato {\"incluir\": [caminhos relativos]}: corrija a lista"
    ruins = [x for x in dict.fromkeys([*incluir, *POLITICA_1710]) if not _rel_incluida_segura(x, raiz)]
    if not ruins:
        return None
    return ("a política de backup (registry/backup_policy.json) tem caminho que a cópia do kit novo recusa ("
            + ", ".join(repr(x)[:80] for x in ruins[:5]) + "): só caminhos relativos dentro da raiz, fora de state/ e "
            ".git em qualquer grafia (caixa, ponto ou espaço no fim) e sem ligação no meio que leve a eles ou para fora; "
            "tire ou corrija a entrada e repita")


def politica_de_backup(raiz: Path) -> dict:
    """Acrescenta POLITICA_1710 à lista `incluir` de registry/backup_policy.json (a política é da raiz, não vem do kit);
    sem o arquivo, ele nasce com a lista padrão do kit mais essas. Só acrescenta, e o `desfazer` não a volta: a lista
    maior também vale para o kit anterior. Política ilegível, fora do formato ou com ligação no caminho fica como está,
    com o motivo (o resumo avisa)."""
    rel = "registry/backup_policy.json"
    arq = raiz / rel
    try:
        if gravacao.com_ligacao(raiz, rel):
            return {"mudou": False, "erro": "registry/ ou a política é ligação: nada foi gravado"}
        atual = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else None
    except (OSError, ValueError) as exc:
        return {"mudou": False, "erro": "política ilegível (" + type(exc).__name__ + ")"}
    if atual is not None and not (isinstance(atual, dict) and isinstance(atual.get("incluir"), list)):
        return {"mudou": False, "erro": "política fora do formato {\"incluir\": [...]}"}
    dados = atual or {"schema_version": "fundacao.backup_policy/1", "incluir": list(REGISTROS_NA_COPIA)}
    faltam = [x for x in POLITICA_1710 if x not in dados["incluir"]]
    if not faltam:
        return {"mudou": False}
    texto = (json.dumps({**dados, "incluir": [*dados["incluir"], *faltam]}, ensure_ascii=False, indent=2)
             + "\n").encode("utf-8")
    try:
        gravacao.publicar(arq, texto)
    except OSError as exc:
        return {"mudou": False, "erro": "a política não foi gravada: " + str(exc)[:200]}
    return {"mudou": True, "criada": atual is None, "acrescentados": faltam,
            "sha256": hashlib.sha256(texto).hexdigest()}


def _resumo_politica(politica: dict) -> list:
    if politica.get("mudou"):
        return ["A cópia de segurança passa a levar também " + ", ".join(politica["acrescentados"])
                + " (registry/backup_policy.json" + (", criado" if politica.get("criada") else "") + ")."]
    if politica.get("erro"):
        return ["Atenção: a política de backup não foi ampliada (" + politica["erro"] + "); acrescente à mão em "
                "registry/backup_policy.json, na lista incluir: " + ", ".join(POLITICA_1710) + "."]
    return []


class ContagemInterrompida(Exception):
    """A contagem passou do prazo dado (o `checar`): `contados` é o que deu para contar até ali."""

    def __init__(self, contados: int):
        super().__init__("contagem interrompida no prazo")
        self.contados = contados


def contar_arquivos(raiz: Path, prazo_s: float | None = None) -> int:
    """Arquivos que a cópia levaria (as pastas do kit e os registros incluídos, sem as pastas e os nomes que ela deixa
    fora), contados sem seguir ligação e sem ler conteúdo. Com `prazo_s`, ContagemInterrompida ao passar dele."""
    total, pilha = 0, [raiz / rel for rel in (*NA_COPIA, *_incluidos(raiz))]
    limite, vistos = (None if prazo_s is None else time.monotonic() + prazo_s), 0
    while pilha:
        if limite is not None and vistos % 256 == 0 and time.monotonic() >= limite:
            raise ContagemInterrompida(total)
        vistos += 1
        atual = pilha.pop()
        try:
            st = os.lstat(atual)
        except OSError:
            continue
        if gravacao.e_ligacao(st):
            continue
        if stat.S_ISREG(st.st_mode):
            total += atual.name not in (".env", "state.sqlite", "state.sqlite-wal", "state.sqlite-shm")
        elif stat.S_ISDIR(st.st_mode) and atual.name not in FORA_DA_COPIA:
            try:
                pilha += [Path(e.path) for e in os.scandir(atual)]
            except OSError:
                continue
    return total


def estimar(raiz: Path, prazo_s: float | None = None) -> dict:
    """Tempo das duas cópias e da restauração do ensaio pela proporção do número de arquivos com a medida de 31/10 (o
    detalhe por etapa, sem as suítes) e o total da atualização pela medida de 10/11 (`total_com_suites_s`, base
    provisória: RESSALVA_1711; 1.7.12, U3). `completa` e `contagem_s` dizem se a contagem terminou e quanto levou;
    com `prazo_s` (o `checar`) e a contagem passando dele, não há estimativa (não medido): o `estimar` conta sem
    prazo."""
    comeco = time.monotonic()
    try:
        n = contar_arquivos(raiz, prazo_s)
    except ContagemInterrompida as exc:
        return {"completa": False, "arquivos": None, "contados_ate_o_prazo": exc.contados,
                "contagem_s": round(time.monotonic() - comeco, 1), "prazo_da_contagem_s": prazo_s,
                "motivo": "não medido: a contagem dos arquivos passou de " + str(prazo_s) + " s no `checar` (que "
                          "outros scripts chamam com prazo curto); para a estimativa, rode `estimar --raiz`, que "
                          "conta sem prazo"}
    contagem_s = round(time.monotonic() - comeco, 1)
    escala = n / MEDIDO["arquivos"]
    copia = (MEDIDO["criar"] + MEDIDO["verificar"]) * escala
    segundos = {"copia_antes": round(copia), "restauracao_do_ensaio": round(MEDIDO["restaurar"] * escala),
                "copia_depois": round(copia)}
    total = round(n * MEDIDO_1711["etapa_06_s"] / MEDIDO_1711["arquivos"])
    return {"completa": True, "contagem_s": contagem_s, "arquivos": n, "segundos": segundos,
            "minutos": max(1, round(sum(segundos.values()) / 60)),
            "base": "medido em 31/10/2026: cerca de 17 min para criar e 12 para verificar uma cópia de 130 mil "
                    "arquivos e 27 para restaurar", "fora_da_estimativa": "no detalhe por etapa, as suítes de testes "
                    "do ensaio, a instalação e a nova tentativa da cópia ANTES, se a promoção falhar",
            "total_com_suites_s": total, "minutos_com_suites": max(1, round(total / 60)), "base_do_total": RESSALVA_1711}


def _rotulo_do_erro(caminho: str, pasta: Path) -> str:
    """Caminho do item que sobrou na pasta do atualizador, sem expor nome de caso: as 3 primeiras partes e, se houver
    mais, um hash curto do resto. A cópia de ensaio tem a fundação inteira, inclusive projects/<p>/data/<documento>:
    `raiz/projects/<p>` localiza a área sem levar o nome do caso para as saídas."""
    try:
        rel = Path(os.path.relpath(caminho, pasta))
    except ValueError:
        return os.path.basename(caminho)[:200]
    partes = rel.parts
    if len(partes) <= 3:
        return rel.as_posix()[:200]
    resto = hashlib.sha256("/".join(partes[3:]).encode("utf-8", "replace")).hexdigest()[:8]
    return (Path(*partes[:3]).as_posix() + "/<" + resto + ">")[:200]


def limpar(pasta: Path) -> dict:
    """Apaga a pasta que o próprio atualizador criou (o ensaio ou o código conferido), de baixo para cima e sem seguir
    ligação: a ligação sai como ligação, e o destino dela não é tocado. No Windows, o item somente leitura dentro dela
    perde a marca e é tentado de novo — só dentro desta pasta. Conta o que saiu e o que sobrou (arquivos, pastas,
    ligações e bytes), com os primeiros erros; nada é escondido."""
    res = {"pasta": str(pasta), "apagados": 0, "erros": []}
    if not os.path.lexists(pasta):
        return {**res, "limpa": True, "sobra": {"arquivos": 0, "pastas": 0, "ligacoes": 0, "bytes": 0}}

    def remover(caminho: str, st: os.stat_result) -> None:
        eh_pasta = stat.S_ISDIR(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & 0x10)
        apagar = os.rmdir if eh_pasta and (os.name == "nt" or not stat.S_ISLNK(st.st_mode)) else os.unlink
        for tentativa in (1, 2):
            try:
                apagar(caminho)
                res["apagados"] += 1
                return
            except FileNotFoundError:
                return
            except PermissionError as exc:
                erro = exc
                if tentativa == 1 and os.name == "nt" and not gravacao.e_ligacao(st):
                    try:
                        os.chmod(caminho, stat.S_IWRITE | stat.S_IREAD)  # só a marca somente leitura do Windows
                        continue
                    except OSError:
                        pass
                break
            except OSError as exc:
                erro = exc
                break
        if len(res["erros"]) < MAX_ERROS_DA_LIMPEZA:
            res["erros"].append(type(erro).__name__ + ": " + _rotulo_do_erro(caminho, pasta))

    pastas, pilha = [], [str(pasta)]
    while pilha:
        atual = pilha.pop()
        try:
            st = os.lstat(atual)
        except OSError:
            continue
        if stat.S_ISDIR(st.st_mode) and not gravacao.e_ligacao(st):
            pastas.append((atual, st))
            try:
                pilha += [e.path for e in os.scandir(atual)]
            except OSError as exc:
                if len(res["erros"]) < MAX_ERROS_DA_LIMPEZA:
                    res["erros"].append(type(exc).__name__ + ": " + _rotulo_do_erro(atual, pasta))
        else:
            remover(atual, st)
    for atual, st in reversed(pastas):  # as de baixo antes das de cima
        remover(atual, st)
    res["sobra"] = sobra(Path(pasta))
    res["limpa"] = not os.path.lexists(pasta)
    return res


def sobra(pasta: Path) -> dict:
    """O que existe na pasta (arquivos, pastas, ligações e bytes), contado sem seguir ligação e sem ler conteúdo."""
    conta, pilha = {"arquivos": 0, "pastas": 0, "ligacoes": 0, "bytes": 0}, [str(pasta)]
    while pilha:
        atual = pilha.pop()
        try:
            st = os.lstat(atual)
        except OSError:
            continue
        if gravacao.e_ligacao(st):
            conta["ligacoes"] += 1
        elif stat.S_ISDIR(st.st_mode):
            conta["pastas"] += 1
            try:
                pilha += [e.path for e in os.scandir(atual)]
            except OSError:
                continue
        else:
            conta["arquivos"] += 1
            conta["bytes"] += st.st_size
    return conta


def sobra_do_preparo(destino: Path) -> dict:
    """O que sobrou das pastas de preparo do kit ao lado do destino (`.<rótulo>.preparo-<hex>`) depois de uma promoção
    que falhou: contado, não apagado — tem os dados da fundação; apagar é do titular, pela Lixeira."""
    pastas = sorted(destino.parent.glob("." + destino.name + ".preparo-*")) if destino.parent.is_dir() else []
    total = {"pastas_de_preparo": [p.name for p in pastas], "arquivos": 0, "pastas": 0, "ligacoes": 0, "bytes": 0}
    for p in pastas:
        for chave, valor in sobra(p).items():
            total[chave] += valor
    return total


def falha_de_promocao(codigo: int | None, erro: str) -> bool:
    """`backup criar` que falhou na promoção da cópia: código 2 com E_PROMOCAO, ou o WinError 5 (a renomeação final de
    31/10, que vem como E_ARQUIVO). O E_ARQUIVO sem ele não conta (1.7.12, U1)."""
    if codigo != 2:
        return False
    try:
        dados = json.loads(erro.strip().splitlines()[-1]) if erro.strip() else {}
    except ValueError:
        dados = {}
    info = dados.get("error") if isinstance(dados, dict) else None  # `error` pode vir como texto ou lista
    tipo = info.get("code") if isinstance(info, dict) else None
    return tipo in FALHA_DE_PROMOCAO or re.search(r"WinError 5\b", erro) is not None


def leitura_bloqueada(erro: str, saida=None, dentro_de=()) -> dict | None:
    """A leitura bloqueada pelo antivírus numa saída do kit (1.7.12, U2): {"formato", "bloqueados", "total"} ou None.
    Kit novo: a conferência devolve `bloqueados_pelo_antivirus` e a restauração `bloqueados` (K3), e a cópia, o erro
    E_ANTIVIRUS; kit antigo (o da raiz, que a cópia ANTES roda): E_ARQUIVO com Errno 22, pela sonda, só com o caminho
    dentro de `dentro_de`. Sem casar, None: segue o comportamento de antes."""
    if isinstance(saida, dict):
        lista = saida.get("bloqueados_pelo_antivirus") or saida.get("bloqueados")
        if isinstance(lista, list) and lista:
            return bloqueio.bloqueados_do_kit(lista, saida.get("total_bloqueados"))
    return bloqueio.do_erro_da_cli(erro or "", dentro_de, sonda_antivirus)


def _parada_do_bloqueio(etapa: str, quem: str, achado: dict, promovida: bool = False, da_copia: bool = False,
                        **detalhes) -> Parada:
    """A parada da leitura bloqueada, em português simples, com o caminho (até três) e sem nova tentativa. Lote s-fecho
    (CONSOLIDADO-R2 §4, item 18): com `da_copia` (a conferência da cópia e a restauração do ensaio), o texto diz que o
    arquivo bloqueado é o da cópia; o aviso de ameaça real (o mesmo do kit) fala do arquivo do projeto."""
    itens, total = achado.get("bloqueados") or [], achado.get("total")
    if len(itens) == 1 and itens[0].get("nivel"):
        como = bloqueio.frase(itens[0])
    else:
        como = ("o antivírus do Windows bloqueou a leitura de " + (str(total) if isinstance(total, int) else "um ou "
                "mais") + " arquivo(s)")
    onde = (" ao ler " + ", ".join(_texto_do_kit(str(i["caminho"]), MAX_CAMINHO_NA_PARADA) for i in itens[:3])
            + (" e outros" if len(itens) > 3 else "") if itens else "")  # lote s-pequenos: o nome é dado
    if promovida:  # rodada 3: a raiz já está no kit novo; o passo é uma cópia nova, não outro `aplicar`
        fim = ("a raiz já está no kit novo, e esta cópia não saiu. Ler de novo o arquivo bloqueado faz o antivírus "
               "agir outra vez. Primeira opção: seguir sem o arquivo detectado (ele fica na quarentena e sai do "
               "projeto) e fazer uma cópia nova da raiz, numa pasta nova (`backup criar` do kit); o `aplicar` já "
               "terminou a troca do kit e não precisa rodar outra vez.")
    else:
        fim = "nada mudou na raiz. Ler de novo o arquivo bloqueado faz o antivírus agir outra vez. " + SEGUIR_SEM_O_ARQUIVO
    nota = (" Aqui o arquivo bloqueado é o da cópia, na pasta das cópias, não o que está no projeto." if da_copia
            else "")
    return Parada(etapa, quem + " parou" + onde + ": " + como + "; " + fim + " " + AVISO_AMEACA_REAL + nota
                  + " Veja a orientação 'Cópia e antivírus' (fluxo C9)",
                  leitura_bloqueada_pelo_antivirus=achado, **detalhes)


def suite(origem: Path, arquivos: dict, padrao: str, copia: Path, prazo: int = TEMPO) -> dict:
    """Suíte de conformidade numa cópia conferida de `origem` (só os `arquivos`, caminho -> sha256, e registry/, que
    os testes do kit copiam, sem as cópias do código guardadas pela promoção; R177-ATU-01), com os módulos enumerados
    da lista: total, ids das falhas e pulados."""
    try:
        conferido.preparar_copia(origem, arquivos, copia, dados=(CONFIGURACAO,))
    except (ValueError, OSError) as exc:
        raise Parada("ensaio", "a cópia dos testes não conferiu com a lista (" + str(exc)[:300] + "): algo mudou nas "
                     "áreas de código depois do `checar`; a raiz NÃO foi alterada")
    modulos = conferido.modulos_de_teste(arquivos, padrao)
    _code, dados, erro = rodar(conferido.python_isolado(copia, conferido.RUNNER, json.dumps(modulos)), cwd=copia,
                               timeout=prazo)
    if not isinstance(dados, dict):
        return {"total": 0, "falhas": ["suite-nao-rodou: " + erro[-300:]], "pulados": 0}
    return dados


def cadeia_de_eventos(raiz: Path) -> tuple:
    """(íntegra?, detalhes) da cadeia de eventos da raiz, recalculada pelo kit da skill com o banco aberto somente
    leitura: nada da raiz é importado e nada é escrito (#8). `eventos verificar` sai com código 0 mesmo com a cadeia
    quebrada; por isso vale `cadeia_integra`, não o código de saída."""
    code, dados, erro = rodar(conferido.python_isolado(KIT, conferido.CADEIA, raiz), cwd=KIT)
    if code != 0 or not isinstance(dados, dict):
        return False, {"erro": erro[-300:]}
    return dados.get("cadeia_integra") is True, dados


def rota_sigilosa(raiz: Path) -> dict:
    """Desvio da rota sigilosa da raiz julgado pelo kit NOVO (avaliação E11, F-05): sem aceite assinado do titular sobre
    a política exata, o kit o deixa sem efeito ao carregar (vale a rota distribuída). Não bloqueia: vai aos avisos."""
    codigo = ("import json\nfrom fundacao.core.politica_rotas import desvio_sem_decisao\n"
              "print(json.dumps({'desvio_sem_decisao': desvio_sem_decisao(sys.argv[1])}, ensure_ascii=False))")
    code, dados, erro = rodar(conferido.python_isolado(KIT, codigo, raiz), cwd=KIT)
    if code != 0 or not isinstance(dados, dict):
        return {"conferida": False, "erro": erro[-300:]}
    return {"conferida": True, **dados}


def checar(raiz: Path) -> dict:
    """Só lê. `pode_aplicar` e os `motivos` de recusa, com o que muda arquivo a arquivo; `avisos` não bloqueiam. Numa
    fundação instalada, traz também a `estimativa` de tempo do `aplicar` (1.7.12, U3), com a contagem limitada a
    PRAZO_DA_CONTAGEM_NO_CHECAR_S: o `verificar_fundacao.py` chama este `checar` com 60 s por subprocesso."""
    res = _inspecionar(raiz)[0]
    if res.get("kit_na_raiz") is not None:
        res["estimativa"] = estimar(Path(raiz).resolve(), PRAZO_DA_CONTAGEM_NO_CHECAR_S)
    return res


def _trava_do_banco(raiz: Path) -> dict:
    """O marcador state/banco.trava conferido ANTES da cadeia de eventos (1.7.12, U7), pelo kit desta skill: com o do
    outro lado (vivo, velho ou ilegível), para na etapa `banco` com o que fazer e o comando do titular
    (`trava_banco.descrever`), sem rodar a cadeia — que, com ele, falhava e dava um motivo que enganava. Sem o kit
    carregado, nada a dizer aqui: o `user_version` recusa depois, com o motivo dele."""
    state = raiz / "state"
    try:
        trava = _trava_banco()
    except ImportError as exc:
        return {"conferida": False, "motivo": str(exc)[:200]}
    try:
        trava.conferir(state)
    except trava.BancoTravado as exc:
        descricao = trava.descrever(state)
        extra = {k: descricao[k] for k in ("o_que_fazer", "para_o_titular") if descricao.get(k)}
        raise Parada("banco", str(exc) + (" O que fazer: " + extra["o_que_fazer"] if "o_que_fazer" in extra else ""),
                     **exc.details, **extra, banco_trava=descricao,
                     cadeia_de_eventos="não lida: o banco não se abre com o marcador do outro lado") from None
    return {"conferida": True, "situacao": trava.situacao(trava.ler(state))}


def _inspecionar(raiz: Path) -> tuple:
    """O `checar` e o inventário conferido das áreas de código (caminho -> sha256), que o `aplicar` usa para montar
    as cópias de onde o código antigo e os testes rodam. Nada da raiz é executado aqui (#8)."""
    raiz = Path(raiz).resolve()
    res = {"raiz": str(raiz), "kit_na_raiz": versao_do_kit(raiz), "kit_da_skill": versao_do_kit(KIT), "motivos": []}
    if res["kit_na_raiz"] is None or not (raiz / "state" / "state.sqlite").is_file():
        res["motivos"].append("a pasta não é uma fundação instalada pelo kit (fundacao/__init__.py e state/state.sqlite)")
        res["pode_aplicar"] = False
        return res, {}
    if tupla(res["kit_da_skill"]) < tupla(res["kit_na_raiz"]):
        res["motivos"].append("o kit desta skill é mais antigo que o da raiz: atualize a skill antes")
    conhecidos = hashes_instalados(raiz)
    mudancas = {"copiar": [], "atualizar": [], "identicos": 0, "alterados_localmente": [], "retirar": []}
    do_kit = arquivos_do_kit()
    mudancas["por_ligacao"] = []
    for rel, novo in do_kit.items():
        alvo = raiz / rel
        if com_ligacao(raiz, rel):
            mudancas["por_ligacao"].append(rel)
            continue
        if not alvo.exists():
            mudancas["copiar"].append(rel)
        elif not alvo.is_file():
            mudancas["alterados_localmente"].append({"path": rel, "motivo": "no destino não é arquivo"})
        else:
            atual = sha(alvo)
            if atual == novo:
                mudancas["identicos"] += 1
            elif conhecidos.get(rel) == atual:
                mudancas["atualizar"].append(rel)
            else:
                motivo = ("difere do kit novo e do hash registrado na instalação" if rel in conhecidos
                          else "sem hash de instalação registrado")
                mudancas["alterados_localmente"].append({"path": rel, "motivo": motivo})
    # Inventário exato das áreas de código (#8) e do primeiro nível da raiz (R177B-B-06): todo executável conferido pelo
    # hash do kit novo ou pelo registrado na instalação; o que nenhum dos dois conhece, o que difere do hash conhecido
    # e as ligações recusam.
    vistos = conferido.inventario(raiz, do_kit, conhecidos)
    mudancas["executaveis_a_mais"] = vistos["a_mais"]
    mudancas["bytecode_a_apagar"] = conferido.bytecode(raiz)  # não recusa: a promoção o apaga (R177-ATU-02, B-06)
    # Órfãos: o kit anterior instalou, o novo não tem mais (o instalar_kit.py os guarda no backup).
    mudancas["entradas_invalidas"] = sorted(rel for rel in conhecidos if not caminho_do_registro_valido(rel))
    candidatos = [rel for rel in conhecidos if rel not in do_kit and caminho_do_registro_valido(rel)
                  and rel.split("/", 1)[0] in AREAS_DE_CODIGO and (raiz / rel).is_file()]
    mudancas["alterados_localmente"] += [{"path": rel, "motivo": "o kit novo não tem mais e difere do hash registrado "
                                          "na instalação"} for rel in candidatos if rel in vistos["alterados"]]
    mudancas["por_ligacao"] = sorted(set(mudancas["por_ligacao"]) | set(vistos["ligacoes"])
                                     | {rel for rel in candidatos if com_ligacao(raiz, rel)})
    mudancas["retirar"] = sorted(rel for rel in candidatos if not com_ligacao(raiz, rel)
                                 and rel not in vistos["alterados"])
    res["mudancas"] = mudancas
    if mudancas["por_ligacao"]:
        res["motivos"].append("ligação ou junção nas áreas de código, no primeiro nível da raiz (com nome de módulo, "
                              "de pacote ou __pycache__) ou no caminho de um arquivo do kit ("
                              + ", ".join(mudancas["por_ligacao"][:5]) + "): a atualização escreveria, retiraria ou "
                              "executaria o que está do outro lado; investigue antes de atualizar")
    mudancas["gravacao_desviada"] = gravacao.desviados(raiz, GRAVADOS)
    if mudancas["gravacao_desviada"]:
        res["motivos"].append(desvio(mudancas["gravacao_desviada"], "a atualização"))
    if mudancas["entradas_invalidas"]:
        res["motivos"].append("registry/kit_install.json tem caminho que o instalador nunca grava (com `..`, absoluto "
                              "ou com barra invertida): o registro pode ter sido adulterado; investigue antes de "
                              "atualizar")
    if mudancas["alterados_localmente"]:
        res["motivos"].append("há arquivo de código alterado localmente desde a instalação: a atualização o "
                              "substituiria; revise-o antes (fluxo C6)")
    if mudancas["executaveis_a_mais"]:
        res["motivos"].append("há arquivo executável nas áreas de código (fundacao/, templates/, tests/) ou no "
                              "primeiro nível da raiz que nem o kit novo nem o registro da instalação conhecem ("
                              + ", ".join(mudancas["executaveis_a_mais"][:5]) + "): a atualização o executaria, ou o "
                              "uso normal (`python -m fundacao` na raiz, que a põe no caminho de importação) o "
                              "importaria no lugar do módulo de mesmo nome, também de dentro de uma pasta com o nome "
                              "de um pacote que o kit importa de fora da biblioteca padrão ("
                              + ", ".join(n + "/" for n in conferido.IMPORTADOS_DE_FORA) + ", mesmo sem __init__); "
                              "retire-o ou mova-o para fora dessas pastas (ou para uma subpasta que não seja pacote "
                              "nem tenha um desses nomes) e repita (fluxo C6)")
    if (raiz / NAO_LIBERADA).exists():
        res["motivos"].append("raiz de restauração não liberada (" + NAO_LIBERADA.as_posix() + "): não use; refaça a "
                              "restauração numa pasta nova (fluxo C9)")
    politica = _politica_recusada(raiz)  # KIT-F2: a cópia DEPOIS, com a raiz já promovida, a recusaria
    if politica:
        res["motivos"].append(politica)
    res["identidade"] = os.environ.get(VARIAVEL_IDENTIDADE) or None
    if not res["identidade"]:
        res["motivos"].append("identidade ausente: " + VARIAVEL_IDENTIDADE + " vem do lançador (administração da fundação)")
    res["banco_trava"] = _trava_do_banco(raiz)  # antes da cadeia: com o marcador do outro lado, para aqui (U7)
    integra, res["cadeia_de_eventos"] = cadeia_de_eventos(raiz)
    if not integra:
        res["motivos"].append("a cadeia de eventos da raiz não confere: investigue antes de atualizar")
    res["user_version"] = user_version(raiz)
    res["instrucoes_raiz"] = _plano_instrucoes(raiz)
    res["rota_sigilosa"] = rota_sigilosa(raiz)
    res["avisos"] = (["rota sigilosa: " + res["rota_sigilosa"]["desvio_sem_decisao"]]
                     if res["rota_sigilosa"].get("desvio_sem_decisao") else [])
    res["nada_a_fazer"] = not (mudancas["copiar"] or mudancas["atualizar"] or mudancas["alterados_localmente"]
                               or mudancas["retirar"])
    res["pode_aplicar"] = not res["motivos"]
    return res, vistos["conferidos"]


def _codigo_conferido(raiz: Path, conferidos: dict, destino: Path) -> Path:
    """Cópia conferida do pacote `fundacao/` da raiz (o código ANTES), de onde rodam o backup ANTES e a restauração do
    ensaio: o que roda é exatamente o que o `checar` conferiu, mesmo que a raiz mude depois (#8)."""
    try:
        conferido.preparar_copia(raiz, {rel: h for rel, h in conferidos.items() if rel.startswith("fundacao/")},
                                 destino, areas=("fundacao",))
    except (ValueError, OSError) as exc:
        raise Parada("backup", "o código da raiz mudou depois do `checar` (" + str(exc)[:300] + "): nada foi "
                     "executado nem alterado; confira e repita")
    return destino


def decisao_da_cifra(raiz: Path, sem_cifra: str | None = None) -> dict:
    """Se as cópias saem cifradas: {"modo": "cifrada" | "claro", "chave", "preparo_base", "sem_cifra"}, decidido pelo kit
    da skill (a chave pública na âncora protegida, core/politica_cifra.py). Chave instalada e não protegida recusa (sem
    cópia nenhuma, nem em claro). Raiz na pasta temporária (os testes) fica em claro, como o WSL em `sem_wsl`."""
    if em_pasta_temporaria(raiz):
        return {"modo": "claro", "motivo": "raiz de ensaio na pasta temporária"}
    code, dados, erro = rodar(conferido.python_isolado(KIT, DECIDIR, sem_cifra or ""), cwd=raiz, timeout=300)
    if isinstance(dados, dict) and dados.get("recusa"):
        raise Parada("checar", str(dados["recusa"]) + "; nada foi alterado")
    if code != 0 or not isinstance(dados, dict) or dados.get("modo") not in ("cifrada", "claro"):
        raise Parada("checar", "não foi possível decidir se as cópias saem cifradas; nada foi alterado", erro=erro,
                     saida=dados)
    return dados


def _kit_cifra(raiz: Path, modo: str, destino: Path, rotulo: str, cifra: dict, extra: Path, prazo: int) -> dict:
    """Roda o programa CIFRAR do kit da skill: `converter` (cifra a cópia em claro `extra`) ou `criar` (cópia cifrada da
    raiz com o preparo local `extra`). Devolve o resumo da cópia cifrada, já conferida sem senha."""
    code, dados, erro = rodar(conferido.python_isolado(KIT, CIFRAR, modo, raiz, destino, rotulo, cifra["chave"], extra),
                              cwd=raiz, timeout=prazo)
    if code != 0 or not isinstance(dados, dict) or "erro" in dados:
        raise Parada("backup", "a cópia cifrada " + rotulo + " falhou (nenhuma cópia cifrada foi promovida)",
                     erro=(dados or {}).get("erro") if isinstance(dados, dict) else erro, stderr=erro)
    return {"pasta": str(destino), "rotulo": rotulo, "sha256_manifesto": dados["sha256_manifesto"], "ancora_pelo_kit": True,
            "arquivos": dados["arquivos"], "cifrada": True, "sha256_manifesto_interno": dados["sha256_manifesto_interno"],
            "destinatario": dados["destinatario"], "partes": dados["partes"]}


def _texto_do_kit(valor, teto: int = MAX_TEXTO_DA_COPIA) -> str | None:
    """Texto que o kit devolveu, como dado: só `str`, o que não se imprime (controle, direção do texto, invisível) vira
    "?" e o tamanho tem teto; o que passa do teto termina em "…" (o corte aparece). None se não for texto. Lote
    s-pequenos (R2-ATUALIZADOR-4): também o nome de arquivo do projeto nas paradas do antivírus, com `teto` menor."""
    if not isinstance(valor, str):
        return None
    texto = "".join(c if c.isprintable() else "?" for c in valor[:teto])
    return texto + "…" if len(valor) > teto else texto


def _escape_json(c: str) -> str:
    """O caractere como escape do JSON (barra, u e quatro dígitos; acima de U+FFFF, o par substituto)."""
    n = ord(c)
    if n < 0x10000:
        return "\\u%04x" % n
    n -= 0x10000
    return "\\u%04x\\u%04x" % (0xD800 + (n >> 10), 0xDC00 + (n & 0x3FF))


def _json_na_tela(dados) -> str:
    """O JSON da saída, com acento legível (`ensure_ascii=False`) e sem caractere que não se imprime: o `json` escapa
    só o C0, e o nome de arquivo do projeto nos detalhes da parada (`antivirus`, `leitura_bloqueada_pelo_antivirus`)
    pode trazer direção do texto, C1, DEL ou substituto solto. Esses saem como escape do próprio JSON: quem lê a saída
    de volta tem o mesmo valor. Revisão s-pequenos (r1-1 defeito 1, r1-2 B1)."""
    texto = json.dumps(dados, ensure_ascii=False, indent=1)
    return "".join(c if c == "\n" or c.isprintable() else _escape_json(c) for c in texto)


def _frase_da_vigia(achado: dict) -> str:
    """A frase da vigia (caminhos e ameaça vêm do evento do antivírus, com nome do projeto) como dado."""
    return _texto_do_kit(vigia.frase(achado)) or ""


def _avisos_da_copia(dados: dict) -> dict:
    """Os avisos que o `backup criar` do kit 1.7.12 devolve (W_DESTINO_NA_NUVEM, W_NOME_FORA_DA_COPIA e os demais, em
    `avisos`; a detecção da nuvem em `destino_nuvem`; os nomes que ficam fora da cópia em `nomes_fora_da_copia`), para o
    registro e o resumo do `aplicar` (1.7.12, COPIA-2). Só entra o campo que veio. O kit 1.7.11 (a cópia ANTES roda o da
    raiz) não os devolve: nada é acrescentado."""
    saida = {}
    avisos = [t for t in map(_texto_do_kit, dados.get("avisos") if isinstance(dados.get("avisos"), list) else [])
              if t][:MAX_AVISOS_DA_COPIA]
    if avisos:
        saida["avisos"] = avisos
    nuvem = dados.get("destino_nuvem")
    if isinstance(nuvem, dict):
        achado = {k: _texto_do_kit(nuvem.get(k)) for k in ("nivel", "servico", "fonte") if _texto_do_kit(nuvem.get(k))}
        if achado:
            saida["destino_nuvem"] = achado
    nomes = dados.get("nomes_fora_da_copia")
    nomes = [t for t in map(_texto_do_kit, nomes if isinstance(nomes, list) else []) if t][:MAX_NOMES_FORA_DA_COPIA]
    if nomes:
        saida["nomes_fora_da_copia"] = nomes
    return saida


def _backup(codigo: Path, raiz: Path, destino: Path, rotulo: str, prazo: int = TEMPO,
            tentar_de_novo: bool = False, sem_cifra: str | None = None, momento: str = "ANTES") -> dict:
    """`backup criar` + `backup verificar` com o código de `codigo` (cópia conferida do código da raiz ANTES; o kit da
    skill DEPOIS); a âncora vem do kit ou é calculada aqui. Com `tentar_de_novo` (a cópia ANTES, feita pelo código da
    raiz, que pode não repetir a renomeação final), a falha na promoção conta a sobra do preparo, confere que o destino
    não existe e tenta UMA vez mais, com rótulo novo; as tentativas vão para o registro (1.7.10). A leitura bloqueada
    pelo antivírus, na cópia ou na conferência, para na hora, sem nova tentativa (1.7.12, U2); o prazo estourado leva a
    sobra do preparo contada (U4). `momento`: ANTES ou DEPOIS (a DEPOIS já tem a raiz promovida)."""
    tentativas, promovida = [], momento == "DEPOIS"

    def rodar_kit(*args):
        try:
            return fundacao(codigo, raiz, "backup", *args, prazo=prazo)
        except Parada as p:
            if p.etapa == "prazo":
                p.detalhes.update(sobra_do_preparo=sobra_do_preparo(destino), tentativas=tentativas)
            raise

    while True:
        code, dados, erro = rodar_kit("criar", "--destino", str(destino), "--rotulo", rotulo,
                                      *(["--sem-cifra", sem_cifra] if sem_cifra else []))
        tentativas.append({"rotulo": rotulo, "destino": str(destino), "codigo": code})
        if code == 0 and isinstance(dados, dict):
            break
        tentativas[-1]["erro"] = (erro or "")[-600:]
        achado = leitura_bloqueada(erro, dados, (raiz, destino.parent))
        if achado:
            tentativas[-1]["antivirus"] = achado
            raise _parada_do_bloqueio("backup", "a cópia " + momento + " (" + rotulo + ")", achado, promovida,
                                      erro=(erro or "")[-2000:], tentativas=tentativas,
                                      sobra_do_preparo=sobra_do_preparo(destino))
        if not (tentar_de_novo and len(tentativas) == 1 and falha_de_promocao(code, erro or "")):
            raise Parada("backup", "`backup criar` falhou (" + rotulo + ")", erro=(erro or "")[-2000:], saida=dados,
                         tentativas=tentativas)
        tentativas[-1]["sobra_do_preparo"] = sobra_do_preparo(destino)
        if os.path.lexists(destino):
            raise Parada("backup", "a promoção da cópia " + rotulo + " falhou e o destino existe: confira-o à mão antes "
                         "de repetir (nada foi alterado na raiz)", tentativas=tentativas)
        rotulo = rotulo + "-tentativa-2"
        destino = destino.with_name(rotulo)
    ancora = dados.get("sha256_manifesto") or sha(destino / "manifest.json")
    extra = ["--sha256-manifesto", ancora] if dados.get("sha256_manifesto") else []
    code, ver, erro = rodar_kit("verificar", "--origem", str(destino), *extra)
    if code != 0 or not (isinstance(ver, dict) and ver.get("ok")):
        achado = leitura_bloqueada(erro, ver, (destino,))
        if achado:
            raise _parada_do_bloqueio("backup", "a conferência da cópia " + momento + " (" + rotulo + ")", achado,
                                      promovida, da_copia=True, erro=(erro or "")[-2000:], verificacao=ver,
                                      tentativas=tentativas)
        raise Parada("backup", "a cópia " + rotulo + " não conferiu", erro=(erro or "")[-2000:], verificacao=ver,
                     tentativas=tentativas)
    # O kit 1.7.9 devolve a lista `files`; o 1.7.10 só o resumo, com `arquivos` (a lista fica no manifest.json da cópia).
    arquivos = dados["arquivos"] if isinstance(dados.get("arquivos"), int) else len(dados.get("files", []))
    res = {"pasta": str(destino), "rotulo": rotulo, "sha256_manifesto": ancora,
           "ancora_pelo_kit": bool(dados.get("sha256_manifesto")), "arquivos": arquivos, **_avisos_da_copia(dados)}
    return {**res, "tentativas": tentativas} if len(tentativas) > 1 else res


def _conferir_antes_da_promocao(raiz: Path) -> None:
    """Onde a atualização grava, conferido de novo logo antes da promoção: o `checar` rodou antes do ensaio inteiro, e
    vínculo físico ou ligação criados nesse intervalo levariam o registro da instalação, as cópias ou a âncora para
    fora da raiz (R177B-B-05). Até aqui nada foi escrito na raiz."""
    desviados = gravacao.desviados(raiz, GRAVADOS)
    if desviados:
        raise Parada("promocao", desvio(desviados, "a atualização") + "; apareceu depois do `checar`, durante o "
                     "ensaio: a raiz NÃO foi alterada")


def _instalar_kit(destino: Path) -> dict:
    code, dados, erro = rodar([sys.executable, "-B", str(INSTALAR_KIT), "--destino", str(destino), "--atualizar"],
                              cwd=AQUI)
    if code != 0 or not isinstance(dados, dict) or dados.get("composicao") != "verificada":
        raise Parada("instalar_kit", "o kit não ficou verificado em " + str(destino), codigo=code, saida=dados,
                     erro=erro)
    return dados


def _promover(raiz: Path, registro: dict) -> dict:
    """`instalar_kit.py --atualizar` na raiz e, depois, o `__pycache__` das áreas de código e do primeiro nível
    apagado sem seguir ligação: bytecode não conferido rodaria no uso normal no lugar da fonte (R177-ATU-02,
    R177B-B-06). O instalador que parava depois de gravar (código 3 com o registro da instalação não gravado ou a
    composição divergente; 5 com a promoção que falhou) deixava a raiz no kit novo sem registro ancorado, e o
    `desfazer` recusava. Agora, sem `nada_escrito` na saída dele, a promoção entra no registro marcada como
    interrompida, com a saída (o plano que o `desfazer` devolve), e o bytecode sai do mesmo jeito; o `aplicar` grava e
    ancora o registro antes de parar. Com `nada_escrito`, para como antes; sem saída legível não há plano, e a volta é
    a cópia ANTES (C9) (terceira passada, R177C-B-04). A promoção que falhou e o próprio instalador desfez (código 5,
    `desfeito`, composição `nao_alterada`; no Windows, por exemplo, arquivo preso pelo antivírus) deixa o código da
    raiz como estava: conta como `nada_escrito`, sem âncora nem `__pycache__` apagado, e a mensagem diz que a raiz não
    foi alterada; antes ia para o registro ancorado, e o `desfazer` recusava e mandava à cópia ANTES (quarta passada,
    R177D-5). São as duas únicas saídas do instalador sem nada mudado nas áreas de código."""
    try:
        registro["promocao"] = {"instalar_kit": _instalar_kit(raiz)}
    except Parada as p:
        saida, codigo = p.detalhes.get("saida"), p.detalhes.get("codigo")
        if isinstance(saida, dict) and saida.get("nada_escrito") is True:
            raise  # nada foi gravado na raiz
        if isinstance(saida, dict) and saida.get("desfeito") is True and saida.get("composicao") == "nao_alterada":
            raise Parada("instalar_kit", "a promoção falhou, e o próprio instalador a desfez (código " + str(codigo)
                         + "): o código da raiz continua o de antes e NÃO foi alterado; veja `erros` na saída do "
                         "instalador (por exemplo, arquivo preso pelo antivírus), resolva e repita o `aplicar`",
                         **p.detalhes) from None  # como com `nada_escrito`: sem âncora nem `__pycache__` apagado
        apagado, nao_apagado = conferido.apagar_bytecode(raiz)  # a raiz pode ter ficado com o código novo
        if not isinstance(saida, dict):  # sem a saída do instalador, não há plano para o `desfazer`
            raise Parada("instalar_kit", "o instalador parou sem saída legível (código " + str(codigo) + "): a raiz "
                         "pode ter sido alterada; confira e, para voltar, restaure a cópia ANTES numa pasta nova (C9)",
                         bytecode_apagado=apagado, bytecode_nao_apagado=nao_apagado, **p.detalhes) from None
        motivo = ("o instalador parou depois de gravar na raiz (código " + str(codigo) + ", composição "
                  + str(saida.get("composicao")) + "): a promoção ficou interrompida, e a raiz pode estar no kit "
                  "novo, sem `init`; o `desfazer` com o registro desta atualização devolve o código anterior")
        registro["promocao"] = {"instalar_kit": saida, "interrompida": motivo, "bytecode_apagado": apagado,
                                "bytecode_nao_apagado": nao_apagado}
        raise Parada("instalar_kit", motivo, **p.detalhes) from None
    promo = registro["promocao"]
    promo["bytecode_apagado"], promo["bytecode_nao_apagado"] = conferido.apagar_bytecode(raiz)
    return promo


def _init_e_cadeia(raiz: Path, etapa: str) -> dict:
    """`init` e `eventos verificar` com o kit da skill (o mesmo código que a raiz ou a cópia acabou de receber)."""
    code, init, erro = fundacao(KIT, raiz, "init")
    if code != 0:
        raise Parada(etapa, "`init` falhou", erro=(erro or "")[-2000:], saida=init)
    code, cadeia, erro = fundacao(KIT, raiz, "eventos", "verificar")
    if code != 0 or not (isinstance(cadeia, dict) and cadeia.get("cadeia_integra") is True):
        raise Parada(etapa, "a cadeia de eventos não conferiu depois do `init`", erro=(erro or "")[-2000:],
                     saida=cadeia)
    return {"init": init, "cadeia_de_eventos": cadeia}


def _dentro_da_raiz(caminho: Path, raiz: Path) -> bool:
    """`caminho` é a raiz ou fica dentro dela, pelo caminho resolvido (ligação, caixa) e, onde o sistema dá identidade
    de arquivo, pelo objeto do disco de cada ancestral (nome curto do Windows), como o kit faz com o destino da cópia
    (core/ancora_copia.py, dentro_da_copia; revisão de segurança da 1.7.10, KIT-F7)."""
    alvo, real = Path(os.path.realpath(caminho)), Path(os.path.realpath(raiz))
    if alvo == real or alvo.is_relative_to(real):
        return True
    try:
        st = os.stat(real)
    except OSError:
        return False
    for ancestral in (alvo, *alvo.parents) if st.st_ino else ():
        try:
            atual = os.stat(ancestral)
        except OSError:
            continue
        if (atual.st_dev, atual.st_ino) == (st.st_dev, st.st_ino):
            return True
    return False


def _base_do_ensaio(raiz: Path, backups: Path, pasta: Path | None, cifra: dict | None = None) -> Path:
    """Onde a cópia de ensaio nasce (uma pasta nova dentro dela): `--pasta-ensaio` ou, por padrão, a pasta das cópias
    (`--backups`), no disco das cópias. Dentro da raiz, recusa: a cópia da fundação cairia nela mesma. A pasta das
    cópias também, com ou sem --pasta-ensaio (revisão de segurança da 1.7.10, KIT-F7, correções da revisão 1): a cópia
    ANTES, feita pelo kit da raiz (o anterior aceita destino dentro dela), nasceria ao alcance das sessões dos projetos,
    e a cópia DEPOIS, pelo kit novo, seria recusada só depois da promoção."""
    if _dentro_da_raiz(backups, raiz):
        raise Parada("checar", "a pasta das cópias (--backups: " + str(backups) + ") fica dentro da raiz da fundação: "
                     "use uma pasta fora dela, que só o titular altera (de preferência em outro disco); nada foi "
                     "alterado")
    cifrada = bool(cifra) and cifra.get("modo") == "cifrada"
    if cifrada:  # 1.7.11: o preparo local e o ensaio ficam no disco local, nunca no disco das cópias
        local = Path(os.path.abspath(cifra["preparo_base"]))
        if _dentro_da_raiz(local, raiz) or _dentro_da_raiz(local, backups) or _dentro_da_raiz(backups, local):
            raise Parada("checar", "o preparo local das cópias cifradas (" + str(local) + ") fica dentro da raiz ou "
                         "dentro/sobre a pasta das cópias: ele tem de ser local e separado; nada foi alterado")
    base = Path(os.path.abspath(pasta if pasta is not None else (cifra["preparo_base"] if cifrada else backups)))
    if cifrada and _dentro_da_raiz(base, backups):
        raise Parada("checar", "com a chave da cópia instalada o ensaio não nasce no disco das cópias (" + str(base) + "): "
                     "a raiz restaurada ficaria em claro nele; use o padrão (disco local) ou --sem-cifra \"<motivo>\"; "
                     "nada foi alterado")
    if _dentro_da_raiz(base, raiz):
        raise Parada("checar", "a pasta do ensaio (" + str(base) + ") fica dentro da raiz da fundação: use a pasta das "
                     "cópias (--backups) ou outra fora dela; nada foi alterado")
    return base


def _ensaio(raiz: Path, codigo: Path, conferidos: dict, antes: dict, padrao: str, manter: bool = False,
            pasta_base: Path | None = None, prazo: int = TEMPO, limpeza: dict | None = None,
            tempos: Tempos | None = None) -> dict:
    """Restaura a cópia ANTES numa pasta nova dentro de `pasta_base` (padrão: a temporária do sistema) e aplica nela o
    kit novo, com `init`, cadeia e suíte. Regressão = teste que falha na cópia atualizada e não falhava antes, ou que
    passava e na cópia sumiu ou passou a ser pulado sem a retirada declarada pelo kit novo (catraca, proposta 5). A
    suíte de antes roda de uma cópia conferida do código da raiz e a de depois, de uma cópia conferida da cópia
    atualizada (#8). As cópias têm os dados da fundação: são apagadas no fim, também na falha (o registro guarda o
    motivo de cada teste), salvo com `manter`; a limpeza é contada em `limpeza["ensaio"]` (1.7.10). O tempo de cada
    parte vai para `tempos` (1.7.12, U3)."""
    limpeza = {} if limpeza is None else limpeza
    tempos = tempos if tempos is not None else (_TEMPOS_DO_APLICAR.atual or Tempos())
    if pasta_base is not None:
        pasta_base.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="ensaio-atualizacao-", dir=str(pasta_base) if pasta_base else None))
    limpeza["pasta_do_ensaio"] = str(tmp)
    try:
        with tempos.etapa("suite_antes"):
            base = suite(raiz, conferidos, padrao, tmp / "testes-antes", prazo)
        return _ensaio_na_copia(raiz, codigo, antes, padrao, base, tmp, prazo, tempos)
    except Parada as p:
        if not manter:
            p.detalhes["copia_de_ensaio"] = None
            p.detalhes["copia_apagada"] = "use --manter-ensaio para examiná-la"
        raise
    finally:
        with tempos.etapa("limpeza_do_ensaio"):
            limpeza["ensaio"] = {"mantida": str(tmp)} if manter else limpar(tmp)


def _ensaio_na_copia(raiz: Path, codigo: Path, antes: dict, padrao: str, base: dict, tmp: Path,
                     prazo: int = TEMPO, tempos: Tempos | None = None) -> dict:
    copia, tempos = tmp / "raiz", Tempos() if tempos is None else tempos
    extra = ["--sha256-manifesto", antes["sha256_manifesto"]] if antes["ancora_pelo_kit"] else []
    sem_wsl("ensaio", raiz)  # a cópia ANTES levou dezenas de minutos: o Ubuntu pode ter sido aberto nesse meio-tempo
    with tempos.etapa("restaurar_ensaio"):
        code, rest, erro = fundacao(codigo, raiz, "backup", "restaurar", "--origem", antes["pasta"], "--destino",
                                    str(copia), "--retiradas", str(raiz / "state" / "retiradas.jsonl"), *extra,
                                    prazo=prazo)
    if code != 0 or not (isinstance(rest, dict) and rest.get("released")):
        achado = leitura_bloqueada(erro, rest, (Path(antes["pasta"]),))
        if achado:  # a cópia ANTES está bloqueada no disco: o ensaio não tem como seguir (U2)
            raise _parada_do_bloqueio("ensaio", "a restauração do ensaio", achado, da_copia=True,
                                      erro=(erro or "")[-2000:],
                                      saida=rest, copia_de_ensaio=str(copia))
        raise Parada("ensaio", "a cópia ANTES não restaurou numa pasta de ensaio", erro=(erro or "")[-2000:],
                     saida=rest, copia_de_ensaio=str(copia))
    with tempos.etapa("instalar_e_init_no_ensaio"):
        kit = _instalar_kit(copia)
        conferencia = _init_e_cadeia(copia, "ensaio")
    with tempos.etapa("suite_depois"):
        depois = suite(copia, arquivos_do_kit(), padrao, tmp / "testes-depois", prazo)
    regressoes = sorted(set(depois["falhas"]) - set(base["falhas"]))
    declaradas = retiradas_declaradas()
    passavam = set(base.get("ids", [])) - set(base["falhas"]) - set(base.get("pulados_ids", {}))
    sumidos = sorted(set(base.get("ids", [])) - set(depois.get("ids", [])) - set(declaradas))
    pulados_novos = sorted((passavam & set(depois.get("pulados_ids", {}))) - set(declaradas))
    ensaio = {"suite_antes_na_raiz": base, "suite_na_copia_atualizada": depois, "regressoes": regressoes,
              "copias_conferidas": True,  # as duas suítes rodaram de cópias conferidas por hash (#8)
              "testes_sumidos": sumidos, "pulados_novos": pulados_novos,
              "retiradas_declaradas": sorted(set(declaradas) & set(base.get("ids", []))),
              "falhas_que_ja_existiam": sorted(set(depois["falhas"]) & set(base["falhas"])),
              "kit": {"substituidos": len(kit.get("substituidos", [])), "copiados": len(kit.get("copiados", [])),
                      "orfaos_retirados": len(kit.get("orfaos_retirados", []))},
              "user_version_na_copia": (conferencia["init"] or {}).get("user_version")}
    if regressoes or sumidos or pulados_novos:
        raise Parada("ensaio", "a atualização quebra, apaga ou passa a pular testes que passavam antes (sem a "
                     "retirada declarada em " + RETIRADAS + " do kit novo); a raiz NÃO foi alterada",
                     regressoes=regressoes, testes_sumidos=sumidos, pulados_novos=pulados_novos,
                     ensaio=ensaio, copia_de_ensaio=str(copia))
    return ensaio


def _inventario_host(raiz: Path) -> dict | None:
    """Confere o inventário do ecossistema do host (proposta 15), se a fundação tiver um. Não bloqueia: mudança
    no host é informação para o titular conferir e regravar, não falha da atualização do kit. Roda depois do registro,
    com TEMPO_INVENTARIO: travar ou falhar vira `conferido: False` com o motivo, nunca exceção (R177-VAL-04)."""
    arq, erro = raiz / INVENTARIO_HOST, ""
    if not arq.is_file():
        return None
    try:
        _code, dados, erro = rodar([sys.executable, "-B", str(INVENTARIAR_HOST), "verificar", "--inventario",
                                    str(arq), "--raiz", str(raiz)], cwd=AQUI, timeout=TEMPO_INVENTARIO)
        mudancas = {cat: {k: len(v) for k, v in d.items() if v} for cat, d in dados["diferencas"].items()}
    except subprocess.TimeoutExpired:
        return {"conferido": False, "motivo": "tempo esgotado: " + str(TEMPO_INVENTARIO) + " s"}
    except Parada as p:  # o `rodar` encerra o processo no prazo e para na etapa `prazo` (1.7.12, U4)
        return {"conferido": False, "motivo": ("tempo esgotado: " + str(TEMPO_INVENTARIO) + " s") if p.etapa == "prazo"
                else p.motivo[:200]}
    except Exception as exc:  # noqa: BLE001 — informativo: nada aqui derruba a atualização já registrada
        return {"conferido": False, "motivo": "saída inesperada (" + type(exc).__name__ + ") " + (erro or "")[-200:]}
    return {"conferido": True, "sem_mudancas": bool(dados.get("ok")),
            "mudancas": {cat: m for cat, m in mudancas.items() if m}}


def _resumo_host(raiz: Path, host: dict | None) -> list:
    if not host:
        return []
    if not host.get("conferido"):
        return ["Inventário do host não conferido (" + str(host.get("motivo"))[:200] + "); a atualização já está "
                "registrada. Confira depois: "
                + comando(INVENTARIAR_HOST, "verificar", "--inventario", raiz / INVENTARIO_HOST, "--raiz", raiz)]
    return ["Ecossistema do host (skills, plugins, MCP, hooks): " + (
        "igual ao inventário." if host["sem_mudancas"] else "mudou desde o inventário: "
        + json.dumps(host["mudancas"], ensure_ascii=False) + " — confira e regrave com: "
        + comando(INVENTARIAR_HOST, "gravar", "--saida", raiz / INVENTARIO_HOST, "--raiz", raiz, "--substituir"))]


def _plano_instrucoes(raiz: Path) -> dict:
    """Só lê (`instrucoes_raiz.py gerar --simular`): o que mudaria no AGENTS.md e no CLAUDE.md da raiz."""
    _code, dados, erro = rodar([sys.executable, "-B", str(INSTRUCOES_RAIZ), "gerar", "--raiz", str(raiz), "--simular"],
                               cwd=AQUI)
    if not isinstance(dados, dict):
        return {"erro": (erro or "")[-300:]}
    if not dados.get("ok"):  # escrito à mão (conflito) ou ligação no lugar do arquivo (erro; R177-ATU-03)
        return {"conflito": dados["conflito"]} if dados.get("conflito") else {"erro": str(dados.get("erro"))[:300]}
    return {"AGENTS.md": dados["agents"]["acao"], "CLAUDE.md": dados["claude"]["acao"]}


def _instrucoes_raiz(raiz: Path, carimbo: str) -> dict:
    """Regenera o AGENTS.md e o CLAUDE.md da raiz (proposta 1), guardando antes os que já existiam, para o
    `desfazer`, numa pasta nova de registry/kit_backup/, sem ligação no caminho e com arquivos criados com
    exclusividade (R177-ATU-03). Não bloqueia: AGENTS.md escrito à mão fica como está e o resumo pede a decisão do
    titular."""
    plano = _plano_instrucoes(raiz)
    if "erro" in plano or "conflito" in plano:
        return {"gerado": False, **plano}
    rel = "registry/kit_backup/instrucoes-" + carimbo
    guarda, guardados = raiz / rel, []
    try:
        for nome, acao in plano.items():
            if acao == "atualizar":
                if not guardados:
                    gravacao.pasta_nova(raiz, rel)
                dados = (raiz / nome).read_bytes()
                gravacao.criar(guarda / nome, dados)
                guardados.append({"path": nome, "sha256_anterior": hashlib.sha256(dados).hexdigest()})
    except OSError as exc:
        return {"gerado": False, "erro": "a versão anterior não foi guardada: " + str(exc)}
    code, dados, erro = rodar([sys.executable, "-B", str(INSTRUCOES_RAIZ), "gerar", "--raiz", str(raiz)], cwd=AQUI)
    res = {"gerado": code == 0 and isinstance(dados, dict) and bool(dados.get("ok")), "acoes": plano,
           "copia": str(guarda) if guardados else None, "guardados": guardados}
    if res["gerado"]:
        res["sha256"] = {"AGENTS.md": dados["agents"]["sha256"], "CLAUDE.md": dados["claude"]["sha256"]}
    else:
        res["erro"] = (erro or "")[-300:]
    return res


def _resumo_instrucoes(raiz: Path, instr: dict) -> list:
    if instr.get("gerado"):
        mudou = [nome for nome, acao in instr["acoes"].items() if acao != "igual"]
        return (["Instruções da raiz geradas pela skill (" + ", ".join(mudou) + "): as sessões abertas nesta pasta "
                 "passam a lê-las ao iniciar."] if mudou else [])
    if instr.get("conflito"):
        return ["O AGENTS.md da raiz foi escrito à mão e não foi alterado. Revise-o e, para a skill passar a "
                "mantê-lo (o seu texto fica no trecho do titular), rode: "
                + comando(INSTRUCOES_RAIZ, "gerar", "--raiz", raiz, "--adotar")]
    return ["Atenção: as instruções da raiz não foram geradas (" + str(instr.get("erro"))[:200] + "); "
            "rode depois: " + comando(INSTRUCOES_RAIZ, "gerar", "--raiz", raiz)]


def _so_instrucoes(raiz: Path, pre: dict, carimbo: str) -> dict:
    """Kit igual: nada a fazer no código. Se o texto que `instrucoes_raiz.py gerar` produziria difere do atual (skill
    nova com o mesmo kit), as instruções da raiz são regeneradas pelas regras dele (AGENTS.md escrito à mão, sem a
    marca da skill, não é tocado), com as anteriores guardadas e registro ancorado, que o `desfazer` aceita.
    Sem diferença, nada é escrito (defeito anotado na liberação da 1.7.6: o AGENTS.md ficava com o texto anterior)."""
    nada = ["A fundação já está no kit " + str(pre["kit_na_raiz"]) + ": nada a fazer."]
    plano = pre["instrucoes_raiz"]
    if "AGENTS.md" in plano and set(plano.values()) == {"igual"}:
        return {"ok": True, "nada_a_fazer": True, "checar": pre, "resumo": nada}
    instr = _instrucoes_raiz(raiz, carimbo) if "AGENTS.md" in plano else {"gerado": False, **plano}
    if not instr.get("gerado") and ("conflito" in instr or "AGENTS.md" not in plano):  # nada foi escrito
        return {"ok": True, "nada_a_fazer": True, "checar": pre, "resumo": nada + _resumo_instrucoes(raiz, instr)}
    registro = {"schema_version": "fundacao.atualizacao/1", "raiz": str(raiz), "iniciado_em": carimbo,
                "kit_antes": pre["kit_na_raiz"], "kit_da_skill": pre["kit_da_skill"], "identidade": pre["identidade"],
                "user_version_antes": pre["user_version"], "so_instrucoes": True, "instrucoes_raiz": instr,
                "concluido_em": agora()}
    arq = gravar(raiz, "instrucoes-raiz-" + carimbo + ".json", registro, ancorar=bool(instr.get("gerado")))
    resumo = ["A fundação já está no kit " + str(pre["kit_na_raiz"]) + ": o código não muda."]
    resumo += _resumo_instrucoes(raiz, instr) + ["Registro: " + str(arq) + "."]
    if instr.get("gerado"):
        if instr.get("copia"):
            resumo.append("As versões anteriores ficaram em " + instr["copia"] + ".")
        resumo.append("Para voltar as instruções: " + comando(Path(__file__), "desfazer", "--registro", arq))
    return {"ok": True, "nada_a_fazer": False, "so_instrucoes": True, "registro": str(arq), "resumo": resumo}


def aplicar(raiz: Path, backups: Path, padrao: str, manter_ensaio: bool = False, pasta_ensaio: Path | None = None,
            prazo: int | None = None, sem_cifra: str | None = None, cifra: dict | None = None,
            pedido_de_parada: Path | None = None, antivirus_desde: datetime | None = None,
            aceitar_antivirus: str | None = None) -> dict:
    raiz, backups = Path(raiz).resolve(), Path(backups).resolve()
    wsl = sem_wsl("checar", raiz)  # antes de começar: o `checar` já abre o banco (somente leitura)
    carimbo = agora()
    pre, conferidos = _inspecionar(raiz)
    if not pre["pode_aplicar"]:
        raise Parada("checar", "; ".join(pre["motivos"]), checar=pre)
    cifra = cifra or ({"modo": "claro"} if pre["nada_a_fazer"] else decisao_da_cifra(raiz, sem_cifra))
    base_do_ensaio = _base_do_ensaio(raiz, backups, pasta_ensaio, cifra)
    estimativa = None if pre["nada_a_fazer"] else estimar(raiz)
    fronteiras = None
    if not pre["nada_a_fazer"]:  # o antivírus no início (T0) e o pedido de parada, antes de qualquer escrita (U5, U6)
        vigiadas = [raiz, backups, base_do_ensaio, *([cifra["preparo_base"]] if cifra.get("modo") == "cifrada" else [])]
        fronteiras = _fronteiras(raiz, vigiadas, pedido_de_parada, antivirus_desde, aceitar_antivirus)
    if estimativa:
        prazo = prazo or max(TEMPO, 3 * max(estimativa["segundos"].values()))
        sys.stderr.write("Estimativa: cerca de " + str(estimativa["minutos"]) + " min para " + str(estimativa["arquivos"])
                         + " arquivos (duas cópias e a restauração do ensaio; sem as suítes); com as suítes, cerca de "
                         + str(estimativa["minutos_com_suites"]) + " min pela medida de 10/11/2026 (provisória: o "
                         "antivírus pode ter estado desligado). Não abra o Ubuntu até o fim: a trava de manutenção "
                         "fica em " + TRAVA.as_posix() + ".\n")
    trava = travar(raiz, "atualização do kit " + str(pre["kit_na_raiz"]) + " para " + str(pre["kit_da_skill"]))
    try:
        if pre["nada_a_fazer"]:
            res = _so_instrucoes(raiz, pre, carimbo)
        else:
            extras = {"wsl": wsl, "trava": trava, "estimativa": estimativa, "prazo_por_etapa": prazo, "cifra": cifra}
            res = _aplicar(raiz, backups, padrao, manter_ensaio, base_do_ensaio, prazo, pre, conferidos, carimbo,
                           extras, fronteiras)
    except Parada as p:
        p.detalhes["trava"] = destravar(raiz, trava)
        raise
    except BaseException:
        destravar(raiz, trava)
        raise
    res["trava"] = destravar(raiz, trava)
    if not res["trava"]["removida"]:
        res.setdefault("resumo", []).append("Atenção: a trava de manutenção não saiu (" + res["trava"]["motivo"] + ").")
    return res


def _aplicar(raiz: Path, backups: Path, padrao: str, manter_ensaio: bool, base_do_ensaio: Path, prazo: int,
             pre: dict, conferidos: dict, carimbo: str, extras: dict, fronteiras: Fronteiras | None = None) -> dict:
    nova, antiga = pre["kit_da_skill"], pre["kit_na_raiz"]
    fronteiras, tempos = fronteiras or Fronteiras([]), Tempos()
    registro = {"schema_version": "fundacao.atualizacao/1", "raiz": str(raiz), "iniciado_em": carimbo,
                "kit_antes": antiga, "kit_da_skill": nova, "identidade": pre["identidade"],
                "mudancas": pre["mudancas"], "user_version_antes": pre["user_version"], **extras,
                "antivirus": fronteiras.registro, "tempos": tempos}
    if fronteiras.pedido_registro is not None:
        registro["pedido_de_parada"] = fronteiras.pedido_registro
    limpeza = registro["limpeza"] = {}
    codigo, cifra = Path(tempfile.mkdtemp(prefix="codigo-conferido-")), extras["cifra"]
    cifrada, local = cifra["modo"] == "cifrada", None
    try:
        antes = _codigo_conferido(raiz, conferidos, codigo / "antes")  # o código ANTES roda só desta cópia
        rotulo = "antes-kit-" + nova + "-" + carimbo
        if cifrada:  # em claro no preparo local (o código da raiz), cifrada para o disco das cópias (o kit da skill)
            flag = MOTIVO_CLARO_LOCAL if (antes / "fundacao" / "core" / "politica_cifra.py").is_file() else None
            with tempos.etapa("copia_antes"):
                local = _backup(antes, raiz, Path(cifra["preparo_base"]) / rotulo, rotulo, prazo, tentar_de_novo=True,
                                sem_cifra=flag)
            with tempos.etapa("cifrar_antes"):
                registro["antes"] = {**_kit_cifra(raiz, "converter", backups / local["rotulo"], local["rotulo"], cifra,
                                                  Path(local["pasta"]), prazo), "copia_local": local}
        else:
            with tempos.etapa("copia_antes"):
                registro["antes"] = local = _backup(antes, raiz, backups / rotulo, rotulo, prazo, tentar_de_novo=True)
        fronteiras.passar("antes do ensaio")
        with _TEMPOS_DO_APLICAR.usando(tempos):  # o ensaio anota as partes dele (a assinatura de `_ensaio` não muda)
            registro["ensaio"] = _ensaio(raiz, antes, conferidos, local, padrao, manter_ensaio, base_do_ensaio, prazo,
                                         limpeza)
        if cifrada:  # a cópia em claro do preparo local sai já: o que fica no disco das cópias é só a cifrada
            with tempos.etapa("limpeza_do_preparo_local"):
                limpeza["preparo_local"] = limpar(Path(local["pasta"]))
        # A última fronteira que pode parar (daqui em diante, só anotação) vem ANTES da conferência R177B-B-05: a
        # leitura do antivírus leva até 60 s e não pode alargar a janela entre conferir os GRAVADOS e promover
        # (revisão da 1.7.12, rodada 1).
        fronteiras.passar("antes da promoção")
        _conferir_antes_da_promocao(raiz)
        registro["promocao_iniciada_em"] = _hora()
        with tempos.etapa("promocao"):
            promo = _promover(raiz, registro)  # instalador e `__pycache__` (R177-ATU-02); interrompida: R177C-B-04
        with tempos.etapa("init"):
            promo.update(_init_e_cadeia(raiz, "promocao"))
        registro["user_version_depois"] = user_version(raiz)
        registro["instrucoes_raiz"] = _instrucoes_raiz(raiz, carimbo)  # antes da cópia DEPOIS, que as leva
        registro["politica_de_backup"] = politica_de_backup(raiz)  # idem: a cópia DEPOIS já leva as áreas novas
        fronteiras.passar("antes da cópia DEPOIS", promovida=True)
        rotulo = "depois-kit-" + nova + "-" + carimbo
        with tempos.etapa("copia_depois"):
            if cifrada:
                registro["depois"] = _kit_cifra(raiz, "criar", backups / rotulo, rotulo, cifra,
                                                Path(cifra["preparo_base"]) / rotulo, prazo)
            else:
                registro["depois"] = _backup(KIT, raiz, backups / rotulo, rotulo, prazo, momento="DEPOIS")
        fronteiras.passar("no fim", promovida=True)
    except Parada as p:
        promovendo = "promocao_iniciada_em" in registro
        if p.etapa == "prazo":  # U4: o que vale para a raiz depende de a promoção ter começado
            p.motivo += ("; a promoção já tinha começado: a raiz pode estar no kit novo; use o `desfazer` com o "
                         "registro desta atualização ou, sem ele, a cópia ANTES numa pasta nova (C9)" if promovendo
                         else "; a raiz NÃO foi alterada")
        achado = p.detalhes.get("leitura_bloqueada_pelo_antivirus")
        if achado and fronteiras.ativa:  # U2 com U6: o evento do Defender do mesmo caminho, se já lido
            fronteiras.ler("depois do bloqueio", promovida=promovendo)
            p.detalhes["eventos_do_antivirus"] = fronteiras.eventos_de([i["caminho"] for i in
                                                                        achado.get("bloqueados") or []])
        if cifrada and local and "preparo_local" not in limpeza:  # a cópia em claro do preparo local não fica
            limpeza["preparo_local"] = limpar(Path(local["pasta"]))
        with tempos.etapa("limpeza_do_codigo"):
            limpeza["codigo"] = limpar(codigo)  # antes do registro: a contagem vai junto
        registro["falha"] = {"etapa": p.etapa, "motivo": p.motivo, **p.detalhes}
        nome = "falha-atualizacao-kit-" + nova + "-" + carimbo + ".json"
        try:  # falha depois da promoção deixa a raiz no kit novo: o `desfazer` precisa poder usar este registro
            p.detalhes["registro"] = str(gravar(raiz, nome, registro, ancorar="promocao" in registro))
        except Parada as q:
            p.detalhes["registro"], p.detalhes["registro_nao_gravado"] = None, q.motivo
        else:
            if "promocao" in registro:  # registro ancorado: o comando pronto para voltar o código (R177C-B-04)
                p.detalhes["para_voltar"] = comando(Path(__file__), "desfazer", "--registro",
                                                    Path(p.detalhes["registro"]))
        p.detalhes["limpeza"] = limpeza
        raise
    finally:
        if "codigo" not in limpeza:
            with tempos.etapa("limpeza_do_codigo"):
                limpeza["codigo"] = limpar(codigo)
    registro["kit_depois"] = versao_do_kit(raiz)
    registro["concluido_em"] = agora()
    try:  # registro e âncora ANTES do inventário do host: travar ou falhar nele não perde a atualização (R177-VAL-04)
        arq = gravar(raiz, "atualizacao-kit-" + nova + "-" + carimbo + ".json", registro, ancorar=True)
    except Parada as p:
        raise Parada("registro", "a fundação foi atualizada, mas " + p.motivo + "; sem registro não há `desfazer`: a "
                     "volta é a cópia ANTES numa pasta nova (C9)", copia_antes=registro["antes"]["pasta"])
    host = _inventario_host(raiz)
    ensaio, cifrada = registro["ensaio"], cifra["modo"] == "cifrada"
    resumo = ["Fundação atualizada do kit " + str(antiga) + " para " + str(registro["kit_depois"]) + ".",
              *(["As cópias ANTES e DEPOIS estão CIFRADAS para a chave do titular (só ele as abre, com a senha); "
                 "a cópia em claro do preparo local foi apagada."] if cifrada else []),
              "Cópia de segurança ANTES: " + registro["antes"]["pasta"] + " (âncora "
              + registro["antes"]["sha256_manifesto"][:12] + "...).",
              "Ensaio numa cópia restaurada: " + str(ensaio["suite_na_copia_atualizada"]["total"])
              + " testes, nenhuma regressão.",
              "Cópia de segurança DEPOIS: " + registro["depois"]["pasta"] + " (âncora "
              + registro["depois"]["sha256_manifesto"][:12] + "...).",
              "Registro: " + str(arq) + "."]
    if ensaio["falhas_que_ja_existiam"]:
        resumo.append("Atenção: " + str(len(ensaio["falhas_que_ja_existiam"])) + " teste(s) já falhava(m) antes e "
                      "continua(m) falhando (não é regressão): " + ", ".join(ensaio["falhas_que_ja_existiam"][:3]))
    if registro["promocao"]["bytecode_nao_apagado"]:
        resumo.append("Atenção: o bytecode destas pastas não foi apagado; apague-as antes de usar a fundação (o Python "
                      "as refaz da fonte): " + "; ".join(registro["promocao"]["bytecode_nao_apagado"][:3]))
    if len(registro["antes"].get("tentativas", [])) > 1:
        resumo.append("A cópia ANTES falhou na promoção e foi refeita com o rótulo " + registro["antes"]["rotulo"]
                      + "; a sobra do preparo da primeira tentativa (contada no registro) tem os dados da fundação: "
                      "apague-a pela Lixeira, com o OK do titular.")
    if cifra.get("sem_cifra"):
        resumo.append("Atenção: as cópias saíram em CLARO por --sem-cifra (motivo: " + cifra["sem_cifra"] + ").")
    resumo += _resumo_limpeza(registro["limpeza"])
    resumo += _resumo_instrucoes(raiz, registro["instrucoes_raiz"]) + _resumo_politica(registro["politica_de_backup"])
    resumo += _resumo_copias(registro) + _resumo_host(raiz, host) + _resumo_antivirus(registro)
    resumo.append("Para voltar o código: " + comando(Path(__file__), "desfazer", "--registro", arq))
    return {"ok": True, "registro": str(arq), "inventario_host": host, "estimativa": registro["estimativa"],
            "limpeza": registro["limpeza"], "resumo": resumo}


def _resumo_copias(registro: dict) -> list:
    """Uma linha "Atenção: ..." por cópia (ANTES, a em claro do preparo local da cifrada, DEPOIS) cujo `backup criar`
    avisou algo: nuvem, nomes que ficam fora da cópia e os demais avisos do kit (1.7.12, COPIA-2). Sem aviso, nada."""
    antes = registro.get("antes") if isinstance(registro.get("antes"), dict) else {}
    linhas = []
    for quando, copia in (("ANTES", antes), ("ANTES, preparo local", antes.get("copia_local")),
                          ("DEPOIS", registro.get("depois"))):
        if not isinstance(copia, dict):
            continue
        partes = [t for t in copia.get("avisos") or [] if isinstance(t, str)]
        nuvem = copia.get("destino_nuvem") if isinstance(copia.get("destino_nuvem"), dict) else {}
        if nuvem.get("nivel") in ("confirmado", "possivel") and not any("nuvem" in t for t in partes):
            partes.append("a pasta das cópias parece sincronizada com a nuvem (" + str(nuvem.get("servico")) + ", "
                          + str(nuvem["nivel"]) + ")")
        nomes = copia.get("nomes_fora_da_copia") or []
        if nomes and not any("não entram na cópia" in t for t in partes):
            partes.append(("pelo menos " if len(nomes) >= MAX_NOMES_FORA_DA_COPIA else "") + str(len(nomes))
                          + " arquivo(s) ou pasta(s) com espaço ou ponto no fim do nome não entram na cópia no Windows "
                          "(lista no registro)")
        if partes:
            linhas.append("Atenção: a cópia " + quando + " avisou: " + "; ".join(partes))
    return linhas


def _resumo_antivirus(registro: dict) -> list:
    """O que a vigia do antivírus e o pedido de parada deixaram no registro (1.7.12, U5 e U6), em linhas simples."""
    av, linhas = registro.get("antivirus") or {}, []
    pedido_h = av.get("desde_pedido") if isinstance(av.get("desde_pedido"), dict) else {}
    if pedido_h.get("encurta") is True:  # lote s-pequenos (R2-ATUALIZADOR-1): a janela foi a pedida, não a padrão
        linhas.append("Atenção: o antivírus foi lido desde " + str(pedido_h.get("desde"))[:40] + " (pedido), não nas "
                      "últimas " + str(pedido_h.get("janela_padrao_h", JANELA_DO_ANTIVIRUS_H)) + " h.")
    if av.get("aceito"):
        linhas.append("Atenção: a atualização começou com achados do antivírus aceitos por --aceitar-antivirus "
                      "(motivo: " + str(av["aceito"]["motivo"]) + ").")
    fora = [a for a in av.get("achados", []) if a.get("nivel") == FORA_DA_JANELA_PEDIDA]
    if fora:  # revisão s-pequenos r1-2 B4: lidos na janela padrão, antes da hora pedida, sem parar
        linhas.append("Antivírus: " + str(len(fora)) + " achado(s) de antes da hora pedida, que ela deixou de fora "
                      "sem parar (veja `antivirus` no registro).")
    fora_avisos = [a for a in av.get("achados", []) if a.get("nivel") == AVISO_FORA_DA_JANELA_PEDIDA]
    if fora_avisos:  # lote s-fecho (revisão s-pequenos r2-2, B5): o que a segunda leitura viu, à parte
        linhas.append("Antivírus: " + str(len(fora_avisos)) + " aviso(s) de antes da hora pedida, lidos na janela "
                      "padrão, sem parar (veja `antivirus` no registro).")
    avisos = [a for a in av.get("achados", []) if a.get("nivel") not in ("para", FORA_DA_JANELA_PEDIDA,
                                                                         AVISO_FORA_DA_JANELA_PEDIDA)]
    if avisos:
        linhas.append("Antivírus: " + str(len(avisos)) + " aviso(s) durante a atualização, sem parar (veja "
                      "`antivirus` no registro).")
    nao_medidas = [x for x in av.get("leituras", []) if not x.get("medido")]
    if nao_medidas:
        linhas.append("Antivírus: não medido em " + str(len(nao_medidas)) + " leitura(s) (" + str(nao_medidas[0].get(
            "motivo")) + ").")
    parciais = [x for x in av.get("leituras", []) if x.get("medido") and x.get("parcial")]
    if parciais:
        linhas.append("Antivírus: medido em parte em " + str(len(parciais)) + " leitura(s) (" + str(parciais[0].get(
            "motivo")) + ").")
    if av.get("nuvem"):
        linhas.append("Atenção: um programa de sincronização com a nuvem (" + ", ".join(av["nuvem"]) + ") leu arquivos "
                      "que o antivírus examinou: a pasta das cópias parece sincronizada; tirá-la da sincronização é "
                      "decisão do titular.")
    pedido = registro.get("pedido_de_parada") or {}
    if pedido.get("ignorado"):
        linhas.append("O pedido de parada chegou depois da promoção e foi ignorado: a atualização seguiu até a cópia "
                      "DEPOIS.")
    return linhas


def _resumo_limpeza(limpeza: dict) -> list:
    """Sobra do ensaio ou do código conferido, que antes passava em silêncio: tem os dados da fundação."""
    linhas = []
    for nome, rotulo in (("ensaio", "da cópia de ensaio"), ("codigo", "da cópia conferida do código"),
                         ("preparo_local", "da cópia em claro do preparo local")):
        res = limpeza.get(nome) or {}
        if res.get("mantida"):
            linhas.append("A cópia de ensaio ficou em " + res["mantida"] + " (--manter-ensaio): ela tem os dados da "
                          "fundação; apague-a depois de examinar.")
        elif res and not res.get("limpa"):
            s = res.get("sobra") or {}
            linhas.append("Atenção: sobrou parte " + rotulo + " em " + str(res.get("pasta")) + " ("
                          + str(s.get("arquivos")) + " arquivos, " + str(s.get("pastas")) + " pastas, "
                          + str(s.get("bytes")) + " bytes; erros no registro): apague-a pela Lixeira, com o OK do "
                          "titular.")
    return linhas


def main(argv: list | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("checar")
    c.add_argument("--raiz", type=Path, required=True)
    e = sub.add_parser("estimar", help="só conta os arquivos que a cópia levaria e estima o tempo (sem banco e sem "
                                       "identidade)")
    e.add_argument("--raiz", type=Path, required=True)
    a = sub.add_parser("aplicar")
    a.add_argument("--raiz", type=Path, required=True)
    a.add_argument("--backups", type=Path, required=True,
                   help="pasta das cópias ANTES e DEPOIS (de preferência em outro disco; nunca dentro da raiz)")
    a.add_argument("--padrao-testes", default="test*.py", help="padrão da suíte de conformidade no ensaio")
    a.add_argument("--manter-ensaio", action="store_true",
                   help="não apaga a cópia de ensaio (ela tem os dados da fundação; apague-a depois de examinar)")
    a.add_argument("--pasta-ensaio", type=Path, default=None,
                   help="onde nasce a pasta nova do ensaio (padrão: a de --backups; com a chave da cópia instalada, o "
                        "preparo local, no disco interno, e nunca o disco das cópias; nunca dentro da raiz)")
    a.add_argument("--sem-cifra", metavar="MOTIVO", default=None,
                   help="grava as cópias em claro mesmo com a chave da cópia instalada (o motivo vai no registro)")
    a.add_argument("--prazo", type=int, default=None,
                   help="segundos por subprocesso longo (cópia, verificação, restauração e suíte); padrão: o maior "
                        "entre 3600 e três vezes a maior etapa estimada")
    a.add_argument("--pedido-de-parada", metavar="ARQUIVO", type=Path, default=None,
                   help="arquivo fora da raiz que, se aparecer, faz o aplicar parar na próxima fronteira antes da "
                        "promoção (depois dela, é anotado e ignorado)")
    a.add_argument("--antivirus-desde", metavar="ISO", default=None,
                   help="hora ISO com fuso desde a qual os eventos do antivírus contam no início, por exemplo "
                        + vigia.EXEMPLO_DE_HORA + "; padrão: as últimas 24 h")
    a.add_argument("--aceitar-antivirus", metavar="MOTIVO", default=None,
                   help="começa mesmo com achado do antivírus no início (decisão do titular; o motivo vai no registro)")
    d = sub.add_parser("desfazer")
    d.add_argument("--registro", type=Path, required=True)
    d.add_argument("--aceitar-banco-migrado", action="store_true",
                   help="volta o código mesmo com o banco em esquema novo (decisão da administração)")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "checar":
            res = checar(args.raiz)
            print(json.dumps(res, ensure_ascii=False, indent=1))
            return 0 if res["pode_aplicar"] else 1
        if args.cmd == "estimar":
            raiz = Path(args.raiz).resolve()
            if not raiz.is_dir():
                print(json.dumps({"ok": False, "motivo": "a raiz não é uma pasta: " + str(raiz)}, ensure_ascii=False))
                return 1
            comeco = time.monotonic()
            est = estimar(raiz)
            print(json.dumps({"ok": True, "raiz": str(raiz), "estimativa": est,
                              "contagem_s": round(time.monotonic() - comeco, 1)}, ensure_ascii=False, indent=1))
            return 0
        if args.cmd == "aplicar":
            if args.prazo is not None and args.prazo < 60:
                ap.error("--prazo deve ter pelo menos 60 segundos")
            desde = None
            if args.antivirus_desde:
                try:
                    desde = vigia.utc_com_fuso(args.antivirus_desde)
                except ValueError:
                    ap.error("--antivirus-desde precisa ser uma hora ISO com fuso, por exemplo "
                             + vigia.EXEMPLO_DE_HORA)
            res = aplicar(args.raiz, args.backups, args.padrao_testes, args.manter_ensaio, args.pasta_ensaio,
                          args.prazo, args.sem_cifra, pedido_de_parada=args.pedido_de_parada,
                          antivirus_desde=desde, aceitar_antivirus=args.aceitar_antivirus)
        else:
            res = desfazer(args.registro, args.aceitar_banco_migrado)
    except Parada as p:
        print(_json_na_tela({"ok": False, "etapa": p.etapa, "motivo": p.motivo, **p.detalhes}))
        return 1
    print(_json_na_tela(res))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
