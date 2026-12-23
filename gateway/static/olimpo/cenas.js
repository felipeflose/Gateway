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
      v.innerHTML = '<section class="palco-cheio cena-fila"><div id="fila-anim"></div></section><div id="ai-rest"></div>'; montarFila(v.querySelector("#fila-anim"));
    }
    const primeira = !v.querySelector("#ai-registros"); await original(v);
    const s = lido("/v1/ai/status") || {}, m = lido("/v1/ai/metrics"); if (primeira && v.querySelector("#ai-registros")) v.querySelector("#ai-registros").open = true;
    window.hud("ai", [[s.ollama_online == null ? null : s.ollama_online ? "online" : "fora do ar", "Ollama", s.ollama_online === false ? "ruim" : ""], [s.paused ? "pausada" : s.vram_frozen ? "congelada" : "rodando", "estado da fila"], [s.waiting == null ? null : br(s.waiting), "na fila de IA"], [m ? br((m.by_app || []).reduce((a, r) => a + Number(r.n || 0), 0)) : null, "chamadas em 24 h"]]);
  }

  // ---- Apps: Argos e os faróis em cima, cada app com o rosto do semideus dela embaixo; os cartões ficam nos Registros
  const ESTADO = (a) => (a.status === "blocked" ? ["alerta", "bloqueada"] : a.running === true ? ["vigiando", "rodando"] : a.running === false ? ["alerta", "parada"] : ["vazio", "sem processo declarado"]);
  async function apps(v, original) {
    if (!v.querySelector(".cena-apps")) v.innerHTML = '<section class="palco-cheio cena-apps"><div class="apps-fila"></div></section><div id="apps-cartoes"></div>';
    await original(v.querySelector("#apps-cartoes")); const lista = (lido("/v1/overview") || {}).apps || [], linha = v.querySelector(".apps-fila"); if (!linha) return;      // a aba mudou enquanto a resposta vinha
    const links = APP_LINKS.map(([id, , url]) => [id, url]), nomes = window.NOMES_AGENTES || {}, fora = links.filter(([id]) => !lista.some((a) => a.name === id));
    const peca = (id, nome, tipo, texto, url) => `<article class="app-peca" data-id="${esc(id)}" data-estado="${tipo}">${medalhao(id, { icone: String(nome)[0].toUpperCase() })}<b>${esc(nome)}</b>${texto ? `<span class="om-estado">${texto}</span>` : ""}${url ? `<a href="${esc(url)}" target="_blank" rel="noopener">Abrir${nomes[id] ? ` ${esc(nomes[id])}` : ""}</a>` : ""}</article>`;
    const html = lista.map((a) => peca(a.name, a.name, ...ESTADO(a), (links.find(([id]) => id === a.name) || [])[1])).join("") + fora.map(([id, url]) => peca(id, id, "vazio", "", url)).join("");
    if (linha._html !== html) { linha._html = html; linha.innerHTML = html; }
    const n = (f) => lista.filter(f).length; window.hud("apps", [[`${n((a) => a.running === true)}/${n((a) => a.running != null)}`, "apps de pé"], [n((a) => a.running === false), "paradas", n((a) => a.running === false) ? "ruim" : ""], [n((a) => a.running == null), "sem processo declarado"], [n((a) => a.status === "blocked"), "bloqueadas"]]);
  }
  /** As abas da Fila e das Apps continuam as do panel.html: aqui só ganham a cena em volta. */
  window.vestirCenas = function () { if (VIEWS.ai._cena) return; for (const [k, f] of [["ai", fila], ["apps", apps]]) { const o = VIEWS[k].bind(VIEWS); VIEWS[k] = (v) => f(v, o); VIEWS[k]._cena = true; } };
})();
