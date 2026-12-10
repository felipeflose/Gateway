import assert from "node:assert/strict";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { Legenda, letras } from "../Legenda";

const tema = { painelBg: "#fffaf0", painelTexto: "#22303c", texto: "#22303c", acento: "#e0533d", font: "Georgia, serif" };
assert.equal(letras("abcdef", 0), "");
assert.equal(letras("abcdef", 3), "ab");
assert.equal(letras("abcdef", 99), "abcdef");
const h = renderToStaticMarkup(<svg><Legenda frase="qwen2.5-coder:7b está escrevendo o código" t={999} feed={["KAN-1 aplicado", "KAN-2 falhou", "KAN-3", "KAN-4"]} tema={tema} /></svg>);
assert.ok(h.includes(">qwen2.5-coder:7b está escrevendo o código<"), "frase inteira");
assert.ok(h.includes(">KAN-1 aplicado<") && h.includes(">KAN-2 falhou<") && !h.includes(">KAN-3<"), "feed com 2 linhas");
assert.ok(h.includes('fill="#fffaf0"') && h.includes('fill="#22303c"'), "cores do tema");
assert.ok(h.includes('class="cursor"'), "cursor no fim da frase");
const v = renderToStaticMarkup(<svg><Legenda frase="" t={0} feed={[]} tema={tema} /></svg>);
assert.ok(!v.includes('class="feed"'), "sem feed não desenha a caixa do feed");
console.log("ok legenda");
