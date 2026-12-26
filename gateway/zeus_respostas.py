import os
import re
from fnmatch import fnmatchcase
from pathlib import Path

LINHA = re.compile(r"^- ([^|]+?) \| (.+?) => (SIM|NÃO|FELIPE) \| (.+?) \|[^|]*$")
PADRAO = "~/.claude/skills/zeus-respostas/SKILL.md"

def _achar(quem, pergunta):
    """A primeira linha da skill que casa: (match, origem) ou None."""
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
            return m, linha.rsplit("|", 1)[-1].strip()
    return None


def consultar(quem, pergunta):
    achou = _achar(quem, pergunta)
    if not achou:
        return None
    m = achou[0]
    porque = m[4] if m[3] != "FELIPE" else f"NAO SEI: só o Felipe decide ({m[4]})"
    return {"aprova": m[3] == "SIM", "porque": porque, "quem": "respostas"}


def regra(quem, pergunta):
    """Qual regra da skill respondeu, para a justificativa: "socrates | julgar KPI * (código)"."""
    achou = _achar(quem, pergunta)
    return f"{achou[0][1]} | {achou[0][2]} ({achou[1]})" if achou else ""
