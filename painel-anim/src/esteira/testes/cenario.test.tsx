import assert from "node:assert/strict";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { Nuvens, Esteira, xNuvem } from "../Cenario";

assert.equal(xNuvem(0, 0), -100 + 120);
assert.equal(xNuvem(0, 100), -100 + 160);
assert.equal(xNuvem(2, 0), -100 + 980);
assert.equal(xNuvem(0, 3700), -100 + ((120 + 1480) % 1480));
const n = renderToStaticMarkup(<svg><Nuvens f={0} /></svg>);
assert.equal((n.match(/class="nuvem"/g) || []).length, 3);
assert.ok(n.includes('transform="translate(20 90)"'));
const e0 = renderToStaticMarkup(<svg><Esteira f={0} /></svg>), e1 = renderToStaticMarkup(<svg><Esteira f={10} /></svg>);
assert.equal((e0.match(/class="rolo"/g) || []).length, 30, "um rolo a cada 40 px de 60 a 1220");
assert.ok(e0.includes('y="504"'), "a lona em cima do chão");
assert.ok(e0.includes('stroke-dasharray="12 10"'));
assert.ok(e0 !== e1, "a lona e os rolos andam");
console.log("ok cenario");
