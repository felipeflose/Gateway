// O que é igual em todas as telas: selo AO VIVO com a hora da última resposta, esqueleto de mármore e a última ação do log.
(function () {
  "use strict";
  const LIMITE = 25;      // segundos sem resposta do servidor até o selo cair; a aba mais lenta relê a cada 8 s

  window.semEmoji = (s) => String(s ?? "").replace(/[\p{Extended_Pictographic}\u{1F1E6}-\u{1F1FF}\u{FE0F}\u{200D}\u{20E3}]/gu, "").replace(/[ \t]{2,}/g, " ").replace(/^[ \t]+/gm, "");
  window.idadeDe = (s) => (s < 60 ? `${Math.max(0, Math.floor(s))} s` : s < 3600 ? `${Math.floor(s / 60)} min` : s < 86400 ? `${Math.floor(s / 3600)} h` : `${Math.floor(s / 86400)} d`);

  /** O selo não é o relógio da máquina: é a hora em que o servidor respondeu pela última vez. */
  function selo() {
    const el = document.getElementById("clock"); if (!el) return;
    let t = 0; const log = tab === "tartaro" ? window._leituraDoLog : null; if (log != null) t = log; else for (const x of Object.values(window._gw || {})) if (x && x.t > t) t = x.t;
    const s = t ? (Date.now() - t) / 1000 : Infinity, vivo = s < (log != null || tab === "omega" ? 5 : LIMITE);      // Ômega e Tártaro leem de 1 em 1 s; no Tártaro vale a leitura do log
    el.classList.toggle("caiu", !vivo);
    el.innerHTML = t ? `<b>${vivo ? "Ao vivo" : "Sem resposta"}</b> <span>${new Date(t).toLocaleTimeString("pt-BR")}</span><span class="ha">há ${window.idadeDe(s)}</span>` : "<b>Conectando</b>";
    el.title = t ? `Última resposta do servidor há ${window.idadeDe(s)}` : "";
    document.querySelectorAll("[data-ha]").forEach((e) => { const x = `há ${window.idadeDe(Date.now() / 1000 - Number(e.dataset.ha))}`; if (e.textContent !== x) e.textContent = x; });
  }
  setInterval(() => { if (!document.hidden) selo(); }, 1000);
  window.pintarSelo = selo;

  /** Enquanto a tela nova não chega: blocos de mármore no lugar dela. Nada da tela anterior fica à vista. */
  window.esqueleto = () => `<div class="esqueleto${window.temPalco() ? " palco-cheio" : ""}" role="status" aria-label="Carregando"><span></span><span></span><span></span><span></span><span></span><span></span></div>`;

  /** Uma linha do log de auditoria: quem, o quê e há quanto tempo. O nome técnico da ação fica como o log grava. */
  const MODULO = { ai: "Fila de IA", catalog: "Catálogo", whatsapp: "WhatsApp", core: "Gateway", jira: "Jira", http: "Painel" };
  window.fraseDoLog = function (e) {
    const nomes = window.NOMES_AGENTES || {}, quem = nomes[e.module] || MODULO[e.module] || e.module, app = e.app ? nomes[e.app] || e.app : "";
    return `<b>${esc(quem)}</b> ${esc(String(e.action || "").replace(/_/g, " "))}${app && app !== quem ? `, ${esc(app)}` : ""}${e.status && e.status !== "ok" ? ` <em>${e.status === "error" ? "com erro" : esc(e.status)}</em>` : ""} <time data-ha="${Number(e.ts) || 0}">há ${window.idadeDe(Date.now() / 1000 - e.ts)}</time>`;
  };
})();
