import os
import time

from gateway import db, disco, registry
from tests.conftest import manifest, pais


class FilaFalsa:
    def __init__(self, instalados, carregados=()):
        self.inst = instalados
        self.carr = carregados
        self.apagados = []
        self._pulling = False

    def installed_models(self):
        return [{"name": n, "size_gb": g, "modified_at": "2026-01-01T00:00:00Z"} for n, g in self.inst]

    def loaded_models(self):
        return [{"name": n} for n in self.carr]

    def delete_model(self, nome):
        self.apagados.append(nome)
        return True, ""


def _liga(monkeypatch, tmp_path, livre):
    monkeypatch.setenv("GATEWAY_DISK_JANITOR", "1")
    monkeypatch.setattr(disco, "HOME", tmp_path / "home")
    monkeypatch.setattr(disco, "livre_gb", lambda: livre["gb"])
    drive = tmp_path / "drive"
    drive.mkdir()
    monkeypatch.setattr(disco, "drive_raiz", lambda: drive)
    return drive


def test_arquiva_os_mais_velhos_no_drive_e_mantem_os_recentes(monkeypatch, tmp_path):
    livre = {"gb": 10.0}
    drive = _liga(monkeypatch, tmp_path, livre)
    repo = tmp_path / "app"
    pasta = repo / "data/shorts"
    pasta.mkdir(parents=True)
    agora = time.time()
    for i in range(6):
        f = pasta / f"s{i}.mp4"
        f.write_bytes(b"x" * 1000)
        os.utime(f, (agora - (20 - i) * 86400, agora - (20 - i) * 86400))   # s0 o mais velho
    registry.register(manifest("arq", repo_path=str(repo), disk={"archive": [
        {"path": "data/shorts", "glob": "*.mp4", "older_than_days": 7, "keep_newest": 2, "dest": "arq/shorts"}]}))

    feito = disco._arquivar(precisa_bytes=2500)
    assert feito == 3000                                   # para assim que bastou (3 arquivos de 1000)
    assert sorted(p.name for p in (drive / "arq/shorts").iterdir()) == ["s0.mp4", "s1.mp4", "s2.mp4"]
    assert sorted(p.name for p in pasta.iterdir()) == ["s3.mp4", "s4.mp4", "s5.mp4"]


def test_modelo_parado_sai_mas_o_usado_ou_pedido_fica(monkeypatch, tmp_path):
    livre = {"gb": 10.0}
    _liga(monkeypatch, tmp_path, livre)
    registry.register(manifest("vis", ai={"providers": ["ollama"], "models": ["qwen2.5vl:7b"]}))
    pais(modelos=["gemma2:9b"])
    db.execute("INSERT INTO ai_tasks(task_id, model, created_at) VALUES('t1','gemma2:9b',?)", (time.time() - 3600,))
    fila = FilaFalsa([("gemma2:9b", 5.0), ("qwen2.5vl:7b", 5.6), ("velho:7b", 4.0), ("carregado:3b", 2.0)],
                     carregados=["carregado:3b"])
    feito, nomes = disco._modelos_parados(fila, precisa_bytes=1)
    assert nomes == ["velho:7b"]                          # usado ontem, pedido por app e carregado ficam


def test_garantir_para_quando_ja_tem_espaco(monkeypatch, tmp_path):
    livre = {"gb": 30.0}
    _liga(monkeypatch, tmp_path, livre)
    fila = FilaFalsa([("velho:7b", 4.0)])
    r = disco.garantir(25, fila)
    assert r["ok"] and r["feito"] == [] and fila.apagados == []


def test_garantir_sem_permissao_nao_apaga_modelo(monkeypatch, tmp_path):
    livre = {"gb": 10.0}
    _liga(monkeypatch, tmp_path, livre)
    fila = FilaFalsa([("velho:7b", 4.0)])
    r = disco.garantir(25, fila, pode_apagar_modelo=False)
    assert not r["ok"] and fila.apagados == []


def test_estimativa_de_download():
    assert disco.estimar_gb("qwen2.5:7b") == 4.8
    assert disco.estimar_gb("phi4:14b") == 9.2


def test_estimativa_de_embedding_sem_tamanho_na_etiqueta():
    # 23/12: nomic-embed-text (0,27 GB) contava como 6 GB, a fila exigia 26,5 GB livres e virava erro crítico
    assert disco.estimar_gb("nomic-embed-text:latest") <= 1
    assert disco.estimar_gb("mxbai-embed-large") <= 1
    assert disco.estimar_gb("qwen3-embedding:8b") == 5.5      # com tamanho na etiqueta, vale a etiqueta
    assert disco.estimar_gb("sem-etiqueta") == 6.0


def test_pasta_que_ja_mora_no_drive_nao_e_arquivada(monkeypatch, tmp_path):
    livre = {"gb": 10.0}
    drive = _liga(monkeypatch, tmp_path, livre)
    (drive / "arq/shorts").mkdir(parents=True)
    f = drive / "arq/shorts/s.mp4"
    f.write_bytes(b"x" * 10)
    os.utime(f, (time.time() - 30 * 86400,) * 2)
    repo = tmp_path / "app"
    (repo / "data").mkdir(parents=True)
    (repo / "data/shorts").symlink_to(drive / "arq/shorts")
    registry.register(manifest("arq", repo_path=str(repo), disk={"archive": [
        {"path": "data/shorts", "glob": "*.mp4", "older_than_days": 1, "keep_newest": 0, "dest": "arq/shorts"}]}))
    assert disco._arquivar(precisa_bytes=100) == 0
    assert f.exists()


class FilaForcada(FilaFalsa):
    def pins(self):
        return getattr(self, "_pins", [])

    def delete_model(self, nome, forcar=False):
        self.apagados.append((nome, forcar))
        return True, ""


def test_ultimo_recurso_apaga_qualquer_modelo_do_menos_usado_para_o_mais_usado():
    """02/12/2026: "precisamos ter espaço em disco SEMPRE! pode deletar todos e fazer o download se necessário"."""
    agora = time.time()
    pais(apps=["falador"], modelos=["mistral:7b", "gemma2:9b", "qwen2.5vl:7b"])
    for m, quando in [("mistral:7b", agora - 3 * 86400), ("gemma2:9b", agora - 86400), ("qwen2.5vl:7b", agora - 600)]:
        db.execute("INSERT INTO ai_tasks(task_id, app, model, status, created_at) VALUES(?,?,?,?,?)",
                   (m, "falador", m, "completed", quando))
    q = FilaForcada([("mistral:7b", 9.0), ("gemma2:9b", 5.4), ("qwen2.5vl:7b", 6.0), ("carregado:7b", 4.7)],
                    carregados=["carregado:7b"])
    n, nomes = disco._modelos_reserva(q, int(10 * 2**30))
    assert nomes == ["mistral:7b", "gemma2:9b"]                 # o menos usado primeiro, até cobrir 10 GB
    assert all(f for _, f in q.apagados)                       # passa por cima de pin (baixa de novo sob demanda)
    assert "qwen2.5vl:7b" not in nomes and "carregado:7b" not in nomes   # usado há 10 min / carregado: nunca


def test_delete_forcado_ignora_pin_mas_nao_o_que_esta_na_fila(monkeypatch):
    from gateway import ai_queue
    q = ai_queue.AIQueue.__new__(ai_queue.AIQueue)
    import threading
    q._lock, q._active, q._heap = threading.RLock(), None, []
    q.pins = lambda: [{"model": "mistral:7b", "app": "falador", "reason": "vital"}]
    q.evict = lambda m: None

    class R:
        status_code = 200
    q._http = type("H", (), {"request": lambda self, *a, **k: R()})()
    q.ollama_url = "http://x"
    assert q.delete_model("mistral:7b")[0] is False                   # sem forçar: o pin protege
    assert q.delete_model("mistral:7b", forcar=True)[0] is True       # forçado (faxina): apaga
    q._active = type("T", (), {"task_id": "t", "status": "running", "model": "phi4:14b"})()
    assert q.delete_model("phi4:14b", forcar=True)[0] is False        # com tarefa rodando: nunca



def test_ultimo_recurso_deixa_os_com_pin_por_ultimo():
    agora = time.time()
    pais(apps=["falador"], modelos=["juri:3b", "velho:7b"])
    for m, quando in [("juri:3b", agora - 5 * 86400), ("velho:7b", agora - 86400)]:
        db.execute("INSERT INTO ai_tasks(task_id, app, model, status, created_at) VALUES(?,?,?,?,?)",
                   (m, "falador", m, "completed", quando))
    q = FilaForcada([("juri:3b", 2.0), ("velho:7b", 4.7)])
    q._pins = [{"model": "juri:3b", "app": "falador", "reason": "júri"}]
    n, nomes = disco._modelos_reserva(q, int(4 * 2**30))
    assert nomes == ["velho:7b"]          # o com pin é mais antigo, mas só sai se ainda faltar espaço
    n, nomes = disco._modelos_reserva(q, int(6 * 2**30))
    assert "juri:3b" in nomes             # 04/12/2026: com pin também sai quando falta espaço


def test_garimpo_sai_primeiro_e_prova_do_gateway_nao_protege(monkeypatch):
    """03/12/2026: modelos recém-provados pelo garimpo ficavam intocáveis e a faxina apagava phi4 (produção)."""
    agora = time.time()
    pais(apps=["falador", "gateway"], modelos=["phi4:14b", "garimpado:14b"])
    db.execute("INSERT INTO ai_tasks(task_id, app, model, status, created_at) VALUES(?,?,?,?,?)",
               ("t1", "falador", "phi4:14b", "completed", agora - 8 * 3600))
    db.execute("INSERT INTO ai_tasks(task_id, app, model, status, created_at) VALUES(?,?,?,?,?)",
               ("t2", "gateway", "garimpado:14b", "completed", agora - 60))   # prova de 1 min atrás
    monkeypatch.setattr(disco.registry, "all_apps",
                        lambda: [{"name": "falador", "manifest": {"ai": {"models": ["phi4:14b"]}}}])
    q = FilaForcada([("phi4:14b", 9.1), ("garimpado:14b", 9.0)])
    n, nomes = disco._modelos_reserva(q, int(8 * 2**30))
    assert nomes == ["garimpado:14b"]          # o do garimpo sai; o phi4 (de app) fica


def test_modelo_recem_baixado_nao_sai(monkeypatch):
    """03/12/2026: baixar qwen2.5vl apagou o gemma2 e o vigia ia apagar o phi4 recém-baixado (ninguém usou ainda)."""
    from datetime import datetime, timezone
    pais(apps=["falador"], modelos=["phi4:14b", "velho:7b"])
    monkeypatch.setattr(disco.registry, "all_apps", lambda: [])
    q = FilaForcada([("phi4:14b", 9.1), ("velho:7b", 4.0)])
    agora = datetime.now(timezone.utc).isoformat()
    q.installed_models = lambda: [{"name": "phi4:14b", "size_gb": 9.1, "modified_at": agora},
                                  {"name": "velho:7b", "size_gb": 4.0, "modified_at": "2026-01-01T00:00:00Z"}]
    n, nomes = disco._modelos_reserva(q, int(20 * 2**30))
    assert nomes == ["velho:7b"]


def test_plano_diz_por_que_cada_modelo_fica_ou_em_que_ordem_sai(monkeypatch):
    """Agente do disco: o painel mostra a mesma conta que a faxina usa."""
    from datetime import datetime, timezone
    agora = time.time()
    pais(apps=["falador"], modelos=["mistral:7b", "lixo:7b", "usado:7b"])
    db.execute("INSERT INTO ai_tasks(task_id, app, model, status, created_at) VALUES(?,?,?,?,?)",
               ("u1", "falador", "usado:7b", "completed", agora - 60))
    monkeypatch.setattr(disco.registry, "all_apps",
                        lambda: [{"name": "falador", "manifest": {"ai": {"models": ["mistral:7b"]}}}])
    q = FilaForcada([])
    novo = datetime.now(timezone.utc).isoformat()
    q.installed_models = lambda: [{"name": n, "size_gb": 4.0, "modified_at": quando} for n, quando in
                                  [("mistral:7b", "2026-01-01T00:00:00Z"), ("lixo:7b", "2026-01-01T00:00:00Z"),
                                   ("usado:7b", "2026-01-01T00:00:00Z"), ("novo:7b", novo),
                                   ("phi4:14b", "2026-01-01T00:00:00Z")]]
    p = {d["model"]: d for d in disco.plano_modelos(q)}
    assert {p["lixo:7b"]["ordem"], p["phi4:14b"]["ordem"]} == {1, 2}   # 22/12/2026: não há mais modelo base fixo
    assert p["mistral:7b"]["ordem"] == 3                          # 04/12/2026: o da app sai depois do lixo, mas sai
    assert p["mistral:7b"]["apps"] == ["falador"]
    assert "usado por app" in p["usado:7b"]["protegido"]
    assert "baixado há" in p["novo:7b"]["protegido"]


def test_sobras_do_ollama_sao_blobs_sem_modelo(tmp_path, monkeypatch):
    monkeypatch.setattr(disco, "OLLAMA", tmp_path)
    (tmp_path / "manifests/registry.ollama.ai/library/phi4").mkdir(parents=True)
    (tmp_path / "manifests/registry.ollama.ai/library/phi4/14b").write_text(
        '{"config": {"digest": "sha256:aaa"}, "layers": [{"digest": "sha256:bbb"}]}')
    (tmp_path / "blobs").mkdir()
    for nome in ("sha256-aaa", "sha256-bbb", "sha256-ccc", "sha256-ddd-partial"):
        (tmp_path / "blobs" / nome).write_bytes(b"x" * 10)
    r = disco.blobs_sem_dono()
    assert sorted(a["arquivo"] for a in r["arquivos"]) == ["sha256-ccc", "sha256-ddd-partial"]


def test_faxina_apaga_sobra_velha_e_poupa_a_nova_e_o_download(tmp_path, monkeypatch):
    """03/12/2026: 7 GB de arquivos sem modelo seguravam o gemma2 de voltar."""
    import os as _os
    monkeypatch.setattr(disco, "OLLAMA", tmp_path)
    monkeypatch.setattr(disco, "HOME", tmp_path / "home")
    (tmp_path / "manifests/r/library/phi4").mkdir(parents=True)
    (tmp_path / "manifests/r/library/phi4/14b").write_text('{"layers": [{"digest": "sha256:usado"}]}')
    (tmp_path / "blobs").mkdir()
    velho = time.time() - 2 * 3600
    for nome in ("sha256-usado", "sha256-velha", "sha256-nova"):
        (tmp_path / "blobs" / nome).write_bytes(b"x" * 10)
    for nome in ("sha256-usado", "sha256-velha"):
        _os.utime(tmp_path / "blobs" / nome, (velho, velho))
    q = FilaFalsa([])
    q._baixando = {"model": "gemma2:9b"}
    assert disco._sobras_ollama(q) == 0                      # baixando agora: não mexe em nada
    q._baixando = None
    disco._sobras_ollama(q)
    assert sorted(p.name for p in (tmp_path / "blobs").iterdir()) == ["sha256-nova", "sha256-usado"]


def _arquivo(p, kb, dias):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"x" * kb * 1024)
    t = time.time() - dias * 86400
    import os as _os
    _os.utime(p, (t, t))


def test_limpar_velhos_poupa_o_novo_e_nao_segue_link(tmp_path):
    """Felipe, 03/12/2026: Caches e Logs da Biblioteca podem ser apagados; só sai o arquivo velho."""
    fora = tmp_path / "fora" / "importante.txt"
    _arquivo(fora, 1, 30)
    caches = tmp_path / "Caches"
    _arquivo(caches / "app" / "velho.bin", 4, 3)
    _arquivo(caches / "app" / "novo.bin", 4, 0)
    _arquivo(caches / "vazia" / "x.bin", 1, 3)
    (caches / "link").symlink_to(tmp_path / "fora")
    liberado = disco._limpar_velhos(caches, 1)
    assert liberado == 5 * 1024
    assert (caches / "app" / "novo.bin").exists() and not (caches / "app" / "velho.bin").exists()
    assert not (caches / "vazia").exists()                     # pasta que ficou vazia sai
    assert fora.exists()                                       # o link para fora não é seguido


def test_biblioteca_so_limpa_quando_passa_do_limite_ou_cresce_rapido(tmp_path, monkeypatch):
    monkeypatch.setattr(disco, "HOME", tmp_path)
    monkeypatch.setattr(disco, "BIBLIOTECA", {"Caches": {"limite_gb": 1 / 2**20 * 10, "cresce_gb_24h": 100,
                                                          "idade_dias": 1}})   # limite: 10 KB
    _arquivo(tmp_path / "Library/Caches/a/velho.bin", 4, 3)
    r = disco.cuidar_biblioteca()
    assert r["limpezas"] == [] and (tmp_path / "Library/Caches/a/velho.bin").exists()     # abaixo do limite: fica
    _arquivo(tmp_path / "Library/Caches/b/grande.bin", 20, 3)
    r = disco.cuidar_biblioteca()
    assert r["limpezas"][0]["motivo"].startswith("passou de") and r["liberado"] == 24 * 1024
    assert not (tmp_path / "Library/Caches/b/grande.bin").exists()
    p = disco._biblioteca_para_painel()[0]
    assert p["pasta"] == "~/Library/Caches" and len(p["serie"]) == 2


def test_agente_tira_modelos_parados_sem_150_gb_livres(monkeypatch):
    q = FilaForcada([("phi4:14b", 8.4), ("gemma2:9b", 5.0)], carregados=["gemma2:9b"])
    monkeypatch.setattr(disco, "MANTER_MODELOS_GB", 150.0)
    monkeypatch.setattr(disco, "livre_gb", lambda: 23.0)
    assert disco.apagar_modelos_ociosos(q) == ["phi4:14b"]          # o carregado (em uso) fica
    assert q.apagados == [("phi4:14b", True)]
    monkeypatch.setattr(disco, "livre_gb", lambda: 151.0)
    assert disco.apagar_modelos_ociosos(q) == []


def test_guardar_no_drive_confere_apaga_e_traz_de_volta(tmp_path, monkeypatch):
    """Felipe, 03/12/2026: guardar a ~/.gemini no Drive e usar depois."""
    home, drive = tmp_path / "home", tmp_path / "drive"
    drive.mkdir()
    monkeypatch.setattr(disco, "HOME", home)
    monkeypatch.setattr(disco, "_em_uso", lambda p: [])
    monkeypatch.setattr(disco, "livre_gb", lambda: 500.0)
    (home / ".gemini/sub").mkdir(parents=True)
    (home / ".gemini/sub/a.txt").write_text("conteúdo")
    (home / ".gemini/b.bin").write_bytes(b"x" * 100)
    r = disco.guardar_no_drive("~/.gemini".replace("~", str(home)), destino=drive)
    assert r["status"] == "guardado", r
    assert not (home / ".gemini").exists()
    assert (drive / "Gateway-guardados" / f"{r['id']}.tar.gz").exists()
    assert disco.guardados()[0]["status"] == "guardado"
    monkeypatch.setattr(disco.os.path, "expanduser", lambda s: s.replace("~", str(home)))
    t = disco.trazer_do_drive(r["id"])
    assert t["ok"], t
    assert (home / ".gemini/sub/a.txt").read_text() == "conteúdo"
    assert disco.trazer_do_drive(r["id"])["ok"] is False       # já restaurado


def test_guardar_recusa_pasta_proibida_link_e_em_uso(tmp_path, monkeypatch):
    home = tmp_path / "home"
    monkeypatch.setattr(disco, "HOME", home)
    monkeypatch.setattr(disco, "livre_gb", lambda: 500.0)
    (home / "Falador").mkdir(parents=True)
    (home / "real").mkdir()
    (home / "atalho").symlink_to(home / "real")
    assert "usada pelas apps" in disco.guardar_no_drive(str(home / "Falador"), destino=tmp_path)["erro"]
    assert "atalho" in disco.guardar_no_drive(str(home / "atalho"), destino=tmp_path)["erro"]
    monkeypatch.setattr(disco, "_em_uso", lambda p: ["Antigravity"])
    r = disco.guardar_no_drive(str(home / "real"), destino=tmp_path)
    assert r["status"] == "recusado" and "Antigravity" in r["erro"] and (home / "real").exists()


def test_agente_nao_apaga_durante_download_nem_o_recem_baixado(monkeypatch):
    """03/12/2026: o agente apagou modelo no meio do download e logo depois de baixar, antes do uso."""
    from datetime import datetime, timezone
    monkeypatch.setattr(disco, "MANTER_MODELOS_GB", 150.0)
    monkeypatch.setattr(disco, "livre_gb", lambda: 46.0)
    q = FilaForcada([("phi4:14b", 8.4), ("velho:7b", 4.0)])
    agora = datetime.now(timezone.utc).isoformat()
    q.installed_models = lambda: [{"name": "phi4:14b", "size_gb": 8.4, "modified_at": agora},
                                  {"name": "velho:7b", "size_gb": 4.0, "modified_at": "2026-01-01T00:00:00Z"}]
    q._baixando = {"model": "qwen2.5-coder:7b"}
    assert disco.apagar_modelos_ociosos(q) == []           # tem download andando
    q._baixando = None
    assert disco.apagar_modelos_ociosos(q) == ["velho:7b"]  # o recém-baixado espera o uso


def test_producao_tambem_sai_so_a_reserva_segura(monkeypatch):
    """Felipe, 04/12/2026: "eu falo sobre não manter modelos e você mantém". Sem 150 GB livres, nenhum modelo fica
    no disco depois de usado, nem o de produção; só a reserva de um laço de trabalho (até 15 min) segura."""
    monkeypatch.setattr(disco, "MANTER_MODELOS_GB", 150.0)
    monkeypatch.setattr(disco, "livre_gb", lambda: 46.0)
    monkeypatch.setattr(disco.registry, "all_apps",
                        lambda: [{"name": "investigador", "manifest": {"ai": {"models": ["qwen2.5-coder:7b"]}}},
                                 {"name": "falador", "manifest": {"ai": {"models": ["*"]}}}])
    pais(apps=["investigador", "falador"])
    q = FilaForcada([("qwen2.5-coder:7b", 4.4), ("phi4:14b", 8.4), ("garimpado:7b", 4.0), ("teste:3b", 2.0)])
    q._pins = [{"app": "falador", "model": "phi4:14b"}]
    assert disco.pode_apagar_depois_de_usar("qwen2.5-coder:7b", q) is True       # 22/12: app escolher não basta
    assert disco.pode_apagar_depois_de_usar("phi4:14b", q) is True               # 22/12: nem com pin
    assert disco.pode_apagar_depois_de_usar("garimpado:7b", q) is True
    r = disco.reservar_modelo("investigador", "teste:3b", ttl_s=5000, motivo="laço")
    assert r["ttl_s"] == 900                                                     # prazo máximo de 15 min
    assert disco.pode_apagar_depois_de_usar("teste:3b", q) is False
    assert sorted(disco.apagar_modelos_ociosos(q)) == ["garimpado:7b", "phi4:14b", "qwen2.5-coder:7b"]
    assert disco.liberar_reserva(r["id"], "outra-app") is False                  # só a dona libera
    assert disco.liberar_reserva(r["id"], "investigador") is True
    assert disco.pode_apagar_depois_de_usar("teste:3b", q) is True


def test_oportunidades_acha_e_so_apaga_o_que_esta_na_lista(tmp_path, monkeypatch):
    """Felipe, 03/12/2026: "eu quero achar oportunidades de liberação de espaço"."""
    home, apps, drive = tmp_path / "home", tmp_path / "Applications", tmp_path / "drive"
    for d in (home / "Library/Caches/com.x", home / "Library/Application Support/Velho", home / ".cache/pip",
              home / "projeto_backup", home / "Docs", apps / "Velho.app/Contents", home / "Library/Preferences", drive):
        d.mkdir(parents=True)
    for f in ("Library/Caches/com.x/c", "Library/Application Support/Velho/d", ".cache/pip/p", "projeto_backup/b"):
        (home / f).write_bytes(b"x" * 2000)
    import plistlib
    (apps / "Velho.app/Contents/Info.plist").write_bytes(plistlib.dumps({"CFBundleIdentifier": "com.velho"}))
    pref = home / "Library/Preferences/com.velho.plist"
    pref.write_text("x")
    velho = time.time() - 200 * 86400
    os.utime(pref, (velho, velho))
    grande = home / "Docs/filme.mov"
    grande.write_bytes(b"x" * 2000)
    os.utime(grande, (velho, velho))
    os.symlink(drive, home / "Google Drive")
    monkeypatch.setattr(disco, "HOME", home)
    monkeypatch.setattr(disco, "APLICATIVOS", apps)
    monkeypatch.setattr(disco, "OPORTUNIDADE_MIN_GB", 0)
    monkeypatch.setattr(disco, "ARQUIVO_GRANDE_GB", 0)
    monkeypatch.setattr(disco, "drive_raiz", lambda: drive)
    monkeypatch.setattr(disco, "livre_gb", lambda: 100.0)
    itens = {x["tipo"]: x for x in disco.procurar_oportunidades()}
    assert {"app parado", "dados de app", "cache", "cache de ferramenta", "backup", "arquivo grande"} <= set(itens)
    assert "200 dias" in itens["app parado"]["motivo"]
    assert "não abre há 200 dias" in itens["dados de app"]["motivo"]
    assert itens["backup"]["pode_guardar"] is True
    assert disco.acao_oportunidade("nao-existe", "apagar")["ok"] is False   # só o que o agente listou
    assert disco.acao_oportunidade(itens["cache"]["id"], "apagar")["ok"] is True
    assert not (home / "Library/Caches/com.x").exists()
    assert disco.acao_oportunidade(itens["cache"]["id"], "apagar")["ok"] is False  # saiu da lista
    assert all("Google Drive" not in x["caminho"] for x in itens.values())


def test_nem_o_grande_de_app_fica_sem_motivo(monkeypatch):
    """Felipe, 22/12/2026: sai todo modelo sem 100% em tudo (troca a regra de 08/12, em que o grande de app ficava)."""
    monkeypatch.setattr(disco, "MANTER_MODELOS_GB", 150.0)
    monkeypatch.setattr(disco, "livre_gb", lambda: 30.0)
    monkeypatch.setattr(disco.registry, "all_apps",
                        lambda: [{"name": "falador", "manifest": {"ai": {"models": ["mistral:7b", "smollm2:135m"]}}}])
    pais(apps=["falador"])
    q = FilaForcada([("mistral:7b", 8.4), ("smollm2:135m", 0.27), ("garimpado:7b", 4.0)])
    assert disco.pode_apagar_depois_de_usar("mistral:7b", q) is True
    assert disco.pode_apagar_depois_de_usar("smollm2:135m", q) is True         # pequeno baixa toda hora
    assert disco.pode_apagar_depois_de_usar("garimpado:7b", q) is True         # grande sem app (garimpo) sai
    assert sorted(disco.apagar_modelos_ociosos(q)) == ["garimpado:7b", "mistral:7b", "smollm2:135m"]
    n, nomes = disco._modelos_reserva(FilaForcada([("mistral:7b", 8.4)]), int(5 * 2**30))
    assert nomes == ["mistral:7b"]                                             # faltando espaço, até ele sai


def test_modelos_parados_pula_protegido(monkeypatch):
    """_modelos_parados nunca tenta apagar modelo protegido para não gerar model_delete_denied."""
    agora = time.time()
    monkeypatch.setattr(disco.registry, "all_apps", lambda: [])
    class QProt:
        chamados = []
        def loaded_models(self):
            return []
        def installed_models(self):
            return [{"name": "phi4:14b", "size_gb": 9.1, "modified_at": "2020-01-01T00:00:00Z"}]
        def is_protected(self, nome):
            return (nome == "phi4:14b", "modelo base protegido")
        def delete_model(self, nome):
            self.chamados.append(nome)
            return (False, "modelo base protegido")
    q = QProt()
    feito, apagados = disco._modelos_parados(q, int(5 * 2**30))
    assert feito == 0 and apagados == [] and q.chamados == []
