# Suíte verde: o teste do card dos Semideuses cita um arquivo que não existe

## Causa (22/12/2026)
Desde o commit 103b805 o Odisseu tira 20 pontos do card quando o Aceite cita um teste que não existe no repositório.
Dois testes de `tests/test_semideuses.py` criam um repositório de mentira sem `tests/test_audio.py` e esperam nota 100;
recebem 80. A regra do Odisseu está certa: quem precisa mudar é o repositório de mentira do teste.
Com a suíte vermelha, a esteira não junta nenhum card do Gateway.

## Tarefas

### T1 — Criar o tests/test_audio.py no repositório de mentira
**Arquivos:** tests/test_semideuses.py
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -m pytest -q tests/test_semideuses.py && test "$(git diff --numstat HEAD -- tests/test_semideuses.py | cut -f1,2)" = "$(printf '2\t0')" && test -z "$(git diff --name-only HEAD -- gateway)"`
**Nível:** junior
**O QUE:** Acrescentar 2 linhas na função `_registrar_app_sdlc` do teste.
**ASSINATURA:** nenhuma função muda
**EXEMPLOS:**
- depois da mudança, `tests/test_semideuses.py` passa inteiro
**CASOS-LIMITE:** nenhum
**PASSOS:**
1. EDITAR `tests/test_semideuses.py`, exatamente:
   ```
   === EDITAR tests/test_semideuses.py ===
   <<<<
       (repo / "core" / "audio.py").write_text("def medir():\n    return 1\n", encoding="utf-8")
   ====
       (repo / "core" / "audio.py").write_text("def medir():\n    return 1\n", encoding="utf-8")
       (repo / "tests").mkdir(exist_ok=True)
       (repo / "tests" / "test_audio.py").write_text("def test_medir():\n    assert True\n", encoding="utf-8")
   >>>>
   === fim ===
   ```
**NÃO FAÇA:** não mude os `== 100` do teste; não mexa em `gateway/`; não mude outra linha.
**A RESPOSTA NÃO É JSON**
