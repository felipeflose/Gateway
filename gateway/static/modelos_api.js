// Aba Esteira SDLC: modelos pagos por API (gateway/modelos_api.py). Montado uma vez; o redesenho da aba não mexe aqui.
window.montarModelosApi = async function (el) {
  const USOS = [["reserva", "quando os modelos locais falharem"], ["primeiro", "primeiro, antes dos locais"], ["desligado", "não usar na esteira"]];
  let est;
  try { est = await api("/v1/admin/modelos-api"); } catch (e) { el.textContent = "Modelos por API: " + e.message; return; }
  const esc_ = esc;
  let fila = (est.escolha.fila || []).slice(), usoAtual = est.escolha.uso || "reserva";
  el.innerHTML = `<div class="card" style="margin-bottom:10px"><h3>🔌 Modelo por API <span class="muted small">pago · o código do card sai do Mac para a empresa escolhida · nunca para Falador e Investigador</span></h3>
   <div class="small" data-atual></div>
   <form class="row" autocomplete="off">
    <select name="empresa">${est.empresas.map(x => `<option value="${x.id}" ${fila[0] && x.id === fila[0].empresa ? "selected" : ""}>${esc_(x.nome)}${x.tem_chave ? " ✓" : ""}</option>`).join("")}</select>
    <input name="chave" type="password" autocomplete="off" style="min-width:260px">
    <button class="primary small" type="submit">Validar e listar modelos</button>
   </form>
   <div class="row" data-passo2 style="display:none">
    <select name="modelo" style="max-width:340px"></select>
    <button class="primary small" data-incluir type="button">Adicionar à ordem</button>
   </div>
   <div data-ordem style="margin-top:8px"></div>
   <div class="row"><select name="uso">${USOS.map(([v, t]) => `<option value="${v}" ${v === usoAtual ? "selected" : ""}>usar ${t}</option>`).join("")}</select></div>
   <div data-numeros></div>
   <div class="small" data-aviso></div></div>`;
  const q = s => el.querySelector(s), emp = q('[name=empresa]'), chave = q('[name=chave]'), aviso = q('[data-aviso]');
  const tem = () => est.empresas.find(x => x.id === emp.value).tem_chave;
  const dica = () => { chave.placeholder = tem() ? "chave já guardada (em branco = usar ela)" : "cole a chave da API"; };
  const preco = p => p ? `US$ ${p[0]} entrada · US$ ${p[1]} saída por 1 mi` : "preço desconhecido";
  const precos = {};
  (est.escolha.fila || []).forEach(i => { precos[i.empresa + "/" + i.modelo] = i.preco; });
  const tabela = () => {
    const d = est.desempenho || [];
    if (!d.length) return '<span class="muted small">Desempenho: nenhum modelo de fora foi usado nos últimos 30 dias.</span>';
    return `<details><summary class="small" style="cursor:pointer">📊 O que vale a pena (30 dias)</summary><table class="small"><tr><th>Modelo</th><th>Acertos</th><th>Erros</th><th>Chamadas</th><th>Tokens</th><th>Custo estimado</th></tr>${d.map(x =>
      `<tr><td>${esc_(x.modelo)}</td><td>${x.acertos}</td><td>${x.erros}</td><td>${x.chamadas || "—"}</td><td>${x.entrada + x.saida || "—"}</td><td>${x.custo_usd == null ? "—" : "US$ " + x.custo_usd}</td></tr>`).join("")}</table></details>`;
  };
  const nome = id => (est.empresas.find(x => x.id === id) || {}).nome || id;
  const salvar = async (nova, uso) => {
    try {
      const r = await post("/v1/admin/modelos-api/escolher", { fila: nova, uso });
      fila = r.fila; usoAtual = uso; atual(); aviso.textContent = "Salvo.";
    } catch (x) { aviso.textContent = "Não salvou: " + x.message; }
  };
  const atual = () => {
    q('[data-atual]').innerHTML = `<span class="muted">Hoje: ${est.usadas_hoje}/${est.max_dia} chamadas.</span>`;
    q('[data-ordem]').innerHTML = fila.length
      ? fila.map((i, n) => `<div class="row small" data-n="${n}" style="margin-top:4px"><b>${n + 1}º</b> <span>${esc_(nome(i.empresa))} · ${esc_(i.modelo)}</span> <span class="muted">${preco(precos[i.empresa + "/" + i.modelo])}</span>
          <button class="small" type="button" data-sobe title="subir" ${n ? "" : "disabled"}>↑</button>
          <button class="small" type="button" data-desce title="descer" ${n < fila.length - 1 ? "" : "disabled"}>↓</button>
          <button class="small" type="button" data-testar>Testar</button>
          <button class="small" type="button" data-tira>Remover</button></div>`).join("")
      : '<span class="muted small">Nenhum modelo na ordem: a esteira usa só os de sempre.</span>';
    q('[data-numeros]').innerHTML = tabela();
    el.querySelectorAll('[data-n]').forEach(linha => {
      const n = Number(linha.dataset.n);
      const troca = m => { const nova = fila.slice(); [nova[n], nova[m]] = [nova[m], nova[n]]; salvar(nova, usoAtual); };
      linha.querySelector('[data-sobe]').onclick = () => troca(n - 1);
      linha.querySelector('[data-desce]').onclick = () => troca(n + 1);
      linha.querySelector('[data-tira]').onclick = () => salvar(fila.filter((_, k) => k !== n), usoAtual);
      linha.querySelector('[data-testar]').onclick = async () => {
        aviso.textContent = "Perguntando ao modelo…";
        try { const r = await post("/v1/admin/modelos-api/testar", fila[n]); aviso.textContent = r.ok ? "Respondeu: " + r.resposta : "Falhou: " + r.error; }
        catch (x) { aviso.textContent = "Falhou: " + x.message; }
      };
    });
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
      r.modelos.forEach(m => { precos[empresa + "/" + m] = r.precos[m]; });
      q('[name=modelo]').innerHTML = r.modelos.map(m => `<option value="${esc_(m)}">${esc_(m)}${r.precos[m] ? ` — US$ ${r.precos[m][0]} / ${r.precos[m][1]}` : ""}</option>`).join("");
      q('[data-passo2]').style.display = "";
      aviso.textContent = `Chave válida. ${r.modelos.length} modelos: escolha um e adicione à ordem.`;
    } catch (x) { aviso.textContent = "Falhou: " + x.message; }
  };
  q('[data-incluir]').onclick = () => {
    const novo = { empresa: emp.value, modelo: q('[name=modelo]').value };
    if (fila.some(i => i.empresa === novo.empresa && i.modelo === novo.modelo)) { aviso.textContent = "Esse já está na ordem."; return; }
    salvar([...fila, novo], usoAtual);
  };
  q('[name=uso]').onchange = ev => salvar(fila, ev.target.value);
  dica(); atual();
};
