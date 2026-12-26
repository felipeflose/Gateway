"""Felipe, 24/12/2026: todo ramo nasce da main, não do que estiver aberto na pasta principal."""
import ast
from pathlib import Path

from gateway import hercules


def bases(modulo):
    arvore = ast.parse(Path(modulo.__file__).read_text(encoding="utf-8"))
    return [n.args[-1].value for n in ast.walk(arvore)
            if isinstance(n, ast.Call) and [getattr(a, "value", None) for a in n.args[:2]] == ["worktree", "add"]]


def test_hercules_abre_da_main():
    assert bases(hercules) == ["main", "main"]
