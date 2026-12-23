// Cena do conselho no Olimpo: Felipe de costas diante dos 19 agentes dele. A imagem é a do pacote, sem montagem;
// aqui entram só o nome, o estado real e o clique em cada figura. Dados ao vivo: omega_cena.js (window.olimpoAoVivo).
(function () {
  "use strict";
  // onde o nome de cada figura fica na imagem de 1280x720 (centro da etiqueta)
  const FIGURAS = {
    egide: ["Égide", 92, 262, 1], prometeu: ["Prometeu", 196, 238, 1], mnemosine: ["Mnemosine", 268, 268, 1], nemesis: ["Nêmesis", 356, 240, 1],
    arquimedes: ["Arquimedes", 424, 278, 1], atlas: ["Atlas", 528, 512], demeter: ["Deméter", 646, 262, 1], socrates: ["Sócrates", 712, 236, 1],
    "mac-mini": ["Talos", 769, 138], falador: ["Orfeu", 770, 266, 1], investigador: ["Perseu", 862, 244, 1], "obsidian-graph": ["Dédalo", 938, 266, 1],
    pilulas: ["Pégaso", 1040, 222], gateway: ["Quíron", 1172, 258], cerbero: ["Cérbero", 176, 664], odisseu: ["Odisseu", 348, 574],
    hestia: ["Héstia", 806, 556], hermes: ["Hermes", 934, 604], argos: ["Argos", 1076, 668],
  };
  const SEMIDEUSES = new Set(["falador", "investigador", "pilulas", "obsidian-graph", "gateway", "mac-mini"]);
  window.NOMES_AGENTES = Object.fromEntries(Object.entries(FIGURAS).map(([id, [nome]]) => [id, nome]));
  window.SEMIDEUSES_IDS = SEMIDEUSES;
  const catDe = (id) => (SEMIDEUSES.has(id) ? "semideus" : "guardiao");

  window.abrirAgente = (id) => (SEMIDEUSES.has(id) ? abrirConversa(id) : go(id));

  const num = (rotulo, valor, cor) => `<div><dt>${rotulo}</dt><dd class="lapidado${valor === "sem dados ainda" ? " sem-dado" : ""}"${cor ? ` style="color:${cor}"` : ""}>${valor}</dd></div>`;
  const pct = (x) => (x == null ? "sem dados ainda" : `${esc(x)}%`);

  window.renderConselho = function (st) {
    const rg = st.resumo_global || {}, fila = st.fila || {}, cor = (x, bom, med) => (x == null ? "" : x >= bom ? "var(--ok)" : x >= med ? "var(--warn)" : "var(--bad)");
    window.olimpoAoVivo("olimpo", pintar);
    return `<section class="conselho card">
      <div class="conselho-cena"><img src="/static/olimpo/conselho/agentes-v1.jpg" width="1280" height="720" alt="Felipe, de costas, diante do conselho dos seus agentes">
        ${Object.entries(FIGURAS).map(([id, [nome, x, y, fundo]]) => `<button type="button" class="cons-ag${fundo ? " fundo" : ""}" data-id="${id}" onclick="abrirAgente(this.dataset.id)" style="left:${(x / 12.8).toFixed(2)}%;top:${(y / 7.2).toFixed(2)}%;--cor:var(--ag-${id},var(--ouro))">${medalhao(id, { nome: "", tam: 40, cor: `var(--ag-${id},var(--ouro))` })}<b>${nome}</b><span class="om-estado"></span></button>`).join("")}
      </div>
      <div class="conselho-faixa"><video src="/static/olimpo/fundo/conselho.mp4" muted loop playsinline preload="none" aria-hidden="true" tabindex="-1"></video>
        <dl>${num("Metas dos guardiões", pct(rg.nota_slos_global_pct), cor(rg.nota_slos_global_pct, 80, 55))}${num("Arquitetura", pct(rg.score_arquitetura_pct), cor(rg.score_arquitetura_pct, 80, 50))}
          ${num("Guardiões ativos", rg.ativos == null ? "sem dados ainda" : `${rg.ativos}/${rg.total_agentes}`)}${num("Na fila de IA", fila.na_fila ?? "sem dados ainda")}${num("Esperando o N2", rg.delegacoes_pendentes ?? "sem dados ainda")}</dl>
        <p class="cons-ultimo" id="consUltimo"></p></div></section>`;
  };

  function pintar(vivo) {
    const cena = document.querySelector(".conselho-cena");
    if (!cena) return;
    cena.querySelectorAll(".cons-ag").forEach((b) => {
      const id = b.dataset.id, e = vivo.estado(id, catDe(id)), el = b.querySelector(".om-estado");
      b.dataset.estado = el.dataset.estado = e.tipo;
      if (el.textContent !== e.texto) el.textContent = e.texto;
      b.title = [vivo.epiteto(id), e.texto].filter(Boolean).join(": ");
    });
    const f = ((vivo.panteao() || {}).feed_autonomo || [])[0], ult = document.getElementById("consUltimo");
    ult.textContent = f ? `Última ação: ${(FIGURAS[f.agente] || [f.agente])[0]}, há ${ago(f.atualizado_em)}. ${f.acao_tomada || f.detalhe || ""}` : vivo.panteao() ? "Última ação dos guardiões: sem dados ainda." : "";
    const v = document.querySelector(".conselho-faixa video");
    if (document.hidden || matchMedia("(prefers-reduced-motion: reduce)").matches) v.pause(); else if (v.paused) v.play().catch(() => {});
  }
  document.addEventListener("visibilitychange", () => { const v = document.querySelector(".conselho-faixa video"); if (v && document.hidden) v.pause(); });
})();
