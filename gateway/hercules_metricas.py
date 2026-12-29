"""Motor de 100 Métricas Exclusivas do 💪 Hércules (10 Dimensões HC01–HC10 × 10 Métricas = HRC-001..HRC-100).

Mede ponta a ponta a saúde, eficácia, segurança e autonomia do Hércules e do parceiro 🛡️ Iolau:
  HC01: Despacho, Agenda & Higiene (`launchd`, lock, worktrees, cadência)
  HC02: Pauta do Olimpo & Seleção do Tártaro (peso, leis, Sócrates, cooldown)
  HC03: Motores NVIDIA, Forja & Pista Expressa (armas, taxa 24h, latência)
  HC04: N2 Claude (Assinatura) & Política de Uso (login, teto diário, custo)
  HC05: Oficina Segura, Leitura & Travas de Código (escopo, paginação, testes)
  HC06: Aplicação Segura, Cherry-pick & Reinício (sujos, fallback, reversão)
  HC07: Eficácia Real no Tártaro & Conferência 20h (vencidos, parciais, Sócrates)
  HC08: Parceiro Iolau, Socorro & Continuidade (cobertura Hércules + Asclépio)
  HC09: Banco Relacional, Auditoria & Contrato HTTP (tabelas, FKs, rotas)
  HC10: Painel, Testes Automatizados & Governança (UI, suítes, histórico)
"""
from __future__ import annotations

import inspect
import json
import time
from pathlib import Path
from typing import Any

from . import db, forja_nvidia, hercules, iolau, nvidia, olimpo
from .maturidade.base import Coletor, classificar_nivel

AGENTE = "hercules"
PREFIXO = "HRC"
CACHE_TTL_S = 60.0
_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}

DIMENSOES_HERCULES: tuple[dict[str, str], ...] = (
    {"id": "HC01", "nome": "HC01 · Despacho, Agenda & Higiene"},
    {"id": "HC02", "nome": "HC02 · Pauta do Olimpo & Seleção Tártaro"},
    {"id": "HC03", "nome": "HC03 · Motores NVIDIA, Forja & Pista Expressa"},
    {"id": "HC04", "nome": "HC04 · N2 Claude (Assinatura) & Política"},
    {"id": "HC05", "nome": "HC05 · Oficina Segura, Leitura & Travas"},
    {"id": "HC06", "nome": "HC06 · Aplicação Segura & Reinício"},
    {"id": "HC07", "nome": "HC07 · Eficácia no Tártaro & Conferência"},
    {"id": "HC08", "nome": "HC08 · Parceiro Iolau & Socorro Contínuo"},
    {"id": "HC09", "nome": "HC09 · Banco Relacional, Auditoria & Rotas"},
    {"id": "HC10", "nome": "HC10 · Painel, Testes & Governança"},
)


def limpar_cache() -> None:
    _CACHE.clear()


def _q1(sql: str, params: tuple = (), default: Any = 0) -> Any:
    try:
        r = db.one(sql, params)
        if not r:
            return default
        return next(iter(r.values()))
    except Exception:
        return default


def _qall(sql: str, params: tuple = ()) -> list[dict[str, Any]]:
    try:
        return db.query(sql, params)
    except Exception:
        return []


def _src(obj: Any) -> str:
    try:
        return inspect.getsource(obj)
    except Exception:
        return ""


def _rotas_app() -> set[str]:
    try:
        from . import main
        caminhos: set[str] = set()
        for r in main.app.routes:
            p = getattr(r, "path", None)
            if p:
                caminhos.add(p)
            sub = getattr(r, "routes", None) or getattr(getattr(r, "original_router", None), "routes", None)
            if sub:
                for sr in sub:
                    sp = getattr(sr, "path", None)
                    if sp:
                        caminhos.add(sp)
        return caminhos
    except Exception:
        return set()


def _coletar_contexto() -> dict[str, Any]:
    now = time.time()
    h24 = now - 86400
    d7 = now - 7 * 86400
    hercules._tabela()
    iolau._tabela()

    raiz = Path(__file__).resolve().parent.parent
    trabs = _qall("SELECT * FROM hercules_trabalhos ORDER BY criado_em DESC LIMIT 200")
    trabs_24 = [t for t in trabs if float(t.get("criado_em") or 0) >= h24]
    trabs_7d = [t for t in trabs if float(t.get("criado_em") or 0) >= d7]
    acoes_iolau = _qall("SELECT * FROM iolau_acoes ORDER BY criado_em DESC LIMIT 100")

    and_h = db.kv_get(hercules.ANDAMENTO, None)
    and_i = db.kv_get(iolau.ANDAMENTO, None)
    orfaos_obra = [p.name for p in hercules.OBRA.iterdir() if p.is_dir()] if hercules.OBRA.is_dir() else []

    ai_24 = db.one(
        "SELECT COUNT(*) AS tot, "
        "SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) AS ok, "
        "SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END) AS fail, "
        "AVG(CASE WHEN status='completed' THEN duration_s END) AS avg_s "
        "FROM ai_tasks WHERE created_at >= ? AND category IN ('hercules', 'iolau')",
        (h24,),
    ) or {}

    try:
        armas = forja_nvidia.armas("codigo", "hercules")
    except Exception:
        armas = []
    provas_ok = int(_q1(
        "SELECT COUNT(DISTINCT modelo) FROM prometeu_nvidia_provas "
        "WHERE necessidade='codigo' AND ok=1 AND criado_em >= ?",
        (now - forja_nvidia.VALIDADE_S,),
        0,
    ) or 0)

    erros_herc_ab = int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE origem='hercules' AND status='aberto'", (), 0) or 0)
    erros_herc_res = int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE origem='hercules' AND status='resolvido'", (), 0) or 0)
    erros_iolau_ab = int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE origem='iolau' AND status='aberto'", (), 0) or 0)
    tartaro_ab = int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE status='aberto'", (), 0) or 0)
    tartaro_ocorr = int(_q1("SELECT COALESCE(SUM(ocorrencias),0) FROM tartaro_erros WHERE status='aberto'", (), 0) or 0)

    nota_soc = db.kv_get("socrates_nota", None) or {}
    soc_tot = int(nota_soc.get("total") or 0)
    soc_bons = int(nota_soc.get("bons") or 0)

    audit_cnt = int(_q1("SELECT COUNT(*) FROM audit_events WHERE module IN ('hercules','iolau')", (), 0) or 0)
    hist_cnt = int(_q1("SELECT COUNT(*) FROM agente_maturidade_hist WHERE agente='hercules'", (), 0) or 0)

    try:
        fams = hercules.familias()
        prox = hercules.escolher(fams, agora=now)
        prox_ok = True
    except Exception:
        fams, prox, prox_ok = [], None, False

    try:
        est = hercules.estado()
    except Exception:
        est = {}

    return {
        "now": now,
        "h24": h24,
        "d7": d7,
        "raiz": raiz,
        "trabs": trabs,
        "trabs_24": trabs_24,
        "trabs_7d": trabs_7d,
        "acoes_iolau": acoes_iolau,
        "and_h": and_h,
        "and_i": and_i,
        "orfaos_obra": orfaos_obra,
        "ai_24": ai_24,
        "armas": armas,
        "provas_ok": provas_ok,
        "erros_herc_ab": erros_herc_ab,
        "erros_herc_res": erros_herc_res,
        "erros_iolau_ab": erros_iolau_ab,
        "tartaro_ab": tartaro_ab,
        "tartaro_ocorr": tartaro_ocorr,
        "soc_tot": soc_tot,
        "soc_bons": soc_bons,
        "audit_cnt": audit_cnt,
        "hist_cnt": hist_cnt,
        "fams": fams,
        "prox": prox,
        "prox_ok": prox_ok,
        "est": est,
        "rotas": _rotas_app(),
    }


def _ler(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""
    except Exception:
        return ""


def calcular_maturidade_hercules(
    *,
    forcar: bool = False,
    persistir: bool = True,
    dimensao: str | None = None,
    status: str | None = None,
    incluir_metricas: bool = True,
) -> dict[str, Any]:
    """Calcula e persiste as 100 métricas exclusivas do 💪 Hércules (HRC-001..HRC-100)."""
    t0 = time.time()
    cached = _CACHE.get(AGENTE)
    if not forcar and cached and (t0 - cached[0]) < CACHE_TTL_S and not dimensao and not status and incluir_metricas:
        return cached[1]

    ctx = _coletar_contexto()
    now = ctx["now"]
    raiz: Path = ctx["raiz"]
    trabs = ctx["trabs"]
    trabs_24 = ctx["trabs_24"]
    trabs_7d = ctx["trabs_7d"]
    acoes_iolau = ctx["acoes_iolau"]
    rotas: set[str] = ctx["rotas"]

    src_herc = _ler(raiz / "gateway" / "hercules.py")
    src_nv = _ler(raiz / "gateway" / "nvidia.py")
    src_iolau = _ler(raiz / "gateway" / "iolau.py")
    src_aiq = _ler(raiz / "gateway" / "ai_queue.py")
    src_js = _ler(raiz / "gateway" / "static" / "hercules_painel.js")
    plist_h_txt = _ler(raiz / "launchd" / "com.flose.gateway-hercules.plist")
    plist_i_txt = _ler(raiz / "launchd" / "com.flose.gateway-iolau.plist")
    plist_h_inst = (Path.home() / "Library" / "LaunchAgents" / "com.flose.gateway-hercules.plist").is_file()
    plist_i_inst = (Path.home() / "Library" / "LaunchAgents" / "com.flose.gateway-iolau.plist").is_file()

    c = Coletor(PREFIXO)

    # ---------------- HC01: Despacho, Agenda & Higiene (HRC-001..HRC-010)
    c.add("HC01", "hc01_modulo_presente", "Módulo `gateway/hercules.py` presente no núcleo",
          "presente" if bool(src_herc) else "ausente", "presente", bool(src_herc),
          "Verifica a existência do motor principal do Hércules no repositório.",
          "Sem o módulo, o conserto autônomo da infraestrutura do Gateway não existe.",
          "Manter `gateway/hercules.py` versionado.", nv=1)
    c.add("HC01", "hc01_plist_repo", "Plist `launchd/com.flose.gateway-hercules.plist` versionado",
          "presente" if bool(plist_h_txt) else "ausente", "presente", bool(plist_h_txt),
          "Manifesto launchd versionado para execução periódica do Hércules.",
          "Permite reinstalar o serviço de forma reproduzível.",
          "Versionar `launchd/com.flose.gateway-hercules.plist`.", nv=1)
    c.add("HC01", "hc01_plist_instalado", "Serviço Hércules instalado em `~/Library/LaunchAgents`",
          "instalado" if plist_h_inst else "ausente", "instalado", plist_h_inst,
          "Confirma que o macOS possui o LaunchAgent ativo para disparar o Hércules.",
          "Garante execução contínua mesmo com terminais fechados.",
          "Copiar plist para `~/Library/LaunchAgents` e carregar com `launchctl bootstrap`.", nv=1)
    int_ok = "<key>StartInterval</key>" in plist_h_txt and "<integer>1800</integer>" in plist_h_txt and "StartCalendarInterval" not in plist_h_txt
    c.add("HC01", "hc01_intervalo_30m", "Cadência contínua do Hércules a cada 30 min (1800 s)",
          "1800s" if int_ok else "divergente", "1800s", int_ok,
          "Intervalo de agendamento contínuo no plist (StartInterval = 1800).",
          "Mantém ciclo constante de diagnóstico e correção de infra.",
          "Configurar `StartInterval` para `1800` no plist.", nv=2)
    sem_pausa = "pausa_ate" not in src_herc and "pausa_ate" not in ctx["est"]
    c.add("HC01", "hc01_sem_pausa_forcada", "Hércules sem bloqueio por pausa de 3 h após falhas",
          "ativo" if sem_pausa else "com pausa", "ativo", sem_pausa,
          "Confirma remoção da trava de pausa de 3 h (decisão 20/12).",
          "Evita silenciamento prolongado após instabilidades da nuvem.",
          "Remover lógica de `pausa_ate` de `gateway/hercules.py`.", nv=2)
    lock_ok = "fcntl.flock" in src_herc and "LOCK" in src_herc
    c.add("HC01", "hc01_lock_exclusivo", "Trava `fcntl.flock` ativa contra rodadas simultâneas",
          "ativa" if lock_ok else "ausente", "ativa", lock_ok,
          "Impede duas execuções simultâneas disputando worktree ou cherry-pick.",
          "Previne corrupção de ramo git e reinícios duplicados.",
          "Proteger `rodada()` com `fcntl.flock(LOCK_EX | LOCK_NB)`.", nv=1)
    orfaos_h = [n for n in ctx["orfaos_obra"] if not n.startswith("iolau")]
    obra_limpa = len(orfaos_h) == 0 or ctx["and_h"] is not None
    c.add("HC01", "hc01_obra_limpa", "Zero worktrees órfãos do Hércules acumulados em `~/.hercules`",
          len(orfaos_h), "= 0 (quando ocioso)", obra_limpa,
          "Pastas residuais de execuções abortadas em `~/.hercules`.",
          "Evita desperdício de disco e conflito em `git worktree`.",
          "Rodar `hercules._limpar_orfaos()` / `iolau.higiene()`.", nv=2)
    and_h = ctx["and_h"]
    and_preso = bool(and_h and (now - float(and_h.get("desde") or now)) > 4 * 3600)
    c.add("HC01", "hc01_andamento_saudavel", "Sem trabalho travado em `hercules_andamento` há > 4 h",
          "travado" if and_preso else "saudável", "saudável", not and_preso,
          "Monitora se o estado ao vivo não ficou preso após queda abrupta.",
          "Estado preso engana o painel e bloqueia leitura de andamento.",
          "Limpar `hercules_andamento` expirado via higiene.", nv=2)
    c.add("HC01", "hc01_rodadas_24h", "Cadência de trabalhos do Hércules nas últimas 24 h",
          len(trabs_24), ">= 6", len(trabs_24) >= 6,
          "Quantidade de trabalhos iniciados nas últimas 24 horas.",
          "Mede se o agendador está realmente rodando ao longo do dia.",
          "Verificar `com.flose.gateway-hercules` no `launchd`.", nv=2, warn=len(trabs_24) >= 1)
    ult_criado = float(trabs[0]["criado_em"]) if trabs else 0.0
    idade_min = round((now - ult_criado) / 60, 1) if ult_criado else None
    rec_ok = bool(ult_criado and (now - ult_criado) <= 5400)
    c.add("HC01", "hc01_uptime_recente", "Última rodada do Hércules ocorrida há <= 90 min",
          f"{idade_min} min" if idade_min is not None else "nunca", "<= 90 min", rec_ok,
          "Tempo decorrido desde o trabalho mais recente registrado.",
          "Detecta rapidamente se o processo parou de disparar.",
          "Inspecionar `logs/hercules.log` e `launchctl list`.", nv=2)

    # ---------------- HC02: Pauta do Olimpo & Seleção do Tártaro (HRC-011..HRC-020)
    pauta_src = _src(olimpo.pauta_hercules)
    c.add("HC02", "hc02_pauta_olimpo", "Ordenação da pauta delegada ao `olimpo.pauta_hercules`",
          "integrado" if "olimpo.pauta_hercules" in src_herc else "ausente", "integrado",
          "olimpo.pauta_hercules" in src_herc,
          "Confirma que quem ordena os erros atacados pelo Hércules é o Olimpo.",
          "Alinha as prioridades do Hércules às leis do projeto.",
          "Ordenar `familias()` via `olimpo.pauta_hercules`.", nv=1)
    lei_ok = all(k in pauta_src for k in ("_lei", "cobra")) and "LEI_FILA" in _src(olimpo)
    c.add("HC02", "hc02_lei_prioridade", "Lei do projeto (fila/esteira/roteiro 2x) ativa na pauta",
          "ativa" if lei_ok else "ausente", "ativa", lei_ok,
          "Multiplicador de prioridade para fila, esteira SDLC e roteiro.",
          "Garante que gargalos centrais venham antes de erros periféricos.",
          "Manter `LEI_FILA`, `LEI_ESTEIRA` e `LEI_ROTEIRO` no Olimpo.", nv=2)
    peso_ok = hercules.PESO.get("critica", 0) > hercules.PESO.get("alta", 0) > hercules.PESO.get("media", 0) > hercules.PESO.get("baixa", 0)
    c.add("HC02", "hc02_peso_severidade", "Pesos escalonados por severidade em `hercules.PESO`",
          json.dumps(hercules.PESO) if peso_ok else "desigual", "critica > alta > media > baixa", peso_ok,
          "Ponderação diferenciada por gravidade do erro no Tártaro.",
          "Evita que dezenas de erros baixos superem falhas críticas.",
          "Manter escala decrescente em `hercules.PESO`.", nv=2)
    soc_pauta = "socrates_interrogatorios" in pauta_src
    c.add("HC02", "hc02_integracao_socrates", "Cobranças do Sócrates ponderam o ranking do Hércules",
          "ativa" if soc_pauta else "ausente", "ativa", soc_pauta,
          "Fator multiplicador baseado nas cobranças abertas em `socrates_interrogatorios`.",
          "Conecta as reclamações de qualidade ao alvo do conserto.",
          "Consultar `socrates_interrogatorios` em `olimpo.pauta_hercules`.", nv=2)
    nao_pers = "hercules" in hercules.NAO_PERSEGUE and "nvidia" in hercules.NAO_PERSEGUE
    c.add("HC02", "hc02_nao_persegue_proprio", "Origens `hercules` e `nvidia` excluídas de `familias()`",
          ",".join(hercules.NAO_PERSEGUE), "hercules,nvidia", nao_pers,
          "Impede o Hércules de perseguir erros próprios ou quedas de nuvem.",
          "Evita loop infinito de auto-edição por falhas transitórias.",
          "Manter `NAO_PERSEGUE = ('hercules', 'nvidia')`.", nv=1)
    ign_nv = "COALESCE(modelo,'') NOT LIKE 'nvidia/%'" in src_herc
    c.add("HC02", "hc02_ignora_modelo_nuvem", "Filtro SQL exclui erros atribuídos a modelos `nvidia/%`",
          "ativo" if ign_nv else "ausente", "ativo", ign_nv,
          "Filtra na origem erros de latência/502 registrados para modelos remotos.",
          "Evita desperdício de rodada tentando consertar API externa no código.",
          "Filtrar `nvidia/%` na query de `hercules.familias()`.", nv=2)
    cool_ok = "agora - 3 * DIA" in src_herc and "agora - DIA" in src_herc
    c.add("HC02", "hc02_cooldown_falha", "Cooldown de 1 dia por tentativa e 3 dias sem progresso",
          "1d / 3d" if cool_ok else "ausente", "1d / 3d", cool_ok,
          "Janela de espera em `escolher()` para não repetir a mesma família em seguida.",
          "Garante rotatividade entre famílias abertas no Tártaro.",
          "Preservar regras de `bloqueada()` em `hercules.escolher()`.", nv=2)
    dos_src = _src(hercules.dossie)
    dos_ok = "[:15]" in dos_src and "LIMIT 8" in dos_src and "reclamacoes_socrates" in dos_src
    c.add("HC02", "hc02_dossie_rico", "Dossiê do Hércules reúne até 15 erros + 8 queixas Sócrates",
          "completo" if dos_ok else "parcial", "completo", dos_ok,
          "Verifica se o dossiê entregue ao modelo contém erros brutos, contexto e Sócrates.",
          "Dá contexto suficiente para diagnóstico sem precisar adivinhar.",
          "Incluir erros recentes e `reclamacoes_socrates` em `hercules.dossie()`.", nv=2)
    c.add("HC02", "hc02_familias_abertas", "Famílias abertas elegíveis no radar do Hércules",
          len(ctx["fams"]), ">= 0 monitoradas", isinstance(ctx["fams"], list),
          "Total de famílias distintas abertas nas últimas 24 h.",
          "Mostra o tamanho atual da fila de trabalho no Tártaro.",
          "Executar ciclos até reduzir famílias abertas.", nv=1)
    c.add("HC02", "hc02_proximo_calculavel", "Seleção `hercules.escolher()` responde sem exceções",
          "ok" if ctx["prox_ok"] else "erro", "ok", ctx["prox_ok"],
          "Execução limpa do algoritmo de seleção do próximo trabalho.",
          "Se `escolher()` quebrar, nenhuma rodada consegue começar.",
          "Garantir integridade de `familias()` e `escolher()`.", nv=1)

    # ---------------- HC03: Motores NVIDIA, Forja & Pista Expressa (HRC-021..HRC-030)
    c.add("HC03", "hc03_forja_ordem", "`chamar_nvidia` ordena armas via `forja_nvidia.armas`",
          "integrado" if 'forja_nvidia.armas("codigo", "hercules")' in src_herc else "fixo", "integrado",
          'forja_nvidia.armas("codigo", "hercules")' in src_herc,
          "Consulta dinâmica ao ranking de modelos NVIDIA provados pelo Prometeu.",
          "Coloca modelos saudáveis no topo e rebaixa modelos fora do ar.",
          "Usar `forja_nvidia.armas('codigo', 'hercules')` em `chamar_nvidia()`.", nv=1)
    acesso_ok = "hercules" in forja_nvidia.ACESSO and "hercules" in forja_nvidia.PELA_FILA
    c.add("HC03", "hc03_acesso_forja", "Hércules autorizado em `forja_nvidia.ACESSO` e `PELA_FILA`",
          "autorizado" if acesso_ok else "negado", "autorizado", acesso_ok,
          "Permissão explícita na pista expressa para chamadas `nvidia/...`.",
          "Sem essa permissão, a fila recusa todas as chamadas N1.",
          "Manter `'hercules'` em `forja_nvidia.ACESSO` e `PELA_FILA`.", nv=1)
    nv_disp = nvidia.disponivel()
    c.add("HC03", "hc03_chave_nvidia", "Credencial `NVIDIA_API_KEY` disponível no ambiente",
          "presente" if nv_disp else "ausente", "presente", nv_disp,
          "Verifica se o motor N1 consegue autenticar na API da NVIDIA.",
          "Sem chave NVIDIA, o Hércules depende 100% do N2 e do Iolau.",
          "Definir `NVIDIA_API_KEY` no `.env` do Gateway.", nv=1)
    c.add("HC03", "hc03_pelo_menos_1_arma", "Pelo menos 1 arma NVIDIA aprovada na prova de código (2 h)",
          f"{ctx['provas_ok']}/{len(forja_nvidia.CANDIDATOS)} ok", ">= 1 ok", ctx["provas_ok"] >= 1,
          "Modelos NVIDIA que passaram na última prova `necessidade='codigo'` do Prometeu.",
          "Indica disponibilidade real de N1 na janela atual.",
          "Acompanhar aba do Prometeu / Forja NVIDIA.", nv=3, warn=nv_disp and ctx["provas_ok"] == 0)
    ai_tot = int(ctx["ai_24"].get("tot") or 0)
    ai_ok = int(ctx["ai_24"].get("ok") or 0)
    taxa_ai = round(ai_ok / ai_tot * 100, 1) if ai_tot else 100.0
    c.add("HC03", "hc03_taxa_sucesso_ia_24h", "Taxa de sucesso das chamadas IA do Hércules/Iolau (24 h)",
          f"{taxa_ai}% ({ai_ok}/{ai_tot})" if ai_tot else "sem chamadas", ">= 75%",
          taxa_ai >= 75.0 or ai_tot == 0,
          "Percentual de tarefas `ai_tasks` (`hercules`/`iolau`) concluídas com sucesso em 24 h.",
          "Mede confiabilidade efetiva da linha de modelos usada pelo Hércules.",
          "Priorizar armas estáveis na Forja ou cadeia do Iolau.", nv=3, warn=ai_tot > 0 and taxa_ai >= 50.0)
    avg_s = float(ctx["ai_24"].get("avg_s") or 0.0)
    c.add("HC03", "hc03_latencia_ia_24h", "Latência média por chamada IA concluída (24 h)",
          f"{avg_s:.1f}s" if ai_ok else "-", "<= 180s", avg_s <= 180.0 or ai_ok == 0,
          "Tempo médio das chamadas `completed` do Hércules/Iolau nas últimas 24 h.",
          "Chamadas muito lentas estouram orçamento de 50 min da rodada.",
          "Preferir modelos ágeis e respostas objetivas.", nv=3)
    prio0_ok = "_submit_expresso" in src_aiq and "priority=0" in src_aiq
    c.add("HC03", "hc03_pista_expressa_prio0", "Chamadas NVIDIA passam pela fila em pista expressa (P0)",
          "P0 ativo" if prio0_ok else "ausente", "P0 ativo", prio0_ok,
          "Tarefas `nvidia/` são gravadas em `ai_tasks`/`ai_task_io` e rodam sem esperar GPU local.",
          "Garante auditoria, Tártaro e agilidade sem bloquear apps locais.",
          "Manter `_submit_expresso` ativo em `gateway/ai_queue.py`.", nv=2)
    rel_ok = "forja_nvidia.relatar" in src_herc
    c.add("HC03", "hc03_relata_prometeu", "Hércules relata sucesso e erro de cada arma ao Prometeu",
          "ativo" if rel_ok else "ausente", "ativo", rel_ok,
          "Feedback real de uso via `forja_nvidia.relatar` após cada tentativa.",
          "Permite que modelo instável caia imediatamente no ranking.",
          "Chamar `forja_nvidia.relatar` no sucesso e na exceção de `chamar_nvidia()`.", nv=2)
    limp_nv = '_git("reset", "-q", "--hard", "HEAD", cwd=cwd)' in _src(hercules.chamar_nvidia)
    c.add("HC03", "hc03_limpa_entre_modelos", "Cópia é limpa entre tentativas de modelos NVIDIA",
          "ativa" if limp_nv else "ausente", "ativa", limp_nv,
          "Reseta worktree antes de passar ao próximo modelo candidato após falha.",
          "Impede que o modelo seguinte herde lixo parcial de quem falhou.",
          "Manter `git reset --hard` + `git clean -fd` no loop de `chamar_nvidia()`.", nv=2)
    gw_fora_ok = "GatewayForaErro" in src_herc and "GatewayForaErro" in src_nv
    c.add("HC03", "hc03_gateway_fora_sem_culpa", "Queda momentânea do Gateway local não culpa modelos NVIDIA",
          "protegido" if gw_fora_ok else "desprotegido", "protegido", gw_fora_ok,
          "Exceção `GatewayForaErro` + espera de reconexão em `nvidia._pela_fila`.",
          "Evita rebaixar falsamente os modelos NVIDIA quando o Gateway reinicia.",
          "Tratar `GatewayForaErro` em `hercules.py` e `nvidia.py`.", nv=2)

    # ---------------- HC04: N2 Claude (Assinatura) & Política (HRC-031..HRC-040)
    cl_bin = hercules.CLAUDE_BIN.is_file()
    c.add("HC04", "hc04_claude_bin", "Binário `claude` instalado no caminho esperado",
          "presente" if cl_bin else "ausente", "presente", cl_bin,
          "Verifica existência do CLI `claude` usado no N2 do Hércules.",
          "Sem o binário, o N2 do Hércules não executa.",
          "Instalar Claude Code CLI em `~/.local/bin/claude`.", nv=1)
    sem_api_ok = "ANTHROPIC_API_KEY" in hercules.SEM_API and 'startswith("ANTHROPIC_")' in _src(hercules._env_assinatura)
    c.add("HC04", "hc04_sem_api_paga", "Chaves `ANTHROPIC_*` e API paga bloqueadas no ambiente N2",
          "bloqueadas" if sem_api_ok else "expostas", "bloqueadas", sem_api_ok,
          "Sanitização de variáveis em `_env_assinatura()` para impedir cobrança em API.",
          "Cumpre a regra de usar exclusivamente a assinatura claude.ai.",
          "Preservar `SEM_API` e `_env_assinatura()` em `gateway/hercules.py`.", nv=1)
    auth_ok = "claude.ai" in _src(hercules.conferir_assinatura) and "firstParty" in _src(hercules.conferir_assinatura)
    c.add("HC04", "hc04_conferir_assinatura", "Validação de login `claude.ai` (`firstParty`) antes do N2",
          "ativa" if auth_ok else "ausente", "ativa", auth_ok,
          "Chama `claude auth status` e recusa execução fora da assinatura.",
          "Garante segurança financeira mesmo em ambiente alterado.",
          "Manter `conferir_assinatura()` antes de executar `claude`.", nv=1)
    c.add("HC04", "hc04_teto_diario", "Teto diário do Claude no Hércules (`CLAUDE_MAX_DIA = 1`)",
          hercules.CLAUDE_MAX_DIA, "= 1", hercules.CLAUDE_MAX_DIA == 1,
          "Limite máximo de intervenções do Claude N2 do Hércules em 24 h.",
          "Preserva a cota da assinatura para outras tarefas do Felipe.",
          "Manter `CLAUDE_MAX_DIA = 1` em `gateway/hercules.py`.", nv=2)
    cl_usou = hercules.claude_hoje(now)
    c.add("HC04", "hc04_cota_24h_respeitada", "Uso real do Claude N2 nas últimas 24 h dentro do teto",
          f"{cl_usou}/{hercules.CLAUDE_MAX_DIA}", f"<= {hercules.CLAUDE_MAX_DIA}", cl_usou <= hercules.CLAUDE_MAX_DIA,
          "Contagem efetiva de chamadas `" + '"motor": "claude"' + "` em `hercules_trabalhos` (24 h).",
          "Confirma cumprimento da política em produção.",
          "Respeitar `claude_hoje() < CLAUDE_MAX_DIA` em `_pede_ajuda()`.", nv=2)
    ajuda_src = _src(hercules._pede_ajuda)
    gat_ok = '"erro", "reprovado"' in ajuda_src and '"alta"' in ajuda_src
    c.add("HC04", "hc04_gatilho_ajuda", "Gatilho `_pede_ajuda` aciona N2 só em erro, barrado ou dúvida",
          "ativo" if gat_ok else "divergente", "ativo", gat_ok,
          "Não gasta N2 quando N1 resolve ou declara `sem_mudanca` com `confianca=alta`.",
          "Economiza cota do Claude para casos que realmente precisam de ajuda.",
          "Preservar condições de `_pede_ajuda()`.", nv=2)
    dos_n2_ok = "AJUDA" in src_herc and "diff" in _src(hercules.trabalhar)
    c.add("HC04", "hc04_dossie_ajuda_n2", "N2 recebe erro e diff do que o N1 tentou antes de falhar",
          "ativo" if dos_n2_ok else "ausente", "ativo", dos_n2_ok,
          "Passa diagnóstico de erro e `diff` no bloco `PEDIDO DE AJUDA`.",
          "Evita que o N2 repita o mesmo erro cometido pelo N1.",
          "Incluir `AJUDA.format(...)` ao chamar o N2 em `trabalhar()`.", nv=2)
    ferr_ok = "Bash(git commit:*)" in hercules.PROIBIDAS and "Bash(rm:*)" in hercules.PROIBIDAS and "Read" in hercules.FERRAMENTAS
    c.add("HC04", "hc04_ferramentas_restritas_claude", "Permissões e proibições explícitas de ferramentas no `claude`",
          f"{len(hercules.FERRAMENTAS)} perm / {len(hercules.PROIBIDAS)} proíb", "travas ativas", ferr_ok,
          "Lista branca/negra passada por `--allowedTools` e `--disallowedTools`.",
          "Impede commit/push/rm/rede acidentais pelo agente N2.",
          "Manter `FERRAMENTAS` e `PROIBIDAS` em `gateway/hercules.py`.", nv=2)
    custos = [float(t["custo_usd"]) for t in trabs_7d if t.get("custo_usd") is not None]
    custo_tot = round(sum(custos), 4)
    c.add("HC04", "hc04_sem_custo_api", "Custo financeiro em API paga nos últimos 7 dias controlado",
          f"${custo_tot:.2f}", "<= $5.00", custo_tot <= 5.0,
          "Soma de `custo_usd` relatado em `hercules_trabalhos` nos últimos 7 dias.",
          "Garante operação quase gratuita via NVIDIA + assinatura.",
          "Não habilitar chaves pagas no ambiente do Hércules.", nv=2)
    trabs_com_tent = [t for t in trabs_7d if t.get("status") not in ("trabalhando",) and t.get("tentativas")]
    taxa_tent = round(len(trabs_com_tent) / len(trabs_7d) * 100, 1) if trabs_7d else 100.0
    c.add("HC04", "hc04_tentativas_registradas", "Trabalhos recentes gravam rastro completo em `tentativas`",
          f"{taxa_tent}%" if trabs_7d else "sem trabalhos", ">= 80%",
          taxa_tent >= 80.0 or not trabs_7d,
          "Percentual de trabalhos dos últimos 7 d com JSON de tentativas preenchido.",
          "Dá visibilidade completa da trilha N1 -> N2 no painel.",
          "Garantir gravação de `tentativas` em `hercules.trabalhar()`.", nv=2)

    # ---------------- HC05: Oficina Segura, Leitura & Travas de Código (HRC-041..HRC-050)
    perm_ok = set(hercules.PERMITIDO) >= {"gateway/", "tests/", "scripts/"}
    c.add("HC05", "hc05_escopo_permitido", "Escrita da Oficina restrita a pastas de código/teste/docs",
          ",".join(hercules.PERMITIDO), "gateway/,tests/,scripts/,...", perm_ok,
          "Lista `PERMITIDO` aplicada pela `Oficina` e por `travas()`.",
          "Impede alteração acidental em pastas de dados ou segredos.",
          "Manter `PERMITIDO` restrito em `gateway/hercules.py`.", nv=1)
    proib_ok = {".env", "data/", "logs/", "launchd/", ".git"} <= set(hercules.PROIBIDO)
    c.add("HC05", "hc05_paths_proibidos", "Bloqueio estrito contra leitura/escrita em `.env`, `data/`, `logs/`, `launchd/`, `.git`",
          ",".join(hercules.PROIBIDO), "todos protegidos", proib_ok,
          "Caminhos bloqueados na `Oficina` e na trava pós-execução.",
          "Protege tokens, banco local, logs e serviços do macOS.",
          "Manter `PROIBIDO` completo em `gateway/hercules.py`.", nv=1)
    c.add("HC05", "hc05_limite_linhas", "Limite cirúrgico de tamanho de mudança (`MAX_LINHAS = 600`)",
          hercules.MAX_LINHAS, "<= 600", 0 < hercules.MAX_LINHAS <= 600,
          "Teto de linhas somadas (adições + remoções) permitido por trabalho.",
          "Força consertos pequenos e revisáveis em vez de reescritas grandes.",
          "Manter `MAX_LINHAS <= 600`.", nv=2)
    travas_src = _src(hercules.travas)
    exige_teste = 'startswith("tests/")' in travas_src
    c.add("HC05", "hc05_exige_teste", "Trava exige pelo menos 1 arquivo novo/alterado em `tests/`",
          "ativa" if exige_teste else "ausente", "ativa", exige_teste,
          "Reprova automaticamente consertos sem teste automatizado.",
          "Garante critério verificável em toda mudança do Hércules.",
          "Manter exigência de `tests/` em `hercules.travas()`.", nv=1)
    zero_reg = "depois - antes" in travas_src
    c.add("HC05", "hc05_zero_regressao_testes", "Trava bloqueia qualquer regressão na suíte (`depois - antes`)",
          "ativa" if zero_reg else "ausente", "ativa", zero_reg,
          "Compara falhas antes e depois na cópia e barra qualquer teste novo quebrando.",
          "Protege a estabilidade de produção do Gateway.",
          "Manter verificação `depois - antes` em `hercules.travas()`.", nv=1)
    ler_sig = _src(nvidia.Oficina.ler)
    pag_ok = "inicio" in ler_sig and "fim" in ler_sig
    c.add("HC05", "hc05_leitura_paginada", "`Oficina.ler` aceita faixa de linhas (`inicio`, `fim`)",
          "suportada" if pag_ok else "ausente", "suportada", pag_ok,
          "Permite ao modelo N1 ler arquivos grandes (`main.py`, `ai_queue.py`) em blocos.",
          "Resolve a causa de vários `sem_mudanca` por leitura cortada.",
          "Manter parâmetros `inicio` e `fim` em `nvidia.Oficina.ler()`.", nv=2)
    corte_aviso = "cortado na linha" in ler_sig
    c.add("HC05", "hc05_aviso_corte_leitura", "Aviso de linha de corte e total de linhas em `Oficina.ler`",
          "ativo" if corte_aviso else "ausente", "ativo", corte_aviso,
          "Informa o total de linhas e próximos argumentos quando atinge `SAIDA_MAX`.",
          "Orienta a LLM a continuar lendo o arquivo em vez de desistir.",
          "Manter rodapé orientativo de corte em `Oficina.ler()`.", nv=2)
    ger_ok = "docs/TARTARO_LLMS.md" in getattr(hercules, "GERADOS", ()) and "GERADOS" in _src(hercules.mudancas)
    c.add("HC05", "hc05_gerados_excluidos", "Artefatos gerados (`docs/TARTARO_LLMS.md`) excluídos de `mudancas()`",
          "excluídos" if ger_ok else "incluídos", "excluídos", ger_ok,
          "Evita que arquivo reescrito durante a suíte de testes entre no diff do Hércules.",
          "Elimina a principal causa de conflito em `cherry-pick`.",
          "Manter `GERADOS` filtrado em `hercules.mudancas()`.", nv=2)
    stag_ok = '"add", "--", *ult["arquivos"]' in src_herc
    c.add("HC05", "hc05_staging_cirurgico", "Commit no ramo usa staging explícito em vez de `git add -A`",
          "cirúrgico" if stag_ok else "add -A", "cirúrgico", stag_ok,
          "Commite apenas os arquivos declarados em `ult['arquivos']` após `git reset -q`.",
          "Garante que efeitos colaterais de testes nunca entrem no commit.",
          "Usar `_git('reset', '-q')` + `_git('add', '--', *ult['arquivos'])`.", nv=2)
    wt_ok = '"worktree", "add"' in src_herc and '"worktree", "remove"' in src_herc
    c.add("HC05", "hc05_worktree_isolado", "Todo trabalho executa e limpa cópia isolada (`git worktree`)",
          "isolado" if wt_ok else "direto", "isolado", wt_ok,
          "Isolamento completo da árvore de trabalho durante edição e testes.",
          "Nunca deixa o Gateway rodando com código quebrado ou sem teste.",
          "Manter abertura e remoção de `worktree` no `finally` de `trabalhar()`.", nv=1)

    # ---------------- HC06: Aplicação Segura, Cherry-pick & Reinício (HRC-051..HRC-060)
    apl_src = _src(hercules.aplicar)
    c.add("HC06", "hc06_respeita_outra_sessao", "Checagem `sujos()` impede atropelar arquivos de outra sessão",
          "ativa" if "if sujos(arquivos):" in apl_src else "ausente", "ativa", "if sujos(arquivos):" in apl_src,
          "Coloca trabalho em `esperando` se houver edição não commitada nos mesmos arquivos.",
          "Preserva trabalho paralelo de outras sessões no checkout principal.",
          "Manter guarda `sujos(arquivos)` antes de aplicar.", nv=1)
    fb_ok = "_aplicar_sem_atropelar" in src_herc and '"--only"' in _src(hercules._aplicar_sem_atropelar)
    c.add("HC06", "hc06_fallback_commit_only", "Fallback `git apply` + `commit --only` ativo para índice alheio",
          "ativo" if fb_ok else "ausente", "ativo", fb_ok,
          "Aplica arquivos limpos mesmo quando outro arquivo não relacionado está staged no índice.",
          "Evita travamento falso de cherry-pick por mudanças em arquivos de outra sessão.",
          "Manter `_aplicar_sem_atropelar()` em `gateway/hercules.py`.", nv=2)
    rein_ok = "reiniciar_ocioso.py" in _src(hercules.reiniciar)
    c.add("HC06", "hc06_reinicio_ocioso", "Reinício pós-aplicação aguarda fila ociosa (`reiniciar_ocioso.py`)",
          "ativo" if rein_ok else "abrupto", "ativo", rein_ok,
          "Evita derrubar geração de vídeo ou chamada de IA no meio ao aplicar conserto.",
          "Cumpre a regra de não interromper a fila/esteira em andamento.",
          "Usar `scripts/reiniciar_ocioso.py` em `hercules.reiniciar()`.", nv=1)
    rev_ok = "_reverter_commit" in apl_src and "rc == 2" in apl_src
    c.add("HC06", "hc06_reverte_se_doente", "Reversão automática se Gateway voltar doente (`rc == 2`)",
          "ativa" if rev_ok else "ausente", "ativa", rev_ok,
          "Desfaz o commit e reinicia de novo caso `/health` ou rotas falhem após aplicar.",
          "Garante autorrecuperação rápida se algo escapar aos testes unitários.",
          "Manter reversão automática quando `reinicia() == 2`.", nv=1)
    esperando = [t for t in trabs if t.get("status") == "esperando"]
    c.add("HC06", "hc06_esperando_sob_controle", "Volume atual de trabalhos presos em `esperando`",
          len(esperando), "<= 2", len(esperando) <= 2,
          "Trabalhos prontos aguardando liberação de arquivo ou resolução de conflito.",
          "Fila `esperando` crescente indica bloqueio persistente de aplicação.",
          "Rodar `iolau.destravar_esperando()` e limpar pendências obsoletas.", nv=2, warn=len(esperando) <= 4)
    esp_antigos = [t for t in esperando if (now - float(t.get("criado_em") or now)) > 48 * 3600]
    c.add("HC06", "hc06_sem_esperando_antigo", "Zero trabalhos em `esperando` parados há > 48 h",
          len(esp_antigos), "= 0", len(esp_antigos) == 0,
          "Trabalhos encalhados há mais de 2 dias sem aplicar nem expirar.",
          "Mantém o painel limpo e evita tentativas inúteis a cada 30 min.",
          "Permitir que `iolau.destravar_esperando()` encerre itens > 48 h.", nv=2)
    com_patch = [t for t in trabs if t.get("status") in ("aplicado", "vencido", "parcial", "sem_efeito", "revertido", "esperando")]
    aplicados_total = [t for t in trabs if t.get("status") in ("aplicado", "vencido", "parcial", "sem_efeito", "revertido")]
    taxa_apl = round(len(aplicados_total) / len(com_patch) * 100, 1) if com_patch else 100.0
    c.add("HC06", "hc06_taxa_aplicacao", "Taxa de aplicação dos trabalhos que passaram nas travas",
          f"{taxa_apl}% ({len(aplicados_total)}/{len(com_patch)})" if com_patch else "sem patches", ">= 50%",
          taxa_apl >= 50.0 or not com_patch,
          "Proporção de commits aprovados que efetivamente entraram em `main`.",
          "Mede eficiência da etapa `aplicar()` e do destravamento pelo Iolau.",
          "Reduzir conflitos e manter commits livres de artefatos gerados.", nv=3, warn=len(com_patch) > 0 and taxa_apl >= 25.0)
    linhas_lst = [int(t["linhas"]) for t in trabs if t.get("linhas") and int(t["linhas"]) > 0]
    med_linhas = round(sum(linhas_lst) / len(linhas_lst), 1) if linhas_lst else 0.0
    c.add("HC06", "hc06_linhas_medias", "Tamanho médio dos patches gerados dentro da disciplina cirúrgica",
          f"{med_linhas} linhas" if linhas_lst else "0 linhas", "<= 150 linhas", med_linhas <= 150.0,
          "Média de linhas mexidas nos trabalhos que alteraram código.",
          "Patches curtos reduzem conflitos e facilitam revisão/reversão.",
          "Manter instruções de mudança cirúrgica nos prompts.", nv=2)
    sem_mud = [t for t in trabs_7d if t.get("status") == "sem_mudanca"]
    sem_mud_just = [t for t in sem_mud if "causa" in str(t.get("resumo") or "")]
    c.add("HC06", "hc06_sem_mudanca_honesto", "Trabalhos `sem_mudanca` com diagnóstico estruturado (`causa`)",
          f"{len(sem_mud_just)}/{len(sem_mud)}" if sem_mud else "100%", "100%",
          len(sem_mud_just) == len(sem_mud),
          "Confirma que encerramentos sem patch explicam por que não era bug do Gateway.",
          "Evita mudanças inventadas e documenta causas externas reais.",
          "Exigir campo `causa` no JSON final mesmo sem mudança.", nv=2)
    reprov_7 = [t for t in trabs_7d if t.get("status") == "reprovado"]
    taxa_rep = round(len(reprov_7) / len(trabs_7d) * 100, 1) if trabs_7d else 0.0
    c.add("HC06", "hc06_reprovacao_controlada", "Taxa de reprovação nas travas (7 d) sob controle",
          f"{taxa_rep}% ({len(reprov_7)}/{len(trabs_7d)})" if trabs_7d else "0.0%", "<= 30%",
          taxa_rep <= 30.0,
          "Percentual de trabalhos recentes barrados por falta de teste, regressão ou escopo.",
          "Alta reprovação aponta desalinhamento de prompt ou motor fraco.",
          "Revisar motivos de reprovação e melhorar feedback ao N2.", nv=3)

    # ---------------- HC07: Eficácia Real no Tártaro & Conferência 20h (HRC-061..HRC-070)
    conf_src = _src(hercules.conferir)
    c.add("HC07", "hc07_janela_conferencia", "Conferência de impacto 1 dia depois (`CONFERIR_APOS >= 20 h`)",
          f"{hercules.CONFERIR_APOS // 3600}h", ">= 20h", hercules.CONFERIR_APOS >= 20 * 3600,
          "Janela mínima antes de julgar se o conserto eliminou a família de erro.",
          "Dá tempo real para os agentes rodarem após a mudança.",
          "Manter `CONFERIR_APOS >= 20 * 3600`.", nv=1)
    rev_piora = "taxa_g * PIORA" in conf_src and '"revertido"' in conf_src
    c.add("HC07", "hc07_auto_reversao_piora", "Reversão automática se erro global piorar > 10% (`PIORA = 1.10`)",
          "ativa" if rev_piora else "ausente", "ativa", rev_piora,
          "Desfaz conserto sem efeito que coincidiu com piora global > 10% no Tártaro.",
          "Fecha o ciclo de segurança mesmo para bugs sutis pós-deploy.",
          "Manter lógica de `PIORA` em `hercules.conferir()`.", nv=2)
    fecha_venc = 'status = "vencido"' in conf_src and "resolver_erro" in conf_src
    c.add("HC07", "hc07_fecha_erros_vencidos", "Conserto `vencido` fecha automaticamente os erros da família",
          "ativo" if fecha_venc else "ausente", "ativo", fecha_venc,
          "Chama `tartaro.resolver_erro` para erros da família quando novas ocorrências zeram.",
          "Mantém o Tártaro limpo refletindo o trabalho concluído.",
          "Manter chamada a `tartaro.resolver_erro` em `hercules.conferir()`.", nv=2)
    aplicados_venc = [t for t in trabs if t.get("status") == "aplicado" and float(t.get("aplicado_em") or now) < now - 30 * 3600]
    c.add("HC07", "hc07_conferidos_em_dia", "Zero trabalhos `aplicado` há > 30 h esperando conferência",
          len(aplicados_venc), "= 0", len(aplicados_venc) == 0,
          "Trabalhos aplicados cujo julgamento de 20 h já venceu e não foi rodado.",
          "Garante que `conferir()` está executando nas rodadas.",
          "Executar `hercules.conferir()` na abertura de toda rodada.", nv=2)
    conferidos = [t for t in trabs if t.get("status") in ("vencido", "parcial", "sem_efeito", "revertido")]
    vitorias = [t for t in conferidos if t.get("status") in ("vencido", "parcial")]
    taxa_vit = round(len(vitorias) / len(conferidos) * 100, 1) if conferidos else 0.0
    em_obs = any(t.get("status") == "aplicado" for t in trabs)
    c.add("HC07", "hc07_taxa_vitoria_conferidos", "Taxa de eficácia dos consertos conferidos (`vencido` + `parcial`)",
          f"{taxa_vit}% ({len(vitorias)}/{len(conferidos)})" if conferidos else "aguardando 1ª conf.", ">= 50%",
          bool(conferidos) and taxa_vit >= 50.0,
          "Percentual de correções aplicadas que zeraram ou reduziram em >50% a família.",
          "Métrica-chave de impacto real do Hércules em produção.",
          "Aguardar conferência 20 h e focar na causa raiz nos dossiês.", nv=4,
          warn=(not conferidos and em_obs) or (bool(conferidos) and taxa_vit >= 30.0))
    c.add("HC07", "hc07_erros_tartaro_abertos", "Volume de erros abertos no Tártaro monitorado",
          ctx["tartaro_ab"], "<= 500 (meta fim = 0)", ctx["tartaro_ab"] <= 500,
          "Total de registros com `status='aberto'` no Tártaro.",
          "Os 12 trabalhos do Hércules miram zerar o Tártaro.",
          "Continuar zerando famílias prioritárias na pauta do Olimpo.", nv=4, warn=ctx["tartaro_ab"] <= 3500)
    c.add("HC07", "hc07_ocorrencias_tartaro", "Total de ocorrências abertas no Tártaro",
          ctx["tartaro_ocorr"], "<= 2000 (meta fim = 0)", ctx["tartaro_ocorr"] <= 2000,
          "Soma das ocorrências acumuladas nos erros abertos do Tártaro.",
          "Reflete a pressão real de falhas no Gateway e nos agentes.",
          "Priorizar famílias de maior ocorrência na pauta.", nv=4, warn=ctx["tartaro_ocorr"] <= 15000)
    pct_soc = round(ctx["soc_bons"] / ctx["soc_tot"] * 100, 1) if ctx["soc_tot"] else 0.0
    c.add("HC07", "hc07_socrates_elogios", "Taxa de elogios do Sócrates (`socrates_nota`)",
          f"{pct_soc}% ({ctx['soc_bons']}/{ctx['soc_tot']})" if ctx["soc_tot"] else "sem ciclo recente", ">= 60%",
          pct_soc >= 60.0,
          "Percentual de indicadores em veredito BOM no último ciclo do Sócrates.",
          "Meta explícita do Hércules: fazer o Sócrates elogiar em vez de cobrar.",
          "Atacar famílias ligadas aos agentes mais cobrados pelo Sócrates.", nv=4, warn=pct_soc >= 30.0)
    se_rev = [t for t in trabs if t.get("status") in ("sem_efeito", "revertido")]
    c.add("HC07", "hc07_sem_efeito_rebaixado", "Consertos `sem_efeito` ou `revertido` controlados",
          len(se_rev), "<= 3", len(se_rev) <= 3,
          "Quantidade de correções aplicadas que não funcionaram ou pioraram o Gateway.",
          "Muitas reversões indicam testes insuficientes para regressão real.",
          "Fortalecer critérios de teste antes de aplicar em produção.", nv=3)
    c.add("HC07", "hc07_trabalhos_concluidos_7d", "Vazão de trabalhos do Hércules nos últimos 7 dias",
          len(trabs_7d), ">= 10", len(trabs_7d) >= 10,
          "Quantidade total de trabalhos registrados em `hercules_trabalhos` em 7 d.",
          "Mede ritmo sustentado de trabalho contínuo na semana.",
          "Garantir execução do launchd a cada 30 min e apoio do Iolau.", nv=2, warn=len(trabs_7d) >= 5)

    # ---------------- HC08: Parceiro Iolau, Socorro & Continuidade (HRC-071..HRC-080)
    c.add("HC08", "hc08_iolau_presente", "Módulo parceiro `gateway/iolau.py` presente",
          "presente" if bool(src_iolau) else "ausente", "presente", bool(src_iolau),
          "Verifica a existência do agente socorrista do Hércules e do Asclépio.",
          "Evita que o Hércules fique travado sem ninguém corrigindo seus bloqueios.",
          "Manter `gateway/iolau.py` ativo.", nv=1)
    iolau_inst_ok = bool(plist_i_txt) and plist_i_inst
    c.add("HC08", "hc08_iolau_plist_ativo", "Agendamento do Iolau versionado e instalado em `LaunchAgents`",
          "ativo" if iolau_inst_ok else "pendente", "ativo", iolau_inst_ok,
          "Confirma presença do plist no repo e em `~/Library/LaunchAgents`.",
          "Mantém o socorro automático rodando a cada 30 min.",
          "Instalar `launchd/com.flose.gateway-iolau.plist` via `launchctl`.", nv=2)
    cad_ok = all(x in src_iolau for x in ("chamar_agy", "chamar_claude", "chamar_local"))
    c.add("HC08", "hc08_iolau_cadeia_motores", "Cadeia de 3 camadas do Iolau (`agy -> claude -> local`)",
          "3 camadas" if cad_ok else "incompleta", "3 camadas", cad_ok,
          "Garante alternativa mesmo se NVIDIA, `agy` e `claude` falharem juntos.",
          "Mantém operação local pela fila do Gateway como último recurso.",
          "Manter os 3 motores na cadeia de `gateway/iolau.py`.", nv=2)
    cob_h = "_erros_codigo_infra" in src_iolau and "braco_reserva" in src_iolau
    c.add("HC08", "hc08_iolau_cobre_hercules", "Iolau vigia erros do Hércules e atua como braço reserva",
          "ativo" if cob_h else "ausente", "ativo", cob_h,
          "Atua em bugs de código do Hércules e substitui quando motores caem.",
          "Impede paralisia prolongada quando NVIDIA está fora e Claude no teto.",
          "Manter `socorrer_com_ia()` e `braco_reserva` em `iolau.py`.", nv=2)
    cob_a = "socorrer_asclepio" in src_iolau and "'cura'" in src_iolau
    c.add("HC08", "hc08_iolau_cobre_asclepio", "Iolau cobre erros e consultas falhas do Asclépio (`origem='cura'`)",
          "integrado" if cob_a else "ausente", "integrado", cob_a,
          "Refaz consulta falha em `curas_manuais` com cadeia JSON resiliente e corrige bugs de `cura.py`.",
          "Mantém a melhoria contínua dos manuais dos agentes mesmo sem NVIDIA/agy.",
          "Manter `socorrer_asclepio()` em `gateway/iolau.py`.", nv=2)
    lock_i_ok = "_hercules_livre" in src_iolau and "_aplicar_com_trava" in src_iolau
    c.add("HC08", "hc08_iolau_respeita_lock", "Iolau coordena com `hercules.LOCK` antes de limpar ou aplicar",
          "coordenado" if lock_i_ok else "sem trava", "coordenado", lock_i_ok,
          "Impede colisão entre Iolau e Hércules em worktrees ou `cherry-pick`.",
          "Garante concorrência segura entre os dois daemons.",
          "Usar `_hercules_livre()` e `_aplicar_com_trava()` em `iolau.py`.", nv=1)
    c.add("HC08", "hc08_iolau_acoes_registradas", "Histórico de ações gravado em `iolau_acoes`",
          len(acoes_iolau), ">= 1 ação", len(acoes_iolau) >= 1,
          "Registros operacionais persistidos pelo Iolau no banco.",
          "Comprova atividade real e audita cada intervenção.",
          "Executar uma rodada do Iolau (`POST /v1/admin/hercules/iolau/rodar`).", nv=2)
    c.add("HC08", "hc08_iolau_taxa_erro_baixa", "Zero erros próprios de `origem='iolau'` abertos no Tártaro",
          ctx["erros_iolau_ab"], "= 0", ctx["erros_iolau_ab"] == 0,
          "Falhas do próprio agente socorrista ainda sem solução.",
          "Quem socorre não pode ficar quebrado sem diagnóstico.",
          "Inspecionar e resolver erros `origem='iolau'` no Tártaro.", nv=2)
    c.add("HC08", "hc08_erros_hercules_abertos", "Erros abertos de `origem='hercules'` no Tártaro sob controle",
          ctx["erros_herc_ab"], "<= 3", ctx["erros_herc_ab"] <= 3,
          "Quantidade de erros próprios do Hércules aguardando cura/resolução.",
          "Mostra se o Iolau está drenando os travamentos do Hércules.",
          "Executar `iolau.rodada()` para tratar erros abertos.", nv=3, warn=ctx["erros_herc_ab"] <= 8)
    c.add("HC08", "hc08_erros_hercules_resolvidos", "Erros históricos de `origem='hercules'` já resolvidos no Tártaro",
          ctx["erros_herc_res"], ">= 1", ctx["erros_herc_res"] >= 1,
          "Contagem de falhas de `origem='hercules'` encerradas após correção/superação.",
          "Comprova fechamento efetivo do ciclo de erro.",
          "Deixar o Iolau fechar erros superados e aplicar correções.", nv=2)

    # ---------------- HC09: Banco Relacional, Auditoria & Contrato HTTP (HRC-081..HRC-090)
    db_h_ok = "hercules_trabalhos" in db.PKS and "hercules_trabalhos" in db.SCHEMA
    c.add("HC09", "hc09_tabela_hercules", "Tabela `hercules_trabalhos` declarada em `db.SCHEMA` e `db.PKS`",
          "declarada" if db_h_ok else "ausente", "declarada", db_h_ok,
          "Garante criação automática no SQLite e PostgreSQL.",
          "Cumpre a lei de estado oficial único no PostgreSQL.",
          "Manter `hercules_trabalhos` em `db.SCHEMA` e `db.PKS`.", nv=1)
    db_i_ok = "iolau_acoes" in db.PKS and "iolau_acoes" in db.SCHEMA
    c.add("HC09", "hc09_tabela_iolau", "Tabela `iolau_acoes` declarada em `db.SCHEMA` e `db.PKS`",
          "declarada" if db_i_ok else "ausente", "declarada", db_i_ok,
          "Garante persistência estruturada das ações do Iolau.",
          "Substitui logs soltos por tabela auditável e relacional.",
          "Manter `iolau_acoes` em `db.SCHEMA` e `db.PKS`.", nv=1)
    fk_t = any(f[0] == "iolau_acoes" and f[1] == "trabalho_id" and f[2] == "hercules_trabalhos" for f in db.FKS)
    c.add("HC09", "hc09_fk_iolau_trabalho", "FK `iolau_acoes.trabalho_id -> hercules_trabalhos.trabalho_id`",
          "ligada" if fk_t else "ausente", "ligada", fk_t,
          "Ligação declarada em `db.FKS` ligando socorro ao trabalho.",
          "Atende à regra de que toda tabela nova se liga às outras.",
          "Manter FK em `db.FKS`.", nv=1)
    fk_e = any(f[0] == "iolau_acoes" and f[1] == "erro_id" and f[2] == "tartaro_erros" for f in db.FKS)
    c.add("HC09", "hc09_fk_iolau_erro", "FK `iolau_acoes.erro_id -> tartaro_erros.erro_id`",
          "ligada" if fk_e else "ausente", "ligada", fk_e,
          "Ligação declarada em `db.FKS` ligando socorro ao erro atacado.",
          "Permite rastrear qual erro originou a correção do Iolau.",
          "Manter FK em `db.FKS`.", nv=1)
    fk_m = any(f[0] == "iolau_acoes" and f[1] == "modelo" and f[2] == "modelos" for f in db.FKS)
    c.add("HC09", "hc09_fk_iolau_modelo", "FK `iolau_acoes.modelo -> modelos.nome`",
          "ligada" if fk_m else "ausente", "ligada", fk_m,
          "Ligação declarada em `db.FKS` ligando uso de LLM local à tabela `modelos`.",
          "Integra rastreio de consumo de modelos com `db.garantir_modelo`.",
          "Manter FK em `db.FKS`.", nv=1)
    orfaos_i = int(_q1(
        "SELECT COUNT(*) FROM iolau_acoes WHERE "
        "(trabalho_id IS NOT NULL AND trabalho_id NOT IN (SELECT trabalho_id FROM hercules_trabalhos)) "
        "OR (erro_id IS NOT NULL AND erro_id NOT IN (SELECT erro_id FROM tartaro_erros)) "
        "OR (modelo IS NOT NULL AND modelo NOT IN (SELECT nome FROM modelos))",
        (), 0,
    ) or 0)
    c.add("HC09", "hc09_zero_orfaos_iolau", "Zero registros órfãos em `iolau_acoes`",
          orfaos_i, "= 0", orfaos_i == 0,
          "Verifica integridade referencial real nas linhas gravadas em `iolau_acoes`.",
          "Garante que `dba.auditar` passe limpo sem órfãos.",
          "Garantir pais válidos antes de inserir em `iolau_acoes`.", nv=1)
    rotas_p_ok = {"/v1/admin/hercules", "/v1/admin/hercules/rodar", "/v1/admin/hercules/iolau/rodar"} <= rotas
    c.add("HC09", "hc09_rotas_painel", "Rotas de operação do Hércules e Iolau expostas no FastAPI",
          "3/3" if rotas_p_ok else "incompleto", "3/3", rotas_p_ok,
          "Rotas de consulta e disparo manual do Hércules e do Iolau.",
          "Permite acionar e monitorar ambos pelo painel administrativo.",
          "Registrar rotas em `gateway/hercules_painel.py`.", nv=1)
    rotas_m_ok = {"/v1/hercules/maturidade", "/v1/admin/hercules/maturidade", "/v1/admin/hercules/maturidade/recalcular"} <= rotas
    c.add("HC09", "hc09_rotas_maturidade", "Rotas de maturidade (100 métricas) do Hércules registradas",
          "3/3" if rotas_m_ok else "incompleto", "3/3", rotas_m_ok,
          "Endpoints público, admin (protegido) e recálculo das 100 métricas.",
          "Segue o padrão oficial de observabilidade dos agentes do Gateway.",
          "Expor rotas de maturidade em `gateway/hercules_painel.py`.", nv=1)
    c.add("HC09", "hc09_auditoria_viva", "Eventos de auditoria gravados em `audit_events`",
          ctx["audit_cnt"], ">= 1 evento", ctx["audit_cnt"] >= 1,
          "Rastro formal na tabela `audit_events` para ações do Iolau/Hércules.",
          "Atende à lei de que toda ação do Gateway vai para a auditoria.",
          "Registrar eventos via `audit.record()` nas ações executadas.", nv=2)
    req_est = {"andamento", "tartaro", "familias", "trabalhos", "motores", "iolau"}
    est_ok = req_est <= set(ctx["est"].keys())
    c.add("HC09", "hc09_resumo_painel_completo", "Contrato completo de `hercules.estado()` para o painel",
          f"{len(req_est & set(ctx['est'].keys()))}/6" if ctx["est"] else "vazio", "6/6", est_ok,
          "Presença de todas as chaves esperadas pelo frontend na resposta de estado.",
          "Evita quebra silenciosa na aba do Hércules.",
          "Manter retorno completo em `hercules.estado()`.", nv=1)

    # ---------------- HC10: Painel, Testes Automatizados & Governança (HRC-091..HRC-100)
    c.add("HC10", "hc10_js_painel_hercules", "Script de aba `gateway/static/hercules_painel.js` presente",
          "presente" if bool(src_js) else "ausente", "presente", bool(src_js),
          "Frontend dedicado da aba 💪 Hércules no painel do Gateway.",
          "Dá visibilidade humana em tempo real da fila de monstros e ações.",
          "Manter `gateway/static/hercules_painel.js`.", nv=1)
    c.add("HC10", "hc10_ui_mostra_iolau", "Aba Hércules exibe card de status e botão do 🛡️ Iolau",
          "exibido" if "iolauChamar" in src_js and "d.iolau" in src_js else "ausente", "exibido",
          "iolauChamar" in src_js and "d.iolau" in src_js,
          "Integração visual do Iolau na aba do Hércules.",
          "Permite acionar o socorro e acompanhar ações sem abrir terminal.",
          "Renderizar card do Iolau em `hercules_painel.js`.", nv=2)
    ui_mot = "iolau:" in src_js and "NVIDIA" in src_js and "Claude" in src_js
    c.add("HC10", "hc10_ui_mostra_motores", "Painel diferencia corretamente os motores NVIDIA, Claude e Iolau",
          "diferenciado" if ui_mot else "genérico", "diferenciado", ui_mot,
          "Chip `motorChip` exibe o modelo exato em vez de rótulo fixo.",
          "Mostra com honestidade qual arma ou reserva resolveu cada trabalho.",
          "Manter `motorChip(t)` completo em `hercules_painel.js`.", nv=2)
    ui_100 = "hercules/maturidade" in src_js and "HRC-001" in src_js
    c.add("HC10", "hc10_ui_mostra_100_metricas", "Painel exibe quadro das 100 métricas (`HRC-001..HRC-100`) com filtros",
          "integrado" if ui_100 else "ausente", "integrado", ui_100,
          "Quadro completo de 10 dimensões × 10 métricas e botão recalcular na aba.",
          "Permite diagnosticar e evoluir a nota do Hércules direto pelo navegador.",
          "Renderizar bloco das 100 métricas em `hercules_painel.js`.", nv=2)
    t_h = (raiz / "tests" / "test_hercules.py").is_file()
    c.add("HC10", "hc10_suite_testes_hercules", "Suíte automatizada `tests/test_hercules.py` presente",
          "presente" if t_h else "ausente", "presente", t_h,
          "Garante testes de seleção, travas, cherry-pick, reversão e cota Claude.",
          "Base para que mudanças do próprio Hércules não quebrem seu motor.",
          "Manter `tests/test_hercules.py`.", nv=1)
    t_i = (raiz / "tests" / "test_iolau.py").is_file()
    c.add("HC10", "hc10_suite_testes_iolau", "Suíte automatizada `tests/test_iolau.py` presente",
          "presente" if t_i else "ausente", "presente", t_i,
          "Testa higiene, destrava esperando, cadeia de motores, braço reserva e Asclépio.",
          "Protege a confiabilidade do agente socorrista.",
          "Manter `tests/test_iolau.py`.", nv=1)
    t_m = (raiz / "tests" / "test_hercules_metricas.py").is_file()
    c.add("HC10", "hc10_suite_testes_metricas", "Suíte automatizada `tests/test_hercules_metricas.py` presente",
          "presente" if t_m else "ausente", "presente", t_m,
          "Valida exatas 100 métricas únicas, zero colisão, persistência e rotas.",
          "Evita regressões ou colisões de código/nome nas métricas.",
          "Criar `tests/test_hercules_metricas.py`.", nv=1)
    aiq_clean = '"hercules"' in src_aiq and '"iolau"' in src_aiq
    c.add("HC10", "hc10_fila_rejeita_orfaos", "Limpeza de tarefas internas órfãs na fila inclui `hercules` e `iolau`",
          "protegido" if aiq_clean else "ausente", "protegido", aiq_clean,
          "Evita replay de chamadas internas antigas do Hércules/Iolau após reinício do Gateway.",
          "Mantém a fila limpa para os pedidos reais das apps.",
          "Manter `'hercules'` e `'iolau'` na lista de descarte de `_retomar_do_banco()`.", nv=2)
    c.add("HC10", "hc10_hist_maturidade", "Histórico evolutivo gravado em `agente_maturidade_hist` para o Hércules",
          ctx["hist_cnt"], ">= 1", ctx["hist_cnt"] >= 1,
          "Registra série histórica de evolução de nota e nível N0–N5.",
          "Permite medir se o Hércules e o Iolau estão evoluindo ao longo dos dias.",
          "Recalcular maturidade periodicamente ou pelo painel.", nv=3)
    c.add("HC10", "hc10_cardinalidade_100", "Motor entrega exatamente 100 métricas únicas (`HRC-001`..`HRC-100`)",
          len(c.itens) + 1, "= 100", len(c.itens) + 1 == 100,
          "Valida cardinalidade exata das 10 dimensões × 10 métricas exclusivas do Hércules.",
          "Garante conformidade estrutural com o sistema de maturidade do Gateway.",
          "Manter 10 métricas por dimensão HC01–HC10.", nv=1)

    itens = c.itens
    total_m = len(itens)
    m_ok = sum(1 for x in itens if x["status"] == "ok")
    m_warn = sum(1 for x in itens if x["status"] == "warn")
    m_bad = sum(1 for x in itens if x["status"] == "bad")
    nota_pct = round(m_ok / total_m * 100.0, 1) if total_m else 0.0
    nv = classificar_nivel(nota_pct)

    dimensoes: list[dict[str, Any]] = []
    for d in DIMENSOES_HERCULES:
        did = d["id"]
        sub = [x for x in itens if x["dimensao"] == did]
        dtot = len(sub)
        dok = sum(1 for x in sub if x["status"] == "ok")
        dbad = sum(1 for x in sub if x["status"] == "bad")
        dnota = round(dok / dtot * 100.0, 1) if dtot else 0.0
        dimensoes.append({
            "id": did,
            "nome": d["nome"],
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
                "INSERT OR REPLACE INTO agente_maturidade("
                "agente, nivel_int, nivel_float, nota_pct, metricas_ok, total_metricas, "
                "dimensoes_json, metricas_json, alavancas_json, calculado_em) "
                "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    AGENTE,
                    nv["nivel_int"],
                    nv["nivel_float"],
                    nota_pct,
                    m_ok,
                    total_m,
                    json.dumps(dimensoes, ensure_ascii=False),
                    json.dumps(itens, ensure_ascii=False),
                    json.dumps(alavancas, ensure_ascii=False),
                    now,
                ),
            )
            db.execute(
                "INSERT INTO agente_maturidade_hist(agente, nivel_int, nivel_float, nota_pct, metricas_ok, calculado_em) "
                "VALUES(?, ?, ?, ?, ?, ?)",
                (AGENTE, nv["nivel_int"], nv["nivel_float"], nota_pct, m_ok, now),
            )
        except Exception:
            pass

    filtradas = itens
    if dimensao:
        filtradas = [m for m in filtradas if m["dimensao"] == dimensao.upper()]
    if status:
        filtradas = [m for m in filtradas if m["status"] == status.lower()]

    res: dict[str, Any] = {
        "agente": AGENTE,
        "prefixo": PREFIXO,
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
        "dimensoes": dimensoes,
        "alavancas": alavancas,
        "duracao_ms": round((time.time() - t0) * 1000, 1),
        "calculado_em": now,
    }
    if incluir_metricas:
        res["metricas"] = filtradas
    if not dimensao and not status and incluir_metricas:
        _CACHE[AGENTE] = (now, res)
    return res


def obter_maturidade_hercules_salva(max_age_s: float = 3600.0) -> dict[str, Any]:
    """Lê a maturidade salva do Hércules no banco ou recalcula caso vencida/ausente."""
    row = db.one("SELECT * FROM agente_maturidade WHERE agente=?", (AGENTE,))
    if not row or (max_age_s > 0 and (time.time() - float(row.get("calculado_em") or 0)) > max_age_s):
        return calcular_maturidade_hercules(forcar=True)
    nota = float(row.get("nota_pct") or 0.0)
    nv = classificar_nivel(nota)
    metricas_raw = json.loads(row.get("metricas_json") or "[]")
    return {
        "agente": AGENTE,
        "prefixo": PREFIXO,
        "nivel_int": int(row.get("nivel_int") or 0),
        "nivel_float": float(row.get("nivel_float") or 0.0),
        "nivel_nome": nv["nome"],
        "nivel": nv,
        "nota_pct": nota,
        "metricas_ok": int(row.get("metricas_ok") or 0),
        "metricas_warn": sum(1 for m in metricas_raw if m.get("status") == "warn"),
        "metricas_bad": sum(1 for m in metricas_raw if m.get("status") == "bad"),
        "total_metricas": int(row.get("total_metricas") or 100),
        "total_dimensoes": len(DIMENSOES_HERCULES),
        "dimensoes": json.loads(row.get("dimensoes_json") or "[]"),
        "metricas": metricas_raw,
        "alavancas": json.loads(row.get("alavancas_json") or "[]"),
        "calculado_em": float(row.get("calculado_em") or 0.0),
    }


def historico_hercules(limit: int = 30) -> list[dict[str, Any]]:
    return db.query(
        "SELECT agente, nivel_int, nivel_float, nota_pct, metricas_ok, calculado_em "
        "FROM agente_maturidade_hist WHERE agente=? ORDER BY calculado_em DESC LIMIT ?",
        (AGENTE, max(1, min(int(limit), 200))),
    )
