// bash painel-anim/src/esteira/testar.sh src/mito/testes/dados.test.ts   (caminho relativo a painel-anim/)
import assert from "node:assert/strict";
import { cenaDaAba, delegacoesAbertas, detalhe, guardiaoDe, humorDaNota, meta, olimpoDe, pilaresDe, redeDe, rotasDaCena, semideusesDe } from "../dados";

const PAN = {
  agentes: [
    { id: "cerbero", nome: "Cérbero", icone: "🐺", cor: "#f97316", epiteto: "Guardião", n2_nome: "Hades", n2_icone: "👑",
      nota_slos_pct: 50, pausado: false, worker_ativo: true, detalhe_atual: "Ronda concluída 🔥 em 2.6s", resumo_curto: "x",
      slos: [{ nome: "1. Sucesso", ok: true, severidade: "ok" }, { nome: "2. RAM", ok: false, severidade: "critico" }, { nome: "3. Espera", ok: false, severidade: "media" }] },
    { id: "hermes", nome: "Hermes", pausado: true, worker_ativo: true, nota_slos_pct: 90, slos: [] },
  ],
  delegacoes: [
    { alvo: "cerbero:slo:ram", status: "pendente" }, { alvo: "cerbero:x", status: "concluida" }, { alvo: "hermes:y", status: "pendente" },
    { alvo: "KAN-10", status: "pendente" },
  ],
  feed_autonomo: [{ agente: "cerbero", detalhe: "Liberou 2 GB" }],
  resumo_global: { nota_slos_global_pct: 53.5, delegacoes_pendentes: 60 },
  semideuses: [{ app: "falador", nome: "Orfeu", icone: "🎵", cor: "#ec4899", saude: { status: "ok", erros_ativos: 0 } },
    { app: "investigador", nome: "Perseu", saude: { status: "critico", erros_ativos: 2 } }, { app: "z", nome: "Z", saude: {} }],
};

let n = 0;
const t = (nome: string, f: () => void) => { f(); n++; console.log("ok -", nome); };

t("aba operacional mostra o guardião dela", () => {
  assert.deepEqual(cenaDaAba("disco"), { tipo: "guardiao", id: "hestia" });
  assert.deepEqual(cenaDaAba("procs"), { tipo: "guardiao", id: "egide" });
  assert.deepEqual(cenaDaAba("jira"), { tipo: "guardiao", id: "odisseu" });
});
t("Arquitetura mostra a Rede Viva; Arquimedes usa panteão e arquitetura", () => {
  assert.deepEqual(cenaDaAba("arquitetura"), { tipo: "rede" });
  assert.deepEqual(rotasDaCena(cenaDaAba("arquitetura")), ["/v1/admin/arquitetura"]);
  assert.deepEqual(rotasDaCena(cenaDaAba("arquimedes")), ["/v1/admin/panteao", "/v1/admin/arquitetura"]);
  // o guardião usa o log dele, que responde rápido; o Panteão inteiro leva ~30 s
  assert.deepEqual(rotasDaCena(cenaDaAba("disco")), ["/v1/panteao/hestia", "/v1/semideuses"]);
  assert.deepEqual(rotasDaCena(cenaDaAba("panteao")), ["/v1/admin/panteao"]);
  assert.deepEqual(rotasDaCena(cenaDaAba("semideuses")), ["/v1/semideuses"]);
  assert.deepEqual(rotasDaCena(null), []);
});
t("pilares e rede da arquitetura; dados estranhos não quebram", () => {
  const arq = { score_arquitetura_pct: 76.2, pilares: [{ nome: "Fila 🐺", icone: "🐺", score_pct: 60 }],
    rede_agentes: { nos: [{ id: "socrates", nome: "Sócrates", nota_pct: 25, status: "critico" }], ligacoes: [{ de: "socrates", para: "olimpo", trilha: "cobranca", rotulo: "Cobra", valor: 1489 }] } };
  assert.deepEqual(pilaresDe(arq), [{ nome: "Fila", icone: "🐺", score: 60 }]);
  const r = redeDe(arq);
  assert.equal(r.score, 76.2);
  assert.equal(r.rede!.nos[0].id, "socrates");
  assert.equal(r.rede!.ligacoes[0].valor, 1489);
  assert.equal(redeDe({}).rede, null);
  assert.deepEqual(pilaresDe(null), []);
});
t("Fila já tem animação: sem palco; a Esteira tem o Atlas", () => {
  assert.equal(cenaDaAba("ai"), null);
  assert.deepEqual(cenaDaAba("esteira"), { tipo: "esteira" });
  assert.equal(cenaDaAba("inexistente"), null);
});
t("as 28 abas restantes têm palco", () => {
  const abas = ["aovivo","overview","olimpo","socrates","panteao","semideuses","arquitetura","arquimedes","apps","argos","procs","egide",
    "cerbero","atlas","modelos","prometeu","disco","hestia","bancos","demeter","whatsapp","hermes","catalog","mnemosine","jira","odisseu","audit","nemesis"];
  for (const a of abas) assert.notEqual(cenaDaAba(a), null, a);
});
t("céu pela nota", () => {
  assert.equal(humorDaNota(null), "noite");
  assert.equal(humorDaNota(80), "dia");
  assert.equal(humorDaNota(55), "tarde");
  assert.equal(humorDaNota(54.9), "tempestade");
});
t("guardião: frase sem emoji, SLOs com severidade, delegações abertas", () => {
  const g = guardiaoDe(PAN, "cerbero")!;
  assert.equal(g.frase, "Ronda concluída em 2.6s");
  assert.deepEqual(g.slos.map((s) => s.sev), ["ok", "bad", "warn"]);
  assert.equal(g.delegacoes, 1);
  assert.equal(g.ativo, true);
  assert.equal(g.n2, "Hades");
});
t("metas trazem valor e detalhe, lidos pelo id; 'critica' é vermelho", () => {
  const g = guardiaoDe({ agentes: [{ id: "argos", nome: "Argos", slos: [
    { id: "apps_paradas", nome: "Apps paradas", valor: 2, unidade: " ", severidade: "critica", detalhe: "falador, investigador" }] }] }, "argos")!;
  assert.equal(meta(g, "apps_paradas"), 2);
  assert.equal(detalhe(g, "apps_paradas"), "falador, investigador");
  assert.equal(g.slos[0].sev, "bad");
  assert.equal(g.slos[0].unidade, "");
  assert.equal(meta(g, "nao_existe"), null);
});
t("guardião pausado avisa e não fica ativo", () => {
  const g = guardiaoDe(PAN, "hermes")!;
  assert.equal(g.pausado, true);
  assert.equal(g.ativo, false);
  assert.match(g.frase, /pausado/);
});
t("guardião que não existe: null", () => assert.equal(guardiaoDe(PAN, "zeus"), null));
t("JSON vazio ou estranho não quebra", () => {
  assert.equal(guardiaoDe({}, "cerbero"), null);
  assert.equal(guardiaoDe(null, "cerbero"), null);
  assert.deepEqual(olimpoDe(undefined).guardioes, []);
  assert.deepEqual(semideusesDe("x"), []);
  assert.equal(delegacoesAbertas({ delegacoes: "x" }, "cerbero"), 0);
});
t("Olimpo: nota geral e a última ação do feed com o nome do guardião", () => {
  const o = olimpoDe(PAN);
  assert.equal(o.guardioes.length, 2);
  assert.equal(o.nota, 53.5);
  assert.equal(o.abertas, 60);
  assert.equal(o.frase, "Cérbero: Liberou 2 GB");
  assert.equal(o.ultimo, "cerbero");
  assert.equal(olimpoDe({ agentes: [] }).ultimo, "");
});
t("semideuses: status da saúde, desconhecido vira alerta", () => {
  assert.deepEqual(semideusesDe(PAN).map((s) => s.status), ["ok", "critico", "alerta"]);
  assert.equal(semideusesDe(PAN)[1].erros, 2);
});
console.log(`${n} testes ok`);
