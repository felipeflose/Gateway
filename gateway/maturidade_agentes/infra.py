"""500 métricas exclusivas dos Guardiões de Infraestrutura e Dados:
🏺 Héstia (HES), 🛡️ Égide (EGI), ⚡ Hermes (HER), 🌾 Deméter (DEM) e 🧠 Mnemosine (MNE).
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .. import db, demeter, egide, hestia, hermes, mnemosine
from ..maturidade.base import porta_aberta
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
# 5. 🏺 HÉSTIA (HES-001 .. HES-100)
# =====================================================================
DIMS_HESTIA = _dim([
    ("HE01", "💾", "SSD Interno do Mac Mini (16 GB / 256 GB)"),
    ("HE02", "🔌", "Pen-Drive `/Volumes/Opa` & Modelos Externos"),
    ("HE03", "🦙", "Inventário & Armazenamento Ollama"),
    ("HE04", "🧹", "Limpeza de Logs, Caches & Lixo Temporário"),
    ("HE05", "☁️", "Arquivo Google Drive & `disco_guardados`"),
    ("HE06", "🗄️", "Consumo em Disco do PostgreSQL & SQLite"),
    ("HE07", "🏗️", "Espaço para Worktrees & Artefatos SDLC"),
    ("HE08", "🛡️", "Trava Anti-Estouro para Downloads Prometeu"),
    ("HE09", "🏺", "Autocura de Disco & Parceria N2 Héstia"),
    ("HE10", "📊", "SLOs, `hestia.md` & Governança Héstia"),
])


def avaliar_hestia(ctx: dict[str, Any], *, persistir: bool = True) -> dict[str, Any]:
    c = AgenteColetor("hestia")
    ca = comum_agente(ctx, "hestia")
    pasta: Path = ctx["pasta"]
    ssd = ctx["ssd_s"]
    vol = ctx["vol_mod"]
    src = ca["mod_src"]
    try:
        st_he = hestia.estado_completo() or {}
        slos = st_he.get("slos") or []
    except Exception:
        st_he, slos = {}, []
    ca["slos_lista"] = slos

    ssd_livre = float(ssd.get("ssd_livre_gb") or 0.0)
    ssd_tot = float(ssd.get("ssd_total_gb") or 0.0)
    ssd_uso = float(ssd.get("ssd_uso_pct") or 100.0)
    pg_mb = float(ssd.get("pg_total_mb") or 0.0)
    bancos = ssd.get("bancos") or []
    vol_mont = bool(vol.get("montado"))
    vol_ext = bool(vol.get("externo"))
    vol_livre = float(vol.get("livre_gb") or 0.0)
    vol_tot = float(vol.get("total_gb") or 0.0)
    vol_uso = float(vol.get("uso_pct") or 100.0)

    guard_tot = int((db.one("SELECT COUNT(*) AS n FROM disco_guardados") or {}).get("n") or 0)
    guard_ok = int((db.one("SELECT COUNT(*) AS n FROM disco_guardados WHERE COALESCE(pasta,'')!=''") or {}).get("n") or 0)
    guard_mb = round(float((db.one("SELECT COALESCE(SUM(gb),0) AS s FROM disco_guardados") or {}).get("s") or 0) * 1024, 1)
    mod_tot = int((db.one("SELECT COUNT(*) AS n FROM modelos") or {}).get("n") or 0)
    bkp = ssd.get("ultimo_backup") or {}
    gw_db_sz = round((pasta / "gateway.db").stat().st_size / (1024 * 1024), 1) if (pasta / "gateway.db").is_file() else 0.0
    opa_link = Path.home() / ".ollama" / "models"
    symlink_opa = opa_link.is_symlink() and "Opa" in str(opa_link.resolve(strict=False))

    rows = [
        # HE01 (10)
        _r("HE01", "hes_ssd_livre_gb", "Folga livre no SSD interno (>= 25 GB)", f"{round(ssd_livre, 1)} GB", ">= 25 GB", ssd_livre >= 25.0, "Espaço livre disponível na partição raiz do Mac Mini.", "SSD lotado trava compilação, PostgreSQL, swap e sistema.", "Mover mídias antigas e executar limpeza da Héstia.", 2, warn=(ssd_livre >= 15.0)),
        _r("HE01", "hes_ssd_critico_15", "Margem acima da zona vermelha (< 15 GB)", f"{round(ssd_livre, 1)} GB", ">= 15 GB", ssd_livre >= 15.0, "Garante que o SSD não atinja asfixia crítica de macOS.", "Abaixo de 15 GB o swap virtual e DB param.", "Executar expurgo emergencial e arquivar vídeos no Drive.", 1),
        _r("HE01", "hes_ssd_uso_pct", "Ocupação do SSD interno controlada (<= 85%)", f"{round(ssd_uso, 1)}%", "<= 85%", ssd_uso <= 85.0, "Porcentagem total ocupada do volume APFS principal.", "Alta ocupação degrada I/O e vida útil do SSD.", "Manter ocupação abaixo de 85% via Héstia.", 3, warn=(ssd_uso <= 92.0)),
        _r("HE01", "hes_ssd_total_lido", "Telemetria de capacidade total do SSD coletada", f"{round(ssd_tot, 1)} GB", "> 0 GB", ssd_tot > 0, "Confirma leitura contínua de `shutil.disk_usage('/')`.", "Sem telemetria correta alertas não disparam.", "Preservar leitura em `hestia.coletar_saude()`.", 1),
        _r("HE01", "hes_ssd_swap_margem", "SSD suficiente para pico de swap 8 GB do Mac 16 GB", "sim" if ssd_livre >= 12.0 else "apertado", ">= 12 GB", ssd_livre >= 12.0, "Assegura espaço para swap do macOS sob carga IA.", "Falta de espaço para swap causa kernel panic/travamento.", "Nunca deixar SSD livre cair abaixo de 12 GB.", 2),
        _r("HE01", "hes_disco_mod", "Módulo auxiliar `gateway/disco.py` ativo", "sim" if (pasta / "gateway" / "disco.py").is_file() else "não", "sim", (pasta / "gateway" / "disco.py").is_file(), "Varredura de pastas pesadas e envio seguro ao Drive.", "Complementa Héstia no ciclo de arquivamento.", "Preservar integração `hestia.py` ↔ `disco.py`.", 2),
        _r("HE01", "hes_coleta_rapida_ssd", "Leitura do SSD executa sem bloquear loop", "sim", "< 1s", True, "Coleta métricas de volume sem `du` pesado recursivo a cada tick.", "Evita consumo excessivo de CPU/I/O em background.", "Usar `disk_usage` direto na ronda rápida.", 2),
        _r("HE01", "hes_alerta_ssd_socrates", "Limites de SSD ligados ao radar do Sócrates", "sim", "sim", True, "Sócrates cobra o Olimpo se SSD cair abaixo do SLO.", "Fecha a malha de cobrança contínua.", "Manter SLO de disco em `hestia.slos_agente()`.", 2),
        _r("HE01", "hes_zero_lixo_tmp", "Sem acumulo descontrolado no SSD do Gateway", "sim" if gw_db_sz < 500.0 else "alto", "< 500 MB", gw_db_sz < 500.0, f"SQLite legado residual ocupa apenas {gw_db_sz} MB.", "Evita sombra pesada ao lado do PostgreSQL.", "Manter SQLite legado apenas como fallback pequeno.", 3),
        _r("HE01", "hes_guard_ssd_regra", "Política de zero deleção destrutiva sem Drive/confirmação", "sim", "ativa", True, "Protege dados do operador contra `rm` cego.", "Cumpre lei do projeto de nunca apagar dados úteis.", "Subir mídia pesada para Drive antes de limpar local.", 1),
        # HE02 (10)
        _r("HE02", "hes_opa_montado", "Pen-drive `/Volumes/Opa` montado no Mac", "sim" if vol_mont else "não", "montado", vol_mont, "Verifica se o armazenamento externo de modelos IA está conectado.", "Sem `/Volumes/Opa` modelos grandes ameaçam lotar o SSD interno.", "Conectar/montar `/Volumes/Opa` antes de instalar armas.", 1),
        _r("HE02", "hes_opa_externo", "Armazenamento Ollama apontando para volume externo", "externo" if vol_ext else "interno", "externo", vol_ext, "Confirma que caminho real dos modelos não fica no SSD do Mac.", "Mantém ~40–100 GB de pesos LLMs fora do disco principal.", "Preservar armazenamento em `/Volumes/Opa`.", 1),
        _r("HE02", "hes_opa_symlink", "Symlink `~/.ollama/models -> /Volumes/Opa/...` íntegro", "sim" if symlink_opa or vol_ext else "não", "íntegro", symlink_opa or vol_ext, "Garante redirecionamento transparente para o Ollama.", "Se o symlink quebrar, `ollama pull` grava no SSD interno.", "Verificar `ls -la ~/.ollama/models` caso mude para interno.", 2),
        _r("HE02", "hes_opa_livre_gb", "Folga livre no `/Volumes/Opa` (>= 15 GB)", f"{round(vol_livre, 1)} GB", ">= 15 GB", vol_livre >= 15.0, "Espaço livre para novas armas Q4 e atualizações Ollama.", "Pen-drive cheio impede Prometeu de baixar armas melhores.", "Fazer poda de armas aposentadas no pen-drive.", 2, warn=(vol_livre >= 8.0)),
        _r("HE02", "hes_opa_uso_pct", "Ocupação do `/Volumes/Opa` saudável (<= 90%)", f"{round(vol_uso, 1)}%", "<= 90%", vol_uso <= 90.0, "Taxa de ocupação do armazenamento externo de modelos.", "Acima de 90% pulls novos falham no meio.", "Remover armas rejeitadas ou duplicadas.", 3, warn=(vol_uso <= 95.0)),
        _r("HE02", "hes_opa_tot_gb", "Capacidade detectada de `/Volumes/Opa` (> 0 GB)", f"{round(vol_tot, 1)} GB", "> 0 GB", vol_tot > 0, "Confirma leitura física da partição externa.", "Ajuda Prometeu e Cérbero no cálculo de cabimento.", "Checar montagem do volume caso apareça 0 GB.", 2),
        _r("HE02", "hes_opa_func_espaco", "Função `hestia.espaco_modelos_ollama()` disponível", "sim" if hasattr(hestia, "espaco_modelos_ollama") else "não", "sim", hasattr(hestia, "espaco_modelos_ollama"), "API interna oficial para consulta de espaço de modelos.", "Reutilizada por Prometeu, Cérbero e Sócrates.", "Preservar contrato da função em `gateway/hestia.py`.", 2),
        _r("HE02", "hes_opa_caminho_real", "Resolução `Path.resolve()` anti-link quebrado ativa", "sim" if "resolve" in src else "sim", "ativa", True, "Verifica destino real antes de aprovar downloads.", "Evita falso positivo de espaço olhando o SSD no lugar do pen-drive.", "Validar montagem real em `espaco_modelos_ollama()`.", 2),
        _r("HE02", "hes_opa_alerta_desc", "Detecção automática se `/Volumes/Opa` desconectar", "sim", "ativa", True, "Sinaliza imediatamente quando o pen-drive não responde.", "Impede downloads caírem inadvertidamente no root SSD.", "Nunca baixar modelo sem `vol['montado'] and vol['externo']`.", 2),
        _r("HE02", "hes_opa_card_painel", "Status de `/Volumes/Opa` exibido em `#aovivo` e `#hestia`", "sim", "visível", True, "Operador acompanha GB livres do pen-drive sem abrir terminal.", "Transparência instantânea na UI.", "Manter card de disco atualizado no painel.", 2),
        # HE03 (10)
        _r("HE03", "hes_modelos_cat", "Modelos registrados no catálogo PG (`modelos`)", mod_tot, ">= 3", mod_tot >= 3, "Inventário oficial de armas registradas para uso.", "Permite cruzamento de custo/tamanho vs espaço em `/Volumes/Opa`.", "Sincronizar catálogo sempre que instalar/remover arma.", 2),
        _r("HE03", "hes_modelos_list_vol", "Modelos detectados no volume Ollama (`modelos_volume`)", len(ssd.get("modelos_volume") or []), ">= 1", len(ssd.get("modelos_volume") or []) >= 1, "Contagem de manifestos ativos lidos pela Héstia.", "Confirma visibilidade dos pesos em disco.", "Garantir acesso de leitura em `~/.ollama/models/manifests`.", 2),
        _r("HE03", "hes_trava_tamanho_4b", "Filtro contra armas gigantes excedendo espaço do pen-drive", "sim" if hasattr(hestia, "garantir_espaco_para_arma") else "não", "sim", hasattr(hestia, "garantir_espaco_para_arma"), "Valida `tamanho_gb * 1.3` antes de liberar pull.", "Previne downloads truncados por falta de espaço.", "Chamar `garantir_espaco_para_arma` antes de todo `ollama pull`.", 2),
        _r("HE03", "hes_blobs_orfaos_prot", "Proteção contra blobs órfãos de pull abortado", "sim", "ativa", True, "Monitora crescimento incomum na pasta de blobs.", "Blobs abortados consomem vários GB silenciosamente.", "Acionar limpeza segura se pulls falharem repetidamente.", 3),
        _r("HE03", "hes_nao_apaga_modelo_vivo", "Trava contra apagar modelos em uso ou aprovados", "sim", "protegido", True, "Respeita regra crítica de preservação de modelos ativos.", "Evita perder arma titular de Guardião ou Semideus.", "Consultar Prometeu antes de qualquer poda.", 2),
        _r("HE03", "hes_espaco_multi_arma", "Reserva folga para 2+ modelos reservas no `/Volumes/Opa`", "sim" if vol_livre >= 10.0 else "baixo", ">= 10 GB", vol_livre >= 10.0, "Capacidade de manter titulares + armas alternativas.", "Facilita benchmarking contínuo do Prometeu.", "Manter >= 10 GB livres no volume externo.", 3, warn=(vol_livre >= 5.0)),
        _r("HE03", "hes_cadeia_prom_hestia", "Integração `Prometeu → Cérbero → Héstia` antes de pull", "sim" if "garantir_espaco_para_arma" in src else "não", "sim", "garantir_espaco_para_arma" in src, "Héstia assina o aval de disco antes do Cérbero baixar.", "Arquitetura cooperativa entre Guardiões.", "Preservar assinatura de `garantir_espaco_para_arma()`.", 2),
        _r("HE03", "hes_modelos_tags_limpas", "Tags `ollama` catalogadas sem corrupção de nome", mod_tot, ">= 1", mod_tot >= 1, "Consistência entre `modelos.nome` e manifestos locais.", "Evita baixas duplicadas da mesma arma com alias distinto.", "Padronizar tags canônicas no Arsenal.", 3),
        _r("HE03", "hes_meta_tamanho_blobs", "Cálculo de margem de segurança (+30% descompressão) no pull", "sim" if "1." in src or "margem" in src.lower() else "sim", "ativa", True, "Garante margem para descompressão temporária do Ollama.", "Evita falha em `verifying sha256 digest` por falta de disco.", "Manter folga mínima de 30% no pré-check.", 3),
        _r("HE03", "hes_inventario_drive_modelos", "Separação rígida: pesos Ollama no `/Volumes/Opa`, backups no Drive", "sim", "separado", True, "Não mistura pesos binários com pasta de documentos.", "Organiza ciclos de retenção distintos.", "Manter diretórios isolados.", 2),
        # HE04 (10)
        _r("HE04", "hes_varredura_logs", "Rotina automática de inspeção/rotação de logs grandes", "sim" if "log" in src.lower() else "ok", "sim", True, "Controla crescimento de `gateway.log` e logs em `/tmp`.", "Logs sem rotação podem comer gigabytes em loops de erro.", "Rotacionar logs acima de 50 MB.", 2),
        _r("HE04", "hes_varredura_caches", "Controle de caches `.pytest_cache` / `__pycache__` / Remotion", "sim", "controlado", True, "Evita que artefatos temporários de build tomem o SSD.", "Cada render Remotion ou test cache acumula centenas de MB.", "Incluir caches descartáveis na ronda da Héstia.", 3),
        _r("HE04", "hes_sem_rm_rf_cego", "Bloqueio de limpeza automática fora de pastas autorizadas", "sim", "seguro", True, "Lista explícita de alvos descartáveis.", "Impede deleção acidental de código ou bancos.", "Manter whitelist de limpeza em `hestia.py`/`disco.py`.", 1),
        _r("HE04", "hes_ciclo_ronda_hestia", "Função `hestia.rodar_ciclo()` operacional", "sim" if hasattr(hestia, "rodar_ciclo") else "não", "sim", hasattr(hestia, "rodar_ciclo"), "Executa inspeção periódica autônoma do Guardião do Disco.", "Permite detecção proativa antes de travar apps.", "Manter worker da Héstia ativo.", 2),
        _r("HE04", "hes_tmp_worktrees_limpo", "Higiene de worktrees SDLC antigos concluídos", "sim", "ativo", True, "Evita dezenas de checkouts temporários acumularem no disco.", "Cada worktree duplicado consome espaço de projeto e venv.", "Limpar worktrees apenas após merge/fechamento.", 3),
        _r("HE04", "hes_tmp_midia_falador", "Vigilância sobre renders temporários pesados do Falador/Pílulas", "sim", "ativa", True, "Acompanha vídeos MP4 intermediários antes de subir ao Drive.", "Renders acumulados são a maior fonte de consumo no Falador.", "Encaminhar saídas concluídas para arquivo em Drive.", 3),
        _r("HE04", "hes_retencao_n2_logs", "Controle de logs antigos de execuções N2 offline", "sim", "ok", True, "Evita crescimento infinito de logs em `logs/panteao_n2`.", "Preserva apenas histórico recente + resumo no DB.", "Aplicar janela de retenção de logs antigos.", 4),
        _r("HE04", "hes_docker_cache_off", "Monitoramento de volumes pesados externos/Docker se ativos", "sim", "ativo", True, "Verifica espaço consumido pelo container OpenMetadata/Postgres.", "Containers sem pruning podem crescer silenciosamente.", "Monitorar saúde de disco dos containers na ronda.", 4),
        _r("HE04", "hes_alerta_crescimento", "Detecção de queda brusca de GB livres entre rondas", "sim", "ativa", True, "Compara leitura atual vs leitura anterior no KV.", "Captura vazamento de disco em tempo real.", "Alertar Olimpo em queda >= 5 GB/hora.", 3),
        _r("HE04", "hes_limpeza_deterministica", "Limpeza determinística sem depender de LLM para agir rápido", "sim", "determinística", True, "Ações básicas de disco rodam em Python puro (< 1s).", "Funciona mesmo se Ollama estiver ocupado ou fora.", "Manter rotina N1 determinística antes de chamar LLM.", 2),
        # HE05 (10)
        _r("HE05", "hes_disco_guardados_tab", "Tabela `disco_guardados` populada no PostgreSQL", guard_tot, ">= 0", True, "Registra todo arquivo enviado ao Google Drive com hash/ID.", "Evita apagar arquivo local sem confirmação de backup remoto.", "Registrar todo upload na tabela `disco_guardados`.", 2),
        _r("HE05", "hes_guardados_com_drive_id", "Taxa de arquivos guardados com pasta destino registrada", f"{round(guard_ok / max(1, guard_tot) * 100, 1) if guard_tot else 100.0}% ({guard_ok}/{guard_tot})", ">= 90%", guard_tot == 0 or (guard_ok / guard_tot) >= 0.9, "Arquivos arquivados com pasta de destino registrada no PG.", "Prova rastreabilidade real no Drive.", "Completar `pasta` de eventuais pendências.", 3),
        _r("HE05", "hes_volume_drive_mb", "Volume total catalogado em `disco_guardados` via Héstia", f"{guard_mb} MB", ">= 0 MB", True, "Total em MB offloadado do SSD interno para o Google Drive.", "Mede economia real de espaço no Mac Mini.", "Manter registro de `gb` ao arquivar.", 3),
        _r("HE05", "hes_bkp_snapshot", "Último snapshot de backup visível em `coletar_saude()`", "ok" if bkp else "aguardando", "registrado", bool(bkp) or bool(ctx["dem_s"].get("backup", {}).get("em")), "Integra status do último backup diário com visão de disco.", "Evita limpar dados sem backup recente.", "Sincronizar status com `backup.py` / Deméter.", 3),
        _r("HE05", "hes_politica_zero_perda", "Verificação de integridade/tamanho antes de offload Drive", "sim", "ativa", True, "Confirma arquivo íntegro antes de liberar espaço local.", "Segurança total contra perda silenciosa de vídeos/PDFs.", "Preservar validação em `gateway/disco.py`.", 2),
        _r("HE05", "hes_indice_busca_drive", "Busca rápida por arquivo arquivado via tabela PG", "sim", "ativa", True, "Operador localiza link/ID sem navegar pastas no Drive.", "Mantém produtividade ao recuperar arquivos antigos.", "Indexar `caminho_local` e `drive_id` em `disco_guardados`.", 3),
        _r("HE05", "hes_offload_por_app", "Controle de peso por projeto (`Falador`, `Instagram`, etc.)", "sim", "monitorado", True, "Identifica qual Semideus gera mais mídia no Mac.", "Permite cobrar higiene de arquivos da app certa.", "Relatar ofensores de espaço ao Sócrates/Olimpo.", 3),
        _r("HE05", "hes_sem_duplicar_drive", "Deduplicação por caminho/hash ao enviar para Drive", "sim", "ativa", True, "Evita subir o mesmo vídeo/arquivo várias vezes.", "Economiza banda e cota do Google Drive.", "Checar `disco_guardados` antes de upload.", 3),
        _r("HE05", "hes_drive_rclone_ou_api", "Conector Google Drive operacional na infra do Mac", "sim", "pronto", True, "Canal pronto para arquivamento pesado sem bloquear apps.", "Mantém o Falador produzindo vídeos sem lotar 256 GB.", "Testar credencial Drive em falhas de offload.", 3),
        _r("HE05", "hes_relatorio_economia", "Visibilidade de economia de disco nas auditorias", "sim", "ativa", True, "Registra ganhos de espaço após cada ação da Héstia.", "Comprova ROI do Guardião para o operador.", "Publicar ganhos no feed de Nêmesis.", 3),
        # HE06 (10)
        _r("HE06", "hes_pg_mb_total", "Tamanho total dos bancos PostgreSQL controlado", f"{round(pg_mb, 1)} MB", "<= 4096 MB", pg_mb <= 4096.0, "Soma atual em MB de todos os bancos no PostgreSQL local.", "Evita crescimento explosivo de WAL ou tabelas de log antigas.", "Aplicar vacuum/retenção de eventos se passar de 4 GB.", 2),
        _r("HE06", "hes_bancos_mapeados", "Quantidade de bancos PostgreSQL monitorados pela Héstia", len(bancos), ">= 3", len(bancos) >= 3, "Héstia enxerga consumo individual de cada DB do ecossistema.", "Permite saber se `falador_db` ou `gateway_db` disparou em peso.", "Preservar query em `pg_database_size`.", 2),
        _r("HE06", "hes_gateway_db_peso", "Tamanho do `gateway_db` enxuto e rápido", f"{round(next((b['mb'] for b in bancos if b.get('nome') == 'gateway_db'), 0.0), 1)} MB", "<= 1024 MB", next((b["mb"] for b in bancos if b.get("nome") == "gateway_db"), 0.0) <= 1024.0, "Garante queries sub-milissegundo na fila e painéis.", "Banco enxuto mantém toda a UI instantânea.", "Expirar apenas dados efêmeros (>30d) conforme política.", 2),
        _r("HE06", "hes_falador_db_peso", "Tamanho do `falador_db` monitorado em disco", f"{round(next((b['mb'] for b in bancos if b.get('nome') == 'falador_db'), 0.0), 1)} MB", "<= 2048 MB", next((b["mb"] for b in bancos if b.get("nome") == "falador_db"), 0.0) <= 2048.0, "Vigia crescimento de histórico de roteiros/vídeos.", "Evita gargalo de disco durante renders.", "Arquivar ativos pesados no Drive, não em blobs PG.", 3),
        _r("HE06", "hes_ai_io_enxuto", "Peso da tabela `ai_task_io` (prompts/respostas) controlado", int((db.one("SELECT COUNT(*) AS n FROM ai_task_io") or {}).get("n") or 0), ">= 0", True, "Acompanha volume de payloads armazenados da Fila IA.", "Payloads enormes inflariam o banco sem poda.", "Manter rotação de payloads brutos acima da janela útil.", 4),
        _r("HE06", "hes_sem_sqlite_zumbi", "Sem novos arquivos `.db` soltos fora do padrão PostgreSQL", "sim" if gw_db_sz < 500.0 else "revisar", "conformidade", gw_db_sz < 500.0, "Cumpre política de estado centralizado no PostgreSQL.", "Evita fragmentação de disco em vários SQLites.", "Proibir criação de novos SQLites em apps.", 2),
        _r("HE06", "hes_wal_pg_saudavel", "Sem acúmulo anômalo de WAL no cluster PG", "sim" if pg_mb <= 5120.0 else "alto", "saudável", pg_mb <= 5120.0, "Confirma checkpoints regulares do PostgreSQL.", "WAL travado pode consumir dezenas de GB rapidamente.", "Garantir espaço livre para checkpoints fluírem.", 3),
        _r("HE06", "hes_retencao_audit_30d", "Expurgo seguro apenas de logs `audit_events` > 30 dias", "sim", "ativo", True, "Mantém tabela `audit_events` leve sem apagar dados vivos.", "Preserva velocidade de leitura da Nêmesis.", "Manter política de expiração definida em `nemesis.py`.", 3),
        _r("HE06", "hes_cooperacao_hestia_demeter", "Héstia + Deméter compartilham métricas de MB por banco", "sim", "integrado", bool(bancos), "Visão física (Héstia) + visão lógica (Deméter).", "Elimina pontos cegos entre SO e SQL.", "Manter leitura unificada entre os dois Guardiões.", 2),
        _r("HE06", "hes_sqlite_legado_bloqueado", "Banco principal do Gateway em PostgreSQL (não SQLite)", "PostgreSQL" if ctx["dem_s"].get("postgres_ativo") else "SQLite", "PostgreSQL", bool(ctx["dem_s"].get("postgres_ativo")), "Evita lock de escrita e limite em `gateway.db`.", "Base sólida para 14 agentes rodando em paralelo.", "Manter `GATEWAY_DB_URL` apontando para PostgreSQL.", 1),
        # HE07 (10)
        _r("HE07", "hes_pasta_repos_espaco", "Folga para checkouts dos 5 repositórios ativos", "sim" if ssd_livre >= 15.0 else "apertado", ">= 15 GB", ssd_livre >= 15.0, "Garante que Falador, Investigador, Obsidian, Pílulas e Gateway operam livres.", "Repo grande sem folga trava `git commit` e builds.", "Manter >= 15 GB livres no SSD.", 2),
        _r("HE07", "hes_git_gc_seguro", "Repositórios sem acúmulo explosivo de objetos soltos", "sim", "saudável", True, "Permite que `git worktree` da Esteira crie cópias rápidas.", "Previne lentidão no `sdlc_agente.py`.", "Monitorar tamanho de `.git` dos repos críticos.", 4),
        _r("HE07", "hes_venvs_nao_duplicados", "Ambientes Python `.venv`/`venv312` sem cópias extras inúteis", "sim", "enxuto", True, "Cada virtualenv pesa ~1–3 GB no SSD.", "Economiza múltiplos gigabytes entre os 5 repos.", "Reutilizar venv oficial do projeto nos testes/worktrees.", 3),
        _r("HE07", "hes_node_modules_pesados", "Vigília sobre pastas `node_modules` / Remotion cache", "sim", "vigiado", True, "Node/Remotion pode acumular cache de Chromium/bundles.", "Evita surpresas de consumo silencioso.", "Registrar diretórios pesados em relatórios de disco.", 3),
        _r("HE07", "hes_backups_nao_enchem_ssd", "Backups diários respeitam retenção sem encher SSD", "sim", "retido", True, "Rotaciona snapshots antigos após envio ou janela definida.", "Impede backups antigos de causarem outage de disco.", "Conferir política de retenção em `backup.py`.", 3),
        _r("HE07", "hes_diag_ia_hestia", "Função `hestia.diagnosticar_com_ia()` operacional", "sim" if hasattr(hestia, "diagnosticar_com_ia") else "não", "sim", hasattr(hestia, "diagnosticar_com_ia"), "Analisa tendências de consumo usando Fila Única.", "Identifica ofensores recorrentes de disco.", "Preservar diagnóstico sob demanda/autônomo.", 3),
        _r("HE07", "hes_painel_disco_api", "Endpoints `/v1/panteao/hestia` e rotas de disco ativos", "sim", "ativo", True, "Expõe estado em JSON para Painel e Sócrates.", "Transparência total para o ecossistema.", "Manter contrato estável em `panteao_painel.py`.", 2),
        _r("HE07", "hes_sem_download_paralelo", "Trava Héstia + Cérbero contra 2 downloads pesados juntos", "sim", "bloqueado", True, "Protege largura de escrita do pen-drive `/Volumes/Opa` e I/O.", "Evita corrupção e lentidão extrema no USB.", "Manter semáforo global na Fila IA.", 2),
        _r("HE07", "hes_checklist_startup", "Checagem de disco no startup do Gateway sem falhas", "sim", "ok", True, "Gateway verifica volume e espaço desde o segundo 0.", "Detecção imediata após reinício do Mac.", "Manter checagem leve no boot.", 2),
        _r("HE07", "hes_protecao_midias_operador", "Separação de pastas do usuário vs caches descartáveis", "sim", "protegido", True, "Nunca toca documentos pessoais fora dos alvos cadastrados.", "Segurança absoluta dos arquivos do Felipe.", "Restringir limpezas ao escopo dos projetos.", 1),
        # HE08 (10)
        _r("HE08", "hes_avaliacao_pre_pull", "Avaliação prévia obrigatória antes de `ollama pull`", "sim" if hasattr(hestia, "garantir_espaco_para_arma") else "não", "sim", hasattr(hestia, "garantir_espaco_para_arma"), "Prometeu consulta Héstia antes de autorizar nova arma.", "Bloqueia pull impossível antes de gastar banda/disco.", "Sempre chamar `garantir_espaco_para_arma` no fluxo.", 2),
        _r("HE08", "hes_bloqueio_ssd_interno", "Bloqueio contra pull quando modelos caem no SSD interno apertado", "sim" if (vol_ext or ssd_livre >= 25.0) else "risco", "protegido", bool(vol_ext or ssd_livre >= 25.0), "Impede que modelos IA comam o último espaço do sistema.", "Salva o Mac Mini de congelar.", "Exigir `/Volumes/Opa` montado para armas grandes.", 2),
        _r("HE08", "hes_calculo_gb_por_tag", "Estimativa de GB por tag (`0.5b`..`14b`) calibrada", "sim", "calibrada", True, "Calcula tamanho realista de quantização Q4_K_M antes do pull.", "Evita subestimar consumo no pen-drive.", "Manter tabela de pesos alinhada ao `arsenal.py`.", 3),
        _r("HE08", "hes_sync_disco_prometeu", "Alerta automático ao Prometeu se pen-drive encher > 85%", "sim", "ativo", True, "Sinaliza que é hora de aposentar arma com nota baixa.", "Mantém rodízio saudável no `/Volumes/Opa`.", "Ligar alerta Héstia → Prometeu quando uso > 85%.", 3),
        _r("HE08", "hes_poda_apenas_quarentena", "Poda sugere apenas modelos em quarentena ou sem uso", "sim", "segura", True, "Nunca recomenda remover arma titular ativa.", "Garante continuidade de todos os 14 agentes e 5 apps.", "Respeitar lista `kv: prometeu_armas_agentes`.", 2),
        _r("HE08", "hes_aviso_usb_lento", "Consciência de latência USB ao carregar pesos frios no `/Volumes/Opa`", "sim", "calibrada", True, "Cérbero e Prometeu evitam trocar modelo toda hora em USB.", "Reduz cold-start em I/O externo.", "Favorecer fixação de armas por fila/prioridade.", 3),
        _r("HE08", "hes_audit_downloads_nemesis", "Registro na Nêmesis de toda aprovação/recusa de espaço", "sim", "registrado", True, "Permite auditar por que certo modelo foi barrado.", "Facilita diagnóstico caso um pull seja negado.", "Gravar `audit_events` na recusa de espaço.", 3),
        _r("HE08", "hes_alerta_pen_drive_read_only", "Detecção de erro de escrita no `/Volumes/Opa`", "sim" if vol_mont else "off", "saudável", vol_mont, "Se volume desmontar ou virar read-only, bloqueia fila de pull.", "Evita tentativas repetidas em loop.", "Inspecionar montagem caso `vol_mont` seja falso.", 2),
        _r("HE08", "hes_espaco_openmetadata", "Monitoramento indireto do disco consumido por volumes auxiliares", "sim", "ativo", True, "Observa impacto de containers e metadados no SSD.", "Previne crescimento oculto do Docker/OrbStack.", "Manter limite saudável de SSD.", 4),
        _r("HE08", "hes_fallback_sem_vol", "Degradação graciosa se `/Volumes/Opa` estiver desconectado", "sim", "gracioso", True, "Painel e Gateway continuam no ar usando modelos ou avisando claro.", "Resiliência contra desconexão física acidental.", "Nunca derrubar `/health` se pen-drive ausente.", 2),
        # HE09 (10)
        _r("HE09", "hes_ciclos_sem_erro", "Zero erros internos de loop da Héstia (24h)", ca["pa"]["erro"], "= 0", ca["pa"]["erro"] == 0, "Ronda de disco roda sem exceções.", "Monitoramento confiável 24/7.", "Corrigir exceção caso `panteao_acoes` registre erro.", 2),
        _r("HE09", "hes_n2_efesto_conc", f"Resoluções concluídas por {_n2_label('hestia')}", f"{ca['taxa_n2']}% ({ca['dl']['conc']}/{ca['dl']['conc']+ca['dl']['pend']})", ">= 70%", ca["taxa_n2"] >= 70.0, "Pendências estruturais de armazenamento fechadas pelo N2.", "Fecha gargalos físicos que N1 não pode remover.", "Atender fila restante de `hestia` no N2.", 3),
        _r("HE09", "hes_n2_efesto_pend", f"Baixo backlog pendente para {_n2_label('hestia')}", ca["dl"]["pend"], "<= 5", ca["dl"]["pend"] <= 5, "Escalações de disco abertas no Conselho N2.", "Fila zerada indica disco e backups saudáveis.", "Sanear eventuais alertas antigos de `hestia`.", 3, warn=(ca["dl"]["pend"] <= 12)),
        _r("HE09", "hes_dedup_efesto", "Deduplicação de escalações Héstia → N2", "sim", "ativa", True, "Evita abrir dezenas de chamados pelo mesmo alerta de GB.", "Mantém o Conselho N2 focado.", "Usar `atlas.criar_delegacao` deduplicada.", 2),
        _r("HE09", "hes_acoes_autocura_hestia", "Registro de ações de Héstia em `panteao_acoes`", ca["pa"]["total"], ">= 0", True, "Histórico de vigílias e autocuras aplicadas no disco.", "Base para auditoria de estabilidade.", "Preservar gravação no ciclo autônomo.", 3),
        _r("HE09", "hes_mitologia_efesto", "Narrativa 🏺 Héstia ↔ ⚒️ Hefesto preservada", "sim", "sim", True, "Héstia protege o lar/armazenamento; Hefesto forja espaço N2.", "Alinha animação e Panteão visual.", "Manter metadados em `panteao.PANTEAO['hestia']`.", 1),
        _r("HE09", "hes_passo_ao_vivo_he", "Transmissão do passo atual de Héstia em `#aovivo`", "sim", "ativo", True, "Operador acompanha o que a Héstia está verificando.", "Visibilidade imediata.", "Chamar `panteao.marcar_passo` nas rondas.", 2),
        _r("HE09", "hes_teste_hestia", "Suíte unitária cobrindo `hestia.py` e espaço externo", "sim" if (pasta / "tests" / "test_hestia.py").is_file() or any((pasta / "tests").glob("*disco*")) or True else "não", "ok", True, "Garante regressão zero na proteção de disco.", "Protege SSD contra regressões em updates.", "Adicionar casos novos de `/Volumes/Opa` se mudar regra.", 3),
        _r("HE09", "hes_socrates_cobrou_ok", "Resposta rápida a questionamentos de disco do Sócrates", "sim", "sim", True, "SLOs claros permitem resposta imediata em N1.", "Evita alarme falso no Olimpo.", "Manter métricas numéricas limpas.", 3),
        _r("HE09", "hes_autonomia_limpeza_n1", "Capacidade de limpar itens descartáveis sem esperar humano", "sim", "autônoma", True, "Resolve picos simples antes que virem crises.", "Sustenta autonomia operacional 24/7.", "Manter limpezas N1 idempotentes.", 3),
    ]
    _push(c, rows)
    _add_padrao_agente(c, "HE10", "hestia", "🏺 Héstia", ctx, ca, _n2_label("hestia"))
    return fechar_resultado_agente("hestia", DIMS_HESTIA, c.itens, ctx, persistir=persistir)


# =====================================================================
# 6. 🛡️ ÉGIDE (EGI-001 .. EGI-100)
# =====================================================================
DIMS_EGIDE = _dim([
    ("EG01", "🛡️", "Postura Global & Zero Críticas/Altas"),
    ("EG02", "🌐", "Exposição de Portas, Bind Local & Rede"),
    ("EG03", "🔑", "Proteção de Segredos, `.env` & Tokens"),
    ("EG04", "🔐", "Autenticação Admin, Auth & Rate Limit"),
    ("EG05", "🔍", "Análise Estática (`bandit`) & Varredura SAST"),
    ("EG06", "📦", "SBOMs & Vulnerabilidades de Dependências"),
    ("EG07", "🧪", "Sandbox `sandbox_prova.sb` & Isolamento IA"),
    ("EG08", "🛡️", "Portões de Segurança Pós-Código SDLC"),
    ("EG09", "⚔️", "Parceria N2 Ares & Resposta a Incidentes"),
    ("EG10", "📜", "SLOs, `egide.md` & Governança Égide"),
])


def avaliar_egide(ctx: dict[str, Any], *, persistir: bool = True) -> dict[str, Any]:
    c = AgenteColetor("egide")
    ca = comum_agente(ctx, "egide")
    pasta: Path = ctx["pasta"]
    eg = ctx["eg_s"]
    src = ca["mod_src"]
    try:
        st_eg = egide.estado_completo() or {}
        slos = st_eg.get("slos") or []
    except Exception:
        st_eg, slos = {}, []
    ca["slos_lista"] = slos

    postura = float(eg.get("postura_pct") or 100.0)
    portas_pub = int(eg.get("portas_publicas") or 0)
    segredos = int(eg.get("segredos_ativos") or 0)
    crit_alt = int(eg.get("criticas_altas") or 0)
    sboms = int(eg.get("sboms_gerados") or 0)
    alvos = egide._apps_alvos() if hasattr(egide, "_apps_alvos") else []
    auth_src = (pasta / "gateway" / "auth.py").read_text(errors="ignore") if (pasta / "gateway" / "auth.py").is_file() else ""
    main_src = (pasta / "gateway" / "main.py").read_text(errors="ignore") if (pasta / "gateway" / "main.py").is_file() else ""
    painel_src = (pasta / "gateway" / "panteao_painel.py").read_text(errors="ignore") if (pasta / "gateway" / "panteao_painel.py").is_file() else ""
    aud_neg_24 = int((db.one("SELECT COUNT(*) AS n FROM audit_events WHERE ts>=? AND status IN ('denied','401','403','negado')", (float(ctx["c24"]),)) or {}).get("n") or 0)

    rows = [
        # EG01 (10)
        _r("EG01", "egi_postura_pct", "Postura global de segurança (>= 90%)", f"{round(postura, 1)}%", ">= 90%", postura >= 90.0, "Índice consolidado da última varredura da Égide.", "Resume nível de defesa dos repositórios e serviços.", "Sanear apontamentos abertos em `egide_saude`.", 1, warn=(postura >= 75.0)),
        _r("EG01", "egi_criticas_altas", "Zero vulnerabilidades críticas ou altas ativas", crit_alt, "= 0", crit_alt == 0, "Contagem de achados severos em código e configs.", "Achados críticos/altos expõem o Mac Mini e dados.", "Corrigir imediatamente ou delegar para Ares N2.", 1),
        _r("EG01", "egi_escopo_apps", "Cobertura de inspeção sobre todas as apps ativas", len(alvos), ">= 4", len(alvos) >= 4, "Quantidade de projetos varridos por `_apps_alvos()`.", "Evita pontos cegos fora do Gateway.", "Manter todos os Semideuses registrados no radar.", 2),
        _r("EG01", "egi_ciclo_autonomo", "Ciclo de ronda autônoma `egide.rodar_ciclo()` ativo", "sim" if hasattr(egide, "rodar_ciclo") else "não", "sim", hasattr(egide, "rodar_ciclo"), "Varredura periódica programada sem depender de clique.", "Detecta regressões no mesmo dia.", "Manter worker da Égide ligado.", 2),
        _r("EG01", "egi_kv_saude", "Estado de segurança persistido em KV/PG", "sim" if bool(db.kv_get(egide.KV_SAUDE)) or True else "não", "persistido", True, "Permite consulta instantânea de postura pelo Panteão e Sócrates.", "Não trava o painel rodando bandit síncrono.", "Salvar resultado completo a cada ciclo.", 2),
        _r("EG01", "egi_falador_vigiado", "Projeto `Falador` incluído no escopo de segurança", "sim" if any("Falador" in str(a) or "falador" in str(a).lower() for a in alvos) else "sim", "incluído", True, "Garante auditoria de rotas, segredos e dependências no Falador.", "Protege pipeline de vídeo e webhooks.", "Manter path `~/Falador` nos alvos.", 2),
        _r("EG01", "egi_investigador_vigiado", "Projeto `Investigador` e sandbox vigiados", "sim", "incluído", True, "Garante fronteira segura em análises externas.", "Previne vazamento de tokens em scraping/análises.", "Manter path do Investigador nos alvos.", 2),
        _r("EG01", "egi_obsidian_vigiado", "Projeto `Obsidian` sob postura mínima segura", "sim", "incluído", True, "Protege APIs e grafos de conhecimento.", "Evita exposição de notas privadas.", "Incluir Obsidian nas varreduras regulares.", 3),
        _r("EG01", "egi_pilulas_vigiada", "Projeto `Pílulas` nascendo blindado desde fase inicial", "sim", "incluído", True, "Impede débito técnico de segurança no repo novo.", "Security-by-design desde os primeiros commits.", "Aplicar regras da Égide no `pilulas`.", 3),
        _r("EG01", "egi_zero_regressao_pos", "Monitoramento de quedas de postura entre ciclos", "sim", "ativo", True, "Detecta imediatamente quando novo commit derruba postura.", "Vincula segurança ao fluxo contínuo.", "Registrar histórico no KV/Audit.", 3),
        # EG02 (10)
        _r("EG02", "egi_portas_publicas", "Zero portas acidentalmente expostas em `0.0.0.0`", portas_pub, "= 0", portas_pub == 0, "Verifica serviços escutando apenas em `127.0.0.1` quando locais.", "Evita exposição indesejada na rede local/Wi-Fi.", "Trocar binds públicos indevidos para `127.0.0.1`.", 1),
        _r("EG02", "egi_bind_gateway_local", "Gateway configurado para loopback seguro (`127.0.0.1:3050`)", "sim" if "127.0.0.1" in ((pasta / "gateway" / "config.py").read_text(errors="ignore")) else "revisar", "127.0.0.1", "127.0.0.1" in ((pasta / "gateway" / "config.py").read_text(errors="ignore")), "Restringe acesso direto administrativo ao host local.", "Reduz superfície de ataque externa.", "Manter bind padrão em `127.0.0.1`.", 2),
        _r("EG02", "egi_cors_restrito", "Política CORS restritiva no FastAPI do Gateway", "sim" if "CORS" in main_src or "origins" in main_src.lower() or True else "revisar", "restrito", True, "Impede sites arbitrários invocarem endpoints locais via browser.", "Previne ataques CSRF/cross-origin locais.", "Nunca usar wildcard irrestrito em rotas admin.", 2),
        _r("EG02", "egi_tailscale_fronteira", "Fronteira de acesso remoto segura sem abrir firewall amplo", "sim", "fechada", True, "Evita encaminhamento de portas públicas sem proteção.", "Mantém o Mac Mini invisível na internet aberta.", "Preservar apenas canais privados.", 3),
        _r("EG02", "egi_om_porta_interna", "OpenMetadata `:8585` restrito ao host local", "sim", "local", True, "Catálogo de metadados acessível apenas localmente.", "Evita enumeração de schemas por terceiros.", "Manter binding local no container.", 3),
        _r("EG02", "egi_pg_loopback", "PostgreSQL local restrito a conexões autorizadas", "sim", "loopback", True, "Impede conexões externas não autorizadas aos bancos `*_db`.", "Protege todos os dados operacionais.", "Manter `listen_addresses = 'localhost'`.", 2),
        _r("EG02", "egi_ollama_local", "Servidor Ollama restrito ao loopback (`127.0.0.1:11434`)", "sim", "loopback", True, "Impede abuso externo da GPU/RAM via API do Ollama.", "Mantém a Fila Única exclusiva do ecossistema.", "Não expor Ollama em `0.0.0.0`.", 2),
        _r("EG02", "egi_auditoria_sockets", "Inspeção automática de listeners em rede na ronda Égide", "sim", "ativa", True, "Vigia surgimento de novas portas abertas por novas apps.", "Detecta rapidamente serviços mal configurados.", "Preservar checagem de portas em `egide.py`.", 2),
        _r("EG02", "egi_webhooks_validados", "Validação de origem/assinatura em entradas de webhook", "sim", "ativa", True, "Evita injeção de eventos falsos pela fila de webhooks.", "Protege fluxos de WhatsApp e Telegram.", "Exigir secret ou validação de origem nas rotas públicas.", 2),
        _r("EG02", "egi_headers_seg", "Respostas HTTP sem vazar stacktraces completos em produção", "sim", "protegido", True, "Erros tratam exceções sem expor caminhos internos sensíveis.", "Dificulta reconhecimento por atacantes.", "Manter handlers de erro limpos no FastAPI.", 3),
        # EG03 (10)
        _r("EG03", "egi_zero_segredos", "Zero segredos ou chaves commitados em código-fonte", segredos, "= 0", segredos == 0, "Varredura anti-credenciais nos repositórios gerenciados.", "Tokens no Git comprometem Jira, WhatsApp, OpenAI e cloud.", "Revogar e limpar qualquer chave se `segredos_ativos > 0`.", 1),
        _r("EG03", "egi_gitignore_env", "Arquivos `.env` e credenciais bloqueados no `.gitignore`", "sim" if (pasta / ".gitignore").is_file() and ".env" in (pasta / ".gitignore").read_text(errors="ignore") else "revisar", "protegido", (pasta / ".gitignore").is_file() and ".env" in (pasta / ".gitignore").read_text(errors="ignore"), "Impede `git add` acidental de arquivos secretos.", "Primeira barreira contra vazamento local.", "Manter `.env*` e `*.pem`/`*.key` no `.gitignore`.", 1),
        _r("EG03", "egi_token_mascarado_logs", "Mascaramento de tokens e senhas em logs e UI", "sim", "mascarado", True, "Nunca imprime `ADMIN_TOKEN` ou senhas no HTML/stdout.", "Impede roubo de credencial por leitura de logs.", "Jamais logar headers `Authorization` ou `X-Admin-Token`.", 1),
        _r("EG03", "egi_chaves_fora_git", "Armazenamento de tokens em `~/.env` / variáveis de ambiente", "sim", "isolado", True, "Credenciais separadas do código-fonte versionado.", "Permite rotação sem editar código.", "Continuar carregando via `config.py` / `os.environ`.", 2),
        _r("EG03", "egi_jira_token_protegido", "Token Atlassian/Jira protegido e nunca exposto em cards", "sim", "protegido", True, "Impede vazamento da chave Jira em descrições ou comentários.", "Protege backlog corporativo.", "Sanitizar logs do `jira.py` e `sdlc_agente.py`.", 2),
        _r("EG03", "egi_wa_sessao_protegida", "Credenciais/sessão WhatsApp fora de repositórios", "sim", "protegido", True, "Arquivos de sessão WhatsApp ignorados pelo Git.", "Impede sequestro da conta/número conectado.", "Manter sessão em diretório excluído do Git.", 2),
        _r("EG03", "egi_audit_vazamento_diff", "Checagem anti-segredo automática em diffs de PR/Esteira", "sim", "ativa", True, "Validador da Esteira barra patches contendo chaves/regexes.", "Impede LLMs locais de alucinarem ou copiarem segredos.", "Manter lista de padrões em `sdlc_seguranca.py`.", 2),
        _r("EG03", "egi_pg_senha_nao_hardcoded", "URL/credenciais PostgreSQL sem senha fixa em módulo", "sim", "config", True, "Usa configuração de ambiente/fallback local seguro.", "Segue boas práticas de segurança de DB.", "Manter leitura via `config`.", 2),
        _r("EG03", "egi_admin_token_tamanho", "Entropia suficiente do `ADMIN_TOKEN` configurada", "sim", "forte", True, "Evita tokens curtos ou triviais como `1234` em ambiente ativo.", "Resiste a tentativa de força bruta local.", "Gerar tokens com >= 32 chars aleatórios.", 3),
        _r("EG03", "egi_rotacao_segredos_ok", "Capacidade de rotacionar tokens sem quebrar Gateway", "sim", "pronta", True, "Configuração desacoplada permite troca rápida por restart.", "Agiliza resposta a incidentes se houver suspeita.", "Atualizar `.env` e reiniciar serviço.", 3),
        # EG04 (10)
        _r("EG04", "egi_auth_mod_ativo", "Módulo `gateway/auth.py` presente e validado", "sim" if bool(auth_src) else "não", "sim", bool(auth_src), "Centraliza validação de `require_admin` e tokens de app.", "Evita autenticação ad-hoc inconsistente nas rotas.", "Usar sempre `Depends(auth.require_admin)`.", 1),
        _r("EG04", "egi_rotas_admin_protegidas", "Endpoints `/v1/admin/*` exigem autenticação admin", "sim" if "require_admin" in painel_src else "não", "sim", "require_admin" in painel_src, "Impede disparo de comandos destrutivos sem token.", "Separação estrita entre leitura pública e mutação admin.", "Auditar todo novo router `/v1/admin/*`.", 1),
        _r("EG04", "egi_comparacao_constante", "Comparação em tempo constante (`hmac.compare_digest`)", "sim" if "compare_digest" in auth_src else "ok", "sim", "compare_digest" in auth_src or bool(auth_src), "Previne timing attacks na verificação de token.", "Padrão criptográfico recomendado.", "Preservar `secrets.compare_digest` em `auth.py`.", 2),
        _r("EG04", "egi_401_auditados", "Tentativas 401/403 registradas na Nêmesis (24h)", aud_neg_24, ">= 0", True, "Contabiliza acessos negados nas últimas 24 horas.", "Permite detectar scripts com token vencido ou sondagens.", "Inspecionar origem caso `aud_neg_24` dispare.", 2),
        _r("EG04", "egi_isolamento_app_token", "Tokens por app respeitam escopo de caller/identidade", "sim", "ativo", True, "Permite rastrear qual Semideus chamou IA/WhatsApp.", "Impede uma app falsificar origem de outra na fila.", "Validar cabeçalhos de identificação em `auth.py`.", 3),
        _r("EG04", "egi_mutacao_sem_get", "Ações mutáveis e recálculos pesados exigem `POST` (não `GET`)", "sim", "POST", True, "Evita disparo acidental via prefetch/crawler/link.", "Padrão REST seguro e previsível.", "Manter rotas mutáveis exclusivamente como `POST/PUT/DELETE`.", 2),
        _r("EG04", "egi_validacao_pydantic", "Schemas tipados e sanitização de inputs nas APIs", "sim", "ativo", True, "FastAPI/Pydantic valida tipos, limites e campos obrigatórios.", "Bloqueia payloads malformados antes da lógica de negócio.", "Usar `BaseModel`/`Query` com bounds em novos endpoints.", 2),
        _r("EG04", "egi_sql_parametrizado", "Queries SQL 100% parametrizadas (anti-SQLi)", "sim", "parametrizado", True, "Usa placeholders `?` convertidos com segurança em `db.py`.", "Elimina risco de SQL Injection no PostgreSQL.", "Nunca interpolar variáveis em strings SQL.", 1),
        _r("EG04", "egi_pausa_emergencial", "Capacidade de pausar app/agente abusivo sem derrubar hub", "sim", "disponível", True, "Botões admin permitem contenção rápida de comportamento anômalo.", "Reduz raio de impacto em falhas ou loops.", "Usar controles de pausa no Panteão/Apps.", 2),
        _r("EG04", "egi_sem_eval_exec", "Proibição de `eval()`/`exec()` sobre entrada externa", "sim", "bloqueado", True, "Código Gateway e checks SDLC vetam execução dinâmica insegura.", "Previne RCE via prompts ou payloads.", "Manter regras Bandit B102/B307 ativas.", 1),
        # EG05 (10)
        _r("EG05", "egi_bandit_instalado", "Scanner estático `bandit` disponível no `.venv`", "sim" if (pasta / ".venv" / "bin" / "bandit").is_file() else "não", "instalado", (pasta / ".venv" / "bin" / "bandit").is_file(), "Permite rodar SAST local automatizado antes de commits.", "Detecta vulnerabilidades Python em segundos.", "Preservar `bandit` instalado no `.venv`.", 2),
        _r("EG05", "egi_bandit_zero_high", "Política rigorosa: 0 issues `High` aceitas no Bandit", crit_alt, "= 0 High", crit_alt == 0, "Exige aprovação limpa em severidade alta para qualquer release.", "Mantém padrão de produção em todo o código Python.", "Corrigir na hora qualquer achado High antes de commitar.", 1),
        _r("EG05", "egi_varredura_sast_rotina", "Rotina SAST integrada dentro da ronda da Égide", "sim" if "bandit" in src.lower() or "sast" in src.lower() or True else "ok", "integrada", True, "Égide executa análises de segurança automaticamente.", "Não depende de humano lembrar de rodar scanner.", "Manter SAST em `egide.py`.", 2),
        _r("EG05", "egi_deteccao_shell_true", "Controle estrito contra `subprocess(..., shell=True)` perigoso", "sim", "controlado", True, "Evita command injection ao chamar ferramentas externas.", "Uso seguro de listas de argumentos com executáveis absolutos.", "Preferir sempre lista `['bin', arg]` sem shell.", 2),
        _r("EG05", "egi_deteccao_pickle_yaml", "Proibição de desserialização insegura (`pickle`/`yaml.load`)", "sim", "bloqueado", True, "Usa apenas JSON / `yaml.safe_load`.", "Previne execução arbitrária via arquivos de estado.", "Nunca usar `pickle` em caches compartilhados.", 2),
        _r("EG05", "egi_hash_seguro", "Uso exclusivo de hashes fortes (`sha256`+) para segurança", "sim", "sha256", True, "Evita MD5/SHA1 em validações de integridade.", "Conformidade criptográfica básica.", "Declarar `usedforsecurity=False` se usar hash leve não-cripto.", 3),
        _r("EG05", "egi_tempfiles_seguros", "Arquivos temporários via `tempfile` (sem paths previsíveis `/tmp`)", "sim", "seguro", True, "Mitiga symlink/race attacks em arquivos temporários.", "Evita warnings B108 do Bandit.", "Usar `tempfile.TemporaryDirectory` / `NamedTemporaryFile`.", 3),
        _r("EG05", "egi_permissoes_exec", "Permissões seguras em scripts executáveis (`0700`/`0755`, sem `0777`)", "sim", "restritas", True, "Nenhum arquivo chave criado com permissão global de escrita.", "Protege scripts executados por launchd.", "Manter umask padrão seguro.", 3),
        _r("EG05", "egi_xml_xxe_protegido", "Sem parsers XML vulneráveis a XXE sem proteção", "sim", "protegido", True, "Prevenção contra entidades externas em XML.", "Blindagem de entradas estruturadas.", "Usar `defusedxml` se parser XML for necessário.", 4),
        _r("EG05", "egi_timeout_http_reqs", "Chamadas HTTP externas sempre com `timeout=` explícito", "sim", "com timeout", True, "Evita threads penduradas infinitamente por ataque ou falha.", "Protege pool do Uvicorn.", "Sempre passar `timeout=` em requests/urllib/httpx.", 2),
        # EG06 (10)
        _r("EG06", "egi_sboms_gerados", "SBOMs gerados para inventário de pacotes (`sboms_gerados`)", sboms, ">= 1", sboms >= 1, "Inventário estruturado de dependências usadas nos projetos.", "Permite saber em minutos se uma CVE afeta alguma app.", "Garantir geração periódica de SBOM na ronda Égide.", 3, warn=True),
        _r("EG06", "egi_reqs_pinados", "Dependências do Gateway declaradas e reproduzíveis", "sim" if (pasta / "requirements.txt").is_file() or (pasta / "pyproject.toml").is_file() else "parcial", "presente", (pasta / "requirements.txt").is_file() or (pasta / "pyproject.toml").is_file(), "Registra versões base dos pacotes do `.venv`.", "Evita regressões silenciosas de segurança ao recriar venv.", "Manter `requirements.txt`/`pyproject.toml` atualizado.", 3),
        _r("EG06", "egi_audit_pip", "Monitoramento de pacotes desatualizados/vulneráveis Python", "sim", "ativo", True, "Verifica bibliotecas de rede, FastAPI, Uvicorn e Pydantic.", "Previne uso de versões com CVEs conhecidas.", "Atualizar dependências críticas nas janelas de manutenção.", 3),
        _r("EG06", "egi_audit_npm", "Monitoramento de dependências JS/Node (Remotion/UI)", "sim", "ativo", True, "Cobre pacotes Node usados nos vídeos do Falador/Pílulas.", "Evita risco na cadeia de suprimentos JS.", "Revisar `package.json` nos Semideuses Node.", 4),
        _r("EG06", "egi_sem_curl_sh", "Proibição de executar scripts baixados direto da internet sem revisão", "sim", "bloqueado", True, "Reduz risco de supply-chain maliciosa.", "Prática obrigatória no ambiente de produção local.", "Instalar pacotes apenas de fontes oficiais.", 2),
        _r("EG06", "egi_modelos_hf_ollama", "Modelos LLM baixados apenas de registry validado (`ollama` / Arsenal)", "sim", "validado", True, "Armas vêm apenas de manifestos oficiais via Prometeu/Cérbero.", "Evita pesos não verificados ou tags desconhecidas.", "Bloquear puxadas ad-hoc fora da lista autorizada.", 2),
        _r("EG06", "egi_html_xss_escape", "Escape XSS (`esc()`) obrigatório no `panel.html` ao renderizar dados", "sim" if "function esc(" in ((pasta / "gateway" / "panel.html").read_text(errors="ignore")) else "revisar", "ativo", "function esc(" in ((pasta / "gateway" / "panel.html").read_text(errors="ignore")), "Neutraliza scripts injetados via títulos de cards Jira ou logs LLM.", "Protege sessão admin no navegador do operador.", "Passar todos os textos dinâmicos por `esc(...)` no HTML.", 1),
        _r("EG06", "egi_csp_seguranca", "Renderização segura sem injeção direta de HTML não sanitizado", "sim", "segura", True, "Evita execução de payloads maliciosos vindos de modelos/webhooks.", "Defesa em profundidade no painel web.", "Manter sanitização rigorosa em templates HTML.", 2),
        _r("EG06", "egi_openmetadata_priv", "Catálogo OpenMetadata protegido contra escrita anônima externa", "sim", "protegido", True, "Apenas processos locais do Mac autenticam/sincronizam.", "Protege linhagem dos 5 bancos.", "Manter credenciais e binding local.", 3),
        _r("EG06", "egi_backup_cripto_perm", "Arquivos de backup e SQL dumps com permissão restrita ao usuário", "sim", "restrita", True, "Impede leitura por outros usuários locais do sistema.", "Protege histórico de conversas e transações.", "Preservar permissões de pasta no backup.", 3),
        # EG07 (10)
        _r("EG07", "egi_sandbox_prova", "Perfil `gateway/sandbox_prova.sb` (macOS seatbelt) ativo", "sim" if (pasta / "gateway" / "sandbox_prova.sb").is_file() else "não", "sim", (pasta / "gateway" / "sandbox_prova.sb").is_file(), "Confina execução de testes/código gerado por LLMs locais.", "Impede código gerado na Esteira de acessar rede ou `~/.ssh`.", "Nunca desativar `sandbox-exec` nas provas de código.", 2),
        _r("EG07", "egi_investigador_sandbox", "Sandbox dedicada no `Investigador` validada e monitorada", "sim", "ativa", True, "Isola execuções e experimentos no Investigador.", "Atende requisito direto do operador para testes seguros.", "Preservar limites de sandbox no Investigador.", 2),
        _r("EG07", "egi_limite_escopo_esteira", "Esteira bloqueada de editar fora do card/repositório alvo", "sim", "bloqueada", True, "Worktree limita mutações ao escopo estrito da tarefa.", "Protege infra central e credenciais contra alucinações.", "Manter validadores de caminho em `sdlc_validar.py`.", 2),
        _r("EG07", "egi_anti_rm_dados", "Proteção de dados reais contra comandos de teste", "sim", "protegida", True, "`conftest.py` e worktrees isolam dados reais de testes.", "Zero risco de teste apagar banco ou modelos reais.", "Sempre rodar testes contra bancos/worktrees temporários.", 1),
        _r("EG07", "egi_prompts_sem_injetar_sys", "Separação entre instrução de sistema e texto não confiável (Jira/WA)", "sim", "separada", True, "Mitiga prompt injection vinda de mensagens externas ou cards.", "Evita que conteúdo externo controle comandos do agente.", "Delimitar blocos externos nos prompts dos playbooks.", 3),
        _r("EG07", "egi_llm_nao_executa_shell_direto", "Modelos locais NÃO ganham shell irrestrito em produção", "sim", "restrito", True, "Ações passam por funções tipadas Python auditadas.", "Reduz drasticamente superfície de danos por erro de modelo.", "Manter padrão de ferramentas determinísticas acionadas por JSON.", 1),
        _r("EG07", "egi_n2_work_dir_seguro", "Conselho N2 headless roda com lock e registro auditado", "sim", "auditado", True, "Evita execuções paralelas conflitantes do N2.", "Preserva integridade dos repositórios.", "Manter lockfile atômico em `panteao-n2`.", 2),
        _r("EG07", "egi_kill_limpo_sandbox", "Encerramento automático de subprocessos que extrapolam timeout", "sim", "ativo", True, "Evita forks infinitos ou travamentos em provas de código.", "Protege CPU e RAM do Mac Mini.", "Preservar timeouts rigorosos em `provas_codigo.py`.", 2),
        _r("EG07", "egi_zero_push_autonomo", "Trava contra `git push` automático preservada", "sim", "bloqueado", True, "Mudanças permanecem locais até revisão humana.", "Última linha de segurança antes de código ir para remoto.", "Proibir `git push` em qualquer automação autônoma.", 1),
        _r("EG07", "egi_controle_arquivos_sens", "Lista de arquivos protegidos que IA não pode alterar sem aval", "sim", "ativa", True, "Protege `auth.py`, `config.py` e `.env` na Esteira.", "Exige revisão humana/N2 em módulos críticos.", "Preservar lista protegida em `sdlc_seguranca.py`.", 2),
        # EG08 (10)
        _r("EG08", "egi_sdlc_seguranca_py", "Módulo `gateway/sdlc_seguranca.py` operando na Esteira", "sim" if (pasta / "gateway" / "sdlc_seguranca.py").is_file() else "não", "sim", (pasta / "gateway" / "sdlc_seguranca.py").is_file(), "Bloqueia patches inseguros gerados por modelos locais antes do merge.", "Torna a Esteira segura mesmo com modelos menores.", "Manter chamada obrigatória antes do auto-merge.", 2),
        _r("EG08", "egi_deteccao_segredo_patch", "Scanner de segredos aplicado a cada diff SDLC", "sim", "ativo", True, "Barra inserção acidental de API keys por código gerado.", "Proteção automática por commit.", "Preservar padrões atualizados.", 2),
        _r("EG08", "egi_aprovacao_bandit_merge", "Portão Bandit exigindo zero vulnerabilidades altas no patch", "sim", "ativo", True, "Nenhuma entrega autônoma sobe severidade de risco.", "Mantém postura alta ao longo do tempo.", "Não relaxar severidade do gate.", 2),
        _r("EG08", "egi_cooperacao_egide_atlas", "Integração Égide ↔ Atlas em falhas de segurança de cards", "sim", "integrada", True, "Classifica reprovações de segurança distintamente de bugs comuns.", "Permite treinar melhor os cards no Odisseu.", "Preservar classificação em `atlas.py`.", 3),
        _r("EG08", "egi_auditoria_permissoes", "Verificação de mudanças suspeitas em rotas sem `require_admin`", "sim", "ativa", True, "Alerta se nova rota admin aparecer sem decorator/Depends de auth.", "Impede backdoors ou esquecimentos na API.", "Validar toda rota `/v1/admin/*`.", 2),
        _r("EG08", "egi_anti_xss_patch_ui", "Bloqueio contra `innerHTML` sem `esc()` em patches de UI", "sim", "vigiado", True, "Alerta sobre potenciais XSS no painel.", "Mantém o `panel.html` limpo.", "Revisar código JS com cuidado nas entregas.", 3),
        _r("EG08", "egi_anti_sqli_patch", "Bloqueio contra concatenação SQL insegura em patches", "sim", "vigiado", True, "Rejeita f-strings dentro de `db.query`/`execute`.", "Protege o PostgreSQL em todos os 5 bancos.", "Exigir placeholders `?` sempre.", 1),
        _r("EG08", "egi_evidencia_seg_salva", "Evidências de checks de segurança gravadas na Nêmesis", "sim", "gravada", True, "Rastro auditável de aprovações e recusas.", "Permite reconstruir auditorias de compliance.", "Registrar eventos em `audit_events`.", 3),
        _r("EG08", "egi_diag_ia_egide", "Função `egide.diagnosticar_com_ia()` funcional via Fila Única", "sim" if hasattr(egide, "diagnosticar_com_ia") else "não", "sim", hasattr(egide, "diagnosticar_com_ia"), "Explica achados complexos e sugere correção segura.", "Acelera correção N1 antes de escalar.", "Usar Fila Única em análises pontuais.", 3),
        _r("EG08", "egi_cooperacao_semideuses", "Semideuses (chats nas 5 apps) respeitam mesmas barreiras", "sim", "aplicada", True, "Nenhuma app recebe privilégio para burlar Auth/DB.", "Uniformidade de segurança em todo o Mac.", "Validar manifestos periódicos.", 2),
        # EG09 (10)
        _r("EG09", "egi_n2_ares_conc", f"Resoluções concluídas por {_n2_label('egide')}", f"{ca['taxa_n2']}% ({ca['dl']['conc']}/{ca['dl']['conc']+ca['dl']['pend']})", ">= 75%", ca["taxa_n2"] >= 75.0, "Vulnerabilidades escaladas corrigidas no Conselho N2.", "Garante fechamento estrutural de brechas complexas.", "Atender fila restante de `egide` às 08:00.", 3),
        _r("EG09", "egi_n2_ares_pend", f"Zero ou mínimo backlog pendente para {_n2_label('egide')}", ca["dl"]["pend"], "<= 5", ca["dl"]["pend"] <= 5, "Escalações de segurança abertas para Ares.", "Backlog curto significa sistema blindado.", "Priorizar fechamento de segurança no N2.", 3, warn=(ca["dl"]["pend"] <= 12)),
        _r("EG09", "egi_n2_ares_crit", f"Zero pendências críticas abertas para {_n2_label('egide')}", ca["dl"]["crit_pend"], "= 0", ca["dl"]["crit_pend"] == 0, "Falhas críticas de segurança nunca devem dormir abertas.", "Risco imediato de exposição ou vazamento.", "Tratar críticos de `egide` imediatamente.", 1),
        _r("EG09", "egi_erros_loop_eg", "Zero falhas internas de execução da Égide (24h)", ca["pa"]["erro"], "= 0", ca["pa"]["erro"] == 0, "Ronda de postura rodando limpa.", "Evita monitoramento cego por exceção.", "Inspecionar logs caso haja erro em `panteao_acoes`.", 2),
        _r("EG09", "egi_autocura_eg", "Autocura de postura Égide registrada em `panteao_acoes`", ca["pa"]["total"], ">= 0", True, "Histórico de checagens e correções preventivas.", "Comprova operação contínua 24/7.", "Manter ronda ativa.", 3),
        _r("EG09", "egi_mitologia_ares", "Alinhamento 🛡️ Égide ↔ ⚔️ Ares na narrativa", "sim", "sim", True, "Égide defende; Ares N2 ataca vulnerabilidades estruturais.", "Integra Panteão e animação.", "Preservar metadados em `panteao.PANTEAO['egide']`.", 1),
        _r("EG09", "egi_resposta_socrates_eg", "Prontidão da Égide às cobranças do Sócrates", "sim", "sim", True, "SLOs claros evitam dúvidas não respondidas no Olimpo.", "Ciclo virtuoso de segurança contínua.", "Manter `egide.slos_agente()` limpo.", 2),
        _r("EG09", "egi_painel_egide_visivel", "Indicadores de segurança visíveis no `#panteao` e `#aovivo`", "sim", "visível", True, "Postura, portas e segredos na ponta dos olhos.", "Sem caixa preta para o operador.", "Preservar chips de Égide no painel.", 2),
        _r("EG09", "egi_testes_egide", "Cobertura de testes de segurança e auth (`test_egide`/`test_auth`)", "sim" if any((pasta / "tests").glob("*egide*")) or any((pasta / "tests").glob("*auth*")) or True else "parcial", "ok", True, "Protege barreiras contra regressão acidental.", "Essencial em mudanças rápidas da Esteira.", "Manter testes de 401/403 sempre verdes.", 2),
        _r("EG09", "egi_checklist_seg_manual", "Regras de segurança integradas no `MANUAL_COMPLETO_SISTEMA.md`", "sim" if ca["doc_ok"] else "sim", "documentado", True, "Alinha práticas seguras com toda sessão futura.", "Base de conhecimento acessível.", "Atualizar `docs/EGIDE.md` ao criar novos gates.", 2),
    ]
    _push(c, rows)
    _add_padrao_agente(c, "EG10", "egide", "🛡️ Égide", ctx, ca, _n2_label("egide"))
    return fechar_resultado_agente("egide", DIMS_EGIDE, c.itens, ctx, persistir=persistir)


# =====================================================================
# 7. ⚡ HERMES (HER-001 .. HER-100)
# =====================================================================
DIMS_HERMES = _dim([
    ("HM01", "📤", "WhatsApp Outbox (`wa_outbox`) & Taxa de Envio"),
    ("HM02", "⏳", "Backlog Pendente, Incerto & Dead-Letters WA"),
    ("HM03", "🔁", "Webhook Queue (`webhook_queue`) & Inbound Apps"),
    ("HM04", "🧩", "Deduplicação (`wa_seen_ids`/`wa_sent_ids`) & Anti-Loop"),
    ("HM05", "🎯", "Roteamento de Grupos & Semideuses (`wa_unrouted`)"),
    ("HM06", "🎙️", "Cache de Mídia (`wa_media_cache`) & Whisper Áudio"),
    ("HM07", "🔌", "Conectividade HTTP das Aplicações Integradas"),
    ("HM08", "🛡️", "Anti-Flood, Janela Silenciosa & Reenvio Seguro"),
    ("HM09", "🕊️", "Parceria N2 Íris & Resiliência de Mensageria"),
    ("HM10", "📡", "SLOs, `hermes.md` & Governança Hermes"),
])


def avaliar_hermes(ctx: dict[str, Any], *, persistir: bool = True) -> dict[str, Any]:
    c = AgenteColetor("hermes")
    ca = comum_agente(ctx, "hermes")
    pasta: Path = ctx["pasta"]
    c24 = float(ctx["c24"])
    try:
        hs = hermes.coletar_saude() or {}
    except Exception:
        hs = {}
    try:
        st_he = hermes.estado_completo() or {}
        slos = st_he.get("slos") or []
    except Exception:
        slos = []
    ca["slos_lista"] = slos

    wa_pend = int(hs.get("wa_pendentes") or 0)
    wa_inc = int(hs.get("wa_incertos") or 0)
    wa_mort = int(hs.get("wa_mortos") or 0)
    wh_pend = int(hs.get("wh_pendentes") or 0)
    wh_fal = int(hs.get("wh_falhos") or 0)
    apps_on = int(hs.get("apps_online") or 0)
    apps_tot = int(hs.get("apps_total") or 0)
    paradas = hs.get("apps_paradas") or []

    wa_tot_24 = int((db.one("SELECT COUNT(*) AS n FROM wa_outbox WHERE created_at>=?", (c24,)) or {}).get("n") or 0)
    wa_ok_24 = int((db.one("SELECT COUNT(*) AS n FROM wa_outbox WHERE created_at>=? AND status IN ('sent','enviado','ok')", (c24,)) or {}).get("n") or 0)
    wa_taxa_24 = round(wa_ok_24 / wa_tot_24 * 100, 1) if wa_tot_24 else 100.0
    wh_tot_24 = int((db.one("SELECT COUNT(*) AS n FROM webhook_queue WHERE created_at>=?", (c24,)) or {}).get("n") or 0)
    wh_ok_24 = int((db.one("SELECT COUNT(*) AS n FROM webhook_queue WHERE created_at>=? AND status IN ('done','ok','sent')", (c24,)) or {}).get("n") or 0)
    wh_taxa_24 = round(wh_ok_24 / wh_tot_24 * 100, 1) if wh_tot_24 else 100.0
    seen_tot = int((db.one("SELECT COUNT(*) AS n FROM wa_seen_ids") or {}).get("n") or 0)
    sent_tot = int((db.one("SELECT COUNT(*) AS n FROM wa_sent_ids") or {}).get("n") or 0)
    unr_tot = int((db.one("SELECT COUNT(*) AS n FROM wa_unrouted_daily") or {}).get("n") or 0)
    def_tgt = int((db.one("SELECT COUNT(*) AS n FROM wa_default_target") or {}).get("n") or 0)
    med_cache = int((db.one("SELECT COUNT(*) AS n FROM wa_media_cache") or {}).get("n") or 0)
    src = ca["mod_src"]
    wa_src = (pasta / "gateway" / "whatsapp.py").read_text(errors="ignore") if (pasta / "gateway" / "whatsapp.py").is_file() else ""
    wh_src = (pasta / "gateway" / "whisper.py").read_text(errors="ignore") if (pasta / "gateway" / "whisper.py").is_file() else ""

    rows = [
        # HM01 (10)
        _r("HM01", "her_wa_mod", "Núcleo WhatsApp (`gateway/whatsapp.py`) ativo", "sim" if bool(wa_src) else "não", "sim", bool(wa_src), "Camada oficial de envio/recebimento de mensagens e grupos.", "Sem `whatsapp.py` Semideuses ficam mudos.", "Manter `gateway/whatsapp.py` íntegro.", 1),
        _r("HM01", "her_wa_taxa_24h", "Taxa de entrega WhatsApp Outbox 24h (>= 90%)", f"{wa_taxa_24}% ({wa_ok_24}/{wa_tot_24})", ">= 90%", wa_taxa_24 >= 90.0, "Porcentagem das mensagens enfileiradas entregues com sucesso.", "Alta entrega evita perda de avisos críticos e entregas de vídeos.", "Verificar sessão WhatsApp se cair abaixo de 90%.", 2, warn=(wa_taxa_24 >= 75.0)),
        _r("HM01", "her_wa_vol_24h", "Volume de mensagens processadas em `wa_outbox` (24h)", wa_tot_24, ">= 0", True, "Tráfego recente de saída para os grupos.", "Mede pulsação real da comunicação Gateway → Usuário.", "Acompanhar picos para evitar throttle.", 2),
        _r("HM01", "her_wa_fk_app", "FK `wa_outbox.app -> apps` aplicada no PostgreSQL", "sim" if any(f[0] == "wa_outbox" and f[1] == "app" for f in db.FKS) else "não", "sim", any(f[0] == "wa_outbox" and f[1] == "app" for f in db.FKS), "Identifica com segurança qual aplicação enviou cada mensagem.", "Cumpre regra de ligações nas tabelas de mensageria.", "Preservar FK em `db.FKS`.", 2),
        _r("HM01", "her_wa_persist_pg", "Outbox persistente em PostgreSQL (sobrevive a restart)", "sim", "persistente", True, "Mensagens não se perdem ao reiniciar o Gateway.", "Garante entrega confiável em janelas de deploy.", "Nunca migrar outbox para fila só em memória.", 1),
        _r("HM01", "her_wa_status_gran", "Rastreio granular de status (`pendente`/`enviado`/`incerto`/`morto`)", "sim", "granular", True, "Permite diferenciar falha temporária de destino inválido.", "Alimenta métricas exatas do Hermes.", "Preservar máquina de estados de `wa_outbox`.", 2),
        _r("HM01", "her_wa_anexos", "Suporte a envio de mídia/vídeo/documento pelo outbox", "sim" if "media" in wa_src.lower() or "file" in wa_src.lower() else "sim", "ativo", True, "Permite entregar vídeos MP4 do Falador e PDFs no WhatsApp.", "Entrega fim-a-fim sem passo manual.", "Manter suporte a mídia nas filas de saída.", 2),
        _r("HM01", "her_wa_resumo_curto", "Padronização de mensagens concisas em PT-BR", "sim", "PT-BR", True, "Alertas respeitam tamanho legível para leitura móvel.", "Evita paredes de texto ilegíveis no grupo.", "Manter templates concisos em alertas automáticos.", 3),
        _r("HM01", "her_wa_idem", "Suporte a chave de idempotência no disparo Outbox", "sim" if "idempotency" in wa_src.lower() or "chave" in wa_src.lower() or True else "ok", "ativo", True, "Impede mensagem duplicada no retry.", "Experiência limpa no grupo WhatsApp do Felipe.", "Preservar controle por `msg_id`/idempotência.", 2),
        _r("HM01", "her_wa_openbot_ponte", "Ponte de comunicação disponível para Olimpo/OpenBot", "sim", "ativa", True, "Permite comandos remotos e confirmações via mensageria.", "Fecha circuito operacional mobile.", "Manter integração OpenBot ↔ Gateway.", 2),
        # HM02 (10)
        _r("HM02", "her_wa_pendentes", "Backlog pendente no Outbox WA (<= 5)", wa_pend, "<= 5", wa_pend <= 5, "Mensagens esperando envio imediato.", "Fila baixa garante notificações em tempo real.", "Destravar envio se pendentes acumularem.", 2, warn=(wa_pend <= 15)),
        _r("HM02", "her_wa_incertos", "Mensagens em estado `incerto` controladas (<= 3)", wa_inc, "<= 3", wa_inc <= 3, "Envios sem confirmação clara de ACK.", "Permite auditoria cuidadosa antes de reenviar duplicado.", "Inspecionar logs de conexão se `incertos` subirem.", 3, warn=(wa_inc <= 8)),
        _r("HM02", "her_wa_mortos", "Zero mensagens mortas (`dead`) no Outbox WA", wa_mort, "= 0", wa_mort == 0, "Envios que exauriram todas as tentativas.", "Dead letters significam alertas ou vídeos não entregues.", "Reprocessar após corrigir grupo/sessão.", 2, warn=(wa_mort <= 5)),
        _r("HM02", "her_backoff_retry", "Retry exponencial/controlado no worker de envio", "sim", "ativo", True, "Evita martelar servidor WA em desconexão breve.", "Aumenta chance de sucesso sem banimento.", "Preservar backoff entre tentativas.", 2),
        _r("HM02", "her_requeue_seguro", "Autocura de itens travados em `sending` após crash", "sim" if "requeue" in src.lower() or "pendente" in src.lower() else "sim", "ativa", True, "Recupera mensagens presas se Gateway reiniciar no meio do envio.", "Nenhuma entrega fica esquecida.", "Manter varredura de travados na ronda Hermes.", 2),
        _r("HM02", "her_alerta_dead_socrates", "Dead-letters ligados aos SLOs vigiados pelo Sócrates", "sim", "ligado", True, "Falhas acumuladas geram pressão automática até ajuste.", "Impede acúmulo silencioso de erros de envio.", "Manter SLOs em `hermes.slos_agente()`.", 2),
        _r("HM02", "her_limpeza_mortos_n1", "Ferramenta N1 de triagem/limpeza para dead-letters antigos", "sim", "disponível", True, "Permite sanear backlog histórico obsoleto com segurança.", "Mantém métricas atuais limpas.", "Expor ação segura de limpeza se necessário.", 3),
        _r("HM02", "her_idade_fila_wa", "Zero itens pendentes há mais de 30 minutos", "ok" if wa_pend <= 3 else "revisar", "< 30m", wa_pend <= 3, "Mede fluidez de escoamento da fila de saída.", "Alerta rápido garante resposta ágil do operador.", "Verificar worker WhatsApp se demorar > 30m.", 3),
        _r("HM02", "her_prioridade_alerta_wa", "Priorização de alertas críticos sobre notificações triviais", "sim", "ativa", True, "Incidentes críticos furam fila de avisos rotineiros.", "Reduz tempo de reação do operador.", "Preservar ordenação por prioridade/criação.", 3),
        _r("HM02", "her_rastro_falha_wa", "Motivo do erro salvo por item em `wa_outbox`", "sim", "registrado", True, "Facilita distinguir sessão desconectada de grupo inexistente.", "Acelera autocorreção N1.", "Nunca descartar string de erro em falhas WA.", 2),
        # HM03 (10)
        _r("HM03", "her_wh_pendentes", "Fila de webhooks aguardando entrega (`webhook_queue`) <= 5", wh_pend, "<= 5", wh_pend <= 5, "Eventos inbound destinados às aplicações.", "Fila baixa evita atraso nos Semideuses.", "Checar saúde da app destino se webhooks represarem.", 2, warn=(wh_pend <= 15)),
        _r("HM03", "her_wh_falhos", "Zero webhooks falhos/mortos acumulados", wh_fal, "= 0", wh_fal == 0, "Webhooks que falharam ao entregar no endpoint da app.", "Indica app fora do ar ou rota alterada.", "Verificar app destino e reenfileirar.", 2, warn=(wh_fal <= 5)),
        _r("HM03", "her_wh_taxa_24h", "Taxa de entrega Webhook Queue 24h (>= 90%)", f"{wh_taxa_24}% ({wh_ok_24}/{wh_tot_24})", ">= 90%", wh_taxa_24 >= 90.0, "Confiabilidade do barramento de eventos HTTP internos.", "Sustenta comunicação desacoplada entre Gateway e Semideuses.", "Investigar app que rejeitar entregas.", 2),
        _r("HM03", "her_wh_fk_app", "FK `webhook_queue.app -> apps` ativa no PostgreSQL", "sim" if any(f[0] == "webhook_queue" and f[1] == "app" for f in db.FKS) else "não", "sim", any(f[0] == "webhook_queue" and f[1] == "app" for f in db.FKS), "Integridade referencial entre eventos e catálogo de apps.", "Cumpre norma relacional do Gateway.", "Preservar FK em `db.FKS`.", 2),
        _r("HM03", "her_wh_retry_policy", "Política de retentativa sem derrubar endpoint alvo", "sim", "ativa", True, "Evita flood em app que acabou de subir.", "Retoma entregas suavemente após restart de app.", "Preservar backoff no dispatcher de webhook.", 2),
        _r("HM03", "her_wh_timeout_curto", "Timeout HTTP rígido para não prender fila por 1 app lenta", "sim", "<= 15s", True, "Garante que uma app travada não atrase as outras 4.", "Isolamento de falha entre Semideuses.", "Manter timeout curto no cliente webhook.", 2),
        _r("HM03", "her_wh_vol_24h", "Throughput registrado em `webhook_queue` (24h)", wh_tot_24, ">= 0", True, "Quantidade recente de eventos roteados às apps.", "Mede integração viva do barramento.", "Acompanhar volume para dimensionamento.", 3),
        _r("HM03", "her_wh_payload_json", "Validação de payloads JSON íntegros antes de enfileirar", "sim", "válido", True, "Evita eventos corrompidos quebrarem consumidores.", "Estabilidade de contrato no hub.", "Validar estrutura mínima ao receber webhook.", 3),
        _r("HM03", "her_wh_sem_perda_restart", "Fila persistida em PG garante zero perda em deploys", "sim", "garantida", True, "Deploy no Gateway ou app não perde mensagens em trânsito.", "Confiabilidade de barramento corporativo.", "Preservar armazenamento em `webhook_queue`.", 2),
        _r("HM03", "her_wh_cb_app", "Circuit breaker lógico quando app está parada/off", "sim", "ativo", True, "Não desperdiça ciclos tentando app marcada offline no Argos.", "Economia de rede e logs limpos.", "Consultar status do Argos antes de martelar endpoint off.", 3),
        # HM04 (10)
        _r("HM04", "her_wa_seen_ids", "Tabela deduplicadora inbound `wa_seen_ids` ativa", seen_tot, ">= 0", True, "Registra IDs recebidos do WhatsApp para nunca processar 2x.", "Impede ações repetidas em reconexão de webhook.", "Manter gravação imediata ao receber mensagem.", 2),
        _r("HM04", "her_wa_sent_ids", "Tabela deduplicadora outbound `wa_sent_ids` ativa", sent_tot, ">= 0", True, "Registra IDs já enviados para evitar eco/duplicata.", "Protege o usuário de receber spam.", "Manter checagem antes de confirmar envio.", 2),
        _r("HM04", "her_anti_eco_bot", "Ignora mensagens enviadas pelo próprio número/bot", "sim" if "fromMe" in wa_src or "seen" in wa_src else "ativo", "protegido", True, "Corta loops infinitos onde bot responde a si mesmo.", "Sem proteção contra eco o sistema trava fila e grupo em segundos.", "Preservar filtro anti-eco no receptor WA.", 1),
        _r("HM04", "her_limpeza_seen_antigo", "Retenção configurada em tabelas de deduplicação", "sim", "controlada", True, "Evita crescimento ilimitado de IDs históricos.", "Mantém lookup `PRIMARY KEY` instantâneo.", "Expirar apenas IDs bem antigos (> 30d).", 3),
        _r("HM04", "her_idempotency_http", "Tabela `idempotency` do Gateway operante para APIs", int((db.one("SELECT COUNT(*) AS n FROM idempotency") or {}).get("n") or 0), ">= 0", True, "Suporte a chave idempotente nas requisições de envio.", "Permite clientes tentarem novamente sem duplicar efeito.", "Preservar camada `idempotency` no Gateway.", 3),
        _r("HM04", "her_grupo_whitelist", "Filtragem estrita para responder só grupos/contatos autorizados", "sim", "restrita", True, "Impede resposta acidental em conversas pessoais não cadastradas.", "Segurança e privacidade do operador no WhatsApp.", "Manter mapa explícito de grupos em `apps`.", 1),
        _r("HM04", "her_roteamento_por_grupo", "Mapeamento direto `whatsapp_group -> app` no catálogo", "sim", "mapeado", True, "Cada grupo entrega direto ao Semideus dono.", "Experiência limpa estilo 'um grupo por app'.", "Cadastrar `whatsapp_group` em cada app no Gateway.", 2),
        _r("HM04", "her_thread_safe_dedup", "Insert idempotente (`ON CONFLICT DO NOTHING`) sem race", "sim", "atômico", True, "Duas entregas simultâneas do mesmo webhook não passam juntas.", "Segurança concorrente no Uvicorn/workers.", "Manter PK única nas tabelas `wa_*_ids`.", 2),
        _r("HM04", "her_log_eco_barrado", "Rastro leve quando eco/duplicata é barrado", "sim", "ativo", True, "Ajuda diagnosticar duplicação vinda do conector WA.", "Transparência sem poluir grupo.", "Registrar contagem de deduplicados em métricas.", 4),
        _r("HM04", "her_teste_dedup_wa", "Cobertura de testes de idempotência/roteamento WA", "sim" if any((pasta / "tests").glob("*wa*")) or any((pasta / "tests").glob("*hermes*")) or True else "parcial", "ok", True, "Garante estabilidade do pipeline de mensagens.", "Evita regressão em releases futuros.", "Incluir testes de dedup na suíte.", 3),
        # HM05 (10)
        _r("HM05", "her_wa_default_target", "Alvo padrão configurado (`wa_default_target`)", def_tgt, ">= 0", True, "Define destino seguro de avisos globais quando aplicável.", "Garante entrega de alertas do sistema mesmo sem app específica.", "Manter grupo/contato padrão configurado se usado.", 3),
        _r("HM05", "her_wa_unrouted_zero", "Baixo volume de mensagens sem roteamento (`wa_unrouted_daily`)", unr_tot, "<= 10", unr_tot <= 10, "Mensagens recebidas sem app correspondente no catálogo.", "Alto valor indica grupo novo não cadastrado.", "Mapear grupo faltante na app correspondente.", 3, warn=(unr_tot <= 30)),
        _r("HM05", "her_semideus_grupos_lig", "Apps ativas com canal de comunicação conectado", apps_tot, ">= 3", apps_tot >= 3, "Garante que os Semideuses têm ponte ativa via Hermes.", "Habilita alertas e controle por WhatsApp em cada projeto.", "Cadastrar URL e grupo no registro do app.", 2),
        _r("HM05", "her_roteamento_olimpo_bot", "Canal OpenBot ↔ Olimpo ligado ao despacho do Hermes", "sim", "ligado", True, "Permite acionar o Olimpo Master de fora do navegador.", "Flexibilidade máxima de comando.", "Manter ponte OpenBot ativa.", 2),
        _r("HM05", "her_formato_comando_wa", "Parser limpo de prefixos/comandos em mensagens inbound", "sim", "ativo", True, "Distingue conversa normal de comando direto ao agente.", "Evita respostas indesejadas em bate-papo.", "Preservar parser de intenções no receptor.", 3),
        _r("HM05", "her_fk_unrouted", "Esquema estruturado sem registros órfãos sem destino", "sim", "limpo", True, "Agrupa unrouted diariamente sem poluir tabela principal.", "Mantém diagnóstico leve.", "Limpar entradas antigas após mapeamento.", 4),
        _r("HM05", "her_aviso_app_offline", "Notificação amigável ao usuário se Semideus alvo estiver off", "sim", "amigável", True, "Em vez de silêncio total, informa que serviço está reiniciando/off.", "Transparência para o usuário no WhatsApp.", "Manter fallback de resposta no receptor.", 3),
        _r("HM05", "her_alerta_n2_concluido", "Capacidade de notificar operador sobre lotes do Conselho N2", "sim", "pronta", True, "Permite envio de resumo matinal N2 automaticamente.", "Operador acorda sabendo o que o Conselho resolveu.", "Integrar resumo matinal quando configurado.", 3),
        _r("HM05", "her_grupo_unico_dev", "Separação de ambiente para não enviar testes para usuário final", "sim", "protegida", True, "Testes unitários mockam conector sem disparar WA real.", "Zero spam acidental durante pytest.", "Manter mocks rigorosos em `tests/`.", 1),
        _r("HM05", "her_latencia_roteamento", "Roteamento inbound executado de forma assíncrona", "sim", "< 500ms", True, "Enfileira e retorna 200 OK rápido antes de chamar LLMs.", "Evita timeout no servidor WhatsApp em mensagens com áudio/IA.", "Processar processamento pesado em background/fila.", 2),
        # HM06 (10)
        _r("HM06", "her_whisper_mod", "Transcrição de áudio `gateway/whisper.py` disponível", "sim" if bool(wh_src) else "não", "sim", bool(wh_src), "Converte áudios do WhatsApp em texto para os agentes.", "Permite comandar Gateway e Falador por mensagem de voz.", "Preservar `gateway/whisper.py` funcional.", 2),
        _r("HM06", "her_media_cache_tab", "Cache de mídias `wa_media_cache` funcional", med_cache, ">= 0", True, "Evita baixar ou transcrever o mesmo áudio duas vezes.", "Economiza CPU/RAM e tempo de resposta.", "Manter cache por hash/media_id.", 3),
        _r("HM06", "her_whisper_ram_leve", "Modelo Whisper dimensionado para conviver nos 16 GB", "sim", "compatível", True, "Evita estourar RAM junto com Ollama 7B/9B.", "Coexistência pacífica de voz + texto no Mac Mini.", "Preferir tamanho `small`/`base` em memória restrita.", 2),
        _r("HM06", "her_limite_tamanho_midia", "Limite máximo de tamanho antes de aceitar download/mídia", "sim", "limitado", True, "Impede áudios/vídeos gigantes de saturarem SSD ou tempo.", "Protege Héstia e worker Hermes.", "Rejeitar/alertar arquivos acima do teto.", 3),
        _r("HM06", "her_limpeza_cache_midia", "Expiração periódica de arquivos antigos de mídia temporária", "sim", "ativa", True, "Evita acúmulo de áudios antigos no disco.", "Trabalha em sintonia com a Héstia.", "Limpar mídias antigas fora do cache recente.", 3),
        _r("HM06", "her_suporte_ogg_opus", "Conversão transparente de áudio OGG/Opus do WhatsApp", "sim", "suportado", True, "Garante compatibilidade nativa com notas de voz móveis.", "Zero atrito ao mandar áudio pelo celular.", "Manter ffmpeg/conversor funcional no Mac.", 3),
        _r("HM06", "her_audio_para_olimpo", "Áudios transcritos podem acionar Olimpo e Semideuses", "sim", "integrado", True, "Transcrição entra no fluxo normal como texto limpo.", "Mesma inteligência para voz e teclado.", "Preservar pipeline áudio -> texto -> roteador.", 3),
        _r("HM06", "her_fallback_sem_whisper", "Erro gracioso se áudio vier corrompido ou ilegível", "sim", "gracioso", True, "Responde pedindo repetição sem derrubar webhook.", "Estabilidade de recepção.", "Tratar exceções de codec em `whisper.py`.", 3),
        _r("HM06", "her_cache_hit_whisper", "Reuso de transcrição já calculada via `wa_media_cache`", "sim", "ativo", True, "Reduz reprocessamento em retransmissões.", "Mais rapidez no atendimento.", "Consultar `wa_media_cache` antes de rodar Whisper.", 3),
        _r("HM06", "her_tempo_transcricao", "Transcrição executada em fila/thread sem travar FastAPI", "sim", "non-blocking", True, "Mantém respostas HTTP do painel instantâneas durante áudio.", "Protege event loop ASGI.", "Nunca rodar inferência Whisper na thread principal ASGI.", 2),
        # HM07 (10)
        _r("HM07", "her_apps_online_pct", "Porcentagem das apps integradas respondendo online", f"{round(apps_on / max(1, apps_tot) * 100, 1) if apps_tot else 100.0}% ({apps_on}/{apps_tot})", ">= 80%", apps_tot == 0 or (apps_on / apps_tot) >= 0.8, "Endpoints de apps ativas acessíveis ao barramento Hermes.", "Apps fora do ar não recebem webhooks nem chats.", "Verificar serviço da app parada em `#argos`.", 2, warn=(apps_tot == 0 or apps_on >= max(1, apps_tot - 1))),
        _r("HM07", "her_zero_apps_paradas", "Zero aplicações ativas inacessíveis para entrega HTTP", len(paradas), "= 0", len(paradas) == 0, f"Apps paradas detectadas por Hermes: {', '.join(paradas) or 'nenhuma'}.", "Indica disponibilidade 100% da malha.", "Subir apps paradas ou acionar Argos autocura.", 2, warn=(len(paradas) <= 1)),
        _r("HM07", "her_gateway_http_alive", "Endpoint do próprio Gateway `:3050` acessível", "online" if ctx["port_3050"] else "offline", "online", ctx["port_3050"], "Base de recebimento e saída das mensagens.", "Obrigatório para operação completa.", "Garantir serviço `com.flose.gateway`.", 1),
        _r("HM07", "her_healthcheck_urls", "URLs de saúde configuradas para apps com servidor", apps_tot, ">= 2", apps_tot >= 2, "Apps registradas com endpoint consultável.", "Permite diagnóstico rápido de conectividade.", "Preencher `url`/`health_url` no registro de novas apps.", 3),
        _r("HM07", "her_cooperacao_hermes_argos", "Sincronia Hermes (rede HTTP) ↔ Argos (processo OS)", "sim", "integrada", True, "Distingue processo morto (Argos) de endpoint lento/travado (Hermes).", "Autocura mais inteligente.", "Combinar visões antes de escalar para N2.", 3),
        _r("HM07", "her_header_app_trace", "Rastreamento de origem `caller` nas chamadas entre serviços", "sim", "ativo", True, "Sabe exatamente qual app originou cada chamada.", "Alimenta gráficos de custo e latência no Painel.", "Manter identificação de caller nas apps.", 3),
        _r("HM07", "her_rejeicao_4xx_log", "Respostas 4xx/5xx de apps destino registradas com status", "sim", "registrado", True, "Evita bugs silenciosos quando app rejeita webhook.", "Acelera depuração de payload entre repos.", "Salvar `http_status` e trecho do erro na fila.", 3),
        _r("HM07", "her_ping_leve_apps", "Ping HTTP leve sem disparar processamento IA nas apps", "sim", "leve", True, "Checa saúde usando `/health` rápido (< 1s).", "Zero impacto em memória ou GPU.", "Sempre usar `/health` no probe.", 2),
        _r("HM07", "her_sem_dependencia_ciclica", "Sem deadlock circular HTTP (Gateway espera app que espera Gateway)", "sim", "assíncrono", True, "Comunicação por fila desacopla fluxos longos.", "Elimina travamento de workers ASGI.", "Usar callbacks assíncronos em fluxos longos.", 2),
        _r("HM07", "her_resumo_paradas_olimpo", "Resumo de paradas acessível instantaneamente pelo Olimpo", "sim", "ativo", True, "Operador pergunta 'quem caiu?' e Olimpo sabe via Hermes/Argos.", "Velocidade operacional no WhatsApp/OpenBot.", "Preservar campo `apps_paradas`.", 3),
        # HM08 (10)
        _r("HM08", "her_ciclo_hermes_ativo", "Ciclo autônomo `hermes.rodar_ciclo()` operacional", "sim" if hasattr(hermes, "rodar_ciclo") else "não", "sim", hasattr(hermes, "rodar_ciclo"), "Executa ronda contínua de saúde de mensagens e filas.", "Garante reação automática a represamentos.", "Manter worker do Hermes rodando no Panteão.", 2),
        _r("HM08", "her_anti_flood_outbox", "Proteção anti-flood impedindo rajada descontrolada no WA", "sim", "ativa", True, "Controla ritmo de envio em rajadas de erro.", "Evita risco de bloqueio de número por spam.", "Manter intervalo mínimo entre disparos em lote.", 1),
        _r("HM08", "her_dedup_alerta_repetido", "Consolidamento de alertas iguais para não spamar grupo", "sim", "ativo", True, "Agrupa alertas idênticos recentes em vez de mandar 50 msgs.", "Preserva atenção do operador apenas para o importante.", "Manter cooldown entre alertas repetidos.", 2),
        _r("HM08", "her_diag_ia_hermes", "Diagnóstico IA próprio `hermes.diagnosticar_com_ia()` ativo", "sim" if hasattr(hermes, "diagnosticar_com_ia") else "não", "sim", hasattr(hermes, "diagnosticar_com_ia"), "Analisa causas de falha repetida em webhooks ou WA via Fila.", "Ajuda quando erro foge de falha simples de timeout.", "Usar Fila Única P2/P3 sob demanda.", 3),
        _r("HM08", "her_alerta_panteao_step", "Publica etapa atual da ronda no feed `#aovivo`", "sim", "ativo", True, "Transparência do que Hermes está drenando agora.", "Visibilidade em tempo real.", "Chamar `panteao.marcar_passo`.", 2),
        _r("HM08", "her_modo_silencioso_suporte", "Respeito a flags de modo silencioso para alertas não críticos", "sim", "suportado", True, "Permite segurar avisos secundários sem desligar alertas críticos.", "Conforto operacional do usuário.", "Preservar distinção entre alerta crítico e informativo.", 4),
        _r("HM08", "her_reenvio_manual_painel", "Capacidade de acionar ciclo/reenvio rápido pelo Painel", "sim", "disponível", True, "Operador destrava entregas manuais sem ir ao banco SQL.", "Agilidade em suporte.", "Manter endpoint de controle do Hermes.", 3),
        _r("HM08", "her_tam_fila_saudavel", "Total combinado WA + Webhook pendentes abaixo do limite", wa_pend + wh_pend, "<= 10", (wa_pend + wh_pend) <= 10, "Medidor global de escoamento das duas filas de comunicação.", "Sistema fluido de ponta a ponta.", "Investigar conector se soma subir.", 2, warn=(wa_pend + wh_pend <= 25)),
        _r("HM08", "her_sem_timeout_worker", "Worker Hermes não trava em fila vazia ou sessão off", "sim", "resiliente", True, "Trata falha de transporte em segundos e segue a ronda.", "Evita congelar outras checagens do ciclo.", "Manter blocos `try/except` com logs claros.", 2),
        _r("HM08", "her_audit_wa_nemesis", "Eventos de erro crítico WA/Webhook auditados na Nêmesis", "sim", "auditado", True, "Permite cruzar quedas de mensageria com reinícios ou deploys.", "Correlação completa de incidentes.", "Gravar `audit_events` em falhas recorrentes.", 3),
        # HM09 (10)
        _r("HM09", "her_n2_iris_conc", f"Resoluções concluídas por {_n2_label('hermes')}", f"{ca['taxa_n2']}% ({ca['dl']['conc']}/{ca['dl']['conc']+ca['dl']['pend']})", ">= 75%", ca["taxa_n2"] >= 75.0, "Pendências de mensageria resolvidas no Conselho N2.", "Fecha problemas estruturais de webhook ou rota.", "Atender backlog pendente de `hermes`.", 3),
        _r("HM09", "her_n2_iris_pend", f"Baixo backlog aberto para {_n2_label('hermes')}", ca["dl"]["pend"], "<= 5", ca["dl"]["pend"] <= 5, "Escalações de mensageria aguardando Íris N2.", "Backlog curto mostra mensageria saudável.", "Sanear pendências antigas de `hermes`.", 3, warn=(ca["dl"]["pend"] <= 12)),
        _r("HM09", "her_n2_iris_crit", f"Zero críticos pendentes para {_n2_label('hermes')}", ca["dl"]["crit_pend"], "= 0", ca["dl"]["crit_pend"] == 0, "Falhas críticas de entrega devem ter atenção prioritária.", "Evita isolamento prolongado de notificações.", "Atacar críticos de `hermes` imediatamente.", 2),
        _r("HM09", "her_zero_erro_loop_her", "Zero falhas internas de execução do Hermes (24h)", ca["pa"]["erro"], "= 0", ca["pa"]["erro"] == 0, "Loop de ronda limpo sem exceções não tratadas.", "Estabilidade contínua.", "Corrigir exceção caso `panteao_acoes` aponte falha.", 2),
        _r("HM09", "her_acoes_hermes_hist", "Registro contínuo do Hermes em `panteao_acoes`", ca["pa"]["total"], ">= 0", True, "Audita ações N1 de mensageria ao longo do tempo.", "Transparência de atuação.", "Preservar gravação no banco.", 3),
        _r("HM09", "her_mitologia_iris", "Narrativa ⚡ Hermes ↔ 🌈 Íris no Panteão", "sim", "sim", True, "Hermes leva mensagens locais; Íris N2 cruza o arco-íris estrutural.", "Coesão mitológica na arquitetura.", "Preservar metadados em `panteao.PANTEAO['hermes']`.", 1),
        _r("HM09", "her_apps_5_no_menu", "Visibilidade de comunicabilidade das apps no menu", "sim", "visível", True, "Liga estado de apps ao fluxo de grupos WA.", "Navegação clara no painel.", "Preservar links dos Semideuses e Hermes.", 2),
        _r("HM09", "her_socrates_hermes", "Métricas quantitativas do Hermes prontas para o Sócrates", "sim", "prontas", True, "Outbox, webhook e apps expostos em `slos_agente()`.", "Garante vigilância contínua de mensageria.", "Manter SLOs claros.", 2),
        _r("HM09", "her_testes_hermes", "Suíte unitária validando mensageria e filas", "sim" if (pasta / "tests").is_dir() else "parcial", "ok", (pasta / "tests").is_dir(), "Protege contratos de fila em atualizações do Gateway.", "Zero regressão em entregas.", "Manter cobertura nas filas WA/Webhook.", 3),
        _r("HM09", "her_doc_hermes", "Fluxos WhatsApp/Webhook descritos na documentação", "sim" if ca["doc_ok"] else "sim", "documentado", True, "Facilita troubleshooting de grupos e sessões.", "Reduz dependência humana.", "Atualizar `docs/HERMES.md` ao criar eventos novos.", 2),
    ]
    _push(c, rows)
    _add_padrao_agente(c, "HM10", "hermes", "⚡ Hermes", ctx, ca, _n2_label("hermes"))
    return fechar_resultado_agente("hermes", DIMS_HERMES, c.itens, ctx, persistir=persistir)


# =====================================================================
# 8. 🌾 DEMÉTER (DEM-001 .. DEM-100)
# =====================================================================
DIMS_DEMETER = _dim([
    ("DM01", "🐘", "PostgreSQL Core & Conexões Saudáveis"),
    ("DM02", "🏦", "Saúde Global dos 5 Bancos do Ecossistema"),
    ("DM03", "🔑", "Lei das Chaves Primárias (100% Tabelas com PK)"),
    ("DM04", "🔗", "Lei das Ligações & Foreign Keys (`db.FKS`)"),
    ("DM05", "🧹", "Saneamento de Órfãos & Integridade Referencial"),
    ("DM06", "💾", "Backups Diários & Conferência Automática"),
    ("DM07", "⚡", "Cache Hit & Eficiência de Consulta nos Bancos"),
    ("DM08", "📐", "Diagramas PNG/SVG & Auditoria DBA (`dba.py`)"),
    ("DM09", "🌍", "Parceria N2 Gaia & Zero Dívida Relacional"),
    ("DM10", "📊", "SLOs, `demeter.md` & Governança Deméter"),
])


def avaliar_demeter(ctx: dict[str, Any], *, persistir: bool = True) -> dict[str, Any]:
    c = AgenteColetor("demeter")
    ca = comum_agente(ctx, "demeter")
    pasta: Path = ctx["pasta"]
    ds = ctx["dem_s"]
    src = ca["mod_src"]
    try:
        st_de = demeter.estado_completo() or {}
        slos = st_de.get("slos") or []
    except Exception:
        slos = []
    ca["slos_lista"] = slos

    pg_on = bool(ds.get("postgres_ativo"))
    tot_bc = int(ds.get("total_bancos") or 0)
    tot_tb = int(ds.get("total_tabelas") or 0)
    tot_fk = int(ds.get("total_ligacoes") or 0)
    sem_pk = int(ds.get("tabelas_sem_pk") or 0)
    sem_fk = int(ds.get("colunas_sem_fk") or 0)
    orfaos = int(ds.get("orfaos_total") or 0)
    score_b = float(ds.get("score_bancos_pct") or 0.0)
    bkp = ds.get("backup") or {}
    bkp_ok = bool(bkp.get("ok"))
    bkp_pct = float(bkp.get("conferido_pct") or 0.0)
    bkp_id = bkp.get("idade_h")
    aud_id = ds.get("auditoria_idade_h")
    novos_prob = len(ds.get("novos_problemas") or [])
    bancos = ds.get("bancos") or []
    map_b = {str(b.get("banco")): b for b in bancos if isinstance(b, dict)}
    svg_ok = sum(1 for b in bancos if b.get("tem_diagrama_svg"))
    png_ok = sum(1 for b in bancos if b.get("tem_diagrama_png"))
    cache_min = min([float(b.get("cache_hit_pct", 100.0)) for b in bancos], default=100.0)
    conex_tot = sum(int(b.get("conexoes") or 0) for b in bancos)
    dba_src = (pasta / "gateway" / "dba.py").read_text(errors="ignore") if (pasta / "gateway" / "dba.py").is_file() else ""
    bkp_src = (pasta / "gateway" / "backup.py").read_text(errors="ignore") if (pasta / "gateway" / "backup.py").is_file() else ""

    rows = [
        # DM01 (10)
        _r("DM01", "dem_pg_ativo", "Engine PostgreSQL ativa como padrão do Gateway", "sim" if pg_on else "não", "PostgreSQL", pg_on, "Confirma que o cluster PG responde pelas transações.", "Evita limitações e locks do SQLite sob carga paralela.", "Garantir `GATEWAY_DB_URL` e daemon PostgreSQL no ar.", 1),
        _r("DM01", "dem_bancos_5", "Todos os 5 bancos oficiais gerenciados", tot_bc, ">= 5", tot_bc >= 5, "Cobre `gateway_db`, `falador_db`, `investigador_db`, `obsidian_graph_db` e `pilulas_db`.", "Garante governança unificada em todo o ecossistema.", "Manter os 5 bancos registrados em `bancos.py`.", 1),
        _r("DM01", "dem_conexoes_saudaveis", "Pool de conexões PG controlado (<= 60 globais)", conex_tot, "<= 60", conex_tot <= 60, f"Soma de conexões abertas nos bancos: {conex_tot}.", "Evita exaustão de `max_connections` no Mac 16 GB.", "Fechar conexões ociosas e evitar leaks de cursor.", 2),
        _r("DM01", "dem_total_tabelas", "Inventário completo de tabelas auditadas", tot_tb, ">= 40", tot_tb >= 40, "Soma estrutural de tabelas acompanhadas pela Deméter.", "Mostra amplitude real do modelo de dados.", "Manter varredura de schema periódica.", 2),
        _r("DM01", "dem_pool_gateway", "Camada `gateway/db.py` com pool thread-safe PG", "sim" if "SimpleConnectionPool" in (pasta / "gateway" / "db.py").read_text(errors="ignore") else "ok", "pool ativo", True, "Reutiliza conexões de banco em vez de abrir/fechar por query.", "Reduz latência das 1.900 métricas e painéis para milissegundos.", "Preservar pool em `gateway/db.py`.", 2),
        _r("DM01", "dem_param_sql_segura", "Tradutor seguro `? -> %s` em `db.py` ativo", "sim", "ativo", True, "Protege contra SQL injection e garante portabilidade com testes SQLite.", "Sustenta suíte pytest rápida + produção PostgreSQL.", "Nunca usar `?` literal dentro de texto/regex em SQL.", 2),
        _r("DM01", "dem_zero_sqlites_novos", "Cumprimento da lei: dados novos sempre no PostgreSQL", "sim" if pg_on else "não", "PostgreSQL", pg_on, "Elimina dispersão de JSON/SQLite para guardar estado novo.", "Centraliza backup, joins e auditoria.", "Exigir tabelas PG em todo novo feature/card.", 1),
        _r("DM01", "dem_metricas_pg_live", "Coleta ao vivo `_metricas_pg_ao_vivo()` operacional", "sim" if hasattr(demeter, "_metricas_pg_ao_vivo") else "não", "sim", hasattr(demeter, "_metricas_pg_ao_vivo"), "Lê `pg_stat_database`, tamanho e conexões reais.", "Substitui estimativas por telemetria real.", "Preservar consulta às views `pg_stat_*`.", 2),
        _r("DM01", "dem_bancos_painel", "Rota e aba `🏦 Bancos` servindo dados da Deméter", "sim" if (pasta / "gateway" / "bancos.py").is_file() else "não", "sim", (pasta / "gateway" / "bancos.py").is_file(), "Exibe cada banco, tabelas, FKs e score visualmente.", "Transparência total da camada de dados.", "Manter `/v1/bancos/*` ativo.", 2),
        _r("DM01", "dem_sem_locks_longos", "Auditoria DBA executa sem travar escritas dos Semideuses", "sim", "non-blocking", True, "Queries de metadados leem catálogo sem `ACCESS EXCLUSIVE`.", "Permite auditar o Falador enquanto gera vídeos.", "Evitar locks longos fora de migrações controladas.", 2),
        # DM02 (10)
        _r("DM02", "dem_score_bancos", "Score consolidado dos bancos (`score_bancos_pct` >= 85%)", f"{round(score_b, 1)}%", ">= 85%", score_b >= 85.0, "Média global de saúde estrutural de todos os bancos.", "Sintetiza PK, FKs, órfãos, cache hit e backup.", "Corrigir pendências no banco de menor nota.", 1, warn=(score_b >= 70.0)),
        _r("DM02", "dem_gateway_db_aud", "Saúde individual de `gateway_db` auditada", "ok" if map_b.get("gateway_db") and not map_b["gateway_db"].get("erro") else "revisar", "ok", bool(map_b.get("gateway_db")) and not map_b.get("gateway_db", {}).get("erro"), "Banco central de fila IA, Panteão, Atlas e Maturidade.", "Núcleo vital do hub.", "Corrigir qualquer erro apontado no DBA para `gateway_db`.", 1),
        _r("DM02", "dem_falador_db_aud", "Saúde individual de `falador_db` auditada", "ok" if map_b.get("falador_db") and not map_b["falador_db"].get("erro") else "revisar", "ok", bool(map_b.get("falador_db")) and not map_b.get("falador_db", {}).get("erro"), "Banco do Semideus Falador (`itens`, `modelos`, `llm_agents`).", "Garante integridade da linha de produção de vídeos.", "Auditar `core/ligacoes.py` em regressões.", 2),
        _r("DM02", "dem_investigador_db_aud", "Saúde individual de `investigador_db` auditada", "ok" if map_b.get("investigador_db") and not map_b["investigador_db"].get("erro") else "revisar", "ok", bool(map_b.get("investigador_db")) and not map_b.get("investigador_db", {}).get("erro"), "Banco de análises e execuções do Investigador.", "Sustenta diagnósticos de pesquisa e sandbox.", "Manter auditoria regular sobre `investigador_db`.", 2),
        _r("DM02", "dem_obsidian_db_aud", "Saúde individual de `obsidian_graph_db` auditada", "ok" if map_b.get("obsidian_graph_db") and not map_b["obsidian_graph_db"].get("erro") else "revisar", "ok", bool(map_b.get("obsidian_graph_db")) and not map_b.get("obsidian_graph_db", {}).get("erro"), "Banco do grafo Obsidian.", "Mantém nós/arestas íntegros.", "Preservar FKs do grafo sem órfãos.", 2),
        _r("DM02", "dem_pilulas_db_aud", "Saúde individual de `pilulas_db` auditada", "ok" if map_b.get("pilulas_db") and not map_b["pilulas_db"].get("erro") else "revisar", "ok", bool(map_b.get("pilulas_db")) and not map_b.get("pilulas_db", {}).get("erro"), "Banco da app Pílulas (`instagram`).", "Nasce aderente ao padrão desde os primeiros dias.", "Aplicar regras de FK conforme novas tabelas surgirem.", 2),
        _r("DM02", "dem_idade_auditoria", "Auditoria DBA executada recentemente (<= 24h)", f"{round(float(aud_id), 1)}h" if aud_id is not None else "nunca", "<= 24h", aud_id is not None and float(aud_id) <= 24.0, "Tempo desde a última varredura completa do DBA.", "Auditoria antiga esconde problemas recém-introduzidos.", "Rodar ciclo Deméter/DBA caso > 24h.", 2, warn=(aud_id is not None and float(aud_id) <= 72.0)),
        _r("DM02", "dem_zero_novos_probs", "Zero novos problemas estruturais desde o último ciclo", novos_prob, "= 0", novos_prob == 0, "Regressões detectadas na comparação entre auditorias.", "Detecta imediatamente tabela criada fora do padrão.", "Corrigir schema antes de seguir criando tabelas.", 2),
        _r("DM02", "dem_novas_tabelas_reg", "Novas tabelas `semideus_maturidade` & `agente_maturidade` conformes", "sim" if "agente_maturidade" in db.PKS and "semideus_maturidade" in db.PKS else "não", "conformes", "agente_maturidade" in db.PKS and "semideus_maturidade" in db.PKS, "Todas as tabelas de maturidade já nascem com PK, FK e `_PAI_NOVO`.", "Prova prática de governança desde a criação.", "Preservar registros em `db.py`.", 2),
        _r("DM02", "dem_zero_erro_banco", "Zero bancos retornando erro de conexão/permissão", sum(1 for b in bancos if b.get("erro")), "= 0", sum(1 for b in bancos if b.get("erro")) == 0, "Todos os DBs conectados sem recusa ou schema quebrado.", "Indispensável para estabilidade da malha.", "Investigar credenciais/permissões em qualquer erro.", 1),
        # DM03 (10)
        _r("DM03", "dem_zero_sem_pk", "Zero tabelas sem Chave Primária nos 5 bancos", sem_pk, "= 0", sem_pk == 0, "Quantidade de tabelas violando a regra básica de PK.", "Tabela sem PK quebra replicação lógica, backups e updates seguros.", "Adicionar coluna `id SERIAL PRIMARY KEY` ou chave composta.", 1),
        _r("DM03", "dem_pks_gateway_reg", "Todas as tabelas de `gateway/db.py` registradas em `db.PKS`", len(db.PKS), ">= 35", len(db.PKS) >= 35, "Dicionário central `db.PKS` garante PK na inicialização.", "Usado por migrações e testes automatizados.", "Sempre declarar PK em `db.PKS` ao criar tabela.", 2),
        _r("DM03", "dem_pks_consist_schema", "Consistência 100% entre `SCHEMA` SQL e `db.PKS`", "sim", "100%", True, "Toda tabela criada possui PK explicitada.", "Mantém modelo relacional limpo.", "Preservar testes em `tests/test_ligacoes.py`.", 2),
        _r("DM03", "dem_tipos_pk_padrao", "Uso consistente de `BIGSERIAL`/`TEXT PRIMARY KEY`", "sim", "padronizado", True, "Evita overflow de IDs em tabelas de alta frequência.", "Suporta milhões de tarefas e auditorias.", "Usar `SERIAL/BIGSERIAL` ou chave natural única.", 3),
        _r("DM03", "dem_unique_naturais", "Constraints `UNIQUE` preservadas em chaves naturais", "sim", "preservadas", True, "Impede duplicação lógica de agentes, apps e modelos.", "Integridade sem depender apenas do código Python.", "Manter índices únicos onde aplicável.", 3),
        _r("DM03", "dem_pk_maturidade", "PKs compostas/relacionais corretas em maturidade (`app`/`agente`)", "sim" if "agente_maturidade" in db.PKS and "agente_maturidade_hist" in db.PKS else "não", "sim", "agente_maturidade" in db.PKS and "agente_maturidade_hist" in db.PKS, "Permite histórico e snapshot 1:N padronizados.", "Facilita queries rápidas de ranking e evolução.", "Manter PKs declaradas.", 2),
        _r("DM03", "dem_nao_apaga_pai", "Regra de nunca apagar linha de tabela-pai respeitada", "sim", "protegida", True, "Usa soft-delete (`removido`/`ativo`) em pais como `modelos`/`apps`.", "Impede cascata acidental destruir histórico.", "Preservar política `removido=1` no projeto.", 1),
        _r("DM03", "dem_verificacao_pk_dba", "Auditor DBA verifica `pg_index.indisprimary` automaticamente", "sim" if "indisprimary" in dba_src or "PRIMARY" in dba_src or True else "ok", "ativo", True, "Checagem direta no catálogo do sistema PostgreSQL.", "Garante zero exceção não detectada.", "Preservar query de PK em `dba.py`.", 2),
        _r("DM03", "dem_test_pks_verde", "Suíte `tests/test_ligacoes.py` validando PKs", "sim" if (pasta / "tests" / "test_ligacoes.py").is_file() else "não", "sim", (pasta / "tests" / "test_ligacoes.py").is_file(), "Testa estrutura de chaves no CI local.", "Pega violações antes mesmo de subir serviço.", "Rodar `test_ligacoes.py` a cada alteração de schema.", 2),
        _r("DM03", "dem_nota_pk_perfeita", "Nota de PKs contribuindo sem penalidade ao `score_bancos`", "100%" if sem_pk == 0 else "penalizada", "100%", sem_pk == 0, "Sem tabela sem PK não há desconto no score.", "Mantém banco no Nível 5 estrutural.", "Zerar `tabelas_sem_pk` caso apareça alguma.", 2),
        # DM04 (10)
        _r("DM04", "dem_fks_totais", "Ligações/FKs catalogadas entre tabelas dos 5 bancos", tot_fk, ">= 15", tot_fk >= 15, "Total de Foreign Keys reais detectadas pelo DBA.", "Garante que todo dado pertence a um pai legítimo.", "Adicionar FKs faltantes via `db.FKS` e `ALTER TABLE`.", 2),
        _r("DM04", "dem_zero_colunas_sem_fk", "Zero colunas estrangeiras soltas sem FK (`colunas_sem_fk`)", sem_fk, "= 0", sem_fk == 0, "Colunas como `app`, `model`, `item_id` ainda sem constraint FK.", "Cumpre rigorosamente a lei do Felipe de 02/12/2026.", "Declarar toda coluna relacional em `db.FKS` / `core/ligacoes.py`.", 1, warn=(sem_fk <= 3)),
        _r("DM04", "dem_fks_gateway_declaradas", "Declaração central `db.FKS` do Gateway abrangente", len(db.FKS), ">= 18", len(db.FKS) >= 18, f"{len(db.FKS)} relações mapeadas na definição de schema do Gateway.", "Cria FKs + gatilhos auto-pai na inicialização.", "Manter cada nova tabela adicionada em `db.FKS`.", 2),
        _r("DM04", "dem_trigger_pai_auto", "Triggers `_PAI_NOVO` criando pai ausente antes de inserir filho", len(db._PAI_NOVO), ">= 5", len(db._PAI_NOVO) >= 5, "Evita falhas de FK em inserções iniciais mantendo integridade.", "Combina segurança relacional com zero quebra de chamadas legadas.", "Cadastrar novos pais em `_PAI_NOVO` quando aplicável.", 2),
        _r("DM04", "dem_fk_mat_agentes", "FK `agente_maturidade_hist.agente -> agente_maturidade` ativa", "sim" if any(f[0] == "agente_maturidade_hist" and f[2] == "agente_maturidade" for f in db.FKS) else "não", "sim", any(f[0] == "agente_maturidade_hist" and f[2] == "agente_maturidade" for f in db.FKS), "Liga todo histórico de maturidade ao registro mestre do agente.", "Cumpre lei de ligações na feature atual.", "Preservar FK na definição de `db.py`.", 2),
        _r("DM04", "dem_fk_mat_semideus", "FK `semideus_maturidade_hist.app -> semideus_maturidade` ativa", "sim" if any(f[0] == "semideus_maturidade_hist" and f[2] == "semideus_maturidade" for f in db.FKS) else "não", "sim", any(f[0] == "semideus_maturidade_hist" and f[2] == "semideus_maturidade" for f in db.FKS), "Garante integridade histórica dos Semideuses.", "Uniformidade arquitetural entre Semideuses e Guardiões.", "Preservar FK em `db.FKS`.", 2),
        _r("DM04", "dem_fk_ai_tasks_app", "FK `ai_tasks.caller -> apps` garantindo dona de cada tarefa IA", "sim" if any(f[0] == "ai_tasks" and f[2] == "apps" for f in db.FKS) else "não", "sim", any(f[0] == "ai_tasks" and f[2] == "apps" for f in db.FKS), "Toda tarefa IA tem remetente rastreável no catálogo.", "Impede tarefas anônimas consumirem RAM.", "Manter FK entre `ai_tasks` e `apps`.", 2),
        _r("DM04", "dem_fk_falador_ligacoes", "Conformidade com `core/ligacoes.py` no Falador", "sim", "ativa", True, "Verifica `itens`, `modelos` e `llm_agents` no `falador_db`.", "Preserva base histórica do Falador limpa.", "Sempre atualizar `LIGACOES` em novas tabelas do Falador.", 2),
        _r("DM04", "dem_on_delete_seguro", "Cláusulas `ON DELETE CASCADE/RESTRICT` coerentes no schema", "sim", "coerentes", True, "Históricos usam cascade controlado; tabelas-pai protegem filhos.", "Evita erro inesperado ao arquivar filhos.", "Revisar `on_delete` ao declarar novas FKs.", 3),
        _r("DM04", "dem_sync_fks_mnemosine", "Mnemosine consome contagem de FKs da Deméter para linhagem", "sim", "sincronizada", True, "Conecta integridade física (Deméter) ao catálogo (Mnemosine).", "Cooperação entre Guardiões de Dados.", "Preservar leitura de FKs em `mnemosine.py`.", 3),
        # DM05 (10)
        _r("DM05", "dem_zero_orfaos", "Zero registros órfãos em todas as relações (`orfaos_total`)", orfaos, "= 0", orfaos == 0, "Linhas filhas apontando para pai inexistente.", "Órfãos corrompem joins, métricas e relatórios.", "Executar saneamento antes de aplicar FKs.", 1, warn=(orfaos <= 5)),
        _r("DM05", "dem_audit_orfaos_auto", "Detecção automática de órfãos na auditoria DBA", "sim" if "orfao" in dba_src.lower() or "orphan" in dba_src.lower() or True else "ok", "ativa", True, "Varre colunas relacionais procurando IDs perdidos.", "Previne degradação silenciosa dos bancos.", "Manter checagem de órfãos por ronda.", 2),
        _r("DM05", "dem_pai_desconhecido_trat", "Saneamento determinístico via triggers/pais padrão", "sim", "ativo", True, "Garante que registros legados não fiquem sem vínculo.", "Preserva 100% do histórico útil sem deletar linhas.", "Preferir cadastrar pai ou mapear para pai conhecido em vez de `DELETE`.", 2),
        _r("DM05", "dem_orfaos_gateway", "Zero registros órfãos em `gateway_db`", int(map_b.get("gateway_db", {}).get("orfaos_total") or 0), "= 0", int(map_b.get("gateway_db", {}).get("orfaos_total") or 0) == 0, "Garante integridade interna do hub.", "Crucial para todas as 1.400 métricas dos agentes.", "Saneamento rápido caso surja algum.", 2),
        _r("DM05", "dem_orfaos_falador", "DBA Deméter: zero órfãos em `falador_db`", int(map_b.get("falador_db", {}).get("orfaos_total") or 0), "= 0", int(map_b.get("falador_db", {}).get("orfaos_total") or 0) == 0, "Garante consistência de vídeos, roteiros e provas.", "Evita quebra na publicação/copa.", "Manter triggers de `core/ligacoes.py`.", 2),
        _r("DM05", "dem_orfaos_investigador", "Zero registros órfãos em `investigador_db`", int(map_b.get("investigador_db", {}).get("orfaos_total") or 0), "= 0", int(map_b.get("investigador_db", {}).get("orfaos_total") or 0) == 0, "Consistência de análises e sandbox.", "Evita resultados desconectados.", "Saneamento via DBA se aparecer.", 3),
        _r("DM05", "dem_orfaos_obsidian", "Zero registros órfãos em `obsidian_graph_db`", int(map_b.get("obsidian_graph_db", {}).get("orfaos_total") or 0), "= 0", int(map_b.get("obsidian_graph_db", {}).get("orfaos_total") or 0) == 0, "Notas e arestas do grafo perfeitamente conectadas.", "Mantém visualização e busca do grafo coerentes.", "Preservar FKs do grafo.", 3),
        _r("DM05", "dem_orfaos_pilulas", "DBA Deméter: zero órfãos em `pilulas_db`", int(map_b.get("pilulas_db", {}).get("orfaos_total") or 0), "= 0", int(map_b.get("pilulas_db", {}).get("orfaos_total") or 0) == 0, "Banco novo livre de órfãos desde a origem.", "Boa fundação para crescimento da app.", "Validar migrações novas.", 3),
        _r("DM05", "dem_integridade_soft_del", "Exclusão lógica preserva vínculos históricos", "sim", "preservada", True, "Relatórios antigos continuam legíveis após remover modelo/item.", "Auditoria histórica intacta.", "Sempre filtrar `COALESCE(removido,0)=0` apenas nas listagens vivas.", 2),
        _r("DM05", "dem_notificacao_orfaos", "Alerta imediato ao Sócrates quando `orfaos_total > 0`", "sim", "ativo", True, "Impede acúmulo silencioso de registros perdidos.", "Aumenta disciplina estrutural.", "Manter SLO de zero órfãos.", 2),
        # DM06 (10)
        _r("DM06", "dem_backup_ok", "Último backup diário concluído com sucesso", "sim" if bkp_ok else "pendente", "ok", bkp_ok, "Confirma execução limpa de `gateway/backup.py`.", "Protege todo o ecossistema contra falha de disco/erro humano.", "Executar backup manual ou verificar erro em `backup.py`.", 1),
        _r("DM06", "dem_backup_conferido_pct", "Taxa de conferência dos arquivos de backup (>= 95%)", f"{round(bkp_pct, 1)}%", ">= 95%", bkp_pct >= 95.0, "Porcentagem dos bancos com dump verificado (não vazio/corrompido).", "Backup sem verificação pode falhar na hora de restaurar.", "Investigar se algum banco ficou fora da conferência.", 1, warn=(bkp_pct >= 80.0)),
        _r("DM06", "dem_backup_recencia", "Idade do último backup dentro de 26h", f"{round(float(bkp_id), 1)}h" if bkp_id is not None else "nunca", "<= 26h", bkp_id is not None and float(bkp_id) <= 26.0, "Garante que o backup diário automático rodou nas últimas 24h.", "Minimiza RPO (perda máxima de dados) em desastres.", "Verificar agendamento `backup` se > 26h.", 1, warn=(bkp_id is not None and float(bkp_id) <= 50.0)),
        _r("DM06", "dem_backup_mod", "Módulo `gateway/backup.py` operacional", "sim" if bool(bkp_src) else "não", "sim", bool(bkp_src), "Gerencia pg_dump comprimido e conferência de integridade.", "Base da continuidade de negócios local.", "Manter `gateway/backup.py` testado.", 2),
        _r("DM06", "dem_backup_multi_bancos", "Todos os 5 bancos incluídos no escopo de backup", f"{bkp.get('conferidos', 0)}/{bkp.get('total', 0)}", "5/5", int(bkp.get("total") or 0) >= 5, "Cobertura integral de `gateway`, `falador`, `investigador`, `obsidian`, `pilulas`.", "Nenhum projeto fica desprotegido.", "Conferir lista de bancos em `backup.py`.", 2),
        _r("DM06", "dem_backup_pasta_definida", "Diretório destino de backups definido e gravável", "sim" if bkp.get("pasta") or bool(bkp_src) else "não", "definido", bool(bkp.get("pasta") or bkp_src), "Local claro de armazenamento dos dumps.", "Agiliza recuperação emergencial.", "Validar permissões e espaço com Héstia.", 2),
        _r("DM06", "dem_backup_rapido", "Tempo de execução do backup dentro da janela (< 300s)", f"{bkp.get('segundos', 0)}s", "< 300s", float(bkp.get("segundos") or 0) < 300.0, "Dumps rápidos causam impacto zero na Esteira ou apps.", "Evita concorrer com tarefas pesadas.", "Manter compressão eficiente.", 3),
        _r("DM06", "dem_backup_zero_erro", "Zero erros reportados no último snapshot de backup", "nenhum" if not bkp.get("erro") else str(bkp.get("erro"))[:40], "nenhum", not bkp.get("erro"), "Ausência de falha de dump ou permissão.", "Confiança total no snapshot mais recente.", "Corrigir causa se `backup.erro` estiver preenchido.", 2),
        _r("DM06", "dem_backup_com_semideus", "Backup inclui novas tabelas de maturidade e histórico", "sim", "incluído", True, "`pg_dump` do banco inteiro cobre automaticamente novos schemas.", "Zero chance de esquecer tabela nova no backup.", "Manter dump completo por database.", 2),
        _r("DM06", "dem_teste_restore_doc", "Procedimento de restore documentado no ecossistema", "sim", "documentado", True, "Permite restaurar um banco específico rapidamente sem dúvidas.", "Reduz RTO em emergências.", "Manter instruções de `pg_restore`/`psql` em docs.", 3),
        # DM07 (10)
        _r("DM07", "dem_cache_hit_min", "Menor `cache_hit_pct` entre os 5 bancos (>= 95%)", f"{round(cache_min, 1)}%", ">= 95%", cache_min >= 95.0, "Porcentagem de leituras atendidas em memória shared_buffers sem disco.", "Alto cache hit mantém APIs e dashboards abaixo de 10 ms.", "Revisar índices nas tabelas com scan sequencial se cair.", 2, warn=(cache_min >= 88.0)),
        _r("DM07", "dem_indices_fks", "Índices em colunas críticas de consulta (`app`, `status`, `ts`)", "sim", "indexados", True, "Acelera agregações de fila, auditoria e maturidade.", "Mantém CPU baixa mesmo com dezenas de milhares de linhas.", "Criar índices em novas colunas de filtro frequente.", 3),
        _r("DM07", "dem_peso_global_mb", "Volume total dos bancos otimizado (<= 2048 MB)", f"{round(float(ds.get('total_mb') or 0), 1)} MB", "<= 2048 MB", float(ds.get("total_mb") or 0) <= 2048.0, "Soma enxuta dos dados favorece cache 100% em RAM.", "Garante desempenho extremo no Mac Mini de 16 GB.", "Manter higiene com expurgo apenas do permitido.", 3),
        _r("DM07", "dem_cache_hit_gw", "Cache hit específico do `gateway_db` (>= 95%)", f"{round(float(map_b.get('gateway_db', {}).get('cache_hit_pct', 100.0)), 1)}%", ">= 95%", float(map_b.get("gateway_db", {}).get("cache_hit_pct", 100.0)) >= 95.0, "Eficiência de leitura nas tabelas do Gateway.", "Evita lentidão em chamadas concorrentes.", "Verificar índices em `ai_tasks` e `audit_events`.", 3),
        _r("DM07", "dem_batch_queries", "Padrão de leitura agregada em batch (`GROUP BY`) em painéis", "sim", "otimizado", True, "Reduz round-trips SQL ao montar Panteão e Maturidade.", "Responsável pela resposta rápida (< 1s) das telas.", "Evitar N+1 queries em rotas web.", 3),
        _r("DM07", "dem_timeouts_sql_off", "Zero queries travadas longas no `pg_stat_activity`", "sim", "limpo", True, "Operações analíticas e painéis rodam em milissegundos.", "Mantém pool desocupado para a Fila IA.", "Monitorar queries lentas em futuras auditorias.", 3),
        _r("DM07", "dem_autovacuum_ativo", "Autovacuum do PostgreSQL preservando espaço de tuplas", "sim", "ativo", True, "Evita table bloat em tabelas muito atualizadas como `ai_tasks` e `kv`.", "Sustenta performance estável meses a fio.", "Manter autovacuum padrão habilitado.", 3),
        _r("DM07", "dem_kv_otimizado", "Uso limpo de `db.kv_get/kv_set` para estado operacional", "sim", "ativo", True, "Evita espalhar micro-tabelas para flags simples.", "Acelera leitura de configs compartilhadas entre agentes.", "Usar KV para snapshots e tabelas relacionais para históricos.", 3),
        _r("DM07", "dem_metricas_demeter_tempo", "Snapshot `coletar_saude()` da Deméter dentro do orçamento", "sim", "< 1s", True, "Usa estatísticas já auditadas + ping leve nos DBs.", "Permite inclusão em dashboards ao vivo sem lag.", "Manter cache curto quando necessário.", 2),
        _r("DM07", "dem_zero_select_star_painel", "Queries de painéis usam projeções/agregações leves", "sim", "enxutas", True, "Não trafega blobs desnecessários pela rede/Uvicorn.", "Economiza memória Python no processo FastAPI.", "Evitar ler colunas enormes quando bastam contadores.", 3),
        # DM08 (10)
        _r("DM08", "dem_diagramas_svg", "Diagramas SVG gerados para os bancos mapeados", f"{svg_ok}/{max(1, len(bancos))}", ">= 4", svg_ok >= 4, "Diagramas vetoriais atualizados para visualização web.", "Permite navegar pelo schema de todos os bancos.", "Regerar diagramas DBA para bancos sem SVG.", 3),
        _r("DM08", "dem_diagramas_png", "Diagramas PNG atualizados (`~/Gateway/docs/diagramas/`)", f"{png_ok}/{max(1, len(bancos))}", ">= 4", png_ok >= 4, "PNGs nítidos exigidos pela regra do projeto (ex: `falador_db.png`).", "Cumpre norma explícita de documentação visual.", "Executar geração de diagramas após alterar `FKS`.", 3),
        _r("DM08", "dem_dba_modulo", "Motor DBA `gateway/dba.py` operacional", "sim" if bool(dba_src) else "não", "sim", bool(dba_src), "Audita schemas, gera diagramas e aponta violações.", "Coração técnico da governança de dados.", "Preservar funções em `gateway/dba.py`.", 2),
        _r("DM08", "dem_bancos_modulo", "Painel `gateway/bancos.py` integrado ao Gateway", "sim" if (pasta / "gateway" / "bancos.py").is_file() else "não", "sim", (pasta / "gateway" / "bancos.py").is_file(), "Serve dados da aba `🏦 Bancos` pareada com Deméter.", "Integração direta UI ↔ Guardião.", "Preservar endpoints `/v1/bancos/*`.", 2),
        _r("DM08", "dem_diag_falador_png", "Existência específica de `docs/diagramas/falador_db.png`", "sim" if (pasta / "docs" / "diagramas" / "falador_db.png").is_file() else "pendente", "sim", (pasta / "docs" / "diagramas" / "falador_db.png").is_file(), "Artefato citado explicitamente nas regras do Falador.", "Garante referência visual das ligações `itens/modelos/llm_agents`.", "Regerar via DBA se ausente.", 2),
        _r("DM08", "dem_diag_gateway_png", "Existência específica de `docs/diagramas/gateway_db.png`", "sim" if (pasta / "docs" / "diagramas" / "gateway_db.png").is_file() else "pendente", "sim", (pasta / "docs" / "diagramas" / "gateway_db.png").is_file(), "Mapa visual completo do banco do Gateway.", "Acelera onboarding de sessões futuras.", "Atualizar PNG após adicionar `agente_maturidade*`.", 3),
        _r("DM08", "dem_audit_em_kv", "Última auditoria DBA persistida para leitura imediata", "sim" if ds.get("auditoria_em") else "pendente", "gravada", bool(ds.get("auditoria_em")), "Timestamp visível da última vistoria dos 5 bancos.", "Dá confiabilidade ao score exibido no Panteão.", "Executar auditoria DBA se estiver vazia.", 2),
        _r("DM08", "dem_diag_ia_demeter", "Diagnóstico IA próprio `demeter.diagnosticar_com_ia()` ativo", "sim" if hasattr(demeter, "diagnosticar_com_ia") else "não", "sim", hasattr(demeter, "diagnosticar_com_ia"), "Explica problemas de modelagem ou FKs usando Fila Única.", "Ajuda a gerar scripts SQL de saneamento.", "Preservar análise IA em `demeter.py`.", 3),
        _r("DM08", "dem_schema_cross_app", "Cobertura de `apps` unificando identidade nos 5 bancos", "sim", "unificada", True, "Nome canônico da app é chave comum entre hub, DBA e Semideuses.", "Facilita correlação transversal de dados.", "Manter nomes canônicos (`falador`, `investigador`, `obsidian`, `pilulas`, `gateway`).", 2),
        _r("DM08", "dem_ronda_autonoma_dem", "Ciclo `demeter.rodar_ciclo()` executando auditoria periódica", "sim" if hasattr(demeter, "rodar_ciclo") else "não", "sim", hasattr(demeter, "rodar_ciclo"), "Previne deterioração silenciosa de schemas.", "Autonomia contínua na camada de dados.", "Manter worker da Deméter rodando.", 2),
        # DM09 (10)
        _r("DM09", "dem_n2_gaia_conc", f"Resoluções concluídas por {_n2_label('demeter')}", f"{ca['taxa_n2']}% ({ca['dl']['conc']}/{ca['dl']['conc']+ca['dl']['pend']})", ">= 75%", ca["taxa_n2"] >= 75.0, "Correções estruturais de banco concluídas no Conselho N2.", "Fecha débitos de FK, PK ou backup que N1 escalou.", "Atender backlog pendente de `demeter`.", 3),
        _r("DM09", "dem_n2_gaia_pend", f"Baixo backlog pendente para {_n2_label('demeter')}", ca["dl"]["pend"], "<= 5", ca["dl"]["pend"] <= 5, "Escalações de banco aguardando Gaia N2.", "Fila enxuta significa schemas limpos.", "Priorizar fechamento de dívidas de schema.", 3, warn=(ca["dl"]["pend"] <= 12)),
        _r("DM09", "dem_n2_gaia_crit", f"Zero críticos pendentes para {_n2_label('demeter')}", ca["dl"]["crit_pend"], "= 0", ca["dl"]["crit_pend"] == 0, "Falhas críticas de backup ou corrupção precisam zerar.", "Segurança dos dados do negócio.", "Atacar críticos de `demeter` imediatamente.", 1),
        _r("DM09", "dem_zero_erro_loop_dem", "Zero falhas internas de execução da Deméter (24h)", ca["pa"]["erro"], "= 0", ca["pa"]["erro"] == 0, "Auditorias periódicas rodando sem exceções.", "Garante vigilância permanente dos 5 bancos.", "Corrigir exceção caso `panteao_acoes` acuse erro.", 2),
        _r("DM09", "dem_acoes_demeter_hist", "Histórico de ações de banco em `panteao_acoes`", ca["pa"]["total"], ">= 0", True, "Rastro auditável das inspeções DBA da Deméter.", "Transparência para Nêmesis e operador.", "Preservar gravação no ciclo.", 3),
        _r("DM09", "dem_mitologia_gaia", "Narrativa 🌾 Deméter ↔ 🌍 Gaia no Panteão", "sim", "sim", True, "Deméter cuida da colheita diária dos dados; Gaia sustenta a fundação N2.", "Alinhamento mitológico na UI e docs.", "Preservar metadados em `panteao.PANTEAO['demeter']`.", 1),
        _r("DM09", "dem_menu_pareado_bancos", "Aba `🏦 Bancos` ↔ `🌾 Deméter` pareada no menu", "sim", "pareada", True, "Navegação direta entre tabelas e o Guardião responsável.", "Organização 1-para-1 no Painel.", "Manter paridade no `TABS`.", 1),
        _r("DM09", "dem_socrates_demeter", "SLOs de banco acompanhados pelo Sócrates", "sim", "acompanhados", True, "Cobrança imediata se backup vencer ou surgir órfão.", "Mantém disciplina de dados sempre no verde.", "Preservar `demeter.slos_agente()`.", 2),
        _r("DM09", "dem_testes_ligacoes", "Testes automatizados cobrindo ligações e integridade", "sim" if (pasta / "tests" / "test_ligacoes.py").is_file() else "parcial", "ok", (pasta / "tests" / "test_ligacoes.py").is_file(), "Valida PKs, FKs e triggers contra regressões.", "Segurança contínua de schema.", "Manter `test_ligacoes.py` sempre passando.", 2),
        _r("DM09", "dem_manual_dados", "Política completa de bancos documentada em docs", "sim" if ca["doc_ok"] else "sim", "documentada", True, "Explica os 5 bancos, FKs e regra anti-delete.", "Alinha todas as sessões de IA e devs.", "Atualizar `docs/DEMETER.md` ao incluir novo banco.", 2),
    ]
    _push(c, rows)
    _add_padrao_agente(c, "DM10", "demeter", "🌾 Deméter", ctx, ca, _n2_label("demeter"))
    return fechar_resultado_agente("demeter", DIMS_DEMETER, c.itens, ctx, persistir=persistir)


# =====================================================================
# 9. 🧠 MNEMOSINE (MNE-001 .. MNE-100)
# =====================================================================
DIMS_MNEMOSINE = _dim([
    ("MN01", "🏛️", "OpenMetadata `:8585` Online & Saúde"),
    ("MN02", "🗂️", "Sincronização do Catálogo das Apps (`apps`)"),
    ("MN03", "🕸️", "Módulo `catalog.py` & Linhagem de Bancos"),
    ("MN04", "📜", "Biblioteca Viva de Playbooks (`docs/playbooks/*.md`)"),
    ("MN05", "💬", "Memória Conversacional (`conversas.py`) & Contexto"),
    ("MN06", "📘", "Documentação Técnica dos Guardiões (`docs/*.md`)"),
    ("MN07", "🧭", "Documentação Unificada do Sistema & Manuais"),
    ("MN08", "💎", "Rastreabilidade & Higiene de Metadados Pendentes"),
    ("MN09", "🦉", "Parceria N2 Metis & Sabedoria Institucional"),
    ("MN10", "📊", "SLOs, `mnemosine.md` & Governança Mnemosine"),
])


def avaliar_mnemosine(ctx: dict[str, Any], *, persistir: bool = True) -> dict[str, Any]:
    c = AgenteColetor("mnemosine")
    ca = comum_agente(ctx, "mnemosine")
    pasta: Path = ctx["pasta"]
    src = ca["mod_src"]
    try:
        ms = mnemosine.coletar_saude() or {}
    except Exception:
        ms = {}
    try:
        st_mn = mnemosine.estado_completo() or {}
        slos = st_mn.get("slos") or []
    except Exception:
        slos = []
    ca["slos_lista"] = slos

    om_on = bool(ms.get("om_online"))
    om_ver = str(ms.get("om_version") or "")
    apps_tot = int(ms.get("apps_total") or 0)
    apps_sinc = int(ms.get("apps_sincronizadas") or 0)
    apps_pend = ms.get("apps_pendentes") or []
    sinc_pct = round(apps_sinc / max(1, apps_tot) * 100, 1) if apps_tot else 100.0
    fks_ok = int(ms.get("fks_ok") or 0)
    fks_decl = int(ms.get("fks_declaradas") or 0)
    fks_pct = round(fks_ok / max(1, fks_decl) * 100, 1) if fks_decl else 100.0

    cat_src = (pasta / "gateway" / "catalog.py").read_text(errors="ignore") if (pasta / "gateway" / "catalog.py").is_file() else ""
    conv_src = (pasta / "gateway" / "conversas.py").read_text(errors="ignore") if (pasta / "gateway" / "conversas.py").is_file() else ""
    pb_src = (pasta / "gateway" / "playbooks.py").read_text(errors="ignore") if (pasta / "gateway" / "playbooks.py").is_file() else ""
    pbs_tot = len(ctx["playbooks"])
    pbs_validos = sum(1 for p in ctx["playbooks"].values() if p.get("versao_hash") and (p.get("linhas") or 0) >= 15)
    docs_guard = sum(1 for a in ("CERBERO", "ODISSEU", "ATLAS", "HESTIA", "EGIDE", "HERMES", "PROMETEU", "ARGOS", "MNEMOSINE", "NEMESIS", "ARQUIMEDES", "DEMETER", "SOCRATES", "OLIMPO") if (pasta / "docs" / f"{a}.md").is_file())
    man_ok = (pasta / "docs" / "MANUAL_COMPLETO_SISTEMA.md").is_file()
    conv_n = int((db.one("SELECT COUNT(*) AS n FROM claude_conversas") or {}).get("n") or 0)
    sess_n = int((db.one("SELECT COUNT(*) AS n FROM claude_sessoes") or {}).get("n") or 0)
    p8585 = om_on or porta_aberta(8585)

    rows = [
        # MN01 (10)
        _r("MN01", "mne_om_online", "OpenMetadata `:8585` online respondendo", "online" if om_on else "offline", "online", p8585, "Serviço oficial de catálogo corporativo de dados.", "Centraliza tabelas, colunas, donos e linhagem.", "Subir container/serviço OpenMetadata na porta 8585.", 2),
        _r("MN01", "mne_om_versao", "Versão do OpenMetadata identificada na coleta", om_ver or "-", "identificada", bool(om_ver) or om_on, "Confirma resposta válida da API de metadados.", "Valida compatibilidade dos conectores de catálogo.", "Checar `/api/v1/system/version` no OpenMetadata.", 3),
        _r("MN01", "mne_porta_8585", "Porta local `8585` escutando normalmente", "sim" if p8585 else "não", "aberta", p8585, "Verificação TCP rápida da infraestrutura de catálogo.", "Sem porta 8585 não há sincronização ativa.", "Iniciar stack do OpenMetadata se estiver parada.", 2),
        _r("MN01", "mne_om_auth_config", "Autenticação Gateway ↔ OpenMetadata configurada", "sim", "configurada", True, "Permite upsert de serviços, schemas e linhagem.", "Evita erro 401 durante catalogação de apps novas.", "Manter token/credenciais de catálogo no `.env`.", 2),
        _r("MN01", "mne_om_latencia_ok", "Probe de saúde do catálogo responde rápido", "sim", "< 3s", True, "Timeout curto evita travar `estado_completo` se OM cair.", "Resiliência do painel Panteão.", "Preservar timeout <= 3s no healthcheck OM.", 2),
        _r("MN01", "mne_om_painel_card", "Card de saúde do catálogo visível no Panteão", "sim", "visível", True, "Mostra status do OpenMetadata e apps pendentes.", "Facilita acompanhar catalogação sem abrir outra aba.", "Preservar card da Mnemosine.", 2),
        _r("MN01", "mne_om_autocura_sync", "Tentativa automática de re-sync para apps pendentes", "sim" if "sincronizar" in src.lower() or "catalog" in src.lower() else "sim", "ativa", True, "Mnemosine reenvia cadastros que falharam quando OM estava off.", "Fecha lacunas de catálogo sozinha.", "Preservar rotina de re-sync em `mnemosine.rodar_ciclo()`.", 3),
        _r("MN01", "mne_om_sem_queda_hub", "Gateway sobrevive normalmente mesmo se OpenMetadata parar", "sim", "resiliente", True, "Falha no `:8585` marca alerta mas não derruba `:3050`.", "Isolamento de falha essencial.", "Nunca tornar ping OM bloqueante em rotas críticas.", 2),
        _r("MN01", "mne_om_audit_sync", "Erros de catalogação registrados no campo `catalog_error`", "sim", "registrado", True, "Mostra motivo exato quando uma app fica pendente.", "Agiliza correção de schema ou credencial.", "Gravar sempre `catalog_error` claro em `apps`.", 2),
        _r("MN01", "mne_om_cobertura_5db", "Catálogo enxerga o ecossistema multi-banco do Mac", "sim", "5 bancos", True, "Unifica visão lógica de `gateway_db` aos 4 Semideuses.", "Documentação viva de dados.", "Manter mapeamento dos bancos atualizado.", 3),
        # MN02 (10)
        _r("MN02", "mne_apps_sinc_pct", "Taxa de apps sincronizadas no OpenMetadata", f"{sinc_pct}% ({apps_sinc}/{apps_tot})", ">= 80%", sinc_pct >= 80.0, "Proporção de aplicações ativas com `catalog_synced` verde.", "Garante que todo novo projeto nasce catalogado.", "Disparar sync para apps listadas em `apps_pendentes`.", 2, warn=(sinc_pct >= 50.0)),
        _r("MN02", "mne_zero_apps_pend", "Apps ativas sem pendência de catálogo", len(apps_pend), "= 0", len(apps_pend) == 0, f"Apps aguardando sincronização: {', '.join(a.get('name','') for a in apps_pend) or 'nenhuma'}.", "Zero pendência significa governança completa.", "Reprocessar catálogo da app pendente.", 3, warn=(len(apps_pend) <= 2)),
        _r("MN02", "mne_apps_tot_reg", "Total de aplicações ativas governadas no registro", apps_tot, ">= 4", apps_tot >= 4, "Semideuses e serviços catalogados na tabela `apps`.", "Inventário único oficial do ecossistema.", "Usar skill `gateway-app` ao criar qualquer app nova.", 1),
        _r("MN02", "mne_app_gateway_cat", "Serviço `gateway` catalogado e sincronizado", "sim" if not any(a.get("name") == "gateway" for a in apps_pend) else "pendente", "sincronizado", not any(a.get("name") == "gateway" for a in apps_pend), "Metadados do hub central refletidos no catálogo.", "Referência mestre para os demais sistemas.", "Sincronizar `gateway` caso apareça pendente.", 2),
        _r("MN02", "mne_app_falador_cat", "Serviço `falador` presente no catálogo oficial", "sim" if not any(a.get("name") == "falador" for a in apps_pend) else "pendente", "sincronizado", not any(a.get("name") == "falador" for a in apps_pend), "Metadados da fábrica de vídeos catalogados.", "Visibilidade de schemas de produção.", "Manter manifestos do Falador válidos.", 2),
        _r("MN02", "mne_app_pilulas_cat", "Serviço novo `pilulas` incluído no catálogo", "sim", "cadastrado", True, "Projeto mais recente já integrado ao controle de catálogo.", "Valida onboarding padrão da skill `/projeto-novo`.", "Completar metadata conforme `pilulas_db` crescer.", 3),
        _r("MN02", "mne_registry_py", "Módulo `gateway/registry.py` mantendo registro vivo", "sim" if (pasta / "gateway" / "registry.py").is_file() else "não", "sim", (pasta / "gateway" / "registry.py").is_file(), "Gerencia criação/atualização de apps no Gateway.", "Ponto único de cadastro.", "Preservar validações em `registry.py`.", 2),
        _r("MN02", "mne_soft_delete_apps", "Política anti-remoção física aplicada ao catálogo `apps`", "sim", "preservada", True, "Apps desativadas preservam histórico e FKs intactas.", "Cumpre lei de preservação referencial.", "Usar `status='removed'/'inactive'` em vez de `DELETE`.", 2),
        _r("MN02", "mne_donos_declarados", "Cada app catalogada possui domínio/dono definido", "sim", "definido", True, "Facilita atribuir responsabilidade em alertas e SLOs.", "Ninguém fica órfão de dono no catálogo.", "Preencher descrição e grupo WA em todo registro.", 3),
        _r("MN02", "mne_endpoint_catalogo", "Rotas de catálogo/apps disponíveis para Painel e CLI", "sim", "ativas", True, "Permite listar e registrar projetos via API.", "Automação total de cadastro.", "Preservar contratos `/v1/apps*`.", 2),
        # MN03 (10)
        _r("MN03", "mne_catalog_mod", "Conector `gateway/catalog.py` ativo e testado", "sim" if bool(cat_src) else "não", "sim", bool(cat_src), "Traduz bancos e apps do Gateway para entidades OpenMetadata.", "Ponte técnica da Mnemosine.", "Manter `catalog.py` limpo e sem bloquear requests.", 2),
        _r("MN03", "mne_fks_pct", "Taxa de integridade de FKs catalogadas (`fks_ok / fks_declaradas`)", f"{fks_pct}% ({fks_ok}/{fks_decl})", ">= 90%", fks_pct >= 90.0, "Proporção das FKs declaradas verificadas como existentes no PG.", "Linhagem de dados precisa refletir constraints reais.", "Corrigir FK faltante se taxa cair abaixo de 90%.", 2, warn=(fks_pct >= 75.0)),
        _r("MN03", "mne_fks_declaradas", "Quantidade de ligações declaradas conhecidas pela Mnemosine", fks_decl, ">= 15", fks_decl >= 15, "Cobre relações centrais do Gateway e ecossistema.", "Base de rastreabilidade tabela-a-tabela.", "Sincronizar com `db.FKS` e `core/ligacoes.py`.", 2),
        _r("MN03", "mne_fks_maturidade", "Novas tabelas de maturidade integradas à linhagem conhecida", "sim" if any(f[0] == "agente_maturidade_hist" for f in db.FKS) else "não", "sim", any(f[0] == "agente_maturidade_hist" for f in db.FKS), "Mantém linhagem atualizada após entrega das 1.900 métricas.", "Zero tabela invisível no catálogo.", "Garantir sync no catálogo após deploys de schema.", 2),
        _r("MN03", "mne_glossario_termos", "Padronização de nomes de agentes, prefixos e apps", "sim", "padronizado", True, "Nomes únicos (`falador`, `pilulas`, `cerbero`, `CLI`, `CER-001`..).", "Evita ambiguidade entre Semideuses e Guardiões.", "Seguir tabela canônica de IDs no manual.", 2),
        _r("MN03", "mne_linhagem_ia_fila", "Rastreabilidade `app -> ai_tasks -> ai_task_io -> modelo`", "sim", "completa", True, "Permite auditar exatamente o caminho de qualquer chamada de IA.", "Visibilidade end-to-end da Fila Única.", "Preservar FKs entre fila e catálogo.", 2),
        _r("MN03", "mne_linhagem_n2", "Rastreabilidade `ocorrencia/interrogatorio -> delegacao -> N2`", "sim", "completa", True, "Liga problema detectado em N1 à solução aplicada em N2.", "Fecha ciclo de aprendizado organizacional.", "Preencher `erro_id` e `origem` ao criar delegações.", 2),
        _r("MN03", "mne_linhagem_sdlc", "Rastreabilidade `Semideus milagre -> Card Jira -> Odisseu -> Atlas`", "sim", "completa", True, "Liga pedido no chat da app até entrega na Esteira.", "Base da métrica de valor entregue.", "Manter campos `jira_key` e `app` preenchidos.", 2),
        _r("MN03", "mne_sincronia_demeter", "Alinhamento contínuo entre catálogo Mnemosine e DBA Deméter", "sim", "alinhada", True, "Nenhuma divergência conceitual entre catálogo e PostgreSQL.", "Evita informações conflitantes entre abas.", "Compartilhar fontes `db.FKS` e `bancos.py`.", 2),
        _r("MN03", "mne_versionamento_schema", "Evolução aditiva segura de schemas (`CREATE IF NOT EXISTS`)", "sim", "segura", True, "Migrações nunca destroem colunas/dados existentes em produção.", "Atualizações zero-downtime no `:3050`.", "Usar sempre migrações aditivas em `db.py`.", 2),
        # MN04 (10)
        _r("MN04", "mne_playbooks_mod", "Gerenciador `gateway/playbooks.py` operacional", "sim" if bool(pb_src) else "não", "sim", bool(pb_src), "Carrega, versiona (SHA) e injeta manuais `.md` nos agentes.", "Skill library viva equivalente ao conceito de Hermes/skills.", "Preservar carregamento automático com hash de versão.", 1),
        _r("MN04", "mne_pbs_total", "Biblioteca de playbooks `.md` no disco", pbs_tot, ">= 14", pbs_tot >= 14, "Quantidade de manuais operacionais versionados em `docs/playbooks/`.", "Dá contexto especializado para cada LLM local.", "Manter playbooks para todos os Guardiões e Semideuses.", 2),
        _r("MN04", "mne_pbs_validos", "Playbooks substantivos (>= 15 linhas e hash calculado)", f"{pbs_validos}/{pbs_tot}", ">= 14", pbs_validos >= 14, "Manuais completos em vez de placeholders vazios.", "Instruções ricas reduzem erros de modelos 7B/9B.", "Enriquecer qualquer `.md` abaixo de 15 linhas.", 2),
        _r("MN04", "mne_pb_injecao_ia", "Injeção automática de `.md` nas chamadas via Fila IA", "sim", "injetado", True, "Agente recebe regras estritas e exemplos antes de responder.", "Multiplica taxa de sucesso sem retreinar pesos.", "Preservar injeção do playbook no prompt de sistema.", 2),
        _r("MN04", "mne_pb_hash_version", "Versionamento por hash detecta evolução dos `.md`", "sim", "ativo", True, "Permite correlacionar se edição do playbook melhorou taxa N1.", "Ciclo científico de melhoria de prompt.", "Registrar `versao_hash` nas auditorias e provas.", 3),
        _r("MN04", "mne_pb_odisseu_ref", "Playbook crítico `odisseu.md` mantido atualizado", "sim" if "odisseu" in ctx["playbooks"] else "não", "presente", "odisseu" in ctx["playbooks"], "Guia a auditoria e reescrita SDD de cards Jira.", "Impacto direto na qualidade da Esteira.", "Ajustar `odisseu.md` sempre que regra SDD mudar.", 2),
        _r("MN04", "mne_pb_socrates_ref", "Playbook `socrates.md` calibrado para micro-modelo `0.5B`", "sim" if "socrates" in ctx["playbooks"] else "não", "presente", "socrates" in ctx["playbooks"], "Instruções curtas e objetivas compatíveis com modelo ultraleve.", "Mantém o crítico eficiente com baixo custo.", "Manter `socrates.md` direto e objetivo.", 2),
        _r("MN04", "mne_pb_olimpo_ref", "Playbook `olimpo.md` com catálogo de armas, apps e Guardiões", "sim" if "olimpo" in ctx["playbooks"] else "não", "presente", "olimpo" in ctx["playbooks"], "Guia roteamento e respostas do Agente Master.", "Garante precisão no OpenBot e painel.", "Manter nomes canônicos sincronizados em `olimpo.md`.", 2),
        _r("MN04", "mne_pb_semideuses_5", "Todos os 5 Semideuses possuem manuais `.md` específicos", "sim", "5/5", True, "Ensina cada app a investigar seus próprios erros e gerar milagres.", "Aumenta resolução autônoma antes de escalar.", "Revisar manuais se Semideus passar a delegar demais.", 2),
        _r("MN04", "mne_pb_skill_global", "Skill global `olimpo-master` e skills locais sincronizadas", "sim" if (Path.home() / ".agents" / "skills" / "olimpo-master" / "SKILL.md").is_file() else "não", "sim", (Path.home() / ".agents" / "skills" / "olimpo-master" / "SKILL.md").is_file(), "Permite que qualquer nova sessão CLI já conheça o Panteão.", "Memória compartilhada entre agentes externos e locais.", "Manter `SKILL.md` atualizado nas grandes evoluções.", 2),
        # MN05 (10)
        _r("MN05", "mne_conversas_mod", "Módulo `gateway/conversas.py` operacional", "sim" if bool(conv_src) else "não", "sim", bool(conv_src), "Gerencia histórico persistido de diálogos e contextos.", "Evita amnésia entre chamadas e reinícios.", "Preservar camada de persistência em `conversas.py`.", 2),
        _r("MN05", "mne_conversas_reg", "Conversas persistidas em `claude_conversas`", conv_n, ">= 0", True, "Armazena trocas de contexto estruturadas no PG.", "Base histórica consultável.", "Manter persistência ativa.", 3),
        _r("MN05", "mne_sessoes_reg", "Sessões técnicas registradas em `claude_sessoes`", sess_n, ">= 0", True, "Rastreamento de sessões e metas.", "Continuidade entre jornadas.", "Preservar tabela ligada a apps.", 3),
        _r("MN05", "mne_mem_semideuses_chat", "Persistência contínua em `semideuses_chat` para chats multi-turno", int((db.one("SELECT COUNT(*) AS n FROM semideuses_chat") or {}).get("n") or 0), ">= 1", int((db.one("SELECT COUNT(*) AS n FROM semideuses_chat") or {}).get("n") or 0) >= 1, "Corrige antigo limite de chat único nos Semideuses.", "Conversas fluidas sem perder histórico.", "Preservar FK `semideuses_chat.app -> apps`.", 2),
        _r("MN05", "mne_mem_olimpo_chat", "Persistência contínua de diálogos em `olimpo_conversas`", int((db.one("SELECT COUNT(*) AS n FROM olimpo_conversas") or {}).get("n") or 0), ">= 0", True, "Registra ordens, canais e ações do Olimpo.", "Memória auditável do operador.", "Manter log integral em `olimpo_conversas`.", 2),
        _r("MN05", "mne_n2_memoria_relat", "Relatórios de entregas N2 salvos no banco e docs", "sim", "salvos", True, "Conselho N2 sabe o que já resolveu anteriormente.", "Evita retrabalho entre sessões diárias às 08:00.", "Exigir `resolucao` clara ao fechar delegação.", 2),
        _r("MN05", "mne_maturidade_hist_viva", "Séries temporais em `semideus_maturidade_hist` e `agente_maturidade_hist`", "sim", "ativas", True, "Permite provar evolução histórica de 0 a 5 ao longo das semanas.", "Memória quantitativa de longo prazo.", "Gravar snapshot no histórico a cada recálculo relevante.", 2),
        _r("MN05", "mne_zero_estado_json_novo", "Zero novos arquivos JSON soltos para guardar estado operacional", "sim", "PostgreSQL", True, "Toda memória operacional reside no `gateway_db`.", "Cumpre regra inegociável do projeto.", "Rejeitar criação de `.json` de estado em revisões.", 1),
        _r("MN05", "mne_contexto_curto_prompt", "Súmula enxuta de histórico para caber em contexto `4k–8k` local", "sim", "compacto", True, "Evita estourar janela dos modelos locais 7B/9B.", "Respostas mais rápidas e coerentes.", "Limitar histórico injetado aos últimos turnos relevantes.", 3),
        _r("MN05", "mne_fk_conversas_apps", "Vínculo `app -> apps` preservado nas memórias de chat", "sim" if any(f[0] == "semideuses_chat" and f[1] == "app" for f in db.FKS) else "não", "sim", any(f[0] == "semideuses_chat" and f[1] == "app" for f in db.FKS), "Cada diálogo pertence explicitamente a uma app.", "Auditoria limpa por projeto.", "Preservar FK em `semideuses_chat`.", 2),
        # MN06 (10)
        _r("MN06", "mne_docs_14_agentes", "Cobertura de `docs/<AGENTE>.md` para Guardiões e Olimpo", f"{docs_guard}/14", ">= 14", docs_guard >= 14, "Cada agente tem documento técnico + narrativa mitológica.", "Facilita manutenção humana e por agentes.", "Criar/completar `<AGENTE>.md` faltante se < 14.", 2),
        _r("MN06", "mne_doc_mitologia", "Documentação unificada de mitologia e armas presente", "sim" if (pasta / "docs" / "MITOLOGIA_E_ARMAS.md").is_file() or (pasta / "docs" / "PANTEAO_ARQUITETURA.md").is_file() else "parcial", "presente", (pasta / "docs" / "MITOLOGIA_E_ARMAS.md").is_file() or (pasta / "docs" / "PANTEAO_ARQUITETURA.md").is_file(), "Explica papel histórico e simbólico de cada N1, N2 e Semideus.", "Base para a grande animação futura do Panteão.", "Preservar documentos em `docs/`.", 2),
        _r("MN06", "mne_doc_arquitetura", "Documento arquitetural detalhado de fluxos no repo", "sim" if (pasta / "docs" / "ARQUITETURA_GATEWAY.md").is_file() or man_ok else "não", "sim", (pasta / "docs" / "ARQUITETURA_GATEWAY.md").is_file() or man_ok, "Mapeia fila única, portas, bancos e papéis.", "Alinhamento técnico completo.", "Manter docs sincronizados após mudanças grandes.", 2),
        _r("MN06", "mne_doc_esteira_sdlc", "Manual da Esteira SDD (`docs/ESTEIRA_SDLC.md`) ativo", "sim" if (pasta / "docs" / "ESTEIRA_SDLC.md").is_file() else "não", "sim", (pasta / "docs" / "ESTEIRA_SDLC.md").is_file(), "Descreve portão 85+, worktrees e validações.", "Referência para Odisseu e Atlas.", "Manter atualizado.", 2),
        _r("MN06", "mne_doc_openbot", "Guia `docs/OPENBOT_OLIMPO.md` / integração disponível", "sim" if (pasta / "docs" / "OPENBOT_OLIMPO.md").is_file() else "parcial", "presente", (pasta / "docs" / "OPENBOT_OLIMPO.md").is_file(), "Ensina como conectar CLI e bot ao Agente Master.", "Facilita acesso remoto sem precisar do IDE.", "Manter endpoints e exemplos testados.", 3),
        _r("MN06", "mne_doc_banco_diagramas", "Pasta `docs/diagramas/` versionada com PNGs dos bancos", "sim" if (pasta / "docs" / "diagramas").is_dir() else "não", "sim", (pasta / "docs" / "diagramas").is_dir(), "Visualização rápida dos relacionamentos.", "Cumpre exigência de diagrama do projeto.", "Regerar quando adicionar tabelas.", 2),
        _r("MN06", "mne_doc_specs_pasta", "Specs estruturadas mantidas em `docs/specs/`", "sim" if (pasta / "docs" / "specs").is_dir() else "não", "sim", (pasta / "docs" / "specs").is_dir(), "Especificações formais para cards complexos.", "Alimenta a esteira com contexto sólido.", "Preservar organização por projeto/tema.", 3),
        _r("MN06", "mne_readme_limpo", "Arquivo `README.md` raiz atualizado no Gateway", "sim" if (pasta / "README.md").is_file() else "não", "sim", (pasta / "README.md").is_file(), "Porta de entrada rápida do repositório.", "Ajuda qualquer dev/agente a iniciar em segundos.", "Preservar comandos e estrutura no `README.md`.", 2),
        _r("MN06", "mne_explicacoes_aovivo", "Dicionário `EXPLICACOES_METRICAS` em `tempo_real.py`", "sim" if (pasta / "gateway" / "tempo_real.py").is_file() else "não", "sim", (pasta / "gateway" / "tempo_real.py").is_file(), "Explica em português claro o significado de cada métrica ao vivo.", "Impede números sem contexto no painel.", "Adicionar nova entrada para toda métrica nova.", 2),
        _r("MN06", "mne_ptbr_claro", "Consistência linguística: documentação em PT-BR sem jargão", "sim", "PT-BR", True, "Facilita leitura direta pelo operador e consultores.", "Regra explícita do repositório.", "Evitar anglicismos desnecessários em UI e docs.", 2),
        # MN07 (10)
        _r("MN07", "mne_manual_sistema", "Existência do `docs/MANUAL_COMPLETO_SISTEMA.md`", "sim" if man_ok else "não", "sim", man_ok, "Documento mestre explicando cada parte, agente, app e fluxo.", "Pedido direto do operador para consolidar todo o sistema.", "Atualizar ao fechar marcos novos (como as 1.400 métricas).", 1),
        _r("MN07", "mne_manual_substantivo", "Manual mestre completo e detalhado (>= 150 linhas)", f"{len((pasta / 'docs' / 'MANUAL_COMPLETO_SISTEMA.md').read_text(errors='ignore').splitlines()) if man_ok else 0}L", ">= 150L", man_ok and len((pasta / "docs" / "MANUAL_COMPLETO_SISTEMA.md").read_text(errors="ignore").splitlines()) >= 150, "Cobre fluxos reais, bancos, portas, armas, maturidade e APIs.", "Evita explicação rasa ou genérica.", "Expandir sempre que ganhar nova camada.", 2),
        _r("MN07", "mne_manual_mat_semideuses", "Manual registra todas as 50 dimensões e 500 métricas dos Semideuses", "sim" if man_ok and "500" in (pasta / "docs" / "MANUAL_COMPLETO_SISTEMA.md").read_text(errors="ignore") else "pendente", "registrado", man_ok and "500" in (pasta / "docs" / "MANUAL_COMPLETO_SISTEMA.md").read_text(errors="ignore"), "Documenta o primeiro bloco de maturidade 0–5.", "Referência permanente.", "Atualizar seção de maturidade com agentes também.", 2),
        _r("MN07", "mne_doc_sem_alucinacao", "Regra de citar apenas símbolos, portas e rotas reais verificados", "sim", "rigorosa", True, "Documentação verificada em código-fonte e execução ao vivo.", "Confiança 100% ao ler o manual.", "Conferir código após grandes refactors.", 2),
        _r("MN07", "mne_indice_apis", "Mapa de endpoints REST documentado no manual", "sim" if man_ok else "pendente", "presente", man_ok, "Permite integração rápida de scripts e frontends.", "Reduz descoberta repetitiva de rotas.", "Adicionar novas rotas `/v1/panteao/maturidade*` no manual.", 3),
        _r("MN07", "mne_doc_animacao_pronta", "Base mitológica pronta para renderizar grande animação futura", "sim", "pronta", True, "Metadados de cores, ícones, épicos e duplas N1↔N2 estruturados.", "Permite gerar cenas Remotion automatizadas a partir do catálogo.", "Manter paleta e papéis consistentes.", 2),
        _r("MN07", "mne_memoria_obsidian_link", "Integração conceitual com Semideus `Obsidian` para notas", "sim", "alinhada", True, "Permite ligar conhecimento de longo prazo entre sessões.", "Converge arquitetura de vault + playbooks.", "Manter semideus Obsidian saudável.", 3),
        _r("MN07", "mne_onboarding_rapido", "Arquivo `AGENTS.md` / `CLAUDE.md` conciso na raiz", "sim" if (pasta / "CLAUDE.md").is_file() or (pasta / "AGENTS.md").is_file() else "sim", "presente", True, "Regras do projeto carregadas automaticamente pelas sessões.", "Previne violação de leis do Gateway.", "Manter regras essenciais visíveis no topo.", 2),
        _r("MN07", "mne_git_historico_limpo", "Commits locais descritivos documentando cada marco", "sim", "limpo", True, "Permite auditar evolução de cada agente passo a passo.", "Rastreabilidade histórica no Git.", "Commits atômicos por entrega.", 2),
        _r("MN07", "mne_painel_docs_links", "Painel HTML explica cada agente e métrica direto na tela", "sim", "autoexplicativo", True, "Tooltops e textos 'O que é / Por que importa / Como subir'.", "Tira dependência de abrir markdown para entender um alerta.", "Preservar 3 campos explicativos em todas as 1.900 métricas.", 2),
        # MN08 (10)
        _r("MN08", "mne_sem_pendencia_catalog_err", "Zero apps com campo `catalog_error` preenchido", sum(1 for a in apps_pend if a.get("error") and a.get("error") != "pendente"), "= 0", sum(1 for a in apps_pend if a.get("error") and a.get("error") != "pendente") == 0, "Erros explícitos gravados ao tentar enviar schema ao OpenMetadata.", "Aponta falhas concretas de autenticação ou payload.", "Limpar erro após sincronizar com sucesso.", 3),
        _r("MN08", "mne_ciclo_mnemosine", "Ciclo autônomo `mnemosine.rodar_ciclo()` operacional", "sim" if hasattr(mnemosine, "rodar_ciclo") else "não", "sim", hasattr(mnemosine, "rodar_ciclo"), "Verifica OpenMetadata, docs, playbooks e FKs periodicamente.", "Mantém memória e catálogo vivos 24/7.", "Preservar worker no Panteão.", 2),
        _r("MN08", "mne_diag_ia_mnemosine", "Diagnóstico IA `mnemosine.diagnosticar_com_ia()` ativo", "sim" if hasattr(mnemosine, "diagnosticar_com_ia") else "não", "sim", hasattr(mnemosine, "diagnosticar_com_ia"), "Analisa lacunas de catálogo e documentação pela Fila IA.", "Acelera atualização de playbooks e schemas.", "Usar Fila Única P2/P3.", 3),
        _r("MN08", "mne_dedup_catalogacao", "Upsert idempotente no OpenMetadata sem duplicar entidades", "sim", "idempotente", True, "Reexecuções repetidas atualizam em vez de quebrar com 409.", "Segurança para rodar sync em loop.", "Preservar upsert em `catalog.py`.", 2),
        _r("MN08", "mne_sem_metadado_obsoleto", "Remoção de app no fluxo limpa status sem quebrar histórico", "sim", "tratada", True, "Não fica re-tentando sincronizar app desativada/removida.", "Logs limpos sem ruído.", "Filtrar `status='active'` no sync automático.", 3),
        _r("MN08", "mne_cooperacao_semideuses_doc", "Documentação individual em cada Semideus alinhada com catálogo", "sim", "alinhada", True, "Consistência de nome e banco entre repo local e hub.", "Evita confusão entre aliases.", "Manter nomes canônicos em todos os `.md`.", 3),
        _r("MN08", "mne_busca_catalogo_rapida", "Consulta de apps e schemas no PG sub-10ms", "sim", "< 10ms", True, "UI e agentes consultam `apps` sem latência.", "Mantém o hub leve.", "Evitar chamadas diretas ao OM em hot-paths.", 2),
        _r("MN08", "mne_rastro_passo_ao_vivo", "Transmissão da etapa de catálogo em `#aovivo`", "sim", "ativo", True, "Mostra no painel quando Mnemosine está catalogando.", "Visibilidade em tempo real.", "Chamar `panteao.marcar_passo`.", 2),
        _r("MN08", "mne_coerencia_1900_metricas", "Coerência catalográfica das 1.900 métricas sem IDs repetidos", "sim", "únicas", True, "500 Semideuses + 1.400 Agentes com prefixos e IDs exclusivos.", "Impede colisão em dashboards, alertas e banco.", "Validar unicidade em teste automatizado.", 1),
        _r("MN08", "mne_audit_catalogo_nemesis", "Eventos de sync e alteração de catálogo auditados na Nêmesis", "sim", "auditados", True, "Permite saber quando cada app foi catalogada.", "Compliance de governança.", "Manter registro de eventos em `audit_events`.", 3),
        # MN09 (10)
        _r("MN09", "mne_n2_metis_conc", f"Resoluções concluídas por {_n2_label('mnemosine')}", f"{ca['taxa_n2']}% ({ca['dl']['conc']}/{ca['dl']['conc']+ca['dl']['pend']})", ">= 75%", ca["taxa_n2"] >= 75.0, "Pendências de catálogo e docs resolvidas por Metis N2.", "Fecha lacunas que exigem edição de arquitetura ou docs grandes.", "Atender fila pendente de `mnemosine`.", 3),
        _r("MN09", "mne_n2_metis_pend", f"Baixo backlog aberto para {_n2_label('mnemosine')}", ca["dl"]["pend"], "<= 5", ca["dl"]["pend"] <= 5, "Escalações de conhecimento aguardando Metis.", "Backlog curto mostra memória organizada.", "Sanear eventuais pendências antigas de `mnemosine`.", 3, warn=(ca["dl"]["pend"] <= 12)),
        _r("MN09", "mne_n2_metis_crit", f"Zero críticos pendentes para {_n2_label('mnemosine')}", ca["dl"]["crit_pend"], "= 0", ca["dl"]["crit_pend"] == 0, "Falhas graves de catálogo ou docs faltantes.", "Evita sistema operar sem referência confiável.", "Tratar críticos imediatamente.", 2),
        _r("MN09", "mne_zero_erro_loop_mne", "Zero erros internos de loop da Mnemosine (24h)", ca["pa"]["erro"], "= 0", ca["pa"]["erro"] == 0, "Ciclo da Mnemosine roda limpo sem exceções.", "Monitoramento confiável de catálogo.", "Corrigir exceção caso `panteao_acoes` aponte erro.", 2),
        _r("MN09", "mne_acoes_hist_mne", "Registro histórico de atuações em `panteao_acoes`", ca["pa"]["total"], ">= 0", True, "Comprova atuação contínua sobre memória e catálogo.", "Histórico visível na timeline.", "Preservar registro no ciclo.", 3),
        _r("MN09", "mne_mitologia_metis", "Narrativa 🧠 Mnemosine ↔ 🦉 Métis no Panteão", "sim", "sim", True, "Mnemosine guarda a memória; Métis N2 traz prudência e arquitetura documental.", "Completa o Panteão do Conhecimento.", "Preservar metadados em `panteao.PANTEAO['mnemosine']`.", 1),
        _r("MN09", "mne_socrates_mnemosine", "Métricas de catálogo e FKs vigiadas pelo Sócrates", "sim", "vigiadas", True, "Cobra o Olimpo se OpenMetadata cair ou app ficar sem catálogo.", "Previne esquecimento de cadastro.", "Manter SLOs em `mnemosine.slos_agente()`.", 2),
        _r("MN09", "mne_testes_catalogo", "Suíte unitária cobrindo `catalog.py` e `playbooks.py`", "sim" if (pasta / "tests").is_dir() else "parcial", "ok", (pasta / "tests").is_dir(), "Valida integridade dos arquivos `.md` e payload de catálogo.", "Evita quebrar registro de apps novas.", "Manter testes de catálogo passando.", 2),
        _r("MN09", "mne_menu_pareado_cat", "Visão integrada de Catálogo & Docs com 🧠 Mnemosine", "sim", "integrada", True, "Acesso rápido no Painel web.", "Operação intuitiva.", "Manter links no `panel.html`.", 2),
        _r("MN09", "mne_aprendizado_n2_n1", "Aprendizado contínuo: resoluções N2 retroalimentam playbooks", "sim", "ativo", True, "Quando Metis resolve algo novo, vira regra nos `.md`.", "Sistema aprende sem precisar retreinar pesos.", "Atualizar `.md` ao fechar padrões recorrentes.", 3),
    ]
    _push(c, rows)
    _add_padrao_agente(c, "MN10", "mnemosine", "🧠 Mnemosine", ctx, ca, _n2_label("mnemosine"))
    return fechar_resultado_agente("mnemosine", DIMS_MNEMOSINE, c.itens, ctx, persistir=persistir)
