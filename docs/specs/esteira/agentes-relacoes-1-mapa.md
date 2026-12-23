# Relações entre os agentes: mapa único

## Causa (23/12/2026)
Felipe: "todos os agentes precisam ter um relacionamento". As ligações existem espalhadas no código (LLM pelo Prometeu,
prioridade do Zeus, fila do Cérbero, disco da Héstia), mas nada as declara nem garante que nenhum agente fica solto.

## Tarefas

### T1 — Mapa das relações entre os agentes
**Arquivos:** gateway/relacoes.py (novo), tests/test_relacoes.py (novo)
**Aceite:** `test -f gateway/relacoes.py && git cat-file -p refs/sdlc/relacoes-teste > tests/test_relacoes.py && .venv/bin/python -m pytest -q tests/test_relacoes.py && test "$(git hash-object tests/test_relacoes.py)" = "8f9028a450aaddf708d8f00d0d201c455fab60aa"`
**Nível:** junior
**O QUE:** um módulo pequeno que diz, para cada agente, de quem ele depende e para quê.
**ASSINATURA:** `agentes()` → lista de ids; `mapa()` → lista de `{"de", "para", "servico", "prova"}`; `de(agente)` → lista de `{"com", "servico"}`
**EXEMPLOS:**
- `{"com": "prometeu", "servico": "llm"}` está em `de("investigador")`
- `{"com": "odisseu", "servico": "card"}` está em `de("investigador")`
**CASOS-LIMITE:** `de("nao-existe")` → `[]`. Ninguém depende de si mesmo.
**PASSOS:**
1. Importe: `from . import panteao, semideuses`.
2. `agentes()`: as chaves de `panteao.PANTEAO`, depois as de `semideuses.SEMIDEUSES`, depois `"olimpo", "iris", "hercules", "iolau"`. Sem repetir.
3. `mapa()`: monte com laços `for` as linhas abaixo. `prova` é o texto exato da última coluna. Pule quando `de == para`.

| servico | de | para | prova |
|---|---|---|---|
| llm | todos | prometeu | `ai_queue.py:prometeu.llm_para_fila` |
| fila | todos | cerbero | `cerbero.py:def destravar_fila` |
| prioridade | todos | zeus | `ai_queue.py:zeus.ajustar` |
| banco | todos | demeter | `demeter.py:def coletar_saude` |
| disco | prometeu e cerbero | hestia | `cerbero.py:hestia.garantir_espaco_para_arma` |
| card | cada chave de SEMIDEUSES | odisseu | `semideuses.py:odisseu.auditar_card` |
| orquestracao | olimpo | cada chave de PANTEAO | `olimpo.py:cerbero.estado_completo` |
| escalonamento | cada chave de PANTEAO | o `n2_id` dela | `panteao.py:n2_id` |

4. `de(agente)`: das linhas de `mapa()` com `r["de"] == agente`, devolva `{"com": r["para"], "servico": r["servico"]}`.
**NÃO FAÇA:** não edite nenhum arquivo que já existe; não grave no banco; não chame IA; não escreva classe.
