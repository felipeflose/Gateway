"""O Prometeu baixa a arma leve antes das outras e os agentes podem usá-la."""
from gateway import ai_queue, arena_prometeu, panteao, prometeu, prometeu_leve


def test_baixa_a_arma_leve_primeiro(monkeypatch):
    monkeypatch.setattr(prometeu_leve, "atual", lambda: "bom:1.7b")
    monkeypatch.setattr(prometeu, "nao_baixar", lambda m, i: None)
    monkeypatch.setattr(ai_queue, "nao_rodam", lambda: {})
    monkeypatch.setattr(arena_prometeu, "campeoes_por_funcao", lambda **k: {})
    monkeypatch.setattr(arena_prometeu, "tem_todas_as_provas", lambda m: True)
    monkeypatch.setattr(panteao, "registrar_acao", lambda **k: {})
    pedidos = []
    prometeu.garantir_arsenal_autonomo(instalados_override=[], baixando_override=[], avaliar_fn=lambda m: None,
                                       instalar_fn=lambda m, **k: pedidos.append(m) or {"ok": True, "status": "requisitada"})
    assert pedidos == ["bom:1.7b"]


def test_os_agentes_podem_usar_o_1_7b():
    assert prometeu._eh_candidato_guardiao("qwen3:1.7b")
    assert not prometeu._eh_candidato_guardiao("qwen2.5:0.5b")
    assert not prometeu._eh_candidato_guardiao("nomic-embed-text:latest")
