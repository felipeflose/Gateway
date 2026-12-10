import assert from "node:assert/strict";
import { daApi } from "../api";

const d = {
  agora: { app: "esteira-demo", alvo: "KAN-1514", etapa: "testes", modelo: "qwen2.5-coder:7b", quando: 1000 },
  passos: [
    { alvo: "KAN-1513", etapa: "pronto", quando: 900 },
    { alvo: "KAN-1514", etapa: "card", quando: 950 },
    { alvo: "KAN-1514", etapa: "coder", quando: 960 },
    { alvo: "KAN-1514", etapa: "testes", quando: 1000 },
  ],
  metricas: { nota: { valor: 3.9 } },
  execucoes: [{ status: "aplicado" }, { status: "falhou" }, { status: "aprovado" }],
};
const r = daApi(d, 1004);
assert.deepEqual(r, {
  etapa: "testes", de: 1, seg: 4, chave: "KAN-1514", titulo: "esteira-demo", modelo: "qwen2.5-coder:7b", nota: 3.9,
  frase: "KAN-1514 está nos testes · qwen2.5-coder:7b", feed: ["KAN-1514 · está escrevendo o código", "KAN-1514 · chegou um card novo"], feitos: 2,
});
// passo anterior de outro card: vem da casa de trás
const r2 = daApi({ ...d, passos: [{ alvo: "KAN-1", etapa: "pronto", quando: 1 }, { alvo: "KAN-1514", etapa: "testes", quando: 1000 }] }, 1000);
assert.equal(r2.de, 1);
assert.equal(r2.seg, 0);
// card novo: de = 0
assert.equal(daApi({ ...d, agora: { ...d.agora, etapa: "card" }, passos: [] }, 1000).de, 0);
// falhou vem dos testes; sem modelo a frase não tem o " · "
const f = daApi({ ...d, agora: { ...d.agora, etapa: "falhou", modelo: "" }, passos: [] }, 1000);
assert.equal(f.de, 2);
assert.equal(f.frase, "KAN-1514 falhou nos testes");
// relógio atrasado não dá tempo negativo
assert.equal(daApi(d, 900).seg, 0);
// sem nada (Gateway sem esteira ainda)
assert.deepEqual(daApi(null, 5), { etapa: "card", de: 0, seg: 999, chave: "—", titulo: "", modelo: "", nota: null,
  frase: "a esteira está esperando um card", feed: [], feitos: 0 });
assert.equal(daApi({ agora: d.agora }, 1000).nota, null, "sem métricas: nota null");
console.log("ok api");
