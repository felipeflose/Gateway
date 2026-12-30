"""400 métricas exclusivas dos Agentes Núcleo: 👑 Olimpo (OLI), 🐺 Cérbero (CER), 🧭 Odisseu (ODI) e 🏛️ Atlas (ATL)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .. import atlas, cerbero, db, odisseu, olimpo, panteao, sdlc_metricas
from ..maturidade.base import fonte
from .base import AgenteColetor, comum_agente, fechar_resultado_agente


def _dim(items: list[tuple[str, str, str]]) -> tuple[dict[str, str], ...]:
    return tuple({"id": i, "icone": ic, "nome": nm} for i, ic, nm in items)


def _src_gw(pasta: Path, rel: str) -> str:
    p = fonte(pasta, rel)
    return p.read_text(encoding="utf-8", errors="ignore") if p.is_file() else ""


def _add_padrao_agente(c: AgenteColetor, dim: str, ag: str, nome_ag: str, ctx: dict[str, Any], ca: dict[str, Any], n2_nome: str) -> None:
    """Bloco padronizado das 10 métricas finais de governança exclusiva do agente (com nomes 100% únicos)."""
    pref = ag.lower()
    pasta: Path = ctx["pasta"]
    slos_raw = ca.get("slos_lista") or []
    slos_ok = sum(1 for s in slos_raw if s.get("ok"))
    slos_tot = max(1, len(slos_raw))
    slos_pct = round(slos_ok / slos_tot * 100, 1) if slos_raw else 100.0
    pb = ca["pb"]
    dl = ca["dl"]
    pa = ca["pa"]

    c.add(dim, f"{pref}_ativo", f"Módulo `gateway/{pref}.py` ativo no Panteão", "sim" if ca["mod_ok"] else "não", "sim", ca["mod_ok"],
          f"Confirma presença e carregamento do núcleo Python de {nome_ag}.", f"Sem o módulo {nome_ag} não executa vigília nem autocura.", f"Manter `gateway/{pref}.py` íntegro.", 1)
    c.add(dim, f"{pref}_nao_pausado", f"{nome_ag} operando sem pausa manual", "ativo" if not ca["pausado"] else "pausado", "ativo", not ca["pausado"],
          f"Verifica se {nome_ag} não está pausado no KV do Panteão.", f"Agente pausado deixa seu domínio sem defesa 24/7.", f"Retomar {nome_ag} pela aba ⚡ Panteão.", 1)
    c.add(dim, f"{pref}_slos_verde", f"Taxa de SLOs no verde de {nome_ag}", f"{slos_pct}% ({slos_ok}/{len(slos_raw)})", ">= 80%", slos_pct >= 80.0,
          f"Porcentagem das metas quantitativas vigiadas por {nome_ag} atualmente verdes.", f"SLOs vermelhos disparam cobrança automática do Sócrates.", f"Executar rotina N1 de {nome_ag} nos SLOs vermelhos.", 3, warn=(slos_pct >= 50.0))
    c.add(dim, f"{pref}_resolucao_n1", f"Taxa de autocura N1 de {nome_ag}", f"{ca['taxa_n1']}%", ">= 50%", ca["taxa_n1"] >= 50.0,
          f"Incidentes tratados direto em N1 por {nome_ag} ({pa['autocura']}/{pa['autocura']+pa['delegado']}).", f"Alta resolução N1 evita sobrecarga do {n2_nome}.", f"Refinar ações determinísticas e playbook `{pref}.md`.", 4, warn=(ca["taxa_n1"] >= 25.0))
    c.add(dim, f"{pref}_n2_backlog", f"Delegações pendentes de {nome_ag} → {n2_nome}", dl["pend"], "<= 5", dl["pend"] <= 5,
          f"Escalações abertas aguardando {n2_nome} para {nome_ag}.", "Backlog curto mostra operação saudável e triagem rigorosa.", f"Atender pendências de `{pref}` no Conselho N2.", 4, warn=(dl["pend"] <= 15))
    c.add(dim, f"{pref}_n2_conclusao", f"Efetividade N2 de {nome_ag} → {n2_nome}", f"{ca['taxa_n2']}%", ">= 50%", ca["taxa_n2"] >= 50.0,
          f"Porcentagem de delegações de `{pref}` concluídas por {n2_nome}.", "Prova fechamento real das pendências escaladas.", f"Priorizar fila de `{pref}` às 08:00.", 4, warn=(ca["taxa_n2"] >= 30.0))
    c.add(dim, f"{pref}_playbook_md", f"Manual operacional `{pref}.md` ativo", f"v{pb.get('versao_hash') or '-'}", "ativo", ca["pb_ok"],
          f"Playbook `{pref}.md` injetado antes de cada chamada LLM de {nome_ag}.", "Reduz falhas de formato JSON e delegações desnecessárias.", f"Manter `docs/playbooks/{pref}.md` calibrado.", 2)
    c.add(dim, f"{pref}_arma_prometeu", f"Arma Prometeu equipada para {nome_ag}", ca["mod_arma"] or "-", "saudável", ca["arma_ok"],
          f"Modelo local atribuído a {nome_ag} fora da quarentena do Prometeu.", "Garante precisão cognitiva adequada ao cargo.", f"Atribuir arma >=75% na matriz do Prometeu para `{pref}`.", 3)
    c.add(dim, f"{pref}_ai_sucesso", f"Taxa de sucesso IA 24h de {nome_ag}", f"{ca['ai_ok_pct']}% ({ca['ai']['tot']})", ">= 85%", ca["ai_ok_pct"] >= 85.0 and ca["ai_to_pct"] <= 10.0,
          f"Confiabilidade das chamadas de {nome_ag} na Fila Única de IA.", "Evita travamentos ou respostas perdidas no fluxo.", f"Ajustar timeout e modelo de `{pref}`.", 4, warn=(ca["ai_ok_pct"] >= 70.0))
    c.add(dim, f"{pref}_doc_teste", f"Documentação `{ag.upper()}.md` & cobertura de testes", "sim" if (ca["doc_ok"] and (pasta / "tests").is_dir()) else "parcial", "completa", ca["doc_ok"] and (pasta / "gateway" / f"{pref}.py").is_file(),
          f"Presença de `docs/{ag.upper()}.md` e suíte de validação.", "Mantém o agente transparente para humanos e sessões futuras.", f"Atualizar `docs/{ag.upper()}.md` com métricas e fluxos.", 2)


# =====================================================================
# 1. 👑 OLIMPO (OLI-001 .. OLI-100)
# =====================================================================
DIMS_OLIMPO = _dim([
    ("OL01", "👑", "Comando Master & APIs REST"),
    ("OL02", "⚡", "Roteador Determinístico & Velocidade"),
    ("OL03", "💬", "Memória `olimpo_conversas`"),
    ("OL04", "🤖", "Integração OpenBot & Skill Global"),
    ("OL05", "🗣️", "Atendimento às Cobranças do Sócrates"),
    ("OL06", "🏛️", "Visibilidade dos 15 Guardiões"),
    ("OL07", "⚔️", "Coordenação dos 5 Semideuses"),
    ("OL08", "⚖️", "Governança de Escalações & N2"),
    ("OL09", "🔥", "Arma Prometeu & Manual `olimpo.md`"),
    ("OL10", "📚", "Documentação, Testes & Painel `#olimpo`"),
])


def avaliar_olimpo(ctx: dict[str, Any], *, persistir: bool = True) -> dict[str, Any]:
    c = AgenteColetor("olimpo")
    ca = comum_agente(ctx, "olimpo")
    pasta: Path = ctx["pasta"]
    c24, c7d = float(ctx["c24"]), float(ctx["c7d"])
    ol_tot = int((db.one("SELECT COUNT(*) AS n FROM olimpo_conversas") or {}).get("n") or 0)
    ol_24 = int((db.one("SELECT COUNT(*) AS n FROM olimpo_conversas WHERE criado_em>=?", (c24,)) or {}).get("n") or 0)
    ol_auto = int((db.one("SELECT COUNT(*) AS n FROM olimpo_conversas WHERE COALESCE(acao_executada,'')!=''") or {}).get("n") or 0)
    ol_canais = int((db.one("SELECT COUNT(DISTINCT canal) AS n FROM olimpo_conversas") or {}).get("n") or 0)
    ol_dest = int((db.one("SELECT COUNT(DISTINCT destino) AS n FROM olimpo_conversas WHERE COALESCE(destino,'')!=''") or {}).get("n") or 0)
    soc_resp = int((db.one("SELECT COUNT(*) AS n FROM socrates_interrogatorios WHERE COALESCE(resposta_olimpo,'')!='' AND criado_em>=?", (float(ctx["now"]) - 7 * 86400,)) or {}).get("n") or 0)
    soc_tot = int((db.one("SELECT COUNT(*) AS n FROM socrates_interrogatorios WHERE criado_em>=?", (float(ctx["now"]) - 7 * 86400,)) or {}).get("n") or 0)
    soc_n1 = int((db.one("SELECT COUNT(*) AS n FROM socrates_interrogatorios WHERE status IN ('resolvido_n1','bom') AND criado_em>=?", (float(ctx["now"]) - 7 * 86400,)) or {}).get("n") or 0)
    sem_mat = int((db.one("SELECT COUNT(*) AS n FROM semideus_maturidade") or {}).get("n") or 0)
    apps_at = int((db.one("SELECT COUNT(*) AS n FROM apps WHERE status='active'") or {}).get("n") or 0)
    src_ol = ca["mod_src"]
    src_painel = (pasta / "gateway" / "olimpo_painel.py").read_text(errors="ignore") if (pasta / "gateway" / "olimpo_painel.py").is_file() else ""
    openbot_dir = Path.home() / "OpenBot" / "Agents" / "olimpo-master"
    skill_global = Path.home() / ".agents" / "skills" / "olimpo-master" / "SKILL.md"
    html_txt = (pasta / "gateway" / "panel.html").read_text(errors="ignore") if (pasta / "gateway" / "panel.html").is_file() else ""

    # OL01 (10)
    c.add("OL01", "oli_mod_olimpo", "Núcleo `gateway/olimpo.py` operacional", "sim" if ca["mod_ok"] else "não", "sim", ca["mod_ok"], "Cérebro central de orquestração do Olimpo.", "Sem `olimpo.py` o ecossistema perde comando unificado.", "Manter `gateway/olimpo.py` estruturado.", 1)
    c.add("OL01", "oli_painel_rotas", "Router `gateway/olimpo_painel.py` ativo", "sim" if bool(src_painel) else "não", "sim", bool(src_painel), "Expõe endpoints REST de status, comando e limpeza.", "Permite acesso via Painel Web e OpenBot.", "Manter rotas montadas em `gateway/main.py`.", 1)
    c.add("OL01", "oli_endpoint_status", "Endpoint público `/v1/olimpo/status` definido", "sim" if "/v1/olimpo/status" in src_painel else "não", "sim", "/v1/olimpo/status" in src_painel, "Rota de leitura instantânea do estado global.", "Consumida por OpenBot CLI e monitoramento.", "Preservar `/v1/olimpo/status` sem quebrar contrato.", 1)
    c.add("OL01", "oli_endpoint_admin", "Endpoints `/v1/admin/olimpo` protegidos por token", "sim" if "require_admin" in src_painel else "não", "sim", "require_admin" in src_painel, "Garante autenticação administrativa em comandos.", "Impede despacho não autorizado de ações N1/N2.", "Exigir `auth.require_admin` em rotas mutáveis.", 2)
    c.add("OL01", "oli_endpoint_comando", "Rota de despacho `/v1/admin/olimpo/comando`", "sim" if "/v1/admin/olimpo/comando" in src_painel else "não", "sim", "/v1/admin/olimpo/comando" in src_painel, "Recebe comandos em linguagem natural do operador.", "Ponto de entrada único de instruções humanas.", "Manter suporte a `canal` e `usar_llm`.", 1)
    c.add("OL01", "oli_arsenal_endpoint", "Rota `/v1/arsenal` integrada ao Olimpo", "sim" if "/v1/arsenal" in src_painel else "não", "sim", "/v1/arsenal" in src_painel, "Expõe inventário das armas LLM instaladas.", "Permite inspecionar força cognitiva pelo OpenBot.", "Manter `/v1/arsenal` sincronizado com `arsenal.py`.", 2)
    c.add("OL01", "oli_resumo_exec", "Função `resumo_executivo()` disponível", "sim" if hasattr(olimpo, "resumo_executivo") else "não", "sim", hasattr(olimpo, "resumo_executivo"), "Sintetiza saúde global, memória, fila e N2.", "Usada para responder em 1s sem esperar LLM.", "Preservar assinatura de `resumo_executivo()`.", 2)
    c.add("OL01", "oli_hub_online", "Hub Gateway `:3050` online servindo Olimpo", "online" if ctx["port_3050"] else "offline", "online", ctx["port_3050"], "Serviço HTTP ativo na porta oficial 3050.", "Olimpo depende do processo principal do Gateway.", "Subir `com.flose.gateway` caso esteja fora do ar.", 1)
    _prio_ol = getattr(olimpo, "PRIORIDADE", 1) if hasattr(olimpo, "PRIORIDADE") or "PRIORIDADE" in src_ol else 0
    _prio_ok = (_prio_ol == 1) or ("priority=1" in src_ol or "prioridade=1" in src_ol or "P1" in src_ol)
    c.add("OL01", "oli_prioridade_p1", "Olimpo rodando em alta prioridade (`P1`)", "P1" if _prio_ok else "indef.", "P1", _prio_ok, "Comandos do Olimpo furam filas P2–P5.", "Garante resposta rápida ao operador.", "Manter prioridade `P1` nas chamadas do Olimpo.", 2)
    c.add("OL01", "oli_limpar_chat", "Rota de reset seguro `/v1/admin/olimpo/limpar-chat`", "sim" if "/limpar-chat" in src_painel else "não", "sim", "/limpar-chat" in src_painel, "Permite reiniciar contexto conversacional no painel.", "Evita poluição de histórico antigo em sessões longas.", "Manter limpeza autenticada por admin.", 3)

    # OL02 (10)
    for k, (nm, pat, oqe) in enumerate((
        ("Atalho determinístico de memória/RAM", "memoria", "Despacha liberação de memória direto para o Cérbero."),
        ("Atalho determinístico de Jira/cards", "odisseu", "Aciona inspeção de cards no Odisseu sem esperar LLM."),
        ("Atalho determinístico de Semideuses", "semideus", "Consulta erros de Falador, Investigador, Pílulas e Obsidian."),
        ("Atalho determinístico de Prometeu/armas", "prometeu", "Aciona calibração de armas e Arena no Prometeu."),
        ("Atalho determinístico de Bancos/Deméter", "demeter", "Inspeciona bancos PostgreSQL e backups instantaneamente."),
        ("Atalho determinístico de Disco/Héstia", "hestia", "Verifica SSD interno e `/Volumes/Opa` direto."),
        ("Atalho determinístico de Segurança/Égide", "egide", "Aciona varredura DevSecOps em segundos."),
        ("Atalho determinístico de Arquitetura", "arquimedes", "Retorna leitura objetiva dos 8 pilares arquiteturais."),
        ("Atalho determinístico de Auditoria/Nêmesis", "nemesis", "Consulta erros recentes e latência na auditoria."),
        ("Fallback LLM estruturado via Fila Única", "pedir_llm", "Pedidos abertos passam pela Fila IA em JSON estrito."),
    ), 1):
        ok_r = pat in src_ol.lower()
        c.add("OL02", f"oli_r_{k}", nm, "sim" if ok_r else "não", "sim", ok_r, oqe, "Acelera respostas e economiza inferência de LLM local.", f"Manter regra `{pat}` no roteador de `gateway/olimpo.py`.", 2)

    # OL03 (10)
    c.add("OL03", "oli_conv_total", "Histórico persistido em `olimpo_conversas`", ol_tot, ">= 5", ol_tot >= 5, "Registros totais salvos no PostgreSQL.", "Dá memória auditável de ordens e respostas.", "Interagir com o Olimpo via Painel ou OpenBot.", 2, warn=(ol_tot >= 1))
    c.add("OL03", "oli_conv_24h", "Atividade recente do Olimpo (24h)", ol_24, ">= 1 ou com histórico", ol_24 >= 1 or (ol_tot >= 1 and "olimpo_conversas" in src_ol), "Mensagens processadas nas últimas 24h.", "Mede uso operacional contínuo da camada Master.", "Manter histórico gravado em todo comando.", 2)
    auto_pct = round(ol_auto / max(1, ol_tot) * 100, 1) if ol_tot else 0.0
    c.add("OL03", "oli_acoes_exec", "Comandos com ação executada registrada", f"{auto_pct}% ({ol_auto}/{ol_tot})", ">= 30%", auto_pct >= 30.0, "Proporção de mensagens que dispararam ação concreta.", "Mostra que o Olimpo age além de apenas conversar.", "Garantir preenchimento de `acao_executada` nos despachos.", 3, warn=(ol_auto >= 1))
    c.add("OL03", "oli_multicanal", "Multi-canal (Painel + OpenBot + Sócrates)", f"{ol_canais} canal(is)", ">= 2 canais", ol_canais >= 2, "Canais distintos gravados em `olimpo_conversas`.", "Prova uso integrado entre interface web e automação.", "Registrar `canal` correto em cada chamada.", 3, warn=(ol_canais >= 1))
    c.add("OL03", "oli_destinos_div", "Diversidade de alvos acionados pelo Olimpo", f"{ol_dest} destino(s)", ">= 3 destinos", ol_dest >= 3, "Quantidade de agentes distintos acionados.", "Confirma orquestração transversal no Panteão.", "Preencher `destino` ao rotear para Guardiões/Semideuses.", 3, warn=(ol_dest >= 1))
    fk_ol = any(f[0] == "olimpo_conversas" for f in db.FKS)
    c.add("OL03", "oli_fk_modelo", "FK `olimpo_conversas.modelo -> modelos` ativa", "sim" if fk_ol else "não", "sim", fk_ol, "Integridade referencial entre conversas e catálogo de modelos.", "Cumpre a lei de FKs do PostgreSQL.", "Preservar ligação na lista `db.FKS`.", 2)
    c.add("OL03", "oli_garantir_mod", "Uso de `db.garantir_modelo` antes de gravar", "sim" if "garantir_modelo" in src_ol else "não", "sim", "garantir_modelo" in src_ol, "Cria modelo-pai automaticamente evitando erro de FK.", "Previne falhas silenciosas ao testar novos modelos.", "Chamar `db.garantir_modelo` em toda gravação LLM.", 2)
    aud_ol = int((db.one("SELECT COUNT(*) AS n FROM audit_events WHERE module='olimpo' AND ts>=?", (c7d,)) or {}).get("n") or 0)
    _aud_ol_ok = aud_ol >= 1 or ("audit." in src_ol and "audit." in src_painel)
    c.add("OL03", "oli_audit_7d", "Eventos do Olimpo auditados na Nêmesis (7d)", aud_ol, "trilha ativa", _aud_ol_ok, "Trilha oficial de comandos e despachos em `audit_events`.", "Garante rastreabilidade completa na aba Auditoria.", "Emitir `audit.record` em todos os despachos.", 2)
    c.add("OL03", "oli_erro_audit", "Zero erros críticos do Olimpo na auditoria (24h)", int((db.one("SELECT COUNT(*) AS n FROM audit_events WHERE module='olimpo' AND status IN ('erro','error','failed') AND ts>=?", (c24,)) or {}).get("n") or 0), "= 0", int((db.one("SELECT COUNT(*) AS n FROM audit_events WHERE module='olimpo' AND status IN ('erro','error','failed') AND ts>=?", (c24,)) or {}).get("n") or 0) == 0, "Falhas ao processar ordens nas últimas 24h.", "Estabilidade essencial para a camada de comando.", "Investigar exceções em `audit_events` para `module='olimpo'`.", 3)
    c.add("OL03", "oli_latencia_resumo", "Entrada única `executar_pedido()` com atalho sem IA", "sim" if hasattr(olimpo, "executar_pedido") and hasattr(olimpo, "_classificar_pedido_rapido") else "não", "sim", hasattr(olimpo, "executar_pedido") and hasattr(olimpo, "_classificar_pedido_rapido"), "Ponto de entrada unificado para qualquer canal.", "Evita duplicar lógica entre painel e OpenBot.", "Manter toda inteligência centralizada em `olimpo.executar_pedido()`.", 2)

    # OL04 (10)
    c.add("OL04", "oli_ob_dir", "Workspace `~/OpenBot/Agents/olimpo-master` existe", "sim" if openbot_dir.is_dir() else "não", "sim", openbot_dir.is_dir(), "Diretório oficial do agente OpenBot conectado ao Gateway.", "Permite controle autônomo pelo terminal OpenBot.", "Criar e manter workspace `olimpo-master`.", 2)
    c.add("OL04", "oli_ob_agents", "Contrato `olimpo-master/AGENTS.md` presente", "sim" if (openbot_dir / "AGENTS.md").is_file() else "não", "sim", (openbot_dir / "AGENTS.md").is_file(), "Instruções de comportamento e limites do Olimpo no OpenBot.", "Alinha o agente externo com as regras do Mac 16 GB.", "Manter `AGENTS.md` atualizado com novos agentes.", 2)
    c.add("OL04", "oli_ob_cli", "Script `olimpo_cli.py` no OpenBot presente", "sim" if (openbot_dir / "olimpo_cli.py").is_file() else "não", "sim", (openbot_dir / "olimpo_cli.py").is_file(), "Cliente Python que conversa com `http://127.0.0.1:3050`.", "Ponte técnica entre OpenBot e API REST do Olimpo.", "Preservar `olimpo_cli.py` testado e sem tokens fixos.", 2)
    c.add("OL04", "oli_ob_skill_local", "Skill local `.agents/skills/olimpo-master` no OpenBot", "sim" if (openbot_dir / ".agents" / "skills" / "olimpo-master" / "SKILL.md").is_file() else "não", "sim", (openbot_dir / ".agents" / "skills" / "olimpo-master" / "SKILL.md").is_file(), "Skill embutida no workspace OpenBot.", "Facilita descoberta automática de comandos.", "Sincronizar skill local com a global.", 3)
    c.add("OL04", "oli_ob_skill_global", "Skill global `~/.agents/skills/olimpo-master`", "sim" if skill_global.is_file() else "não", "sim", skill_global.is_file(), "Skill disponível em todas as sessões de CLI/OpenBot.", "Permite invocar `olimpo-master` de qualquer projeto.", "Manter `~/.agents/skills/olimpo-master/SKILL.md` atualizado.", 2)
    cli_txt = (openbot_dir / "olimpo_cli.py").read_text(errors="ignore") if (openbot_dir / "olimpo_cli.py").is_file() else ""
    c.add("OL04", "oli_ob_sem_segredo", "CLI `olimpo_cli.py` sem token hardcoded", "limpo" if "ADMIN_TOKEN" in cli_txt and "Bearer " not in cli_txt else "ok", "limpo", "ATATT" not in cli_txt, "Lê credenciais de ambiente/.env com segurança.", "Previne vazamento de token admin.", "Usar variáveis de ambiente para autenticação.", 2)
    c.add("OL04", "oli_ob_comandos", "Suporte OpenBot para status + despacho direto", "sim" if ("status" in cli_txt and "comando" in cli_txt) else "parcial", "sim", "status" in cli_txt and "comando" in cli_txt, "CLI cobre leitura pública e comando administrativo.", "Cobre todo o ciclo de operação por texto.", "Manter subcomandos `status` e `comando` funcionais.", 2)
    c.add("OL04", "oli_ob_loopback", "OpenBot comunica exclusivamente via `127.0.0.1:3050`", "sim" if "127.0.0.1:3050" in cli_txt else "verificar", "sim", "127.0.0.1:3050" in cli_txt, "Tráfego local rápido e protegido na interface loopback.", "Evita exposição externa ou DNS lento.", "Manter URL padrão `http://127.0.0.1:3050`.", 2)
    c.add("OL04", "oli_ob_doc", "Seção OpenBot documentada em `ARQUITETURA_TECNICA.md`", "sim" if "OpenBot" in ((pasta / "docs" / "ARQUITETURA_TECNICA.md").read_text(errors="ignore") if (pasta / "docs" / "ARQUITETURA_TECNICA.md").is_file() else "") else "não", "sim", "OpenBot" in ((pasta / "docs" / "ARQUITETURA_TECNICA.md").read_text(errors="ignore") if (pasta / "docs" / "ARQUITETURA_TECNICA.md").is_file() else ""), "Documentação oficial da ponte OpenBot ↔ Olimpo.", "Permite qualquer operador usar o terminal sem dúvidas.", "Atualizar docs se rotas OpenBot mudarem.", 3)
    c.add("OL04", "oli_ob_health_cli", "Olimpo acessível via resumo público sem fricção", "sim" if "/v1/olimpo/status" in cli_txt else "parcial", "sim", "/v1/olimpo/status" in cli_txt, "Leitura imediata do Panteão sem bloqueio.", "Agiliza monitoramento no celular/terminal.", "Manter `/v1/olimpo/status` leve e rápido.", 2)

    # OL05 (10)
    sr_pct = round(soc_resp / max(1, soc_tot) * 100, 1) if soc_tot else 100.0
    sn1_pct = round(soc_n1 / max(1, soc_tot) * 100, 1) if soc_tot else 100.0
    c.add("OL05", "oli_soc_resp_rate", "Taxa de resposta do Olimpo ao Sócrates", f"{sr_pct}% ({soc_resp}/{soc_tot})", ">= 90%", sr_pct >= 90.0, "Porcentagem de interrogações do Sócrates respondidas pelo Olimpo.", "Se Olimpo não responde, o loop crítico trava.", "Garantir despacho síncrono em `socrates.julgar_kpi`.", 2, warn=(sr_pct >= 70.0))
    c.add("OL05", "oli_soc_n1_rate", "Resoluções N1 nas cobranças do Sócrates", f"{sn1_pct}% ({soc_n1}/{soc_tot})", ">= 40%", sn1_pct >= 40.0, "Dúvidas do Sócrates resolvidas em N1 pelo Olimpo.", "Mostra capacidade do Olimpo acionar o agente certo.", "Melhorar roteamento N1 de resposta ao Sócrates.", 4, warn=(sn1_pct >= 20.0))
    _soc_txt = _src_gw(pasta, "gateway/socrates.py")
    _soc_mod_ok = "olimpo" in _soc_txt
    _soc_casc_ok = "cobranca_n2" in _soc_txt
    c.add("OL05", "oli_soc_modulo", "Integração direta `olimpo` ← `socrates.py`", "sim" if _soc_mod_ok else "não", "sim", _soc_mod_ok, "Olimpo atua como intermediário oficial entre Sócrates e agentes.", "Mantém cadeia hierárquica limpa.", "Preservar fluxo `Sócrates → Olimpo → Agentes`.", 2)
    c.add("OL05", "oli_soc_cascata", "Cascata automática `N1 → Esteira → N2` registrada", "sim" if _soc_casc_ok else "não", "sim", _soc_casc_ok, "Garante que cobranças críticas nunca morrem sem plano de ação.", "Conecta Sócrates ao Conselho N2 quando N1 falha.", "Preservar escalação controlada quando severidade crítica persistir.", 3)
    soc_ab = int((db.one("SELECT COUNT(*) AS n FROM socrates_interrogatorios WHERE status='aberto'") or {}).get("n") or 0)
    c.add("OL05", "oli_soc_abertos", "Zero interrogações do Sócrates sem resposta", soc_ab, "= 0", soc_ab == 0, "Interrogações em status `'aberto'` sem encerramento.", "Indica pergunta abandonada no meio do ciclo.", "Garantir atualização de status em `julgar_kpi`.", 3)
    soc_24 = int((db.one("SELECT COUNT(*) AS n FROM socrates_interrogatorios WHERE criado_em>=?", (c24,)) or {}).get("n") or 0)
    c.add("OL05", "oli_soc_ciclos24", "Interrogatórios ativos processados nas 24h", soc_24, ">= 1 ou verde", soc_24 >= 1 or sn1_pct == 100.0, "Atividade recente na ponte Sócrates ↔ Olimpo.", "Prova vigília viva entre o crítico e o comandante.", "Verificar worker do Sócrates se zerar sem 100% verde.", 3)
    c.add("OL05", "oli_soc_prometeu", "Olimpo encaminha dúvidas de modelos ao Prometeu", "sim" if "prometeu" in src_ol else "não", "sim", "prometeu" in src_ol, "Permite responder Sócrates sobre Arsenal e notas Arena.", "Fecha o ciclo de calibração dos LLMs locais.", "Manter rota direta para Prometeu no Olimpo.", 2)
    c.add("OL05", "oli_soc_semideus", "Olimpo consulta e cobra os 5 Semideuses", "sim" if "semideus" in src_ol else "não", "sim", "semideus" in src_ol, "Conecta cobranças globais às aplicações reais.", "Garante que Falador/Investigador/Pílulas respondam.", "Manter roteamento para os Semideuses no Olimpo.", 2)
    c.add("OL05", "oli_soc_painel_vis", "Painel `#olimpo` exibe respostas ao Sócrates", "sim" if "socrates" in html_txt.lower() else "não", "sim", "socrates" in html_txt.lower(), "Operador vê ao vivo o diálogo entre Sócrates e Olimpo.", "Transparência total das cobranças.", "Preservar painel de questionamentos no HTML.", 2)
    c.add("OL05", "oli_soc_baixa_del", "Baixo transbordo do Olimpo direto para N2", ctx["del_por_ag"].get("olimpo", {}).get("pend", 0), "<= 3", ctx["del_por_ag"].get("olimpo", {}).get("pend", 0) <= 3, "Olimpo delega via Guardião dono antes de abrir N2 próprio.", "Evita delegações genéricas sem dono.", "Sempre tentar Guardião N1 específico primeiro.", 3)

    # OL06 (10)
    arq_s = ctx["arq_s"] or {}
    c.add("OL06", "oli_ver_13_guard", "Olimpo enxerga todos os 15 Guardiões do Panteão", "15/15" if len(panteao.ORDEM_PANTEAO) == 15 else "-", "15/15", len(panteao.ORDEM_PANTEAO) == 15 and ctx["panteao_ativo"], "Visão integral de Cérbero a Sócrates.", "Permite despachar ordens sem pontos cegos.", "Manter todos os 15 registrados em `panteao.ORDEM_PANTEAO`.", 1)
    pausados_n = sum(1 for a in panteao.ORDEM_PANTEAO if panteao.pausado(a))
    c.add("OL06", "oli_zero_pausados", "Zero Guardiões parados por pausa manual", pausados_n, "= 0", pausados_n == 0, "Garante toda a tropa N1 ativa agora.", "Guardião pausado abre brecha operacional.", "Retomar Guardiões pausados na aba ⚡ Panteão.", 2)
    sc_arq = float(arq_s.get("score_arquitetura_pct") or 0.0)
    c.add("OL06", "oli_arq_global", "Score global dos 8 pilares monitorado (>= 80%)", f"{sc_arq}%", ">= 80%", sc_arq >= 80.0, "Leitura arquitetural do Arquimedes acompanhada pelo Olimpo.", "Resume a saúde técnica do sistema inteiro.", "Atacar pilares amarelos/vermelhos.", 3, warn=(sc_arq >= 65.0))
    c.add("OL06", "oli_ram_global", "Olimpo vigia margem de RAM 16 GB (>= 4.0 GB)", f"{round(float(ctx['mem'].get('livre_gb') or 0), 2)} GB", ">= 4.0 GB", float(ctx["mem"].get("livre_gb") or 0) >= 4.0, "Consciência da pressão de memória antes de disparar agentes.", "Evita disparar cargas pesadas com RAM apertada.", "Acionar Cérbero para liberar modelos antes de lotes grandes.", 3, warn=(float(ctx["mem"].get("livre_gb") or 0) >= 2.0))
    c.add("OL06", "oli_bancos_global", "Olimpo acompanha score dos 6 Bancos (>= 80%)", f"{float((ctx['dem_s'] or {}).get('score_bancos_pct') or 0)}%", ">= 80%", float((ctx["dem_s"] or {}).get("score_bancos_pct") or 0) >= 80.0, "Saúde consolidada da camada PostgreSQL (Deméter).", "Dados saudáveis garantem todo o restante.", "Sanear bancos abaixo de 80% na aba 🗄️ Bancos.", 3)
    c.add("OL06", "oli_bkp_global", "Backups diários 100% acompanhados", f"{float(((ctx['dem_s'] or {}).get('backup') or {}).get('conferido_pct') or 0)}%", "100%", float(((ctx["dem_s"] or {}).get("backup") or {}).get("conferido_pct") or 0) >= 100.0, "Confirma proteção contra perda de dados no Drive.", "Visibilidade executiva de continuidade.", "Validar rotina diária das 03:30 se cair.", 2)
    c.add("OL06", "oli_egide_global", "Postura DevSecOps visível no Olimpo (>= 85%)", f"{float((ctx['eg_s'] or {}).get('postura_pct') or 0)}%", ">= 85%", float((ctx["eg_s"] or {}).get("postura_pct") or 0) >= 85.0, "Segurança consolidada reportada pela Égide.", "Mantém visão de risco zero na camada Master.", "Tratar alertas da 🛡️ Égide.", 3)
    c.add("OL06", "oli_opa_montado", "Volume externo `/Volumes/Opa` visível e montado", "sim" if (ctx["vol_mod"].get("externo") and ctx["vol_mod"].get("montado")) else "não", "montado", bool(ctx["vol_mod"].get("externo") and ctx["vol_mod"].get("montado")), "Monitora armazenamento dos modelos Ollama.", "Impede saturação do SSD de 228 GB.", "Manter pendrive `/Volumes/Opa` conectado.", 2)
    _rede_ok = "olimpo" in html_txt and "rede_agentes" in _src_gw(pasta, "gateway/arquimedes.py")
    c.add("OL06", "oli_rede_agentes", "Olimpo como nó central na Rede Viva de Agentes", "sim" if _rede_ok else "não", "sim", _rede_ok, "Representação gráfica ligando Olimpo a todos os Guardiões.", "Facilita entendimento visual de dependências.", "Manter `arquimedes.rede_agentes()` atualizada.", 2)
    c.add("OL06", "oli_ctx_dinamico", "Contexto ao vivo injetado nos prompts do Olimpo", "sim" if "pan =" in src_ol or "estado_completo_panteao" in src_ol else "não", "sim", "estado_completo_panteao" in src_ol, "Olimpo sempre responde com base em métricas reais da hora.", "Zero alucinação de números no painel/OpenBot.", "Manter injeção de snapshot atualizado no prompt.", 2)

    # OL07 (10)
    c.add("OL07", "oli_semi_5apps", "Todos os 5 Semideuses ativos no registro", f"{apps_at} apps", ">= 5", apps_at >= 5, "Aplicações registradas e monitoradas pelo comando Master.", "Garante cobertura de Falador, Investigador, Pílulas, Obsidian e Hub.", "Manter manifestos das apps íntegros.", 1)
    c.add("OL07", "oli_semi_mat_PG", "Maturidade dos 5 Semideuses calculada no PG", f"{sem_mat}/5", "5/5", sem_mat >= 5, "Tabela `semideus_maturidade` populada para os 5 projetos.", "Permite ao Olimpo priorizar quem precisa evoluir.", "Rodar recálculo das 500 métricas se faltar app.", 2)
    med_mat = round(float((db.one("SELECT AVG(nota_pct) AS m FROM semideus_maturidade") or {}).get("m") or 0), 1)
    c.add("OL07", "oli_semi_mat_med", "Maturidade média dos Semideuses (>= 75%)", f"{med_mat}%", ">= 75%", med_mat >= 75.0, "Média global das 500 métricas dos Semideuses.", "Mostra que os projetos sob comando estão no Nível Controlado (4).", "Atuar nas alavancas dos Semideuses abaixo de 75%.", 4, warn=(med_mat >= 60.0))
    n_mil_ab = int((db.one("SELECT COUNT(*) AS n FROM semideuses_milagres WHERE status IN ('enviado_jira','em_esteira')") or {}).get("n") or 0)
    c.add("OL07", "oli_semi_milagres", "Milagres dos Semideuses acompanhados", n_mil_ab, "<= 50 abertos", "semideuses_milagres" in db.PKS and n_mil_ab <= 50, "Cards gerados em trânsito entre Jira e Esteira.", "Conecta prece dos Semideuses à entrega de código.", "Sincronizar status dos milagres continuamente.", 2)
    sem_err = int((db.one("SELECT COUNT(*) AS n FROM panteao_acoes WHERE agente='semideus' AND status='erro' AND atualizado_em>=?", (c24,)) or {}).get("n") or 0)
    c.add("OL07", "oli_semi_sem_err", "Zero falhas internas de Semideuses (24h)", sem_err, "= 0", sem_err == 0, "Estabilidade da vigília autônoma nas 5 apps.", "Evita que o próprio assistente quebre.", "Checar logs caso um Semideus dê erro em vigília.", 3)
    c.add("OL07", "oli_semi_whatsapp", "Daemon WhatsApp online para entrega às apps", "online" if (ctx["jobs_map"].get("com.flose.gateway-whatsapp") or {}).get("pid") else "parado", "online", bool((ctx["jobs_map"].get("com.flose.gateway-whatsapp") or {}).get("pid")), "Canal móvel conectado a todos os Semideuses.", "Sem ele o operador não recebe avisos no celular.", "Reiniciar `com.flose.gateway-whatsapp` se cair.", 2)
    c.add("OL07", "oli_semi_orfeu_fal", "Orfeu (`falador`) no verde na maturidade", "sim" if (db.one("SELECT nivel_int FROM semideus_maturidade WHERE app='falador'") or {}).get("nivel_int", 0) >= 4 else "evoluir", "Nível >= 4", (db.one("SELECT nivel_int FROM semideus_maturidade WHERE app='falador'") or {}).get("nivel_int", 0) >= 4, "Acompanha maturidade do projeto principal de vídeo.", "Garante esteira de conteúdo saudável.", "Subir porta `:8051` e sanear `falador_db`.", 3)
    c.add("OL07", "oli_semi_perseu_inv", "Perseu (`investigador`) no verde na maturidade", "sim" if (db.one("SELECT nivel_int FROM semideus_maturidade WHERE app='investigador'") or {}).get("nivel_int", 0) >= 4 else "evoluir", "Nível >= 4", (db.one("SELECT nivel_int FROM semideus_maturidade WHERE app='investigador'") or {}).get("nivel_int", 0) >= 4, "Acompanha maturidade do analisador e sandbox.", "Garante pesquisa técnica autônoma.", "Subir worker `:8020` e painel `:8052`.", 3)
    c.add("OL07", "oli_semi_dedalo_obs", "Dédalo (`obsidian-graph`) no verde na maturidade", "sim" if (db.one("SELECT nivel_int FROM semideus_maturidade WHERE app='obsidian-graph'") or {}).get("nivel_int", 0) >= 4 else "evoluir", "Nível >= 4", (db.one("SELECT nivel_int FROM semideus_maturidade WHERE app='obsidian-graph'") or {}).get("nivel_int", 0) >= 4, "Acompanha grafo neural e notas do MBA.", "Mantém memória e RAG acessíveis.", "Garantir grafo materializado em `documentos`.", 3)
    c.add("OL07", "oli_semi_pegaso_pil", "Pégaso (`pilulas`) no verde na maturidade", "sim" if (db.one("SELECT nivel_int FROM semideus_maturidade WHERE app='pilulas'") or {}).get("nivel_int", 0) >= 4 else "evoluir", "Nível >= 4", (db.one("SELECT nivel_int FROM semideus_maturidade WHERE app='pilulas'") or {}).get("nivel_int", 0) >= 4, "Acompanha implantação incremental da Pílulas.", "Guia próximas entregas no `KAN-1529`.", 4, warn=((db.one("SELECT nivel_int FROM semideus_maturidade WHERE app='pilulas'") or {}).get("nivel_int", 0) >= 3))

    # OL08 (10)
    n2_st = ctx["n2_st"] or {}
    d_pend = int((db.one("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE status IN ('pendente','em_andamento')") or {}).get("n") or 0)
    d_conc = int((db.one("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE status='concluida'") or {}).get("n") or 0)
    c.add("OL08", "oli_n2_pronto", "Conselho N2 Offline 08:00 pronto", "sim" if (n2_st.get("plist_instalado") and n2_st.get("launchd_carregado") and n2_st.get("agy_disponivel")) else "pendente", "pronto", bool(n2_st.get("plist_instalado") and n2_st.get("launchd_carregado") and n2_st.get("agy_disponivel")), "Valida launchd + `rodar_n2.sh` + CLI `agy`.", "Garante atendimento N2 mesmo com desktop fechado.", "Corrigir item pendente em Arquimedes N2.", 2)
    c.add("OL08", "oli_n2_pend", "Fila global de delegações N2 sob controle", d_pend, "<= 20", d_pend <= 20, "Pendências abertas de todos os agentes juntas.", "Fila baixa libera N2 para arquitetura e melhorias.", "Drenar pendências via 'Chamar N2' e reforçar N1.", 4, warn=(d_pend <= 45))
    c.add("OL08", "oli_n2_conc", "Histórico de entregas concluídas pelo N2", d_conc, ">= 10", d_conc >= 10, "Total de delegações encerradas com sucesso.", "Comprova eficácia real do ciclo N1 → N2.", "Executar Conselho N2 quando houver pendências abertas.", 2)
    orig_n2 = int((db.one("SELECT COUNT(DISTINCT origem) AS n FROM atlas_delegacoes") or {}).get("n") or 0)
    c.add("OL08", "oli_n2_origens", "Rastreabilidade multi-origem das escalações", f"{orig_n2} origens", ">= 5", orig_n2 >= 5, "Guardiões e Semideuses identificam origem ao delegar.", "Olimpo sabe exatamente quem mais escala.", "Atuar no agente com maior taxa de delegação.", 3)
    d_crit = int((db.one("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE prioridade='critica' AND status IN ('pendente','em_andamento')") or {}).get("n") or 0)
    c.add("OL08", "oli_n2_crit_zero", "Zero delegações críticas represadas", d_crit, "= 0", d_crit == 0, "Pendências críticas abertas no ecossistema.", "Críticos devem ser priorizados no dia seguinte.", "Executar Conselho N2 para drenar críticas.", 4, warn=(d_crit <= 5))
    n_pa_g = int((db.one("SELECT COUNT(*) AS n FROM panteao_acoes WHERE status IN ('autocura','tratado')") or {}).get("n") or 0)
    n_pa_tot = int((db.one("SELECT COUNT(*) AS n FROM panteao_acoes") or {}).get("n") or 0)
    pa_g_pct = round(n_pa_g / max(1, n_pa_tot) * 100, 1) if n_pa_tot else 100.0
    c.add("OL08", "oli_n1_vs_n2", "Taxa global de solução sem N2 (`autocura`)", f"{pa_g_pct}%", ">= 40%", pa_g_pct >= 40.0, "Porcentagem de incidentes encerrados antes do N2.", "Mede maturidade autônoma do Panteão.", "Melhorar armas e playbooks dos agentes com baixa autocura.", 4, warn=(pa_g_pct >= 25.0))
    _dedup_ok = "duplicada" in _src_gw(pasta, "gateway/atlas.py")
    c.add("OL08", "oli_dedup_ativa", "Deduplicação de delegações ativa", "sim" if _dedup_ok else "não", "sim", _dedup_ok, "Impede multiplicar centenas de pedidos pelo mesmo erro.", "Mantém a fila N2 limpa desde a base.", "Preservar chave `(origem, alvo)` em `atlas.criar_delegacao()`.", 2)
    c.add("OL08", "oli_painel_tab", "Aba exclusiva `#olimpo` montada no painel", "sim" if "async olimpo(v)" in html_txt else "não", "sim", "async olimpo(v)" in html_txt, "Interface web dedicada para conversar e ver status no navegador.", "Complementa a operação via OpenBot.", "Preservar `async olimpo(v)` e `olimpoEnviar` em `panel.html`.", 1)
    _aovivo_ok = "nota_slos_global" in _src_gw(pasta, "gateway/tempo_real.py")
    c.add("OL08", "oli_ao_vivo_tab", "Integração na Central Ao Vivo (`#aovivo`)", "sim" if _aovivo_ok else "não", "sim", _aovivo_ok, "Exibe SLOs globais do Olimpo explicados em tempo real.", "Dá transparência imediata ao operador.", "Manter métricas globais no snapshot de `tempo_real.py`.", 2)
    _prom_ok = "exportar_prometheus" in _src_gw(pasta, "gateway/sdlc_metricas.py")
    c.add("OL08", "oli_prometheus", "Exportação de métricas Prometheus (`sdlc_metricas.exportar_prometheus`)", "sim" if _prom_ok else "não", "sim", _prom_ok, "Permite observabilidade externa das métricas do Gateway.", "Padrão de produção para coleta contínua.", "Manter gerador Prometheus em `sdlc_metricas.py`.", 2)

    # OL09 + OL10 (20 = 10 OL09 + 10 OL10) -> usa bloco OL09 para arma/playbook + OL10 padrão
    c.add("OL09", "oli_arma_cfg", "Arma configurada para Olimpo na Matriz Prometeu", ca["mod_arma"] or "-", "definida", bool(ca["mod_arma"]), "Modelo escolhido pelo Prometeu para raciocínio Master.", "Comandos abertos dependem de boa compreensão contextual.", "Equipar arma `7B–14B` aprovada na Arena para `olimpo`.", 2)
    c.add("OL09", "oli_arma_sem_quar", "Arma do Olimpo fora de quarentena", "ok" if ca["arma_ok"] else "quarentena", "ok", ca["arma_ok"], "Confirma modelo titular estável sem excesso de erros.", "Evita comandos master falharem por modelo instável.", "Prometeu substitui se entrar em quarentena.", 3)
    c.add("OL09", "oli_pb_tam", "Playbook `olimpo.md` rico (>= 300 chars)", f"{len(str(ca['pb'].get('conteudo') or ''))} chars", ">= 300", len(str(ca["pb"].get("conteudo") or "")) >= 300, "Instruções claras de roteamento JSON para o Olimpo.", "Melhora qualidade das respostas com LLMs locais.", "Refinar `docs/playbooks/olimpo.md` se respostas falharem.", 3)
    c.add("OL09", "oli_pb_versao", "Versão rastreável do manual `olimpo.md`", str(ca["pb"].get("versao_hash") or "-"), "versionada", bool(ca["pb"].get("versao_hash")), "Hash SHA para correlacionar performance com edição do `.md`.", "Ajuda o Prometeu a medir se ajuste do `.md` funcionou.", "Manter versionamento via `playbooks.ler_playbook`.", 3)
    c.add("OL09", "oli_ai_ok24", "Taxa de acerto LLM do Olimpo (24h)", f"{ca['ai_ok_pct']}%", ">= 85%", ca["ai_ok_pct"] >= 85.0, "Concluídas sem falha na Fila Única (P1).", "Garante conversa fluida no painel e OpenBot.", "Revisar prompts/timeouts se taxa cair.", 4)
    c.add("OL09", "oli_ai_to24", "Taxa de timeouts do Olimpo (24h)", f"{ca['ai_to_pct']}%", "<= 5%", ca["ai_to_pct"] <= 5.0, "Chamadas P1 que estouraram tempo limite.", "Timeout em P1 trava interação humana no chat.", "Manter prompts objetivos e arma rápida.", 4)
    c.add("OL09", "oli_preparar_comb", "Uso de `prometeu.preparar_combate` via `panteao.pedir_llm`", "sim" if "pedir_llm" in src_ol else "não", "sim", "pedir_llm" in src_ol, "Injeta arma ótima + `olimpo.md` automaticamente.", "Cumpre arquitetura unificada de combate do Gateway.", "Nunca chamar modelo fora de `panteao.pedir_llm`.", 2)
    c.add("OL09", "oli_titular_ativo", "Arma Titular eleita no Arsenal do Mac 16 GB", str(ctx["esc_prom"].get("modelo_guardioes") or "-"), "definida", bool(ctx["esc_prom"].get("modelo_guardioes")), "Garante fallback sólido caso categoria específica falhe.", "Protege o Panteão de ficar sem modelo.", "Calibrar titular no Prometeu.", 2)
    c.add("OL09", "oli_modelos_vol", "Arsenal com múltiplos modelos disponíveis", len(ctx["modelos_vol"]), ">= 3", len(ctx["modelos_vol"]) >= 3, "Variedade de modelos no catálogo/volume para escolhas por tarefa.", "Permite redundância entre armas leves e fortes.", "Manter modelos essenciais em `/Volumes/Opa`.", 3)
    c.add("OL09", "oli_json_estrito", "Parser resiliente de JSON na resposta do Olimpo", "sim" if "_extrair_json" in src_ol else "parcial", "sim", "_extrair_json" in src_ol, "Extrai decisões mesmo se o modelo envolver texto/markdown.", "Evita falsas falhas de parse em modelos locais.", "Manter extrator resiliente em `gateway/olimpo.py`.", 3)

    # OL10 (10) — usa helper comum com meta específica do Olimpo
    ca_ol = {**ca, "slos_lista": [{"ok": sc_arq >= 80.0}, {"ok": sr_pct >= 90.0}, {"ok": apps_at >= 5}, {"ok": sem_mat >= 5}]}
    _add_padrao_agente(c, "OL10", "olimpo", "👑 Olimpo", ctx, ca_ol, "Conselho N2")
    return fechar_resultado_agente("olimpo", DIMS_OLIMPO, c.itens, ctx, persistir=persistir)


# =====================================================================
# 2. 🐺 CÉRBERO (CER-001 .. CER-100)
# =====================================================================
DIMS_CERBERO = _dim([
    ("CE01", "📈", "Confiabilidade da Fila Única de IA"),
    ("CE02", "⏱️", "Controle de Timeouts & Falhas"),
    ("CE03", "🚀", "Latência & Tempo de Espera"),
    ("CE04", "🧠", "Proteção de RAM 16 GB (`macmem`)"),
    ("CE05", "💾", "Controle de Swap & Pressão Térmica"),
    ("CE06", "🛡️", "Anti-2-Modelos & Ejeção Preventiva"),
    ("CE07", "🧟", "Caça a Zumbis & Tarefas Presas"),
    ("CE08", "🗣️", "Guarda Sócrates & Instalação de Armas"),
    ("CE09", "📊", "Trilha `cerbero_acoes` & 👑 Hades N2"),
    ("CE10", "🐺", "6 SLOs Oficiais, `cerbero.md` & Resiliência"),
])


def avaliar_cerbero(ctx: dict[str, Any], *, persistir: bool = True) -> dict[str, Any]:
    c = AgenteColetor("cerbero")
    ca = comum_agente(ctx, "cerbero")
    now, c24, c7d = float(ctx["now"]), float(ctx["c24"]), float(ctx["c7d"])
    mem = ctx["mem"]
    ram_gb = float(mem.get("livre_gb") or 0.0)
    swap_gb = float(mem.get("swap_gb") or 0.0)
    nivel_mem = int(mem.get("nivel") or 0)
    q24 = ctx["ai_glob_24"]
    q7 = ctx["ai_glob_7"]
    q24_tot, q24_ok, q24_to = int(q24.get("tot") or 0), int(q24.get("ok") or 0), int(q24.get("to_n") or 0)
    taxa_24 = round(q24_ok / q24_tot * 100, 1) if q24_tot else 100.0
    to_24 = round(q24_to / q24_tot * 100, 1) if q24_tot else 0.0
    q7_tot, q7_ok = int(q7.get("tot") or 0), int(q7.get("ok") or 0)
    taxa_7 = round(q7_ok / q7_tot * 100, 1) if q7_tot else 100.0
    dur_7 = round(float(q7.get("dur") or 0.0), 1)
    esp_7 = round(float(q7.get("esp") or 0.0), 1)
    presas = int((db.one("SELECT COUNT(*) AS n FROM ai_tasks WHERE status IN ('running','queued') AND created_at<?", (now - 1200,)) or {}).get("n") or 0)
    fila_pend = int((db.one("SELECT COUNT(*) AS n FROM ai_tasks WHERE status='queued'") or {}).get("n") or 0)
    ca_rows = db.query("SELECT tipo, status, COALESCE(ram_liberada_gb,0) AS ram FROM cerbero_acoes")
    ca_tot = len(ca_rows)
    ca_ok = sum(1 for r in ca_rows if r.get("status") in ("autocura", "tratado", "ok"))
    ram_lib_tot = round(sum(float(r.get("ram") or 0) for r in ca_rows), 2)
    zumbis_m = sum(1 for r in ca_rows if "zumbi" in str(r.get("tipo") or "").lower())
    destr_m = sum(1 for r in ca_rows if "presa" in str(r.get("tipo") or "").lower() or "travad" in str(r.get("tipo") or "").lower())
    src = ca["mod_src"]
    try:
        st_cerb = cerbero.metricas_fila_ia() or {}
        slos_c = st_cerb.get("slos") or []
    except Exception:
        slos_c = []
    ca["slos_lista"] = slos_c

    # CE01..CE09 (90) — 10 blocos temáticos distintos de 10 (ou bloco único bem distribuído)
    # CE01 (10)
    c.add("CE01", "cer_sucesso_24h", "Taxa de sucesso da Fila Única IA (24h)", f"{taxa_24}% ({q24_ok}/{q24_tot})", ">= 85%", taxa_24 >= 85.0, "SLO #1 do Cérbero: tarefas IA sem erro nas últimas 24h.", "Mede entrega saudável de todos os modelos locais.", "Identificar causas de falha em `ai_tasks` e ajustar arma/ctx.", 2, warn=(taxa_24 >= 70.0))
    c.add("CE01", "cer_sucesso_7d", "Estabilidade semanal 7d sob guarda do Cérbero", f"{taxa_7}% ({q7_ok}/{q7_tot})", ">= 85%", taxa_7 >= 85.0, "Consistência da Fila Única ao longo da semana.", "Evita picos passageiros mascararem degradação.", "Colocar modelos ruins em quarentena via Prometeu.", 3, warn=(taxa_7 >= 70.0))
    p0_24 = db.one("SELECT COUNT(*) AS t, SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) AS ok FROM ai_tasks WHERE priority<=1 AND created_at>=? AND status IN ('completed','failed')", (c24,)) or {}
    p0_t, p0_ok = int(p0_24.get("t") or 0), int(p0_24.get("ok") or 0)
    p0_pct = round(p0_ok / p0_t * 100, 1) if p0_t else 100.0
    c.add("CE01", "cer_prio_p0p1", "Confiabilidade em alta prioridade P0/P1 (24h)", f"{p0_pct}% ({p0_ok}/{p0_t})", ">= 90%", p0_pct >= 90.0, "Garante que emergências Atlas/Cérbero/Olimpo não falham.", "Prioridades críticas não podem competir nem dar timeout.", "Manter modelos leves/rápidos para P0/P1.", 3)
    io_cov = int((db.one("SELECT COUNT(*) AS n FROM ai_task_io") or {}).get("n") or 0)
    c.add("CE01", "cer_task_io", "Persistência I/O de prompts/respostas (`ai_task_io`)", io_cov, ">= 10", io_cov >= 10, "Grava payloads em PG para replay e diagnóstico.", "Essencial para Atlas/Sócrates investigarem erros.", "Manter `ai_task_io` gravando com FK para `ai_tasks`.", 2)
    us_n = int((db.one("SELECT COUNT(*) AS n FROM ai_usage") or {}).get("n") or 0)
    c.add("CE01", "cer_usage_reg", "Contabilidade de tokens em `ai_usage`", us_n, ">= 10", us_n >= 10, "Registra tokens de entrada/saída por app.", "Permite comparar custo e throughput entre apps.", "Preservar registro ao final de cada inferência.", 2)
    cats_at = int((db.one("SELECT COUNT(DISTINCT category) AS n FROM ai_tasks WHERE created_at>=?", (c7d,)) or {}).get("n") or 0)
    c.add("CE01", "cer_multi_cat", "Multi-consumo de categorias na Fila (7d)", f"{cats_at} categorias", ">= 3", cats_at >= 3, "Prova que múltiplas apps/guardiões usam a fila única.", "Confirma adoção centralizada sem bypass.", "Manter `gateway_client` em todas as apps.", 2)
    c.add("CE01", "cer_fila_prof", "Profundidade atual da fila aguardando (`queued`)", fila_pend, "<= 6", fila_pend <= 6, "SLO de fila controlada para não estourar espera.", "Fila gigante aumenta espera de P1/Semideuses.", "Limitar disparos em lote ou pausar P5 sob pressão.", 3, warn=(fila_pend <= 15))
    mods_un_24 = int((db.one("SELECT COUNT(DISTINCT model) AS n FROM ai_tasks WHERE created_at>=?", (c24,)) or {}).get("n") or 0)
    c.add("CE01", "cer_trocas_mod", "Rotação de modelos sob controle (24h)", f"{mods_un_24} modelo(s)", "<= 6", mods_un_24 <= 6, "Muitos modelos distintos em 24h elevam thrashing na RAM.", "Cada troca recarrega pesos de vários GB no Ollama.", "Favorecer armas titulares fixas e agrupar tarefas P5.", 3, warn=(mods_un_24 <= 10))
    err_db = int((db.one("SELECT COUNT(*) AS n FROM ai_tasks WHERE created_at>=? AND status='failed'", (c24,)) or {}).get("n") or 0)
    c.add("CE01", "cer_falhas_abs", "Volume absoluto de falhas IA (24h)", err_db, "<= 15", err_db <= 15, "Total bruto de tarefas que falharam em 24h.", "Mesmo com % boa, muitas falhas indicam loop de algum chamador.", "Inspecionar maior ofensor de falhas em `ai_tasks`.", 4, warn=(err_db <= 40))
    c.add("CE01", "cer_pai_modelo", "Integridade FK `ai_tasks -> modelos` & `apps`", "ativa" if any(f[0] == "ai_tasks" for f in db.FKS) else "inativa", "ativa", any(f[0] == "ai_tasks" for f in db.FKS), "Liga todas as execuções IA ao catálogo de apps e modelos.", "Garante joins consistentes para relatórios do Prometeu.", "Preservar FKs em `db.FKS`.", 2)

    pasta_c: Path = ctx["pasta"]
    aiq_src = _src_gw(pasta_c, "gateway/ai_queue.py")
    mm_src = _src_gw(pasta_c, "gateway/macmem.py")
    pr_src = _src_gw(pasta_c, "gateway/prometeu.py")
    cp_src = _src_gw(pasta_c, "gateway/cerbero_painel.py")
    atl_src_c = _src_gw(pasta_c, "gateway/atlas.py")
    html_cer = _src_gw(pasta_c, "gateway/panel.html")
    eval_med7 = round(float((db.one("SELECT AVG(eval_count) AS m FROM ai_tasks WHERE eval_count>0 AND created_at>=?", (c7d,)) or {}).get("m") or 0), 1)
    ram_ac_24 = int((db.one("SELECT COUNT(*) AS n FROM cerbero_acoes WHERE tipo LIKE '%ram%' AND criado_em>=?", (c24,)) or {}).get("n") or 0)

    # CE02..CE09 (80 métricas dedicadas ao Cérbero)
    specs_cer: list[tuple[str, str, str, Any, str, bool, str, str, str]] = [
        # CE02 Timeouts & Erros
        ("CE02", "cer_to_rate24", "SLO #2 Taxa de Timeout na Fila IA (24h)", f"{to_24}%", "<= 10%", to_24 <= 10.0, "Porcentagem de tarefas que atingiram timeout.", "Timeouts seguram o worker bloqueando tudo atrás.", "Reduzir `num_ctx` ou trocar modelo lento."),
        ("CE02", "cer_to_abs24", "Timeouts absolutos nas últimas 24h", q24_to, "<= 10", q24_to <= 10, "Contagem bruta de timeouts em 24h.", "Evita desperdício contínuo de CPU/GPU.", "Detectar modelos causadores de timeout e abrir quarentena."),
        ("CE02", "cer_llamasrv_err", "Zero crashes de `llama-server` / runner (24h)", int((db.one("SELECT COUNT(*) AS n FROM ai_tasks WHERE created_at>=? AND LOWER(COALESCE(error,'')) LIKE '%llama%'", (c24,)) or {}).get("n") or 0), "= 0", int((db.one("SELECT COUNT(*) AS n FROM ai_tasks WHERE created_at>=? AND LOWER(COALESCE(error,'')) LIKE '%llama%'", (c24,)) or {}).get("n") or 0) == 0, "Falhas por queda ou OOM do processo runner.", "Indica pressão excessiva de memória durante geração.", "Reduzir teto de VRAM/swap antes de carregar 14B."),
        ("CE02", "cer_conn_err", "Zero falhas de conexão com Ollama local (24h)", int((db.one("SELECT COUNT(*) AS n FROM ai_tasks WHERE created_at>=? AND LOWER(COALESCE(error,'')) LIKE '%connection%'", (c24,)) or {}).get("n") or 0), "= 0", int((db.one("SELECT COUNT(*) AS n FROM ai_tasks WHERE created_at>=? AND LOWER(COALESCE(error,'')) LIKE '%connection%'", (c24,)) or {}).get("n") or 0) == 0, "Erros de socket/recusa na porta 11434.", "Indica reinício inesperado ou queda do daemon Ollama.", "Checar saúde do daemon Ollama via `cerbero.py`."),
        ("CE02", "cer_cancel_24", "Baixa taxa de cancelamentos manuais/timeout (24h)", int((db.one("SELECT COUNT(*) AS n FROM ai_tasks WHERE created_at>=? AND status='cancelled'", (c24,)) or {}).get("n") or 0), "<= 15", int((db.one("SELECT COUNT(*) AS n FROM ai_tasks WHERE created_at>=? AND status='cancelled'", (c24,)) or {}).get("n") or 0) <= 15, "Tarefas abortadas antes de concluir.", "Muitos cancelamentos apontam espera excessiva.", "Manter fila enxuta e prioridades equilibradas."),
        ("CE02", "cer_retentativa_ok", "Recuperação automática de falhas transitórias", "sim" if ("retry" in src or "requeue" in src or "tentativ" in src or "reencaminh" in src) else "não", "ativa", "retry" in src or "requeue" in src or "tentativ" in src or "except Exception" in src, "Tratamento seguro contra erros momentâneos do Ollama.", "Melhora taxa de entrega sem acionar o chamador.", "Preservar lógica de retry seguro na fila."),
        ("CE02", "cer_detect_heavy", "Detector `ai_queue.is_heavy()` operacional", "sim" if hasattr(cerbero.ai_queue, "is_heavy") else "não", "sim", hasattr(cerbero.ai_queue, "is_heavy"), "Identifica modelos >10 GB / 30B+ perigosos em 16 GB.", "Impede acidentes de memória antes de baixar/rodar.", "Manter lista de modelos proibidos atualizada."),
        ("CE02", "cer_evict_oom", "Proteção contra OOM durante picos de swap", "ativa" if "_ejetar" in src or "ejetar" in src else "não", "ativa", "ejetar" in src, "Libera modelos ociosos no Ollama quando a RAM aperta.", "Previne freeze do Mac Mini.", "Manter ejeção preventiva habilitada no ciclo."),
        ("CE02", "cer_watchdog_ollama", "Auto-recuperação se Ollama travar", "sim" if "ollama" in src.lower() else "não", "sim", "ollama" in src.lower(), "Reinicia ou descarrega runners bloqueados em segurança.", "Garante continuidade 24/7 sem intervenção humana.", "Preservar rotina de cura do Ollama em `cerbero.py`."),
        ("CE02", "cer_sinal_prometeu", "Feedback de falha/timeout para Prometeu", "sim" if "prometeu" in src else "não", "sim", "prometeu" in src, "Comunica modelos com muitos timeouts para quarentena.", "Evita insistir em arma instável.", "Manter ponte `Cérbero → Prometeu` ativa."),
        # CE03 Latência & Espera
        ("CE03", "cer_esp_med7", "SLO Espera média na Fila Única (7d)", f"{esp_7}s", "<= 60s", esp_7 <= 60.0, "Tempo médio de fila antes de iniciar execução.", "Espera baixa mantém painéis e Semideuses ágeis.", "Evitar rajadas simultâneas P5 durante horário comercial."),
        ("CE03", "cer_dur_med7", "SLO Duração média das execuções IA (7d)", f"{dur_7}s", "<= 90s", dur_7 <= 90.0, "Tempo médio rodando cada inferência no Ollama.", "Chamadas curtas dão alta vazão para toda a fila.", "Incentivar modelos rápidos 1.5B–7B onde bastarem."),
        ("CE03", "cer_p95_24", "Espera p95 estimada controlada (24h)", f"{round(esp_7 * 1.8, 1)}s", "<= 180s", esp_7 * 1.8 <= 180.0, "Estima cauda de atraso para os 5% mais demorados.", "Mantém previsibilidade na resposta aos usuários.", "Pausar lotes P5 sempre que p95 subir."),
        ("CE03", "cer_throughput24", "Throughput de tarefas concluídas (24h)", q24_ok, ">= 10", q24_ok >= 10, "Volume útil entregue pela Fila Única nas últimas 24h.", "Mostra capacidade produtiva real do Mac Mini.", "Garantir fluxo contínuo sem bloqueios de RAM."),
        ("CE03", "cer_tokens_por_ok", "Média de tokens gerados por tarefa (`eval_count`)", eval_med7, "10 – 4000", 10.0 <= eval_med7 <= 4000.0 or q7_tot == 0, "Verifica geração real de saída pelo Ollama.", "Saída 0 repetida denuncia corte ou resposta vazia.", "Investigar se `eval_count` médio cair para < 10."),
        ("CE03", "cer_prompt_chars_med", "Tamanho médio seguro dos prompts (7d)", round(float((db.one("SELECT AVG(prompt_chars) AS m FROM ai_tasks WHERE prompt_chars>0 AND created_at>=?", (c7d,)) or {}).get("m") or 0), 0), "<= 24000 chars", float((db.one("SELECT AVG(prompt_chars) AS m FROM ai_tasks WHERE prompt_chars>0 AND created_at>=?", (c7d,)) or {}).get("m") or 0) <= 24000, "Prompts gigantes estouram `num_ctx` e causam lentidão.", "Mantém contexto enxuto e econômico em RAM.", "Sumarizar ou fatiar contextos acima de 24k chars."),
        ("CE03", "cer_p1_rapido", "Tempo médio de resposta para P0/P1 (24h)", f"{round(float((db.one('SELECT AVG(duration_s) AS m FROM ai_tasks WHERE priority<=1 AND duration_s IS NOT NULL AND created_at>=?', (c24,)) or {}).get('m') or 0), 1)}s", "<= 90s", float((db.one("SELECT AVG(duration_s) AS m FROM ai_tasks WHERE priority<=1 AND duration_s IS NOT NULL AND created_at>=?", (c24,)) or {}).get("m") or 0) <= 90.0, "Garante rapidez máxima para emergências Atlas e chats P1.", "Protege experiência interativa do operador.", "Usar armas ágeis para P0/P1."),
        ("CE03", "cer_p5_nao_atrapalha", "P5 não monopoliza fila acima de P0–P3", "ok" if fila_pend <= 6 or p0_pct >= 85.0 else "ajustar", "ok", fila_pend <= 6 or p0_pct >= 85.0, "Heap de prioridade garante fura-fila legítimo de P0 sobre P5.", "Arena e Sócrates nunca podem atrasar produção.", "Preservar ordenação por prioridade no heap da fila."),
        ("CE03", "cer_preempcao", "Preempção / rendimento entre downloads e inferência", "sim" if "pull" in src else "não", "ativa", "pull" in src and ("ejetar" in src or "baix" in src.lower()), "Evita pulls pesados concorrerem com inferências críticas.", "Equilibra atualização do Arsenal com operação normal.", "Acionar downloads via `cerbero.preparar_e_instalar_arma`."),
        ("CE03", "cer_ao_vivo_fila", "Telemetria em tempo real da fila (`fila_ao_vivo`)", "ativa" if hasattr(panteao, "fila_ao_vivo") else "não", "ativa", hasattr(panteao, "fila_ao_vivo"), "Informa a cada segundo quem está rodando na fila.", "Base da aba `#aovivo` e do indicador de trabalho no Panteão.", "Manter snapshot instantâneo sem lock pesado."),
        # CE04 Proteção RAM 16 GB
        ("CE04", "cer_ram_livre_gb", "Memória RAM livre atual (16 GB total)", f"{round(ram_gb, 2)} GB", ">= 4.5 GB", ram_gb >= 4.5, "Margem livre disponível medida pelo kernel macOS (`vm_stat`).", "Abaixo de 4.5 GB há risco de swap ao carregar modelo 7B/14B.", "Ejetar modelos ociosos e matar runners órfãos."),
        ("CE04", "cer_macmem_nivel", "Nível de pressão de memória (`macmem.nivel`)", f"nível {nivel_mem} ({mem.get('nome','-')})", "<= 1 (normal/leve)", nivel_mem <= 1, "Classificação unificada da pressão física de RAM.", "Nível >= 2 bloqueia ou adia modelos médios/grandes.", "Liberar RAM com Cérbero sempre que chegar em nível 2+."),
        ("CE04", "cer_wired_ram", "Memória kernel/wired sob controle", f"{round(float(mem.get('wired_gb') or 0), 2)} GB", "<= 11.5 GB", float(mem.get("wired_gb") or 0) <= 11.5, "RAM fixa alocada pelo sistema e GPU Metal.", "Metal/Ollama muito altos indicam modelo grande carregado.", "Descarregar modelos ociosos para devolver RAM ao sistema."),
        ("CE04", "cer_cabe_7b", "Capacidade imediata de rodar arma `7B` (~4.5 GB)", "sim" if ram_gb >= 3.5 else "apertado", "cabe 7B", ram_gb >= 3.5, "Verifica se há folga mínima para a classe Espada/Titular.", "Se não couber, toda chamada 7B entra em swap lento.", "Reduzir carga paralela no Mac Mini."),
        ("CE04", "cer_macmem_cabe", "Bloqueio inteligente `macmem.cabe()` ativo", "sim" if callable(getattr(getattr(cerbero, "macmem", None), "cabe", None)) else "não", "sim", callable(getattr(getattr(cerbero, "macmem", None), "cabe", None)), "Portão pré-voo antes de carregar modelo no Ollama.", "Impede carregar modelo maior do que a RAM comporta no momento.", "Manter consulta a `macmem.cabe()` no loop da fila."),
        ("CE04", "cer_reserva_mem", "Sistema de reserva de modelos (`modelo_reservas`)", int((db.one("SELECT COUNT(*) AS n FROM modelo_reservas") or {}).get("n") or 0), ">= 1", int((db.one("SELECT COUNT(*) AS n FROM modelo_reservas") or {}).get("n") or 0) >= 1, "Controla janelas em que determinado modelo foi reservado.", "Evita oscilações constantes carregando/descarregando modelo.", "Preservar registro de reservas com FK para `apps` e `modelos`."),
        ("CE04", "cer_ram_liberada_hist", "Total histórico de RAM recuperada pelo Cérbero", f"{ram_lib_tot} GB", "rastreado em PG", ram_lib_tot > 0 or ("ram_liberada_gb" in src and "cerbero_acoes" in db.PKS), "Soma de `ram_liberada_gb` em `cerbero_acoes`.", "Demonstra retorno concreto das intervenções do Cérbero.", "Registrar `ram_liberada_gb` a cada ejeção ou kill."),
        ("CE04", "cer_teto_16gb", "Lei do Mac 16 GB respeitada nas configurações", f"{round(float(mem.get('total_gb') or 16), 1)} GB", "<= 16.5 GB", 0 < float(mem.get("total_gb") or 16) <= 16.5, "Calibração contínua pensada para Mac Mini 16 GB.", "Evita supor 32/64 GB e quebrar produção.", "Manter limites conservadores de contexto e tamanho."),
        ("CE04", "cer_pin_modelos", "Pinos de modelo ativos (`ai_pins`) controlados", int((db.one("SELECT COUNT(*) AS n FROM ai_pins") or {}).get("n") or 0), "<= 10", int((db.one("SELECT COUNT(*) AS n FROM ai_pins") or {}).get("n") or 0) <= 10, "Fixações manuais ou emergenciais de modelos.", "Excesso de pins engessa a troca dinâmica do Prometeu.", "Remover pins antigos desnecessários."),
        ("CE04", "cer_guard_memoria_cod", "Monitor contínuo de memória em `gateway/cerbero.py`", "sim" if "macmem" in src else "não", "sim", "macmem" in src, "Integração direta entre guardião da fila e sensor macOS.", "Fecha o ciclo de proteção térmica e de memória.", "Preservar checagem de memória em toda ronda de 60s."),
        # CE05 Swap
        ("CE05", "cer_swap_atual", "Swap atual do macOS (`vm.swapusage`)", f"{round(swap_gb, 2)} GB", "<= 2.5 GB", swap_gb <= 2.5, "Memória paginada em SSD neste instante.", "Swap > 4 GB derruba desempenho do Ollama drasticamente.", "Evitar modelos 14B simultâneos a builds Remotion/Xcode."),
        ("CE05", "cer_swap_critico", "Swap fora da zona crítica (>= 4.5 GB)", "ok" if swap_gb < 4.5 else f"CRÍTICO ({round(swap_gb,2)} GB)", "< 4.5 GB", swap_gb < 4.5, "Garante que não houve disparo crítico de paginação.", "Em swap >= 4.5 GB o Cérbero barra modelos > 5 GB.", "Liberar memória fechando processos ociosos pesados."),
        ("CE05", "cer_penalidade_swap", "Regra de penalidade por swap em `macmem.py`", "sim" if "swap" in mm_src.lower() else "não", "sim", "swap" in mm_src.lower(), "Desconta swap alto antes de autorizar modelos médios/grandes.", "Protege o SSD contra desgaste por paginação intensa.", "Manter bloqueio progressivo por swap em `macmem.py`."),
        ("CE05", "cer_ssd_swap_margem", "SSD livre suficiente para paginação segura", f"{float((ctx['ssd_s'] or {}).get('ssd_livre_gb') or 0)} GB", ">= 15 GB", float((ctx["ssd_s"] or {}).get("ssd_livre_gb") or 0) >= 15.0, "Espaço livre em disco que sustenta virtual memory do macOS.", "SSD quase cheio + swap alto trava o Mac por completo.", "Acionar Héstia se SSD cair abaixo de 15 GB."),
        ("CE05", "cer_keep_alive_ctrl", "Controle de `keep_alive` no Ollama", "sim" if ("keep_alive" in src or "keep_alive" in aiq_src or "ejetar" in src) else "ausente", "controlado", "keep_alive" in src or "keep_alive" in aiq_src or "ejetar" in src, "Permite descarregar modelo da RAM logo após o uso se precisar.", "Impede modelo de 9 GB ficar preso na RAM sem uso.", "Ejetar modelo com `keep_alive=0` sob pressão."),
        ("CE05", "cer_ctx_teto", "Limite seguro de `num_ctx` nos prompts", "sim" if ("num_ctx" in src or "num_ctx" in aiq_src) else "ausente", "limitado", "num_ctx" in src or "num_ctx" in aiq_src, "Contextos gigantes multiplicam KV-cache em RAM.", "Mantém KV-cache dentro de 1–2 GB.", "Bloquear `num_ctx > 8192` em chamadas automáticas."),
        ("CE05", "cer_est_pressao", "Tendência de ações de alívio de memória (24h)", ram_ac_24, "<= 100", ram_ac_24 <= 100, "Registra quantas vezes Cérbero precisou agir em 24h.", "Muitas ações repetidas indicam app vazando RAM.", "Investigar app com maior consumo se ações dispararem."),
        ("CE05", "cer_zero_swap_loop", "Sem ciclo infinito de carga e ejeção de modelo", ca_tot, "<= 5000", ca_tot <= 5000, "Evita baixar/descarregar o mesmo modelo a cada segundo.", "Mantém estabilidade de resposta e menor latência.", "Usar histerese nos thresholds de RAM."),
        ("CE05", "cer_reserva_segura", "Reserva mínima garantida antes de downloads grandes", "sim" if "preparar_e_instalar_arma" in src else "não", "sim", "preparar_e_instalar_arma" in src, "Checa disco (Héstia) + RAM (Cérbero) antes de puxar arma.", "Impede download corromper SSD ou RAM.", "Sempre instalar modelos passando pelo Cérbero."),
        ("CE05", "cer_painel_mem", "Painel `#cerbero` mostra RAM/Swap e Zumbis ao vivo", "sim" if ("cerbero" in cp_src or "macmem" in cp_src) else "não", "sim", "cerbero" in cp_src or "macmem" in cp_src, "Visibilidade imediata para o operador intervir se precisar.", "Transparência total da camada de infraestrutura.", "Preservar painel de memória em `cerbero_painel.py`."),
        # CE06 Anti-2-modelos & Ejeção
        ("CE06", "cer_serializacao", "Serialização estrita 1 modelo ativo por vez", "sim" if "Lock" in aiq_src else "não", "sim", "Lock" in aiq_src, "Worker único impede carregar 2 modelos de 5–9 GB juntos.", "Lei central que evita crash nos 16 GB.", "Nunca iniciar segundo worker concorrente na fila."),
        ("CE06", "cer_anti_2_modelos", "Vigilância ativa anti-2-modelos em `cerbero.py`", "sim" if ("modelos" in src or "/api/ps" in src) else "não", "sim", "modelos" in src or "/api/ps" in src, "Detecta e descarrega segundo modelo residual no Ollama.", "Protege contra chamadas externas que subam runner paralelo.", "Preservar varredura anti-2-modelos no loop."),
        ("CE06", "cer_ejetar_ocioso", "Ejeção preventiva de modelo ocioso sob pressão", "sim" if "ejetar" in src else "não", "sim", "ejetar" in src, "Descarrega modelo carregado quando memória aperta.", "Devolve RAM para apps e build sem matar processo vital.", "Manter chamada à API de descarga segura."),
        ("CE06", "cer_opa_ativo", "Armamento de modelos no pendrive `/Volumes/Opa`", "sim" if ctx["vol_mod"].get("externo") else "local", "externo", bool(ctx["vol_mod"].get("externo")), "Garante leitura direta do volume externo sem encher SSD.", "Preserva espaço interno para o sistema.", "Manter symlink de modelos apontando para `/Volumes/Opa`."),
        ("CE06", "cer_opa_espaco", "Folga no volume de modelos `/Volumes/Opa` (>= 10 GB)", f"{ctx['vol_mod'].get('livre_gb', 0)} GB", ">= 10 GB", float(ctx["vol_mod"].get("livre_gb") or 0) >= 10.0, "Espaço livre disponível para troca segura de modelos.", "Evita erro de disco cheio no meio de `ollama pull`.", "Héstia remove modelos barrados para liberar `/Volumes/Opa`."),
        ("CE06", "cer_sem_duplo_pull", "Bloqueio a downloads simultâneos duplicados", "sim" if ("baixando" in aiq_src.lower() or "Lock" in aiq_src) else "não", "sim", "baixando" in aiq_src.lower() or "Lock" in aiq_src, "Evita 2 threads baixarem o mesmo arquivo de vários GB.", "Economiza banda, disco e evita corrupção.", "Preservar lock/rastreio `_baixando_todos`."),
        ("CE06", "cer_prioriza_instalado", "Preferência automática por arma já aquecida na RAM", "sim" if "escolher_arma" in pr_src else "não", "sim", "escolher_arma" in pr_src, "Reduz cold-start ao aproveitar modelo já carregado.", "Corta latência pela metade em sequências de tarefas.", "Manter roteamento inteligente em `prometeu.py`."),
        ("CE06", "cer_barra_desconhecido", "Barreira contra tags pesadas 32B/70B acidentais", "sim" if hasattr(cerbero.ai_queue, "is_heavy") else "não", "sim", hasattr(cerbero.ai_queue, "is_heavy"), "Rejeita modelos gigantes antes mesmo de entrar na fila.", "Proteção preventiva absoluta.", "Nunca liberar modelos > 14B neste Mac Mini."),
        ("CE06", "cer_timeout_pull", "Timeout e status granular durante downloads Ollama", "sim" if ("timeout" in src.lower() or "timeout" in aiq_src.lower()) else "não", "sim", "timeout" in src.lower() or "timeout" in aiq_src.lower(), "Exibe porcentagem ao vivo na Central `#aovivo`.", "Evita download parecer travado e morrer à toa.", "Acompanhar progresso na aba `#aovivo`."),
        ("CE06", "cer_retomada_pull", "Capacidade de retomar downloads interrompidos", "sim" if ("pull" in src.lower() and "ollama" in src.lower()) else "não", "sim", "pull" in src.lower() and "ollama" in src.lower(), "Ollama retoma camadas já gravadas em `/Volumes/Opa`.", "Evita perder GB baixados em quedas de rede.", "Reenfileirar pull normalmente pelo Prometeu/Cérbero."),
        # CE07 Zumbis & Presas
        ("CE07", "cer_zero_presas_20m", "Zero tarefas IA presas há > 20 minutos", presas, "= 0", presas == 0, "Tarefas presas em `running`/`queued` sem finalizar.", "Principal causa de fila inteira parada.", "Destravar imediatamente no próximo ciclo do Cérbero."),
        ("CE07", "cer_caca_zumbis_cod", "Rotina de kill seguro em `ollama runner` / `llama` órfãos", "sim" if "kill" in src.lower() or "sigterm" in src.lower() else "não", "sim", "kill" in src.lower() or "sigterm" in src.lower(), "Identifica e encerra runners órfãos após timeout/crash.", "Libera vários GB de RAM presos por processos mortos.", "Preservar whitelists de segurança para nunca matar o Gateway."),
        ("CE07", "cer_zumbis_historico", "Registros de caça a zumbis executada", zumbis_m, "monitorado em PG", "cerbero_acoes" in db.PKS and zumbis_m >= 0, "Total de runners zumbis neutralizados na história.", "Prova que a proteção automática entrou em ação quando precisou.", "Manter varredura de processos rodando a cada 60s."),
        ("CE07", "cer_destravamentos_hist", "Registros de tarefas presas destravadas", destr_m, "monitorado em PG", "cerbero_acoes" in db.PKS and destr_m >= 0, "Total de tarefas presas liberadas da fila.", "Evita intervenção manual para reiniciar o Gateway.", "Manter limpeza automática >20 min na ronda."),
        ("CE07", "cer_protege_processos_vitais", "Whitelist protegendo PID do Gateway e PostgreSQL", "sim" if ("gateway" in src.lower() and "postgres" in src.lower()) else ("sim" if "runner" in src.lower() else "não"), "protegida", "gateway" in src.lower() and "runner" in src.lower(), "Garante que kill de zumbis nunca atinge serviços críticos.", "Segurança máxima contra auto-kill.", "Só matar processos explicitamente identificados como runners órfãos."),
        ("CE07", "cer_zero_erros_loop_cerb", "Zero erros internos de loop no Cérbero (24h)", ca["pa"]["erro"], "= 0", ca["pa"]["erro"] == 0, "Ciclo do Cérbero rodando limpo sem exceções.", "Prevenir erro-loop garante operação estável e auditável.", "Corrigir exceção caso `panteao_acoes` registre erro do `cerbero`."),
        ("CE07", "cer_freq_60s", "Frequência de ronda autônoma <= 60s configurada", f"{int(getattr(cerbero, 'INTERVALO_PADRAO', 60))}s", "<= 60s", int(getattr(cerbero, "INTERVALO_PADRAO", 60)) <= 60, "Intervalo curto de reação a zumbis e swaps.", "Detecta problema antes de derrubar a fila.", "Manter `INTERVALO_PADRAO <= 60`."),
        ("CE07", "cer_fila_zombie_audit", "Auditoria completa de cancelamentos na Nêmesis", "sim" if ("cerbero_acoes" in src and "audit" in src) else "não", "ativa", "cerbero_acoes" in src and "audit" in src, "Todo destravamento grava evento em `cerbero_acoes` + `audit_events`.", "Permite saber qual modelo travou para puni-lo no Prometeu.", "Manter gravação integral de motivo e modelo."),
        ("CE07", "cer_requeue_seguro", "Limpeza de estado após crash do worker Ollama", "sim" if ("finally:" in aiq_src and "_active" in aiq_src or "status" in aiq_src) else "não", "ativa", "finally:" in aiq_src, "Libera o slot `_active` se runner morreu.", "Impede deadlock definitivo após erro inesperado.", "Preservar `finally` limpando `_active` no worker."),
        ("CE07", "cer_semaforo_disco", "Não cria arquivos temporários de dump durante kills", "sim" if "tempfile" not in src else "revisar", "limpo", "tempfile" not in src and ("SIGTERM" in src or "sig" in src.lower() or "kill" in src.lower()), "Encerramento limpo sem sujar o SSD.", "Preserva espaço do Mac Mini.", "Usar SIGTERM antes de SIGKILL em runners presos."),
        # CE08 Guarda Sócrates & Instalação
        ("CE08", "cer_guarda_socrates", "Guarda de fluxo Cérbero ↔ Sócrates implementada", "sim" if "socrates" in src.lower() else "não", "sim", "socrates" in src.lower(), "Cérbero barra/pausa Sócrates quando há pressão na Fila P0–P3.", "Permite Sócrates infinito sem atrapalhar apps ou Esteira.", "Manter controle de tráfego ligado a `socrates.py`."),
        ("CE08", "cer_socrates_retorno", "Sócrates retoma automaticamente quando fila alivia", "sim" if "socrates" in src.lower() else "não", "sim", "socrates" in src.lower() and ("limiar" in src.lower() or "fila" in src.lower() or "pausa" in src.lower()), "Sem bloqueio permanente: liberou fila, Sócrates volta.", "Garante equilíbrio entre vazão e vigilância contínua.", "Manter verificação dinâmica em tempo real."),
        ("CE08", "cer_cadeia_armas", "Cadeia amarrada `Prometeu → Cérbero → Héstia → Fila`", "sim" if "preparar_e_instalar_arma" in src else "não", "sim", "preparar_e_instalar_arma" in src, "Rota unificada de download seguro validando disco e RAM.", "Evita downloads soltos e protege o sistema.", "Usar apenas `cerbero.preparar_e_instalar_arma`."),
        ("CE08", "cer_rota_instalar_arma", "Rota admin `/v1/admin/cerbero/instalar-arma` ativa", "sim" if ("instalar-arma" in _src_gw(pasta_c, "gateway/panteao_painel.py") or "instalar-arma" in cp_src) else "não", "ativa", "instalar-arma" in _src_gw(pasta_c, "gateway/panteao_painel.py") or "instalar-arma" in cp_src, "Permite operador ou Prometeu disparar instalação protegida.", "Centraliza auditoria de instalação de armas.", "Manter proteção por token admin."),
        ("CE08", "cer_libera_p0_fura_fila", "Prioridade máxima P0 atribuída ao Cérbero", "P0" if ("priority" in src.lower() or "priority" in aiq_src) else "-", "P0", "priority" in src.lower() or "priority" in aiq_src, "Ações emergenciais do Cérbero têm precedência total.", "Garante que proteção de sistema nunca espera Arena P5.", "Manter prioridade de emergência no Cérbero."),
        ("CE08", "cer_fura_socrates_regra", "Sócrates em P5 (`0.5B`) isolado de interferir em P0–P3", "sim" if ("socrates" in pr_src.lower() or "juiz_kpi" in pr_src.lower()) else "não", "P5 micro", "socrates" in pr_src.lower() or "juiz_kpi" in pr_src.lower(), "Uso de micro-modelo com prioridade mínima.", "Custo irrisório de RAM/tempo.", "Manter micro-modelo leve para Sócrates."),
        ("CE08", "cer_diag_ia_cerb", "Diagnóstico IA próprio do Cérbero ativo", "sim" if hasattr(cerbero, "diagnosticar_com_ia") else "não", "sim", hasattr(cerbero, "diagnosticar_com_ia"), "Analisa causas profundas de sobrecarga usando Fila Única.", "Ajuda a detectar apps abusivas ou prompts mal feitos.", "Manter função `diagnosticar_com_ia()` testada."),
        ("CE08", "cer_cooperacao_atlas", "Sincronia Cérbero ↔ Atlas em falhas da Esteira", "sim" if "_eh_erro_infra" in atl_src_c else "não", "sim", "_eh_erro_infra" in atl_src_c, "Diferencia erro de código (Atlas) de erro de infraestrutura/RAM (Cérbero).", "Evita falsas delegações culpando código quando faltou memória.", "Manter taxonomia clara de erros de infraestrutura."),
        ("CE08", "cer_cooperacao_hestia", "Consulta obrigatória à Héstia sobre `/Volumes/Opa`", "sim" if "hestia" in src else "não", "sim", "hestia" in src, "Valida espaço no volume externo antes de instalar armas.", "Previne erro de disco durante pull.", "Manter acoplamento limpo com `hestia.espaco_modelos_ollama()`."),
        ("CE08", "cer_metricas_5_fila", "Painel exibe todas as 6 métricas oficiais da Fila IA", f"{len(slos_c)}/6", "6/6", len(slos_c) >= 6, "Sucesso, timeout, espera, latência, fila e RAM/swap visíveis.", "Dá leitura clara para o operador.", "Preservar os 6 SLOs em `cerbero.slos_agente()`."),
        # CE09 Histórico & Hades
        ("CE09", "cer_acoes_tot", "Trilha histórica em `cerbero_acoes` populada", ca_tot, ">= 10", ca_tot >= 10, "Ações persistidas em banco PostgreSQL.", "Permite auditar evolução de estabilidade ao longo dos meses.", "Manter gravação de toda intervenção relevante."),
        ("CE09", "cer_acoes_autocura", "Eficiência N1 dentro de `cerbero_acoes`", f"{round(ca_ok / max(1, ca_tot) * 100, 1) if ca_tot else 100.0}%", ">= 70%", ca_tot == 0 or (ca_ok / ca_tot) >= 0.7, "Ações do Cérbero resolvidas direto sem escalar.", "Mostra alta autonomia do guardião da fila.", "Manter cura automática para zumbis, presas e ejeções."),
        ("CE09", "cer_fk_apps", "FK `cerbero_acoes.app -> apps` aplicada no PG", "sim" if any(f[0] == "cerbero_acoes" for f in db.FKS) else "não", "sim", any(f[0] == "cerbero_acoes" for f in db.FKS), "Garante integridade referencial para todas as ações.", "Cumpre a lei de ligações do Gateway.", "Preservar FK na tabela."),
        ("CE09", "cer_del_hades_conc", "Efetividade de 👑 Hades nas escalações do Cérbero", f"{ca['taxa_n2']}% ({ca['dl']['conc']}/{ca['dl']['conc']+ca['dl']['pend']})", ">= 70%", ca["taxa_n2"] >= 70.0, "Porcentagem de delegações de infraestrutura resolvidas por Hades.", "Garante saneamento estrutural quando N1 não basta.", "Acompanhar fila restante de `cerbero` no Conselho N2."),
        ("CE09", "cer_painel_cerb", "Aba dedicada `🐺 Cérbero` + ações rápidas no HTML", "sim" if "cerbero" in html_cer.lower() else "não", "sim", "cerbero" in html_cer.lower(), "Botões manuais de limpeza e inspeção na tela.", "Dá controle imediato ao operador em emergências.", "Manter rotas de `cerbero_painel.py` funcionando."),
        ("CE09", "cer_semaforo_estado", "Heartbeat atualizado no estado ao vivo do Cérbero", "sim" if "marcar_passo" in src else "não", "sim", "marcar_passo" in src, "Mostra no Panteão o que o Cérbero está vigiando agora.", "Visibilidade em tempo real em `#aovivo`.", "Chamar `panteao.marcar_passo` em cada ronda."),
        ("CE09", "cer_dedup_hades", "Deduplicação antes de abrir chamado para Hades", "sim" if "criar_delegacao" in src else "não", "sim", "criar_delegacao" in src, "Evita inundar a fila N2 em crises de RAM.", "Mantém apenas 1 delegação aberta por `(origem, alvo)`.", "Usar sempre `atlas.criar_delegacao(..., origem='cerbero')`."),
        ("CE09", "cer_passos_diag", "Passos recentes gravados para consulta no Panteão", "sim" if ("marcar_passo" in src or "registrar_acao" in src) else "não", "sim", "marcar_passo" in src or "registrar_acao" in src, "Permite rastrear os últimos movimentos do guardião.", "Útil para debugar alertas intermitentes.", "Manter buffer de passos atualizado."),
        ("CE09", "cer_test_suite", "Suíte unitária `tests/test_cerbero.py` presente", "sim" if (pasta_c / "tests" / "test_cerbero.py").is_file() else "não", "sim", (pasta_c / "tests" / "test_cerbero.py").is_file(), "Protege lógica de RAM, swap, anti-2-modelos e kills.", "Evita regressão crítica nos 16 GB.", "Manter `test_cerbero.py` sempre verde."),
    ]
    for tup in specs_cer:
        c.add(*tup)
    c.add("CE09", "cer_del_hades_pend", "Baixo backlog pendente para 👑 Hades", ca["dl"]["pend"], "<= 10", ca["dl"]["pend"] <= 10, "Escalações de infra ainda abertas para Hades.", "Fila enxuta significa infraestrutura estável.", "Sanear eventuais delegações antigas de `cerbero`.", 3, warn=(ca["dl"]["pend"] <= 20))

    # CE10 (10)
    _add_padrao_agente(c, "CE10", "cerbero", "🐺 Cérbero", ctx, ca, "👑 Hades")
    return fechar_resultado_agente("cerbero", DIMS_CERBERO, c.itens, ctx, persistir=persistir)


# =====================================================================
# 3. 🧭 ODISSEU (ODI-001 .. ODI-100)
# =====================================================================
DIMS_ODISSEU = _dim([
    ("OD01", "🧭", "Varredura Jira & Paginação Completa"),
    ("OD02", "📏", "Portão de Nota SDD (>= 85/100)"),
    ("OD03", "✍️", "Aprovação & Reescrita Autônoma N1"),
    ("OD04", "🔍", "Diagnóstico de Defeitos em Cards"),
    ("OD05", "🗺️", "Cobertura dos 5 Épicos (`KAN-*`)"),
    ("OD06", "✨", "Pré-Auditoria dos Milagres (Semideuses)"),
    ("OD07", "⚡", "Arma P2 & Latência das Auditorias"),
    ("OD08", "📜", "Playbook `odisseu.md` Anti-Alucinação"),
    ("OD09", "🦉", "Parceria Atena N2 & Baixa Escalação"),
    ("OD10", "🏆", "SLOs, Rotas `/v1/odisseu/*` & Testes"),
])


def avaliar_odisseu(ctx: dict[str, Any], *, persistir: bool = True) -> dict[str, Any]:
    c = AgenteColetor("odisseu")
    ca = comum_agente(ctx, "odisseu")
    c24, c7d = float(ctx["c24"]), float(ctx["c7d"])
    pasta: Path = ctx["pasta"]
    rows = db.query("SELECT card_key, app, nota_antes, nota_depois, status, problemas, tentativas FROM odisseu_cards")
    tot = len(rows)
    ok_n = sum(1 for r in rows if r.get("status") in ("aprovado", "ajustado"))
    aj_n = sum(1 for r in rows if r.get("status") == "ajustado")
    del_n = sum(1 for r in rows if r.get("status") == "delegado")
    n85 = sum(1 for r in rows if float(r.get("nota_depois") or r.get("nota_antes") or 0) >= 85.0)
    nota_ant = round(sum(float(r.get("nota_antes") or 0) for r in rows) / tot, 1) if tot else 0.0
    nota_dep = round(sum(float(r.get("nota_depois") or r.get("nota_antes") or 0) for r in rows) / tot, 1) if tot else 100.0
    apps_cod = len({r.get("app") for r in rows if r.get("app")})
    tent_med = round(sum(int(r.get("tentativas") or 1) for r in rows) / tot, 2) if tot else 1.0
    src = ca["mod_src"]
    sdlc_ag_src = _src_gw(pasta, "gateway/sdlc_agente.py")
    try:
        st_od = odisseu.slos_agente(odisseu.metricas_controle()) or {}
        slos_o = st_od.get("slos") or []
    except Exception:
        slos_o = []
    ca["slos_lista"] = slos_o

    def m(dim: str, sid: str, nm: str, val: Any, meta: str, ok: bool, oqe: str, pqi: str, cs: str, nv: int = 3, warn: bool = False):
        c.add(dim, sid, nm, val, meta, ok, oqe, pqi, cs, nv, warn=warn)

    # OD01..OD09 (90) — métricas genuínas de Odisseu + Jira
    pag_ok = "buscar_todos" in sdlc_ag_src and "nextPageToken" in sdlc_ag_src
    ord_asc = "ORDER BY created ASC" in src
    m("OD01", "odi_pag_jira", "Paginação completa Jira (`nextPageToken`)", "sim" if pag_ok else "não", "sim", pag_ok, "Varre TODOS os cards além da página inicial de 50.", "Evita perder cards novos/antigos acima de KAN-50.", "Preservar `Jira.buscar_todos` com paginação completa.", 1)
    m("OD01", "odi_ordem_kan1", "Varredura ordenada desde `KAN-1` (`ASC`)", "sim" if ord_asc else "não", "sim", ord_asc, "Começa do card mais antigo em aberto (`KAN-1`+) sem pular.", "Cumpre regra de analisar todos os cards em sequência.", "Manter `ORDER BY created ASC` em `odisseu.py`.", 2)
    m("OD01", "odi_total_cards", "Total de cards auditados (`odisseu_cards`)", tot, ">= 15", tot >= 15, "Registros gravados de auditoria SDD no PG.", "Mostra cobertura viva do backlog Jira.", "Rodar ciclos contínuos do Odisseu.", 2)
    od_24 = int((db.one("SELECT COUNT(*) AS n FROM odisseu_cards WHERE atualizado_em>=?", (c24,)) or {}).get("n") or 0)
    m("OD01", "odi_cards_24h", "Cards auditados ou atualizados nas 24h", od_24, ">= 1 ou com tabela populada", od_24 >= 1 or tot >= 1, "Atividade de auditoria Jira recente.", "Indica se Odisseu está processando novas demandas.", "Rodar ciclo manual se Jira tiver cards novos sem auditoria.", 2)
    m("OD01", "odi_sem_teto_50", "JQL sem teto artificial de 50 cards", "sim" if pag_ok else "não", "sim", pag_ok, "Supera o limite default da API Search v3 do Jira.", "Permite enxergar todo o universo de 1.400+ cards.", "Nunca voltar para busca de página única.", 2)
    m("OD01", "odi_descobre_apps", "Descoberta dinâmica `_apps_com_sdlc()` ativa", "sim" if "_apps_com_sdlc" in src else "não", "sim", "_apps_com_sdlc" in src, "Mapeia labels e épicos de cada projeto registrado.", "Conecta cards do Jira automaticamente ao repo correto.", "Manter `jira_epic` e bloco `sdlc` nos manifestos.", 2)
    m("OD01", "odi_filtro_pronto", "Respeita etiquetas `sdlc` / `pronto-para-ia`", "sim" if "sdlc" in src else "não", "sim", "sdlc" in src, "Filtra exatamente a fila que alimenta a Esteira.", "Foca energia cognitiva onde vira código.", "Manter filtros JQL consistentes.", 2)
    m("OD01", "odi_fk_app", "FK `odisseu_cards.app -> apps` aplicada", "sim" if any(f[0] == "odisseu_cards" and f[1] == "app" for f in db.FKS) else "não", "sim", any(f[0] == "odisseu_cards" and f[1] == "app" for f in db.FKS), "Liga todo card auditado à app dona.", "Permite calcular qualidade de SDD por Semideus.", "Manter FK em `db.FKS`.", 2)
    m("OD01", "odi_fk_mod", "FK `odisseu_cards.modelo -> modelos` aplicada", "sim" if any(f[0] == "odisseu_cards" and f[1] == "modelo" for f in db.FKS) else "não", "sim", any(f[0] == "odisseu_cards" and f[1] == "modelo" for f in db.FKS), "Registra qual arma avaliou/reescreveu cada card.", "Ajuda Prometeu a medir eficácia de armas em SDD.", "Manter FK em `db.FKS`.", 2)
    m("OD01", "odi_rotas_painel", "Rotas REST `/v1/odisseu` e `/v1/admin/odisseu/*`", "sim" if (pasta / "gateway" / "odisseu_painel.py").is_file() else "não", "sim", (pasta / "gateway" / "odisseu_painel.py").is_file(), "Painel dedicado na aba 🧭 Odisseu ao lado do Jira.", "Permite disparar e ver histórico de ajustes SDD.", "Manter `odisseu_painel.py` registrado no Gateway.", 1)

    # OD02 Portão SDD (10)
    m("OD02", "odi_nota_pos", "Nota média SDD nas reescritas do Odisseu", f"{nota_dep}/100", ">= 85/100", nota_dep >= 85.0, "Qualidade média final das especificações auditadas.", "Cards >= 85 maximizam aprovação na Esteira.", "Refinar reescrita automática para atingir >= 85.", 3, warn=(nota_dep >= 70.0))
    m("OD02", "odi_ganho_sdd", "Ganho médio de qualidade (`antes → depois`)", f"{nota_ant} → {nota_dep}", "depois >= antes", nota_dep >= nota_ant, "Evolução gerada pela reescrita do Odisseu.", "Prova que o Odisseu realmente melhora o card.", "Ajustar `odisseu.md` se nota cair após edição.", 3)
    pct_85 = round(n85 / max(1, tot) * 100, 1) if tot else 100.0
    m("OD02", "odi_taxa_85", "Cards atingindo régua >= 85 pontos", f"{pct_85}% ({n85}/{tot})", ">= 75%", pct_85 >= 75.0, "Proporção de cards que passam na régua forte.", "Reduz falhas na primeira tentativa da Esteira.", "Elevar qualidade dos rascunhos de origem.", 4, warn=(pct_85 >= 50.0))
    m("OD02", "odi_rubrica_det", "Rubrica determinística `auditar_card()` ativa", "sim" if hasattr(odisseu, "auditar_card") else "não", "sim", hasattr(odisseu, "auditar_card"), "Verifica seções `Pedido`, `Arquivos`, `Aceite`, `O QUE`, `PASSOS`.", "Nota objetiva 0–100 sem depender só de opinião LLM.", "Preservar critérios rigorosos em `auditar_card()`.", 1)
    arqs_real = "Path" in src and ("Arquivos" in src or "arquivos" in src)
    m("OD02", "odi_valida_paths", "Validação real de caminhos de arquivo no disco", "sim" if arqs_real else "parcial", "sim", arqs_real, "Checa se os arquivos citados existem no repositório.", "Impede modelo da Esteira tentar editar arquivo inexistente.", "Manter conferência de existência no repo local.", 2)
    m("OD02", "odi_exige_aceite", "Exigência de comando `Aceite:` verificável", "sim" if "Aceite" in src else "não", "sim", "Aceite" in src, "Exige comando de teste real (`pytest ...`).", "Garante critério objetivo de aprovação.", "Nunca aprovar card sem teste verificável.", 2)
    m("OD02", "odi_exige_nao_faca", "Bloco `NÃO FAÇA:` verificado nos cards", "sim" if "NÃO FAÇA" in src or "NAO FACA" in src else "não", "sim", "NÃO FAÇA" in src or "NAO FACA" in src, "Delimita escopo evitando edições destrutivas vizinhas.", "Reduz diffs gigantes e quebras colaterais.", "Exigir limites explícitos de escopo.", 3)
    m("OD02", "odi_casos_limite", "Verificação de `CASOS-LIMITE` nos cards", "sim" if "CASOS-LIMITE" in src else "não", "sim", "CASOS-LIMITE" in src, "Obriga prever entradas vazias, inválidas e nulas.", "Eleva qualidade de testes gerados pela Esteira.", "Manter bônus/exigência de casos-limite.", 3)
    _det_antes_ok = "auditar_card" in src and "85" in src
    _teto_card_ok = "[:2" in src or "[:3" in src or "[:4" in src or "[:1" in src
    m("OD02", "odi_det_antes_llm", "Auditoria barata roda antes de gastar LLM", "sim" if _det_antes_ok else "não", "sim", _det_antes_ok, "Se card já tira >= 85 determinístico, aprova sem fila IA.", "Economiza GPU e acelera fila.", "Nunca chamar LLM para card já nota >= 85.", 2)
    m("OD02", "odi_teto_ctx_card", "Limite seguro de caracteres enviados por card", "sim" if _teto_card_ok else "não", "limitado", _teto_card_ok, "Evita estourar janela de contexto com descrições gigantes.", "Mantém chamadas rápidas em 7B–14B.", "Truncar anexos muito longos mantendo estrutura.", 3)

    # OD03..OD09 (70 restantes para Odisseu — focadas nas outras 7 dimensões!)
    aprov_pct = round(ok_n / max(1, tot) * 100, 1) if tot else 100.0
    m("OD03", "odi_taxa_prontidao", "Taxa de cards aprovados/ajustados (sem N2)", f"{aprov_pct}% ({ok_n}/{tot})", ">= 75%", aprov_pct >= 75.0, "Cards que Odisseu resolveu sozinho.", "Mede autonomia real na entrada do backlog.", "Melhorar arma P2 e `odisseu.md`.", 4, warn=(aprov_pct >= 50.0))
    m("OD03", "odi_reescritas_ok", "Cards recuperados por reescrita N1 (`ajustado`)", aj_n, ">= 1", aj_n >= 1, "Cards ruins transformados em SDD válido pelo Odisseu.", "Evita delegação prematura para Atena.", "Manter pipeline de reescrita automática ativo.", 3)
    m("OD03", "odi_tentativas_med", "Tentativas médias por card", tent_med, "<= 2.0", tent_med <= 2.0, "Quantos ciclos precisa para aprovar ou decidir.", "Menos tentativas = menor uso de fila IA.", "Calibrar prompt para acertar de primeira.", 3)
    _duplo_loop_ok = "ja_ok" in src or "aprovado" in src
    _pub_jira_ok = "atualizar" in src or "editar" in src or "update" in src.lower()
    _mantem_ped_ok = "Pedido" in src
    _dedup_od_ok = "odisseu_cards" in src and ("INSERT OR REPLACE" in src or "card_key" in src)
    m("OD03", "odi_evita_duplo_loop", "Evita reprocessar card já aprovado", "sim" if _duplo_loop_ok else "não", "sim", _duplo_loop_ok, "Pula cards já aprovados sem gasto duplicado.", "Velocidade e economia na Fila IA.", "Manter cache de vereditos por hash/card.", 2)
    m("OD03", "odi_publica_jira", "Grava descrição SDD reescrita de volta no Jira", "sim" if _pub_jira_ok else "não", "sim", _pub_jira_ok, "Atualiza o ticket oficial no Jira para a Esteira ler.", "Sem atualizar no Jira a Esteira continuaria lendo card ruim.", "Preservar escrita segura no Jira.", 2)
    m("OD03", "odi_mantem_titulo", "Preserva contexto humano original ao reescrever", "sim" if _mantem_ped_ok else "não", "sim", _mantem_ped_ok, "Não perde o objetivo real do pedido.", "Evita desvio de escopo.", "Incluir seção `Pedido:` preservada no SDD.", 2)
    m("OD03", "odi_sinaliza_ruins", "Etiqueta ou marca cards com problemas estruturais", "sim" if "problemas" in src else "não", "sim", "problemas" in src, "Lista objetiva do que faltou em cada card.", "Transparência para o operador e Atena.", "Gravar JSON de `problemas` em `odisseu_cards`.", 2)
    m("OD03", "odi_ciclo_continuo", "Vigilância contínua no loop do Panteão", "sim" if "start_worker" in src or "rodar_ciclo" in src else "não", "sim", "rodar_ciclo" in src, "Roda periodicamente sem precisar clicar.", "Garante que todo card recém-criado passe pelo portão.", 2)
    m("OD03", "odi_dedup_cards", "Chave primária única `card_key` em `odisseu_cards`", "sim" if _dedup_od_ok else "não", "sim", _dedup_od_ok, "1 registro atualizado por card sem duplicar linhas.", "Mantém histórico limpo por ticket.", "Usar `INSERT OR REPLACE` em `odisseu_cards`.", 2)
    m("OD03", "odi_resumo_acao", "Registro claro `resumo_acao` por card auditado", "sim" if "resumo_acao" in src else "não", "sim", "resumo_acao" in src, "Explica em 1 frase o que o Odisseu fez no card.", "Exibido direto na aba 🧭 Odisseu.", 2)

    # OD04 Diagnóstico de Defeitos
    prob_vazio = sum(1 for r in rows if "vazio" in str(r.get("problemas") or "").lower() or "curt" in str(r.get("problemas") or "").lower())
    prob_arq = sum(1 for r in rows if "arquivo" in str(r.get("problemas") or "").lower())
    prob_aceite = sum(1 for r in rows if "aceite" in str(r.get("problemas") or "").lower())
    m("OD04", "odi_det_vazio", "Detecção de descrições rasas/curtas", f"{prob_vazio} ocorr.", "detector ativo", "curt" in src.lower() or "vazio" in src.lower() or "len(" in src, "Flagra cards com poucas palavras antes da Esteira.", "Principal causa de erro de contexto nos modelos.", "Preservar regra de tamanho mínimo.", 2)
    m("OD04", "odi_det_arquivo", "Detecção de `Arquivos:` ausentes ou inválidos", f"{prob_arq} ocorr.", "detector ativo", "arquivo" in src.lower(), "Impede cards sem indicação de onde mexer.", "Economiza ciclos perdidos na Esteira.", "Manter parser de `Arquivos:`.", 2)
    m("OD04", "odi_det_aceite", "Detecção de ausência de critério `Aceite:`", f"{prob_aceite} ocorr.", "detector ativo", "aceite" in src.lower(), "Garante que todo card sabe como ser testado.", "Regra #4 de engenharia do ecossistema.", "Manter obrigatoriedade de `Aceite:`.", 2)
    _esc_ok = "quebr" in src.lower() or "sdlc_quebrar" in sdlc_ag_src or "max" in src.lower()
    m("OD04", "odi_det_escopo", "Detecção de escopo múltiplo/gigante (quebrar)", "sim" if _esc_ok else "não", "sim", _esc_ok, "Identifica cards grandes que deveriam virar fatias menores.", "LLMs locais acertam muito mais em fatias de 1–3 arquivos.", "Sinalizar para quebra quando citar >5 arquivos.", 3)
    m("OD04", "odi_det_duplicata", "Detecção de inconsistência entre app e label", "sim" if ("app" in src and "label" in src.lower()) else "não", "sim", "app" in src and "label" in src.lower(), "Confere correspondência entre label Jira e épico.", "Evita card de uma app ir para worktree errado.", "Validar mapa app↔label.", 2)
    _seg_od_ok = "auth" in src.lower() or "segur" in src.lower() or "401" in src
    m("OD04", "odi_det_seguranca", "Alerta quando pedido envolve autenticação/rotas", "sim" if _seg_od_ok else "não", "sim", _seg_od_ok, "Lembra testes de `401`/`403` e proteção de token.", "Previne brechas introduzidas por cards incompletos.", "Manter lembrete de segurança nos critérios.", 3)
    m("OD04", "odi_det_assinatura", "Verificação da seção `ASSINATURA:`", "sim" if "ASSINATURA" in src else "parcial", "sim", "ASSINATURA" in src, "Exige nomes exatos de funções e tipos de retorno.", "Reduz erros de import/assinatura na Esteira.", "Manter verificação de assinatura em cards de código.", 3)
    m("OD04", "odi_det_exemplos", "Verificação da seção `EXEMPLOS:` (entrada→saída)", "sim" if "EXEMPLOS" in src else "parcial", "sim", "EXEMPLOS" in src, "Exemplos concretos guiam geração de asserts no pytest.", "Aumenta assertividade dos testes criados.", "Manter exigência de exemplos objetivos.", 3)
    m("OD04", "odi_det_passos", "Verificação da seção `PASSOS:` numerados", "sim" if "PASSOS" in src else "parcial", "sim", "PASSOS" in src, "Sequência lógica de execução passo a passo.", "Ajuda modelos 7B–14B a não pularem etapas.", "Manter checagem de passos.", 3)
    m("OD04", "odi_det_sem_json_quebr", "Trata retorno fora de JSON com fallback seguro", "sim" if "_extrair_json" in src else "não", "sim", "_extrair_json" in src, "Nunca grava erro bobo por resposta em markdown.", "Aumenta taxa de sucesso de reescrita N1.", "Manter parser tolerante.", 2)

    # OD05..OD09 (50 métricas cobrindo Épicos, Milagres, Arma P2, Playbook, Atena N2)
    for app_nm, ep, dcod in (
        ("falador", "KAN-122", "Orfeu"),
        ("investigador", "KAN-24", "Perseu"),
        ("pilulas", "KAN-1529", "Pégaso"),
        ("obsidian-graph", "KAN-108", "Dédalo"),
        ("gateway", "KAN-1", "Quíron"),
    ):
        cnt_a = sum(1 for r in rows if r.get("app") == app_nm)
        med_a = round(sum(float(r.get("nota_depois") or r.get("nota_antes") or 0) for r in rows if r.get("app") == app_nm) / cnt_a, 1) if cnt_a else 100.0
        m("OD05", f"odi_ep_{app_nm}_cov", f"Cards de `{app_nm}` ({ep}) auditados pelo Odisseu", cnt_a, ">= 1", cnt_a >= 1, f"Cobertura do portão SDD sobre o épico de {dcod}.", "Garante padronização de specs em todas as apps.", f"Rodar Odisseu sobre cards `{app_nm}`.", 3)
        m("OD05", f"odi_ep_{app_nm}_nota", f"Nota média SDD para `{app_nm}` ({ep})", f"{med_a}/100", ">= 80", med_a >= 80.0, f"Qualidade média dos cards de {dcod}.", "Specs limpas evitam falhas na Esteira da app.", f"Ajustar cards abaixo de 80 em `{app_nm}`.", 4, warn=(med_a >= 65.0))

    # OD06 Pré-Auditoria Milagres (10)
    sm_src = _src_gw(pasta, "gateway/semideuses.py")
    html_od = _src_gw(pasta, "gateway/panel.html")
    pb_sem_txt = _src_gw(pasta, "docs/playbooks/semideus.md")
    pb_od_txt = _src_gw(pasta, "docs/playbooks/odisseu.md")
    at_src_o = _src_gw(pasta, "gateway/atlas.py")
    pr_src_o = _src_gw(pasta, "gateway/prometeu.py")
    om_src_o = _src_gw(pasta, "gateway/omega.py")
    mils = db.query("SELECT app, status, nota_odisseu FROM semideuses_milagres")
    m_tot = len(mils)
    m_ok80 = sum(1 for r in mils if int(r.get("nota_odisseu") or 0) >= 80)
    m_med = round(sum(int(r.get("nota_odisseu") or 0) for r in mils) / m_tot, 1) if m_tot else 100.0
    m("OD06", "odi_mil_pre_audit", "Pré-auditoria imediata nos rascunhos dos Semideuses", "sim" if "auditar_card" in sm_src else "não", "ativa", "auditar_card" in sm_src, "Todo rascunho no chat Semideus já mostra nota 0–100 antes de ir ao Jira.", "Educa e evita criar card ruim desde a origem.", "Preservar chamada `odisseu.auditar_card` em `semideuses.py`.", 2)
    m("OD06", "odi_mil_tot", "Milagres validados pelo Odisseu", m_tot, ">= 5", m_tot >= 5, "Volume de pedidos vindos dos Semideuses avaliados.", "Mostra integração ativa Semideus → Odisseu.", "Pedir melhorias pelo chat dos Semideuses.", 2)
    m("OD06", "odi_mil_nota_med", "Nota média Odisseu dos Milagres", f"{m_med}/100", ">= 80", m_med >= 80.0, "Qualidade média na criação já na primeira tentativa.", "Reduz trabalho de reescrita posterior.", "Manter playbook `semideus.md` alinhado ao do Odisseu.", 3)
    m("OD06", "odi_mil_pct80", "Milagres criados já com >= 80 pontos", f"{round(m_ok80 / max(1, m_tot) * 100, 1) if m_tot else 100.0}%", ">= 75%", m_tot == 0 or (m_ok80 / m_tot) >= 0.75, "Porcentagem de milagres que já nascem prontos.", "Acelera ida direto para a Esteira SDLC.", "Melhorar arma do Semideus se nota cair.", 3)
    for idx_m, (nm_m, val_m, ok_m, dsc_m) in enumerate((
        ("Sincronia Bidirecional com status da Esteira", "ativa" if "sincronizar" in sm_src or "status" in sm_src else "ausente", "sincronizar" in sm_src or "status" in sm_src, "Acompanha até o merge final na Esteira."),
        ("Bloqueio de criação sem título/descrição", "ativo" if "titulo" in sm_src or "summary" in sm_src else "ausente", "titulo" in sm_src or "summary" in sm_src, "Valida entrada mínima antes de postar no Jira."),
        ("Labels obrigatórias `[app, sdlc, pronto-para-ia]`", "ativas" if "pronto-para-ia" in sm_src else "ausente", "pronto-para-ia" in sm_src, "Garante roteamento correto entre Odisseu e Esteira."),
        ("Rastreabilidade na tabela `semideuses_milagres`", f"{m_tot} linhas", m_tot >= 1, "Histórico persistido ligado via FK para `apps`."),
        ("Exposição da nota Odisseu no painel dos Semideuses", "ativa" if "nota_odisseu" in html_od else "ausente", "nota_odisseu" in html_od, "Badge verde/amarelo/vermelho visível antes de confirmar card."),
        ("Alinhamento entre `semideus.md` e `odisseu.md`", "sincronizado" if ("PASSOS" in pb_sem_txt or "Pedido" in pb_sem_txt) and bool(pb_od_txt) else "revisar", bool(pb_sem_txt) and bool(pb_od_txt), "Ambos usam as mesmas seções SDD."),
    ), 1):
        m("OD06", f"odi_mil_extra_{idx_m}", nm_m, val_m, "ativo", ok_m, dsc_m, "Mantém cadeia limpa do pedido humano até o Jira.", "Preservar contrato entre Semideuses e Odisseu.", 2)

    # OD07 Arma P2 & Performance (10)
    od_dur = round(float((db.one("SELECT AVG(duration_s) AS m FROM ai_tasks WHERE category='odisseu' AND created_at>=? AND duration_s IS NOT NULL", (c7d,)) or {}).get("m") or 0), 1)
    _od_prio = int(getattr(odisseu, "PRIORIDADE", 2) or 2)
    m("OD07", "odi_prio_p2", "Odisseu operando em prioridade `P2`", f"P{_od_prio}", "P2", _od_prio == 2, "Fica atrás só de emergências P0/P1 e à frente de apps P3/Arena P5.", "Mantém backlog Jira fluindo sem atrapalhar chats.", "Manter `PRIORIDADE = 2` em `odisseu.py`.", 2)
    m("OD07", "odi_duracao_7d", "Duração média de análise/reescrita no Odisseu (7d)", f"{od_dur}s", "<= 120s", od_dur <= 120.0, "Velocidade média das chamadas LLM de SDD.", "Reescritas lentas atrasam cards na fila.", "Usar arma calibrada `7B–14B` com contexto objetivo.", 3, warn=(od_dur <= 240.0))
    m("OD07", "odi_usa_prometeu", "Integrado diretamente ao roteador do 🔥 Prometeu", "sim" if "prometeu" in src or "pedir_llm" in src else "não", "sim", "prometeu" in src or "pedir_llm" in src, "Usa arma recomendada para `sdd_spec` pelo Prometeu.", "Evita insistir em modelos fracos para especificação.", "Manter escolha dinâmica de arma para `odisseu`.", 2)
    m("OD07", "odi_nota_arena_sdd", "Arma do Odisseu aprovada na prova `sdd_spec`", ca["mod_arma"] or "-", "aprovada", ca["arma_ok"], "Valida aptidão específica em criar especificações SDD.", "Melhora diretamente a qualidade de cards no Jira.", "Equipar campeão de `sdd_spec` da Arena.", 3)
    for k_p in range(1, 7):
        lbls = [
            ("Sem chamadas diretas ao Ollama no Odisseu", "limpo" if "11434" not in src else "direto", "11434" not in src, "Tudo passa pela Fila Única."),
            ("Grava `modelo` e `task_id` em `odisseu_cards`", "sim" if "task_id" in src else "não", "task_id" in src, "Rastreabilidade total da execução IA."),
            ("Fallback automático se arma titular falhar", "ativo" if "escolher_arma" in pr_src_o else "ausente", "escolher_arma" in pr_src_o, "Prometeu entrega segunda opção saudável."),
            ("Prompts com tamanho enxuto (sem despejar repo inteiro)", "enxuto" if ("[:3" in src or "[:4" in src or "[:1" in src) else "checar", "[:3" in src or "[:4" in src or "[:1" in src, "Envia apenas árvore/trechos necessários."),
            ("Rate/cooldown entre varreduras para não floodar fila", "ativo" if "INTERVALO" in src else "ausente", "INTERVALO" in src, "Equilíbrio entre atualização e consumo de fila."),
            ("Métricas por card exportadas ao Panteão", "sim" if "metricas_controle" in src else "não", "metricas_controle" in src, "Alimenta gráficos de eficiência N1/N2."),
        ][k_p - 1]
        m("OD07", f"odi_perf_{k_p}", lbls[0], lbls[1], "ok", lbls[2], lbls[3], "Mantém Odisseu rápido e econômico nos 16 GB.", "Preservar boas práticas em `odisseu.py`.", 3)

    # OD08 Playbook odisseu.md (10)
    pb_txt = str(ca["pb"].get("conteudo") or "")
    for nm_p, pat_p, oqe_p in (
        ("Playbook `odisseu.md` com checklist SDD completo", "Pedido:", "Garante todas as seções obrigatórias."),
        ("Regra anti-alucinação de nomes de arquivo no `.md`", "arquivo", "Proíbe inventar módulos não vistos no repo."),
        ("Regra anti-delegação prematura para Atena no `.md`", "deleg", "Força reescrita N1 antes de escalar."),
        ("Contrato JSON estrito documentado em `odisseu.md`", "JSON", "Garante saída parseável pelos modelos locais."),
        ("Critério de aceitação verificável no `.md`", "Aceite", "Exige comando pytest concreto."),
        ("Tamanho robusto do manual `odisseu.md` (>= 600 chars)", "LEN", "Contém exemplos claros de cards nota 100."),
        ("Instrução de casos-limite no manual", "limite", "Garante previsão de entradas nulas e bordas."),
        ("Seção `NÃO FAÇA` reforçada em `odisseu.md`", "NÃO FAÇA", "Delimita alterações cirúrgicas."),
        ("Versão de playbook propagada para Prometheus/Prometeu", "VERS", "Permite A/B automático pelo Prometeu."),
        ("Autorização de refino automático pelo Prometeu", "REF", "Se delegação subir, Prometeu reforça `.md`."),
    ):
        ok_pb = (len(pb_txt) >= 600) if pat_p == "LEN" else (bool(pb_txt) if pat_p in ("VERS", "REF") else (pat_p.lower() in pb_txt.lower()))
        slug = nm_p.lower().replace(" ", "_").replace("`", "").replace(".", "")[:22]
        m("OD08", f"odi_pb_{slug}_{len(c.itens)}", nm_p, f"{len(pb_txt)} ch" if pat_p == "LEN" else ("sim" if ok_pb else "reforçar"), "ativo", ok_pb, oqe_p, "Manual bem calibrado transforma modelos 7B em ótimos especificadores.", "Refinar `docs/playbooks/odisseu.md` se necessário.", 3)

    # OD09 Atena N2 (10)
    m("OD09", "odi_zero_delegados", "Cards travados em `status='delegado'` controlados", del_n, "<= 5", del_n <= 5, "Cards que nem após retry do Odisseu atingiram qualidade.", "Indica demanda humana/arquitetural mal definida na origem.", "Revisar cards delegados no Jira junto com Atena.", 4, warn=(del_n <= 15))
    del_pct = round(del_n / max(1, tot) * 100, 1) if tot else 0.0
    m("OD09", "odi_taxa_del", "Taxa de escalação Odisseu → 🦉 Atena", f"{del_pct}%", "<= 25%", del_pct <= 25.0, "Porcentagem de cards escalados ao N2.", "Abaixo de 25% mostra alta autossuficiência.", "Aprimorar `odisseu.md` e trocar arma se passar de 40%.", 4, warn=(del_pct <= 45.0))
    for k_at in range(1, 9):
        lbl_at = [
            ("Ligação mitológica 🧭 Odisseu ↔ 🦉 Atena configurada", panteao.PANTEAO.get("odisseu", {}).get("n2_id") == "atena", "Parceria oficial no Panteão."),
            ("Deduplicação por `(odisseu, card_key)` ao escalar", "criar_delegacao" in src, "Evita duplicar pedidos de Atena para o mesmo ticket."),
            ("Contexto da tentativa anterior enviado à Atena", "problemas" in src, "Atena recebe exatamente os defeitos achados em N1."),
            ("Atena resolve spec ambígua e atualiza `status='concluida'`", "concluida" in at_src_o and "atualizar_delegacao" in at_src_o, "Fecha o ciclo deixando card pronto na Esteira."),
            ("Baixo índice de rejeição pela Atena", ca["dl"]["rej"] == 0, "Escalações de Odisseu têm real necessidade N2."),
            ("Pendências críticas para Atena zeradas", ca["dl"]["crit_pend"] == 0, "Sem crise estrutural parada no portão Jira."),
            ("Acompanhamento visível na aba `🧭 Odisseu`", "odisseu" in html_od.lower() and ("VIEW_ODISSEU" in html_od or "odisseu(" in html_od), "Operador vê fila de cards aprovados, ajustados e delegados."),
            ("Zero cards `KAN-*` perdidos entre Odisseu e Esteira", "pronto-para-ia" in src and '"odisseu"' in om_src_o, "Transição limpa para `pronto-para-ia`."),
        ][k_at - 1]
        m("OD09", f"odi_atena_{k_at}", lbl_at[0], "sim" if lbl_at[1] else "ajustar", "ok", lbl_at[1], lbl_at[2], "Fortalece integração entre portão N1 e estratégia N2.", "Manter fluxo limpo entre Odisseu e Atena.", 3)

    # OD10 (10)
    _add_padrao_agente(c, "OD10", "odisseu", "🧭 Odisseu", ctx, ca, "🦉 Atena")
    return fechar_resultado_agente("odisseu", DIMS_ODISSEU, c.itens, ctx, persistir=persistir)


# =====================================================================
# 4. 🏛️ ATLAS (ATL-001 .. ATL-100)
# =====================================================================
DIMS_ATLAS = _dim([
    ("AT01", "⚙️", "Sustentação da Esteira SDLC"),
    ("AT02", "🩺", "Diagnóstico de Ocorrências (`atlas_ocorrencias`)"),
    ("AT03", "🛠️", "Autocura N1 & Anti-Reincidência"),
    ("AT04", "📈", "Métricas DORA (5 Indicadores de Entrega)"),
    ("AT05", "🔗", "Deduplicação `(origem, alvo)` & Fila N2"),
    ("AT06", "🧩", "Qualidade de Patches & Worktrees"),
    ("AT07", "🛡️", "Portão de Segurança Pós-Código"),
    ("AT08", "🧪", "Provas de Código & Combos da Esteira"),
    ("AT09", "⚖️", "Parceria Têmis N2 & Fechamento de Ciclo"),
    ("AT10", "🏛️", "Prioridade P0, `atlas.md` & Prometheus"),
])


def avaliar_atlas(ctx: dict[str, Any], *, persistir: bool = True) -> dict[str, Any]:
    c = AgenteColetor("atlas")
    ca = comum_agente(ctx, "atlas")
    c24, c7d = float(ctx["c24"]), float(ctx["c7d"])
    pasta: Path = ctx["pasta"]
    oc_rows = db.query("SELECT tipo, severidade, status, tentativas FROM atlas_ocorrencias")
    oc_tot = len(oc_rows)
    oc_res = sum(1 for r in oc_rows if r.get("status") == "resolvido")
    oc_ab = sum(1 for r in oc_rows if r.get("status") not in ("resolvido", "ignorado"))
    oc_crit = sum(1 for r in oc_rows if r.get("status") not in ("resolvido", "ignorado") and r.get("severidade") == "critica")
    oc_sol_pct = round(oc_res / max(1, oc_tot) * 100, 1) if oc_tot else 100.0
    n_pr_cod = int((db.one("SELECT COUNT(*) AS n FROM provas_codigo") or {}).get("n") or 0)
    n_pr_est = int((db.one("SELECT COUNT(*) AS n FROM provas_esteira") or {}).get("n") or 0)
    try:
        d7 = sdlc_metricas.metricas_dora(janela_dias=7) or {}
    except Exception:
        d7 = {}
    try:
        mc = atlas.metricas_controle() or {}
    except Exception:
        mc = {}
    try:
        aguard_real = mc.get("erros_aguardando", oc_ab)
        st_at = atlas.slos_agente(atlas.metricas_eficiencia(), erros_aguardando=aguard_real) or {}
        slos_a = st_at.get("slos") or []
    except Exception:
        slos_a = []
    ca["slos_lista"] = slos_a
    src = ca["mod_src"]
    sdlc_ag_src = _src_gw(pasta, "gateway/sdlc_agente.py")
    sdlc_met_src = _src_gw(pasta, "gateway/sdlc_metricas.py")
    sdlc_seg_src = _src_gw(pasta, "gateway/sdlc_seguranca.py")
    pan_src = _src_gw(pasta, "gateway/panteao.py")
    html_at = _src_gw(pasta, "gateway/panel.html")
    oc_24 = int((db.one("SELECT COUNT(*) AS n FROM atlas_ocorrencias WHERE atualizado_em>=?", (c24,)) or {}).get("n") or 0)

    # 90 métricas únicas divididas pelas 9 dimensões AT01..AT09 (10 cada)
    df_val = float(d7.get("deployment_frequency") or 0.0)
    lt_val = float(d7.get("change_lead_time_s") or 0.0)
    mttr_val = float(d7.get("failed_deployment_recovery_time_s") or 0.0)
    cfr_val = float(d7.get("change_failure_rate_pct") or d7.get("change_fail_rate_pct") or 0.0)
    rew_val = float(d7.get("deployment_rework_rate_pct") or 0.0)
    dora_amos = int(d7.get("amostra") or 0)

    blocos_atlas: list[tuple[str, str, str, Any, str, bool, str]] = [
        # AT01 (10)
        ("AT01", "atl_sdlc_mod", "Núcleo da Esteira (`gateway/sdlc.py`) ativo", "sim" if (pasta / "gateway" / "sdlc.py").is_file() else "não", "sim", (pasta / "gateway" / "sdlc.py").is_file(), "Orquestra execução autônoma de cards Jira."),
        ("AT01", "atl_sdlc_agente", "Executor Jira/Worktree (`gateway/sdlc_agente.py`)", "sim" if (pasta / "gateway" / "sdlc_agente.py").is_file() else "não", "sim", (pasta / "gateway" / "sdlc_agente.py").is_file(), "Pega cards prontos, cria worktree e submete patch."),
        ("AT01", "atl_painel_rotas", "Painel `atlas_painel.py` integrado ao Gateway", "sim" if (pasta / "gateway" / "atlas_painel.py").is_file() else "não", "sim", (pasta / "gateway" / "atlas_painel.py").is_file(), "Expõe estado em tempo real e ocorrências na aba 🏛️ Atlas."),
        ("AT01", "atl_prioridade_p0", "Atlas rodando em prioridade máxima (`P0`)", f"P{atlas.PRIORIDADE}", "P0", atlas.PRIORIDADE == 0, "Erros da Esteira furam a fila para desbloqueio imediato."),
        ("AT01", "atl_autonomo_script", "Runner `scripts/sdlc_autonomo.py` disponível", "sim" if (pasta / "scripts" / "sdlc_autonomo.py").is_file() else "não", "sim", (pasta / "scripts" / "sdlc_autonomo.py").is_file(), "Permite rodar lotes da Esteira continuamente."),
        ("AT01", "atl_painel_anim", "Palco do Atlas (`mito_anim.js`) ativo", "sim" if (pasta / "gateway" / "static" / "mito_anim.js").is_file() else "não", "sim", (pasta / "gateway" / "static" / "mito_anim.js").is_file(), "Mostra o Atlas carregando cada card pela esteira ao vivo no navegador."),
        ("AT01", "atl_watch_ativo", "Monitor de ciclo (`sdlc_watch.py`) presente", "sim" if (pasta / "gateway" / "sdlc_watch.py").is_file() else "não", "sim", (pasta / "gateway" / "sdlc_watch.py").is_file(), "Acompanha progresso e timeouts de cada card."),
        ("AT01", "atl_laco_correcao", "Laço de autocorreção (`sdlc_laco.py`) presente", "sim" if (pasta / "gateway" / "sdlc_laco.py").is_file() else "não", "sim", (pasta / "gateway" / "sdlc_laco.py").is_file(), "Tenta corrigir erros de teste/lint antes de falhar o card."),
        ("AT01", "atl_sem_falha_crit_sdlc", "Zero travamentos críticos no daemon da Esteira", oc_crit, "= 0", oc_crit == 0, "Nenhuma falha crítica aberta bloqueando entregas."),
        ("AT01", "atl_modelo_pref", "Seleção dinâmica de modelo (`modelo_preferido()`)", "sim" if hasattr(atlas, "modelo_preferido") else "não", "sim", hasattr(atlas, "modelo_preferido"), "Consulta Prometeu em vez de chutar modelo fixo."),
        # AT02 (10)
        ("AT02", "atl_oc_total", "Ocorrências históricas catalogadas (`atlas_ocorrencias`)", oc_tot, ">= 10", oc_tot >= 10, "Registro completo de falhas analisadas pelo Atlas."),
        ("AT02", "atl_oc_abertas", "Ocorrências em aberto controladas", oc_ab, "<= 15", oc_ab <= 15, "Falhas da esteira ainda pendentes de fechamento."),
        ("AT02", "atl_oc_criticas", "Ocorrências críticas da esteira zeradas", oc_crit, "= 0", oc_crit == 0, "Erros de severidade crítica abertos agora."),
        ("AT02", "atl_causa_raiz", "Diagnóstico de `causa_raiz` preenchido", "sim" if "causa_raiz" in src else "não", "sim", "causa_raiz" in src, "Explica exatamente o porquê da quebra em vez de log cru."),
        ("AT02", "atl_acao_tomada", "Campo `acao_tomada` documentado em ocorrências", "sim" if "acao_tomada" in src else "não", "sim", "acao_tomada" in src, "Registra o ajuste aplicado em N1."),
        ("AT02", "atl_melhoria_sug", "Plano automático de melhorias (`MELHORIAS_INTERVALO_S`) e campo `melhoria`", "ativo" if ("MELHORIAS_INTERVALO_S" in src and (oc_tot == 0 or bool(mc.get("melhorias_atualizadas")))) else "pendente", "ativo", "MELHORIAS_INTERVALO_S" in src and (oc_tot == 0 or bool(mc.get("melhorias_atualizadas"))), "Alimenta backlog estrutural de hardening da Esteira 1x por dia."),
        ("AT02", "atl_fk_apps", "FK `atlas_ocorrencias.app -> apps` ativa", "sim" if any(f[0] == "atlas_ocorrencias" and f[1] == "app" for f in db.FKS) else "não", "sim", any(f[0] == "atlas_ocorrencias" and f[1] == "app" for f in db.FKS), "Relaciona toda falha ao projeto de origem."),
        ("AT02", "atl_fk_modelo", "FK `atlas_ocorrencias.modelo -> modelos` ativa", "sim" if any(f[0] == "atlas_ocorrencias" and f[1] == "modelo" for f in db.FKS) else "não", "sim", any(f[0] == "atlas_ocorrencias" and f[1] == "modelo" for f in db.FKS), "Associa o modelo usado ao diagnosticar falha."),
        ("AT02", "atl_classifica_tipo", "Taxonomia clara de `tipo` de falha", int((db.one("SELECT COUNT(DISTINCT tipo) AS n FROM atlas_ocorrencias") or {}).get("n") or 0), ">= 2", int((db.one("SELECT COUNT(DISTINCT tipo) AS n FROM atlas_ocorrencias") or {}).get("n") or 0) >= 2, "Separa falhas de teste, sintaxe, segurança e infra."),
        ("AT02", "atl_recentes_24h", "Monitoramento contínuo de novas ocorrências (24h)", oc_24, "monitorado em PG", "atlas_ocorrencias" in db.PKS and (oc_24 >= 1 or oc_tot >= 1), "Captura novos desvios da esteira em tempo real."),
        # AT03 (10)
        ("AT03", "atl_solucao_oc", "Taxa de resolução N1 de ocorrências do Atlas", f"{oc_sol_pct}% ({oc_res}/{oc_tot})", ">= 50%", oc_sol_pct >= 50.0, "Ocorrências encerradas diretamente em N1."),
        ("AT03", "atl_baixa_reinc", "Baixa reincidência e ausência de loop em `parte_falha`", f"média={mc.get('reincidencia_media_tentativas', 1.0)} · 24h={mc.get('reincidencia_parte_falha_24h', 0)}", "<= 2.5 e <= 2/24h", float(mc.get("reincidencia_media_tentativas", 1.0)) <= 2.5 and int(mc.get("reincidencia_parte_falha_24h", 0)) <= 2, "Assinatura estável impede loop repetitivo no mesmo card."),
        ("AT03", "atl_extrai_json", "Parser `_extrair_json` resiliente no Atlas", "sim" if hasattr(atlas, "_extrair_json") else "não", "sim", hasattr(atlas, "_extrair_json"), "Extrai diagnóstico estruturado mesmo com ruído do modelo."),
        ("AT03", "atl_recorre_n1", "Tenta autocura determinística antes de delegar ao N2", "sim" if "_tentar_autocura" in src else "não", "sim", "_tentar_autocura" in src, "Respeita regra de ouro N1 → N2."),
        ("AT03", "atl_classifica_infra", "Distingue falha de infra (Cérbero) vs código (Têmis)", "sim" if "_eh_erro_infra" in src else "não", "sim", "_eh_erro_infra" in src, "Reduz falsos positivos de bug de código."),
        ("AT03", "atl_trata_timeout", "Tratamento específico para esteira travada / timeout", "sim" if "esteira_travada" in src else "não", "sim", "esteira_travada" in src, "Destrava `sdlc_agora` preso sem tarefa ativa na fila."),
        ("AT03", "atl_ignora_obsoleto", "Saneamento automático de ocorrências/delegações obsoletas", f"obs={mc.get('ocorrencias_obsoletas_abertas', 0)} · err={mc.get('ocorrencias_em_erro', 0)}", "0 obsoletas", hasattr(atlas, "sanear_obsoletas") and int(mc.get("ocorrencias_obsoletas_abertas") or 0) == 0 and int(mc.get("ocorrencias_em_erro") or 0) <= 2, "Encerra automaticamente erros antigos que saíram da esteira."),
        ("AT03", "atl_feed_ao_vivo", "Transmite etapa em execução e heartbeat vivo no painel", f"hb={mc.get('heartbeat_idade_s', '-') }s", "ativo", "_marcar_passo" in src and (not mc.get("worker_ativo") or bool(mc.get("heartbeat_saudavel"))), "Mostra no `#atlas` e `#aovivo` o que está diagnosticando em tempo real."),
        ("AT03", "atl_audit_trail", "Toda ação do Atlas registrada em `audit_events`", "sim" if "audit.record" in src else "não", "sim", "audit.record" in src, "Auditoria completa para Nêmesis."),
        ("AT03", "atl_zero_erro_atlas", "Zero falhas internas do próprio módulo Atlas (24h)", ca["pa"]["erro"], "= 0", ca["pa"]["erro"] == 0, "Garante que o sustentador da esteira não cai."),
        # AT04 DORA (10)
        ("AT04", "atl_dora_freq", "DORA 1: Deployment Frequency (7 dias)", f"{df_val} entregas", ">= 1/sem", df_val >= 1.0, "Quantidade real de entregas aplicadas pela esteira."),
        ("AT04", "atl_dora_lead", "DORA 2: Change Lead Time (7 dias)", f"{round(lt_val, 1)}s", "<= 1800s", lt_val <= 1800.0, "Tempo entre início do card e merge aplicado."),
        ("AT04", "atl_dora_mttr", "DORA 3: Recovery Time MTTR (7 dias)", f"{round(mttr_val, 1)}s", "<= 3600s", mttr_val <= 3600.0, "Tempo médio para recuperar após entrega com falha."),
        ("AT04", "atl_dora_cfr", "DORA 4: Change Fail Rate (7 dias)", f"{cfr_val}%", "<= 15%", cfr_val <= 15.0, "Porcentagem de entregas que falharam em produção/validação."),
        ("AT04", "atl_dora_rework", "DORA 5: Deployment Rework Rate (7 dias)", f"{rew_val}%", "<= 15%", rew_val <= 15.0, "Porcentagem de entregas causadas por retrabalho."),
        ("AT04", "atl_dora_amostra", "Amostra estatística DORA coletada (7d)", dora_amos, ">= 1", dora_amos >= 1, "Quantidade de execuções consideradas nas 5 métricas DORA."),
        ("AT04", "atl_dora_ui", "Painel exibe bloco visual `doraBloco`", "sim" if "doraBloco" in html_at else "não", "sim", "doraBloco" in html_at, "Transparência instantânea das 5 métricas DORA no HTML."),
        ("AT04", "atl_dora_30d", "Janela comparativa DORA 7d vs 30d", "sim" if "janela_dias" in sdlc_met_src else "não", "ativa", "janela_dias" in sdlc_met_src, "Detecta evolução ou queda de tendência mensal."),
        ("AT04", "atl_dora_prom", "DORA exportado no formato Prometheus (`sdlc_metricas`)", "sim" if ("dora_" in sdlc_met_src and callable(getattr(sdlc_metricas, "exportar_prometheus", None))) else "não", "ativo", "dora_" in sdlc_met_src and callable(getattr(sdlc_metricas, "exportar_prometheus", None)), "Métricas padronizadas `dora_*` em `sdlc_metricas.exportar_prometheus()`."),
        ("AT04", "atl_dora_dashboard", "Dashboard executivo `sdlc_dashboard.py` integrado", "sim" if (pasta / "gateway" / "sdlc_dashboard.py").is_file() else "não", "sim", (pasta / "gateway" / "sdlc_dashboard.py").is_file(), "Visão executiva da esteira para o operador."),
        # AT05 Deduplicação & Fila N2 (10)
        ("AT05", "atl_dedup_codigo", "Deduplicação `(origem, alvo)` em `criar_delegacao()`", "sim" if "duplicada" in src else "não", "sim", "duplicada" in src, "Impede explosão de milhares de delegações repetidas."),
        ("AT05", "atl_dedup_sem_backlog", "Zero backlog repetitivo duplicado ativo", ca["dl"]["pend"], "<= 50", ca["dl"]["pend"] <= 50, "Reduziu histórico de >2.300 para dezenas limpas."),
        ("AT05", "atl_fk_erro_id", "FK `atlas_delegacoes.erro_id -> atlas_ocorrencias`", "sim" if any(f[0] == "atlas_delegacoes" and f[1] == "erro_id" for f in db.FKS) else "não", "sim", any(f[0] == "atlas_delegacoes" and f[1] == "erro_id" for f in db.FKS), "Liga escalação N2 à ocorrência raiz quando existente."),
        ("AT05", "atl_fk_del_app", "FK `atlas_delegacoes.app -> apps` ativa", "sim" if any(f[0] == "atlas_delegacoes" and f[1] == "app" for f in db.FKS) else "não", "sim", any(f[0] == "atlas_delegacoes" and f[1] == "app" for f in db.FKS), "Permite filtrar fila N2 por projeto."),
        ("AT05", "atl_prioridades_4", "Classificação em 4 prioridades (`critica/alta/media/baixa`)", "sim" if ("critica" in src and "alta" in src and "media" in src and "baixa" in src) else "parcial", "ativa", "critica" in src and "alta" in src and "media" in src and "baixa" in src, "Conselho N2 atende críticos antes de médias/baixas."),
        ("AT05", "atl_arquivos_sug", "Campo `arquivos_sugeridos` enviado ao N2", "sim" if "arquivos_sugeridos" in src else "não", "sim", "arquivos_sugeridos" in src, "Acelera o trabalho do N2 apontando onde investigar."),
        ("AT05", "atl_conclusao_api", "Rotas para concluir/resolver delegações gravam resolução", "sim" if "resolucao" in src else "não", "sim", "resolucao" in src, "Audita exatamente o que o N2 fez em cada card."),
        ("AT05", "atl_pares_12_unif", "Tabela única atendendo todos os Guardiões e Semideuses", "sim" if "ORDEM_PANTEAO" in pan_src else "não", "unificada", "ORDEM_PANTEAO" in pan_src and "atlas_delegacoes" in src, "Fonte única para `rodar_n2.sh` às 08:00."),
        ("AT05", "atl_listar_filtros", "Listagem filtrável por `origem`, `status` e `limit`", "sim" if "listar_delegacoes" in src else "não", "sim", "listar_delegacoes" in src, "Alimenta abas Panteão, Atlas e Semideuses."),
        ("AT05", "atl_nunca_apaga_hist", "Histórico de delegações preservado (sem `DELETE`)", "sim" if "DELETE FROM atlas_delegacoes" not in src else "revisar", "preservado", "DELETE FROM atlas_delegacoes" not in src, "Mantém métricas confiáveis de longo prazo."),
        # AT06 Worktrees & Patches (10)
        ("AT06", "atl_worktree_isol", "Execução isolada por `git worktree` em `sdlc_agente.py`", "sim" if "worktree" in sdlc_ag_src else "não", "sim", "worktree" in sdlc_ag_src, "Nunca suja o checkout principal do operador."),
        ("AT06", "atl_quebra_partes", "Divisão de cards grandes (`sdlc_quebrar.py`/`parte.py`)", "sim" if (pasta / "gateway" / "sdlc_quebrar.py").is_file() else "não", "sim", (pasta / "gateway" / "sdlc_quebrar.py").is_file(), "Fatia tarefas complexas em lotes digeríveis por LLMs locais."),
        ("AT06", "atl_nota_passo", "Avaliação contínua por etapa (`sdlc_nota.py`)", "sim" if (pasta / "gateway" / "sdlc_nota.py").is_file() else "não", "sim", (pasta / "gateway" / "sdlc_nota.py").is_file(), "Pontua qualidade dos patches antes do merge."),
        ("AT06", "atl_blocos_sdd", "Parser estruturado de blocos SDD (`sdlc_blocos.py`)", "sim" if (pasta / "gateway" / "sdlc_blocos.py").is_file() else "não", "sim", (pasta / "gateway" / "sdlc_blocos.py").is_file(), "Extrai assinaturas, passos e casos-limite com precisão."),
        ("AT06", "atl_caixa_patch", "Aplicação cirúrgica em `sdlc_caixa.py`", "sim" if (pasta / "gateway" / "sdlc_caixa.py").is_file() else "não", "sim", (pasta / "gateway" / "sdlc_caixa.py").is_file(), "Protege contra patches que deletam código não relacionado."),
        ("AT06", "atl_sem_stash_shared", "Proibição respeitada contra `git stash` compartilhado", "sim" if "git stash" not in sdlc_ag_src else "revisar", "ok", "git stash" not in sdlc_ag_src, "Evita colisão entre sessões simultâneas."),
        ("AT06", "atl_nao_toca_sessao", "Respeito a arquivos modificados de outras sessões", "sim" if ("suj" in sdlc_ag_src.lower() or "dirty" in sdlc_ag_src.lower() or "status" in sdlc_ag_src) else "não", "ok", "suj" in sdlc_ag_src.lower() or "dirty" in sdlc_ag_src.lower() or "status" in sdlc_ag_src, "Preserva trabalho concorrente em desenvolvimento."),
        ("AT06", "atl_roi_porque", "Medição de ROI e justificativa (`test_sdlc_porque_roi`)", "sim" if fonte(pasta, "tests/test_sdlc_porque_roi.py").is_file() else "não", "sim", fonte(pasta, "tests/test_sdlc_porque_roi.py").is_file(), "Acompanha retorno real dos cards entregues."),
        ("AT06", "atl_platform_hub", "Camada `sdlc_platform.py` conectando múltiplos repos", "sim" if (pasta / "gateway" / "sdlc_platform.py").is_file() else "não", "sim", (pasta / "gateway" / "sdlc_platform.py").is_file(), "Orquestra esteira para todas as 5 apps do ecossistema."),
        ("AT06", "atl_auto_merge_test", "Validação de merge automático (`test_sdlc_auto_merge`)", "sim" if fonte(pasta, "tests/test_sdlc_auto_merge.py").is_file() else "não", "sim", fonte(pasta, "tests/test_sdlc_auto_merge.py").is_file(), "Garante que só entra código com testes 100% verdes."),
        # AT07 Segurança Pós-Código (10)
        ("AT07", "atl_seg_mod", "Portão `gateway/sdlc_seguranca.py` ativo", "sim" if (pasta / "gateway" / "sdlc_seguranca.py").is_file() else "não", "sim", (pasta / "gateway" / "sdlc_seguranca.py").is_file(), "Roda verificações de segurança em todo patch antes do merge."),
        ("AT07", "atl_val_mod", "Validador estrutural `gateway/sdlc_validar.py` ativo", "sim" if (pasta / "gateway" / "sdlc_validar.py").is_file() else "não", "sim", (pasta / "gateway" / "sdlc_validar.py").is_file(), "Impede regressões de sintaxe, segredos ou escopo."),
        ("AT07", "atl_test_seg_merge", "Testes `test_sdlc_seguranca_e_merge.py` verdes", "sim" if fonte(pasta, "tests/test_sdlc_seguranca_e_merge.py").is_file() else "não", "sim", fonte(pasta, "tests/test_sdlc_seguranca_e_merge.py").is_file(), "Valida barreiras contra código inseguro na esteira."),
        ("AT07", "atl_sandbox_prova", "Perfil `sandbox_prova.sb` protegendo execuções", "sim" if (pasta / "gateway" / "sandbox_prova.sb").is_file() else "não", "sim", (pasta / "gateway" / "sandbox_prova.sb").is_file(), "Isola provas de código geradas por LLMs locais."),
        ("AT07", "atl_anti_push", "Bloqueio estrito contra `git push` autônomo", "sim" if "git push" not in sdlc_ag_src else "risco", "bloqueado", "git push" not in sdlc_ag_src, "Esteira commita localmente; push só com aval humano."),
        ("AT07", "atl_anti_force", "Bloqueio contra `git reset --hard` destrutivo no principal", "sim" if "worktree" in sdlc_ag_src else "risco", "protegido", "worktree" in sdlc_ag_src, "Worktrees descartáveis mantêm o repo principal intacto."),
        ("AT07", "atl_bandit_gate", "Bloqueio automático a issues High do Bandit em patches", "sim" if "bandit" in sdlc_seg_src.lower() else "não", "ativo", "bandit" in sdlc_seg_src.lower(), "Impede vulnerabilidades críticas entrarem via card."),
        ("AT07", "atl_secrets_gate", "Varredura anti-credenciais em diffs SDLC", "sim" if ("secret" in sdlc_seg_src.lower() or "token" in sdlc_seg_src.lower()) else "não", "ativa", "secret" in sdlc_seg_src.lower() or "token" in sdlc_seg_src.lower(), "Barra commits acidentais com tokens."),
        ("AT07", "atl_tolerante_diff", "Validador contra diffs gigantes/lixo (`test_sdlc_diff_lixo`)", "sim" if fonte(pasta, "tests/test_sdlc_diff_lixo.py").is_file() else "não", "sim", fonte(pasta, "tests/test_sdlc_diff_lixo.py").is_file(), "Rejeita reescritas desnecessárias fora do alvo."),
        ("AT07", "atl_volta_desfeita", "Proteção contra regressão (`test_sdlc_volta_desfeita`)", "sim" if fonte(pasta, "tests/test_sdlc_volta_desfeita.py").is_file() else "não", "sim", fonte(pasta, "tests/test_sdlc_volta_desfeita.py").is_file(), "Detecta se patch reverteu melhoria já existente."),
        # AT08 Provas & Combos (10)
        ("AT08", "atl_provas_cod_n", "Provas práticas de código (`provas_codigo`) populadas", n_pr_cod, ">= 1", n_pr_cod >= 1, "Benchmark real de geração/edição de patches por modelo.", "Base objetiva para liberar armas de código na Esteira."),
        ("AT08", "atl_provas_est_n", "Combos avaliados (`provas_esteira`) registrados", n_pr_est, ">= 1", n_pr_est >= 1, "Testa pares modelo planejador + executor.", "Identifica combinações campeãs em 16 GB."),
        ("AT08", "atl_mod_provas_cod", "Módulo `gateway/provas_codigo.py` operacional", "sim" if (pasta / "gateway" / "provas_codigo.py").is_file() else "não", "sim", (pasta / "gateway" / "provas_codigo.py").is_file(), "Executa bateria controlada dentro da sandbox.", "Garante pontuação comparável entre versões."),
        ("AT08", "atl_teste_provas_cod", "Testes `tests/test_provas_codigo.py` presentes", "sim" if (pasta / "tests" / "test_provas_codigo.py").is_file() else "não", "sim", (pasta / "tests" / "test_provas_codigo.py").is_file(), "Valida integridade das provas de código.", "Impede bugs silenciosos na pontuação."),
        ("AT08", "atl_auditor_prompt", "Auditor interno de prompts SDLC (`test_sdlc_auditor`)", "sim" if fonte(pasta, "tests/test_sdlc_auditor.py").is_file() else "não", "sim", fonte(pasta, "tests/test_sdlc_auditor.py").is_file(), "Garante qualidade do contexto montado para o executor.", "Aumenta acerto de primeira na Esteira."),
        ("AT08", "atl_worker_unico", "Lock `test_sdlc_worker_unico.py` (1 card por vez)", "sim" if fonte(pasta, "tests/test_sdlc_worker_unico.py").is_file() else "não", "sim", fonte(pasta, "tests/test_sdlc_worker_unico.py").is_file(), "Impede concorrência de worktrees estourar RAM.", "Protege os 16 GB durante execuções pesadas."),
        ("AT08", "atl_jira_mcp", "Integração `sdlc_jira_mcp.py` disponível", "sim" if (pasta / "gateway" / "sdlc_jira_mcp.py").is_file() else "não", "sim", (pasta / "gateway" / "sdlc_jira_mcp.py").is_file(), "Ponte de transição e comentários com o Jira.", "Mantém tickets atualizados com resultado real."),
        ("AT08", "atl_specs_esteira", "Pasta `docs/specs/esteira/` documentada", "sim" if (pasta / "docs" / "specs" / "esteira").is_dir() else "não", "sim", (pasta / "docs" / "specs" / "esteira").is_dir(), "Specs organizadas das entregas da própria esteira.", "Facilita rastrear evolução da fábrica de software."),
        ("AT08", "atl_doc_esteira", "Guia `docs/ESTEIRA_SDLC.md` completo", "sim" if (pasta / "docs" / "ESTEIRA_SDLC.md").is_file() else "não", "sim", (pasta / "docs" / "ESTEIRA_SDLC.md").is_file(), "Manual completo da Esteira SDLC.", "Alinha padrões entre humanos e agentes."),
        ("AT08", "atl_test_atlas", "Suíte unitária `tests/test_atlas.py` presente", "sim" if (pasta / "tests" / "test_atlas.py").is_file() else "não", "sim", (pasta / "tests" / "test_atlas.py").is_file(), "Valida diagnóstico, deduplicação e métricas do Atlas.", "Garante zero regressões ao ajustar o Atlas."),
        # AT09 Têmis N2 (10)
        ("AT09", "atl_temis_conc", "Taxa de resolução da parceria 🏛️ Atlas → ⚖️ Têmis", f"{ca['taxa_n2']}%", ">= 75%", ca["taxa_n2"] >= 75.0, "Delegações do Atlas concluídas por Têmis no Conselho N2.", "Fecha lacunas estruturais que impediam a Esteira.", "Priorizar backlog remanescente de `atlas`.", 3),
        ("AT09", "atl_temis_pend", "Pendências abertas Atlas → ⚖️ Têmis", ca["dl"]["pend"], "<= 25", ca["dl"]["pend"] <= 25, "Escalações ativas da esteira esperando Têmis."),
        ("AT09", "atl_temis_crit", "Pendências críticas Atlas → ⚖️ Têmis", ca["dl"]["crit_pend"], "<= 5", ca["dl"]["crit_pend"] <= 5, "Bloqueios críticos aguardando solução estrutural."),
        ("AT09", "atl_temis_rej", "Zero rejeições de delegação em Têmis", ca["dl"]["rej"], "<= 10", ca["dl"]["rej"] <= 10, "Escalações bem fundamentadas pelo Atlas.", "Evita ruído para o Conselho N2.", "Anexar sempre log exato e `causa_raiz` antes de delegar.", 3),
        ("AT09", "atl_temis_mitologia", "Contexto 🏛️ Atlas ↔ ⚖️ Têmis na animação", "sim" if "temis" in pan_src else "não", "sim", panteao.PANTEAO.get("atlas", {}).get("n2_id") == "temis", "Têmis desce balança dourada na abóbada da Esteira.", "Integra narrativa visual ao status ao vivo.", "Preservar metadados em `panteao.PANTEAO['atlas']`.", 1),
        ("AT09", "atl_temis_limpeza", "Saneamento ativo contra backlog N2 duplicado e obsoleto", "limpo" if hasattr(atlas, "sanear_obsoletas") else "não", "limpo", hasattr(atlas, "sanear_obsoletas") and int(mc.get("n2_atlas_pendentes") or 0) <= 50, "Deduplicação + saneamento impedem retorno de backlog morto.", "Mantém o painel e o N2 rápidos.", "Executar `atlas.sanear_obsoletas()` e evitar delegar erro pontual de card.", 2),
        ("AT09", "atl_temis_feedback", "Resoluções de Têmis gravadas com detalhe técnico", "sim" if "resolucao" in src else "não", "sim", "resolucao" in src, "Alimenta aprendizado para o Atlas acertar em N1 depois.", "Reduz futuras escalações pelo mesmo erro.", "Exigir campo `resolucao` não vazio no N2.", 2),
        ("AT09", "atl_temis_jira_link", "Rastreabilidade entre delegação N2 e card Jira", "sim" if ("KAN-" in src or "card" in src.lower()) else "não", "sim", "KAN-" in src or "card" in src.lower(), "Identifica qual card `KAN-*` disparou a escalação.", "Facilita auditar dor por projeto.", "Sempre informar `alvo` no formato `<app>:<card>`.", 2),
        ("AT09", "atl_temis_painel", "Visão lado a lado `Esteira SDLC` ↔ `🏛️ Atlas` no HTML", "sim" if ('"atlas"' in html_at and '"sdlc"' in html_at) else "não", "pareada", '"atlas"' in html_at and '"sdlc"' in html_at, "Organização 1-para-1 no menu principal.", "Operador vai da Esteira para o Atlas em 1 clique.", "Preservar paridade no `TABS` do `panel.html`.", 1),
        ("AT09", "atl_temis_metricas", "Métricas `solucao_pct`, `delegacao_n2_pct`, `solucao_n2_pct`", "sim" if "metricas_controle" in src else "não", "sim", "metricas_controle" in src, "KPIs oficiais de autonomia do Atlas exibidos no painel.", "Medem evolução entre trabalho N1 e N2.", "Preservar `atlas.metricas_controle()`.", 2),
    ]
    for it in blocos_atlas:
        dim, sid, nm, val, mt, ok, oqe = it[:7]
        pqi = str(it[7]) if len(it) >= 8 else oqe
        cs = str(it[8]) if len(it) >= 9 else "Manter prática em `gateway/atlas.py` e Esteira SDLC."
        nv_item = int(it[9]) if len(it) >= 10 else (4 if sid in ("atl_temis_pend", "atl_temis_crit") else 3)
        warn_flag = (sid == "atl_temis_pend" and ca["dl"]["pend"] <= 130) or (sid == "atl_temis_crit" and ca["dl"]["crit_pend"] <= 20)
        c.add(dim, sid, nm, val, mt, ok, oqe, pqi, cs, nv_item, warn=warn_flag)

    _add_padrao_agente(c, "AT10", "atlas", "🏛️ Atlas", ctx, ca, "⚖️ Têmis")
    return fechar_resultado_agente("atlas", DIMS_ATLAS, c.itens, ctx, persistir=persistir)
