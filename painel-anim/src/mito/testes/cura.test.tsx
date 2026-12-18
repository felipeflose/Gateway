// SAIDA=<pasta> grava cada cena em HTML para fotografar.
import assert from "node:assert/strict";
import React from "react";
import { mkdirSync, writeFileSync } from "node:fs";
import { renderToStaticMarkup } from "react-dom/server";
import { Thumbnail } from "@remotion/player";
import { CenaCura, T } from "../cura/CenaCura";
import { consultaDe, quando, type Consulta } from "../cura/dados";
import { cenaDaAba, rotasDaCena, CURA } from "../dados";
import { Raiz } from "../Widget";

const agora = 1_800_000_000;
const placar = [{ agente: "prometeu", pontos: 1869 }, { agente: "atlas", pontos: 510 }];
const cura = (status: string, mais: Record<string, unknown> = {}) => ({
  cura_id: "c1", agente: "atlas", status, criado_em: agora - 3600, pontos_antes: 510, pontos_depois: status === "mantida" ? 220 : status === "revertida" ? 700 : null,
  diagnostico: { diagnostico: "O Atlas devolve JSON sem fechar a chave quando o log é grande.", causas: [{ causa: "JSON cortado no fim", prova: "json_invalido 40x" }, { causa: "esquece o campo status", prova: "Sócrates: 12 reclamações" }], fora_do_manual: ["RAM curta no phi4:14b"] },
  confirmacao: { confirma: status !== "recusada", motivo: status === "recusada" ? "Os erros vêm da memória, não do manual." : "Os 40 erros de JSON sustentam as duas regras.", regras_aprovadas: status === "recusada" ? [] : ["Feche sempre o JSON.", "Inclua o campo status."] },
  resumo: "Duas regras novas e um exemplo de saída.", fora_do_manual: ["RAM curta no phi4:14b"], ...mais,
});
const estado = (x: Record<string, unknown>) => ({ andamento: null, cota: { sem_cota_ate: null }, proximo: { agente: "prometeu", pontos: 1869 }, placar, curas: [], ...x });

// ---- os dados
const vazio = consultaDe(estado({}), agora);
assert.equal(vazio.modo, "vazio"); assert.equal(vazio.paciente, "prometeu");
const vivo = consultaDe(estado({ andamento: { agente: "atlas", etapa: "palamedes", cura_id: "c9", desde: agora - 75 } }), agora);
assert.deepEqual([vivo.modo, vivo.etapa, vivo.paciente, vivo.pontos, Math.round(vivo.desde)], ["ao_vivo", "palamedes", "atlas", 510, 75]);
const dorme = consultaDe(estado({ cota: { sem_cota_ate: agora + 40 * 3600 }, curas: [cura("aplicada")] }), agora);
assert.equal(dorme.modo, "sem_cota"); assert.equal(dorme.paciente, "prometeu");
assert.equal(consultaDe(estado({ cota: { sem_cota_ate: agora - 10 } }), agora).modo, "vazio", "cota que já voltou não conta");
const rec = consultaDe(estado({ curas: [cura("recusada")] }), agora);
assert.deepEqual([rec.modo, rec.desfecho, rec.regras.length, rec.fora[0]], ["replay", "recusada", 0, "RAM curta no phi4:14b"]);
assert.equal(rec.provas[0], "JSON cortado no fim");
const err = consultaDe(estado({ curas: [cura("erro", { confirmacao: null, erro: "agy sem cota", etapa_erro: null })] }), agora);
assert.equal(err.etapaErro, "palamedes", "sem confirmação, quem errou foi Palamedes");
for (const ruim of [null, {}, [], { curas: [null, 3], placar: "x", andamento: { etapa: "zeus" } }]) assert.equal(consultaDe(ruim, agora).modo, "vazio");
const comNv = consultaDe({ ...estado({ cota: { sem_cota_ate: agora + 40 * 3600 }, andamento: { agente: "atlas", etapa: "asclepio", desde: agora - 30 } }), nvidia: true }, agora);
assert.deepEqual([comNv.modo, comNv.motor], ["ao_vivo", "NVIDIA"], "com a NVIDIA, a falta de cota do agy não para a consulta");
assert.equal(consultaDe(estado({}), agora).motor, "agy");
assert.match(quando(agora), /^(dom|seg|ter|qua|qui|sex|sáb) \d\d:\d\d$/);
assert.deepEqual(rotasDaCena(cenaDaAba("cura")), [CURA]);

// ---- a cena
let n = 0;
const pinta = (c: Consulta, f: number, inicio?: number) => {
  const h = renderToStaticMarkup(<Thumbnail component={CenaCura as any} inputProps={{ c, inicio }} compositionWidth={1280} compositionHeight={400} durationInFrames={900000} fps={30} frameToDisplay={f} style={{ width: 1280, height: 400 }} />);
  assert.ok(h.includes("<svg")); assert.ok(!/NaN|undefined|Infinity|\[object/.test(h), `quadro ${f}: ${/.{80}(NaN|undefined|Infinity|\[object).{40}/.exec(h)?.[0]}`); n++; return h;
};
const cenas: Record<string, string> = {};
const rep = (s: string, mais = {}) => consultaDe(estado({ curas: [cura(s, mais)] }), agora);
for (const [nome, c] of Object.entries({ aplicada: rep("aplicada"), mantida: rep("mantida"), revertida: rep("revertida"), recusada: rec, erro: err })) {
  for (const t of [T.a0 + 60, T.b0 + 90, T.b1 - 10, T.c0 + 80, T.d0 + 30, T.d0 + 100]) cenas[`${nome}_${t}`] = pinta(c, 1000 + t, 1000);
}
for (const e of ["asclepio", "palamedes", "mentor"]) cenas[`vivo_${e}`] = pinta(consultaDe(estado({ andamento: { agente: "atlas", etapa: e, desde: agora - 95 } }), agora), 1100, 1000);
cenas.sem_cota = pinta(dorme, 400, 0);
cenas.vazio = pinta(vazio, 400, 0);
cenas.vivo_nvidia = pinta(comNv, 1100, 1000);
assert.ok(cenas.vivo_nvidia.includes("pela NVIDIA, há") && cenas.vivo_nvidia.includes("cura o manual de quem erra · NVIDIA"));
// o texto real aparece
assert.ok(cenas[`aplicada_${T.a0 + 60}`].includes("O Atlas devolve JSON"));
assert.ok(cenas[`recusada_${T.b0 + 90}`].includes("Os erros vêm da memória"));
assert.ok(cenas[`mantida_${T.d0 + 100}`].includes("CURADO"));
assert.ok(cenas[`revertida_${T.d0 + 100}`].includes("VOLTOU O ANTIGO"));
assert.ok(cenas[`erro_${T.c0 + 80}`].includes("TÁRTARO"), "o selo de erro aparece em quem errou");
assert.ok(cenas.sem_cota.includes("SEM COTA"));
assert.ok(cenas.vivo_palamedes.includes("pelo agy, há 1 min 35 s"), "ao vivo conta o tempo da etapa");
// pela aba (o widget só desenha com dados)
assert.equal(renderToStaticMarkup(<Thumbnail component={Raiz as any} inputProps={{ aba: "cura", dados: {}, carregando: false }} compositionWidth={1280} compositionHeight={400} durationInFrames={900} fps={30} frameToDisplay={5} />).includes("TEMPLO"), false);
assert.ok(renderToStaticMarkup(<Thumbnail component={Raiz as any} inputProps={{ aba: "cura", dados: { [CURA]: estado({}) }, carregando: false }} compositionWidth={1280} compositionHeight={400} durationInFrames={900} fps={30} frameToDisplay={5} />).includes("TEMPLO DE ASCLÉPIO"));

if (process.env.SAIDA) { mkdirSync(process.env.SAIDA, { recursive: true }); for (const [k, h] of Object.entries(cenas)) writeFileSync(`${process.env.SAIDA}/${k}.html`, h); }
console.log(`templo: ${n} quadros ok`);
