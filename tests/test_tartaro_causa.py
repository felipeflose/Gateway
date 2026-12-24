"""O tipo do erro no Tártaro sai do erro, não do palpite de causa escrito pela IA."""
from gateway import tartaro


def test_causa_escrita_pela_ia_nao_muda_o_tipo_do_erro():
    tipo = lambda txt, org="atlas": tartaro.classificar_erro(txt, org)[0]
    assert tipo("KAN-1880 (falhou): 45 deselected in 0.25s | causa=O código retorna um estado de memória inconsistente") == "codigo_teste"
    assert tipo("KAN-96 (falhou): ERRORS ERROR collecting tests/test_analise.py import json") == "codigo_teste"
    # os de verdade continuam onde estavam
    assert tipo("memória do Mac insuficiente para phi4:14b (livre 3.7 GB, precisa ~10.6 GB)", "ai_queue") == "ram_oom"
    assert tipo("erro: Command '['git', '-C', '/x', 'commit']' returned non-zero exit status 1. | causa=-") == "git_worktree"
    assert tipo("resposta vazia do modelo, JSON inválido", "ai_queue") == "json_invalido"


def test_erro_resolvido_que_volta_reabre():
    from gateway import db
    r = tartaro.registrar_erro(origem="core", erro_bruto="disk_cleanup: 24.4 → 24.4 GB livres (alvo 25)", agente="hestia",
                               capturar_infra=False)
    tartaro.resolver_erro(r["erro_id"], "consertado")
    assert db.one("SELECT status FROM tartaro_erros WHERE erro_id=?", (r["erro_id"],))["status"] == "resolvido"
    tartaro.registrar_erro(origem="core", erro_bruto="disk_cleanup: 24.4 → 24.4 GB livres (alvo 25)", agente="hestia",
                           capturar_infra=False)
    linha = db.one("SELECT status, resolvido_em, ocorrencias FROM tartaro_erros WHERE erro_id=?", (r["erro_id"],))
    assert linha["status"] == "aberto" and linha["resolvido_em"] is None and linha["ocorrencias"] == 2


def test_numeros_como_2403_ou_2500_nao_viram_erro_http_ou_auth():
    assert tartaro.classificar_erro(
        "Mentor tratando hestia.md: manual novo com 2403 caracteres passa do limite de 2400",
        "cura",
    )[0] != "auth_permissao"
    assert tartaro.classificar_erro("manual com 2500 caracteres", "cura")[0] != "rede_http"
    assert tartaro.classificar_erro("HTTP 403 Forbidden ao chamar API", "http")[0] == "auth_permissao"
    assert tartaro.classificar_erro("status 401 unauthorized", "http")[0] == "auth_permissao"
    assert tartaro.classificar_erro("NVIDIA HTTP 502 Bad Gateway", "nvidia")[0] == "rede_http"
    assert tartaro.classificar_erro("Ollama 500 internal error", "ai_queue")[0] == "rede_http"


def test_gateway_fora_e_server_disconnected_nao_viram_desconhecido():
    msg_herc = (
        "Hércules (trabalho 12210632-cf03): nvidia/moonshotai/kimi-k3.1-pro: "
        "Gateway fora do ar, sem fila para chegar ao modelo: Server disconnected without sending a response."
    )
    assert tartaro.classificar_erro(msg_herc, "hercules")[0] == "gateway_reinicio"
    assert tartaro.classificar_erro("Server disconnected without sending a response.", "http")[0] == "rede_http"
    assert tartaro.classificar_erro(
        "🔥 prometeu:substituta:triagem_json requisitou qwen2.5:3b → 🏺 Héstia: SSD em 13.9 GB",
        "panteao",
        "auto_equipar_substituta",
    )[0] == "ssd_disco"



def _linha(erro_id):
    from gateway import db
    return db.one("SELECT status, ocorrencias, atualizado_em, resolvido_em FROM tartaro_erros WHERE erro_id=?", (erro_id,))


def test_reler_o_historico_nao_reabre_o_que_foi_resolvido():
    import time
    antes = time.time() - 600
    kw = {"origem": "core", "erro_bruto": "download falhou", "agente": "hestia", "capturar_infra": False, "criado_em": antes}
    r = tartaro.registrar_erro(**kw)
    tartaro.resolver_erro(r["erro_id"], "consertado")
    assert tartaro.registrar_erro(**kw)["status"] == "resolvido"      # o mesmo registro antigo, relido
    linha = _linha(r["erro_id"])
    assert linha["status"] == "resolvido" and linha["ocorrencias"] == 1


def test_resolver_nao_conta_como_ocorrencia_nova():
    import time
    antes = time.time() - 3 * 86400
    r = tartaro.registrar_erro(origem="core", erro_bruto="erro velho", agente="hestia", capturar_infra=False, criado_em=antes)
    tartaro.resolver_erro(r["erro_id"], "consertado")
    linha = _linha(r["erro_id"])
    assert abs(linha["atualizado_em"] - antes) < 1 and linha["resolvido_em"] > antes


def test_telemetria_e_contagem_de_agentes_saem_do_que_existe():
    from gateway import tartaro_metricas
    tartaro.registrar_erro(origem="core", erro_bruto="x", agente="hestia", capturar_infra=False)
    r = tartaro_metricas.calcular_metricas_tartaro(forcar=True, persistir=False, incluir_metricas=True)
    por_id = {m["id"]: m for m in r["metricas"]}
    for mid in ("tar_d07_c_ram_qtd", "tar_d07_c_ssd_pct", "tar_d07_c_ctx_qtd", "tar_d07_c_dur_pct"):
        assert por_id[mid]["ok"], mid
    achados = {m["nome"]: m for m in r["metricas"]}
    assert achados["Guardiões e Master no Enxoval"]["ok"]
    assert achados["Playbooks .md sincronizados"]["ok"]


def test_modelo_que_reprova_na_prova_nao_vira_erro_do_sistema():
    from gateway import db
    repete = "Ollama [m:3b]: prediction aborted, token repeat limit reached"
    r = tartaro.registrar_erro(origem="ai_queue", erro_bruto=repete, acao_origem="prometeu_arena:pensar", capturar_infra=False)
    assert r.get("ignorado") and not db.query("SELECT 1 FROM tartaro_erros")
    # fora da prova, ou falha de infraestrutura na prova, continua sendo erro
    assert not tartaro.registrar_erro(origem="ai_queue", erro_bruto=repete, acao_origem="videos:pensar", capturar_infra=False).get("ignorado")
    assert not tartaro.registrar_erro(origem="ai_queue", erro_bruto="memória do Mac insuficiente",
                                      acao_origem="prometeu_arena:pensar", capturar_infra=False).get("ignorado")
