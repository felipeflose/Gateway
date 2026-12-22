# Prometeu pede a vez, parte 1: busca na internet sobre o modelo (22/12/2026)

Para cada modelo que vai testar, o Prometeu pede a vez ao Zeus com justificativa, e a justificativa traz o que a
internet diz do modelo (Felipe, 22/12/2026). O Zeus dá ou não; a prova segue igual.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — `pesquisar`
**Arquivos:** gateway/modelo_pesquisa.py (novo), tests/test_modelo_pesquisa.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_modelo_pesquisa.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/prometeu-pedido-1-pesquisa-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_modelo_pesquisa.py']).returncode or (subprocess.run(['git','hash-object','tests/test_modelo_pesquisa.py'],capture_output=True,text=True).stdout.strip()!='d0ec5c121678f2eb535c45396586f4bebc682479'))"`
**Nível:** pleno
**O QUE:** Arquivo novo que lê a página do modelo no Ollama e a busca do Hugging Face e devolve um resumo com as fontes.
**ASSINATURA:** `_pegar(url)` → texto da página; `pesquisar(model, pegar=None)` → `{"resumo": texto, "fontes": lista de endereços}`
**EXEMPLOS:**
- `pesquisar("smollm:135m")` → resumo `"<descrição do Ollama> Hugging Face: HuggingFaceTB/SmolLM-135M, text-generation, 1500 downloads."` e as duas fontes
- o Hugging Face só achou `SmolLM2-135M` → essa fonte fica de fora
**CASOS-LIMITE:** uma fonte com erro → usa a outra; as duas com erro → `{"resumo": "", "fontes": []}`; nome fora do padrão → o mesmo vazio, sem abrir endereço
**PASSOS:**
1. Crie `gateway/modelo_pesquisa.py` com docstring, `import html`, `import json` e `import re`.
2. `_pegar(url)`: `import requests` dentro dela; `r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)`; `r.raise_for_status()`; `return r.text`.
3. `pesquisar`: `pegar = pegar or _pegar`; `partes, fontes = [], []`; `nome = model.lower()`. Se `not re.fullmatch(r"[a-z0-9][a-z0-9._-]*(:[a-z0-9._-]+)?", nome)`, `return {"resumo": "", "fontes": []}`.
4. Num `try` com `except Exception: pass`: `url = f"https://ollama.com/library/{nome.split(':')[0]}"`; `m = re.search(r'<meta name="description" content="([^"]*)"', pegar(url))`; se `m and m.group(1).strip()`, acrescente `" ".join(html.unescape(m.group(1)).split())[:300]` em `partes` e `url` em `fontes`.
5. Noutro `try` com `except Exception: pass`: `busca = nome.replace(":", "-")`; `lista = json.loads(pegar(f"https://huggingface.co/api/models?search={busca}&sort=downloads&limit=10"))`; `chave = re.sub(r"[^a-z0-9]", "", busca)`.
6. Ainda nesse `try`: `for x in lista:` se `re.sub(r"[^a-z0-9]", "", x["id"].lower().split("/")[-1]).startswith(chave)`, acrescente `f"Hugging Face: {x['id']}, {x.get('pipeline_tag')}, {x.get('downloads')} downloads."` em `partes`, `f"https://huggingface.co/{x['id']}"` em `fontes`, e `break`.
7. `return {"resumo": " ".join(partes), "fontes": fontes}`.
**NÃO FAÇA:** não abra outro endereço; não mande nada além do nome do modelo; não chame a fila de IA; não use `while`; não crie outra função; não escreva o arquivo de teste.
