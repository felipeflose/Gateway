# Oferta de IA, parte 2: avisar que não temos (22/12/2026)

A fila só oferece IA que provou, na Arena, que é boa naquela função. Sem nenhuma: não oferece, comenta no card,
registra no Tártaro e avisa no Olimpo com o motivo (Felipe, 22/12/2026).
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — `card_do_titulo` e `avisar`
**Arquivos:** gateway/oferta_aviso.py (novo), tests/test_oferta_aviso.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_oferta_aviso.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/prometeu-oferta-2-avisar-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_oferta_aviso.py']).returncode or (subprocess.run(['git','hash-object','tests/test_oferta_aviso.py'],capture_output=True,text=True).stdout.strip()!='a5bcc6027330ea5c769b0c2f8336248384966e7b'))"`
**Nível:** pleno
**O QUE:** Arquivo novo que avisa no Tártaro, no Olimpo e no card que falta IA para uma função, uma vez por dia.
**ASSINATURA:** `card_do_titulo(titulo)` → texto ou `None`; `avisar(funcao, motivo, quem, card=None, jira=None, agora=None)` → `True` se avisou, `False` se já tinha avisado no dia
**EXEMPLOS:**
- `card_do_titulo("Parte 2 do KAN-3062: tela")` → `"KAN-3062"`
- `avisar("sql_dados", "motivo", "demeter", agora=1000.0)` → `True`; de novo com `agora=2000.0` → `False`
**CASOS-LIMITE:** `titulo` `None` ou sem card → `None`; Jira com erro → registra no log e continua, devolve `True`; sem `card` ou sem `jira` → não comenta
**PASSOS:**
1. Crie `gateway/oferta_aviso.py` com docstring, `import logging`, `import re`, `import time`, `from . import db, tartaro`, `log = logging.getLogger("gateway.oferta_aviso")`, `KV = "oferta_ia_avisos"` e `DIA = 86400.0`.
2. `card_do_titulo`: `m = re.search(r"\bKAN-\d+\b", titulo or "")`; devolva `m.group(0) if m else None`.
3. `avisar`: se `agora is None`, `agora = time.time()`. `dados = db.kv_get(KV) or {}`; `chave = f"{funcao}|{card or ''}"`. Se `chave in dados and agora - dados[chave] < DIA`, `return False`.
4. `novos` = os itens de `dados` com `agora - valor < DIA`; `novos[chave] = agora`; `db.kv_set(KV, novos)`.
5. `texto = f"Ainda não temos IA para {funcao}. Quem pediu: {quem}. Motivo: {motivo}"`.
6. `tartaro.registrar_erro(origem="prometeu", erro_bruto=texto, agente="prometeu", acao_origem="sem_ia", categoria_erro="desconhecido", severidade="alta", motivo=motivo)`.
7. `db.execute("INSERT INTO olimpo_conversas(canal, papel, conteudo, acao_executada, destino, criado_em) VALUES(?,?,?,?,?,?)", ("prometeu", "assistant", texto, "sem_ia", "prometeu", agora))`.
8. Se `card and jira is not None`: dentro de um `try`, `jira.comentar(card, f"🔥 Prometeu: ainda não temos IA para {funcao}. Motivo: {motivo}")`; no `except Exception`, `log.exception("sem_ia: o comentário no card %s falhou", card)`.
9. `return True`.
**NÃO FAÇA:** não crie tabela; não chame a fila de IA; não use `while`; não crie outra função; não escreva o arquivo de teste.
