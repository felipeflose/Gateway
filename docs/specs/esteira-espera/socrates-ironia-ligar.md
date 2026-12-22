# Ligar a alfinetada no ciclo do Sócrates (22/12/2026)

**Espera:** só vai para a caixa (`docs/specs/esteira/`) depois que a T1 de `socrates-ironia.md` for aplicada, isto é,
quando `gateway/socrates_ironia.py` existir no main.

O ciclo passa a guardar em `socrates_desde` (kv, PostgreSQL) quando cada indicador saiu da meta e a provocar conforme os dias.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON: são blocos `=== EDITAR caminho ===`.

## Tarefas

### T1 — o ciclo do Sócrates provoca conforme os dias
**Arquivos:** gateway/socrates.py, tests/test_socrates_ironia_ligar.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_socrates_ironia_ligar.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/socrates-ironia-ligar-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_socrates_ironia_ligar.py','tests/test_socrates_ironia.py','tests/test_socrates_nota.py','tests/test_olimpo_arsenal.py','tests/test_maturidade_agentes.py']).returncode or (subprocess.run(['git','hash-object','tests/test_socrates_ironia_ligar.py'],capture_output=True,text=True).stdout.strip()!='25dcd84ad13061bc556b715e2ca1a09b153f0c5e'))"`
**Nível:** junior
**O QUE:** Quatro trocas exatas em `gateway/socrates.py` (arquivo grande: só EDITAR), usando `socrates_ironia.desde_quando` e `socrates_ironia.alfinetar`, que já existem.
**ASSINATURA:** nenhuma função nova; `rodar_ciclo(...)` continua igual por fora.
**EXEMPLOS:**
- indicador que saiu da meta agora → a pergunta ao Olimpo começa com "Olimpo, você diz que cuida de tudo. Então prove."
- indicador há 8 dias fora da meta → a pergunta traz "Qual das duas?"
- indicador que voltou para a meta → sai de `socrates_desde`
**CASOS-LIMITE:** pergunta comprida → gravada inteira, até 400 letras (antes, 260).
**PASSOS:** responda com estes quatro blocos `=== EDITAR ===` (um para cada troca), iguais, e nada depois do último `=== fim ===`:

```
=== EDITAR gateway/socrates.py ===
<<<<
from . import ai_queue, atlas, db, panteao
====
from . import ai_queue, atlas, db, panteao, socrates_ironia
>>>>
=== fim ===
=== EDITAR gateway/socrates.py ===
<<<<
            julgamento["pergunta"][:260],
====
            julgamento["pergunta"][:400],
>>>>
=== fim ===
=== EDITAR gateway/socrates.py ===
<<<<
        fora.sort(key=lambda k: (0 if k["veredito_obj"] == "RUIM" else 1, k["kpi_id"]))
====
        fora.sort(key=lambda k: (0 if k["veredito_obj"] == "RUIM" else 1, k["kpi_id"]))
        desde = socrates_ironia.desde_quando(db.kv_get("socrates_desde"), [k["kpi_id"] for k in fora], inicio)
        db.kv_set("socrates_desde", desde)
>>>>
=== fim ===
=== EDITAR gateway/socrates.py ===
<<<<
            if julg["veredito"] == "BOM":
                continue
====
            if julg["veredito"] == "BOM":
                continue
            dias = (inicio - desde[kpi["kpi_id"]]) / 86400
            julg["pergunta"] = socrates_ironia.alfinetar(julg["pergunta"], kpi["alvo_agente"], dias)
>>>>
=== fim ===
```
**NÃO FAÇA:** não mande o arquivo inteiro; não mude outra linha de `socrates.py`; não mude o intervalo do ciclo; não use `while`; não mexa em `gateway/socrates_ironia.py`; não escreva o arquivo de teste.
