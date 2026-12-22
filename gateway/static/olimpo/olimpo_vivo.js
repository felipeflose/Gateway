// Olimpo Vivo: menu em áreas, medalhão dos agentes e a tela "Conversar com os agentes".
// Usa api, esc, go e VIEWS do panel.html. Só apresentação: não cria dado.
(function () {
  "use strict";

  // Cada aba mora em uma área, ao lado do guardião dela. Aba nova fora daqui cai em "Mais".
  const AREAS = [
    ["Ômega", ["omega", "aovivo", "overview", "arquitetura", "arquimedes"]],
    ["Olimpo", ["olimpo", "socrates", "iris", "cura", "hercules"]],
    ["Tártaro", ["tartaro", "audit", "nemesis"]],
    ["Panteão", ["panteao", "semideuses", "talos"]],
    ["Fila e Esteira", ["ai", "cerbero", "modelos", "prometeu", "esteira", "atlas", "jira", "odisseu"]],
    ["Apps e Dados", ["apps", "argos", "procs", "egide", "disco", "hestia", "bancos", "demeter", "whatsapp", "hermes", "catalog", "mnemosine"]],
  ];
  const ROSTOS = new Set(["cerbero", "odisseu", "atlas", "hestia", "egide", "hermes", "prometeu", "argos", "mnemosine", "nemesis", "arquimedes", "demeter", "socrates",
    "falador", "investigador", "pilulas", "obsidian-graph", "gateway", "mac-mini"]);

  window.menuOlimpo = function (tabs) {
    const nome = new Map(tabs), usadas = new Set(["conversar", ...AREAS.flatMap(([, ks]) => ks)]);
    const mais = tabs.map(([k]) => k).filter((k) => !usadas.has(k));
    const areas = mais.length ? [...AREAS, ["Mais", mais]] : AREAS;
    return areas.map(([area, ks]) => {
      const abas = ks.filter((k) => nome.has(k));
      return `<div class="grupo"><a href="#${abas[0]}" class="menu-topo" onclick="go('${abas[0]}')">${area}</a>` +
        `<div class="sub">${abas.map((k) => `<a href="#${k}" data-k="${k}" onclick="go('${k}')">${nome.get(k)}</a>`).join("")}</div></div>`;
    }).join("") + `<a href="#conversar" data-k="conversar" class="menu-conversar" onclick="go('conversar')">Conversar com os agentes</a>`;
  };

  /** Rosto do agente num anel da cor dele. Sem retrato, mostra o ícone que o sistema já usa. */
  window.medalhao = function (id, { nome = "", cor = "", icone = "", tam = 72 } = {}) {
    const anel = /^(#[0-9a-f]{3,8}|var\(--[\w-]+,var\(--ouro\)\))$/i.test(cor) ? cor : "var(--ouro)";
    return `<span class="medalhao" style="--cor:${anel};--tam:${tam}px">` +
      (ROSTOS.has(id) ? `<img src="/static/olimpo/rosto/${id}.jpg" alt="${esc(nome)}" loading="lazy">` : `<span aria-hidden="true">${esc(icone)}</span>`) + `</span>`;
  };

  window.abrirConversa = function (app) {
    if (app) window._semiApp = app;
    go(app ? "semideuses" : "olimpo");
  };

  // Só quem tem canal de conversa no Gateway: o Olimpo e os semideuses.
  window.VIEW_CONVERSAR = async function (v) {
    const lista = (await api("/v1/admin/semideuses")).semideuses || [];
    v.innerHTML = `<div class="card"><h3>Conversar com os agentes</h3>
      <div class="canais">
        <button class="canal" onclick="abrirConversa('')">${medalhao("olimpo", { icone: "👑", cor: "#b8862f" })}<span><b>Olimpo</b><span class="muted small">Entende o pedido e aciona o agente certo</span></span></button>
        ${lista.map((s) => `<button class="canal" data-app="${esc(s.app)}" onclick="abrirConversa(this.dataset.app)">${medalhao(s.app, s)}<span><b>${esc(s.nome)}</b><span class="muted small">${esc(s.epiteto)}<br>${esc(s.app)}</span></span></button>`).join("")}
      </div>
      ${lista.length ? "" : '<p class="muted">Semideuses: sem dados ainda.</p>'}
      <p class="muted small">Os 13 guardiões ainda não têm canal de conversa direto. Fale com eles pelo Olimpo.</p></div>`;
  };
})();
