"""Nível do ⛵ Caronte: 9 dimensões medidas das moedas no Tártaro e do código, mais a padrão (10×10)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .. import caronte
from .base import AgenteColetor, comum_agente, fechar_resultado_agente
from .infra import _n2_label
from .nucleo import _add_padrao_agente, _dim

DIMS_CARONTE = _dim([
    ("CA01", "🛶", "A barca ligada"), ("CA02", "🪙", "Moeda 1: quem pediu (24h)"),
    ("CA03", "🪙", "Moeda 2: o que pediu (24h)"), ("CA04", "📜", "Explicação completa (24h)"),
    ("CA05", "🗓️", "Explicação completa (7 dias)"), ("CA06", "🏚️", "Almas na margem"),
    ("CA07", "🚚", "Cobrança por origem (24h)"), ("CA08", "🧭", "Encaminhamento por app e responsável"),
    ("CA09", "🔎", "Causa conhecida (7 dias)"), ("CA10", "📊", "Governança Caronte"),
])
_DEGRAUS = (10, 25, 50, 60, 70, 80, 90, 95, 99, 100)
_ORIGENS = ("ai_queue", "panteao", "http", "catalog", "core", "nvidia", "hercules", "resultado", "atlas", "webhook")
_PACOTE = Path(__file__).resolve().parents[1]


def _texto(nome: str) -> str:
    arq = _PACOTE / nome
    return arq.read_text(encoding="utf-8", errors="ignore") if arq.is_file() else ""


def _degraus(pct: float) -> list[tuple[str, bool]]:
    return [(f"{d}% ou mais", pct >= d) for d in _DEGRAUS]


def _verificacoes(s: dict) -> dict[str, list[tuple[str, bool]]]:
    dia, semana = s["dia"], s["semana"]
    tartaro, banco, principal = _texto("tartaro.py"), _texto("db.py"), _texto("main.py")
    proprio, forja = _texto("caronte.py"), _texto("forja_nvidia.py")
    identidade = next((ln for ln in tartaro.splitlines() if "fp_base =" in ln), "")   # dentro de _identidade
    return {
        "CA01": [("todo registro passa por ele", "caronte.cobrar(" in tartaro),
                 ("colunas no esquema", "solicitante TEXT" in banco and "explicacao TEXT" in banco),
                 ("banco antigo ganha as colunas", "ADD COLUMN IF NOT EXISTS {col}" in banco),
                 ("ronda ligada", "caronte.start_worker()" in principal),
                 ("cobra de novo quem está na margem", "def atravessar_margem" in proprio),
                 ("falha dele não perde o erro", "except Exception" in proprio),
                 ("HTTP diz quem pediu", 'app=(quem or {}).get("name")' in principal),
                 ("NVIDIA paga na fonte", "solicitante=quem" in forja),
                 ("quem chama pode pagar direto", "solicitante: str | None" in tartaro),
                 ("não muda a identidade do erro", bool(identidade) and "solicitante" not in identidade)],
        "CA02": _degraus(dia["quem_pct"]),
        "CA03": _degraus(dia["oque_pct"]),
        "CA04": _degraus(dia["pagas_pct"]),
        "CA05": _degraus(semana["pagas_pct"]),
        "CA06": [(f"até {n} abertos na margem", s["margem"] <= n) for n in (1000, 500, 200, 100, 50, 20, 10)]
                + [("até metade dos abertos", s["margem_pct"] <= 50), ("até 10% dos abertos", s["margem_pct"] <= 10),
                   ("ninguém há mais de um dia", s["margem_mais_antiga_s"] < caronte.JANELA_S)],
        "CA07": [(f"{o} paga 95%", dia["por_origem"].get(o, 100.0) >= 95) for o in _ORIGENS],
        "CA08": [(f"{a} paga 95%", dia["por_app"].get(a, 100.0) >= 95) for a in caronte.AGENTE_DA_APP]
                + [(f"até {n} abertos sem responsável", s["sem_responsavel"] <= n) for n in (50, 20, 5, 0)],
        "CA09": _degraus(semana["causa_pct"]),
    }


def avaliar_caronte(ctx: dict[str, Any], *, persistir: bool = True) -> dict[str, Any]:
    c = AgenteColetor("caronte")
    ca = comum_agente(ctx, "caronte")
    saude = caronte.coletar_saude()
    ca["slos_lista"] = caronte.slos_agente(saude)["slos"]
    nomes = {d["id"]: d["nome"] for d in DIMS_CARONTE}
    for dim, itens in _verificacoes(saude).items():
        for i, (nome, ok) in enumerate(itens, 1):
            c.add(dim, f"{dim.lower()}_{i:02d}", f"{nomes[dim]}: {nome}", "sim" if ok else "não", "sim", bool(ok),
                  f"Verifica: {nomes[dim]} — {nome}.", "Erro sem quem e sem o quê não tem a quem cobrar o conserto.",
                  f"Garantir: {nome}.")
    _add_padrao_agente(c, "CA10", "caronte", "⛵ Caronte", ctx, ca, _n2_label("caronte"))
    return fechar_resultado_agente("caronte", DIMS_CARONTE, c.itens, ctx, persistir=persistir)
