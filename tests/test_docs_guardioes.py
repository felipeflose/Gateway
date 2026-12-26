from __future__ import annotations

from pathlib import Path
import re

SEMIDEUSES_DOC = Path(__file__).resolve().parent.parent / "docs" / "SEMIDEUSES.md"

DATA_EXPLICITA_RE = re.compile(r"\b(?:\d{4}-\d{2}(?:-\d{2})?|\d{2}/\d{2}/\d{4}|\d{2}/\d{4})\b")
SETE_GUARDIOES_RE = re.compile(r"\b7\s+guardi[õo]es\b", re.IGNORECASE)


def test_semideuses_sem_7_guardioes_sem_data() -> None:
    texto = SEMIDEUSES_DOC.read_text(encoding="utf-8")
    violacoes = [
        f"L{idx}: {linha}"
        for idx, linha in enumerate(texto.splitlines(), start=1)
        if SETE_GUARDIOES_RE.search(linha) and not DATA_EXPLICITA_RE.search(linha)
    ]
    assert not violacoes, "Menções a '7 Guardiões' sem data explícita:\n" + "\n".join(violacoes)


def test_semideuses_menciona_13_n1_e_13_n2() -> None:
    texto = SEMIDEUSES_DOC.read_text(encoding="utf-8")
    assert re.search(r"\b13\s+(?:guardi[õo]es\s+)?N1\b", texto, re.IGNORECASE), (
        "docs/SEMIDEUSES.md deve associar '13' a N1"
    )
    assert re.search(r"\b13\s+(?:parceiros\s+)?N2\b", texto, re.IGNORECASE), (
        "docs/SEMIDEUSES.md deve associar '13' a N2"
    )
