"""Porta única dos cards (Felipe, 22/12/2026): o agente faz o pedido e o Odisseu cria todos os cards necessários.

- Porta: card incompleto ou acima do teto nasce sem label de execução. Ele é o pedido, já guardado no Jira.
- Fatias: o Odisseu reescreve o pedido como 1ª fatia e cria um card por fatia restante, uma depois da outra.
- Volta: card que a esteira reprovou retorna ao Odisseu com o motivo da falha.
"""
from __future__ import annotations

import logging
import re

from sdlc import sdlc_teto

from . import db, sdlc

log = logging.getLogger("gateway.odisseu")

MAX_FATIAS = 5                 # contando a primeira, que fica no card original
LABEL_FATIA = "fatia"          # card nascido de um fatiamento: não é fatiado de novo
LABEL_FATIADO = "fatiado"      # card original: as fatias já foram criadas
_DEPENDE_RE = re.compile(r"Depende de:\s*([A-Z]+-\d+)")


def labels_na_porta(app: str, titulo: str, descricao: str, labels: list[str]) -> list[str]:
    """Tira a label de execução do card que ainda não está pronto: quem a devolve é o Odisseu."""
    from . import odisseu
    if not sdlc.tem_label_execucao(labels):
        return labels
    try:
        aud = odisseu.auditar_card({"key": "NOVO", "fields": {
            "summary": titulo, "labels": sorted({*labels, app}), "description": descricao}})
    except Exception as e:  # noqa: BLE001  (a entrada da esteira ainda confere o card)
        log.warning("porta do Odisseu não conseguiu auditar '%s': %s", titulo[:80], e)
        return labels
    if aud["pronto"]:
        return labels
    return [lb for lb in labels if not sdlc.tem_label_execucao([lb])]


def pode_fatiar(labels: list[str]) -> bool:
    return not {LABEL_FATIA, LABEL_FATIADO} & {str(lb).lower() for lb in labels or []}


def _principais(descricao: str) -> list[str]:
    return [a for a in sdlc.dividir_arquivos(sdlc._campo(descricao, "Arquivos")) if not sdlc_teto.eh_teste(a)]


def restantes(desc_original: str, desc_nova: str, do_modelo) -> list[dict]:
    """Fatias que faltam: as que o modelo listou mais os arquivos do pedido que ele esqueceu."""
    fatias = []
    for f in do_modelo if isinstance(do_modelo, list) else []:
        if not isinstance(f, dict):
            continue
        titulo, pedido = str(f.get("titulo") or "").strip(), str(f.get("pedido") or "").strip()
        if titulo and pedido and titulo not in [x["titulo"] for x in fatias]:
            fatias.append({"titulo": titulo[:200], "pedido": pedido[:1500], "arquivo": str(f.get("arquivo") or "").strip()})
    cobertos = {*_principais(desc_nova), *(f["arquivo"] for f in fatias)}
    for a in _principais(desc_original):
        if a not in cobertos:
            fatias.append({"titulo": f"Parte que mexe em {a}", "arquivo": a,
                           "pedido": f"Fazer só a parte do pedido original que mexe em `{a}`."})
    return fatias


def criar(jira, *, key: str, app: str, epico: str, titulo: str, desc_original: str, fatias: list[dict]) -> list[str]:
    """Cria um card por fatia, cada um esperando o anterior. O que não virou card fica escrito no card original."""
    criados: list[str] = []
    sobra = fatias[MAX_FATIAS - 1:]
    anterior = key
    for i, f in enumerate(fatias[:MAX_FATIAS - 1]):
        desc = (f"Pedido: {f['pedido']}\n"
                + (f"Arquivo sugerido: {f['arquivo']}\n" if f["arquivo"] else "")
                + f"Depende de: {anterior}\nFatia de: {key} — {titulo}\n\n"
                f"CONTEXTO (pedido original inteiro; faça só esta fatia):\n{desc_original[:1500]}")
        try:
            anterior = jira.criar(epico, f"[{app}] {f['titulo']}", desc, [app, "sdlc", LABEL_FATIA])
        except Exception as e:  # noqa: BLE001
            log.warning("Odisseu não criou a fatia %s de %s: %s", i + 2, key, e)
            sobra = fatias[i:]
            break
        criados.append(anterior)
    texto = f"🧭 [Odisseu] Pedido fatiado. Este card é a 1ª fatia; as outras: {', '.join(criados) or 'nenhuma criada'}."
    if sobra:
        texto += "\n⚠️ Ficou sem card (criar à mão):\n" + "\n".join(f"- {f['titulo']}: {f['pedido']}" for f in sobra)
    jira.comentar(key, texto)
    return criados


def espera_outra(issue: dict, abertos: set[str]) -> bool:
    """Fatia só anda depois que a anterior fecha."""
    fields = issue.get("fields") or {}
    if LABEL_FATIA not in (fields.get("labels") or []):
        return False
    m = _DEPENDE_RE.search(sdlc.adf_to_text(fields.get("description")) or "")
    return bool(m and m.group(1) in abertos)


def falhas_da_esteira() -> dict[str, dict]:
    """Última execução reprovada de cada card (falha de infraestrutura não conta: ela tenta sozinha)."""
    return {e["key"]: e for e in db.kv_get("sdlc_execucoes") or [] if str(e.get("status") or "").startswith("falhou")}


def motivo_da_falha(ex: dict) -> str:
    motivo = " ".join(str(ex.get("motivo") or "sem motivo gravado").split())[-500:]
    dica = ""
    if "diff vazio" in motivo:
        dica = " O Aceite já passava sem mudança: use um teste que falhe antes e passe depois."
    elif "skipped" in motivo or "no tests ran" in motivo:
        dica = " Nenhum teste rodou: aponte um teste que existe ou liste o arquivo de teste novo em `Arquivos:`."
    return f"a esteira tentou e reprovou: {motivo}.{dica}"
