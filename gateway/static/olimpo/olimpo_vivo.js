// Olimpo Vivo: menu em áreas e medalhão dos agentes.
// Usa esc e go do panel.html. Só apresentação: não cria dado.
(function () {
  "use strict";

  // Cada aba mora em uma área, ao lado do guardião dela. Aba nova fora daqui cai em "Mais".
  const AREAS = [
    ["Ômega", ["omega", "aovivo", "overview", "arquitetura", "arquimedes"]],
    ["Olimpo", ["olimpo", "socrates", "iris", "cura", "hercules"]],
    ["Semideuses", ["semideuses", "talos"]],
    ["Tártaro", ["tartaro", "audit", "nemesis"]],
    ["Panteão", ["panteao"]],
    ["Fila e Esteira", ["ai", "cerbero", "modelos", "prometeu", "esteira", "atlas", "jira", "odisseu"]],
    ["Apps e Dados", ["apps", "argos", "procs", "egide", "disco", "hestia", "bancos", "demeter", "whatsapp", "hermes", "catalog", "mnemosine"]],
  ];
  const ROSTOS = new Set(["cerbero", "odisseu", "atlas", "hestia", "egide", "hermes", "prometeu", "argos", "mnemosine", "nemesis", "arquimedes", "demeter", "socrates",
    "falador", "investigador", "pilulas", "obsidian-graph", "gateway", "mac-mini"]);

  window.menuOlimpo = function (tabs) {
    const nome = new Map(tabs.map(([k, n]) => [k, n.replace(/^[^\p{L}]+(?=\p{L}{2})/u, "").replace(/^Ω /, "")])), usadas = new Set(["conversar", ...AREAS.flatMap(([, ks]) => ks)]);
    const mais = tabs.map(([k]) => k).filter((k) => !usadas.has(k));
    const areas = mais.length ? [...AREAS, ["Mais", mais]] : AREAS;
    return areas.map(([area, ks]) => {
      const abas = ks.filter((k) => nome.has(k));
      return `<div class="grupo"><a href="#${abas[0]}" class="menu-topo" onclick="go('${abas[0]}')">${area}</a>` +
        `<div class="sub">${abas.map((k) => `<a href="#${k}" data-k="${k}" onclick="go('${k}')">${nome.get(k)}</a>`).join("")}</div></div>`;
    }).join("") + `<a href="#conversar" data-k="conversar" class="menu-conversar" onclick="go('conversar')">Conversar com os agentes</a>`;
  };

  /** Troca de tela: a anterior sai na hora, o mármore segura o lugar e a nova entra com os medalhões em cascata. */
  let troca = 0;
  /** Telas de janela inteira: o esqueleto já nasce com o mesmo menu delas, e o cabeçalho não pula. */
  window.temPalco = () => ["omega", "olimpo", "semideuses", "tartaro", "panteao", "conversar"].includes(tab);
  window.trocarTela = async function () {
    const v = document.getElementById("view"), minha = ++troca; document.getElementById("app").classList.remove("registros"); scrollTo(0, 0);
    v.classList.remove("chega"); v.setAttribute("aria-busy", "true");
    v.querySelectorAll("*").forEach((e) => { if (e._desmontar) e._desmontar(); }); v.innerHTML = window.esqueleto();
    await render(true);
    if (minha !== troca) return;
    v.removeAttribute("aria-busy"); void v.offsetWidth; v.classList.add("chega");
    v.querySelectorAll("#omCena .om-ag,.cons-ag,.conv-ag").forEach((b, i) => b.style.setProperty("--i", i));
    setTimeout(() => { if (minha === troca) v.classList.remove("chega"); }, 1800);
  };

  // ---- palco: nas cinco telas novas a cena ocupa a janela inteira e o menu flutua por cima.
  // O que é tabela, filtro ou controle continua existindo, guardado até alguém pedir.
  window.botaoRegistros = (rotulo) => `<button type="button" class="abre-registros" onclick="abrirRegistros()">${rotulo}</button>`;
  window.abrirRegistros = function (alvo) {
    const app = document.getElementById("app"), abre = alvo ? true : !app.classList.contains("registros"); app.classList.toggle("registros", abre);
    const no = alvo ? document.querySelector(alvo) : document.querySelector(".palco-cheio"); if (!no) return;
    scrollTo({ top: abre ? (alvo ? no.getBoundingClientRect().top + scrollY - 150 : no.offsetHeight - 60) : 0, behavior: window.Palco.parado() ? "auto" : "smooth" });
  };
  addEventListener("load", () => {
    const h = document.querySelector("#app>header"), mede = () => document.documentElement.style.setProperty("--topo", `${h.offsetHeight}px`);
    if (window.ResizeObserver) new ResizeObserver(mede).observe(h); mede();
  });
  /** Onde a figura está na imagem da cena de cada agente (0 a 1): o nicho e a conversa enquadram por aqui. */
  const FOCO = { argos: 0.76, arquimedes: 0.74, atlas: 0.7, cerbero: 0.66, demeter: 0.68, egide: 0.71, falador: 0.69, gateway: 0.66, hermes: 0.76, hestia: 0.76, investigador: 0.68, "mac-mini": 0.76, mnemosine: 0.7, nemesis: 0.76, "obsidian-graph": 0.76, odisseu: 0.77, pilulas: 0.72, prometeu: 0.78, socrates: 0.77 };
  window.enquadre = (id, larg = 0.33) => `${Math.max(0, Math.min(100, (((FOCO[id] ?? 0.5) - larg / 2) / (1 - larg)) * 100)).toFixed(1)}%`;
  window.focoDe = (id) => `${((FOCO[id] ?? 0.5) * 100).toFixed(0)}%`;
  window.temCena = (id) => ROSTOS.has(id);

  /** Estela: a pedra que se ergue ao tocar num agente. Só mostra o que os endpoints já disseram. */
  window.abrirEstela = function (id, cat, nome, abrirMais) {
    const vivo = window._olimpoVivo, pan = (vivo && vivo.panteao()) || {}, a = (pan.agentes || []).find((x) => x.id === id), s = (pan.semideuses || []).find((x) => x.app === id), e = vivo ? vivo.estado(id, cat) : { texto: "" }, n = vivo ? vivo.tarefas(id, cat) : 0;
    const linhas = [a && a.nota_slos_pct != null && [`${a.nota_slos_pct}%`, "das metas"], a && (a.metricas || {}).n2_pendentes != null && [a.metricas.n2_pendentes, "esperando o N2"], s && (s.saude || {}).erros_ativos != null && [s.saude.erros_ativos, "erros ativos"], [n, "tarefas na fila"]].filter(Boolean);
    let d = document.getElementById("estela"); if (!d) { d = document.createElement("dialog"); d.id = "estela"; document.body.append(d); d.addEventListener("click", (ev) => { if (ev.target === d) d.close(); }); }
    d.style.setProperty("--cor", `var(--ag-${/^[\w-]+$/.test(id) ? id : "x"},var(--ouro))`);
    d.innerHTML = `${ROSTOS.has(id) ? `<img src="/static/olimpo/cena/${id}.jpg" alt="" style="object-position:${enquadre(id, 0.4)} 50%">` : ""}<div><h2>${esc(nome)}</h2><p>${esc((a || s || {}).epiteto || "")}</p><p class="est-estado">${esc(e.texto || "sem dados ainda")}</p><dl>${linhas.map(([v, r]) => `<div><dd class="lapidado">${esc(v)}</dd><dt>${r}</dt></div>`).join("")}</dl><nav><button type="button" class="selo" data-a="fala">Conversar</button><button type="button" data-a="mais">Ver tudo dele</button><button type="button" data-a="fecha">Fechar</button></nav></div>`;
    const ir = (f) => () => { d.close(); f(); };
    d.querySelector("[data-a=fala]").onclick = ir(() => window.abrirConversa(ROSTOS.has(id) ? id : "olimpo")); d.querySelector("[data-a=fecha]").onclick = ir(() => {});
    d.querySelector("[data-a=mais]").onclick = ir(abrirMais || (() => window.abrirAgente(id)));
    d.showModal();
  };

  /** Rosto do agente num anel da cor dele. Sem retrato, mostra o ícone que o sistema já usa. */
  window.medalhao = function (id, { nome = "", cor = "", icone = "", tam = 72 } = {}) {
    const anel = /^(#[0-9a-f]{3,8}|var\(--[\w-]+,var\(--ouro\)\))$/i.test(cor) ? cor : "var(--ouro)";
    return `<span class="medalhao" style="--cor:${anel};--tam:${tam}px">` +
      (ROSTOS.has(id) ? `<img src="/static/olimpo/rosto/${id}.jpg" alt="${esc(nome)}" loading="lazy">` : `<span aria-hidden="true">${esc(icone)}</span>`) + `</span>`;
  };
})();
