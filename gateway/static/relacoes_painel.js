// 🔗 Aba "Relações": clique num agente e veja de quem ele depende e quem depende dele. Fonte: gateway/relacoes.py.
(function () {
  let escolhido = "investigador";
  const NOMES = { asclepio: "Asclépio", cerbero: "Cérbero", hestia: "Héstia", egide: "Égide", nemesis: "Nêmesis", demeter: "Deméter", socrates: "Sócrates",
    iris: "Íris", hercules: "Hércules", investigador: "Perseu", falador: "Orfeu", pilulas: "Pégaso", "obsidian-graph": "Dédalo",
    gateway: "Quíron", "mac-mini": "Talos", temis: "Têmis", metis: "Métis", artemis: "Ártemis", persefone: "Perséfone", platao: "Platão" };
  const nome = (a) => NOMES[a] || a.charAt(0).toUpperCase() + a.slice(1);

  // uma linha por vizinho, juntando os serviços
  const juntar = (linhas, lado) => [...linhas.reduce((m, r) => m.set(r[lado], [...(m.get(r[lado]) || []), r.servico]), new Map())];

  function grafo(usa, usado) {
    const alt = Math.max(usa.length, usado.length, 3) * 34 + 20, meio = alt / 2;
    const no = (x, y, id, texto) => `<g data-rel="${esc(id)}" style="cursor:pointer"><rect x="${x}" y="${y - 14}" width="240" height="28" rx="8" fill="var(--bg)" stroke="var(--accent)"/>
<text x="${x + 120}" y="${y + 4}" text-anchor="middle" font-size="12" fill="currentColor">${esc(texto)}</text></g>`;
    const coluna = (lista, x, de, ate) => lista.map(([id, servicos], i) => {
      const y = meio + (i - (lista.length - 1) / 2) * 34;
      return `<line x1="${de}" y1="${de === 260 ? y : meio}" x2="${ate}" y2="${ate === 620 ? y : meio}" stroke="var(--accent)" opacity=".45"/>` + no(x, y, id, `${nome(id)} · ${servicos.join(", ")}`);
    }).join("");
    return `<svg viewBox="0 0 880 ${alt}" style="width:100%;max-width:880px;display:block;margin:0 auto" role="img" aria-label="Relações de ${esc(nome(escolhido))}">
${coluna(usado, 20, 260, 380)}${coluna(usa, 620, 500, 620)}
<rect x="380" y="${meio - 20}" width="120" height="40" rx="10" fill="var(--accent)"/>
<text x="440" y="${meio + 5}" text-anchor="middle" font-size="14" font-weight="bold" fill="#fff">${esc(nome(escolhido))}</text></svg>`;
  }

  window.VIEW_RELACOES = async (v) => {
    const d = await api("/v1/admin/relacoes");
    const todos = [...new Set([...d.agentes, ...d.mapa.map((r) => r.para)])];
    const desenhar = () => {
      const usa = juntar(d.mapa.filter((r) => r.de === escolhido), "para");
      const usado = juntar(d.mapa.filter((r) => r.para === escolhido), "de");
      v.innerHTML = `<div class="card" style="margin-bottom:12px"><h3>🔗 Relações entre os agentes</h3>
<div class="muted small">${todos.length} agentes, ${d.mapa.length} relações. Clique num agente.</div>
<div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:8px">${todos.map((a) => `<button class="small${a === escolhido ? " primary" : ""}" data-rel="${esc(a)}">${esc(nome(a))}</button>`).join("")}</div></div>
<div class="card"><div class="muted small" style="display:flex;justify-content:space-between"><span>Depende de ${esc(nome(escolhido))} (${usado.length})</span><span>${esc(nome(escolhido))} depende de (${usa.length})</span></div>${grafo(usa, usado)}</div>`;
      v.querySelectorAll("[data-rel]").forEach((el) => el.addEventListener("click", () => { escolhido = el.dataset.rel; desenhar(); }));
    };
    desenhar();
  };
})();
