"""Odisseu — Guardião da entrada do Jira: audita, corrige e padroniza cards para a esteira SDLC.

Fluxo:
  1. Lê cards `sdlc` / `pronto-para-ia` em `A fazer` no Jira.
  2. Audita o contrato mínimo da esteira (app, Spec, Arquivos reais no repo, Aceite seguro, clareza SDD).
  3. Se o card já está pronto -> marca como `aprovado` (sem gastar IA).
  4. Se está incompleto ou mal escrito -> coleta contexto real dos arquivos do repositório e pede à LLM local
     (pela fila oficial de IA do Gateway, categoria `odisseu`, prioridade 2) para reescrever no molde SDD.
  5. Valida a saída da LLM no mesmo portão determinístico:
     - Se passar: atualiza o card no Jira (descrição + labels faltantes) e marca como `ajustado`.
     - Se não passar ou se a LLM indicar ambiguidade: delega automaticamente ao agente N2 (`origem='odisseu'`).
"""
from __future__ import annotations

import inspect
import json
import logging
import os
import re
import shlex
import threading
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path

from sdlc import sdlc_teto

from . import ai_queue, arena_prometeu, atlas, audit, claude_fila, config, db, iris, odisseu_busca, odisseu_fatias, odisseu_portao, registry, sdlc, sdlc_agente, tartaro, zeus

log = logging.getLogger("gateway.odisseu")

CATEGORIA = "odisseu"
PRIORIDADE = int(os.environ.get("ODISSEU_PRIORIDADE", "2"))  # P2: alta, sem atropelar P0 (Atlas/Copa) nem P1 (Vídeos)
PRIORIDADE_IRIS = 1  # cards da Íris (`iris/prioridade-total`) furam fila na P1
MODELO_CLAUDE = claude_fila.N2     # sem modelo próprio: o local quem escolhe é o Prometeu (Felipe, 30/12/2026)
INTERVALO_PADRAO = int(os.environ.get("ODISSEU_INTERVALO", "60"))
ESPERA_FILA_S = int(os.environ.get("ODISSEU_ESPERA_FILA_S", "5400"))   # espera a vez na fila antes de adiar o card
MAX_RODADA_S = int(os.environ.get("ODISSEU_MAX_RODADA_S", "1800"))     # passou disso, a rodada fecha e relê o Jira
MAX_DESCRICAO = 3500     # letras do pedido que vão no prompt: em 1800 as regras do fim (NÃO FAÇA) sumiam do card
LABEL_PARADO = "fora-da-fila"      # prefixo: card que o Felipe tirou da fila (docs/ESTEIRA_SDLC.md do repo sdlc)
MAX_POR_RODADA = int(os.environ.get("ODISSEU_MAX_POR_RODADA", "15"))
MAX_TENTATIVAS_REPROCESSAR = int(os.environ.get("ODISSEU_MAX_TENTATIVAS_REPROCESSAR", "3"))
_MODELOS_FRACOS_LEGADO = {
    "qwen2.5-coder:7b",
    "llama3:8b",
    "qwen2.5-coder:1.5b",
    "gemma4:e4b",
    "qwen3.5:4b",
    "qwen2.5:3b",
}
_cache_arsenal: tuple[float, dict] | None = None
# Começa no primeiro card aberto (KAN-1 em diante) e percorre TODOS os cards abertos (sem limite de 50!)
JQL_ENTRADA = 'project = KAN AND statusCategory != Done AND issuetype != Epic ORDER BY created ASC'
JQL_IRIS = iris.JQL_IRIS
JQL_IRIS_EPICOS = iris.JQL_IRIS_EPICOS

KV_ESTADO = "odisseu_estado"
KV_PASSOS = "odisseu_passos"
KV_PAUSADO = "odisseu_pausado"

COMANDO_PERIGOSO_RE = re.compile(
    r"(rm\s+-rf|rm\s+-fr|git\s+push|git\s+reset\s+--hard|sudo\b|mkfs\b|dd\s+if=|curl\b.*\|\s*(?:ba)?sh)",
    re.I,
)
IGNORAR_DIRS = {
    ".git", ".venv", "venv", "venv312", "node_modules", "__pycache__",
    ".pytest_cache", "dist", "build", "data", "logs",
}

_lock = threading.Lock()
_worker: threading.Thread | None = None


def ativo() -> bool:
    return os.environ.get("GATEWAY_ODISSEU", "1") != "0"


def pausado() -> bool:
    return bool(db.kv_get(KV_PAUSADO, False))


def set_pausado(valor: bool) -> dict:
    db.kv_set(KV_PAUSADO, bool(valor))
    _marcar_passo("pausado" if valor else "retomado", detalhe="Pausado manualmente" if valor else "Retomado manualmente")
    audit.record("odisseu", "pausado" if valor else "retomado", status="ok")
    return {"ok": True, "pausado": bool(valor)}


def _app_valida_fk(app: str | None) -> str | None:
    if not app:
        return None
    row = db.one("SELECT name FROM apps WHERE name=?", (app,))
    return row["name"] if row else None


def _marcar_passo(
    etapa: str,
    alvo: str = "",
    detalhe: str = "",
    *,
    modelo: str | None = None,
    progresso: str | None = None,
) -> None:
    agora = time.time()
    est = db.kv_get(KV_ESTADO) or {}
    est.update({
        "etapa": etapa,
        "alvo_atual": alvo,
        "detalhe_atual": detalhe[:240],
        "modelo": modelo or est.get("modelo") or atlas.modelo_preferido(),
        "prioridade": PRIORIDADE,
        "pausado": pausado(),
        "atualizado_em": agora,
    })
    if progresso is not None:
        est["progresso"] = progresso
    db.kv_set(KV_ESTADO, est)

    passos = db.kv_get(KV_PASSOS) or []
    passos.append({"ts": agora, "etapa": etapa, "alvo": alvo, "detalhe": detalhe[:240], "modelo": modelo or ""})
    db.kv_set(KV_PASSOS, passos[-40:])


def _apps_com_sdlc() -> dict[str, dict]:
    """Mapa {app_name: manifest} de todas as apps com bloco `sdlc` (incluindo `gateway` status='sistema')."""
    rows = db.query("SELECT name, manifest, status FROM apps WHERE status != 'removida'")
    out: dict[str, dict] = {}
    for r in rows:
        try:
            m = json.loads(r["manifest"] or "{}")
        except Exception:
            m = {}
        if isinstance(m, dict) and m.get("sdlc"):
            out[r["name"]] = m
    return out


def descobrir_app(labels: list[str], parent_key: str | None = None) -> tuple[str | None, dict]:
    """Identifica a app pela label simples, por `sdlc/<app>/pronto-para-ia` ou pelo épico pai (`jira_epic`)."""
    apps = _apps_com_sdlc()
    simples = [str(lb).strip().lower() for lb in labels or []]
    for lb_low in simples:
        if lb_low in apps and lb_low != "sdlc":      # `sdlc` também é o rótulo de todo card: só vale se for o único
            return lb_low, apps[lb_low]
    for lb in labels or []:
        app_lbl = sdlc.extrair_app_label(str(lb))
        if app_lbl and app_lbl in apps:
            return app_lbl, apps[app_lbl]
    if "sdlc" in simples and "sdlc" in apps:
        return "sdlc", apps["sdlc"]
    if parent_key:
        for nome, m in apps.items():
            if m.get("epico_emprestado"):      # o Mac usa o épico do Gateway: o épico sozinho quer dizer Gateway
                continue
            if (m.get("jira_epic") or "").upper() == parent_key.upper():
                return nome, m
            parents = (m.get("jira") or {}).get("parents") or []
            if any(str(p).upper() == parent_key.upper() for p in parents):
                return nome, m
    return None, {}


_PLACEHOLDER_ARQS = {"tests/test_x.py", "test_x.py", "arquivo.py", "caminho/do/arquivo"}


_URL_RE = re.compile(r"https?://[^\s<>\"'|\[\]]+")
_BARE_INSTAGRAM_RE = re.compile(
    r"(?<!://)(?<!\w)(?:www\.)?(?:instagram\.com|instagr\.am)/[^\s<>\"'|\[\])]+",
    re.I,
)
# o modelo local copia essa linha do prompt com variações ("text completo do card...")
_TEXTO_VAZADO_PROMPT = re.compile(r"[^\n]*completo do card contendo obrigatoriamente:?[ \t]*\n*", re.I)
_STOPWORDS_TITULO = {
    "com", "para", "que", "uma", "dos", "das", "nao", "não", "por", "como",
    "este", "esta", "card", "spec", "teste", "testes", "sobre", "pelo", "pela",
    "mais", "sem", "isso", "esse", "essa", "novo", "nova", "ajustar", "criar",
}


def _limpar_url(raw: str) -> str:
    u = str(raw or "").strip()
    while u and (u[-1] in ".,;:!?" or (u.endswith(")") and u.count(")") > u.count("("))):
        u = u[:-1]
    return u


def _extrair_urls_texto(texto: str) -> list[str]:
    """Extrai URLs completas e links nus do Instagram (normalizando para `https://`)."""
    txt = texto or ""
    achadas: list[tuple[int, int, str]] = []
    spans_url: list[tuple[int, int]] = []
    for m in _URL_RE.finditer(txt):
        u = _limpar_url(m.group(0))
        if u:
            achadas.append((m.start(), m.end(), u))
            spans_url.append((m.start(), m.end()))
    for m in _BARE_INSTAGRAM_RE.finditer(txt):
        s, e = m.start(), m.end()
        if any(not (e <= us or s >= ue) for us, ue in spans_url):
            continue
        cru = _limpar_url(m.group(0))
        if cru:
            achadas.append((s, e, f"https://{cru}"))
    achadas.sort(key=lambda x: x[0])
    return [u for _, _, u in achadas]


def _url_presente(url: str, texto: str) -> bool:
    """Confere se a URL original continua presente no texto (inclui variante nua/sem barra final do Instagram)."""
    txt = texto or ""
    if not url:
        return True
    if url in txt:
        return True
    u_low = url.lower()
    if "instagram.com/" in u_low or "instagr.am/" in u_low:
        sem_esq = re.sub(r"^https?://(?:www\.)?", "", url, flags=re.I).rstrip("/")
        if sem_esq:
            pad = re.compile(rf"{re.escape(sem_esq)}(?![A-Za-z0-9_-])", re.I)
            return bool(pad.search(txt))
    return False


def _normalizar_links_instagram_linha(linha: str) -> str:
    """Promove links nus do Instagram na linha de contexto para `https://...` clicável."""
    spans_url = [(m.start(), m.end()) for m in _URL_RE.finditer(linha)]
    if not spans_url:
        return _BARE_INSTAGRAM_RE.sub(lambda m: f"https://{_limpar_url(m.group(0))}" + m.group(0)[len(_limpar_url(m.group(0))):], linha)

    out: list[str] = []
    pos = 0
    for m in _BARE_INSTAGRAM_RE.finditer(linha):
        s, e = m.start(), m.end()
        if any(not (e <= us or s >= ue) for us, ue in spans_url):
            continue
        cru = _limpar_url(m.group(0))
        suf = m.group(0)[len(cru):]
        out.append(linha[pos:s])
        out.append(f"https://{cru}{suf}" if cru else m.group(0))
        pos = e
    out.append(linha[pos:])
    return "".join(out)


def _urls_em_adf(no) -> list[str]:
    """Coleta URLs diretamente de nós ADF (`inlineCard`/`blockCard`/`embedCard`, `marks` `link` e texto)."""
    out: list[str] = []
    if isinstance(no, list):
        for x in no:
            out.extend(_urls_em_adf(x))
    elif isinstance(no, dict):
        attrs = no.get("attrs") or {}
        for chave in ("url", "href"):
            val = attrs.get(chave)
            if val:
                s_val = str(val).strip()
                if s_val.startswith(("http://", "https://")):
                    out.append(_limpar_url(s_val))
                elif _BARE_INSTAGRAM_RE.fullmatch(_limpar_url(s_val)):
                    out.append(f"https://{_limpar_url(s_val)}")
        for mark in no.get("marks") or ():
            if isinstance(mark, dict) and mark.get("type") == "link":
                href = (mark.get("attrs") or {}).get("href")
                if href:
                    s_href = str(href).strip()
                    if s_href.startswith(("http://", "https://")):
                        out.append(_limpar_url(s_href))
                    elif _BARE_INSTAGRAM_RE.fullmatch(_limpar_url(s_href)):
                        out.append(f"https://{_limpar_url(s_href)}")
        if isinstance(no.get("text"), str):
            out.extend(_extrair_urls_texto(no["text"]))
        if "content" in no:
            out.extend(_urls_em_adf(no["content"]))
    elif isinstance(no, str):
        out.extend(_extrair_urls_texto(no))
    return out


def _extrair_links_originais(desc_txt: str, *, raw_desc=None) -> tuple[list[str], list[str]]:
    """Retorna `(urls_unicas, linhas_contexto)` preservando ordem e origem (Instagram, Vídeo, docs...)."""
    urls: list[str] = []
    vistos: set[str] = set()

    def _add_url(u: str) -> None:
        u_l = _limpar_url(u)
        if u_l and u_l not in vistos:
            vistos.add(u_l)
            urls.append(u_l)

    if raw_desc is not None:
        for u in _urls_em_adf(raw_desc):
            _add_url(u)
    for u in _extrair_urls_texto(desc_txt or ""):
        _add_url(u)

    linhas_ctx: list[str] = []
    urls_com_linha: set[str] = set()
    for linha in (desc_txt or "").splitlines():
        ls = re.sub(r"^[>\s•\-]+", "", linha.strip())
        ls = re.sub(r"^\*+([^*\n:]+:)\*+\s*", r"\1 ", ls).lstrip("* ").strip()
        ls = re.sub(r"\[((?:https?://)[^|\]]+)\|[^\]]*\]", r"\1", ls)
        ls = re.sub(r"\[([^|\]]+)\|(https?://[^|\]]+)\]", r"\1 (\2)", ls)
        achadas = _extrair_urls_texto(ls)
        if achadas and len(ls) <= 320:
            ls_norm = _normalizar_links_instagram_linha(ls)
            ls_fmt = ls_norm if re.match(r"^(?:origem|v[ií]deo|link|refer[eê]ncia|fonte|url|instagram)\s*:", ls_norm, re.I) else f"Origem: {ls_norm}"
            if ls_fmt not in linhas_ctx:
                linhas_ctx.append(ls_fmt)
            urls_com_linha.update(achadas)
    for u in urls:
        if u not in urls_com_linha:
            linhas_ctx.append(f"Origem: {u}")
    return urls, linhas_ctx


def _garantir_links_preservados(desc_nova: str, urls_orig: list[str], linhas_orig: list[str]) -> str:
    """Injeta deterministicamente quaisquer URLs originais removidas pela LLM logo abaixo do cabeçalho."""
    if not urls_orig:
        return desc_nova
    texto = str(desc_nova or "").strip()
    faltantes = [u for u in urls_orig if not _url_presente(u, texto)]
    if not faltantes:
        return texto

    injetar: list[str] = []
    ja_add: set[str] = set()
    for u in faltantes:
        linha = next((ln for ln in linhas_orig if u in ln or _url_presente(u, ln)), f"Origem: {u}")
        if linha not in ja_add:
            ja_add.add(linha)
            injetar.append(linha)

    bloco = "\n".join(injetar)
    linhas = texto.splitlines() if texto else []
    pos_pedido = next((i for i, ln in enumerate(linhas) if re.match(r"^\s*(?:\*\*)?Pedido:", ln, re.I)), -1)
    if pos_pedido >= 0:
        linhas.insert(pos_pedido + 1, bloco)
        return "\n".join(linhas)
    pos_oque = next((i for i, ln in enumerate(linhas) if re.match(r"^\s*(?:\*\*)?(?:##\s*)?O QUE\s*:", ln, re.I)), -1)
    if pos_oque >= 0:
        linhas.insert(pos_oque, bloco)
        return "\n".join(linhas)
    return f"{texto}\n{bloco}".strip() if texto else bloco


def _validar_caminho_arquivo(pasta: Path, item: str) -> tuple[bool, str]:
    eh_novo = "(novo" in item.lower()
    limpo = re.sub(r"\([^)]*\)", "", item).strip().strip("`")
    if not limpo:
        return False, "caminho vazio"
    if limpo.lower() in _PLACEHOLDER_ARQS or "caminho/" in limpo.lower():
        return False, f"caminho placeholder inválido: {limpo}"
    if os.path.isabs(limpo) or ".." in Path(limpo).parts:
        return False, f"caminho inseguro fora do repo: {limpo}"
    alvo = pasta / limpo
    if alvo.is_file():
        if eh_novo:
            return False, f"arquivo '{limpo}' já existe no repo (remova '(novo)')"
        return True, limpo
    if eh_novo:
        if alvo.parent.exists() or str(alvo.parent.resolve()).startswith(str(pasta.resolve())):
            return True, limpo
        return False, f"diretório pai inválido para arquivo novo: {limpo}"
    return False, f"arquivo não existe no repo: {limpo} (marque '(novo)' se for novo)"


def auditar_card(issue: dict) -> dict:
    """Audita objetivamente se um card do Jira está pronto para a esteira SDLC rodar."""
    key = issue.get("key") or "?"
    fields = issue.get("fields") or {}
    titulo = str(fields.get("summary") or "").strip()
    labels = list(fields.get("labels") or [])
    parent_key = (fields.get("parent") or {}).get("key")
    desc = sdlc.adf_to_text(fields.get("description"))

    problemas: list[str] = []
    nota = 0

    # 1. App e bloco sdlc (20 pts)
    app_nome, manifest = descobrir_app(labels, parent_key)
    pasta: Path | None = None
    if app_nome and manifest.get("sdlc", {}).get("pasta"):
        pasta = Path(os.path.expanduser(manifest["sdlc"]["pasta"]))
        if pasta.is_dir():
            nota += 20
        else:
            problemas.append(f"pasta da app '{app_nome}' não existe: {pasta}")
    else:
        problemas.append("falta identificar a app com bloco sdlc (label da app ou épico mapeado)")

    # 2. Spec (15 pts)
    spec = sdlc._campo(desc, "Spec")
    if not spec:
        problemas.append("falta campo 'Spec:' (use 'Spec: card' ou caminho de spec .md)")
    elif spec.strip().lower() == "card":
        nota += 15
    elif pasta and (pasta / spec.strip()).is_file():
        nota += 15
    else:
        problemas.append(f"Spec '{spec}' não encontrada no repositório")

    # 3. Arquivos (25 pts)
    arquivos_raw = sdlc._campo(desc, "Arquivos")
    arquivos_lista: list[str] = []
    if not arquivos_raw:
        problemas.append("falta campo 'Arquivos:' com os caminhos permitidos")
    else:
        brutos = sdlc.dividir_arquivos(arquivos_raw, manter_anotacao=True)
        if not brutos:
            problemas.append("campo 'Arquivos:' está vazio")
        elif grande := sdlc_teto.excesso(sdlc.dividir_arquivos(arquivos_raw), sdlc._campo(desc, "Aceite")):
            problemas.append(grande)
            arquivos_lista = brutos
            nota += 10
        elif pasta:
            ruins = []
            for item in brutos:
                ok_c, msg_c = _validar_caminho_arquivo(pasta, item)
                if ok_c:
                    arquivos_lista.append(msg_c)
                else:
                    ruins.append(msg_c)
            if ruins:
                problemas.extend(ruins[:4])
            else:
                nota += 25
                sem_trecho = odisseu_fatias.falta_trecho(pasta, arquivos_lista, desc) if (spec or "").strip().lower() == "card" else ""
                if sem_trecho:
                    problemas.append(sem_trecho)
        else:
            arquivos_lista = brutos
            nota += 10

    # 4. Aceite (20 pts)
    aceite = sdlc._campo(desc, "Aceite")
    if not aceite:
        problemas.append("falta campo 'Aceite:' com o comando de teste verificável")
    else:
        ac_limpo = aceite.strip("`").strip()
        if COMANDO_PERIGOSO_RE.search(ac_limpo):
            problemas.append("comando em 'Aceite:' contém operação proibida/perigosa")
        elif len(ac_limpo) < 4:
            problemas.append("comando em 'Aceite:' é curto demais / não verificável")
        else:
            try:
                toks = shlex.split(ac_limpo)
                if any(t in ("tests/test_x.py", "test_x.py") for t in toks):
                    problemas.append("Aceite usa placeholder inválido (test_x.py)")
                else:
                    testes_faltando = []
                    if "pytest" in ac_limpo.lower() and pasta:
                        for t in toks:
                            if t.startswith("-"):
                                continue
                            t_path = t.split("::", 1)[0]
                            if t_path.endswith(".py") and ("test_" in t_path or t_path.startswith("tests/")):
                                if not (pasta / t_path).is_file() and t_path not in arquivos_lista:
                                    testes_faltando.append(
                                        f"Aceite cita '{t_path}', que não existe no repo nem está listado em Arquivos:"
                                    )
                    if testes_faltando:
                        problemas.extend(testes_faltando[:3])
                    else:
                        nota += 20
            except ValueError as exc:
                problemas.append(f"sintaxe inválida no comando 'Aceite:' ({exc})")

    # 5. Especificação clara (20 pts)
    if _TEXTO_VAZADO_PROMPT.search(desc):
        problemas.append("descrição contém texto vazado do prompt do Odisseu")
    if em_json := odisseu_portao.estado_em_json(desc):
        problemas.append(em_json)

    nivel_raw = sdlc._campo(desc, "Nível")
    modelo_card = sdlc._campo(desc, "Modelo")
    if nivel_raw:
        nivel_norm = nivel_raw.strip().lower().replace("ú", "u").replace("ê", "e")
        if nivel_norm not in {"1", "2", "3", "junior", "pleno", "senior"}:
            problemas.append(f"Nível inválido: '{nivel_raw}' (use 1/junior, 2/pleno ou 3/senior)")

    if spec and spec.strip().lower() != "card" and pasta and (pasta / spec.strip()).is_file():
        nota += 20
    else:
        secoes_encontradas = sum(
            1 for s in ("O QUE", "ASSINATURA", "EXEMPLOS", "CASOS-LIMITE", "PASSOS", "NÃO FAÇA", "Objetivo", "Comportamento")
            if re.search(rf"(?:^|\n)\s*(?:\*\*|##\s*)?{re.escape(s)}", desc, re.I)
        )
        if secoes_encontradas >= 3:
            nota += 20
        elif len(desc.strip()) >= 120 and secoes_encontradas >= 1:
            nota += 12
            problemas.append("descrição no card incompleta (faltam seções do molde: O QUE, PASSOS, CASOS-LIMITE, NÃO FAÇA)")
        else:
            problemas.append("descrição vaga/curta demais para um modelo local implementar sem errar")

    labels_low = [str(x).strip().lower() for x in labels]
    tem_label_app = bool(
        app_nome
        and (
            app_nome in labels_low
            or any(sdlc.extrair_app_label(lb) == app_nome for lb in labels_low)
        )
    )
    label_app_falta = bool(app_nome and not tem_label_app)
    if label_app_falta:
        problemas.append(f"falta label '{app_nome}' no card")

    pronto = (nota >= 80) and (len(problemas) == 0)
    return {
        "key": key,
        "titulo": titulo,
        "app": app_nome,
        "pasta": str(pasta) if pasta else None,
        "manifest": manifest,
        "labels": labels,
        "label_app_falta": label_app_falta,
        "descricao": desc,
        "descricao_adf": fields.get("description"),
        "nota": min(100, nota),
        "pronto": pronto,
        "problemas": problemas,
        "campos": {"spec": spec, "aceite": aceite, "arquivos": arquivos_lista, "nivel": nivel_raw, "modelo": modelo_card},
    }


def _contexto_repo(pasta: Path, titulo: str, descricao: str, limite: int = 28) -> str:
    """Lista os arquivos reais do repositório mais ligados ao pedido, para evitar alucinação de caminhos."""
    return "\n".join(odisseu_busca.ordenar(pasta, f"{titulo} {descricao}", IGNORAR_DIRS, limite)) or "(nenhum arquivo listado)"


def _arma_odisseu(modelo: str | None = None) -> tuple[str, dict]:
    """Consulta o Prometeu pela arma mais eficiente para o Odisseu (sdd_spec) e seus parâmetros ótimos."""
    num_ctx = 6144
    temperature = 0.15
    m = modelo
    try:
        from . import prometeu
        ficha = prometeu.arma_para_agente("odisseu")
        if not m and ficha.get("modelo"):
            m = str(ficha["modelo"])
        num_ctx = int(ficha.get("num_ctx") or num_ctx)
        temperature = float(ficha.get("temperature") if ficha.get("temperature") is not None else temperature)
    except Exception:
        pass
    m = m or atlas.modelo_preferido()
    return m, {"temperature": temperature, "num_ctx": num_ctx, "num_predict": 1600}


def _claude_agora() -> str:
    """`claude/haiku` se dá para usar agora; vazio = o modelo local faz."""
    return MODELO_CLAUDE if MODELO_CLAUDE and claude_fila.pode_usar()[0] else ""


def _modelo_da_vez() -> str:
    """O que vai rodar primeiro: o local que o Prometeu escolher; o N2 só se a ordem local estiver desligada."""
    from . import prometeu
    return (not prometeu.local_primeiro() and _claude_agora()) or _arma_odisseu()[0]


def _pedir_claude(prompt: str, titulo: str, modelo: str) -> dict | None:
    """Pela pista expressa da fila. None se falhou: o modelo local assume o mesmo card."""
    try:
        t = ai_queue.get_queue().submit({"name": "admin", "admin": True, "manifest": {}}, kind="generate", model=modelo,
                                        payload={"prompt": prompt}, title=titulo, caller="odisseu")
        texto = str((t.future.result(timeout=claude_fila.TEMPO_S + 90) or {}).get("response") or "")
    except Exception as e:
        log.warning("Odisseu: %s falhou, o modelo local assume: %s", modelo, e)
        return None
    return {"ok": True, "response": texto, "model": modelo, "task_id": t.task_id, "priority": t.priority}


def _com_manual(prompt: str) -> str:
    try:
        from . import playbooks
        prompt, _ = playbooks.aplicar_playbook("odisseu", prompt)
    except Exception:
        pass
    from . import zeus_haiku
    return zeus_haiku.aviso("odisseu") + prompt


def _ao_claude(prompt: str, titulo: str, modelo: str) -> dict | None:
    r = _pedir_claude(_com_manual(prompt), f"Odisseu: {titulo[:80]}", modelo)
    if r:
        from . import zeus_haiku
        zeus_haiku.ouvir("odisseu", r["response"])
    return r


def pedir_llm(prompt: str, titulo: str, modelo: str | None = None, timeout: int = 600,
              prioridade: int | None = None) -> dict:
    """Arma local do Prometeu; o Claude só entra se ela falhar (Felipe, 30/12/2026)."""
    from . import prometeu
    claude = "" if modelo else _claude_agora()
    if claude and not prometeu.local_primeiro():
        r = _ao_claude(prompt, titulo, claude)
        if r:
            return r
        claude = ""
    r = _pedir_local(prompt, titulo, modelo, timeout, prioridade)
    if claude and not r.get("ok") and not r.get("adiado"):       # fila cheia não é falha do modelo
        return _ao_claude(prompt, titulo, claude) or r
    return r


def _pedir_local(
    prompt: str,
    titulo: str,
    modelo: str | None = None,
    timeout: int = 600,
    prioridade: int | None = None,
) -> dict:
    """Chama LLM local pela fila oficial de IA (P2 ou P1 para cards da Íris) usando a arma do Prometeu."""
    prio = PRIORIDADE if prioridade is None else int(prioridade)
    from . import zeus_haiku
    prompt_final = _com_manual(prompt)
    m, options = _arma_odisseu(modelo)
    payload = {
        "prompt": prompt_final,
        "options": options,
    }
    titulo_completo = f"Odisseu: {titulo[:80]}"
    task = None

    try:
        q = ai_queue.get_queue()
        if getattr(q, "_worker", None) is not None and q._worker.is_alive():
            duplicada = None
            if hasattr(q, "_lock") and hasattr(q, "_heap"):
                with q._lock:
                    existentes = [getattr(q, "_active", None), *q._heap]
                duplicada = next(
                    (t for t in existentes if t and t.category == CATEGORIA and t.title == titulo_completo and t.status in ("queued", "running")),
                    None,
                )
            if duplicada is not None:
                task = duplicada
            else:
                app_admin = {"name": "admin", "admin": True, "manifest": {}}
                task = q.submit(
                    app_admin,
                    kind="generate",
                    model=m,
                    payload=payload,
                    category=CATEGORIA,
                    title=titulo_completo,
                    priority=prio,
                    caller="odisseu",
                    acao="refinar_card_jira",
                )
            try:
                res = task.future.result(timeout=max(timeout, ESPERA_FILA_S))
            except TimeoutError:
                if task.future.done():      # o prazo que estourou foi o do modelo, não o da espera
                    raise
                # Fila cheia não é falha do card: sai da fila e tenta na próxima rodada, sem mandar o pedido de novo.
                q.cancel(task.task_id, reason="Odisseu desistiu de esperar a vez")
                return {"ok": False, "adiado": True, "error": "fila cheia: fica para a próxima rodada", "response": "",
                        "model": m, "task_id": task.task_id, "priority": prio}
            texto = (res or {}).get("response", "") if isinstance(res, dict) else str(res or "")
            if not texto.strip():
                return {
                    "ok": False,
                    "error": getattr(task, "error", None) or "resposta vazia da fila de IA",
                    "response": "",
                    "model": m,
                    "task_id": task.task_id,
                    "priority": task.priority,
                }
            zeus_haiku.ouvir("odisseu", texto)
            return {"ok": True, "response": texto, "model": m, "task_id": task.task_id, "priority": task.priority}
    except Exception as e:
        if task is not None:       # o pedido já entrou na fila: mandar de novo por HTTP só dobra o trabalho
            return {"ok": False, "error": str(e)[:300] or type(e).__name__, "response": "", "model": m,
                    "task_id": task.task_id, "priority": prio}
        log.warning("Odisseu submit in-process falhou, tentando HTTP: %s", e)

    url = f"http://{config.HOST}:{config.PORT}/v1/ai/generate"
    headers = {"Authorization": f"Bearer {config.env('ADMIN_TOKEN')}", "Content-Type": "application/json"}
    corpo = {
        "model": m, "prompt": prompt_final, "category": CATEGORIA, "title": titulo_completo,
        "priority": prio, "wait": True, "options": payload["options"],
    }
    try:
        req = urllib.request.Request(url, headers=headers, data=json.dumps(corpo).encode("utf-8"))
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.load(r)
        txt = data.get("response", "")
        if not txt.strip():
            return {"ok": False, "error": "resposta vazia", "response": "", "model": m, "task_id": data.get("task_id"), "priority": prio}
        return {"ok": True, "response": txt, "model": m, "task_id": data.get("task_id"), "priority": prio}
    except Exception as e:
        return {"ok": False, "error": str(e)[:300], "response": "", "model": m, "task_id": None, "priority": prio}


def _arsenal_esteira_prometeu(ttl_s: float = 60.0) -> dict:
    """Consulta o arsenal ao vivo do Prometeu por nível da esteira (junior/pleno/senior) e modelos no Tártaro."""
    global _cache_arsenal
    agora = time.monotonic()
    usar_cache = ttl_s > 0 and not os.environ.get("PYTEST_CURRENT_TEST")
    if usar_cache and _cache_arsenal is not None and (agora - _cache_arsenal[0]) < ttl_s:
        return _cache_arsenal[1]

    from . import sdlc_laco

    niveis: dict[str, list[str]] = {n: list(sdlc_laco.NIVEIS[n]) for n in ("junior", "pleno", "senior")}
    tartaro_ban: list[str] = []
    try:
        from . import arena_prometeu
        for n in ("junior", "pleno", "senior"):
            armas = [
                str(m) for m in (arena_prometeu.armas_por_nivel(n, sdlc_laco.NIVEIS[n], agente="odisseu") or [])
                if not str(m).startswith("nvidia/")
            ]
            if armas:
                niveis[n] = armas
    except Exception:
        pass
    try:
        from . import tartaro
        tartaro_ban = [str(m.get("model")) for m in (tartaro.modelos_no_tartaro() or []) if m.get("model")]
    except Exception:
        pass

    data = {"niveis": niveis, "tartaro": tartaro_ban}
    if usar_cache:
        _cache_arsenal = (agora, data)
    return data


def _sugerir_arquivo_teste(card_key: str, titulo: str, lista_arquivos: str) -> str:
    """Escolhe um arquivo de teste real existente compatível com o título, ou sugere um novo com o slug do card."""
    linhas = [ln.strip() for ln in (lista_arquivos or "").splitlines() if ln.strip() and not ln.strip().startswith("(")]
    kws = {
        w.lower() for w in re.findall(r"[a-zA-Z0-9_]{4,}", titulo or "")
        if w.lower() not in _STOPWORDS_TITULO
    }
    if kws:
        melhor: tuple[int, str] | None = None
        for rel in linhas:
            low = rel.lower()
            if not (low.endswith(".py") and (low.startswith("tests/test_") or "/test_" in low or low.startswith("test_"))):
                continue
            stem = Path(low).stem
            hits = sum(1 for k in kws if k in stem)
            if hits > 0 and (melhor is None or hits > melhor[0]):
                melhor = (hits, rel)
        if melhor:
            return melhor[1]
    slug = re.sub(r"[^a-z0-9]+", "_", str(card_key or "card").lower()).strip("_") or "card"
    return f"tests/test_{slug}.py (novo)"


def _arquivos_grandes(pasta: Path | None, lista_arquivos: str, limite_linhas: int = 300) -> list[str]:
    """Identifica arquivos grandes (>300 linhas) entre os principais candidatos para orientar Nível 3 + EDITAR."""
    if not pasta or not pasta.is_dir():
        return []
    grandes: list[str] = []
    for rel in (lista_arquivos or "").splitlines()[:15]:
        limpo = rel.strip()
        if not limpo or limpo.startswith("("):
            continue
        p = pasta / limpo
        if not p.is_file():
            continue
        try:
            with p.open("r", encoding="utf-8", errors="ignore") as f:
                n_linhas = sum(1 for _ in f)
            if n_linhas > limite_linhas:
                grandes.append(f"{limpo} ({n_linhas} linhas)")
                if len(grandes) >= 8:
                    break
        except OSError:
            continue
    return grandes


def _prompt_ajuste(aud: dict, lista_arquivos: str, *, feedback_anterior: str = "") -> str:
    cmd_teste = (aud.get("manifest") or {}).get("sdlc", {}).get("testes") or ".venv/bin/python -m pytest -q"
    urls_orig, linhas_orig = _extrair_links_originais(aud.get("descricao") or "", raw_desc=aud.get("descricao_adf"))
    bloco_links = (
        "\nLINKS ORIGINAIS OBRIGATÓRIOS (MANTENHA TODOS INTACTOS NA DESCRIÇÃO):\n- "
        + "\n- ".join(linhas_orig)
        + "\n"
        if urls_orig
        else ""
    )
    exemplo_origem = "Origem: <preservar todos os links originais>\\n" if urls_orig else ""

    do_pedido = [a for a in aud["campos"]["arquivos"] if a.endswith(".py") and not sdlc_teto.eh_teste(a)]
    candidatos_reais = do_pedido + [ln.strip() for ln in (lista_arquivos or "").splitlines() if ln.strip() and not ln.strip().startswith("(")]
    arq_exemplo = next(
        (rel for rel in candidatos_reais if rel.endswith(".py") and "test_" not in rel and not rel.startswith("tests/")),
        candidatos_reais[0] if candidatos_reais else "modulo.py",
    )
    teste_sug = _sugerir_arquivo_teste(aud.get("key") or "card", aud.get("titulo") or "", lista_arquivos)
    teste_caminho = re.sub(r"\s*\([^)]*\)", "", teste_sug).strip()
    arquivos_ex = f"{arq_exemplo}, {teste_sug}" if arq_exemplo != teste_caminho else teste_sug

    arsenal = _arsenal_esteira_prometeu()
    niveis_p = arsenal["niveis"]
    tartaro_ban = arsenal["tartaro"]
    pasta = Path(aud["pasta"]) if aud.get("pasta") else None
    grandes = _arquivos_grandes(pasta, lista_arquivos)
    bloco_grandes = (
        "\nARQUIVOS GRANDES (>300 linhas — exigem Nível: 3 e instrução de bloco EDITAR com trecho exato em PASSOS:):\n- "
        + "\n- ".join(grandes)
        + "\n"
        if grandes
        else ""
    )
    txt_trechos = odisseu_fatias.trechos(pasta, aud["campos"]["arquivos"], f"{aud['titulo']} {aud['descricao']}") if pasta else ""
    bloco_trechos = (
        "\nTRECHOS REAIS DO ARQUIVO GRANDE (o coder NÃO vê o arquivo; para mudá-lo, copie um destes trechos letra por letra em PASSOS "
        "no formato <<<< trecho atual ==== trecho novo >>>>. Se não der, ponha a lógica num arquivo ` (novo)` pequeno):\n"
        + txt_trechos + "\n"
        if txt_trechos
        else ""
    )
    linha_tartaro = (
        f"- PROIBIDOS (no Tártaro): {', '.join(tartaro_ban)} — NUNCA escolha.\n"
        if tartaro_ban
        else ""
    )
    bloco_feedback = (
        "\nCORREÇÃO OBRIGATÓRIA (a tentativa anterior foi reprovada pelo portão — corrija TODOS estes pontos):\n"
        f"{feedback_anterior}\n"
        if feedback_anterior
        else ""
    )

    return (
        "Você é o Odisseu, refinador de cards do Jira para a esteira SDLC com modelos locais.\n"
        "Reescreva o card abaixo no formato SDD exato para atingir nota 100/100 de primeira.\n\n"
        "PROCESSO DA ESTEIRA SDLC & ARSENAL DO PROMETEU:\n"
        "- O coder da esteira edita APENAS os arquivos listados em `Arquivos:` (máx. 2: 1 arquivo principal + o teste dele) e depois roda o comando de `Aceite:` em worktree isolada.\n"
        "- NUNCA marque com ` (novo)` um arquivo que já existe na lista de arquivos reais do repositório.\n"
        "- Marque com ` (novo)` APENAS arquivos que ainda não existem no repositório.\n"
        "- Todo arquivo de teste citado em `Aceite:` DEVE já existir no repositório OU estar listado em `Arquivos:` com ` (novo)`.\n"
        "- O comando de `Aceite:` deve validar o comportamento NOVO (evita diff vazio). Nunca use placeholders como `tests/test_x.py`, `test_x.py` ou `arquivo.py`.\n"
        "- Escolha `Nível:` e `Modelo:` com base nas armas aprovadas pelo Prometeu agora:\n"
        f"  * Nível: 1 (junior — ajuste pontual em 1 arquivo pequeno): {', '.join(niveis_p.get('junior') or []) or 'sem arma ativa'}\n"
        f"  * Nível: 2 (pleno — função/rota/ajuste com teste em 1 arquivo pequeno): {', '.join(niveis_p.get('pleno') or []) or 'sem arma ativa'}\n"
        f"  * Nível: 3 (senior — integração, lógica complexa ou arquivo >300 linhas): {', '.join(niveis_p.get('senior') or []) or 'sem arma ativa'}\n"
        f"{linha_tartaro}"
        "\nRegras decisivas:\n"
        "1. Use APENAS arquivos reais da lista abaixo em `Arquivos:` (máx. 1 arquivo principal + o teste dele). Para arquivo novo (ex.: teste sugerido), marque ` (novo)` ao lado.\n"
        "2. Em `Aceite:`, prefira o comando padrão focado no arquivo de teste do card (sem pipes, `&&` ou redirecionamentos).\n"
        "3. Se o escopo for maior que isso, recorte SÓ por arquivo: fique com 1 arquivo principal + o teste dele. O código cria sozinho um card para cada outro arquivo do pedido. Não deixe de fora nada que caiba no arquivo principal.\n"
        "4. TENTE SEMPRE resolver (`conseguiu=true`) usando o título, a descrição e a lista real de arquivos. Só responda `conseguiu=false` se o pedido for totalmente vago sem objetivo identificável.\n"
        "5. NUNCA apague URLs/links originais do card (Instagram, YouTube, GitHub, Drive, docs). Copie cada link original na íntegra na `descricao_nova` (ex.: `Origem: https://...`).\n"
        "6. Estado (contador, histórico, fila) fica no PostgreSQL, pelo módulo de banco da app. NUNCA em arquivo JSON.\n\n"
        "Responda SOMENTE com um objeto JSON válido (sem ```json):\n"
        "{\n"
        '  "conseguiu": true,\n'
        '  "resumo": "1 frase explicando o que você completou/ajustou",\n'
        '  "descricao_nova": "texto completo do card contendo OBRIGATORIAMENTE:\\n'
        f'Pedido: ...\\n{exemplo_origem}'
        f'Spec: card\\nNível: 2\\nModelo: {(niveis_p.get("pleno") or niveis_p.get("senior") or ["qwen2.5-coder:7b"])[0]}\\n'
        f'Arquivos: {arquivos_ex}\\n'
        f'Aceite: {cmd_teste} {teste_caminho}\\n\\n'
        'O QUE: ...\\nASSINATURA: ...\\nEXEMPLOS: ...\\nCASOS-LIMITE: ...\\nPASSOS: ...\\nNÃO FAÇA: ...",\n'
        '  "motivo_delegacao": ""\n'
        "}\n\n"
        f"CARD: {aud['key']} — {aud['titulo']}\n"
        f"APP: {aud['app']}\n"
        f"COMANDO PADRÃO DE TESTE DA APP: {cmd_teste}\n"
        f"SUGESTÃO DE TESTE: {teste_sug}\n"
        f"PROBLEMAS ENCONTRADOS:\n- " + "\n- ".join(aud["problemas"]) + "\n"
        f"{bloco_links}"
        f"{bloco_grandes}"
        f"{bloco_trechos}"
        f"{bloco_feedback}\n"
        f"DESCRIÇÃO ATUAL:\n{(aud['descricao'] or '(vazia)')[:MAX_DESCRICAO]}\n\n"
        f"ARQUIVOS REAIS NO REPOSITÓRIO (use apenas estes ou marque ' (novo)'):\n{lista_arquivos}\n"
    )


def _fechar_delegacao_resolvida_em_n1(card_key: str, resumo: str) -> None:
    """Fecha delegações abertas do Odisseu quando o próprio N1 resolve o card na reavaliação."""
    agora = time.time()
    resolucao = f"Auto-resolvido pelo Odisseu (N1) em reavaliação: {resumo}"[:1500]
    db.execute(
        "UPDATE atlas_delegacoes SET status='concluida', resolucao=?, atualizado_em=?, concluido_em=? "
        "WHERE origem='odisseu' AND alvo=? AND status IN ('pendente', 'em_andamento')",
        (resolucao, agora, agora, card_key),
    )


def _obter_ou_criar_delegacao(
    *,
    alvo: str,
    titulo: str,
    acao_pedida: str,
    contexto: str,
    prioridade: str,
    app: str | None,
) -> dict:
    """Reaproveita delegação aberta do Odisseu para o mesmo card em vez de duplicar fila N2."""
    ex = db.one(
        "SELECT delegacao_id FROM atlas_delegacoes "
        "WHERE origem='odisseu' AND alvo=? AND status IN ('pendente', 'em_andamento') "
        "ORDER BY atualizado_em DESC LIMIT 1",
        (alvo,),
    )
    if ex and ex.get("delegacao_id"):
        db.execute(
            "UPDATE atlas_delegacoes SET acao_pedida=?, contexto=?, atualizado_em=? WHERE delegacao_id=?",
            (acao_pedida[:1500], contexto[:3000], time.time(), ex["delegacao_id"]),
        )
        return {"delegacao_id": ex["delegacao_id"], "reaproveitada": True}
    return atlas.criar_delegacao(
        alvo=alvo,
        titulo=titulo,
        acao_pedida=acao_pedida,
        contexto=contexto,
        prioridade=prioridade,
        app=app,
        origem="odisseu",
    )


def _elegivel_reprocessar_delegado(row: dict, modelo_atual: str) -> bool:
    """Identifica cards delegados antigos recuperáveis pelo Odisseu atual (timeout, placeholder ou modelo fraco)."""
    if (row.get("status") or "") != "delegado":
        return False
    if int(row.get("tentativas") or 1) >= MAX_TENTATIVAS_REPROCESSAR:
        return False
    resumo_low = (row.get("resumo_acao") or "").lower()
    probs_low = (row.get("problemas") or "").lower()
    if "falha na fila" in resumo_low or "timed out" in resumo_low:
        return True
    if "placeholder" in resumo_low or "test_x.py" in probs_low:
        return True
    if (row.get("modelo") or "") in _MODELOS_FRACOS_LEGADO and (modelo_atual or "") not in _MODELOS_FRACOS_LEGADO:
        return True
    return False


def _devolvido_pela_esteira(issue: dict, row: dict, falha: dict | None = None) -> bool:
    """Card já refinado que a esteira devolveu (perdeu a label de execução): passou do teto ou foi reprovado."""
    if (row.get("status") or "") not in ("aprovado", "ajustado"):
        return False
    if int(row.get("tentativas") or 1) >= MAX_TENTATIVAS_REPROCESSAR:
        return False
    fields = issue.get("fields") or {}
    if sdlc.tem_label_execucao(fields.get("labels") or []):
        return False
    if falha and float(falha.get("fim") or 0) > float(row.get("atualizado_em") or 0):
        return True
    desc = sdlc.adf_to_text(fields.get("description"))
    return bool(sdlc_teto.excesso(sdlc.dividir_arquivos(sdlc._campo(desc, "Arquivos")), sdlc._campo(desc, "Aceite")))


def _salvar_card(
    *,
    card_key: str,
    app: str | None,
    titulo: str,
    nota_antes: int,
    nota_depois: int,
    problemas: list[str],
    status: str,
    resumo_acao: str,
    modelo: str | None = None,
    task_id: str | None = None,
    delegacao_id: str | None = None,
) -> None:
    agora = time.time()
    app_fk = _app_valida_fk(app)
    if modelo:
        db.garantir_modelo(modelo)
    ex = db.one("SELECT tentativas, criado_em FROM odisseu_cards WHERE card_key=?", (card_key,))
    tentativas = (ex["tentativas"] + 1) if ex else 1
    criado_em = ex["criado_em"] if ex else agora
    db.execute(
        "INSERT OR REPLACE INTO odisseu_cards("
        "card_key, app, titulo, nota_antes, nota_depois, problemas, status, resumo_acao, "
        "modelo, task_id, delegacao_id, tentativas, criado_em, atualizado_em) "
        "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            card_key, app_fk, titulo[:200], int(nota_antes), int(nota_depois),
            "; ".join(problemas)[:800], status, resumo_acao[:600],
            modelo, task_id, delegacao_id, tentativas, criado_em, agora,
        ),
    )


def _chamar_pedir(pedir: Callable[..., dict], prompt: str, titulo: str, *, prioridade: int | None = None) -> dict:
    """Chama `pedir` passando `prioridade` só quando a função aceita esse argumento (mantém compatibilidade com fakes)."""
    if prioridade is not None:
        try:
            sig = inspect.signature(pedir)
            if "prioridade" in sig.parameters or any(
                p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
            ):
                return pedir(prompt, titulo, prioridade=prioridade)
        except (TypeError, ValueError):
            pass
    return pedir(prompt, titulo)


def _comentarios_jira_texto(issue: dict) -> list[str]:
    """Extrai comentários textuais de um issue do Jira para detectar avisos já publicados."""
    bloco = ((issue.get("fields") or {}).get("comment") or {}).get("comments") or []
    out: list[str] = []
    for c in bloco:
        body = c.get("body")
        if isinstance(body, str) and body.strip():
            out.append(body.strip())
        elif isinstance(body, dict):
            txt = sdlc.adf_to_text(body)
            if txt.strip():
                out.append(txt.strip())
    return out


def _plano_iris_uma_linha(aud: dict, app: str | None) -> str:
    """Gera plano objetivo em uma linha para comentário de assumido em cards da Íris."""
    app_txt = app or "indefinida"
    label_exec = next((str(lb) for lb in (aud.get("labels") or []) if sdlc.extrair_app_label(str(lb))), None)
    if not label_exec and app:
        label_exec = f"sdlc/{app}/pronto-para-ia"
    if aud.get("pronto"):
        return f"Validar card pronto na app '{app_txt}' e encaminhar execução imediata via {label_exec or 'esteira SDLC'}."
    if not app or not aud.get("pasta"):
        return f"Identificar app/pasta faltante e escalar spec para destravar execução prioritária ({aud.get('nota', 0)}/100)."
    return f"Refinar spec SDD na app '{app_txt}' (nota {aud.get('nota', 0)}/100) e liberar para {label_exec or 'esteira SDLC'}."


def _comentar_e_mover_iris(jira, key: str, *, comentario: str | None = None, novo_status: str | None = None) -> None:
    """Comenta resultado no card da Íris e move o status no Jira quando disponível."""
    if jira is None:
        jira = sdlc_agente._jira()
    if comentario:
        try:
            jira.comentar(key, comentario)
        except Exception as e:
            log.warning("Odisseu erro ao comentar resultado em %s: %s", key, e)
    if novo_status and hasattr(jira, "mover"):
        try:
            jira.mover(key, novo_status)
        except Exception as e:
            log.warning("Odisseu erro ao mover %s para %s: %s", key, novo_status, e)


def _sync_iris(
    issue: dict,
    *,
    app: str | None,
    odisseu_status: str,
    nota_odisseu: int,
    plano: str = "",
    ordem_fila: int = 1,
    dec_zeus: dict | None = None,
) -> None:
    """Atualiza o estado do card da Íris mantendo `iris_cards` coerente com o resultado do Odisseu."""
    if not iris.eh_card_iris(issue):
        return
    f = issue.get("fields") or {}
    parent_key = str((f.get("parent") or {}).get("key") or "") or iris.EPICO_PADRAO
    st_jira = str((f.get("status") or {}).get("name") or "Tarefas pendentes")
    try:
        iris.registrar_card(
            card_key=str(issue.get("key") or "?"),
            epico=parent_key,
            app=app,
            titulo=str(f.get("summary") or ""),
            labels=list(f.get("labels") or []),
            eh_epico=False,
            status_jira=st_jira,
            ordem_fila=ordem_fila,
            zeus_decisao=("rebaixado" if (dec_zeus or {}).get("rebaixada") else "aprovado") if dec_zeus is not None else None,
            zeus_motivo=(dec_zeus or {}).get("motivo"),
            odisseu_status=odisseu_status,
            nota_odisseu=nota_odisseu,
            plano_uma_linha=plano or None,
            criado_jira_em=f.get("created"),
        )
    except Exception as e:
        log.warning("Odisseu erro ao sincronizar card Íris %s: %s", issue.get("key"), e)


def _levar_para_o_sdlc(issue: dict, aud: dict, jira) -> dict:
    """A esteira mora no repo sdlc: card do Gateway que mira o apelido vai para lá em vez de travar (KAN-3070)."""
    if aud["app"] != "gateway" or not aud.get("pasta") or "sdlc" not in _apps_com_sdlc():
        return issue
    novo = odisseu_portao.mudar_para_sdlc(Path(aud["pasta"]), aud["descricao"] or "", aud["labels"])
    if not novo:
        return issue
    desc, tirar = novo
    key = aud["key"]
    try:
        jira = jira or sdlc_agente._jira()
        jira.atualizar_card(key, desc, add_labels=["sdlc"])
        for lb in tirar:
            jira.tirar_label(key, lb)
        jira.comentar(key, "🧭 [Odisseu] O arquivo pedido é só um atalho no Gateway; o código está no repo sdlc. Levei o card para lá.")
    except Exception as e:  # noqa: BLE001  (sem Jira o card segue como estava e tenta na próxima rodada)
        log.warning("Odisseu não levou %s para o sdlc: %s", key, e)
        return issue
    _marcar_passo("mudou_de_app", key, "O arquivo é um atalho: card levado do Gateway para o sdlc")
    labels = [lb for lb in aud["labels"] if lb not in tirar]
    return {**issue, "fields": {**(issue.get("fields") or {}), "description": desc, "labels": sorted({*labels, "sdlc"})}}


def processar_card(issue: dict, *, jira=None, **k) -> dict:
    """Revisa o card e, se saiu no molde, marca o formato novo: é o que o Atlas pega (Felipe, 30/12/2026)."""
    r = _processar_card(issue, jira=jira, **k)
    if r.get("status") in ("aprovado", "ajustado") and r.get("key"):
        try:
            (jira or sdlc_agente._jira()).adicionar_label(r["key"], "formato-novo")
        except Exception as e:  # noqa: BLE001
            log.warning("Odisseu não marcou o formato novo em %s: %s", r["key"], e)
    return r


def _processar_card(
    issue: dict,
    *,
    jira=None,
    pedir: Callable[..., dict] = pedir_llm,
    ordem_fila: int = 1,
    falha: dict | None = None,
) -> dict:
    """Audita um card; prioriza `iris/prioridade-total` com confirmação do Zeus e ajusta/delega."""
    aud = auditar_card(issue)
    movido = _levar_para_o_sdlc(issue, aud, jira)
    if movido is not issue:
        issue, aud = movido, auditar_card(movido)
    key = aud["key"]
    app = aud["app"]
    urls_orig, linhas_orig = _extrair_links_originais(aud.get("descricao") or "", raw_desc=aud.get("descricao_adf"))
    eh_iris = iris.eh_card_iris(issue) and not iris.eh_epico_iris(issue)
    f_issue = issue.get("fields") or {}
    parent_key = str((f_issue.get("parent") or {}).get("key") or "") or iris.EPICO_PADRAO
    status_jira = str((f_issue.get("status") or {}).get("name") or "Tarefas pendentes")
    criado_jira = f_issue.get("created")
    plano_iris = ""
    dec_zeus: dict | None = None
    comentarios_txt: list[str] = []
    card_iris_atual: dict = {}

    if eh_iris:
        dec_zeus = zeus.confirmar_prioridade_iris(issue, app=app)
        card_iris_atual = iris.obter_card(key) or {}
        comentarios_txt = _comentarios_jira_texto(issue)
        ja_com_reb = bool(card_iris_atual.get("comentario_rebaixado")) or any(
            "[Zeus]" in c and "rebaixad" in c.lower() for c in comentarios_txt
        )
        if dec_zeus["rebaixada"]:
            if not ja_com_reb:
                try:
                    if jira is None:
                        jira = sdlc_agente._jira()
                    jira.comentar(key, dec_zeus["comentario_zeus"])
                except Exception as e:
                    log.warning("Odisseu erro ao comentar rebaixamento do Zeus em %s: %s", key, e)
            iris.marcar_rebaixado(
                key,
                app=app,
                titulo=aud["titulo"],
                labels=aud["labels"],
                epico=parent_key,
                status_jira=status_jira,
                ordem_fila=ordem_fila,
                zeus_res=dec_zeus,
                criado_jira_em=criado_jira,
            )
            _marcar_passo("rebaixado_zeus", key, f"⚡ Zeus rebaixou prioridade: {dec_zeus['motivo'][:120]}")
            _salvar_card(
                card_key=key, app=app, titulo=aud["titulo"],
                nota_antes=aud["nota"], nota_depois=aud["nota"],
                problemas=[f"Zeus rebaixou: {dec_zeus['motivo']}"], status="rebaixado_zeus",
                resumo_acao=f"Zeus rebaixou prioridade total: {dec_zeus['motivo']}",
            )
            audit.record("odisseu", "iris_rebaixado_zeus", app=_app_valida_fk(app), target=key, status="ok", ref=dec_zeus["motivo"][:200])
            return {"key": key, "status": "rebaixado_zeus", "iris": True, "zeus": dec_zeus, "motivo": dec_zeus["motivo"]}

        plano_iris = _plano_iris_uma_linha(aud, app)
        ja_com_ass = bool(card_iris_atual.get("comentario_assumido")) or any(
            "[Odisseu]" in c and ("assumi" in c.lower() or "prioridade total" in c.lower()) for c in comentarios_txt
        )
        if not ja_com_ass:
            try:
                if jira is None:
                    jira = sdlc_agente._jira()
                jira.comentar(
                    key,
                    f"🧭 [Odisseu] Assumi card da 🌈 Íris (`iris/prioridade-total`) no topo da fila "
                    f"(⚡ Zeus confirmou prioridade máxima).\n"
                    f"Plano: {plano_iris}",
                )
            except Exception as e:
                log.warning("Odisseu erro ao comentar assumido em %s: %s", key, e)
        iris.marcar_assumido(
            key,
            app=app,
            titulo=aud["titulo"],
            labels=aud["labels"],
            epico=parent_key,
            status_jira=status_jira,
            ordem_fila=ordem_fila,
            zeus_res=dec_zeus,
            plano=plano_iris,
            nota_odisseu=aud["nota"],
            odisseu_status="assumido",
            criado_jira_em=criado_jira,
        )

    # Reprovado pela esteira: o texto pode estar no molde, mas não funcionou. Reescreve com o motivo da falha.
    if falha:
        aud["pronto"] = False
        aud["problemas"].append(odisseu_fatias.motivo_da_falha(falha))

    # Caso 1: Já está pronto para a esteira!
    if aud["pronto"]:
        _marcar_passo("aprovado", key, f"Card pronto para a esteira (nota {aud['nota']}/100)")
        _salvar_card(
            card_key=key, app=app, titulo=aud["titulo"],
            nota_antes=aud["nota"], nota_depois=aud["nota"],
            problemas=[], status="aprovado",
            resumo_acao="Card já atende ao contrato da esteira." + (f" ({plano_iris})" if eh_iris else ""),
        )
        _fechar_delegacao_resolvida_em_n1(key, "Card já atende ao contrato da esteira.")
        if eh_iris:
            ja_res = any("[Odisseu] Resultado (🌈 Íris):" in c for c in comentarios_txt) or card_iris_atual.get("odisseu_status") == "pronto_esteira"
            _comentar_e_mover_iris(
                jira,
                key,
                comentario=None if ja_res else (
                    f"🧭 [Odisseu] Resultado (🌈 Íris): card validado ({aud['nota']}/100) "
                    f"e liberado no topo da fila para execução na app '{app or '?'}'."
                ),
                novo_status="Em andamento",
            )
            _sync_iris(issue, app=app, odisseu_status="pronto_esteira", nota_odisseu=aud["nota"], plano=plano_iris, ordem_fila=ordem_fila, dec_zeus=dec_zeus)
        return {"key": key, "status": "aprovado", "nota": aud["nota"], "iris": eh_iris}

    # Caso 2: Sem app/pasta conhecida -> delega direto ao N2 (não há como inferir arquivos reais)
    if not app or not aud["pasta"]:
        motivo = "; ".join(aud["problemas"])
        d = _obter_ou_criar_delegacao(
            alvo=key,
            titulo=f"Definir app/spec do card {key}: {aud['titulo'][:80]}",
            acao_pedida=f"Adicionar label da app e completar contrato do card ({motivo}).",
            contexto=f"Card: {key} — {aud['titulo']}\nDescrição atual:\n{(aud['descricao'] or '')[:800]}",
            prioridade="alta",
            app=app,
        )
        _marcar_passo("delegado", key, f"Delegado ao N2 ({d['delegacao_id']}): {motivo[:120]}")
        _salvar_card(
            card_key=key, app=app, titulo=aud["titulo"],
            nota_antes=aud["nota"], nota_depois=aud["nota"],
            problemas=aud["problemas"], status="delegado",
            resumo_acao=f"Delegado ao N2: {motivo[:250]}",
            delegacao_id=d["delegacao_id"],
        )
        if eh_iris:
            _comentar_e_mover_iris(
                jira,
                key,
                comentario=f"🧭 [Odisseu] Resultado (🌈 Íris): card escalado ao agente N2 ({d['delegacao_id']}) por pendência de contrato: {motivo[:300]}",
                novo_status="Em análise",
            )
            _sync_iris(issue, app=app, odisseu_status="delegado", nota_odisseu=aud["nota"], plano=plano_iris, ordem_fila=ordem_fila, dec_zeus=dec_zeus)
        return {"key": key, "status": "delegado", "delegacao_id": d["delegacao_id"], "motivo": motivo, "iris": eh_iris}

    # Caso 3: Só faltava a label da app (conteúdo já tem nota >= 80 e só 1 problema de label!)
    if aud["label_app_falta"] and len(aud["problemas"]) == 1:
        try:
            if jira is None:
                jira = sdlc_agente._jira()
            labels_add = [f"sdlc/{app}/pronto-para-ia", iris.LABEL_PRIORIDADE] if eh_iris else [app]
            labels_add = [lb for lb in labels_add if lb not in [str(x).lower() for x in aud["labels"]]]
            desc_c3 = _garantir_links_preservados(aud["descricao"], urls_orig, linhas_orig)
            jira.atualizar_card(key, desc_c3, add_labels=labels_add)
            _marcar_passo("ajustado", key, f"Label(s) adicionada(s) automaticamente ao card ({', '.join(labels_add) or app})")
            resumo_c3 = f"Adicionada label '{', '.join(labels_add) or app}' faltante (conteúdo já estava pronto)."
            _salvar_card(
                card_key=key, app=app, titulo=aud["titulo"],
                nota_antes=aud["nota"], nota_depois=100,
                problemas=aud["problemas"], status="ajustado",
                resumo_acao=resumo_c3,
            )
            _fechar_delegacao_resolvida_em_n1(key, resumo_c3)
            audit.record("odisseu", "card_ajustado", app=_app_valida_fk(app), target=key, status="ok")
            if eh_iris:
                _comentar_e_mover_iris(
                    jira,
                    key,
                    comentario=f"🧭 [Odisseu] Resultado (🌈 Íris): card ajustado com label de execução e enviado ao topo da esteira.",
                    novo_status="Em andamento",
                )
                _sync_iris(issue, app=app, odisseu_status="pronto_esteira", nota_odisseu=100, plano=plano_iris, ordem_fila=ordem_fila, dec_zeus=dec_zeus)
            return {"key": key, "status": "ajustado", "nota_depois": 100, "iris": eh_iris}
        except Exception as e:
            log.warning("Odisseu erro ao adicionar label em %s: %s", key, e)

    # Caso 4: Pede à LLM local (pela fila de IA) para reescrever o card com contexto real do repositório (1 retry se falhar no portão)
    pasta = Path(aud["pasta"])
    lista_arquivos = _contexto_repo(pasta, aud["titulo"], aud["descricao"])
    m_pref = _modelo_da_vez()
    prio_llm = PRIORIDADE_IRIS if eh_iris else None
    feedback_anterior = ""
    resp: dict = {}
    dados: dict = {}
    conseguiu = False
    desc_nova = ""
    resumo_llm = "Card padronizado no molde SDD."
    motivo_del = ""
    re_aud = None
    faltando_urls: list[str] = []

    for tentativa_llm in (1, 2):
        if tentativa_llm == 1:
            _marcar_passo("fila_ia", key, f"Enviado à fila de IA (P{prio_llm or PRIORIDADE}) · {m_pref} para refinar card", modelo=m_pref)
        resp = _chamar_pedir(
            pedir,
            _prompt_ajuste(aud, lista_arquivos, feedback_anterior=feedback_anterior),
            f"refinar {key}",
            prioridade=prio_llm,
        )
        if not resp.get("ok"):
            break

        dados_raw = atlas._extrair_json(resp.get("response", ""))
        dados = dados_raw if isinstance(dados_raw, dict) else {}
        conseguiu = bool(dados.get("conseguiu"))
        desc_nova = _TEXTO_VAZADO_PROMPT.sub("", str(dados.get("descricao_nova") or "")).strip()
        resumo_llm = str(dados.get("resumo") or "Card padronizado no molde SDD.").strip()
        motivo_del = str(dados.get("motivo_delegacao") or "").strip()

        # LLM respondeu JSON válido dizendo explicitamente que o pedido é vago -> não desperdiça retry
        if dados and not conseguiu:
            re_aud = None
            faltando_urls = []
            break

        # Portão de validação pós-LLM (não confia cegamente na LLM!)
        re_aud = None
        if conseguiu and desc_nova:
            desc_nova = _garantir_links_preservados(desc_nova, urls_orig, linhas_orig)
            extra_simul = [f"sdlc/{app}/pronto-para-ia", iris.LABEL_PRIORIDADE] if eh_iris else [app, "sdlc", "pronto-para-ia"]
            issue_simul = {
                "key": key,
                "fields": {
                    "summary": aud["titulo"],
                    "labels": list(set(aud["labels"] + extra_simul)),
                    "parent": f_issue.get("parent"),
                    "description": desc_nova,
                },
            }
            re_aud = auditar_card(issue_simul)
            troca = odisseu_portao.troca_indevida(pasta, aud["descricao"] or "", desc_nova)
            if troca:
                re_aud["pronto"] = False
                re_aud["problemas"].append(troca)

        faltando_urls = [u for u in urls_orig if not _url_presente(u, desc_nova)]
        if conseguiu and re_aud and re_aud["pronto"] and not faltando_urls:
            break

        if tentativa_llm == 1:
            if not dados:
                feedback_anterior = (
                    "Sua resposta anterior não era um objeto JSON válido. "
                    "Responda SOMENTE um JSON válido com conseguiu, resumo e descricao_nova."
                )
            else:
                erros_fb: list[str] = []
                if not desc_nova:
                    erros_fb.append("descricao_nova veio vazia")
                if re_aud and re_aud.get("problemas"):
                    erros_fb.extend(re_aud["problemas"])
                if faltando_urls:
                    erros_fb.append("URLs originais removidas: " + ", ".join(faltando_urls))
                feedback_anterior = "; ".join(erros_fb) or "resposta fora do padrão SDD exigido"
            _marcar_passo("fila_ia", key, f"Retry 2/2 ({m_pref}) corrigindo: {feedback_anterior[:140]}", modelo=m_pref)

    if resp.get("adiado"):
        _marcar_passo("adiado", key, "Fila cheia: o card fica para a próxima rodada", modelo=resp.get("model"))
        return {"key": key, "status": "adiado", "iris": eh_iris}

    if not resp.get("ok"):
        motivo = f"Fila de IA falhou ao refinar {key}: {resp.get('error', '?')}"
        try:
            from . import prometeu
            prometeu.provocar_arma("odisseu", f"falha ao refinar {key}: {resp.get('error', '?')}", modelo_atual=resp.get("model"))
        except Exception:
            pass
        d = _obter_ou_criar_delegacao(
            alvo=key,
            titulo=f"Refinar card {key} para a esteira",
            acao_pedida=f"Corrigir problemas do card: {'; '.join(aud['problemas'])}",
            contexto=f"Erro da LLM local: {motivo}\nDescrição atual:\n{(aud['descricao'] or '')[:800]}",
            prioridade="alta" if eh_iris else "media",
            app=app,
        )
        _salvar_card(
            card_key=key, app=app, titulo=aud["titulo"],
            nota_antes=aud["nota"], nota_depois=aud["nota"],
            problemas=aud["problemas"], status="delegado",
            resumo_acao=f"Delegado ao N2 após falha na fila: {resp.get('error', '?')[:200]}",
            modelo=resp.get("model"), task_id=resp.get("task_id"), delegacao_id=d["delegacao_id"],
        )
        if eh_iris:
            _comentar_e_mover_iris(
                jira,
                key,
                comentario=f"🧭 [Odisseu] Resultado (🌈 Íris): card escalado ao N2 ({d['delegacao_id']}) após falha da fila local: {motivo[:250]}",
                novo_status="Em análise",
            )
            _sync_iris(issue, app=app, odisseu_status="delegado", nota_odisseu=aud["nota"], plano=plano_iris, ordem_fila=ordem_fila, dec_zeus=dec_zeus)
        return {"key": key, "status": "delegado", "delegacao_id": d["delegacao_id"], "iris": eh_iris}

    if conseguiu and re_aud and re_aud["pronto"] and not faltando_urls:
        try:
            if jira is None:
                jira = sdlc_agente._jira()
            alvo_labels = (f"sdlc/{app}/pronto-para-ia", iris.LABEL_PRIORIDADE) if eh_iris else (app, "sdlc", "pronto-para-ia")
            add_labels = [lb for lb in alvo_labels if lb not in [str(x).lower() for x in aud["labels"]]]
            fatias = []
            if odisseu_fatias.pode_fatiar(aud["labels"]):
                fatias = odisseu_fatias.restantes(aud["descricao"] or "", desc_nova)
            epico = str((f_issue.get("parent") or {}).get("key") or aud["manifest"].get("jira_epic") or "")
            if fatias and epico:
                add_labels.append(odisseu_fatias.LABEL_FATIADO)   # antes de criar: refazer o card não duplica fatia
            desc_nova = _com_a_arma_da_habilidade(desc_nova)      # quebra pelo placar do Prometeu
            jira.atualizar_card(key, desc_nova, add_labels=add_labels)
            if fatias and epico:
                odisseu_fatias.criar(jira, key=key, app=app, epico=epico, titulo=aud["titulo"],
                                     desc_original=aud["descricao"] or "", fatias=fatias)
            jira.comentar(
                key,
                f"🧭 [Odisseu] {'Resultado (🌈 Íris): c' if eh_iris else 'C'}ard ajustado para o padrão da esteira "
                f"(nota {aud['nota']} → {re_aud['nota']}/100).\n"
                f"Resumo: {resumo_llm}",
            )
            if eh_iris and hasattr(jira, "mover"):
                try:
                    jira.mover(key, "Em andamento")
                except Exception as e:
                    log.warning("Odisseu erro ao mover %s para Em andamento: %s", key, e)
            _marcar_passo("ajustado", key, f"Card atualizado no Jira ({aud['nota']} → {re_aud['nota']}/100)", modelo=resp.get("model"))
            _salvar_card(
                card_key=key, app=app, titulo=aud["titulo"],
                nota_antes=aud["nota"], nota_depois=re_aud["nota"],
                problemas=aud["problemas"], status="ajustado",
                resumo_acao=resumo_llm, modelo=resp.get("model"), task_id=resp.get("task_id"),
            )
            _fechar_delegacao_resolvida_em_n1(key, resumo_llm)
            audit.record("odisseu", "card_ajustado", app=_app_valida_fk(app), target=key, status="ok")
            _sync_iris(issue, app=app, odisseu_status="pronto_esteira", nota_odisseu=re_aud["nota"], plano=plano_iris, ordem_fila=ordem_fila, dec_zeus=dec_zeus)
            return {"key": key, "status": "ajustado", "nota_antes": aud["nota"], "nota_depois": re_aud["nota"], "modelo": resp.get("model"), "iris": eh_iris}
        except Exception as e:
            motivo_del = f"Falha ao gravar atualização no Jira: {str(e)[:200]}"

    # Não conseguiu sozinho ou não passou no portão pós-LLM -> delega para o N2!
    problemas_pos = re_aud["problemas"] if re_aud else aud["problemas"]
    motivo_final = motivo_del or f"Reescrita da LLM local não atingiu o padrão ({'; '.join(problemas_pos[:3])})"
    d = _obter_ou_criar_delegacao(
        alvo=key,
        titulo=f"Refinar card {key} ({app}): {aud['titulo'][:80]}",
        acao_pedida=f"Ajustar o card {key} no Jira para o padrão SDD. Pendências: {'; '.join(problemas_pos)}. {motivo_final}",
        contexto=f"Descrição original:\n{(aud['descricao'] or '')[:800]}\nArquivos no repo:\n{lista_arquivos[:500]}",
        prioridade="alta",
        app=app,
    )
    try:
        if jira is None:
            jira = sdlc_agente._jira()
        jira.comentar(key, f"🧭 [Odisseu] Card incompleto para a esteira ({aud['nota']}/100). Delegado ao agente N2 ({d['delegacao_id']}): {motivo_final[:400]}")
        if eh_iris and hasattr(jira, "mover"):
            jira.mover(key, "Em análise")
    except Exception:
        pass
    _marcar_passo("delegado", key, f"Delegado ao N2 ({d['delegacao_id']}): {motivo_final[:120]}", modelo=resp.get("model"))
    _salvar_card(
        card_key=key, app=app, titulo=aud["titulo"],
        nota_antes=aud["nota"], nota_depois=re_aud["nota"] if re_aud else aud["nota"],
        problemas=problemas_pos, status="delegado",
        resumo_acao=f"Delegado ao N2: {motivo_final[:300]}",
        modelo=resp.get("model"), task_id=resp.get("task_id"), delegacao_id=d["delegacao_id"],
    )
    _sync_iris(issue, app=app, odisseu_status="delegado", nota_odisseu=re_aud["nota"] if re_aud else aud["nota"], plano=plano_iris, ordem_fila=ordem_fila, dec_zeus=dec_zeus)
    audit.record("odisseu", "card_delegado", app=_app_valida_fk(app), target=key, status="ok")
    return {"key": key, "status": "delegado", "delegacao_id": d["delegacao_id"], "motivo": motivo_final, "iris": eh_iris}


def _coletar_issues_iris(jira, issues_normais: list[dict]) -> list[dict]:
    """Varre o Jira por `iris/prioridade-total`, registra épicos guarda-chuva e ordena os cards no topo."""
    buscar_fn = getattr(jira, "buscar_todos", None) or jira.buscar
    extras: list[dict] = []
    try:
        extras = buscar_fn(JQL_IRIS) or []
    except Exception as e:
        log.warning("Odisseu erro ao varrer cards da Íris: %s", e)
    try:
        epicos = buscar_fn(JQL_IRIS_EPICOS) or []
    except Exception:
        epicos = []

    epico_keys: set[str] = {iris.EPICO_PADRAO}
    for ep in [*epicos, *extras, *issues_normais]:
        if iris.eh_epico_iris(ep) and iris.eh_card_iris(ep):
            ek = str(ep.get("key") or "").upper()
            if ek:
                epico_keys.add(ek)
            try:
                ef = ep.get("fields") or {}
                iris.registrar_card(
                    card_key=str(ep.get("key") or iris.EPICO_PADRAO),
                    app=None,
                    titulo=str(ef.get("summary") or ""),
                    labels=list(ef.get("labels") or []),
                    eh_epico=True,
                    status_jira=str((ef.get("status") or {}).get("name") or "Tarefas pendentes"),
                    ordem_fila=0,
                    zeus_decisao="aprovado",
                    zeus_motivo="Épico guarda-chuva da Íris",
                    odisseu_status="guarda_chuva",
                    criado_jira_em=ef.get("created"),
                )
            except Exception:
                pass

    mapa: dict[str, dict] = {}
    for it in [*extras, *issues_normais]:
        if iris.eh_card_iris(it, epico_keys) and not iris.eh_epico_iris(it):
            k = it.get("key")
            if k and k not in mapa:
                mapa[k] = it
    return iris.ordenar_cards_iris(list(mapa.values()))


def _iris_precisa_processar(issue: dict, *, ja_processados: dict[str, float], iris_mapa: dict[str, dict], forcar: bool) -> bool:
    """Garante que nenhum card da Íris fique >1 ciclo sem comentário de assumido ou rebaixamento do Zeus."""
    key = issue.get("key") or ""
    if forcar or not key:
        return True
    if key not in ja_processados:
        return True
    row = iris_mapa.get(key) or {}
    if not row:
        return True
    if row.get("zeus_decisao") == "rebaixado":
        return True
    if not row.get("comentario_assumido") and not row.get("comentario_rebaixado"):
        return True
    return False


def _parado(issue: dict) -> bool:
    """Card tirado da fila de propósito: refinar devolveria a label de execução."""
    return any(str(lb).lower().startswith(LABEL_PARADO) for lb in (issue.get("fields") or {}).get("labels") or [])


def _habilidade(desc: str) -> str:
    """Que tipo de código o card pede, nos mesmos nomes da prova do Prometeu (arena_provas.HABILIDADES)."""
    achado = re.search(r"^Arquivos:(.*)$", desc, re.M)
    arquivos = [a.strip() for a in (achado.group(1) if achado else "").split(",") if a.strip()]
    principais = [a for a in arquivos if not Path(a.split()[0]).name.startswith("test_")]
    if arquivos and not principais:
        return "escrever_teste"
    if any("(novo)" in a for a in principais):
        return "funcao_nova"
    pedido = " ".join(re.findall(r"^(?:Pedido|O QUE):(.*)$", desc, re.M)).lower()
    for habilidade, pistas in (("validar_e_levantar_erro", r"valid|rejeit|recus|valueerror|levant"),
                               ("corrigir_defeito", r"corrig|consert|bug|defeito|quebr|falh"),
                               ("acrescentar_em_arquivo", r"acrescent|adicion|inclu")):
        if re.search(pistas, pedido):
            return habilidade
    return "trocar_trecho"


def _com_a_arma_da_habilidade(desc: str) -> str:
    """Troca a linha `Modelo:` por quem mais acerta aquele tipo de trabalho, entre os instalados e não banidos.

    Sem prova daquilo, o card fica como o modelo de linguagem escreveu (a esteira usa a escada de sempre).
    """
    habilidade = _habilidade(desc)
    placar = arena_prometeu.placar_habilidades()
    banidos = {m["model"] for m in tartaro.modelos_no_tartaro()}
    notas = []
    for modelo in atlas._modelos_instalados_fila() if placar else []:
        nota = (placar.get(modelo) or {}).get(habilidade)
        if modelo not in banidos and nota and nota["acertos"]:
            geral = sum(n["acertos"] for n in placar[modelo].values())
            notas.append((nota["acertos"] / nota["total"], geral, modelo))
    if not notas:
        return desc
    return re.sub(r"^Modelo:.*$", lambda _: f"Modelo: {max(notas)[2]}", desc, count=1, flags=re.M)


def _falta_a_marca(issue: dict, row: dict) -> bool:
    """Card na fila da esteira, aprovado antes de existir a marca do formato novo: o Atlas não o pega sem ela."""
    campos = issue.get("fields") or {}
    labels = campos.get("labels") or []
    return (row.get("status") in ("aprovado", "ajustado") and "pronto-para-ia" in labels
            and "formato-novo" not in labels
            and ((campos.get("status") or {}).get("statusCategory") or {}).get("key") != "indeterminate")


def rodar_ciclo(
    *,
    max_cards: int = MAX_POR_RODADA,
    jira=None,
    pedir: Callable[..., dict] = pedir_llm,
    forcar: bool = False,
) -> dict:
    """Varre a Íris (`iris/prioridade-total`) no topo da fila e depois audita/refina o backlog normal."""
    if not _lock.acquire(blocking=False):
        return {"ok": False, "motivo": "odisseu já está em execução"}
    inicio = time.time()
    try:
        _marcar_passo("buscando_jira", "jira", "Varrendo cards da Íris (`iris/prioridade-total`) e backlog aberto no Jira...", progresso="0/0")
        if jira is None:
            jira = sdlc_agente._jira()
        buscar_fn = getattr(jira, "buscar_todos", None) or jira.buscar
        issues = buscar_fn(JQL_ENTRADA) or []
        iris_issues = _coletar_issues_iris(jira, issues)
        iris_keys = {it.get("key") for it in iris_issues if it.get("key")}
        iris_fila_ordem = [it.get("key") for it in iris_issues if it.get("key")]

        rows_odisseu = db.query(
            "SELECT card_key, status, modelo, resumo_acao, problemas, tentativas, atualizado_em "
            "FROM odisseu_cards WHERE status IN ('aprovado', 'ajustado', 'delegado', 'rebaixado_zeus')"
        )
        odisseu_mapa = {r["card_key"]: r for r in rows_odisseu}
        ja_processados = {
            r["card_key"]: float(r.get("atualizado_em") or 0)
            for r in rows_odisseu
        }
        modelo_atual, _ = _arma_odisseu()
        try:
            iris._tabela()
            iris_mapa = {r["card_key"]: r for r in db.query("SELECT * FROM iris_cards")}
        except Exception:
            iris_mapa = {}

        falhas = odisseu_fatias.falhas_da_esteira()
        abertos = {it.get("key") for it in issues}
        pendentes_iris = [
            it for it in iris_issues
            if _iris_precisa_processar(it, ja_processados=ja_processados, iris_mapa=iris_mapa, forcar=forcar)
            or _devolvido_pela_esteira(it, odisseu_mapa.get(it.get("key")) or {}, falhas.get(it.get("key")))
        ]
        pendentes_normais = [
            it for it in issues
            if it.get("key") not in iris_keys
            and not iris.eh_epico_iris(it)
            and (forcar or it.get("key") not in ja_processados)
        ]
        reprocessaveis = [] if forcar else [
            it for it in issues
            if it.get("key") not in iris_keys
            and not iris.eh_epico_iris(it)
            and it.get("key") in odisseu_mapa
            and (_elegivel_reprocessar_delegado(odisseu_mapa[it["key"]], modelo_atual)
                 or _falta_a_marca(it, odisseu_mapa[it["key"]])
                 or _devolvido_pela_esteira(it, odisseu_mapa[it["key"]], falhas.get(it["key"])))
        ]
        pendentes_iris, pendentes_normais, reprocessaveis = (
            [it for it in grupo if not _parado(it) and not odisseu_fatias.espera_outra(it, abertos)]
            for grupo in (pendentes_iris, pendentes_normais, reprocessaveis)
        )
        n_normais = max(0, max_cards - len(pendentes_iris))
        candidatos_normais = pendentes_normais + reprocessaveis
        lote = pendentes_iris + candidatos_normais[:n_normais]
        pendentes = pendentes_iris + candidatos_normais

        if issues or iris_issues:
            faixa = f"{issues[0].get('key', '?')}..{issues[-1].get('key', '?')}" if issues else "0 normais"
            _marcar_passo(
                "buscando_jira",
                "jira",
                f"{len(iris_issues)} card(s) 🌈 Íris na frente ({', '.join(iris_fila_ordem[:4]) or '—'}) · "
                f"{len(issues)} abertos ({faixa}) · lote {len(lote)}",
                progresso=f"0/{len(lote)}",
            )

        resultados = []
        ordem_iris_map = {k: idx + 1 for idx, k in enumerate(iris_fila_ordem)}
        for idx, issue in enumerate(lote, 1):
            if resultados and (time.time() - inicio > MAX_RODADA_S or resultados[-1].get("status") == "adiado"):
                break          # pedido novo não espera o lote antigo inteiro
            key = issue.get("key", "?")
            prefixo = "🌈 Íris P1" if key in iris_keys else "Auditando"
            _marcar_passo("auditando", key, f"{prefixo} {idx}/{len(lote)}: {key}", progresso=f"{idx}/{len(lote)}")
            row = odisseu_mapa.get(key) or {}
            falha = falhas.get(key) if _devolvido_pela_esteira(issue, row, falhas.get(key)) else None
            if key in iris_keys:
                resultados.append(processar_card(issue, jira=jira, pedir=pedir, ordem_fila=ordem_iris_map.get(key, 1), falha=falha))
            else:
                resultados.append(processar_card(issue, jira=jira, pedir=pedir, falha=falha))

        fim = time.time()
        resumo_fim = (
            f"Ciclo concluído em {round(fim - inicio, 1)}s · "
            f"{len(iris_fila_ordem)} Íris topo · {len(resultados)} card(s) avaliados ({len(pendentes) - len(resultados)} restantes)"
        )
        _marcar_passo("ocioso", "", resumo_fim, progresso=f"{len(resultados)}/{len(lote)}")
        est = db.kv_get(KV_ESTADO) or {}
        est.update({
            "ultima_rodada": fim,
            "duracao_s": round(fim - inicio, 1),
            "total_jira": len(issues),
            "pendentes_jira": len(pendentes),
            "iris_fila_ordem": iris_fila_ordem,
            "iris_total": len(iris_fila_ordem),
        })
        db.kv_set(KV_ESTADO, est)
        return {"ok": True, "estado": est, "iris_fila_ordem": iris_fila_ordem, "resultados": resultados}
    except Exception as e:
        _marcar_passo("erro", "jira", f"Erro no ciclo do Odisseu: {str(e)[:200]}")
        audit.record("odisseu", "ciclo_erro", status="erro", error=str(e)[:200])
        return {"ok": False, "error": str(e)[:300]}
    finally:
        _lock.release()


def reavaliar_card(card_key: str) -> dict:
    """Remove status anterior para o Odisseu reavaliar o card no próximo ciclo (ou agora)."""
    db.execute("DELETE FROM odisseu_cards WHERE card_key=?", (card_key,))
    return {"ok": True, "card_key": card_key}


def _fila_ao_vivo() -> dict:
    agora = time.time()
    try:
        q = ai_queue.get_queue()
        with q._lock:
            ativo_t = q._active
            fila = list(q._heap)
        av = q.ao_vivo()
    except Exception:
        return {"status": "livre", "mensagem": "Sem tarefa ativa na fila de IA"}

    if ativo_t and ativo_t.category == CATEGORIA:
        segs = round(max(0.0, agora - (ativo_t.started_at or ativo_t.created_at)), 1)
        tail = (av or {}).get("tail", "") if av and av.get("task_id") == ativo_t.task_id else ""
        chars = int((av or {}).get("chars", 0)) if av and av.get("task_id") == ativo_t.task_id else 0
        return {
            "status": "gerando_llm", "task_id": ativo_t.task_id, "model": ativo_t.model,
            "priority": ativo_t.priority, "title": ativo_t.title, "segundos": segs,
            "chars": chars, "tail": tail[-600:],
            "mensagem": f"Refinando card em {ativo_t.model} (P{ativo_t.priority}) há {segs}s · {chars} chars",
        }
    na_fila = [t for t in fila if t.category == CATEGORIA and t.status == "queued"]
    if na_fila:
        t = sorted(na_fila, key=lambda x: (x.priority, x.seq))[0]
        espera = round(max(0.0, agora - t.created_at), 1)
        return {
            "status": "na_fila", "task_id": t.task_id, "model": t.model,
            "priority": t.priority, "title": t.title, "segundos": espera,
            "mensagem": f"Na fila P{t.priority} há {espera}s ({t.title})",
        }
    return {"status": "livre", "mensagem": "Sem tarefa ativa na fila de IA neste instante"}


def metricas_controle() -> dict:
    """Mesmas métricas de eficácia: Solução do Odisseu (%), Delegação → N2 (%) e % Solução do N2."""
    cards = db.query("SELECT card_key, status, delegacao_id FROM odisseu_cards")
    dels = db.query("SELECT delegacao_id, status FROM atlas_delegacoes WHERE origem = 'odisseu'")

    total = len(cards)
    aprovados = sum(1 for c in cards if c.get("status") == "aprovado")
    ajustados_sozinho = sum(1 for c in cards if c.get("status") == "ajustado" and not c.get("delegacao_id"))
    delegados = sum(1 for c in cards if c.get("delegacao_id") or c.get("status") == "delegado")
    erros = sum(1 for c in cards if c.get("status") == "erro")
    precisaram_ajuste = ajustados_sozinho + delegados + erros

    n2_total = len(dels)
    n2_concluidas = sum(1 for d in dels if d.get("status") == "concluida")
    n2_pendentes = sum(1 for d in dels if d.get("status") in ("pendente", "em_andamento"))

    prontos_total = aprovados + sum(1 for c in cards if c.get("status") == "ajustado")
    return {
        "cards_inspecionados": total,
        "cards_ja_prontos": aprovados,
        "precisaram_ajuste": precisaram_ajuste,
        "ajustados_sozinho": ajustados_sozinho,
        "delegados": delegados,
        "solucao_odisseu_pct": round(ajustados_sozinho / precisaram_ajuste * 100, 1) if precisaram_ajuste else None,
        "delegacao_n2_pct": round(delegados / precisaram_ajuste * 100, 1) if precisaram_ajuste else None,
        "n2_total": n2_total,
        "n2_concluidas": n2_concluidas,
        "n2_pendentes": n2_pendentes,
        "solucao_n2_pct": round(n2_concluidas / n2_total * 100, 1) if n2_total else None,
        "prontidao_geral_pct": round(prontos_total / total * 100, 1) if total else None,
    }


def slos_agente(mc: dict | None = None) -> dict:
    """4 métricas (SLOs) sob responsabilidade do Odisseu (qualidade de entrada Jira → Esteira)."""
    from . import panteao
    m = mc or metricas_controle()
    cards = db.query("SELECT nota_depois, status FROM odisseu_cards")
    notas = [int(c.get("nota_depois") or 0) for c in cards if c.get("nota_depois") is not None]
    nota_med = round(sum(notas) / len(notas), 1) if notas else 100.0
    erros_aud = sum(1 for c in cards if c.get("status") == "erro")
    pront = m.get("prontidao_geral_pct")
    sol = m.get("solucao_odisseu_pct")
    slos = [
        panteao.slo("prontidao_cards", "Prontidão dos Cards", pront if pront is not None else 100.0, "%", ">= 80%",
                    pront is None or pront >= 80.0, critica=(pront is not None and pront < 50.0),
                    detalhe=f"{m['cards_inspecionados']} inspecionados"),
        panteao.slo("ajuste_n1", "Ajuste Sozinho (N1)", sol if sol is not None else 100.0, "%", ">= 60%",
                    sol is None or sol >= 60.0, critica=(sol is not None and sol < 30.0),
                    detalhe=f"{m['ajustados_sozinho']}/{m['precisaram_ajuste']} ajustados"),
        panteao.slo("nota_media_pos", "Nota Média Pós-Auditoria", nota_med, "/100", ">= 85",
                    nota_med >= 85.0, critica=(nota_med < 70.0), detalhe=f"amostra={len(notas)}"),
        panteao.slo("erros_auditoria", "Erros de Auditoria", erros_aud, "", "= 0",
                    erros_aud == 0, critica=(erros_aud >= 3), detalhe="cards com falha ao auditar"),
    ]
    return panteao.avaliar_slos(slos)


def estado_completo() -> dict:
    est = db.kv_get(KV_ESTADO) or {}
    est.setdefault("etapa", "ocioso")
    est["pausado"] = pausado()
    est["prioridade"] = PRIORIDADE
    est.setdefault("modelo", atlas.modelo_preferido())
    est["worker_ativo"] = bool(_worker is not None and _worker.is_alive())

    cards = db.query("SELECT * FROM odisseu_cards ORDER BY atualizado_em DESC LIMIT 50")
    delegacoes = atlas.listar_delegacoes(limit=30, origem="odisseu")
    tarefas_fila = db.query(
        "SELECT task_id, model, priority, status, title, created_at, started_at, finished_at "
        "FROM ai_tasks WHERE category = ? ORDER BY created_at DESC LIMIT 20",
        (CATEGORIA,),
    )
    mc = metricas_controle()
    av = slos_agente(mc)
    return {
        "estado": est,
        "metricas": mc,
        "slos": av["slos"],
        "nota_slos_pct": av["nota_slos_pct"],
        "cards": cards,
        "delegacoes": delegacoes,
        "tarefas_fila": tarefas_fila,
        "ao_vivo": _fila_ao_vivo(),
        "passos": list(reversed((db.kv_get(KV_PASSOS) or [])[-25:])),
    }


def start_worker(intervalo: int = INTERVALO_PADRAO) -> threading.Thread | None:
    global _worker
    if not ativo():
        return None
    if _worker is not None and _worker.is_alive():
        return _worker

    def _laco():
        time.sleep(25)  # dá respiro inicial para Cérbero e fila estabilizarem
        while True:
            try:
                if not pausado():
                    rodar_ciclo()
            except Exception as e:
                log.warning("Odisseu erro no ciclo: %s", e, exc_info=True)
                audit.record("odisseu", "ciclo_erro", status="erro", error=str(e)[:300])
            time.sleep(max(60, int(intervalo)))

    _worker = threading.Thread(target=_laco, name="odisseu-agente", daemon=True)
    _worker.start()
    return _worker
