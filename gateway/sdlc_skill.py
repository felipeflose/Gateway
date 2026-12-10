from pathlib import Path

ARQUIVO = Path(__file__).resolve().parent.parent / "docs" / "sdlc" / "SKILL_CODER.md"

def texto(caminho=None):
    caminho = caminho or ARQUIVO
    if not caminho.exists():
        return ""
    return caminho.read_text()
