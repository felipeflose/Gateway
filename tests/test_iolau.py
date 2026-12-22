"""🛡️ Iolau: o parceiro que destrava o Hércules (higiene, esperando, conserto do Hércules e braço reserva)."""
import json
import subprocess
import time

import pytest

from gateway import cura, db, hercules, iolau, playbooks, tartaro


def _git(repo, *a):
    return subprocess.run(["git", *a], cwd=repo, capture_output=True, text=True, check=True).stdout


REAL = hercules.ROOT
_REAL_CHAMAR_LOCAL = iolau.chamar_local


@pytest.fixture(autouse=True)
def nunca_chama_modelo_real(monkeypatch):
    def nao(*a, **k):
        raise AssertionError("teste chamou modelo real")
    monkeypatch.setattr(iolau, "chamar_agy", nao)
    monkeypatch.setattr(iolau, "chamar_local", nao)
    monkeypatch.setattr(iolau, "chamar_agy_json", nao)
    monkeypatch.setattr(iolau, "chamar_claude_json", nao)
    monkeypatch.setattr(iolau, "chamar_local_json", nao)
    monkeypatch.setattr(cura, "chamar_agy", nao)
    monkeypatch.setattr(cura.nvidia, "pedir_json", nao)
    monkeypatch.setattr(hercules, "chamar_claude", nao)
    monkeypatch.setattr(hercules, "chamar_nvidia", nao)


@pytest.fixture(autouse=True)
def nunca_mexe_no_gateway_real():
    antes = (_git(REAL, "rev-parse", "HEAD"), _git(REAL, "branch", "--list", "iolau/*"), _git(REAL, "worktree", "list"))
    yield
    depois = (_git(REAL, "rev-parse", "HEAD"), _git(REAL, "branch", "--list", "iolau/*"), _git(REAL, "worktree", "list"))
    assert depois == antes, "o teste mexeu no git do Gateway real"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    r = tmp_path / "gw"
    (r / "gateway").mkdir(parents=True)
    (r / "tests").mkdir()
    (r / "docs").mkdir()
    (r / "gateway" / "fila.py").write_text("def limite():\n    return 1\n")
    (r / "tests" / "test_fila.py").write_text("def test_x():\n    assert True\n")
    (r / "docs" / "TARTARO_LLMS.md").write_text("inicial\n")
    _git(r, "init", "-q", "-b", "main")
    _git(r, "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A")
    _git(r, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "base")
    monkeypatch.setattr(hercules, "ROOT", r)
    monkeypatch.setattr(hercules, "OBRA", tmp_path / "obra")
    monkeypatch.setattr(hercules, "LOCK", tmp_path / "obra" / "h.lock")
    monkeypatch.setattr(iolau, "LOCK", tmp_path / "obra" / "i.lock")
    iolau._tabela()
    return r


def _ok_testes(_):
    return set(), ""


def test_higiene_limpa_orfaos_e_andamento_expirado(repo):
    hercules.OBRA.mkdir(parents=True, exist_ok=True)
    (hercules.OBRA / "12200101-dead").mkdir()
    (hercules.OBRA / "iolau-12200102-dead").mkdir()
    db.kv_set(hercules.ANDAMENTO, {"etapa": "trabalhando", "desde": time.time() - 5 * 3600})
    r = iolau.higiene()
    assert r["worktrees_removidos"] == 2 and r["andamento_limpo"] is True
    assert not (hercules.OBRA / "12200101-dead").exists()
    assert db.kv_get(hercules.ANDAMENTO, None) is None
    assert db.one("SELECT tipo, status FROM iolau_acoes")["status"] == "limpo"


def test_destrava_esperando_com_artefato_gerado_sujo(repo):
    # Simula um trabalho antigo do Hércules que levou docs/TARTARO_LLMS.md no commit e travou porque o Gateway real apagou/mudou esse doc
    _git(repo, "checkout", "-q", "-b", "hercules/t1")
    (repo / "gateway" / "fila.py").write_text("def limite():\n    return 2\n")
    (repo / "tests" / "test_fila.py").write_text("def test_x():\n    assert 2 == 2\n")
    (repo / "docs" / "TARTARO_LLMS.md").write_text("sujeira antiga\n")
    _git(repo, "add", "-A")
    _git(repo, "-c", "user.name=Hércules", "-c", "user.email=h@local", "commit", "-q", "-m", "fix")
    sha = _git(repo, "rev-parse", "HEAD").strip()
    _git(repo, "checkout", "-q", "main")
    # No Gateway real, docs/TARTARO_LLMS.md está deletado no índice (igual ao problema real!)
    _git(repo, "rm", "-q", "--cached", "docs/TARTARO_LLMS.md")

    db.execute(
        "INSERT INTO hercules_trabalhos(trabalho_id, categoria, origem, agente, status, arquivos, ramo, commit_sha, criado_em) "
        "VALUES('t1', 'rede_http', 'panteao', 'socrates', 'esperando', ?, 'hercules/t1', ?, ?)",
        (json.dumps(["docs/TARTARO_LLMS.md", "gateway/fila.py", "tests/test_fila.py"]), sha, time.time() - 3600),
    )

    out = iolau.destravar_esperando(reinicia=lambda: 0, rodar_testes=_ok_testes)
    assert out == [{"trabalho_id": "t1", "status": "aplicado"}]
    assert (repo / "gateway" / "fila.py").read_text().endswith("return 2\n")
    assert "D  docs/TARTARO_LLMS.md" in _git(repo, "status", "--short")
    assert "docs/TARTARO_LLMS.md" not in _git(repo, "diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD")
    assert db.one("SELECT status FROM hercules_trabalhos WHERE trabalho_id='t1'")["status"] == "aplicado"
    assert db.one("SELECT status, trabalho_id FROM iolau_acoes WHERE trabalho_id='t1'")["status"] == "aplicado"


def test_destrava_esperando_respeita_outra_sessao_e_expira_apos_48h(repo):
    _git(repo, "checkout", "-q", "-b", "hercules/t2")
    (repo / "gateway" / "fila.py").write_text("def limite():\n    return 3\n")
    (repo / "tests" / "test_fila.py").write_text("def test_x():\n    assert 3 == 3\n")
    _git(repo, "add", "-A")
    _git(repo, "-c", "user.name=Hércules", "-c", "user.email=h@local", "commit", "-q", "-m", "fix")
    sha = _git(repo, "rev-parse", "HEAD").strip()
    _git(repo, "checkout", "-q", "main")
    (repo / "gateway" / "fila.py").write_text("def limite():\n    return 99  # outra sessao\n")

    db.execute(
        "INSERT INTO hercules_trabalhos(trabalho_id, categoria, origem, agente, status, arquivos, ramo, commit_sha, criado_em) "
        "VALUES('t2', 'timeout', 'ai_queue', 'sdlc', 'esperando', ?, 'hercules/t2', ?, ?)",
        (json.dumps(["gateway/fila.py", "tests/test_fila.py"]), sha, time.time() - 3600),
    )
    out = iolau.destravar_esperando(reinicia=lambda: 0, rodar_testes=_ok_testes)
    assert out[0]["status"] == "esperando"
    assert "outra sessao" in (repo / "gateway" / "fila.py").read_text()

    # Passadas >48h ainda travado: fecha como sem_efeito para parar de tentar
    out2 = iolau.destravar_esperando(agora=time.time() + 49 * 3600, reinicia=lambda: 0, rodar_testes=_ok_testes)
    assert out2[0]["status"] == "sem_efeito"
    assert db.one("SELECT status FROM hercules_trabalhos WHERE trabalho_id='t2'")["status"] == "sem_efeito"


def test_cadeia_de_motores_cai_para_local_se_agy_e_claude_falharem(repo):
    def agy_sem_cota(cwd, prompt):
        raise RuntimeError("agy sem cota")
    def claude_limite(cwd, prompt):
        raise RuntimeError("5-hour limit")
    def local_ok(cwd, prompt):
        (cwd / "gateway" / "fila.py").write_text("def limite():\n    return 5\n")
        return {"result": '{"causa": "ok"}', "modelo": iolau.MODELO_LOCAL}

    motor, out = iolau._chamar_cadeia(repo, "oi", motores=[("agy", agy_sem_cota), ("claude", claude_limite), ("local", local_ok)])
    assert motor == "local" and out["modelo"] == iolau.MODELO_LOCAL
    assert (repo / "gateway" / "fila.py").read_text().endswith("return 5\n")


def test_socorrer_conserta_erro_de_codigo_do_hercules_e_resolve_tartaro(repo):
    # Erro externo de NVIDIA é ignorado para conserto de código; erro interno do Hércules vira alvo
    tartaro.registrar_erro(origem="hercules", agente="hercules", erro_bruto="NVIDIA fora do ar: HTTP 502", capturar_infra=False)
    e_int = tartaro.registrar_erro(origem="hercules", agente="hercules", erro_bruto="TypeError em hercules.py: linha 42", capturar_infra=False)

    def agy_conserta(cwd, prompt):
        assert "TypeError em hercules.py" in prompt
        (cwd / "gateway" / "fila.py").write_text("def limite():\n    return 7\n")
        (cwd / "tests" / "test_fila.py").write_text("def test_x():\n    assert 7 == 7\n")
        return {"result": '{"causa": "bug interno", "o_que_mudei": "corrigido", "arquivos": ["gateway/fila.py"], "teste": "tests/test_fila.py::test_x"}'}

    res = iolau.socorrer_com_ia(motores=[("agy", agy_conserta)], reinicia=lambda: 0, rodar_testes=_ok_testes)
    assert res and res["status"] == "aplicado" and res["motor"] == "agy"
    assert (repo / "gateway" / "fila.py").read_text().endswith("return 7\n")
    assert db.one("SELECT status FROM tartaro_erros WHERE erro_id=?", (e_int["erro_id"],))["status"] == "resolvido"
    assert db.one("SELECT tipo, status, erro_id FROM iolau_acoes WHERE erro_id=?", (e_int["erro_id"],))["status"] == "aplicado"


def test_braco_reserva_atua_quando_hercules_trava_nos_motores(repo):
    tartaro.registrar_erro(origem="panteao", agente="socrates", erro_bruto="HTTP 502", capturar_infra=False)
    agora = time.time()
    for i in range(2):
        db.execute("INSERT INTO hercules_trabalhos(trabalho_id, categoria, origem, agente, status, criado_em) "
                   "VALUES(?, 'timeout', 'ai_queue', 'atlas', 'erro', ?)", (f"h{i}", agora - 600 * (i + 1)))

    def agy_resolve(cwd, prompt):
        (cwd / "gateway" / "fila.py").write_text("def limite():\n    return 8\n")
        (cwd / "tests" / "test_fila.py").write_text("def test_x():\n    assert 8 == 8\n")
        return {"result": '{"causa": "retry", "o_que_mudei": "espera", "arquivos": ["gateway/fila.py"], "teste": "tests/test_fila.py::test_x"}'}

    r = iolau.rodada(motores=[("agy", agy_resolve)], reinicia=lambda: 0, rodar_testes=_ok_testes)
    assert r["socorro"]["status"] == "aplicado"
    t = db.one("SELECT status, motor FROM hercules_trabalhos WHERE trabalho_id=?", (r["socorro"]["trabalho_id"],))
    assert t["status"] == "aplicado" and t["motor"] == "iolau:agy"


def test_rotas_fks_e_launchd(repo, monkeypatch):
    from fastapi.testclient import TestClient
    from gateway import hercules_painel, main
    import types

    assert "iolau_acoes" in db.PKS and "hercules_trabalhos" in db.PKS
    assert any(f[0] == "iolau_acoes" and f[2] == "hercules_trabalhos" for f in db.FKS)
    assert any(f[0] == "iolau_acoes" and f[2] == "tartaro_erros" for f in db.FKS)
    assert any(f[0] == "iolau_acoes" and f[2] == "modelos" for f in db.FKS)

    plist = (REAL / "launchd" / "com.flose.gateway-iolau.plist").read_text()
    assert "gateway.iolau" in plist and "<integer>1800</integer>" in plist

    abertos = []
    monkeypatch.setattr(hercules_painel, "subprocess", types.SimpleNamespace(Popen=lambda *a, **k: abertos.append(a[0])))
    (repo / "logs").mkdir()
    cl, hdr = TestClient(main.app), {"Authorization": "Bearer admin-test"}
    assert "iolau" in cl.get("/v1/admin/hercules", headers=hdr).json()
    resp = cl.post("/v1/admin/hercules/iolau/rodar", headers=hdr).json()
    assert resp["ok"] and abertos and "gateway.iolau" in abertos[0]
    assert cl.post("/v1/admin/hercules/iolau/rodar").status_code == 401


def test_socorrer_asclepio_atua_quando_consulta_falha_e_usa_cadeia_reserva(repo, tmp_path, monkeypatch):
    manual = "# Odisseu\n\n## Missão em N1\nRefinar cards.\n\n## Enxoval & Cadeia\n- N1 -> N2 (agy)\n\n## Contrato de Saída\n- Só JSON.\n"
    novo = manual.replace("Refinar cards.", "Refinar cards. Feche JSON com }.") + "\n" + "- regra\n" * 10
    monkeypatch.setattr(playbooks, "PLAYBOOKS_DIR", tmp_path / "pb")
    (tmp_path / "pb").mkdir()
    (tmp_path / "pb" / "odisseu.md").write_text(manual, encoding="utf-8")
    cura._tabela()

    # Consulta do Asclépio falhou por queda da NVIDIA + agy sem cota
    db.execute("INSERT INTO curas_manuais(cura_id, agente, status, erro, etapa_erro, criado_em) "
               "VALUES('c_err', 'odisseu', 'erro', 'NVIDIA fora do ar e agy sem cota', 'mentor', ?)",
               (time.time() - 600,))
    e_ext = tartaro.registrar_erro(origem="cura", agente="mentor", erro_bruto="NVIDIA fora do ar", capturar_infra=False)

    respostas = iter([
        {"diagnostico": "JSON cortado", "causas": [{"causa": "falta chave", "prova": "json_invalido"}],
         "mudar_no_manual": ["fechar chave"], "fora_do_manual": []},
        {"confirma": True, "motivo": "comprovado", "regras_aprovadas": ["Feche JSON com }."]},
        {"manual": novo, "resumo": "fecha JSON"},
    ])
    def agy_sem_cota(prompt, schema):
        raise cura.AgySemCota("agy sem cota")
    def claude_limite(prompt, schema):
        raise RuntimeError("5-hour limit")
    def local_json(prompt, schema):
        return next(respostas), iolau.MODELO_LOCAL

    r = iolau.rodada(motores_json=[("agy", agy_sem_cota), ("claude", claude_limite), ("local", local_json)],
                     reinicia=lambda: 0, rodar_testes=_ok_testes)
    asc = r["asclepio"]
    assert asc and asc["status"] == "aplicada" and asc["motor"] == "iolau:local"
    assert "Feche JSON com }" in playbooks.ler_playbook("odisseu")["conteudo"]
    assert db.one("SELECT motor, status FROM curas_manuais WHERE cura_id=?", (asc["cura_id"],)) == {
        "motor": "iolau:local", "status": "aplicada",
    }
    assert db.one("SELECT tipo, status, modelo FROM iolau_acoes WHERE tipo='socorrer_asclepio'") == {
        "tipo": "socorrer_asclepio", "status": "aplicada", "modelo": iolau.MODELO_LOCAL,
    }
    assert db.one("SELECT status FROM tartaro_erros WHERE erro_id=?", (e_ext["erro_id"],))["status"] == "resolvido"
    # Próxima rodada não repete porque a última consulta já não é erro
    assert iolau.socorrer_asclepio() is None


def test_socorrer_conserta_erro_de_codigo_do_asclepio(repo):
    e_cura = tartaro.registrar_erro(origem="cura", agente="asclepio",
                                    erro_bruto="TypeError em cura.py: NoneType", capturar_infra=False)

    def agy_conserta(cwd, prompt):
        assert "TypeError em cura.py" in prompt and "gateway/cura.py" in prompt
        (cwd / "gateway" / "fila.py").write_text("def limite():\n    return 9\n")
        (cwd / "tests" / "test_fila.py").write_text("def test_x():\n    assert 9 == 9\n")
        return {"result": '{"causa": "bug no cura.py", "o_que_mudei": "guarda None", "arquivos": ["gateway/fila.py"], "teste": "tests/test_fila.py::test_x"}'}

    res = iolau.socorrer_com_ia(motores=[("agy", agy_conserta)], reinicia=lambda: 0, rodar_testes=_ok_testes)
    assert res and res["status"] == "aplicado"
    assert db.one("SELECT status FROM tartaro_erros WHERE erro_id=?", (e_cura["erro_id"],))["status"] == "resolvido"
    assert db.one("SELECT tipo, status FROM iolau_acoes WHERE erro_id=?", (e_cura["erro_id"],)) == {
        "tipo": "consertar_asclepio", "status": "aplicado",
    }


def test_gateway_fora_e_tratado_como_transitorio_apos_hercules_voltar(repo):
    e_gw = tartaro.registrar_erro(
        origem="hercules",
        agente="hercules",
        erro_bruto=(
            "Hércules (trabalho 12210632-cf03): nvidia/moonshotai/kimi-k3.1-pro: "
            "Gateway fora do ar, sem fila para chegar ao modelo: Server disconnected without sending a response."
        ),
        capturar_infra=False,
    )
    assert iolau._erros_codigo_infra(time.time() + 1) == []
    db.execute(
        "INSERT INTO hercules_trabalhos(trabalho_id, categoria, origem, agente, status, criado_em) "
        "VALUES('h_ok', 'rede_http', 'panteao', 'socrates', 'aplicado', ?)",
        (time.time() + 5,),
    )
    assert iolau._limpar_erros_externos_superados(time.time() + 6) == 1
    assert db.one("SELECT status FROM tartaro_erros WHERE erro_id=?", (e_gw["erro_id"],))["status"] == "resolvido"


def test_chamar_local_evita_phi4_sem_tools_e_faz_fallback(repo, monkeypatch):
    from gateway import nvidia, prometeu

    monkeypatch.setattr(prometeu, "escolher_arma_para_tarefa", lambda *a, **k: {"model": "phi4:14b"})
    assert iolau._modelo_local_codigo() == iolau.MODELO_LOCAL

    # Mesmo se escolher um modelo desconhecido sem tools, chamar_local recua para MODELO_LOCAL
    monkeypatch.setattr(prometeu, "escolher_arma_para_tarefa", lambda *a, **k: {"model": "modelo-sem-tools:7b"})
    chamados = []

    def fake_trabalhar(of, prompt, *, timeout_s=0, max_passos=0, chamar=None, modelo="", quem=""):
        chamados.append(modelo)
        if modelo != iolau.MODELO_LOCAL:
            raise nvidia.NvidiaErro(f"{modelo} falhou: Ollama 400 [{modelo}]: does not support tools")
        return '{"causa": "ok", "o_que_mudei": "ok", "arquivos": [], "teste": ""}'

    monkeypatch.setattr(nvidia, "_pela_fila", lambda *a, **k: (_ for _ in ()).throw(AssertionError("fila real")))
    monkeypatch.setattr(nvidia, "trabalhar", fake_trabalhar)
    out = _REAL_CHAMAR_LOCAL(repo, "prompt")
    assert chamados == ["modelo-sem-tools:7b", iolau.MODELO_LOCAL]
    assert out["modelo"] == iolau.MODELO_LOCAL


def test_destrava_esperando_fecha_conflito_permanente_e_retenta_iolau_acoes(repo, monkeypatch):
    # 1. Trabalho com conflito permanente sem arquivo sujo fecha como sem_efeito
    db.execute(
        "INSERT INTO hercules_trabalhos(trabalho_id, categoria, origem, agente, status, arquivos, ramo, commit_sha, criado_em) "
        "VALUES('t_conf', 'timeout', 'ai_queue', 'sdlc', 'esperando', '[\"gateway/fila.py\"]', 'hercules/t_conf', 'deadbeef', ?)",
        (time.time() - 60,),
    )
    monkeypatch.setattr(iolau, "_arquivos_do_commit", lambda sha: ["gateway/fila.py"])
    monkeypatch.setattr(iolau, "_ja_aplicado", lambda sha, arqs: False)
    monkeypatch.setattr(iolau.hercules, "sujos", lambda arqs: [])
    monkeypatch.setattr(iolau, "_aplicar_com_trava", lambda t, reinicia=None: {
        "status": "esperando", "erro": "não aplicou: After resolving the conflicts, mark them",
    })
    out = iolau.destravar_esperando(reinicia=lambda: 0, rodar_testes=_ok_testes)
    assert any(x["trabalho_id"] == "t_conf" and x["status"] == "sem_efeito" for x in out)
    assert db.one("SELECT status FROM hercules_trabalhos WHERE trabalho_id='t_conf'")["status"] == "sem_efeito"

    # 2. Ação própria em iolau_acoes (consertar_hercules) em esperando também é aplicada e resolve o erro
    e_h = tartaro.registrar_erro(origem="hercules", agente="hercules", erro_bruto="TypeError em iolau", capturar_infra=False)
    db.execute(
        "INSERT INTO iolau_acoes(iolau_id, tipo, erro_id, status, arquivos, commit_sha, criado_em) "
        "VALUES('ia_esp', 'consertar_hercules', ?, 'esperando', '[\"gateway/fila.py\"]', 'cafebabe', ?)",
        (e_h["erro_id"], time.time() - 30),
    )
    monkeypatch.setattr(iolau, "_aplicar_com_trava", lambda t, reinicia=None: {
        "status": "aplicado", "commit_sha": "cafebabe", "aplicado_em": time.time(),
    })
    out2 = iolau.destravar_esperando(reinicia=lambda: 0, rodar_testes=_ok_testes)
    assert any(x.get("iolau_id") == "ia_esp" and x["status"] == "aplicado" for x in out2)
    assert db.one("SELECT status FROM iolau_acoes WHERE iolau_id='ia_esp'")["status"] == "aplicado"
    assert db.one("SELECT status FROM tartaro_erros WHERE erro_id=?", (e_h["erro_id"],))["status"] == "resolvido"

    # 3. braco_reserva em iolau_acoes que já foi fechado em hercules_trabalhos sincroniza status
    db.execute(
        "INSERT INTO iolau_acoes(iolau_id, tipo, trabalho_id, status, commit_sha, criado_em) "
        "VALUES('ia_sync', 'braco_reserva', 't_conf', 'esperando', 'deadbeef', ?)",
        (time.time() - 20,),
    )
    out3 = iolau.destravar_esperando(reinicia=lambda: 0, rodar_testes=_ok_testes)
    assert any(x.get("iolau_id") == "ia_sync" and x["status"] == "superado" for x in out3)
    assert db.one("SELECT status FROM iolau_acoes WHERE iolau_id='ia_sync'")["status"] == "superado"


def test_higiene_reconcilia_trabalho_preso_com_commit_no_head(repo):
    (repo / "gateway" / "fila.py").write_text("def limite():\n    return 42\n")
    _git(repo, "add", "gateway/fila.py")
    _git(
        repo, "-c", "user.name=Hércules", "-c", "user.email=hercules@gateway.local",
        "commit", "-q", "-m",
        "hercules: rede_http de odisseu (t_preso)\n\nCausa: socket caiu\nMudança: retry curto\nTeste: tests/test_fila.py::test_x\n\nMotor: nvidia/qwen/qwen4-35b-a3b (NVIDIA, direto pela API)",
    )
    sha = _git(repo, "rev-parse", "HEAD").strip()
    db.execute(
        "INSERT INTO hercules_trabalhos(trabalho_id, categoria, origem, agente, status, criado_em) "
        "VALUES('t_preso', 'rede_http', 'odisseu', 'odisseu', 'trabalhando', ?)",
        (time.time() - 5 * 3600,),
    )
    r = iolau.higiene()
    assert r["reconciliados"] == 1
    row = db.one("SELECT status, motor, commit_sha, resumo, tentativas FROM hercules_trabalhos WHERE trabalho_id='t_preso'")
    assert row["status"] == "aplicado" and row["commit_sha"] == sha and row["motor"] == "nvidia/qwen/qwen4-35b-a3b"
    assert json.loads(row["resumo"])["causa"] == "socket caiu"
    assert json.loads(row["tentativas"])[0]["status"] == "pronto"
