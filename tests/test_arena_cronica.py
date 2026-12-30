"""A crônica do Coliseu conta o que está nos registros (Felipe, 30/12/2026)."""
import json
import time

from gateway import arena_prometeu, arena_provas, db


def _audit(ts, action, target):
    db.execute("INSERT INTO audit_events(ts, module, action, target, status) VALUES(?,?,?,?,'ok')",
               (ts, "ai", action, target))


def test_cronica_traz_lutas_quedas_e_nascimentos_em_ordem():
    agora = time.time()
    ids = [t["id"] for t in arena_provas.TAREFAS_FUNCAO["juiz_kpi"]]
    db.garantir_modelo("lutador:7b")
    db.execute("INSERT INTO prometeu_provas(model, funcao, nota_pct, detalhes, medido_em) VALUES(?,?,?,?,?)",
               ("lutador:7b", "juiz_kpi", 50, json.dumps([{"id": i, "ok": n % 2 == 0} for n, i in enumerate(ids)]), agora - 60))
    _audit(agora - 90, "model_pulled", "lutador:7b")
    for atraso in (30, 20, 10):                      # o mesmo modelo apagado em seguida conta uma vez
        _audit(agora - atraso, "model_deleted", "velho:3b")
    c = arena_prometeu.cronica()
    assert [(e["tipo"], e["modelo"]) for e in c] == [("nasce", "lutador:7b"), ("luta", "lutador:7b"), ("hades", "velho:3b")]
    luta = c[1]
    assert luta["funcao"] == "juiz_kpi" and len(luta["golpes"]) == len(ids)
    assert [g["ok"] for g in luta["golpes"]][:2] == [True, False] and luta["golpes"][0]["pede"] != ids[0]


def test_a_faxina_do_disco_nao_toma_o_lugar_dos_combates():
    agora = time.time()
    ids = [t["id"] for t in arena_provas.TAREFAS_FUNCAO["juiz_kpi"]]
    det = json.dumps([{"id": i, "ok": True} for i in ids])
    for n in range(14):
        db.garantir_modelo(f"g{n}:7b")
        db.execute("INSERT INTO prometeu_provas(model, funcao, nota_pct, detalhes, medido_em) VALUES(?,?,100,?,?)",
                   (f"g{n}:7b", "juiz_kpi", det, agora - 5000 - n))
        _audit(agora - n, "model_deleted", f"apagado{n}:3b")        # mais novos que qualquer combate
    tipos = [e["tipo"] for e in arena_prometeu.cronica()]
    assert tipos.count("luta") == 12 and tipos.count("hades") == 4
