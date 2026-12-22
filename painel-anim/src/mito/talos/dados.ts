// 🗿 Talos: GET /v1/talos -> modelo puro para a cena animada (testes/talos.test.tsx).

export type Tipo = "ronda" | "decisao" | "medida" | "claude";
export type Episodio = { tipo: Tipo; quem: string; texto: string; acao?: string; ajudou?: boolean | null; risco?: string };
export type Navio = { nome: string; gb: number };
export type CenaTalosDados = {
  chave: string; perigo: 0 | 1 | 2; livre: number; swap: number; presa: number; total: number; limite: number;
  naMeta: number; medidas: number; navios: Navio[]; episodios: Episodio[];
};

type O = Record<string, unknown>;
const ob = (v: unknown): O => (v && typeof v === "object" && !Array.isArray(v) ? (v as O) : {});
const arr = (v: unknown): O[] => (Array.isArray(v) ? v.map(ob) : []);
const num = (v: unknown, def = 0) => { const n = v === null || v === undefined || v === "" ? NaN : Number(v); return Number.isFinite(n) ? n : def; };
const txt = (v: unknown, max = 180) => { const s = String(v ?? "").replace(/\s+/g, " ").trim(); return s.length > max ? s.slice(0, max - 1) + "…" : s; };
export const gb = (n: number) => n.toFixed(1).replace(".", ",") + " GB";
/** "só 0.84 GB" -> "só 0,84 GB"; "<= 20" -> "até 20" */
const br = (s: string) => s.replace(/(\d)\.(\d)/g, "$1,$2").replace(/<= ?/g, "até ").replace(/>= ?/g, "no mínimo ");
const hora = (ts: unknown) => new Date(num(ts) * 1000).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
const ACAO: Record<string, string> = { frear: "freei a fila", soltar_modelos: "soltei os modelos parados", nada: "não havia nada a soltar", ajustar_limite_swap: "mudei o limite do freio" };

export function cenaTalosDe(estado: unknown): CenaTalosDados {
  const e = ob(estado), m = ob(e.memoria);
  const livre = num(m.livre_gb), swap = num(m.swap_gb), limite = num(e.limite_swap_gb, 6), nivel = num(m.nivel, 1);
  const medidas = arr(e.metricas), fora = medidas.filter((x) => x.ok !== true);
  const perigo: 0 | 1 | 2 = nivel >= 4 || swap >= limite ? 2 : nivel >= 2 || swap >= limite - 1 ? 1 : 0;
  const episodios: Episodio[] = [{
    tipo: "ronda", quem: "TALOS · RONDA",
    texto: `${perigo === 2 ? "Perigo no mar!" : perigo === 1 ? "Mar agitado, estou de olho." : "Tudo calmo em Creta."} ${gb(livre)} livres, swap em ${gb(swap)} de ${gb(limite)}.`,
  }];
  const d = arr(e.decisoes)[0];
  if (d) {
    const dep = ob(d.depois), aj = d.ajudou === null || d.ajudou === undefined || d.acao === "nada" ? null : Boolean(d.ajudou);
    episodios.push({
      tipo: "decisao", quem: `${d.quem === "claude" ? "CLAUDE" : "TALOS"} · ${hora(d.ts)}`, acao: txt(d.acao, 40), ajudou: aj,
      texto: `Às ${hora(d.ts)}, ${ACAO[String(d.acao)] ?? txt(d.acao, 40)}: ${br(txt(d.porque, 110))}.${dep.livre_gb === undefined ? "" : ` Depois: ${gb(num(dep.livre_gb))} livres.`}`,
    });
  }
  for (const x of fora.slice(0, 3)) episodios.push({ tipo: "medida", quem: "FORA DA META", texto: `${txt(x.nome, 60)}: ${br(txt(x.valor, 12))} (meta: ${br(txt(x.meta, 12))}). ${txt(x.porque, 90)}` });
  const a = ob(e.analise);
  if (a.diagnostico) episodios.push({ tipo: "claude", quem: `CLAUDE · ${hora(a.quando)}`, risco: txt(a.risco, 10), texto: txt(a.diagnostico, 180) });
  const navios = Object.entries(ob(e.programas_gb)).map(([nome, v]) => ({ nome: txt(nome.replace(" e outros", ""), 14), gb: num(v) })).filter((n) => n.gb > 0).sort((p, q) => q.gb - p.gb).slice(0, 4);
  return {
    // só o que muda o roteiro: número que oscila a cada leitura não recomeça a cena
    chave: `${d ? num(d.id, num(d.ts)) : 0}|${num(a.quando)}|${perigo === 2}`,
    perigo, livre, swap, presa: num(m.wired_gb), total: num(m.total_gb, 16), limite, naMeta: medidas.length - fora.length, medidas: medidas.length, navios, episodios,
  };
}
