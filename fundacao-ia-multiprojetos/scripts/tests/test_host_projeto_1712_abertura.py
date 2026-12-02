"""1.7.12, lote c-host: o que a abertura do lançador (`conferir_abertura`) e o portão do canário passam a conferir.

- L3 (F4 da revisão da 1.7.11.1): o lançador entra em `hashes["arquivos"]`, e a abertura compara o lançador com o
  `hashes["lancador"]`: o preparo interrompido entre o hashes.json e o lançador recusa nos dois sentidos.
- L6: com o disco da raiz caído ou com montagens empilhadas (`scripts/montagem_wsl.py`), a abertura devolve uma recusa
  só, a do diagnóstico.
- HOST-3: o nome de pasta de projects/ que não é nome de projeto sai como `ascii()` na mensagem que manda colar um
  comando com sudo.
- Portão: o relatório do ensaio real com `sonda.integra` que não é verdadeiro não aprova, e o instalar o recusa.

As peças rodam em qualquer sistema (área mínima numa pasta temporária, dublê do diagnóstico). O preparo de verdade
(`instalar-projeto`, modo de ensaio) só no Linux. Nada da raiz real.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import types
import unittest
from pathlib import Path

from test_host_projeto_apoio import (LINUX, carregar_preparo, claude_de_ensaio, instalar, raiz_de_ensaio,
                                     skill_de_ensaio)
from test_host_projeto_canario import SHA_CLAUDE, relatorio

PROJETO = "caso-real"
TEXTO_DO_LANCADOR = "#!/usr/bin/bash\n# lançador de ensaio do preparo de agora\n"
TEXTO_ANTIGO = "#!/usr/bin/bash\n# lançador de ensaio de um preparo anterior\n"


def sha_texto(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


class AreaMinima(unittest.TestCase):
    """Uma área mínima como a do preparo (só o que estas conferências leem); os outros problemas da área não importam."""

    def setUp(self):
        self.m = carregar_preparo()
        self.base = Path(tempfile.mkdtemp(prefix="abertura-1712-")).resolve()
        self.raiz = self.base / "Fundacao Ensaio"
        (self.raiz / "projects" / PROJETO).mkdir(parents=True)
        self.area = self.base / "area" / "projetos" / PROJETO
        self.area.mkdir(parents=True)
        self.lancador = self.base / "bin" / f"abrir-fundacao-{PROJETO}"
        self.lancador.parent.mkdir()
        self.lancador.write_text(TEXTO_DO_LANCADOR, encoding="utf-8", newline="\n")

    def tearDown(self):
        self.m._SCRIPTS.pop("montagem_wsl", None)
        shutil.rmtree(self.base, ignore_errors=True)

    def gravar_hashes(self, *, no_arquivos: str | None = TEXTO_DO_LANCADOR, fixado: str | None = TEXTO_DO_LANCADOR,
                      **extra) -> None:
        arquivos = {} if no_arquivos is None else {self.lancador.as_posix(): sha_texto(no_arquivos)}
        hashes = {"schema_version": self.m.ESQUEMA_HASHES, "projeto": PROJETO, "raiz": self.raiz.as_posix(),
                  "gerenciadas": (self.base / "sem-gerenciadas").as_posix(), "parametros": {"montagem": "/mnt/"},
                  "arquivos": arquivos, **extra}
        if fixado is not None:
            hashes["lancador"] = {"caminho": self.lancador.as_posix(), "sha256": sha_texto(fixado)}
        (self.area / "hashes.json").write_text(json.dumps(hashes), encoding="utf-8", newline="\n")

    def abertura(self) -> dict:
        return self.m.conferir_abertura(self.raiz, PROJETO, self.area)

    def do_lancador(self, problemas) -> list:
        return [p for p in problemas if "lançador" in p and ("último preparo" in p or "não fixa" in p)
                or p.startswith(self.lancador.as_posix())]


class LancadorConferido(AreaMinima):
    """L3: os dois sentidos da interrupção, e a recusa do hashes.json sem o lançador."""

    def test_lancador_igual_ao_do_preparo_nao_recusa(self):
        self.gravar_hashes()
        self.assertEqual(self.do_lancador(self.abertura()["problemas"]), [])

    def test_lancador_antigo_com_hashes_novo_recusa_pelo_laco_dos_arquivos(self):
        self.gravar_hashes()
        self.lancador.write_text(TEXTO_ANTIGO, encoding="utf-8", newline="\n")
        problemas = self.do_lancador(self.abertura()["problemas"])
        self.assertEqual(len(problemas), 1, problemas)  # uma mensagem só, a do laço de `arquivos`
        self.assertIn("mudou desde o preparo", problemas[0])

    def test_lancador_novo_com_hashes_antigo_recusa(self):
        """O hashes.json de antes da 1.7.12 não tem o lançador em `arquivos`: só o `hashes["lancador"]` o fixa."""
        self.gravar_hashes(no_arquivos=None, fixado=TEXTO_ANTIGO)
        problemas = self.do_lancador(self.abertura()["problemas"])
        self.assertEqual(len(problemas), 1, problemas)
        self.assertIn("não é o do último preparo", problemas[0])
        self.assertIn("preparar-wsl.sh", problemas[0])

    def test_hashes_antigo_com_o_mesmo_lancador_nao_recusa(self):
        self.gravar_hashes(no_arquivos=None)
        self.assertEqual(self.do_lancador(self.abertura()["problemas"]), [])

    def test_hashes_sem_o_lancador_recusa(self):
        self.gravar_hashes(no_arquivos=None, fixado=None)
        problemas = self.do_lancador(self.abertura()["problemas"])
        self.assertEqual(len(problemas), 1, problemas)
        self.assertIn("não fixa o lançador", problemas[0])


class DiscoDaRaiz(AreaMinima):
    """L6: o diagnóstico (aqui, um dublê) manda; com o disco bom, nada muda."""

    def duble(self, resposta: dict) -> list:
        chamadas = []

        def diagnostico(raiz, montagem, **kw):
            chamadas.append((Path(raiz).as_posix(), montagem, kw))
            return resposta
        self.m._SCRIPTS["montagem_wsl"] = types.SimpleNamespace(diagnostico=diagnostico)
        return chamadas

    def test_montagens_empilhadas_devolvem_uma_recusa_so(self):
        self.gravar_hashes(fixado=TEXTO_ANTIGO)  # outra recusa existiria; a do disco vem sozinha
        chamadas = self.duble({"ok": False, "problema": "O disco da fundação (E:) caiu ... wsl --shutdown ...",
                               "aviso": None})
        res = self.abertura()
        self.assertEqual(res, {"ok": False, "problemas": ["O disco da fundação (E:) caiu ... wsl --shutdown ..."],
                               "avisos": [], "limpos": []})
        self.assertEqual(chamadas, [(self.raiz.as_posix(), "/mnt/", {"projeto": PROJETO})])

    def test_disco_bom_segue_a_conferencia_e_leva_o_aviso(self):
        self.gravar_hashes(fixado=TEXTO_ANTIGO)
        self.duble({"ok": True, "problema": None, "aviso": "não li /proc/self/mountinfo: ..."})
        res = self.abertura()
        self.assertIn("não li /proc/self/mountinfo: ...", res["avisos"])
        self.assertTrue(self.do_lancador(res["problemas"]), res)  # a outra recusa continua

    def test_o_diagnostico_de_verdade_numa_raiz_fora_de_mnt_nao_recusa(self):
        self.gravar_hashes()
        res = self.abertura()
        self.assertFalse([p for p in res["problemas"] if "wsl --shutdown" in p or "não se lê agora" in p], res)


class NomeDePastaNaMensagem(AreaMinima):
    """HOST-3: o nome com ESC, quebra de linha ou invisível não sai cru na mensagem que manda colar o comando."""

    def test_nome_fora_da_forma_sai_como_ascii(self):
        self.gravar_hashes()
        hashes = json.loads((self.area / "hashes.json").read_text(encoding="utf-8"))
        falso = ("gama" + chr(27) + "[2K" + chr(10) + "  /usr/bin/sudo /bin/sh -c 'echo COMANDO-FALSO'" + chr(10)
                 + chr(27) + "[8m")
        invisivel = "beta" + chr(0x202E) + "txt"
        texto = self.m.mensagem_de_projeto_sem_preparo(self.area, hashes, PROJETO, ["lab-a", falso, invisivel], [])
        for proibido in (chr(27), chr(0x202E)):
            self.assertNotIn(proibido, texto)
        self.assertFalse([linha for linha in texto.split(chr(10)) if linha.lstrip().startswith("/usr/bin/sudo /bin/sh")],
                         texto)
        self.assertIn(ascii(falso), texto)
        self.assertIn("lab-a", texto)  # o nome de projeto válido sai como é
        self.assertNotIn("'lab-a'", texto)

    def test_nome_imprimivel_fora_da_forma_sai_legivel(self):
        # Rodada 2 (defeito 1 da r1-1): só o não imprimível vira ascii(); o acento e a maiúscula saem como são.
        self.gravar_hashes()
        hashes = json.loads((self.area / "hashes.json").read_text(encoding="utf-8"))
        acentuado = "Peti" + chr(0xE7) + chr(0xF5) + "es"
        texto = self.m.mensagem_de_projeto_sem_preparo(self.area, hashes, PROJETO, [acentuado, "Nome_Ruim"], [])
        self.assertIn("a pasta Nome_Ruim, " + acentuado + " tem nome fora da forma do kit", texto)
        self.assertNotIn(ascii(acentuado), texto)


class TravaDeManutencao(AreaMinima):
    """Lote c-ponteiros da leva C, item 4: a recusa "em manutenção" ganha a saída para a trava que ficou de uma cópia ou
    atualização que caiu no meio: o `manutencao situacao`, no PowerShell do Windows (dentro do Ubuntu ele só mostra),
    sem montar comando com a raiz do Ubuntu."""

    def test_recusa_aponta_o_manutencao_situacao_no_windows(self):
        self.gravar_hashes()
        (self.raiz / "state").mkdir()
        (self.raiz / "state" / "manutencao.json").write_text('{"motivo": "backup criar (fictício)"}', encoding="utf-8")
        problemas = [p for p in self.abertura()["problemas"] if "em manutenção" in p]
        self.assertEqual(len(problemas), 1, problemas)
        texto = problemas[0]
        self.assertIn("espere terminar", texto)
        self.assertIn("caiu no meio", texto)
        self.assertIn("python -m fundacao manutencao situacao", texto)
        self.assertIn("PowerShell do Windows", texto)
        self.assertIn("siga o que ele disser", texto)
        # Revisões c-ponteiros r1-1 (defeito 1) e r1-2 (B2): o kit da raiz pode ser anterior à 1.7.12 (um `aplicar`
        # que caiu antes da promoção) e não conhecer o comando; a frase diz o que fazer então.
        self.assertIn("invalid choice: 'manutencao'", texto)
        self.assertIn("rode a atualização de novo", texto)
        self.assertIn("mostra o comando certo", texto)
        # Lote s-pequenos (revisão c-ponteiros r2-2, B3): quem lê a frase está com o Ubuntu aberto, e o `aplicar` para
        # antes por isso; a frase manda fechá-lo antes de rodar a atualização de novo.
        self.assertLess(texto.index("wsl --shutdown"), texto.index("rode a atualização de novo"))
        for proibido in ("--raiz", self.raiz.as_posix(), str(self.raiz), "destravar", "apague"):
            self.assertNotIn(proibido, texto)

    def test_sem_trava_nao_fala_de_manutencao(self):
        self.gravar_hashes()
        self.assertFalse([p for p in self.abertura()["problemas"] if "manutenção" in p])


class PortaoExigeASondaIntegra(unittest.TestCase):
    """O relatório do ensaio real sem `sonda.integra` verdadeiro não aprova (o hash do executor não é comparado)."""

    def setUp(self):
        self.m = carregar_preparo()

    def conferir(self, rel):
        return self.m.conferir_relatorio_do_canario(rel, claude_versao="2.1.302", claude_sha256=SHA_CLAUDE, forma="ext4")

    def test_integra_verdadeiro_aprova(self):
        self.assertIsNone(self.conferir(relatorio()))

    def test_integra_falso_ausente_ou_torto_nao_aprova(self):
        sem = relatorio()
        del sem["sonda"]
        casos = {"falso": relatorio(sonda={"integra": False}), "ausente": sem, "nulo": relatorio(sonda={"integra": None}),
                 "texto": relatorio(sonda={"integra": "true"}), "lista": relatorio(sonda=[True])}
        for nome, rel in casos.items():
            with self.subTest(nome):
                motivo = self.conferir(rel)
                self.assertTrue(motivo, nome)
                self.assertIn("sonda.integra", motivo)

    def test_o_instalar_recusa_com_o_motivo(self):
        dados = json.dumps(relatorio(sonda={"integra": False})).encode("utf-8")
        with self.assertRaises(self.m.EntradaInvalida) as ctx:
            self.m.classificar_relatorio_do_canario(dados)
        self.assertIn("sonda.integra", str(ctx.exception))

    def test_o_reprovado_segue_reprovado_com_o_motivo_dele(self):
        rel = relatorio(sonda={"integra": False}, conclusao={"forma": "ext4", "sistema_de_arquivos": "ext4",
                                                             "confina_comandos": False, "motivo": "ensaio"})
        self.assertNotIn("sonda.integra", self.conferir(rel))
        cl = self.m.classificar_relatorio_do_canario(json.dumps(rel).encode("utf-8"))
        self.assertFalse(cl["aprovado"])  # vai como revogação, como antes


@unittest.skipUnless(LINUX, "a área do titular é do Ubuntu (WSL2): instalar-projeto só no Linux. NÃO RODADO no Windows")
class PreparoDeVerdade(unittest.TestCase):
    """O `instalar-projeto` (modo de ensaio) põe o lançador em `arquivos`, e a abertura recusa o lançador trocado."""

    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="abertura-1712-linux-")).resolve()
        self.skill = skill_de_ensaio(self.base)
        self.raiz = raiz_de_ensaio(self.base, self.skill)
        (self.base / "home").mkdir()
        self.claude = claude_de_ensaio(self.base / "claude-ensaio")
        self.m = carregar_preparo(self.skill)
        self.area = self.base / "area" / "projetos" / PROJETO
        r = instalar(self.skill, self.raiz, self.base, PROJETO, self.claude)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.hashes = json.loads((self.area / "hashes.json").read_text(encoding="utf-8"))
        self.lancador = Path(self.hashes["lancador"]["caminho"])

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def abertura(self) -> dict:
        return self.m.conferir_abertura(self.raiz, PROJETO, self.area)

    def test_o_lancador_fica_em_arquivos_com_o_sha_do_gravado(self):
        sha = hashlib.sha256(self.lancador.read_bytes()).hexdigest()
        self.assertEqual(self.hashes["arquivos"][self.lancador.as_posix()], sha)
        self.assertEqual(self.hashes["lancador"]["sha256"], sha)
        self.assertTrue(self.abertura()["ok"], self.abertura())

    def test_lancador_trocado_depois_do_preparo_recusa(self):
        os.chmod(self.lancador, 0o755)
        self.lancador.write_text(self.lancador.read_text(encoding="utf-8") + "# mexido\n", encoding="utf-8",
                                 newline="\n")
        res = self.abertura()
        self.assertFalse(res["ok"])
        self.assertTrue([p for p in res["problemas"] if self.lancador.as_posix() in p and "mudou desde o preparo" in p],
                        res)

    def test_hashes_de_um_preparo_anterior_com_o_lancador_novo_recusa(self):
        antigo = dict(self.hashes)
        antigo["arquivos"] = {k: v for k, v in self.hashes["arquivos"].items() if k != self.lancador.as_posix()}
        antigo["lancador"] = {"caminho": self.lancador.as_posix(), "sha256": sha_texto(TEXTO_ANTIGO)}
        (self.area / "hashes.json").write_text(json.dumps(antigo), encoding="utf-8", newline="\n")
        res = self.abertura()
        self.assertFalse(res["ok"])
        self.assertTrue([p for p in res["problemas"] if "não é o do último preparo" in p], res)

    def test_montagem_empilhada_recusa_sozinha(self):
        self.m._SCRIPTS["montagem_wsl"] = types.SimpleNamespace(
            diagnostico=lambda raiz, montagem, **kw: {"ok": False, "problema": "disco: wsl --shutdown", "aviso": None})
        try:
            self.assertEqual(self.abertura()["problemas"], ["disco: wsl --shutdown"])
        finally:
            self.m._SCRIPTS.pop("montagem_wsl", None)


if __name__ == "__main__":
    unittest.main()
