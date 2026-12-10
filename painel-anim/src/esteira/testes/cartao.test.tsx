import assert from "node:assert/strict";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { CartaoJira } from "../CartaoJira";

const h = renderToStaticMarkup(<svg><CartaoJira x={200} y={300} chave="KAN-1514" titulo="média em calc.py com lista vazia" cor="#e0533d" rot={4} /></svg>);
assert.ok(h.includes('transform="translate(200 300) rotate(4)"'));
assert.ok(h.includes(">KAN-1514<"));
assert.ok(h.includes(">média em calc.py c…<"), "título cortado em 18 letras + …");
assert.ok(h.includes('fill="#e0533d"'), "faixa com a cor da app");
const c = renderToStaticMarkup(<svg><CartaoJira x={0} y={0} chave="K-1" titulo="curto" cor="#000" rot={0} /></svg>);
assert.ok(c.includes(">curto<"));
console.log("ok cartao");
