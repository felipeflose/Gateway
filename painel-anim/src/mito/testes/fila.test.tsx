// bash painel-anim/src/esteira/testar.sh src/mito/testes/fila.test.tsx   (caminho relativo a painel-anim/)
// A fila mostra AGENTES com a arma (modelo) na mão; guardião passa no Prometeu, app não.
import assert from "node:assert/strict";
import React from "react";
import { writeFileSync } from "node:fs";
import { renderToStaticMarkup } from "react-dom/server";
import { Thumbnail } from "@remotion/player";
import { ESTILOS, FilaAoVivo, MAX_FILA, type Cartao, type PropsFila } from "../../FilaAoVivo";
import { VISITA, VISITA_MS, agenteDe, armaDoModelo, armasDaArena } from "../../agentes";

// ---- de quem é a tarefa
assert.deepEqual(agenteDe({ app: "admin", category: "odisseu", caller: "odisseu" }), { id: "odisseu", nome: "Odisseu", guardiao: true });
assert.equal(agenteDe({ app: "falador", category: "sdlc" }).nome, "Atlas", "a esteira é do Atlas");
assert.equal(agenteDe({ app: "gateway", category: "prometeu_arena" }).nome, "Prometeu");
assert.equal(agenteDe({ app: "admin", category: "semideus" }).guardiao, true);
assert.deepEqual(agenteDe({ app: "investigador", category: "investigador" }), { id: "app:investigador", nome: "Investigador", guardiao: false });
assert.deepEqual(agenteDe({ app: "falador", category: "videos" }), { id: "app:falador", nome: "Falador", guardiao: false });
assert.equal(agenteDe({}).guardiao, false, "sem dados não quebra");

// ---- que arma é o modelo
const armas = armasDaArena({ placar: [{ model: "phi4:14b", arma: { nome: "Martelo de Hefesto · pesado" } }, { model: "x" }] });
assert.deepEqual(armas, { "phi4:14b": { arma: "martelo", nome: "Martelo de Hefesto" } });
assert.equal(armaDoModelo("qwen2.5-coder:7b", armas).arma, "espada");
assert.deepEqual(armasDaArena(null), {});

// ---- a cena
const REAL = Date.now, agora = 1_800_000_000_000;
Date.now = () => agora;
const ms = (q: number) => agora - (q / 30) * 1000;
const c = (agente: string, nome: string, model: string, slot: number, x: Partial<Cartao> = {}): Cartao => ({ id: `a:${agente}`, agente, nome, app: "admin", model, acao: "diagnosticar", titulo: "Diagnosticar KAN-339", prio: 2 + slot,
  fase: "fila", slot, deSlot: slot, tMov: ms(300), tEntra: ms(300), tFase: ms(300), ...x });
const base: PropsFila = { t0: agora, estilo: "recorte-papel", cartoes: [], placa: "AGUARDE", tPlaca: ms(99), cancelaAberta: false, tCancela: ms(99), frase: "", tFrase: ms(99), feed: ["16:46:02  Odisseu entrou na fila com phi4:14b para escrever"],
  pose: "oculos", tPose: ms(99), segundos: { base: 4, desde: ms(60), on: true }, maquinaModelo: "phi4:14b", armas: { ...armas, "qwen2.5-coder:7b": { arma: "machado", nome: "" }, "qwen2.5vl:7b": { arma: "lanca", nome: "" } } };
const pinta = (p: Partial<PropsFila>) => renderToStaticMarkup(<Thumbnail component={FilaAoVivo as any} inputProps={{ ...base, ...p }} compositionWidth={1280} compositionHeight={620} durationInFrames={9000} fps={30} frameToDisplay={40} style={{ width: 1280, height: 620 }} />);
const dentro = c("odisseu", "Odisseu", "phi4:14b", 0, { id: "t1", fase: "maquina", tMov: ms(200), titulo: "Odisseu: refinar KAN-360" });
const fila = [c("atlas", "Atlas", "phi4:14b", 0, { n: 3 }), c("app:investigador", "Investigador", "qwen2.5vl:7b", 1), c("socrates", "Sócrates", "qwen2.5-coder:1.5b", 2)];
const novo = (q: number) => c("nemesis", "Nêmesis", "qwen2.5-coder:7b", 2, { tForja: ms(q), tMov: ms(q), deSlot: -1 });
const passa = (q: number, forja?: boolean) => c("atlas", "Atlas", "phi4:14b", 0, { id: "t2", fase: "maquina", tMov: forja ? ms(q) + VISITA_MS : ms(q), ...(forja ? { tForja: ms(q) } : {}) });
const cenas: Record<string, Partial<PropsFila>> = {
  fila: { cartoes: [dentro, ...fila] },
  forja: { cartoes: [dentro, ...fila.slice(0, 2), novo(VISITA.pega + 8)], frase: "Prometeu entrega qwen2.5-coder:7b para Nêmesis" },
  armado: { cartoes: [dentro, ...fila.slice(0, 2), novo(VISITA.passa + 8)] },
  direto: { cartoes: [passa(VISITA.pega + 8, true)] },
  cerbero: { cartoes: [passa(34), fila[1]!], placa: "SIGA" },
  saida: { cartoes: [c("atlas", "Atlas", "phi4:14b", 0, { fase: "saida", ok: true, tMov: ms(24), tFase: ms(24) })], segundos: { base: 0, desde: agora, on: false } },
  cheia: { cartoes: [dentro, ...["atlas", "socrates", "odisseu", "hermes", "hestia", "argos"].slice(0, MAX_FILA).map((a, k) => c(a, a, "qwen2.5-coder:7b", k))], mais: 3 },
  downloads: { cartoes: fila, paraquedas: [{ model: "qwen2.5:3b", pct: 45, gb: 1.9, t: ms(90) }] },
  vazia: { segundos: { base: 0, desde: agora, on: false }, placa: "LIVRE", pose: "dormindo" },
};
// na oficina quem trabalha é o agente, de corpo inteiro, em todo tipo de tarefa
const texto = '{\n  "conseguiu": true,\n  "resumo": "Reformulado o card",\n  "descricao_nova": "Pedido: Padronizar"\n}';
const GENTE = ["odisseu", "atlas", "socrates", "app:investigador", "mnemosine", "egide"];
["escrever", "programar", "julgar", "diagnosticar", "vetorizar", "narrar", "conversar", "pensar", "resumir", "fazer_prova", "jogar", "dirigir"].forEach((acao, k) => {
  const q = c(GENTE[k % GENTE.length]!, "Agente", "phi4:14b", 0, { id: "t1", fase: "maquina", tMov: ms(200 + k * 9), acao });
  cenas[`of_${acao}`] = { cartoes: [q], ...(k % 2 ? {} : { vivo: { task_id: "t1", tail: k ? "O agente está escrevendo o plano do card agora mesmo. Nota: 8.5" : texto, chars: 60, prevChars: 60, t: agora } }) };
});
cenas.of_vivo_codigo = { cartoes: [c("odisseu", "Odisseu", "phi4:14b", 0, { id: "t1", fase: "maquina", tMov: ms(220), acao: "programar" })], vivo: { task_id: "t1", tail: texto, chars: 90, prevChars: 90, t: agora } };
cenas.of_falhou = { cartoes: [c("atlas", "Atlas", "phi4:14b", 0, { fase: "saida", ok: false, tMov: ms(24), tFase: ms(24) })], segundos: { base: 0, desde: agora, on: false } };
const saida = process.env.SAIDA;
for (const [nome, p] of Object.entries(cenas)) {
  const h = pinta(p);
  assert.ok(h.includes("<svg") && !/NaN|undefined/.test(h), `${nome}: desenho sem número quebrado`);
  assert.ok(h.includes("PROMETEU"), `${nome}: a forja está sempre lá`);
  if (saida) writeFileSync(`${saida}/${nome}.html`, `<body style="margin:0">${h}`);
}
const h = pinta(cenas.fila!);
for (const t of ["Atlas com phi4:14b", "Investigador com qwen2.5vl:7b", "×3", "Odisseu com phi4:14b"]) assert.ok(h.includes(t), `a fila mostra ${t}`);
for (const estilo of Object.keys(ESTILOS)) assert.ok(!/NaN/.test(pinta({ ...cenas.forja, estilo })), estilo);
Date.now = REAL;
console.log(`${Object.keys(cenas).length} cenas e ${Object.keys(ESTILOS).length} estilos ok`);
