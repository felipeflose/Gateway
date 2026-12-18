"""Arsenal do Olimpo — Classificação mitológica e técnica das LLMs locais como Armas (baseada em parâmetros e função).

Na mitologia do Gateway, os Guardiões e Semideuses não "chamam modelos": eles empunham Armas forjadas
em parâmetros (0.5B a 14B+) conforme o peso da batalha e o fôlego do Mac Mini de 16 GB.
O Prometeu calibra continuamente qual arma fica titular e qual é banida para o 🌋 Tártaro.
"""
from __future__ import annotations

import re
from typing import Any

_PARAM_RE = re.compile(r"[:\-_](\d+(?:\.\d+)?)([bm])\b", re.I)

# Identidade ÚNICA por modelo: nenhum par de modelos distintos divide o mesmo nome de arma!
ARMAS_UNICAS: dict[str, tuple[str, str]] = {
    # arma da nuvem (NVIDIA, 18/12/2026): o fogo que Prometeu trouxe do Olimpo para quem os modelos locais deixam na mão
    "nvidia/moonshotai/kimi-k3.1-pro": ("🔥", "Fogo Roubado do Olimpo"),
    "phi4:14b": ("🔨", "Martelo de Hefesto"),
    "qwen2.5-coder:14b": ("🪓", "Machado de Cronos"),
    "qwen2.5-coder:7b": ("⚔️", "Espada de Aço Celeste"),
    "qwen2.5-coder:3b": ("🏹", "Arco de Bronze"),
    "qwen2.5-coder:1.5b": ("🗡️", "Adaga de Hermes"),
    "qwen2.5-coder:0.5b": ("⚡", "Centelha de Apolo"),
    "qwen2.5:14b": ("🏛️", "Clava de Héracles"),
    "qwen2.5:7b": ("🗡️", "Lâmina de Prata"),
    "qwen2.5:3b": ("🏹", "Arco de Ítaca"),
    "qwen2.5:1.5b": ("🗡️", "Estilete de Calíope"),
    "qwen2.5:0.5b": ("✨", "Faísca do Olimpo"),
    "qwen2.5vl:7b": ("🔮", "Escudo-Espelho de Perseu"),
    "qwen3:14b": ("⚡", "Raio Forjado de Zeus"),
    "qwen3:8b": ("⚔️", "Lâmina do Olimpo"),
    "qwen3:4b": ("🏹", "Flecha de Ártemis"),
    "qwen3:1.7b": ("🗡️", "Adaga de Éos"),
    "yi-coder:9b": ("🔱", "Tridente de Têmis"),
    "yi-coder:1.5b": ("🪡", "Agulha de Têmis"),
    "gemma2:9b": ("🛡️", "Lança de Atena"),
    "gemma3:12b": ("🛡️", "Égide de Prata"),
    "gemma3:4b": ("🪶", "Dardo de Íris"),
    "opencoder:8b": ("⚡", "Alabarda de Apolo"),
    "llama3.1:8b": ("🗡️", "Gládio de Ares"),
    "dolphincoder:7b": ("🌊", "Arpão de Poseidon"),
    "codegemma:7b": ("💎", "Sabre de Cristal"),
    "codeqwen:7b": ("🔥", "Espada de Prometeu"),
    "deepseek-coder:1.3b": ("🪡", "Agulha de Atena"),
    "deepseek-coder-v2:16b": ("⛏️", "Picareta do Tártaro"),
    "deepseek-r1:8b": ("🔮", "Oráculo de Delfos"),
    "deepseek-r1:1.5b": ("🕯️", "Lanterna de Diógenes"),
    "mistral:7b": ("🌪️", "Cimitarra de Zéfiro"),
    "granite-code:8b": ("🪨", "Maça de Atlas"),
    "magicoder:7b": ("✨", "Cajado de Circe"),
    "phi3:3.8b": ("🗡️", "Punhal de Órion"),
    "starcoder2:3b": ("⭐", "Funda de Estrela"),
    "smollm2:135m": ("⚡", "Micro-Fagulha"),
    "nomic-embed-text:latest": ("🧭", "Bússola Rúnica"),
    "whisper-large-v3-turbo": ("🐚", "Trombeta de Eco"),
}


def _rotulo_curto_modelo(modelo: str) -> str:
    """Formata um sufixo curto legível a partir do nome do modelo para garantir unicidade absoluta."""
    limpo = re.sub(r":latest$", "", (modelo or "").strip(), flags=re.I)
    return limpo.replace(":", " ").replace("-", " ").title()

CLASSES_ARMAS: dict[str, dict[str, Any]] = {
    "bussola_runica": {
        "classe": "bussola_runica",
        "nome": "Bússola Rúnica",
        "icone": "🧭",
        "faixa": "Embeddings (~0.3 GB)",
        "ram_tipica_gb": 0.3,
        "velocidade": "instantânea (<1s)",
        "papel_tatico": "Vetorização semântica, busca em documentos e conexão de metadados.",
        "lore": "Não golpeia em combate, mas revela trilhas invisíveis entre notas, tabelas e memórias.",
        "visual_animacao": "Bússola de cristal azul traçando linhas luminosas entre arquivos e tabelas.",
    },
    "trombeta_eco": {
        "classe": "trombeta_eco",
        "nome": "Trombeta de Eco",
        "icone": "🐚",
        "faixa": "Áudio / Whisper (~1.5 GB)",
        "ram_tipica_gb": 1.5,
        "velocidade": "rápida (4–15s)",
        "papel_tatico": "Transcrição fiel de voz e áudio de vídeos para texto estruturado.",
        "lore": "Converte o som dos mortais em pergaminhos legíveis em poucos segundos.",
        "visual_animacao": "Concha dourada transformando ondas sonoras em linhas de texto brilhante.",
    },
    "lanca_espelho": {
        "classe": "lanca_espelho",
        "nome": "Lança-Espelho de Visão",
        "icone": "🔮",
        "faixa": "Visão Multimodal 3B–7B (~3–6 GB)",
        "ram_tipica_gb": 5.6,
        "velocidade": "moderada (30–120s)",
        "papel_tatico": "Leitura visual de frames, prints e imagens (requer num_ctx contido nos 16 GB).",
        "lore": "Lembra o escudo espelhado de Perseu: enxerga detalhes ocultos nas imagens sem cegar quem empunha.",
        "visual_animacao": "Lança prismática projetando feixes violeta que escaneiam quadros de vídeo.",
    },
    "adaga_relampago": {
        "classe": "adaga_relampago",
        "nome": "Adaga Relâmpago",
        "icone": "🗡️",
        "faixa": "≤ 0.5B (~0.4 GB)",
        "ram_tipica_gb": 0.4,
        "velocidade": "instantânea (<2s)",
        "papel_tatico": "Triagem em altíssimo volume, classificação simples e tags rápidas.",
        "lore": "Lâmina curtíssima de golpe fulminante; ótima em enxames, mas curta demais para duelos arquiteturais.",
        "visual_animacao": "Faísca prateada cortando dezenas de cartões em fração de segundo.",
    },
    "arco_bronze": {
        "classe": "arco_bronze",
        "nome": "Arco Curto de Bronze",
        "icone": "🏹",
        "faixa": "1B – 3B (~1.5–2.2 GB)",
        "ram_tipica_gb": 1.8,
        "velocidade": "muito rápida (10–35s)",
        "papel_tatico": "Edições cirúrgicas nível 1, respostas ágeis e reserva tática sob pressão de RAM.",
        "lore": "Leve, certeiro e incansável; dispara sem nunca cansar a memória de 16 GB.",
        "visual_animacao": "Arco de bronze disparando flechas precisas com trilha dourada curta.",
    },
    "espada_celeste": {
        "classe": "espada_celeste",
        "nome": "Espada de Aço Celeste",
        "icone": "⚔️",
        "faixa": "7B – 9B (~4.4–5.8 GB)",
        "ram_tipica_gb": 4.5,
        "velocidade": "equilibrada (25–75s)",
        "papel_tatico": "Arma Titular do Mac de 16 GB: código confiável, JSON estrito e diagnóstico sem swap.",
        "lore": "Forjada por Hefesto na medida exata do herói: equilíbrio perfeito entre poder de corte e agilidade.",
        "visual_animacao": "Espada azul-prateada emanando aura estável enquanto esculpe blocos de código.",
    },
    "martelo_tita": {
        "classe": "martelo_tita",
        "nome": "Martelo Colossal de Titã",
        "icone": "🔨",
        "faixa": "14B (~8.4–9.2 GB)",
        "ram_tipica_gb": 8.5,
        "velocidade": "pesada (90–300s)",
        "papel_tatico": "Raciocínio profundo nível 3 e síntese complexa — exige arena livre (baixo swap) para não dar timeout.",
        "lore": "Capaz de partir montanhas, mas pesado demais para empunhar em meio ao caos: sem fôlego livre, exaure o portador.",
        "visual_animacao": "Martelo maciço de bronze incandescente que faz a tela tremer a cada golpe.",
    },
    "catapulta_tartaro": {
        "classe": "catapulta_tartaro",
        "nome": "Catapulta Proibida do Tártaro",
        "icone": "🌋",
        "faixa": "≥ 30B (>18 GB)",
        "ram_tipica_gb": 20.0,
        "velocidade": "inviável nos 16 GB",
        "papel_tatico": "Barrada nos portões do Gateway (`DISALLOWED_HEAVY_MODELS`) para proteger o Mac Mini.",
        "lore": "Máquina de guerra grande demais para atravessar os portões de Cérbero.",
        "visual_animacao": "Silhueta colossal acorrentada atrás dos portões fechados do Submundo.",
    },
    "raio_olimpo_n2": {
        "classe": "raio_olimpo_n2",
        "nome": "Raio do Olimpo (N2)",
        "icone": "⚡",
        "faixa": "Intervenção Divina N2 (Nuvem / Diário 08:00)",
        "ram_tipica_gb": 0.0,
        "velocidade": "rotina diária ou sob demanda",
        "papel_tatico": "Mudanças arquiteturais, correções estruturais e decisões quando armas locais não bastam.",
        "lore": "Invocado apenas quando nenhuma arma mortal da forja conseguiu vencer a batalha.",
        "visual_animacao": "Relâmpago dourado descendo dos céus diretamente sobre a fila de delegações.",
    },
}


def estimar_parametros_b(modelo: str) -> float | None:
    """Extrai o tamanho aproximado em bilhões de parâmetros do nome do modelo (ex.: `7b` -> 7.0, `135m` -> 0.135)."""
    m = _PARAM_RE.search(modelo or "")
    if not m:
        return None
    val = float(m.group(1))
    return round(val / 1000.0, 3) if m.group(2).lower() == "m" else val


def descrever_arma(modelo: str | None) -> dict[str, Any]:
    """Traduz um nome de modelo Ollama/LLM para sua ficha completa de Arma Mitológica."""
    nome_m = str(modelo or "").strip()
    low = nome_m.lower()
    if not low or low == "n2":
        return {"modelo": nome_m or "N2", "parametros_b": None, **CLASSES_ARMAS["raio_olimpo_n2"]}

    if "embed" in low:
        base = CLASSES_ARMAS["bussola_runica"]
    elif "whisper" in low:
        base = CLASSES_ARMAS["trombeta_eco"]
    elif "vl" in low or "vision" in low or "llava" in low:
        base = CLASSES_ARMAS["lanca_espelho"]
    else:
        params = estimar_parametros_b(nome_m)
        if params is None:
            base = CLASSES_ARMAS["espada_celeste"]
        elif params <= 0.6:
            base = CLASSES_ARMAS["adaga_relampago"]
        elif params <= 3.5:
            base = CLASSES_ARMAS["arco_bronze"]
        elif params <= 10.0:
            base = CLASSES_ARMAS["espada_celeste"]
        elif params <= 20.0:
            base = CLASSES_ARMAS["martelo_tita"]
        else:
            base = CLASSES_ARMAS["catapulta_tartaro"]

    params_b = estimar_parametros_b(nome_m)
    # Nome ÚNICO por modelo: consulta tabela de armas lendárias ou gera nome único com sufixo do modelo
    unica = ARMAS_UNICAS.get(low) or ARMAS_UNICAS.get(f"{low}:latest")
    if unica:
        icone_u, nome_u = unica
    else:
        icone_u = base["icone"]
        nome_u = f"{base['nome']} · {_rotulo_curto_modelo(nome_m)}"

    return {
        **base,
        "modelo": nome_m,
        "parametros_b": params_b,
        "classe_nome": base["nome"],
        "icone": icone_u,
        "nome": nome_u,
    }


def inventario_arsenal(
    instalados: list[str] | None = None,
    titular: str | None = None,
    quarentena: list[str] | None = None,
    *,
    tartaro: list[str] | None = None,
) -> dict[str, Any]:
    """Lista todas as armas (modelos) atualmente forjadas no Mac com status de titular/Tártaro."""
    if instalados is None:
        try:
            from . import atlas
            instalados = atlas._modelos_instalados_fila()
        except Exception:
            instalados = []
    banidos = tartaro if tartaro is not None else quarentena
    if titular is None:
        try:
            from . import prometeu
            esc = prometeu.db.kv_get(prometeu.KV_ESCOLHA) or {}
            titular = esc.get("modelo_guardioes")
            if banidos is None:
                banidos = list(esc.get("tartaro") or esc.get("quarentena") or [])
        except Exception:
            banidos = banidos or []
    qset = set(banidos or [])
    armas = []
    for m in instalados:
        ficha = descrever_arma(m)
        ficha["eh_titular"] = (m == titular)
        ficha["no_tartaro"] = (m in qset)
        ficha["em_quarentena"] = (m in qset)
        armas.append(ficha)
    return {
        "titular": descrever_arma(titular) if titular else None,
        "armas_instaladas": armas,
        "classes": list(CLASSES_ARMAS.values()),
    }
