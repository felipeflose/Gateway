"""Central em Tempo Real — mostra tudo o que está acontecendo agora e explica cada métrica em português simples."""
from __future__ import annotations

import datetime
import time
from typing import Any

from . import ai_queue, arquimedes, atlas, cerbero, db, hestia, macmem, panteao, prometeu, sdlc_metricas, semideuses, socrates

# Explicações humanas (sem jargão) para cada métrica do ecossistema
EXPLICACOES_METRICAS: dict[str, dict[str, str]] = {
    "score_arquitetura_pct": {
        "o_que_e": "Média de saúde dos 8 pilares da arquitetura do Gateway (Olimpo, Semideuses, Fila de IA, Esteira, Segurança, Bancos, Mensageria e N2).",
        "por_que_importa": "Mostra em um único número se toda a estrutura do ecossistema está de pé ou se algum pilar precisa de reparo.",
        "quem_age": "📐 Arquimedes mede ao vivo; 🗣️ Sócrates cobra o Olimpo quando cai abaixo de 80%.",
    },
    "nota_slos_global": {
        "o_que_e": "Porcentagem de metas operacionais (SLOs) que estão no verde somando todos os 15 Guardiões.",
        "por_que_importa": "Indica a saúde operacional real do dia a dia — quanto mais perto de 100%, menos intervenções manuais são necessárias.",
        "quem_age": "🗣️ Sócrates questiona cada SLO vermelho a cada 60s até tudo voltar ao verde.",
    },
    "delegacoes_pendentes": {
        "o_que_e": "Quantidade de problemas estruturais abertos aguardando o Conselho N2 (depois que N1 e Esteira tentaram).",
        "por_que_importa": "Fila pequena significa que os agentes locais estão resolvendo quase tudo sozinhos.",
        "quem_age": "⚖️ Conselho N2 atende automaticamente às 08:00 (launchd) ou pelo botão Chamar N2.",
    },
    "dora_deploy_freq": {
        "o_que_e": "Frequência com que a Esteira SDLC consegue aprovar e entregar cards prontos por semana.",
        "por_que_importa": "Mede a velocidade real de evolução automática dos seus projetos.",
        "quem_age": "🏛️ Atlas + 🧭 Odisseu + 🔥 Prometeu ajustam specs e armas para acelerar entregas.",
    },
    "dora_lead_time": {
        "o_que_e": "Tempo médio (em minutos) desde o card entrar na Esteira até passar em todos os testes.",
        "por_que_importa": "Quanto menor, mais rápido uma ideia vira código testado sem travar a fila de IA.",
        "quem_age": "🏛️ Atlas reduz voltas e 🔥 Prometeu escolhe modelos mais ágeis.",
    },
    "dora_change_fail_rate": {
        "o_que_e": "Porcentagem de cards que falharam ou precisaram de correção depois de rodar na Esteira.",
        "por_que_importa": "Taxa alta significa desperdício de tempo de LLM com specs vagas ou armas fracas.",
        "quem_age": "🧭 Odisseu melhora a spec SDD antes de entrar e 🔥 Prometeu troca armas < 75%.",
    },
    "dora_mttr": {
        "o_que_e": "Tempo médio de recuperação (em minutos) quando ocorre um erro na Esteira até voltar ao normal.",
        "por_que_importa": "Mede o quão rápido o sistema se cura sozinho depois de uma falha.",
        "quem_age": "🏛️ Atlas (P0) diagnostica a causa raiz imediatamente e destrava a esteira.",
    },
    "taxa_sucesso_24h": {
        "o_que_e": "Porcentagem de tarefas na Fila de IA que terminaram com sucesso nas últimas 24 horas.",
        "por_que_importa": "Se cair abaixo de 85%, as apps e guardiões estão perdendo respostas de IA.",
        "quem_age": "🐺 Cérbero aciona 🔥 Prometeu para recalibrar ou enviar modelos ruins ao 🌋 Tártaro.",
    },
    "taxa_timeout_24h": {
        "o_que_e": "Porcentagem de chamadas de IA que estouraram o tempo limite nas últimas 24 horas.",
        "por_que_importa": "Timeouts geralmente significam modelo pesado demais (14B) ou contexto (`num_ctx`) alto nos 16 GB.",
        "quem_age": "🐺 Cérbero ejeta modelos ociosos e 🔥 Prometeu promove armas mais leves (1.5B/7B).",
    },
    "espera_p95_s": {
        "o_que_e": "Tempo máximo que 95% das tarefas esperam na fila antes de começar a rodar (em segundos).",
        "por_que_importa": "Espera alta deixa chats lentos e faz tarefas das apps acumularem.",
        "quem_age": "🐺 Cérbero limpa tarefas presas/zumbis e derruba tarefas P5 do Sócrates se houver fila.",
    },
    "latencia_media_s": {
        "o_que_e": "Duração média de execução de uma tarefa de IA na fila (em segundos).",
        "por_que_importa": "Mostra se os modelos escolhidos estão respondendo rápido ou sofrendo com swap.",
        "quem_age": "🐺 Cérbero limpa RAM e 🔥 Prometeu direciona tarefas leves para modelos 0.5B–7B.",
    },
    "fila_profundidade": {
        "o_que_e": "Quantas tarefas estão aguardando neste momento na Fila Única de IA.",
        "por_que_importa": "Fila funda indica gargalo de processamento ou acúmulo de pedidos de alguma app.",
        "quem_age": "🐺 Cérbero destrava a fila, libera reservas expiradas e prioriza P0–P2.",
    },
    "margem_memoria_16gb": {
        "o_que_e": "Memória RAM livre e uso de Swap no Mac Mini de 16 GB (meta: RAM >= 4,5 GB e Swap <= 2 GB).",
        "por_que_importa": "Quando o Swap passa de 2 GB, o Mac grava RAM no SSD e tudo fica muito mais lento.",
        "quem_age": "🐺 Cérbero impede 2 modelos simultâneos, ejeta modelos ociosos e encerra runners órfãos.",
    },
    "ssd_livre_gb": {
        "o_que_e": "Espaço livre disponível no SSD interno do Mac (`/`) em gigabytes.",
        "por_que_importa": "SSD abaixo de 15–20 GB pode travar o macOS, o PostgreSQL e os backups.",
        "quem_age": "🏺 Héstia limpa caches seguros automaticamente e monitora `/Volumes/Opa` para modelos.",
    },
    "ssd_uso_pct": {
        "o_que_e": "Porcentagem ocupada do SSD interno do Mac.",
        "por_que_importa": "Manter abaixo de 85% preserva a velocidade do SSD e a folga para swap do sistema.",
        "quem_age": "🏺 Héstia dispara faxina preventiva de caches quando passa do limite.",
    },
    "modelos_volume_gb": {
        "o_que_e": "Espaço livre no volume onde o Ollama salva as armas/modelos (ex.: pen-drive `/Volumes/Opa`).",
        "por_que_importa": "Garante que o Prometeu possa baixar e testar novas LLMs sem encher o SSD do Mac.",
        "quem_age": "🏺 Héstia valida este volume antes de cada download pedido pelo 🐺 Cérbero.",
    },
    "pg_total_mb": {
        "o_que_e": "Tamanho total somado de todos os bancos PostgreSQL locais (em megabytes).",
        "por_que_importa": "Crescimento descontrolado de logs ou payloads históricos consome disco e memória.",
        "quem_age": "🏺 Héstia alerta sobre tabelas inchadas; 🌿 Deméter audita integridade e backups.",
    },
    "backup_idade_h": {
        "o_que_e": "Quantas horas se passaram desde o último backup dos bancos PostgreSQL no Google Drive.",
        "por_que_importa": "Garante que todos os bancos tenham cópia diária recente fora do Mac.",
        "quem_age": "🏺 Héstia vigia a idade e 🌿 Deméter confere cada arquivo `.dump` com `pg_restore`.",
    },
    "bancos_saude_pct": {
        "o_que_e": "Nota média de saúde dos bancos PostgreSQL (PKs, FKs, órfãos, cache hit, diagramas e backups).",
        "por_que_importa": "Bancos bem modelados evitam dados perdidos, registros órfãos e consultas lentas.",
        "quem_age": "🌿 Deméter audita todos os bancos e atualiza os diagramas ER automaticamente.",
    },
    "tabelas_sem_pk": {
        "o_que_e": "Quantidade de tabelas nos bancos próprios que ainda não possuem chave primária (PRIMARY KEY).",
        "por_que_importa": "Sem chave primária, registros podem duplicar e atualizações ficam inseguras.",
        "quem_age": "🌿 Deméter sinaliza a tabela exata e aciona 🌾 Perséfone (N2) para migração segura.",
    },
    "colunas_sem_fk": {
        "o_que_e": "Colunas de relacionamento (`item_id`, `task_id`, `model`...) ainda sem chave estrangeira (FK) ou com órfãos.",
        "por_que_importa": "Chaves estrangeiras garantem que nenhuma tabela aponte para um registro inexistente.",
        "quem_age": "🌿 Deméter lista cada coluna e conta quantos registros órfãos existem.",
    },
    "backup_conferido_pct": {
        "o_que_e": "Porcentagem dos bancos PostgreSQL cujo backup no Google Drive abriu sem erro no `pg_restore --list`.",
        "por_que_importa": "Backup não testado não é backup — 100% significa restauração garantida.",
        "quem_age": "🌿 Deméter testa todos os dumps e dispara alerta se qualquer banco falhar.",
    },
    "postura_seg": {
        "o_que_e": "Nota geral de segurança DevSecOps dos repositórios e serviços (0 a 100%).",
        "por_que_importa": "Mede exposição a CVEs conhecidas, segredos vazados no código ou portas abertas na rede.",
        "quem_age": "🛡️ Égide roda Bandit, pip-audit, detect-secrets e CycloneDX SBOM continuamente.",
    },
    "portas_publicas": {
        "o_que_e": "Quantidade de serviços do Mac escutando fora de `127.0.0.1` (expostos na rede).",
        "por_que_importa": "Serviços internos do Gateway e apps devem ficar só em loopback local (`= 0` públicas).",
        "quem_age": "🛡️ Égide detecta a porta/PID e escala para ⚡ Zeus (N2) fechar o bind.",
    },
    "criticas_segredos": {
        "o_que_e": "Soma de vulnerabilidades críticas/altas (SAST/dependências) e segredos expostos em código.",
        "por_que_importa": "Deve ser sempre 0 para proteger tokens, chaves e dependências das aplicações.",
        "quem_age": "🛡️ Égide abre alerta detalhado com o pacote/arquivo exato para correção.",
    },
    "sboms_gerados": {
        "o_que_e": "Quantidade de inventários de dependências (SBOM CycloneDX) gerados para os projetos.",
        "por_que_importa": "Permite saber exatamente qual biblioteca e versão roda em cada app.",
        "quem_age": "🛡️ Égide gera e atualiza os SBOMs automaticamente em cada ronda.",
    },
    "taxa_erro_audit": {
        "o_que_e": "Porcentagem de eventos com erro (`error`/`erro`/`failed`) na trilha central de auditoria nas últimas 24h.",
        "por_que_importa": "Picos acima de 5% denunciam algum loop de falha ou serviço quebrado em background.",
        "quem_age": "⚖️ Nêmesis agrupa os maiores geradores de erro e aciona 🔮 Dike (N2) se persistir.",
    },
    "acessos_negados": {
        "o_que_e": "Quantidade de requisições bloqueadas (`status=denied`, HTTP 401/403 ou ação protegida) em 24h.",
        "por_que_importa": "Ajuda a pegar tokens expirados, chamadas sem autenticação ou tentativas indevidas.",
        "quem_age": "⚖️ Nêmesis vigia a auditoria e aponta exatamente qual rota/cliente foi negado.",
    },
    "latencia_audit": {
        "o_que_e": "Tempo médio de resposta (em milissegundos) das chamadas HTTP, catálogo e WhatsApp (excluindo inferência LLM).",
        "por_que_importa": "Mostra se o Gateway e as integrações estão rápidos para responder (< 2000 ms).",
        "quem_age": "⚖️ Nêmesis monitora a média ponderada e sinaliza lentidão nos serviços.",
    },
    "retencao_audit": {
        "o_que_e": "Quantidade de registros antigos na auditoria acima do prazo de retenção (30 dias).",
        "por_que_importa": "Limpar registros expirados impede a tabela `audit_events` de crescer sem fim.",
        "quem_age": "⚖️ Nêmesis expurga automaticamente (`audit.purge_old`) em N1.",
    },
    "acerto_titular": {
        "o_que_e": "Taxa de sucesso nos últimos 7 dias do modelo titular escolhido pelo Prometeu.",
        "por_que_importa": "Se o titular começar a errar demais, todos os agentes que dependem dele perdem qualidade.",
        "quem_age": "🔥 Prometeu envia modelos instáveis para o 🌋 Tártaro e promove outra arma >= 75%.",
    },
    "timeouts_titular": {
        "o_que_e": "Número de timeouts sofridos pelo modelo titular nos últimos 7 dias.",
        "por_que_importa": "Timeouts frequentes indicam que o modelo está pesado demais para o contexto/RAM atual.",
        "quem_age": "🔥 Prometeu reduz `num_ctx` ou troca por arma mais leve no `/Volumes/Opa`.",
    },
    "modelos_quarentena": {
        "o_que_e": "Quantidade de modelos locais afastados temporariamente por excesso de erros ou timeouts.",
        "por_que_importa": "Evita que os agentes insistam num modelo quebrado ou lento.",
        "quem_age": "🔥 Prometeu gerencia os banimentos no 🌋 Tártaro e testa substitutas na Arena (P5).",
    },
    "modelos_fracos": {
        "o_que_e": "Quantos modelos ativos estão com taxa de sucesso abaixo de 50% nos últimos 7 dias.",
        "por_que_importa": "Modelos fracos geram retrabalho, cards ruins e delegações desnecessárias ao N2.",
        "quem_age": "🔥 Prometeu + 🗣️ Sócrates questionam e substituem por armas >= 75% na Arena.",
    },
    "apps_disponiveis": {
        "o_que_e": "Porcentagem das aplicações registradas no Gateway que estão online agora.",
        "por_que_importa": "Garante que Falador, Investigador, Obsidian e demais apps estejam respondendo.",
        "quem_age": "👁️ Argos monitora o pulso de todas e aciona os Semideuses se alguma cair.",
    },
    "apps_paradas": {
        "o_que_e": "Quantidade de aplicações ativas que pararam de responder ou estão com processo fora do ar.",
        "por_que_importa": "Deve ser 0 para que nenhuma app fique indisponível sem aviso.",
        "quem_age": "👁️ Argos detecta a queda e tenta recuperação/aviso imediato.",
    },
    "procs_saudaveis": {
        "o_que_e": "Porcentagem dos processos críticos do ecossistema (Gateway, Ollama, PostgreSQL, OpenMetadata, Apps) saudáveis.",
        "por_que_importa": "Se um processo base cair, várias apps param juntas.",
        "quem_age": "👁️ Argos vigia processos e portas em tempo real.",
    },
    "apps_bloqueadas": {
        "o_que_e": "Quantidade de apps temporariamente bloqueadas ou com erro de registro.",
        "por_que_importa": "App bloqueada não consegue usar a Fila de IA nem enviar notificações.",
        "quem_age": "👁️ Argos sinaliza para liberação ou correção de manifesto.",
    },
    "wa_mortos": {
        "o_que_e": "Mensagens na fila de saída do WhatsApp que esgotaram todas as tentativas e não foram entregues.",
        "por_que_importa": "Indica perda de avisos importantes ou desconexão do WhatsApp.",
        "quem_age": "⚡ Hermes reprocessa mensagens presas e avisa se a sessão do WhatsApp caiu.",
    },
    "wh_falhos": {
        "o_que_e": "Webhooks que falharam na entrega para as apps conectadas.",
        "por_que_importa": "Sem webhook, as apps não recebem respostas nem comandos vindos do WhatsApp.",
        "quem_age": "⚡ Hermes tenta reentrega automática em N1 antes de escalar.",
    },
    "kpis_no_verde": {
        "o_que_e": "Porcentagem de todos os KPIs vigiados pelo 🗣️ Sócrates que estão dentro da meta (BOM).",
        "por_que_importa": "Quando chega a 100%, significa que o ecossistema inteiro está saudável e Sócrates entra em paz.",
        "quem_age": "🗣️ Sócrates interroga o 👑 Olimpo a cada 60s (sem limite) até bater 100%.",
    },
    "agente_maturidade": {
        "o_que_e": "Nota de maturidade (Nível 0 a 5) medida em 100 métricas exclusivas do Agente do Gateway.",
        "por_que_importa": "Mostra exatamente quanto falta em autonomia N1, playbooks, armas, segurança, dados e testes de cada Guardião e do Olimpo.",
        "quem_age": "🗣️ Sócrates cobra o 👑 Olimpo que aciona o Guardião N1 (e o Conselho N2 se persistir).",
    },
    "kpis_ruins": {
        "o_que_e": "Quantidade de KPIs críticos (RUIM) abertos agora em Guardiões, Semideuses, Modelos e N2.",
        "por_que_importa": "Cada KPI ruim dispara cobrança automática em cascata: N1 → Esteira → N2.",
        "quem_age": "🗣️ Sócrates → 👑 Olimpo → Guardião/Semideus dono do KPI.",
    },
    "taxa_ajuste_n1": {
        "o_que_e": "Porcentagem das cobranças de Sócrates resolvidas em N1 (sem precisar escalar ao N2).",
        "por_que_importa": "Mede a autonomia real do sistema para se consertar sozinho.",
        "quem_age": "🔥 Prometeu melhora armas e `.md` dos agentes quando essa taxa cai.",
    },
    "vigilia_ininterrupta": {
        "o_que_e": "Indica se o loop 24/7 do 🗣️ Sócrates está vivo e batendo ponto regularmente.",
        "por_que_importa": "Sem vigília ativa, problemas silenciosos passam despercebidos.",
        "quem_age": "👑 Olimpo e 📐 Arquimedes acompanham o heartbeat do Sócrates.",
    },
    "score_arquitetura": {
        "o_que_e": "Nota global da arquitetura calculada pelo 📐 Arquimedes sobre os 8 pilares.",
        "por_que_importa": "Resume a conformidade estrutural de todo o Gateway.",
        "quem_age": "📐 Arquimedes revalida periodicamente e aponta exatamente o check que caiu.",
    },
    "pilares_criticos": {
        "o_que_e": "Quantidade de pilares da arquitetura com nota abaixo de 50%.",
        "por_que_importa": "Pilar crítico significa camada inteira degradada que precisa de atenção imediata.",
        "quem_age": "📐 Arquimedes + 🗣️ Sócrates priorizam a correção até zerar.",
    },
    "n2_offline_pronto": {
        "o_que_e": "Verifica se o Conselho N2 autônomo (`launchd` das 08:00 + `rodar_n2.sh` + CLI `agy`) está pronto para rodar mesmo com IDE fechada.",
        "por_que_importa": "Garante que as delegações N2 serão atendidas todo dia mesmo sem ninguém no teclado.",
        "quem_age": "📐 Arquimedes testa os 4 componentes do N2 offline continuamente.",
    },
    "fundacoes_dados": {
        "o_que_e": "Nota do pilar de Bancos PostgreSQL, FKs, SSD, Backups e Catálogo OpenMetadata.",
        "por_que_importa": "É a base onde toda a memória e estado das apps ficam guardados.",
        "quem_age": "🌿 Deméter, 🏺 Héstia e 🧠 Mnemosine mantêm essa base acima de 80%.",
    },
    "semideus_maturidade": {
        "o_que_e": "Nível de maturidade (0 a 5) do Semideus calculado sobre exatamente 100 métricas reais divididas em 10 dimensões (Runtime, Fila IA, Banco, Testes, SDLC/Odisseu, Segurança, Observabilidade, Mensageria/Disco, Git e Autonomia N1).",
        "por_que_importa": "Mostra com precisão cirúrgica o quão madura, segura e autônoma está cada aplicação e quais ações concretas fazem subir de nível.",
        "quem_age": "Cada Semideus acompanha suas 100 métricas, abre cards SDD na Esteira e é cobrado pelo 🗣️ Sócrates abaixo do Nível 4 (75%).",
    },
    "iris_cobertura_sla": {
        "o_que_e": "Percentual de cards da 🌈 Íris (`iris/prioridade-total`) com resposta de assumido ou rebaixamento do Zeus em até 1 ciclo do Odisseu.",
        "por_que_importa": "Garante que todo pedido do Felipe via Íris receba resposta imediata no Jira e feedback no WhatsApp sem fila travada.",
        "quem_age": "🧭 Odisseu varre `iris/prioridade-total` em toda rodada e 🌈 Íris acompanha até a entrega.",
    },
    "iris_aprovacao_zeus": {
        "o_que_e": "Percentual de cards da 🌈 Íris confirmados como prioridade máxima pelo ⚡ Zeus.",
        "por_que_importa": "Cards da Íris nascem aprovados no topo; Zeus só rebaixa diante de conflito crítico de segurança ou SLO crítico estourado.",
        "quem_age": "⚡ Zeus decide e registra justificativa no Jira; 🌈 Íris reporta qualquer rebaixamento.",
    },
    "iris_roteamento_app": {
        "o_que_e": "Porcentagem dos cards da 🌈 Íris que já carregam app válida via `sdlc/<app>/pronto-para-ia`.",
        "por_que_importa": "Permite encaminhar imediatamente para a esteira da app certa (ex.: falador ou gateway).",
        "quem_age": "🧭 Odisseu resolve a app e 🌈 Íris valida o contrato duplo.",
    },
    "iris_taxa_entrega": {
        "o_que_e": "Percentual dos cards prioritários da 🌈 Íris já assumidos ou entregues com status concluído.",
        "por_que_importa": "Mede vazão real da linha expressa da mensageira externa até a produção.",
        "quem_age": "🌈 Íris + 🧭 Odisseu + 🏛️ Atlas (Esteira SDLC).",
    },
    "omega_maturidade": {
        "o_que_e": "Métrica Superior Ω Ômega (0–100%): maturidade ponderada por criticidade somando TODOS os agentes, Semideuses, Tártaro e camadas (>= 100 métricas cada).",
        "por_que_importa": "Une cada indicador do sistema num placar único com pesos reais, grafo de amarrações e auto-entrada obrigatória de novos agentes.",
        "quem_age": "Ω Ômega consolidado no Panteão; abra a aba Ω Ômega para ver o grafo ponderado.",
    },
    "confiabilidade_metricas": {
        "o_que_e": "Percentual das métricas Ω Ômega em verde que passaram na auditoria independente da ⚖️ Nêmesis (zero hardcoded True, zero 0/0 vazio e zero contradição ao vivo).",
        "por_que_importa": "Garante que nenhum painel exiba verde falso quando o sistema ou catálogo tem problema real.",
        "quem_age": "⚖️ Nêmesis analisa código (AST), banco PG e OpenMetadata e cobra correções via 🗣️ Sócrates.",
    },
    "cobertura_tabelas_om": {
        "o_que_e": "Porcentagem de todas as tabelas reais dos bancos PostgreSQL do Mac que estão efetivamente catalogadas no OpenMetadata.",
        "por_que_importa": "Evita app ou tabela nova ficar invisível fora da governança e documentação de dados.",
        "quem_age": "📜 Mnemosine audita o OpenMetadata (:8585) e dispara sincronização integral automática em N1.",
    },
}


def explicar_metrica(metric_id: str, *, nome: str = "", dono: str = "", meta: str = "", detalhe: str = "") -> dict[str, str]:
    """Devolve explicação clara (`o_que_e`, `por_que_importa`, `quem_age`) para QUALQUER métrica."""
    base = EXPLICACOES_METRICAS.get(metric_id)
    if base:
        return dict(base)
    low = (metric_id or "").lower()
    if "solucao" in low or "ajuste" in low:
        return {
            "o_que_e": f"Porcentagem de problemas que {dono or 'o agente'} resolveu sozinho em N1 ({nome}).",
            "por_que_importa": "Quanto maior, mais autônomo o agente é e menos depende do N2.",
            "quem_age": f"{dono or 'O agente'} + 🔥 Prometeu (melhorando arma e manual `.md`).",
        }
    if "erro" in low or "falha" in low:
        return {
            "o_que_e": f"Mede ocorrências de erro monitoradas em {nome or metric_id} (meta: {meta or '= 0'}).",
            "por_que_importa": "Erros recorrentes travam o fluxo e degradam a confiabilidade da app.",
            "quem_age": f"{dono or 'Guardião/Semideus'} tenta autocura N1 → Esteira SDLC → N2 se falhar.",
        }
    if "card" in low or "prontidao" in low:
        return {
            "o_que_e": f"Mede a qualidade ou taxa de aprovação de cards SDD na Esteira ({nome or metric_id}).",
            "por_que_importa": "Cards bem escritos passam de 1ª na Esteira sem gastar voltas de LLM.",
            "quem_age": "🧭 Odisseu audita/reescreve o card e 🏛️ Atlas sustenta a Esteira.",
        }
    if "catalog" in low or "om_" in low or "tabela" in low:
        return {
            "o_que_e": f"Indicador do catálogo de dados e metadados ({nome or metric_id}, meta {meta or '-'}).",
            "por_que_importa": "Mantém todas as apps e tabelas documentadas e rastreáveis no OpenMetadata.",
            "quem_age": "🧠 Mnemosine sincroniza e corrige o catálogo automaticamente.",
        }
    return {
        "o_que_e": f"Indicador operacional '{nome or metric_id}' acompanhado por {dono or 'panteão'} (meta {meta or '-'}).",
        "por_que_importa": f"Ajuda a detectar desvios cedo antes que virem falha grave ({detalhe or 'monitorado ao vivo'}).",
        "quem_age": f"{dono or 'Guardião responsável'} aplica autocura N1 e 🗣️ Sócrates cobra se sair da meta.",
    }


def _timeline_ao_vivo(limit: int = 40) -> list[dict[str, Any]]:
    """Intercala em ordem cronológica tudo o que aconteceu recentemente no ecossistema."""
    eventos: list[dict[str, Any]] = []

    try:
        for r in db.query(
            "SELECT criado_em, kpi_nome, alvo_agente, veredito, pergunta_socrates, acao_n1, status, modelo "
            "FROM socrates_interrogatorios ORDER BY criado_em DESC LIMIT 20"
        ):
            st = str(r.get("status") or "")
            eventos.append({
                "ts": float(r.get("criado_em") or 0),
                "fonte": "socrates",
                "icone": "🗣️",
                "ator": f"Sócrates → {r.get('alvo_agente') or 'olimpo'}",
                "titulo": f"[{r.get('veredito')}] {r.get('kpi_nome')}",
                "detalhe": (r.get("acao_n1") or r.get("pergunta_socrates") or "")[:220],
                "modelo": r.get("modelo") or "",
                "nivel": "ok" if st == "resolvido_n1" else ("warn" if st in ("em_esteira", "em_ajuste") else "bad"),
            })
    except Exception:
        pass

    try:
        for r in db.query(
            "SELECT criado_em, agente, tipo, alvo, acao_tomada, status, modelo "
            "FROM panteao_acoes ORDER BY criado_em DESC LIMIT 20"
        ):
            ag = str(r.get("agente") or "")
            meta_ag = panteao.PANTEAO.get(ag) or ({"icone": "🌈", "nome": "Íris"} if ag == "iris" else {})
            ic = meta_ag.get("icone", "⚡")
            st = str(r.get("status") or "")
            eventos.append({
                "ts": float(r.get("criado_em") or 0),
                "fonte": "guardioes",
                "icone": ic,
                "ator": meta_ag.get("nome", ag),
                "titulo": f"{r.get('tipo')} · {r.get('alvo') or '-'}",
                "detalhe": str(r.get("acao_tomada") or "")[:220],
                "modelo": r.get("modelo") or "",
                "nivel": "ok" if st in ("autocura", "tratado") else ("warn" if st == "delegado" else "bad"),
            })
    except Exception:
        pass

    try:
        for r in db.query(
            "SELECT criado_em, tipo, alvo, acao_tomada, status "
            "FROM cerbero_acoes ORDER BY criado_em DESC LIMIT 12"
        ):
            st = str(r.get("status") or "")
            eventos.append({
                "ts": float(r.get("criado_em") or 0),
                "fonte": "guardioes",
                "icone": "🐺",
                "ator": "Cérbero",
                "titulo": f"{r.get('tipo')} · {r.get('alvo') or '-'}",
                "detalhe": str(r.get("acao_tomada") or "")[:220],
                "modelo": "",
                "nivel": "ok" if st in ("autocura", "tratado") else ("warn" if st == "delegado" else "bad"),
            })
    except Exception:
        pass

    try:
        for r in db.query(
            "SELECT atualizado_em, app, semideus, card_key, titulo, status "
            "FROM semideuses_milagres ORDER BY atualizado_em DESC LIMIT 10"
        ):
            st = str(r.get("status") or "")
            eventos.append({
                "ts": float(r.get("atualizado_em") or 0),
                "fonte": "semideuses",
                "icone": "⚔️",
                "ator": f"{r.get('semideus')} ({r.get('app')})",
                "titulo": f"Card {r.get('card_key') or '-'} ({st})",
                "detalhe": str(r.get("titulo") or "")[:220],
                "modelo": "",
                "nivel": "ok" if st == "concluido" else ("bad" if st == "falhou" else "warn"),
            })
    except Exception:
        pass

    try:
        for r in db.query(
            "SELECT medido_em, model, funcao, nota_pct, latencia_s "
            "FROM prometeu_provas ORDER BY medido_em DESC LIMIT 10"
        ):
            nota = float(r.get("nota_pct") or 0)
            eventos.append({
                "ts": float(r.get("medido_em") or 0),
                "fonte": "arena",
                "icone": "🔥",
                "ator": "Arena Prometeu",
                "titulo": f"{r.get('model')} em {r.get('funcao')} → {nota:.0f}%",
                "detalhe": f"Prova concluída em {r.get('latencia_s')}s (meta >= 75% para arma boa)",
                "modelo": str(r.get("model") or ""),
                "nivel": "ok" if nota >= 75.0 else ("warn" if nota >= 50.0 else "bad"),
            })
    except Exception:
        pass

    try:
        for r in db.query(
            "SELECT ts, module, app, action, target, status, error "
            "FROM audit_events WHERE status IN ('erro','error','failed','denied') ORDER BY id DESC LIMIT 12"
        ):
            eventos.append({
                "ts": float(r.get("ts") or 0),
                "fonte": "auditoria",
                "icone": "⚖️",
                "ator": f"Auditoria · {r.get('module') or '-'}",
                "titulo": f"[{r.get('status')}] {r.get('action')} ({r.get('target') or r.get('app') or '-'})",
                "detalhe": str(r.get("error") or "")[:220],
                "modelo": "",
                "nivel": "bad" if r.get("status") != "denied" else "warn",
            })
    except Exception:
        pass

    eventos.sort(key=lambda x: -float(x.get("ts") or 0))
    return eventos[:max(10, min(int(limit), 100))]


def serie_ao_vivo(
    janela_min: int = 60,
    agora: float | None = None,
    *,
    mem: dict[str, Any] | None = None,
    fila_info: dict[str, Any] | None = None,
    agentes_agora: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Monta série temporal ao vivo (Mac: temp/swap/RAM + atividade IA + cards SDLC + erros) e narrativa do momento."""
    now = float(agora if agora is not None else time.time())
    if janela_min >= 1440:
        janela_min, passo_min = 1440, 60
    elif janela_min >= 360:
        janela_min, passo_min = 360, 15
    else:
        janela_min, passo_min = 60, 2

    passo_s = passo_min * 60
    n_baldes = max(1, janela_min // passo_min)
    fim_alinhado = (int(now) // passo_s + 1) * passo_s
    inicio = fim_alinhado - n_baldes * passo_s

    baldes: list[dict[str, Any]] = []
    for i in range(n_baldes):
        ts_b = float(inicio + i * passo_s)
        dt = datetime.datetime.fromtimestamp(ts_b)
        lbl = dt.strftime("%H:%M")
        baldes.append({
            "ts": ts_b,
            "label": lbl,
            "_temps": [],
            "_swaps": [],
            "_rams": [],
            "ia_ok": 0,
            "ia_falha": 0,
            "cards_ok": 0,
            "cards_falha": 0,
            "erros": 0,
            "eventos": [],
        })

    def _idx(ts_val: float | None) -> int | None:
        if ts_val is None:
            return None
        v = float(ts_val)
        if v < inicio or v > fim_alinhado:
            return None
        pos = int((v - inicio) // passo_s)
        return max(0, min(n_baldes - 1, pos))

    def _add_ev(idx: int, txt: str) -> None:
        evs = baldes[idx]["eventos"]
        if txt and len(evs) < 4 and txt not in evs:
            evs.append(txt[:90])

    # 1. Leituras do Mac (temperatura, swap, RAM livre)
    temps_all: list[float] = []
    swaps_all: list[float] = []
    try:
        rows_mem = db.query(
            "SELECT ts, temp_c, swap_gb, livre_gb FROM memoria_leituras WHERE ts >= ? ORDER BY ts ASC",
            (inicio,),
        )
        for r in rows_mem:
            i = _idx(r.get("ts"))
            if i is None:
                continue
            tc = r.get("temp_c")
            if tc is not None and float(tc) > 0:
                baldes[i]["_temps"].append(float(tc))
                temps_all.append(float(tc))
            sw = r.get("swap_gb")
            if sw is not None:
                baldes[i]["_swaps"].append(float(sw))
                swaps_all.append(float(sw))
            rm = r.get("livre_gb")
            if rm is not None:
                baldes[i]["_rams"].append(float(rm))
    except Exception:
        pass

    # 2. Tarefas de IA (fila local/externa)
    try:
        rows_ai = db.query(
            "SELECT created_at, started_at, finished_at, app, category, model, status "
            "FROM ai_tasks WHERE created_at >= ? ORDER BY created_at ASC",
            (inicio,),
        )
        for r in rows_ai:
            ts_ref = r.get("finished_at") or r.get("started_at") or r.get("created_at")
            i = _idx(ts_ref)
            if i is None:
                continue
            st = str(r.get("status") or "").lower()
            if st in ("failed", "error", "timeout", "cancelled"):
                baldes[i]["ia_falha"] += 1
                _add_ev(i, f"IA falhou ({r.get('app') or r.get('category')}: {r.get('model')})")
            else:
                baldes[i]["ia_ok"] += 1
    except Exception:
        pass

    # 3. Cards da Esteira SDLC (kv sdlc_execucoes + historico)
    execs_vistos: set[tuple[str, int]] = set()
    try:
        for e in (db.kv_get("sdlc_execucoes") or []):
            if not isinstance(e, dict):
                continue
            ts_ref = e.get("fim") or e.get("inicio")
            i = _idx(ts_ref)
            if i is None:
                continue
            k = str(e.get("key") or "")
            sig = (k, round(float(ts_ref or 0)))
            if sig in execs_vistos:
                continue
            execs_vistos.add(sig)
            st = str(e.get("status") or "")
            orig = "agy" if str(e.get("modelo") or "").startswith("agy/") else "local"
            if st in ("aprovado", "aplicado"):
                baldes[i]["cards_ok"] += 1
                _add_ev(i, f"✅ {k} ({orig})")
            elif st.startswith("falhou") or st in ("reprovado", "entrada_barrada"):
                baldes[i]["cards_falha"] += 1
                _add_ev(i, f"❌ {k} ({st})")
    except Exception:
        pass

    # 4. Erros e eventos críticos na auditoria
    try:
        rows_err = db.query(
            "SELECT ts, module, action, target, status, error FROM audit_events "
            "WHERE ts >= ? AND status IN ('erro','error','failed','denied') ORDER BY ts ASC",
            (inicio,),
        )
        for r in rows_err:
            i = _idx(r.get("ts"))
            if i is None:
                continue
            baldes[i]["erros"] += 1
            _add_ev(i, f"🔴 {r.get('module')}:{r.get('action')} ({r.get('target') or '-'})")
    except Exception:
        pass

    pontos: list[dict[str, Any]] = []
    tot_ia_ok = tot_ia_falha = tot_cards_ok = tot_cards_falha = tot_erros = 0
    for b in baldes:
        t_med = round(sum(b["_temps"]) / len(b["_temps"]), 1) if b["_temps"] else None
        sw_med = round(sum(b["_swaps"]) / len(b["_swaps"]), 2) if b["_swaps"] else None
        rm_med = round(sum(b["_rams"]) / len(b["_rams"]), 2) if b["_rams"] else None
        tot_ia_ok += b["ia_ok"]
        tot_ia_falha += b["ia_falha"]
        tot_cards_ok += b["cards_ok"]
        tot_cards_falha += b["cards_falha"]
        tot_erros += b["erros"]
        pontos.append({
            "ts": b["ts"],
            "label": b["label"],
            "temp_c": t_med,
            "swap_gb": sw_med,
            "ram_livre_gb": rm_med,
            "ia_ok": b["ia_ok"],
            "ia_falha": b["ia_falha"],
            "cards_ok": b["cards_ok"],
            "cards_falha": b["cards_falha"],
            "erros": b["erros"],
            "eventos": b["eventos"],
        })

    # Estado atual do modo calor (Talos), Esteira, Fila e Jano
    calor = {"ativo": False, "entrar_c": 85.0, "sair_c": 65.0, "temp_c": None}
    try:
        from . import talos_calor
        c_est = talos_calor.estado() or {}
        calor["ativo"] = bool(c_est.get("ativo"))
        if c_est.get("entrar_c") is not None:
            calor["entrar_c"] = float(c_est["entrar_c"])
        if c_est.get("sair_c") is not None:
            calor["sair_c"] = float(c_est["sair_c"])
        if c_est.get("temp_c") is not None:
            calor["temp_c"] = float(c_est["temp_c"])
    except Exception:
        pass

    temp_atual = calor["temp_c"]
    if temp_atual is None and mem and mem.get("temp_c") is not None:
        temp_atual = float(mem["temp_c"])
    if temp_atual is None and temps_all:
        temp_atual = round(temps_all[-1], 1)

    sdlc_ag = db.kv_get("sdlc_agora") or {}
    jano_fila_n = 0
    try:
        from . import jano
        jano_fila_n = len(jano.fila())
    except Exception:
        pass

    pausada = False
    try:
        q = ai_queue.get_queue()
        pausada = bool(getattr(q, "_paused", False))
    except Exception:
        pass

    ag_list = agentes_agora or []
    ag_trab = sum(1 for a in ag_list if str(a.get("etapa") or "") not in ("", "ocioso", "vigiando", "pausado", "saudavel"))
    ag_alerta = sum(1 for a in ag_list if a.get("status") in ("warn", "bad"))
    ag_vig = max(0, len(ag_list) - ag_trab)

    # Frase explicativa em português simples do que está acontecendo AGORA
    partes_narr: list[str] = []
    if temp_atual is not None:
        if calor["ativo"]:
            partes_narr.append(f"Mac em {temp_atual:.1f} °C com modo calor ativo (Talos fechou o Ollama até ≤ {calor['sair_c']:.1f} °C)")
        else:
            partes_narr.append(f"Mac em {temp_atual:.1f} °C (temperatura normal; modelos locais liberados)")
    elif calor["ativo"]:
        partes_narr.append(f"Modo calor ativo (Ollama fechado até ≤ {calor['sair_c']:.1f} °C)")

    if fila_info and fila_info.get("ativo"):
        at = fila_info["ativo"]
        partes_narr.append(f"Fila IA rodando {at.get('app') or at.get('category')} em {at.get('model')}")
    elif pausada or calor["ativo"]:
        partes_narr.append("Fila local pausada; Esteira rodando via agy na nuvem")
    else:
        n_esp = len((fila_info or {}).get("na_fila") or [])
        partes_narr.append(f"Fila local livre ({n_esp} aguardando)")

    if sdlc_ag.get("alvo") and sdlc_ag.get("etapa") not in (None, "", "pronto", "falhou", "ocioso"):
        partes_narr.append(f"Esteira trabalhando em {sdlc_ag['alvo']} ({sdlc_ag.get('etapa')})")

    jan_txt = "última 1h" if janela_min == 60 else ("últimas 6h" if janela_min == 360 else "últimas 24h")
    partes_narr.append(
        f"Na {jan_txt}: {tot_ia_ok} tarefas IA, {tot_cards_ok} cards ok"
        + (f", {tot_cards_falha} cards falhos" if tot_cards_falha else "")
        + (f" e {tot_erros} erro(s)" if tot_erros else " e zero erros")
    )

    return {
        "janela_min": janela_min,
        "passo_min": passo_min,
        "limites": {
            "entrar_c": round(calor["entrar_c"], 1),
            "sair_c": round(calor["sair_c"], 1),
            "modo_calor": calor["ativo"],
        },
        "resumo_narrativo": " · ".join(partes_narr) + ".",
        "fluxo": {
            "mac": {
                "temp_c": round(temp_atual, 1) if temp_atual is not None else None,
                "ram_livre_gb": round(float((mem or {}).get("livre_gb") or 0), 2),
                "swap_gb": round(float((mem or {}).get("swap_gb") or 0), 2),
                "modo_calor": calor["ativo"],
                "sair_c": round(calor["sair_c"], 1),
            },
            "ia": {
                "ollama_fechado": calor["ativo"],
                "pausada": pausada,
                "ativo": (fila_info or {}).get("ativo"),
                "na_fila": len((fila_info or {}).get("na_fila") or []),
                "esteira_etapa": sdlc_ag.get("etapa") or "ocioso",
                "esteira_alvo": sdlc_ag.get("alvo") or "",
                "esteira_modelo": sdlc_ag.get("modelo") or "",
            },
            "agentes": {
                "trabalhando": ag_trab,
                "vigiando": ag_vig,
                "alerta": ag_alerta,
                "total": len(ag_list),
            },
            "entregas": {
                "cards_ok": tot_cards_ok,
                "cards_falha": tot_cards_falha,
                "ia_ok": tot_ia_ok,
                "erros": tot_erros,
                "jano_fila": jano_fila_n,
            },
        },
        "totais": {
            "ia_ok": tot_ia_ok,
            "ia_falha": tot_ia_falha,
            "cards_ok": tot_cards_ok,
            "cards_falha": tot_cards_falha,
            "erros": tot_erros,
            "temp_media_c": round(sum(temps_all) / len(temps_all), 1) if temps_all else None,
            "temp_pico_c": round(max(temps_all), 1) if temps_all else None,
            "swap_pico_gb": round(max(swaps_all), 2) if swaps_all else None,
        },
        "pontos": pontos,
    }


def snapshot_tempo_real(limit_timeline: int = 40, janela_min: int = 60) -> dict[str, Any]:
    """Retorna visão unificada em tempo real: pulso do Mac/Fila, todos os agentes agora, cada métrica explicada e timeline."""
    now = time.time()
    pan = panteao.estado_completo_panteao()
    arq = arquimedes.mapa_arquitetura()
    mem = macmem.estado(max_age_s=2)
    h_saude = hestia.coletar_saude()
    vol_mod = h_saude.get("modelos_volume") or hestia.espaco_modelos_ollama()
    dora = sdlc_metricas.metricas_dora()
    armas_kv = (db.kv_get(prometeu.KV_ARMAS_AGENTES) or {}).get("agentes") or {}

    # Estado instantâneo da Fila de IA
    fila_info: dict[str, Any] = {"ativo": None, "na_fila": [], "baixando": [], "instalados": []}
    try:
        q = ai_queue.get_queue()
        with q._lock:
            at = q._active
            fila_info["ativo"] = (
                {
                    "task_id": at.task_id, "app": at.app, "category": at.category,
                    "title": at.title, "model": at.model, "priority": at.priority,
                    "duracao_s": round(now - float(at.started_at or now), 1),
                }
                if at else None
            )
            fila_info["na_fila"] = [
                {"task_id": t.task_id, "app": t.app, "category": t.category, "title": t.title, "model": t.model, "priority": t.priority}
                for t in list(q._heap)[:10]
            ]
        fila_info["baixando"] = list((getattr(q, "_baixando_todos", None) or {}).values())
        fila_info["instalados"] = atlas._modelos_instalados_fila()
    except Exception:
        pass

    # O que cada agente (Guardiões + Semideuses) está fazendo AGORA
    agentes_agora: list[dict[str, Any]] = []
    for a in pan.get("agentes") or []:
        aid = str(a.get("id") or "")
        av = a.get("ao_vivo") or {}
        nota = a.get("nota_slos_pct")
        arma = (armas_kv.get(aid) or {}).get("modelo") or av.get("modelo") or "-"
        mat_a = a.get("maturidade") or {}
        mat_txt = f" · 🏆 Nível {mat_a['nivel_int']}/5 ({mat_a['nota_pct']}%)" if mat_a else ""
        agentes_agora.append({
            "id": aid,
            "tipo": "guardiao",
            "icone": a.get("icone") or "⚡",
            "nome": a.get("nome") or aid,
            "parceiro_n2": a.get("parceiro_n2") or "",
            "etapa": av.get("etapa") or "vigiando",
            "alvo": av.get("alvo") or "",
            "detalhe": (av.get("detalhe") or "Em vigilância contínua") + mat_txt,
            "quando": av.get("ts") or av.get("atualizado_em"),
            "arma": arma,
            "nota_slos_pct": nota,
            "maturidade_nivel": mat_a.get("nivel_int") if mat_a else None,
            "maturidade_pct": mat_a.get("nota_pct") if mat_a else None,
            "status": "ok" if (nota is None or float(nota) >= 80.0) else ("warn" if float(nota) >= 50.0 else "bad"),
            "tab": aid,
        })
    for sm in pan.get("semideuses") or []:
        app = str(sm.get("app") or "")
        if app == "esteira-demo":
            continue
        sa = sm.get("saude") or {}
        st_s = str(sa.get("status") or "saudavel")
        mat_s = sm.get("maturidade") or {}
        mat_txt = f" · 🏆 Nível {mat_s['nivel_int']}/5 ({mat_s['nota_pct']}%)" if mat_s else ""
        agentes_agora.append({
            "id": f"semideus:{app}",
            "tipo": "semideus",
            "icone": sm.get("icone") or "⚔️",
            "nome": f"{sm.get('nome')} ({app})",
            "parceiro_n2": "Conselho N2",
            "etapa": st_s,
            "alvo": app,
            "detalhe": f"{sa.get('erros_ativos', 0)} erro(s) ativo(s) · {sm.get('cards_criados', 0)} card(s) criados{mat_txt}",
            "quando": sa.get("timestamp"),
            "arma": (armas_kv.get("semideus") or {}).get("modelo") or "-",
            "nota_slos_pct": sm.get("nota_slos_pct"),
            "maturidade_nivel": mat_s.get("nivel_int") if mat_s else None,
            "maturidade_pct": mat_s.get("nota_pct") if mat_s else None,
            "status": "ok" if st_s == "saudavel" else ("warn" if st_s == "atencao" else "bad"),
            "tab": "semideuses",
        })

    # Catálogo completo de TODAS as métricas vivas — cada uma com explicação clara!
    metricas: list[dict[str, Any]] = []

    def _add_m(mid: str, grupo: str, dono: str, icone: str, nome: str, valor: Any, meta: str, ok: bool, critica: bool, detalhe: str, tab: str) -> None:
        exp = explicar_metrica(mid, nome=nome, dono=dono, meta=meta, detalhe=detalhe)
        metricas.append({
            "id": mid,
            "grupo": grupo,
            "dono": dono,
            "icone": icone,
            "nome": nome,
            "valor": str(valor),
            "meta": meta,
            "ok": bool(ok),
            "status": "ok" if ok else ("bad" if critica else "warn"),
            "detalhe": detalhe,
            "tab": tab,
            **exp,
        })

    rg = pan.get("resumo_global") or {}
    sc_arq = float(arq.get("score_arquitetura_pct") or 0.0)
    _add_m("score_arquitetura_pct", "Global", "Arquimedes", "🏛️", "Nota Global da Arquitetura", f"{sc_arq}%", ">= 80%",
           sc_arq >= 80.0, sc_arq < 55.0, f"{arq.get('saudaveis', 0)}/{arq.get('total_pilares', 8)} pilares verdes", "arquitetura")
    try:
        from . import omega
        om = omega.obter_omega_resumo_salvo(max_age_s=86400.0)
        if om:
            _add_m(
                "omega_maturidade", "Global", "Ω Ômega", "Ω", "Métrica Superior Ω Ômega",
                f"{om['nota_pct']}% (Nv.{om['nivel_int']}/5)", ">= 75%",
                float(om["nota_pct"]) >= 75.0, float(om["nota_pct"]) < 50.0,
                f"{om['metricas_ok']}/{om['total_metricas']} métricas OK · {om['agentes_conformes']}/{om['total_entidades']} entidades >=100",
                "omega",
            )
    except Exception:
        pass
    slos_glob = float(rg.get("nota_slos_global_pct") or 0.0)
    _add_m("nota_slos_global", "Global", "Olimpo", "👑", "SLOs Globais do Panteão", f"{slos_glob}%", ">= 80%",
           slos_glob >= 80.0, slos_glob < 55.0, f"{rg.get('slos_verdes', 0)}/{rg.get('slos_total', 0)} metas verdes", "olimpo")
    pend_n2 = int(rg.get("delegacoes_pendentes") or 0)
    _add_m("delegacoes_pendentes", "Global", "Conselho N2", "⚖️", "Delegações Abertas (N2)", pend_n2, "<= 10",
           pend_n2 <= 10, pend_n2 > 25, "Escala final só quando N1 + Esteira falham", "atlas")
    _add_m("modelos_volume_gb", "Armazenamento", "Héstia", "💾", f"Volume das Armas ({'Externo' if vol_mod.get('externo') else 'SSD'})",
           f"{vol_mod.get('livre_gb', 0)} GB livres", ">= 10 GB", float(vol_mod.get("livre_gb") or 0) >= 10.0,
           not vol_mod.get("montado", True) or float(vol_mod.get("livre_gb") or 0) < 4.0,
           f"{vol_mod.get('caminho')} ({vol_mod.get('uso_pct', 0)}% usado de {vol_mod.get('total_gb', 0)} GB)", "hestia")

    # DORA (Esteira SDLC) — aceita tanto dict {valor, nivel} quanto número escalar
    def _dora_item(chave: str, chave_alt: str = "") -> tuple[Any, str]:
        raw = dora.get(chave)
        if raw is None and chave_alt:
            raw = dora.get(chave_alt)
        if isinstance(raw, dict):
            return raw.get("valor"), str(raw.get("nivel") or "-")
        return raw, str(dora.get(f"{chave}_nivel") or "-")

    df_v, df_n = _dora_item("deployment_frequency", "frequencia_deploy")
    lt_v, lt_n = _dora_item("lead_time_for_changes", "lead_time_min")
    cfr_v, cfr_n = _dora_item("change_failure_rate", "taxa_falha_pct")
    mttr_v, mttr_n = _dora_item("mttr", "mttr_min")
    _add_m("dora_deploy_freq", "DORA (Esteira)", "Atlas", "🚀", "Frequência de Entrega (DORA)", f"{df_v if df_v is not None else 0}/sem", ">= 3/sem",
           float(df_v or 0) >= 3, False, f"nível {df_n}", "esteira")
    _add_m("dora_lead_time", "DORA (Esteira)", "Atlas", "⏱️", "Lead Time de Mudança (DORA)", f"{lt_v if lt_v is not None else '-'} min", "<= 30 min",
           lt_v is None or float(lt_v or 0) <= 30, False, f"nível {lt_n}", "esteira")
    _add_m("dora_change_fail_rate", "DORA (Esteira)", "Atlas", "📉", "Taxa de Falha em Mudanças (DORA)", f"{cfr_v if cfr_v is not None else 0}%", "<= 15%",
           float(cfr_v or 0) <= 15.0, float(cfr_v or 0) > 40.0, f"nível {cfr_n}", "esteira")
    _add_m("dora_mttr", "DORA (Esteira)", "Atlas", "🩹", "Tempo de Recuperação MTTR (DORA)", f"{mttr_v if mttr_v is not None else '-'} min", "<= 60 min",
           mttr_v is None or float(mttr_v or 0) <= 60, False, f"nível {mttr_n}", "esteira")

    # Todos os SLOs de todos os 15 Guardiões
    for a in pan.get("agentes") or []:
        aid = str(a.get("id") or "")
        anome = str(a.get("nome") or aid)
        aic = str(a.get("icone") or "⚡")
        for s in a.get("slos") or []:
            sid = str(s.get("id") or "")
            ok = bool(s.get("ok"))
            sev = str(s.get("severidade") or ("ok" if ok else "atencao"))
            val = f"{s.get('valor')}{s.get('unidade', '')}"
            _add_m(sid, f"{aic} {anome}", anome, aic, str(s.get("nome") or sid), val, str(s.get("meta") or ""),
                   ok, sev == "critica", str(s.get("detalhe") or ""), aid)
        mat_a = a.get("maturidade") or {}
        if mat_a:
            nv_i = int(mat_a.get("nivel_int") or 0)
            nota_m = float(mat_a.get("nota_pct") or 0.0)
            m_ok = int(mat_a.get("metricas_ok") or 0)
            pior = mat_a.get("pior_dimensao") or {}
            _add_m(
                "agente_maturidade",
                f"{aic} {anome}",
                anome,
                "🏆",
                f"{anome} · Maturidade (100 métricas)",
                f"Nível {nv_i}/5 ({nota_m}%)",
                ">= Nível 4 (75%)",
                nota_m >= 75.0,
                nv_i <= 2,
                f"{m_ok}/100 OK · Pior dimensão: {pior.get('id', '-')} {pior.get('nome', '')} ({pior.get('nota_pct', 0)}%)",
                aid,
            )

    mat_ol = rg.get("maturidade_olimpo") or {}
    if mat_ol:
        nv_i = int(mat_ol.get("nivel_int") or 0)
        nota_m = float(mat_ol.get("nota_pct") or 0.0)
        m_ok = int(mat_ol.get("metricas_ok") or 0)
        pior = mat_ol.get("pior_dimensao") or {}
        _add_m(
            "agente_maturidade",
            "👑 Olimpo",
            "Olimpo",
            "🏆",
            "Olimpo · Maturidade (100 métricas)",
            f"Nível {nv_i}/5 ({nota_m}%)",
            ">= Nível 4 (75%)",
            nota_m >= 75.0,
            nv_i <= 2,
            f"{m_ok}/100 OK · Pior dimensão: {pior.get('id', '-')} {pior.get('nome', '')} ({pior.get('nota_pct', 0)}%)",
            "olimpo",
        )

    # 🌈 Íris (Mensageira Externa & Fila Prioritária)
    try:
        from . import iris, iris_metricas
        est_i = iris.estado_completo()
        sa_i = est_i.get("saude") or {}
        av_i_live = est_i.get("ao_vivo") or {}
        mat_i = est_i.get("maturidade") or iris_metricas.obter_maturidade_iris_salva()
        nota_i_slos = float(est_i.get("nota_slos_pct") or 100.0)
        mat_txt_i = f" · 🏆 Nível {mat_i['nivel_int']}/5 ({mat_i['nota_pct']}%)" if mat_i else ""
        agentes_agora.append({
            "id": "iris",
            "tipo": "guardiao",
            "icone": "🌈",
            "nome": "Íris",
            "parceiro_n2": "Zeus / Odisseu",
            "etapa": (est_i.get("estado") or {}).get("etapa") or "vigiando",
            "alvo": ", ".join(sa_i.get("fila_ordem") or [])[:40] or "KAN-2397",
            "detalhe": (av_i_live.get("mensagem") or f"{sa_i.get('cards_ativos', 0)} ativo(s) · SLA {sa_i.get('cobertura_sla_pct', 100.0)}%") + mat_txt_i,
            "quando": (est_i.get("estado") or {}).get("atualizado_em"),
            "arma": (armas_kv.get("iris") or {}).get("modelo") or "-",
            "nota_slos_pct": nota_i_slos,
            "maturidade_nivel": mat_i.get("nivel_int") if mat_i else None,
            "maturidade_pct": mat_i.get("nota_pct") if mat_i else None,
            "status": "ok" if nota_i_slos >= 75.0 else ("warn" if nota_i_slos >= 50.0 else "bad"),
            "tab": "iris",
        })
        for s in est_i.get("slos") or []:
            sid = str(s.get("id") or "")
            ok = bool(s.get("ok"))
            sev = str(s.get("severidade") or ("ok" if ok else "atencao"))
            val = f"{s.get('valor')}{s.get('unidade', '')}"
            _add_m(sid, "🌈 Íris", "Íris", "🌈", str(s.get("nome") or sid), val, str(s.get("meta") or ""),
                   ok, sev == "critica", str(s.get("detalhe") or ""), "iris")
        if mat_i:
            nv_i = int(mat_i.get("nivel_int") or 0)
            nota_m = float(mat_i.get("nota_pct") or 0.0)
            m_ok = int(mat_i.get("metricas_ok") or 0)
            _add_m("agente_maturidade", "🌈 Íris", "Íris", "🏆", "Íris · Maturidade (100 métricas)",
                   f"Nível {nv_i}/5 ({nota_m}%)", ">= Nível 4 (75%)", nota_m >= 75.0, nv_i <= 2,
                   f"{m_ok}/100 métricas OK", "iris")
    except Exception:
        pass

    # SLOs dos 5 Semideuses
    for sm in pan.get("semideuses") or []:
        app = str(sm.get("app") or "")
        if app == "esteira-demo":
            continue
        snome = f"{sm.get('nome')} ({app})"
        sic = str(sm.get("icone") or "⚔️")
        for s in sm.get("slos") or []:
            sid = f"semideus_{s.get('id')}"
            ok = bool(s.get("ok"))
            sev = str(s.get("severidade") or ("ok" if ok else "atencao"))
            val = f"{s.get('valor')}{s.get('unidade', '')}"
            _add_m(sid, "⚔️ Semideuses", snome, sic, f"{app} · {s.get('nome')}", val, str(s.get("meta") or ""),
                   ok, sev == "critica", str(s.get("detalhe") or ""), "semideuses")
        mat_s = sm.get("maturidade") or {}
        if mat_s:
            nv_i = int(mat_s.get("nivel_int") or 0)
            nota_m = float(mat_s.get("nota_pct") or 0.0)
            m_ok = int(mat_s.get("metricas_ok") or 0)
            pior = mat_s.get("pior_dimensao") or {}
            _add_m(
                "semideus_maturidade",
                "⚔️ Semideuses",
                snome,
                "🏆",
                f"{app} · Maturidade (100 métricas)",
                f"Nível {nv_i}/5 ({nota_m}%)",
                ">= Nível 4 (75%)",
                nota_m >= 75.0,
                nv_i <= 2,
                f"{m_ok}/100 OK · Pior dimensão: {pior.get('id', '-')} {pior.get('nome', '')} ({pior.get('nota_pct', 0)}%)",
                "semideuses",
            )

    # Resumo de contagem das métricas
    m_ok = sum(1 for m in metricas if m["status"] == "ok")
    m_warn = sum(1 for m in metricas if m["status"] == "warn")
    m_bad = sum(1 for m in metricas if m["status"] == "bad")

    grafico = serie_ao_vivo(
        janela_min=janela_min,
        agora=now,
        mem=mem,
        fila_info=fila_info,
        agentes_agora=agentes_agora,
    )

    return {
        "timestamp": now,
        "pulso": {
            "score_arquitetura_pct": sc_arq,
            "pilares_verdes": arq.get("saudaveis", 0),
            "total_pilares": arq.get("total_pilares", 8),
            "nota_slos_global_pct": slos_glob,
            "delegacoes_pendentes": pend_n2,
            "ram_livre_gb": round(float(mem.get("livre_gb") or 0), 2),
            "ram_total_gb": round(float(mem.get("total_gb") or 16.0), 1),
            "swap_gb": round(float(mem.get("swap_gb") or 0), 2),
            "ram_pressao": mem.get("nome") or "normal",
            "ssd_livre_gb": h_saude.get("ssd_livre_gb"),
            "ssd_uso_pct": h_saude.get("ssd_uso_pct"),
            "modelos_volume": vol_mod,
            "fila": fila_info,
            "metricas_resumo": {"total": len(metricas), "ok": m_ok, "warn": m_warn, "bad": m_bad},
        },
        "grafico_ao_vivo": grafico,
        "agentes_agora": agentes_agora,
        "metricas": metricas,
        "timeline": _timeline_ao_vivo(limit=limit_timeline),
    }
