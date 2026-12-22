# Ligar o freio do card adiado na rodada da esteira (22/12/2026)

**Espera:** só vai para a caixa (`docs/specs/esteira/`) depois que a T1 de `adiado-freio.md` for aplicada, isto é,
quando `gateway/sdlc_adiado.py` existir no main. Antes disso o Aceite para no `import`.
Depois desta, vai para a caixa `revisor-sem-fila.md` (também na espera).

Medido em 22/12/2026: o KAN-2373 ficou em laço `infra_adiada` por um dia (191 comentários, 60 s entre voltas) e
nenhum outro card andou. Com `sdlc_adiado` pronto, a rodada (`_rodada` em `gateway/sdlc_agente.py`) passa a:
pular o card em pausa (o próximo da fila roda), comentar no Jira só no primeiro adiamento e apagar o freio quando o
card termina de outro jeito.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON: são blocos `=== EDITAR caminho ===`.

## Tarefas

### T1 — a rodada respeita o freio do card adiado
**Arquivos:** gateway/sdlc_agente.py, tests/test_sdlc_adiado_ligar.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_sdlc_adiado_ligar.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/adiado-freio-ligar-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_sdlc_adiado_ligar.py','tests/test_sdlc_adiado.py','tests/test_sdlc_agente.py','tests/test_sdlc_estrutura.py']).returncode or (subprocess.run(['git','hash-object','tests/test_sdlc_adiado_ligar.py'],capture_output=True,text=True).stdout.strip()!='c97b6a4054f9ffd55fe0bdf883511e627ffc68a5'))"`
**Nível:** junior
**O QUE:** Quatro trocas exatas em `gateway/sdlc_agente.py` (arquivo grande: só EDITAR), usando `sdlc_adiado.pode_rodar`, `sdlc_adiado.adiar` e `sdlc_adiado.limpar`, que já existem.
**ASSINATURA:** nenhuma função nova; `_rodada(jira, cards=None)` continua igual por fora.
**EXEMPLOS:**
- card adiado agora (`infra_adiada`) → um comentário no Jira; rodada seguinte, dentro da pausa → `_rodada` devolve `None` e não comenta
- cards `KAN-9` (em pausa) e `KAN-8` → roda o `KAN-8`
- segundo `infra_adiada` do mesmo card → não comenta de novo
- card que termina `falhou` → `"KAN-9"` sai de `sdlc_adiados`
**CASOS-LIMITE:** nenhum além dos exemplos.
**PASSOS:** responda com estes quatro blocos `=== EDITAR ===` (um para cada troca), iguais, e nada depois do último `=== fim ===`:

```
=== EDITAR gateway/sdlc_agente.py ===
<<<<
from . import db, audit, registry, sdlc, sdlc_laco, sdlc_parte, sdlc_agora, sdlc_caixa, sdlc_validar, sdlc_seguranca
====
from . import db, audit, registry, sdlc, sdlc_laco, sdlc_parte, sdlc_agora, sdlc_caixa, sdlc_validar, sdlc_seguranca, sdlc_adiado
>>>>
=== fim ===
=== EDITAR gateway/sdlc_agente.py ===
<<<<
    for c in prontos:
        try:
====
    for c in prontos:
        if not sdlc_adiado.pode_rodar(c["key"]):
            continue
        try:
>>>>
=== fim ===
=== EDITAR gateway/sdlc_agente.py ===
<<<<
          "iris_prioridade": bool(card.get("iris_prioridade"))}
====
          "iris_prioridade": bool(card.get("iris_prioridade"))}
    if ex["status"] != "infra_adiada":
        sdlc_adiado.limpar(key)
>>>>
=== fim ===
=== EDITAR gateway/sdlc_agente.py ===
<<<<
        jira.comentar(key, f"Esteira: adiado por infraestrutura (mantendo `pronto-para-ia`): {ex['motivo']}")
====
        if sdlc_adiado.adiar(key) == 1:
            jira.comentar(key, f"Esteira: adiado por infraestrutura (mantendo `pronto-para-ia`): {ex['motivo']}")
>>>>
=== fim ===
```
**NÃO FAÇA:** não mande o arquivo inteiro; não mude outra linha de `sdlc_agente.py`; não use `while`; não mexa em `gateway/sdlc_adiado.py`; não escreva o arquivo de teste.
