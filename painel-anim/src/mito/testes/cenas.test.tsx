// bash painel-anim/src/esteira/testar.sh src/mito/testes/cenas.test.tsx   (caminho relativo a painel-anim/)
// Renderiza o palco de cada uma das 28 abas em vários quadros, com o panteão de verdade (gravado) e com dados vazios.
import assert from "node:assert/strict";
import React from "react";
import { readFileSync, existsSync } from "node:fs";
import { renderToStaticMarkup } from "react-dom/server";
import { Thumbnail } from "@remotion/player";
import { Raiz } from "../Widget";
import { cenaDaAba } from "../dados";

const ABAS = ["aovivo","overview","olimpo","socrates","panteao","semideuses","arquitetura","arquimedes","apps","argos","procs","egide",
  "cerbero","atlas","modelos","prometeu","disco","hestia","bancos","demeter","whatsapp","hermes","catalog","mnemosine","jira","odisseu","audit","nemesis"];
const AMOSTRA = process.env.PANTEAO_JSON && existsSync(process.env.PANTEAO_JSON) ? JSON.parse(readFileSync(process.env.PANTEAO_JSON, "utf8")) : null;

const quadro = (aba: string, pan: unknown, f: number) => renderToStaticMarkup(
  <Thumbnail component={Raiz} inputProps={{ aba, pan, carregando: false }} compositionWidth={1280} compositionHeight={400}
    durationInFrames={9000} fps={30} frameToDisplay={f} />,
);

let n = 0;
for (const aba of ABAS) {
  for (const pan of [null, {}, AMOSTRA].filter((p, i) => i < 2 || p !== null)) {
    for (const f of [0, 45, 400]) {
      const html = quadro(aba, pan, f);
      assert.ok(html.includes("<svg"), `${aba} desenha um svg (quadro ${f})`);
      n++;
    }
  }
}
// Com o panteão gravado, o guardião certo aparece em cada aba
if (AMOSTRA) {
  const nomes: Record<string, string> = Object.fromEntries((AMOSTRA.agentes || []).map((a: { id: string; nome: string }) => [a.id, a.nome]));
  for (const aba of ABAS) {
    const c = cenaDaAba(aba)!;
    if (c.tipo === "guardiao") assert.ok(quadro(aba, AMOSTRA, 45).includes(nomes[c.id].toUpperCase()), `${aba} mostra ${nomes[c.id]}`);
  }
  assert.ok(quadro("olimpo", AMOSTRA, 45).includes("ZEUS NO OLIMPO"), "olimpo");
}
// Fila e Esteira não ganham palco
assert.equal(quadro("ai", {}, 10).includes("<svg"), false, "aba ai sem palco");
assert.equal(quadro("esteira", {}, 10).includes("<svg"), false, "aba esteira sem palco");
console.log(`${n} quadros ok${AMOSTRA ? " (com o panteão de verdade)" : ""}`);
