// SAIDA=<pasta> grava cada cena em HTML para fotografar.
import assert from "node:assert/strict";
import React from "react";
import { mkdirSync, writeFileSync } from "node:fs";
import { renderToStaticMarkup } from "react-dom/server";
import { Thumbnail } from "@remotion/player";
import { CenaHercules } from "../hercules/CenaHercules";
import { lutaDe, type Luta } from "../hercules/dados";
import { cenaDaAba, rotasDaCena, HERCULES } from "../dados";
import { Raiz } from "../Widget";

const agora = 1_800_000_000;
const fams = [
  { categoria: "rede_http", origem: "panteao", agente: "socrates", pontos: 1471, ocorrencias: 1471, erros: 4, ordem: 3300, motivo: "Sócrates cobrou 34× em 24 h · ainda acontecendo (6 h)" },
  { categoria: "ssd_disco", origem: "core", agente: "hestia", pontos: 1372, ocorrencias: 686, erros: 3 },
  { categoria: "download_modelo", origem: "cerbero", agente: "cerbero", pontos: 448, ocorrencias: 224, erros: 2 },
  { categoria: "modelo_incompativel_400", origem: "ai_queue", agente: "investigador", pontos: 216, ocorrencias: 72, erros: 2 },
];
const trab = (status: string, mais: Record<string, unknown> = {}) => ({ trabalho_id: "t1", categoria: "rede_http", origem: "panteao", agente: "socrates", status, pontos: 1471,
  resumo: { causa: "O Sócrates chama a própria porta sem esperar o reinício.", o_que_mudei: "Espera o Gateway voltar antes de perguntar." }, erro: null, criado_em: agora - 3600, ...mais });
const estado = (x: Record<string, unknown>) => ({ andamento: null, tartaro: { abertos: 340, ocorrencias: 5200 }, socrates: { perguntas: 40, elogios: 10 }, familias: fams, proximo: fams[0], trabalhos: [], ...x });

// ---- os dados
const pronto = lutaDe(estado({}), agora);
assert.deepEqual([pronto.modo, pronto.alvo?.nome, pronto.alvo?.quem, pronto.doze.length, pronto.vencidos], ["pronto", "Caronte", "Sócrates", 4, 0]);
const vivo = lutaDe(estado({ andamento: { etapa: "trabalhando", trabalho_id: "t9", familia: fams[1], desde: agora - 300 } }), agora);
assert.deepEqual([vivo.modo, vivo.etapa, vivo.alvo?.nome, vivo.doze[1].estado, Math.round(vivo.desde)], ["ao_vivo", "trabalhando", "Cronos", "lutando", 300]);
const venceu = lutaDe(estado({ trabalhos: [trab("vencido")], familias: fams.slice(1), proximo: fams[1] }), agora);
assert.deepEqual([venceu.modo, venceu.fim, venceu.vencidos, venceu.doze[0].estado, venceu.doze[0].nome], ["replay", "vencido", 1, "vencido", "Caronte"]);
assert.equal(lutaDe(estado({ trabalhos: [trab("aplicado")] }), agora).alvo?.estado, "ferido");
for (const ruim of [null, {}, [], { trabalhos: [null, 3], familias: "x", andamento: { etapa: "zeus" } }]) assert.ok(["vazio", "pronto"].includes(lutaDe(ruim, agora).modo));
assert.equal(lutaDe({ familias: [], trabalhos: [] }, agora).modo, "vazio");
assert.deepEqual(rotasDaCena(cenaDaAba("hercules")), [HERCULES]);

// ---- a cena
let n = 0;
const pinta = (l: Luta, f: number, inicio?: number) => {
  const h = renderToStaticMarkup(<Thumbnail component={CenaHercules as any} inputProps={{ l, inicio }} compositionWidth={1280} compositionHeight={400} durationInFrames={900000} fps={30} frameToDisplay={f} style={{ width: 1280, height: 400 }} />);
  assert.ok(h.includes("<svg")); assert.ok(!/NaN|undefined|Infinity|\[object/.test(h), `quadro ${f}: ${/.{80}(NaN|undefined|Infinity|\[object).{40}/.exec(h)?.[0]}`); n++; return h;
};
const cenas: Record<string, string> = {};
for (const e of ["testando_antes", "trabalhando", "testando", "aplicando", "reiniciando"])
  for (const t of [5, 31, 60]) cenas[`vivo_${e}_${t}`] = pinta(lutaDe(estado({ andamento: { etapa: e, trabalho_id: "t9", familia: fams[0], desde: agora - 300 } }), agora), 1000 + t, 1000);
for (const s of ["vencido", "aplicado", "parcial", "sem_efeito", "revertido", "reprovado", "sem_mudanca", "esperando", "erro"])
  for (const t of [10, 90]) cenas[`${s}_${t}`] = pinta(lutaDe(estado({ trabalhos: [trab(s, s === "reprovado" ? { erro: "sem teste novo ou mudado" } : {})] }), agora), 1000 + t, 1000);
cenas.pronto = pinta(pronto, 400, 0);
const ajuda = lutaDe(estado({ trabalhos: [trab("aplicado", { motor: "claude" })] }), agora);
assert.equal(ajuda.motor, "n2");
cenas.ajuda_claude = pinta(ajuda, 1090, 1000);
cenas.vivo_claude = pinta(lutaDe(estado({ andamento: { etapa: "trabalhando", trabalho_id: "t9", familia: fams[0], desde: agora - 60, motor: "claude" } }), agora), 1040, 1000);
cenas.vivo_kimi = pinta(lutaDe(estado({ andamento: { etapa: "trabalhando", trabalho_id: "t9", familia: fams[0], desde: agora - 60, motor: "nvidia/moonshotai/kimi-k3.1-pro" } }), agora), 1040, 1000);
assert.ok(cenas.ajuda_claude.includes("IOLAU") && cenas.ajuda_claude.includes("o Claude entrou na luta"));
assert.ok(cenas.vivo_claude.includes("com a ajuda do Claude"));
assert.ok(cenas.vivo_kimi.includes("com o Kimi da NVIDIA") && !cenas.vivo_kimi.includes("IOLAU"));
cenas.vazio = pinta(lutaDe({ tartaro: { abertos: 0 }, familias: [], trabalhos: [] }, agora), 400, 0);
// o texto real aparece
assert.ok(cenas.pronto.includes("O Olimpo manda: próximo trabalho é Caronte") && cenas.pronto.includes("Sócrates cobrou 34×"));
assert.ok(cenas.vivo_trabalhando_31.includes("POW"), "o golpe da clava acerta");
assert.ok(cenas.vivo_trabalhando_31.includes("Há 5 min"));
assert.ok(cenas.vencido_90.includes("VENCIDO") && cenas.vencido_90.includes("Espera o Gateway voltar"));
assert.ok(cenas.reprovado_90.includes("BARRADO") && cenas.reprovado_90.includes("sem teste novo"));
assert.ok(cenas.pronto.includes("Sócrates elogia 25%") && cenas.pronto.includes("340 erros no Tártaro"));
assert.ok(cenas.vazio.includes("Tártaro está vazio"));
// pela aba (o widget só desenha com dados)
const aba = (dados: object) => renderToStaticMarkup(<Thumbnail component={Raiz as any} inputProps={{ aba: "hercules", dados, carregando: false }} compositionWidth={1280} compositionHeight={400} durationInFrames={900} fps={30} frameToDisplay={10} style={{ width: 1280, height: 400 }} />);
assert.ok(!aba({}).includes("HÉRCULES"));
assert.ok(aba({ [HERCULES]: estado({}) }).includes("HÉRCULES"));

if (process.env.SAIDA) { mkdirSync(process.env.SAIDA, { recursive: true }); for (const [k, h] of Object.entries(cenas)) writeFileSync(`${process.env.SAIDA}/${k}.html`, h); }
console.log(`hércules: ${n} quadros ok`);
