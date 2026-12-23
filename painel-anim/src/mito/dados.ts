// Panteão do Gateway (/v1/admin/panteao) -> props das cenas mitológicas de cada aba. Funções puras (testes/dados.test.ts).

export type Cena =
  | { tipo: "guardiao"; id: string }
  | { tipo: "olimpo" }
  | { tipo: "panteao" }
  | { tipo: "semideuses" }
  | { tipo: "rede" }
  | { tipo: "tartaro" }
  | { tipo: "cura" }
  | { tipo: "hercules" }
  | { tipo: "iris" }
  | { tipo: "talos" }
  | { tipo: "esteira" };

// Cada aba operacional mostra o guardião que cuida dela (a mesma dupla da barra do painel).
// "ai" já tem animação própria (fila.js): fica sem palco. A esteira ganhou o Atlas carregando o card (22/12).
const ABAS: Record<string, Cena> = {
  aovivo: { tipo: "olimpo" }, overview: { tipo: "olimpo" }, olimpo: { tipo: "olimpo" },
  iris: { tipo: "iris" },
  talos: { tipo: "talos" },
  esteira: { tipo: "esteira" },
  tartaro: { tipo: "tartaro" },
  cura: { tipo: "cura" },
  hercules: { tipo: "hercules" },
  panteao: { tipo: "panteao" }, semideuses: { tipo: "semideuses" },
  socrates: { tipo: "guardiao", id: "socrates" },
  arquitetura: { tipo: "rede" }, arquimedes: { tipo: "guardiao", id: "arquimedes" },
  apps: { tipo: "guardiao", id: "argos" }, argos: { tipo: "guardiao", id: "argos" },
  procs: { tipo: "guardiao", id: "egide" }, egide: { tipo: "guardiao", id: "egide" },
  cerbero: { tipo: "guardiao", id: "cerbero" },
  atlas: { tipo: "guardiao", id: "atlas" },
  modelos: { tipo: "guardiao", id: "prometeu" }, prometeu: { tipo: "guardiao", id: "prometeu" },
  disco: { tipo: "guardiao", id: "hestia" }, hestia: { tipo: "guardiao", id: "hestia" },
  bancos: { tipo: "guardiao", id: "demeter" }, demeter: { tipo: "guardiao", id: "demeter" },
  whatsapp: { tipo: "guardiao", id: "hermes" }, hermes: { tipo: "guardiao", id: "hermes" },
  catalog: { tipo: "guardiao", id: "mnemosine" }, mnemosine: { tipo: "guardiao", id: "mnemosine" },
  jira: { tipo: "guardiao", id: "odisseu" }, odisseu: { tipo: "guardiao", id: "odisseu" },
  audit: { tipo: "guardiao", id: "nemesis" }, nemesis: { tipo: "guardiao", id: "nemesis" },
};

/** Qual cena a aba mostra; null = a aba já tem animação própria (ou não tem palco). */
export function cenaDaAba(aba: string): Cena | null {
  return ABAS[aba] ?? null;
}

export const PANTEAO = "/v1/admin/panteao", ARQUITETURA = "/v1/admin/arquitetura";
export const INTERROGATORIOS = "/v1/socrates/interrogatorios?limit=80";
export const ARENA = "/v1/prometeu/arena";
/** A esteira SDLC: execuções, etapa de agora e métricas (para o Atlas, que a sustenta). */
export const SDLC = "/v1/sdlc";
export const SEMIDEUSES = "/v1/semideuses";
/** O abismo dos erros: o resumo (rápido, relido como log) e a lista, que diz quando cada tipo aconteceu. */
export const TARTARO = "/v1/tartaro", TARTARO_ERROS = "/v1/tartaro/erros?limit=500";
/** ⚕️ Templo de Asclépio: etapa ao vivo, cota do agy, próximo paciente e histórico (rápido, relido como log). */
export const CURA = "/v1/admin/cura";
export const HERCULES = "/v1/admin/hercules";
export const IRIS = "/v1/admin/iris";
/** 🗿 Memória do Mac, decisões do Talos e análise do Claude (rápido, relido como log). */
export const TALOS = "/v1/talos";
/** O log de um guardião: ações, passos, metas e estado. O do Arquimedes e o do Sócrates passam de 1 min: usam o Panteão. */
export const logDe = (id: string) => `/v1/panteao/${id}`;
export const APPS = "/v1/overview";                  // leve: diz quais apps estão de pé agora
/** Rotas rápidas, que podem ser relidas de poucos em poucos segundos para a cena seguir o log. */
export const NOMES: Record<string, string> = { cerbero: "Cérbero", atlas: "Atlas", odisseu: "Odisseu", hestia: "Héstia", egide: "Égide", hermes: "Hermes", argos: "Argos", mnemosine: "Mnemósine", nemesis: "Nêmesis", jano: "Jano", arquimedes: "Arquimedes", demeter: "Deméter", prometeu: "Prometeu", socrates: "Sócrates", iris: "Íris" };
export const ehLog = (rota: string) => rota === SEMIDEUSES || rota === SDLC || rota === TARTARO || rota === CURA || rota === HERCULES || rota === IRIS || rota === TALOS || rota.startsWith("/v1/panteao/");
/** As rotas da API que a cena usa (o widget lê do cache do painel e só pede o que faltar). */
export function rotasDaCena(c: Cena | null): string[] {
  if (c === null) return [];
  if (c.tipo === "rede") return [ARQUITETURA];
  if (c.tipo === "tartaro") return [TARTARO, TARTARO_ERROS, ARENA];
  if (c.tipo === "cura") return [CURA];
  if (c.tipo === "hercules") return [HERCULES];
  if (c.tipo === "iris") return [IRIS];
  if (c.tipo === "talos") return [TALOS];
  if (c.tipo === "esteira") return [SDLC];
  if (c.tipo === "guardiao" && c.id === "arquimedes") return [PANTEAO, ARQUITETURA];
  if (c.tipo === "guardiao" && c.id === "socrates") return [PANTEAO, INTERROGATORIOS];
  if (c.tipo === "guardiao" && c.id === "prometeu") return [PANTEAO, ARENA, logDe("prometeu")];
  if (c.tipo === "guardiao" && c.id === "atlas") return [logDe("atlas"), SDLC];
  if (c.tipo === "guardiao" && c.id === "argos") return [APPS, logDe("argos"), SEMIDEUSES];
  if (c.tipo === "guardiao") return [logDe(c.id), SEMIDEUSES];
  if (c.tipo === "semideuses") return [SEMIDEUSES];
  return [PANTEAO];
}

/** App → de pé (true), parada (false) ou sem processo declarado (null), como o Gateway responde agora. */
export function rodandoDe(geral: unknown): Record<string, boolean | null> {
  return Object.fromEntries(arr(obj(geral).apps).map(obj).filter((a) => str(a.name)).map((a) => [str(a.name), typeof a.running === "boolean" ? a.running : null]));
}

/** Os 8 pilares da arquitetura (para o templo do Arquimedes). */
export function pilaresDe(arq: unknown): { nome: string; icone: string; score: number }[] {
  return arr(obj(arq).pilares).map(obj).map((p) => ({ nome: semEmoji(str(p.nome)), icone: str(p.icone), score: num(p.score_pct) ?? 0 }));
}

/** A Rede Viva dos Agentes (nós e ligações) e a nota da arquitetura. */
export function redeDe(arq: unknown): { rede: { nos: { id: string; icone: string; nome: string; nota_pct: number | null; status: string }[];
  ligacoes: { de: string; para: string; trilha: string; rotulo: string; valor: number | null }[] } | null; score: number | null } {
  const r = obj(obj(arq).rede_agentes);
  const nos = arr(r.nos).map(obj).map((n) => ({ id: str(n.id), icone: str(n.icone), nome: str(n.nome), nota_pct: num(n.nota_pct), status: str(n.status) })).filter((n) => n.id);
  const ligacoes = arr(r.ligacoes).map(obj).map((l) => ({ de: str(l.de), para: str(l.para), trilha: str(l.trilha), rotulo: semEmoji(str(l.rotulo)), valor: num(l.valor) }));
  return { rede: nos.length ? { nos, ligacoes } : null, score: num(obj(arq).score_arquitetura_pct) };
}

export type Humor = "dia" | "tarde" | "noite" | "tempestade";
/** Céu pela nota das metas: >= 80 dia, >= 55 tarde, abaixo disso tempestade; sem nota, noite. */
export function humorDaNota(nota: number | null): Humor {
  if (nota === null) return "noite";
  return nota >= 80 ? "dia" : nota >= 55 ? "tarde" : "tempestade";
}

export type Slo = { id: string; nome: string; sev: "ok" | "warn" | "bad"; valor: number | null; unidade: string; detalhe: string };
export type Guardiao = {
  id: string; nome: string; icone: string; cor: string; epiteto: string;
  n2: string; n2Icone: string; nota: number | null; slos: Slo[];
  frase: string; pausado: boolean; ativo: boolean; delegacoes: number;
};

/** Cores das metas: verde ok, amarelo atenção, vermelho fora. */
export const SEV = { ok: "#22c55e", warn: "#f59e0b", bad: "#ef4444" } as const;
export const corNota = (n: number | null) => (n === null ? "#94a3b8" : n >= 80 ? SEV.ok : n >= 55 ? SEV.warn : SEV.bad);

type Obj = Record<string, unknown>;
const obj = (v: unknown): Obj => (v !== null && typeof v === "object" && !Array.isArray(v) ? (v as Obj) : {});
const arr = (v: unknown): unknown[] => (Array.isArray(v) ? v : []);
const str = (v: unknown) => (typeof v === "string" ? v : "");
const num = (v: unknown) => (typeof v === "number" && Number.isFinite(v) ? v : null);
const semEmoji = (s: string) => s.replace(/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\u{FE0F}\u{200D}]/gu, "").replace(/\s{2,}/g, " ").trim();

function sev(s: Obj): Slo["sev"] {
  const v = str(s.severidade);
  if (s.ok === true || v === "ok") return "ok";
  return v === "critico" || v === "critica" || v === "alta" || v === "bad" ? "bad" : "warn";
}

/** Valor de uma meta pelo id (ex.: "fila_profundidade"); null se não veio. */
export const meta = (g: Guardiao | null, id: string): number | null => g?.slos.find((s) => s.id === id)?.valor ?? null;
/** Detalhe de uma meta pelo id (ex.: "falador, investigador"). */
export const detalhe = (g: Guardiao | null, id: string): string => g?.slos.find((s) => s.id === id)?.detalhe ?? "";

/** Delegações N2 ainda abertas para o guardião (alvo "cerbero:..." e status diferente de concluída). */
export function delegacoesAbertas(pan: unknown, id: string): number {
  return arr(obj(pan).delegacoes).filter((d) => {
    const o = obj(d);
    return str(o.alvo).split(":")[0] === id && !/conclu|resolv|fechad/.test(str(o.status));
  }).length;
}

export function guardiaoDe(pan: unknown, id: string): Guardiao | null {
  const a = arr(obj(pan).agentes).map(obj).find((x) => str(x.id) === id);
  if (!a) return null;
  const pausado = a.pausado === true;
  const detalhe = semEmoji(str(a.detalhe_atual)), resumo = semEmoji(str(a.resumo_curto));
  const frase = pausado ? `${str(a.nome)} está pausado. Use ▶ Retomar na aba.` : detalhe || resumo || `${str(a.nome)} vigia.`;
  return {
    id, nome: str(a.nome), icone: str(a.icone), cor: str(a.cor) || "#94a3b8", epiteto: str(a.epiteto),
    n2: str(a.n2_nome), n2Icone: str(a.n2_icone), nota: num(a.nota_slos_pct),
    slos: arr(a.slos).map(obj).slice(0, 8).map((s) => ({
      id: str(s.id), nome: semEmoji(str(s.nome)), sev: sev(s), valor: num(s.valor), unidade: str(s.unidade).trim(), detalhe: semEmoji(str(s.detalhe)),
    })),
    frase: frase.length > 150 ? frase.slice(0, 148) + "…" : frase,
    pausado, ativo: a.worker_ativo === true && !pausado, delegacoes: delegacoesAbertas(pan, id),
  };
}

/** O log do guardião já traz metas e estado: a cena abre em menos de 1 s, sem esperar o Panteão inteiro. */
export function guardiaoDoLog(log: unknown, id: string): Guardiao | null {
  const d = obj(log), e = obj(d.estado), m = obj(d.meta);
  if (!str(e.etapa) && !str(m.nome)) return null;
  // os logs do Cérbero, do Atlas e do Odisseu vêm sem cadastro
  return guardiaoDe({ agentes: [{ nome: NOMES[id], ...SEM_CADASTRO[id], ...m, id, slos: d.slos, nota_slos_pct: d.nota_slos_pct, pausado: e.pausado, worker_ativo: e.worker_ativo, detalhe_atual: e.detalhe_atual }] }, id);
}

const SEM_CADASTRO: Record<string, Obj> = { cerbero: { cor: "#f97316", n2_nome: "Hades" }, atlas: { cor: "#34d399", n2_nome: "Têmis" }, odisseu: { cor: "#38bdf8", n2_nome: "Atena" } };

export type Olimpo = { guardioes: Guardiao[]; nota: number | null; abertas: number; frase: string; ultimo: string };

export function olimpoDe(pan: unknown): Olimpo {
  const ids = arr(obj(pan).agentes).map((a) => str(obj(a).id)).filter(Boolean);
  const guardioes = ids.map((id) => guardiaoDe(pan, id)).filter((g): g is Guardiao => g !== null);
  const rg = obj(obj(pan).resumo_global);
  const nota = num(rg.nota_slos_global_pct);
  const abertas = num(rg.delegacoes_pendentes) ?? 0;
  const ultimo = obj(arr(obj(pan).feed_autonomo)[0]);
  const quem = guardioes.find((g) => g.id === str(ultimo.agente));
  const frase = str(ultimo.detalhe)
    ? `${quem ? quem.nome + ": " : ""}${semEmoji(str(ultimo.detalhe))}`
    : `Zeus vê ${guardioes.length} guardiões${nota !== null ? `, nota geral ${Math.round(nota)}%` : ""}.`;
  return { guardioes, nota, abertas, frase: frase.length > 150 ? frase.slice(0, 148) + "…" : frase, ultimo: quem ? quem.id : "" };
}

export type Semideus = { app: string; nome: string; icone: string; cor: string; status: "ok" | "alerta" | "critico"; erros: number };

export function semideusesDe(pan: unknown): Semideus[] {
  return arr(obj(pan).semideuses).map(obj).map((s) => {
    const st = str(obj(s.saude).status);
    return {
      app: str(s.app), nome: str(s.nome), icone: str(s.icone), cor: str(s.cor) || "#94a3b8",
      status: st === "ok" ? "ok" : st === "critico" ? "critico" : "alerta",
      erros: num(obj(s.saude).erros_ativos) ?? 0,
    };
  });
}
