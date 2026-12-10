---
name: spec-sdlc
description: Use ao escrever QUALQUER spec ou card para a esteira SDLC do Gateway, em que modelos locais (pela fila) escrevem o código e o Claude só escreve a spec. Cobre o formato do card no Jira, o modelo da spec, o checklist anti-erro e a escada de modelos. Gatilhos: "escreve a spec", "card para a esteira", "pronto-para-ia", "sdlc", "/spec-sdlc", qualquer pedido de código novo num projeto ligado ao Gateway.
---

# Spec para a esteira SDLC (IA local)

**Regra:** o Claude escreve só a spec e o card. Todo o código nasce de modelos locais, pela fila do Gateway.
**Quando o modelo local erra, a spec está errada ou faltando coisa.** Corrija a spec, nunca o código. Cada erro novo
vira um item novo no checklist abaixo e em `~/Gateway/docs/ESTEIRA_SDLC.md`.

## O card no Jira
- Filho do épico da app (Gateway: KAN-1). Labels: `sdlc`, o nome da app e `pronto-para-ia` (esta só quando a spec
  passa no checklist).
- A descrição tem os campos `spec:` (caminho `docs/specs/KAN-xxx.md` no repo da app), `aceite:` (comando que prova
  que ficou pronto), `arquivos:` (só estes podem mudar) e, se quiser, `modelos:` (a escada própria do card).
- A app precisa de git e do bloco `"sdlc": {"pasta", "testes"}` no manifesto.

## O modelo da spec (`docs/specs/KAN-xxx.md`)
```
# KAN-xxx — título
## Objetivo            (1-3 linhas: o porquê)
## Arquivos            (novos de preferência; arquivo grande só com EDITAR)
## Cabeçalho           (imports prontos para copiar)
## Funções             (assinatura exata, tipos, retorno; passo a passo dos laços)
## Bordas              (\n no fim, None, vazio, erro: o que fazer em cada um)
## Não pode            (os.system, git checkout, escrever fora do worktree, engolir exceção, ollama direto)
## Teste               (arquivo de teste COMPLETO; o coder não escreve teste)
## Aceite              (o comando exato)
```

## Checklist anti-erro (cada item nasceu de um erro real, 09/12/2026)
1. **Teste pronto e completo**, um teste por comportamento, inclusive a linha de comando. (O modelo escreveu um teste
   que não testava nada.)
2. **Assinaturas exatas** das funções que ele usa. (Chamou `preparar` com 3 argumentos.)
3. **Imports prontos.** (Esqueceu `Path`.)
4. **Laços só com `for`**, com o passo a passo escrito. (Um `while` travou os testes 3 vezes.)
5. **Bordas explícitas.** (Sobrou um `\n`.)
6. **Formato exato da entrada externa:** cabeçalhos HTTP, chaves do JSON, caminho ou texto. (Faltou `Content-Type`;
   passou o caminho no lugar do texto.)
7. **Regex escrita na spec**, com o caso que não pode cortar. (`---` no meio cortou a parte.)
8. **O que não pode**, escrito. (Fez `git checkout` na pasta de produção.)
9. **Arquivo grande só com EDITAR** (trecho exato `<<<< ==== >>>>`). Arquivo novo e pequeno sempre que der.
10. **Nunca aplicar em produção:** a esteira trabalha num worktree em `~/.sdlc`; só o botão "aplicar" faz o merge.

## Escada de modelos
Não existe "o modelo da esteira". O card começa no menor e só sobe quando falha (2 voltas por degrau):
`qwen2.5-coder:1.5b` → `3b` → `7b` → `phi4:14b` → `qwen2.5-coder:14b`. A fila baixa sob demanda.
Quanto melhor a spec, mais baixo o degrau que passa. O revisor é sempre de outra família.

## Rodar uma parte
```
.venv/bin/python -m gateway.sdlc_parte <spec.md> <N> <worktree> --modelos ... --voltas 2 \
  --testes tests/x.py --arquivos a.py b.py [--grandes main.py]
```
Saída: `{"ok", "modelo", "volta"}`. Se falhar, leia o erro, ache o furo da spec, corrija a spec e rode de novo.
