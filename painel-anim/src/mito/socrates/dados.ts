// Interrogatórios reais do Sócrates (/v1/socrates/interrogatorios) -> casos do quadro de detetive. Funções puras.
import { detalhe, type Guardiao } from "../dados";

export const MAX_CASOS = 10, MAX_SUSPEITOS = 6, MAX_POR_SUSPEITO = 3;

export type Desfecho = "resolvido" | "parceiro" | "esteira" | "ajuste";
export type Caso = {
  id: string; kpi: string; valor: string; meta: string; grave: boolean;
  suspeito: string; pergunta: string; resposta: string; parceiro: string; desfecho: Desfecho;
};
export type Suspeito = { id: string; nome: string; icone: string; parceiro: string };
export type Quadro = { casos: Caso[]; suspeitos: Suspeito[] };
export const VAZIO: Quadro = { casos: [], suspeitos: [] };

type Obj = Record<string, unknown>;
const str = (v: unknown) => (typeof v === "string" ? v : v === null || v === undefined ? "" : String(v));
const EMOJI = /[\u{1F000}-\u{1FAFF}\u{2190}-\u{21FF}\u{2300}-\u{23FF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{FE0F}\u{200D}]/gu;
const limpo = (s: string) => s.replace(/(acionou \S+ \S+) →/g, "$1 e").replace(/\s*→/g, ";").replace(EMOJI, "").replace(/`/g, "").replace(/\s+([,.;:])/g, "$1").replace(/\s{2,}/g, " ").trim();
const corta = (s: string, n: number) => (s.length > n ? s.slice(0, n - 1).replace(/\s+\S*$/, "") + "…" : s);

/** "<= 2" vira "no máximo 2": é assim que se lê em voz alta. */
export const metaFalada = (m: string) =>
  limpo(m).replace(/<=\s*/g, "no máximo ").replace(/>=\s*/g, "pelo menos ").replace(/^=\s*/, "").replace(/<\s*/g, "menos de ").replace(/>\s*/g, "mais de ");

function desfechoDe(status: string): Desfecho {
  if (status === "resolvido_n1") return "resolvido";
  if (status === "cobrado_n2") return "parceiro";
  return status === "em_esteira" ? "esteira" : "ajuste";
}

function respostaDe(r: Obj): string {
  const s = limpo(str(r.acao_n1))
    .replace(/\s*\((?:status|KPI de)[^)]*\)?/g, "")
    .replace(/\((\d+) ação\(ões\)\)/g, (_, n) => (n === "0" ? "e não achou o que fazer" : n === "1" ? "com 1 ação" : `com ${n} ações`))
    .replace(/rodou autocura N1/g, "tentou se curar")
    .replace(/Card (KAN-\d+) na Esteira falhou\/expirou/g, "o card $1 falhou na esteira")
    .replace(/\s*·\s*/g, "; ");
  return corta(s || "Ainda sem resposta.", 170);
}

export function quadroDe(raw: unknown): Quadro {
  const lista = raw && typeof raw === "object" ? (raw as Obj).interrogatorios : null;
  if (!Array.isArray(lista)) return VAZIO;
  // a API já manda do mais novo para o mais velho: fica a última conversa sobre cada métrica
  const vistos = new Set<string>();
  const fila: { caso: Caso; suspeito: Suspeito }[] = [];
  for (const x of lista as Obj[]) {
    const id = str(x?.kpi_id) || str(x?.kpi_nome);
    const alvo = str(x?.alvo_agente);
    if (!id || !alvo || vistos.has(id)) continue;
    vistos.add(id);
    const [dono, ...resto] = str(x.kpi_nome).split(" · ");
    const kpi = limpo((resto.join(" · ") || dono).replace(/^\d+\.\s*/, ""));
    const nome = limpo(dono).replace(/\s*\(.*\)$/, "") || alvo;
    const icone = (dono.match(EMOJI) || []).filter((c) => c !== "\u{FE0F}" && c !== "\u{200D}")[0] ?? "?";
    const parceiro = (limpo(str(x.cobranca_n2)).match(/cobrou\s+(\S+)/) || [])[1] ?? "";
    const valor = limpo(str(x.valor_atual)), meta = metaFalada(str(x.meta));
    fila.push({
      caso: {
        id, kpi: corta(kpi, 44), valor, meta, grave: str(x.veredito) === "RUIM", suspeito: alvo,
        pergunta: /^[\d.,]/.test(valor) ? `${nome}, por que "${corta(kpi, 44)}" está em ${valor}, se a meta é ${meta || "outra"}?`
          : `${nome}, por que "${corta(kpi, 44)}" segue "${valor || "em branco"}", se a meta é "${meta || "outra"}"?`,
        resposta: respostaDe(x), parceiro, desfecho: desfechoDe(str(x.status)),
      },
      suspeito: { id: alvo, nome, icone, parceiro },
    });
  }
  // uma rodada por suspeito de cada vez, para nenhum deles tomar o quadro inteiro
  const porAlvo = new Map<string, typeof fila>();
  for (const q of fila) porAlvo.set(q.suspeito.id, [...(porAlvo.get(q.suspeito.id) ?? []), q]);
  const donos = [...porAlvo.values()].slice(0, MAX_SUSPEITOS);
  const casos: Caso[] = [];
  for (let volta = 0; volta < MAX_POR_SUSPEITO; volta++)
    for (const d of donos) if (d[volta] && casos.length < MAX_CASOS) casos.push(d[volta].caso);
  const suspeitos = donos.map((d) => ({ ...d[0].suspeito, parceiro: d.find((q) => q.caso.parceiro && casos.includes(q.caso))?.caso.parceiro ?? "" }));
  return { casos, suspeitos };
}

/** Métricas ok e total, do próprio Sócrates ("53/111 BOM"); null = não veio (a cena não inventa número). */
export function verdadeDe(g: Guardiao | null): { ok: number; total: number } | null {
  const m = g ? detalhe(g, "kpis_no_verde").match(/(\d+)\s*\/\s*(\d+)/) : null;
  return m && Number(m[2]) > 0 ? { ok: Number(m[1]), total: Number(m[2]) } : null;
}
