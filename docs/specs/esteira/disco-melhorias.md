# Melhorias na aba `#disco` do Gateway (`http://127.0.0.1:3050/#disco`)

Spec para evoluir o gerenciamento de disco do Gateway sem mexer diretamente no arquivo grande `gateway/disco.py` para lógica nova: a lógica nova nasce em `gateway/disco_extra.py` e depois é ligada nas rotas (`gateway/main.py`) e na aba Disco (`gateway/panel.html`).

## Tarefas

### T1 — Ignorar oportunidades, filtrar por tipo e limpar caches seguros
**Arquivos:** gateway/disco_extra.py (novo), tests/test_disco_melhorias.py (novo)
**Aceite:** `.venv/bin/python -m pytest -q tests/test_disco_melhorias.py -k "ignorar or filtrar or caches"`
**Nível:** pleno
**O QUE:** Guardar caminhos ignorados no banco, filtrar oportunidades por ignorados/tipo e apagar em lote itens de cache seguro (`cache` e `cache de ferramenta`).
**ASSINATURA:**
- `ignorar_oportunidade(oid: str) -> dict`
- `filtrar_oportunidades(itens: list[dict], ignorados: list[str], tipo: str | None = None) -> list[dict]`
- `limpar_caches_seguros() -> dict`
**EXEMPLOS:**
- `filtrar_oportunidades([{"id": "1", "caminho": "~/a", "tipo": "cache"}, {"id": "2", "caminho": "~/b", "tipo": "backup"}], ["~/b"])` → `[{"id": "1", "caminho": "~/a", "tipo": "cache"}]`
- `filtrar_oportunidades([{"id": "1", "caminho": "~/a", "tipo": "cache"}, {"id": "2", "caminho": "~/b", "tipo": "backup"}], [], tipo="backup")` → `[{"id": "2", "caminho": "~/b", "tipo": "backup"}]`
- `limpar_caches_seguros()` quando há 1 item `"cache"` que libera `0.5` GB → `{"ok": True, "apagados": 1, "liberado_gb": 0.5}`
**CASOS-LIMITE:**
- `oid` inexistente em `KV_OPORTUNIDADES` → `{"ok": False, "erro": "não está na lista do agente (varra de novo)"}`
- `ignorar_oportunidade` não duplica caminho já presente em `disco_oportunidades_ignoradas`
- `limpar_caches_seguros` nunca apaga itens cujo `tipo` não esteja em `("cache", "cache de ferramenta")`
**PASSOS:**
1. Em `gateway/disco_extra.py`, importe `from . import db, disco`.
2. Implemente `filtrar_oportunidades(itens, ignorados, tipo=None)` usando `set(ignorados)` e filtrando `tipo` quando não for `None` nem `""`.
3. Implemente `ignorar_oportunidade(oid)`: leia `estado = db.kv_get(disco.KV_OPORTUNIDADES, {}) or {}`, procure `it` com `x["id"] == oid`; se não achar, retorne o dict de erro. Adicione `it["caminho"]` em `db.kv_get("disco_oportunidades_ignoradas", [])` sem duplicar e salve com `db.kv_set`. Remova `it` de `estado["itens"]`, salve `disco.KV_OPORTUNIDADES` e retorne `{"ok": True, "caminho": it["caminho"]}`.
4. Implemente `limpar_caches_seguros()`: leia `(db.kv_get(disco.KV_OPORTUNIDADES, {}) or {}).get("itens", [])`, itere com `for` nos itens com `tipo in ("cache", "cache de ferramenta")`, chame `disco.acao_oportunidade(it["id"], "apagar")`, some `liberado_gb` dos que retornarem `ok=True` e retorne `{"ok": True, "apagados": apagados, "liberado_gb": round(total, 2)}`.
5. Em `tests/test_disco_melhorias.py`, escreva testes cobrindo filtro, ignorar (inclusive sem duplicar e `oid` inexistente) e `limpar_caches_seguros` (com mock de `disco.acao_oportunidade`).
**NÃO FAÇA:** não altere `gateway/disco.py` nesta tarefa; não use `while`.

### T2 — Histórico de espaço livre e previsão em dias até a reserva
**Arquivos:** gateway/disco_extra.py, tests/test_disco_melhorias.py
**Aceite:** `.venv/bin/python -m pytest -q tests/test_disco_melhorias.py -k "historico or prever"`
**Nível:** pleno
**O QUE:** Registrar série histórica de `livre_gb` no banco (máximo 168 pontos) e calcular em quantos dias o disco atinge a reserva se estiver enchendo.
**ASSINATURA:**
- `registrar_livre(livre_gb: float, agora: float | None = None) -> list[dict]`
- `prever_dias_para_reserva(serie: list[dict], reserva_gb: float = 20.0) -> float | None`
**EXEMPLOS:**
- `registrar_livre(28.4, agora=1000.0)` → grava `{"ts": 1000.0, "gb": 28.4}` em `disco_livre_historico` e retorna a lista (cortada nos últimos 168 itens)
- `prever_dias_para_reserva([{"ts": 0.0, "gb": 30.0}, {"ts": 86400.0, "gb": 25.0}], reserva_gb=20.0)` → `1.0`
- `prever_dias_para_reserva([{"ts": 0.0, "gb": 25.0}, {"ts": 86400.0, "gb": 28.0}], reserva_gb=20.0)` → `None`
**CASOS-LIMITE:**
- `len(serie) < 2` ou `dt <= 0` → `return None`
- `ultimo["gb"] <= reserva_gb` → `return 0.0`
- Disco estável ou subindo (`taxa_gb_dia >= 0`) → `return None`
**PASSOS:**
1. Em `gateway/disco_extra.py`, implemente `registrar_livre(livre_gb, agora=None)` usando `time.time()` se `agora is None`, gravando em `db.kv_set("disco_livre_historico", serie[-168:])`.
2. Implemente `prever_dias_para_reserva(serie, reserva_gb=20.0)` comparando `primeiro = serie[0]` e `ultimo = serie[-1]`: calcule `dias = (ultimo["ts"] - primeiro["ts"]) / 86400.0`; se `dias <= 0`, retorne `None`; se `ultimo["gb"] <= reserva_gb`, retorne `0.0`; calcule `taxa = (ultimo["gb"] - primeiro["gb"]) / dias`; se `taxa >= 0`, retorne `None`; retorne `round((ultimo["gb"] - reserva_gb) / (-taxa), 1)`.
3. Adicione testes em `tests/test_disco_melhorias.py` para `registrar_livre` (limite de 168) e `prever_dias_para_reserva` (caindo, subindo, já abaixo da reserva, série curta).
**NÃO FAÇA:** não apague as funções de T1 em `gateway/disco_extra.py`.

### T3 — Drill-down seguro de subpastas dentro da HOME
**Arquivos:** gateway/disco_extra.py, tests/test_disco_melhorias.py
**Aceite:** `.venv/bin/python -m pytest -q tests/test_disco_melhorias.py -k "subpastas"`
**Nível:** pleno
**O QUE:** Listar as subpastas que mais ocupam dentro de uma pasta permitida da `HOME`, bloqueando caminhos fora da `HOME` ou em `disco.NAO_ENTRAR`.
**ASSINATURA:**
- `subpastas(caminho: str, limite: int = 12) -> dict`
**EXEMPLOS:**
- `subpastas("~/Falador", limite=5)` → `{"ok": True, "caminho": "~/Falador", "itens": [...]}`
- `subpastas("/etc")` → `{"ok": False, "erro": "caminho fora da pasta do usuário"}`
- `subpastas("~/Library/CloudStorage")` → `{"ok": False, "erro": "pasta protegida (nuvem/sistema)"}`
**CASOS-LIMITE:**
- Pasta inexistente ou arquivo (não diretório) → `{"ok": False, "erro": "pasta não encontrada"}`
- Symlink apontando para fora da `HOME` → `{"ok": False, "erro": "caminho fora da pasta do usuário"}`
**PASSOS:**
1. Em `gateway/disco_extra.py`, implemente `subpastas(caminho: str, limite: int = 12) -> dict`.
2. Expanda `~` com `Path(os.path.expanduser(caminho))`, resolva `real = p.resolve()` e `home = disco.HOME.resolve()`.
3. Valide que `real == home` ou `str(real).startswith(str(home) + os.sep)`; senão retorne `{"ok": False, "erro": "caminho fora da pasta do usuário"}`.
4. Verifique se qualquer parte em `real.parts` está em `disco.NAO_ENTRAR`; se estiver, retorne `{"ok": False, "erro": "pasta protegida (nuvem/sistema)"}`.
5. Verifique `real.is_dir()`; chame `disco._du(real, profundidade=1)[:limite]` e retorne `{"ok": True, "caminho": str(real).replace(str(home), "~"), "itens": itens}`.
6. Adicione testes em `tests/test_disco_melhorias.py` para caminho válido, `/etc`, pasta em `NAO_ENTRAR` e pasta inexistente.
**NÃO FAÇA:** não siga symlinks para fora da `HOME`; não entre em `CloudStorage` ou `Mobile Documents`.

### T4 — Ligar rotas administrativas e controles na aba `#disco`
**Arquivos:** gateway/main.py, gateway/panel.html, tests/test_disco_melhorias.py
**Aceite:** `.venv/bin/python -m pytest -q tests/test_disco_melhorias.py`
**Nível:** senior
**O QUE:** Expor as rotas de sobras, limpar caches, ignorar oportunidade e subpastas em `gateway/main.py` e adicionar os controles correspondentes em `gateway/panel.html`.
**ASSINATURA:**
- `POST /v1/admin/disco/sobras/limpar`
- `POST /v1/admin/disco/oportunidades/limpar-caches`
- `POST /v1/admin/disco/oportunidades/{oid}/ignorar`
- `GET /v1/admin/disco/subpastas?caminho=...`
**EXEMPLOS:**
- `POST /v1/admin/disco/sobras/limpar` com token admin → `{"ok": True, "liberado_gb": <float>}`
- `POST /v1/admin/disco/oportunidades/limpar-caches` com token admin → `{"ok": True, "apagados": <int>, "liberado_gb": <float>}`
- `GET /v1/admin/disco/subpastas?caminho=~` com token admin → `{"ok": True, "caminho": "~", "itens": [...]}`
**CASOS-LIMITE:**
- Todas as rotas novas exigem `Depends(auth.require_admin)`
- Em `gateway/panel.html`, as oportunidades aceitam filtro por `tipo`, botão `ignorar`, botão `limpar caches seguros` e botão `limpar sobras` no card Sobras do Ollama
**PASSOS:**
1. Em `gateway/main.py`, importe `disco_extra` junto de `disco` e adicione as 4 rotas logo após `disco_oportunidade` (linha 560), todas protegidas com `_: str = Depends(auth.require_admin)`.
2. Em `gateway/panel.html` na função `async disco(v)`, adicione: botão `limpar sobras` no card *Sobras do Ollama* chamando `POST /v1/admin/disco/sobras/limpar`; seletor de filtro por `tipo` + botão `limpar caches seguros` (`POST /v1/admin/disco/oportunidades/limpar-caches`) + botão `ignorar` em cada linha (`POST /v1/admin/disco/oportunidades/${x.id}/ignorar`); e clique nos itens de *Pastas que mais ocupam* chamando `GET /v1/admin/disco/subpastas`.
3. Em `tests/test_disco_melhorias.py`, adicione teste via `TestClient(main.app)` verificando que as 4 rotas existem, exigem admin (`401` sem token) e respondem `200` com token admin.
**NÃO FAÇA:** não remova rotas existentes em `gateway/main.py`; não quebre as outras abas em `gateway/panel.html`.
