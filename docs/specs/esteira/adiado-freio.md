# Freio do card adiado pela fila (22/12/2026)

Medido em 22/12/2026: o KAN-2373 (Íris, Falador) ficou em laço `infra_adiada` de 21/12 08:51 a 22/12 09:06. A cada
volta a esteira comentava no Jira e tentava de novo em 60 s: 191 comentários, 1,2 MB de card, e nenhum outro card
andou. Esta tarefa cria a memória do adiamento: quantas vezes o card foi adiado e até quando ele espera. A pausa
dobra a cada adiamento (10, 20, 40 min) e para em 1 hora. Ligar isso no `sdlc_agente.py` é outra tarefa, que só entra
depois desta aplicada (`docs/specs/esteira-espera/adiado-freio-ligar.md`).
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON: são blocos `=== caminho ===`.

## Tarefas

### T1 — `adiar`, `pode_rodar` e `limpar` em `gateway/sdlc_adiado.py`
**Arquivos:** gateway/sdlc_adiado.py (novo), tests/test_sdlc_adiado.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_sdlc_adiado.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/adiado-freio-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_sdlc_adiado.py','tests/test_sdlc_estrutura.py']).returncode or (subprocess.run(['git','hash-object','tests/test_sdlc_adiado.py'],capture_output=True,text=True).stdout.strip()!='cdf7c928132b75c42ee11281af8863207b03e66c'))"`
**Nível:** junior
**O QUE:** Arquivo novo com três funções que guardam, na chave `sdlc_adiados` do `kv`, quantas vezes cada card foi adiado (`n`) e até quando ele espera (`ate`, em segundos desde 1970).
**ASSINATURA:**
- `adiar(key, agora=None)` → número inteiro: quantas vezes o card já foi adiado, contando esta
- `pode_rodar(key, agora=None)` → `True` ou `False`
- `limpar(key)` → `None`
**EXEMPLOS:**
- `adiar("KAN-1", agora=1000)` → `1`, e o `kv` fica `{"sdlc_adiados": {"KAN-1": {"n": 1, "ate": 1600}}}`
- depois disso, `pode_rodar("KAN-1", agora=1599)` → `False`; `pode_rodar("KAN-1", agora=1600)` → `True`
- sete `adiar("KAN-1", agora=0)` seguidos → `ate` vale `600`, `1200`, `2400`, `3600`, `3600`, `3600`, `3600`
- `pode_rodar("KAN-2", agora=1000)` de um card nunca adiado → `True`
**CASOS-LIMITE:**
- pausa = `min(600 * 2 ** (n - 1), 3600)`; `ate = agora + pausa`
- `agora=None` → `time.time()`
- `limpar` de um card que não está guardado não quebra e não grava nada
- `db.kv_get("sdlc_adiados", {})` pode devolver `None`: use `db.kv_get("sdlc_adiados", {}) or {}`
**PASSOS:**
1. Crie `gateway/sdlc_adiado.py` com `import time` e `from . import db` no topo, e as constantes `PAUSA_S = 600` e `TETO_S = 3600`.
2. `adiar`: leia `tudo = db.kv_get("sdlc_adiados", {}) or {}`; `n = tudo.get(key, {}).get("n", 0) + 1`; grave `tudo[key] = {"n": n, "ate": agora + min(PAUSA_S * 2 ** (n - 1), TETO_S)}` com `db.kv_set("sdlc_adiados", tudo)`; devolva `n`.
3. `pode_rodar`: leia o item do card; devolva `item is None or agora >= item["ate"]`.
4. `limpar`: se `key in tudo`, apague com `del tudo[key]` e grave com `db.kv_set`.
**NÃO FAÇA:** não use `while`; não crie tabela; não guarde em arquivo JSON; não mexa em nenhum outro arquivo do Gateway; não escreva o arquivo de teste.
