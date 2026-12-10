import assert from "node:assert/strict";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { Bancada } from "../Bancada";

const r = (s: "rodando" | "ok" | "falha" | "parada", f = 30) => renderToStaticMarkup(<svg><Bancada x={640} status={s} f={f} /></svg>);
for (const s of ["rodando", "ok", "falha", "parada"] as const) assert.equal((r(s).match(/class="tubo"/g) || []).length, 3, "3 tubos em " + s);
assert.ok(r("ok").includes("#3aa76d"), "verde quando ok");
assert.ok(r("falha").includes("#d9534f"), "vermelho quando falha");
assert.ok(r("rodando").includes("#4a90c2"), "azul rodando");
assert.ok(r("parada").includes("#c9c2b4"), "cinza parada");
assert.ok(r("rodando", 0) !== r("rodando", 40), "o líquido mexe com o frame");
assert.ok(r("ok").includes(">✓<") && r("falha").includes(">✗<"), "placa do resultado");
assert.ok(!r("rodando").includes(">✓<") && !r("parada").includes(">✗<"), "sem placa no meio");
console.log("ok bancada");
