"""Medidor de gasto (1.7.11): `scripts/medir_gasto.py`.

Transcrições fictícias em pasta temporária: a mesma `message.id` em várias linhas conta uma vez (a última linha
legível), `usage` ausente ou malformado nunca vira zero, o tamanho dos resultados de ferramenta sai por nome (ligando o
`tool_use_id` ao `tool_use`), linha que não é JSON e arquivo ausente viram contagem de "não lido", e nenhum texto de
mensagem aparece na saída.

Degrau 0 da E3 (1.7.12): faixas de tamanho, permanência, saída guardada pelo host e repetição (`Degrau0Test`), e o modo
`--sessoes` (`SessoesTest`): perfil fictício em pasta descartável, abertura e listagem espiadas para provar que só os
ids da lista são tocados, e a saída só com números.
"""

from __future__ import annotations

import builtins
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from apoio import SCRIPTS, criar_ligacao_dir

sys.path.insert(0, str(SCRIPTS))
import medir_gasto  # noqa: E402

CANARIO = "SEGREDO-CANARIO-NAO-IMPRIMIR"


def _usage(i=0, o=0, cl=0, cc=0):
    return {"input_tokens": i, "output_tokens": o, "cache_read_input_tokens": cl, "cache_creation_input_tokens": cc}


def _assistente(mid, modelo="modelo-a", usage=None, blocos=None):
    msg = {"role": "assistant", "id": mid, "model": modelo, "content": blocos or [{"type": "text", "text": CANARIO}]}
    if usage is not None:
        msg["usage"] = usage
    return {"type": "assistant", "message": msg}


def _uso(tid, nome, entrada=None):
    return {"type": "tool_use", "id": tid, "name": nome, "input": entrada or {}}


def _resultado(tid, conteudo):
    return {"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": tid, "content": conteudo}]}}


def _gravar(pasta: Path, nome: str, linhas) -> Path:
    caminho = pasta / nome
    partes = [l if isinstance(l, str) else json.dumps(l) for l in linhas]
    caminho.write_bytes(("\n".join(partes) + "\n").encode("utf-8"))
    return caminho


class MedirGastoTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.pasta = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def test_mesma_message_id_em_varias_linhas_conta_uma_vez(self):
        arq = _gravar(self.pasta, "a.jsonl", [
            _assistente("m1", usage=_usage(10, 5, 100, 20), blocos=[{"type": "thinking", "thinking": "x"}]),
            _assistente("m1", usage=_usage(10, 5, 100, 20), blocos=[{"type": "text", "text": "y"}]),
            _assistente("m1", usage=_usage(10, 9, 100, 20), blocos=[_uso("t1", "Bash")]),
            _assistente("m2", "modelo-b", _usage(1, 2, 3, 4)),
        ])
        r = medir_gasto.medir([arq])
        self.assertEqual(r["tokens"]["respostas_contadas"], 2)
        # a última linha legível de m1 vale (saída 9, não 5+5+9)
        self.assertEqual(r["tokens"]["total"], {"entrada": 11, "saida": 11, "cache_lido": 103, "cache_criado": 24})
        self.assertEqual(r["tokens"]["por_modelo"]["modelo-a"]["saida"], 9)
        self.assertEqual(r["tokens"]["por_modelo"]["modelo-b"]["respostas"], 1)
        self.assertEqual(r["tokens"]["por_arquivo"]["a.jsonl"]["respostas"], 2)

    def test_usage_ausente_ou_malformado_nao_vira_zero(self):
        arq = _gravar(self.pasta, "a.jsonl", [
            _assistente("sem"),
            _assistente("faltando", usage={"input_tokens": 5, "output_tokens": 1}),
            _assistente("texto", usage=_usage(i=1) | {"output_tokens": "9"}),
            _assistente("negativo", usage=_usage(i=-1)),
            _assistente("bool", usage=_usage() | {"input_tokens": True}),
            _assistente("ok", usage=_usage(2, 3, 4, 5)),
            _assistente("ok2", usage=_usage(1, 1, 1, 1)),
            _assistente("ok2"),  # linha posterior sem usage não apaga a leitura boa
        ])
        r = medir_gasto.medir([arq])
        self.assertEqual(r["nao_lido"]["resposta_sem_usage_legivel"], 5)
        self.assertEqual(r["tokens"]["respostas_contadas"], 2)
        self.assertEqual(r["tokens"]["total"], {"entrada": 3, "saida": 4, "cache_lido": 5, "cache_criado": 6})

    def test_resposta_sem_message_id_vai_para_nao_lido(self):
        linha = _assistente("x", usage=_usage(1, 1, 1, 1))
        del linha["message"]["id"]
        r = medir_gasto.medir([_gravar(self.pasta, "a.jsonl", [linha])])
        self.assertEqual(r["nao_lido"]["resposta_sem_message_id"], 1)
        self.assertEqual(r["tokens"]["respostas_contadas"], 0)

    def test_linhas_api_request_repetem_mensagens_e_nao_contam(self):
        copia = {"type": "api-request-blob", "message": {"role": "assistant", "content": [_uso("t1", "Bash")]}}
        copia_user = {"type": "api-request-blob", "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "t1", "content": "x" * 50}]}}
        r = medir_gasto.medir([_gravar(self.pasta, "a.jsonl", [copia, copia_user])])
        self.assertEqual(r["nao_lido"]["resposta_sem_message_id"], 0)
        self.assertEqual(r["resultados_de_ferramenta"]["caracteres_total"], 0)

    def test_dois_arquivos_somam_sem_contar_a_mesma_resposta_duas_vezes(self):
        a = _gravar(self.pasta, "a.jsonl", [_assistente("m1", usage=_usage(1, 1, 1, 1)),
                                            _assistente("m2", usage=_usage(2, 2, 2, 2))])
        b = _gravar(self.pasta, "b.output", [_assistente("m2", usage=_usage(2, 2, 2, 2)),
                                             _assistente("m3", usage=_usage(4, 4, 4, 4))])
        r = medir_gasto.medir([a, b])
        self.assertEqual(r["tokens"]["respostas_contadas"], 3)
        self.assertEqual(r["tokens"]["total"]["entrada"], 7)
        soma_arquivos = sum(v["entrada"] for v in r["tokens"]["por_arquivo"].values())
        self.assertEqual(soma_arquivos, 7)

    def test_resultados_de_ferramenta_por_nome_e_bash_por_comando(self):
        arq = _gravar(self.pasta, "a.jsonl", [
            _assistente("m1", usage=_usage(), blocos=[
                _uso("t1", "Bash", {"command": "cd /x/y && gh api repos/o/r/contents/z -H 'A: b'"}),
                _uso("t2", "Read", {"file_path": "/segredo/caminho"}),
                _uso("t3", "Bash", {"command": "(cd 'pasta' && git -C pasta status)"}),
                _uso("t4", "Bash", {"command": "FOO=1 /usr/bin/python3 -B -m unittest"}),
            ]),
            _resultado("t1", "a" * 100),
            _resultado("t2", [{"type": "text", "text": "b" * 40}, {"type": "image", "source": {}}]),
            _resultado("t3", "c" * 10),
            _resultado("t4", "d" * 5),
            _resultado("t4", "d" * 5),  # repetição do mesmo resultado não conta duas vezes
            _resultado("desconhecido", "e" * 7),
        ])
        r = medir_gasto.medir([arq])["resultados_de_ferramenta"]
        self.assertEqual(r["por_ferramenta"]["Bash"], {"resultados": 3, "caracteres": 115, "maior": 100})
        self.assertEqual(r["por_ferramenta"]["Read"]["caracteres"], 40)
        self.assertEqual(r["por_ferramenta"]["(sem nome)"]["caracteres"], 7)
        self.assertEqual(r["caracteres_total"], 162)
        self.assertEqual(r["bash_por_comando"]["gh api"]["caracteres"], 100)
        self.assertEqual(r["bash_por_comando"]["git"]["caracteres"], 10)
        self.assertEqual(r["bash_por_comando"]["python3"]["caracteres"], 5)
        texto = json.dumps(r)
        self.assertNotIn("segredo", texto)
        self.assertNotIn("repos/o/r", texto)

    def test_categoria_do_comando_pula_cd_e_atribuicao_com_aspas(self):
        c = medir_gasto._comando
        self.assertEqual(c({"command": 'W="E:/a b"; cd "$W/x" && python -B y.py'}), "python")
        self.assertEqual(c({"command": "(cd p && git -C p log | head)"}), "git")
        self.assertEqual(c({"command": "gh api repos/o/r"}), "gh api")
        self.assertEqual(c({"command": "for f in a; do ls; done"}), "for")
        self.assertEqual(c({"command": "$(x)"}), "(outro)")
        self.assertEqual(c({"command": 5}), "(sem comando)")
        self.assertEqual(c(None), "(sem comando)")

    def test_linha_quebrada_campo_ausente_e_arquivo_ausente_nao_quebram(self):
        arq = _gravar(self.pasta, "a.jsonl", [
            "isto não é JSON", "{", "[1, 2]", "null", '{"type": "assistant"}', '{"message": "texto"}',
            '{"type": "user", "message": {"content": [{"type": "tool_result"}]}}',
            '{"type": "user", "message": {"content": "só texto"}}',
            _assistente("ok", usage=_usage(1, 2, 3, 4)),
        ])
        r = medir_gasto.medir([arq, self.pasta / "nao-existe.jsonl"])
        self.assertEqual(r["nao_lido"]["linha_nao_json"], 2)
        self.assertEqual(r["nao_lido"]["resultado_sem_tool_use_id"], 1)
        self.assertEqual(r["nao_lido"]["arquivo_ausente_ou_ilegivel"], 1)
        self.assertEqual(r["tokens"]["total"]["saida"], 2)
        self.assertEqual(r["arquivos"][1]["erro"], "ausente ou ilegível")

    def test_linha_grande_e_descartada_e_contada_sem_perder_as_vizinhas(self):
        arq = self.pasta / "a.jsonl"
        boa1 = json.dumps(_assistente("m1", usage=_usage(1, 1, 1, 1)))
        boa2 = json.dumps(_assistente("m2", usage=_usage(2, 2, 2, 2)))
        arq.write_bytes((boa1 + "\n" + "x" * 5000 + "\n" + boa2 + "\n").encode("utf-8"))
        with mock.patch.object(medir_gasto, "LIMITE_LINHA", 1000):
            r = medir_gasto.medir([arq])
        self.assertEqual(r["nao_lido"]["linha_grande"], 1)
        self.assertEqual(r["tokens"]["respostas_contadas"], 2)
        self.assertEqual(r["arquivos"][0]["linhas"], 3)

    def test_pasta_pega_jsonl_e_output_e_nome_repetido_ganha_sufixo(self):
        (self.pasta / "sub").mkdir()
        _gravar(self.pasta, "a.jsonl", [_assistente("m1", usage=_usage(1, 1, 1, 1))])
        _gravar(self.pasta / "sub", "a.jsonl", [_assistente("m2", usage=_usage(1, 1, 1, 1))])
        _gravar(self.pasta, "b.output", [_assistente("m3", usage=_usage(1, 1, 1, 1))])
        _gravar(self.pasta, "c.txt", [_assistente("m4", usage=_usage(1, 1, 1, 1))])
        (self.pasta / "vazio.output").write_bytes(b"")
        r = medir_gasto.medir([self.pasta])
        self.assertEqual(r["tokens"]["respostas_contadas"], 3)
        nomes = sorted(i["arquivo"] for i in r["arquivos"])
        self.assertEqual(nomes, ["a.jsonl", "a.jsonl#2", "b.output", "vazio.output"])

    def test_saida_nao_traz_texto_de_mensagem_nem_caminho(self):
        arq = _gravar(self.pasta, "a.jsonl", [
            _assistente("m1", usage=_usage(1, 1, 1, 1), blocos=[
                {"type": "text", "text": CANARIO}, _uso("t1", "Bash", {"command": f"echo {CANARIO}"})]),
            _resultado("t1", CANARIO * 3),
        ])
        saida = self.pasta / "r.json"
        proc = subprocess.run([sys.executable, "-I", "-B", str(SCRIPTS / "medir_gasto.py"), str(arq)],
                              capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn(CANARIO, proc.stdout)
        self.assertNotIn(self._tmp.name, proc.stdout)
        self.assertEqual(json.loads(proc.stdout)["resultados_de_ferramenta"]["bash_por_comando"]["echo"]["caracteres"],
                         len(CANARIO) * 3)
        proc = subprocess.run([sys.executable, "-I", "-B", str(SCRIPTS / "medir_gasto.py"), str(arq),
                               "--saida", str(saida)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout, "")
        dados = saida.read_bytes()
        self.assertNotIn(b"\r\n", dados)
        self.assertNotIn(CANARIO.encode(), dados)
        self.assertEqual(json.loads(dados)["tokens"]["total"]["entrada"], 1)


class Degrau0Test(unittest.TestCase):
    """Degrau 0 da E3 (1.7.12): faixas de tamanho, permanência, saída guardada pelo host e repetição."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.pasta = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def test_faixas_de_tamanho_por_ferramenta_e_por_categoria_do_bash(self):
        tamanhos = [2000, 2001, 8000, 8001, 30000, 30001]
        usos = [_uso(f"t{i}", "Bash", {"command": "python x.py"}) for i in range(len(tamanhos))]
        linhas = [_assistente("m1", usage=_usage(), blocos=usos + [_uso("r", "Read")])]
        linhas += [_resultado(f"t{i}", "a" * n) for i, n in enumerate(tamanhos)] + [_resultado("r", "b" * 10)]
        d = medir_gasto.medir([_gravar(self.pasta, "a.jsonl", linhas)])["degrau0"]
        esperado = {"ate_2k": (1, 2000), "2k_a_8k": (2, 10001), "8k_a_30k": (2, 38001), "acima_30k": (1, 30001)}
        for bloco in (d["por_ferramenta"]["Bash"], d["bash_por_comando"]["python"], d["total"]):
            faixas = {k: (v["resultados"], v["caracteres"]) for k, v in bloco["faixas"].items()}
            if bloco is d["total"]:
                esperado_total = dict(esperado, ate_2k=(2, 2010))
                self.assertEqual(faixas, esperado_total)
            else:
                self.assertEqual(faixas, esperado)
        self.assertEqual(d["por_ferramenta"]["Read"]["faixas"]["ate_2k"], {"resultados": 1, "caracteres": 10})
        self.assertEqual(d["limites_das_faixas"], [2000, 8000, 30000])

    def test_permanencia_e_caracteres_vezes_respostas_seguintes_no_mesmo_arquivo(self):
        a = _gravar(self.pasta, "a.jsonl", [
            _assistente("m1", usage=_usage(), blocos=[_uso("t1", "Bash", {"command": "pytest"})]),
            _resultado("t1", "a" * 100),
            _assistente("m2", usage=_usage()),
            _assistente("m2", usage=_usage()),  # mesma resposta em outra linha: conta uma vez
            _assistente("m3", usage=_usage(), blocos=[_uso("t2", "Read")]),
            _resultado("t2", "b" * 10),
            _assistente("m4", usage=_usage()),
            _assistente("m3"),  # linha tardia de uma resposta já vista: não é resposta nova
            _assistente("m5", usage=_usage(), blocos=[_uso("t3", "Read")]),
            _resultado("t3", "c" * 7),  # nenhuma resposta depois: permanência 0
        ])
        b = _gravar(self.pasta, "b.jsonl", [
            _assistente("n1", usage=_usage(), blocos=[_uso("u1", "Bash", {"command": "pytest"})]),
            _resultado("u1", "d" * 5),
            _assistente("n2", usage=_usage()),
        ])
        d = medir_gasto.medir([a, b])["degrau0"]
        # t1: m2, m3, m4, m5 = 4 x 100; t2: m4, m5 = 2 x 10; t3: 0; u1: n2 = 1 x 5 (só o mesmo arquivo)
        self.assertEqual(d["total"]["permanencia"], 400 + 20 + 0 + 5)
        self.assertEqual(d["por_ferramenta"]["Bash"]["permanencia"], 405)
        self.assertEqual(d["por_ferramenta"]["Read"]["permanencia"], 20)
        self.assertEqual(d["bash_por_comando"]["pytest"]["permanencia"], 405)

    def test_saida_guardada_pelo_host_e_resultados_filtraveis(self):
        marcador = medir_gasto.MARCADORES_GUARDADO
        guardados = [marcador[0] + "\nOutput too large (31 KB)", marcador[1] + " (5 MB)", "  " + marcador[0] + "z" * 6000]
        sem_marcador = ["x" * 10 + marcador[0], "e" * 5000, "f" * 3999, "g" * 4000]
        textos = guardados + sem_marcador
        blocos = [_uso(f"t{i}", "Bash", {"command": "python -B -m unittest"}) for i in range(len(textos))]
        linhas = [_assistente("m1", usage=_usage(), blocos=blocos)]
        linhas += [_resultado(f"t{i}", t) for i, t in enumerate(textos)]
        linhas += [_resultado("t0", marcador[0] + "w" * 50)]  # mesmo tool_use_id: não conta duas vezes
        outro = _assistente("m2", usage=_usage(), blocos=[_uso("l1", "Bash", {"command": "python y"})])
        linhas += [outro, _resultado("l1", [{"type": "text", "text": marcador[1] + " (2 MB)"}, "resto"])]
        d = medir_gasto.medir([_gravar(self.pasta, "a.jsonl", linhas)])["degrau0"]
        esperado_chars = sum(len(t) for t in guardados) + len(marcador[1] + " (2 MB)") + len("resto")
        self.assertEqual(d["total"]["guardado_pelo_host"], {"resultados": 4, "caracteres": esperado_chars})
        self.assertEqual(d["total"]["acima_4k_sem_marcador"]["resultados"], 2)
        self.assertEqual(d["total"]["acima_4k_sem_marcador"]["caracteres"], 9000)
        self.assertEqual(d["bash_por_comando"]["python"]["acima_4k_sem_marcador"]["caracteres"], 9000)
        # os resultados de m1 têm só m2 depois (1 resposta): a permanência dos filtráveis é caracteres x 1
        self.assertEqual(d["total"]["acima_4k_sem_marcador"]["permanencia"], 9000)

    def test_repeticao_sequencias_de_tres_ou_mais_chamadas_identicas(self):
        n = iter(range(1000))

        def uso(nome, entrada):
            return _uso(f"t{next(n)}", nome, entrada)

        ls = {"command": "ls", "timeout": 5}
        ls_outra_ordem = {"timeout": 5, "command": "ls"}
        m3 = _assistente("m3", usage=_usage(), blocos=[uso("Grep", {"pattern": "p"}), uso("Grep", {"pattern": "p"})])
        a = _gravar(self.pasta, "a.jsonl", [
            _assistente("m1", usage=_usage(), blocos=[uso("Bash", ls), uso("Bash", ls_outra_ordem), uso("Bash", ls)]),
            _assistente("m1b", usage=_usage(), blocos=[uso("Read", {"file_path": "x"}), uso("Read", {"file_path": "x"})]),
            _assistente("m2", usage=_usage(), blocos=[uso("Grep", {"pattern": "p"}), uso("Grep", {"pattern": "p"})]),
            m3, m3,  # a mesma linha repetida (mesmos tool_use_id) não aumenta a sequência
            _assistente("m4", usage=_usage(), blocos=[uso("Bash", {"command": "ls"}), uso("Bash", ls), uso("Bash", ls)]),
        ])
        b = _gravar(self.pasta, "b.jsonl", [
            _assistente("n1", usage=_usage(), blocos=[uso("Bash", ls)]),  # não continua a sequência do arquivo a
        ])
        r = medir_gasto.medir([a, b])
        rep = r["degrau0"]["repeticao"]
        # Bash ls x3 (1), Read x2 (não), Grep x4 (1), Bash {"command": "ls"} diferente de ls+timeout, depois ls x2 (não)
        self.assertEqual(rep["sequencias"], 2)
        self.assertEqual(rep["chamadas_em_sequencias"], 7)
        self.assertEqual(rep["maior_sequencia"], 4)
        self.assertEqual(rep["por_ferramenta"], {"Bash": {"sequencias": 1, "chamadas": 3},
                                                 "Grep": {"sequencias": 1, "chamadas": 4}})

    def test_saida_do_degrau0_nao_traz_comando_resultado_nem_hash(self):
        marcador = medir_gasto.MARCADORES_GUARDADO[0]
        comando = {"command": f"echo {CANARIO}"}
        arq = _gravar(self.pasta, "a.jsonl", [
            _assistente("m1", usage=_usage(1, 1, 1, 1), blocos=[_uso(f"t{i}", "Bash", comando) for i in range(3)]),
            *[_resultado(f"t{i}", marcador + CANARIO * 400) for i in range(3)],
            _assistente("m2", usage=_usage(1, 1, 1, 1)),
        ])
        proc = subprocess.run([sys.executable, "-I", "-B", str(SCRIPTS / "medir_gasto.py"), str(arq)],
                              capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn(CANARIO, proc.stdout)
        self.assertNotIn(self._tmp.name, proc.stdout)
        self.assertIsNone(re.search(r"[0-9a-f]{64}", proc.stdout))
        d = json.loads(proc.stdout)["degrau0"]
        self.assertEqual(d["repeticao"]["sequencias"], 1)
        self.assertEqual(d["total"]["guardado_pelo_host"]["resultados"], 3)
        self.assertEqual(d["bash_por_comando"]["echo"]["permanencia"], 3 * (len(marcador) + len(CANARIO) * 400))


RAIZ = "/mnt/c/Raiz de Exemplo"  # raiz de exemplo: nunca a raiz real
ID_A = "aaaaaaaa-1111-4111-8111-aaaaaaaaaaaa"  # na lista
ID_B = "bbbbbbbb-2222-4222-8222-bbbbbbbbbbbb"  # fora da lista: não pode ser aberta nem contada
ID_C = "cccccccc-3333-4333-8333-cccccccccccc"  # na lista, sem arquivo
ID_D = "dddddddd-4444-4444-8444-dddddddddddd"


class SessoesTest(unittest.TestCase):
    """Modo `--sessoes`: perfil fictício em pasta descartável; só os ids da lista são abertos; só números saem."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.pasta = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.home = self.pasta / "home"
        self.perfil = self.home / ".claude" / "projects" / medir_gasto.nome_do_perfil(RAIZ)
        self.perfil.mkdir(parents=True)

    def _sessao(self, sid, usage, resultado="r" * 20, subagentes=None):
        _gravar(self.perfil, f"{sid}.jsonl", [
            _assistente(f"{sid[:4]}-1", usage=_usage(*usage), blocos=[_uso("t1", "Bash", {"command": "pytest"})]),
            _resultado("t1", resultado + CANARIO),
        ])
        for rel, u in (subagentes or {}).items():
            destino = self.perfil / sid / "subagents" / rel
            destino.parent.mkdir(parents=True, exist_ok=True)
            _gravar(destino.parent, destino.name, [_assistente(f"{sid[:4]}-{rel}", usage=_usage(*u))])

    def _lista(self, *linhas, nome="lista.txt") -> Path:
        caminho = self.pasta / nome
        caminho.write_bytes(("\n".join(linhas) + "\n").encode("utf-8"))
        return caminho

    def _montar(self):
        self._sessao(ID_A, (1, 1, 1, 1), subagentes={"x/agent-1.jsonl": (2, 2, 2, 2)})
        (self.perfil / ID_A / "subagents" / "agent-2.output").write_bytes(
            (json.dumps(_assistente("so-output", usage=_usage(100, 100, 100, 100))) + "\n").encode())
        self._sessao(ID_B, (1000, 1000, 1000, 1000), subagentes={"agent-9.jsonl": (500, 500, 500, 500)})
        _gravar(self.perfil, "outro.jsonl", [_assistente("outro", usage=_usage(7, 7, 7, 7))])

    def test_nome_do_perfil_troca_o_que_nao_e_letra_nem_digito_por_hifen(self):
        self.assertEqual(medir_gasto.nome_do_perfil("C:\\Raiz de Exemplo"), "C--Raiz-de-Exemplo")
        self.assertEqual(medir_gasto.nome_do_perfil(Path("/mnt/c/Raiz de Exemplo")), "-mnt-c-Raiz-de-Exemplo")

    def test_lista_aceita_comentario_vazio_bom_e_repeticao(self):
        lista = self.pasta / "l.txt"
        lista.write_bytes(("\ufeff# cabeçalho\n\n" + f"{ID_A}  sessão da versão\n{ID_C}\t# outra\n{ID_A} de novo\n").encode("utf-8"))
        self.assertEqual(medir_gasto.ler_lista_sessoes(lista), ([ID_A, ID_C], 1))

    def test_lista_recusa_id_fora_do_formato_sem_citar_o_texto(self):
        ruins = [CANARIO, ID_A.upper(), ID_A[:-1], ID_A + "0", "../" + ID_A[3:], ID_A[:-4] + ".jsonl",
                 "a" * 18 + "/" + "a" * 17, ID_A.replace("-", ":")]
        for ruim in ruins:
            with self.subTest(ruim=ruim):
                lista = self._lista(f"{ID_C} ok", f"{ruim} comentário")
                with self.assertRaises(ValueError) as ctx:
                    medir_gasto.ler_lista_sessoes(lista)
                self.assertIn("linha 2", str(ctx.exception))
                self.assertNotIn(CANARIO, str(ctx.exception))
        with self.assertRaises(ValueError):
            medir_gasto.ler_lista_sessoes(self._lista("# só comentário", ""))
        (self.pasta / "bin.txt").write_bytes(b"\xff\xfe\x00bad")
        with self.assertRaises(ValueError):
            medir_gasto.ler_lista_sessoes(self.pasta / "bin.txt")
        with self.assertRaises(ValueError):
            medir_gasto.ler_lista_sessoes(self.pasta / "nao-existe.txt")
        with self.assertRaises(ValueError):
            medir_gasto.medir_sessoes(["../fora"], RAIZ, self.home)

    def test_so_abre_os_arquivos_dos_ids_da_lista_e_nunca_lista_o_perfil(self):
        self._montar()
        abertos, listados = [], []
        real_open, real_scandir = builtins.open, os.scandir

        def espiao_open(arquivo, *a, **k):
            texto = os.fspath(arquivo) if isinstance(arquivo, (str, bytes, os.PathLike)) else ""
            texto = os.fsdecode(texto)
            abertos.append(texto.replace("\\", "/"))
            if ID_B in texto or "outro" in texto or "agent-9" in texto or "agent-2" in texto:
                raise AssertionError(f"abriu arquivo que a lista não manda abrir: {texto}")
            return real_open(arquivo, *a, **k)

        def espiao_scandir(caminho="."):
            listados.append(os.fsdecode(os.fspath(caminho)).replace("\\", "/"))
            return real_scandir(caminho)

        with mock.patch("builtins.open", espiao_open), mock.patch("os.scandir", espiao_scandir):
            r = medir_gasto.medir_sessoes([ID_A, ID_C], RAIZ, self.home)
        perfil = self.perfil.as_posix()
        self.assertEqual(sorted(abertos), [f"{perfil}/{ID_A}.jsonl", f"{perfil}/{ID_A}/subagents/x/agent-1.jsonl"])
        self.assertTrue(listados)
        self.assertTrue(all(p.startswith(f"{perfil}/{ID_A}/subagents") for p in listados), listados)
        self.assertEqual(r["tokens"]["total"], {"entrada": 3, "saida": 3, "cache_lido": 3, "cache_criado": 3})
        self.assertEqual(r["tokens"]["respostas_contadas"], 2)
        self.assertEqual([i["arquivo"] for i in r["arquivos"]], [f"{ID_A}.jsonl", f"{ID_A}/subagents/x/agent-1.jsonl"])
        self.assertEqual(r["sessoes"], {"ids_na_lista": 2, "linhas_repetidas": 0, "ids_sem_arquivo": 1,
                                        "arquivos_de_subagente": 1, "ligacoes_ignoradas": 0, "perfil_encontrado": True,
                                        "nao_medido": list(medir_gasto.NAO_MEDIDO_SESSOES)})
        self.assertIn("worktree", " ".join(r["sessoes"]["nao_medido"]))  # o limite de uma raiz por execução
        texto = json.dumps(r)
        for proibido in (ID_B, "outro", "agent-9", CANARIO, self._tmp.name):
            self.assertNotIn(proibido, texto)
        self.assertEqual(r["resultados_de_ferramenta"]["bash_por_comando"]["pytest"]["caracteres"], 20 + len(CANARIO))

    def test_perfil_inexistente_conta_todos_os_ids_sem_arquivo(self):
        r = medir_gasto.medir_sessoes([ID_A, ID_B], "/mnt/c/Outra Raiz", self.home)
        self.assertEqual(r["sessoes"]["ids_sem_arquivo"], 2)
        self.assertFalse(r["sessoes"]["perfil_encontrado"])
        self.assertEqual(r["tokens"]["respostas_contadas"], 0)

    def test_arquivo_de_sessao_ligado_a_outro_arquivo_nao_e_aberto(self):
        self._montar()
        try:
            (self.perfil / f"{ID_D}.jsonl").symlink_to(self.perfil / f"{ID_B}.jsonl")
            (self.perfil / ID_A / "subagents" / "ln.jsonl").symlink_to(self.perfil / ID_B / "subagents" / "agent-9.jsonl")
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"link simbólico indisponível neste ambiente: {exc}")
        r = medir_gasto.medir_sessoes([ID_A, ID_D], RAIZ, self.home)
        self.assertEqual(r["tokens"]["total"]["entrada"], 3)
        self.assertEqual(r["sessoes"]["ids_sem_arquivo"], 1)
        self.assertEqual(r["sessoes"]["ligacoes_ignoradas"], 2)

    def test_ligacao_reconhecida_pelo_medidor_e_ignorada_com_duble_do_reconhecimento(self):
        # Dublê: o teste acima precisa de link simbólico (pula no Windows sem privilégio); aqui só se troca o
        # reconhecimento da ligação, para provar que o arquivo reconhecido como ligação nunca é aberto.
        self._montar()
        with mock.patch.object(medir_gasto, "_e_ligacao", lambda p: p.name == f"{ID_A}.jsonl"):
            r = medir_gasto.medir_sessoes([ID_A], RAIZ, self.home)
        self.assertEqual(r["tokens"]["total"]["entrada"], 2)  # só o subagente
        self.assertEqual(r["sessoes"]["ligacoes_ignoradas"], 1)
        self.assertEqual([i["arquivo"] for i in r["arquivos"]], [f"{ID_A}/subagents/x/agent-1.jsonl"])

    def test_pasta_ligada_dentro_dos_subagentes_nao_e_percorrida(self):
        self._montar()
        criar_ligacao_dir(self.perfil / ID_A / "subagents" / "lnk", self.perfil / ID_B / "subagents")
        r = medir_gasto.medir_sessoes([ID_A], RAIZ, self.home)
        self.assertEqual(r["tokens"]["total"]["entrada"], 3)
        self.assertEqual(r["sessoes"]["ligacoes_ignoradas"], 1)
        self.assertNotIn("agent-9", json.dumps(r))

    def test_ligacao_no_proprio_id_ou_na_pasta_de_subagentes_nao_e_percorrida(self):
        # Retorno antecipado de `_arquivos_da_sessao`: `<id>/subagents` ou `<id>` como junção de pasta para a sessão B.
        self._sessao(ID_A, (1, 1, 1, 1))
        self._sessao(ID_B, (1000, 1000, 1000, 1000), subagentes={"agent-9.jsonl": (500, 500, 500, 500)})
        (self.perfil / ID_A).mkdir()
        criar_ligacao_dir(self.perfil / ID_A / "subagents", self.perfil / ID_B / "subagents")
        criar_ligacao_dir(self.perfil / ID_D, self.perfil / ID_B)
        r = medir_gasto.medir_sessoes([ID_A, ID_D], RAIZ, self.home)
        self.assertEqual(r["tokens"]["total"]["entrada"], 1)  # só a sessão A
        self.assertEqual([i["arquivo"] for i in r["arquivos"]], [f"{ID_A}.jsonl"])
        self.assertEqual((r["sessoes"]["ligacoes_ignoradas"], r["sessoes"]["ids_sem_arquivo"]), (2, 1))
        self.assertNotIn("agent-9", json.dumps(r))

    def test_nome_do_perfil_normaliza_barra_final_e_caminho_relativo(self):
        esperado = medir_gasto.nome_do_perfil(RAIZ)
        for forma in (RAIZ + "/", RAIZ + "\\", RAIZ.replace("/", "\\"), RAIZ.replace("/", "\\") + "\\"):
            with self.subTest(forma=forma):
                self.assertEqual(medir_gasto.nome_do_perfil(forma), esperado)
        self.assertEqual(medir_gasto.nome_do_perfil("."), medir_gasto.nome_do_perfil(os.getcwd()))
        self.assertEqual(medir_gasto.nome_do_perfil(os.path.join("sub", "x")),
                         medir_gasto.nome_do_perfil(os.path.join(os.getcwd(), "sub", "x")))
        self.assertNotEqual(medir_gasto.nome_do_perfil("."), "-")
        self.assertEqual(medir_gasto.nome_do_perfil("C:\\"), "C--")  # a raiz da unidade mantém a barra
        self.assertEqual(medir_gasto.nome_do_perfil("C:\\Raiz de Exemplo\\"), "C--Raiz-de-Exemplo")

    def test_linha_de_comando_acha_o_perfil_com_raiz_de_barra_final(self):
        self._montar()
        lista = self._lista(f"{ID_A} ok")
        for raiz in (RAIZ + "/", RAIZ.replace("/", "\\") + "\\"):
            with self.subTest(raiz=raiz):
                proc = self._cli("--sessoes", lista, "--raiz", raiz)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                dados = json.loads(proc.stdout)
                self.assertTrue(dados["sessoes"]["perfil_encontrado"])
                self.assertEqual(dados["tokens"]["total"]["entrada"], 3)

    def _cli(self, *args):
        env = {**os.environ, "HOME": str(self.home), "USERPROFILE": str(self.home), "PYTHONUTF8": "1"}
        return subprocess.run([sys.executable, "-I", "-B", str(SCRIPTS / "medir_gasto.py"), *map(str, args)],
                              capture_output=True, text=True, encoding="utf-8", env=env, stdin=subprocess.DEVNULL)

    def test_linha_de_comando_so_devolve_numeros_dos_ids_listados(self):
        self._montar()
        lista = self._lista(f"{ID_A} versão atual", f"{ID_C} sem arquivo", f"{ID_A} repetida")
        proc = self._cli("--sessoes", lista, "--raiz", RAIZ)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for proibido in (ID_B, "outro", "agent-9", CANARIO, self._tmp.name, "pytest x"):
            self.assertNotIn(proibido, proc.stdout)
        dados = json.loads(proc.stdout)
        self.assertEqual(dados["tokens"]["total"]["entrada"], 3)
        self.assertEqual(dados["sessoes"]["ids_sem_arquivo"], 1)
        self.assertEqual(dados["sessoes"]["ids_na_lista"], 2)
        self.assertEqual(dados["sessoes"]["linhas_repetidas"], 1)
        self.assertIn("worktree", " ".join(dados["sessoes"]["nao_medido"]))
        saida = self.pasta / "r.json"
        proc = self._cli("--sessoes", lista, "--raiz", RAIZ, "--saida", saida)
        self.assertEqual((proc.returncode, proc.stdout), (0, ""))
        self.assertNotIn(b"\r\n", saida.read_bytes())

    def test_linha_de_comando_recusa_o_que_nao_e_seguro_com_codigo_2(self):
        self._montar()
        boa = self._lista(f"{ID_A} ok")
        ruim = self._lista(f"{ID_A} ok", f"{CANARIO} comentário", nome="ruim.txt")
        vazia = self._lista("# nada", nome="vazia.txt")
        casos = [
            ("id fora do formato", ["--sessoes", ruim, "--raiz", RAIZ]),
            ("mistura com caminho solto", ["--sessoes", boa, str(self.perfil)]),
            ("lista sem id", ["--sessoes", vazia, "--raiz", RAIZ]),
            ("lista ausente", ["--sessoes", self.pasta / "nao-existe.txt", "--raiz", RAIZ]),
            ("raiz sem sessoes", ["--raiz", RAIZ, str(self.perfil)]),
            ("sem argumentos", []),
        ]
        for nome, args in casos:
            with self.subTest(nome):
                proc = self._cli(*args)
                self.assertEqual(proc.returncode, 2, proc.stderr)
                self.assertEqual(proc.stdout, "")
                self.assertNotIn(CANARIO, proc.stderr)
        self.assertIn("linha 2", self._cli("--sessoes", ruim, "--raiz", RAIZ).stderr)


if __name__ == "__main__":
    unittest.main()
