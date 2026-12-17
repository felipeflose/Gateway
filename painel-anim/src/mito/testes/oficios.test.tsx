// LOGS_DIR=<pasta com <agente>.json> bash painel-anim/src/esteira/testar.sh src/mito/testes/oficios.test.tsx
// Cada guardião encena cada tipo de log, do começo ao fim, com os cinco desfechos. Com LOGS_DIR, também os logs de verdade.
import assert from "node:assert/strict";
import React from "react";
import { existsSync, readFileSync } from "node:fs";
import { renderToStaticMarkup } from "react-dom/server";
import { Thumbnail } from "@remotion/player";
import { Raiz } from "../Widget";
import { logDe, ARQUITETURA, PANTEAO, SEMIDEUSES } from "../dados";
import { SELO, T } from "../oficios/CenaOficio";

const TIPOS: Record<string, string[]> = {
  cerbero: ["instalar_arma", "zumbi_tarefa", "liberar_ram", "destravar_fila", "slo_fila"], atlas: ["parte_falha"], odisseu: ["auditoria"], hestia: ["limpeza_ssd", "postgres_tamanho", "backup_falho"],
  egide: ["sbom_gerado", "porta_publica"], hermes: ["webhook_falho"], argos: ["app_parada"], mnemosine: ["openmetadata_offline", "sync_falhou"], nemesis: ["pico_negados"],
  demeter: ["auditoria_bancos", "orfaos_sem_fk", "tabela_sem_pk"], arquimedes: ["autocura_pilar"],
};
const STATUS: [string, string, string][] = [["autocura", "feito", "RESOLVIDO"], ["autocura", "Forçou (0 ações)", "SEM EFEITO"], ["delegado", "Delegado para Apolo", "COM O PARCEIRO"], ["erro", "não deu", "FALHOU"], ["aberto", "vendo", "EM ANDAMENTO"]];
const semi = { semideuses: [{ app: "falador", nome: "Orfeu", saude: { status: "critico", erros_ativos: 2, achados: [{ tipo: "fila", titulo: "fila represada" }] } }, { app: "gateway", nome: "Quíron", saude: { status: "ok", erros_ativos: 0 } }],
  milagres_recentes: ["enviado_jira", "em_esteira", "concluido", "falhou"].map((status, k) => ({ milagre_id: "m" + k, app: k % 2 ? "gateway" : "falador", card_key: "KAN-" + k, titulo: "conserto " + k, status, criado_em: 100 - k })) };
const quadro = (aba: string, dados: Record<string, unknown>, f: number) => renderToStaticMarkup(<Thumbnail component={Raiz} inputProps={{ aba, dados, carregando: false }} compositionWidth={1280} compositionHeight={400} durationInFrames={90000} fps={30} frameToDisplay={f} />);
let n = 0;
const confere = (aba: string, dados: Record<string, unknown>, f: number) => { const h = quadro(aba, dados, f); assert.ok(h.includes("<svg"), `${aba} ${f}`); assert.ok(!/NaN|undefined|Infinity|\[object/.test(h), `${aba} quadro ${f}: ${/.{60}(NaN|undefined|Infinity|\[object).{40}/.exec(h)?.[0]}`); n++; return h; };
const MOMENTOS = [0, 40, 100, T.solta + 8, T.bate + 2, T.selo + 30, T.recuo + 12, T.fim - 2];
const todos = Object.values(SELO).map((s) => s.texto);

for (const [id, tipos] of Object.entries(TIPOS)) for (const tipo of tipos) for (const [status, acao, selo] of STATUS) {
  const a = { acao_id: "a", agente: id, tipo, alvo: "falador", app: "falador", detalhe: `caso de ${tipo}`, acao_tomada: acao, status, atualizado_em: 1000 };
  const ag = { id, nome: id, slos: [], worker_ativo: true, pausado: false };
  const dados = id === "arquimedes" ? { [PANTEAO]: { agentes: [ag], feed_autonomo: [a] }, [SEMIDEUSES]: semi } : { [logDe(id)]: { meta: ag, estado: { etapa: "x", worker_ativo: true }, slos: [], acoes: [a], passos: [] }, [SEMIDEUSES]: semi };
  for (const f of MOMENTOS) { const h = confere(id, dados, f); if (f === T.selo + 30) { assert.ok(h.includes(selo), `${id}/${tipo}/${status} mostra ${selo}`); assert.ok(!todos.some((s) => s !== selo && h.includes(s)), `${id}/${tipo}/${status}: só o desfecho do log`); } }
  for (const aba of ["panteao", "olimpo"]) confere(aba, { [PANTEAO]: { agentes: [ag, { ...ag, id: "atlas", nome: "Atlas" }], feed_autonomo: [a] } }, T.selo + 30);
}
for (let f = 0; f < T.fim * 7; f += 27) confere("semideuses", { [SEMIDEUSES]: semi }, f);

// pausado: dorme e não encena nada
const dorme = quadro("hermes", { [logDe("hermes")]: { meta: { nome: "Hermes" }, estado: { etapa: "x", pausado: true, worker_ativo: true }, acoes: [{ tipo: "webhook_falho", alvo: "w", detalhe: "w", status: "autocura", atualizado_em: 1 }] } }, T.selo + 30);
assert.ok(dorme.includes("folga") && !todos.some((s) => dorme.includes(s)));

const L = process.env.LOGS_DIR, ler = (x: string) => (L && existsSync(`${L}/${x}.json`) ? JSON.parse(readFileSync(`${L}/${x}.json`, "utf8")) : null);
if (L) for (const aba of [...Object.keys(TIPOS), "panteao", "semideuses", "olimpo"]) {
  const d: Record<string, unknown> = { [SEMIDEUSES]: ler("_semideuses"), [PANTEAO]: ler("_panteao"), [ARQUITETURA]: ler("_arq"), [logDe(aba)]: ler(aba) };
  for (let f = 0; f < T.fim * 12; f += 61) confere(aba, d, f);
}
console.log(`${n} quadros ok${L ? " (com logs de verdade)" : ""}`);
