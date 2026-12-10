import assert from "node:assert/strict";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { Selo } from "../Selo";

const s = (t: number, texto = "APROVADO", cor = "#1f7a4d") => renderToStaticMarkup(<svg><Selo x={960} y={300} texto={texto} cor={cor} t={t} /></svg>);
assert.equal(s(-1), "<svg></svg>", "antes de começar não desenha");
assert.ok(s(0).includes("scale(2.4)"), "começa grande");
assert.ok(s(5).includes("scale(1)") && s(50).includes("scale(1)"), "bate e fica");
assert.ok(s(10).includes(">APROVADO<") && s(10).includes('stroke="#1f7a4d"'));
assert.ok(s(10, "AJUSTE", "#c0392b").includes(">AJUSTE<"));
assert.ok(s(10).includes("rotate(-8)"));
console.log("ok selo");
