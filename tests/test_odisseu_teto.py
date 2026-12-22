import json

from gateway import db, odisseu


def _issue(tmp_path, arquivos, labels=("demo", "sdlc")):
    for a in ("a.py", "b.py"):
        (tmp_path / a).write_text("X = 1\n")
    db.execute(
        "INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, ?, 'active', 0, 0)",
        ("demo", json.dumps({"sdlc": {"pasta": str(tmp_path)}, "jira_epic": "KAN-99"})),
    )
    return {"key": "KAN-77", "fields": {"summary": "Card", "labels": list(labels), "description": (
        f"Pedido: x\nSpec: card\nNível: 1\nArquivos: {arquivos}\nAceite: python3 -c 'import a'\n"
        "O QUE: soma\nASSINATURA: soma(a, b)\nEXEMPLOS: soma(1, 2)==3\nCASOS-LIMITE: zero\nPASSOS: ajustar\nNÃO FAÇA: quebrar\n")}}


def test_auditoria_usa_o_mesmo_teto_da_esteira(tmp_path):
    aud = odisseu.auditar_card(_issue(tmp_path, "a.py, b.py"))
    assert aud["pronto"] is False and any("fatiar" in p for p in aud["problemas"])
    assert odisseu.auditar_card(_issue(tmp_path, "a.py"))["pronto"] is True


def test_card_devolvido_pela_esteira_volta_para_o_odisseu(tmp_path):
    grande = _issue(tmp_path, "a.py, b.py")
    row = {"status": "ajustado", "tentativas": 1}
    assert odisseu._devolvido_pela_esteira(grande, row) is True
    assert odisseu._devolvido_pela_esteira(_issue(tmp_path, "a.py"), row) is False
    assert odisseu._devolvido_pela_esteira(_issue(tmp_path, "a.py, b.py", ("demo", "pronto-para-ia")), row) is False
    assert odisseu._devolvido_pela_esteira(grande, {"status": "ajustado", "tentativas": 3}) is False


def test_ciclo_reprocessa_o_devolvido(tmp_path):
    grande = _issue(tmp_path, "a.py, b.py")
    odisseu._salvar_card(card_key="KAN-77", app="demo", titulo="Card", nota_antes=50, nota_depois=100,
                         problemas=[], status="ajustado", resumo_acao="ok")

    class Jira:
        def buscar(self, jql):
            return [grande] if jql == odisseu.JQL_ENTRADA else []

        def __getattr__(self, nome):
            if nome == "buscar_todos":
                raise AttributeError(nome)
            return lambda *a, **k: "KAN-78"

    prompts = []

    def pedir(prompt, titulo, **k):
        if titulo.startswith("planejar"):
            return {"ok": True, "response": "{}"}
        prompts.append(prompt)
        return {"ok": True, "model": "m", "response": json.dumps(
            {"conseguiu": True, "resumo": "fatiado", "descricao_nova": _issue(tmp_path, "a.py")["fields"]["description"]})}

    r = odisseu.rodar_ciclo(jira=Jira(), pedir=pedir)
    assert [x["status"] for x in r["resultados"]] == ["ajustado"]
    assert "precisa fatiar" in prompts[0]
