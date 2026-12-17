// LOGS_DIR=<pasta com _tartaro.json e _tartaro_erros.json> bash painel-anim/src/esteira/testar.sh src/mito/testes/tartaro.test.tsx
import assert from "node:assert/strict";
import React from "react";
import { existsSync, readFileSync } from "node:fs";
import { renderToStaticMarkup } from "react-dom/server";
import { Thumbnail } from "@remotion/player";
import { Raiz } from "../Widget";
import { cenaDaAba, rotasDaCena, TARTARO, TARTARO_ERROS } from "../dados";
import { abismoDe, bandoDe, calado, contaErro, MORADORES, planta, quemErrou } from "../tartaro/dados";
import { DUR } from "../tartaro/CenaTartaro";

const agora = Date.now() / 1000, H = 3600, TIPOS = Object.keys(MORADORES);
const erro = (tipo: string, horas: number, mais: Record<string, unknown> = {}) => ({ erro_id: `${tipo}${horas}`, categoria_erro: tipo, agente: "atlas", modelo: "phi4:14b", erro_bruto: "timed out", ocorrencias: 1, status: "aberto", atualizado_em: agora - horas * H, ...mais });
const resumo = (cats: [string, number][], recentes: unknown[] = []) => ({ total_ocorrencias: cats.reduce((s, c) => s + c[1], 0), erros_abertos: 3, por_categoria: cats.map(([categoria_erro, ocorr]) => ({ categoria_erro, unicos: 1, ocorr })), recentes, modelos_tartaro: [{ model: "gemma4:e4b", motivo: "Taxa 7d em 16.7%", banido_em: agora - H }] });

// 15 tipos, 15 moradores diferentes
assert.equal(TIPOS.length, 15); assert.equal(new Set(TIPOS.map((t) => MORADORES[t].nome)).size, 15);
assert.deepEqual([1, 10, 50, 150].map(bandoDe), [1, 2, 3, 4]);
// à solta até 24 h, acorrentado até 7 dias, depois pedra; resolvido também vira pedra
const ab = abismoDe(resumo([["timeout", 90], ["git_worktree", 25], ["loop_repeticao", 30], ["rede_http", 9], ["ssd_disco", 299], ["json_invalido", 4]]), { erros: [erro("timeout", 1), erro("git_worktree", 60), erro("rede_http", 2, { status: "resolvido" }), erro("ssd_disco", 3), erro("json_invalido", 200)] }, agora);
assert.deepEqual(Object.fromEntries(ab.celas.map((c) => [c.tipo, c.estado])), { ssd_disco: "solto", timeout: "solto", git_worktree: "preso", loop_repeticao: "pedra", rede_http: "pedra", json_invalido: "pedra" });
assert.equal(ab.celas[0].nome, "Cronos"); assert.ok(calado(ab.celas.find((c) => c.tipo === "git_worktree")!).includes("há 2 dias"));
// grave embaixo, comum em cima, ninguém por cima de ninguém
const { lugares } = planta(ab.celas); assert.equal(lugares.find((q) => q.c.tipo === "ssd_disco")!.y, 690); assert.equal(lugares.find((q) => q.c.tipo === "json_invalido")!.y, 300);
for (const a of lugares) for (const b of lugares) if (a !== b && a.y === b.y) assert.ok(Math.abs(a.x - b.x) >= (a.w + b.w) / 2 - 1);
// erro comum que vira praga chama as Fúrias; erro novo muda o evento; sem erro, abismo vazio
assert.ok(abismoDe(resumo([["timeout", 160]]), { erros: [erro("timeout", 1)] }, agora).celas[0].praga);
assert.notEqual(abismoDe(null, { erros: [erro("timeout", 1)] }, agora).celas[0].ev.id, abismoDe(null, { erros: [erro("timeout", 1), erro("timeout", 0)] }, agora).celas[0].ev.id);
for (const ruim of [null, {}, { por_categoria: "x", recentes: [null] }, []]) assert.equal(abismoDe(ruim, ruim, agora).eventos.length, 0);
assert.equal(contaErro("modelo 'phi4:14b' não instalado e o download falhou: volume externo (/Volumes/opa/ollama_models) com 7.7 GB livres (precisa 11.2 GB)"), "o modelo phi4:14b não coube no disco: há 7,7 GB livres e precisa de 11,2 GB.");
assert.equal(quemErrou("agente_roteirista"), "Roteirista");
assert.deepEqual(rotasDaCena(cenaDaAba("tartaro")).slice(0, 2), [TARTARO, TARTARO_ERROS]);

let n = 0;
const quadro = (dados: Record<string, unknown>, f: number) => { const h = renderToStaticMarkup(<Thumbnail component={Raiz} inputProps={{ aba: "tartaro", dados, carregando: false }} compositionWidth={1280} compositionHeight={400} durationInFrames={900000} fps={30} frameToDisplay={f} />); assert.ok(h.includes("<svg")); assert.ok(!/NaN|undefined|Infinity|\[object/.test(h), `quadro ${f}: ${/.{80}(NaN|undefined|Infinity|\[object).{40}/.exec(h)?.[0]}`); n++; return h; };
// cada morador, em cada estado e em cada tamanho de bando, do começo ao fim da visita
for (const t of TIPOS) for (const [h, selo] of [[1, "VEZES"], [60, "ACORRENTADO"], [400, "VIROU PEDRA"]] as const) for (const v of [3, 20, 80, 400]) {
  const d = { [TARTARO]: resumo([[t, v]], [erro(t, h)]) };
  for (const q of [10, 70, 90, 150, 250, 400]) { const s = quadro(d, DUR + q); assert.ok(s.includes(MORADORES[t].nome)); if (q === 250) assert.ok(s.includes(selo), `${t} ${selo}`); }
}
assert.ok(quadro({ [TARTARO]: { total_ocorrencias: 0, por_categoria: [], recentes: [] } }, 60).includes("vazio"));
const L = process.env.LOGS_DIR, ler = (x: string) => (L && existsSync(`${L}/${x}.json`) ? JSON.parse(readFileSync(`${L}/${x}.json`, "utf8")) : null);
if (L) for (let f = 0; f < DUR * 14; f += 31) quadro({ [TARTARO]: ler("_tartaro"), [TARTARO_ERROS]: ler("_tartaro_erros") }, f);
console.log(`tártaro: ${n} quadros ok${L ? " (com erros de verdade)" : ""}`);
