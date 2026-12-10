"""Todo projeto guarda os dados no PostgreSQL do Mac (Felipe, 29/11/2026)."""
import os

import pytest

from gateway import bancos, cli, registry
from tests.conftest import manifest


def test_nome_do_banco():
    assert bancos.nome_do_banco({"name": "minha-app"}) == "minha_app_db"
    assert bancos.nome_do_banco({"name": "x", "database": {"name": "outro_db"}}) == "outro_db"
    assert bancos.nome_do_banco({"name": "x", "database": False}) is None


def test_manifesto_valida_database():
    registry.validate_manifest(manifest(database={"name": "demo_db"}))
    registry.validate_manifest(manifest(database=False))
    with pytest.raises(registry.ManifestError, match="database"):
        registry.validate_manifest(manifest(database={"name": "Demo-DB; drop"}))


def test_nome_invalido_nao_cria():
    with pytest.raises(ValueError):
        bancos.criar('x"; DROP DATABASE falador_db; --')


def test_check_sem_banco_reprova(monkeypatch):
    monkeypatch.setattr(bancos, "existe", lambda n: False)
    label, ok, detalhe = cli._check_banco({"name": "nova-app"})
    assert not ok and "gw db-create nova-app" in detalhe
    assert cli._check_banco({"name": "x", "database": False})[1] is True


@pytest.mark.skipif(not os.environ.get("GATEWAY_TEST_PG_URL"), reason="só com PostgreSQL de teste")
def test_cria_banco_de_verdade_e_confere():
    import psycopg2
    nome = "gw_teste_bancos_db"
    try:
        assert bancos.criar(nome) is True
        assert bancos.criar(nome) is False                  # repetir não quebra
        assert bancos.tabelas(nome) == 0
        assert cli._check_banco({"name": "x", "database": {"name": nome}})[1] is False   # sem tabela ainda
        c = psycopg2.connect(bancos.url(nome))
        c.autocommit = True
        c.cursor().execute("CREATE TABLE t (id int)")
        c.close()
        assert cli._check_banco({"name": "x", "database": {"name": nome}})[1] is True
    finally:
        c = bancos._admin()
        c.cursor().execute(f'DROP DATABASE IF EXISTS "{nome}"')
        c.close()
