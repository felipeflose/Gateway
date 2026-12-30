"""100 métricas exclusivas de 🎵 Orfeu (`falador` — prefixo FAL, dimensões F01..F10)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .. import talos_apps
from .base import Coletor, PgAppReader, fechar_resultado, porta_aberta

DIMENSOES_FALADOR: tuple[dict[str, str], ...] = (
    {"id": "F01", "icone": "📄", "nome": "Ingestão de Documentos & PDFs"},
    {"id": "F02", "icone": "✍️", "nome": "Roteirização & Validador de Roteiro"},
    {"id": "F03", "icone": "🎙️", "nome": "Voz, Lip-Sync & Lei da Fala"},
    {"id": "F04", "icone": "🎬", "nome": "Renderização Remotion & Estilos Visuais"},
    {"id": "F05", "icone": "⚖️", "nome": "Júri de Vídeos, Conselho & Refinamento"},
    {"id": "F06", "icone": "🏆", "nome": "Copa, Exames de Modelos & Masterclass"},
    {"id": "F07", "icone": "📦", "nome": "Catálogo, Entregas & Energia/Custo"},
    {"id": "F08", "icone": "🔗", "nome": "Pipeline, Fila de IA & Agentes Internos"},
    {"id": "F09", "icone": "🗄️", "nome": "Governança de Dados, Grafo & Memória"},
    {"id": "F10", "icone": "🎵", "nome": "Saúde `:8051`, Deploy Seguro & Orfeu"},
)


_7D = ">= now() - interval '7 days'"   # taxa olha 7 dias (Felipe, 29/12/2026)

def _tem_arq(pasta: Path | None, *caminhos: str) -> bool:
    if not pasta:
        return False
    return any((pasta / c).exists() for c in caminhos)


def avaliar(ctx: dict[str, Any], *, persistir: bool = True) -> dict[str, Any]:
    """Calcula as 100 métricas 100% exclusivas do Falador (`falador_db` + `~/Falador`)."""
    pasta: Path | None = ctx["pasta"]
    repo = ctx["repo"]
    saude_s = ctx["saude_s"]
    slos_s = ctx["slos_s"]
    b_info = ctx["banco_info"] or {}
    bkp_app = ctx["bkp_app"]
    bkp_glob = ctx["bkp_global"]
    jobs_map = ctx["jobs_map"]
    c = Coletor("FAL")

    with PgAppReader("falador_db") as pg:
        n_itens = pg.count("itens")
        n_docs = pg.count("source_documents")
        n_pdfs = pg.count("source_pdfs")
        pdfs_arch = pg.count("source_pdfs", "arquivado_em IS NOT NULL")
        pdfs_com_bytes = pg.count("source_pdfs", "bytes > 0")
        docs_chars_med = round(float(pg.scalar("SELECT AVG(chars) FROM source_documents", default=0) or 0), 0) if pg.table_exists("source_documents") else 0
        n_news = pg.count("processed_news_ledger")

        # F02 Roteiro
        scr_tot = pg.count("script_attempts")
        scr_ok = pg.count("script_attempts", "LOWER(COALESCE(outcome,'')) IN ('ok','approved','aprovado','passed','success','valid')")
        scr_texts = pg.count("script_attempt_texts")
        viol_raw = round(float(pg.scalar("SELECT AVG(CASE WHEN COALESCE(violations_raw,'') = '' THEN 0 ELSE array_length(string_to_array(violations_raw, ' | '), 1) END) FROM script_attempts", default=0) or 0), 2) if pg.table_exists("script_attempts") else 0.0
        viol_fin = round(float(pg.scalar("SELECT AVG(CASE WHEN COALESCE(violations_final,'') = '' THEN 0 ELSE array_length(string_to_array(violations_final, ' | '), 1) END) FROM script_attempts", default=0) or 0), 2) if pg.table_exists("script_attempts") else 0.0
        scr_dur_med = round(float(pg.scalar("SELECT AVG(seconds) FROM script_attempts WHERE seconds IS NOT NULL", default=0) or 0), 1) if pg.table_exists("script_attempts") else 0.0
        n_champ = pg.count("script_championship_history")
        n_w_exams = pg.count("script_writer_exams") + pg.count("writer_exams")

        # F03 Voz & Lip-sync
        n_align = pg.count("video_word_alignments")
        pal_med = round(float(pg.scalar("SELECT AVG(words_count) FROM video_word_alignments WHERE words_count > 0", default=0) or 0), 1) if pg.table_exists("video_word_alignments") else 0.0
        n_vec_mem = pg.count("video_vector_memory")
        n_fila_conv = pg.count("fila_conversas")
        n_flags = pg.count("control_flags")

        # F04 Remotion & Estilos
        rnd_tot = pg.count("render_manifests")
        rnd_ok = pg.count("render_manifests", "ok::int = 1")
        rnd_sec_med = round(float(pg.scalar("SELECT AVG(render_seconds) FROM render_manifests WHERE ok::int = 1 AND render_seconds IS NOT NULL", default=0) or 0), 1) if pg.table_exists("render_manifests") else 0.0
        n_anim_dir = pg.count("animation_directions")
        anim_j_tot = pg.count("animation_jury_verdicts")
        anim_j_ok = pg.count("animation_jury_verdicts", "aprovado::int = 1")
        anim_nota_med = round(float(pg.scalar("SELECT AVG(nota) FROM animation_jury_verdicts WHERE nota IS NOT NULL", default=0) or 0), 1) if pg.table_exists("animation_jury_verdicts") else 0.0
        n_estilos_un = int(pg.scalar("SELECT COUNT(DISTINCT style) FROM video_style_history", default=0) or 0) if pg.table_exists("video_style_history") else 0
        n_style_dec = pg.count("style_decisions")

        # F05 Júri & Refinamento
        ca_tot = pg.count("video_council_audits")
        ca_ok = pg.count("video_council_audits", "LOWER(COALESCE(verdict,'')) IN ('approved','aprovado','ok','pass')")
        ca_cons_med = round(float(pg.scalar("SELECT AVG(consensus_score) FROM video_council_audits WHERE consensus_score IS NOT NULL", default=0) or 0), 1) if pg.table_exists("video_council_audits") else 0.0
        dual_tech_med = round(float(pg.scalar("SELECT AVG(tech_score) FROM video_dual_evaluations WHERE tech_score IS NOT NULL", default=0) or 0), 1) if pg.table_exists("video_dual_evaluations") else 0.0
        ref_tot = pg.count("video_refinement_cycles")
        ref_ok = pg.count("video_refinement_cycles", "approved IS TRUE")
        ref7_tot = pg.count("video_refinement_cycles", f"created_at {_7D}")
        ref7_ok = pg.count("video_refinement_cycles", f"approved IS TRUE AND created_at {_7D}")
        ref_fila = pg.count("video_refinement_queue")
        presc_fila = pg.count("video_prescriptions_queue")
        n_lineage_vid = pg.count("video_evolution_lineage")
        n_dossies = pg.count("video_remediation_dossiers")

        # F06 Copa & Exames
        je_tot = pg.count("jury_exams")
        je_ok = pg.count("jury_exams", "approved::int = 1")
        jv_tot = pg.count("judge_verdicts_ledger")
        jv_ok = pg.count("judge_verdicts_ledger", "is_correct IS TRUE")
        jv7_tot = pg.count("judge_verdicts_ledger", f"recorded_at {_7D}")
        jv7_ok = pg.count("judge_verdicts_ledger", f"is_correct IS TRUE AND recorded_at {_7D}")
        n_copa = pg.count("ds_tournament_matches")
        n_jtourn = pg.count("judge_tournament_results")
        mc_tot = pg.count("masterclass_exam_runs")
        mc_ok = pg.count("masterclass_exam_runs", "passed_100 IS TRUE")
        adm_tot = pg.count("model_admission_exams")
        n_leader = pg.count("llm_leaderboard")
        n_cat_mod = pg.count("ollama_model_catalog")

        # F07 Catálogo & Entregas
        prod_tot = pg.count("produced_videos_catalog")
        prod_cons = round(float(pg.scalar("SELECT AVG(consensus_score) FROM produced_videos_catalog WHERE consensus_score IS NOT NULL", default=0) or 0), 1) if pg.table_exists("produced_videos_catalog") else 0.0
        prod_dur = round(float(pg.scalar("SELECT AVG(duration_s) FROM produced_videos_catalog WHERE duration_s > 0", default=0) or 0), 1) if pg.table_exists("produced_videos_catalog") else 0.0
        del_tot = pg.count("video_deliveries")
        del_ok = pg.count("video_deliveries", "LOWER(COALESCE(outcome,'')) IN ('sent','delivered','ok','success','enviado')")
        canais_del = int(pg.scalar("SELECT COUNT(DISTINCT channel) FROM video_deliveries", default=0) or 0) if pg.table_exists("video_deliveries") else 0
        n_prod_runs = pg.count("video_production_runs")
        custo_med = round(float(pg.scalar("SELECT AVG(cost_brl) FROM video_production_runs WHERE cost_brl IS NOT NULL", default=0) or 0), 4) if pg.table_exists("video_production_runs") else 0.0
        kwh_med = round(float(pg.scalar("SELECT AVG(energy_kwh) FROM video_production_runs WHERE energy_kwh IS NOT NULL", default=0) or 0), 4) if pg.table_exists("video_production_runs") else 0.0
        n_ui_ev = pg.count("ui_usage_events")

        # F08 Pipeline & Fila LLM
        pip_tot = pg.count("pipeline_runs")
        pip_ok = pg.count("pipeline_runs", "LOWER(COALESCE(status,'')) IN ('completed','done','ok','finished','success')")
        n_pip_st = pg.count("pipeline_stage_state")
        n_pip_ev = pg.count("pipeline_events")
        lr_tot = pg.count("llm_requests")
        lr7_tot = pg.count("llm_requests", f"ts {_7D}")
        lr7_ok = pg.count("llm_requests", f"LOWER(COALESCE(status,'')) IN ('completed','ok','success','done','approved') AND ts {_7D}")
        lr_ok = pg.count("llm_requests", "LOWER(COALESCE(status,'')) IN ('completed','ok','success','done','approved')")
        lr_lat_med = round(float(pg.scalar("SELECT AVG(actual_seconds) FROM llm_requests WHERE actual_seconds IS NOT NULL", default=0) or 0), 1) if pg.table_exists("llm_requests") else 0.0
        n_agents_db = pg.count("llm_agents")
        n_access_reg = pg.count("agent_model_access_registry")

        # F09 Governança & Grafo
        n_gov_tabs = pg.count("governance_table_catalog")
        n_gov_lin = pg.count("governance_lineage_registry")
        n_gov_iss = pg.count("governance_compliance_issues")
        n_gov_act = pg.count("governance_agent_actions")
        n_kg_nodes = pg.count("knowledge_graph_nodes")
        n_kg_edges = pg.count("knowledge_graph_edges")
        n_learn = pg.count("learning_ledger") + pg.count("learning_injections")
        bkp_fal_ok = pg.count("backup_runs", "LOWER(COALESCE(status,'')) IN ('ok','completed','success')")

        # F10 Saúde Operacional
        alerts_ab = pg.count("ops_alerts", "resolved_at IS NULL")
        bugs_ab = pg.count("system_bugs", "LOWER(COALESCE(status,'')) NOT IN ('fixed','resolved','closed','resolvido')")
        ha_tot = pg.count("health_audits")
        ha_ok = pg.count("health_audits", "all_passed IS TRUE")

    # ---------------- F01: Ingestão de Documentos & PDFs (10) ----------------
    c.add("F01", "fal_f01_itens", "Itens mestres em falador_db", n_itens, ">= 100", n_itens >= 100,
          "Total de itens de conteúdo cadastrados na tabela pai `itens` do Falador.", "Garante lastro completo para todas as tabelas filhas ligadas via `core/ligacoes.py`.", "Ingerir documentos novos via WhatsApp/painel do Falador.", 2, warn=(n_itens >= 1))
    c.add("F01", "fal_f01_docs", "Documentos-fonte extraídos", n_docs, ">= 50", n_docs >= 50,
          "Quantidade de registros em `source_documents` com texto extraído.", "Cada vídeo nasce de um documento verificado e armazenado.", "Executar pipeline de ingestão nos arquivos recebidos.", 2, warn=(n_docs >= 1))
    c.add("F01", "fal_f01_pdfs", "PDFs originais catalogados", n_pdfs, ">= 50", n_pdfs >= 50,
          "Quantidade de PDFs originais registrados em `source_pdfs`.", "Preserva o documento original antes de qualquer resumo ou roteiro.", "Registrar PDFs recebidos antes do processamento.", 2, warn=(n_pdfs >= 1))
    pdf_arch_pct = round(pdfs_arch / n_pdfs * 100, 1) if n_pdfs else 0.0
    c.add("F01", "fal_f01_pdfs_drive", "PDFs arquivados no Google Drive", f"{pdf_arch_pct}% ({pdfs_arch}/{n_pdfs})", ">= 50%", pdf_arch_pct >= 50.0,
          "Porcentagem de PDFs já arquivados fora do SSD interno para o Drive.", "Mantém o Mac Mini de 228 GB livre sem perder o arquivo original.", "Rodar rotina de arquivamento de PDFs antigos para o Drive.", 3, warn=(pdfs_arch >= 1))
    c.add("F01", "fal_f01_pdfs_bytes", "PDFs com tamanho registrado (>0 B)", f"{pdfs_com_bytes}/{n_pdfs}", ">= 90%", n_pdfs > 0 and (pdfs_com_bytes / n_pdfs) >= 0.9,
          "Garante metadado de bytes válido nos registros de `source_pdfs`.", "Evita referência quebrada a arquivos vazios ou corrompidos.", "Validar upload antes de inserir em `source_pdfs`.", 3)
    c.add("F01", "fal_f01_chars_doc", "Tamanho médio de texto extraído", f"{int(docs_chars_med)} chars", ">= 500 chars", docs_chars_med >= 500,
          "Média de caracteres em `source_documents`.", "Textos muito curtos produzem roteiros rasos ou com alucinação.", "Melhorar extração OCR/PDF para documentos densos.", 3)
    c.add("F01", "fal_f01_news_ledger", "Notícias/fontes deduplicadas no ledger", n_news, ">= 50", n_news >= 50,
          "Registros em `processed_news_ledger` evitando produção repetida.", "Impede gastar GPU/RAM gerando vídeo duas vezes sobre a mesma notícia.", "Ativar checagem em `processed_news_ledger` na entrada.", 3, warn=(n_news >= 1))
    c.add("F01", "fal_f01_store_pg", "Estado central no PostgreSQL (core/store.py)", "sim" if _tem_arq(pasta, "core/store.py") else "não", "sim", _tem_arq(pasta, "core/store.py"),
          "Presença de `core/store.py` gerindo todo estado do Falador em Postgres.", "Atende à lei do projeto contra estado novo em JSON.", "Centralizar novas tabelas em `core/store.py`.", 1)
    c.add("F01", "fal_f01_ligacoes_fk", "Contrato de ligações FK (core/ligacoes.py)", "sim" if _tem_arq(pasta, "core/ligacoes.py") else "não", "sim", _tem_arq(pasta, "core/ligacoes.py"),
          "Presença de `core/ligacoes.py` mantendo integridade entre tabelas.", "Garante que todo vídeo, áudio e voto aponte para `itens`/`modelos`.", "Atualizar `LIGACOES` em `core/ligacoes.py` a cada tabela nova.", 2)
    c.add("F01", "fal_f01_cobertura_doc", "Cobertura de documentos por item", f"{round(n_docs / max(1, n_itens) * 100, 1)}%", ">= 25%", n_itens > 0 and (n_docs / n_itens) >= 0.25,
          "Proporção entre `source_documents` e `itens` totais.", "Mostra que itens ativos possuem fonte textual associada.", "Garantir gravação em `source_documents` ao criar novo item.", 3)

    # ---------------- F02: Roteirização & Validador de Roteiro (10) ----------------
    scr_pct = round(scr_ok / scr_tot * 100, 1) if scr_tot else 0.0
    c.add("F02", "fal_f02_attempts", "Tentativas de roteiro registradas", scr_tot, ">= 100", scr_tot >= 100,
          "Total de gerações registradas em `script_attempts`.", "Histórico rico permite medir qualidade por modelo e reduzir retrabalho.", "Garantir gravação de toda tentativa em `script_attempts`.", 2, warn=(scr_tot >= 10))
    c.add("F02", "fal_f02_aprovacao", "Taxa de aprovação do validador de roteiro", f"{scr_pct}% ({scr_ok}/{scr_tot})", ">= 70%", scr_pct >= 70.0,
          "Porcentagem de roteiros aprovados sem violar as regras do Falador.", "Roteiro reprovado atrasa toda a fila e desperdiça inferência LLM.", "Ajustar prompts e escolher modelos campeões na Copa de Roteiristas.", 4, warn=(scr_pct >= 45.0))
    c.add("F02", "fal_f02_texts", "Textos completos de roteiro persistidos", scr_texts, ">= 100", scr_texts >= 100,
          "Registros na tabela `script_attempt_texts`.", "Permite auditoria linha a linha do roteiro gerado por cada modelo.", "Manter gravação integral em `script_attempt_texts`.", 3, warn=(scr_texts >= 10))
    c.add("F02", "fal_f02_viol_raw", "Violações brutas médias pré-correção", viol_raw, "<= 3.0", scr_tot > 0 and viol_raw <= 3.0,
          "Média de `violations_raw` antes do pós-processamento do validador.", "Indica se o modelo LLM já entrega roteiro próximo do padrão.", "Reforçar estrutura JSON e regras no prompt do roteirista.", 4, warn=(viol_raw <= 6.0))
    c.add("F02", "fal_f02_viol_fin", "Violações finais médias pós-validador", viol_fin, "<= 0.5", scr_tot > 0 and viol_fin <= 0.5,
          "Média de `violations_final` após correções automáticas do validador.", "Violações residuais derrubam ritmo de fala ou quebram Remotion.", "Corrigir regras recorrentes do validador sem relaxar critérios.", 4, warn=(viol_fin <= 1.5))
    c.add("F02", "fal_f02_reducao_viol", "Eficácia da correção de violações", f"{viol_raw} → {viol_fin}", "fin <= raw", scr_tot > 0 and viol_fin <= viol_raw,
          "Compara violações iniciais e finais por tentativa de roteiro.", "Prova que a etapa de saneamento limpa defeitos sem piorar o texto.", "Revisar regras de reparo no validador de roteiro.", 3)
    c.add("F02", "fal_f02_duracao_scr", "Tempo médio de geração do roteiro", f"{scr_dur_med}s", "<= 120s", scr_tot > 0 and scr_dur_med <= 120.0,
          "Média de `seconds` gastos para escrever cada tentativa de roteiro.", "Roteiros acima de 2 min prendem a Fila Única de IA do Gateway.", "Limitar tokens de contexto e usar modelos ágeis da Copa.", 4, warn=(scr_dur_med <= 240.0))
    c.add("F02", "fal_f02_championship", "Batalhas de campeonato de roteiro", n_champ, ">= 50", n_champ >= 50,
          "Registros em `script_championship_history` comparando modelos.", "Mantém apenas os melhores roteiristas locais no cargo titular.", "Rodar campeonatos periódicos de roteiro no intervalo.", 3, warn=(n_champ >= 1))
    c.add("F02", "fal_f02_writer_exams", "Provas de aptidão de roteiristas", n_w_exams, ">= 5", n_w_exams >= 5,
          "Soma de `script_writer_exams` + `writer_exams` aplicados aos modelos.", "Evita promover modelo sem histórico comprovado no cargo de roteiro.", "Executar exame de roteiro antes de ativar modelo novo.", 3, warn=(n_w_exams >= 1))
    val_ok = any(pasta.rglob("*validator*.py")) or any(pasta.rglob("*roteiro*.py")) if pasta else False
    c.add("F02", "fal_f02_validador_cod", "Módulo validador de roteiro no código", "sim" if val_ok else "não", "sim", val_ok,
          "Existência de módulo dedicado para validar regras do roteiro.", "Preserva a regra de não enviar roteiro inválido para voz/render.", "Manter validador versionado e coberto por testes.", 2)

    # ---------------- F03: Voz, Lip-Sync & Lei da Fala (10) ----------------
    cov_align = round(n_align / max(1, prod_tot) * 100, 1) if prod_tot else 0.0
    c.add("F03", "fal_f03_alignments", "Alinhamentos palavra-a-palavra (Lei da Fala)", n_align, ">= 50", n_align >= 50,
          "Registros em `video_word_alignments` sincronizando cada palavra ao áudio.", "Garante a Lei da Fala: a animação entra exatamente quando a palavra é falada.", "Garantir persistência de timestamps em `video_word_alignments`.", 2, warn=(n_align >= 1))
    c.add("F03", "fal_f03_palavras_med", "Média de palavras por alinhamento", pal_med, "40 – 450 palavras", 40.0 <= pal_med <= 450.0,
          "Quantidade média de palavras sincronizadas por vídeo.", "Poucas palavras indicam corte abrupto; excesso estoura ritmo de leitura.", "Calibrar duração-alvo dos roteiros para o ritmo natural de fala.", 3, warn=(pal_med > 0))
    c.add("F03", "fal_f03_cov_align", "Cobertura de alinhamento sobre vídeos", f"{cov_align}% ({n_align}/{prod_tot})", ">= 70%", cov_align >= 70.0,
          "Relação entre vídeos catalogados e alinhamentos palavra-tempo gerados.", "Vídeos sem alinhamento não conseguem sincronizar destaques na tela.", "Rodar alinhamento Whisper/edge-tts em todo vídeo novo.", 3, warn=(cov_align >= 40.0))
    tts_ok = any("tts" in f.name.lower() or "voz" in f.name.lower() or "audio" in f.name.lower() for f in pasta.rglob("*.py")) if pasta else False
    c.add("F03", "fal_f03_modulo_tts", "Pipeline de síntese de voz (TTS) no código", "sim" if tts_ok else "não", "sim", tts_ok,
          "Módulos dedicados para narração em PT-BR no repositório.", "Sem pipeline TTS dedicado o vídeo não tem locução.", "Organizar geração de áudio em módulo dedicado e testável.", 2)
    lip_ok = any("lip" in f.name.lower() or "sync" in f.name.lower() or "align" in f.name.lower() for f in pasta.rglob("*.py")) if pasta else False
    c.add("F03", "fal_f03_modulo_lipsync", "Módulo de Lip-Sync / sincronização no código", "sim" if lip_ok else "não", "sim", lip_ok,
          "Presença de código específico de sincronia labial e marcação temporal.", "Dá naturalidade ao apresentador virtual na renderização.", "Manter etapa de lip-sync isolada antes do Remotion.", 3)
    c.add("F03", "fal_f03_vec_mem", "Memória vetorial de vídeos (dedup/estilo)", n_vec_mem, ">= 50", n_vec_mem >= 50,
          "Registros em `video_vector_memory` para evitar repetição visual/semântica.", "Aumenta variedade e memória histórica entre edições.", "Indexar embeddings ao finalizar cada produção.", 3, warn=(n_vec_mem >= 1))
    c.add("F03", "fal_f03_fila_conversas", "Histórico de diálogos/locuções (`fila_conversas`)", n_fila_conv, ">= 100", n_fila_conv >= 100,
          "Eventos salvos na tabela `fila_conversas` do Falador.", "Mantém rastreabilidade das conversas e prompts processados.", "Manter retenção saudável com limpeza periódica se passar de teto.", 2)
    c.add("F03", "fal_f03_control_flags", "Flags de controle operacional (`control_flags`)", n_flags, ">= 1", n_flags >= 1,
          "Chaves operacionais em `control_flags` para travas e modos seguros.", "Permite pausar render ou janela sem editar código.", "Registrar chaves de killswitch/janela em `control_flags`.", 2)
    lei_fala_ok = (n_align > 0 and pal_med >= 40.0 and lip_ok)
    c.add("F03", "fal_f03_lei_fala", "Conformidade plena da Lei da Fala", "ativa" if lei_fala_ok else "parcial", "ativa", lei_fala_ok,
          "Combina módulos de alinhamento, timestamps em PG e ritmo mínimo.", "É uma das leis inegociáveis do `~/Falador/AGENTS.md`.", "Garantir timestamps + ritmo mínimo antes de aprovar render.", 4)
    c.add("F03", "fal_f03_remotion_word_sync", "Props Remotion sincronizadas com palavras", "sim" if (rnd_tot > 0 and n_align > 0) else "pendente", "sim", rnd_tot > 0 and n_align > 0,
          "Verifica integração entre manifestos Remotion e alinhamentos em `falador_db`.", "Garante que as cenas animadas recebem os tempos exatos das falas.", "Validar geração de `props_json` com word timings.", 3)

    # ---------------- F04: Renderização Remotion & Estilos Visuais (10) ----------------
    rnd_pct = round(rnd_ok / rnd_tot * 100, 1) if rnd_tot else 0.0
    c.add("F04", "fal_f04_renders", "Manifestos de renderização Remotion", rnd_tot, ">= 50", rnd_tot >= 50,
          "Total de renders rastreados na tabela `render_manifests`.", "Permite auditar taxa de falha e tempo do Remotion.", "Gravar todo render em `render_manifests`.", 2, warn=(rnd_tot >= 1))
    c.add("F04", "fal_f04_render_ok", "Taxa de sucesso no Remotion", f"{rnd_pct}% ({rnd_ok}/{rnd_tot})", ">= 85%", rnd_pct >= 85.0,
          "Porcentagem de renders concluídos sem erro (`ok = true`).", "Falha no Remotion trava a entrega mesmo após roteiro e áudio prontos.", "Diagnosticar props inválidas e memória Chrome/Remotion.", 4, warn=(rnd_pct >= 60.0))
    c.add("F04", "fal_f04_render_s", "Tempo médio de renderização Remotion", f"{rnd_sec_med}s", "<= 180s", rnd_tot > 0 and rnd_sec_med <= 180.0,
          "Média de `render_seconds` nos renders bem-sucedidos.", "Renders longos travam a janela e aquecem o Mac Mini.", "Otimizar concorrência do Remotion e assets pesados.", 4, warn=(rnd_sec_med <= 360.0))
    c.add("F04", "fal_f04_anim_dir", "Direções de animação geradas", n_anim_dir, ">= 50", n_anim_dir >= 50,
          "Registros em `animation_directions` planejando transições e elementos.", "Eleva a qualidade didática e evita telas estáticas.", "Gerar roteiro visual antes do render Remotion.", 3, warn=(n_anim_dir >= 1))
    aj_pct = round(anim_j_ok / anim_j_tot * 100, 1) if anim_j_tot else 0.0
    c.add("F04", "fal_f04_anim_jury_ok", "Aprovação no Júri de Animação", f"{aj_pct}% ({anim_j_ok}/{anim_j_tot})", ">= 70%", aj_pct >= 70.0,
          "Vereditos aprovados em `animation_jury_verdicts`.", "Garante que as animações realmente combinam com o conteúdo falado.", "Corrigir problemas apontados pelo júri de animação antes do envio.", 4, warn=(aj_pct >= 45.0))
    c.add("F04", "fal_f04_anim_nota", "Nota média de animação", f"{anim_nota_med}", ">= 7.5 / 75%", anim_nota_med >= 7.5,
          "Nota média atribuída em `animation_jury_verdicts`.", "Mede evolução visual contínua das composições.", "Refinar presets visuais das composições mais fracas.", 4)
    c.add("F04", "fal_f04_estilos_div", "Estilos visuais distintos usados", f"{n_estilos_un} estilos", ">= 3 estilos", n_estilos_un >= 3,
          "Estilos únicos em `video_style_history`.", "Evita que todos os vídeos fiquem visualmente repetitivos.", "Alternar estilos em `video_style_history` e `skills/`.", 3, warn=(n_estilos_un >= 1))
    c.add("F04", "fal_f04_style_dec", "Decisões de estilo registradas", n_style_dec, ">= 50", n_style_dec >= 50,
          "Justificativas salvas em `style_decisions`.", "Explica por que determinado template/cor foi escolhido para o tema.", "Registrar decisão de estilo em todo vídeo novo.", 3, warn=(n_style_dec >= 1))
    rem_ok = _tem_arq(pasta, "remotion", "video", "frontend", "package.json")
    c.add("F04", "fal_f04_projeto_remotion", "Projeto Remotion / skills visuais presentes", "sim" if rem_ok else "não", "sim", rem_ok,
          "Presença do pacote Remotion / Node ou templates de animação em `~/Falador`.", "Base do motor audiovisual do Falador.", "Versionar composições Remotion e dependências.", 2)
    c.add("F04", "fal_f04_skills_estilo", "Skills de estilos visuais (`.agents/skills`)", "sim" if _tem_arq(pasta, ".agents/skills") else "não", "sim", _tem_arq(pasta, ".agents/skills"),
          "Presença de `.agents/skills` (leega-video, video-design-estilos, etc.).", "Padroniza identidade visual e animações reutilizáveis.", "Manter `.agents/skills` atualizado no repositório.", 3)

    # ---------------- F05: Júri de Vídeos, Conselho & Refinamento (10) ----------------
    ca_pct = round(ca_ok / ca_tot * 100, 1) if ca_tot else 0.0
    ref_pct = round(ref7_ok / ref7_tot * 100, 1) if ref7_tot else 0.0
    c.add("F05", "fal_f05_council_tot", "Auditorias do Conselho de Vídeo", ca_tot, ">= 50", ca_tot >= 50,
          "Total de avaliações em `video_council_audits`.", "Submete todo vídeo a revisão crítica antes de chegar ao operador.", "Rodar conselho auditor em todos os vídeos produzidos.", 2, warn=(ca_tot >= 1))
    c.add("F05", "fal_f05_council_ok", "Taxa de aprovação no Conselho de Vídeo", f"{ca_pct}% ({ca_ok}/{ca_tot})", ">= 70%", ca_pct >= 70.0,
          "Porcentagem de vídeos aprovados pelo Conselho (`video_council_audits`).", "Avalia se a primeira versão dos vídeos já atende ao padrão.", "Executar prescrições antes do segundo render.", 4, warn=(ca_pct >= 45.0))
    c.add("F05", "fal_f05_consensus_med", "Consensus score médio do Conselho", ca_cons_med, ">= 7.5", ca_cons_med >= 7.5,
          "Pontuação média `consensus_score` registrada pelo Conselho.", "Combina percepção didática, roteiro e ritmo visual.", "Calibrar critérios e modelos juízes na Copa.", 4)
    c.add("F05", "fal_f05_dual_tech", "Nota técnica média (`video_dual_evaluations`)", dual_tech_med, ">= 7.5", dual_tech_med >= 7.5,
          "Média de `tech_score` nas avaliações duais (técnica + consenso).", "Captura defeitos objetivos (áudio, cortes, frames) além da estética.", "Corrigir alertas técnicos sinalizados em `eval_json`.", 4)
    c.add("F05", "fal_f05_ref_cycles", "Ciclos de refinamento executados", ref_tot, ">= 50", ref_tot >= 50,
          "Registros em `video_refinement_cycles` corrigindo vídeos reprovados.", "Mostra capacidade real de autocorreção audiovisual.", "Ativar loop de prescrição → re-render quando deficit > 0.", 3, warn=(ref_tot >= 1))
    c.add("F05", "fal_f05_ref_conv", "Conversão dos ciclos de refinamento", f"{ref_pct}% ({ref7_ok}/{ref7_tot} em 7 dias)", ">= 60%", ref_pct >= 60.0,
          "Porcentagem de ciclos em `video_refinement_cycles` que atingiram aprovação.", "Se não convergir, o ciclo gasta GPU sem melhorar o vídeo.", "Melhorar tradução de `prescriptions_json` no roteirista/Remotion.", 4, warn=(ref_pct >= 30.0))
    c.add("F05", "fal_f05_ref_queue", "Fila de refinamento controlada", ref_fila, "<= 150", ref_fila <= 150,
          "Itens acumulados na tabela `video_refinement_queue`.", "Fila gigante indica acúmulo de vídeos sem fechamento.", "Processar ou arquivar itens obsoletos de `video_refinement_queue`.", 3, warn=(ref_fila <= 300))
    c.add("F05", "fal_f05_presc_queue", "Fila de prescrições controlada", presc_fila, "<= 500", presc_fila <= 500,
          "Prescrições em aberto ou histórico na `video_prescriptions_queue`.", "Acompanha o volume de ajustes pendentes por vídeo.", "Limpar ou consolidar prescrições já aplicadas.", 4, warn=(presc_fila <= 2500))
    c.add("F05", "fal_f05_lineage", "Linhagem evolutiva de vídeos", n_lineage_vid, ">= 50", n_lineage_vid >= 50,
          "Registros em `video_evolution_lineage` ligando versões do mesmo vídeo.", "Permite comparar versão v1 vs v2 para saber se melhorou.", "Gravar salto de evolução a cada re-render.", 3)
    c.add("F05", "fal_f05_dossies", "Dossiês de remediação gerados", n_dossies, ">= 10", n_dossies >= 10,
          "Registros em `video_remediation_dossiers` documentando correções difíceis.", "Transforma falhas visuais em aprendizado reutilizável.", "Gerar dossiê quando um vídeo falhar 2+ ciclos.", 4, warn=(n_dossies >= 1))

    # ---------------- F06: Copa, Exames de Modelos & Masterclass (10) ----------------
    je_pct = round(je_ok / je_tot * 100, 1) if je_tot else 0.0
    jv_pct = round(jv7_ok / jv7_tot * 100, 1) if jv7_tot else 0.0
    mc_pct = round(mc_ok / mc_tot * 100, 1) if mc_tot else 0.0
    c.add("F06", "fal_f06_copa_mod", "Módulo oficial da Copa (`core/copa.py`)", "sim" if _tem_arq(pasta, "core/copa.py") else "não", "sim", _tem_arq(pasta, "core/copa.py"),
          "Implementa a regra de juiz único e uma prova por cargo (`AGENTS.md`).", "Garante competição limpa entre modelos sem viés nem múltiplas provas.", "Manter regras da Copa centralizadas em `core/copa.py`.", 2)
    c.add("F06", "fal_f06_jury_exams", "Provas de juízes realizadas (`jury_exams`)", f"{je_tot} ({je_pct}% ok)", ">= 10", je_tot >= 10,
          "Exames que medem se um modelo distingue vídeos bons de ruins (`gap`).", "Juiz fraco aprova vídeo ruim ou reprova vídeo bom.", "Executar `jury_exams` para todo candidato a juiz.", 3, warn=(je_tot >= 1))
    c.add("F06", "fal_f06_verdicts_acc", "Acurácia histórica dos juízes (`judge_verdicts_ledger`)", f"{jv_pct}% ({jv7_ok}/{jv7_tot} em 7 dias)", ">= 75%", jv_pct >= 75.0,
          "Taxa de acertos `is_correct` nos casos de gabarito.", "Mede objetivamente a confiabilidade do júri automático.", "Despromover modelos com acurácia baixa na Copa.", 4, warn=(jv_pct >= 55.0))
    c.add("F06", "fal_f06_ds_matches", "Partidas da Copa de modelos (`ds_tournament_matches`)", n_copa, ">= 10", n_copa >= 10,
          "Confrontos diretos disputados na tabela `ds_tournament_matches`.", "Mantém o ranking de modelos sempre atualizado com dados reais.", "Rodar rodadas da Copa para cargos pendentes.", 3, warn=(n_copa >= 1))
    c.add("F06", "fal_f06_judge_tourn", "Torneios de juízes (`judge_tournament_results`)", n_jtourn, ">= 10", n_jtourn >= 10,
          "Resultados consolidados de torneios entre juízes.", "Define qual modelo assume a presidência do Conselho.", "Rodar torneio quando houver modelo candidato novo.", 3)
    c.add("F06", "fal_f06_masterclass", "Provas Masterclass aplicadas", f"{mc_tot} ({mc_pct}% pass)", ">= 5", mc_tot >= 5,
          "Avaliações de 6 questões didáticas e prosódia (`masterclass_exam_runs`).", "Mede capacidade pedagógica real (paráfrase, didática e prosódia 30y).", "Executar Masterclass nos principais modelos locais.", 3, warn=(mc_tot >= 1))
    c.add("F06", "fal_f06_admission", "Exames de admissão de modelos", adm_tot, ">= 5", adm_tot >= 5,
          "Avaliações em `model_admission_exams` antes de entrar em produção.", "Barra modelos incapazes antes que estraguem roteiros reais.", "Submeter todo modelo novo ao exame de admissão.", 3, warn=(adm_tot >= 1))
    c.add("F06", "fal_f06_leaderboard", "Leaderboard de modelos populado", n_leader, ">= 5", n_leader >= 5,
          "Ranking vivo em `llm_leaderboard` por categoria.", "Permite escolha automática baseada em histórico de vídeos.", "Atualizar `llm_leaderboard` ao fim de cada torneio/produção.", 2)
    c.add("F06", "fal_f06_catalogo_mod", "Catálogo local de modelos + demos", f"{n_cat_mod} modelos", ">= 5", n_cat_mod >= 5,
          "Quantidade de entradas em `ollama_model_catalog`.", "Documenta capacidade e aptidão de cada tag no Falador.", "Sincronizar `ollama_model_catalog` com os modelos ativos.", 2)
    c.add("F06", "fal_f06_jury_aprov_rate", "Taxa de modelos aprovados como juiz", f"{je_pct}%", ">= 20%", je_tot > 0 and je_pct >= 20.0,
          "Porcentagem dos modelos testados que atingiram nota mínima de juiz.", "Indica que há opções reservas além de um único modelo titular.", "Ajustar calibração e temperatura das provas de juiz.", 4, warn=(je_ok >= 1))

    # ---------------- F07: Catálogo de Vídeos, Entregas & Sustentabilidade (10) ----------------
    del_pct = round(del_ok / del_tot * 100, 1) if del_tot else 0.0
    c.add("F07", "fal_f07_catalog_tot", "Vídeos finalizados no catálogo", prod_tot, ">= 50", prod_tot >= 50,
          "Total de vídeos catalogados em `produced_videos_catalog`.", "Representa entrega de valor real construída pelo Falador.", "Garantir registro de todo render aprovado no catálogo.", 2, warn=(prod_tot >= 1))
    c.add("F07", "fal_f07_catalog_score", "Qualidade média do catálogo (`consensus_score`)", prod_cons, ">= 7.5", prod_cons >= 7.5,
          "Nota média de consenso entre os vídeos produzidos.", "Garante que os vídeos entregues mantêm padrão alto.", "Elevar régua mínima antes de catalogar como pronto.", 4)
    c.add("F07", "fal_f07_catalog_dur", "Duração média dos vídeos produzidos", f"{prod_dur}s", "30s – 600s", 30.0 <= prod_dur <= 600.0,
          "Duração média `duration_s` em `produced_videos_catalog`.", "Vídeos fora da faixa indicam cortes quebrados ou aulas extensas demais.", "Validar duração final antes da entrega.", 3)
    c.add("F07", "fal_f07_deliveries", "Entregas registradas (`video_deliveries`)", del_tot, ">= 30", del_tot >= 30,
          "Total de envios concluídos para WhatsApp/Telegram.", "Fecha o ciclo de ponta a ponta até o usuário final.", "Registrar todo envio em `video_deliveries`.", 2, warn=(del_tot >= 1))
    c.add("F07", "fal_f07_deliver_rate", "Taxa de sucesso nas entregas de vídeo", f"{del_pct}% ({del_ok}/{del_tot})", ">= 85%", del_pct >= 85.0,
          "Porcentagem de entregas em `video_deliveries` sem falha.", "Entrega falhada desperdiça toda a produção anterior.", "Tratar retries e verificar limite de MB do WhatsApp/Telegram.", 4, warn=(del_pct >= 60.0))
    c.add("F07", "fal_f07_canais_entrega", "Canais de entrega ativos (WA/Telegram)", f"{canais_del} canal(is)", ">= 1", canais_del >= 1,
          "Canais distintos usados em `video_deliveries`.", "Permite redundância e envio no canal preferido.", "Manter WhatsApp/Telegram configurados e testados.", 2)
    c.add("F07", "fal_f07_prod_runs", "Corridas instrumentadas (`video_production_runs`)", n_prod_runs, ">= 50", n_prod_runs >= 50,
          "Total de execuções completas com custo/tempo/hardware medidos.", "Dá visibilidade financeira e energética da fábrica de vídeos.", "Registrar toda produção em `video_production_runs`.", 3)
    c.add("F07", "fal_f07_custo_brl", "Custo médio por vídeo em BRL", f"R$ {custo_med}", "<= R$ 1.00", n_prod_runs > 0 and custo_med <= 1.0,
          "Custo energético/computacional médio `cost_brl` por vídeo.", "Confirma eficiência econômica rodando localmente no Mac Mini.", "Manter modelos locais até 14B evitando retrabalho.", 3)
    c.add("F07", "fal_f07_energia_kwh", "Consumo médio por vídeo (kWh)", f"{kwh_med} kWh", "<= 0.50 kWh", n_prod_runs > 0 and kwh_med <= 0.5,
          "Energia média consumida por corrida completa de produção.", "Monitora eficiência térmica e elétrica do Mac Mini.", "Evitar loops de re-render sem prescrição objetiva.", 4)
    c.add("F07", "fal_f07_ui_events", "Telemetria de uso do painel (`ui_usage_events`)", n_ui_ev, ">= 10", n_ui_ev >= 10,
          "Eventos reais de interação registrados pela interface do Falador.", "Mostra que o painel `:8051` está sendo usado e monitorado.", "Manter coleta de eventos essenciais na UI.", 3)

    # ---------------- F08: Pipeline, Fila Única de IA & Agentes Internos (10) ----------------
    pip_pct = round(pip_ok / pip_tot * 100, 1) if pip_tot else 0.0
    lr_pct = round(lr7_ok / lr7_tot * 100, 1) if lr7_tot else 0.0
    c.add("F08", "fal_f08_pipe_runs", "Execuções de pipeline (`pipeline_runs`)", pip_tot, ">= 50", pip_tot >= 50,
          "Total de corridas orquestradas pelo pipeline do Falador.", "Garante controle por etapa com heartbeat e retry.", "Orquestrar toda produção via `pipeline_runs`.", 2)
    c.add("F08", "fal_f08_pipe_ok", "Taxa de conclusão do pipeline", f"{pip_pct}% ({pip_ok}/{pip_tot})", ">= 75%", pip_pct >= 75.0,
          "Porcentagem de `pipeline_runs` que chegam até o fim sem falha.", "Mostra estabilidade do orquestrador de ponta a ponta.", "Analisar etapas que mais travam em `pipeline_events`.", 4, warn=(pip_pct >= 50.0))
    c.add("F08", "fal_f08_stage_state", "Estados por etapa rastreados", n_pip_st, ">= 100", n_pip_st >= 100,
          "Registros em `pipeline_stage_state` retomáveis após queda.", "Permite continuar do ponto onde parou sem recomeçar do zero.", "Persistir saída de cada etapa em `pipeline_stage_state`.", 3)
    c.add("F08", "fal_f08_pipe_events", "Trilha de eventos do pipeline", n_pip_ev, ">= 100", n_pip_ev >= 100,
          "Eventos cronológicos em `pipeline_events`.", "Facilita diagnóstico cirúrgico de gargalos e erros.", "Registrar início/fim e erros em `pipeline_events`.", 2)
    c.add("F08", "fal_f08_llm_req_ok", "Taxa de sucesso em `llm_requests`", f"{lr_pct}% ({lr7_ok}/{lr7_tot} em 7 dias)", ">= 80%", lr_pct >= 80.0,
          "Chamadas LLM concluídas com sucesso dentro do histórico do Falador.", "Altas falhas indicam timeout, modelo inadequado ou troca de RAM.", "Ajustar timeouts e respeitar Fila Única do Gateway.", 4, warn=(lr_pct >= 60.0))
    c.add("F08", "fal_f08_llm_lat", "Latência média por chamada LLM no Falador", f"{lr_lat_med}s", "<= 90s", lr_tot > 0 and lr_lat_med <= 90.0,
          "Duração média `actual_seconds` registrada em `llm_requests`.", "Chamadas rápidas evitam gargalo na fila compartilhada de 16 GB.", "Preferir modelos 3B–9B para tarefas de triagem/reparo.", 4, warn=(lr_lat_med <= 180.0))
    c.add("F08", "fal_f08_agentes_cat", "Agentes LLM catalogados (`llm_agents`)", n_agents_db, ">= 5", n_agents_db >= 5,
          "Agentes internos cadastrados em `llm_agents` + `agent_model_access_registry` (" + str(n_access_reg) + ").", "Permite ligar toda chamada LLM a um `caller_id` rastreável.", "Cadastrar todo novo agente em `llm_agents`.", 2)
    fila_of = _tem_arq(pasta, "core/queue_agent.py") and _tem_arq(pasta, "backend/gateway_queue_client.py") and not repo["chama_ollama_direto"]
    c.add("F08", "fal_f08_fila_gateway", "IA exclusiva pela Fila do Gateway", "sim" if fila_of else "revisar", "sim", fila_of,
          "Confirma presença de `core/queue_agent.py` + `backend/gateway_queue_client.py` sem chamar 11434 direto.", "Lei inegociável para proteger os 16 GB de RAM do Mac Mini.", "Rotear 100% das chamadas por `backend/gateway_queue_client.py`.", 2)
    c.add("F08", "fal_f08_gw_ai_24h", "Sucesso do Falador na Fila Gateway (24h)", f"{ctx['taxa_ai_24']}%", ">= 85%", ctx["taxa_ai_24"] >= 85.0,
          "Taxa de sucesso em `ai_tasks` para `app='falador'` nas últimas 24h.", "Mede a integração ao vivo entre o Falador e o Gateway `:3050`.", "Verificar payloads/timeouts enviados ao Gateway.", 4, warn=(ctx["taxa_ai_24"] >= 70.0))
    c.add("F08", "fal_f08_gw_presas", "Zero tarefas do Falador presas no Gateway", ctx["presas_ai"], "= 0", ctx["presas_ai"] == 0,
          "Tarefas em running/queued do Falador travadas há >20 min.", "Evita bloquear outros Semideuses na Fila Única.", "Acionar Cérbero para destravar tarefas presas.", 3)

    # ---------------- F09: Governança de Dados, Grafo & Memória (10) ----------------
    c.add("F09", "fal_f09_gov_cat", "Catálogo interno de tabelas (`governance_table_catalog`)", n_gov_tabs, ">= 20", n_gov_tabs >= 20,
          "Tabelas documentadas no catálogo interno de governança do Falador.", "Garante inventário completo junto ao OpenMetadata.", "Sincronizar catálogo sempre que criar tabela nova.", 3, warn=(n_gov_tabs >= 1))
    c.add("F09", "fal_f09_gov_lin", "Linhagem registrada (`governance_lineage_registry`)", n_gov_lin, ">= 20", n_gov_lin >= 20,
          "Mapeamento de origem→destino entre tabelas e artefatos.", "Explica de onde veio cada dado exibido no vídeo.", "Registrar novas pipelines em `governance_lineage_registry`.", 3, warn=(n_gov_lin >= 1))
    c.add("F09", "fal_f09_gov_iss", "Pendências de compliance em `governance_compliance_issues`", n_gov_iss, "= 0", n_gov_iss == 0,
          "Desvios de governança registrados internamente no banco.", "Sinaliza tabelas sem FK, sem PK ou sem catálogo.", "Sanear e fechar issues listadas em `governance_compliance_issues`.", 4, warn=(n_gov_iss <= 100))
    c.add("F09", "fal_f09_gov_act", "Ações automáticas de governança", n_gov_act, ">= 100", n_gov_act >= 100,
          "Trilha de ações de governança executadas (`governance_agent_actions`).", "Audita ajustes e correções automáticas no banco.", "Manter registro de ações de governança ativo.", 3)
    c.add("F09", "fal_f09_kg", "Grafo de conhecimento (nós + arestas)", f"{n_kg_nodes} nós / {n_kg_edges} arestas", ">= 50 nós", n_kg_nodes >= 50 and n_kg_edges >= 50,
          "Conceitos e relações extraídos dos documentos em `knowledge_graph_*`.", "Enriquece contexto dos roteiros com ligações entre aulas/temas.", "Rodar extração de entidades e arestas nos documentos novos.", 3)
    c.add("F09", "fal_f09_learning", "Base de aprendizado (`learning_ledger` + `injections`)", n_learn, ">= 20", n_learn >= 20,
          "Lições aprendidas e injetadas de volta nos prompts.", "Faz o Falador melhorar automaticamente a qualidade vídeo após vídeo.", "Registrar lições de pós-mortems e revisões.", 3)
    b_score = float(b_info.get("score_pct") or 0.0)
    b_sem_pk = len(b_info.get("sem_chave_primaria") or [])
    b_orfaos = int(b_info.get("orfaos_total") or 0)
    c.add("F09", "fal_f09_demeter_score", "Saúde do `falador_db` na Deméter", f"{b_score}%", ">= 80%", b_score >= 80.0,
          "Nota composta do banco na auditoria Deméter/DBA.", "Consolida PKs, FKs, órfãos, cache hit, backup e diagrama.", "Corrigir itens apontados na aba 🗄️ Bancos para `falador_db`.", 3, warn=(b_score >= 60.0))
    c.add("F09", "fal_f09_zero_sem_pk", "Zero tabelas sem chave primária em `falador_db`", b_sem_pk, "= 0", bool(b_info) and b_sem_pk == 0,
          "Garante PRIMARY KEY em todas as 78 tabelas de `falador_db`.", "Tabela sem PK quebra replicação e integridade referencial.", "Adicionar chave primária na tabela pendente de `falador_db`.", 3)
    c.add("F09", "fal_f09_zero_orfaos", "Zero registros órfãos em `falador_db`", b_orfaos, "= 0", bool(b_info) and b_orfaos == 0,
          "Registros filhos sem pai correspondente em `itens`/`modelos`/`llm_agents`.", "Impede joins inconsistentes e violações de FK.", "Rodar `dba.ensaiar()` com saneamento de pais em `falador_db`.", 4)
    c.add("F09", "fal_f09_backups", "Backups internos + Drive conferidos", f"{'OK' if bkp_app.get('conferido') else 'pendente'} ({bkp_fal_ok} runs)", "Drive OK", bool(bkp_app.get("conferido")) and (bkp_glob.get("idade_h") is not None and float(bkp_glob.get("idade_h")) <= 36.0),
          "Backup diário de `falador_db` conferido no Drive (`pg_restore --list`) + `backup_runs`.", "Garante recuperação total dos vídeos, roteiros e votações.", "Validar dump diário no Drive na aba 🗄️ Bancos.", 2)

    # ---------------- F10: Saúde `:8051`, Deploy Seguro & Autonomia Orfeu (10) ----------------
    p8051 = porta_aberta(8051)
    t8051 = talos_apps.desligado("com.flose.falador")
    lbl_ok = bool((jobs_map.get("com.flose.falador") or {}).get("pid"))
    c.add("F10", "fal_f10_porta_8051", "Painel Falador `:8051` online", "desligado pelo Talos" if t8051 else "online" if (p8051 or lbl_ok or ctx["procs_online"] >= 1) else "offline", "online", t8051 or p8051 or lbl_ok or ctx["procs_online"] >= 1,
          "Verifica se o servidor FastAPI/Painel do Falador está no ar na porta 8051.", "Mantém interface web, métricas e webhooks do Falador operacionais.", "Subir `launchctl kickstart gui/$(id -u)/com.flose.falador`.", 1)
    c.add("F10", "fal_f10_ops_alerts", "Alertas operacionais em aberto (`ops_alerts`)", alerts_ab, "= 0", alerts_ab == 0,
          "Incidentes ativos sem `resolved_at` na tabela `ops_alerts`.", "Alertas antigos sem fechamento mascaram falhas reais.", "Tratar alertas pendentes e preencher `resolved_at`.", 4, warn=(alerts_ab <= 15))
    c.add("F10", "fal_f10_system_bugs", "Bugs sistêmicos abertos (`system_bugs`)", bugs_ab, "= 0", bugs_ab == 0,
          "Bugs registrados em `system_bugs` ainda não resolvidos.", "Acúmulo de bugs gera quedas repetidas de produção.", "Abrir cards SDD via Orfeu e corrigir na Esteira.", 4, warn=(bugs_ab <= 5))
    ha_pct = round(ha_ok / ha_tot * 100, 1) if ha_tot else 100.0
    c.add("F10", "fal_f10_health_audits", "Auditorias de saúde aprovadas (`health_audits`)", f"{ha_pct}% ({ha_ok}/{ha_tot})", ">= 80%", ha_pct >= 80.0,
          "Verificações `all_passed` do próprio auto-diagnóstico do Falador.", "Mede estabilidade contínua dos subsistemas internos.", "Investigar checks falhando em `health_audits`.", 3, warn=(ha_pct >= 50.0))
    dep_seg = _tem_arq(pasta, "scripts/deploy_no_intervalo.sh")
    c.add("F10", "fal_f10_deploy_intervalo", "Deploy seguro no intervalo (`deploy_no_intervalo.sh`)", "sim" if dep_seg else "não", "sim", dep_seg,
          "Script que só reinicia `:8051` fora de renderização e prova da Copa.", "Atende à lei do Falador contra derrubar vídeos no meio.", "Usar sempre `scripts/deploy_no_intervalo.sh` nos deploys.", 2)
    c.add("F10", "fal_f10_tests_suite", "Suíte pytest + `conftest.py` blindado", f"{repo['test_files']} arquivo(s)", ">= 5 + conftest", repo["test_files"] >= 5 and repo["tem_conftest"],
          "Cobertura de testes em `tests/` com `conftest.py` bloqueando Ollama/bancos reais.", "Impede testes de apagarem ou baixarem modelos no Ollama real.", "Manter testes cobrindo todo comportamento novo.", 2)
    c.add("F10", "fal_f10_odisseu_sdd", "Qualidade SDD no Odisseu (`KAN-122`)", f"{ctx['od_nota_med']}/100 ({ctx['od_pct']}% ok)", ">= 85", ctx["od_nota_med"] >= 85.0 and ctx["od_del"] == 0,
          "Nota dos cards do Falador auditados pelo Odisseu e zero travados.", "Garante cards executáveis na Esteira SDLC.", "Especificar cards via Orfeu no formato SDD completo.", 4, warn=(ctx["od_nota_med"] >= 70.0))
    seg_ok = (not repo["segredo_hardcoded"]) and (not repo["env_rastreado_git"]) and (not repo["bind_publico"]) and ctx["eg_del"] == 0
    c.add("F10", "fal_f10_seguranca", "Segurança DevSecOps (`127.0.0.1`, `.env`, Égide)", "limpo" if seg_ok else "revisar", "limpo", seg_ok,
          "Ausência de segredos hardcoded, `.env` fora do Git, bind local e zero vulns na Égide.", "Protege chaves de API, banco e Telegram/WhatsApp.", "Corrigir qualquer alerta da 🛡️ Égide e usar `.env`.", 2)
    c.add("F10", "fal_f10_semideus_ativo", "Orfeu embutido (`/semideus`) + saúde sem erros", f"{'sim' if repo['tem_semideus_code'] else 'não'} · {saude_s.get('erros_ativos', 0)} erro(s)", "ativo + 0 erro", repo["tem_semideus_code"] and int(saude_s.get("erros_ativos") or 0) == 0,
          "Orfeu conectado na UI do Falador e zero erros ativos reportados.", "Permite pedir vídeos/melhorias e tratar falhas direto no app.", "Expor `/semideus` e zerar alertas ativos.", 3)
    nota_slos = float(slos_s.get("nota_slos_pct") if slos_s.get("nota_slos_pct") is not None else 100.0)
    c.add("F10", "fal_f10_autonomia_orfeu", "Autonomia N1, SLOs e Playbook de Orfeu", f"N1 {ctx['taxa_n1']}% · SLOs {nota_slos}%", ">= 80% SLOs", nota_slos >= 80.0 and ctx["del_crit"] == 0 and not ctx["arma_semi"].get("em_quarentena"),
          "Combina SLOs de Orfeu, zero delegações críticas N2 e arma saudável do Prometeu.", "Mede capacidade do Falador se curar sem depender do N2.", "Resolver delegações críticas abertas e manter playbook ativo.", 4, warn=(nota_slos >= 50.0))

    return fechar_resultado("falador", DIMENSOES_FALADOR, c.itens, ctx, persistir=persistir)
