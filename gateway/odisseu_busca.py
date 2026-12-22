"""Acha no repositório os arquivos que o pedido cita, pelo nome e pelo conteúdo (BM25).

Antes a busca olhava só o caminho: "Tártaro" não casava com tartaro.py, "gateway" casava com tudo, e cards diferentes
saíam todos com gateway/maturidade_agentes/inteligencia.py (KAN-3063, KAN-3069 e KAN-3072, 22/12/2026).
"""
from __future__ import annotations

import math
import os
import re
import unicodedata
from collections import Counter
from pathlib import Path

SUFIXOS = (".py", ".js", ".ts", ".tsx", ".html", ".sh", ".json", ".md", ".yml", ".yaml")
MAX_BYTES = 400_000            # acima disso é dado ou arquivo gerado
PESO_NOME = 3.0                # palavra no nome do arquivo vale mais que no texto
PESO_CODIGO = {".md": 0.4, ".json": 0.4, ".yml": 0.6, ".yaml": 0.6, ".html": 0.7}
VAZIAS = set("""com para que uma dos das nao por como este esta isso card cards spec teste testes test tests pedido arquivos aceite
nivel modelo assinatura exemplos casos limite passos faca quando sem mais cada ser sao tem ter foi pelo pela seu sua novo nova
def self return import from true false none str int dict list the and for pytest python venv bin""".split())


def palavras(texto: str) -> list[str]:
    """Minúsculas, sem acento e com o nome_composto quebrado."""
    plano = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return [p for p in re.findall(r"[a-z0-9]{3,}", plano) if p not in VAZIAS]


def arquivos(pasta: Path, ignorar: set[str]) -> list[str]:
    achados = []
    for raiz, dirs, nomes in os.walk(pasta):
        dirs[:] = [d for d in dirs if d not in ignorar]
        achados += [os.path.relpath(os.path.join(raiz, n), pasta) for n in nomes if n.endswith(SUFIXOS)]
    return sorted(achados)


def ordenar(pasta: Path, texto: str, ignorar: set[str], limite: int) -> list[str]:
    """Arquivos mais ligados ao texto primeiro."""
    busca = set(palavras(texto))
    docs: dict[str, tuple[Counter, set[str], int]] = {}
    for rel in arquivos(pasta, ignorar):
        try:
            alvo = pasta / rel
            conteudo = alvo.read_text(encoding="utf-8", errors="ignore") if alvo.stat().st_size <= MAX_BYTES else ""
        except OSError:
            continue
        ps = palavras(conteudo)
        docs[rel] = (Counter(p for p in ps if p in busca), busca & set(palavras(Path(rel).stem)), len(ps))
    if not docs:
        return []
    n, media = len(docs), max(1.0, sum(d[2] for d in docs.values()) / len(docs))
    df = Counter(p for tf, nome, _ in docs.values() for p in set(tf) | nome)
    idf = {p: math.log(1 + (n - q + 0.5) / (q + 0.5)) for p, q in df.items()}

    def nota(rel: str) -> float:
        tf, nome, tam = docs[rel]
        corpo = sum(idf[p] * q * 2.2 / (q + 1.2 * (0.25 + 0.75 * tam / media)) for p, q in tf.items())
        return (corpo + PESO_NOME * sum(idf[p] for p in nome)) * PESO_CODIGO.get(Path(rel).suffix, 1.0)
    return sorted(docs, key=lambda r: (-nota(r), r))[:limite]
