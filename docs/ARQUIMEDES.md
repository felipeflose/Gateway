# 📐 Arquimedes ↔ 🏛️ Euclides — Guardião da Arquitetura Viva & N2 Offline

## Contexto Histórico & Mitológico
- **📐 Arquimedes (N1 — Local 24/7):** Maior matemático e engenheiro da Antiguidade, Arquimedes de Siracusa unia rigor geométrico à validação prática real (*"dai-me um ponto de apoio e moverei o mundo"*). Ao lado da aba **🏛️ Arquitetura** no Gateway, ele desenha toda a arquitetura ao vivo, explica o quê cada peça faz, por quê existe e valida cada um dos **8 pilares com uma nota real em %**.
- **🏛️ Euclides (N2 — Conselho Offline 08:00):** Autor de *Os Elementos*, pai dos axiomas geométricos imutáveis. Quando um pilar cai abaixo de **50%** e não se recupera na autocura N1, Arquimedes delega a **🏛️ Euclides** para reconstruir o axioma estrutural quebrado.
- **Cena para a Grande Animação:** Compasso e planta geométrica azul-celeste ligando os 8 pilares luminosos com porcentagens ao vivo; os pergaminhos axiomáticos de Euclides brilham quando há delegação estrutural.

## Os 8 Pilares Validados em `%` (`gateway/arquimedes.py`)
Cada pilar é avaliado ao vivo por verificações objetivas (`ok_count / total_checks * 100`, sem números inventados):

1. **👑 Camada de Comando (Olimpo & OpenBot):** tabela `olimpo_conversas`, CLI `olimpo_cli.py`, skill `olimpo-master`, titular do Arsenal e docs sincronizadas.
2. **⚔️ Camada Mortal (5 Semideuses nas Apps):** 5 projetos cadastrados, pastas locais acessíveis, épicos Jira mapeados e 0 erros críticos ativos.
3. **🐺 Fila Única de IA, RAM 16 GB & Arsenal:** Cérbero ativo, RAM ≥ 4.5 GB e Swap ≤ 2.0 GB, arma titular sem timeout 24h, ≥ 4/6 SLOs verdes e 0 bloqueadas por RAM.
4. **🏛️ Esteira SDLC & Portão do Jira:** Odisseu ativo, Atlas ativo (P0), metas Odisseu ≥ 75% e metas Esteira/DORA ≥ 60%.
5. **🛡️ Segurança DevSecOps & Auditoria:** 0 portas públicas indevidas, 0 vulnerabilidades/segredos críticos, taxa de erro auditoria ≤ 5% e retenção limpa.
6. **🏺 Fundações de Dados, SSD & Catálogo:** PostgreSQL 16 ativo, 100% FKs válidas, SSD livre ≥ 20 GB e OpenMetadata online/sincronizado.
7. **⚡ Mensageria WhatsApp & Pulso das Apps:** 0 mensagens mortas no outbox, 0 webhooks falhos, apps monitoradas online e 0 bloqueadas.
8. **⚖️ Conselho N2 Autônomo (Launchd 08:00):** `com.flose.panteao-n2.plist` instalado, carregado no macOS `launchd`, `scripts/rodar_n2.sh` executável e CLI `agy` headless disponível.

## Metas (SLOs) do Arquimedes
- **Nota da Arquitetura:** `>= 80%` (crítico `< 55%`)
- **Pilares Críticos (<50%):** `= 0`
- **N2 Offline (Launchd):** `= 100%`
- **Fundações & Contratos:** `>= 80%`

## Runner N2 Offline (funciona mesmo com `agy` fechado)
- **LaunchAgent:** `~/Library/LaunchAgents/com.flose.panteao-n2.plist` (cópia versionada em `scripts/com.flose.panteao-n2.plist`), disparado às **08:00** todos os dias.
- **Script oficial:** `scripts/rodar_n2.sh` — lock atômico `/tmp/com.flose.panteao-n2.lock`, checa delegações pendentes na API do Gateway, invoca `agy --print --print-timeout 25m --dangerously-skip-permissions` com os 5 diretórios do ecossistema, salva resultado em `logs/panteao_n2_estado.json` e log em `logs/panteao_n2.log`.
- **Disparo sob demanda:** botão **⚡ Chamar N2 agora** nas abas `#arquitetura`, `#panteao` e `#olimpo` (`POST /v1/admin/panteao/chamar-n2`).

## Endpoints
- `GET /v1/arquitetura` / `GET /v1/admin/arquitetura` — mapa lógico, conexões e nota `%` dos 8 pilares.
- `GET /v1/panteao/n2-status` — estado real do LaunchAgent `com.flose.panteao-n2`.
- `POST /v1/admin/panteao/chamar-n2` — dispara o Conselho N2 headless em background.
- `GET /v1/panteao/arquimedes` · `POST /v1/admin/panteao/arquimedes/rodar` · `/diagnosticar`.
