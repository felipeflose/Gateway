# A leva segue o turno (24/12/2026)

**Depois de:** `turnos-1-regra.md`

Felipe (24/12/2026): de dia, 1 card por janela, o que o Zeus escolher; de noite, roda tudo. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — A leva segue o turno
**Arquivos:** gateway/leva.py, tests/test_leva.py (vem do git; não escreva)
**Aceite:** `test -f gateway/turnos.py && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_leva.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/turnos-2-leva-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_leva.py']).returncode or (subprocess.run(['git','hash-object','tests/test_leva.py'],capture_output=True,text=True).stdout.strip()!='bed8a4f3be05a52a60c137c3543a9b8853d0958e'))"`
**Nível:** pleno
**O QUE:** `embarcar` e `fechou` não limitam nada de noite; de dia a leva tem no máximo `turnos.CARDS_DE_DIA` cards.
**ASSINATURA:** `embarcar(cards, agora=None)` e `fechou(agora=None)` não mudam.
**EXEMPLOS:**
- de noite, `embarcar(cards)` → `cards`; `fechou()` → `False`
- de dia, o Zeus diz 4 → vai só 1
**CASOS-LIMITE:** nenhum
**PASSOS:**
1. Na linha `from . import audit, db, limentino`, acrescente `turnos`: `from . import audit, db, limentino, turnos`.
2. Em `fechou`, troque este trecho exato:
```
    if not saiu or agora - saiu > AGENDA_MORTA_S:
        return False
```
3. por este:
```
    if not saiu or agora - saiu > AGENDA_MORTA_S or not turnos.de_dia(agora):
        return False
```
4. Em `embarcar`, troque este trecho exato:
```
    if not saiu or agora - saiu > AGENDA_MORTA_S:
        return cards
```
5. por este:
```
    if not saiu or agora - saiu > AGENDA_MORTA_S or not turnos.de_dia(agora):
        return cards
```
6. Em `embarcar`, troque este trecho exato:
```
        quantos = max(0, min(dito["quantos"], len(cards), MAXIMO))
```
7. por este:
```
        quantos = max(0, min(dito["quantos"], len(cards), MAXIMO, turnos.CARDS_DE_DIA))
```
**NÃO FAÇA:** não mude `PROMPT`, `_perguntar` nem `segundos`.
