"""1.7.12 — leitura bloqueada pelo antivírus na cópia (desenho DESENHO-COPIA-ATUALIZADOR-1.7.12, K1 a K3).

Em 09 e 10/11/2026 a cópia ANTES parou no primeiro arquivo que o Defender bloqueou, com "[Errno 22] Invalid argument", e
cada nova tentativa pôs mais um arquivo em quarentena. Agora:
- K1: `antivirus.motivo_do_bloqueio` reconhece o 225/226 (direto ou pela sonda do `_winapi`) e o "provável" (o arquivo
  sumiu logo depois); `LeituraBloqueada` e `CopiaBloqueada` têm o código E_ANTIVIRUS e NÃO herdam de ValidationError;
- K2: a cópia lê tudo, lista todos os bloqueados numa passada, não promove nada e não deixa sobra do preparo;
- K3: a conferência e a restauração dizem quais arquivos da cópia estão bloqueados, em vez de parar no primeiro.
Tudo por dublê: o `os.open` injetado levanta EINVAL para arquivos escolhidos e a sonda devolve o código. Nada de EICAR nem
de arquivo de vírus de verdade (faria o Defender agir na máquina). O único caso real é a sonda do `_winapi` num caminho
ausente e num arquivo comum (só no Windows). Conteúdos fictícios.
"""

from __future__ import annotations

import errno
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from helpers import FoundationTestCase

from fundacao.core import antivirus, backup
from fundacao.core.contracts import FundacaoError, ValidationError

try:
    import _winapi  # noqa: F401
    TEM_WINAPI = True
except ImportError:
    TEM_WINAPI = False


def erro_einval() -> OSError:
    return OSError(errno.EINVAL, "Invalid argument")


def erro_com_winerror(codigo: int) -> OSError:
    exc = OSError(errno.EINVAL, "Invalid argument")
    exc.winerror = codigo
    return exc


def bloqueando(barrar):
    """`os.open` que levanta EINVAL (como o CRT do Windows diante do 225) para os caminhos em que `barrar(caminho)` é
    verdade e abre os demais de verdade."""
    real = os.open

    def abrir(caminho, flags, *args, **kwargs):
        if barrar(Path(caminho)):
            raise erro_einval()
        return real(caminho, flags, *args, **kwargs)
    return mock.patch.object(os, "open", abrir)


def no_windows(sonda=None):
    """O reconhecimento como no Windows, com a sonda injetada (em qualquer sistema)."""
    return mock.patch.multiple(antivirus, _WINDOWS=True, _sondar=sonda or (lambda caminho: 225))


class TestMotivoDoBloqueio(unittest.TestCase):
    def test_winerror_225_e_226_valem_direto(self):
        for codigo in (225, 226):
            with self.subTest(codigo=codigo), mock.patch.object(antivirus, "_sondar") as sonda:
                motivo = antivirus.motivo_do_bloqueio(erro_com_winerror(codigo), "x")
                self.assertEqual((motivo["winerror"], motivo["certeza"]), (codigo, "confirmado"))
                sonda.assert_not_called()

    def test_einval_sem_winerror_usa_a_sonda(self):
        casos = {225: "confirmado", 226: "confirmado", 2: "provavel", 3: "provavel", 5: None, 0: None, None: None}
        for real, esperado in casos.items():
            with self.subTest(sonda=real), no_windows(lambda caminho, r=real: r):
                motivo = antivirus.motivo_do_bloqueio(erro_einval(), "C:/raiz-ficticia/x.md")
                self.assertEqual(motivo and motivo["certeza"], esperado)

    def test_outros_erros_nao_sao_antivirus(self):
        with no_windows() as dubles:
            self.assertIsNone(antivirus.motivo_do_bloqueio(FileNotFoundError(errno.ENOENT, "sumiu"), "x"))
            self.assertIsNone(antivirus.motivo_do_bloqueio(PermissionError(errno.EACCES, "negado"), "x"))
            self.assertIsNone(antivirus.motivo_do_bloqueio(erro_com_winerror(5), "x"), "WinError 5 não é antivírus")

    def test_sem_winapi_a_sonda_nao_mede_e_o_erro_segue(self):
        """Sem o `_winapi` (CPython de outro sistema ou sem o módulo), a sonda devolve None e o EINVAL sai como não
        reconhecido, nunca como antivírus (decisão do coordenador; revisão copia-kit r1-1, defeito 2)."""
        with mock.patch.dict(sys.modules, {"_winapi": None}):  # None em sys.modules: o import levanta ImportError
            self.assertIsNone(antivirus._winerror_real("C:/raiz-ficticia/x.md"))
            with mock.patch.multiple(antivirus, _WINDOWS=True, _sondar=antivirus._winerror_real):
                self.assertIsNone(antivirus.motivo_do_bloqueio(erro_einval(), "C:/raiz-ficticia/x.md"))
                self.assertIsNone(antivirus.bloqueio(erro_einval(), "C:/raiz-ficticia/x.md"))

    def test_fora_do_windows_nada_muda(self):
        sonda = mock.Mock(return_value=225)
        with mock.patch.multiple(antivirus, _WINDOWS=False, _sondar=sonda):
            self.assertIsNone(antivirus.motivo_do_bloqueio(erro_einval(), "x"))
        sonda.assert_not_called()

    def test_classes_nao_herdam_de_validation_error(self):
        for classe in (antivirus.LeituraBloqueada, antivirus.CopiaBloqueada):
            with self.subTest(classe=classe.__name__):
                self.assertFalse(issubclass(classe, ValidationError), "viraria 'ligação' ou 'mudou durante a cópia'")
                self.assertTrue(issubclass(classe, FundacaoError))
                self.assertEqual(classe.code, "E_ANTIVIRUS")

    def test_copia_bloqueada_diz_que_o_antivirus_agiu_sobre_todos(self):
        exc = antivirus.copia_bloqueada([f"C:/raiz-ficticia/p/{i}.md" for i in range(250)], {"confirmado": 250})
        erro = exc.as_dict()["error"]
        self.assertEqual((erro["code"], erro["total"], len(erro["bloqueados"])), ("E_ANTIVIRUS", 250, 200))
        self.assertIn("250 arquivo(s)", erro["message"])
        self.assertIn("nada mudou na raiz", erro["message"])
        self.assertIn("pode ter agido sobre todos", erro["message"])
        self.assertIn("Cópia e antivírus", erro["message"])


@unittest.skipUnless(TEM_WINAPI, "a sonda real usa o _winapi do CPython do Windows")
class TestSondaReal(unittest.TestCase):
    def test_caminho_ausente_e_arquivo_comum(self):
        pasta = Path(tempfile.mkdtemp(prefix="fundacao-sonda-"))
        self.addCleanup(shutil.rmtree, pasta, True)
        self.assertIn(antivirus._winerror_real(pasta / "nao-existe.md"), (2, 3))
        self.assertIn(antivirus._winerror_real(pasta / "sem-pasta" / "x.md"), (2, 3))
        (pasta / "comum.md").write_text("conteúdo fictício", encoding="utf-8")
        self.assertEqual(antivirus._winerror_real(pasta / "comum.md"), 0)


class TestCopiaComBloqueio(FoundationTestCase):
    def setUp(self):
        super().setUp()
        self.extra = []
        self.log = self.root / "state" / "retiradas.jsonl"
        notas = self.root / "projects" / "juridico-lab" / "notas-1712"
        notas.mkdir(parents=True)
        self.originais = [notas / f"bloq-ficticio-{i}.md" for i in range(1, 6)]
        for i, p in enumerate(self.originais, 1):
            p.write_text(f"nota fictícia {i}\n", encoding="utf-8")
        self.barrados = {self.originais[1], self.originais[3]}

    def tearDown(self):
        for p in self.extra:
            shutil.rmtree(p, ignore_errors=True)
        super().tearDown()

    def pasta(self, nome: str) -> Path:
        p = self.root.parent / f"{self.root.name}-{nome}"
        self.extra.append(p)
        return p

    def test_k2_lista_todos_numa_passada_e_nao_promove(self):
        snap = self.pasta("snap")
        with no_windows(), bloqueando(lambda c: c in self.barrados):
            with self.assertRaises(antivirus.CopiaBloqueada) as ctx:
                backup.create_backup(self.root, snap, "antivirus-1712")
        erro = ctx.exception.as_dict()["error"]
        self.assertEqual(erro["code"], "E_ANTIVIRUS")
        self.assertEqual(sorted(erro["bloqueados"]), sorted(str(p) for p in self.barrados), "caminho inteiro, os dois")
        self.assertEqual((erro["total"], erro["certezas"]), (2, {"confirmado": 2}))
        self.assertFalse(snap.exists(), "nada foi promovido")
        self.assertEqual(list(snap.parent.glob(f".{snap.name}.preparo-*")), [], "o preparo foi limpo")
        self.assertNotIn("sobra_do_preparo", erro)

    def test_k2_provavel_quando_o_arquivo_sumiu(self):
        snap = self.pasta("snap")
        with no_windows(lambda caminho: 2), bloqueando(lambda c: c == self.originais[0]):
            with self.assertRaises(antivirus.CopiaBloqueada) as ctx:
                backup.create_backup(self.root, snap, "antivirus-provavel")
        self.assertEqual(ctx.exception.details["certezas"], {"provavel": 1})

    def test_k1_einval_que_nao_e_antivirus_segue_como_antes(self):
        snap = self.pasta("snap")
        with no_windows(lambda caminho: 5), bloqueando(lambda c: c == self.originais[0]):
            with self.assertRaises(OSError) as ctx:
                backup.create_backup(self.root, snap, "einval-comum")
        self.assertEqual(ctx.exception.errno, errno.EINVAL)
        self.assertFalse(snap.exists())

    def copia_feita(self, nome: str) -> tuple[Path, str]:
        snap = self.pasta(nome)
        res = backup.create_backup(self.root, snap, nome)  # sem dublê: a cópia de verdade
        return snap, res["sha256_manifesto"]

    def test_k3_conferencia_lista_o_bloqueado_e_nao_confere(self):
        snap, ancora = self.copia_feita("snap-conf")
        alvo = snap / "files" / "projects" / "juridico-lab" / "notas-1712" / "bloq-ficticio-3.md"
        with no_windows(), bloqueando(lambda c: c == alvo):
            res = backup.verify_backup(snap, sha256_manifesto=ancora)
        self.assertFalse(res["ok"])
        self.assertEqual(res["bloqueados_pelo_antivirus"], [str(alvo)])
        self.assertNotIn("projects/juridico-lab/notas-1712/bloq-ficticio-3.md", res["changed"])
        self.assertIn("restaure-os da quarentena", res["aviso_antivirus"])
        self.assertTrue(backup.verify_backup(snap, sha256_manifesto=ancora)["ok"], "sem o bloqueio, confere")

    def test_k3_restauracao_nao_libera_e_diz_quais(self):
        snap, ancora = self.copia_feita("snap-rest")
        dest = self.pasta("dest")
        barrados = {snap / "files" / "projects" / "juridico-lab" / "notas-1712" / f"bloq-ficticio-{i}.md" for i in (2, 5)}
        with no_windows(), bloqueando(lambda c: c in barrados):
            res = backup.restore(snap, dest, self.log, sha256_manifesto=ancora)
        self.assertFalse(res["released"])
        self.assertEqual(res["reason"], antivirus.TEXTO_RESTAURACAO)
        self.assertEqual(sorted(res["bloqueados"]), sorted(str(p) for p in barrados))
        self.assertFalse(dest.exists(), "nada foi restaurado no destino")
        self.assertEqual(list(dest.parent.glob(f".{dest.name}.preparo-*")), [], "o preparo não liberado ficou")


if __name__ == "__main__":
    unittest.main()
