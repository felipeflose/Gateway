"""100 métricas exclusivas de 🔭 Perseu (`investigador` — prefixo INV, dimensões I01..I10)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .. import talos_apps
from .base import Coletor, PgAppReader, fechar_resultado, porta_aberta

DIMENSOES_INVESTIGADOR: tuple[dict[str, str], ...] = (
    {"id": "I01", "icone": "📥", "nome": "Ingestão de Jobs, Fontes & Deduplicação"},
    {"id": "I02", "icone": "⬇️", "nome": "Download, Parsing & Extração de Conteúdo"},
    {"id": "I03", "icone": "👁️", "nome": "Transcrição Whisper & Visão de Frames"},
    {"id": "I04", "icone": "🔬", "nome": "Verificação de Repositórios & Reprodução"},
    {"id": "I05", "icone": "🧪", "nome": "Sandbox Isolada & Experimentos Reais"},
    {"id": "I06", "icone": "📚", "nome": "Biblioteca de Conhecimento & Validação"},
    {"id": "I07", "icone": "⚡", "nome": "Auto-Melhoria & Integração Jira KAN-24"},
    {"id": "I08", "icone": "🐺", "nome": "Fila Única de IA, Latência & Auditoria"},
    {"id": "I09", "icone": "🛡️", "nome": "Banco `investigador_db`, Drive & DevSecOps"},
    {"id": "I10", "icone": "🔭", "nome": "Worker `:8020`, Painel `:8052` & Perseu"},
)


def _tem(pasta: Path | None, *caminhos: str) -> bool:
    if not pasta:
        return False
    return any((pasta / c).exists() for c in caminhos)


def avaliar(ctx: dict[str, Any], *, persistir: bool = True) -> dict[str, Any]:
    """Calcula as 100 métricas 100% exclusivas do Investigador (`investigador_db` + `~/Investigador`)."""
    pasta: Path | None = ctx["pasta"]
    repo = ctx["repo"]
    saude_s = ctx["saude_s"]
    slos_s = ctx["slos_s"]
    b_info = ctx["banco_info"] or {}
    bkp_app = ctx["bkp_app"]
    bkp_glob = ctx["bkp_global"]
    jobs_map = ctx["jobs_map"]
    c = Coletor("INV")

    with PgAppReader("investigador_db") as pg:
        jobs_tot = pg.count("jobs")
        jobs_ok = pg.count("jobs", "LOWER(COALESCE(status,'')) IN ('done','completed','ok','concluido','finished','analisado','responded')")
        jobs_err = pg.count("jobs", "LOWER(COALESCE(status,'')) IN ('error','erro','failed','falhou')")
        jobs_presas = pg.count("jobs", "LOWER(COALESCE(status,'')) IN ('running','pending','queued','processando') AND created_at < (EXTRACT(EPOCH FROM NOW()) - 3600)")
        fontes_un = int(pg.scalar("SELECT COUNT(DISTINCT source) FROM jobs", default=0) or 0) if pg.table_exists("jobs") else 0
        jobs_inst = pg.count("jobs", "COALESCE(instrucao,'') != '' OR parent IS NOT NULL")
        jobs_jira = pg.count("jobs", "COALESCE(jira_keys,'') != ''")
        n_seen = pg.count("seen")
        n_resp = pg.count("respostas")
        n_pend = pg.count("envios_pendentes")

        ev_tot = pg.count("events")
        ev_err = pg.count("events", "LOWER(COALESCE(etapa,'')) LIKE '%err%' OR LOWER(COALESCE(detalhe,'')) LIKE '%traceback%'")

        ana_tot = pg.count("analises")
        ana_meta = pg.count("analises", "meta IS NOT NULL AND meta::text != '{}' AND meta::text != ''")
        ana_trans = pg.count("analises", "COALESCE(transcricao->>'text', '') != ''")
        ana_frames = pg.count("analises", "frames IS NOT NULL AND frames::text NOT IN ('[]','{}','','null')")
        ana_texto = pg.count("analises", "analise IS NOT NULL AND analise::text NOT IN ('{}','null','')")
        trans_med = round(float(pg.scalar("SELECT AVG(LENGTH(COALESCE(transcricao->>'text', ''))) FROM analises WHERE COALESCE(transcricao->>'text', '') != ''", default=0) or 0), 0) if pg.table_exists("analises") else 0

        ver_tab_ok = pg.table_exists("verificacoes")
        ver_tot = pg.count("verificacoes")
        ver_ok = pg.count("verificacoes", "COALESCE(veredito,'') != ''")
        ver_repo = pg.count("verificacoes", "COALESCE(repo_url,'') != '' AND COALESCE(resumo,'') != ''")

        exp_tot = pg.count("experimentos")
        exp_ok = pg.count("experimentos", "LOWER(COALESCE(veredito,'')) NOT IN ('', 'erro', 'error', 'falha', 'failed')")
        exp_sec_med = round(float(pg.scalar("SELECT AVG(segundos) FROM experimentos WHERE segundos IS NOT NULL", default=0) or 0), 1) if pg.table_exists("experimentos") else 0.0
        exp_tent_med = round(float(pg.scalar("SELECT AVG(tentativas) FROM experimentos WHERE tentativas IS NOT NULL", default=0) or 0), 1) if pg.table_exists("experimentos") else 0.0

        bib_tot = pg.count("biblioteca")
        bib_res = pg.count("biblioteca", "COALESCE(resenha,'') != '' AND evidencia IS NOT NULL AND evidencia::text NOT IN ('{}','null','')")
        bib_test = pg.count("biblioteca", "testado_no_nosso IS TRUE OR COALESCE(nosso_status,'') != ''")
        bib_sentido = pg.count("biblioteca", "faz_sentido IS NOT NULL")
        bib_aplic = pg.count("biblioteca", "LOWER(COALESCE(aplicado,'')) IN ('aplicada','true','sim','1')")
        bib_passos = pg.count("biblioteca", "passos IS NOT NULL AND COALESCE(como_medir,'') != ''")
        bib_mod = pg.count("biblioteca", "modelos IS NOT NULL OR COALESCE(prompt,'') != ''")
        bib_jobs = pg.count("biblioteca", "COALESCE(job_id,'') != ''")
        auto_tot = pg.count("auto_melhorias")

    # ---------------- I01: Ingestão de Jobs, Fontes & Deduplicação (10) ----------------
    jobs_ok_pct = round(jobs_ok / max(1, jobs_tot) * 100, 1) if jobs_tot else 0.0
    jobs_err_pct = round(jobs_err / max(1, jobs_tot) * 100, 1) if jobs_tot else 0.0
    c.add("I01", "inv_i01_jobs_tot", "Volume de investigações (`jobs`)", jobs_tot, ">= 50", jobs_tot >= 50,
          "Total de links, vídeos e repositórios submetidos em `investigador_db.jobs`.", "Mostra uso real contínuo do Investigador como radar técnico.", "Enviar URLs ou vídeos via WhatsApp/Painel `:8052`.", 2, warn=(jobs_tot >= 1))
    c.add("I01", "inv_i01_jobs_sem_erro", "Taxa de jobs sem falha terminal", f"{round(100.0 - jobs_err_pct, 1)}% ({jobs_err} erros/{jobs_tot})", ">= 85%", jobs_tot > 0 and jobs_err_pct <= 15.0,
          "Porcentagem de `jobs` que não terminaram em `error`/`failed`.", "Quedas aqui indicam bugs no downloader, parser ou chamada LLM.", "Consultar causa raiz em `events` e corrigir cards da Esteira.", 4, warn=(jobs_err_pct <= 30.0))
    c.add("I01", "inv_i01_jobs_presas", "Zero jobs travados (>1h)", jobs_presas, "= 0", jobs_presas == 0,
          "Jobs presos há mais de 1 hora em estado intermediário.", "Jobs travados bloqueiam envios de resposta e métricas do painel.", "Marcar timeout/retry em `app/main.py` para jobs antigos.", 3)
    c.add("I01", "inv_i01_fontes", "Diversidade de fontes ingeridas", f"{fontes_un} fonte(s)", ">= 2", fontes_un >= 2,
          "Origens distintas na coluna `source` (WhatsApp, Painel, YouTube, etc.).", "Prova operação multicanal de entrada no Investigador.", "Integrar painéis e webhooks ao mesmo pipeline de `jobs`.", 3, warn=(fontes_un >= 1))
    c.add("I01", "inv_i01_seen_dedup", "Deduplicação de eventos (`seen`)", n_seen, ">= 10", n_seen >= 10,
          "Registros na tabela `seen` prevenindo reprocessamento do mesmo webhook.", "Evita analisar o mesmo vídeo/mensagem em duplicidade.", "Garantir gravação em `seen` na entrada do webhook.", 2, warn=(n_seen >= 1))
    resp_pct = round(n_resp / max(1, jobs_tot) * 100, 1) if jobs_tot else 0.0
    c.add("I01", "inv_i01_respostas", "Respostas entregues ao solicitante", f"{n_resp} ({resp_pct}%)", ">= 50%", n_resp > 0 and resp_pct >= 50.0,
          "Registros na tabela `respostas` vinculados aos `jobs`.", "Confirma fechamento do ciclo enviando o resumo de volta.", "Verificar envio pelo Gateway WhatsApp após análise concluída.", 3, warn=(n_resp >= 1))
    c.add("I01", "inv_i01_envios_pend", "Fila `envios_pendentes` zerada", n_pend, "= 0", n_pend == 0,
          "Mensagens aguardando reenvio em `envios_pendentes`.", "Pendências acumuladas indicam falha de comunicação com o Gateway.", "Drenar fila `envios_pendentes` no startup/ciclo do worker.", 3, warn=(n_pend <= 3))
    c.add("I01", "inv_i01_instrucao_ctx", "Jobs com instrução ou thread (`parent`)", jobs_inst, ">= 5", jobs_inst >= 5,
          "Investigações enriquecidas com pergunta específica do usuário.", "Melhora precisão da análise e das respostas direcionadas.", "Preservar mensagem citada (`parent`) na criação do job.", 3, warn=(jobs_inst >= 1))
    c.add("I01", "inv_i01_cobertura_ok", "Jobs finalizados com status concluído", f"{jobs_ok_pct}% ({jobs_ok}/{jobs_tot})", ">= 70%", jobs_ok_pct >= 70.0,
          "Porcentagem de `jobs` explicitamente finalizados como concluídos.", "Mede entrega completa sem abandono silencioso.", "Padronizar transição final de status em `app/main.py`.", 3, warn=(jobs_ok_pct >= 40.0))
    mod_ent = _tem(pasta, "app/main.py") and _tem(pasta, "app/intencao.py")
    c.add("I01", "inv_i01_mod_intencao", "Roteador de intenção (`app/intencao.py`)", "sim" if mod_ent else "não", "sim", mod_ent,
          "Separa pedidos de análise, clone, reprodução e melhoria na entrada.", "Evita tratar todo link igual e reduz custos de processamento.", "Manter classificador de intenção em `app/intencao.py`.", 2)

    # ---------------- I02: Download, Parsing & Extração de Conteúdo (10) ----------------
    c.add("I02", "inv_i02_downloader", "Módulo downloader de mídia (`app/downloader.py`)", "sim" if _tem(pasta, "app/downloader.py") else "não", "sim", _tem(pasta, "app/downloader.py"),
          "Baixa vídeos, páginas e áudios de links externos com segurança.", "Base da coleta do Investigador.", "Manter tratamento de erros de rede em `app/downloader.py`.", 1)
    c.add("I02", "inv_i02_parser", "Módulo parser estrutural (`app/parser.py`)", "sim" if _tem(pasta, "app/parser.py") else "não", "sim", _tem(pasta, "app/parser.py"),
          "Extrai metadados, links, repositórios citados e capítulos.", "Organiza entradas brutas para análise estruturada.", "Cobrir novos formatos de link em `app/parser.py`.", 2)
    c.add("I02", "inv_i02_conteudo", "Módulo extrator (`app/conteudo.py`)", "sim" if _tem(pasta, "app/conteudo.py") else "não", "sim", _tem(pasta, "app/conteudo.py"),
          "Consolida texto, áudio e legendas antes da síntese IA.", "Evita prompts vazios chegando nos modelos locais.", "Validar conteúdo mínimo antes de submeter à Fila IA.", 2)
    c.add("I02", "inv_i02_subpasta", "Organização por subpastas (`app/subpasta.py`)", "sim" if _tem(pasta, "app/subpasta.py") else "não", "sim", _tem(pasta, "app/subpasta.py"),
          "Isola downloads e artefatos de cada `job_id` em subpasta limpa.", "Evita colisão de arquivos e facilita limpeza de disco.", "Garantir uso de `subpasta.py` em toda ingestão.", 2)
    c.add("I02", "inv_i02_inventario", "Inventário de artefatos (`app/inventario.py`)", "sim" if _tem(pasta, "app/inventario.py") else "não", "sim", _tem(pasta, "app/inventario.py"),
          "Mapeia arquivos extraídos e seus tamanhos em cada trabalho.", "Previne acúmulo invisível de vídeos no SSD interno.", "Executar rotina de limpeza/arquivo via inventário.", 3)
    c.add("I02", "inv_i02_events_tot", "Eventos cronológicos de pipeline (`events`)", ev_tot, ">= 200", ev_tot >= 200,
          "Passos detalhados salvos na tabela `events` do Investigador.", "Permite rastrear exatamente em qual etapa um vídeo parou.", "Emitir eventos em cada transição de download/extração/IA.", 2)
    ev_err_pct = round(ev_err / max(1, ev_tot) * 100, 1) if ev_tot else 0.0
    c.add("I02", "inv_i02_events_saude", "Taxa de eventos sem erro/traceback", f"{round(100.0 - ev_err_pct, 1)}% ({ev_err}/{ev_tot})", ">= 90%", ev_tot > 0 and ev_err_pct <= 10.0,
          "Proporção de registros em `events` sem palavra-chave de erro.", "Sinaliza saúde do pipeline de ponta a ponta.", "Investigar erros recorrentes na tabela `events`.", 4, warn=(ev_err_pct <= 20.0))
    meta_pct = round(ana_meta / max(1, ana_tot) * 100, 1) if ana_tot else 0.0
    c.add("I02", "inv_i02_meta_cobertura", "Metadados completos nas análises (`meta`)", f"{meta_pct}% ({ana_meta}/{ana_tot})", ">= 80%", meta_pct >= 80.0,
          "Análises que salvam título, autor, duração e URL em JSON.", "Permite indexação rica na biblioteca e busca posterior.", "Persistir `meta` estruturado no parsing inicial.", 3)
    c.add("I02", "inv_i02_specs_leitor", "Documentação técnica (`LEITOR_VIDEOS.md` + `SPEC.md`)", "sim" if (_tem(pasta, "LEITOR_VIDEOS.md") and _tem(pasta, "SPEC.md")) else "parcial", "sim", _tem(pasta, "LEITOR_VIDEOS.md") and _tem(pasta, "SPEC.md"),
          "Especificação detalhada dos fluxos de leitura e análise de vídeos.", "Dá clareza para humanos e para a Esteira SDLC.", "Manter `SPEC.md` e `LEITOR_VIDEOS.md` atualizados.", 2)
    c.add("I02", "inv_i02_prompts_dir", "Prompts organizados (`app/prompts/` + `context/`)", "sim" if (_tem(pasta, "app/prompts") and _tem(pasta, "context")) else "não", "sim", _tem(pasta, "app/prompts") and _tem(pasta, "context"),
          "Separação limpa entre templates de prompt e código Python.", "Facilita calibrar prompts quando muda o modelo no Prometeu.", "Manter prompts em `app/prompts/` fora de funções Python.", 3)

    # ---------------- I03: Transcrição Whisper & Visão de Frames (10) ----------------
    cov_ana = round(ana_tot / max(1, jobs_tot) * 100, 1) if jobs_tot else 0.0
    trans_pct = round(ana_trans / max(1, ana_tot) * 100, 1) if ana_tot else 0.0
    frames_pct = round(ana_frames / max(1, ana_tot) * 100, 1) if ana_tot else 0.0
    sint_pct = round(ana_texto / max(1, ana_tot) * 100, 1) if ana_tot else 0.0
    c.add("I03", "inv_i03_analises_tot", "Análises multimodais armazenadas", ana_tot, ">= 50", ana_tot >= 50,
          "Total de registros na tabela `analises` de `investigador_db`.", "Forma a memória técnica pesquisável do Investigador.", "Garantir inserção em `analises` para todo vídeo processado.", 2, warn=(ana_tot >= 1))
    c.add("I03", "inv_i03_cov_jobs", "Cobertura de análise sobre `jobs`", f"{cov_ana}% ({ana_tot}/{jobs_tot})", ">= 70%", cov_ana >= 70.0,
          "Proporção de jobs que geraram registro na tabela `analises`.", "Jobs sem registro em `analises` indicam interrupção no meio.", "Garantir criação de `analises` mesmo em análise parcial.", 3, warn=(cov_ana >= 40.0))
    c.add("I03", "inv_i03_trans_pct", "Cobertura de transcrição Whisper", f"{trans_pct}% ({ana_trans}/{ana_tot})", ">= 75%", trans_pct >= 75.0,
          "Porcentagem de análises com transcrição de áudio preenchida.", "Vídeos sem transcrição perdem quase todo o conteúdo falado.", "Checar fila Whisper e fallback de extração de áudio.", 3, warn=(trans_pct >= 50.0))
    c.add("I03", "inv_i03_frames_pct", "Cobertura de visão multimodal de frames", f"{frames_pct}% ({ana_frames}/{ana_tot})", ">= 50%", frames_pct >= 50.0,
          "Análises com extração e leitura visual de frames (`qwen2.5vl:7b`).", "Captura código, gráficos e diagramas que só aparecem na tela.", "Garantir etapa de amostragem de frames antes da síntese.", 4, warn=(frames_pct >= 20.0))
    c.add("I03", "inv_i03_sintese_pct", "Síntese final gerada (`analise`)", f"{sint_pct}% ({ana_texto}/{ana_tot})", ">= 80%", sint_pct >= 80.0,
          "Porcentagem de registros com parecer analítico final salvo.", "Entrega o diagnóstico utilizável para o operador.", "Tratar fallback de modelo se a síntese falhar na fila IA.", 3, warn=(sint_pct >= 50.0))
    c.add("I03", "inv_i03_trans_chars", "Densidade média das transcrições", f"{int(trans_med)} chars", ">= 300 chars", trans_med >= 300,
          "Tamanho médio de texto transcrito por vídeo.", "Transcrições mínimas denunciam corte de áudio ou silêncio.", "Validar extração de faixa de áudio com `ffmpeg`.", 3)
    mod_mm = set(str(m) for m in ctx["modelos_decl"])
    tem_visao_decl = any("vl" in m or "vision" in m for m in mod_mm) and any("whisper" in m for m in mod_mm)
    c.add("I03", "inv_i03_modelos_mm", "Modelos multimodais declarados (VL + Whisper)", "sim" if tem_visao_decl else "faltando", "VL + Whisper", tem_visao_decl,
          "Bloco `ai.models` declara explicitamente modelos de visão (`qwen2.5vl`) e voz (`whisper`).", "Permite ao Prometeu e Cérbero reservar memória corretamente.", "Declarar modelos VL e Whisper em `gateway.app.json`.", 2)
    c.add("I03", "inv_i03_num_ctx", "Contexto seguro nas chamadas de visão/LLM", "ok" if not repo["num_ctx_alto"] else "alto", "ok", not repo["num_ctx_alto"],
          "Evita `num_ctx >= 16384` fixo em inferências visuais pesadas.", "Visão com contexto gigante estoura os 16 GB RAM com swap imediato.", "Manter `num_ctx` entre 4096 e 8192.", 3)
    c.add("I03", "inv_i03_gateway_cli", "Cliente oficial da Fila (`app/gateway_client.py`)", "sim" if (_tem(pasta, "app/gateway_client.py") and not repo["chama_ollama_direto"]) else "revisar", "sim", _tem(pasta, "app/gateway_client.py") and not repo["chama_ollama_direto"],
          "Todas as análises passam pela Fila Única do Gateway sem chamar 11434 direto.", "Evita colisão de `qwen2.5vl` com outros modelos no Mac Mini.", "Usar exclusivamente `app/gateway_client.py`.", 2)
    c.add("I03", "inv_i03_analyzer", "Motor central de análise (`app/analyzer.py`)", "sim" if _tem(pasta, "app/analyzer.py") else "não", "sim", _tem(pasta, "app/analyzer.py"),
          "Orquestra transcrição, frames e relatório técnico do vídeo.", "Core analítico modular do Investigador.", "Manter `app/analyzer.py` enxuto e testável.", 1)

    # ---------------- I04: Verificação de Repositórios & Reprodução (10) ----------------
    ver_pct = round(ver_ok / max(1, ver_tot) * 100, 1) if ver_tot else 0.0
    c.add("I04", "inv_i04_verif_mod", "Módulo verificador de código (`app/verificador.py`)", "sim" if _tem(pasta, "app/verificador.py") else "não", "sim", _tem(pasta, "app/verificador.py"),
          "Checa se repositórios citados em vídeos realmente existem e rodam.", "Separa hype de código reproduzível.", "Manter verificador cobrindo GitHub/Python.", 2)
    c.add("I04", "inv_i04_clone_mod", "Módulo clonador seguro (`app/clone.py`)", "sim" if _tem(pasta, "app/clone.py") else "não", "sim", _tem(pasta, "app/clone.py"),
          "Clona repositórios externos em pasta isolada para inspeção.", "Necessário para validar promessas técnicas na prática.", "Limitar profundidade (`--depth 1`) e tamanho no clone.", 2)
    c.add("I04", "inv_i04_reprod_mod", "Módulo de reprodução (`app/reproducao.py`)", "sim" if _tem(pasta, "app/reproducao.py") else "não", "sim", _tem(pasta, "app/reproducao.py"),
          "Reproduz passos descritos no vídeo para confirmar funcionamento.", "Prova empírica antes de trazer uma ideia para o nosso ecossistema.", "Executar reproduções sempre dentro da sandbox.", 3)
    c.add("I04", "inv_i04_molde_mod", "Gerador de molde/roteiro de teste (`app/molde.py`)", "sim" if _tem(pasta, "app/molde.py") else "não", "sim", _tem(pasta, "app/molde.py"),
          "Estrutura casos de prova a partir do material analisado.", "Padroniza critérios de verificação entre vídeos.", "Cobrir novos templates em `app/molde.py`.", 3)
    c.add("I04", "inv_i04_tabela_verif", "Tabela `verificacoes` criada em `investigador_db`", "sim" if ver_tab_ok else "não", "criada", ver_tab_ok,
          "Garante persistência estruturada das checagens de repositórios.", "Evita repetir verificação do mesmo repositório.", "Persistir cada verificação na tabela `verificacoes`.", 2)
    c.add("I04", "inv_i04_verif_runs", "Verificações de repos executadas", ver_tot, ">= 5", ver_tot >= 5,
          "Quantidade de análises em `verificacoes`.", "Demonstra validação prática contínua de repositórios.", "Rodar verificador em todo vídeo que cite repo GitHub.", 4, warn=(ver_tot >= 1))
    c.add("I04", "inv_i04_verif_veredito", "Verificações com veredito conclusivo", f"{ver_pct}% ({ver_ok}/{ver_tot})", ">= 80%", ver_tot > 0 and ver_pct >= 80.0,
          "Proporção de verificações com veredito claro gravado.", "Sem veredito a checagem fica inconclusiva.", "Gravar veredito + motivo em toda verificação.", 4)
    c.add("I04", "inv_i04_verif_repo_url", "Rastreabilidade `repo_url` + `resumo`", f"{ver_repo}/{ver_tot}", ">= 80%", ver_tot > 0 and (ver_repo / ver_tot) >= 0.8,
          "Garante link exato do repositório verificado e resumo.", "Permite reauditoria futura da mesma fonte.", "Exigir `repo_url` e `resumo` não vazios.", 3)
    c.add("I04", "inv_i04_test_clone", "Teste automatizado de clone (`test_clone.py`)", "sim" if _tem(pasta, "tests/test_clone.py") else "não", "sim", _tem(pasta, "tests/test_clone.py"),
          "Garante que o clone seguro não vaza fora do diretório temporário.", "Protege disco e integridade do workspace.", "Manter `tests/test_clone.py` verde.", 3)
    c.add("I04", "inv_i04_test_reprod", "Testes de reprodução e molde (`test_reproducao/molde`)", "sim" if (_tem(pasta, "tests/test_reproducao.py") and _tem(pasta, "tests/test_molde.py")) else "não", "sim", _tem(pasta, "tests/test_reproducao.py") and _tem(pasta, "tests/test_molde.py"),
          "Cobertura pytest para geração de molde e reprodução controlada.", "Impede regressões ao ajustar prompts do verificador.", "Rodar testes sempre antes de deploy.", 3)

    # ---------------- I05: Sandbox Isolada & Experimentos Reais (10) ----------------
    exp_pct = round(exp_ok / max(1, exp_tot) * 100, 1) if exp_tot else 0.0
    c.add("I05", "inv_i05_sandbox_sb", "Perfis macOS sandbox-exec (`.sb`)", "sim" if (_tem(pasta, "app/sandbox.sb") and _tem(pasta, "app/sandbox-install.sb")) else "não", "sim", _tem(pasta, "app/sandbox.sb") and _tem(pasta, "app/sandbox-install.sb"),
          "Perfis `sandbox.sb` e `sandbox-install.sb` isolando disco/rede de scripts externos.", "Protege o Mac Mini de código não confiável baixado de vídeos/repos.", "Nunca executar script externo fora do `sandbox-exec`.", 2)
    c.add("I05", "inv_i05_sandbox_comp", "Executor Sandbox completo (`app/sandbox_completa.py`)", "sim" if _tem(pasta, "app/sandbox_completa.py") else "não", "sim", _tem(pasta, "app/sandbox_completa.py"),
          "Motor de criação de venv efêmera, instalação controlada e execução isolada.", "Permite provar qualquer biblioteca sem contaminar o ambiente host.", "Manter limites de CPU/RAM/tempo em `sandbox_completa.py`.", 2)
    c.add("I05", "inv_i05_testes_sandbox", "Orquestrador Sandbox (`app/testes_sandbox.py`)", "sim" if _tem(pasta, "app/testes_sandbox.py") else "não", "sim", _tem(pasta, "app/testes_sandbox.py"),
          "API e fluxos para o operador rodar e auditar provas isoladas.", "Transforma o Investigador em laboratório real de testes.", "Manter rotas Sandbox documentadas e protegidas.", 3)
    c.add("I05", "inv_i05_ui_sandbox", "Interface Sandbox no painel (`app/testes.html`)", "sim" if _tem(pasta, "app/testes.html") else "não", "sim", _tem(pasta, "app/testes.html"),
          "Tela dedicada para testar códigos/repos em sandbox pelo navegador.", "Atende ao pedido de playground interativo do Investigador.", "Ligar ações de UI às rotas `/testes` do Investigador.", 3)
    c.add("I05", "inv_i05_mod_exp", "Motor de experimentos (`app/experimento.py`)", "sim" if _tem(pasta, "app/experimento.py") else "não", "sim", _tem(pasta, "app/experimento.py"),
          "Traduz afirmações técnicas em scripts reproduzíveis com medição.", "Mede ganho real em números antes de recomendar mudança.", "Persistir todos os experimentos em `experimentos`.", 2)
    c.add("I05", "inv_i05_exp_tot", "Experimentos executados em sandbox", exp_tot, ">= 5", exp_tot >= 5,
          "Registros salvos na tabela `experimentos`.", "Prova uso efetivo da sandbox em validações reais.", "Rodar experimentos nos principais candidatos da biblioteca.", 3, warn=(exp_tot >= 1))
    c.add("I05", "inv_i05_exp_ok", "Taxa de conclusão válida em experimentos", f"{exp_pct}% ({exp_ok}/{exp_tot})", ">= 70%", exp_pct >= 70.0,
          "Porcentagem de `experimentos` com veredito concluído sem erro.", "Experimentos quebrando sempre indicam dependências ou script ruim.", "Melhorar plano/script gerado no retry automático.", 4, warn=(exp_pct >= 40.0))
    c.add("I05", "inv_i05_exp_tempo", "Tempo médio de execução de experimento", f"{exp_sec_med}s", "<= 120s", exp_tot > 0 and exp_sec_med <= 120.0,
          "Média de `segundos` gastos por experimento em sandbox.", "Execuções lentas atrasam o painel e seguram memória.", "Manter datasets sintéticos pequenos nos experimentos.", 4, warn=(exp_sec_med <= 240.0))
    c.add("I05", "inv_i05_exp_tent", "Média de tentativas por experimento", exp_tent_med, "<= 2.0", exp_tot > 0 and exp_tent_med <= 2.0,
          "Quantas tentativas em média são precisas para concluir o script.", "Muitos retries indicam erro no gerador de scripts de teste.", "Refinar molde de criação de experimentos.", 4)
    c.add("I05", "inv_i05_test_sandbox", "Cobertura de testes para a Sandbox", "sim" if _tem(pasta, "tests/test_sandbox.py", "tests/test_experimento.py") else "não", "sim", _tem(pasta, "tests/test_sandbox.py", "tests/test_experimento.py"),
          "Testes unitários protegendo limites e flags da sandbox.", "Evita regressões de segurança ao alterar comandos da sandbox.", "Adicionar `tests/test_sandbox.py` cobrindo playground/limites.", 4)

    # ---------------- I06: Biblioteca de Conhecimento & Validação Prática (10) ----------------
    c.add("I06", "inv_i06_bib_tot", "Itens catalogados na Biblioteca", bib_tot, ">= 10", bib_tot >= 10,
          "Técnicas/ferramentas extraídas de vídeos salvas em `biblioteca`.", "Transforma consumo de vídeos em base acionável de engenharia.", "Catalogar técnicas relevantes ao concluir cada análise.", 2, warn=(bib_tot >= 1))
    c.add("I06", "inv_i06_bib_resenha", "Itens com resenha e evidência objetiva", f"{bib_res}/{bib_tot}", ">= 80%", bib_tot > 0 and (bib_res / bib_tot) >= 0.8,
          "Garante que cada entrada traz prova real e síntese crítica.", "Impede acumular anotações vagas sem comprovação.", "Preencher `resenha` e `evidencia` ao registrar item.", 3)
    c.add("I06", "inv_i06_bib_testado", "Itens testados no nosso ecossistema", bib_test, ">= 3", bib_test >= 3,
          "Técnicas já validadas contra nossos próprios apps (`testado_no_nosso`).", "Fecha o elo entre pesquisa externa e código interno.", "Testar técnicas promissoras na sandbox contra nossos casos.", 4, warn=(bib_test >= 1))
    c.add("I06", "inv_i06_bib_faz_sentido", "Avaliação de aderência (`faz_sentido`)", f"{bib_sentido}/{bib_tot}", ">= 70%", bib_tot > 0 and (bib_sentido / bib_tot) >= 0.7,
          "Decisão explícita se a técnica cabe no Mac de 16 GB e na arquitetura.", "Evita importar complexidade que não serve ao ecossistema.", "Classificar `faz_sentido` após revisão/experimento.", 3)
    c.add("I06", "inv_i06_bib_aplicado", "Técnicas efetivamente aplicadas em produção", bib_aplic, ">= 1", bib_aplic >= 1,
          "Quantidade de ideias da biblioteca convertidas em melhoria real.", "Métrica máxima de retorno sobre o trabalho do Investigador.", "Aprovar itens promissores e transformá-los em cards SDD.", 5)
    c.add("I06", "inv_i06_bib_passos", "Plano de ação e medição (`passos` + `como_medir`)", f"{bib_passos}/{bib_tot}", ">= 80%", bib_tot > 0 and (bib_passos / bib_tot) >= 0.8,
          "Cada ideia tem passo-a-passo de implantação e critério verificável.", "Permite virar card SDD pronto para a Esteira SDLC sem reescrita.", "Exigir `passos` e `como_medir` no parser de biblioteca.", 3)
    c.add("I06", "inv_i06_bib_modelos", "Rastreabilidade de prompt e modelos testados", f"{bib_mod}/{bib_tot}", ">= 70%", bib_tot > 0 and (bib_mod / bib_tot) >= 0.7,
          "Registra quais modelos geraram/avaliaram o item da biblioteca.", "Ajuda o Prometeu a saber quais armas brilham em pesquisa.", "Salvar `modelos` utilizados na análise do item.", 3)
    c.add("I06", "inv_i06_bib_link_job", "Vínculo referencial `job_id` na biblioteca", f"{bib_jobs}/{bib_tot}", "100%", bib_tot > 0 and bib_jobs == bib_tot,
          "Toda ficha da biblioteca aponta para o `job_id` de origem.", "Garante linhagem completa da fonte original à decisão final.", "Preencher `job_id` obrigatório via FK `app/ligacoes.py`.", 3)
    c.add("I06", "inv_i06_processo_doc", "Processo documental (`context/processo.md`)", "sim" if _tem(pasta, "context/processo.md") else "não", "sim", _tem(pasta, "context/processo.md"),
          "Guia vivo do fluxo de investigação, crítica e experimentação.", "Alinha prompts do Investigador com o critério do operador.", "Atualizar `context/processo.md` quando mudar etapas.", 2)
    c.add("I06", "inv_i06_cola_painel", "Testes do fluxo cola/painel (`test_cola_*`)", "sim" if (_tem(pasta, "tests/test_cola_analise.py") and _tem(pasta, "tests/test_cola_painel.py")) else "não", "sim", _tem(pasta, "tests/test_cola_analise.py") and _tem(pasta, "tests/test_cola_painel.py"),
          "Valida colagem direta de texto/link no painel sem quebrar UX.", "Garante confiabilidade da entrada manual pelo navegador.", "Manter testes de colagem e painel sempre verdes.", 3)

    # ---------------- I07: Auto-Melhoria & Integração Jira KAN-24 (10) ----------------
    c.add("I07", "inv_i07_mod_automel", "Módulo de auto-melhoria (`app/automelhoria.py`)", "sim" if _tem(pasta, "app/automelhoria.py") else "não", "sim", _tem(pasta, "app/automelhoria.py"),
          "Extrai oportunidades de melhoria dos conteúdos analisados para o ecossistema.", "Automatiza o radar de evolução contínua.", "Manter `automelhoria.py` integrado aos filtros.", 2)
    c.add("I07", "inv_i07_filtro_mel", "Filtro crítico (`app/filtro_melhoria.py`)", "sim" if _tem(pasta, "app/filtro_melhoria.py") else "não", "sim", _tem(pasta, "app/filtro_melhoria.py"),
          "Descarta sugestões genéricas/irrelevantes antes de abrir cards.", "Impede poluir o Jira `KAN-24` com ruído.", "Ajustar regras de corte no filtro de melhoria.", 3)
    c.add("I07", "inv_i07_jira_cli", "Cliente Jira integrado (`app/jira_client.py`)", "sim" if _tem(pasta, "app/jira_client.py") else "não", "sim", _tem(pasta, "app/jira_client.py"),
          "Permite criar e acompanhar cards do Investigador no Jira.", "Integra descobertas do radar com a Esteira SDLC.", "Manter tokens em `.env` e formato SDD.", 2)
    c.add("I07", "inv_i07_auto_tabela", "Registros de `auto_melhorias` gerados", auto_tot, ">= 1", auto_tot >= 1,
          "Sugestões estruturadas (SDD/como/prova) gravadas em `auto_melhorias`.", "Mostra que o motor de auto-melhoria está alimentando a esteira.", "Conectar descobertas aprovadas para gravar em `auto_melhorias`.", 4)
    c.add("I07", "inv_i07_jobs_jira", "Jobs que originaram cards (`jira_keys`)", jobs_jira, ">= 1", jobs_jira >= 1,
          "Investigações convertidas diretamente em tickets Jira.", "Mede impacto direto das análises no backlog.", "Vincular `jira_keys` ao `job_id` ao abrir card.", 4)
    c.add("I07", "inv_i07_epico_kan24", "Épico oficial `KAN-24` configurado", ctx["manifest"].get("jira_epic") or "-", "KAN-24", ctx["manifest"].get("jira_epic") == "KAN-24",
          "Garante que todos os milagres de Perseu vão para `KAN-24`.", "Mantém rastreabilidade das melhorias e bugs do Investigador.", "Manter `jira_epic: KAN-24` no manifesto.", 2)
    c.add("I07", "inv_i07_odisseu_audit", "Cards `KAN-24` auditados no Odisseu", ctx["od_tot"], ">= 1", ctx["od_tot"] >= 1 or ctx["mil_tot"] >= 1,
          "Quantidade de cards do Investigador revisados pelo portão SDD.", "Evita cards mal especificados travarem a Esteira.", "Auditar backlog `KAN-24` via Odisseu.", 3)
    c.add("I07", "inv_i07_odisseu_nota", "Qualidade SDD média dos cards do Investigador", f"{ctx['od_nota_med']}/100", ">= 85", ctx["od_nota_med"] >= 85.0,
          "Nota média de especificação nos cards de Perseu/`KAN-24`.", "Cards nota >= 85 são executados de primeira pelos modelos locais.", "Incluir arquivos exatos, aceite e casos-limite nos cards.", 4, warn=(ctx["od_nota_med"] >= 70.0))
    c.add("I07", "inv_i07_odisseu_del", "Zero cards do Investigador travados em delegado", ctx["od_del"], "= 0", ctx["od_del"] == 0,
          "Cards de `KAN-24` que o Odisseu não conseguiu ajustar sozinho.", "Indica spec confusa bloqueando a esteira.", "Refinar no Jira os cards marcados como delegados.", 4)
    c.add("I07", "inv_i07_milagres_perseu", "Milagres de Perseu aprovados (>= 80 Odisseu)", f"{ctx['mil_od_pct']}% ({ctx['mil_od_ok']}/{ctx['mil_tot']})", ">= 80%", ctx["mil_od_pct"] >= 80.0,
          "Nota Odisseu dos cards abertos pelo chat de Perseu.", "Confirma que o Semideus escreve especificações precisas.", "Manter exemplos de SDD no playbook de Perseu.", 3)

    # ---------------- I08: Fila Única de IA, Latência & Auditoria (10) ----------------
    c.add("I08", "inv_i08_ai_24h", "Taxa de sucesso Fila IA — Investigador (24h)", f"{ctx['taxa_ai_24']}%", ">= 85%", ctx["taxa_ai_24"] >= 85.0,
          "Concluídas sem erro em `ai_tasks` para `investigador` em 24h.", "Quedas aqui param análise de vídeos, frames e transcrições.", "Revisar modelos visuais e limites de contexto em falhas.", 4, warn=(ctx["taxa_ai_24"] >= 70.0))
    c.add("I08", "inv_i08_ai_7d", "Taxa de sucesso Fila IA — Investigador (7d)", f"{ctx['taxa_ai_7']}%", ">= 85%", ctx["taxa_ai_7"] >= 85.0,
          "Estabilidade semanal das chamadas IA do Investigador.", "Evita mascarar erros recorrentes em vídeos pesados.", "Substituir armas com erro alto junto ao Prometeu.", 4, warn=(ctx["taxa_ai_7"] >= 70.0))
    c.add("I08", "inv_i08_ai_timeout", "Taxa de timeout em tarefas IA (24h)", f"{ctx['taxa_to_24']}%", "<= 5%", ctx["taxa_to_24"] <= 5.0,
          "Porcentagem de prompts de visão/análise que estouraram timeout.", "Timeouts em `qwen2.5vl` travam a fila para as outras apps.", "Reduzir quantidade de frames por prompt ou dividir chamadas.", 4)
    c.add("I08", "inv_i08_ai_presas", "Zero tarefas presas no Gateway (>20 min)", ctx["presas_ai"], "= 0", ctx["presas_ai"] == 0,
          "Chamadas do Investigador em `running`/`queued` acima de 20 min.", "Tarefa presa congela a GPU e o worker inteiro.", "Acionar Cérbero para liberar fila presa.", 3)
    c.add("I08", "inv_i08_ai_dur", "Duração média das tarefas IA (7d)", f"{ctx['dur_ai_7']}s", "<= 120s", ctx["dur_ai_7"] <= 120.0,
          "Tempo médio de inferência das análises de texto/frames.", "Mantém o Investigador ágil no feedback via WhatsApp.", "Otimizar tamanho de transcrição/frames por chamada.", 4, warn=(ctx["dur_ai_7"] <= 240.0))
    c.add("I08", "inv_i08_ai_esp", "Espera média na Fila Única (7d)", f"{ctx['esp_ai_7']}s", "<= 60s", ctx["esp_ai_7"] <= 60.0,
          "Tempo que o Investigador aguarda até iniciar no Ollama.", "Espera alta atrasa resposta de links colados no chat.", "Ajustar prioridade e evitar rajadas simultâneas.", 4, warn=(ctx["esp_ai_7"] <= 180.0))
    c.add("I08", "inv_i08_sem_heavy", "Sem modelos heavy (>10 GB) nos 16 GB", "ok" if not ctx["tem_heavy"] else "heavy", "ok", not ctx["tem_heavy"],
          "Garante que modelos declarados cabem com folga no Mac de 16 GB.", "Modelos >10 GB causam swap crítico ao carregar visão.", "Manter modelos até 14B (preferencialmente 7B).", 2)
    c.add("I08", "inv_i08_aud_err24", "Taxa de erro em auditoria Gateway (24h)", f"{ctx['taxa_aud_24']}%", "<= 5%", ctx["taxa_aud_24"] <= 5.0,
          "Porcentagem de eventos com falha na trilha `audit_events`.", "Monitora saúde real das chamadas externas e webhooks.", "Tratar exceções levantadas nos logs da Nêmesis.", 4, warn=(ctx["taxa_aud_24"] <= 15.0))
    c.add("I08", "inv_i08_aud_denied", "Zero acessos negados (401/403 em 24h)", ctx["aud24_den"], "= 0", ctx["aud24_den"] == 0,
          "Eventos `denied` do Investigador no Gateway nas últimas 24h.", "Indica token desatualizado ou permissão incorreta.", "Conferir `GATEWAY_TOKEN` no `.env` do Investigador.", 4)
    c.add("I08", "inv_i08_sem_loop", "Zero loops repetidos de falha (24h)", f"máx {ctx['top_err_rec']}x", "< 5x", ctx["top_err_rec"] < 5,
          "Maior contagem de erros repetidos pela mesma ação em 24h.", "Detecta loops de retry quebrados antes de derrubar a fila.", "Aplicar backoff/cooldown em retries do worker.", 4)

    # ---------------- I09: Banco `investigador_db`, Drive & DevSecOps (10) ----------------
    b_score = float(b_info.get("score_pct") or 0.0)
    b_sem_pk = len(b_info.get("sem_chave_primaria") or [])
    b_sem_fk = len(b_info.get("sem_ligacao") or [])
    b_orfaos = int(b_info.get("orfaos_total") or 0)
    c.add("I09", "inv_i09_db_demeter", "Nota do `investigador_db` na Deméter", f"{b_score}%", ">= 85%", bool(b_info) and b_score >= 85.0,
          "Score estrutural completo (PK, FK, órfãos, cache, backup, ER).", "Base confiável para todas as análises e biblioteca.", "Corrigir pendências listadas para `investigador_db`.", 3)
    c.add("I09", "inv_i09_db_int", "Zero sem PK, zero sem FK e zero órfãos", f"PK:{b_sem_pk} FK:{b_sem_fk} Orf:{b_orfaos}", "0 / 0 / 0", bool(b_info) and b_sem_pk == 0 and b_sem_fk == 0 and b_orfaos == 0,
          "Integridade referencial perfeita em `investigador_db`.", "Evita jobs e análises órfãs no banco.", "Usar `app/ligacoes.py` ao criar novas tabelas.", 3)
    c.add("I09", "inv_i09_drive_storage", "Armazenamento de mídia no Drive (`drive_storage.py`)", "sim" if _tem(pasta, "app/drive_storage.py") else "não", "sim", _tem(pasta, "app/drive_storage.py"),
          "Envia vídeos/frames pesados baixados para o Google Drive.", "Impede o Investigador de encher os 228 GB do SSD.", "Manter limpeza local após upload ao Drive.", 3)
    bkp_rec = bkp_glob.get("idade_h") is not None and float(bkp_glob.get("idade_h")) <= 36.0
    c.add("I09", "inv_i09_backup_drive", "Backup diário no Drive conferido (<= 36h)", "OK" if (bkp_app.get("conferido") and bkp_rec) else "pendente", "OK <= 36h", bool(bkp_app.get("conferido")) and bkp_rec,
          "Dump de `investigador_db` conferido via `pg_restore --list`.", "Protege todo o histórico de análises e experimentos.", "Validar agenda diária de backups em `gateway/backup.py`.", 2)
    c.add("I09", "inv_i09_logs_enxutos", "Logs sob controle (logging + <= 250 MB)", f"{repo['logs_mb']} MB", "<= 250 MB + logging", repo["usa_logging"] and repo["logs_mb"] <= 250.0,
          "Uso de `logging` estruturado com pasta `logs/` enxuta.", "Permite diagnóstico sem estourar disco.", "Usar `RotatingFileHandler` nos serviços.", 3)
    c.add("I09", "inv_i09_egide_cves", "Zero CVEs/vulns altas (Égide · FastAPI/Starlette)", ctx["eg_del"], "= 0", ctx["eg_del"] == 0,
          "Dependências e segurança estática sem pendências críticas/altas.", "Mantém `fastapi`/`starlette` livres de CVEs conhecidas.", "Atualizar `requirements.txt` quando Égide sinalizar.", 3)
    c.add("I09", "inv_i09_segredos_env", "Zero segredos hardcoded e `.env` ignorado", "limpo" if (not repo["segredo_hardcoded"] and not repo["env_rastreado_git"] and repo["gitignore_env"]) else "alerta", "limpo", (not repo["segredo_hardcoded"]) and (not repo["env_rastreado_git"]) and repo["gitignore_env"],
          "Proteção rigorosa de tokens do Jira, Gateway e Drive.", "Impede vazamento acidental em commits ou diffs.", "Guardar todas as chaves apenas em `.env`.", 2)
    c.add("I09", "inv_i09_bind_estatico", "Bind exclusivo `127.0.0.1` + sem eval/SQL inseguro", "limpo" if (not repo["bind_publico"] and not repo["padrao_perigoso"] and not repo["sql_concat_suspeito"]) else "revisar", "limpo", (not repo["bind_publico"]) and (not repo["padrao_perigoso"]) and (not repo["sql_concat_suspeito"]),
          "Restrição à rede local, SQL parametrizado e zero `shell=True` fora da sandbox.", "Elimina riscos clássicos de exposição e injeção.", "Usar apenas loopback e placeholders parametrizados.", 3)
    c.add("I09", "inv_i09_mensageria", "Mensageria WA/Webhooks limpa (`0` falhas)", f"WA:{ctx['wa_dead']} WH:{ctx['wh_fail']}", "0 / 0", ctx["wa_dead"] == 0 and ctx["wh_fail"] == 0,
          "Ausência de mensagens mortas ou webhooks perdidos.", "Garante entrega confiável de cada resposta no WhatsApp.", "Reprocessar outbox no Hermes se houver falha.", 3)
    c.add("I09", "inv_i09_higiene_git", "Git limpo, modular e com commits recentes", f"{repo['git_commits_30d']}c/30d · {repo['git_sujos']} sujos", "ativo <= 10 sujos", repo["git_ok"] and repo["git_conflitos"] == 0 and repo["git_commits_30d"] >= 1 and repo["git_sujos"] <= 10,
          "Repositório organizado para a Esteira trabalhar sem conflitos.", "Árvore suja gera colisão em merges autônomos.", "Commitar melhorias locais em lotes limpos.", 3, warn=(repo["git_sujos"] <= 20))

    # ---------------- I10: Worker `:8020`, Painel `:8052`, Testes & Perseu (10) ----------------
    w_ok = porta_aberta(8020) or bool((jobs_map.get("com.flose.investigador") or {}).get("pid"))
    p_ok = porta_aberta(8052) or bool((jobs_map.get("com.flose.investigador-painel") or {}).get("pid"))
    tw = talos_apps.desligado("com.flose.investigador")
    tp = talos_apps.desligado("com.flose.investigador-painel")
    c.add("I10", "inv_i10_worker_8020", "Worker do Investigador (`:8020`) ativo", "desligado pelo Talos" if tw else "online" if w_ok else "offline", "online", w_ok or tw,
          "Serviço principal que processa a fila de links, vídeos e análises.", "Se cair, novos links enviados pelo WhatsApp ficam parados.", "Subir `launchctl kickstart gui/$(id -u)/com.flose.investigador`.", 1)
    c.add("I10", "inv_i10_painel_8052", "Painel Web `:8052` respondendo online", "desligado pelo Talos" if tp else "online" if p_ok else "offline", "online", p_ok or tp,
          "Interface web do Investigador com histórico, biblioteca e sandbox.", "Permite operar análises, colar links e acompanhar erros ao vivo.", "Subir `launchctl kickstart gui/$(id -u)/com.flose.investigador-painel`.", 1)
    c.add("I10", "inv_i10_painel_arquivos", "UI completa (`app/painel.py` + `app/painel.html`)", "sim" if (_tem(pasta, "app/painel.py") and _tem(pasta, "app/painel.html")) else "não", "sim", _tem(pasta, "app/painel.py") and _tem(pasta, "app/painel.html"),
          "Backend FastAPI do painel + página HTML interativa.", "Interface onde Perseu também aparece embutido.", "Manter rotas do painel compatíveis com os testes.", 2)
    c.add("I10", "inv_i10_semideus_embutido", "Endpoint `/semideus` (`app/semideus_router.py`)", "sim" if _tem(pasta, "app/semideus_router.py") else "não", "sim", _tem(pasta, "app/semideus_router.py"),
          "Widget e API do Semideus Perseu dentro da aplicação `:8052`.", "Permite conversar com Perseu e gerar cards direto do Investigador.", "Incluir `semideus_router` em `app/painel.py`.", 3)
    c.add("I10", "inv_i10_health_route", "Rota `/health` implementada e manifesto pronto", "sim" if (repo["tem_health_code"] and bool(ctx["manifest"].get("description"))) else "parcial", "sim", repo["tem_health_code"] and bool(ctx["manifest"].get("description")),
          "Healthcheck objetivo para o Argos + metadados completos no manifesto.", "Garante vigilância contínua sem falsos alarmes.", "Expor `/health` no painel e worker.", 2)
    c.add("I10", "inv_i10_tests_cov", "Suíte de testes + `conftest.py` isolado", f"{repo['test_files']} arquivo(s)", ">= 5 + conftest", repo["test_files"] >= 5 and repo["tem_conftest"],
          "Testes automatizados cobrindo parsing, clone, reprodução, molde e painel.", "Base exigida para a Esteira validar cards de `KAN-24`.", "Expandir cobertura para rotas de sandbox e auto-melhoria.", 3)
    erros_s = int(saude_s.get("erros_ativos") or 0)
    c.add("I10", "inv_i10_zero_erros", "Zero erros ativos detectados por Perseu", erros_s, "= 0", erros_s == 0,
          "Alertas em tempo real detectados agora por Perseu.", "Erros ativos sinalizam serviço caído ou falha recorrente em produção.", "Diagnosticar e concluir os cards abertos de `KAN-24`.", 4)
    c.add("I10", "inv_i10_del_criticas", "Zero delegações críticas N2 abertas", ctx["del_crit"], "= 0", ctx["del_crit"] == 0,
          "Pendências críticas do Investigador aguardando Conselho N2.", "Crítico aberto significa falha estrutural ainda não remediada.", "Tratar delegações abertas e atualizar status no Conselho N2.", 4)
    c.add("I10", "inv_i10_autonomia_n1", "Resolução autônoma N1 e backlog N2 enxuto", f"N1 {ctx['taxa_n1']}% · {ctx['del_ab']} abertas", "N1>=50% · <=2 ab.", ctx["taxa_n1"] >= 50.0 and ctx["del_ab"] <= 2,
          "Mede quantos problemas Perseu resolve sozinho sem escalar ao N2.", "Reduz carga do N2 e acelera recuperação automática.", "Aprimorar rotinas de autocura N1 de Perseu.", 4)
    nota_slos = float(slos_s.get("nota_slos_pct") if slos_s.get("nota_slos_pct") is not None else 100.0)
    c.add("I10", "inv_i10_slos_arma", "SLOs de Perseu & Arma do Prometeu saudáveis", f"SLOs {nota_slos}% · {ctx['arma_semi'].get('modelo') or '-'}", ">= 80%", nota_slos >= 80.0 and not ctx["arma_semi"].get("em_quarentena"),
          "Metas operacionais de Perseu + arma livre de quarentena.", "Assegura respostas rápidas e cards SDD precisos.", "Manter Arena do Prometeu calibrada e playbook atualizado.", 4, warn=(nota_slos >= 50.0))

    return fechar_resultado("investigador", DIMENSOES_INVESTIGADOR, c.itens, ctx, persistir=persistir)
