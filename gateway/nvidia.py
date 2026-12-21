"""Modelos da NVIDIA para o 💪 Hércules e o ⚕️ Asclépio, SEMPRE pela fila de IA do Gateway (Felipe, 19/12/2026:
"precisamos passar pela fila de IA; eles passam na frente de todo mundo e passam direto; precisamos saber de tudo:
log, Tártaro, auditoria, lastro completo").

Cada chamada vira uma tarefa da fila (pista expressa, prioridade 0): dentro do Gateway, direto na fila; fora dele
(o Hércules e o Asclépio rodam pelo launchd), pelo HTTP do Gateway, com o token de admin. Nunca chama a NVIDIA direto.
O Hércules trabalha com ferramentas que o próprio Gateway executa (Oficina), travadas na cópia de trabalho.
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
ESPERA_S = 300           # a NVIDIA às vezes recebe o pedido e nunca responde: 5 min sem resposta é falha
ESPERA_GW_S = 120        # espera o Gateway local voltar depois de um reinício antes de falhar
SAIDA_MAX = 12000
AVISO_PASSOS = 8         # o modelo é avisado quando faltam estes passos (o Qwen deu 60 passos sem terminar)        # caracteres de uma ferramenta que voltam ao modelo


class NvidiaErro(RuntimeError):
    pass


class GatewayForaErro(NvidiaErro):
    """O Gateway local (127.0.0.1) não respondeu; não é falha do modelo da NVIDIA."""


def disponivel() -> bool:
    return nvidia_api.disponivel()


def _erro_fila(modelo: str, detalhe: str) -> str:
    prefixo = "NVIDIA" if nvidia_api.eh_remoto(modelo) else modelo
    return f"{prefixo} {detalhe}"


def _pela_fila(quem: str, modelo: str, payload: dict, timeout_s: float, titulo: str) -> dict:
    """Uma tarefa na fila de IA. Devolve a mensagem do modelo."""
    from . import ai_queue, config
    if ai_queue._trava_fd is not None:                      # este processo é o Gateway (dono da fila)
        q = ai_queue.get_queue()
        app = {"name": "admin", "status": "active", "admin": True, "manifest": {}}
        try:
            t = q.submit(app, kind="chat", model=modelo, payload=payload, title=titulo, caller=quem)
            res = q.wait(t, timeout_s + 30)
        except ai_queue.FutTimeout as e:
            raise NvidiaErro(_erro_fila(modelo, f"não respondeu em {int(timeout_s)} s (pela fila)")) from e
        except Exception as e:
            raise NvidiaErro(_erro_fila(modelo, f"falhou (pela fila): {str(e)[:300]}")) from e
        return (res or {}).get("message") or {}
    url = f"http://127.0.0.1:{config.PORT}/v1/ai/chat"
    corpo = {"model": modelo, "caller": quem, "title": titulo, "timeout": timeout_s + 30, **payload}
    prazo_gw: float | None = None
    espera = 2.0
    quedas_apos_conexao = 0
    while True:
        t_req = time.monotonic()
        try:
            r = httpx.post(url, json=corpo, timeout=httpx.Timeout(timeout_s + 60, connect=10.0),
                           headers={"Authorization": f"Bearer {config.ADMIN_TOKEN}"})
            break
        except httpx.TimeoutException as e:
            if not isinstance(e, httpx.ConnectTimeout):
                raise NvidiaErro(_erro_fila(modelo, f"não respondeu em {int(timeout_s)} s (pela fila)")) from e
            err_gw: Exception = e
        except (httpx.TransportError, ConnectionError) as e:
            err_gw = e
        except Exception as e:
            raise GatewayForaErro(f"Gateway fora do ar, sem fila para chegar ao modelo: {str(e)[:200]}") from e
        # Reinício do Gateway (launchctl kickstart) derruba a conexão por alguns segundos; espera ele voltar.
        agora = time.monotonic()
        # Se conectou e ficou em voo (>= 5 s) antes de cair, o Gateway já tinha voltado e caiu de novo.
        if (prazo_gw is not None and not isinstance(err_gw, (httpx.ConnectError, httpx.ConnectTimeout))
                and (agora - t_req) >= 5.0 and quedas_apos_conexao < 3):
            quedas_apos_conexao += 1
            prazo_gw = None
            espera = 2.0
        if prazo_gw is None:
            janela = min(float(ESPERA_GW_S), max(0.0, float(timeout_s))) if ESPERA_GW_S > 0 else 0.0
            prazo_gw = agora + janela
        restam = prazo_gw - agora
        if restam <= 0:
            raise GatewayForaErro(f"Gateway fora do ar, sem fila para chegar ao modelo: {str(err_gw)[:200]}") from err_gw
        time.sleep(min(espera, restam))
        espera = min(espera * 1.5, 5.0)
    try:
        d = r.json()
    except Exception:
        d = {"error": r.text[:300]}
    if r.status_code != 200 or not d.get("ok"):
        raise NvidiaErro(_erro_fila(modelo, f"falhou (pela fila, HTTP {r.status_code}, tarefa {d.get('task_id')}): "
                                    f"{str(d.get('error') or d.get('detail') or '')[:300]}"))
    return d.get("message") or {}


def conversar(mensagens: list[dict], *, ferramentas: list[dict] | None = None, timeout_s: float = ESPERA_S,
              max_tokens: int = 8192, modelo: str = MODELO, quem: str = "hercules", titulo: str = "") -> dict:
    """Uma chamada, pela fila. Devolve a mensagem do modelo (content e, se pediu, tool_calls)."""
    payload: dict[str, Any] = {"messages": mensagens,
                               "options": {"num_predict": max(1024, max_tokens // 2), "temperature": 0.2,
                                           "timeout_s": int(timeout_s)}}
    if ferramentas:
        payload["tools"] = ferramentas
    msg = _pela_fila(quem, modelo, payload, timeout_s, titulo or f"{quem}: {modelo.removeprefix('nvidia/')}")
    if not msg.get("tool_calls") and not str(msg.get("content") or "").strip():
        raise NvidiaErro("NVIDIA respondeu vazio")
    return msg


def pedir_json(prompt: str, schema: dict, *, timeout_s: int = 600, modelo: str = MODELO,
               max_tokens: int = 8192, quem: str = "asclepio") -> dict[str, Any]:
    """Pergunta sem ferramenta nenhuma e devolve o JSON da resposta."""
    pedido = (prompt + "\n\nResponda SÓ com um objeto JSON, sem texto antes ou depois, seguindo este JSON Schema:\n"
              + json.dumps(schema, ensure_ascii=False))
    txt = str(conversar([{"role": "user", "content": pedido}], timeout_s=min(timeout_s, ESPERA_S),
                         modelo=modelo, max_tokens=max_tokens, quem=quem).get("content") or "")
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
    {"type": "function", "function": {
        "name": "ler",
        "description": "Lê um arquivo da cópia (com números de linha). Em arquivos grandes, passe inicio e fim.",
        "parameters": {
            "type": "object",
            "properties": {
                "arquivo": {"type": "string", "description": "caminho relativo à raiz"},
                "inicio": {"type": "string", "description": "linha inicial (opcional, padrão 1)"},
                "fim": {"type": "string", "description": "linha final (opcional)"},
            },
            "required": ["arquivo"],
        },
    }},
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

    def ler(self, arquivo: str, inicio: int | str = 1, fim: int | str | None = None) -> str:
        linhas = self._caminho(arquivo).read_text(errors="replace").splitlines()
        total = len(linhas)
        ini = max(1, int(inicio or 1))
        ate = total if fim in (None, "") else min(total, max(ini, int(fim)))
        partes, tamanho = [], 0
        for idx in range(ini, ate + 1):
            ln = f"{idx}\t{linhas[idx - 1]}"
            if partes and tamanho + len(ln) + 1 > SAIDA_MAX - 140:
                partes.append(f"... (cortado na linha {idx - 1} de {total}; use ler com inicio={idx} e fim={min(total, idx + 200)})")
                break
            partes.append(ln)
            tamanho += len(ln) + 1
        return "\n".join(partes)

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
                TypeError, ValueError) as e:
            return f"ERRO: {e}"
        except subprocess.TimeoutExpired:
            return "ERRO: passou do tempo"


def trabalhar(oficina: Oficina, prompt: str, *, timeout_s: int = 3000, max_passos: int = 60,
              chamar: Callable[..., dict] | None = None, modelo: str = MODELO, quem: str = "hercules") -> str:
    """O modelo trabalha na oficina até responder sem pedir ferramenta. Devolve o último texto dele."""
    chamar = chamar or conversar
    msgs: list[dict] = [{"role": "user", "content": prompt}]
    fim = time.time() + timeout_s
    for passo in range(max_passos):
        if passo == max_passos - AVISO_PASSOS:
            msgs.append({"role": "user", "content": f"Restam {AVISO_PASSOS} passos. Termine agora: se já mudou o código, "
                         "rode o teste; depois responda só com o JSON final, sem pedir mais ferramenta."})
        if time.time() > fim:
            raise NvidiaErro(f"NVIDIA não terminou em {timeout_s // 60} min")
        msg = chamar(msgs, ferramentas=FERRAMENTAS, timeout_s=min(ESPERA_S, max(30, fim - time.time())), modelo=modelo, quem=quem)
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
