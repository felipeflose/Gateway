import os
import re
from fnmatch import fnmatchcase
from pathlib import Path

LINHA = re.compile(r"^- ([^|]+?) \| (.+?) => (SIM|NÃO|FELIPE) \| (.+?) \|[^|]*$")
PADRAO = "~/.claude/skills/zeus-respostas/SKILL.md"

def consultar(quem, pergunta):
    caminho = os.environ.get("ZEUS_RESPOSTAS", PADRAO)
    if not caminho:
        return None
    try:
        linhas = Path(caminho).expanduser().read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for linha in linhas:
        m = LINHA.match(linha.strip())
        if m and fnmatchcase(quem.lower(), m[1].lower()) and fnmatchcase(pergunta.lower(), m[2].lower()):
            porque = m[4] if m[3] != "FELIPE" else f"NAO SEI: só o Felipe decide ({m[4]})"
            aprova = m[3] == "SIM"
            return {"aprova": aprova, "porque": porque, "quem": "respostas"}
    return None
