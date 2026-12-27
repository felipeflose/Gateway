"""Rotas FastAPI unificadas do Panteão (12 Guardiões N1 + 12 Parceiros N2) + Arquitetura + Bancos + N2 Offline."""
from __future__ import annotations

import re
import threading

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse, Response

from . import ai_queue, arena_prometeu, argos, arquimedes, atlas, audit, auth, caronte, catalog, cerbero, dba, demeter, egide, garimpo, hermes, hestia, jano_guardiao, maturidade_agentes, mnemosine, nemesis, odisseu, omega, panteao, playbooks, prometeu, socrates, tempo_real

router = APIRouter()

_MODULOS = {
    "cerbero": cerbero,
    "odisseu": odisseu,
    "atlas": atlas,
    "hestia": hestia,
    "egide": egide,
    "hermes": hermes,
    "prometeu": prometeu,
    "argos": argos,
    "mnemosine": mnemosine,
    "nemesis": nemesis,
    "arquimedes": arquimedes,
    "demeter": demeter,
    "socrates": socrates,
    "jano": jano_guardiao,
    "caronte": caronte,
}


def _mod(agente: str):
    m = _MODULOS.get(agente)
    if not m:
        raise HTTPException(404, f"agente '{agente}' não existe no Panteão")
    return m


@router.get("/v1/tempo-real")
def tempo_real_publico(
    limit: int = Query(default=40, ge=10, le=100),
    janela_min: int = Query(default=60, ge=60, le=1440),
):
    return tempo_real.snapshot_tempo_real(limit_timeline=limit, janela_min=janela_min)


@router.get("/v1/admin/tempo-real")
def tempo_real_admin(
    limit: int = Query(default=40, ge=10, le=100),
    janela_min: int = Query(default=60, ge=60, le=1440),
    _: str = Depends(auth.require_admin),
):
    return tempo_real.snapshot_tempo_real(limit_timeline=limit, janela_min=janela_min)


@router.get("/ao-vivo")
def pagina_ao_vivo_redirect():
    return RedirectResponse(url="/#aovivo")


@router.get("/v1/panteao")
def panteao_publico():
    return panteao.estado_completo_panteao()


@router.get("/v1/admin/panteao")
def panteao_admin(_: str = Depends(auth.require_admin)):
    return panteao.estado_completo_panteao()


@router.get("/v1/arquitetura")
def arquitetura_publico():
    return arquimedes.mapa_arquitetura()


@router.get("/v1/admin/arquitetura")
def arquitetura_admin(_: str = Depends(auth.require_admin)):
    return arquimedes.mapa_arquitetura()


@router.get("/v1/panteao/n2-status")
def n2_status_publico():
    return arquimedes.status_n2_offline()


@router.post("/v1/admin/panteao/chamar-n2")
def chamar_n2_admin(forcar: bool = Query(default=False), _: str = Depends(auth.require_admin)):
    return arquimedes.chamar_n2_agora(forcar=forcar)


@router.get("/v1/bancos/resumo")
def bancos_resumo_publico():
    return demeter.coletar_saude()


@router.get("/v1/admin/bancos/resumo")
def bancos_resumo_admin(_: str = Depends(auth.require_admin)):
    return demeter.coletar_saude()


@router.post("/v1/admin/bancos/auditar-todos")
def bancos_auditar_todos(sync: bool = Query(default=False), _: str = Depends(auth.require_admin)):
    if sync:
        return dba.rodar()
    threading.Thread(target=dba.rodar, name="dba-auditar-todos", daemon=True).start()
    return {"ok": True, "status": "iniciado"}


@router.get("/v1/admin/bancos/{banco}/diagrama.svg")
def bancos_diagrama_svg(banco: str, _: str = Depends(auth.require_admin)):
    if not re.fullmatch(r"[a-zA-Z0-9_]+", banco):
        raise HTTPException(400, "nome de banco inválido")
    arq = (dba.DIAGRAMAS / f"{banco}.svg").resolve()
    raiz = dba.DIAGRAMAS.resolve()
    if not str(arq).startswith(str(raiz) + "/") or not arq.is_file():
        raise HTTPException(404, f"diagrama SVG ainda não gerado para '{banco}'")
    return Response(content=arq.read_text(encoding="utf-8"), media_type="image/svg+xml")


# ======================= Prometeu: Armas por Agente & Manuais .md =======================

@router.get("/v1/prometeu/matriz")
def prometeu_matriz_publico():
    return prometeu.matriz_armas_agentes()


@router.get("/v1/admin/prometeu/matriz")
def prometeu_matriz_admin(_: str = Depends(auth.require_admin)):
    return prometeu.matriz_armas_agentes()


@router.get("/v1/admin/prometeu/playbooks")
def prometeu_listar_playbooks(_: str = Depends(auth.require_admin)):
    return {"playbooks": playbooks.listar_playbooks()}


@router.get("/v1/admin/prometeu/playbooks/{agente}")
def prometeu_ler_playbook(agente: str, _: str = Depends(auth.require_admin)):
    try:
        return playbooks.ler_playbook(agente)
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.put("/v1/admin/prometeu/playbooks/{agente}")
def prometeu_salvar_playbook(agente: str, body: dict = Body(...), _: str = Depends(auth.require_admin)):
    try:
        return playbooks.salvar_playbook(agente, str(body.get("conteudo") or ""), autor="operador")
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.post("/v1/admin/prometeu/playbooks/{agente}/refinar")
def prometeu_refinar_playbook(agente: str, sync: bool = Query(default=False), _: str = Depends(auth.require_admin)):
    if agente not in prometeu.PERFIS_ARMAS_AGENTE:
        raise HTTPException(404, f"agente '{agente}' não existe na matriz do Prometeu")
    if sync:
        return prometeu.refinar_playbook_com_ia(agente)
    threading.Thread(target=prometeu.refinar_playbook_com_ia, args=(agente,), name=f"prometeu-md-{agente}", daemon=True).start()
    return {"ok": True, "agente": agente, "status": "refinando_md"}


@router.post("/v1/admin/prometeu/armas/{agente}")
def prometeu_definir_arma(agente: str, body: dict = Body(...), _: str = Depends(auth.require_admin)):
    try:
        return prometeu.definir_arma_agente(agente, body.get("modelo"))
    except ValueError as e:
        raise HTTPException(400, str(e))


# ======================= Prometeu: Arena de 5 Funções & Garimpo do Ollama =======================

@router.get("/v1/prometeu/arena")
def prometeu_arena_publico():
    return arena_prometeu.resumo_arena()


@router.get("/v1/admin/prometeu/arena")
def prometeu_arena_admin(_: str = Depends(auth.require_admin)):
    return arena_prometeu.resumo_arena()


@router.post("/v1/admin/prometeu/arena/avaliar")
def prometeu_arena_avaliar(
    model: str | None = Query(default=None),
    sync: bool = Query(default=False),
    _: str = Depends(auth.require_admin),
):
    if model and sync:
        return arena_prometeu.avaliar_modelo(model)
    return arena_prometeu.avaliar_instalados_bg(modelos=[model] if model else None)


@router.post("/v1/admin/prometeu/arena/garimpo/ligar")
def prometeu_garimpo_ligar(_: str = Depends(auth.require_admin)):
    iniciou = garimpo.ligar()
    return {"ok": True, "ligado": True, "iniciou": iniciou}


@router.post("/v1/admin/prometeu/arena/garimpo/desligar")
def prometeu_garimpo_desligar(_: str = Depends(auth.require_admin)):
    garimpo.desligar()
    return {"ok": True, "ligado": False}


@router.post("/v1/admin/prometeu/arena/garimpo/descobrir")
def prometeu_garimpo_descobrir(_: str = Depends(auth.require_admin)):
    threading.Thread(target=garimpo.descobrir, name="prometeu-garimpo-descobrir", daemon=True).start()
    return {"ok": True, "status": "descobrindo"}


@router.post("/v1/admin/prometeu/arena/instalar-campeao")
def prometeu_instalar_campeao(body: dict = Body(...), _: str = Depends(auth.require_admin)):
    modelo = str(body.get("model") or "").strip()
    if not modelo or not re.fullmatch(r"[a-zA-Z0-9._:/-]{2,80}", modelo):
        raise HTTPException(400, "nome de modelo inválido")
    # Cadeia amarrada: Prometeu → Cérbero → Héstia (SSD) → Cérbero (RAM) → Fila de IA!
    return cerbero.preparar_e_instalar_arma(modelo, solicitante="prometeu_painel", sincrono=False)


@router.get("/v1/admin/prometeu/nvidia")
def prometeu_forja_nvidia(_: str = Depends(auth.require_admin)):
    """🔥 Forja da NVIDIA: as provas do Prometeu e a ordem das armas de cada necessidade (só Hércules e Asclépio)."""
    from . import forja_nvidia
    return forja_nvidia.painel()


@router.post("/v1/admin/prometeu/nvidia/provar")
def prometeu_forja_nvidia_provar(_: str = Depends(auth.require_admin)):
    from . import forja_nvidia
    threading.Thread(target=forja_nvidia.provar_todos, name="prometeu-forja-agora", daemon=True).start()
    return {"ok": True, "status": "provando"}


@router.get("/v1/prometeu/arma-para-tarefa")
def prometeu_arma_para_tarefa(funcao: str | None = None, categoria: str | None = None):
    return prometeu.escolher_arma_para_tarefa(funcao=funcao, categoria=categoria)


@router.post("/v1/admin/cerbero/instalar-arma")
def cerbero_instalar_arma(body: dict = Body(...), _: str = Depends(auth.require_admin)):
    modelo = str(body.get("model") or "").strip()
    if not modelo or not re.fullmatch(r"[a-zA-Z0-9._:/-]{2,80}", modelo):
        raise HTTPException(400, "nome de modelo inválido")
    solicitante = str(body.get("solicitante") or "operador")[:40]
    return cerbero.preparar_e_instalar_arma(modelo, solicitante=solicitante, sincrono=False)


# ======================= Sócrates: Interrogatório Incansável de KPIs =======================

@router.get("/v1/socrates/interrogatorios")
def socrates_interrogatorios_publico(limit: int = Query(default=30, ge=1, le=100)):
    return {"interrogatorios": socrates.listar_interrogatorios(limit=limit), "ciclos": socrates.db.kv_get("socrates_ciclos") or 0}


@router.post("/v1/admin/socrates/interrogar")
def socrates_interrogar_agora(
    sync: bool = Query(default=False),
    usar_llm: bool = Query(default=True),
    _: str = Depends(auth.require_admin),
):
    if sync:
        return socrates.rodar_ciclo(usar_llm=usar_llm)
    threading.Thread(target=socrates.rodar_ciclo, kwargs={"usar_llm": usar_llm}, name="socrates-interrogar", daemon=True).start()
    return {"ok": True, "status": "interrogando"}


@router.get("/v1/panteao/maturidade")
def panteao_maturidade_publica(
    forcar: bool = Query(default=False),
    incluir_metricas: bool = Query(default=False),
):
    return maturidade_agentes.ranking_agentes(forcar=forcar, incluir_metricas=incluir_metricas)


@router.get("/v1/admin/panteao/maturidade")
def panteao_maturidade_admin(
    forcar: bool = Query(default=False),
    incluir_metricas: bool = Query(default=False),
    _: str = Depends(auth.require_admin),
):
    return maturidade_agentes.ranking_agentes(forcar=forcar, incluir_metricas=incluir_metricas)


@router.post("/v1/admin/panteao/maturidade/recalcular")
def panteao_maturidade_recalcular(_: str = Depends(auth.require_admin)):
    return maturidade_agentes.recalcular_todos_agentes()


@router.get("/v1/panteao/{agente}/maturidade")
def agente_maturidade_publica(agente: str, forcar: bool = Query(default=False)):
    try:
        return maturidade_agentes.obter_maturidade_agente_completa(agente, forcar=forcar)
    except KeyError:
        raise HTTPException(404, f"agente '{agente}' não existe no Gateway")


@router.get("/v1/admin/panteao/{agente}/maturidade")
def agente_maturidade_admin(
    agente: str,
    forcar: bool = Query(default=False),
    _: str = Depends(auth.require_admin),
):
    try:
        return maturidade_agentes.obter_maturidade_agente_completa(agente, forcar=forcar)
    except KeyError:
        raise HTTPException(404, f"agente '{agente}' não existe no Gateway")


@router.get("/v1/panteao/{agente}")
def agente_publico(agente: str):
    return _mod(agente).estado_completo()


@router.get("/v1/admin/panteao/{agente}")
def agente_admin(agente: str, _: str = Depends(auth.require_admin)):
    return _mod(agente).estado_completo()


@router.post("/v1/admin/panteao/{agente}/rodar")
def agente_rodar(
    agente: str,
    sync: bool = Query(default=False),
    _: str = Depends(auth.require_admin),
):
    m = _mod(agente)
    if sync:
        return m.rodar_ciclo()
    threading.Thread(target=m.rodar_ciclo, name=f"{agente}-rodar-manual", daemon=True).start()
    return {"ok": True, "agente": agente, "status": "iniciado"}


@router.post("/v1/admin/panteao/{agente}/diagnosticar")
def agente_diagnosticar(
    agente: str,
    sync: bool = Query(default=False),
    _: str = Depends(auth.require_admin),
):
    m = _mod(agente)
    fn = getattr(m, "diagnosticar_com_ia", None) or getattr(m, "analisar_melhorias", None)
    if not fn:
        raise HTTPException(400, f"{agente} não possui diagnóstico IA dedicado")
    if sync:
        return fn()
    threading.Thread(target=fn, name=f"{agente}-diag-ia", daemon=True).start()
    return {"ok": True, "agente": agente, "status": "iniciado"}


@router.post("/v1/admin/panteao/{agente}/pausar")
def agente_pausar(agente: str, _: str = Depends(auth.require_admin)):
    _mod(agente)
    if agente in ("atlas", "cerbero", "odisseu"):
        return _MODULOS[agente].set_pausado(True)
    return panteao.set_pausado(agente, True)


@router.post("/v1/admin/panteao/{agente}/retomar")
def agente_retomar(agente: str, _: str = Depends(auth.require_admin)):
    _mod(agente)
    if agente in ("atlas", "cerbero", "odisseu"):
        return _MODULOS[agente].set_pausado(False)
    return panteao.set_pausado(agente, False)


# ======================= Ω Ômega: Maturidade Superior (0-100%) & Grafo =======================

@router.get("/omega")
def omega_redirect():
    return RedirectResponse(url="/#omega", status_code=307)


@router.get("/v1/omega")
def omega_publico(
    forcar: bool = Query(default=False),
    incluir_metricas: bool = Query(default=False),
):
    res = omega.calcular_omega(forcar=forcar, persistir=False, incluir_detalhe_metricas=incluir_metricas)
    return {**res, "historico": omega.historico_omega(30)}


@router.get("/v1/admin/omega")
def omega_admin(
    forcar: bool = Query(default=False),
    incluir_metricas: bool = Query(default=False),
    _: str = Depends(auth.require_admin),
):
    res = omega.calcular_omega(forcar=forcar, persistir=False, incluir_detalhe_metricas=incluir_metricas)
    return {**res, "historico": omega.historico_omega(40)}


@router.get("/v1/admin/omega/ceu")
def omega_ceu_dados(_: str = Depends(auth.require_admin)):
    from . import db, omega_ceu
    dados, vistas = omega_ceu.montar(
        omega.calcular_omega(persistir=False, incluir_detalhe_metricas=True),
        db.kv_get("omega_ceu_vistas") or {},
    )
    db.kv_set("omega_ceu_vistas", vistas)
    return dados


@router.post("/v1/admin/omega/recalcular")
def omega_recalcular(_: str = Depends(auth.require_admin)):
    res = omega.calcular_omega(forcar=True, persistir=True)
    return {**res, "historico": omega.historico_omega(40)}


@router.get("/v1/omega/grafo")
def omega_grafo_publico(forcar: bool = Query(default=False)):
    res = omega.calcular_omega(forcar=forcar, persistir=False)
    return {
        "omega_pct": res["omega_pct"],
        "nivel": res["nivel"],
        "total_entidades": res["total_entidades"],
        "total_metricas": res["total_metricas"],
        "metricas_ok": res["metricas_ok"],
        "todas_com_minimo_100": res["todas_com_minimo_100"],
        "soma_pesos_pct": res["soma_pesos_pct"],
        "pilares": res["pilares"],
        "alavancas_omega": res["alavancas_omega"],
        "auditoria_conformidade": res["auditoria_conformidade"],
        "grafo": res["grafo"],
        "calculado_em": res["calculado_em"],
    }


def _servir_grafo_metricas(entidade_id: str, pilar: str, filtro: str, dimensao: str, limite: int, forcar: bool):
    try:
        return omega.grafo_metricas(
            entidade_id=entidade_id or None,
            pilar_id=pilar or None,
            filtro=filtro,
            dimensao=dimensao or None,
            limite=limite,
            forcar=forcar,
        )
    except KeyError:
        raise HTTPException(404, f"entidade '{entidade_id}' não encontrada em Ω Ômega")


@router.get("/v1/omega/grafo-metricas")
def omega_grafo_metricas_publico(
    entidade_id: str = Query(default=""),
    pilar: str = Query(default=""),
    filtro: str = Query(default="todas"),
    dimensao: str = Query(default=""),
    limite: int = Query(default=120, ge=10, le=700),
    forcar: bool = Query(default=False),
):
    return _servir_grafo_metricas(entidade_id, pilar, filtro, dimensao, limite, forcar)


@router.get("/v1/admin/omega/grafo-metricas")
def omega_grafo_metricas_admin(
    entidade_id: str = Query(default=""),
    pilar: str = Query(default=""),
    filtro: str = Query(default="todas"),
    dimensao: str = Query(default=""),
    limite: int = Query(default=120, ge=10, le=700),
    forcar: bool = Query(default=False),
    _: str = Depends(auth.require_admin),
):
    return _servir_grafo_metricas(entidade_id, pilar, filtro, dimensao, limite, forcar)


@router.get("/v1/omega/agente/{entidade_id}")
def omega_entidade_publica(entidade_id: str, forcar: bool = Query(default=False)):
    try:
        return omega.detalhe_entidade_omega(entidade_id, forcar=forcar)
    except KeyError:
        raise HTTPException(404, f"entidade '{entidade_id}' não encontrada em Ω Ômega")


@router.get("/v1/admin/omega/agente/{entidade_id}")
def omega_entidade_admin(
    entidade_id: str,
    forcar: bool = Query(default=False),
    _: str = Depends(auth.require_admin),
):
    try:
        return omega.detalhe_entidade_omega(entidade_id, forcar=forcar)
    except KeyError:
        raise HTTPException(404, f"entidade '{entidade_id}' não encontrada em Ω Ômega")


@router.get("/v1/omega/conformidade")
def omega_conformidade_publica(forcar: bool = Query(default=False)):
    res = omega.calcular_omega(forcar=forcar, persistir=False)
    return {
        "omega_pct": res["omega_pct"],
        "total_entidades": res["total_entidades"],
        "total_metricas": res["total_metricas"],
        "todas_com_minimo_100": res["todas_com_minimo_100"],
        "minimo_exigido_por_agente": res["minimo_exigido_por_agente"],
        "soma_pesos_pct": res["soma_pesos_pct"],
        **res["auditoria_conformidade"],
    }


@router.post("/v1/admin/omega/agentes")
def omega_registrar_agente_admin(body: dict = Body(...), _: str = Depends(auth.require_admin)):
    eid = str(body.get("id") or body.get("entidade_id") or "").strip()
    if not eid or not re.fullmatch(r"[a-zA-Z0-9_-]{2,40}", eid):
        raise HTTPException(400, "id de agente inválido (use 2-40 letras/números/_/-)")
    entry = omega.registrar_agente(
        eid,
        nome=body.get("nome"),
        icone=str(body.get("icone") or "🤖"),
        pilar=str(body.get("pilar") or "escalonamento_superior"),
        criticidade=float(body.get("criticidade") or 4.0),
        prefixo=body.get("prefixo"),
        tab=str(body.get("tab") or "omega"),
        dependencias=body.get("dependencias") if isinstance(body.get("dependencias"), list) else None,
        persistir_banco=True,
    )
    snap = omega.calcular_omega(forcar=True, persistir=True)
    alvo = next((r for r in snap["ranking"] if r["id"] == entry["id"]), None)
    return {
        "ok": True,
        "registrado": entry,
        "entidade": alvo,
        "omega_pct": snap["omega_pct"],
        "total_entidades": snap["total_entidades"],
        "total_metricas": snap["total_metricas"],
        "todas_com_minimo_100": snap["todas_com_minimo_100"],
    }


# ======================= Nêmesis (Auditoria de Métricas) & Mnemosine (Catálogo Real) =======================

@router.get("/v1/nemesis/auditoria-metricas")
def nemesis_auditoria_metricas_publico(forcar: bool = Query(default=False)):
    if not forcar:
        salva = nemesis.obter_auditoria_metricas_salva()
        if salva is not None:
            return salva
    return nemesis.auditar_metricas(persistir=True)


@router.get("/v1/admin/nemesis/auditoria-metricas")
def nemesis_auditoria_metricas_admin(
    forcar: bool = Query(default=False),
    _: str = Depends(auth.require_admin),
):
    if not forcar:
        salva = nemesis.obter_auditoria_metricas_salva()
        if salva is not None:
            return salva
    return nemesis.auditar_metricas(persistir=True)


@router.post("/v1/admin/nemesis/auditar-metricas")
def nemesis_auditar_metricas_post(
    recalcular_omega: bool = Query(default=False),
    _: str = Depends(auth.require_admin),
):
    snap = None
    if recalcular_omega:
        omega.limpar_cache()
        snap = omega.calcular_omega(forcar=True, persistir=True, incluir_detalhe_metricas=True)
    res = nemesis.auditar_metricas(omega_snap=snap, persistir=True)
    fv = int(res.get("falsos_verdes") or 0)
    # Achado da auditoria vai para nemesis_auditoria_metricas/Sócrates; não é falha da execução da Nêmesis.
    audit.record(
        "nemesis", "auditar_metricas", target="omega_maturidade", direction="admin",
        status="ok" if fv == 0 else "warn",
        error=(f"{fv} falso(s) verde(s)" if fv > 0 else None),
    )
    return {"ok": True, **res}


@router.get("/v1/mnemosine/auditoria-catalogo")
def mnemosine_auditoria_catalogo(forcar: bool = Query(default=False)):
    if forcar:
        mnemosine._om_cache.update(ts=0.0, val=None)
        catalog.limpar_cache_auditoria()
    return mnemosine.coletar_saude(max_age_s=0.0 if forcar else 60.0)


@router.post("/v1/admin/mnemosine/sincronizar-tudo")
def mnemosine_sincronizar_tudo(
    incluir_omega: bool = Query(default=True),
    _: str = Depends(auth.require_admin),
):
    mnemosine._om_cache.update(ts=0.0, val=None)
    res = catalog.sincronizar_tudo_ecossistema(incluir_omega=incluir_omega)
    aud = res.get("auditoria") or {}
    audit.record(
        "catalog", "sincronizar_tudo", target="openmetadata", direction="admin",
        status="ok" if res.get("ok") else "error",
        error=None if res.get("ok") else str(res.get("error") or "sync_incompleto")[:200],
    )
    return {
        "ok": bool(res.get("ok")),
        "cobertura_total_pct": aud.get("cobertura_total_pct"),
        "tabelas_no_om": aud.get("tabelas_no_om"),
        "tabelas_pg_total": aud.get("tabelas_pg_total"),
        "tudo_no_catalogo": aud.get("tudo_no_catalogo"),
        **res,
    }
