# Atlas mostra o pedido na cena: visual do episódio "origem"

**Depois de:** `atlas-origem-1-dados.md`

## Causa (23/12/2026)
Com o campo `origem` (T1 da spec de dados), a cena ainda não mostra o pedido. Quando o episódio "origem" toca, o Atlas
deve ficar parado na estação do card, segurando o globo, e aparecer um selo com o pedido.

## Tarefas

### T1 — Atlas espera e selo "PEDIDO DE CARD" no episódio origem
**Arquivos:** painel-anim/src/mito/esteira/CenaEsteira.tsx, painel-anim/src/mito/testes/esteira.test.tsx
**Aceite:** `bash painel-anim/testar.sh src/mito/testes/esteira.test.tsx && grep -q 'tipo === "origem"' painel-anim/src/mito/esteira/CenaEsteira.tsx && grep -q 'PEDIDO DE CARD' painel-anim/src/mito/esteira/CenaEsteira.tsx`
**Nível:** pleno
**O QUE:** no episódio "origem", o Atlas fica parado na estação 0 com o globo nos ombros e um selo "PEDIDO DE CARD" aparece por cima da cena. Nos outros episódios, nada muda.
**ASSINATURA:** `marcha(d, tipo, q)` ganha um ramo para `tipo === "origem"`; `CenaEsteira` não muda de assinatura.
**EXEMPLOS:**
- `marcha(d, "origem", 0)` → `x` igual a `XS[0] - 80`, `andar: 0`, `carrega: true`
- quadro 40 de um episódio "origem" renderiza o texto `PEDIDO DE CARD`
- quadro de um episódio "agora" não renderiza `PEDIDO DE CARD`
**CASOS-LIMITE:** sem `d.origem`, o episódio "origem" não existe e nada muda.
**PASSOS:**
1. EDITAR `painel-anim/src/mito/esteira/CenaEsteira.tsx`, dentro de `marcha`, antes de `if (d.card.parado)`:
   ```
   <<<<
     if (d.card.parado) return { x: XS[0] - 70, andar: 0, texto: d.card.alvo, carrega: false };
   ====
     if (tipo === "origem") return { x: XS[0] - 80, andar: 0, texto: d.card.alvo, carrega: true };
     if (d.card.parado) return { x: XS[0] - 70, andar: 0, texto: d.card.alvo, carrega: false };
   >>>>
   ```
2. EDITAR `painel-anim/src/mito/esteira/CenaEsteira.tsx`, logo antes da linha que monta `selo` do episódio "fila". Trecho exato:
   ```
   <<<<
     if (ep.tipo === "fila") selo = {
   ====
     if (ep.tipo === "origem") selo = { texto: "PEDIDO DE CARD", cor: "#7c3aed", t: q - 20 };
     if (ep.tipo === "fila") selo = {
   >>>>
3. EDITAR `painel-anim/src/mito/testes/esteira.test.tsx`, depois da linha `console.log("ok - cenaEsteiraDe: origem do card vira episódio; sem origem, igual a antes");`, acrescentar:
   ```
   assert.match(quadro(CenaEsteira, { d: com, inicio: 0 }, 40), /PEDIDO DE CARD/);
   assert.ok(!quadro(CenaEsteira, { d, inicio: 0 }, 40).includes("PEDIDO DE CARD"));
   console.log("ok - CenaEsteira: episódio origem mostra o pedido; sem origem, nada muda");
   ```
**NÃO FAÇA:** não desenhe semideus nem Odisseu nesta parte (vem em outra spec). Não mude o `marcha` dos outros tipos. Não mexa em `dados.ts`.
**A RESPOSTA NÃO É JSON**

## Notas para o tech lead
- Semideus e Odisseu ainda não aparecem como personagens: só o selo. Desenhá-los é a próxima spec, depois de ver esta rodando.
