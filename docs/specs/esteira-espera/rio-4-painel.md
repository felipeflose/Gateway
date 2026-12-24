# Rio do Jano: na aba

## Causa (24/12/2026)
Felipe pediu na aba do Jano um gráfico fluvial: o rio dos épicos, cards, dev, QA e prod, com todos os braços.

**Depois de:** `rio-2-desenho.md`

## Tarefas

### T1 — Rio do Jano: na aba
**Arquivos:** gateway/panel.html, tests/test_rio_painel.py (novo, vem do git; não escreva)
**Aceite:** `git cat-file -p refs/sdlc/rio-painel-teste > tests/test_rio_painel.py && .venv/bin/python -m pytest -q tests/test_rio_painel.py && test "$(git hash-object tests/test_rio_painel.py)" = "c0bd064fe46c5e0bb2e780232a316c5ba2497f90"`
**Nível:** junior
**O QUE:** mostrar o rio na aba do Jano (`async jano(v)`), no topo.
**ASSINATURA:** `quadroRio(v)`
**EXEMPLOS:**
- a aba do Jano mostra o cartão "🌊 Rio do trabalho"
**CASOS-LIMITE:** nenhum
**PASSOS:**
responda só com estes três blocos, sem escrever nada depois do último `=== fim ===`.

=== EDITAR gateway/panel.html ===
<<<<
<script src="/static/talos_painel.js"></script>
====
<script src="/static/talos_painel.js"></script>
<script src="/static/rio.js"></script>
>>>>
=== fim ===

=== EDITAR gateway/panel.html ===
<<<<
await quadroRamos(v);await quadroAmbientes(v)},
====
await quadroRamos(v);await quadroAmbientes(v);await quadroRio(v)},
>>>>
=== fim ===

=== EDITAR gateway/panel.html ===
<<<<
async function quadroAmbientes(v){
====
async function quadroRio(v){
 v.insertAdjacentHTML("afterbegin",`<div class="card" style="margin-bottom:12px"><h3>🌊 Rio do trabalho</h3><div id="rio" class="muted">contando os cards…</div></div>`);
 const d=await api("/v1/admin/jano/rio"),el=document.getElementById("rio");
 if(el){el.className="";el.innerHTML=desenharRio(d)}
}
async function quadroAmbientes(v){
>>>>
=== fim ===

**NÃO FAÇA:** não mude outra aba.
