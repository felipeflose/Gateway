// Logs reais dos agentes -> eventos que a cena encena. Funções puras. Nada aqui é inventado: sem log, sem evento.
// Fontes: ações e passos de /v1/panteao/<id>, feed do Panteão, cards do Odisseu, ocorrências do Atlas, milagres dos semideuses.

import { NOMES } from "../dados";

export type Desfecho = "resolvido" | "semefeito" | "parceiro" | "falhou" | "tarefa" | "ronda" | "obra";
export type Evento = {
  id: string; agente: string; tipo: string; alvo: string; app: string; quando: number; vezes: number;
  desfecho: Desfecho; /** o que aconteceu */ fato: string; /** o que o agente fez */ acao: string; grave: boolean;
  /** campos que só uma fonte tem (nota do card, problemas…) */ extra: Record<string, unknown>;
};

type Obj = Record<string, unknown>;
export const obj = (v: unknown): Obj => (v !== null && typeof v === "object" && !Array.isArray(v) ? (v as Obj) : {});
export const arr = (v: unknown): Obj[] => (Array.isArray(v) ? v.map(obj) : []);
export const str = (v: unknown) => (typeof v === "string" ? v : "");
export const num = (v: unknown) => (typeof v === "number" && Number.isFinite(v) ? v : null);

const EMOJI = /[\u{1F000}-\u{1FAFF}\u{2300}-\u{23FF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{FE0F}\u{200D}]/gu;
const corta = (s: string, n: number) => (s.length > n ? s.slice(0, n - 1).replace(/\s+\S*$/, "") + "…" : s);

/** Frase de log em português que se lê em voz alta. */
export function fala(bruto: unknown, n = 165): string {
  let s = str(bruto).replace(EMOJI, "").replace(/`/g, "").replace(/\s*\n\s*/g, " ");
  s = s.replace(/\s*\((?:[0-9a-f]{12,})\)/g, "").replace(/\s*\[já aberto\]/g, "")
    .replace(/SLO '(?:\d+\.\s*)?([^']+)' fora da meta \((.+)\)\s*$/, "$1 fora da meta: $2")
    .replace(/Autocura N1 para recuperar meta:\s*/g, "")
    .replace(/Não conseguiu corrigir em N1\s*→\s*Delegado ao N2/g, "Não conseguiu sozinho e passou ao parceiro N2")
    .replace(/Delegado (?:para|ao)\s+/g, "Passou o caso para ").replace(/para N2\b/g, "para o parceiro N2")
    .replace(/Cadeia (\S+) → Cérbero → Héstia → Fila de IA \((.+?)\)/, "Pediram um modelo novo na fila de IA ($2)").replace(/^Taxa 7d=/, "Acerto em 7 dias: ")
    .replace(/\(cooldown ativo\)/g, "").replace(/\[Errno \d+\]\s*/g, "").replace(/Connection refused/gi, "Conexão recusada").replace(/\btimed out\b/g, "tempo esgotado")
    .replace(/no tests ran in [\d.]+s/g, "nenhum teste rodou,").replace(/ERROR: file or directory not found:/g, "arquivo não encontrado:").replace(/eventos denied/g, "acessos negados").replace(/SBOM CycloneDX/g, "Inventário de componentes (SBOM)")
    .replace(/(acionou )(\p{Ll}+)(?= para)/gu, (_, a, q) => a + (NOMES[q] ?? q))
    .replace(/(\d+) ação\(ões\)/g, (_, q) => (q === "1" ? "1 ação" : `${q} ações`)).replace(/executada\(s\)/g, "executadas")
    .replace(/(\d+) (\S+)\(s\)/g, (_, q, p) => `${q} ${p}${q === "1" ? "" : "s"}`)
    .replace(/<=\s*/g, "no máximo ").replace(/>=\s*/g, "pelo menos ").replace(/\bvs\b/g, "contra").replace(/(?<![\p{L}\d.:/_-])(\d+)\.(\d+)(?!\.?\d)/gu, "$1,$2")
    .replace(/(\p{L})\(s\)/gu, "$1s").replace(/\.?\s+\|\s+/g, "; ").replace(/\s*→\s*/g, " → ").replace(/\s+·\s+/g, ", ").replace(/\s+([,.;:])/g, "$1").replace(/\s{2,}/g, " ").trim();
  s = corta(s, n);
  return s && !/[.…!?]$/.test(s) ? s + "." : s;
}

export function desfechoDe(status: string, acao: string): Desfecho {
  if (/erro|falh|reprov|expir/.test(status)) return "falhou";
  if (/^n[aã]o|aberto|pendente|aguard/.test(status)) return "tarefa";
  if (/deleg|n2|cobrado/.test(status)) return "parceiro";
  // "autocura" com 0 ações, ou esperando o intervalo, não mudou nada: a cena não comemora
  if (/\(0 a[çc](?:ões|ão\(ões\))/.test(acao) || /cooldown|liberou 0[.,]0+ ?GB|já recalibrou/i.test(acao)) return "semefeito";
  if (/\bacionou \p{Ll}+ para/u.test(acao)) return "parceiro";           // chamou outro guardião: ainda não resolveu
  if (/autocura|corrigid|resolvid|conclu|tratad|ajustad|aprovad|pronto/.test(status)) return "resolvido";
  return "tarefa";
}

const quandoDe = (o: Obj) => num(o.atualizado_em) ?? num(o.ultima_em) ?? num(o.auditado_em) ?? num(o.criado_em) ?? num(o.ts) ?? 0;

/** Uma linha de ação do log -> evento. */
export function deAcao(o: Obj, agente: string): Evento | null {
  const tipo = str(o.tipo), q = quandoDe(o), bruta = str(o.acao_tomada), fato = fala(o.detalhe ?? o.resumo);
  if (!tipo || !fato) return null;
  return {
    id: `${str(o.acao_id) || str(o.erro_id) || tipo + ":" + str(o.alvo)}@${Math.round(q)}`, agente: str(o.agente) || agente, tipo, alvo: str(o.alvo), app: str(o.app), quando: q, vezes: 1,
    desfecho: desfechoDe(str(o.status), bruta), fato, acao: fala(bruta), grave: /alta|crit/.test(str(o.severidade)), extra: o,
  };
}

/** O mesmo problema repetido vira um evento só, com a conta de vezes; do mais novo para o mais velho. */
export function junta(lista: (Evento | null)[], max = 8): Evento[] {
  const m = new Map<string, Evento>(), ids = new Set<string>();
  for (const e of lista.filter((x): x is Evento => x !== null).sort((a, b) => b.quando - a.quando)) {
    if (ids.has(e.id)) continue;
    ids.add(e.id);
    const k = `${e.agente}|${e.tipo}|${e.alvo}`, v = m.get(k);
    if (v) v.vezes++; else m.set(k, { ...e });
  }
  return [...m.values()].slice(0, max);
}

const RONDA = /vigiando|ocioso|varrendo|rondando|medindo|escaneando|analisando|ronda/;
/** Passo do agente: ronda (só olhou) ou tarefa (está com um alvo na mão). */
function dePassos(passos: Obj[], agente: string): Evento[] {
  const r = passos.find((p) => /vigiando|ocioso/.test(str(p.etapa))) ?? passos.find((p) => RONDA.test(str(p.etapa)) && !str(p.alvo));
  const w = passos.find((p) => !RONDA.test(str(p.etapa)) && str(p.alvo)) ?? passos.find((p) => str(p.etapa) === "escaneando" && str(p.alvo));
  const faz = (p: Obj, d: Desfecho, id: string): Evento => ({ id, agente, tipo: str(p.etapa), alvo: str(p.alvo), app: "", quando: num(p.ts) ?? 0, vezes: 1, desfecho: d, fato: fala(p.detalhe), acao: "", grave: false, extra: p });
  const out: Evento[] = [];
  if (w && str(w.detalhe)) out.push(faz(w, "tarefa", `tarefa:${str(w.etapa)}:${str(w.alvo)}`));
  if (r && str(r.detalhe)) out.push(faz(r, "ronda", "ronda"));                    // id fixo: ronda nova não fura a fila
  return out;
}

export function eventosDoAgente(id: string, detalhe: unknown, pan: unknown): Evento[] {
  const d = obj(detalhe), a = arr(obj(pan).agentes).find((x) => str(x.id) === id) ?? {};
  const feed = arr(obj(pan).feed_autonomo).filter((x) => str(x.agente) === id);
  const cards = id !== "odisseu" ? [] : arr(d.cards).map((c) => deAcao({ ...c, tipo: "card", alvo: c.card_key, detalhe: c.titulo, acao_tomada: c.resumo_acao, severidade: "media", acao_id: c.card_key }, id));
  const acoes = junta([...arr(d.acoes), ...feed, ...(id === "atlas" ? arr(d.ocorrencias) : [])].map((x) => deAcao(x, id)).concat(cards));
  // tarefa que já tem resultado no log não aparece como "em andamento"
  const passos = dePassos(arr(d.passos).length ? arr(d.passos) : arr(a.passos), id).filter((p) => p.desfecho === "ronda" || !acoes.some((x) => x.alvo === p.alvo && x.quando >= p.quando - 5));
  return [...passos, ...acoes];
}

/** O feed de todo mundo (Olimpo e Panteão), sem deixar um agente só tomar a cena. */
export function eventosDoFeed(pan: unknown, porAgente = 3): Evento[] {
  const conta: Record<string, number> = {};
  return junta(arr(obj(pan).feed_autonomo).map((x) => deAcao(x, str(x.agente))), 40).filter((e) => (conta[e.agente] = (conta[e.agente] ?? 0) + 1) <= porAgente).slice(0, 16);
}

/** Preces (milagres) e problemas das apps, para a cena dos semideuses. */
export function eventosDosSemideuses(raw: unknown): Evento[] {
  const r = obj(raw), porApp: Record<string, number> = {};
  const milagres = arr(r.milagres_recentes).map((m): Evento | null => {
    const st = str(m.status), app = str(m.app), q = quandoDe(m);
    if (!app || !str(m.titulo)) return null;
    return { id: `${str(m.milagre_id)}:${st}`, agente: app, tipo: "prece", alvo: str(m.card_key), app, quando: q, vezes: 1, grave: false, extra: m,
      desfecho: st === "concluido" ? "resolvido" : st === "falhou" ? "falhou" : "tarefa", fato: fala(`Pedido de conserto da app ${app}: ${str(m.titulo).replace(/^\[[^\]]+\]\s*/, "")}`),
      acao: st === "concluido" ? `O card ${str(m.card_key)} virou código pronto.` : st === "falhou" ? `O card ${str(m.card_key)} falhou na esteira.` : st === "em_esteira" ? `O card ${str(m.card_key)} está na esteira agora.` : `Virou o card ${str(m.card_key)} no Jira e espera a esteira.` };
  }).filter((e) => e !== null && (porApp[e.agente] = (porApp[e.agente] ?? 0) + 1) <= 2);
  const achados = arr(r.semideuses).flatMap((s) => arr(obj(s.saude).achados).map((a): Evento => ({
    id: `achado:${str(s.app)}:${str(a.tipo)}`, agente: str(s.app), tipo: "ataque", alvo: str(a.tipo), app: str(s.app), quando: num(obj(s.saude).verificado_em) ?? 0, vezes: 1,
    desfecho: a.exige_n2 === true ? "parceiro" : "tarefa", grave: /alta|crit/.test(str(a.severidade)), extra: a, fato: fala(`Problema na app ${str(s.app)}: ${str(a.titulo).replace(`${str(s.app)}: `, "")}`), acao: a.exige_n2 === true ? "Precisa do parceiro N2 para resolver." : "Ainda aberto. O log não pede o parceiro N2." })));
  const apps = arr(r.semideuses).filter((s) => str(s.app) && str(s.app) !== "esteira-demo"), bem = apps.filter((s) => str(obj(s.saude).status) === "ok").length;
  const geral: Evento[] = apps.length ? [{ id: "ronda", agente: "", tipo: "ronda", alvo: "", app: "", quando: num(obj(apps[0].saude).verificado_em) ?? 0, vezes: 1, desfecho: "ronda", grave: false, extra: {}, acao: "",
    fato: `Cada app tem um herói que cuida dela. Agora, ${bem} de ${apps.length} apps estão bem.` }] : [];
  return [...geral, ...achados, ...milagres.filter((e): e is Evento => e !== null)].slice(0, 12);
}

/** App com processo declarado que o Gateway vê parada agora. Caiu com a tela aberta: entra na frente. */
export const eventosDasApps = (rodando: Record<string, boolean | null>): Evento[] => Object.entries(rodando).filter(([, v]) => v === false).map(([a]) => ({
  id: `parada:${a}`, agente: "argos", tipo: "app_parada", alvo: a, app: a, quando: 0, vezes: 1, desfecho: "tarefa" as const, grave: true, extra: { status: "parada" }, fato: `A app ${a} está parada agora. O farol dela apagou.`, acao: "Continua parada na última leitura." }));

/** Execuções da esteira SDLC (/v1/sdlc): até onde cada card chegou. Estações: card, código, testes, revisão, aplicado. */
export const ESTACOES = ["card", "código", "testes", "revisão", "aplicado"];
export function eventosDaEsteira(raw: unknown, max = 4): Evento[] {
  return junta(arr(obj(raw).execucoes).map((x): Evento | null => {
    const st = str(x.status), k = str(x.key), q = num(x.fim) ?? num(x.inicio), motivo = str(x.motivo), v = num(x.voltas) ?? 0;
    if (!k || q === null) return null;
    const ok = /^(aplicado|aprovado)$/.test(st), parada = ok ? 4 : /seguran/.test(st) ? 3 : /trecho não encontrado/.test(motivo) ? 1 : 2;
    return { id: `esteira:${k}@${Math.round(q)}`, agente: "atlas", tipo: "esteira", alvo: k, app: str(x.app), quando: q, vezes: 1, desfecho: ok ? "resolvido" : /falh|erro/.test(st) ? "falhou" : "tarefa", grave: !ok, extra: { parada },
      fato: fala(`O card ${k}${str(x.app) ? `, da app ${str(x.app)},` : ""} subiu na esteira${v > 0 ? ` e teve ${v} ${v === 1 ? "tentativa" : "tentativas"}` : ""}`),
      acao: ok ? `Passou por todas as estações e foi ${st}.` : fala(`Parou em ${ESTACOES[parada]}: ${motivo.replace(/[=_.F]{3,}|\s{2,}|\n/g, " ").trim() || "sem motivo no log"}`, 150) };
  }), max);
}
/** Alterna duas listas, para uma não esconder a outra. */
export const intercala = (a: Evento[], b: Evento[]) => Array.from({ length: Math.max(a.length, b.length) }, (_, k) => [a[k], b[k]]).flat().filter((e): e is Evento => e !== undefined);

/** A obra da arquitetura: um evento por trilha de ligações entre os agentes. */
export const TRILHAS: Record<string, { nome: string; cor: string }> = { cobranca: { nome: "cobrança", cor: "#ef4444" }, esteira: { nome: "esteira", cor: "#f59e0b" }, armas: { nome: "armas", cor: "#a855f7" }, n2: { nome: "parceiros N2", cor: "#3b82f6" }, sentinela: { nome: "vigilância", cor: "#10b981" } };
export type No = { id: string; nome: string; status: string }; export type Ligacao = { de: string; para: string; trilha: string; rotulo: string };
export function eventosDaObra(nos: No[], lig: Ligacao[]): Evento[] {
  const n = (id: string) => nos.find((x) => x.id === id)?.nome.replace(/\s*\(.*\)/, "").replace(/^\d+\s+/, "") ?? id;
  return [...new Set(lig.map((l) => l.trilha))].map((t) => { const m = lig.filter((l) => l.trilha === t); return { id: "obra:" + t, agente: "arquimedes", tipo: "obra", alvo: t, app: "", quando: 0, vezes: 1, desfecho: "obra" as const, grave: false, extra: { trilha: t }, acao: "",
    fato: fala(`Ligações de ${TRILHAS[t]?.nome ?? t}: ${m.map((l) => `${n(l.de)} → ${n(l.para)}`).join(", ")}`, 190) }; });
}

/** "há 3 min" — a hora do log, para ninguém achar que tudo é de agora. */
export function haQuanto(quando: number, agora: number): string {
  const s = agora - quando;
  if (!quando || s < -120) return "NO LOG";
  if (s < 60) return "AGORA";
  if (s < 3600) return `HÁ ${Math.round(s / 60)} MIN`;
  if (s < 86400) return `HÁ ${Math.round(s / 3600)} H`;
  return `HÁ ${Math.round(s / 86400)} ${Math.round(s / 86400) === 1 ? "DIA" : "DIAS"}`;
}

/** Roteiro: qual evento está em cena e há quantos quadros. Evento que chegou agora fura a fila; senão, passa os últimos. */
export type Roteiro = { e: Evento | null; em: number; vistos: Set<string> | null; i: number; novo: boolean };
export const ROTEIRO_VAZIO = (): Roteiro => ({ e: null, em: 0, vistos: null, i: 0, novo: false });
export function dirige(r: Roteiro, eventos: Evento[], f: number, dur: number): Roteiro {
  if (f < r.em) r = ROTEIRO_VAZIO();
  if (!eventos.length) return r.e && f - r.em < dur ? r : { ...r, e: null };
  if (r.vistos === null) {                              // primeira vez com dados
    const volta = Math.floor(f / dur);
    return { e: eventos[volta % eventos.length], em: r.em > 0 ? f : volta * dur, vistos: new Set(eventos.map((e) => e.id)), i: volta + 1, novo: false };
  }
  if (r.e && f - r.em < dur) return r;
  const vistos = r.vistos, novos = eventos.filter((e) => e.desfecho !== "ronda" && e.desfecho !== "obra" && !vistos.has(e.id));
  if (novos.length) {
    const e = novos[0];
    vistos.add(e.id); novos.slice(3).forEach((x) => vistos.add(x.id));
    return { ...r, e, em: f, novo: true };
  }
  return { ...r, e: eventos[r.i % eventos.length], em: f, i: r.i + 1, novo: false };
}
