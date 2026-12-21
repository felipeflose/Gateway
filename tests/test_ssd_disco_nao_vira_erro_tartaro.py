"""21/12/2026 (Tártaro, família ssd_disco de core/hestia): faxina que não atinge o alvo é aviso do Mac, não erro do Gateway,
e rajadas concorrentes de download/ronda não podem martelar o disco nem o Tártaro."""
import threading
import time

import httpx

from gateway import ai_queue, arena_prometeu, audit, cerbero, disco, hestia, prometeu, tartaro


def _erros_ssd_core():
    return [e for e in tartaro.listar_erros(categoria="ssd_disco") if e["origem"] == "core"]


def test_garantir_abaixo_do_alvo_registra_warn_e_throttla_vigia(monkeypatch, tmp_path):
    monkeypatch.setenv("GATEWAY_DISK_JANITOR", "1")
    home = tmp_path / "home"
    (home / "Library/Caches/Google").mkdir(parents=True)
    (home / "Library/Caches/Google/tmp.bin").write_bytes(b"x" * 1024)
    drive = tmp_path / "drive"
    drive.mkdir()
    monkeypatch.setattr(disco, "HOME", home)
    monkeypatch.setattr(disco, "OLLAMA", tmp_path / "ollama")
    monkeypatch.setattr(disco, "drive_raiz", lambda: drive)
    monkeypatch.setattr(disco, "_caches", lambda: 1024)  # < 0.3 GB, antes virava "caches: 0.0 GB" e furava a trava

    livre = {"gb": 17.2}
    monkeypatch.setattr(disco, "livre_gb", lambda: livre["gb"])

    r1 = disco.garantir(25.0, None, pode_apagar_modelo=False, motivo="vigia")
    # Mesmo com oscilação < 2 GB e cache minúsculo limpo de novo, segunda chamada na mesma hora não repete audit
    livre["gb"] = 18.0
    (home / "Library/Caches/Google/tmp.bin").write_bytes(b"y" * 2048)
    r2 = disco.garantir(25.0, None, pode_apagar_modelo=False, motivo="vigia")

    assert r1["ok"] is False and r2["ok"] is False
    assert _erros_ssd_core() == []
    evs = [e for e in audit.list_events(module="core") if e["action"] == "disk_cleanup"]
    assert len(evs) == 1 and evs[0]["status"] == "warn" and evs[0]["target"] == "vigia"


def test_ai_queue_pull_concorrente_serializa_ssd_cooldown_e_compartilha_piso(monkeypatch):
    monkeypatch.setenv("GATEWAY_DISK_JANITOR", "1")
    q = ai_queue.AIQueue(ollama_url="http://ollama.test:11434", start_worker=False)
    q._http = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, json={"version": "0.21.2"})))
    monkeypatch.setattr(hestia, "espaco_modelos_ollama", lambda: {"externo": False})
    monkeypatch.setattr(ai_queue.shutil, "disk_usage", lambda p: type("U", (), {"free": int(17.2 * 1024**3)})())

    chamadas = []

    def fake_garantir(precisa_gb, _q=None, motivo=""):
        time.sleep(0.03)
        chamadas.append(motivo)
        return {"ok": False, "livre_gb": 17.2, "antes_gb": 17.2, "feito": []}

    monkeypatch.setattr(disco, "garantir_download", fake_garantir)

    res = []
    threads = [threading.Thread(target=lambda: res.append(q.pull("qwen2.5:3b"))) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(res) == 6 and all(ok is False for ok, _ in res)
    assert len(chamadas) == 1  # todas as threads concorrentes entraram no mesmo cooldown sem martelar disco
    # Modelo ainda maior no mesmo SSD cheio aproveita o piso falho sem rodar nova faxina
    ok_maior, why_maior = q.pull("qwen2.5vl:7b")
    assert ok_maior is False and "cooldown" in why_maior
    assert len(chamadas) == 1
    assert _erros_ssd_core() == []


def test_cerbero_e_prometeu_evitam_rajada_e_cooldown_ai_queue_nao_ejeta_ram(monkeypatch):
    cerbero._COOLDOWN_PULL_FALHA.clear()
    with cerbero._INSTALANDO_LOCK:
        cerbero._INSTALANDO_ARMAS.clear()

    q = ai_queue.AIQueue(ollama_url="http://ollama.test:11434", start_worker=False)
    q._ssd_pull_fail["qwen2.5:3b"] = (time.time(), 17.2)
    q._ssd_pull_fail_alvo = (time.time(), 17.2, 22.9)
    monkeypatch.setattr(ai_queue, "get_queue", lambda: q)
    monkeypatch.setattr(ai_queue.shutil, "disk_usage", lambda p: type("U", (), {"free": int(17.2 * 1024**3)})())
    monkeypatch.setattr(hestia, "garantir_espaco_para_arma", lambda mod, tam, **kw: {"ok": True, "detalhe": "17.2 GB >= 15.0 GB"})

    ejetou = []
    monkeypatch.setattr(q, "aliviar_memoria", lambda: ejetou.append(1) or 0)

    r = cerbero.preparar_e_instalar_arma("qwen2.5:3b", instalados_override=[], sincrono=False)
    assert r["ok"] is False and r["status"] == "sem_espaco_ssd"
    assert ejetou == []  # não ejeta RAM se a fila já está em cooldown de SSD
    assert "qwen2.5:3b" in cerbero._COOLDOWN_PULL_FALHA
    assert _erros_ssd_core() == []

    # Rajada concorrente no Cérbero para o mesmo modelo não dispara threads duplicadas nem martela Héstia/disco
    cerbero._COOLDOWN_PULL_FALHA.clear()
    q._ssd_pull_fail.clear()
    q._ssd_pull_fail_alvo = (0.0, 0.0, 0.0)
    chamadas_h = []

    def fake_hestia_lenta(mod, tam):
        chamadas_h.append(mod)
        time.sleep(0.05)
        return {"ok": False, "detalhe": "SSD em 10.0 GB"}

    monkeypatch.setattr(hestia, "garantir_espaco_para_arma", fake_hestia_lenta)
    res_bg = []
    ts = [threading.Thread(target=lambda: res_bg.append(cerbero.preparar_e_instalar_arma("qwen2.5:0.5b", instalados_override=[], sincrono=False))) for _ in range(5)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert len(chamadas_h) == 1
    assert len(res_bg) == 5

    # Quando uma arma entra em preparação em background, Prometeu não dispara 25 threads repetidas
    with cerbero._INSTALANDO_LOCK:
        cerbero._INSTALANDO_ARMAS.add("qwen2.5:0.5b")
    try:
        monkeypatch.setattr(arena_prometeu, "campeoes_por_funcao", lambda **kw: {})
        r_prom = prometeu.garantir_arsenal_autonomo(instalados_override=[])
        assert r_prom["status"] == "download_em_andamento"
        assert "qwen2.5:0.5b" in r_prom["baixando"]
    finally:
        with cerbero._INSTALANDO_LOCK:
            cerbero._INSTALANDO_ARMAS.clear()
        cerbero._COOLDOWN_PULL_FALHA.clear()


def test_hestia_rodar_ciclo_throttla_limpeza_em_chamadas_seguidas(monkeypatch):
    monkeypatch.setattr(hestia, "_ULT_LIMPEZA_SSD_TS", 0.0)
    monkeypatch.setattr(hestia, "coletar_saude", lambda: {
        "ssd_livre_gb": 17.2, "ssd_total_gb": 228.0, "ssd_uso_pct": 92.5,
        "pg_total_mb": 200.0, "bancos": [], "ultimo_backup": None,
    })
    chamadas = []
    monkeypatch.setattr(disco, "garantir", lambda *a, **k: chamadas.append(1) or {"ok": False, "livre_gb": 17.2, "feito": []})
    monkeypatch.setattr(hestia.shutil, "disk_usage", lambda p: type("U", (), {"free": int(17.2 * 1024**3)})())

    hestia.rodar_ciclo()
    hestia.rodar_ciclo()
    assert len(chamadas) == 1
