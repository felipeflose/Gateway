"""As métricas do painel têm que refletir o trabalho de verdade: card por card, com a fila e o ritmo."""
import time
from pathlib import Path

from gateway import db, sdlc_painel, sdlc_parte

AGORA = time.time()


def _ex(key, status, voltas=1, segundos=600, motivo=""):
    return {"key": key, "app": "demo", "status": status, "voltas": voltas, "motivo": motivo,
            "inicio": AGORA - segundos, "fim": AGORA}


def _p(parte=1, alvo=None, ok=True, volta=1, segundos=60, spec="a", modelo="m", copiado=False, dias=0):
    p = {"parte": parte, "ok": ok, "volta": volta, "segundos": segundos, "spec": spec, "modelo": modelo,
         "copiado": copiado, "quando": AGORA - dias * 86400}
    if alvo:
        p["alvo"] = alvo
    return p


def test_culpa_nao_mistura_cards_diferentes():
    partes = [_p(alvo="KAN-1", ok=False, spec="aaa"), _p(alvo="KAN-2", ok=True, spec="bbb")]
    # a falha do KAN-1 segue em aberto; o sucesso do KAN-2 não é "a mesma parte que passou depois"
    assert sdlc_painel._culpa(partes, "parte") == (0, 0, 1)


def test_culpa_dentro_do_mesmo_card():
    mudou = [_p(alvo="KAN-1", ok=False, spec="aaa"), _p(alvo="KAN-1", ok=True, spec="bbb")]
    igual = [_p(alvo="KAN-2", ok=False, spec="ccc"), _p(alvo="KAN-2", ok=True, spec="ccc")]
    assert sdlc_painel._culpa(mudou, "parte") == (0, 1, 0)   # a spec mudou antes de passar: do Claude
    assert sdlc_painel._culpa(igual, "parte") == (1, 0, 0)   # mesma spec: o modelo tentou de novo e passou


def test_por_modelo_tem_taxa_e_tempo():
    partes = [_p(modelo="7b", ok=True, volta=1, segundos=120),
              _p(modelo="7b", ok=True, volta=2, segundos=60),
              _p(modelo="7b", ok=False, segundos=180),
              _p(modelo="14b", ok=True, volta=1, segundos=300)]
    t = sdlc_painel._por_modelo(partes)
    assert t["7b"] == {"rodadas": 3, "ok": 2, "falhas": 1, "ok_pct": 67, "primeira_volta_pct": 33,
                       "minutos": 6.0, "segundos_medio": 120}
    assert t["14b"]["ok_pct"] == 100 and t["14b"]["minutos"] == 5.0


def test_cards_tem_status_retrabalho_ritmo_e_custo():
    ex = [_ex("K1", "aplicado", voltas=1, segundos=600), _ex("K2", "aprovado", voltas=3, segundos=1200),
          _ex("K3", "falhou", voltas=2, segundos=1000), {"key": "K4", "status": "rodando", "voltas": 0}]
    m = sdlc_painel._metricas(ex, [])
    assert m["cards"] == 3 and m["cards_por_status"] == {"aplicado": 1, "aprovado": 1, "falhou": 1, "rodando": 1}
    assert m["cards_voltas_media"] == 2.0
    assert m["cards_retrabalho_pct"] == 50
    assert m["cards_minutos_aprovado"] == 15.0
    assert m["roi"]["minutos_por_card_aprovado"] == 15.0
    hoje = m["cards_por_dia"][-1]
    assert len(m["cards_por_dia"]) == 7 and hoje["cards"] == 3 and hoje["aprovados"] == 2


def test_metricas_vazias_nao_quebram():
    m = sdlc_painel._metricas([], [])
    assert m["cards_voltas_media"] is None and m["cards_retrabalho_pct"] is None
    assert m["cards_por_dia"] and m["cards_por_dia"][-1]["cards"] == 0
    assert m["roi"]["minutos_por_card_aprovado"] is None


def test_fila_mede_a_fila_e_cada_modelo():
    db.garantir_modelo("qwen2.5-coder:7b")
    db.execute("INSERT INTO ai_tasks(task_id, category, model, status, created_at, started_at, finished_at) "
               "VALUES(?, 'sdlc', ?, ?, ?, ?, ?)",
               ("t1", "qwen2.5-coder:7b", "completed", AGORA - 100, AGORA - 90, AGORA - 40))
    db.execute("INSERT INTO ai_tasks(task_id, category, model, status, created_at, started_at, finished_at) "
               "VALUES(?, 'sdlc', ?, ?, ?, ?, ?)",
               ("t2", "qwen2.5-coder:7b", "failed", AGORA - 80, AGORA - 60, AGORA - 20))
    db.execute("INSERT INTO ai_tasks(task_id, category, model, status, created_at) VALUES(?, 'sdlc', ?, ?, ?)",
               ("t3", "qwen2.5-coder:7b", "queued", AGORA - 10))
    db.execute("INSERT INTO ai_tasks(task_id, category, model, status, created_at, started_at) "
               "VALUES(?, 'sdlc', ?, ?, ?, ?)", ("t4", "qwen2.5-coder:7b", "running", AGORA - 5, AGORA - 5))
    f = sdlc_painel._fila()
    assert f["na_fila"] == 1 and f["rodando"] == 1
    assert f["chamadas_7d"] == 4 and f["falhas_7d"] == 1 and f["falhas_7d_pct"] == 25
    m = f["por_modelo"]["qwen2.5-coder:7b"]
    assert m["chamadas"] == 4 and m["falhas"] == 1 and m["espera_s"] > 0 and m["segundos_medio"] > 0


def test_registrar_tentativa_guarda_o_card_e_a_spec():
    sdlc_parte.registrar_tentativa("KAN-9", "qwen2.5-coder:7b", "pleno", 2, True, 12.6, "spec do card")
    p = db.kv_get("sdlc_partes")[-1]
    assert p["alvo"] == "KAN-9" and p["estilo"] == "livre" and p["parte"] == 1 and p["ok"] is True
    assert p["segundos"] == 13 and len(p["spec"]) == 12 and p["copiado"] is False


def test_estado_entrega_fila_e_historico_da_nota():
    e = sdlc_painel._estado()
    assert "fila" in e["metricas"] and "nota_hist" in e
    assert "por_modelo" in e["metricas"] and "cards_por_dia" in e["metricas"]


def test_nota_diz_a_amostra_e_a_confianca():
    partes = [_p(1, ok=True), _p(2, ok=False), _p(2, ok=True, spec="b")]
    n = sdlc_painel._nota(partes, agora=AGORA)
    assert n["amostra"] == 3 and n["confianca"] == "baixa"
    it = {i["nome"]: i for i in n["itens"]}
    assert it["falhas_claude"]["valor"] == 1 and it["falhas_claude"]["por_100"] == 33


def test_o_painel_mostra_as_metricas_novas():
    html = (Path(__file__).resolve().parent.parent / "gateway/panel.html").read_text()
    for txt in ("Cards aprovados", "Na primeira volta", "Tempo médio por card", "Partes ok",
                "ROI da esteira", "Nota da esteira", "Modelos trabalhando",
                "Modelo × estilo da spec", "Partes entregues por modelo", "doraBloco",
                "graficoPerformanceCards", "Performance de cards — Modelos locais × agy",
                "blocoRoiESolicitantes", "Ranking de Solicitantes", "ROI Esperado", "ROI Conquistado",
                "Por min (1h)", "por_minuto", "<th>Pedidos</th>", "<th>Executados</th>",
                "Como é calculado o ROI Esperado", "Como é calculado o ROI Conquistado",
                "🎯 ROI Esperado (", "⭐ ROI Conquistado ("):
        assert txt in html
