// bash painel-anim/src/esteira/testar.sh src/mito/testes/esteira.test.tsx
import assert from "node:assert/strict";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { Thumbnail } from "@remotion/player";
import { cenaDaAba, ehLog, rotasDaCena, SDLC } from "../dados";
import { CenaEsteira, EP } from "../esteira/CenaEsteira";
import { cenaEsteiraDe, PARADO_S } from "../esteira/dados";
import { Raiz } from "../Widget";

const quadro = (component: unknown, inputProps: object, frameToDisplay: number) => {
  const h = renderToStaticMarkup(<Thumbnail component={component as any} inputProps={inputProps} compositionWidth={1280} compositionHeight={400} durationInFrames={90000} fps={30} frameToDisplay={frameToDisplay} style={{ width: 1280, height: 400 }} />);
  assert.ok(!/NaN|undefined|Infinity|\[object/.test(h), `valor inválido no quadro ${frameToDisplay}`);
  return h;
};
const AGORA = 1797941400;
const estado = (agora: object = {}, execs: object[] | null = null, tarefa: object = {}) => ({
  agora: { app: "investigador", alvo: "KAN-3053", spec: "card", etapa: "coder", modelo: "qwen2.5-coder:7b", volta: 1, quando: AGORA - 120, porque: "primeiro da escada", ...agora },
  passos: [{ alvo: "KAN-3053", etapa: "card", quando: AGORA - 130 }, { alvo: "KAN-3053", etapa: "coder", quando: AGORA - 120 }, { alvo: "KAN-3053", etapa: "testes", quando: AGORA - 60 }],
  tarefas: [{ id: "ai_1", status: "queued", created_at: AGORA - 180, started_at: null, ...tarefa }],
  execucoes: execs ?? [
    { key: "KAN-2497", app: "gateway", status: "aplicado", voltas: 1, motivo: "", inicio: AGORA - 9000, fim: AGORA - 8000 },
    { key: "KAN-2373", app: "falador", status: "falhou", voltas: 4, motivo: "tests/test_sdlc_janela.py:40: AssertionError", inicio: AGORA - 900, fim: AGORA - 300 },
  ],
  metricas: { fila: { na_fila: 1, rodando: 0, espera_media_s: 362, falhas_7d_pct: 40 } },
  dora: { deployment_frequency: 5, change_lead_time_s: 657.5 },
});

assert.deepEqual(cenaDaAba("esteira"), { tipo: "esteira" });
assert.deepEqual(rotasDaCena(cenaDaAba("esteira")), [SDLC]);
assert.ok(ehLog(SDLC));

const d = cenaEsteiraDe(estado(), AGORA);
assert.deepEqual(d.episodios.map((e) => e.tipo), ["agora", "fila", "resultado", "metricas"]);
assert.equal(d.card.estacao, 1);
assert.equal(d.fila.pedido, "esperando");
assert.equal(d.fila.haMin, 3);
assert.equal(d.fila.esperaMin, 6);
assert.match(d.episodios[0].texto, /KAN-3053, do investigador.*qwen2\.5-coder:7b escreve o código \(tentativa 1\)/);
assert.match(d.episodios[1].texto, /espera a vez há 3 min.*40% das chamadas falharam/);
// a última entrega é a mais recente: o KAN-2373 falhou nos testes
assert.equal(d.ultima?.key, "KAN-2373");
assert.equal(d.ultima?.ok, false);
assert.equal(d.ultima?.parada, 2);
assert.match(d.episodios[3].texto, /1 de 2 cards aplicados.*5 entregas em 7 dias, 11 min do card ao main/);
// estações: testes, tech lead e pronto; falhou cai onde estava no passo anterior
assert.equal(cenaEsteiraDe(estado({ etapa: "testes" }), AGORA).card.estacao, 2);
assert.equal(cenaEsteiraDe(estado({ etapa: "tech_lead" }), AGORA).card.estacao, 3);
assert.equal(cenaEsteiraDe(estado({ etapa: "pronto" }), AGORA).card.estacao, 4);
assert.equal(cenaEsteiraDe(estado({ etapa: "falhou" }), AGORA).card.estacao, 2);
assert.equal(cenaEsteiraDe(estado({}, null, { status: "running", started_at: AGORA - 300 }), AGORA).fila.haMin, 5);
// a ampulheta fica na estação que pediu à fila: código ou revisão
assert.equal(d.fila.estacao, 1);
const rev = cenaEsteiraDe(estado({ etapa: "tech_lead", modelo: "phi4:14b" }), AGORA);
assert.equal(rev.fila.estacao, 3);
assert.match(rev.episodios[1].texto, /O pedido da revisão espera a vez há 3 min/);
assert.equal(cenaEsteiraDe(estado({ etapa: "testes" }), AGORA).fila.estacao, 1);
const lendo = cenaEsteiraDe(estado({ etapa: "tech_lead" }, null, { status: "running", started_at: AGORA - 120 }), AGORA);
assert.match(lendo.episodios[1].texto, /O tech lead está revisando há 2 min/);
assert.match(quadro(CenaEsteira, { d: lendo, inicio: 0 }, EP + 150), /O TECH LEAD REVISA/);
// o tempo de espera que cresce não recomeça a cena; etapa nova recomeça
assert.equal(cenaEsteiraDe(estado(), AGORA + 60).chave, d.chave);
assert.notEqual(cenaEsteiraDe(estado({ etapa: "testes" }), AGORA).chave, d.chave);
// sem passo novo há muito tempo: o Atlas descansa
const parado = cenaEsteiraDe(estado({ quando: AGORA - PARADO_S - 60 }), AGORA);
assert.ok(parado.card.parado);
assert.match(parado.episodios[0].texto, /espero a próxima rodada/);

// a volta inteira, em todas as falas e situações
for (const t of [d, parado, cenaEsteiraDe(estado({ etapa: "pronto" }), AGORA), cenaEsteiraDe(estado({ etapa: "falhou" }), AGORA)])
  for (let f = 0; f < EP * 4; f += 31) quadro(CenaEsteira, { d: t, inicio: 0 }, f);
assert.match(quadro(CenaEsteira, { d, inicio: 0 }, 40), /ATLAS/);
assert.match(quadro(CenaEsteira, { d, inicio: 0 }, 40), /KAN-3053/);
assert.match(quadro(CenaEsteira, { d, inicio: 0 }, EP + 150), /NA FILA HÁ 3 MIN/);
assert.match(quadro(CenaEsteira, { d, inicio: 0 }, EP * 2 + 260), /PAROU EM TESTES/);
const ok = cenaEsteiraDe(estado({}, [{ key: "KAN-2497", app: "gateway", status: "aplicado", voltas: 1, motivo: "", inicio: AGORA - 900, fim: AGORA - 300 }]), AGORA);
assert.match(quadro(CenaEsteira, { d: ok, inicio: 0 }, EP * 2 + 290), /NO MAIN/);
// sem execuções, sem fila e sem dados
for (const t of [cenaEsteiraDe(estado({}, []), AGORA), cenaEsteiraDe({}, AGORA), cenaEsteiraDe(null, AGORA)]) for (let f = 0; f < EP * 3; f += 97) quadro(CenaEsteira, { d: t, inicio: 0 }, f);
assert.equal(cenaEsteiraDe(null, AGORA).episodios[0].tipo, "agora");

assert.ok(!quadro(Raiz, { aba: "esteira", dados: {}, carregando: false }, 10).includes("ATLAS"));
assert.match(quadro(Raiz, { aba: "esteira", dados: { [SDLC]: estado() }, carregando: false }, 40), /ATLAS/);
console.log("ok - CenaEsteira: Atlas leva o card, fila, última entrega e placar");
