"""KAN-3288: a ronda do Caronte cobra também os erros fechados da última semana (CA05, explicação 7 dias)."""
import time

from gateway import caronte, db, tartaro


def test_ronda_paga_fechados_da_semana_mesmo_com_historico_ja_feito(monkeypatch):
    r = tartaro.registrar_erro(origem="hercules", agente="hercules", acao_origem="hercules:trabalho",
                               erro_bruto="fechado kan3288", capturar_infra=False)
    eid = r["erro_id"]
    db.execute("UPDATE tartaro_erros SET solicitante=NULL, explicacao=NULL, status='resolvido', atualizado_em=? "
               "WHERE erro_id=?", (time.time() - 3 * 86400, eid))
    db.kv_set("caronte_historico", time.time())   # a varredura única de antes já rodou
    assert caronte.coletar_saude()["semana"]["pagas_pct"] < 100
    caronte.rodar_ciclo()
    linha = db.one("SELECT solicitante, explicacao FROM tartaro_erros WHERE erro_id=?", (eid,))
    assert linha["solicitante"] == "hercules" and linha["explicacao"]


def test_semana_sem_eventos_nao_divide_por_zero():
    assert caronte._pct(0, 0) == 100.0
