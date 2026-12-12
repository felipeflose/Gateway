---
name: projeto-novo
description: Use ao começar QUALQUER projeto ou aplicação nova no Mac do Felipe (ou ao trazer um projeto existente para o padrão). Descobre sozinha qual é o projeto (pasta, specs, dependências, código), cria o épico dele no Jira e registra tudo lá, e faz o projeto nascer ligado ao Gateway (~/Gateway) — IA só pela fila, grupo do WhatsApp, catálogo (OpenMetadata), dados no PostgreSQL do Mac (banco próprio `<app>_db`), botão de desligar no painel de Apps, presença na auditoria, e sem travar o Mac nem encher o SSD (reserva de memória, mídia pesada no Google Drive). Gatilhos: "projeto novo", "criar um app", "novo serviço", "começar um projeto", "/projeto-novo".
---

# Projeto novo — nasce certo, no padrão do Gateway

O Gateway (`~/Gateway`, núcleo e painel em http://127.0.0.1:3050) é o coração dos projetos do Mac. Um projeto só está
**pronto** quando os oito itens abaixo estão de pé — e quem prova isso é o `~/Gateway/scripts/gw check <app>`, não a
sua leitura do código.

| # | O projeto precisa | Como se prova |
|---|---|---|
| 1 | usar IA **só pela fila** | `gw check`: "IA usada pela fila" com eventos |
| 2 | falar pelo **grupo do WhatsApp** dele | `gw check`: grupo + "WhatsApp usado" |
| 3 | ter um **épico no Jira** com o registro técnico de tudo | `jira_epic` no manifesto + itens filhos no Jira |
| 4 | estar no **catálogo** | `gw check`: catálogo `gw_<app>` + pipelines |
| 5 | aparecer em **Apps** com o botão **Desligar** | `gw check`: processo no launchd |
| 6 | aparecer na **auditoria** | `gw check`: eventos na auditoria |
| 7 | **não travar o Mac nem encher o SSD** | reserva de memória em volta do trabalho pesado + mídia pesada no Drive (passo 3, "Recursos do Mac") |
| 8 | guardar os dados no **PostgreSQL** do Mac, no banco dele (`<app>_db`) | `gw check`: "dados no PostgreSQL" com tabelas (passo 2.5) |

Se algum item não fizer sentido para o projeto (ex.: não usa IA), pergunte ao Felipe antes de pular — nunca pule em
silêncio. A skill `gateway-app` tem os detalhes de API; esta aqui é o roteiro completo do nascimento.

## 0. Antes de tudo

1. Gateway no ar: `curl -s http://127.0.0.1:3050/health`. Se não responder, pare e avise (o launchd
   `com.flose.gateway` deveria mantê-lo de pé).
2. **Entenda qual é o projeto novo — sozinho, antes de perguntar.** O projeto é a pasta em que você está trabalhando
   (ou a que o Felipe citou). Leia, nesta ordem, o que existir:
   - specs e notas na raiz (`*.md`: README, SPEC, PLANO, LEITOR_*, etc.) — costumam dizer o objetivo, as fases e se
     há WhatsApp, grupo (link `chat.whatsapp.com/...`) e IA;
   - dependências (`package.json`, `pyproject.toml`, `requirements*.txt`) — revelam IA (ollama, langchain,
     google-genai, anthropic, openai), banco, servidor web e porta;
   - código existente (`grep` por `11434`, `ollama`, `gemini`, `whatsapp`, `baileys`, `webhook`, porta de servidor);
   - um `gateway.app.json` já existente e `~/Gateway/scripts/gw apps` (o projeto pode já estar registrado).

   Monte a **ficha do projeto**: nome (`a-z0-9-`, a partir da pasta), objetivo em 2–4 frases, o que entra e o que
   sai, provedores/modelos de IA, se envia e/ou recebe pelo WhatsApp e qual grupo, banco/tabelas, processo e porta,
   etapas (viram os pipelines do catálogo). Marque o que foi **deduzido** e de onde.

   Pergunte ao Felipe **só o que não deu para descobrir** (normalmente o link do grupo), numa mensagem curta, e
   mostre a ficha para ele corrigir. Não invente: o que não está nos arquivos e ele não respondeu fica como
   pendência no épico.

## 1. Épico do projeto no Jira (primeiro, para registrar tudo desde o começo)

Use o conector **Atlassian** (ferramentas `searchJiraIssuesUsingJql`, `createJiraIssue`, `transitionJiraIssue`).
Se não estiver conectado, mostre o conector para o Felipe conectar e espere.

- Site `feelipflose.atlassian.net`, projeto **KAN**. Tipos: `Epic`, `Tarefa`, `Bug`.
- Status por transição (use o id): **21** = Em andamento, **41** = Concluído, **11** = Tarefas pendentes.
- **Não duplique**: procure antes um épico do projeto — `project = KAN AND issuetype = Epic AND (labels = "<nome>"
  OR summary ~ "<Nome>")` — e confira `jira_epic` no `gateway.app.json`. Se existir, use esse.
- Se não existir, **crie o épico do projeto** a partir da ficha: título `"<Nome> — <o que faz em poucas palavras>"`,
  label `<nome>`, descrição no modelo abaixo (objetivo real do projeto, não genérico; o que foi deduzido e de onde;
  perguntas em aberto como pendências) e mova para **Em andamento**. Guarde a chave (ex.: `KAN-30`): ela vai no
  manifesto como `jira_epic`.
- Logo em seguida crie os itens filhos do plano, todos em **Tarefas pendentes**: registro no Gateway, IA pela fila,
  WhatsApp, processo no launchd, verificação (`gw check`) — mais as fases que a spec do projeto já define. Cada um é
  movido para Concluído (41) com o registro técnico quando terminar.

Modelo da descrição do épico:

```markdown
## Objetivo
<o que o projeto faz e para quem, 2–4 frases>

## Como se liga ao Gateway
- IA: <provedores e modelos> pela fila do Gateway (prioridade P<n>)
- WhatsApp: grupo `<jid>` — <envia / recebe por webhook>
- Catálogo: PipelineService `gw_<nome>` — pipelines: <lista>
- Processo: launchd `com.flose.<nome>` (porta <p>) — liga/desliga pelo painel do Gateway
- Repositório: `~/<Pasta>`

## Estado
<atualize a cada marco>
```

**Registro técnico contínuo**: cada etapa concluída vira um item filho (`parent` = épico, label `<nome>`) com:
o que foi feito, onde no código (arquivos), como foi verificado (comando e resultado), commit. Problema encontrado
no caminho vira **Bug** (o que aconteceu, causa, correção, teste). Pendência fica em Tarefas pendentes. Ao terminar
um item, transição **41**. Nada de "registro depois": registre ao concluir cada etapa.

## 2. Manifesto e registro (catálogo + token)

1. Copie `~/.claude/skills/gateway-app/templates/gateway.app.json` para a raiz do projeto e preencha:
   - `name`, `description` (vira a descrição no catálogo), `owner`, `repo_path`, **`jira_epic`** (chave do passo 1);
   - `processes`: `[{"label": "com.flose.<nome>", "port": <porta>}]` — é isso que faz a app aparecer em **Apps** com
     **Desligar / Ligar / Reiniciar** e ser vigiada ("caiu sozinha" no grupo admin);
   - `ai`: só o que usa de verdade (`providers`, `models`, `priority` 4 para começar, `max_calls_per_min`);
   - `whatsapp`: `group` (JID — descubra com `~/Gateway/scripts/gw invite-info <link>`), `webhook` se recebe
     (`http://127.0.0.1:<porta>/webhook/gateway`), `file_roots` só com as pastas de onde envia arquivos;
   - `database`: `{"name": "<nome>_db"}` (passo 2.5) — ou `false` só se o projeto não guarda dado nenhum
     (combine com o Felipe e registre no épico);
   - `catalog.pipelines`: o que o projeto faz, em etapas (`tasks` com `downstream`); `catalog.tables` com as tabelas do banco.
2. Registre: `~/Gateway/scripts/gw register <projeto>/gateway.app.json`.
   O token aparece **uma vez**: grave em `<projeto>/.env` como `GATEWAY_TOKEN=…` e `GATEWAY_URL=http://127.0.0.1:3050`.
   `.env` no `.gitignore`. Nunca coloque o token em código, README, Jira ou mensagem.
3. O registro já cria no OpenMetadata o serviço `gw_<nome>` com os pipelines e o link do épico. Tabelas próprias:
   `gw.register_table(...)`; linhagem: `gw.add_lineage(...)`.

## 2.5 Banco no PostgreSQL (todo dado do projeto mora lá)

Regra do Felipe (29/11/2026): **tudo que o projeto guarda vai para o PostgreSQL do Mac**. Nada de SQLite, arquivo
JSON de estado, Chroma ou planilha como banco principal. Arquivo pesado (vídeo, áudio) não é banco: vai para o Drive
(passo 3, "Recursos do Mac"), e o banco guarda só o caminho e os metadados.

**Onde está**
- PostgreSQL 16 do Homebrew, serviço `postgresql@16` (`brew services list`), sobe sozinho com o Mac.
- `localhost:5432`, usuário `felipeflose`, sem senha: só aceita conexão deste Mac. Não abra para a rede.
- Um banco por projeto: `<nome>_db` (hífen vira `_`). Hoje existem `falador_db`, `gateway_db`, `investigador_db`,
  `openmetadata_db` (do catálogo; não mexa) e `gateway_test` (testes do Gateway).
- Ver tudo: `psql -d postgres -c '\l'`. Entrar no banco: `psql -d <nome>_db`; lá dentro, `\dt` lista as tabelas.

**Como criar**
1. `~/Gateway/scripts/gw db-create <nome>` — cria `<nome>_db` (ou o nome do `database.name` do manifesto) se não
   existir e mostra a linha para o `.env`. Repetir não quebra nada.
2. No `<projeto>/.env`: `DATABASE_URL=postgresql://felipeflose@localhost:5432/<nome>_db` (o `.env` não vai para o git).
3. No código, uma camada só de banco (ex.: `<projeto>/db.py` ou `core/store.py`, como no Falador) que lê
   `DATABASE_URL`. Python: `psycopg2-binary` (instale com `uv pip install --python .venv/bin/python psycopg2-binary`
   e ponha no `requirements.txt`). As tabelas nascem com `CREATE TABLE IF NOT EXISTS` no início da app.
4. **Conexões contadas**: o PostgreSQL aceita **100 conexões no total, para todas as apps** (o OpenMetadata sozinho usa
   ~34). Use **pool com teto baixo** (`psycopg2.pool.ThreadedConnectionPool(2, 5, ...)`), devolva a conexão depois de
   cada uso e feche de verdade (`conn.close()`: `with psycopg2.connect(...)` **não** fecha a conexão). Nunca uma
   conexão por thread sem fechar. Em 29/11/2026 isso esgotou as 100 conexões e derrubou o Falador.
5. Testes não usam o banco de produção: SQLite temporário, ou um banco `<nome>_test` zerado a cada teste.
6. Cataloge as tabelas: `catalog.tables` no manifesto e `gw.register_table(...)` (aparece no OpenMetadata).

**Jeito do Gateway (exemplo pronto)**: `~/Gateway/gateway/db.py` — pool de no máximo 5, reconecta sozinho se o
PostgreSQL reiniciar, e `scripts/migrar_para_postgres.py` mostra como migrar um SQLite antigo com conferência de
contagem por tabela (o Gateway migrou assim em 29/11/2026, fora do ar 6 s).

## 3. Código do projeto

Copie `~/Gateway/clients/python/gateway_client.py` para o projeto (só depende de `requests`).

### IA — sempre pela fila
```python
from gateway_client import Gateway
gw = Gateway()
texto = gw.generate("qwen2.5:7b", prompt, category="<nome>",
                    title="Resumo do relatório de vendas", acao="resumir")   # aparece na animação da fila
vetores = gw.embed("nomic-embed-text", ["trecho 1", "trecho 2"])
with gw.external("gemini", "gemini-2.5-flash", reason="por que") as uso:   # provedor externo
    resp = chamar_gemini(...)
    uso.report(input_tokens=..., output_tokens=..., cost_usd=...)
```
**Modelos.** Nunca `ollama pull` por conta própria. Descreva a necessidade (cargo, tipo, RAM, JSON), escolha entre as
fichas **liberadas** do Gateway (`GET /v1/ai/fichas`), faça a prova de cargo da app (Copa, com gabarito) e só então
declare em `ai.models`, rode `gw register` e dê pin no vencedor. Modelo sem ficha: o Gateway mede primeiro.

Sempre passe `title` (o que é a chamada, curto) e `acao` (o que a LLM vai fazer: `julgar`, `escrever`, `resumir`,
`traduzir`, `classificar`, `analisar`, `diagnosticar`, `narrar`, `dirigir`, `conversar`, `fazer_prova`, `jogar`,
`vetorizar`, `pensar`). É o que o Agente da Fila anuncia e anima no painel ("app pediu ao modelo para julgar: …").
Sem `acao`, o Gateway deduz pelo título/categoria; para fixar por categoria, use `ai.acoes` no manifesto.
Proibido no código do projeto: `localhost:11434`, `ollama.Client`, `ChatOllama`/`OllamaLLM`/`OllamaEmbeddings`
direto. Para LangChain/Chroma, escreva um adaptador fino que chama `gw.embed`/`gw.generate`.

- **Áudio → texto**: `gw.transcribe(caminho, "whisper-large-v3-turbo", language="pt")` — Whisper local pela fila
  (o arquivo precisa estar em `whatsapp.file_roots`; declare `"whisper"` em `ai.providers` e o modelo em
  `ai.models`). Não rode Whisper dentro do processo da app.
- **Imagens (visão)**: `gw.generate("qwen2.5vl:7b", prompt, images=[b64, ...])`. O Gateway ajusta o `num_ctx` só
  pelo texto — com imagens, peça `options={"num_ctx": 8192}` (4 imagens de 512 px passam de 4096 tokens).
- **Modelo de reserva**: o Mac pode estar sem RAM para o modelo grande (o Gateway responde "memória do Mac
  insuficiente"). Tenha uma lista do maior para o menor (ex.: `qwen2.5vl:7b → qwen2.5vl:3b`, `phi4:14b → gemma2:9b →
  qwen2.5:3b`), declare todos em `ai.models` e tente o próximo em vez de travar o job.

### Jira — cards criados pela app (em tempo de execução)
A app **não** guarda credencial do Jira nem chama o Claude: declara `"jira": {"project": "KAN", "parents":
["KAN-<épico>"], "create_epics": true}` no manifesto e chama `gw.jira_create(cards, client_ref=...)`. O Gateway cria
(Claude Code + conector Atlassian da assinatura, `GATEWAY_JIRA_VIA`), audita (aba **Jira** do painel) e devolve as
chaves. Card: `{"ref": "E1"|None, "tipo": "Epic"|"Tarefa"|"Bug", "summary", "description", "parent", "labels"}` —
`"{E1}"` em parent/description vira a chave do card E1 criado antes no mesmo pedido. 503 = Jira desligado: guarde o
pedido e reenvie quando o serviço subir de novo. (O conector Atlassian do passo 1 é do Claude, para registrar o
trabalho — não é acesso da app.)

### WhatsApp — pelo grupo do projeto
```python
gw.send_text("✅ relatório pronto")                     # vai para o grupo do manifesto
gw.send_document("/caminho/relatorio.pdf", caption="Relatório")
gw.send_text("resposta", quoted_id=msg_id)              # citando a mensagem recebida
gw.admin_notice("falhou X 3 vezes; precisa de ação")     # só problema que pede ação humana
```
Use `client_ref` (id estável seu) em envios que não podem duplicar. Recebe mensagens? Parta de
`~/.claude/skills/gateway-app/templates/webhook_fastapi.py` (valida `X-Gateway-Signature`, deduplica por
`X-Gateway-Event-Id`, responde 2xx rápido). Mídia recebida: `gw.download_media(message_id)`.

### Recursos do Mac — não pode travar, não pode encher o SSD

O Mac tem **16 GB de RAM** e SSD pequeno, dividido com o Ollama, o OpenMetadata e as outras apps. Em 26/11/2026 ele
travou (reset forçado): o Falador rodava lip-sync em torch/MPS (11 GB) **fora da fila** enquanto a fila carregava o
phi4 (9 GB) para outra app. A fila só protege o que passa por ela — o resto o projeto tem que avisar.

**Memória.** Na ficha do projeto, liste tudo que é pesado e roda **fora da fila**: torch/MPS/CUDA, lip-sync,
difusão, Whisper local, render (Remotion, Chrome headless, ffmpeg grande), modelos carregados no próprio processo.
Cada um roda dentro de uma reserva:
```python
with gw.reserva_memoria(12, "<nome>: render do vídeo"):   # GB que o trabalho usa no pico, com folga
    renderizar()
```
A fila termina a tarefa atual (pode levar alguns minutos), tira os modelos da RAM e só carrega modelo que cabe de
verdade até o bloco acabar. A reserva expira sozinha (`ttl_s`, padrão 40 min — aumente para trabalho mais longo).
Se o Gateway não responder, o cliente segue sem reserva: o processo não para. Não carregue modelo de IA dentro do
processo da app para fugir da fila.

**Disco.** Antes de baixar ou gravar muito: `gw.garantir_disco(gb, "motivo")` — o faxineiro do Gateway abre espaço
(caches, arquivo no Drive, modelos do Ollama parados há 14 dias) em vez de a app falhar por falta de SSD.

**Mídia pesada no Google Drive.** O que é pesado, não vai para o git e é consumido depois (vídeos, áudios, backups,
saídas de avaliação) mora em `Meu Drive/<Nome>-dados/<pasta>` (Drive para desktop em modo streaming: o arquivo sai do
SSD depois que sobe e baixa sozinho quando alguém abre). Padrão — o mesmo do Falador (`~/Falador/core/drive_storage.py`):
- a pasta da app (`data/videos`, por exemplo) vira **link** para a pasta do Drive; o código não muda;
- a app confere a cada 10 min: Drive fora do ar → a pasta volta a ser local e o trabalho segue no SSD; Drive voltou →
  o que ficou local sobe e o link volta;
- arquivo mexido há menos de 10 min não é movido (pode estar sendo gravado);
- **nunca** no Drive: bancos (SQLite, Postgres, Chroma) — sincronizar banco aberto corrompe —, pesos de modelo
  lidos a cada execução e arquivos temporários de trabalho;
- servidor web servindo mídia pelo link: `StaticFiles(..., follow_symlink=True)` só com lista de extensões permitidas.
Arquivos pesados soltos que a app não consegue pôr numa pasta própria vão por regra no manifesto, e o faxineiro leva
para o Drive quando o SSD aperta:
```json
"disk": {"archive": [{"path": "data", "glob": "temp_*.mp4", "older_than_days": 1, "keep_newest": 0,
                      "dest": "<Nome>-dados/temp"}]}
```
**Nunca** ponha em `disk.archive` uma pasta que já é link para o Drive.

**Antes de apagar qualquer coisa** (lição de 26/11/2026, quando ~290 vídeos foram para a lixeira): compare o caminho
real (`realpath`) da origem e do destino, não só o tamanho; quem copia e apaga precisa saber que os dois podem ser o
mesmo arquivo por causa de um link.

## 4. Processo no launchd (aparece em Apps, com Desligar)

**Porta**: antes de escolher, confira se está livre (`lsof -nP -iTCP:<porta> -sTCP:LISTEN`) — a 8000, por exemplo,
já foi de outro serviço. E escute **só em `127.0.0.1`** (`--host 127.0.0.1`), nunca em `0.0.0.0`/`''`: aberto na
rede, qualquer aparelho do Wi-Fi alcança a app. `gw register` precisa do caminho **absoluto** do manifesto.

Crie `~/Library/LaunchAgents/com.flose.<nome>.plist` a partir de
`~/.claude/skills/gateway-app/templates/launchd.plist` (mesmo label do manifesto) e ligue:
`launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.flose.<nome>.plist`.
Depois disso, ligar/desligar é pelo painel do Gateway (aba **Apps** ou **Visão geral**). Não crie supervisores que
matam ou religam processos de outros projetos.

## 5. Prova (o projeto só está pronto aqui)

1. Faça uma chamada real de IA pelo código do projeto e mande uma mensagem real no grupo do projeto.
2. Rode `~/Gateway/scripts/gw check <nome>` — **todos ✅**. Item ❌ é trabalho a fazer (ou exceção combinada com o
   Felipe, registrada no épico).
3. Recursos do Mac: rode o trabalho pesado uma vez e confira em `GET /v1/ai/status` (`reservas_memoria`) e na
   **Auditoria** (`mem_lease` / `mem_lease_end`) que a reserva abriu e fechou. Com mídia no Drive, confira que a pasta
   é link (`ls -la data`), que o arquivo novo aparece em `Meu Drive/<Nome>-dados` e que o log não diz "Drive
   indisponível".
4. Banco: `psql -d <nome>_db -c '\dt'` lista as tabelas do projeto, com os dados da chamada real do passo 1, e
   `psql -d postgres -c "select count(*) from pg_stat_activity where datname='<nome>_db'"` dá no máximo o teto
   do pool (5). Nada de arquivo `.db`/`.sqlite`/JSON de estado sendo escrito na pasta do projeto.
5. Confira no painel http://127.0.0.1:3050: a app em **Apps** com **Desligar**, as chamadas em **Fila de IA** e os
   eventos em **Auditoria** (filtro pelo nome).
6. No Jira: um item filho por etapa (épico, manifesto/registro, banco, IA, WhatsApp, recursos do Mac, processo, verificação) em Concluído, com
   a saída do `gw check` no último. Atualize o "Estado" do épico.

## Código nasce na esteira SDLC (Felipe, 10/12/2026: "manda todo mundo usar a esteira")

Em qualquer projeto ligado ao Gateway (Gateway, Falador, Investigador, obsidian-graph e os que nascerem), o Claude não
escreve código de produção. Código novo nasce dos modelos locais, pela esteira:

1. O Claude escreve a spec e os testes com a skill `spec-sdlc` (molde único do card). O que dá para testar do
   NÃO FAÇA vai no Aceite: o teste é o portão, o tech lead (modelo) não pega tudo.
2. Card no Jira, filho do épico da app, com as labels `sdlc`, `<app>` e `pronto-para-ia`. O worker do Gateway pega,
   os modelos locais escrevem pela fila, rodam os testes, o tech lead revisa e o Felipe aplica na aba Esteira SDLC.
3. Falhou: o defeito é da spec. Conserte a spec ou o teste e mande de novo; não escreva o código à mão.
4. A app precisa do campo `sdlc` no manifesto (`"sdlc": {"pasta": "~/App", "testes": "<comando da suíte>"}`).

## Regras que valem para sempre

- Mudou o que o projeto usa (modelo, grupo, processo, pipeline)? Atualize o `gateway.app.json`, rode
  `gw register` de novo (o token continua) e registre no épico.
- Mudou proteção de dados ou de memória (guardião, faxineiro, links)? Reinicie o serviço na hora — quando ele estiver
  ocioso — e confira que o código novo está rodando. Proteção escrita e não reiniciada não protege nada.
- Mexeu em dados do Felipe (moveu, arquivou, apagou)? Confira o resultado logo depois, sem esperar ele perguntar.
- 403 "app bloqueada" do Gateway: o Felipe bloqueou pelo painel — pare de tentar e registre no log.
- Nada de conteúdo sensível em log; a auditoria do Gateway já guarda só metadados.
- Estado novo do projeto (tabela, fila, histórico, configuração que muda) vai para o banco `<nome>_db` no PostgreSQL,
  nunca para arquivo. Tabela nova: registre no catálogo (`catalog.tables`) e no épico.
- Projeto antigo com SQLite ou JSON de estado: migre para o PostgreSQL (copiar, conferir a contagem de cada tabela,
  virar, manter o arquivo antigo como cópia) e registre no épico. **Ordem da virada**: pare a app **e quem a religa
  sozinho** (ex.: `auto_heal_sentinel` do Falador religa o obsidian-flask); só então troque o código, copie e confira;
  por último ligue. Trocar o código com a app ligada fez um script dela gravar um backlog do zero no banco (29/11/2026).
  Exemplo de JSON → PostgreSQL sem reescrever a app: `~/obsidian_graph_app/pgjson.py` (só troca `open`/`exists`).
