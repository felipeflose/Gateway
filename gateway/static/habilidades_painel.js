// A Arena das provas (Felipe, 30/12/2026): pódio por função e o "DNA" de cada modelo, um quadrado por item.
let _arenaFuncoes=[];
function arenaFoco(f){window._arenaFoco=window._arenaFoco===f?"":f;render();if(window._arenaFoco&&window.ArenaCena)ArenaCena.ir(f,_arenaFuncoes)}
function arenaItem(m,id){window._arenaSel={m,id};render()}
function htmlHabilidades(h){
  if(!h||!h.modalidades||!Object.keys(h.placar||{}).length)return "";
  const x=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const funcoes=[];
  h.modalidades.forEach(m=>{let f=funcoes.find(y=>y.id===m.funcao);if(!f)funcoes.push(f={id:m.funcao,nome:m.nome.split(" · ")[0],grupos:[]});f.grupos.push(m)});
  const nota=(m,f)=>{let a=0,t=0;f.grupos.forEach(g=>{const v=h.placar[m][g.id];if(v){a+=v.acertos;t+=v.total}});return t?{a,t,p:a/t}:null};
  const geral=m=>{const n=funcoes.map(f=>nota(m,f)).filter(Boolean);return n.length?n.reduce((s,y)=>s+y.p,0)/funcoes.length:0};
  const aqui=m=>(h.instalados||[]).includes(m);
  const foco=funcoes.find(f=>f.id===window._arenaFoco);
  const modelos=Object.keys(h.placar).sort((a,b)=>foco?((nota(b,foco)||{p:-1}).p-(nota(a,foco)||{p:-1}).p||geral(b)-geral(a)):geral(b)-geral(a));
  const curto=m=>x(m.replace(/:latest$/,""));

  // a animação (Remotion) entra depois que o painel escreve o HTML
  _arenaFuncoes=funcoes.map(f=>{const todos=Object.keys(h.placar).map(m=>({m,n:nota(m,f)})).filter(y=>y.n)
      .sort((a,b)=>b.n.p-a.n.p||aqui(b.m)-aqui(a.m)||geral(b.m)-geral(a.m));
    return {id:f.id,nome:f.nome,cheios:todos.filter(y=>y.n.p===1).length,top:todos.slice(0,3).map(y=>({m:y.m,a:y.n.a,t:y.n.t,
      itens:f.grupos.flatMap(g=>((h.placar[y.m][g.id]||{}).itens||[]).map(i=>i.ok))}))}});
  setTimeout(()=>{const el=document.getElementById("arenaCena");if(el&&window.ArenaCena)ArenaCena.por(el,{funcoes:_arenaFuncoes})});

  const podio=f=>{
    const todos=Object.keys(h.placar).map(m=>({m,n:nota(m,f)})).filter(y=>y.n);
    const cheios=todos.filter(y=>y.n.p===1).length;
    const top=[...todos]
      .sort((a,b)=>b.n.p-a.n.p||aqui(b.m)-aqui(a.m)||geral(b.m)-geral(a.m)).slice(0,3);
    const degrau=(y,pos)=>y?`<div style="flex:1;min-width:0;display:flex;flex-direction:column;justify-content:flex-end;text-align:center">
        <div class="small" style="overflow-wrap:anywhere;line-height:1.15">${curto(y.m)}${aqui(y.m)?' <span title="neste Mac" style="color:var(--ok)">●</span>':""}</div>
        <div style="margin-top:4px;height:${Math.round(18+y.n.p*48)}px;border-radius:4px 4px 0 0;background:var(--accent);opacity:${[1,.6,.4][pos]};display:flex;align-items:flex-start;justify-content:center;font-weight:700;color:var(--bg);padding-top:2px">${pos+1}º</div>
        <div class="small"><b>${y.n.a}/${y.n.t}</b></div></div>`:'<div style="flex:1"></div>';
    return `<div class="card" onclick="arenaFoco('${x(f.id)}')" style="cursor:pointer;margin:0;${foco===f?"outline:2px solid var(--accent)":""}">
      <b>${x(f.nome)}</b>${cheios>3?` <span class="small muted">${cheios} modelos acertaram tudo</span>`:""}<div style="display:flex;gap:4px;align-items:flex-end;min-height:128px;margin-top:6px">${degrau(top[1],1)}${degrau(top[0],0)}${degrau(top[2],2)}</div></div>`};

  const quadrado=(m,g,it)=>{const r=((h.placar[m][g.id]||{}).itens||[]).find(y=>y.id===it.id);
    const est=!r?"background:transparent;border:1px dashed var(--line)":r.ok?"background:var(--ok);border:1px solid var(--ok)":"background:transparent;border:1px solid var(--bad);opacity:.55";
    return `<i onclick="arenaItem('${x(m)}','${x(it.id)}')" title="${x(g.nome+": "+it.pede)} — ${!r?"sem prova":r.ok?"passou":"falhou"}" style="display:inline-block;width:11px;height:11px;border-radius:3px;cursor:pointer;box-sizing:border-box;${est}"></i>`};

  const linha=m=>`<div style="display:flex;gap:14px;align-items:center;padding:7px 0;border-top:1px solid var(--line)">
      <div style="width:190px;flex:none"><code>${curto(m)}</code>
        <div style="height:6px;border-radius:3px;background:var(--line);margin-top:4px"><div style="height:6px;border-radius:3px;width:${Math.round(geral(m)*100)}%;background:var(--accent)"></div></div>
        <div class="small muted">${Math.round(geral(m)*100)}% no geral${funcoes.some(f=>!nota(m,f))?' <b style="color:var(--warn)">(incompleto)</b>':""}${aqui(m)?' · <span style="color:var(--ok)">neste Mac</span>':""}</div></div>
      ${funcoes.map(f=>{const n=nota(m,f);return `<div style="flex:none;opacity:${foco&&foco!==f?".3":"1"}">
        <div class="small muted" style="margin-bottom:3px">${x(f.nome)} <b style="color:var(--text)">${n?n.a+"/"+n.t:"–"}</b></div>
        <div style="display:flex;gap:6px">${f.grupos.map(g=>`<span style="display:flex;gap:2px">${g.itens.map(it=>quadrado(m,g,it)).join("")}</span>`).join("")}</div></div>`}).join("")}
    </div>`;

  let dito='<span class="muted">Clique num quadrado para ver o item.</span>';
  const s=window._arenaSel;
  if(s&&h.placar[s.m])h.modalidades.forEach(g=>{const it=g.itens.find(y=>y.id===s.id),r=((h.placar[s.m][g.id]||{}).itens||[]).find(y=>y.id===s.id);
    if(it)dito=`<code>${curto(s.m)}</code> · ${x(g.nome)} · <b>${x(it.pede)}</b>: ${!r?"sem prova":r.ok?'<b style="color:var(--ok)">passou</b>':'<b style="color:var(--bad)">falhou</b>'}`});

  return `<div style="margin-top:14px"><div id="arenaCena" class="card" style="margin:0 0 12px;padding:0;overflow:hidden;min-height:200px"></div><h4 style="margin:0 0 6px">🏆 Pódio de cada função</h4>
    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:8px">${funcoes.map(podio).join("")}</div>
    <h4 style="margin:14px 0 4px">🧬 DNA das provas ${foco?`<span class="small muted">ordenado por ${x(foco.nome)} · clique no pódio de novo para voltar</span>`:'<span class="small muted">clique num pódio para ordenar por aquela função</span>'}</h4>
    <div class="small" style="margin-bottom:4px"><span style="display:inline-block;width:11px;height:11px;border-radius:3px;background:var(--ok)"></span> passou &nbsp;<span style="display:inline-block;width:11px;height:11px;border-radius:3px;border:1px solid var(--bad);box-sizing:border-box"></span> falhou · ${dito}</div>
    <div style="overflow-x:auto">${modelos.map(linha).join("")}</div></div>`;
}
