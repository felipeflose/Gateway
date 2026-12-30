// Em que parte do código cada modelo é bom, com os itens de cada modalidade (Felipe, 30/12/2026).
function htmlHabilidades(h){
  if(!h||!h.modalidades||!Object.keys(h.placar||{}).length)return "";
  const x=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
  const ms=Object.keys(h.placar);
  const passou=(m,hab,id)=>{const i=((h.placar[m][hab]||{}).itens||[]).find(y=>y.id===id);return i?(i.ok?"✅":"❌"):"–"};
  const cor=(a,t)=>a/t>=.75?"var(--ok)":a/t>=.5?"var(--warn)":"var(--bad)";
  const total=m=>Object.values(h.placar[m]).reduce((s,v)=>s+v.acertos,0);
  ms.sort((a,b)=>total(b)-total(a));
  const cab=ms.map(m=>`<th><code>${x(m)}</code>${(h.instalados||[]).includes(m)?'<div class="small" style="color:var(--ok)">neste Mac</div>':""}</th>`).join("");
  const linhas=h.modalidades.map(mod=>`<tr><td><b>${x(mod.nome)}</b></td>${ms.map(m=>{const v=h.placar[m][mod.id];return v?`<td><b style="color:${cor(v.acertos,v.total)}">${v.acertos}/${v.total}</b></td>`:"<td>–</td>"}).join("")}</tr>`
    +mod.itens.map(it=>`<tr><td class="small muted" style="padding-left:18px">${x(it.pede)}</td>${ms.map(m=>`<td class="small">${passou(m,mod.id,it.id)}</td>`).join("")}</tr>`).join("")).join("");
  return `<div style="margin-top:14px"><h4 style="margin:0 0 6px">🧩 Código por modalidade, item a item</h4>
    <div class="tbl" style="max-height:70vh"><table><tr><th>Modalidade e item</th>${cab}</tr>${linhas}</table></div></div>`;
}
