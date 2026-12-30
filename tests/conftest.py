import os
os.environ["GATEWAY_AMBIENTE"] = "prod"   # a suíte roda também na pasta do QA: o .env dele não muda o que se testa
import shutil
os.environ["GATEWAY_SDLC"] = "0"
os.environ["JANELA_INTERVALO_S"] = "0"   # janela de subida sempre aberta; test_janela.py liga
os.environ["GATEWAY_ATLAS"] = "0"
os.environ["GATEWAY_CERBERO"] = "0"
os.environ["GATEWAY_ODISSEU"] = "0"
os.environ["ODISSEU_MODELO"] = ""      # teste nunca chama o Claude da assinatura
os.environ["ZEUS_JUIZES"] = ""         # nem o Zeus
os.environ["GATEWAY_ZEUS_ACEITE"] = "0"   # nem aplica card nas apps
os.environ["GATEWAY_ERROS_LOG"] = "0"   # o coletor de erros do log tem teste próprio
os.environ["ZEUS_RESPOSTAS"] = ""       # nem a skill de respostas do Felipe
os.environ["PROMETEU_REGRA"] = "0"     # a fila respeita o modelo do teste; a regra tem teste próprio
os.environ["GATEWAY_PANTEAO"] = "0"
os.environ["GATEWAY_TRAVA_SEM_PROVA"] = "0"   # a trava de modelo sem nota tem teste próprio
os.environ["GATEWAY_LOCAL_PRIMEIRO"] = "0"   # local antes da nuvem tem teste próprio
import sys
from pathlib import Path

import pytest

os.environ["ADMIN_TOKEN"] = "admin-test"
os.environ["INTERNAL_TOKEN"] = "internal-test"
os.environ["LEGACY_CLIENT"] = ""
os.environ["GATEWAY_MEM_GUARD"] = "0"
os.environ["GATEWAY_DISK_JANITOR"] = "0"
os.environ["GATEWAY_BACKUP"] = "0"
os.environ["GATEWAY_CONVERSAS"] = "0"
os.environ["GATEWAY_DBA"] = "0"
os.environ["GATEWAY_DISCO_VARRER"] = "0"
os.environ["GATEWAY_DISK_MANTER_MODELOS_GB"] = "0"   # testes não apagam modelo depois de usar (os que testam isso mudam)
import tempfile  # noqa: E402
# A trava de dono da fila de IA dos testes não é a do Gateway de verdade (que está rodando e é o dono dela).
os.environ["GATEWAY_FILA_TRAVA"] = os.path.join(tempfile.mkdtemp(prefix="gwfila_"), "fila_ia.lock")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gateway import config, db, registry  # noqa: E402

config.ADMIN_TOKEN = "admin-test"
config.INTERNAL_TOKEN = "internal-test"
config.LEGACY_CLIENT = ""


@pytest.fixture(autouse=True)
def nunca_chega_na_nvidia_nem_no_gateway_real(monkeypatch):
    """Nenhum teste fala com a NVIDIA, o Ollama real (:11434), OpenMetadata (:8585) nem o Gateway que está rodando (porta 3050)."""
    from gateway import ai_queue, catalog, disco, mnemosine, nvidia_api
    from gateway import backup
    monkeypatch.setattr(backup, "destino", lambda: None)      # os backups reais no Google Drive
    monkeypatch.setattr(nvidia_api, "URL", "http://nvidia.bloqueada.test/v1/chat/completions")
    monkeypatch.setattr(config, "PORT", 9)
    monkeypatch.setattr(config, "OLLAMA_URL", "http://ollama.bloqueado.test:11434")
    monkeypatch.setenv("OLLAMA_URL", "http://ollama.bloqueado.test:11434")
    monkeypatch.setattr(config, "OPENMETADATA_URL", "http://openmetadata.bloqueado.test/api/v1")
    monkeypatch.setattr(catalog, "_om", None)
    monkeypatch.setattr(ai_queue, "_queue", None)
    monkeypatch.setattr(mnemosine, "desligado_de_proposito", lambda: False)   # não depende do launchd deste Mac
    monkeypatch.setattr(disco, "TEMP", Path("/nao-existe-nos-testes"), raising=False)   # teste não limpa o temporário real


@pytest.fixture(autouse=True)
def jano_de_verdade_fora(monkeypatch):
    """Na pasta da prod o Jano está ligado: teste que o enxergava entrava na fila real de entrega e travava nela."""
    from gateway import jano
    real, ativo = config.DATA_DIR, jano.ativo
    monkeypatch.setattr(jano, "ativo", lambda: config.DATA_DIR != real and ativo())


@pytest.fixture(autouse=True)
def manuais_numa_copia(tmp_path_factory, monkeypatch):
    """Teste não escreve nos manuais do repositório (uma lição gravada por um teste sujava a árvore do QA)."""
    from gateway import playbooks
    copia = tmp_path_factory.mktemp("manuais") / "playbooks"
    shutil.copytree(playbooks.PLAYBOOKS_DIR, copia)
    monkeypatch.setattr(playbooks, "PLAYBOOKS_DIR", copia)


@pytest.fixture(autouse=True)
def nunca_abre_o_qa_nem_o_dev_de_verdade(monkeypatch, tmp_path_factory):
    """A agenda do Limentino só age onde o QA é o de verdade: nos testes, nunca (um teste da fila abriu QA e dev)."""
    from gateway import limentino
    monkeypatch.setattr(limentino, "QA_DE_VERDADE", tmp_path_factory.mktemp("sem-qa") / "nao")
    # o estado dos ambientes mora na pasta da prod: o teste leria (e gravaria) a agenda de verdade
    ambientes = tmp_path_factory.mktemp("ambientes")
    monkeypatch.setattr(limentino, "_arq", lambda amb: ambientes / f"{amb}.json")
    monkeypatch.setattr(limentino, "_trava", lambda amb: ambientes / f"{amb}.trava")    # nunca a trava da entrega de verdade


@pytest.fixture(autouse=True)
def fresh_db(tmp_path):
    from gateway import catalog, mnemosine, nemesis
    db.set_db_path(tmp_path / "gw.db")
    registry._invalidate()
    registry._rl.clear()
    mnemosine._om_cache.update(ts=0.0, val=None)
    catalog.limpar_cache_auditoria()
    nemesis._AUD_CACHE.update(ts=0.0, val=None)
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


def pais(apps=(), modelos=()):
    """Cria os 'pais' que as FOREIGN KEY exigem, para teste que grava direto no banco (o código de produção cria
    sozinho: app pelo registro, modelo por db.garantir_modelo)."""
    for a in apps:
        db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) "
                   "VALUES(?, '{}', 'active', 0, 0)", (a,))
    for m in modelos:
        db.garantir_modelo(m)


@pytest.fixture(autouse=True)
def provas_a_qualquer_hora(monkeypatch):
    """A suíte não pode depender da hora; a regra de poupar o Mac tem teste próprio."""
    from gateway import horai
    monkeypatch.setattr(horai, "PROVAS_SO_FORA_DO_DIA", False)
