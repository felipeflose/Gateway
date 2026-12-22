// 💪 Aba "Hércules" do painel do Gateway (fonte: gateway/hercules.py, rotas em gateway/hercules_painel.py).
// O palco animado fica em cima (mito_anim.js, cena "hercules"); aqui embaixo vão o estado, os monstros e os trabalhos.
// Usa as funções do painel (api, post, act, esc, ago, toast, render), que existem quando a aba é desenhada.
(function () {
  const ETAPAS = [
    ["testando_antes", "🧪", "aquece", "Roda a suíte antes de mexer: o que já falhava não conta contra ele."],
    ["trabalhando", "⚔️", "luta", "O Kimi (NVIDIA) lê o código do Gateway numa cópia separada, acha a causa e conserta, com teste. Se não der conta, pede ajuda ao Claude."],
    ["testando", "✅", "confere", "Suíte inteira de novo: nenhum teste que passava pode falhar."],
    ["aplicando", "📦", "aplica", "Leva o conserto para o Gateway real, se ninguém estiver mexendo nos mesmos arquivos."],
    ["reiniciando", "🔄", "reinicia", "Reinicia com a fila parada. Se o Gateway não voltar bem, desfaz."],
  ];
  const ST = {
    aplicado: ["var(--accent)", "🗡️ golpe dado", "Conserto no ar. Em 1 dia o Tártaro diz se o monstro caiu."],
    vencido: ["#ca8a04", "🏆 vencido", "A família de erro parou de acontecer. Os erros dela saíram do Tártaro."],
    parcial: ["var(--ok)", "🩹 ferido", "O erro caiu pela metade ou mais, mas ainda acontece."],
    sem_efeito: ["var(--warn)", "💨 escapou", "O conserto não mudou o erro. Ele tenta de novo em 3 dias."],
    revertido: ["#7c3aed", "↩️ desfeito", "Piorou o Gateway: o conserto foi desfeito sozinho."],
    reprovado: ["var(--bad)", "🚧 barrado nas travas", "O conserto não passou nas travas e não foi aplicado."],
    sem_mudanca: ["var(--muted)", "🤷 não é código", "A causa está fora do Gateway: ele não inventou mudança."],
    esperando: ["var(--warn)", "⏳ esperando", "Conserto pronto, esperando outra sessão largar o arquivo."],
    erro: ["var(--bad)", "🌋 erro", "Deu erro no trabalho e foi para o Tártaro."],
    trabalhando: ["var(--ok)", "⚔️ lutando", "Trabalho em andamento."],
  };
  const MONSTRO = { ssd_disco: "Cronos", ram_oom: "Tifão", timeout: "Sísifo", loop_repeticao: "Íxion", download_modelo: "Tântalo", modelo_incompativel_400: "Pirítoo", auth_permissao: "Campe", escalonamento_bloqueado: "Alóadas", contexto_estouro: "Danaides", json_invalido: "Quimera", git_worktree: "Hidra", codigo_teste: "Fúrias", rede_http: "Caronte", gateway_reinicio: "Tício" };
  const NOMES = { cerbero: "Cérbero", atlas: "Atlas", odisseu: "Odisseu", hestia: "Héstia", egide: "Égide", hermes: "Hermes", argos: "Argos", mnemosine: "Mnemósine", nemesis: "Nêmesis", arquimedes: "Arquimedes", demeter: "Deméter", socrates: "Sócrates", prometeu: "Prometeu", investigador: "Investigador" };
  const nome = (a, o) => NOMES[a] || (a ? a.charAt(0).toUpperCase() + a.slice(1) : o || "-");
  const monstro = (c) => MONSTRO[c] || "Nix";
  const mil = (n) => (n == null ? "-" : Math.round(n).toLocaleString("pt-BR"));
  window._herAbertos = window._herAbertos || new Set();
  const curtoMot = (m) => String(m || "").replace("nvidia/", "").split("/").pop();
  const ST_ROD = {
    ok: ["var(--ok)", "✓ passou"],
    pronto: ["var(--ok)", "✓ pronto"],
    erro: ["var(--bad)", "✗ erro"],
    reprovado: ["var(--bad)", "🚧 barrado"],
    sem_mudanca: ["var(--muted)", "🤷 sem mudança"],
  };
  function rodadasDe(t) {
    const out = [];
    for (const x of t.tentativas || []) {
      if (!x) continue;
      if (x.status === "erro" && typeof x.erro === "string" && /\s+\|\s+(?:nvidia\/|claude:|iolau:)/.test(x.erro)) {
        for (const p of x.erro.split(/\s+\|\s+(?=(?:nvidia\/|claude:|iolau:))/)) {
          const m = p.match(/^([^:]+):\s*([\s\S]+)$/);
          if (m) out.push({ motor: m[1].trim(), status: "erro", erro: m[2].trim() });
        }
        continue;
      }
      out.push(x);
    }
    if (!out.length && t.motor) out.push({ motor: t.motor, status: t.status === "erro" ? "erro" : t.status === "reprovado" ? "reprovado" : t.status === "sem_mudanca" ? "sem_mudanca" : "pronto", erro: t.erro });
    return out;
  }
  const motorBadge = (m) => {
    if (m === "claude") return `<span class="chip" style="color:#d97706">🆘 Claude (N2)</span>`;
    if (String(m).startsWith("iolau:")) return `<span class="chip" style="color:#0284c7">🛡️ ${esc(m)}</span>`;
    return `<span class="chip" style="color:#76b900">🟩 NVIDIA · ${esc(curtoMot(m))}</span>`;
  };
  const motorChip = (t) => {
    if (!t.motor) return "";
    const tip = esc(rodadasDe(t).map((x) => x.motor + ": " + x.status).join(" → "));
    if (t.motor === "claude") return `<span class="chip" style="color:#d97706" title="${tip}">🆘 N1 pediu ajuda · Claude</span>`;
    if (String(t.motor).startsWith("iolau:")) return `<span class="chip" style="color:#0284c7" title="${tip}">🛡️ ${esc(t.motor)}</span>`;
    const curto = esc(curtoMot(t.motor));
    return `<span class="chip" style="color:#76b900" title="${tip}">🟩 NVIDIA · ${curto}</span>`;
  };

  window.herAbrir = function (id) { const s = window._herAbertos; s.has(id) ? s.delete(id) : s.add(id); render(true); };
  window.herChamar = function (f) {
    act("Chamar o Hércules", () => post("/v1/admin/hercules/rodar"),
      `Chamar o Hércules agora contra ${f}?\n\nEle usa o Claude da sua assinatura (nada de API paga) numa cópia separada do Gateway. Só aplica se passar nas travas, e reinicia o Gateway com a fila parada.`);
  };
  window.iolauChamar = function () {
    act("Chamar o Iolau", () => post("/v1/admin/hercules/iolau/rodar"),
      "Chamar o 🛡️ Iolau agora para destravar trabalhos esperando, limpar cópias presas ou agir como braço reserva do Hércules?");
  };

  function passos(and, ult) {
    const idx = and ? ETAPAS.findIndex((e) => e[0] === and.etapa) : -1;
    const fim = !and && ult ? ult.status : null;
    const parou = fim === "erro" || fim === "sem_mudanca" ? 1 : fim === "reprovado" ? 2 : fim === "esperando" ? 3 : fim === "revertido" ? 4 : fim ? 5 : -1;
    return `<div style="display:grid;grid-template-columns:repeat(5,1fr);gap:8px;margin-top:10px">${ETAPAS.map(([id, ico, papel, txt], k) => {
      let cor = "var(--line)", rot = "aguardando", bg = "var(--card)";
      if (and) {
        if (k < idx) { cor = "var(--ok)"; rot = "✓ feito"; }
        else if (k === idx) { cor = "var(--accent)"; rot = `<span class="dot ok pulse"></span>há ${ago(and.desde)}`; bg = "var(--chip)"; }
      } else if (fim) {
        if (k < parou) { cor = "var(--ok)"; rot = "✓ feito"; }
        else if (k === parou) {
          if (fim === "erro") { cor = "var(--bad)"; rot = "🌋 deu erro"; }
          else if (fim === "reprovado") { cor = "var(--bad)"; rot = "🚧 barrado"; }
          else if (fim === "sem_mudanca") { cor = "var(--muted)"; rot = "🤷 não é código"; }
          else if (fim === "esperando") { cor = "var(--warn)"; rot = "⏳ esperando"; }
          else if (fim === "revertido") { cor = "#7c3aed"; rot = "↩️ desfeito"; }
        } else {
          rot = "não chegou";
        }
      }
      return `<div style="border:2px solid ${cor};border-radius:12px;padding:8px;background:${bg}">
        <b style="font-size:14px">${ico} ${k + 1}. ${papel}</b>
        <div class="small muted" style="margin:4px 0 6px">${txt}</div><div class="small" style="color:${cor === "var(--line)" ? "var(--muted)" : cor};font-weight:600">${rot}</div></div>`;
    }).join("")}</div>`;
  }

  function batalhaHtml(t, rodadas) {
    const antes = Array.isArray(t.testes_antes) ? t.testes_antes : null;
    const depois = Array.isArray(t.testes_depois) ? t.testes_depois : null;
    const novasFalhas = antes && depois ? depois.filter((x) => !antes.includes(x)) : [];
    const acoesIol = Array.isArray(t.acoes_iolau) ? t.acoes_iolau : [];
    const baseTxt = antes == null ? "não medido" : antes.length ? `${antes.length} falha(s) pré-existente(s)` : "suíte 100% verde";
    const depTxt = depois == null ? (rodadas.some((x) => x.status === "pronto" || x.status === "reprovado") ? "não registrado" : "-")
      : novasFalhas.length ? `<span style="color:var(--bad)">+${novasFalhas.length} falha(s) nova(s)</span>` : `<span style="color:var(--ok)">0 regressão</span>`;
    return `<div style="margin-top:10px;padding:10px;border-radius:10px;background:var(--bg);border:1px solid var(--line)">
      <div class="small" style="margin-bottom:6px"><b>⚔️ Como foi a batalha</b> <span class="muted">· 🧪 base: ${baseTxt} · ✅ pós-edição: ${depTxt}</span></div>
      ${rodadas.length ? `<div style="display:flex;flex-direction:column;gap:6px">${rodadas.map((rd, idx) => {
        const [cR, rR] = ST_ROD[rd.status] || ["var(--muted)", rd.status || "-"];
        const dur = rd.duracao_s != null ? ` · ${Math.round(rd.duracao_s)}s` : "";
        return `<div class="small" style="padding:6px 8px;border-radius:8px;background:var(--card);border-left:3px solid ${cR}">
          <div style="display:flex;justify-content:space-between;gap:8px;align-items:center;flex-wrap:wrap">
            <span><b>${idx + 1}ª rodada</b> ${motorBadge(rd.motor)} <span class="chip" style="color:${cR};font-weight:700">${esc(rR)}${dur}</span></span>
          </div>
          ${rd.erro ? `<div class="muted small" style="margin-top:3px;word-break:break-word">${esc(rd.erro)}</div>` : ""}
        </div>`;
      }).join("")}</div>` : '<div class="small muted">Sem registro detalhado de rodadas.</div>'}
      ${acoesIol.length ? `<div class="small" style="margin-top:8px"><b>🛡️ Intervenção do Iolau:</b> ${acoesIol.map((a) => `<span class="chip">${esc(a.tipo)} · ${esc(a.status)}${a.motor ? " · " + esc(a.motor) : ""} (há ${ago(a.criado_em)})</span>`).join(" ")}</div>` : ""}
      ${t.aplicado_em || t.avaliado_em ? `<div class="small muted" style="margin-top:6px">${t.aplicado_em ? `📦 aplicado há ${ago(t.aplicado_em)}` : ""}${t.avaliado_em ? ` · 🏁 conferido há ${ago(t.avaliado_em)}` : ""}${t.ocorr_depois != null ? ` · ocorrências ${mil(t.ocorr_antes)} → ${mil(t.ocorr_depois)}` : ""}</div>` : ""}
    </div>`;
  }

  function cartao(t) {
    const [cor, rot, expl] = ST[t.status] || ST.erro;
    const aberto = window._herAbertos.has(t.trabalho_id), r = t.resumo || {}, arqs = t.arquivos || [];
    const rodadas = rodadasDe(t);
    const ocorr = t.ocorr_depois != null ? `${mil(t.ocorr_antes)} → <b>${mil(t.ocorr_depois)}</b> ocorrências` : `${mil(t.pontos)} pts`;
    const sub = r.o_que_mudei || r.causa || "";
    const chipRod = rodadas.length > 1 ? `<span class="chip muted">${rodadas.length} rodadas</span>` : "";
    const chipIol = (t.acoes_iolau || []).length ? `<span class="chip" style="color:#0284c7">🛡️ Iolau</span>` : "";
    return `<div class="card" style="border-left:5px solid ${cor};margin-bottom:10px">
      <div style="display:flex;justify-content:space-between;gap:8px;align-items:center;cursor:pointer" onclick="herAbrir('${esc(t.trabalho_id)}')">
        <div><b style="font-size:15px">${esc(monstro(t.categoria))}</b> <span class="muted small">${esc(t.categoria)} · ${esc(nome(t.agente, t.origem))}</span>
          <span class="chip" style="color:${cor};font-weight:700">${rot}</span> ${motorChip(t)} ${chipRod} ${chipIol}
          <span class="muted small">há ${ago(t.criado_em)} · ${ocorr}</span></div>
        <span class="muted">${aberto ? "▾" : "▸"}</span></div>
      <div class="small muted" style="margin-top:2px">${expl}${sub ? ` <span style="color:var(--fg)">${esc(sub)}</span>` : ""}</div>
      ${aberto ? `${batalhaHtml(t, rodadas)}
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:10px;margin-top:10px">
        <div><div class="small"><b>🔎 Causa</b></div><div class="small" style="margin-top:2px">${esc(r.causa || "-")}</div></div>
        <div><div class="small"><b>🔧 Mudança</b> ${t.linhas ? `<span class="muted">${t.linhas} linhas</span>` : ""}</div>
          ${arqs.length ? `<ul class="small" style="margin:4px 0 0;padding-left:18px">${arqs.map((a) => `<li><code>${esc(a)}</code></li>`).join("")}</ul>` : '<div class="small muted">nenhum arquivo</div>'}
          ${r.teste ? `<div class="small muted" style="margin-top:4px">teste: <code>${esc(r.teste)}</code></div>` : ""}
          ${t.commit_sha ? `<div class="small muted">commit <code>${esc(String(t.commit_sha).slice(0, 8))}</code></div>` : ""}</div>
      </div>
      ${t.erro && rodadas.length <= 1 ? `<div class="alert small" style="margin-top:10px;border-color:${cor};color:${cor}">${esc(t.erro)}</div>` : ""}` : ""}
    </div>`;
  }

  window._herFiltro = window._herFiltro || { aba: "perf", dim: "", st: "", q: "" };
  const corPct = (v, bom, warn) => (v == null ? "var(--muted)" : v >= bom ? "var(--ok)" : v >= warn ? "var(--warn)" : "var(--bad)");
  const badgeSt = (s) => {
    const c = s === "ok" ? "var(--ok)" : s === "warn" ? "var(--warn)" : "var(--bad)";
    return `<span class="chip" style="color:${c};border-color:${c}">${esc(s || "-")}</span>`;
  };

  window.VIEW_HERCULES = async function (v) {
    const [d, mat, perf] = await Promise.all([
      api("/v1/admin/hercules"),
      api("/v1/admin/hercules/maturidade").catch(() => null),
      api("/v1/admin/hercules/performance").catch(() => null),
    ]);
    const and = d.andamento, ts = d.trabalhos || [], prox = d.proximo, fams = d.familias || [];
    const conta = (...s) => ts.filter((t) => s.includes(t.status)).length;
    const soc = d.socrates || {}, cobra = (soc.perguntas || 0) - (soc.elogios || 0);
    const maxPts = Math.max(1, ...fams.map((f) => f.ordem ?? f.pontos));
    const alvo = prox ? `${monstro(prox.categoria)} (${prox.categoria} de ${nome(prox.agente, prox.origem)})` : "";
    const trabAnd = and && and.trabalho_id ? ts.find((t) => t.trabalho_id === and.trabalho_id) : null;
    const catVivo = (and && and.familia && and.familia.categoria) || (trabAnd && trabAnd.categoria);
    const motVivo = (and && and.motor) || (trabAnd && trabAnd.motor);
    const estado = and ? `<span class="chip" style="color:var(--ok);font-weight:700"><span class="dot ok pulse"></span>LUTANDO · ${esc(monstro(catVivo))}${motVivo ? " · " + (motVivo === "claude" ? "Claude (N2)" : String(motVivo).startsWith("iolau:") ? esc(motVivo) : "NVIDIA · " + esc(curtoMot(motVivo))) : ""}</span>`
      : `<span class="chip" style="color:var(--ok)">pronto · ${esc(d.agenda)}</span>`;
    const ch = d.claude_hoje || {};
    const ajuda = `<span class="chip muted">ajuda do Claude hoje: ${ch.usou ?? 0}/${ch.max ?? 1}</span>`;
    const mData = mat || {}, pData = perf || {};
    const corMat = corPct(mData.nota_pct, 80, 50), corPerf = corPct(pData.nota_pct, 75, 45);
    const matChip = mData.nota_pct != null ? `<span class="chip" style="color:${corMat}">🏗️ Infra ${mData.nota_pct}% (${mData.metricas_ok ?? 0}/100)</span>` : "";
    const perfChip = pData.nota_pct != null ? `<span class="chip" style="color:${corPerf}">⚔️ Combate ${pData.nota_pct}% (${pData.metricas_ok ?? 0}/100 · Nível ${pData.nivel_int ?? 0}/5)</span>` : "";
    const hf = window._herFiltro;
    const aba = hf.aba || "perf";
    const hq = (hf.q || "").trim().toLowerCase();
    const dimsAtuais = aba === "perf" ? (pData.dimensoes || []) : aba === "infra" ? (mData.dimensoes || []) : [...(pData.dimensoes || []), ...(mData.dimensoes || [])];
    const baseM = aba === "perf" ? (pData.metricas || []) : aba === "infra" ? (mData.metricas || []) : [...(pData.metricas || []), ...(mData.metricas || [])];
    const alavAtuais = aba === "infra" ? (mData.alavancas || []) : (pData.alavancas || []);
    const filtM = baseM.filter((m) => (!hf.dim || m.dimensao === hf.dim) && (!hf.st || m.status === hf.st)
      && (!hq || `${m.codigo} ${m.nome} ${m.dimensao} ${m.como_subir} ${m.valor}`.toLowerCase().includes(hq)));
    const iol = d.iolau || {}, iolAcoes = iol.acoes || [];
    const iolStatus = iol.andamento ? `<span class="chip" style="color:var(--ok)"><span class="dot ok pulse"></span>ajudando (${esc(iol.andamento.etapa)})</span>`
      : `<span class="chip muted">pronto · ${esc(iol.agenda || "a cada 30 min")}</span>`;
    const armasNv = ((d.motores || {}).armas || []).map((m) => esc(String(m).replace("nvidia/", "").split("/").pop())).join(" → ");
    const pode = !and && d.claude && (prox || conta("esperando"));
    v.innerHTML = `<div class="card" style="margin-bottom:12px;border-top:4px solid #b45309">
      <div class="row" style="justify-content:space-between;margin-top:0">
        <div><h3 style="margin:0">💪 Hércules, do Olimpo ao Tártaro ${estado} ${ajuda} ${perfChip} ${matChip}</h3>${armasNv ? `<div class="muted small">🔥 armas do Prometeu, nesta ordem: ${armasNv}</div>` : ""}
          <div class="muted small" style="max-width:780px">Um agente que conserta a <b>infraestrutura do Gateway</b> (fila, monitores, guardiões, registro de erros), não o que roda dentro dela. Motor principal: <b>os modelos da NVIDIA que o 🔥 Prometeu prova</b> (direto pela API, com ferramentas travadas na cópia; se um não responde, vai o próximo da lista dele). Quando ele erra, é barrado ou fica em dúvida, pede ajuda ao <b>Claude</b> (N2, pela assinatura, no máximo 1 vez por dia). Ele trabalha o tempo todo: a cada 30 min enfrenta a família de erro que o Olimpo põe primeiro na pauta. Trabalha numa cópia separada, só aplica se nenhum teste quebrar, e um dia depois confere se o erro parou. Se o Gateway piorar, desfaz sozinho. <b>Os 12 trabalhos:</b> Tártaro vazio e Sócrates elogiando.</div></div>
        <div style="text-align:right"><button class="primary" ${pode ? "" : "disabled"} onclick="herChamar('${esc(alvo)}')">💪 Trabalhar agora</button>
          <button style="margin-left:6px" onclick="act('Recalcular 200 métricas do Hércules',()=>post('/v1/admin/hercules/maturidade/recalcular'))">📊 200 métricas</button>
          <div class="small muted" style="margin-top:4px">${!d.claude ? "sem chave da NVIDIA e sem claude" : and ? "já está lutando" : prox ? `próximo: <b>${esc(alvo)}</b>` : "nenhum monstro"}</div></div>
      </div>
      ${passos(and, ts[0])}
    </div>
    <div class="card" style="margin-bottom:12px;border-left:4px solid #0284c7">
      <div class="row" style="justify-content:space-between;margin-top:0;align-items:center">
        <div><b>🛡️ Iolau (parceiro do Hércules e do Asclépio)</b> ${iolStatus}
          <div class="small muted">Limpa cópias órfãs, destrava trabalhos <code>esperando</code>, corrige erros do Hércules e do Asclépio, e atua como N2 reserva dos dois. Cadeia: ${esc((iol.motores || ["agy", "claude", "local"]).join(" → "))} · erros abertos: <b>${iol.erros_hercules_abertos ?? 0}</b></div>
          ${iolAcoes.length ? `<div class="small muted" style="margin-top:4px">Últimas ações: ${iolAcoes.slice(0, 3).map((a) => `<code>${esc(a.tipo)}</code> (${esc(a.status)}${a.motor ? " · " + esc(a.motor) : ""}, há ${ago(a.criado_em)})`).join(" · ")}</div>` : ""}
        </div>
        <div><button ${iol.andamento ? "disabled" : ""} onclick="iolauChamar()">🛡️ Destravar agora</button></div>
      </div>
    </div>
    <div class="kpis">
      ${[["🌋", "erros no Tártaro", mil((d.tartaro || {}).abertos), "var(--bad)"], ["🗣️", "indicadores que o Sócrates ainda cobra", `${cobra} de ${soc.perguntas || 0}`, cobra ? "var(--bad)" : "var(--ok)"],
         ["🏆", "vencidos", conta("vencido"), "#ca8a04"], ["🗡️", "golpes em observação", conta("aplicado", "parcial"), "var(--accent)"],
         ["🚧", "barrados ou desfeitos", conta("reprovado", "revertido"), "var(--warn)"], ["🎟️", "pela assinatura (sem API)", (d.trabalhos || []).filter((t) => Date.now() / 1000 - t.criado_em < 86400).length + " em 24 h", "var(--muted)"]]
        .map(([i, r, n, c]) => `<div class="card kpi"><div class="v" style="color:${c}">${i} ${n}</div><div class="muted small">${r}</div></div>`).join("")}
    </div>
    <div style="display:grid;grid-template-columns:minmax(320px,1fr) minmax(320px,1.4fr);gap:12px;align-items:start">
      <div class="card"><h3>👑 Pauta do Olimpo <span class="muted small">últimas 24 h</span></h3>
        <div class="small muted" style="margin-bottom:6px">Cada família de erro (tipo + quem errou) é um monstro. Quem dá a ordem é o <b>Olimpo</b>: peso do erro × lei do projeto (fila, esteira e roteiro primeiro, valem o dobro) × cobranças do Sócrates × erro ainda acontecendo.</div>
        <table><tr><th>Monstro</th><th>Pontos</th><th></th></tr>
        ${fams.map((f) => {
          const eh = prox && f.categoria === prox.categoria && f.origem === prox.origem && f.agente === prox.agente;
          return `<tr><td><b>${esc(monstro(f.categoria))}</b><div class="muted small">${esc(f.categoria)} · ${esc(nome(f.agente, f.origem))} · ${mil(f.ocorrencias)}×</div><div class="small" style="color:#a16207">👑 ${esc(f.motivo || "")}</div></td>
            <td style="min-width:120px"><div style="height:8px;border-radius:4px;background:var(--chip)"><div style="height:8px;border-radius:4px;width:${Math.max(3, (100 * (f.ordem ?? f.pontos)) / maxPts)}%;background:var(--bad)"></div></div><div class="small muted">${mil(f.ordem ?? f.pontos)}</div></td>
            <td>${eh ? '<span class="chip" style="color:var(--ok);font-weight:700">próximo</span>' : ""}</td></tr>`;
        }).join("") || '<tr><td colspan="3" class="muted">O Tártaro está vazio. 🏆</td></tr>'}</table></div>
      <div><h3 style="margin:4px 0 8px;font-size:15px">⚔️ Trabalhos</h3>
        ${ts.map(cartao).join("") || '<div class="card muted">Nenhum trabalho ainda. O primeiro roda em até 30 min.</div>'}
      </div>
    </div>
    ${(mat || perf) ? `<div class="card" style="margin-top:12px">
      <div class="row" style="justify-content:space-between;margin-top:0">
        <div><h3 style="margin:0">🏆 Métricas do Hércules (${filtM.length}/${baseM.length})</h3>
          <div class="muted small">⚔️ Combate aos Erros (HP01–HP10 = HRP-001..HRP-100): <b>${pData.nota_pct ?? "-"}%</b> (Nível ${pData.nivel_int ?? 0}/5) · 🏗️ Infra (HC01–HC10 = HRC-001..HRC-100): <b>${mData.nota_pct ?? "-"}%</b></div>
          <div class="row" style="margin-top:6px;gap:6px">
            <button class="small ${aba === "perf" ? "primary" : ""}" onclick="window._herFiltro.aba='perf';window._herFiltro.dim='';render(true)">⚔️ Performance vs Erros (${pData.metricas_ok ?? 0}/100)</button>
            <button class="small ${aba === "infra" ? "primary" : ""}" onclick="window._herFiltro.aba='infra';window._herFiltro.dim='';render(true)">🏗️ Infraestrutura (${mData.metricas_ok ?? 0}/100)</button>
            <button class="small ${aba === "todas" ? "primary" : ""}" onclick="window._herFiltro.aba='todas';window._herFiltro.dim='';render(true)">📊 Todas (${(pData.metricas_ok ?? 0) + (mData.metricas_ok ?? 0)}/200)</button>
          </div></div>
        <div class="row" style="margin-top:0">
          <input placeholder="Filtrar métrica (HRP-001, HRC-001, vitória...)" value="${esc(hf.q)}" onchange="window._herFiltro.q=this.value;render(true)" style="min-width:220px">
          <select onchange="window._herFiltro.st=this.value;render(true)">
            ${[["", "Todos status"], ["ok", "🟢 OK"], ["warn", "🟡 Warn"], ["bad", "🔴 Bad"]].map(([val, lbl]) => `<option value="${val}" ${hf.st === val ? "selected" : ""}>${lbl}</option>`).join("")}
          </select>
          ${hf.dim || hf.st || hf.q ? `<button class="small" onclick="window._herFiltro={aba:'${esc(aba)}',dim:'',st:'',q:''};render(true)">Limpar filtros</button>` : ""}
        </div>
      </div>
      <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(205px,1fr));gap:8px;margin:10px 0">
        ${dimsAtuais.map((dm) => {
          const cDim = corPct(dm.nota_pct, 80, 50), ativo = hf.dim === dm.id;
          return `<div onclick="window._herFiltro.dim=(window._herFiltro.dim==='${dm.id}'?'':'${dm.id}');render(true)"
            style="cursor:pointer;padding:8px 10px;border:1px solid ${ativo ? "var(--accent)" : "var(--line)"};border-left:4px solid ${cDim};border-radius:8px;background:${ativo ? "rgba(56,189,248,.08)" : "var(--bg)"}">
            <div class="small"><b>${esc(dm.nome)}</b></div>
            <div style="display:flex;justify-content:space-between;align-items:baseline;margin-top:4px"><b style="color:${cDim};font-size:16px">${dm.nota_pct}%</b><span class="muted small">${dm.ok}/${dm.total} OK</span></div>
          </div>`;
        }).join("")}
      </div>
      ${alavAtuais.length ? `<div class="small" style="margin:8px 0;padding:8px 10px;border:1px dashed var(--warn);border-radius:8px">
        <b>🎯 Alavancas prioritárias:</b> ${alavAtuais.slice(0, 5).map((a) => `<span class="chip">${esc(a.codigo)}: ${esc(a.nome)} → ${esc(a.como_subir)}</span>`).join(" ")}
      </div>` : ""}
      <div class="tbl" style="max-height:46vh"><table>
        <tr><th>Código</th><th>Dim</th><th>Métrica</th><th>Valor</th><th>Meta</th><th>Status</th><th>Como subir / O que é</th></tr>
        ${filtM.map((m) => `<tr>
          <td><code>${esc(m.codigo)}</code></td>
          <td><span class="chip">${esc(m.dimensao)}</span></td>
          <td class="small"><b>${esc(m.nome)}</b><div class="muted small">${esc(m.o_que_e || "")}</div></td>
          <td class="small"><b>${esc(m.valor)}</b></td>
          <td class="small muted">${esc(m.meta)}</td>
          <td>${badgeSt(m.status)}</td>
          <td class="small">${m.status === "ok" ? `<span style="color:var(--ok)">✓ Meta atendida</span>` : esc(m.como_subir || m.por_que_importa || "-")}</td>
        </tr>`).join("") || '<tr><td colspan="7" class="muted">Nenhuma métrica corresponde ao filtro atual.</td></tr>'}
      </table></div>
    </div>` : ""}`;
  };
})();
