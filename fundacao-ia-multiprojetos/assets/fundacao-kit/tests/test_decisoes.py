"""Decisões do titular assinadas, no kit (barreira da DECISAO-003 da fundação de referência).

Chave e âncora de ENSAIO geradas no teste, nunca as do titular. Recusas: sem assinatura, outra chave,
conteúdo alterado, outro namespace, assinante que não é o dono da chave, entrega alterada, decisão fora de
`decisoes/` ou de outro projeto e arquivo fora da forma canônica. Formato igual ao das decisões já
registradas pela ferramenta da fundação (`ferramentas/decisao_assinada.py`), para que continuem válidas.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import helpers  # noqa: F401  (põe o kit no sys.path)
from apoio_decisoes import Chaves, keygen

from fundacao.core import decisoes
from fundacao.core.contracts import FundacaoError


class TestNucleoDecisoes(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="decisoes-"))
        self.chaves = Chaves(self.tmp)
        self.pasta = self.tmp / "projects" / "proj-ensaio"
        (self.pasta / "outputs").mkdir(parents=True)
        (self.pasta / "decisoes").mkdir()
        self.entrega = self.pasta / "outputs" / "entrega-v1.md"
        self.entrega.write_text("Entrega de ensaio, versão 1.\n", encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def decisao(self, *, assinante="titular-ensaio", nome="dec-1", tipo="aceite", projeto="proj-ensaio"):
        d = decisoes.montar_decisao(projeto=projeto, tarefa="task_ensaio", entrega_rel="outputs/entrega-v1.md",
                                    entrega_sha256=decisoes.sha256_arquivo(self.entrega), tipo=tipo,
                                    motivo="Aceito a versão 1.", assinante=assinante, decisao_id=nome,
                                    agora="2026-10-21T01:00:00-0300")
        arq = self.pasta / "decisoes" / f"{nome}.json"
        arq.write_bytes(decisoes.canonico(d))
        return arq

    def verificar(self, arq):
        return decisoes.verificar_decisao(arq, self.pasta, self.chaves.ancora)

    def recusa(self, arq) -> str:
        r = self.verificar(arq)
        self.assertFalse(r["valida"], r)
        return r["motivo"]

    def test_assinatura_do_titular_e_aceita(self):
        arq = self.decisao()
        self.chaves.assinar(arq)
        r = self.verificar(arq)
        self.assertTrue(r["valida"], r)
        self.assertEqual(r["forca"], "assinatura")
        self.assertEqual(r["assinatura"]["impressao_digital"],
                         decisoes.ler_ancora(self.chaves.ancora)[0]["impressao_digital"])
        self.assertEqual((r["tipo"], r["task_id"], r["decisao_id"]), ("aceite", "task_ensaio", "dec-1"))

    def test_sem_assinatura_e_recusada(self):
        self.assertEqual(self.recusa(self.decisao()), "assinatura ausente")

    def test_assinada_por_outra_chave_e_recusada(self):
        arq = self.decisao()
        self.chaves.assinar(arq, chave="intruso")
        self.assertIn("chave que não está na âncora", self.recusa(arq))

    def test_conteudo_alterado_depois_de_assinar_e_recusado(self):
        arq = self.decisao(tipo="correcao")
        self.chaves.assinar(arq)
        d = json.loads(arq.read_text(encoding="utf-8"))
        d["tipo"] = "aceite"
        arq.write_bytes(decisoes.canonico(d))
        self.assertIn("não confere com o conteúdo", self.recusa(arq))

    def test_outro_namespace_e_recusado(self):
        arq = self.decisao()
        self.chaves.assinar(arq, namespace="outro-uso")
        self.assertIn("outro namespace", self.recusa(arq))

    def test_assinante_que_nao_e_o_dono_da_chave_e_recusado(self):
        arq = self.decisao(assinante="outra-pessoa")
        self.chaves.assinar(arq)
        self.assertIn("não é o dono da chave", self.recusa(arq))

    def test_linha_de_principal_com_curinga_nao_vale_como_o_titular(self):
        """1.7.12, HOST-1: uma linha `* <outra chave>` plantada na âncora fazia o kit (fnmatch) e o OpenSSH aceitarem a
        assinatura dessa chave como do titular. O kit compara o principal por igualdade: recusa, e a linha legítima
        continua valendo. (A linha entre aspas o kit já recusava; fica como contraprova.)"""
        intruso = (self.chaves.pasta / "intruso.pub").read_text(encoding="ascii").strip()
        legitima = self.chaves.ancora.read_text(encoding="ascii")
        for n, principal in enumerate(("*", "titular-ensai?", '"titular-ensaio"')):
            with self.subTest(principal=principal):
                self.chaves.ancora.write_text(
                    legitima + f'{principal} namespaces="{decisoes.NAMESPACE}" {intruso}\n', encoding="ascii")
                arq = self.decisao(nome=f"dec-curinga-{n}")
                self.chaves.assinar(arq, chave="intruso")
                self.assertIn("não é o dono da chave", self.recusa(arq))
                boa = self.decisao(nome=f"dec-legitima-{n}")
                self.chaves.assinar(boa)
                self.assertTrue(self.verificar(boa)["valida"])

    def test_assinante_igual_ao_padrao_da_linha_plantada_e_recusado(self):
        """1.7.12, HOST-1, revisão c-ancora r1-2, defeito 1: com `* <outra chave>` na âncora, a decisão com
        `"assinante": "*"` (ou `titular-ensai?`) assinada pela outra chave passava: `"*" == "*"` no kit, e o
        `ssh-keygen -Y verify -I "*"` casa o padrão. O assinante precisa ser um nome sem curinga."""
        intruso = (self.chaves.pasta / "intruso.pub").read_text(encoding="ascii").strip()
        legitima = self.chaves.ancora.read_text(encoding="ascii")
        for n, principal in enumerate(("*", "titular-ensai?", "!x,*")):
            with self.subTest(principal=principal):
                self.chaves.ancora.write_text(
                    legitima + f'{principal} namespaces="{decisoes.NAMESPACE}" {intruso}\n', encoding="ascii")
                arq = self.decisao(nome=f"dec-padrao-{n}", assinante=principal)
                self.chaves.assinar(arq, chave="intruso")
                self.assertIn("não é o dono da chave", self.recusa(arq))
                boa = self.decisao(nome=f"dec-legitima-padrao-{n}")
                self.chaves.assinar(boa)
                self.assertTrue(self.verificar(boa)["valida"])

    def plantadas(self, ns: str) -> dict:
        """As âncoras da reprodução do R2-ANCORA-1 (seguranca/r2/fatia-ancora.md, casos A, B e E): a linha plantada
        traz a chave do titular separada por NBSP (U+00A0), onde o preparo antigo a lia, e a do intruso onde o OpenSSH a
        lê; o RS (U+001E) e o VT (U+000B) a quebravam em duas para o `splitlines()` do kit antigo."""
        nbsp, rs, vt, quem = chr(0xA0), chr(0x1E), chr(0x0B), "titular-ensaio"
        tit, atk = ((self.chaves.pasta / f"{n}.pub").read_text(encoding="ascii").split()[1] for n in (quem, "intruso"))
        legitima = f"{quem} {ns} " + (self.chaves.pasta / f"{quem}.pub").read_text(encoding="ascii").strip()
        a = f"{quem}{nbsp}ssh-ed25519{nbsp}{tit}{nbsp},{quem} {ns} ssh-ed25519 {atk} {rs}{quem} ssh-ed25519 {atk}"
        e = f"revisor{vt},{quem} {ns} ssh-ed25519 {atk}"
        return {"A": ([legitima, a], "linha 2", "U+00A0"), "B": ([a], "linha 1", "U+00A0"),
                "E": ([legitima, e], "linha 2", "U+000B"), "legitima": ([legitima], None, None)}

    def test_linha_plantada_com_separador_escondido_recusa_toda_assinatura(self):
        """1.7.12, R2-ANCORA-1: com a linha plantada dos casos A, B e E, o kit e o OpenSSH aceitavam a assinatura do
        intruso como do titular. Agora a âncora com uma linha fora da gramática (só 0x20-0x7E, campos só por espaço)
        não valida assinatura nenhuma, nem a do titular (falha fechada), com LF ou CRLF, e o motivo diz a linha e o
        caractere."""
        for caso, (linhas, linha, caractere) in self.plantadas(f'namespaces="{decisoes.NAMESPACE}"').items():
            if linha is None:
                continue
            for fim in ("\n", "\r\n"):
                with self.subTest(caso=caso, fim=repr(fim)):
                    self.chaves.ancora.write_bytes((fim.join(linhas) + fim).encode("utf-8"))
                    for chave in ("intruso", "titular-ensaio"):
                        arq = self.decisao(nome=f"dec-{caso}-{len(fim)}-{chave}")
                        self.chaves.assinar(arq, chave=chave)
                        motivo = self.recusa(arq)
                        self.assertIn(f"{linha} da âncora", motivo)
                        self.assertIn(caractere, motivo)

    def test_ancora_legitima_com_lf_crlf_e_comentario_continua_valendo(self):
        """1.7.12, R2-ANCORA-1, contraprova: a âncora de hoje (o nome e a chave, com ou sem o comentário da chave), com
        LF ou CRLF e com uma linha de comentário com acento, continua valendo para o titular."""
        pub = (self.chaves.pasta / "titular-ensaio.pub").read_text(encoding="ascii").split()
        ns = f'namespaces="{decisoes.NAMESPACE}"'
        com, sem = f"titular-ensaio {ns} {' '.join(pub)}", f"titular-ensaio {ns} {' '.join(pub[:2])}"
        for n, conteudo in enumerate((com + "\n", com + "\r\n", sem + "\r\n", "# âncora de ensaio\r\n" + sem)):
            with self.subTest(conteudo=conteudo[:16]):
                self.chaves.ancora.write_bytes(conteudo.encode("utf-8"))
                arq = self.decisao(nome=f"dec-legitima-forma-{n}")
                self.chaves.assinar(arq)
                r = self.verificar(arq)
                self.assertTrue(r["valida"], r)
                self.assertEqual([li["principais"] for li in decisoes.ler_ancora(self.chaves.ancora)],
                                 [["titular-ensaio"]])

    def test_linhas_da_ancora_so_por_quebra_de_linha_e_fora_da_forma_com_motivo(self):
        """1.7.12, R2-ANCORA-1: as linhas se separam só por \\n, como no OpenSSH (um RS num comentário criava, só para o
        kit, uma linha com outra chave); linha fora da forma vem sem chave e com o motivo, e as outras seguem lidas."""
        legitima = self.chaves.ancora.read_text(encoding="ascii").strip()
        atk = (self.chaves.pasta / "intruso.pub").read_text(encoding="ascii").strip()
        self.chaves.ancora.write_bytes(f"{legitima}\n# nota{chr(0x1E)}titular-ensaio {atk}\n".encode("utf-8"))
        self.assertEqual([li["principais"] for li in decisoes.ler_ancora(self.chaves.ancora)], [["titular-ensaio"]])
        casos = [(f"titular-ensaio{chr(9)}{atk}", "U+0009 na coluna 15"),
                 (f"titular-ensaio {atk}{chr(13)}x", "U+000D"),
                 (f"{chr(0xFEFF)}titular-ensaio {atk}", "U+FEFF na coluna 1"),
                 # Revisão s-ancora r1-1, defeito 1 (contraprova do kit): escondido antes do '#' não faz comentário.
                 (f"{chr(0xAD)}#,titular-ensaio {atk}", "U+00AD na coluna 1"),
                 (f"{chr(0xFEFF)}#,titular-ensaio {atk}", "U+FEFF na coluna 1"),
                 (f"titular-ensaio permit-pty {atk}", "fora da forma"),
                 (f'titular-ensaio namespaces="a{chr(92)}" {atk} "', "fora da forma"),
                 ("titular-ensaio ssh-ed25519", "fora da forma")]
        for bruta, motivo in casos:
            with self.subTest(motivo=motivo, inicio=ascii(bruta[:20])):
                self.chaves.ancora.write_bytes(f"# x\n{bruta}\n{legitima}\n".encode("utf-8"))
                lidas = decisoes.ler_ancora(self.chaves.ancora)
                self.assertEqual(len(lidas), 2, lidas)
                self.assertIn("linha 2 da âncora", lidas[0].get("invalida", ""))
                self.assertIn(motivo, lidas[0]["invalida"])
                self.assertEqual((lidas[0]["impressao_digital"], lidas[0]["principais"]), (None, []))
                self.assertNotIn("invalida", lidas[1])

    def test_ficha_de_aberturas_tambem_recusa_a_ancora_com_linha_plantada(self):
        """1.7.12, R2-ANCORA-1: a ficha de aberturas assinada pelo intruso também conferia (aberturas.conferir_assinatura,
        casos A e E da reprodução). Agora nenhuma confere com a linha plantada; só a legítima, a do titular, confere."""
        from fundacao.core import aberturas
        bruto = b'{"ficha": "ensaio"}\n'
        arq = self.tmp / "ficha.json"
        arq.write_bytes(bruto)
        with mock.patch.object(decisoes, "ancora_padrao", return_value=None):  # nunca a âncora real desta máquina
            for caso, (linhas, linha, _c) in self.plantadas(f'namespaces="{decisoes.NAMESPACE},{aberturas.NAMESPACE}"'
                                                             ).items():
                self.chaves.ancora.write_bytes(("\n".join(linhas) + "\n").encode("utf-8"))
                for chave in ("intruso", "titular-ensaio"):
                    with self.subTest(caso=caso, chave=chave):
                        sig = self.chaves.assinar(arq, chave=chave, namespace=aberturas.NAMESPACE).read_bytes()
                        r = aberturas.conferir_assinatura(bruto, sig, self.chaves.ancora)
                        self.assertEqual(r["ok"], linha is None and chave == "titular-ensaio", r)

    def test_entrega_alterada_depois_da_decisao_e_recusada(self):
        arq = self.decisao()
        self.chaves.assinar(arq)
        self.entrega.write_text("Entrega trocada depois da decisão.\n", encoding="utf-8")
        self.assertEqual(self.recusa(arq), "entrega ausente ou alterada depois da decisão")

    def test_decisao_fora_de_decisoes_e_recusada(self):
        arq = self.decisao()
        self.chaves.assinar(arq)
        fora = self.pasta / "outputs" / "dec-1.json"
        shutil.copy(arq, fora)
        shutil.copy(str(arq) + ".sig", str(fora) + ".sig")
        self.assertEqual(self.recusa(fora), "decisão fora de decisoes/ do projeto")

    def test_decisao_de_outro_projeto_e_recusada(self):
        arq = self.decisao(projeto="outro-projeto")
        self.chaves.assinar(arq)
        self.assertEqual(self.recusa(arq), "decisão de outro projeto")

    def test_arquivo_fora_da_forma_canonica_e_recusado(self):
        arq = self.decisao()
        d = json.loads(arq.read_text(encoding="utf-8"))
        arq.write_text(json.dumps(d), encoding="utf-8")  # JSON compacto, assinado do jeito que está
        self.chaves.assinar(arq)
        self.assertEqual(self.recusa(arq), "decisão fora da forma canônica")

    def test_campo_que_nao_e_texto_fica_fora_do_esquema(self):
        # Assinada como está, mas `task_id`/`assinante` que não são texto chegariam à trilha e ao ssh-keygen.
        for campo, valor in (("task_id", ["task_ensaio"]), ("assinante", 7), ("decisao_id", None)):
            with self.subTest(campo=campo):
                arq = self.decisao()
                d = json.loads(arq.read_text(encoding="utf-8"))
                d[campo] = valor
                arq.write_bytes(decisoes.canonico(d))
                self.chaves.assinar(arq)
                self.assertEqual(self.recusa(arq), "decisão fora do esquema")

    def test_assinatura_e_conferida_sobre_os_bytes_ja_lidos(self):
        # Revisão independente (TOCTOU): trocar a decisão entre a leitura e o ssh-keygen não muda o que é conferido;
        # o resultado descreve os bytes lidos, e as etapas seguintes (registrar, concluir) conferem de novo.
        arq = self.decisao(tipo="correcao")
        self.chaves.assinar(arq)
        lidos = arq.read_bytes()
        rodar = subprocess.run

        def trocar_e_rodar(*args, **kwargs):
            arq.write_bytes(lidos.replace(b'"correcao"', b'"aceite"'))  # no disco, já é outra decisão
            return rodar(*args, **kwargs)

        with mock.patch.object(decisoes.subprocess, "run", side_effect=trocar_e_rodar):
            r = self.verificar(arq)
        self.assertEqual((r["valida"], r["tipo"], r["sha256_decisao"]), (True, "correcao", decisoes.sha256_bytes(lidos)))

    def test_forma_canonica_igual_a_da_ferramenta_da_fundacao(self):
        d = decisoes.montar_decisao(projeto="p", tarefa="t", entrega_rel="outputs/x.md", entrega_sha256="ab",
                                    tipo="aceite", motivo=" aceito; P8 opção b ", assinante="titular-ensaio",
                                    decisao_id="dec-aceite-1", agora="2026-10-20T21:11:27-0300")
        esperado = "\n".join([
            "{",
            '  "assinante": "titular-ensaio",',
            '  "decisao_id": "dec-aceite-1",',
            '  "entrega": {',
            '    "caminho": "outputs/x.md",',
            '    "sha256": "ab"',
            "  },",
            '  "motivo": "aceito; P8 opção b",',
            '  "namespace": "fundacao-decisao",',
            '  "preparado_em": "2026-10-20T21:11:27-0300",',
            '  "project_id": "p",',
            '  "schema_version": "fundacao.decisao_assinada/1",',
            '  "task_id": "t",',
            '  "tipo": "aceite"',
            "}",
            ""])
        self.assertEqual(decisoes.canonico(d), esperado.encode("utf-8"))

    def test_tipo_invalido_motivo_vazio_e_identificador_com_caminho_sao_recusados(self):
        base = dict(projeto="p", tarefa="t", entrega_rel="outputs/x", entrega_sha256="0", assinante="a", agora="x")
        ruins = [("aprovado", "ok", "d"), ("aceite", "  ", "d")]
        ruins += [("aceite", "ok", ruim) for ruim in ("../x", "a/b", r"a\b", "", "dec 1")]
        for tipo, motivo, decisao_id in ruins:
            with self.subTest(tipo=tipo, motivo=motivo, decisao_id=decisao_id):
                with self.assertRaises(ValueError):  # a ferramenta da fundação espera ValueError
                    decisoes.montar_decisao(tipo=tipo, motivo=motivo, decisao_id=decisao_id, **base)
                with self.assertRaises(FundacaoError):  # a CLI do kit responde pelo contrato (código 2)
                    decisoes.montar_decisao(tipo=tipo, motivo=motivo, decisao_id=decisao_id, **base)

    def test_impressao_digital_igual_a_do_ssh_keygen(self):
        saida = subprocess.run([keygen(), "-lf", str(self.chaves.chave()) + ".pub"], check=True,
                               capture_output=True, text=True).stdout
        linha = decisoes.ler_ancora(self.chaves.ancora)[0]
        self.assertIn(linha["impressao_digital"], saida)
        self.assertEqual((linha["principais"], linha["namespaces"]), (["titular-ensaio"], [decisoes.NAMESPACE]))

    def test_ancora_gravavel_e_acusada(self):
        r = decisoes.conferir_ancora(self.chaves.ancora)
        self.assertTrue(r["existe"])
        self.assertFalse(r["protegida"])  # pasta temporária comum: a sondagem precisa acusar
        self.assertEqual([p.name for p in self.chaves.ancora.parent.iterdir()], ["allowed_signers"])  # sonda apagada

    def test_ssh_keygen_falso_no_path_nao_e_usado(self):
        # Um `ssh-keygen` posto antes no PATH que sempre responde 0 aprovaria qualquer assinatura: vale o do sistema.
        falso = self.tmp / "falso"
        falso.mkdir()
        if os.name == "nt":
            (falso / "ssh-keygen.bat").write_text("@exit /b 0\r\n", encoding="ascii")
        else:
            exe = falso / "ssh-keygen"
            exe.write_text("#!/bin/sh\nexit 0\n", encoding="ascii")
            exe.chmod(0o755)
        if not decisoes.ssh_keygen_do_sistema():
            self.skipTest("ssh-keygen do sistema ausente no caminho fixo; vale o do PATH")
        arq = self.decisao(tipo="correcao")
        self.chaves.assinar(arq)
        d = json.loads(arq.read_text(encoding="utf-8"))
        d["tipo"] = "aceite"
        arq.write_bytes(decisoes.canonico(d))
        with mock.patch.dict(os.environ, {"PATH": str(falso) + os.pathsep + os.environ.get("PATH", "")}):
            self.assertNotEqual(Path(decisoes.ssh_keygen()).parent, falso)
            self.assertIn("não confere com o conteúdo", self.recusa(arq))


class TestAvisoDaAncoraNoPreparo(helpers.FoundationTestCase):
    """1.7.12, HOST-1, revisões c-ancora r1-1 (defeito 1) e r1-2 (defeito 3): o aviso do `preparar_decisao` casava a
    identidade com a âncora por `fnmatch`; com a âncora só `* <chave>`, o aviso "não está na âncora" não saía, e a
    conferência recusava depois. Agora o aviso compara por igualdade, como a conferência."""

    def setUp(self):
        super().setUp()
        from fundacao.core.tasks import Coordinator
        self.base_chaves = self.root.parent / (self.root.name + "-chaves")
        self.addCleanup(shutil.rmtree, self.base_chaves, True)
        self.chaves = Chaves(self.base_chaves, principal="operador-lab")
        (self.root / "projects" / "juridico-lab" / "outputs" / "entrega.md").write_text("Entrega de ensaio.\n",
                                                                                        encoding="utf-8")
        self.tarefa = Coordinator(self.root, self.con, self.admin, "juridico-lab").create_task("entrega de ensaio")

    def avisos(self, ancora: Path, n: int) -> list:
        r = decisoes.preparar_decisao(self.root, self.con, self.admin, projeto="juridico-lab", tarefa=self.tarefa,
                                      entrega="outputs/entrega.md", tipo="aceite", motivo="Aceito a entrega de ensaio.",
                                      decisao_id=f"dec-aviso-{n}", ancora=str(ancora))
        return r.get("avisos", [])

    def test_ancora_so_com_curinga_da_o_aviso(self):
        publica = (self.chaves.pasta / "titular-ensaio.pub").read_text(encoding="ascii").strip()
        ancora = self.base_chaves / "ancora-curinga"
        ancora.write_text(f'* namespaces="{decisoes.NAMESPACE}" {publica}\n', encoding="ascii")
        self.assertTrue(any("não está na âncora" in a for a in self.avisos(ancora, 1)))
        self.assertFalse(any("não está na âncora" in a for a in self.avisos(self.chaves.ancora, 2)))  # contraprova

    def test_ancora_com_linha_fora_da_forma_da_o_aviso(self):
        """1.7.12, R2-ANCORA-1: com uma linha fora da gramática, nenhuma assinatura confere; o aviso diz isso já no
        preparo, mesmo com a identidade numa linha legítima."""
        legitima = self.chaves.ancora.read_text(encoding="ascii").strip()
        ancora = self.base_chaves / "ancora-plantada"
        ancora.write_bytes(f"{legitima}\nrevisor{chr(0x0B)},operador-lab {legitima.split(' ', 1)[1]}\n".encode("utf-8"))
        avisos = self.avisos(ancora, 3)
        self.assertTrue(any("linha 2 da âncora" in a and "U+000B" in a for a in avisos), avisos)
        self.assertFalse(self.avisos(self.chaves.ancora, 4))  # contraprova: a âncora legítima não dá aviso


@unittest.skipUnless(os.name == "nt", "dono, direitos e ligações do Windows")
class TestSondagemDaAncora(unittest.TestCase):
    """Achado da sessão do preparo do host (2026-10-21): conferir só o arquivo e a pasta dele não basta. Quem apaga ou
    renomeia uma pasta acima (DELETE nela ou DELETE_CHILD na de cima), muda as permissões dela (WRITE_DAC, WRITE_OWNER)
    ou a troca por ligação põe outra âncora no mesmo caminho, e a sondagem diria "protegida". Os direitos vêm de um
    dublê (dar a uma pasta direitos que esta conta não tem exige administrador); a ligação é real (junção)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="decisoes-sonda-"))
        self.ancora = self.tmp / "FundacaoIA" / "confianca" / "allowed_signers"
        self.ancora.parent.mkdir(parents=True)
        self.ancora.write_text('titular namespaces="fundacao-decisao" ssh-ed25519 AAAA ensaio\n', encoding="ascii")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def sondar(self, concedidos: dict, ancora=None) -> dict:
        def direitos(caminho, pedidos):
            dados = concedidos.get(Path(caminho), set())
            return {nome: nome in dados for nome, _acesso in pedidos}
        with mock.patch.object(decisoes, "_sondas_de_escrita", return_value=(False, False)), \
                mock.patch.object(decisoes, "_direitos_windows", side_effect=direitos), \
                mock.patch.object(decisoes, "_dono_windows", return_value="Administradores"):
            return decisoes.conferir_ancora(ancora or self.ancora)

    def test_sem_direito_algum_no_caminho_a_ancora_e_protegida(self):
        r = self.sondar({})
        self.assertTrue(r["protegida"], r["motivo"])
        self.assertEqual([c["caminho"] for c in r["cadeia"]], [str(p) for p in (self.ancora, *self.ancora.parents)])

    def test_pasta_acima_que_deixa_renomear_a_pasta_da_ancora_e_acusada(self):
        base = self.ancora.parent.parent  # FundacaoIA: DELETE_CHILD nela renomeia confianca
        r = self.sondar({base: {"DELETE_CHILD"}})
        self.assertFalse(r["protegida"])
        self.assertIn("DELETE_CHILD em " + str(base), r["motivo"])

    def test_qualquer_pasta_acima_que_esta_conta_apaga_ou_muda_permissoes_e_acusada(self):
        for pasta in self.ancora.parents:
            for direito in ("WRITE_DAC", "WRITE_OWNER", "DELETE", "DELETE_CHILD"):
                with self.subTest(pasta=str(pasta), direito=direito):
                    self.assertFalse(self.sondar({pasta: {direito}})["protegida"])

    def test_pasta_da_ancora_que_pode_ser_renomeada_e_acusada(self):
        self.assertFalse(self.sondar({self.ancora.parent: {"DELETE"}})["protegida"])

    def test_ligacao_no_caminho_da_ancora_e_acusada(self):
        from apoio_auditoria import criar_ligacao_dir
        criar_ligacao_dir(self.tmp / "FundacaoIA-ligada", self.tmp / "FundacaoIA")
        r = self.sondar({}, ancora=self.tmp / "FundacaoIA-ligada" / "confianca" / "allowed_signers")
        self.assertFalse(r["protegida"])
        self.assertIn("ligação", r["motivo"])
        self.assertEqual([c["ligacao"] for c in r["cadeia"]][:3], [False, False, True])



if __name__ == "__main__":
    unittest.main()
