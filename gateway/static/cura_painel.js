// ⚕️ Aba "Asclépio" do painel do Gateway (fonte: gateway/cura.py, rotas em gateway/cura_painel.py).
// O palco animado fica em cima (mito_anim.js, cena "cura"); aqui embaixo vão o estado, a triagem do Zeus e o histórico.
// Usa as funções do painel (api, post, act, esc, ago, toast, render), que existem quando a aba é desenhada.
(function () {
  const ETAPAS = [
    ["asclepio", "⚕️", "Asclépio", "analisa", "Lê o manual, os erros no Tártaro e as reclamações do Sócrates e diz as causas, com prova."],
    ["palamedes", "⚖️", "Palamedes", "confirma", "Só deixa passar a regra que a prova sustenta e que um modelo pequeno consegue seguir."],
    ["mentor", "📜", "Mentor", "executa", "Reescreve o manual com as regras confirmadas, em até 2.400 caracteres."],
  ];
  const ST = {
    aplicada: ["var(--accent)", "🩺 em observação", "Manual novo no lugar. Em 1 dia o placar diz se fica."],
    mantida: ["var(--ok)", "💚 curado", "O placar melhorou: o manual novo ficou."],
    revertida: ["#7c3aed", "↩️ voltou o antigo", "O placar piorou: o manual antigo voltou sozinho."],
    piorou: ["var(--bad)", "📈 piorou", "O placar piorou, mas alguém editou o manual depois: a edição ficou."],
    recusada: ["var(--warn)", "🚫 recusado", "Palamedes não achou prova: o manual não mudou."],
    erro: ["var(--bad)", "🌋 erro", "Deu erro e foi para o Tártaro."],
  };
  const NOMES = { cerbero: "Cérbero", atlas: "Atlas", odisseu: "Odisseu", hestia: "Héstia", egide: "Égide", hermes: "Hermes", argos: "Argos", mnemosine: "Mnemósine", nemesis: "Nêmesis", arquimedes: "Arquimedes", demeter: "Deméter", prometeu: "Prometeu", socrates: "Sócrates", olimpo: "Zeus", semideus: "Semideus", semideuses: "Semideus", conselho_n2: "Conselho N2" };
  const nome = (a) => NOMES[a] || (a ? a.charAt(0).toUpperCase() + a.slice(1) : "-");
  const mil = (n) => (n == null ? "-" : Math.round(n).toLocaleString("pt-BR"));
  const hora = (ts) => new Date(ts * 1000).toLocaleString("pt-BR", { weekday: "short", hour: "2-digit", minute: "2-digit" });
  const lista = (xs, cls = "") => (xs && xs.length ? `<ul class="small ${cls}" style="margin:4px 0 0;padding-left:18px">${xs.map((x) => `<li>${x}</li>`).join("")}</ul>` : "");
  window._curaAbertas = window._curaAbertas || new Set();
  window._curaManuais = window._curaManuais || {};

  // diferença linha a linha (LCS): o que saiu em vermelho, o que entrou em verde
  function diff(a, b) {
    const A = (a || "").split("\n"), B = (b || "").split("\n"), n = A.length, m = B.length;
    const L = Array.from({ length: n + 1 }, () => new Array(m + 1).fill(0));
    for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) L[i][j] = A[i] === B[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
    const out = []; let i = 0, j = 0;
    while (i < n || j < m) {
      if (i < n && j < m && A[i] === B[j]) { out.push([" ", A[i]]); i++; j++; }
      else if (j < m && (i >= n || L[i][j + 1] >= L[i + 1][j])) { out.push(["+", B[j]]); j++; }
      else { out.push(["-", A[i]]); i++; }
    }
    return out.map(([k, t]) => `<div style="white-space:pre-wrap;padding:0 6px;${k === "+" ? "background:rgba(18,128,92,.14);color:var(--ok)" : k === "-" ? "background:rgba(192,16,72,.12);color:var(--bad);text-decoration:line-through" : "color:var(--muted)"}">${k} ${esc(t) || "&nbsp;"}</div>`).join("");
  }

  window.curaAbrir = function (id) {
    const s = window._curaAbertas; s.has(id) ? s.delete(id) : s.add(id); render(true);
  };
  window.curaManual = async function (id) {
    if (window._curaManuais[id]) { delete window._curaManuais[id]; render(true); return; }
    try { window._curaManuais[id] = await api(`/v1/admin/cura/${encodeURIComponent(id)}`); window._curaAbertas.add(id); render(true); }
    catch (e) { toast("Manual: " + e.message); }
  };
  window.curaChamar = function (pac) {
    act("Chamar os três", () => post("/v1/admin/cura/rodar"),
      `Chamar Asclépio, Palamedes e Mentor agora para ${nome(pac)}?\n\nSão 3 chamadas à NVIDIA (o agy só entra se ela falhar). Se o manual mudar, em 1 dia o placar diz se ele fica.`);
  };

  function passos(and, ult) {
    // ao vivo: a etapa de agora; parado: como terminou a última
    const idx = and ? ETAPAS.findIndex((e) => e[0] === and.etapa) : -1;
    const fim = !and && ult ? ult.status : null;
    const errou = fim === "erro" ? (ult.etapa_erro || "asclepio") : null;
    const parou = fim === "recusada" ? "palamedes" : errou;
    return `<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-top:10px">${ETAPAS.map(([id, ico, nm, papel, txt], k) => {
      let cor = "var(--line)", rot = "aguardando", bg = "var(--card)";
      if (and) { if (k < idx) { cor = "var(--ok)"; rot = "✓ feito"; } else if (k === idx) { cor = "var(--accent)"; rot = `<span class="dot ok pulse"></span>trabalhando há ${ago(and.desde)}`; bg = "var(--chip)"; } }
      else if (fim) {
        const kp = parou ? ETAPAS.findIndex((e) => e[0] === parou) : 3;
        if (k < kp) { cor = "var(--ok)"; rot = "✓ feito"; }
        else if (k === kp) { cor = fim === "erro" ? "var(--bad)" : "var(--warn)"; rot = fim === "erro" ? "🌋 deu erro" : "🚫 recusou"; }
        else rot = "não chegou";
      }
      return `<div style="border:2px solid ${cor};border-radius:12px;padding:10px;background:${bg}">
        <div style="display:flex;justify-content:space-between;align-items:center"><b style="font-size:15px">${ico} ${nm}</b><span class="chip">${k + 1}. ${papel}</span></div>
        <div class="small muted" style="margin:4px 0 6px">${txt}</div><div class="small" style="color:${cor === "var(--line)" ? "var(--muted)" : cor};font-weight:600">${rot}</div></div>`;
    }).join("")}</div>`;
  }

  function cartao(c) {
    const [cor, rot, expl] = ST[c.status] || ST.erro;
    const escreveu = ["aplicada", "mantida", "revertida", "piorou"].includes(c.status);
    const aberta = window._curaAbertas.has(c.cura_id), man = window._curaManuais[c.cura_id];
    const d = c.diagnostico || {}, cf = c.confirmacao || {};
    const causas = (d.causas || []).map((x) => `<b>${esc(x.causa)}</b> <span class="muted">— prova: ${esc(x.prova)}</span>`);
    const regras = (cf.regras_aprovadas || []).map(esc), fora = (c.fora_do_manual || d.fora_do_manual || []).map(esc);
    const pts = c.pontos_depois != null ? `${mil(c.pontos_antes)} → <b style="color:${c.pontos_depois > c.pontos_antes ? "var(--bad)" : "var(--ok)"}">${mil(c.pontos_depois)}</b>` : `${mil(c.pontos_antes)} pts`;
    const motorChip = !c.motor ? "" : String(c.motor).startsWith("iolau:")
      ? ` <span class="chip" style="color:#0284c7">🛡️ ${esc(c.motor)}</span>`
      : ` <span class="chip" style="color:${c.motor.includes("nvidia") ? "#76b900" : "#6366f1"}">${c.motor.includes("nvidia") ? "🟩 NVIDIA" : ""}${c.motor.includes("agy") ? (c.motor.includes("nvidia") ? " + " : "") + "agy" : ""}</span>`;
    return `<div class="card" style="border-left:5px solid ${cor};margin-bottom:10px">
      <div style="display:flex;justify-content:space-between;gap:8px;align-items:center;cursor:pointer" onclick="curaAbrir('${esc(c.cura_id)}')">
        <div><b style="font-size:15px">${esc(nome(c.agente))}</b> <span class="chip" style="color:${cor};font-weight:700">${rot}</span>${motorChip}
          <span class="muted small">há ${ago(c.criado_em)} · ${pts}${c.avaliado_em ? ` · conferida há ${ago(c.avaliado_em)}` : ""}</span></div>
        <span class="muted">${aberta ? "▾" : "▸"}</span></div>
      <div class="small muted" style="margin-top:2px">${expl}${c.resumo && escreveu ? ` <span style="color:var(--fg)">${esc(c.resumo)}</span>` : ""}</div>
      ${aberta ? `<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:10px;margin-top:10px">
        <div><div class="small"><b>⚕️ Asclépio analisou</b></div><div class="small" style="margin-top:2px">${esc(d.diagnostico || "-")}</div>${lista(causas)}</div>
        <div><div class="small"><b>⚖️ Palamedes ${c.confirmacao ? (cf.confirma ? "confirmou" : "recusou") : "-"}</b></div><div class="small" style="margin-top:2px">${esc(cf.motivo || "-")}</div>${lista(regras)}</div>
        <div><div class="small"><b>📜 Mentor ${escreveu ? "reescreveu" : "não escreveu"}</b></div><div class="small" style="margin-top:2px">${escreveu ? esc(c.resumo || "-") : '<span class="muted">o manual ficou como estava</span>'}</div>
          ${c.versao_depois ? `<div class="small muted">versão ${esc(c.versao_antes || "?")} → ${esc(c.versao_depois)}</div>` : ""}</div>
      </div>
      ${fora.length ? `<div class="alert small" style="margin-top:10px">🔧 <b>Não se resolve no manual</b> (bug, máquina ou modelo): ${fora.join(" · ")}</div>` : ""}
      ${c.erro ? `<div class="alert small" style="margin-top:6px;border-color:var(--bad);color:var(--bad)">🌋 ${esc(c.erro)}</div>` : ""}
      ${c.versao_depois ? `<div class="row"><button onclick="curaManual('${esc(c.cura_id)}')">${man ? "Fechar o manual" : "📜 Ver o manual antes e depois"}</button></div>` : ""}
      ${man ? `<div class="tbl small" style="margin-top:8px;max-height:50vh;font-family:ui-monospace,Menlo,monospace;font-size:12px">${diff(man.manual_antes, man.manual_depois)}</div>` : ""}` : ""}
    </div>`;
  }

  window.VIEW_CURA = async function (v) {
    const d = await api("/v1/admin/cura");
    if (d.nvidia && d.cota) d.cota.sem_cota_ate = null;     // com a NVIDIA, a falta de cota do agy não para nada
    const and = d.andamento, cota = d.cota || {}, sem = cota.sem_cota_ate, curas = d.curas || [], ult = curas[0];
    const conta = (s) => curas.filter((c) => c.status === s).length;
    const hoje = new Set(curas.filter((c) => Date.now() / 1000 - c.criado_em < 86400 && c.status !== "erro").map((c) => c.agente));
    const prox = d.proximo, maxPts = Math.max(1, ...(d.placar || []).map((p) => p.pontos));
    const estado = and ? `<span class="chip" style="color:var(--ok);font-weight:700"><span class="dot ok pulse"></span>EM CONSULTA · ${esc(nome(and.agente))}</span>`
      : sem ? `<span class="chip" style="color:#6366f1;font-weight:700">😴 agy sem cota até ${esc(hora(sem))}</span>`
      : `<span class="chip" style="color:var(--ok)">pronto · ${esc(d.agenda)}</span>`;
    const pode = !and && !sem && prox && d.agy;
    v.innerHTML = `<div class="card" style="margin-bottom:12px;border-top:4px solid #0f766e">
      <div class="row" style="justify-content:space-between;margin-top:0">
        <div><h3 style="margin:0">⚕️ Templo de Asclépio ${estado}</h3>
          <div class="muted small" style="max-width:760px">O <b>Zeus</b> manda para a maca o agente com mais reclamações do Sócrates e erros no Tártaro. Pela <b>NVIDIA</b> (Kimi K3.1 Pro, direto pela API; o <b>agy</b> é a reserva; nenhuma LLM local), três cuidam do manual <code>.md</code> dele. Um dia depois, se o placar do agente piorou, o manual antigo volta sozinho.</div></div>
        <div style="text-align:right"><button class="primary" ${pode ? "" : "disabled"} onclick="curaChamar('${esc(prox ? prox.agente : "")}')">⚕️ Chamar os três agora</button>
          <div class="small muted" style="margin-top:4px">${!d.agy ? "nem NVIDIA nem agy instalados" : sem ? "volta quando a cota voltar" : and ? "já tem consulta" : prox ? `próximo: <b>${esc(nome(prox.agente))}</b>` : "ninguém precisa"}</div></div>
      </div>
      ${passos(and, ult)}
      ${sem && cota.msg ? `<div class="small muted" style="margin-top:8px">Resposta do agy: ${esc(cota.msg)}</div>` : ""}
    </div>
    <div class="kpis">
      ${[["🩺", "em observação", conta("aplicada"), "var(--accent)"], ["💚", "curados", conta("mantida"), "var(--ok)"], ["↩️", "voltou o antigo", conta("revertida"), "#7c3aed"], ["📈", "pioraram", conta("piorou"), "var(--bad)"], ["🚫", "recusados", conta("recusada"), "var(--warn)"], ["🌋", "erros", conta("erro"), "var(--bad)"]]
        .map(([i, r, n, c]) => `<div class="card kpi"><div class="v" style="color:${c}">${i} ${n}</div><div class="muted small">${r}</div></div>`).join("")}
    </div>
    <div style="display:grid;grid-template-columns:minmax(320px,1fr) minmax(320px,1.4fr);gap:12px;align-items:start">
      <div class="card"><h3>⚡ Triagem do Zeus <span class="muted small">últimas 24 h</span></h3>
        <div class="small muted" style="margin-bottom:6px">Pontos = reclamações do Sócrates + erros no Tártaro (os graves valem mais). O primeiro com manual e sem consulta hoje é o próximo.</div>
        <table><tr><th>Agente</th><th>Pontos</th><th></th></tr>
        ${(d.placar || []).map((p) => {
          const tag = prox && p.agente === (prox.agente === "semideus" ? "semideuses" : prox.agente) ? `<span class="chip" style="color:var(--ok);font-weight:700">próximo</span>`
            : !p.tem_manual ? `<span class="chip muted">sem manual</span>` : hoje.has(p.agente === "semideuses" ? "semideus" : p.agente) ? `<span class="chip" style="color:var(--ok)">tratado</span>` : "";
          return `<tr><td><b>${esc(nome(p.agente))}</b><div class="muted small">${mil(p.reclamacoes)} reclamações · ${mil(p.erros)} de erro</div></td>
            <td style="min-width:120px"><div style="height:8px;border-radius:4px;background:var(--chip)"><div style="height:8px;border-radius:4px;width:${Math.max(3, (100 * p.pontos) / maxPts)}%;background:${p.freado ? "var(--warn)" : "var(--bad)"}"></div></div><div class="small">${mil(p.pontos)}${p.freado ? " · freado" : ""}</div></td>
            <td>${tag}</td></tr>`;
        }).join("") || '<tr><td colspan="3" class="muted">Ninguém com problema. 🎉</td></tr>'}</table></div>
      <div><h3 style="margin:4px 0 8px;font-size:15px">📜 Consultas</h3>
        ${curas.map(cartao).join("") || `<div class="card muted">Nenhuma consulta ainda. A primeira roda ${sem ? `quando a cota do agy voltar (${esc(hora(sem))})` : "às 14:30"}.</div>`}
      </div>
    </div>`;
  };
})();
