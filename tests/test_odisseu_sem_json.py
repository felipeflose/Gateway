import json

import pytest

from gateway import db, odisseu, odisseu_portao

MOLDE = "ASSINATURA: x\nEXEMPLOS: x\nCASOS-LIMITE: x\nPASSOS: x\n"


def _desc(o_que, nao_faca="x"):
    return ("Pedido: x\nSpec: card\nNível: 1\nArquivos: a.py\nAceite: python3 -c 'import a'\n"
            f"O QUE: {o_que}\n{MOLDE}NÃO FAÇA: {nao_faca}\n")


@pytest.mark.parametrize("frase", [
    "contador de tentativas e histórico persistidos em arquivo JSON por card",
    "guardar o estado em data/estado.json",
    "o arquivo JSON guarda o contador do card",
])
def test_recusa_estado_em_arquivo_json(frase):
    assert "PostgreSQL" in odisseu_portao.estado_em_json(_desc(frase))


@pytest.mark.parametrize("frase", [
    "a rota devolve um JSON com o estado da fila",
    "ler o manifesto em gateway.app.json",
    "o contador fica no banco, sem arquivo JSON",
    "guardar o contador com db.kv_set",
])
def test_json_que_nao_e_estado_passa(frase):
    assert odisseu_portao.estado_em_json(_desc(frase)) == ""


def test_proibir_no_nao_faca_nao_conta():
    assert odisseu_portao.estado_em_json(_desc("usar o banco", "guardar estado em arquivo JSON")) == ""


def test_auditoria_reprova_e_o_prompt_leva_o_motivo(tmp_path):
    (tmp_path / "a.py").write_text("X = 1\n")
    db.execute("INSERT INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, ?, 'active', 0, 0)",
               ("demo", json.dumps({"sdlc": {"pasta": str(tmp_path)}, "jira_epic": "KAN-99"})))

    def auditar(o_que):
        return odisseu.auditar_card({"key": "KAN-1", "fields": {"summary": "x", "labels": ["demo"], "description": _desc(o_que)}})
    assert auditar("guardar o contador com db.kv_set")["pronto"] is True
    ruim = auditar("contador salvo em arquivo JSON por card")
    assert ruim["pronto"] is False
    assert "db.kv_get" in odisseu._prompt_ajuste(ruim, "a.py")
