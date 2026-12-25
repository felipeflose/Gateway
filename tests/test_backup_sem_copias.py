"""O backup diário não dumped as cópias de QA/dev: em 25/12 03:32 o backup da prod tentou gateway_qa_db
(e erro `backup_postgres: gateway_qa_db` no Tártaro). Mesma regra de dba.bancos: cópias ficam fora."""
import os

from gateway import backup


def test_bancos_exclui_as_copias_de_qa_e_dev(monkeypatch):
    monkeypatch.setenv("GATEWAY_AMBIENTE", "prod")
    monkeypatch.setattr(backup, "_listar_bancos", lambda: [
        "gateway_db", "gateway_qa_db", "gateway_dev_db", "gateway_test", "falador_db", "postgres", "template1"])
    assert backup.bancos() == ["falador_db", "gateway_db"]


def test_bancos_no_qa_nao_inclui_a_propria_copia(monkeypatch):
    # no QA, gateway_qa_db é o banco do ambiente (não "cópia"), mas o backup só roda na prod de qualquer forma;
    # aqui só se garante que a regra não explode e segue a mesma lista do dba
    monkeypatch.setenv("GATEWAY_AMBIENTE", "qa")
    monkeypatch.setattr(backup, "_listar_bancos", lambda: ["gateway_db", "gateway_qa_db", "gateway_dev_db"])
    assert backup.bancos() == ["gateway_db", "gateway_qa_db"]