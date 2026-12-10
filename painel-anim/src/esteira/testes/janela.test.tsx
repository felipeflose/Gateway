import assert from "node:assert/strict";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { Janela, larguraLinha } from "../Janela";

const j = (tipo: any, f: number, ativa = true, n = 3) => renderToStaticMarkup(<svg><Janela tipo={tipo} f={f} ativa={ativa} n={n} /></svg>);
// quadro do Jira
assert.ok(j("quadro", 0).includes('fill="#c8955a"'));
assert.equal((j("quadro", 0).match(/class="nota"/g) || []).length, 3);
// editor do coder: digita linha por linha
assert.equal(larguraLinha(0, 0, true), 0);
assert.equal(larguraLinha(0, 10, true), 30);
assert.equal(larguraLinha(1, 10, true), 0);
assert.equal(larguraLinha(1, 40, true), 60);
assert.equal(larguraLinha(3, 119, true), 40);
assert.equal(larguraLinha(2, 5, false), 100);
assert.equal(larguraLinha(0, 130, true), 30, "recomeça a cada 120 frames");
assert.ok(j("editor", 0).includes('fill="#1e1e2e"'));
assert.equal((j("editor", 50).match(/class="linha"/g) || []).length, 4);
assert.ok(j("editor", 0).includes('class="cursor"') && !j("editor", 0, false).includes('class="cursor"'), "cursor só ativa");
// luzes dos testes
assert.equal((j("testes", 0).match(/class="luz"/g) || []).length, 3);
assert.ok(j("testes", 0).includes('fill="#f2c14e"'), "uma luz acesa quando ativa");
assert.ok(!j("testes", 0, false).includes('fill="#f2c14e"'), "apagadas quando não ativa");
assert.ok(j("testes", 0) !== j("testes", 10), "a luz anda");
// lupa do tech lead
assert.ok(j("lupa", 0).includes('class="lupa"'));
assert.ok(j("lupa", 0) !== j("lupa", 20), "a lupa anda quando ativa");
assert.equal(j("lupa", 0, false), j("lupa", 20, false), "parada quando não ativa");
// pilha de prontos
assert.equal((j("pilha", 0, true, 4).match(/class="feito"/g) || []).length, 4);
assert.equal((j("pilha", 0, true, 9).match(/class="feito"/g) || []).length, 5, "no máximo 5");
assert.equal((j("pilha", 0, true, 0).match(/class="feito"/g) || []).length, 0);
console.log("ok janela");
