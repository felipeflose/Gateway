// 🌈 Íris: GET /v1/admin/iris -> modelo tipado e puro para a cena animada (testes/iris.test.tsx).

export type EtapaIris = "varrendo_jira" | "acionando_odisseu" | "fila_ia" | "vigiando" | "erro";

export type CardIris = {
  key: string;
  app: string;
  ordem: number;
  zeus: "aprovado" | "rebaixado" | "pendente";
  odisseu: string;
  plano: string;
  assumido: boolean;
  concluido: boolean;
};

export type CenaIrisDados = {
  modo: "ao_vivo" | "fila" | "vazio";
  chave: string;
  etapa: EtapaIris;
  detalhe: string;
  epico: string;
  ativos: number;
  confirmadosZeus: number;
  rebaixadosZeus: number;
  assumidos: number;
  concluidos: number;
  coberturaSlaPct: number;
  notaSlosPct: number;
  maturidadeNivel: number;
  maturidadePct: number;
  cards: CardIris[];
  topo: CardIris | null;
  desde: number;
};

type O = Record<string, unknown>;
const ob = (v: unknown): O => (v && typeof v === "object" && !Array.isArray(v) ? (v as O) : {});
const arr = (v: unknown): O[] => (Array.isArray(v) ? v.map(ob) : []);
const num = (v: unknown, def = 0) => {
  const n = typeof v === "number" ? v : Number(v);
  return Number.isFinite(n) ? n : def;
};
const txt = (v: unknown, max = 140) => String(v ?? "").replace(/\s+/g, " ").trim().slice(0, max);

const ETAPAS: EtapaIris[] = ["varrendo_jira", "acionando_odisseu", "fila_ia", "vigiando", "erro"];

export function cenaIrisDe(estado: unknown, agora: number): CenaIrisDados {
  const e = ob(estado);
  const est = ob(e.estado);
  const sa = ob(e.saude);
  const mat = ob(e.maturidade);
  const av = ob(e.ao_vivo);

  const etapaRaw = txt(est.etapa || "vigiando", 40) as EtapaIris;
  const etapa: EtapaIris = ETAPAS.includes(etapaRaw) ? etapaRaw : "vigiando";

  const rawCards = arr(e.fila_prioritaria).length ? arr(e.fila_prioritaria) : arr(e.cards);
  const cards: CardIris[] = rawCards
    .filter((c) => !c.eh_epico && c.card_key)
    .map((c, idx) => {
      const zRaw = txt(c.zeus_decisao || "pendente", 20).toLowerCase();
      const zeus: CardIris["zeus"] = zRaw === "aprovado" ? "aprovado" : zRaw === "rebaixado" ? "rebaixado" : "pendente";
      return {
        key: txt(c.card_key, 24),
        app: txt(c.app || "?", 30) || "?",
        ordem: num(c.ordem_fila, idx + 1) || idx + 1,
        zeus,
        odisseu: txt(c.odisseu_status || "pendente", 30) || "pendente",
        plano: txt(c.plano_uma_linha || "", 90),
        assumido: Boolean(c.comentario_assumido),
        concluido: Boolean(c.comentario_concluido) || txt(c.status_jira).toLowerCase() === "concluído",
      };
    })
    .slice(0, 6);

  const topo = cards[0] ?? null;
  const ocupada = etapa === "varrendo_jira" || etapa === "acionando_odisseu" || etapa === "fila_ia" || txt(av.status) === "gerando_llm";
  const modo: CenaIrisDados["modo"] = ocupada ? "ao_vivo" : cards.length > 0 ? "fila" : "vazio";
  const ts = num(est.atualizado_em, agora);

  return {
    modo,
    chave: `${modo}|${etapa}|${cards.map((c) => `${c.key}:${c.zeus}:${c.odisseu}`).join(",")}`,
    etapa,
    detalhe: txt(est.detalhe_atual || av.mensagem || (topo ? `Topo da fila: ${topo.key} (${topo.app})` : "Ponte arco-íris em vigilância contínua"), 140),
    epico: txt(sa.epico || "KAN-2397", 24) || "KAN-2397",
    ativos: num(sa.cards_ativos, cards.length),
    confirmadosZeus: num(sa.confirmados_zeus, cards.filter((c) => c.zeus === "aprovado").length),
    rebaixadosZeus: num(sa.rebaixados_zeus, cards.filter((c) => c.zeus === "rebaixado").length),
    assumidos: num(sa.assumidos_odisseu, cards.filter((c) => c.assumido).length),
    concluidos: num(sa.cards_concluidos, 0),
    coberturaSlaPct: num(sa.cobertura_sla_pct, 100),
    notaSlosPct: num(e.nota_slos_pct, 100),
    maturidadeNivel: num(mat.nivel_int, 0),
    maturidadePct: num(mat.nota_pct, 0),
    cards,
    topo,
    desde: Math.max(0, agora - ts),
  };
}
