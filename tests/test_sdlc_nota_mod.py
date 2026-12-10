import time

from gateway import db, sdlc_nota

AGORA = time.time()


def _p(parte, ok, volta=1, seg=60, copiado=False, spec="a", dias=0):
    return {"parte": parte, "ok": ok, "volta": volta, "segundos": seg, "copiado": copiado, "spec": spec,
            "modelo": "m", "quando": AGORA - dias * 86400}


def test_nota_dez_quando_tudo_bate_a_meta():
    n = sdlc_nota.nota([_p(1, True), _p(2, True)], agora=AGORA)
    assert n["valor"] == 10.0 and n["pior"] is None
    assert [i["nome"] for i in n["itens"]] == ["primeira_volta", "falhas_claude", "tempo_em_falha", "codigo_do_modelo"]
    assert all(i["ok"] for i in n["itens"])


def test_nota_mostra_o_pior():
    partes = [_p(1, False, seg=240, spec="a"), _p(1, True, spec="b"), _p(2, True, copiado=True), _p(3, True, volta=2)]
    n = sdlc_nota.nota(partes, agora=AGORA)
    it = {i["nome"]: i for i in n["itens"]}
    assert it["primeira_volta"]["valor"] == 50 and it["primeira_volta"]["nota"] == 5.0
    assert it["falhas_claude"]["valor"] == 1 and it["falhas_claude"]["nota"] == 8.0
    assert it["tempo_em_falha"]["valor"] == 57 and it["tempo_em_falha"]["nota"] == 4.3
    assert it["codigo_do_modelo"]["valor"] == 67 and it["codigo_do_modelo"]["nota"] == 6.7
    assert n["valor"] == 6.0 and n["pior"] == "tempo_em_falha"
    assert not it["primeira_volta"]["ok"] and it["primeira_volta"]["meta"] == ">= 80%"


def test_so_os_ultimos_sete_dias():
    n = sdlc_nota.nota([_p(1, False, dias=8), _p(2, True)], agora=AGORA)
    assert n["valor"] == 10.0


def test_sem_dados():
    n = sdlc_nota.nota([], agora=AGORA)
    assert n["valor"] is None and n["pior"] is None and all(i["nota"] is None for i in n["itens"])


def test_guardar_uma_nota_por_dia():
    m = {"nota": sdlc_nota.nota([_p(1, True)], agora=AGORA)}
    assert sdlc_nota.guardar(m) is m
    sdlc_nota.guardar(m)
    h = db.kv_get("sdlc_nota_hist")
    assert len(h) == 1 and h[0]["valor"] == 10.0 and h[0]["pior"] is None and len(h[0]["dia"]) == 10
