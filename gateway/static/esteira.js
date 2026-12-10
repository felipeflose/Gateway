(function () {
  const ETAPAS = [["card", "Card", "📋"], ["coder", "Coder", "🤖"], ["testes", "Testes", "🧪"], ["tech_lead", "Tech lead", "🧑‍✈️"], ["pronto", "Pronto", "✅"]];
  const FRASE = { card: "pegou a demanda", coder: "escrevendo o código", testes: "rodando os testes", tech_lead: "tech lead revisando", pronto: "entregue", falhou: "falhou" };
  const ESTILOS = [["metro", "Metrô"], ["fabrica", "Fábrica"], ["mini", "Mini"], ["escritorio", "Escritório"], ["kanban", "Kanban"]];
  const MESAS = [["gestor", "Gestor", "🧭"], ["junior", "Júnior", "🐣"], ["pleno", "Pleno", "🧑‍💻"], ["lider", "Tech lead", "🧑‍✈️"]];
  const COLUNAS = ["A fazer", "Coder", "Testes", "Tech lead", "Concluído"];
  const W = 900, X0 = 90, PASSO = 180, Y = 95;
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const hora = t => new Date(t * 1000).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit", second: "2-digit" });

  const CSS = `
.est-topo{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px}
.est-titulo{font-size:16px;font-weight:600}
.est-svg{width:100%;height:auto;display:block}
.est-trem{transition:transform 1.2s ease-in-out}
.est-pulso{animation:estPulso 1.4s ease-out infinite;transform-box:fill-box;transform-origin:center}
@keyframes estPulso{from{transform:scale(1);opacity:.7}to{transform:scale(2.2);opacity:0}}
.est-correia{stroke-dasharray:14 10}
.est-correia.on{animation:estCorreia .6s linear infinite}
@keyframes estCorreia{to{stroke-dashoffset:-24}}
.est-robo.on{animation:estRobo .5s ease-in-out infinite alternate;transform-box:fill-box;transform-origin:center bottom}
@keyframes estRobo{from{transform:rotate(-8deg)}to{transform:rotate(8deg)}}
.est-feed{font-size:12px;margin-top:6px;max-height:140px;overflow:auto}
.est-feed div{border-top:1px solid var(--line);padding:3px 0}
.est-balao{animation:estBalao 1.2s ease-in-out infinite alternate}
@keyframes estBalao{from{opacity:.55}to{opacity:1}}`;

  function posicao(a) {
    if (!a) return 0;
    if (a.etapa === "falhou") return 2;
    return Math.max(0, ETAPAS.findIndex(e => e[0] === a.etapa));
  }

  function cor(i, pos, a) {
    if (!a) return "var(--muted)";
    if (a.etapa === "falhou" && i === pos) return "var(--bad)";
    if (i < pos || a.etapa === "pronto") return "var(--ok)";
    if (i === pos) return "var(--warn)";
    return "var(--muted)";
  }

  function mesa(a) {
    if (!a || a.etapa === "card") return 0;
    if (a.etapa === "tech_lead" || /14b|32b|70b/.test(a.modelo || "")) return 3;
    if (/7b|8b|9b/.test(a.modelo || "")) return 2;
    return 1;
  }

  function desenhar(estilo, a, ativo, dados) {
    const pos = posicao(a), x = i => X0 + i * PASSO;
    let fundo = "", trem = "", mover = "";
    if (estilo === "metro") {
      fundo += `<line x1="${x(0)}" y1="${Y}" x2="${x(4)}" y2="${Y}" stroke="var(--line)" stroke-width="10" stroke-linecap="round"/>`;
      fundo += `<line x1="${x(0)}" y1="${Y}" x2="${x(pos)}" y2="${Y}" stroke="var(--accent)" stroke-width="10" stroke-linecap="round"/>`;
      if (a && a.volta > 1) fundo += `<path d="M${x(2)} ${Y + 18} Q${(x(1) + x(2)) / 2} ${Y + 60} ${x(1)} ${Y + 18}" fill="none" stroke="var(--bad)" stroke-width="2" stroke-dasharray="5 5"/>`;
      ETAPAS.forEach((e, i) => {
        if (i === pos && ativo) fundo += `<circle class="est-pulso" cx="${x(i)}" cy="${Y}" r="16" fill="${cor(i, pos, a)}"/>`;
        fundo += `<circle cx="${x(i)}" cy="${Y}" r="16" fill="var(--card)" stroke="${cor(i, pos, a)}" stroke-width="5"/>`;
        fundo += `<text x="${x(i)}" y="${Y + 45}" text-anchor="middle" font-size="13" fill="var(--fg)">${e[1]}</text>`;
        if (i === pos && a && a.modelo) fundo += `<text x="${x(i)}" y="${Y + 63}" text-anchor="middle" font-size="11" fill="var(--muted)">${esc(a.modelo)}</text>`;
      });
      trem = `<rect width="120" height="34" rx="10" fill="var(--accent)"/><text x="60" y="22" text-anchor="middle" font-size="12" fill="#fff">${esc(a ? a.alvo : "parada")}</text>`;
      mover = `translate(${x(pos) - 60}px,${Y - 62}px)`;
    } else if (estilo === "fabrica") {
      fundo += `<rect x="${x(0) - 50}" y="${Y + 10}" width="${x(4) - x(0) + 100}" height="22" rx="11" fill="var(--chip)"/>`;
      fundo += `<line class="est-correia${ativo ? " on" : ""}" x1="${x(0) - 40}" y1="${Y + 21}" x2="${x(4) + 40}" y2="${Y + 21}" stroke="var(--muted)" stroke-width="4"/>`;
      ETAPAS.forEach((e, i) => {
        fundo += `<text class="est-robo${i === pos && ativo ? " on" : ""}" x="${x(i)}" y="${Y - 30}" text-anchor="middle" font-size="30">${e[2]}</text>`;
        fundo += `<text x="${x(i)}" y="${Y + 55}" text-anchor="middle" font-size="13" fill="${cor(i, pos, a)}">${e[1]}</text>`;
        if (i === pos && a && a.modelo) fundo += `<text x="${x(i)}" y="${Y + 72}" text-anchor="middle" font-size="11" fill="var(--muted)">${esc(a.modelo)}</text>`;
      });
      trem = `<text x="18" y="26" text-anchor="middle" font-size="28">📦</text>`;
      mover = `translate(${x(pos) - 18}px,${Y - 18}px)`;
    } else if (estilo === "escritorio") {
      const m = mesa(a), passos = (dados && dados.passos) || [];
      MESAS.forEach((e, i) => {
        const ultimo = passos.slice().reverse().find(p => mesa(p) === i && p.modelo);
        const aqui = i === m && ativo;
        fundo += `<rect x="${x(i) - 70}" y="${Y + 10}" width="140" height="16" rx="4" fill="var(--chip)" stroke="var(--line)"/>`;
        fundo += `<text class="est-robo${aqui ? " on" : ""}" x="${x(i)}" y="${Y + 2}" text-anchor="middle" font-size="34">${e[2]}</text>`;
        fundo += `<text x="${x(i)}" y="${Y + 46}" text-anchor="middle" font-size="13" fill="${aqui ? "var(--warn)" : "var(--fg)"}">${e[1]}</text>`;
        fundo += `<text x="${x(i)}" y="${Y + 63}" text-anchor="middle" font-size="11" fill="var(--muted)">${esc(i === 0 ? "phi4:14b" : ultimo ? ultimo.modelo : "—")}</text>`;
        if (aqui) fundo += `<g class="est-balao"><rect x="${x(i) - 88}" y="${Y - 82}" width="176" height="26" rx="13" fill="var(--card)" stroke="var(--warn)"/><text x="${x(i)}" y="${Y - 64}" text-anchor="middle" font-size="12" fill="var(--fg)">${esc((FRASE[a.etapa] || a.etapa) + (a.volta ? " · volta " + a.volta : ""))}</text></g>`;
      });
      const fim = a && a.etapa === "pronto", erro = a && a.etapa === "falhou";
      fundo += `<text x="${x(4)}" y="${Y + 2}" text-anchor="middle" font-size="34">${erro ? "❌" : "🗄️"}</text><text x="${x(4)}" y="${Y + 46}" text-anchor="middle" font-size="13" fill="${fim ? "var(--ok)" : erro ? "var(--bad)" : "var(--fg)"}">Concluído</text>`;
      trem = `<rect width="90" height="22" rx="5" fill="var(--accent)"/><text x="45" y="15" text-anchor="middle" font-size="11" fill="#fff">📄 ${esc(a ? a.alvo : "—")}</text>`;
      mover = `translate(${(fim ? x(4) : x(m)) - 45}px,${Y + 14}px)`;
    } else if (estilo === "kanban") {
      const col = !a ? 0 : a.etapa === "pronto" ? 4 : a.etapa === "falhou" ? 0 : Math.min(3, Math.max(1, pos));
      const ex = ((dados && dados.execucoes) || []).slice(-4).reverse();
      const fila = (((dados && dados.ultima_rodada) || {}).demandas || []).filter(d => d.situacao === "na fila").slice(0, 3);
      COLUNAS.forEach((n, i) => {
        fundo += `<rect x="${x(i) - 82}" y="8" width="164" height="156" rx="8" fill="var(--chip)"/><text x="${x(i)}" y="26" text-anchor="middle" font-size="12" fill="var(--muted)">${n}</text>`;
      });
      fila.forEach((d, k) => { fundo += `<rect x="${x(0) - 74}" y="${70 + k * 28}" width="148" height="22" rx="5" fill="var(--card)" stroke="var(--line)"/><text x="${x(0)}" y="${85 + k * 28}" text-anchor="middle" font-size="11" fill="var(--fg)">${esc(d.key)}</text>`; });
      ex.filter(e => e.status === "aplicado" || e.status === "aprovado").slice(0, 3).forEach((e, k) => { fundo += `<rect x="${x(4) - 74}" y="${70 + k * 28}" width="148" height="22" rx="5" fill="var(--card)" stroke="var(--ok)"/><text x="${x(4)}" y="${85 + k * 28}" text-anchor="middle" font-size="11" fill="var(--ok)">✓ ${esc(e.key)}</text>`; });
      trem = `<rect width="148" height="24" rx="5" fill="${a && a.etapa === "falhou" ? "var(--bad)" : "var(--accent)"}"/><text x="74" y="16" text-anchor="middle" font-size="11" fill="#fff">${esc(a ? a.alvo + (a.modelo ? " · " + a.modelo.split(":")[1] : "") : "—")}</text>`;
      mover = `translate(${x(col) - 74}px,38px)`;
    } else {
      ETAPAS.forEach((e, i) => {
        if (i < 4) fundo += `<line x1="${x(i) + 14}" y1="${Y}" x2="${x(i + 1) - 14}" y2="${Y}" stroke="${i < pos ? "var(--ok)" : "var(--line)"}" stroke-width="3"/>`;
        if (i === pos && ativo) fundo += `<circle class="est-pulso" cx="${x(i)}" cy="${Y}" r="12" fill="${cor(i, pos, a)}"/>`;
        fundo += `<circle cx="${x(i)}" cy="${Y}" r="12" fill="${cor(i, pos, a)}"/>`;
        fundo += `<text x="${x(i)}" y="${Y + 32}" text-anchor="middle" font-size="12" fill="var(--muted)">${e[1]}</text>`;
        if (i === pos && a && a.modelo) fundo += `<text x="${x(i)}" y="${Y + 50}" text-anchor="middle" font-size="11" fill="var(--fg)">${esc(a.modelo)}</text>`;
      });
    }
    return cenario(estilo, dados, { fundo, trem, mover });
  }

  function mount(el, opts) {
    if (!document.getElementById("est-css")) {
      const st = document.createElement("style"); st.id = "est-css"; st.textContent = CSS; document.head.appendChild(st);
    }
    let estilo = localStorage.getItem("est_estilo") || "metro", ultimo = "", dados = null;
    el.innerHTML = `<div class="est-topo"><div><div class="est-titulo"></div><div class="muted small est-sub"></div></div>
<label class="muted small">Estilo da animação <select class="est-estilo">${ESTILOS.map(([k, n]) => `<option value="${k}"${k === estilo ? " selected" : ""}>${n}</option>`).join("")}</select></label></div>
<svg class="est-svg" viewBox="0 0 ${W} 170"><g class="est-fundo"></g><g class="est-trem"></g></svg><div class="est-feed"></div>`;
    const q = c => el.querySelector(c);
    q(".est-estilo").onchange = e => { estilo = e.target.value; localStorage.setItem("est_estilo", estilo); ultimo = ""; atualizar(); };

    function atualizar() {
      const a = dados && dados.agora, agora = Date.now() / 1000;
      const ativo = !!a && !["pronto", "falhou"].includes(a.etapa) && agora - a.quando < 900;
      q(".est-titulo").textContent = a ? `${a.app} · ${a.alvo} · spec ${a.spec}` : "Esteira parada: esperando demanda";
      q(".est-sub").textContent = a ? `${a.modelo || "—"} · volta ${a.volta || 0} · ${FRASE[a.etapa] || a.etapa} há ${Math.max(0, Math.round(agora - a.quando))}s${a.nota ? " · " + a.nota : ""}` : "";
      const chave = [estilo, posicao(a), a && a.etapa, a && a.volta, a && a.alvo, a && a.modelo, ativo, ((dados && dados.execucoes) || []).length].join("|");
      if (chave !== ultimo) {
        ultimo = chave;
        const r = desenhar(estilo, a, ativo, dados);
        q(".est-fundo").innerHTML = r.fundo;
        const t = q(".est-trem"); t.innerHTML = r.trem; t.style.transform = r.mover; t.style.transitionDuration = r.duracao + "s";
      }
      q(".est-feed").innerHTML = ((dados && dados.passos) || []).slice(-8).reverse().map(p =>
        `<div><span class="muted">${hora(p.quando)}</span> <b>${esc(p.app)}</b> · ${esc(p.alvo)} · ${esc(p.modelo || "")} ${esc(FRASE[p.etapa] || p.etapa)}${p.volta ? " (volta " + p.volta + ")" : ""} ${p.porque ? `— <span class="muted">${esc(p.porque)}</span>` : ""}</div>`).join("") || '<div class="muted">nada ainda</div>';
    }

    async function buscar() {
      try { dados = await opts.api("/v1/admin/sdlc"); } catch (e) { dados = null; }
      atualizar();
    }
    buscar();
    const id = setInterval(() => { if (!el.isConnected) return clearInterval(id); if (!document.hidden) buscar(); }, 2000);
    return () => clearInterval(id);
  }

  window.EsteiraAoVivo = { mount, desenhar, posicao, mesa, ETAPAS, ESTILOS };
  function clima(nota) {
    if (nota === null || nota === undefined) return { icone: "🌫️", cor: "var(--muted)", frase: "sem dados ainda" };
    if (nota >= 8) return { icone: "☀️", cor: "var(--ok)", frase: "céu limpo" };
    if (nota >= 6) return { icone: "🌤️", cor: "var(--warn)", frase: "algumas nuvens" };
    if (nota >= 4) return { icone: "🌧️", cor: "var(--warn)", frase: "chovendo falha" };
    return { icone: "⛈️", cor: "var(--bad)", frase: "tempestade: olhe o pior KPI" };
  }

  function humor(nota) {
    if (nota === null || nota === undefined) return "😶";
    if (nota >= 8) return "😄";
    if (nota >= 6) return "🙂";
    if (nota >= 4) return "😐";
    return "😟";
  }

  function ritmo(pct) {
    if (pct === null || pct === undefined) return 3;
    return 1 + (100 - pct) / 25;
  }

  Object.assign(window.EsteiraAoVivo, { clima, humor, ritmo });
  function cenario(estilo, dados, r) {
    const x = i => X0 + i * PASSO;
    const m = (dados && dados.metricas) || {};
    const nt = m.nota || {};
    const itens = nt.itens || [];
    const item = nome => (itens.find(i => i.nome === nome) || {}).valor;
    let extra = "";
    const c = clima(nt.valor);
    extra += `<text class="est-clima" x="${W - 30}" y="30" text-anchor="end" font-size="26">${c.icone}</text><title>${c.frase}</title>`;
    if (estilo === "escritorio") {
      for (let i = 0; i < 4; i++) {
        extra += `<text class="est-humor" x="${x(i) + 26}" y="${Y - 22}" font-size="18">${humor(nt.valor)}</text>`;
      }
      if (item("codigo_do_modelo") !== undefined && item("codigo_do_modelo") !== null) {
        extra += `<text x="${x(4)}" y="${Y - 40}" text-anchor="middle" font-size="16">${"💰".repeat(Math.round(item("codigo_do_modelo") / 20))}</text>`;
      }
    }
    if (estilo === "fabrica") {
      const n = Math.min(5, (m.falhas_modelo || 0) + (m.falhas_claude || 0));
      if (n > 0) {
        extra += `<text x="${x(2)}" y="${Y + 90}" text-anchor="middle" font-size="16">${"🗑️".repeat(n)}</text>`;
      }
    }
    return Object.assign({}, r, { fundo: r.fundo + extra, duracao: ritmo(item("primeira_volta")) });
  }
  Object.assign(window.EsteiraAoVivo, { cenario });
})();
