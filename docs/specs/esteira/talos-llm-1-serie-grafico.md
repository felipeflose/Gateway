# Talos: chamadas de LLM e erros no 2º gráfico (29/12/2026)

Felipe (29/12/2026): no 2º gráfico da aba Talos, mostrar a quantidade de chamadas de LLM e a de erros. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — Série de chamadas e erros por hora
**Arquivos:** gateway/talos_llm.py (novo), tests/test_talos_llm.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/talos_llm.py && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_talos_llm.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/talos-llm-serie-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_talos_llm.py']).returncode or (subprocess.run(['git','hash-object','tests/test_talos_llm.py'],capture_output=True,text=True).stdout.strip()!='07529cde0f9fbd86fe24d49bf21b3b1251718e0d'))"`
**Nível:** junior
**O QUE:** Arquivo novo que conta, por hora nas últimas 24 h, as chamadas de LLM da fila e quantas falharam.
**ASSINATURA:** `llm_24h(agora: float) -> list[dict]` com 24 itens `{"ts": float, "hora": float, "llm": int, "erros": int}`, do mais antigo ao atual.
**EXEMPLOS:**
- numa hora com 2 `completed`, 1 `failed` e 1 `cancelled` → `llm` = 3, `erros` = 1
**CASOS-LIMITE:** hora sem chamada → `llm` 0 e `erros` 0; `queued` e `cancelled` não contam; linha de mais de 24 h não conta.
**PASSOS:**
1. Comece o arquivo com:
```
"""Chamadas de LLM e erros por hora, para o gráfico do Talos."""
from . import db
```
2. `hora_fim = int(agora // 3600) * 3600` e `horas = [hora_fim - i * 3600 for i in range(23, -1, -1)]`.
3. Um balde por hora: `{"ts": min(agora, float(h + 1800)), "hora": float(h), "llm": 0, "erros": 0}`.
4. Leia com `db.query("SELECT status, created_at FROM ai_tasks WHERE created_at>=? AND status IN ('completed','failed')", (float(horas[0]),))`; cada linha é um dict.
5. Com `for`: `h = int(r["created_at"] // 3600) * 3600`; se `h` está nos baldes, some 1 em `llm` e, se `status == "failed"`, 1 em `erros`.
6. Devolva os baldes na ordem de `horas`.
**NÃO FAÇA:** não crie tabela, classe nem outra função; não mexa em outro arquivo.

### T2 — Desenhar no 2º gráfico
**Arquivos:** gateway/static/talos_painel.js, tests/test_talos_llm_grafico.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_talos_llm_grafico.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/talos-llm-grafico-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_talos_llm_grafico.py','tests/test_talos_grafico_cards.py']).returncode or (subprocess.run(['git','hash-object','tests/test_talos_llm_grafico.py'],capture_output=True,text=True).stdout.strip()!='f5a49e916d16591f94da30ceb4fdd0edf34fdcb5'))"`
**Nível:** pleno
**O QUE:** O gráfico de temperatura (função `svgTempCards`, chamada por `grafico`) ganha as linhas "Chamadas LLM" e "Erros", lidas de `d.llm_24h`.
**ASSINATURA:** `svgTempCards(Q, C, mxT, entrarC, sairC, LL)`
**EXEMPLOS:**
- `llm_24h` com somas 140 e 9 → legenda `Chamadas LLM (140)` e `Erros (9)`
**CASOS-LIMITE:** sem `d.llm_24h` → legenda com 0 e o gráfico continua.
**PASSOS:**
1. Troque este trecho exato:
```
VERDE = "#16a34a", ROXO = "#9333ea";
```
por este:
```
VERDE = "#16a34a", ROXO = "#9333ea", CIANO = "#0891b2", VERMELHO = "#dc2626";
```
2. Troque este trecho exato:
```
  function svgTempCards(Q, C, mxT, entrarC, sairC) {
```
por este:
```
  function svgTempCards(Q, C, mxT, entrarC, sairC, LL) {
```
3. Troque este trecho exato:
```
      return `<polyline fill="none" stroke="${cor}" stroke-width="2.2" points="${pts}"/>${bolinhas}`;
    };
```
por este:
```
      return `<polyline fill="none" stroke="${cor}" stroke-width="2.2" points="${pts}"/>${bolinhas}`;
    };
    const mxL = Math.max(4, ...LL.map((l) => l.llm || 0));
    const llmSerie = (campo, cor, rot) => {
      if (!LL.length) return "";
      const yL = (v) => (PT + UH - (v / mxL) * UH).toFixed(1);
      const pts = LL.map((l) => `${x(l.ts)},${yL(l[campo] || 0)}`).join(" ");
      const bolinhas = LL.filter((l) => l[campo] > 0).map((l) =>
        `<circle cx="${x(l.ts)}" cy="${yL(l[campo])}" r="3" fill="${cor}"><title>${esc(`${dt(l.hora)} · ${l[campo]} ${rot}`)}</title></circle>`).join("");
      return `<polyline fill="none" stroke="${cor}" stroke-width="1.6" points="${pts}"/>${bolinhas}`;
    };
```
4. Troque este trecho exato:
```
${cardSerie("agy", ROXO, "agy")}
</svg>
```
por este:
```
${cardSerie("agy", ROXO, "agy")}
${llmSerie("llm", CIANO, "chamada(s) de LLM")}
${llmSerie("erros", VERMELHO, "erro(s)")}
</svg>
```
5. Troque este trecho exato:
```
direita: 0 a ${mxC} cards concluídos/h</div>`;
```
por este:
```
direita: 0 a ${mxC} cards concluídos/h · chamadas e erros: escala própria, 0 a ${mxL}/h</div>`;
```
6. Troque este trecho exato:
```
    const totAgy = C.reduce((s, c) => s + (c.agy || 0), 0);
```
por este:
```
    const totAgy = C.reduce((s, c) => s + (c.agy || 0), 0);
    const LL = Array.isArray(d.llm_24h) ? d.llm_24h : [];
    const totLlm = LL.reduce((s, l) => s + (l.llm || 0), 0);
    const totErros = LL.reduce((s, l) => s + (l.erros || 0), 0);
```
7. Troque este trecho exato:
```
Cards agy (${totAgy}) · tracejados
```
por este:
```
Cards agy (${totAgy}) &nbsp; <span style="color:${CIANO}">━</span> Chamadas LLM (${totLlm}) &nbsp; <span style="color:${VERMELHO}">━</span> Erros (${totErros}) · tracejados
```
8. Troque este trecho exato:
```
svgTempCards(Q, C, Math.max(100, ...Q.map((l) => l.temp_c)), entrarC, sairC)}
```
por este:
```
svgTempCards(Q, C, Math.max(100, ...Q.map((l) => l.temp_c)), entrarC, sairC, LL)}
```
**NÃO FAÇA:** não mexa no primeiro gráfico (função `svg`) nem nas linhas de temperatura e de cards.
