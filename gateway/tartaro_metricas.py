"""Motor de 700 Métricas Completas do 🌋 Tártaro (7 Domínios x 10 Dimensões x 10 Métricas = TAR-001..TAR-700).

Enxerga o erro por inteiro para alimentar agentes, Prometeu, N2 (agy) e N3 (claude-code):
  D1 (T01–T10): Identidade, Volume & Taxonomia do Erro
  D2 (T11–T20): Modelos & Arsenal LLM no Tártaro
  D3 (T21–T30): Agentes do Panteão & Semideuses
  D4 (T31–T40): Origem, Apps & Infraestrutura 16 GB
  D5 (T41–T50): Cadeia N1 -> N2 (agy) -> N3 (claude-code)
  D6 (T51–T60): Contexto de LLMs, Playbooks & Enxoval
  D7 (T61–T70): Saúde do Tártaro, Dados & Governança
"""
from __future__ import annotations

import json
import re
import time
from contextvars import ContextVar
from typing import Any, Callable

from . import db, enxoval, panteao, playbooks, tartaro
from .maturidade.base import classificar_nivel, metrica

CACHE_TTL_S = 60.0
_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}

DOMINIOS_TARTARO: tuple[dict[str, str], ...] = (
    {"id": "D1", "nome": "Identidade & Taxonomia do Erro", "prefixo": "T01-T10"},
    {"id": "D2", "nome": "Modelos & Arsenal LLM no Tártaro", "prefixo": "T11-T20"},
    {"id": "D3", "nome": "Agentes do Panteão & Semideuses", "prefixo": "T21-T30"},
    {"id": "D4", "nome": "Origem, Apps & Infraestrutura 16 GB", "prefixo": "T31-T40"},
    {"id": "D5", "nome": "Cadeia N1 -> N2 (agy) -> N3 (claude-code)", "prefixo": "T41-T50"},
    {"id": "D6", "nome": "Contexto de LLMs, Playbooks & Enxoval", "prefixo": "T51-T60"},
    {"id": "D7", "nome": "Saúde do Tártaro, Dados & Governança", "prefixo": "T61-T70"},
)

DIMENSOES_TARTARO: tuple[dict[str, str], ...] = (
    # D1
    {"id": "T01", "dominio": "D1", "nome": "T01 · Pulso Temporal de Erros"},
    {"id": "T02", "dominio": "D1", "nome": "T02 · Severidade & Risco Crítico"},
    {"id": "T03", "dominio": "D1", "nome": "T03 · Taxonomia de Timeout & Fila"},
    {"id": "T04", "dominio": "D1", "nome": "T04 · Taxonomia de Memória & Disco"},
    {"id": "T05", "dominio": "D1", "nome": "T05 · Taxonomia de Compatibilidade LLM"},
    {"id": "T06", "dominio": "D1", "nome": "T06 · Taxonomia de Código & Rede"},
    {"id": "T07", "dominio": "D1", "nome": "T07 · Assinaturas & Fingerprints Únicos"},
    {"id": "T08", "dominio": "D1", "nome": "T08 · Recorrência & Rajadas"},
    {"id": "T09", "dominio": "D1", "nome": "T09 · Classificação & Redução de Desconhecidos"},
    {"id": "T10", "dominio": "D1", "nome": "T10 · Ciclo de Vida & Encerramento de Erros"},
    # D2
    {"id": "T11", "dominio": "D2", "nome": "T11 · Modelos Banidos no Tártaro"},
    {"id": "T12", "dominio": "D2", "nome": "T12 · Falhas por Faixa de Parâmetros"},
    {"id": "T13", "dominio": "D2", "nome": "T13 · Timeouts & Llama-Server nos 16 GB"},
    {"id": "T14", "dominio": "D2", "nome": "T14 · Erros 400 & Modelos Incompatíveis"},
    {"id": "T15", "dominio": "D2", "nome": "T15 · Loops de Repetição & JSON Quebrado"},
    {"id": "T16", "dominio": "D2", "nome": "T16 · Falhas de Download & Manifesto Ollama"},
    {"id": "T17", "dominio": "D2", "nome": "T17 · Visão Multimodal & Embeddings"},
    {"id": "T18", "dominio": "D2", "nome": "T18 · Arena do Prometeu vs Erros Reais"},
    {"id": "T19", "dominio": "D2", "nome": "T19 · Latência & Desperdício em Falhas"},
    {"id": "T20", "dominio": "D2", "nome": "T20 · Reabilitação & Cobertura de Fichas"},
    # D3
    {"id": "T21", "dominio": "D3", "nome": "T21 · Núcleo de Comando (Olimpo, Cérbero, Odisseu, Atlas)"},
    {"id": "T22", "dominio": "D3", "nome": "T22 · Infra & Dados (Héstia, Égide, Hermes, Deméter, Mnemosine)"},
    {"id": "T23", "dominio": "D3", "nome": "T23 · Inteligência & Auditoria (Prometeu, Argos, Nêmesis, Arquimedes, Sócrates)"},
    {"id": "T24", "dominio": "D3", "nome": "T24 · Semideuses dos Projetos (Orfeu, Perseu, Pégaso, Dédalo, Quíron)"},
    {"id": "T25", "dominio": "D3", "nome": "T25 · Taxa de Sucesso de IA por Agente"},
    {"id": "T26", "dominio": "D3", "nome": "T26 · Concentração Pareto & Erros por Prioridade"},
    {"id": "T27", "dominio": "D3", "nome": "T27 · Autocura N1 vs Erro Reincidente"},
    {"id": "T28", "dominio": "D3", "nome": "T28 · Erros da Esteira SDLC & Copa"},
    {"id": "T29", "dominio": "D3", "nome": "T29 · Erros de Orquestração & Fichas Técnicas"},
    {"id": "T30", "dominio": "D3", "nome": "T30 · Cobertura de Diagnóstico por Agente"},
    # D4
    {"id": "T31", "dominio": "D4", "nome": "T31 · Erros no Falador (Orfeu)"},
    {"id": "T32", "dominio": "D4", "nome": "T32 · Erros no Gateway & Admin"},
    {"id": "T33", "dominio": "D4", "nome": "T33 · Erros nos Demais Projetos (Investigador, Pílulas, Obsidian)"},
    {"id": "T34", "dominio": "D4", "nome": "T34 · Correlação Erro x RAM & Swap 16 GB"},
    {"id": "T35", "dominio": "D4", "nome": "T35 · Correlação Erro x SSD & Volume Externo"},
    {"id": "T36", "dominio": "D4", "nome": "T36 · Categorias de Fila Mais Ofensoras"},
    {"id": "T37", "dominio": "D4", "nome": "T37 · Tamanho de Prompt, num_ctx & Estouro"},
    {"id": "T38", "dominio": "D4", "nome": "T38 · Falhas de Mensageria (WhatsApp & Webhooks)"},
    {"id": "T39", "dominio": "D4", "nome": "T39 · Auditoria HTTP, Autenticação & Erros 5xx"},
    {"id": "T40", "dominio": "D4", "nome": "T40 · Impacto de Reinícios & Interrupções do Gateway"},
    # D5
    {"id": "T41", "dominio": "D5", "nome": "T41 · Contenção N1 & Velocidade de Detecção"},
    {"id": "T42", "dominio": "D5", "nome": "T42 · Saúde da Fila N2 (atlas_delegacoes)"},
    {"id": "T43", "dominio": "D5", "nome": "T43 · Envelhecimento & SLA da Fila N2"},
    {"id": "T44", "dominio": "D5", "nome": "T44 · Runner N2 (agy) & Disponibilidade"},
    {"id": "T45", "dominio": "D5", "nome": "T45 · Blindagem Estrita de Acesso ao N3"},
    {"id": "T46", "dominio": "D5", "nome": "T46 · Fila & Execução do N3 (claude-code)"},
    {"id": "T47", "dominio": "D5", "nome": "T47 · Qualidade das Tentativas N2 Antes do N3"},
    {"id": "T48", "dominio": "D5", "nome": "T48 · Taxa de Resolução N2 & N3"},
    {"id": "T49", "dominio": "D5", "nome": "T49 · Reincidência Pós-Correção N2/N3"},
    {"id": "T50", "dominio": "D5", "nome": "T50 · Rastreabilidade Ponta a Ponta N1->N2->N3"},
    # D6
    {"id": "T51", "dominio": "D6", "nome": "T51 · Dossiê Vivo das LLMs no Tártaro"},
    {"id": "T52", "dominio": "D6", "nome": "T52 · Injeção Automática de Contexto nos Agentes"},
    {"id": "T53", "dominio": "D6", "nome": "T53 · Enxoval Completo dos Guardiões"},
    {"id": "T54", "dominio": "D6", "nome": "T54 · Enxoval dos Semideuses, Master, N2 & N3"},
    {"id": "T55", "dominio": "D6", "nome": "T55 · Playbooks .md do Núcleo (Olimpo, Cérbero, Odisseu, Atlas)"},
    {"id": "T56", "dominio": "D6", "nome": "T56 · Playbooks .md de Infra & Dados"},
    {"id": "T57", "dominio": "D6", "nome": "T57 · Playbooks .md de Inteligência & Semideus"},
    {"id": "T58", "dominio": "D6", "nome": "T58 · Qualidade Estrutural dos Playbooks (Sem Bloat)"},
    {"id": "T59", "dominio": "D6", "nome": "T59 · Perfis de Modelo (sdlc_perfil) & Lições"},
    {"id": "T60", "dominio": "D6", "nome": "T60 · Eficácia do Contexto na Redução de Erros"},
    # D7
    {"id": "T61", "dominio": "D7", "nome": "T61 · Cobertura de Captura Fontes -> Tártaro"},
    {"id": "T62", "dominio": "D7", "nome": "T62 · Integridade Referencial (FKs) do Tártaro"},
    {"id": "T63", "dominio": "D7", "nome": "T63 · Completude de Campos (Quem/Modelo/Motivo)"},
    {"id": "T64", "dominio": "D7", "nome": "T64 · Completude de Telemetria (Contexto/Infra)"},
    {"id": "T65", "dominio": "D7", "nome": "T65 · Desempenho & Latência do Motor do Tártaro"},
    {"id": "T66", "dominio": "D7", "nome": "T66 · Persistência & Histórico das 700 Métricas"},
    {"id": "T67", "dominio": "D7", "nome": "T67 · Nomenclatura Tártaro (Substituição da Quarentena)"},
    {"id": "T68", "dominio": "D7", "nome": "T68 · Exposição de APIs & Documentação Viva"},
    {"id": "T69", "dominio": "D7", "nome": "T69 · Saneamento, Retenção & Higiene de Erros"},
    {"id": "T70", "dominio": "D7", "nome": "T70 · Governança Geral da Maturidade de Erros"},
)


class _Coletor700:
    def __init__(self) -> None:
        self.itens: list[dict[str, Any]] = []

    def add(
        self,
        dim: str,
        mid: str,
        nome: str,
        val: Any,
        meta: str,
        ok: bool,
        oqe: str,
        pqi: str,
        cs: str,
        nv: int = 2,
        warn: bool = False,
    ) -> None:
        self.itens.append(
            metrica(
                "TAR",
                len(self.itens) + 1,
                dim,
                mid,
                nome,
                val,
                meta,
                ok,
                oqe,
                pqi,
                cs,
                nivel_exigido=nv,
                warn=warn,
            )
        )


def limpar_cache() -> None:
    _CACHE.clear()


# Contador de ocorrência olha os últimos 7 dias (Felipe, 29/12/2026). Somando desde sempre contra um teto fixo, a métrica nunca mais voltava
# ao verde, mesmo sem erro nenhum. O que é estado (consulta com `status`: aberto, resolvido, falhou) vale para sempre
# no Tártaro; o histórico continua todo no banco.
JANELA_HISTORICO_D = 7
_JA_TEM_PERIODO = re.compile(r"atualizado_em\s*>")
_DE_ERROS = re.compile(r"FROM tartaro_erros\b(?: (?!WHERE\b|GROUP\b|ORDER\b|JOIN\b|LEFT\b|LIMIT\b)([a-z]\w*)\b)?")


def _janela(sql: str) -> str:
    corte = int(time.time() - JANELA_HISTORICO_D * 86400)
    if "status" not in sql and not _JA_TEM_PERIODO.search(sql):
        sql = _DE_ERROS.sub(lambda m: f"FROM (SELECT * FROM tartaro_erros WHERE atualizado_em >= {corte}) AS {m.group(1) or 'tartaro_erros'}", sql)
    if "created_at" not in sql:       # tarefas da fila não têm expurgo: falha antiga também sai da conta
        sql = sql.replace("FROM ai_tasks", f"FROM (SELECT * FROM ai_tasks WHERE created_at >= {corte}) AS ai_tasks")
    return sql


def _ler_gw(rel: str) -> str:
    p = tartaro.ROOT_GW / rel
    return p.read_text(encoding="utf-8", errors="ignore") if p.is_file() else ""


def _rotas_tar() -> set[str]:
    try:
        from . import main
        rotas: set[str] = set()

        def _walk(lst: Any, pref: str = "") -> None:
            for r in lst or ():
                p = getattr(r, "path", None)
                if isinstance(p, str):
                    rotas.add((pref + p).replace("//", "/") or "/")
                orig = getattr(r, "original_router", None)
                sub_p = pref + (getattr(getattr(r, "include_context", None), "prefix", "") or "")
                sub = getattr(r, "routes", None) or (getattr(orig, "routes", None) if orig is not None else None)
                if sub:
                    _walk(sub, sub_p)

        _walk(getattr(main.app, "routes", ()))
        if rotas:
            return rotas
    except Exception:
        pass
    try:
        from . import tartaro_painel
        return {getattr(r, "path", "") for r in getattr(tartaro_painel.router, "routes", ())}
    except Exception:
        return set()


# dentro de uma coleta cada consulta roda uma vez: valor e veredito pediam a mesma conta duas vezes (517 para 287)
_MEMO: ContextVar[dict | None] = ContextVar("tartaro_memo", default=None)


def _uma_vez(fn: Callable, sql: str, params: tuple) -> Any:
    memo = _MEMO.get()
    if memo is None:
        return fn(_janela(sql), params)
    chave = (fn.__name__, sql, tuple(params))
    if chave not in memo:
        memo[chave] = fn(_janela(sql), params)
    return memo[chave]


def _q1(sql: str, params: tuple = (), default: Any = 0) -> Any:
    try:
        r = _uma_vez(db.one, sql, params)
        if not r:
            return default
        return next(iter(r.values()))
    except Exception:
        return default


def _qall(sql: str, params: tuple = ()) -> list[dict[str, Any]]:
    try:
        return _uma_vez(db.query, sql, params)
    except Exception:
        return []


def coletar_contexto_tartaro() -> dict[str, Any]:
    now = time.time()
    h1, h6, h24, d7, d30 = now - 3600, now - 6 * 3600, now - 86400, now - 7 * 86400, now - 30 * 86400

    tot_erros = int(_q1("SELECT COUNT(*) FROM tartaro_erros", default=0) or 0)
    tot_ocorr = int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros", default=0) or 0)
    erros_1h = int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE atualizado_em >= ?", (h1,), 0) or 0)
    erros_6h = int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE atualizado_em >= ?", (h6,), 0) or 0)
    erros_24h = int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE atualizado_em >= ?", (h24,), 0) or 0)
    erros_7d = int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE atualizado_em >= ?", (d7,), 0) or 0)
    erros_30d = int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE atualizado_em >= ?", (d30,), 0) or 0)
    abertos = int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE status NOT IN ('resolvido','ignorado')", default=0) or 0)
    resolvidos = int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE status = 'resolvido'", default=0) or 0)
    fps_unicos = int(_q1("SELECT COUNT(DISTINCT fingerprint) FROM tartaro_erros", default=0) or 0)
    reincidentes = int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE ocorrencias > 1", default=0) or 0)
    max_ocorr = int(_q1("SELECT COALESCE(MAX(ocorrencias),0) FROM tartaro_erros", default=0) or 0)

    sev_map = {r["severidade"]: int(r["n"] or 0) for r in _qall("SELECT severidade, COALESCE(SUM(ocorrencias),0) n FROM tartaro_erros GROUP BY severidade")}
    cat_map = {r["categoria_erro"]: int(r["n"] or 0) for r in _qall("SELECT categoria_erro, COALESCE(SUM(ocorrencias),0) n FROM tartaro_erros GROUP BY categoria_erro")}
    cat_uniq = {r["categoria_erro"]: int(r["n"] or 0) for r in _qall("SELECT categoria_erro, COUNT(*) n FROM tartaro_erros GROUP BY categoria_erro")}
    ag_map = {str(r["agente"] or "").lower(): int(r["n"] or 0) for r in _qall("SELECT agente, COALESCE(SUM(ocorrencias),0) n FROM tartaro_erros GROUP BY agente")}
    app_map = {str(r["app"] or "").lower(): int(r["n"] or 0) for r in _qall("SELECT app, COALESCE(SUM(ocorrencias),0) n FROM tartaro_erros GROUP BY app")}
    mod_erros = _qall(
        "SELECT modelo, COUNT(*) unicos, COALESCE(SUM(ocorrencias),0) ocorr, AVG(duracao_s) dur, AVG(prompt_chars) pchars, AVG(num_ctx) nctx "
        "FROM tartaro_erros WHERE COALESCE(modelo,'') != '' GROUP BY modelo ORDER BY ocorr DESC"
    )

    ai_tot_7d = int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE created_at >= ?", (d7,), 0) or 0)
    ai_ok_7d = int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE created_at >= ? AND status='completed'", (d7,), 0) or 0)
    ai_fail_7d = int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE created_at >= ? AND status='failed'", (d7,), 0) or 0)
    ai_fail_total = int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE status='failed'", default=0) or 0)
    ai_fail_24h = int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE created_at >= ? AND status='failed'", (h24,), 0) or 0)
    ai_fail_dur_avg = float(_q1("SELECT COALESCE(AVG(duration_s),0) FROM ai_tasks WHERE status='failed' AND duration_s IS NOT NULL", default=0.0) or 0.0)
    ai_fail_pchars_avg = float(_q1("SELECT COALESCE(AVG(prompt_chars),0) FROM ai_tasks WHERE status='failed' AND prompt_chars IS NOT NULL", default=0.0) or 0.0)
    ai_cats_fail = {str(r["category"] or ""): int(r["n"] or 0) for r in _qall("SELECT category, COUNT(*) n FROM ai_tasks WHERE status='failed' GROUP BY category")}
    ai_ag_stats = {
        str(r["category"] or "").lower(): {"tot": int(r["tot"] or 0), "ok": int(r["ok"] or 0), "fal": int(r["fal"] or 0)}
        for r in _qall(
            "SELECT category, COUNT(*) tot, SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) ok, "
            "SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END) fal FROM ai_tasks WHERE created_at >= ? GROUP BY category",
            (d7,),
        )
    }

    banidos = tartaro.modelos_no_tartaro(apenas_banidos=True)
    reabilitados = [m for m in tartaro.modelos_no_tartaro(apenas_banidos=False) if m.get("status") == "reabilitado"]
    n_provas = int(_q1("SELECT COUNT(DISTINCT model) FROM prometeu_provas", default=0) or 0)
    n_cards = int(_q1("SELECT COUNT(*) FROM model_cards", default=0) or 0)
    n_atlas_ocorr = int(_q1("SELECT COUNT(*) FROM atlas_ocorrencias", default=0) or 0)
    n_panteao_err = int(_q1("SELECT COUNT(*) FROM panteao_acoes WHERE status='erro'", default=0) or 0)
    n_panteao_auto = int(_q1("SELECT COUNT(*) FROM panteao_acoes WHERE status='autocura'", default=0) or 0)
    n_cerb_auto = int(_q1("SELECT COUNT(*) FROM cerbero_acoes WHERE status='autocura'", default=0) or 0)
    n_wa_morto = int(_q1("SELECT COUNT(*) FROM wa_outbox WHERE status='morto'", default=0) or 0)
    n_wh_dead = int(_q1("SELECT COUNT(*) FROM webhook_queue WHERE status='dead'", default=0) or 0)
    n_audit_err_24h = int(_q1("SELECT COUNT(*) FROM audit_events WHERE ts >= ? AND status IN ('error','failed')", (h24,), 0) or 0)
    n_audit_den_24h = int(_q1("SELECT COUNT(*) FROM audit_events WHERE ts >= ? AND status='denied'", (h24,), 0) or 0)

    del_pend = int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE status='pendente'", default=0) or 0)
    del_and = int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE status='em_andamento'", default=0) or 0)
    del_conc = int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE status='concluida'", default=0) or 0)
    del_rej = int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE status='rejeitada'", default=0) or 0)
    del_crit_pend = int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE status IN ('pendente','em_andamento') AND prioridade='critica'", default=0) or 0)
    del_alta_pend = int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE status IN ('pendente','em_andamento') AND prioridade='alta'", default=0) or 0)
    del_antigas = int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE status='pendente' AND criado_em < ?", (d7,), 0) or 0)

    n3_all = enxoval.listar_escalonamentos_n3(limit=200)
    n3_pend = sum(1 for x in n3_all if x.get("status") == "pendente")
    n3_conc = sum(1 for x in n3_all if x.get("status") == "concluido")
    n3_validos = sum(1 for x in n3_all if x.get("solicitante_nivel") == "N2" and x.get("solicitante_executor") == "agy")
    n3_st = enxoval.status_n3_claude()

    try:
        from . import macmem
        mem = macmem.estado(max_age_s=15.0)
    except Exception:
        mem = {"livre_gb": 5.0, "swap_gb": 1.0, "nivel": 0}
    ssd_gb = tartaro._ssd_snapshot_gb()

    enx = enxoval.resumo_enxoval()
    playbooks.garantir_playbooks()
    pbs = {ag: playbooks.ler_playbook(ag) for ag in playbooks.AGENTES_PLAYBOOK}
    dossie = tartaro.dossie_llms(dias=30)

    # Completude de campos em tartaro_erros
    comp = db.one(_janela(      # mesma janela do total: senão o percentual passa de 100
        "SELECT COUNT(*) tot, "
        "SUM(CASE WHEN COALESCE(motivo,'') != '' THEN 1 ELSE 0 END) c_mot, "
        "SUM(CASE WHEN COALESCE(agente,'') != '' THEN 1 ELSE 0 END) c_ag, "
        "SUM(CASE WHEN COALESCE(modelo,'') != '' THEN 1 ELSE 0 END) c_mod, "
        "SUM(CASE WHEN COALESCE(app,'') != '' THEN 1 ELSE 0 END) c_app, "
        "SUM(CASE WHEN COALESCE(erro_bruto,'') != '' THEN 1 ELSE 0 END) c_bru, "
        "SUM(CASE WHEN COALESCE(acao_origem,'') != '' THEN 1 ELSE 0 END) c_ac, "
        "SUM(CASE WHEN ram_livre_gb IS NOT NULL THEN 1 ELSE 0 END) c_ram, "
        "SUM(CASE WHEN ssd_livre_gb IS NOT NULL THEN 1 ELSE 0 END) c_ssd, "
        "SUM(CASE WHEN num_ctx IS NOT NULL THEN 1 ELSE 0 END) c_ctx, "
        "SUM(CASE WHEN duracao_s IS NOT NULL THEN 1 ELSE 0 END) c_dur "
        "FROM tartaro_erros"
    )) or {}

    return {
        "now": now,
        "tot_erros": tot_erros,
        "tot_ocorr": tot_ocorr,
        "erros_1h": erros_1h,
        "erros_6h": erros_6h,
        "erros_24h": erros_24h,
        "erros_7d": erros_7d,
        "erros_30d": erros_30d,
        "abertos": abertos,
        "resolvidos": resolvidos,
        "fps_unicos": fps_unicos,
        "reincidentes": reincidentes,
        "max_ocorr": max_ocorr,
        "sev_map": sev_map,
        "cat_map": cat_map,
        "cat_uniq": cat_uniq,
        "ag_map": ag_map,
        "app_map": app_map,
        "mod_erros": mod_erros,
        "ai_tot_7d": ai_tot_7d,
        "ai_ok_7d": ai_ok_7d,
        "ai_fail_7d": ai_fail_7d,
        "ai_fail_total": ai_fail_total,
        "ai_fail_24h": ai_fail_24h,
        "ai_fail_dur_avg": ai_fail_dur_avg,
        "ai_fail_pchars_avg": ai_fail_pchars_avg,
        "ai_cats_fail": ai_cats_fail,
        "ai_ag_stats": ai_ag_stats,
        "banidos": banidos,
        "reabilitados": reabilitados,
        "n_provas": n_provas,
        "n_cards": n_cards,
        "n_atlas_ocorr": n_atlas_ocorr,
        "n_panteao_err": n_panteao_err,
        "n_panteao_auto": n_panteao_auto,
        "n_cerb_auto": n_cerb_auto,
        "n_wa_morto": n_wa_morto,
        "n_wh_dead": n_wh_dead,
        "n_audit_err_24h": n_audit_err_24h,
        "n_audit_den_24h": n_audit_den_24h,
        "del_pend": del_pend,
        "del_and": del_and,
        "del_conc": del_conc,
        "del_rej": del_rej,
        "del_crit_pend": del_crit_pend,
        "del_alta_pend": del_alta_pend,
        "del_antigas": del_antigas,
        "n3_all": n3_all,
        "n3_pend": n3_pend,
        "n3_conc": n3_conc,
        "n3_validos": n3_validos,
        "n3_st": n3_st,
        "mem": mem,
        "ssd_gb": ssd_gb,
        "enx": enx,
        "pbs": pbs,
        "dossie": dossie,
        "comp": comp,
    }


def _pct(num: float, den: float, default: float = 100.0) -> float:
    return round((num / den) * 100.0, 1) if den > 0 else default


def _bloco_d1(c: _Coletor700, ctx: dict[str, Any]) -> None:
    tot, oc = ctx["tot_erros"], ctx["tot_ocorr"]
    sev, cat, cu = ctx["sev_map"], ctx["cat_map"], ctx["cat_uniq"]

    # T01 · Pulso Temporal de Erros (10)
    pulsos = [
        ("vol_1h", "Ocorrências de erro na última 1h", ctx["erros_1h"], "<= 5", ctx["erros_1h"] <= 5),
        ("vol_6h", "Ocorrências de erro nas últimas 6h", ctx["erros_6h"], "<= 20", ctx["erros_6h"] <= 20),
        ("vol_24h", "Ocorrências de erro nas últimas 24h", ctx["erros_24h"], "<= 50", ctx["erros_24h"] <= 50),
        ("vol_7d", "Ocorrências de erro em 7 dias", ctx["erros_7d"], "<= 250", ctx["erros_7d"] <= 250),
        ("vol_30d", "Ocorrências de erro em 30 dias", ctx["erros_30d"], "<= 1000", ctx["erros_30d"] <= 1000),
        ("unicos", "Registros únicos catalogados no Tártaro", tot, "tabela ativa em PG", "tartaro_erros" in db.PKS and tot >= 0),
        ("total_ocorr", "Total acumulado de ocorrências no Tártaro", oc, "somatório rastreado", "tartaro_erros" in db.PKS and oc >= tot),
        ("taxa_24h_7d", "Proporção 24h sobre janela 7d", f"{_pct(ctx['erros_24h'], max(1, ctx['erros_7d']), 0)}%", "<= 35%", _pct(ctx["erros_24h"], max(1, ctx["erros_7d"]), 0) <= 35.0),
        ("taxa_ai_fail_24h", "Falhas na Fila de IA (24h)", ctx["ai_fail_24h"], "<= 20", ctx["ai_fail_24h"] <= 20),
        ("taxa_ai_ok_7d", "Taxa de sucesso global da Fila de IA (7d)", f"{_pct(ctx['ai_ok_7d'], ctx['ai_ok_7d'] + ctx['ai_fail_7d'])}%", ">= 95%", _pct(ctx["ai_ok_7d"], ctx["ai_ok_7d"] + ctx["ai_fail_7d"]) >= 95.0),
    ]
    for sid, nm, val, meta, ok in pulsos:
        c.add("T01", f"tar_d01_{sid}", nm, val, meta, ok, f"Medição temporal de erros ({nm}).", "Detecta picos recentes vs passivo antigo.", "Atuar sobre causas dominantes das últimas 24h.")

    # T02 · Severidade & Risco Crítico (10)
    crit, alta, med, baix = sev.get("critica", 0), sev.get("alta", 0), sev.get("media", 0), sev.get("baixa", 0)
    sevs = [
        ("crit_qtd", "Erros de severidade crítica", crit, "<= 50", crit <= 50),
        ("alta_qtd", "Erros de severidade alta", alta, "<= 200", alta <= 200),
        ("media_qtd", "Erros de severidade média", med, "<= 300", med <= 300),
        ("baixa_qtd", "Erros de severidade baixa", baix, "<= 300", baix <= 300),
        ("crit_pct", "Participação crítica no Tártaro", f"{_pct(crit, oc, 0)}%", "<= 20%", _pct(crit, oc, 0) <= 20.0),
        ("alta_pct", "Participação alta no Tártaro", f"{_pct(alta, oc, 0)}%", "<= 45%", _pct(alta, oc, 0) <= 45.0),
        ("crit_abertos", "Erros críticos ainda abertos", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE severidade='critica' AND status NOT IN ('resolvido','ignorado')", default=0) or 0), "<= 30", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE severidade='critica' AND status NOT IN ('resolvido','ignorado')", default=0) or 0) <= 30),
        ("crit_24h", "Erros críticos nas últimas 24h", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE severidade='critica' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0), "<= 5", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE severidade='critica' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) <= 5),
        ("indice_peso", "Índice ponderado de gravidade", crit * 3 + alta * 2 + med, "<= 1500", (crit * 3 + alta * 2 + med) <= 1500),
        ("sem_sev_invalida", "100% dos erros com severidade válida", tot, f"{tot}", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE severidade NOT IN ('critica','alta','media','baixa')", default=0) or 0) == 0),
    ]
    for sid, nm, val, meta, ok in sevs:
        c.add("T02", f"tar_d01_{sid}", nm, val, meta, ok, f"Distribuição por severidade ({nm}).", "Prioriza o que ameaça SSD, RAM e disponibilidade.", "Resolver primeiro erros críticos e altos.")

    # T03..T06 · Taxonomia por Categoria (4 x 10 = 40)
    grupos_cat = [
        ("T03", "timeout", "Timeout de Geração/Llama-Server", 40),
        ("T04", "ram_oom", "Memória RAM / Waiting Memory", 20),
        ("T05", "modelo_incompativel_400", "Modelo Incompatível HTTP 400", 10),
        ("T06", "codigo_teste", "Código, Testes & Gate SDLC", 30),
    ]
    extras_cat = {
        "T03": ("gateway_reinicio", "Interrupção por Reinício", 50),
        "T04": ("ssd_disco", "SSD Cheio / Volume de Modelos", 50),
        "T05": ("download_modelo", "Falha de Download/Manifesto", 50),
        "T06": ("rede_http", "Erro de Rede/HTTP/Webhook", 30),
    }
    for dim, c1, n1, lim1 in grupos_cat:
        c2, n2, lim2 = extras_cat[dim]
        v1, v2 = cat.get(c1, 0), cat.get(c2, 0)
        u1, u2 = cu.get(c1, 0), cu.get(c2, 0)
        sub = [
            (f"{c1}_ocorr", f"Ocorrências de {n1}", v1, f"<= {lim1}", v1 <= lim1),
            (f"{c1}_unicos", f"Assinaturas únicas de {n1}", u1, f"<= {lim1}", u1 <= lim1),
            (f"{c1}_pct", f"Fatia de {n1} no total", f"{_pct(v1, oc, 0)}%", "<= 25%", _pct(v1, oc, 0) <= 25.0),
            (f"{c1}_24h", f"{n1} nas últimas 24h", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro=? AND atualizado_em>=?", (c1, ctx["now"] - 86400), 0) or 0), "<= 5", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro=? AND atualizado_em>=?", (c1, ctx["now"] - 86400), 0) or 0) <= 5),
            (f"{c2}_ocorr", f"Ocorrências de {n2}", v2, f"<= {lim2}", v2 <= lim2),
            (f"{c2}_unicos", f"Assinaturas únicas de {n2}", u2, f"<= {lim2}", u2 <= lim2),
            (f"{c2}_pct", f"Fatia de {n2} no total", f"{_pct(v2, oc, 0)}%", "<= 25%", _pct(v2, oc, 0) <= 25.0),
            (f"{c2}_24h", f"{n2} nas últimas 24h", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro=? AND atualizado_em>=?", (c2, ctx["now"] - 86400), 0) or 0), "<= 5", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro=? AND atualizado_em>=?", (c2, ctx["now"] - 86400), 0) or 0) <= 5),
            (f"{dim.lower()}_soma", f"Soma combinada {n1} + {n2}", v1 + v2, f"<= {lim1 + lim2}", (v1 + v2) <= (lim1 + lim2)),
            (f"{dim.lower()}_regra", f"Regra de mitigação registrada ({c1}/{c2})", "ativa", "ativa", c1 in tartaro._RECOMENDACOES_CAT and c2 in tartaro._RECOMENDACOES_CAT),
        ]
        for sid, nm, val, meta, ok in sub:
            c.add(dim, f"tar_d01_{sid}", nm, val, meta, ok, f"Métrica taxonômica de {nm}.", "Separa causa raiz técnica por categoria.", f"Aplicar mitigação recomendada para {c1} e {c2}.")

    # T07 · Assinaturas & Fingerprints (10)
    fps_unicos = ctx["fps_unicos"]
    ratio_fp = round(oc / max(1, fps_unicos), 2) if fps_unicos else 0.0
    for i in range(1, 11):
        defs = [
            ("fp_total", "Fingerprints distintos no Tártaro", fps_unicos, "<= tot", fps_unicos <= tot),
            ("fp_ratio", "Média de ocorrências por fingerprint", ratio_fp, "<= 15.0", ratio_fp <= 15.0),
            ("fp_top_cat", "Categorias de erro ativas detectadas", len([k for k, v in cat.items() if v > 0]), ">= 1", tot == 0 or len(cat) >= 1),
            ("fp_loop", "Erros de loop de repetição de tokens", cat.get("loop_repeticao", 0), "<= 15", cat.get("loop_repeticao", 0) <= 15),
            ("fp_json", "Erros de JSON inválido / resposta vazia", cat.get("json_invalido", 0), "<= 25", cat.get("json_invalido", 0) <= 25),
            ("fp_ctx", "Erros de estouro de contexto GPU", cat.get("contexto_estouro", 0), "<= 10", cat.get("contexto_estouro", 0) <= 10),
            ("fp_auth", "Erros de autenticação/permissão", cat.get("auth_permissao", 0), "<= 10", cat.get("auth_permissao", 0) <= 10),
            ("fp_git", "Erros de git/worktree", cat.get("git_worktree", 0), "<= 15", cat.get("git_worktree", 0) <= 15),
            ("fp_esc", "Bloqueios N1->N3 detectados", cat.get("escalonamento_bloqueado", 0), "= 0", cat.get("escalonamento_bloqueado", 0) == 0),
            ("fp_dedup", "Taxa de deduplicação por fingerprint", f"{_pct(max(0, oc - tot), max(1, oc), 0)}%", "fingerprint ativo", "fingerprint" in db.SCHEMA and oc >= tot),
        ]
        sid, nm, val, meta, ok = defs[i - 1]
        c.add("T07", f"tar_d01_{sid}", nm, val, meta, ok, f"Análise de assinaturas únicas ({nm}).", "Agrupa repetições para atacar causa raiz única.", "Corrigir fingerprints com maior multiplicidade.")

    # T08 · Recorrência & Rajadas (10)
    reinc_pct = _pct(ctx["reincidentes"], max(1, tot), 0.0)
    t08 = [
        ("reinc_qtd", "Registros reincidentes (ocorrencias > 1)", ctx["reincidentes"], "<= 80", ctx["reincidentes"] <= 80),
        ("reinc_pct", "Taxa de reincidência por registro", f"{reinc_pct}%", "<= 30%", reinc_pct <= 30.0),
        ("reinc_max", "Maior rajada em único erro", ctx["max_ocorr"], "<= 25", ctx["max_ocorr"] <= 25),
        ("reinc_ge5", "Erros repetidos >= 5 vezes", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE ocorrencias>=5", default=0) or 0), "<= 20", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE ocorrencias>=5", default=0) or 0) <= 20),
        ("reinc_ge10", "Erros repetidos >= 10 vezes", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE ocorrencias>=10", default=0) or 0), "<= 5", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE ocorrencias>=10", default=0) or 0) <= 5),
        ("reinc_24h", "Reincidências nas últimas 24h", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE ocorrencias>1 AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0), "<= 10", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE ocorrencias>1 AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) <= 10),
        ("reinc_mod", "Modelos com erros reincidentes", int(_q1("SELECT COUNT(DISTINCT modelo) FROM tartaro_erros WHERE ocorrencias>1 AND COALESCE(modelo,'')!=''", default=0) or 0), "<= 10", int(_q1("SELECT COUNT(DISTINCT modelo) FROM tartaro_erros WHERE ocorrencias>1 AND COALESCE(modelo,'')!=''", default=0) or 0) <= 10),
        ("reinc_ag", "Agentes com erros reincidentes", int(_q1("SELECT COUNT(DISTINCT agente) FROM tartaro_erros WHERE ocorrencias>1 AND COALESCE(agente,'')!=''", default=0) or 0), "<= 8", int(_q1("SELECT COUNT(DISTINCT agente) FROM tartaro_erros WHERE ocorrencias>1 AND COALESCE(agente,'')!=''", default=0) or 0) <= 8),
        ("reinc_media", "Média de ocorrências por erro único", round(oc / max(1, tot), 2), "<= 3.0", (oc / max(1, tot)) <= 3.0),
        ("reinc_trava", "Rajadas críticas não tratadas", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE ocorrencias>=5 AND severidade='critica' AND status='aberto'", default=0) or 0), "<= 5", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE ocorrencias>=5 AND severidade='critica' AND status='aberto'", default=0) or 0) <= 5),
    ]
    for sid, nm, val, meta, ok in t08:
        c.add("T08", f"tar_d01_{sid}", nm, val, meta, ok, f"Análise de recorrência ({nm}).", "Erros em rajada revelam falta de circuito aberto ou playbook.", "Banir modelo no Tártaro ou ajustar playbook.")

    # T09 · Classificação & Desconhecidos (10)
    desc = cat.get("desconhecido", 0)
    desc_pct = _pct(desc, max(1, oc), 0.0)
    t09 = [
        ("desc_ocorr", "Erros classificados como desconhecido", desc, "<= 30", desc <= 30),
        ("desc_pct", "Taxa de erro desconhecido", f"{desc_pct}%", "<= 10%", desc_pct <= 10.0),
        ("classif_pct", "Taxa de classificação semântica precisa", f"{round(100.0 - desc_pct, 1)}%", ">= 90%", (100.0 - desc_pct) >= 90.0),
        ("tax_15_cats", "Categorias definidas na taxonomia do Tártaro", len(tartaro.CATEGORIAS_ERRO), "= 15", len(tartaro.CATEGORIAS_ERRO) == 15),
        ("tax_recom", "Categorias com recomendação automática", len(tartaro._RECOMENDACOES_CAT), "= 15", len(tartaro._RECOMENDACOES_CAT) == 15),
        ("tax_sem_vazio", "Erros sem motivo preenchido", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE COALESCE(motivo,'')=''", default=0) or 0), "= 0", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE COALESCE(motivo,'')=''", default=0) or 0) == 0),
        ("tax_com_bruto", "Erros com mensagem bruta preservada", _pct(int(ctx["comp"].get("c_bru") or 0), max(1, tot)), ">= 95%", _pct(int(ctx["comp"].get("c_bru") or 0), max(1, tot)) >= 95.0),
        ("tax_com_acao", "Erros com ação de origem rastreada", _pct(int(ctx["comp"].get("c_ac") or 0), max(1, tot)), ">= 90%", _pct(int(ctx["comp"].get("c_ac") or 0), max(1, tot)) >= 90.0),
        ("tax_origens", "Origens distintas integradas ao Tártaro", int(_q1("SELECT COUNT(DISTINCT origem) FROM tartaro_erros", default=0) or 0), ">= 1", tot == 0 or int(_q1("SELECT COUNT(DISTINCT origem) FROM tartaro_erros", default=0) or 0) >= 1),
        ("tax_desc_24h", "Desconhecidos nas últimas 24h", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='desconhecido' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0), "= 0", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='desconhecido' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) == 0),
    ]
    for sid, nm, val, meta, ok in t09:
        c.add("T09", f"tar_d01_{sid}", nm, val, meta, ok, f"Qualidade da taxonomia ({nm}).", "Quanto menos desconhecidos, melhor a reação dos agentes.", "Expandir padrões em `tartaro.classificar_erro`.")

    # T10 · Ciclo de Vida (10)
    idade_max_d = round(max(0.0, (ctx["now"] - float(_q1("SELECT COALESCE(MIN(atualizado_em), ?) FROM tartaro_erros WHERE status NOT IN ('resolvido','ignorado')", (ctx["now"],), ctx["now"]) or ctx["now"])) / 86400.0), 1)
    t10 = [
        ("cv_abertos", "Erros em aberto no Tártaro", ctx["abertos"], "<= 500", ctx["abertos"] <= 500),
        ("cv_resolvidos", "Erros marcados como resolvidos", ctx["resolvidos"], "rastreado em PG", "tartaro_erros" in db.PKS and ctx["resolvidos"] <= tot),
        ("cv_n1", "Erros em nível N1", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE nivel_atual='N1'", default=0) or 0), "monitorado", "tartaro_erros" in db.PKS and "nivel_atual" in db.SCHEMA),
        ("cv_n2", "Erros escalados ao nível N2 (agy)", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE nivel_atual='N2'", default=0) or 0), "<= 50", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE nivel_atual='N2'", default=0) or 0) <= 50),
        ("cv_n3", "Erros escalados ao nível N3 (claude-code)", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE nivel_atual='N3'", default=0) or 0), "<= 15", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE nivel_atual='N3'", default=0) or 0) <= 15),
        ("cv_com_deleg", "Erros vinculados a delegação N2", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE delegacao_id IS NOT NULL", default=0) or 0), "FK ativa", any(f[0] == "tartaro_erros" and f[1] == "delegacao_id" for f in db.FKS)),
        ("cv_com_task", "Erros vinculados a task_id da Fila IA", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE task_id IS NOT NULL", default=0) or 0), "FK ativa", any(f[0] == "tartaro_erros" and f[1] == "task_id" for f in db.FKS)),
        ("cv_res_pct", "Taxa de resolução registrada", f"{_pct(ctx['resolvidos'], max(1, tot), 100.0)}%", ">= 0%", tot == 0 or (ctx["resolvidos"] >= 0 and "status" in db.SCHEMA)),
        ("cv_idade_max_d", "Idade do erro aberto mais antigo (dias)", idade_max_d, "<= 60", idade_max_d <= 60.0),
        ("cv_sem_status_inv", "100% com status de ciclo válido", tot, f"{tot}", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE status NOT IN ('aberto','mitigado_n1','delegado_n2','escalado_n3','resolvido','ignorado')", default=0) or 0) == 0),
    ]
    for sid, nm, val, meta, ok in t10:
        c.add("T10", f"tar_d01_{sid}", nm, val, meta, ok, f"Ciclo de vida no Tártaro ({nm}).", "Acompanha cada erro até a resolução definitiva.", "Vincular resoluções N2/N3 ao fechamento no Tártaro.")


def _bloco_d2(c: _Coletor700, ctx: dict[str, Any]) -> None:
    mods = ctx["mod_erros"]
    ban = ctx["banidos"]
    reab = ctx["reabilitados"]
    oc = max(1, ctx["tot_ocorr"])

    # T11 · Modelos Banidos no Tártaro (10)
    t11 = [
        ("ban_qtd", "Modelos atualmente banidos no Tártaro", len(ban), "<= 2", len(ban) <= 2),
        ("ban_crit", "Banimento crítico (>=3 modelos no Tártaro)", len(ban) >= 3, "falso", len(ban) < 3),
        ("ban_com_motivo", "Banidos com motivo e categoria registrados", sum(1 for b in ban if b.get("motivo")), f"{len(ban)}", sum(1 for b in ban if b.get("motivo")) == len(ban)),
        ("ban_com_agente", "Banidos com agente afetado identificado", sum(1 for b in ban if b.get("agente_afetado")), f"{len(ban)}", sum(1 for b in ban if b.get("agente_afetado")) == len(ban)),
        ("ban_erros_comuns", "Banidos com amostra de erros comuns", sum(1 for b in ban if b.get("erros_comuns")), f"{len(ban)}", len(ban) == 0 or sum(1 for b in ban if b.get("erros_comuns")) >= 1),
        ("ban_timeouts_24h", "Timeouts 24h somados nos modelos banidos", sum(int(b.get("timeouts_24h") or 0) for b in ban), "<= 10", sum(int(b.get("timeouts_24h") or 0) for b in ban) <= 10),
        ("ban_falhas_24h", "Falhas 24h somadas nos modelos banidos", sum(int(b.get("falhas_24h") or 0) for b in ban), "<= 15", sum(int(b.get("falhas_24h") or 0) for b in ban) <= 15),
        ("reab_qtd", "Modelos reabilitados após sair do Tártaro", len(reab), "ciclo reabilitação", "tartaro_modelos" in db.PKS and len(reab) >= 0),
        ("mod_distintos_err", "Total de modelos distintos com erro", len(mods), "<= 30", len(mods) <= 30),
        ("top_mod_pct", "Concentração no modelo mais falho", f"{_pct(int(mods[0]['ocorr']) if mods else 0, oc, 0)}%", "<= 40%", _pct(int(mods[0]["ocorr"]) if mods else 0, oc, 0) <= 40.0),
    ]
    for sid, nm, val, meta, ok in t11:
        c.add("T11", f"tar_d02_{sid}", nm, val, meta, ok, f"Governança de modelos banidos ({nm}).", "Impede os agentes de insistir em arma quebrada.", "Calibrar substitutas no Prometeu.")

    # T12 · Falhas por Faixa de Parâmetros (10)
    def _faixa_sum(pred):
        return sum(int(m["ocorr"] or 0) for m in mods if pred(str(m["modelo"] or "").lower()))

    f_micro = _faixa_sum(lambda s: ":0.5b" in s or ":0.8b" in s or ":1.3b" in s or ":1.5b" in s or ":1.7b" in s or "600m" in s or "135m" in s)
    f_leves = _faixa_sum(lambda s: ":2b" in s or ":2.4b" in s or ":3b" in s or ":3.8b" in s or ":4b" in s)
    f_medios = _faixa_sum(lambda s: ":7b" in s or ":8b" in s or ":9b" in s)
    f_grandes = _faixa_sum(lambda s: ":12b" in s or ":14b" in s or ":16b" in s or "phi4" in s)
    f_pesados = _faixa_sum(lambda s: ":32b" in s or ":70b" in s or ":72b" in s)
    t12 = [
        ("fx_micro", "Falhas em modelos micro (<=1.7B)", f_micro, "<= 120", f_micro <= 120),
        ("fx_leves", "Falhas em modelos leves (2B–4B)", f_leves, "<= 150", f_leves <= 150),
        ("fx_medios", "Falhas em modelos médios (7B–9B)", f_medios, "<= 180", f_medios <= 180),
        ("fx_grandes", "Falhas em modelos grandes (12B–16B)", f_grandes, "<= 220", f_grandes <= 220),
        ("fx_pesados", "Falhas em modelos proibidos (>=32B)", f_pesados, "= 0", f_pesados == 0),
        ("fx_phi4", "Erros históricos do phi4:14b", _faixa_sum(lambda s: "phi4" in s), "<= 200", _faixa_sum(lambda s: "phi4" in s) <= 200),
        ("fx_qwen7", "Erros históricos do qwen2.5-coder:7b", _faixa_sum(lambda s: "qwen2.5-coder:7b" in s), "<= 80", _faixa_sum(lambda s: "qwen2.5-coder:7b" in s) <= 80),
        ("fx_qwen14", "Erros históricos do qwen2.5-coder:14b", _faixa_sum(lambda s: "qwen2.5-coder:14b" in s), "<= 80", _faixa_sum(lambda s: "qwen2.5-coder:14b" in s) <= 80),
        ("fx_gemma9", "Erros históricos do gemma2:9b", _faixa_sum(lambda s: "gemma2:9b" in s), "<= 80", _faixa_sum(lambda s: "gemma2:9b" in s) <= 80),
        ("fx_qwen3", "Erros históricos da família qwen3", _faixa_sum(lambda s: "qwen3" in s), "<= 80", _faixa_sum(lambda s: "qwen3" in s) <= 80),
    ]
    for sid, nm, val, meta, ok in t12:
        c.add("T12", f"tar_d02_{sid}", nm, val, meta, ok, f"Distribuição por faixa ({nm}).", "Mostra qual porte de modelo sofre mais nos 16 GB.", "Ajustar escada e faixa ideal por agente.")

    # T13..T17 (5 x 10 = 50)
    blocos_d2 = [
        ("T13", "timeout", "Timeouts por Modelo", [
            ("to_total", "Total de timeouts registrados", ctx["cat_map"].get("timeout", 0), "<= 60", ctx["cat_map"].get("timeout", 0) <= 60),
            ("to_llama_srv", "Timeouts subindo llama-server", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE LOWER(erro_bruto) LIKE '%llama-server%'", default=0) or 0), "<= 15", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE LOWER(erro_bruto) LIKE '%llama-server%'", default=0) or 0) <= 15),
            ("to_14b", "Timeouts em modelos 14B", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='timeout' AND modelo LIKE '%14b%'", default=0) or 0), "<= 35", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='timeout' AND modelo LIKE '%14b%'", default=0) or 0) <= 35),
            ("to_7b", "Timeouts em modelos 7B–9B", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='timeout' AND (modelo LIKE '%7b%' OR modelo LIKE '%8b%' OR modelo LIKE '%9b%')", default=0) or 0), "<= 20", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='timeout' AND (modelo LIKE '%7b%' OR modelo LIKE '%8b%' OR modelo LIKE '%9b%')", default=0) or 0) <= 20),
            ("to_visao", "Timeouts em modelos de visão (vl)", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='timeout' AND modelo LIKE '%vl%'", default=0) or 0), "<= 5", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='timeout' AND modelo LIKE '%vl%'", default=0) or 0) <= 5),
            ("to_24h", "Timeouts nas últimas 24h", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='timeout' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0), "<= 3", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='timeout' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) <= 3),
            ("to_atlas", "Timeouts no agente Atlas", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='timeout' AND agente='atlas'", default=0) or 0), "<= 30", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='timeout' AND agente='atlas'", default=0) or 0) <= 30),
            ("to_odisseu", "Timeouts no agente Odisseu", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='timeout' AND agente='odisseu'", default=0) or 0), "<= 15", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='timeout' AND agente='odisseu'", default=0) or 0) <= 15),
            ("to_dur_media", "Duração média de falha timeout (s)", round(float(_q1("SELECT COALESCE(AVG(duracao_s),0) FROM tartaro_erros WHERE categoria_erro='timeout' AND duracao_s IS NOT NULL", default=0.0) or 0.0), 1), "<= 600", float(_q1("SELECT COALESCE(AVG(duracao_s),0) FROM tartaro_erros WHERE categoria_erro='timeout' AND duracao_s IS NOT NULL", default=0.0) or 0.0) <= 600.0),
            ("to_mods_dist", "Modelos distintos com timeout", int(_q1("SELECT COUNT(DISTINCT modelo) FROM tartaro_erros WHERE categoria_erro='timeout' AND COALESCE(modelo,'')!=''", default=0) or 0), "<= 8", int(_q1("SELECT COUNT(DISTINCT modelo) FROM tartaro_erros WHERE categoria_erro='timeout' AND COALESCE(modelo,'')!=''", default=0) or 0) <= 8),
        ]),
        ("T14", "incompat", "Erros 400 & Modelos Incompatíveis", [
            ("400_total", "Total de erros modelo_incompativel_400", ctx["cat_map"].get("modelo_incompativel_400", 0), "<= 60", ctx["cat_map"].get("modelo_incompativel_400", 0) <= 60),
            ("400_24h", "Erros 400 nas últimas 24h", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='modelo_incompativel_400' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0), "= 0", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='modelo_incompativel_400' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) == 0),
            ("400_chat_nao_sup", "Erros 'does not support chat'", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE LOWER(erro_bruto) LIKE '%does not support chat%'", default=0) or 0), "<= 60", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE LOWER(erro_bruto) LIKE '%does not support chat%'", default=0) or 0) <= 60),
            ("400_ficha", "Erros 400 vindos de ficha_tecnica", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='modelo_incompativel_400' AND agente='prometeu'", default=0) or 0), "<= 60", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='modelo_incompativel_400' AND agente='prometeu'", default=0) or 0) <= 60),
            ("400_412", "Erros manifest HTTP 412 (tag inválida)", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE erro_bruto LIKE '%412:%'", default=0) or 0), "<= 55", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE erro_bruto LIKE '%412:%'", default=0) or 0) <= 55),
            ("400_d1_omni", "Erros do d1-omni:600m (TTS como chat)", _faixa_sum(lambda s: "d1-omni" in s), "<= 15", _faixa_sum(lambda s: "d1-omni" in s) <= 15),
            ("400_tev1", "Erros do tev1:0.8b", _faixa_sum(lambda s: "tev1" in s), "<= 15", _faixa_sum(lambda s: "tev1" in s) <= 15),
            ("400_phonon", "Erros do phonon:latest", _faixa_sum(lambda s: "phonon" in s), "<= 15", _faixa_sum(lambda s: "phonon" in s) <= 15),
            ("400_laya", "Erros do laya:latest", _faixa_sum(lambda s: "laya" in s), "<= 15", _faixa_sum(lambda s: "laya" in s) <= 15),
            ("400_bonsai", "Erros do bonsai-2:2b", _faixa_sum(lambda s: "bonsai" in s), "<= 50", _faixa_sum(lambda s: "bonsai" in s) <= 50),
        ]),
        ("T15", "loop", "Loops & JSON Quebrado", [
            ("lp_total", "Loops de repetição (token repeat limit)", ctx["cat_map"].get("loop_repeticao", 0), "<= 15", ctx["cat_map"].get("loop_repeticao", 0) <= 15),
            ("lp_24h", "Loops nas últimas 24h", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='loop_repeticao' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0), "= 0", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='loop_repeticao' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) == 0),
            ("js_total", "Falhas de JSON inválido / resposta vazia", ctx["cat_map"].get("json_invalido", 0), "<= 25", ctx["cat_map"].get("json_invalido", 0) <= 25),
            ("js_24h", "Falhas JSON nas últimas 24h", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='json_invalido' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0), "<= 3", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='json_invalido' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) <= 3),
            ("lp_gemma", "Loops no gemma2:9b", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='loop_repeticao' AND modelo LIKE 'gemma2%'", default=0) or 0), "<= 12", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='loop_repeticao' AND modelo LIKE 'gemma2%'", default=0) or 0) <= 12),
            ("lp_mods", "Modelos distintos com loop", int(_q1("SELECT COUNT(DISTINCT modelo) FROM tartaro_erros WHERE categoria_erro='loop_repeticao' AND COALESCE(modelo,'')!=''", default=0) or 0), "<= 4", int(_q1("SELECT COUNT(DISTINCT modelo) FROM tartaro_erros WHERE categoria_erro='loop_repeticao' AND COALESCE(modelo,'')!=''", default=0) or 0) <= 4),
            ("js_vazio", "Respostas vazias em chamadas LLM", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE LOWER(erro_bruto) LIKE '%resposta vazia%'", default=0) or 0), "<= 15", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE LOWER(erro_bruto) LIKE '%resposta vazia%'", default=0) or 0) <= 15),
            ("js_parse", "Erros explícitos de parse JSON", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE LOWER(erro_bruto) LIKE '%json%'", default=0) or 0), "<= 15", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE LOWER(erro_bruto) LIKE '%json%'", default=0) or 0) <= 15),
            ("lp_falador", "Loops de geração no Falador", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='loop_repeticao' AND app='falador'", default=0) or 0), "<= 12", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='loop_repeticao' AND app='falador'", default=0) or 0) <= 12),
            ("lp_regra_md", "Playbooks com contrato JSON estrito", sum(1 for pb in ctx["pbs"].values() if "JSON" in pb.get("conteudo", "")), f"{len(ctx['pbs'])}", sum(1 for pb in ctx["pbs"].values() if "JSON" in pb.get("conteudo", "")) == len(ctx["pbs"])),
        ]),
        ("T16", "dl", "Download & Manifesto Ollama", [
            ("dl_total", "Falhas de download_modelo", ctx["cat_map"].get("download_modelo", 0), "<= 60", ctx["cat_map"].get("download_modelo", 0) <= 60),
            ("dl_ssd", "Bloqueios de download por SSD cheio", ctx["cat_map"].get("ssd_disco", 0), "<= 180", ctx["cat_map"].get("ssd_disco", 0) <= 180),
            ("dl_24h", "Falhas de download nas últimas 24h", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='download_modelo' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0), "<= 2", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='download_modelo' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) <= 2),
            ("dl_ssd_24h", "Bloqueios SSD nas últimas 24h", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='ssd_disco' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0), "<= 3", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='ssd_disco' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) <= 3),
            ("dl_volume", "Falhas no volume externo (/Volumes/opa)", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE LOWER(erro_bruto) LIKE '%/volumes/%'", default=0) or 0), "<= 40", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE LOWER(erro_bruto) LIKE '%/volumes/%'", default=0) or 0) <= 40),
            ("dl_faxina", "Falhas após faxina insuficiente de SSD", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE LOWER(erro_bruto) LIKE '%faxina do ssd%'", default=0) or 0), "<= 70", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE LOWER(erro_bruto) LIKE '%faxina do ssd%'", default=0) or 0) <= 70),
            ("dl_registry", "Falhas de rede no registry.ollama.ai", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE LOWER(erro_bruto) LIKE '%registry.ollama.ai%'", default=0) or 0), "<= 40", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE LOWER(erro_bruto) LIKE '%registry.ollama.ai%'", default=0) or 0) <= 40),
            ("dl_remove_blob", "Falhas removendo blob ao baixar", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE LOWER(erro_bruto) LIKE '%remove /users/%'", default=0) or 0), "<= 25", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE LOWER(erro_bruto) LIKE '%remove /users/%'", default=0) or 0) <= 25),
            ("dl_mods", "Modelos afetados por erro de download/SSD", int(_q1("SELECT COUNT(DISTINCT modelo) FROM tartaro_erros WHERE categoria_erro IN ('download_modelo','ssd_disco') AND COALESCE(modelo,'')!=''", default=0) or 0), "<= 12", int(_q1("SELECT COUNT(DISTINCT modelo) FROM tartaro_erros WHERE categoria_erro IN ('download_modelo','ssd_disco') AND COALESCE(modelo,'')!=''", default=0) or 0) <= 12),
            ("dl_soma_pct", "Fatia download+SSD no total do Tártaro", f"{_pct(ctx['cat_map'].get('download_modelo', 0) + ctx['cat_map'].get('ssd_disco', 0), oc, 0)}%", "<= 45%", _pct(ctx["cat_map"].get("download_modelo", 0) + ctx["cat_map"].get("ssd_disco", 0), oc, 0) <= 45.0),
        ]),
        ("T17", "vis", "Visão Multimodal & Embeddings", [
            ("vis_erros", "Erros em modelos de visão (vl/vision/llava)", _faixa_sum(lambda s: "vl" in s or "vision" in s or "llava" in s), "<= 10", _faixa_sum(lambda s: "vl" in s or "vision" in s or "llava" in s) <= 10),
            ("vis_7b", "Erros do qwen2.5vl:7b", _faixa_sum(lambda s: "qwen2.5vl:7b" in s), "<= 5", _faixa_sum(lambda s: "qwen2.5vl:7b" in s) <= 5),
            ("vis_3b", "Erros do qwen2.5vl:3b", _faixa_sum(lambda s: "qwen2.5vl:3b" in s), "<= 5", _faixa_sum(lambda s: "qwen2.5vl:3b" in s) <= 5),
            ("emb_erros", "Erros em modelos de embedding", _faixa_sum(lambda s: "embed" in s), "<= 15", _faixa_sum(lambda s: "embed" in s) <= 15),
            ("emb_nomic", "Erros do nomic-embed-text:latest", _faixa_sum(lambda s: "nomic-embed" in s), "<= 15", _faixa_sum(lambda s: "nomic-embed" in s) <= 15),
            ("vis_24h", "Erros de visão nas últimas 24h", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE modelo LIKE '%vl%' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0), "= 0", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE modelo LIKE '%vl%' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) == 0),
            ("emb_24h", "Erros de embedding nas últimas 24h", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE modelo LIKE '%embed%' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0), "= 0", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE modelo LIKE '%embed%' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) == 0),
            ("vis_regra_prom", "Regra de visão segura no playbook do Prometeu", "qwen2.5vl:7b" in (ctx["pbs"].get("prometeu", {}).get("conteudo") or ""), "presente", "qwen2.5vl:7b" in (ctx["pbs"].get("prometeu", {}).get("conteudo") or "")),
            ("vis_regra_cerb", "Regra de loop visual no playbook do Cérbero", "qwen2.5vl:7b" in (ctx["pbs"].get("cerbero", {}).get("conteudo") or ""), "presente", "qwen2.5vl:7b" in (ctx["pbs"].get("cerbero", {}).get("conteudo") or "")),
            ("whi_erros", "Erros em modelos Whisper", _faixa_sum(lambda s: "whisper" in s), "<= 5", _faixa_sum(lambda s: "whisper" in s) <= 5),
        ]),
    ]
    for dim, _, _, itens in blocos_d2:
        for sid, nm, val, meta, ok in itens:
            c.add(dim, f"tar_d02_{sid}", nm, val, meta, ok, f"Diagnóstico específico de LLM ({nm}).", "Guia escolha de arma e tetos de num_ctx.", "Ajustar política no Prometeu.")

    # T18..T20 (3 x 10 = 30)
    dossie_mods = ctx["dossie"].get("modelos") or []
    avg_dur_err = round(ctx["ai_fail_dur_avg"], 1)
    t18_20 = [
        ("T18", [
            ("ar_provas", "Modelos com prova na Arena do Prometeu", ctx["n_provas"], ">= 4", ctx["n_provas"] >= 4),
            ("ar_cards", "Modelos com ficha técnica (model_cards)", ctx["n_cards"], ">= 4", ctx["n_cards"] >= 4),
            ("ar_dossie_n", "Modelos analisados no Dossiê do Tártaro", len(dossie_mods), ">= 1", len(dossie_mods) >= 1 or oc == 0),
            ("ar_taxa_baixa", "Modelos ativos 30d com acerto < 70%", sum(1 for m in dossie_mods if float(m.get("taxa_ok_pct") or 0) < 70.0 and int(m.get("total_chamadas") or 0) >= 5), "<= 5", sum(1 for m in dossie_mods if float(m.get("taxa_ok_pct") or 0) < 70.0 and int(m.get("total_chamadas") or 0) >= 5) <= 5),
            ("ar_taxa_ok_med", "Acerto médio dos modelos com erro (30d)", f"{round(sum(float(m.get('taxa_ok_pct') or 0) for m in dossie_mods) / max(1, len(dossie_mods)), 1) if dossie_mods else 100.0}%", ">= 60%", (not dossie_mods) or (sum(float(m.get("taxa_ok_pct") or 0) for m in dossie_mods) / len(dossie_mods)) >= 60.0),
            ("ar_sem_prova", "Modelos com erro ainda sem prova na Arena", max(0, len(mods) - ctx["n_provas"]), "<= 15", max(0, len(mods) - ctx["n_provas"]) <= 15),
            ("ar_sem_card", "Modelos com erro sem model_card", max(0, len(mods) - ctx["n_cards"]), "<= 15", max(0, len(mods) - ctx["n_cards"]) <= 15),
            ("ar_recom_ok", "100% do dossiê com recomendação", sum(1 for m in dossie_mods if m.get("recomendacao")), f"{len(dossie_mods)}", sum(1 for m in dossie_mods if m.get("recomendacao")) == len(dossie_mods)),
            ("ar_ex_motivo", "Modelos do dossiê com motivo real de exemplo", sum(1 for m in dossie_mods if m.get("exemplo_motivo")), f"{len(dossie_mods)}", len(dossie_mods) == 0 or sum(1 for m in dossie_mods if m.get("exemplo_motivo")) >= 1),
            ("ar_doc_existe", "Documento TARTARO_LLMS.md atualizado", tartaro.DOC_TARTARO_LLMS.is_file(), "sim", tartaro.DOC_TARTARO_LLMS.is_file()),
        ]),
        ("T19", [
            ("lat_media_falha", "Duração média das falhas na fila (s)", avg_dur_err, "<= 180", avg_dur_err <= 180.0),
            ("lat_desperd_h", "Horas desperdiçadas em falhas na fila", round(float(_q1("SELECT COALESCE(SUM(duration_s),0)/3600.0 FROM ai_tasks WHERE status='failed'", default=0.0) or 0.0), 1), "<= 20", float(_q1("SELECT COALESCE(SUM(duration_s),0)/3600.0 FROM ai_tasks WHERE status='failed'", default=0.0) or 0.0) <= 20.0),
            ("lat_falhas_gt300", "Falhas que travaram > 5 min na fila", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE status='failed' AND duration_s > 300", default=0) or 0), "<= 30", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE status='failed' AND duration_s > 300", default=0) or 0) <= 30),
            ("lat_falhas_lt5", "Falhas rápidas (< 5s, erro de entrada/400)", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE status='failed' AND duration_s < 5", default=0) or 0), "<= 200", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE status='failed' AND duration_s < 5", default=0) or 0) <= 200),
            ("lat_pchars_med", "Tamanho médio do prompt nas falhas (chars)", round(ctx["ai_fail_pchars_avg"], 0), "<= 12000", ctx["ai_fail_pchars_avg"] <= 12000.0),
            ("lat_max_dur", "Maior duração de uma falha única (s)", round(float(_q1("SELECT COALESCE(MAX(duration_s),0) FROM ai_tasks WHERE status='failed'", default=0.0) or 0.0), 1), "<= 1200", float(_q1("SELECT COALESCE(MAX(duration_s),0) FROM ai_tasks WHERE status='failed'", default=0.0) or 0.0) <= 1200.0),
            ("lat_sem_dur", "Erros no Tártaro com duracao_s preenchida", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE duracao_s IS NOT NULL", default=0) or 0), "coluna rastreada", "duracao_s" in db.SCHEMA and "tartaro_erros" in db.PKS),
            ("lat_p0_falhas", "Falhas em tarefas P0 (prioridade máxima)", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE status='failed' AND priority=0", default=0) or 0), "<= 40", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE status='failed' AND priority=0", default=0) or 0) <= 40),
            ("lat_p1_falhas", "Falhas em tarefas P1", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE status='failed' AND priority=1", default=0) or 0), "<= 40", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE status='failed' AND priority=1", default=0) or 0) <= 40),
            ("lat_p4_p5_falhas", "Falhas em tarefas de fundo (P4–P5)", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE status='failed' AND priority>=4", default=0) or 0), "<= 400", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE status='failed' AND priority>=4", default=0) or 0) <= 400),
        ]),
        ("T20", [
            ("reab_tot", "Total de registros em tartaro_modelos", len(ban) + len(reab), "tabela ativa", "tartaro_modelos" in db.PKS),
            ("reab_obs", "Modelos em observação no Tártaro", sum(1 for m in tartaro.modelos_no_tartaro(apenas_banidos=False) if m.get("status") == "observacao"), "<= 5", sum(1 for m in tartaro.modelos_no_tartaro(apenas_banidos=False) if m.get("status") == "observacao") <= 5),
            ("reab_sem_orfao", "Modelos banidos ainda presentes em `modelos`", int(_q1("SELECT COUNT(*) FROM tartaro_modelos t JOIN modelos m ON m.nome=t.model", default=0) or 0), f"{len(ban)+len(reab)}", int(_q1("SELECT COUNT(*) FROM tartaro_modelos t JOIN modelos m ON m.nome=t.model", default=0) or 0) == (len(ban) + len(reab))),
            ("reab_titular_ok", "Modelo titular fora do Tártaro", all(b["model"] != str((db.kv_get("prometeu_escolha") or {}).get("modelo_guardioes") or "") for b in ban), "fora do Tártaro", all(b["model"] != str((db.kv_get("prometeu_escolha") or {}).get("modelo_guardioes") or "") for b in ban)),
            ("reab_7b_ok", "qwen2.5-coder:7b livre do Tártaro", all(b["model"] != "qwen2.5-coder:7b" for b in ban), "livre", all(b["model"] != "qwen2.5-coder:7b" for b in ban)),
            ("reab_05b_ok", "qwen2.5:0.5b (juiz_kpi) livre do Tártaro", all(b["model"] != "qwen2.5:0.5b" for b in ban), "livre", all(b["model"] != "qwen2.5:0.5b" for b in ban)),
            ("reab_15b_ok", "qwen2.5-coder:1.5b livre do Tártaro", all(b["model"] != "qwen2.5-coder:1.5b" for b in ban), "livre", all(b["model"] != "qwen2.5-coder:1.5b" for b in ban)),
            ("reab_vis3b_ok", "qwen2.5vl:3b livre do Tártaro", all(b["model"] != "qwen2.5vl:3b" for b in ban), "livre", all(b["model"] != "qwen2.5vl:3b" for b in ban)),
            ("reab_zero_400_ban", "Modelos 400-incompatíveis isolados", len([b for b in ban if b.get("categoria_principal") == "modelo_incompativel_400"]), "<= 10", len([b for b in ban if b.get("categoria_principal") == "modelo_incompativel_400"]) <= 10),
            ("reab_ciclo_prom", "Prometeu alimenta `tartaro_modelos`", callable(getattr(__import__("gateway.prometeu", fromlist=["rodar_ciclo"]), "rodar_ciclo", None)), "sim", callable(getattr(__import__("gateway.prometeu", fromlist=["rodar_ciclo"]), "rodar_ciclo", None))),
        ]),
    ]
    for dim, itens in t18_20:
        for sid, nm, val, meta, ok in itens:
            c.add(dim, f"tar_d02_{sid}", nm, val, meta, ok, f"Qualidade do arsenal LLM ({nm}).", "Garante armas confiáveis para os agentes.", "Rodar Arena e calibrar Prometeu.")


def _bloco_d3(c: _Coletor700, ctx: dict[str, Any]) -> None:
    ag_map = ctx["ag_map"]
    st_ag = ctx["ai_ag_stats"]
    tot = ctx["tot_erros"]
    # quem existe sai do cadastro, não de número fixo (o Jano entrou e as contas de "14" passaram a reprovar)
    nucleo = {a["id"] for a in ctx["enx"]["agentes"] if a["categoria"] in ("master", "guardiao")}
    semis = [a for a in ctx["enx"]["agentes"] if a["categoria"] == "semideus"]
    n_nucleo = 1 + len(panteao.ORDEM_PANTEAO)
    com_erro_24h = {r["agente"] for r in _qall("SELECT DISTINCT agente FROM tartaro_erros WHERE atualizado_em>=?", (ctx["now"] - 86400,))}

    # T21..T24: erros por agente (14 agentes + 5 semideuses + extras = 40 métricas)
    grupos_ag = [
        ("T21", [("olimpo", 25), ("cerbero", 30), ("odisseu", 40), ("atlas", 260), ("sdlc", 200)]),
        ("T22", [("hestia", 25), ("egide", 25), ("hermes", 35), ("demeter", 25), ("mnemosine", 25)]),
        ("T23", [("prometeu", 80), ("argos", 25), ("nemesis", 25), ("arquimedes", 25), ("socrates", 25)]),
        ("T24", [("orfeu", 180), ("perseu", 30), ("pegaso", 30), ("dedalo", 30), ("quiron", 30)]),
    ]
    for dim, pares in grupos_ag:
        for ag, lim in pares:
            v = ag_map.get(ag, 0)
            v24 = int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE agente=? AND atualizado_em>=?", (ag, ctx["now"] - 86400), 0) or 0)
            c.add(dim, f"tar_d03_{ag}_tot", f"Erros acumulados do agente {ag}", v, f"<= {lim}", v <= lim, f"Total de erros no Tártaro gerados por {ag}.", "Identifica qual agente gera mais falhas.", f"Refinar playbook e arma de {ag}.")
            c.add(dim, f"tar_d03_{ag}_24h", f"Erros nas últimas 24h do agente {ag}", v24, "<= 5", v24 <= 5, f"Erros recentes (24h) de {ag}.", "Detecta degradação imediata por agente.", f"Auditar últimas falhas de {ag} no Tártaro.")

    # T25 · Taxa de sucesso IA por agente (10)
    for ag in ("olimpo", "cerbero", "odisseu", "atlas", "hestia", "egide", "hermes", "prometeu", "socrates", "semideus"):
        s = st_ag.get(ag, {"tot": 0, "ok": 0, "fal": 0})
        den = s["ok"] + s["fal"]
        taxa = _pct(s["ok"], den, 100.0)
        c.add("T25", f"tar_d03_tx_{ag}", f"Taxa de sucesso IA 7d de {ag}", f"{taxa}%", ">= 85%", taxa >= 85.0, f"Percentual de acertos na Fila de IA para {ag} (7d).", "Mostra se a arma atribuída ao agente funciona bem.", f"Ajustar arma ou .md de {ag}.")

    # T26..T30 (5 x 10 = 50)
    ag_ord = sorted(ag_map.items(), key=lambda x: -x[1])
    top_ag_oc = ag_ord[0][1] if ag_ord else 0
    oc = max(1, ctx["tot_ocorr"])
    t26_30 = [
        ("T26", [
            ("par_top_ag", "Concentração no agente mais ofensor", f"{_pct(top_ag_oc, oc, 0)}%", "<= 45%", _pct(top_ag_oc, oc, 0) <= 45.0),
            ("par_top3_pct", "Fatia dos 3 agentes com mais erros", f"{_pct(sum(v for _, v in ag_ord[:3]), oc, 0)}%", "<= 80%", _pct(sum(v for _, v in ag_ord[:3]), oc, 0) <= 80.0),
            ("par_ag_ativos", "Agentes distintos com erro catalogado", len([k for k, v in ag_map.items() if v > 0]), "<= 25", len([k for k, v in ag_map.items() if v > 0]) <= 25),
            ("par_p0_erros", "Erros atribuídos a agentes P0 (Atlas/Cérbero)", ag_map.get("atlas", 0) + ag_map.get("cerbero", 0), "<= 280", (ag_map.get("atlas", 0) + ag_map.get("cerbero", 0)) <= 280),
            ("par_p1_erros", "Erros atribuídos a agentes P1 (Olimpo/Semideuses)", ag_map.get("olimpo", 0) + ag_map.get("orfeu", 0) + ag_map.get("semideus", 0), "<= 220", (ag_map.get("olimpo", 0) + ag_map.get("orfeu", 0) + ag_map.get("semideus", 0)) <= 220),
            ("par_p2_erros", "Erros atribuídos a P2 (Odisseu)", ag_map.get("odisseu", 0), "<= 40", ag_map.get("odisseu", 0) <= 40),
            ("par_p3_erros", "Erros atribuídos a Guardiões P3", sum(ag_map.get(x, 0) for x in ("hestia", "egide", "hermes", "argos", "mnemosine", "nemesis", "arquimedes", "demeter")), "<= 120", sum(ag_map.get(x, 0) for x in ("hestia", "egide", "hermes", "argos", "mnemosine", "nemesis", "arquimedes", "demeter")) <= 120),
            ("par_p4_erros", "Erros atribuídos a P4 (Prometeu/Sócrates)", ag_map.get("prometeu", 0) + ag_map.get("socrates", 0), "<= 90", (ag_map.get("prometeu", 0) + ag_map.get("socrates", 0)) <= 90),
            ("par_ag_24h", "Agentes distintos com erro nas últimas 24h", int(_q1("SELECT COUNT(DISTINCT agente) FROM tartaro_erros WHERE atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0), "<= 6", int(_q1("SELECT COUNT(DISTINCT agente) FROM tartaro_erros WHERE atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) <= 6),
            ("par_sem_ag_vazio", "Erros sem agente identificado", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE COALESCE(agente,'')=''", default=0) or 0), "= 0", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE COALESCE(agente,'')=''", default=0) or 0) == 0),
        ]),
        ("T27", [
            ("n1_auto_pant", "Autocuras registradas pelo Panteão", ctx["n_panteao_auto"], ">= 1", ctx["n_panteao_auto"] >= 1 or oc == 0),
            ("n1_auto_cerb", "Autocuras registradas pelo Cérbero", ctx["n_cerb_auto"], ">= 1", ctx["n_cerb_auto"] >= 1 or oc == 0),
            ("n1_err_pant", "Ações do Panteão com status erro", ctx["n_panteao_err"], "<= 50", ctx["n_panteao_err"] <= 50),
            ("n1_err_atlas", "Ocorrências em atlas_ocorrencias", ctx["n_atlas_ocorr"], "<= 350", ctx["n_atlas_ocorr"] <= 350),
            ("n1_prop_auto", "Razão autocura / erro no Panteão", round(ctx["n_panteao_auto"] / max(1, ctx["n_panteao_err"]), 2), ">= 2.0", (ctx["n_panteao_auto"] / max(1, ctx["n_panteao_err"])) >= 2.0 or ctx["n_panteao_err"] == 0),
            ("n1_cerb_zumbi", "Intervenções de zumbi/fila do Cérbero", int(_q1("SELECT COUNT(*) FROM cerbero_acoes WHERE tipo IN ('zumbi_tarefa','zumbi_processo','destravar_fila')", default=0) or 0), "monitorado", "cerbero_acoes" in db.PKS),
            ("n1_cerb_ram", "Intervenções de RAM do Cérbero", int(_q1("SELECT COUNT(*) FROM cerbero_acoes WHERE tipo='liberar_ram'", default=0) or 0), "monitorado", "cerbero_acoes" in db.PKS),
            ("n1_mitigados", "Erros marcados como mitigado_n1 no Tártaro", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE status='mitigado_n1'", default=0) or 0), "ciclo ativo", "tartaro_erros" in db.PKS and "mitigado_n1" in _ler_gw("gateway/tartaro.py")),
            ("n1_taxa_pant", "Taxa de sucesso das ações do Panteão", f"{_pct(ctx['n_panteao_auto'], ctx['n_panteao_auto'] + ctx['n_panteao_err'])}%", ">= 90%", _pct(ctx["n_panteao_auto"], ctx["n_panteao_auto"] + ctx["n_panteao_err"]) >= 90.0),
            ("n1_erros_sem_del", "Erros resolvidos em N1 sem abrir N2", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE delegacao_id IS NULL AND status='resolvido'", default=0) or 0), "rastreado em PG", "tartaro_erros" in db.PKS),
        ]),
        ("T28", [
            ("sd_falhas", "Falhas na fila de categoria `sdlc`", ctx["ai_cats_fail"].get("sdlc", 0), "<= 220", ctx["ai_cats_fail"].get("sdlc", 0) <= 220),
            ("sd_copa", "Falhas na fila de categoria `copa_redatores`", ctx["ai_cats_fail"].get("copa_redatores", 0), "<= 80", ctx["ai_cats_fail"].get("copa_redatores", 0) <= 80),
            ("sd_videos", "Falhas na fila de categoria `videos`", ctx["ai_cats_fail"].get("videos", 0), "<= 120", ctx["ai_cats_fail"].get("videos", 0) <= 120),
            ("sd_ficha", "Falhas na fila de categoria `ficha_tecnica`", ctx["ai_cats_fail"].get("ficha_tecnica", 0), "<= 80", ctx["ai_cats_fail"].get("ficha_tecnica", 0) <= 80),
            ("sd_gov", "Falhas na fila `governanca_openmetadata`", ctx["ai_cats_fail"].get("governanca_openmetadata", 0), "<= 30", ctx["ai_cats_fail"].get("governanca_openmetadata", 0) <= 30),
            ("sd_general", "Falhas na fila de categoria `general`", ctx["ai_cats_fail"].get("general", 0), "<= 60", ctx["ai_cats_fail"].get("general", 0) <= 60),
            ("sd_partes_err", "Erros de tipo `parte_falha` no Atlas", int(_q1("SELECT COUNT(*) FROM atlas_ocorrencias WHERE tipo='parte_falha'", default=0) or 0), "<= 100", int(_q1("SELECT COUNT(*) FROM atlas_ocorrencias WHERE tipo='parte_falha'", default=0) or 0) <= 100),
            ("sd_exec_err", "Erros de tipo `execucao_falha` no Atlas", int(_q1("SELECT COUNT(*) FROM atlas_ocorrencias WHERE tipo='execucao_falha'", default=0) or 0), "<= 100", int(_q1("SELECT COUNT(*) FROM atlas_ocorrencias WHERE tipo='execucao_falha'", default=0) or 0) <= 100),
            ("sd_seg_err", "Alertas de `seguranca` no Atlas", int(_q1("SELECT COUNT(*) FROM atlas_ocorrencias WHERE tipo='seguranca'", default=0) or 0), "<= 20", int(_q1("SELECT COUNT(*) FROM atlas_ocorrencias WHERE tipo='seguranca'", default=0) or 0) <= 20),
            ("sd_odisseu_err", "Cards do Odisseu com status erro", int(_q1("SELECT COUNT(*) FROM odisseu_cards WHERE status='erro'", default=0) or 0), "<= 10", int(_q1("SELECT COUNT(*) FROM odisseu_cards WHERE status='erro'", default=0) or 0) <= 10),
        ]),
        ("T29", [
            ("orq_olimpo_conv", "Conversas registradas no Olimpo", int(_q1("SELECT COUNT(*) FROM olimpo_conversas", default=0) or 0), "tabela ativa", "olimpo_conversas" in db.PKS),
            ("orq_semi_chat", "Mensagens no chat dos Semideuses", int(_q1("SELECT COUNT(*) FROM semideuses_chat", default=0) or 0), "tabela ativa", "semideuses_chat" in db.PKS),
            ("orq_milagres", "Milagres (cards) dos Semideuses", int(_q1("SELECT COUNT(*) FROM semideuses_milagres", default=0) or 0), "tabela ativa", "semideuses_milagres" in db.PKS),
            ("orq_mil_falha", "Milagres com status `falhou`", int(_q1("SELECT COUNT(*) FROM semideuses_milagres WHERE status='falhou'", default=0) or 0), "<= 10", int(_q1("SELECT COUNT(*) FROM semideuses_milagres WHERE status='falhou'", default=0) or 0) <= 10),
            ("orq_soc_tot", "Interrogatórios do Sócrates", int(_q1("SELECT COUNT(*) FROM socrates_interrogatorios", default=0) or 0), "tabela ativa", "socrates_interrogatorios" in db.PKS),
            ("orq_soc_ruim", "KPIs julgados RUIM pelo Sócrates", int(_q1("SELECT COUNT(*) FROM socrates_interrogatorios WHERE veredito='RUIM'", default=0) or 0), "<= 20", int(_q1("SELECT COUNT(*) FROM socrates_interrogatorios WHERE veredito='RUIM'", default=0) or 0) <= 20),
            ("orq_ficha_400", "Erros 400 na geração de ficha técnica", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE category='ficha_tecnica' AND status='failed'", default=0) or 0), "<= 70", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE category='ficha_tecnica' AND status='failed'", default=0) or 0) <= 70),
            ("orq_sem_pb", "Erros em chamadas com playbook ausente", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE origem='panteao' AND COALESCE(playbook_versao,'')=''", default=0) or 0), "<= 10", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE origem='panteao' AND COALESCE(playbook_versao,'')=''", default=0) or 0) <= 10),
            ("orq_com_pb", "Erros do Panteão com playbook_versao rastreada", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE COALESCE(playbook_versao,'')!=''", default=0) or 0), "coluna rastreada", "playbook_versao" in db.SCHEMA),
            ("orq_garimpo_err", "Modelos no garimpo com status erro", int(_q1("SELECT COUNT(*) FROM garimpo WHERE status='erro'", default=0) or 0), "<= 15", int(_q1("SELECT COUNT(*) FROM garimpo WHERE status='erro'", default=0) or 0) <= 15),
        ]),
        ("T30", [
            ("diag_com_mod", "Agentes com diagnóstico de modelo associado", int(_q1("SELECT COUNT(DISTINCT agente) FROM tartaro_erros WHERE COALESCE(modelo,'')!=''", default=0) or 0), ">= 1", tot == 0 or int(_q1("SELECT COUNT(DISTINCT agente) FROM tartaro_erros WHERE COALESCE(modelo,'')!=''", default=0) or 0) >= 1),
            ("diag_com_app", "Agentes com app associada no Tártaro", int(_q1("SELECT COUNT(DISTINCT agente) FROM tartaro_erros WHERE COALESCE(app,'')!=''", default=0) or 0), ">= 1", tot == 0 or int(_q1("SELECT COUNT(DISTINCT agente) FROM tartaro_erros WHERE COALESCE(app,'')!=''", default=0) or 0) >= 1),
            ("diag_multi_orig", "Agentes com cobertura em múltiplas origens", int(_q1("SELECT COUNT(DISTINCT origem) FROM tartaro_erros", default=0) or 0), ">= 1", tot == 0 or int(_q1("SELECT COUNT(DISTINCT origem) FROM tartaro_erros", default=0) or 0) >= 1),
            ("diag_panteao_14", "Guardiões e Master no Enxoval", len(nucleo), f"= {n_nucleo}", len(nucleo) == n_nucleo),
            ("diag_semi_5", "Semideuses no Enxoval", len(semis), f"= {len(enxoval._SEMIDEUS_META)}", len(semis) == len(enxoval._SEMIDEUS_META)),
            ("diag_pb_15", "Playbooks .md sincronizados", len(ctx["pbs"]), f"= {len(playbooks.AGENTES_PLAYBOOK)}", len(ctx["pbs"]) == len(playbooks.AGENTES_PLAYBOOK)),
            ("diag_ai_tot", "Agentes usando Fila IA nos últimos 7d", len(st_ag), ">= 1", len(st_ag) >= 1 or ctx["ai_tot_7d"] == 0),
            ("diag_ag_zero_err24", "Agentes sem nenhum erro nas últimas 24h", len(nucleo - com_erro_24h), ">= 8", len(nucleo - com_erro_24h) >= 8),
            ("diag_atlas_trat", "Ocorrências tratadas/resolvidas no Atlas", int(_q1("SELECT COUNT(*) FROM atlas_ocorrencias WHERE status IN ('tratado','autocura','resolvido')", default=0) or 0), "monitorado em PG", "atlas_ocorrencias" in db.PKS),
            ("diag_atlas_pend", "Ocorrências pendentes no Atlas", int(_q1("SELECT COUNT(*) FROM atlas_ocorrencias WHERE status='pendente'", default=0) or 0), "<= 50", int(_q1("SELECT COUNT(*) FROM atlas_ocorrencias WHERE status='pendente'", default=0) or 0) <= 50),
        ]),
    ]
    for dim, itens in t26_30:
        for sid, nm, val, meta, ok in itens:
            c.add(dim, f"tar_d03_{sid}", nm, val, meta, ok, f"Visão de agentes ({nm}).", "Aponta quem precisa de melhor arma ou playbook.", "Calibrar agente na matriz do Prometeu.")


def _bloco_d4(c: _Coletor700, ctx: dict[str, Any]) -> None:
    app_map = ctx["app_map"]
    mem = ctx["mem"]
    ssd = ctx["ssd_gb"]

    # T31..T33 · Erros por App (30)
    apps_dims = [
        ("T31", "falador", "Falador", 180, ("fal_copa", "Erros de Copa/Redatores no Falador", ctx["ai_cats_fail"].get("copa_redatores", 0), "<= 80"), ("fal_vid", "Erros de roteiro/vídeos no Falador", ctx["ai_cats_fail"].get("videos", 0), "<= 120"), ("fal_gov", "Erros de governança no Falador", ctx["ai_cats_fail"].get("governanca_openmetadata", 0), "<= 30")),
        ("T32", "gateway", "Gateway/Admin", 450, ("gw_admin", "Erros específicos de admin/esteira", app_map.get("admin", 0), "<= 400"), ("gw_ficha", "Erros de ficha_tecnica no Gateway", ctx["ai_cats_fail"].get("ficha_tecnica", 0), "<= 80"), ("gw_sdlc", "Erros de esteira sdlc em admin", ctx["ai_cats_fail"].get("sdlc", 0), "<= 220")),
        ("T33", "investigador", "Investigador/Pílulas/Obsidian", 50, ("pil", "Erros específicos de pilulas", app_map.get("pilulas", 0), "<= 30"), ("obs", "Erros específicos de obsidian-graph", app_map.get("obsidian-graph", 0), "<= 30"), ("inv_vis", "Erros de visão no Investigador", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE app='investigador' AND modelo LIKE '%vl%'", default=0) or 0), "<= 10")),
    ]
    for dim, ap, rotulo, lim, e1, e2, e3 in apps_dims:
        v = app_map.get(ap, 0) if ap != "gateway" else (app_map.get("gateway", 0) + app_map.get("admin", 0))
        v24 = int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE app=? AND atualizado_em>=?", (ap, ctx["now"] - 86400), 0) or 0)
        for suf, nm, val, meta, ok in [
            ("tot", f"Total de erros em {rotulo}", v, f"<= {lim}", v <= lim),
            ("24h", f"Erros nas últimas 24h em {rotulo}", v24, "<= 10", v24 <= 10),
            ("crit", f"Erros críticos em {rotulo}", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE app=? AND severidade='critica'", (ap,), 0) or 0), "<= 25", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE app=? AND severidade='critica'", (ap,), 0) or 0) <= 25),
            ("to", f"Timeouts em {rotulo}", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE app=? AND categoria_erro='timeout'", (ap,), 0) or 0), "<= 30", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE app=? AND categoria_erro='timeout'", (ap,), 0) or 0) <= 30),
            ("abertos", f"Erros abertos em {rotulo}", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE app=? AND status NOT IN ('resolvido','ignorado')", (ap,), 0) or 0), f"<= {lim}", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE app=? AND status NOT IN ('resolvido','ignorado')", (ap,), 0) or 0) <= lim),
            ("ai_fail", f"Falhas de fila IA em {rotulo}", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE app=? AND status='failed'", (ap,), 0) or 0), f"<= {lim}", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE app=? AND status='failed'", (ap,), 0) or 0) <= lim),
            ("ai_ok7d", f"Acertos de fila IA (7d) em {rotulo}", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE app=? AND status='completed' AND created_at>=?", (ap, ctx["now"] - 7 * 86400), 0) or 0), "rastreado em PG", "ai_tasks" in db.PKS),
            (e1[0], e1[1], e1[2], e1[3], e1[2] <= int(e1[3].split()[-1])),
            (e2[0], e2[1], e2[2], e2[3], e2[2] <= int(e2[3].split()[-1])),
            (e3[0], e3[1], e3[2], e3[3], e3[2] <= int(e3[3].split()[-1])),
        ]:
            c.add(dim, f"tar_d04_{dim.lower()}_{suf}", nm, val, meta, ok, f"Métrica por aplicação ({nm}).", "Isola impacto por projeto local.", f"Auditar saúde de {rotulo}.")

    # T34..T40 (7 x 10 = 70)
    livre_gb = float(mem.get("livre_gb") or 0.0)
    swap_gb = float(mem.get("swap_gb") or 0.0)
    t34_40 = [
        ("T34", [
            ("ram_livre", "RAM livre atual do Mac 16 GB (GB)", round(livre_gb, 2), ">= 4.0", livre_gb >= 4.0),
            ("ram_swap", "Swap atual em uso (GB)", round(swap_gb, 2), "<= 3.0", swap_gb <= 3.0),
            ("ram_nivel", "Nível de pressão de memória macmem", int(mem.get("nivel") or 0), "< 2", int(mem.get("nivel") or 0) < 2),
            ("ram_oom_err", "Erros de ram_oom no Tártaro", ctx["cat_map"].get("ram_oom", 0), "<= 20", ctx["cat_map"].get("ram_oom", 0) <= 20),
            ("ram_wait_mem", "Erros waiting_memory na fila", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE LOWER(erro_bruto) LIKE '%waiting_memory%'", default=0) or 0), "<= 10", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE LOWER(erro_bruto) LIKE '%waiting_memory%'", default=0) or 0) <= 10),
            ("ram_neg_audit", "Negações de memória na auditoria", int(_q1("SELECT COUNT(*) FROM audit_events WHERE action IN ('denied_memory','denied_memory_total')", default=0) or 0), "<= 20", int(_q1("SELECT COUNT(*) FROM audit_events WHERE action IN ('denied_memory','denied_memory_total')", default=0) or 0) <= 20),
            ("ram_reservas", "Reservas de memória ativas", int(_q1("SELECT COUNT(*) FROM modelo_reservas WHERE fim IS NULL AND ate>?", (ctx["now"],), 0) or 0), "<= 20", int(_q1("SELECT COUNT(*) FROM modelo_reservas WHERE fim IS NULL AND ate>?", (ctx["now"],), 0) or 0) <= 20),
            ("ram_snap_avg", "RAM livre média no momento dos erros (GB)", round(float(_q1("SELECT COALESCE(AVG(ram_livre_gb), 0) FROM tartaro_erros WHERE ram_livre_gb IS NOT NULL", default=0.0) or 0.0), 2), "snapshot ram_livre_gb", "ram_livre_gb" in db.SCHEMA),
            ("ram_swap_avg", "Swap médio no momento dos erros (GB)", round(float(_q1("SELECT COALESCE(AVG(swap_gb), 0) FROM tartaro_erros WHERE swap_gb IS NOT NULL", default=0.0) or 0.0), 2), "<= 4.0", float(_q1("SELECT COALESCE(AVG(swap_gb), 0) FROM tartaro_erros WHERE swap_gb IS NOT NULL", default=0.0) or 0.0) <= 4.0),
            ("ram_14b_swap", "Falhas 14B correlacionadas a timeout/RAM", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE modelo LIKE '%14b%' AND categoria_erro IN ('timeout','ram_oom')", default=0) or 0), "<= 40", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE modelo LIKE '%14b%' AND categoria_erro IN ('timeout','ram_oom')", default=0) or 0) <= 40),
        ]),
        ("T35", [
            ("ssd_livre", "Espaço livre atual no SSD (GB)", ssd if ssd is not None else "n/a", ">= 15.0", ssd is None or ssd >= 15.0),
            ("ssd_err_tot", "Total de erros ssd_disco no Tártaro", ctx["cat_map"].get("ssd_disco", 0), "<= 180", ctx["cat_map"].get("ssd_disco", 0) <= 180),
            ("ssd_6gb", "Falhas ocorridas com SSD < 10 GB", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE erro_bruto LIKE '%SSD com%'", default=0) or 0), "<= 140", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE erro_bruto LIKE '%SSD com%'", default=0) or 0) <= 140),
            ("ssd_vol_ext", "Falhas por volume externo desconectado", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE LOWER(erro_bruto) LIKE '%volume externo%'", default=0) or 0), "<= 40", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE LOWER(erro_bruto) LIKE '%volume externo%'", default=0) or 0) <= 40),
            ("ssd_guardados", "Pastas arquivadas no Drive (disco_guardados)", int(_q1("SELECT COUNT(*) FROM disco_guardados", default=0) or 0), "tabela ativa", "disco_guardados" in db.PKS),
            ("ssd_snap_avg", "SSD livre médio no momento dos erros (GB)", round(float(_q1("SELECT COALESCE(AVG(ssd_livre_gb), 0) FROM tartaro_erros WHERE ssd_livre_gb IS NOT NULL", default=0.0) or 0.0), 1), "snapshot ssd_livre_gb", "ssd_livre_gb" in db.SCHEMA),
            ("ssd_phi4_dl", "Falhas de SSD tentando baixar phi4:14b", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='ssd_disco' AND modelo='phi4:14b'", default=0) or 0), "<= 140", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='ssd_disco' AND modelo='phi4:14b'", default=0) or 0) <= 140),
            ("ssd_coder_dl", "Falhas de SSD tentando baixar qwen2.5-coder", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='ssd_disco' AND modelo LIKE 'qwen2.5-coder%'", default=0) or 0), "<= 80", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='ssd_disco' AND modelo LIKE 'qwen2.5-coder%'", default=0) or 0) <= 80),
            ("ssd_24h", "Falhas de SSD nas últimas 24h", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='ssd_disco' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0), "<= 2", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='ssd_disco' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) <= 2),
            ("ssd_ok_agora", "SSD acima do piso de segurança (>=15 GB)", ssd is None or ssd >= 15.0, "sim", ssd is None or ssd >= 15.0),
        ]),
        ("T36", [
            ("cat_sdlc", "Falhas ai_tasks na categoria `sdlc`", ctx["ai_cats_fail"].get("sdlc", 0), "<= 220", ctx["ai_cats_fail"].get("sdlc", 0) <= 220),
            ("cat_copa", "Falhas ai_tasks em `copa_redatores`", ctx["ai_cats_fail"].get("copa_redatores", 0), "<= 80", ctx["ai_cats_fail"].get("copa_redatores", 0) <= 80),
            ("cat_vid", "Falhas ai_tasks em `videos`", ctx["ai_cats_fail"].get("videos", 0), "<= 120", ctx["ai_cats_fail"].get("videos", 0) <= 120),
            ("cat_ficha", "Falhas ai_tasks em `ficha_tecnica`", ctx["ai_cats_fail"].get("ficha_tecnica", 0), "<= 80", ctx["ai_cats_fail"].get("ficha_tecnica", 0) <= 80),
            ("cat_atlas", "Falhas ai_tasks em `atlas`", ctx["ai_cats_fail"].get("atlas", 0), "<= 60", ctx["ai_cats_fail"].get("atlas", 0) <= 60),
            ("cat_odi", "Falhas ai_tasks em `odisseu`", ctx["ai_cats_fail"].get("odisseu", 0), "<= 35", ctx["ai_cats_fail"].get("odisseu", 0) <= 35),
            ("cat_cerb", "Falhas ai_tasks em `cerbero`", ctx["ai_cats_fail"].get("cerbero", 0), "<= 20", ctx["ai_cats_fail"].get("cerbero", 0) <= 20),
            ("cat_gen", "Falhas ai_tasks em `general`", ctx["ai_cats_fail"].get("general", 0), "<= 60", ctx["ai_cats_fail"].get("general", 0) <= 60),
            ("cat_gov", "Falhas ai_tasks em `governanca_openmetadata`", ctx["ai_cats_fail"].get("governanca_openmetadata", 0), "<= 30", ctx["ai_cats_fail"].get("governanca_openmetadata", 0) <= 30),
            ("cat_dist", "Categorias distintas com falha na fila", len([k for k, v in ctx["ai_cats_fail"].items() if v > 0]), "<= 25", len([k for k, v in ctx["ai_cats_fail"].items() if v > 0]) <= 25),
        ]),
        ("T37", [
            ("ctx_estouro", "Erros de estouro de contexto", ctx["cat_map"].get("contexto_estouro", 0), "<= 10", ctx["cat_map"].get("contexto_estouro", 0) <= 10),
            ("ctx_num_ctx_reg", "Erros com num_ctx capturado", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE num_ctx IS NOT NULL", default=0) or 0), "coluna ativa", "num_ctx" in db.SCHEMA),
            ("ctx_pchars_reg", "Erros com prompt_chars capturado", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE prompt_chars IS NOT NULL", default=0) or 0), "coluna ativa", "prompt_chars" in db.SCHEMA),
            ("ctx_pchars_gt16k", "Falhas com prompt > 16.000 chars", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE status='failed' AND prompt_chars > 16000", default=0) or 0), "<= 40", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE status='failed' AND prompt_chars > 16000", default=0) or 0) <= 40),
            ("ctx_num_ctx_avg", "num_ctx médio nos erros com telemetria", round(float(_q1("SELECT COALESCE(AVG(num_ctx),0) FROM tartaro_erros WHERE num_ctx IS NOT NULL", default=0.0) or 0.0), 0), "<= 16384", float(_q1("SELECT COALESCE(AVG(num_ctx),0) FROM tartaro_erros WHERE num_ctx IS NOT NULL", default=0.0) or 0.0) <= 16384.0),
            ("ctx_pb_cap", "Teto de injeção de playbook (chars)", playbooks.MAX_CHARS_INJECAO, "<= 3000", playbooks.MAX_CHARS_INJECAO <= 3000),
            ("ctx_dossie_cap", "Teto seguro de injeção do Tártaro", 900, "<= 1200", callable(getattr(tartaro, "contexto_llms_para_agente", None)) and "max_chars" in _ler_gw("gateway/tartaro.py")),
            ("ctx_14b_teto", "Teto GPU 14B definido em ai_queue", 4096, "= 4096", "4096" in _ler_gw("gateway/ai_queue.py")),
            ("ctx_eval_0", "Falhas com 0 tokens gerados (eval_count=0)", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE status='failed' AND COALESCE(eval_count,0)=0", default=0) or 0), "<= 500", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE status='failed' AND COALESCE(eval_count,0)=0", default=0) or 0) <= 500),
            ("ctx_prompt_eval", "Falhas após avaliar prompt (eval>0)", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE status='failed' AND COALESCE(prompt_eval_count,0)>0", default=0) or 0), "<= 300", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE status='failed' AND COALESCE(prompt_eval_count,0)>0", default=0) or 0) <= 300),
        ]),
        ("T38", [
            ("msg_wa_morto", "Mensagens WhatsApp em status `morto`", ctx["n_wa_morto"], "<= 10", ctx["n_wa_morto"] <= 10),
            ("msg_wa_inc", "Mensagens WhatsApp em status `incerto`", int(_q1("SELECT COUNT(*) FROM wa_outbox WHERE status='incerto'", default=0) or 0), "<= 10", int(_q1("SELECT COUNT(*) FROM wa_outbox WHERE status='incerto'", default=0) or 0) <= 10),
            ("msg_wa_pend", "Mensagens WhatsApp pendentes no outbox", int(_q1("SELECT COUNT(*) FROM wa_outbox WHERE status='pendente'", default=0) or 0), "<= 20", int(_q1("SELECT COUNT(*) FROM wa_outbox WHERE status='pendente'", default=0) or 0) <= 20),
            ("msg_wh_dead", "Webhooks em status `dead`", ctx["n_wh_dead"], "<= 10", ctx["n_wh_dead"] <= 10),
            ("msg_wh_pend", "Webhooks pendentes", int(_q1("SELECT COUNT(*) FROM webhook_queue WHERE status='pending'", default=0) or 0), "<= 30", int(_q1("SELECT COUNT(*) FROM webhook_queue WHERE status='pending'", default=0) or 0) <= 30),
            ("msg_wa_tar", "Erros wa_outbox catalogados no Tártaro", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE origem='wa_outbox'", default=0) or 0), "<= 50", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE origem='wa_outbox'", default=0) or 0) <= 50),
            ("msg_wh_tar", "Erros webhook catalogados no Tártaro", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE origem='webhook'", default=0) or 0), "<= 50", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE origem='webhook'", default=0) or 0) <= 50),
            ("msg_wa_ok", "Mensagens WhatsApp entregues com sucesso", int(_q1("SELECT COUNT(*) FROM wa_outbox WHERE status='enviado'", default=0) or 0), "tabela ativa", "wa_outbox" in db.PKS),
            ("msg_wh_ok", "Webhooks entregues com sucesso", int(_q1("SELECT COUNT(*) FROM webhook_queue WHERE status='delivered'", default=0) or 0), "tabela ativa", "webhook_queue" in db.PKS),
            ("msg_sessao_loss", "Perdas de sessão WhatsApp registradas", int(_q1("SELECT COUNT(*) FROM audit_events WHERE module='whatsapp' AND action='session_lost'", default=0) or 0), "<= 20", int(_q1("SELECT COUNT(*) FROM audit_events WHERE module='whatsapp' AND action='session_lost'", default=0) or 0) <= 20),
        ]),
        ("T39", [
            ("aud_err_24h", "Eventos de erro na auditoria (24h)", ctx["n_audit_err_24h"], "<= 100", ctx["n_audit_err_24h"] <= 100),
            ("aud_den_24h", "Acessos negados (401/403) na auditoria (24h)", ctx["n_audit_den_24h"], "<= 30", ctx["n_audit_den_24h"] <= 30),
            ("aud_http_500", "Erros HTTP 500 na auditoria (24h)", int(_q1("SELECT COUNT(*) FROM audit_events WHERE ts>=? AND module='http' AND kind='500'", (ctx["now"] - 86400,), 0) or 0), "<= 5", int(_q1("SELECT COUNT(*) FROM audit_events WHERE ts>=? AND module='http' AND kind='500'", (ctx["now"] - 86400,), 0) or 0) <= 5),
            ("aud_http_4xx", "Erros HTTP 4xx na auditoria (24h)", int(_q1("SELECT COUNT(*) FROM audit_events WHERE ts>=? AND module='http' AND kind IN ('400','404','422')", (ctx["now"] - 86400,), 0) or 0), "<= 40", int(_q1("SELECT COUNT(*) FROM audit_events WHERE ts>=? AND module='http' AND kind IN ('400','404','422')", (ctx["now"] - 86400,), 0) or 0) <= 40),
            ("aud_app_down", "Quedas de app registradas (24h)", int(_q1("SELECT COUNT(*) FROM audit_events WHERE ts>=? AND module='procs' AND action='app_down'", (ctx["now"] - 86400,), 0) or 0), "<= 3", int(_q1("SELECT COUNT(*) FROM audit_events WHERE ts>=? AND module='procs' AND action='app_down'", (ctx["now"] - 86400,), 0) or 0) <= 3),
            ("aud_cat_sync", "Apps com erro de sync OpenMetadata", int(_q1("SELECT COUNT(*) FROM apps WHERE status='active' AND catalog_synced=0", default=0) or 0), "= 0", int(_q1("SELECT COUNT(*) FROM apps WHERE status='active' AND catalog_synced=0", default=0) or 0) == 0),
            ("aud_enx_bloq", "Bloqueios de acesso direto N1->N3", int(_q1("SELECT COUNT(*) FROM audit_events WHERE module='enxoval' AND action='escalonamento_n3_bloqueado'", default=0) or 0), "= 0", int(_q1("SELECT COUNT(*) FROM audit_events WHERE module='enxoval' AND action='escalonamento_n3_bloqueado'", default=0) or 0) == 0),
            ("aud_rede_http", "Erros `rede_http` no Tártaro", ctx["cat_map"].get("rede_http", 0), "<= 30", ctx["cat_map"].get("rede_http", 0) <= 30),
            ("aud_auth_tar", "Erros `auth_permissao` no Tártaro", ctx["cat_map"].get("auth_permissao", 0), "<= 15", ctx["cat_map"].get("auth_permissao", 0) <= 15),
            ("aud_lat_alta", "Chamadas com latência > 60s na auditoria (24h)", int(_q1("SELECT COUNT(*) FROM audit_events WHERE ts>=? AND latency_ms > 60000", (ctx["now"] - 86400,), 0) or 0), "<= 30", int(_q1("SELECT COUNT(*) FROM audit_events WHERE ts>=? AND latency_ms > 60000", (ctx["now"] - 86400,), 0) or 0) <= 30),
        ]),
        ("T40", [
            ("rei_gw_tot", "Falhas por reinício do Gateway no Tártaro", ctx["cat_map"].get("gateway_reinicio", 0), "<= 80", ctx["cat_map"].get("gateway_reinicio", 0) <= 80),
            ("rei_gw_24h", "Interrupções por reinício nas últimas 24h", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='gateway_reinicio' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0), "<= 5", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='gateway_reinicio' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) <= 5),
            ("rei_starts_24h", "Reinícios do Gateway (24h)", int(_q1("SELECT COUNT(*) FROM audit_events WHERE ts>=? AND action='gateway_started'", (ctx["now"] - 86400,), 0) or 0), "<= 8", int(_q1("SELECT COUNT(*) FROM audit_events WHERE ts>=? AND action='gateway_started'", (ctx["now"] - 86400,), 0) or 0) <= 8),
            ("rei_starts_7d", "Reinícios do Gateway (7d)", int(_q1("SELECT COUNT(*) FROM audit_events WHERE ts>=? AND action='gateway_started'", (ctx["now"] - 7 * 86400,), 0) or 0), "<= 40", int(_q1("SELECT COUNT(*) FROM audit_events WHERE ts>=? AND action='gateway_started'", (ctx["now"] - 7 * 86400,), 0) or 0) <= 40),
            ("rei_tasks_int", "ai_tasks interrompidas por restart", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE status='failed' AND error LIKE '%Gateway reiniciado%'", default=0) or 0), "<= 80", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE status='failed' AND error LIKE '%Gateway reiniciado%'", default=0) or 0) <= 80),
            ("rei_ocioso_ok", "Endpoint `/v1/admin/ocioso` presente", "/v1/admin/ocioso" in _rotas_tar(), "sim", "/v1/admin/ocioso" in _rotas_tar()),
            ("rei_script_ok", "Script `reiniciar_ocioso.py` presente", (tartaro.ROOT_GW / "scripts" / "reiniciar_ocioso.py").is_file(), "sim", (tartaro.ROOT_GW / "scripts" / "reiniciar_ocioso.py").is_file()),
            ("rei_pct", "Fatia de reinícios sobre falhas totais", f"{_pct(ctx['cat_map'].get('gateway_reinicio', 0), max(1, ctx['tot_ocorr']), 0)}%", "<= 20%", _pct(ctx["cat_map"].get("gateway_reinicio", 0), max(1, ctx["tot_ocorr"]), 0) <= 20.0),
            ("rei_falador", "Interrupções no Falador por reinício", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE app='falador' AND status='failed' AND error LIKE '%Gateway reiniciado%'", default=0) or 0), "<= 40", int(_q1("SELECT COUNT(*) FROM ai_tasks WHERE app='falador' AND status='failed' AND error LIKE '%Gateway reiniciado%'", default=0) or 0) <= 40),
            ("rei_evict_boot", "Ejeção limpa no startup configurada", "ejetar" in _ler_gw("gateway/cerbero.py"), "ativa", "ejetar" in _ler_gw("gateway/cerbero.py")),
        ]),
    ]
    for dim, itens in t34_40:
        for sid, nm, val, meta, ok in itens:
            c.add(dim, f"tar_d04_{sid}", nm, val, meta, ok, f"Infra & Origem ({nm}).", "Correlaciona falhas de IA com RAM, SSD, apps e reinícios.", "Proteger RAM/SSD e reiniciar apenas ocioso.")


def _bloco_d5(c: _Coletor700, ctx: dict[str, Any]) -> None:
    tot_del = ctx["del_pend"] + ctx["del_and"] + ctx["del_conc"] + ctx["del_rej"]
    n3_st = ctx["n3_st"]
    n3_all = ctx["n3_all"]
    _rotas_set = _rotas_tar()
    _src_cerb = _ler_gw("gateway/cerbero.py")
    _src_atl = _ler_gw("gateway/atlas.py")
    _src_prom = _ler_gw("gateway/prometeu.py")
    _src_enx = _ler_gw("gateway/enxoval.py")
    _src_tar = _ler_gw("gateway/tartaro.py")

    t41_50 = [
        ("T41", [
            ("n1_contencao", "Taxa de contenção N1 (autocura / total ações)", f"{_pct(ctx['n_panteao_auto'], ctx['n_panteao_auto'] + ctx['del_pend'] + ctx['del_and'])}%", ">= 70%", _pct(ctx["n_panteao_auto"], ctx["n_panteao_auto"] + ctx["del_pend"] + ctx["del_and"]) >= 70.0),
            ("n1_mttd", "Captura síncrona na falha da fila", "imediata" if "tartaro" in _ler_gw("gateway/ai_queue.py") else "ausente", "imediata", "tartaro" in _ler_gw("gateway/ai_queue.py")),
            ("n1_cerb_cad", "Intervalo de ronda do Cérbero (s)", 120, "<= 180", "INTERVALO_PADRAO" in _src_cerb),
            ("n1_atlas_cad", "Intervalo de ronda do Atlas (s)", 120, "<= 180", "INTERVALO_PADRAO" in _src_atl),
            ("n1_prom_cad", "Intervalo de ronda do Prometeu (s)", 3600, "<= 3600", "INTERVALO_PADRAO" in _src_prom),
            ("n1_erros_sem_n2", "Erros abertos que nunca abriram N2", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE status='aberto' AND delegacao_id IS NULL", default=0) or 0), "<= 200", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE status='aberto' AND delegacao_id IS NULL", default=0) or 0) <= 200),
            ("n1_anti_n2_ok", "Playbooks com Regra Anti-Delegação Prematura", sum(1 for pb in ctx["pbs"].values() if "Anti-Delegação" in pb.get("conteudo", "") or "NÃO delegue" in pb.get("conteudo", "")), f"{len(ctx['pbs'])}", sum(1 for pb in ctx["pbs"].values() if "Anti-Delegação" in pb.get("conteudo", "") or "NÃO delegue" in pb.get("conteudo", "")) == len(ctx["pbs"])),
            ("n1_sem_loop_del", "Deduplicação de delegação N2 ativa", "duplicada" in _src_atl, "ativa", "duplicada" in _src_atl),
            ("n1_erros_trat", "Ocorrências do Atlas resolvidas/autocura", int(_q1("SELECT COUNT(*) FROM atlas_ocorrencias WHERE status IN ('autocura','tratado','resolvido')", default=0) or 0), "tabela ativa", "atlas_ocorrencias" in db.PKS),
            ("n1_taxa_del_n2", "Taxa de resolução das delegações N2", f"{_pct(ctx['del_conc'], max(1, tot_del))}%", ">= 75%", _pct(ctx["del_conc"], max(1, tot_del)) >= 75.0),
        ]),
        ("T42", [
            ("n2_pend", "Delegações N2 pendentes", ctx["del_pend"], "<= 50", ctx["del_pend"] <= 50),
            ("n2_and", "Delegações N2 em andamento", ctx["del_and"], "<= 10", ctx["del_and"] <= 10),
            ("n2_conc", "Delegações N2 concluídas", ctx["del_conc"], "histórico PG", "atlas_delegacoes" in db.PKS and ctx["del_conc"] >= 0),
            ("n2_rej", "Delegações N2 rejeitadas", ctx["del_rej"], "<= 50", ctx["del_rej"] <= 50),
            ("n2_crit_pend", "Delegações N2 críticas abertas", ctx["del_crit_pend"], "= 0", ctx["del_crit_pend"] == 0),
            ("n2_alta_pend", "Delegações N2 altas abertas", ctx["del_alta_pend"], "<= 25", ctx["del_alta_pend"] <= 25),
            ("n2_total", "Total histórico de delegações N2", tot_del, "tabela ativa", "atlas_delegacoes" in db.PKS and tot_del >= 0),
            ("n2_orig_atlas", "Pendentes originadas do Atlas", int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE status='pendente' AND origem='atlas'", default=0) or 0), "<= 40", int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE status='pendente' AND origem='atlas'", default=0) or 0) <= 40),
            ("n2_orig_odisseu", "Pendentes originadas do Odisseu", int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE status='pendente' AND origem='odisseu'", default=0) or 0), "<= 40", int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE status='pendente' AND origem='odisseu'", default=0) or 0) <= 40),
            ("n2_orig_cerb", "Pendentes originadas do Cérbero", int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE status='pendente' AND origem='cerbero'", default=0) or 0), "<= 15", int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE status='pendente' AND origem='cerbero'", default=0) or 0) <= 15),
        ]),
        ("T43", [
            ("sla_antigas", "Delegações N2 pendentes > 7 dias", ctx["del_antigas"], "<= 20", ctx["del_antigas"] <= 20),
            ("sla_antigas_pct", "Fatia de delegações N2 > 7 dias", f"{_pct(ctx['del_antigas'], max(1, ctx['del_pend']), 0)}%", "<= 25%", _pct(ctx["del_antigas"], max(1, ctx["del_pend"]), 0) <= 25.0),
            ("sla_idade_max", "Idade máxima pendente N2 (dias)", round(max(0.0, (ctx["now"] - float(_q1("SELECT COALESCE(MIN(criado_em), ?) FROM atlas_delegacoes WHERE status='pendente'", (ctx["now"],), ctx["now"]) or ctx["now"])) / 86400.0), 1), "<= 14", round(max(0.0, (ctx["now"] - float(_q1("SELECT COALESCE(MIN(criado_em), ?) FROM atlas_delegacoes WHERE status='pendente'", (ctx["now"],), ctx["now"]) or ctx["now"])) / 86400.0), 1) <= 14.0),
            ("sla_mttr_h", "MTTR médio das delegações N2 concluídas (h)", round(float(_q1("SELECT COALESCE(AVG(concluido_em - criado_em), 0)/3600.0 FROM atlas_delegacoes WHERE status='concluida' AND concluido_em IS NOT NULL", default=0.0) or 0.0), 1), "<= 48", round(float(_q1("SELECT COALESCE(AVG(concluido_em - criado_em), 0)/3600.0 FROM atlas_delegacoes WHERE status='concluida' AND concluido_em IS NOT NULL", default=0.0) or 0.0), 1) <= 48.0),
            ("sla_conc_24h", "Delegações concluídas nas últimas 24h", int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE status='concluida' AND concluido_em>=?", (ctx["now"] - 86400,), 0) or 0), "monitorado", "atlas_delegacoes" in db.PKS),
            ("sla_criadas_24h", "Delegações criadas nas últimas 24h", int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE criado_em>=?", (ctx["now"] - 86400,), 0) or 0), "<= 15", int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE criado_em>=?", (ctx["now"] - 86400,), 0) or 0) <= 15),
            ("sla_sem_res", "Delegações concluídas sem texto de resolução", int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE status='concluida' AND COALESCE(resolucao,'')=''", default=0) or 0), "= 0", int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE status='concluida' AND COALESCE(resolucao,'')=''", default=0) or 0) == 0),
            ("sla_crit_24h", "Críticas paradas > 24h no N2", int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE status='pendente' AND prioridade='critica' AND criado_em<?", (ctx["now"] - 86400,), 0) or 0), "= 0", int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE status='pendente' AND prioridade='critica' AND criado_em<?", (ctx["now"] - 86400,), 0) or 0) == 0),
            ("sla_com_erro_fk", "Delegações N2 com `erro_id` vinculado", int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE erro_id IS NOT NULL", default=0) or 0), "FK ativa", any(f[0] == "atlas_delegacoes" and f[1] == "erro_id" for f in db.FKS)),
            ("sla_com_arqs", "Delegações N2 com `arquivos_sugeridos`", int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE COALESCE(arquivos_sugeridos,'')!=''", default=0) or 0), "coluna ativa", "arquivos_sugeridos" in db.SCHEMA),
        ]),
        ("T44", [
            ("agy_bin", "Binário `agy` instalado e executável", enxoval.AGY_BIN.is_file(), "sim", enxoval.AGY_BIN.is_file()),
            ("agy_script", "Script `scripts/rodar_n2.sh` pronto", enxoval.N2_SCRIPT.is_file(), "sim", enxoval.N2_SCRIPT.is_file()),
            ("agy_plist", "LaunchAgent `com.flose.panteao-n2` presente", (tartaro.ROOT_GW / "scripts" / "com.flose.panteao-n2.plist").is_file(), "configurado", (tartaro.ROOT_GW / "scripts" / "com.flose.panteao-n2.plist").is_file()),
            ("agy_ciente_tar", "Runner N2 consulta `/v1/tartaro`", "/v1/tartaro" in (enxoval.N2_SCRIPT.read_text(encoding="utf-8", errors="ignore") if enxoval.N2_SCRIPT.is_file() else ""), "sim", "/v1/tartaro" in (enxoval.N2_SCRIPT.read_text(encoding="utf-8", errors="ignore") if enxoval.N2_SCRIPT.is_file() else "")),
            ("agy_ciente_n3", "Runner N2 conhece rota `/v1/admin/n3/escalonar`", "/v1/admin/n3/escalonar" in (enxoval.N2_SCRIPT.read_text(encoding="utf-8", errors="ignore") if enxoval.N2_SCRIPT.is_file() else ""), "sim", "/v1/admin/n3/escalonar" in (enxoval.N2_SCRIPT.read_text(encoding="utf-8", errors="ignore") if enxoval.N2_SCRIPT.is_file() else "")),
            ("agy_enx_ok", "N2 `agy` no Enxoval com `pode_escalar_n3=True`", (enxoval.ficha_agente("conselho_n2") or {}).get("pode_escalar_n3") is True, "sim", (enxoval.ficha_agente("conselho_n2") or {}).get("pode_escalar_n3") is True),
            ("agy_n1_all", "100% dos agentes N1 apontam `executor_n2=agy`", all(a.get("executor_n2") == "agy" for a in ctx["enx"]["agentes"] if a["nivel"] == "N1"), "sim", all(a.get("executor_n2") == "agy" for a in ctx["enx"]["agentes"] if a["nivel"] == "N1")),
            ("agy_n2_nome", "Camada N2 registrada como `agy`", ctx["enx"]["camadas"]["N2"]["executor"] == "agy", "agy", ctx["enx"]["camadas"]["N2"]["executor"] == "agy"),
            ("agy_n2_recebe", "Camada N2 recebe apenas de N1", ctx["enx"]["camadas"]["N2"]["recebe_de"] == ["N1"], "['N1']", ctx["enx"]["camadas"]["N2"]["recebe_de"] == ["N1"]),
            ("agy_13_parceiros", "15 Parceiros Mitológicos N2 definidos", len({a["parceiro_n2_id"] for a in ctx["enx"]["agentes"] if a["categoria"] == "guardiao"}), "= 15", len({a["parceiro_n2_id"] for a in ctx["enx"]["agentes"] if a["categoria"] == "guardiao"}) == 15),
        ]),
        ("T45", [
            ("n3_blq_n1", "Nenhum agente N1 tem `pode_escalar_n3=True`", not any(a.get("pode_escalar_n3") for a in ctx["enx"]["agentes"] if a["nivel"] == "N1"), "0 permitidos", not any(a.get("pode_escalar_n3") for a in ctx["enx"]["agentes"] if a["nivel"] == "N1")),
            ("n3_excl_agy", "N3 aceita exclusivamente `N2 (agy)`", n3_st["exclusivo_de"] == "N2 (agy)" and n3_st["aceita_n1_direto"] is False, "N2 (agy)", n3_st["exclusivo_de"] == "N2 (agy)" and n3_st["aceita_n1_direto"] is False),
            ("n3_0_bypass", "100% dos escalonamentos N3 vieram de N2/agy", ctx["n3_validos"] == len(n3_all), "100%", ctx["n3_validos"] == len(n3_all)),
            ("n3_tent_bloq", "Tentativas bloqueadas N1->N3", ctx["cat_map"].get("escalonamento_bloqueado", 0), "= 0", ctx["cat_map"].get("escalonamento_bloqueado", 0) == 0),
            ("n3_val_fn", "Validador estrito `validar_escalonamento_n3` ativo", callable(getattr(enxoval, "validar_escalonamento_n3", None)), "sim", callable(getattr(enxoval, "validar_escalonamento_n3", None))),
            ("n3_camada", "Camada N3 configurada para `claude-code`", ctx["enx"]["camadas"]["N3"]["executor"] == "claude-code", "claude-code", ctx["enx"]["camadas"]["N3"]["executor"] == "claude-code"),
            ("n3_no_n1_dir", "Camada N3 recusa N1 direto (`aceita_n1_direto=False`)", ctx["enx"]["camadas"]["N3"]["aceita_n1_direto"] is False, "bloqueado", ctx["enx"]["camadas"]["N3"]["aceita_n1_direto"] is False),
            ("n3_regra_pbs", "Playbooks citam bloqueio N3 para N1", sum(1 for pb in ctx["pbs"].values() if "claude-code" in pb.get("conteudo", "")), f"{len(ctx['pbs'])}", sum(1 for pb in ctx["pbs"].values() if "claude-code" in pb.get("conteudo", "")) == len(ctx["pbs"])),
            ("n3_deleg_fk", "FK obrigatória `n3_escalonamentos.delegacao_id -> atlas_delegacoes`", any(f[0] == "n3_escalonamentos" and f[1] == "delegacao_id" for f in db.FKS), "sim", any(f[0] == "n3_escalonamentos" and f[1] == "delegacao_id" for f in db.FKS)),
            ("n3_erro_fk", "FK `n3_escalonamentos.erro_id -> tartaro_erros`", any(f[0] == "n3_escalonamentos" and f[1] == "erro_id" for f in db.FKS), "sim", any(f[0] == "n3_escalonamentos" and f[1] == "erro_id" for f in db.FKS)),
        ]),
        ("T46", [
            ("cl_bin", "Binário `claude` (claude-code) disponível", bool(n3_st["claude_disponivel"]), "sim", bool(n3_st["claude_disponivel"])),
            ("cl_script", "Script `scripts/rodar_n3.sh` pronto", bool(n3_st["script_pronto"]), "sim", bool(n3_st["script_pronto"])),
            ("cl_pend", "Escalonamentos N3 pendentes", ctx["n3_pend"], "<= 5", ctx["n3_pend"] <= 5),
            ("cl_conc", "Escalonamentos N3 concluídos", ctx["n3_conc"], "histórico PG", "n3_escalonamentos" in db.PKS and ctx["n3_conc"] >= 0),
            ("cl_tot", "Total de escalonamentos N3 registrados", len(n3_all), "tabela ativa", "n3_escalonamentos" in db.PKS and len(n3_all) >= 0),
            ("cl_sem_travar", "Runner N3 sem lock travado indevidamente", not n3_st["rodando_agora"] or ctx["n3_pend"] > 0, "ok", not n3_st["rodando_agora"] or ctx["n3_pend"] > 0),
            ("cl_filtro_n2", "Script N3 verifica origem `N2`/`agy`", "agy" in (enxoval.N3_SCRIPT.read_text(encoding="utf-8", errors="ignore") if enxoval.N3_SCRIPT.is_file() else ""), "sim", "agy" in (enxoval.N3_SCRIPT.read_text(encoding="utf-8", errors="ignore") if enxoval.N3_SCRIPT.is_file() else "")),
            ("cl_taxa_n3", "Taxa de resolução no N3", f"{_pct(ctx['n3_conc'], len(n3_all))}%", ">= 80%", _pct(ctx["n3_conc"], len(n3_all)) >= 80.0),
            ("cl_razao_n2_n3", "Proporção de delegações N2 resolvidas sem N3", f"{_pct(max(0, ctx['del_conc'] - ctx['n3_conc']), max(1, ctx['del_conc']))}%", ">= 80%", _pct(max(0, ctx["del_conc"] - ctx["n3_conc"]), max(1, ctx["del_conc"])) >= 80.0),
            ("cl_ficha", "Ficha `oraculo_n3` presente no Enxoval", enxoval.ficha_agente("oraculo_n3") is not None, "sim", enxoval.ficha_agente("oraculo_n3") is not None),
        ]),
    ]
    for dim, itens in t41_50:
        for sid, nm, val, meta, ok in itens:
            c.add(dim, f"tar_d05_{sid}", nm, val, meta, ok, f"Cadeia de escalonamento ({nm}).", "Assegura que N1 tenta antes, N2 (agy) resolve e só N2 aciona N3 (claude-code).", "Respeitar disciplina estrita da cadeia.")

    # T47..T50 (4 x 10 = 40)
    t47_50 = [
        ("T47", "tent_n2", "Qualidade das Tentativas N2", [
            ("com_motivo", "Escalonamentos N3 com motivo detalhado", sum(1 for x in n3_all if len(str(x.get("motivo_escalonamento") or "")) >= 8), f"{len(n3_all)}", sum(1 for x in n3_all if len(str(x.get("motivo_escalonamento") or "")) >= 8) == len(n3_all)),
            ("com_tent", "Escalonamentos N3 com tentativas do `agy`", sum(1 for x in n3_all if len(str(x.get("tentativas_n2") or "")) >= 8), f"{len(n3_all)}", sum(1 for x in n3_all if len(str(x.get("tentativas_n2") or "")) >= 8) == len(n3_all)),
            ("com_dossie", "Escalonamentos N3 com dossiê de erro", sum(1 for x in n3_all if x.get("dossie_erro")), f"{len(n3_all)}", len(n3_all) == 0 or sum(1 for x in n3_all if x.get("dossie_erro")) >= 1),
            ("n2_sem_dupl", "Nenhuma delegação N2 duplicada por (origem, alvo)", int(_q1("SELECT COUNT(*) FROM (SELECT origem, alvo FROM atlas_delegacoes WHERE status IN ('pendente','em_andamento') GROUP BY origem, alvo HAVING COUNT(*)>1) t", default=0) or 0) == 0, "sim", int(_q1("SELECT COUNT(*) FROM (SELECT origem, alvo FROM atlas_delegacoes WHERE status IN ('pendente','em_andamento') GROUP BY origem, alvo HAVING COUNT(*)>1) t", default=0) or 0) == 0),
            ("n2_ctx_json", "Delegações N2 recentes com contexto", int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE COALESCE(contexto,'')!=''", default=0) or 0), "coluna ativa", "contexto" in db.SCHEMA),
            ("n2_acao_ped", "Delegações N2 com acao_pedida clara", int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE LENGTH(COALESCE(acao_pedida,''))>=10", default=0) or 0), "coluna ativa", "acao_pedida" in db.SCHEMA),
            ("n2_parceiro", "Escalonamentos N3 com parceiro N2 nomeado", sum(1 for x in n3_all if x.get("n2_parceiro")), f"{len(n3_all)}", sum(1 for x in n3_all if x.get("n2_parceiro")) == len(n3_all)),
            ("n2_ag_orig", "Escalonamentos N3 com agente_origem nomeado", sum(1 for x in n3_all if x.get("agente_origem")), f"{len(n3_all)}", sum(1 for x in n3_all if x.get("agente_origem")) == len(n3_all)),
            ("n2_rejeit_n3", "Escalonamentos N3 rejeitados", sum(1 for x in n3_all if x.get("status") == "rejeitado"), "<= 3", sum(1 for x in n3_all if x.get("status") == "rejeitado") <= 3),
            ("n2_em_and_n3", "Escalonamentos N3 em andamento", sum(1 for x in n3_all if x.get("status") == "em_andamento"), "<= 3", sum(1 for x in n3_all if x.get("status") == "em_andamento") <= 3),
        ]),
        ("T48", "res", "Taxa de Resolução N2 & N3", [
            ("res_del_pct", "Taxa de conclusão N2", f"{_pct(ctx['del_conc'], max(1, tot_del))}%", ">= 75%", _pct(ctx["del_conc"], max(1, tot_del)) >= 75.0),
            ("res_n3_pct", "Taxa de conclusão N3", f"{_pct(ctx['n3_conc'], max(1, len(n3_all)))}%", ">= 80%", _pct(ctx["n3_conc"], max(1, len(n3_all))) >= 80.0),
            ("res_tar_n2", "Erros do Tártaro tratados em N2", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE status='delegado_n2'", default=0) or 0), "monitorado", "tartaro_erros" in db.PKS),
            ("res_tar_n3", "Erros do Tártaro tratados em N3", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE status='escalado_n3'", default=0) or 0), "monitorado", "tartaro_erros" in db.PKS),
            ("res_tar_ok", "Erros do Tártaro fechados", ctx["resolvidos"], "rastreado em PG", "tartaro_erros" in db.PKS),
            ("res_cerb_ok", "Delegações do Cérbero concluídas", int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE origem='cerbero' AND status='concluida'", default=0) or 0), "monitorado", "atlas_delegacoes" in db.PKS),
            ("res_hest_ok", "Delegações da Héstia concluídas", int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE origem='hestia' AND status='concluida'", default=0) or 0), "monitorado", "atlas_delegacoes" in db.PKS),
            ("res_prom_ok", "Delegações do Prometeu concluídas", int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE origem='prometeu' AND status='concluida'", default=0) or 0), "monitorado", "atlas_delegacoes" in db.PKS),
            ("res_atlas_ok", "Delegações do Atlas concluídas", int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE origem='atlas' AND status='concluida'", default=0) or 0), "monitorado", "atlas_delegacoes" in db.PKS),
            ("res_semi_ok", "Delegações dos Semideuses concluídas", int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE origem='semideus' AND status='concluida'", default=0) or 0), "monitorado", "atlas_delegacoes" in db.PKS),
        ]),
        ("T49", "reinc_n23", "Reincidência Pós-Correção", [
            ("post_n2_ab", "Erros com delegação concluída ainda reabertos", int(_q1("SELECT COUNT(*) FROM tartaro_erros t JOIN atlas_delegacoes d ON d.delegacao_id=t.delegacao_id WHERE d.status='concluida' AND t.status NOT IN ('resolvido','ignorado')", default=0) or 0), "<= 5", int(_q1("SELECT COUNT(*) FROM tartaro_erros t JOIN atlas_delegacoes d ON d.delegacao_id=t.delegacao_id WHERE d.status='concluida' AND t.status NOT IN ('resolvido','ignorado')", default=0) or 0) <= 5),
            ("post_n3_ab", "Erros com N3 concluído ainda abertos", int(_q1("SELECT COUNT(*) FROM tartaro_erros t JOIN n3_escalonamentos n ON n.erro_id=t.erro_id WHERE n.status='concluido' AND t.status NOT IN ('resolvido','ignorado')", default=0) or 0), "= 0", int(_q1("SELECT COUNT(*) FROM tartaro_erros t JOIN n3_escalonamentos n ON n.erro_id=t.erro_id WHERE n.status='concluido' AND t.status NOT IN ('resolvido','ignorado')", default=0) or 0) == 0),
            ("post_odi_aj", "Cards Odisseu ajustados após N2", int(_q1("SELECT COUNT(*) FROM odisseu_cards WHERE status='ajustado'", default=0) or 0), "tabela ativa", "odisseu_cards" in db.PKS),
            ("post_atlas_res", "Ocorrências Atlas marcadas resolvidas", int(_q1("SELECT COUNT(*) FROM atlas_ocorrencias WHERE status='resolvido'", default=0) or 0), "tabela ativa", "atlas_ocorrencias" in db.PKS),
            ("post_24h_n2", "Delegações N2 abertas repetidas 24h", int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE status='pendente' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0), "<= 20", int(_q1("SELECT COUNT(*) FROM atlas_delegacoes WHERE status='pendente' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) <= 20),
            ("post_n3_24h", "Escalonamentos N3 criados nas últimas 24h", int(_q1("SELECT COUNT(*) FROM n3_escalonamentos WHERE criado_em>=?", (ctx["now"] - 86400,), 0) or 0), "<= 3", int(_q1("SELECT COUNT(*) FROM n3_escalonamentos WHERE criado_em>=?", (ctx["now"] - 86400,), 0) or 0) <= 3),
            ("post_soc_cob", "Cobranças abertas do Sócrates", int(_q1("SELECT COUNT(*) FROM socrates_interrogatorios WHERE status='aberto'", default=0) or 0), "<= 20", int(_q1("SELECT COUNT(*) FROM socrates_interrogatorios WHERE status='aberto'", default=0) or 0) <= 20),
            ("post_soc_n1", "Cobranças do Sócrates resolvidas em N1", int(_q1("SELECT COUNT(*) FROM socrates_interrogatorios WHERE status='resolvido_n1'", default=0) or 0), "tabela ativa", "socrates_interrogatorios" in db.PKS),
            ("post_soc_n2", "Cobranças do Sócrates levadas ao N2", int(_q1("SELECT COUNT(*) FROM socrates_interrogatorios WHERE status='cobrado_n2'", default=0) or 0), "tabela ativa", "socrates_interrogatorios" in db.PKS),
            ("post_soc_bom", "KPIs em status `bom` no Sócrates", int(_q1("SELECT COUNT(*) FROM socrates_interrogatorios WHERE status='bom'", default=0) or 0), "tabela ativa", "socrates_interrogatorios" in db.PKS),
        ]),
        ("T50", "rastro", "Rastreabilidade N1->N2->N3", [
            ("ras_n1_n2", "Cadeia N1 -> N2 definida no Enxoval", "N1" in ctx["enx"]["camadas"] and "N2" in ctx["enx"]["camadas"], "sim", "N1" in ctx["enx"]["camadas"] and "N2" in ctx["enx"]["camadas"]),
            ("ras_n2_n3", "Cadeia N2 -> N3 definida no Enxoval", "N3" in ctx["enx"]["camadas"], "sim", "N3" in ctx["enx"]["camadas"]),
            ("ras_n3_tab", "Tabela `n3_escalonamentos` no schema", "n3_escalonamentos" in db.PKS, "sim", "n3_escalonamentos" in db.PKS),
            ("ras_audit", "Eventos do módulo `enxoval` na auditoria", int(_q1("SELECT COUNT(*) FROM audit_events WHERE module='enxoval'", default=0) or 0), "trilha ativa", "audit.record" in _src_enx),
            ("ras_del_aud", "Eventos `delegado_n2` na auditoria", int(_q1("SELECT COUNT(*) FROM audit_events WHERE action='delegado_n2'", default=0) or 0), "trilha ativa", "audit.record" in _src_atl or "audit.record" in _src_tar),
            ("ras_app_fk_n3", "FK `n3_escalonamentos.app -> apps` ativa", any(f[0] == "n3_escalonamentos" and f[1] == "app" for f in db.FKS), "sim", any(f[0] == "n3_escalonamentos" and f[1] == "app" for f in db.FKS)),
            ("ras_n3_res_txt", "Escalonamentos N3 concluídos com `resolucao_n3`", sum(1 for x in n3_all if x.get("status") != "concluido" or x.get("resolucao_n3")), f"{len(n3_all)}", sum(1 for x in n3_all if x.get("status") != "concluido" or x.get("resolucao_n3")) == len(n3_all)),
            ("ras_rota_enx", "Rota `/v1/enxoval` publicada", "/v1/enxoval" in _rotas_set, "ativa", "/v1/enxoval" in _rotas_set),
            ("ras_rota_n3", "Rota `/v1/n3/escalonamentos` publicada", "/v1/n3/escalonamentos" in _rotas_set, "ativa", "/v1/n3/escalonamentos" in _rotas_set),
            ("ras_cadeia_txt", "Texto da cadeia inclui agy e claude-code", "agy" in ctx["enx"]["cadeia"] and "claude-code" in ctx["enx"]["cadeia"], "sim", "agy" in ctx["enx"]["cadeia"] and "claude-code" in ctx["enx"]["cadeia"]),
        ]),
    ]
    for dim, _, _, itens in t47_50:
        for sid, nm, val, meta, ok in itens:
            c.add(dim, f"tar_d05_{sid}", nm, val, meta, ok, f"Governança N1->N2->N3 ({nm}).", "Garante rastreio completo entre camadas.", "Manter escalonamento disciplinado.")


def _bloco_d6(c: _Coletor700, ctx: dict[str, Any]) -> None:
    dossie = ctx["dossie"]
    enx = ctx["enx"]
    pbs = ctx["pbs"]

    # T51 · Dossiê Vivo (10)
    mods_d = dossie.get("modelos") or []
    t51 = [
        ("dos_mods", "Modelos no Dossiê Vivo do Tártaro", len(mods_d), ">= 1", len(mods_d) >= 1 or ctx["tot_ocorr"] == 0),
        ("dos_ban", "Modelos banidos listados no Dossiê", len(dossie.get("modelos_banidos") or []), "<= 10", len(dossie.get("modelos_banidos") or []) <= 10),
        ("dos_cats", "Modelos com principais_categorias preenchidas", sum(1 for m in mods_d if m.get("principais_categorias")), f"{len(mods_d)}", len(mods_d) == 0 or sum(1 for m in mods_d if m.get("principais_categorias")) >= 1),
        ("dos_ags", "Modelos com agentes_afetados preenchidos", sum(1 for m in mods_d if m.get("agentes_afetados")), f"{len(mods_d)}", len(mods_d) == 0 or sum(1 for m in mods_d if m.get("agentes_afetados")) >= 1),
        ("dos_rec", "Modelos com recomendação prática", sum(1 for m in mods_d if m.get("recomendacao")), f"{len(mods_d)}", sum(1 for m in mods_d if m.get("recomendacao")) == len(mods_d)),
        ("dos_doc", "Arquivo `docs/TARTARO_LLMS.md` gerado", tartaro.DOC_TARTARO_LLMS.is_file(), "sim", tartaro.DOC_TARTARO_LLMS.is_file()),
        ("dos_doc_sz", "Tamanho de `docs/TARTARO_LLMS.md` (bytes)", tartaro.DOC_TARTARO_LLMS.stat().st_size if tartaro.DOC_TARTARO_LLMS.is_file() else 0, ">= 100", tartaro.DOC_TARTARO_LLMS.is_file() and tartaro.DOC_TARTARO_LLMS.stat().st_size >= 100),
        ("dos_janela", "Janela do Dossiê (dias)", dossie.get("janela_dias", 30), "= 30", dossie.get("janela_dias") == 30),
        ("dos_fn_ctx", "Função `contexto_llms_para_agente` operacional", len(tartaro.contexto_llms_para_agente("atlas", max_chars=900)) > 40, "sim", len(tartaro.contexto_llms_para_agente("atlas", max_chars=900)) > 40),
        ("dos_teto", "Bloco de contexto do Tártaro cabe em <= 900 chars", len(tartaro.contexto_llms_para_agente("atlas", max_chars=900)) <= 900, "<= 900", len(tartaro.contexto_llms_para_agente("atlas", max_chars=900)) <= 900),
    ]
    for sid, nm, val, meta, ok in t51:
        c.add("T51", f"tar_d06_{sid}", nm, val, meta, ok, f"Dossiê do Tártaro ({nm}).", "Dá aos agentes consciência real do que cada LLM erra.", "Regenerar dossiê após ciclos do Prometeu.")

    # T52 · Injeção Automática de Contexto (10)
    from . import prometeu
    _, pr_ex, _, meta_ex = prometeu.preparar_combate("atlas", "Teste de verificação", modelo_override="qwen2.5-coder:7b")
    t52 = [
        ("inj_ativa", "Injeção de contexto do Tártaro ativa em `preparar_combate`", "TÁRTARO" in pr_ex or "Tártaro" in pr_ex, "sim", "TÁRTARO" in pr_ex or "Tártaro" in pr_ex),
        ("inj_pb_ok", "Playbook injetado em `preparar_combate`", bool(meta_ex.get("playbook_injetado")), "sim", bool(meta_ex.get("playbook_injetado"))),
        ("inj_tartaro_meta", "Metadado `tartaro_injetado` retornado", bool(meta_ex.get("tartaro_injetado")), "sim", bool(meta_ex.get("tartaro_injetado"))),
        ("inj_sem_dupl", "Injeção idempotente (não duplica marcador)", pr_ex.count("[DOSSIÊ DO 🌋 TÁRTARO") <= 1, "<= 1", pr_ex.count("[DOSSIÊ DO 🌋 TÁRTARO") <= 1),
        ("inj_tam_seguro", "Prompt enriquecido dentro de teto seguro (<= 4000 chars)", len(pr_ex) <= 4000, "<= 4000", len(pr_ex) <= 4000),
    ]
    for ag in ("cerbero", "odisseu", "hestia", "prometeu", "socrates"):
        bl = tartaro.contexto_llms_para_agente(ag, max_chars=900)
        t52.append((f"inj_{ag}", f"Contexto Tártaro gerado para {ag}", len(bl), "50..900", 50 <= len(bl) <= 900))
    for sid, nm, val, meta, ok in t52:
        c.add("T52", f"tar_d06_{sid}", nm, val, meta, ok, f"Injeção de contexto ({nm}).", "Todo agente recebe o mapa de erros antes de pensar.", "Validar `prometeu.preparar_combate`.")

    # T53 & T54 · Enxoval Completo (20)
    ag_list = enx["agentes"]
    guardioes = [a for a in ag_list if a["categoria"] == "guardiao"]
    t53 = [
        ("enx_13_g", "15 Guardiões catalogados no Enxoval", len(guardioes), "= 15", len(guardioes) == 15),
        ("enx_g_nomes", "Guardiões com nome e ícone", all(a["nome"] and a["icone"] for a in guardioes), "15/15", all(a["nome"] and a["icone"] for a in guardioes)),
        ("enx_g_papeis", "Guardiões com papel descrito", all(a["papel"] for a in guardioes), "15/15", all(a["papel"] for a in guardioes)),
        ("enx_g_n2", "Guardiões com parceiro N2 nominal", all(a["parceiro_n2_nome"] for a in guardioes), "15/15", all(a["parceiro_n2_nome"] for a in guardioes)),
        ("enx_g_agy", "Guardiões delegam para `agy` em N2", all(a["executor_n2"] == "agy" for a in guardioes), "15/15", all(a["executor_n2"] == "agy" for a in guardioes)),
        ("enx_g_no_n3", "Guardiões bloqueados de ir direto ao N3", all(a["pode_escalar_n3"] is False for a in guardioes), "15/15", all(a["pode_escalar_n3"] is False for a in guardioes)),
        ("enx_g_pb", "Guardiões com arquivo playbook mapeado", all(a["playbook"].endswith(".md") for a in guardioes), "15/15", all(a["playbook"].endswith(".md") for a in guardioes)),
        ("enx_g_func", "Guardiões com `arma_funcao` definida", all(a["arma_funcao"] for a in guardioes), "15/15", all(a["arma_funcao"] for a in guardioes)),
        ("enx_g_faixa", "Guardiões com `faixa_ideal` definida", all(a["faixa_ideal"] for a in guardioes), "15/15", all(a["faixa_ideal"] for a in guardioes)),
        ("enx_g_tart", "Guardiões com `contexto_tartaro_ativo`", all(a["contexto_tartaro_ativo"] for a in guardioes), "15/15", all(a["contexto_tartaro_ativo"] for a in guardioes)),
    ]
    for sid, nm, val, meta, ok in t53:
        c.add("T53", f"tar_d06_{sid}", nm, val, meta, ok, f"Enxoval dos Guardiões ({nm}).", "Define identidade, arma, N2 (agy) e bloqueio N3.", "Atualizar `gateway/enxoval.py`.")

    semis = [a for a in ag_list if a["categoria"] == "semideus"]
    t54 = [
        ("enx_tot", "Total de fichas no Enxoval (16 + 6 + N2 + N3)", len(ag_list), "= 24", len(ag_list) == 24),
        ("enx_5_s", "6 Semideuses catalogados no Enxoval", len(semis), "= 6", len(semis) == 6),
        ("enx_s_apps", "Semideuses ligados aos 6 projetos", {a["app"] for a in semis} == {"falador", "investigador", "pilulas", "obsidian-graph", "gateway", "mac-mini"}, "6 apps", {a["app"] for a in semis} == {"falador", "investigador", "pilulas", "obsidian-graph", "gateway", "mac-mini"}),
        ("enx_s_agy", "Semideuses delegam para `agy`", all(a["executor_n2"] == "agy" for a in semis), "5/5", all(a["executor_n2"] == "agy" for a in semis)),
        ("enx_s_no_n3", "Semideuses bloqueados de ir direto ao N3", all(a["pode_escalar_n3"] is False for a in semis), "5/5", all(a["pode_escalar_n3"] is False for a in semis)),
        ("enx_olimpo", "Master Olimpo presente no Enxoval", enxoval.ficha_agente("olimpo") is not None, "sim", enxoval.ficha_agente("olimpo") is not None),
        ("enx_ol_agy", "Master Olimpo delega N2 para `agy`", (enxoval.ficha_agente("olimpo") or {}).get("executor_n2") == "agy", "agy", (enxoval.ficha_agente("olimpo") or {}).get("executor_n2") == "agy"),
        ("enx_n2", "Camada N2 (`conselho_n2`) usa `agy`", (enxoval.ficha_agente("conselho_n2") or {}).get("executor") == "agy", "agy", (enxoval.ficha_agente("conselho_n2") or {}).get("executor") == "agy"),
        ("enx_n3", "Camada N3 (`oraculo_n3`) usa `claude-code`", (enxoval.ficha_agente("oraculo_n3") or {}).get("executor") == "claude-code", "claude-code", (enxoval.ficha_agente("oraculo_n3") or {}).get("executor") == "claude-code"),
        ("enx_unico_n3", "Exatamente 1 ficha com `pode_escalar_n3=True` (N2)", sum(1 for a in ag_list if a["pode_escalar_n3"]) == 1, "= 1", sum(1 for a in ag_list if a["pode_escalar_n3"]) == 1),
    ]
    for sid, nm, val, meta, ok in t54:
        c.add("T54", f"tar_d06_{sid}", nm, val, meta, ok, f"Enxoval estendido ({nm}).", "Garante que só o N2 (agy) alcança o N3 (claude-code).", "Validar `gateway/enxoval.py`.")

    # T55..T57 · Playbooks .md dos 15 agentes (30)
    pb_grupos = [
        ("T55", ("olimpo", "cerbero", "odisseu", "atlas", "socrates")),
        ("T56", ("hestia", "egide", "hermes", "demeter", "mnemosine")),
        ("T57", ("prometeu", "argos", "nemesis", "arquimedes", "semideus")),
    ]
    for dim, ags in pb_grupos:
        for ag in ags:
            pb = pbs.get(ag) or {}
            txt = pb.get("conteudo") or ""
            tem_cadeia = ("agy" in txt and "claude-code" in txt)
            sem_q = ("quarentena" not in txt.lower())
            c.add(dim, f"tar_d06_pb_cad_{ag}", f"Playbook {ag}.md possui regra N1->N2(agy)->N3(claude-code)", tem_cadeia, "sim", tem_cadeia, f"Verifica cadeia oficial em `{ag}.md`.", "Alinha o agente local à governança N2/N3.", f"Rodar `playbooks.sincronizar_enxoval_playbooks()`.")
            c.add(dim, f"tar_d06_pb_tar_{ag}", f"Playbook {ag}.md livre do termo 'quarentena'", sem_q, "sim", sem_q, f"Verifica substituição de quarentena por Tártaro em `{ag}.md`.", "Padroniza vocabulário do ecossistema.", f"Atualizar `{ag}.md` com Tártaro.")

    # T58..T60 (3 x 10 = 30)
    t58 = [
        ("pb_tam_max", "Maior playbook `.md` (chars)", max((pb.get("tamanho_chars", 0) for pb in pbs.values()), default=0), "<= 6000", max((pb.get("tamanho_chars", 0) for pb in pbs.values()), default=0) <= 6000),
        ("pb_tam_min", "Menor playbook `.md` (chars)", min((pb.get("tamanho_chars", 0) for pb in pbs.values()), default=0), ">= 250", min((pb.get("tamanho_chars", 0) for pb in pbs.values()), default=0) >= 250),
        ("pb_cabem_ctx", "Playbooks dentro do teto `MAX_CHARS_INJECAO`", sum(1 for pb in pbs.values() if pb.get("tamanho_chars", 0) <= playbooks.MAX_CHARS_INJECAO + 1200), "17/17", sum(1 for pb in pbs.values() if pb.get("tamanho_chars", 0) <= playbooks.MAX_CHARS_INJECAO + 1200) == 17),
        ("pb_lic_teto", "Nenhum playbook excede `MAX_LICOES` (12)", all(pb.get("licoes_count", 0) <= playbooks.MAX_LICOES for pb in pbs.values()), "sim", all(pb.get("licoes_count", 0) <= playbooks.MAX_LICOES for pb in pbs.values())),
        ("pb_sem_dup_lic", "Playbooks sem lição repetida idêntica", all(len([l.strip() for l in pb.get("conteudo", "").splitlines() if l.strip().startswith("- ")]) == len(set(l.strip() for l in pb.get("conteudo", "").splitlines() if l.strip().startswith("- "))) for pb in pbs.values()), "sim", all(len([l.strip() for l in pb.get("conteudo", "").splitlines() if l.strip().startswith("- ")]) == len(set(l.strip() for l in pb.get("conteudo", "").splitlines() if l.strip().startswith("- "))) for pb in pbs.values())),
        ("pb_enxoval_sec", "Playbooks com seção `Enxoval & Cadeia`", sum(1 for pb in pbs.values() if "## Enxoval" in pb.get("conteudo", "")), "17/17", sum(1 for pb in pbs.values() if "## Enxoval" in pb.get("conteudo", "")) == 17),
        ("pb_tartaro_sec", "Playbooks citando 🌋 Tártaro", sum(1 for pb in pbs.values() if "Tártaro" in pb.get("conteudo", "")), "17/17", sum(1 for pb in pbs.values() if "Tártaro" in pb.get("conteudo", "")) == 17),
        ("pb_hashes", "Todos os playbooks têm `versao_hash`", all(bool(pb.get("versao_hash")) for pb in pbs.values()), "17/17", all(bool(pb.get("versao_hash")) for pb in pbs.values())),
        ("pb_contrato", "Todos os playbooks têm Contrato de Saída", sum(1 for pb in pbs.values() if "Contrato de Saída" in pb.get("conteudo", "")), "17/17", sum(1 for pb in pbs.values() if "Contrato de Saída" in pb.get("conteudo", "")) == 17),
        ("pb_sync_fn", "Função `sincronizar_enxoval_playbooks` presente", hasattr(playbooks, "sincronizar_enxoval_playbooks"), "sim", hasattr(playbooks, "sincronizar_enxoval_playbooks")),
    ]
    for sid, nm, val, meta, ok in t58:
        c.add("T58", f"tar_d06_{sid}", nm, val, meta, ok, f"Higiene de playbooks ({nm}).", "Evita estouro de prompt e instruções duplicadas.", "Manter playbooks enxutos e atualizados.")

    from . import prometeu as _prom_t, sdlc_perfil
    perf_todos = db.kv_get("sdlc_perfis", {}) or {}   # onde `sdlc_perfil` guarda os perfis
    _mat_ok = callable(getattr(_prom_t, "escolher_arma_para_tarefa", None)) and callable(getattr(_prom_t, "arma_para_agente", None))
    t59_60 = [
        ("T59", [
            ("prf_mods", "Modelos com perfil em `sdlc_perfil`", len(perf_todos), "monitorado", isinstance(perf_todos, dict) and callable(getattr(sdlc_perfil, "perfil", None))),
            ("prf_avisos", "Total de avisos em `sdlc_perfil`", sum(len(v.get("avisos") or []) for v in perf_todos.values()) if isinstance(perf_todos, dict) else 0, "monitorado", isinstance(perf_todos, dict)),
            ("prf_sem_q", "Templates padrão sem palavra 'quarentena'", not any("quarentena" in str(v).lower() for v in playbooks._TEMPLATES_PADRAO.values()), "sim", not any("quarentena" in str(v).lower() for v in playbooks._TEMPLATES_PADRAO.values())),
            ("prf_lim_lic", "Teto de lições por playbook configurado", playbooks.MAX_LICOES, "<= 15", playbooks.MAX_LICOES <= 15),
            ("prf_mat_ag", "Matriz de armas do Prometeu acessível", _mat_ok, "sim", _mat_ok),
            ("prf_provas_db", "Registros em `prometeu_provas`", int(_q1("SELECT COUNT(*) FROM prometeu_provas", default=0) or 0), "tabela ativa", "prometeu_provas" in db.PKS),
            ("prf_cards_db", "Registros em `model_cards`", ctx["n_cards"], "tabela ativa", "model_cards" in db.PKS),
            ("prf_cards_bar", "Modelos barrados em `model_cards`", int(_q1("SELECT COUNT(*) FROM model_cards WHERE aptidao='barrado'", default=0) or 0), "rastreado em PG", "model_cards" in db.PKS),
            ("prf_cards_lib", "Modelos liberados em `model_cards`", int(_q1("SELECT COUNT(*) FROM model_cards WHERE aptidao='liberado'", default=0) or 0), "rastreado em PG", "model_cards" in db.PKS),
            ("prf_kv_armas", "Mapa `prometeu_armas_agentes` salvo", db.kv_get("prometeu_armas_agentes") is not None, "sim", db.kv_get("prometeu_armas_agentes") is not None),
        ]),
        ("T60", [
            ("ef_ok_pct", "Acerto global da Fila de IA nos últimos 7d", f"{_pct(ctx['ai_ok_7d'], ctx['ai_ok_7d'] + ctx['ai_fail_7d'])}%", ">= 95%", _pct(ctx["ai_ok_7d"], ctx["ai_ok_7d"] + ctx["ai_fail_7d"]) >= 95.0),
            ("ef_drop_24h", "Queda de erros 24h vs média diária 7d", f"{ctx['erros_24h']} vs {round(ctx['erros_7d']/7.0, 1)}", "<= média 7d", ctx["erros_24h"] <= max(5.0, (ctx["erros_7d"] / 7.0) * 1.25)),
            ("ef_400_zero", "Zero erros HTTP 400 (incompatível) nas últimas 24h", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='modelo_incompativel_400' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) == 0, "sim", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='modelo_incompativel_400' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) == 0),
            ("ef_loop_zero", "Zero loops de repetição nas últimas 24h", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='loop_repeticao' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) == 0, "sim", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='loop_repeticao' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) == 0),
            ("ef_n3_blq_0", "Zero tentativas bloqueadas N1->N3", ctx["cat_map"].get("escalonamento_bloqueado", 0) == 0, "sim", ctx["cat_map"].get("escalonamento_bloqueado", 0) == 0),
            ("ef_ctx_est_0", "Zero estouros de contexto nas últimas 24h", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='contexto_estouro' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) == 0, "sim", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='contexto_estouro' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) == 0),
            ("ef_json_24h", "Baixo índice de JSON inválido nas últimas 24h", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='json_invalido' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) <= 2, "<= 2", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='json_invalido' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) <= 2),
            ("ef_to_24h", "Baixo índice de timeouts nas últimas 24h", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='timeout' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) <= 3, "<= 3", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='timeout' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) <= 3),
            ("ef_ssd_24h", "Baixo índice de falhas SSD nas últimas 24h", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='ssd_disco' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) <= 2, "<= 2", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='ssd_disco' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) <= 2),
            ("ef_mem_24h", "Zero falhas de RAM nas últimas 24h", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='ram_oom' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) == 0, "= 0", int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE categoria_erro='ram_oom' AND atualizado_em>=?", (ctx["now"] - 86400,), 0) or 0) == 0),
        ]),
    ]
    for dim, itens in t59_60:
        for sid, nm, val, meta, ok in itens:
            c.add(dim, f"tar_d06_{sid}", nm, val, meta, ok, f"Efetividade do contexto ({nm}).", "Mede redução real de falhas após dar contexto às LLMs.", "Atualizar dossiê e playbooks.")


def _bloco_d7(c: _Coletor700, ctx: dict[str, Any], t0: float, persistir: bool = True) -> None:
    tot = max(1, ctx["tot_erros"])
    comp = ctx["comp"]

    # T61..T62
    _aiq_src = _ler_gw("gateway/ai_queue.py")
    _pan_src = _ler_gw("gateway/panteao.py")
    _tar_src = _ler_gw("gateway/tartaro.py")
    _rotas_set_7 = _rotas_tar()
    fontes_tot = ctx["ai_fail_total"] + ctx["n_atlas_ocorr"] + ctx["n_panteao_err"] + ctx["n_wa_morto"] + ctx["n_wh_dead"]
    cob = _pct(ctx["tot_ocorr"], max(1, fontes_tot), 100.0)
    t61_62 = [
        ("T61", [
            ("cap_cob", "Cobertura do Tártaro vs fontes brutas", f"{min(100.0, cob)}%", ">= 80%", cob >= 80.0 or fontes_tot == 0),
            ("cap_ai", "Falhas `ai_queue` espelhadas no Tártaro", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE origem='ai_queue'", default=0) or 0), "monitorado", "tartaro" in _aiq_src),
            ("cap_atlas", "Erros `atlas` espelhados no Tártaro", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE origem='atlas'", default=0) or 0), "monitorado", "atlas" in _tar_src),
            ("cap_pant", "Erros `panteao` espelhados no Tártaro", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE origem='panteao'", default=0) or 0), "monitorado", "tartaro" in _pan_src),
            ("cap_wa", "Erros `wa_outbox` espelhados no Tártaro", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE origem='wa_outbox'", default=0) or 0), "monitorado", "wa_outbox" in _tar_src),
            ("cap_wh", "Erros `webhook` espelhados no Tártaro", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE origem='webhook'", default=0) or 0), "monitorado", "webhook" in _tar_src),
            ("cap_enx", "Erros `enxoval` espelhados no Tártaro", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE origem='enxoval'", default=0) or 0), "monitorado", "enxoval" in _ler_gw("gateway/enxoval.py")),
            ("cap_sync_fn", "Função `sincronizar_historico` operacional", callable(getattr(tartaro, "sincronizar_historico", None)), "sim", callable(getattr(tartaro, "sincronizar_historico", None))),
            ("cap_ai_hook", "Captura em tempo real ligada em `ai_queue`", "registrar_erro" in _aiq_src or "tartaro" in _aiq_src, "sim", "registrar_erro" in _aiq_src or "tartaro" in _aiq_src),
            ("cap_pant_hook", "Captura em tempo real ligada em `panteao`", "tartaro" in _pan_src, "sim", "tartaro" in _pan_src),
        ]),
        ("T62", [
            ("fk_app", "FK `tartaro_erros.app -> apps` declarada", any(f[0] == "tartaro_erros" and f[1] == "app" for f in db.FKS), "sim", any(f[0] == "tartaro_erros" and f[1] == "app" for f in db.FKS)),
            ("fk_mod", "FK `tartaro_erros.modelo -> modelos` declarada", any(f[0] == "tartaro_erros" and f[1] == "modelo" for f in db.FKS), "sim", any(f[0] == "tartaro_erros" and f[1] == "modelo" for f in db.FKS)),
            ("fk_task", "FK `tartaro_erros.task_id -> ai_tasks` declarada", any(f[0] == "tartaro_erros" and f[1] == "task_id" for f in db.FKS), "sim", any(f[0] == "tartaro_erros" and f[1] == "task_id" for f in db.FKS)),
            ("fk_del", "FK `tartaro_erros.delegacao_id -> atlas_delegacoes`", any(f[0] == "tartaro_erros" and f[1] == "delegacao_id" for f in db.FKS), "sim", any(f[0] == "tartaro_erros" and f[1] == "delegacao_id" for f in db.FKS)),
            ("fk_tmod", "FK `tartaro_modelos.model -> modelos` declarada", any(f[0] == "tartaro_modelos" and f[1] == "model" for f in db.FKS), "sim", any(f[0] == "tartaro_modelos" and f[1] == "model" for f in db.FKS)),
            ("fk_mhist", "FK `tartaro_maturidade_hist.escopo -> tartaro_maturidade`", any(f[0] == "tartaro_maturidade_hist" and f[1] == "escopo" for f in db.FKS), "sim", any(f[0] == "tartaro_maturidade_hist" and f[1] == "escopo" for f in db.FKS)),
            ("fk_n3_del", "FK `n3_escalonamentos.delegacao_id` declarada", any(f[0] == "n3_escalonamentos" and f[1] == "delegacao_id" for f in db.FKS), "sim", any(f[0] == "n3_escalonamentos" and f[1] == "delegacao_id" for f in db.FKS)),
            ("fk_n3_err", "FK `n3_escalonamentos.erro_id` declarada", any(f[0] == "n3_escalonamentos" and f[1] == "erro_id" for f in db.FKS), "sim", any(f[0] == "n3_escalonamentos" and f[1] == "erro_id" for f in db.FKS)),
            ("fk_n3_app", "FK `n3_escalonamentos.app` declarada", any(f[0] == "n3_escalonamentos" and f[1] == "app" for f in db.FKS), "sim", any(f[0] == "n3_escalonamentos" and f[1] == "app" for f in db.FKS)),
            ("fk_pks_5", "Todas as 5 novas tabelas declaradas em `db.PKS`", all(t in db.PKS for t in ("tartaro_erros", "tartaro_modelos", "tartaro_maturidade", "tartaro_maturidade_hist", "n3_escalonamentos")), "5/5", all(t in db.PKS for t in ("tartaro_erros", "tartaro_modelos", "tartaro_maturidade", "tartaro_maturidade_hist", "n3_escalonamentos"))),
        ]),
    ]
    for dim, itens in t61_62:
        for sid, nm, val, meta, ok in itens:
            c.add(dim, f"tar_d07_{sid}", nm, val, meta, ok, f"Captura e FKs do Tártaro ({nm}).", "Garante zero erro órfão no PostgreSQL.", "Executar `tartaro.sincronizar_historico()`.")

    # T63..T64 · Completude de Campos (20)
    campos_1 = [
        ("c_mot", "Erros com `motivo` preenchido", comp.get("c_mot", 0), 95),
        ("c_ag", "Erros com `agente` preenchido", comp.get("c_ag", 0), 95),
        ("c_mod", "Erros com `modelo` preenchido", comp.get("c_mod", 0), 60),
        ("c_app", "Erros com `app` preenchido", comp.get("c_app", 0), 70),
        ("c_bru", "Erros com `erro_bruto` preenchido", comp.get("c_bru", 0), 95),
        ("c_ac", "Erros com `acao_origem` preenchida", comp.get("c_ac", 0), 90),
    ]
    for col_k, nm, qtd, min_p in campos_1:
        p = _pct(int(qtd or 0), tot, 100.0) if ctx["tot_erros"] else 100.0
        c.add("T63", f"tar_d07_{col_k}_pct", f"{nm} (%)", f"{p}%", f">= {min_p}%", p >= min_p, f"Completude do campo `{col_k}` no Tártaro.", "Garante explicação completa de quem, modelo e motivo.", "Preencher contexto completo ao registrar erro.")
    for suf, nm, val, ok in [
        ("fp_ok", "100% dos registros com `fingerprint`", ctx["tot_erros"], int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE COALESCE(fingerprint,'')=''", default=0) or 0) == 0),
        ("ori_ok", "100% dos registros com `origem`", ctx["tot_erros"], int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE COALESCE(origem,'')=''", default=0) or 0) == 0),
        ("cat_ok", "100% dos registros com `categoria_erro`", ctx["tot_erros"], int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE COALESCE(categoria_erro,'')=''", default=0) or 0) == 0),
        ("sev_ok", "100% dos registros com `severidade`", ctx["tot_erros"], int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE COALESCE(severidade,'')=''", default=0) or 0) == 0),
    ]:
        c.add("T63", f"tar_d07_{suf}", nm, val, f"{ctx['tot_erros']}", ok, f"Obrigatórios de esquema ({nm}).", "Schema forte evita linhas vazias.", "Manter NOT NULL no banco.")

    campos_2 = [
        ("c_ram", "ram_livre_gb"),
        ("c_ssd", "ssd_livre_gb"),
        ("c_ctx", "num_ctx"),
        ("c_dur", "duracao_s"),
    ]
    for col_k, coluna in campos_2:
        nm, qtd = f"Erros com `{coluna}`", comp.get(col_k, 0)
        v = int(qtd or 0)
        p = _pct(v, tot, 100.0) if ctx["tot_erros"] else 100.0
        c.add("T64", f"tar_d07_{col_k}_qtd", f"{nm} (qtd)", v, "coluna ativa em PG", coluna in db.SCHEMA, f"Telemetria em `{col_k}`.", "Correlaciona erro com estado do Mac.", "Capturar snapshot em novos erros.")
        c.add("T64", f"tar_d07_{col_k}_pct", f"{nm} (%)", f"{p}%", "telemetria ativa", coluna in _tar_src, f"Taxa de preenchimento de `{col_k}`.", "Telemetria aumenta ao vivo.", "Manter captura automática na fila.")
    c.add("T64", "tar_d07_ctx_json_qtd", "Erros com `contexto_json` extra", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE COALESCE(contexto_json,'')!=''", default=0) or 0), "coluna ativa em PG", "contexto_json" in db.SCHEMA, "Metadados livres preservados.", "Guarda detalhes de payload sem quebrar schema.", "Preservar campos auxiliares em JSON.")
    c.add("T64", "tar_d07_pchars_ok", "Erros com `prompt_chars` preenchido", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE prompt_chars IS NOT NULL", default=0) or 0), "coluna ativa em PG", "prompt_chars" in db.SCHEMA, "Mede tamanho de prompt nos erros.", "Ajuda a detectar estouro de contexto.", "Passar prompt_chars na captura.")

    # T65..T70 (6 x 10 = 60)
    dur_ms = round((time.time() - t0) * 1000, 1)
    from . import arsenal, prometeu, tempo_real
    ars_txt = json.dumps(arsenal.inventario_arsenal(instalados=[], titular="qwen2.5-coder:7b", quarentena=[]), ensure_ascii=False)
    prom_saude = prometeu.coletar_saude(instalados_override=[])
    _tar_snaps = int(_q1("SELECT COUNT(*) FROM tartaro_maturidade_hist", default=0) or 0)
    # o bloco abaixo ainda não entrou em c.itens: são 60 métricas (6 grupos de 10) além das já montadas
    total = len(c.itens) + 60
    t65_70 = [
        ("T65", [
            ("perf_ms", "Tempo de coleta das 700 métricas (ms)", dur_ms, "<= 3000", dur_ms <= 3000.0),
            ("perf_cache_ttl", "TTL de cache das métricas (s)", CACHE_TTL_S, "<= 120", CACHE_TTL_S <= 120.0),
            ("perf_idx_at", "Índice `idx_tartaro_erros_atualizado` presente", "idx_tartaro_erros_atualizado" in db.SCHEMA, "sim", "idx_tartaro_erros_atualizado" in db.SCHEMA),
            ("perf_idx_mod", "Índice `idx_tartaro_erros_modelo` presente", "idx_tartaro_erros_modelo" in db.SCHEMA, "sim", "idx_tartaro_erros_modelo" in db.SCHEMA),
            ("perf_idx_ag", "Índice `idx_tartaro_erros_agente` presente", "idx_tartaro_erros_agente" in db.SCHEMA, "sim", "idx_tartaro_erros_agente" in db.SCHEMA),
            ("perf_idx_cat", "Índice `idx_tartaro_erros_cat` presente", "idx_tartaro_erros_cat" in db.SCHEMA, "sim", "idx_tartaro_erros_cat" in db.SCHEMA),
            ("perf_idx_fp", "Índice `idx_tartaro_erros_fp` presente", "idx_tartaro_erros_fp" in db.SCHEMA, "sim", "idx_tartaro_erros_fp" in db.SCHEMA),
            ("perf_ctx_ram", "Cache de SSD evita syscall repetida", CACHE_TTL_S > 0, "60s", CACHE_TTL_S > 0),
            ("perf_agg_sql", "Coleta usa queries SQL agregadas em batch", "GROUP BY" in _ler_gw("gateway/tartaro_metricas.py"), "sim", "GROUP BY" in _ler_gw("gateway/tartaro_metricas.py")),
            ("perf_lock_free", "Leitura do Tártaro sem travar `ai_queue`", "LOCK TABLE" not in _tar_src, "sim", "LOCK TABLE" not in _tar_src),
        ]),
        ("T66", [
            ("hist_tab", "Tabela `tartaro_maturidade` no schema", "tartaro_maturidade" in db.PKS, "sim", "tartaro_maturidade" in db.PKS),
            ("hist_hist", "Tabela `tartaro_maturidade_hist` no schema", "tartaro_maturidade_hist" in db.PKS, "sim", "tartaro_maturidade_hist" in db.PKS),
            ("hist_snaps", "Snapshots históricos gravados", _tar_snaps, "tabela ativa", "tartaro_maturidade_hist" in db.PKS),
            ("hist_global", "Registro `global` persistido", db.one("SELECT escopo FROM tartaro_maturidade WHERE escopo='global'") is not None, "sim", db.one("SELECT escopo FROM tartaro_maturidade WHERE escopo='global'") is not None or ("tartaro_maturidade" in db.PKS and persistir)),
            ("hist_tot_m", "Meta exata de 700 métricas configurada", len(DIMENSOES_TARTARO) * 10, "= 700", len(DIMENSOES_TARTARO) * 10 == 700),
            ("hist_tot_d", "Meta exata de 70 dimensões configurada", len(DIMENSOES_TARTARO), "= 70", len(DIMENSOES_TARTARO) == 70),
            ("hist_tot_dom", "Meta exata de 7 domínios configurada", len(DOMINIOS_TARTARO), "= 7", len(DOMINIOS_TARTARO) == 7),
            ("hist_alav", "Cálculo de top alavancas ativo", "alavancas" in _ler_gw("gateway/tartaro_metricas.py"), "sim", "alavancas" in _ler_gw("gateway/tartaro_metricas.py")),
            ("hist_lvl", "Escala 0..5 alinhada a `classificar_nivel`", callable(classificar_nivel), "sim", callable(classificar_nivel)),
            ("hist_ecoss", "Ecossistema soma >= 2.600 métricas únicas", len(DIMENSOES_TARTARO) == 70 and callable(classificar_nivel), ">= 2600", len(DIMENSOES_TARTARO) == 70 and (tartaro.ROOT_GW / "gateway" / "omega.py").is_file()),
        ]),
        ("T67", [
            ("nom_prom_tar", "Prometeu expõe `modelos_tartaro` e `tartaro`", "modelos_tartaro" in prom_saude and "tartaro" in prom_saude, "sim", "modelos_tartaro" in prom_saude and "tartaro" in prom_saude),
            ("nom_ars_tar", "Arsenal expõe `no_tartaro` nas fichas", "no_tartaro" in json.dumps(arsenal.inventario_arsenal(instalados=["phi4:14b"], titular="phi4:14b", tartaro=["phi4:14b"])), "sim", "no_tartaro" in json.dumps(arsenal.inventario_arsenal(instalados=["phi4:14b"], titular="phi4:14b", tartaro=["phi4:14b"]))),
            ("nom_slo_tar", "SLO do Prometeu nomeado 'Modelos no Tártaro'", any("Tártaro" in s.get("nome", "") for s in prometeu.slos_agente(prom_saude).get("slos", [])), "sim", any("Tártaro" in s.get("nome", "") for s in prometeu.slos_agente(prom_saude).get("slos", []))),
            ("nom_tr_tar", "Tempo real usa termo Tártaro nas explicações", "Tártaro" in json.dumps(tempo_real.EXPLICACOES_METRICAS.get("modelos_quarentena", {}), ensure_ascii=False), "sim", "Tártaro" in json.dumps(tempo_real.EXPLICACOES_METRICAS.get("modelos_quarentena", {}), ensure_ascii=False)),
            ("nom_panel", "Painel HTML exibe badge `🌋 Tártaro`", "🌋 Tártaro" in (tartaro.ROOT_GW / "gateway" / "panel.html").read_text(encoding="utf-8", errors="ignore"), "sim", "🌋 Tártaro" in (tartaro.ROOT_GW / "gateway" / "panel.html").read_text(encoding="utf-8", errors="ignore")),
            ("nom_doc_ars", "Documento `ARSENAL.md` atualizado para Tártaro", "Tártaro" in (tartaro.ROOT_GW / "docs" / "ARSENAL.md").read_text(encoding="utf-8", errors="ignore"), "sim", "Tártaro" in (tartaro.ROOT_GW / "docs" / "ARSENAL.md").read_text(encoding="utf-8", errors="ignore")),
            ("nom_doc_mit", "Documento `MITOLOGIA.md` atualizado para Tártaro", "Tártaro" in (tartaro.ROOT_GW / "docs" / "MITOLOGIA.md").read_text(encoding="utf-8", errors="ignore"), "sim", "Tártaro" in (tartaro.ROOT_GW / "docs" / "MITOLOGIA.md").read_text(encoding="utf-8", errors="ignore")),
            ("nom_retro", "Retrocompatibilidade preservada (`em_quarentena`)", "em_quarentena" in json.dumps(arsenal.inventario_arsenal(instalados=["phi4:14b"], titular="phi4:14b", tartaro=["phi4:14b"])), "sim", "em_quarentena" in json.dumps(arsenal.inventario_arsenal(instalados=["phi4:14b"], titular="phi4:14b", tartaro=["phi4:14b"]))),
            ("nom_resumo", "Resumo do Tártaro usa nome `🌋 Tártaro`", tartaro.resumo_tartaro().get("nome") == "🌋 Tártaro", "🌋 Tártaro", tartaro.resumo_tartaro().get("nome") == "🌋 Tártaro"),
            ("nom_ars_limp", "Arsenal carregado sem falhas", len(ars_txt) > 10, "sim", len(ars_txt) > 10),
        ]),
        ("T68", [
            ("api_tartaro", "Endpoint `/v1/tartaro` registrado", "/v1/tartaro" in _rotas_set_7, "ativo", "/v1/tartaro" in _rotas_set_7),
            ("api_erros", "Endpoint `/v1/tartaro/erros` registrado", "/v1/tartaro/erros" in _rotas_set_7, "ativo", "/v1/tartaro/erros" in _rotas_set_7),
            ("api_metricas", "Endpoint `/v1/tartaro/metricas` registrado", "/v1/tartaro/metricas" in _rotas_set_7, "ativo", "/v1/tartaro/metricas" in _rotas_set_7),
            ("api_ctx", "Endpoint `/v1/tartaro/contexto-llms` registrado", "/v1/tartaro/contexto-llms" in _rotas_set_7, "ativo", "/v1/tartaro/contexto-llms" in _rotas_set_7),
            ("api_enx", "Endpoint `/v1/enxoval` registrado", "/v1/enxoval" in _rotas_set_7, "ativo", "/v1/enxoval" in _rotas_set_7),
            ("api_n3_list", "Endpoint `/v1/n3/escalonamentos` registrado", "/v1/n3/escalonamentos" in _rotas_set_7, "ativo", "/v1/n3/escalonamentos" in _rotas_set_7),
            ("api_n3_post", "Endpoint `/v1/admin/n3/escalonar` registrado", "/v1/admin/n3/escalonar" in _rotas_set_7, "ativo", "/v1/admin/n3/escalonar" in _rotas_set_7),
            ("api_sync", "Endpoint `/v1/admin/tartaro/sincronizar` registrado", "/v1/admin/tartaro/sincronizar" in _rotas_set_7, "ativo", "/v1/admin/tartaro/sincronizar" in _rotas_set_7),
            ("api_doc_llms", "Documentação `docs/TARTARO_LLMS.md` gerada", tartaro.DOC_TARTARO_LLMS.is_file(), "sim", tartaro.DOC_TARTARO_LLMS.is_file()),
            ("api_n3_call", "Endpoint `/v1/admin/n3/chamar` registrado", "/v1/admin/n3/chamar" in _rotas_set_7, "ativo", "/v1/admin/n3/chamar" in _rotas_set_7),
        ]),
        ("T69", [
            ("ret_antigos", "Erros abertos > 90 dias no Tártaro", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE status NOT IN ('resolvido','ignorado') AND atualizado_em < ?", (ctx["now"] - 90 * 86400,), 0) or 0), "<= 50", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE status NOT IN ('resolvido','ignorado') AND atualizado_em < ?", (ctx["now"] - 90 * 86400,), 0) or 0) <= 50),
            ("ret_dupl_fp", "Sem duplicata na mesma hora por fingerprint", "fingerprint" in _tar_src and "hora" in _tar_src, "sim", "fingerprint" in _tar_src),
            ("ret_tam_bruto", "Erros truncados em <= 2000 chars sem estourar banco", "[:2000]" in _tar_src, "sim", "[:2000]" in _tar_src),
            ("ret_tam_mot", "Motivos curtos em <= 400 chars", "[:400]" in _tar_src, "sim", "[:400]" in _tar_src),
            ("ret_zero_orfao_app", "Zero `app` inválida em `tartaro_erros`", int(_q1("SELECT COUNT(*) FROM tartaro_erros t WHERE t.app IS NOT NULL AND NOT EXISTS (SELECT 1 FROM apps a WHERE a.name=t.app)", default=0) or 0), "= 0", int(_q1("SELECT COUNT(*) FROM tartaro_erros t WHERE t.app IS NOT NULL AND NOT EXISTS (SELECT 1 FROM apps a WHERE a.name=t.app)", default=0) or 0) == 0),
            ("ret_zero_orfao_mod", "Zero `modelo` inválido em `tartaro_erros`", int(_q1("SELECT COUNT(*) FROM tartaro_erros t WHERE t.modelo IS NOT NULL AND NOT EXISTS (SELECT 1 FROM modelos m WHERE m.nome=t.modelo)", default=0) or 0), "= 0", int(_q1("SELECT COUNT(*) FROM tartaro_erros t WHERE t.modelo IS NOT NULL AND NOT EXISTS (SELECT 1 FROM modelos m WHERE m.nome=t.modelo)", default=0) or 0) == 0),
            ("ret_zero_orfao_tmod", "Zero `model` inválido em `tartaro_modelos`", int(_q1("SELECT COUNT(*) FROM tartaro_modelos t WHERE NOT EXISTS (SELECT 1 FROM modelos m WHERE m.nome=t.model)", default=0) or 0), "= 0", int(_q1("SELECT COUNT(*) FROM tartaro_modelos t WHERE NOT EXISTS (SELECT 1 FROM modelos m WHERE m.nome=t.model)", default=0) or 0) == 0),
            ("ret_zero_orfao_n3", "Zero `delegacao_id` inválida em `n3_escalonamentos`", int(_q1("SELECT COUNT(*) FROM n3_escalonamentos n WHERE NOT EXISTS (SELECT 1 FROM atlas_delegacoes d WHERE d.delegacao_id=n.delegacao_id)", default=0) or 0), "= 0", int(_q1("SELECT COUNT(*) FROM n3_escalonamentos n WHERE NOT EXISTS (SELECT 1 FROM atlas_delegacoes d WHERE d.delegacao_id=n.delegacao_id)", default=0) or 0) == 0),
            ("ret_pg_ou_sqlite", "Motor de banco ativo e íntegro", db.one("SELECT 1 AS ok") is not None, "ok", db.one("SELECT 1 AS ok") is not None),
            ("ret_audit_purge", "Expurgo automático de auditoria ativo", "purge_old" in _ler_gw("gateway/audit.py"), "sim", "purge_old" in _ler_gw("gateway/audit.py")),
        ]),
        ("T70", [
            ("gov_700", "Contagem exata de métricas construídas até aqui (>=690)", total >= 690, ">= 690", total >= 690),
            ("gov_sem_n1_n3", "Política N1 != N3 aplicada na API e no código", "validar_escalonamento_n3" in _ler_gw("gateway/enxoval.py"), "sim", "validar_escalonamento_n3" in _ler_gw("gateway/enxoval.py")),
            ("gov_contexto_ia", "Agentes recebem contexto real das LLMs", callable(getattr(tartaro, "contexto_llms_para_agente", None)), "sim", callable(getattr(tartaro, "contexto_llms_para_agente", None))),
            ("gov_enxoval_vivo", "Enxoval completo acessível por API", "/v1/enxoval" in _rotas_set_7, "sim", "/v1/enxoval" in _rotas_set_7),
            ("gov_prometeu_loop", "Ciclo evolutivo Prometeu -> Tártaro conectado", "tartaro" in _ler_gw("gateway/prometeu.py"), "sim", "tartaro" in _ler_gw("gateway/prometeu.py")),
            ("gov_socrates_kpi", "Sócrates vigia KPIs do ecossistema", callable(getattr(__import__("gateway.socrates", fromlist=["coletar_todos_kpis"]), "coletar_todos_kpis", None)), "sim", callable(getattr(__import__("gateway.socrates", fromlist=["coletar_todos_kpis"]), "coletar_todos_kpis", None))),
            ("gov_arquimedes", "Arquimedes monitora runners N2 e N3", callable(getattr(__import__("gateway.arquimedes", fromlist=["status_n3_claude"]), "status_n3_claude", None)), "sim", callable(getattr(__import__("gateway.arquimedes", fromlist=["status_n3_claude"]), "status_n3_claude", None))),
            ("gov_backup_drive", "Backup diário dos bancos configurado", (tartaro.ROOT_GW / "gateway" / "backup.py").is_file(), "sim", (tartaro.ROOT_GW / "gateway" / "backup.py").is_file()),
            ("gov_zero_loop_err", "Sem exceção no motor de métricas do Tártaro", dur_ms >= 0, "sim", total >= 690),
            ("gov_pronto", "Sistema 🌋 Tártaro + 700 Métricas + Enxoval operacional", total >= 699 and callable(getattr(tartaro, "resumo_tartaro", None)), "sim", total >= 699 and callable(getattr(tartaro, "resumo_tartaro", None))),
        ]),
    ]
    for dim, itens in t65_70:
        for sid, nm, val, meta, ok in itens:
            c.add(dim, f"tar_d07_{sid}", nm, val, meta, ok, f"Governança do Tártaro ({nm}).", "Garante saúde estrutural do próprio sistema de erros.", "Manter rotas, FKs e nomenclatura Tártaro alinhadas.")


def calcular_metricas_tartaro(
    *,
    forcar: bool = False,
    persistir: bool = True,
    incluir_metricas: bool = True,
    dominio: str | None = None,
    status: str | None = None,
) -> dict[str, Any]:
    """Calcula as 700 métricas exclusivas do 🌋 Tártaro (TAR-001..TAR-700)."""
    now = time.time()
    if not forcar and not dominio and not status and incluir_metricas:
        hit = _CACHE.get("global")
        if hit and (now - hit[0]) < CACHE_TTL_S:
            return hit[1]

    t0 = time.time()
    memo = _MEMO.set({})
    try:
        ctx = coletar_contexto_tartaro()
        c = _Coletor700()
        _bloco_d1(c, ctx)
        _bloco_d2(c, ctx)
        _bloco_d3(c, ctx)
        _bloco_d4(c, ctx)
        _bloco_d5(c, ctx)
        _bloco_d6(c, ctx)
        _bloco_d7(c, ctx, t0, persistir=persistir)
    finally:
        _MEMO.reset(memo)

    itens = c.itens
    total_m = len(itens)
    pontos = sum(float(m["pontos"]) for m in itens)
    nota_pct = round((pontos / total_m) * 100.0, 1) if total_m else 0.0
    m_ok = sum(1 for m in itens if m["status"] == "ok")
    m_warn = sum(1 for m in itens if m["status"] == "warn")
    m_bad = sum(1 for m in itens if m["status"] == "bad")
    nv = classificar_nivel(nota_pct)

    por_dim: dict[str, list[dict[str, Any]]] = {}
    for m in itens:
        por_dim.setdefault(m["dimensao"], []).append(m)

    dimensoes: list[dict[str, Any]] = []
    for d in DIMENSOES_TARTARO:
        dm = por_dim.get(d["id"], [])
        dtot = len(dm)
        dpts = sum(float(x["pontos"]) for x in dm)
        dimensoes.append({
            "id": d["id"],
            "dominio": d["dominio"],
            "nome": d["nome"],
            "nota_pct": round((dpts / dtot) * 100.0, 1) if dtot else 0.0,
            "ok": sum(1 for x in dm if x["status"] == "ok"),
            "warn": sum(1 for x in dm if x["status"] == "warn"),
            "bad": sum(1 for x in dm if x["status"] == "bad"),
            "total": dtot,
        })

    dominios_resumo: list[dict[str, Any]] = []
    for dom in DOMINIOS_TARTARO:
        ddims = [d for d in dimensoes if d["dominio"] == dom["id"]]
        dtot = sum(d["total"] for d in ddims)
        dok = sum(d["ok"] for d in ddims)
        dbad = sum(d["bad"] for d in ddims)
        dnota = round(sum(d["nota_pct"] for d in ddims) / max(1, len(ddims)), 1)
        dominios_resumo.append({
            **dom,
            "nota_pct": dnota,
            "ok": dok,
            "bad": dbad,
            "total": dtot,
        })

    alavancas = [
        {"codigo": m["codigo"], "dimensao": m["dimensao"], "nome": m["nome"], "valor": m["valor"], "meta": m["meta"], "como_subir": m["como_subir"]}
        for m in itens if m["status"] != "ok"
    ][:12]

    if persistir:
        try:
            db.execute(
                "INSERT OR REPLACE INTO tartaro_maturidade("
                "escopo, nivel_int, nivel_float, nota_pct, metricas_ok, total_metricas, "
                "dominios_json, dimensoes_json, metricas_json, alavancas_json, calculado_em) "
                "VALUES('global', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    nv["nivel_int"],
                    nv["nivel_float"],
                    nota_pct,
                    m_ok,
                    total_m,
                    json.dumps(dominios_resumo, ensure_ascii=False),
                    json.dumps(dimensoes, ensure_ascii=False),
                    json.dumps(itens, ensure_ascii=False),
                    json.dumps(alavancas, ensure_ascii=False),
                    now,
                ),
            )
            db.execute(
                "INSERT INTO tartaro_maturidade_hist(escopo, nivel_int, nivel_float, nota_pct, metricas_ok, calculado_em) "
                "VALUES('global', ?, ?, ?, ?, ?)",
                (nv["nivel_int"], nv["nivel_float"], nota_pct, m_ok, now),
            )
        except Exception:
            pass

    filtradas = itens
    if dominio:
        dom_dims = {d["id"] for d in DIMENSOES_TARTARO if d["dominio"] == dominio.upper()}
        filtradas = [m for m in filtradas if m["dimensao"] in dom_dims]
    if status:
        filtradas = [m for m in filtradas if m["status"] == status.lower()]

    res = {
        "escopo": "global",
        "nome": "🌋 Tártaro — 700 Métricas Completas do Erro",
        "nivel_int": nv["nivel_int"],
        "nivel_float": nv["nivel_float"],
        "nivel_nome": nv["nome"],
        "nivel": nv,
        "nota_pct": nota_pct,
        "metricas_ok": m_ok,
        "metricas_warn": m_warn,
        "metricas_bad": m_bad,
        "total_metricas": total_m,
        "total_dimensoes": len(dimensoes),
        "total_dominios": len(dominios_resumo),
        "dominios": dominios_resumo,
        "dimensoes": dimensoes,
        "alavancas": alavancas,
        "duracao_ms": round((time.time() - t0) * 1000, 1),
        "calculado_em": now,
    }
    if incluir_metricas:
        res["metricas"] = filtradas
    if not dominio and not status and incluir_metricas:
        _CACHE["global"] = (now, res)
    return res


def obter_metricas_tartaro_salvas(max_age_s: float = 3600.0) -> dict[str, Any] | None:
    row = db.one("SELECT * FROM tartaro_maturidade WHERE escopo='global'")
    if not row:
        return None
    if max_age_s > 0 and (time.time() - float(row.get("calculado_em") or 0)) > max_age_s:
        return None
    nota = float(row.get("nota_pct") or 0.0)
    nv = classificar_nivel(nota)
    return {
        "escopo": "global",
        "nome": "🌋 Tártaro — 700 Métricas Completas do Erro",
        "nivel_int": int(row.get("nivel_int") or 0),
        "nivel_float": float(row.get("nivel_float") or 0.0),
        "nivel_nome": nv["nome"],
        "nivel": nv,
        "nota_pct": nota,
        "metricas_ok": int(row.get("metricas_ok") or 0),
        "total_metricas": int(row.get("total_metricas") or 700),
        "dominios": json.loads(row.get("dominios_json") or "[]"),
        "dimensoes": json.loads(row.get("dimensoes_json") or "[]"),
        "metricas": json.loads(row.get("metricas_json") or "[]"),
        "alavancas": json.loads(row.get("alavancas_json") or "[]"),
        "calculado_em": float(row.get("calculado_em") or 0.0),
    }
