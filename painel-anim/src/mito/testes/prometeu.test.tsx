// bash painel-anim/src/esteira/testar.sh src/mito/testes/prometeu.test.tsx
import assert from "node:assert/strict";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { Thumbnail } from "@remotion/player";
import { Raiz } from "../Widget";
import { ARENA, PANTEAO, rotasDaCena, cenaDaAba } from "../dados";
import { arenaDe, armaDe, arsenalDe, fichaDe, segundos, veredito } from "../prometeu/dados";
import { fimDaLuta, T } from "../prometeu/CenaPrometeu";
import { ARS, realDaArena } from "../prometeu/Arsenal";

const m = (model: string, nota_pct: number, latencia_s: number, instalado = true) => ({ model, nota_pct, latencia_s, instalado, size_gb: 8, fonte: "arena" });
const c = (id: string, nome: string, geral: unknown, inst: unknown, top3: unknown[]) => ({ id, nome, meta_latencia_s: 60, campeao_geral: geral, campeao_instalado: inst, top3, candidatos_medidos: top3.length });
const phi = m("phi4:14b", 100, 12.25), qwen = m("qwen2.5-coder:14b", 100, 12), mini = m("qwen2.5-coder:1.5b", 100, 2.3, false), ruim = m("qwen2.5-coder:14b", 0, 38.74);
const bruto = {
  estado_arena: { rodando: false }, total_medidos_geral: 69, garimpo: { contagem: { grande_demais: 167 } },
  placar: [{ model: "phi4:14b", size_gb: 8.4, arma: { nome: "Martelo de Hefesto" } }, { model: "qwen2.5-coder:14b", size_gb: 8.3, arma: { nome: "Machado de Cronos" } }],
  campeoes: { sql_dados: c("sql_dados", "SQL & Dados", qwen, qwen, [qwen, phi]), triagem_json: c("triagem_json", "Triagem", mini, phi, [mini, qwen]), sdd_spec: c("sdd_spec", "Especificação SDD (Odisseu)", phi, phi, [phi, ruim]), juiz_kpi: c("juiz_kpi", "Juiz de KPI", null, null, []) },
};

// dados
const a = arenaDe(bruto);
assert.deepEqual(a.provas.map((p) => p.lutadores.map((l) => l.modelo)), [["qwen2.5-coder:14b", "phi4:14b"], ["qwen2.5-coder:1.5b", "phi4:14b"], ["phi4:14b", "qwen2.5-coder:14b"], []]);
assert.equal(a.provas[0].lutadores[1].armaNome, "Martelo de Hefesto");
assert.equal(a.provas[2].nome, "Especificação SDD");
assert.equal(veredito(a.provas[0]), "qwen2.5-coder:14b venceu: os dois fizeram 100%, e ele foi mais rápido: 12 s contra 12,3 s.");
assert.ok(veredito(a.provas[1]).endsWith("Mas não está instalado: aqui o titular é phi4:14b."));
assert.equal(veredito(a.provas[2]), "phi4:14b venceu: acertou 100% e o rival, 0%.");
assert.equal(segundos(12.04), "12 s"); assert.equal(segundos(187.2), "187 s"); assert.equal(segundos(10), "10 s");
assert.deepEqual(["Arco de Bronze", "Maça de Atlas", "Tridente de Têmis", "Agulha de Atena", "Gládio de Ares", ""].map(armaDe), ["arco", "martelo", "lanca", "adaga", "espada", "espada"]);
const fins = fimDaLuta(a.provas[1].lutadores);
assert.ok(fins[0] === T.rapido && fins[1] > fins[0] && fins[1] <= T.lento, "o mais rápido termina antes, todos antes do veredito");
for (const lixo of [null, undefined, {}, [], { campeoes: "x" }, { campeoes: { a: null, b: { nome: "x", campeao_geral: { model: "y" } } } }]) assert.equal(arenaDe(lixo).provas.filter((p) => p.campeao).length, 0);
assert.deepEqual(rotasDaCena(cenaDaAba("prometeu")), [PANTEAO, ARENA, "/v1/panteao/prometeu"]);
// arsenal: todas as LLMs, sem repetir; voz e índice ficam de fora; lista toda "não instalada" = Ollama não respondeu
const ars = arsenalDe(bruto, { saude: { ranking: [{ model: "phi4:14b", total: 9 }, { model: "llama3:8b", total: 2 }, { model: "nomic-embed-text:latest", total: 5 }] } });
assert.deepEqual(ars.map((x) => [x.modelo, x.usos7d, x.instalado]), [["phi4:14b", 9, null], ["qwen2.5-coder:14b", null, null], ["llama3:8b", 2, null]]);
assert.equal(fichaDe(ars[0]), "Martelo de Hefesto: ainda sem prova na arena, ocupa 8,4 GB, usada 9 vezes em 7 dias.");

// cena
const pan = (mais = {}) => ({ agentes: [{ id: "prometeu", nome: "Prometeu", nota_slos_pct: 50, worker_ativo: true, slos: [], ...mais }] });
const quadro = (dados: Record<string, unknown>, f: number) => renderToStaticMarkup(
  <Thumbnail component={Raiz} inputProps={{ aba: "prometeu", dados, carregando: false }} compositionWidth={1280} compositionHeight={400} durationInFrames={99999} fps={30} frameToDisplay={f} />);
const D = { [PANTEAO]: pan(), [ARENA]: bruto };
let n = 0;
for (let f = 0; f < realDaArena(T.fim * 6); f += 13) { assert.ok(!/NaN|undefined|Infinity/.test(quadro(D, f)), `quadro ${f} limpo`); n++; }
assert.ok(quadro(D, realDaArena(190)).includes("69 modelos já foram medidos. 3 de 4 provas têm campeão."));
assert.ok(quadro(D, realDaArena(420)).includes("167 modelos são grandes demais"));
assert.ok(quadro(D, realDaArena(T.fim + T.recuo - 1)).includes("CAMPEÃO"));
assert.ok(quadro(D, realDaArena(T.fim * 4 + T.veredito - 1)).includes("Ninguém entrou"));
for (let f = 0; f < ARS; f += 40) assert.ok(quadro(D, f).includes("arsenal: 2 LLMs"));
const viva = quadro({ ...D, [ARENA]: { ...bruto, estado_arena: { rodando: true, modelo_atual: "phi4:14b", funcao_atual: "sql_dados", concluidos: 3, total: 10 } } }, 200);
assert.ok(viva.includes("AO VIVO") && viva.includes("Lutas prontas: 3 de 10") && !/\d+%/.test(viva.replace(/<[^>]+>/g, " ").replace("nota 50%", "")), "ao vivo não inventa nota");
assert.ok(quadro({ ...D, [PANTEAO]: pan({ pausado: true }) }, 90).includes("de folga"));
const nada = quadro({}, 90);
assert.ok(nada.includes("Os portões ainda não abriram") && !/\d+%/.test(nada.replace(/<[^>]+>/g, "")), "sem dado, sem número");
console.log(`prometeu: ${n} quadros ok`);
