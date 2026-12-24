// Gráfico fluvial do Jano: a largura de cada braço é proporcional à quantidade.
function desenharRio(d) {
  const larg = v => Math.max(3, Math.round(120 * v / (d.cards || 1)));
  const braco = (caminho, v, cor) => `<path d="${caminho}" fill="none" stroke="${cor}" stroke-width="${larg(v)}" opacity="0.8"/>`;
  const nome = (x, y, t) => `<text x="${x}" y="${y}" fill="currentColor" font-size="14">${t}</text>`;
  const prod = d.qa ? d.feitos * d.prod / d.qa : 0;
  return `<svg viewBox="0 0 960 400" width="100%">` +
    braco("M20,200 C90,200 130,200 200,200", d.cards, "#38bdf8") +
    braco("M200,200 C300,200 320,70 440,70", d.a_fazer, "#94a3b8") +
    braco("M200,200 C280,200 320,250 420,250", d.dev + d.feitos, "#3b82f6") +
    braco("M420,250 C480,250 500,370 580,370", d.dev, "#f59e0b") +
    braco("M420,250 C500,250 540,210 640,210", d.feitos, "#6366f1") +
    braco("M640,210 C720,210 760,210 900,210", prod, "#22c55e") +
    nome(20, 120, "Épicos " + d.epicos) + nome(130, 120, "Cards " + d.cards) +
    nome(460, 75, "A fazer " + d.a_fazer) + nome(590, 375, "Em dev " + d.dev) +
    nome(600, 180, "QA " + d.qa + " entregas") + nome(780, 180, "Prod " + d.prod + " entregas") +
    nome(640, 260, "Recusadas " + d.recusadas) + `</svg>`;
}
if (typeof module !== "undefined") module.exports = desenharRio;
