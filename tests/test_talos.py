"""Talos, semideus do Mac: age antes do travamento, explica cada decisão e só aceita do Claude o que está na lista."""
import json

import pytest
from fastapi.testclient import TestClient

from gateway import ai_queue, audit, db, macmem, main, talos_claude as qc, quiron_memoria as qm, talos as qv

AGORA = 1_800_000_000.0
ADM = {"Authorization": "Bearer admin-test"}


def mem(livre=5.0, swap=1.0, nivel=1, wired=3.0):
    return {"nivel": nivel, "nome": "x", "total_gb": 16.0, "livre_gb": livre, "swap_gb": swap, "wired_gb": wired}


class Fila:
    _active = None

    def __init__(self, tarefa="t1", modelos=0):
        self.tarefa, self.modelos, self.freadas = tarefa, modelos, 0

    def frear(self, teto=False):
        self.freadas += 1
        self.teto = teto
        return self.tarefa

    def aliviar_memoria(self):
        return self.modelos


@pytest.fixture(autouse=True)
def limpo(monkeypatch):
    qv.zerar()
    qm.AVISOS.clear()
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=0: mem())
    monkeypatch.setattr(qv, "_sh", lambda *c: {
        qv.MACMON: '{"temp": {"cpu_temp_avg": 68.44}}',
        "launchctl": "100\t0\tcom.flose.mac-acordado\n-\t0\tcom.flose.gateway-talos",
        "sysctl": "{ sec = 1799900000, usec = 0 }",
        "ps": "1048576 /Applications/Ollama.app/llama-server\n524288 /Applications/Google Chrome.app/x\n524288 /usr/bin/coisa\n",
        "pmset": "   PreventUserIdleSystemSleep     1\n autorestart          0\n"}[c[0]])


def decisoes():
    return db.query("SELECT * FROM memoria_decisoes ORDER BY id")


def test_21_12_freia_sem_esperar_o_nivel_critico():
    q = Fila()
    assert qv.olhar(q, AGORA, mem(livre=1.8, swap=8.38, nivel=macmem.NORMAL)) is True
    d = decisoes()[0]
    assert q.freadas == 1 and d["regra"] == "swap_alto" and d["acao"] == "frear" and d["ref"] == "t1"
    assert "8.38" in d["porque"] and json.loads(d["antes"])["swap_gb"] == 8.38
    assert audit.list_events(module="talos")[0]["action"] == "freio_memoria"


@pytest.mark.parametrize("m,subida,regra", [
    (mem(livre=5.0, swap=8.0), 3.0, None),                      # swap velho com memória livre não é perigo
    (mem(livre=2.0, swap=5.9), 1.9, None),
    (mem(livre=2.0, swap=6.0), 0.5, "swap_alto"),               # exatamente no limite e subindo: age
    (mem(livre=1.4, swap=6.12), 0.0, None),                     # 22/12 16:47: swap antigo e parado, corte à toa
    (mem(livre=1.8, swap=7.0), 0.0, "swap_alto"),               # daqui para cima é perigo mesmo parado
    (mem(livre=2.0, swap=4.5), 2.0, "swap_subindo"),
    (mem(livre=0.4, swap=1.0, nivel=2), 0.0, "livre_no_fim"),
    (mem(livre=0.4, swap=1.0, nivel=1), 0.0, None),
])
def test_regras(m, subida, regra):
    r = qv.avaliar(m, subida, 6.0)
    assert (r and r[0]) == regra


def test_subida_do_swap_so_olha_os_ultimos_5_minutos():
    q = Fila()
    for s, sw in ((0, 0.5), (400, 3.0), (500, 4.0), (600, 5.2)):
        agiu = qv.olhar(q, AGORA + s, mem(livre=2.0, swap=sw))
    assert qv.subida_swap(AGORA + 600) == 2.2
    assert agiu is True and decisoes()[0]["regra"] == "swap_subindo"


def test_nao_repete_o_freio_antes_da_pausa_e_sem_acao_espera_mais():
    q = Fila()
    ruim = mem(livre=1.0, swap=7.0)
    qv.olhar(q, AGORA, ruim)
    assert qv.olhar(q, AGORA + 50, ruim) is False
    assert qv.olhar(q, AGORA + 60, ruim) is True
    qv.zerar()
    q = Fila(tarefa=None)
    assert qv.olhar(q, AGORA + 1000, ruim) is False
    assert decisoes()[-1]["acao"] == "nada"
    qv.olhar(q, AGORA + 1500, ruim)
    assert q.freadas == 1


def test_fila_ociosa_solta_modelos():
    assert qv.olhar(Fila(tarefa=None, modelos=2), AGORA, mem(livre=1.0, swap=7.0)) is True
    assert decisoes()[0]["acao"] == "soltar_modelos"


def test_erro_ao_medir_nao_impede_o_freio(monkeypatch):
    monkeypatch.setattr(qv, "gravar_leitura", lambda *a: 1 / 0)
    assert qv.olhar(Fila(), AGORA, mem(livre=1.0, swap=7.0)) is True


def test_mede_se_a_acao_ajudou():
    q = Fila()
    qv.olhar(q, AGORA, mem(livre=1.0, swap=7.0))
    assert decisoes()[0]["ajudou"] is None
    qv.olhar(q, AGORA + 120, mem(livre=9.0, swap=6.9))
    d = decisoes()[0]
    assert d["ajudou"] == 1 and json.loads(d["depois"])["livre_gb"] == 9.0


def test_leitura_uma_por_minuto_com_programas_e_sem_as_velhas():
    q = Fila()
    qv.gravar_leitura(q, AGORA - 31 * 86400, mem())
    for s in (0, 10, 50, 60):
        qv.olhar(q, AGORA + s, mem())
    ls = db.query("SELECT * FROM memoria_leituras ORDER BY ts")
    assert [x["ts"] for x in ls] == [AGORA, AGORA + 60]
    assert json.loads(ls[0]["programas"]) == {"Ollama (IA)": 1.0, "Chrome": 0.5, "Sistema e outros": 0.5}


def test_metricas_explicam_e_contam_a_parada():
    q = Fila()
    qv.gravar_leitura(q, AGORA - 7200, mem())
    qv.gravar_leitura(q, AGORA - 180, mem())          # 117 min sem leitura, como em 21/12
    m = {x["id"]: x for x in qv.metricas(AGORA)}
    assert m["maior_parada_7d_min"]["valor"] == 117.0 and m["maior_parada_7d_min"]["ok"] is False
    assert m["mac_acordado"]["ok"] is True and m["religa_apos_luz"]["ok"] is False
    assert m["fora_da_ia_gb"]["valor"] == 1.0
    assert all(x["porque"] and x["meta"] for x in m.values())


def test_claude_so_faz_o_que_esta_na_lista_e_dentro_da_faixa():
    r = qv.aplicar_analise(Fila(modelos=1), {"risco": "medio", "diagnostico": "d", "causa": "c", "acoes": [
        {"acao": "ajustar_limite_swap", "valor": 99, "porque": "p"}, {"acao": "rm -rf", "porque": "p"},
        {"acao": "ajustar_limite_swap", "valor": "abc", "porque": "p"}, {"acao": "soltar_modelos", "porque": "quarta"}]}, AGORA)
    assert qv.limite_swap() == 6.5
    assert [a["resultado"].split(":")[0] for a in r["acoes"]] == ["limite de swap", "recusada", "recusada"]
    assert all(d["quem"] == "claude" and d["porque"] for d in decisoes()) and len(decisoes()) == 3


def test_limite_guardado_fora_da_faixa_e_contido():
    db.kv_set(qv.CHAVE_LIMITE, 1.0)
    assert qv.limite_swap() == 5.0


# ---------------------------------------------------------------- quando acordar o Claude
def _d(nivel=1, fora=(), decisoes=()):
    return {"memoria": {"nivel": nivel}, "decisoes": list(decisoes), "metricas": [{"id": i, "ok": False} for i in fora]}


def _h(idade, fora=()):
    return {"quando": AGORA - idade, "fora": list(fora)}


@pytest.mark.parametrize("d,hist,motivo", [
    (_d(nivel=4), [], None),
    (_d(), [], "primeira análise"),
    (_d(), [_h(600)], None),
    (_d(), [_h(6 * 3600)], "ronda de 6 h"),
    (_d(fora=["swap_gb"]), [_h(600, ["swap_gb"])], None),
    (_d(fora=["swap_gb"]), [_h(3 * 3600)], "saiu da meta: swap_gb"),
    (_d(decisoes=[{"quem": "regra", "ts": AGORA - 60}]), [_h(3 * 3600)], "o vigia precisou agir"),
    (_d(fora=["swap_gb"]), [_h(3 * 3600 - 1)], None),                 # menos de 3 h da última: espera
    (_d(decisoes=[{"quem": "regra", "ts": AGORA - 60}]), [_h(600)], None),
    (_d(decisoes=[{"quem": "claude", "ts": AGORA - 60}]), [_h(600)], None),
    (_d(fora=["x"]), [_h(4 * 3600)] * 8, None),                      # teto do dia
])
def test_quando_chamar(d, hist, motivo):
    assert qc.precisa_chamar(d, hist, AGORA) == motivo


def test_resposta_que_nao_e_analise_da_erro():
    assert qc.ler_json('```json\n{"diagnostico":"ok"}\n```')["diagnostico"] == "ok"
    for ruim in ("oi", '{"x":1}', ""):
        with pytest.raises(ValueError):
            qc.ler_json(ruim)


def test_claude_roda_sem_ferramentas_e_so_pela_assinatura(monkeypatch):
    visto = {}
    monkeypatch.setattr(qc.hercules, "conferir_assinatura", lambda: visto.update(conferiu=True))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "nao-pode")

    def sh(cmd, cwd=None, timeout=0, env=None):
        visto.update(cmd=cmd, env=env)
        return type("P", (), {"stdout": json.dumps({"result": '{"diagnostico":"ok"}'})})()
    monkeypatch.setattr(qc.hercules, "_sh", sh)
    assert qc.perguntar(_d())["diagnostico"] == "ok"
    assert visto["conferiu"] and visto["cmd"][visto["cmd"].index("--tools") + 1] == "" and "ANTHROPIC_API_KEY" not in visto["env"]


# ---------------------------------------------------------------- ligado no Gateway
def test_rotas_pedem_token_e_a_analise_fica_guardada(monkeypatch):
    monkeypatch.setattr(ai_queue, "get_queue", lambda: Fila())
    avisos = []
    monkeypatch.setattr(main.whatsapp, "notify_admin", lambda *a, **k: avisos.append(a))
    c = TestClient(main.app)
    assert c.get("/v1/talos").status_code == 401
    assert c.post("/v1/talos/analise", json={}).status_code == 401
    assert c.get("/memoria", follow_redirects=False).headers["location"] == "/#talos"
    r = c.post("/v1/talos/analise", json={"risco": "alto", "diagnostico": "d", "acoes": []}, headers=ADM)
    assert r.status_code == 200 and len(avisos) == 1
    d = c.get("/v1/talos", headers=ADM).json()
    assert d["analise"]["risco"] == "alto" and len(d["historico"]) == 1 and len(d["metricas"]) == 19


@pytest.mark.parametrize("livre,swap,precisa,cabe", [
    (6.65, 5.09, 10.6, False),     # 22/12 18:25: entrou, o swap foi a 7,2 GB
    (7.76, 5.93, 10.6, False),     # 22/12 17:56: entrou, freado aos 6,8 GB
    (10.24, 6.53, 10.6, True),     # cabe quase todo: a fila não fica parada
    (8.51, 4.10, 10.6, True),      # 22/12 10:53: trabalhou sem mexer no swap
    (10.4, 8.0, 11.4, False),      # swap já no teto: seria cortado em seguida
    (3.0, 8.0, 4.9, True),         # modelo pequeno segue andando
])
def test_modelo_grande_nao_fura_a_trava_com_swap_pesado(livre, swap, precisa, cabe):
    q = ai_queue.AIQueue(ollama_url="http://ollama.test:11434", start_worker=False)
    assert q._cabe_apertado(mem(livre=livre, swap=swap), precisa) is cabe


# ---------------------------------------------------------------- semideus de verdade
def _semeia(n=130):
    for i in range(n, 0, -1):
        qv.gravar_leitura(Fila(), AGORA - i * 60, mem(swap=2.0))


def test_talos_aparece_entre_os_semideuses_com_as_medidas_dele():
    from gateway import semideuses
    qv.cadastrar()
    qv.cadastrar()                                  # ligar o Gateway duas vezes não duplica
    s = [x for x in semideuses.listar_semideuses() if x["app"] == "mac-mini"]
    assert len(s) == 1 and s[0]["nome"] == "Talos" and len(s[0]["slos"]) == 19
    assert "swap_gb" in {m["id"] for m in s[0]["slos"]}


def test_100_medidas_todas_medidas_de_verdade(tmp_path):
    from gateway.maturidade import mac_mini
    _semeia()
    ms = mac_mini.medir(AGORA, tmp_path)
    assert len(ms) == 100 and len({m[1] for m in ms}) == 100 and len({m[2] for m in ms}) == 100
    assert all(sum(1 for m in ms if m[0] == d["id"]) == 10 for d in mac_mini.DIMENSOES_MAC)
    assert all(m[6] for m in ms)
    v = {m[1]: m[3] for m in ms}
    assert v["swp_max24"] == 2.0 and v["liv_min1"] == 5.0 and v["lig_n24"] == 0 and v["trav_24h"] == 0


def test_sem_leitura_nao_conta_como_boa(tmp_path):
    from gateway import semideuses
    from gateway.maturidade import mac_mini
    r = mac_mini.avaliar({"now": AGORA, "info_s": semideuses.info_semideus("mac-mini")}, persistir=False, pasta=tmp_path)
    m = next(x for x in r["metricas"] if x["id"] == "mac_swp_max24")
    assert m["valor"] == "sem leitura" and m["ok"] is False and m["status"] == "warn"
    assert r["metricas"][0]["codigo"] == "MAC-001"


def test_travamento_velho_conta_na_semana_mas_nao_no_dia(tmp_path):
    import os
    from gateway.maturidade import mac_mini
    p = tmp_path / "configd-x.ips"
    p.write_text("x")
    os.utime(p, (AGORA - 2 * 86400, AGORA - 2 * 86400))
    v = {m[1]: m[3] for m in mac_mini.medir(AGORA, tmp_path)}
    assert v["trav_24h"] == 0 and v["trav_configd"] == 1 and v["trav_dias"] == 2.0


def test_medida_fora_da_meta_nao_abre_card_nem_chama_o_n2(monkeypatch):
    from gateway import atlas, semideuses
    qv.cadastrar()
    monkeypatch.setattr(atlas, "criar_delegacao", lambda **k: pytest.fail("não devia delegar"))
    monkeypatch.setattr(semideuses, "pedir_milagre", lambda *a, **k: pytest.fail("não devia abrir card"))
    monkeypatch.setattr(qv, "todas", lambda agora: [{"id": "swap_gb", "nome": "Swap", "valor": 5.0, "meta": "<= 4.5", "ok": False, "porque": "x"}])
    monkeypatch.setattr(qv.macmem, "estado", lambda: mem(swap=5.0))
    r = semideuses.diagnosticar_e_tratar("mac-mini")
    assert r["status"] == "atencao" and r["cards_criados"] == [] and r["delegacoes"] == []


def test_o_epico_do_gateway_continua_sendo_do_gateway():
    from gateway import odisseu
    qv.cadastrar()
    assert odisseu.descobrir_app([], "KAN-1")[0] != "mac-mini"
    assert odisseu.descobrir_app(["mac-mini"])[0] == "mac-mini"


def test_painel_tem_a_aba_do_talos():
    c = TestClient(main.app)
    assert '["talos","🗿 Talos (Mac)"]' in c.get("/").text
    assert "VIEW_TALOS" in c.get("/static/talos_painel.js").text


@pytest.mark.parametrize("livre,swap,wired", [(0.91, 3.55, 11.1), (0.98, 3.68, 11.05), (0.95, 3.88, 11.02), (0.83, 5.15, 11.46)])
def test_modelo_grande_trabalhando_normalmente_nao_e_cortado(livre, swap, wired):
    """Leituras reais de 22/12, 08:09 a 08:29: o 14b da esteira foi cortado 5 vezes sem o Mac estar em perigo."""
    q = Fila()
    assert qv.olhar(q, AGORA, mem(livre=livre, swap=swap, nivel=macmem.AVISO, wired=wired)) is False
    assert q.freadas == 0


def test_memoria_no_fim_de_verdade_ainda_freia():
    q = Fila()
    assert qv.olhar(q, AGORA, mem(livre=0.4, swap=3.0, nivel=macmem.AVISO, wired=11.5)) is True
    assert decisoes()[0]["regra"] == "livre_no_fim"


def test_o_conselheiro_usa_o_haiku(monkeypatch):
    import types
    visto = []
    monkeypatch.setattr(qc.hercules, "conferir_assinatura", lambda: None)
    monkeypatch.setattr(qc.hercules, "_env_assinatura", lambda: {})
    monkeypatch.setattr(qc.hercules, "_sh", lambda cmd, **k: visto.append(cmd) or types.SimpleNamespace(
        stdout=json.dumps({"result": '{"risco":"baixo","diagnostico":"ok"}'})))
    assert qc.perguntar({"memoria": {}})["risco"] == "baixo"
    assert visto[0][visto[0].index("--model") + 1] == "haiku"


def test_conselheiro_cai_para_agy_quando_claude_estoura_cota(monkeypatch, tmp_path):
    import types
    fake_bin = tmp_path / "agy"
    fake_bin.write_text("#!/bin/sh\n")
    monkeypatch.setattr(qc, "AGY_BIN", fake_bin)
    monkeypatch.setattr(qc.hercules, "conferir_assinatura", lambda: None)
    monkeypatch.setattr(qc.hercules, "_env_assinatura", lambda: {})
    chamadas = []

    def sh(cmd, **k):
        chamadas.append(cmd)
        if len(chamadas) == 1:
            return types.SimpleNamespace(stdout=json.dumps({"is_error": True, "result": "You've hit your weekly limit"}))
        return types.SimpleNamespace(stdout=json.dumps({
            "status": "SUCCESS",
            "response": '{"risco":"baixo","diagnostico":"Mac estável","causa":"Ollama fechado em modo calor","acoes":[{"acao":"nada","valor":null,"porque":"tudo normal"}],"recomendacao":""}',
        }))

    monkeypatch.setattr(qc.hercules, "_sh", sh)
    r = qc.perguntar({"memoria": {}})
    assert r["risco"] == "baixo" and r["causa"] == "Ollama fechado em modo calor"
    assert r["_modelo"] == "agy/claude-sonnet-5-5-low"
    assert len(chamadas) == 2 and "--model=claude-sonnet-5-5-low" in chamadas[1]


def _ativa(q, nome):
    import types
    q._active = types.SimpleNamespace(task_id=nome, model="phi4:14b", kind="generate")


def test_memoria_no_fim_freia_mesmo_quem_ja_foi_freado():
    q = Fila()
    qv.olhar(q, AGORA, mem(livre=0.47, swap=6.67, nivel=macmem.AVISO))
    assert q.teto is True and decisoes()[0]["regra"] == "livre_no_fim"


def test_age_antes_de_medir(monkeypatch):
    """22/12 18:02: com o Mac engasgado, a medição levou minutos e o freio esperava por ela."""
    ordem, q = [], Fila()
    monkeypatch.setattr(q, "frear", lambda teto=False: ordem.append("freou") or "t1")
    monkeypatch.setattr(qv, "gravar_leitura", lambda *a: ordem.append("mediu"))
    qv.olhar(q, AGORA, mem(livre=0.9, swap=7.8))
    assert ordem == ["freou", "mediu"]


def test_outra_tarefa_acaba_com_a_pausa():
    """22/12, 08:50: nada a soltar; 08:54: entrou o phi4 e o swap foi a 7,8 GB dentro da pausa de 10 min."""
    qv._serie.append((AGORA - 60, 5.0))
    q = Fila(tarefa=None)
    _ativa(q, "t1")
    assert qv.olhar(q, AGORA, mem(livre=0.8, swap=6.14)) is False
    assert qv.olhar(q, AGORA + 120, mem(livre=0.8, swap=6.2)) is False and q.freadas == 1      # mesma tarefa: espera
    _ativa(q, "t2")
    q.tarefa = "t2"
    assert qv.olhar(q, AGORA + 200, mem(livre=0.8, swap=6.2)) is True


def test_swap_piorando_acaba_com_a_pausa():
    qv._serie.append((AGORA - 60, 5.0))
    q = Fila(tarefa=None)
    _ativa(q, "t1")
    qv.olhar(q, AGORA, mem(livre=0.8, swap=6.14))
    qv.olhar(q, AGORA + 120, mem(livre=0.8, swap=6.7))
    assert q.freadas == 2


def test_no_teto_o_freio_e_forcado_e_explicado():
    q = Fila()
    assert qv.olhar(q, AGORA, mem(livre=0.9, swap=7.8)) is True and q.teto is True
    d = decisoes()[0]
    assert d["regra"] == "teto_swap" and "10 min" in d["resultado"]
    qv.zerar()
    qv._serie.append((AGORA + 400, 5.0))
    assert qv.olhar(q, AGORA + 500, mem(livre=0.9, swap=6.5)) is True and q.teto is False


def test_temperatura_entra_na_leitura_e_na_medida():
    qv.gravar_leitura(Fila(), 1_800_000_000, mem())
    assert db.one("SELECT temp_c FROM memoria_leituras")["temp_c"] == 68.4
    m = next(x for x in qv.metricas(1_800_000_000) if x["id"] == "temperatura_c")
    assert m["valor"] == 68.4 and m["ok"]


def test_sem_sensor_a_temperatura_nao_conta_como_boa(monkeypatch):
    monkeypatch.setattr(qv, "_sh", lambda *c: "")
    assert qv.temperatura() is None
    assert not next(x for x in qv.metricas(1_800_000_000) if x["id"] == "temperatura_c")["ok"]


def test_somar_programas_nao_confunde_agy_com_ollama():
    ps = (
        "524288 /Users/felipeflose/.local/bin/agy --print=Ollama fechado em modo calor\n"
        "1048576 /Applications/Ollama.app/Contents/Resources/ollama serve\n"
        "524288 /Applications/Ollama.app/Contents/Resources/llama-server --model x\n"
    )
    res = qv.somar_programas(ps)
    assert res["agy"] == 0.5 and res["Ollama (IA)"] == 1.5


def test_pressao_critica_forca_teto_e_freio_em_andamento_nao_gera_alerta_nada():
    qv._serie.append((AGORA - 60, 5.0))
    q = Fila()
    assert qv.olhar(q, AGORA, mem(livre=1.0, swap=6.3, nivel=macmem.CRITICO)) is True
    assert q.teto is True
    qv.zerar()
    qv._serie.append((AGORA - 60, 5.0))
    q2 = Fila(tarefa=None)
    q2._active = type("T", (), {"task_id": "t1", "model": "qwen2.5-coder:14b", "meta": {"freio_pedido": True}})()
    assert qv.olhar(q2, AGORA + 10, mem(livre=0.8, swap=7.2, nivel=macmem.CRITICO)) is False
    assert all(d["acao"] != "nada" for d in decisoes())


def test_critico_sem_alivio_nao_dispara_quando_talos_agiu_ou_freio_ativo():
    q = Fila()
    q.ocupada_local = lambda: True
    q._active = type("T", (), {"task_id": "t1", "model": "qwen2.5-coder:14b", "meta": {}})()
    m = mem(livre=0.9, swap=6.5, nivel=macmem.CRITICO)
    assert main._registrar_critico_sem_alivio(q, m, 0, True, AGORA) is False
    q._active.meta["freio_pedido"] = True
    assert main._registrar_critico_sem_alivio(q, m, 0, False, AGORA) is False
    assert audit.list_events(module="core") == []
    q._active.meta.clear()
    assert main._registrar_critico_sem_alivio(q, m, 0, False, AGORA) is True
    assert any(e["action"] == "memory_critical" for e in audit.list_events(module="core"))
