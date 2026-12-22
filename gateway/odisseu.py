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

from . import ai_queue, atlas, audit, config, db, iris, registry, sdlc, sdlc_agente, zeus

log = logging.getLogger("gateway.odisseu")

CATEGORIA = "odisseu"
PRIORIDADE = int(os.environ.get("ODISSEU_PRIORIDADE", "2"))  # P2: alta, sem atropelar P0 (Atlas/Copa) nem P1 (Vídeos)
PRIORIDADE_IRIS = 1  # cards da Íris (`iris/prioridade-total`) furam fila na P1
INTERVALO_PADRAO = int(os.environ.get("ODISSEU_INTERVALO", "60"))
MAX_POR_RODADA = int(os.environ.get("ODISSEU_MAX_POR_RODADA", "15"))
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
    for lb in labels or []:
        lb_low = str(lb).strip().lower()
        if lb_low in apps:
            return lb_low, apps[lb_low]
    for lb in labels or []:
        app_lbl = sdlc.extrair_app_label(str(lb))
        if app_lbl and app_lbl in apps:
            return app_lbl, apps[app_lbl]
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


def _limpar_url(raw: str) -> str:
    u = str(raw or "").strip()
    while u and (u[-1] in ".,;:!?" or (u.endswith(")") and u.count(")") > u.count("("))):
        u = u[:-1]
    return u


def _urls_em_adf(no) -> list[str]:
    """Coleta URLs diretamente de nós ADF (`inlineCard`/`blockCard`/`embedCard` e `marks` `link`)."""
    out: list[str] = []
    if isinstance(no, list):
        for x in no:
            out.extend(_urls_em_adf(x))
    elif isinstance(no, dict):
        u_attr = (no.get("attrs") or {}).get("url")
        if u_attr and str(u_attr).startswith(("http://", "https://")):
            out.append(_limpar_url(str(u_attr)))
        for mark in no.get("marks") or ():
            if isinstance(mark, dict) and mark.get("type") == "link":
                href = (mark.get("attrs") or {}).get("href")
                if href and str(href).startswith(("http://", "https://")):
                    out.append(_limpar_url(str(href)))
        if isinstance(no.get("text"), str):
            out.extend(_limpar_url(m.group(0)) for m in _URL_RE.finditer(no["text"]))
        if "content" in no:
            out.extend(_urls_em_adf(no["content"]))
    elif isinstance(no, str):
        out.extend(_limpar_url(m.group(0)) for m in _URL_RE.finditer(no))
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
    for m in _URL_RE.finditer(desc_txt or ""):
        _add_url(m.group(0))

    linhas_ctx: list[str] = []
    urls_com_linha: set[str] = set()
    for linha in (desc_txt or "").splitlines():
        ls = re.sub(r"^[>\s•\-]+", "", linha.strip())
        ls = re.sub(r"^\*+([^*\n:]+:)\*+\s*", r"\1 ", ls).lstrip("* ").strip()
        ls = re.sub(r"\[((?:https?://)[^|\]]+)\|[^\]]*\]", r"\1", ls)
        ls = re.sub(r"\[([^|\]]+)\|(https?://[^|\]]+)\]", r"\1 (\2)", ls)
        achadas = [_limpar_url(x.group(0)) for x in _URL_RE.finditer(ls)]
        achadas = [x for x in achadas if x]
        if achadas and len(ls) <= 320:
            ls_fmt = ls if re.match(r"^(?:origem|v[ií]deo|link|refer[eê]ncia|fonte|url)\s*:", ls, re.I) else f"Origem: {ls}"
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
    faltantes = [u for u in urls_orig if u not in texto]
    if not faltantes:
        return texto

    injetar: list[str] = []
    ja_add: set[str] = set()
    for u in faltantes:
        linha = next((ln for ln in linhas_orig if u in ln), f"Origem: {u}")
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
        elif len(brutos) > 5:
            problemas.append(f"card grande demais ({len(brutos)} arquivos; ideal <= 3)")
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
                    nota += 20
            except ValueError as exc:
                problemas.append(f"sintaxe inválida no comando 'Aceite:' ({exc})")

    # 5. Especificação clara (20 pts)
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
        "campos": {"spec": spec, "aceite": aceite, "arquivos": arquivos_lista},
    }


def _contexto_repo(pasta: Path, titulo: str, descricao: str, limite: int = 28) -> str:
    """Lista arquivos reais do repositório relevantes às palavras do card para evitar alucinação de caminhos."""
    palavras = {
        w.lower() for w in re.findall(r"[a-zA-Z0-9_]{3,}", f"{titulo} {descricao}")
        if w.lower() not in {"com", "para", "que", "uma", "dos", "das", "nao", "não", "por", "como", "este", "esta", "card", "spec", "teste", "testes"}
    }
    todos: list[str] = []
    for p in pasta.rglob("*"):
        try:
            rel = p.relative_to(pasta)
        except ValueError:
            continue
        if any(parte in IGNORAR_DIRS for parte in rel.parts):
            continue
        if p.is_file() and p.suffix in (".py", ".js", ".ts", ".tsx", ".html", ".sh", ".json", ".md", ".yml", ".yaml"):
            todos.append(str(rel))
            if len(todos) >= 600:
                break

    def _score(rel_str: str) -> tuple[int, int, str]:
        low = rel_str.lower()
        hits = sum(1 for w in palavras if w in low)
        eh_py = 1 if low.endswith(".py") else 0
        return (-hits, -eh_py, rel_str)

    todos.sort(key=_score)
    return "\n".join(todos[:limite]) or "(nenhum arquivo listado)"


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


def pedir_llm(
    prompt: str,
    titulo: str,
    modelo: str | None = None,
    timeout: int = 600,
    prioridade: int | None = None,
) -> dict:
    """Chama LLM local pela fila oficial de IA (P2 ou P1 para cards da Íris) usando a arma do Prometeu."""
    prio = PRIORIDADE if prioridade is None else int(prioridade)
    m, options = _arma_odisseu(modelo)
    try:
        from . import playbooks
        prompt_final, _ = playbooks.aplicar_playbook("odisseu", prompt)
    except Exception:
        prompt_final = prompt
    payload = {
        "prompt": prompt_final,
        "options": options,
    }
    titulo_completo = f"Odisseu: {titulo[:80]}"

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
            res = task.future.result(timeout=timeout)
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
            return {"ok": True, "response": texto, "model": m, "task_id": task.task_id, "priority": task.priority}
    except Exception as e:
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


def _prompt_ajuste(aud: dict, lista_arquivos: str) -> str:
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
    return (
        "Você é o Odisseu, refinador de cards do Jira para a esteira SDLC com modelos locais.\n"
        "Reescreva o card abaixo no formato SDD exato para atingir nota 100/100 de primeira.\n"
        "Regras decisivas:\n"
        "1. Use APENAS arquivos reais da lista abaixo em `Arquivos:` (máx. 3 arquivos). Se o card citar um arquivo que ainda não existe (ex.: um teste novo), mantenha-o marcando ` (novo)` ao lado.\n"
        "2. Em `Aceite:`, prefira o comando padrão focado no arquivo de teste do card (sem pipes, `&&` ou redirecionamentos).\n"
        "3. Se o escopo for grande (>3 arquivos), recorte na 1ª fatia executável de 1–3 arquivos.\n"
        "4. TENTE SEMPRE resolver (`conseguiu=true`) usando o título, a descrição e a lista real de arquivos. Só responda `conseguiu=false` se o pedido for totalmente vago sem objetivo identificável.\n"
        "5. NUNCA apague URLs/links originais do card (Instagram, YouTube, GitHub, Drive, docs). Copie cada link original na íntegra na `descricao_nova` (ex.: `Origem: https://...`).\n\n"
        "Responda SOMENTE com um objeto JSON válido (sem ```json):\n"
        "{\n"
        '  "conseguiu": true,\n'
        '  "resumo": "1 frase explicando o que você completou/ajustou",\n'
        '  "descricao_nova": "texto completo do card contendo OBRIGATORIAMENTE:\\n'
        f'Pedido: ...\\n{exemplo_origem}'
        'Spec: card\\nNível: 2\\nArquivos: caminho1.py, tests/test_x.py (novo)\\n'
        f'Aceite: {cmd_teste} tests/test_x.py\\n\\n'
        'O QUE: ...\\nASSINATURA: ...\\nEXEMPLOS: ...\\nCASOS-LIMITE: ...\\nPASSOS: ...\\nNÃO FAÇA: ...",\n'
        '  "motivo_delegacao": ""\n'
        "}\n\n"
        f"CARD: {aud['key']} — {aud['titulo']}\n"
        f"APP: {aud['app']}\n"
        f"COMANDO PADRÃO DE TESTE DA APP: {cmd_teste}\n"
        f"PROBLEMAS ENCONTRADOS:\n- " + "\n- ".join(aud["problemas"]) + "\n"
        f"{bloco_links}\n"
        f"DESCRIÇÃO ATUAL:\n{(aud['descricao'] or '(vazia)')[:1800]}\n\n"
        f"ARQUIVOS REAIS NO REPOSITÓRIO (use apenas estes ou marque ' (novo)'):\n{lista_arquivos}\n"
    )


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


def processar_card(
    issue: dict,
    *,
    jira=None,
    pedir: Callable[..., dict] = pedir_llm,
    ordem_fila: int = 1,
) -> dict:
    """Audita um card; prioriza `iris/prioridade-total` com confirmação do Zeus e ajusta/delega."""
    aud = auditar_card(issue)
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

    # Caso 1: Já está pronto para a esteira!
    if aud["pronto"]:
        _marcar_passo("aprovado", key, f"Card pronto para a esteira (nota {aud['nota']}/100)")
        _salvar_card(
            card_key=key, app=app, titulo=aud["titulo"],
            nota_antes=aud["nota"], nota_depois=aud["nota"],
            problemas=[], status="aprovado",
            resumo_acao="Card já atende ao contrato da esteira." + (f" ({plano_iris})" if eh_iris else ""),
        )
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
        d = atlas.criar_delegacao(
            alvo=key,
            titulo=f"Definir app/spec do card {key}: {aud['titulo'][:80]}",
            acao_pedida=f"Adicionar label da app e completar contrato do card ({motivo}).",
            contexto=f"Card: {key} — {aud['titulo']}\nDescrição atual:\n{(aud['descricao'] or '')[:800]}",
            prioridade="alta",
            app=app,
            origem="odisseu",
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
            _salvar_card(
                card_key=key, app=app, titulo=aud["titulo"],
                nota_antes=aud["nota"], nota_depois=100,
                problemas=aud["problemas"], status="ajustado",
                resumo_acao=f"Adicionada label '{', '.join(labels_add) or app}' faltante (conteúdo já estava pronto).",
            )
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

    # Caso 4: Pede à LLM local (pela fila de IA) para reescrever o card com contexto real do repositório
    pasta = Path(aud["pasta"])
    lista_arquivos = _contexto_repo(pasta, aud["titulo"], aud["descricao"])
    m_pref, _ = _arma_odisseu()
    prio_llm = PRIORIDADE_IRIS if eh_iris else None
    _marcar_passo("fila_ia", key, f"Enviado à fila de IA (P{prio_llm or PRIORIDADE}) · {m_pref} para refinar card", modelo=m_pref)
    resp = _chamar_pedir(pedir, _prompt_ajuste(aud, lista_arquivos), f"refinar {key}", prioridade=prio_llm)

    if not resp.get("ok"):
        motivo = f"Fila de IA falhou ao refinar {key}: {resp.get('error', '?')}"
        try:
            from . import prometeu
            prometeu.provocar_arma("odisseu", f"falha ao refinar {key}: {resp.get('error', '?')}", modelo_atual=resp.get("model"))
        except Exception:
            pass
        d = atlas.criar_delegacao(
            alvo=key,
            titulo=f"Refinar card {key} para a esteira",
            acao_pedida=f"Corrigir problemas do card: {'; '.join(aud['problemas'])}",
            contexto=f"Erro da LLM local: {motivo}\nDescrição atual:\n{(aud['descricao'] or '')[:800]}",
            prioridade="alta" if eh_iris else "media",
            app=app,
            origem="odisseu",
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

    dados = atlas._extrair_json(resp.get("response", ""))
    if not isinstance(dados, dict):
        dados = {}
    conseguiu = bool(dados.get("conseguiu"))
    desc_nova = str(dados.get("descricao_nova") or "").strip()
    resumo_llm = str(dados.get("resumo") or "Card padronizado no molde SDD.").strip()
    motivo_del = str(dados.get("motivo_delegacao") or "").strip()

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

    faltando_urls = [u for u in urls_orig if u not in desc_nova]
    if conseguiu and re_aud and re_aud["pronto"] and not faltando_urls:
        try:
            if jira is None:
                jira = sdlc_agente._jira()
            alvo_labels = (f"sdlc/{app}/pronto-para-ia", iris.LABEL_PRIORIDADE) if eh_iris else (app, "sdlc", "pronto-para-ia")
            add_labels = [lb for lb in alvo_labels if lb not in [str(x).lower() for x in aud["labels"]]]
            jira.atualizar_card(key, desc_nova, add_labels=add_labels)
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
            audit.record("odisseu", "card_ajustado", app=_app_valida_fk(app), target=key, status="ok")
            _sync_iris(issue, app=app, odisseu_status="pronto_esteira", nota_odisseu=re_aud["nota"], plano=plano_iris, ordem_fila=ordem_fila, dec_zeus=dec_zeus)
            return {"key": key, "status": "ajustado", "nota_antes": aud["nota"], "nota_depois": re_aud["nota"], "modelo": resp.get("model"), "iris": eh_iris}
        except Exception as e:
            motivo_del = f"Falha ao gravar atualização no Jira: {str(e)[:200]}"

    # Não conseguiu sozinho ou não passou no portão pós-LLM -> delega para o N2!
    problemas_pos = re_aud["problemas"] if re_aud else aud["problemas"]
    motivo_final = motivo_del or f"Reescrita da LLM local não atingiu o padrão ({'; '.join(problemas_pos[:3])})"
    d = atlas.criar_delegacao(
        alvo=key,
        titulo=f"Refinar card {key} ({app}): {aud['titulo'][:80]}",
        acao_pedida=f"Ajustar o card {key} no Jira para o padrão SDD. Pendências: {'; '.join(problemas_pos)}. {motivo_final}",
        contexto=f"Descrição original:\n{(aud['descricao'] or '')[:800]}\nArquivos no repo:\n{lista_arquivos[:500]}",
        prioridade="alta",
        app=app,
        origem="odisseu",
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

        ja_processados = {
            r["card_key"]: float(r.get("atualizado_em") or 0)
            for r in db.query("SELECT card_key, atualizado_em FROM odisseu_cards WHERE status IN ('aprovado', 'ajustado', 'delegado', 'rebaixado_zeus')")
        }
        try:
            iris._tabela()
            iris_mapa = {r["card_key"]: r for r in db.query("SELECT * FROM iris_cards")}
        except Exception:
            iris_mapa = {}

        pendentes_iris = [
            it for it in iris_issues
            if _iris_precisa_processar(it, ja_processados=ja_processados, iris_mapa=iris_mapa, forcar=forcar)
        ]
        pendentes_normais = [
            it for it in issues
            if it.get("key") not in iris_keys
            and not iris.eh_epico_iris(it)
            and (forcar or it.get("key") not in ja_processados)
        ]
        n_normais = max(0, max_cards - len(pendentes_iris))
        lote = pendentes_iris + pendentes_normais[:n_normais]
        pendentes = pendentes_iris + pendentes_normais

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
            key = issue.get("key", "?")
            prefixo = "🌈 Íris P1" if key in iris_keys else "Auditando"
            _marcar_passo("auditando", key, f"{prefixo} {idx}/{len(lote)}: {key}", progresso=f"{idx}/{len(lote)}")
            if key in iris_keys:
                resultados.append(processar_card(issue, jira=jira, pedir=pedir, ordem_fila=ordem_iris_map.get(key, 1)))
            else:
                resultados.append(processar_card(issue, jira=jira, pedir=pedir))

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
