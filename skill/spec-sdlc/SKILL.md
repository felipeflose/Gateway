---
name: spec-sdlc
description: Use ao escrever QUALQUER spec ou card para a esteira SDLC do Gateway, em que modelos locais (pela fila) escrevem o código e o Claude só escreve a spec. Cobre o formato do card no Jira, o modelo da spec, o checklist anti-erro e a escada de modelos. Gatilhos: "escreve a spec", "card para a esteira", "pronto-para-ia", "sdlc", "/spec-sdlc", qualquer pedido de código novo num projeto ligado ao Gateway.
---

# Spec para a esteira SDLC (IA local)

**Regra:** o Claude escreve só a spec e o card. Todo o código nasce de modelos locais, pela fila do Gateway.
**Quando o modelo local erra, a spec está errada ou faltando coisa.** Corrija a spec, nunca o código. Cada erro novo
vira um item novo no checklist abaixo e em `~/Gateway/docs/ESTEIRA_SDLC.md`.

## Caixa de specs: só salvar a spec (10/12/2026)

O Claude não cria card nem roda comando: salva a spec (com `## Tarefas` e `### Tn — …` no molde) em
`<pasta sdlc da app>/docs/specs/esteira/<nome>.md`. A cada rodada (30 min) o worker do Gateway acha a spec nova,
quebra em cards no Jira (filhos do `jira_epic` do manifesto, labels `sdlc`, `<app>`, `pronto-para-ia`), os modelos
locais codam pela fila, testes + tech lead, merge sozinho. Mudou o texto da spec? Ela é lida de novo (cards novos).
Resultado da última leitura: `sdlc_caixa_ultima` no banco do Gateway.

## O card no Jira (molde único, 10/12/2026)
O modelo local recebe SEMPRE a skill `~/Gateway/docs/sdlc/SKILL_CODER.md` na frente do card. Ela ensina a ler as
seções abaixo, nesta ordem. **Todo card usa este molde, sem prosa solta e sem código pronto:**
```
**Arquivos:** calc.py            (só os que ele escreve; "(novo)" se não existe; arquivo PEQUENO, ele manda inteiro)
**Aceite:** `python3 -c "..."`   (o comando que prova)
**Nível:** junior | pleno | senior
**O QUE:** uma frase
**ASSINATURA:** `media(lista)` → número ou `None`
**EXEMPLOS:**
- `media([2, 4, 9])` → `5`
**CASOS-LIMITE:** lista vazia → `return None`   (ou "nenhum")
**PASSOS:**
1. ...
**NÃO FAÇA:** não mexa em `soma`
```
- Labels: `sdlc`, o nome da app e `pronto-para-ia`. Filho do épico da app (Gateway: KAN-1).
- Várias tarefas: um `.md` com `## Tarefas` e um `### T1 — título` por tarefa, cada uma no molde acima; o
  `python -m gateway.sdlc_quebrar <app> <épico> <spec.md>` cria os cards.
- **Ensaio antes de marcar `pronto-para-ia`:** mande skill + card para o 3b pela fila e rode o aceite. Se não passa,
  o defeito é do card: reescreva no molde (passo a passo mais curto, caso-limite que faltou, exemplo que faltou).
- Arquivo grande: NÃO peça para o modelo editar. Ponha a lógica num arquivo novo e pequeno; ligar no arquivo grande
  é outra tarefa de uma linha ou é da ferramenta.
- A app precisa de git e do bloco `"sdlc": {"pasta", "testes"}` no manifesto.

**NÃO FAÇA que dá para testar vai no Aceite** (10/12/2026, KAN-1514): "a função nova vai no fim do arquivo" passou
errado porque só o tech lead (um modelo) olhava. Posição, arquivo intocado, sem import, nome que não muda: escreva no
Aceite (ex.: `python3 -c "s=open('calc.py').read(); assert s.rstrip().splitlines()[-1].startswith('    return') and s.index('def media') > s.index('def dobro')"`).
O tech lead ainda confere o NÃO FAÇA item por item (Partes 81/82), mas o teste é o portão.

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
11. **Pedir o mínimo (programador preguiçoso, 11/12/2026):** a spec diz a menor solução que passa no Aceite, sem
    função, classe ou arquivo além da assinatura, e aponta a função que já existe para reaproveitar. Menos código
    é menos lugar para o modelo pequeno errar.
12. **O que fica, testado:** quando o card mexe num arquivo que já tem outras funções, o Aceite confere que elas
    continuam lá. (O 7b e o 14b apagaram `tirar_label` ao acrescentar `criar`, mesmo com o NÃO FAÇA dizendo
    "não mexa em outros métodos".) Para acrescentar, ancore o EDITAR num trecho que não muda e dê a cola pronta.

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
