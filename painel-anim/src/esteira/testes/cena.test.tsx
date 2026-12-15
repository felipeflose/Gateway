import assert from "node:assert/strict";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { CenaEsteira } from "../CenaEsteira";
import { ESTILOS } from "../../FilaAoVivo";

const base = {
  f: 40,
  estilo: "recorte-papel",
  etapa: "coder",
  de: 0,
  t: 30,
  chave: "KAN-1514",
  titulo: "média em calc.py",
  modelo: "qwen2.5-coder:7b",
  nota: 8.5 as number | null,
  frase: "qwen2.5-coder:7b está escrevendo o código",
  feed: ["KAN-1513 aplicado"],
  feitos: 2,
  voltas: 0,
  motivo: "",
};
const h = (o: Partial<typeof base> = {}) => renderToStaticMarkup(<CenaEsteira {...base} {...o} />);

const a = h();
assert.ok(a.startsWith('<svg width="1280" height="620" viewBox="0 0 1280 620"'), "svg da cena 1280x620");

// Novos nomes das etapas
for (const n of ["Spec", "Coder", "Testes", "TL", "✅"]) assert.ok(a.includes(`>${n}<`), "casinha " + n);
assert.equal((a.match(/class="lampada"/g) || []).length, 1, "só a casinha da etapa acende");
assert.ok(a.includes('transform="translate(390 498) scale(1)"'), "a casinha ativa cresce (t=30)");
assert.ok(a.includes('transform="translate(140 498) scale(0.88)"'), "as outras ficam menores");
assert.equal((a.match(/class="nota"/g) || []).length, 3, "quadro do Jira na janela");
assert.equal((a.match(/class="linha"/g) || []).length, 4, "editor na janela do Coder");
assert.equal((a.match(/class="luz"/g) || []).length, 3, "luzes na janela dos Testes");
assert.ok(a.includes('class="lupa"'), "lupa na janela do Tech lead");
assert.equal((a.match(/class="feito"/g) || []).length, 2, "pilha com os feitos");
assert.equal((a.match(/class="nuvem"/g) || []).length, 3, "nuvens");
assert.equal((a.match(/class="rolo"/g) || []).length, 30, "a esteira");
assert.ok(a.includes(">KAN-1514<"), "o cartão");
assert.ok(a.includes('transform="translate(390 470)'), "cartão chegou no Coder (t=30)");
assert.ok(a.indexOf('class="rolo"') < a.indexOf(">KAN-1514<"), "o cartão fica em cima da esteira");
assert.equal((a.match(/class="tubo"/g) || []).length, 3, "bancada");
assert.ok(a.includes("#c9c2b4"), "bancada parada antes dos testes");
assert.ok(h({ etapa: "testes", de: 1 }).includes("#4a90c2"), "bancada rodando");
assert.ok(h({ etapa: "tech_lead", de: 2 }).includes("#3aa76d"), "bancada verde depois");
const fa = h({ etapa: "falhou", de: 2 });
assert.ok(fa.includes("#d9534f") && fa.includes(">FALHOU NOS TESTES<"), "falhou: vermelho e carimbo");
assert.ok(h({ etapa: "pronto", de: 3 }).includes(">APLICADO<"), "pronto: carimbo APLICADO");
assert.ok(!a.includes(">APLICADO<") && !a.includes(">FALHOU NOS TESTES<"), "sem carimbo no meio");
assert.ok(a.includes("translate(515 498) scale(0.55)"), "o boneco do coder ao lado do Coder");
assert.ok(a.includes("translate(1015 498) scale(0.6"), "o tech lead (14b) ao lado do Tech lead");
const z = h({ t: 999 });
assert.ok(z.includes(">qwen2.5-coder:7b está escrevendo o código<") && z.includes(">KAN-1513 aplicado<"), "legenda (inteira depois de digitar) e feed");
assert.ok(h({ nota: null }).length > 1000, "sem nota não quebra");
for (const k of Object.keys(ESTILOS)) assert.ok(h({ estilo: k }).includes(">✅<"), "estilo " + k);
assert.ok(h({ estilo: "nao-existe" }).includes(">✅<"), "estilo desconhecido cai no recorte-papel");

// Testes novos: voltas e motivo
const comVoltas = h({ voltas: 3 });
assert.ok(comVoltas.includes(">3<") && comVoltas.includes("voltas"), "mostra contador de voltas");

const comMotivo = h({ etapa: "falhou", motivo: "AssertionError: expected 5 got 3" });
assert.ok(comMotivo.includes("Por que falhou") && comMotivo.includes("AssertionError"), "mostra motivo da falha");

console.log("ok cena");