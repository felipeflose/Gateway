from pathlib import Path

PAGINA = Path(__file__).resolve().parent.parent / "gateway/static/esteira.html"


def test_pagina_tem_botao_aplicar_so_para_aprovado():
    t = PAGINA.read_text()
    assert "async function aplicar(key)" in t and 'method: "POST"' in t
    assert "/aplicar`" in t and 'execucao.status === "aprovado"' in t
    assert t.count("setInterval(fetchStatus, 5000);") == 1
