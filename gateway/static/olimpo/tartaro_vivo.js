// Tártaro vivo: cada vilão é uma categoria de erro ABERTO do log. O vídeo é só textura; quem se move vem dos dados.
// Usa as respostas que a aba já busca a cada 10 s; aqui só se compara com a anterior: nasceu, repetiu ou resolveu.
// Agrupar por categoria dá no máximo 15 vilões, por mais erros que o log tenha.
(function () {
  "use strict";
  // mesmo elenco de painel-anim/src/mito/tartaro/dados.ts (tests/test_olimpo_vivo.py confere)
  const VILOES = {
    ssd_disco: ["Cronos", "SSD cheio"], ram_oom: ["Tifão", "falta de RAM"], timeout: ["Sísifo", "tempo esgotado"], loop_repeticao: ["Íxion", "IA em loop"],
    download_modelo: ["Tântalo", "download falhou"], modelo_incompativel_400: ["Pirítoo", "modelo errado"], auth_permissao: ["Campe", "acesso negado"],
    escalonamento_bloqueado: ["Alóadas", "pulou a hierarquia"], contexto_estouro: ["Danaides", "texto grande demais"], json_invalido: ["Quimera", "resposta malformada"],
    git_worktree: ["Hidra", "conflito no git"], codigo_teste: ["Fúrias", "teste reprovado"], rede_http: ["Caronte", "queda de rede"],
    gateway_reinicio: ["Tício", "tarefa interrompida"], desconhecido: ["Nix", "erro sem nome"],
  };
  const RETRATO = new Set(["timeout", "json_invalido"]);
  const SEV = { baixa: 0, media: 1, alta: 2, critica: 3 }, CHAMA = ["#b45309", "#f59e0b", "#f97316", "#ef4444"], SEV_NOME = ["baixa", "média", "alta", "crítica"];
  const SEMI = { orfeu: "falador", perseu: "investigador", pegaso: "pilulas", dedalo: "obsidian-graph", quiron: "gateway" };
  const ALT = 540, BORDA = 104, TAXA_ROTA = "/v1/tartaro/metricas?incluir_metricas=true";

  const catDe = (e) => (VILOES[e.categoria_erro] ? e.categoria_erro : "desconhecido");
  const causaDe = (e) => e.fingerprint || e.erro_id;      // erro_id muda a cada hora para a mesma causa
  const donoDe = (e) => { const a = String(e.agente || ""); return SEMI[a] || (a && a !== "semideus" ? a : e.app || "desconhecido"); };
  const nomeDe = (id) => (window.NOMES_AGENTES || {})[id] || id;
  const milhar = (n) => Number(n || 0).toLocaleString("pt-BR");

  /** O que mudou no log entre duas leituras. Quem só saiu da lista (limite de 500) não vira "resolvido". */
  function mudancas(antes, erros, agora) {
    if (!antes) return [];
    const abertas = new Set([...antes.values()].filter((a) => a.aberto).map((a) => a.causa)), out = [], vistas = new Set();
    for (const e of erros) {
      const a = antes.get(e.erro_id), aberto = e.status !== "resolvido", causa = causaDe(e), ev = { cat: catDe(e), dono: donoDe(e), erro_id: e.erro_id };
      if (aberto && !a) {
        const novo = !abertas.has(causa) && !vistas.has(causa) && agora - Number(e.criado_em || 0) < 600;
        out.push({ tipo: novo ? "nasceu" : "repetiu", ...ev });
      } else if (aberto && Number(e.ocorrencias || 1) > a.oc) out.push({ tipo: "repetiu", ...ev });
      else if (!aberto && a && a.aberto) out.push({ tipo: "resolveu", ...ev });
      if (aberto) vistas.add(causa);
    }
    return out;
  }
  const foto = (erros) => new Map(erros.map((e) => [e.erro_id, { aberto: e.status !== "resolvido", oc: Number(e.ocorrencias || 1), causa: causaDe(e) }]));

  function agrupar(erros) {
    const g = new Map();
    for (const e of erros) {
      if (e.status === "resolvido") continue;
      const c = catDe(e), v = g.get(c) || { cat: c, oc: 0, causas: new Set(), sev: 0, desde: Infinity, donos: new Map() }, n = Number(e.ocorrencias || 1), d = donoDe(e);
      v.oc += n; v.causas.add(causaDe(e)); v.sev = Math.max(v.sev, SEV[e.severidade] ?? 1); v.desde = Math.min(v.desde, Number(e.criado_em) || Infinity);
      v.donos.set(d, (v.donos.get(d) || 0) + n); g.set(c, v);
    }
    return Object.keys(VILOES).filter((c) => g.has(c)).map((c) => g.get(c));
  }
  /** Lava: 0 a 1, em escala log, contra a meta. 23 vezes a meta (1.159 contra 50) já é fosso cheio. */
  const nivelLava = (taxa, meta) => (taxa == null ? 0 : Math.min(1, Math.log2(1 + taxa / meta) / Math.log2(24)));

  // ---- estado da cena: sobrevive ao redesenho da aba
  const C = { antes: null, erros: [], vil: new Map(), soltos: [], part: [], pulso: new Map(), taxa: null, meta: 50, taxaT: 0, lava: 0, no: null, raf: 0, visivel: true };
  const parado = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  const corVar = (id) => `var(--ag-${id},var(--ouro))`;
  function corReal(id) {
    if (!C.no || !/^[\w-]+$/.test(id)) return "#d6a84a";
    const s = getComputedStyle(C.no); return s.getPropertyValue(`--ag-${id}`).trim() || s.getPropertyValue("--ouro").trim() || "#d6a84a";
  }

  window.renderTartaroVivo = function (el, { erros, tar }) {
    if (!el.querySelector(".tartaro-vivo")) montar(el);
    const agora = Date.now() / 1000, evs = mudancas(C.antes, erros, agora), primeira = !C.antes, W = C.no.clientWidth;
    C.antes = foto(erros); C.erros = erros;
    const grupos = agrupar(erros), ids = new Set(grupos.map((g) => g.cat)), passo = W / Math.max(1, grupos.length);
    grupos.forEach((g, i) => {
      const horas = Math.max(0, (agora - g.desde) / 3600), fundo = Number.isFinite(horas) ? Math.min(1, Math.log1p(horas) / Math.log1p(24 * 14)) : 0;
      const r = Math.min(passo * 0.42, 27 + Math.min(19, Math.log10(g.oc + 1) * 6)), novo = !C.vil.has(g.cat);
      const v = C.vil.get(g.cat) || { x: passo * (i + 0.5), y: primeira ? null : -70, vy: 0, el: criarVilao(g.cat), caindo: !primeira };
      Object.assign(v, g, { r, fundo, tx: passo * (i + 0.5), ty: BORDA + 62 + fundo * (ALT - BORDA - 62 - 118) });
      if (v.y === null || parado()) { v.x = v.tx; v.y = v.ty; v.caindo = false; }
      C.vil.set(g.cat, v); pintarVilao(v, passo);
      if (novo || !v.el.isConnected) C.no.append(v.el);
    });
    for (const [cat, v] of C.vil) if (!ids.has(cat)) {      // sem erro aberto: derrotado se o log diz "resolvido"; senão só sai da vista
      C.vil.delete(cat);
      if (parado() || !evs.some((e) => e.tipo === "resolveu" && e.cat === cat)) v.el.remove();
      else { v.el.classList.add("livre"); v.el.disabled = true; C.soltos.push({ v, t: 0 }); estilhacar(v.x, (BORDA + v.y) / 2, "#c9b38a", 16); }
    }
    evs.slice(0, 30).forEach((e, i) => animar(e, i));
    pintarBorda(grupos); pintarNumeros(tar, erros, grupos);
    buscarTaxa(tar, erros, grupos); ligar();
  };

  function montar(el) {
    el.innerHTML = `<section class="tartaro-rolo"><div class="tartaro-vivo" style="height:${ALT}px">
      <video src="/static/olimpo/fundo/tartaro-lava.mp4" muted loop playsinline preload="none" aria-hidden="true" tabindex="-1"></video>
      <canvas aria-hidden="true"></canvas><div class="tar-borda"></div><p class="tar-vazio" hidden></p></div>
      <div class="tar-numeros"><dl></dl><p role="status"></p></div></section>`;
    C.no = el.querySelector(".tartaro-vivo");
    for (const v of C.vil.values()) C.no.append(v.el);
    if (window.IntersectionObserver) new IntersectionObserver(([x], io) => { if (!x.target.isConnected) return io.disconnect(); C.visivel = x.isIntersecting; ligar(); }).observe(C.no);
  }
  function criarVilao(cat) {
    const b = document.createElement("button"), [nome, erro] = VILOES[cat];
    b.type = "button"; b.className = "vilao"; b.dataset.cat = cat;
    b.innerHTML = `<span class="vil-anel"><span class="vil-rosto">${RETRATO.has(cat) ? `<img src="/static/olimpo/vilao/${cat}.jpg" alt="">` : `<span class="lapidado" aria-hidden="true">${nome[0]}</span>`}</span></span><span class="vil-placa lapidado"></span><b>${nome}</b><small>${erro}</small>`;
    b.onclick = () => abrirLista(`${nome}: ${erro}`, (e) => catDe(e) === cat);
    return b;
  }
  function pintarVilao(v, passo) {
    const donos = [...v.donos].sort((a, b) => b[1] - a[1]), n = v.causas.size; let ini = 0;
    // o anel se divide entre os agentes donos, na proporção das ocorrências
    const fatias = donos.map(([d, q]) => { const f = ini + (q / v.oc) * 360, s = `${/^[\w-]+$/.test(d) ? corVar(d) : "var(--ouro)"} ${ini.toFixed(1)}deg ${f.toFixed(1)}deg`; ini = f; return s; });
    v.el.style.setProperty("--anel", `conic-gradient(${fatias.join(",")})`); v.el.style.setProperty("--r", `${v.r.toFixed(1)}px`);
    v.el.style.setProperty("--brilho", (1 - v.fundo * 0.5).toFixed(2)); v.el.style.width = `${Math.min(150, passo - 4)}px`; v.el.dataset.sev = v.sev;
    v.el.querySelector(".vil-placa").textContent = milhar(v.oc);
    const [nome, erro] = VILOES[v.cat], quem = donos.map(([d]) => nomeDe(d)).join(", ");
    v.el.title = `${nome}, ${erro}: ${milhar(v.oc)} ocorrência(s) de ${n} causa(s) aberta(s), severidade ${SEV_NOME[v.sev]}, há ${Number.isFinite(v.desde) ? ago(v.desde) : "?"}. Agentes: ${quem}`;
    v.el.setAttribute("aria-label", v.el.title); posicionar(v);
  }
  const posicionar = (v, extra = "") => { v.el.style.transform = `translate(${v.x.toFixed(1)}px,${(v.y - v.r).toFixed(1)}px) translateX(-50%)${extra}`; };

  function pintarBorda(grupos) {
    const donos = new Map(); grupos.forEach((g) => g.donos.forEach((q, d) => donos.set(d, (donos.get(d) || 0) + q)));
    const lista = [...donos].sort((a, b) => b[1] - a[1]), max = Math.max(3, Math.floor(C.no.clientWidth / 104) - 1), borda = C.no.querySelector(".tar-borda");
    borda.innerHTML = lista.slice(0, max).map(([d, q]) => `<button type="button" data-dono="${esc(d)}" title="${esc(nomeDe(d))}: ${milhar(q)} ocorrência(s) em aberto">${medalhao(d, { icone: String(nomeDe(d))[0].toUpperCase(), tam: 44, cor: /^[\w-]+$/.test(d) ? corVar(d) : "" })}<b>${esc(nomeDe(d))}</b></button>`).join("") + (lista.length > max ? `<span>+${lista.length - max}</span>` : "");
    borda.querySelectorAll("button").forEach((b) => { b.onclick = () => abrirLista(`Erros abertos: ${nomeDe(b.dataset.dono)}`, (e) => donoDe(e) === b.dataset.dono); });
  }
  function pintarNumeros(tar, erros, grupos) {
    const abertos = Number(tar.erros_abertos ?? 0), vistos = erros.filter((e) => e.status !== "resolvido").length, graves = erros.filter((e) => e.status !== "resolvido" && (SEV[e.severidade] ?? 1) > 1).length;
    const dentro = C.taxa != null && C.taxa <= C.meta, n = (r, x, c) => `<div><dt>${r}</dt><dd class="lapidado"${c ? ` style="color:var(--${c})"` : ""}>${x}</dd></div>`;
    C.no.parentNode.querySelector("dl").innerHTML = n(`Erros em 24 h (meta: até ${C.meta})`, C.taxa == null ? (C.taxaT ? "sem dados ainda" : "…") : milhar(C.taxa), C.taxa == null ? "" : dentro ? "ok" : "bad") + n("Erros abertos", milhar(abertos), abertos ? "bad" : "ok") + n(vistos < abertos ? "Críticos e altos no fosso" : "Críticos e altos abertos", milhar(graves), graves ? "bad" : "ok") + n("Ocorrências no histórico", milhar(tar.total_ocorrencias));
    C.no.parentNode.querySelector("[role=status]").textContent = vistos < abertos ? `O fosso mostra ${milhar(vistos)} dos ${milhar(abertos)} erros abertos: os que mudaram por último.` : "";
    const vazio = C.no.querySelector(".tar-vazio"); vazio.hidden = grupos.length > 0;
    vazio.textContent = abertos ? "Nenhum erro aberto entre os últimos do log." : "Fosso vazio: nenhum erro aberto. Vitória.";
    C.no.classList.toggle("na-meta", dentro);
  }
  function buscarTaxa(tar, erros, grupos) {      // a métrica tem até 1 h de atraso no servidor: 5 min aqui bastam
    if (Date.now() - C.taxaT < 300000) return;
    C.taxaT = Date.now();
    api(TAXA_ROTA).then((d) => {
      const m = (d.metricas || []).find((x) => x.id === "tar_d01_vol_24h"), v = m && Number(m.valor), meta = m && Number(String(m.meta).replace(/[^\d.]/g, ""));
      C.taxa = m && Number.isFinite(v) ? v : null; if (meta) C.meta = meta;
    }, () => { C.taxa = null; }).finally(() => { if (C.no.isConnected) { pintarNumeros(tar, erros, grupos); ligar(); } });
  }

  // ---- eventos do log na cena
  function pontoDo(dono) {
    const b = [...C.no.querySelectorAll(".tar-borda button")].find((x) => x.dataset.dono === dono);
    return b ? { b, x: b.offsetLeft + b.offsetWidth / 2, y: b.offsetTop + 26 } : { b: null, x: C.no.clientWidth / 2, y: 20 };
  }
  function animar(ev, i) {
    if (parado()) return;
    setTimeout(() => {
      if (!C.no.isConnected || document.hidden) return;
      const v = C.vil.get(ev.cat) || (C.soltos.find((s) => s.v.cat === ev.cat) || {}).v, p = pontoDo(ev.dono), cor = corReal(ev.dono);
      if (p.b && p.b.animate) p.b.animate([{ transform: "scale(1)" }, { transform: "scale(1.22)", filter: "brightness(1.5)" }, { transform: "scale(1)" }], { duration: 900 });
      if (!v) return;
      if (ev.tipo === "resolveu") C.part.push({ alma: 1, sobe: 1, x: v.x, y: v.y, x0: v.x, y0: v.y, x1: p.x, y1: -20, t: 0, dur: 2.2, cor: "#ffd77a" });
      else C.part.push({ alma: 1, forte: ev.tipo === "nasceu", x: p.x, y: p.y, x0: p.x, y0: p.y, cat: ev.cat, t: 0, dur: ev.tipo === "nasceu" ? 1.3 : 0.9, cor });
      ligar();
    }, i * 220);
  }
  function estilhacar(x, y, cor, n) {
    for (let i = 0; i < n && C.part.length < 220; i++) C.part.push({ x, y, vx: (Math.random() - 0.5) * 190, vy: -Math.random() * 170, t: 0, dur: 0.6 + Math.random() * 0.8, cor, g: 260, r: 1 + Math.random() * 2.2 });
  }

  // ---- desenho, só com a cena à vista: 30 quadros por segundo quando algo acontece, 15 em repouso
  let ultimo = 0;
  function ligar() {
    if (parado()) { desenhar(0); return; }
    if (!C.raf) { ultimo = performance.now(); C.raf = requestAnimationFrame(quadro); }
    const vd = C.no.querySelector("video"); if (vd.paused && !document.hidden && C.visivel) vd.play().catch(() => {});
  }
  function quadro(t) {
    if (!C.no.isConnected || document.hidden || !C.visivel) { C.raf = 0; C.no.querySelector("video").pause(); return; }
    C.raf = requestAnimationFrame(quadro);
    if (t - ultimo < (C.soltos.length || C.part.some((p) => p.alma || p.g) || [...C.vil.values()].some((v) => v.caindo) ? 31 : 64)) return;
    const dt = Math.min(0.08, (t - ultimo) / 1000); ultimo = t; desenhar(dt);
  }
  document.addEventListener("visibilitychange", () => { if (C.no && C.no.isConnected) ligar(); });

  function desenhar(dt) {
    const cv = C.no.querySelector("canvas"), W = C.no.clientWidth, d = Math.min(1.5, devicePixelRatio || 1), agora = performance.now() / 1000;
    if (cv.width !== Math.round(W * d)) { cv.width = Math.round(W * d); cv.height = ALT * d; }
    const c = cv.getContext("2d"); c.setTransform(d, 0, 0, d, 0, 0); c.clearRect(0, 0, W, ALT);
    const alvo = nivelLava(C.taxa, C.meta); C.lava += (alvo - C.lava) * (dt ? Math.min(1, dt * 1.2) : 1);
    if (C.taxa != null) {
      const topo = ALT - 14 - C.lava * 170, g = c.createLinearGradient(0, topo, 0, ALT); g.addColorStop(0, "rgba(255,150,40,.75)"); g.addColorStop(0.25, "rgba(226,72,16,.72)"); g.addColorStop(1, "rgba(110,14,6,.9)");
      c.fillStyle = g; c.beginPath(); c.moveTo(0, ALT);
      for (let x = 0; x < W + 24; x += 24) c.lineTo(x, topo + Math.sin(x * 0.018 + agora * 0.9) * 4 + Math.sin(x * 0.041 - agora * 1.3) * 2.5);
      c.lineTo(W, ALT); c.fill();
      if (dt && Math.random() < C.lava * dt * 26 && C.part.length < 160) C.part.push({ x: Math.random() * W, y: topo, vx: (Math.random() - 0.5) * 16, vy: -30 - Math.random() * 50, t: 0, dur: 2 + Math.random() * 2, cor: "#ff9a3c", r: 0.8 + Math.random() * 1.4 });
    }
    for (const v of C.vil.values()) {
      if (v.caindo) { v.vy += 900 * dt; v.y += v.vy * dt; if (v.y >= v.ty) { v.y = v.ty; v.caindo = false; v.vy = 0; estilhacar(v.x, v.y + v.r, CHAMA[v.sev], 26); } }
      else if (dt) { v.y += (v.ty - v.y) * Math.min(1, dt * 1.6); v.x += (v.tx - v.x) * Math.min(1, dt * 1.6); }
      const treme = dt && v.sev === 3 && !v.caindo ? Math.sin(agora * 34 + v.tx) * 1.3 : 0;
      corrente(c, v, treme); chama(c, v, agora);
      posicionar(v, treme ? ` translateX(${treme.toFixed(1)}px)` : "");
    }
    C.soltos = C.soltos.filter((s) => {
      s.t += dt; const k = s.t / 2.8; s.v.y -= (30 + 190 * k) * dt; s.v.el.style.opacity = Math.max(0, 1 - k * k).toFixed(2); posicionar(s.v);
      if (Math.random() < 0.7 && C.part.length < 200) C.part.push({ x: s.v.x + (Math.random() - 0.5) * s.v.r * 2, y: s.v.y, vx: 0, vy: -40, t: 0, dur: 1.1, cor: "#ffd77a", r: 1.8 });
      if (k >= 1) s.v.el.remove(); return k < 1;
    });
    C.part = C.part.filter((p) => {
      p.t += dt; const k = p.t / p.dur;
      if (k >= 1) { if (p.alma && !p.sobe) { const v = C.vil.get(p.cat); if (v) estilhacar(v.x, v.y, p.cor, p.forte ? 20 : 7); } return false; }
      if (p.alma) {
        const v = p.sobe ? null : C.vil.get(p.cat), x1 = v ? v.x : p.x1 ?? p.x0, y1 = v ? v.y : p.y1 ?? p.y0 + 200, e = p.sobe ? k * (2 - k) : k * k;
        p.x = p.x0 + (x1 - p.x0) * e; p.y = p.y0 + (y1 - p.y0) * e;
        c.globalAlpha = p.sobe ? 1 - k * k : 1; c.shadowBlur = 16; c.shadowColor = p.cor; c.fillStyle = p.cor; c.beginPath(); c.arc(p.x, p.y, p.forte || p.sobe ? 8 : 5, 0, 7); c.fill(); c.shadowBlur = 0;
      } else { p.vy += (p.g || 0) * dt; p.x += p.vx * dt; p.y += p.vy * dt; c.globalAlpha = 1 - k; c.fillStyle = p.cor; c.beginPath(); c.arc(p.x, p.y, p.r, 0, 7); c.fill(); }
      c.globalAlpha = 1; return true;
    });
  }
  /** Corrente da borda até o vilão: engrossa com as repetições. */
  function corrente(c, v, dx) {
    const y0 = BORDA - 8, y1 = v.y - v.r - 3, esp = 1.4 + Math.min(4.2, Math.log10(v.oc + 1) * 1.4), elo = 7 + esp * 1.6;
    c.strokeStyle = `rgba(201,179,138,${(0.85 - v.fundo * 0.35).toFixed(2)})`; c.lineWidth = esp;
    for (let y = y0, i = 0; y < y1; y += elo, i++) { c.beginPath(); c.ellipse(v.x + dx * (y / y1), y + elo / 2, i % 2 ? esp * 0.5 : esp * 1.3, elo * 0.56, 0, 0, 7); c.stroke(); }
  }
  /** Chama pela maior severidade em aberto: brasa na baixa, fogo alto e vermelho na crítica. */
  function chama(c, v, t) {
    const n = 5 + v.sev * 2, alt = [0.3, 0.6, 1.05, 1.7][v.sev] * v.r, base = v.y + v.r * 0.55, topo = v.y - v.r - alt;
    const g = c.createLinearGradient(0, topo, 0, base); g.addColorStop(0, CHAMA[v.sev] + "00"); g.addColorStop(0.45, CHAMA[v.sev] + "aa"); g.addColorStop(1, "#ffd98acc");
    c.globalCompositeOperation = "lighter"; c.fillStyle = g; c.globalAlpha = 0.5;
    for (let i = 0; i < n; i++) {
      const k = (i / (n - 1)) * 2 - 1, x = v.x + k * v.r * 0.86, h = (base - topo) * (1.05 - Math.abs(k) * 0.42) * (0.82 + 0.18 * Math.sin(t * (4 + v.sev) + i * 2.1 + v.tx)), l = v.r * 0.4, ponta = x + Math.sin(t * 3 + i * 1.7) * v.r * 0.16;
      c.beginPath(); c.moveTo(x, base); c.bezierCurveTo(x - l * 1.5, base - h * 0.3, x - l * 0.4, base - h * 0.6, ponta, base - h); c.bezierCurveTo(x + l * 0.5, base - h * 0.6, x + l * 1.5, base - h * 0.3, x, base); c.fill();
    }
    c.globalAlpha = 1; c.globalCompositeOperation = "source-over";
  }

  // ---- clique: os erros reais, um por causa; cada um abre o detalhe que o painel já tem
  function abrirLista(titulo, filtro) {
    const causas = new Map();
    C.erros.filter((e) => e.status !== "resolvido" && filtro(e)).forEach((e) => {
      const k = causaDe(e), x = causas.get(k);
      if (!x) causas.set(k, { e, oc: Number(e.ocorrencias || 1), desde: Number(e.criado_em) }); else { x.oc += Number(e.ocorrencias || 1); x.desde = Math.min(x.desde, Number(e.criado_em)); if (e.atualizado_em > x.e.atualizado_em) x.e = e; }
    });
    const lista = [...causas.values()].sort((a, b) => b.oc - a.oc);
    if (lista.length === 1) return tarVerErro(lista[0].e.erro_id);
    let d = document.getElementById("tarCausas"); if (!d) { d = document.createElement("dialog"); d.id = "tarCausas"; document.body.append(d); }
    d.innerHTML = `<header><h3>${esc(titulo)}</h3><button type="button" onclick="this.closest('dialog').close()">Fechar</button></header><div>${lista.slice(0, 60).map(({ e, oc, desde }) => `<button type="button" class="causa" data-id="${esc(e.erro_id)}" onclick="tarVerErro(this.dataset.id)"><span class="lapidado">${milhar(oc)}</span><span><b>${esc(e.motivo || e.erro_bruto || "sem mensagem")}</b><small>${esc(nomeDe(donoDe(e)))}${e.app ? ` · ${esc(e.app)}` : ""} · severidade ${esc(SEV_NOME[SEV[e.severidade] ?? 1])} · desde há ${ago(desde)}</small></span></button>`).join("") || '<p class="muted">Nenhum erro aberto aqui.</p>'}${lista.length > 60 ? `<p class="muted small">Mais ${lista.length - 60} causas na lista abaixo do fosso.</p>` : ""}</div>`;
    d.showModal();
  }
  window._tartaroTeste = { mudancas, foto, agrupar, nivelLava };
})();
