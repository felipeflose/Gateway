// Conversar com os agentes, pelos canais que já existem: Olimpo (/v1/admin/olimpo/comando) e semideuses (.../chat).
// Guardião ainda não tem conversa direta: a tela diz isso e oferece o Olimpo.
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
  const CONSELHO = ["cerbero", "odisseu", "atlas", "hestia", "egide", "hermes", "prometeu", "argos", "mnemosine", "nemesis", "arquimedes", "demeter", "socrates"];
  const rosto = (id, tam) => id === "olimpo" ? `<span class="medalhao mosaico" style="--cor:var(--bronze);--tam:${tam}px">${["atlas", "mnemosine", "odisseu", "demeter"].map((x) => `<img src="/static/olimpo/rosto/${x}.jpg" alt="">`).join("")}</span>` : medalhao(id, { icone: String(nome(id))[0] || "", tam, cor: `var(--ag-${id},var(--bronze))` });
  const item = (id) => `<button type="button" class="conv-ag${id === window._conversa ? " on" : ""}" data-id="${esc(id)}" data-cat="${catDe(id)}" title="${esc(nome(id))}" style="--cor:var(--ag-${esc(id)},var(--bronze))"${id === window._conversa ? ' aria-current="true"' : ""}>${rosto(id, 48)}<span><b>${esc(nome(id))}</b><span class="om-estado"></span></span></button>`;

  window.VIEW_CONVERSAR = async function (v) {
    semis = (await api("/v1/admin/semideuses")).semideuses || [];
    const todos = ["olimpo", ...semis.map((s) => s.app), ...Object.keys(nomes()).filter((id) => !semi(id))];
    if (!todos.includes(window._conversa)) window._conversa = "olimpo";
    v.innerHTML = `<section class="palco-cheio conversa"><div class="conv-cena" aria-hidden="true"></div><div class="conv-tela"></div><nav aria-label="Agentes"><h3>Com conversa</h3>${todos.filter(temCanal).map(item).join("")}<h3>Ainda sem conversa direta</h3>${todos.filter((id) => !temCanal(id)).map(item).join("")}</nav></section>`;
    v.querySelectorAll(".conv-ag").forEach((b) => { b.onclick = () => escolher(b.dataset.id); });
    window.olimpoAoVivo("conversar", (vivo) => { vivoAgora = vivo; const rg = (vivo.panteao() || {}).resumo_global || {}, fila = vivo.fila() || {}; window.hud("conversar", [[rg.ativos == null ? null : `${rg.ativos}/${rg.total_agentes}`, "guardiões ativos"], [fila.waiting, "na fila de IA"], [rg.delegacoes_pendentes, "esperando o N2"]]); const c = document.querySelector(".conversa"); if (c) { window.pintarEstados(c, vivo); estados(c.querySelector(".conv-tela")); } });
    await abrirTela();
  };

  function escolher(id) {
    window._conversa = id;
    document.querySelectorAll(".conv-ag").forEach((b) => { const on = b.dataset.id === id; b.classList.toggle("on", on); if (on) b.setAttribute("aria-current", "true"); else b.removeAttribute("aria-current"); });
    abrirTela().then(() => { if (innerWidth < 760) document.querySelector(".conv-tela").scrollIntoView({ block: "start" }); });
  }

  const fmt = (t) => esc(window.semEmoji(t)).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/`([^`\n]+)`/g, "<code>$1</code>");
  const fala = (id, m) => `<div class="fala${m.papel === "user" ? " eu" : ""}"><small>${m.papel === "user" ? "Você" : esc(nome(id))}${m.criado_em ? ` · há ${ago(m.criado_em)}` : ""}${m.destino && m.acao_executada ? ` · acionou ${esc(m.destino)}` : ""}</small><div>${fmt(m.conteudo || "")}</div>${m.rascunho ? `<button type="button" class="small conv-rascunho">Revisar o rascunho de card: ${esc(m.rascunho.titulo || "")}</button>` : ""}</div>`;

  async function abrirTela() {
    const id = window._conversa, minha = ++vez, tela = document.querySelector(".conv-tela");
    if (!tela) return;
    const fundo = document.querySelector(".conv-cena"), foto = document.createElement("div");      // cada um na cena dele; o Olimpo é a sala do conselho
    if (window.temCena(id)) { foto.className = "conv-figura"; foto.dataset.id = id; foto.dataset.cat = catDe(id); foto.innerHTML = `<img src="/static/olimpo/cena/${id}.jpg" alt=""><img class="figura" src="/static/olimpo/cena/${id}.jpg" alt="" style="--fx:${window.focoDe(id)}"><span class="om-estado" hidden></span>`; }
    else { foto.className = "conv-sala"; foto.innerHTML = CONSELHO.map((x) => `<span class="conv-nicho" data-id="${x}" data-cat="guardiao" style="--cor:var(--ag-${x},var(--bronze))"><span class="om-anel"><img class="figura" src="/static/olimpo/rosto/${x}.jpg" alt=""><u class="pulso"></u></span><b>${esc(nome(x))}</b><span class="om-estado"></span></span>`).join(""); }
    fundo.append(foto); while (fundo.children.length > 1) fundo.firstChild.remove();
    const s = semi(id), epi = id === "olimpo" ? "Entende o pedido e aciona o agente certo" : (s || {}).epiteto || (vivoAgora ? vivoAgora.epiteto(id) : "");
    const topo = `<header data-id="${esc(id)}" data-cat="${catDe(id)}" class="om-ag" style="--cor:var(--ag-${esc(id)},var(--bronze))"><span class="om-anel">${rosto(id, 48)}</span><span><b>${esc(nome(id))}</b><i>${esc(epi)}</i><span class="om-estado"></span></span><canvas aria-hidden="true"></canvas></header>`;
    if (!temCanal(id)) {
      tela.innerHTML = `${topo}<div class="conv-vazio"><p>${esc(nome(id))} ainda não tem conversa direta no Gateway.</p><p class="muted">${catDe(id) === "semideus" ? "A app dele não está cadastrada com esteira neste Gateway." : "O Olimpo entende o pedido e pode acionar este guardião."}</p><div class="row"><button type="button" class="selo conv-olimpo">Falar pelo Olimpo</button>${VIEWS[id] ? `<button type="button" onclick="go('${esc(id)}')">Abrir a aba ${esc(nome(id))}</button>` : ""}</div></div>`;
      tela.querySelector(".conv-olimpo").onclick = () => { texto.olimpo = `${nome(id)}: `; escolher("olimpo"); };
      return estados(tela);
    }
    tela.innerHTML = `${topo}<div class="falas" role="log" aria-live="polite"><div class="esq-falas" role="status" aria-label="Carregando a conversa"><span></span><span></span><span></span></div></div>
      <form><textarea rows="2" aria-label="Mensagem para ${esc(nome(id))}" placeholder="Escreva para ${esc(nome(id))}. Enter envia, Shift+Enter quebra a linha."></textarea><button class="selo" aria-label="Enviar">Enviar</button></form>
      <p class="small muted conv-status" role="status"></p>`;
    const campo = tela.querySelector("textarea"), form = tela.querySelector("form");
    campo.value = texto[id] || ""; campo.oninput = () => { texto[id] = campo.value; };
    campo.onkeydown = (ev) => { if (ev.key === "Enter" && !ev.shiftKey && !ev.isComposing) { ev.preventDefault(); form.requestSubmit(); } };
    form.onsubmit = (ev) => { ev.preventDefault(); enviar(id); };
    travar(id); estados(tela);
    if (campo.value) { campo.focus(); campo.setSelectionRange(campo.value.length, campo.value.length); }
    try {
      const d = await api(id === "olimpo" ? "/v1/admin/olimpo" : `/v1/admin/semideuses/${encodeURIComponent(id)}`);
      if (minha === vez) mostrar(id, d.historico || [], (d.semideus || {}).exemplos_prece || []);
    } catch (e) { if (minha === vez) tela.querySelector(".falas").innerHTML = `<div class="alert">${esc(e.message)}</div>`; }
  }
  const estados = (tela) => { if (vivoAgora) { window.pintarEstados(tela, vivoAgora); window.acenderMedalhoes("Conversar", tela, vivoAgora); } };

  function mostrar(id, hist, exemplos = []) {
    const caixa = document.querySelector(".conv-tela .falas");
    if (!caixa || window._conversa !== id) return;
    const espera = enviando[id] ? [{ papel: "user", conteudo: enviando[id].msg }] : [], jaTem = hist.some((m) => enviando[id] && m.papel === "user" && m.conteudo === enviando[id].msg && m.criado_em * 1000 > enviando[id].t - 5000);
    caixa.innerHTML = [...hist, ...(jaTem ? [] : espera)].map((m) => fala(id, m)).join("") || `<p class="muted">Nenhuma conversa com ${esc(nome(id))} ainda.</p>${exemplos.slice(0, 3).map((x) => `<button type="button" class="small conv-ex">${esc(x)}</button>`).join("")}`;
    caixa.querySelectorAll(".conv-ex").forEach((b) => { b.onclick = () => { const c = document.querySelector(".conv-tela textarea"); c.value = texto[id] = b.textContent; c.focus(); }; });
    // editar e criar o card continua na aba dos semideuses, que já tem o formulário
    caixa.querySelectorAll(".conv-rascunho").forEach((b) => { b.onclick = () => { window._semiApp = id; go("semideuses"); }; });
    caixa.scrollTop = caixa.scrollHeight;
    const ult = [...hist].reverse().find((m) => m.papel !== "user") || {}; document.querySelectorAll(".conv-nicho").forEach((n) => n.classList.toggle("aceso", Boolean(ult.acao_executada) && n.dataset.id === ult.destino));      // quem o Olimpo acionou por último
  }
  function travar(id, erro = "") {
    const tela = document.querySelector(".conv-tela");
    if (!tela || window._conversa !== id || !tela.querySelector("form")) return;
    const on = Boolean(enviando[id]);
    const topo = tela.querySelector("header"), caixa = tela.querySelector(".falas"); if (on) topo.dataset.pensa = "1"; else delete topo.dataset.pensa;      // a marca dele acende enquanto a resposta não chega
    const pontos = caixa.querySelector(".pensando"); if (on && !pontos) { caixa.insertAdjacentHTML("beforeend", '<div class="fala pensando" aria-hidden="true"><i></i><i></i><i></i></div>'); caixa.scrollTop = caixa.scrollHeight; } else if (!on && pontos) pontos.remove();
    estados(tela);
    tela.querySelector("form button").disabled = tela.querySelector("textarea").disabled = on;
    tela.querySelector(".conv-status").textContent = on ? `${nome(id)} está respondendo. Se precisar da IA, o pedido passa pela fila e pode demorar.` : erro || (id === "olimpo" ? "O Olimpo pode acionar um agente de verdade ao responder." : "");
  }
  async function enviar(id) {
    const msg = String(texto[id] || "").trim();
    if (!msg || enviando[id]) return;
    enviando[id] = { msg, t: Date.now() }; texto[id] = "";
    const caixa = document.querySelector(".conv-tela .falas"), campo = document.querySelector(".conv-tela textarea");
    if (!caixa.querySelector(".fala")) caixa.innerHTML = "";
    campo.value = ""; caixa.insertAdjacentHTML("beforeend", fala(id, { papel: "user", conteudo: msg })); caixa.scrollTop = caixa.scrollHeight; travar(id);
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
