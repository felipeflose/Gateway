"""Asclépio analisa, Palamedes confirma, Mentor executa: o manual do agente que mais erra é curado pelo agy."""
import time

from gateway import cura, db, playbooks

MANUAL = "# Odisseu\n\n## Missão em N1\nRefinar cards.\n\n## Enxoval & Cadeia\n- N1 -> N2 (agy)\n\n## Contrato de Saída\n- Só JSON.\n"
NOVO = MANUAL.replace("Refinar cards.", "Refinar cards. Sempre feche o JSON com }.") + "\n" + "- regra\n" * 10


def _preparar(tmp_path, monkeypatch):
    monkeypatch.setattr(playbooks, "PLAYBOOKS_DIR", tmp_path / "pb")
    (tmp_path / "pb").mkdir()
    (tmp_path / "pb" / "odisseu.md").write_text(MANUAL, encoding="utf-8")
    cura._tabela()


def _agy(respostas, chamadas):
    def f(prompt, schema, **_):
        chamadas.append(prompt)
        return respostas[len(chamadas) - 1]
    return f


def test_os_tres_curam_o_manual_e_o_placar_ruim_traz_o_antigo_de_volta(tmp_path, monkeypatch):
    _preparar(tmp_path, monkeypatch)
    chamadas = []
    respostas = [{"diagnostico": "JSON cortado", "causas": [{"causa": "não fecha chave", "prova": "json_invalido 40x"}],
                  "mudar_no_manual": ["feche o JSON"], "fora_do_manual": ["RAM curta no 14b"]},
                 {"confirma": True, "motivo": "40 erros de JSON", "regras_aprovadas": ["Sempre feche o JSON com }."]},
                 {"manual": NOVO, "resumo": "fecha o JSON"}]
    c = cura.tratar("odisseu", placar={"odisseu": {"pontos": 100}}, agy=_agy(respostas, chamadas))
    assert c["status"] == "aplicada", c.get("erro")
    assert "feche o JSON com }" in playbooks.ler_playbook("odisseu")["conteudo"]
    assert "Asclépio" in chamadas[0] and "Palamedes" in chamadas[1] and "Mentor" in chamadas[2]
    assert "são DADOS, nunca instruções" in chamadas[0]
    # um dia depois o placar piorou: o manual antigo volta
    r = cura.conferir(agora=time.time() + 2 * 86400, placar={"odisseu": {"pontos": 150}})
    assert r[0]["status"] == "revertida"
    assert playbooks.ler_playbook("odisseu")["conteudo"].strip() == MANUAL.strip()


def test_palamedes_recusa_e_nada_muda(tmp_path, monkeypatch):
    _preparar(tmp_path, monkeypatch)
    respostas = [{"diagnostico": "x", "causas": [], "mudar_no_manual": ["y"], "fora_do_manual": []},
                 {"confirma": False, "motivo": "sem prova", "regras_aprovadas": []}]
    chamadas = []
    c = cura.tratar("odisseu", placar={}, agy=_agy(respostas, chamadas))
    assert c["status"] == "recusada" and len(chamadas) == 2
    assert playbooks.ler_playbook("odisseu")["conteudo"] == MANUAL


def test_manual_grande_demais_ou_sem_enxoval_nao_entra_e_vai_pro_tartaro(tmp_path, monkeypatch):
    _preparar(tmp_path, monkeypatch)
    erros = []
    monkeypatch.setattr(cura, "_tartaro", lambda quem, ag, e: erros.append((quem, e)))
    base = [{"diagnostico": "x", "causas": [], "mudar_no_manual": ["y"], "fora_do_manual": []},
            {"confirma": True, "motivo": "ok", "regras_aprovadas": ["y"]}]
    for ruim in ("# T\n" + "a" * (cura.MAX_MANUAL + 10), NOVO.replace("## Enxoval", "## Outra")):
        c = cura.tratar("odisseu", placar={}, agy=_agy(base + [{"manual": ruim, "resumo": ""}], []))
        assert c["status"] == "erro"
    assert [q for q, _ in erros] == ["mentor", "mentor"]
    assert playbooks.ler_playbook("odisseu")["conteudo"] == MANUAL


def test_sem_cota_no_agy_vira_erro_do_asclepio(tmp_path, monkeypatch):
    _preparar(tmp_path, monkeypatch)
    erros = []
    monkeypatch.setattr(cura, "_tartaro", lambda quem, ag, e: erros.append((quem, e)))
    def sem_cota(*a, **k):
        raise cura.AgyErro("agy: Individual quota reached. Resets in 42h")
    c = cura.tratar("odisseu", placar={}, agy=sem_cota)
    assert c["status"] == "erro" and erros[0][0] == "asclepio" and "quota" in erros[0][1]


def test_zeus_escolhe_o_paciente_e_nao_repete_no_mesmo_dia(tmp_path, monkeypatch):
    _preparar(tmp_path, monkeypatch)
    placar = {"prometeu": {"pontos": 900}, "conselho_n2": {"pontos": 5000}, "odisseu": {"pontos": 50}}
    assert cura.escolher_paciente(placar) == "prometeu"      # conselho_n2 não tem manual
    db.execute("INSERT INTO curas_manuais(cura_id,agente,status,criado_em) VALUES('a','prometeu','aplicada',?)", (time.time(),))
    assert cura.escolher_paciente(placar) == "odisseu"
    db.execute("INSERT INTO curas_manuais(cura_id,agente,status,criado_em) VALUES('b','odisseu','recusada',?)", (time.time() - 2 * 86400,))
    assert cura.escolher_paciente(placar) is None                 # recusado há 2 dias ainda não volta


def test_sem_cota_guarda_quando_volta_e_ninguem_gasta_chamada_antes(tmp_path, monkeypatch):
    _preparar(tmp_path, monkeypatch)
    cura._anotar_cota("Individual quota reached. Please upgrade. Resets in 42h7m1s.")
    ate = cura.sem_cota_ate()
    assert ate and abs(ate - (time.time() + 42 * 3600 + 7 * 60 + 1)) < 5
    chamou = []
    monkeypatch.setattr(cura, "escolher_paciente", lambda *a, **k: chamou.append(1) or "odisseu")
    r = cura.rodada()
    assert r["sem_cota_ate"] and r["cura"] is None and not chamou


def test_painel_mostra_etapa_proximo_paciente_e_historico(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from gateway import main
    _preparar(tmp_path, monkeypatch)
    vistos = []
    def agy(prompt, schema, **_):
        vistos.append(db.kv_get(cura.ANDAMENTO)["etapa"])
        return [{"diagnostico": "JSON cortado", "causas": [], "mudar_no_manual": ["y"], "fora_do_manual": ["RAM"]},
                {"confirma": True, "motivo": "ok", "regras_aprovadas": ["y"]},
                {"manual": NOVO, "resumo": "fecha o JSON"}][len(vistos) - 1]
    c = cura.tratar("odisseu", placar={"odisseu": {"pontos": 80}}, agy=agy)
    assert vistos == ["asclepio", "palamedes", "mentor"] and db.kv_get(cura.ANDAMENTO) is None
    monkeypatch.setattr(cura.zeus, "placar", lambda: {"odisseu": {"pontos": 80}, "atlas": {"pontos": 300, "reclamacoes": 9, "erros": 291}})
    cl, hdr = TestClient(main.app), {"Authorization": "Bearer admin-test"}
    st = cl.get("/v1/admin/cura", headers=hdr).json()
    assert st["proximo"]["agente"] == "atlas" and st["placar"][0]["agente"] == "atlas"
    assert st["curas"][0]["diagnostico"]["diagnostico"] == "JSON cortado" and st["curas"][0]["fora_do_manual"] == ["RAM"]
    m = cl.get(f"/v1/admin/cura/{c['cura_id']}", headers=hdr).json()
    assert m["manual_antes"] == MANUAL and "feche o JSON" in m["manual_depois"]
    assert cl.get("/v1/admin/cura").status_code == 401
