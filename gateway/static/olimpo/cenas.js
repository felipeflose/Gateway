// Moldura comum das cenas: rodapé com o HUD de números e o botão Registros, e as cenas da Fila e das Apps.
(function () {
  "use strict";
  // fila.js e mito_anim.js trazem cada um a sua cópia inteira do Remotion e não dividem nada. O aviso de "duas versões" dele
  // derruba a segunda que carrega; sem a marca global, cada pacote roda com a versão com que foi compilado.
  Object.defineProperty(window, "remotion_imported", { get: () => undefined, set: () => {}, configurable: true });
  /** O rodapé vive fora do #view, como o menu: trocar de tela não o move. */
  function rodape() {
    let r = document.getElementById("rodape"); if (r) return r;
    r = document.createElement("footer"); r.id = "rodape";
    r.innerHTML = `<span></span><dl class="hud" id="hud" aria-label="Números da tela"></dl><div class="rodape-acoes"><span id="rodapeExtra"></span><button type="button" onclick="abrirRegistros()">Registros</button></div>`;
    document.getElementById("app").append(r); return r;
  }
  /** Números da tela: [valor em HTML, rótulo em HTML, "bom" | "ruim" | "", explicação]. Valor nulo vira "sem dados ainda". */
  window.hud = function (aba, itens) {
    if (tab !== aba) return; rodape();
    const el = document.getElementById("hud"), html = itens.map(([v, r, c = "", dica = ""]) => `<div${dica ? ` title="${esc(dica)}"` : ""}><dd class="lapidado${v == null ? " sem-dado" : c ? ` ${c}` : ""}">${v ?? "sem dados ainda"}</dd><dt>${r}</dt></div>`).join("");
    if (el._html !== html) { el._html = html; el.innerHTML = html; }
  };
  window.limparRodape = function () { rodape(); const el = document.getElementById("hud"); el._html = el.innerHTML = ""; document.getElementById("rodapeExtra").replaceChildren(); };

  const br = (n) => Number(n).toLocaleString("pt-BR"), lido = (rota) => ((window._gw || {})[rota] || {}).d;

  // ---- Fila: a animação ocupa a cena; controles e tabelas ficam nos Registros
  async function fila(v, original) {
    if (!v.querySelector("#ai-rest")) {
      v.innerHTML = '<section class="palco-cheio cena-fila"><div id="fila-anim">' + window.esqueleto().replace(" palco-cheio", "") + '</div></section><div id="ai-rest"></div>'; montarFila(v.querySelector("#fila-anim"));
      window.hud("ai", ["Ollama", "estado da fila", "na fila de IA", "chamadas em 24 h"].map((r) => [window.ESPERA, r]));
    }
    const primeira = !v.querySelector("#ai-registros"); await original(v);
    const s = lido("/v1/ai/status") || {}, m = lido("/v1/ai/metrics"); if (primeira && v.querySelector("#ai-registros")) v.querySelector("#ai-registros").open = true;
    window.hud("ai", [[s.ollama_online == null ? null : s.ollama_online ? "online" : "fora do ar", "Ollama", s.ollama_online === false ? "ruim" : ""], [s.paused ? "pausada" : s.vram_frozen ? "congelada" : "rodando", "estado da fila"], [s.waiting == null ? null : br(s.waiting), "na fila de IA"], [m ? br((m.by_app || []).reduce((a, r) => a + Number(r.n || 0), 0)) : null, "chamadas em 24 h"]]);
  }

  // ---- Apps: Argos vigia o porto e cada app é um farol. Farol, etiqueta e rodapé saem da mesma leitura, /v1/overview:
  // o friso antigo do Argos contava só as apps que ele monitora (tira as desligadas de propósito) e desmentia o rodapé.
  const ESTADO = (a) => (a.espera ? ["vazio", "carregando…"] : a.status === "blocked" ? ["alerta", "bloqueada"] : a.running === true ? ["vigiando", "rodando"] : a.running === false ? ["alerta", "parada"] : ["vazio", "sem processo declarado"]);
  const F = { cv: null, cena: null, farois: [], argos: null, t0: 0, vivo: null };
  function pintarPorto() {
    const linha = document.querySelector(".apps-fila"); if (!linha) return; const d = lido("/v1/overview"), links = APP_LINKS.map(([id, , url]) => [id, url]), nomes = window.NOMES_AGENTES || {};
    const lista = d ? d.apps || [] : links.filter(([id]) => id !== "gateway").map(([name]) => ({ name, espera: true })), fora = links.filter(([id]) => !lista.some((a) => a.name === id));
    const html = lista.map((a) => { const [tipo, texto] = ESTADO(a), url = (links.find(([id]) => id === a.name) || [])[1]; return `<article class="app-peca" data-id="${esc(a.name)}" data-estado="${tipo}" data-luz="${a.espera || a.running == null ? "" : a.running ? "1" : "0"}"><span class="farol" aria-hidden="true"></span>${medalhao(a.name, { icone: String(a.name)[0].toUpperCase() })}<b>${esc(a.name)}</b><span class="om-estado">${texto}</span>${url ? `<a href="${esc(url)}" target="_blank" rel="noopener">Abrir${nomes[a.name] ? ` ${esc(nomes[a.name])}` : ""}</a>` : ""}</article>`; }).join("");
    if (linha._html !== html) { linha._html = html; linha.innerHTML = html; }
    const mais = fora.map(([id, url]) => `<a href="${esc(url)}" target="_blank" rel="noopener">Abrir ${esc(nomes[id] || id)}</a>`).join(""), ex = document.getElementById("rodapeExtra"); if (tab === "apps" && ex._apps !== mais + ex.childElementCount) { ex.innerHTML = mais; ex._apps = mais + ex.childElementCount; }
    const n = (f) => lista.filter(f).length, v = (x) => (d ? x : window.ESPERA), paradas = n((a) => a.running === false);
    window.hud("apps", [[v(`${n((a) => a.running === true)}/${n((a) => a.running != null)}`), "apps de pé"], [v(paradas), "paradas", d && paradas ? "ruim" : ""], [v(n((a) => a.running == null)), "sem processo declarado"], [v(n((a) => a.status === "blocked")), "bloqueadas"]]);
    const cv = document.querySelector(".cena-apps>canvas"); F.farois = [...linha.children].map((b, i) => ({ b, id: b.dataset.id, luz: b.dataset.luz, estado: b.dataset.estado, fase: (i * 0.618034) % 1 }));
    if (F.cv !== cv) { F.cv = cv; F.cena = window.Palco.cena({ nome: "Apps", canvas: cv, quadro: porto }); } F.t0 = 0; F.cena.acorda();
  }
  function argosVivo(vivo) {
    const n = document.querySelector(".apps-argos"); if (!n) return; const e = vivo.estado("argos", "guardiao"), el = n.querySelector(".om-estado"), texto = e.texto.split(" · ")[0];
    n.dataset.estado = el.dataset.estado = e.tipo; n.dataset.ia = e.ia ? "1" : ""; if (el.textContent !== texto) el.textContent = texto; F.tarefas = vivo.tarefas("argos", "guardiao");
  }
  function porto(c, W, A, dt, t) {
    const P = window.Palco, no = document.querySelector(".apps-argos"); if (!no) return;
    if (!F.t0 || t - F.t0 > 1.5 || !dt) {
      F.t0 = t; const o = F.cv.getBoundingClientRect(), arco = no.querySelector(".nicho-arco"), r = arco.getBoundingClientRect(), l = arco.clientWidth, h = arco.clientHeight;
      F.argos = { x: r.left - o.left + arco.clientLeft, y: r.top - o.top + arco.clientTop, l, a: h, R: l / 2, rosto: window.rostoNoNicho("argos", arco.querySelector("img"), l, h) };
      for (const a of F.farois) { const q = a.b.querySelector(".farol").getBoundingClientRect(); a.x = q.left - o.left + q.width / 2; a.y = q.top - o.top; a.h = q.height; }
    }
    // o mar de mármore: uma faixa por fileira de faróis, com ondas de bronze
    for (const pe of new Set(F.farois.map((a) => Math.round(a.y + a.h)))) { const g = c.createLinearGradient(0, pe - 46, 0, pe + 6); g.addColorStop(0, "rgba(120,168,176,.0)"); g.addColorStop(0.3, "rgba(120,168,176,.5)"); g.addColorStop(1, "rgba(196,214,208,0)"); c.globalAlpha = 1; c.fillStyle = g; c.fillRect(0, pe - 46, W, 52);
      c.strokeStyle = "#7fa6a8"; c.lineWidth = 1.6; for (let i = 0; i < W / 46; i++) { const x = ((i * 97 + t * 14) % (W + 60)) - 30, y = pe - 28 + (i % 4) * 8; c.globalAlpha = 0.55; c.beginPath(); c.moveTo(x, y); c.quadraticCurveTo(x + 7, y - 5, x + 14, y); c.quadraticCurveTo(x + 21, y + 5, x + 28, y); c.stroke(); } }
    const k = F.argos, ax = k.x + k.rosto.x, ay = k.y + k.rosto.y, corA = P.corDe("argos"), vez = F.farois.length ? Math.floor(t / 2.2) % F.farois.length : -1;
    F.farois.forEach((a, i) => farol(c, a, t, i === vez && no.dataset.estado !== "vazio" && no.dataset.estado !== "pausado"));
    // Argos olha um farol por vez: o olhar é fino, não é o feixe da IA
    const f = F.farois[vez]; if (f && W > 900 && no.dataset.estado && no.dataset.estado !== "vazio" && no.dataset.estado !== "pausado") { const ida = Math.sin(((t / 2.2) % 1) * Math.PI), y = f.y + f.h * 0.2; c.globalAlpha = 0.5 * ida; c.strokeStyle = corA; c.lineWidth = 2; c.setLineDash([2, 8]); c.lineDashOffset = -t * 40; c.beginPath(); c.moveTo(k.x + k.l + 14, ay); c.lineTo(f.x, y); c.stroke(); c.setLineDash([]); }
    window.nichoVivo(c, k, { id: "argos", estado: no.dataset.estado, ia: no.dataset.ia, t, fase: 0, n: F.tarefas }); c.globalAlpha = 1;
  }
  /** Um farol de mármore. De pé: lanterna acesa e facho que gira. Parado: lanterna apagada, fumaça e o alarme vermelho. Sem processo declarado: só a pedra. */
  function farol(c, a, t, visto) {
    const P = window.Palco, h = a.h, x = a.x + (a.luz === "0" && (t * 0.5 + a.fase) % 1 < 0.22 ? Math.sin(t * 60) * 2 : 0), pe = a.y + h - 8, L = Math.min(34, h * 0.13), topo = a.y + h * 0.26, lan = topo - L * 0.62, cor = P.corDe(a.id), aceso = a.luz === "1";
    const forma = (pts, cheio, tr = "#8a6a34") => { c.beginPath(); pts.forEach(([px, py], i) => (i ? c.lineTo(px, py) : c.moveTo(px, py))); c.closePath(); c.fillStyle = cheio; c.fill(); if (tr) { c.strokeStyle = tr; c.lineWidth = 1.6; c.stroke(); } };
    c.globalAlpha = 1;
    if (aceso) { const g = Math.sin(t * 0.55 + a.fase * 6.28), alc = Math.min(260, h * 0.95); for (const d of [1, -1]) { const dx = d * g * alc, ab = 10 + 26 * Math.abs(g), gr = c.createLinearGradient(x, 0, x + dx, 0); gr.addColorStop(0, "rgba(255,206,92,.85)"); gr.addColorStop(1, "rgba(255,206,92,0)"); c.fillStyle = gr; c.beginPath(); c.moveTo(x, lan - 4); c.lineTo(x + dx, lan - ab - 10); c.lineTo(x + dx, lan + ab - 10); c.lineTo(x, lan + 4); c.fill(); } P.aura(c, x, lan, L * (2.1 + 0.2 * Math.sin(t * 2.4 + a.fase * 6)), "#ffc23e", 0.9); }
    c.globalAlpha = 1; c.beginPath(); c.moveTo(x - L * 2, pe + 8); c.quadraticCurveTo(x - L * 1.3, pe - L * 0.7, x, pe - L * 0.6); c.quadraticCurveTo(x + L * 1.4, pe - L * 0.8, x + L * 2, pe + 8); c.fillStyle = "#b9a888"; c.fill(); c.strokeStyle = "#8a6a34"; c.lineWidth = 1.6; c.stroke();
    const l0 = L * 0.86, l1 = L * 0.52, base = pe - L * 0.4, em = (f) => l0 + (l1 - l0) * f, corpo = c.createLinearGradient(x - l0, 0, x + l0, 0); corpo.addColorStop(0, "#fffdf6"); corpo.addColorStop(0.55, "#f1e7d2"); corpo.addColorStop(1, "#cbb994"); forma([[x - l0, base], [x - l1, topo], [x + l1, topo], [x + l0, base]], corpo);
    for (const f of [0.18, 0.48, 0.78]) { const y0 = base + (topo - base) * f, y1 = base + (topo - base) * (f + 0.1); c.globalAlpha = a.luz === "" ? 0.4 : 0.92; forma([[x - em(f), y0], [x - em(f + 0.1), y1], [x + em(f + 0.1), y1], [x + em(f), y0]], cor, ""); } c.globalAlpha = 1;
    forma([[x - l1 * 1.55, topo], [x - l1 * 1.4, topo - 7], [x + l1 * 1.4, topo - 7], [x + l1 * 1.55, topo]], "#e6d5ae"); forma([[x - l1 * 0.85, topo - 7], [x - l1 * 0.85, topo - L * 1.05], [x + l1 * 0.85, topo - L * 1.05], [x + l1 * 0.85, topo - 7]], aceso ? "#ffe58a" : "#4a4238"); forma([[x - l1 * 1.25, topo - L * 1.05], [x, topo - L * 1.75], [x + l1 * 1.25, topo - L * 1.05]], "#b08d57");
    if (aceso) P.luz(c, x, lan, L * (0.8 + 0.12 * Math.sin(t * 7 + a.fase * 9)), "#ffd04a", 1);
    if (a.luz === "0") { for (let i = 0; i < 7; i++) { const f = (t * 0.22 + i / 7 + a.fase) % 1; P.aura(c, x + Math.sin(f * 5 + i) * 9 + f * 14, topo - L * 1.6 - f * h * 0.2, 7 + 13 * f, "#6b6258", 0.5 * (1 - f)); } const p = (t * 0.9 + a.fase) % 1; P.aura(c, x, lan, L * 1.5, "#e02a2a", 0.35 + 0.35 * Math.sin(t * 5.5)); c.globalAlpha = 1 - p; c.strokeStyle = "#d11f1f"; c.lineWidth = 5 * (1 - p) + 0.6; c.beginPath(); c.arc(x, lan, L * (0.7 + 1.5 * p), 0, 7); c.stroke(); }
    if (visto) { c.globalAlpha = 0.9 * Math.sin(((t / 2.2) % 1) * Math.PI); c.strokeStyle = P.corDe("argos"); c.lineWidth = 2; c.beginPath(); c.ellipse(x, lan, L * 1.25, L * 0.85, 0, 0, 7); c.stroke(); } c.globalAlpha = 1;
  }
  async function apps(v, original) {
    if (!v.querySelector(".cena-apps")) { v.innerHTML = `<section class="palco-cheio cena-apps"><canvas aria-hidden="true"></canvas><button type="button" class="om-ag nicho apps-argos" data-id="argos" onclick="abrirEstela('argos','guardiao','Argos')" style="--cor:var(--ag-argos)"><span class="nicho-arco">${["", "figura"].map((k) => `<img class="${k}" src="/static/olimpo/cena/argos.jpg" alt="" style="object-position:${window.enquadre("argos")} 50%">`).join("")}</span><b>Argos</b><span class="om-estado"></span></button><div class="apps-fila"></div></section><div id="apps-cartoes"></div>`; pintarPorto(); window.olimpoAoVivo("apps", argosVivo); }
    await original(v.querySelector("#apps-cartoes")); pintarPorto();
  }
  // ---- nenhuma tela abre vazia: a cena sai antes da primeira resposta, com a última leitura ou só com quem mora nela
  const ESBOCO = {
    olimpo: (v) => { const d = lido("/v1/admin/olimpo"); v.innerHTML = window.renderConselho(d ? d.status : null); },
    semideuses: (v) => { const d = lido("/v1/admin/semideuses"); v.innerHTML = window.renderSemideuses(d ? d.semideuses : null); },
    panteao: (v) => { v.innerHTML = '<div id="pan-galeria"></div><div id="pan-resto"></div>'; window.renderGaleria(v.querySelector("#pan-galeria"), lido("/v1/admin/panteao")); },
    tartaro: (v) => { v.innerHTML = '<div id="tar-fosso"></div><div id="tar-resto"></div>'; window.arenaTartaro(v.querySelector("#tar-fosso")); },
  };
  /** As abas continuam as do panel.html: aqui só ganham a cena, antes e em volta. */
  window.vestirCenas = function () {
    if (VIEWS.ai._cena) return;
    for (const [k, f] of [["ai", fila], ["apps", apps], ...Object.entries(ESBOCO).map(([k, e]) => [k, (v, o) => { if (!v.querySelector(".palco-cheio:not(.esqueleto)")) e(v); return o(v); }])]) { const o = VIEWS[k].bind(VIEWS); VIEWS[k] = (v) => f(v, o); VIEWS[k]._cena = true; }
  };
})();
