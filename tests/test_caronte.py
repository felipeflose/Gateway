"""⛵ Caronte: todo erro atravessa com ele e paga duas moedas (quem pediu e o que pediu)."""
from gateway import caronte, db, tartaro


def _linha(eid: str) -> dict:
    return db.one("SELECT * FROM tartaro_erros WHERE erro_id=?", (eid,))


def _registra(**kw) -> dict:
    return _linha(tartaro.registrar_erro(capturar_infra=False, **kw)["erro_id"])


def test_com_as_duas_moedas_ganha_explicacao():
    r = _registra(origem="hercules", agente="hercules", acao_origem="hercules:trabalho", erro_bruto="falhou abc")
    assert r["solicitante"] == "hercules"
    assert r["explicacao"].startswith("hercules pediu ou fez hercules:trabalho e deu errado: ")


def test_canal_nao_e_quem_pediu_a_app_e():
    r = _registra(origem="http", agente="nemesis", acao_origem="POST /v1/ai/generate", erro_bruto="HTTP 504 kkk")
    assert r["solicitante"] is None and r["explicacao"] is None and r["agente"] == "nemesis"   # na margem, não some
    assert caronte.quem_pediu("http", "nemesis", "falador") == "orfeu"
    assert caronte.quem_pediu("catalog", "mnemosine", "investigador") == "perseu"


def test_quem_chama_pode_pagar_direto_e_o_erro_nao_muda_de_identidade():
    sem = tartaro.registrar_erro(origem="nvidia", agente="prometeu", erro_bruto="NVIDIA fora zz",
                                 criado_em=1000.0, capturar_infra=False)
    com = tartaro.registrar_erro(origem="nvidia", agente="prometeu", erro_bruto="NVIDIA fora zz", criado_em=1000.0,
                                 acao_origem="nvidia:codigo", solicitante="hercules", capturar_infra=False)
    assert com["erro_id"] == sem["erro_id"]
    r = _linha(com["erro_id"])
    assert (r["agente"], r["solicitante"]) == ("prometeu", "hercules") and r["explicacao"]


def test_quem_esta_na_margem_paga_depois_sem_mudar_a_data():
    r = _registra(origem="hercules", agente="hercules", acao_origem="hercules:trabalho", erro_bruto="antigo qqq")
    db.execute("UPDATE tartaro_erros SET solicitante=NULL, explicacao=NULL WHERE erro_id=?", (r["erro_id"],))
    assert caronte.atravessar_margem() >= 1
    depois = _linha(r["erro_id"])
    assert depois["explicacao"] and depois["atualizado_em"] == r["atualizado_em"]


def test_saude_conta_a_margem_por_origem():
    _registra(origem="http", agente="nemesis", acao_origem="GET /v1/x", erro_bruto="HTTP 500 sem dono")
    s = caronte.coletar_saude()
    assert s["margem"] >= 1 and s["devedores"].get("http", 0) >= 1
    assert {x["id"] for x in caronte.slos_agente(s)["slos"]} == {"ca_pagas", "ca_quem", "ca_margem", "ca_velha",
                                                                 "ca_responsavel"}


def test_e_guardiao_como_os_outros():
    from gateway import maturidade_agentes, panteao, playbooks
    assert panteao.PANTEAO["caronte"]["n2_nome"] == "Érebo" and "caronte" in panteao.ORDEM_PANTEAO
    assert "caronte" in playbooks.AGENTES_PLAYBOOK and "Caronte" in playbooks.ler_playbook("caronte")["conteudo"]
    assert panteao.PANTEAO["caronte"]["n2_id"] not in [a["n2_id"] for k, a in panteao.PANTEAO.items() if k != "caronte"]
    r = maturidade_agentes.obter_maturidade_agente_completa("caronte", forcar=True)
    assert r["total_metricas"] == 100 and len(r["dimensoes"]) == 10


def test_nvidia_antiga_diz_quem_pediu_na_propria_mensagem():
    r = _registra(origem="nvidia", agente="prometeu", erro_bruto="NVIDIA nvidia/q/x (codigo, hercules): fora zzz")
    assert r["solicitante"] == "hercules" and "nvidia:codigo" in r["explicacao"]


def test_evento_do_proprio_servico_e_de_quem_cuida_dele():
    assert caronte.quem_pediu("whatsapp", "hermes", None) == "hermes"
    assert caronte.quem_pediu("ai", "cerbero", None) == "cerbero"
    assert caronte.quem_pediu("ai", "cerbero", "admin") is None and caronte.quem_pediu("http", "nemesis", None) is None


def test_o_historico_fechado_tambem_paga_uma_vez():
    import time
    r = _registra(origem="hercules", agente="hercules", acao_origem="hercules:trabalho", erro_bruto="fechado hhh")
    db.execute("UPDATE tartaro_erros SET status='ignorado', solicitante=NULL, explicacao=NULL WHERE erro_id=?",
               (r["erro_id"],))
    caronte.atravessar_margem()
    assert not _linha(r["erro_id"])["explicacao"]                     # a margem de sempre é só o aberto
    assert caronte.atravessar_margem(desde=time.time() - 60) >= 1
    assert _linha(r["erro_id"])["explicacao"] and _linha(r["erro_id"])["status"] == "ignorado"
