# Proposta: ficha técnica dos modelos no Gateway, Copa no Falador

Status: **fase 1 implementada** (2026-11-25): `gateway/model_cards.py`, tabela `model_cards`, `/v1/ai/fichas`, aba Modelos.

## Problema

A Copa do Falador (`core/copa.py`) faz duas coisas misturadas:

1. **Prova de cargo** (juiz, júri, roteirista): saber se o modelo faz bem o trabalho do Falador.
2. **Triagem técnica**: saber se o modelo cabe no Mac, qual a família, quanto ocupa no SSD, se responde JSON.

A parte 2 não tem nada a ver com vídeo. Qualquer app que use IA pela fila precisa dela, e hoje ela está
espalhada e duplicada no Falador:

| O quê | Onde está hoje (Falador) |
|---|---|
| Tamanho pelo manifesto do registro Ollama | `core/jury_roster.py:manifest_size_mb`, `core/judge_tournament.py:get_registry_manifest_size_mb` (duas versões) |
| Tamanho instalado (`/api/tags`) | `core/jury_roster.py:installed_size_mb` |
| Estimativa por "7b", "13b", lista de pesados | `core/judge_tournament.py:_estimate_model_size_mb`, `core/model_lifecycle.py:DISALLOWED_HEAVY_MODELS` |
| Família do modelo | `core/jury_roster.py:_family` (usada também por `single_judge.py`) |
| "É modelo de texto?" (não é embedding/visão) | `core/jury_roster.py:_is_text_model` |
| Abrir espaço no SSD acima da reserva | `core/writer_residency.py:make_room` |
| Tetos de tamanho por cargo | `MAX_JUDGE_MB` 10 GB, `MAX_JUROR_MB` 3,5 GB, roteirista 9,5 GB, teto geral 12 GB |

O Gateway já faz parte disso: `installed_models`, `loaded_models`, `model_context_max`, `is_heavy`,
`delete_model`, `pull` e `metrics()` por modelo (n, ok, falhas, duração média, tokens).

## Proposta

### No Gateway: ficha técnica (vale para todas as apps)

Uma ficha por modelo, gerada pelo Gateway, com **só fatos medidos**, sem opinião sobre cargo:

| Campo | Como mede |
|---|---|
| `size_mb_manifest`, `size_mb_installed` | registro Ollama / `/api/tags` |
| `ram_gb_loaded` | `/api/ps` depois do aquecimento |
| `cabe_no_mac` | `ram_gb_loaded` ≤ teto da fila (12 GB) |
| `family`, `params_b`, `quant` | `/api/show` (`details.family`, `parameter_size`, `quantization_level`), com o `_family` do Falador como reserva |
| `tipo` | `texto`, `embedding`, `visao`, `codigo` (de `/api/show` e capacidades) |
| `context_max` | `model_context_max` (já existe) |
| `suporta_think` | aceita `think`; latência com e sem |
| `json_ok_rate` | % de respostas válidas com `format` = JSON schema, temperatura 0 |
| `determinismo` | mesma entrada 3×, mesma saída? |
| `latency_p50_s`, `latency_p95_s`, `tokens_por_s` | bateria fixa curta + histórico real de `ai_tasks` |
| `aptidao` | `liberado` / `barrado` + motivo (não cabe, JSON quebrado, lento demais) |
| `medido_em`, `versao_bateria` | para refazer quando a bateria mudar |

**Bateria de aptidão.** É curta e igual para todos. A nota é objetiva, sem LLM corrigindo LLM:
- 10 pedidos com JSON schema e enum (ex.: `{"acao": "pular|abaixar|nada"}`), que medem `json_ok_rate`;
- 3 repetições do mesmo pedido, que medem o `determinismo`;
- latência e tokens/s saem desses mesmos pedidos;
- opcional: o **Dino Bench** (`~/Falador/dino-bench.md`) no modo turno, com 1 seed, como prova de raciocínio numérico.
  Ele entra como campo `dino_score_mediana`, só informativo, e não barra ninguém.

**Quando roda.** Na fase 1, só quando alguém pede (botão "Medir pendentes" na aba Modelos ou o `POST`). Pendente é o modelo sem ficha, com bateria antiga ou com outro digest. Rodar sozinho depois de um `pull` fica para depois da virada, quando o Gateway for o único dono do Ollama. Roda pela própria
fila, na categoria `ficha_tecnica` com a ação `fazer_prova`, em prioridade baixa e nunca no meio de uma tarefa de outra app.

**Onde fica.** Uma tabela nova `model_cards` no `data/gateway.db`:
```sql
CREATE TABLE IF NOT EXISTS model_cards (
  model TEXT PRIMARY KEY, card TEXT NOT NULL,      -- JSON com os campos acima
  aptidao TEXT NOT NULL, motivo TEXT, versao_bateria INTEGER NOT NULL, digest TEXT, medido_em REAL NOT NULL
);
```

**API.**
(`/v1/ai/models` já existia, com instalados e carregados; as fichas ficaram em `/v1/ai/fichas`.)
- `GET /v1/ai/fichas`: lista as fichas, os pendentes e o que está sendo medido (filtros `?aptidao=liberado&tipo=texto&max_ram_gb=3.5&family_not=qwen2`)
- `GET /v1/ai/fichas/{model}`: uma ficha
- `POST /v1/ai/fichas/medir` `{"model": "x"}` ou `{"pendentes": true}`: mede em segundo plano (admin)
- `POST /v1/ai/room` `{need_mb, keep[]}`: abre espaço no SSD acima da reserva. É o `make_room` do Falador
  que vem para o Gateway, porque o SSD é compartilhado e os pins de todas as apps precisam ser respeitados.
- No painel: uma aba **Modelos** com a ficha de cada um (liberado/barrado, RAM, JSON, latência).

### No Falador: prova de cargo (fica onde está)

Fica no Falador: `core/copa.py`, `single_judge.py`, `jury_roster.py`, `writer_residency.py`, os vídeos de
qualidade conhecida, os documentos reais, o validador do roteiro, a checagem do parecer, a janela entre
vídeos e os tetos **por cargo** (juiz ≤ 10 GB, jurado ≤ 3,5 GB, no máximo 2 da mesma família no júri, família do juiz
diferente da do roteirista).

Os candidatos de cada cargo deixam de ser calculados à mão e passam a vir da ficha:
```python
candidatos = gateway.models(aptidao="liberado", tipo="texto", max_ram_gb=3.5)   # júri
```

Os pins do júri residente e do juiz continuam como estão (`POST /v1/ai/pins`).

### O que não vai para o Gateway

- Nenhum critério de "bom juiz" ou "bom roteirista". Isso é domínio do Falador.
- A Copa dos Juízes antiga (`judge_tournament.py`) não entra: é só histórico, a prova era viciada.
- O `dino-bench` como projeto completo (leaderboard e replay para o LinkedIn) continua sendo um projeto à parte.
  O Gateway só usa o motor dele como uma prova da bateria.

## Fluxo

```
ollama pull X  ──►  Gateway mede a ficha (fila, prioridade baixa)
                     ├─ barrado (não cabe / JSON quebrado / lento) ──► nenhuma app perde tempo com X
                     └─ liberado ──► Falador: Copa aplica a prova de cargo na janela entre vídeos
                                      └─ aprovado ──► pin no Gateway (residente)
```

## Migração (sem quebrar nada, igual às outras viradas)

1. **Gateway:** tabela `model_cards`, bateria v1, endpoints, aba no painel. Testes. Nada no Falador muda.
2. **Gateway:** `POST /v1/ai/room` com a mesma regra do `make_room` (reserva do SSD + pins).
3. **Falador**, atrás de `FALADOR_MODEL_CARDS=1`: `candidates()` do júri, `JUDGE_CANDIDATES` e os candidatos do
   roteirista passam a filtrar pela ficha. Sem a variável, o comportamento é o de hoje.
4. **Falador:** `manifest_size_mb`, `installed_size_mb`, `_family`, `_is_text_model` e `make_room` viram chamadas ao
   Gateway; `_estimate_model_size_mb` e `get_registry_manifest_size_mb` de `judge_tournament.py` saem.
5. **Opcional:** o Dino Bench entra na bateria como `dino_score_mediana`.

## Perguntas em aberto

- Quais são os limites da aptidão? Sugestão: `json_ok_rate` ≥ 90%, `latency_p95` ≤ 20 s na bateria curta, cabe em 12 GB.
- A ficha expira? Sugestão: não; refaz quando mudar a `versao_bateria` ou o digest do modelo.
- Um modelo barrado é apagado do SSD? Sugestão: não automaticamente, só aparece no painel.
