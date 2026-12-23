# Apagar modelo que já não está no SSD não é erro (23/12/2026)

Medido em 23/12/2026: em 3 h, `qwen2.5vl:3b` (que não está instalado) gerou 295 erros `model_deleted` e o Tártaro
contou 345 ocorrências. O Ollama responde 404 ao apagar o que não existe, e `delete_model` registra isso como falha.
A resposta para quem chama continua `False`; só o registro na auditoria deixa de existir nesse caso.
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON: são blocos `=== EDITAR caminho ===`.

## Tarefas

### T1 — `delete_model` não registra erro quando o Ollama responde 404
**Arquivos:** gateway/ai_queue.py, tests/test_apagar_modelo_ausente.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_apagar_modelo_ausente.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/apagar-ausente-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_apagar_modelo_ausente.py','tests/test_tartaro_model_deleted.py','tests/test_ai_queue.py']).returncode or (subprocess.run(['git','hash-object','tests/test_apagar_modelo_ausente.py'],capture_output=True,text=True).stdout.strip()!='8678169b07c375f95276a4aeaf7eacc009267072'))"`
**Nível:** junior
**O QUE:** Uma troca exata na função `delete_model` de `gateway/ai_queue.py` (arquivo grande: só EDITAR).
**ASSINATURA:** nenhuma função nova; `delete_model` continua devolvendo `(bool, str)`.
**EXEMPLOS:**
- Ollama responde 404 → `(False, "não está no SSD")` e nada na auditoria
- Ollama responde 500 → `(False, "Ollama recusou")` e registra `model_deleted` com erro, como hoje
**CASOS-LIMITE:** nenhum além dos exemplos.
**PASSOS:** responda com este bloco `=== EDITAR ===`, igual, e nada depois do `=== fim ===`:

```
=== EDITAR gateway/ai_queue.py ===
<<<<
            ok = r.status_code == 200
        except Exception as e:
            return False, str(e)
====
            ok = r.status_code == 200
        except Exception as e:
            return False, str(e)
        if r.status_code == 404:
            return False, "não está no SSD"
>>>>
=== fim ===
```
**NÃO FAÇA:** não mude `is_protected`, `_after` nem os testes que já existem.
