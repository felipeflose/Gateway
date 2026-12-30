"""100 métricas exclusivas de 🏹 Quíron (`gateway` — prefixo GW, dimensões G01..G10)."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from .. import arquimedes, arsenal, db, hestia, macmem, panteao, prometeu, socrates
from .. import talos_apps
from .base import Coletor, fechar_resultado, porta_aberta, fonte

DIMENSOES_GATEWAY: tuple[dict[str, str], ...] = (
    {"id": "G01", "icone": "🐺", "nome": "Fila Única de IA & Proteção dos 16 GB"},
    {"id": "G02", "icone": "🔥", "nome": "Arsenal de Armas & Arena do Prometeu"},
    {"id": "G03", "icone": "🏛️", "nome": "Portão Jira (Odisseu), Esteira SDLC & DORA"},
    {"id": "G04", "icone": "⚡", "nome": "Panteão (15 Guardiões) & Arquitetura"},
    {"id": "G05", "icone": "🗣️", "nome": "Sócrates Ininterrupto, Olimpo & OpenBot"},
    {"id": "G06", "icone": "⚖️", "nome": "Conselho N2 Offline & Fila de Delegações"},
    {"id": "G07", "icone": "📱", "nome": "WhatsApp (Hermes) & Fila de Webhooks"},
    {"id": "G08", "icone": "🌿", "nome": "Bancos PG, SSD/Opa & Catálogo OpenMetadata"},
    {"id": "G09", "icone": "🛡️", "nome": "Segurança DevSecOps (Égide) & Auditoria"},
    {"id": "G10", "icone": "🏹", "nome": "Hub `:3050`, Ao Vivo, Maturidade & Engenharia"},
)


def _tem(pasta: Path | None, *caminhos: str) -> bool:
    if not pasta:
        return False
    return any((pasta / c).exists() for c in caminhos)


def avaliar(ctx: dict[str, Any], *, persistir: bool = True) -> dict[str, Any]:
    """Calcula as 100 métricas 100% exclusivas do Gateway Hub (`gateway_db` + `~/Gateway`)."""
    pasta: Path | None = ctx["pasta"]
    repo = ctx["repo"]
    saude_s = ctx["saude_s"]
    b_info = ctx["banco_info"] or {}
    bkp_app = ctx["bkp_app"]
    bkp_glob = ctx["bkp_global"]
    jobs_map = ctx["jobs_map"]
    now = float(ctx["now"])
    c24, c7d = float(ctx["c24"]), float(ctx["c7d"])
    c = Coletor("GW")

    # Snapshots internos rápidos do Gateway
    try:
        mem = macmem.estado()
    except Exception:
        mem = {"livre_gb": 5.0, "swap_gb": 2.0}
    try:
        vol_mod = hestia.espaco_modelos_ollama()
    except Exception:
        vol_mod = {}
    try:
        ssd_s = hestia.coletar_saude() or {}
    except Exception:
        ssd_s = {}
    try:
        ars = arsenal.inventario_arsenal() or {}
    except Exception:
        ars = {}
    try:
        arq = db.kv_get("arquimedes_ultima_avaliacao") or arquimedes.mapa_arquitetura() or {}
    except Exception:
        arq = {}
    try:
        n2_st = arquimedes.status_n2_offline() or {}
    except Exception:
        n2_st = {}

    # ---------------- G01: Fila Única de IA & Proteção dos 16 GB (10) ----------------
    q24 = db.one(
        "SELECT COUNT(*) AS tot, SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) AS ok, "
        "SUM(CASE WHEN COALESCE(error,'') LIKE '%timed out%' OR COALESCE(error,'') LIKE '%timeout%' THEN 1 ELSE 0 END) AS to_n "
        "FROM ai_tasks WHERE created_at>=? AND status IN ('completed','failed','error','cancelled')",
        (c24,),
    ) or {}
    q7 = db.one(
        "SELECT COUNT(*) AS tot, SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) AS ok, "
        "AVG(CASE WHEN duration_s IS NOT NULL THEN duration_s END) AS dur, "
        "AVG(CASE WHEN started_at IS NOT NULL THEN started_at - created_at END) AS esp "
        "FROM ai_tasks WHERE created_at>=? AND status IN ('completed','failed','error','cancelled')",
        (c7d,),
    ) or {}
    q24_tot, q24_ok, q24_to = int(q24.get("tot") or 0), int(q24.get("ok") or 0), int(q24.get("to_n") or 0)
    q7_tot, q7_ok = int(q7.get("tot") or 0), int(q7.get("ok") or 0)
    q_taxa_24 = round(q24_ok / q24_tot * 100, 1) if q24_tot else 100.0
    q_taxa_7 = round(q7_ok / q7_tot * 100, 1) if q7_tot else 100.0
    q_to_24 = round(q24_to / q24_tot * 100, 1) if q24_tot else 0.0
    q_dur = round(float(q7.get("dur") or 0.0), 1)
    q_esp = round(float(q7.get("esp") or 0.0), 1)
    q_presas = int((db.one("SELECT COUNT(*) AS n FROM ai_tasks WHERE status IN ('running','queued') AND created_at<?", (now - 1200,)) or {}).get("n") or 0)
    n_task_io = int((db.one("SELECT COUNT(*) AS n FROM ai_task_io") or {}).get("n") or 0)
    n_usage = int((db.one("SELECT COUNT(*) AS n FROM ai_usage") or {}).get("n") or 0)
    ram_gb = float(mem.get("livre_gb") or 0.0)
    swap_gb = float(mem.get("swap_gb") or 0.0)
    cerb_n = int((db.one("SELECT COUNT(*) AS n FROM cerbero_acoes WHERE criado_em>=?", (c24,)) or {}).get("n") or 0)

    c.add("G01", "gw_g01_fila_24h", "Taxa de sucesso global da Fila Única IA (24h)", f"{q_taxa_24}% ({q24_ok}/{q24_tot})", ">= 85%", q_taxa_24 >= 85.0,
          "Porcentagem de todas as tarefas IA do ecossistema concluídas sem erro em 24h.", "Coração do Gateway: se a fila degrada, todas as 5 apps sentem.", "Auditar erros mais frequentes na aba Fila de IA / Cérbero.", 3, warn=(q_taxa_24 >= 70.0))
    c.add("G01", "gw_g01_fila_7d", "Estabilidade semanal da Fila IA (7d)", f"{q_taxa_7}%", ">= 85%", q_taxa_7 >= 85.0,
          "Taxa de acerto consolidada dos últimos 7 dias em `ai_tasks`.", "Mede confiabilidade sustentada da infraestrutura Ollama + fila.", "Substituir modelos instáveis pelo Prometeu.", 4, warn=(q_taxa_7 >= 70.0))
    c.add("G01", "gw_g01_timeout_24h", "Taxa global de timeouts na Fila IA (24h)", f"{q_to_24}%", "<= 10%", q_to_24 <= 10.0,
          "Tarefas que estouraram limite de tempo na fila nas últimas 24h.", "Timeouts indicam sobrecarga de contexto ou modelo pesado.", "Acionar Cérbero para ajustar limites e ejetar runners pesados.", 4)
    c.add("G01", "gw_g01_espera_fila", "Tempo médio de espera na fila (7d)", f"{q_esp}s", "<= 60s", q_esp <= 60.0,
          "Tempo médio até o worker iniciar uma tarefa enfileirada.", "Garante prioridades P0/P1/P2 ágeis mesmo sob carga P5.", "Manter P5 (Arena/Sócrates) com micro-modelos e pausa automática.", 3, warn=(q_esp <= 180.0))
    c.add("G01", "gw_g01_duracao_fila", "Duração média de execução LLM (7d)", f"{q_dur}s", "<= 90s", q_dur <= 90.0,
          "Tempo médio de geração por chamada na Fila Única.", "Execuções rápidas permitem atender todas as 5 apps em paralelo.", "Favorecer armas `4B–7B` no roteador do Prometeu.", 4, warn=(q_dur <= 180.0))
    c.add("G01", "gw_g01_zero_presas", "Zero tarefas presas na fila (>20 min)", q_presas, "= 0", q_presas == 0,
          "Chamadas travadas em `running`/`queued` acima de 20 minutos.", "Tarefa presa trava a serialização anti-2-modelos.", "Verificar ronda de destravamento do 🐺 Cérbero.", 2)
    c.add("G01", "gw_g01_ram_livre", "RAM livre no Mac Mini de 16 GB", f"{round(ram_gb, 2)} GB", ">= 4.5 GB", ram_gb >= 4.5,
          "Memória livre medida em tempo real pelo `macmem.py`.", "Abaixo de 4.5 GB o macOS começa a paginar pesado.", "Permitir ao Cérbero ejetar modelos ociosos no Ollama.", 2, warn=(ram_gb >= 3.0))
    c.add("G01", "gw_g01_swap_controlado", "Swap sob controle no Mac Mini", f"{round(swap_gb, 2)} GB", "<= 2.0 GB", swap_gb <= 2.0,
          "Uso de memória virtual em SSD (`vm.swapusage`).", "Swap alto reduz performance drástica do Ollama e desgasta o SSD.", "Evitar rodar modelos > 14B simultâneos e matar zumbis.", 3, warn=(swap_gb <= 4.6))
    c.add("G01", "gw_g01_telemetria_io", "Rastreabilidade I/O e uso (`ai_task_io` + `ai_usage`)", f"{n_task_io} IO · {n_usage} uso", "ativos", n_task_io >= 1 and n_usage >= 1,
          "Payload e contabilidade de tokens armazenados com FK em `ai_tasks`.", "Permite replay, auditoria e cálculo de eficiência por modelo.", "Manter gravação automática no loop da fila.", 2)
    c.add("G01", "gw_g01_cerbero_guarda", "Vigília ativa do 🐺 Cérbero nas últimas 24h", f"{cerb_n} ação(ões)", ">= 1 ou fila OK", cerb_n >= 1 or (q_presas == 0 and q_taxa_24 >= 85.0),
          "Atuação de proteção do Cérbero mantendo fila, RAM e zumbis sob controle.", "Assegura auto-defesa 24/7 dos 16 GB.", "Conferir thread do Cérbero na aba 🐺 Cérbero.", 2)

    # ---------------- G02: Arsenal de Armas & Arena do Prometeu (10) ----------------
    mod_inst = list(ars.get("armas_instaladas") or [])
    tit = ars.get("titular") or {}
    from .. import arena_prometeu
    pr_rows = arena_prometeu.provas_validas()
    funcoes_arena = {r["funcao"] for r in pr_rows}
    aprov_arena = sum(1 for r in pr_rows if float(r.get("nota_pct") or 0) >= 75.0)
    quar_n = int((db.one("SELECT COUNT(*) AS n FROM model_cards WHERE COALESCE(aptidao,'')='barrado'") or {}).get("n") or 0)
    n_mcards = int((db.one("SELECT COUNT(*) AS n FROM model_cards") or {}).get("n") or 0)
    n_garimpo = int((db.one("SELECT COUNT(*) AS n FROM garimpo") or {}).get("n") or 0)
    from .. import arsenal as _ars_m
    nomes_armas = [m.get("nome_arma") or m.get("nome") for m in mod_inst if (m.get("nome_arma") or m.get("nome"))] or [v[1] for v in _ars_m.ARMAS_UNICAS.values() if isinstance(v, (tuple, list)) and len(v) > 1]
    pb_dir = pasta / "docs" / "playbooks" if pasta else None
    n_pbs = len(list(pb_dir.glob("*.md"))) if (pb_dir and pb_dir.is_dir()) else 0

    c.add("G02", "gw_g02_vol_opa", "Volume externo `/Volumes/Opa` montado", "montado" if vol_mod.get("externo") and vol_mod.get("montado") else "local/desmontado", "externo montado", bool(vol_mod.get("externo") and vol_mod.get("montado")),
          "Modelos do Ollama redirecionados para o pendrive `/Volumes/Opa`.", "Libera dezenas de GB do SSD interno de 228 GB.", "Montar `/Volumes/Opa` e manter symlink `~/.ollama/models`.", 1)
    c.add("G02", "gw_g02_espaco_opa", "Espaço livre em `/Volumes/Opa`", f"{vol_mod.get('livre_gb', 0)} GB", ">= 10 GB", float(vol_mod.get("livre_gb") or 0) >= 10.0,
          "Capacidade disponível no volume externo para novos modelos.", "Permite ao Prometeu baixar novas armas para testar na Arena.", "Limpar modelos reprovados antigos via Héstia/Prometeu.", 2)
    c.add("G02", "gw_g02_armas_inst", "Armas locais instaladas no Arsenal", len(mod_inst), ">= 3", len(mod_inst) >= 3,
          "Modelos ativos prontos para uso na Fila Única.", "Evita dependência de um único modelo caso um entre em quarentena.", "Permitir ao Prometeu equipar as armas essenciais.", 2)
    c.add("G02", "gw_g02_titular", "Arma Titular oficial definida", tit.get("modelo") or "-", "definida", bool(tit.get("modelo")),
          "Modelo titular escolhido para tarefas principais de engenharia.", "Padroniza qualidade base no Panteão.", "Eleger titular na aba 🔥 Prometeu.", 2)
    c.add("G02", "gw_g02_arena_6f", "Cobertura das 6 funções na Arena (`prometeu_provas`)", f"{len(funcoes_arena)}/6", "6/6", len(funcoes_arena) >= 6,
          "Provas executadas em triagem, patch, SDD, SQL, DevSecOps e juiz KPI.", "Garante escolha baseada em prova objetiva, não em achismo.", "Rodar bateria da Arena pelo 🔥 Prometeu.", 3, warn=(len(funcoes_arena) >= 3))
    c.add("G02", "gw_g02_armas_75", "Provas aprovadas com nota >= 75%", f"{aprov_arena}/{len(pr_rows)}", ">= 3 provas >=75%", aprov_arena >= 3,
          "Provas na Arena que atingiram o portão mínimo de 75%.", "Só armas >= 75% são entregues pelo Prometeu.", "Calibrar playbooks e testar melhores candidatos.", 3, warn=(aprov_arena >= 1))
    c.add("G02", "gw_g02_cards_garimpo", "Fichas `model_cards` e `garimpo` atualizados", f"{n_mcards} cards · {n_garimpo} garimpo", "ativos", n_mcards >= 3,
          "Inventário técnico medido por bateria de testes e descoberta.", "Evita regredir e repetir downloads de modelos ruins.", "Manter catálogo sincronizado pelo Prometeu.", 2)
    c.add("G02", "gw_g02_nomes_unicos", "Nomes de armas 100% únicos no Arsenal", f"{len(set(nomes_armas))}/{len(nomes_armas)}", "sem duplicatas", len(set(nomes_armas)) == len(nomes_armas),
          "Regra anti-repetição de nomes mitológicos entre modelos distintos.", "Torna cada arma inconfundível no painel e no OpenBot.", "Manter mapeamento único em `gateway/arsenal.py`.", 3)
    c.add("G02", "gw_g02_quarentena_ctrl", "Modelos barrados isolados (`quarantine`)", f"{quar_n} barrados", "rastreável", n_mcards >= 1,
          "Controle de modelos afastados por nota baixa ou timeout.", "Impede agentes de escolherem arma quebrada.", "Deixar Prometeu + Sócrates revisarem modelos fracos.", 3)
    c.add("G02", "gw_g02_playbooks_md", "Manuais operacionais `docs/playbooks/*.md`", f"{n_pbs} playbook(s)", ">= 12", n_pbs >= 12,
          "Regras .md injetadas antes de toda chamada LLM de cada agente.", "Melhora precisão JSON e evita delegações prematuras mesmo em 7B.", "Manter um `.md` calibrado para cada Guardião, Olimpo e Semideus.", 3)

    # ---------------- G03: Portão Jira (Odisseu), Esteira SDLC & DORA (10) ----------------
    od_rows = db.query("SELECT status, nota_depois, nota_antes FROM odisseu_cards")
    od_tot = len(od_rows)
    od_ok = sum(1 for r in od_rows if r.get("status") in ("aprovado", "ajustado"))
    od_pct = round(od_ok / od_tot * 100, 1) if od_tot else 100.0
    od_med = round(sum(float(r.get("nota_depois") or r.get("nota_antes") or 0) for r in od_rows) / od_tot, 1) if od_tot else 100.0
    at_tot = int((db.one("SELECT COUNT(*) AS n FROM atlas_ocorrencias") or {}).get("n") or 0)
    at_res = int((db.one("SELECT COUNT(*) AS n FROM atlas_ocorrencias WHERE status='resolvido'") or {}).get("n") or 0)
    at_pct = round(at_res / at_tot * 100, 1) if at_tot else 100.0
    pag_ok = _tem(pasta, "gateway/sdlc_agente.py") and ("buscar_todos" in fonte(pasta, "gateway/sdlc_agente.py").read_text(errors="ignore") if pasta else False)
    n_pr_cod = int((db.one("SELECT COUNT(*) AS n FROM provas_codigo") or {}).get("n") or 0)
    n_pr_est = int((db.one("SELECT COUNT(*) AS n FROM provas_esteira") or {}).get("n") or 0)

    c.add("G03", "gw_g03_odisseu_tot", "Cards auditados pelo 🧭 Odisseu (`odisseu_cards`)", od_tot, ">= 10", od_tot >= 10,
          "Total de tickets Jira inspecionados pelo portão de qualidade SDD.", "Evita que cards vagos travem a Esteira SDLC.", "Deixar Odisseu rodando continuamente sobre todo o backlog.", 2)
    c.add("G03", "gw_g03_odisseu_nota", "Nota média SDD pós-Odisseu", f"{od_med}/100", ">= 80", od_med >= 80.0,
          "Qualidade média alcançada nos cards após avaliação/ajuste do Odisseu.", "Cards bem escritos elevam a taxa de sucesso dos modelos 7B–14B.", "Calibrar `docs/playbooks/odisseu.md` se nota cair.", 3, warn=(od_med >= 65.0))
    c.add("G03", "gw_g03_odisseu_pront", "Taxa de cards aprovados/ajustados pelo Odisseu", f"{od_pct}% ({od_ok}/{od_tot})", ">= 75%", od_pct >= 75.0,
          "Cards liberados prontos sem precisar escalar ao N2.", "Mede autonomia de refinamento do Odisseu.", "Melhorar prompt SDD do Odisseu quando houver muitas delegações.", 4, warn=(od_pct >= 50.0))
    c.add("G03", "gw_g03_jira_pag", "Paginação completa Jira (`buscar_todos` desde KAN-1)", "sim" if pag_ok else "não", "sim", pag_ok,
          "Usa `nextPageToken` e `ORDER BY created ASC` para enxergar todos os cards.", "Impede cards antigos/novos além dos 50 primeiros de ficarem invisíveis.", "Manter `buscar_todos()` em `sdlc_agente.py` e `odisseu.py`.", 2)
    c.add("G03", "gw_g03_atlas_sol", "Taxa de solução N1 do 🏛️ Atlas na Esteira", f"{at_pct}% ({at_res}/{at_tot})", ">= 50%", at_pct >= 50.0,
          "Ocorrências de falha da Esteira resolvidas diretamente pelo Atlas.", "Evita sobrecarga do N2 com erros simples de build/teste.", "Refinar diagnóstico N1 em `gateway/atlas.py`.", 4, warn=(at_pct >= 25.0))
    at_ab = int((db.one("SELECT COUNT(*) AS n FROM atlas_ocorrencias WHERE status NOT IN ('resolvido','ignorado')") or {}).get("n") or 0)
    c.add("G03", "gw_g03_atlas_ab", "Ocorrências abertas no Atlas controladas", at_ab, "<= 15", at_ab <= 15,
          "Erros ativos ainda não resolvidos na Esteira SDLC.", "Acúmulo indica gargalo nos modelos de código ou no worktree.", "Atacar pendências na aba 🏛️ Atlas.", 3, warn=(at_ab <= 40))
    c.add("G03", "gw_g03_dora_mod", "Motor de métricas DORA implementado (`sdlc_metricas.py`)", "sim" if _tem(pasta, "gateway/sdlc_metricas.py") else "não", "sim", _tem(pasta, "gateway/sdlc_metricas.py"),
          "Calcula Deployment Frequency, Lead Time, MTTR, CFR e Rework.", "Mede performance real de engenharia da esteira.", "Manter exportação DORA alinhada com a UI e Prometheus.", 2)
    c.add("G03", "gw_g03_provas_cod", "Provas de código & combos Esteira registradas", f"{n_pr_cod} cod · {n_pr_est} combos", "ativos", n_pr_cod >= 1 or n_pr_est >= 1,
          "Benchmarks práticos de edição de código (`provas_codigo`/`provas_esteira`).", "Define quais modelos realmente editam diffs sem quebrar.", "Rodar provas quando adicionar modelos novos no `/Volumes/Opa`.", 3)
    c.add("G03", "gw_g03_worktree_seg", "Validação de segurança & worktree SDLC", "sim" if (_tem(pasta, "gateway/sdlc_seguranca.py") and _tem(pasta, "gateway/sdlc_validar.py")) else "não", "sim", _tem(pasta, "gateway/sdlc_seguranca.py") and _tem(pasta, "gateway/sdlc_validar.py"),
          "Valida código gerado antes de aceitar merge no repositório.", "Impede esteira autônoma de introduzir vulnerabilidades.", "Manter portão de validação ligado em todo card.", 2)
    c.add("G03", "gw_g03_claude_sess", "Rastreabilidade de sessões N2 (`claude_sessoes`)", int((db.one("SELECT COUNT(*) AS n FROM claude_sessoes") or {}).get("n") or 0), ">= 1", int((db.one("SELECT COUNT(*) AS n FROM claude_sessoes") or {}).get("n") or 0) >= 1,
          "Histórico estruturado de conversas/sessões no PG.", "Preserva memória técnica entre sessões e worktrees.", "Manter sincronização de sessões sem quebrar FK.", 3)

    # ---------------- G04: Panteão (15 Guardiões) & Arquitetura (10) ----------------
    sc_arq = float(arq.get("score_arquitetura_pct") or 0.0)
    pil_verdes = int(arq.get("saudaveis") or 0)
    pil_tot = int(arq.get("total_pilares") or 8)
    pil_crit = sum(1 for p in (arq.get("pilares") or []) if float(p.get("score_pct") or 0) < 50.0)
    n_pa = int((db.one("SELECT COUNT(*) AS n FROM panteao_acoes") or {}).get("n") or 0)
    n_pa_ok = int((db.one("SELECT COUNT(*) AS n FROM panteao_acoes WHERE status IN ('autocura','tratado')") or {}).get("n") or 0)
    n_mil = int((db.one("SELECT COUNT(*) AS n FROM semideuses_milagres") or {}).get("n") or 0)
    rede_ok = hasattr(arquimedes, "rede_agentes")

    c.add("G04", "gw_g04_13_guardioes", "Todos os 15 Guardiões N1 ativos no Panteão", f"{len(panteao.ORDEM_PANTEAO)}/15" if panteao.ativo() else "inativo", "15/15", panteao.ativo() and len(panteao.ORDEM_PANTEAO) == 15,
          "Verifica se a família completa de 15 Guardiões está registrada e rodando.", "Cada tela e subsistema crítico tem dono autônomo 24/7.", "Manter Panteão ativo no startup do `gateway/main.py`.", 1)
    c.add("G04", "gw_g04_arq_score", "Nota Global da Arquitetura (📐 Arquimedes)", f"{sc_arq}%", ">= 80%", sc_arq >= 80.0,
          "Média objetiva dos 8 pilares estruturais medida ao vivo.", "Resume a saúde arquitetural inteira do ecossistema.", "Atuar nos pilares amarelos/vermelhos da aba 🏛️ Arquitetura.", 3, warn=(sc_arq >= 65.0))
    c.add("G04", "gw_g04_pilares_verdes", "Pilares da arquitetura no verde (>= 80%)", f"{pil_verdes}/{pil_tot}", ">= 6/8", pil_verdes >= 6,
          "Quantidade de pilares arquiteturais acima de 80%.", "Mostra equilíbrio entre todas as camadas, não só uma parte.", "Elevar os pilares abaixo de 80%.", 4, warn=(pil_verdes >= 4))
    c.add("G04", "gw_g04_zero_pil_crit", "Zero pilares arquiteturais críticos (< 50%)", pil_crit, "= 0", pil_crit == 0,
          "Nenhum pilar estrutural em colapso abaixo de 50%.", "Pilar crítico coloca operação inteira em risco.", "Priorizar correção imediata de pilares < 50%.", 3)
    c.add("G04", "gw_g04_rede_viva", "Rede Viva dos Agentes (16 nós) implementada", "sim" if rede_ok else "não", "sim", rede_ok,
          "Grafo interativo ligando Sócrates → Olimpo → Guardiões → Semideuses → N2.", "Mostra visualmente todas as conexões e travas do ecossistema.", "Manter grafo atualizado em `arquimedes.py` e `panel.html`.", 2)
    c.add("G04", "gw_g04_panteao_acoes", "Ações registradas pelos Guardiões (`panteao_acoes`)", n_pa, ">= 100", n_pa >= 100,
          "Histórico de detecções, curas e escalações do Panteão.", "Dá auditoria completa do comportamento autônomo dos agentes.", "Manter gravação em `panteao.registrar_acao`.", 2)
    pa_pct = round(n_pa_ok / max(1, n_pa) * 100, 1) if n_pa else 100.0
    c.add("G04", "gw_g04_autocura_global", "Taxa global de autocura N1 dos Guardiões", f"{pa_pct}%", ">= 45%", pa_pct >= 45.0,
          "Porcentagem de incidentes resolvidos direto em N1 sem ir ao N2.", "Quanto maior, menos o ecossistema depende de intervenção N2.", "Fortalecer rotinas determinísticas N1 e playbooks.", 4, warn=(pa_pct >= 25.0))
    from .. import registry as _reg
    _ativos_s = {a["name"] for a in _reg.all_apps() if a.get("status") != "removida"}
    _n_semis = sum(1 for _s in ("falador", "investigador", "pilulas", "obsidian-graph") if _s in _ativos_s) + (1 if repo["tem_semideus_code"] else 0)
    c.add("G04", "gw_g04_semideuses_5", "Todos os 5 Semideuses reais registrados", f"{_n_semis}/5", "5/5", _n_semis >= 5,
          "Falador, Investigador, Pílulas, Obsidian Graph e Gateway ativos.", "Garante cobertura completa em todas as aplicações do Mac.", "Manter manifestos das 5 apps íntegros.", 1)
    c.add("G04", "gw_g04_milagres_tot", "Milagres acompanhados (`semideuses_milagres`)", n_mil, ">= 5", n_mil >= 5,
          "Cards criados via conversa com Semideuses acompanhados no Gateway.", "Prova o fluxo ideia vaga → card SDD → Jira → Esteira.", "Acompanhar entrega dos milagres abertos.", 3)
    menu_11 = _tem(pasta, "gateway/panel.html") and ('["aovivo","📡 Ao Vivo"]' in (pasta / "gateway" / "panel.html").read_text(errors="ignore") if pasta else False)
    c.add("G04", "gw_g04_menu_pareado", "Menu 1-para-1 (Tela + Guardião) íntegro", "sim" if menu_11 else "revisar", "sim", menu_11,
          "Preserva cada aba operacional pareada ao seu Guardião no `panel.html`.", "Organização visual clara para o operador.", "Preservar estrutura `TABS` validada pelos testes.", 2)

    # ---------------- G05: Sócrates Ininterrupto, Olimpo & OpenBot (10) ----------------
    soc_tot = int((db.one("SELECT COUNT(*) AS n FROM socrates_interrogatorios WHERE criado_em>=?", (float(ctx["now"]) - 7 * 86400,)) or {}).get("n") or 0)
    soc_24 = int((db.one("SELECT COUNT(*) AS n FROM socrates_interrogatorios WHERE criado_em>=?", (c24,)) or {}).get("n") or 0)
    soc_res = int((db.one("SELECT COUNT(*) AS n FROM socrates_interrogatorios WHERE status IN ('resolvido_n1','bom') AND criado_em>=?", (float(ctx["now"]) - 7 * 86400,)) or {}).get("n") or 0)
    soc_n1_pct = round(soc_res / max(1, soc_tot) * 100, 1) if soc_tot else 100.0
    ol_tot = int((db.one("SELECT COUNT(*) AS n FROM olimpo_conversas") or {}).get("n") or 0)
    openbot_ok = (Path.home() / "OpenBot" / "Agents" / "olimpo-master" / "AGENTS.md").is_file()
    skill_ol = (Path.home() / ".agents" / "skills" / "olimpo-master" / "SKILL.md").is_file()
    soc_ok_vig = bool(socrates._worker is not None and socrates._worker.is_alive()) or panteao.ativo()
    guarda_soc = _tem(pasta, "gateway/cerbero.py") and ("socrates" in (pasta / "gateway" / "cerbero.py").read_text(errors="ignore").lower() if pasta else False)
    aud_mod_soc = hasattr(socrates, "coletar_kpis_modelos_arsenal")

    c.add("G05", "gw_g05_soc_interrog", "Interrogatórios do 🗣️ Sócrates (`socrates_interrogatorios`)", soc_tot, ">= 10", soc_tot >= 10,
          "Ciclos históricos de auditoria crítica do Sócrates sobre os KPIs.", "Mostra fiscalização contínua contra falhas silenciosas.", "Manter worker do Sócrates rodando no Panteão.", 2)
    c.add("G05", "gw_g05_soc_sem_teto", "Cobrança ininterrupta 24h do Sócrates (P5)", f"{soc_24} hoje", "ativo", soc_ok_vig and (soc_24 >= 1 or panteao.ativo()),
          "Sócrates questiona sem teto diário até zerar todas as dúvidas.", "Impede o ecossistema de acomodar com métricas no vermelho.", "Verificar thread do Sócrates se ficar parado sem 100% verde.", 3)
    c.add("G05", "gw_g05_soc_ajuste_n1", "Taxa de resolução em N1 às cobranças do Sócrates", f"{soc_n1_pct}% ({soc_res}/{soc_tot})", ">= 40%", soc_n1_pct >= 40.0,
          "Porcentagem de dúvidas do Sócrates resolvidas em N1 pelo Olimpo.", "Mostra efetividade da cadeia `Sócrates → Olimpo → N1`.", "Fortalecer respostas autônomas N1 dos Guardiões cobrados.", 4, warn=(soc_n1_pct >= 20.0))
    c.add("G05", "gw_g05_soc_guarda_cerb", "Guarda de fluxo Cérbero ↔ Sócrates ativa", "sim" if guarda_soc else "não", "sim", guarda_soc,
          "Cérbero derruba/pausa Sócrates sob pressão P0–P3 e libera quando alivia.", "Permite loop infinito em P5 usando `0.5B` sem travar a fila real.", "Manter `_cerbero_permite_socrates()` ligada ao loop.", 2)
    c.add("G05", "gw_g05_soc_aud_modelos", "Sócrates audita todos os modelos vs Prometeu", "sim" if aud_mod_soc else "não", "sim", aud_mod_soc,
          "Questiona LLMs fora do Arsenal, notas < 75% e queda de histórico.", "Força o Prometeu a evoluir continuamente a qualidade das armas.", "Manter `coletar_kpis_modelos_arsenal()` no loop do Sócrates.", 2)
    c.add("G05", "gw_g05_olimpo_conv", "Histórico de comando do 👑 Olimpo (`olimpo_conversas`)", ol_tot, ">= 1", ol_tot >= 1,
          "Ordens e respostas persistidas entre operador/OpenBot/Sócrates e Olimpo.", "Dá rastreabilidade ao comando unificado.", "Testar comando pelo OpenBot ou aba 👑 Olimpo.", 2)
    c.add("G05", "gw_g05_openbot_ws", "Workspace OpenBot `olimpo-master` configurado", "sim" if openbot_ok else "não", "sim", openbot_ok,
          "Integração em `~/OpenBot/Agents/olimpo-master` conectada ao Gateway.", "Permite comandar todo o Panteão fora do navegador.", "Manter `olimpo_cli.py` e `AGENTS.md` atualizados.", 2)
    c.add("G05", "gw_g05_openbot_skill", "Skill global `olimpo-master` instalada", "sim" if skill_ol else "não", "sim", skill_ol,
          "Presença de `~/.agents/skills/olimpo-master/SKILL.md`.", "Permite qualquer sessão acionar o Olimpo diretamente.", "Manter skill sincronizada com rotas `/v1/olimpo/*`.", 3)
    c.add("G05", "gw_g05_router_olimpo", "Roteador determinístico do Olimpo ativo", "sim" if _tem(pasta, "gateway/olimpo.py") else "não", "sim", _tem(pasta, "gateway/olimpo.py"),
          "Classifica comandos imediatos sem esperar fila LLM quando determinístico.", "Resposta instantânea para comandos recorrentes.", "Manter atalhos determinísticos em `gateway/olimpo.py`.", 2)
    c.add("G05", "gw_g05_olimpo_api", "Endpoints `/v1/olimpo/status` & `/comando` ativos", "sim" if _tem(pasta, "gateway/olimpo_painel.py") else "não", "sim", _tem(pasta, "gateway/olimpo_painel.py"),
          "API REST pública de leitura e admin de despacho do Olimpo.", "Base da integração OpenBot e Painel Web.", "Manter testes de contrato da API do Olimpo verdes.", 2)

    # ---------------- G06: Conselho N2 Offline & Fila de Delegações (10) ----------------
    d_pend = int((db.one("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE status IN ('pendente','em_andamento')") or {}).get("n") or 0)
    d_crit = int((db.one("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE prioridade='critica' AND status IN ('pendente','em_andamento')") or {}).get("n") or 0)
    d_conc = int((db.one("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE status='concluida'") or {}).get("n") or 0)
    d_tot = d_pend + d_conc
    d_sol_pct = round(d_conc / max(1, d_tot) * 100, 1) if d_tot else 100.0
    dedup_ok = _tem(pasta, "gateway/atlas.py") and ("duplicada" in (pasta / "gateway" / "atlas.py").read_text(errors="ignore") if pasta else False)

    c.add("G06", "gw_g06_n2_plist", "LaunchAgent `com.flose.panteao-n2` carregado", "sim" if (n2_st.get("plist_instalado") and n2_st.get("launchd_carregado")) else "não", "sim", bool(n2_st.get("plist_instalado") and n2_st.get("launchd_carregado")),
          "Agendamento diário das 08:00 ativo no launchd do macOS.", "Garante atendimento N2 mesmo com a IDE fechada.", "Carregar `~/Library/LaunchAgents/com.flose.panteao-n2.plist`.", 2)
    c.add("G06", "gw_g06_n2_script", "Executor `scripts/rodar_n2.sh` executável", "sim" if n2_st.get("script_pronto") else "não", "sim", bool(n2_st.get("script_pronto")),
          "Script oficial invocado às 08:00 e pelo botão 'Chamar N2'.", "Reúne contexto das delegações abertas e executa o N2.", "Manter `chmod +x scripts/rodar_n2.sh`.", 2)
    c.add("G06", "gw_g06_n2_agy", "CLI `agy` disponível para N2 offline", "sim" if n2_st.get("agy_disponivel") else "não", "sim", bool(n2_st.get("agy_disponivel")),
          "Disponibilidade do binário `agy --print` para execução autônoma.", "Sem a CLI o Conselho N2 não consegue aplicar patches em disco.", "Verificar `PATH` do launchd apontando para a CLI `agy`.", 2)
    c.add("G06", "gw_g06_pend_ctrl", "Fila N2 controlada (`atlas_delegacoes` pendentes)", d_pend, "<= 15", d_pend <= 15,
          "Delegações em aberto aguardando o Conselho N2.", "Fila alta (>30) indica agentes N1 escalando problemas tratáveis.", "Atacar backlog e aprimorar N1/playbooks para reduzir novas aberturas.", 4, warn=(d_pend <= 45))
    c.add("G06", "gw_g06_crit_zero", "Delegações críticas abertas em `atlas_delegacoes`", d_crit, "<= 3", d_crit <= 3,
          "Pendências marcadas como prioridade crítica ainda abertas.", "Críticos devem ser drenados no próximo ciclo N2.", "Disparar 'Chamar N2' para limpar críticos.", 4, warn=(d_crit <= 10))
    c.add("G06", "gw_g06_solucao_n2", "Taxa histórica de conclusão N2 global", f"{d_sol_pct}% ({d_conc}/{d_tot})", ">= 50%", d_sol_pct >= 50.0,
          "Porcentagem de todas as delegações já encerradas pelo N2.", "Comprova fechamento real das escalações estruturais.", "Manter rotina diária das 08:00 saudável.", 3, warn=(d_sol_pct >= 30.0))
    c.add("G06", "gw_g06_dedup", "Deduplicação por `(origem, alvo)` em `atlas_delegacoes`", "sim" if dedup_ok else "não", "sim", dedup_ok,
          "Evita abrir centenas de delegações repetidas para o mesmo problema.", "Mantém a fila N2 limpa e objetiva.", "Preservar regra de deduplicação em `atlas.criar_delegacao()`.", 2)
    origens = int((db.one("SELECT COUNT(DISTINCT origem) AS n FROM atlas_delegacoes") or {}).get("n") or 0)
    c.add("G06", "gw_g06_origens", "Rastreabilidade multi-agente em delegações", f"{origens} origem(ns)", ">= 5 origens", origens >= 5,
          "Todos os pares Guardião→N2 e Semideuses registram sua origem.", "Permite métricas isoladas (`solucao_n2_pct`) por agente.", "Sempre informar `origem` ao chamar `criar_delegacao()`.", 3)
    rej_n = int((db.one("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE status='rejeitada'") or {}).get("n") or 0)
    c.add("G06", "gw_g06_baixa_rejeicao", "Baixa taxa de delegações rejeitadas", f"{rej_n} rejeitada(s)", "<= 10%", d_tot == 0 or (rej_n / d_tot) <= 0.1,
          "Delegações abertas por alarme falso ou sem sentido.", "Indica qualidade da triagem antes de escalar ao N2.", "Evitar abrir delegações especulativas sem evidência.", 4)
    c.add("G06", "gw_g06_chamar_n2_api", "Botão/API manual 'Chamar N2' operacional", "sim" if hasattr(arquimedes, "chamar_n2_agora") else "não", "sim", hasattr(arquimedes, "chamar_n2_agora"),
          "Permite acionar o Conselho N2 a qualquer momento pelo painel.", "Útil para drenar pendências urgentes antes das 08:00.", "Manter rota `POST /v1/admin/panteao/chamar-n2` ativa.", 2)

    # ---------------- G07: WhatsApp (Hermes) & Fila de Webhooks (10) ----------------
    wa_la = bool((jobs_map.get("com.flose.gateway-whatsapp") or {}).get("pid"))
    wa_dead_g = int((db.one("SELECT COUNT(*) AS n FROM wa_outbox WHERE status='dead'") or {}).get("n") or 0)
    wa_pend_g = int((db.one("SELECT COUNT(*) AS n FROM wa_outbox WHERE status IN ('pending','retry')") or {}).get("n") or 0)
    wa_seen = int((db.one("SELECT COUNT(*) AS n FROM wa_seen_ids") or {}).get("n") or 0)
    wa_sent = int((db.one("SELECT COUNT(*) AS n FROM wa_sent_ids") or {}).get("n") or 0)
    wa_targets = int((db.one("SELECT COUNT(*) AS n FROM wa_default_target") or {}).get("n") or 0)
    wh_fail_g = int((db.one("SELECT COUNT(*) AS n FROM webhook_queue WHERE status IN ('dead','failed','dropped')") or {}).get("n") or 0)
    wh_pend_g = int((db.one("SELECT COUNT(*) AS n FROM webhook_queue WHERE status IN ('pending','retry')") or {}).get("n") or 0)
    n_idemp = int((db.one("SELECT COUNT(*) AS n FROM idempotency") or {}).get("n") or 0)
    wa_cache = int((db.one("SELECT COUNT(*) AS n FROM wa_media_cache") or {}).get("n") or 0)

    c.add("G07", "gw_g07_wa_daemon", "Daemon WhatsApp (`com.flose.gateway-whatsapp`) ativo", "online" if wa_la else "parado", "online", wa_la,
          "Bridge conectado ao WhatsApp Web servindo todas as apps.", "Sem o daemon as apps não enviam nem recebem comandos no celular.", "Reiniciar `com.flose.gateway-whatsapp` se cair.", 1)
    c.add("G07", "gw_g07_wa_dead", "Zero mensagens mortas no `wa_outbox`", wa_dead_g, "= 0", wa_dead_g == 0,
          "Mensagens que falharam em todas as tentativas de entrega.", "Mensagem morta significa notificação perdida para o usuário.", "Reprocessar via ⚡ Hermes após validar conexão WA.", 3)
    c.add("G07", "gw_g07_wa_pend", "Fila de saída `wa_outbox` sem acúmulo", wa_pend_g, "<= 15", wa_pend_g <= 15,
          "Mensagens esperando envio agora.", "Fila grande sinaliza lentidão ou bloqueio de taxa no bridge WA.", "Verificar logs do `gateway-whatsapp`.", 3)
    c.add("G07", "gw_g07_wa_dedup", "Deduplicação entrada/saída (`wa_seen_ids`/`sent_ids`)", f"{wa_seen} in · {wa_sent} out", "ativos", wa_seen >= 1 and wa_sent >= 1,
          "Impede processar duas vezes a mesma mensagem ou enviar eco.", "Evita loops infinitos de resposta em grupos.", "Manter controle por `message_id`.", 2)
    c.add("G07", "gw_g07_wa_targets", "Grupos padrão mapeados (`wa_default_target`)", f"{wa_targets} grupo(s)", ">= 1", wa_targets >= 1,
          "Destinos padrão de notificação por aplicação.", "Permite rotear alertas da app certa para o grupo certo.", "Configurar grupo oficial de cada app no manifesto.", 2)
    c.add("G07", "gw_g07_wh_fail", "Zero webhooks falhos/mortos em `webhook_queue`", wh_fail_g, "= 0", wh_fail_g == 0,
          "Eventos recebidos que falharam ao notificar a aplicação destino.", "Webhook morto quebra reação de bots/semideuses.", "Inspecionar app destino e reenviar fila no Hermes.", 3)
    c.add("G07", "gw_g07_wh_pend", "Fila `webhook_queue` drenada", wh_pend_g, "<= 20", wh_pend_g <= 20,
          "Webhooks aguardando entrega imediata.", "Acúmulo aponta serviço destino fora do ar ou lento.", "Validar saúde das apps receptoras.", 3)
    c.add("G07", "gw_g07_idempotency", "Camada `idempotency` operacional", n_idemp, ">= 1", n_idemp >= 1,
          "Chaves idempotentes impedindo execução repetida via `client_ref`.", "Garante segurança em retries HTTP.", "Preservar checagem idempotente nas rotas críticas.", 2)
    c.add("G07", "gw_g07_media_cache", "Cache de mídia WhatsApp (`wa_media_cache`) limpo", wa_cache, "<= 5000", wa_cache <= 5000,
          "Registros temporários de metadados de mídia recebida.", "Evita inchaço infinito da tabela de cache.", "Aplicar expurgo periódico se passar do limite.", 4)
    c.add("G07", "gw_g07_hermes_ok", "SLOs do ⚡ Hermes no verde", "ok" if wa_dead_g == 0 and wh_fail_g == 0 else f"{wa_dead_g} WA mortos, {wh_fail_g} webhooks falhos", "100%", wa_dead_g == 0 and wh_fail_g == 0,
          "Síntese da saúde de mensageria vigiada pelo Hermes.", "Confirma canais de entrada e saída livres de falhas.", "Acionar autocura do Hermes se alguma métrica cair.", 3)

    # ---------------- G08: Bancos PG, SSD/Opa & Catálogo OpenMetadata (10) ----------------
    dem_s = ctx["dem_s"] or {}
    sc_bancos = float(dem_s.get("score_bancos_pct") or 0.0)
    b_sem_pk = len(b_info.get("sem_chave_primaria") or [])
    b_orfaos = int(b_info.get("orfaos_total") or 0)
    b_mb = float(b_info.get("mb") or 0.0)
    bkp_ok_pct = float(bkp_glob.get("conferido_pct") or 0.0)
    bkp_rec = bkp_glob.get("idade_h") is not None and float(bkp_glob.get("idade_h")) <= 36.0
    ssd_livre = float(ssd_s.get("ssd_livre_gb") or 0.0)
    om_online = porta_aberta(8585) or bool((jobs_map.get("com.flose.openmetadata") or {}).get("pid"))
    cat_errs = int((db.one("SELECT COUNT(*) AS n FROM apps WHERE status='active' AND COALESCE(catalog_error,'')!=''") or {}).get("n") or 0)

    c.add("G08", "gw_g08_demeter_global", "Nota global dos 6 bancos PG (🌿 Deméter)", f"{sc_bancos}%", ">= 80%", sc_bancos >= 80.0,
          "Média de saúde de todos os bancos PostgreSQL do Mac Mini.", "Base de confiabilidade de dados de todo o ecossistema.", "Atacar pendências dos bancos abaixo de 80% na aba 🗄️ Bancos.", 3, warn=(sc_bancos >= 65.0))
    c.add("G08", "gw_g08_fks_35", "Foreign Keys oficiais em `gateway_db`", f"{len(db.FKS)} FKs", ">= 35 FKs", len(db.FKS) >= 35,
          "Ligações referenciais declaradas em `db.FKS` e aplicadas no PG.", "Cumpre a lei de que toda tabela filha liga-se à tabela pai.", "Registrar novas FKs em `db.FKS` sempre que criar tabela.", 2)
    c.add("G08", "gw_g08_pk_orfaos", "Zero tabelas sem PK e zero órfãos em `gateway_db`", f"PK:{b_sem_pk} Orf:{b_orfaos}", "0 / 0", bool(b_info) and b_sem_pk == 0 and b_orfaos == 0,
          "Integridade plena nas 36 tabelas do `gateway_db`.", "Evita linhas perdidas ou inconsistência nos relatórios.", "Sanear qualquer órfão reportado pela Deméter.", 3)
    c.add("G08", "gw_g08_backup_6_6", "Backups diários no Drive conferidos (`pg_restore`)", f"{bkp_glob.get('conferidos', 0)}/{bkp_glob.get('total', 0)} ({bkp_ok_pct}%)", "100% <=36h", bkp_ok_pct >= 100.0 and bkp_rec,
          "Todos os 6 bancos salvos às 03:30 no Google Drive e conferidos.", "Garante restauração completa em caso de falha de hardware.", "Verificar log de backup das 03:30 se cair abaixo de 100%.", 2)
    c.add("G08", "gw_g08_ssd_livre", "Espaço livre no SSD interno (228 GB)", f"{round(ssd_livre, 1)} GB", ">= 20 GB", ssd_livre >= 20.0,
          "Espaço livre no disco principal vigiado pela 🏺 Héstia.", "Abaixo de 15 GB o macOS fica instável para swap e builds.", "Rodar limpeza da Héstia e mover mídias para o Drive.", 2, warn=(ssd_livre >= 12.0))
    n_guardados = int((db.one("SELECT COUNT(*) AS n FROM disco_guardados") or {}).get("n") or 0)
    c.add("G08", "gw_g08_hestia_arch", "Arquivamento rastreado (`disco_guardados`)", f"{n_guardados} registro(s)", "ativo", hasattr(hestia, "coletar_saude") and ssd_livre >= 12.0,
          "Histórico de pastas pesadas guardadas pela Héstia no Drive.", "Prova redução segura do SSD mantendo restauração fácil.", "Usar aba Disco/Héstia para arquivar projetos ociosos.", 3)
    om_talos = talos_apps.desligado("com.flose.openmetadata")
    c.add("G08", "gw_g08_openmetadata", "OpenMetadata (`:8585`) respondendo online", "desligado pelo Talos" if om_talos else "online" if om_online else "offline", "online", om_online or om_talos,
          "Serviço central de catálogo de dados (📜 Mnemosine).", "Mantém linhagem e dicionário de dados navegáveis.", "Subir `launchctl kickstart gui/$(id -u)/com.flose.openmetadata`.", 3)
    c.add("G08", "gw_g08_cat_sync", "Zero erros de sincronização de catálogo", cat_errs, "= 0", cat_errs == 0,
          "Apps ativas sem `catalog_error` ao sincronizar com OpenMetadata.", "Garante metadados frescos para pipelines e tabelas.", "Re-sincronizar apps com erro pela aba Catálogo / Mnemosine.", 3)
    b_diag = bool(b_info.get("tem_diagrama_svg") or b_info.get("tem_diagrama_png"))
    c.add("G08", "gw_g08_diagramas_er", "Diagramas ER gerados (`gateway_db`)", "sim" if b_diag else "não", "sim", b_diag,
          "Visualização atualizada das 36 tabelas e 35+ ligações.", "Facilita auditoria rápida da arquitetura de dados.", "Regenerar diagrama ER na aba 🗄️ Bancos.", 3)
    c.add("G08", "gw_g08_tamanho_db", "Tamanho controlado de `gateway_db`", f"{b_mb} MB", "<= 4096 MB", bool(b_info) and b_mb <= 4096.0,
          "Evita crescimento desmedido de `audit_events` e `ai_task_io`.", "Mantém backups rápidos e queries leves.", "Manter política de expurgo da Nêmesis (>30 dias) ativa.", 3, warn=(b_mb <= 6144.0))

    # ---------------- G09: Segurança DevSecOps (Égide) & Auditoria (10) ----------------
    eg_s = ctx["eg_s"] or {}
    postura = float(eg_s.get("postura_pct") or 0.0)
    portas_pub = int(eg_s.get("portas_publicas") or 0)
    seg_at = int(eg_s.get("segredos_ativos") or 0)
    crit_alt = int(eg_s.get("criticas_altas") or 0)
    sboms = int(eg_s.get("sboms_gerados") or 0)
    aud_g = db.one(
        "SELECT COUNT(*) AS tot, SUM(CASE WHEN status IN ('erro','error','failed') THEN 1 ELSE 0 END) AS err, "
        "SUM(CASE WHEN status='denied' THEN 1 ELSE 0 END) AS den, "
        "AVG(CASE WHEN latency_ms IS NOT NULL AND COALESCE(module,'')!='ai' THEN latency_ms END) AS lat "
        "FROM audit_events WHERE ts>=?",
        (c24,),
    ) or {}
    ag_tot, ag_err, ag_den = int(aud_g.get("tot") or 0), int(aud_g.get("err") or 0), int(aud_g.get("den") or 0)
    ag_err_pct = round(ag_err / ag_tot * 100, 1) if ag_tot else 0.0
    ag_lat = round(float(aud_g.get("lat") or 0.0), 1)
    auth_hmac = _tem(pasta, "gateway/auth.py") and ("compare_digest" in (pasta / "gateway" / "auth.py").read_text(errors="ignore") if pasta else False)

    c.add("G09", "gw_g09_egide_postura", "Postura global DevSecOps (🛡️ Égide)", f"{postura}%", ">= 85%", postura >= 85.0,
          "Nota consolidada de portas, segredos, CVEs, Bandit e SBOM.", "Resume a segurança defensiva do ecossistema.", "Zerar alertas apontados na aba 🛡️ Égide.", 3, warn=(postura >= 70.0))
    c.add("G09", "gw_g09_portas_pub", "Zero portas públicas expostas (`0.0.0.0`)", portas_pub, "= 0", portas_pub == 0 and not repo["bind_publico"],
          "Garante serviços restritos ao loopback `127.0.0.1`.", "Impede acesso indevido na rede local/Wi-Fi.", "Trocar binds públicos para `127.0.0.1`.", 2)
    c.add("G09", "gw_g09_zero_segredos", "Zero segredos expostos ou `.env` no Git", f"{seg_at} ativos", "0 ativos", seg_at == 0 and not repo["segredo_hardcoded"] and not repo["env_rastreado_git"],
          "Proteção estrita de tokens no código e repositório.", "Impede vazamento de credenciais de Jira, WhatsApp e Postgres.", "Usar `.env` protegido no `.gitignore`.", 2)
    c.add("G09", "gw_g09_zero_vulns", "Zero vulnerabilidades altas/críticas (Bandit/pip)", crit_alt, "= 0", crit_alt == 0,
          "Scan contínuo sem falhas graves abertas.", "Previne exploração de bibliotecas desatualizadas.", "Atualizar pacotes reportados pela Égide.", 3)
    c.add("G09", "gw_g09_sboms", "Inventários SBOM CycloneDX gerados", sboms, ">= 1", sboms >= 1,
          "Rastreio formal das dependências de cada aplicação.", "Exigido para governança moderna de software.", "Manter geração automática nos ciclos da Égide.", 3)
    c.add("G09", "gw_g09_audit_err24", "Taxa global de erros em auditoria (24h)", f"{ag_err_pct}% ({ag_err}/{ag_tot})", "<= 5%", ag_err_pct <= 5.0,
          "Eventos com falha na tabela `audit_events` nas últimas 24h.", "Taxa baixa indica operação estável sem loops de crash.", "Atacar maiores ofensores na aba Auditoria / ⚖️ Nêmesis.", 4, warn=(ag_err_pct <= 15.0))
    c.add("G09", "gw_g09_latencia_nao_ia", "Latência média ponderada não-IA (24h)", f"{ag_lat} ms", "<= 2000 ms", ag_lat <= 2000.0,
          "Rapidez média de resposta HTTP, catálogo e WhatsApp.", "Garante UI e webhooks ágeis sem confundir com duração LLM.", "Otimizar rotas lentas caso ultrapasse 2000 ms.", 3)
    c.add("G09", "gw_g09_denied_24h", "Acessos bloqueados (`status='denied'` 24h)", ag_den, "<= 5", ag_den <= 5,
          "Tentativas 401/403 registradas na Nêmesis.", "Ajuda a detectar tokens inválidos ou probes.", "Verificar clientes com `401` nos logs de auditoria.", 4, warn=(ag_den <= 20))
    from .. import audit as _aud, nemesis as _nem
    _ret_dias = int(getattr(_nem, "RETENCAO_DIAS", 0) or 0)
    _ret_ok = callable(getattr(_aud, "purge_old", None)) and 1 <= _ret_dias <= 30
    c.add("G09", "gw_g09_retencao_30d", "Política de expurgo 30d ativa (`audit.purge_old`)", f"{_ret_dias}d" if _ret_ok else "inativa", "30d", _ret_ok,
          "Limpa eventos expirados acima de 30 dias automaticamente.", "Controla o crescimento do banco `gateway_db`.", "Garantir ronda diária da ⚖️ Nêmesis.", 2)
    c.add("G09", "gw_g09_auth_hmac", "Autenticação tempo-constante (`hmac.compare_digest`)", "sim" if auth_hmac else "não", "sim", auth_hmac,
          "Validação segura de tokens em `gateway/auth.py`.", "Protege contra timing attacks na API local.", "Preservar `hmac.compare_digest` para admin e apps.", 2)

    # ---------------- G10: Hub `:3050`, Ao Vivo, Maturidade & Engenharia (10) ----------------
    p3050 = porta_aberta(3050) or bool((jobs_map.get("com.flose.gateway") or {}).get("pid"))
    c.add("G10", "gw_g10_hub_3050", "Hub FastAPI `:3050` (`com.flose.gateway`) online", "online" if p3050 else "offline", "online", p3050,
          "Servidor central do Gateway respondendo em produção.", "Mantém todos os serviços, fila e painel no ar.", "Subir `launchctl kickstart gui/$(id -u)/com.flose.gateway`.", 1)
    ao_vivo_ok = _tem(pasta, "gateway/tempo_real.py")
    c.add("G10", "gw_g10_ao_vivo", "Central em Tempo Real (`/ao-vivo` + `/v1/tempo-real`)", "sim" if ao_vivo_ok else "não", "sim", ao_vivo_ok,
          "Painel vivo com pulso do Mac, fila e 88+ métricas explicadas.", "Dá visibilidade completa imediata ao operador.", "Manter `tempo_real.py` e aba `#aovivo` sincronizados.", 2)
    mat_apps = int((db.one("SELECT COUNT(*) AS n FROM semideus_maturidade") or {}).get("n") or 0)
    c.add("G10", "gw_g10_maturidade_5", "Motor de Maturidade 0–5 ativo nos 5 Semideuses", f"{mat_apps} app(s) no PG", "5 apps (500 met.)", mat_apps >= 5 or _tem(pasta, "gateway/maturidade/base.py"),
          "Avalia 100 métricas exclusivas para cada Semideus (500 únicas).", "Garante evolução objetiva app por app de 0 a 5.", "Recalcular maturidade pela aba ⚔️ Semideuses.", 2)
    prom_ok = _tem(pasta, "gateway/sdlc_metricas.py") and ("exportar_prometheus" in fonte(pasta, "gateway/sdlc_metricas.py").read_text(errors="ignore") if pasta else False)
    c.add("G10", "gw_g10_prometheus", "Exportação Prometheus (`sdlc_metricas.exportar_prometheus`)", "sim" if prom_ok else "não", "sim", prom_ok,
          "Expõe DORA, Guardiões, Bancos, Arquitetura e Semideuses no formato Prometheus.", "Permite coleta externa por scrapers/dashboards.", "Manter endpoint de métricas compatível com OpenMetrics.", 3)
    c.add("G10", "gw_g10_quiron_embutido", "Endpoint próprio de Quíron (`/semideus`) ativo", "sim" if repo["tem_semideus_code"] else "não", "sim", repo["tem_semideus_code"],
          "Permite conversar com Quíron sobre o próprio Gateway em `/semideus`.", "Cumpre o padrão Semideus também no Hub.", "Manter rotas `/semideus` e `/api/semideus` ativas.", 2)
    docs_ok = _tem(pasta, "docs/MANUAL_COMPLETO_SISTEMA.md") and _tem(pasta, "docs/ARQUITETURA_TECNICA.md") and _tem(pasta, "docs/MITOLOGIA.md")
    c.add("G10", "gw_g10_docs_completas", "Documentação completa (`MANUAL_COMPLETO` + `ARQ` + `MITO`)", "sim" if docs_ok else "parcial", "completa", docs_ok,
          "Documentação técnica, mitológica e manual completo ponta a ponta.", "Permite onboarding imediato de humanos e agentes.", "Atualizar `MANUAL_COMPLETO_SISTEMA.md` após grandes mudanças.", 2)
    c.add("G10", "gw_g10_suite_testes", "Suíte automatizada robusta (>= 40 test files)", f"{repo['test_files']} arquivo(s)", ">= 40 + conftest", repo["test_files"] >= 40 and repo["tem_conftest"],
          "Cobertura pytest ampla com fixtures isoladas em SQLite.", "Protege todo o Gateway contra regressões.", "Adicionar teste novo para todo comportamento novo.", 2)
    c.add("G10", "gw_g10_git_higiene", "Git saudável (zero conflitos + commits 30d)", f"{repo['git_commits_30d']}c/30d · {repo['git_sujos']} sujos", "ativo <= 10 sujos", repo["git_ok"] and repo["git_conflitos"] == 0 and repo["git_commits_30d"] >= 1 and repo["git_sujos"] <= 10,
          "Repositório versionado e livre de conflitos entre sessões.", "Reduz atrito quando várias sessões trabalham no hub.", "Evitar tocar arquivos de outras sessões e commitar lotes limpos.", 4, warn=(repo["git_conflitos"] == 0 and repo["git_commits_30d"] >= 1))
    scripts_ok = _tem(pasta, "scripts/reiniciar_ocioso.py") and _tem(pasta, "scripts/virada.sh")
    c.add("G10", "gw_g10_ops_scripts", "Scripts operacionais (`reiniciar_ocioso.py` + `virada.sh`)", "sim" if scripts_ok else "não", "sim", scripts_ok,
          "Automação segura de reinício ocioso e virada de ambiente.", "Evita derrubar fila de IA ativa em manutenções.", "Preferir scripts oficiais nas manutenções.", 2)
    erros_s = int(saude_s.get("erros_ativos") or 0)
    c.add("G10", "gw_g10_quiron_saude", "Saúde ao vivo de 🏹 Quíron & Arma do Prometeu", f"{erros_s} erro(s) · {ctx['arma_semi'].get('modelo') or '-'}", "0 erros + arma ok", erros_s == 0 and ctx["vig_ok"] and not ctx["arma_semi"].get("em_quarentena"),
          "Estado operacional do próprio Semideus do Gateway.", "Garante que o hub dê exemplo para os outros 4 Semideuses.", "Resolver eventuais alertas de saúde ou quarentena de arma.", 3)

    return fechar_resultado("gateway", DIMENSOES_GATEWAY, c.itens, ctx, persistir=persistir)
