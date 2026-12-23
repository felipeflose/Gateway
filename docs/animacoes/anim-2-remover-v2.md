# Remover a cena v2 da esteira (esteira_anim.js) e apontar a checagem para o palco do Atlas

**Depois de:** `anim-1-executor.md`

## Causa (23/12/2026)
A cena v2 (`painel-anim/src/esteira/`, bundle `gateway/static/esteira_anim.js`) saiu do Gateway: nenhuma página a carrega,
e `tests/test_sdlc_aba_animacao.py` já confirma que ela não está mais no painel. Ela ainda aparece como "ativa" na
checagem de maturidade do Atlas (`gateway/maturidade_agentes/nucleo.py`). O Atlas agora aparece no palco mitológico
(`mito_anim.js`), então a checagem passa a apontar para ele.

## Tarefas

### T1 — Apagar a v2 e trocar a checagem de maturidade
**Arquivos:** painel-anim/src/esteira/ (pasta inteira), painel-anim/build_esteira.sh, gateway/static/esteira_anim.js, gateway/maturidade_agentes/nucleo.py
**Aceite:** `test ! -e painel-anim/src/esteira && test ! -e painel-anim/build_esteira.sh && test ! -e gateway/static/esteira_anim.js && bash painel-anim/testar.sh src/mito/testes/esteira.test.tsx && grep -q 'mito_anim.js' gateway/maturidade_agentes/nucleo.py && ! grep -q 'esteira_anim.js' gateway/maturidade_agentes/nucleo.py && .venv/bin/python -m pytest -q tests/test_sdlc_aba_animacao.py`
**Nível:** junior
**O QUE:** apagar os três itens da v2 e trocar uma linha da checagem de maturidade.
**ASSINATURA:** nenhuma função muda.
**EXEMPLOS:**
- depois da mudança, `bash painel-anim/testar.sh src/mito/testes/esteira.test.tsx` continua passando
- a checagem `atl_painel_anim` aponta para `gateway/static/mito_anim.js`
**CASOS-LIMITE:** nenhum outro arquivo usa `esteira_anim.js` além da checagem (confirmado por busca).
**PASSOS:**
1. APAGAR a pasta `painel-anim/src/esteira/` inteira, o arquivo `painel-anim/build_esteira.sh` e o arquivo `gateway/static/esteira_anim.js`.
2. EDITAR `gateway/maturidade_agentes/nucleo.py`, a linha da checagem `atl_painel_anim`, exatamente:
   ```
   <<<<
           ("AT01", "atl_painel_anim", "Animação da fábrica (`esteira_anim.js`) ativa", "sim" if (pasta / "gateway" / "static" / "esteira_anim.js").is_file() else "não", "sim", (pasta / "gateway" / "static" / "esteira_anim.js").is_file(), "Visualiza cada etapa da esteira ao vivo no navegador."),
   ====
           ("AT01", "atl_painel_anim", "Palco do Atlas (`mito_anim.js`) ativo", "sim" if (pasta / "gateway" / "static" / "mito_anim.js").is_file() else "não", "sim", (pasta / "gateway" / "static" / "mito_anim.js").is_file(), "Mostra o Atlas carregando cada card pela esteira ao vivo no navegador."),
   >>>>
   ```
**NÃO FAÇA:** não apague `painel-anim/testar.sh`, nem `gateway/static/mito_anim.js`, nem nada de `painel-anim/src/mito/`. Não mexa em outras linhas de `nucleo.py`.
**A RESPOSTA NÃO É JSON**
