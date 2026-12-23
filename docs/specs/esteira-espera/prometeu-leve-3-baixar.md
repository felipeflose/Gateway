# O Prometeu mantém uma arma leve (Felipe, 23/12/2026), parte 3

**Depois de:** `prometeu-leve-1-escolher.md`

Agente esperando memória é culpa do Prometeu: os modelos pequenos fizeram as 6 provas, nenhum tirou 100%, e por isso
ele nunca mantém um no SSD. Os agentes acabam num modelo de 14b que não cabe.

## Tarefas

### T1 — o Prometeu baixa a arma leve
**Arquivos:** gateway/prometeu.py, tests/test_prometeu_leve_baixa.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_prometeu_leve_baixa.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/prometeu-leve-baixa-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_prometeu_leve_baixa.py']).returncode or (subprocess.run(['git','hash-object','tests/test_prometeu_leve_baixa.py'],capture_output=True,text=True).stdout.strip()!='f9b445bbfd45cf0e1cb8e31d7c33389ee3919ca9'))"`
**Nível:** junior
**O QUE:** Em `garantir_arsenal_autonomo`, a arma leve vem primeiro; e o filtro `_EXCLUIR_GUARDIAO` deixa passar modelos `1.7b`.
**ASSINATURA:** `garantir_arsenal_autonomo(...)` → `dict`, como hoje.
**EXEMPLOS:**
- SSD vazio → o primeiro pedido de instalação é a arma leve
**CASOS-LIMITE:** nenhum.
**PASSOS:** responda com estes blocos, iguais, e nada depois do último `=== fim ===`:

```
=== EDITAR gateway/prometeu.py ===
<<<<
_EXCLUIR_GUARDIAO = ("embed", "vl", "whisper", "135m", "0.5b", "1.3b", "1.7b", "2b")
====
_EXCLUIR_GUARDIAO = ("embed", "vl", "whisper", "135m", "0.5b", "1.3b", "2b")
>>>>
=== fim ===
=== EDITAR gateway/prometeu.py ===
<<<<
    vistos = {m for m, _, _ in desejadas} | nao_rodam
====
    from . import prometeu_leve
    leve = prometeu_leve.atual()
    if leve and leve not in nao_rodam:
        desejadas.insert(0, (leve, "triagem_json", prometeu_leve.TETO_GB))
    vistos = {m for m, _, _ in desejadas} | nao_rodam
>>>>
=== fim ===
```
**NÃO FAÇA:** não mande o arquivo inteiro; não mude outra linha; não escreva o arquivo de teste.
