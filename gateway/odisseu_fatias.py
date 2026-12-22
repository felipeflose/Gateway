"""Porta única dos cards (Felipe, 22/12/2026): o agente faz o pedido e o Odisseu cria todos os cards necessários.

- Porta: card incompleto ou acima do teto nasce sem label de execução. Ele é o pedido, já guardado no Jira.
- Fatias: o Odisseu reescreve o pedido como 1ª fatia e cria um card por fatia restante, uma depois da outra.
- Volta: card que a esteira reprovou retorna ao Odisseu com o motivo da falha.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path

from sdlc import sdlc_teto, sdlc_trecho

from . import db, sdlc

log = logging.getLogger("gateway.odisseu")

MAX_FATIAS = 5                 # contando a primeira, que fica no card original
LINHAS_GRANDE = 300            # acima disso a esteira não mostra o arquivo ao coder (sdlc_laco._prompt_coder)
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


def _grande(pasta: Path, arquivo: str) -> str:
    """Texto do arquivo, se ele existe e é grande demais para a esteira mostrar ao coder."""
    alvo = pasta / arquivo
    if not alvo.is_file():
        return ""
    txt = alvo.read_text(encoding="utf-8", errors="ignore")
    return txt if txt.count("\n") > LINHAS_GRANDE else ""


def falta_trecho(pasta: Path, arquivos: list[str], descricao: str) -> str:
    """Card que muda arquivo grande precisa trazer o trecho atual exato: o coder não vê o arquivo."""
    antigos = re.findall(r"<<<<[^\n]*\n(.*?)\n\s*====", descricao or "", flags=re.S)
    for a in arquivos:
        txt = "" if sdlc_teto.eh_teste(a) else _grande(pasta, a)
        if txt and not any(sdlc_trecho.achar(txt, t) for t in antigos):
            return (f"`{a}` tem mais de {LINHAS_GRANDE} linhas e o card não traz o trecho atual exato "
                    "(<<<< trecho atual ==== trecho novo >>>>): ponha a lógica num arquivo novo e pequeno ou copie o trecho")
    return ""


def trechos(pasta: Path, arquivos: list[str], texto: str, linhas: int = 12, maximo: int = 3) -> str:
    """Pedaços reais dos arquivos grandes do card, perto do que o pedido cita, para o Odisseu copiar exato."""
    palavras = {w.lower() for w in re.findall(r"[a-zA-Z_][a-zA-Z0-9_]{4,}", texto)}
    saida = []
    for a in arquivos:
        ls = [] if sdlc_teto.eh_teste(a) else _grande(pasta, a).splitlines()
        notas = [(sum(w in " ".join(ls[i:i + linhas]).lower() for w in palavras), i) for i in range(0, len(ls), linhas)]
        for nota, i in sorted(notas, key=lambda n: (-n[0], n[1]))[:maximo]:
            if nota:
                saida.append(f"--- {a}, linhas {i + 1}-{i + linhas} ---\n" + "\n".join(x[:160] for x in ls[i:i + linhas]))
    return "\n".join(saida)[:3000]


def restantes(desc_original: str, desc_nova: str) -> list[dict]:
    """Uma fatia por arquivo principal do pedido que a 1ª fatia deixou de fora.

    Quem conta é o código: em 22/12/2026 o qwen2.5-coder:14b, perguntado, picotou etapas ou juntou regras diferentes.
    """
    cobertos = set(_principais(desc_nova))
    return [{"titulo": f"Parte que mexe em {a}", "arquivo": a,
             "pedido": f"Fazer só a parte do pedido original que mexe em `{a}`."}
            for a in dict.fromkeys(_principais(desc_original)) if a not in cobertos]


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
    motivo = " ".join(str(ex.get("motivo") or "sem motivo gravado").split())
    dica = ""
    if "diff vazio" in motivo or "já passa antes do código" in motivo or "passa sem o seu código" in motivo:
        dica = " O Aceite já passava sem mudança: use um teste que falhe antes e passe depois."
    elif "trecho não encontrado" in motivo or "arquivo grande" in motivo:
        dica = " O arquivo é grande e o coder não o vê: ponha a lógica num arquivo novo e pequeno."
    elif "skipped" in motivo or "no tests ran" in motivo:
        dica = " Nenhum teste rodou: aponte um teste que existe ou liste o arquivo de teste novo em `Arquivos:`."
    if len(motivo) > 500:
        motivo = motivo[:200] + " (...) " + motivo[-300:]      # a causa vem no começo; o erro do teste, no fim
    return f"a esteira tentou e reprovou: {motivo}.{dica}"
