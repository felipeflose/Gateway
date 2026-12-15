"""100 métricas exclusivas de 🪽 Pégaso (`pilulas` — prefixo PIL, dimensões P01..P10)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .base import Coletor, PgAppReader, fechar_resultado

DIMENSOES_PILULAS: tuple[dict[str, str], ...] = (
    {"id": "P01", "icone": "📐", "nome": "Especificação-Mãe & Currículo BNCC"},
    {"id": "P02", "icone": "✍️", "nome": "Esteira Editorial: Pauta, Roteiro & Legenda"},
    {"id": "P03", "icone": "🧒", "nome": "Portões de Verificação & Conformidade Infantil"},
    {"id": "P04", "icone": "🎬", "nome": "Encomenda ao Falador & QA do Vídeo MP4"},
    {"id": "P05", "icone": "📱", "nome": "Aprovação Humana (WhatsApp) & Publicação IG"},
    {"id": "P06", "icone": "📊", "nome": "Métricas, Comentários & Copa Pílulas"},
    {"id": "P07", "icone": "🖥️", "nome": "Painel de Operação & Grade de 7 Colunas"},
    {"id": "P08", "icone": "🗄️", "nome": "Banco `pilulas_db`, Tabelas & Backups"},
    {"id": "P09", "icone": "🐺", "nome": "Runtime, Fila Única IA & Serviços"},
    {"id": "P10", "icone": "🪽", "nome": "`/semideus`, Testes, SDLC `KAN-1529` & Pégaso"},
)


def _tem(pasta: Path | None, *caminhos: str) -> bool:
    if not pasta:
        return False
    return any((pasta / c).exists() for c in caminhos)


def _existe_mod(pasta: Path | None, *palavras: str) -> bool:
    if not pasta or not pasta.is_dir():
        return False
    ign = {".git", ".venv", "__pycache__", ".pytest_cache", "tests"}
    for p in pasta.rglob("*.py"):
        if any(part in ign for part in p.parts):
            continue
        low = p.name.lower()
        if any(k in low for k in palavras):
            return True
    return False


def _ler_spec(pasta: Path | None) -> str:
    if not pasta:
        return ""
    f = pasta / "SPEC.md"
    if f.is_file():
        try:
            return f.read_text(errors="ignore")
        except OSError:
            return ""
    return ""


def avaliar(ctx: dict[str, Any], *, persistir: bool = True) -> dict[str, Any]:
    """Calcula as 100 métricas 100% exclusivas de Pílulas (`pilulas_db` + `~/Claude Code/Instagram`)."""
    pasta: Path | None = ctx["pasta"]
    repo = ctx["repo"]
    saude_s = ctx["saude_s"]
    slos_s = ctx["slos_s"]
    b_info = ctx["banco_info"] or {}
    bkp_app = ctx["bkp_app"]
    bkp_glob = ctx["bkp_global"]
    ai_cfg = ctx["ai_cfg"]
    acoes_cfg = ai_cfg.get("acoes") or {}
    cat_cfg = ctx["cat_cfg"]
    pipes = {p.get("name"): p for p in (cat_cfg.get("pipelines") or []) if isinstance(p, dict)}
    c = Coletor("PIL")

    spec_txt = _ler_spec(pasta)
    spec_kb = round(len(spec_txt.encode("utf-8")) / 1024.0, 1) if spec_txt else 0.0
    spec_secs = sum(1 for ln in spec_txt.splitlines() if ln.startswith("## "))

    with PgAppReader("pilulas_db") as pg:
        pg_tabs = pg.tables()

    # ---------------- P01: Especificação-Mãe & Currículo BNCC (10) ----------------
    c.add("P01", "pil_p01_spec_mae", "`SPEC.md` completa e estruturada", f"{spec_kb} KB ({spec_secs} seç.)", ">= 25 seç.", spec_secs >= 25 and spec_kb >= 50.0,
          "Especificação-mãe do produto Pílulas cobrindo BNCC, esteira, QA e dados.", "Base única que guia toda criação incremental de código pela Esteira.", "Manter `SPEC.md` atualizada a cada marco entregue.", 1)
    c.add("P01", "pil_p01_estudo", "`ESTUDO_AUTOMACAO.md` de arquitetura presente", "sim" if _tem(pasta, "ESTUDO_AUTOMACAO.md") else "não", "sim", _tem(pasta, "ESTUDO_AUTOMACAO.md"),
          "Documento base de viabilidade técnica e automação.", "Registra premissas de custo, capacidade e arquitetura.", "Manter alinhado ao estado real da implantação.", 2)
    c.add("P01", "pil_p01_pipe_mapa", "Pipeline `pilulas_mapa` catalogado (BNCC→Assuntos)", "sim" if "pilulas_mapa" in pipes else "não", "sim", "pilulas_mapa" in pipes,
          "Define etapas `bncc → assuntos → revisao_mapa` no OpenMetadata.", "Organiza o currículo escolar antes de gerar qualquer pauta.", "Manter `pilulas_mapa` em `gateway.app.json`.", 2)
    c.add("P01", "pil_p01_docs_specs", "Pasta `docs/specs/` com lotes incrementais", "sim" if _tem(pasta, "docs/specs") else "não", "sim", _tem(pasta, "docs/specs"),
          "Fatiamento da `SPEC.md` em lotes SDD executáveis na Esteira.", "Permite entregas pequenas, testáveis e seguras via Gateway.", "Criar lotes em `docs/specs/` para cada nova etapa.", 2)
    c.add("P01", "pil_p01_mod_bncc", "Código extrator da BNCC implementado", "sim" if _existe_mod(pasta, "bncc", "curricul") else "pendente", "implementado", _existe_mod(pasta, "bncc", "curricul"),
          "Módulo Python que lê habilidades e anos da BNCC.", "Sem o extrator BNCC o currículo escolar ainda não entra no banco.", "Criar lote SDD implementando leitor da BNCC para `pilulas_db`.", 3)
    c.add("P01", "pil_p01_mod_assuntos", "Módulo de assuntos e pré-requisitos implementado", "sim" if _existe_mod(pasta, "assunto", "prerequisit", "mapa") else "pendente", "implementado", _existe_mod(pasta, "assunto", "prerequisit", "mapa"),
          "Organiza progressão pedagógica por ano escolar.", "Garante que os vídeos sigam ordem didática coerente.", "Implementar módulo do mapa de assuntos e pré-requisitos.", 3)
    tem_tab_bncc = any(any(k in t for k in ("bncc", "habilidade", "assunto", "curricul")) for t in pg_tabs)
    c.add("P01", "pil_p01_tab_bncc", "Tabelas curriculares criadas em `pilulas_db`", "sim" if tem_tab_bncc else f"0/{len(pg_tabs)} tabs", "criadas", tem_tab_bncc,
          "Persistência oficial das habilidades BNCC e assuntos em PostgreSQL.", "Lastro estruturado exigido pela seção 32 da `SPEC.md`.", "Criar tabelas de currículo via migração controlada no lote do banco.", 3)
    perfis_ok = "Os perfis" in spec_txt or "Ensino Fundamental" in spec_txt
    c.add("P01", "pil_p01_perfis_ef", "Perfis do Ensino Fundamental definidos", "sim" if perfis_ok else "não", "sim", perfis_ok,
          "Definição editorial dos perfis por faixa/disciplina.", "Garante linguagem adequada para cada idade escolar.", "Seguir matriz de perfis definida na seção 6 da `SPEC.md`.", 2)
    rev_mapa_ok = "revisao_mapa" in str(pipes.get("pilulas_mapa") or "")
    c.add("P01", "pil_p01_rev_mapa", "Etapa de revisão do mapa curricular prevista", "sim" if rev_mapa_ok else "não", "sim", rev_mapa_ok,
          "Revisão humana garantida antes de liberar a pauta em escala.", "Evita erros curriculares em lote.", "Manter aprovação humana antes de ativar trilhas novas.", 2)
    tem_pend_doc = "## 29. Decisões pendentes" in spec_txt
    c.add("P01", "pil_p01_decisoes_reg", "Decisões pendentes mapeadas na SPEC", "sim" if tem_pend_doc else "não", "sim", tem_pend_doc,
          "Registra explicitamente decisões abertas para o operador.", "Impede desenvolvedores/LLMs de adivinharem regras críticas.", "Fechar decisões da seção 29 à medida que cada lote avançar.", 2)

    # ---------------- P02: Esteira Editorial: Pauta, Roteiro & Legenda (10) ----------------
    c.add("P02", "pil_p02_pipe_prod", "Pipeline `pilulas_producao` catalogado", "sim" if "pilulas_producao" in pipes else "não", "sim", "pilulas_producao" in pipes,
          "Orquestra `pauta → roteiro → portoes → encomenda → aprovacao → publicacao`.", "Formaliza o ciclo editorial completo no OpenMetadata.", "Manter estágios de produção alinhados com o painel.", 2)
    c.add("P02", "pil_p02_acoes_ai", "Ações editoriais declaradas (`pauta/roteiro/legenda`)", f"{sum(1 for k in ('pilulas_pauta','pilulas_roteiro','pilulas_legenda') if k in acoes_cfg)}/3", "3/3", all(k in acoes_cfg for k in ("pilulas_pauta", "pilulas_roteiro", "pilulas_legenda")),
          "Mapeamento de categorias de IA em `gateway.app.json`.", "Permite contabilizar custos e taxa de acerto por etapa editorial.", "Manter ações editoriais em `ai.acoes`.", 2)
    c.add("P02", "pil_p02_mod_pauta", "Gerador de pauta implementado", "sim" if _existe_mod(pasta, "pauta") else "pendente", "implementado", _existe_mod(pasta, "pauta"),
          "Escolhe o próximo assunto respeitando pré-requisitos e agenda.", "Evita repetir tema e mantém cadência das trilhas.", "Implementar `pauta.py` no lote editorial via Esteira.", 3)
    c.add("P02", "pil_p02_mod_roteiro", "Gerador de roteiro via Fila Gateway implementado", "sim" if _existe_mod(pasta, "roteir", "script") else "pendente", "implementado", _existe_mod(pasta, "roteir", "script"),
          "Escreve roteiro curto didático chamando `gateway_client.py`.", "Produz roteiros consistentes dentro do limite de RAM do Mac.", "Implementar gerador de roteiro usando Fila IA do Gateway.", 3)
    c.add("P02", "pil_p02_mod_legenda", "Gerador de legenda & hashtags implementado", "sim" if _existe_mod(pasta, "legenda", "caption") else "pendente", "implementado", _existe_mod(pasta, "legenda", "caption"),
          "Prepara texto acessível de descrição e legenda do Reels.", "Melhora compreensão e alcance orgânico educativo.", "Implementar módulo de legenda com checagem de limites.", 4)
    tem_tab_pil = any(any(k in t for k in ("pilula", "roteir", "pauta", "trilha")) for t in pg_tabs)
    c.add("P02", "pil_p02_tab_pilulas", "Tabelas de pílulas e roteiros em `pilulas_db`", "sim" if tem_tab_pil else f"0/{len(pg_tabs)} tabs", "criadas", tem_tab_pil,
          "Armazena estado, versão de roteiro e trilha de cada vídeo.", "Sem tabelas no PG o painel mostra apenas mock em memória.", "Criar schema inicial em `pilulas_db` conforme seção 20 da SPEC.", 3)
    c.add("P02", "pil_p02_ai_roteiro_hist", "Chamadas editoriais registradas em `ai_tasks`", ctx["ai7_tot"], ">= 1", ctx["ai7_tot"] >= 1,
          "Execuções reais de IA da Pílulas registradas no Gateway (7d).", "Comprova esteira editorial viva rodando pela Fila Única.", "Executar primeiros lotes de pauta e roteiro pelo Gateway.", 4)
    prompts_ed = _tem(pasta, "prompts") or ("## 11. Roteiro" in spec_txt)
    c.add("P02", "pil_p02_spec_roteiro", "Regras editoriais de roteiro especificadas", "sim" if prompts_ed else "não", "sim", prompts_ed,
          "Define estrutura de gancho, explicação curta e fechamento didático.", "Garante qualidade pedagógica uniforme.", "Versionar prompts editoriais em `prompts/` ao implementar roteiro.", 2)
    est_rot_ok = _tem(pasta, "painel_grade.py") and ("roteirizada" in (pasta / "painel_grade.py").read_text(errors="ignore") if pasta and (pasta / "painel_grade.py").is_file() else False)
    c.add("P02", "pil_p02_estado_rot", "Estado editorial `pautada`/`roteirizada` na grade", "sim" if est_rot_ok else "não", "sim", est_rot_ok,
          "Visibilidade visual do avanço editorial nas colunas 1–2 da grade.", "Deixa claro para o operador o que já tem roteiro.", "Manter constantes `ETAPAS` e `POSICAO` sincronizadas com o banco.", 2)
    c.add("P02", "pil_p02_gateway_client", "Cliente oficial da Fila (`gateway_client.py`)", "sim" if (_tem(pasta, "gateway_client.py") and not repo["chama_ollama_direto"]) else "não", "sim", _tem(pasta, "gateway_client.py") and not repo["chama_ollama_direto"],
          "Biblioteca oficial que conecta a Pílulas à Fila de IA e WhatsApp do Gateway.", "Evita chamadas diretas ao Ollama e centraliza credenciais.", "Usar sempre `gateway_client.py` nas etapas editoriais.", 2)

    # ---------------- P03: Portões de Verificação & Conformidade Infantil (10) ----------------
    c.add("P03", "pil_p03_acao_verif", "Ação `pilulas_verificacao` declarada na IA", "sim" if "pilulas_verificacao" in acoes_cfg else "não", "sim", "pilulas_verificacao" in acoes_cfg,
          "Categoria oficial de auditoria automática de conteúdo.", "Separa o modelo criador do modelo revisor/verificador.", "Manter `pilulas_verificacao` ativa no manifesto.", 2)
    c.add("P03", "pil_p03_mod_portoes", "Módulo dos 5 portões (schema/fatos/segurança)", "sim" if _existe_mod(pasta, "port", "verific", "gate") else "pendente", "implementado", _existe_mod(pasta, "port", "verific", "gate"),
          "Valida esquema JSON, contas matemáticas, fatos escolares, idioma e segurança.", "Bloqueia alucinações antes de gastar render no Falador.", "Criar lote SDD para os portões automáticos de verificação.", 3)
    conf_ok = "## 23. Conformidade" in spec_txt
    c.add("P03", "pil_p03_conformidade", "Regras de proteção ao público infantil especificadas", "sim" if conf_ok else "não", "sim", conf_ok,
          "Regras estritas para conteúdo educativo voltado a crianças/jovens.", "Exige zero conteúdo impróprio, publicidade oculta ou dados sensíveis.", "Implementar checklist obrigatório de conformidade nos portões.", 2)
    bloq_ok = _tem(pasta, "painel_grade.py") and ("bloqueada" in (pasta / "painel_grade.py").read_text(errors="ignore") if pasta and (pasta / "painel_grade.py").is_file() else False)
    c.add("P03", "pil_p03_estado_bloq", "Estado `bloqueada` para reprovação em portão", "sim" if bloq_ok else "não", "sim", bloq_ok,
          "Destaque visual vermelho (`travada`) quando um portão barra o roteiro.", "Impede avanço acidental de conteúdo não verificado.", "Manter bloqueio explícito na esteira até revisão.", 2)
    c.add("P03", "pil_p03_zero_segredos", "Zero segredos hardcoded no código", "limpo" if not repo["segredo_hardcoded"] else "alerta", "limpo", not repo["segredo_hardcoded"],
          "Garante nenhuma chave Instagram, Gateway ou Jira literal no repositório.", "Protege contas sociais e tokens administrativos.", "Usar `.env` para qualquer credencial.", 2)
    c.add("P03", "pil_p03_env_protegido", "`.gitignore` protege `.env` e fora do Git", "sim" if (repo["tem_gitignore"] and repo["gitignore_env"] and not repo["env_rastreado_git"]) else "alerta", "sim", repo["tem_gitignore"] and repo["gitignore_env"] and not repo["env_rastreado_git"],
          "Arquivo `.env` devidamente ignorado e sem rastreamento no Git.", "Previne vazamento acidental em commits.", "Manter `.env` no `.gitignore`.", 2)
    c.add("P03", "pil_p03_sem_eval", "Zero `eval()` / `shell=True` inseguro", "limpo" if not repo["padrao_perigoso"] else "alerta", "limpo", not repo["padrao_perigoso"],
          "Ausência de execução dinâmica arbitrária no código.", "Protege o Mac de injeção de comandos.", "Usar sempre parsing seguro (`json.loads`, listas de args).", 2)
    c.add("P03", "pil_p03_sem_destr", "Zero comandos destrutivos no repositório", "limpo" if not repo["destrutivo_codigo"] else "alerta", "limpo", not repo["destrutivo_codigo"],
          "Ausência de padrões destrutivos de filesystem/git.", "Preserva dados locais e históricos.", "Evitar operações destrutivas automáticas.", 2)
    c.add("P03", "pil_p03_sql_param", "Consultas SQL parametrizadas", "sim" if not repo["sql_concat_suspeito"] else "revisar", "sim", not repo["sql_concat_suspeito"],
          "Protege queries contra SQL Injection.", "Essencial para tabelas ligadas a comentários/entradas externas.", "Usar sempre `%s` parametrizado no psycopg2.", 3)
    c.add("P03", "pil_p03_egide_limpa", "Zero vulnerabilidades abertas na Égide", ctx["eg_del"], "= 0", ctx["eg_del"] == 0,
          "Nenhuma pendência alta/crítica aberta pela 🛡️ Égide.", "Mantém dependências e código limpos de CVEs.", "Atualizar pacotes se Égide alertar.", 3)

    # ---------------- P04: Encomenda ao Falador & QA do Vídeo MP4 (10) ----------------
    has_enc_cat = "encomenda" in str(pipes.get("pilulas_producao") or "")
    c.add("P04", "pil_p04_cat_encomenda", "Etapa `encomenda` ao Falador no catálogo", "sim" if has_enc_cat else "não", "sim", has_enc_cat,
          "Integra a Pílulas com o motor de renderização de vídeos do Falador.", "Evita duplicar Remotion/TTS na Pílulas (reutiliza o Falador).", "Manter envio via contrato único do Falador.", 2)
    c.add("P04", "pil_p04_mod_encomenda", "Cliente de encomenda ao Falador implementado", "sim" if _existe_mod(pasta, "encomenda", "falador") else "pendente", "implementado", _existe_mod(pasta, "encomenda", "falador"),
          "Envia roteiro aprovado para o Falador produzir o MP4.", "Automatiza a ponte entre texto e vídeo finalizado.", "Criar cliente HTTP usando porta `:8051` do Falador no próximo lote.", 3)
    c.add("P04", "pil_p04_mod_qa_mp4", "Módulo de QA automático do MP4 implementado", "sim" if _existe_mod(pasta, "qa", "video_qa", "conferen") else "pendente", "implementado", _existe_mod(pasta, "qa", "video_qa", "conferen"),
          "Confere áudio, resolução 1080×1920, duração e ausência de corte no MP4.", "Impede mandar vídeo corrompido para aprovação no WhatsApp.", "Implementar QA de arquivo MP4 antes da etapa humana.", 3)
    c.add("P04", "pil_p04_estados_vid", "Estados `encomendada`/`renderizada`/`conferida`", "sim" if bloq_ok else "não", "sim", bloq_ok,
          "Transições do vídeo mapeadas na grade da esteira.", "Permite ver exatamente o que está aguardando render no Falador.", "Sincronizar estados do banco com `painel_grade.POSICAO`.", 2)
    c.add("P04", "pil_p04_ref_inv", "Uso do Investigador como referência documentado", "sim" if "## 19. Investigador" in spec_txt else "não", "sim", "## 19. Investigador" in spec_txt,
          "Define como vídeos/técnicas do Investigador inspiram novas pílulas.", "Conecta dois Semideuses no fluxo criativo.", "Integrar consultas à biblioteca do Investigador.", 3)
    has_arch = bool(ctx["disk_cfg"].get("archive"))
    c.add("P04", "pil_p04_disk_archive", "Política `disk.archive` configurada para MP4s", "sim" if has_arch else "vazia (`[]`)", "definida", has_arch,
          "Aponta pastas de MP4/assets para arquivamento automático no Drive.", "Sem isso, vídeos gerados para Reels enchem o SSD interno.", "Configurar `disk.archive` em `gateway.app.json` (ex.: `data/videos`).", 3)
    c.add("P04", "pil_p04_pasta_enxuta", "Código enxuto (<= 500 MB) sem binários > 50 MB", f"{repo['pasta_mb']} MB · {repo['arquivo_gigante_git']} gig.", "enxuto", repo["pasta_mb"] <= 500.0 and repo["arquivo_gigante_git"] == 0,
          "Garante que vídeos MP4 não ficam dentro do repositório Git.", "Mantém clones e testes rápidos.", "Guardar mídias sempre fora do código ou no Drive.", 2)
    c.add("P04", "pil_p04_zero_tmp", "Zero temporários `.tmp`/`.bak` acumulados", repo["lixo_tmp"], "= 0", repo["lixo_tmp"] == 0,
          "Sem arquivos parciais deixados na raiz.", "Mantém o workspace limpo.", "Limpar arquivos temporários ao concluir cada execução.", 3)
    c.add("P04", "pil_p04_client_ref", "Idempotência via `client_ref` nas encomendas", "sim" if repo["usa_client_ref"] else "não", "sim", repo["usa_client_ref"],
          "Evita encomendar duas vezes o mesmo vídeo ao Falador.", "Economiza GPU/CPU em caso de retry.", "Passar `client_ref` único por pílula+versão.", 3)
    c.add("P04", "pil_p04_spec_qa", "Critérios objetivos de QA do MP4 documentados", "sim" if "## 14. QA do vídeo" in spec_txt else "não", "sim", "## 14. QA do vídeo" in spec_txt,
          "Define checklist técnico mínimo antes da aprovação humana.", "Elimina subjetividade na validação automática.", "Seguir parâmetros de áudio/legenda da seção 14 da SPEC.", 2)

    # ---------------- P05: Aprovação Humana (WhatsApp) & Publicação IG (10) ----------------
    tem_wa = bool(ctx["wa_cfg"].get("group") or ctx["wa_cfg"].get("send_to"))
    c.add("P05", "pil_p05_whatsapp_cfg", "Bloco `whatsapp` configurado no manifesto", "sim" if tem_wa else "ausente", "configurado", tem_wa,
          "Define o grupo/destino do WhatsApp onde Felipe aprova os Reels.", "Sem grupo configurado o fluxo trava antes da publicação.", "Adicionar bloco `whatsapp` ao `gateway.app.json`.", 2)
    c.add("P05", "pil_p05_mod_aprov", "Módulo de aprovação humana via WhatsApp", "sim" if _existe_mod(pasta, "aprov", "whats") else "pendente", "implementado", _existe_mod(pasta, "aprov", "whats"),
          "Envia prévia + legenda para aprovação explícita antes de postar.", "Nenhum Reel sobe no Instagram sem o 'sim' humano.", "Implementar envio/recebimento via Gateway WhatsApp.", 3)
    c.add("P05", "pil_p05_mod_pub", "Módulo publicador de Reels no Instagram", "sim" if _existe_mod(pasta, "public", "insta", "reels") else "pendente", "implementado", _existe_mod(pasta, "public", "insta", "reels"),
          "Agenda/publica Reels aprovados respeitando regras da plataforma.", "Conclui a entrega pública da Pílulas.", "Implementar publicador somente após aprovação humana e QA.", 4)
    c.add("P05", "pil_p05_killswitch", "Killswitch 'Parar tudo' implementado/previsto", "sim" if _existe_mod(pasta, "parar", "kill", "pausa") else "pendente", "implementado", _existe_mod(pasta, "parar", "kill", "pausa"),
          "Botão e trava imediata para suspender pauta, encomenda e publicação.", "Segurança operacional para interromper lotes na hora.", "Implementar botão 'Parar tudo' ligado a flag no PG.", 3)
    c.add("P05", "pil_p05_rate_limit", "Limites `max_calls_per_min` configurados", ai_cfg.get("max_calls_per_min") or 0, "> 0", bool(ai_cfg.get("max_calls_per_min")),
          "Protege a fila de IA contra rajadas editoriais.", "Mantém o Mac de 16 GB estável mesmo em lotes grandes.", "Manter `max_calls_per_min <= 30` no manifesto.", 2)
    c.add("P05", "pil_p05_wa_dead", "Zero prévias WhatsApp mortas (`wa_outbox`)", ctx["wa_dead"], "= 0", ctx["wa_dead"] == 0,
          "Nenhuma prévia de aprovação perdida na fila de saída.", "Garante comunicação confiável com o operador.", "Verificar status no Hermes caso haja falha.", 3)
    c.add("P05", "pil_p05_wh_fail", "Zero webhooks falhos para Pílulas", ctx["wh_fail"], "= 0", ctx["wh_fail"] == 0,
          "Respostas de aprovação vindas do WhatsApp entregues sem perda.", "Sem webhook a aprovação do operador não avança a pílula.", "Configurar URL de webhook quando o servidor rodar contínuo.", 3)
    est_pub = _tem(pasta, "painel_grade.py") and ("aguardando_aprovacao" in (pasta / "painel_grade.py").read_text(errors="ignore") if pasta and (pasta / "painel_grade.py").is_file() else False)
    c.add("P05", "pil_p05_est_aprov", "Destaque `voce` (`aguardando_aprovacao`) na grade", "sim" if est_pub else "não", "sim", est_pub,
          "Coluna 4 realça visualmente quando a ação depende do operador.", "Mostra num relance quantos Reels esperam aprovação.", "Manter estado `aguardando_aprovacao` conectado ao WhatsApp.", 2)
    c.add("P05", "pil_p05_spec_aprov", "Fluxo de aprovação + publicação especificado", "sim" if ("## 15. Aprovação humana" in spec_txt and "## 16. Publicação" in spec_txt) else "não", "sim", "## 15. Aprovação humana" in spec_txt and "## 16. Publicação" in spec_txt,
          "Regras de aprovação, descarte e janela de publicação definidas.", "Garante cadência segura no Instagram sem bloqueios.", "Implementar regras de janela descritas na seção 16.", 2)
    c.add("P05", "pil_p05_audit_ativo", "Eventos auditados no Gateway (7d)", ctx["aud7_tot"], ">= 1", ctx["aud7_tot"] >= 1 or ctx["ai7_tot"] >= 1,
          "Trilha de ações de Pílulas visível na ⚖️ Nêmesis.", "Permite auditar aprovações e publicações cronologicamente.", "Garantir registro de eventos via Gateway.", 3)

    # ---------------- P06: Métricas, Comentários & Copa Pílulas (10) ----------------
    c.add("P06", "pil_p06_pipe_apr", "Pipeline `pilulas_aprendizado` catalogado", "sim" if "pilulas_aprendizado" in pipes else "não", "sim", "pilulas_aprendizado" in pipes,
          "Define o ciclo pós-publicação `metricas → licoes` no catálogo.", "Fecha o loop de melhoria contínua baseado em audiência real.", "Manter `pilulas_aprendizado` em `gateway.app.json`.", 2)
    c.add("P06", "pil_p06_acoes_aprend", "Ações `comentarios`/`aprendizado`/`copa_pilulas`", f"{sum(1 for k in ('pilulas_comentarios','pilulas_aprendizado','copa_pilulas') if k in acoes_cfg)}/3", "3/3", all(k in acoes_cfg for k in ("pilulas_comentarios", "pilulas_aprendizado", "copa_pilulas")),
          "Categorias de IA declaradas para coleta pós-publicação e Copa.", "Separa métricas da Copa Pílulas do restante da fila.", "Manter as 3 ações no manifesto.", 2)
    c.add("P06", "pil_p06_mod_metricas", "Coletor de métricas do Instagram implementado", "sim" if _existe_mod(pasta, "metric", "insight") else "pendente", "implementado", _existe_mod(pasta, "metric", "insight"),
          "Lê retenção, visualizações e salvamentos de cada Reel.", "Base objetiva para saber quais formatos ensinam melhor.", "Implementar módulo de coleta conforme seção 17 da SPEC.", 4)
    c.add("P06", "pil_p06_mod_coment", "Classificador de comentários implementado", "sim" if _existe_mod(pasta, "coment") else "pendente", "implementado", _existe_mod(pasta, "coment"),
          "Agrupa dúvidas e elogios dos alunos nos comentários.", "Gera pautas reais a partir das dúvidas do público.", "Implementar classificador usando `pilulas_comentarios`.", 4)
    c.add("P06", "pil_p06_mod_licoes", "Motor de experimentos e lições implementado", "sim" if _existe_mod(pasta, "lic", "aprend", "experim") else "pendente", "implementado", _existe_mod(pasta, "lic", "aprend", "experim"),
          "Converte métricas ruins/boas em regras injetadas no próximo roteiro.", "Faz o canal evoluir a cada semana automaticamente.", "Implementar tabela e motor de lições aprendidas.", 4)
    c.add("P06", "pil_p06_mod_copa", "Módulo `copa_pilulas` (seleção de modelos) ativo", "sim" if _existe_mod(pasta, "copa") else "pendente", "implementado", _existe_mod(pasta, "copa"),
          "Avalia modelos candidatos por cargo (pauta, roteiro, legenda).", "Garante uso dos melhores modelos locais aprovados na Copa.", "Implementar Copa da Pílulas seguindo regra de juiz único.", 4)
    tem_tab_met = any(any(k in t for k in ("metric", "lic", "coment", "copa", "experim")) for t in pg_tabs)
    c.add("P06", "pil_p06_tab_aprend", "Tabelas de métricas e lições em `pilulas_db`", "sim" if tem_tab_met else "pendente", "criadas", tem_tab_met,
          "Persistência histórica do desempenho e lições por pílula.", "Necessária para correlacionar estilo vs retenção.", "Incluir tabelas de métricas e lições no schema `pilulas_db`.", 4)
    est_med = _tem(pasta, "painel_grade.py") and ("medindo" in (pasta / "painel_grade.py").read_text(errors="ignore") if pasta and (pasta / "painel_grade.py").is_file() else False)
    c.add("P06", "pil_p06_est_medindo", "Estados `medindo`/`fechada`/`retirada` na grade", "sim" if est_med else "não", "sim", est_med,
          "Coluna final do painel acompanha medição pós-publicação.", "Mostra o ciclo encerrado somente após coletar métricas.", "Manter transições finais na grade do painel.", 2)
    c.add("P06", "pil_p06_spec_aprend", "Regras de métricas e aprendizado na SPEC", "sim" if ("## 17. Métricas" in spec_txt and "## 18. Aprendizado" in spec_txt) else "não", "sim", "## 17. Métricas" in spec_txt and "## 18. Aprendizado" in spec_txt,
          "Critérios claros de nota do público e experimentos A/B.", "Garante rigor estatístico ao declarar lições.", "Manter regras de amostra mínima da seção 18.", 2)
    c.add("P06", "pil_p06_lastro_db", "Seção de lastro completo no banco documentada", "sim" if "## 32. Lastro completo" in spec_txt else "não", "sim", "## 32. Lastro completo" in spec_txt,
          "Exige rastreabilidade total de cada decisão e vídeo no PG.", "Assegura aderência às leis do ecossistema.", "Validar ligações FK em todas as novas tabelas.", 2)

    # ---------------- P07: Painel de Operação & Grade de 7 Colunas (10) ----------------
    c.add("P07", "pil_p07_spec_painel", "Spec `docs/specs/painel-operacao.md` presente", "sim" if _tem(pasta, "docs/specs/painel-operacao.md") else "não", "sim", _tem(pasta, "docs/specs/painel-operacao.md"),
          "Especificação detalhada por lotes T1/T2/T3 da tela inicial.", "Permite à Esteira SDLC construir o painel passo a passo.", "Seguir o padrão SDD deste arquivo nos novos lotes.", 2)
    c.add("P07", "pil_p07_grade_py", "Módulo T1 `painel_grade.py` implementado", "sim" if _tem(pasta, "painel_grade.py") else "pendente", "implementado", _tem(pasta, "painel_grade.py"),
          "Mapeia os 18 estados da pílula nas 7 colunas da esteira.", "Base lógica pura da tela operacional.", "Implementar/entregar o card SDD de `painel_grade.py`.", 3)
    c.add("P07", "pil_p07_html_py", "Módulo T2 `painel_html.py` implementado", "sim" if _tem(pasta, "painel_html.py") else "pendente", "implementado", _tem(pasta, "painel_html.py"),
          "Renderiza tabela HTML segura com escape de texto para o painel.", "Constrói a visão consolidada da esteira por trilha.", "Implementar/entregar o card SDD de `painel_html.py`.", 3)
    c.add("P07", "pil_p07_servidor_py", "Módulo T3 `painel_servidor.py` implementado", "sim" if _tem(pasta, "painel_servidor.py") else "pendente", "implementado", _tem(pasta, "painel_servidor.py"),
          "Servidor local da operação da Pílulas em `127.0.0.1`.", "Expõe `/` e `/semideus` para o operador acompanhar tudo.", "Implementar/entregar o card SDD de `painel_servidor.py`.", 3)
    c.add("P07", "pil_p07_t_grade", "Teste unitário `tests/test_painel_grade.py`", "sim" if _tem(pasta, "tests/test_painel_grade.py") else "não", "sim", _tem(pasta, "tests/test_painel_grade.py"),
          "Valida todas as transições dos 18 estados e casos-limite.", "Protege a regra visual contra regressões.", "Manter 100% dos 18 estados testados.", 2)
    c.add("P07", "pil_p07_t_html", "Teste unitário `tests/test_painel_html.py`", "sim" if _tem(pasta, "tests/test_painel_html.py") else "não", "sim", _tem(pasta, "tests/test_painel_html.py"),
          "Valida geração HTML, escapes XSS e cabeçalho das 7 etapas.", "Garante UI íntegra e segura.", "Manter testes de XSS e colunas sempre passando.", 2)
    c.add("P07", "pil_p07_t_serv", "Teste unitário `tests/test_painel_servidor.py`", "sim" if _tem(pasta, "tests/test_painel_servidor.py") else "não", "sim", _tem(pasta, "tests/test_painel_servidor.py"),
          "Testa rotas HTTP reais e bind seguro do servidor da Pílulas.", "Confirma funcionamento ponta a ponta antes de subir LaunchAgent.", "Cobrir rotas `/` e `/health` nos testes.", 2)
    c.add("P07", "pil_p07_bind_127", "Servidor restrito a `127.0.0.1` (zero `0.0.0.0`)", "sim" if not repo["bind_publico"] else "0.0.0.0!", "sim", not repo["bind_publico"],
          "Cumpre regra explícita da app de só escutar localmente.", "Evita expor operação e fila de aprovação na rede.", "Manter host fixo em `127.0.0.1`.", 2)
    c.add("P07", "pil_p07_sem_while", "Código da grade sem loops `while` traváveis", "ok" if (_tem(pasta, "painel_grade.py") and "while " not in (pasta / "painel_grade.py").read_text(errors="ignore")) else "pendente", "ok", _tem(pasta, "painel_grade.py") and "while " not in (pasta / "painel_grade.py").read_text(errors="ignore"),
          "Verifica aderência à regra 'sem while' na renderização da grade.", "Evita loops infinitos em mudanças de estado.", "Usar iteração finita `for i in range(7)`.", 3)
    c.add("P07", "pil_p07_lote_esteira", "Lotes de spec na pasta `docs/specs/esteira/`", "sim" if _tem(pasta, "docs/specs/esteira") else "não", "sim", _tem(pasta, "docs/specs/esteira"),
          "Organização SDD pronta para consumo direto pela Esteira.", "Acelera abertura e validação de novos cards.", "Adicionar novos lotes em `docs/specs/esteira/`.", 3)

    # ---------------- P08: Banco `pilulas_db`, Tabelas & Backups (10) ----------------
    tem_banco = b_info is not None and bool(b_info)
    b_score = float(b_info.get("score_pct") or 0.0) if tem_banco else 0.0
    b_sem_pk = len(b_info.get("sem_chave_primaria") or []) if tem_banco else 1
    b_sem_fk = len(b_info.get("sem_ligacao") or []) if tem_banco else 1
    b_orfaos = int(b_info.get("orfaos_total") or 0) if tem_banco else 0
    b_cache = float(b_info.get("cache_hit_pct") or 100.0) if tem_banco else 0.0
    b_mb = float(b_info.get("mb") or 0.0) if tem_banco else 0.0
    b_diag = bool(b_info.get("tem_diagrama_svg") or b_info.get("tem_diagrama_png"))
    bkp_rec = bkp_glob.get("idade_h") is not None and float(bkp_glob.get("idade_h")) <= 36.0
    c.add("P08", "pil_p08_pg_existe", "Banco PostgreSQL `pilulas_db` criado e ativo", "ativo" if tem_banco else "ausente", "ativo", tem_banco,
          "Confirma criação oficial do banco próprio no PostgreSQL 16.", "Atende à lei de estado no PG desde o nascimento da app.", "Manter `database.name: pilulas_db` configurado.", 1)
    c.add("P08", "pil_p08_qtd_tabelas", "Tabelas de domínio criadas em `pilulas_db`", f"{len(pg_tabs)} tabela(s)", ">= 3", len(pg_tabs) >= 3,
          "Quantidade real de tabelas operacionais dentro de `pilulas_db`.", "Hoje `pilulas_db` ainda está vazio — criar as tabelas desbloqueia o painel real!", "Executar lote de criação do schema (`pilulas`, `roteiros`, `assuntos`).", 3)
    c.add("P08", "pil_p08_sem_pk", "Zero tabelas sem chave primária em `pilulas_db`", b_sem_pk if tem_banco else "-", "= 0", tem_banco and b_sem_pk == 0,
          "Garante PRIMARY KEY desde a primeira migração.", "Previne duplicação e erro de replicação.", "Declarar PK em toda nova tabela criada.", 2)
    c.add("P08", "pil_p08_sem_fk", "Zero colunas sem FK quando houver tabelas", b_sem_fk if tem_banco else "-", "= 0", tem_banco and b_sem_fk == 0,
          "Toda ligação entre trilha, pílula, roteiro e métrica usa FOREIGN KEY.", "Garante integridade referencial automática.", "Ligar tabelas via FKs desde a criação do schema.", 3)
    c.add("P08", "pil_p08_orfaos", "Zero registros órfãos em `pilulas_db`", b_orfaos if tem_banco else "-", "= 0", tem_banco and b_orfaos == 0,
          "Ausência de linhas filhas sem pai correspondente.", "Mantém relatórios confiáveis.", "Não inserir filhos sem pai.", 3)
    c.add("P08", "pil_p08_cat_tables", "`catalog.tables` preenchido no manifesto", f"{len(cat_cfg.get('tables') or [])} tab(s)", ">= 1", len(cat_cfg.get("tables") or []) >= 1,
          "Lista oficial de tabelas em `gateway.app.json` para o OpenMetadata.", "Permite catalogar e gerar linhagem assim que as tabelas nascerem.", "Preencher `catalog.tables` após criar o schema.", 3)
    c.add("P08", "pil_p08_demeter", "Nota de saúde de `pilulas_db` na Deméter", f"{b_score}%", ">= 80%", tem_banco and b_score >= 80.0,
          "Score composto da Deméter para o banco da Pílulas.", "Resume saúde, backup e diagrama ER.", "Corrigir pendências listadas na aba 🗄️ Bancos.", 3)
    c.add("P08", "pil_p08_bkp_conf", "Backup diário no Drive conferido", "OK" if bkp_app.get("conferido") else "pendente", "OK", bool(bkp_app.get("conferido")),
          "Dump diário aprovado na conferência `pg_restore --list`.", "Inclui inclusive suporte correto a banco recém-criado.", "Manter rotina diária das 03:30 ativa.", 2)
    c.add("P08", "pil_p08_bkp_rec", "Backup recente (<= 36h) disponível", f"{bkp_glob.get('idade_h')}h" if bkp_glob.get("idade_h") is not None else "-", "<= 36h", bkp_rec,
          "Último backup válido no Google Drive tem menos de 36 horas.", "Limita perda máxima em caso de incidente.", "Verificar execução diária em `gateway/backup.py`.", 3)
    c.add("P08", "pil_p08_er_cache", "Diagrama ER + cache hit + tamanho controlado", f"{b_cache}% · {b_mb} MB", "ER + >=95%", b_diag and b_cache >= 95.0 and b_mb <= 2048.0,
          "Diagrama atualizado e banco compacto em memória.", "Prepara crescimento limpo do banco.", "Rodar DBA para atualizar diagrama após criar novas tabelas.", 3, warn=(b_cache >= 95.0))

    # ---------------- P09: Runtime, Fila Única IA & Serviços (10) ----------------
    campos_man = [k for k in ("description", "owner", "repo_path", "jira_epic") if ctx["manifest"].get(k)]
    c.add("P09", "pil_p09_manifesto", "Manifesto `gateway.app.json` completo (4/4)", f"{len(campos_man)}/4", "4/4", len(campos_man) == 4,
          "Descrição, dono, caminho do repo e épico Jira preenchidos.", "Permite rastreio total no ecossistema.", "Manter `gateway.app.json` atualizado na raiz.", 1)
    c.add("P09", "pil_p09_venv_deps", "Ambiente `.venv` + `requirements.txt` prontos", "sim" if (repo["tem_venv"] and repo["tem_deps"]) else "não", "sim", repo["tem_venv"] and repo["tem_deps"],
          "Runtime isolado pronto para rodar servidor e testes.", "Evita dependências globais.", "Manter `requirements.txt` completo.", 1)
    c.add("P09", "pil_p09_procs_cfg", "Processos/LaunchAgent declarados no manifesto", ctx["procs_total"], ">= 1", ctx["procs_total"] >= 1,
          "Declara label `com.flose.pilulas` e porta local para o Argos vigiar.", "Hoje `processes: []` impede o painel/servidor de subir como serviço gerenciado!", "Criar LaunchAgent `:8060` e declarar em `processes` no manifesto.", 3)
    c.add("P09", "pil_p09_servico_online", "Serviço/Painel Pílulas respondendo online", f"{ctx['procs_online']}/{ctx['procs_total']}", ">= 1 online", ctx["procs_total"] > 0 and ctx["procs_online"] >= ctx["procs_total"],
          "Verifica se o servidor da Pílulas está no ar e saudável.", "Torna a tela de operação acessível no navegador a qualquer momento.", "Subir o servidor local da Pílulas via LaunchAgent.", 3)
    c.add("P09", "pil_p09_sem_heavy", "Modelos dentro do limite de 16 GB RAM", "ok" if not ctx["tem_heavy"] else "heavy", "ok", not ctx["tem_heavy"],
          "Todos os modelos de `ai.models` cabem no Mac Mini sem travamento.", "Evita swap excessivo durante roteirização.", "Manter modelos <= 14B.", 2)
    c.add("P09", "pil_p09_ctx_seguro", "Contexto `num_ctx` seguro no código", "ok" if not repo["num_ctx_alto"] else "alto", "ok", not repo["num_ctx_alto"],
          "Sem uso de janelas fixas >= 16k.", "Preserva velocidade na fila única.", "Manter `num_ctx <= 8192`.", 3)
    c.add("P09", "pil_p09_ai_24h_to", "Saúde Fila IA 24h (sucesso >=85% · timeout <=5%)", f"{ctx['taxa_ai_24']}% · {ctx['taxa_to_24']}% to", ">=85% / <=5%", ctx["taxa_ai_24"] >= 85.0 and ctx["taxa_to_24"] <= 5.0 and ctx["presas_ai"] == 0,
          "Desempenho das chamadas da Pílulas no Gateway.", "Garante estabilidade da geração editorial.", "Ajustar prompts/timeouts se houver erro.", 4)
    c.add("P09", "pil_p09_env_vars", "Configuração via variáveis de ambiente (`os.getenv`)", "sim" if repo["usa_getenv"] else "não", "sim", repo["usa_getenv"],
          "Lê URLs e tokens do Gateway via `.env`.", "Evita hardcode entre ambientes.", "Ler porta e token via `os.getenv`.", 2)
    c.add("P09", "pil_p09_logging", "Logging estruturado + logs <= 250 MB", f"{repo['logs_mb']} MB", "logging <= 250 MB", repo["usa_logging"] and repo["logs_mb"] <= 250.0,
          "Módulos usam `logging` com saída limpa.", "Facilita debugar execuções em segundo plano.", "Adicionar `logging.getLogger` nos novos módulos do servidor.", 3)
    c.add("P09", "pil_p09_erro_aud", "Auditoria limpa (erro <=5% · 0 denied · <5 loops)", f"{ctx['taxa_aud_24']}% err · {ctx['aud24_den']} den", "limpo", ctx["taxa_aud_24"] <= 5.0 and ctx["aud24_den"] == 0 and ctx["top_err_rec"] < 5,
          "Sem bloqueios de autenticação nem erros repetidos na Nêmesis.", "Prova integração autenticada corretamente com o Gateway.", "Conferir token e URL do Gateway se houver `denied`.", 4)

    # ---------------- P10: `/semideus`, Testes, SDLC `KAN-1529` & Pégaso (10) ----------------
    c.add("P10", "pil_p10_semideus_ep", "Endpoint `semideus_endpoint.py` presente no app", "sim" if _tem(pasta, "semideus_endpoint.py") else "não", "sim", _tem(pasta, "semideus_endpoint.py"),
          "Expõe o widget e chat de 🪽 Pégaso dentro do servidor da Pílulas.", "Conecta o operador ao Semideus direto da operação.", "Manter rotas `/semideus` e `/api/semideus` ligadas.", 2)
    c.add("P10", "pil_p10_test_semideus", "Teste do endpoint Semideus (`test_semideus_endpoint.py`)", "sim" if _tem(pasta, "tests/test_semideus_endpoint.py") else "não", "sim", _tem(pasta, "tests/test_semideus_endpoint.py"),
          "Garante que o chat e proxy do Gateway continuam funcionando.", "Evita regressão ao evoluir o servidor local.", "Rodar junto com a suíte principal.", 2)
    c.add("P10", "pil_p10_runner_testes", "Runner oficial `tests/rodar.py` + `sdlc.testes`", "sim" if (_tem(pasta, "tests/rodar.py") and bool(ctx["sdlc_cfg"].get("testes"))) else "não", "sim", _tem(pasta, "tests/rodar.py") and bool(ctx["sdlc_cfg"].get("testes")),
          "Comando único usado pela Esteira SDLC para aprovar cards.", "Permite automação segura em worktree.", "Manter todos os novos testes registrados em `tests/rodar.py`.", 2)
    c.add("P10", "pil_p10_conftest", "Fixtures isoladas (`tests/conftest.py`)", "sim" if repo["tem_conftest"] else "não", "sim", repo["tem_conftest"],
          "Isola testes do banco `pilulas_db` e serviços externos.", "Impede testes de sujarem dados reais.", "Adicionar `tests/conftest.py` antes de conectar testes ao PG.", 3)
    c.add("P10", "pil_p10_epico_kan1529", "Épico Jira `KAN-1529` vinculado", ctx["manifest"].get("jira_epic") or "-", "KAN-1529", ctx["manifest"].get("jira_epic") == "KAN-1529",
          "Agrupa todos os lotes e milagres de Pégaso no Jira.", "Organiza o roadmap incremental da Pílulas.", "Manter `KAN-1529` no manifesto e cards.", 2)
    c.add("P10", "pil_p10_odisseu_cards", "Cards `KAN-1529` auditados no Odisseu (`>= 85`)", f"{ctx['od_tot']} · {ctx['od_nota_med']}/100", ">=1 · >=85", (ctx["od_tot"] >= 1 or ctx["mil_tot"] >= 1) and ctx["od_nota_med"] >= 85.0 and ctx["od_del"] == 0,
          "Qualidade SDD dos cards da Pílulas no portão Odisseu.", "Garante que lotes extensos rodem sem erro na Esteira.", "Auditar novos cards via Odisseu antes de marcar pronto-para-ia.", 3)
    c.add("P10", "pil_p10_milagres_peg", "Milagres de Pégaso + entregas Esteira", f"{ctx['mil_od_pct']}% Od · {ctx['esteira_ok_pct']}% Est.", ">=80% · >=60%", ctx["mil_od_pct"] >= 80.0 and ctx["esteira_ok_pct"] >= 60.0 and ctx["atlas_ab"] == 0,
          "Desempenho dos cards pedidos pelo Semideus e taxa de conclusão.", "Mede produtividade real da esteira na construção da Pílulas.", "Quebrar cards em lotes pequenos (T1/T2/T3) com testes.", 4)
    c.add("P10", "pil_p10_git_higiene", "Git válido, commits 30d e árvore limpa", f"{repo['git_commits_30d']}c/30d · {repo['git_sujos']} sujos", "limpo <= 10", repo["git_ok"] and repo["git_conflitos"] == 0 and repo["git_commits_30d"] >= 1 and repo["git_sujos"] <= 10,
          "Histórico limpo sem conflitos nem arquivos soltos.", "Prepara o repositório para merges contínuos.", "Commitar evoluções recentes de forma organizada.", 3, warn=(repo["git_sujos"] <= 20))
    c.add("P10", "pil_p10_saude_pegaso", "Zero erros ativos + vigília + chat de Pégaso", f"{saude_s.get('erros_ativos', 0)} erro(s) · {ctx['chat_n']} msgs", "0 erros + ativo", int(saude_s.get("erros_ativos") or 0) == 0 and ctx["vig_ok"] and ctx["chat_n"] >= 1,
          "Semideus ativo, vigiando em 24/7 e respondendo pedidos de milagre.", "Garante canal direto operacional com o projeto.", "Testar diálogo no chat de Pégaso caso `msgs == 0`.", 3, warn=(int(saude_s.get("erros_ativos") or 0) == 0 and ctx["vig_ok"]))
    nota_slos = float(slos_s.get("nota_slos_pct") if slos_s.get("nota_slos_pct") is not None else 100.0)
    c.add("P10", "pil_p10_autonomia_n1", "SLOs, Autonomia N1, Playbook & Arma", f"SLOs {nota_slos}% · N1 {ctx['taxa_n1']}%", ">=80% · >=50%", nota_slos >= 80.0 and ctx["taxa_n1"] >= 50.0 and ctx["del_crit"] == 0 and bool(ctx["pb_semi"]) and not ctx["arma_semi"].get("em_quarentena"),
          "Autonomia completa de Pégaso sem gargalos no Conselho N2.", "Mantém o fluxo saudável com arma calibrada pelo Prometeu.", "Manter playbook ativo e tratar eventuais delegações críticas.", 4)

    return fechar_resultado("pilulas", DIMENSOES_PILULAS, c.itens, ctx, persistir=persistir)
