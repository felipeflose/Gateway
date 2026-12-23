# O reinício do Gateway não espera a fila esvaziar para sempre (23/12/2026)

Medido em 23/12/2026: o Hércules ficou mais de 2 h em "reiniciando", porque `scripts/reiniciar_ocioso.py` exige a
fila de IA vazia e ela nunca esvazia. A fila mora no banco e volta depois do reinício (`_retomar_do_banco`), então,
passados 10 minutos, tarefa de IA não segura mais o reinício. Pedido de Jira e reserva de memória continuam segurando.

## Tarefas

### T1 — `pode_reiniciar` decide o momento
**Arquivos:** scripts/reiniciar_ocioso.py, tests/test_reiniciar_sem_espera_eterna.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_reiniciar_sem_espera_eterna.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/reiniciar-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_reiniciar_sem_espera_eterna.py']).returncode or (subprocess.run(['git','hash-object','tests/test_reiniciar_sem_espera_eterna.py'],capture_output=True,text=True).stdout.strip()!='2de64b26f00f5158042b3d351706c8a359709b0f'))"`
**Nível:** pleno
**O QUE:** Criar `pode_reiniciar` em `scripts/reiniciar_ocioso.py` e usá-la no laço de espera da função `main`.
**ASSINATURA:** `pode_reiniciar(resposta: dict, esperou_s: float) -> bool`
**EXEMPLOS:**
- `pode_reiniciar({"ocioso": True, "motivos": []}, 0)` → `True`
- `pode_reiniciar({"ocioso": False, "motivos": ["tarefa de IA rodando"]}, 600)` → `True`
- o mesmo com `599` → `False`
- motivos com `"pedido de cards no Jira em andamento"` ou `"reserva de memória ativa"` → `False`, por mais que espere
**CASOS-LIMITE:** motivo de IA é o texto que contém `"de IA"`; `ocioso` falso e `motivos` vazio → `False`.
**PASSOS:**
1. Antes de `def main`, escreva `pode_reiniciar`: se `resposta.get("ocioso")`, `True`; senão `motivos = resposta.get("motivos") or []` e devolva `bool(motivos) and esperou_s >= 600 and all("de IA" in m for m in motivos)`.
2. Em `main`, guarde `inicio = time.time()` antes do laço `while` e troque o `if requests.get(...).json().get("ocioso"):` por `if pode_reiniciar(requests.get(...).json(), time.time() - inicio):`, com a mesma URL, cabeçalho e timeout.
**NÃO FAÇA:** não mude `ROTAS`, o `launchctl`, os códigos de saída nem o resto de `main`.
