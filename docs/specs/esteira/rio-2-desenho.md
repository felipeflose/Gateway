# Rio do Jano: desenho

## Causa (24/12/2026)
Felipe pediu na aba do Jano um gráfico fluvial: o rio dos épicos, cards, dev, QA e prod, com todos os braços.

## Tarefas

### T1 — Rio do Jano: desenho
**Arquivos:** gateway/static/rio.js (novo), tests/test_rio_desenho.py (novo, vem do git; não escreva)
**Aceite:** `git cat-file -p refs/sdlc/rio-desenho-teste > tests/test_rio_desenho.py && .venv/bin/python -m pytest -q tests/test_rio_desenho.py && test "$(git hash-object tests/test_rio_desenho.py)" = "c56060114097ec4475ae033c0c44965d3a059e92"`
**Nível:** pleno
**O QUE:** função que devolve o SVG do rio, da nascente (épicos) até a prod.
**ASSINATURA:** `desenharRio(d)` → string SVG. `d` = `{epicos, cards, a_fazer, dev, feitos, qa, prod, recusadas}`.
**EXEMPLOS:**
- `desenharRio(d)` começa com `<svg` e termina com `</svg>` (sem espaço nem quebra de linha antes ou depois)
**CASOS-LIMITE:** tudo zero → sem `NaN`.
**PASSOS:**
1. `const larg = v => Math.max(3, Math.round(120 * v / (d.cards || 1)));`
2. `const braco = (caminho, w, cor) => `<path d="${caminho}" fill="none" stroke="${cor}" stroke-width="${w}" stroke-linecap="round" opacity="0.75"/>`;` (use crases).
3. `const nome = (x, y, t) => `<text x="${x}" y="${y}" fill="currentColor" font-size="14">${t}</text>`;`
4. `const prod = d.qa ? d.feitos * d.prod / d.qa : 0;`
5. Exatamente 6 braços, nesta ordem (nenhum outro `<path>`):
   - `braco("M20,200 C90,200 130,200 200,200", larg(d.cards), "#38bdf8")`
   - `braco("M200,200 C300,200 320,70 440,70", larg(d.a_fazer), "#94a3b8")`
   - `braco("M200,200 C280,200 320,250 420,250", larg(d.dev + d.feitos), "#3b82f6")`
   - `braco("M420,250 C480,250 500,370 580,370", larg(d.dev), "#f59e0b")`
   - `braco("M420,250 C500,250 540,210 640,210", larg(d.feitos), "#6366f1")`
   - `braco("M640,210 C720,210 760,210 900,210", larg(prod), "#22c55e")`
6. Textos, com `nome`: `(20,120, "Épicos " + d.epicos)`, `(130,120, "Cards " + d.cards)`, `(500,75, "A fazer " + d.a_fazer)`, `(590,375, "Em dev " + d.dev)`, `(600,130, "QA " + d.qa + " entregas")`, `(780,130, "Prod " + d.prod + " entregas")`, `(640,300, "Recusadas " + d.recusadas)`.
7. Devolva `<svg viewBox="0 0 960 400" width="100%">` + os 6 braços + os 7 textos + `</svg>`.
8. Última linha do arquivo: `if (typeof module !== "undefined") module.exports = desenharRio;`
**NÃO FAÇA:** não use biblioteca; não use `document` nem `window`.
