"""💪 Hércules: um Claude que conserta a infraestrutura do Gateway até o Tártaro ficar vazio (Felipe, 18/12/2026).

"ele vai do Olimpo ao Tártaro... o foco dele é ajustar o código base, ele vai ajustar o que for necessário para os
erros não acontecerem... às vezes o problema é um bug do código da fila... você cuida da infra, não do que roda dentro
dela... os 12 trabalhos dele serão zerar TODOS OS ERROS: o Tártaro precisa ficar vazio e o Sócrates elogiar."

Decisões do Felipe: aplica sozinho, com travas; o Kimi (NVIDIA) trabalha o tempo todo, a cada 30 min, e o Claude ajuda no máximo 1 vez por dia (18/12; antes era 1 por noite, às 03:00); o Oráculo N3 continua separado.

Um trabalho:
  1. escolhe a família de erro que mais pesa no Tártaro (tipo + origem + agente, últimas 24 h), menos as que ele já
     tentou há pouco e as dele mesmo;
  2. abre uma cópia separada do Gateway (git worktree, ramo hercules/<id>) e roda a suíte: são os testes que já falham;
  3. chama o Claude (`claude -p`) nessa cópia com o dossiê do erro, só com ferramentas de ler, editar e testar;
  4. travas: só arquivos de código/teste/script do Gateway, até 600 linhas, um teste novo ou mudado, e NENHUM teste
     que passava pode falhar;
  5. salva no ramo e aplica no Gateway real (cherry-pick) só se os arquivos não tiverem mudança de outra sessão;
     senão espera e tenta de novo na próxima rodada;
  6. reinicia o Gateway com a fila parada (até 2 h); se ele não voltar saudável, desfaz e reinicia de novo;
  7. um dia depois confere: a família parou? (vencido: os erros dela saem do Tártaro). Melhorou? (parcial).
     Nada mudou e o Tártaro todo piorou mais de 10%? Desfaz sozinho.
Erro do próprio Hércules vai para o Tártaro com origem "hercules" (ele não persegue o próprio erro).

Rodar: .venv/bin/python -m gateway.hercules        (launchd/com.flose.gateway-hercules.plist, a cada 30 min)
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any, Callable

from . import db, forja_nvidia, nvidia

ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / ".venv" / "bin" / "python"
CLAUDE_BIN = Path.home() / ".local" / "bin" / "claude"
OBRA = Path.home() / ".hercules"                          # as cópias de trabalho ficam aqui, fora do Gateway
LOCK = OBRA / "hercules.lock"

DIA = 86400
TEMPO_CLAUDE_S = 50 * 60
MAX_LINHAS = 600
PERMITIDO = ("gateway/", "tests/", "scripts/", "docs/", "painel-anim/src/")
PROIBIDO = (".env", "data/", "logs/", "launchd/", ".git")
GERADOS = ("docs/TARTARO_LLMS.md",)                        # arquivos gerados por testes/Gateway: nunca entram no commit do Hércules
PESO = {"critica": 3.0, "alta": 2.0, "media": 1.0, "baixa": 0.5}
NAO_PERSEGUE = ("hercules", "nvidia")                    # origens que ele não ataca (o erro é dele / é da nuvem);
# erro de modelo da NVIDIA (nvidia/...) que a fila registrou também não: é da nuvem, não do código
PIORA = 1.10
CONFERIR_APOS = 20 * 3600                             # o efeito de um conserto se mede depois de quase um dia
# Felipe, 18/12/2026: "o claude é o n2, já o nvidia é o tempo todo". O N1 (NVIDIA) trabalha a cada 30 min;
# o Claude (assinatura) só entra como ajuda, no máximo CLAUDE_MAX_DIA vezes em 24 h.
AGENDA = "o tempo todo (a cada 30 min), um trabalho por vez"
CLAUDE_MAX_DIA = 1
# Sem pausa (Felipe, 20/12/2026: "o Hércules não pode ter pausa! ele precisa rodar, qualquer que seja a arma").

ANDAMENTO = "hercules_andamento"
DDL = """CREATE TABLE IF NOT EXISTS hercules_trabalhos (
    trabalho_id TEXT PRIMARY KEY, categoria TEXT NOT NULL, origem TEXT NOT NULL, agente TEXT NOT NULL,
    status TEXT NOT NULL, pontos DOUBLE PRECISION, ocorr_antes DOUBLE PRECISION, taxa_antes DOUBLE PRECISION,
    global_antes DOUBLE PRECISION, taxa_global DOUBLE PRECISION, ocorr_depois DOUBLE PRECISION,
    global_depois DOUBLE PRECISION, dossie TEXT, resumo TEXT, arquivos TEXT, linhas BIGINT, ramo TEXT,
    commit_sha TEXT, testes_antes TEXT, testes_depois TEXT, custo_usd DOUBLE PRECISION, erro TEXT,
    criado_em DOUBLE PRECISION NOT NULL, aplicado_em DOUBLE PRECISION, avaliado_em DOUBLE PRECISION,
    motor TEXT, tentativas TEXT)"""

# os estados de um trabalho
FIM = ("sem_mudanca", "reprovado", "erro", "vencido", "parcial", "sem_efeito", "revertido")


def _tabela() -> None:
    db.execute(DDL)
    for col in ("motor", "tentativas"):                        # tabela criada antes do N1/N2 (18/12/2026)
        try:
            db.execute(f"ALTER TABLE hercules_trabalhos ADD COLUMN {col} TEXT")
        except Exception:
            pass


def _etapa(etapa: str | None, **mais: Any) -> None:
    db.kv_set(ANDAMENTO, {"etapa": etapa, "desde": time.time(), **mais} if etapa else None)


# a pasta padrão é lida na hora da chamada (nunca como valor padrão do argumento): os testes trocam ROOT
def _sh(cmd: list[str], cwd: Path | str | None = None, timeout: int = 600, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(cwd or ROOT), capture_output=True, text=True, timeout=timeout, env=env)


def _git(*args: str, cwd: Path | str | None = None, timeout: int = 120) -> subprocess.CompletedProcess:
    return _sh(["git", *args], cwd=cwd or ROOT, timeout=timeout)


# ---------------------------------------------------------------- escolher
def familias(desde: float | None = None) -> list[dict]:
    """Famílias de erro abertas no Tártaro, das que mais pesam para as que menos (últimas 24 h)."""
    desde = desde or time.time() - DIA
    rows = db.query("SELECT categoria_erro c, origem o, COALESCE(agente,'') a, severidade s, SUM(ocorrencias) n, COUNT(*) q, "
                    "MAX(atualizado_em) u "
                    "FROM tartaro_erros WHERE status='aberto' AND atualizado_em>? AND COALESCE(modelo,'') NOT LIKE 'nvidia/%' GROUP BY categoria_erro, origem, agente, severidade",
                    (desde,))
    fam: dict[tuple, dict] = {}
    for r in rows:
        if r["o"] in NAO_PERSEGUE:
            continue
        k = (r["c"], r["o"], r["a"])
        f = fam.setdefault(k, {"categoria": r["c"], "origem": r["o"], "agente": r["a"], "pontos": 0.0, "ocorrencias": 0, "erros": 0, "ultima": 0.0})
        f["pontos"] += PESO.get(r["s"], 1.0) * float(r["n"] or 0)
        f["ocorrencias"] += int(r["n"] or 0)
        f["erros"] += int(r["q"] or 0)
        f["ultima"] = max(f["ultima"], float(r["u"] or 0))
    # quem dá a ordem é o Olimpo (Felipe, 18/12/2026)
    from . import olimpo
    return olimpo.pauta_hercules(list(fam.values()))


def _tem_erro_novo(f: dict, desde: float) -> bool:
    """Existe erro aberto criado nesta família depois da última tentativa sem resultado?"""
    return bool(db.one(
        "SELECT 1 FROM tartaro_erros WHERE status='aberto' AND categoria_erro=? AND origem=? "
        "AND COALESCE(agente,'')=? AND criado_em>?",
        (f["categoria"], f["origem"], f["agente"], desde),
    ))


def _erros_nao_vistos(f: dict, dossie_json: str | None) -> bool:
    """Um trabalho sem_mudanca deixou erros abertos da família de fora do dossiê (ex.: cortado pelo LIMIT)?"""
    if not dossie_json:
        return False
    try:
        itens = (json.loads(dossie_json) or {}).get("erros") or []
    except Exception:
        return False
    vistos: set[str] = set()
    for e in itens:
        if e.get("erro_id"):
            vistos.add(str(e["erro_id"]))
        for eid in e.get("erro_ids") or []:
            vistos.add(str(eid))
    if not vistos:
        return False
    abertos = {
        str(r["erro_id"])
        for r in db.query(
            "SELECT erro_id FROM tartaro_erros WHERE status='aberto' AND categoria_erro=? AND origem=? "
            "AND COALESCE(agente,'')=?",
            (f["categoria"], f["origem"], f["agente"]),
        )
    }
    return bool(abertos - vistos)


def escolher(fams: list[dict] | None = None, agora: float | None = None) -> dict | None:
    """A primeira da pauta do Olimpo/Zeus, menos as tentadas: 1 dia depois de uma tentativa; 3 dias só se não houver erro novo."""
    agora = agora or time.time()
    fams = familias() if fams is None else fams
    tentou = db.query("SELECT categoria, origem, agente, status, criado_em, dossie FROM hercules_trabalhos WHERE criado_em>?",
                      (agora - 3 * DIA,))
    def bloqueada(f: dict) -> bool:
        for t in tentou:
            if (t["categoria"], t["origem"], t["agente"]) != (f["categoria"], f["origem"], f["agente"]):
                continue
            if t["status"] not in FIM:
                return True                                    # em andamento ou esperando
            if t["status"] == "sem_mudanca" and float(t["criado_em"]) < agora - 3600 and _erros_nao_vistos(f, t.get("dossie")):
                continue                                       # dossiê antigo não mostrou erros abertos desta família
            if t["criado_em"] > agora - DIA:
                return True                                    # tentada hoje
            if t["status"] in ("sem_mudanca", "reprovado", "sem_efeito", "revertido"):
                if not _tem_erro_novo(f, float(t["criado_em"])):
                    return True                                # mesmos erros sem melhora: 3 dias; erro novo destrava
        return False
    return next((f for f in fams if not bloqueada(f)), None)


def _soma(cat: str, org: str, ag: str) -> tuple[float, float]:
    """Ocorrências da família (qualquer status) e a taxa por dia desde o primeiro registro."""
    r = db.one("SELECT COALESCE(SUM(ocorrencias),0) n, MIN(criado_em) ini FROM tartaro_erros "
               "WHERE categoria_erro=? AND origem=? AND COALESCE(agente,'')=?", (cat, org, ag)) or {}
    n, ini = float(r.get("n") or 0), float(r.get("ini") or time.time())
    return n, n / max(1.0, (time.time() - ini) / DIA)


def _soma_global() -> tuple[float, float]:
    r = db.one("SELECT COALESCE(SUM(ocorrencias),0) n, MIN(criado_em) ini FROM tartaro_erros WHERE origem<>'hercules'") or {}
    n, ini = float(r.get("n") or 0), float(r.get("ini") or time.time())
    return n, n / max(1.0, (time.time() - ini) / DIA)


def _corta_meio(s: Any, n: int) -> str:
    """Mantém o início (identificação) e o fim (exceção do traceback) quando o texto passa do limite."""
    txt = " ".join(str(s or "").split())
    if len(txt) <= n:
        return txt
    metade = max(1, (n - 3) // 2)
    return txt[:metade] + " … " + txt[-(n - metade - 3):]


_CARD_RE = re.compile(r"\b[A-Z]{2,10}-\d+\b")


def _chave_causa(e: dict) -> str:
    txt = str(e.get("erro_bruto") or e.get("motivo") or "").lower()
    txt = re.sub(r"\b[a-z]{2,10}-\d+\b", "card-#", txt)
    txt = re.sub(r"0x[0-9a-f]+", "0x#", txt)
    txt = re.sub(r"\S*\d\S*", "#", txt)
    return " ".join(txt.split())[:120]


def _detalhe_esteira(e: dict) -> str:
    m = _CARD_RE.search(f"{e.get('acao_origem') or ''} {e.get('erro_bruto') or ''}")
    if not m:
        return ""
    key = m.group(0)
    try:
        row = db.one(
            "SELECT dados FROM sdlc_historico WHERE tipo='execucao' AND chave=? ORDER BY quando DESC LIMIT 1",
            (key,),
        )
        if row and row.get("dados"):
            mot = (json.loads(row["dados"]) or {}).get("motivo") or ""
            if mot:
                return _corta_meio(mot, 900)
    except Exception:
        pass
    return ""


def dossie(f: dict) -> dict:
    erros = db.query(
        "SELECT erro_id, fingerprint, severidade, ocorrencias, modelo, app, task_id, acao_origem, motivo, erro_bruto, "
        "contexto_json, prompt_chars, num_ctx, ram_livre_gb, ssd_livre_gb, criado_em, atualizado_em FROM tartaro_erros "
        "WHERE status='aberto' AND categoria_erro=? AND origem=? AND COALESCE(agente,'')=? "
        "ORDER BY ocorrencias DESC, atualizado_em DESC LIMIT 200", (f["categoria"], f["origem"], f["agente"]))
    # Agrupa causas repetidas (ex.: mesmo erro em vários horários/cards) para erros distintos nunca sumirem do dossiê
    grupos: dict[str, dict] = {}
    for e in erros:
        chave = _chave_causa(e)
        g = grupos.get(chave)
        if not g:
            item = {
                **{k: e[k] for k in ("erro_id", "severidade", "ocorrencias", "modelo", "app", "task_id", "acao_origem",
                                     "prompt_chars", "num_ctx", "ram_livre_gb", "ssd_livre_gb")},
                "erro_ids": [e["erro_id"]],
                "ocorrencias": int(e["ocorrencias"] or 0),
                "motivo": _corta_meio(e["motivo"], 300),
                "erro_bruto": _corta_meio(e["erro_bruto"], 900),
                "contexto": _corta_meio(e["contexto_json"], 500),
                "primeira_vez": time.strftime("%d/%m %H:%M", time.localtime(e["criado_em"])),
                "ultima_vez": time.strftime("%d/%m %H:%M", time.localtime(e["atualizado_em"])),
            }
            if f.get("origem") == "sdlc":
                det = _detalhe_esteira(e)
                if det:
                    item["detalhe_esteira"] = det
            grupos[chave] = item
        else:
            g["ocorrencias"] += int(e["ocorrencias"] or 0)
            g["erro_ids"].append(e["erro_id"])
    lista = sorted(grupos.values(), key=lambda x: -x["ocorrencias"])[:15]
    soc = db.query("SELECT kpi_nome, valor_atual, meta, COUNT(*) n FROM socrates_interrogatorios WHERE veredito<>'OK' "
                   "AND status NOT LIKE 'resolvido%' AND criado_em>? GROUP BY kpi_nome, valor_atual, meta ORDER BY n DESC LIMIT 8",
                   (time.time() - DIA,))
    return {
        "familia": f,
        "erros": lista,
        "reclamacoes_socrates": [dict(r) for r in soc],
    }


# ---------------------------------------------------------------- testar
_FALHA = re.compile(r"^(FAILED|ERROR) (\S+)", re.M)


def testes(cwd: Path) -> tuple[set[str], str]:  # noqa: D401
    """Os testes que falham na cópia (nome de cada um) e o fim da saída."""
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    p = _sh([str(PY), "-m", "pytest", "-q", "-p", "no:cacheprovider", "-rfE", "tests"], cwd=cwd, timeout=1500, env=env)
    falhas = {m.group(2).split(" - ")[0] for m in _FALHA.finditer(p.stdout or "")}
    if p.returncode not in (0, 1) and not falhas:
        falhas = {f"<suíte não rodou: código {p.returncode}>"}
    return falhas, "\n".join((p.stdout or p.stderr or "").strip().splitlines()[-4:])


# ---------------------------------------------------------------- o Claude
PROMPT = """Você é 💪 Hércules, o agente que conserta a INFRAESTRUTURA do Gateway (o hub em ~/Gateway: fila de IA,
monitores, guardiões, Tártaro, banco, painel). Seus 12 trabalhos: zerar TODOS os erros do 🌋 Tártaro e fazer o
🗣️ Sócrates elogiar em vez de questionar.

Você está numa CÓPIA SEPARADA do Gateway (git worktree, ramo {ramo}), idêntica ao que está rodando. O que você mudar aqui
só vai para o Gateway real depois das travas: a suíte inteira roda, NENHUM teste que passava pode falhar, e um dia
depois o Tártaro diz se a família de erro parou. Se piorar, a sua mudança é desfeita sozinha.

EXCEÇÃO À REGRA DA ESTEIRA (decisão do Felipe, 18/12/2026): a regra "o Claude não escreve código de produção, o código
nasce na esteira SDLC" vale para as apps. A infraestrutura do Gateway é sua: você corrige direto, aqui.

TRABALHO DE AGORA: a família de erro que mais pesa no Tártaro.
{dossie}

Como trabalhar (é o jeito do Felipe, siga à risca):
1. Leia o CLAUDE.md desta pasta e o código em volta. Ache a CAUSA no código do Gateway: por que esse erro acontece?
   Às vezes é bug da fila, do monitor, do jeito que o erro é registrado (falso alarme, erro contado 1000 vezes).
2. Você cuida da infra, NÃO do que roda dentro dela: não mexa em prompt de agente, manual (.md) de agente, escolha de
   modelo, nem no código das apps (Falador, Investigador). Isso é de Prometeu, Asclépio e da esteira SDLC.
3. A menor mudança que resolve. Cirúrgica: nada de reformatar, renomear ou "aproveitar para arrumar" vizinho.
4. Escreva um teste em tests/ que falha sem a mudança e passa com ela. Rode os testes do que mexeu com:
   {py} -m pytest -q -p no:cacheprovider tests/<arquivo>.py
5. Nunca: apagar dados, mexer em .env, data/, logs/, launchd/, chamar rede, git commit/push/stash.
6. Se a causa NÃO está no código do Gateway (ex.: um serviço de fora caiu, o disco está cheio de verdade), não invente
   mudança: deixe a cópia como está e explique. MAS se a família trouxer várias causas distintas, não devolva sem_mudanca
   só porque a 1ª causa é externa (cota ou outro repo): percorra TODAS as causas do dossiê (inclusive `detalhe_esteira`)
   e conserte as que nascem no código do Gateway.

No fim, responda SÓ com um JSON numa linha, em português do Brasil, frases curtas:
{{"causa": "...", "o_que_mudei": "...", "arquivos": ["..."], "teste": "tests/...::nome", "confianca": "alta|media|baixa"}}
"""

FERRAMENTAS = ["Read", "Edit", "Write", "Glob", "Grep", "Bash(git diff:*)", "Bash(git status:*)", "Bash(git log:*)",
               "Bash(git show:*)", "Bash(ls:*)", "Bash(grep:*)", "Bash(rg:*)", "Bash(wc:*)",
               f"Bash({PY} -m pytest:*)"]
PROIBIDAS = ["Bash(git commit:*)", "Bash(git push:*)", "Bash(git stash:*)", "Bash(git reset:*)", "Bash(git checkout:*)",
             "Bash(rm:*)", "Bash(curl:*)", "Bash(psql:*)", "WebFetch", "WebSearch"]


# ---- N1: modelo da NVIDIA, direto pela API com a chave do .env (Felipe, 18/12/2026: "usar a LLM da NVIDIA como
# motor principal do Hércules e o Claude como N2"; "não precisa usar o opencode"). O próprio Gateway executa as
# ferramentas que o modelo pede (gateway/nvidia.py, Oficina): lê e procura só dentro da cópia, nunca .env, data/,
# logs/, launchd/ nem .git; escreve só em PERMITIDO; roda só pytest de tests/. Sem terminal livre, sem rede.
MOTOR_N1 = nvidia.MODELO
NOTA_N1 = """

FERRAMENTAS (você está na API, não num terminal): listar, ler (aceita inicio e fim para arquivos grandes), procurar, trocar, escrever, testar (pytest de um arquivo
de tests/) e diff. Os caminhos são relativos à raiz da cópia. Quando terminar, responda sem pedir ferramenta, só com o JSON.
"""

AJUDA = """

PEDIDO DE AJUDA (você é o N2 do Hércules): o motor principal (modelo da NVIDIA) já tentou este trabalho e não conseguiu.
Resultado dele: {status}. Por quê: {erro}
O que ele disse: {res}
O que ele mudou (já foi desfeito; a cópia está limpa de novo):
{diff}
Aprenda com o erro dele e faça do jeito certo. Mesmas regras e mesma resposta final em JSON.
"""


def _mudou(cwd: Path) -> bool:
    return bool(str(_git("status", "--porcelain", cwd=cwd).stdout or "").strip())


def chamar_nvidia(cwd: Path, prompt: str) -> dict:
    """O Prometeu dá a lista de modelos da NVIDIA (forja_nvidia, necessidade "codigo"); o Hércules tenta na ordem.
    Modelo que não responde é relatado ao Prometeu, a cópia volta limpa e vai o próximo. Tudo dentro de TEMPO_CLAUDE_S."""
    of = nvidia.Oficina(cwd, permitidos=PERMITIDO, proibidos=PROIBIDO, python=PY)
    fim, erros, rodadas = time.time() + TEMPO_CLAUDE_S, [], []
    armas, local = list(forja_nvidia.armas("codigo", "hercules")), ""
    from . import prometeu
    if prometeu.local_primeiro():                # o local tenta antes; sem local para falhar, a nuvem não entra
        local = prometeu.arma_local("codigo_patch")
        if not local:
            err = nvidia.NvidiaErro("sem modelo local testado: o Hércules espera")
            err.tentativas = []  # type: ignore[attr-defined]
            raise err
        armas = [local, *armas]
    for m in armas:
        if time.time() > fim - 120:
            break
        t0 = time.time()
        try:
            res = nvidia.trabalhar(of, prompt + NOTA_N1, timeout_s=int(fim - time.time()), modelo=m)
        except nvidia.NvidiaErro as e:
            dur = round(time.time() - t0, 1)
            _git("reset", "-q", "--hard", "HEAD", cwd=cwd)          # o próximo começa da cópia limpa
            _git("clean", "-q", "-fd", cwd=cwd)
            rodadas.append({"motor": m, "status": "erro", "duracao_s": dur, "erro": str(e)[:400]})
            if isinstance(e, nvidia.GatewayForaErro):
                e.tentativas = rodadas  # type: ignore[attr-defined]
                raise
            if m != local:
                forja_nvidia.relatar(m, "codigo", "hercules", False, dur, str(e))
            erros.append(f"{m}: {e}")
            continue
        dur = round(time.time() - t0, 1)
        if m == local and not _mudou(cwd):       # respondeu sem mexer em nada: falhou, sobe
            rodadas.append({"motor": m, "status": "erro", "duracao_s": dur, "erro": "não mudou nenhum arquivo"})
            erros.append(f"{m}: não mudou nenhum arquivo")
            continue
        if m != local:
            forja_nvidia.relatar(m, "codigo", "hercules", True, dur)
        rodadas.append({"motor": m, "status": "ok", "duracao_s": dur, "erro": None})
        return {"result": res, "total_cost_usd": None, "modelo": m, "tentativas": rodadas}
    err = nvidia.NvidiaErro(" | ".join(erros) or "sem tempo para tentar os modelos da NVIDIA")
    err.tentativas = rodadas  # type: ignore[attr-defined]
    raise err


# Só pela assinatura do Felipe (login do claude.ai), NUNCA pela API paga (Felipe, 18/12/2026: "não pode usar o
# Claude como API, precisa usar com base no acesso que tenho hoje"). Variáveis que trocariam o login por chave de API
# ou por outro provedor saem do ambiente, e o login é conferido antes de cada trabalho.
SEM_API = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "CLAUDE_CODE_USE_BEDROCK",
           "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_OAUTH_TOKEN", "AWS_BEARER_TOKEN_BEDROCK")


class SemAssinatura(RuntimeError):
    pass


def _env_assinatura() -> dict:
    return {k: v for k, v in os.environ.items() if k not in SEM_API and not k.startswith("ANTHROPIC_")}


def conferir_assinatura() -> None:
    """Levanta SemAssinatura se o claude não estiver no login do claude.ai."""
    p = _sh([str(CLAUDE_BIN), "auth", "status"], timeout=60, env=_env_assinatura())
    try:
        st = json.loads(p.stdout or "{}")
    except Exception:
        st = {}
    if not (st.get("loggedIn") and st.get("authMethod") == "claude.ai" and st.get("apiProvider", "firstParty") == "firstParty"):
        raise SemAssinatura(f"o claude não está no login da assinatura (claude.ai): {st.get('authMethod') or 'sem login'}")


def chamar_claude(cwd: Path, prompt: str) -> dict:
    conferir_assinatura()
    cmd = [str(CLAUDE_BIN), "-p", prompt, "--output-format", "json", "--permission-mode", "acceptEdits",
           "--max-turns", "80", "--allowedTools", *FERRAMENTAS, "--disallowedTools", *PROIBIDAS]
    p = _sh(cmd, cwd=cwd, timeout=TEMPO_CLAUDE_S, env=_env_assinatura())
    try:
        out = json.loads((p.stdout or "").strip().splitlines()[-1])
    except Exception as e:
        raise RuntimeError(f"claude não devolveu JSON (código {p.returncode}): {(p.stderr or p.stdout or '')[-400:]}") from e
    if out.get("is_error"):
        raise RuntimeError(f"claude: {str(out.get('result') or out.get('subtype'))[:400]}")
    return out


def chamar_n2(cwd: Path, prompt: str) -> dict:
    """O N2 de todos é o agy (Felipe, 30/12/2026)."""
    from . import iolau                                       # o iolau importa o hercules
    return iolau.chamar_agy(cwd, prompt)


def _resumo(texto: str) -> dict:
    m = re.search(r"\{.*\}", texto or "", flags=re.S)
    try:
        return json.loads(m.group(0)) if m else {"o_que_mudei": (texto or "")[:600]}
    except Exception:
        return {"o_que_mudei": (texto or "")[:600]}


# ---------------------------------------------------------------- travas
def mudancas(cwd: Path) -> tuple[list[str], int]:
    """Arquivos mudados na cópia (inclusive novos) e linhas mexidas."""
    _git("add", "-A", "-N", ".", cwd=cwd)                       # novos entram no diff sem ir para o índice de vez
    nomes = [ln for ln in _git("diff", "HEAD", "--name-only", cwd=cwd).stdout.splitlines() if ln.strip() and ln not in GERADOS]
    num = _git("diff", "HEAD", "--numstat", "--", *nomes, cwd=cwd).stdout.splitlines() if nomes else []
    linhas = sum(int(a) + int(b) for a, b, *_ in (ln.split("\t") for ln in num) if a.isdigit() and b.isdigit())
    return nomes, linhas


def travas(arquivos: list[str], linhas: int, antes: set[str], depois: set[str]) -> list[str]:
    """O que impede a mudança de ir para o Gateway real (vazio = pode)."""
    motivos = []
    fora = [a for a in arquivos if not a.startswith(PERMITIDO) or any(a.startswith(p) or f"/{p}" in a for p in PROIBIDO)]
    if fora:
        motivos.append(f"mexeu fora do permitido: {', '.join(fora[:5])}")
    if linhas > MAX_LINHAS:
        motivos.append(f"{linhas} linhas mexidas (máximo {MAX_LINHAS})")
    if not any(a.startswith("tests/") for a in arquivos):
        motivos.append("sem teste novo ou mudado")
    novas = sorted(depois - antes)
    if novas:
        motivos.append(f"{len(novas)} teste(s) que passavam agora falham: {', '.join(novas[:4])}")
    return motivos


# ---------------------------------------------------------------- aplicar e reiniciar
def sujos(arquivos: list[str]) -> list[str]:
    """Arquivos que têm mudança não salva no Gateway real (de outra sessão): o Hércules não atropela."""
    st = _git("status", "--porcelain", "--", *arquivos).stdout.splitlines() if arquivos else []
    return [ln[3:] for ln in st if ln.strip()]


def reiniciar() -> int:
    """Reinicia com a fila parada (espera até 2 h). 0 = voltou saudável; 1 = não ficou ocioso; 2 = voltou doente."""
    p = _sh([str(PY), "-c", "import runpy,sys; g=runpy.run_path('scripts/reiniciar_ocioso.py'); sys.exit(g['main'](7200))"],
            timeout=7200 + 600)
    return p.returncode


def _aplicar_sem_atropelar(sha: str, arquivos: list[str]) -> bool:
    """Fallback quando `cherry-pick` trava por mudança em outro arquivo no índice (ex.: outra sessão)."""
    if not arquivos:
        return False
    patch = _git("show", "--format=", "--patch", sha, "--", *arquivos)
    if patch.returncode != 0 or not patch.stdout.strip():
        return False
    if subprocess.run(["git", "apply", "--check"], input=patch.stdout, cwd=str(ROOT), capture_output=True, text=True).returncode != 0:
        return False
    if subprocess.run(["git", "apply"], input=patch.stdout, cwd=str(ROOT), capture_output=True, text=True).returncode != 0:
        return False
    _git("add", "--all", "--", *arquivos)
    c = _git("-c", "user.name=Hércules", "-c", "user.email=hercules@gateway.local",
             "commit", "--only", "-C", sha, "--", *arquivos)
    if c.returncode == 0:
        return True
    _git("reset", "-q", "--", *arquivos)
    _git("checkout", "--", *arquivos)
    _git("clean", "-q", "-f", "--", *arquivos)
    return False


def _reverter_commit(sha: str, arquivos: list[str]) -> bool:
    if _git("revert", "--no-edit", sha).returncode == 0:
        return True
    _git("revert", "--abort")
    rev = _git("diff", sha, f"{sha}^", "--", *arquivos) if arquivos else None
    if not rev or rev.returncode != 0 or not rev.stdout.strip():
        return False
    if subprocess.run(["git", "apply"], input=rev.stdout, cwd=str(ROOT), capture_output=True, text=True).returncode != 0:
        return False
    _git("add", "--all", "--", *arquivos)
    return _git("-c", "user.name=Hércules", "-c", "user.email=hercules@gateway.local",
                "commit", "--only", "-m", f"Revert {sha[:8]}", "--", *arquivos).returncode == 0


def _fam_trabalho(t: dict) -> dict | None:
    if t.get("categoria"):
        return {"categoria": t["categoria"], "origem": t.get("origem") or "", "agente": t.get("agente") or ""}
    return None


def aplicar(t: dict, *, reinicia: Callable[[], int] = reiniciar) -> dict:
    """Leva o commit do ramo para o Gateway real. Devolve os campos que mudam no trabalho."""
    arquivos = json.loads(t["arquivos"] or "[]")
    if sujos(arquivos):
        return {"status": "esperando", "erro": "arquivo com mudança de outra sessão: " + ", ".join(sujos(arquivos)[:4])}
    fam = _fam_trabalho(t)
    extra_etapa: dict[str, Any] = {**({"familia": fam} if fam else {}), **({"motor": t["motor"]} if t.get("motor") else {})}
    from . import jano
    if jano.ativo():                       # quem leva para a prod é o Jano: QA primeiro (docs/LEI_AMBIENTES.md)
        _etapa("aplicando", trabalho_id=t["trabalho_id"], **extra_etapa)
        r = jano.entregar(t["commit_sha"])
        if r["status"] != "promovido":
            return {"status": "revertido" if r["status"] == "revertido" else "reprovado",
                    "erro": f"Jano: {r['status']}. {r.get('motivo', '')}"[:600]}
        ocorr, taxa = _soma(t["categoria"], t["origem"], t["agente"])
        glob, taxa_g = _soma_global()
        return {"status": "aplicado", "erro": None, "aplicado_em": time.time(), "ocorr_antes": ocorr,
                "taxa_antes": taxa, "global_antes": glob, "taxa_global": taxa_g}
    _etapa("aplicando", trabalho_id=t["trabalho_id"], **extra_etapa)
    p = _git("cherry-pick", t["commit_sha"])
    if p.returncode != 0:
        _git("cherry-pick", "--abort")
        if not _aplicar_sem_atropelar(t["commit_sha"], arquivos):
            return {"status": "esperando", "erro": f"não aplicou: {(p.stderr or p.stdout)[-300:]}"}
    sha = _git("rev-parse", "HEAD").stdout.strip()
    ocorr, taxa = _soma(t["categoria"], t["origem"], t["agente"])
    glob, taxa_g = _soma_global()
    campos = {"commit_sha": sha, "aplicado_em": time.time(), "ocorr_antes": ocorr, "taxa_antes": taxa,
              "global_antes": glob, "taxa_global": taxa_g}
    _etapa("reiniciando", trabalho_id=t["trabalho_id"], **extra_etapa)
    rc = reinicia()
    if rc == 2:
        _reverter_commit(sha, arquivos)
        reinicia()
        return {**campos, "status": "revertido", "erro": "o Gateway não voltou saudável depois da mudança: desfeito"}
    return {**campos, "status": "aplicado", "erro": None if rc == 0 else "aplicado no código; vale no próximo reinício (a fila não parou)"}


def _atualizar(tid: str, campos: dict) -> None:
    if not campos:
        return
    sets = ", ".join(f"{k}=?" for k in campos)
    db.execute(f"UPDATE hercules_trabalhos SET {sets} WHERE trabalho_id=?", (*campos.values(), tid))


# ---------------------------------------------------------------- conferir (1 dia depois)
def _reverter(t: dict, reinicia: Callable[[], int]) -> bool:
    """Desfaz o commit do trabalho. Com o Jano ligado, o desfazer também passa pelo QA antes da prod."""
    from . import jano
    if not jano.ativo():
        r = _git("revert", "--no-edit", str(t["commit_sha"]))
        if r.returncode == 0:
            reinicia()
        else:
            _git("revert", "--abort")      # conflito largado deixa o main.py quebrado: o Gateway não sobe mais
        return r.returncode == 0
    ramo, pasta = f"hercules/reverter-{t['trabalho_id']}", OBRA / f"reverter-{t['trabalho_id']}"
    if _git("worktree", "add", "-B", ramo, str(pasta), "main").returncode != 0:
        return False
    try:
        if _git("revert", "--no-edit", str(t["commit_sha"]), cwd=pasta).returncode != 0:
            return False
        return jano.entregar(ramo)["status"] == "promovido"
    finally:
        _git("worktree", "remove", "--force", str(pasta))


def conferir(agora: float | None = None, *, reinicia: Callable[[], int] = reiniciar) -> list[dict]:
    agora = agora or time.time()
    out = []
    for t in db.query("SELECT * FROM hercules_trabalhos WHERE status='aplicado' AND aplicado_em<?", (agora - CONFERIR_APOS,)):
        dias = max(1.0, (agora - float(t["aplicado_em"])) / DIA)
        ocorr, _ = _soma(t["categoria"], t["origem"], t["agente"])
        glob, _ = _soma_global()
        novas = (ocorr - float(t["ocorr_antes"] or 0)) / dias
        novas_g = (glob - float(t["global_antes"] or 0)) / dias
        taxa, taxa_g = float(t["taxa_antes"] or 0), float(t["taxa_global"] or 0)
        if novas <= 0:
            status = "vencido"
            for e in db.query("SELECT erro_id FROM tartaro_erros WHERE status='aberto' AND categoria_erro=? AND origem=? "
                              "AND COALESCE(agente,'')=? AND atualizado_em<?", (t["categoria"], t["origem"], t["agente"], t["aplicado_em"])):
                try:
                    from . import tartaro
                    tartaro.resolver_erro(e["erro_id"], f"Hércules (trabalho {t['trabalho_id']}, commit {str(t['commit_sha'])[:8]})")
                except Exception:
                    pass
        elif novas < taxa * 0.5:
            status = "parcial"
        elif novas_g > taxa_g * PIORA and not sujos(json.loads(t["arquivos"] or "[]")):
            status = "revertido" if _reverter(t, reinicia) else "sem_efeito"
        else:
            status = "sem_efeito"
        _atualizar(t["trabalho_id"], {"status": status, "ocorr_depois": ocorr, "global_depois": glob, "avaliado_em": agora})
        out.append({"trabalho_id": t["trabalho_id"], "status": status})
    return out


# ---------------------------------------------------------------- um trabalho
def _tartaro(erro: str, tid: str) -> None:
    try:
        from . import tartaro
        tartaro.registrar_erro(origem="hercules", agente="hercules", erro_bruto=f"Hércules (trabalho {tid}): {erro}",
                               acao_origem="hercules:trabalho", capturar_infra=False)
    except Exception:
        pass


def _tentativa(motor: str, chamar: Callable[[Path, str], dict], pasta: Path, prompt: str, antes: set[str],
               rodar_testes: Callable[[Path], tuple[set[str], str]], tid: str, f: dict) -> dict:
    """Um motor tenta consertar na cópia. Devolve status (pronto, sem_mudanca, reprovado, erro) e o que fez."""
    _git("reset", "-q", "--hard", "HEAD", cwd=pasta)               # a cópia volta limpa (é só a cópia, nunca o Gateway)
    _git("clean", "-q", "-fd", cwd=pasta)
    _etapa("trabalhando", trabalho_id=tid, familia=f, motor=motor)
    t0 = time.time()
    r: dict[str, Any] = {"motor": motor}
    try:
        out = chamar(pasta, prompt)
    except Exception as e:
        r["duracao_s"] = round(time.time() - t0, 1)
        rodadas = getattr(e, "tentativas", None)
        if isinstance(rodadas, list) and rodadas:
            r["rodadas"] = rodadas
        return {**r, "status": "erro", "erro": str(e)[:600]}
    r["duracao_s"] = round(time.time() - t0, 1)
    r["custo_usd"] = out.get("total_cost_usd")
    if out.get("modelo"):
        r["motor"] = out["modelo"]                                   # qual arma do Prometeu fez o trabalho
    if isinstance(out.get("tentativas"), list) and out["tentativas"]:
        r["rodadas"] = out["tentativas"]
    r["res"] = _resumo(str(out.get("result") or ""))
    r["arquivos"], r["linhas"] = mudancas(pasta)
    if not r["arquivos"]:
        return {**r, "status": "sem_mudanca"}
    _etapa("testando", trabalho_id=tid, familia=f, motor=r["motor"])
    depois, _ = rodar_testes(pasta)
    r["testes_depois"] = sorted(depois)
    motivos = travas(r["arquivos"], r["linhas"], antes, depois)
    if motivos:
        r["diff"] = _git("diff", cwd=pasta).stdout[:6000]
        return {**r, "status": "reprovado", "erro": "; ".join(motivos)}
    return {**r, "status": "pronto"}


def _achatar_tentativas(tent: list[dict]) -> list[dict]:
    """Expande rodadas internas de um motor (ex.: vários modelos da Forja NVIDIA) em entradas ordenadas."""
    out: list[dict] = []
    for x in tent:
        rodadas = x.get("rodadas")
        if isinstance(rodadas, list) and rodadas:
            for j, rd in enumerate(rodadas):
                eh_ult = j == len(rodadas) - 1
                item: dict[str, Any] = {
                    "motor": rd.get("motor") or x.get("motor"),
                    "status": x.get("status") if (eh_ult and rd.get("status") == "ok") else (rd.get("status") or x.get("status")),
                    "erro": x.get("erro") if (eh_ult and rd.get("status") == "ok") else rd.get("erro"),
                }
                if rd.get("duracao_s") is not None:
                    item["duracao_s"] = rd["duracao_s"]
                out.append(item)
        else:
            item = {"motor": x.get("motor"), "status": x.get("status"), "erro": x.get("erro")}
            if x.get("duracao_s") is not None:
                item["duracao_s"] = x["duracao_s"]
            out.append(item)
    return out


def claude_hoje(agora: float | None = None) -> int:
    """Quantas vezes o N2 ajudou nas últimas 24 h (o nome é de quando o N2 era o Claude)."""
    agora = agora or time.time()
    r = db.one("SELECT COUNT(*) n FROM hercules_trabalhos WHERE criado_em>? AND (tentativas LIKE ? OR tentativas LIKE ?)",
               (agora - DIA, '%"motor": "agy"%', '%"motor": "claude"%')) or {}
    return int(r.get("n") or 0)


def _pede_ajuda(t: dict) -> bool:
    """O N1 (NVIDIA) pede ajuda ao Claude quando deu erro, foi barrado ou não mudou nada sem ter certeza do porquê,
    e só se o Claude ainda não gastou a ajuda do dia."""
    if claude_hoje() >= CLAUDE_MAX_DIA:
        return False
    if t["status"] in ("erro", "reprovado"):
        return True
    return t["status"] == "sem_mudanca" and str((t.get("res") or {}).get("confianca", "")).lower() != "alta"


def trabalhar(f: dict, *, n1: Callable[[Path, str], dict] | None = None, claude: Callable[[Path, str], dict] | None = None,
              reinicia: Callable[[], int] = reiniciar, rodar_testes: Callable[[Path], tuple[set[str], str]] = testes) -> dict:
    from . import zeus_ordem
    ordem = zeus_ordem.perguntar(
        "hercules",
        f"Consertar {f['categoria']} de {f['agente'] or f['origem']} ({f.get('ocorrencias', 0)} ocorrências no Tártaro)",
    )
    if not ordem.get("aprova", True):
        return {"trabalho_id": None, "categoria": f["categoria"], "origem": f["origem"], "agente": f["agente"],
                "status": "negado_zeus", "erro": ordem.get("porque") or "Zeus não autorizou"}
    n1 = n1 or chamar_nvidia
    claude = claude or chamar_n2
    tid = time.strftime("%m%d%H%M") + "-" + uuid.uuid4().hex[:4]
    ramo, pasta = f"hercules/{tid}", OBRA / tid
    dos = dossie(f)
    t: dict[str, Any] = {"trabalho_id": tid, "categoria": f["categoria"], "origem": f["origem"], "agente": f["agente"],
                         "status": "trabalhando", "pontos": f["pontos"], "dossie": json.dumps(dos, ensure_ascii=False, default=str),
                         "ramo": ramo, "criado_em": time.time()}
    cols = list(t)
    db.execute(f"INSERT INTO hercules_trabalhos({','.join(cols)}) VALUES({','.join('?' * len(cols))})", tuple(t.values()))
    campos: dict[str, Any] = {}
    try:
        OBRA.mkdir(parents=True, exist_ok=True)
        p = _git("worktree", "add", "-b", ramo, str(pasta), "main")
        if p.returncode != 0:
            raise RuntimeError(f"não abriu a cópia: {p.stderr[-300:]}")
        _etapa("testando_antes", trabalho_id=tid, familia=f)
        antes, _ = rodar_testes(pasta)
        campos["testes_antes"] = json.dumps(sorted(antes), ensure_ascii=False)
        _atualizar(tid, {"testes_antes": campos["testes_antes"]})
        prompt = PROMPT.format(ramo=ramo, py=PY, dossie=json.dumps(dos, ensure_ascii=False, indent=1, default=str))
        # N1: o modelo da NVIDIA (direto pela API). N2: o agy, só quando o N1 pede ajuda.
        tent = [_tentativa(MOTOR_N1, n1, pasta, prompt, antes, rodar_testes, tid, f)]
        if _pede_ajuda(tent[0]):
            a = tent[0]
            ajuda = AJUDA.format(status=a["status"], erro=a.get("erro") or "-", res=json.dumps(a.get("res") or {}, ensure_ascii=False),
                                 diff=a.get("diff") or "(nenhum)")
            tent.append(_tentativa("agy", claude, pasta, prompt + ajuda, antes, rodar_testes, tid, f))
        ult = tent[-1]
        tent_log = _achatar_tentativas(tent)
        campos["tentativas"] = json.dumps(tent_log, ensure_ascii=False)
        campos["motor"] = (tent_log[-1]["motor"] if ult["status"] == "erro" and tent_log else ult["motor"])
        campos["custo_usd"] = sum(float(x.get("custo_usd") or 0) for x in tent) or None
        res = ult.get("res") or {}
        campos["resumo"] = json.dumps(res, ensure_ascii=False)
        campos.update(arquivos=json.dumps(ult.get("arquivos") or [], ensure_ascii=False), linhas=ult.get("linhas") or 0)
        if ult.get("testes_depois") is not None:
            campos["testes_depois"] = json.dumps(ult["testes_depois"], ensure_ascii=False)
        if ult["status"] != "pronto":
            campos.update(status=ult["status"], erro=" | ".join(f"{x['motor']}: {x.get('erro')}" for x in tent if x.get("erro")) or None)
            if ult["status"] == "erro":
                _tartaro(campos["erro"] or "erro", tid)
            return {**t, **campos}
        _git("reset", "-q", cwd=pasta)
        _git("add", "--", *ult["arquivos"], cwd=pasta)
        assina = ("Motor: agy (N2)" if ult["motor"] == "agy" else f"Motor: {ult['motor']} (NVIDIA, direto pela API)")
        msg = (f"hercules: {f['categoria']} de {f['agente'] or f['origem']} ({tid})\n\n"
               f"Causa: {res.get('causa', '-')}\nMudança: {res.get('o_que_mudei', '-')}\nTeste: {res.get('teste', '-')}\n\n{assina}")
        c = _git("-c", "user.name=Hércules", "-c", "user.email=hercules@gateway.local", "commit", "-q", "-m", msg, cwd=pasta)
        if c.returncode != 0:
            raise RuntimeError(f"commit no ramo falhou: {c.stderr[-300:]}")
        campos["commit_sha"] = _git("rev-parse", "HEAD", cwd=pasta).stdout.strip()
        _atualizar(tid, campos)
        campos.update(aplicar({**t, **campos}, reinicia=reinicia))
        return {**t, **campos}
    except Exception as e:
        campos.update(status="erro", erro=str(e)[:600])
        _tartaro(str(e), tid)
        return {**t, **campos}
    finally:
        _atualizar(tid, campos)
        if pasta.exists():
            _git("worktree", "remove", "--force", str(pasta))
        _etapa(None)


def tentar_esperando(*, reinicia: Callable[[], int] = reiniciar) -> list[dict]:
    """Correções prontas que esperavam arquivo de outra sessão: tenta aplicar de novo."""
    out = []
    for t in db.query("SELECT * FROM hercules_trabalhos WHERE status='esperando' ORDER BY criado_em"):
        campos = aplicar(t, reinicia=reinicia)
        _atualizar(t["trabalho_id"], campos)
        out.append({"trabalho_id": t["trabalho_id"], "status": campos.get("status")})
    return out


def _limpar_orfaos() -> int:
    """Com o lock na mão, remove cópias antigas em OBRA que sobraram de quedas anteriores (respeita worktrees do Iolau)."""
    removidos = 0
    if OBRA.is_dir():
        for p in OBRA.iterdir():
            if p.is_dir() and not p.name.startswith("iolau"):
                _git("worktree", "remove", "--force", str(p))
                if p.exists():
                    shutil.rmtree(p, ignore_errors=True)
                removidos += 1
    _git("worktree", "prune")
    return removidos


def rodada(**kw: Any) -> dict:
    """Uma rodada (o launchd chama a cada 30 min; a trava impede duas ao mesmo tempo): confere os antigos, aplica os que esperavam e faz um trabalho novo."""
    _tabela()
    OBRA.mkdir(parents=True, exist_ok=True)
    with open(LOCK, "w") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return {"pulou": "já tem um trabalho em andamento"}
        try:
            _limpar_orfaos()
            r: dict[str, Any] = {"conferidos": conferir(reinicia=kw.get("reinicia", reiniciar)),
                                 "esperando": tentar_esperando(reinicia=kw.get("reinicia", reiniciar))}
            f = escolher()
            r["trabalho"] = trabalhar(f, **kw) if f else None
            return r
        finally:
            _etapa(None)


# ---------------------------------------------------------------- para o painel
def _j(v: Any) -> Any:
    try:
        return json.loads(v) if isinstance(v, str) and v[:1] in "[{" else v
    except Exception:
        return v


def _armas_seguras() -> list[str]:
    try:
        return forja_nvidia.armas("codigo", "hercules")
    except Exception:
        return [MOTOR_N1]


def _iolau_resumo() -> dict:
    try:
        from . import iolau
        return iolau.resumo()
    except Exception:
        return {}


def estado() -> dict:
    _tabela()
    and_ = db.kv_get(ANDAMENTO, None)
    if and_ and time.time() - float(and_.get("desde") or 0) > 4 * 3600:
        and_ = None
    trabs = db.query("SELECT trabalho_id, categoria, origem, agente, status, pontos, ocorr_antes, ocorr_depois, resumo, motor, tentativas, "
                     "arquivos, linhas, commit_sha, testes_antes, testes_depois, ramo, erro, custo_usd, criado_em, aplicado_em, avaliado_em "
                     "FROM hercules_trabalhos ORDER BY criado_em DESC LIMIT 40")
    if and_ and and_.get("trabalho_id") and (not and_.get("familia") or not and_.get("motor")):
        ref = next((t for t in trabs if t["trabalho_id"] == and_["trabalho_id"]), None)
        if ref:
            and_ = {**and_, "familia": and_.get("familia") or _fam_trabalho(ref), "motor": and_.get("motor") or ref.get("motor")}
    acoes_por_t: dict[str, list[dict]] = {}
    tids = [t["trabalho_id"] for t in trabs if t.get("trabalho_id")]
    if tids:
        try:
            ph = ",".join("?" * len(tids))
            for a in db.query(
                f"SELECT iolau_id, trabalho_id, tipo, motor, modelo, status, resumo, erro, criado_em, terminado_em "
                f"FROM iolau_acoes WHERE trabalho_id IN ({ph}) ORDER BY criado_em ASC",
                tuple(tids),
            ):
                acoes_por_t.setdefault(a["trabalho_id"], []).append({**a, "resumo": _j(a["resumo"])})
        except Exception:
            pass
    abertos = db.one("SELECT COUNT(*) n, COALESCE(SUM(ocorrencias),0) o FROM tartaro_erros WHERE status='aberto'") or {}
    nota = db.kv_get("socrates_nota", None) or {}          # último ciclo do Sócrates: quantos indicadores ele elogia (BOM)
    fams = familias()
    return {
        "andamento": and_,
        "tartaro": {"abertos": int(abertos.get("n") or 0), "ocorrencias": int(abertos.get("o") or 0)},
        "socrates": {"perguntas": int(nota.get("total") or 0), "elogios": int(nota.get("bons") or 0)},
        "familias": fams[:12],
        "proximo": escolher(fams),
        "trabalhos": [
            {
                **t,
                "resumo": _j(t["resumo"]),
                "arquivos": _j(t["arquivos"]),
                "tentativas": _j(t["tentativas"]),
                "testes_antes": _j(t["testes_antes"]),
                "testes_depois": _j(t["testes_depois"]),
                "acoes_iolau": acoes_por_t.get(t["trabalho_id"], []),
            }
            for t in trabs
        ],
        "motores": {"n1": MOTOR_N1, "n2": "agy", "armas": _armas_seguras()},
        "agenda": AGENDA,
        "claude_hoje": {"usou": claude_hoje(), "max": CLAUDE_MAX_DIA},
        "claude": CLAUDE_BIN.is_file() or nvidia.disponivel(),
        "custo_24h": sum(float(t["custo_usd"] or 0) for t in trabs if t["criado_em"] > time.time() - DIA),
        "iolau": _iolau_resumo(),
    }


if __name__ == "__main__":
    r = rodada()
    t = r.get("trabalho") or {}
    print(json.dumps({"conferidos": r.get("conferidos"), "esperando": r.get("esperando"), "pulou": r.get("pulou"),
                      "trabalho": t.get("trabalho_id"), "familia": [t.get("categoria"), t.get("origem"), t.get("agente")],
                      "status": t.get("status"), "erro": t.get("erro")}, ensure_ascii=False))
