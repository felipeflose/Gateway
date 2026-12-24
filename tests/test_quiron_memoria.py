"""Quíron cuida da memória do Mac (travamento de 21/12/2026, 19:22): mede o que causa e puxa o freio."""
import pytest

from gateway import audit, db, macmem, quiron_memoria as qm

AGORA = 1_800_000_000.0
MEM = {"nivel": 1, "nome": "normal", "total_gb": 16.0, "livre_gb": 5.0, "swap_gb": 1.0, "wired_gb": 3.0}


class FilaFalsa:
    def __init__(self, tarefa="t1"):
        self.tarefa, self.freadas = tarefa, 0

    def frear(self):
        self.freadas += 1
        return self.tarefa


@pytest.fixture(autouse=True)
def limpo(monkeypatch):
    qm.AVISOS.clear()
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=0: dict(MEM))


def _tarefa(tid, model, inicio, categoria="videos"):
    db.garantir_modelo(model)
    db.execute("INSERT INTO ai_tasks(task_id, category, model, status, created_at, started_at) VALUES(?,?,?,?,?,?)",
               (tid, categoria, model, "completed", inicio, inicio))


def _evento(acao, ts):
    db.execute("INSERT INTO audit_events(ts, module, action, status) VALUES(?,?,?,?)", (ts, "core", acao, "ok"))


def _por_id(lista):
    return {m["id"]: m for m in lista}


def test_um_aviso_sozinho_nao_freia():
    q = FilaFalsa()
    assert qm.agir(q, AGORA) is None
    assert q.freadas == 0


def test_dois_avisos_em_108_segundos_freiam_como_em_21_12():
    q = FilaFalsa()
    qm.agir(q, AGORA)
    assert qm.agir(q, AGORA + 108) == "t1"
    assert q.freadas == 1


def test_dois_avisos_longe_um_do_outro_nao_freiam():
    q = FilaFalsa()
    qm.agir(q, AGORA)
    assert qm.agir(q, AGORA + 181) is None
    assert q.freadas == 0


def test_depois_de_frear_a_conta_recomeca():
    q = FilaFalsa()
    qm.agir(q, AGORA)
    qm.agir(q, AGORA + 60)
    assert qm.agir(q, AGORA + 70) is None
    assert q.freadas == 1


def test_freio_vai_para_a_auditoria():
    q = FilaFalsa()
    qm.agir(q, AGORA)
    qm.agir(q, AGORA + 60)
    evs = [e for e in audit.list_events(module="quiron") if e["action"] == "freio_memoria"]
    assert len(evs) == 1 and evs[0]["ref"] == "t1" and evs[0]["status"] == "ok"


def test_fila_que_nao_pode_frear_nao_registra_freio():
    q = FilaFalsa(tarefa=None)
    qm.agir(q, AGORA)
    assert qm.agir(q, AGORA + 60) is None
    assert audit.list_events(module="quiron") == []


def test_trocas_de_modelo_na_ultima_hora_sem_contar_nuvem_nem_tarefa_velha(tmp_path):
    _tarefa("velha", "phi4:14b", AGORA - 4000)
    _tarefa("a", "phi4:14b", AGORA - 500)
    _tarefa("nuvem", "nvidia/x", AGORA - 450)
    _tarefa("b", "phi4:14b", AGORA - 400)
    _tarefa("c", "qwen2.5-coder:14b", AGORA - 300)
    _tarefa("d", "phi4:14b", AGORA - 200)
    m = _por_id(qm.metricas(AGORA, tmp_path))
    assert m["trocas_modelo_1h"]["valor"] == 2


def test_conta_eventos_das_ultimas_24_horas(tmp_path):
    _evento("memory_critical", AGORA - 100)
    _evento("memory_critical", AGORA - 90000)
    _evento("cedeu_a_vez", AGORA - 100)
    _evento("cedeu_a_vez", AGORA - 200)
    _evento("freio_memoria", AGORA - 300)
    m = _por_id(qm.metricas(AGORA, tmp_path))
    assert m["critico_sem_alivio_24h"]["valor"] == 1
    assert m["cedeu_a_vez_24h"]["valor"] == 2
    assert m["freios_24h"]["valor"] == 1


def test_travamentos_conta_so_watchdog_e_panic_dos_ultimos_7_dias(tmp_path):
    import os
    for nome, idade in (("configd-2026-12-21-192323.ips", 1), ("WindowServer-2026-12-21-192249.ips", 1),
                        ("panic-full-2026-12-17-055822.0002.panic", 5), ("panic-full-velho.panic", 9),
                        ("Python_2026-12-21.diag", 1), ("JetsamEvent-2026-12-19.ips", 2)):
        p = tmp_path / nome
        p.write_text("x")
        os.utime(p, (AGORA - idade * 86400, AGORA - idade * 86400))
    assert _por_id(qm.metricas(AGORA, tmp_path))["travamentos_7d"]["valor"] == 2   # configd e WindowServer juntos são um só


def test_travamentos_separados_contam_cada_um(tmp_path):
    import os
    for nome, seg in (("WindowServer-a.ips", 5000), ("configd-a.ips", 4992), ("panic-full-b.panic", 4000)):
        p = tmp_path / nome
        p.write_text("x")
        os.utime(p, (AGORA - seg, AGORA - seg))
    assert _por_id(qm.metricas(AGORA, tmp_path))["travamentos_7d"]["valor"] == 2


def test_metas_dizem_se_esta_dentro(tmp_path, monkeypatch):
    m = _por_id(qm.metricas(AGORA, tmp_path))
    assert list(m) == ["travamentos_7d", "critico_sem_alivio_24h", "swap_gb", "wired_gb", "livre_gb",
                       "trocas_modelo_1h", "cedeu_a_vez_24h", "freios_24h"]
    assert all(set(x) == {"id", "nome", "valor", "meta", "ok"} for x in m.values())
    assert all(x["ok"] is True for x in m.values())
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=0: dict(MEM, swap_gb=8.38, wired_gb=12.6, livre_gb=0.93))
    m = _por_id(qm.metricas(AGORA, tmp_path))
    assert [k for k, x in m.items() if not x["ok"]] == ["swap_gb", "wired_gb", "livre_gb"]


def test_valor_igual_a_meta_esta_dentro(tmp_path, monkeypatch):
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=0: dict(MEM, swap_gb=4.5, wired_gb=12.5, livre_gb=1.5))
    assert all(x["ok"] for x in qm.metricas(AGORA, tmp_path))


def test_pasta_de_relatorios_que_nao_existe_da_zero(tmp_path):
    assert _por_id(qm.metricas(AGORA, tmp_path / "nada"))["travamentos_7d"]["valor"] == 0
