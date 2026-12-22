"""Quíron ligado: o vigia de memória chama o freio, a ronda guarda histórico e travamento novo vira delegação."""
import threading

import pytest
from fastapi.testclient import TestClient

from gateway import ai_queue, atlas, db, macmem, main, quiron_memoria as qm, semideuses

AGORA = 1_800_000_000.0


@pytest.fixture(autouse=True)
def limpo(monkeypatch):
    qm.AVISOS.clear()
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=0: {
        "nivel": macmem.CRITICO, "nome": "crítico", "total_gb": 16.0, "livre_gb": 0.93, "swap_gb": 8.38, "wired_gb": 11.9})


def test_vigia_chama_o_quiron_quando_nada_foi_ejetado(monkeypatch):
    q = ai_queue.AIQueue(ollama_url="http://ollama.test:11434", start_worker=False)
    monkeypatch.setattr(ai_queue, "get_queue", lambda: q)
    monkeypatch.setattr(q, "aliviar_memoria", lambda: 0)
    monkeypatch.setattr(main.whatsapp, "notify_admin", lambda *a, **k: True)
    chamadas, pare = [], threading.Event()
    monkeypatch.setattr(qm, "agir", lambda fila, agora: chamadas.append(fila))

    def fim(_s):
        pare.set()
        raise SystemExit
    monkeypatch.setattr(main.time, "sleep", fim)
    threading.Thread(target=main._mem_loop, daemon=True).start()
    assert pare.wait(5)
    assert chamadas == [q]


def test_ronda_guarda_historico_com_teto(tmp_path):
    db.kv_set("quiron_memoria_hist", [{"quando": i, "valores": {"travamentos_7d": 0}} for i in range(400)])
    qm.ronda(AGORA, tmp_path)
    hist = db.kv_get("quiron_memoria_hist")
    assert len(hist) == 288
    assert hist[-1]["quando"] == AGORA and hist[-1]["valores"]["swap_gb"] == 8.38


def test_so_travamento_novo_vira_delegacao(tmp_path, monkeypatch):
    import os
    feitas = []
    monkeypatch.setattr(atlas, "criar_delegacao", lambda **k: feitas.append(k) or {"delegacao_id": "d1"})
    qm.ronda(AGORA, tmp_path)
    assert feitas == []
    p = tmp_path / "configd-2026-12-21-192323.ips"
    p.write_text("x")
    os.utime(p, (AGORA, AGORA))
    qm.ronda(AGORA + 600, tmp_path)
    qm.ronda(AGORA + 1200, tmp_path)
    assert len(feitas) == 1
    assert feitas[0]["alvo"] == "quiron:memoria" and feitas[0]["origem"] == "semideus" and feitas[0]["prioridade"] == "critica"


def test_primeira_ronda_nao_delega_travamento_antigo(tmp_path, monkeypatch):
    import os
    feitas = []
    monkeypatch.setattr(atlas, "criar_delegacao", lambda **k: feitas.append(k) or {"delegacao_id": "d1"})
    p = tmp_path / "WindowServer-2026-12-21.ips"
    p.write_text("x")
    os.utime(p, (AGORA, AGORA))
    qm.ronda(AGORA, tmp_path)
    assert feitas == []


def test_vigilancia_dos_semideuses_chama_a_ronda(monkeypatch):
    chamou = []
    monkeypatch.setattr(semideuses.odisseu, "_apps_com_sdlc", lambda: [])
    monkeypatch.setattr(qm, "ronda", lambda agora: chamou.append(agora))
    assert semideuses.rodar_vigilancia_semideuses()["ok"] is True
    assert len(chamou) == 1


def test_ronda_com_erro_nao_derruba_a_vigilancia(monkeypatch):
    monkeypatch.setattr(semideuses.odisseu, "_apps_com_sdlc", lambda: [])

    def quebra(agora):
        raise RuntimeError("x")
    monkeypatch.setattr(qm, "ronda", quebra)
    assert semideuses.rodar_vigilancia_semideuses()["ok"] is True


def test_rota_mostra_as_metricas():
    r = TestClient(main.app).get("/v1/quiron/memoria", headers={"Authorization": "Bearer admin-test"})
    assert r.status_code == 200
    d = r.json()
    assert [m["id"] for m in d["metricas"]][:3] == ["travamentos_7d", "critico_sem_alivio_24h", "swap_gb"]
    assert d["historico"] == []


def test_a_memoria_do_mac_passou_para_o_talos():
    assert "memória" in semideuses.SEMIDEUSES["mac-mini"]["dominio"]
    assert "Memória do Mac" not in semideuses.SEMIDEUSES["gateway"]["dominio"]
