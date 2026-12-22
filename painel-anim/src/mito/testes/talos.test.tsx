// bash painel-anim/src/esteira/testar.sh src/mito/testes/talos.test.tsx
import assert from "node:assert/strict";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { Thumbnail } from "@remotion/player";
import { cenaDaAba, ehLog, rotasDaCena, TALOS } from "../dados";
import { CenaTalos, EP } from "../talos/CenaTalos";
import { cenaTalosDe } from "../talos/dados";
import { Raiz } from "../Widget";

const quadro = (component: unknown, inputProps: object, frameToDisplay: number) => {
  const h = renderToStaticMarkup(<Thumbnail component={component as any} inputProps={inputProps} compositionWidth={1280} compositionHeight={400} durationInFrames={90000} fps={30} frameToDisplay={frameToDisplay} style={{ width: 1280, height: 400 }} />);
  assert.ok(!/NaN|undefined|Infinity|\[object/.test(h), `valor inválido no quadro ${frameToDisplay}`);
  return h;
};
const estado = (mem: object = {}, dec: object | null = {}) => ({
  memoria: { nivel: 1, livre_gb: 3.4, swap_gb: 4.2, wired_gb: 6.7, total_gb: 16, ...mem }, limite_swap_gb: 6,
  metricas: [{ id: "a", nome: "Travamentos", valor: 4, meta: "<= 0", ok: false, porque: "O objetivo é zero." }, { id: "b", nome: "Disco", valor: 17, meta: ">= 15", ok: true, porque: "" }],
  decisoes: dec === null ? [] : [{ id: 9, ts: 1797939393, quem: "regra", acao: "frear", porque: "só 0.4 GB livres", ajudou: 1, depois: { livre_gb: 9.7 }, ...dec }],
  analise: { quando: 1797937700, risco: "medio", diagnostico: "Memória normal agora." },
  programas_gb: { "Ollama (IA)": 5, Chrome: 0.9, "VS Code": 1.1, Java: 0.5, Node: 0.04 },
});

assert.deepEqual(cenaDaAba("talos"), { tipo: "talos" });
assert.deepEqual(rotasDaCena(cenaDaAba("talos")), [TALOS]);
assert.ok(ehLog(TALOS));

const d = cenaTalosDe(estado());
assert.deepEqual(d.episodios.map((e) => e.tipo), ["ronda", "decisao", "medida", "claude"]);
assert.deepEqual(d.navios.map((n) => n.nome), ["Ollama (IA)", "VS Code", "Chrome", "Java"]);
assert.match(d.episodios[1].texto, /só 0,4 GB livres/);
assert.match(d.episodios[2].texto, /meta: até 0/);
assert.equal(d.naMeta, 1);
assert.equal(d.perigo, 0);
assert.equal(cenaTalosDe(estado({ swap_gb: 6.1 })).perigo, 2);
assert.equal(cenaTalosDe(estado({ nivel: 2 })).perigo, 1);
// número que oscila não recomeça a cena; decisão nova recomeça
assert.equal(cenaTalosDe(estado({ livre_gb: 5 })).chave, d.chave);
assert.notEqual(cenaTalosDe(estado({}, { id: 10 })).chave, d.chave);

// a volta inteira, em todas as falas
for (let f = 0; f < EP * 4; f += 37) quadro(CenaTalos, { t: d, inicio: 0 }, f);
assert.match(quadro(CenaTalos, { t: d, inicio: 0 }, 40), /MAC MINI/);
assert.match(quadro(CenaTalos, { t: d, inicio: 0 }, EP + 150), /FILA FREADA/);
assert.match(quadro(CenaTalos, { t: d, inicio: 0 }, EP + 200), /ALIVIOU/);
// sem nada a soltar: não atira pedra nem inventa navio da fila
const nada = quadro(CenaTalos, { t: cenaTalosDe(estado({}, { acao: "nada" })), inicio: 0 }, EP + 200);
assert.match(nada, /NADA A SOLTAR/);
assert.ok(!nada.includes("FILA DE IA") && !nada.includes("ALIVIOU"));
// sem decisões, sem análise e sem dados
for (const t of [cenaTalosDe(estado({ nivel: 4, swap_gb: 8.4 }, null)), cenaTalosDe({}), cenaTalosDe(null)]) quadro(CenaTalos, { t, inicio: 0 }, 60);

assert.ok(!quadro(Raiz, { aba: "talos", dados: {}, carregando: false }, 10).includes("TALOS"));
assert.match(quadro(Raiz, { aba: "talos", dados: { [TALOS]: estado() }, carregando: false }, 40), /TALOS/);
console.log("ok - CenaTalos: ronda, freio, medidas e análise");
