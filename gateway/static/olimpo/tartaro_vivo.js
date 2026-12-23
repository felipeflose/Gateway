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
  const TAXA_ROTA = "/v1/tartaro/metricas?incluir_metricas=true";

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
  const C = { antes: null, lido: 0, erros: [], grupos: [], vil: new Map(), soltos: [], voos: [], pedras: [], textos: [], ondas: [], taxa: null, meta: 50, taxaT: 0, lava: 0, abalo: 0, vitoria: false, dentro: false, no: null, cena: null, p: null, W: 0, H: 0, borda: 0, bolha: 0 };
  const parado = () => window.Palco.parado(), corVar = (id) => `var(--ag-${id},var(--ouro))`, corReal = (id) => window.Palco.corDe(id);
  const sorte = (a, b) => a + Math.random() * (b - a), suave = (k) => k * k * (3 - 2 * k), entre = (x, a, b) => Math.max(a, Math.min(b, x));
  // cada gravidade tem altura (em corpos) e cor próprias
  const FOGO = [{ alt: 0.3, n: 9, dentro: "#e39a48", fora: "#8a3a12" }, { alt: 0.5, n: 14, dentro: "#ffd070", fora: "#e88a18" }, { alt: 0.75, n: 20, dentro: "#ffa63c", fora: "#ff5a08" }, { alt: 1.05, n: 28, dentro: "#ff9a50", fora: "#ff200c" }];

  /** Lugar e tamanho. O maior de todos é o chefe, no meio e na frente; quem não cabe na frente sobe para as pedras de trás. */
  function arrumar(grupos, W, H) {
    if (!grupos.length) return new Map();
    const max = Math.max(1, ...grupos.map((g) => g.oc)), chefe = grupos.length > 1 || max >= 10 ? grupos.reduce((a, b) => (b.oc > a.oc ? b : a), grupos[0]) : null;
    const resto = grupos.filter((g) => g !== chefe).sort((a, b) => b.oc - a.oc), cabem = Math.max(3, Math.floor(W / 165));
    const nafrente = chefe ? (cabem < 5 ? 0 : 2 * Math.floor((cabem - 1.6) / 2)) : cabem, filas = [[]];
    resto.slice(0, nafrente).forEach((g, i) => (i % 2 ? filas[0].push(g) : filas[0].unshift(g)));
    if (chefe) filas[0].splice(Math.ceil(filas[0].length / 2), 0, chefe);
    const atras = chefe && cabem >= 5 ? 2 * Math.max(1, Math.floor((W - Math.min(620, W * 0.3)) / 236)) : cabem;      // atrás, o meio fica livre: é do chefe
    for (let i = nafrente; i < resto.length; i += atras) filas.push(resto.slice(i, i + atras));
    const so = filas.length === 1, out = new Map();
    filas.forEach((f, n) => {
      if (n && chefe && cabem >= 5) {
        const lado = (W - Math.min(620, W * 0.3)) / 2, m = [f.filter((_, i) => i % 2 === 0), f.filter((_, i) => i % 2)];
        m.forEach((l, d) => l.forEach((g, i) => { const cel = lado / l.length, larg = Math.min(cel, 300), forca = Math.log(g.oc + 1) / Math.log(max + 1); out.set(g.cat, { x: (d ? W - lado : 0) + cel * (i + 0.5), larg, alt: Math.min(H * (0.24 + 0.06 * forca), larg * 1.6), fila: n, chefe: false, forca }); }));
        return;
      }
      const peso = (g) => (g === chefe ? 2.4 : 1), vao = (W - 16) / f.reduce((s, g) => s + peso(g), 0); let x = 8;
      for (const g of f) {
        const larg = Math.min(vao * peso(g), g === chefe ? 620 : 330), cel = vao * peso(g), forca = Math.log(g.oc + 1) / Math.log(max + 1);
        const alt = g === chefe ? Math.min(H * 0.62, larg * 1.5, W * 0.95) : Math.min(H * (so ? 0.34 + 0.12 * forca : n ? 0.2 + 0.05 * forca : 0.31 + 0.08 * forca), larg * 1.7);
        out.set(g.cat, { x: x + cel / 2, larg, alt, fila: n, chefe: g === chefe, forca }); x += cel;
      }
    });
    return out;
  }
  const nivelLavaY = () => C.H * (0.78 - C.lava * (C.filas ? 0.05 : 0.14));
  /** Linha onde a lava (ou a pedra) corta o corpo. Na frente é a lava; cada fila de trás fica numa pedra mais alta. */
  const linha = (v) => (v.fila && C.filas ? nivelLavaY() - C.H * 0.22 - (v.fila - 1) * (C.filas > 1 ? Math.max(60, (nivelLavaY() - C.H * 0.22 - C.borda - 165) / (C.filas - 1)) : 0) : v.fila ? nivelLavaY() - C.H * (0.03 + 0.2 * (v.fila - 1)) - C.H * 0.13 : nivelLavaY() + C.H * 0.07);
  /** Fúria: repetição, gravidade e a taxa de erros do dia. Fosso calmo descansa mais; fosso fervendo não para. */
  const furia = (v) => entre(0.1 + 0.3 * v.forca + 0.08 * v.sev + 0.45 * C.lava + v.raiva * 0.6, 0.12, 1.35);

  window.renderTartaroVivo = function (el, { erros, tar }) {
    if (!el.querySelector(".tartaro-vivo")) montar(el);
    const agora = Date.now() / 1000, evs = juntar(mudancas(C.antes, erros, agora, C.lido)), primeira = !C.antes;
    C.antes = foto(erros); C.erros = erros; C.lido = agora; C.tar = tar;
    const grupos = C.grupos = agrupar(erros), ids = new Set(grupos.map((g) => g.cat)), nasceram = new Set(evs.filter((e) => e.tipo === "nasceu").map((e) => e.cat));
    pintarBorda(grupos); medir();
    const lugar = arrumar(grupos, C.W, C.H); let i = 0;
    for (const g of grupos) {
      const horas = Math.max(0, (agora - g.desde) / 3600), fundo = Number.isFinite(horas) ? Math.min(1, Math.log1p(horas) / Math.log1p(24 * 14)) : 0, novo = !C.vil.has(g.cat);
      const v = C.vil.get(g.cat) || { px: 0, py: 0, vx: 0, vy: 0, lean: 0, fase: "respira", tf: sorte(0.2, 2.5), dir: 1, esf: 0, tens: 0, raiva: 0, luz: 0, modo: "", semente: Math.random() * 9, el: criarVilao(g.cat), espera: primeira ? i++ * 0.16 : 0 };
      Object.assign(v, g, lugar.get(g.cat), { fundo });
      if (novo && !parado()) { v.modo = "cai"; v.py = -C.H * 1.1; v.vy = 120; v.novo = nasceram.has(g.cat); }
      C.vil.set(g.cat, v); pintarVilao(v); if (novo || !v.el.isConnected) C.no.append(v.el);
    }
    for (const [cat, v] of C.vil) if (!ids.has(cat)) {      // sem erro aberto: livre se o log diz "resolvido"; senão só sai da vista
      C.vil.delete(cat); v.el.remove();
      if (!parado() && evs.some((e) => e.tipo === "resolveu" && e.cat === cat)) libertar(v);
    }
    evs.forEach(animar); pintarNumeros(tar, erros, grupos);
    C.vitoria = !grupos.length && !Number(tar.erros_abertos ?? 0);
    buscarTaxa(tar, erros, grupos); C.cena.acorda();
  };

  function montar(el) {
    el.innerHTML = `<section class="palco-cheio tartaro-vivo"><div class="tar-palco">
      <video src="/static/olimpo/fundo/tartaro-lava.mp4" poster="/static/olimpo/fundo/tartaro-lava.jpg" muted loop playsinline preload="none" aria-hidden="true" tabindex="-1"></video>
      <canvas aria-hidden="true"></canvas></div>
      <div class="tar-borda"><dl class="tar-num"></dl><div class="tar-donos"></div><dl class="tar-num"></dl></div><p class="tar-vazio" hidden></p><p class="tar-nota" role="status"></p>${window.botaoRegistros("Registros e filtros")}</section>`;
    C.no = el.querySelector(".tartaro-vivo"); C.p = window.Palco.particulas(420); C.tex = new Image(); C.tex.onload = () => { if (parado()) C.cena.acorda(); }; C.tex.src = "/static/olimpo/fundo/tartaro-lava.jpg";
    for (const v of C.vil.values()) C.no.append(v.el);
    C.cena = window.Palco.cena({ nome: "Tártaro", canvas: C.no.querySelector("canvas"), video: C.no.querySelector("video"), quadro });
    if (window.ResizeObserver) new ResizeObserver(() => { if (!C.no.isConnected || (C.no.clientWidth === C.W && C.no.clientHeight === C.H)) return; medir(); const l = arrumar(C.grupos, C.W, C.H); for (const v of C.vil.values()) if (l.has(v.cat)) { Object.assign(v, l.get(v.cat)); pintarVilao(v); } C.cena.acorda(); }).observe(C.no);
  }
  function medir() {      // tela estreita: mais filas pedem um fosso mais alto
    const cabem = Math.max(3, Math.floor(C.no.clientWidth / 165)); C.borda = C.no.querySelector(".tar-borda").offsetHeight; C.filas = cabem < 5 ? Math.ceil((C.grupos.length - 1) / cabem) : 0;
    C.no.style.minHeight = C.filas > 0 ? `${Math.round((C.borda + 165 + (C.filas - 1) * 215) / 0.5)}px` : ""; C.W = C.no.clientWidth; C.H = C.no.clientHeight;
    C.ancoras = new Map([...C.no.querySelectorAll(".tar-donos button")].map((b) => { const r = b.getBoundingClientRect(), o = C.no.getBoundingClientRect(); return [b.dataset.dono, { b, x: r.left - o.left + r.width / 2, y: C.borda }]; }));
  }

  // ---- corpo: 13 figuras em 8 poses e 2 retratos recortados; a idade escurece uma vez, não a cada quadro
  const imgs = new Map();
  function imagem(cat) {
    if (!imgs.has(cat)) { const i = new Image(); i.onload = () => { if (parado() && C.cena) C.cena.acorda(); }; i.src = `/static/olimpo/vilao/${cat}.webp`; imgs.set(cat, i); }
    return imgs.get(cat);
  }
  function corpoDe(v) {
    const nivel = Math.round(v.fundo * 3), i = imagem(v.cat);
    if (v.tinta && v.tinta.nivel === nivel) return v.tinta;
    if (!i.complete || !i.naturalWidth || (!parado() && C.tingiu)) return v.tinta || null;      // um por quadro: a chegada não engasga
    C.tingiu = 1;
    const q = RETRATO.has(v.cat) ? 1 : 8, lado = Math.min(i.naturalHeight, v.chefe ? 512 : 288), k = document.createElement("canvas"); k.width = lado * q; k.height = lado;
    const c = k.getContext("2d"); c.drawImage(i, 0, 0, lado * q, lado); c.globalCompositeOperation = "source-atop"; c.fillStyle = `rgba(16,3,3,${nivel * 0.13})`; c.fillRect(0, 0, k.width, lado);
    const f = v.tinta = { nivel, k, q, lado }; if (window.createImageBitmap) Promise.all(Array.from({ length: q }, (_, n) => createImageBitmap(k, n * lado, 0, lado, lado))).then((b) => { f.poses = b; f.k = null; }, () => {});      // uma imagem fixa por pose: fatiar a tira custava 40 ms com o fosso cheio
    return f;
  }
  function criarVilao(cat) {
    const b = document.createElement("button"), [nome, erro] = VILOES[cat];
    b.type = "button"; b.className = "vilao"; b.dataset.cat = cat;
    b.innerHTML = `<span class="vil-nome"><span class="vil-placa"></span><b>${nome}</b><small>${erro}</small></span>`;
    b.onclick = () => abrirLista(`${nome}: ${erro}`, (e) => catDe(e) === cat);
    b.onpointerenter = () => { const v = C.vil.get(cat); if (v && !v.modo) { v.fase = "agacha"; v.tf = 0.12; v.luz = Math.max(v.luz, 0.5); } };      // provocou, ele reage
    return b;
  }
  function pintarVilao(v) {
    const donos = [...v.donos].sort((a, b) => b[1] - a[1]), n = v.causas.size;
    v.dono = donos[0][0]; v.el.dataset.sev = v.sev; v.el.classList.toggle("chefe", v.chefe); v.el.style.setProperty("--cor", corReal(v.dono));
    v.el.querySelector(".vil-placa").textContent = milhar(v.oc);
    const [nome, erro] = VILOES[v.cat], quem = donos.map(([d]) => nomeDe(d)).join(", ");
    v.el.title = `${nome}, ${erro}: ${milhar(v.oc)} ocorrência(s) de ${n} causa(s) aberta(s), severidade ${SEV_NOME[v.sev]}, há ${Number.isFinite(v.desde) ? ago(v.desde) : "?"}. Agentes: ${quem}`;
    v.el.setAttribute("aria-label", v.el.title); v.pos = ""; posicionar(v);
  }
  function posicionar(v) {      // o alvo do clique fica firme; quem se debate é o corpo no canvas
    const y = linha(v), p = `${v.x.toFixed(0)},${y.toFixed(0)},${v.alt.toFixed(0)}`; if (v.pos === p) return; v.pos = p;
    v.el.style.cssText += `;width:${Math.min(v.larg, v.alt * 1.05).toFixed(0)}px;height:${(v.alt * 0.8 + 20).toFixed(0)}px;transform:translate(${v.x.toFixed(1)}px,${(y - v.alt * 0.8).toFixed(1)}px) translateX(-50%)`;
  }

  function pintarBorda(grupos) {
    const donos = new Map(); grupos.forEach((g) => g.donos.forEach((q, d) => donos.set(d, (donos.get(d) || 0) + q)));
    const lista = [...donos].sort((a, b) => b[1] - a[1]), max = Math.max(3, Math.floor((C.no.clientWidth - (C.no.clientWidth > 900 ? 640 : 0)) / 78)), borda = C.no.querySelector(".tar-donos");
    const html = lista.slice(0, max).map(([d, q]) => `<button type="button" data-dono="${esc(d)}" title="${esc(nomeDe(d))}: ${milhar(q)} ocorrência(s) em aberto">${medalhao(d, { icone: String(nomeDe(d))[0].toUpperCase(), tam: 52, cor: /^[\w-]+$/.test(d) ? corVar(d) : "" })}<b>${esc(nomeDe(d))}</b></button>`).join("") + (lista.length > max ? `<span>+${lista.length - max}</span>` : "");
    if (borda.dataset.html !== html) {      // quem não mudou fica no lugar: a reação em curso não é cortada
      borda.dataset.html = html; borda.innerHTML = html;
      borda.querySelectorAll("button").forEach((b) => { b.onclick = () => abrirLista(`Erros abertos: ${nomeDe(b.dataset.dono)}`, (e) => donoDe(e) === b.dataset.dono); });
    }
  }
  function pintarNumeros(tar, erros, grupos) {
    const abertos = Number(tar.erros_abertos ?? 0), vistos = erros.filter((e) => e.status !== "resolvido").length, graves = erros.filter((e) => e.status !== "resolvido" && (SEV[e.severidade] ?? 1) > 1).length;
    const dentro = C.taxa != null && C.taxa <= C.meta, n = (r, x, c) => `<div><dd class="lapidado${x === "sem dados ainda" ? " sem-dado" : ""}"${c ? ` style="color:var(--${c})"` : ""}>${x}</dd><dt>${r}</dt></div>`, [a, b] = C.no.querySelectorAll(".tar-num");
    a.innerHTML = n(`erros em 24 h, meta ${C.meta}`, C.taxa == null ? (C.taxaT ? "sem dados ainda" : "…") : milhar(C.taxa), C.taxa == null ? "" : dentro ? "ok" : "bad") + n("erros abertos", milhar(abertos));
    b.innerHTML = n(vistos < abertos ? "graves no fosso" : "graves abertos", milhar(graves)) + n("no histórico", milhar(tar.total_ocorrencias));
    C.no.querySelector("[role=status]").textContent = vistos < abertos ? `O fosso mostra ${milhar(vistos)} dos ${milhar(abertos)} erros abertos: os que mudaram por último.` : "";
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
  const ancora = (dono, x) => (C.ancoras && C.ancoras.get(dono)) || { b: null, x, y: C.borda };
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
      if (ev.tipo === "resolveu") { C.voos.push({ sobe: 1, dono: ev.dono, x: v.x, y: linha(v) - v.alt * 0.5, t: 0, dur: 2.4 }); ouro(v.x, linha(v) - v.alt * 0.4, v.alt * 0.3, 30); }      // só parte do grupo: uma alma sai e ele encolhe
      else if (v.modo !== "cai") C.voos.push({ v, dono: ev.dono, n: ev.n, novo: ev.tipo === "nasceu", t: 0, dur: ev.tipo === "nasceu" ? 1.1 : 0.85, cor: corReal(ev.dono) });
      C.cena.acorda();
    }, i * 260);
  }
  const faisca = (x, y, cor, n, f = 1) => { for (let i = 0; i < n; i++) { const a = sorte(-Math.PI, 0), k = sorte(80, 330) * f; C.p.nasce({ x, y, vx: Math.cos(a) * k, vy: Math.sin(a) * k, g: 420, r: sorte(1.2, 3.4), dur: sorte(0.4, 1.2), cor }); } };
  const ouro = (x, y, r, n) => { for (let i = 0; i < n; i++) { const a = sorte(0, 6.28), d = Math.sqrt(Math.random()) * r; C.p.nasce({ x: x + Math.cos(a) * d, y: y + Math.sin(a) * d, vx: sorte(-14, 14), vy: sorte(-190, -60), g: -30, r: sorte(1.6, 4), t: -sorte(0, 0.9), dur: sorte(1.4, 2.8), cor: i % 4 ? "#ffcf5a" : "#fff0c0", onda: sorte(4, 12) }); } };
  function libertar(v) {
    reagir(v.dono, "resolveu"); C.abalo = Math.min(12, C.abalo + 6);
    for (const l of [-1, 1]) { const p = corrente(v, l); for (let i = 0; i < 12; i++) { const [x, y] = p(i / 12); C.pedras.push({ x, y, a: sorte(0, 6), va: sorte(-9, 9), vx: sorte(-190, 190), vy: sorte(-330, -40), t: 0, e: espessura(v) }); } const a = argola(v, l); faisca(a[0], a[1], "#ffe0a0", 26, 1.2); }      // a corrente arrebenta elo por elo
    C.ondas.push({ x: v.x, y: linha(v), r: v.alt * 0.3, cor: "#ffd260", t: 0, dur: 1.2, chao: 1 }); ouro(v.x, linha(v) - v.alt * 0.35, v.alt * 0.35, 120); v.vy = 0; C.soltos.push({ v, t: 0 });
  }
  function impacto(v) {      // bateu na lava: espirra, treme e já arma o bote para sair
    const y = linha(v), f = v.alt / 260; v.modo = ""; v.py = v.alt * 0.12; v.vy = 0; v.luz = 1; v.raiva = Math.max(v.raiva, v.novo ? 1 : 0.3); v.fase = "agacha"; v.tf = 0.22; C.abalo = Math.min(14, C.abalo + (v.novo ? 9 : 4) + v.sev);
    faisca(v.x, y, "#ffb347", v.novo ? 60 : 18, 1.4 * f); faisca(v.x, y, FOGO[v.sev].fora, v.novo ? 34 : 10, f);
    C.ondas.push({ x: v.x, y, r: v.alt * 0.2, cor: "#ff7a2a", t: 0, dur: 0.9, chao: 1 }, { x: v.x, y, r: v.alt * 0.1, cor: "#ffd9a0", t: -0.12, dur: 0.8, chao: 1 }); if (v.novo) reagir(v.dono, "nasceu");
  }

  // ---- a luta de cada um: respira, agacha, puxa a corrente até o tranco, cansa
  const espessura = (v) => 2.6 + Math.min(8, Math.log10(v.oc + 1) * 2.4) * (v.chefe ? 1.15 : 0.8);      // engrossa com a repetição
  const folga = (v) => v.alt * (0.12 + 0.07 * Math.min(1, furia(v)));      // até onde a corrente deixa ir
  function mover(v, dt, t) {
    v.luz *= Math.exp(-dt * 1.8); v.raiva *= Math.exp(-dt * 0.07); v.altV = (v.altV || v.alt) + (v.alt - (v.altV || v.alt)) * Math.min(1, dt * 2); posicionar(v);
    if (v.espera > 0) { v.espera -= dt; return; }
    if (v.modo === "cai") {
      v.vy = Math.min(1500, v.vy + 1700 * dt); v.py += v.vy * dt; v.lean = Math.sin(t * 9 + v.semente) * 0.25;
      const y = linha(v) + v.py; for (let i = 0; i < 4; i++) C.p.nasce({ x: v.x + sorte(-1, 1) * v.alt * 0.28, y: y - v.alt * sorte(0.2, 0.9), vx: sorte(-30, 30), vy: sorte(-60, 40), g: 60, r: sorte(1.6, 4.6), dur: sorte(0.5, 1.2), cor: i % 2 ? "#ffb347" : "#ff5a1c" });      // rastro de brasas
      if (v.py >= 0) impacto(v); return;
    }
    const f = furia(v), h = v.alt; v.tf -= dt;
    if (v.tf <= 0) {
      if (v.fase === "respira") { v.fase = "agacha"; v.tf = sorte(0.25, 0.45); v.dir = sorte(-1, 1); }
      else if (v.fase === "agacha") { v.fase = "puxa"; v.tf = sorte(0.7, 1.2) + 1.5 * f; const y = linha(v); if (!v.fila) for (let i = 0; i < 5; i++) C.p.nasce({ x: v.x + sorte(-0.3, 0.3) * h, y, vx: sorte(-60, 60), vy: sorte(-190, -70), g: 380, r: sorte(1.6, 3.6), dur: 0.9, cor: "#ff8a2a" }); }
      else if (v.fase === "puxa") { v.fase = "cansa"; v.tf = sorte(0.35, 0.7); }
      else { v.fase = "respira"; v.tf = sorte(0.3, 0.7) + Math.max(0, 1 - f) * sorte(1.2, 4.2); }
    }
    const puxa = v.fase === "puxa", lim = folga(v), s = v.semente;
    const ax = puxa ? v.dir * h * 0.1 + Math.sin(t * (7 + 5 * f) + s) * h * 0.07 * f : v.fase === "agacha" ? -v.dir * h * 0.03 : Math.sin(t * 0.9 + s) * h * 0.018;
    const ay = puxa ? -lim * (1.05 + 0.45 * Math.sin(t * (8 + 6 * f) + s * 2)) : v.fase === "agacha" ? h * 0.055 : v.fase === "cansa" ? h * 0.035 : Math.sin(t * 1.7 + s) * h * 0.008;
    const k = puxa ? 150 : 70, d = puxa ? 11 : 9; v.vx += ((ax - v.px) * k - v.vx * d) * dt; v.vy += ((ay - v.py) * k - v.vy * d) * dt; v.px += v.vx * dt; v.py += v.vy * dt;
    let bateu = 0; if (-v.py > lim) { bateu = -v.vy; v.py = -lim; v.vy *= -0.35; } if (Math.abs(v.px) > h * 0.13) { bateu = Math.max(bateu, Math.abs(v.vx)); v.px = Math.sign(v.px) * h * 0.13; v.vx *= -0.35; }
    v.tens = Math.max(entre(-v.py / lim, 0, 1) ** 2, v.tens - dt * 3);
    if (bateu > h * 0.22) {      // o tranco: a corrente estica, range e solta faísca na argola
      v.tens = 1; const forte = entre(bateu / h, 0.2, 1.4); if (v.chefe) C.abalo = Math.min(5, C.abalo + forte * 1.6);
      for (const l of [-1, 1]) if (l === Math.sign(v.px) * -1 || forte > 0.6) { const [x, y] = argola(v, l); faisca(x, y, "#ffe2a4", Math.round(5 + 9 * forte), 0.55 + 0.5 * forte); C.ondas.push({ x, y, r: 5, cor: "#fff0c8", t: 0, dur: 0.22 }); }
    }
    v.esf += ((puxa ? 1 : v.fase === "agacha" ? 0.35 : 0) - v.esf) * Math.min(1, dt * 7);
    v.lean += (v.px / h * 1.5 + (puxa ? Math.sin(t * 11 + s) * 0.06 * f : Math.sin(t * 0.8 + s) * 0.03) - v.lean) * Math.min(1, dt * 9);
  }

  // ---- desenho
  /** Posição de um ponto do corpo: k = altura (0 nos pés, 1 na cabeça). Os pés ficam presos; a cabeça vai longe. */
  function ponto(v, k, t) {
    const h = v.altV || v.alt, solto = v.modo === "cai" || v.livre;
    return [v.x + v.px * (0.25 + 0.75 * k) + v.lean * h * k * k * 0.42 + Math.sin(t * (1.9 + v.esf * 5) + k * 2.8 + v.semente) * h * (0.011 + 0.017 * v.esf) * k, linha(v) + h * (0.17 + 0.07 * v.fundo) + v.py * (solto ? 1 : 0.3 + 0.7 * k) - k * h * (1 + 0.05 * v.esf + 0.012 * Math.sin(t * 1.7 + v.semente))];
  }
  function corpo(c, v, t, alfa = 1) {
    const b = corpoDe(v); if (!b) return; const h = v.altV || v.alt, N = v.chefe ? 32 : 18, d = c.getTransform().a;      // faixas em pixel inteiro: sem emenda
    if (b.q === 1 && !v.livre) { const [x, y] = ponto(v, 0.45, t); c.globalAlpha = alfa * 0.8; c.drawImage(sombra(), x - h * 0.46, y - h * 0.52, h * 0.92, h * 1.04); }      // retrato: fumaça escura por trás, para a chama não atravessar
    v.q = (v.q || v.semente) + (v.dt || 0) * (3.5 + v.esf * 9 + v.raiva * 3); const q = Math.floor(v.q) % 14, i = b.q === 1 ? 0 : q < 8 ? q : 14 - q;
    const faixas = () => { let y0 = Math.round(ponto(v, 0, t)[1] * d) / d; for (let j = 0; j < N; j++) { const k0 = j / N, k1 = (j + 1) / N, x = ponto(v, k0 + 0.5 / N, t)[0], y1 = Math.round(ponto(v, k1, t)[1] * d) / d, l = h * (1 + 0.022 * Math.sin(t * 1.7 + v.semente) * Math.sin(Math.PI * k0) + 0.03 * v.esf * k0); c.drawImage(b.poses ? b.poses[i] : b.k, b.poses ? 0 : i * b.lado, b.lado * (1 - k1), b.lado, b.lado / N, x - l / 2, y1, l, y0 - y1); y0 = y1; } };
    c.globalAlpha = alfa; faixas();
    const quente = Math.min(0.6, v.esf * 0.22 + v.luz * 0.5 + v.raiva * 0.12); if (quente > 0.06) { c.globalCompositeOperation = "lighter"; c.globalAlpha = alfa * quente; faixas(); c.globalCompositeOperation = "source-over"; }      // o esforço esquenta o corpo
    c.globalAlpha = 1;
  }
  let fumaca = null;
  function sombra() {
    if (!fumaca) { fumaca = document.createElement("canvas"); fumaca.width = fumaca.height = 128; const c = fumaca.getContext("2d"), g = c.createRadialGradient(64, 64, 8, 64, 64, 64); g.addColorStop(0, "rgba(14,4,3,1)"); g.addColorStop(0.55, "rgba(16,4,3,.85)"); g.addColorStop(1, "rgba(16,4,3,0)"); c.fillStyle = g; c.fillRect(0, 0, 128, 128); }
    return fumaca;
  }
  const argola = (v, l) => [v.x + l * Math.min(v.larg * 0.44, v.alt * 0.5), linha(v) + v.alt * (v.fila ? 0.02 : 0.045)];
  /** Corrente do lado l: da argola na pedra até o corpo. Frouxa, faz barriga; esticada, fica reta e vibra. */
  function corrente(v, l, t = 0) {
    const [ax, ay] = argola(v, l), [bx, by] = ponto(v, 0.5, t), x1 = bx + l * v.alt * 0.13, y1 = by, mx = (ax + x1) / 2, my = (ay + y1) / 2, dx = x1 - ax, dy = y1 - ay, d = Math.hypot(dx, dy) || 1;
    const barriga = (1 - v.tens) * v.alt * 0.2, vibra = v.tens * Math.sin(t * 70 + l) * 2.6, qx = mx + (-dy / d) * vibra * 2, qy = my + barriga + (dx / d) * vibra * 2;
    return (k) => [(1 - k) * (1 - k) * ax + 2 * k * (1 - k) * qx + k * k * x1, (1 - k) * (1 - k) * ay + 2 * k * (1 - k) * qy + k * k * y1];
  }
  function riscar(c, v, l, t) {
    const p = corrente(v, l, t), e = v.esp = (v.esp || espessura(v)) + (espessura(v) - (v.esp || espessura(v))) * 0.08, elo = 5 + e * 1.35, z = v.tens;
    const traco = (cor, w, tr, off) => { c.strokeStyle = cor; c.lineWidth = w; c.setLineDash(tr); c.lineDashOffset = off; c.stroke(); };
    c.beginPath(); for (let i = 0; i <= 12; i++) { const [x, y] = p(i / 12); i ? c.lineTo(x, y) : c.moveTo(x, y); }
    c.lineCap = "round"; traco("#0d0403", e * 2, [elo * 0.55, elo * 1.45], 0);
    traco(`rgb(${150 + 105 * z},${116 + 84 * z},${84 + 36 * z})`, e * 1.35, [elo * 0.55, elo * 1.45], 0); traco("#24100a", e * 0.5, [elo * 0.55, elo * 1.45], 0);
    traco(`rgb(${116 + 139 * z},${84 + 90 * z},${56 + 40 * z})`, e * 0.55, [elo * 0.95, elo * 1.05], -elo * 0.78); c.setLineDash([]); c.lineCap = "butt";
    const [x, y] = p(0), r = 5 + e * 1.5; c.strokeStyle = "#0d0403"; c.lineWidth = e + 3; c.beginPath(); c.ellipse(x, y, r, r * 0.8, 0, 0, 7); c.stroke(); c.strokeStyle = z > 0.5 ? "#ffd592" : "#a07c52"; c.lineWidth = e; c.stroke();
    if (z > 0.4) window.Palco.aura(c, x, y, r * 3, "#ffa040", (z - 0.4) * 0.8);
  }
  /** Pedra onde moram os das filas de trás: contorno fixo por vilão, com a borda acesa pela lava. */
  function pedra(c, v) {
    const y = linha(v), l = v.larg * 0.56, f = nivelLavaY() + 30; if (!v.pedra) v.pedra = Array.from({ length: 9 }, (_, i) => Math.sin(v.semente * 7 + i * 2.3) * 0.5 + 0.5);
    c.beginPath(); c.moveTo(v.x - l * 1.25, f); v.pedra.forEach((n, i) => c.lineTo(v.x + (-1 + i / 4) * l * (1 - 0.06 * n), y + (i === 0 || i === 8 ? 26 : 4) + n * 12)); c.lineTo(v.x + l * 1.25, f); c.closePath();
    const g = c.createLinearGradient(0, y, 0, f); g.addColorStop(0, "#1b0a08"); g.addColorStop(0.55, "#160605"); g.addColorStop(1, "#6b1c08"); c.fillStyle = g; c.fill(); }

  function quadro(c, W, A, dt, t) {
    C.tingiu = 0; const { aura, fogo } = window.Palco, q = C.cena ? C.cena.q : 1, H = C.H, alvo = nivelLava(C.taxa, C.meta);
    C.lava += (alvo - C.lava) * (dt ? Math.min(1, dt * 1.1) : 1); const topo = nivelLavaY();
    const s = c.createLinearGradient(0, 0, 0, H); s.addColorStop(0, "rgba(8,2,2,.72)"); s.addColorStop(0.5, "rgba(14,3,2,.5)"); s.addColorStop(1, "rgba(20,4,2,.1)"); c.fillStyle = s; c.fillRect(0, 0, W, H);
    if (C.dentro || C.vitoria) {      // dentro da meta o céu clareia; fosso vazio enche de luz
      const g = c.createLinearGradient(0, C.borda * 0.6, 0, C.vitoria ? H : H * 0.55); g.addColorStop(0, "rgba(255,196,96,.8)"); g.addColorStop(1, C.vitoria ? "rgba(150,84,20,.16)" : "rgba(255,170,70,0)"); c.globalCompositeOperation = "lighter"; c.fillStyle = g; c.fillRect(0, 0, W, H); c.fillStyle = "#ffdf9a";
      for (let i = 0; i < 7; i++) { const x = ((i + 0.5) / 7) * W + Math.sin(t * 0.25 + i * 2) * 40; c.globalAlpha = (C.vitoria ? 0.12 : 0.05) + 0.04 * Math.sin(t * 0.7 + i); c.beginPath(); c.moveTo(x - 20, 0); c.lineTo(x + 20, 0); c.lineTo(x + 170, H); c.lineTo(x - 90, H); c.fill(); }
      c.globalCompositeOperation = "source-over"; c.globalAlpha = 1; if (C.vitoria && dt && Math.random() < dt * 30) C.p.nasce({ x: sorte(0, W), y: H, vy: sorte(-110, -40), r: sorte(1.4, 3.4), dur: sorte(4, 7), cor: "#ffd260", onda: 9 });
    }
    const vs = [...C.vil.values()].sort((a, b) => b.fila - a.fila || a.chefe - b.chefe); for (const v of vs) { v.dt = dt; if (dt) mover(v, dt, t); else { v.modo = ""; v.py = v.px = v.lean = 0; v.esf = 0.3; v.tens = 0.3; v.altV = v.alt; posicionar(v); } }
    const atras = vs.filter((v) => v.fila), frente = vs.filter((v) => !v.fila);
    const chama = (v) => { const f = FOGO[v.sev], h = v.altV || v.alt, e = 0.75 + 0.5 * v.esf + 0.3 * v.raiva, y = linha(v); c.globalCompositeOperation = "lighter"; aura(c, v.x + v.px, y - h * 0.38, h * (0.6 + 0.12 * v.esf), f.fora, 0.3 + 0.14 * v.esf); fogo(c, v.x + v.px * 0.6, y - h * 0.12, h * 0.34, h * (0.45 + f.alt) * e, RETRATO.has(v.cat) ? "#c8481a" : f.dentro, f.fora, t * (0.8 + v.sev * 0.14 + v.esf * 0.25), Math.round(f.n * (v.chefe ? 1.1 : 0.7) * (0.5 + 0.5 * q)), v.semente); c.globalCompositeOperation = "source-over"; };
    const vilao = (v) => { chama(v); corpo(c, v, t); if (v.luz > 0.03) { c.globalCompositeOperation = "lighter"; aura(c, v.x, linha(v) - v.alt * 0.4, v.alt * 0.6, "#ff8a3a", v.luz * 0.5); c.globalCompositeOperation = "source-over"; } if (v.modo !== "cai") { riscar(c, v, -1, t); riscar(c, v, 1, t); } };
    for (const v of atras) pedra(c, v);
    for (const v of atras) vilao(v);
    for (const v of atras) { const y = linha(v), l = v.larg * 0.5; const g = c.createLinearGradient(0, y - 6, 0, y + v.alt * 0.3); g.addColorStop(0, "rgba(22,7,5,0)"); g.addColorStop(0.35, "#1a0806"); g.addColorStop(1, "#1a0806"); c.fillStyle = g; c.beginPath(); c.ellipse(v.x, y + v.alt * 0.2, l, v.alt * 0.19, 0, 0, 7); c.fill(); }      // a beira da pedra cobre os pés
    lava(c, W, H, topo, t, 1, 0);
    if (dt && C.taxa != null) ferver(dt, W, topo, q);
    for (const v of frente) vilao(v);
    lava(c, W, H, topo + H * 0.075, t + 9, 0.94, 1);
    c.globalCompositeOperation = "lighter"; for (const v of frente) if (v.modo !== "cai") aura(c, v.x + v.px * 0.4, linha(v) + 8, v.alt * 0.36, "#ffb040", 0.42 + 0.3 * v.esf); c.globalCompositeOperation = "source-over";
    // livre: a corrente já arrebentou; ele sobe inteiro, em luz dourada, e some no alto
    C.soltos = C.soltos.filter((o) => { const v = o.v; o.t += dt; const k = o.t / 3; if (k >= 1) return false; v.livre = 1; v.dt = dt; v.vy -= 210 * dt; v.py += v.vy * dt; v.esf = 0.5; v.lean = Math.sin(t * 2) * 0.05; v.luz = 1; const y = linha(v) + v.py - v.alt * 0.4;
      c.globalCompositeOperation = "lighter"; for (let i = 3; i > 0; i--) { const l = v.alt * (0.16 + i * 0.1), g = c.createLinearGradient(0, 0, 0, H * 0.9); g.addColorStop(0, "rgba(255,220,130,.5)"); g.addColorStop(1, "rgba(255,190,70,0)"); c.globalAlpha = Math.sin(k * Math.PI) * 0.45; c.fillStyle = g; c.beginPath(); c.moveTo(v.x - l * 0.6, 0); c.lineTo(v.x + l * 0.6, 0); c.lineTo(v.x + l * 1.4, H * 0.9); c.lineTo(v.x - l * 1.4, H * 0.9); c.fill(); }
      aura(c, v.x, y, v.alt * 0.8, "#ffc64a", 0.8 * (1 - k * k)); c.globalCompositeOperation = "source-over"; corpo(c, v, t, 1 - k * k); if (dt) ouro(v.x, y + v.alt * 0.3, v.alt * 0.25, 2); return true; });
    C.pedras = C.pedras.filter((o) => { o.t += dt; if (o.t > 1.8) return false; o.vy += 700 * dt; o.x += o.vx * dt; o.y += o.vy * dt; o.a += o.va * dt; c.save(); c.translate(o.x, o.y); c.rotate(o.a); c.globalAlpha = 1 - o.t / 1.8; c.strokeStyle = "#ffdf9c"; c.lineWidth = o.e * 0.6; c.beginPath(); c.ellipse(0, 0, o.e * 1.6, o.e * 0.9, 0, 0, 7); c.stroke(); c.restore(); return true; });
    C.ondas = C.ondas.filter((o) => { o.t += dt; const k = o.t / o.dur; if (k >= 1) return false; if (k < 0) return true; const r = o.r * (1 + suave(k) * 3.4); c.globalAlpha = (1 - k) * 0.95; c.strokeStyle = o.cor; c.lineWidth = Math.min(9, o.r) * (1 - k) + 1; c.beginPath(); c.ellipse(o.x, o.y, r, o.chao ? r * 0.26 : r, 0, 0, 7); c.stroke(); return true; });
    C.voos = C.voos.filter((o) => voar(c, o, dt, t));
    c.globalCompositeOperation = "lighter"; C.p.desenha(c, dt); c.globalCompositeOperation = "source-over";
    C.textos = C.textos.filter((o) => { o.t += dt; const k = o.t / 1.7; if (k >= 1) return false; c.globalAlpha = 1 - k * k; c.font = `700 ${34 + 10 * (1 - k)}px Cinzel, serif`; c.textAlign = "center"; c.lineWidth = 6; c.strokeStyle = "#1a0705"; c.fillStyle = "#ffe3a8"; c.strokeText(o.s, o.x, o.y - k * 60); c.fillText(o.s, o.x, o.y - k * 60); return true; });
    c.globalAlpha = 1;
    // tremor: rajadas curtas cuja força vem da taxa; tranco e impacto somam. Só o cenário treme, os nomes ficam firmes
    if (dt) { C.abalo *= Math.exp(-dt * 3.6); const raj = Math.max(0, Math.sin(t * 1.1) * Math.sin(t * 0.37 + 1)) * C.lava * C.lava * 2.6, f = raj + C.abalo; C.no.querySelector(".tar-palco").style.transform = f > 0.15 ? `translate(${(Math.sin(t * 47) * f).toFixed(1)}px,${(Math.cos(t * 39) * f * 0.7).toFixed(1)}px)` : ""; }
  }
  /** Brasas, bolhas e jatos de lava: tudo na medida da taxa de erros. */
  function ferver(dt, W, topo, q) {
    const n = (0.05 + C.lava * C.lava) * 60 * dt * q; for (let i = Math.floor(n + Math.random()); i > 0; i--) C.p.nasce({ x: sorte(0, W), y: topo + sorte(0, 90), vx: sorte(-18, 18), vy: sorte(-190, -50), g: -8, r: sorte(1, 3.4), dur: sorte(2, 4.6), cor: Math.random() < 0.3 ? "#ffd27a" : "#ff7a24", onda: 10 });
    C.bolha -= dt; if (C.bolha > 0) return; C.bolha = sorte(0.5, 1.4) * (1.5 - C.lava * 1.3);
    const x = sorte(0.03, 0.97) * W, y = topo + sorte(0.06, 0.24) * C.H, f = C.lava > 0.6 && Math.random() < 0.4; C.ondas.push({ x, y, r: 7, cor: "#ffcf70", t: 0, dur: 0.8, chao: 1 }); for (let i = f ? 26 : 7; i > 0; i--) C.p.nasce({ x: x + sorte(-6, 6), y, vx: sorte(-50, 50), vy: -sorte(60, f ? 460 : 190), g: 420, r: sorte(1.6, f ? 5 : 3.4), dur: sorte(0.6, 1.4), cor: i % 3 ? "#ff7a1c" : "#ffd070" });
  }
  function voar(c, o, dt, t) {
    const { luz } = window.Palco; o.t += dt; const k = o.t / o.dur; if (k < 0) return true;
    if (o.sobe) {      // alma livre: sobe em espiral até o medalhão de quem respondia por ela
      if (k >= 1) { reagir(o.dono, "resolveu"); return false; }
      const a = ancora(o.dono, o.x), e = suave(k), x = o.x + (a.x - o.x) * e + Math.sin(k * 12) * 16 * (1 - k), y = o.y + (a.y - 10 - o.y) * e;
      luz(c, x, y, 26, "#ffd260", 1 - k * k * 0.6); C.p.nasce({ x, y, vx: sorte(-20, 20), vy: sorte(-10, 40), r: sorte(1.4, 3.2), dur: 1.1, cor: "#ffd260" }); return true;
    }
    const v = o.v, a = ancora(v.dono === o.dono ? v.dono : o.dono, v.x), [bx, by] = ponto(v, 0.7, t);      // a repetição cai do guardião como brasa, bate e enfurece
    if (k >= 1) { v.luz = 1; v.raiva = 1; v.fase = "agacha"; v.tf = 0.12; C.abalo = Math.min(9, C.abalo + 3); faisca(bx, by, o.cor, 20, 0.9); faisca(bx, by, "#ffb347", 16, 1); C.ondas.push({ x: bx, y: by, r: v.alt * 0.12, cor: o.cor, t: 0, dur: 0.6 }); C.textos.push({ s: `+${milhar(o.n)}`, x: v.x, y: linha(v) - v.alt * 0.88, t: 0 }); return false; }
    const e = k * k * 0.7 + k * 0.3; for (let i = 0; i < 9; i++) { const f = Math.max(0, e - i * 0.03); luz(c, a.x + (bx - a.x) * f, a.y + (by - a.y) * f * f, (o.novo ? 24 : 18) - i * 1.6, i ? o.cor : "#fff0c8", 1 - i / 9); }
    return true;
  }
  /** Ladrilho sem emenda da lava, montado uma vez: copiar o vídeo a cada quadro custava 30 ms. */
  function textura() {
    if (C.lad || !C.tex.complete || !C.tex.naturalWidth) return C.lad;
    const k = document.createElement("canvas"), i = C.tex, w = i.naturalWidth, h = i.naturalHeight; k.width = 1536; k.height = 220;
    const c = k.getContext("2d"); for (const e of [1, -1]) { c.setTransform(e, 0, 0, 1, e < 0 ? 1536 : 0, 0); c.drawImage(i, w * 0.34, h * 0.79, w * 0.6, h * 0.2, 0, 0, 769, 220); }
    return (C.lad = k);
  }
  /** Lava em camadas; a altura é a taxa de erros em 24 h contra a meta. Sem dado, só o cenário. */
  function lava(c, W, H, topo, t, alfa, frente) {
    if (C.taxa == null) return;
    const a = 0.5 + C.lava, onda = (x) => topo + (Math.sin(x * 0.011 + t * 0.9) * 8 + Math.sin(x * 0.027 - t * (1 + C.lava)) * 5) * a, tex = textura();
    const crista = () => { c.beginPath(); for (let x = 0; x <= W + 24; x += 24) x ? c.lineTo(x, onda(x)) : c.moveTo(x, onda(x)); };
    c.save(); crista(); c.lineTo(W + 24, H); c.lineTo(0, H); c.closePath(); c.clip(); c.globalAlpha = alfa; c.fillStyle = "#a3260a"; c.fillRect(0, topo - 24, W, H);
    if (tex) { const l = Math.max(1500, W * 1.35), dx = -((t * (frente ? 20 : 10) * a) % l); for (const x of [dx, dx + l]) if (x < W) c.drawImage(tex, x, topo - 20 + Math.sin(t * 0.7) * 4, l + 1, Math.max(H - topo + 26, 90)); }
    const g = c.createLinearGradient(0, topo - 14, 0, H); g.addColorStop(0, "rgba(255,205,90,.95)"); g.addColorStop(0.09, "rgba(255,120,20,.5)"); g.addColorStop(0.45, "rgba(200,40,8,.1)"); g.addColorStop(1, frente ? "rgba(30,4,2,.72)" : "rgba(40,4,2,.4)"); c.fillStyle = g; c.fillRect(0, topo - 24, W, H); c.restore();
    c.globalAlpha = 1; crista(); c.strokeStyle = "#ffe9a8"; c.lineWidth = frente ? 2 : 3; c.stroke();
    c.globalCompositeOperation = "lighter"; for (let i = 0; i < 7; i++) { const x = ((i * 0.618 + frente * 0.3 + t * 0.012 * (i % 2 ? 1 : -1)) % 1 + 1) % 1 * W; window.Palco.aura(c, x, onda(x) + 34, 90 + 30 * Math.sin(t * 0.8 + i), "#ff9a2a", 0.28 * C.lava + 0.08); } c.globalCompositeOperation = "source-over";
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
    d.innerHTML = `<header><h3>${esc(titulo)}</h3><button type="button" onclick="this.closest('dialog').close()">Fechar</button></header><div>${lista.slice(0, 60).map(({ e, oc, desde }) => `<button type="button" class="causa" data-id="${esc(e.erro_id)}" onclick="tarVerErro(this.dataset.id)"><span class="lapidado">${milhar(oc)}</span><span><b>${esc(e.motivo || e.erro_bruto || "sem mensagem")}</b><small>${esc(nomeDe(donoDe(e)))}${e.app ? ` · ${esc(e.app)}` : ""} · severidade ${esc(SEV_NOME[SEV[e.severidade] ?? 1])} · desde há ${ago(desde)}</small></span></button>`).join("") || '<p class="muted">Nenhum erro aberto aqui.</p>'}${lista.length > 60 ? `<p class="muted small">Mais ${lista.length - 60} causas em Registros e filtros.</p>` : ""}</div>`;
    d.showModal();
  }
  window._tartaroTeste = { mudancas, foto, agrupar, nivelLava, juntar, arrumar, FOGO };
  window.logTartaro = { mudancas, foto, juntar };      // o Ômega e o Olimpo leem os mesmos eventos
})();
