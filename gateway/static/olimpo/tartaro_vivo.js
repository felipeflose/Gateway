// Tártaro: um jogo que o log joga. O processo manda; a mitologia é só o personagem.
// Cada categoria de erro tem um nicho e um vilão. Mais erros, mais solto; zero erros, pedra. O alvo do trabalho de Hércules
// arrebenta a corrente e luta no centro. Contrato e medidas: docs/specs/olimpo-vivo/FASE_9.md.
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
  const SEMI = { orfeu: "falador", perseu: "investigador", pegaso: "pilulas", dedalo: "obsidian-graph", quiron: "gateway", talos: "mac-mini" }, NINGUEM = "desconhecido";
  const TAXA_ROTA = "/v1/tartaro/metricas?incluir_metricas=true", RAPIDA = "/v1/tartaro/erros?limit=60", FRESCO = { cache: "no-store" };

  const catDe = (e) => (VILOES[e.categoria_erro] ? e.categoria_erro : "desconhecido");
  const causaDe = (e) => e.fingerprint || e.erro_id;      // erro_id muda a cada hora para a mesma causa
  /** Quem causou de verdade: guardião ou semideus com nome. "admin", "semideus" e afins não são autores; aí vale o semideus dono do app. */
  const REAIS = new Set([...Object.values(SEMI), "egide", "jano", "caronte", "prometeu", "mnemosine", "nemesis", "arquimedes", "atlas", "demeter", "socrates", "cerbero", "odisseu", "hestia", "hermes", "argos", "hercules", "iolau"]);
  const donoDe = (e) => { const a = String(e.agente || "").toLowerCase(), id = SEMI[a] || a, app = String(e.app || "").toLowerCase(); return REAIS.has(id) && id !== "gateway" ? id : a === "quiron" ? "gateway" : REAIS.has(app) && app !== "gateway" ? app : NINGUEM; };
  const nomeDe = (id) => (id === NINGUEM ? "autor não registrado" : (window.NOMES_AGENTES || {})[id] || { hercules: "Hércules", iolau: "Iolau" }[id] || id);
  const milhar = (n) => Number(n || 0).toLocaleString("pt-BR");

  /** O que mudou no log entre duas leituras. Quem saiu de uma lista cortada pelo limite não vira "resolvido"; de uma leitura `inteira`, sim. */
  function mudancas(antes, erros, agora, lido = agora, inteira = false) {
    if (!antes) return [];
    const abertas = new Set([...antes.values()].filter((a) => a.aberto).map((a) => a.causa)), out = [], vistas = new Set();
    for (const e of erros) {
      const a = antes.get(e.erro_id), aberto = e.status !== "resolvido", causa = causaDe(e), oc = Number(e.ocorrencias || 1), ev = { cat: catDe(e), causa, dono: donoDe(e), erro_id: e.erro_id, em: Number(e.atualizado_em || 0), n: a && aberto ? oc - a.oc : oc };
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
      const id = catDe(e), v = g.get(id) || { id, cat: id, oc: 0, causas: new Set(), sev: 0, nivel: 1, desde: Infinity, donos: new Map(), apps: new Map() }, n = Number(e.ocorrencias || 1), d = donoDe(e);
      v.oc += n; v.causas.add(causaDe(e)); v.nivel = Math.max(v.nivel, Number(/N([123])/.exec(e.nivel_atual || "")?.[1] || 1)); v.sev = Math.max(v.sev, SEV[e.severidade] ?? 1); v.desde = Math.min(v.desde, Number(e.criado_em) || Infinity);
      v.donos.set(d, (v.donos.get(d) || 0) + n); if (e.app) v.apps.set(e.app, (v.apps.get(e.app) || 0) + n); g.set(id, v);
    }
    return [...g.values()].sort((a, b) => b.oc - a.oc);
  }
  /** Causas abertas, uma a uma: cada sombra da arquibancada é uma delas. */
  function causasAbertas(erros) {
    const m = new Map(); for (const e of erros) if (e.status !== "resolvido") { const id = causaDe(e), x = m.get(id) || { id, oc: 0, sev: 0 }; x.oc += Number(e.ocorrencias || 1); x.sev = Math.max(x.sev, SEV[e.severidade] ?? 1); m.set(id, x); }
    return [...m.values()].sort((a, b) => b.oc - a.oc);
  }
  /** Estátuas: toda categoria com zero erros abertos. Data da última resolução, ou nenhuma se o log não guarda; `heroi` se um trabalho de Hércules a venceu. */
  function trofeus(erros, vivos, trabalhos = []) {
    const m = new Map(); for (const e of erros) { const c = catDe(e), q = Number(e.resolvido_em || e.atualizado_em || 0); if (e.status === "resolvido" && !vivos.has(c) && q > (m.get(c)?.quando || -1)) m.set(c, { cat: c, quando: q, oc: Number(e.ocorrencias || 1) }); }
    for (const t of trabalhos) if (t.status === "vencido" && VILOES[t.categoria] && !vivos.has(t.categoria)) { const x = m.get(t.categoria) || { cat: t.categoria, quando: 0 }; x.heroi = 1; x.quando = Math.max(x.quando, Number(t.avaliado_em || 0)); m.set(t.categoria, x); }
    for (const c of Object.keys(VILOES)) if (!vivos.has(c) && !m.has(c)) m.set(c, { cat: c, quando: 0 });
    return [...m.values()].sort((a, b) => b.quando - a.quando);
  }
  /** Lava: 0 a 1, em escala log, contra a meta. 23 vezes a meta (1.159 contra 50) já é fosso cheio. */
  const nivelLava = (taxa, meta) => (taxa == null ? 0 : Math.min(1, Math.log2(1 + taxa / meta) / Math.log2(24)));

  /** Muitos eventos de uma vez viram um por vilão, agente e tipo: nada do log se perde e a cena não estoura. */
  function juntar(evs) {
    const m = new Map();
    for (const e of evs) { const k = `${e.tipo}|${e.cat}|${e.dono}`, x = m.get(k); if (x) { x.n += e.n; x.q++; } else m.set(k, { ...e, q: 1 }); }
    return [...m.values()].slice(0, 24);
  }

  /** Liberdade de cada vilão, em log: o que está aberto na categoria contra a maior categoria do log lido. Resolver esvazia, repetir enche. */
  function vidas(erros) {
    const ab = new Map(), tot = new Map();
    for (const e of erros) { const c = catDe(e), n = Number(e.ocorrencias || 1); tot.set(c, (tot.get(c) || 0) + n); if (e.status !== "resolvido") ab.set(c, (ab.get(c) || 0) + n); }
    const teto = Math.log(1 + Math.max(1, ...tot.values())); return new Map([...tot.keys()].map((c) => [c, Math.log(1 + (ab.get(c) || 0)) / teto]));
  }
  /** Combo: erros resolvidos em sequência, com até 10 s entre uma e outra. */
  const JANELA = 10, combo = (c, q, t) => ({ n: t - c.t <= JANELA ? c.n + q : q, t });
  /** Leitura nova por cima da anterior: vale o registro mais recente de cada erro. A leitura rápida só traz os últimos. */
  function mesclar(antes, novos, completa) {
    const a = new Map(antes.map((e) => [e.erro_id, e])), m = completa ? new Map() : a;
    for (const e of novos) { const x = a.get(e.erro_id); m.set(e.erro_id, x && Number(x.atualizado_em || 0) > Number(e.atualizado_em || 0) ? x : e); }
    return [...m.values()];
  }

  // ---- medidas (docs/specs/olimpo-vivo/FASE_9.md, "Medidas"): tudo em fração da tela, conferível
  const ORDEM = Object.keys(VILOES), NICHO = { l: 0.09, a: 0.22 };
  /** 15 nichos em duas fileiras: 9 em cima e 6 embaixo, 3 de cada lado, para o centro ficar livre para a luta.
   *  No celular a luta vem primeiro e os nichos descem em três colunas, só os que têm erro aberto. */
  function medidas(W, H, topo, vivos = ORDEM) {
    const mortos = ORDEM.length - vivos.length;
    if (W < 900) {
      const l = (W - 40) / 3, a = 150, chao = topo + 330, y0 = chao + 68 + 112 * Math.max(1, Math.ceil(mortos / 5)), cats = ORDEM.filter((c) => vivos.includes(c));
      const nichos = new Map(cats.map((c, i) => [c, { x: 10 + (i % 3) * (l + 10), y: y0 + Math.floor(i / 3) * (a + 56), l, a }]));
      return { cel: 1, nichos, chao, lava: y0 + Math.ceil(cats.length / 3) * (a + 56) + 16, altura: y0 + Math.ceil(cats.length / 3) * (a + 56) + 164, solto: 205, heroi: 181, vao: W * 0.27, pedra: 62, pedraY: chao + 114, lados: [[14, W - 14]] };
    }
    const l = W * NICHO.l, a = H * NICHO.a, vao = (W - 9 * l) / 10, y0 = Math.max(topo, H * 0.135), y1 = y0 + a + 50, col = [0, 1, 2, 6, 7, 8], chao = H * 0.84;
    const nichos = new Map(ORDEM.map((c, i) => { const k = i < 9 ? i : col[i - 9]; return [c, { x: vao + k * (l + vao), y: i < 9 ? y0 : y1, l, a }]; })), fim = 3 * (l + vao);
    return { cel: 0, nichos, chao, lava: H * 0.86, altura: H, solto: H * 0.34, heroi: H * 0.3, vao: Math.max(W * 0.1, H * 0.15), pedra: Math.min(H * 0.12, chao - y1 - a - 40), pedraY: chao, lados: [[8, fim], [W - fim, W - 8]] };
  }
  /** Altura no nicho: 8vh + 14vh * log10(1+ocorrências) / log10(1+maior). Aqui 1vh é 1/22 do nicho; a largura acompanha a altura. */
  const corpo = (oc, max, n) => (n.a / 22) * (8 + (14 * Math.log10(1 + oc)) / Math.log10(1 + Math.max(max, oc, 1)));
  /** Corrente ao contrário da liberdade: pouco erro, grossa e muita; muito erro, fina, pouca e em brasa. */
  const corrente = (lib) => ({ grossa: 15 - 9 * lib, voltas: Math.max(2, Math.round(5 - 4 * lib)), quente: lib > 0.72 });
  /** Quem causou, do maior para o menor, em % de todas as ocorrências. O que o log não atribui a ninguém fica por último. */
  const pct = (g) => { const tot = [...g.donos.values()].reduce((a, b) => a + b, 0) || 1; return [...g.donos].sort((a, b) => (a[0] === NINGUEM) - (b[0] === NINGUEM) || b[1] - a[1]).map(([d, n]) => ({ d, n, p: Math.round((100 * n) / tot) })); };

  const autores = (g, n) => pct(g).filter((x) => x.d !== NINGUEM).slice(0, n);

  // ---- Hércules: o que GET /v1/admin/hercules diz
  const FALHOU = { reprovado: "o conserto não passou nos testes", erro: "a tentativa deu erro", sem_mudanca: "nenhuma mudança saiu", sem_efeito: "o erro continuou igual", revertido: "o conserto foi desfeito" };
  const VENCEU = { vencido: "o erro parou de aparecer", aplicado: "conserto aplicado, em observação", parcial: "o erro caiu, mas ainda aparece" };
  const ETAPA = { testando_antes: "examina o terreno", trabalhando: "procura a causa", testando: "testa o conserto", aplicando: "aplica o conserto", reiniciando: "confere o resultado" };
  const vetor = (x) => (Array.isArray(x) ? x : []), acabou = (t) => !!(FALHOU[t.status] || VENCEU[t.status]);
  /** Trabalhos que mudaram de estado entre duas leituras. A primeira leitura não é novidade. */
  const novidades = (antes, trabalhos) => (antes ? trabalhos.filter((t) => acabou(t) && VILOES[t.categoria] && antes.get(t.trabalho_id) !== t.status) : []);
  /** Dano só quando o log mostra queda. */
  const dano = (t) => (t.ocorr_depois != null && t.ocorr_antes != null && Number(t.ocorr_depois) < Number(t.ocorr_antes) ? Number(t.ocorr_antes) - Number(t.ocorr_depois) : 0);
  // a etapa manda na pose. Luta: só quem mexe no código agora, e dentro do tempo que o hercules.py dá à etapa (50 min no motor, minutos para aplicar).
  // Examinar, testar e conferir é leitura, tenha a idade que tiver: em "reiniciando" ele espera a fila parar, por até 2 h.
  const LUTA = { trabalhando: 3600, aplicando: 900 }, LEITURA = new Set(["testando_antes", "testando", "reiniciando"]);
  const PORQUE = { reiniciando: "conserto aplicado, espera a fila parar para reiniciar" };
  /** O que Hércules faz: "luta", "le", "parado" (há andamento, mas sem avanço) ou "guarda". */
  function acaoDe(a, agora = Date.now() / 1000) { return !a || !a.etapa ? "guarda" : LEITURA.has(a.etapa) ? "le" : agora - Number(a.desde || 0) <= (LUTA[a.etapa] || 0) ? "luta" : "parado"; }
  /** Quem está solto: só o vilão do trabalho em execução agora. Conferindo ou parado, ninguém. */
  function escolher(d, agora) {
    const a = d && d.andamento, cat = a && a.familia && a.familia.categoria; return cat && VILOES[cat] && acaoDe(a, agora) === "luta" ? { cat, vivo: 1 } : null;
  }
  /** A última luta terminada, para quando o Felipe pedir o replay. */
  function ultimaLuta(d) { const t = vetor(d && d.trabalhos).filter((x) => acabou(x) && VILOES[x.categoria]).sort((a, b) => fimDe(b) - fimDe(a))[0]; return t ? { cat: t.categoria, t, revendo: 1 } : null; }
  const fimDe = (t) => Number(t.avaliado_em || t.aplicado_em || t.criado_em || 0);

  // ---- estado do jogo: sobrevive ao redesenho da aba
  const C = { antes: null, lido: 0, erros: [], tar: {}, grupos: [], vil: new Map(), fila: [], conta: new Map(), lat: [], pendente: [], ok: 0, taxaEm: 0, voos: [], elos: [], textos: [], ondas: [], avisos: [], fora: [], trofeus: [], pedras: new Map(), extra: [], extraT: 0, combo: { n: 0, t: -99 }, taxa: null, meta: 50, taxaT: 0, lava: 0, abalo: 0, abaloT: 0, cam: 0, vitoria: false, no: null, cena: null, p: null, W: 0, H: 0, bolha: 0, t: 0,
    her: null, herAntes: null, herOk: 0, etapa: null, luta: null };
  const HE = { x: 0, y: 0, dx: 0, fase: "guarda", tf: 0.6, gira: 1, f: 1, pose: null, rastro: [], bateu: 0 };
  const parado = () => window.Palco.parado(), corVar = (id) => `var(--ag-${id},var(--bronze))`, corReal = (id) => window.Palco.corDe(id);
  const sorte = (a, b) => a + Math.random() * (b - a), entre = (x, a, b) => Math.max(a, Math.min(b, x)), suave = (k) => k * k * (3 - 2 * k), solta = (k) => 1 - (1 - k) ** 3;
  const FOGO = [{ dentro: "#e39a48", fora: "#c98436" }, { dentro: "#ffd070", fora: "#ffab2e" }, { dentro: "#ffa63c", fora: "#ff6a00" }, { dentro: "#ff9a50", fora: "#ff2a1c" }];      // uma cor por gravidade: chama e contorno
  const VARIOS = new Set(ORDEM.filter((c) => /as$/.test(VILOES[c][0]) || c === "contexto_estouro"));
  const quando = (s) => new Date(Number(s) * 1000).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }).replace(",", " às"), dia = (s) => new Date(s * 1000).toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit", year: "2-digit" });

  // ---- leitura do log
  /** A arena sai na hora: o log vem sozinho, sem esperar as outras leituras da aba. */
  window.arenaTartaro = function (el) {
    if (!el.querySelector(".tartaro-vivo")) montar(el); if (C.antes) return ler([], false, true);
    pintarNumeros();
    api("/v1/tartaro/erros?limit=500", FRESCO).then((d) => { if (C.no.isConnected && !C.antes) ler(d.erros || [], true); }, () => {});
  };
  window.renderTartaroVivo = function (el, { erros, tar }) {
    if (!el.querySelector(".tartaro-vivo")) montar(el);
    C.tar = tar; ler([...C.extra, ...erros], true); buscarTaxa(); completar();
  };
  function ler(novos, completa, mudo = false) {
    const agora = Date.now() / 1000, erros = mesclar(C.erros, novos, completa), primeira = !C.antes, evs = mudo ? [] : juntar(mudancas(C.antes, erros, agora, C.lido, completa && novos.length < 500));
    C.antes = foto(erros); C.erros = erros; C.lido = agora; C.grupos = agrupar(erros); C.vidas = vidas(erros); C.fora = causasAbertas(erros);
    if (!parado()) C.fila.push(...evs); C.ok = Date.now();
    if (completa) C.alem = Math.max(0, Number(C.tar.erros_abertos ?? 0) - C.erros.filter((e) => e.status !== "resolvido").length);      // abertos que não couberam na leitura
    contarTrofeus(); medir(); lugares(primeira); for (const ev of evs) C.pendente.push({ quando: Date.now(), ev, t0: performance.now() }); while (C.fila.length) jogar(C.fila.shift());      // o que mudou joga já, no quadro seguinte à leitura
    C.vitoria = !C.grupos.length && !C.alem; pintarNumeros(); C.cena.acorda();
  }
  const contarTrofeus = () => { C.trofeus = trofeus(C.erros, new Set(C.grupos.map((g) => g.cat)), vetor(C.her && C.her.trabalhos)); if (C.alem > 0) C.trofeus = C.trofeus.filter((o) => o.quando); };      // log cortado: só vira estátua quem tem vitória registrada
  /** O log traz os 500 últimos. Se há mais abertos, completa por categoria; de quem não tem aberto, busca a última vitória. A cada 15 s. */
  function completar() {
    if (Date.now() - C.extraT < 15000) return; C.extraT = Date.now(); const vivos = new Set(C.grupos.map((g) => g.cat)), cats = vetor(C.tar.por_categoria).map((x) => x.categoria_erro).filter((c) => VILOES[c]);
    const pedidos = cats.filter((c) => C.alem > 0 || !vivos.has(c)).flatMap((c) => [`/v1/tartaro/erros?categoria=${c}&status=aberto&limit=500`, ...(C.alem > 0 ? [`/v1/tartaro/erros?categoria=${c}&status=escalado_n3&limit=500`] : []), `/v1/tartaro/erros?categoria=${c}&status=resolvido&limit=1`]);
    Promise.all(pedidos.map((r) => api(r, FRESCO).then((d) => d.erros || [], () => []))).then((l) => { C.extra = l.flat(); if (C.no.isConnected && C.extra.length) { ler(C.extra, false, true); C.alem = Math.max(0, Number(C.tar.erros_abertos ?? 0) - C.erros.filter((e) => e.status !== "resolvido").length); contarTrofeus(); pintarNumeros(); } });
  }
  function lerHeroi() {
    return api("/v1/admin/hercules", FRESCO).then((d) => {
      if (!C.no.isConnected) return; const l = vetor(d.trabalhos), a = d.andamento, k = a ? `${a.trabalho_id}:${a.etapa}` : "";
      C.herOk = Date.now(); const L = C.luta;      // o resultado do trabalho em curso fecha a luta; o de outro só é avisado, ninguém se solta por ele
      for (const t of novidades(C.herAntes, l).slice(0, 3).reverse()) { if (L && L.vivo && L.cat === t.categoria) L.res = t; else if (!parado()) contarFim(t); } C.herAntes = new Map(l.map((t) => [t.trabalho_id, t.status]));
      const nova = C.etapa != null && a && k !== C.etapa; C.etapa = k; C.her = d; if (nova) C.pendente.push({ quando: Date.now(), ev: { tipo: "etapa", cat: a.familia && a.familia.categoria, em: 0 }, t0: performance.now() });
      if (!parado()) aoVivo(nova); contarTrofeus(); pintarTrabalho(); C.cena.acorda();
    }, () => { pintarTrabalho(); });
  }
  /** Trabalho de verdade entra na hora: tira a memória de cena, solta o alvo; etapa nova é golpe já. */
  function aoVivo(nova) {
    const cat = temTrabalho(), L = C.luta; if (!C.W) return; if (L && !L.vivo && L.revendo && C.her.andamento) fechar(L.v); if (!cat) return; if (!C.luta) comecar({ cat, vivo: 1 });
    if (nova && C.luta && C.luta.vivo && C.luta.fase === "luta") { C.luta.para = 0; C.luta.forte = 0; HE.forte = 1; HE.fase = "golpe"; HE.tf = 0.22; HE.rastro.length = 0; anunciar("Golpe novo de Hércules", ETAPA[C.her.andamento.etapa] || String(C.her.andamento.etapa || ""), "#ffd98a"); }
  }
  function buscarTaxa() {      // o servidor recalcula a métrica de hora em hora: a tela diz a idade dela
    if (Date.now() - C.taxaT < 300000) return; C.taxaT = Date.now();
    api(TAXA_ROTA, FRESCO).then((d) => {
      C.taxaEm = Number(d.calculado_em || 0);
      const m = (d.metricas || []).find((x) => x.id === "tar_d01_vol_24h"), v = m && Number(m.valor), meta = m && Number(String(m.meta).replace(/[^\d.]/g, ""));
      C.taxa = m && Number.isFinite(v) ? v : null; if (meta) C.meta = meta;
    }, () => { C.taxa = null; }).finally(() => { if (C.no.isConnected) { pintarNumeros(); C.cena.acorda(); } });
  }

  // ---- página: HUD e nichos clicáveis; o resto é o canvas
  function montar(el) {
    el.innerHTML = `<section class="palco-cheio tartaro-vivo"><div class="tar-palco">
      <video src="/static/olimpo/fundo/tartaro-lava.mp4" poster="/static/olimpo/fundo/tartaro-lava.jpg" muted loop playsinline preload="none" aria-hidden="true" tabindex="-1"></video>
      <canvas aria-hidden="true"></canvas></div>
      <button type="button" class="tar-chefe" hidden></button><div class="tar-celas"></div><button type="button" class="tar-heroi" aria-label="Hércules: abrir os trabalhos"></button>
      <p class="tar-vazio" hidden></p><section class="tar-trabalho" aria-label="Os doze trabalhos"></section></section>`;
    const extra = document.getElementById("rodapeExtra"); extra.innerHTML = '<button type="button" class="tar-causas"></button><button type="button" class="tar-pedras"></button>'; C.botoes = extra;
    C.no = el.querySelector(".tartaro-vivo"); C.p = window.Palco.particulas(300); C.fundo = null; C.vista = ""; const acha = (s) => C.no.querySelector(s);
    acha(".tar-chefe").onclick = () => abrirCadeia(acha(".tar-chefe").dataset.cat); acha(".tar-heroi").onclick = () => go("hercules");
    extra.children[0].onclick = () => abrirCadeia(null); extra.children[1].onclick = abrirTrofeus;
    acha(".tar-trabalho").onclick = (ev) => { if (!ev.target.closest(".tar-rever")) return; const q = ultimaLuta(C.her); if (q && !C.luta && !C.her.andamento && C.W) comecar(q); C.cena.acorda(); };      // só passa se pedirem, e uma vez
    C.cena = window.Palco.cena({ nome: "Tártaro", canvas: acha("canvas"), video: acha("video"), quadro, fps: () => { if (C.cena && C.cena.q < 0.9) C.lento = 1; return C.luta && !C.lento ? 60 : 30; } });
    if (window.ResizeObserver) new ResizeObserver(() => { if (!C.no.isConnected || (C.no.clientWidth === C.W && C.no.clientHeight === C.H)) return; medir(); lugares(); C.cena.acorda(); }).observe(C.no);
    lerHeroi(); clearInterval(C.relogio); let lendo = false, lendoH = false;      // o servidor não tem SSE: a cada 1 s, sem cache, só com a tela à vista
    C.relogio = setInterval(() => {
      if (!C.no.isConnected) return clearInterval(C.relogio);
      if (document.hidden) return; relogio(); if (!lendoH) { lendoH = true; lerHeroi().finally(() => { lendoH = false; }); }
      if (lendo) return; lendo = true; const t0 = performance.now(); completar(); buscarTaxa();
      api(RAPIDA, FRESCO).then((d) => { C.rede = performance.now() - t0; if (C.no.isConnected) { ler(d.erros || [], false); relogio(); } }, () => {}).finally(() => { lendo = false; });
    }, 1000);
  }
  const idade = (s) => (s < 60 ? `${Math.floor(s)} s` : s < 3600 ? `${Math.floor(s / 60)} min` : `${Math.floor(s / 3600)} h`);
  /** AO VIVO é a leitura do log, com a hora dela. Passou de 5 s sem resposta, o selo cai. */
  function relogio() {
    window._leituraDoLog = C.ok || 0; window.pintarSelo(); pintarTrabalho(); const h = C.no.querySelector(".tar-hora"); if (h) h.textContent = new Date(C.herOk).toLocaleTimeString("pt-BR"); const t = document.querySelector(".tar-taxa"); if (t) t.textContent = rotuloTaxa();
  }
  const rotuloTaxa = () => `em 24 h, meta ${C.meta}${C.taxaEm ? `, de há ${idade(Math.max(0, Date.now() / 1000 - C.taxaEm))}` : ""}`;
  /** Número que muda anda até o valor novo, passando pelos do meio. */
  function conta(k, alvo) { const x = C.conta.get(k); if (!x || parado()) C.conta.set(k, { v: alvo, alvo }); else x.alvo = alvo; return `<span data-conta="${k}">${milhar(Math.round(C.conta.get(k).v))}</span>`; }
  function contar(dt) { for (const [k, x] of C.conta) if (x.v !== x.alvo) { const d = x.alvo - x.v, p = Math.max(Math.abs(d) * 5 * dt, 12 * dt); x.v = Math.abs(d) <= p ? x.alvo : x.v + Math.sign(d) * p; const s = milhar(Math.round(x.v)); document.querySelectorAll(`[data-conta="${k}"]`).forEach((e) => { if (e.textContent !== s) e.textContent = s; }); } }
  /** Prova no console: do registro no log até o quadro pintado. latenciaTartaro() */
  function medirLatencia() { const p = performance.now(), prontos = C.pendente.filter((x) => x.pintado); C.pendente = C.pendente.filter((x) => !x.pintado); C.pendente.forEach((x) => { x.pintado = 1; });      // conta no quadro seguinte ao desenho
    for (const x of prontos) C.lat.push({ evento: x.ev.tipo, vilao: (VILOES[x.ev.cat] || [""])[0], rede_ms: Math.round(C.rede || 0), leitura_ate_tela_ms: Math.round(p - x.t0), log_ate_tela_ms: x.ev.em ? Math.round(x.quando - x.ev.em * 1000 + p - x.t0) : null }); if (C.lat.length > 200) C.lat.splice(0, C.lat.length - 200); }
  window.latenciaTartaro = () => { console.table(C.lat); return C.lat; };
  function medir() {
    const W = C.no.clientWidth, vivos = C.grupos.map((g) => g.cat), topo = (parseFloat(getComputedStyle(C.no).getPropertyValue("--topo")) || 96) + 56;      // menu e barra do chefe, visível ou não
    C.no.style.height = W < 900 ? `${medidas(W, 0, topo, vivos).altura}px` : ""; C.W = W; C.H = C.no.clientHeight; C.M = medidas(W, C.H, topo, vivos);
    const chave = `${W}x${C.H}:${[...C.M.nichos.keys()].join()}`; if (chave !== C.chave) { C.chave = chave; C.fundo = null; } HE.y = C.M.chao; HE.alt = C.M.heroi; if (!HE.x) HE.x = W / 2;
  }
  const semCor = (id) => (/^[\w-]+$/.test(id) ? corVar(id) : "");
  /** Um botão por nicho. Nicho sem erro aberto fica vazio, com o zero escrito. */
  function pintarNicho(cat) {
    const caixa = C.no.querySelector(".tar-celas"), n = C.M.nichos.get(cat); let b = caixa.querySelector(`[data-cat="${cat}"]`); if (!n) { if (b) b.remove(); return; }
    if (!b) { b = document.createElement("button"); b.type = "button"; b.className = "cela"; b.dataset.cat = cat; b.onclick = () => abrirCadeia(cat); caixa.append(b); }
    const v = C.vil.get(cat), [nome, erro] = VILOES[cat], o = v ? autores(v, 2) : [], solto = v && v.modo !== "preso" && C.luta && C.luta.cat === cat, lib = v ? v.lib : 0;
    const html = `${o[0] ? `<i class="cela-dono">${medalhao(o[0].d, { nome: nomeDe(o[0].d), icone: String(nomeDe(o[0].d))[0].toUpperCase(), cor: semCor(o[0].d) })}</i>` : ""}<span><b>${nome}${v ? ` <em>${conta(cat, v.oc)}</em>` : ""}</b><i>${erro}${solto ? (C.luta.revendo ? ", replay" : ", solto") : ""}</i>${v ? `<span class="liberdade">${window.barra(lib, lib < 0.34 ? "#3fa66a" : "#e33")}<q>${Math.round(lib * 100)}%</q></span>` : ""}</span><small>${v ? o.map((x) => `<span>${esc(nomeDe(x.d))} ${x.p}%</span>`).join(" · ") || "autor não registrado" : !C.antes ? "carregando…" : C.alem ? "nenhum lido" : "zero erros"}</small>`;
    const fixo = html.replace(/<span data-conta.*?<\/span>/, ""); if (b.dataset.html !== fixo) { b.dataset.html = fixo; b.innerHTML = html; }
    const st = `left:${n.x.toFixed(1)}px;top:${n.y.toFixed(1)}px;width:${n.l.toFixed(1)}px;height:${n.a.toFixed(1)}px`; if (b.dataset.st !== st) { b.dataset.st = st; b.style.cssText = st; }
    b.classList.toggle("vazio", !v);
    b.title = v ? `${nome}, ${erro}: ${milhar(v.oc)} ocorrência(s) em ${milhar(v.causas.size)} causa(s), ${Math.round(lib * 100)}% solto, severidade ${SEV_NOME[v.sev]}. Causado por ${o.map((x) => `${nomeDe(x.d)} ${x.p}%`).join(", ") || "autor não registrado no log"}.` : `${nome}, ${erro}: zero erros abertos.`; b.setAttribute("aria-label", b.title);
  }
  /** A barra do topo é de quem está solto; sem luta, do que está mais perto de escapar. */
  function pintarChefe() {
    const v = C.luta && C.vil.get(C.luta.cat) ? C.vil.get(C.luta.cat) : [...C.vil.values()].sort((a, b) => b.oc - a.oc)[0], b = C.no.querySelector(".tar-chefe"); b.hidden = !v; if (!v) return;
    const [nome, erro] = VILOES[v.cat], solto = C.luta && C.luta.cat === v.cat, html = `<b>${nome}</b><small>${erro}, ${solto ? (C.luta.revendo ? "solto só no replay" : "solto agora") : "o mais perto de escapar"}. ${autores(v, 2).map((x) => `${esc(nomeDe(x.d))} ${x.p}%`).join(" ")}</small><em data-chefe></em><span class="barra"><i style="--cor-barra:#e33"></i></span>`;
    b.dataset.cat = v.cat; if (b.dataset.html !== html) { b.dataset.html = html; b.innerHTML = html; } b.querySelector("em").innerHTML = conta(v.cat, v.oc); b.style.setProperty("--v", v.lib.toFixed(3)); b.title = `Barra de liberdade de ${nome}: ${Math.round(v.lib * 100)}%. Muitos erros, mais solto.`;
  }
  function pintarNumeros() {
    if (!C.antes) return window.hud("tartaro", ["abertos", "graves", "em 24 h", "no histórico"].map((r) => [window.ESPERA, r]));      // sem leitura do log não há zero para mostrar
    const vistos = C.erros.filter((e) => e.status !== "resolvido"), abertos = vistos.length + (C.alem || 0), graves = vistos.filter((e) => (SEV[e.severidade] ?? 1) > 1).length, n = (r, x, c = "", dica = "") => `<div${dica ? ` title="${dica}"` : ""}><dd${c ? ` class="${c}"` : ""}>${x}</dd><dt>${r}</dt></div>`;
    window.hud("tartaro", [[conta("abertos", abertos), "abertos"], [conta("graves", graves), "graves", "", C.alem ? `entre os ${milhar(vistos.length)} abertos lidos` : ""],
      [C.taxa == null ? (C.taxaT ? null : "…") : conta("taxa", C.taxa), `<span class="tar-taxa">${rotuloTaxa()}</span>`, C.taxa == null ? "" : C.taxa <= C.meta ? "bom" : "ruim"], [C.tar.total_ocorrencias == null ? window.ESPERA : conta("total", Number(C.tar.total_ocorrencias)), "no histórico"]]);
    const c = C.botoes.querySelector(".tar-causas"), p = C.botoes.querySelector(".tar-pedras"); if (!c) return; c.hidden = !C.fora.length; c.textContent = C.fora.length === 1 ? "1 causa aberta" : `${milhar(C.fora.length)} causas abertas`; p.hidden = !C.trofeus.length; p.textContent = C.trofeus.length === 1 ? "1 em pedra" : `${C.trofeus.length} em pedra`;
    const vazio = C.no.querySelector(".tar-vazio"); vazio.hidden = C.vil.size > 0; vazio.textContent = abertos ? "Nenhum erro aberto entre os últimos do log." : "Todos presos: nenhum erro aberto.";
  }
  /** A etapa com a idade dela: "confere o resultado há 2h, desde 14:07". */
  function rotuloEtapa() {
    const a = C.her.andamento, feito = ETAPA[a.etapa] || String(a.etapa || "").replace(/_/g, " "), d = Number(a.desde) || 0; return `${feito}${acaoDe(a) === "parado" ? ", sem avanço" : ""}${d ? ` há ${ago(d)}, desde ${new Date(d * 1000).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}` : ""}`;
  }
  /** Os doze trabalhos: o de agora, a etapa, o placar e um selo para cada um dos doze últimos. */
  function pintarTrabalho() {
    const el = C.no && C.no.querySelector(".tar-trabalho"); if (!el) return; const d = C.her, a = d && d.andamento, cat = a && a.familia && a.familia.categoria, todos = vetor(d && d.trabalhos), l = a ? [{ ...todos.find((t) => t.trabalho_id === a.trabalho_id), categoria: cat, status: "agora" }, ...todos.filter((t) => t.trabalho_id !== a.trabalho_id)] : todos, p = d && d.proximo, L = C.luta;
    const alvo = (c) => (VILOES[c] ? `${VILOES[c][0]}, ${VILOES[c][1]}` : String(c || "")), ultimos = l.slice(0, 12), venc = l.filter((t) => t.status === "vencido").length;
    const [titulo, sub] = !d ? ["Hércules", "carregando…"] : mudo() ? ["Hércules", `sem resposta do servidor desde ${new Date(C.herOk).toLocaleTimeString("pt-BR")}`] : a ? [cat ? alvo(cat) : "Hércules", `${rotuloEtapa()}${PORQUE[a.etapa] ? `; ${PORQUE[a.etapa]}` : ""}`] : L && L.t ? [alvo(L.cat), `${L.revendo ? "replay da luta de" : "luta de"} ${doTempo(L.t)}: ${VENCEU[L.t.status] || FALHOU[L.t.status]}`] : ["Hércules de guarda", "nenhum trabalho agora"], guarda = d && !mudo() && !a && !(L && L.t);
    const u = ultimaLuta(d), botao = `<button type="button" class="tar-rever"${!u || L || a || parado() ? " disabled" : ""} title="${u ? esc(`${VILOES[u.cat][0]}, ${doTempo(u.t)}`) : "Nenhuma luta terminada no histórico"}">${L && L.revendo ? "Replay em curso" : "Rever última luta"}</button>`;
    const html = `<small>${a ? { luta: "em luta agora, ao vivo", le: "conferindo, sem luta", parado: "trabalho sem avanço, sem luta" }[acaoDe(a)] || ""  : L && L.revendo ? "replay, a seu pedido" : "os doze trabalhos"}</small><b>${esc(titulo)}</b><span>${esc(sub)}${guarda ? `, <time class="tar-hora">${new Date(C.herOk).toLocaleTimeString("pt-BR")}</time>${p ? `. Próximo da pauta: ${esc(alvo(p.categoria))}` : ""}` : ""}</span><i>${Array.from({ length: 12 }, (_, i) => { const t = ultimos[i], k = !t ? "" : t.status === "vencido" ? "vencido" : VENCEU[t.status] ? "bronze" : FALHOU[t.status] ? "falha" : "agora"; return `<u class="${k}"${t ? ` title="${esc(alvo(t.categoria))}: ${esc(VENCEU[t.status] || FALHOU[t.status] || "em curso")}"` : ""}>${t && VILOES[t.categoria] ? `<s>${VILOES[t.categoria][0][0]}</s>` : ""}</u>`; }).join("")}</i><span>${l.length ? `${venc} ${venc === 1 ? "vencido" : "vencidos"} nos últimos ${l.length} trabalhos` : d ? "nenhum trabalho no histórico" : ""}${botao}</span>`;
    const fixo = html.replace(/<time.*?<\/time>/, ""); if (el.dataset.html !== fixo) { el.dataset.html = fixo; el.innerHTML = html; }
  }

  // ---- quem está em cada nicho
  function aplicar(v) { if (v.novo) Object.assign(v, v.novo); v.alvoLib = entre(C.vidas.get(v.cat) ?? 0, 0, 1); v.lib = v.alvoLib; v.velho = !Number.isFinite(v.desde) ? 0 : Math.round(entre(Math.log1p((Date.now() / 1000 - v.desde) / 3600) / Math.log1p(24 * 14), 0, 1) * 3); }
  function criar(g) { const v = { ...g, modo: "preso", f: 1, fase: Math.random() * 6.28, prox: sorte(0.1, 2.2), px: -1, luz: 0, raiva: 0, pedra: 0, tremor: 0, pose: null, gira: 1 }; C.vil.set(g.cat, v); return v; }
  /** Preso cabe no nicho, por mais perto que esteja de escapar. */
  function casa(v) { const n = C.M.nichos.get(v.cat); if (!n) return; v.nx = n.x + n.l / 2; v.ny = n.y + n.a - 10; v.na = Math.min(n.a * 0.74, corpo(v.oc, C.grupos.length ? C.grupos[0].oc : v.oc, n)); if (v.modo === "preso") Object.assign(v, { x: v.nx, y: v.ny, alt: v.na }); }
  function lugares(primeira = false) {
    const ids = new Map(C.grupos.map((g) => [g.cat, g])), espera = new Set(C.fila.map((e) => e.cat));
    for (const [cat, v] of C.vil) if (!ids.has(cat) && !espera.has(cat) && v.modo === "preso" && !(C.luta && C.luta.cat === cat)) C.vil.delete(cat);
    for (const g of C.grupos) { let v = C.vil.get(g.cat); if (!v) { v = criar(g); if (!primeira && !parado()) { v.modo = "cai"; v.vy = 0; v.y = -200; v.entra = Infinity; if (!espera.has(g.cat)) v.entra = 0; } } v.novo = g; if (!espera.has(g.cat) || v.modo === "cai") aplicar(v); casa(v); if (v.modo === "cai") { v.x = v.nx; v.alt = v.na; } }
    ORDEM.forEach(pintarNicho); pintarChefe(); pintarTrabalho();
  }

  // ---- eventos do log
  const anunciar = (s, sub, cor) => { if (C.avisos.length < 3) C.avisos.push({ s, sub, cor, t: 0 }); };
  const texto = (s, x, y, cor, tam = 24) => C.textos.push({ s, x, y, cor, tam, t: 0 });
  const tremer = (px, s = 0.12) => { if (px >= C.abalo || C.abaloT <= 0) { C.abalo = px; C.abaloT = C.abaloD = s; } };
  const faisca = (x, y, cor, n, f = 1) => { for (let i = 0; i < n; i++) { const a = (i / n) * 6.283 + sorte(-0.1, 0.1), k = sorte(120, 330) * f; C.p.nasce({ x, y, vx: Math.cos(a) * k, vy: Math.sin(a) * k - 40, g: 520, r: sorte(1.2, 3.4), dur: sorte(0.3, 0.8), cor }); } };
  const ouro = (x, y, r, n) => { for (let i = 0; i < n; i++) C.p.nasce({ x: x + sorte(-r, r), y: y + sorte(-r, r), vx: sorte(-14, 14), vy: sorte(-190, -60), g: -30, r: sorte(1.6, 4), dur: sorte(1.2, 2.4), cor: i % 4 ? "#ffcf5a" : "#fff0c0", onda: sorte(4, 12) }); };
  const poeira = (x, y, n) => { for (let i = 0; i < n; i++) C.p.nasce({ x: x + sorte(-30, 30), y: y - 3, vx: sorte(-120, 120), vy: sorte(-70, -8), g: 60, r: sorte(2, 5), dur: sorte(0.35, 0.8), a: 0.5, cor: "#c98a5a" }); };
  const gritar = (x) => { C.grito = { x, t: C.t }; };
  function reagir(cat) { const m = C.no.querySelector(`.cela[data-cat="${cat}"] .medalhao`); if (m && m.animate) m.animate([{ transform: "scale(1)" }, { transform: "scale(1.5)", filter: "brightness(1.6)" }, { transform: "scale(1)" }], { duration: 700 }); }
  function jogar(ev) {
    const v = C.vil.get(ev.cat); if (!v) { if (ev.tipo === "resolveu") C.combo = combo(C.combo, ev.q || 1, C.t); return; }
    const some = ev.tipo === "resolveu" && !C.grupos.some((g) => g.cat === ev.cat) && !C.fila.some((e) => e.cat === ev.cat);
    if (v.modo === "cai") { if (v.entra === Infinity) { v.entra = 0; anunciar(`${VILOES[v.cat][0]} ${VARIOS.has(v.cat) ? "despertam" : "desperta"}`, `${VILOES[v.cat][1]}, causado por ${nomeDe(ev.dono)}`, "#ff6a4a"); C.alarme = 1; } return; }
    if (ev.tipo === "nasceu") C.voos.push({ v, t: 0, dur: 0.5 }); acertou(v, ev, some);
  }
  function acertou(v, ev, some) {
    const bom = ev.tipo === "resolveu", y = v.y - v.alt * 0.55; aplicar(v); casa(v); pintarNicho(v.cat); pintarChefe(); reagir(v.cat); v.luz = 1;
    texto(`${bom ? "−" : "+"}${milhar(ev.n)}`, v.x, y - v.alt * 0.4, bom ? "#ffd98a" : "#ff8a5a"); faisca(v.x, y, bom ? "#ffd98a" : "#ff7a2a", 18); gritar(v.x);
    if (bom) { C.combo = combo(C.combo, ev.q || 1, C.t); if (C.luta && C.luta.cat === v.cat && v.modo === "solto") C.luta.forte = 1; if (some && !(C.luta && C.luta.cat === v.cat)) { v.modo = "petrifica"; v.tp = 0; anunciar(`${VILOES[v.cat][0]} ${VARIOS.has(v.cat) ? "viraram pedra" : "virou pedra"}`, "zero erros abertos", "#ffd98a"); } }
    else { v.raiva = 1; v.prox = 0; tremer(3); if (ev.tipo === "nasceu") anunciar(`${VILOES[v.cat][0]} ${VARIOS.has(v.cat) ? "estão mais soltos" : "está mais solto"}`, `causa nova, de ${nomeDe(ev.dono)}`, "#ff6a4a"); }
  }

  // ---- presos: debatem-se no lugar
  /** Balanço de ±3 px a 0,8 Hz; puxão a cada 2,5 a 4 s: 14 px em 180 ms, faísca na argola, volta em 300 ms. */
  function preso(v, dt, t) {
    v.luz = Math.max(0, v.luz - dt * 2.4); v.raiva = Math.max(0, v.raiva - dt * 0.1); v.tremor = Math.max(0, v.tremor - dt); let ax = 0, ay = 0;
    if (v.px < 0) { if ((v.prox -= dt) <= 0) { v.px = 0; v.f = Math.random() < 0.5 ? -1 : 1; v.pula = Math.random() < 0.4; v.estalo = 0; v.prox = sorte(2.5, 4) * (v.raiva > 0.2 ? 0.4 : 1); } }
    else {
      v.px += dt; const k = v.px < 0.18 ? solta(v.px / 0.18) : 1 - suave(Math.min(1, (v.px - 0.18) / 0.3)); ax = 14 * k * v.f; ay = v.pula ? -14 * k : 0;
      if (v.px >= 0.18 && !v.estalo) { v.estalo = 1; v.tremor = 0.16; const n = C.M.nichos.get(v.cat); if (n) faisca(v.f > 0 ? n.x + 10 : n.x + n.l - 10, n.y + n.a * 0.3, "#ffb347", 5 + Math.round(9 * v.lib), 0.55); }
      if (v.px > 0.48) v.px = -1;
    }
    v.puxa = Math.abs(ax) / 14; v.x = v.nx + ax + 3 * Math.sin(t * 5.027 + v.fase) + (v.tremor ? Math.sin(t * 90) * 2 : 0); v.y = v.ny + ay; v.alt = v.na;
  }
  function mover(v, dt, t) {
    if (v.modo === "preso") return preso(v, dt, t); v.luz = Math.max(0, v.luz - dt * 2.4);
    if (v.modo === "cai") {      // erro novo: cai do alto, em brasa, dentro do nicho
      if (v.entra === Infinity) return; if ((v.entra -= dt) > 0) return; v.vy += 2600 * dt; v.y += v.vy * dt; C.p.nasce({ x: v.x + sorte(-14, 14), y: v.y - v.alt * 0.6, vy: sorte(-60, 10), r: sorte(2, 5), dur: 0.9, cor: Math.random() < 0.4 ? "#ffd070" : "#ff6a1c" });
      if (v.y >= v.ny) { v.modo = "preso"; v.y = v.ny; v.prox = 0.25; v.raiva = 1; v.luz = 1; tremer(3, 0.2); poeira(v.x, v.y, 12); faisca(v.x, v.y, "#ffb347", 22); }
    } else if (v.modo === "petrifica") {      // sem erro aberto: 800 ms até virar pedra e vai para a fileira
      v.tp += dt; v.pedra = Math.min(1, v.tp / 0.8); if (dt && v.tp < 1.6) ouro(v.x, v.y - v.alt * 0.5, v.alt * 0.25, 1);
      if (v.tp > 1.4) { if (!v.ida) v.ida = { x: v.x, y: v.y, a: v.alt }; const k = suave(Math.min(1, (v.tp - 1.4) / 0.8)), p = vagaPedra(Math.max(0, C.trofeus.findIndex((o) => o.cat === v.cat))); v.x = v.ida.x + (p.x - v.ida.x) * k; v.y = v.ida.y + (p.y - v.ida.y) * k - Math.sin(k * Math.PI) * 60; v.alt = v.ida.a + (p.alt - v.ida.a) * k; if (k >= 1) { C.vil.delete(v.cat); lugares(); pintarNumeros(); tremer(2); poeira(p.x, p.y, 8); } }
    }
  }

  // ---- a luta: quem está solto é o alvo de Hércules
  const centro = () => ({ h: C.W / 2 - C.M.vao / 2, v: C.W / 2 + C.M.vao / 2 });
  function comecar(q) {
    let v = C.vil.get(q.cat); if (!v) { v = criar({ id: q.cat, cat: q.cat, oc: 0, causas: new Set(), sev: 1, nivel: 1, desde: Infinity, donos: new Map([[(C.her.andamento && C.her.andamento.familia && C.her.andamento.familia.agente) || "hercules", 0]]), apps: new Map() }); v.lib = v.alvoLib = 0; casa(v); }
    if (v.modo !== "preso") return false; C.luta = { ...q, v, fase: "rompe", t0: 0, n: q.t ? entre(vetor(q.t.tentativas).length || 2, 2, 5) : 0, bateu: 0, sem: 0 }; if (v.nx == null) Object.assign(v, { nx: C.W / 2, ny: C.M.chao, na: C.M.solto * 0.5 }); v.modo = "solto"; C.luta.de = [v.nx, v.ny, v.na]; if (q.vivo) { romper(v); C.luta.fase = "salta"; }      // ao vivo não espera
    pintarTrabalho(); pintarChefe(); return true;
  }
  function romper(v) {      // a corrente arrebenta elo por elo
    const n = C.M.nichos.get(v.cat); if (n) for (let i = 0; i < 16; i++) C.elos.push({ x: n.x + sorte(0.1, 0.9) * n.l, y: n.y + sorte(0.2, 0.7) * n.a, a: sorte(0, 6), va: sorte(-10, 10), vx: sorte(-220, 220), vy: sorte(-380, -60), t: 0, e: 10 });
    faisca(v.x, v.y - v.alt * 0.6, "#ffb347", 24, 1.2); tremer(4, 0.25); const a = C.luta, e = C.her && C.her.andamento;
    anunciar(`${VILOES[v.cat][0]} ${VARIOS.has(v.cat) ? "se soltaram" : "se soltou"}`, a.revendo ? `replay da luta de ${doTempo(a.t)}` : a.vivo ? `Hércules ${ETAPA[e.etapa] || e.etapa || "luta"}` : "Hércules terminou o trabalho", "#ff6a4a"); pintarNicho(v.cat);
  }
  const doTempo = (t) => quando(fimDe(t)), mudo = () => Date.now() - C.herOk > 5000, temTrabalho = () => { const q = mudo() ? null : escolher(C.her); return q ? q.cat : ""; }, lendo = () => !mudo() && acaoDe(C.her && C.her.andamento) === "le";
  const arco = (v, k, a, b, alto) => { const e = suave(k); v.x = a[0] + (b[0] - a[0]) * e; v.y = a[1] + (b[1] - a[1]) * e - Math.sin(k * Math.PI) * alto; v.alt = a[2] + (b[2] - a[2]) * e; };
  /** O dano do golpe é o que o log mostra: ao vivo, as ocorrências que saíram desde o golpe anterior; na memória, a queda gravada, repartida pelos golpes. Sem queda, 0. */
  function danoDoGolpe(v) { const L = C.luta; if (L.t) { const n = dano(L.t), k = L.ultimo ? 1 : Math.min(1, (L.bateu + 1) / (L.n + 1)), d = Math.max(0, Math.round(n * k) - (L.somado || 0)); L.somado = (L.somado || 0) + d; return d; } const d = Math.max(0, (L.oc ?? v.oc) - v.oc); L.oc = v.oc; return d; }
  /** O golpe acerta: 24 faíscas em roda, clarão, pausa de 60 ms, 4 px de tremor por 120 ms, recuo de 18 px. A barra cede e volta ao valor do log. */
  function acerta(v, forte) {
    const x = v.x - v.alt * 0.14, y = v.y - v.alt * 0.6, d = danoDoGolpe(v); faisca(x, y, "#ffe9a0", 24, forte ? 1.9 : 1.5); C.ondas.push({ x, y, r: forte ? 40 : 28, cor: "#fff3c0", t: 0, dur: 0.3 }, { x, y, r: v.alt * (forte ? 0.42 : 0.32), cor: "#fff6d8", t: 0, dur: 0.24, raios: 1 }); C.luta.para = 0.06; texto(d ? `−${milhar(d)}` : "0", x + 26, y - 26, "#ffd98a"); tremer(4); v.luz = 1; v.apanha = 0.35; gritar(x);
    const b = C.no.querySelector(".tar-chefe"); b.style.setProperty("--v", Math.max(0, v.lib - 0.14).toFixed(3)); clearTimeout(C.volta); C.volta = setTimeout(pintarChefe, 260);
  }
  function lutar(dt, t) {
    const L = C.luta, m = centro(), chao = C.M.chao; HE.y = chao; HE.alt = C.M.heroi; HE.tf -= dt;
    if (!L) {      // de guarda: parado no centro, só respira. Parado é informação
      HE.fase = "guarda"; HE.dx = 0; HE.f = 1; HE.le = lendo(); HE.anda = Math.abs(C.W / 2 - HE.x) > 6; HE.x = HE.anda ? HE.x + (C.W / 2 - HE.x) * Math.min(1, dt * 2.5) : C.W / 2;
      if (C.H && temTrabalho()) comecar(escolher(C.her)); return;
    }
    const v = L.v; L.t0 += dt; HE.f = 1; HE.le = false; v.f = -1; v.luz = Math.max(0, v.luz - dt * 2.4); v.apanha = Math.max(0, (v.apanha || 0) - dt); v.raiva = Math.max(0, v.raiva - dt * 0.2); HE.x += (m.h - HE.x) * Math.min(1, dt * 5); HE.anda = Math.abs(m.h - HE.x) > 8;
    const passa = (f) => { L.fase = f; L.t0 = 0; }, palco = [m.v, chao, C.M.solto];
    if (L.fase === "rompe") { v.x = L.de[0] + Math.sin(t * 90) * 4; if (L.t0 > 0.5) { romper(v); passa("salta"); } return; }
    if (L.para > 0) { L.para -= dt; return; }
    if (L.fase === "salta") { arco(v, Math.min(1, L.t0 / 0.75), L.de, palco, C.H * 0.08); if (L.t0 >= 0.75) { tremer(4, 0.25); poeira(v.x, v.y, 16); faisca(v.x, v.y, "#ffb347", 24); v.bx = m.v; L.oc = v.oc; passa("luta"); HE.fase = "guarda"; HE.tf = 0.5; } return; }
    if (L.fase === "volta") { if (!L.sai) L.sai = [v.x, v.y, v.alt]; casa(v); arco(v, Math.min(1, L.t0 / 0.75), L.sai, [v.nx, v.ny, v.na], C.H * 0.08); if (L.t0 >= 0.75) fechar(v); return; }
    v.y = chao; v.alt = C.M.solto; const base = m.v + 20 * Math.sin(t * 1.7) * (L.fase === "luta" ? 1 : 0); v.bx += (base - (L.ataca > 0 ? 34 * Math.sin((L.ataca / 0.5) * Math.PI) : 0) - v.bx) * Math.min(1, dt * 14); { const k = 1 - v.apanha / 0.35; v.x = v.bx + (v.apanha > 0 ? 18 * (k < 0.25 ? solta(k / 0.25) : 1 - suave((k - 0.25) / 0.75)) : 0); } L.ataca = Math.max(0, (L.ataca || 0) - dt);
    if (L.fase === "fim") return terminar(v, dt);
    // troca de golpes: Hércules avança, arma, desce a clava em arco de 120 graus em 220 ms e recua
    const perto = C.M.vao * 0.1, longe = -C.M.vao * 0.22;
    if (HE.fase === "guarda") {
      HE.dx += (0 - HE.dx) * Math.min(1, dt * 7); if (L.vivo && temTrabalho() !== L.cat) {      // o trabalho acabou: nem mais um golpe. Mostra o resultado do log ou devolve o vilão ao nicho
        if (L.res) { L.t = L.res; L.vivo = 0; desfecho(v); passa("fim"); pintarTrabalho(); } else if (lendo() || (L.sem += dt) > 3) passa("volta"); return;
      }
      L.sem = 0; if (HE.tf > 0) return;
      if (L.t && L.bateu >= L.n) { L.fim = 0; L.ultimo = 1; }
      HE.fase = "avanca"; HE.tf = 0.2; HE.forte = L.forte || L.ultimo; if (L.forte && L.vivo) anunciar("Golpe novo de Hércules", ETAPA[C.her.andamento && C.her.andamento.etapa] || "", "#ffd98a"); L.forte = 0;
    } else if (HE.fase === "avanca") { HE.dx += (longe - HE.dx) * Math.min(1, dt * 16); if (HE.tf <= 0) { HE.fase = "arma"; HE.tf = 0.16; } }
    else if (HE.fase === "arma") { HE.dx += (longe - HE.dx) * Math.min(1, dt * 16); if (HE.tf <= 0) { HE.fase = "golpe"; HE.tf = 0.22; } }
    else if (HE.fase === "golpe") { HE.dx = longe + (perto - longe) * (1 - Math.max(0, HE.tf) / 0.22) ** 2; if (HE.tf <= 0) { if (L.ultimo && FALHOU[L.t.status]) L.fim = -1; else { acerta(v, HE.forte); if (L.ultimo) L.fim = 1; } L.bateu++; HE.fase = "segue"; HE.tf = 0.22; } }
    else if (HE.fase === "segue" && HE.tf <= 0) { HE.fase = "guarda"; HE.tf = sorte(0.5, 0.9); if (L.ultimo) { desfecho(v); passa("fim"); } else if (Math.random() < 0.6) { L.ataca = 0.5; v.raiva = 1; HE.tf += 0.4; } }
  }
  /** O resultado que o log gravou, em palavras. */
  function contarFim(t, revendo) {
    const nome = VILOES[t.categoria][0], sub = `${VENCEU[t.status] || FALHOU[t.status]}, ${revendo ? "replay de " : ""}${doTempo(t)}`;
    if (VENCEU[t.status]) anunciar(`Hércules ${t.status === "vencido" ? "petrificou" : t.status === "aplicado" ? "derrubou" : "feriu"} ${nome}`, sub, "#ffd98a"); else anunciar(`${nome} ${VARIOS.has(t.categoria) ? "resistiram" : "resistiu"}`, sub, "#ff6a4a");
  }
  function desfecho(v) {
    const L = C.luta; contarFim(L.t, L.revendo);
    if (VENCEU[L.t.status]) { HE.fase = "vibra"; HE.tf = 2.4; } else { HE.fase = "recua"; HE.tf = 0.6; v.raiva = 1; }
  }
  /** Venceu: cai ou vira pedra e volta ao nicho com corrente nova. Perdeu: fica solto mais um tempo, ri, e volta mais furioso. */
  function terminar(v, dt) {
    const L = C.luta, s = L.t.status, venceu = !!VENCEU[s]; HE.dx += ((venceu ? 0 : -C.M.vao * 0.22) - HE.dx) * Math.min(1, dt * 6);
    if (s === "vencido") { v.pedra = Math.min(1, L.t0 / 0.8); if (dt && L.t0 < 1.4) ouro(v.x, v.y - v.alt * 0.5, v.alt * 0.25, 2); }
    if (L.t0 < (venceu ? 2.6 : 4.5)) return;
    if (s === "vencido" && !C.grupos.some((g) => g.cat === v.cat)) { v.modo = "petrifica"; v.tp = 1.4; C.luta = null; contarTrofeus(); pintarTrabalho(); return; }
    if (!venceu) L.furia = 1; L.fase = "volta"; L.t0 = 0;
  }
  function fechar(v) {      // corrente nova: os elos se fecham com luz
    const L = C.luta, n = C.M.nichos.get(v.cat); v.modo = "preso"; v.pedra = 0; v.raiva = L.furia ? 1.6 : 0; v.fecha = 1; v.prox = 1; C.luta = null; if (n) faisca(v.nx, n.y + n.a * 0.35, "#ffd98a", 18, 0.7); tremer(2); if (!v.oc && !v.causas.size) C.vil.delete(v.cat); lugares();
  }

  // ---- desenho
  const BASE = { lean: 0.06, cr: 0.08, cab: 0, mx: 0.04, my: 0.29, lx: 0.06, ly: 0.28, nx: -0.12, ny: 0, fx: 0.13, fy: 0, pano: 0 };
  function pose(v, t) {
    const L = C.luta && C.luta.cat === v.cat ? C.luta : null, s = v.fase, r = Math.sin(t * 2 + s), p = { ...BASE, cr: 0.08 + r * 0.02 };
    if (v.modo === "cai") return { ...p, lean: 0.5, mx: 0.2, my: -0.22, lx: -0.2, ly: -0.2 + Math.sin(t * 17) * 0.06, nx: -0.2, ny: -0.1, fx: 0.2, fy: -0.16 };
    if (v.modo === "petrifica") return window.Elenco.POSE_PEDRA;
    if (!L || L.fase === "rompe") { const k = L ? 1 : v.puxa || 0, z = Math.sin(t * 5.027 + s); return { ...p, lean: 0.04 + z * 0.05 + 0.34 * k, cr: 0.1 + 0.12 * k, cab: -0.12 * k + z * 0.09, mx: -0.23 - 0.05 * k, my: -0.12 + 0.05 * z, lx: 0.26 - 0.1 * k, ly: -0.12 - 0.05 * z, nx: -0.16 - 0.06 * k, fx: 0.15 + 0.06 * k, fy: k > 0.5 ? -0.05 : 0, q: 1 }; }      // braços presos no alto
    if (L.fase === "salta" || L.fase === "volta") return { ...p, lean: 0.4, mx: 0.16, my: -0.26, lx: 0.24, ly: -0.2, nx: -0.16, ny: -0.12, fx: 0.18, fy: -0.16, q: 1 };
    if (L.fase === "fim") { const st = L.t.status; if (st === "vencido") return { ...window.Elenco.POSE_PEDRA }; if (VENCEU[st]) return { ...p, lean: 0.95, cr: 0.75, cab: 0.45, mx: 0.2, my: 0.24, lx: 0.24, ly: 0.2, nx: -0.24, fx: 0, q: 1 }; const z = Math.abs(Math.sin(t * 11)); return { ...p, lean: -0.2 - 0.08 * z, cr: 0.1 + 0.08 * z, cab: -0.35 - 0.16 * z, mx: -0.14, my: -0.2, lx: 0.24, ly: -0.24, q: 1 }; }      // ri na cara dele
    if (v.apanha > 0) return { ...p, lean: -0.42, cr: 0.16, cab: 0.3, mx: 0.16, my: -0.02, lx: 0.2, ly: -0.1, nx: -0.05, fx: 0.24, fy: -0.05, q: 1 };
    if (L.ataca > 0) return { ...p, lean: 0.42, cr: 0.16, cab: -0.2, mx: 0.3, my: -0.12, lx: 0.34, ly: -0.05, nx: -0.24, fx: 0.24, q: 1 };
    return { ...p, lean: 0.16, cr: 0.16 + 0.02 * r, cab: -0.05, mx: 0.12, my: 0.02 + 0.03 * r, lx: 0.24, ly: -0.04 - 0.03 * r, nx: -0.2, fx: 0.2 };
  }
  function poseHeroi(t) {
    const r = C.luta ? Math.sin(t * 2.2) * 0.012 : Math.sin(t * 1.3) * 0.006, p = { ...BASE, lean: 0.12, cr: 0.14 + r, mx: -0.03, my: 0.02 + r, lx: 0.24, ly: 0.06, nx: -0.17, fx: 0.18, arma: -0.7 }, F = HE.fase;
    if (HE.le && !HE.anda) return { ...BASE, lean: 0.05, cr: 0.03 + r, cab: 0.2 + 0.035 * Math.sin(t * 0.8), mx: 0.17, my: 0.1 + r, lx: 0.13, ly: 0.09 + r, nx: -0.09, fx: 0.1 };      // confere: lê o pergaminho, só a cabeça segue as linhas
    if (!C.luta && F === "guarda" && !HE.anda) return { ...BASE, lean: 0, cr: 0.03 + r, cab: 0, mx: 0.07, my: 0.27 + r, lx: -0.05, ly: 0.29 + r, nx: -0.09, fx: 0.1, arma: 2.75 };      // descanso: em pé, clava baixa
    if (F === "avanca") return { ...p, lean: 0.3, cr: 0.2, nx: -0.28, fx: 0.28, mx: -0.14, my: -0.12, arma: -0.8, q: 1 };
    if (F === "arma") return { ...p, lean: -0.2, cr: 0.16, mx: -0.17, my: -0.27, lx: 0.26, ly: 0.02, nx: -0.2, fx: 0.16, arma: -0.9, q: 2 };
    if (F === "golpe" || F === "segue") { const k = F === "golpe" ? (1 - Math.max(0, HE.tf) / 0.22) ** 2 : 1; return { ...p, lean: -0.2 + 0.66 * k, cr: 0.2, cab: -0.2 * k, mx: -0.17 + 0.48 * k, my: -0.27 + 0.33 * k, lx: 0.26 - 0.36 * k, ly: 0.12 * k, nx: -0.24, fx: 0.24, arma: -0.9 + 2.094 * k, pano: 0.1 * k, q: 3 }; }      // 120 graus, ease-in
    if (F === "recua") return { ...p, lean: -0.36, cr: 0.2, cab: 0.2, mx: 0.16, my: 0.04, lx: 0.22, ly: -0.05, nx: -0.06, fx: 0.24, arma: 0.5, q: 1 };
    if (F === "vibra") return { ...p, lean: -0.1, cab: -0.3, mx: 0.05, my: -0.33 + Math.sin(t * 7) * 0.02, lx: -0.1, ly: 0.16, arma: 0.1 + Math.sin(t * 7) * 0.12 };
    if (HE.anda) { const w = t * 9; return { ...p, lean: 0.2, nx: 0.26 * Math.cos(w), ny: -0.14 * Math.max(0, Math.sin(w)), fx: -0.26 * Math.cos(w), fy: -0.14 * Math.max(0, -Math.sin(w)), q: 1 }; }
    return p;
  }
  const chega = (o, a, dt) => { if (!o.pose || !dt) o.pose = { ...a }; else for (const i in a) if (i !== "q") o.pose[i] = a.q === 3 ? a[i] : (o.pose[i] ?? a[i]) + (a[i] - (o.pose[i] ?? a[i])) * Math.min(1, dt * [9, 18, 26][a.q || 0]); };
  const alinha = (o) => (o.gira = o.f);      // vira de uma vez: virar afinando deixava o corpo um vulto
  const chama = (c, h, t) => (x, y, l, a, s) => { const al = c.globalAlpha; c.save(); c.scale(1 / h, 1 / h); c.globalCompositeOperation = "lighter"; window.Palco.fogo(c, x * h, y * h, l * h, a * h, "#ffb040", "#ff4a10", t * 1.2, 5, s * 0.23); c.restore(); c.globalAlpha = al; };
  function figura(c, b, o, x, y, h, g, t, est) { c.save(); c.translate(x, y); c.scale(h * g, h); const m = window.Elenco.desenha(c, b, o.pose, t, est); c.restore(); return m; }
  /** Contorno luminoso de 2 px: a silhueta na cor da gravidade, atrás do corpo. */
  function contorno(c, cat, cor, o, x, y, h, g, t, est = {}) { const b = window.Elenco.boneco(cat, h, cor); for (const [i, j] of [[-2, 0], [2, 0], [0, -2], [0, 2]]) figura(c, b, o, x + i, y + j, h, g, t, { esforco: est.esforco, le: est.le }); }
  function vilao(c, v, t, dt) {
    const E = window.Elenco, grande = v.modo === "solto", quer = grande ? 560 : 300, pronto = v.bon && v.bon.k >= quer && v.bon.idade === v.velho; if (!pronto) { if (C.pintou && !parado() && !grande) { if (!v.bon) return; } else { v.bon = E.boneco(v.cat, quer === 560 ? 306 : 200, v.velho); C.pintou = 1; } }
    chega(v, pose(v, t), dt); const g = alinha(v, dt), h = v.alt * (grande ? 1 + 0.015 * (1 + Math.sin(t * 3.142)) : 1), est = { esforco: v.puxa || v.raiva || 0, fogo: chama(c, h, t) }, x = v.x, y = v.y;
    if (grande) { const s = entre(1 - (C.M.chao - y) / (h * 2), 0.25, 1); c.fillStyle = `rgba(8,2,2,${0.6 * s})`; c.beginPath(); c.ellipse(x, C.M.chao + 5, h * 0.26 * s, h * 0.045 * s, 0, 0, 7); c.fill(); if (C.luta && C.luta.fase !== "rompe") contorno(c, v.cat, FOGO[v.sev].fora, v, x, y, h, g, v.pedra ? 1 : t, v.pedra ? {} : est); }
    let m = v.pedra < 1 ? figura(c, v.bon, v, x, y, h, g, t, est) : null; if (v.pedra > 0) { c.globalAlpha = v.pedra; m = figura(c, E.boneco(v.cat, grande ? 306 : 200, "pedra"), v, x, y, h, g, 1, {}) || m; c.globalAlpha = 1; }
    if (v.luz > 0.08) { c.globalAlpha = 0.6 * v.luz; c.globalCompositeOperation = "lighter"; figura(c, v.bon, v, x, y, h, g, t, {}); c.globalCompositeOperation = "source-over"; c.globalAlpha = 1; }
    v.mao = m && [x + h * g * m.arma[0], y + h * m.arma[1], x + h * g * m.mao2[0], y + h * m.mao2[1]];
  }
  function heroi(c, t, dt) {
    const E = window.Elenco, P = window.Palco, h = HE.alt, b = HE.bon && HE.bon.k >= (h > 200 ? 560 : 300) ? HE.bon : (HE.bon = E.boneco("hercules", h > 200 ? 306 : 200)), x = HE.x + HE.dx, y = HE.y; chega(HE, poseHeroi(t), dt); const g = alinha(HE, dt);
    c.fillStyle = "rgba(8,2,2,.6)"; c.beginPath(); c.ellipse(x, C.M.chao + 5, h * 0.26, h * 0.045, 0, 0, 7); c.fill(); c.globalCompositeOperation = "lighter"; P.aura(c, x, y - h * 0.5, h * 0.62, "#ffc64a", 0.3); c.globalCompositeOperation = "source-over"; c.globalAlpha = 1;
    const est = { le: HE.le && !HE.anda }; contorno(c, "hercules", "#ffd98a", HE, x, y, h, g, t, est); const m = figura(c, b, HE, x, y, h, g, t, est).arma, ponto = (r) => [x + h * g * (m[0] + Math.sin(m[2]) * r), y + h * (m[1] - Math.cos(m[2]) * r)], A = ponto(0.46), B = ponto(0.14);
    const l = HE.rastro; l.unshift([A[0], A[1], B[0], B[1]]); l.length = Math.min(l.length, HE.fase === "golpe" || HE.fase === "segue" ? 9 : 1); c.globalCompositeOperation = "lighter"; c.fillStyle = "#ffdf80"; for (let i = 1; i < l.length; i++) { const p = l[i - 1], q = l[i]; c.globalAlpha = 0.65 * (1 - i / 9); c.beginPath(); c.moveTo(p[0], p[1]); c.lineTo(q[0], q[1]); c.lineTo(q[2], q[3]); c.lineTo(p[2], p[3]); c.fill(); }      // o rastro de luz da clava
    if (HE.fase === "golpe" || HE.fase === "segue") {      // o arco de 120 graus, da nuca à cintura do vilão
      const k = HE.fase === "golpe" ? (1 - Math.max(0, HE.tf) / 0.22) ** 2 : 1, some = HE.fase === "golpe" ? 1 : Math.max(0, HE.tf) / 0.22, a0 = -0.9 - Math.PI / 2, a1 = a0 + 2.094 * k, ax = x + h * 0.06, ay = y - h * 0.62;
      for (const [r, w, cor, al] of [[0.6, 0.3, "#ff9a2a", 0.4], [0.66, 0.17, "#ffd98a", 0.65], [0.71, 0.05, "#fffbe8", 1]]) { c.globalAlpha = al * some; c.strokeStyle = cor; c.lineWidth = h * w * (0.4 + 0.6 * k); c.lineCap = "butt"; c.beginPath(); c.arc(ax, ay, h * r, a0 + (a1 - a0) * (1 - some) * 0.7, a1); c.stroke(); }
    }
    const k = ponto(0.3); P.aura(c, k[0], k[1], h * 0.22, "#ffe08a", 0.6); c.globalCompositeOperation = "source-over"; c.globalAlpha = 1;
  }

  // correntes: elo pintado uma vez, tira pronta para esticar entre dois pontos
  function elos() {
    if (!C.elo) C.elo = [["#b08d57", "#4a3524"], ["#ffcf86", "#d2521c"]].flatMap(([a, b]) => [(c) => { c.strokeStyle = "#120505"; c.lineWidth = 0.42; c.beginPath(); c.ellipse(0, 0, 0.62, 0.36, 0, 0, 7); c.stroke(); c.strokeStyle = b; c.lineWidth = 0.27; c.stroke(); c.strokeStyle = a; c.lineWidth = 0.12; c.beginPath(); c.ellipse(0, -0.03, 0.62, 0.36, 0, 3.3, 6.1); c.stroke(); }, (c) => { c.lineCap = "round"; for (const [w, z, y] of [[0.44, "#120505", 0], [0.28, b, 0], [0.1, a, -0.06]]) { c.strokeStyle = z; c.lineWidth = w; c.beginPath(); c.moveTo(-0.58, y); c.lineTo(0.58, y); c.stroke(); } }].map((f) => window.Elenco.peca(40, -0.9, -0.6, 0.9, 0.6, f)));
    return C.elo;
  }
  function elo(c, x, y, a, comp, esp, tipo) { const e = elos()[tipo]; c.save(); c.translate(x, y); c.rotate(a); c.scale(comp * 0.72, esp); c.drawImage(e.im, e.x, e.y, e.w, e.h); c.restore(); }
  function fio(c, x0, y0, x1, y1, larg, quente) {
    if (!C.tira) C.tira = [0, 2].map((b) => window.Elenco.peca(1.6, -12, 0, 12, 900, (k) => { for (let y = 8, i = 0; y < 900; y += 15, i++) elo(k, 0, y, Math.PI / 2, 21, 10, b + (i % 2)); }));
    const l = Math.hypot(x1 - x0, y1 - y0), e = larg / 14, s = C.tira[quente ? 1 : 0], fonte = Math.min(900, l / e); if (l < 2) return; c.save(); c.translate(x0, y0); c.rotate(Math.atan2(y1 - y0, x1 - x0) - Math.PI / 2); c.drawImage(s.im, 0, 0, 24 * 1.6, fonte * 1.6, -12 * e, 0, 24 * e, l); c.restore();
  }
  /** Correntes dos pulsos, das argolas às mãos: retas quando ele puxa, com folga quando descansa. */
  function pulsos(c, v, n) {
    const k = corrente(v.lib), w = k.grossa * (v.fecha > 0 ? 1.3 : 1), q = k.quente && (v.puxa > 0.3 || v.raiva > 0.3), m = v.mao; if (!m) return; const e = m[0] < m[2] ? [m[0], m[1], m[2], m[3]] : [m[2], m[3], m[0], m[1]], y = n.y + n.a * 0.24;
    for (const [ax, hx, hy] of [[n.x + 9, e[0], e[1]], [n.x + n.l - 9, e[2], e[3]]]) { const f = 9 * (1 - (v.puxa || 0)), mx = (ax + hx) / 2, my = (y + hy) / 2 + f; fio(c, ax, y, mx, my, w, q); fio(c, mx, my, hx, hy, w, q); elo(c, ax, y, Math.PI / 2, w * 1.3, w * 1.4, q ? 2 : 0); }
  }
  /** Grade: poucas ocorrências, muitas voltas grossas; muitas, uma volta fina, rachando em brasa. */
  function grade(c, v, n, t) {
    const k = corrente(v.lib), v0 = v.fecha > 0 ? 5 : k.voltas; if (v.fecha > 0) c.globalAlpha = 1; for (let i = 0; i < v0; i++) { const y = n.y + n.a * (0.5 + i * 0.105), d = (i % 2 ? 1 : -1) * n.a * 0.09, z = v.puxa ? Math.sin(t * 60 + i) * 2 * v.puxa : 0, bx = v.puxa ? v.f * 7 * v.puxa : 0, mx = n.x + n.l / 2 + bx, q = k.quente || v.fecha > 0; fio(c, n.x + 7, y - d + z, mx, y + 4, k.grossa, q); fio(c, mx, y + 4, n.x + n.l - 7, y + d + z, k.grossa, q); }
  }
  /** Nicho aberto: as pontas arrebentadas balançam. */
  function pontas(c, n, t) { for (const [l, s] of [[0.14, 0], [0.86, 2]]) { const x = n.x + n.l * l, a = Math.sin(t * 1.9 + s) * 0.16, y = n.y + n.a * 0.24; fio(c, x, y, x + Math.sin(a) * n.a * 0.34, y + n.a * 0.34, 9, 0); } }

  // cenário em duas chapas: parede com os nichos (0,5x) e piso da luta (1x); o vídeo de lava é o fundo (0,2x)
  function cenario() {
    if (C.fundo) return C.fundo; const { W, H, M } = C, chapa = (y0, y1, f) => { const m = 30, d = Math.min(1.25, Math.sqrt(1.6e6 / ((W + 2 * m) * (y1 - y0)))), im = document.createElement("canvas"); im.width = (W + 2 * m) * d; im.height = (y1 - y0) * d; const c = im.getContext("2d"); c.scale(d, d); c.translate(m, -y0); f(c); const o = { im, x: -m, y: y0, w: W + 2 * m, h: y1 - y0 }; if (window.createImageBitmap) createImageBitmap(im).then((b) => { o.im = b; }, () => {}); return o; };
    const acaso = (i) => { const x = Math.sin(i * 127.1) * 43758.5; return x - Math.floor(x); }, arcoP = (n, f = 0) => { const p = new Path2D(), r = (n.l + 2 * f) / 2, x = n.x - f, y = n.y - f, b = n.y + n.a + (f ? 4 : 0); p.moveTo(x, b); p.lineTo(x, y + r * 0.8); p.ellipse(x + r, y + r * 0.8, r, r * 0.8, 0, Math.PI, 0); p.lineTo(x + 2 * r, b); p.closePath(); return p; };
    const pedras = (c, x0, y0, x1, y1, passo) => { for (let y = y0, l = 0; y < y1; y += passo * 0.55, l++) for (let x = x0 - (l % 2) * passo * 0.5; x < x1; x += passo) { const a = acaso(x * 0.7 + y * 1.3); c.fillStyle = a > 0.5 ? `rgba(150,110,80,${(a - 0.5) * 0.16})` : `rgba(0,0,0,${(0.5 - a) * 0.4})`; c.fillRect(x + 1, y + 1, passo - 2, passo * 0.55 - 2); c.strokeStyle = "rgba(0,0,0,.5)"; c.lineWidth = 1.5; c.strokeRect(x, y, passo, passo * 0.55); } };
    const parede = chapa(0, H, (c) => {
      const g = c.createLinearGradient(0, 0, 0, H); g.addColorStop(0, "#1a1210"); g.addColorStop(0.55, "#2c1b15"); g.addColorStop(1, "#4a2212"); const chapaP = new Path2D(); chapaP.rect(-40, 0, W + 80, H);
      if (!M.cel) { const fim = M.lados[0][1] + 6, y = [...M.nichos.values()][9].y - 4, r = (W - 2 * fim) / 2; chapaP.moveTo(fim, H); chapaP.lineTo(fim, y + r * 0.42); chapaP.ellipse(W / 2, y + r * 0.42, r, r * 0.42, 0, Math.PI, 0); chapaP.lineTo(W - fim, H); chapaP.closePath(); }      // o vão central: atrás da luta aparece o fosso
      c.save(); c.fillStyle = g; c.fill(chapaP, "evenodd"); c.clip(chapaP, "evenodd"); pedras(c, -40, 0, W + 40, H, 74); c.restore(); c.save(); c.clip(chapaP, "evenodd"); c.strokeStyle = "#0c0605"; c.lineWidth = 26; c.stroke(chapaP); c.strokeStyle = "#b08d57"; c.lineWidth = 5; c.stroke(chapaP); c.restore();
      for (const n of M.nichos.values()) {
        const fora = arcoP(n, 9), p = arcoP(n); c.save(); c.shadowColor = "rgba(0,0,0,.8)"; c.shadowBlur = 16; c.shadowOffsetY = 6; const gp = c.createLinearGradient(n.x, n.y, n.x + n.l, n.y + n.a); gp.addColorStop(0, "#8d6f58"); gp.addColorStop(0.5, "#5b4335"); gp.addColorStop(1, "#33221b"); c.fillStyle = gp; c.fill(fora); c.restore(); c.strokeStyle = "#0c0605"; c.lineWidth = 2; c.stroke(fora);
        for (let i = 0; i <= 8; i++) { const a = Math.PI + (i * Math.PI) / 8, r = n.l / 2, cx = n.x + r, cy = n.y + r * 0.8; c.beginPath(); c.moveTo(cx + Math.cos(a) * r, cy + Math.sin(a) * r * 0.8); c.lineTo(cx + Math.cos(a) * (r + 9), cy + Math.sin(a) * (r * 0.8 + 9)); c.stroke(); }      // aduelas do arco
        const d = c.createRadialGradient(n.x + n.l / 2, n.y + n.a * 0.95, 4, n.x + n.l / 2, n.y + n.a * 0.6, n.a * 0.8); d.addColorStop(0, "#7a2a10"); d.addColorStop(0.45, "#3a130b"); d.addColorStop(1, "#0b0404"); c.fillStyle = d; c.fill(p); c.save(); c.clip(p); pedras(c, n.x, n.y, n.x + n.l, n.y + n.a, 30); c.fillStyle = "rgba(255,120,40,.35)"; c.fillRect(n.x, n.y + n.a - 5, n.l, 5); c.restore(); c.strokeStyle = "#b08d57"; c.lineWidth = 2; c.stroke(p);
        for (const x of [n.x + 9, n.x + n.l - 9]) { c.strokeStyle = "#120505"; c.lineWidth = 6; c.beginPath(); c.arc(x, n.y + n.a * 0.24, 6, 0, 7); c.stroke(); c.strokeStyle = "#b08d57"; c.lineWidth = 3; c.stroke(); }
      }
    });
    const y0 = M.chao - 6, alt = M.cel ? 44 : H - y0, piso = chapa(y0, y0 + alt, (c) => {
      const b = new Path2D(), q = 40; b.moveTo(-40, M.chao); b.lineTo(W + 40, M.chao); for (let i = q; i >= 0; i--) b.lineTo(-40 + ((W + 80) * i) / q, M.chao + 38 + 12 * acaso(i)); b.closePath(); const g = c.createLinearGradient(0, M.chao, 0, M.chao + 46); g.addColorStop(0, "#7a5c49"); g.addColorStop(0.3, "#4a3228"); g.addColorStop(1, "#3a1408"); c.fillStyle = g; c.fill(b); c.save(); c.clip(b); pedras(c, -40, M.chao + 6, W + 40, M.chao + 50, 66); c.restore();
      c.fillStyle = "#c9ae82"; c.fillRect(-40, M.chao - 2, W + 80, 6); c.fillStyle = "#6e5128"; c.fillRect(-40, M.chao + 4, W + 80, 2);
    });
    return (C.fundo = { parede, piso });
  }
  const bota = (c, o, dx) => c.drawImage(o.im, o.x + dx, o.y, o.w, o.h);
  /** A fileira dos petrificados: nome e data na pedra. Do centro para as pontas, o mais recente primeiro. */
  const porLado = () => { const [a, b] = C.M.lados[0]; return C.M.cel ? 5 : entre(Math.ceil(C.trofeus.length / 2), 5, Math.floor((b - a) / 50)); }, cabem = () => (C.M.cel ? 15 : porLado() * 2);
  function vagaPedra(i) { if (C.M.cel) { const u = (C.W - 28) / 5; return { x: 14 + u * ((i % 5) + 0.5), y: C.M.pedraY + 112 * Math.floor(i / 5), alt: C.M.pedra, u }; } const l = C.M.lados, k = i % l.length, n = Math.floor(i / l.length), [a, b] = l[k], u = (b - a) / porLado(), x = k ? a + u * (n + 0.5) : b - u * (n + 0.5); return { x, y: C.M.pedraY, alt: C.M.pedra, u }; }
  function estatuas(c) {
    C.trofeus.slice(0, cabem()).forEach((o, i) => {
      if (C.vil.has(o.cat)) return; let s = C.pedras.get(o.cat); if (!s) { if (C.pintou && !parado()) return; C.pintou = 1; C.pedras.set(o.cat, (s = window.Elenco.estatua(o.cat, 200))); } const v = vagaPedra(i);
      c.fillStyle = "rgba(8,2,2,.55)"; c.beginPath(); c.ellipse(v.x, v.y + 2, v.alt * 0.4, 5, 0, 0, 7); c.fill(); c.save(); c.translate(v.x, v.y); c.scale(i % 2 ? -v.alt : v.alt, v.alt); c.drawImage(s.im, s.x, s.y, s.w, s.h); c.restore();
    });
  }
  function gravados(c) {      // cada uma sobre a sua lápide: nome e data na pedra
    C.trofeus.slice(0, cabem()).forEach((o, i) => {
      if (C.vil.has(o.cat)) return; const v = vagaPedra(i), l = Math.min(v.u - 4, 78), x = v.x - l / 2; c.fillStyle = "#1a1210"; c.fillRect(x - 1.5, v.y + 1.5, l + 3, 33); c.fillStyle = "#a8a298"; c.fillRect(x, v.y + 3, l, 30); c.fillStyle = "#d2ccc0"; c.fillRect(x, v.y + 3, l, 2.5);
      c.textAlign = "center"; c.fillStyle = "#1a1210"; c.font = `700 ${l < 68 ? 10.5 : 12}px Cinzel, serif`; c.fillText(VILOES[o.cat][0], v.x, v.y + 17, l - 4); c.font = "600 10.5px Inter, sans-serif"; c.fillText(o.quando ? dia(o.quando) : "sem data", v.x, v.y + 29, l - 4);
    });
  }
  /** Arquibancada no vão central: uma sombra por causa aberta (até 26), olhos na cor da gravidade. Anda, pula, ergue os punhos, reage ao golpe. */
  function sombra(sev) {
    C.sombras = C.sombras || []; return (C.sombras[sev] = C.sombras[sev] || window.Elenco.peca(110, -0.55, -1.15, 0.55, 0.12, (c) => { const p = new Path2D("M-.44,.12 C-.42,-.3 -.3,-.46 -.12,-.48 L.12,-.48 C.3,-.46 .42,-.3 .44,.12Z M-.21,-.68 a.21,.25 0 1,0 .42,0 a.21,.25 0 1,0 -.42,0Z M-.16,-.82 L-.34,-1.1 L-.05,-.9Z M.16,-.82 L.34,-1.1 L.05,-.9Z"); c.strokeStyle = "rgba(255,120,44,.75)"; c.lineWidth = 0.05; c.stroke(p); c.fillStyle = "#12060a"; c.fill(p); c.fillStyle = FOGO[sev].dentro; c.fill(new Path2D("M-.15,-.75 L-.03,-.69 L-.13,-.67Z M.15,-.75 L.03,-.69 L.13,-.67Z")); }));
  }
  function multidao(c, t) {
    if (!C.luta || !C.luta.vivo) return;      // sem trabalho, ninguém fora dos nichos
    const M = C.M, n = M.cel ? 0 : Math.min(26, C.fora.length); if (!n) return; const x0 = M.lados[0][1] + 20, x1 = C.W - x0, e = C.H * 0.06, g = C.grito; if (!C.braco) C.braco = window.Elenco.peca(90, -0.12, -0.62, 0.12, 0.08, (k) => { const p = new Path2D("M-.06,.04 L-.05,-.42 L.05,-.42 L.06,.04Z M-.09,-.48 a.09,.09 0 1,0 .18,0 a.09,.09 0 1,0 -.18,0Z"); k.strokeStyle = "rgba(255,120,44,.75)"; k.lineWidth = 0.05; k.stroke(p); k.fillStyle = "#12060a"; k.fill(p); });
    for (const fila of [1, 0]) for (let i = fila; i < n; i += 2) {
      const o = C.fora[i]; if (o.s == null) { let s = 7; for (let k = 0; k < o.id.length; k++) s = (s * 31 + o.id.charCodeAt(k)) % 9973; o.s = s / 9973; } const s = o.s, per = 1.7 + s * 2.1, ciclo = t / per + s * 9, k = ciclo % 1, acao = Math.floor((((Math.sin(Math.floor(ciclo) * 12.9 + s * 78) * 43758.5) % 1) + 1) % 1 * 3), tam = e * (0.85 + s * 0.35) * (fila ? 0.86 : 1);
      let y = Math.abs(Math.sin(t * (3 + s * 2) + s * 20)) * 0.06, bra = 0.25 + 0.15 * Math.sin(t * 2 + s * 9), gira = Math.sin(t * (1.6 + s) + s * 7) * 0.09; if (acao === 0) { const q = (k * 2) % 1; y += 1.7 * q * (1 - q); bra = 0.9; } else if (acao === 1) bra = 0.85 + 0.15 * Math.sin(t * 15 + s * 9);
      const x = x0 + ((i + 0.5) / n) * (x1 - x0) + Math.sin(t * (0.35 + s * 0.4) + s * 30) * 22; if (g) { const d = t - g.t - Math.abs(x - g.x) / 1100; if (d > 0 && d < 1.5) { y += Math.abs(Math.sin(d * 7)) * 0.7 * (1 - d / 1.5); bra = 1; } }      // a onda corre a partir do golpe
      const im = sombra(o.sev); c.save(); c.translate(x, C.M.chao - C.H * 0.075 - y * tam - (fila ? tam * 0.6 : 0)); c.rotate(gira); c.scale(tam, tam); for (const l of [-1, 1]) { c.save(); c.translate(l * 0.34, -0.3); c.rotate(l * (2.5 - 2.3 * bra)); c.drawImage(C.braco.im, C.braco.x, C.braco.y, C.braco.w, C.braco.h); c.restore(); } c.drawImage(im.im, im.x, im.y, im.w, im.h); c.restore();
    }
    c.fillStyle = "rgba(20,8,5,.94)"; c.fillRect(x0 - 20, C.M.chao - C.H * 0.075, x1 - x0 + 40, C.H * 0.075); c.fillStyle = "#b08d57"; c.fillRect(x0 - 20, C.M.chao - C.H * 0.075, x1 - x0 + 40, 3);
  }
  /** Lava: 18% da altura, onda de 6 px com período de 4 s. A taxa de 24 h contra a meta manda no brilho, nas bolhas e nas brasas. */
  function lava(c, W, H, t) {
    const y = C.M.lava, cor = 0.45 + 0.55 * C.lava, onda = (x) => y + 6 * Math.sin(t * 1.571 + x * 0.012), g = c.createLinearGradient(0, y - 6, 0, H); g.addColorStop(0, "#ff6a00"); g.addColorStop(0.35, "#b83404"); g.addColorStop(1, "#3a0d02"); c.beginPath(); c.moveTo(-20, H); for (let x = -20; x <= W + 20; x += 20) c.lineTo(x, onda(x)); c.lineTo(W + 20, H); c.closePath(); c.fillStyle = g; c.fill();
    c.fillStyle = "#ffb347"; c.globalAlpha = 0.5 * cor; for (let i = 0; i < 26; i++) { const x = ((i * 0.618 + t * 0.006 * (1 + (i % 3))) % 1) * (W + 200) - 100, k = ((i * 37) % 100) / 100, yy = y + 14 + k * k * (H - y - 20); c.beginPath(); c.ellipse(x, yy + 3 * Math.sin(t * 1.571 + i), 24 + 40 * k, 2 + 3 * k, 0, 0, 7); c.fill(); } c.globalAlpha = 1;      // veios de brasa boiando
    c.beginPath(); for (let x = -20; x <= W + 20; x += 20) x > -20 ? c.lineTo(x, onda(x)) : c.moveTo(x, onda(x)); c.strokeStyle = "#ffd98a"; c.lineWidth = 3; c.stroke();
    c.globalCompositeOperation = "lighter"; for (let i = 0; i < 5; i++) window.Palco.aura(c, W * (0.1 + 0.2 * i), y + 10, W * 0.16, "#ff6a00", 0.16 + 0.24 * C.lava); c.globalCompositeOperation = "source-over"; c.globalAlpha = 1;
  }
  const BRASAS = 120;
  /** 120 brasas fixas, sem criar nada por quadro: posição sai da conta. */
  function brasas(c, W, H, t) { const { luz } = window.Palco, n = Math.round(BRASAS * (C.cena ? C.cena.q : 1)), v = 0.7 + 0.9 * C.lava, alto = Math.min(H, C.M.lava); for (let i = 0; i < n; i++) { const s = (i * 0.618034) % 1, k = (t * (0.04 + 0.05 * ((i * 0.37) % 1)) * v + s) % 1, x = ((i * 0.381966) % 1) * W + Math.sin(t * 0.8 + i) * 22 * k; luz(c, x, C.M.lava + 8 - k * alto * 0.85, 2 + (i % 4), i % 3 ? "#ff7a24" : "#ffd27a", (1 - k) * (0.35 + 0.5 * C.lava)); } c.globalAlpha = 1; }
  function borbulha(dt, W) { C.bolha -= dt; if (C.bolha > 0) return; C.bolha = sorte(0.25, 0.8) * (1.5 - C.lava); const x = sorte(0.02, 0.98) * W, y = C.M.lava + sorte(10, 60); C.ondas.push({ x, y, r: 7, cor: "#ffcf70", t: 0, dur: 0.8, chao: 1 }); for (let i = 5; i > 0; i--) C.p.nasce({ x, y, vx: sorte(-50, 50), vy: sorte(-170, -50), g: 420, r: sorte(1.6, 3.4), dur: 0.8, cor: "#ff8a2c" }); }

  function placar(c, W, H, dt, t) {
    const letra = (s, x, y, tam, cor, al = 1) => { c.globalAlpha = al; c.font = `800 ${tam.toFixed(1)}px Cinzel, serif`; c.textAlign = "center"; c.lineJoin = "round"; c.lineWidth = Math.max(3, tam * 0.18); c.strokeStyle = "#1a0503"; c.strokeText(s, x, y); c.fillStyle = cor; c.fillText(s, x, y); c.globalAlpha = 1; };
    C.textos = C.textos.filter((o) => { o.t += dt; const k = o.t / 0.9; if (k >= 1) return false; letra(o.s, o.x, o.y - 40 * k, o.tam, o.cor, 1 - k * k); return true; });
    if (C.alarme > 0) { C.alarme -= dt * 0.9; const g = c.createRadialGradient(W / 2, H / 2, H * 0.35, W / 2, H / 2, W * 0.7); g.addColorStop(0, "rgba(255,20,0,0)"); g.addColorStop(1, `rgba(255,24,0,${0.5 * Math.max(0, C.alarme) * Math.abs(Math.sin(t * 9))})`); c.fillStyle = g; c.fillRect(0, 0, W, H); }
    const L = C.luta, fixo = L && L.fase !== "rompe" ? { s: L.revendo ? "Replay" : "Ao vivo", sub: L.revendo ? `luta de ${doTempo(L.t)}, já terminada` : L.vivo ? `Hércules contra ${VILOES[L.cat][0]}, ${ETAPA[C.her.andamento && C.her.andamento.etapa] || "terminando"}` : `Hércules contra ${VILOES[L.cat][0]}`, cor: L.revendo ? "#d8d0c4" : "#ffd98a", fixo: 1 } : !L && lendo() ? { s: "Hércules confere", sub: rotuloEtapa(), cor: "#ffd98a", fixo: 1 } : null;
    const a = C.avisos[0] || fixo, X = C.M.cel ? W / 2 : W - Math.min(W * 0.17, 250), y = C.M.cel ? C.M.chao - 246 : C.M.lava + 52, tam = C.M.cel ? 19 : Math.min(24, W * 0.017); if (a) { if (!a.fixo) a.t += dt; const k = a.fixo ? 0.5 : a.t / 2.3; if (k >= 1) C.avisos.shift(); else { const al = Math.min(1, (1 - k) * 5, k * 14), l = C.M.cel ? W : Math.min(W * 0.34, 500), g = c.createLinearGradient(X - l / 2, 0, X + l / 2, 0); g.addColorStop(0, "rgba(20,6,3,0)"); g.addColorStop(0.25, "rgba(20,6,3,.86)"); g.addColorStop(0.75, "rgba(20,6,3,.86)"); g.addColorStop(1, "rgba(20,6,3,0)"); c.globalAlpha = al; c.fillStyle = g; c.fillRect(X - l / 2, y - 36, l, 62); letra(a.s, X, y - 6, tam * (1 + 0.4 * Math.max(0, 1 - k * 9)), a.cor, al); c.font = "600 13px Inter, sans-serif"; c.globalAlpha = al; c.lineWidth = 4; c.strokeText(a.sub, X, y + 14); c.fillStyle = "#ffeccb"; c.fillText(a.sub, X, y + 14); c.globalAlpha = 1; } }
    const d = t - C.combo.t; if (C.combo.n > 1 && d < JANELA) letra(`Combo x${C.combo.n}`, W - (C.M.cel ? 90 : 120), H - (C.M.cel ? 96 : 34), 32 * (1 + 0.2 * Math.max(0, 1 - d * 3)), "#ffd98a", Math.min(1, (JANELA - d) * 2));
  }

  function quadro(c, W, A, dt, t) {
    const H = C.H, M = C.M; if (!M) return; C.t = t; C.pintou = 0; if (C.pendente.length) medirLatencia(); if (dt) contar(dt); C.lava += (nivelLava(C.taxa, C.meta) - C.lava) * (dt ? Math.min(1, dt * 1.1) : 1);
    if (dt) { lutar(dt, t); for (const v of C.vil.values()) mover(v, dt, t); borbulha(dt, W); } else posar();
    const L = C.luta, foco = L && L.fase !== "rompe" ? (HE.x + HE.dx + L.v.x) / 2 - W / 2 : HE.x - W / 2; C.cam += ((L ? entre(-foco * 0.12 + Math.sin(t * 0.5) * 5, -10, 10) : 0) - C.cam) * Math.min(1, dt * 2); const cam = M.cel ? 0 : C.cam;
    const { parede, piso } = cenario(); multidao(c, t); bota(c, parede, cam * 0.5); c.save(); c.translate(cam * 0.5, 0);
    const vs = [...C.vil.values()], naCela = (v) => v.modo === "preso" || v.modo === "cai" || (v.modo === "solto" && L && L.v === v && L.fase === "rompe") || (v.modo === "petrifica" && v.tp < 1.4);
    for (const v of vs) { const n = M.nichos.get(v.cat); if (!n) continue; if (dt && v.fecha > 0) v.fecha -= dt * 1.4; if (!naCela(v)) { pontas(c, n, t); continue; } if (v.modo === "cai") continue; c.globalCompositeOperation = "lighter"; window.Palco.aura(c, v.nx, n.y + n.a * 0.62, n.l * 0.62, FOGO[v.sev].fora, 0.22 + 0.4 * v.lib + 0.2 * v.raiva); c.globalCompositeOperation = "source-over"; c.globalAlpha = 1; vilao(c, v, t, dt); pulsos(c, v, n); grade(c, v, n, t); }
    c.restore(); c.save(); c.translate(cam, 0); bota(c, piso, 0); if (!M.cel) lava(c, W, H, t); estatuas(c); gravados(c);      // depois da lava: o clarão dela lavava a pedra
    for (const v of vs) if (!naCela(v) || v.modo === "cai") vilao(c, v, t, dt); heroi(c, t, dt); if (M.cel) lava(c, W, H, t); brasas(c, W, H, t);
    C.elos = C.elos.filter((o) => { o.t += dt; if (o.t > 1.6) return false; o.vy += 900 * dt; o.x += o.vx * dt; o.y += o.vy * dt; o.a += o.va * dt; c.globalAlpha = Math.min(1, 1.6 - o.t); elo(c, o.x, o.y, o.a, 24, o.e, 2); c.globalAlpha = 1; return true; });
    C.ondas = C.ondas.filter((o) => { o.t += dt; const k = o.t / o.dur; if (k >= 1) return false; if (o.raios) { c.globalAlpha = 1 - k; c.fillStyle = o.cor; c.beginPath(); for (let i = 0; i < 12; i++) { const a = i * 0.5236 + 0.2, r0 = o.r * 0.9 * k, r1 = o.r * (i % 2 ? 0.7 : 1.15) * (0.5 + 0.5 * k), w = 0.09 * (1 - k); c.moveTo(o.x + Math.cos(a) * r1, o.y + Math.sin(a) * r1); c.lineTo(o.x + Math.cos(a - w) * r0 - Math.sin(a) * 5 * (1 - k), o.y + Math.sin(a - w) * r0 + Math.cos(a) * 5 * (1 - k)); c.lineTo(o.x + Math.cos(a + w) * r0 + Math.sin(a) * 5 * (1 - k), o.y + Math.sin(a + w) * r0 - Math.cos(a) * 5 * (1 - k)); } c.fill(); c.globalAlpha = 1; return true; }
      const r = o.r * (1 + suave(k) * 3.2); c.globalAlpha = (1 - k) * 0.9; c.strokeStyle = o.cor; c.lineWidth = Math.min(8, o.r) * (1 - k) + 1; c.beginPath(); c.ellipse(o.x, o.y, r, o.chao ? r * 0.24 : r, 0, 0, 7); c.stroke(); c.globalAlpha = 1; return true; });
    C.voos = C.voos.filter((o) => { o.t += dt; const k = o.t / o.dur, v = o.v, y1 = v.y - v.alt * 0.5; if (k >= 1) return false; for (let i = 0; i < 9; i++) { const f = Math.max(0, k * k - i * 0.035); window.Palco.luz(c, v.x, -40 + (y1 + 40) * f, 34 - i * 2.6, i ? "#ff6a1c" : "#fff0c8", 1 - i / 9); } c.globalAlpha = 1; return true; });
    c.globalCompositeOperation = "lighter"; C.p.desenha(c, dt); c.globalCompositeOperation = "source-over"; c.globalAlpha = 1; placar(c, W, H, dt, t); c.restore();
    if (dt) { C.abaloT -= dt; const f = C.abaloT > 0 ? C.abalo * (C.abaloT / C.abaloD) : 0, s = f > 0.1 ? `translate(${(Math.sin(t * 57) * f).toFixed(1)}px,${(Math.cos(t * 49) * f).toFixed(1)}px)` : ""; if (s !== C.treme) { C.treme = s; C.no.querySelector(".tar-palco").style.transform = s; } }
    const vista = `${(cam * 0.5).toFixed(1)}`; if (vista !== C.vista) { C.vista = vista; C.no.querySelector(".tar-celas").style.transform = `translateX(${vista}px)`; C.no.querySelector("video").style.transform = `translateX(${(cam * 0.2).toFixed(1)}px)`; }
    const b = C.no.querySelector(".tar-heroi"), hx = Math.round(HE.x + HE.dx - HE.alt * 0.3), k = `${hx},${Math.round(HE.alt)}`; if (b.dataset.k !== k) { b.dataset.k = k; b.style.cssText = `left:${hx}px;top:${HE.y - HE.alt}px;width:${HE.alt * 0.6}px;height:${HE.alt}px`; }
  }
  /** Movimento reduzido: um quadro parado, com o trabalho de agora em pleno golpe, se houver. */
  function posar() {
    const cat = temTrabalho(), m = centro(); C.luta = null; HE.le = lendo(); HE.dx = 0; HE.x = C.W / 2; HE.fase = "guarda"; HE.f = HE.gira = 1; for (const v of C.vil.values()) { v.modo = "preso"; v.puxa = v.fase > 3 ? 0.8 : 0; v.f = v.fase > 1.5 ? 1 : -1; casa(v); }
    const v = cat && C.vil.get(cat); if (v) { C.luta = { cat, vivo: 1, v, fase: "luta", t0: 0 }; v.modo = "solto"; v.x = m.v; v.y = C.M.chao; v.alt = C.M.solto; v.f = -1; v.apanha = 0.3; HE.x = m.h; HE.dx = C.M.vao * 0.1; HE.fase = "segue"; } pintarChefe(); pintarTrabalho();
  }

  // ---- clique: a cadeia do processo, com o que o log tem de cada causa
  const caixa = (titulo, html) => { let d = document.getElementById("tarCausas"); if (!d) { d = document.createElement("dialog"); d.id = "tarCausas"; document.body.append(d); } d.innerHTML = `<header><h3>${esc(titulo)}</h3><button type="button" onclick="this.closest('dialog').close()">Fechar</button></header><div>${html}</div>`; d.showModal(); };
  const FILHOS = new Set(Object.values(SEMI));      // apps dos semideuses
  /** Quem tentou, o que fazia, por qual guardião passou, que erro nasceu. Elo que o log não tem aparece como não registrado. */
  function cadeia(e) {
    const ag = String(e.agente || ""), semi = SEMI[ag] || (FILHOS.has(ag) ? ag : FILHOS.has(e.app) ? e.app : ""), guarda = ag && ag !== "semideus" && !SEMI[ag] && !FILHOS.has(ag) ? ag : "", falta = "não registrado no log";
    return [["Tentou", e.solicitante ? `${nomeDe(e.solicitante)}${e.app && e.app !== e.solicitante ? `, app ${e.app}` : ""}` : semi ? `${nomeDe(semi)}${e.app && e.app !== semi ? `, app ${e.app}` : ""}` : e.app ? `app ${nomeDe(e.app)}` : falta], ["Fazendo", String(e.acao_origem || falta).replace(/_/g, " ")], ["Passou por", guarda ? nomeDe(guarda) + (e.modelo ? `, modelo ${e.modelo}` : "") : e.modelo ? `modelo ${e.modelo}` : falta], ["Nasceu", `${VILOES[catDe(e)][1]}, severidade ${SEV_NOME[SEV[e.severidade] ?? 1]}`], ["Moedas", e.explicacao ? "pagas" : "⛵ na margem, sem explicação"]];
  }
  function abrirCadeia(cat) {
    const causas = new Map(); C.erros.filter((e) => e.status !== "resolvido" && (!cat || catDe(e) === cat)).forEach((e) => { const k = causaDe(e), n = Number(e.ocorrencias || 1), x = causas.get(k); if (!x) causas.set(k, { e, oc: n, desde: Number(e.criado_em) }); else { x.oc += n; x.desde = Math.min(x.desde, Number(e.criado_em)); if (e.atualizado_em > x.e.atualizado_em) x.e = e; } });
    const l = [...causas.values()].sort((a, b) => b.oc - a.oc), g = cat && C.grupos.find((x) => x.cat === cat), o = C.trofeus.find((x) => x.cat === cat);
    const origem = g ? `<ul class="origens">${pct(g).slice(0, 8).map((x) => `<li>${medalhao(x.d, { nome: nomeDe(x.d), icone: String(nomeDe(x.d))[0].toUpperCase(), cor: semCor(x.d) })}<b>${x.p}%</b><span>${esc(nomeDe(x.d))}<small>${milhar(x.n)} ocorrência(s)</small></span></li>`).join("")}</ul>` : "";
    caixa(cat ? `${VILOES[cat][0]}: ${VILOES[cat][1]}` : "Causas abertas", (g ? `<p class="porque">Causado por</p>${origem}` : "") + (l.slice(0, 40).map(({ e, oc, desde }) => `<button type="button" class="causa" data-id="${esc(e.erro_id)}" onclick="tarVerErro(this.dataset.id)"><span class="lapidado">${milhar(oc)}</span><span><b>${esc(e.motivo || e.erro_bruto || "sem mensagem")}</b><ol class="cadeia">${cadeia(e).map(([r, x]) => `<li><small>${r}</small>${esc(x)}</li>`).join("")}</ol><small>desde há ${ago(desde)}</small></span></button>`).join("") || `<p>Zero erros abertos${o && o.quando ? ` desde ${dia(o.quando)}${o.heroi ? ", vencido por Hércules" : ""}` : ""}.</p>`) + (l.length > 40 ? `<p class="muted small">Mais ${l.length - 40} causas em Registros e filtros.</p>` : ""));
  }
  function abrirTrofeus() { caixa("Petrificados", C.trofeus.map((o) => `<p><b>${VILOES[o.cat][0]}</b>, ${VILOES[o.cat][1]}: ${o.quando ? `zero erros desde ${dia(o.quando)}` : "sem data"}${o.heroi ? ", vencido por Hércules" : ""}.</p>`).join("")); }
  window._tartaroTeste = { mudancas, foto, agrupar, nivelLava, juntar, trofeus, causasAbertas, vidas, combo, mesclar, medidas, corpo, corrente, pct, novidades, dano, escolher, acaoDe, ultimaLuta, cadeia, FOGO };
  window.logTartaro = { mudancas, foto, juntar };      // o Ômega e o Olimpo leem os mesmos eventos
})();
