"""KAN-3287: Caronte · Moeda devida há mais tempo (< 24h)."""
from __future__ import annotations

from gateway import caronte, db, tartaro


def _slo_ca_velha(saude: dict) -> dict:
    return next(x for x in caronte.slos_agente(saude)["slos"] if x["id"] == "ca_velha")


def test_moeda_devida_catalog_e_panteao_25_8h_volta_para_meta():
    agora = 1_800_000_000.0
    ha_25_8h = agora - 25.8 * 3600

    cat = tartaro.registrar_erro(
        origem="catalog",
        agente="catalog",
        app=None,
        acao_origem="catalog._login:71",
        erro_bruto="login OpenMetadata falhou: [Errno 61] Connection refused",
        criado_em=ha_25_8h,
        capturar_infra=False,
    )
    pan = tartaro.registrar_erro(
        origem="panteao",
        agente="panteao",
        app=None,
        acao_origem="panteao.pedir_llm:517",
        erro_bruto="Panteão socrates submit in-process falhou: cancelada",
        criado_em=ha_25_8h,
        capturar_infra=False,
    )
    db.execute(
        "UPDATE tartaro_erros SET solicitante=NULL, explicacao=NULL, atualizado_em=? WHERE erro_id IN (?, ?)",
        (ha_25_8h, cat["erro_id"], pan["erro_id"]),
    )

    pagas = caronte.atravessar_margem()
    s = caronte.coletar_saude(agora=agora)
    ca_velha = _slo_ca_velha(s)

    assert ca_velha["meta"] == "< 24"
    assert ca_velha["valor"] < 24, f"ca_velha={ca_velha['valor']}h continua fora da meta < 24"
    assert ca_velha["ok"] is True
    assert s["margem_mais_antiga_s"] < caronte.JANELA_S
    assert pagas >= 2

    cat_row = db.one("SELECT solicitante, explicacao FROM tartaro_erros WHERE erro_id=?", (cat["erro_id"],))
    pan_row = db.one("SELECT solicitante, explicacao FROM tartaro_erros WHERE erro_id=?", (pan["erro_id"],))
    assert cat_row["solicitante"] == "mnemosine" and cat_row["explicacao"]
    assert pan_row["solicitante"] == "olimpo" and pan_row["explicacao"]


def test_atravessar_margem_cobra_mais_antiga_de_25_8h_primeiro():
    agora = 1_800_000_000.0
    ha_25_8h = agora - 25.8 * 3600
    ha_1h = agora - 3600

    antigo = tartaro.registrar_erro(
        origem="hercules",
        agente="hercules",
        acao_origem="hercules:trabalho",
        erro_bruto="falha antiga 25.8h",
        criado_em=ha_25_8h,
        capturar_infra=False,
    )
    ids = [antigo["erro_id"]]
    db.execute(
        "UPDATE tartaro_erros SET solicitante=NULL, explicacao=NULL, atualizado_em=? WHERE erro_id=?",
        (ha_25_8h, antigo["erro_id"]),
    )
    for i in range(5):
        novo = tartaro.registrar_erro(
            origem="hercules",
            agente="hercules",
            acao_origem="hercules:trabalho",
            erro_bruto=f"falha recente {i}",
            criado_em=ha_1h + i,
            capturar_infra=False,
        )
        ids.append(novo["erro_id"])
        db.execute(
            "UPDATE tartaro_erros SET solicitante=NULL, explicacao=NULL, atualizado_em=? WHERE erro_id=?",
            (ha_1h + i, novo["erro_id"]),
        )

    assert len(ids) == 6
    caronte.atravessar_margem(limite=3)
    s = caronte.coletar_saude(agora=agora)
    ca_velha = _slo_ca_velha(s)

    assert ca_velha["meta"] == "< 24"
    assert ca_velha["valor"] < 24, f"ca_velha={ca_velha['valor']}h continua fora da meta < 24"
    assert ca_velha["ok"] is True


def test_casos_limite_sem_data_e_sem_registro_de_devida(monkeypatch):
    agora = 1_800_000_000.0

    # Sem nenhum registro na margem
    s_vazio = caronte.coletar_saude(agora=agora)
    ca_vazio = _slo_ca_velha(s_vazio)
    assert s_vazio["margem"] == 0
    assert s_vazio["margem_mais_antiga_s"] == 0
    assert ca_vazio["valor"] == 0.0
    assert ca_vazio["ok"] is True

    # Linha sem data junto de linha válida de 2h atrás
    base_row = {
        "origem": "http",
        "app": None,
        "agente": "nemesis",
        "categoria_erro": "rede_http",
        "status": "aberto",
        "solicitante": None,
        "explicacao": None,
        "acao_origem": "GET /v1/x",
    }
    monkeypatch.setattr(
        db,
        "query",
        lambda *_a, **_kw: [
            {**base_row, "atualizado_em": None},
            {**base_row, "atualizado_em": agora - 7200},
        ],
    )
    s_misto = caronte.coletar_saude(agora=agora)
    ca_misto = _slo_ca_velha(s_misto)
    assert s_misto["margem_mais_antiga_s"] == 7200
    assert ca_misto["valor"] == 2.0
    assert ca_misto["ok"] is True

    # Apenas linha sem data
    monkeypatch.setattr(db, "query", lambda *_a, **_kw: [{**base_row, "atualizado_em": None}])
    s_sem_data = caronte.coletar_saude(agora=agora)
    assert s_sem_data["margem_mais_antiga_s"] == 0
