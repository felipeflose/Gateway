// Olimpo Vivo: menu em áreas e medalhão dos agentes.
// Usa esc e go do panel.html. Só apresentação: não cria dado.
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

  /** Troca de tela: a anterior fica apagada até a nova estar pronta, e a nova entra com os medalhões em cascata. */
  let troca = 0;
  window.trocarTela = async function () {
    const v = document.getElementById("view"), minha = ++troca;
    v.classList.remove("chega"); v.classList.add("saindo"); v.setAttribute("aria-busy", "true");
    if (!v.innerHTML.trim()) v.innerHTML = '<p class="muted">Carregando…</p>';
    await render(true);
    if (minha !== troca) return;
    v.classList.remove("saindo"); v.removeAttribute("aria-busy"); void v.offsetWidth; v.classList.add("chega");
    v.querySelectorAll("#omCena .om-ag,.cons-ag,.conv-ag").forEach((b, i) => b.style.setProperty("--i", i));
    setTimeout(() => { if (minha === troca) v.classList.remove("chega"); }, 1800);
  };

  /** Rosto do agente num anel da cor dele. Sem retrato, mostra o ícone que o sistema já usa. */
  window.medalhao = function (id, { nome = "", cor = "", icone = "", tam = 72 } = {}) {
    const anel = /^(#[0-9a-f]{3,8}|var\(--[\w-]+,var\(--ouro\)\))$/i.test(cor) ? cor : "var(--ouro)";
    return `<span class="medalhao" style="--cor:${anel};--tam:${tam}px">` +
      (ROSTOS.has(id) ? `<img src="/static/olimpo/rosto/${id}.jpg" alt="${esc(nome)}" loading="lazy">` : `<span aria-hidden="true">${esc(icone)}</span>`) + `</span>`;
  };
})();
