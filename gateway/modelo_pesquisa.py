"""Busca na internet sobre um modelo: página do Ollama e API do Hugging Face."""

import html
import json
import re


def _pegar(url):
    import requests

    r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
    r.raise_for_status()
    return r.text


def pesquisar(model, pegar=None):
    pegar = pegar or _pegar
    partes, fontes = [], []
    nome = model.lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]*(:[a-z0-9._-]+)?", nome):
        return {"resumo": "", "fontes": []}

    try:
        url = f"https://ollama.com/library/{nome.split(':')[0]}"
        m = re.search(r'<meta name="description" content="([^"]*)"', pegar(url))
        if m and m.group(1).strip():
            partes.append(" ".join(html.unescape(m.group(1)).split())[:300])
            fontes.append(url)
    except Exception:
        pass

    try:
        busca = nome.replace(":", "-")
        lista = json.loads(
            pegar(f"https://huggingface.co/api/models?search={busca}&sort=downloads&limit=10")
        )
        chave = re.sub(r"[^a-z0-9]", "", busca)
        for x in lista:
            if re.sub(r"[^a-z0-9]", "", x["id"].lower().split("/")[-1]).startswith(chave):
                partes.append(
                    f"Hugging Face: {x['id']}, {x.get('pipeline_tag')}, {x.get('downloads')} downloads."
                )
                fontes.append(f"https://huggingface.co/{x['id']}")
                break
    except Exception:
        pass

    return {"resumo": " ".join(partes), "fontes": fontes}
