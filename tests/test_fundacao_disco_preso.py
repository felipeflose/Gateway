"""Disco dos modelos preso: o Ollama não responde a lista, e isso não pode virar "nada instalado"."""
from gateway import arena_prometeu, atlas


class _Fila:
    def __init__(self, nomes):
        self.nomes = nomes

    def installed_models(self):
        return [{"name": n} for n in self.nomes]


def _prepara(monkeypatch, nomes):
    monkeypatch.setattr(atlas.ai_queue, "get_queue", lambda: _Fila(nomes))
    monkeypatch.setattr(atlas.urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(OSError("preso")))


def test_lista_vazia_mantem_a_ultima_conhecida(monkeypatch):
    monkeypatch.setattr(atlas, "_MODELOS_CACHE", {"ts": 0.0, "val": None})
    _prepara(monkeypatch, ["phi4:14b"])
    assert atlas._modelos_instalados_fila(max_age_s=0) == ["phi4:14b"]
    _prepara(monkeypatch, [])
    assert atlas._modelos_instalados_fila(max_age_s=0) == ["phi4:14b"]
    _prepara(monkeypatch, ["gemma2:9b"])
    assert atlas._modelos_instalados_fila(max_age_s=0) == ["gemma2:9b"]


def test_sem_lista_o_placar_diz_que_nao_sabe(monkeypatch):
    arena_prometeu.db.garantir_modelo("phi4:14b")
    arena_prometeu.db.execute(
        "INSERT INTO prometeu_provas(model, funcao, nota_pct, acertos, total, latencia_s, json_ok_pct, playbook_versao, detalhes, medido_em) "
        "VALUES(?, 'sql_dados', 90, 9, 10, 5, 100, 'v1', '{}', 1)", ("phi4:14b",))
    item = lambda inst: next(x for x in arena_prometeu._placar_unificado(instalados=inst) if x["model"] == "phi4:14b")
    assert item([])["instalado"] is None
    assert item(["gemma2:9b"])["instalado"] is False
    assert item(["phi4:14b"])["instalado"] is True
    assert arena_prometeu.melhor_modelo_para_funcao("sql_dados", instalados=[]) is None
