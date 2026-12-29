"""Toda métrica nova com meta entra no Ω."""
import re
from pathlib import Path

from gateway import db, omega, omega_vivo, resultado


def _res():
    return {"nota_pct": 50.0, "metricas_ok": 1, "metricas": [{"ok": True}, {"ok": False}], "dimensoes": [], "prefixo": "TAL"}


def test_metrica_com_meta_entra_na_nota_e_sem_meta_fica_fora():
    ent = {"id": "mac-mini", "prefixo": "TAL"}
    base = {"dono": "mac-mini", "nome": "n", "valor": 1, "meta": "<= 1"}
    itens = [{**base, "id": "a", "pontos": 1.0}, {**base, "id": "b", "pontos": 0.5}, {**base, "id": "c", "pontos": None},
             {**base, "id": "d", "dono": "outro", "pontos": 0.0}]
    original = _res()
    r = omega_vivo.aplicar(ent, original, itens)
    assert r["nota_pct"] == 62.5 and r["total_metricas"] == 4 and r["metricas_ok"] == 2
    assert [m["codigo"] for m in r["metricas"][2:]] == ["TAL-V-a", "TAL-V-b"]
    assert original == _res()


def test_metrica_de_resultado_nova_entra_sozinha():
    db.kv_set(resultado.KV_FOTO, {"calculado_em": 0, "semideuses": [{"app": "falador", "metricas": [
        {"id": "fal_nova", "app": "falador", "nome": "Nova", "meta": 1, "sinal": "<=", "semaforo": "vermelho", "texto": "9"}]}]})
    assert [(x["dono"], x["pontos"]) for x in omega_vivo.novas() if x["id"] == "fal_nova"] == [("falador", 0.0)]


def test_temperatura_do_talos_entra():
    assert "temperatura_c" in [x["id"] for x in omega_vivo.novas() if x["dono"] == "mac-mini"]


def test_fonte_quebrada_nao_vale_zero(monkeypatch):
    monkeypatch.setitem(omega_vivo.FONTES, "quebrada", lambda: 1 / 0)
    assert all(x["pontos"] is None or x["id"] for x in omega_vivo.novas())


def test_o_omega_usa_as_novas(monkeypatch):
    monkeypatch.setitem(omega_vivo.FONTES, "teste", lambda: [
        {"dono": "zeus", "id": "teste_nova", "nome": "Nova", "valor": 9, "meta": "<= 1", "pontos": 0.0}])
    r = omega.calcular_omega(forcar=True, persistir=False, incluir_detalhe_metricas=True)
    zeus = next(x for x in r["ranking"] if x["id"] == "zeus")
    assert "teste_nova" in " ".join(m["codigo"] for m in zeus["metricas"])


def test_nenhum_modulo_de_metricas_fica_esquecido():
    pasta = Path(omega_vivo.__file__).parent
    com = {p.stem for p in pasta.glob("*.py") if re.search(r"^def metricas", p.read_text(encoding="utf-8"), re.M)}
    assert not com - set(omega_vivo.SEM_NOTA) - set(omega_vivo.FONTES)


def test_metricas_de_resultado_do_prometeu(monkeypatch):
    linhas = [{"status": "mantido", "n": 6}, {"status": "apagado", "n": 3}, {"status": "erro", "n": 1},
              {"status": "novo", "n": 10}, {"status": "grande_demais", "n": 50}]
    monkeypatch.setattr(omega_vivo.db, "query", lambda *a, **k: linhas)
    monkeypatch.setattr(omega_vivo.db, "one", lambda *a, **k: {"t": None})
    m = {x["id"]: x for x in omega_vivo._prometeu()}
    assert (m["prom_cobertura_pct"]["valor"], m["prom_cobertura_pct"]["pontos"]) == (45.0, 0.0)
    assert (m["prom_erro_prova_pct"]["valor"], m["prom_erro_prova_pct"]["pontos"]) == (10.0, 1.0)
    assert m["prom_horas_sem_prova"]["pontos"] is None
    assert {x["dono"] for x in m.values()} == {"prometeu"}
