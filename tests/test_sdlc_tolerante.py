import json

from gateway import sdlc_tolerante as t

M = "=" * 3


def test_resposta_certa_nao_muda():
    r = f"{M} a.py {M}\nX = 1\n{M} fim {M}\n{M} EDITAR b.py {M}\n<<<<\nY = 1\n====\nY = 2\n>>>>\n{M} fim {M}\n"
    assert t.normalizar(r) == r


def test_tira_crases_em_volta_e_dentro_do_bloco():
    r = f"```python\n{M} a.py {M}\n```python\nX = 1\n```\n{M} fim {M}\n```\n"
    assert t.normalizar(r) == f"{M} a.py {M}\nX = 1\n{M} fim {M}\n"


def test_editar_sem_trecho_vira_arquivo_inteiro():
    r = f"{M} EDITAR novo.py {M}\n```python\nimport os\n```\n{M} fim {M}\n"
    assert t.normalizar(r) == f"{M} novo.py {M}\nimport os\n{M} fim {M}\n"


def test_desembrulha_json():
    dentro = f"{M} a.py {M}\nX = 1\n{M} fim {M}\n"
    r = "```json\n" + json.dumps({"response": dentro}) + "\n```"
    assert t.normalizar(r) == dentro
    assert t.normalizar(json.dumps({"ok": True})) == json.dumps({"ok": True})


def test_crase_no_meio_do_codigo_fica():
    r = f"{M} README.md {M}\ntexto\n```\ncodigo\n```\nfim do texto\n{M} fim {M}\n"
    assert t.normalizar(r) == r
