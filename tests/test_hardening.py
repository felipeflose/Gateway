"""Segurança básica do Gateway (KAN-93, KAN-198, KAN-200 do Investigador): nada de segredo no código, .env fora do
git, tudo escutando só no próprio Mac e token guardado só como hash."""
import re
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SEGREDOS = re.compile(r"ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{30,}|"
                      r"ATATT[A-Za-z0-9_-]{20,}|xox[bp]-[A-Za-z0-9-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----")


def _fontes():
    for pasta in ("gateway", "clients", "scripts", "skill", "whatsapp/src", "launchd", "config"):
        for p in (RAIZ / pasta).rglob("*"):
            if p.is_file() and p.suffix in {".py", ".mjs", ".js", ".json", ".md", ".plist", ".sh", ".html"}:
                yield p


def test_nenhum_segredo_no_codigo():
    achados = [f"{p.relative_to(RAIZ)}" for p in _fontes() if SEGREDOS.search(p.read_text(errors="ignore"))]
    assert achados == []


def test_padrao_pega_token_de_verdade():
    assert SEGREDOS.search("token = 'ghp_" + "a" * 36 + "'")


def test_env_e_dados_fora_do_git():
    r = subprocess.run(["git", "ls-files", ".env", "data", "logs"], cwd=RAIZ, capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip() == ""


def test_escuta_so_no_proprio_mac():
    from gateway import config
    assert config.HOST == "127.0.0.1"
    assert "const HOST = '127.0.0.1'" in (RAIZ / "whatsapp/src/main.mjs").read_text()


def test_token_de_app_fica_so_como_hash():
    from gateway import db, registry
    from tests.conftest import manifest
    _, token = registry.register(manifest("cofre"))
    linha = str(db.query("select * from apps where name='cofre'"))
    assert token and token not in linha


def test_sql_do_gateway_traduzido_para_postgres():
    """Migração para o PostgreSQL (29/11/2026): o SQL do Gateway continua num dialeto só e é traduzido aqui."""
    from gateway import db
    assert db._pg("INSERT OR IGNORE INTO wa_seen_ids(message_id, ts) VALUES(?,?)") == \
        "INSERT INTO wa_seen_ids(message_id, ts) VALUES(%s,%s) ON CONFLICT DO NOTHING"
    assert db._pg("INSERT OR REPLACE INTO ai_pins(app,model,reason,ts) VALUES(?,?,?,?)").endswith(
        "ON CONFLICT (app, model) DO UPDATE SET reason=EXCLUDED.reason, ts=EXCLUDED.ts")
    assert db._pg("SELECT * FROM t WHERE a LIKE '%x%' AND b=?") == "SELECT * FROM t WHERE a LIKE '%%x%%' AND b=%s"
    ddl = " ".join(db._pg_schema())
    assert "BIGSERIAL PRIMARY KEY" in ddl and " REAL" not in ddl     # REAL no PostgreSQL cortaria os horários


def test_toda_tabela_com_insert_or_replace_tem_chave():
    import re
    from gateway import db
    usadas = set()
    for p in (RAIZ / "gateway").glob("*.py"):
        usadas |= set(re.findall(r"INSERT OR REPLACE INTO (\w+)", p.read_text()))
    assert usadas <= set(db.PKS)


def test_audit_module_ts_index_e_health_async():
    import inspect
    from gateway import db, main
    assert "idx_audit_module_ts" in db.SCHEMA
    assert "audit_events(module, ts)" in db.SCHEMA
    assert inspect.iscoroutinefunction(main.health)
