// bash painel-anim/src/esteira/testar.sh src/mito/testes/cenas.test.tsx   (caminho relativo a painel-anim/)
// Renderiza o palco de cada uma das 28 abas em vários quadros: com dados vazios e com o panteão e a arquitetura de verdade
// (gravados em PANTEAO_JSON e ARQUITETURA_JSON, quando existem).
import assert from "node:assert/strict";
import React from "react";
import { readFileSync, existsSync } from "node:fs";
import { renderToStaticMarkup } from "react-dom/server";
import { Thumbnail } from "@remotion/player";
import { Raiz } from "../Widget";
import { cenaDaAba, ARQUITETURA, PANTEAO } from "../dados";

const ABAS = ["aovivo","overview","olimpo","socrates","panteao","semideuses","arquitetura","arquimedes","apps","argos","procs","egide",
  "cerbero","atlas","modelos","prometeu","disco","hestia","bancos","demeter","whatsapp","hermes","catalog","mnemosine","jira","odisseu","audit","nemesis"];
const ler = (v?: string) => (v && existsSync(v) ? JSON.parse(readFileSync(v, "utf8")) : null);
const PAN = ler(process.env.PANTEAO_JSON), ARQ = ler(process.env.ARQUITETURA_JSON);
const REAL = PAN || ARQ ? { ...(PAN ? { [PANTEAO]: PAN } : {}), ...(ARQ ? { [ARQUITETURA]: ARQ } : {}) } : null;

const quadro = (aba: string, dados: Record<string, unknown>, f: number) => renderToStaticMarkup(
  <Thumbnail component={Raiz} inputProps={{ aba, dados, carregando: false }} compositionWidth={1280} compositionHeight={400}
    durationInFrames={9000} fps={30} frameToDisplay={f} />,
);

let n = 0;
const conjuntos: Record<string, unknown>[] = [{}, { [PANTEAO]: {}, [ARQUITETURA]: {} }, ...(REAL ? [REAL] : [])];
for (const aba of ABAS) {
  for (const dados of conjuntos) {
    for (const f of [0, 45, 400, 1200]) {               // 1200: o guardião já andou pela rota de trabalho
      assert.ok(quadro(aba, dados, f).includes("<svg"), `${aba} desenha um svg (quadro ${f})`);
      n++;
    }
  }
}
if (PAN) {
  const nomes: Record<string, string> = Object.fromEntries((PAN.agentes || []).map((a: { id: string; nome: string }) => [a.id, a.nome]));
  for (const aba of ABAS) {
    const c = cenaDaAba(aba)!;
    if (c.tipo === "guardiao") assert.ok(quadro(aba, REAL!, 45).includes(nomes[c.id].toUpperCase()), `${aba} mostra ${nomes[c.id]}`);
  }
  assert.ok(quadro("olimpo", REAL!, 45).includes("ZEUS NO OLIMPO"), "olimpo");
  // a fila real do Cérbero aparece como texto da cena
  const fila = (PAN.agentes.find((a: { id: string }) => a.id === "cerbero").slos || []).find((s: { id: string }) => s.id === "fila_profundidade");
  if (fila) assert.ok(quadro("cerbero", REAL!, 45).includes(`${Math.round(fila.valor)} na fila`), "cérbero mostra a fila real");
}
if (ARQ) {
  const r = quadro("arquitetura", REAL!, 45);
  assert.ok(r.includes("REDE VIVA DOS AGENTES"), "rede viva");
  for (const no of ARQ.rede_agentes.nos) assert.ok(r.includes(no.nome), `rede tem ${no.nome}`);
  // o templo do Arquimedes tem uma coluna por pilar real (a nota de cada um aparece embaixo)
  const t = quadro("arquimedes", REAL!, 45);
  for (const p of ARQ.pilares) assert.ok(t.includes(`${Math.round(p.score_pct)}%`), `pilar ${p.nome}`);
}
assert.equal(quadro("ai", {}, 10).includes("<svg"), false, "aba ai sem palco");
assert.equal(quadro("esteira", {}, 10).includes("<svg"), false, "aba esteira sem palco");
console.log(`${n} quadros ok${REAL ? " (com dados de verdade)" : ""}`);
