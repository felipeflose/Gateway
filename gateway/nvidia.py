"""Modelos da NVIDIA chamados direto pela API, com a chave do .env (Felipe, 18/12/2026: "você só precisava pegar a
chave, não precisa usar o opencode").

Usado pelo 💪 Hércules (motor principal: o próprio Gateway faz o papel do opencode, executando as ferramentas que o
modelo pede, travadas na cópia de trabalho) e pelos três do ⚕️ Asclépio (sem ferramenta nenhuma: pergunta e JSON).
A chave (NVIDIA_API_KEY) só vai no cabeçalho da chamada, nunca em log, prompt ou resposta.
"""
from __future__ import annotations

import json
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Callable

import httpx

from . import nvidia_api

MODELO = "nvidia/moonshotai/kimi-k3.1-pro"   # o padrão; quem escolhe a ordem é o Prometeu (gateway/forja_nvidia.py)
URL = nvidia_api.URL
ESPERA_S = 300           # a NVIDIA às vezes recebe o pedido e nunca responde: 5 min sem resposta é falha
SAIDA_MAX = 12000        # caracteres de uma ferramenta que voltam ao modelo


class NvidiaErro(RuntimeError):
    pass


def disponivel() -> bool:
    return nvidia_api.disponivel()


def _post(body: dict, timeout_s: float) -> dict:
    try:
        r = httpx.post(URL, json=body, timeout=httpx.Timeout(timeout_s, connect=15.0),
                       headers={"Authorization": f"Bearer {nvidia_api.chave()}", "Content-Type": "application/json"})
    except httpx.TimeoutException as e:
        raise NvidiaErro(f"NVIDIA não respondeu em {int(timeout_s)} s ({type(e).__name__})") from e
    except Exception as e:
        raise NvidiaErro(f"NVIDIA fora do ar: {str(e)[:200]}") from e
    if r.status_code != 200:
        raise NvidiaErro(f"NVIDIA HTTP {r.status_code}: {r.text[:300]}")
    return r.json()


def conversar(mensagens: list[dict], *, ferramentas: list[dict] | None = None, timeout_s: float = ESPERA_S,
              max_tokens: int = 8192, modelo: str = MODELO) -> dict:
    """Uma chamada. Devolve a mensagem do modelo (content e, se pediu, tool_calls)."""
    if not disponivel():
        raise NvidiaErro("sem NVIDIA_API_KEY no .env do Gateway")
    body: dict[str, Any] = {"model": modelo.removeprefix("nvidia/"), "messages": mensagens,
                            "max_tokens": max_tokens, "temperature": 0.2}
    if ferramentas:
        body["tools"] = ferramentas
    d = _post(body, timeout_s)
    ch = (d.get("choices") or [{}])[0]
    msg = ch.get("message") or {}
    if not msg.get("tool_calls") and not str(msg.get("content") or "").strip():
        raise NvidiaErro(f"NVIDIA respondeu vazio (fim: {ch.get('finish_reason')})")
    return msg


def pedir_json(prompt: str, schema: dict, *, timeout_s: int = 600, modelo: str = MODELO,
               max_tokens: int = 8192) -> dict[str, Any]:
    """Pergunta sem ferramenta nenhuma e devolve o JSON da resposta."""
    pedido = (prompt + "\n\nResponda SÓ com um objeto JSON, sem texto antes ou depois, seguindo este JSON Schema:\n"
              + json.dumps(schema, ensure_ascii=False))
    txt = str(conversar([{"role": "user", "content": pedido}], timeout_s=min(timeout_s, ESPERA_S),
                         modelo=modelo, max_tokens=max_tokens).get("content") or "")
    m = re.search(r"\{.*\}", txt, flags=re.S)
    try:
        out = json.loads(m.group(0)) if m else None
    except Exception:
        out = None
    if not isinstance(out, dict):
        raise NvidiaErro(f"NVIDIA respondeu sem JSON: {txt[:200]}")
    falta = [k for k in schema.get("required", []) if k not in out]
    if falta:
        raise NvidiaErro(f"NVIDIA respondeu sem os campos {falta}")
    return out


# ------------------------------------------------------------ agente com ferramentas (o papel do opencode)
def _f(nome: str, desc: str, **props: str) -> dict:
    return {"type": "function", "function": {"name": nome, "description": desc, "parameters": {
        "type": "object", "properties": {k: {"type": "string", "description": v} for k, v in props.items()},
        "required": list(props)}}}


FERRAMENTAS = [
    _f("listar", "Lista os arquivos de uma pasta da cópia.", pasta="pasta relativa à raiz ('.' para a raiz)"),
    _f("ler", "Lê um arquivo da cópia (com números de linha).", arquivo="caminho relativo à raiz"),
    _f("procurar", "Procura um texto (regex) nos arquivos .py, .md, .js e .ts da cópia.", padrao="regex"),
    _f("trocar", "Troca um trecho EXATO de um arquivo por outro. O trecho velho precisa aparecer uma vez só.",
       arquivo="caminho relativo", velho="trecho exato que existe hoje", novo="trecho novo"),
    _f("escrever", "Cria um arquivo novo (ou reescreve um inteiro).", arquivo="caminho relativo", conteudo="texto todo"),
    _f("testar", "Roda pytest num arquivo de teste da cópia e devolve o resultado.", arquivo="ex.: tests/test_x.py"),
    _f("diff", "Mostra o git diff do que você já mudou na cópia."),
]


class Oficina:
    """As ferramentas, executadas pelo Gateway e travadas na pasta `raiz`: nada fora dela, nada nos `proibidos`
    (nem para ler), escrita só nos `permitidos`. Sem terminal livre, sem rede."""

    def __init__(self, raiz: Path, *, permitidos: tuple[str, ...], proibidos: tuple[str, ...], python: Path):
        self.raiz, self.permitidos, self.proibidos, self.python = raiz.resolve(), permitidos, proibidos, python

    def _rel(self, rel: str) -> tuple[Path, str]:
        p = (self.raiz / str(rel or ".").lstrip("/")).resolve()
        if p != self.raiz and self.raiz not in p.parents:
            raise PermissionError(f"{rel}: fora da cópia de trabalho")
        r = "" if p == self.raiz else p.relative_to(self.raiz).as_posix()
        for x in self.proibidos:
            base = x.rstrip("/")
            if r == base or r.startswith(base + "/") or (base.startswith(".") and Path(r).parts[:1] == (base,)):
                raise PermissionError(f"{rel}: proibido")
        if any(parte.startswith(".env") for parte in Path(r).parts):
            raise PermissionError(f"{rel}: proibido")
        return p, r

    def _caminho(self, rel: str, *, escrever: bool = False) -> Path:
        p, r = self._rel(rel)
        if escrever and not r.startswith(self.permitidos):
            raise PermissionError(f"{rel}: só pode escrever em {', '.join(self.permitidos)}")
        return p

    def listar(self, pasta: str) -> str:
        p = self._caminho(pasta)
        nomes = sorted(x.name + ("/" if x.is_dir() else "") for x in p.iterdir() if not x.name.startswith(".git"))
        return "\n".join(nomes) or "(vazia)"

    def ler(self, arquivo: str) -> str:
        linhas = self._caminho(arquivo).read_text(errors="replace").splitlines()
        return "\n".join(f"{i}\t{l}" for i, l in enumerate(linhas, 1))

    def procurar(self, padrao: str) -> str:
        rx, out = re.compile(padrao), []
        for p in sorted(self.raiz.rglob("*")):
            if p.suffix not in (".py", ".md", ".js", ".ts", ".tsx") or "node_modules" in p.parts or not p.is_file():
                continue
            try:
                self._caminho(p.relative_to(self.raiz).as_posix())
            except PermissionError:
                continue
            for i, l in enumerate(p.read_text(errors="replace").splitlines(), 1):
                if rx.search(l):
                    out.append(f"{p.relative_to(self.raiz)}:{i}: {l.strip()[:200]}")
                    if len(out) >= 200:
                        return "\n".join(out) + "\n(parou em 200)"
        return "\n".join(out) or "(nada)"

    def trocar(self, arquivo: str, velho: str, novo: str) -> str:
        p = self._caminho(arquivo, escrever=True)
        s = p.read_text()
        n = s.count(velho)
        if n != 1:
            return f"ERRO: o trecho velho aparece {n} vez(es); precisa ser exatamente 1"
        p.write_text(s.replace(velho, novo, 1))
        return "ok"

    def escrever(self, arquivo: str, conteudo: str) -> str:
        p = self._caminho(arquivo, escrever=True)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(conteudo)
        return "ok"

    def testar(self, arquivo: str) -> str:
        p, r = self._rel(arquivo)
        if not r.startswith("tests/"):
            return "ERRO: só roda testes de tests/"
        s = subprocess.run([str(self.python), "-m", "pytest", "-q", "-p", "no:cacheprovider", r], cwd=self.raiz,
                           capture_output=True, text=True, timeout=600)
        return (s.stdout + s.stderr)[-6000:]

    def diff(self) -> str:
        s = subprocess.run(["git", "diff"], cwd=self.raiz, capture_output=True, text=True, timeout=60)
        return s.stdout or "(sem mudança)"

    def executar(self, nome: str, args: dict) -> str:
        if nome not in {f["function"]["name"] for f in FERRAMENTAS}:
            return f"ERRO: ferramenta '{nome}' não existe"
        try:
            return str(getattr(self, nome)(**args))[:SAIDA_MAX]
        except (PermissionError, FileNotFoundError, IsADirectoryError, NotADirectoryError, UnicodeError, re.error,
                TypeError) as e:
            return f"ERRO: {e}"
        except subprocess.TimeoutExpired:
            return "ERRO: passou do tempo"


def trabalhar(oficina: Oficina, prompt: str, *, timeout_s: int = 3000, max_passos: int = 60,
              chamar: Callable[..., dict] | None = None, modelo: str = MODELO) -> str:
    """O modelo trabalha na oficina até responder sem pedir ferramenta. Devolve o último texto dele."""
    chamar = chamar or conversar
    msgs: list[dict] = [{"role": "user", "content": prompt}]
    fim = time.time() + timeout_s
    for _ in range(max_passos):
        if time.time() > fim:
            raise NvidiaErro(f"NVIDIA não terminou em {timeout_s // 60} min")
        msg = chamar(msgs, ferramentas=FERRAMENTAS, timeout_s=min(ESPERA_S, max(30, fim - time.time())), modelo=modelo)
        pedidos = msg.get("tool_calls") or []
        msgs.append({"role": "assistant", "content": msg.get("content") or "", **({"tool_calls": pedidos} if pedidos else {})})
        if not pedidos:
            return str(msg.get("content") or "")
        for tc in pedidos:
            fn = tc.get("function") or {}
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except Exception:
                args = None
            saida = oficina.executar(fn.get("name", ""), args) if isinstance(args, dict) else "ERRO: argumentos não são JSON"
            msgs.append({"role": "tool", "tool_call_id": tc.get("id", ""), "content": saida})
    raise NvidiaErro(f"NVIDIA passou de {max_passos} passos sem terminar")
