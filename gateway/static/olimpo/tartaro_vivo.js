// Tártaro: um jogo que o log joga. Cada vilão é uma categoria de erro ABERTO; golpe, dano, combo e vitória só vêm do log.
// O contrato está em docs/specs/olimpo-vivo/FASE_9.md. Compara cada leitura com a anterior: nasceu, repetiu ou resolveu.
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
  const SEV = { baixa: 0, media: 1, alta: 2, critica: 3 }, SEV_NOME = ["baixa", "média", "alta", "crítica"];
  const SEMI = { orfeu: "falador", perseu: "investigador", pegaso: "pilulas", dedalo: "obsidian-graph", quiron: "gateway" };
  const TAXA_ROTA = "/v1/tartaro/metricas?incluir_metricas=true", RAPIDA = "/v1/tartaro/erros?limit=60";

  const catDe = (e) => (VILOES[e.categoria_erro] ? e.categoria_erro : "desconhecido");
  const causaDe = (e) => e.fingerprint || e.erro_id;      // erro_id muda a cada hora para a mesma causa
  const donoDe = (e) => { const a = String(e.agente || ""); return SEMI[a] || (a && a !== "semideus" ? a : e.app || "desconhecido"); };
  const nomeDe = (id) => (window.NOMES_AGENTES || {})[id] || id;
  const milhar = (n) => Number(n || 0).toLocaleString("pt-BR");

  /** O que mudou no log entre duas leituras. Quem saiu de uma lista cortada pelo limite não vira "resolvido"; de uma leitura `inteira`, sim. */
  function mudancas(antes, erros, agora, lido = agora, inteira = false) {
    if (!antes) return [];
    const abertas = new Set([...antes.values()].filter((a) => a.aberto).map((a) => a.causa)), out = [], vistas = new Set();
    for (const e of erros) {
      const a = antes.get(e.erro_id), aberto = e.status !== "resolvido", causa = causaDe(e), oc = Number(e.ocorrencias || 1), ev = { cat: catDe(e), causa, dono: donoDe(e), erro_id: e.erro_id, n: a && aberto ? oc - a.oc : oc };
      if (aberto && !a) {
        const novo = !abertas.has(causa) && !vistas.has(causa) && agora - Number(e.criado_em || 0) < Math.max(600, agora - lido + 60);
        out.push({ tipo: novo ? "nasceu" : "repetiu", ...ev });
      } else if (aberto && oc > a.oc) out.push({ tipo: "repetiu", ...ev });
      else if (!aberto && a && a.aberto) out.push({ tipo: "resolveu", ...ev });
      if (aberto) vistas.add(causa);
    }
    if (inteira) { const ids = new Set(erros.map((e) => e.erro_id)); for (const [id, a] of antes) if (a.aberto && !ids.has(id)) out.push({ tipo: "resolveu", cat: a.cat, causa: a.causa, dono: a.dono, erro_id: id, n: a.oc }); }      // o log veio inteiro e o erro não está mais nele
    return out;
  }
  const foto = (erros) => new Map(erros.map((e) => [e.erro_id, { aberto: e.status !== "resolvido", oc: Number(e.ocorrencias || 1), causa: causaDe(e), cat: catDe(e), dono: donoDe(e) }]));

  function agrupar(erros) {
    const g = new Map();
    for (const e of erros) {
      if (e.status === "resolvido") continue;
      const id = causaDe(e), v = g.get(id) || { id, cat: catDe(e), oc: 0, sev: 0, nivel: 1, desde: Infinity, donos: new Map() }, n = Number(e.ocorrencias || 1), d = donoDe(e);
      v.oc += n; v.nivel = Math.max(v.nivel, Number(/N([123])/.exec(e.nivel_atual || "")?.[1] || 1)); v.sev = Math.max(v.sev, SEV[e.severidade] ?? 1); v.desde = Math.min(v.desde, Number(e.criado_em) || Infinity);
      v.donos.set(d, (v.donos.get(d) || 0) + n); g.set(id, v);
    }
    return [...g.values()].sort((a, b) => b.oc - a.oc);
  }
  /** Lava: 0 a 1, em escala log, contra a meta. 23 vezes a meta (1.159 contra 50) já é fosso cheio. */
  const nivelLava = (taxa, meta) => (taxa == null ? 0 : Math.min(1, Math.log2(1 + taxa / meta) / Math.log2(24)));

  /** Muitos eventos de uma vez viram um por causa, agente e tipo: nada do log se perde e a cena não estoura. */
  function juntar(evs) {
    const m = new Map();
    for (const e of evs) { const k = `${e.tipo}|${e.causa || e.cat}|${e.dono}`, x = m.get(k); if (x) { x.n += e.n; x.q++; } else m.set(k, { ...e, q: 1 }); }
    return [...m.values()].slice(0, 24);
  }

  /** Vida de cada causa, em log: o que está aberto contra a maior causa do log lido. Resolver esvazia, repetir enche. */
  function vidas(erros) {
    const ab = new Map(), tot = new Map();
    for (const e of erros) { const c = causaDe(e), n = Number(e.ocorrencias || 1); tot.set(c, (tot.get(c) || 0) + n); if (e.status !== "resolvido") ab.set(c, (ab.get(c) || 0) + n); }
    const teto = Math.log(1 + Math.max(1, ...tot.values())); return new Map([...tot.keys()].map((c) => [c, Math.log(1 + (ab.get(c) || 0)) / teto]));
  }
  /** Combo: causas resolvidas em sequência, com até 10 s entre uma e outra. */
  const JANELA = 10, combo = (c, q, t) => ({ n: t - c.t <= JANELA ? c.n + q : q, t });
  /** Leitura nova por cima da anterior: vale o registro mais recente de cada erro. A leitura rápida só traz os últimos. */
  function mesclar(antes, novos, completa) {
    const a = new Map(antes.map((e) => [e.erro_id, e])), m = completa ? new Map() : a;
    for (const e of novos) { const x = a.get(e.erro_id); m.set(e.erro_id, x && Number(x.atualizado_em || 0) > Number(e.atualizado_em || 0) ? x : e); }
    return [...m.values()];
  }

  // ---- estado do jogo: sobrevive ao redesenho da aba
  const C = { antes: null, lido: 0, erros: [], tar: {}, grupos: [], vil: new Map(), fila: [], prox: 0, soltos: [], voos: [], elos: [], textos: [], ondas: [], avisos: [], quentes: new Map(), vagas: new Map(), fora: [], combo: { n: 0, t: -99 }, taxa: null, meta: 50, taxaT: 0, lava: 0, abalo: 0, pausa: 0, vitoria: false, dentro: false, no: null, cena: null, p: null, W: 0, H: 0, topo: 0, bolha: 0, chao: [] };
  const parado = () => window.Palco.parado(), corVar = (id) => `var(--ag-${id},var(--ouro))`, corReal = (id) => window.Palco.corDe(id);
  const sorte = (a, b) => a + Math.random() * (b - a), suave = (k) => k * k * (3 - 2 * k), entre = (x, a, b) => Math.max(a, Math.min(b, x));
  // cada gravidade tem altura e cor de fogo próprias
  const FOGO = [{ alt: 0.3, n: 5, dentro: "#e39a48", fora: "#8a3a12" }, { alt: 0.45, n: 7, dentro: "#ffd070", fora: "#e88a18" }, { alt: 0.6, n: 9, dentro: "#ffa63c", fora: "#ff5a08" }, { alt: 0.8, n: 12, dentro: "#ff9a50", fora: "#ff200c" }];

  /** Arena: três andares (N1 no chão, N2 no meio, N3 perto da saída) com vagas fixas, e o chefe no centro do chão.
   *  Quem já tem vaga fica nela; quem mudou agora no log passa na frente; quem não cabe vai para a multidão. */
  const FILEIRA = 200, chefeAlt = (W, H) => (W < 900 ? Math.min(W * 0.72, 300) : Math.min(H * 0.45, W * 0.3)), nv = (g) => entre(g.nivel || 1, 1, 3);
  const filas = (grupos, W) => (W < 900 ? [1, 2, 3].filter((n) => grupos.slice(1).some((g) => nv(g) === n)) : []);
  const alturaMin = (grupos, W, topo) => (W < 900 ? Math.round((topo + 150 + Math.max(0, filas(grupos, W).length - 1) * FILEIRA + 90 + chefeAlt(W, 760)) / 0.845) : 700);
  function arrumar(grupos, W, H, { vagas = new Map(), quentes = new Set() } = {}) {
    const y = H * 0.845, lug = new Map(), ordem = [...grupos].sort((a, b) => b.oc - a.oc), chefe = ordem[0], resto = ordem.slice(1), chao = [], casas = [], alt = chefeAlt(W, H);
    const plat = (nivel, x0, x1, py, cap, xs) => { const p = chao.push({ nivel, x0, x1, y: py }) - 1; for (const [k, u] of xs) casas.push({ k: `${nivel}${k}`, nivel, p, cap, casa: x0 + (x1 - x0) * u, x0, x1, R: (x1 - x0) * (xs.length > 1 ? 0.4 : 0.5) }); };
    if (W < 900) {
      plat(1, 0, W, y, 0, []); filas(ordem, W).forEach((n, i) => plat(n, 0, W, y - alt - 90 - i * FILEIRA, 118, [["b", 0.5], ["a", 0.17], ["c", 0.83]]));
    } else {
      plat(1, W * 0.295, W * 0.705, y, H * 0.17, []);
      for (const [l, e, d] of [["e", 0, 1], ["d", 1, -1]]) {
        const lado = (a, b) => (e ? [W * (1 - b), W * (1 - a)] : [W * a, W * b]), u = (x) => (e ? 1 - x : x);
        plat(1, ...lado(0, 0.275), y, H * 0.19, [[`2${l}`, u(0.55)], [`4${l}`, u(0.16)], [`6${l}`, u(0.88)]]);
        plat(2, ...lado(0.06, 0.27), y - H * 0.25, H * 0.165, [[`1${l}`, u(0.3)], [`3${l}`, u(0.74)]]); plat(3, ...lado(0.05, 0.215), y - H * 0.46, H * 0.13, [[`1${l}`, u(0.3)], [`3${l}`, u(0.74)]]);
      }
      casas.push(...[["8e", 0.09], ["8d", 0.91]].map(([k, u]) => ({ k: `1${k}`, nivel: 1, p: 0, cap: H * 0.17, casa: W * (0.295 + 0.41 * u), x0: W * 0.295, x1: W * 0.705, R: W * 0.09 })));
    }
    casas.sort((a, b) => (a.k < b.k ? -1 : 1)); if (!chefe) return { chao, lug, vagas: new Map(), fora: [] };
    const forca = (g) => Math.log(g.oc + 1) / Math.log(chefe.oc + 1), livres = new Map(casas.map((c) => [c.k, c])), dono = new Map(), novas = new Map();
    const peso = (g) => (quentes.has(g.id) ? 2 : 0) + (vagas.has(g.id) ? 1 : 0), escolhidos = [];
    for (const n of [1, 2, 3]) escolhidos.push(...resto.filter((g) => nv(g) === n).sort((a, b) => peso(b) - peso(a) || b.oc - a.oc).slice(0, casas.filter((c) => c.nivel === n).length));
    for (const g of escolhidos) { const c = livres.get(vagas.get(g.id)); if (c && c.nivel === nv(g)) { dono.set(g, c); livres.delete(c.k); } }
    for (const g of escolhidos) if (!dono.has(g)) { const c = [...livres.values()].find((x) => x.nivel === nv(g)); dono.set(g, c); livres.delete(c.k); }
    for (const [g, c] of dono) { const a = Math.min(c.cap * (0.76 + 0.24 * forca(g)), (c.x1 - c.x0) * 0.62); novas.set(g.id, c.k); lug.set(g.id, { p: c.p, vaga: c.k, casa: c.casa, alt: a, chefe: false, forca: forca(g), x0: Math.max(c.x0 + a * 0.3, c.casa - c.R), x1: Math.min(c.x1 - a * 0.3, c.casa + c.R) }); }
    const R = Math.min(W * 0.125, W / 2 - alt * 0.36); lug.set(chefe.id, { p: 0, vaga: "chefe", casa: W / 2, alt, chefe: true, forca: 1, x0: W / 2 - R, x1: W / 2 + R });
    return { chao, lug, vagas: novas, fora: resto.filter((g) => !dono.has(g)) };
  }
  /** Taxa zero: lava bem abaixo da pedra. Taxa cheia: cobre os pés de quem está no chão. */
  const nivelLavaY = () => C.H * (0.925 - C.lava * 0.1);
  /** Fúria: repetição, gravidade e a taxa do dia. */
  const furia = (v) => entre(0.15 + 0.3 * v.forca + 0.08 * v.sev + 0.4 * C.lava + v.raiva * 0.6, 0.15, 1.4);

  // ---- leitura do log
  window.renderTartaroVivo = function (el, { erros, tar }) {
    if (!el.querySelector(".tartaro-vivo")) montar(el);
    C.tar = tar; ler(erros, true); buscarTaxa();
  };
  function ler(novos, completa) {
    const agora = Date.now() / 1000, erros = mesclar(C.erros, novos, completa), primeira = !C.antes, evs = juntar(mudancas(C.antes, erros, agora, C.lido, completa && novos.length < 500));
    C.antes = foto(erros); C.erros = erros; C.lido = agora; C.grupos = agrupar(erros); C.vidas = vidas(erros);
    if (!parado()) { C.fila.push(...evs); evs.forEach((e) => C.quentes.set(e.causa, agora)); } for (const [k, q] of C.quentes) if (agora - q > 120) C.quentes.delete(k);
    pintarBorda(C.grupos); medir(); lugares(primeira);
    if (completa) C.alem = Math.max(0, Number(C.tar.erros_abertos ?? 0) - erros.filter((e) => e.status !== "resolvido").length);      // abertos que não couberam na leitura
    C.vitoria = !C.grupos.length && !C.alem; pintarNumeros(); C.cena.acorda();
  }
  /** Placa e barra só mudam quando o golpe chega: número e pancada andam juntos. */
  function aplicar(v) { if (v.novo) Object.assign(v, v.novo); v.vida = C.vidas.get(v.id) ?? 0; v.fundo = parado() || !Number.isFinite(v.desde) ? 0 : entre(Math.log1p((Date.now() / 1000 - v.desde) / 3600) / Math.log1p(24 * 14), 0, 1); }
  /** Quem está na arena e onde. Causa já resolvida espera o golpe antes de sair. */
  function lugares(primeira = false) {
    const ids = new Set(C.grupos.map((g) => g.id)), espera = new Set([...C.fila.map((e) => e.causa), ...C.voos.filter((o) => o.v).map((o) => o.v.id)]), lista = [...C.grupos, ...[...C.vil.values()].filter((v) => !ids.has(v.id) && espera.has(v.id))];
    const { chao, lug, vagas, fora } = arrumar(lista, C.W, C.H, { vagas: C.vagas, quentes: new Set(C.quentes.keys()) }), chave = `${C.W}x${C.H}:${chao.map((p) => [p.x0, p.x1, p.y].map(Math.round)).join()}`; let i = 0;
    C.vagas = vagas; C.fora = fora; if (chave !== C.chave) { C.chave = chave; C.chao = chao; C.fundo = null; }
    for (const [id, v] of C.vil) if (!lug.has(id)) { C.vil.delete(id); v.el.remove(); }
    for (const g of lista) {
      const l = lug.get(g.id); if (!l) continue; let v = C.vil.get(g.id);
      if (!v) {      // entra em jogo: na primeira leitura caem em sequência; depois, quando a fila chegar na vez dele
        v = { ...g, x: l.casa, y: 0, vx: 0, vy: 0, f: l.casa > C.W / 2 ? -1 : 1, fase: "respira", tf: sorte(0.2, 1.4), ritmo: sorte(0.82, 1.2), esf: 0, tens: 0, raiva: 0, luz: 0, modo: "", passo: sorte(0, 6), semente: Math.random() * 9, pose: null, el: criarVilao(g) };
        C.vil.set(g.id, v); if (!parado()) { v.modo = "fora"; v.entra = primeira ? 0.15 + i++ * 0.12 : espera.has(g.id) ? Infinity : 0; }
      }
      if (ids.has(g.id)) v.novo = g; if (!espera.has(g.id) || v.modo === "fora") aplicar(v);
      const mudou = v.vaga !== l.vaga, cresceu = v.altC !== Math.round(l.alt) || v.chaveC !== chave; Object.assign(v, l);
      if (mudou || cresceu) { v.altC = Math.round(v.alt); v.chaveC = chave; if (parado() || !v.y) v.y = chao[v.p].y; prender(v); if (!v.modo) { v.modo = "ar"; v.vy = mudou ? -Math.sqrt(9 * C.H * v.alt * 0.6) : 0; } }
      if (!v.el.isConnected) C.no.append(v.el); pintarVilao(v);
    }
    pintarChefe();
  }
  /** Âncoras na pedra e a corda de cada uma. O chefe tem duas. */
  function prender(v) {
    const y = C.chao[v.p].y, R = Math.max(v.casa - v.x0, v.x1 - v.casa), abre = v.chefe ? Math.min(C.W * 0.17, C.W / 2 - 24) : 0;
    v.cordas = (v.chefe ? [-1, 1] : [0]).map((l) => { const ax = v.casa + l * abre, L = Math.hypot(R + abre, v.alt * 0.42) * (1 + 0.18 * ((v.nivel || 1) - 1)), n = entre(Math.round(L / (v.chefe ? 26 : 19)), 7, 17); return { ax, ay: y - 3, L, n, pts: Array.from({ length: n + 1 }, (_, i) => { const px = ax + ((v.x - ax) * i) / n, py = y - (v.alt * 0.42 * i) / n; return { x: px, y: py, ox: px, oy: py }; }) }; });
    const parede = C.W >= 900 && v.vaga[1] === "4", x = parede ? (v.casa < C.W / 2 ? v.alt * 0.2 : C.W - v.alt * 0.2) : entre(v.casa + (v.casa > C.W / 2 ? 1 : -1) * R * 0.5, v.x0, v.x1);      // quem mora na ponta escala a parede
    v.trepa = v.chefe ? null : { x, parede, topo: C.chao.filter((p) => p.y < y - 10 && p.x0 < x && p.x1 > x).reduce((m, p) => Math.max(m, p.y + 34), C.topo + 6) }; C.fundo = null;
  }

  function montar(el) {
    el.innerHTML = `<section class="palco-cheio tartaro-vivo"><div class="tar-palco">
      <video src="/static/olimpo/fundo/tartaro-lava.mp4" poster="/static/olimpo/fundo/tartaro-lava.jpg" muted loop playsinline preload="none" aria-hidden="true" tabindex="-1"></video>
      <canvas aria-hidden="true"></canvas></div>
      <div class="tar-borda"><dl class="tar-num"></dl><div class="tar-donos"></div><dl class="tar-num"></dl></div><button type="button" class="tar-chefe" hidden></button><p class="tar-vazio" hidden></p><button type="button" class="tar-mais" hidden></button><p class="tar-nota" role="status"></p>${window.botaoRegistros("Registros e filtros")}</section>`;
    C.no = el.querySelector(".tartaro-vivo"); C.p = window.Palco.particulas(420); C.tex = new Image(); C.tex.onload = () => { if (parado()) C.cena.acorda(); }; C.tex.src = "/static/olimpo/fundo/tartaro-lava.jpg";
    C.no.querySelector(".tar-chefe").onclick = () => { const v = [...C.vil.values()].find((x) => x.chefe); if (v) v.el.click(); };
    C.no.querySelector(".tar-mais").onclick = () => { const f = new Set(C.fora.map((g) => g.id)); abrirLista("Na multidão", (e) => f.has(causaDe(e))); };
    for (const v of C.vil.values()) C.no.append(v.el);
    C.cena = window.Palco.cena({ nome: "Tártaro", canvas: C.no.querySelector("canvas"), video: C.no.querySelector("video"), quadro });
    if (window.ResizeObserver) new ResizeObserver(() => { if (!C.no.isConnected || (C.no.clientWidth === C.W && C.no.clientHeight === C.H)) return; medir(); lugares(); C.cena.acorda(); }).observe(C.no);
    clearInterval(C.relogio); let lendo = false;      // leitura rápida: o que muda no log vira golpe em até 2 s
    C.relogio = setInterval(() => {
      if (!C.no.isConnected) return clearInterval(C.relogio);
      if (document.hidden || lendo) return; lendo = true;
      api(RAPIDA).then((d) => { if (C.no.isConnected) ler(d.erros || [], false); }, () => {}).finally(() => { lendo = false; });
    }, 2000);
  }
  function medir() {
    C.topo = C.no.querySelector(".tar-borda").offsetHeight; C.no.style.minHeight = `${alturaMin(C.grupos, C.no.clientWidth, C.topo + 60)}px`; C.W = C.no.clientWidth; C.H = C.no.clientHeight; C.no.querySelector(".tar-chefe").style.top = C.W < 900 ? `${C.topo + 10}px` : "";
    C.ancoras = new Map([...C.no.querySelectorAll(".tar-donos button")].map((b) => { const r = b.getBoundingClientRect(), o = C.no.getBoundingClientRect(); return [b.dataset.dono, { b, x: r.left - o.left + r.width / 2, y: C.topo - 18 }]; }));
  }

  function criarVilao({ cat, id }) {
    const b = document.createElement("button"), [nome, erro] = VILOES[cat]; b.type = "button"; b.className = "vilao"; b.dataset.cat = cat;
    b.innerHTML = `<span class="vil-nome"><b>${nome}</b><small>${erro}</small><span class="vil-barra"><i></i><em></em></span></span>`;
    b.onclick = () => abrirLista(`${nome}: ${erro}`, (e) => causaDe(e) === id);
    b.onpointerenter = () => { const v = C.vil.get(id); if (v) v.foco = 1; }; b.onpointerleave = () => { const v = C.vil.get(id); if (v) v.foco = 0; };      // sob o cursor ele para e encara: dá para clicar
    return b;
  }
  const parte = (v) => v.vida ?? 1;
  function pintarVilao(v) {
    const donos = [...v.donos].sort((a, b) => b[1] - a[1]), [nome, erro] = VILOES[v.cat]; v.dono = donos[0][0]; v.el.dataset.sev = v.sev; v.el.classList.toggle("chefe", !!v.chefe); v.el.style.setProperty("--vida", parte(v).toFixed(3)); v.el.style.setProperty("--barra", `${Math.round(64 + 60 * (v.forca || 0))}px`);
    v.el.querySelector("em").textContent = milhar(v.oc); v.el.querySelector("small").textContent = erro;
    v.el.title = `${nome}, ${erro}: ${milhar(v.oc)} ocorrência(s) aberta(s), nível N${v.nivel}, severidade ${SEV_NOME[v.sev]}, há ${Number.isFinite(v.desde) ? ago(v.desde) : "?"}. Agentes: ${donos.map(([d]) => nomeDe(d)).join(", ")}`; v.el.setAttribute("aria-label", v.el.title);
    if (v.chefe) pintarChefe();
  }
  function pintarChefe() {
    const v = [...C.vil.values()].find((x) => x.chefe), b = C.no.querySelector(".tar-chefe"); b.hidden = !v || v.modo === "fora"; if (!v || b.hidden) return;
    const [nome, erro] = VILOES[v.cat], gomos = 10, html = `<b>${nome}</b><small>${erro}, ${esc(nomeDe(v.dono))}, N${v.nivel}</small><span class="chefe-barra"><i></i><u></u>${"<s></s>".repeat(Math.max(0, gomos - 1))}</span><em>${milhar(v.oc)}</em>`;
    if (b.dataset.html !== html) { if (!b.dataset.html || b.dataset.cat !== v.id) b.innerHTML = html; else { b.querySelector("small").textContent = `${erro}, ${nomeDe(v.dono)}, N${v.nivel}`; b.querySelector("em").textContent = milhar(v.oc); } b.dataset.html = html; b.dataset.cat = v.id; }
    b.style.setProperty("--vida", parte(v).toFixed(3)); b.title = v.el.title;
  }
  /** O alvo do clique acompanha o corpo; só muda `transform`, sem refazer a página. */
  function posicionar(v) {
    const w = Math.round(v.alt * 0.62), h = Math.round(v.alt), s = `${w},${h}`; if (v.tam !== s) { v.tam = s; v.el.style.width = `${w}px`; v.el.style.height = `${h}px`; }
    v.el.style.visibility = v.modo === "fora" ? "hidden" : ""; v.el.style.transform = `translate(${Math.round(v.x - w / 2)}px,${Math.round(v.y - h)}px)`;
    const fora = Math.round(Math.max(0, 66 - v.x) - Math.max(0, v.x - C.W + 66)); if (fora !== v.foraC) { v.foraC = fora; v.el.style.setProperty("--lado", `calc(-50% + ${fora}px)`); }      // o nome não sai da tela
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
  function pintarNumeros() {
    const tar = C.tar, vistos = C.erros.filter((e) => e.status !== "resolvido"), abertos = vistos.length + (C.alem || 0), graves = vistos.filter((e) => (SEV[e.severidade] ?? 1) > 1).length;
    const dentro = C.taxa != null && C.taxa <= C.meta, n = (r, x, c, extra = "") => `<div><dd class="lapidado${x === "sem dados ainda" ? " sem-dado" : ""}"${c ? ` style="color:var(--${c})"` : ""}>${x}</dd><dt>${r}</dt>${extra}</div>`, [a, b] = C.no.querySelectorAll(".tar-num");
    a.innerHTML = n("erros abertos", milhar(abertos)) + n(vistos.length < abertos ? "graves na arena" : "graves", milhar(graves));
    b.innerHTML = n("no histórico", milhar(tar.total_ocorrencias)) + n(`erros em 24 h, meta ${C.meta}`, C.taxa == null ? (C.taxaT ? "sem dados ainda" : "…") : milhar(C.taxa), C.taxa == null ? "" : dentro ? "ok" : "bad", C.taxa == null ? "" : `<span class="tar-medidor" style="--n:${nivelLava(C.taxa, C.meta).toFixed(3)}"></span>`);
    const nota = C.no.querySelector(".tar-mais"); nota.hidden = !C.fora.length; nota.textContent = `Mais ${milhar(C.fora.length)} na multidão`;
    C.no.querySelector("[role=status]").textContent = vistos.length < abertos ? `A arena mostra ${milhar(vistos.length)} dos ${milhar(abertos)} erros abertos: os que mudaram por último.` : "";
    const vazio = C.no.querySelector(".tar-vazio"); vazio.hidden = C.grupos.length > 0 || C.vil.size > 0; vazio.textContent = abertos ? "Nenhum erro aberto entre os últimos do log." : "Arena vazia: nenhum erro aberto. Vitória."; C.dentro = dentro;
  }
  function buscarTaxa() {      // a métrica tem até 1 h de atraso no servidor: 5 min aqui bastam
    if (Date.now() - C.taxaT < 300000) return;
    C.taxaT = Date.now();
    api(TAXA_ROTA).then((d) => {
      const m = (d.metricas || []).find((x) => x.id === "tar_d01_vol_24h"), v = m && Number(m.valor), meta = m && Number(String(m.meta).replace(/[^\d.]/g, ""));
      C.taxa = m && Number.isFinite(v) ? v : null; if (meta) C.meta = meta;
    }, () => { C.taxa = null; }).finally(() => { if (C.no.isConnected) { pintarNumeros(); C.cena.acorda(); } });
  }

  // ---- golpes: um evento do log por vez
  const VARIOS = new Set(Object.keys(VILOES).filter((c) => /as$/.test(VILOES[c][0]) || VILOES[c][0] === "Danaides"));
  const ancora = (dono, x) => (C.ancoras && C.ancoras.get(dono)) || { b: null, x, y: C.topo };
  const meio = (v) => [v.x, v.y - v.alt * 0.55];
  /** O medalhão do responsável reage: treme quando nasce, pulsa quando repete, salta em ouro quando resolve. */
  function reagir(dono, tipo) {
    const a = ancora(dono, 0).b; if (!a || !a.animate) return;
    const m = a.querySelector(".medalhao"), cor = corReal(dono), t = (x, g = 0) => `translateX(${x}px) rotate(${g}deg)`;
    if (tipo === "nasceu") { a.animate([0, -7, 7, -6, 6, -4, 3, 0].map((x) => ({ transform: t(x, x * 0.7) })), { duration: 800 }); m.animate([{ boxShadow: "0 0 0 0 #ff2a1a" }, { boxShadow: "0 0 26px 12px #ff2a1a", offset: 0.25 }, { boxShadow: "0 0 0 0 transparent" }], { duration: 1600 }); }
    else if (tipo === "repetiu") m.animate([{ transform: "scale(1)", boxShadow: `0 0 0 0 ${cor}` }, { transform: "scale(1.2)", boxShadow: `0 0 18px 8px ${cor}` }, { transform: "scale(1)", boxShadow: "0 0 0 0 transparent" }], { duration: 900 });
    else a.animate([{ transform: "translateY(0)" }, { transform: "translateY(-12px) scale(1.12)", filter: "brightness(1.5) drop-shadow(0 0 14px #ffcf5a)" }, { transform: "translateY(0)" }], { duration: 1300, easing: "ease-out" });
  }
  function jogar(ev) {
    const v = C.vil.get(ev.causa); reagir(ev.dono, ev.tipo);
    if (!v) { if (ev.tipo === "resolveu") { C.combo = combo(C.combo, 1, C.t); C.voos.push({ alma: 1, dono: ev.dono, x: sorte(0.35, 0.65) * C.W, y: C.H * 0.6, t: 0, dur: 2 }); } return; }      // estava na multidão
    ev.ultimo = ev.tipo === "resolveu" && !C.grupos.some((g) => g.id === ev.causa) && !C.fila.some((e) => e.causa === ev.causa);
    if (v.modo === "fora") { if (v.entra === Infinity) { v.entra = 0.55; anunciar(`${VILOES[v.cat][0]} ${VARIOS.has(v.cat) ? "entram" : "entra"} na arena`, `${VILOES[v.cat][1]}, ${nomeDe(ev.dono)}`, "#ff5a3a"); C.alarme = 1; } return; }
    C.voos.push({ v, ev, t: 0, dur: ev.tipo === "resolveu" ? 0.38 : 0.6, x: ancora(ev.dono, v.x).x, cor: ev.tipo === "resolveu" ? "#ffd260" : ev.tipo === "nasceu" ? "#ff3a1c" : corReal(ev.dono) });
  }
  function acertou({ v, ev }) {
    const [x, y] = meio(v), bom = ev.tipo === "resolveu"; v.luz = 1; aplicar(v); pintarVilao(v);
    texto(`${bom ? "−" : "+"}${milhar(ev.n)}`, x, y - v.alt * 0.5, bom ? "#ffe08a" : "#ff6a3a", v.chefe ? 58 : 42); C.ondas.push({ x, y, r: v.alt * 0.16, cor: bom ? "#ffe9a8" : ev.tipo === "nasceu" ? "#ff4a2a" : "#ffb060", t: 0, dur: 0.45 });
    faisca(x, y, bom ? "#ffe08a" : "#ff7a2a", 34, 1.2); C.abalo = Math.min(14, C.abalo + (bom ? 6 : 4 + v.sev)); C.pausa = 0.07;
    if (bom) {
      if (ev.ultimo) C.combo = combo(C.combo, 1, C.t); v.fase = "apanha"; v.tf = 0.55; v.vx = -v.f * v.alt * 0.9;
      if (ev.ultimo) libertar(v); else { C.voos.push({ alma: 1, dono: ev.dono, x, y: y - 10, t: 0, dur: 2.2 }); ouro(x, y, v.alt * 0.3, 26); }
    } else { v.raiva = 1; v.fase = "ruge"; v.tf = 0.9; v.rugiu = 0; if (ev.tipo === "nasceu") anunciar(`${VILOES[v.cat][0]} ${VARIOS.has(v.cat) ? "voltaram mais fortes" : "voltou mais forte"}`, nomeDe(ev.dono), "#ff5a3a"); }
  }
  const texto = (s, x, y, cor, tam) => C.textos.push({ s, x: x + sorte(-14, 14), y: Math.max(y, C.topo + 215), cor, tam, t: 0 });
  const anunciar = (s, sub, cor) => { if (C.avisos.length < 4) C.avisos.push({ s, sub, cor, t: 0 }); };
  const faisca = (x, y, cor, n, f = 1) => { for (let i = 0; i < n; i++) { const a = sorte(-Math.PI, 0), k = sorte(80, 360) * f; C.p.nasce({ x, y, vx: Math.cos(a) * k, vy: Math.sin(a) * k, g: 560, r: sorte(1.2, 3.6), dur: sorte(0.4, 1.1), cor }); } };
  const ouro = (x, y, r, n) => { for (let i = 0; i < n; i++) { const a = sorte(0, 6.28), d = Math.sqrt(Math.random()) * r; C.p.nasce({ x: x + Math.cos(a) * d, y: y + Math.sin(a) * d, vx: sorte(-14, 14), vy: sorte(-190, -60), g: -30, r: sorte(1.6, 4), t: -sorte(0, 0.9), dur: sorte(1.4, 2.8), cor: i % 4 ? "#ffcf5a" : "#fff0c0", onda: sorte(4, 12) }); } };
  const poeira = (v, n, f = 1) => { for (let i = 0; i < n; i++) C.p.nasce({ x: v.x + sorte(-0.2, 0.2) * v.alt, y: v.y - 3, vx: sorte(-90, 90) * f, vy: sorte(-60, -8) * f, g: 60, r: sorte(2, 5), dur: sorte(0.35, 0.8), a: 0.5, cor: "#c98a5a" }); };
  function libertar(v) {
    C.vil.delete(v.id); v.el.remove(); v.modo = "livre"; v.vy = 0; C.soltos.push(v); v.tl = 0; C.abalo = Math.min(16, C.abalo + 6); anunciar(`${VILOES[v.cat][0]} ${VARIOS.has(v.cat) ? "estão livres" : "está livre"}`, "erro resolvido", "#ffe08a");
    for (const k of v.cordas) { k.pts.forEach((p, i) => { if (i < k.n) C.elos.push({ x: p.x, y: p.y, a: sorte(0, 6), va: sorte(-10, 10), vx: sorte(-200, 200), vy: sorte(-380, -60), t: 0, e: grossura(v) }); }); faisca(k.ax, k.ay, "#ffe0a0", 24, 1.2); }      // a corrente arrebenta elo por elo
    v.cordas = []; ouro(v.x, v.y - v.alt * 0.5, v.alt * 0.4, 110); lugares(); pintarNumeros();
  }
  function impacto(v) {      // caiu na arena: racha o chão, treme e já se levanta
    v.modo = ""; v.vy = 0; v.y = C.chao[v.p].y; v.luz = 1; v.fase = "pousa"; v.tf = 0.5; v.logo = 1; const forte = v.entrada ? 1 : 0.45; v.raiva = Math.max(v.raiva, forte * 0.8); prender(v); v.el.style.visibility = ""; pintarChefe();
    C.abalo = Math.min(16, C.abalo + 3 + 8 * forte + v.sev); if (v.entrada) C.pausa = 0.09; faisca(v.x, v.y, "#ffb347", Math.round(16 + 44 * forte), 1.3); poeira(v, 14, 1.8);
    C.ondas.push({ x: v.x, y: v.y, r: v.alt * 0.18, cor: "#ff7a2a", t: 0, dur: 0.7, chao: 1 }, { x: v.x, y: v.y, r: v.alt * 0.1, cor: "#ffe0a8", t: -0.1, dur: 0.6, chao: 1 });
  }

  // ---- física e vontade própria
  const grossura = (v) => entre(6 + Math.log10(v.oc + 1) * 2.8, 7, 16) * (v.chefe ? 1.3 : 0.95);
  const cintura = (v) => [v.x - v.f * v.alt * 0.05, v.y - v.alt * (0.42 - 0.14 * (v.pose ? v.pose.cr : 0))];
  function decidir(v, f) {
    const op = [["anda", 3.2], ["pula", 1 + f * 1.3], ["puxa", 1.2 + f * 1.9], ["ruge", 0.3 + f * 0.5], ["respira", Math.max(0.1, 1.5 - f * 1.3)]]; if (v.trepa) op.push(["vai", 1 + f]);
    let r = Math.random() * op.reduce((s, o) => s + o[1], 0); for (const [n, p] of op) if ((r -= p) <= 0) { v.fase = n; break; }
    if (v.logo) { v.logo = 0; v.fase = "puxa"; }      // acabou de cair: levanta e já tenta fugir
    const lado = Math.random() < 0.5 ? v.x0 : v.x1;
    if (v.fase === "anda") { v.alvo = sorte(v.x0, v.x1); if (Math.abs(v.alvo - v.x) < v.alt * 0.4) v.alvo = v.x - v.casa > 0 ? v.x0 : v.x1; v.tf = 6; }
    else if (v.fase === "puxa") { v.alvo = lado; v.tf = 6; v.preso = 0; } else if (v.fase === "vai") { v.alvo = v.trepa.x; v.tf = 6; } else if (v.fase === "pula") { v.tf = 0.24; v.f = Math.random() < 0.5 ? -1 : 1; } else { v.tf = v.fase === "ruge" ? 1 : sorte(0.4, 1.1); v.rugiu = 0; }
  }
  function tranco(v, k) {      // fim da corrente: estica, solta faísca na âncora e puxa de volta
    v.tens = 1; faisca(k.ax, k.ay, "#ffe2a4", v.chefe ? 16 : 9, 0.8); C.ondas.push({ x: k.ax, y: k.ay, r: 6, cor: "#fff0c8", t: 0, dur: 0.22 }); if (v.chefe) C.abalo = Math.min(6, C.abalo + 2.4);
  }
  function mover(v, dt, t) {
    v.luz *= Math.exp(-dt * 4); v.raiva *= Math.exp(-dt * 0.08); v.tens = Math.max(0, v.tens - dt * 2.4);
    if (v.modo === "fora") { v.entra -= dt; if (v.entra <= 0) { v.modo = "cai"; v.entrada = v.entra > -9; v.x = v.casa; v.y = -v.alt * 0.2; v.vy = 200; v.el.style.visibility = ""; } return; }
    const f = furia(v), h = v.alt, G = 5.2 * C.H * 0.55, chao = C.chao[v.p].y, corre = h * (0.5 + 0.6 * f + 0.14 * v.sev) * v.ritmo;
    if (v.modo === "cai" || v.modo === "ar") {
      v.vy += G * dt; v.x += v.vx * dt; if (v.modo === "ar") v.x = entre(v.x, v.x0, v.x1); v.y += v.vy * dt;
      if (v.modo === "cai") for (let i = 0; i < 2; i++) C.p.nasce({ x: v.x + sorte(-1, 1) * h * 0.2, y: v.y - h * sorte(0.3, 1), vy: sorte(-60, 40), r: sorte(1.6, 4.6), dur: sorte(0.4, 0.9), cor: i % 2 ? "#ffb347" : "#ff5a1c" });
      if (v.modo === "ar" && v.vy < 0) for (const k of v.cordas) { const [cx, cy] = cintura(v), d = Math.hypot(cx - k.ax, cy - k.ay); if (d > k.L) { v.vy = 60; v.vx *= -0.4; tranco(v, k); } }
      if (v.y >= chao && v.vy > 0) { const forca = v.vy; v.y = chao; if (v.modo === "cai") return impacto(v); v.modo = ""; v.vy = 0; v.vx = 0; v.fase = "pousa"; v.tf = 0.26; poeira(v, v.chefe ? 14 : 7, entre(forca / 700, 0.6, 1.8)); if (v.chefe) { C.abalo = Math.min(9, C.abalo + 5); C.ondas.push({ x: v.x, y: v.y, r: h * 0.16, cor: "#ff9a4a", t: 0, dur: 0.5, chao: 1 }); } }
      return;
    }
    if (v.foco && v.fase !== "trepa") { v.vx = 0; v.fase = "respira"; v.tf = 0.3; return; }
    v.y = v.fase === "trepa" ? v.y : chao; v.tf -= dt; const anda = (alvo, vel) => { const d = alvo - v.x; if (Math.abs(d) < 5) { v.vx = 0; return true; } v.f = Math.sign(d); v.vx += (v.f * vel - v.vx) * Math.min(1, dt * 9); v.x += v.vx * dt; v.passo += (Math.abs(v.vx) * dt) / (h * 0.115); return false; };
    if (v.fase === "anda") { if (anda(v.alvo, corre) || v.tf <= 0) { v.fase = "respira"; v.tf = sorte(0.1, 0.9 - f * 0.4); } }
    else if (v.fase === "puxa") {      // corre para fora até a corrente segurar, e aí força de corpo inteiro
      if (!v.preso) { if (anda(v.alvo, corre * 1.3) || v.tf <= 0) { v.preso = 1; v.tf = sorte(0.9, 1.6) + f * 1.2; v.cordas.forEach((k) => Math.abs(v.x - k.ax) > k.L * 0.7 && tranco(v, k)); } }
      else { v.f = v.alvo > v.casa ? 1 : -1; v.vx = 0; v.x = v.alvo + Math.sin(t * (13 + 6 * f) + v.semente) * h * 0.012 - v.f * h * 0.02; v.tens = Math.max(v.tens, 0.75 + 0.25 * Math.sin(t * 15)); v.passo += dt * 3; if (Math.random() < dt * (3 + 5 * f)) { const k = v.cordas.reduce((a, b) => (Math.abs(b.ax - v.x) > Math.abs(a.ax - v.x) ? b : a)); faisca(k.ax, k.ay, "#ffd890", 4, 0.6); poeira(v, 2); } if (v.tf <= 0) { v.fase = "apanha"; v.tf = 0.3; v.vx = -v.f * h * 0.8; } }
    }
    else if (v.fase === "vai") { if (anda(v.alvo, corre)) { v.fase = "trepa"; v.tf = 5; v.y = chao - 4; if (v.trepa.parede) v.f = v.trepa.x < C.W / 2 ? -1 : 1; } else if (v.tf <= 0) v.fase = "respira"; }
    else if (v.fase === "trepa") {      // sobe pela corrente pendurada até a dele acabar; agarra, briga e cai
      v.vx = 0; v.x += (v.trepa.x - (v.trepa.parede ? 0 : v.f * h * 0.1) - v.x) * Math.min(1, dt * 8); const k = v.cordas[0], [cx, cy] = cintura(v), preso = Math.hypot(cx - k.ax, cy - k.ay) >= k.L || v.y - h * 1.02 <= v.trepa.topo; v.passo += dt * (preso ? 9 : 5 + 4 * f);
      if (!preso) { v.y -= h * (0.35 + 0.45 * f) * dt * (0.55 + 0.45 * Math.sin(v.passo * 2)); v.garra = 0; } else { v.tens = 1; v.x += Math.sin(t * 40) * 1.2; v.garra = (v.garra || 0) + dt; if (Math.random() < dt * 9) faisca(k.ax, k.ay, "#ffe2a4", 4, 0.6); }
      if (v.garra > 0.7 + f * 0.6 || v.tf <= 0) { v.garra = 0; v.modo = "ar"; v.vy = 60; v.vx = -v.f * h * 0.4; }
    }
    else if (v.tf <= 0) {
      if (v.fase === "pula") { v.modo = "ar"; const alto = Math.min(h * (v.chefe ? 0.34 : 0.62), Math.max(20, v.trepa ? chao - v.trepa.topo - h * 1.05 : h)) * (0.45 + 0.3 * Math.min(1, f) + 0.12 * v.sev); v.vy = -Math.sqrt(2 * G * alto); v.vx = v.f * h * sorte(0.2, 0.9); poeira(v, 6); } else decidir(v, f);
    }
    if (v.fase === "apanha") { v.x += v.vx * dt; v.vx *= Math.exp(-dt * 6); } if (v.fase === "ruge" && !v.rugiu && v.tf < 0.75) { v.rugiu = 1; for (let i = 0; i < 3; i++) C.ondas.push({ x: v.x + v.f * h * 0.14, y: v.y - h * 0.84, r: h * 0.07, cor: "#ffcf9a", t: -i * 0.12, dur: 0.5, fina: 1 }); if (v.chefe) C.abalo = Math.min(6, C.abalo + 3); }
    v.x = v.fase === "trepa" ? v.x : entre(v.x, v.x0 - h * 0.06, v.x1 + h * 0.06);
  }
  /** Placas de vizinhos não se cobrem: a de trás sobe um degrau. */
  function placas(vs, dt) { vs.forEach((v, i) => { let s = 0; if (!v.chefe) for (let j = 0; j < i; j++) { const o = vs[j]; if (!o.chefe && Math.abs(o.x - v.x) < 104 && Math.abs(o.y - o.alt - (o.sobe || 0) - (v.y - v.alt - s)) < 42) s = Math.max(s, v.y - v.alt - (o.y - o.alt - (o.sobe || 0)) + 44); } v.sobe = (v.sobe || 0) + (Math.min(s, 96) - (v.sobe || 0)) * Math.min(1, dt * 9); const k = Math.round(v.sobe / 2) * 2; if (k !== v.sobeC) { v.sobeC = k; v.el.style.setProperty("--sobe", `${-k}px`); } }); }
  /** Uma sombra por causa que não coube na arena, atrás dos arcos. */
  function multidao(c, W, H, t) {
    const n = Math.min(40, C.fora.length); if (!n) return; const y = C.chao[0].y, e = Math.min(H * 0.085, W * 0.12);
    if (!C.sombra) C.sombra = window.Elenco.peca(90, -0.5, -1, 0.5, 0.1, (k) => { k.fillStyle = "#0c0304"; k.beginPath(); k.ellipse(0, -0.68, 0.2, 0.24, 0, 0, 7); k.fill(); k.beginPath(); k.moveTo(-0.46, 0.1); k.quadraticCurveTo(-0.42, -0.48, 0, -0.5); k.quadraticCurveTo(0.42, -0.48, 0.46, 0.1); k.fill(); k.strokeStyle = "rgba(255,120,44,.7)"; k.lineWidth = 0.03; k.stroke(); k.fillStyle = "#ffb030"; for (const x of [-0.08, 0.08]) { k.beginPath(); k.ellipse(x, -0.7, 0.045, 0.028, 0, 0, 7); k.fill(); } });
    for (let i = 0; i < n; i++) { const k = 0.8 + 0.4 * ((i * 0.37) % 1), x = ((i + 0.5) / n) * W + Math.sin(t * 0.4 + i * 2.1) * 10, s = C.sombra, b = Math.abs(Math.sin(t * (1.3 + (i % 5) * 0.27) + i * 1.9)) * 9 * (0.4 + C.lava); c.save(); c.translate(x, y - H * 0.235 - b); c.scale(e * k, e * k); c.drawImage(s.im, s.x, s.y, s.w, s.h); c.restore(); }
  }
  /** Vizinhos não se atravessam: quem anda empurra. */
  function afastar(vs) { for (let i = 0; i < vs.length; i++) for (let j = i + 1; j < vs.length; j++) { const a = vs[i], b = vs[j]; if (a.p !== b.p || a.chefe || b.chefe || a.modo || b.modo) continue; const d = b.x - a.x, m = (a.alt + b.alt) * 0.27; if (Math.abs(d) < m) { const e = (m - Math.abs(d)) * 0.16 * (Math.sign(d) || 1); a.x = entre(a.x - e, a.x0, a.x1); b.x = entre(b.x + e, b.x0, b.x1); } } }

  const BASE = { lean: 0.06, cr: 0.08, cab: 0, mx: 0.04, my: 0.29, lx: 0.06, ly: 0.28, nx: -0.09, ny: 0, fx: 0.1, fy: 0, pano: 0 };
  /** Pose que a ação pede; o corpo chega nela suavemente, por isso nada pula de um desenho para outro. */
  function pose(v, t) {
    const s = v.semente, r = Math.sin(t * 2 + s), w = v.passo, p = { ...BASE, my: 0.29 + r * 0.01, cr: 0.08 + r * 0.02, cab: Math.sin(t * 0.7 + s) * 0.1 }, f = furia(v), corre = Math.min(1, Math.abs(v.vx) / (v.alt * 0.9)), empurra = window.Elenco.FICHAS[v.cat].pedra;
    if (v.modo === "cai") return { ...p, lean: 0.5, cab: -0.3, mx: 0.2 + Math.sin(t * 18) * 0.06, my: -0.22, lx: -0.2, ly: -0.2 + Math.sin(t * 17) * 0.06, nx: -0.2, ny: -0.1, fx: 0.2, fy: -0.16, rapido: 1 };
    if (v.modo === "ar") { const sobe = v.vy < 0; return { ...p, lean: sobe ? 0.12 : -0.05, cr: 0.02, cab: sobe ? -0.3 : 0.15, mx: 0.16, my: sobe ? -0.3 : -0.1, lx: sobe ? 0.2 : -0.18, ly: sobe ? -0.26 : -0.14, nx: -0.12, ny: sobe ? -0.06 : -0.13, fx: 0.13, fy: sobe ? -0.17 : -0.05, pano: sobe ? 0.1 : -0.1, rapido: 1 }; }
    if (v.modo === "livre") return { ...p, lean: -0.05, cab: -0.42, cr: 0, mx: -0.24, my: 0.02 + r * 0.03, lx: 0.28, ly: 0.0 + r * 0.03, nx: -0.05, ny: 0.03, fx: 0.06, fy: 0.05 };
    if (v.fase === "anda" || v.fase === "vai" || (v.fase === "puxa" && !v.preso)) { const c = Math.cos(w), z = Math.sin(w), a = 0.1 + 0.1 * corre; return { ...p, lean: 0.1 + 0.16 * corre, cr: 0.12 + 0.05 * Math.abs(z), cab: -0.05, nx: a * 1.5 * c, ny: -0.12 * Math.max(0, z) * (0.6 + corre), fx: -a * 1.5 * c, fy: -0.12 * Math.max(0, -z) * (0.6 + corre), mx: -a * 1.6 * c + 0.05, my: 0.22 - 0.05 * corre, lx: a * 1.6 * c + 0.05, ly: 0.22 - 0.05 * corre, pano: -0.08 * corre, ...(empurra && v.pedraPerto ? { mx: 0.25, my: 0.06, lx: 0.27, ly: 0.02, lean: 0.42 } : null), rapido: 1 }; }
    if (v.fase === "puxa") { const z = Math.sin(w * 2.2); return { ...p, lean: 0.62 + z * 0.05, cr: 0.32 + z * 0.05, cab: -0.35, mx: -0.1, my: 0.02 + z * 0.02, lx: 0.0, ly: 0.07 + z * 0.02, nx: -0.3 + z * 0.02, fx: 0.14 - z * 0.03, pano: -0.15 }; }
    if (v.fase === "trepa") { const z = Math.sin(w), g = v.garra ? 0.05 : 0; return { ...p, lean: 0.06 + g * Math.sin(t * 30), cr: 0.0, cab: -0.45, mx: 0.13, my: -0.24 + 0.09 * z, lx: 0.12, ly: -0.24 - 0.09 * z, nx: 0.04, ny: -0.1 - 0.07 * z, fx: 0.08, fy: -0.1 + 0.07 * z, rapido: 1 }; }
    if (v.fase === "pula") return { ...p, cr: 0.5, lean: 0.35, mx: -0.18, my: 0.2, lx: -0.14, ly: 0.2, rapido: 1 };
    if (v.fase === "pousa") return { ...p, cr: 0.62, lean: 0.5, cab: -0.3, mx: 0.16, my: 0.34, lx: -0.16, ly: 0.05, nx: -0.17, fx: 0.18, rapido: 1 };
    if (v.fase === "ruge") { const z = Math.sin(t * 38) * 0.012; return { ...p, lean: -0.24 + z, cr: 0.14, cab: -0.42 + z, mx: -0.24, my: -0.02 + z, lx: 0.3, ly: -0.06 - z, nx: -0.17, fx: 0.18, rapido: v.rugiu }; }
    if (v.fase === "apanha") return { ...p, lean: -0.42, cr: 0.2, cab: 0.35, mx: 0.2, my: -0.06, lx: 0.24, ly: 0.04, nx: -0.05, fx: 0.24, fy: -0.05, rapido: 1 };
    return { ...p, cab: v.foco ? -0.12 : p.cab, cr: p.cr + 0.05 * f, lean: 0.06 + 0.1 * f, mx: 0.06 + 0.05 * f, my: 0.27 - 0.05 * f, lx: 0.12 * f + 0.04, ly: 0.26 - 0.05 * f };      // furioso, já fica em guarda
  }

  // ---- cordas
  function corda(v, dt) {
    const [cx, cy] = cintura(v), y = C.chao[v.p].y - 4;
    for (const k of v.cordas) {
      const P = k.pts, s = k.L / k.n; for (let i = 1; i < k.n; i++) { const p = P[i], vx = (p.x - p.ox) * 0.97, vy = (p.y - p.oy) * 0.97; p.ox = p.x; p.oy = p.y; p.x += vx; p.y += vy + 1500 * dt * dt; }
      P[0].x = k.ax; P[0].y = k.ay; P[k.n].x = cx; P[k.n].y = cy;
      for (let r = 0; r < 7; r++) { for (let i = 0; i < k.n; i++) { const a = P[i], b = P[i + 1], dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1, e = d > s ? (d - s) / d : 0, wa = i ? 0.5 : 0, wb = i + 1 < k.n ? 0.5 : 0, q = e / (wa + wb || 1); a.x += dx * q * wa; a.y += dy * q * wa; b.x -= dx * q * wb; b.y -= dy * q * wb; } }
      for (let i = 1; i < k.n; i++) if (P[i].y > y && P[i].x > C.chao[v.p].x0 && P[i].x < C.chao[v.p].x1) { P[i].y = y; P[i].ox += (P[i].x - P[i].ox) * 0.5; }
    }
  }
  /** Dois elos (de frente e de perfil), frios e em brasa, pintados uma vez. */
  function elos() {
    if (!C.elo) C.elo = [["#8d6f4c", "#4a3524"], ["#ffcf86", "#c4581c"]].flatMap(([a, b]) => [(c) => { c.strokeStyle = "#120505"; c.lineWidth = 0.42; c.beginPath(); c.ellipse(0, 0, 0.62, 0.36, 0, 0, 7); c.stroke(); c.strokeStyle = b; c.lineWidth = 0.27; c.stroke(); c.strokeStyle = a; c.lineWidth = 0.12; c.beginPath(); c.ellipse(0, -0.03, 0.62, 0.36, 0, 3.3, 6.1); c.stroke(); }, (c) => { c.lineCap = "round"; for (const [w, z, y] of [[0.44, "#120505", 0], [0.28, b, 0], [0.1, a, -0.06]]) { c.strokeStyle = z; c.lineWidth = w; c.beginPath(); c.moveTo(-0.58, y); c.lineTo(0.58, y); c.stroke(); } }].map((f) => window.Elenco.peca(40, -0.9, -0.6, 0.9, 0.6, f)));
    return C.elo;
  }
  function elo(c, x, y, a, comp, esp, tipo) { const e = elos()[tipo]; c.save(); c.translate(x, y); c.rotate(a); c.scale(comp * 0.72, esp); c.drawImage(e.im, e.x, e.y, e.w, e.h); c.restore(); }
  function correntes(c, v, t) {
    const g = grossura(v); for (const k of v.cordas) {
      const quente = v.tens > 0.55 && Math.hypot(k.pts[k.n].x - k.ax, k.pts[k.n].y - k.ay) > k.L * 0.8 ? 2 : 0;
      for (let i = 0; i < k.n; i++) { const a = k.pts[i], b = k.pts[i + 1], z = quente ? Math.sin(t * 75 + i) * 2 : 0; elo(c, (a.x + b.x) / 2, (a.y + b.y) / 2 + z, Math.atan2(b.y - a.y, b.x - a.x), Math.max(8, Math.hypot(b.x - a.x, b.y - a.y)) * 1.15, g, quente + (i % 2)); }
      elo(c, k.ax, k.ay + 2, Math.PI / 2, 15, g * 1.5, quente); if (quente) { c.globalCompositeOperation = "lighter"; window.Palco.aura(c, k.ax, k.ay, 34, "#ffa040", 0.7); c.globalCompositeOperation = "source-over"; c.globalAlpha = 1; }
    }
  }

  // ---- cenário: arcos, plataformas e correntes penduradas, pintados uma vez por tamanho
  function cenario(W, H) {
    if (C.fundo) return C.fundo; const d = Math.min(1.25, Math.sqrt(1.5e6 / (W * H))), im = document.createElement("canvas"); im.width = W * d; im.height = H * d; const c = im.getContext("2d"); c.scale(d, d);
    const acaso = (i) => { const x = Math.sin(i * 127.1) * 43758.5; return x - Math.floor(x); }, base = C.chao[0].y;
    for (const [y0, alt, lar, cor] of [[base - H * 0.47, H * 0.25, 150, "rgba(24,7,8,.86)"], [base - H * 0.23, H * 0.25, 190, "rgba(16,5,6,.9)"]]) {      // arquibancada: a brasa do fundo aparece pelos vãos
      const n = Math.max(3, Math.round(W / lar)), l = W / n, p = new Path2D(); p.rect(0, y0, W, alt); for (let i = 0; i < n; i++) { const x = (i + 0.5) * l, r = l * 0.3; p.moveTo(x - r, y0 + alt); p.lineTo(x - r, y0 + alt * 0.52); p.arc(x, y0 + alt * 0.52, r, Math.PI, 0); p.lineTo(x + r, y0 + alt); p.closePath(); }
      c.fillStyle = cor; c.fill(p, "evenodd"); c.strokeStyle = "rgba(255,120,44,.4)"; c.lineWidth = 2; c.stroke(p); c.fillStyle = "#2c1210"; c.fillRect(0, y0 - 9, W, 12); c.fillStyle = "rgba(255,140,60,.35)"; c.fillRect(0, y0 + 2, W, 2);
    }
    for (const v of C.vil.values()) if (v.trepa && !v.trepa.parede) for (let y = v.trepa.topo - 8, i = 0; y < C.chao[v.p].y - v.alt * 0.5; y += 15, i++) elo(c, v.trepa.x, y, Math.PI / 2, 21, 7.5, i % 2);
    if (W >= 900) for (const l of [0, 1]) {      // paredes de pedra: por onde tentam escalar
      c.save(); if (l) { c.translate(W, 0); c.scale(-1, 1); } const g = c.createLinearGradient(0, 0, 46, 0); g.addColorStop(0, "#2a1210"); g.addColorStop(1, "#6a4436"); c.fillStyle = g; c.beginPath(); c.moveTo(0, 0); for (let y = C.topo - 40, i = 0; y <= H; y += 38, i++) { const x = 26 + acaso(i + l * 9) * 22; c.lineTo(x, y); c.lineTo(x + 3, y + 34); } c.lineTo(0, H); c.closePath(); c.fill(); c.strokeStyle = "#160606"; c.lineWidth = 3; c.stroke(); c.strokeStyle = "rgba(255,130,50,.55)"; c.lineWidth = 2; c.translate(-3, 0); c.stroke(); c.restore();
    }
    [...C.chao].reverse().forEach((p, n) => {
      const chao = p.y > base - 5, h = chao ? H - p.y + 10 : 30, x0 = p.x0 - (p.x0 <= 1 ? 20 : 0), x1 = p.x1 + (p.x1 >= W - 1 ? 20 : 0), b = new Path2D(), q = Math.ceil((x1 - x0) / 34);
      b.moveTo(x0, p.y); b.lineTo(x1, p.y); if (chao) { b.lineTo(x1 - 8, p.y + h); b.lineTo(x0 + 8, p.y + h); } else for (let i = 0; i <= q; i++) b.lineTo(x1 - ((x1 - x0) * i) / q, p.y + h * (0.6 + 0.75 * acaso(i + n * 31)) + 10 * Math.sin((i / q) * Math.PI)); b.closePath();
      c.save(); c.shadowColor = "rgba(0,0,0,.7)"; c.shadowBlur = 18; c.shadowOffsetY = 10; const g = c.createLinearGradient(0, p.y, 0, p.y + h); g.addColorStop(0, "#8a6a55"); g.addColorStop(0.25, "#5a3a30"); g.addColorStop(1, chao ? "#5a1c0c" : "#3a1610"); c.fillStyle = g; c.fill(b); c.restore();
      c.save(); c.clip(b); c.strokeStyle = "rgba(16,4,4,.6)"; c.lineWidth = 2.5; for (let l = 0, y = p.y + 14; y < p.y + h; y += 26, l++) { c.beginPath(); c.moveTo(x0, y); c.lineTo(x1, y); for (let x = x0 + (l % 2) * 34 + acaso(l + n) * 12; x < x1; x += 68) { c.moveTo(x, y); c.lineTo(x + 3, y + 26); } c.stroke(); }
      c.strokeStyle = "rgba(255,130,50,.75)"; c.lineWidth = 5; c.translate(0, -3); c.stroke(b); c.restore();
      c.fillStyle = "#e9dcc2"; c.fillRect(x0, p.y - 2, x1 - x0, 13); c.fillStyle = "#b99a6a"; c.fillRect(x0, p.y + 9, x1 - x0, 3); c.strokeStyle = "#8a6428"; c.lineWidth = 1.5; c.beginPath(); for (let x = x0 + 6; x < x1 - 12; x += 15) { c.moveTo(x, p.y + 8); c.lineTo(x, p.y + 1.5); c.lineTo(x + 10, p.y + 1.5); c.lineTo(x + 10, p.y + 6); c.lineTo(x + 5, p.y + 6); c.lineTo(x + 5, p.y + 4); } c.stroke();
      c.strokeStyle = "#160606"; c.lineWidth = 3; c.stroke(b); c.font = "700 15px Cinzel, serif"; c.fillStyle = "#ffdca0"; const esq = (p.x0 + p.x1) / 2 < W / 2 - 1; c.textAlign = esq ? "left" : "right"; if (W >= 900 && p.nivel > 1) c.fillText(`N${p.nivel}`, esq ? p.x1 + 9 : p.x0 - 9, p.y + 11); else if (W < 900 && !chao) c.fillText(`N${p.nivel}`, W - 12, p.y + 29); if (!chao) for (const x of [p.x0 + 26, p.x1 - 26]) for (let y = p.y - 6, i = 0; y > C.topo - 10; y -= 17, i++) if (!C.chao.some((z) => z !== p && Math.abs(z.y - y) < 14 && z.x0 < x && z.x1 > x)) elo(c, x, y, Math.PI / 2, 24, 9, i % 2);
    });
    const f = C.fundo = { im }; if (window.createImageBitmap) createImageBitmap(im).then((b) => { f.im = b; }, () => {}); return f;
  }

  function vilao(c, v, t, dt, q) {
    const E = window.Elenco, { aura } = window.Palco, h = v.alt; if (!v.bon || v.bon.k < (h > 300 ? 560 : 300) || v.bon.cat !== v.cat || v.bon.idade !== Math.round(v.fundo * 3)) { if (C.pintou && !parado()) { if (!v.bon) return; } else v.bon = E.boneco(v.cat, h, Math.round(v.fundo * 3)); C.pintou = 1; }
    const alvo = pose(v, t); if (!v.pose || !dt) v.pose = { ...alvo }; else { const k = Math.min(1, dt * (alvo.rapido ? 20 : 9)); for (const i in BASE) v.pose[i] += (alvo[i] - v.pose[i]) * k; }
    v.esf += (((v.fase === "puxa" && v.preso) || v.fase === "trepa" || v.fase === "ruge" ? 1 : 0.2) - v.esf) * Math.min(1, dt * 6); v.gira = (v.gira ?? v.f) + (v.f - (v.gira ?? v.f)) * (dt ? Math.min(1, dt * 14) : 1);
    const F = FOGO[v.sev], e = 0.75 + 0.45 * v.esf + 0.35 * v.raiva, solo = C.chao[v.p] ? C.chao[v.p].y : v.y;
    if (v.modo !== "livre") {
      const d = entre(1 - (solo - v.y) / (h * 1.5), 0.2, 1); c.fillStyle = `rgba(10,2,2,${0.5 * d})`; c.beginPath(); c.ellipse(v.x, solo + 3, h * 0.2 * d + 6, h * 0.035 * d + 2, 0, 0, 7); c.fill();
      c.globalCompositeOperation = "lighter"; aura(c, v.x, v.y - h * 0.5, h * 0.62, F.fora, 0.26 + 0.2 * v.raiva); window.Palco.fogo(c, v.x - v.gira * h * 0.07, v.y - h * 0.28, h * 0.17, h * (0.45 + F.alt) * e, F.dentro, F.fora, t * (0.9 + v.sev * 0.12), Math.round(F.n * (0.5 + 0.5 * q)), v.semente); c.globalCompositeOperation = "source-over"; c.globalAlpha = 1;
    }
    if (v.bon.ped && v.modo !== "livre") {      // a pedra de Sísifo: rola de verdade quando ele empurra
      const r = h * 0.235, bx = v.bx ?? v.x + h * 0.44, a = bx - v.x; v.pedraPerto = Math.sign(a) === v.f && Math.abs(a) < h * 0.52; let nx = bx; if (!v.modo && Math.sign(a) === v.f && Math.abs(a) < h * 0.42) nx = v.x + v.f * h * 0.42; nx = entre(nx, v.x0 - h * 0.18, v.x1 + h * 0.18); v.br = (v.br || 0) + (nx - bx) / r; v.bx = nx;
      c.save(); c.translate(nx, solo - r * 0.96); c.rotate(v.br); c.scale(h, h); c.drawImage(v.bon.ped.im, v.bon.ped.x, v.bon.ped.y, v.bon.ped.w, v.bon.ped.h); c.restore();
    }
    const funda = v.modo === "livre" ? 0 : h * 0.13 * v.fundo;      // quanto mais velho o erro, mais fundo na pedra derretida
    const fogo = (x, y, l, a, s) => { const al = c.globalAlpha; c.save(); c.scale(1 / h, 1 / h); c.globalCompositeOperation = "lighter"; window.Palco.fogo(c, x * h, y * h, l * h, a * h, "#ffb040", "#ff4a10", t * 1.2, 5, s * 0.23); c.restore(); c.globalAlpha = al; };
    const corpo = (al, comp) => { c.save(); c.globalAlpha = al; c.globalCompositeOperation = comp; if (funda) { c.beginPath(); c.rect(v.x - h, solo - h * 3, h * 2, h * 3 + 2); c.clip(); } c.translate(v.x, v.y + funda); c.scale(h * (Math.abs(v.gira) < 0.12 ? 0.12 * (v.f || 1) : v.gira), h); E.desenha(c, v.bon, v.pose, t + v.semente, { esforco: v.esf, fogo: comp === "source-over" ? fogo : null }); c.restore(); };
    corpo(v.alfa ?? 1, "source-over"); if (v.luz > 0.08) corpo(Math.min(0.85, v.luz) * (v.alfa ?? 1), "lighter");
    if (funda > 4 && !v.modo && v.fase !== "trepa") { c.globalCompositeOperation = "lighter"; c.save(); c.translate(v.x, solo + 2); c.scale(1, 0.24); aura(c, 0, 0, h * 0.34, "#ff7a1c", 0.55 + 0.35 * v.fundo); aura(c, 0, 0, h * 0.18, "#ffd070", 0.6 * v.fundo); c.restore(); c.globalCompositeOperation = "source-over"; c.globalAlpha = 1; }
  }

  function quadro(c, W, A, dt, t) {
    const { aura } = window.Palco, q = C.cena ? C.cena.q : 1, H = C.H; C.t = t; C.pintou = 0; if (C.pausa > 0) { C.pausa -= dt; dt *= 0.06; }
    C.lava += (nivelLava(C.taxa, C.meta) - C.lava) * (dt ? Math.min(1, dt * 1.1) : 1); const topo = nivelLavaY();
    if (dt && (C.prox -= dt) <= 0 && C.fila.length) { const ev = C.fila.shift(); jogar(ev); C.prox = entre(1.8 / (C.fila.length + 1), 0.16, 0.7); }
    const s = c.createLinearGradient(0, 0, 0, H); s.addColorStop(0, "rgba(8,2,2,.6)"); s.addColorStop(0.6, "rgba(20,4,2,.35)"); s.addColorStop(1, "rgba(20,4,2,.2)"); c.fillStyle = s; c.fillRect(0, 0, W, H);
    if (C.dentro || C.vitoria) { const g = c.createLinearGradient(0, C.topo * 0.6, 0, C.vitoria ? H : H * 0.55); g.addColorStop(0, "rgba(255,196,96,.8)"); g.addColorStop(1, C.vitoria ? "rgba(150,84,20,.16)" : "rgba(255,170,70,0)"); c.globalCompositeOperation = "lighter"; c.fillStyle = g; c.fillRect(0, 0, W, H); c.globalCompositeOperation = "source-over"; if (C.vitoria && dt && Math.random() < dt * 30) C.p.nasce({ x: sorte(0, W), y: H, vy: sorte(-110, -40), r: sorte(1.4, 3.4), dur: sorte(4, 7), cor: "#ffd260", onda: 9 }); }
    const vs = [...C.vil.values()].sort((a, b) => b.chefe - a.chefe || C.chao[a.p].y - C.chao[b.p].y);
    c.drawImage(cenario(W, H).im, 0, 0, W, H); multidao(c, W, H, t);
    for (const v of vs) { if (dt) { mover(v, dt, t); if (v.modo !== "fora") corda(v, Math.min(dt, 0.034)); } else { v.modo = ""; v.x = v.casa; v.y = C.chao[v.p].y; v.fase = v.chefe ? "ruge" : ["respira", "puxa", "ruge"][vs.indexOf(v) % 3]; v.preso = 1; for (let i = 0; i < 90; i++) corda(v, 0.03); } posicionar(v); }
    if (dt) { afastar(vs); placas(vs, dt); }
    for (const v of vs) if (v.modo !== "fora") { if (v.modo !== "cai") correntes(c, v, t); vilao(c, v, t, dt, q); }
    if (dt && C.taxa != null) ferver(dt, W, topo, q); lava(c, W, H, topo, t, 1);
    C.soltos = C.soltos.filter((v) => { v.tl += dt; const k = v.tl / 3.2; if (k >= 1) return false; v.vy -= 190 * dt; v.y += v.vy * dt; v.alfa = 1 - k * k; v.luz = 0.5; const y = v.y - v.alt * 0.5;      // livre: sobe inteiro, em luz dourada
      c.globalCompositeOperation = "lighter"; for (let i = 3; i > 0; i--) { const l = v.alt * (0.12 + i * 0.09), g = c.createLinearGradient(0, 0, 0, H * 0.9); g.addColorStop(0, "rgba(255,220,130,.5)"); g.addColorStop(1, "rgba(255,190,70,0)"); c.globalAlpha = Math.sin(k * Math.PI) * 0.45; c.fillStyle = g; c.beginPath(); c.moveTo(v.x - l * 0.6, 0); c.lineTo(v.x + l * 0.6, 0); c.lineTo(v.x + l * 1.4, H * 0.9); c.lineTo(v.x - l * 1.4, H * 0.9); c.fill(); } aura(c, v.x, y, v.alt * 0.8, "#ffc64a", 0.8 * (1 - k * k)); c.globalCompositeOperation = "source-over"; c.globalAlpha = 1; vilao(c, v, t, dt, q); if (dt) ouro(v.x, y + v.alt * 0.3, v.alt * 0.25, 2); return true; });
    C.elos = C.elos.filter((o) => { o.t += dt; if (o.t > 1.9) return false; o.vy += 900 * dt; o.x += o.vx * dt; o.y += o.vy * dt; o.a += o.va * dt; c.globalAlpha = Math.min(1, 2 - o.t); elo(c, o.x, o.y, o.a, 26, o.e, 2); c.globalAlpha = 1; return true; });
    C.ondas = C.ondas.filter((o) => { o.t += dt; const k = o.t / o.dur; if (k >= 1) return false; if (k < 0) return true; const r = o.r * (1 + suave(k) * 3.6); c.globalAlpha = (1 - k) * 0.95; c.strokeStyle = o.cor; c.lineWidth = Math.min(o.fina ? 4 : 11, o.r) * (1 - k) + 1; c.beginPath(); c.ellipse(o.x, o.y, r, o.chao ? r * 0.24 : r, 0, 0, 7); c.stroke(); return true; }); c.globalAlpha = 1;
    C.voos = C.voos.filter((o) => voar(c, o, dt)); c.globalCompositeOperation = "lighter"; C.p.desenha(c, dt); c.globalCompositeOperation = "source-over"; c.globalAlpha = 1; placar(c, W, H, dt, t);
    if (dt) { C.abalo *= Math.exp(-dt * 4.2); const f = C.abalo + Math.max(0, Math.sin(t * 1.1) * Math.sin(t * 0.37 + 1)) * C.lava * C.lava * 1.6; C.no.querySelector(".tar-palco").style.transform = f > 0.15 ? `translate(${(Math.sin(t * 57) * f).toFixed(1)}px,${(Math.cos(t * 49) * f * 0.8).toFixed(1)}px)` : ""; }      // só o cenário treme, os nomes ficam firmes
  }
  /** Letreiros do jogo: dano, anúncio e combo. */
  function placar(c, W, H, dt, t) {
    const letra = (s, x, y, tam, cor, al = 1) => { c.globalAlpha = al; c.font = `800 ${tam.toFixed(1)}px Cinzel, serif`; c.textAlign = "center"; c.lineJoin = "round"; c.lineWidth = tam * 0.2; c.strokeStyle = "#1a0503"; c.strokeText(s, x, y); c.fillStyle = cor; c.fillText(s, x, y); c.globalAlpha = 1; }, pop = (k) => 1 + 0.9 * Math.max(0, 1 - k * 7);
    C.textos = C.textos.filter((o) => { o.t += dt; const k = o.t / 1.5; if (k >= 1) return false; letra(o.s, o.x, o.y - 70 * Math.sqrt(k), o.tam * pop(k), o.cor, 1 - k ** 4); return true; });
    if (C.alarme > 0) { C.alarme -= dt * 0.9; const g = c.createRadialGradient(W / 2, H / 2, H * 0.35, W / 2, H / 2, W * 0.7); g.addColorStop(0, "rgba(255,20,0,0)"); g.addColorStop(1, `rgba(255,24,0,${0.55 * Math.max(0, C.alarme) * Math.abs(Math.sin(t * 9))})`); c.fillStyle = g; c.fillRect(0, 0, W, H); }
    const a = C.avisos[0]; if (a) { a.t += dt; const k = a.t / 2.1, y = C.topo + (H - C.topo) * 0.27, tam = Math.min(54, W * 0.062); if (k >= 1) C.avisos.shift(); else { const al = Math.min(1, (1 - k) * 5, k * 14); letra(a.s, W / 2, y, tam * (1 + 0.6 * Math.max(0, 1 - k * 9)), a.cor, al); letra(a.sub, W / 2, y + tam * 0.72, tam * 0.4, "#ffeccb", al); } }
    const falta = JANELA - (t - C.combo.t); if (C.combo.n > 1 && falta > 0) { const k = (t - C.combo.t) / 1.5, x = W < 900 ? W / 2 : W * 0.86, y = C.topo + (W < 900 ? 150 : 92), tam = Math.min(60, W * 0.1); letra(`Combo x${C.combo.n}`, x, y, tam * pop(k), "#ffd75e"); c.fillStyle = "rgba(26,5,3,.85)"; c.fillRect(x - 92, y + 14, 184, 10); c.fillStyle = "#ffd75e"; c.fillRect(x - 90, y + 16, (180 * falta) / JANELA, 6); }
  }
  /** Brasas, bolhas e jatos de lava: tudo na medida da taxa de erros. */
  function ferver(dt, W, topo, q) {
    const ferve = C.taxa > 10 * C.meta ? 1.7 : 1, n = (0.05 + C.lava * C.lava) * 45 * dt * q * ferve; for (let i = Math.floor(n + Math.random()); i > 0; i--) C.p.nasce({ x: sorte(0, W), y: topo + sorte(0, 60), vx: sorte(-18, 18), vy: sorte(-210, -60), g: -8, r: sorte(1, 3.2), dur: sorte(2, 4.2), cor: Math.random() < 0.3 ? "#ffd27a" : "#ff7a24", onda: 10 });
    C.bolha -= dt; if (C.bolha > 0) return; C.bolha = sorte(0.5, 1.4) * (1.5 - C.lava * 1.3) / ferve;
    const x = sorte(0.03, 0.97) * W, y = topo + sorte(6, 40), f = C.lava > 0.6 && Math.random() < 0.4; C.ondas.push({ x, y, r: 7, cor: "#ffcf70", t: 0, dur: 0.8, chao: 1 }); for (let i = f ? 26 : 7; i > 0; i--) C.p.nasce({ x: x + sorte(-6, 6), y, vx: sorte(-50, 50), vy: -sorte(60, f ? 460 : 190), g: 420, r: sorte(1.6, f ? 5 : 3.4), dur: sorte(0.6, 1.4), cor: i % 3 ? "#ff7a1c" : "#ffd070" });
  }
  function voar(c, o, dt) {
    const { luz } = window.Palco; o.t += dt; const k = o.t / o.dur;
    if (o.alma) {      // alma livre: sobe em espiral até o medalhão de quem respondia por ela
      if (k >= 1) { reagir(o.dono, "resolveu"); return false; }
      const a = ancora(o.dono, o.x), e = suave(k), x = o.x + (a.x - o.x) * e + Math.sin(k * 12) * 22 * (1 - k), y = o.y + (a.y - o.y) * e; luz(c, x, y, 40, "#ffd260", 1 - k * k * 0.5); luz(c, x, y, 18, "#fff6dc", 1); c.globalAlpha = 1; C.p.nasce({ x, y, vx: sorte(-20, 20), vy: sorte(0, 60), r: sorte(1.6, 3.6), dur: 1, cor: "#ffd260" }); return true;
    }
    const v = o.v, [bx, by] = meio(v), y0 = o.ev.tipo === "nasceu" ? -40 : C.topo - 10, x0 = o.ev.tipo === "nasceu" ? bx - v.f * 160 : o.x; if (k >= 1) { if (C.vil.get(v.id) === v) acertou(o); return false; }
    const ponta = o.ev.tipo === "resolveu" ? k * k : k * k * 0.7 + k * 0.3, ptoX = (f) => x0 + (bx - x0) * f, ptoY = (f) => y0 + (by - y0) * f;
    if (o.ev.tipo === "resolveu") { const f = Math.max(0, ponta - 0.3); c.globalCompositeOperation = "lighter"; c.lineCap = "round"; for (const [w, z] of [[18, "rgba(255,190,60,.35)"], [8, "#ffd260"], [3, "#fffbe8"]]) { c.strokeStyle = z; c.lineWidth = w; c.beginPath(); c.moveTo(ptoX(f), ptoY(f)); c.lineTo(ptoX(ponta), ptoY(ponta)); c.stroke(); } c.globalCompositeOperation = "source-over"; }      // lança de ouro
    else for (let i = 0; i < 9; i++) { const f = Math.max(0, ponta - i * 0.035); luz(c, ptoX(f), ptoY(f), (o.ev.tipo === "nasceu" ? 44 : 26) - i * 2.4, i ? o.cor : "#fff0c8", 1 - i / 9); }
    c.globalAlpha = 1; return true;
  }
  /** Ladrilho sem emenda da lava, montado uma vez: copiar o vídeo a cada quadro custava 30 ms. */
  function textura() {
    if (C.lad || !C.tex.complete || !C.tex.naturalWidth) return C.lad;
    const k = document.createElement("canvas"), i = C.tex, w = i.naturalWidth, h = i.naturalHeight; k.width = 1536; k.height = 220;
    const c = k.getContext("2d"); for (const e of [1, -1]) { c.setTransform(e, 0, 0, 1, e < 0 ? 1536 : 0, 0); c.drawImage(i, w * 0.34, h * 0.79, w * 0.6, h * 0.2, 0, 0, 769, 220); }
    C.lad = k; if (window.createImageBitmap) createImageBitmap(k).then((b) => { C.lad = b; }, () => {}); return k;
  }
  /** Lava: a altura é a taxa de erros em 24 h contra a meta. Sem dado, sem lava. */
  function lava(c, W, H, topo, t, alfa) {
    if (C.taxa == null) return;
    const a = 0.5 + C.lava * 0.6, onda = (x) => topo + (Math.sin(x * 0.011 + t * 0.9) * 7 + Math.sin(x * 0.027 - t * (1 + C.lava)) * 4) * a, tex = textura(), crista = () => { c.beginPath(); for (let x = 0; x <= W + 24; x += 24) x ? c.lineTo(x, onda(x)) : c.moveTo(x, onda(x)); };
    c.save(); crista(); c.lineTo(W + 24, H); c.lineTo(0, H); c.closePath(); c.clip(); c.globalAlpha = alfa; c.fillStyle = "#a3260a"; c.fillRect(0, topo - 24, W, H);
    if (tex) { const l = Math.max(1500, W * 1.35), dx = -((t * 20 * a) % l); for (const x of [dx, dx + l]) if (x < W) c.drawImage(tex, x, topo - 20 + Math.sin(t * 0.7) * 4, l + 1, Math.max(H - topo + 26, 90)); }
    const g = c.createLinearGradient(0, topo - 14, 0, H); g.addColorStop(0, "rgba(255,205,90,.95)"); g.addColorStop(0.16, "rgba(255,120,20,.5)"); g.addColorStop(0.5, "rgba(200,40,8,.1)"); g.addColorStop(1, "rgba(30,4,2,.6)"); c.fillStyle = g; c.fillRect(0, topo - 24, W, H); c.restore();
    c.globalAlpha = 1; crista(); c.strokeStyle = "#ffe9a8"; c.lineWidth = 3; c.stroke();
    c.globalCompositeOperation = "lighter"; for (let i = 0; i < 6; i++) { const x = ((i * 0.618 + t * 0.012 * (i % 2 ? 1 : -1)) % 1 + 1) % 1 * W; window.Palco.aura(c, x, onda(x) + 20, 90 + 30 * Math.sin(t * 0.8 + i), "#ff9a2a", 0.28 * C.lava + 0.06); } c.globalCompositeOperation = "source-over"; c.globalAlpha = 1;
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
  window._tartaroTeste = { mudancas, foto, agrupar, nivelLava, juntar, arrumar, alturaMin, vidas, combo, mesclar, FOGO };
  window.logTartaro = { mudancas, foto, juntar };      // o Ômega e o Olimpo leem os mesmos eventos
})();
