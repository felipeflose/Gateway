"""Métricas de resultado: cada cálculo, o semáforo, a tendência, cada consequência e a leitura de fora."""
import json
import re
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.conftest import pais
from gateway import atlas, audit, cerbero, config, db, disco, garimpo, main, resultado as R, resultado_coleta as C
from gateway.resultado import D, H, Med, SemLeitura

T = 1_797_900_000.0
APPS = ("falador", "investigador", "obsidian-graph", "pilulas", "gateway", "mac-mini")
HDR = {"Authorization": f"Bearer {config.ADMIN_TOKEN}"}


@pytest.fixture
def apps(monkeypatch):
    """Bancos das apps de mentira: {tabela: linhas}. Tabela ausente = ainda não existe."""
    pais(APPS)
    tabs = {}

    def ler(banco, tabela, sql, params=()):
        if tabela not in tabs:
            raise SemLeitura(f"a tabela {tabela} ainda não existe em {banco}")
        return [dict(r) for r in tabs[tabela]]
    monkeypatch.setattr(R, "ler_app", ler)
    monkeypatch.setattr(C, "ler_app", ler)
    return tabs


def medir(mid, t=T):
    m = R.POR_ID[mid]
    return m.medir(t, R.JANELAS[m.janela])


def gasto(dono, tokens, minutos, *, app=None, categoria="roteiro"):
    db.kv_set(C.KV_TOKENS, T)
    C.guardar(f"tokens_pagos:{dono}", T - H, tokens)
    tarefa(app or dono, minutos, categoria)


def tarefa(app, minutos, categoria="roteiro", model="phi4"):
    db.garantir_modelo(model)
    db.execute("INSERT INTO ai_tasks(task_id, app, model, category, kind, status, priority, created_at, finished_at, duration_s) "
               "VALUES(?,?,?,?,?,?,?,?,?,?)",
               (f"t{time.time_ns()}", app, model, categoria, "generate", "done", 3, T - H, T - H, minutos * 60))


def erro(i, motivo, *, app="gateway", vezes=1, quando=T - H, resolvido=None, resolucao=None, origem="fila", **mais):
    linha = {"erro_id": f"e{i}", "fingerprint": f"f{i}", "origem": origem, "agente": "a", "app": app, "acao_origem": "x", "motivo": motivo, "erro_bruto": motivo,
             "severidade": "alta", "categoria_erro": "rede_http", "ocorrencias": vezes, "criado_em": quando,
             "atualizado_em": resolvido or quando, "resolvido_em": resolvido, "status": "resolvido" if resolvido else "aberto",
             "contexto_json": json.dumps({"resolucao": resolucao} if resolucao else {}), **mais}
    db.execute(f"INSERT INTO tartaro_erros({','.join(linha)}) VALUES({','.join('?' * len(linha))})", tuple(linha.values()))


def delegacao(i, criado, *, origem="atlas", status="pendente", resolucao=None, fim=None):
    db.execute("INSERT INTO atlas_delegacoes(delegacao_id, titulo, alvo, acao_pedida, prioridade, status, origem, resolucao, criado_em, "
               "atualizado_em, concluido_em) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
               (f"d{i}", "t", f"a{i}", "x", "alta", status, origem, resolucao, criado, fim or criado, fim))


def auditar(ts, action, **c):
    linha = {"ts": ts, "module": "sdlc", "action": action, **c}
    db.execute(f"INSERT INTO audit_events({','.join(linha)}) VALUES({','.join('?' * len(linha))})", tuple(linha.values()))


def leitura(ts, swap=1.0, disco_gb=50.0):
    db.execute("INSERT INTO memoria_leituras(ts, nivel, livre_gb, wired_gb, programas, swap_gb, disco_gb) VALUES(?,1,1,1,'[]',?,?)", (ts, swap, disco_gb))


# ---------------------------------------------------------------- contas de base
def test_catalogo_tem_as_26_metricas_e_toda_metrica_tem_consequencia():
    assert len(R.METRICAS) == len(R.POR_ID) == 26
    por_app = {a: sum(m.app == a for m in R.METRICAS) for a in APPS}
    assert por_app == {"falador": 5, "investigador": 4, "obsidian-graph": 4, "pilulas": 4, "gateway": 5, "mac-mini": 4}
    for m in R.METRICAS:
        assert m.janela in R.JANELAS and m.sinal in ("<=", ">=")
        assert m.consequencia in ("tartaro", "delegacao", "bloqueio") and m.guardiao
        assert (m.consequencia == "bloqueio") == bool(m.acao)


def test_sem_nenhum_dado_tudo_fica_sem_dados_e_nada_e_inventado(apps):
    foto = R.medir_tudo(T)
    for x in (x for g in foto["semideuses"] for x in g["metricas"]):
        if x["id"] in ("inv_erros_sem_dono", "gw_idade_delegacoes"):      # contagem do próprio banco: zero é zero mesmo
            assert x["semaforo"] == "verde" and x["valor"] == 0
        else:
            assert (x["estado"], x["valor"], x["texto"]) == ("sem_dados", None, "sem dados ainda"), x["id"]
            assert x["motivo"] and not x["motivo"].startswith("erro ao calcular"), x
    assert R.aplicar(foto) == []


@pytest.mark.parametrize("mid,valor,cor", [
    ("fal_retrabalho", 30, "verde"), ("fal_retrabalho", 45, "amarelo"), ("fal_retrabalho", 46, "vermelho"),
    ("obs_fonte", 80, "verde"), ("obs_fonte", 60, "amarelo"), ("obs_fonte", 50, "vermelho"),
    ("mac_quedas", 0, "verde"), ("mac_quedas", 1, "vermelho")])
def test_semaforo(mid, valor, cor):
    assert R.semaforo(R.POR_ID[mid], Med(valor, "")) == cor


def test_semaforo_do_custo_usa_o_pior_dos_dois_e_gasto_sem_entrega_e_vermelho():
    m = R.POR_ID["fal_custo_video"]
    assert R.semaforo(m, Med(10, "", segundo=(100, 60))) == "vermelho"
    assert R.semaforo(m, Med(10, "", segundo=(50, 60))) == "verde"
    assert R.semaforo(m, Med(None, "", estourou=True)) == "vermelho"


def test_tendencia_diz_direcao_e_se_melhorou():
    menos, mais = R.POR_ID["fal_retrabalho"], R.POR_ID["obs_fonte"]
    assert R.tendencia(menos, Med(20, ""), Med(40, ""))["direcao"] == "descendo"
    assert R.tendencia(menos, Med(20, ""), Med(40, ""))["melhorou"] is True
    assert R.tendencia(mais, Med(20, ""), Med(40, ""))["melhorou"] is False
    assert R.tendencia(mais, Med(40, ""), Med(40, ""))["direcao"] == "estavel"
    assert R.tendencia(mais, Med(40, ""), None)["direcao"] is None


# ---------------------------------------------------------------- falador
def test_fal_custo_divide_tokens_e_gpu_pelos_videos_prontos(apps):
    apps["pipeline_runs"] = [{"item_id": str(i), "status": s, "finished_at": q} for i, (s, q) in
                             enumerate([("done", T - H), ("done", T - 2 * H), ("error", T - H), ("done", T - 9 * D)])]
    gasto("falador", 80_000, 50)
    tarefa("falador", 999, model="nvidia/x")            # roda fora do Mac: não é GPU daqui
    db.execute("INSERT INTO ai_usage(ts, app, provider, model, input_tokens, output_tokens) VALUES(?,?,?,?,?,?)", (T - H, "falador", "gemini", "g", 15_000, 5_000))
    r = medir("fal_custo_video")
    assert (r.valor, r.segundo, r.amostra) == (50_000, (25, 60), 2)


def test_fal_custo_sem_video_pronto_estoura(apps):
    apps["pipeline_runs"] = []
    gasto("falador", 80_000, 50)
    r = medir("fal_custo_video")
    assert r.valor is None and r.estourou and "0 vídeo" in r.texto


def test_fal_tempo_e_a_mediana_e_ignora_documento_relido_depois(apps):
    apps["pipeline_runs"] = [{"item_id": str(i), "status": "done", "finished_at": T - H} for i in range(4)]
    apps["source_documents"] = [{"item_id": str(i), "first_seen": T - H - h * H} for i, h in enumerate((1, 3, 10, -5))]
    r = medir("fal_tempo_video")
    assert r.valor == 3 and r.amostra == 3


def test_fal_retrabalho_soma_roteiros_e_takes(apps):
    apps["script_attempts"] = [{"ts": T - H, "outcome": o} for o in ("approved", "rejected", "rejected")] + [{"ts": T - 8 * D, "outcome": "rejected"}]
    apps["video_refinement_cycles"] = [{"created_at": T - H, "approved": a} for a in (True, True)]
    assert medir("fal_retrabalho").valor == 40


def test_fal_fila_mostra_o_mais_velho(apps):
    C.guardar("falador_fila_desde", T - 60, T - 50 * H, {"esperando": 3, "mais_velho": "x.pdf"})
    r = medir("fal_fila")
    assert r.valor == 50 and r.amostra == 3 and "x.pdf" in r.detalhe
    C.guardar("falador_fila_desde", T, 0, {"esperando": 0, "mais_velho": None})
    assert medir("fal_fila").valor == 0


def test_fal_disco_projeta_e_exige_dois_dias_de_serie(apps):
    leitura(T - 60, disco_gb=20)
    for h in range(0, 24):
        C.guardar("falador_renders_gb", T - 23 * H + h * H, 10 + h / 24)
    with pytest.raises(SemLeitura, match="2 dias"):
        medir("fal_disco")
    for h in range(24, 145):
        C.guardar("falador_renders_gb", T - h * H, 10 - (h - 23) / 24)     # 1 GB por dia
    assert medir("fal_disco").valor == pytest.approx(20, abs=0.3)


# ---------------------------------------------------------------- investigador
def test_inv_custo_conta_achado_e_nao_card(apps):
    apps["events"] = [{"job_id": "a", "ts": T - H}, {"job_id": "a", "ts": T - H}, {"job_id": "velho", "ts": T - 9 * D}]
    apps["jobs"] = [{"job_id": "b", "created_at": T - H}]
    apps["biblioteca"] = [{"job_id": "a", "criado": T - H}]
    gasto("investigador", 30_000, 10)
    r = medir("inv_custo_achado")
    assert (r.valor, r.segundo[0], r.amostra) == (15_000, 5, 2)


def test_inv_card_velho_em_dias(apps):
    C.guardar("investigador_card_desde", T, T - 9 * D, {"card": "KAN-1"})
    r = medir("inv_card_velho")
    assert r.valor == 9 and "KAN-1" in r.detalhe


def test_inv_links_mortos_e_repetidos(apps):
    j = lambda i, url, st="ok", q=T - H: {"job_id": i, "url": url, "status": st, "created_at": q}  # noqa: E731
    apps["jobs"] = [j("0", "http://a/1", q=T - 20 * D), j("1", "http://a/1?utm=x"), j("2", "http://a/2", "erro"), j("3", "http://a/3", "erro"), j("4", "http://a/4")]
    apps["events"] = [{"job_id": "2", "detalhe": '{"erro": "download"}'}, {"job_id": "3", "detalhe": '{"erro": "ia"}'}]
    r = medir("inv_links_ruins")
    assert r.valor == 50 and "1 sem download e 1 repetidos em 4" in r.detalhe


def test_inv_erros_agrupa_por_causa_e_ignora_o_que_tem_dono(apps):
    delegacao(1, T - H)
    erro(1, "falhou no item 123", app="investigador", vezes=40)
    erro(2, "falhou no item 456", app="investigador", vezes=20)                       # mesma causa, outro número
    erro(3, "outra coisa", app="investigador", vezes=9, delegacao_id="d1")              # tem dono
    erro(4, "corrigido", app="investigador", vezes=9, resolvido=T - 60)
    erro(5, "uma vez só", app="investigador")
    erro(6, "aviso nosso", app="investigador", vezes=9, origem="resultado")
    r = medir("inv_erros_sem_dono")
    assert r.valor == 1 and r.detalhe.startswith("60x")


# ---------------------------------------------------------------- obsidian
def nota(nome, texto, nasceu=T - H, mudou=T - 20 * D):
    return {"nome": nome + ".md", "texto": texto, "nasceu": nasceu, "mudou": mudou}


def test_analisar_vault_acha_orfa_link_quebrado_e_fonte():
    r = C.analisar_vault([
        nota("pasta_A", "ver [[B|outro nome]] e [[sumiu]]"), nota("B", "fonte: livro"), nota("C", "https://x.y"),
        nota("D", "`[[exemplo]]`\n```\nx = [[bloco]]\n```\nmatriz [['a', 'b']]"), nota("E", "volta para [[A]]")])
    assert [o["nota"] for o in r["orfas"]] == ["C.md", "D.md"]
    assert [(q["nota"], q["link"]) for q in r["quebrados"]] == [("pasta_A.md", "sumiu")]
    assert (r["com_fonte"], r["total"]) == (2, 5)


def test_pares_parecidos_so_pega_quase_copia():
    base = " ".join(f"palavra{i}" for i in range(100))
    outro = " ".join(f"termo{i}" for i in range(100))
    p = C.pares_parecidos({"a": base, "b": base + " fim", "c": outro, "d": "curta", "e": "curta"})
    assert [(x, y) for x, y, _ in p] == [("a", "b")]


def test_metricas_do_vault_leem_a_coleta(apps, tmp_path, monkeypatch):
    corpo = " ".join(f"p{i}" for i in range(50))
    for n, txt in {"A": "[[sumiu]] " + corpo, "B": "[[sumiu]] " + corpo, "C": "fonte: x"}.items():
        (tmp_path / f"{n}.md").write_text(txt)
    monkeypatch.setattr(C, "VAULT", tmp_path)
    agora = time.time()
    C.coletar_vault(agora)
    assert medir("obs_orfas", agora + 5).valor == 3
    assert medir("obs_links_quebrados", agora + 3 * D).valor == pytest.approx(3, abs=0.1)
    assert medir("obs_fonte", agora).valor == 33.3
    assert medir("obs_duplicatas", agora).valor == 1
    with pytest.raises(SemLeitura, match="nenhuma nota nova"):
        medir("obs_orfas", agora + 8 * D)


# ---------------------------------------------------------------- pilulas
@pytest.fixture
def pilulas(apps):
    ev = [("p1", "pautada", 60, ""), ("p1", "renderizada", 40, ""), ("p1", "encomendada", 39, "legenda cortada"), ("p1", "renderizada", 30, ""),
          ("p1", "conferida", 29, ""), ("p1", "publicada", 10, ""), ("p2", "pautada", 50, ""), ("p2", "bloqueada", 45, "claim sem fonte"),
          ("p3", "conferida", 31, ""), ("p3", "aguardando_aprovacao", 30, "")]
    apps["pilula_eventos"] = [{"pilula_id": p, "estado": e, "quando": T - h * H, "detalhe": d} for p, e, h, d in ev]
    return apps


def test_pil_custo_tempo_reprovacao_e_fila(pilulas):
    gasto("pilulas", 9_000, 30)
    c = medir("pil_custo")
    assert (c.valor, c.segundo) == (9_000, (30, 45))
    assert medir("pil_tempo").valor == 50
    rep = medir("pil_reprovacao")
    assert rep.valor == 50 and "1x legenda cortada" in rep.detalhe and "1x claim sem fonte" in rep.detalhe
    assert medir("pil_fila_aprovacao").valor == 30


# ---------------------------------------------------------------- gateway
def test_gw_custo_card_conta_card_distinto_da_esteira(apps):
    for a, alvo in (("aprovado", "KAN-1"), ("aplicado", "KAN-1"), ("aplicado", "KAN-2"), ("falhou", "KAN-3")):
        auditar(T - H, a, target=alvo)
    gasto("esteira", 10_000, 60, app="gateway", categoria="sdlc")
    tarefa("gateway", 500, "chat")
    r = medir("gw_custo_card")
    assert (r.valor, r.segundo[0], r.amostra) == (5_000, 30, 2) and "1 card(s) falharam" in r.detalhe


def test_gw_idade_das_delegacoes_por_guardiao(apps):
    delegacao(1, T - 10 * H, origem="atlas")
    delegacao(2, T - 30 * H, origem="odisseu")
    delegacao(3, T - 90 * H, origem="odisseu")
    delegacao(4, T - 900 * H, status="concluida", fim=T - 5 * H)
    r = medir("gw_idade_delegacoes")
    assert r.valor == 30 and r.amostra == 3 and "odisseu 2" in r.detalhe
    assert medir("gw_idade_delegacoes", T - 6 * H).amostra == 4      # na hora de antes, a 4 ainda estava pendente


def test_gw_repetidos_conta_so_o_que_segue_sem_correcao(apps):
    erro(1, "queda da rede 10", vezes=6)
    erro(2, "queda da rede 20", vezes=2)
    erro(3, "já corrigido", vezes=2, resolvido=T - 60)
    assert medir("gw_erros_repetidos").valor == 70                    # (8 - 1) de 10


def test_gw_recuperar_ignora_o_que_o_felipe_resolveu_ou_mandou_parar(apps):
    erro(1, "a", quando=T - 5 * H, resolvido=T - 4 * H, resolucao="Hércules (trabalho x)")
    erro(2, "b", quando=T - 90 * H, resolvido=T - 4 * H, resolucao="na mão")
    auditar(T - 3 * H, "app_down", app="falador")
    auditar(T - 3 * H + 600, "app_up", app="falador")
    auditar(T - 2 * H, "app_stopped", app="pilulas")
    auditar(T - 2 * H + 10, "app_down", app="pilulas")
    auditar(T - H, "app_up", app="pilulas")
    r = medir("gw_tempo_recuperar")
    assert r.amostra == 2 and r.valor == 35                           # mediana de 60 e 10 minutos


def test_gw_alertas_copia_consolidada_nao_e_acao(apps):
    delegacao(1, T - H, status="concluida", resolucao="corrigido no commit x", fim=T - 60)
    delegacao(2, T - H, status="concluida", resolucao="Consolidada: duplicata de d1", fim=T - 60)
    delegacao(3, T - H)
    delegacao(4, T - H, status="em_andamento")
    r = medir("gw_alerta_acionavel")
    assert r.valor == 50 and "1 eram cópia" in r.detalhe


# ---------------------------------------------------------------- mac
def test_mac_ssd_projeta_ate_zero(apps):
    for h in range(0, 100):
        leitura(T - h * H, disco_gb=20 + 2 * h / 24)                 # perde 2 GB por dia
    assert medir("mac_dias_ssd").valor == pytest.approx(10, abs=0.2)


def test_mac_ssd_parado_nao_tem_data_e_serie_curta_nao_projeta(apps):
    leitura(T - H)
    with pytest.raises(SemLeitura, match="2 dias"):
        medir("mac_dias_ssd")
    leitura(T - 60 * H)
    assert medir("mac_dias_ssd").valor == R.TETO_DIAS


def test_mac_swap_e_tempo_acima_de_4gb_com_cobertura_minima(apps):
    for i in range(700):
        leitura(T - i * 60, swap=5 if i < 140 else 4)
    with pytest.raises(SemLeitura, match="precisa de metade"):
        medir("mac_swap")
    for i in range(700, 1400):
        leitura(T - i * 60, swap=5 if i < 840 else 4)
    assert medir("mac_swap").valor == 20


def test_mac_quedas_junta_relatorios_do_mesmo_travamento(apps, tmp_path, monkeypatch):
    monkeypatch.setattr(C.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": "", "returncode": 0})())
    hora = lambda s: time.strftime("%Y-%m-%d %H:%M:%S.00 -0300", time.gmtime(T - 5 * D - 3 * H + s))  # noqa: E731
    ips = '{"timestamp":"%s"}\n{"termination" : {"code":1,"indicator":"monitoring timed out"}}'
    (tmp_path / "configd-1.ips").write_text(ips % hora(0))
    (tmp_path / "WindowServer-1.ips").write_text(ips % hora(34))
    (tmp_path / "panic-full-1.panic").write_text('{"timestamp":"%s"}\n{"panicString" : "panic(cpu 3 caller 0xff): watchdog timeout\\nresto"}' % hora(9000))
    C.coletar_quedas(T, tmp_path)
    r = medir("mac_quedas")
    assert r.valor == 2 and r.amostra == 3
    assert "watchdog timeout" in r.detalhe and "monitoring timed out" in r.detalhe and "resto" not in r.detalhe
    assert R.avaliar(R.POR_ID["mac_quedas"], T)["tendencia"]["direcao"] is None      # ninguém media 30 dias atrás


def test_datas_do_last_adivinha_o_ano():
    agora = time.mktime((2027, 1, 2, 0, 0, 0, 0, 0, -1))
    d = C.datas_do_last("reboot time                                Wed Dec 30 23:57\nshutdown time   Mon Nov  2 19:08\n", agora)
    assert len(d) == 1 and 0 < agora - d[0] < 5 * D


def test_mac_backup_so_conta_o_conferido(apps):
    auditar(T - 40 * H, "backup_postgres", status="ok", kind="6 bancos")
    auditar(T - 2 * H, "backup_postgres", status="erro", kind="6 bancos")
    assert medir("mac_backup").valor == 40


# ---------------------------------------------------------------- coleta
def test_tokens_conta_cada_resposta_uma_vez_e_separa_por_dono():
    def linha(projeto, mid, saida):
        uso = {"input_tokens": 1, "cache_creation_input_tokens": 10, "cache_read_input_tokens": 9999, "output_tokens": saida}
        return {"projeto": projeto, "ts": "2026-12-20T10:15:00.000Z", "bruto": json.dumps({"message": {"id": mid, "usage": uso}})}
    vistos = set()
    r = C.somar_tokens([linha("-Users-x-Falador", "m1", 5), linha("-Users-x-Falador", "m1", 50), linha("-Users-x-outra", "m2", 7),
                        linha("-Users-x-Gateway-data-claude-jira", "m3", 9), {"projeto": "-Users-x-Falador", "ts": "", "bruto": "{ruim"}], vistos)
    assert {k[0]: v for k, v in r.items()} == {"falador": 61, "esteira": 20}
    assert C.somar_tokens([linha("-Users-x-Falador", "m1", 50)], vistos) == {}


def test_coletar_tokens_repetido_nao_dobra_a_soma():
    agora = time.time()
    db.execute("INSERT INTO claude_sessoes(sessao) VALUES('s')")
    db.execute("INSERT INTO claude_conversas(chave, sessao, projeto, ts, tipo, bruto) VALUES(?,?,?,?,?,?)",
               ("c1", "s", "-Users-x-Falador", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(agora - H)), "assistant",
                json.dumps({"message": {"id": "m", "usage": {"output_tokens": 70}}})))
    C.coletar_tokens(agora)
    C.coletar_tokens(agora + 60)
    assert R.tokens("falador", agora, D) == 70


def test_coletor_que_falha_nao_derruba_os_outros_e_explica_na_tela(apps, monkeypatch):
    def ruim(agora):
        raise RuntimeError("pasta sumiu")
    vezes = []
    monkeypatch.setattr(C, "COLETORES", {"renders": (H, ruim), "vault": (H, vezes.append)})
    C.coletar(T)
    C.coletar(T + 900)
    assert vezes == [T]                                               # o que deu certo espera a hora dele
    assert "pasta sumiu" in R.avaliar(R.POR_ID["fal_disco"], T)["motivo"]


def test_fila_do_falador_so_tem_documento_que_nao_foi_processado(apps, tmp_path, monkeypatch):
    pasta = tmp_path / "Library/CloudStorage/GoogleDrive-x/Meu Drive/MBA/Novidades de IA"
    pasta.mkdir(parents=True)
    for n in ("feito.pdf", "espera.pdf", ".oculto.pdf", "nota.txt"):
        (pasta / n).write_text("x")
    apps["processed_news_ledger"] = [{"filename": "feito.pdf"}]
    monkeypatch.setattr(C.Path, "home", lambda: tmp_path)
    C.coletar_fila_falador(T)
    assert C.ultima("falador_fila_desde", T)["detalhe"] == {"esperando": 1, "mais_velho": "espera.pdf"}


def test_card_mais_velho_vem_do_epico_do_manifesto(apps):
    db.execute("UPDATE apps SET manifest=? WHERE name='investigador'", (json.dumps({"jira_epic": "KAN-24"}),))
    pedidos = []

    class Jira:
        def buscar(self, jql):
            pedidos.append(jql)
            return [{"key": "KAN-9", "fields": {"created": "2026-12-01T10:00:00.000-0300"}}]
    C.coletar_card_investigador(T, Jira())
    c = C.ultima("investigador_card_desde", T)
    assert "parent = KAN-24" in pedidos[0] and c["detalhe"]["card"] == "KAN-9" and c["valor"] == C.epoch("2026-12-01T13:00:00Z")


# ---------------------------------------------------------------- consequências
def foto(mid, cor, t, texto="valor ruim", estado="ok"):
    m = R.POR_ID[mid]
    x = {"id": mid, "estado": estado, "semaforo": cor, "valor": 1.0, "texto": texto, "detalhe": "d"}
    return {"calculado_em": t, "semideuses": [{"app": m.app, "metricas": [x]}]}


def episodio(mid):
    return db.one("SELECT * FROM resultado_episodios WHERE metrica=? ORDER BY aberto_em DESC", (mid,))


@pytest.mark.parametrize("m", [m for m in R.METRICAS if m.consequencia == "tartaro"], ids=lambda m: m.id)
def test_fora_da_meta_vai_para_o_tartaro_e_fecha_quando_volta(apps, m):
    assert R.aplicar(foto(m.id, "vermelho", T))[0]["acao"] == "tartaro"
    e = db.one("SELECT * FROM tartaro_erros WHERE erro_id=?", (episodio(m.id)["erro_id"],))
    assert (e["origem"], e["acao_origem"], e["app"], e["status"]) == ("resultado", m.id, m.app, "aberto")
    assert R.aplicar(foto(m.id, "verde", T + 900))[0]["acao"] == "recuperada"
    assert db.one("SELECT status FROM tartaro_erros WHERE erro_id=?", (e["erro_id"],))["status"] == "resolvido"
    assert episodio(m.id)["fechado_em"] == T + 900


@pytest.mark.parametrize("m", [m for m in R.METRICAS if m.consequencia == "delegacao"], ids=lambda m: m.id)
def test_fora_da_meta_delega_para_o_guardiao_dono(apps, m):
    R.aplicar(foto(m.id, "vermelho", T))
    d = db.one("SELECT * FROM atlas_delegacoes WHERE delegacao_id=?", (episodio(m.id)["delegacao_id"],))
    assert (d["origem"], d["app"], d["status"], d["prioridade"]) == (m.guardiao, m.app, "pendente", "alta")
    assert m.meta_texto in d["acao_pedida"]
    R.aplicar(foto(m.id, "verde", T + 900))
    assert db.one("SELECT status FROM atlas_delegacoes WHERE delegacao_id=?", (d["delegacao_id"],))["status"] == "concluida"


def test_consequencia_sai_uma_vez_por_episodio_e_de_novo_se_piorar(apps):
    m = "fal_retrabalho"
    assert len(R.aplicar(foto(m, "amarelo", T))) == 1
    assert R.aplicar(foto(m, "amarelo", T + 900)) == []
    assert len(R.aplicar(foto(m, "vermelho", T + 1800))) == 1
    assert R.aplicar(foto(m, "vermelho", T + 2700)) == [] and R.aplicar(foto(m, "amarelo", T + 3600)) == []
    assert R.aplicar(foto(m, "vermelho", T + 4500)) == []             # oscilar não vira enxurrada
    assert db.one("SELECT COUNT(*) AS n FROM resultado_episodios")["n"] == 1


def test_ficar_sem_dados_nao_fecha_o_episodio(apps):
    R.aplicar(foto("fal_fila", "vermelho", T))
    R.aplicar(foto("fal_fila", None, T + 900, estado="sem_dados"))
    assert episodio("fal_fila")["fechado_em"] is None


def test_ssd_no_fim_bloqueia_download_opcional_e_libera_depois(apps, monkeypatch):
    agora = time.time()
    monkeypatch.setattr(disco, "livre_gb", lambda *a, **k: 500.0)
    db.garantir_modelo("novo:7b")
    db.execute("INSERT INTO garimpo(model, status, prioridade, tamanho_gb, atualizado) VALUES('novo:7b','novo',1,4,?)", (agora,))
    assert R.bloqueado("baixar_arma_nova") is None and garimpo._proximo() == "novo:7b"

    R.aplicar(foto("mac_dias_ssd", "vermelho", agora, texto="5 dias"))
    assert "5 dias" in R.bloqueado("baixar_arma_nova")
    assert garimpo._proximo() == ""
    baixou = []
    r = cerbero.preparar_e_instalar_arma("qwen2.5-coder:1.5b", instalados_override=[], sincrono=True, pull_fn=lambda *a, **k: baixou.append(a))
    assert r["status"] == "bloqueado_resultado" and not baixou

    R.aplicar(foto("mac_dias_ssd", "verde", agora + 1))
    assert R.bloqueado("baixar_arma_nova") is None and garimpo._proximo() == "novo:7b"


def test_bloqueio_cai_sozinho_se_a_medicao_parar(apps):
    R.aplicar(foto("mac_dias_ssd", "vermelho", time.time() - R.BLOQUEIO_VALE_S - 60))
    assert R.bloqueado("baixar_arma_nova") is None


def test_rodar_liga_medicao_real_a_consequencia(apps, monkeypatch):
    monkeypatch.setattr(C, "COLETORES", {})
    agora = time.time()
    C.guardar("falador_fila_desde", agora, agora - 100 * H, {"esperando": 1, "mais_velho": "x.pdf"})
    f = R.rodar(agora)
    assert {"fal_fila"} == {c["metrica"] for c in f["consequencias"]}
    assert episodio("fal_fila")["semaforo"] == "vermelho"


# ---------------------------------------------------------------- leitura de fora e tela
def test_endpoints_de_leitura(apps, monkeypatch):
    monkeypatch.setattr(C, "COLETORES", {})
    c = TestClient(main.app)
    assert c.get("/v1/admin/resultados").status_code == 401
    assert c.post("/v1/admin/resultados/recalcular").status_code == 401
    assert c.post("/v1/admin/resultados/recalcular", headers=HDR).status_code == 200
    r = c.get("/v1/resultados").json()
    assert r["total"] == 26 and r["verde"] + r["amarelo"] + r["vermelho"] + r["sem_dados"] == 26
    assert [g["app"] for g in r["semideuses"]] == list(APPS)
    campos = {"nome", "valor", "texto", "janela", "meta", "meta_texto", "semaforo", "tendencia", "consequencia", "guardiao", "episodio"}
    assert all(campos <= set(x) for g in r["semideuses"] for x in g["metricas"])
    assert len(c.get("/v1/resultados/falador").json()["metricas"]) == 5
    assert c.get("/v1/resultados/nao_existe").status_code == 404


def test_ler_o_endpoint_nao_dispara_consequencia(apps):
    C.guardar("falador_fila_desde", time.time() - 1, 1.0, {"esperando": 1, "mais_velho": "x"})
    assert TestClient(main.app).get("/v1/resultados").json()["vermelho"] >= 1
    assert db.one("SELECT COUNT(*) AS n FROM resultado_episodios")["n"] == 0


def test_banco_tela_e_documentacao():
    assert {"resultado_coletas", "resultado_episodios"} <= set(db.PKS)
    assert {f[1] for f in db.FKS if f[0] == "resultado_episodios"} == {"app", "erro_id", "delegacao_id"}
    raiz = Path(__file__).resolve().parent.parent
    js = (raiz / "gateway/static/omega_painel.js").read_text()
    assert "Métricas de resultado" in js and "/v1/admin/resultados" in js and "${resSecao(resultados)}" in js
    doc = (raiz / "docs/METRICAS_RESULTADO.md").read_text()
    for m in R.METRICAS:
        linha = next((x for x in doc.splitlines() if x.startswith(f"| {m.nome} |")), "")
        assert m.meta_texto in linha and m.janela in linha, m.id
    assert re.search(r"/v1/resultados", (raiz / "docs/IRIS.md").read_text())
