"""Portão da reescrita: o Odisseu não pode trocar o arquivo principal do pedido por outro qualquer (KAN-3071)."""
from __future__ import annotations

import re
from pathlib import Path

from sdlc import sdlc_teto

from . import sdlc


def _principais(descricao: str) -> list[str]:
    return [a for a in sdlc.dividir_arquivos(sdlc._campo(descricao or "", "Arquivos")) if not sdlc_teto.eh_teste(a)]


def _eh_apelido(alvo: Path) -> bool:
    """gateway/sdlc*.py só repassa para o repo sdlc: quem pede para mexer nele quer o arquivo de lá."""
    return alvo.name.startswith("sdlc") and "sys.modules[__name__]" in alvo.read_text(encoding="utf-8", errors="ignore")


def troca_indevida(pasta: Path, desc_original: str, desc_nova: str) -> str:
    """Vazio se a reescrita respeita o pedido; senão, o motivo. Arquivo novo pode entrar."""
    pedidos = _principais(desc_original)
    validos = [a for a in pedidos if (pasta / a).is_file() and not _eh_apelido(pasta / a)]
    if not validos or len(validos) < len(pedidos):
        return ""          # o pedido não diz (ou diz errado) onde mexer: não há com o que comparar
    for a in _principais(desc_nova):
        if a not in pedidos and (pasta / a).is_file():
            return (f"a reescrita trocou o arquivo do pedido ({', '.join(validos)}) por `{a}`: "
                    "mantenha o arquivo do pedido ou crie um arquivo novo e pequeno")
    return ""


_ESTADO = r"(?:persist\w+|estado|contador\w*|hist[óo]rico)"
_JSON = r"(?:arquivos? json|json por \w+|[\w/<>{}-]+\.json\b)"
_ESTADO_JSON_RE = re.compile(rf"{_ESTADO}[^.;\n]{{0,80}}{_JSON}|{_JSON}[^.;\n]{{0,40}}{_ESTADO}"
                             r"|\brecarreg\w+ o json|\bjson corrompido|\bcaminho_estado\b", re.I)   # sobras de remendo
_NEGADO_RE = re.compile(r"\b(?:não|nunca|sem|nada de|em vez de)\b", re.I)


def estado_em_json(descricao: str) -> str:
    """Vazio se o card não guarda estado em arquivo JSON; senão, o motivo (KAN-3069). O NÃO FAÇA fica de fora."""
    texto = re.split(r"\n\W*NÃO FAÇA\b", descricao or "", maxsplit=1)[0]
    for frase in re.split(r"[;\n]|\.\s", texto):
        if _ESTADO_JSON_RE.search(frase) and not _NEGADO_RE.search(frase):
            return ("o card guarda estado em arquivo JSON: estado fica no PostgreSQL, pelo módulo de banco da app "
                    "(Gateway: `from gateway import db`, com `db.kv_get(chave, padrao)` e `db.kv_set(chave, valor)`). "
                    "Tire o arquivo JSON e o caminho dele da ASSINATURA, dos CASOS-LIMITE e dos PASSOS")
    return ""


def mudar_para_sdlc(pasta: Path, descricao: str, labels: list[str]) -> tuple[str, list[str]] | None:
    """Card do Gateway que mira só apelido da esteira: devolve a descrição com o arquivo real e as labels a tirar."""
    principais = _principais(descricao)
    apelidos = [a for a in principais if (pasta / a).is_file() and _eh_apelido(pasta / a)]
    if not apelidos or len(apelidos) < len(principais):
        return None
    for a in apelidos:
        descricao = descricao.replace(a, f"sdlc/{Path(a).name}")
    return descricao, [lb for lb in labels if str(lb).lower() in ("gateway", "sdlc/gateway/pronto-para-ia")]
