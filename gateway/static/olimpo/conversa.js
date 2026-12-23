// Conversar com os agentes, pelos canais que já existem: Olimpo (/v1/admin/olimpo/comando) e semideuses (.../chat).
// Guardião ainda não tem conversa direta: a tela diz isso e oferece o Olimpo.
// Íris leva e traz: cada voo dela é um pedido enviado, uma resposta que chegou ou uma mensagem nova no histórico.
(function () {
  "use strict";
  const nomes = () => window.NOMES_AGENTES || {}, enviando = {}, texto = {};
  let semis = [], vez = 0, vivoAgora = null;

  window.abrirConversa = (id) => { window._conversa = id || "olimpo"; go("conversar"); };

  const semi = (id) => semis.find((s) => s.app === id);
  const temCanal = (id) => id === "olimpo" || Boolean(semi(id));
  const catDe = (id) => (id === "olimpo" ? "master" : window.SEMIDEUSES_IDS.has(id) || semi(id) ? "semideus" : "guardiao");
  const nome = (id) => (id === "olimpo" ? "Olimpo" : (semi(id) || {}).nome || nomes()[id] || id);
  // o Olimpo é o conselho inteiro: o rosto dele são os rostos dos agentes
  const rosto = (id, tam) => id === "olimpo" ? `<span class="medalhao mosaico" style="--cor:var(--bronze);--tam:${tam}px">${["atlas", "mnemosine", "odisseu", "demeter"].map((x) => `<img src="/static/olimpo/rosto/${x}.jpg" alt="">`).join("")}</span>` : medalhao(id, { icone: String(nome(id))[0] || "", tam, cor: `var(--ag-${id},var(--bronze))` });
  /** Os agentes em arco sobre Íris: quem tem conversa fica perto do meio, o Olimpo no centro. */
  function arco(todos) {
    const esq = [], dir = []; todos.slice(1).forEach((id, i) => (i % 2 ? dir : esq).push(id));
    const l = [...esq.reverse(), todos[0], ...dir], meio = (l.length - 1) / 2;
    return l.map((id, i) => { const on = id === window._conversa; return `<button type="button" class="conv-ag${on ? " on" : ""}${temCanal(id) ? "" : " indireto"}" data-id="${esc(id)}" data-cat="${catDe(id)}" title="${esc(nome(id))}${temCanal(id) ? "" : ": fala pelo Olimpo"}" style="--cor:var(--ag-${esc(id)},var(--bronze));--k:${(((i - meio) / (meio || 1)) ** 2).toFixed(3)}"${on ? ' aria-current="true"' : ""}>${rosto(id, 48)}<span><b>${esc(nome(id))}</b><span class="om-estado"></span></span></button>`; }).join("");
  }

  /** Íris e os agentes entram na hora, com os nomes conhecidos; quem tem conversa direta, só o servidor diz. */
  window.VIEW_CONVERSAR = async function (v) {
    const rota = "/v1/admin/semideuses", ja = ((window._gw || {})[rota] || {}).d, chave = () => semis.map((s) => s.app + s.nome).join(); semis = (ja && ja.semideuses) || []; const antes = chave();
    if (ja || !v.querySelector(".conversa")) { montar(v); if (ja) abrirTela(); else v.querySelector(".conv-tela").innerHTML = '<div class="falas"><div class="esq-falas" role="status" aria-label="Carregando a conversa"><span></span><span></span><span></span></div></div>'; if (!ja) window.hud("conversar", ["guardiões ativos", "na fila de IA", "esperando o N2"].map((r) => [window.ESPERA, r])); }
    semis = (await api(rota)).semideuses || []; if (tab !== "conversar") return;
    if (!ja || chave() !== antes) { montar(v); await abrirTela(); }
  };
  function montar(v) {
    const todos = ["olimpo", ...semis.map((s) => s.app), ...Object.keys(nomes()).filter((id) => !semi(id)).sort((a, b) => window.SEMIDEUSES_IDS.has(b) - window.SEMIDEUSES_IDS.has(a))];
    if (!todos.includes(window._conversa)) window._conversa = "olimpo";
    v.innerHTML = `<section class="palco-cheio conversa"><canvas class="conv-luz" aria-hidden="true"></canvas><nav aria-label="Agentes">${arco(todos)}</nav>
      <div class="conv-iris">${window.Iris.figura()}<p role="status"><b>Íris</b><span></span></p></div><div class="conv-tela"></div></section>`;
    C.pulsos = []; C.iris = v.querySelector(".conv-iris"); C.cena = window.Palco.cena({ nome: "Conversar", canvas: v.querySelector(".conv-luz"), quadro: luzes });
    v.querySelectorAll(".conv-ag").forEach((b) => { b.onclick = () => escolher(b.dataset.id); });
    window.olimpoAoVivo("conversar", (vivo) => { vivoAgora = vivo; const rg = (vivo.panteao() || {}).resumo_global || {}, fila = vivo.fila() || {}; const z = vivo.panteao() ? null : window.ESPERA; window.hud("conversar", [[rg.ativos == null ? z : `${rg.ativos}/${rg.total_agentes}`, "guardiões ativos"], [fila.waiting ?? (vivo.fila() ? null : window.ESPERA), "na fila de IA"], [rg.delegacoes_pendentes ?? z, "esperando o N2"]]); const c = document.querySelector(".conversa"); if (c) { window.pintarEstados(c, vivo); frase(); envelhecer(); novidade(vivo.log()); reler(); } });
    aVista();
  }

  function escolher(id) {
    window._conversa = id;
    document.querySelectorAll(".conv-ag").forEach((b) => { const on = b.dataset.id === id; b.classList.toggle("on", on); if (on) b.setAttribute("aria-current", "true"); else b.removeAttribute("aria-current"); });
    C.nasce = 0; frase(); abrirTela(); aVista();
  }
  /** No celular a fileira rola: o escolhido fica no meio dela. */
  function aVista() { const n = document.querySelector(".conversa nav"), b = n && n.querySelector(".on"); if (b && n.scrollWidth > n.clientWidth) n.scrollLeft = b.offsetLeft - (n.clientWidth - b.offsetWidth) / 2; if (C.cena) C.cena.acorda(); }

  // ---- Íris: a pose e a frase saem do que está acontecendo com a mensagem
  const C = { cena: null, iris: null, pulsos: [], nasce: 0, digitou: 0, voo: 0, entregou: null, t: 0 }, hora = (s) => new Date(s * 1000).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  function frase() {
    const el = C.iris; if (!el || !el.isConnected) return; const id = window._conversa, e = enviando[id], b = document.querySelector(".conv-ag.on");
    const acao = Date.now() < C.voo ? "voa" : e ? "leva" : Date.now() - C.digitou < 2500 ? "escuta" : "", iris = vivoAgora && vivoAgora.estado("iris", "autonomo");
    if (el.dataset.acao !== acao) el.dataset.acao = acao;
    if (b) { const a = b.getBoundingClientRect(), i = el.getBoundingClientRect(), x = a.left + a.width / 2 - i.left - i.width / 2; el.style.setProperty("--ida", `${(Math.sign(x) * Math.min(34, Math.abs(x) * 0.12)).toFixed(1)}px`); }      // voa para o lado de quem vai receber
    const f = e ? `levou para ${nome(id)}, esperando há ${Math.floor((Date.now() - e.t) / 1000)}s` : acao === "escuta" ? "escutando você" : C.entregou && C.entregou.id === id ? `entregou a resposta às ${hora(C.entregou.t)}` : iris && iris.texto && vivoAgora.panteao() ? `mensageira, ${iris.texto.split(" · ")[0]}` : "mensageira";
    const s = el.querySelector("p span"); if (s.textContent !== f) s.textContent = f;
  }
  /** Voo de Íris com um pulso na linha. `volta`: do agente para ela. */
  function voar(id, volta, atraso = 0) { if (!C.iris) return; C.voo = Date.now() + 1300; if (!window.Palco.parado()) C.pulsos.push({ id, volta, t: -atraso }); frase(); setTimeout(frase, 1350); }

  const curva = (p, k) => [(1 - k) ** 2 * p[0] + 2 * k * (1 - k) * p[2] + k * k * p[4], (1 - k) ** 2 * p[1] + 2 * k * (1 - k) * p[3] + k * k * p[5]];
  function luzes(c, W, A, dt) {
    const P = window.Palco, base = c.canvas.getBoundingClientRect(), i = C.iris.querySelector(".iris").getBoundingClientRect(), ix = i.left + i.width / 2 - base.left, iy = i.top + i.height * 0.42 - base.top; C.t += dt; C.nasce = dt ? Math.min(1, C.nasce + dt / 0.5) : 1;
    const via = (id) => { const m = document.querySelector(`.conv-ag[data-id="${CSS.escape(id)}"] .medalhao`); if (!m) return null; const r = m.getBoundingClientRect(), x = r.left + r.width / 2 - base.left, y = r.top + r.height / 2 - base.top; return [ix, iy, ix + (x - ix) * 0.35, y + 74, x, y]; };
    P.aura(c, ix, iy, i.height * 0.72, "#f7dfa2", 0.7);
    const id = window._conversa, p = via(id), cor = P.corDe(id);
    if (p) {      // a linha até quem vai receber
      const f = C.nasce, a = [p[0], p[1], p[0] + (p[2] - p[0]) * f, p[1] + (p[3] - p[1]) * f, ...curva(p, f)]; c.lineCap = "round";
      for (const [w, k, al] of [[15, cor, 0.16], [6, cor, 0.42], [2, "#fffdf4", 0.95]]) { c.globalAlpha = al; c.strokeStyle = k; c.lineWidth = w; c.beginPath(); c.moveTo(a[0], a[1]); c.quadraticCurveTo(a[2], a[3], a[4], a[5]); c.stroke(); }
      P.aura(c, p[4], p[5], 52, cor, 0.75 * f);
    }
    C.pulsos = C.pulsos.filter((q) => {
      q.t += dt; if (q.t < 0) return true; const v = via(q.id); if (!v) return false; const f = Math.min(1, q.t / 0.8), k = P.corDe(q.id);
      for (let n = 11; n >= 0; n--) { const g = f - n * 0.035; if (g < 0) continue; const [x, y] = curva(v, q.volta ? 1 - g : g); P.luz(c, x, y, 24 * (1 - n * 0.07), window.Iris.ARCO[n % 7], 1 - n / 12); }
      if (f < 1) return true;
      if (!q.volta) { const m = document.querySelector(`.conv-ag[data-id="${CSS.escape(q.id)}"] .medalhao`); if (m) m.animate([{ scale: "1.28", filter: "brightness(1.5)" }, { scale: "1", filter: "none" }], { duration: 700, easing: "ease-out" }); } else P.luz(c, v[0], v[1], 70, k, 1);
      return false;
    });
    c.globalAlpha = 1;
  }

  const fmt = (t) => esc(window.semEmoji(t)).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/`([^`\n]+)`/g, "<code>$1</code>");
  const quando = (s) => { const d = new Date(s * 1000); return `${d.toDateString() === new Date().toDateString() ? "" : `${d.toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" })} `}${hora(s)}`; };
  const chave = (m) => m.id ?? `${m.papel}${m.criado_em}`, vistos = {}, chegou = {}, VIVO_MS = 120000;      // "ao vivo" é a fala que chegou com a tela aberta, nos últimos 2 min
  const aoVivo = (id, m) => m.agora || Date.now() - (chegou[`${id}:${chave(m)}`] || 0) < VIVO_MS;
  const fala = (id, m, i = 0) => `<article class="fala${m.papel === "user" ? " eu" : ""}" style="--i:${i % 5}"><header><b>${m.papel === "user" ? "Felipe" : esc(nome(id))}</b>${m.criado_em ? `<time>${quando(m.criado_em)}</time>` : ""}${aoVivo(id, m) ? `<span class="fala-vivo" data-t="${m.agora ? Date.now() : chegou[`${id}:${chave(m)}`]}">Ao vivo</span>` : ""}</header><div>${fmt(m.conteudo || "")}</div>${m.destino && m.acao_executada && m.destino !== id ? `<small>acionou ${esc(nome(m.destino))}</small>` : ""}${m.rascunho ? `<button type="button" class="small conv-rascunho">Revisar o rascunho de card: ${esc(m.rascunho.titulo || "")}</button>` : ""}</article>`;
  const envelhecer = () => document.querySelectorAll(".fala-vivo").forEach((x) => { if (Date.now() - x.dataset.t > VIVO_MS) x.remove(); });

  /** Mensagem que entrou por outro canal (WhatsApp, por exemplo): o log avisa, e só então o histórico é relido. */
  let ultimoLog = null;
  function novidade(log) {
    const l = log.filter((e) => e.module === "olimpo" || e.module === "semideus"), n = l.length ? Math.max(...l.map((e) => Number(e.id) || 0)) : 0, antes = ultimoLog; if (!log.length) return; ultimoLog = n;
    const id = window._conversa; if (antes === null || n <= antes || enviando[id] || !temCanal(id)) return;
    if (l.some((e) => e.id > antes && (id === "olimpo" ? e.module === "olimpo" : e.module === "semideus" && e.app === id))) ler(id).then((d) => mostrar(id, d.historico || []), () => {});
  }
  /** A fala do semideus nem sempre passa pelo log: com ele escolhido, o histórico é relido a cada 10 s. */
  function reler() { const id = window._conversa; if (!semi(id) || enviando[id] || !vistos[id] || Date.now() - lido < 10000) return; ler(id).then((d) => { if ((d.historico || []).some((m) => !vistos[id].has(chave(m)))) mostrar(id, d.historico); }, () => {}); }
  let lido = 0;
  const ler = (id) => (lido = Date.now(), api(id === "olimpo" ? "/v1/admin/olimpo" : `/v1/admin/semideuses/${encodeURIComponent(id)}`, { cache: "no-store" }));

  async function abrirTela() {
    const id = window._conversa, minha = ++vez, tela = document.querySelector(".conv-tela");
    if (!tela) return;
    const s = semi(id), epi = id === "olimpo" ? "entende o pedido e aciona o agente certo" : (s || {}).epiteto || (vivoAgora ? vivoAgora.epiteto(id) : "");
    const topo = `<header style="--cor:var(--ag-${esc(id)},var(--bronze))">Para <b>${esc(nome(id))}</b>${epi ? `<i>${esc(epi)}</i>` : ""}</header>`;
    if (!temCanal(id)) {
      tela.innerHTML = `<div class="conv-vazio">${topo}<p>${esc(nome(id))} ainda não tem conversa direta no Gateway.</p><p class="muted">${catDe(id) === "semideus" ? "A app dele não está cadastrada com esteira neste Gateway." : "O Olimpo entende o pedido e pode acionar este guardião."}</p><div class="row"><button type="button" class="selo conv-olimpo">Falar pelo Olimpo</button>${VIEWS[id] ? `<button type="button" onclick="go('${esc(id)}')">Abrir a aba ${esc(nome(id))}</button>` : ""}</div></div>`;
      tela.querySelector(".conv-olimpo").onclick = () => { texto.olimpo = `${nome(id)}: `; escolher("olimpo"); };
      return;
    }
    tela.innerHTML = `<div class="falas" role="log" aria-live="polite"><div class="esq-falas" role="status" aria-label="Carregando a conversa"><span></span><span></span><span></span></div></div>
      <form>${topo}<textarea rows="2" aria-label="Mensagem para ${esc(nome(id))}" placeholder="Escreva para ${esc(nome(id))}. Enter envia."></textarea><div><p class="small muted conv-status" role="status"></p><button class="selo" aria-label="Enviar">Enviar</button></div></form>`;
    const campo = tela.querySelector("textarea"), form = tela.querySelector("form");
    campo.value = texto[id] || ""; campo.oninput = () => { texto[id] = campo.value; C.digitou = Date.now(); frase(); setTimeout(frase, 2600); };
    campo.onkeydown = (ev) => { if (ev.key === "Enter" && !ev.shiftKey && !ev.isComposing) { ev.preventDefault(); form.requestSubmit(); } };
    form.onsubmit = (ev) => { ev.preventDefault(); enviar(id); };
    travar(id);
    if (campo.value) { campo.focus(); campo.setSelectionRange(campo.value.length, campo.value.length); }
    try {
      const d = await ler(id);
      if (minha === vez) mostrar(id, d.historico || [], (d.semideus || {}).exemplos_prece || []);
    } catch (e) { if (minha === vez) tela.querySelector(".falas").innerHTML = `<div class="alert">${esc(e.message)}</div>`; }
  }
  function mostrar(id, hist, exemplos = []) {
    const caixa = document.querySelector(".conv-tela .falas");
    const antes = vistos[id], novas = antes ? hist.filter((m) => !antes.has(chave(m))) : []; vistos[id] = new Set(hist.map(chave)); novas.forEach((m) => { chegou[`${id}:${chave(m)}`] = Date.now(); });      // a primeira leitura é histórico
    if (!caixa || window._conversa !== id) return;
    const resp = [...novas].reverse().find((m) => m.papel !== "user");
    if (resp) { C.entregou = { id, t: resp.criado_em || Date.now() / 1000 }; voar(id, true); if (resp.acao_executada && resp.destino && resp.destino !== id) voar(resp.destino, false, 0.8); } else if (novas.length) voar(id, false);
    const espera = enviando[id] ? [{ papel: "user", conteudo: enviando[id].msg, criado_em: enviando[id].t / 1000, agora: 1 }] : [], jaTem = hist.some((m) => enviando[id] && m.papel === "user" && m.conteudo === enviando[id].msg && m.criado_em * 1000 > enviando[id].t - 5000);
    caixa.innerHTML = [...hist, ...(jaTem ? [] : espera)].map((m, i) => fala(id, m, i)).join("") || `<div class="fala"><p>Nenhuma conversa com ${esc(nome(id))} ainda.</p>${exemplos.slice(0, 3).map((x) => `<button type="button" class="small conv-ex">${esc(x)}</button>`).join("")}</div>`;
    caixa.querySelectorAll(".conv-ex").forEach((b) => { b.onclick = () => { const c = document.querySelector(".conv-tela textarea"); c.value = texto[id] = b.textContent; c.focus(); }; });
    // editar e criar o card continua na aba dos semideuses, que já tem o formulário
    caixa.querySelectorAll(".conv-rascunho").forEach((b) => { b.onclick = () => { window._semiApp = id; go("semideuses"); }; });
    rolar(caixa);
  }
  /** Mostra o começo da última resposta, mesmo quando ela é maior que a tela. */
  function rolar(caixa) { const l = caixa.querySelectorAll(".fala"), u = l[l.length - 1]; if (u) caixa.scrollTop = innerWidth < 900 && u.offsetHeight < caixa.clientHeight ? caixa.scrollHeight : u.offsetTop - 26; }
  function travar(id, erro = "") {
    const tela = document.querySelector(".conv-tela");
    if (!tela || window._conversa !== id || !tela.querySelector("form")) return;
    const on = Boolean(enviando[id]);
    const caixa = tela.querySelector(".falas"), pontos = caixa.querySelector(".pensando"); if (on && !pontos) { caixa.insertAdjacentHTML("beforeend", '<div class="fala pensando" aria-hidden="true"><i></i><i></i><i></i></div>'); rolar(caixa); } else if (!on && pontos) pontos.remove();
    frase();
    tela.querySelector("form button").disabled = tela.querySelector("textarea").disabled = on;
    tela.querySelector(".conv-status").textContent = on ? "Se precisar da IA, o pedido passa pela fila e pode demorar." : erro || (id === "olimpo" ? "O Olimpo pode acionar um agente de verdade ao responder." : "");
  }
  async function enviar(id) {
    const msg = String(texto[id] || "").trim();
    if (!msg || enviando[id]) return;
    enviando[id] = { msg, t: Date.now() }; texto[id] = "";
    const caixa = document.querySelector(".conv-tela .falas"), campo = document.querySelector(".conv-tela textarea");
    if (!caixa.querySelector(".fala.eu")) caixa.innerHTML = "";
    campo.value = ""; caixa.insertAdjacentHTML("beforeend", fala(id, { papel: "user", conteudo: msg, criado_em: Date.now() / 1000, agora: 1 })); C.digitou = 0; voar(id, false); travar(id);
    let erro = "";
    try {
      const r = id === "olimpo" ? await post("/v1/admin/olimpo/comando", { mensagem: msg, canal: "painel" }) : await post(`/v1/admin/semideuses/${encodeURIComponent(id)}/chat`, { mensagem: msg });
      delete enviando[id]; mostrar(id, r.historico || []);
      if (r.ok === false) erro = `Não deu certo: ${r.error || "sem detalhe"}`;
    } catch (e) { delete enviando[id]; erro = `Não enviou: ${e.message}`; if (!texto[id]) texto[id] = msg; const c = document.querySelector(".conv-tela textarea"); if (c && window._conversa === id) c.value = texto[id]; }
    travar(id, erro);
    const c = document.querySelector(".conv-tela textarea"); if (c && window._conversa === id) c.focus();
  }
})();
