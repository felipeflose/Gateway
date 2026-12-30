// Aba Esteira SDLC: modelos pagos por API (gateway/modelos_api.py). Montado uma vez; o redesenho da aba não mexe aqui.
window.montarModelosApi = async function (el) {
  const USOS = [["reserva", "quando os modelos locais falharem"], ["primeiro", "primeiro, antes dos locais"], ["desligado", "não usar na esteira"]];
  let est;
  try { est = await api("/v1/admin/modelos-api"); } catch (e) { el.textContent = "Modelos por API: " + e.message; return; }
  const esc_ = esc, e0 = est.escolha || {};
  el.innerHTML = `<div class="card" style="margin-bottom:10px"><h3>🔌 Modelo por API <span class="muted small">pago · o código do card sai do Mac para a empresa escolhida</span></h3>
   <div class="small" data-atual></div>
   <form class="row" autocomplete="off">
    <select name="empresa">${est.empresas.map(x => `<option value="${x.id}" ${x.id === e0.empresa ? "selected" : ""}>${esc_(x.nome)}${x.tem_chave ? " ✓" : ""}</option>`).join("")}</select>
    <input name="chave" type="password" autocomplete="off" style="min-width:260px">
    <button class="primary small" type="submit">Validar e listar modelos</button>
   </form>
   <div class="row" data-passo2 style="display:none">
    <select name="modelo" style="max-width:340px"></select>
    <select name="uso">${USOS.map(([v, t]) => `<option value="${v}" ${v === e0.uso ? "selected" : ""}>usar ${t}</option>`).join("")}</select>
    <button class="primary small" data-salvar type="button">Salvar escolha</button>
   </div>
   <div class="small" data-aviso></div></div>`;
  const q = s => el.querySelector(s), emp = q('[name=empresa]'), chave = q('[name=chave]'), aviso = q('[data-aviso]');
  const tem = () => est.empresas.find(x => x.id === emp.value).tem_chave;
  const dica = () => { chave.placeholder = tem() ? "chave já guardada (em branco = usar ela)" : "cole a chave da API"; };
  const atual = () => {
    const e = est.escolha || {}, n = (est.empresas.find(x => x.id === e.empresa) || {}).nome;
    q('[data-atual]').innerHTML = e.modelo
      ? `Escolhido: <b>${esc_(n)} · ${esc_(e.modelo)}</b> — ${esc_((USOS.find(u => u[0] === e.uso) || [])[1])}. Hoje: ${est.usadas_hoje}/${est.max_dia} chamadas. <button class="small" type="button" data-testar>Testar</button>`
      : '<span class="muted">Nenhum modelo escolhido: a esteira usa só os de sempre.</span>';
    const b = q('[data-testar]');
    if (b) b.onclick = async () => {
      aviso.textContent = "Perguntando ao modelo…";
      try { const r = await post("/v1/admin/modelos-api/testar"); aviso.textContent = r.ok ? "Respondeu: " + r.resposta : "Falhou: " + r.error; }
      catch (x) { aviso.textContent = "Falhou: " + x.message; }
    };
  };
  emp.onchange = () => { q('[data-passo2]').style.display = "none"; aviso.textContent = ""; chave.value = ""; dica(); };
  q('form').onsubmit = async ev => {
    ev.preventDefault();
    const empresa = emp.value;
    aviso.textContent = "Validando…";
    try {
      const r = await post("/v1/admin/modelos-api/validar", { empresa, chave: chave.value.trim() });
      if (empresa !== emp.value) return;
      if (!r.ok) { aviso.textContent = "Não validou: " + r.error; return; }
      chave.value = ""; est.empresas.find(x => x.id === empresa).tem_chave = true; dica();
      q('[name=modelo]').innerHTML = r.modelos.map(m => `<option ${m === e0.modelo ? "selected" : ""}>${esc_(m)}</option>`).join("");
      q('[data-passo2]').style.display = "";
      aviso.textContent = `Chave válida. ${r.modelos.length} modelos: escolha um e salve.`;
    } catch (x) { aviso.textContent = "Falhou: " + x.message; }
  };
  q('[data-salvar]').onclick = async () => {
    const corpo = { empresa: emp.value, modelo: q('[name=modelo]').value, uso: q('[name=uso]').value };
    try { await post("/v1/admin/modelos-api/escolher", corpo); est.escolha = corpo; atual(); aviso.textContent = "Salvo."; }
    catch (x) { aviso.textContent = "Não salvou: " + x.message; }
  };
  dica(); atual();
};
