"""Héstia — Guardiã da Chama, do SSD, do PostgreSQL e dos Backups (parceiro N2: ⚒️ Hefesto).

Autonomia:
  - Vigia espaço livre no SSD e previne quedas abaixo de 20 GB acionando limpeza segura de caches/parciais (`disco`).
  - Monitora tamanho dos bancos PostgreSQL e integridade de backups recentes no Drive.
  - Diagnostica tendências de crescimento via LLM local pela fila de IA (P3).
  - Delega para ⚒️ Hefesto (N2) quando SSD continua crítico (<15 GB) ou há crescimento anômalo de banco/backup falho.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import threading
import time
from collections.abc import Callable
from pathlib import Path

from . import atlas, audit, db, disco, panteao

log = logging.getLogger("gateway.hestia")

AGENTE = "hestia"
INTERVALO_PADRAO = int(os.environ.get("HESTIA_INTERVALO", "600"))
SSD_ALERTA_GB = float(os.environ.get("HESTIA_SSD_ALERTA_GB", "20.0"))
SSD_CRITICO_GB = float(os.environ.get("HESTIA_SSD_CRITICO_GB", "15.0"))
PG_ALERTA_MB = float(os.environ.get("HESTIA_PG_ALERTA_MB", "4096.0"))
GANHO_MIN_GB = 0.3     # limpeza que libera menos que isto e não volta à meta não resolveu nada

_lock = threading.Lock()
_worker: threading.Thread | None = None
_ULT_LIMPEZA_SSD_TS = 0.0
_LIMPEZA_SSD_COOLDOWN_S = float(os.environ.get("HESTIA_LIMPEZA_COOLDOWN_S", "300"))


def espaco_modelos_ollama(caminho_override: str | Path | None = None) -> dict:
    """Mede o volume REAL onde os modelos do Ollama ficam (ex.: pen-drive /Volumes/Opa via symlink ou OLLAMA_MODELS)."""
    bruto = str(caminho_override) if caminho_override is not None else (os.environ.get("OLLAMA_MODELS") or os.path.expanduser("~/.ollama/models"))
    p = Path(bruto).expanduser()
    try:
        symlink_quebrado = p.is_symlink() and not p.exists()
        if symlink_quebrado:
            alvo = os.readlink(p)
            return {
                "caminho": str(alvo),
                "externo": True,
                "montado": False,
                "livre_gb": 0.0,
                "total_gb": 0.0,
                "uso_pct": 100.0,
            }
        real = p.resolve()
        alvo_du = real if real.exists() else (real.parent if real.parent.exists() else Path("/"))
        du = shutil.disk_usage(alvo_du)
        externo = os.stat(alvo_du).st_dev != os.stat("/").st_dev
        tot_b = getattr(du, "total", du.free)
        used_b = getattr(du, "used", max(0, tot_b - du.free))
        return {
            "caminho": str(real),
            "externo": externo,
            "montado": True,
            "livre_gb": round(du.free / (1024**3), 2),
            "total_gb": round(tot_b / (1024**3), 1),
            "uso_pct": round(used_b / max(1, tot_b) * 100, 1),
        }
    except Exception:
        du = shutil.disk_usage("/")
        tot_b = getattr(du, "total", du.free)
        used_b = getattr(du, "used", max(0, tot_b - du.free))
        return {
            "caminho": "/",
            "externo": False,
            "montado": True,
            "livre_gb": round(du.free / (1024**3), 2),
            "total_gb": round(tot_b / (1024**3), 1),
            "uso_pct": round(used_b / max(1, tot_b) * 100, 1),
        }


def coletar_saude() -> dict:
    """Lê estado real do SSD, PostgreSQL e últimos backups."""
    du = shutil.disk_usage("/")
    ssd_livre_gb = round(du.free / (1024**3), 2)
    ssd_total_gb = round(du.total / (1024**3), 1)
    ssd_uso_pct = round(du.used / max(1, du.total) * 100, 1)
    vol_modelos = espaco_modelos_ollama()

    pg_total_mb = 0.0
    bancos: list[dict] = []
    try:
        from . import ambiente
        fora = ambiente.copias(os.environ) | {"postgres"}
        rows = db.query("SELECT datname, pg_database_size(datname) AS sz FROM pg_database WHERE datistemplate = false ORDER BY sz DESC")
        for r in rows:
            nome = str(r["datname"])
            if (nome in fora or nome.endswith("_test")
                    or nome.startswith(("ensaio_", "dba_teste_", "restauro_"))):
                continue
            mb = round(float(r["sz"]) / (1024**2), 1)
            if len(bancos) < 10:
                bancos.append({"nome": nome, "mb": mb})
            pg_total_mb += mb
        pg_total_mb = round(pg_total_mb, 1)
    except Exception:
        pass  # SQLite nos testes

    ult_backup = db.one("SELECT ts, status, error FROM audit_events WHERE action='backup_postgres' ORDER BY ts DESC LIMIT 1")
    return {
        "ssd_livre_gb": ssd_livre_gb,
        "ssd_total_gb": ssd_total_gb,
        "ssd_uso_pct": ssd_uso_pct,
        "modelos_volume": vol_modelos,
        "pg_total_mb": pg_total_mb,
        "bancos": bancos,
        "ultimo_backup": ult_backup,
    }


def tirar_sem_provas(q) -> list[dict]:
    """Felipe, 22/12/2026: "você tem o foco de deletar todo modelo que não tem 100% em tudo". Quem fica sem isso é escolha
    do Prometeu (fazendo prova) com o Zeus (até 1 h depois do último pedido de quem ele adianta): disco.motivo_para_ficar.
    Não há modelo base nem pin que segure; a fila ainda recusa o que tem tarefa. As notas ficam guardadas."""
    from . import arena_prometeu
    if getattr(q, "_pulling", False) or getattr(q, "_baixando", None):
        return []
    reservados = disco.reservados()
    carregados = {m.get("name") for m in q.loaded_models()}
    acoes = []
    for m in q.installed_models():
        nome = m.get("name") or ""
        if any(k in nome.lower() for k in ("embed", "whisper")):
            continue       # não faz as provas de texto: outra régua
        if nome in carregados or nome.split(":latest")[0] in reservados:
            continue
        if disco.motivo_para_ficar(nome):
            continue
        from . import zeus_porta
        if not zeus_porta.pode("hestia", f"apagar modelo: {nome}"):
            continue
        ok, _why = q.delete_model(nome, forcar=True)
        if ok:
            acoes.append(panteao.registrar_acao(
                agente=AGENTE, tipo="modelo_sem_provas", alvo=nome, severidade="media",
                detalhe=f"{nome} não tem 100% nas {len(arena_prometeu.FUNCOES)} provas ({m.get('size_gb')} GB)",
                acao_tomada="Apagado do SSD; volta só para ser testado ou se uma app pedir",
                modelo=nome, status="autocura"))
    return acoes


def repor_prateleira(q) -> list[str]:
    """Baixa de novo, um por ronda, o aprovado que saiu do disco. A fila recusa o que não couber."""
    if getattr(q, "_pulling", False) or getattr(q, "_baixando", None):
        return []
    tem = {(m.get("name") or "").removesuffix(":latest") for m in q.installed_models()}
    if not tem:      # Ollama mudo não é disco vazio
        return []
    for nome in sorted(disco.prateleira() - tem):
        from . import zeus_porta
        if not zeus_porta.pode("hestia", f"baixar modelo aprovado: {nome}"):
            continue
        threading.Thread(target=q.pull, args=(nome,), daemon=True, name="hestia-repor").start()
        return [nome]
    return []


def _ja_registrada(tipo: str, delegacao: dict) -> bool:
    """A mesma delegação ainda aberta vira um registro por dia, não um a cada ronda."""
    return bool(delegacao.get("duplicada") and db.one(
        "SELECT 1 AS n FROM panteao_acoes WHERE agente=? AND tipo=? AND delegacao_id=? AND criado_em>?",
        (AGENTE, tipo, delegacao["delegacao_id"], time.time() - 86400)))


def rodar_ciclo(*, saude_override: dict | None = None, limpar_fn: Callable[[], float] | None = None) -> dict:
    """Patrulha SSD + PostgreSQL + Backups, aplica autocura segura e delega para ⚒️ Hefesto se necessário."""
    global _ULT_LIMPEZA_SSD_TS
    if not _lock.acquire(blocking=False):
        return {"ok": False, "motivo": "héstia já está em ronda"}
    inicio = time.time()
    try:
        panteao.marcar_passo(AGENTE, "varrendo", "ssd/postgres", "Verificando SSD, bancos PostgreSQL e backups...")
        saude = saude_override or coletar_saude()
        acoes: list[dict] = []

        # 0. Modelo sem todas as provas não fica no SSD
        if saude_override is None and limpar_fn is None:
            try:
                from . import ai_queue
                acoes += tirar_sem_provas(ai_queue.get_queue())
                repor_prateleira(ai_queue.get_queue())
            except Exception as e:
                log.warning("Héstia erro ao tirar modelo sem provas: %s", e)
            try:        # backup que já subiu não ocupa o SSD (só o mais novo fica aqui)
                from . import backup
                r = backup.soltar_antigos()
                if r["soltos"]:
                    acoes.append(panteao.registrar_acao(
                        agente=AGENTE, tipo="backup_so_na_nuvem", alvo="backup", severidade="baixa",
                        detalhe=f"{r['soltos']} arquivo(s) de backup já enviados ao Drive",
                        acao_tomada=f"Liberou {r['gb']:.2f} GB; os arquivos continuam no Drive", status="autocura"))
            except Exception as e:
                log.warning("Héstia erro ao soltar backups antigos: %s", e)

        # 1. Proteção preventiva do SSD (evita travar downloads de modelos como ocorreu ontem!)
        livre = float(saude.get("ssd_livre_gb") or 0)
        pg_mb = float(saude.get("pg_total_mb") or 0)
        limpar_agora = (saude_override is not None or limpar_fn is not None or livre < SSD_CRITICO_GB
                        or (time.time() - _ULT_LIMPEZA_SSD_TS) >= _LIMPEZA_SSD_COOLDOWN_S)
        if limpar_agora and (livre < SSD_ALERTA_GB or pg_mb > PG_ALERTA_MB):
            try:
                audit.purge_old()
                if db.usando_postgres():
                    db.execute("VACUUM ANALYZE ai_task_io")
                    db.execute("VACUUM ANALYZE audit_events")
            except Exception as e:
                log.warning("Héstia erro ao purgar retenção/VACUUM: %s", e)
        if livre < SSD_ALERTA_GB and limpar_agora:
            if saude_override is None and limpar_fn is None:
                _ULT_LIMPEZA_SSD_TS = time.time()
            panteao.marcar_passo(AGENTE, "limpando_ssd", "ssd", f"SSD em {livre:.1f} GB (< {SSD_ALERTA_GB:.0f} GB); acionando limpeza segura...")
            ganho_gb = 0.0
            try:
                if limpar_fn:
                    ganho_gb = float(limpar_fn())
                elif hasattr(disco, "garantir"):
                    from . import ai_queue
                    antes = disco.livre_gb()
                    disco.garantir(SSD_ALERTA_GB, ai_queue.get_queue(), pode_apagar_modelo=False, motivo="hestia")
                    ganho_gb = max(0.0, round(disco.livre_gb() - antes, 2))
            except Exception as e:
                log.warning("Héstia erro ao limpar disco: %s", e)

            livre_depois = round(livre + ganho_gb, 2) if saude_override else round(shutil.disk_usage("/").free / (1024**3), 2)
            if livre_depois >= SSD_CRITICO_GB:
                resolveu = ganho_gb >= GANHO_MIN_GB or livre_depois >= SSD_ALERTA_GB
                acoes.append(panteao.registrar_acao(
                    agente=AGENTE, tipo="limpeza_ssd", alvo="ssd", severidade="alta",
                    detalhe=f"SSD baixo ({livre:.1f} GB livres)",
                    acao_tomada=f"Limpeza preventiva liberou {ganho_gb:.2f} GB (agora {livre_depois:.1f} GB)",
                    status="autocura" if resolveu else "sem_efeito",
                ))
            else:
                d = atlas.criar_delegacao(
                    alvo="hestia:ssd",
                    titulo=f"SSD crítico ({livre_depois:.1f} GB livres mesmo após limpeza)",
                    acao_pedida="Investigar pastas/arquivos pesados no Mac, arquivar mídia no Drive e ajustar política de retenção.",
                    contexto=json.dumps(saude, ensure_ascii=False),
                    prioridade="critica",
                    arquivos_sugeridos="gateway/disco.py, gateway/hestia.py",
                    origem=AGENTE,
                )
                if not _ja_registrada("ssd_critico", d):
                    acoes.append(panteao.registrar_acao(
                        agente=AGENTE, tipo="ssd_critico", alvo="ssd", severidade="critica",
                        detalhe=f"SSD permaneceu em {livre_depois:.1f} GB (< {SSD_CRITICO_GB:.0f} GB)",
                        acao_tomada=f"Delegado para ⚒️ Hefesto ({d['delegacao_id']})",
                        delegacao_id=d["delegacao_id"], status="delegado",
                    ))

        # 2. Alerta de banco PostgreSQL inchado
        if float(saude.get("pg_total_mb") or 0) > PG_ALERTA_MB:
            d = atlas.criar_delegacao(
                alvo="hestia:postgres",
                titulo=f"PostgreSQL acima de {PG_ALERTA_MB:.0f} MB ({saude['pg_total_mb']:.0f} MB)",
                acao_pedida="Auditar tabelas grandes, políticas de retenção (audit_events/ai_task_io) e VACUUM.",
                contexto=json.dumps(saude.get("bancos", []), ensure_ascii=False),
                prioridade="alta",
                arquivos_sugeridos="gateway/db.py, gateway/dba.py",
                origem=AGENTE,
            )
            if not _ja_registrada("postgres_tamanho", d):
                acoes.append(panteao.registrar_acao(
                    agente=AGENTE, tipo="postgres_tamanho", alvo="postgres", severidade="alta",
                    detalhe=f"Total PG: {saude['pg_total_mb']:.0f} MB",
                    acao_tomada=f"Delegado para ⚒️ Hefesto ({d['delegacao_id']})",
                    delegacao_id=d["delegacao_id"], status="delegado",
                ))

        # 3. Backup recente falhou
        ub = saude.get("ultimo_backup")
        if ub and ub.get("status") not in (None, "ok"):
            d = atlas.criar_delegacao(
                alvo="hestia:backup",
                titulo="Backup diário dos bancos falhou",
                acao_pedida=f"Corrigir falha no backup automático para o Google Drive: {ub.get('error') or ub.get('status')}",
                contexto=json.dumps(ub, ensure_ascii=False),
                prioridade="alta",
                arquivos_sugeridos="gateway/backup.py",
                origem=AGENTE,
            )
            if not _ja_registrada("backup_falho", d):
                acoes.append(panteao.registrar_acao(
                    agente=AGENTE, tipo="backup_falho", alvo="backup", severidade="alta",
                    detalhe=str(ub.get("error") or ub.get("status")),
                    acao_tomada=f"Delegado para ⚒️ Hefesto ({d['delegacao_id']})",
                    delegacao_id=d["delegacao_id"], status="delegado",
                ))

        fim = time.time()
        resumo = f"SSD {saude['ssd_livre_gb']:.1f} GB livres · PG {saude['pg_total_mb']:.0f} MB · {len(acoes)} ação(ões)"
        panteao.marcar_passo(AGENTE, "vigiando", "", resumo)
        return {"ok": True, "saude": saude, "acoes": acoes, "duracao_s": round(fim - inicio, 1)}
    finally:
        _lock.release()


def diagnosticar_com_ia(*, pedir: Callable[..., dict] | None = None) -> dict:
    """Usa LLM local pela fila de IA (P3) para análise de SSD/PostgreSQL/Backups e delega a ⚒️ Hefesto se preciso."""
    panteao.marcar_passo(AGENTE, "fila_ia", "ssd/postgres", "Consultando LLM local (P3) para análise de disco e bancos...")
    saude = coletar_saude()
    prompt = (
        "Você é Héstia, guardiã do SSD, PostgreSQL e backups de um Mac Mini de 16 GB.\n"
        "Seu parceiro N2 é Hefesto (engenheiro que executa mudanças estruturais 1x/dia).\n"
        "Responda SOMENTE em JSON válido (pt-BR):\n"
        '{"diagnostico":"...", "acoes_imediatas":["..."], "delegar_n2":false, "tarefa_n2_titulo":"", "tarefa_n2_acao":""}\n\n'
        f"SAÚDE ATUAL:\n{json.dumps(saude, ensure_ascii=False)}\n"
    )
    fn = pedir or (lambda p, t: panteao.pedir_llm(AGENTE, p, t))
    resp = fn(prompt, "análise de SSD e PostgreSQL")
    if not resp.get("ok"):
        panteao.marcar_passo(AGENTE, "vigiando", "", f"Falha na fila IA: {resp.get('error', '?')}")
        return {"ok": False, "error": resp.get("error")}
    dados = atlas._extrair_json(resp.get("response", ""))
    if not isinstance(dados, dict):
        dados = {"diagnostico": str(resp.get("response", ""))[:400], "acoes_imediatas": []}
    diag = {"quando": time.time(), "modelo": resp.get("model"), "task_id": resp.get("task_id"),
            "diagnostico": str(dados.get("diagnostico") or "")[:400],
            "acoes_imediatas": [str(x)[:200] for x in (dados.get("acoes_imediatas") or [])[:5]]}
    db.kv_set(f"{AGENTE}_diagnostico", diag)
    did = None
    if dados.get("delegar_n2") and dados.get("tarefa_n2_titulo"):
        d = atlas.criar_delegacao(
            alvo="hestia:storage", titulo=str(dados["tarefa_n2_titulo"]),
            acao_pedida=str(dados.get("tarefa_n2_acao") or diag["diagnostico"]),
            contexto=diag["diagnostico"], prioridade="media", origem=AGENTE,
        )
        did = d["delegacao_id"]
    panteao.registrar_acao(
        agente=AGENTE, tipo="diagnostico_ia", alvo="storage", severidade="baixa",
        detalhe=diag["diagnostico"][:300], acao_tomada="Diagnóstico gerado via LLM local",
        modelo=resp.get("model"), task_id=resp.get("task_id"), delegacao_id=did,
        status="delegado" if did else "tratado",
    )
    panteao.marcar_passo(AGENTE, "vigiando", "", "Diagnóstico IA concluído")
    return {"ok": True, **diag}


def slos_agente(saude: dict | None = None) -> dict:
    """4 métricas (SLOs) sob responsabilidade de Héstia (SSD, PostgreSQL e Backup)."""
    s = saude or coletar_saude()
    livre = float(s.get("ssd_livre_gb") or 0)
    uso = float(s.get("ssd_uso_pct") or 0)
    pg_mb = float(s.get("pg_total_mb") or 0)
    ult = s.get("ultimo_backup") or {}
    idade_bkp_h = round((time.time() - float(ult["ts"])) / 3600, 1) if ult.get("ts") else None
    bkp_ok = idade_bkp_h is not None and idade_bkp_h <= 36.0 and ult.get("status") == "ok"
    slos = [
        panteao.slo("ssd_livre_gb", "SSD Livre", livre, " GB", ">= 20 GB",
                    livre >= SSD_ALERTA_GB, critica=(livre < SSD_CRITICO_GB),
                    detalhe=f"uso {uso}%"),
        panteao.slo("ssd_uso_pct", "Uso do SSD", uso, "%", "<= 85%",
                    uso <= 85.0, critica=(uso > 92.0), detalhe=f"{livre:.1f} GB livres"),
        panteao.slo("pg_total_mb", "Tamanho PostgreSQL", pg_mb, " MB", f"<= {PG_ALERTA_MB:.0f} MB",
                    pg_mb <= PG_ALERTA_MB, critica=(pg_mb > PG_ALERTA_MB * 1.5),
                    detalhe=f"{len(s.get('bancos') or [])} bancos"),
        panteao.slo("backup_idade_h", "Backup no Drive", idade_bkp_h if idade_bkp_h is not None else 0.0, "h", "<= 36h",
                    bkp_ok, critica=(idade_bkp_h is not None and idade_bkp_h > 72.0),
                    detalhe=f"status={ult.get('status', 'sem registro')}"),
    ]
    return panteao.avaliar_slos(slos)


def estado_completo() -> dict:
    s = coletar_saude()
    av = slos_agente(s)
    return panteao.estado_agente_generico(AGENTE, _worker, extra={"saude": s, "slos": av["slos"], "nota_slos_pct": av["nota_slos_pct"]})


def garantir_espaco_para_arma(
    modelo: str,
    tamanho_gb: float,
    *,
    margem_gb: float = 6.0,
    livre_override: float | None = None,
    limpar_fn: Callable[[float], float] | None = None,
    volume_override: dict | None = None,
) -> dict:
    """Chamado pelo 🐺 Cérbero antes de baixar uma arma: 🏺 Héstia confere o volume REAL dos modelos (SSD ou pen-drive externo).
    Toda decisão, liberou ou recusou, vai para a auditoria: quando precisa limpar, quem grava é `registrar_acao`."""
    r = _decidir_espaco(modelo, tamanho_gb, margem_gb=margem_gb, livre_override=livre_override,
                        limpar_fn=limpar_fn, volume_override=volume_override)
    if not r.get("limpou"):
        audit.record("hestia", "espaco_para_arma", target=modelo[:100], status="ok" if r.get("ok") else "denied",
                     error=None if r.get("ok") else str(r.get("detalhe") or "")[:300])
    return r


def _decidir_espaco(modelo: str, tamanho_gb: float, *, margem_gb: float, livre_override: float | None,
                    limpar_fn: Callable[[float], float] | None, volume_override: dict | None) -> dict:
    from . import ai_queue

    # Quando os modelos moram em volume externo (ex.: /Volumes/Opa), valida o espaço NO volume externo!
    vol = volume_override if volume_override is not None else (None if livre_override is not None else espaco_modelos_ollama())
    if vol and vol.get("externo"):
        if not vol.get("montado", True):
            det = f"🏺 Héstia: volume externo dos modelos ({vol.get('caminho')}) não está montado — conecte o pen-drive antes de baixar {modelo}"
            return {
                "ok": False, "limpou": False, "externo": True, "caminho": vol.get("caminho"),
                "precisa_gb": round(float(tamanho_gb or 3.0) + 2.0, 1),
                "livre_antes_gb": 0.0, "livre_depois_gb": 0.0, "detalhe": det,
            }
        precisa_ext = round(max(2.0, float(tamanho_gb or 3.0) + 2.0), 1)
        livre_ext = float(vol.get("livre_gb") or 0.0)
        ok_ext = livre_ext >= precisa_ext
        det = (
            f"🏺 Héstia liberou o volume externo ({vol['caminho']}): {livre_ext:.1f} GB livres (>= {precisa_ext:.1f} GB para {modelo})"
            if ok_ext
            else f"🏺 Héstia: volume externo ({vol['caminho']}) com {livre_ext:.1f} GB livres (< {precisa_ext:.1f} GB para {modelo})"
        )
        return {
            "ok": ok_ext, "limpou": False, "externo": True, "caminho": vol["caminho"],
            "precisa_gb": precisa_ext, "livre_antes_gb": livre_ext, "livre_depois_gb": livre_ext,
            "detalhe": det,
        }

    min_pull = float(getattr(ai_queue, "MIN_FREE_DISK_GB", 15.0))
    precisa = round(max(min_pull, float(tamanho_gb or 3.0) + float(margem_gb)), 1)
    livre_antes = float(livre_override) if livre_override is not None else round(disco.livre_gb(), 2)
    if livre_antes >= precisa:
        return {
            "ok": True, "limpou": False, "precisa_gb": precisa,
            "livre_antes_gb": livre_antes, "livre_depois_gb": livre_antes,
            "detalhe": f"🏺 Héstia liberou o SSD: {livre_antes:.1f} GB livres (>= {precisa:.1f} GB exigidos para {modelo})",
        }

    panteao.marcar_passo(AGENTE, "limpando_ssd", modelo, f"Cérbero pediu {precisa:.1f} GB para {modelo} (livre: {livre_antes:.1f} GB)...")
    ganho = 0.0
    try:
        if limpar_fn is not None:
            ganho = float(limpar_fn(precisa))
        else:
            from . import ai_queue
            disco.garantir(precisa, ai_queue.get_queue(), pode_apagar_modelo=False, motivo=f"hestia_arma:{modelo}")
            ganho = max(0.0, round(disco.livre_gb() - livre_antes, 2))
    except Exception as e:
        log.warning("Héstia erro ao liberar espaço para %s: %s", modelo, e)

    livre_depois = round(livre_antes + ganho, 2) if livre_override is not None else round(disco.livre_gb(), 2)
    ok = livre_depois >= precisa
    panteao.registrar_acao(
        agente=AGENTE,
        tipo="espaco_para_arma",
        alvo=modelo[:100],
        severidade="media" if ok else "alta",
        detalhe=f"Pedido do Cérbero: precisa {precisa:.1f} GB (tinha {livre_antes:.1f} GB, ganhou {ganho:.2f} GB → {livre_depois:.1f} GB)",
        acao_tomada=(f"🏺 Héstia garantiu {livre_depois:.1f} GB livres para instalar {modelo}" if ok else f"🏺 Héstia limpou {ganho:.2f} GB, mas ainda faltam {precisa - livre_depois:.1f} GB para {modelo}"),
        modelo=modelo,
        # Bloquear pull quando SSD está cheio é proteção do disco funcionando, não erro interno da Héstia.
        status="autocura" if ok else "tratado",
    )
    panteao.marcar_passo(AGENTE, "vigiando", "", f"SSD {livre_depois:.1f} GB após pedido de {modelo}")
    return {
        "ok": ok, "limpou": True, "precisa_gb": precisa,
        "livre_antes_gb": livre_antes, "livre_depois_gb": livre_depois, "ganho_gb": ganho,
        "detalhe": (f"🏺 Héstia liberou {ganho:.1f} GB → {livre_depois:.1f} GB livres (ok para {modelo})" if ok else f"🏺 Héstia: SSD em {livre_depois:.1f} GB (< {precisa:.1f} GB exigidos para {modelo})"),
    }


def start_worker(intervalo: int = INTERVALO_PADRAO) -> threading.Thread | None:
    global _worker
    if not panteao.ativo():
        return None
    if _worker is not None and _worker.is_alive():
        return _worker

    def _laco():
        time.sleep(35)
        while True:
            try:
                if not panteao.pausado(AGENTE):
                    rodar_ciclo()
            except Exception as e:
                log.warning("Héstia erro na ronda: %s", e, exc_info=True)
            time.sleep(max(120, int(intervalo)))

    _worker = threading.Thread(target=_laco, name="hestia-agente", daemon=True)
    _worker.start()
    return _worker
