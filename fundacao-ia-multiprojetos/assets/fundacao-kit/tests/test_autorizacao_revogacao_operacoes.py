"""Revogação entre a autorização inicial e o efeito final impede operações sensíveis."""

from __future__ import annotations

import json
from unittest import mock

from helpers import FoundationTestCase

from fundacao.core import catalogo, components, decisoes, escolhas_ferramentas as escolhas
from fundacao.core.auth import Policy, resource_project
from fundacao.core.contracts import AccessDenied
from fundacao.core.db import connect


class TestRevogacaoAntesDoEfeito(FoundationTestCase):
    def setUp(self):
        super().setUp()
        self.con2 = connect(self.root / "state" / "state.sqlite")

    def tearDown(self):
        self.con2.close()
        super().tearDown()

    def revogar_apos_require(self, quem: str, acao_conferida: str, acao_revogada: str, recurso: str):
        """Revoga por outra conexão assim que a conferência inicial indicada retorna autorizada."""
        original = Policy.require
        estado = {"revogada": False}

        def require_e_revoga(policy, principal, action, resource):
            resultado = original(policy, principal, action, resource)
            if (not estado["revogada"] and principal.principal_id == quem
                    and action == acao_conferida and resource == recurso):
                estado["revogada"] = True  # antes do revoke, para a autorização administrativa não recursar
                Policy(self.con2).revoke(self.admin, quem, recurso, acao_revogada)
            return resultado

        return mock.patch.object(Policy, "require", require_e_revoga), estado

    def eventos(self, tipo: str) -> int:
        return self.con.execute("SELECT COUNT(*) FROM event WHERE kind = ?", (tipo,)).fetchone()[0]

    def test_administrador_revogado_nao_publica_estado_do_componente(self):
        registro = self.root / "registry" / "components" / "source_manifest.json"
        antes, n_eventos = registro.read_bytes(), self.eventos("component_enabled")
        remendo, estado = self.revogar_apos_require("operador-lab", "admin", "admin", "foundation")
        with remendo, self.assertRaises(AccessDenied):
            components.set_enabled(self.root, self.con, self.admin, "source_manifest", True)
        self.assertTrue(estado["revogada"])
        self.assertEqual(registro.read_bytes(), antes)
        self.assertEqual(self.eventos("component_enabled"), n_eventos)

    def test_uso_revogado_nao_inicia_componente(self):
        codigo = self.root / "fundacao" / "components" / "sonda_revogacao.py"
        codigo.write_text("def run(request):\n    return {'iniciou': True}\n", encoding="utf-8")
        registro = self.root / "registry" / "components" / "sonda_revogacao.json"
        registro.write_text(json.dumps({
            "schema_version": "fundacao.component/1", "component_id": "sonda_revogacao", "version": "0.0.1",
            "kind": "tool", "enabled": True, "entrypoint": "fundacao.components.sonda_revogacao:run",
            "allowed_projects": ["juridico-lab"], "permissions": [], "timeout_seconds": 10,
        }), encoding="utf-8")
        recurso = resource_project("juridico-lab")
        remendo, estado = self.revogar_apos_require("operador-juridico", "read", "use", recurso)
        with (remendo, mock.patch("fundacao.core.processo.subprocess.Popen") as popen,
              self.assertRaises(AccessDenied)):
            components.dispatch(self.root, self.con, self.jur, "juridico-lab", "sonda_revogacao", {})
        self.assertTrue(estado["revogada"])
        popen.assert_not_called()
        self.assertEqual(components.dispatch_count(self.con, "sonda_revogacao", "executed"), 0)

    def test_escrita_revogada_nao_registra_escolha(self):
        recurso = resource_project("juridico-lab")
        remendo, estado = self.revogar_apos_require("operador-juridico", "write", "write", recurso)
        with remendo, self.assertRaises(AccessDenied):
            escolhas.escolher(catalogo.carregar(), self.con, self.root, self.jur, "juridico-lab", "superpowers",
                              "o projeto precisa deste método para desenvolver e depurar o código")
        self.assertTrue(estado["revogada"])
        self.assertEqual(self.eventos(escolhas.EV_ESCOLHIDA), 0)
        self.assertFalse((self.root / "projects" / "juridico-lab" / escolhas.ESPELHO).exists())

    def verificacao(self, *, sem_assinatura: bool = False) -> dict:
        return {
            "valida": True, "forca": "sem-assinatura" if sem_assinatura else "assinatura",
            "assinante": "operador-lab", "decisao_id": "dec-revogacao", "tipo": "aceite", "task_id": "tsk-fic",
            "sha256_decisao": "a" * 64, "entrega": {"caminho": "outputs/ficticia", "sha256": "b" * 64},
            "assinatura": {"impressao_digital": "SHA256:ficticia", "sha256_assinatura": "c" * 64},
        }

    def test_escrita_revogada_nao_registra_decisao(self):
        pasta = self.root / "projects" / "juridico-lab"
        recurso = resource_project("juridico-lab")
        remendo, estado = self.revogar_apos_require("operador-juridico", "write", "write", recurso)
        with remendo, self.assertRaises(AccessDenied):
            decisoes.registrar_decisao(self.con, self.jur, pasta, self.verificacao())
        self.assertTrue(estado["revogada"])
        self.assertEqual(self.eventos(decisoes.EVENTO_ASSINADA), 0)
        self.assertFalse((pasta / "decisoes" / decisoes.REGISTRO).exists())

    def test_aprovacao_revogada_nao_registra_decisao_sem_assinatura(self):
        pasta = self.root / "projects" / "juridico-lab"
        recurso = resource_project("juridico-lab")
        remendo, estado = self.revogar_apos_require("operador-lab", "approve", "approve", recurso)
        with remendo, self.assertRaises(AccessDenied):
            decisoes.registrar_decisao(self.con, self.admin, pasta, self.verificacao(sem_assinatura=True))
        self.assertTrue(estado["revogada"])
        self.assertEqual(self.eventos(decisoes.EVENTO_SEM_ASSINATURA), 0)
        self.assertFalse((pasta / "decisoes" / decisoes.REGISTRO).exists())
