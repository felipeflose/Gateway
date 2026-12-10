import assert from "node:assert/strict";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { Boneco, maos } from "../Boneco";

const r = (estado: any, f = 20) => renderToStaticMarkup(<svg><Boneco model="qwen2.5-coder:7b" f={f} x={545} y={498} estado={estado} /></svg>);
assert.ok(r("trabalhando").includes('transform="translate(545 498) scale(0.55)"'), "no lugar, escala 0.55 do 7B");
assert.ok(renderToStaticMarkup(<svg><Boneco model="qwen2.5-coder:14b" f={0} x={0} y={0} estado="esperando" /></svg>).includes("scale(0.6"), "14B fica maior");
assert.ok(r("trabalhando", 0) !== r("trabalhando", 7), "digitando: as mãos mexem");
assert.deepEqual(maos("feliz", 0).maoD, { x: 66, y: -215 });
assert.deepEqual(maos("susto", 5), { maoD: { x: 30, y: -170 }, maoE: { x: -30, y: -170 }, olhos: "susto", boca: 0.6 });
assert.deepEqual(maos("trabalhando", 0), { maoD: { x: 42, y: -60 }, maoE: { x: -42, y: -54 }, olhos: "foco", boca: 0 });
assert.deepEqual(maos("esperando", 0), { maoD: { x: 42, y: -36 }, maoE: { x: -42, y: -36 }, olhos: "abertos", boca: 0.15 });
for (const e of ["trabalhando", "feliz", "susto", "esperando"]) assert.ok(r(e).length > 500, e);
console.log("ok boneco");
