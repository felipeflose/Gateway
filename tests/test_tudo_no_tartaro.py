"""17/12/2026 (Felipe): agente pede a LLM ao Prometeu; Nêmesis captura tudo; todo erro chega ao Tártaro."""
import time

from fastapi.testclient import TestClient

from gateway import arena_prometeu, audit, config, db, main, nemesis, sdlc_laco, sdlc_parte, tartaro


def _erros(origem=None):
    return [r for r in db.query("SELECT * FROM tartaro_erros") if origem in (None, r["origem"])]


def test_erro_de_fora_da_fila_cai_no_tartaro():
    audit.record("cerbero", "ronda_erro", status="erro", error="tuple index out of range")
    audit.record("catalog", "om_write", kind="PUT", status="error", error="OpenMetadata indisponível (ReadTimeout)")
    audit.record("core", "disk_cleanup", status="error", error="9.9 → 9.6 GB livres (alvo 10); caches: 0.2 GB")
    por = {r["origem"]: r for r in _erros()}
    assert "tuple index out of range" in por["cerbero"]["motivo"] and por["cerbero"]["agente"] == "cerbero"
    assert por["catalog"]["agente"] == "mnemosine"
    assert por["core"]["categoria_erro"] == "ssd_disco" and por["core"]["agente"] == "hestia"


def test_mesmo_erro_com_numero_diferente_vira_uma_linha_so():
    for livre in ("9.9", "9.8", "9.7"):
        audit.record("core", "disk_cleanup", status="error", error=f"{livre} GB livres (alvo 10)")
    (e,) = _erros("core")
    assert e["ocorrencias"] == 3 and "9.7" in e["motivo"]


def test_o_que_nao_e_erro_ou_ja_foi_registrado_nao_entra():
    audit.record("ai", "executed", status="completed")
    audit.record("ai", "model_delete_denied", status="denied", error="modelo base protegido")   # proteção funcionando
    audit.record("ai", "failed", status="failed", error="timed out")             # a fila já registra com a ficha completa
    audit.record("hermes", "envio", kind="erro", status="erro")                  # o Panteão já registra
    audit.record("http", "GET /favicon.ico", kind="404", status="error", error="HTTP 404")
    audit.record("ai", "cancelled", error="cancelada")
    assert _erros() == []


def test_pedido_recusado_e_tarefa_travada_contam_como_erro():
    audit.record("ai", "denied_too_long", target="phi4:14b", status="denied", error="~9000 tokens > 4096")
    audit.record("ai", "cancelled", error="Cérbero: tarefa travada sem progresso há 24 min")
    assert len(_erros("ai")) == 2


def test_tartaro_fora_do_ar_nao_derruba_a_auditoria(monkeypatch):
    def quebra(**_):
        raise RuntimeError("tártaro fora do ar")
    monkeypatch.setattr(tartaro, "registrar_erro", quebra)
    audit.record("core", "backup_postgres", status="error", error="pilulas_db")
    assert db.one("SELECT COUNT(*) AS n FROM audit_events")["n"] == 1


def _tarefa(tid, status, erro, quando):
    db.garantir_modelo("phi4:14b")
    db.execute("INSERT INTO ai_tasks(task_id,category,title,model,kind,status,error,created_at,finished_at) "
               "VALUES(?,?,?,?,?,?,?,?,?)", (tid, "odisseu", "x", "phi4:14b", "generate", status, erro, quando, quando))


def test_nemesis_acha_o_que_escapou_e_nao_conta_duas_vezes():
    now = time.time()
    _tarefa("a", "failed", "timed out", now)
    _tarefa("b", "cancelled", "Cérbero: tarefa zumbi (>30 min)", now)
    _tarefa("c", "cancelled", "Cérbero: tarefa zumbi (>30 min)", now)
    _tarefa("d", "cancelled", "Cérbero: tarefa duplicada", now)      # não é erro
    _tarefa("e", "completed", None, now)
    assert nemesis.conferir_tartaro(agora=now) == 2
    assert {r["erro_bruto"]: r["ocorrencias"] for r in _erros("ai_queue")} == {
        "timed out": 1, "Cérbero: tarefa zumbi (>30 min)": 2}
    assert nemesis.conferir_tartaro(agora=now) == 0
    assert sum(r["ocorrencias"] for r in _erros("ai_queue")) == 3


def test_nemesis_recupera_erro_da_auditoria_que_o_tartaro_perdeu(monkeypatch):
    real = tartaro.registrar_erro
    monkeypatch.setattr(tartaro, "registrar_erro", lambda **_: 1 / 0)
    audit.record("jira", "failed", status="error", error="cota esgotada")
    monkeypatch.setattr(tartaro, "registrar_erro", real)
    assert nemesis.conferir_tartaro() == 1 and _erros("jira")[0]["agente"] == "odisseu"
    assert nemesis.conferir_tartaro() == 0


def _placar(monkeypatch, *modelos):
    monkeypatch.setattr(arena_prometeu, "_placar_unificado", lambda **_: [
        {"model": m, "size_gb": gb, "instalado": inst, "aptidao": "liberado",
         "funcoes": {"codigo_patch": {"nota_pct": nota, "latencia_s": lat}}} for m, gb, inst, nota, lat in modelos])


def test_prometeu_entrega_a_arma_do_nivel(monkeypatch):
    _placar(monkeypatch, ("a:3b", 1.8, True, 80, 5), ("b:7b", 4.4, True, 80, 9), ("c:7b", 4.4, True, 100, 9),
            ("d:7b", 4.4, False, 100, 1), ("e:14b", 8.4, True, 50, 9))
    assert arena_prometeu.armas_por_nivel("pleno", ("padrao:7b",)) == ["c:7b", "b:7b"]
    assert arena_prometeu.armas_por_nivel("senior", ("padrao:14b",)) == ["padrao:14b"]   # nota 50 não serve
    ev = [r for r in audit.list_events(module="prometeu") if r["action"] == "arma_entregue"]
    assert {(r["target"], r["kind"]) for r in ev} >= {("c:7b", "atlas:codigo_patch:pleno")}


def test_arma_presa_no_tartaro_nao_e_entregue(monkeypatch):
    _placar(monkeypatch, ("b:7b", 4.4, True, 80, 9), ("c:7b", 4.4, True, 100, 9))
    tartaro.banir_modelo(model="c:7b", motivo="15 timeouts em 24h")
    assert arena_prometeu.armas_por_nivel("pleno", ("c:7b",)) == ["b:7b"]


def test_empate_na_arena_quem_decide_e_o_historico_real(monkeypatch):
    _placar(monkeypatch, ("phi4:14b", 8.4, True, 100, 5), ("coder:14b", 8.4, True, 100, 9))
    _tarefa("f", "failed", "timed out", time.time())
    assert arena_prometeu.armas_por_nivel("senior") == ["coder:14b", "phi4:14b"]


def test_esteira_nunca_fica_sem_arma_senior(monkeypatch):
    monkeypatch.setattr(arena_prometeu, "armas_por_nivel", lambda *a, **k: [])
    assert sdlc_laco._armas_da_esteira()["senior"] == [sdlc_laco.LIDER]


def test_esteira_pede_ao_prometeu(monkeypatch):
    pedidos = []
    monkeypatch.setattr(arena_prometeu, "armas_por_nivel", lambda n, padrao=(), **_: pedidos.append(n) or [f"arma-{n}"])
    assert sdlc_laco._armas_da_esteira() == {"junior": ["arma-junior"], "pleno": ["arma-pleno"], "senior": ["arma-senior"]}
    assert sdlc_laco._modelos()[1] == "arma-senior"
    assert sdlc_parte._auditor() == "arma-senior"


def test_auditar_metricas_com_falsos_verdes_nao_entra_no_tartaro(monkeypatch):
    monkeypatch.setattr(
        nemesis,
        "auditar_metricas",
        lambda **_: {"auditoria_id": "nem_t", "falsos_verdes": 9, "confiabilidade_pct": 99.7, "suspeitas": []},
    )
    c = TestClient(main.app)
    r = c.post("/v1/admin/nemesis/auditar-metricas", headers={"Authorization": f"Bearer {config.ADMIN_TOKEN}"})
    assert r.status_code == 200 and r.json()["ok"] is True
    ev = db.one("SELECT status, error FROM audit_events WHERE module='nemesis' AND action='auditar_metricas' ORDER BY id DESC LIMIT 1")
    assert ev is not None and ev["status"] == "warn" and "9 falso(s) verde(s)" in (ev["error"] or "")
    assert _erros("nemesis") == []

    # Evento legado (status='erro') dentro das últimas 24h também não reabre erro no Tártaro via conferir_tartaro
    db.execute(
        "INSERT INTO audit_events(ts, module, action, target, direction, status, error) "
        "VALUES(?, 'nemesis', 'auditar_metricas', 'omega_maturidade', 'admin', 'erro', '9 falso(s) verde(s)')",
        (time.time() - 60,),
    )
    assert nemesis.conferir_tartaro() == 0
    assert _erros("nemesis") == []
