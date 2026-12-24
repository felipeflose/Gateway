"""Ariadne (N1) e Angelia (N2), primeira versão: o fio dos pedidos feitos ao Jano, para ver na aba dele.

Só lê a fila e o histórico. Ainda não chama o agy nem o claude-code (KAN-3305)."""
import json

from . import jano

N1 = {"nome": "Ariadne", "icone": "🧵", "nivel": "N1", "llm": "agy", "ativo": False}
N2 = {"nome": "Angelia", "icone": "📯", "nivel": "N2", "llm": "claude-code", "ativo": False}


def _quem(ramo: str) -> str:
    return ramo.split(":")[-1].split("/")[0]


def _linha(d: dict, estado: str) -> dict:
    ramo = d.get("ramo", "")
    return {"quem": _quem(ramo), "para": "jano", "ramo": ramo, "estado": estado, "quando": d.get("quando", 0),
            "motivo": str(d.get("motivo", ""))[:200]}


def _ler(texto: str) -> dict | None:
    try:
        d = json.loads(texto)
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def quadro(limite: int = 15) -> dict:
    pasta = jano._pasta()
    fila = []
    for arq in (pasta / "fila").glob("*.json"):
        try:
            d = _ler(arq.read_text(encoding="utf-8"))
        except FileNotFoundError:
            continue        # o Jano tirou da fila entre a listagem e a leitura
        if d:
            fila.append(_linha(d, "na fila"))
    hist = pasta / "historico.jsonl"
    feitos = [_linha(d, d.get("status", "")) for d in map(_ler, hist.read_text(encoding="utf-8").splitlines()) if d] \
        if hist.exists() else []
    pedidos = sorted(fila, key=lambda p: p["quando"]) + feitos[::-1][:limite]
    return {"agentes": [N1, N2], "pedidos": pedidos}


def resumo() -> dict:
    """O que o desenho precisa: quantos esperam e como acabou a última entrega."""
    pedidos = quadro()["pedidos"]
    fim = next((p for p in pedidos if p["estado"] != "na fila"), None)
    return {"fila": sum(p["estado"] == "na fila" for p in pedidos),
            "ultima": {"estado": fim["estado"], "quando": fim["quando"]} if fim else None}
