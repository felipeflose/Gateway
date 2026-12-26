// ✨ Constelação do Ω (Felipe, 26/12/2026): cada agente é uma constelação, cada métrica uma estrela. Abre por cima da aba Ω.
(function () {
  const CSS = `#ceu{position:fixed;inset:0;z-index:2000;background:#05070f;color:#dbe4f5;font:13px system-ui;text-align:left;overflow:hidden}
#ceu.em-aba{top:var(--topo,110px);z-index:5}
#ceu canvas{display:block;cursor:grab}#ceu .topo{position:absolute;left:14px;top:12px;width:330px}#ceu h1{font-size:16px;margin:0 0 6px;color:#dbe4f5}
#ceu button{background:#121a2e;color:#dbe4f5;border:1px solid #2b3a5e;border-radius:6px;padding:5px 9px;cursor:pointer;margin:0 4px 0 0}#ceu button.on{background:#2b3a5e}
#ceu select{width:100%;padding:6px;margin:8px 0;background:#121a2e;color:#dbe4f5;border:1px solid #2b3a5e;border-radius:6px}
#ceu .s{color:#8fa0c2;font-size:12px}#ceu i{font-style:normal}
#ceu .tip{position:absolute;pointer-events:none;background:#101728f2;border:1px solid #2b3a5e;border-radius:8px;padding:9px 11px;max-width:320px;display:none}
#ceu .lista{display:none;position:absolute;right:10px;top:10px;bottom:10px;width:310px;overflow:auto;background:#0d1424f0;border:1px solid #2b3a5e;border-radius:10px;padding:12px}
#ceu .li{margin-top:9px;cursor:pointer}#ceu .li:hover{background:#1b2744}
#ceu .det{display:none;position:absolute;left:14px;bottom:14px;width:330px;max-height:55%;overflow:auto;background:#101a31f7;border:1px solid #4a6196;border-radius:10px;padding:14px;line-height:1.45}
#ceu .det h2{font-size:15px;margin:0 30px 2px 0;color:#dbe4f5}#ceu .det .k{margin-top:9px;color:#8fa0c2;font-size:11px;text-transform:uppercase}#ceu .det .x{position:absolute;right:8px;top:8px}`;

  // A rota do céu guarda o que é novo; sem ela, o Ω detalhado serve e "nova" são as do Ω vivo (-V-).
  async function dados() {
    try { return await api("/v1/admin/omega/ceu"); } catch (e) { /* rota ainda não entrou */ }
    const d = await api("/v1/admin/omega?incluir_metricas=true");
    return { ...d, ranking: d.ranking.map((r) => {
      const dims = Object.fromEntries((r.dimensoes || []).map((k) => [k.id, k.nome]));
      return { ...r, metricas: (r.metricas || []).map((m) => ({ ...m, peso: m.peso_global_pct, ganho: m.ganho_max_omega_pct,
        dim: dims[m.dimensao] || m.dimensao, oque: m.o_que_e, porque: m.por_que_importa, como: m.como_subir,
        nova: String(m.codigo).includes("-V-") })) };
    }) };
  }

  const br = (v) => Number(v).toFixed(2).replace(".", ",");
  const n3 = (v) => Number(v).toFixed(3).replace(".", ",");
  const txt = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  const nomeDe = (r) => (r.id === "hercules_perf" ? "Hércules (desempenho)" : r.nome.replace(/ \(.*\)/, ""));
  const corDe = (s) => (s.m.nova ? "#8dffb0" : { ok: "#dfe8ff", warn: "#ffc14d", bad: "#ff6b6b" }[s.st]);
  const semente = (t) => {
    let h = 2166136261;
    for (const c of t) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
    return () => ((h = Math.imul(h ^ (h >>> 15), 2246822519) + 1) >>> 0) / 4294967296;
  };

  // árvore geradora mínima: as linhas que dão a figura de cada constelação
  function arvore(p) {
    const linhas = [];
    if (p.length < 2) return linhas;
    const d = p.map((q) => Math.hypot(q.x - p[0].x, q.y - p[0].y)), de = p.map(() => 0), feito = p.map(() => 0);
    feito[0] = 1;
    for (let n = 1; n < p.length; n++) {
      let b = -1;
      for (let i = 0; i < p.length; i++) if (!feito[i] && (b < 0 || d[i] < d[b])) b = i;
      feito[b] = 1;
      linhas.push([p[de[b]], p[b]]);
      for (let i = 0; i < p.length; i++) {
        const q = Math.hypot(p[i].x - p[b].x, p[i].y - p[b].y);
        if (!feito[i] && q < d[i]) { d[i] = q; de[i] = b; }
      }
    }
    return linhas;
  }

  function ceu(D, raiz) {
    const q = (s) => raiz.querySelector(s);
    const cv = q("canvas"), g = cv.getContext("2d"), tip = q(".tip"), lista = q(".lista"), det = q(".det"), qual = q("select");
    const P = [...D.pilares].sort((a, b) => a.ordem - b.ordem);
    const R = P.flatMap((p) => D.ranking.filter((r) => r.pilar === p.id && r.metricas.length));
    const stars = [];
    const raio = (r) => 30 + Math.sqrt(r.metricas.length) * 9;
    const total = R.reduce((s, r) => s + raio(r) + 50, 0);
    let pmax = 0, rmax = 0, ang = -Math.PI / 2;
    R.forEach((r) => { rmax = Math.max(rmax, r.peso_exato_pct || 0); r.metricas.forEach((m) => { pmax = Math.max(pmax, m.peso); }); });
    if (!pmax) pmax = 1;
    if (!rmax) rmax = 1;

    R.forEach((r, i) => {
      const w = (raio(r) + 50) / total * Math.PI * 2, meio = ang + w / 2, d = i % 2 ? 1420 : 1000;
      ang += w;
      r.x = Math.cos(meio) * d; r.y = Math.sin(meio) * d; r.r = raio(r); r.linhas = [];
      const dims = {};
      r.metricas.forEach((m) => (dims[m.dim] ??= []).push(m));
      const ks = Object.keys(dims), rnd = semente(r.id), giro = rnd() * 7, centros = [];
      ks.forEach((k, j) => {
        const t = giro + j * 2.39996, dist = Math.sqrt((j + 0.6) / ks.length) * r.r * 0.85;
        const cx = r.x + Math.cos(t) * dist, cy = r.y + Math.sin(t) * dist, esp = r.r * 1.15 / Math.sqrt(ks.length);
        const grupo = dims[k].map((m) => {
          const u = rnd() * 7, v = Math.sqrt(rnd()) * esp;
          return { x: cx + Math.cos(u) * v, y: cy + Math.sin(u) * v, m, r, st: m.ok ? "ok" : m.pontos > 0 ? "warn" : "bad" };
        });
        stars.push(...grupo);
        r.linhas.push(...arvore(grupo));
        centros.push({ x: cx, y: cy, s: grupo });
      });
      arvore(centros).forEach(([a, b]) => {       // liga os braços pelas duas estrelas mais próximas
        let par, menor = Infinity;
        for (const x of a.s) for (const y of b.s) {
          const h = Math.hypot(x.x - y.x, x.y - y.y);
          if (h < menor) { menor = h; par = [x, y]; }
        }
        r.linhas.push(par);
      });
    });

    let filtro = "", z = 1, ox = 0, oy = 0, sel = null, hov = null, marcada = null, drag = null, andou = 0;

    function draw() {
      const d = devicePixelRatio, W = cv.clientWidth, H = cv.clientHeight;
      g.setTransform(d, 0, 0, d, 0, 0); g.clearRect(0, 0, W, H); g.setTransform(d * z, 0, 0, d * z, d * ox, d * oy);
      g.textAlign = "center";
      // ligações das estrelas com o Sol: espessura e brilho seguem a relevância (peso no Ω)
      const zRef = Math.max(z, 0.35), lotes = new Map();
      stars.forEach((s) => {
        const on = (!filtro || (filtro === "fora" ? !s.m.ok : s.m.nova)) && (!sel || sel === s.r);
        if (!on) return;
        const imp = s.m.peso / pmax, faixa = Math.min(5, Math.floor(imp * 6)), cor = corDe(s);
        const chave = cor + "|" + faixa;
        let arr = lotes.get(chave);
        if (!arr) lotes.set(chave, (arr = [cor, faixa, []]));
        arr[2].push(s);
      });
      lotes.forEach(([cor, faixa, grupo]) => {
        const f = (faixa + 0.5) / 6;
        g.strokeStyle = cor; g.lineWidth = (0.35 + f * 4.2) / zRef;
        g.globalAlpha = sel ? (0.09 + f * 0.38) : (0.025 + f * f * 0.24);
        g.beginPath();
        grupo.forEach((s) => { g.moveTo(0, 0); g.lineTo(s.x, s.y); });
        g.stroke();
      });
      R.forEach((r) => {
        const cor = (P.find((p) => p.id === r.pilar) || { cor: "#8fa0c2" }).cor, fraco = sel && sel !== r;
        const rel = (r.peso_exato_pct || 0) / rmax, grad = g.createLinearGradient(0, 0, r.x, r.y);
        grad.addColorStop(0, "#ffd76a"); grad.addColorStop(1, cor);
        g.strokeStyle = grad; g.lineWidth = (1.1 + rel * 7.5) / zRef; g.globalAlpha = fraco ? 0.04 : (0.18 + rel * 0.44);
        g.beginPath(); g.moveTo(0, 0); g.lineTo(r.x, r.y); g.stroke();
        g.strokeStyle = cor; g.lineWidth = 1.1 / Math.max(z, 0.3); g.globalAlpha = fraco ? 0.06 : 0.38;
        g.beginPath();
        r.linhas.forEach(([a, b]) => { g.moveTo(a.x, a.y); g.lineTo(b.x, b.y); });
        g.stroke();
        const nome = z > 0.6 ? 20 / z : Math.max(30, 11 / z), pts = z > 0.6 ? 15 / z : Math.max(26, 9.5 / z);
        g.globalAlpha = fraco ? 0.25 : 1; g.fillStyle = cor; g.font = `600 ${nome}px system-ui`;
        g.fillText(nomeDe(r), r.x, r.y + r.r + 34);
        g.fillStyle = "#8fa0c2"; g.font = `${pts}px system-ui`;
        g.fillText(`${br(r.peso_exato_pct * r.nota_pct / 100)} de ${br(r.peso_exato_pct)} pts`, r.x, r.y + r.r + 34 + (z > 0.6 ? 20 / z : Math.max(32, 13 / z)));
      });
      [marcada, hov].forEach((s) => {
        if (!s) return;
        const imp = s.m.peso / pmax, grad = g.createLinearGradient(0, 0, s.x, s.y);
        grad.addColorStop(0, "#ffd76a"); grad.addColorStop(1, corDe(s));
        g.strokeStyle = grad; g.lineWidth = (1.6 + imp * 6.5) / zRef; g.globalAlpha = 0.88;
        g.beginPath(); g.moveTo(0, 0); g.lineTo(s.x, s.y); g.stroke();
      });
      const k = Math.min(1, 0.6 / z);
      stars.forEach((s) => {
        const on = (!filtro || (filtro === "fora" ? !s.m.ok : s.m.nova)) && (!sel || sel === s.r), imp = s.m.peso / pmax;
        const tam = (1.6 + imp * 7.5 + (s === hov ? 4 : 0)) * k, cor = corDe(s);
        if (s === marcada) {
          g.strokeStyle = "#ffd76a"; g.lineWidth = 2.5 / z; g.globalAlpha = 1; g.shadowBlur = 0;
          g.beginPath(); g.arc(s.x, s.y, 14 / z, 0, 7); g.stroke();
        }
        g.globalAlpha = on ? Math.min(1, 0.3 + imp * 0.7 + (s.m.ok && !s.m.nova ? 0 : 0.3)) : 0.05;
        g.fillStyle = cor; g.shadowColor = cor; g.shadowBlur = on ? imp * 26 * z * k * d * 2 : 0;
        g.beginPath(); g.arc(s.x, s.y, tam, 0, 7); g.fill();
        if (on && imp > 0.6) {
          g.strokeStyle = cor; g.lineWidth = 1.2; g.beginPath();
          g.moveTo(s.x - tam * 2.4, s.y); g.lineTo(s.x + tam * 2.4, s.y); g.moveTo(s.x, s.y - tam * 2.4); g.lineTo(s.x, s.y + tam * 2.4);
          g.stroke();
        }
      });
      g.shadowBlur = 0; g.globalAlpha = 1;
      g.setTransform(d, 0, 0, d, d * ox, d * oy);       // o sol
      const S = Math.max(78, 230 * z), h = g.createRadialGradient(0, 0, S * 0.8, 0, 0, S * 2.1);
      h.addColorStop(0, "#ffcf4daa"); h.addColorStop(1, "#ffcf4d00");
      g.fillStyle = h; g.beginPath(); g.arc(0, 0, S * 2.1, 0, 7); g.fill();
      g.fillStyle = "#ffd76a"; g.beginPath(); g.arc(0, 0, S, 0, 7); g.fill();
      g.fillStyle = "#161003"; g.textBaseline = "middle";
      g.font = `800 ${S * 0.52}px system-ui`; g.fillText(String(D.omega_pct).replace(".", ",") + "%", 0, S * 0.1);
      g.font = `700 ${S * 0.25}px system-ui`; g.fillText("Ω", 0, -S * 0.45);
      g.textBaseline = "alphabetic";
    }

    function ajustar() {
      const d = devicePixelRatio, W = raiz.clientWidth, H = raiz.clientHeight;
      cv.width = W * d; cv.height = H * d; cv.style.width = W + "px"; cv.style.height = H + "px";
      if (sel) {
        const larg = Math.max(200, W - 680);
        z = Math.min(larg, H) / (sel.r * 2.9); ox = 350 + larg / 2 - sel.x * z; oy = H / 2 - sel.y * z;
      } else {
        z = Math.min((W - 200) / 3500, H / 3500); ox = W / 2 + 110; oy = H / 2;
      }
      draw();
    }

    function detalhe(s) {
      marcada = s; tip.style.display = "none"; det.style.display = s ? "block" : "none";
      if (!s) return draw();
      const m = s.m, bloco = (t, v) => (v ? `<div class="k">${t}</div><div>${txt(v).replace(/`/g, "")}</div>` : "");
      det.innerHTML = `<button class="x">×</button><h2>${txt(m.nome)}</h2><div class="s">${txt(nomeDe(s.r))} · ${txt(m.dim)} · ${txt(m.codigo)}</div>
<div style="color:${corDe(s)};margin-top:6px">● ${{ ok: "na meta", warn: "em atenção", bad: "fora da meta" }[s.st]}${m.nova ? " · métrica nova" : ""}</div>
<div class="k">valor agora / meta</div><div style="font-size:20px"><b>${txt(m.valor)}</b> <span class="s">meta ${txt(m.meta)}</span></div>`
        + bloco("o que é", m.oque) + bloco("por que importa", m.porque === m.oque ? "" : m.porque) + bloco("como subir", m.ok ? "" : m.como)
        + `<div class="k">no Ω</div><div>vale ${n3(m.peso)}%${m.ok ? " e já está contando" : " · consertar rende +" + n3(m.ganho)}</div>`;
      det.querySelector(".x").onclick = () => detalhe(null);
      draw();
    }

    function escolher(r) {
      if (marcada && marcada.r !== r) { marcada = null; det.style.display = "none"; }
      sel = r; hov = null; tip.style.display = "none"; qual.value = r ? r.id : "";
      lista.style.display = r ? "block" : "none";
      if (r) {
        lista.innerHTML = `<b>${txt(r.nome)}</b><div class="s">nota ${br(r.nota_pct)} · ${br(r.peso_exato_pct)}% do Ω · cada métrica vale ${n3(r.metricas[0].peso)}%</div>`
          + [...r.metricas].sort((a, b) => b.ganho - a.ganho).map((m) => `<div class="li" data-c="${txt(m.codigo)}"><i style="color:${corDe({ m, st: m.ok ? "ok" : m.pontos > 0 ? "warn" : "bad" })}">●</i> ${txt(m.nome)}<div class="s">${txt(m.valor)} · meta ${txt(m.meta)}${m.ok ? "" : " · rende +" + n3(m.ganho)}</div></div>`).join("");
        lista.querySelectorAll(".li").forEach((e) => { e.onclick = () => detalhe(stars.find((s) => s.r === r && s.m.codigo === e.dataset.c)); });
      }
      ajustar();
    }

    qual.innerHTML = '<option value="">Todas as constelações</option>' + P.map((p) => `<optgroup label="${txt(p.nome)}">`
      + R.filter((r) => r.pilar === p.id).sort((a, b) => nomeDe(a).localeCompare(nomeDe(b))).map((r) => `<option value="${txt(r.id)}">${txt(nomeDe(r))} · ${br(r.nota_pct)}</option>`).join("") + "</optgroup>").join("");
    qual.onchange = () => escolher(R.find((r) => r.id === qual.value) || null);
    raiz.querySelectorAll("button[data-f]").forEach((b) => {
      b.onclick = () => { filtro = b.dataset.f; raiz.querySelectorAll("button[data-f]").forEach((x) => x.classList.toggle("on", x === b)); draw(); };
    });
    q(".res").textContent = `${stars.length} métricas · ${stars.filter((s) => !s.m.ok).length} fora da meta · ${stars.filter((s) => s.m.nova).length} novas`;

    const pt = (e) => { const b = cv.getBoundingClientRect(); return [e.clientX - b.left, e.clientY - b.top]; };
    const mundo = (e) => { const [px, py] = pt(e); return [(px - ox) / z, (py - oy) / z]; };
    const perto = (e, folga) => {
      const [x, y] = mundo(e);
      let melhor = null, menor = folga;
      for (const s of stars) {
        const h = Math.hypot(s.x - x, s.y - y);
        if (h < menor && (!sel || s.r === sel)) { menor = h; melhor = s; }
      }
      return melhor;
    };
    cv.onmousedown = (e) => { const [px, py] = pt(e); drag = [px - ox, py - oy]; andou = 0; };
    const soltar = () => { drag = null; };
    cv.onmousemove = (e) => {
      const [px, py] = pt(e);
      if (drag) { andou++; ox = px - drag[0]; oy = py - drag[1]; tip.style.display = "none"; return draw(); }
      hov = perto(e, Math.max(6, 8 / z));
      draw();
      if (!hov) { tip.style.display = "none"; return; }
      tip.innerHTML = `<b>${txt(hov.m.nome)}</b><br><span class="s">${txt(nomeDe(hov.r))} · clique para os detalhes</span><br>valor <b>${txt(hov.m.valor)}</b> · meta ${txt(hov.m.meta)}`;
      tip.style.display = "block";
      tip.style.left = Math.min(px + 14, raiz.clientWidth - 340) + "px";
      tip.style.top = Math.min(py + 14, raiz.clientHeight - 110) + "px";
    };
    cv.onclick = (e) => {
      if (andou > 3) return;
      const s = perto(e, Math.max(10, 9 / z));
      if (s) return detalhe(s);
      detalhe(null);
      const [x, y] = mundo(e), r = R.find((c) => Math.hypot(c.x - x, c.y - y) < c.r + 30);
      escolher(r && sel !== r ? r : null);
    };
    cv.onwheel = (e) => {
      e.preventDefault();
      const [px, py] = pt(e), k = Math.exp(-e.deltaY * 0.0015);
      ox = px - (px - ox) * k; oy = py - (py - oy) * k; z *= k;
      draw();
    };
    addEventListener("mouseup", soltar);
    addEventListener("resize", ajustar);
    ajustar();
    return { escolher: (id) => escolher(R.find((r) => r.id === id) || null), fim: () => { removeEventListener("mouseup", soltar); removeEventListener("resize", ajustar); } };
  }

  let aberto = null;
  function fechar(voltar) {
    if (!aberto) return;
    const eraAba = aberto.emAba;
    aberto.ceu?.fim();
    aberto.raiz.remove();
    removeEventListener("hashchange", aoTrocarHash);
    removeEventListener("keydown", tecla);
    aberto = null;
    if (voltar && eraAba && typeof go === "function") go("omega");
  }
  function aoTrocarHash() {
    if (!aberto || !aberto.emAba || location.hash.slice(1).split("?")[0] !== "constelacao") fechar(false);
  }
  function tecla(e) { if (e.key === "Escape") fechar(true); }

  async function abrir(emAba) {
    fechar(false);
    const raiz = document.createElement("div");
    raiz.id = "ceu";
    if (emAba) raiz.className = "em-aba";
    raiz.innerHTML = `<style>${CSS}</style><canvas></canvas><div class="topo"><h1>Ω constelação</h1><div class="s res">Carregando as métricas…</div>
<select></select><button data-f="" class="on">Todas</button><button data-f="fora">Fora da meta</button><button data-f="novas">Novas</button><button class="sair">${emAba ? "Voltar ao Ω" : "Fechar"}</button>
<p class="s">Cada agente é uma constelação; cada braço, uma dimensão. Cada estrela é uma métrica.<br><b>Tamanho, brilho e linha até o Sol</b>: relevância (peso no Ω).<br>
<span style="color:#dfe8ff">●</span> na meta &nbsp;<span style="color:#ffc14d">●</span> atenção &nbsp;<span style="color:#ff6b6b">●</span> fora &nbsp;<span style="color:#8dffb0">●</span> nova<br>
Clique numa estrela para os detalhes. Role para aproximar.</p></div><div class="tip"></div><div class="lista"></div><div class="det"></div>`;
    document.body.appendChild(raiz);
    raiz.querySelector(".sair").onclick = () => fechar(true);
    const eu = (aberto = { raiz, ceu: null, emAba: Boolean(emAba) });
    addEventListener("hashchange", aoTrocarHash);
    addEventListener("keydown", tecla);
    try {
      const D = await dados();
      if (aberto === eu) eu.ceu = ceu(D, raiz);
    } catch (e) {
      raiz.querySelector(".res").textContent = "Não consegui ler o Ω: " + e.message;
    }
    return eu;
  }

  window.VIEW_CONSTELACAO = async function (v) {
    if (v) v.innerHTML = "";
    if (typeof window.limparRodape === "function") window.limparRodape();
    return abrir(true);
  };

  window.omConstelacao = function () {
    if (typeof go === "function") return go("constelacao");
    return abrir(false);
  };
})();
