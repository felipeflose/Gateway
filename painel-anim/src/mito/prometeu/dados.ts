// /v1/prometeu/arena -> as provas do coliseu. Função pura; o que não veio fica null, nunca vira número inventado.

export type Arma = "adaga" | "arco" | "espada" | "lanca" | "martelo" | "machado" | "cajado";
export type Lutador = { modelo: string; gb: number | null; nota: number; seg: number; instalado: boolean; arma: Arma; armaNome: string };
export type Prova = { id: string; nome: string; meta: number | null; medidos: number; lutadores: Lutador[]; campeao: Lutador | null; titular: Lutador | null };
export type Arena = {
  provas: Prova[]; medidos: number | null; grandes: number | null;
  aoVivo: { lutador: Lutador; prova: string; feitas: number; total: number } | null;
};

type Obj = Record<string, unknown>;
const obj = (v: unknown): Obj => (v !== null && typeof v === "object" && !Array.isArray(v) ? (v as Obj) : {});
const arr = (v: unknown): unknown[] => (Array.isArray(v) ? v : []);
const str = (v: unknown) => (typeof v === "string" ? v : "");
const num = (v: unknown) => (typeof v === "number" && Number.isFinite(v) ? v : null);

export const segundos = (s: number) => `${(s < 100 ? s.toFixed(1) : Math.round(s).toString()).replace(".", ",").replace(",0", "")} s`;
export const pct = (n: number) => `${Math.round(n)}%`;

/** A arma que a mão segura, pelo nome dela no Arsenal. */
export function armaDe(nome: string): Arma {
  const n = nome.toLowerCase();
  if (/arco/.test(n)) return "arco";
  if (/martelo|clava|maça/.test(n)) return "martelo";
  if (/machado|picareta/.test(n)) return "machado";
  if (/lança|tridente|alabarda|arpão/.test(n)) return "lanca";
  if (/cajado/.test(n)) return "cajado";
  if (/adaga|agulha|punhal|estilete/.test(n)) return "adaga";
  return "espada";
}

export function arenaDe(raw: unknown): Arena {
  const r = obj(raw), est = obj(r.estado_arena);
  const armas = new Map(arr(r.placar).map(obj).map((p) => [str(p.model), p] as const));
  const lutador = (v: unknown): Lutador | null => {
    const o = obj(v), modelo = str(o.model), nota = num(o.nota_pct), seg = num(o.latencia_s);
    if (!modelo || nota === null || seg === null) return null;
    const armaNome = str(obj(armas.get(modelo)?.arma).nome).split(" · ")[0];
    return { modelo, gb: num(o.size_gb), nota: Math.min(100, Math.max(0, nota)), seg, instalado: o.instalado === true, arma: armaDe(armaNome), armaNome };
  };
  const provas = Object.values(obj(r.campeoes)).map(obj).filter((c) => str(c.nome)).map((c): Prova => {
    const campeao = lutador(c.campeao_geral), titular = lutador(c.campeao_instalado);
    // o rival é o titular instalado, quando não é o próprio campeão; senão, o segundo do pódio
    const rival = [titular, ...arr(c.top3).map(lutador)].find((l) => l !== null && l.modelo !== campeao?.modelo) ?? null;
    return {
      id: str(c.id), nome: str(c.nome).replace(/\s*\(.*\)$/, ""), meta: num(c.meta_latencia_s), medidos: num(c.candidatos_medidos) ?? 0,
      lutadores: campeao ? [campeao, ...(rival ? [rival] : [])] : [], campeao, titular,
    };
  });
  const atual = str(est.modelo_atual);
  const aoVivo = est.rodando === true && atual ? {
    lutador: lutador({ model: atual, nota_pct: 0, latencia_s: 0, size_gb: armas.get(atual)?.size_gb, instalado: true })!,
    prova: provas.find((p) => p.id === str(est.funcao_atual))?.nome ?? str(est.funcao_atual), feitas: num(est.concluidos) ?? 0, total: num(est.total) ?? 0,
  } : null;
  return { provas, aoVivo, medidos: num(r.total_medidos_geral), grandes: num(obj(obj(r.garimpo).contagem).grande_demais) };
}

/** O que o arauto diz no fim da luta. */
export function veredito(p: Prova): string {
  const c = p.campeao;
  if (!c) return "";
  const rival = p.lutadores[1];
  const por = !rival ? `fez ${pct(c.nota)} em ${segundos(c.seg)}`
    : rival.nota === c.nota ? `os dois fizeram ${pct(c.nota)}, e ele foi mais rápido: ${segundos(c.seg)} contra ${segundos(rival.seg)}`
    : `acertou ${pct(c.nota)} e o rival, ${pct(rival.nota)}`;
  const t = p.titular;
  const casa = c.instalado ? "" : t ? ` Mas não está instalado: aqui o titular é ${t.modelo}.` : " Mas não está instalado neste Mac.";
  return `${c.modelo} venceu: ${por}.${casa}`;
}

/** Uma arma do arsenal: um modelo de IA medido ou em uso. `instalado` null = o Ollama não respondeu a lista. */
export type ArmaDoArsenal = { modelo: string; armaNome: string; arma: Arma; gb: number | null; nota: number | null; usos7d: number | null; instalado: boolean | null };
/** Todas as LLMs conhecidas: o placar da arena e o ranking de uso dos últimos 7 dias. Leitor de voz e de índice não é LLM. */
export function arsenalDe(arena: unknown, log: unknown): ArmaDoArsenal[] {
  const pl = arr(obj(arena).placar).map(obj), m = new Map<string, ArmaDoArsenal>(), sabe = pl.some((p) => p.instalado === true);
  for (const p of pl) {
    const modelo = str(p.model), nome = str(obj(p.arma).nome).split(" · ")[0];
    if (modelo) m.set(modelo, { modelo, armaNome: nome, arma: armaDe(nome), gb: num(p.size_gb), nota: num(p.nota_media_pct), usos7d: null, instalado: sabe ? p.instalado === true : null });
  }
  const sd = obj(obj(log).saude);
  for (const r of [...arr(sd.ranking), ...arr(sd.fracos), ...arr(sd.quarentena), ...arr(sd.tartaro)].map(obj)) {
    const modelo = str(r.model), v = m.get(modelo);
    if (!modelo || /embed|whisper/.test(modelo)) continue;
    if (v) v.usos7d = num(r.total); else m.set(modelo, { modelo, armaNome: "", arma: "espada", gb: null, nota: null, usos7d: num(r.total), instalado: null });
  }
  return [...m.values()];
}
/** O que Prometeu diz de cada arma: só o que foi medido. */
export function fichaDe(a: ArmaDoArsenal): string {
  const p = [a.nota === null ? "ainda sem prova na arena" : `acertou ${pct(a.nota)} nas provas`, ...(a.gb === null ? [] : [`ocupa ${a.gb.toFixed(1).replace(".", ",")} GB`]), ...(a.usos7d ? [`usada ${a.usos7d.toLocaleString("pt-BR")} vezes em 7 dias`] : []), ...(a.instalado === null ? [] : [a.instalado ? "instalada" : "fora deste Mac"])];
  return `${a.armaNome ? `${a.armaNome}: ` : ""}${p.join(", ")}.`;
}
