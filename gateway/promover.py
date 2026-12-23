"""Regra de promoção QA → prod. Fixa, sem IA: subiu no QA e ficou saudável, vai; se a prod falhar, volta."""
from __future__ import annotations


def _ok(sobe, saudavel, sha) -> bool:
    try:
        return bool(sobe(sha) and saudavel())
    except Exception:  # noqa: BLE001
        return False


def promover(sha, *, sobe_qa, saudavel_qa, sobe_prod, saudavel_prod, sha_prod) -> dict:
    anterior = sha_prod()
    if not _ok(sobe_qa, saudavel_qa, sha):
        status = "reprovado_qa"
    elif _ok(sobe_prod, saudavel_prod, sha):
        status = "promovido"
    else:
        status = "revertido" if _ok(sobe_prod, saudavel_prod, anterior) else "prod_caida"
    return {"status": status, "sha": sha, "anterior": anterior}
