"""💪 Hércules: escolhe o erro que mais pesa, conserta numa cópia, passa nas travas, aplica, confere e desfaz se piorar."""
import json
import subprocess
import time

import pytest

from gateway import db, hercules, tartaro


def _git(repo, *a):
    return subprocess.run(["git", *a], cwd=repo, capture_output=True, text=True, check=True).stdout


REAL = hercules.ROOT
CHAMAR_CLAUDE = hercules.chamar_claude          # o de verdade, para o teste da assinatura (que finge o _sh)
CHAMAR_NVIDIA = hercules.chamar_nvidia          # o de verdade (com nvidia.trabalhar falso)


def _estado_real():
    # HEAD e worktrees dos outros mudam a toda hora (Jano, esteira, sessões): só conta o rastro que um teste deixaria
    arvores = [l for l in str(_git(REAL, "worktree", "list")).splitlines() if "hercules" in l]
    return _git(REAL, "log", "--all", "--author=t@t", "--format=%H"), _git(REAL, "branch", "--list", "hercules/*"), arvores


@pytest.fixture(autouse=True)
def nunca_chama_modelo_de_verdade(monkeypatch):
    def nao(*a, **k):
        raise AssertionError("teste chamou modelo de verdade")
    monkeypatch.setattr(hercules, "chamar_nvidia", nao)
    monkeypatch.setattr(hercules, "chamar_claude", nao)
    monkeypatch.setattr(hercules, "chamar_n2", nao)


@pytest.fixture(autouse=True)
def nunca_mexe_no_gateway_real():
    antes = _estado_real()
    yield
    assert _estado_real() == antes, "o teste mexeu no git do Gateway real"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    r = tmp_path / "gw"
    (r / "gateway").mkdir(parents=True)
    (r / "tests").mkdir()
    (r / "gateway" / "fila.py").write_text("def limite():\n    return 1\n")
    (r / "tests" / "test_fila.py").write_text("def test_x():\n    assert True\n")
    _git(r, "init", "-q", "-b", "main")
    _git(r, "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A")
    _git(r, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "base")
    monkeypatch.setattr(hercules, "ROOT", r)
    monkeypatch.setattr(hercules, "OBRA", tmp_path / "obra")
    monkeypatch.setattr(hercules, "LOCK", tmp_path / "obra" / "h.lock")
    hercules._tabela()
    for _ in range(30):
        tartaro.registrar_erro(origem="panteao", agente="socrates", erro_bruto="HTTP Error 502: Bad Gateway", capturar_infra=False)
    tartaro.registrar_erro(origem="core", agente="hestia", erro_bruto="disk_cleanup: 24.4 → 24.4 GB livres (alvo 25)", capturar_infra=False)
    return r


def _claude(arquivos=None):
    arquivos = arquivos or {"gateway/fila.py": "def limite():\n    return 2\n", "tests/test_fila.py": "def test_x():\n    assert 2 == 2\n"}
    chamadas = []
    def f(cwd, prompt):
        chamadas.append(prompt)
        for nome, txt in arquivos.items():
            (cwd / nome).parent.mkdir(parents=True, exist_ok=True)
            (cwd / nome).write_text(txt)
        return {"result": '{"causa": "retry sem espera", "o_que_mudei": "espera entre tentativas", "arquivos": ["gateway/fila.py"], "teste": "tests/test_fila.py::test_x"}', "total_cost_usd": 0.42}
    f.chamadas = chamadas
    return f


def ok_testes(_):
    return set(), ""


def test_escolhe_o_que_mais_pesa_conserta_e_aplica(repo):
    f = hercules.escolher()
    assert (f["categoria"], f["agente"]) == ("rede_http", "socrates")
    reinicios = []
    cl = _claude()
    t = hercules.trabalhar(f, n1=cl, reinicia=lambda: reinicios.append(1) or 0, rodar_testes=ok_testes)
    assert t["status"] == "aplicado", t.get("erro")
    assert (repo / "gateway" / "fila.py").read_text().endswith("return 2\n")      # chegou no Gateway real
    assert "Hércules" in _git(repo, "log", "-1", "--format=%an") and reinicios == [1]
    assert "502" in cl.chamadas[0] and "PEDIDO DE AJUDA" not in cl.chamadas[0] and "EXCEÇÃO À REGRA DA ESTEIRA" in cl.chamadas[0]
    assert not list((hercules.OBRA).glob("*/gateway"))                              # a cópia foi embora
    linha = db.one("SELECT status, custo_usd, arquivos FROM hercules_trabalhos WHERE trabalho_id=?", (t["trabalho_id"],))
    assert linha["status"] == "aplicado" and linha["custo_usd"] == 0.42 and "gateway/fila.py" in linha["arquivos"]
    assert hercules.escolher()["agente"] == "hestia", "a mesma família não volta no mesmo dia"


@pytest.mark.parametrize("arquivos,antes,depois,motivo", [
    ({"gateway/fila.py": "x = 1\n"}, set(), set(), "sem teste"),
    ({".env": "TOKEN=1\n", "tests/test_fila.py": "def test_x(): pass\n"}, set(), set(), "fora do permitido"),
    (None, {"tests/test_a.py::velho"}, {"tests/test_a.py::velho", "tests/test_b.py::novo"}, "agora falham"),
])
def test_travas_seguram_o_que_nao_presta(repo, arquivos, antes, depois, motivo):
    seq = iter([(antes, ""), (depois, ""), (depois, "")])
    t = hercules.trabalhar(hercules.escolher(), n1=_claude(arquivos), claude=_claude(arquivos), reinicia=lambda: 0, rodar_testes=lambda _: next(seq))
    assert t["status"] == "reprovado" and motivo in t["erro"]
    assert (repo / "gateway" / "fila.py").read_text().endswith("return 1\n")      # nada chegou no Gateway real


def test_sem_mudanca_quando_a_causa_nao_e_codigo(repo):
    def nada(cwd, prompt):
        return {"result": '{"causa": "o Ollama caiu", "o_que_mudei": "nada", "confianca": "alta"}', "total_cost_usd": 0.1}
    t = hercules.trabalhar(hercules.escolher(), n1=nada, reinicia=lambda: 0, rodar_testes=ok_testes)
    assert t["status"] == "sem_mudanca"


def test_arquivo_de_outra_sessao_espera_e_depois_aplica(repo):
    (repo / "gateway" / "fila.py").write_text("def limite():\n    return 1  # outra sessão\n")
    t = hercules.trabalhar(hercules.escolher(), n1=_claude(), reinicia=lambda: 0, rodar_testes=ok_testes)
    assert t["status"] == "esperando" and "outra sessão" in t["erro"]
    assert "outra sessão" in (repo / "gateway" / "fila.py").read_text()            # não atropelou
    _git(repo, "checkout", "--", "gateway/fila.py")                                 # a outra sessão terminou
    assert hercules.tentar_esperando(reinicia=lambda: 0)[0]["status"] == "aplicado"
    assert (repo / "gateway" / "fila.py").read_text().endswith("return 2\n")


def test_gateway_doente_depois_da_mudanca_desfaz(repo):
    t = hercules.trabalhar(hercules.escolher(), n1=_claude(), reinicia=lambda: 2, rodar_testes=ok_testes)
    assert t["status"] == "revertido"
    assert (repo / "gateway" / "fila.py").read_text().endswith("return 1\n")


def test_um_dia_depois_vencido_ou_desfeito(repo):
    t = hercules.trabalhar(hercules.escolher(), n1=_claude(), reinicia=lambda: 0, rodar_testes=ok_testes)
    depois = time.time() + 2 * 86400
    # nada novo na família: vencido, e os erros dela saem do Tártaro
    r = hercules.conferir(agora=depois, reinicia=lambda: 0)
    assert r[0]["status"] == "vencido"
    assert db.one("SELECT COUNT(*) n FROM tartaro_erros WHERE status='aberto' AND agente='socrates'")["n"] == 0


def test_nada_mudou_e_tudo_piorou_desfaz(repo, monkeypatch):
    t = hercules.trabalhar(hercules.escolher(), n1=_claude(), reinicia=lambda: 0, rodar_testes=ok_testes)
    db.execute("UPDATE hercules_trabalhos SET taxa_antes=1, taxa_global=1 WHERE trabalho_id=?", (t["trabalho_id"],))
    for _ in range(40):
        tartaro.registrar_erro(origem="panteao", agente="socrates", erro_bruto="HTTP Error 502: Bad Gateway", capturar_infra=False)
    r = hercules.conferir(agora=time.time() + 86400 + 60, reinicia=lambda: 0)
    assert r[0]["status"] == "revertido"
    assert (repo / "gateway" / "fila.py").read_text().endswith("return 1\n")


def test_reversao_com_conflito_nao_deixa_o_arquivo_quebrado(repo):
    t = hercules.trabalhar(hercules.escolher(), n1=_claude(), reinicia=lambda: 0, rodar_testes=ok_testes)
    db.execute("UPDATE hercules_trabalhos SET taxa_antes=1, taxa_global=1 WHERE trabalho_id=?", (t["trabalho_id"],))
    (repo / "gateway" / "fila.py").write_text("def limite():\n    return 3\n")      # o trecho mudou depois do conserto
    _git(repo, "commit", "-qam", "outra mudança")
    for _ in range(40):
        tartaro.registrar_erro(origem="panteao", agente="socrates", erro_bruto="HTTP Error 502: Bad Gateway", capturar_infra=False)
    r = hercules.conferir(agora=time.time() + 86400 + 60, reinicia=lambda: 0)
    assert r[0]["status"] == "sem_efeito"
    assert (repo / "gateway" / "fila.py").read_text() == "def limite():\n    return 3\n"
    assert not (repo / ".git" / "REVERT_HEAD").exists()


def test_erro_do_claude_vai_pro_tartaro_e_ele_nao_persegue_o_proprio(repo):
    def quebra(cwd, prompt):
        raise RuntimeError("claude: limite de uso")
    t = hercules.trabalhar(hercules.escolher(), n1=quebra, claude=quebra, reinicia=lambda: 0, rodar_testes=ok_testes)
    assert t["status"] == "erro"
    assert db.one("SELECT COUNT(*) n FROM tartaro_erros WHERE origem='hercules'")["n"] == 1
    assert all(f["origem"] != "hercules" for f in hercules.familias())


def test_estado_para_o_painel(repo):
    hercules.trabalhar(hercules.escolher(), n1=_claude(), reinicia=lambda: 0, rodar_testes=ok_testes)
    st = hercules.estado()
    assert st["tartaro"]["abertos"] >= 1 and st["trabalhos"][0]["resumo"]["causa"] == "retry sem espera"
    assert st["familias"][0]["agente"] in ("socrates", "hestia") and st["custo_24h"] == 0.42


def test_rotas_do_painel(repo, monkeypatch):
    from fastapi.testclient import TestClient
    from gateway import hercules_painel, main
    abertos = []
    import types       # troca só o subprocess do painel (o Popen global serve ao git dos outros testes)
    monkeypatch.setattr(hercules_painel, "subprocess", types.SimpleNamespace(Popen=lambda *a, **k: abertos.append(a[0])))
    (repo / "logs").mkdir()
    cl, hdr = TestClient(main.app), {"Authorization": "Bearer admin-test"}
    st = cl.get("/v1/admin/hercules", headers=hdr).json()
    assert st["proximo"]["agente"] == "socrates" and st["tartaro"]["abertos"] >= 2
    r = cl.post("/v1/admin/hercules/rodar", headers=hdr).json()
    assert r["ok"] and abertos and abertos[0][-1] == "gateway.hercules"      # processo separado, não thread
    assert cl.get("/v1/admin/hercules").status_code == 401


def test_so_pela_assinatura_nunca_pela_api(monkeypatch):
    """Felipe, 18/12/2026: o Claude do Hércules usa o login do claude.ai, nunca chave de API."""
    import types
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://outro")
    vistos = []
    def sh(cmd, cwd=None, timeout=600, env=None):
        vistos.append(env)
        if "auth" in cmd:
            return types.SimpleNamespace(stdout=json.dumps(estado_login[0]), stderr="", returncode=0)
        return types.SimpleNamespace(stdout='{"result": "{}", "total_cost_usd": 0}', stderr="", returncode=0)
    monkeypatch.setattr(hercules, "_sh", sh)
    estado_login = [{"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty"}]
    CHAMAR_CLAUDE(hercules.ROOT, "oi")
    assert vistos and all(e is not None and not any(k.startswith("ANTHROPIC_") for k in e) for e in vistos)
    for ruim in ({"loggedIn": True, "authMethod": "api_key"}, {"loggedIn": False}, {"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "bedrock"}):
        estado_login[0] = ruim
        n = len(vistos)
        with pytest.raises(hercules.SemAssinatura):
            CHAMAR_CLAUDE(hercules.ROOT, "oi")
        assert len(vistos) == n + 1, "sem assinatura, nem chama o claude"


def test_conserto_de_ontem_e_conferido_hoje(repo):
    """O efeito se mede depois de quase um dia (20 h), seja qual for a hora da rodada."""
    t = hercules.trabalhar(hercules.escolher(), n1=_claude(), reinicia=lambda: 0, rodar_testes=ok_testes)
    assert t["status"] == "aplicado"
    assert hercules.conferir(agora=time.time() + 23 * 3600, reinicia=lambda: 0)[0]["status"] == "vencido"
    assert "o tempo todo" in hercules.estado()["agenda"]


def test_n1_resolve_e_o_claude_nem_e_chamado(repo):
    t = hercules.trabalhar(hercules.escolher(), n1=_claude(), reinicia=lambda: 0, rodar_testes=ok_testes)
    assert t["status"] == "aplicado" and t["motor"] == hercules.MOTOR_N1
    assert "NVIDIA" in _git(repo, "log", "-1", "--format=%B") and "Claude" not in _git(repo, "log", "-1", "--format=%B")


@pytest.mark.parametrize("falha", ["erro", "barrado", "sem_certeza"])
def test_n1_pede_ajuda_ao_claude(repo, falha):
    def n1(cwd, prompt):
        if falha == "erro":
            raise RuntimeError("NVIDIA fora do ar")
        if falha == "barrado":
            (cwd / "gateway" / "fila.py").write_text("def limite():\n    return 3\n")      # sem teste: barrado
            return {"result": '{"causa": "x"}'}
        return {"result": '{"causa": "talvez rede", "confianca": "baixa"}'}
    cl = _claude()
    t = hercules.trabalhar(hercules.escolher(), n1=n1, claude=cl, reinicia=lambda: 0, rodar_testes=ok_testes)
    assert t["status"] == "aplicado" and t["motor"] == "agy", t.get("erro")
    assert "PEDIDO DE AJUDA" in cl.chamadas[0]
    if falha == "barrado":
        assert "return 3" in cl.chamadas[0] and "sem teste" in cl.chamadas[0], "o Claude vê o que o N1 tentou e por que foi barrado"
    assert (repo / "gateway" / "fila.py").read_text().endswith("return 2\n"), "só o conserto do Claude chegou, nada do N1"
    assert "Motor: agy" in _git(repo, "log", "-1", "--format=%B")
    tent = json.loads(db.one("SELECT tentativas FROM hercules_trabalhos WHERE trabalho_id=?", (t["trabalho_id"],))["tentativas"])
    assert [x["motor"] for x in tent] == [hercules.MOTOR_N1, "agy"]


def test_n1_trabalha_pela_api_com_a_oficina_travada(repo, monkeypatch):
    """Sem opencode: o Gateway executa as ferramentas que o modelo pede, travadas na cópia."""
    vistos = []
    def falso(oficina, prompt, **k):
        vistos.append(oficina)
        assert "FERRAMENTAS" in prompt
        assert oficina.executar("ler", {"arquivo": ".env"}).startswith("ERRO")
        assert oficina.executar("ler", {"arquivo": "../../.ssh/id_rsa"}).startswith("ERRO")
        assert oficina.executar("escrever", {"arquivo": "launchd/x.plist", "conteudo": "x"}).startswith("ERRO")
        return '{"causa": "c"}'
    monkeypatch.setattr(hercules.nvidia, "trabalhar", falso)
    assert CHAMAR_NVIDIA(repo, "p")["result"] == '{"causa": "c"}'
    assert vistos[0].permitidos == hercules.PERMITIDO and vistos[0].proibidos == hercules.PROIBIDO


def test_quem_da_a_ordem_e_o_olimpo():
    """Felipe, 18/12/2026: o Olimpo ordena. Lei (fila/esteira/roteiro primeiro), cobrança do Sócrates e erro vivo."""
    from gateway import olimpo
    agora = time.time()
    fams = [
        {"categoria": "rede_http", "origem": "panteao", "agente": "socrates", "pontos": 100, "ultima": agora - 60},
        {"categoria": "timeout", "origem": "ai_queue", "agente": "investigador", "pontos": 60, "ultima": agora - 60},
        {"categoria": "ssd_disco", "origem": "core", "agente": "hestia", "pontos": 120, "ultima": agora - 3 * 86400},
    ]
    p = olimpo.pauta_hercules(fams, agora)
    assert [f["agente"] for f in p] == ["investigador", "socrates", "hestia"]
    assert "a fila primeiro" in p[0]["motivo"] and "parado" in p[2]["motivo"]
    for _ in range(100):
        db.execute("INSERT INTO socrates_interrogatorios(interrogatorio_id, kpi_id, kpi_nome, alvo_agente, veredito, pergunta_socrates, "
                   "status, criado_em) VALUES(?,?,?,?,?,?,?,?)", (f"i{_}", "k", "k", "socrates", "RUIM", "por quê?", "aberto", agora - 10))
    p = olimpo.pauta_hercules(fams, agora)
    assert p[0]["agente"] == "socrates" and "Sócrates cobrou 100×" in p[0]["motivo"]


def test_claude_ajuda_no_maximo_uma_vez_por_dia(repo, monkeypatch):
    """Felipe, 18/12: "o claude é o n2, já o nvidia é o tempo todo"."""
    def n1_quebra(cwd, prompt):
        raise RuntimeError("NVIDIA não achou")
    cl = _claude()
    t1 = hercules.trabalhar(hercules.escolher(), n1=n1_quebra, claude=cl, reinicia=lambda: 0, rodar_testes=ok_testes)
    assert t1["motor"] == "agy" and len(cl.chamadas) == 1
    assert hercules.claude_hoje() == 1
    t2 = hercules.trabalhar(hercules.escolher(), n1=n1_quebra, claude=cl, reinicia=lambda: 0, rodar_testes=ok_testes)
    assert len(cl.chamadas) == 1, "a ajuda do dia já foi usada: o Claude não é chamado de novo"
    assert t2["status"] == "erro" and t2["motor"] == hercules.MOTOR_N1
    assert hercules.claude_hoje(agora=time.time() + 25 * 3600) == 0, "no dia seguinte volta a poder"
    assert hercules.estado()["claude_hoje"] == {"usou": 1, "max": 1}


def test_sem_pausa_mesmo_depois_de_erros(repo):
    """Felipe, 20/12/2026: "o Hércules não pode ter pausa! ele precisa rodar, qualquer que seja a arma"."""
    for i in range(5):
        db.execute("INSERT INTO hercules_trabalhos(trabalho_id, categoria, origem, agente, status, criado_em) "
                   "VALUES(?, 'x', 'core', 'a', 'erro', ?)", (f"e{i}", time.time() - 60 * (i + 1)))
    r = hercules.rodada(n1=_claude(), claude=_claude(), reinicia=lambda: 0, rodar_testes=ok_testes)
    assert not r.get("pulou") and r["trabalho"] and r["trabalho"]["status"] == "aplicado"
    assert "pausa_ate" not in hercules.estado()


def test_launchd_a_cada_30_min():
    plist = (hercules.ROOT / "launchd" / "com.flose.gateway-hercules.plist").read_text()
    assert "<key>StartInterval</key>" in plist and "<integer>1800</integer>" in plist
    assert "StartCalendarInterval" not in plist


def test_sujeira_gerada_pelos_testes_nao_entra_no_commit(repo):
    (repo / "docs").mkdir()
    (repo / "docs" / "TARTARO_LLMS.md").write_text("v1\n")
    _git(repo, "add", "docs/TARTARO_LLMS.md")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "doc")

    def testa_e_suja_doc(pasta):
        (pasta / "docs" / "TARTARO_LLMS.md").write_text("sujeira do teste\n")
        return set(), ""

    t = hercules.trabalhar(hercules.escolher(), n1=_claude(), reinicia=lambda: 0, rodar_testes=testa_e_suja_doc)
    assert t["status"] == "aplicado", t.get("erro")
    assert (repo / "docs" / "TARTARO_LLMS.md").read_text() == "v1\n"
    assert "docs/TARTARO_LLMS.md" not in _git(repo, "diff-tree", "--no-commit-id", "--name-only", "-r", t["commit_sha"])


def test_limpar_orfaos_respeita_worktree_do_iolau(repo):
    hercules.OBRA.mkdir(parents=True, exist_ok=True)
    orfao = hercules.OBRA / "12200101-abcd"
    iolau_dir = hercules.OBRA / "iolau-12200102-efgh"
    orfao.mkdir()
    iolau_dir.mkdir()
    assert hercules._limpar_orfaos() == 1
    assert not orfao.exists() and iolau_dir.exists()


def test_batalha_registra_rodadas_etapa_com_familia_e_estado_completo(repo, monkeypatch):
    from gateway import forja_nvidia, iolau
    iolau._tabela()

    # 1. chamar_nvidia registra cada arma tentada quando a primeira falha e a segunda resolve
    monkeypatch.setattr(forja_nvidia, "armas", lambda nec, quem: ["nvidia/a/modelo1", "nvidia/b/modelo2"])
    monkeypatch.setattr(forja_nvidia, "relatar", lambda *a, **k: None)

    def falso_nv(oficina, prompt, *, modelo="", **kw):
        if modelo == "nvidia/a/modelo1":
            raise hercules.nvidia.NvidiaErro("HTTP 429: rate limit")
        (oficina.raiz / "gateway" / "fila.py").write_text("def limite():\n    return 10\n")
        (oficina.raiz / "tests" / "test_fila.py").write_text("def test_x():\n    assert 10 == 10\n")
        return '{"causa": "timeout curto", "o_que_mudei": "aumentou limite", "arquivos": ["gateway/fila.py"], "teste": "tests/test_fila.py::test_x"}'

    monkeypatch.setattr(hercules.nvidia, "trabalhar", falso_nv)

    etapas_vistas = []
    orig_etapa = hercules._etapa
    def espia_etapa(et, **mais):
        if et:
            etapas_vistas.append((et, mais))
        return orig_etapa(et, **mais)
    monkeypatch.setattr(hercules, "_etapa", espia_etapa)

    t = hercules.trabalhar(hercules.escolher(), n1=lambda cwd, p: CHAMAR_NVIDIA(cwd, p), reinicia=lambda: 0, rodar_testes=ok_testes)
    assert t["status"] == "aplicado" and t["motor"] == "nvidia/b/modelo2"
    tent = json.loads(db.one("SELECT tentativas FROM hercules_trabalhos WHERE trabalho_id=?", (t["trabalho_id"],))["tentativas"])
    assert [(x["motor"], x["status"]) for x in tent] == [("nvidia/a/modelo1", "erro"), ("nvidia/b/modelo2", "pronto")]
    assert "HTTP 429" in tent[0]["erro"] and tent[0]["duracao_s"] >= 0
    for et_nome in ("aplicando", "reiniciando"):
        matches = [m for e, m in etapas_vistas if e == et_nome]
        assert matches and matches[0]["familia"]["categoria"] == "rede_http" and matches[0]["motor"] == "nvidia/b/modelo2"

    # 2. estado() expõe testes_antes, testes_depois, acoes_iolau e recupera familia faltando no andamento
    db.execute(
        "INSERT INTO iolau_acoes(iolau_id, tipo, trabalho_id, motor, status, criado_em, terminado_em) "
        "VALUES('ia_h1', 'destravar_esperando', ?, 'agy', 'aplicado', ?, ?)",
        (t["trabalho_id"], time.time() - 5, time.time()),
    )
    orig_etapa("reiniciando", trabalho_id=t["trabalho_id"])
    st = hercules.estado()
    assert st["andamento"]["familia"]["categoria"] == "rede_http"
    assert st["andamento"]["motor"] == "nvidia/b/modelo2"
    t0 = st["trabalhos"][0]
    assert t0["testes_antes"] == [] and t0["testes_depois"] == []
    assert t0["acoes_iolau"] and t0["acoes_iolau"][0]["iolau_id"] == "ia_h1"
    orig_etapa(None)

    # 3. Se todos os modelos da NVIDIA falham, cada tentativa vai separada para `tentativas`
    monkeypatch.setattr(hercules.nvidia, "trabalhar", lambda *a, **kw: (_ for _ in ()).throw(hercules.nvidia.NvidiaErro("timeout 300s")))
    t_err = hercules.trabalhar(
        {"categoria": "ssd_disco", "origem": "core", "agente": "hestia", "pontos": 10},
        n1=lambda cwd, p: CHAMAR_NVIDIA(cwd, p),
        claude=lambda cwd, p: (_ for _ in ()).throw(RuntimeError("sem cota")),
        reinicia=lambda: 0,
        rodar_testes=ok_testes,
    )
    assert t_err["status"] == "erro"
    tent_err = json.loads(db.one("SELECT tentativas FROM hercules_trabalhos WHERE trabalho_id=?", (t_err["trabalho_id"],))["tentativas"])
    assert [(x["motor"], x["status"]) for x in tent_err] == [
        ("nvidia/a/modelo1", "erro"),
        ("nvidia/b/modelo2", "erro"),
        ("agy", "erro"),
    ]


def test_painel_js_mostra_rodadas_da_batalha():
    js = (hercules.ROOT / "gateway" / "static" / "hercules_painel.js").read_text()
    assert "rodadasDe" in js and "batalhaHtml" in js and "Como foi a batalha" in js


def test_erro_novo_destrava_familia_bloqueada_por_sem_mudanca_antigo(repo):
    agora = time.time()
    antigo = agora - 36 * 3600
    # Trabalho antigo de >24h sem mudança bloqueia a família se NÃO houver erro novo criado depois dele
    db.execute("UPDATE tartaro_erros SET criado_em=?, atualizado_em=? WHERE origem='panteao' AND agente='socrates'",
               (antigo - 600, antigo - 600))
    db.execute(
        "INSERT INTO hercules_trabalhos(trabalho_id, categoria, origem, agente, status, criado_em) VALUES(?,?,?,?,?,?)",
        ("t-antigo", "rede_http", "panteao", "socrates", "sem_mudanca", antigo),
    )
    fams = [{"categoria": "rede_http", "origem": "panteao", "agente": "socrates", "pontos": 500, "ultima": antigo}]
    assert hercules.escolher(fams, agora=agora) is None
    # Assim que entra um erro aberto NOVO criado depois da tentativa antiga, a família destrava
    tartaro.registrar_erro(origem="panteao", agente="socrates", erro_bruto="HTTP 503 novo depois da tentativa",
                           capturar_infra=False, criado_em=agora - 60)
    assert hercules.escolher(fams, agora=agora)["agente"] == "socrates"


def test_pauta_hercules_respeita_prioridade_do_zeus(repo):
    from gateway import olimpo, zeus_pedido
    agora = time.time()
    zeus_pedido.pedir("hestia", "destravar disco primeiro", agora=agora)
    fams = [
        {"categoria": "rede_http", "origem": "panteao", "agente": "socrates", "pontos": 100, "ultima": agora - 60},
        {"categoria": "ssd_disco", "origem": "core", "agente": "hestia", "pontos": 60, "ultima": agora - 60},
    ]
    p = olimpo.pauta_hercules(fams, agora)
    assert p[0]["agente"] == "hestia" and "Zeus deu prioridade" in p[0]["motivo"]


def test_dossie_preserva_fim_do_traceback(repo):
    longo = "KAN-3599 caiu na esteira: " + ("_ " * 600) + "AttributeError: module 'gateway.db' has no attribute 'init'"
    tartaro.registrar_erro(origem="sdlc", agente="atlas", erro_bruto=longo, capturar_infra=False)
    dos = hercules.dossie({"categoria": "codigo_teste", "origem": "sdlc", "agente": "atlas"})
    eb = dos["erros"][0]["erro_bruto"]
    assert "KAN-3599" in eb and "AttributeError: module 'gateway.db' has no attribute 'init'" in eb


def test_trabalhar_respeita_negativa_do_zeus(repo, monkeypatch):
    from gateway import zeus_ordem
    monkeypatch.setattr(zeus_ordem, "perguntar", lambda ag, p: {"aprova": False, "porque": "espere a fila", "quem": "teste"})
    f = hercules.escolher()
    t = hercules.trabalhar(f, n1=_claude(), reinicia=lambda: 0, rodar_testes=ok_testes)
    assert t["status"] == "negado_zeus" and "espere a fila" in t["erro"]


def test_dossie_agrupa_causas_repetidas_e_enriquece_esteira(repo):
    # 20 cards diferentes com a mesma causa externa não podem esconder 1 erro distinto de código no Gateway
    for i in range(20):
        tartaro.registrar_erro(
            origem="sdlc", agente="atlas", acao_origem=f"KAN-{2000 + i}:card",
            erro_bruto=f"KAN-{2000 + i} caiu na esteira: card marca 'gateway/x.py (novo)', mas arquivo já existe",
            capturar_infra=False,
        )
    hom = tartaro.registrar_erro(
        origem="sdlc", agente="atlas", acao_origem="KAN-3599:card",
        erro_bruto="KAN-3599 caiu na esteira: _ _ _ _ monkeypatch = <obj>",
        capturar_infra=False,
    )
    db.execute("CREATE TABLE IF NOT EXISTS sdlc_historico (quando DOUBLE PRECISION, tipo TEXT, chave TEXT, dados TEXT)")
    db.execute(
        "INSERT INTO sdlc_historico(quando, tipo, chave, dados) VALUES(?,?,?,?)",
        (time.time(), "execucao", "KAN-3599", json.dumps({"motivo": "db.init()\nE AttributeError: module 'gateway.db' has no attribute 'init'"})),
    )
    dos = hercules.dossie({"categoria": "codigo_teste", "origem": "sdlc", "agente": "atlas"})
    assert len(dos["erros"]) == 2
    item_hom = next(e for e in dos["erros"] if e["erro_id"] == hom["erro_id"])
    assert "AttributeError: module 'gateway.db' has no attribute 'init'" in item_hom["detalhe_esteira"]


def test_sem_mudanca_que_nao_viu_erro_aberto_destrava_familia(repo):
    agora = time.time()
    # Trabalho sem_mudanca de 2h atrás com dossiê que NÃO incluía o erro aberto do socrates
    db.execute(
        "INSERT INTO hercules_trabalhos(trabalho_id, categoria, origem, agente, status, dossie, criado_em) VALUES(?,?,?,?,?,?,?)",
        ("t-cego", "rede_http", "panteao", "socrates", "sem_mudanca", json.dumps({"erros": [{"erro_id": "outro-id"}]}), agora - 7200),
    )
    fams = [{"categoria": "rede_http", "origem": "panteao", "agente": "socrates", "pontos": 500, "ultima": agora - 60}]
    assert hercules.escolher(fams, agora=agora)["agente"] == "socrates"
    # Quando o dossiê JÁ inclui todos os erro_ids abertos, continua bloqueado por 24h (sem loop)
    todos = [r["erro_id"] for r in db.query("SELECT erro_id FROM tartaro_erros WHERE status='aberto' AND origem='panteao' AND agente='socrates'")]
    db.execute("UPDATE hercules_trabalhos SET dossie=? WHERE trabalho_id='t-cego'", (json.dumps({"erros": [{"erro_id": todos[0], "erro_ids": todos}]}),))
    assert hercules.escolher(fams, agora=agora) is None



