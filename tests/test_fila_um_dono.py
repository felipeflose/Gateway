"""Só existe uma fila de IA: um segundo processo não abre outra cópia (e não cancela tarefa da fila real)."""
import subprocess
import sys
import time
from pathlib import Path

import pytest

from gateway import ai_queue, db
from tests.conftest import pais

RAIZ = Path(__file__).resolve().parent.parent

SEGURA = ("import fcntl,os,sys,time; fd=os.open(sys.argv[1],os.O_CREAT|os.O_RDWR,0o600); "
          "fcntl.flock(fd,fcntl.LOCK_EX); os.pwrite(fd,b'4242\\n',0); print('ok',flush=True); time.sleep(60)")


@pytest.fixture
def outro_dono(tmp_path, monkeypatch):
    trava = tmp_path / "fila.lock"
    monkeypatch.setenv("GATEWAY_FILA_TRAVA", str(trava))
    monkeypatch.setattr(ai_queue, "_trava_fd", None)
    p = subprocess.Popen([sys.executable, "-c", SEGURA, str(trava)], stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline().strip() == "ok"
    yield p
    p.kill()
    p.wait()


def test_segunda_fila_para_antes_de_mexer_nas_tarefas(outro_dono, monkeypatch):
    pais(apps=("gateway",), modelos=("m",))
    db.execute("INSERT INTO ai_tasks(task_id, app, category, title, model, kind, priority, status, created_at) "
               "VALUES('t1','gateway','cerbero','x','m','generate',4,'running',?)", (time.time(),))
    monkeypatch.setattr(ai_queue, "_garantir_dono",
                        lambda espera_s=0.2, f=ai_queue._garantir_dono: f(espera_s))
    with pytest.raises(ai_queue.FilaDeOutroDono, match="4242"):
        ai_queue.AIQueue(ollama_url="http://ollama.test", start_worker=False)
    assert db.one("SELECT status FROM ai_tasks WHERE task_id='t1'")["status"] == "running"
    assert ai_queue._trava_fd is None


def test_dono_abre_varias_vezes_no_mesmo_processo(tmp_path, monkeypatch):
    monkeypatch.setenv("GATEWAY_FILA_TRAVA", str(tmp_path / "fila.lock"))
    monkeypatch.setattr(ai_queue, "_trava_fd", None)
    ai_queue.AIQueue(ollama_url="http://ollama.test", start_worker=False)
    ai_queue.AIQueue(ollama_url="http://ollama.test", start_worker=False)
    assert ai_queue._trava_fd is not None
    assert (tmp_path / "fila.lock").read_text().strip() == str(__import__("os").getpid())


def test_espera_o_dono_velho_sair(outro_dono, monkeypatch):
    """Reinício: o Gateway velho ainda saindo; o novo espera e pega a trava."""
    import threading
    monkeypatch.setattr(ai_queue, "_trava_fd", None)
    threading.Timer(0.5, outro_dono.kill).start()
    ai_queue._garantir_dono(espera_s=10)
    assert ai_queue._trava_fd is not None
