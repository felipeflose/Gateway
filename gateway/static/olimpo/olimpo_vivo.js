// Olimpo Vivo: menu em áreas e medalhão dos agentes.
// Usa esc e go do panel.html. Só apresentação: não cria dado.
(function () {
  "use strict";

  // Cada aba mora em uma área limpa: visão geral, comando (Olimpo), os 15 Guardiões, os 6 Semideuses, Tártaro e operação sem agentes misturados.
  const AREAS = [
    ["Ômega", ["omega", "constelacao", "aovivo", "overview", "arquitetura", "relacoes"]],
    ["Olimpo", ["olimpo", "zeus", "horai", "iris", "cura", "hercules"]],
    ["Guardiões", ["panteao", "cerbero", "prometeu", "atlas", "odisseu", "argos", "egide", "hestia", "demeter", "hermes", "mnemosine", "arquimedes", "socrates", "nemesis", "jano", "caronte"]],
    ["Semideuses", ["semideuses", "talos"]],
    ["Tártaro", ["tartaro"]],
    ["Fila & Esteira", ["ai", "modelos", "esteira", "jira"]],
    ["Sistema", ["apps", "procs", "disco", "bancos", "whatsapp", "catalog", "audit"]],
  ];
  const GUARDIOES_BLOCOS = [
    ["Fila & Esteira", ["cerbero", "prometeu", "atlas", "odisseu"]],
    ["Apps & Dados", ["argos", "egide", "hestia", "demeter", "hermes", "mnemosine"]],
    ["Governança & Portas", ["arquimedes", "socrates", "nemesis", "jano", "caronte"]],
  ];
  const SEMIDEUSES_MENU = [
    ["falador", "Orfeu", "Falador"],
    ["investigador", "Perseu", "Investigador"],
    ["pilulas", "Pégaso", "Pílulas"],
    ["obsidian-graph", "Dédalo", "Obsidian"],
    ["gateway", "Quíron", "Gateway"],
    ["mac-mini", "Talos", "Mac mini"],
  ];
  const PAPEIS_AGENTE = {
    olimpo: "Master Orquestrador", zeus: "Soberano e decisões", horai: "Janelas e horários",
    iris: "Mensageira prioritária", cura: "Templo de Cura (playbooks)", hercules: "Autocura em código",
    cerbero: "Fila de IA e RAM", prometeu: "Modelos e arsenal", atlas: "Esteira SDLC", odisseu: "Jira e specs SDD",
    argos: "Saúde das apps", egide: "Segurança e processos", hestia: "Disco e SSD", demeter: "Bancos PostgreSQL",
    hermes: "WhatsApp e canais", mnemosine: "Catálogo OpenMetadata",
    arquimedes: "Arquitetura viva", socrates: "KPIs e maturidade", nemesis: "Auditoria e equilíbrio",
    jano: "Porteiro QA → Prod", caronte: "Travessia e erros",
  };
  const APOIO_AGENTES = [
    ["jano", "jano", "Ariadne & Limentino", "Fio dos pedidos · dev/QA"],
    ["iolau", "hercules", "Iolau", "Escudeiro do Hércules"],
    ["conselho_n2", "panteao", "Conselho N2 (15)", "Parceiros N2 via agy"],
    ["oraculo_n3", "tartaro", "Oráculo N3", "Escalonamento claude-code"],
  ];
  const ROSTOS = new Set(["cerbero", "odisseu", "atlas", "hestia", "egide", "hermes", "prometeu", "argos", "mnemosine", "nemesis", "arquimedes", "demeter", "socrates", "jano", "caronte",
    "falador", "investigador", "pilulas", "obsidian-graph", "gateway", "mac-mini"]);
  /** Quem só mora no Ômega: autônomos, camadas, lugares e o N2 de cada guardião. Sem retrato aqui, não entra na constelação. */
  const OMEGA = new Set(["hercules", "hercules_perf", "cura", "iolau", "tartaro", "olimpo", "conselho_n2", "oraculo_n3",
    "zeus", "platao", "euclides", "artemis", "apolo", "clio", "persefone", "hefesto", "hades", "metis", "temis", "atena", "dike", "hecate", "erebo"]);
  window.temRetrato = (id) => ROSTOS.has(id) || OMEGA.has(id);

  const corAg = (id) => `var(--ag-${id},var(--bronze))`;
  const dotAg = (id) => `<i class="sub-dot" style="--cor:${corAg(id)}" aria-hidden="true"></i>`;
  const linkAg = (k, label, id = k) => `<a href="#${k}" data-k="${k}" onclick="go('${k}')">${dotAg(id)}${esc(label)}</a>`;

  function itemDiretorio(id, nome, papel, acao, attrs) {
    const foto = window.temRetrato(id)
      ? `<img src="/static/olimpo/rosto/${esc(id)}.jpg" alt="" loading="lazy">`
      : `<span class="ag-sigla" aria-hidden="true">${esc(nome[0])}</span>`;
    return `<button type="button" class="ag-item" ${attrs} style="--cor:${corAg(id)}" onclick="${acao}">` +
      `<span class="ag-rosto">${foto}</span><span><b>${esc(nome)}</b><small>${esc(papel)}</small></span></button>`;
  }

  function montarPainelAgentes(nome) {
    let el = document.getElementById("painel-agentes");
    if (!el) {
      el = document.createElement("aside");
      el.id = "painel-agentes";
      el.hidden = true;
      el.setAttribute("aria-label", "Todos os agentes do Gateway");
      document.getElementById("app").append(el);
    }
    const olimpo = ["olimpo", "zeus", "horai", "iris", "cura", "hercules"].filter((k) => nome.has(k));
    const secaoOlimpo = olimpo.map((k) => itemDiretorio(k, nome.get(k), PAPEIS_AGENTE[k] || "", `irDoPainel('${k}')`, `data-k="${k}"`)).join("");
    const secaoGuardioes = GUARDIOES_BLOCOS.map(([sub, ks]) =>
      `<div class="ag-sub"><h4>${esc(sub)} <em>(${ks.length})</em></h4><div class="ag-grade">` +
      ks.filter((k) => nome.has(k)).map((k) => itemDiretorio(k, nome.get(k), PAPEIS_AGENTE[k] || "", `irDoPainel('${k}')`, `data-k="${k}"`)).join("") +
      `</div></div>`
    ).join("");
    const secaoSemi = SEMIDEUSES_MENU.map(([app, nm, proj]) => {
      const ehTalos = app === "mac-mini";
      return itemDiretorio(app, nm, proj, ehTalos ? "irDoPainel('talos')" : `irSemideus('${app}')`, ehTalos ? 'data-k="talos"' : `data-semi="${app}"`);
    }).join("");
    const secaoApoio = APOIO_AGENTES.map(([id, destino, nm, papel]) =>
      itemDiretorio(id, nm, papel, `irDoPainel('${destino}')`, `data-apoio="${id}"`)
    ).join("");
    el.innerHTML = `<div class="ag-miolo">
      <div class="ag-topo"><h3>Todos os agentes do Gateway</h3>
        <div class="ag-atalhos"><button type="button" onclick="irDoPainel('panteao')">Galeria do Panteão</button><button type="button" onclick="irDoPainel('semideuses')">Casa dos Semideuses</button><button type="button" onclick="irDoPainel('omega')">Constelação Ômega</button><button type="button" class="ag-fechar" onclick="fecharMenuAgentes()" aria-label="Fechar painel de agentes">Fechar</button></div>
      </div>
      <div class="ag-colunas">
        <section class="ag-sec ag-sec-olimpo"><h3>Olimpo · Comando &amp; Autônomos <em>(${olimpo.length})</em></h3><div class="ag-grade">${secaoOlimpo}</div></section>
        <section class="ag-sec ag-sec-guardioes"><h3>Guardiões · Panteão N1 <em>(15)</em></h3><div class="ag-subs">${secaoGuardioes}</div></section>
        <section class="ag-sec ag-sec-semi"><h3>Semideuses · Apps &amp; Mac <em>(${SEMIDEUSES_MENU.length})</em></h3><div class="ag-grade">${secaoSemi}</div>
          <h3 class="ag-apoio-tit">Apoio &amp; Escalonamento <em>(${APOIO_AGENTES.length})</em></h3><div class="ag-grade">${secaoApoio}</div>
        </section>
      </div>
    </div>`;
  }

  function marcarAtivosMenu() {
    const semi = tab === "semideuses" ? (window._semiSel || "") : "";
    document.querySelectorAll("#nav .sub a[data-semi]").forEach((a) => a.classList.toggle("on", semi === a.dataset.semi));
    if (semi) {
      const todos = document.querySelector('#nav .sub a[data-k="semideuses"]');
      if (todos) todos.classList.remove("on");
    }
    const p = document.getElementById("painel-agentes");
    if (p) {
      p.querySelectorAll(".ag-item[data-k]").forEach((b) => b.classList.toggle("on", b.dataset.k === tab));
      p.querySelectorAll(".ag-item[data-semi]").forEach((b) => b.classList.toggle("on", semi === b.dataset.semi));
    }
  }

  window.fecharMenuAgentes = function () {
    const p = document.getElementById("painel-agentes"), b = document.querySelector("#nav .menu-agentes");
    if (p) p.hidden = true;
    if (b) { b.classList.remove("on"); b.setAttribute("aria-expanded", "false"); }
  };
  window.toggleMenuAgentes = function () {
    const p = document.getElementById("painel-agentes"), b = document.querySelector("#nav .menu-agentes");
    if (!p) return;
    const abrir = p.hidden;
    p.hidden = !abrir;
    if (b) { b.classList.toggle("on", abrir); b.setAttribute("aria-expanded", String(abrir)); }
    if (abrir) marcarAtivosMenu();
  };
  window.irDoPainel = function (k) {
    window._semiSel = "";
    window.fecharMenuAgentes();
    go(k);
  };
  window.irSemideus = function (app) {
    window.fecharMenuAgentes();
    if (app === "mac-mini") { window._semiSel = ""; return go("talos"); }
    window._semiSel = app;
    window._semiApp = app;
    window._semiMatDim = "ALL";
    if (window.focarSemi) window.focarSemi(app);
    if (tab === "semideuses") {
      marcarAtivosMenu();
      render(true);
    } else {
      go("semideuses");
    }
  };
  document.addEventListener("keydown", (ev) => { if (ev.key === "Escape") window.fecharMenuAgentes(); });
  document.addEventListener("click", (ev) => {
    const p = document.getElementById("painel-agentes");
    if (!p || p.hidden) return;
    if (!p.contains(ev.target) && !ev.target.closest(".menu-agentes")) window.fecharMenuAgentes();
  });

  window.menuOlimpo = function (tabs) {
    const nome = new Map(tabs.map(([k, n]) => [k, n.replace(/^[^\p{L}]+(?=\p{L}{2})/u, "").replace(/^Ω /, "")])), usadas = new Set(["conversar", ...AREAS.flatMap(([, ks]) => ks)]);
    const mais = tabs.map(([k]) => k).filter((k) => !usadas.has(k));
    const areas = mais.length ? [...AREAS, ["Mais", mais]] : AREAS;
    montarPainelAgentes(nome);
    return areas.map(([area, ks]) => {
      const abas = ks.filter((k) => nome.has(k));
      let subHtml = "";
      if (area === "Guardiões") {
        const blocos = GUARDIOES_BLOCOS.map(([, gks]) => gks.filter((k) => nome.has(k)).map((k) => linkAg(k, nome.get(k))).join("")).join('<i class="sub-sep" aria-hidden="true"></i>');
        subHtml = `<a href="#panteao" data-k="panteao" onclick="go('panteao')">Panteão</a><i class="sub-sep" aria-hidden="true"></i>${blocos}`;
      } else if (area === "Semideuses") {
        const linksSemi = SEMIDEUSES_MENU.map(([app, nm, proj]) => app === "mac-mini"
          ? `<a href="#talos" data-k="talos" title="${esc(proj)}" onclick="window._semiSel='';go('talos')">${dotAg(app)}${esc(nm)}</a>`
          : `<a href="#semideuses" data-semi="${app}" title="${esc(proj)}" onclick="irSemideus('${app}');return false">${dotAg(app)}${esc(nm)}</a>`).join("");
        subHtml = `<a href="#semideuses" data-k="semideuses" onclick="window._semiSel='';if(window.focarSemi)window.focarSemi(null);go('semideuses')">Todos</a><i class="sub-sep" aria-hidden="true"></i>${linksSemi}`;
      } else if (area === "Olimpo") {
        subHtml = abas.map((k) => linkAg(k, nome.get(k))).join("");
      } else {
        subHtml = abas.map((k) => `<a href="#${k}" data-k="${k}" onclick="go('${k}')">${esc(nome.get(k))}</a>`).join("");
      }
      const clsSub = area === "Guardiões" ? "sub sub-denso" : "sub";
      const clickTopo = area === "Semideuses" ? "window._semiSel='';if(window.focarSemi)window.focarSemi(null);go('semideuses')" : `go('${abas[0]}')`;
      return `<div class="grupo"><a href="#${abas[0]}" class="menu-topo" onclick="${clickTopo}">${esc(area)}</a>` +
        `<div class="${clsSub}">${subHtml}</div></div>`;
    }).join("") + `<div class="menu-acoes"><button type="button" class="menu-agentes" aria-expanded="false" aria-controls="painel-agentes" onclick="toggleMenuAgentes()" title="Ver todos os agentes separados por categoria">Agentes</button>` +
      `<a href="#conversar" data-k="conversar" class="menu-conversar" onclick="go('conversar')" title="Conversar com os agentes">Conversar</a></div>`;
  };

  /** Troca de tela: a anterior sai na hora, o mármore segura o lugar e a nova entra em 300 ms. O tema só troca valores (tokens.css). */
  let troca = 0;
  /** Telas de janela inteira: o esqueleto já nasce com o mesmo menu delas, e o cabeçalho não pula. */
  window.temPalco = () => ["omega", "olimpo", "semideuses", "tartaro", "panteao", "ai", "apps", "conversar"].includes(tab);
  window.trocarTela = async function () {
    if (tab !== "semideuses") window._semiSel = "";
    window.fecharMenuAgentes(); marcarAtivosMenu();
    const v = document.getElementById("view"), minha = ++troca; document.getElementById("app").classList.remove("registros"); scrollTo(0, 0); window.telaFalhou(null);
    window.vestirCenas(); window.limparRodape(); window.pintarSelo(); document.documentElement.dataset.tema = tab === "tartaro" ? "escuro" : "claro";
    v.classList.remove("chega"); v.setAttribute("aria-busy", "true");
    v.querySelectorAll("*").forEach((e) => { if (e._desmontar) e._desmontar(); }); v.innerHTML = window.esqueleto();
    const chegar = () => { if (minha !== troca || !v.hasAttribute("aria-busy")) return; v.removeAttribute("aria-busy"); void v.offsetWidth; v.classList.add("chega"); setTimeout(() => { if (minha === troca) v.classList.remove("chega"); }, 320); };
    const pronto = render(true); if (!v.querySelector(".esqueleto")) chegar();      // a tela que já se desenhou entra agora; os dados pintam por cima
    await pronto; if (minha !== troca) return; chegar();
    if (window._abrirDepois) { window._abrirDepois = false; window.abrirRegistros(); }
  };

  // ---- palco: nas cinco telas novas a cena ocupa a janela inteira e o menu flutua por cima.
  // O que é tabela, filtro ou controle continua existindo, guardado até alguém pedir.
  window.abrirRegistros = function (alvo) {
    if (!alvo && tab === "conversar") { window._abrirDepois = true; return go("olimpo"); }      // a conversa não tem tabela própria: os registros dela são os do Olimpo
    const app = document.getElementById("app"), abre = alvo ? true : !app.classList.contains("registros"); app.classList.toggle("registros", abre);
    const no = alvo ? document.querySelector(alvo) : document.querySelector(".palco-cheio"); if (!no) return;
    scrollTo({ top: abre ? (alvo ? no.getBoundingClientRect().top + scrollY - 150 : no.offsetHeight - 60) : 0, behavior: window.Palco.parado() ? "auto" : "smooth" });
  };
  /** Onde a figura está na imagem da cena de cada agente (0 a 1): o nicho e a conversa enquadram por aqui. */
  const FOCO = { argos: 0.76, arquimedes: 0.74, atlas: 0.7, cerbero: 0.66, demeter: 0.68, egide: 0.71, falador: 0.69, gateway: 0.66, hermes: 0.76, hestia: 0.76, investigador: 0.68, jano: 0.66, caronte: 0.66, "mac-mini": 0.76, mnemosine: 0.7, nemesis: 0.76, "obsidian-graph": 0.76, odisseu: 0.77, pilulas: 0.72, prometeu: 0.78, socrates: 0.77 };
  window.enquadre = (id, larg = 0.33) => `${Math.max(0, Math.min(100, (((FOCO[id] ?? 0.5) - larg / 2) / (1 - larg)) * 100)).toFixed(1)}%`;
  window.focoDe = (id) => `${((FOCO[id] ?? 0.5) * 100).toFixed(0)}%`;
  window.temCena = (id) => ROSTOS.has(id);

  /** Estela: a pedra que se ergue ao tocar num agente. Só mostra o que os endpoints já disseram. */
  window.abrirEstela = function (id, cat, nome, abrirMais) {
    const vivo = window._olimpoVivo, pan = (vivo && vivo.panteao()) || {}, a = (pan.agentes || []).find((x) => x.id === id), s = (pan.semideuses || []).find((x) => x.app === id), e = vivo ? vivo.estado(id, cat) : { texto: "" }, n = vivo ? vivo.tarefas(id, cat) : 0;
    const linhas = [a && a.nota_slos_pct != null && [`${a.nota_slos_pct}%`, "das metas"], a && (a.metricas || {}).n2_pendentes != null && [a.metricas.n2_pendentes, "esperando o N2"], s && (s.saude || {}).erros_ativos != null && [s.saude.erros_ativos, "erros ativos"], [n, "tarefas na fila"]].filter(Boolean);
    let d = document.getElementById("estela"); if (!d) { d = document.createElement("dialog"); d.id = "estela"; document.body.append(d); d.addEventListener("click", (ev) => { if (ev.target === d) d.close(); }); }
    d.style.setProperty("--cor", `var(--ag-${/^[\w-]+$/.test(id) ? id : "x"},var(--bronze))`);
    d.innerHTML = `${temRetrato(id) ? `<img src="/static/olimpo/cena/${id}.jpg" alt="" style="object-position:${enquadre(id, 0.4)} 50%">` : ""}<div><h2>${esc(nome)}</h2><p>${esc((a || s || {}).epiteto || "")}</p><p class="est-estado">${esc(e.texto || "sem dados ainda")}</p><dl>${linhas.map(([v, r]) => `<div><dd class="lapidado">${esc(v)}</dd><dt>${r}</dt></div>`).join("")}</dl><nav><button type="button" class="selo" data-a="fala">Conversar</button><button type="button" data-a="mais">Ver tudo dele</button><button type="button" data-a="fecha">Fechar</button></nav></div>`;
    const ir = (f) => () => { d.close(); f(); };
    d.querySelector("[data-a=fala]").onclick = ir(() => window.abrirConversa(ROSTOS.has(id) ? id : "olimpo")); d.querySelector("[data-a=fecha]").onclick = ir(() => {});
    d.querySelector("[data-a=mais]").onclick = ir(abrirMais || (() => window.abrirAgente(id)));
    d.showModal();
  };

  /** Barra segmentada: a mesma em todas as telas. `v` de 0 a 1. */
  window.barra = (v, cor = "") => `<span class="barra" aria-hidden="true"><i style="--v:${Math.max(0, Math.min(1, Number(v) || 0)).toFixed(3)}${cor ? `;--cor-barra:${cor}` : ""}"></i></span>`;
  /** Rosto do agente num anel com a cor do estado dele. Sem retrato, mostra o ícone que o sistema já usa. */
  window.medalhao = function (id, { nome = "", cor = "", icone = "", tam = 48 } = {}) {
    const anel = /^(#[0-9a-f]{3,8}|var\(--[\w-]+,var\(--bronze\)\))$/i.test(cor) ? cor : "var(--bronze)";
    return `<span class="medalhao" style="--cor:${anel};--tam:${tam}px">` +
      (temRetrato(id) ? `<img src="/static/olimpo/rosto/${id}.jpg" alt="${esc(nome)}" loading="lazy">` : `<span aria-hidden="true">${esc(icone)}</span>`) + `</span>`;
  };
})();
