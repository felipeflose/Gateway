// Tártaro vivo: cada vilão é uma categoria de erro ABERTO do log. O vídeo é o cenário; quem se move vem dos dados.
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
  const SEV = { baixa: 0, media: 1, alta: 2, critica: 3 }, SEV_NOME = ["baixa", "média", "alta", "crítica"];
  const SEMI = { orfeu: "falador", perseu: "investigador", pegaso: "pilulas", dedalo: "obsidian-graph", quiron: "gateway" };
  const ALT = 640, BORDA = 104, TAXA_ROTA = "/v1/tartaro/metricas?incluir_metricas=true";

  const catDe = (e) => (VILOES[e.categoria_erro] ? e.categoria_erro : "desconhecido");
  const causaDe = (e) => e.fingerprint || e.erro_id;      // erro_id muda a cada hora para a mesma causa
  const donoDe = (e) => { const a = String(e.agente || ""); return SEMI[a] || (a && a !== "semideus" ? a : e.app || "desconhecido"); };
  const nomeDe = (id) => (window.NOMES_AGENTES || {})[id] || id;
  const milhar = (n) => Number(n || 0).toLocaleString("pt-BR");

  /** O que mudou no log entre duas leituras. Quem só saiu da lista (limite de 500) não vira "resolvido". */
  function mudancas(antes, erros, agora, lido = agora) {
    if (!antes) return [];
    const abertas = new Set([...antes.values()].filter((a) => a.aberto).map((a) => a.causa)), out = [], vistas = new Set();
    for (const e of erros) {
      const a = antes.get(e.erro_id), aberto = e.status !== "resolvido", causa = causaDe(e), oc = Number(e.ocorrencias || 1), ev = { cat: catDe(e), dono: donoDe(e), erro_id: e.erro_id, n: a && aberto ? oc - a.oc : oc };
      if (aberto && !a) {
        const novo = !abertas.has(causa) && !vistas.has(causa) && agora - Number(e.criado_em || 0) < Math.max(600, agora - lido + 60);
        out.push({ tipo: novo ? "nasceu" : "repetiu", ...ev });
      } else if (aberto && oc > a.oc) out.push({ tipo: "repetiu", ...ev });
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

  /** Muitos eventos de uma vez viram um por vilão, agente e tipo: nada do log se perde e a cena não estoura. */
  function juntar(evs) {
    const m = new Map();
    for (const e of evs) { const k = `${e.tipo}|${e.cat}|${e.dono}`, x = m.get(k); if (x) x.n += e.n; else m.set(k, { ...e }); }
    return [...m.values()].slice(0, 24);
  }

  // ---- estado da cena: sobrevive ao redesenho da aba
  const C = { antes: null, lido: 0, erros: [], vil: new Map(), soltos: [], voos: [], pedras: [], textos: [], ondas: [], taxa: null, meta: 50, taxaT: 0, lava: 0, abalo: 0, vitoria: false, dentro: false, no: null, cena: null, p: null };
  const parado = () => window.Palco.parado(), corVar = (id) => `var(--ag-${id},var(--ouro))`, corReal = (id) => window.Palco.corDe(id);
  const sorte = (a, b) => a + Math.random() * (b - a), suave = (k) => k * k * (3 - 2 * k);
  // cada gravidade tem altura (em raios) e cor próprias
  const FOGO = [{ alt: 0.7, n: 9, dentro: "#e39a48", fora: "#8a3a12" }, { alt: 1.3, n: 16, dentro: "#ffe9a0", fora: "#ffa51e" }, { alt: 2.1, n: 24, dentro: "#ffd070", fora: "#ff5a08" }, { alt: 3.2, n: 34, dentro: "#fff3cf", fora: "#ff200c" }];

  const topoLava = (nivel) => ALT - 22 - nivel * 200;
  /** Quanto mais velho o erro, mais fundo; o mais antigo fica com lava pela cintura, sem perder o rosto. */
  function altura(v) {
    const alto = BORDA + 40 + v.r, piso = Math.min(ALT - 66 - v.r, topoLava(C.lava) + 26 - v.r * 0.3);
    return alto + v.fundo * Math.max(0, piso - alto);
  }

  /** Lugar e tamanho: o maior de todos é o chefe, no centro. Ninguém cobre ninguém. */
  function arrumar(grupos, W) {
    const max = Math.max(1, ...grupos.map((g) => g.oc)), chefe = grupos.length > 1 || max >= 10 ? grupos.reduce((a, b) => (b.oc > a.oc ? b : a), grupos[0]) : null;
    const fila = grupos.filter((g) => g !== chefe); if (chefe) fila.splice(Math.ceil(fila.length / 2), 0, chefe);
    const raio = (g) => (g === chefe ? 100 : 38 + 22 * (Math.log(g.oc + 1) / Math.log(max + 1))), vao = (r) => Math.max(2 * r + 16, 104);
    const total = fila.reduce((s, g) => s + vao(raio(g)), 0), esc = Math.min(1, (W - 24) / total), folga = Math.min(70, (W - 24 - total * esc) / (fila.length + 1));
    let x = (W - total * esc - folga * (fila.length - 1)) / 2;
    return new Map(fila.map((g) => { const l = vao(raio(g)) * esc, m = { r: Math.max(18, raio(g) * esc), x: x + l / 2, larg: l, chefe: g === chefe }; x += l + folga; return [g.cat, m]; }));
  }

  window.renderTartaroVivo = function (el, { erros, tar }) {
    if (!el.querySelector(".tartaro-vivo")) montar(el);
    const agora = Date.now() / 1000, evs = juntar(mudancas(C.antes, erros, agora, C.lido)), primeira = !C.antes, W = C.no.clientWidth;
    C.antes = foto(erros); C.erros = erros; C.lido = agora;
    const grupos = agrupar(erros), ids = new Set(grupos.map((g) => g.cat)), lugar = arrumar(grupos, W), nasceram = new Set(evs.filter((e) => e.tipo === "nasceu").map((e) => e.cat));
    let i = 0;
    for (const g of grupos) {
      const m = lugar.get(g.cat), horas = Math.max(0, (agora - g.desde) / 3600), fundo = Number.isFinite(horas) ? Math.min(1, Math.log1p(horas) / Math.log1p(24 * 14)) : 0;
      const novo = !C.vil.has(g.cat);
      // na abertura da tela eles descem pelas correntes; quem nasce no log despenca
      const v = C.vil.get(g.cat) || { x: m.x, y: -40 - m.r * 2, vy: 0, rv: m.r, s: 1, vs: 0, luz: 0, el: criarVilao(g.cat), img: imagem(g.cat), modo: primeira || !nasceram.has(g.cat) ? "desce" : "cai", espera: primeira ? 0.1 + i++ * 0.12 : 0 };
      Object.assign(v, g, { r: m.r, chefe: m.chefe, fundo, tx: m.x }); v.ty = altura(v);
      if (parado()) { v.x = v.tx; v.y = v.ty; v.rv = v.r; v.modo = ""; }
      C.vil.set(g.cat, v); pintarVilao(v, m.larg);
      if (novo || !v.el.isConnected) C.no.append(v.el);
    }
    for (const [cat, v] of C.vil) if (!ids.has(cat)) {      // sem erro aberto: derrotado se o log diz "resolvido"; senão só sai da vista
      C.vil.delete(cat);
      if (parado() || !evs.some((e) => e.tipo === "resolveu" && e.cat === cat)) v.el.remove(); else libertar(v);
    }
    pintarBorda(grupos); evs.forEach(animar); pintarNumeros(tar, erros, grupos);
    C.vitoria = !grupos.length && !Number(tar.erros_abertos ?? 0);
    buscarTaxa(tar, erros, grupos); C.cena.acorda();
  };

  function montar(el) {
    el.innerHTML = `<section class="tartaro-rolo"><div class="tartaro-vivo" style="height:${ALT}px"><div class="tar-palco">
      <video src="/static/olimpo/fundo/tartaro-lava.mp4" poster="/static/olimpo/fundo/tartaro-lava.jpg" muted loop playsinline preload="none" aria-hidden="true" tabindex="-1"></video>
      <canvas aria-hidden="true"></canvas></div><div class="tar-borda"></div><p class="tar-vazio" hidden></p></div>
      <div class="tar-numeros"><dl></dl><p role="status"></p></div></section>`;
    C.no = el.querySelector(".tartaro-vivo"); C.p = window.Palco.particulas(320); C.tex = new Image(); C.tex.onload = () => { if (parado()) C.cena.acorda(); }; C.tex.src = "/static/olimpo/fundo/tartaro-lava.jpg";
    for (const v of C.vil.values()) C.no.append(v.el);
    C.cena = window.Palco.cena({ nome: "Tártaro", canvas: C.no.querySelector("canvas"), video: C.no.querySelector("video"), quadro });
  }
  const imgs = new Map();
  function imagem(cat) {      // 2 retratos do pacote; os outros 13 são o elenco de painel-anim em 8 quadros
    if (!imgs.has(cat)) { const i = new Image(); i.onload = () => { if (parado() && C.cena) C.cena.acorda(); }; i.src = `/static/olimpo/vilao/${cat}.${RETRATO.has(cat) ? "jpg" : "webp"}`; imgs.set(cat, i); }
    return imgs.get(cat);
  }
  function criarVilao(cat) {
    const b = document.createElement("button"), [nome, erro] = VILOES[cat];
    b.type = "button"; b.className = "vilao"; b.dataset.cat = cat;
    b.innerHTML = `<span class="vil-alvo"></span><span class="vil-placa lapidado"></span><b>${nome}</b><small>${erro}</small>`;
    b.onclick = () => abrirLista(`${nome}: ${erro}`, (e) => catDe(e) === cat);
    return b;
  }
  function pintarVilao(v, larg) {
    const donos = [...v.donos].sort((a, b) => b[1] - a[1]), n = v.causas.size;
    v.dono = donos[0][0]; v.fatias = donos.map(([d, q]) => [corReal(d), q / v.oc]);
    v.el.style.setProperty("--r", `${v.r.toFixed(1)}px`); v.el.style.width = `${Math.min(210, larg - 2)}px`; v.el.dataset.sev = v.sev; v.el.classList.toggle("chefe", v.chefe);
    v.el.querySelector(".vil-placa").textContent = milhar(v.oc);
    const [nome, erro] = VILOES[v.cat], quem = donos.map(([d]) => nomeDe(d)).join(", ");
    v.el.title = `${nome}, ${erro}: ${milhar(v.oc)} ocorrência(s) de ${n} causa(s) aberta(s), severidade ${SEV_NOME[v.sev]}, há ${Number.isFinite(v.desde) ? ago(v.desde) : "?"}. Agentes: ${quem}`;
    v.el.setAttribute("aria-label", v.el.title); posicionar(v);
  }
  const posicionar = (v) => { v.el.style.transform = `translate(${v.x.toFixed(1)}px,${(v.y - v.r).toFixed(1)}px) translateX(-50%)`; };

  function pintarBorda(grupos) {
    const donos = new Map(); grupos.forEach((g) => g.donos.forEach((q, d) => donos.set(d, (donos.get(d) || 0) + q)));
    const lista = [...donos].sort((a, b) => b[1] - a[1]), max = Math.max(3, Math.floor(C.no.clientWidth / 104) - 1), borda = C.no.querySelector(".tar-borda");
    const html = lista.slice(0, max).map(([d, q]) => `<button type="button" data-dono="${esc(d)}" title="${esc(nomeDe(d))}: ${milhar(q)} ocorrência(s) em aberto">${medalhao(d, { icone: String(nomeDe(d))[0].toUpperCase(), tam: 50, cor: /^[\w-]+$/.test(d) ? corVar(d) : "" })}<b>${esc(nomeDe(d))}</b></button>`).join("") + (lista.length > max ? `<span>+${lista.length - max}</span>` : "");
    if (borda.dataset.html !== html) {      // quem não mudou fica no lugar: a reação em curso não é cortada
      borda.dataset.html = html; borda.innerHTML = html;
      borda.querySelectorAll("button").forEach((b) => { b.onclick = () => abrirLista(`Erros abertos: ${nomeDe(b.dataset.dono)}`, (e) => donoDe(e) === b.dataset.dono); });
    }
    C.ancoras = new Map([...borda.querySelectorAll("button")].map((b) => [b.dataset.dono, { b, x: b.offsetLeft + b.offsetWidth / 2, y: BORDA }]));
  }
  function pintarNumeros(tar, erros, grupos) {
    const abertos = Number(tar.erros_abertos ?? 0), vistos = erros.filter((e) => e.status !== "resolvido").length, graves = erros.filter((e) => e.status !== "resolvido" && (SEV[e.severidade] ?? 1) > 1).length;
    const dentro = C.taxa != null && C.taxa <= C.meta, n = (r, x, c) => `<div><dt>${r}</dt><dd class="lapidado"${c ? ` style="color:var(--${c})"` : ""}>${x}</dd></div>`;
    C.no.parentNode.querySelector("dl").innerHTML = n(`Erros em 24 h (meta: até ${C.meta})`, C.taxa == null ? (C.taxaT ? "sem dados ainda" : "…") : milhar(C.taxa), C.taxa == null ? "" : dentro ? "ok" : "bad") + n("Erros abertos", milhar(abertos), abertos ? "bad" : "ok") + n(vistos < abertos ? "Críticos e altos no fosso" : "Críticos e altos abertos", milhar(graves), graves ? "bad" : "ok") + n("Ocorrências no histórico", milhar(tar.total_ocorrencias));
    C.no.parentNode.querySelector("[role=status]").textContent = vistos < abertos ? `O fosso mostra ${milhar(vistos)} dos ${milhar(abertos)} erros abertos: os que mudaram por último.` : "";
    const vazio = C.no.querySelector(".tar-vazio"); vazio.hidden = grupos.length > 0;
    vazio.textContent = abertos ? "Nenhum erro aberto entre os últimos do log." : "Fosso vazio: nenhum erro aberto. Vitória.";
    C.dentro = dentro;
  }
  function buscarTaxa(tar, erros, grupos) {      // a métrica tem até 1 h de atraso no servidor: 5 min aqui bastam
    if (Date.now() - C.taxaT < 300000) return;
    C.taxaT = Date.now();
    api(TAXA_ROTA).then((d) => {
      const m = (d.metricas || []).find((x) => x.id === "tar_d01_vol_24h"), v = m && Number(m.valor), meta = m && Number(String(m.meta).replace(/[^\d.]/g, ""));
      C.taxa = m && Number.isFinite(v) ? v : null; if (meta) C.meta = meta;
    }, () => { C.taxa = null; }).finally(() => { if (C.no.isConnected) { pintarNumeros(tar, erros, grupos); C.cena.acorda(); } });
  }

  // ---- eventos do log na cena
  const ancora = (dono, x) => (C.ancoras && C.ancoras.get(dono)) || { b: null, x, y: BORDA };
  /** O medalhão do responsável reage: treme quando nasce, pulsa quando repete, salta em ouro quando resolve. */
  function reagir(dono, tipo) {
    const a = ancora(dono, 0).b; if (!a || !a.animate) return;
    const m = a.querySelector(".medalhao"), cor = corReal(dono), t = (x, g = 0) => `translateX(${x}px) rotate(${g}deg)`;
    if (tipo === "nasceu") { a.animate([0, -7, 7, -6, 6, -4, 3, 0].map((x) => ({ transform: t(x, x * 0.7) })), { duration: 800 }); m.animate([{ boxShadow: "0 0 0 0 #ff2a1a" }, { boxShadow: "0 0 26px 12px #ff2a1a", offset: 0.25 }, { boxShadow: "0 0 0 0 transparent" }], { duration: 1600 }); }
    else if (tipo === "repetiu") m.animate([{ transform: "scale(1)", boxShadow: `0 0 0 0 ${cor}` }, { transform: "scale(1.2)", boxShadow: `0 0 18px 8px ${cor}` }, { transform: "scale(1)", boxShadow: "0 0 0 0 transparent" }], { duration: 900 });
    else a.animate([{ transform: "translateY(0)" }, { transform: "translateY(-12px) scale(1.12)", filter: "brightness(1.5) drop-shadow(0 0 14px #ffcf5a)" }, { transform: "translateY(0)" }], { duration: 1300, easing: "ease-out" });
  }
  function animar(ev, i) {
    if (parado()) return;
    setTimeout(() => {
      if (!C.no.isConnected || document.hidden) return;
      const v = C.vil.get(ev.cat);
      if (ev.tipo !== "resolveu" || v) reagir(ev.dono, ev.tipo);
      if (!v) return;
      if (ev.tipo === "resolveu") { C.voos.push({ sobe: 1, v, dono: ev.dono, x: v.x, y: v.y, t: 0, dur: 2.4, cor: "#ffd260" }); v.vs -= 2.4; ouro(v.x, v.y, v.rv, 24); }      // só parte do grupo: a alma sai e ele encolhe
      else if (v.modo !== "cai") C.voos.push({ v, dono: ev.dono, n: ev.n, novo: ev.tipo === "nasceu", x: v.x, y: BORDA, t: 0, dur: ev.tipo === "nasceu" ? 1.1 : 0.85, cor: corReal(ev.dono) });
      C.cena.acorda();
    }, i * 260);
  }
  const faisca = (x, y, cor, n, f = 1) => { for (let i = 0; i < n; i++) { const a = sorte(-Math.PI, 0), k = sorte(80, 330) * f; C.p.nasce({ x, y, vx: Math.cos(a) * k, vy: Math.sin(a) * k, g: 420, r: sorte(1.2, 3.4), dur: sorte(0.5, 1.3), cor }); } };
  const ouro = (x, y, r, n) => { for (let i = 0; i < n; i++) { const a = sorte(0, 6.28), d = Math.sqrt(Math.random()) * r; C.p.nasce({ x: x + Math.cos(a) * d, y: y + Math.sin(a) * d, vx: sorte(-14, 14), vy: sorte(-150, -50), g: -30, r: sorte(1.4, 3.6), t: -sorte(0, 0.9), dur: sorte(1.4, 2.8), cor: i % 4 ? "#ffcf5a" : "#fff0c0", onda: sorte(4, 12) }); } };
  function libertar(v) {
    const p = corrente(v), k = 14; reagir(v.dono, "resolveu"); v.el.classList.add("livre"); v.el.disabled = true;
    for (let i = 0; i < k; i++) { const [x, y] = p(i / k); C.pedras.push({ x, y, a: sorte(0, 6), va: sorte(-9, 9), vx: sorte(-130, 130), vy: sorte(-190, 30), t: 0, e: espessura(v) }); }      // a corrente quebra elo por elo
    C.ondas.push({ x: v.x, y: v.y, r: v.rv, cor: "#ffd260", t: 0, dur: 1.1 }); ouro(v.x, v.y, v.rv, 130);
    C.soltos.push({ v, t: 0 }); C.voos.push({ sobe: 1, v, dono: v.dono, x: v.x, y: v.y, t: -0.5, dur: 2.6, cor: "#ffd260", grande: 1 });
  }
  function impacto(v) {
    v.modo = ""; v.vy = 0; v.vs = -7; v.luz = 1; C.abalo = Math.min(14, C.abalo + 9 + v.sev);
    const base = v.y + v.rv * 0.8; faisca(v.x, base, "#ffb347", 46, 1.25); faisca(v.x, base, FOGO[v.sev].fora, 26, 0.8);
    C.ondas.push({ x: v.x, y: base, r: v.rv * 0.6, cor: "#ff7a2a", t: 0, dur: 0.9, chao: 1 }, { x: v.x, y: base, r: v.rv * 0.3, cor: "#ffd9a0", t: -0.12, dur: 0.8, chao: 1 }); reagir(v.dono, "nasceu");
  }

  // ---- desenho
  const espessura = (v) => 2.4 + Math.min(8, Math.log10(v.oc + 1) * 2.5);      // engrossa com a repetição
  /** Curva da corrente: do medalhão do responsável até o vilão. */
  function corrente(v) {
    const a = ancora(v.dono, v.x), x1 = v.x, y1 = v.y - v.rv * 0.92, mx = (a.x + x1) / 2, my = Math.max(a.y, (a.y + y1) / 2) + Math.min(46, Math.abs(a.x - x1) * 0.16);
    return (k) => [(1 - k) * (1 - k) * a.x + 2 * k * (1 - k) * mx + k * k * x1, (1 - k) * (1 - k) * a.y + 2 * k * (1 - k) * my + k * k * y1];
  }
  function riscar(c, v) {
    const p = corrente(v), e = v.esp = (v.esp || espessura(v)) + (espessura(v) - (v.esp || espessura(v))) * 0.08, elo = 5 + e * 1.35, b = 1 - v.fundo * 0.35;
    const linha = (cor, l, tr, off) => { c.strokeStyle = cor; c.lineWidth = l; c.setLineDash(tr); c.lineDashOffset = off; c.stroke(); };
    c.beginPath(); for (let i = 0; i <= 14; i++) { const [x, y] = p(i / 14); i ? c.lineTo(x, y) : c.moveTo(x, y); }
    c.globalAlpha = 0.95; c.lineCap = "round";
    linha("#120705", e * 1.9, [elo * 0.55, elo * 1.45], 0); linha(v.luz > 0.05 ? "#ffd9a0" : `rgb(${176 * b},${142 * b},${98 * b})`, e * 1.35, [elo * 0.55, elo * 1.45], 0);      // elo de frente
    linha("#2a130c", e * 0.5, [elo * 0.55, elo * 1.45], 0); linha(v.luz > 0.05 ? "#fff0d0" : `rgb(${132 * b},${100 * b},${64 * b})`, e * 0.55, [elo * 0.95, elo * 1.05], -elo * 0.78);      // elo de perfil
    c.setLineDash([]); c.lineCap = "butt"; c.globalAlpha = 1;
  }
  function retrato(c, v, t, alfa = 1) {
    const r = v.rv * v.s, x = v.x, y = v.y; let a = -Math.PI / 2;
    c.globalAlpha = alfa; c.fillStyle = "#1a0906"; c.beginPath(); c.arc(x, y, r, 0, 7); c.fill();
    if (v.img.complete && v.img.naturalWidth) {
      c.save(); c.beginPath(); c.arc(x, y, r - 3, 0, 7); c.clip(); c.globalAlpha = alfa * (1 - v.fundo * 0.42);      // erro antigo escurece
      if (RETRATO.has(v.cat)) { const z = 1.12 + Math.sin(t * 0.9 + v.tx) * 0.07, l = r * 2 * z; c.drawImage(v.img, x - l / 2 + Math.sin(t * 0.6 + v.tx) * r * 0.06, y - l / 2, l, l); c.globalCompositeOperation = "lighter"; c.globalAlpha *= 0.5; c.drawImage(v.img, x - l / 2 + Math.sin(t * 0.6 + v.tx) * r * 0.06, y - l / 2, l, l); c.globalCompositeOperation = "source-over"; }
      else {
        const g = c.createRadialGradient(x, y + r, r * 0.1, x, y, r * 1.1); g.addColorStop(0, "#c4501c"); g.addColorStop(1, "#3a100a"); c.fillStyle = g; c.fillRect(x - r, y - r, r * 2, r * 2);
        const q = Math.floor(t * (5 + v.sev * 1.5) + v.tx) % 14, i = q < 8 ? q : 14 - q, l = r * 1.78; c.drawImage(v.img, i * 224, 0, 224, 224, x - l / 2, y - l / 2, l, l);      // vai e volta nos 8 quadros
      }
      c.restore();
    }
    c.lineWidth = Math.max(4, r * 0.09);      // o anel se divide entre os agentes donos, na proporção das ocorrências
    for (const [cor, f] of v.fatias) { c.globalAlpha = alfa; c.strokeStyle = cor; c.beginPath(); c.arc(x, y, r, a, a + f * Math.PI * 2 + 0.01); c.stroke(); a += f * Math.PI * 2; }
    if (v.luz > 0.02) window.Palco.aura(c, x, y, r * 1.7, "#ffb45a", v.luz * 0.9 * alfa);
    c.globalAlpha = 1;
  }

  function quadro(c, W, A, dt, t) {
    const { luz, aura, fogo } = window.Palco, q = C.cena ? C.cena.q : 1, alvo = nivelLava(C.taxa, C.meta), viva = (x) => (dt ? Math.min(1, dt * x) : 1);
    C.lava += (alvo - C.lava) * viva(1.1);
    const topo = topoLava(C.lava);
    // penumbra no meio, para as chamas e os rostos saltarem do vídeo
    const s = c.createLinearGradient(0, BORDA, 0, ALT); s.addColorStop(0, "rgba(10,2,2,.62)"); s.addColorStop(0.55, "rgba(14,3,2,.42)"); s.addColorStop(1, "rgba(20,4,2,.1)"); c.fillStyle = s; c.fillRect(0, 0, W, ALT);
    if (C.dentro || C.vitoria) {      // dentro da meta o céu clareia; fosso vazio enche de luz
      const g = c.createLinearGradient(0, BORDA, 0, C.vitoria ? ALT : 330); g.addColorStop(0, "rgba(255,196,96,.85)"); g.addColorStop(1, C.vitoria ? "rgba(150,84,20,.18)" : "rgba(255,170,70,0)"); c.globalCompositeOperation = "lighter"; c.fillStyle = g; c.fillRect(0, 0, W, ALT); c.fillStyle = "#ffdf9a";
      for (let i = 0; i < 7; i++) { const x = ((i + 0.5) / 7) * W + Math.sin(t * 0.25 + i * 2) * 40; c.globalAlpha = (C.vitoria ? 0.13 : 0.06) + 0.04 * Math.sin(t * 0.7 + i); c.beginPath(); c.moveTo(x - 14, BORDA); c.lineTo(x + 14, BORDA); c.lineTo(x + 120, ALT); c.lineTo(x - 60, ALT); c.fill(); }
      c.globalCompositeOperation = "source-over"; c.globalAlpha = 1; if (C.vitoria && dt && Math.random() < dt * 26) C.p.nasce({ x: sorte(0, W), y: ALT, vy: sorte(-90, -40), r: sorte(1.4, 3), dur: sorte(3, 5), cor: "#ffd260", onda: 9 });
    }
    lava(c, W, topo, t, 0.9, 0);
    // brasas: a densidade é a taxa de erros
    if (dt && C.taxa != null) { const k = C.lava * C.lava * 46 * dt * q; for (let i = Math.floor(k + Math.random()); i > 0; i--) C.p.nasce({ x: sorte(0, W), y: topo + sorte(0, 40), vx: sorte(-18, 18), vy: sorte(-150, -50), g: -8, r: sorte(1, 3), dur: sorte(1.8, 4), cor: Math.random() < 0.3 ? "#ffd27a" : "#ff7a24", onda: 10 }); }

    const vs = [...C.vil.values()].sort((a, b) => a.sev - b.sev);
    for (const v of vs) {
      if (dt) mover(v, dt, t); else { v.ty = altura(v); v.x = v.tx; v.y = v.ty; posicionar(v); }
      riscar(c, v);
    }
    c.globalCompositeOperation = "lighter";
    for (const v of vs) { const f = FOGO[v.sev], r = v.rv * v.s; aura(c, v.x, v.y, r * (1.7 + v.sev * 0.2 + Math.sin(t * 6 + v.tx) * 0.06), f.fora, 0.55); fogo(c, v.x, v.y, r * 0.9, r * f.alt, f.dentro, f.fora, t * (0.8 + v.sev * 0.16), Math.round(f.n * (v.chefe ? 1.5 : 1) * (0.5 + 0.5 * q)), v.tx, r * 0.95); }
    c.globalCompositeOperation = "source-over";
    for (const v of vs) retrato(c, v, t);
    C.soltos = C.soltos.filter((o) => { o.t += dt; const k = o.t / 2.2; if (k >= 1) { o.v.el.remove(); return false; } o.v.y -= (20 + 130 * k) * dt; o.v.luz = 1; o.v.el.style.opacity = (1 - k).toFixed(2); posicionar(o.v);
      c.globalCompositeOperation = "lighter"; const g = c.createLinearGradient(0, BORDA, 0, ALT); g.addColorStop(0, "rgba(255,214,110,.75)"); g.addColorStop(1, "rgba(255,190,70,0)"); c.globalAlpha = Math.sin(k * Math.PI) * 0.7; c.fillStyle = g; const l = o.v.rv * (0.5 + k); c.beginPath(); c.moveTo(o.v.x - l * 0.6, BORDA); c.lineTo(o.v.x + l * 0.6, BORDA); c.lineTo(o.v.x + l * 1.3, ALT); c.lineTo(o.v.x - l * 1.3, ALT); c.fill(); c.globalCompositeOperation = "source-over";
      retrato(c, o.v, t, Math.max(0, 1 - k * 1.5)); return true; });
    // elos soltos da corrente
    C.pedras = C.pedras.filter((o) => { o.t += dt; if (o.t > 1.8) return false; o.vy += 700 * dt; o.x += o.vx * dt; o.y += o.vy * dt; o.a += o.va * dt; c.save(); c.translate(o.x, o.y); c.rotate(o.a); c.globalAlpha = 1 - o.t / 1.8; c.strokeStyle = "#e8c98c"; c.lineWidth = o.e * 0.5; c.beginPath(); c.ellipse(0, 0, o.e * 1.4, o.e * 0.8, 0, 0, 7); c.stroke(); c.restore(); return true; });
    C.ondas = C.ondas.filter((o) => { o.t += dt; const k = o.t / o.dur; if (k >= 1) return false; if (k < 0) return true; const r = o.r * (1 + suave(k) * 3.4); c.globalAlpha = (1 - k) * 0.95; c.strokeStyle = o.cor; c.lineWidth = 9 * (1 - k) + 1; c.beginPath(); c.ellipse(o.x, o.y, r, o.chao ? r * 0.3 : r, 0, 0, 7); c.stroke(); return true; });
    C.voos = C.voos.filter((o) => voar(c, o, dt, t));
    lava(c, W, topo + 26, t + 9, 0.72, 1);      // a frente da lava cobre os pés de quem mora no fundo
    c.globalCompositeOperation = "lighter"; C.p.desenha(c, dt); c.globalCompositeOperation = "source-over";
    C.textos = C.textos.filter((o) => { o.t += dt; const k = o.t / 1.7; if (k >= 1) return false; c.globalAlpha = 1 - k * k; c.font = `700 ${26 + 8 * (1 - k)}px Cinzel, serif`; c.textAlign = "center"; c.lineWidth = 5; c.strokeStyle = "#1a0705"; c.fillStyle = "#ffe3a8"; c.strokeText(o.s, o.x, o.y - k * 54); c.fillText(o.s, o.x, o.y - k * 54); return true; });
    c.globalAlpha = 1;
    // tremor: rajadas curtas cuja força vem da taxa; o impacto soma. Só o cenário treme, os nomes ficam firmes
    if (dt) { C.abalo *= Math.exp(-dt * 3.6); const raj = Math.max(0, Math.sin(t * 1.1) * Math.sin(t * 0.37 + 1)) * C.lava * C.lava * 2.6, f = raj + C.abalo; C.no.querySelector(".tar-palco").style.transform = f > 0.15 ? `translate(${(Math.sin(t * 47) * f).toFixed(1)}px,${(Math.cos(t * 39) * f * 0.7).toFixed(1)}px)` : ""; }
    // as chamas do topo da lava lambem a borda quando o fosso está cheio
    if (C.lava > 0.5) { c.globalCompositeOperation = "lighter"; const n = Math.round(10 * q); for (let i = 0; i < n; i++) fogo(c, ((i + 0.5) / n) * W, topo + 24, 26, 60 * C.lava, "#ffcf70", "#ff5a14", t * 0.8, 4, i * 0.37); c.globalCompositeOperation = "source-over"; }
    luz(c, -99, -99, 1, "#ffb347", 0);
  }

  function mover(v, dt, t) {
    v.ty = altura(v); v.luz *= Math.exp(-dt * 1.8); v.rv += (v.r - v.rv) * Math.min(1, dt * 1.7);
    v.vs += ((1 - v.s) * 130 - v.vs * 9) * dt; v.s = Math.max(0.6, Math.min(1.5, v.s + v.vs * dt));      // mola: cresce, passa do ponto e assenta
    if (v.espera > 0) { v.espera -= dt; }
    else if (v.modo === "cai") {
      v.vy = Math.min(1100, v.vy + 1150 * dt); v.y += v.vy * dt; v.x = v.tx + Math.sin(v.y * 0.03) * 7;
      for (let i = 0; i < 5; i++) C.p.nasce({ x: v.x + sorte(-1, 1) * v.rv * 0.8, y: v.y - v.rv * sorte(0.2, 1), vx: sorte(-30, 30), vy: sorte(-60, 40), g: 60, r: sorte(1.6, 4.4), dur: sorte(0.5, 1.2), cor: i % 2 ? "#ffb347" : "#ff5a1c" });      // rastro de brasas
      if (v.y >= v.ty) { v.y = v.ty; v.x = v.tx; impacto(v); }
    } else {
      const k = v.modo === "desce" ? 2.6 : 1.3; v.y += (v.ty - v.y) * Math.min(1, dt * k); v.x += (v.tx - v.x) * Math.min(1, dt * 1.8);
      if (Math.abs(v.ty - v.y) < 1) v.modo = "";
      if (v.sev === 3) v.x += Math.sin(t * 38 + v.tx) * 0.9;      // crítico se debate
    }
    const bal = v.modo ? 0 : Math.sin(t * 0.9 + v.tx) * 0.12; v.y += bal; posicionar(v);
  }
  function voar(c, o, dt, t) {
    const { luz } = window.Palco; o.t += dt; const k = o.t / o.dur; if (k < 0) return true;
    if (o.sobe) {      // alma livre: sobe em espiral até o medalhão de quem respondia por ela
      if (k >= 1) { reagir(o.dono, "resolveu"); return false; }
      const a = ancora(o.dono, o.x), e = suave(k), x = o.x + (a.x - o.x) * e + Math.sin(k * 12) * 16 * (1 - k), y = o.y + (a.y - 10 - o.y) * e;
      luz(c, x, y, o.grande ? 34 : 20, o.cor, 1 - k * k * 0.6); C.p.nasce({ x, y, vx: sorte(-20, 20), vy: sorte(-10, 40), r: sorte(1.4, 3.2), dur: 1.1, cor: "#ffd260" }); return true;
    }
    const p = corrente(o.v);      // a repetição desce pela corrente como brasa, bate e engorda o vilão
    if (k >= 1) { const v = o.v; v.luz = 1; v.vs += 5 + Math.min(4, Math.log2(o.n + 1)); C.abalo = Math.min(8, C.abalo + 2); faisca(v.x, v.y - v.rv, o.cor, 16, 0.7); faisca(v.x, v.y, "#ffb347", 12, 0.8); C.ondas.push({ x: v.x, y: v.y, r: v.rv, cor: o.cor, t: 0, dur: 0.7 }); C.textos.push({ s: `+${milhar(o.n)}`, x: v.x, y: v.y - v.rv - 6, t: 0 }); return false; }
    const e = k * k * 0.6 + k * 0.4; for (let i = 0; i < 9; i++) { const f = Math.max(0, e - i * 0.03), [x, y] = p(f); luz(c, x, y, (o.novo ? 20 : 15) - i * 1.5, i ? o.cor : "#fff0c8", 1 - i / 9); }
    return true;
  }
  /** Ladrilho sem emenda da lava, montado uma vez: copiar o vídeo a cada quadro custava 30 ms. */
  function textura() {
    if (C.lad || !C.tex.complete || !C.tex.naturalWidth) return C.lad;
    const k = document.createElement("canvas"), i = C.tex, w = i.naturalWidth, h = i.naturalHeight; k.width = 1536; k.height = 150;
    const c = k.getContext("2d"); for (const e of [1, -1]) { c.setTransform(e, 0, 0, 1, e < 0 ? 1536 : 0, 0); c.drawImage(i, w * 0.34, h * 0.79, w * 0.6, h * 0.2, 0, 0, 769, 150); }
    return (C.lad = k);
  }
  /** Lava em camadas; a altura é a taxa de erros em 24 h contra a meta (sem dado, sem lava desenhada). */
  function lava(c, W, topo, t, alfa, frente) {
    if (C.taxa == null) return;
    const onda = (x) => topo + Math.sin(x * 0.013 + t * 0.9) * 7 + Math.sin(x * 0.031 - t * 1.35) * 4, tex = textura();
    const crista = () => { c.beginPath(); for (let x = 0; x <= W + 20; x += 20) x ? c.lineTo(x, onda(x)) : c.moveTo(x, onda(x)); };
    c.save(); crista(); c.lineTo(W + 20, ALT); c.lineTo(0, ALT); c.closePath(); c.clip();
    c.globalAlpha = alfa; c.fillStyle = "#a3260a"; c.fillRect(0, topo - 14, W, ALT);
    if (tex) {      // a rocha derretida do cenário, correndo devagar; a camada da frente corre mais
      const l = W * 1.5, dx = -((t * (frente ? 16 : 9)) % l); c.globalAlpha = alfa;
      for (const x of [dx, dx + l]) if (x < W) c.drawImage(tex, x, topo - 16 + Math.sin(t * 0.7) * 3, l + 1, Math.max(ALT - topo + 20, 90));
    }
    const g = c.createLinearGradient(0, topo - 10, 0, ALT); g.addColorStop(0, "rgba(255,205,90,.95)"); g.addColorStop(0.1, "rgba(255,120,20,.5)"); g.addColorStop(0.45, "rgba(200,40,8,.12)"); g.addColorStop(1, "rgba(40,4,2,.6)");
    c.globalAlpha = alfa; c.fillStyle = g; c.fillRect(0, topo - 14, W, ALT); c.restore();
    c.globalAlpha = 1; crista(); c.strokeStyle = "#ffe9a8"; c.lineWidth = frente ? 2 : 3; c.stroke();
    if (!frente) { c.globalCompositeOperation = "lighter"; for (let i = 0; i < 9; i++) { const x = ((i * 0.618 + t * 0.012 * (i % 2 ? 1 : -1)) % 1 + 1) % 1 * W; window.Palco.aura(c, x, onda(x) + 34, 70 + 24 * Math.sin(t * 0.8 + i), "#ff9a2a", 0.32 * C.lava + 0.1); } c.globalCompositeOperation = "source-over"; }
    c.globalAlpha = 1;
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
  window._tartaroTeste = { mudancas, foto, agrupar, nivelLava, juntar, arrumar, FOGO };
  window.logTartaro = { mudancas, foto, juntar };      // o Ômega e o Olimpo leem os mesmos eventos
})();
