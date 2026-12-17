// bash painel-anim/src/esteira/testar.sh src/mito/testes/socrates.test.tsx
import assert from "node:assert/strict";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { Thumbnail } from "@remotion/player";
import { Raiz } from "../Widget";
import { INTERROGATORIOS, PANTEAO, rotasDaCena, cenaDaAba, guardiaoDe } from "../dados";
import { MAX_CASOS, MAX_POR_SUSPEITO, metaFalada, quadroDe, verdadeDe } from "../socrates/dados";
import { T } from "../socrates/CenaSocrates";

const r = (kpi_id: string, alvo: string, mais = {}) => ({ kpi_id, kpi_nome: `🏛️ ${alvo} · 1. Métrica ${kpi_id}`, alvo_agente: alvo, valor_atual: "45", meta: "<= 2", veredito: "RUIM",
  acao_n1: "Atlas rodou autocura N1 (0 ação(ões)) · Card KAN-1987 na Esteira falhou/expirou (status=enviado_jira)", cobranca_n2: "🏛️ Atlas cobrou ⚖️ Têmis (N2 · c9da)", status: "cobrado_n2", ...mais });

// dados: limpa emoji, traduz a meta, acha o parceiro, fica com a conversa mais nova de cada métrica
const q = quadroDe({ interrogatorios: [r("a", "atlas"), r("a", "atlas", { valor_atual: "velho" }), r("b", "hermes", { status: "resolvido_n1", cobranca_n2: "", valor_atual: "não equipada", meta: "equipada" })] });
assert.equal(q.casos.length, 2);
assert.deepEqual([q.casos[0].kpi, q.casos[0].valor, q.casos[0].meta, q.casos[0].parceiro, q.casos[0].desfecho], ["Métrica a", "45", "no máximo 2", "Têmis", "parceiro"]);
assert.equal(q.casos[0].resposta, "Atlas tentou se curar e não achou o que fazer; o card KAN-1987 falhou na esteira");
assert.equal(q.casos[0].pergunta, 'atlas, por que "Métrica a" está em 45, se a meta é no máximo 2?');
assert.ok(q.casos[1].pergunta.includes('segue "não equipada"'));
assert.equal(q.casos[1].desfecho, "resolvido");
assert.equal(metaFalada(">= 80%"), "pelo menos 80%");
assert.equal(metaFalada("= 0"), "0");
// um suspeito com dezenas de casos não toma o quadro
const muitos = quadroDe({ interrogatorios: [...Array.from({ length: 40 }, (_, k) => r("p" + k, "prometeu")), ...["atlas", "hermes", "argos", "egide", "hestia", "demeter", "nemesis"].map((a) => r(a, a))] });
assert.ok(muitos.casos.length <= MAX_CASOS && muitos.suspeitos.length <= 6);
assert.ok(muitos.casos.filter((c) => c.suspeito === "prometeu").length <= MAX_POR_SUSPEITO);
assert.ok(muitos.casos.every((c) => muitos.suspeitos.some((s) => s.id === c.suspeito)));
for (const lixo of [null, undefined, {}, [], { interrogatorios: "x" }, { interrogatorios: [null, {}, { kpi_id: "x" }] }]) assert.deepEqual(quadroDe(lixo).casos, []);

// a verdade nunca é inventada
const pan = (det: string, mais = {}) => ({ agentes: [{ id: "socrates", nome: "Sócrates", nota_slos_pct: 25, worker_ativo: true, slos: [{ id: "kpis_no_verde", nome: "x", valor: 1, detalhe: det }], ...mais }] });
assert.deepEqual(verdadeDe(guardiaoDe(pan("65/122 BOM"), "socrates")), { ok: 65, total: 122 });
assert.equal(verdadeDe(guardiaoDe(pan(""), "socrates")), null);
assert.equal(verdadeDe(null), null);
assert.deepEqual(rotasDaCena(cenaDaAba("socrates")), [PANTEAO, INTERROGATORIOS]);

// cena
const bruto = { interrogatorios: [r("a", "atlas"), r("b", "hermes", { status: "resolvido_n1", cobranca_n2: "" }), r("c", "cerbero", { status: "em_esteira" }), r("d", "desconhecido", { status: "novo" })] };
const quadro = (dados: Record<string, unknown>, f: number) => renderToStaticMarkup(
  <Thumbnail component={Raiz} inputProps={{ aba: "socrates", dados, carregando: false }} compositionWidth={1280} compositionHeight={400} durationInFrames={99999} fps={30} frameToDisplay={f} />);
const D = { [PANTEAO]: pan("65/122 BOM"), [INTERROGATORIOS]: bruto };
let n = 0;
for (let f = 0; f < T.fim * 6; f += 23) { const s = quadro(D, f); assert.ok(!/NaN|undefined|Infinity/.test(s), `quadro ${f} limpo`); n++; }
assert.ok(quadro(D, 250).includes("65 de 122 perguntas têm resposta"));
assert.ok(quadro(D, T.fim + T.pergunta - 5).includes("CASO 1 DE 4"));
assert.ok(quadro(D, T.fim + T.recuo - 1).includes("Agora quem responde é Têmis."));
assert.ok(quadro(D, T.fim * 2 + T.carimbo + 20).includes("RESPONDIDA"));
const fim = quadro({ ...D, [PANTEAO]: pan("122/122 BOM") }, 90);
assert.ok(fim.includes("CASO ENCERRADO") && !fim.includes("SEM SOLUÇÃO"));
assert.ok(quadro({ ...D, [PANTEAO]: pan("65/122 BOM", { pausado: true }) }, 90).includes("de folga"));
const nada = quadro({}, 90);
assert.ok(nada.includes("Procurando pistas") && !/\d+\/\d+/.test(nada.replace(/<[^>]+>/g, "")), "sem dado, sem número");
console.log(`sócrates: ${n} quadros ok`);
