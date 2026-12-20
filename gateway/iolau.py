"""🛡️ Iolau: o parceiro do Hércules (Felipe, 20/12/2026).

Ajuda o 💪 Hércules a nunca ficar travado:
  1. Higiene: limpa cópias/worktrees órfãos em ~/.hercules quando o Hércules não está rodando.
  2. Destrava `esperando`: separa sujeira gerada por teste (ex.: docs/TARTARO_LLMS.md) dos arquivos reais,
     retesta na cópia e aplica sem atropelar mudanças de outra sessão; fecha trabalhos obsoletos/já aplicados.
  3. Corrige travas do próprio Hércules (`origem='hercules'` no Tártaro que seja bug de código/infra).
  4. Braço reserva: se o Hércules travou por queda da NVIDIA + limite do Claude, ataca a família prioritária
     do Olimpo numa cópia separada passando pelas mesmas travas.

Cadeia de motores (para o Iolau sempre conseguir rodar):
  1º `agy` (respeitando cota em `agy_cota`) -> 2º `claude` (assinatura) -> 3º modelo local pela fila de IA.

Rodar: .venv/bin/python -m gateway.iolau   (launchd/com.flose.gateway-iolau.plist, a cada 30 min)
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

from . import audit, cura, db, hercules, nvidia

LOCK = hercules.OBRA / "iolau.lock"
ANDAMENTO = "iolau_andamento"
AGENDA = "a cada 30 min (parceiro do Hércules)"
TEMPO_AGENTE_S = 20 * 60
PRAZO_ESPERANDO_S = 48 * 3600
FALHAS_PARA_RESERVA = 2
MIN_RESERVA_S = 1800
MODELO_LOCAL = "qwen2.5-coder:7b"

PROMPT_CONSERTO = """Você é 🛡️ Iolau, o parceiro do 💪 Hércules na infraestrutura do Gateway (~/Gateway).
O Hércules travou ou falhou no próprio código/infraestrutura. Sua missão é destravar o Hércules com segurança.

Você está numa CÓPIA SEPARADA (git worktree, ramo {ramo}). O que mudar só entra no Gateway real depois de passar
pela suíte inteira de testes (nenhuma regressão) e sem atropelar arquivos com mudança de outra sessão.

PROBLEMA DETECTADO:
{dossie}

Regras:
1. Leia `CLAUDE.md` e os arquivos ligados ao Hércules (`gateway/hercules.py`, `gateway/nvidia.py`, `gateway/forja_nvidia.py`).
2. Se o erro for apenas serviço externo fora do ar (ex.: API da NVIDIA fora do ar ou limite de 5 h do Claude),
   NÃO invente mudança no código: deixe a cópia intacta e explique.
3. Faça a menor mudança cirúrgica possível e escreva/atualize um teste em `tests/` que prove o conserto.
4. Rode os testes do que mexeu com: `{py} -m pytest -q -p no:cacheprovider tests/<arquivo>.py`.
5. Nunca apague dados, não mexa em `.env`, `data/`, `logs/`, `launchd/`, nem faça git commit/push/stash.

Responda no final SÓ com um JSON numa linha em português do Brasil:
{{"causa": "...", "o_que_mudei": "...", "arquivos": ["..."], "teste": "tests/...::nome", "confianca": "alta|media|baixa"}}
"""


def _tabela() -> None:
    hercules._tabela()
    db.execute(
        """CREATE TABLE IF NOT EXISTS iolau_acoes (
            iolau_id TEXT PRIMARY KEY,
            tipo TEXT NOT NULL,
            trabalho_id TEXT,
            erro_id TEXT,
            motor TEXT,
            modelo TEXT,
            status TEXT NOT NULL,
            resumo TEXT,
            arquivos TEXT,
            commit_sha TEXT,
            erro TEXT,
            criado_em DOUBLE PRECISION NOT NULL,
            terminado_em DOUBLE PRECISION)"""
    )


def _etapa(etapa: str | None, **mais: Any) -> None:
    db.kv_set(ANDAMENTO, {"etapa": etapa, "desde": time.time(), **mais} if etapa else None)


def _sh(cmd: list[str], cwd: Path | str | None = None, timeout: int = 600,
        env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(cwd or hercules.ROOT), capture_output=True, text=True, timeout=timeout, env=env)


def _git(*args: str, cwd: Path | str | None = None, timeout: int = 120) -> subprocess.CompletedProcess:
    return _sh(["git", *args], cwd=cwd or hercules.ROOT, timeout=timeout)


def _hercules_livre() -> bool:
    """True se o Hércules não está com o lock ativo agora."""
    hercules.OBRA.mkdir(parents=True, exist_ok=True)
    with open(hercules.LOCK, "w") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(fh, fcntl.LOCK_UN)
            return True
        except BlockingIOError:
            return False


def _registrar_acao(tipo: str, status: str, *, trabalho_id: str | None = None, erro_id: str | None = None,
                    motor: str | None = None, modelo: str | None = None, resumo: Any = None,
                    arquivos: list[str] | None = None, commit_sha: str | None = None, erro: str | None = None,
                    criado_em: float | None = None) -> str:
    _tabela()
    iid = time.strftime("%m%d%H%M") + "-" + uuid.uuid4().hex[:4]
    if modelo:
        db.garantir_modelo(modelo)
    # garante integridade das FKs mesmo em mocks/testes isolados
    tid_fk = trabalho_id if (trabalho_id and db.one("SELECT 1 FROM hercules_trabalhos WHERE trabalho_id=?", (trabalho_id,))) else None
    eid_fk = erro_id if (erro_id and db.one("SELECT 1 FROM tartaro_erros WHERE erro_id=?", (erro_id,))) else None
    res_txt = json.dumps(resumo, ensure_ascii=False) if isinstance(resumo, (dict, list)) else (str(resumo) if resumo else None)
    arq_txt = json.dumps(arquivos, ensure_ascii=False) if arquivos is not None else None
    agora = time.time()
    db.execute(
        "INSERT INTO iolau_acoes(iolau_id, tipo, trabalho_id, erro_id, motor, modelo, status, resumo, arquivos, "
        "commit_sha, erro, criado_em, terminado_em) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (iid, tipo, tid_fk, eid_fk, motor, modelo, status, res_txt, arq_txt, commit_sha,
         (erro or "")[:600] or None, criado_em or agora, agora),
    )
    audit.record("iolau", tipo, target=trabalho_id or erro_id or tipo, kind=motor or "deterministico",
                 status="ok" if status in ("aplicado", "limpo", "superado", "resolvido") else "error" if status == "erro" else "ok",
                 error=(erro or "")[:240] or None)
    return iid


def _tartaro(erro: str, contexto: str = "") -> None:
    try:
        from . import tartaro
        tartaro.registrar_erro(origem="iolau", agente="iolau", erro_bruto=f"Iolau ({contexto}): {erro}",
                               acao_origem="iolau:socorro", capturar_infra=False)
    except Exception:
        pass


# ---------------------------------------------------------------- 1. higiene
def _limpar_iolau_orfaos() -> int:
    removidos = 0
    if hercules.OBRA.is_dir():
        for p in hercules.OBRA.iterdir():
            if p.is_dir() and p.name.startswith("iolau"):
                _git("worktree", "remove", "--force", str(p))
                if p.exists():
                    shutil.rmtree(p, ignore_errors=True)
                removidos += 1
    return removidos


def higiene() -> dict:
    """Remove cópias órfãs de ~/.hercules e limpa andamento expirado quando o Hércules está livre."""
    removidos = _limpar_iolau_orfaos()
    and_limpo = False
    if _hercules_livre():
        removidos += hercules._limpar_orfaos()
        and_ = db.kv_get(hercules.ANDAMENTO, None)
        if and_ and time.time() - float(and_.get("desde") or 0) > 4 * 3600:
            hercules._etapa(None)
            and_limpo = True
    if removidos or and_limpo:
        _registrar_acao("higiene", "limpo", resumo={"worktrees_removidos": removidos, "andamento_limpo": and_limpo})
    return {"worktrees_removidos": removidos, "andamento_limpo": and_limpo}


# ---------------------------------------------------------------- 2. destravar esperando
def _arquivos_do_commit(sha: str) -> list[str]:
    p = _git("diff-tree", "--no-commit-id", "--name-only", "-r", sha)
    if p.returncode != 0:
        return []
    return [ln.strip() for ln in p.stdout.splitlines() if ln.strip()]


def _ja_aplicado(sha: str, arquivos: list[str]) -> bool:
    """True se HEAD já tem exatamente o mesmo conteúdo do commit para todos os arquivos reais."""
    if not arquivos:
        return False
    p = _git("diff", "HEAD", sha, "--", *arquivos)
    return p.returncode == 0 and not p.stdout.strip()


def _aplicar_somente_reais(t: dict, reais: list[str], *, reinicia: Callable[[], int],
                           rodar_testes: Callable[[Path], tuple[set[str], str]]) -> dict:
    """Extrai de `commit_sha` apenas os arquivos reais (sem GERADOS), valida na cópia e aplica no Gateway real."""
    tid = t["trabalho_id"]
    pasta = hercules.OBRA / f"iolau-esp-{tid}"
    ramo = f"iolau/esp-{tid}-{uuid.uuid4().hex[:4]}"
    hercules.OBRA.mkdir(parents=True, exist_ok=True)
    p = _git("worktree", "add", "-b", ramo, str(pasta), "HEAD")
    if p.returncode != 0:
        return {"status": "esperando", "erro": f"iolau não abriu cópia: {p.stderr[-250:]}"}
    res_apl: dict[str, Any] = {}
    try:
        antes, _ = rodar_testes(pasta)
        diff_p = _git("show", "--format=", "--patch", t["commit_sha"], "--", *reais)
        if diff_p.returncode != 0 or not diff_p.stdout.strip():
            return {"status": "esperando", "erro": "iolau não conseguiu extrair diff limpo dos arquivos reais"}
        ap = subprocess.run(["git", "apply", "--3way"], input=diff_p.stdout, cwd=str(pasta),
                            capture_output=True, text=True, timeout=60)
        if ap.returncode != 0:
            return {"status": "esperando", "erro": f"conflito ao recriar patch limpo: {(ap.stderr or ap.stdout)[-250:]}"}
        _git("reset", "-q", cwd=pasta)
        arqs, linhas = hercules.mudancas(pasta)
        depois, _ = rodar_testes(pasta)
        motivos = hercules.travas(arqs, linhas, antes, depois)
        if motivos:
            return {"status": "reprovado", "erro": f"iolau barrou ao limpar commit: {'; '.join(motivos)}"}
        _git("reset", "-q", cwd=pasta)
        _git("add", "--", *arqs, cwd=pasta)
        msg = (f"iolau: destrava {t['categoria']} de {t['agente'] or t['origem']} ({tid})\n\n"
               f"Removeu artefatos gerados do commit original {str(t['commit_sha'])[:8]}.")
        c = _git("-c", "user.name=Iolau", "-c", "user.email=iolau@gateway.local", "commit", "-q", "-m", msg, cwd=pasta)
        if c.returncode != 0:
            return {"status": "esperando", "erro": f"iolau não commitou patch limpo: {c.stderr[-250:]}"}
        novo_sha = _git("rev-parse", "HEAD", cwd=pasta).stdout.strip()
        res_apl = _aplicar_com_trava({**t, "commit_sha": novo_sha, "arquivos": json.dumps(arqs, ensure_ascii=False)},
                                     reinicia=reinicia)
        if res_apl.get("status") == "esperando":
            res_apl.setdefault("commit_sha", novo_sha)
        return res_apl
    finally:
        if pasta.exists():
            _git("worktree", "remove", "--force", str(pasta))
        if res_apl.get("status") != "esperando":
            _git("branch", "-D", ramo)


def _aplicar_com_trava(t: dict, *, reinicia: Callable[[], int]) -> dict:
    """Segura o lock do Hércules durante o cherry-pick/reinício para não colidir com uma rodada paralela."""
    hercules.OBRA.mkdir(parents=True, exist_ok=True)
    with open(hercules.LOCK, "w") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return {"status": "esperando", "erro": "iolau aguardando o Hércules terminar a rodada atual"}
        return hercules.aplicar(t, reinicia=reinicia)


def destravar_esperando(*, agora: float | None = None, reinicia: Callable[[], int] = hercules.reiniciar,
                        rodar_testes: Callable[[Path], tuple[set[str], str]] = hercules.testes) -> list[dict]:
    """Desata trabalhos em `esperando`: limpa artefatos gerados, fecha já aplicados/vencidos e tenta aplicar."""
    agora = agora or time.time()
    out = []
    for t in db.query("SELECT * FROM hercules_trabalhos WHERE status='esperando' ORDER BY criado_em"):
        tid = t["trabalho_id"]
        sha = str(t.get("commit_sha") or "").strip()
        arqs_commit = _arquivos_do_commit(sha) if sha else []
        arqs_decl = json.loads(t.get("arquivos") or "[]")
        todos = arqs_commit or arqs_decl
        reais = [a for a in todos if a not in hercules.GERADOS]
        tem_gerado = any(a in hercules.GERADOS for a in todos)

        if not sha or not reais:
            campos = {"status": "sem_mudanca", "erro": "iolau: commit sem arquivo real para aplicar"}
            hercules._atualizar(tid, campos)
            _registrar_acao("destravar_esperando", "superado", trabalho_id=tid, resumo=campos["erro"])
            out.append({"trabalho_id": tid, "status": "sem_mudanca"})
            continue

        if _ja_aplicado(sha, reais):
            campos = {"status": "sem_efeito", "erro": "iolau: mudança já estava aplicada no Gateway", "avaliado_em": agora}
            hercules._atualizar(tid, campos)
            _registrar_acao("destravar_esperando", "superado", trabalho_id=tid, arquivos=reais, resumo=campos["erro"])
            out.append({"trabalho_id": tid, "status": "sem_efeito"})
            continue

        sujos = hercules.sujos(reais)
        if not sujos:
            if tem_gerado:
                campos = _aplicar_somente_reais(t, reais, reinicia=reinicia, rodar_testes=rodar_testes)
            else:
                campos = _aplicar_com_trava({**t, "arquivos": json.dumps(reais, ensure_ascii=False)}, reinicia=reinicia)
            hercules._atualizar(tid, campos)
            st = campos.get("status") or "esperando"
            _registrar_acao("destravar_esperando", st if st == "aplicado" else "erro" if st == "reprovado" else "aguardando",
                            trabalho_id=tid, arquivos=reais, commit_sha=campos.get("commit_sha"),
                            erro=campos.get("erro"), resumo="destravado e aplicado" if st == "aplicado" else campos.get("erro"))
            out.append({"trabalho_id": tid, "status": st})
            continue

        # Arquivos ainda em uso por outra sessão: nunca atropela; expira após PRAZO_ESPERANDO_S
        if float(t.get("criado_em") or agora) < agora - PRAZO_ESPERANDO_S:
            msg = f"iolau: expirou após 48h esperando arquivo de outra sessão ({', '.join(sujos[:3])})"
            hercules._atualizar(tid, {"status": "sem_efeito", "erro": msg, "avaliado_em": agora})
            _registrar_acao("destravar_esperando", "superado", trabalho_id=tid, arquivos=reais, erro=msg)
            out.append({"trabalho_id": tid, "status": "sem_efeito"})
        else:
            out.append({"trabalho_id": tid, "status": "esperando", "sujos": sujos})
    return out


# ---------------------------------------------------------------- 3. cadeia de motores do Iolau
def chamar_agy(cwd: Path, prompt: str) -> dict:
    ate = cura.sem_cota_ate()
    if ate:
        raise cura.AgySemCota(f"agy sem cota até {time.strftime('%d/%m %H:%M', time.localtime(ate))}")
    if not cura.AGY_BIN.is_file():
        raise RuntimeError(f"agy não encontrado em {cura.AGY_BIN}")
    cmd = [
        str(cura.AGY_BIN), f"--print={prompt}", f"--print-timeout={TEMPO_AGENTE_S // 60}m",
        "--mode=accept-edits", "--dangerously-skip-permissions", "--disable-slash-commands",
        "--output-format=json", "--add-dir", str(cwd),
    ]
    p = _sh(cmd, cwd=cwd, timeout=TEMPO_AGENTE_S + 60)
    linhas = [ln for ln in (p.stdout or "").splitlines() if ln.strip().startswith("{")]
    try:
        out = json.loads(linhas[-1])
    except Exception as e:
        raise RuntimeError(f"agy não devolveu JSON (código {p.returncode}): {(p.stdout or p.stderr or '')[-350:]}") from e
    if out.get("status") == "ERROR" or out.get("error"):
        msg = str(out.get("error") or out.get("result") or "erro sem mensagem")
        if "quota" in msg.lower() or "RESOURCE_EXHAUSTED" in msg:
            cura._anotar_cota(msg)
            raise cura.AgySemCota(f"agy sem cota: {msg[:300]}")
        raise RuntimeError(f"agy: {msg[:350]}")
    txt = out.get("response") if out.get("response") is not None else out.get("result")
    return {"result": json.dumps(txt, ensure_ascii=False) if isinstance(txt, dict) else str(txt or ""),
            "total_cost_usd": out.get("total_cost_usd"), "modelo": None}


def _modelo_local_codigo() -> str:
    try:
        from . import prometeu
        esc = prometeu.escolher_arma_para_tarefa("codigo_patch", categoria="iolau")
        return str(esc.get("model") or MODELO_LOCAL)
    except Exception:
        return MODELO_LOCAL


def chamar_local(cwd: Path, prompt: str) -> dict:
    """Última linha de defesa: modelo local pela fila de IA do Gateway com a Oficina travada."""
    modelo = _modelo_local_codigo()
    of = nvidia.Oficina(cwd, permitidos=hercules.PERMITIDO, proibidos=hercules.PROIBIDO, python=hercules.PY)

    def _chamar(msgs: list[dict], *, ferramentas: list[dict] | None = None, timeout_s: float = 300,
                modelo: str = modelo, quem: str = "iolau") -> dict:
        payload: dict[str, Any] = {"messages": msgs, "options": {"num_ctx": 8192, "num_predict": 4096, "temperature": 0.2}}
        if ferramentas:
            payload["tools"] = ferramentas
        msg = nvidia._pela_fila("iolau", modelo, payload, timeout_s, f"iolau: {modelo}")
        if not msg.get("tool_calls") and not str(msg.get("content") or "").strip():
            raise nvidia.NvidiaErro(f"{modelo} respondeu vazio")
        return msg

    res = nvidia.trabalhar(of, prompt + hercules.NOTA_N1, timeout_s=TEMPO_AGENTE_S, max_passos=40,
                          chamar=_chamar, modelo=modelo, quem="iolau")
    return {"result": res, "total_cost_usd": None, "modelo": modelo}


def _chamar_cadeia(cwd: Path, prompt: str, *, motores: list[tuple[str, Callable[[Path, str], dict]]] | None = None) -> tuple[str, dict]:
    cadeia = motores or [
        ("agy", chamar_agy),
        ("claude", hercules.chamar_claude),
        ("local", chamar_local),
    ]
    erros = []
    for nome, fn in cadeia:
        _git("reset", "-q", "--hard", "HEAD", cwd=cwd)
        _git("clean", "-q", "-fd", cwd=cwd)
        try:
            out = fn(cwd, prompt)
            return nome, out
        except Exception as e:
            erros.append(f"{nome}: {str(e)[:220]}")
    raise RuntimeError(" | ".join(erros) or "nenhum motor disponível")


# ---------------------------------------------------------------- 4. diagnosticar e destravar com IA
_EXTERNO_RE = re.compile(r"NVIDIA (?:fora do ar|não respondeu|HTTP 50[24]|falhou)|5-hour limit|usage limit|Timed out waiting", re.I)


def _erros_codigo_hercules(agora: float) -> list[dict]:
    rows = db.query(
        "SELECT erro_id, categoria_erro, ocorrencias, motivo, erro_bruto, atualizado_em "
        "FROM tartaro_erros WHERE origem='hercules' AND status='aberto' AND atualizado_em>? "
        "ORDER BY atualizado_em DESC LIMIT 10",
        (agora - 3 * hercules.DIA,),
    )
    return [r for r in rows if not _EXTERNO_RE.search(f"{r.get('motivo') or ''} {r.get('erro_bruto') or ''}")]


def _limpar_erros_externos_superados(agora: float) -> int:
    """Se o Hércules voltou a completar trabalhos recentemente, fecha erros antigos de rede/cota dele no Tártaro."""
    ult_ok = db.one("SELECT MAX(criado_em) u FROM hercules_trabalhos WHERE status IN ('aplicado','vencido','sem_mudanca')") or {}
    u = float(ult_ok.get("u") or 0)
    if not u:
        return 0
    fechados = 0
    for r in db.query("SELECT erro_id, motivo, erro_bruto, atualizado_em FROM tartaro_erros "
                      "WHERE origem='hercules' AND status='aberto'"):
        if float(r["atualizado_em"] or 0) < u and _EXTERNO_RE.search(f"{r.get('motivo') or ''} {r.get('erro_bruto') or ''}"):
            try:
                from . import tartaro
                tartaro.resolver_erro(r["erro_id"], "Iolau: Hércules voltou a rodar após falha externa transitória")
                fechados += 1
            except Exception:
                pass
    return fechados


def _hercules_travado_por_motor(agora: float) -> bool:
    """True se os últimos trabalhos do Hércules em 6h só falharam ou ficaram travados sem confiança alta."""
    ult = db.query(
        "SELECT status, resumo FROM hercules_trabalhos WHERE criado_em>? ORDER BY criado_em DESC LIMIT ?",
        (agora - 6 * 3600, FALHAS_PARA_RESERVA),
    )
    if len(ult) < FALHAS_PARA_RESERVA:
        return False
    for r in ult:
        if r["status"] in ("erro", "reprovado"):
            continue
        if r["status"] == "sem_mudanca":
            res = hercules._j(r.get("resumo") or "{}")
            conf = str(res.get("confianca", "")).lower() if isinstance(res, dict) else ""
            if conf != "alta":
                continue
        return False
    return True


def _ja_rodou_ia_recente(agora: float) -> bool:
    r = db.one("SELECT MAX(criado_em) u FROM iolau_acoes WHERE motor IS NOT NULL") or {}
    return bool(r.get("u") and float(r["u"]) > agora - MIN_RESERVA_S)


def _executar_em_copia(tipo: str, prompt_fn: Callable[[str], str], *, trabalho_id: str | None = None,
                       erro_id: str | None = None, motores: list[tuple[str, Callable[[Path, str], dict]]] | None = None,
                       reinicia: Callable[[], int] = hercules.reiniciar,
                       rodar_testes: Callable[[Path], tuple[set[str], str]] = hercules.testes,
                       meta_trabalho: dict | None = None) -> dict:
    """Abre cópia isolada, roda cadeia de motores (agy -> claude -> local), valida travas do Hércules e aplica."""
    iid = time.strftime("%m%d%H%M") + "-" + uuid.uuid4().hex[:4]
    ramo, pasta = f"iolau/{iid}", hercules.OBRA / f"iolau-{iid}"
    hercules.OBRA.mkdir(parents=True, exist_ok=True)
    p = _git("worktree", "add", "-b", ramo, str(pasta), "HEAD")
    if p.returncode != 0:
        err = f"não abriu cópia: {p.stderr[-250:]}"
        _registrar_acao(tipo, "erro", trabalho_id=trabalho_id, erro_id=erro_id, erro=err)
        return {"status": "erro", "erro": err}

    st = "erro"
    try:
        _etapa("testando_antes", tipo=tipo, ramo=ramo)
        antes, _ = rodar_testes(pasta)
        prompt = prompt_fn(ramo)
        _etapa("trabalhando", tipo=tipo, ramo=ramo)
        motor, out = _chamar_cadeia(pasta, prompt, motores=motores)
        modelo = out.get("modelo")
        res = hercules._resumo(str(out.get("result") or ""))
        arqs, linhas = hercules.mudancas(pasta)
        if not arqs:
            _registrar_acao(tipo, "sem_mudanca", trabalho_id=trabalho_id, erro_id=erro_id,
                            motor=motor, modelo=modelo, resumo=res)
            return {"status": "sem_mudanca", "motor": motor, "resumo": res}

        _etapa("testando", tipo=tipo, motor=motor)
        depois, _ = rodar_testes(pasta)
        motivos = hercules.travas(arqs, linhas, antes, depois)
        if motivos:
            err = "; ".join(motivos)
            _registrar_acao(tipo, "reprovado", trabalho_id=trabalho_id, erro_id=erro_id,
                            motor=motor, modelo=modelo, resumo=res, arquivos=arqs, erro=err)
            return {"status": "reprovado", "motor": motor, "erro": err}

        _git("reset", "-q", cwd=pasta)
        _git("add", "--", *arqs, cwd=pasta)
        msg = (f"iolau: {tipo} ({iid})\n\nCausa: {res.get('causa', '-')}\n"
               f"Mudança: {res.get('o_que_mudei', '-')}\nTeste: {res.get('teste', '-')}\n\nMotor: {motor}")
        c = _git("-c", "user.name=Iolau", "-c", "user.email=iolau@gateway.local", "commit", "-q", "-m", msg, cwd=pasta)
        if c.returncode != 0:
            raise RuntimeError(f"commit falhou: {c.stderr[-250:]}")
        sha = _git("rev-parse", "HEAD", cwd=pasta).stdout.strip()

        # Se for braço reserva para uma família do Olimpo, registra também em hercules_trabalhos para conferência em 20h
        if meta_trabalho is not None:
            tid_h = time.strftime("%m%d%H%M") + "-" + uuid.uuid4().hex[:4]
            dos = meta_trabalho["dossie"]
            f = meta_trabalho["familia"]
            db.execute(
                "INSERT INTO hercules_trabalhos(trabalho_id, categoria, origem, agente, status, pontos, dossie, resumo, "
                "arquivos, linhas, ramo, commit_sha, testes_antes, testes_depois, criado_em, motor) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (tid_h, f["categoria"], f["origem"], f["agente"], "trabalhando", f["pontos"],
                 json.dumps(dos, ensure_ascii=False, default=str), json.dumps(res, ensure_ascii=False),
                 json.dumps(arqs, ensure_ascii=False), linhas, ramo, sha,
                 json.dumps(sorted(antes), ensure_ascii=False), json.dumps(sorted(depois), ensure_ascii=False),
                 time.time(), f"iolau:{motor}"),
            )
            campos = _aplicar_com_trava({"trabalho_id": tid_h, "categoria": f["categoria"], "origem": f["origem"],
                                       "agente": f["agente"], "commit_sha": sha,
                                       "arquivos": json.dumps(arqs, ensure_ascii=False)}, reinicia=reinicia)
            hercules._atualizar(tid_h, campos)
            trabalho_id = tid_h
            st = campos.get("status") or "erro"
            sha_final = campos.get("commit_sha") or sha
            err_final = campos.get("erro")
        else:
            campos = _aplicar_com_trava({"trabalho_id": iid, "categoria": "infra", "origem": "hercules",
                                       "agente": "hercules", "commit_sha": sha,
                                       "arquivos": json.dumps(arqs, ensure_ascii=False)}, reinicia=reinicia)
            st = campos.get("status") or "erro"
            sha_final = campos.get("commit_sha") or sha
            err_final = campos.get("erro")

        _registrar_acao(tipo, st, trabalho_id=trabalho_id, erro_id=erro_id, motor=motor, modelo=modelo,
                        resumo=res, arquivos=arqs, commit_sha=sha_final, erro=err_final)
        if st == "aplicado" and erro_id:
            try:
                from . import tartaro
                tartaro.resolver_erro(erro_id, f"Iolau ({iid}, motor {motor})")
            except Exception:
                pass
        return {"status": st, "motor": motor, "trabalho_id": trabalho_id, "arquivos": arqs, "commit_sha": sha_final, "erro": err_final}
    except Exception as e:
        err = str(e)[:600]
        _registrar_acao(tipo, "erro", trabalho_id=trabalho_id, erro_id=erro_id, erro=err)
        _tartaro(err, tipo)
        return {"status": "erro", "erro": err}
    finally:
        if pasta.exists():
            _git("worktree", "remove", "--force", str(pasta))
        if st != "esperando":
            _git("branch", "-D", ramo)
        _etapa(None)


def socorrer_com_ia(*, agora: float | None = None, forcar: bool = False,
                    motores: list[tuple[str, Callable[[Path, str], dict]]] | None = None,
                    reinicia: Callable[[], int] = hercules.reiniciar,
                    rodar_testes: Callable[[Path], tuple[set[str], str]] = hercules.testes) -> dict | None:
    """Se há erro de código no Hércules, corrige; senão, se o Hércules travou por motor, assume como braço reserva."""
    agora = agora or time.time()
    if not forcar and _ja_rodou_ia_recente(agora):
        return {"pulou": "já ajudou há menos de 30 min"}

    erros_cod = _erros_codigo_hercules(agora)
    if erros_cod:
        e = erros_cod[0]
        dossie = {"erro_hercules": e, "hercules_recentes": db.query(
            "SELECT trabalho_id, categoria, origem, agente, status, motor, erro, criado_em "
            "FROM hercules_trabalhos ORDER BY criado_em DESC LIMIT 6"
        )}
        return _executar_em_copia(
            "consertar_hercules",
            lambda ramo: PROMPT_CONSERTO.format(ramo=ramo, py=hercules.PY,
                                              dossie=json.dumps(dossie, ensure_ascii=False, indent=1, default=str)),
            erro_id=e["erro_id"], motores=motores, reinicia=reinicia, rodar_testes=rodar_testes,
        )

    if forcar or _hercules_travado_por_motor(agora):
        f = hercules.escolher(agora=agora)
        if not f:
            return None
        dos = hercules.dossie(f)
        return _executar_em_copia(
            "braco_reserva",
            lambda ramo: hercules.PROMPT.format(ramo=ramo, py=hercules.PY,
                                                dossie=json.dumps(dos, ensure_ascii=False, indent=1, default=str)),
            motores=motores, reinicia=reinicia, rodar_testes=rodar_testes,
            meta_trabalho={"familia": f, "dossie": dos},
        )
    return None


def rodada(*, forcar_ia: bool = False, **kw: Any) -> dict:
    """Uma rodada do 🛡️ Iolau: higiene, destrava esperando e socorre o Hércules se travou."""
    _tabela()
    hercules.OBRA.mkdir(parents=True, exist_ok=True)
    with open(LOCK, "w") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return {"pulou": "Iolau já está em execução"}
        try:
            hig = higiene()
            esp = destravar_esperando(reinicia=kw.get("reinicia", hercules.reiniciar),
                                      rodar_testes=kw.get("rodar_testes", hercules.testes))
            fechados = _limpar_erros_externos_superados(time.time())
            soc = socorrer_com_ia(forcar=forcar_ia, **kw)
            return {"higiene": hig, "esperando": esp, "erros_superados": fechados, "socorro": soc}
        finally:
            _etapa(None)


def resumo() -> dict:
    """Resumo do Iolau para a aba Hércules do painel."""
    _tabela()
    and_ = db.kv_get(ANDAMENTO, None)
    if and_ and time.time() - float(and_.get("desde") or 0) > 4 * 3600:
        and_ = None
    acoes = db.query("SELECT iolau_id, tipo, trabalho_id, erro_id, motor, modelo, status, resumo, arquivos, "
                     "commit_sha, erro, criado_em, terminado_em FROM iolau_acoes ORDER BY criado_em DESC LIMIT 15")
    erros_abertos = db.one("SELECT COUNT(*) n FROM tartaro_erros WHERE origem='hercules' AND status='aberto'") or {}
    return {
        "andamento": and_,
        "agenda": AGENDA,
        "erros_hercules_abertos": int(erros_abertos.get("n") or 0),
        "acoes": [{**a, "resumo": hercules._j(a["resumo"]), "arquivos": hercules._j(a["arquivos"])} for a in acoes],
        "motores": ["agy", "claude (assinatura)", _modelo_local_codigo()],
    }


if __name__ == "__main__":
    import sys
    print(json.dumps(rodada(forcar_ia="--forcar" in sys.argv[1:]), ensure_ascii=False, default=str))
