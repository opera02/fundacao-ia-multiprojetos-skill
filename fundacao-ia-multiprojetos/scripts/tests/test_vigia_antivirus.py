"""vigia_antivirus.py (1.7.12, item U6 do desenho DESENHO-COPIA-ATUALIZADOR-1.7.12): leitura e avaliação dos eventos
do antivírus do Windows contra as pastas vigiadas.

Nenhum teste lê os eventos reais deste PC: o `wevtutil` é substituído por um dublê que devolve XML fictício montado
aqui, com uma raiz de exemplo e `<usuario>`. Cobre as famílias de eventos (detecção, exclusão, permissão de ameaça,
tempo real, restauração), o filtro por pasta (sem confundir uma pasta com outra de nome mais longo), o filtro por
tempo, a restauração posterior que libera, o "não medido" (fora do Windows, sem wevtutil, erro, prazo, XML ilegível) e
a lista de argumentos sem shell."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock
from xml.sax.saxutils import escape

from apoio import SCRIPTS

RAIZ = "E:" + chr(92) + "Fundacao-Exemplo"
COPIAS = "D:" + chr(92) + "Copias-Exemplo"
B = chr(92)
DESDE = datetime(2026, 11, 10, 9, 0, tzinfo=timezone.utc)


def carregar():
    spec = importlib.util.spec_from_file_location("_vigia_antivirus_teste", SCRIPTS / "vigia_antivirus.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def evento(ident: int, hora: str, **dados) -> str:
    campos = "".join(f"<Data Name='{nome.replace('_', ' ')}'>{escape(valor)}</Data>" for nome, valor in dados.items())
    return ("<Event xmlns='http://schemas.microsoft.com/win/2004/08/events/event'><System>"
            "<Provider Name='Microsoft-Windows-Windows Defender'/>"
            f"<EventID>{ident}</EventID><TimeCreated SystemTime='{hora}'/></System>"
            f"<EventData>{campos}</EventData></Event>")


def chave_exclusao(pasta: str, tipo: str = "Paths") -> str:
    return B.join(["HKLM", "SOFTWARE", "Microsoft", "Windows Defender", "Exclusions", tipo, pasta]) + " = 0x0"


def chave_permissao(ident: str, valor: str = "0x6") -> str:
    return B.join(["HKLM", "SOFTWARE", "Microsoft", "Windows Defender", "Threats", "ThreatIDDefaultAction",
                   ident]) + " = " + valor


class TestAvaliacao(unittest.TestCase):
    def setUp(self):
        self.mod = carregar()

    def avaliar(self, *xml) -> dict:
        return self.mod.avaliar(self.mod.interpretar("".join(xml)), [RAIZ, COPIAS])

    def test_as_cinco_familias(self):
        dentro = RAIZ + B + "projects" + B + "p" + B + "data" + B + "xss.md"
        fora = "C:" + B + "Users" + B + "<usuario>" + B + "Downloads" + B + "outro.exe"
        marcada = RAIZ + B + "projects" + B + "eng" + B + "kit"
        res = self.avaliar(
            evento(1116, "2026-11-10T09:30:00.1234567Z", Path="file:_" + dentro, Threat_Name="HackTool:Ficticio"),
            evento(1117, "2026-11-10T09:31:00.0000000Z", Path="file:_" + fora, Threat_Name="Trojan:Ficticio"),
            evento(5007, "2026-11-10T09:32:00Z", Old_Value=chave_exclusao(marcada), New_Value=""),
            evento(5007, "2026-11-10T09:33:00Z", Old_Value=chave_exclusao("F:" + B + "outra"), New_Value=""),
            evento(5007, "2026-11-10T09:34:00Z", Old_Value="", New_Value=chave_exclusao(COPIAS)),
            evento(5007, "2026-11-10T09:35:00Z", Old_Value=chave_permissao("2147735505"), New_Value=""),
            evento(5007, "2026-11-10T09:36:00Z", Old_Value=B.join(["HKLM", "x", "DisableRealtimeMonitoring"]) + " = 0x0",
                   New_Value=B.join(["HKLM", "x", "DisableRealtimeMonitoring"]) + " = 0x1"),
            evento(5001, "2026-11-10T09:37:00Z"),
            evento(1009, "2026-11-10T09:38:00Z", Path="file:_" + fora))
        self.assertEqual([a["regra"] for a in res["para"]],
                         ["deteccao_na_pasta_vigiada", "exclusao_retirada", "permissao_de_ameaca_mudada"])
        self.assertEqual(res["para"][0]["caminhos"], [dentro])
        self.assertEqual(res["para"][0]["ameaca"], "HackTool:Ficticio")
        self.assertEqual(res["para"][0]["hora"], "2026-11-10T09:30:00.123456Z")
        self.assertEqual([a["regra"] for a in res["avisos"]],
                         ["deteccao_fora_das_pastas", "exclusao_retirada_fora", "exclusao_acrescentada",
                          "configuracao_mudada", "tempo_real_desligado", "restaurado_da_quarentena"])
        texto = json.dumps(res, ensure_ascii=False)
        self.assertNotIn("Downloads", texto)  # caminho que não é da fundação não vai para o registro
        self.assertIn("HackTool:Ficticio", self.mod.frase(res["para"][0]))
        self.assertIn("foi retirada", self.mod.frase(res["para"][1]))

    def test_exclusao_e_chave_de_fora_vao_sem_o_caminho(self):
        """Revisão da 1.7.12, rodada 1 (privacidade): a exclusão que não cobre pasta vigiada vai só com o tipo; a que
        cobre leva o caminho (é da fundação); a chave mudada vai só pelo nome final."""
        fora = "C:" + B + "Users" + B + "<usuario>" + B + "Jogos"
        res = self.avaliar(
            evento(5007, "2026-11-10T09:30:00Z", Old_Value=chave_exclusao(fora), New_Value=""),
            evento(5007, "2026-11-10T09:31:00Z", Old_Value="", New_Value=chave_exclusao(fora)),
            evento(5007, "2026-11-10T09:32:00Z", Old_Value="", New_Value=chave_exclusao(COPIAS)),
            evento(5007, "2026-11-10T09:33:00Z", Old_Value=chave_exclusao(fora, "Processes") + "1",
                   New_Value=chave_exclusao(fora, "Processes") + "1"),
            evento(5007, "2026-11-10T09:34:00Z",
                   Old_Value=B.join(["HKLM", "SOFTWARE", "Microsoft", "Windows Defender", "Real-Time Protection",
                                     "DisableRealtimeMonitoring"]) + " = 0x0",
                   New_Value=B.join(["HKLM", "SOFTWARE", "Microsoft", "Windows Defender", "Real-Time Protection",
                                     "DisableRealtimeMonitoring"]) + " = 0x1"))
        self.assertEqual(res["para"], [])
        regras = [(a["regra"], a.get("tipo"), a.get("exclusao"), a.get("chave")) for a in res["avisos"]]
        self.assertEqual(regras, [("exclusao_retirada_fora", "Paths", None, None),
                                  ("exclusao_acrescentada", "Paths", None, None),
                                  ("exclusao_acrescentada", "Paths", COPIAS, None),
                                  ("configuracao_mudada", None, None, "Exclusions" + B + "Processes"),
                                  ("configuracao_mudada", None, None, "DisableRealtimeMonitoring")])
        texto = json.dumps(res, ensure_ascii=False)
        self.assertNotIn("Jogos", texto)
        self.assertNotIn("<usuario>", texto)

    def test_filtro_por_pasta_sem_confundir_nomes_parecidos(self):
        vizinha = RAIZ + "2" + B + "x.md"
        res = self.avaliar(evento(1116, "2026-11-10T09:30:00Z", Path="file:_" + vizinha))
        self.assertEqual(res["para"], [])  # E:\Fundacao-Exemplo2 não fica dentro de E:\Fundacao-Exemplo
        for caminho in (RAIZ.upper() + B + "A.MD", B + B + "?" + B + RAIZ + B + "a.md",
                        "file:_" + RAIZ.replace(B, "/") + "/a.md"):
            with self.subTest(caminho=caminho):
                self.assertEqual(len(self.avaliar(evento(1116, "2026-11-10T09:30:00Z", Path=caminho))["para"]), 1)
        varios = ("file:_C:" + B + "fora.exe; containerfile:_" + COPIAS + B + "a.zip; file:_" + COPIAS + B
                  + "a.zip->dentro.exe")
        res = self.avaliar(evento(1117, "2026-11-10T09:30:00Z", Path=varios))
        self.assertEqual(res["para"][0]["caminhos"], [COPIAS + B + "a.zip", COPIAS + B + "a.zip"])
        exclusao_de_cima = self.avaliar(evento(5007, "2026-11-10T09:30:00Z", Old_Value=chave_exclusao("E:" + B),
                                               New_Value=""))
        self.assertEqual(exclusao_de_cima["para"][0]["regra"], "exclusao_retirada")  # a de cima também cobre
        temporaria = self.avaliar(evento(5007, "2026-11-10T09:30:00Z",
                                         Old_Value=chave_exclusao(RAIZ + B + "a.md", "TemporaryPaths"), New_Value=""))
        self.assertEqual((temporaria["para"], temporaria["avisos"][0]["regra"]), ([], "exclusao_retirada_fora"))

    def test_restauracao_posterior_libera_e_a_anterior_nao(self):
        alvo = RAIZ + B + "projects" + B + "p" + B + "data" + B + "a.md"
        res = self.avaliar(evento(1116, "2026-11-10T09:30:00Z", Path="file:_" + alvo),
                           evento(1009, "2026-11-10T09:40:00Z", Path="file:_" + alvo))
        self.assertEqual(res["para"], [])
        self.assertEqual([a["regra"] for a in res["avisos"]], ["deteccao_ja_restaurada", "restaurado_da_quarentena"])
        res = self.avaliar(evento(1009, "2026-11-10T09:20:00Z", Path="file:_" + alvo),
                           evento(1116, "2026-11-10T09:30:00Z", Path="file:_" + alvo))
        self.assertEqual(len(res["para"]), 1)

    def test_campo_ausente_vira_aviso_e_sincronizador_marca_a_nuvem(self):
        res = self.avaliar(evento(1116, "2026-11-10T09:30:00Z", Threat_Name="x"), evento(5007, "2026-11-10T09:31:00Z"))
        self.assertEqual((res["para"], [a["regra"] for a in res["avisos"]]),
                         ([], ["deteccao_sem_caminho", "configuracao_sem_valores"]))
        processo = "C:" + B + "Program Files" + B + "Google" + B + "Drive File Stream" + B + "GoogleDriveFS.exe"
        res = self.avaliar(evento(1116, "2026-11-10T09:30:00Z", Path="file:_" + COPIAS + B + "a.md",
                                  Process_Name=processo))
        self.assertEqual((res["nuvem"], res["para"][0]["processo"]), (["Google Drive"], "googledrivefs.exe"))


class TestLeitura(unittest.TestCase):
    def setUp(self):
        self.mod = carregar()

    def test_filtro_por_tempo_e_xml_sem_raiz(self):
        xml = (evento(1116, "2026-11-10T08:59:59.9999999Z", Path="file:_" + RAIZ + B + "velho.md")
               + evento(1116, "2026-11-10T09:00:01Z", Path="file:_" + RAIZ + B + "novo.md"))
        res = self.mod.situacao(DESDE, [RAIZ], executar=lambda args: (0, xml), sistema="nt")
        self.assertEqual((res["medido"], res["eventos"], res["codigo"]), (True, 1, 1))
        self.assertEqual(res["para"][0]["caminhos"], [RAIZ + B + "novo.md"])
        vazio = self.mod.situacao(DESDE, [RAIZ], executar=lambda args: (0, ""), sistema="nt")
        self.assertEqual((vazio["medido"], vazio["eventos"], vazio["codigo"]), (True, 0, 0))

    def test_nao_medido_nunca_vira_nenhum_evento(self):
        def nao_chamar(args):
            raise AssertionError("fora do Windows o wevtutil não roda")

        def esgota(args):
            raise subprocess.TimeoutExpired(args, 60)

        casos = (("posix", nao_chamar, "fora do Windows"), ("nt", lambda a: (15007, "canal não encontrado"), "código"),
                 ("nt", esgota, "não respondeu"), ("nt", lambda a: (0, "<Event><System>"), "XML"),
                 ("nt", lambda a: (_ for _ in ()).throw(OSError("sem permissão")), "não rodou"))
        for sistema, executar, trecho in casos:
            with self.subTest(trecho=trecho):
                res = self.mod.situacao(DESDE, [RAIZ], executar=executar, sistema=sistema)
                self.assertEqual((res["medido"], res["codigo"], res["para"]), (False, 3, []))
                self.assertIn(trecho, res["motivo"])
                self.assertIn("não medido", res["motivo"])
                self.assertNotIn("eventos", res)
        sem_programa = SCRIPTS / "nao-existe" / "wevtutil.exe"
        with mock.patch.object(self.mod, "wevtutil", return_value=str(sem_programa)):
            res = self.mod.situacao(DESDE, [RAIZ], sistema="nt")
        self.assertEqual((res["medido"], res["codigo"]), (False, 3))
        self.assertIn("wevtutil não encontrado", res["motivo"])

    def test_teto_de_eventos_e_medido_em_parte(self):
        """Revisão da 1.7.12, rodada 1: no teto de eventos, os mais antigos da janela ficam fora; a leitura diz
        "medido em parte" (`parcial` e `motivo`), em vez de passar por medida inteira."""
        xml = (evento(5001, "2026-11-10T09:30:00Z") + evento(5001, "2026-11-10T09:40:00Z"))
        with mock.patch.object(self.mod, "MAXIMO", 2):
            res = self.mod.situacao(DESDE, [RAIZ], executar=lambda args: (0, xml), sistema="nt")
        self.assertEqual((res["medido"], res.get("parcial"), res["codigo"]), (True, True, 0))
        self.assertIn("medido em parte", res["motivo"])
        self.assertIn("2026-11-10T09:30:00.000000Z", res["motivo"])
        inteira = self.mod.situacao(DESDE, [RAIZ], executar=lambda args: (0, xml), sistema="nt")
        self.assertNotIn("parcial", inteira)

    def test_lista_de_argumentos_sem_shell_e_com_a_entrada_fechada(self):
        args = self.mod.argumentos(DESDE)
        self.assertEqual(args[1:3], ["qe", "Microsoft-Windows-Windows Defender/Operational"])
        # pelo caminho completo da pasta do sistema, nunca pelo nome solto (que passaria pela pasta atual)
        if os.name == "nt":  # fora do Windows o wevtutil não roda (veja o não medido)
            self.assertTrue(os.path.isabs(args[0]), args[0])
        self.assertEqual(Path(args[0]).parts[-2:], ("System32", "wevtutil.exe"))
        with mock.patch.dict(os.environ, {"SYSTEMROOT": "W:" + B + "Win"}):
            self.assertEqual(self.mod.argumentos(DESDE)[0], os.path.join("W:" + B + "Win", "System32",
                                                                        "wevtutil.exe"))
        consulta = next(a for a in args if a.startswith("/q:"))
        for trecho in ("EventID=1116", "EventID=1119", "EventID=5007", "EventID=1009", "EventID=5001",
                       "@SystemTime>='2026-11-10T09:00:00.000Z'"):
            self.assertIn(trecho, consulta)
        self.assertIn("/rd:true", args)
        vistos = {}

        def run(cmd, **kw):
            vistos.update(cmd=cmd, **kw)
            return subprocess.CompletedProcess(cmd, 0, stdout="<Event/>".encode("utf-16-le"), stderr=b"")

        with mock.patch.object(self.mod.subprocess, "run", run):
            codigo, texto = self.mod._executar(args)
        self.assertEqual((codigo, texto), (0, "<Event/>"))
        self.assertIsInstance(vistos["cmd"], list)
        self.assertNotIn("shell", vistos)
        self.assertIs(vistos["stdin"], subprocess.DEVNULL)
        self.assertEqual(vistos["timeout"], self.mod.PRAZO_S)

    def test_linha_de_comando(self):
        saida = io.StringIO()
        resposta = {"codigo": 1, "medido": True, "para": [{"regra": "x"}], "avisos": []}
        with mock.patch.object(self.mod, "situacao", return_value=resposta) as sit, contextlib.redirect_stdout(saida):
            codigo = self.mod.main(["situacao", "--desde", "2026-11-10T09:00:00Z", "--vigiar", RAIZ, "--vigiar",
                                    COPIAS])
        self.assertEqual((codigo, json.loads(saida.getvalue())["para"]), (1, [{"regra": "x"}]))
        self.assertEqual(sit.call_args.args, (DESDE, [RAIZ, COPIAS]))
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as ctx:
            self.mod.main(["situacao", "--desde", "ontem", "--vigiar", RAIZ])
        self.assertEqual(ctx.exception.code, 2)

    def test_hora_sem_fuso_e_recusada(self):
        """Revisão da 1.7.12, rodada 1: a hora local digitada sem fuso, lida como UTC, deixaria de fora as primeiras
        horas de eventos (3 h em Brasília). Sem fuso, recusa; com fuso, converte."""
        erro = io.StringIO()
        with mock.patch.object(self.mod, "situacao", side_effect=AssertionError("não pode ler")), \
                contextlib.redirect_stderr(erro), self.assertRaises(SystemExit) as ctx:
            self.mod.main(["situacao", "--desde", "2026-11-10T06:00:00", "--vigiar", RAIZ])
        self.assertEqual(ctx.exception.code, 2)
        self.assertIn("com fuso", erro.getvalue())
        resposta = {"codigo": 0, "medido": True, "para": [], "avisos": []}
        with mock.patch.object(self.mod, "situacao", return_value=resposta) as sit, \
                contextlib.redirect_stdout(io.StringIO()):
            self.mod.main(["situacao", "--desde", "2026-11-10T06:00:00-03:00", "--vigiar", RAIZ])
        self.assertEqual(sit.call_args.args[0], DESDE)
        with self.assertRaises(ValueError):
            self.mod.utc_com_fuso("2026-11-10T06:00:00")


if __name__ == "__main__":
    unittest.main()
