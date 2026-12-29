#!/usr/bin/env python3
"""Foto do Ω por métrica (lê só o HTTP do Gateway) e comparação com a foto anterior.

Uso: scripts/omega_foto.py  -> grava data/omega/AAAAMMDD-HHMMSS.json e mostra o que mudou.
"""
import json
import time
import urllib.request
from pathlib import Path

PASTA = Path(__file__).resolve().parent.parent / "data" / "omega"
URL = "http://127.0.0.1:3050/v1/omega?incluir_metricas=true"


def resumir(omega: dict) -> dict:
    return {"omega_pct": omega["omega_pct"], "calculado_em": omega["calculado_em"],
            "metricas": {m["codigo"]: {"nome": m["nome"], "valor": m["valor"], "pontos": m["pontos"]}
                         for r in omega["ranking"] for m in r["metricas"]}}


def comparar(antes: dict, depois: dict) -> dict:
    a, d = antes["metricas"], depois["metricas"]
    return {"omega": (antes["omega_pct"], depois["omega_pct"]),
            "viraram_verdes": sorted(c for c in d if c in a and a[c]["pontos"] < 1 <= d[c]["pontos"]),
            "regrediram": sorted(c for c in d if c in a and d[c]["pontos"] < a[c]["pontos"]),
            "novas_falhando": sorted(c for c in d if c not in a and d[c]["pontos"] < 1)}


def main() -> None:
    with urllib.request.urlopen(URL, timeout=180) as r:
        foto = resumir(json.load(r))
    PASTA.mkdir(parents=True, exist_ok=True)
    anteriores = sorted(PASTA.glob("*.json"))
    (PASTA / f"{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(foto, ensure_ascii=False))
    falhas = sum(1 for m in foto["metricas"].values() if m["pontos"] < 1)
    print(f"Ω {foto['omega_pct']} · {len(foto['metricas'])} métricas · {falhas} falhando")
    if anteriores:
        d = comparar(json.loads(anteriores[-1].read_text()), foto)
        print(f"desde {anteriores[-1].stem}: Ω {d['omega'][0]} -> {d['omega'][1]}")
        for chave in ("viraram_verdes", "regrediram", "novas_falhando"):
            print(f"  {chave}: {len(d[chave])}")
            for c in d[chave]:
                print(f"    {c} {foto['metricas'][c]['nome']} = {foto['metricas'][c]['valor']}")


if __name__ == "__main__":
    main()
