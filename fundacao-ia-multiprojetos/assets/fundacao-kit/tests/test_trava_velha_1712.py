"""1.7.12 (leva C, lote c-trava; desenho OPERAÇÃO, item O1) — a trava de manutenção velha.

`core/trava_velha.avaliar` diz, só lendo, se `state/manutencao.json` é: ausente, viva (o processo existe: não tirar),
velha (pid morto, pid reaproveitado por outro programa ou trava anterior à última partida do sistema, no mesmo
computador) ou indeterminada (outro computador, dado ilegível, WSL ligado ou sem medida: não tirar). `remover` tira só a
mesma trava lida, sem corrida entre ler e apagar.
A maior parte usa dublês do processo, da partida do sistema, do relógio, do host e do WSL (`Sondas`). As sondas reais
rodam só no sistema delas: as do Windows aqui; as do Linux (`/proc`) e a do WSL, no Ubuntu (o coordenador). Hosts,
pids, motivos e datas fictícios.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import helpers  # noqa: F401 — põe o kit no sys.path

from fundacao.core import manutencao, trava_velha
from fundacao.core.contracts import ValidationError

AGORA = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)
HOST = "pc-ficticio"
NO_LINUX = sys.platform.startswith("linux")


def iso(data: datetime) -> str:
    return data.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def sondas(**trocas) -> trava_velha.Sondas:
    base = dict(lado=lambda: "windows", host=lambda: HOST, agora=lambda: AGORA,
                partida=lambda: AGORA - timedelta(days=1), processo=lambda pid: {"existe": False},
                wsl=lambda: {"medido": True, "em_execucao": [], "registradas": ["Ubuntu"]})
    base.update(trocas)
    return trava_velha.Sondas(**base)


def nao_chamar(*_):
    raise AssertionError("esta sonda não devia ser chamada")


class Base(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(tempfile.mkdtemp(prefix="fundacao-trava-velha-"))
        self.addCleanup(shutil.rmtree, self.raiz, True)
        (self.raiz / "state").mkdir()
        self.arquivo = self.raiz / "state" / "manutencao.json"

    def gravar(self, **trocas) -> dict:
        trava = {"motivo": "backup criar (fictício)", "pid": 4242, "host": HOST,
                 "desde": iso(AGORA - timedelta(hours=1))}
        trava.update(trocas)
        self.arquivo.write_text(json.dumps(trava, ensure_ascii=False) + "\n", encoding="utf-8")
        return trava

    def estado(self, **trocas_das_sondas) -> dict:
        return trava_velha.avaliar(self.raiz, sondas(**trocas_das_sondas))

    def sobras(self) -> list[str]:
        return sorted(p.name for p in (self.raiz / "state").iterdir() if p.name != "manutencao.json")


class TestEstados(Base):
    def test_sem_trava(self):
        r = self.estado(processo=nao_chamar, partida=nao_chamar, wsl=nao_chamar)
        self.assertEqual((r["estado"], r["trava"]), ("ausente", None))

    def test_pid_inexistente_no_mesmo_host_e_velha(self):
        trava = self.gravar()
        r = self.estado()
        self.assertEqual(r["estado"], "velha")
        self.assertEqual(r["trava"], trava)
        self.assertIn("não existe mais", " ".join(r["motivos"]))

    def test_processo_vivo_que_comecou_antes_e_viva(self):
        self.gravar()
        r = self.estado(processo=lambda pid: {"existe": True, "inicio": AGORA - timedelta(hours=2)},
                        wsl=nao_chamar)
        self.assertEqual(r["estado"], "viva")

    def test_processo_vivo_sem_inicio_legivel_e_viva(self):
        self.gravar()
        r = self.estado(processo=lambda pid: {"existe": True, "inicio": None, "motivo": "acesso negado"})
        self.assertEqual(r["estado"], "viva", "acesso negado ao início: o lado seguro")

    def test_pid_reaproveitado_e_velha(self):
        self.gravar()
        r = self.estado(processo=lambda pid: {"existe": True, "inicio": AGORA - timedelta(minutes=30)})
        self.assertEqual(r["estado"], "velha")
        self.assertIn("reaproveitado", " ".join(r["motivos"]))

    def test_inicio_logo_depois_da_trava_ainda_e_viva(self):
        """Folga de REUSO_FOLGA_S: o início medido um pouco depois de `desde` (relógios) não vira reuso."""
        self.gravar()
        desde = AGORA - timedelta(hours=1)
        r = self.estado(processo=lambda pid: {"existe": True, "inicio": desde + timedelta(seconds=5)})
        self.assertEqual(r["estado"], "viva")

    def test_trava_anterior_a_partida_do_sistema_e_velha(self):
        self.gravar(desde=iso(AGORA - timedelta(days=2)))
        for processo in ({"existe": False}, {"existe": True, "inicio": None, "motivo": "acesso negado"},
                         {"existe": True, "inicio": AGORA - timedelta(hours=5)}, {"existe": None, "motivo": "erro"}):
            with self.subTest(processo=processo):
                r = self.estado(processo=lambda pid, p=processo: p,
                                wsl=lambda: {"medido": True, "em_execucao": ["Ubuntu"], "registradas": ["Ubuntu"]})
                self.assertEqual(r["estado"], "velha", "reiniciar mata os processos do Windows e o Ubuntu inteiro")
                self.assertIn("partida do sistema", " ".join(r["motivos"]))

    def test_processo_que_comecou_antes_da_trava_vence_a_partida(self):
        """Relógio mudado entre a trava e agora: o processo existe e começou antes dela — viva, o lado seguro."""
        self.gravar(desde=iso(AGORA - timedelta(days=2)))
        r = self.estado(processo=lambda pid: {"existe": True, "inicio": AGORA - timedelta(days=2, minutes=1)})
        self.assertEqual(r["estado"], "viva")

    def test_trava_pouco_antes_da_partida_nao_conta_pela_partida(self):
        partida = AGORA - timedelta(days=1)
        self.gravar(desde=iso(partida - timedelta(seconds=60)))  # dentro da folga de 120 s
        r = self.estado(partida=lambda: partida,
                        processo=lambda pid: {"existe": True, "inicio": partida - timedelta(minutes=5)})
        self.assertEqual(r["estado"], "viva")

    def test_partida_sem_medida_segue_pelo_pid(self):
        self.gravar(desde=iso(AGORA - timedelta(days=2)))

        def falha():
            raise OSError("sem contador")
        self.assertEqual(self.estado(partida=falha)["estado"], "velha")
        r = self.estado(partida=lambda: None,
                        processo=lambda pid: {"existe": True, "inicio": AGORA - timedelta(days=3)})
        self.assertEqual(r["estado"], "viva")


class TestIndeterminada(Base):
    def assert_indeterminada(self, trecho: str, **trocas):
        r = self.estado(**trocas)
        self.assertEqual(r["estado"], "indeterminada", r)
        self.assertIn(trecho, " ".join(r["motivos"]))
        return r

    def test_outro_computador(self):
        self.gravar(host="outro-pc")
        self.assert_indeterminada("outro computador", processo=nao_chamar, partida=nao_chamar)

    def test_host_com_outra_caixa_e_o_mesmo(self):
        self.gravar(host=HOST.upper())
        self.assertEqual(self.estado()["estado"], "velha")

    def test_trava_ilegivel(self):
        self.arquivo.write_bytes(b"\x00lixo{")
        self.assert_indeterminada("ilegível", processo=nao_chamar)

    def test_trava_fora_da_forma(self):
        for trocas in ({"pid": "4242"}, {"pid": True}, {"pid": 0}, {"pid": -7}, {"pid": 2 ** 40},
                       {"desde": "ontem"}, {"host": 7}, {"extra": "campo novo"}):
            with self.subTest(trocas=trocas):
                self.gravar(**trocas)
                self.assert_indeterminada("forma", processo=nao_chamar)
        dados = {"motivo": "x", "pid": 4242, "host": HOST}  # sem `desde`
        self.arquivo.write_text(json.dumps(dados), encoding="utf-8")
        self.assert_indeterminada("forma", processo=nao_chamar)

    def test_desde_no_futuro(self):
        self.gravar(desde=iso(AGORA + timedelta(minutes=10)))
        self.assert_indeterminada("futuro", processo=nao_chamar)

    def test_wsl_ligado_ou_sem_medida_no_windows(self):
        self.gravar()
        self.assert_indeterminada("Ubuntu", wsl=lambda: {"medido": True, "em_execucao": ["Ubuntu"],
                                                         "registradas": ["Ubuntu"]})
        self.assert_indeterminada("Ubuntu", wsl=lambda: {"medido": False, "motivo": "o wsl.exe não rodou"})
        self.assert_indeterminada("reaproveitado", wsl=lambda: {"medido": True, "em_execucao": ["Ubuntu"]},
                                  processo=lambda pid: {"existe": True, "inicio": AGORA})

    def test_no_linux_o_wsl_nao_e_consultado(self):
        self.gravar()
        self.assertEqual(self.estado(lado=lambda: "linux", wsl=nao_chamar)["estado"], "velha")

    def test_linux_processo_que_pode_ser_da_fundacao_nao_vira_velha(self):
        """M1 (revisão de segurança 1): no Linux o início medido anda com o passo do relógio; sem provar que o pid é
        de outro programa, nem o reuso nem a partida o declaram velho."""
        depois = {"existe": True, "inicio": AGORA - timedelta(minutes=30)}
        for desde in (AGORA - timedelta(hours=1), AGORA - timedelta(days=2)):  # a segunda, antes da partida
            for extra in ({"da_fundacao": True}, {"da_fundacao": None}, {}):
                with self.subTest(desde=desde, extra=extra):
                    self.gravar(desde=iso(desde))
                    self.assert_indeterminada("passo do relógio", lado=lambda: "linux", wsl=nao_chamar,
                                              processo=lambda pid, e=extra: {**depois, **e})
            self.gravar(desde=iso(desde))
            r = self.estado(lado=lambda: "linux", processo=lambda pid: {**depois, "da_fundacao": False})
            self.assertEqual(r["estado"], "velha", "pid de outro programa: o reuso segue valendo")
            r = self.estado(lado=lambda: "linux", processo=lambda pid: {"existe": True, "inicio": None})
            self.assertEqual(r["estado"], "viva", "início ilegível no Linux: vivo, nem pela partida sai")

    def test_pid_acima_do_pid_t_e_indeterminada(self):
        """D2/B1 (revisões 1): no Linux o `os.kill` recusa pid >= 2^31 com OverflowError; vira indeterminada."""
        pid = 2 ** 31 + 1
        self.gravar(pid=pid)

        def kill(_pid, _sinal):
            raise OverflowError("signed integer is greater than maximum")
        with mock.patch.object(trava_velha.os, "kill", kill):
            self.assertIsNone(trava_velha._processo_linux(pid)["existe"])
            self.assert_indeterminada("não deu para saber", lado=lambda: "linux", processo=trava_velha._processo_linux)
        self.assert_indeterminada("não deu para saber", processo=lambda p: kill(p, 0))  # sonda que deixa escapar

    def test_linux_pid_que_o_sistema_nao_deixa_consultar_nunca_e_velha(self):
        """Ajuste 1.7.12 (revisão c-trava, B1): fora do Windows, `existe` None (o `os.kill` falhou por outro erro) fica
        sob a regra 3a como o processo que existe sem prova: nem a partida (o `btime` anda com o passo do relógio) o
        declara velho. No Windows a partida segue valendo (teste das partidas acima)."""
        for desde in (AGORA - timedelta(hours=1), AGORA - timedelta(days=2)):  # a segunda, antes da partida
            with self.subTest(desde=desde):
                self.gravar(desde=iso(desde))
                r = self.assert_indeterminada("não deu para saber", lado=lambda: "linux", wsl=nao_chamar,
                                              processo=lambda pid: {"existe": None, "motivo": "erro 31"})
                self.assertNotIn("partida do sistema", " ".join(r["motivos"]))
        self.gravar(desde=iso(AGORA - timedelta(days=2)))
        r = self.estado(lado=lambda: "windows", processo=lambda pid: {"existe": None, "motivo": "erro 31"})
        self.assertEqual(r["estado"], "velha", "no Windows a partida (GetTickCount64) segue valendo")

    def test_dentro_do_wsl_so_mostra(self):
        self.gravar()
        self.assert_indeterminada("pelo Windows", lado=lambda: "wsl", processo=nao_chamar, partida=nao_chamar)

    def test_processo_sem_medida(self):
        self.gravar()
        self.assert_indeterminada("não deu para saber", processo=lambda pid: {"existe": None, "motivo": "erro 31"})

        def quebra(pid):
            raise OSError("sonda quebrada")
        self.assert_indeterminada("não deu para saber", processo=quebra)


class TestRemover(Base):
    def test_tira_a_mesma_trava(self):
        trava = self.gravar()
        self.assertTrue(trava_velha.remover(self.raiz, trava)["removida"])
        self.assertFalse(self.arquivo.exists())
        self.assertEqual(self.sobras(), [])

    def test_trava_trocada_fica(self):
        lida = self.gravar()
        nova = self.gravar(pid=5151, desde=iso(AGORA))
        r = trava_velha.remover(self.raiz, lida)
        self.assertFalse(r["removida"])
        self.assertEqual(manutencao.ler(self.raiz), nova)
        self.assertEqual(self.sobras(), [], "a trava trocada volta ao nome dela, sem sobra")

    def test_trava_que_ja_saiu(self):
        lida = self.gravar()
        self.arquivo.unlink()
        self.assertFalse(trava_velha.remover(self.raiz, lida)["removida"])
        self.assertFalse(self.arquivo.exists())

    def test_trava_nova_criada_durante_a_remocao_fica(self):
        """Entre tirar o nome e apagar, outra operação trava de novo: só a velha (a lida) sai."""
        lida = self.gravar()
        ler_original = manutencao._json_do_arquivo

        def trava_no_meio(caminho):
            self.nova = manutencao.travar(self.raiz, "operação nova (fictícia)")
            return ler_original(caminho)
        with mock.patch.object(manutencao, "_json_do_arquivo", trava_no_meio):
            self.assertTrue(trava_velha.remover(self.raiz, lida)["removida"])
        self.assertEqual(manutencao.ler(self.raiz), self.nova)
        self.assertEqual(self.sobras(), [])

    def test_trocada_e_nome_reocupado_deixa_a_sobra_com_o_nome(self):
        lida = self.gravar()
        trocada = self.gravar(pid=5151)
        ler_original = manutencao._json_do_arquivo

        def trava_no_meio(caminho):
            self.nova = manutencao.travar(self.raiz, "operação nova (fictícia)")
            return ler_original(caminho)
        with mock.patch.object(manutencao, "_json_do_arquivo", trava_no_meio):
            r = trava_velha.remover(self.raiz, lida)
        self.assertFalse(r["removida"])
        self.assertEqual(manutencao.ler(self.raiz), self.nova, "a trava nova não é sobrescrita")
        self.assertEqual(len(self.sobras()), 1)
        self.assertIn(self.sobras()[0], r["sobra"])
        self.assertEqual(json.loads((self.raiz / "state" / self.sobras()[0]).read_text(encoding="utf-8")), trocada)


    def test_trocada_que_nao_volta_ao_nome_e_relatada(self):
        lida = self.gravar()
        self.gravar(pid=5151)

        def falha(*_, **__):
            raise PermissionError("bloqueado")
        with mock.patch.object(trava_velha, "_devolver", falha):
            r = trava_velha.remover(self.raiz, lida)
        self.assertFalse(r["removida"])
        self.assertIn("renomeie", r["motivo"])
        self.assertEqual(len(self.sobras()), 1)
        self.assertIn(self.sobras()[0], r["sobra"])

    def test_devolver_sem_vinculo_fisico(self):
        """Linux com disco sem vínculo físico (FAT, exFAT): troca o nome, mas nunca por cima de uma trava nova."""
        de, para = self.raiz / "state" / "provisorio", self.raiz / "state" / "manutencao.json"

        def sem_vinculo(*_, **__):
            raise PermissionError("sem vínculo físico")
        with mock.patch.object(trava_velha.os, "link", sem_vinculo):
            de.write_text("{}", encoding="utf-8")
            self.assertEqual(trava_velha._devolver(de, para, windows=False), "voltou")
            self.assertEqual((de.exists(), para.read_text(encoding="utf-8")), (False, "{}"))
            de.write_text("[]", encoding="utf-8")
            self.assertEqual(trava_velha._devolver(de, para, windows=False), "ocupado")
            self.assertEqual((de.read_text(encoding="utf-8"), para.read_text(encoding="utf-8")), ("[]", "{}"))

    def test_volta_pelo_vinculo_e_o_provisorio_que_fica_e_relatado(self):
        """D3 (revisão 1): o vínculo devolveu a trava ao nome e só o nome provisório não saiu: a frase diz isso."""
        lida = self.gravar()
        trocada = self.gravar(pid=5151)
        devolver, unlink = trava_velha._devolver, os.unlink

        def unlink_falha(caminho, *a, **k):
            if "destravando" in os.fspath(caminho):
                raise PermissionError("bloqueado (fictício)")
            return unlink(caminho, *a, **k)
        with mock.patch.object(trava_velha, "_devolver", lambda de, para: devolver(de, para, windows=False)), \
                mock.patch.object(trava_velha.os, "unlink", unlink_falha):
            r = trava_velha.remover(self.raiz, lida)
        self.assertFalse(r["removida"])
        self.assertNotIn("renomeie", r["motivo"], "a trava voltou: não é para renomear nada")
        self.assertIn("apague só", r["motivo"])
        self.assertEqual(json.loads(self.arquivo.read_text(encoding="utf-8")), trocada, "a trava voltou ao nome")
        self.assertEqual(len(self.sobras()), 1)
        self.assertIn(self.sobras()[0], r["sobra"])

    def test_ligacao_no_caminho_recusa_e_nada_sai(self):
        """B4 (revisão de segurança 1): `state/` trocado por ligação: ValidationError, e a trava fica onde está."""
        alvo, ligacao = self.raiz / "outro", self.raiz / "state"
        alvo.mkdir()
        ligacao.rmdir()
        try:
            os.symlink(alvo, ligacao, target_is_directory=True)
        except (OSError, NotImplementedError):
            try:
                import _winapi
                _winapi.CreateJunction(str(alvo), str(ligacao))
            except (ImportError, OSError):
                self.skipTest("sem como criar ligação (link simbólico ou junção) nesta conta")
        self.addCleanup(lambda: os.rmdir(ligacao) if os.name == "nt" else os.unlink(ligacao))
        lida = self.gravar()
        with self.assertRaises(ValidationError):
            trava_velha.remover(self.raiz, lida)
        self.assertEqual(sorted(p.name for p in alvo.iterdir()), ["manutencao.json"])
        self.assertEqual(json.loads((alvo / "manutencao.json").read_text(encoding="utf-8")), lida)


class TestAuxiliares(unittest.TestCase):
    def test_lado(self):
        self.assertEqual(trava_velha._lado_de("nt", ""), "windows")
        self.assertEqual(trava_velha._lado_de("posix", "Linux version 5.15.153.1-microsoft-standard-WSL2"), "wsl")
        self.assertEqual(trava_velha._lado_de("posix", "Linux version 6.1.0-13-amd64 (debian)"), "linux")

    def test_linux_sem_proc_e_viva(self):
        """O sinal 0 diz que o processo existe e /proc não responde: viva (não "saiu")."""
        with mock.patch.object(trava_velha.os, "kill", lambda pid, sinal: None), \
                mock.patch.object(trava_velha.Path, "read_text", side_effect=FileNotFoundError("sem /proc")):
            r = trava_velha._processo_linux(4242)
        self.assertEqual((r["existe"], r["inicio"]), (True, None))

        def kill(pid, sinal):
            raise ProcessLookupError(pid)
        with mock.patch.object(trava_velha.os, "kill", kill):
            self.assertFalse(trava_velha._processo_linux(4242)["existe"])

    def test_linha_de_comando_da_fundacao(self):
        """M1: `/proc/<pid>/cmdline` com `fundacao` (o kit ou o atualizador) conta como da fundação; ilegível, None."""
        nul = bytes(1)
        for partes, esperado in (([b"python3", b"-m", b"fundacao", b"backup", b"criar"], True),
                                 ([b"python3", b"scripts/atualizar_fundacao.py", b"aplicar"], True),
                                 ([b"/usr/bin/sleep", b"60"], False)):
            with self.subTest(partes=partes), \
                    mock.patch.object(trava_velha.Path, "read_bytes", return_value=nul.join(partes) + nul):
                self.assertIs(trava_velha._da_fundacao(4242), esperado)
        with mock.patch.object(trava_velha.Path, "read_bytes", side_effect=PermissionError("negado")):
            self.assertIsNone(trava_velha._da_fundacao(4242))

    def test_datas_dos_dois_escritores(self):
        """`manutencao.travar` grava com microssegundos; o atualizador, na forma compacta (registro_atualizacao)."""
        esperado = datetime(2026, 11, 20, 9, 30, 5, tzinfo=timezone.utc)
        self.assertEqual(trava_velha._data("2026-11-20T09:30:05.000000Z"), esperado)
        self.assertEqual(trava_velha._data("20261120T093005Z"), esperado)
        self.assertIsNone(trava_velha._data("20/11/2026"))
        self.assertIsNone(trava_velha._data(20261120))


@unittest.skipUnless(os.name == "nt", "sondas reais do Windows (ctypes): só no Windows")
class TestSondasDoWindows(Base):
    def test_processo_vivo_e_depois_morto(self):
        antes = datetime.now(timezone.utc)
        filho = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], stdin=subprocess.DEVNULL)
        self.addCleanup(lambda: filho.poll() is None and filho.kill())
        vivo = trava_velha._processo_windows(filho.pid)
        self.assertTrue(vivo["existe"], vivo)
        self.assertLess(abs((vivo["inicio"] - antes).total_seconds()), 30)
        filho.kill()
        filho.wait(30)
        self.assertFalse(trava_velha._processo_windows(filho.pid)["existe"])
        self.gravar(pid=filho.pid, host=trava_velha.socket.gethostname(), desde=iso(datetime.now(timezone.utc)))
        reais = trava_velha.sondas_padrao()
        reais.wsl = lambda: {"medido": True, "em_execucao": [], "registradas": ["Ubuntu"]}  # o WSL real não conta
        self.assertEqual(trava_velha.avaliar(self.raiz, reais)["estado"], "velha")

    def test_este_processo_e_viva(self):
        self.gravar(pid=os.getpid(), host=trava_velha.socket.gethostname(), desde=iso(datetime.now(timezone.utc)))
        reais = trava_velha.sondas_padrao()
        reais.wsl = nao_chamar
        self.assertEqual(trava_velha.avaliar(self.raiz, reais)["estado"], "viva")

    def test_partida_do_sistema(self):
        partida = trava_velha._partida_windows()
        agora = datetime.now(timezone.utc)
        self.assertLess(partida, agora)
        self.assertGreater(partida, agora - timedelta(days=400))


@unittest.skipUnless(NO_LINUX, "sondas reais do Linux (/proc): só no Linux (o coordenador roda no Ubuntu)")
class TestSondasDoLinux(Base):
    def test_processo_vivo_zumbi_e_morto(self):
        antes = time.time()
        filho = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], stdin=subprocess.DEVNULL)
        self.addCleanup(lambda: filho.poll() is None and filho.kill())
        vivo = trava_velha._processo_linux(filho.pid)
        self.assertTrue(vivo["existe"], vivo)
        self.assertIn("da_fundacao", vivo)
        self.assertLess(abs(vivo["inicio"].timestamp() - antes), 30)
        filho.kill()
        prazo = time.monotonic() + 10  # sem `wait`: o filho fica zumbi; espera o estado Z, com prazo (D4)
        while time.monotonic() < prazo:
            try:
                estado = Path(f"/proc/{filho.pid}/stat").read_text(encoding="utf-8").rsplit(")", 1)[1].split()[0]
            except (OSError, IndexError):
                break
            if estado in ("Z", "X"):
                break
            time.sleep(0.05)
        self.assertFalse(trava_velha._processo_linux(filho.pid)["existe"], "zumbi não é operação viva")
        filho.wait(30)
        self.assertFalse(trava_velha._processo_linux(filho.pid)["existe"])

    def test_este_processo_e_a_partida(self):
        r = trava_velha._processo_linux(os.getpid())
        self.assertTrue(r["existe"])
        partida = trava_velha._partida_linux()
        self.assertLessEqual(partida, r["inicio"] + timedelta(seconds=1))


def _no_wsl() -> bool:
    try:
        return "microsoft" in Path("/proc/version").read_text(encoding="utf-8", errors="replace").lower()
    except OSError:
        return False


@unittest.skipUnless(NO_LINUX and _no_wsl(), "ramo do WSL: só dentro do Ubuntu do WSL")
class TestDentroDoWsl(Base):
    def test_so_mostra(self):
        self.assertEqual(trava_velha._lado(), "wsl")
        self.gravar(pid=os.getpid(), host=trava_velha.socket.gethostname(), desde=iso(datetime.now(timezone.utc)))
        self.assertEqual(trava_velha.avaliar(self.raiz)["estado"], "indeterminada")


if __name__ == "__main__":
    unittest.main()
