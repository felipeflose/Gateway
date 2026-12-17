// bash painel-anim/src/esteira/testar.sh src/mito/testes/logs.test.ts
// O motor das cenas: do log para o evento, sem inventar nada.
import assert from "node:assert/strict";
import { deAcao, desfechoDe, dirige, eventosDoAgente, eventosDoFeed, eventosDosSemideuses, fala, haQuanto, junta, ROTEIRO_VAZIO, type Evento } from "../oficios/logs";

// sem log, sem evento
assert.deepEqual(eventosDoAgente("cerbero", null, null), []);
assert.deepEqual(eventosDoFeed(null), []); assert.deepEqual(eventosDosSemideuses({}), []);

// desfecho segue o status do log
assert.equal(desfechoDe("autocura", "Autocura: zumbi derrubado"), "resolvido");
assert.equal(desfechoDe("autocura", "Autocura (0 ações)"), "semefeito");
assert.equal(desfechoDe("autocura", "Delegado (cooldown ativo)"), "semefeito");
assert.equal(desfechoDe("delegado", "x"), "parceiro"); assert.equal(desfechoDe("erro", "x"), "falhou"); assert.equal(desfechoDe("aberto", "x"), "tarefa");
assert.equal(desfechoDe("nao_resolvido", "x"), "tarefa", "não resolvido não é resolvido");

assert.equal(desfechoDe("autocura", "Limpeza preventiva liberou 0.00 GB (agora 15.3 GB)"), "semefeito");
assert.equal(desfechoDe("autocura", "Limpeza preventiva liberou 2.10 GB"), "resolvido");
assert.equal(desfechoDe("autocura", "Arquimedes acionou hermes para recuperar o pilar"), "parceiro");
// tarefa com resultado no log não fica "em andamento"
const eg = eventosDoAgente("egide", { passos: [{ etapa: "escaneando", alvo: "pilulas", detalhe: "Gerando", ts: 50 }], acoes: [{ acao_id: "s", tipo: "sbom_gerado", alvo: "pilulas", detalhe: "SBOM gerado", status: "autocura", atualizado_em: 50 }] }, null);
assert.deepEqual(eg.map((e) => e.desfecho), ["resolvido"]);

// frase legível
assert.equal(fala("qwen2.5-coder:7b levou 128.4s, versão 2.0.8"), "qwen2.5-coder:7b levou 128,4s, versão 2.0.8."); assert.equal(fala("4 jobs presa(s)"), "4 jobs presas.");
assert.equal(fala("🔥 fila `cheia`"), "fila cheia."); assert.ok(fala("a ".repeat(300)).length <= 166);

const ac = (id: string, ts: number, extra = {}) => ({ acao_id: id, tipo: "zumbi_tarefa", alvo: "t1", app: "falador", detalhe: "tarefa presa", acao_tomada: "derrubada", status: "autocura", atualizado_em: ts, ...extra });
// repetidos contam vezes e vale o mais novo; a mesma linha vinda de duas fontes conta uma vez só
const j = junta([deAcao(ac("a", 10), "cerbero"), deAcao(ac("b", 20), "cerbero"), deAcao(ac("b", 20), "cerbero")]);
assert.equal(j.length, 1); assert.equal(j[0].vezes, 2); assert.equal(j[0].quando, 20);

// um agente não toma a cena sozinho
const feed = { feed_autonomo: Array.from({ length: 9 }, (_, k) => ({ ...ac("f" + k, 100 - k, { alvo: "x" + k }), agente: k < 8 ? "nemesis" : "atlas" })) };
assert.deepEqual(eventosDoFeed(feed).map((e) => e.agente), ["nemesis", "nemesis", "nemesis", "atlas"]);

// hora do log
assert.equal(haQuanto(1000, 1030), "AGORA"); assert.equal(haQuanto(1000, 1000 + 600), "HÁ 10 MIN"); assert.equal(haQuanto(1000, 1000 + 86400), "HÁ 1 DIA"); assert.equal(haQuanto(0, 5), "NO LOG");

// roteiro: passa os eventos em ordem; o que chega novo entra na virada, nunca no meio da cena
const ev = (id: string, desfecho: Evento["desfecho"] = "resolvido") => ({ ...junta([deAcao(ac(id, 1, { alvo: id }), "x")])[0], id, desfecho });
const A = [ev("a"), ev("b")]; let r = dirige(ROTEIRO_VAZIO(), A, 0, 100);
assert.equal(r.e?.id, "a"); assert.equal(r.novo, false);
r = dirige(r, [ev("n"), ...A], 50, 100); assert.equal(r.e?.id, "a", "não corta a cena no meio");
r = dirige(r, [ev("n"), ...A], 100, 100); assert.equal(r.e?.id, "n"); assert.equal(r.novo, true);
r = dirige(r, [ev("n"), ...A], 200, 100); assert.equal(r.novo, false, "novo só uma vez");
r = dirige(r, [], 230, 100); assert.ok(r.e); r = dirige(r, [], 320, 100); assert.equal(r.e, null);
console.log("logs ok");
