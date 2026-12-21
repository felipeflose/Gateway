// bash painel-anim/src/esteira/testar.sh src/mito/testes/iris.test.tsx
import assert from "node:assert/strict";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { Thumbnail } from "@remotion/player";
import { cenaIrisDe } from "../iris/dados";
import { CenaIris } from "../iris/CenaIris";
import { cenaDaAba, IRIS, rotasDaCena } from "../dados";
import { Raiz } from "../Widget";

function render(i: ReturnType<typeof cenaIrisDe>): string {
  const h = renderToStaticMarkup(
    <Thumbnail
      component={CenaIris as any}
      inputProps={{ i, inicio: 0 }}
      compositionWidth={1280}
      compositionHeight={400}
      durationInFrames={90000}
      fps={30}
      frameToDisplay={40}
      style={{ width: 1280, height: 400 }}
    />
  );
  assert.ok(h.includes("<svg"));
  assert.ok(!/NaN|undefined|Infinity|\[object/.test(h), "HTML inválido com NaN/undefined/Infinity/[object");
  return h;
}

assert.deepEqual(cenaDaAba("iris"), { tipo: "iris" });
assert.deepEqual(rotasDaCena(cenaDaAba("iris")), [IRIS]);

const amostra = {
  estado: { etapa: "acionando_odisseu", detalhe_atual: "Despachando KAN-2373 e KAN-2356" },
  saude: {
    epico: "KAN-2397",
    cards_ativos: 2,
    confirmados_zeus: 2,
    rebaixados_zeus: 0,
    assumidos_odisseu: 2,
    cards_concluidos: 0,
    cobertura_sla_pct: 100,
  },
  nota_slos_pct: 100,
  maturidade: { nivel_int: 5, nota_pct: 96 },
  fila_prioritaria: [
    { card_key: "KAN-2373", app: "falador", ordem_fila: 1, zeus_decisao: "aprovado", odisseu_status: "pronto_esteira", comentario_assumido: 1, plano_uma_linha: "Estancar janela Opus" },
    { card_key: "KAN-2356", app: "gateway", ordem_fila: 2, zeus_decisao: "aprovado", odisseu_status: "assumido", comentario_assumido: 1, plano_uma_linha: "Corrigir docs 13+13" },
  ],
};

const d = cenaIrisDe(amostra, 1000);
assert.equal(d.epico, "KAN-2397");
assert.equal(d.cards.length, 2);
assert.equal(d.topo?.key, "KAN-2373");

const html = render(d);
assert.match(html, /KAN-2373/);
assert.match(html, /KAN-2356/);
assert.match(html, /MUSE/);

const htmlVazio = render(cenaIrisDe({}, 1000));
assert.ok(htmlVazio.includes("KAN-2397"));

const abaSemDados = renderToStaticMarkup(
  <Thumbnail component={Raiz as any} inputProps={{ aba: "iris", dados: {}, carregando: false }} compositionWidth={1280} compositionHeight={400} durationInFrames={900} fps={30} frameToDisplay={10} style={{ width: 1280, height: 400 }} />
);
assert.ok(!abaSemDados.includes("MUSE"));

const abaComDados = renderToStaticMarkup(
  <Thumbnail component={Raiz as any} inputProps={{ aba: "iris", dados: { [IRIS]: amostra }, carregando: false }} compositionWidth={1280} compositionHeight={400} durationInFrames={900} fps={30} frameToDisplay={40} style={{ width: 1280, height: 400 }} />
);
assert.match(abaComDados, /KAN-2373/);

console.log("ok - CenaIris renderizou fila prioritária (KAN-2373 -> KAN-2356)");
