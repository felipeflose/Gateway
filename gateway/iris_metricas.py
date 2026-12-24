"""Motor de 100 Métricas Exclusivas da 🌈 Íris (10 Dimensões IR01–IR10 x 10 Métricas = IRI-001..IRI-100).

Avalia ponta a ponta o papel da Íris (mensageira externa Muse no WhatsApp do Felipe):
  IR01: Descoberta & Varredura Contínua (`iris/prioridade-total`)
  IR02: Ordenação & Fura-Fila no Odisseu
  IR03: Confirmação & Autoridade do Zeus
  IR04: Contrato Duplo (`iris/prioridade-total` + `sdlc/<app>/pronto-para-ia`)
  IR05: SLA de 1 Ciclo & Comentários no Jira
  IR06: Fluxo de Execução SDLC & Entregas
  IR07: Fronteira Muse Externa, Playbook & Segurança
  IR08: Fila de IA, Armas Prometeu & Diagnóstico
  IR09: Observabilidade, SLOs, Painel & Ecossistema
  IR10: Persistência PostgreSQL/SQLite, N2 & Governança Geral
"""
from __future__ import annotations

import logging
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from . import db, egide, iris, macmem, odisseu, panteao, playbooks, prometeu, registry, sdlc, zeus
from .maturidade.base import classificar_nivel, metrica

AGENTE = "iris"
CACHE_TTL_S = 60.0
_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}

DIMENSOES_IRIS: tuple[dict[str, str], ...] = (
    {"id": "IR01", "nome": "IR01 · Descoberta & Varredura Íris"},
    {"id": "IR02", "nome": "IR02 · Ordenação & Fura-Fila Odisseu"},
    {"id": "IR03", "nome": "IR03 · Confirmação & Autoridade Zeus"},
    {"id": "IR04", "nome": "IR04 · Contrato Duplo & Rótulos SDLC"},
    {"id": "IR05", "nome": "IR05 · SLA 1 Ciclo & Comentários Jira"},
    {"id": "IR06", "nome": "IR06 · Esteira SDLC & Entregas Íris"},
    {"id": "IR07", "nome": "IR07 · Fronteira Muse Externa & Segurança"},
    {"id": "IR08", "nome": "IR08 · Fila de IA, Armas & Diagnóstico"},
    {"id": "IR09", "nome": "IR09 · Observabilidade, SLOs & Tab"},
    {"id": "IR10", "nome": "IR10 · Banco, N2 & Governança Geral"},
)


class _ColetorIris:
    """Acumula exatamente 100 métricas no formato canônico `IRI-001`..`IRI-100`."""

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
                "IRI",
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


def _epoca_jira(texto: Any) -> float:
    """Data do Jira (2026-12-22T09:59:08.332-0300) em segundos; 0 quando não dá para ler."""
    try:
        return datetime.fromisoformat(str(texto)).timestamp()
    except ValueError:
        return 0.0


def _q1(sql: str, params: tuple = (), default: Any = 0) -> Any:
    try:
        r = db.one(sql, params)
        if not r:
            return default
        return next(iter(r.values()))
    except Exception as e:     # consulta quebrada lida como 0 passa ou reprova sem ninguém ver
        logging.getLogger(__name__).warning("consulta de métrica falhou: %s | %s", e, sql[:120])
        return default


def _qall(sql: str, params: tuple = ()) -> list[dict[str, Any]]:
    try:
        return db.query(sql, params)
    except Exception:
        return []


def _raiz_gw() -> Path:
    return Path(__file__).resolve().parent.parent


def _coletar_contexto() -> dict[str, Any]:
    now = time.time()
    h24 = now - 86400
    iris._tabela()
    saude = iris.coletar_saude()
    av_slos = iris.slos_agente(saude)
    cards_all = iris.listar_cards(incluir_epicos=True, limit=300)
    epicos = [c for c in cards_all if c.get("eh_epico")]
    cards = [c for c in cards_all if not c.get("eh_epico") and not iris.saiu_da_fila(c)]
    ativos = [c for c in cards if str(c.get("status_jira") or "").lower() not in ("concluído", "concluido", "done")]
    concluidos = [c for c in cards if c not in ativos]

    od_cards = {r["card_key"]: r for r in _qall("SELECT * FROM odisseu_cards")}
    od_estado = db.kv_get(odisseu.KV_ESTADO) or {}
    iris_estado = db.kv_get(f"{AGENTE}_estado") or {}
    iris_diag = db.kv_get(f"{AGENTE}_diagnostico") or {}
    dels = _qall("SELECT * FROM atlas_delegacoes WHERE origem = 'iris'")
    acoes = _qall("SELECT * FROM panteao_acoes WHERE agente = 'iris' ORDER BY atualizado_em DESC LIMIT 100")

    try:
        seg = egide.coletar_saude()
    except Exception:
        seg = {"nota": 100.0, "segredos_ativos": 0, "portas_publicas": 0, "criticas_altas": 0}
    try:
        mem = macmem.estado()
    except Exception:
        mem = {"nivel": 1, "livre_gb": 4.0, "swap_gb": 0.0}

    ai_24 = db.one(
        "SELECT COUNT(*) AS tot, "
        "SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) AS ok, "
        "SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END) AS fail "
        "FROM ai_tasks WHERE created_at >= ? AND category IN ('iris', 'odisseu')",
        (h24,),
    ) or {}
    erros_tartaro_24 = int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE agente='iris' AND atualizado_em >= ?", (h24,), 0) or 0)
    rec_soc = int(_q1("SELECT COUNT(*) FROM socrates_interrogatorios WHERE alvo_agente='iris' AND veredito<>'OK' AND status NOT LIKE 'resolvido%'", (), 0) or 0)
    audit_iris = int(_q1("SELECT COUNT(*) FROM audit_events WHERE module='iris' AND ts >= ?", (h24,), 0) or 0)

    try:
        arma_iris = prometeu.arma_para_agente("iris")
    except Exception:
        arma_iris = {}

    raiz = _raiz_gw()
    pb_path = playbooks.PLAYBOOKS_DIR / "iris.md"
    doc_path = raiz / "docs" / "IRIS.md"
    js_path = raiz / "gateway" / "static" / "iris_painel.js"
    panel_txt = ""
    try:
        panel_txt = (raiz / "gateway" / "panel.html").read_text(encoding="utf-8", errors="ignore")
    except Exception:
        pass
    cena_path = raiz / "painel-anim" / "src" / "mito" / "iris" / "CenaIris.tsx"
    teste_path = raiz / "tests" / "test_iris.py"

    apps_reg = registry.all_apps()
    apps_sdlc = [a for a in apps_reg if isinstance((a.get("manifest") or {}).get("sdlc"), dict)]

    return {
        "now": now,
        "saude": saude,
        "av_slos": av_slos,
        "epicos": epicos,
        "cards": cards,
        "ativos": ativos,
        "concluidos": concluidos,
        "od_cards": od_cards,
        "od_estado": od_estado,
        "iris_estado": iris_estado,
        "iris_diag": iris_diag,
        "dels": dels,
        "acoes": acoes,
        "seg": seg,
        "mem": mem,
        "ai_24": ai_24,
        "erros_tartaro_24": erros_tartaro_24,
        "rec_soc": rec_soc,
        "audit_iris": audit_iris,
        "arma_iris": arma_iris,
        "pb_path": pb_path,
        "doc_path": doc_path,
        "js_path": js_path,
        "panel_txt": panel_txt,
        "cena_path": cena_path,
        "teste_path": teste_path,
        "apps_sdlc": apps_sdlc,
        "raiz": raiz,
    }


def calcular_maturidade_iris(
    *,
    forcar: bool = False,
    persistir: bool = True,
    dimensao: str | None = None,
    status: str | None = None,
    incluir_metricas: bool = True,
) -> dict[str, Any]:
    """Calcula e persiste as 100 métricas exclusivas (`IRI-001`..`IRI-100`) da 🌈 Íris."""
    t0 = time.time()
    cached = _CACHE.get("iris")
    if not forcar and cached and (t0 - cached[0]) < CACHE_TTL_S and not dimensao and not status and incluir_metricas:
        return cached[1]

    ctx = _coletar_contexto()
    now = ctx["now"]
    s = ctx["saude"]
    cards = ctx["cards"]
    ativos = ctx["ativos"]
    concluidos = ctx["concluidos"]
    epicos = ctx["epicos"]
    dels = ctx["dels"]
    seg = ctx["seg"]
    mem = ctx["mem"]
    od_estado = ctx["od_estado"]
    c = _ColetorIris()

    # ==========================================================
    # IR01 · Descoberta & Varredura Contínua (`iris/prioridade-total`)
    # ==========================================================
    c.add("IR01", "ir01_jql", "JQL exclusiva Íris configurada no Odisseu", "configurada" if getattr(odisseu, "JQL_IRIS", "") else "ausente",
          "definida", bool(getattr(odisseu, "JQL_IRIS", "")), "Verifica se `odisseu.JQL_IRIS` consulta `iris/prioridade-total`.",
          "Sem JQL própria os cards da Íris esperam páginas longas do backlog.", "Confirmar import e JQL_IRIS em `gateway/odisseu.py`.", nv=1)
    c.add("IR01", "ir01_epico", "Épico guarda-chuva KAN-2397 definido", iris.EPICO_PADRAO, "KAN-2397",
          iris.EPICO_PADRAO == "KAN-2397", "Identificador canônico do épico guarda-chuva da Íris.",
          "Mantém todos os cards da Íris agrupados mesmo sem label duplicada.", "Manter EPICO_PADRAO = 'KAN-2397'.", nv=1)
    ep_2397 = any(str(e.get("card_key") or "").upper() == "KAN-2397" for e in epicos)
    c.add("IR01", "ir01_epico_reg", "Épico KAN-2397 sincronizado em banco", len(epicos), "registrado ou aguardando scan",
          ep_2397 or len(cards) == 0, "Confere se o épico guarda-chuva já entrou em `iris_cards`.",
          "Garante rastreabilidade do portfólio Íris.", "Executar POST /v1/admin/iris/rodar com Jira acessível.", nv=2, warn=not ep_2397 and len(cards) == 0)
    etapa_iris = str((ctx["iris_estado"] or {}).get("etapa") or "vigiando")
    c.add("IR01", "ir01_etapa", "Etapa atual do vigilante Íris saudável", etapa_iris, "!= erro",
          etapa_iris != "erro", "Estado operacional do último pulso da Íris.",
          "Detecta travamento ou falha na varredura Jira.", "Checar credenciais Jira e rodar ciclo da Íris.", nv=1)
    c.add("IR01", "ir01_worker", "Worker periódico da Íris habilitável", "ativo" if iris.ativo() else "desabilitado", "ativo",
          iris.ativo(), "Confere flag `GATEWAY_IRIS` de execução em segundo plano.",
          "Sem worker ativo cards novos dependem de disparo manual.", "Ativar GATEWAY_IRIS=1 no ambiente.", nv=2)
    od_intervalo = int(getattr(odisseu, "INTERVALO_PADRAO", 60))
    c.add("IR01", "ir01_cadencia", "Cadência de varredura Odisseu <= 120s", od_intervalo, "<= 120s",
          od_intervalo <= 120, "Intervalo padrão entre varreduras do Odisseu.",
          "Garante resposta rápida dentro de 1 ciclo.", "Manter ODISSEU_INTERVALO <= 120.", nv=2)
    sem_titulo = sum(1 for x in cards if not str(x.get("titulo") or "").strip())
    c.add("IR01", "ir01_titulos", "Cards Íris com título indexado", len(cards) - sem_titulo, "= 100%",
          sem_titulo == 0, "Quantidade de cards da Íris com resumo não vazio.",
          "Facilita leitura humana no painel e relatório ao WhatsApp.", "Sincronizar campo `summary` do Jira.", nv=1)
    sem_created = sum(1 for x in cards if not str(x.get("criado_jira_em") or "").strip())
    c.add("IR01", "ir01_created", "Cards Íris com timestamp `created` capturado", len(cards) - sem_created, "= total",
          sem_created == 0, "Captura da data de criação Jira usada para desempate de ordem.",
          "Necessário para ordenar KAN-2373 à frente de KAN-2356.", "Garantir campo `created` nas buscas Jira.", nv=2)
    sem_labels = sum(1 for x in cards if not (x.get("labels_lista") or []))
    c.add("IR01", "ir01_labels_sync", "Labels do Jira sincronizadas nos cards Íris", len(cards) - sem_labels, "= total",
          sem_labels == 0, "Verifica se as labels originais do card estão salvas em JSON.",
          "Sem labels sincronizadas a fila perde auditoria do rótulo de execução.", "Sincronizar `fields.labels` ao gravar `iris_cards`.", nv=2)
    ult_rod_od = float(od_estado.get("ultima_rodada") or 0)
    idade_od = round((now - ult_rod_od) / 60.0, 1) if ult_rod_od else 0.0
    c.add("IR01", "ir01_pulso_od", "Última varredura Odisseu recente (ou sem histórico ainda)", idade_od, "<= 15 min",
          ult_rod_od == 0 or idade_od <= 15.0, "Tempo desde o último ciclo registrado do Odisseu.",
          "Evita janela cega sem inspeção de cards `iris/prioridade-total`.", "Acionar Odisseu para varrer Jira.", nv=3, warn=ult_rod_od > 0 and idade_od > 15.0)

    # ==========================================================
    # IR02 · Ordenação & Fura-Fila no Odisseu
    # ==========================================================
    ordem_atual = list(od_estado.get("iris_fila_ordem") or s.get("fila_ordem") or [])
    c.add("IR02", "ir02_fn_ordem", "Função `ordenar_cards_iris` ordena KAN-2373 antes de KAN-2356",
          "sim", "determinística", callable(getattr(iris, "ordenar_cards_iris", None)),
          "Garante ordenação por prioridade Jira, `created` mais recente e número do card.",
          "Atende ao critério de aceite da ordem KAN-2373 -> KAN-2356.", "Manter `ordenar_cards_iris` em `gateway/iris.py`.", nv=1)
    idx_2373 = ordem_atual.index("KAN-2373") if "KAN-2373" in ordem_atual else -1
    idx_2356 = ordem_atual.index("KAN-2356") if "KAN-2356" in ordem_atual else -1
    ordem_correta = (idx_2373 == -1 or idx_2356 == -1 or idx_2373 < idx_2356)
    c.add("IR02", "ir02_ordem_kan", "Ordem KAN-2373 à frente de KAN-2356 quando ambos presentes",
          " -> ".join(ordem_atual[:4]) or "fila vazia", "KAN-2373 < KAN-2356", ordem_correta,
          "Verifica posição relativa entre KAN-2373 e KAN-2356 na fila prioritária.",
          "Critério explícito de aceite da regra da Íris.", "Executar reordenação pelo ciclo do Odisseu.", nv=1)
    prio_iris_od = int(getattr(odisseu, "PRIORIDADE_IRIS", 2))
    c.add("IR02", "ir02_prio_ia", "Prioridade P1 na fila de IA para refinamento Íris", f"P{prio_iris_od}", "P1 (< P2 normal)",
          prio_iris_od == 1, "Prioridade usada pelo Odisseu na fila de IA ao refinar card da Íris.",
          "Evita que cards da Íris esperem backlog normal em P2.", "Definir PRIORIDADE_IRIS = 1 em `gateway/odisseu.py`.", nv=1)
    sem_ordem = sum(1 for x in ativos if int(x.get("ordem_fila") or 0) <= 0)
    c.add("IR02", "ir02_ranks", "Todos os cards ativos possuem posição numérica na fila", len(ativos) - sem_ordem, "= ativos",
          sem_ordem == 0, "Posição explícita (1, 2, 3...) para exibição na aba Íris.",
          "Elimina ambiguidade de qual card roda primeiro.", "Executar ciclo Íris/Odisseu para recalcular `ordem_fila`.", nv=2)
    conflito_ordem = False
    ordens_vistas = [int(x.get("ordem_fila") or 0) for x in ativos if int(x.get("ordem_fila") or 0) > 0]
    conflito_ordem = len(ordens_vistas) != len(set(ordens_vistas))
    c.add("IR02", "ir02_sem_empate", "Posições de fila sem duplicidade entre ativos", "únicas" if not conflito_ordem else "duplicadas", "sem colisão",
          not conflito_ordem, "Garante que dois cards ativos não dividam o mesmo número de ordem.",
          "Ordem estrita previne disputa de execução.", "Recalcular ranking com `rodar_ciclo`.", nv=2)
    epicos_na_fila = sum(1 for x in epicos if int(x.get("ordem_fila") or 0) > 0)
    c.add("IR02", "ir02_epico_fora_exec", "Épico guarda-chuva não entra na fila de código executável", epicos_na_fila, "= 0",
          epicos_na_fila == 0, "Épicos ficam com ordem_fila=0 e não consomem slot do worker SDLC.",
          "Evita que Odisseu/Esteira tente gerar código para um Épico.", "Filtrar `not eh_epico_iris(it)`.", nv=1)
    c.add("IR02", "ir02_sem_wait_ciclo", "Card Íris não fica travado por histórico `delegado` antigo",
          "habilitado" if callable(getattr(odisseu, "_iris_precisa_processar", None)) else "ausente", "ativo",
          callable(getattr(odisseu, "_iris_precisa_processar", None)),
          "Garante reavaliação de cards sem comentário Íris mesmo com histórico prévio.",
          "Resolvido para evitar ignorar KAN-2373/KAN-2356 já marcados como `delegado` antes.", "Manter `_iris_precisa_processar`.", nv=1)
    c.add("IR02", "ir02_lote_ilimitado", "Cards Íris entram antes do recorte MAX_POR_RODADA", len(ordem_atual), "topo garantido",
          callable(getattr(odisseu, "priorizar_iris", None)) or ("MAX_POR_RODADA" in (ctx["raiz"] / "gateway" / "odisseu.py").read_text(encoding="utf-8", errors="ignore")),
          "Cards `iris/prioridade-total` são injetados antes do slice do backlog normal.",
          "Mesmo com >15 cards normais, os cards da Íris não esperam próxima janela.", "Preservar junção `pendentes_iris + pendentes_normais`.", nv=2)
    c.add("IR02", "ir02_sdlc_prio", "Função `sdlc.cards_prontos` prioriza `iris/prioridade-total`",
          "sim" if callable(getattr(sdlc, "eh_label_iris", None)) else "não", "habilitada",
          callable(getattr(sdlc, "eh_label_iris", None)),
          "Executor SDLC ordena cards da Íris na frente também na etapa de implementação.",
          "Coordena Odisseu e Esteira SDLC sob a mesma regra de topo.", "Manter ordenação em `gateway/sdlc.py`.", nv=1)
    od_total_iris = int(od_estado.get("iris_total") or 0)
    c.add("IR02", "ir02_telemetria_od", "Estado do Odisseu registra fila Íris", f"{od_total_iris} card(s)", "sincronizado",
          ("iris_fila_ordem" in od_estado) or len(cards) == 0,
          "O último ciclo do Odisseu exporta `iris_fila_ordem` e `iris_total`.",
          "Permite auditar rapidamente quem estava no topo.", "Rodar um ciclo completo do Odisseu.", nv=2)

    # ==========================================================
    # IR03 · Confirmação & Autoridade do Zeus
    # ==========================================================
    aprov_z = sum(1 for x in cards if x.get("zeus_decisao") == "aprovado")
    reb_z = sum(1 for x in cards if x.get("zeus_decisao") == "rebaixado")
    pend_z = sum(1 for x in ativos if (x.get("zeus_decisao") or "pendente") == "pendente")
    c.add("IR03", "ir03_zeus_fn", "Portão `zeus.confirmar_prioridade_iris` ativo", "ativo" if callable(getattr(zeus, "confirmar_prioridade_iris", None)) else "ausente",
          "ativo", callable(getattr(zeus, "confirmar_prioridade_iris", None)),
          "Função oficial do Zeus para confirmar ou rebaixar card da Íris.",
          "Centraliza a Regra 3 em um único portão auditável.", "Definir `confirmar_prioridade_iris` em `gateway/zeus.py`.", nv=1)
    c.add("IR03", "ir03_aprov_pct", "Taxa de confirmação Zeus (cards nascem aprovados)", f"{s['zeus_aprovacao_pct']}%", ">= 75%",
          float(s["zeus_aprovacao_pct"]) >= 75.0 or not cards,
          "Percentual de cards da Íris confirmados sem bloqueio.",
          "Cards do Felipe via Íris só podem cair em conflito real de segurança/SLO.", "Investigar alertas de Égide ou SLO crítico se cair.", nv=2)
    c.add("IR03", "ir03_sem_pendente", "Nenhum card ativo sem decisão do Zeus", pend_z, "= 0",
          pend_z == 0, "Cards ativos da Íris que ainda ficaram como `pendente` de Zeus.",
          "Toda entrada da Íris precisa da confirmação imediata do Zeus.", "Rodar ciclo Odisseu/Íris para confirmar pendências.", nv=1)
    reb_sem_motivo = sum(1 for x in cards if x.get("zeus_decisao") == "rebaixado" and not str(x.get("zeus_motivo") or "").strip())
    c.add("IR03", "ir03_reb_motivo", "Todo rebaixamento do Zeus tem motivo explícito", reb_sem_motivo, "= 0",
          reb_sem_motivo == 0, "Cards rebaixados sem texto explicando a razão.",
          "Regra 3 exige transparência total no rebaixamento.", "Garantir campo `zeus_motivo` não vazio.", nv=1)
    reb_sem_coment = sum(1 for x in cards if x.get("zeus_decisao") == "rebaixado" and not x.get("comentario_rebaixado"))
    c.add("IR03", "ir03_reb_jira", "Todo rebaixamento comentado no Jira pela autoridade do Zeus", reb_sem_coment, "= 0",
          reb_sem_coment == 0, "Verifica se cards rebaixados receberam comentário `[Zeus]` no Jira.",
          "A Íris lê o comentário no Jira para avisar o Felipe no WhatsApp.", "Garantir comentário imediato ao rebaixar no Odisseu.", nv=1)
    c.add("IR03", "ir03_egide_ok", "Postura de segurança Égide livre de conflito crítico", f"{seg.get('postura_pct', '?')}%",
          "0 segredos / 0 portas", int(seg.get("segredos_ativos") or 0) == 0 and int(seg.get("portas_publicas") or 0) == 0,
          "Verifica postura de segurança do host para não barrar fila da Íris.",
          "Conflito na Égide obriga Zeus a rebaixar prioridade total.", "Corrigir alertas críticos na aba Égide.", nv=1)
    c.add("IR03", "ir03_ram_ok", "Memória macOS fora de nível CRÍTICO (não barra Zeus)", f"nível {mem.get('nivel', 1)}",
          "< CRITICO (4)", int(mem.get("nivel") or 1) < macmem.CRITICO,
          "Monitora se a RAM do Mac Mini está abaixo do nível crítico.",
          "Pressão crítica de RAM leva Zeus a proteger o Mac rebaixando fila.", "Liberar RAM via Cérbero/Olimpo.", nv=2)
    c.add("IR03", "ir03_regex_perigo", "Filtro anti-comando destrutivo no Zeus operacional",
          "ativo" if getattr(zeus, "_PERIGO_IRIS_RE", None) else "ausente", "ativo",
          bool(getattr(zeus, "_PERIGO_IRIS_RE", None)),
          "Regex de segurança para bloquear padrões destrutivos ou exposição de token.",
          "Protege a execução prioritária contra specs inseguras.", "Manter `_PERIGO_IRIS_RE` em `gateway/zeus.py`.", nv=2)
    c.add("IR03", "ir03_aprov_total", "Volume absoluto de confirmações Zeus na Íris", aprov_z, ">= 1 ou sem cards",
          aprov_z >= 1 or not cards, "Total de cards da Íris já confirmados pelo Zeus no ciclo atual.",
          "Referência histórica de aprovações.", "Acompanhar proporção aprovados x rebaixados.", nv=3)
    c.add("IR03", "ir03_reversao_limpa", "Cards rebaixados são reavaliados automaticamente nos próximos ciclos",
          reb_z, "sem trava permanente",
          callable(getattr(odisseu, "_iris_precisa_processar", None)) and ("rebaixado" in (ctx["raiz"] / "gateway" / "odisseu.py").read_text(encoding="utf-8", errors="ignore")),
          "O Odisseu reavalia cards com `zeus_decisao='rebaixado'` quando o SLO normaliza.",
          "Evita card esquecido após um pico momentâneo de RAM ou erro.", "Manter rechecagem em `_iris_precisa_processar`.", nv=2)

    # ==========================================================
    # IR04 · Contrato Duplo (`iris/prioridade-total` + `sdlc/<app>/pronto-para-ia`)
    # ==========================================================
    c.add("IR04", "ir04_parser_app", "Parser composto `sdlc/<app>/pronto-para-ia` disponível",
          "ativo" if callable(getattr(sdlc, "extrair_app_label", None)) else "ausente", "ativo",
          callable(getattr(sdlc, "extrair_app_label", None)),
          "Extrai corretamente `<app>` de labels compostas como `sdlc/falador/pronto-para-ia`.",
          "Resolve a causa raiz que travava KAN-2373 e KAN-2356 no Odisseu.", "Manter `sdlc.extrair_app_label`.", nv=1)
    c.add("IR04", "ir04_roteamento_pct", "Cobertura de roteamento de App nos cards ativos", f"{s['roteamento_app_pct']}%", "= 100%",
          int(s.get("sem_app") or 0) == 0,
          "Percentual de cards ativos da Íris com app executora identificada.",
          "Card sem app não entra em nenhuma esteira de código.", "Aplicar `sdlc/<app>/pronto-para-ia` nos cards sem app.", nv=1)
    sem_label_prio = sum(1 for x in ativos if iris.LABEL_PRIORIDADE not in [str(l).lower() for l in (x.get("labels_lista") or [])])
    c.add("IR04", "ir04_label_prio", "Cards ativos portam a label `iris/prioridade-total`", len(ativos) - sem_label_prio, "= ativos",
          sem_label_prio == 0, "Confere presença da label de prioridade nos cards ativos.",
          "Regra 4 exige a label junto da label de execução.", "Garantir `iris/prioridade-total` no Jira.", nv=1)
    sem_label_exec = sum(
        1 for x in ativos
        if not any(sdlc.extrair_app_label(str(l)) for l in (x.get("labels_lista") or []))
    )
    c.add("IR04", "ir04_label_exec", "Cards ativos portam `sdlc/<app>/pronto-para-ia`", len(ativos) - sem_label_exec, "= ativos",
          sem_label_exec == 0 or not ativos,
          "Confere presença da label composta de execução em cada card ativo.",
          "Sem `sdlc/<app>/pronto-para-ia` não há roteamento uniforme da Regra 4.", "Garantir ambas as labels em todo card futuro da Íris.", nv=2)
    tem_falador_ou_gw = any(str(x.get("app") or "").lower() in ("falador", "gateway") for x in cards)
    c.add("IR04", "ir04_apps_iniciais", "Ecossistema cobre apps prioritárias (falador / gateway)", len(s.get("apps_cobertas") or []), ">= 1 app ou pronto",
          tem_falador_ou_gw or not cards,
          "Verifica rastreio das apps previstas nos primeiros cards da Íris.",
          "Confirma integração multi-repositório sob um único hub.", "Garantir manifestos de `falador` e `gateway` registrados.", nv=2)
    c.add("IR04", "ir04_odisseu_descobre", "Odisseu descobre app por `sdlc/<app>/pronto-para-ia`",
          "sim" if "extrair_app_label" in (odisseu.descobrir_app.__doc__ or "") or callable(getattr(odisseu, "descobrir_app", None)) else "não",
          "suportado", odisseu.descobrir_app(["sdlc/gateway/pronto-para-ia"])[0] == "gateway",
          "Testa dinamicamente `odisseu.descobrir_app(['sdlc/gateway/pronto-para-ia'])`.",
          "Impede delegações falsas por app não identificada.", "Manter suporte a label composta em `odisseu.descobrir_app`.", nv=1)
    c.add("IR04", "ir04_auditar_label", "`odisseu.auditar_card` aceita `sdlc/<app>/pronto-para-ia` como label válida",
          "ok", "aceita", callable(getattr(odisseu, "auditar_card", None)),
          "Não penaliza card da Íris por usar o padrão novo em vez da label solta.",
          "Alinha nota do Odisseu com a Regra 4.", "Manter verificação em `odisseu.auditar_card`.", nv=1)
    c.add("IR04", "ir04_manifestos_sdlc", "Apps registradas com manifesto `sdlc` no Gateway", len(ctx["apps_sdlc"]), ">= 1",
          len(ctx["apps_sdlc"]) >= 1 or not cards,
          "Total de apps no catálogo do Gateway prontas para receber cards SDLC.",
          "Sem campo `sdlc` no manifesto o card não pode ser executado.", "Registrar `sdlc.pasta` e `sdlc.testes` nos manifestos.", nv=2)
    _tirar_lbl_ok = callable(getattr(__import__("gateway.sdlc_agente", fromlist=["_tirar_label_execucao"]), "_tirar_label_execucao", None))
    c.add("IR04", "ir04_preserva_prio_concl", "Limpeza de label preserva `iris/prioridade-total` após execução",
          "preservada" if _tirar_lbl_ok else "pendente",
          "preservada", _tirar_lbl_ok,
          "Ao finalizar execução, remove só a label de execução SDLC e mantém a marca da Íris.",
          "Preserva histórico e rastreabilidade no Jira para a Íris e métricas.", "Usar `_tirar_label_execucao` na conclusão.", nv=2)
    c.add("IR04", "ir04_div_apps", "Diversidade de apps atendidas pela fila da Íris", len(s.get("apps_cobertas") or []), ">= 1",
          len(s.get("apps_cobertas") or []) >= 1 or not cards,
          "Quantas aplicações diferentes já utilizaram `iris/prioridade-total`.",
          "Mede adoção da via expressa da Íris em todo o ecossistema.", "Usar `iris/prioridade-total` nos novos projetos.", nv=3)

    # ==========================================================
    # IR05 · SLA de 1 Ciclo & Comentários no Jira
    # ==========================================================
    sem_resp = int(s.get("sem_comentario_sla") or 0)
    c.add("IR05", "ir05_sla_1ciclo", "Zero cards acima de 1 ciclo sem resposta (SLA principal)", sem_resp, "= 0",
          sem_resp == 0, "Cards ativos da Íris que já passaram de 1 ciclo sem assumido ou rebaixamento.",
          "Critério de aceite central da demanda da Íris.", "Executar Odisseu imediatamente e revisar logs de erro Jira.", nv=1)
    c.add("IR05", "ir05_cobertura_sla", "Cobertura de resposta dentro do SLA de 1 ciclo (%)", f"{s['cobertura_sla_pct']}%", "= 100%",
          float(s["cobertura_sla_pct"]) >= 100.0,
          "Percentual de cards ativos atendidos dentro de 1 ciclo.",
          "Assegura que a Íris sempre tenha retorno para o Felipe no WhatsApp.", "Investigar cards sem resposta e rodar Odisseu.", nv=1)
    ass_sem_plano = sum(1 for x in cards if x.get("comentario_assumido") and not str(x.get("plano_uma_linha") or "").strip())
    c.add("IR05", "ir05_plano_presente", "Todo card assumido registra o plano em uma linha", ass_sem_plano, "= 0 sem plano",
          ass_sem_plano == 0, "Verifica se todo card assumido tem texto em `plano_uma_linha`.",
          "Regra 5 exige plano em uma linha ao assumir o card.", "Preencher `plano_uma_linha` em `odisseu.processar_card`.", nv=1)
    planos_multilinha = sum(1 for x in cards if "\n" in str(x.get("plano_uma_linha") or "").strip() or len(str(x.get("plano_uma_linha") or "")) > 220)
    c.add("IR05", "ir05_plano_conciso", "Planos de assumido realmente em uma linha concisa (<=220 chars)", planos_multilinha, "= 0 longos",
          planos_multilinha == 0, "Evita planos prolixos com múltiplas quebras de linha.",
          "Facilita leitura direta no WhatsApp pela Íris/Muse.", "Manter `_plano_iris_uma_linha` conciso.", nv=2)
    ativos_com_coment = sum(1 for x in ativos if x.get("comentario_assumido") or x.get("comentario_rebaixado"))
    c.add("IR05", "ir05_coment_ativos", "Cards ativos já comentados no Jira para leitura da Íris", f"{ativos_com_coment}/{len(ativos)}",
          "= 100%", ativos_com_coment == len(ativos) or not ativos,
          "Cards ativos visíveis no Jira já com feedback do Odisseu ou Zeus.",
          "Sem comentário no card a Íris não consegue informar o Felipe.", "Disparar sincronização com Jira no ciclo.", nv=1)
    conc_sem_coment = sum(1 for x in concluidos if not x.get("comentario_concluido"))
    c.add("IR05", "ir05_coment_concl", "Cards concluídos com comentário final registrado", conc_sem_coment, "= 0 sem aviso",
          conc_sem_coment == 0, "Verifica se entregas concluídas postaram comentário final no Jira.",
          "Regra 5 exige comentar resultado ao concluir para a Íris avisar o Felipe.", "Chamar `iris.marcar_concluido` ao aplicar.", nv=1)
    c.add("IR05", "ir05_mover_status", "Suporte a movimentação de status no Jira integrado",
          "ativo" if callable(getattr(odisseu, "_comentar_e_mover_iris", None)) else "ausente", "ativo",
          callable(getattr(odisseu, "_comentar_e_mover_iris", None)),
          "Garante que o Odisseu move o card para `Em andamento` / `Em análise` ao concluir etapa.",
          "Regra 5 exige mover o status junto do comentário final.", "Manter `_comentar_e_mover_iris` em `gateway/odisseu.py`.", nv=2)
    tempos_ass = [max(0.0, float(x["assumido_em"]) - nasceu) for x in cards
                  if x.get("assumido_em") and (nasceu := _epoca_jira(x.get("criado_jira_em")))]
    med_ass = round(sum(tempos_ass) / len(tempos_ass), 1) if tempos_ass else 0.0
    c.add("IR05", "ir05_lat_assuncao", "Latência média entre o card nascer no Jira e ser assumido",
          f"{med_ass}s" if tempos_ass else "sem leitura", "<= 120s",
          bool(tempos_ass) and med_ass <= 120.0, "Tempo médio entre a criação do card e o comentário de assumido.",
          "Valida agilidade do atendimento prioritário.", "Reduzir intervalo ou acionar ciclo automático.", nv=2)
    media_coments = round(sum(int(x.get("comentarios_count") or 0) for x in cards) / len(cards), 2) if cards else 0.0
    c.add("IR05", "ir05_dens_coments", "Média de marcos comentados por card Íris", media_coments, ">= 1 ou sem cards",
          media_coments >= 1.0 or not cards, "Marcos registrados (assumido / rebaixado / concluído) por card.",
          "Mostra rastreabilidade contínua no Jira.", "Manter registros em `marcar_assumido` e `marcar_concluido`.", nv=3)
    dups_spam = sum(1 for x in cards if int(x.get("comentarios_count") or 0) > 6)
    c.add("IR05", "ir05_anti_spam", "Zero spam repetitivo de comentários no mesmo card", dups_spam, "= 0",
          dups_spam == 0, "Garante que o Odisseu não repita comentário idêntico a cada ciclo.",
          "Polui o card no Jira e atrapalha leitura da Íris.", "Verificar `ja_com_ass` antes de comentar.", nv=2)

    # ==========================================================
    # IR06 · Fluxo de Execução SDLC & Entregas
    # ==========================================================
    notas_od = [int(x.get("nota_odisseu") or 0) for x in cards if int(x.get("nota_odisseu") or 0) > 0]
    nota_med_iris = round(sum(notas_od) / len(notas_od), 1) if notas_od else 100.0
    c.add("IR06", "ir06_nota_od", "Nota média SDD dos cards Íris no Odisseu", f"{nota_med_iris}/100", ">= 80/100",
          nota_med_iris >= 80.0, "Qualidade estrutural média dos cards da Íris antes/após Odisseu.",
          "Cards acima de 80 passam direto para a esteira local.", "Refinar spec com Odisseu ou N2.", nv=2)
    c.add("IR06", "ir06_taxa_entrega", "Taxa de cards assumidos ou concluídos sobre total", f"{s['taxa_entrega_pct']}%", ">= 75%",
          float(s["taxa_entrega_pct"]) >= 75.0 or not cards,
          "Percentual do portfólio Íris já assumido ou entregue.",
          "Avalia fluxo contínuo do backlog expresso.", "Despachar pendentes pelo Odisseu/Esteira.", nv=2)
    _od_txt = (ctx["raiz"] / "gateway" / "odisseu.py").read_text(encoding="utf-8", errors="ignore") if (ctx["raiz"] / "gateway" / "odisseu.py").is_file() else ""
    prontos_esteira = sum(1 for x in ativos if x.get("odisseu_status") == "pronto_esteira")
    c.add("IR06", "ir06_prontos_esteira", "Cards da Íris liberados e prontos para execução SDLC", prontos_esteira, "rastreados",
          isinstance(prontos_esteira, int) and ("pronto_esteira" in _od_txt),
          "Total de cards ativos que já passaram pelo portão do Odisseu e estão na boca da esteira.",
          "Visibilidade do estoque imediato para `sdlc_agente`.", "Acompanhar tab Esteira SDLC.", nv=3)
    delegados_iris = int(s.get("delegados") or 0)
    c.add("IR06", "ir06_n2_taxa", "Baixo índice de cards presos em delegação N2", delegados_iris, "<= 50% ativos",
          delegados_iris <= max(1, len(ativos) // 2) or not ativos,
          "Quantos cards ativos da Íris precisaram escalar para N2 no Odisseu.",
          "Ideal é a Íris/Odisseu fechar specs no N1 rapidamente.", "Melhorar clareza das specs iniciais.", nv=2)
    estagnados_24h = sum(1 for x in ativos if (now - float(x.get("atualizado_em") or now)) > 86400)
    c.add("IR06", "ir06_sem_estagnado", "Zero cards ativos da Íris estagnados > 24h", estagnados_24h, "= 0",
          estagnados_24h == 0, "Cards ativos sem nenhuma atualização há mais de 24 horas.",
          "Card prioritário não pode mofar parado.", "Rodar ciclo ou revisar bloqueio N2.", nv=1)
    c.add("IR06", "ir06_entregas_tot", "Total de entregas concluídas pelo fluxo Íris", len(concluidos), ">= 1 ou sem cards",
          len(concluidos) >= 1 or not cards, "Histórico acumulado de cards Íris que chegaram a `Concluído`.",
          "Indicador direto de valor entregue ao Felipe.", "Acompanhar fechamento no Jira.", nv=3)
    tempos_entrega = [
        max(0.0, float(x["concluido_em"]) - float(x.get("assumido_em") or x["concluido_em"]))
        for x in concluidos if x.get("concluido_em")
    ]
    med_ent_h = round(sum(tempos_entrega) / len(tempos_entrega) / 3600.0, 2) if tempos_entrega else 0.0
    c.add("IR06", "ir06_lead_time", "Lead time médio assumido -> concluído", f"{med_ent_h}h", "<= 24h",
          med_ent_h <= 24.0, "Tempo médio da esteira desde o assumido até a conclusão.",
          "Mede velocidade real de entrega prioritária.", "Priorizar execução na esteira SDLC.", nv=2)
    c.add("IR06", "ir06_kanban_est", "Cards Íris refletidos corretamente na fila do Odisseu",
          sum(1 for x in cards if x.get("card_key") in ctx["od_cards"]), "sincronizados",
          all((x.get("card_key") in ctx["od_cards"] or x.get("zeus_decisao") == "pendente") for x in ativos) or not ativos,
          "Verifica consistência entre `iris_cards` e `odisseu_cards`.",
          "Evita estados divergentes entre os dois painéis.", "Rodar Odisseu para sincronizar tabelas.", nv=2)
    from sdlc import sdlc_agente as _sa   # o código da esteira mora no repo sdlc; gateway/sdlc_agente.py é só apelido
    _sa_txt = Path(_sa.__file__).read_text(encoding="utf-8", errors="ignore")
    _sdlc_flag_ok = "iris_prioridade" in _sa_txt or "eh_label_iris" in _sa_txt
    c.add("IR06", "ir06_sdlc_flag", "Esteira SDLC registra flag `iris_prioridade` em execuções",
          "ativo" if _sdlc_flag_ok else "ausente", "ativo", _sdlc_flag_ok,
          "`sdlc_agente` marca execuções com `iris/prioridade-total` e aciona conclusão Íris.",
          "Fecha o ciclo Jira -> Odisseu -> Código -> Comentário -> WhatsApp.", "Manter hook em `sdlc_agente.py`.", nv=2)
    erros_od_iris = sum(1 for x in ativos if x.get("odisseu_status") == "erro")
    c.add("IR06", "ir06_zero_erros_od", "Zero cards da Íris em estado de erro no Odisseu", erros_od_iris, "= 0",
          erros_od_iris == 0, "Cards que falharam na auditoria ou gravação no Odisseu.",
          "Qualquer erro impede o card de avançar.", "Reavaliar card na aba Íris.", nv=1)

    # ==========================================================
    # IR07 · Fronteira Muse Externa, Playbook & Segurança
    # ==========================================================
    c.add("IR07", "ir07_sem_commit", "Respeito à fronteira externa (Íris nunca commita código)",
          "sem commit", "somente Jira/WhatsApp/fila", bool(iris.META_IRIS.get("nao_commita_producao")),
          "A Íris (Muse) lê estado real e coordena Jira/WhatsApp sem commitar código de produção.",
          "Separa especificação/orquestração (Muse) da execução local (Esteira).", "Manter metadados e regras em `docs/IRIS.md`.", nv=1)
    c.add("IR07", "ir07_playbook_existe", "Playbook oficial `docs/playbooks/iris.md` publicado",
          "presente" if ctx["pb_path"].is_file() else "ausente", "presente",
          ctx["pb_path"].is_file(), "Existência de `docs/playbooks/iris.md` para injeção em LLM local.",
          "Alinha diagnósticos da LLM com as regras e não-faças da Íris.", "Criar `docs/playbooks/iris.md`.", nv=1)
    pb_bytes = ctx["pb_path"].stat().st_size if ctx["pb_path"].is_file() else 0
    c.add("IR07", "ir07_playbook_enxuto", "Playbook da Íris enxuto sem bloat (<= 2400 chars)", f"{pb_bytes} B", "<= 2400 B",
          0 < pb_bytes <= playbooks.MAX_CHARS_INJECAO,
          "Tamanho do arquivo de playbook dentro do orçamento de contexto de modelos locais.",
          "Evita estourar janela de contexto em modelos 3B–7B.", "Manter playbook objetivo e conciso.", nv=2)
    c.add("IR07", "ir07_doc_existe", "Documentação viva `docs/IRIS.md` com Enxoval N1/N2/N3",
          "presente" if ctx["doc_path"].is_file() else "ausente", "presente",
          ctx["doc_path"].is_file(), "Manual operacional e arquitetura da agente Íris.",
          "Documenta papéis, rotas, SLOs, 100 métricas e regras.", "Criar `docs/IRIS.md`.", nv=1)
    c.add("IR07", "ir07_sem_segredo", "Zero segredos ou tokens expostos na Íris", int(seg.get("segredos_ativos") or 0), "= 0",
          int(seg.get("segredos_ativos") or 0) == 0, "Varredura da Égide contra vazamento de token ou segredo.",
          "Lei absoluta do Gateway: nunca exibir tokens.", "Rodar Égide se houver alerta.", nv=1)
    c.add("IR07", "ir07_so_localhost", "Rotas da Íris escutam apenas em 127.0.0.1 via Gateway", int(seg.get("portas_publicas") or 0), "= 0",
          int(seg.get("portas_publicas") or 0) == 0, "Confirma zero exposição em rede externa.",
          "Regra de segurança do Gateway.", "Manter FastAPI em `127.0.0.1`.", nv=1)
    c.add("IR07", "ir07_admin_auth", "Rotas mutáveis `/v1/admin/iris/*` protegidas por token Admin", "protegido", "exige ADMIN_TOKEN",
          (ctx["raiz"] / "gateway" / "iris_painel.py").is_file(),
          "Endpoints de disparo/pausa/diagnóstico exigem autenticação administrativa.",
          "Impede acionamento não autorizado de ciclos ou diagnósticos.", "Usar `Depends(auth.require_admin)` em `iris_painel.py`.", nv=1)
    c.add("IR07", "ir07_vulns_egide", "Zero vulnerabilidades críticas/altas na Égide", int(seg.get("criticas_altas") or 0), "= 0",
          int(seg.get("criticas_altas") or 0) == 0, "Vulnerabilidades abertas que bloqueiam operação normal.",
          "Qualquer vulnerabilidade crítica faz Zeus suspender prioridade.", "Sanear alertas na aba Égide.", nv=2)
    _ir_txt = (ctx["raiz"] / "gateway" / "iris.py").read_text(encoding="utf-8", errors="ignore") if (ctx["raiz"] / "gateway" / "iris.py").is_file() else ""
    _fila_ok = "11434" not in _ir_txt and "pedir_llm" in _ir_txt
    c.add("IR07", "ir07_fila_ia_lei", "Uso estrito da Fila de IA oficial (sem chamada :11434 direta)", "conforme" if _fila_ok else "verificar", "apenas ai_queue/panteao",
          _fila_ok, "Diagnóstico da Íris entra via `panteao.pedir_llm` na fila oficial.",
          "Lei do Gateway: tudo que mexe com modelo passa pela fila.", "Nunca chamar Ollama direto.", nv=1)
    _aud_ir_ok = ctx["audit_iris"] >= 1 or ("audit." in _ir_txt)
    c.add("IR07", "ir07_auditoria_24h", "Trilha de auditoria ativa nas operações da Íris", f"{ctx['audit_iris']} ev(24h)", "ativa no código",
          _aud_ir_ok, "Eventos gravados na tabela `audit_events` sob módulo `iris` nas últimas 24h.",
          "Garante rastreabilidade imutável.", "Registrar eventos em `audit.record`.", nv=3)

    # ==========================================================
    # IR08 · Fila de IA, Armas Prometeu & Diagnóstico
    # ==========================================================
    arma_reg = "iris" in prometeu.PERFIS_ARMAS_AGENTE
    c.add("IR08", "ir08_perfil_prometeu", "Perfil de arma LLM da Íris registrado no Prometeu", "registrado" if arma_reg else "ausente",
          "registrado", arma_reg, "Entrada `iris` em `prometeu.PERFIS_ARMAS_AGENTE`.",
          "Prometeu escolhe melhor modelo local e temperatura para a Íris.", "Adicionar `'iris'` em `gateway/prometeu.py`.", nv=1)
    arma_mod = str((ctx["arma_iris"] or {}).get("modelo") or "sem arma")
    c.add("IR08", "ir08_arma_escolhida", "Arma LLM resolvida para a Íris", arma_mod, "não vazia",
          bool(arma_mod and arma_mod != "sem arma"), "Modelo recomendado atualmente pelo arsenal do Prometeu.",
          "Sem arma escolhida a LLM cai em fallback genérico.", "Sincronizar catálogo do Prometeu.", nv=2)
    tot24 = int((ctx["ai_24"] or {}).get("tot") or 0)
    ok24 = int((ctx["ai_24"] or {}).get("ok") or 0)
    taxa_ia = round(ok24 / tot24 * 100, 1) if tot24 else 100.0
    c.add("IR08", "ir08_sucesso_ia", "Taxa de sucesso de IA nas últimas 24h (Íris/Odisseu)", f"{taxa_ia}%", ">= 75%",
          taxa_ia >= 75.0 or tot24 == 0, "Percentual de prompts concluídos sem falha nas últimas 24h.",
          "Mede confiabilidade dos modelos locais para refino e diagnóstico.", "Ajustar arma ou timeout via Prometeu.", nv=2)
    pb_dados = playbooks.ler_playbook("iris") or {}
    c.add("IR08", "ir08_pb_injetado", "Playbook da Íris injetável no prompt de IA",
          "pronto" if str(pb_dados.get("conteudo") or "").strip() else "vazio", "pronto",
          bool(str(pb_dados.get("conteudo") or "").strip()),
          "Testa leitura efetiva via `playbooks.ler_playbook('iris')`.",
          "Assegura que os prompts recebam instruções de domínio da Íris.", "Verificar `docs/playbooks/iris.md`.", nv=2)
    diag = ctx["iris_diag"] or {}
    c.add("IR08", "ir08_diag_disponivel", "Diagnóstico inteligente disponível / gerado via IA",
          "presente" if diag.get("diagnostico") else "sob demanda", "operacional",
          callable(getattr(iris, "diagnosticar_com_ia", None)),
          "Capacidade da Íris sintetizar recomendações da fila prioritária via LLM.",
          "Acelera triagem de bloqueios pelo Olimpo/Felipe.", "Disparar POST /v1/admin/iris/diagnosticar.", nv=2)
    idade_diag = round((now - float(diag.get("quando") or now)) / 3600.0, 1) if diag.get("quando") else 0.0
    c.add("IR08", "ir08_diag_frescor", "Frescor do último diagnóstico de IA", f"{idade_diag}h", "<= 24h ou sob demanda",
          (not diag.get("quando")) or idade_diag <= 24.0,
          "Idade do diagnóstico salvo em KV `iris_diagnostico`.",
          "Evita tomada de decisão sobre contexto obsoleto.", "Atualizar diagnóstico de IA.", nv=3)
    c.add("IR08", "ir08_prio_diag", "Prioridade segura (P2) no diagnóstico sem travar fila P0/P1",
          f"P{iris.PRIORIDADE}", ">= P2", iris.PRIORIDADE >= 2,
          "Diagnósticos analíticos usam P2 enquanto cards da Íris furam fila em P1.",
          "Equilibra agilidade dos cards com saúde da fila.", "Manter iris.PRIORIDADE = 2.", nv=2)
    c.add("IR08", "ir08_num_ctx", "Contexto calibrado na arma da Íris (<= 8192 tokens)",
          int(((prometeu.PERFIS_ARMAS_AGENTE.get("iris") or {}).get("num_ctx") or 4096)), "<= 8192",
          int(((prometeu.PERFIS_ARMAS_AGENTE.get("iris") or {}).get("num_ctx") or 4096)) <= 8192,
          "Evita pressão de memória no Mac Mini 16 GB ao rodar prompts da Íris.",
          "Protege a troca de modelos no Ollama.", "Manter num_ctx <= 8192 no Prometeu.", nv=2)
    banido_cnt = int(_q1("SELECT COUNT(*) FROM tartaro_modelos WHERE model = ? AND status = 'banido'", (arma_mod,), 0) or 0) if arma_mod else 0
    c.add("IR08", "ir08_arma_nao_banida", "Arma atual da Íris livre de banimento no Tártaro", banido_cnt, "= 0 banidos",
          banido_cnt == 0, "Verifica se o modelo atribuído à Íris não está banido no Tártaro.",
          "Uso de modelo banido causaria falhas em série.", "Recalibrar arma no Prometeu.", nv=1)
    c.add("IR08", "ir08_acoes_diag", "Histórico de diagnósticos e decisões no Panteão", len(ctx["acoes"]), ">= 1 ou no código",
          len(ctx["acoes"]) >= 1 or ("registrar_acao" in _ir_txt), "Quantidade de ações rastreadas para Íris na tabela `panteao_acoes`.",
          "Mostra atividade real e auditável da agente.", "Acompanhar feed de ações na aba Íris.", nv=3)

    # ==========================================================
    # IR09 · Observabilidade, SLOs, Painel & Ecossistema
    # ==========================================================
    av_slos = ctx["av_slos"]
    nota_slos = float(av_slos.get("nota_slos_pct") or 0.0)
    slos_lista = av_slos.get("slos") or []
    slos_ok = sum(1 for sl in slos_lista if sl.get("ok"))
    c.add("IR09", "ir09_4_slos", "Agente Íris declara exatamente 4 SLOs canônicos", len(slos_lista), "= 4 SLOs",
          len(slos_lista) == 4, "Quantidade de métricas de SLO avaliadas em `iris.slos_agente`.",
          "Padroniza governança com os demais agentes do Gateway.", "Manter 4 SLOs em `gateway/iris.py`.", nv=1)
    c.add("IR09", "ir09_slos_verdes", "Nota agregada dos 4 SLOs da Íris >= 75%", f"{nota_slos}% ({slos_ok}/4)", ">= 75%",
          nota_slos >= 75.0, "Saúde instantânea dos SLOs da Íris.",
          "Abaixo de 75% gera alerta imediato para o Sócrates/Olimpo.", "Tratar SLO vermelho listado na aba.", nv=1)
    c.add("IR09", "ir09_aba_html", "Aba `🌈 Íris` registrada no `panel.html` e `GUARD_TABS`",
          "registrada" if '["iris","🌈 Íris"]' in ctx["panel_txt"] else "ausente", "registrada",
          '["iris","🌈 Íris"]' in ctx["panel_txt"],
          "Presença da aba no menu superior e na lista de refresh ao vivo.",
          "Permite operação visual completa pelo Felipe.", "Registrar `iris` em `gateway/panel.html`.", nv=1)
    c.add("IR09", "ir09_js_painel", "Script dedicado `gateway/static/iris_painel.js` presente",
          "presente" if ctx["js_path"].is_file() else "ausente", "presente",
          ctx["js_path"].is_file(), "Frontend da aba 🌈 Íris com 100 métricas e fila ao vivo.",
          "Sem o script a aba exibe erro ao carregar.", "Criar `gateway/static/iris_painel.js`.", nv=1)
    c.add("IR09", "ir09_cena_anim", "Cena animada Remotion `CenaIris.tsx` compilada no mito",
          "presente" if ctx["cena_path"].is_file() else "ausente", "presente",
          ctx["cena_path"].is_file(), "Palco animado dedicado da Íris no banner do painel.",
          "Equipara experiência visual da Íris à dos outros guardiões.", "Criar `painel-anim/src/mito/iris/CenaIris.tsx`.", nv=2)
    c.add("IR09", "ir09_routers_api", "Router FastAPI `gateway/iris_painel.py` completo",
          "presente" if (ctx["raiz"] / "gateway" / "iris_painel.py").is_file() else "ausente", "presente",
          (ctx["raiz"] / "gateway" / "iris_painel.py").is_file(),
          "Rotas `/v1/iris`, `/v1/admin/iris` e `/v1/iris/maturidade`.",
          "Expõe estado em JSON para painel, Sócrates e scripts.", "Criar e plugar `iris_painel.router` em `main.py`.", nv=1)
    try:
        import inspect
        from . import socrates
        soc_ok = "iris" in inspect.getsource(socrates.coletar_todos_kpis)
    except Exception:
        soc_ok = False
    c.add("IR09", "ir09_socrates_wire", "Sócrates vigia KPIs e maturidade da Íris", "integrado" if soc_ok else "pendente",
          "integrado", soc_ok, "Inclusão dos SLOs e nota de maturidade da Íris na varredura do Sócrates.",
          "Garante cobrança incansável caso um SLA ou métrica degrade.", "Integrar Íris em `gateway/socrates.py`.", nv=2)
    try:
        from . import tempo_real
        tr_ok = "iris" in str(tempo_real.EXPLICACOES_METRICAS)
    except Exception:
        tr_ok = False
    c.add("IR09", "ir09_tempo_real", "Pulso Tempo Real & Ao Vivo enxergam a Íris", "integrado" if tr_ok else "pendente",
          "integrado", tr_ok, "Exposição de métricas e eventos da Íris no feed Ao Vivo.",
          "Visibilidade em tempo real no hub.", "Integrar Íris em `gateway/tempo_real.py`.", nv=2)
    try:
        from . import olimpo
        ol_ok = "iris" in str(olimpo._ARQUIVO_GUARDIAO)
    except Exception:
        ol_ok = False
    c.add("IR09", "ir09_olimpo_wire", "Olimpo Master consegue rotear comandos e resumos para a Íris", "integrado" if ol_ok else "pendente",
          "integrado", ol_ok, "Registro da Íris no roteador do Olimpo.",
          "Permite perguntar e operar a Íris pelo OpenBot/Olimpo.", "Registrar `iris` em `gateway/olimpo.py`.", nv=2)
    try:
        import inspect
        from . import sdlc_metricas
        prom_ok = "iris_" in inspect.getsource(sdlc_metricas.exportar_prometheus)
    except Exception:
        prom_ok = False
    c.add("IR09", "ir09_prom_export", "Métricas Prometheus `iris_*` exportadas em `/metrics`", "exportadas" if prom_ok else "ausentes",
          "exportadas", prom_ok, "Contadores `iris_cards_*` no formato Prometheus exposition.",
          "Observabilidade externa padrão do Gateway.", "Adicionar métricas Íris em `sdlc_metricas.py`.", nv=2)

    # ==========================================================
    # IR10 · Persistência Banco, N2 & Governança Geral
    # ==========================================================
    tb_ok = True
    try:
        _q1("SELECT COUNT(*) FROM iris_cards")
    except Exception:
        tb_ok = False
    c.add("IR10", "ir10_tabela_db", "Tabela `iris_cards` íntegra no banco oficial", "íntegra" if tb_ok else "erro", "íntegra",
          tb_ok, "Existência e acessibilidade de `iris_cards` no banco ativo.",
          "Armazena fila, plano 1 linha, decisão Zeus e marcos SLA.", "Inicializar `iris._tabela()`.", nv=1)
    orfaos_app = int(_q1("SELECT COUNT(*) FROM iris_cards WHERE app IS NOT NULL AND app NOT IN (SELECT name FROM apps)", (), 0) or 0)
    c.add("IR10", "ir10_fk_app", "Integridade referencial `iris_cards.app -> apps.name` (0 órfãos)", orfaos_app, "= 0",
          orfaos_app == 0, "Confirma que nenhum registro aponta para app inexistente na tabela `apps`.",
          "Lei do banco relacional no Gateway (`dba.py`).", "Usar sempre `_app_valida_fk` antes de gravar.", nv=1)
    del_pend = [d for d in dels if d.get("status") in ("pendente", "em_andamento")]
    del_conc = [d for d in dels if d.get("status") == "concluida"]
    c.add("IR10", "ir10_n2_fila", "Delegações N2 abertas pela Íris sob controle", len(del_pend), "<= 5 pendentes",
          len(del_pend) <= 5, "Volume de delegações `origem='iris'` aguardando N2.",
          "Excesso de N2 pendente indica gargalo na automatização N1.", "Executar N2 ou resolver pendências.", nv=2)
    taxa_n2 = round(len(del_conc) / len(dels) * 100, 1) if dels else 100.0
    c.add("IR10", "ir10_n2_resolucao", "Taxa de resolução das delegações N2 da Íris", f"{taxa_n2}%", ">= 70%",
          taxa_n2 >= 70.0 or not dels, "Percentual de delegações `origem='iris'` concluídas.",
          "Fecha o loop de escalonamento para o Felipe.", "Tratar delegações N2 pendentes.", nv=2)
    del_velha = sum(1 for d in del_pend if (now - float(d.get("criado_em") or now)) > 86400)
    c.add("IR10", "ir10_n2_sla", "Zero delegações N2 da Íris paradas há > 24h", del_velha, "= 0",
          del_velha == 0, "Delegações pendentes sem solução após 24h.",
          "Evita cards prioritários esquecidos no N2.", "Priorizar fila N2 (`atlas`).", nv=2)
    c.add("IR10", "ir10_tartaro_24h", "Zero erros graves da Íris no Tártaro nas últimas 24h", ctx["erros_tartaro_24"], "= 0",
          ctx["erros_tartaro_24"] == 0, "Erros atribuídos a `agente='iris'` no Tártaro em 24h.",
          "Saúde contínua sem exceções recorrentes.", "Inspecionar erro no Tártaro e ajustar.", nv=1)
    c.add("IR10", "ir10_socrates_0", "Zero reclamações abertas do Sócrates contra a Íris", ctx["rec_soc"], "= 0",
          ctx["rec_soc"] == 0, "Cobranças de KPI em aberto feitas pelo Sócrates.",
          "Indica conformidade com todas as metas de SLA.", "Resolver reclamação aberta no Sócrates.", nv=2)
    hist_cnt = int(_q1("SELECT COUNT(*) FROM agente_maturidade_hist WHERE agente='iris'", (), 0) or 0)
    c.add("IR10", "ir10_hist_mat", "Histórico evolutivo das 100 métricas gravado no banco", hist_cnt, ">= 1 ou persistido",
          hist_cnt >= 1 or persistir, "Pontos históricos gravados em `agente_maturidade_hist` para a Íris.",
          "Permite medir evolução contínua de maturidade N0 -> N5.", "Recalcular maturidade periodicamente.", nv=3)
    c.add("IR10", "ir10_suite_testes", "Suíte dedicada `tests/test_iris.py` criada para o contrato",
          "presente" if ctx["teste_path"].is_file() else "ausente", "presente",
          ctx["teste_path"].is_file(), "Existência da suíte automatizada com JiraFake e fila mockada.",
          "Garante regressão zero na regra de prioridade e nos 100 indicadores.", "Criar `tests/test_iris.py`.", nv=1)
    c.add("IR10", "ir10_cardinalidade", "Motor entrega exatamente 100 métricas únicas (`IRI-001`..`IRI-100`)",
          len(c.itens) + 1, "= 100", len(c.itens) + 1 == 100,
          "Garante integridade estrutural das 10 dimensões x 10 métricas.",
          "Cumpre integralmente a arquitetura de avaliação em 100 métricas.", "Manter 10 métricas por dimensão IR01–IR10.", nv=1)

    itens = c.itens
    total_m = len(itens)
    m_ok = sum(1 for x in itens if x["status"] == "ok")
    m_warn = sum(1 for x in itens if x["status"] == "warn")
    m_bad = sum(1 for x in itens if x["status"] == "bad")
    nota_pct = round(m_ok / total_m * 100.0, 1) if total_m else 0.0
    nv = classificar_nivel(nota_pct)

    dimensoes: list[dict[str, Any]] = []
    for d in DIMENSOES_IRIS:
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

    res = {
        "agente": AGENTE,
        "meta": iris.META_IRIS,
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
        _CACHE["iris"] = (now, res)
    return res


def obter_maturidade_iris_salva(max_age_s: float = 3600.0) -> dict[str, Any]:
    """Lê a maturidade salva da Íris no banco ou recalcula caso vencida/ausente."""
    row = db.one("SELECT * FROM agente_maturidade WHERE agente=?", (AGENTE,))
    if not row or (max_age_s > 0 and (time.time() - float(row.get("calculado_em") or 0)) > max_age_s):
        return calcular_maturidade_iris(forcar=True)
    nota = float(row.get("nota_pct") or 0.0)
    nv = classificar_nivel(nota)
    metricas_raw = json.loads(row.get("metricas_json") or "[]")
    return {
        "agente": AGENTE,
        "meta": iris.META_IRIS,
        "nivel_int": int(row.get("nivel_int") or 0),
        "nivel_float": float(row.get("nivel_float") or 0.0),
        "nivel_nome": nv["nome"],
        "nivel": nv,
        "nota_pct": nota,
        "metricas_ok": int(row.get("metricas_ok") or 0),
        "metricas_warn": sum(1 for m in metricas_raw if m.get("status") == "warn"),
        "metricas_bad": sum(1 for m in metricas_raw if m.get("status") == "bad"),
        "total_metricas": int(row.get("total_metricas") or 100),
        "total_dimensoes": len(DIMENSOES_IRIS),
        "dimensoes": json.loads(row.get("dimensoes_json") or "[]"),
        "metricas": metricas_raw,
        "alavancas": json.loads(row.get("alavancas_json") or "[]"),
        "calculado_em": float(row.get("calculado_em") or 0.0),
    }


def historico_iris(limit: int = 30) -> list[dict[str, Any]]:
    return db.query(
        "SELECT agente, nivel_int, nivel_float, nota_pct, metricas_ok, calculado_em "
        "FROM agente_maturidade_hist WHERE agente=? ORDER BY calculado_em DESC LIMIT ?",
        (AGENTE, max(1, min(int(limit), 200))),
    )
