# Sócrates mais provocador: a alfinetada (22/12/2026)

Pedido do Felipe em 22/12/2026: "transforme o Sócrates em um agente ainda mais provocador".
Medido no mesmo dia: em 7 dias ele cobrou cerca de 1.550 vezes cada indicador parado, quase sempre com o mesmo texto.
Pergunta igual todo minuto vira paisagem. A alfinetada vem antes da pergunta e endurece com os dias sem conserto.
Ligar no ciclo é outra spec (`docs/specs/esteira-espera/socrates-ironia-ligar.md`), depois que esta for aplicada.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON: é um bloco `=== caminho ===`.

## Tarefas

### T1 — `alfinetar()` e `desde_quando()`
**Arquivos:** gateway/socrates_ironia.py (novo), tests/test_socrates_ironia.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_socrates_ironia.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/socrates-ironia-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_socrates_ironia.py']).returncode or (subprocess.run(['git','hash-object','tests/test_socrates_ironia.py'],capture_output=True,text=True).stdout.strip()!='81e4b1ed01ded1d6decd9b6a2aafbe286e336996'))"`
**Nível:** junior
**O QUE:** Arquivo novo com duas funções puras: uma põe a frase provocadora antes da pergunta, a outra lembra desde quando cada indicador está fora da meta.
**ASSINATURA:** `alfinetar(pergunta, alvo, dias)` → texto; `desde_quando(antes, fora, agora)` → dicionário novo `{kpi_id: hora}`
**EXEMPLOS:**
- `alfinetar("Por quê?", "hermes", 0)` → `"Olimpo, você diz que cuida de tudo. Então prove. Por quê?"`
- `alfinetar("Por quê?", "hermes", 1)` → `"Ontem hermes já estava 'ajustando'. O que mudou desde ontem? Por quê?"`
- `alfinetar("Por quê?", "hermes", 3)` → `"Dias de promessa e nada: hermes sabe consertar ou só sabe prometer? Por quê?"`
- `alfinetar("Por quê?", "hermes", 7)` → `"Uma semana fora da meta: ou a meta é mentira, ou o cuidado de hermes é. Qual das duas? Por quê?"`
- `desde_quando({"a": 10.0, "b": 20.0}, ["a", "c"], 99.0)` → `{"a": 10.0, "c": 99.0}`
**CASOS-LIMITE:**
- `dias` pode ter vírgula: menor que 1 → primeira frase; de 1 até menos de 3 → segunda; de 3 até menos de 7 → terceira; 7 ou mais → quarta
- `antes` = `None` → trate como `{}`; `fora` vazio → `{}`
**PASSOS:**
1. Crie `gateway/socrates_ironia.py` com uma docstring de uma linha, sem nenhum `import`.
2. Em `alfinetar`, escolha a frase com `if dias >= 7`, `elif dias >= 3`, `elif dias >= 1`, `else`, usando f-string com `alvo`, com as frases iguais às dos EXEMPLOS.
3. Devolva `f"{frase} {pergunta}"`.
4. Em `desde_quando`, faça `antes = antes or {}` e devolva `{k: antes.get(k, agora) for k in fora}`.
**NÃO FAÇA:** não ponha o número de dias nem de cobranças no texto (a Cura agrupa as queixas pelo texto igual); não altere o dicionário `antes`; não use `while`; não mexa em `gateway/socrates.py`; não escreva o arquivo de teste.
