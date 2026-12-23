# Olimpo Vivo · Fase 0: inventário (22/12/2026)

Branch `design/olimpo-vivo`, criada da `main` em `605405a`. Só front-end. Nesta fase nada mudou na tela.

## Onde fica o painel
`gateway/panel.html` (HTML, CSS e JS puros, sem framework), servido em `/` na porta 3050. As abas maiores moram em
`gateway/static/*_painel.js` e expõem `window.VIEW_*`. O palco animado do topo é `gateway/static/mito_anim.js` (React e
Remotion, fonte em `painel-anim/src/mito`). O repo `sdlc` só tem a biblioteca da esteira, sem tela.

## Telas
36 abas numa barra única (`TABS`), sem submenu. As do projeto: `omega`, `tartaro`, `olimpo`, `panteao`, `semideuses`,
`iris`. Não existe aba "Conversar". Os testes travam trechos literais de `TABS`, `GUARD_TABS`, `start()` e do
`#mito-anim`: os submenus têm de ser montados na hora de desenhar, sem mexer nessas constantes.

## Endpoints de leitura
| Uso | Rota | Observação |
|---|---|---|
| Ligações entre agentes | `/v1/omega/grafo` | nós e arestas; as ligações são de arquitetura, não tráfego |
| Guardiões | `/v1/admin/panteao` | pesado: 5 a 60 s no Mac, segundo `tests/test_mito_anim.py`; não serve para polling curto |
| Um guardião | `/v1/admin/panteao/{id}` | estado, passos, ações |
| Semideuses | `/v1/admin/semideuses` | saúde, SLOs, milagres |
| Fila agora | `/v1/ai/status` | tarefa ativa e fila |
| Olimpo | `/v1/admin/olimpo` | resumo e histórico da conversa |
| Íris | `/v1/admin/iris` | estado, cards, SLOs |
| Tártaro, resumo | `/v1/tartaro` | totais, abertos, por categoria e severidade |
| Tártaro, erros | `/v1/tartaro/erros?limit=500` | no máximo 500, do mais novo para o mais velho |
| Um erro | `/v1/tartaro/erros/{erro_id}` | mensagem, motivo, contexto |
| Taxa de 24 h e meta | `/v1/tartaro/metricas` | métrica `tar_d01_vol_24h`, meta `<= 50`; pode ter até 1 h de atraso |
| Delegações | `/v1/admin/atlas/delegacoes` | delegação real para o N2 |

Não há SSE nem WebSocket: tudo é polling.

## Roster (nomes do sistema)
- **13 guardiões** (`gateway/panteao.py`): Cérbero `#f97316`, Odisseu `#38bdf8`, Atlas `#34d399`, Héstia `#f59e0b`,
  Égide `#a855f7`, Hermes `#06b6d4`, Prometeu `#ef4444`, Argos `#10b981`, Mnemosine `#8b5cf6`, Nêmesis `#ec4899`,
  Arquimedes `#0ea5e9`, Deméter `#16a34a`, Sócrates `#f43f5e`.
- **6 semideuses** (`gateway/semideuses.py`): Orfeu, Perseu, Pégaso, Dédalo, Quíron, Talos.
- **Outros nós do Ômega**: Olimpo, Zeus, Íris, Hércules, Iolau, Asclépio, Tártaro, Conselho N2, Oráculo N3.
- **15 vilões** (`painel-anim/src/mito/tartaro/dados.ts`), um por categoria de erro:
  `ssd_disco` Cronos, `ram_oom` Tifão, `timeout` Sísifo, `loop_repeticao` Íxion, `download_modelo` Tântalo,
  `modelo_incompativel_400` Pirítoo, `auth_permissao` Campe, `escalonamento_bloqueado` Alóadas,
  `contexto_estouro` Danaides, `json_invalido` Quimera, `git_worktree` Hidra, `codigo_teste` Fúrias,
  `rede_http` Caronte, `gateway_reinicio` Tício, `desconhecido` Nix.
  O elenco do pacote (Sem-Chave, Órfão, Zumbi...) não existe no sistema e não será usado.

## Conversa por agente
Canal existe para o Olimpo (`POST /v1/admin/olimpo/comando`, que também **executa** ordens) e para cada semideus
(`POST /v1/admin/semideuses/{app}/chat`). Os 13 guardiões têm `rodar` e `diagnosticar`, mas não têm conversa: ficam com
estado vazio honesto.

## O que falta ou diverge
1. **Retratos de vilões:** vieram 2 dos 15 (Sísifo e Quimera).
2. **Retratos de agentes:** os 13 guardiões e os 6 semideuses têm imagem. Olimpo, Zeus, Íris, Hércules, Iolau, Asclépio,
   Conselho N2 e Oráculo N3 não têm.
3. **Foto do conselho:** no hero original, quem está diante do Felipe não são os agentes dele. Nas três
   `conselho-agentes`, são. Proposta: usar uma das três como veio, sem recorte nem montagem.
4. **`erro_id` muda a cada hora** para a mesma causa (`gateway/tartaro.py`). O diff da animação agrupa por
   `fingerprint`; senão toda hora pareceria nascer um erro novo.
5. **"Questionando"** só tem estado próprio no Sócrates (`interrogando`, `cobrando_olimpo`). Os demais mostram a etapa real.
6. **DESIGN.md do Stitch** não veio no pacote.
7. **Tema escuro:** o painel segue o do sistema. A regra do mármore claro pede fixar o claro fora do Tártaro.
8. **Vídeos:** 4 MP4 de 8 s em 720p (3,6 a 6,9 MB), com áudio. Tirar o áudio e comprimir antes de publicar.

## Arquivos que serão tocados
| Fase | Arquivos |
|---|---|
| 1 | `gateway/panel.html` (fonte, CSS, menu); novos `gateway/static/olimpo/olimpo_vivo.css`, `olimpo_vivo.js` e imagens |
| 2 | `gateway/static/omega_painel.js` |
| 3 | `gateway/panel.html` (`olimpo`) |
| 4 | novo `gateway/static/olimpo/tartaro_vivo.js`; `gateway/panel.html` (`tartaro`, mantendo filtros e detalhe atuais) |
| 5 | `gateway/panel.html` (`panteao`), `olimpo_vivo.js` (Conversar) |
| 1 a 6 | novo `tests/test_olimpo_vivo.py` |

Canvas e JS puros, no padrão dos `*_painel.js`: sem build e sem somar outro pacote de cerca de 900 KB. Nenhum `.py` de
`gateway/` muda.

## Testes antes de qualquer mudança
718 passam, 8 falham e 8 são pulados neste container Linux. As falhas estão em `test_disco` (1), `test_provas_codigo`
(4), `test_panteao` (1) e `test_semideuses` (2).
