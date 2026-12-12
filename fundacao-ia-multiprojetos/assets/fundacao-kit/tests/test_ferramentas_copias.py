"""Cópias de texto do catálogo de ferramentas (1.7.14; DESENHO-CATALOGO-1.7.14-v2 §4, A-08, A-10, R54).

`fundacao/dados/ferramentas/<id>/` é um plugin pronto, só de Markdown: `.claude-plugin/plugin.json` escrito pela fundação e
`skills/<s>/SKILL.modelo.md` (o pacote da skill só pode ter um `SKILL.md`, CEN-11). O catálogo guarda o
`manifesto_do_pacote_sha256` de cada cópia: o `sha256_do_manifesto` de todos os arquivos dela, exceto o `ORIGEM.json`. O
`ORIGEM.json` diz de onde veio cada arquivo (SHA-1 do blob do Git no commit fixado, SHA-256 e bytes do armazenado) e o que
saiu e por quê. Aqui: o hash do catálogo é o da cópia (e muda se um byte muda), o `ORIGEM.json` bate com os arquivos, o
blob de cada arquivo é o do commit, e a cópia não tem nada além de Markdown, licença e manifesto."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from fundacao.core import catalogo
from fundacao.core.aberturas_plugins import sha256_do_manifesto

KIT = Path(catalogo.CAMINHO_PADRAO).parent  # fundacao/dados
FERR = KIT / "ferramentas"
GERADO = {"ORIGEM.json", ".claude-plugin/plugin.json"}
COPIAS = ("cloudflare-skills", "security-audit-skill", "superpowers")


def arquivos(pasta: Path) -> dict:
    return {p.relative_to(pasta).as_posix(): p.read_bytes() for p in sorted(pasta.rglob("*")) if p.is_file()}


def manifesto(conteudo: dict) -> str:
    return sha256_do_manifesto([{"caminho": c, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}
                                for c, b in conteudo.items() if c != "ORIGEM.json"])


def blob_git(b: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()  # noqa: S324 (identificador do Git, não segurança)


class TestCopiasDeTexto(unittest.TestCase):
    def setUp(self):
        self.cat = catalogo.carregar()
        self.por_id = {t["id"]: t for t in self.cat["ferramentas"]}

    def test_so_as_tres_copias_e_cada_uma_no_catalogo_com_o_caminho_certo(self):
        self.assertEqual(sorted(p.name for p in FERR.iterdir()), list(COPIAS))
        com_copia = {t["id"]: [i["copia"] for i in t["itens"] if i["copia"]] for t in self.cat["ferramentas"]}
        self.assertEqual(sorted(k for k, v in com_copia.items() if v), list(COPIAS))
        for tid in COPIAS:
            (c,) = com_copia[tid]
            self.assertEqual(c["caminho"], f"dados/ferramentas/{tid}")

    def test_manifesto_do_catalogo_e_o_da_copia(self):
        for tid in COPIAS:
            with self.subTest(tid=tid):
                (c,) = [i["copia"] for i in self.por_id[tid]["itens"] if i["copia"]]
                self.assertEqual(c["manifesto_do_pacote_sha256"], manifesto(arquivos(FERR / tid)))

    def test_um_byte_trocado_muda_o_hash_e_o_origem_json_fica_fora_dele(self):
        pasta = Path(tempfile.mkdtemp(prefix="copia-adulterada-"))
        self.addCleanup(shutil.rmtree, pasta, True)
        alvo = pasta / "superpowers"
        shutil.copytree(FERR / "superpowers", alvo)
        antes = manifesto(arquivos(alvo))
        (alvo / "ORIGEM.json").write_bytes((alvo / "ORIGEM.json").read_bytes() + b" ")
        self.assertEqual(manifesto(arquivos(alvo)), antes)
        skill = next((alvo / "skills").rglob("SKILL.modelo.md"))
        skill.write_bytes(skill.read_bytes() + b"\n")
        self.assertNotEqual(manifesto(arquivos(alvo)), antes)
        (alvo / "skills" / "extra.md").write_bytes(b"# extra\n")
        self.assertNotEqual(manifesto(arquivos(alvo)), antes)

    def test_origem_json_bate_com_os_arquivos_e_com_o_commit_do_catalogo(self):
        for tid in COPIAS:
            with self.subTest(tid=tid):
                dados = arquivos(FERR / tid)
                o = json.loads(dados["ORIGEM.json"].decode("utf-8"))
                t = self.por_id[tid]["origem"]
                self.assertEqual((o["schema_version"], o["id"]), ("fundacao.origem_de_copia/1", tid))
                self.assertEqual((o["commit"], o["etiqueta"], o["licenca"]), (t["commit"], t["etiqueta"], t["licenca"]))
                self.assertEqual("https://github.com/" + o["repositorio"], t["repositorio"])
                self.assertRegex(o["commit"], r"^[0-9a-f]{40}$")
                listados = {a["caminho"]: a for a in o["arquivos"]}
                self.assertEqual(len(listados), len(o["arquivos"]))
                self.assertEqual(o["arquivos_total"], len(listados))
                self.assertEqual(set(dados) - GERADO, set(listados))  # nada a mais, nada a menos
                for caminho, a in listados.items():
                    b = dados[caminho]
                    self.assertEqual((a["bytes"], a["sha256"]), (len(b), hashlib.sha256(b).hexdigest()), caminho)
                    # o arquivo é o do commit fixado: o único retoque permitido é o nome SKILL.md -> SKILL.modelo.md
                    self.assertEqual(a["blob_sha1"], blob_git(b), caminho)
                    esperado = caminho.replace("SKILL.modelo.md", "SKILL.md")
                    self.assertEqual(a["origem"], esperado, caminho)
                for r in o["removidos"]:  # o que saiu tem motivo e não está na cópia
                    self.assertTrue(len(r["motivo"]) >= 10 and not any(c.startswith(r["caminho"]) for c in dados), r)
                for c in o["citam_removidos"]:  # a skill que cita o que saiu é de arquivo que ficou
                    self.assertIn(c["em"], listados)

    def test_so_markdown_licenca_e_manifesto_sem_executavel_e_sem_skill_md(self):
        for tid in COPIAS:
            with self.subTest(tid=tid):
                dados = arquivos(FERR / tid)
                for caminho in dados:
                    nome = caminho.rsplit("/", 1)[-1]
                    self.assertTrue(nome.endswith(".md") or nome in ("LICENSE", "plugin.json", "ORIGEM.json"), caminho)
                    self.assertNotEqual(nome, "SKILL.md", caminho)  # CEN-11: o pacote só pode ter um SKILL.md
                self.assertTrue(all(c.startswith("skills/") or c in GERADO | {"LICENSE"} for c in dados))
                modelos = [c for c in dados if c.endswith("/SKILL.modelo.md")]
                self.assertTrue(modelos)
                for c in modelos:  # uma por skill, na pasta da skill
                    self.assertRegex(c, r"^skills/[a-z0-9-]+/SKILL\.modelo\.md$")
                for caminho, b in dados.items():
                    self.assertFalse(b.startswith(b"\xef\xbb\xbf"), caminho)
                    self.assertNotIn(b"\x00", b, caminho)

    def test_plugin_json_so_com_os_campos_que_o_plugin_candidato_aceita(self):
        for tid in COPIAS:
            with self.subTest(tid=tid):
                p = json.loads((FERR / tid / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
                self.assertLessEqual(set(p), {"name", "version", "description", "author"})
                self.assertEqual(p["name"], tid)
                self.assertRegex(p["version"], r"^\d+\.\d+\.\d+(?:-[0-9a-z.]+)?$")
                self.assertFalse(re.search(r"[\x00-\x1f]", p["description"]))
                self.assertLessEqual(len(p["description"]), 300)

    def test_o_aviso_da_licenca_viaja_com_a_copia(self):
        for tid, inicio, spdx in (("superpowers", "MIT License", "MIT"), ("security-audit-skill", "MIT License", "MIT"),
                                  ("cloudflare-skills", "Apache License", "Apache-2.0")):
            with self.subTest(tid=tid):
                texto = (FERR / tid / "LICENSE").read_text(encoding="utf-8").strip()
                self.assertTrue(texto.startswith(inicio))
                self.assertEqual(self.por_id[tid]["origem"]["licenca"], spdx)


if __name__ == "__main__":
    unittest.main()
