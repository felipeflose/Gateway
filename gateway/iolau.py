"""🛡️ Iolau: o parceiro do 💪 Hércules e do ⚕️ Asclépio (Felipe, 20/12/2026).

Ajuda o 💪 Hércules e o ⚕️ Asclépio a nunca ficarem travados:
  1. Higiene: limpa cópias/worktrees órfãos em ~/.hercules quando o Hércules não está rodando.
  2. Destrava `esperando`: separa sujeira gerada por teste (ex.: docs/TARTARO_LLMS.md) dos arquivos reais,
     retesta na cópia e aplica sem atropelar mudanças de outra sessão; fecha trabalhos obsoletos/já aplicados.
  3. Corrige travas do Hércules e do Asclépio (`origem IN ('hercules', 'cura')` no Tártaro que seja bug de código).
  4. Braço reserva do Hércules (se travou por queda da NVIDIA + limite do Claude) e N2 reserva do Asclépio
     (se a consulta diária deu `erro` por falta de motor).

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
AGENDA = "a cada 30 min (parceiro do Hércules e do Asclépio)"
TEMPO_AGENTE_S = 20 * 60
PRAZO_ESPERANDO_S = 48 * 3600
FALHAS_PARA_RESERVA = 2
MIN_RESERVA_S = 1800
MIN_ASCLEPIO_S = 3600
MODELO_LOCAL = "qwen2.5-coder:7b"

PROMPT_CONSERTO = """Você é 🛡️ Iolau, o parceiro do 💪 Hércules e do ⚕️ Asclépio na infraestrutura do Gateway (~/Gateway).
Um dos dois travou ou falhou no próprio código/infraestrutura. Sua missão é destravar com segurança.

Você está numa CÓPIA SEPARADA (git worktree, ramo {ramo}). O que mudar só entra no Gateway real depois de passar
pela suíte inteira de testes (nenhuma regressão) e sem atropelar arquivos com mudança de outra sessão.

PROBLEMA DETECTADO:
{dossie}

Regras:
1. Leia `CLAUDE.md` e os arquivos da infra ligada ao problema (`gateway/hercules.py`, `gateway/nvidia.py`, `gateway/forja_nvidia.py`, `gateway/cura.py`, `gateway/playbooks.py`).
2. Se o erro for apenas serviço externo fora do ar (ex.: API da NVIDIA fora do ar, limite de 5 h do Claude ou cota do `agy`),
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


def _reconciliar_trabalhando(agora: float | None = None) -> int:
    """Se um trabalho ficou preso em `trabalhando` há >4 h sem lock ativo, reconcilia pelo commit no HEAD."""
    agora = agora or time.time()
    reconciliados = 0
    for t in db.query("SELECT * FROM hercules_trabalhos WHERE status='trabalhando' AND criado_em<?", (agora - 4 * 3600,)):
        tid = t["trabalho_id"]
        lg = _git("log", "-n", "1", "--fixed-strings", f"--grep=({tid})", "--format=%H%n%ct%n%B")
        if lg.returncode == 0 and lg.stdout.strip():
            linhas = lg.stdout.splitlines()
            sha = linhas[0].strip()
            ts_commit = float(linhas[1].strip()) if len(linhas) > 1 and linhas[1].strip().isdigit() else float(t["criado_em"])
            corpo = "\n".join(linhas[2:])
            causa = (re.search(r"^Causa:\s*(.+)$", corpo, re.M) or [None, ""])[1].strip()
            mud = (re.search(r"^Mudança:\s*(.+)$", corpo, re.M) or [None, ""])[1].strip()
            teste = (re.search(r"^Teste:\s*(.+)$", corpo, re.M) or [None, ""])[1].strip()
            mot_m = re.search(r"^Motor:\s*([^\s(]+)", corpo, re.M)
            mot = t.get("motor") or (mot_m.group(1) if mot_m else ("claude" if "Co-Authored-By: Claude" in corpo else None))
            arqs = _arquivos_do_commit(sha)
            campos: dict[str, Any] = {"status": "aplicado", "commit_sha": sha, "aplicado_em": float(t.get("aplicado_em") or ts_commit)}
            if mot and not t.get("motor"):
                campos["motor"] = mot
            if mot and not t.get("tentativas"):
                campos["tentativas"] = json.dumps([{"motor": mot, "status": "pronto", "erro": None}], ensure_ascii=False)
            if arqs and not t.get("arquivos"):
                campos["arquivos"] = json.dumps(arqs, ensure_ascii=False)
            if (causa or mud or teste) and not t.get("resumo"):
                campos["resumo"] = json.dumps({"causa": causa, "o_que_mudei": mud, "teste": teste, "arquivos": arqs}, ensure_ascii=False)
            hercules._atualizar(tid, campos)
        else:
            hercules._atualizar(tid, {"status": "erro", "erro": t.get("erro") or "trabalho interrompido sem conclusão (>4h)"})
        reconciliados += 1
    return reconciliados


def higiene() -> dict:
    """Remove cópias órfãs de ~/.hercules e limpa andamento expirado quando o Hércules está livre."""
    removidos = _limpar_iolau_orfaos()
    and_limpo = False
    reconciliados = 0
    if _hercules_livre():
        removidos += hercules._limpar_orfaos()
        and_ = db.kv_get(hercules.ANDAMENTO, None)
        if and_ and time.time() - float(and_.get("desde") or 0) > 4 * 3600:
            hercules._etapa(None)
            and_limpo = True
        reconciliados = _reconciliar_trabalhando()
    if removidos or and_limpo or reconciliados:
        _registrar_acao("higiene", "limpo", resumo={"worktrees_removidos": removidos, "andamento_limpo": and_limpo,
                                                     "reconciliados": reconciliados})
    return {"worktrees_removidos": removidos, "andamento_limpo": and_limpo, "reconciliados": reconciliados}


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
        if res_apl.get("status") == "esperando" and not _conflito_permanente(res_apl.get("erro")):
            res_apl.setdefault("commit_sha", novo_sha)
        return res_apl
    finally:
        if pasta.exists():
            _git("worktree", "remove", "--force", str(pasta))
        if res_apl.get("status") != "esperando" or _conflito_permanente(res_apl.get("erro")):
            _git("branch", "-D", ramo)


_CONFLITO_PERM_RE = re.compile(
    r"conflito ao recriar patch limpo|after resolving the conflicts|with conflicts|patch failed|could not apply",
    re.I,
)


def _conflito_permanente(erro: str | None) -> bool:
    s = str(erro or "")
    return bool(s and _CONFLITO_PERM_RE.search(s))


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
            if campos.get("status") == "esperando" and _conflito_permanente(campos.get("erro")):
                msg = f"iolau: conflito permanente com HEAD sem arquivo sujo (superado) — {str(campos.get('erro') or '')[:220]}"
                campos = {"status": "sem_efeito", "erro": msg, "avaliado_em": agora}
                hercules._atualizar(tid, campos)
                _registrar_acao("destravar_esperando", "superado", trabalho_id=tid, arquivos=reais,
                                erro=msg, resumo=msg)
                out.append({"trabalho_id": tid, "status": "sem_efeito"})
                continue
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

    for a in db.query("SELECT * FROM iolau_acoes WHERE status='esperando' AND trabalho_id IS NULL ORDER BY criado_em"):
        iid = a["iolau_id"]
        sha = str(a.get("commit_sha") or "").strip()
        ramo = f"iolau/{iid}"
        arqs_commit = _arquivos_do_commit(sha) if sha else []
        arqs_decl = hercules._j(a.get("arquivos") or "[]")
        todos = arqs_commit or (arqs_decl if isinstance(arqs_decl, list) else [])
        reais = [x for x in todos if x not in hercules.GERADOS]
        commit_ok = bool(sha and (arqs_commit or _git("cat-file", "-e", sha).returncode == 0))
        if not commit_ok or not reais or _ja_aplicado(sha, reais):
            msg = "iolau: ação já estava aplicada no Gateway ou commit expirado"
            db.execute("UPDATE iolau_acoes SET status='superado', terminado_em=?, erro=? WHERE iolau_id=?",
                       (agora, msg, iid))
            _git("branch", "-D", ramo)
            out.append({"iolau_id": iid, "status": "superado"})
            continue

        sujos = hercules.sujos(reais)
        if not sujos:
            campos = _aplicar_com_trava(
                {"trabalho_id": iid, "categoria": "infra", "origem": "hercules",
                 "agente": "hercules", "commit_sha": sha,
                 "arquivos": json.dumps(reais, ensure_ascii=False)},
                reinicia=reinicia,
            )
            st = campos.get("status") or "esperando"
            if st == "esperando" and _conflito_permanente(campos.get("erro")):
                msg = f"iolau: conflito permanente com HEAD sem arquivo sujo (superado) — {str(campos.get('erro') or '')[:220]}"
                db.execute("UPDATE iolau_acoes SET status='superado', terminado_em=?, erro=? WHERE iolau_id=?",
                           (agora, msg, iid))
                _git("branch", "-D", ramo)
                out.append({"iolau_id": iid, "status": "superado"})
            elif st != "esperando":
                db.execute("UPDATE iolau_acoes SET status=?, terminado_em=?, commit_sha=?, erro=? WHERE iolau_id=?",
                           (st, agora, campos.get("commit_sha") or sha, campos.get("erro"), iid))
                _git("branch", "-D", ramo)
                if st == "aplicado" and a.get("erro_id"):
                    try:
                        from . import tartaro
                        tartaro.resolver_erro(a["erro_id"], f"Iolau ({iid})")
                    except Exception:
                        pass
                out.append({"iolau_id": iid, "status": st})
            else:
                out.append({"iolau_id": iid, "status": "esperando"})
            continue

        if float(a.get("criado_em") or agora) < agora - PRAZO_ESPERANDO_S:
            msg = f"iolau: expirou após 48h esperando arquivo de outra sessão ({', '.join(sujos[:3])})"
            db.execute("UPDATE iolau_acoes SET status='superado', terminado_em=?, erro=? WHERE iolau_id=?",
                       (agora, msg, iid))
            _git("branch", "-D", ramo)
            out.append({"iolau_id": iid, "status": "superado"})
        else:
            out.append({"iolau_id": iid, "status": "esperando", "sujos": sujos})

    for a in db.query(
        "SELECT a.iolau_id, a.trabalho_id, h.status AS h_status, h.erro "
        "FROM iolau_acoes a JOIN hercules_trabalhos h ON h.trabalho_id=a.trabalho_id "
        "WHERE a.status='esperando' AND h.status!='esperando'"
    ):
        st = "superado" if a["h_status"] in ("sem_efeito", "sem_mudanca") else a["h_status"]
        db.execute("UPDATE iolau_acoes SET status=?, terminado_em=?, erro=? WHERE iolau_id=?",
                   (st, agora, a.get("erro"), a["iolau_id"]))
        out.append({"iolau_id": a["iolau_id"], "trabalho_id": a["trabalho_id"], "status": st})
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


_SEM_TOOLS_RE = re.compile(r"^(?:phi4|gemma2|deepseek-r1|codellama)(?:[:\-]|$)", re.I)


def _modelo_local_codigo() -> str:
    try:
        from . import prometeu
        esc = prometeu.escolher_arma_para_tarefa("codigo_patch", categoria="iolau")
        mod = str(esc.get("model") or MODELO_LOCAL)
        return MODELO_LOCAL if _SEM_TOOLS_RE.search(mod) else mod
    except Exception:
        return MODELO_LOCAL


def chamar_local(cwd: Path, prompt: str) -> dict:
    """Última linha de defesa: modelo local pela fila de IA do Gateway com a Oficina travada."""
    modelo = _modelo_local_codigo()
    of = nvidia.Oficina(cwd, permitidos=hercules.PERMITIDO, proibidos=hercules.PROIBIDO, python=hercules.PY)
    candidatos = (modelo, MODELO_LOCAL) if modelo != MODELO_LOCAL else (modelo,)

    for tent_mod in candidatos:
        def _chamar(msgs: list[dict], *, ferramentas: list[dict] | None = None, timeout_s: float = 300,
                    modelo: str = tent_mod, quem: str = "iolau") -> dict:
            payload: dict[str, Any] = {"messages": msgs, "options": {"num_ctx": 8192, "num_predict": 4096, "temperature": 0.2}}
            if ferramentas:
                payload["tools"] = ferramentas
            msg = nvidia._pela_fila("iolau", modelo, payload, timeout_s, f"iolau: {modelo}")
            if not msg.get("tool_calls") and not str(msg.get("content") or "").strip():
                raise nvidia.NvidiaErro(f"{modelo} respondeu vazio")
            return msg

        try:
            res = nvidia.trabalhar(of, prompt + hercules.NOTA_N1, timeout_s=TEMPO_AGENTE_S, max_passos=40,
                                  chamar=_chamar, modelo=tent_mod, quem="iolau")
            return {"result": res, "total_cost_usd": None, "modelo": tent_mod}
        except nvidia.NvidiaErro as e:
            if "does not support tools" not in str(e).lower() or tent_mod == MODELO_LOCAL:
                raise
            _git("reset", "-q", "--hard", "HEAD", cwd=cwd)
            _git("clean", "-q", "-fd", cwd=cwd)
    raise nvidia.NvidiaErro(f"{modelo} sem suporte a ferramentas")


def _chamar_cadeia(cwd: Path, prompt: str, *, motores: list[tuple[str, Callable[[Path, str], dict]]] | None = None) -> tuple[str, dict]:
    cadeia = motores or [
        ("agy", chamar_agy),
        ("claude", hercules.chamar_claude),
        ("local", chamar_local),
    ]
    erros, rodadas = [], []
    for nome, fn in cadeia:
        _git("reset", "-q", "--hard", "HEAD", cwd=cwd)
        _git("clean", "-q", "-fd", cwd=cwd)
        t0 = time.time()
        try:
            out = fn(cwd, prompt)
            dur = round(time.time() - t0, 1)
            rodadas.append({"motor": f"iolau:{nome}" if nome != "claude" else "claude", "modelo": out.get("modelo"),
                            "status": "ok", "duracao_s": dur, "erro": None})
            return nome, {**out, "_rodadas": rodadas}
        except Exception as e:
            dur = round(time.time() - t0, 1)
            err_s = str(e)[:220]
            rodadas.append({"motor": f"iolau:{nome}" if nome != "claude" else "claude",
                            "status": "erro", "duracao_s": dur, "erro": err_s})
            erros.append(f"{nome}: {err_s}")
    raise RuntimeError(" | ".join(erros) or "nenhum motor disponível")


# ---- cadeia JSON (para o Templo de Asclépio: sem editar arquivos)
def _validar_json_schema(obj: Any, schema: dict, origem: str) -> dict:
    if not isinstance(obj, dict):
        raise RuntimeError(f"{origem} respondeu sem JSON")
    falta = [k for k in schema.get("required", []) if k not in obj]
    if falta:
        raise RuntimeError(f"{origem} respondeu sem os campos {falta}")
    return obj


def chamar_agy_json(prompt: str, schema: dict) -> dict:
    ate = cura.sem_cota_ate()
    if ate:
        raise cura.AgySemCota(f"agy sem cota até {time.strftime('%d/%m %H:%M', time.localtime(ate))}")
    return cura.chamar_agy(prompt, schema)


def chamar_claude_json(prompt: str, schema: dict) -> dict:
    hercules.conferir_assinatura()
    cmd = [
        str(hercules.CLAUDE_BIN), "-p", prompt, "--output-format", "json",
        "--json-schema", json.dumps(schema, ensure_ascii=False),
        "--tools", "", "--max-turns", "2",
    ]
    p = _sh(cmd, cwd=hercules.ROOT, timeout=600, env=hercules._env_assinatura())
    try:
        out = json.loads((p.stdout or "").strip().splitlines()[-1])
    except Exception as e:
        raise RuntimeError(f"claude JSON falhou (código {p.returncode}): {(p.stderr or p.stdout or '')[-300:]}") from e
    if out.get("is_error"):
        raise RuntimeError(f"claude: {str(out.get('result') or out.get('subtype'))[:300]}")
    res = out.get("structured_output")
    if not isinstance(res, dict):
        m = re.search(r"\{.*\}", str(out.get("result") or ""), flags=re.S)
        try:
            res = json.loads(m.group(0)) if m else None
        except Exception:
            res = None
    return _validar_json_schema(res, schema, "claude")


def _modelo_local_json() -> str:
    try:
        from . import prometeu
        esc = prometeu.escolher_arma_para_tarefa("triagem_json", categoria="iolau")
        return str(esc.get("model") or MODELO_LOCAL)
    except Exception:
        return MODELO_LOCAL


def chamar_local_json(prompt: str, schema: dict) -> tuple[dict, str]:
    modelo = _modelo_local_json()
    pedido = (prompt + "\n\nResponda SÓ com um objeto JSON válido seguindo este JSON Schema:\n"
              + json.dumps(schema, ensure_ascii=False))
    payload = {"messages": [{"role": "user", "content": pedido}], "format": schema,
               "options": {"num_ctx": 8192, "num_predict": 3000, "temperature": 0.2}}
    msg = nvidia._pela_fila("iolau", modelo, payload, 600, f"iolau(cura): {modelo}")
    txt = str(msg.get("content") or "")
    m = re.search(r"\{.*\}", txt, flags=re.S)
    try:
        out = json.loads(m.group(0)) if m else None
    except Exception:
        out = None
    return _validar_json_schema(out, schema, modelo), modelo


def _chamar_json_cadeia(prompt: str, schema: dict, *,
                        motores_json: list[tuple[str, Callable[[str, dict], Any]]] | None = None) -> tuple[str, str | None, dict]:
    cadeia = motores_json or [
        ("agy", chamar_agy_json),
        ("claude", chamar_claude_json),
        ("local", chamar_local_json),
    ]
    erros = []
    for nome, fn in cadeia:
        try:
            res = fn(prompt, schema)
            if isinstance(res, tuple) and len(res) == 2:
                obj, modelo = res
                return nome, modelo, obj
            return nome, None, res
        except Exception as e:
            erros.append(f"{nome}: {str(e)[:220]}")
    raise RuntimeError(" | ".join(erros) or "nenhum motor JSON disponível")


# ---------------------------------------------------------------- 4. diagnosticar e destravar com IA
_EXTERNO_RE = re.compile(
    r"NVIDIA (?:fora do ar|não respondeu|HTTP 50[24]|falhou)|Gateway(?: local)? fora do ar|"
    r"5-hour limit|usage limit|Timed out waiting|sem cota|Individual quota reached",
    re.I,
)


def _erros_codigo_infra(agora: float) -> list[dict]:
    rows = db.query(
        "SELECT erro_id, origem, agente, categoria_erro, ocorrencias, motivo, erro_bruto, atualizado_em "
        "FROM tartaro_erros WHERE origem IN ('hercules', 'cura') AND status='aberto' AND atualizado_em>? "
        "ORDER BY atualizado_em DESC LIMIT 12",
        (agora - 3 * hercules.DIA,),
    )
    return [r for r in rows if not _EXTERNO_RE.search(f"{r.get('motivo') or ''} {r.get('erro_bruto') or ''}")]


def _limpar_erros_externos_superados(agora: float) -> int:
    """Se Hércules ou Asclépio voltaram a concluir após falha externa, fecha erros externos antigos no Tártaro."""
    cura._tabela()
    ult_h = float((db.one("SELECT MAX(criado_em) u FROM hercules_trabalhos WHERE status IN ('aplicado','vencido','sem_mudanca')") or {}).get("u") or 0)
    ult_c = float((db.one("SELECT MAX(criado_em) u FROM curas_manuais WHERE status IN ('aplicada','recusada','mantida')") or {}).get("u") or 0)
    fechados = 0
    for origem, limite, quem in (("hercules", ult_h, "Hércules"), ("cura", ult_c, "Asclépio")):
        if not limite:
            continue
        for r in db.query("SELECT erro_id, motivo, erro_bruto, atualizado_em FROM tartaro_erros "
                          "WHERE origem=? AND status='aberto'", (origem,)):
            if float(r["atualizado_em"] or 0) < limite and _EXTERNO_RE.search(f"{r.get('motivo') or ''} {r.get('erro_bruto') or ''}"):
                try:
                    from . import tartaro
                    tartaro.resolver_erro(r["erro_id"], f"Iolau: {quem} voltou a rodar após falha externa transitória")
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
            rodadas = out.get("_rodadas") or [{"motor": f"iolau:{motor}", "status": "pronto", "erro": None}]
            tent_h = [{
                "motor": rd.get("motor"),
                "status": "pronto" if rd.get("status") == "ok" else rd.get("status"),
                "erro": rd.get("erro"),
                **({"duracao_s": rd["duracao_s"]} if rd.get("duracao_s") is not None else {}),
            } for rd in rodadas]
            db.execute(
                "INSERT INTO hercules_trabalhos(trabalho_id, categoria, origem, agente, status, pontos, dossie, resumo, "
                "arquivos, linhas, ramo, commit_sha, testes_antes, testes_depois, criado_em, motor, tentativas) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (tid_h, f["categoria"], f["origem"], f["agente"], "trabalhando", f["pontos"],
                 json.dumps(dos, ensure_ascii=False, default=str), json.dumps(res, ensure_ascii=False),
                 json.dumps(arqs, ensure_ascii=False), linhas, ramo, sha,
                 json.dumps(sorted(antes), ensure_ascii=False), json.dumps(sorted(depois), ensure_ascii=False),
                 time.time(), f"iolau:{motor}", json.dumps(tent_h, ensure_ascii=False)),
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

    erros_cod = _erros_codigo_infra(agora)
    if erros_cod:
        e = erros_cod[0]
        tipo = "consertar_asclepio" if e.get("origem") == "cura" else "consertar_hercules"
        dossie = {"erro_infra": e, "hercules_recentes": db.query(
            "SELECT trabalho_id, categoria, origem, agente, status, motor, erro, criado_em "
            "FROM hercules_trabalhos ORDER BY criado_em DESC LIMIT 6"
        )}
        return _executar_em_copia(
            tipo,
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


def socorrer_asclepio(*, agora: float | None = None, forcar: bool = False,
                      motores_json: list[tuple[str, Callable[[str, dict], Any]]] | None = None) -> dict | None:
    """N2 reserva do ⚕️ Asclépio: se a última consulta em 24h deu erro, refaz usando agy -> claude -> local."""
    agora = agora or time.time()
    cura._tabela()
    and_ = db.kv_get(cura.ANDAMENTO, None)
    if and_ and time.time() - float(and_.get("desde") or 0) < 3600:
        return {"pulou": "já tem uma consulta do Asclépio em andamento"}
    ult = db.one("SELECT cura_id, agente, status, criado_em FROM curas_manuais WHERE criado_em>? "
                 "ORDER BY criado_em DESC LIMIT 1", (agora - hercules.DIA,))
    if not forcar and (not ult or ult.get("status") != "erro"):
        return None
    if not forcar:
        ja = db.one("SELECT MAX(criado_em) u FROM iolau_acoes WHERE tipo='socorrer_asclepio'") or {}
        if ja.get("u") and float(ja["u"]) > agora - MIN_ASCLEPIO_S:
            return {"pulou": "já ajudou o Asclépio há menos de 1 h"}

    agente = (ult or {}).get("agente") or cura.escolher_paciente(agora=agora)
    if not agente:
        return None

    usados: list[str] = []
    modelos_usados: list[str] = []

    def _motor_json(prompt: str, schema: dict, **_: Any) -> dict:
        nome, mod, obj = _chamar_json_cadeia(prompt, schema, motores_json=motores_json)
        usados.append(nome)
        if mod:
            modelos_usados.append(mod)
        return obj

    _etapa("socorrer_asclepio", agente=agente)
    try:
        c = cura.tratar(agente, agy=_motor_json)
        motor_tag = ("iolau:" + ",".join(dict.fromkeys(usados))) if usados else None
        if motor_tag:
            db.execute("UPDATE curas_manuais SET motor=? WHERE cura_id=?", (motor_tag, c["cura_id"]))
            c["motor"] = motor_tag
        st = c.get("status") or "erro"
        _registrar_acao("socorrer_asclepio", st, motor=motor_tag, modelo=modelos_usados[-1] if modelos_usados else None,
                        resumo={"agente": agente, "cura_id": c["cura_id"], "resumo": c.get("resumo")},
                        erro=c.get("erro"))
        if st in ("aplicada", "recusada"):
            _limpar_erros_externos_superados(time.time())
        return {"agente": agente, "cura_id": c["cura_id"], "status": st, "motor": motor_tag, "erro": c.get("erro")}
    except Exception as e:
        err = str(e)[:600]
        _registrar_acao("socorrer_asclepio", "erro", resumo={"agente": agente}, erro=err)
        _tartaro(err, "socorrer_asclepio")
        return {"agente": agente, "status": "erro", "erro": err}
    finally:
        _etapa(None)


def rodada(*, forcar_ia: bool = False, **kw: Any) -> dict:
    """Uma rodada do 🛡️ Iolau: higiene, destrava esperando e socorre Hércules e Asclépio se travaram."""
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
            asc = socorrer_asclepio(forcar=forcar_ia, motores_json=kw.get("motores_json"))   # minutos; o outro leva horas
            soc = socorrer_com_ia(forcar=forcar_ia, **{k: v for k, v in kw.items() if k != "motores_json"})
            return {"higiene": hig, "esperando": esp, "erros_superados": fechados, "socorro": soc, "asclepio": asc}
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
    erros_abertos = db.one("SELECT COUNT(*) n FROM tartaro_erros WHERE origem IN ('hercules','cura') AND status='aberto'") or {}
    return {
        "andamento": and_,
        "agenda": AGENDA,
        "erros_hercules_abertos": int(erros_abertos.get("n") or 0),
        "acoes": [{**a, "resumo": hercules._j(a["resumo"]), "arquivos": hercules._j(a["arquivos"])} for a in acoes],
        "motores": ["agy", "claude (assinatura)", MODELO_LOCAL],
    }


if __name__ == "__main__":
    import sys
    print(json.dumps(rodada(forcar_ia="--forcar" in sys.argv[1:]), ensure_ascii=False, default=str))
