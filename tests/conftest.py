import os
import sys
from pathlib import Path

import pytest

os.environ["ADMIN_TOKEN"] = "admin-test"
os.environ["INTERNAL_TOKEN"] = "internal-test"
os.environ["LEGACY_CLIENT"] = ""
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gateway import config, db, registry  # noqa: E402

config.ADMIN_TOKEN = "admin-test"
config.INTERNAL_TOKEN = "internal-test"
config.LEGACY_CLIENT = ""


@pytest.fixture(autouse=True)
def fresh_db(tmp_path):
    db.set_db_path(tmp_path / "gw.db")
    registry._invalidate()
    registry._rl.clear()
    yield


GROUP = "120363000000000001@g.us"
OTHER = "120363000000000002@g.us"


def manifest(name="demo", **over):
    m = {
        "name": name, "description": "app de teste", "owner": "felipe",
        "processes": [{"match": f"python -m {name}_fake_process"}],
        "ai": {"providers": ["ollama", "gemini"], "models": ["qwen2.5:7b", "nomic-embed-text"], "priority": 3},
        "whatsapp": {"group": GROUP, "webhook": "http://127.0.0.1:9/hook", "file_roots": ["/tmp/gwtest"]},
        "catalog": {"pipelines": [{"name": "fluxo", "description": "x"}]},
    }
    m.update(over)
    return m
