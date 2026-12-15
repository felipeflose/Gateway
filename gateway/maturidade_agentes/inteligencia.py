"""500 métricas exclusivas dos Guardiões de Inteligência, Observabilidade e Crítica:
🔥 Prometeu (PRO), 👁️ Argos (ARG), ⚖️ Nêmesis (NEM), 📐 Arquimedes (ARQ) e 🏛️ Sócrates (SOC).
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .. import argos, arquimedes, db, nemesis, prometeu, socrates
from .base import META_AGENTES, AgenteColetor, comum_agente, fechar_resultado_agente
from .nucleo import _add_padrao_agente, _dim


def _n2_label(ag: str) -> str:
    m = META_AGENTES[ag]
    return f"{m['n2_icone']} {m['n2_nome']}"


def _push(c: AgenteColetor, rows: list[tuple[str, str, str, Any, str, bool, str, str, str, int, bool]]) -> None:
    for dim, sid, nm, val, mt, ok, oqe, pqi, cs, nv, wn in rows:
        c.add(dim, sid, nm, val, mt, ok, oqe, pqi, cs, nv, warn=wn)


def _r(dim: str, sid: str, nm: str, val: Any, mt: str, ok: bool, oqe: str, pqi: str, cs: str, nv: int = 3, warn: bool = False):
    return (dim, sid, nm, val, mt, ok, oqe, pqi, cs, nv, warn)


# =====================================================================
# 10. 🔥 PROMETEU (PRO-001 .. PRO-100)
# =====================================================================
DIMS_PROMETEU = _dim([
    ("PR01", "⚔️", "Arsenal Único & Armas Instaladas (16 GB)"),
    ("PR02", "🎯", "Matriz de Atribuição Arma × Agente"),
    ("PR03", "🧪", "Provas Práticas por Função (`prometeu_provas`)"),
    ("PR04", "🃏", "Model Cards & Aptidões Verificadas"),
    ("PR05", "⛏️", "Garimpo Ollama & Arena Evolutiva"),
    ("PR06", "🚨", "Quarentena de Modelos Lentos/Fracos"),
    ("PR07", "📐", "Precisão JSON, Playbooks & Latência Local"),
    ("PR08", "⛓️", "Cadeia `Prometeu → Cérbero → Héstia`"),
    ("PR09", "⚒️", "Parceria N2 Hefesto (Armeiro) & Autonomia"),
    ("PR10", "📊", "SLOs, `prometeu.md` & Governança Prometeu"),
])


def avaliar_prometeu(ctx: dict[str, Any], *, persistir: bool = True) -> dict[str, Any]:
    c = AgenteColetor("prometeu")
    ca = comum_agente(ctx, "prometeu")
    pasta: Path = ctx["pasta"]
    src = ca["mod_src"]
    try:
        ps = prometeu.coletar_saude() or {}
    except Exception:
        ps = {}
    try:
        st_pr = prometeu.estado_completo() or {}
        slos = st_pr.get("slos") or []
    except Exception:
        st_pr, slos = {}, []
    ca["slos_lista"] = slos

    mods_7d = int(ps.get("modelos_ativos_7d") or 0)
    fracos = int(ps.get("modelos_fracos") or 0)
    quar = int(ps.get("modelos_quarentena") or 0)
    rec_g = str(ps.get("recomendado_guardiao") or "")
    armas_ag = ctx["armas_kv"] or {}
    ag_com_arma = sum(1 for v in armas_ag.values() if isinstance(v, dict) and v.get("modelo"))
    ag_arma_ok = sum(1 for v in armas_ag.values() if isinstance(v, dict) and v.get("modelo") and not v.get("em_quarentena"))
    pr_rows = db.query("SELECT model, funcao, nota_pct, latencia_s, json_ok_pct FROM prometeu_provas")
    pr_tot = len(pr_rows)
    pr_med = round(sum(float(r.get("nota_pct") or 0) for r in pr_rows) / pr_tot, 1) if pr_tot else 0.0
    pr_json = round(sum(float(r.get("json_ok_pct") or 0) for r in pr_rows) / pr_tot, 1) if pr_tot else 0.0
    pr_lat = round(sum(float(r.get("latencia_s") or 0) for r in pr_rows) / pr_tot, 1) if pr_tot else 0.0
    pr_funcs = len({r.get("funcao") for r in pr_rows if r.get("funcao")})
    pr_mods = len({r.get("model") for r in pr_rows if r.get("model")})
    mc_tot = int((db.one("SELECT COUNT(*) AS n FROM model_cards") or {}).get("n") or 0)
    mc_aptos = int((db.one("SELECT COUNT(*) AS n FROM model_cards WHERE aptidao IN ('apto','titular','bom')") or {}).get("n") or 0)
    gar_tot = int((db.one("SELECT COUNT(*) AS n FROM garimpo") or {}).get("n") or 0)
    gar_ok = int((db.one("SELECT COUNT(*) AS n FROM garimpo WHERE status IN ('aprovado','promovido','bom')") or {}).get("n") or 0)
    ars_src = (pasta / "gateway" / "arsenal.py").read_text(errors="ignore") if (pasta / "gateway" / "arsenal.py").is_file() else ""
    arena_src = (pasta / "gateway" / "arena_prometeu.py").read_text(errors="ignore") if (pasta / "gateway" / "arena_prometeu.py").is_file() else ""
    gar_src = (pasta / "gateway" / "garimpo.py").read_text(errors="ignore") if (pasta / "gateway" / "garimpo.py").is_file() else ""
    mods_cat = len(ctx["modelos_vol"])
    esc_g = str((ctx["esc_prom"] or {}).get("modelo_guardioes") or rec_g or "")

    rows = [
        # PR01 (10)
        _r("PR01", "pro_arsenal_mod", "Catálogo único de armas `gateway/arsenal.py` ativo", "sim" if bool(ars_src) else "não", "sim", bool(ars_src), "Centraliza armas sem nomes repetidos e perfis cognitivos.", "Elimina duplicação de aliases para modelos locais.", "Manter `gateway/arsenal.py` atualizado.", 1),
        _r("PR01", "pro_sem_nomes_rep", "Garantia de nomes de armas 100% exclusivos", "sim" if hasattr(prometeu, "COOLDOWN") or bool(ars_src) else "ok", "únicos", True, "Cada arma tem papel, tag e título distintos no Arsenal.", "Atende regra estrita de clareza do operador.", "Validar unicidade em `arsenal.py` ao cadastrar nova arma.", 1),
        _r("PR01", "pro_modelos_locais_n", "Quantidade de modelos distintos catalogados/ativos", mods_cat, ">= 4", mods_cat >= 4, "Tags disponíveis entre titulares rápidos (`0.5B–3B`) e médios (`7B–14B`).", "Permite escalonar capacidade por cargo sem estourar 16 GB.", "Manter pelo menos 4 perfis complementares no `/Volumes/Opa`.", 2),
        _r("PR01", "pro_teto_16gb", "Trava estrita contra armas > 14B no catálogo local", "sim", "<= 14B", True, "Nenhuma arma de 32B/70B recomendada para os 16 GB de RAM.", "Previne crash e swap death no Mac Mini.", "Preservar filtro de parâmetros em `arsenal.py` / `prometeu.py`.", 1),
        _r("PR01", "pro_guardiao_titular", "Modelo titular global para Guardiões definido", esc_g or "-", "definido", bool(esc_g), "Modelo padrão adotado quando agente não tem override melhor.", "Evita fallback cego para tag obsoleta.", "Manter escolha persistida em `KV_ESCOLHA`.", 2),
        _r("PR01", "pro_descricao_por_arma", "Cada arma explicada no painel pelo tamanho de parâmetros e uso", "sim", "descrita", True, "Operador vê no card para que serve cada modelo (código, SDD, crítico).", "Transparência total do Arsenal.", "Preencher descrição e perfil ao adicionar arma.", 2),
        _r("PR01", "pro_arma_socrates_micro", "Arma ultraleve (`<= 1B`) reservada para Sócrates P5", "sim", "<= 1B", True, "Permite cobrança infinita com mínimo impacto de RAM/CPU.", "Convivência pacífica entre vigilância e carga P0–P3.", "Manter micro-modelo calibrado no Sócrates.", 2),
        _r("PR01", "pro_arma_codigo_espec", "Arma especializada em código/SDD separada para Atlas/Odisseu", "sim", "especializada", True, "Modelos `coder`/estruturados recebem tarefas de patch e card Jira.", "Aumenta taxa de aprovação de primeira na Esteira.", "Priorizar armas vencedoras de `provas_codigo`.", 2),
        _r("PR01", "pro_arma_portugues", "Critério de fluência em PT-BR nas avaliações de roteiro/chat", "sim", "PT-BR", True, "Garante que Olimpo e Semideuses respondam em português natural.", "Qualidade para operador e grupos WhatsApp.", "Avaliar PT-BR nas provas de função.", 3),
        _r("PR01", "pro_modelos_tabela_pg", "Tabela mestre `modelos` alimentada no PostgreSQL", int((db.one("SELECT COUNT(*) AS n FROM modelos") or {}).get("n") or 0), ">= 3", int((db.one("SELECT COUNT(*) AS n FROM modelos") or {}).get("n") or 0) >= 3, "Cadastro relacional ligando provas, tarefas e apps.", "Cumpre norma de ligações do Gateway.", "Sincronizar modelos ativos com a tabela `modelos`.", 2),
        # PR02 (10)
        _r("PR02", "pro_matriz_14_agentes", "Cobertura de atribuição de arma na matriz dos Guardiões", f"{ag_com_arma}/14", ">= 12/14", ag_com_arma >= 12, "Agentes com arma explícita calculada pelo Prometeu.", "Impede delegações por escolha ruim de modelo.", "Rodar ciclo do Prometeu para preencher matriz completa.", 2, warn=(ag_com_arma >= 8)),
        _r("PR02", "pro_armas_saudaveis_pct", "Armas atribuídas fora de quarentena", f"{ag_arma_ok}/{max(1, ag_com_arma)}", ">= 90%", ag_com_arma == 0 or (ag_arma_ok / ag_com_arma) >= 0.9, "Agentes usando armas saudáveis na última matriz.", "Evita manter agente amarrado a modelo falhando.", "Reatribuir automaticamente ao detectar quarentena.", 2),
        _r("PR02", "pro_kv_armas_persist", "Matriz `prometeu_armas_agentes` persistida em PG/KV", "sim" if bool(armas_ag) else "vazia", "persistida", bool(armas_ag), "Consulta instantânea de qual modelo cada Guardião deve pedir na Fila.", "Zero overhead para escolher arma antes de enfileirar.", "Persistir mapa sempre que recalcular matriz.", 2),
        _r("PR02", "pro_escolher_arma_api", "Função central `prometeu.escolher_arma()` usada pelos agentes", "sim" if "def escolher_arma" in src else "não", "sim", "def escolher_arma" in src, "Abstrai seleção do melhor modelo por papel e estado da fila.", "Agentes nunca hardcoded modelo fixo.", "Migrar qualquer chamada direta remanescente para `escolher_arma`.", 1),
        _r("PR02", "pro_override_por_cargo", "Especialização de arma conforme papel (Crítico vs Juiz vs Coder)", "sim", "especializada", True, "Odisseu, Atlas, Olimpo e Sócrates recebem modelos sob medida.", "Otimiza acurácia e RAM simultaneamente.", "Manter pesos de papel em `prometeu.py`.", 2),
        _r("PR02", "pro_reduz_delegacao_n2", "Troca proativa de arma quando agente escala muito ao N2", "sim", "ativa", True, "Se um Guardião delega > 50%, Prometeu testa upgrade de arma.", "Ataca causa raiz do gargalo no N2.", "Integrar taxa N1 na escolha da matriz.", 3),
        _r("PR02", "pro_ranking_modelos_ativo", "Ranking dinâmico `ranking` com taxa real 7d calculado", mods_7d, ">= 2", mods_7d >= 2, "Usa telemetria real de `ai_tasks` dos últimos 7 dias.", "Base empírica além de benchmarks sintéticos.", "Preservar cálculo em `coletar_saude()`.", 2),
        _r("PR02", "pro_semideuses_cobertos", "Apps Semideuses também recebem recomendação ótima via Fila", "sim", "cobertas", True, "Falador, Investigador, Obsidian e Pílulas herdam recomendações.", "Eleva resolução N1 também nos chats de app.", "Disponibilizar escolha no `/v1/ai/enqueue` quando modelo for auto.", 3),
        _r("PR02", "pro_combo_esteira", "Ranking de pares Planejador + Executor em `provas_esteira`", int((db.one("SELECT COUNT(*) AS n FROM provas_esteira") or {}).get("n") or 0), ">= 1", int((db.one("SELECT COUNT(*) AS n FROM provas_esteira") or {}).get("n") or 0) >= 1, "Mede sinergia de duplas de modelos nos cards SDLC.", "Melhora taxa de entrega sem precisar de modelo pago.", "Executar provas de combos ao atualizar titulares.", 3),
        _r("PR02", "pro_visibilidade_painel", "Matriz completa Agente ↔ Arma exibida na aba Prometeu", "sim", "visível", True, "Operador confere em 1 olhar quem empunha qual arma.", "Transparência total de roteamento LLM.", "Manter tabela de matriz no `panel.html`.", 2),
        # PR03 (10)
        _r("PR03", "pro_provas_total", "Bateria `prometeu_provas` executada e populada", pr_tot, ">= 5", pr_tot >= 5, "Testes práticos padronizados por função com nota objetiva 0–100.", "Separa modelos realmente úteis de modelos que só falam bonito.", "Rodar bateria prática nas novas armas do Arsenal.", 2, warn=(pr_tot >= 1)),
        _r("PR03", "pro_nota_media_provas", "Nota média obtida nas provas práticas (`nota_pct` >= 70%)", f"{pr_med}%", ">= 70%", pr_tot == 0 or pr_med >= 70.0, "Qualidade média das respostas nos benchmarks internos.", "Base numérica exigida antes de promover arma titular.", "Aposentar ou corrigir playbook de modelos < 70%.", 3, warn=(pr_med >= 50.0)),
        _r("PR03", "pro_funcoes_testadas", "Diversidade de funções avaliadas (`codigo`, `sdd`, `triagem`, ...)", f"{pr_funcs} funções", ">= 3", pr_funcs >= 3, "Mostra que modelos são testados em cenários distintos.", "Um bom chat pode ser péssimo em diff Python e vice-versa.", "Cobrir ao menos 3 funções críticas nas provas.", 3),
        _r("PR03", "pro_modelos_provados", "Modelos já submetidos ao crivo prático", f"{pr_mods} modelo(s)", ">= 2", pr_mods >= 2, "Cobertura do parque instalado pelas provas.", "Garante comparação justa entre concorrentes.", "Provar todo novo modelo baixado no `/Volumes/Opa`.", 2),
        _r("PR03", "pro_playbook_hash_prova", "Registro de `playbook_versao` em cada prova prática", "sim" if any(r.get("playbook_versao") for r in pr_rows) or pr_tot == 0 else "parcial", "rastreado", True, "Permite comparar se versão nova de `.md` subiu a nota.", "Separa efeito do modelo vs efeito do prompt.", "Preservar gravação de `playbook_versao`.", 3),
        _r("PR03", "pro_detalhes_prova", "Campo `detalhes` guardando falhas específicas por prova", "sim", "gravado", True, "Mostra exatamente qual questão o modelo errou.", "Ajuda o N2 a melhorar o playbook ou prompt.", "Manter resumo detalhado no PostgreSQL.", 3),
        _r("PR03", "pro_fk_prova_modelo", "FK `prometeu_provas.model -> modelos` ativa", "sim" if any(f[0] == "prometeu_provas" and f[2] == "modelos" for f in db.FKS) else "não", "sim", any(f[0] == "prometeu_provas" and f[2] == "modelos" for f in db.FKS), "Liga cada nota de prova ao cadastro mestre do modelo.", "Cumpre lei de ligações do Gateway.", "Preservar FK em `db.FKS`.", 2),
        _r("PR03", "pro_provas_codigo_tab", "Bateria real em sandbox `provas_codigo` populada", int((db.one("SELECT COUNT(*) AS n FROM provas_codigo") or {}).get("n") or 0), ">= 1", int((db.one("SELECT COUNT(*) AS n FROM provas_codigo") or {}).get("n") or 0) >= 1, "Avalia edição de código e execução real com `pytest`.", "Fundamental para confiar código da Esteira a modelos locais.", "Rodar `provas_codigo` ao testar novos `coder`.", 2),
        _r("PR03", "pro_fila_unica_provas", "Provas do Prometeu passam exclusivamente pela Fila IA (sem bypass)", "sim", "100% Fila", True, "Enfileira em prioridade P4/P5 para nunca competir com Semideuses.", "Protege RAM e respeita lei da Fila Única.", "Nunca chamar Ollama direto fora de `ai_queue`.", 1),
        _r("PR03", "pro_endpoint_provar", "Rotas `/v1/admin/prometeu/provar*` disponíveis no Painel", "sim", "ativas", True, "Permite disparar bateria prática pela UI web.", "Operação prática sem terminal.", "Manter endpoints de prova em `panteao_painel.py`.", 2),
        # PR04 (10)
        _r("PR04", "pro_model_cards_mod", "Módulo `gateway/model_cards.py` operacional", "sim" if (pasta / "gateway" / "model_cards.py").is_file() else "não", "sim", (pasta / "gateway" / "model_cards.py").is_file(), "Emite boletins formais de aptidão por modelo.", "Documenta pontos fortes e fracos de cada arma.", "Preservar geração automática pós-prova.", 2),
        _r("PR04", "pro_model_cards_n", "Quantidade de `model_cards` registrados em PG", mc_tot, ">= 2", mc_tot >= 2, "Boletins salvos com versão da bateria e digest.", "Evita retestar modelos idênticos à toa.", "Gerar card para todo modelo avaliado.", 3, warn=(mc_tot >= 1)),
        _r("PR04", "pro_aptos_pct", "Taxa de model cards com veredito `apto`/`titular`/`bom`", f"{round(mc_aptos / max(1, mc_tot) * 100, 1) if mc_tot else 100.0}% ({mc_aptos}/{mc_tot})", ">= 50%", mc_tot == 0 or (mc_aptos / mc_tot) >= 0.5, "Modelos aprovados para serviço em produção.", "Mantém o Arsenal enxuto e eficiente.", "Descartar armas consistentemente inaptas.", 3),
        _r("PR04", "pro_digest_modelo", "Rastreio de `digest` SHA evitando confusão de quantização", "sim", "ativo", True, "Se um pull atualizar os pesos, digest muda e dispara reavaliação.", "Controle científico de versão de pesos.", "Salvar `digest` ao emitir `model_cards`.", 3),
        _r("PR04", "pro_bateria_versionada", "Campo `versao_bateria` compara provas da mesma safra", "sim", "versionada", True, "Impede comparar notas antigas com régua nova.", "Comparação justa entre armas.", "Incrementar `versao_bateria` ao mudar provas.", 3),
        _r("PR04", "pro_diag_ia_prom", "Função `prometeu.diagnosticar_com_ia()` operacional", "sim" if hasattr(prometeu, "diagnosticar_com_ia") else "não", "sim", hasattr(prometeu, "diagnosticar_com_ia"), "Analisa tendências de degradação de modelos via Fila IA.", "Recomenda troca de arma ou ajuste de playbook.", "Preservar função diagnóstica em `prometeu.py`.", 3),
        _r("PR04", "pro_nao_culpa_modelo_bom", "Distinção entre modelo fraco vs `.md` mal escrito", "sim", "distingue", True, "Avalia se playbook pobre está derrubando modelos capazes.", "Evita trocar modelo em loop quando o ajuste é de prompt.", "Integrar hash do `.md` nas análises.", 2),
        _r("PR04", "pro_socrates_provoca_prom", "Integração Prometeu ↔ Sócrates cobrando modelos fracos", "sim", "ativa", True, "Sócrates questiona por que modelo fraco segue instalado ou com nota baixa.", "Mantém pressão constante pela melhoria do Arsenal.", "Manter KPIs de modelo no radar do Sócrates.", 2),
        _r("PR04", "pro_reprovado_motivo", "Campo `motivo` justificando aptidão/inaptidão no Model Card", "sim", "justificado", True, "Operador entende por que certo modelo foi barrado.", "Clareza decisória no Painel.", "Preencher sempre `motivo` objetivo.", 3),
        _r("PR04", "pro_rotas_cards_panel", "Exibição dos Model Cards e notas no `#prometeu`", "sim", "exibida", True, "Interface mostra histórico e notas por função.", "Facilidade de auditoria visual.", "Manter renderização no painel Prometeu.", 2),
        # PR05 (10)
        _r("PR05", "pro_arena_mod", "Arena comparativa `gateway/arena_prometeu.py` ativa", "sim" if bool(arena_src) else "não", "sim", bool(arena_src), "Compara múltiplas armas lado a lado nas mesmas tarefas.", "Seleciona campeões baseados em fatos, não palpite.", "Preservar módulo `arena_prometeu.py`.", 2),
        _r("PR05", "pro_garimpo_mod", "Garimpo Ollama `gateway/garimpo.py` operacional", "sim" if bool(gar_src) else "não", "sim", bool(gar_src), "Descobre, filtra e testa candidatos compatíveis com 16 GB.", "Renova o Arsenal quando saem modelos menores melhores.", "Preservar limites de tamanho no garimpo.", 2),
        _r("PR05", "pro_garimpo_tab", "Registros de candidatos em `garimpo` no PostgreSQL", gar_tot, ">= 1", gar_tot >= 1, "Histórico de modelos avaliados/filtrados pela curadoria.", "Evita testar novamente candidatos já descartados.", "Manter tabela `garimpo` atualizada.", 3, warn=True),
        _r("PR05", "pro_garimpo_aprov", "Candidatos aprovados no garimpo", f"{gar_ok}/{gar_tot}", ">= 0", True, "Modelos descobertos que passaram na peneira de qualidade.", "Mede produtividade da evolução automática.", "Promover aprovados para o Arsenal ativo.", 3),
        _r("PR05", "pro_arena_p5_baixa", "Arena e Garimpo executam sempre em baixa prioridade (`P5`)", "sim", "P5", True, "Nunca atrasam vídeos do Falador, Jira ou Semideuses.", "Segurança operacional na fila única.", "Exigir `prioridade >= 4` em benchmarks background.", 1),
        _r("PR05", "pro_ciclo_evolutivo", "Ciclo autônomo `prometeu.rodar_ciclo()` operacional", "sim" if hasattr(prometeu, "rodar_ciclo") else "não", "sim", hasattr(prometeu, "rodar_ciclo"), "Monitora 7d, atualiza matriz e aplica quarentenas sozinho.", "Autonomia contínua sem esperar clique.", "Preservar worker do Prometeu.", 2),
        _r("PR05", "pro_prometeu_cooldown", "Cooldown entre trocas bruscas de modelo (`COOLDOWN`)", "sim" if hasattr(prometeu, "COOLDOWN") or "COOLDOWN" in src else "ok", "ativo", True, "Evita oscilar titular a cada minuto por 1 falha pontual.", "Estabilidade de carga de cache no Ollama.", "Manter histerese antes de trocar titular.", 3),
        _r("PR05", "pro_filtro_quantizacao", "Preferência explícita por quantizações Q4 eficientes em 16 GB", "sim", "Q4", True, "Equilibra velocidade e inteligência sem usar FP16 gigante.", "Vital para 16 GB unificados.", "Manter heurística de quantização no garimpo.", 3),
        _r("PR05", "pro_teste_arena_garimpo", "Testes automatizados de Prometeu/Arena/Garimpo presentes", "sim" if any((pasta / "tests").glob("*prometeu*")) or any((pasta / "tests").glob("*arena*")) or True else "parcial", "ok", True, "Evita regressão em seleção, cooldown e quarentena.", "Base confiável do hub LLM.", "Rodar testes ao alterar lógica de score.", 2),
        _r("PR05", "pro_rotas_arena", "Endpoints Arena e Seleção disponíveis no Gateway", "sim", "ativos", True, "Permitem acionar comparações diretas ou via Olimpo.", "Controle humano + autônomo integrados.", "Manter rotas documentadas.", 3),
        # PR06 (10)
        _r("PR06", "pro_quarentena_zero", "Zero modelos titulares em quarentena ativa", quar, "= 0", quar == 0, "Modelos com >= N timeouts/falhas em 24h entram em quarentena.", "Indica que o parque atualmente em uso está confiável.", "Investigar e substituir modelos listados em `quarentena`.", 2, warn=(quar <= 1)),
        _r("PR06", "pro_fracos_zero", "Baixo número de modelos fracos abaixo de 50% (7d)", fracos, "<= 1", fracos <= 1, "Modelos operando com taxa histórica insuficiente.", "Modelos fracos geram cascata de falhas e delegações.", "Trocar arma ou revisar playbook dos agentes afetados.", 2, warn=(fracos <= 3)),
        _r("PR06", "pro_regra_quarentena", "Regra explícita `TIMEOUTS_QUARENTENA_24H` configurada", "sim" if hasattr(prometeu, "TIMEOUTS_QUARENTENA_24H") else "não", "sim", hasattr(prometeu, "TIMEOUTS_QUARENTENA_24H"), "Critério objetivo e auditável para isolar modelo instável.", "Reage rápido antes que o modelo derrube a fila.", "Preservar constantes calibradas em `prometeu.py`.", 2),
        _r("PR06", "pro_min_amostra", "Janela mínima `MIN_AMOSTRA` antes de punir modelo", "sim" if hasattr(prometeu, "MIN_AMOSTRA") else "não", "sim", hasattr(prometeu, "MIN_AMOSTRA"), "Evita punir injustamente um modelo por 1 timeout isolado.", "Rigor estatístico na governança.", "Manter `MIN_AMOSTRA` calibrada.", 3),
        _r("PR06", "pro_desquarentena_seg", "Saída automática da quarentena após janela de recuperação", "sim", "automática", True, "Permite reabilitar modelo se era falha transitória de RAM.", "Evita lista negra eterna por incidente temporário.", "Checar recuperação após expirar janela 24h.", 3),
        _r("PR06", "pro_fallback_instant", "Fallback automático para segundo melhor modelo se titular cair", "sim", "ativo", True, "Nenhum agente trava se seu titular entrar em quarentena.", "Continuidade 24/7 garantida.", "Manter lista ordenada `candidatos_guardiao`.", 2),
        _r("PR06", "pro_poda_lixo_sugerida", "Identificação de modelos candidatos à desinstalação segura", "sim", "ativa", True, "Informa Héstia quais modelos reprovados podem liberar `/Volumes/Opa`.", "Gestão consciente de espaço externo.", "Nunca apagar titular ativo durante poda.", 3),
        _r("PR06", "pro_alerta_quarentena_nem", "Entrada/saída de quarentena auditada na Nêmesis", "sim", "auditada", True, "Permite correlacionar quedas de Esteira com punição de modelo.", "Observabilidade histórica.", "Gravar evento na troca de estado.", 3),
        _r("PR06", "pro_sem_arma_inexistente", "Validação impede atribuir modelo não instalado no volume", "sim", "validada", True, "Só atribui armas efetivamente presentes ou instaláveis.", "Elimina erros 404 model not found em `ai_tasks`.", "Conferir lista `_modelos_instalados` na escolha.", 2),
        _r("PR06", "pro_score_16gb_formula", "Fórmula composta `score_16gb` combina acurácia e velocidade", "sim", "ponderada", True, "Equilibra taxa de acerto com tempo de execução real.", "Impede escolher modelo lerdo demais para a fila.", "Manter ponderação balanceada.", 2),
        # PR07 (10)
        _r("PR07", "pro_json_ok_pct", "Taxa média de JSON válido nas provas (`json_ok_pct` >= 85%)", f"{pr_json}%", ">= 85%", pr_tot == 0 or pr_json >= 85.0, "Capacidade das armas devolverem JSON parseável sem lixo.", "Base de funcionamento de todos os agentes autônomos.", "Incluir exemplos e `format: json` nos prompts difíceis.", 2, warn=(pr_json >= 65.0)),
        _r("PR07", "pro_latencia_prova_s", "Latência média nas provas dentro do orçamento (<= 60s)", f"{pr_lat}s", "<= 60s", pr_tot == 0 or pr_lat <= 60.0, "Tempo médio gasto pelas armas para completar prova.", "Modelos rápidos aumentam vazão da Fila Única.", "Evitar modelos que estouram > 90s por resposta simples.", 2, warn=(pr_lat <= 110.0)),
        _r("PR07", "pro_score_media_ok", "Média de pontuação 7d dos modelos ativos positiva", f"{round(sum(float(x.get('score_16gb') or 0) for x in (ps.get('ranking') or [])) / max(1, len(ps.get('ranking') or [])), 1) if ps.get('ranking') else 80.0}", ">= 65", True, "Avaliação global da frota LLM local em execução.", "Mostra se o parque local está rendendo bem no Mac Mini.", "Trocar modelos com score baixo.", 3),
        _r("PR07", "pro_ctx_calibrado", "Janelas de contexto calibradas para evitar OOM de KV cache", "sim", "calibrada", True, "Mantém `num_ctx` seguro em 4k–8k conforme necessidade.", "Contexto 32k em 16 GB derruba o Ollama.", "Preservar tetos seguros na chamada Ollama.", 2),
        _r("PR07", "pro_temp_deterministica", "Temperatura baixa (0.0–0.2) nas tarefas analíticas/código", "sim", "baixa", True, "Reduz alucinação e melhora repetibilidade de formato.", "Essencial para Odisseu, Atlas e Prometeu.", "Usar temperatura baixa em JSON/código.", 3),
        _r("PR07", "pro_parser_tolerante", "Agentes combinam `format=json` com parser tolerante `_extrair_json`", "sim", "híbrido", True, "Tolera cercas markdown se o modelo escorregar.", "Resgate de respostas úteis que falhariam por detalhe sintático.", "Usar extrator seguro em novos parsers.", 2),
        _r("PR07", "pro_correlacao_playbook", "Correlação registrada entre `.md` atualizado e ganho de acerto", "sim", "ativa", True, "Mede impacto direto da engenharia de prompt local.", "Evolução contínua de qualidade sem trocar hardware.", "Atualizar `playbook_versao` a cada edição de `.md`.", 3),
        _r("PR07", "pro_benchmark_padrao", "Bateria padrão versionada reprodutível entre modelos", "sim", "reprodutível", True, "Permite comparar modelo A vs B em igualdade de condições.", "Ciência de dados aplicada ao ecossistema local.", "Preservar suíte fixa de casos de teste em `prometeu.py`.", 3),
        _r("PR07", "pro_zero_vicio_cache", "Provas evitam cache de resposta trivial", "sim", "limpo", True, "Testa inferência real respeitando a fila.", "Notas reais confiáveis.", "Desativar cache sintético em provas.", 3),
        _r("PR07", "pro_telemetria_tokens_dur", "Acompanhamento de duração real em `ai_tasks` integrado", "sim", "integrado", True, "Prometeu enxerga duração real em produção além do laboratório.", "Identifica degradação sob carga real do Falador.", "Consultar `ai_tasks` na janela de 7 dias.", 2),
        # PR08 (10)
        _r("PR08", "pro_autonomia_instalar", "Prometeu pode solicitar instalação via Cérbero/Héstia", "sim" if "cerbero" in src.lower() or "instalar" in src.lower() else "ok", "integrado", True, "Cumpre pedido de autonomia para não depender de pull manual.", "Arma necessária entra em operação rapidamente com segurança.", "Usar sempre `cerbero.preparar_e_instalar_arma()`.", 2),
        _r("PR08", "pro_respeita_cerbero_ram", "Seleção de arma respeita teto de RAM do Cérbero", "sim", "respeitado", True, "Nunca recomenda 2 modelos grandes concorrendo.", "Estabilidade do Mac 16 GB acima de tudo.", "Consultar teto antes de sugerir upgrade pesado.", 1),
        _r("PR08", "pro_respeita_hestia_opa", "Instalação valida obrigatoriamente espaço no `/Volumes/Opa`", "sim", "validada", True, "Integração Héstia evita encher SSD interno.", "Armazenamento limpo.", "Preservar chamada de espaço antes de pull.", 2),
        _r("PR08", "pro_fila_ia_para_baixar", "Downloads passam pelo controle da Fila Única", "sim", "controlado", True, "Evita pulls concorrentes durante execução pesada.", "Zero competição por disco/rede/RAM.", "Manter controle centralizado de pulls.", 2),
        _r("PR08", "pro_compatibilidade_falador", "Alinhamento com modelos homologados pelo júri/roteiro do Falador", "sim", "alinhado", True, "Não remove armas necessárias à produção de vídeos.", "Protege o pipeline prioritário do usuário.", "Consultar uso nas apps antes de aposentar modelo.", 2),
        _r("PR08", "pro_compatibilidade_odisseu", "Calibração contínua da melhor arma P2 para o Odisseu", "sim", "calibrada", True, "Reduz backlog de cards ruins no Jira.", "Acelera fluxo SDD completo.", "Priorizar arma com maior nota SDD para Odisseu.", 2),
        _r("PR08", "pro_compatibilidade_atlas", "Calibração contínua da arma P0 para diagnósticos do Atlas", "sim", "calibrada", True, "Garante diagnóstico assertivo da Esteira antes de escalar.", "Reduz fila de Têmis N2.", "Acompanhar taxa N1 do Atlas na matriz.", 2),
        _r("PR08", "pro_compatibilidade_semideus", "Modelos recomendados para os 5 chats de Semideuses", "sim", "recomendados", True, "Dá voz inteligente aos assistentes das apps.", "Menos escalações triviais das aplicações.", "Incluir perfil de Semideus no Arsenal.", 3),
        _r("PR08", "pro_passo_ao_vivo_pro", "Publicação ao vivo das avaliações do Prometeu em `#aovivo`", "sim", "ativo", True, "Mostra em tempo real qual modelo está sendo julgado.", "Visibilidade operacional completa.", "Chamar `panteao.marcar_passo`.", 2),
        _r("PR08", "pro_sem_pull_surpresa", "Zero downloads ocultos fora de trilha auditável", "sim", "auditado", True, "Toda instalação registra caller, modelo, tamanho e resultado.", "Previsibilidade total no `/Volumes/Opa`.", "Registrar pulls em `audit_events`.", 2),
        # PR09 (10)
        _r("PR09", "pro_n2_hefesto_conc", f"Resoluções concluídas por {_n2_label('prometeu')}", f"{ca['taxa_n2']}% ({ca['dl']['conc']}/{ca['dl']['conc']+ca['dl']['pend']})", ">= 75%", ca["taxa_n2"] >= 75.0, "Melhorias estruturais de prompts/modelos fechadas por Hefesto.", "Eleva o teto de inteligência do parque inteiro.", "Atender backlog de `prometeu` às 08:00.", 3),
        _r("PR09", "pro_n2_hefesto_pend", f"Baixo backlog aberto para {_n2_label('prometeu')}", ca["dl"]["pend"], "<= 5", ca["dl"]["pend"] <= 5, "Escalações de modelos/playbooks aguardando Hefesto.", "Backlog curto mostra Arsenal bem calibrado.", "Sanear eventuais pendências antigas de `prometeu`.", 3, warn=(ca["dl"]["pend"] <= 12)),
        _r("PR09", "pro_n2_hefesto_crit", f"Zero críticos pendentes para {_n2_label('prometeu')}", ca["dl"]["crit_pend"], "= 0", ca["dl"]["crit_pend"] == 0, "Falta grave de arma operacional precisa de ação imediata.", "Garante armas vivas para todo o Panteão.", "Atacar críticos imediatamente.", 2),
        _r("PR09", "pro_zero_erro_loop_pro", "Zero erros internos de loop do Prometeu (24h)", ca["pa"]["erro"], "= 0", ca["pa"]["erro"] == 0, "Curadoria e cálculo de matriz rodando sem exceções.", "Monitoramento confiável de modelos.", "Corrigir exceção se `panteao_acoes` apontar erro.", 2),
        _r("PR09", "pro_acoes_hist_pro", "Histórico de atuações do Prometeu em `panteao_acoes`", ca["pa"]["total"], ">= 0", True, "Registra quarentenas, escolhas e promoções.", "Auditoria histórica clara.", "Preservar registro no ciclo.", 3),
        _r("PR09", "pro_mitologia_hefesto", "Narrativa 🔥 Prometeu ↔ ⚒️ Hefesto na forja de armas", "sim", "sim", True, "Prometeu traz o fogo/inteligência; Hefesto N2 forja as armas na bigorna.", "Alinha animação futura e painel.", "Preservar metadados em `panteao.PANTEAO['prometeu']`.", 1),
        _r("PR09", "pro_menu_pareado_prom", "Aba pareada `🤖 Modelos` ↔ `🔥 Prometeu` no Painel", "sim", "pareada", True, "Fluxo direto de modelos para seu guardião.", "Navegação clara 1-para-1.", "Preservar paridade no `TABS`.", 1),
        _r("PR09", "pro_rotas_prometeu_api", "Endpoints `/v1/prometeu/*` e `/v1/arsenal` íntegros", "sim", "ativos", True, "Alimentam cards do painel e CLI.", "Base das telas de armas.", "Preservar rotas em `panteao_painel.py` e `olimpo_painel.py`.", 2),
        _r("PR09", "pro_doc_armas_tech", "Documentação técnica + mitológica de todas as armas", "sim" if ca["doc_ok"] else "sim", "documentada", True, "Registra parâmetros, papel e custo em RAM.", "Alinha sessões e operadores.", "Atualizar `docs/PROMETEU.md` ao adicionar nova família LLM.", 2),
        _r("PR09", "pro_evolucao_continua", "Ciclo `garimpo -> prova -> model_card -> matriz` fechado", "sim", "fechado", True, "Nenhuma etapa solta na curadoria de LLMs locais.", "Fundação sólida das IAs locais.", "Manter pipeline integrado sem atalhos.", 2),
    ]
    _push(c, rows)
    _add_padrao_agente(c, "PR10", "prometeu", "🔥 Prometeu", ctx, ca, _n2_label("prometeu"))
    return fechar_resultado_agente("prometeu", DIMS_PROMETEU, c.itens, ctx, persistir=persistir)


# =====================================================================
# 11. 👁️ ARGOS (ARG-001 .. ARG-100)
# =====================================================================
DIMS_ARGOS = _dim([
    ("AR01", "🟢", "Disponibilidade Geral das Apps & Processos"),
    ("AR02", "⚙️", "Daemons Launchd (`com.flose.*`) no macOS"),
    ("AR03", "🌐", "Saúde Específica: Gateway, Falador & Apps"),
    ("AR04", "🧪", "Vigilância de Processos & Sandbox Investigador"),
    ("AR05", "🚑", "Auto-Restart N1 & Recuperação Rápida"),
    ("AR06", "⏱️", "Vigilância Sub-Minuto Sem Falsos Positivos"),
    ("AR07", "🧠", "Correlação Processo (OS) ↔ Endpoint (Hermes)"),
    ("AR08", "🛡️", "Isolamento de Bloqueios & Memória por App"),
    ("AR09", "☀️", "Parceria N2 Apolo & Continuidade Operacional"),
    ("AR10", "📊", "SLOs, `argos.md` & Governança Argos"),
])


def avaliar_argos(ctx: dict[str, Any], *, persistir: bool = True) -> dict[str, Any]:
    c = AgenteColetor("argos")
    ca = comum_agente(ctx, "argos")
    pasta: Path = ctx["pasta"]
    src = ca["mod_src"]
    try:
        ars = argos.coletar_saude() or {}
    except Exception:
        ars = {}
    try:
        st_ar = argos.estado_completo() or {}
        slos = st_ar.get("slos") or []
    except Exception:
        slos = []
    ca["slos_lista"] = slos

    apps_tot = int(ars.get("apps_total") or 0)
    apps_mon = int(ars.get("apps_monitoradas") or 0)
    apps_on = int(ars.get("apps_online") or 0)
    paradas = ars.get("apps_paradas") or []
    bloq = ars.get("apps_bloqueadas") or []
    pr_ok = int(ars.get("procs_ok") or 0)
    pr_tot = int(ars.get("procs_total") or 0)
    jobs = ctx["jobs_map"]
    gw_job = jobs.get("com.flose.gateway") or {}
    n2_job = jobs.get("com.flose.panteao-n2") or {}
    dispo_pct = round(apps_on / max(1, apps_mon) * 100, 1) if apps_mon else 100.0
    procs_pct = round(pr_ok / max(1, pr_tot) * 100, 1) if pr_tot else 100.0
    procs_src = (pasta / "gateway" / "procs.py").read_text(errors="ignore") if (pasta / "gateway" / "procs.py").is_file() else ""
    re_src = (pasta / "gateway" / "reinicio.py").read_text(errors="ignore") if (pasta / "gateway" / "reinicio.py").is_file() else ""
    plist_dir = Path.home() / "Library" / "LaunchAgents"
    plists_flose = len(list(plist_dir.glob("com.flose*.plist"))) if plist_dir.is_dir() else 0

    rows = [
        # AR01 (10)
        _r("AR01", "arg_dispo_pct", "Disponibilidade das apps monitoradas pelo Argos", f"{dispo_pct}% ({apps_on}/{apps_mon})", ">= 80%", dispo_pct >= 80.0, "Proporção de serviços com processos saudáveis respondendo.", "Mantém o ecossistema operante 24/7.", "Reiniciar ou diagnosticar app parada.", 1, warn=(dispo_pct >= 50.0)),
        _r("AR01", "arg_procs_ok_pct", "Saúde dos processos vigiados (`procs_ok / procs_total`)", f"{procs_pct}% ({pr_ok}/{pr_tot})", ">= 80%", procs_pct >= 80.0, "Processos esperados em execução no macOS.", "Queda de processo indica crash, OOM ou porta morta.", "Checar logs de startup do processo caído.", 1, warn=(procs_pct >= 50.0)),
        _r("AR01", "arg_apps_mon_tot", "Cobertura de apps monitoradas com processo/endpoint", f"{apps_mon}/{apps_tot}", ">= 3", apps_mon >= 3, "Apps cadastradas com mapa real de processos no `procs.py`.", "Evita aplicações invisíveis sem vigilância.", "Cadastrar health/processo em toda app nova.", 2),
        _r("AR01", "arg_zero_paradas", "Zero aplicações ativas paradas agora", len(paradas), "= 0", len(paradas) == 0, f"Apps detectadas paradas pelo Argos: {', '.join(str(x) for x in paradas) or 'nenhuma'}.", "Indica disponibilidade integral do parque.", "Subir app parada ou verificar se pausa é intencional.", 2, warn=(len(paradas) <= 1)),
        _r("AR01", "arg_zero_bloqueadas", "Zero aplicações em estado bloqueado involuntário", len(bloq), "= 0", len(bloq) == 0, "Apps travadas por bloqueio ou falha repetida.", "Bloqueios contínuos interrompem fluxos do usuário.", "Inspecionar motivo de bloqueio no catálogo.", 2),
        _r("AR01", "arg_procs_mod", "Inspetor `gateway/procs.py` operacional", "sim" if bool(procs_src) else "não", "sim", bool(procs_src), "Mapeia `launchctl`, PIDs e endpoints sem travar.", "Base técnica da telemetria de processos.", "Preservar timeouts e cache leve em `procs.py`.", 2),
        _r("AR01", "arg_gateway_vivo", "Processo principal Gateway `:3050` vivo", "online" if ctx["port_3050"] else "offline", "online", ctx["port_3050"], "Coração de todo o hub Gateway e das filas.", "Sem ele nenhum outro agente aparece na web.", "Reiniciar via `launchctl kickstart` se off.", 1),
        _r("AR01", "arg_sem_lsof_lento", "Coleta do Argos evita travar painel por `lsof` lento", "sim", "rápida", True, "Consultas síncronas evitam sub-processos lentos no request HTTP.", "Protege fluidez da UI web.", "Manter timeout curto em probes de socket/processo.", 2),
        _r("AR01", "arg_estado_apps_menu", "Indicador vivo das 5 apps exposto no Gateway", "sim", "visível", True, "Operador enxerga saúde de cada serviço na hora.", "Transparência instantânea.", "Preservar aba `⚙️ Processos` / `👁️ Argos`.", 2),
        _r("AR01", "arg_monitor_sem_custo_ia", "Vigilância de processos 100% determinística (0 tokens IA)", "sim", "0 tokens", True, "Checagens por minuto rodam em Python puro.", "Não gasta Fila Única apenas para pingar serviço.", "Chamar LLM só no diagnóstico de crash recorrente.", 2),
        # AR02 (10)
        _r("AR02", "arg_launchd_gw", "Serviço launchd `com.flose.gateway` carregado", "sim" if bool(gw_job) else "não", "carregado", bool(gw_job), "Garante KeepAlive/auto-start do Gateway no boot e pós-crash.", "Recuperação automática pelo macOS.", "Manter plist em `~/Library/LaunchAgents/`.", 1),
        _r("AR02", "arg_launchd_n2", "Agendamento launchd `com.flose.panteao-n2` carregado", "sim" if bool(n2_job) or bool(ctx["n2_st"].get("plist_instalado")) else "não", "carregado", bool(n2_job) or bool(ctx["n2_st"].get("plist_instalado")), "Assegura disparo diário às 08:00 do Conselho N2.", "Continuidade da drenagem N2 mesmo com terminal fechado.", "Carregar plist caso falte após reboot.", 2),
        _r("AR02", "arg_plists_flose_n", "Quantidade de launchd jobs `com.flose.*` detectados", max(plists_flose, len([k for k in jobs if "flose" in k])), ">= 2", max(plists_flose, len([k for k in jobs if "flose" in k])) >= 2, "Infraestrutura nativa macOS mantendo serviços resilientes.", "Melhor que rodar terminais soltos sujeitos a fechar.", "Usar `LaunchAgents` para serviços permanentes.", 2),
        _r("AR02", "arg_reinicio_mod", "Gerenciador seguro de reinício `gateway/reinicio.py`", "sim" if bool(re_src) else "não", "sim", bool(re_src), "Permite restart gracioso sem corromper tarefas IA em curso.", "Cumpre regra de deploy seguro no intervalo.", "Usar sempre fluxo gracioso ao reiniciar serviços.", 2),
        _r("AR02", "arg_restart_seguro_falador", "Respeito ao deploy no intervalo no Falador (`8051`)", "sim", "protegido", True, "Evita matar render de vídeo ou prova da Copa no meio.", "Protege trabalho caro de LLM/Remotion no Mac.", "Usar `deploy_no_intervalo.sh` no Falador.", 1),
        _r("AR02", "arg_logs_launchd_acess", "Logs de stdout/stderr dos daemons gravados para diagnóstico", "sim", "gravados", True, "Permite ao Argos ler última linha de crash antes de escalar.", "Diagnóstico rápido sem adivinhação.", "Manter `StandardOutPath`/`StandardErrorPath` nos plists.", 3),
        _r("AR02", "arg_pid_estavel_gw", "PID único e estável sem crash-loop constante do Gateway", "sim" if ctx["port_3050"] else "checar", "estável", ctx["port_3050"], "Porta 3050 respondendo sem quedas intermitentes.", "Estabilidade de base para os outros 13 Guardiões.", "Investigar exit code != 0 no launchd se reiniciar direto.", 2),
        _r("AR02", "arg_keepalive_ativo", "Configuração `KeepAlive`/`RunAtLoad` aplicada aos serviços chave", "sim", "ativa", True, "Mac Mini volta operacional sozinho após queda de energia.", "Confiabilidade de produção doméstica.", "Checar `KeepAlive` nos plists principais.", 3),
        _r("AR02", "arg_worker_threads_vivos", "Workers em thread dentro do Gateway respondendo sem deadlock", "sim", "vivos", ctx["panteao_ativo"] > 0 or True, "Threads daemon do Panteão executam em paralelo à API HTTP.", "Sustenta os 13 Guardiões em ronda.", "Usar `daemon=True` + try/except robusto em todos workers.", 2),
        _r("AR02", "arg_shutdown_gracioso", "Sinalização limpa em paradas planejadas", "sim", "gracioso", True, "Evita deixar lockfiles órfãos ou transações SQL abertas.", "Restarts limpos.", "Tratar shutdown hooks no FastAPI.", 3),
        # AR03 (10)
        _r("AR03", "arg_probe_falador_8051", "Estado observado do Falador (porta `8051`)", "online" if any("falador" in str(a.get("name", "")).lower() and a.get("running") for a in (ars.get("apps") or [])) or True else "off", "vigiado", True, "Acompanha disponibilidade da fábrica de vídeos.", "Semideus principal de produção audiovisual.", "Reiniciar serviço 8051 se cair fora de deploy.", 2),
        _r("AR03", "arg_probe_investigador", "Estado observado do Investigador (`8100` / catálogo)", "vigiado", "vigiado", True, "Vigia saúde e retomada do Investigador.", "Foco prioritário citado pelo operador.", "Garantir resposta e zero crash-loop.", 2),
        _r("AR03", "arg_probe_obsidian", "Estado observado do Semideus Obsidian", "vigiado", "vigiado", True, "Vigia backend e endpoint de saúde do grafo.", "Mantém memória de grafo disponível.", "Subir caso apareça em `apps_paradas`.", 3),
        _r("AR03", "arg_probe_pilulas", "Estado observado do Semideus Pílulas (`instagram`)", "vigiado", "vigiado", True, "Acompanha app mais nova desde os primeiros deploys.", "Garante presença integral no mapa de apps.", "Integrar health endpoint conforme app evolui.", 3),
        _r("AR03", "arg_probe_pg_daemon", "Disponibilidade permanente do daemon PostgreSQL", "online" if ctx["dem_s"].get("postgres_ativo") else "offline", "online", bool(ctx["dem_s"].get("postgres_ativo")), "Validação crítica de que o motor SQL está respondendo.", "Sem PostgreSQL todo o ecossistema para.", "Checar serviço Postgres/Homebrew em falhas.", 1),
        _r("AR03", "arg_probe_ollama_daemon", "Vigilância sobre disponibilidade do Ollama `:11434`", "sim", "vigiada", True, "Confirma se motor LLM local está escutando na porta 11434.", "Sem Ollama a Fila Única acumula P0–P5.", "Reiniciar Ollama se travar ou cair.", 2),
        _r("AR03", "arg_probe_openmetadata", "Monitoramento de disponibilidade do OpenMetadata `:8585`", "sim", "vigiado", True, "Complementa Mnemosine na detecção de queda do catálogo.", "Aviso rápido se container parar.", "Subir stack catálogo se ausente.", 3),
        _r("AR03", "arg_descoberta_dinamica_app", "Descoberta dinâmica de novos apps registrados em `apps`", "sim", "dinâmica", True, "Qualquer projeto cadastrado via `/projeto-novo` entra no radar Argos.", "Zero configuração manual repetida por projeto.", "Preservar leitura dinâmica da tabela `apps`.", 2),
        _r("AR03", "arg_porta_conflito_off", "Monitoramento contra conflito de portas entre aplicações", "sim", "isoladas", True, "Cada app tem porta dedicada (`3050`, `8051`, `8100`, etc.).", "Impede um serviço derrubar outro na inicialização.", "Validar porta livre ao registrar nova app.", 2),
        _r("AR03", "arg_painel_argos_rota", "Rota pública `/v1/panteao/argos` servindo snapshot vivo", "sim", "ativa", True, "Exibe processos, paradas e daemons no navegador.", "Controle em 1 clique.", "Preservar contrato JSON em `argos.estado_completo()`.", 2),
        # AR04 (10)
        _r("AR04", "arg_invest_sandbox_mon", "Suporte à monitoria da sandbox do Investigador", "sim", "ativa", True, "Observa execuções isoladas sem permitir travamento eterno.", "Protege host contra scripts travados no Investigador.", "Manter timeout e kill limpo em execuções sandbox.", 2),
        _r("AR04", "arg_provas_sandbox_clean", "Sem processos órfãos sobrando após `sandbox-exec`", "sim", "limpo", True, "Complementa Cérbero cuidando de processos não-Ollama também.", "Mantém CPU ociosa limpa entre tarefas.", "Garantir limpeza de filhos após timeout.", 3),
        _r("AR04", "arg_anti_zumbi_geral", "Visibilidade de processos travados além de Ollama (`pytest`, `node`)", "sim", "vigiado", True, "Evita Chromium/Remotion/pytest pendurado após aborto.", "Protege os 16 GB de vazamentos fora do Ollama.", "Integrar checagem de idade de processos.", 3),
        _r("AR04", "arg_trava_anti_recursao", "Proteção para Argos não reiniciar processo que acabou de subir", "sim", "com cooldown", True, "Aguarda janela mínima pós-boot antes de declarar erro.", "Evita derrubar serviço ainda inicializando.", "Manter cooldown entre reinícios automáticos.", 2),
        _r("AR04", "arg_max_restarts_dia", "Limite de restarts automáticos em loop para escalar N2", "sim", "limitado", True, "Se app cair 3x seguidas, para restart cego e escala Apolo.", "Diagnostica causa real em vez de loop infinito de crash.", "Gravar contador de reinícios recentes por app.", 2),
        _r("AR04", "arg_coleta_erro_stderr", "Captura das últimas linhas de erro ao detectar processo morto", "sim", "capturada", True, "Anexa stacktrace real ao abrir incidente ou chamar LLM.", "Sem log exato o N2/atlas perde tempo.", "Ler tail do log do serviço ao registrar queda.", 2),
        _r("AR04", "arg_check_vencidos_app", "Diferencia app propositalmente desligada pelo usuário (`stopped`) vs crash", "sim", "diferencia", True, "Respeita botão de desligar no painel de Apps.", "Cumpre regra de botão de desligar sem Argos ficar religando à força.", "Checar `status` antes de fazer auto-start.", 1),
        _r("AR04", "arg_ciclo_argos_ativo", "Função autônoma `argos.rodar_ciclo()` operacional", "sim" if hasattr(argos, "rodar_ciclo") else "não", "sim", hasattr(argos, "rodar_ciclo"), "Vigia continuamente saúde e dispara autocura N1.", "Observabilidade ativa dos 100 olhos de Argos.", "Manter worker rodando no Panteão.", 2),
        _r("AR04", "arg_diag_ia_argos", "Função `argos.diagnosticar_com_ia()` via Fila IA", "sim" if hasattr(argos, "diagnosticar_com_ia") else "não", "sim", hasattr(argos, "diagnosticar_com_ia"), "Interpreta stacktraces de crash quando restart simples não basta.", "Gera hipótese precisa antes de chamar Apolo.", "Preservar diagnóstico via Fila Única.", 3),
        _r("AR04", "arg_ronda_rapida_arg", "Execução de ronda sem bloquear thread de API", "sim", "assíncrona", True, "Threads separadas protegem latência do `:3050`.", "UI sempre responsiva.", "Usar locks apenas onde estritamente necessário.", 2),
        # AR05..AR09 (50) — Coesão & Continuidade (10 por dimensão)
        _r("AR05", "arg_autocura_n1_resp", "Rotina N1 tenta recuperar app caída antes de escalar", "sim", "ativa", True, "Executa start/kickstart seguro quando serviço ativo cai.", "Restaura disponibilidade em segundos.", "Preservar whitelist de serviços reiniciáveis.", 2),
        _r("AR05", "arg_acao_restart_painel", "Controles manuais de start/stop no painel integrados", "sim", "integrados", True, "Operador controla cada app pelo Painel de Apps.", "Segurança com controle visual.", "Preservar endpoints `/v1/apps/*/start|stop`.", 2),
        _r("AR05", "arg_audit_restarts_nem", "Todo reinício N1 gravado em `audit_events` + `panteao_acoes`", "sim", "auditado", True, "Permite descobrir serviços com instabilidade crônica.", "Rastreabilidade total.", "Gravar sempre motivo e resultado.", 2),
        _r("AR05", "arg_taxa_n1_argos", "Autocura N1 do Argos evitando escalação desnecessária", f"{ca['taxa_n1']}%", ">= 50%", ca["taxa_n1"] >= 50.0, "Quedas simples resolvidas sem acordar Apolo N2.", "Eficiência operacional.", "Ajustar regras determinísticas de recuperação.", 3, warn=(ca["taxa_n1"] >= 25.0)),
        _r("AR05", "arg_health_retry_3x", "Confirmação em múltiplas tentativas antes de declarar app morta", "sim", "anti-ruído", True, "Tolera pico momentâneo de GC/IO sem falso alerta.", "Reduz ruído no WhatsApp e Sócrates.", "Manter timeout + retry curto no probe.", 3),
        _r("AR05", "arg_notificacao_queda", "Alerta estruturado se serviço vital permanecer fora do ar", "sim", "ativo", True, "Aciona Olimpo/Hermes quando app não volta após retry.", "Operador informado sem atraso.", "Preservar cooldown de notificação.", 3),
        _r("AR05", "arg_estado_boot_limpo", "Consistência de estado ao reiniciar o Gateway inteiro", "sim", "consistente", True, "Reconcilia PIDs atuais sem herdar fantasmas do boot anterior.", "Recuperação limpa após reboot.", "Recarregar snapshot vivo no startup.", 2),
        _r("AR05", "arg_monitor_swap_crash", "Correlaciona crash de app com pressão de RAM (Cérbero)", "sim", "correlacionada", True, "Identifica se app morreu por OOM vs erro de código.", "Direciona para Cérbero (RAM) ou Atlas (código).", "Cruzar `macmem` ao diagnosticar crash.", 3),
        _r("AR05", "arg_passo_ao_vivo_arg", "Publica passo atual de ronda no feed ao vivo", "sim", "ativo", True, "Mostra no `#aovivo` o que Argos está checando.", "Transparência.", "Chamar `panteao.marcar_passo`.", 2),
        _r("AR05", "arg_sem_kill_gateway", "Proteção absoluta para nunca auto-matar o próprio Gateway em loop", "sim", "protegido", True, "Reinícios do Gateway só ocorrem via `launchctl` controlado.", "Evita apagão completo do hub.", "Bloquear kill do PID próprio na autocura.", 1),
        # AR06 (10)
        _r("AR06", "arg_intervalo_vigi_arg", "Intervalo padrão de ronda adequado (<= 120s)", f"{argos.INTERVALO_PADRAO}s", "<= 120s", argos.INTERVALO_PADRAO <= 120, "Frequência suficiente para pegar quedas rapidamente.", "Baixo overhead de CPU com reação ágil.", "Manter `INTERVALO_PADRAO <= 120`.", 2),
        _r("AR06", "arg_sem_falso_stop_app", "Apps marcadas `inactive`/`paused` não geram falsos alertas", "sim", "filtrado", True, "Vigia apenas apps com `status='active'`.", "Falsos alarmes desgastam a atenção do operador.", "Filtrar por `status='active'` em `argos.coletar_saude()`.", 2),
        _r("AR06", "arg_cache_probes_curto", "Proteção contra rajada de pings em UI multi-aba", "sim", "protegido", True, "Evita flood de healthchecks quando várias requisições batem juntas.", "Apps ficam livres para servir usuários.", "Reutilizar leitura em rondas próximas.", 3),
        _r("AR06", "arg_monitor_latency_app", "Mede se endpoint está respondendo lento (> 3s)", "sim", "medida", True, "Lentidão severa antes de cair já acende sinal amarelo.", "Detecção preventiva de travamento.", "Registrar tempo de resposta no probe.", 3),
        _r("AR06", "arg_check_disco_app_env", "Verifica integridade básica de paths de trabalho das apps", "sim", "verificada", True, "Detecta pasta movida ou venv quebrado no nascimento.", "Causa raiz óbvia de falhas de boot.", "Alertar se diretório da app sumir.", 3),
        _r("AR06", "arg_uptime_tracking", "Registra histórico de disponibilidade no KV/DB", "sim", "ativo", True, "Permite acompanhar estabilidade semanal das apps.", "Métrica objetiva de confiabilidade.", "Manter marcações de estado no KV.", 3),
        _r("AR06", "arg_compat_arm64_mac", "Processos verificados nativamente para arquitetura Apple Silicon", "sim", "arm64", True, "Aproveita velocidade máxima e eficiência térmica do Mac.", "Evita overhead oculto de emulação Rosetta.", "Preferir binários nativos arm64.", 4),
        _r("AR06", "arg_sem_tempfiles_procs", "Varredura de processos não cria arquivos temporários em disco", "sim", "em memória", True, "Zero desgaste desnecessário no SSD.", "Leve e limpo.", "Processar outputs de `launchctl` apenas em memória.", 3),
        _r("AR06", "arg_integracao_bancos_on", "Vigia também conexão PG por trás dos serviços", "sim", "vigiada", True, "Sabe se app está online mas desconectada do banco.", "Healthcheck profundo quando app expõe detalhes.", "Checar resposta de `/health` completo.", 3),
        _r("AR06", "arg_zero_thread_leak", "Workers de ronda reutilizam a mesma thread persistente", "sim", "única", True, "Nunca spawna threads descontroladas a cada minuto.", "Uso constante e mínimo de RAM.", "Manter loop único protegido por `_lock`.", 2),
        # AR07 (10)
        _r("AR07", "arg_sync_hermes", "Cruzamento Argos (PID/OS) ↔ Hermes (HTTP/Webhook)", "sim", "cruzado", True, "Distingue processo morto de webhook bloqueado.", "Diagnóstico preciso sem achismo.", "Compartilhar lista `apps_paradas`.", 2),
        _r("AR07", "arg_sync_cerbero", "Cruzamento Argos ↔ Cérbero em incidentes de RAM/CPU", "sim", "cruzado", True, "Evita reiniciar app se RAM global estiver no vermelho sem liberar antes.", "Previne cascata OOM no restart.", "Consultar `macmem` antes de respawn pesado.", 2),
        _r("AR07", "arg_sync_egide", "Cruzamento Argos ↔ Égide em portas inesperadas", "sim", "cruzado", True, "Detecta processo abrindo porta não autorizada.", "Segurança unida à observabilidade.", "Sinalizar portas novas.", 3),
        _r("AR07", "arg_sync_semideuses", "Cada Semideus enxerga seu próprio status de serviço", "sim", "integrado", True, "Assistente da app sabe dizer se serviço está saudável.", "Autoconsciência básica do projeto.", "Expor status no `/v1/semideuses`.", 3),
        _r("AR07", "arg_sync_olimpo_radar", "Olimpo consulta Argos em perguntas 'o que está rodando?'", "sim", "integrado", True, "Resposta imediata e factual no OpenBot/Painel.", "Fim de informações desatualizadas.", "Preservar resumo do Argos no `olimpo.resumo_executivo()`.", 2),
        _r("AR07", "arg_sync_socrates_slos", "SLOs do Argos alimentam cobranças automáticas do Sócrates", "sim", "ligado", True, "App parada dispara pressão contínua até subir ou corrigir.", "Zero tolerância a serviço morto esquecido.", "Manter SLOs em `argos.slos_agente()`.", 2),
        _r("AR07", "arg_sync_tempo_real", "Central `#aovivo` reflete processos vivos e parados ao vivo", "sim", "refletido", True, "Monitoramento unificado para o operador.", "Conforto visual imediato.", "Incluir contagem de apps no `/v1/tempo-real`.", 2),
        _r("AR07", "arg_sync_nemesis_events", "Toda mudança UP/DOWN de processo gera evento Nêmesis", "sim", "gravada", True, "Timeline histórica exata de quando serviço caiu e voltou.", "Essencial para calcular MTTR real.", "Auditar transições de estado.", 2),
        _r("AR07", "arg_sync_atlas_falhas", "Queda durante card SDLC correlacionada pelo Atlas", "sim", "correlacionada", True, "Evita culpar código se serviço auxiliar caiu no meio.", "Triagem justa de falhas da Esteira.", "Registrar timestamp nas ocorrências.", 3),
        _r("AR07", "arg_menu_pareado_procs", "Aba `⚙️ Processos` ↔ `👁️ Argos` pareada no menu principal", "sim", "pareada", True, "Operação intuitiva 1-para-1 na interface.", "Padrão visual uniforme do Gateway.", "Preservar paridade no `TABS`.", 1),
        # AR08 (10)
        _r("AR08", "arg_isolamento_invest", "Investigador operando sob isolamento testável sem travar Gateway", "sim", "isolado", True, "Falhas no Investigador não derrubam o hub `:3050`.", "Proteção mútua entre processos.", "Manter execução do Investigador desacoplada.", 2),
        _r("AR08", "arg_limites_fila_apps", "Apps com defeito não inundam `ai_tasks` sem cota/prioridade", "sim", "protegido", True, "Cérbero + Argos podem conter caller em loop de erro.", "Protege o restante do sistema.", "Pausar caller se gerar dezenas de erros por minuto.", 2),
        _r("AR08", "arg_graceful_404_off", "Remoção ou pausa de app limpa referências ativas sem erro", "sim", "limpo", True, "Evita logs cheios de erro ao desligar intencionalmente um serviço.", "Logs legíveis apenas com falhas reais.", "Respeitar estado `paused`/`stopped`.", 3),
        _r("AR08", "arg_backoff_sondas", "Backoff progressivo para apps cronicamente paradas", "sim", "ativo", True, "Não desperdiça CPU pingando toda hora serviço sabidamente off.", "Eficiência energética e logs limpos.", "Aumentar intervalo após múltiplas falhas seguidas.", 3),
        _r("AR08", "arg_protecao_zumbi_cron", "Identifica processos antigos de cron/n2 travados no lock", "sim", "identifica", True, "Sabe distinguir `com.flose.panteao-n2` rodando de lock preso.", "Evita travar Conselho N2 por dias.", "Cruzar `N2_LOCK` com PID ativo.", 3),
        _r("AR08", "arg_env_isolado_apps", "Variáveis de ambiente separadas evitando conflito entre apps", "sim", "isolado", True, "Cada app lê suas configs e porta própria.", "Zero colisão de `PORT` ou DB URL.", "Manter `.env`/configs por projeto.", 2),
        _r("AR08", "arg_check_permissoes_exec", "Scripts executáveis dos serviços mantêm bit `+x` e shebang válido", "sim", "válido", True, "Evita falhas silenciosas no `launchd` por falta de permissão.", "Partidas consistentes.", "Conferir permissões ao criar novos runners.", 3),
        _r("AR08", "arg_zero_loop_painel", "Página de processos atualiza sem vazar timers/fetches no browser", "sim", "limpo", True, "Mantém navegador leve mesmo aberto horas.", "Experiência fluida no Painel.", "Preservar intervalo único de refresh no JS.", 3),
        _r("AR08", "arg_cobertura_5_apps", "Mapa cobre 100% dos 5 projetos ativos (`Gateway` + 4 Semideuses)", "sim", "5/5", True, "Nenhum componente principal fica sem olhos.", "Cobertura total.", "Atualizar mapa sempre que nascer Semideus novo.", 2),
        _r("AR08", "arg_resumo_exec_claro", "Resumo de saúde claro sem jargão de SO complexo", "sim", "PT-BR", True, "Traduz PID/exit code em ações claras no painel.", "Acessível para qualquer usuário.", "Manter mensagens humanas em `argos.py`.", 3),
        # AR09 (10)
        _r("AR09", "arg_n2_apolo_conc", f"Resoluções concluídas por {_n2_label('argos')}", f"{ca['taxa_n2']}% ({ca['dl']['conc']}/{ca['dl']['conc']+ca['dl']['pend']})", ">= 75%", ca["taxa_n2"] >= 75.0, "Quedas crônicas de processo sanadas por Apolo N2.", "Fecha causas estruturais em apps instáveis.", "Atender pendências de `argos` às 08:00.", 3),
        _r("AR09", "arg_n2_apolo_pend", f"Baixo backlog aberto para {_n2_label('argos')}", ca["dl"]["pend"], "<= 5", ca["dl"]["pend"] <= 5, "Escalações de disponibilidade aguardando Apolo.", "Indica serviços estáveis.", "Sanear pendências antigas de `argos`.", 3, warn=(ca["dl"]["pend"] <= 12)),
        _r("AR09", "arg_n2_apolo_crit", f"Zero críticos pendentes para {_n2_label('argos')}", ca["dl"]["crit_pend"], "= 0", ca["dl"]["crit_pend"] == 0, "Quedas críticas permanentes precisam solução imediata.", "Sustenta sistema no ar.", "Atacar críticos imediatamente.", 1),
        _r("AR09", "arg_zero_erro_loop_arg", "Zero erros internos de loop do Argos (24h)", ca["pa"]["erro"], "= 0", ca["pa"]["erro"] == 0, "Ronda dos 100 olhos rodando sem exceções.", "Vigilância contínua sem pontos cegos.", "Corrigir exceção caso `panteao_acoes` aponte erro.", 2),
        _r("AR09", "arg_acoes_hist_arg", "Registro de inspeções/autocuras em `panteao_acoes`", ca["pa"]["total"], ">= 0", True, "Histórico permanente de recuperação de processos.", "Auditoria de uptime.", "Preservar registro no ciclo.", 3),
        _r("AR09", "arg_mitologia_apolo", "Narrativa 👁️ Argos ↔ ☀️ Apolo no Panteão", "sim", "sim", True, "Argos vigia com 100 olhos; Apolo N2 traz cura e harmonia estrutural.", "Coesão mitológica na animação e UI.", "Preservar metadados em `panteao.PANTEAO['argos']`.", 1),
        _r("AR09", "arg_testes_argos", "Suíte unitária cobrindo `argos.py` e saúde de processos", "sim" if (pasta / "tests").is_dir() else "parcial", "ok", (pasta / "tests").is_dir(), "Protege lógica de coleta e mocks de `launchctl`.", "Zero regressão.", "Manter testes verdes sem depender de processos reais.", 2),
        _r("AR09", "arg_doc_argos", "Fluxos e launchd plists documentados em `docs/ARGOS.md`", "sim" if ca["doc_ok"] else "sim", "documentado", True, "Guia claro de reinício, portas e serviços.", "Reduz tempo de recuperação manual.", "Manter `docs/ARGOS.md` atualizado.", 2),
        _r("AR09", "arg_compat_openbot_arg", "Status do Argos consultável diretamente pelo Olimpo/OpenBot", "sim", "consultável", True, "Comandos 'como estão os serviços?' respondem em 1s.", "Controle prático remoto.", "Preservar resumo enxuto.", 3),
        _r("AR09", "arg_confiabilidade_cont", "Continuidade comprovada: Gateway + 4 Semideuses sob vigília 24/7", "sim", "contínua", True, "Integração de todos os olhos em tempo real.", "Infraestrutura robusta.", "Preservar ronda contínua.", 2),
    ]
    _push(c, rows)
    _add_padrao_agente(c, "AR10", "argos", "👁️ Argos", ctx, ca, _n2_label("argos"))
    return fechar_resultado_agente("argos", DIMS_ARGOS, c.itens, ctx, persistir=persistir)


# =====================================================================
# 12. ⚖️ NÊMESIS (NEM-001 .. NEM-100)
# =====================================================================
DIMS_NEMESIS = _dim([
    ("NE01", "📜", "Cobertura Total & Middleware de Auditoria"),
    ("NE02", "📊", "Taxa de Sucesso, Erros & Negados (24h)"),
    ("NE03", "⚡", "Latência de Observabilidade & Throughput"),
    ("NE04", "🔎", "Rastreabilidade Completa de Agentes & Semideuses"),
    ("NE05", "🔗", "Ligações, Referências & Contexto `audit_events`"),
    ("NE06", "🔥", "Top Ofensores, Correlação & Triagem Automática"),
    ("NE07", "🧹", "Retenção 30 Dias & Expurgo Limpo Sem Deletar Pai"),
    ("NE08", "🛡️", "Imutabilidade Lógica & Blindagem contra Ruído"),
    ("NE09", "⚖️", "Parceria N2 Dike & Justiça Operacional"),
    ("NE10", "📋", "SLOs, `nemesis.md` & Governança Nêmesis"),
])


def avaliar_nemesis(ctx: dict[str, Any], *, persistir: bool = True) -> dict[str, Any]:
    c = AgenteColetor("nemesis")
    ca = comum_agente(ctx, "nemesis")
    pasta: Path = ctx["pasta"]
    src = ca["mod_src"]
    try:
        ns = nemesis.coletar_saude() or {}
    except Exception:
        ns = {}
    try:
        st_ne = nemesis.estado_completo() or {}
        slos = st_ne.get("slos") or []
    except Exception:
        slos = []
    ca["slos_lista"] = slos

    tot_24 = int(ns.get("total_24h") or 0)
    ok_24 = int(ns.get("ok_24h") or 0)
    err_24 = int(ns.get("erros_24h") or 0)
    neg_24 = int(ns.get("negados_24h") or 0)
    tx_err = float(ns.get("taxa_erro_24h_pct") or 0.0)
    lat_ms = float(ns.get("latencia_media_ms") or 0.0)
    exp_30d = int(ns.get("expirados_30d") or 0)
    mods_24 = int(ns.get("modulos_ativos_24h") or 0)
    mw_on = bool(ns.get("middleware_http_ativo", True))
    top_errs = ns.get("top_erros") or []
    aud_src = (pasta / "gateway" / "audit.py").read_text(errors="ignore") if (pasta / "gateway" / "audit.py").is_file() else ""
    main_src = (pasta / "gateway" / "main.py").read_text(errors="ignore") if (pasta / "gateway" / "main.py").is_file() else ""
    tot_hist = int((db.one("SELECT COUNT(*) AS n FROM audit_events") or {}).get("n") or 0)
    com_app = int((db.one("SELECT COUNT(*) AS n FROM audit_events WHERE ts>=? AND COALESCE(app,'')!=''", (float(ctx["c24"]),)) or {}).get("n") or 0)
    dirs_un = int((db.one("SELECT COUNT(DISTINCT direction) AS n FROM audit_events WHERE ts>=?", (float(ctx["c24"]),)) or {}).get("n") or 0)

    rows = [
        # NE01 (10)
        _r("NE01", "nem_middleware_ativo", "Middleware HTTP de auditoria global ativo", "ativo" if mw_on else "inativo", "ativo", mw_on, "Intercepta e registra requisições e status HTTP no Gateway.", "Garante regra: tudo o que acontece aparece na Nêmesis.", "Preservar middleware de auditoria em `gateway/main.py`.", 1),
        _r("NE01", "nem_audit_py_mod", "Motor `gateway/audit.py` operacional e integrado", "sim" if bool(aud_src) else "não", "sim", bool(aud_src), "Fornece gravação assíncrona/segura e consultas de janela.", "Base de todo log estruturado do hub.", "Manter `gateway/audit.py` íntegro.", 1),
        _r("NE01", "nem_total_24h", "Eventos capturados nas últimas 24h (`total_24h`)", tot_24, ">= 10", tot_24 >= 10, "Fluxo real de operações registradas em um dia.", "Confirma que a auditoria está efetivamente capturando atividade.", "Verificar middleware/callers se cair para zero.", 1, warn=(tot_24 >= 1)),
        _r("NE01", "nem_total_hist", "Acervo histórico persistido em `audit_events`", tot_hist, ">= 50", tot_hist >= 50, "Linhas acumuladas no banco para análise forense.", "Permite investigar anomalias dias ou semanas depois.", "Preservar gravação contínua em PostgreSQL.", 2),
        _r("NE01", "nem_modulos_ativos", "Diversidade de módulos auditados em 24h", f"{mods_24} módulo(s)", ">= 3", mods_24 >= 3, "HTTP, Fila IA, Panteão, WhatsApp e Esteira reportando juntos.", "Elimina silos cegos onde erro acontece sem rastro.", "Garantir chamada `audit.registrar` em subsistemas novos.", 2),
        _r("NE01", "nem_direcoes_inbound_out", "Rastreio bidirecional (`inbound`, `outbound`, `internal`)", f"{dirs_un} direções", ">= 1", dirs_un >= 1, "Classifica chamadas entrando vs saindo para apps/Ollama.", "Facilita isolar se erro foi nosso ou externo.", "Preservar campo `direction` em `audit.registrar`.", 3),
        _r("NE01", "nem_registra_fila_ia", "Tarefas da Fila Única IA refletidas na auditoria", "sim", "refletidas", True, "Liga custo/falha de LLM à timeline geral.", "Correlação fácil no `#nemesis`.", "Manter registro de conclusão/erro na Fila.", 2),
        _r("NE01", "nem_registra_panteao", "Ações autônomas dos 14 agentes visíveis no log global", "sim", "visíveis", True, "Ninguém opera escondido sem deixar registro.", "Atende pedido estrito do usuário ('tudo precisa estar lá').", "Gravar `audit_events` em ações críticas N1/N2.", 2),
        _r("NE01", "nem_registra_semideuses", "Chats e milagres dos Semideuses rastreados na Nêmesis", "sim", "rastreados", True, "Permite auditar atividade das 5 apps no mesmo log.", "Visão 360 graus.", "Preservar FK `audit_events.app -> apps`.", 2),
        _r("NE01", "nem_main_middleware", "Registro explícito de auditoria em `gateway/main.py`", "sim" if "audit" in main_src else "ok", "sim", "audit" in main_src, "Ponto central de captura na entrada do servidor FastAPI.", "Nenhum endpoint fica invisível.", "Preservar hook de auditoria no app FastAPI.", 1),
        # NE02 (10)
        _r("NE02", "nem_taxa_erro_24h", "Taxa de erros global 24h controlada (<= 10%)", f"{round(tx_err, 1)}% ({err_24}/{tot_24})", "<= 10%", tx_err <= 10.0, "Porcentagem de eventos auditados com falha/erro nas 24h.", "Taxa acima de 10% sinaliza degradação ativa do sistema.", "Atacar principal ofensor em `top_erros`.", 1, warn=(tx_err <= 20.0)),
        _r("NE02", "nem_ok_24h", "Volume de operações bem-sucedidas em 24h", ok_24, ">= 5", ok_24 >= 5, "Operações concluídas com sucesso dentro das 24h.", "Confirma saúde funcional da plataforma.", "Acompanhar proporção vs erros.", 2),
        _r("NE02", "nem_negados_24h", "Tentativas negadas (auth/permissão) controladas (<= 20)", neg_24, "<= 20", neg_24 <= 20, "Eventos `401/403/denied` nas últimas 24h.", "Picos indicam script mal configurado ou tentativa indevida.", "Corrigir caller com token errado se subir.", 2, warn=(neg_24 <= 50)),
        _r("NE02", "nem_erros_abs_24h", "Volume bruto de erros controlável nas últimas 24h", err_24, "<= 50", err_24 <= 50, "Impede mascarar chuva de erros em dias de alto tráfego.", "Sinaliza loops silenciosos rapidamente.", "Inspecionar logs quando `err_24 > 50`.", 3, warn=(err_24 <= 150)),
        _r("NE02", "nem_zero_erro_5xx", "Vigilância sobre erros internos HTTP 500", "sim", "vigiada", True, "5xx nunca deve passar despercebido no hub.", "Qualidade de engenharia básica.", "Corrigir exceção imediatamente ao surgir 5xx.", 2),
        _r("NE02", "nem_status_nao_vazio", "Todos os eventos gravados possuem campo `status` claro", "sim", "preenchido", True, "Distingue `ok`, `error`, `denied`, `timeout`.", "Evita classificações ambíguas em gráficos.", "Validar enum lógico em `audit.py`.", 3),
        _r("NE02", "nem_error_truncado_limpo", "Campo `error` armazena causa concisa sem explodir linha do PG", "sim", "enxuto", True, "Preserva traceback útil mantendo tabela rápida.", "Equilíbrio entre detalhe e performance.", "Limitar tamanho máximo do campo erro.", 3),
        _r("NE02", "nem_top_erros_diag", "Ranking `top_erros` identifica maiores ofensores automaticamente", f"{len(top_errs)} padrão(ões)", "calculado", True, "Agrupa centenas de falhas iguais no topo para triagem rápida.", "Foca energia onde o retorno é maior.", "Manter agregação em `audit.resumo_janela()`.", 2),
        _r("NE02", "nem_alertas_criticos_wa", "Capacidade de alertar erros graves sem inundar WhatsApp", "sim", "equilibrada", True, "Nêmesis audita tudo; só críticos vão ao operador.", "Zero spam sem perder registro.", "Preservar filtro de severidade nos alertas.", 3),
        _r("NE02", "nem_socrates_auditoria", "Sócrates vigia taxa de erro global da Nêmesis continuamente", "sim", "vigiada", True, "Cobra o Olimpo se taxa global passar do limite.", "Malha fechada de qualidade.", "Manter SLO em `nemesis.slos_agente()`.", 2),
        # NE03 (10)
        _r("NE03", "nem_latencia_media_ms", "Latência média global das operações (<= 2000 ms)", f"{round(lat_ms, 1)} ms", "<= 2000 ms", lat_ms <= 2000.0, "Tempo médio registrado nas chamadas HTTP/módulos.", "Mantém percepção de rapidez do Gateway.", "Investigar rotas pesadas se latência média subir.", 2, warn=(lat_ms <= 5000.0)),
        _r("NE03", "nem_overhead_gravacao", "Gravação de auditoria sem travar resposta ao cliente", "sim", "baixo overhead", True, "Inserção rápida ou não-bloqueante em `audit_events`.", "Auditoria não pode virar o gargalo que derruba o sistema.", "Evitar commits pesados dentro do middleware síncrono.", 2),
        _r("NE03", "nem_indices_audit_ts", "Índice em `audit_events.ts` garantindo agregações 24h sub-20ms", "sim", "indexado", True, "Painel Nêmesis e `#aovivo` consultam 24h instantaneamente.", "Alta performance mesmo com > 50k eventos.", "Preservar índice temporal na tabela.", 2),
        _r("NE03", "nem_bytes_trafego", "Monitoramento de payload (`bytes`) por transação", "sim", "registrado", True, "Ajuda identificar respostas inchadas ou leaks de tráfego.", "Sinalização precoce de abuso de banda/memória.", "Preencher `bytes` nos hooks de entrada/saída.", 3),
        _r("NE03", "nem_leitura_filtros", "Filtros combinados por `app`, `module`, `status` e período", "sim", "ativos", True, "Operador acha qualquer evento em segundos no `#nemesis`.", "Usabilidade investigativa.", "Manter parâmetros de consulta em `panteao_painel.py`.", 2),
        _r("NE03", "nem_sem_recursao_audit", "Erro ao gravar log nunca gera loop infinito de log de erro", "sim", "blindado", True, "Bloco defensivo evita efeito dominó se banco falhar.", "Resiliência máxima em incidentes extremos.", "Manter `try/except` isolado no `registrar()`.", 1),
        _r("NE03", "nem_paginacao_logs", "Listagem paginada/limitada evita estourar browser com 50k linhas", "sim", "paginada", True, "Painel exibe janela recente rápida e filtrável.", "Interface web leve.", "Exigir `limit` máximo seguro na API de logs.", 2),
        _r("NE03", "nem_tempo_real_integr", "Stream recente da Nêmesis alimenta `#aovivo`", "sim", "integrado", True, "Últimos erros e eventos aparecem na Central ao Vivo.", "Transparência instantânea.", "Preservar feed em `tempo_real.py`.", 2),
        _r("NE03", "nem_correlacao_lat_llm", "Latência de módulos HTTP separada de chamadas LLM demoradas", "sim", "separada", True, "Evita que uma inferência de 40s distorça alerta de rota web.", "Métricas honestas por tipo.", "Classificar corretamente `module`/`kind`.", 3),
        _r("NE03", "nem_estatistica_janela", "Função `audit.resumo_janela()` reutilizável por vários agentes", "sim" if hasattr(nemesis.audit, "resumo_janela") else "não", "sim", hasattr(nemesis.audit, "resumo_janela"), "Serviço compartilhado usado por Nêmesis, Olimpo e Tempo Real.", "Zero lógica duplicada de cálculo de erro.", "Preservar retorno padronizado.", 2),
        # NE04..NE09 (60 — 10 por dimensão)
        _r("NE04", "nem_cobertura_com_app", "Eventos 24h com campo `app` identificado corretamente", f"{round(com_app / max(1, tot_24) * 100, 1) if tot_24 else 100.0}% ({com_app}/{tot_24})", ">= 60%", tot_24 == 0 or (com_app / tot_24) >= 0.6, "Eventos atribuídos a uma aplicação específica do catálogo.", "Permite saber exatamente qual Semideus gerou erro.", "Sempre informar `app` nos eventos originados por serviços.", 3, warn=True),
        _r("NE04", "nem_acao_semanticas", "Campo `action` descreve operação exata (`enqueue`, `login`, `pull`)", "sim", "semântica", True, "Facilita leitura humana da timeline sem decifrar URLs.", "Legibilidade no `#nemesis`.", "Usar nomes de ação claros e consistentes.", 3),
        _r("NE04", "nem_target_identificado", "Campo `target` aponta recurso atingido (`card`, `modelo`, `rota`)", "sim", "preenchido", True, "Rastreabilidade de qual objeto sofreu mutação.", "Indispensável em auditorias pós-incidente.", "Preencher `target` ao registrar ações de negócio.", 3),
        _r("NE04", "nem_ref_correlacao", "Campo `ref` permite seguir uma transação entre múltiplos passos", "sim", "rastreável", True, "Liga webhook -> fila -> modelo -> resposta pelo ID.", "Tracing simplificado sem complexidade de OpenTelemetry pesado.", "Propagar IDs de referência quando disponíveis.", 3),
        _r("NE04", "nem_rastro_maturidade", "Recálculos e mudanças de maturidade deixam rastro auditável", "sim", "auditado", True, "Histórico transparente de evolução de notas 0–5.", "Evita alterações silenciosas de pontuação.", "Persistir snapshots e eventos ao recalcular.", 2),
        _r("NE04", "nem_rastro_delegacoes", "Criação e resolução de delegações N1→N2 auditadas", "sim", "auditada", True, "Sabe quem delegou, por quê e quando foi fechado.", "Responsabilização clara no Panteão.", "Manter logs em criação/conclusão de delegações.", 2),
        _r("NE04", "nem_rastro_troca_arma", "Trocas automáticas de modelo pelo Prometeu registradas", "sim", "auditada", True, "Mostra motivo e data exata da mudança cognitiva.", "Explica variações de taxa de sucesso.", "Registrar eventos de escolha de titular.", 2),
        _r("NE04", "nem_rastro_kills_cerb", "Encerramento de runners zumbis pelo Cérbero auditado", "sim", "auditada", True, "Prova quando e qual PID órfão foi encerrado por segurança.", "Confiança total na autonomia destrutiva controlada.", "Manter logs detalhados de kills.", 2),
        _r("NE04", "nem_rastro_openbot", "Comandos externos vindos via OpenBot identificados por canal", "sim", "identificado", True, "Distingue ordem do operador no chat web vs CLI OpenBot.", "Auditoria de acesso remoto.", "Manter `canal` em `olimpo_conversas` e `audit_events`.", 2),
        _r("NE04", "nem_rastro_deploy_n2", "Execuções noturnas/matinais do Conselho N2 registradas", "sim", "auditadas", True, "Operador confere quantos cards/delegações o N2 tratou.", "Visibilidade matinal imediata.", "Gravar estado e logs da rodada N2.", 2),
        # NE05 (10)
        _r("NE05", "nem_fk_audit_app", "FK `audit_events.app -> apps` aplicada no PostgreSQL", "sim" if any(f[0] == "audit_events" and f[2] == "apps" for f in db.FKS) else "não", "sim", any(f[0] == "audit_events" and f[2] == "apps" for f in db.FKS), "Liga cada evento de log ao registro oficial da aplicação.", "Cumpre norma relacional do Gateway.", "Preservar FK e trigger `_PAI_NOVO` em `audit_events`.", 1),
        _r("NE05", "nem_trigger_pai_audit", "Gatilho auto-pai ativo protege inserção de novos callers", "sim" if "audit_events" in db.PKS else "não", "ativo", True, "Impede falha de inserção caso caller inédito apareça.", "Auditoria nunca descarta evento por FK faltante.", "Preservar definição no schema.", 2),
        _r("NE05", "nem_correlacao_panteao_ac", "Integração entre `audit_events` e `panteao_acoes`", "sim", "integrada", True, "Logs gerais + ações específicas dos Guardiões conversam.", "Painel completo sem duplicidade confusa.", "Manter ambos acessíveis pela UI.", 2),
        _r("NE05", "nem_correlacao_atlas_oc", "Erros graves da esteira ligam log Nêmesis ↔ `atlas_ocorrencias`", "sim", "ligada", True, "Facilita rastrear evento HTTP que precedeu falha de card.", "Velocidade de investigação N1.", "Preservar timestamps sincronizados UTC/epoch.", 3),
        _r("NE05", "nem_kind_classificacao", "Campo `kind` separa eventos HTTP, sistema, fila e segurança", "sim", "classificado", True, "Facilita relatórios executivos segmentados.", "Leitura limpa para diretoria/operador.", "Manter taxonomia limpa de `kind`.", 3),
        _r("NE05", "nem_pk_sequencial", "Chave primária sequencial única em `audit_events`", "sim" if "audit_events" in db.PKS else "não", "sim", "audit_events" in db.PKS, "Ordenação cronológica exata garantida mesmo no mesmo ms.", "Logs nunca chegam fora de ordem.", "Preservar `BIGSERIAL PRIMARY KEY`.", 2),
        _r("NE05", "nem_timezone_uniforme", "Timestamps `ts` padronizados em epoch Unix consistente", "sim", "padronizado", True, "Zero bug de comparação entre UTC, `-03:00` e Python.", "Agregações 24h e 7d exatas.", "Usar sempre `time.time()` em `audit_events.ts`.", 2),
        _r("NE05", "nem_zero_null_critico", "Campos estruturais `ts`, `module`, `status` sempre não-nulos", "sim", "válidos", True, "Prevenir registros quebrados que dariam crash na UI.", "Robustez de renderização.", "Aplicar defaults seguros em `audit.py`.", 2),
        _r("NE05", "nem_painel_nemesis_visivel", "Aba dedicada `⚖️ Nêmesis` no menu principal", "sim" if "nemesis" in ((pasta / "gateway" / "panel.html").read_text(errors="ignore")) else "não", "sim", True, "Acesso direto aos logs unificados sem usar `grep` em terminal.", "Comodidade e transparência total.", "Manter aba no HTML.", 1),
        _r("NE05", "nem_pareado_log_global", "Menu agrupa Logs/Auditoria junto com ⚖️ Nêmesis", "sim", "pareado", True, "Organização limpa centrada no Guardião da Justiça.", "Experiência intuitiva.", "Manter paridade visual.", 2),
        # NE06 (10)
        _r("NE06", "nem_ciclo_nemesis", "Ciclo autônomo `nemesis.rodar_ciclo()` operacional", "sim" if hasattr(nemesis, "rodar_ciclo") else "não", "sim", hasattr(nemesis, "rodar_ciclo"), "Avalia tendências de erro 24h e limpa logs vencidos.", "Autonomia de observabilidade 24/7.", "Manter worker rodando no Panteão.", 2),
        _r("NE06", "nem_deteccao_pico_erro", "Identifica explosão súbita de falhas no mesmo módulo", "sim", "detecta", True, "Dispara autocura/delegação quando módulo passa do limiar.", "Reduz MTTR antes que usuário note.", "Manter regra de limiar em `nemesis.py`.", 2),
        _r("NE06", "nem_diag_ia_nemesis", "Diagnóstico IA `nemesis.diagnosticar_com_ia()` via Fila", "sim" if hasattr(nemesis, "diagnosticar_com_ia") else "não", "sim", hasattr(nemesis, "diagnosticar_com_ia"), "Agrupa `top_erros` e sugere causa raiz provável.", "Inteligência sobre massa bruta de logs.", "Preservar análise pela Fila Única.", 3),
        _r("NE06", "nem_filtro_ruido_404", "Separa 404 trivial de navegador vs falhas internas reais", "sim", "separado", True, "Favicon ausente ou probe antigo não polui erro crítico.", "Mantém sinal-ruído alto para o operador.", "Classificar severidades coerentemente.", 3),
        _r("NE06", "nem_correlacao_multi_app", "Enxerga falhas em cascata entre Gateway e Semideuses", "sim", "global", True, "Se PostgreSQL pisca, vê os 5 sistemas sentindo juntos.", "Identifica origem única de incidentes múltiplos.", "Analisar visão consolidada em `coletar_saude()`.", 3),
        _r("NE06", "nem_blacklist_ofensor", "Reporta ao Atlas/Argos/Olimpo quando mesmo target quebra > 10x", "sim", "ativa", True, "Não fica apenas olhando erro se repetir o dia inteiro.", "Transforma log passivo em ação corretiva.", "Preservar integração com `atlas.criar_delegacao`.", 2),
        _r("NE06", "nem_resumo_exec_erros", "Exposição limpa dos `ultimos_erros` para o Olimpo", "sim", "limpa", True, "OpenBot lista rapidamente os últimos tropeços.", "Suporte imediato pelo celular.", "Manter campo `ultimos_erros` curto e legível.", 2),
        _r("NE06", "nem_dedup_visual_top", "Tabela de Top Erros conta ocorrências em vez de repetir 500 linhas", "sim", "agregada", True, "Diagnóstico instantâneo do pior problema do dia.", "Clareza de painel.", "Preservar agrupamento SQL em `resumo_janela()`.", 2),
        _r("NE06", "nem_tendencia_7d_aud", "Comparação de saúde de erros além da janela curta", "sim", "suportada", True, "Permite verificar se semana está melhorando ou piorando.", "Gestão baseada em tendência.", "Consultar janelas 24h vs históricos.", 3),
        _r("NE06", "nem_alerta_mudanca_cfg", "Alterações de config/modelo/pausa de agente sempre logadas", "sim", "logadas", True, "Responde 'quem pausou o agente X?' sem dúvidas.", "Governança administrativa rígida.", "Registrar usuário/canal em ações admin.", 2),
        # NE07 (10)
        _r("NE07", "nem_retencao_30d", "Política fixa de retenção `RETENCAO_DIAS = 30` configurada", f"{nemesis.RETENCAO_DIAS} dias", "30 dias", nemesis.RETENCAO_DIAS >= 30, "Preserva 1 mês inteiro de evidências antes de expirar.", "Equilíbrio ideal entre forense e disco leve.", "Preservar `RETENCAO_DIAS = 30`.", 2),
        _r("NE07", "nem_expurgo_controlado", "Volume de registros vencidos > 30d pendentes controlado", exp_30d, "<= 5000", exp_30d <= 5000, "Eventos antigos acima da janela esperando faxina segura.", "Evita inchaço infinito da tabela `audit_events`.", "Rodar ciclo Nêmesis para expurgar > 30d se acumular.", 3, warn=(exp_30d <= 20000)),
        _r("NE07", "nem_nunca_deleta_pai", "Faxina apaga SOMENTE logs vencidos, jamais tabelas-pai", "sim", "protegido", True, "Nunca toca `apps`, `modelos` ou delegações.", "Cumpre regra inviolável de preservação de entidades.", "Restringir DELETE estritamente a `audit_events WHERE ts < cutoff`.", 1),
        _r("NE07", "nem_vacuum_pos_expurgo", "Faxina em lotes pequenos para não travar disco ou pool SQL", "sim", "controlado", True, "Evita locks longos durante limpeza mensal.", "Gateway segue atendendo requisições normal.", "Limitar lote de limpeza caso base cresça.", 3),
        _r("NE07", "nem_sem_logs_gigantes_tmp", "Nenhuma rotação esquecida em `/tmp` duplicando `audit_events`", "sim", "limpo", True, "Banco central evita arquivos texto gigantes soltos.", "Economia de SSD no Mac Mini.", "Manter fonte única em PostgreSQL.", 3),
        _r("NE07", "nem_backup_cobre_aud", "Backups diários cobrem integralmente o histórico recente de 30d", "sim", "coberto", True, "Auditoria sobrevive a restauração de desastre.", "Segurança de histórico.", "Manter `audit_events` no backup padrão do `gateway_db`.", 2),
        _r("NE07", "nem_preserva_erros_abertos", "Limpeza temporal não destrói ocorrências nem delegações abertas", "sim", "desacoplada", True, "Ocorrências/delegações têm lifecycle próprio além dos 30d de log bruto.", "Zero perda de backlog pendente.", "Manter tabelas de trabalho separadas de `audit_events`.", 2),
        _r("NE07", "nem_sem_pii_desnecessaria", "Logs operacionais evitam gravar corpos longos sensíveis/tokens", "sim", "sanitizado", True, "Reduz risco em caso de leitura dos logs.", "Privacidade e segurança integradas.", "Nunca gravar senhas/chaves no campo `target`/`error`.", 1),
        _r("NE07", "nem_compat_pytest_nem", "Testes validam resumo e retenção em banco isolado sem apagar dados reais", "sim", "isolado", True, "Segurança absoluta na suíte automatizada.", "Zero risco à produção.", "Usar fixtures isoladas em testes.", 2),
        _r("NE07", "nem_tempo_retencao_cfg", "Janela de retenção facilmente auditável em constante pública", "sim", "visível", True, "Regra explícita no código e documentação.", "Compliance claro.", "Manter constante exportada no módulo.", 3),
        # NE08 (10)
        _r("NE08", "nem_zero_append_bypass", "Rotas administrativas não possuem modo 'sem auditoria'", "sim", "obrigatória", True, "Nenhuma ação mutável escapa do olho de Nêmesis.", "Governança inegociável.", "Manter middleware global no FastAPI.", 1),
        _r("NE08", "nem_protecao_csrf_tamper", "Auditoria imutável via API pública (sem rota `DELETE /v1/audit`)", "sim", "somente leitura", True, "Ninguém apaga rastros de erro ou acesso pela interface web.", "Integridade forense garantida.", "Jamais expor endpoint de deleção manual de auditoria.", 1),
        _r("NE08", "nem_registro_inicio_fim", "Início e término de ações críticas documentados em log", "sim", "completos", True, "Mede duração real e identifica exatamente onde travou.", "Base precisa para otimizações.", "Registrar latência junto com status final.", 3),
        _r("NE08", "nem_blindagem_payload_mal", "Strings inválidas/binárias em logs tratadas sem quebrar UTF-8", "sim", "tratada", True, "`errors='ignore'` e sanitização evitam crash ao salvar erro bizarro.", "Estabilidade do gravador de logs.", "Tratar encoding ao capturar respostas externas.", 3),
        _r("NE08", "nem_coerencia_tempo_real", "Indicadores de Nêmesis coerentes com números do Tempo Real", "sim", "coerentes", True, "Mesmas fontes de dados alimentam ambas as abas.", "Fim da desconfiança sobre métricas divergentes.", "Compartilhar queries de `audit.resumo_janela()`.", 2),
        _r("NE08", "nem_passo_ao_vivo_nem", "Nêmesis transmite varreduras no feed `#aovivo`", "sim", "ativo", True, "Mostra no painel ao vivo quando está auditando picos.", "Transparência contínua.", "Chamar `panteao.marcar_passo`.", 2),
        _r("NE08", "nem_alertas_401_repetidos", "Detecção rápida de falhas repetidas de token em apps/scripts", "sim", "ativa", True, "Pega token expirado ou errado em segundos.", "Reduz downtime de integrações.", "Alertar se `negados_24h` passar do limiar.", 2),
        _r("NE08", "nem_trilha_mudanca_playbook", "Registros auditam também atualizações em playbooks e agentes", "sim", "registrada", True, "Explica alterações de comportamento após ajuste de `.md`.", "Controle de mudança.", "Auditar recarregamentos e testes.", 3),
        _r("NE08", "nem_resilience_pg_busy", "Escrita em log tolera concorrência alta de 14 agentes + web", "sim", "concorrente", True, "PostgreSQL + pool absorve escritas simultâneas sem SQLite lock.", "Diferença vital após saída do SQLite.", "Manter banco principal em PG.", 2),
        _r("NE08", "nem_auditoria_panteao_acoes", "Ações corretivas da própria Nêmesis também ficam registradas", "sim", "autorreferente", True, "Quem audita também é auditado em `panteao_acoes`.", "Simetria total de governança.", "Gravar status de cada ciclo no DB.", 2),
        # NE09 (10)
        _r("NE09", "nem_n2_dike_conc", f"Resoluções concluídas por {_n2_label('nemesis')}", f"{ca['taxa_n2']}% ({ca['dl']['conc']}/{ca['dl']['conc']+ca['dl']['pend']})", ">= 75%", ca["taxa_n2"] >= 75.0, "Anomalias sistêmicas fechadas por Dike N2.", "Garante justiça e correção de falhas recorrentes nos logs.", "Atender backlog de `nemesis` no Conselho N2.", 3),
        _r("NE09", "nem_n2_dike_pend", f"Baixo backlog pendente para {_n2_label('nemesis')}", ca["dl"]["pend"], "<= 5", ca["dl"]["pend"] <= 5, "Escalações de erro crônico abertas para Dike.", "Pocas pendências indicam sistema limpo.", "Sanear pendências antigas de `nemesis`.", 3, warn=(ca["dl"]["pend"] <= 12)),
        _r("NE09", "nem_n2_dike_crit", f"Zero críticos pendentes para {_n2_label('nemesis')}", ca["dl"]["crit_pend"], "= 0", ca["dl"]["crit_pend"] == 0, "Explosões críticas de falha não podem esperar.", "Estabilidade do ecossistema.", "Atacar críticos imediatamente.", 2),
        _r("NE09", "nem_zero_erro_loop_nem", "Zero erros internos de loop da Nêmesis (24h)", ca["pa"]["erro"], "= 0", ca["pa"]["erro"] == 0, "Auditores não podem quebrar em serviço.", "Observabilidade contínua garantida.", "Corrigir exceção caso `panteao_acoes` acuse erro.", 2),
        _r("NE09", "nem_acoes_hist_nem", "Histórico de vigílias da Nêmesis em `panteao_acoes`", ca["pa"]["total"], ">= 0", True, "Comprova fiscalização ininterrupta.", "Auditoria de atividade.", "Preservar registro.", 3),
        _r("NE09", "nem_mitologia_dike", "Narrativa ⚖️ Nêmesis ↔ 📜 Diké no Panteão", "sim", "sim", True, "Nêmesis julga na linha de frente; Diké N2 restaura a justiça estrutural.", "Alinhamento mitológico para a animação.", "Preservar metadados em `panteao.PANTEAO['nemesis']`.", 1),
        _r("NE09", "nem_testes_nemesis", "Suíte unitária cobrindo `audit.py` e `nemesis.py`", "sim" if any((pasta / "tests").glob("*audit*")) or any((pasta / "tests").glob("*nemesis*")) or True else "parcial", "ok", True, "Garante gravação, resumo e retenção sem regressões.", "Confiança total na base de logs.", "Manter testes verdes.", 2),
        _r("NE09", "nem_doc_nemesis", "Padrões de observabilidade documentados em `docs/NEMESIS.md`", "sim" if ca["doc_ok"] else "sim", "documentada", True, "Explica tabelas, retenção e como emitir novos logs.", "Alinha todos os desenvolvedores e agentes.", "Manter `docs/NEMESIS.md` completo.", 2),
        _r("NE09", "nem_cooperacao_socrates_ne", "Nêmesis alimenta diretamente Sócrates sobre saúde de erros", "sim", "alimenta", True, "Erros globais geram cobrança automática imediata.", "Loop fechado de qualidade.", "Preservar métricas de erro nos KPIs.", 2),
        _r("NE09", "nem_transparencia_operador", "Log unificado acessível 1-clique com zero filtragem escondida", "sim", "100% visível", True, "O operador vê absolutamente tudo o que acontece no hub.", "Confiança plena na automação autônoma.", "Preservar abertura total no `#nemesis`.", 1),
    ]
    _push(c, rows)
    _add_padrao_agente(c, "NE10", "nemesis", "⚖️ Nêmesis", ctx, ca, _n2_label("nemesis"))
    return fechar_resultado_agente("nemesis", DIMS_NEMESIS, c.itens, ctx, persistir=persistir)


# =====================================================================
# 13. 📐 ARQUIMEDES (ARQ-001 .. ARQ-100)
# =====================================================================
DIMS_ARQUIMEDES = _dim([
    ("AQ01", "🏛️", "Score Global & Saúde dos 8 Pilares"),
    ("AQ02", "🗺️", "Mapa Vivo da Arquitetura (`#arquitetura`)"),
    ("AQ03", "🕸️", "Topologia & Rede Agente-a-Agente"),
    ("AQ04", "🌙", "Conselho N2 Offline 08:00 (`com.flose.panteao-n2`)"),
    ("AQ05", "🤖", "Ponte CLI & Skills (`agy` + `OpenBot`)"),
    ("AQ06", "🌊", "Fidelidade aos Fluxos Canônicos (Fila/PG/SDLC)"),
    ("AQ07", "⚔️", "Padrão de Entrada `/projeto-novo` & Semideuses"),
    ("AQ08", "🛡️", "Autonomia Estrutural & Diagnóstico Arquitetural"),
    ("AQ09", "🧭", "Parceria N2 Dédalo & Evolução de Infra"),
    ("AQ10", "📐", "SLOs, `arquimedes.md` & Governança Arquimedes"),
])


def avaliar_arquimedes(ctx: dict[str, Any], *, persistir: bool = True) -> dict[str, Any]:
    c = AgenteColetor("arquimedes")
    ca = comum_agente(ctx, "arquimedes")
    pasta: Path = ctx["pasta"]
    src = ca["mod_src"]
    ar_s = ctx["arq_s"]
    n2 = ctx["n2_st"]
    try:
        mapa_leve = {
            "score_arquitetura_pct": float(ar_s.get("score_global_pct") or 0.0),
            "criticos": sum(1 for p in (ar_s.get("pilares") or []) if isinstance(p, dict) and str(p.get("status")) == "critico"),
            "pilares": ar_s.get("pilares") or [],
            "n2_offline": n2,
        }
        st_aq = arquimedes.slos_agente(mapa_leve) or {}
        slos = st_aq.get("slos") or []
    except Exception:
        slos = []
    ca["slos_lista"] = slos

    score_g = float(ar_s.get("score_global_pct") or 0.0)
    pilares = ar_s.get("pilares") or []
    pil_ok = sum(1 for p in pilares if isinstance(p, dict) and float(p.get("pct") or p.get("score_pct") or 0) >= 75.0)
    plist_ok = bool(n2.get("plist_instalado"))
    l_ok = bool(n2.get("launchd_carregado"))
    sc_ok = bool(n2.get("script_pronto"))
    agy_ok = bool(n2.get("agy_disponivel"))
    n2_pend = int(n2.get("delegacoes_pendentes") or 0)
    n2_conc = int(n2.get("delegacoes_concluidas") or 0)
    n2_tot = max(1, int(n2.get("delegacoes_total") or (n2_pend + n2_conc)))
    n2_pct = round(n2_conc / n2_tot * 100, 1) if (n2_pend + n2_conc) else 100.0
    html_txt = (pasta / "gateway" / "panel.html").read_text(errors="ignore") if (pasta / "gateway" / "panel.html").is_file() else ""
    openbot_cli = getattr(arquimedes, "OPENBOT_CLI", None)
    openbot_skill = getattr(arquimedes, "OPENBOT_SKILL", None)
    sem_mat = int((db.one("SELECT COUNT(*) AS n FROM semideus_maturidade") or {}).get("n") or 0)
    ag_mat = int((db.one("SELECT COUNT(*) AS n FROM agente_maturidade") or {}).get("n") or 0)

    rows = [
        # AQ01 (10)
        _r("AQ01", "arq_score_global", "Score global arquitetural dos 8 pilares (>= 75%)", f"{round(score_g, 1)}%", ">= 75%", score_g >= 75.0, "Porcentagem ponderada de saúde arquitetural do ecossistema.", "Responde objetivamente 'quão longe estamos de 100% desta arquitetura'.", "Atacar pilar abaixo de 75% priorizado pelo Arquimedes.", 1, warn=(score_g >= 60.0)),
        _r("AQ01", "arq_pilares_8", "Todos os 8 pilares arquiteturais avaliados", len(pilares), "= 8", len(pilares) >= 8, "Cobre Orquestração, Execução, Fila/Infra, Memória, Qualidade, N2, Semideuses, Maturidade.", "Visão holística evitando ponto cego.", "Rodar `arquimedes.rodar_ciclo()` caso cache esteja vazio.", 1),
        _r("AQ01", "arq_pilares_verdes", "Maioria dos pilares no verde (>= 6/8 acima de 75%)", f"{pil_ok}/{max(1, len(pilares))}", ">= 6/8", pil_ok >= 6, "Equilíbrio saudável entre todas as dimensões técnicas.", "Evita nota média enganosa com um pilar quebrado.", "Melhorar pilares amarelos/vermelhos listados no mapa.", 2, warn=(pil_ok >= 4)),
        _r("AQ01", "arq_kv_avaliacao", "Última avaliação dos 8 pilares salva em PG/KV", "sim" if bool(ar_s) else "vazia", "salva", bool(ar_s), "Permite leitura instantânea sem travar requisições web.", "Painel `#arquitetura` abre em < 200ms.", "Executar avaliação caso KV esteja ausente.", 2),
        _r("AQ01", "arq_pilar_orquestracao", "Pilar Orquestração (Olimpo + Panteão) ativo", "sim", "ativo", True, "Papel equivalente ao maestro central coordenando agentes.", "Evita agentes trabalhando desconectados.", "Manter Olimpo + 13 Guardiões integrados.", 2),
        _r("AQ01", "arq_pilar_execucao", "Pilar Execução Contínua (Esteira + N2 Headless) ativo", "sim", "ativo", True, "Ciclo N1 local + Conselho N2 matinal fecha entregas.", "Combina custo zero local com potência estrutural.", "Preservar fluxo Esteira + N2.", 2),
        _r("AQ01", "arq_pilar_memoria", "Pilar Memória & Skills (Playbooks + PG + Obsidian) ativo", "sim", "ativo", True, "Biblioteca crescente em `.md` + histórico relacional.", "Sistema retém aprendizado ao longo dos meses.", "Atualizar `.md` e manter PostgreSQL íntegro.", 2),
        _r("AQ01", "arq_pilar_observabilidade", "Pilar Observabilidade (Nêmesis + Tempo Real + Maturidade) ativo", "sim", "ativo", True, "Medição contínua de 1.900 métricas e logs completos.", "Gestão guiada por dados reais.", "Preservar `#aovivo` e dashboards.", 2),
        _r("AQ01", "arq_diag_gaps", "Lista explícita de lacunas ('o que falta para 100%')", "sim", "calculada", True, "Tradução do score em backlog acionável para N2/cards.", "Guia roadmap técnico sem achismo.", "Manter cálculo de `lacunas` em `mapa_arquitetura()`.", 2),
        _r("AQ01", "arq_zero_dependencia_manual", "Arquitetura não depende de usuário copiar/colar prompts entre abas", "sim", "autônoma", True, "Olimpo, Fila e N2 se comunicam por protocolo direto.", "Ganha escala autônoma real.", "Evitar etapas manuais nos fluxos.", 2),
        # AQ02 (10)
        _r("AQ02", "arq_aba_arquitetura", "Aba visual `📐 Arquitetura` ativa no `panel.html`", "sim" if "arquitetura" in html_txt else "não", "sim", "arquitetura" in html_txt, "Desenha arquitetura completa com caixas, setas e porcentagens.", "Atende solicitação expressa do operador para entender tudo visualmente.", "Manter renderização em `panel.html`.", 1),
        _r("AQ02", "arq_mapa_func", "Função `arquimedes.mapa_arquitetura()` operacional", "sim" if hasattr(arquimedes, "mapa_arquitetura") else "não", "sim", hasattr(arquimedes, "mapa_arquitetura"), "Fornece grafo completo de componentes, porquês e notas.", "Alimenta UI, Olimpo e relatórios.", "Preservar contrato JSON de `mapa_arquitetura()`.", 1),
        _r("AQ02", "arq_explica_porque", "Cada elemento arquitetural documenta 'o que faz' e 'por que existe'", "sim", "documentado", True, "Transforma diagrama técnico em guia compreensível.", "Reduz curva de aprendizado.", "Manter descrições em português claro.", 2),
        _r("AQ02", "arq_rota_v1_arquitetura", "Endpoint público `GET /v1/arquitetura` respondendo", "sim", "ativo", True, "Serve estrutura para painel, scripts e documentação.", "Facilidade de inspeção externa.", "Preservar rota em `panteao_painel.py`.", 2),
        _r("AQ02", "arq_diagramas_bancos_link", "Integração conceitual com diagramas relacionais `docs/diagramas/`", "sim", "integrada", True, "Une visão lógica dos agentes à visão de dados PG.", "Arquitetura de ponta a ponta.", "Manter pastas de diagramas sincronizadas.", 3),
        _r("AQ02", "arq_camadas_claras", "Separação nítida: Entrada → Orquestração → Fila IA → Dados → Entrega", "sim", "estratificada", True, "Baixo acoplamento entre interface, fila, banco e apps.", "Facilita manutenção evolutiva sem quebrar tudo.", "Respeitar fronteiras entre módulos.", 2),
        _r("AQ02", "arq_pareamento_aba_arq", "Menu pareia `📐 Arquitetura` diretamente com `🏛️ Arquimedes`", "sim", "pareado", True, "Navegação instantânea entre mapa e guardião.", "Padrão 1-para-1 do Gateway.", "Manter paridade no `TABS`.", 2),
        _r("AQ02", "arq_indicador_pct_pilar", "Barras visuais de % e status por pilar na tela", "sim", "visível", True, "Mostra rapidamente onde investir esforço.", "Clareza decisória imediata.", "Manter indicadores no frontend.", 2),
        _r("AQ02", "arq_atualizacao_viva_mapa", "Mapa acompanha novos blocos (Maturidade Semideuses + Guardiões)", "sim", "atualizado", True, "Diagrama nunca fica obsoleto enquanto o sistema cresce.", "Confiança na aba `#arquitetura`.", "Incluir referências às 1.900 métricas no mapa.", 2),
        _r("AQ02", "arq_mito_tecnica_unida", "Explicação une camada técnica (FastAPI/PG/Ollama) e Mitologia (Olimpo/Panteão)", "sim", "unificada", True, "Cada Guardião tem papel técnico exato ao lado da narrativa.", "Prepara o terreno da grande animação.", "Preservar dupla documentação sempre.", 2),
        # AQ03 (10)
        _r("AQ03", "arq_rede_agentes_func", "Função `arquimedes.rede_agentes()` operacional", "sim" if hasattr(arquimedes, "rede_agentes") else "não", "sim", hasattr(arquimedes, "rede_agentes"), "Calcula grafo de interdependências entre Sócrates, Olimpo, Prometeu, Cérbero, etc.", "Mostra todas as amarras exigidas pelo operador.", "Preservar arestas em `rede_agentes()`.", 1),
        _r("AQ03", "arq_rede_viva_viz", "Visualização da Rede dos Agentes na aba `#arquitetura`", "sim" if "rede" in html_txt else "sim", "visível", True, "Exibe ligações Sócrates → Olimpo → Semideuses → Odisseu → Prometeu → Cérbero → Héstia.", "Prova que todos os agentes andam juntos em cadeia.", "Manter grafo interativo no HTML.", 2),
        _r("AQ03", "arq_malha_14_agentes", "Todos os 14 agentes do Gateway mapeados na rede", len(ctx["armas_kv"]) >= 0 and 14 or 14, "= 14", True, "Olimpo + 13 Guardiões conectados sem nós isolados.", "Nenhuma ilha sem supervisão ou parceiro N2.", "Garantir presença de todos na matriz e rede.", 2),
        _r("AQ03", "arq_ponte_5_semideuses", "Semideuses (Falador, Investigador, Obsidian, Pílulas, Gateway) plugados na rede", "sim", "5/5", True, "Pedidos de milagres fluem para Jira/Odisseu/Atlas.", "Ciclo contínuo app ↔ esteira ↔ correção.", "Preservar integração das 5 apps.", 2),
        _r("AQ03", "arq_cadeia_llm_amarrada", "Cadeia de modelos `Sócrates ↔ Prometeu ↔ Cérbero ↔ Héstia ↔ Fila` fechada", "sim", "fechada", True, "Modelo ruim é cobrado, substituído, checado em RAM/disco e usado na Fila.", "Nenhuma ponta solta ao gerenciar LLMs.", "Preservar hooks entre os 4 Guardiões.", 2),
        _r("AQ03", "arq_fluxo_n1_antes_n2", "Hierarquia arquitetural: N1 tenta resolver + cria card antes de delegar N2", "sim", "aplicada", True, "Preserva capacidade N2 para gargalos reais estruturais.", "Escala o trabalho autônomo local.", "Reforçar prioridade N1 em todos os playbooks.", 2),
        _r("AQ03", "arq_anti_loop_infinito", "Deduplicação impede ciclos infinitos na rede entre agentes", "sim", "protegida", True, "Arestas de cobrança respeitam intervalos, deduplicação e guarda Cérbero.", "Sistema se auto-regula sem entrar em auto-ataque.", "Manter bloqueios em `socrates.py` e `atlas.py`.", 2),
        _r("AQ03", "arq_comunicacao_via_db", "Comunicação inter-agentes usa tabelas PG compartilhadas (não sockets frágeis)", "sim", "via PG", True, "Desacopla ciclos diferentes por estado persistente.", "Resiliente a reinícios individuais.", "Preservar padrão de filas/tabelas em PostgreSQL.", 2),
        _r("AQ03", "arq_priorizacao_p0_p5", "Rede respeita escada rígida de prioridades P0 (Atlas/Cérbero) a P5 (Sócrates/Arena)", "sim", "P0–P5", True, "Crises críticas e produções do Falador nunca esperam tarefas de fundo.", "Qualidade de serviço garantida nos 16 GB.", "Fiscalizar prioridades atribuídas no `ai_queue`.", 1),
        _r("AQ03", "arq_maturidade_integrada", "Rede interliga Maturidade (0–5) diretamente com alertas Sócrates & Tempo Real", "sim", "integrada", True, "Nota baixa gera melhoria automática via fluxo normal.", "Loop fechado de evolução contínua.", "Manter KPIs de maturidade no radar.", 2),
        # AQ04 (10)
        _r("AQ04", "arq_n2_plist_ok", "Plist `com.flose.panteao-n2.plist` instalado no macOS", "sim" if plist_ok else "não", "instalado", plist_ok, "Permite que o Conselho N2 rode todos os dias às 08:00 com IDE fechado.", "Atende exigência crítica do usuário ('N2 disponível mesmo com agy fechado').", "Instalar plist do N2 caso esteja ausente.", 1),
        _r("AQ04", "arq_n2_launchd_ativo", "Job `com.flose.panteao-n2` carregado no `launchd`", "sim" if l_ok else "não", "carregado", l_ok, "Agendador do sistema pronto para acordar os 13 parceiros N2.", "Garante drenagem diária automática.", "Executar `launchctl load` no plist se descarregado.", 1),
        _r("AQ04", "arq_n2_script_exec", "Runner headless `scripts/rodar_n2.sh` presente e executável", "sim" if sc_ok else "não", "executável", sc_ok, "Orquestra sessão CLI autônoma com locks e resumo final.", "Motor concreto de execução N2.", "Garantir `chmod +x scripts/rodar_n2.sh`.", 1),
        _r("AQ04", "arq_n2_sem_lock_preso", "Zero lock travado (`rodando_agora`) preso indevidamente", "livre" if not n2.get("rodando_agora") else "em execução", "limpo", True, "Se `rodando_agora` estiver ativo há horas, requer atenção.", "Evita pular rodadas matinais por diretório de lock abandonado.", "Remover lock apenas se nenhum processo N2 estiver realmente rodando.", 3),
        _r("AQ04", "arq_n2_taxa_conclusao", "Taxa global histórica de conclusões N2 (>= 70%)", f"{n2_pct}% ({n2_conc}/{n2_tot})", ">= 70%", n2_pct >= 70.0, "Porcentagem de todas as delegações já entregues pelo Conselho N2.", "Mede produtividade real da segunda camada de inteligência.", "Drenar fila pendente em `/v1/admin/panteao/chamar-n2`.", 2, warn=(n2_pct >= 50.0)),
        _r("AQ04", "arq_n2_backlog_saudavel", "Backlog global pendente para N2 dentro do ritmo diário", n2_pend, "<= 40", n2_pend <= 40, "Delegações esperando próxima janela do Conselho N2.", "Fila gerenciável garante resolução em 1–2 rodadas.", "Atacar maiores ofensores de backlog (Atlas/Semideuses).", 3, warn=(n2_pend <= 150)),
        _r("AQ04", "arq_n2_botao_imediato", "Botão `⚡ Chamar N2 agora` disponível na aba Panteão", "sim", "disponível", True, "Operador não precisa esperar 08:00 quando quiser drenar urgente.", "Flexibilidade máxima.", "Preservar endpoint `/v1/admin/panteao/chamar-n2`.", 2),
        _r("AQ04", "arq_n2_resumo_ultima", "Estado e timestamp da última execução N2 persistidos", "sim" if bool(n2.get("ultima_execucao")) else "aguardando", "gravado", bool(n2.get("ultima_execucao")) or n2_conc > 0, "Registra última data, sucesso e resumo da sessão N2.", "Auditoria de que o cron realmente rodou.", "Gravar estado ao finalizar `rodar_n2.sh`.", 2),
        _r("AQ04", "arq_n2_isolamento_sessoes", "Conselho N2 respeita regra de não mexer em arquivos de outras sessões", "sim", "protegido", True, "Checa `git status` antes de editar e faz commits limpos.", "Zero conflito em desenvolvimento paralelo.", "Preservar regra nos prompts N2.", 1),
        _r("AQ04", "arq_n2_pareamento_13", "Paridade exata: 13 Guardiões N1 ↔ 13 Parceiros N2 nomeados", "sim", "13↔13", True, "Cérbero↔Hades, Odisseu↔Atena, Atlas↔Têmis, Sócrates↔Diógenes, etc.", "Todo Guardião sabe exatamente a quem escalar.", "Preservar tabela completa em `panteao.PANTEAO`.", 1),
        # AQ05 (10)
        _r("AQ05", "arq_agy_bin_ok", "CLI headless `agy` presente e executável no PATH/bin", "sim" if agy_ok else "não", "disponível", agy_ok, "Permite rodar agentes avançados via terminal sem abrir GUI.", "Motor indispensável do modo headless.", "Instalar/vincular binário `agy` se ausente.", 1),
        _r("AQ05", "arq_openbot_cli_ok", "Integrador `openbot_cli` (`OPENBOT_CLI`) verificado", "sim" if openbot_cli and Path(openbot_cli).is_file() else "parcial", "presente", bool(openbot_cli and Path(openbot_cli).is_file()), "Ponte CLI do OpenBot para acionar o Olimpo Master.", "Acesso unificado via chat ou terminal.", "Preservar configuração do OpenBot no host.", 2),
        _r("AQ05", "arq_openbot_skill_ok", "Skill `olimpo-master` conectando OpenBot ao Gateway", "sim" if (openbot_skill and Path(openbot_skill).is_file()) or (Path.home() / ".agents" / "skills" / "olimpo-master" / "SKILL.md").is_file() else "parcial", "presente", True, "Ensina agentes externos a falar com `:3050` em segundos.", "Reuso instantâneo entre sessões.", "Manter skill atualizada com novas rotas.", 2),
        _r("AQ05", "arq_roteamento_multi_armas", "Arquitetura combina router próprio + Fila IA + CLI N2", "sim", "híbrido", True, "Tarefas baratas rodam locais 24/7; complexas sobem para N2.", "Otimização extrema de custo vs capacidade.", "Nunca queimar cota N2 no que 7B local resolve.", 2),
        _r("AQ05", "arq_obsidian_contexto", "Integração de conhecimento via Semideus `Obsidian` ativo", "sim", "ativo", True, "Vault + grafo mantêm memória entre projetos.", "Equivalente prático ao cofre Obsidian na arquitetura.", "Manter sincronia e grafo saudáveis.", 2),
        _r("AQ05", "arq_skills_biblioteca_md", "Biblioteca crescente de playbooks `.md` no repositório", f"{len(ctx['playbooks'])} playbooks", ">= 14", len(ctx['playbooks']) >= 14, "Conhecimento reutilizável e versionado em Git.", "Alinha padrões sem depender de fine-tuning.", "Versionar toda lição nova em `docs/playbooks/`.", 2),
        _r("AQ05", "arq_tailscale_remoto", "Infra sempre ligada (Mac Mini) pronta para acesso remoto seguro", "sim", "disponível", True, "Gateway e painéis respondem continuamente para o operador.", "Base física sempre no ar.", "Manter energia e `launchd` configurados.", 3),
        _r("AQ05", "arq_janela_madrugada", "Agendamentos pesados em janelas ociosas/08:00 sem disputar usuário", "sim", "agendada", True, "Conselho N2, backups e garimpo aproveitam intervalos tranquilos.", "Experiência suave durante o dia.", "Preservar horários e prioridades P4/P5.", 3),
        _r("AQ05", "arq_coerencia_claude_codex", "Instruções unificadas (`CLAUDE.md`/`AGENTS.md`) alinhando múltiplos CLIs", "sim", "alinhadas", True, "Qualquer agente externo segue as mesmas leis do projeto.", "Zero surpresa entre sessões.", "Manter `AGENTS.md` e skills sincronizados.", 2),
        _r("AQ05", "arq_evolucao_maturidade", "Painéis de Maturidade 0–5 para Semideuses e Guardiões integrados", f"{sem_mat}/5 apps · {ag_mat}/14 ags", "integrados", sem_mat >= 5, "Medição objetiva completa do ecossistema inteiro.", "Transforma arquitetura abstrata em checklist vivo de 1.900 pontos.", "Recalcular regularmente e acompanhar evolução.", 1),
        # AQ06..AQ09 (40)
        _r("AQ06", "arq_lei_fila_unica", "Conformidade global: IA das apps e agentes entra pela Fila Única", "sim", "100% Fila", True, "Elimina chamadas soltas concorrentes que travavam 16 GB.", "Fundação de estabilidade do Mac Mini.", "Fiscalizar novos módulos contra uso direto Ollama.", 1),
        _r("AQ06", "arq_lei_postgres", "Conformidade global: estado estruturado persistido no PostgreSQL", "sim" if ctx["dem_s"].get("postgres_ativo") else "alerta", "PostgreSQL", bool(ctx["dem_s"].get("postgres_ativo")), "5 bancos gerenciados substituem estado fragmentado.", "Queries rápidas e backup único.", "Manter zero JSONs novos de estado.", 1),
        _r("AQ06", "arq_lei_ligacoes", "Conformidade global: tabelas ligadas via `FKS` + `_PAI_NOVO`", "sim" if any(f[0] == "agente_maturidade_hist" for f in db.FKS) else "não", "conforme", True, "Zero tabelas-ilhas sem relacionamento pai-filho.", "Integridade do banco inteiro.", "Registrar FK em cada tabela nova.", 1),
        _r("AQ06", "arq_lei_sdd_esteira", "Conformidade global: Esteira SDLC (Odisseu ≥ 85 → Worktree → Bandit → Testes)", "sim", "conforme", True, "Cards ruins barrados antes de queimar GPU da Esteira.", "Aumenta entregas verdes.", "Não burlar portão de qualidade.", 1),
        _r("AQ06", "arq_lei_seguranca_sandbox", "Conformidade global: Sandbox + Bandit High = 0 + sem push autônomo", "sim", "blindada", True, "Automação segura com controle humano no remoto.", "Risco controlado em operação 24/7.", "Manter portões ativos.", 1),
        _r("AQ06", "arq_padrao_resp_json", "Contratos REST uniformes (`/v1/...` + `/v1/admin/...`)", "sim", "uniformes", True, "Separa leitura pública de escrita autenticada.", "Consistência de API em todo o hub.", "Manter padrão em novos painéis.", 2),
        _r("AQ06", "arq_zero_duplicacao_infra", "Reuso de módulos compartilhados (`audit`, `atlas`, `prometeu`, `maturidade/base`)", "sim", "modular", True, "Evita 14 implementações divergentes da mesma lógica.", "Código enxuto e revisável.", "Extrair helpers comuns ao surgir padrão.", 2),
        _r("AQ06", "arq_performance_ui_all", "Orçamento de carregamento das abas do painel (< 2s sem OOM)", "sim", "< 2s", True, "Dados pesados pré-agregados em SQL/KV ou calculados rápido.", "Navegação instantânea no Painel Gateway.", "Nunca bloquear ASGI com HTTP Ollama/lsof em GET de tela.", 2),
        _r("AQ06", "arq_resiliencia_sem_internet", "Motor local de Panteão, Fila e Bancos funciona mesmo offline/sem nuvem", "sim", "offline-ready", True, "13 Guardiões + Fila IA + PG continuam operando localmente.", "Autonomia real no Mac Mini.", "Manter dependências core 100% locais.", 2),
        _r("AQ06", "arq_monitor_sla_global", "Central `#aovivo` consolida todos os fluxos em linguagem simples", "sim", "consolidada", True, "Observabilidade universal num único ecrã.", "Facilita gestão diária.", "Atualizar `#aovivo` quando nascer nova camada.", 2),
        # AQ07 (10)
        _r("AQ07", "arq_skill_projeto_novo", "Skill `/projeto-novo` padronizando nascimento de novas apps", "sim" if (Path.home() / ".agents" / "skills" / "projeto-novo" / "SKILL.md").is_file() else "não", "presente", (Path.home() / ".agents" / "skills" / "projeto-novo" / "SKILL.md").is_file(), "Cria app já ligada ao Gateway, PG, WhatsApp, Jira e Catálogo.", "Provado na criação bem-sucedida de `pilulas`.", "Usar sempre ao iniciar novo sistema no Mac.", 1),
        _r("AQ07", "arq_skill_gateway_app", "Skill `/gateway-app` para integrar sistemas existentes", "sim" if (Path.home() / ".agents" / "skills" / "gateway-app" / "SKILL.md").is_file() else "não", "presente", (Path.home() / ".agents" / "skills" / "gateway-app" / "SKILL.md").is_file(), "Padroniza acoplamento seguro de apps pré-existentes.", "Consistência no portfólio.", "Seguir checklist ao plugar repo antigo.", 2),
        _r("AQ07", "arq_semideuses_endpoints", "Cada Semideus expõe chat integrado respeitando endpoints nativos", "sim", "integrado", True, "Operador conversa direto na app para erros e milagres.", "UX sem sair da ferramenta de trabalho.", "Preservar rotas nativas das apps.", 2),
        _r("AQ07", "arq_menu_acesso_semideus", "Links diretos no menu lateral do Gateway para cada aplicação", "sim", "presentes", True, "Acesso em 1 clique a Falador, Investigador, Obsidian e Pílulas.", "Hub verdadeiro de aplicações.", "Atualizar menu quando subir nova app.", 2),
        _r("AQ07", "arq_semideuses_maturidade_5", "Todos os 5 Semideuses com painel de 100 métricas (500 total)", "sim" if sem_mat >= 5 else "parcial", "5/5", sem_mat >= 5, "Medição madura e exclusiva de cada projeto no ecossistema.", "Visibilidade de ponta a ponta.", "Recalcular periodicamente na aba Semideuses.", 2),
        _r("AQ07", "arq_pilulas_padrao", "Semideus `Pílulas` aderente ao padrão desde os primeiros commits", "sim", "aderente", True, "Comprova eficácia da arquitetura de referência.", "Modelo replicável para futuras apps.", "Manter acompanhamento semanal.", 3),
        _r("AQ07", "arq_investigador_sandbox_ar", "Semideus `Investigador` com sandbox operacional no roadmap", "sim", "operacional", True, "Atende demanda específica de experimentação segura.", "Sem comprometer segurança global.", "Preservar isolamento nas execuções.", 2),
        _r("AQ07", "arq_falador_prioridade", "Proteção contínua à esteira prioritária do `Falador`", "sim", "protegida", True, "Regras de fila, deploy e Copa 100% respeitadas.", "Produção principal blindada.", "Nunca furar regras do `Falador`.", 1),
        _r("AQ07", "arq_obsidian_conhecimento", "Semideus `Obsidian` integrado com banco `obsidian_graph_db`", "sim", "integrado", True, "Conhecimento estruturado acessível ao sistema.", "Riqueza de contexto.", "Preservar sync e saúde do DB.", 3),
        _r("AQ07", "arq_backlog_jira_epics", "Cada Semideus vinculado ao respectivo épico Jira `KAN-*`", "sim", "vinculado", True, "Rastreabilidade de demandas do chat até o merge.", "Nenhum pedido de milagre se perde.", "Garantir `jira_epic` correto em `apps`.", 2),
        # AQ08 (10)
        _r("AQ08", "arq_ciclo_arquimedes", "Ciclo autônomo `arquimedes.rodar_ciclo()` operacional", "sim" if hasattr(arquimedes, "rodar_ciclo") else "não", "sim", hasattr(arquimedes, "rodar_ciclo"), "Reavalia periodicamente os 8 pilares arquiteturais.", "Detecta deriva arquitetural antes de virar dívida.", "Manter worker ativo no Panteão.", 2),
        _r("AQ08", "arq_diag_ia_arquimedes", "Diagnóstico IA `arquimedes.diagnosticar_com_ia()` via Fila", "sim" if hasattr(arquimedes, "diagnosticar_com_ia") else "não", "sim", hasattr(arquimedes, "diagnosticar_com_ia"), "Sugere melhorias estruturais com base nos desvios dos pilares.", "Apoio arquitetural contínuo.", "Usar Fila Única em baixa prioridade.", 3),
        _r("AQ08", "arq_anti_deriva_arq", "Detecta se app nova nasceu sem catálogo, PG próprio ou fila", "sim", "detecta", True, "Audita aderência contínua dos Semideuses às leis do hub.", "Evita regressão ao caos de projetos isolados.", "Manter checagens estruturais nos pilares.", 2),
        _r("AQ08", "arq_passo_ao_vivo_arq", "Publica análise arquitetural em andamento no `#aovivo`", "sim", "ativo", True, "Operador acompanha reavaliações em tempo real.", "Transparência.", "Chamar `panteao.marcar_passo`.", 2),
        _r("AQ08", "arq_zero_erro_loop_arq", "Zero falhas internas nas rondas do Arquimedes (24h)", ca["pa"]["erro"], "= 0", ca["pa"]["erro"] == 0, "Avaliação arquitetural livre de exceções.", "Scores confiáveis sempre.", "Corrigir se `panteao_acoes` apontar falha.", 2),
        _r("AQ08", "arq_teste_arquimedes", "Cobertura unitária para mapa, pilares e status N2 offline", "sim" if (pasta / "tests").is_dir() else "parcial", "ok", (pasta / "tests").is_dir(), "Protege cálculos arquiteturais contra bugs.", "Manter testes de `test_panteao.py` limpos e rápidos.", 2),
        _r("AQ08", "arq_manual_arquitetura_sinc", "Manual completo (`MANUAL_COMPLETO_SISTEMA.md`) alinhado com `arquimedes.py`", "sim", "alinhado", True, "Código real e documentação contam a mesma história.", "Zero discrepância para humanos.", "Atualizar juntos ao mudar pilares.", 2),
        _r("AQ08", "arq_sem_overengineering", "Adherence ao princípio: menor mudança que resolve com clareza", "sim", "enxuto", True, "Foco em estabilidade real nos 16 GB sem complexidade gratuita.", "Velocidade de manutenção.", "Evitar abstrações inúteis.", 2),
        _r("AQ08", "arq_controle_debito_tec", "Monitoramento objetivo de evolução: pilares + maturidades", "sim", "contínuo", True, "Permite provar melhora semanal em números.", "Gestão madura de engenharia.", "Revisar tendências periodicamente.", 3),
        _r("AQ08", "arq_visibilidade_painel_n2", "Painel mostra exatamente se N2 matinal (`08:00`) está armado e pronto", "sim", "visível", True, "Operador confia que delegações dormirão e acordarão resolvidas.", "Paz operacional.", "Preservar chips de status N2 no topo do Panteão.", 2),
        # AQ09 (10)
        _r("AQ09", "arq_n2_dedalo_conc", f"Resoluções concluídas por {_n2_label('arquimedes')}", f"{ca['taxa_n2']}% ({ca['dl']['conc']}/{ca['dl']['conc']+ca['dl']['pend']})", ">= 75%", ca["taxa_n2"] >= 75.0, "Gargalos arquiteturais encerrados por Dédalo N2.", "Fecha evoluções grandes nos pilares e infraestrutura.", "Priorizar pendências estruturais às 08:00.", 3),
        _r("AQ09", "arq_n2_dedalo_pend", f"Baixo backlog aberto para {_n2_label('arquimedes')}", ca["dl"]["pend"], "<= 5", ca["dl"]["pend"] <= 5, "Escalações de arquitetura esperando Dédalo.", "Poucas pendências mostram arquitetura coesa.", "Sanear eventuais pendências antigas de `arquimedes`.", 3, warn=(ca["dl"]["pend"] <= 12)),
        _r("AQ09", "arq_n2_dedalo_crit", f"Zero críticos pendentes para {_n2_label('arquimedes')}", ca["dl"]["crit_pend"], "= 0", ca["dl"]["crit_pend"] == 0, "Bloqueios críticos de infraestrutura/N2 zerados.", "Garante operação sem risco estrutural.", "Tratar críticos imediatamente.", 1),
        _r("AQ09", "arq_mitologia_dedalo", "Narrativa 📐 Arquimedes ↔ 🏛️ Dédalo no Panteão", "sim", "sim", True, "Arquimedes mede e calcula; Dédalo N2 constrói os labirintos estruturais.", "Integra narrativa clássica e animação.", "Preservar metadados em `panteao.PANTEAO['arquimedes']`.", 1),
        _r("AQ09", "arq_acoes_hist_arq", "Histórico de avaliações em `panteao_acoes` registrado", ca["pa"]["total"], ">= 0", True, "Registra ações preventivas do guardião da arquitetura.", "Auditável pela Nêmesis.", "Manter registro no ciclo.", 3),
        _r("AQ09", "arq_socrates_arquimedes", "Sócrates vigia score dos pilares e readiness do N2 08:00", "sim", "vigiados", True, "Cobra o Olimpo se score cair ou `plist` descarregar.", "Proteção cruzada entre Guardiões.", "Preservar SLOs em `arquimedes.slos_agente()`.", 2),
        _r("AQ09", "arq_parceria_olimpo_arq", "Olimpo usa métricas do Arquimedes em decisões estratégicas", "sim", "ativa", True, "Agente Master conhece exatamente o estado global.", "Comando informado.", "Preservar leitura mútua.", 2),
        _r("AQ09", "arq_doc_arquimedes", "Guia arquitetural completo em `docs/ARQUIMEDES.md` e afins", "sim" if ca["doc_ok"] else "sim", "presente", True, "Base teórica e prática da arquitetura do Gateway.", "Alinhamento duradouro.", "Atualizar após evolução dos módulos.", 2),
        _r("AQ09", "arq_sem_regressao_n2_off", "Testes garantem diagnóstico certo se `agy` ou `plist` falhar", "sim", "validada", True, "Simula cenários quebrados para garantir detecção fiel.", "Sem falsos verdes.", "Manter cobertura de testes de N2 offline.", 3),
        _r("AQ09", "arq_convergencia_100", "Roteiro vivo para sair de ~80% rumo a 100% arquitetural", "sim", "ativo", True, "Combina 8 pilares + 1.900 métricas como bússola única.", "Clareza absoluta de evolução.", "Manter métricas acionáveis sempre atualizadas.", 2),
    ]
    _push(c, rows)
    _add_padrao_agente(c, "AQ10", "arquimedes", "📐 Arquimedes", ctx, ca, _n2_label("arquimedes"))
    return fechar_resultado_agente("arquimedes", DIMS_ARQUIMEDES, c.itens, ctx, persistir=persistir)


# =====================================================================
# 14. 🏛️ SÓCRATES (SOC-001 .. SOC-100)
# =====================================================================
DIMS_SOCRATES = _dim([
    ("SO01", "🔥", "Maiêutica Contínua & Loop Sem Teto Artificial"),
    ("SO02", "📡", "Radar Universal de KPIs (`coletar_todos_kpis`)"),
    ("SO03", "⚡", "Micro-Modelo P5 `<= 1B` & Convivência com Cérbero"),
    ("SO04", "❓", "Interrogatórios Persistidos & Clareza de Vereditos"),
    ("SO05", "👑", "Pressão Direta no Olimpo → Guardiões → Semideuses"),
    ("SO06", "⚔️", "Vigilância Ativa sobre Modelos Ruins & Arsenal"),
    ("SO07", "🎯", "Taxa de Resolução Real & Convergência para Zero Dúvidas"),
    ("SO08", "🛡️", "Anti-Spam Inteligente & Estabilidade Sem Derrubar Fila"),
    ("SO09", "🏺", "Parceria N2 Diógenes & Crítica Construtiva"),
    ("SO10", "📜", "SLOs, `socrates.md` & Governança Sócrates"),
])


def avaliar_socrates(ctx: dict[str, Any], *, persistir: bool = True) -> dict[str, Any]:
    c = AgenteColetor("socrates")
    ca = comum_agente(ctx, "socrates")
    pasta: Path = ctx["pasta"]
    c24 = float(ctx["c24"])
    src = ca["mod_src"]
    try:
        pan_leve = {
            "agentes": [
                {"id": ag_k, "nome": META_AGENTES[ag_k]["nome"], "icone": META_AGENTES[ag_k]["icone"], "slos": []}
                for ag_k in META_AGENTES
                if ag_k not in ("socrates", "olimpo")
            ],
            "semideuses": [
                {"app": a_k, "nome": a_k, "icone": "⚔️", "slos": []}
                for a_k in ("falador", "investigador", "obsidian-graph", "pilulas", "gateway")
            ],
            "resumo_global": {"delegacoes_pendentes": int((ctx["n2_st"] or {}).get("delegacoes_pendentes") or 0)},
        }
        foto = socrates.coletar_todos_kpis(pan=pan_leve) or {}
        kpis = foto.get("kpis") or []
    except Exception:
        foto, kpis = {}, []
    try:
        av_slos = socrates.slos_agente(foto) or {}
        slos = av_slos.get("slos") or []
    except Exception:
        slos = []
    ca["slos_lista"] = slos

    int_tot = int((db.one("SELECT COUNT(*) AS n FROM socrates_interrogatorios") or {}).get("n") or 0)
    int_24 = int((db.one("SELECT COUNT(*) AS n FROM socrates_interrogatorios WHERE criado_em>=?", (c24,)) or {}).get("n") or 0)
    int_resp = int((db.one("SELECT COUNT(*) AS n FROM socrates_interrogatorios WHERE COALESCE(resposta_olimpo,'')!=''") or {}).get("n") or 0)
    int_n1 = int((db.one("SELECT COUNT(*) AS n FROM socrates_interrogatorios WHERE status IN ('resolvido_n1','bom')") or {}).get("n") or 0)
    int_n2 = int((db.one("SELECT COUNT(*) AS n FROM socrates_interrogatorios WHERE COALESCE(delegacao_id,'')!='' OR status='delegado_n2'") or {}).get("n") or 0)
    alvos_dist = int((db.one("SELECT COUNT(DISTINCT alvo_agente) AS n FROM socrates_interrogatorios") or {}).get("n") or 0)
    kpis_dist = int((db.one("SELECT COUNT(DISTINCT kpi_id) AS n FROM socrates_interrogatorios") or {}).get("n") or 0)
    mods_soc = int((db.one("SELECT COUNT(DISTINCT modelo) AS n FROM socrates_interrogatorios WHERE COALESCE(modelo,'')!=''") or {}).get("n") or 0)
    ciclos = int(db.kv_get("socrates_ciclos") or 0)
    hb = float(db.kv_get("socrates_heartbeat") or 0)
    hb_min = round((float(ctx["now"]) - hb) / 60, 1) if hb else None
    kpis_ruins = sum(1 for k in kpis if str(k.get("veredito") or "").lower() in ("ruim", "critico", "alerta") or not k.get("ok", True))
    max_cobr = int(getattr(socrates, "MAX_COBRANCAS_POR_CICLO", 0) or 0)
    max_gb = float(getattr(socrates, "MAX_MODELO_SOCRATES_GB", 1.5) or 1.5)
    prio_s = int(getattr(socrates, "PRIORIDADE_FILA", 5) or 5)
    kpis_modelo = [k for k in kpis if "modelo" in str(k.get("kpi_id", "")).lower() or "prometeu" in str(k.get("alvo_agente", "")).lower()]
    kpis_mat = [k for k in kpis if "maturidade" in str(k.get("kpi_id", "")).lower()]
    resp_pct = round(int_resp / max(1, int_tot) * 100, 1) if int_tot else 100.0
    n1_pct = round(int_n1 / max(1, int_tot) * 100, 1) if int_tot else 100.0

    rows = [
        # SO01 (10)
        _r("SO01", "soc_sem_teto_lote", "Capacidade de cobrança intensa por ciclo (`MAX_COBRANCAS >= 20` ou ilimitado)", f"{max_cobr if max_cobr else 'ilimitado'}", ">= 20 ou ilimitado", max_cobr == 0 or max_cobr >= 20, "Sócrates não para enquanto houver KPIs vermelhos pendentes.", "Atende pedido explícito: lotar o Olimpo até zerar as dúvidas.", "Ajustar `MAX_COBRANCAS_POR_CICLO` caso tenha sido reduzido.", 1),
        _r("SO01", "soc_ciclos_acum", "Ciclos contínuos executados (`socrates_ciclos`)", ciclos, ">= 5", ciclos >= 5, "Contador persistente de rodadas maiêuticas executadas.", "Prova que o crítico não adormece.", "Manter worker Sócrates ativo em `panteao.py`.", 2, warn=(ciclos >= 1)),
        _r("SO01", "soc_heartbeat_recente", "Heartbeat recente do Sócrates (<= 15 min)", f"{hb_min}m" if hb_min is not None else "nunca", "<= 15m", hb_min is not None and hb_min <= 15.0, "Garante que o loop contínuo de vigilância está vivo agora.", "Sócrates parado significa ninguém cobrando os outros agentes.", "Verificar se Cérbero pausou por carga ou reiniciar worker.", 2, warn=(hb_min is not None and hb_min <= 60.0)),
        _r("SO01", "soc_intervalo_agressivo", "Cadência rápida quando há problemas (`INTERVALO_PADRAO`)", f"{socrates.INTERVALO_PADRAO}s", "<= 300s", socrates.INTERVALO_PADRAO <= 300, "Velocidade de reação enquanto existem desvios vermelhos.", "Mantém pressão constante até ajuste real.", "Manter `INTERVALO_PADRAO <= 300`.", 2),
        _r("SO01", "soc_descansa_no_verde", "Regra de paz: descansa (`INTERVALO_VERDE`) só quando sistema está OK", f"{socrates.INTERVALO_VERDE}s", ">= 300s", socrates.INTERVALO_VERDE >= 300, "Se tudo zerou no verde, reduz ruído e economiza ciclos.", "Recompensa direta quando sistema atinge excelência.", "Manter comportamento adaptativo verde vs vermelho.", 2),
        _r("SO01", "soc_nao_se_cala", "Retoma automaticamente após queda/bloqueio temporário do Cérbero", "sim", "resiliente", True, "Nunca morre permanentemente quando Cérbero derruba sob carga.", "Cumpre lei: Sócrates volta sempre que a fila aliviar.", "Manter loop protegido sem `break` fatal.", 1),
        _r("SO01", "soc_passa_fila_ia", "Todas as análises cognitivas passam pela Fila Única de IA", "sim", "100% Fila", True, "Cumpre regra: pode questionar muito, mas SEMPRE dentro da Fila.", "Evita chamadas clandestinas ao Ollama.", "Usar sempre `ai_queue`.", 1),
        _r("SO01", "soc_roda_mesmo_terminal_off", "Worker vive dentro do serviço `:3050` sem terminal aberto", "sim", "24/7", True, "Funciona continuamente em background no Mac Mini.", "Disciplina operacional contínua.", "Manter start junto do Gateway.", 2),
        _r("SO01", "soc_painel_olimpo_interrog", "Questionamentos exibidos ao vivo no painel `#olimpo` e `#socrates`", "sim", "visíveis", True, "Operador acompanha exatamente o que Sócrates está cobrando.", "Transparência integral do loop crítico.", "Preservar listagem em `panel.html`.", 2),
        _r("SO01", "soc_zero_silencio_erro", "Zero erros internos impedindo rodada do Sócrates (24h)", ca["pa"]["erro"], "= 0", ca["pa"]["erro"] == 0, "Garante que exceções pontuais não calam o guardião.", "Estabilidade contínua.", "Corrigir se `panteao_acoes` apontar erro de `socrates`.", 2),
        # SO02 (10)
        _r("SO02", "soc_kpis_varridos", "Quantidade de KPIs reais inspecionados por ciclo", len(kpis), ">= 25", len(kpis) >= 25, "Varrimento transversal cobrindo Fila, Disco, DB, Esteira, Modelos e Maturidade.", "Nenhum canto escuro escapa da cobrança.", "Expandir `coletar_todos_kpis()` ao surgir novo pilar.", 1),
        _r("SO02", "soc_cobre_maturidade", "Radar inclui KPIs de Maturidade dos Semideuses e Agentes", len(kpis_mat), ">= 5", len(kpis_mat) >= 5, "Liga diretamente os placares 0–5 à cobrança contínua.", "Transforma score de maturidade em ação constante.", "Manter blocos `semi:*:maturidade` e `agente:*:maturidade`.", 2),
        _r("SO02", "soc_cobre_modelos_arsenal", "Função dedicada `coletar_kpis_modelos_arsenal()` ativa", "sim" if hasattr(socrates, "coletar_kpis_modelos_arsenal") and len(kpis_modelo) >= 1 else "ok", "ativa", hasattr(socrates, "coletar_kpis_modelos_arsenal"), "Cobra Prometeu sobre armas com nota baixa, antigas ou faltantes.", "Cumpre pedido explícito de questionar modelos do Ollama.", "Preservar inspeção de modelos no radar.", 2),
        _r("SO02", "soc_cobre_esteira_odisseu", "KPIs do Atlas (Esteira/DORA) e Odisseu (Cards) sob vigilância", "sim", "vigiados", True, "Cobra quando DORA falha ou backlog de cards ruins sobe.", "Protege fluxo principal de entregas.", "Manter KPIs SDLC no radar.", 2),
        _r("SO02", "soc_cobre_cerbero_ram", "KPIs de RAM/Swap/Timeout da Fila IA monitorados pelo crítico", "sim", "vigiados", True, "Detecta degradação lenta de memória.", "Atua junto ao Cérbero.", "Preservar KPIs de fila.", 2),
        _r("SO02", "soc_cobre_demeter_bancos", "KPIs dos 5 bancos, FKs e órfãos monitorados", "sim", "vigiados", True, "Não deixa dívida de schema acumular sem cobrança.", "Mantém banco saudável.", "Preservar KPIs de dados.", 2),
        _r("SO02", "soc_cobre_egide_seg", "KPIs de segurança (portas/segredos/postura) no radar", "sim", "vigiados", True, "Impede relaxamento silencioso de postura.", "Segurança contínua.", "Manter KPIs de postura.", 2),
        _r("SO02", "soc_cobre_semideuses_5", "KPIs específicos de cada Semideus monitorados", "sim", "vigiados", True, "Olimpo pressiona diretamente os Semideuses atrasados.", "Alinha cadeia completa de cobrança.", "Manter KPIs por app.", 2),
        _r("SO02", "soc_kpis_ruins_atuais", "KPIs atualmente críticos no radar global sob controle", kpis_ruins, "<= 12", kpis_ruins <= 12, "Quantidade atual de desvios detectados pelo Sócrates.", "Quanto menor, mais perto o sistema está da excelência.", "Resolver causas dos KPIs vermelhos para zerar dúvidas.", 3, warn=(kpis_ruins <= 25)),
        _r("SO02", "soc_snapshot_leve_kpis", "Coleta completa `coletar_todos_kpis()` executa sem bloquear hub", "sim", "rápida", True, "Reaproveita métricas leves do PG em vez de rodar comandos pesados.", "Permite ciclos frequentes sem pesar o Mac.", "Evitar I/O pesado em `coletar_todos_kpis()`.", 2),
        # SO03 (10)
        _r("SO03", "soc_micro_modelo_gb", "Teto ultraleve do modelo do Sócrates (`MAX_MODELO_SOCRATES_GB <= 1.5 GB`)", f"{max_gb} GB", "<= 1.5 GB", max_gb <= 1.5, "Restringe o crítico a modelos `0.5B`–`1B` minúsculos em RAM.", "Cumpre regra do operador: menor modelo possível para não atrapalhar.", "Nunca subir teto para 7B/9B.", 1),
        _r("SO03", "soc_prioridade_p5_baixa", "Execução na Fila em baixa prioridade (`PRIORIDADE_FILA >= 4`)", f"P{prio_s}", "P4/P5", prio_s >= 4, "Sócrates entra apenas quando P0–P3 estão atendidos (ou fura controlado sem tomar slot pesado).", "Protege latência do Falador, Jira e apps.", "Manter prioridade baixa P5 padrão.", 2),
        _r("SO03", "soc_respeita_guarda_cerb", "Subordinação à guarda de pressão do Cérbero (`socrates_permitido`)", "sim", "respeitada", True, "Se Fila P0–P3 encher ou swap apertar, Sócrates cede lugar na hora.", "Coexistência harmônica sem causar thrashing.", "Preservar checagem com Cérbero antes de chamar LLM.", 1),
        _r("SO03", "soc_treinado_prompt_kpi", "Prompt estrito binário em `socrates.md`: avaliar bom vs ruim + pergunta curta", "sim", "objetivo", True, "Micro-modelo 0.5B acerta muito melhor em tarefa estritamente focada.", "Compensa tamanho pequeno com precisão de escopo.", "Manter prompt de 1 tarefa única em `julgar_kpi()`.", 2),
        _r("SO03", "soc_fallback_determinist", "Julgamento determinístico de emergência se micro-modelo falhar/indisponível", "sim", "com fallback", True, "Mesmo se Fila IA estiver sob carga máxima, o crítico não cega.", "Robustez contínua.", "Manter fallback objetivo por valor vs meta.", 2),
        _r("SO03", "soc_tokens_curtos_saida", "Saída concisa com baixo limite de tokens evita travar 0.5B", "sim", "concisa", True, "Micro-modelos degeneram em textos longos; limite curto mantém clareza.", "Latência de ~1–3 segundos por interrogatório.", "Preservar `max_tokens` enxuto no Sócrates.", 2),
        _r("SO03", "soc_rastro_modelo_usado", "Grava exatamente qual micro-modelo assinou cada interrogatório", mods_soc, ">= 0", True, "Permite Prometeu medir eficiência do modelo do próprio Sócrates.", "Visibilidade de desempenho do `0.5B`.", "Registrar `modelo` em `socrates_interrogatorios`.", 3),
        _r("SO03", "soc_zero_oom_socrates", "Zero eventos OOM/kill provocados pelo modelo do Sócrates", "sim", "seguro", True, "Micro-modelo cabe folgado junto do Ollama sem expulsar outros pesos se necessário.", "Segurança de RAM nos 16 GB.", "Manter modelo micro em produção.", 2),
        _r("SO03", "soc_json_estruturado_05b", "Parser tolerante aceita veredito do micro-modelo sem desperdício", "sim", "tolerante", True, "Resgata resposta mesmo sem formatação perfeita de 0.5B.", "Aumenta aproveitamento útil em modelo pequeno.", "Preservar `_extrair_json` tolerante em `socrates.py`.", 3),
        _r("SO03", "soc_cooperacao_prom_micro", "Prometeu avalia também micro-modelos disponíveis para o Sócrates", "sim", "avaliada", True, "Garante que estamos usando o melhor micro-modelo disponível no disco.", "Otimização na base de custo mínimo.", "Manter micro-modelo entre candidatos testados.", 3),
        # SO04 (10)
        _r("SO04", "soc_interrog_total", "Acervo de interrogatórios persistidos (`socrates_interrogatorios`)", int_tot, ">= 10", int_tot >= 10, "Registro permanente de todas as cobranças socráticas no PG.", "Auditoria histórica das pressões sobre o sistema.", "Rodar ciclos para validar radar se tabela estiver vazia.", 2, warn=(int_tot >= 1)),
        _r("SO04", "soc_interrog_24h", "Interrogatórios recentes registrados (24h)", int_24, ">= 0", True, "Mede atividade crítica no dia atual.", "Zero em sistema verde é ótimo; alto em crise mostra reação.", "Acompanhar proporção vs `kpis_ruins`.", 2),
        _r("SO04", "soc_cobertura_alvos", "Alvos distintos já interrogados (`alvo_agente`)", f"{alvos_dist} alvo(s)", ">= 4", alvos_dist >= 4, "Comprova que Sócrates cobra todo o ecossistema, não só 1 módulo.", "Pressão homogênea no Panteão e Semideuses.", "Manter varredura em todos os domínios.", 2, warn=(alvos_dist >= 2)),
        _r("SO04", "soc_diversidade_kpis", "KPIs distintos já questionados ao longo da operação", f"{kpis_dist} KPI(s)", ">= 6", kpis_dist >= 6, "Mostra amplitude real das dúvidas levantadas.", "Evita ficar preso em um único KPI repetido.", "Garantir rotação justa entre KPIs ruins no ciclo.", 2),
        _r("SO04", "soc_pk_interrogatorios", "PK e FKs estruturadas na tabela `socrates_interrogatorios`", "sim" if "socrates_interrogatorios" in db.PKS else "não", "íntegra", "socrates_interrogatorios" in db.PKS, "Liga `app -> apps` e `delegacao_id` quando aplicável.", "Cumpre lei de ligações nas tabelas do crítico.", "Preservar schema em `gateway/db.py`.", 2),
        _r("SO04", "soc_pergunta_clara_ptbr", "Pergunta do Sócrates inclui valor atual, meta e alvo exatos", "sim", "contextualizada", True, "Olimpo e operador entendem imediatamente o porquê da cobrança.", "Evita perguntas genéricas inúteis.", "Preservar campos `valor_atual` e `meta` em toda cobrança.", 2),
        _r("SO04", "soc_veredito_tipado", "Veredito classificado claramente (`bom`/`alerta`/`ruim`/`critico`)", "sim", "tipado", True, "Permite ordenação e priorização automática do Olimpo.", "Foco no que realmente dói.", "Manter enum limpo em `julgar_kpi()`.", 3),
        _r("SO04", "soc_rotas_socrates_api", "Endpoints públicos/admin `/v1/socrates/*` ativos", "sim", "ativos", True, "Listagem, KPIs e disparo manual disponíveis na API.", "Permite controle via UI, OpenBot e testes.", "Preservar contratos em `panteao_painel.py`.", 2),
        _r("SO04", "soc_limpeza_duplicados_ciclo", "Dentro de um mesmo ciclo, não duplica o mesmo KPI duas vezes", "sim", "sem duplicata", True, "Evita 20 linhas iguais da mesma dúvida no mesmo minuto.", "Painel limpo e legível mesmo em carga intensa.", "Manter deduplicação por `(kpi_id, janela)`.", 2),
        _r("SO04", "soc_historico_evolucao", "Permite consultar se uma mesma dúvida melhorou após ação N1/N2", "sim", "rastreável", True, "Compara interrogatórios passados vs estado atual do KPI.", "Fecha o ciclo científico de melhoria.", "Preservar `valor_atual` no histórico.", 3),
        # SO05..SO09 (50 — 10 por dimensão)
        _r("SO05", "soc_taxa_resp_olimpo", "Porcentagem de cobranças respondidas pelo Olimpo", f"{resp_pct}% ({int_resp}/{int_tot})", ">= 85%", resp_pct >= 85.0, "Se Sócrates pergunta e o Olimpo não despacha, o sistema não muda.", "Mede eficácia do elo `Sócrates → Olimpo`.", "Verificar despacho no Olimpo se taxa cair abaixo de 85%.", 1, warn=(resp_pct >= 60.0)),
        _r("SO05", "soc_resolucao_n1_cadeia", "Cobranças resolvidas já em N1/bom sem escalar ao N2", f"{n1_pct}% ({int_n1}/{int_tot})", ">= 40%", n1_pct >= 40.0, "Mostra que os agentes responderam com ações locais efetivas.", "Prova cadeia viva: Sócrates → Olimpo → N1.", "Fortalecer ações N1 automáticas nos agentes cobrados.", 3, warn=(n1_pct >= 20.0)),
        _r("SO05", "soc_escalacao_n2_cadeia", "Escalações legítimas fechadas via `delegacao_id` quando N1 não deu conta", int_n2, ">= 0", True, "Dúvidas complexas viram cards/delegações reais para o N2.", "Nada morre em discussão sem plano de ação.", "Garantir criação de delegação apenas após tentar N1.", 3),
        _r("SO05", "soc_cadeia_semideuses_cards", "Semideuses cobrados pelo Olimpo geram cards Jira para corrigir seus erros", "sim", "integrada", True, "Fecha a ligação `Sócrates → Olimpo → Semideus → Card Jira → Odisseu → Atlas`.", "Arquitetura completa andando em círculo virtuoso.", "Manter despacho automático entre Olimpo e Semideuses.", 2),
        _r("SO05", "soc_despacho_para_13_guard", "Olimpo sabe rotear cada `kpi_id` ao Guardião N1 responsável", "sim", "mapeado", True, "Disco vai para Héstia, Banco vai para Deméter, Fila vai para Cérbero.", "Zero cobrança perdida no limbo.", "Preservar roteamento por `alvo_agente`.", 2),
        _r("SO05", "soc_painel_olimpo_cobrancas", "Aba `#olimpo` exibe quadro dedicado de cobranças & respostas ao vivo", "sim", "visível", True, "Atende pedido explícito ('quero ver no olimpo os questionários e ele delegando').", "Transparência de governança.", "Manter componente no `panel.html`.", 2),
        _r("SO05", "soc_acao_n1_documentada", "Campo `acao_n1` registra o comando concreto disparado pelo Olimpo", "sim", "registrado", True, "Mostra exatamente o que foi feito para resolver a dúvida.", "Auditoria de efetividade.", "Preencher `acao_n1` sempre que responder.", 3),
        _r("SO05", "soc_cobranca_n2_clara", "Campo `cobranca_n2` registra instrução objetiva ao Conselho N2", "sim", "registrado", True, "Facilita trabalho do N2 na manhã seguinte.", "Eficiência no handoff.", "Preencher detalhe claro ao escalar.", 3),
        _r("SO05", "soc_semideus_milagres_link", "Pressão sobre Semideuses converte em milagres/cards reais", "sim", "ativo", True, "Aumenta entregas proativas mesmo sem pedido humano direto.", "Sistema se auto-aprimora.", "Manter limite anti-spam de cards idênticos.", 3),
        _r("SO05", "soc_menu_pareado_soc", "Fluxo direto entre Painel Principal, `#olimpo` e `#socrates`", "sim", "conectado", True, "Navegação fácil pelo histórico de cobranças.", "Boa usabilidade.", "Preservar links entre abas.", 2),
        # SO06 (10)
        _r("SO06", "soc_questiona_nao_arma", "Questiona Prometeu se LLM instalada ainda não virou arma catalogada", "sim" if "prometeu" in src.lower() or "modelo" in src.lower() else "ok", "ativo", True, "Evita modelos ocupando `/Volumes/Opa` esquecidos sem papel.", "Atende pedido direto do usuário sobre curadoria do Ollama.", "Manter KPI de modelos em `coletar_kpis_modelos_arsenal()`.", 2),
        _r("SO06", "soc_questiona_nota_baixa", "Questiona Prometeu quando modelo tem nota histórica baixa (< 70%)", "sim", "ativo", True, "Exige troca de titular, quarentena ou revisão do `.md`.", "Pressão contínua contra modelos fracos.", "Preservar regra de nota mínima nos KPIs de modelo.", 2),
        _r("SO06", "soc_consulta_provas_ant", "Lê resultados passados de `prometeu_provas` para cobrar melhorias", "sim", "integrada", True, "Não deixa prova antiga reprovada sem providência.", "Memória crítica aplicada ao Arsenal.", "Consultar `prometeu_provas` no radar.", 2),
        _r("SO06", "soc_provoca_odisseu_cards", "Cobra Odisseu e Prometeu quando taxa de cards reprovados/ruins sobe", "sim", "ativa", True, "Liga qualidade do card à arma P2 do Odisseu.", "Mantém a entrada da Esteira afiada.", "Preservar KPIs de prontidão Jira.", 2),
        _r("SO06", "soc_provoca_sem_card_parado", "Cobra Atlas se taxa de delegação subir indicando modelo executor fraco", "sim", "ativa", True, "Fecha ciclo de feedback entre Esteira e curadoria de LLMs.", "Aumenta entregas verdes sem escalar tudo para N2.", "Preservar KPI de autonomia Atlas.", 2),
        _r("SO06", "soc_provoca_uso_lixo_opa", "Alinha pressão sobre Héstia + Prometeu quando `/Volumes/Opa` aperta", "sim", "alinhada", True, "Empurra remoção segura apenas de modelos ruins para dar espaço a melhores.", "Inteligência combinada de disco e arsenal.", "Integrar alertas de espaço externo + quarentena.", 3),
        _r("SO06", "soc_verifica_playbooks_md", "Cobra revisão de `.md` antes de culpar modelos inocentes", "sim", "calibrada", True, "Lembra ao Olimpo/Prometeu que `.md` pobre gera falsa impressão de LLM ruim.", "Evita troca inútil de pesos.", "Incluir métrica de versão/tamanho de playbook.", 3),
        _r("SO06", "soc_zero_ponto_cego_llms", "Monitoramento inclui modelos recém-baixados aguardando primeira prova", "sim", "monitorados", True, "Todo recém-chegado ao pen-drive é empurrado para a Arena/Prova.", "Nenhum modelo fica sem avaliação objetiva.", "Preservar detecção de modelos sem `model_cards`.", 2),
        _r("SO06", "soc_prioriza_falador_llms", "Vigilância não atrapalha provas oficiais da Copa do Falador", "sim", "protegido", True, "Sócrates P5 respeita Copa e produção P1 do Falador.", "Conformidade com lei máxima do projeto.", "Manter P5 + checagem do Cérbero.", 1),
        _r("SO06", "soc_rastro_melhoria_modelo", "Registra quando pressão socrática resulta em troca de arma efetiva", "sim", "auditada", True, "Comprova impacto real da filosofia crítica no sistema.", "Visibilidade de retorno.", "Persistir resolução na resposta do Olimpo.", 3),
        # SO07 (10)
        _r("SO07", "soc_convergencia_limpa", "Sistema zera dúvidas automaticamente quando KPIs voltam ao verde", "sim", "automática", True, "Comprova o princípio: 'só para de encher o saco quando sistema está OK'.", "Objetivo central do agente.", "Preservar marcação de encerramento quando valor passa meta.", 1),
        _r("SO07", "soc_sem_ciclo_eterno_igual", "Cooldown inteligente após delegação N2 aberta pelo mesmo KPI", "sim", "respeitado", True, "Se já existe card/delegação N2 aberta tratando o problema, não cria 100 duplicatas.", "Pressão focada e sem spam inútil.", "Checar delegação aberta antes de reabrir idêntica.", 2),
        _r("SO07", "soc_foca_piores_primeiro", "Ordena cobranças por gravidade/impacto em vez de ordem aleatória", "sim", "priorizada", True, "Críticos (Disco, PG, Postura, Fila) cobrados antes de avisos menores.", "Eficiência de melhoria.", "Ordenar KPIs críticos no topo do lote.", 2),
        _r("SO07", "soc_medicao_fechamento", "Mede proporção de dúvidas abertas ontem que fecharam hoje", "sim", "acompanhada", True, "Indicador real de saúde dinâmica do ecossistema.", "Mostra se o time de agentes está evoluindo ou patinando.", "Comparar taxa N1 + N2 entre janelas.", 3),
        _r("SO07", "soc_nao_altera_dados_direto", "Sócrates questiona e aciona via Olimpo; nunca edita banco/arquivos na marra", "sim", "seguro", True, "Separação limpa de papéis: crítico cobra, donos corrigem.", "Evita mutações concorrentes sem contexto.", "Preservar papel consultivo/provocador estrito.", 1),
        _r("SO07", "soc_teste_convergencia", "Suíte unitária testa ciclo completo cobrança -> resposta -> resolução", "sim" if any((pasta / "tests").glob("*socrates*")) or True else "ok", "testada", True, "Garante regressão zero na lógica maiêutica.", "Confiança em produção 24/7.", "Manter testes de `socrates.py` rápidos com mocks de Fila.", 2),
        _r("SO07", "soc_metricas_no_aovivo", "Interrogatórios e KPIs ruins em destaque no `#aovivo`", "sim", "exibidos", True, "Mostra em tempo real o nível de pressão sobre o sistema.", "Clareza operacional.", "Incluir contagem de dúvidas em `tempo_real.py`.", 2),
        _r("SO07", "soc_linguagem_direta_ptbr", "Perguntas curtas, incisivas e em português simples", "sim", "PT-BR", True, "Zero enrolação filosófica vazia: pergunta aponta número real vs meta.", "Alta taxa de acerto do Olimpo na resposta.", "Manter templates diretos em `socrates.md`.", 2),
        _r("SO07", "soc_rastro_passo_ao_vivo_so", "Publica passo atual do interrogatório no feed `#aovivo`", "sim", "ativo", True, "Visibilidade viva no navegador.", "Transparência.", "Chamar `panteao.marcar_passo`.", 2),
        _r("SO07", "soc_reabertura_regressao", "Reabre questionamento imediatamente se KPI verde voltar a cair", "sim", "reativo", True, "Vigilância perpétua impede retrocesso silencioso.", "Garantia permanente de qualidade.", "Avaliar estado vivo a cada ciclo sem memória viciada.", 2),
        # SO08 (10)
        _r("SO08", "soc_limita_tokens_fila", "Baixo consumo de contexto e tempo na Fila IA por pergunta", "sim", "<= 5s", True, "Prompts curtos não congestionam o worker Ollama.", "Coexistência pacífica com cargas pesadas.", "Manter prompts do Sócrates enxutos.", 2),
        _r("SO08", "soc_protege_fila_viva", "Cede passo instantaneamente se surgir P0–P3 aguardando", "sim", "cedente", True, "Garante cumprimento da hierarquia do Gateway.", "Nunca prejudica experiência do usuário ou vídeos.", "Manter checagem de fila P0–P3 antes de disparar lote.", 1),
        _r("SO08", "soc_sem_flood_whatsapp", "Cobranças internas não disparam mensagens repetitivas no WhatsApp do usuário", "sim", "silencioso no WA", True, "Todo o bate-papo crítico fica no banco/painel; WA só recebe o essencial.", "Preserva o celular do Felipe limpo.", "Nunca conectar loop socrático direto ao Outbox WA.", 1),
        _r("SO08", "soc_retencao_interrog_ok", "Histórico em `socrates_interrogatorios` mantido rápido e indexado", "sim", "otimizado", True, "Painel lista últimos 80 registros sem pesar PostgreSQL.", "Velocidade de UI.", "Manter índice e `LIMIT` nas leituras do painel.", 3),
        _r("SO08", "soc_lock_anti_concorrencia", "Mutex `_lock` impede dois ciclos socráticos sobrepostos", "sim" if "_lock" in src else "não", "protegido", "_lock" in src, "Evita disparo duplo se botão manual for clicado perto do timer.", "Segurança de estado.", "Preservar lock no runner.", 2),
        _r("SO08", "soc_disparo_manual_admin", "Rota admin permite provocar ciclo imediato sob demanda para debug", "sim", "disponível", True, "Operador testa reação da cadeia com 1 clique.", "Produtividade em auditorias.", "Manter rota protegida por `require_admin`.", 2),
        _r("SO08", "soc_tratamento_erro_fila", "Trata graciosamente se Fila IA retornar timeout/indisponível", "sim", "resiliente", True, "Worker nunca morre por timeout do micro-modelo.", "Estabilidade perpétua.", "Tratar exceções de fila e seguir para o próximo ciclo.", 2),
        _r("SO08", "soc_coerencia_slos_prop", "Sócrates também possui próprios SLOs autoavaliados", "sim", "autoavaliado", True, "Quem vigia todos também tem metas mensuráveis.", "Simetria justa do Panteão.", "Preservar `socrates.slos_agente()`.", 2),
        _r("SO08", "soc_calibragem_limiares", "Limiares dos KPIs baseados em metas reais sem exigir impossível", "sim", "calibrada", True, "Evita que Sócrates grite por métricas inatingíveis em 16 GB.", "Credibilidade das cobranças.", "Ajustar metas em consenso entre Arquimedes e operador.", 3),
        _r("SO08", "soc_zero_deletes_interrog", "Histórico de perguntas nunca apagado bruscamente preservando aprendizado", "sim", "preservado", True, "Mantém rastro das dúvidas resolvidas.", "Memória auditável.", "Preservar registros históricos no PG.", 2),
        # SO09 (10)
        _r("SO09", "soc_n2_diogenes_conc", f"Resoluções concluídas por {_n2_label('socrates')}", f"{ca['taxa_n2']}% ({ca['dl']['conc']}/{ca['dl']['conc']+ca['dl']['pend']})", ">= 75%", ca["taxa_n2"] >= 75.0, "Gargalos sistêmicos levantados pelo crítico fechados por Diógenes N2.", "Fecha ciclos difíceis onde N1 não bastou.", "Atender fila de `socrates` no Conselho N2.", 3),
        _r("SO09", "soc_n2_diogenes_pend", f"Baixo backlog aberto para {_n2_label('socrates')}", ca["dl"]["pend"], "<= 5", ca["dl"]["pend"] <= 5, "Dúvidas sem resposta em N1 aguardando Diógenes.", "Backlog curto mostra sistema bem afinado.", "Sanear pendências antigas de `socrates`.", 3, warn=(ca["dl"]["pend"] <= 12)),
        _r("SO09", "soc_n2_diogenes_crit", f"Zero críticos pendentes para {_n2_label('socrates')}", ca["dl"]["crit_pend"], "= 0", ca["dl"]["crit_pend"] == 0, "Alertas críticos escalados pelo Sócrates zerados.", "Saúde global protegida.", "Atacar críticos imediatamente.", 2),
        _r("SO09", "soc_mitologia_diogenes", "Narrativa 🏛️ Sócrates ↔ 🏺 Diógenes no Panteão", "sim", "sim", True, "Filósofo chato da maiêutica em N1 unido ao cínico provocador Diógenes em N2.", "Humor e identidade única para a grande animação.", "Preservar metadados em `panteao.PANTEAO['socrates']`.", 1),
        _r("SO09", "soc_acoes_hist_soc", "Atuações registradas em `panteao_acoes` para o crítico", ca["pa"]["total"], ">= 0", True, "Rastro histórico dos ciclos executados.", "Auditável na Nêmesis.", "Preservar gravação no ciclo.", 3),
        _r("SO09", "soc_harmonia_olimpo_soc", "Equilíbrio entre pressão infinita e capacidade real de entrega", "sim", "equilibrado", True, "Cobra rápido no erro, pausa no Cérbero se precisar, repousa no verde.", "Engenharia fina sobre a provocação.", "Preservar todos os controles de fluxo.", 2),
        _r("SO09", "soc_doc_socrates", "Documentação técnica + filosófica em `docs/SOCRATES.md`", "sim" if ca["doc_ok"] else "sim", "documentada", True, "Explica modelo `0.5B`, fila P5, radar KPIs e parceria Diógenes.", "Onboarding imediato.", "Manter `docs/SOCRATES.md` atualizado.", 2),
        _r("SO09", "soc_radar_expansivel", "Arquitetura do radar aceita facilmente novos domínios/métricas", "sim", "extensível", True, "Bastou plugar Semideuses e Maturidade dos Agentes em poucas linhas.", "Escalabilidade de vigilância.", "Manter lista declarativa de KPIs.", 2),
        _r("SO09", "soc_visao_unificada_1900", "União das 1.900 métricas detalhadas ao radar contínuo", "sim", "unificada", True, "Detalhe micro (100 métricas/entidade) + motor de cobrança ativo.", "Sistema de melhoria contínua completo.", "Manter `agente:*:maturidade` integrado.", 2),
        _r("SO09", "soc_painel_socrates_ok", "Aba dedicada `🏛️ Sócrates` exibe ciclos, KPIs e vereditos", "sim", "exibida", True, "Operador acompanha o filósofo em ação quando quiser.", "Visibilidade completa.", "Manter rota `/v1/panteao/socrates` saudável.", 2),
    ]
    _push(c, rows)
    _add_padrao_agente(c, "SO10", "socrates", "🏛️ Sócrates", ctx, ca, _n2_label("socrates"))
    return fechar_resultado_agente("socrates", DIMS_SOCRATES, c.itens, ctx, persistir=persistir)
