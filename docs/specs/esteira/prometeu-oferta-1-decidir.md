# Oferta de IA, parte 1: decidir se temos (22/12/2026)

A fila só oferece IA que provou, na Arena, que é boa naquela função. Sem nenhuma: não oferece, comenta no card,
registra no Tártaro e avisa no Olimpo com o motivo (Felipe, 22/12/2026).
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — `decidir`
**Arquivos:** gateway/oferta_ia.py (novo), tests/test_oferta_ia.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_oferta_ia.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/prometeu-oferta-1-decidir-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_oferta_ia.py']).returncode or (subprocess.run(['git','hash-object','tests/test_oferta_ia.py'],capture_output=True,text=True).stdout.strip()!='c13797949db9ba954567a9a6411758c6ef55ba44'))"`
**Nível:** pleno
**O QUE:** Arquivo novo com uma função que diz se há modelo instalado aprovado para uma função.
**ASSINATURA:** `decidir(funcao, provas, instalados)` → dict com as chaves `situacao`, `model`, `nota`, `motivo`
`provas` é uma lista de `{"model": texto, "funcao": texto, "nota_pct": número, "latencia_s": número}`; `instalados` é uma lista de nomes.
**EXEMPLOS:**
- `decidir("sql_dados", [{"model": "a:7b", "funcao": "sql_dados", "nota_pct": 80, "latencia_s": 5}], ["a:7b"])` → `{"situacao": "tem", "model": "a:7b", "nota": 80.0, "motivo": "a:7b fez 80.0% em sql_dados"}`
- a mesma prova com nota 50 → `{"situacao": "nao_tem", "model": None, "nota": None, "motivo": "nenhuma IA instalada chegou a 75% em sql_dados: a:7b fez 50.0%"}`
- `decidir("sql_dados", [], ["a:7b"])` → `{"situacao": "em_prova", "model": None, "nota": None, "motivo": "faltam provas de sql_dados: a:7b"}`
**CASOS-LIMITE:** nenhum modelo instalado → `em_prova` com motivo `"faltam provas de <funcao>: nenhum modelo instalado"`; nota 75 exata → `tem`
**PASSOS:**
1. Crie `gateway/oferta_ia.py` com docstring e `NOTA_BOA = 75.0`. Nenhum import.
2. `armas` = os nomes de `instalados` que não contêm `"embed"` nem `"whisper"`.
3. `feitas` = as provas com `funcao` igual à pedida e `model` em `armas`, ordenadas por `key=lambda x: (-float(x["nota_pct"]), float(x["latencia_s"]))`.
4. Se `feitas` não é vazia e a nota de `feitas[0]` é `>= NOTA_BOA`: devolva `tem` com o `model` dela, `nota` em `float` e o motivo do primeiro exemplo.
5. `faltam` = os nomes de `armas` que não aparecem em `feitas`. Se `faltam` não é vazia, ou `armas` é vazia: devolva `em_prova`, com os nomes de `faltam` separados por `", "`.
6. Senão devolva `nao_tem`; o motivo junta `f"{x['model']} fez {float(x['nota_pct'])}%"` de cada item de `feitas` com `"; "`.
**NÃO FAÇA:** não leia o banco; não chame a fila; não crie outra função; não use `while`; não escreva o arquivo de teste.
