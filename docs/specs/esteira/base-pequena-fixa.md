# Base pequena fixa no SSD

## Causa (24/12/2026)
No SSD sobraram só modelos grandes, e tarefa simples cai num de 9 GB. O `nomic-embed-text` foi baixado 24 vezes em 24 h.
Felipe aprovou uma exceção à regra de 22/12: `nomic-embed-text` e `qwen3:1.7b` nunca saem do disco depois de usados.
O `qwen3:1.7b` tem 83% em `triagem_json` e em `juiz_kpi`; o Prometeu já prefere o pequeno em tarefa leve.

## Tarefas

### T1 — Base pequena fixa em `motivo_para_ficar`
**Arquivos:** gateway/disco.py, tests/test_disco_base_fixa.py (novo)
**Aceite:** `git cat-file -p refs/sdlc/base-fixa-teste > tests/test_disco_base_fixa.py && .venv/bin/python -m pytest -q tests/test_disco_base_fixa.py tests/test_disco.py tests/test_hestia_honesta.py && test "$(git hash-object tests/test_disco_base_fixa.py)" = "ee210889433fdff06817b38fc9ff54a9b44db1f3"`
**Nível:** junior
**O QUE:** `motivo_para_ficar` passa a segurar no disco os dois modelos da base pequena.
**ASSINATURA:** `motivo_para_ficar(model)` → `"base pequena fixa"` para os modelos de `BASE_FIXA`; o resto não muda
**EXEMPLOS:**
- `motivo_para_ficar("qwen3:1.7b")` → `"base pequena fixa"`
- `motivo_para_ficar("nomic-embed-text:latest")` → `"base pequena fixa"`
**CASOS-LIMITE:** `qwen3:14b`, `qwen2.5:3b` e `phi4:14b` continuam devolvendo `None`.
**PASSOS:** responda só com estes dois blocos, sem escrever nada depois do último `=== fim ===`.

=== EDITAR gateway/disco.py ===
<<<<
BAIXADO_ESPERA_MIN = float(os.environ.get("GATEWAY_DISK_BAIXADO_ESPERA_MIN", "30"))
====
BAIXADO_ESPERA_MIN = float(os.environ.get("GATEWAY_DISK_BAIXADO_ESPERA_MIN", "30"))
BASE_FIXA = {"nomic-embed-text", "qwen3:1.7b"}  # Felipe, 24/12/2026: nunca saem do disco depois de usados
>>>>
=== fim ===
=== EDITAR gateway/disco.py ===
<<<<
    """Felipe, 22/12/2026: a Héstia apaga todo modelo que não tem 100% em tudo; quem fica sem isso é escolha do Prometeu
    (testando agora) com o Zeus (prioridade a quem usa). Não há mais modelo base fixo, nem pin que segure."""
    from . import zeus
    if nota_cheia(model):
====
    """Felipe, 22/12/2026: a Héstia apaga todo modelo que não tem 100% em tudo; quem fica sem isso é escolha do Prometeu
    (testando agora) com o Zeus (prioridade a quem usa). Pin não segura.
    Felipe, 24/12/2026: exceção, a base pequena de BASE_FIXA nunca sai."""
    from . import zeus
    if model.removesuffix(":latest") in BASE_FIXA:
        return "base pequena fixa"
    if nota_cheia(model):
>>>>
=== fim ===

**NÃO FAÇA:** não mexa em outra função; não apague `nota_cheia` nem `fazendo_prova`; não edite o teste.
