"""Faxineiro do SSD: o processo não pode parar por falta de disco — o Gateway abre espaço sozinho.

Ordem (para no primeiro passo que já bastou):
  1. sobras: downloads de modelo interrompidos (*-partial do Ollama);
  1b. restos temporários do pip e do Ollama parados há mais de 24 h (22/12/2026: 3 GB esquecidos);
  2. caches que se refazem sozinhos (pip, npm, Homebrew, node-gyp…);
  3. arquivar no Google Drive o que as apps declaram no manifesto (`disk.archive`), dos mais velhos aos novos;
  4. só quando alguém precisa do espaço agora: apagar modelos do Ollama parados há dias (nenhuma app usou,
     nenhuma app pediu pelo nome, sem pin, fora da fila). Modelo apagado se baixa de novo.

Manifesto da app (exemplo do Falador):
  "disk": {"archive": [{"path": "data/shorts", "glob": "*.mp4", "older_than_days": 7, "keep_newest": 30,
                        "dest": "Falador-arquivo/shorts"}]}
"""
from __future__ import annotations

import glob
import logging
import os
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional

from . import audit, db, registry

log = logging.getLogger("gateway.disco")

RESERVA_GB = float(os.environ.get("GATEWAY_DISK_RESERVA_GB", "20"))   # igual à R1 do Falador
# Para BAIXAR modelo a sobra é menor (Felipe, 29/12/2026: o Prometeu tem que ter o que oferecer). O resto segue com a R1.
RESERVA_MODELO_GB = float(os.environ.get("GATEWAY_DISK_RESERVA_MODELO_GB", "10"))
NOTA_PRATELEIRA = 60.0
# só guarda modelo no disco com ESTE espaço livre; abaixo disso, modelo usado sai do disco (Felipe, 03/12/2026)
MANTER_MODELOS_GB = float(os.environ.get("GATEWAY_DISK_MANTER_MODELOS_GB", "150"))
ALVO_GB = float(os.environ.get("GATEWAY_DISK_ALVO_GB", "25"))         # o vigia mantém pelo menos isto livre
MODELO_PARADO_DIAS = float(os.environ.get("GATEWAY_DISK_MODELO_PARADO_DIAS", "14"))
HOME = Path.home()
CACHES = [
    "pip", "node-gyp", "com.apple.python", "com.google.GeminiMacOS", "GeminiMacOS",
    "Homebrew", "puccinialin", "Google", "ollama", "@opencodedesktop-updater",
]

_lock = threading.Lock()


def ativo() -> bool:
    return os.environ.get("GATEWAY_DISK_JANITOR", "1") != "0"


def estimar_gb(model: str) -> float:
    """Tamanho do download pela etiqueta (~4 bits): 7b ≈ 4.8 GB, 14b ≈ 9.2 GB, 135m ≈ 0.6 GB. Sem etiqueta: 6 GB,
    menos embedding, contado como 0.7 GB (23/12: nomic-embed-text, 0.27 GB, exigia 26.5 GB livres para baixar)."""
    import re
    m = re.search(r"(\d+(?:\.\d+)?)\s*([bm])\b", (model or "").lower())
    if m:
        return round(float(m.group(1)) / (1000 if m.group(2) == "m" else 1) * 0.62 + 0.5, 1)
    return 0.7 if "embed" in (model or "").lower() else 6.0


def livre_gb() -> float:
    return shutil.disk_usage("/").free / 2**30


def _tam(p: Path) -> int:
    try:
        if p.is_file() or p.is_symlink():
            return p.lstat().st_size
        return sum(f.lstat().st_size for f in p.rglob("*") if f.is_file() and not f.is_symlink())
    except OSError:
        return 0


def drive_raiz() -> Optional[Path]:
    for d in sorted(glob.glob(str(HOME / "Library/CloudStorage/GoogleDrive-*"))):
        for nome in ("Meu Drive", "My Drive"):
            p = Path(d) / nome
            if p.is_dir():
                return p
    return None


# ---------- passos ----------

def _sobras_ollama(q) -> int:
    """Downloads interrompidos e arquivos que nenhum modelo instalado usa (03/12/2026: 7 GB de sobra seguravam o gemma2
    de voltar). Só com nenhum pull em andamento e arquivo parado há mais de 1 h (download vivo mexe no arquivo)."""
    if q is not None and (getattr(q, "_pulling", False) or getattr(q, "_baixando", None)):
        return 0
    n = 0
    for f in (HOME / ".ollama/models/blobs").glob("*-partial*"):
        if time.time() - f.stat().st_mtime > 600:
            n += _tam(f)
            f.unlink(missing_ok=True)
    for a in blobs_sem_dono(todos=True)["arquivos"]:
        f = OLLAMA / "blobs" / a["arquivo"]
        if a["idade_h"] >= 1 and f.exists() and f.resolve().parent == (OLLAMA / "blobs").resolve():
            n += _tam(f)
            f.unlink(missing_ok=True)
    return n


TEMP = Path(tempfile.gettempdir())
RESTOS_TEMP = ("pip-build-env-", "pip-unpack-", "pip-install-", "pip-metadata-", "pip-modern-metadata-",
               "pip-ephem-wheel-cache-", "pip-build-tracker-", "ollama_update_verify")


def _restos_temporarios() -> int:
    """Pastas que o pip e o atualizador do Ollama largam no temporário quando são interrompidos. Só estes nomes, só
    paradas há mais de 24 h (instalação viva é de agora) e nunca por link."""
    n = 0
    if not TEMP.is_dir():
        return 0
    limite = time.time() - 86400
    for d in TEMP.iterdir():
        try:
            if not d.name.startswith(RESTOS_TEMP) or d.is_symlink() or not d.is_dir() or d.stat().st_mtime > limite:
                continue
            antes = _tam(d)
            shutil.rmtree(d, ignore_errors=True)
            n += antes - _tam(d)
        except OSError:
            continue
    return n


def _caches() -> int:
    n = 0
    base = HOME / "Library/Caches"
    for nome in CACHES:
        d = base / nome
        if d.is_dir():
            antes = _tam(d)
            shutil.rmtree(d, ignore_errors=True)
            n += antes - _tam(d)
    uv = shutil.which("uv") or "/opt/homebrew/bin/uv"
    for cmd in (["/opt/homebrew/bin/brew", "cleanup", "--prune=all", "-q"], ["npm", "cache", "clean", "--force"],
                [uv, "cache", "clean"]):      # ~/.cache/uv (03/12/2026: 1.1 GB), baixa de novo quando precisa
        if shutil.which(cmd[0]) or Path(cmd[0]).exists():
            try:
                subprocess.run(cmd, capture_output=True, timeout=300)
            except Exception:  # noqa: BLE001
                pass
    return n


def _regras_arquivo() -> list[tuple[str, Path, dict]]:
    out = []
    for a in registry.all_apps():
        m = a.get("manifest") or {}
        raiz = m.get("repo_path")
        for r in ((m.get("disk") or {}).get("archive") or []):
            if raiz and r.get("path") and r.get("dest"):
                out.append((a["name"], Path(raiz) / r["path"], r))
    return out


def _arquivar(precisa_bytes: int, dias_fator: float = 1.0) -> int:
    """Copia para o Drive, confere o tamanho, apaga o local. Mais velhos primeiro."""
    drive = drive_raiz()
    if drive is None:
        return 0
    cand = []
    for app, pasta, r in _regras_arquivo():
        if not pasta.is_dir():
            continue
        try:   # pasta que já é link pro Drive (ex.: data/shorts do Falador): arquivar apagaria a única cópia
            if pasta.resolve().is_relative_to(drive.resolve()):
                continue
        except OSError:
            continue
        arqs = sorted((f for f in pasta.glob(r.get("glob") or "*") if f.is_file()), key=lambda f: f.stat().st_mtime)
        manter = int(r.get("keep_newest", 20))
        arqs = arqs[:-manter] if manter and len(arqs) > manter else ([] if manter else arqs)
        limite = time.time() - float(r.get("older_than_days", 7)) * dias_fator * 86400
        cand += [(f.stat().st_mtime, app, f, drive / r["dest"]) for f in arqs if f.stat().st_mtime < limite]
    feito = 0
    for _, app, f, dest in sorted(cand, key=lambda c: c[0]):
        if feito >= precisa_bytes:
            break
        try:
            dest.mkdir(parents=True, exist_ok=True)
            alvo = dest / f.name
            if alvo.resolve() == f.resolve():
                continue
            tam = f.stat().st_size
            if not (alvo.exists() and alvo.stat().st_size == tam):
                shutil.copy2(f, alvo)
            if alvo.stat().st_size != tam:
                continue
            f.unlink()
            feito += tam
        except OSError as e:
            log.warning("arquivar %s: %s", f, e)
            break   # Drive fora do ar ou cheio: para
    return feito


RECENTE_H = float(os.environ.get("GATEWAY_DISK_RECENTE_H", "2"))


def _baixado_em(m: dict) -> float:
    try:
        from datetime import datetime
        return datetime.fromisoformat(str(m.get("modified_at", "")).replace("Z", "+00:00")).timestamp()
    except Exception:  # noqa: BLE001
        return 0.0


def plano_modelos(q) -> list[dict]:
    """Cada modelo instalado com a decisão do agente: `protegido` (e por quê) ou `ordem` de saída (1 = sai primeiro).
    Ordem: os que nenhuma app usa (garimpo) → os de manifesto → os com pin; em cada grupo, o menos usado primeiro.
    Nunca sai: carregado agora, core, com tarefa na fila, usado POR UMA APP ou baixado nas últimas RECENTE_H horas."""
    # só o uso das APPS conta (03/12/2026: as provas do garimpo contavam como uso, os modelos do garimpo ficaram
    # intocáveis e a faxina apagou phi4/qwen2.5vl/coder de produção). Modelo só do garimpo sai primeiro.
    uso = {r["model"]: r["u"] for r in db.query(
        "SELECT model, MAX(created_at) u FROM ai_tasks WHERE app IS NOT NULL AND app <> 'gateway' GROUP BY model")}
    de_app: dict[str, list[str]] = {}
    for a in registry.all_apps():
        for m in ((a.get("manifest") or {}).get("ai") or {}).get("models") or []:
            if m != "*":
                de_app.setdefault(m.split(":latest")[0], []).append(a["name"])
    carregados = {m.get("name") for m in q.loaded_models()}
    try:   # os com pin vão por último (o júri do Falador roda o tempo todo: apagar numa pausa trava o próximo vídeo)
        pins = q.pins()
    except Exception:  # noqa: BLE001
        pins = []
    com_pin: dict[str, list[str]] = {}
    for p in pins:
        com_pin.setdefault(p["model"].split(":latest")[0], []).append(p.get("app") or "?")
    em_fila: set[str] = set()
    if hasattr(q, "_lock") and hasattr(q, "_heap"):
        try:
            with q._lock:
                for t in [getattr(q, "_active", None), *list(getattr(q, "_heap", ()) or ())]:
                    if t and getattr(t, "status", None) in ("queued", "running") and getattr(t, "model", None):
                        em_fila.add(t.model)
                        em_fila.add(t.model.split(":latest")[0])
        except Exception:  # noqa: BLE001
            pass
    res = reservados()
    agora = time.time()
    out, cand = [], []
    for m in q.installed_models():
        nome = m.get("name", "")
        base = nome.split(":latest")[0]
        ultimo = max(uso.get(nome) or 0, uso.get(base) or 0)
        baixado = _baixado_em(m)
        d = {"model": nome, "size_gb": float(m.get("size_gb") or 0), "ultimo_uso_app": ultimo or None,
             "baixado_em": baixado or None, "apps": de_app.get(base, []), "pin": com_pin.get(base, []),
             "grupo": "pin" if base in com_pin else "manifesto" if base in de_app else "sem app"}
        if nome in carregados:
            d["protegido"] = "carregado na memória agora"
        elif nome in em_fila or base in em_fila:
            d["protegido"] = "em uso na fila"
        elif base in res:
            d["protegido"] = "reservado por app"
        elif agora - ultimo < RECENTE_H * 3600:
            d["protegido"] = f"usado por app há {int((agora - ultimo) / 60)} min"
        elif agora - baixado < RECENTE_H * 3600:   # 03/12: um download apagava o que o outro tinha acabado de trazer
            d["protegido"] = f"baixado há {int((agora - baixado) / 60)} min"
        else:
            motivo = motivo_para_ficar(nome)
            if motivo:
                d["fica"] = f"{motivo}: fica; sai só se faltar espaço"
            cand.append(((base in com_pin, base in de_app, ultimo), d))
        out.append(d)
    for i, (_, d) in enumerate(sorted(cand, key=lambda x: x[0]), 1):
        d["ordem"] = i
    return sorted(out, key=lambda d: (d.get("ordem") or 999, d["model"]))


def _zeus_autoriza_faxina(pergunta: str) -> bool:
    """A faxina do SSD pode apagar modelo sempre (Felipe, 02/12/2026: "espaço em disco SEMPRE"; o Gateway baixa de
    novo sob demanda). O Zeus barra a faxina só quando um juiz responde negando; sem juiz no ar a faxina não para
    (a fila nunca para). 28/12/2026: a faxina travava sem resposta do Zeus, não liberava espaço e o pull do
    Investigador (qwen2.5vl:3b) virava erro crítica repetida no Tártaro (família ssd_disco de ai_queue)."""
    from . import zeus_ordem
    try:
        r = zeus_ordem.perguntar("hestia", pergunta)
    except Exception:  # noqa: BLE001 — sem resposta do Zeus, a faxina não para
        return True
    return bool(r.get("aprova")) or r.get("quem") == "ninguem"


def _modelos_reserva(q, precisa_bytes: int) -> tuple[int, list[str]]:
    """Último recurso (Felipe, 02/12/2026: "precisamos ter espaço em disco SEMPRE! pode deletar todos e fazer o download
    se necessário"): apaga na ordem de `plano_modelos` QUALQUER modelo — de manifesto e, por último, com pin —
    porque o Gateway baixa de novo sob demanda quando uma app pede."""
    if not _zeus_autoriza_faxina("limpar disco: apagar modelo de reserva"):
        return (0, [])
    if q is None:
        return 0, []
    feito, apagados = 0, []
    guardados = prateleira() if livre_gb() >= RESERVA_MODELO_GB else set()   # aperto de verdade leva até ela
    for d in [d for d in plano_modelos(q) if d.get("ordem") and d["model"].removesuffix(":latest") not in guardados]:
        if feito >= precisa_bytes:
            break
        ok, _why = q.delete_model(d["model"], forcar=True)   # a fila ainda recusa o que tem tarefa esperando
        if ok:
            feito += int(d["size_gb"] * 2**30)
            apagados.append(d["model"])
    return feito, apagados


def _modelos_parados(q, precisa_bytes: int) -> tuple[int, list[str]]:
    if not _zeus_autoriza_faxina("limpar disco: apagar modelo parado"):
        return (0, [])
    if q is None:
        return 0, []
    pedidos = set()
    for a in registry.all_apps():
        for m in ((a.get("manifest") or {}).get("ai") or {}).get("models") or []:
            if m != "*":
                pedidos.add(m.split(":latest")[0])
    uso = {r["model"]: r["u"] for r in db.query("SELECT model, MAX(created_at) u FROM ai_tasks GROUP BY model")}
    carregados = {m.get("name") for m in q.loaded_models()}
    cand = []
    for m in q.installed_models():
        nome = m.get("name", "")
        base = nome.split(":latest")[0]
        if nome in carregados or base in pedidos or nome in pedidos or base in prateleira():
            continue
        ultimo = max(uso.get(nome) or 0, uso.get(base) or 0)
        if not ultimo:
            try:
                from datetime import datetime
                ultimo = datetime.fromisoformat(str(m.get("modified_at", "")).replace("Z", "+00:00")).timestamp()
            except Exception:  # noqa: BLE001
                ultimo = 0
        if time.time() - ultimo < MODELO_PARADO_DIAS * 86400:
            continue
        cand.append((ultimo, nome, int(float(m.get("size_gb") or 0) * 2**30)))
    feito, apagados = 0, []
    for _, nome, tam in sorted(cand):
        if feito >= precisa_bytes:
            break
        if hasattr(q, "is_protected") and q.is_protected(nome)[0]:
            continue
        ok, _why = q.delete_model(nome)
        if ok:
            feito += tam
            apagados.append(nome)
    return feito, apagados


# ---------- entrada ----------

LOG_MAX_MB = float(os.environ.get("GATEWAY_LOG_MAX_MB", "50"))
LOG_MANTER = int(os.environ.get("GATEWAY_LOG_MANTER", "3"))


def rotacionar_logs(pasta: Path, max_mb: float = LOG_MAX_MB, manter: int = LOG_MANTER) -> list[str]:
    """Logs que passam de max_mb viram <nome>.1.gz (os antigos descem até .<manter>.gz) e o original é zerado no
    lugar. Zerar no lugar (e não renomear) porque o launchd mantém o arquivo aberto em modo append.
    Nasceu do gateway.log de 189 MB (28/11/2026), que nunca era rotacionado."""
    import gzip
    feitos = []
    for log in sorted(Path(pasta).glob("*.log")):
        try:
            if log.is_symlink() or log.stat().st_size < max_mb * 1024 * 1024:
                continue
            for i in range(manter, 1, -1):
                velho = log.with_name(f"{log.name}.{i - 1}.gz")
                if velho.exists():
                    velho.replace(log.with_name(f"{log.name}.{i}.gz"))
            with open(log, "rb") as src, gzip.open(log.with_name(f"{log.name}.1.gz"), "wb") as dst:
                shutil.copyfileobj(src, dst, 1024 * 1024)
            with open(log, "r+b") as f:
                f.truncate(0)
            feitos.append(log.name)
        except OSError:
            continue
    return feitos


def garantir(livre_alvo_gb: float, q=None, *, pode_apagar_modelo: bool = True, motivo: str = "") -> dict:
    """Abre espaço até ficar `livre_alvo_gb` GB livres. Devolve o que fez."""
    with _lock:
        inicio = livre_gb()
        feito: list[str] = []
        if inicio >= livre_alvo_gb or not ativo():
            return {"ok": inicio >= livre_alvo_gb, "livre_gb": round(inicio, 1), "feito": feito}

        def falta() -> int:
            return max(0, int((livre_alvo_gb - livre_gb()) * 2**30))

        passos = [
            ("sobras de download", lambda: _sobras_ollama(q)),
            ("restos temporários", _restos_temporarios),
            ("caches", _caches),
            ("Caches e Logs da Biblioteca", lambda: cuidar_biblioteca(forcar=True)["liberado"]),
            ("arquivo no Drive", lambda: _arquivar(falta())),
            ("arquivo no Drive (mais recentes)", lambda: _arquivar(falta(), dias_fator=0.3)),
        ]
        liberado_bytes = 0
        for nome, fn in passos:
            if not falta():
                break
            try:
                n = fn()
                if n:
                    liberado_bytes += int(n)
                    feito.append(f"{nome}: {n / 2**30:.1f} GB")
            except Exception as e:  # noqa: BLE001
                log.warning("faxina %s: %s", nome, e)
        if falta() and pode_apagar_modelo:
            n, nomes = _modelos_parados(q, falta())
            if nomes:
                liberado_bytes += int(n)
                feito.append(f"modelos parados ({', '.join(nomes)}): {n / 2**30:.1f} GB")
        if falta() and pode_apagar_modelo:
            n, nomes = _modelos_reserva(q, falta())
            if nomes:
                liberado_bytes += int(n)
                feito.append(f"modelos de reserva, baixam de novo quando pedirem ({', '.join(nomes)}): {n / 2**30:.1f} GB")
        fim = livre_gb()
        ok = fim >= livre_alvo_gb
        if feito or not ok:
            registrar_audit = True
            ganho_relevante = liberado_bytes >= int(0.3 * 2**30)
            if not ok and not ganho_relevante and (motivo in ("vigia", "hestia") or motivo.startswith(("hestia_arma:", "baixar "))):
                bucket = "vigia" if motivo == "vigia" else ("arma" if motivo.startswith(("hestia_arma:", "baixar ")) else motivo)
                chave = f"disco_ult_alerta_{bucket}"
                ult = db.kv_get(chave) or {}
                if (time.time() - float(ult.get("ts") or 0)) < 3600 and abs(float(ult.get("livre") or -1) - round(fim, 1)) < 2.0:
                    registrar_audit = False
                else:
                    db.kv_set(chave, {"ts": time.time(), "livre": round(fim, 1)})
            if registrar_audit:
                # SSD abaixo do alvo após faxina sem erro é condição do Mac (warn), não falha do Gateway no Tártaro
                audit.record("core", "disk_cleanup", target=motivo or None, status="ok" if ok else "warn",
                             error=f"{inicio:.1f} → {fim:.1f} GB livres (alvo {livre_alvo_gb:.0f}); " + "; ".join(feito))
        return {"ok": ok, "livre_gb": round(fim, 1), "antes_gb": round(inicio, 1), "feito": feito}


def garantir_download(precisa_gb: float, q=None, motivo: str = "") -> dict:
    """Para baixar `precisa_gb`: depois do download ainda tem que sobrar a reserva."""
    reserva = RESERVA_MODELO_GB if motivo.startswith("baixar ") else RESERVA_GB
    return garantir(precisa_gb + reserva + 0.5, q, motivo=motivo)


def prateleira() -> set[str]:
    """O melhor modelo local aprovado para codar em cada nível, instalado ou não: é o que o Prometeu tem para oferecer."""
    try:
        from . import arena_prometeu, tartaro
        banidos = {m["model"] for m in tartaro.modelos_no_tartaro()}
        placar = arena_prometeu._placar_unificado()
        escolhidos = set()
        for menor, maior in arena_prometeu.FAIXA_NIVEL.values():
            cands = []
            for p in placar:
                prova = (p.get("funcoes") or {}).get("codigo_patch") or {}
                nome, nota = p["model"], float(prova.get("nota_pct") or 0)
                if (not nome.startswith("nvidia/") and nome not in banidos and p.get("aptidao") != "barrado"
                        and nota >= NOTA_PRATELEIRA and menor < float(p.get("size_gb") or 0) <= maior):
                    cands.append((-nota, float(prova.get("latencia_s") or 999), nome))
            if cands:
                escolhidos.add(min(cands)[2])
        return escolhidos
    except Exception:  # noqa: BLE001 — sem placar não há prateleira; a faxina segue como antes
        log.warning("prateleira do Prometeu indisponível", exc_info=True)
        return set()


# ---------- agente do disco: o retrato (03/12/2026, Felipe: "cria um agente que controla o espaço em disco") ----------

KV_PASTAS = "disco_pastas"
OLLAMA = HOME / ".ollama/models"
# nunca entrar: Drive e iCloud (abrir arquivo da nuvem baixa ele), e pastas de sistema protegidas
NAO_ENTRAR = ["CloudStorage", "Mobile Documents", "Google Drive", "Group Containers", "Containers"]


def blobs_sem_dono(todos: bool = False) -> dict:
    """Arquivos do Ollama que nenhum modelo instalado usa (sobra de download ou de modelo apagado pela metade)."""
    usados = set()
    for f in (OLLAMA / "manifests").rglob("*"):
        if f.is_file():
            try:
                import json
                m = json.loads(f.read_text())
                for c in [m.get("config") or {}] + (m.get("layers") or []):
                    if c.get("digest"):
                        usados.add(c["digest"].replace(":", "-"))
            except Exception:  # noqa: BLE001
                continue
    sobras = []
    for b in (OLLAMA / "blobs").glob("sha256*"):
        nome = b.name.split("-partial")[0]
        if nome not in usados:
            st = b.stat()
            sobras.append({"arquivo": b.name, "gb": round(st.st_size / 2**30, 2), "idade_h": round((time.time() - st.st_mtime) / 3600, 1)})
    sobras.sort(key=lambda x: -x["gb"])
    return {"gb": round(sum(x["gb"] for x in sobras), 2), "arquivos": sobras if todos else sobras[:20],
            "total": len(sobras)}


def _du(pasta: Path, profundidade: int = 1) -> list[dict]:
    if not pasta.is_dir():
        return []
    cmd = ["du", "-k", "-x", "-d", str(profundidade)] + sum((["-I", n] for n in NAO_ENTRAR), []) + [str(pasta)]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    except subprocess.TimeoutExpired:
        return []
    out = []
    for linha in r.stdout.splitlines():
        kb, _, caminho = linha.partition("\t")
        if caminho and caminho != str(pasta):
            out.append({"pasta": caminho.replace(str(HOME), "~"), "gb": round(int(kb) / 2**20, 2)})
    return sorted(out, key=lambda x: -x["gb"])


def varrer_pastas() -> dict:
    """Quem ocupa o disco: pastas do usuário e da Library (sem entrar no Drive/iCloud). Demora: roda de hora em hora."""
    t0 = time.time()
    r = {"em": t0, "home": _du(HOME)[:25], "library": _du(HOME / "Library")[:15]}
    r["segundos"] = round(time.time() - t0, 1)
    db.kv_set(KV_PASTAS, r)
    return r


# ---------- Biblioteca: Caches e Logs (03/12/2026, Felipe: "essas duas pastas a gente pode ficar deletando") ----------

KV_BIBLIOTECA = "disco_biblioteca"
BIBLIOTECA = {   # limite de tamanho, quanto pode crescer em 24 h e a idade mínima do arquivo que sai
    "Caches": {"limite_gb": 3.0, "cresce_gb_24h": 1.0, "idade_dias": 1},
    "Logs": {"limite_gb": 1.0, "cresce_gb_24h": 0.5, "idade_dias": 7},
}


def _pasta_biblioteca(nome: str) -> Path:
    return HOME / "Library" / nome


def _tam_seguro(pasta: Path) -> int:
    """Tamanho somando o que dá para ler (pasta protegida do macOS é pulada, não zera a conta)."""
    n = 0
    for dirpath, _dirs, files in os.walk(pasta, followlinks=False, onerror=lambda e: None):
        for f in files:
            try:
                st = os.lstat(os.path.join(dirpath, f))
                n += st.st_size
            except OSError:
                pass
    return n


def _limpar_velhos(pasta: Path, idade_dias: float) -> int:
    """Apaga arquivos de `pasta` parados há mais de `idade_dias` (o app que está usando o cache não perde o que é
    de agora). Não segue link, não sai da pasta, ignora o que o macOS não deixa mexer."""
    raiz = pasta.resolve()
    limite = time.time() - idade_dias * 86400
    n = 0
    for dirpath, dirnames, filenames in os.walk(pasta, followlinks=False):
        for f in filenames:
            p = Path(dirpath) / f
            try:
                st = p.lstat()
                if p.is_symlink() or not str(p.resolve()).startswith(str(raiz) + os.sep):
                    continue
                if st.st_mtime < limite:
                    p.unlink()
                    n += st.st_size
            except OSError:
                continue
    for dirpath, dirnames, filenames in os.walk(pasta, topdown=False, followlinks=False):
        if Path(dirpath) != pasta:
            try:
                os.rmdir(dirpath)          # só sai se ficou vazia
            except OSError:
                pass
    return n


def cuidar_biblioteca(forcar: bool = False) -> dict:
    """Mede Caches e Logs; se passou do limite ou cresceu rápido em 24 h (ou `forcar`, quando falta disco), apaga os
    arquivos velhos. Guarda o histórico no kv para o painel mostrar a tendência."""
    estado = db.kv_get(KV_BIBLIOTECA, {}) or {}
    hist = [h for h in estado.get("historico", []) if time.time() - h["em"] < 8 * 86400]
    agora = {"em": time.time()}
    for nome in BIBLIOTECA:
        agora[nome] = round(_tam_seguro(_pasta_biblioteca(nome)) / 2**30, 6)
    limpezas = estado.get("limpezas", [])
    total = 0
    for nome, regra in BIBLIOTECA.items():
        ontem = [h[nome] for h in hist if time.time() - h["em"] <= 86400 and nome in h]
        cresceu = round(agora[nome] - min(ontem), 3) if ontem else 0.0
        motivo = ("falta disco" if forcar else f"passou de {regra['limite_gb']} GB" if agora[nome] > regra["limite_gb"]
                  else f"cresceu {cresceu} GB em 24 h" if cresceu > regra["cresce_gb_24h"] else None)
        if motivo:
            liberado = _limpar_velhos(_pasta_biblioteca(nome), regra["idade_dias"])
            total += liberado
            depois = round(_tam_seguro(_pasta_biblioteca(nome)) / 2**30, 6)
            limpezas = ([{"em": time.time(), "pasta": nome, "motivo": motivo, "antes_gb": agora[nome],
                          "depois_gb": depois, "liberado_gb": round(liberado / 2**30, 3)}] + limpezas)[:30]
            if not forcar or liberado > 0:
                audit.record("core", "biblioteca_limpa", target=f"~/Library/{nome}", status="ok",
                             error=f"{motivo}: {agora[nome]} → {depois} GB")
            agora[nome] = depois
    estado = {"historico": (hist + [agora])[-400:], "limpezas": limpezas}
    db.kv_set(KV_BIBLIOTECA, estado)
    return {**estado, "liberado": total}


def _biblioteca_para_painel() -> list[dict]:
    estado = db.kv_get(KV_BIBLIOTECA, {}) or {}
    hist = estado.get("historico", [])
    out = []
    for nome, regra in BIBLIOTECA.items():
        pontos = [(h["em"], h[nome]) for h in hist if nome in h]
        ontem = [g for em, g in pontos if time.time() - em <= 86400]
        ult = next((x for x in estado.get("limpezas", []) if x["pasta"] == nome), None)
        out.append({"pasta": f"~/Library/{nome}", **regra, "gb": pontos[-1][1] if pontos else None,
                    "cresceu_24h_gb": round(pontos[-1][1] - min(ontem), 3) if ontem else None,
                    "serie": [g for _, g in pontos[-48:]], "ultima_limpeza": ult})
    return out


def retrato(q=None) -> dict:
    """Tudo que o painel mostra na aba Disco."""
    total, usado, livre = shutil.disk_usage("/")
    livre_gb_ = livre / 2**30
    modelos = plano_modelos(q) if q is not None else []
    eventos = db.query("SELECT ts, action, target, status, error FROM audit_events WHERE action IN "
                       "('disk_cleanup', 'model_deleted', 'model_delete_denied', 'archived') ORDER BY ts DESC LIMIT 30")
    return {
        "total_gb": round(total / 2**30, 1), "livre_gb": round(livre_gb_, 1), "reserva_gb": RESERVA_GB, "alvo_gb": ALVO_GB,
        "situacao": "ok" if livre_gb_ >= ALVO_GB else "abaixo do alvo" if livre_gb_ >= RESERVA_GB else "abaixo da reserva",
        "baixar_ate_gb": round(max(0.0, livre_gb_ - RESERVA_GB - 0.5), 1),   # maior download que cabe sem apagar nada
        "modelos": modelos, "modelos_gb": round(sum(m["size_gb"] for m in modelos), 1),
        "ollama_sobras": blobs_sem_dono(),
        "pastas": db.kv_get(KV_PASTAS, {}) or {},
        "biblioteca": _biblioteca_para_painel(),
        "drive": bool(drive_raiz()),
        "guardados": guardados(),
        "oportunidades": db.kv_get(KV_OPORTUNIDADES, {}) or {},
        "reservas": [dict(r) for r in db.query("SELECT * FROM modelo_reservas WHERE fim IS NULL AND ate > ? "
                                                "ORDER BY ate", (time.time(),))],
        "regras_arquivo": [{"app": a, "pasta": str(p).replace(str(HOME), "~"), "destino": r.get("dest")}
                           for a, p, r in _regras_arquivo()],
        "eventos": [dict(e) for e in eventos],
    }


def _loop_pastas() -> None:
    while True:
        try:
            if time.time() - float((db.kv_get(KV_PASTAS, {}) or {}).get("em") or 0) > 3600:
                varrer_pastas()
                cuidar_biblioteca()
                procurar_oportunidades()
        except Exception:  # noqa: BLE001
            log.exception("varredura do disco")
        time.sleep(600)


def start_worker() -> None:
    if os.environ.get("GATEWAY_DISCO_VARRER", "1") == "0":
        return
    threading.Thread(target=_loop_pastas, daemon=True, name="gateway-disco-pastas").start()


BAIXADO_ESPERA_MIN = float(os.environ.get("GATEWAY_DISK_BAIXADO_ESPERA_MIN", "30"))


def guardar_modelos() -> bool:
    """Felipe, 03/12/2026: "só vamos manter modelos se tivermos 150 GB livres"."""
    return livre_gb() >= MANTER_MODELOS_GB


RESERVA_MODELO_MAX_S = 900


def producao(q=None) -> dict[str, list[str]]:
    """Modelos escolhidos pelas apps (manifesto, sem '*', e pin): ficam no disco (Felipe, 03/12/2026: "os que
    escolhemos, nós usamos"). Só o que é de garimpo/teste sai depois de usado."""
    out: dict[str, list[str]] = {}
    for a in registry.all_apps():
        for m in ((a.get("manifest") or {}).get("ai") or {}).get("models") or []:
            if m != "*":
                out.setdefault(m.split(":latest")[0], []).append(a["name"])
    try:
        for p in (q.pins() if q is not None else []):
            out.setdefault(p["model"].split(":latest")[0], []).append(p.get("app") or "?")
    except Exception:  # noqa: BLE001
        pass
    return out


def reservados() -> set[str]:
    return {r["model"].split(":latest")[0] for r in db.query(
        "SELECT model FROM modelo_reservas WHERE fim IS NULL AND ate > ?", (time.time(),))}


def reservar_modelo(app: str, model: str, ttl_s: float = RESERVA_MODELO_MAX_S, motivo: str = "") -> dict:
    """A app vai usar o modelo várias vezes com intervalo sem tarefa na fila (ex.: escreve → roda na sandbox →
    corrige): enquanto a reserva vale, nem a fila nem o agente do disco apagam o modelo. Prazo máximo de 15 min,
    renovável."""
    import uuid
    ttl = max(30.0, min(float(ttl_s or RESERVA_MODELO_MAX_S), RESERVA_MODELO_MAX_S))
    rid = "res_" + uuid.uuid4().hex[:12]
    db.garantir_modelo(model)
    agora = time.time()
    db.execute("INSERT INTO modelo_reservas(id, app, model, motivo, criada_em, ate) VALUES(?,?,?,?,?,?)",
               (rid, app, model, (motivo or "")[:200], agora, agora + ttl))
    audit.record("ai", "modelo_reservado", app=app, target=model, ref=rid, kind=(motivo or "")[:80])
    return {"ok": True, "id": rid, "ate": agora + ttl, "ttl_s": ttl}


def renovar_reserva(rid: str, app: str, ttl_s: float = RESERVA_MODELO_MAX_S) -> dict:
    ttl = max(30.0, min(float(ttl_s or RESERVA_MODELO_MAX_S), RESERVA_MODELO_MAX_S))
    r = db.one("SELECT app FROM modelo_reservas WHERE id=? AND fim IS NULL", (rid,))
    if not r or (app != "admin" and r["app"] != app):
        return {"ok": False, "erro": "reserva não encontrada"}
    db.execute("UPDATE modelo_reservas SET ate=? WHERE id=?", (time.time() + ttl, rid))
    return {"ok": True, "id": rid, "ate": time.time() + ttl}


def liberar_reserva(rid: str, app: str) -> bool:
    r = db.one("SELECT app, model FROM modelo_reservas WHERE id=? AND fim IS NULL", (rid,))
    if not r or (app != "admin" and r["app"] != app):
        return False
    db.execute("UPDATE modelo_reservas SET fim=? WHERE id=?", (time.time(), rid))
    audit.record("ai", "modelo_reserva_fim", app=r["app"], target=r["model"], ref=rid)
    return True


# 08/12/2026, Felipe: "a gente tem um modelo grandão de 8 GB... acho que a gente pode manter ele, porque o download dele
# não vai ser bom. E a gente só faz isso pros menores. Até 1 GB a gente baixa toda hora". Modelo de app (manifesto/pin)
# acima de PEQUENO_GB fica no disco depois de usar; o pequeno e o do garimpo saem. Faltando espaço (abaixo da reserva),
# a faxina de emergência ainda tira os grandes, por último (lei do CLAUDE.md: espaço em disco SEMPRE).
PEQUENO_GB = float(os.environ.get("GATEWAY_DISK_PEQUENO_GB", "1"))


def _tamanho_gb(model: str, q) -> float:
    try:
        for m in q.installed_models():
            if m.get("name") in (model, f"{model}:latest"):
                return float(m.get("size_gb") or 0)
    except Exception:  # noqa: BLE001
        pass
    return estimar_gb(model)


def nota_cheia(model: str) -> bool:
    """100% em tudo: as 6 provas válidas do Prometeu, todas com nota 100."""
    from . import arena_prometeu
    base = model.split(":latest")[0]
    notas = {r["funcao"]: float(r["nota_pct"] or 0) for r in arena_prometeu.provas_validas()
             if r["model"].split(":latest")[0] == base}
    return all(notas.get(f, 0) >= 100 for f in arena_prometeu.FUNCOES)


def motivo_para_ficar(model: str) -> Optional[str]:
    """Felipe, 22/12/2026: a Héstia apaga todo modelo que não tem 100% em tudo; quem fica sem isso é escolha do Prometeu
    (testando agora) com o Zeus (prioridade a quem usa). Não há mais modelo base fixo, nem pin que segure."""
    from . import zeus
    from . import prometeu_leve
    if model == prometeu_leve.atual():
        return "arma leve do Prometeu"
    if nota_cheia(model):
        return "100% em todas as provas"
    if "embed" in model:
        return "embedding não faz prova"
    if model.removesuffix(":latest") in prateleira():
        return "o melhor aprovado do nível: o Prometeu precisa ter o que oferecer"
    if model in fazendo_prova():
        return "fazendo prova"
    if zeus.segura_no_ssd(model):
        return "Zeus deu prioridade a quem usa"
    return None


def fazendo_prova() -> set[str]:
    """Felipe, 22/12/2026: "enquanto estiver com o status de fazendo prova, não deleta". Em prova agora, com a bateria
    começada e não terminada (sobrevive ao reinício do Gateway) ou com o garimpo, que apaga sozinho no fim."""
    from . import arena_prometeu
    feitas: dict[str, set] = {}
    for r in arena_prometeu.provas_validas():
        feitas.setdefault(r["model"], set()).add(r["funcao"])
    return (arena_prometeu.em_prova() | {m for m, f in feitas.items() if not f >= set(arena_prometeu.FUNCOES)}
            | {r["model"] for r in db.query("SELECT model FROM garimpo WHERE status IN ('baixando','baixado')")})


def pode_apagar_depois_de_usar(model: str, q=None) -> bool:
    base = model.split(":latest")[0]
    if q is not None and hasattr(q, "is_protected"):
        prot, why = q.is_protected(model)
        if prot and not str(why).startswith("pin de"):
            return False
    return not guardar_modelos() and base not in reservados() and not motivo_para_ficar(model)


def apagar_modelos_ociosos(q) -> list[str]:
    """Abaixo de MANTER_MODELOS_GB livres, tira do disco todo modelo que não está carregado nem na fila (a fila recusa
    core e modelo com tarefa esperando ou rodando). Baixa de novo quando uma app pedir."""
    from . import zeus_porta
    if not zeus_porta.pode("hestia", "limpar disco: apagar modelo ocioso"):
        return []
    if q is None or guardar_modelos():
        return []
    if getattr(q, "_pulling", False) or getattr(q, "_baixando", None):
        return []      # 03/12/2026: apagar durante um download cancelava o download ("context canceled")
    carregados = {m.get("name") for m in q.loaded_models()}
    res = reservados()
    apagados = []
    for m in q.installed_models():
        nome = m.get("name", "")
        if nome in carregados:
            continue
        if time.time() - _baixado_em(m) < BAIXADO_ESPERA_MIN * 60:
            continue   # baixou agora e ainda não foi usado: quem apaga depois do uso é a fila
        if nome.split(":latest")[0] in res:
            continue   # reservado por app num laço de trabalho (até 15 min): fica
        if motivo_para_ficar(nome):
            continue
        prot, why = q.is_protected(nome) if hasattr(q, "is_protected") else (False, "")
        if prot and not str(why).startswith("pin de"):
            continue   # com tarefa na fila: nem tenta (evita audit "denied")
        ok, _why = q.delete_model(nome, forcar=True)
        if ok:
            apagados.append(nome)
    return apagados


# ---------- guardar no Drive e trazer de volta (03/12/2026, Felipe: "podemos fazer um backup e usar depois?") ----------

PASTA_DRIVE_GUARDADOS = "Gateway-guardados"
NUNCA_GUARDAR = ["Library", "Gateway", "Falador", "Investigador", ".ollama", "Google Drive"]


def _pasta_permitida(pasta: Path) -> Optional[str]:
    """Só pasta de verdade dentro da home, fora do Drive e fora do que as apps usam para rodar."""
    if pasta.is_symlink():
        return "é um atalho (link); guardo só a pasta de verdade"
    real = pasta.resolve()
    if not real.is_dir():
        return "não é uma pasta"
    if real.parent != HOME.resolve():
        return "só guardo pastas que ficam direto na sua pasta de usuário (ex.: ~/.gemini)"
    if real.name in NUNCA_GUARDAR:
        return f"{real.name} é usada pelas apps ou pelo sistema"
    return None


def _em_uso(pasta: Path) -> list[str]:
    """Programas com arquivo aberto dentro da pasta (Antigravity aberto, por exemplo)."""
    try:
        r = subprocess.run(["lsof", "-Fc", "+D", str(pasta)], capture_output=True, text=True, timeout=600)
    except subprocess.TimeoutExpired:
        return ["(não deu para conferir a tempo)"]
    return sorted({linha[1:] for linha in r.stdout.splitlines() if linha.startswith("c")})


def guardar_no_drive(pasta: str, destino: Optional[Path] = None) -> dict:
    """Compacta a pasta num .tar.gz no Drive, confere que o arquivo abre com todos os arquivos e só então apaga do Mac."""
    p = Path(os.path.expanduser(pasta))
    gid = f"{p.name.lstrip('.') or 'pasta'}-{time.strftime('%Y%m%d-%H%M%S')}"
    raiz = destino or drive_raiz()
    reg = {"id": gid, "pasta": str(p).replace(str(HOME), "~"), "arquivo": "", "status": "recusado", "gb": None,
           "arquivos": None, "erro": None, "guardado_em": time.time(), "restaurado_em": None}

    def gravar() -> None:
        db.execute("INSERT OR REPLACE INTO disco_guardados(id, pasta, arquivo, status, gb, arquivos, erro, guardado_em, "
                   "restaurado_em) VALUES(?,?,?,?,?,?,?,?,?)", tuple(reg[k] for k in (
                       "id", "pasta", "arquivo", "status", "gb", "arquivos", "erro", "guardado_em", "restaurado_em")))

    def fim(status: str, erro: Optional[str] = None) -> dict:
        reg.update(status=status, erro=erro)
        gravar()
        audit.record("core", "pasta_guardada" if status == "guardado" else "pasta_nao_guardada", target=reg["pasta"],
                     status="ok" if status == "guardado" else "error", error=erro)
        return dict(reg)

    motivo = _pasta_permitida(p)
    if motivo:
        return fim("recusado", motivo)
    if raiz is None:
        return fim("recusado", "Google Drive não encontrado")
    abertos = _em_uso(p)
    if abertos:
        return fim("recusado", "feche antes: " + ", ".join(abertos[:5]))
    tam = _tam_seguro(p)
    if livre_gb() < tam / 2**30 + RESERVA_GB:     # o Drive segura uma cópia no Mac até subir
        return fim("recusado", f"sem espaço para a cópia temporária ({tam / 2**30:.1f} GB)")
    pasta_drive = raiz / PASTA_DRIVE_GUARDADOS
    pasta_drive.mkdir(parents=True, exist_ok=True)
    arq = pasta_drive / f"{gid}.tar.gz"
    reg.update(arquivo=str(arq).replace(str(HOME), "~"), gb=round(tam / 2**30, 2))
    n = sum(len(fs) + len(ds) for _, ds, fs in os.walk(p, followlinks=False)) + 1
    reg["arquivos"] = n
    reg["status"] = "guardando"
    gravar()                                       # o painel mostra "guardando" enquanto compacta
    r = subprocess.run(["tar", "-czf", str(arq), "-C", str(p.parent), p.name], capture_output=True, text=True)
    if r.returncode != 0:
        arq.unlink(missing_ok=True)
        return fim("erro", f"tar: {r.stderr[-300:]}")
    lista = subprocess.run(["tar", "-tzf", str(arq)], capture_output=True, text=True)   # lê o arquivo inteiro
    if lista.returncode != 0 or len([x for x in lista.stdout.splitlines() if x.strip()]) < n:
        return fim("erro", f"conferência falhou: {len(lista.stdout.splitlines())} de {n} itens no arquivo; "
                           "a pasta NÃO foi apagada")
    if p.resolve().parent != HOME.resolve() or p.is_symlink():   # confere de novo antes de apagar
        return fim("erro", "a pasta mudou de lugar; não apaguei")
    shutil.rmtree(p)
    return fim("guardado")


def trazer_do_drive(gid: str) -> dict:
    g = db.one("SELECT * FROM disco_guardados WHERE id=?", (gid,))
    if not g or g["status"] != "guardado":
        return {"ok": False, "erro": "nada guardado com esse nome"}
    pasta = Path(os.path.expanduser(g["pasta"]))
    arq = Path(os.path.expanduser(g["arquivo"]))
    if pasta.exists():
        return {"ok": False, "erro": f"{g['pasta']} já existe; não sobrescrevo"}
    if not arq.exists():
        return {"ok": False, "erro": "o arquivo não está no Drive"}
    r = subprocess.run(["tar", "-xzf", str(arq), "-C", str(pasta.parent)], capture_output=True, text=True)
    if r.returncode != 0:
        return {"ok": False, "erro": f"tar: {r.stderr[-300:]}"}
    db.execute("UPDATE disco_guardados SET status='restaurado', restaurado_em=? WHERE id=?", (time.time(), gid))
    audit.record("core", "pasta_restaurada", target=g["pasta"], status="ok")
    return {"ok": True, "pasta": g["pasta"]}


def guardados() -> list[dict]:
    return [dict(r) for r in db.query("SELECT * FROM disco_guardados ORDER BY guardado_em DESC LIMIT 30")]


# ---------- oportunidades de liberar espaço (03/12/2026, Felipe: "eu quero achar oportunidades") ----------

KV_OPORTUNIDADES = "disco_oportunidades"
APP_PARADO_DIAS = 60
ARQUIVO_GRANDE_GB = 0.5
ARQUIVO_PARADO_DIAS = 60
OPORTUNIDADE_MIN_GB = 0.2
APLICATIVOS = Path("/Applications")


def _ultimo_uso_app(app: Path) -> Optional[float]:
    """Quando o app rodou pela última vez: a preferência dele (~/Library/Preferences/<bundle>.plist) muda quando roda."""
    import plistlib
    try:
        bid = plistlib.loads((app / "Contents/Info.plist").read_bytes()).get("CFBundleIdentifier")
    except Exception:  # noqa: BLE001
        return None
    datas = [f.stat().st_mtime for f in [HOME / f"Library/Preferences/{bid}.plist",
                                          HOME / f"Library/Application Support/{bid}",
                                          HOME / f"Library/Caches/{bid}"] if f.exists()]
    return max(datas) if datas else None


def _item(caminho: Path, gb: float, tipo: str, motivo: str, ultimo: Optional[float] = None) -> dict:
    import hashlib
    c = str(caminho)
    return {"id": hashlib.sha1(c.encode(), usedforsecurity=False).hexdigest()[:12], "caminho": c.replace(str(HOME), "~"), "gb": round(gb, 2),
            "tipo": tipo, "motivo": motivo, "ultimo_uso": ultimo,
            "pode_guardar": _pasta_permitida(caminho) is None if caminho.is_dir() else False}


def procurar_oportunidades() -> list[dict]:
    """Onde dá para liberar espaço, do maior para o menor. Só aponta: quem apaga é o botão no painel (ou a faxina
    automática, no que se refaz sozinho)."""
    agora = time.time()
    achados: list[dict] = []
    vistos: set[str] = set()

    def add(it: dict) -> None:
        if it["caminho"] not in vistos and it["gb"] >= OPORTUNIDADE_MIN_GB:
            vistos.add(it["caminho"])
            achados.append(it)

    apps = {}
    for app in APLICATIVOS.glob("*.app"):
        apps[app.stem.lower()] = (app, _ultimo_uso_app(app))
    for app, ultimo in apps.values():                                        # apps parados
        if ultimo and agora - ultimo > APP_PARADO_DIAS * 86400:
            add(_item(app, _tam_seguro(app) / 2**30, "app parado",
                      f"não abre há {int((agora - ultimo) / 86400)} dias", ultimo))
    for x in _du(HOME / "Library/Application Support")[:15]:                  # dados de app
        p = Path(x["pasta"].replace("~", str(HOME), 1))
        par = next(((a, u) for n, (a, u) in apps.items() if n in p.name.lower() or p.name.lower() in n), None)
        uso = par[1] if par else None
        motivo = ("dados de app" + (f"; o app não abre há {int((agora - uso) / 86400)} dias" if uso and
                  agora - uso > APP_PARADO_DIAS * 86400 else "") + (" (app já não está instalado)" if not par and
                  p.name[:1].isupper() and "." not in p.name and p.name not in ("Google", "Claude") else ""))
        add(_item(p, x["gb"], "dados de app", motivo, uso))
    for x in _du(HOME / "Library/Caches")[:10]:                               # caches
        add(_item(Path(x["pasta"].replace("~", str(HOME), 1)), x["gb"], "cache", "se refaz sozinho quando o app precisa"))
    for x in _du(HOME / ".cache")[:10]:
        add(_item(Path(x["pasta"].replace("~", str(HOME), 1)), x["gb"], "cache de ferramenta",
                  "pip/uv/modelos baixados por ferramenta; volta quando precisar"))
    for p in list(HOME.glob("*")) + list(HOME.glob(".*/*")):                  # backups esquecidos
        n = p.name.lower()
        if p.is_dir() and not p.is_symlink() and any(k in n for k in ("backup", "bak", "copia", "old")):
            add(_item(p, _tam_seguro(p) / 2**30, "backup", "cópia antiga", p.stat().st_mtime))
    try:                                                                      # arquivos grandes parados
        r = subprocess.run(["find", str(HOME), "-xdev", "(", "-path", str(HOME / "Library"), "-o", "-path",
                            str(HOME / ".ollama"), "-o", "-name", "Google Drive", "-o", "-name", "node_modules",
                            ")", "-prune", "-o", "-type", "f", "-size", f"+{int(ARQUIVO_GRANDE_GB * 1024)}M",
                            "-print"], capture_output=True, text=True, timeout=900)
        for linha in r.stdout.splitlines():
            f = Path(linha)
            try:
                st = f.stat()
            except OSError:
                continue
            if agora - st.st_mtime > ARQUIVO_PARADO_DIAS * 86400:
                add(_item(f, st.st_size / 2**30, "arquivo grande",
                          f"não muda há {int((agora - st.st_mtime) / 86400)} dias", st.st_mtime))
    except subprocess.TimeoutExpired:
        pass
    achados.sort(key=lambda x: -x["gb"])
    db.kv_set(KV_OPORTUNIDADES, {"em": agora, "itens": achados[:40]})
    return achados[:40]


def acao_oportunidade(oid: str, acao: str) -> dict:
    """Botão do painel. Só age no que o agente listou (o caminho vem da lista dele, não de quem chama)."""
    lista = (db.kv_get(KV_OPORTUNIDADES, {}) or {}).get("itens", [])
    it = next((x for x in lista if x["id"] == oid), None)
    if not it:
        return {"ok": False, "erro": "não está na lista do agente (varra de novo)"}
    p = Path(it["caminho"].replace("~", str(HOME), 1))
    if acao == "guardar":
        threading.Thread(target=guardar_no_drive, args=(str(p),), daemon=True).start()
        return {"ok": True, "acao": "guardando no Drive"}
    if acao != "apagar":
        return {"ok": False, "erro": "ação desconhecida"}
    if not p.exists():
        return {"ok": False, "erro": "já não existe"}
    real = p.resolve()
    drive = drive_raiz()
    if p.is_symlink() or (drive and str(real).startswith(str(drive.resolve()))) or \
            not (str(real).startswith(str(HOME.resolve()) + os.sep) or str(real).startswith(str(APLICATIVOS.resolve()) + os.sep)):
        return {"ok": False, "erro": "fora do lugar permitido (atalho, Drive ou fora da sua pasta)"}
    antes = livre_gb()
    if real.is_dir():
        shutil.rmtree(real, ignore_errors=True)
    else:
        real.unlink(missing_ok=True)
    feito = round(livre_gb() - antes, 2)
    audit.record("core", "oportunidade_apagada", target=it["caminho"], status="ok",
                 error=f"{it['tipo']}: {it['gb']} GB ({it['motivo']})")
    estado = db.kv_get(KV_OPORTUNIDADES, {}) or {}
    estado["itens"] = [x for x in estado.get("itens", []) if x["id"] != oid]
    db.kv_set(KV_OPORTUNIDADES, estado)
    return {"ok": True, "liberado_gb": feito}
