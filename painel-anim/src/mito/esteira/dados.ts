// 🌍 Atlas e a esteira SDLC: GET /v1/sdlc -> modelo puro para a cena animada (testes/esteira.test.tsx).

import { ESTACOES, eventosDaEsteira, fala } from "../oficios/logs";

export type Tipo = "agora" | "fila" | "resultado" | "metricas";
export type Episodio = { tipo: Tipo; quem: string; texto: string };
export type Ultima = { key: string; ok: boolean; parada: number; quando: number };
export type CenaEsteiraDados = {
  chave: string;
  /** card em cena agora; estacao: 0 card, 1 código, 2 testes, 3 revisão, 4 aplicado */
  card: { alvo: string; app: string; estacao: number; fim: "" | "pronto" | "falhou"; modelo: string; volta: number; parado: boolean };
  /** o pedido de código na fila de IA */
  fila: { naFila: number; rodando: number; esperaMin: number; falhasPct: number; pedido: "" | "esperando" | "escrevendo"; haMin: number; estacao: number };
  ultima: Ultima | null;
  aplicados: number; cards: number;
  episodios: Episodio[];
};

type O = Record<string, unknown>;
const ob = (v: unknown): O => (v && typeof v === "object" && !Array.isArray(v) ? (v as O) : {});
const arr = (v: unknown): O[] => (Array.isArray(v) ? v.map(ob) : []);
const num = (v: unknown, def = 0) => { const n = v === null || v === undefined || v === "" ? NaN : Number(v); return Number.isFinite(n) ? n : def; };
const s = (v: unknown) => String(v ?? "").trim();
const min = (seg: number) => Math.max(0, Math.round(seg / 60));
const hora = (ts: number) => new Date(ts * 1000).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
export const ESTACAO: Record<string, number> = { card: 0, coder: 1, testes: 2, tech_lead: 3, pronto: 4 };
const QUEM: Record<number, string> = { 1: "de código", 3: "da revisão" };
/** Card sem passo novo há mais que isso: o Atlas descansa (a esteira está entre rodadas). */
export const PARADO_S = 45 * 60;

export function cenaEsteiraDe(estado: unknown, agoraS: number): CenaEsteiraDados {
  const e = ob(estado), ag = ob(e.agora), passos = arr(e.passos), m = ob(e.metricas), fq = ob(m.fila);
  const alvo = s(ag.alvo), etapa = s(ag.etapa), quando = num(ag.quando);
  // falhou: o card cai na estação onde estava no passo anterior
  const antes = [...passos].reverse().find((p) => s(p.alvo) === alvo && s(p.etapa) in ESTACAO && s(p.etapa) !== "pronto");
  const estacao = etapa === "falhou" ? ESTACAO[s(antes?.etapa)] ?? 1 : ESTACAO[etapa] ?? 0;
  const parado = !alvo || agoraS - quando > PARADO_S;
  const card = { alvo, app: s(ag.app), estacao, fim: (etapa === "pronto" || etapa === "falhou" ? etapa : "") as CenaEsteiraDados["card"]["fim"], modelo: s(ag.modelo), volta: num(ag.volta), parado };

  const t0 = arr(e.tarefas)[0], st = s(t0?.status);
  const pedido = st === "queued" ? "esperando" : st === "running" ? "escrevendo" : "";
  const haMin = pedido === "esperando" ? min(agoraS - num(t0?.created_at, agoraS)) : pedido === "escrevendo" ? min(agoraS - num(t0?.started_at, agoraS)) : 0;
  const fila = { naFila: num(fq.na_fila), rodando: num(fq.rodando), esperaMin: min(num(fq.espera_media_s)), falhasPct: num(fq.falhas_7d_pct), pedido: pedido as CenaEsteiraDados["fila"]["pedido"], haMin,
    // quem pede à fila é o código (estação 1) ou o tech lead (estação 3): a ampulheta fica na estação que espera a vez
    estacao: !parado && estacao === 3 ? 3 : 1 };

  const execs = arr(e.execucoes), aplicados = execs.filter((x) => /^(aplicado|aprovado)$/.test(s(x.status))).length;
  const ev = eventosDaEsteira(e, 1)[0];
  const ultima: Ultima | null = ev ? { key: ev.alvo, ok: ev.desfecho === "resolvido", parada: num(ev.extra?.parada, 2), quando: ev.quando } : null;

  const episodios: Episodio[] = [];
  if (parado) episodios.push({ tipo: "agora", quem: "ATLAS · DESCANSO", texto: alvo ? `Nenhum passo novo há ${min(agoraS - quando)} min. O último card foi o ${alvo}; espero a próxima rodada.` : "Nenhum card na esteira agora. Espero a próxima rodada." });
  else {
    const oQue = etapa === "card" ? "leio o card e a spec"
      : etapa === "coder" ? `o ${card.modelo || "modelo"} escreve o código${card.volta ? ` (tentativa ${card.volta})` : ""}`
      : etapa === "testes" ? "os testes da spec decidem"
      : etapa === "tech_lead" ? `o tech lead ${card.modelo || ""} confere com a spec`.replace("  ", " ")
      : etapa === "pronto" ? "chegou ao main"
      : `não passou${s(ag.nota) ? `: ${s(ag.nota)}` : ""}`;
    episodios.push({ tipo: "agora", quem: `ATLAS · ${hora(quando)}`, texto: fala(`Carrego o ${alvo}${card.app ? `, do ${card.app}` : ""}. ${etapa === "falhou" ? "Ele" : "Agora"} ${oQue}.${s(ag.porque) && etapa === "coder" ? ` Por quê: ${s(ag.porque)}.` : ""}`, 165) });
  }
  episodios.push({ tipo: "fila", quem: "FILA DE IA", texto: (pedido === "esperando" ? (haMin < 1 ? `O pedido ${QUEM[fila.estacao]} acabou de entrar na fila.` : `O pedido ${QUEM[fila.estacao]} espera a vez há ${haMin} min.`) : pedido === "escrevendo" ? (fila.estacao === 3 ? `O tech lead está revisando há ${haMin} min.` : `O modelo está escrevendo há ${haMin} min.`) : "Nenhum pedido da esteira na fila agora.") + ` Em 7 dias, a espera média foi de ${fila.esperaMin} min e ${fila.falhasPct}% das chamadas falharam.` });
  if (ev) episodios.push({ tipo: "resultado", quem: `ÚLTIMA ENTREGA · ${hora(ev.quando)}`, texto: fala(`${ev.fato.replace(/\.$/, "")}. ${ev.acao}`.replace(/(\+\+|\^)\s*/g, ""), 175) });
  const dora = ob(e.dora), lead = num(dora.change_lead_time_s, -1);
  episodios.push({ tipo: "metricas", quem: "O PLACAR", texto: `${aplicados} de ${execs.length} cards aplicados nas últimas execuções. ${num(dora.deployment_frequency)} entregas em 7 dias${lead >= 0 ? `, ${min(lead)} min do card ao main` : ""}.` });

  return {
    // só o que muda o roteiro: o tempo de espera que cresce não recomeça a cena
    chave: `${alvo}|${etapa}|${card.volta}|${parado}|${ultima ? `${ultima.key}@${Math.round(ultima.quando)}` : ""}`,
    card, fila, ultima, aplicados, cards: execs.length, episodios,
  };
}
export { ESTACOES };
