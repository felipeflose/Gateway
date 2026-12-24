"""O Ω conta cada entidade uma vez: sem apelido repetido, sem app de demonstração e sem serviço que já acabou."""
from gateway import db, omega


def _ids(monkeypatch):
    omega.limpar_cache()
    monkeypatch.setattr(omega, "_REGISTRO_MEMORIA", {})
    return {e["id"]: e for e in omega.descobrir_entidades()}


def _registro(eid, origem):
    db.execute("INSERT INTO omega_agentes_registro(entidade_id, nome, icone, pilar, categoria, criticidade, prefixo, tab, "
               "origem, dependencias_json, auto_registrado, criado_em, atualizado_em) "
               "VALUES(?, ?, '🤖', 'autocura_governanca', 'autonomo', 4.0, ?, 'omega', ?, '[]', 1, 0, 0)",
               (eid, eid, eid[:3].upper(), origem))


def test_apelido_demo_e_servico_morto_nao_entram(monkeypatch):
    _registro("quiron", "auto_launchd")
    _registro("esteira-demo", "registro_explicito")
    _registro("fantasma", "auto_launchd")          # não há launchd/com.flose.gateway-fantasma.plist
    ids = _ids(monkeypatch)
    assert {"mac-mini", "gateway"} <= set(ids)
    assert not {"talos", "quiron", "esteira-demo", "fantasma"} & set(ids)


def test_guardiao_com_medidor_proprio_nao_usa_a_regua_generica(monkeypatch):
    assert _ids(monkeypatch)["jano"]["fonte"] == "maturidade_agentes"
