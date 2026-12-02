"""Emenda E9 no Windows (1.7.12, D22): o kit confere o conteúdo (#!, ELF ou MZ no começo), como no Ubuntu.

Antes, `aberturas_plugins._conferir_aberta` só conferia o conteúdo fora do Windows e numa montagem 9p ou drvfs sem a
opção metadata. No Windows não há bit de execução, então um LICENSE ou um .md que começa com `#!`, ELF ou MZ passava
com `erros == []` e com `manifesto_sha256`, e o instalador do host no Ubuntu (que lê a raiz em /mnt/<letra>, onde todo
arquivo aparece 0777) o recusaria. O `scripts/plugin_candidato.py` já recusava em todo sistema.

O teste roda de verdade no Windows. Nos outros sistemas, `como_windows` troca o `os` do módulo por um espelho com
`name == "nt"` (o resto vem do `os` real): o mesmo ramo do código roda no Ubuntu. Nos dois, ler o /proc/mounts é erro:
no Windows a montagem nem é lida (o teste de `test_aberturas_plugins_i16.py` que já exige isso continua valendo).
Só dados fictícios, em pastas temporárias; nada do plugin é executado.
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from helpers import KIT  # noqa: F401 (o kit no sys.path)

from fundacao.core import aberturas_plugins as plugins

NOME = "demo-kit"


class _OsComoWindows:
    """O `os` do módulo do kit com `name == "nt"`; todo o resto é o `os` real."""

    name = "nt"

    def __getattr__(self, atributo):
        return getattr(os, atributo)


@contextlib.contextmanager
def como_windows():
    """Como no Windows: o ramo `os.name == "nt"` do kit, sem ler o /proc/mounts."""
    nao_le = mock.patch.object(plugins, "bit_de_execucao_vale", side_effect=AssertionError("no Windows não lê montagem"))
    with nao_le:
        if os.name == "nt":
            yield
        else:
            with mock.patch.object(plugins, "os", _OsComoWindows()):
                yield


class TestConteudoDeExecutavelNoWindows(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="aberturas-e9-nt-"))
        self.addCleanup(shutil.rmtree, self.base, ignore_errors=True)

    def plugin(self, extras: dict | None = None) -> Path:
        pasta = self.base / NOME
        shutil.rmtree(pasta, ignore_errors=True)
        arquivos = {".claude-plugin/plugin.json": json.dumps({"name": NOME, "description": "Plugin fictício."}),
                    "skills/ola/SKILL.md": "---\nname: ola\ndescription: X.\n---\n\nCorpo fictício.\n",
                    "skills/ola/referencias/guia.md": "# Guia fictício\n",
                    "commands/resumo.md": "---\ndescription: Resume (fictício).\n---\n\nCorpo fictício.\n",
                    "LICENSE": "Licença fictícia.\n", **(extras or {})}
        for rel, conteudo in arquivos.items():
            alvo = pasta.joinpath(*rel.split("/"))
            alvo.parent.mkdir(parents=True, exist_ok=True)
            alvo.write_bytes(conteudo if isinstance(conteudo, bytes) else conteudo.encode("utf-8"))
        return pasta

    def conferir(self, pasta: Path) -> dict:
        with como_windows():
            return plugins.conferir_pasta_do_plugin(pasta, NOME)

    def test_plugin_de_texto_passa_e_tem_manifesto(self):
        r = self.conferir(self.plugin())
        self.assertEqual(r["erros"], [])
        self.assertRegex(r["manifesto_sha256"], r"^[0-9a-f]{64}$")

    def test_comeco_de_executavel_recusa_pelo_conteudo(self):
        casos = (("skills/ola/rodar.md", b"#!/bin/sh\necho ficticio\n"), ("LICENSE", b"\x7fELF\x02\x01x"),
                 ("commands/x.md", b"MZ fict\xc3\xadcio\n"), ("skills/ola/referencias/guia.md", b"#!/usr/bin/env x\n"))
        for rel, dados in casos:
            with self.subTest(rel=rel):
                r = self.conferir(self.plugin({rel: dados}))
                self.assertTrue(any(e["campo"] == f"plugin {NOME}: {rel}" and "pelo conteúdo" in e["motivo"]
                                    and e.get("versao") == "1.7.11" for e in r["erros"]), r["erros"])
                self.assertIsNone(r["manifesto_sha256"])

    def test_cerquilha_e_sigla_no_meio_do_texto_nao_recusam(self):
        for dados in (b"# Titulo\n#!x\n", b"Texto com MZ e ELF no meio.\n", b"\xef\xbb\xbf# Guia\n"):
            with self.subTest(dados=dados):
                self.assertEqual(self.conferir(self.plugin({"skills/ola/referencias/guia.md": dados}))["erros"], [])

    def test_py_listado_na_ficha_segue_com_o_motivo_proprio_do_texto_do_py(self):
        # O `.py` que a ficha lista é conferido por `conferir_python` (a dica "tire a primeira linha #!", "ELF ou MZ"):
        # o motivo genérico do conteúdo não o troca (test_aberturas_scripts.py::test_texto_do_py_recusa_dentro_do_plugin
        # já exigia a dica no Windows). Fora da lista, o `.py` recusa pela extensão, como sempre.
        rel = "skills/ola/scripts/buscar.py"
        lista = [{"skill": "ola", "skill_md_sha256": "a" * 64, "scripts": [
            {"nome": "buscar", "caminho": rel, "sha256": "b" * 64, "modo": "sessao"}]}]
        for dados, trecho in ((b"#!/usr/bin/env python3\nx = 1\n", "tire a primeira linha #!"),
                              (b"MZ fict\xc3\xadcio\n", "ELF ou MZ"), (b"\x7fELF\x02", "ELF ou MZ")):
            with self.subTest(dados=dados[:6]):
                with como_windows():
                    r = plugins.conferir_pasta_do_plugin(self.plugin({rel: dados}), NOME, lista)
                motivos = [e["motivo"] for e in r["erros"] if e["campo"] == f"plugin {NOME}: {rel}"]
                self.assertTrue(any(trecho in m for m in motivos), motivos)
                self.assertFalse(any("pelo conteúdo" in m for m in motivos), motivos)

    def test_no_windows_a_montagem_nao_e_lida(self):
        with como_windows():  # o `bit_de_execucao_vale` falso levanta AssertionError se alguém o chamar
            self.assertEqual(plugins.conferir_pasta_do_plugin(self.plugin(), NOME)["erros"], [])


if __name__ == "__main__":
    unittest.main()
