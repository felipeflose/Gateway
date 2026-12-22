# Revisor sem fila adia o card, não aprova sem revisão (22/12/2026)

**Espera:** vai para a caixa (`docs/specs/esteira/`) só depois que `adiado-freio-ligar.md` for aplicada: esta
mudança gera mais `infra_adiada`, e sem o freio cada um vira um comentário a cada 60 s.

Substitui o KAN-2078, que ficou velho: ele supunha que a falha da fila chegava como texto `(a fila falhou ...)`.
Hoje ela chega como `InfraFilaErro`, e `_revisar` (`gateway/sdlc_laco.py`) responde com `aprovado` e a mensagem
"aprovado no aceite (revisor indisponível)": o card vai para o main sem o tech lead ter lido. Com a espera longa na
fila (até 3 h desde 22/12), isso acontece quando a fila reinicia ou cancela o pedido do revisor. O tech lead
continua sem reprovar (Parte 35); a mudança é só esta: sem revisor, o card é adiado (`infra_adiada`) e volta depois.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON: são blocos `=== EDITAR caminho ===`.

## Tarefas

### T1 — revisor que a fila não atendeu devolve `infra_adiada`
**Arquivos:** gateway/sdlc_laco.py, tests/test_sdlc_revisor_sem_fila.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_sdlc_revisor_sem_fila.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/revisor-sem-fila-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_sdlc_revisor_sem_fila.py','tests/test_sdlc_executar.py','tests/test_sdlc_revisor.py','tests/test_sdlc_estrutura.py']).returncode or (subprocess.run(['git','hash-object','tests/test_sdlc_revisor_sem_fila.py'],capture_output=True,text=True).stdout.strip()!='5e76c96edb697dda1a2bece3948a6c489d1d5861'))"`
**Nível:** junior
**O QUE:** Duas trocas exatas em `gateway/sdlc_laco.py` (arquivo grande: só EDITAR): `_revisar` devolve `infra_adiada` quando a fila falha, e `executar` devolve esse resultado na hora, sem pedir de novo ao coder.
**ASSINATURA:** `_revisar(card, spec, w, coder, perguntar, pasta_app=None)` e `executar(card, pasta_app, perguntar)` continuam iguais por fora.
**EXEMPLOS:**
- o revisor recebe `InfraFilaErro("tarefa cancelada na fila")` → `{"status": "infra_adiada", "diff": "", "motivo": "revisor indisponível: tarefa cancelada na fila"}`
- `executar` em que o coder acerta e o revisor cai na fila → `status` `infra_adiada`, `voltas` 1, com `nivel`, `modelo` e `log`
- trabalho feito pelo próprio tech lead → continua `aprovado`, sem perguntar
- revisor que responde `APROVADO` ou comenta → igual a hoje
**CASOS-LIMITE:** nenhum além dos exemplos.
**PASSOS:** responda com estes dois blocos `=== EDITAR ===` (um para cada troca), iguais, e nada depois do último `=== fim ===`:

```
=== EDITAR gateway/sdlc_laco.py ===
<<<<
    except InfraFilaErro as e:
        return {"status": "aprovado", "diff": d, "motivo": f"aprovado no aceite (revisor indisponível: {str(e)[:120]})"}
====
    except InfraFilaErro as e:
        return {"status": "infra_adiada", "diff": "", "motivo": f"revisor indisponível: {str(e)[:120]}"}
>>>>
=== fim ===
=== EDITAR gateway/sdlc_laco.py ===
<<<<
                    res = _revisar(card, spec, w, coder, perguntar, pasta_app=pasta_app)
====
                    res = _revisar(card, spec, w, coder, perguntar, pasta_app=pasta_app)
                    if res["status"] == "infra_adiada":
                        res.update(voltas=volta, nivel=n, modelo=coder, log="\n\n".join(log))
                        return res
>>>>
=== fim ===
```
**NÃO FAÇA:** não mande o arquivo inteiro; não mude outra linha de `sdlc_laco.py`; não faça o tech lead reprovar; não use `while`; não escreva o arquivo de teste.
