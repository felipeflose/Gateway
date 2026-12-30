"""Modelos pagos por API na esteira SDLC (Felipe, 30/12/2026).

Na aba Esteira SDLC ele escolhe a empresa, cola a chave, o Gateway valida listando os modelos e ele escolhe um.
A chamada é pelo LangChain e passa pela FILA (modelo `api/<empresa>/<modelo>`, pista expressa, ai_queue). A chave
fica no .env do Gateway, com nome próprio (ESTEIRA_API_<EMPRESA>): ANTHROPIC_API_KEY no ambiente faria o `claude`
da assinatura passar a cobrar pela API. Ela nunca volta para a tela.
"""
from __future__ import annotations

import logging
import os
import re
import threading
import time

import httpx
from fastapi import APIRouter, Body, Depends, HTTPException

from . import auth, config, db

PREFIXO = "api/"
KV = "sdlc_api"
USOS = ("reserva", "primeiro", "desligado")
MAX_DIA = int(config.env("API_MAX_DIA", "4") or 4)     # Felipe, 30/12: só 4 por dia
ENV = config.ROOT / ".env"
GRUPO_AVISO = config.env("API_AVISO_GRUPO", "120363416864373834@g.us")   # WhatsApp "Novidades de IA"

EMPRESAS = {
    "xai": ("Grok (xAI)", "https://api.x.ai/v1"),
    "openai": ("ChatGPT (OpenAI)", "https://api.openai.com/v1"),
    "anthropic": ("Claude (Anthropic)", "https://api.anthropic.com/v1"),
    "google": ("Gemini (Google)", "https://generativelanguage.googleapis.com/v1beta/openai"),
    "groq": ("Groq", "https://api.groq.com/openai/v1"),
    "deepseek": ("DeepSeek", "https://api.deepseek.com"),
    "mistral": ("Mistral", "https://api.mistral.ai/v1"),
    "openrouter": ("OpenRouter", "https://openrouter.ai/api/v1"),
}
_NAO_E_CHAT = re.compile(r"embed|whisper|tts|dall-e|image|audio|moderation|realtime|transcri|imagine|guard", re.I)


class ApiErro(RuntimeError):
    pass


def eh_api(model: str | None) -> bool:
    return str(model or "").startswith(PREFIXO)


def _nome_env(empresa: str) -> str:
    return "ESTEIRA_API_" + empresa.upper()


def chave(empresa: str) -> str:
    return (config.env(_nome_env(empresa), "") or "").strip()


def guardar_chave(empresa: str, valor: str) -> None:
    nome = _nome_env(empresa)
    linhas = ENV.read_text().splitlines() if ENV.exists() else []
    linhas = [l for l in linhas if not l.startswith(nome + "=")] + [f"{nome}={valor}"]
    novo = ENV.with_name(".env.novo")
    with os.fdopen(os.open(novo, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        f.write("\n".join(linhas) + "\n")
    os.replace(novo, ENV)
    os.environ[nome] = valor


def _cabecalhos(empresa: str, k: str) -> dict:
    if empresa == "anthropic":
        return {"x-api-key": k, "anthropic-version": "2023-06-01"}
    return {"Authorization": f"Bearer {k}"}


def listar_modelos(empresa: str, k: str, http=None) -> list[str]:
    """Valida a chave na empresa e devolve os modelos de texto que ela enxerga."""
    cli, base = http or httpx, EMPRESAS[empresa][1]

    def pedir(url):
        try:
            r = cli.get(url, headers=_cabecalhos(empresa, k), timeout=30)
        except httpx.HTTPError as e:
            raise ApiErro(f"não consegui falar com a empresa: {type(e).__name__}") from e
        if r.status_code != 200:
            raise ApiErro(f"a empresa recusou (HTTP {r.status_code}): {r.text[:200].replace(k, '***')}")
        return r.json()

    if empresa == "openrouter":            # a lista dele é pública: quem confere a chave é o /key
        pedir(base + "/key")
    d = pedir(base + "/models" + ("?limit=1000" if empresa == "anthropic" else ""))
    ids = [str(m.get("id") or "").removeprefix("models/") for m in d.get("data") or []]
    return sorted(i for i in ids if i and not _NAO_E_CHAT.search(i))


def escolha() -> dict:
    """{"fila": [{empresa, modelo}] na ordem do Felipe, "uso"}. A escolha única de antes vira fila de um."""
    e = db.kv_get(KV, {}) or {}
    if "fila" not in e:
        e = {"fila": [{"empresa": e["empresa"], "modelo": e["modelo"]}] if e.get("modelo") else [],
             "uso": e.get("uso", "reserva")}
    return e


def _id(item: dict) -> str:
    return f"{PREFIXO}{item['empresa']}/{item['modelo']}"


def modelos_da_esteira() -> tuple[list[str], str]:
    """(ids na fila, na ordem, uso); ([], "desligado") quando não há o que usar."""
    e = escolha()
    ids = [_id(i) for i in e["fila"] if chave(i["empresa"])]
    if e["uso"] in ("reserva", "primeiro") and ids and pode_usar()[0]:
        return ids, e["uso"]
    return [], "desligado"


def usadas_hoje(agora: float | None = None) -> int:
    r = db.one("SELECT COUNT(*) n FROM ai_tasks WHERE model LIKE ? AND created_at>?",
               (PREFIXO + "%", (agora or time.time()) - 86400)) or {}
    return int(r.get("n") or 0)


def pode_usar() -> tuple[bool, str]:
    n = usadas_hoje()
    if n >= MAX_DIA:
        return False, f"teto do dia das APIs pagas ({n}/{MAX_DIA}; mude em API_MAX_DIA no .env)"
    return True, f"{n}/{MAX_DIA} chamadas hoje"


def texto_do_uso(chave_card: str, app: str, titulo: str, tentativas: list) -> str:
    """O mesmo texto vai ao grupo e ao card. `tentativas` = [(id do modelo, passou, erro)]."""
    linhas = []
    for modelo, passou, erro in tentativas:
        _, empresa, nome = modelo.split("/", 2)
        fim = "passou no teste" if passou else "não resolveu" + (f" ({erro.strip().splitlines()[0][:150]})" if erro.strip() else "")
        linhas.append(f"• {EMPRESAS.get(empresa, (empresa,))[0]} · {nome}: {fim}")
    cabeca = f"💳 Modelo pago usado na esteira\n{chave_card} ({app})" + (f" — {titulo}" if titulo else "")
    return "\n".join([cabeca, *linhas, f"Chamadas pagas nas últimas 24 h: {usadas_hoje()}/{MAX_DIA}"])


def avisar_grupo(texto: str, ref: str) -> threading.Thread:
    """Manda ao grupo de novidades, sem segurar a esteira; WhatsApp fora do ar = fica na fila de saída."""
    from . import whatsapp

    def mandar():
        try:
            codigo, r = whatsapp.enviar({"name": "admin", "admin": True, "status": "active", "manifest": {}}, "text",
                                        {"to": GRUPO_AVISO, "text": texto, "fila": True, "client_ref": ref})
            erro = "" if codigo < 300 else str(r.get("error"))
        except Exception as e:  # noqa: BLE001
            erro = str(e)
        if erro:
            logging.getLogger("gateway").warning("aviso do modelo pago não saiu: %s", erro[:200])

    t = threading.Thread(target=mandar, daemon=True)
    t.start()
    return t


# ---------- preço e desempenho (item "o que vale a pena") ----------
KV_PRECOS = "sdlc_api_precos"
URL_PRECOS = "https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json"
URL_PRECOS_OPENROUTER = "https://openrouter.ai/api/v1/models"
_buscando = threading.Lock()


def extrair_precos(litellm: dict, openrouter: dict) -> dict:
    """{"empresa/modelo": [US$ por token de entrada, de saída]}. Duas tabelas públicas; nada nosso vai no pedido."""
    casa = {"gemini": "google", **{e: e for e in EMPRESAS if e not in ("google", "openrouter")}}
    precos = {}
    for nome, v in litellm.items():
        prov = v.get("litellm_provider") if isinstance(v, dict) else None
        if prov in casa and v.get("mode") == "chat" and "input_cost_per_token" in v:
            precos[f"{casa[prov]}/{nome.removeprefix(prov + '/')}"] = [v["input_cost_per_token"], v.get("output_cost_per_token", 0)]
    for item in openrouter.get("data") or []:
        p = item.get("pricing") or {}
        try:
            entrada, saida = float(p["prompt"]), float(p["completion"])
        except (KeyError, TypeError, ValueError):
            continue
        if entrada >= 0 and saida >= 0:            # -1 = preço variável
            precos[f"openrouter/{item.get('id')}"] = [entrada, saida]
    return precos


def atualizar_precos() -> None:
    if not _buscando.acquire(blocking=False):
        return
    try:
        precos = extrair_precos(httpx.get(URL_PRECOS, timeout=30).json(),
                                httpx.get(URL_PRECOS_OPENROUTER, timeout=30).json())
        if precos:
            db.kv_set(KV_PRECOS, {"quando": time.time(), "precos": precos})
    except Exception as e:  # noqa: BLE001
        logging.getLogger("gateway").warning("tabela de preços não veio: %s", str(e)[:200])
    finally:
        _buscando.release()


def precos() -> dict:
    """A tabela guardada; velha (7 dias) ou ausente, busca outra sem segurar a tela."""
    g = db.kv_get(KV_PRECOS, {}) or {}
    if time.time() - g.get("quando", 0) > 7 * 86400:
        threading.Thread(target=atualizar_precos, daemon=True).start()
    return g.get("precos") or {}


def por_milhao(tabela: dict, empresa: str, modelo: str):
    p = tabela.get(f"{empresa}/{modelo}")
    return [round(p[0] * 1e6, 3), round(p[1] * 1e6, 3)] if p else None


def desempenho(dias: int = 30, agora: float | None = None) -> list[dict]:
    """Por modelo de fora: acertos e erros nos cards, tokens e custo estimado (None = preço desconhecido)."""
    desde = (agora or time.time()) - dias * 86400
    linhas: dict[str, dict] = {}
    novo = lambda mod: linhas.setdefault(mod, {"modelo": mod, "acertos": 0, "erros": 0, "chamadas": 0,
                                                "entrada": 0, "saida": 0, "custo_usd": None})
    for p in db.kv_get("sdlc_partes", []) or []:
        if p.get("nivel") in ("api", "nvidia") and p.get("quando", 0) > desde:
            novo(p["modelo"])["acertos" if p.get("ok") else "erros"] += 1
    for r in db.query("SELECT model, COUNT(*) n, COALESCE(SUM(prompt_eval_count),0) e, COALESCE(SUM(eval_count),0) s"
                      " FROM ai_tasks WHERE model LIKE ? AND created_at>? GROUP BY model", (PREFIXO + "%", desde)):
        novo(r["model"]).update(chamadas=int(r["n"]), entrada=int(r["e"]), saida=int(r["s"]))
    tabela = precos()
    for mod, x in linhas.items():
        if eh_api(mod):
            p = tabela.get(mod.removeprefix(PREFIXO))
            if p:
                x["custo_usd"] = round(x["entrada"] * p[0] + x["saida"] * p[1], 4)
    return sorted(linhas.values(), key=lambda x: (-x["acertos"], x["erros"], x["modelo"]))


def _cliente(empresa: str, modelo: str, timeout: float):
    """O chat do LangChain. Sem temperature nem max_tokens: vários modelos novos recusam os dois."""
    if empresa == "anthropic":
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(model=modelo, api_key=chave(empresa), timeout=timeout, max_retries=0, max_tokens=8000)
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model=modelo, api_key=chave(empresa), base_url=EMPRESAS[empresa][1], timeout=timeout,
                      max_retries=0)


def executar(kind: str, model: str, payload: dict, *, timeout_s: float = 300.0) -> dict:
    """Pedido no formato do Ollama (generate/chat) pela API da empresa; devolve no formato do Ollama."""
    from .nvidia_api import _mensagens
    partes = model.split("/", 2)                       # api/<empresa>/<modelo que pode ter barra>
    if kind not in ("generate", "chat") or payload.get("tools"):
        raise ApiErro("modelo por API só faz texto (generate/chat, sem ferramentas)")
    if len(partes) != 3 or partes[1] not in EMPRESAS:
        raise ApiErro(f"modelo '{model}' inválido: use api/<empresa>/<modelo>")
    empresa, nome = partes[1], partes[2]
    if not chave(empresa):
        raise ApiErro(f"sem chave de {EMPRESAS[empresa][0]}: cadastre na aba Esteira SDLC")
    try:
        r = _cliente(empresa, nome, timeout_s).invoke([(m["role"], m["content"]) for m in _mensagens(kind, payload)])
    except Exception as e:  # noqa: BLE001
        raise ApiErro(f"{EMPRESAS[empresa][0]}: {str(e)[:300].replace(chave(empresa), '***')}") from None
    texto = str(r.text).strip()
    if not texto:
        raise ApiErro(f"{EMPRESAS[empresa][0]} respondeu vazio")
    uso = r.usage_metadata or {}
    base = {"model": model, "done": True, "done_reason": "stop",
            "eval_count": uso.get("output_tokens"), "prompt_eval_count": uso.get("input_tokens")}
    if kind == "chat":
        return {**base, "message": {"role": "assistant", "content": texto}}
    return {**base, "response": texto}


# ---------- tela da aba Esteira SDLC ----------
router = APIRouter()


def _empresa(body: dict) -> str:
    empresa = str(body.get("empresa") or "")
    if empresa not in EMPRESAS:
        raise HTTPException(400, "empresa desconhecida")
    return empresa


@router.get("/v1/admin/modelos-api")
def estado(_: str = Depends(auth.require_admin)):
    tabela, e = precos(), escolha()
    e = {**e, "fila": [{**i, "preco": por_milhao(tabela, i["empresa"], i["modelo"])} for i in e["fila"]]}
    return {"empresas": [{"id": i, "nome": n, "tem_chave": bool(chave(i))} for i, (n, _u) in EMPRESAS.items()],
            "desempenho": desempenho(), "escolha": e, "usadas_hoje": usadas_hoje(), "max_dia": MAX_DIA}


@router.post("/v1/admin/modelos-api/validar")
def validar(body: dict = Body(default={}), _: str = Depends(auth.require_admin)):
    """Chave em branco = usar a já guardada. Só grava a chave nova depois de a empresa aceitar."""
    empresa, nova = _empresa(body), str(body.get("chave") or "").strip()
    if nova and not re.fullmatch(r"[A-Za-z0-9_\-.:]{8,400}", nova):
        return {"ok": False, "error": "isso não parece uma chave (tem espaço ou caractere estranho)"}
    k = nova or chave(empresa)
    if not k:
        return {"ok": False, "error": "cole a chave"}
    try:
        modelos = listar_modelos(empresa, k)
    except (ApiErro, ValueError) as e:
        return {"ok": False, "error": str(e)}
    if nova:
        guardar_chave(empresa, nova)
    tabela = precos()
    return {"ok": True, "modelos": modelos, "precos": {m: por_milhao(tabela, empresa, m) for m in modelos}}


@router.post("/v1/admin/modelos-api/escolher")
def escolher(body: dict = Body(default={}), _: str = Depends(auth.require_admin)):
    """Grava a fila inteira, na ordem recebida."""
    uso, pedida = str(body.get("uso") or "reserva"), body.get("fila")
    if uso not in USOS or not isinstance(pedida, list) or len(pedida) > 10:
        raise HTTPException(400, "uso ou fila inválidos (no máximo 10 modelos)")
    fila = []
    for item in pedida:
        if not isinstance(item, dict):
            raise HTTPException(400, "fila inválida")
        novo = {"empresa": _empresa(item), "modelo": str(item.get("modelo") or "").strip()}
        if not re.fullmatch(r"[A-Za-z0-9_\-.:/]{1,150}", novo["modelo"]):
            raise HTTPException(400, "modelo inválido")
        if not chave(novo["empresa"]):
            raise HTTPException(409, "valide a chave antes")
        if novo not in fila:
            fila.append(novo)
    db.kv_set(KV, {"fila": fila, "uso": uso})
    return {"ok": True, "fila": fila}


@router.post("/v1/admin/modelos-api/testar")
def testar(body: dict = Body(default={}), _: str = Depends(auth.require_admin)):
    """Um pedido curto, pela fila, a um modelo da lista (gasta uma chamada do dia)."""
    from .main import _q
    item = {"empresa": body.get("empresa"), "modelo": body.get("modelo")}
    if item not in escolha()["fila"]:
        return {"ok": False, "error": "salve o modelo na ordem antes de testar"}
    try:
        t = _q().submit({"name": "admin", "status": "active", "admin": True, "manifest": {}}, kind="generate",
                        model=_id(item), category="sdlc", caller="sdlc",
                        payload={"prompt": "Responda apenas: OK"}, title="teste do modelo por API")
        r = _q().wait(t, 90)
    except Exception as ex:  # noqa: BLE001
        return {"ok": False, "error": str(ex)[:300]}
    return {"ok": True, "resposta": str((r or {}).get("response") or "")[:200]}
