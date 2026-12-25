"""Backup diário dos bancos do PostgreSQL (02/12/2026, Felipe: "você precisa dar as ferramentas para o gateway").

Todo dia às 03:30 (horário do Mac), um `pg_dump -Fc` de cada banco do PostgreSQL local (menos os de teste e os
modelos) vai para o Google Drive, em `Meu Drive/Gateway-backups/postgres/AAAA-MM-DD/<banco>.dump`.
  * conferido: `pg_restore --list` lê o arquivo inteiro; arquivo que não abre não conta como backup;
  * retenção: os últimos 7 dias e mais 4 domingos; só apaga pastas com nome de data (vão para a lixeira do Drive);
  * espaço no Mac: só o backup mais novo fica no disco; os outros ficam só na nuvem, depois de enviados (22/12/2026);
  * falhou (sem Drive, dump quebrado): aviso no grupo admin. Deu certo: só auditoria.
Status: GET /v1/admin/backup; agora: POST /v1/admin/backup (admin).
Restaurar: pg_restore -d <banco_novo> <arquivo>.dump  (crie o banco antes com createdb).
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

from . import audit, db

log = logging.getLogger("gateway.backup")

BIN = "/opt/homebrew/opt/postgresql@16/bin"
PG_DUMP = os.path.join(BIN, "pg_dump") if os.path.exists(os.path.join(BIN, "pg_dump")) else "pg_dump"
PG_RESTORE = os.path.join(BIN, "pg_restore") if os.path.exists(os.path.join(BIN, "pg_restore")) else "pg_restore"
PSQL = os.path.join(BIN, "psql") if os.path.exists(os.path.join(BIN, "psql")) else "psql"
PG_URL = os.environ.get("GATEWAY_BACKUP_PG_URL", "postgresql://felipeflose@localhost:5432")
HORA = (3, 30)
DIARIOS, DOMINGOS = 7, 4
KV = "backup_postgres"
_lock = threading.Lock()


def destino() -> Optional[Path]:
    from .disco import drive_raiz
    raiz = drive_raiz()
    return raiz / "Gateway-backups" / "postgres" if raiz else None


def _listar_bancos() -> list[str]:
    r = subprocess.run([PSQL, f"{PG_URL}/postgres", "-Atc", "SELECT datname FROM pg_database WHERE NOT datistemplate"],
                       capture_output=True, text=True, timeout=30, check=True)
    return [x.strip() for x in r.stdout.splitlines() if x.strip()]


def bancos() -> list[str]:
    from . import ambiente
    fora = ambiente.copias(os.environ) | {"postgres"}   # as cópias de QA/dev são descartáveis (mesma regra de dba.bancos)
    return sorted(b for b in _listar_bancos()
                  if b not in fora and not b.startswith("template") and not b.endswith("_test"))


def _dump(banco: str, arq: Path) -> None:
    subprocess.run([PG_DUMP, "-Fc", "-Z", "6", "-f", str(arq), f"{PG_URL}/{banco}"],
                   capture_output=True, text=True, timeout=3600, check=True)


def _conferir(arq: Path) -> bool:
    try:
        r = subprocess.run([PG_RESTORE, "--list", str(arq)], capture_output=True, text=True, timeout=600)
        return r.returncode == 0 and any(tok in r.stdout for tok in ("TABLE", "SCHEMA", "Archive created", "TOC Entries"))
    except Exception:  # noqa: BLE001
        return False


def aplicar_retencao(pasta: Path, hoje: date) -> list[str]:
    """Mantém os últimos DIARIOS dias e os DOMINGOS domingos anteriores. Só mexe em pastas AAAA-MM-DD."""
    datas = []
    for p in pasta.iterdir():
        try:
            datas.append((date.fromisoformat(p.name), p))
        except ValueError:
            continue
    datas.sort(reverse=True)
    manter = {d for d, _ in datas if (hoje - d).days < DIARIOS}
    domingos = [d for d, _ in datas if d not in manter and d.weekday() == 6][:DOMINGOS]
    manter |= set(domingos)
    apagados = []
    for d, p in datas:
        if d not in manter and p.is_dir():
            shutil.rmtree(p)
            apagados.append(p.name)
    return apagados


# Pede ao macOS para tirar do disco a cópia local; quem ainda não subiu fica. O arquivo continua no Drive.
_SOLTAR_JS = """ObjC.import('Foundation');
function run(a){return JSON.stringify(a.filter(p=>{const u=$.NSURL.fileURLWithPath(p),v=$();
u.getResourceValueForKeyError(v,$.NSURLUbiquitousItemIsUploadedKey,null);
return ObjC.unwrap(v)===true && $.NSFileManager.defaultManager.evictUbiquitousItemAtURLError(u,null)}))}"""


def _soltar(arquivos: list[str]) -> list[str]:
    r = subprocess.run(["/usr/bin/osascript", "-l", "JavaScript", "-e", _SOLTAR_JS, *arquivos],
                       capture_output=True, text=True, timeout=120, check=True)
    return json.loads(r.stdout or "[]")


def soltar_antigos(base: Optional[Path] = None) -> dict:
    """Deixa só na nuvem os backups anteriores ao mais novo. Nada é apagado: abrir o arquivo baixa de novo."""
    base = base or destino()
    datas = []
    for p in (base.iterdir() if base and base.is_dir() else []):
        try:
            datas.append((date.fromisoformat(p.name), p))
        except ValueError:
            continue
    locais = {}
    for _, p in sorted(datas)[:-1]:
        for arq in p.glob("*.dump"):
            ocupa = arq.stat().st_blocks * 512          # 0 = já está só na nuvem
            if ocupa:
                locais[str(arq)] = ocupa
    soltos = _soltar(sorted(locais)) if locais else []
    return {"soltos": len(soltos), "gb": round(sum(locais.get(a, 0) for a in soltos) / 1024**3, 2),
            "esperando_envio": len(locais) - len(soltos)}


def fazer() -> dict:
    """Faz o backup de hoje agora. Devolve o resultado (também guardado em kv)."""
    from . import whatsapp
    with _lock:
        t0 = time.time()
        base = destino()
        if base is None:
            res = {"ok": False, "erro": "Google Drive não encontrado", "em": t0}
            db.kv_set(KV, res)
            whatsapp.notify_admin("⚠️ Backup dos bancos não foi feito: Google Drive não encontrado.", key="backup")
            return res
        pasta = base / date.today().isoformat()
        pasta.mkdir(parents=True, exist_ok=True)
        res = {"ok": True, "pasta": str(pasta), "em": t0, "bancos": {}}
        for banco in bancos():
            arq = pasta / f"{banco}.dump"
            item = {"conferido": False}
            try:
                _dump(banco, arq)
                item["bytes"] = arq.stat().st_size
                item["conferido"] = _conferir(arq)
                if not item["conferido"]:
                    item["erro"] = "pg_restore não conseguiu ler o arquivo"
            except subprocess.CalledProcessError as e:
                item["erro"] = (e.stderr or str(e))[:300]
            except Exception as e:  # noqa: BLE001
                item["erro"] = str(e)[:300]
            res["bancos"][banco] = item
            if not item["conferido"]:
                res["ok"] = False
        try:
            res["apagados"] = aplicar_retencao(base, date.today()) if res["ok"] else []
        except OSError as e:
            res["erro_retencao"] = str(e)[:200]
        res["segundos"] = round(time.time() - t0, 1)
        db.kv_set(KV, res)
        falhas = [b for b, i in res["bancos"].items() if not i["conferido"]]
        audit.record("core", "backup_postgres", direction="admin", status="ok" if res["ok"] else "error",
                     kind=f"{len(res['bancos'])} bancos", error=", ".join(falhas) or None)
        if falhas:
            whatsapp.notify_admin(f"⚠️ Backup dos bancos falhou em: {', '.join(falhas)}. Veja GET /v1/admin/backup.",
                                  key="backup")
        return res


def estado() -> dict:
    return db.kv_get(KV, {}) or {"ok": None, "erro": "nenhum backup feito ainda"}


def _proximo(agora: datetime) -> datetime:
    alvo = agora.replace(hour=HORA[0], minute=HORA[1], second=0, microsecond=0)
    return alvo if alvo > agora else alvo + timedelta(days=1)


def _loop() -> None:
    while True:
        try:
            ultimo = float((estado() or {}).get("em") or 0)
            if time.time() - ultimo > 26 * 3600:       # passou da hora (Mac desligado, reinício): faz logo
                fazer()
            espera = (_proximo(datetime.now()) - datetime.now()).total_seconds()
            time.sleep(max(60, espera))
            fazer()
        except Exception:  # noqa: BLE001
            log.exception("erro no backup dos bancos")
            time.sleep(3600)


def start_worker() -> None:
    if os.environ.get("GATEWAY_BACKUP", "1") == "0":
        return
    threading.Thread(target=_loop, daemon=True, name="gateway-backup").start()
