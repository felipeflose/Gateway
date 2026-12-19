"""gateway/hook_leis.py: as leis do CLAUDE.md como hook do Claude Code."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from gateway import hook_leis

RAIZ_REPO = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def estado_temporario(tmp_path, monkeypatch):
    monkeypatch.setattr(hook_leis, "ESTADO", tmp_path / "sessoes")


@pytest.mark.parametrize("comando", [
    "ollama run qwen2.5:7b 'oi'",
    "ollama pull llama3",
    "ollama rm qwen2.5:14b",
    "curl -s http://127.0.0.1:11434/api/generate -d '{}'",
    "curl localhost:11434/api/pull -d '{\"name\":\"x\"}'",
    "cat .env",
    "cat ~/Gateway/.env",
    "grep TOKEN .env",
    "sed -n 1,5p /Users/felipeflose/Gateway/.env",
    "echo $ADMIN_TOKEN",
    "echo \"${INTERNAL_TOKEN}\"",
    "printenv",
    "printenv ADMIN_TOKEN",
    "env",
    "ls && env",
    "rm -rf data/backups",
    "rm /Users/felipeflose/Gateway/data/gateway.db",
    "find data/ -name '*.log' -delete",
    "psql -d gateway_db -c 'DROP TABLE apps'",
    "psql -c 'truncate table ai_tasks'",
])
def test_bash_proibido(comando):
    assert hook_leis.checar_bash(comando)


@pytest.mark.parametrize("comando", [
    "curl -s http://127.0.0.1:11434/api/ps",
    "curl -s http://127.0.0.1:11434/api/tags",
    "ollama list",
    "cat .env.example",
    "ls -la .env",
    "test -f .env && echo ok",
    "curl -s -H \"Authorization: Bearer $ADMIN_TOKEN\" http://127.0.0.1:3050/health",
    "env GATEWAY_TEST_PG_URL=postgresql://localhost/gateway_test .venv/bin/python -m pytest -q tests",
    "echo pronto",
    "ls data/",
    "rm /tmp/data/x",
    "rm metadata/x.json",
    "psql -d gateway_db -c 'SELECT count(*) FROM ai_tasks'",
    ".venv/bin/python -m pytest -q tests",
])
def test_bash_permitido(comando):
    assert hook_leis.checar_bash(comando) is None


def _criar(raiz: Path, rel: str) -> Path:
    p = raiz / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("x")
    return p


def test_edicao_de_arquivo_de_outra_sessao_e_recusada(tmp_path):
    _criar(tmp_path, "gateway/x.py")
    motivo = hook_leis.checar_edicao(str(tmp_path / "gateway" / "x.py"), "s1", em_edicao=["gateway/x.py"],
                                     raiz=tmp_path)
    assert motivo and "gateway/x.py" in motivo


def test_edicao_de_arquivo_limpo_passa(tmp_path):
    _criar(tmp_path, "gateway/y.py")
    assert hook_leis.checar_edicao(str(tmp_path / "gateway" / "y.py"), "s1", em_edicao=["gateway/x.py"],
                                   raiz=tmp_path) is None


def test_pasta_nova_de_outra_sessao_tambem_conta(tmp_path):
    _criar(tmp_path, "novo/a.py")
    assert hook_leis.checar_edicao(str(tmp_path / "novo" / "a.py"), "s1", em_edicao=["novo/"], raiz=tmp_path)


def test_arquivo_que_ainda_nao_existe_pode_ser_criado(tmp_path):
    (tmp_path / "novo").mkdir()
    assert hook_leis.checar_edicao(str(tmp_path / "novo" / "b.py"), "s1", em_edicao=["novo/"],
                                   raiz=tmp_path) is None


def test_sessao_pode_seguir_editando_o_que_ela_mesma_mudou(tmp_path):
    _criar(tmp_path, "gateway/x.py")
    hook_leis.marcar("s1", "gateway/x.py")
    assert hook_leis.checar_edicao(str(tmp_path / "gateway" / "x.py"), "s1", em_edicao=["gateway/x.py"],
                                   raiz=tmp_path) is None
    assert hook_leis.checar_edicao(str(tmp_path / "gateway" / "x.py"), "s2", em_edicao=["gateway/x.py"],
                                   raiz=tmp_path)


def test_fora_do_checkout_fica_livre(tmp_path):
    fora = _criar(tmp_path.parent, "outro-repo/x.py")
    assert hook_leis.checar_edicao(str(fora), "s1", em_edicao=["x.py"], raiz=tmp_path) is None


def test_arquivos_em_edicao_le_o_git_de_verdade(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    _criar(tmp_path, "a.py")
    _criar(tmp_path, "data/b.db")
    _criar(tmp_path, "nova/c.py")
    em = hook_leis.arquivos_em_edicao(tmp_path)
    assert "a.py" in em and "nova/" in em
    assert not any(p.startswith("data/") for p in em)


def _rodar(evento) -> subprocess.CompletedProcess:
    entrada = json.dumps(evento) if isinstance(evento, dict) else evento
    return subprocess.run([sys.executable, "-m", "gateway.hook_leis"], input=entrada, capture_output=True,
                          text=True, cwd=RAIZ_REPO)


def test_main_bloqueia_com_saida_2_e_motivo():
    r = _rodar({"hook_event_name": "PreToolUse", "tool_name": "Bash", "session_id": "t",
                "tool_input": {"command": "cat .env"}})
    assert r.returncode == 2 and "token" in r.stderr


def test_main_deixa_passar_o_normal_e_a_entrada_quebrada():
    assert _rodar({"hook_event_name": "PreToolUse", "tool_name": "Bash", "session_id": "t",
                   "tool_input": {"command": "ls"}}).returncode == 0
    assert _rodar("isto não é json").returncode == 0
