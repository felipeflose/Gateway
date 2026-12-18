// 💪 Hércules: GET /v1/admin/hercules -> o que a cena mostra. Funções puras (testes/hercules.test.tsx).
import { MORADORES } from "../tartaro/dados";

export type Etapa = "testando_antes" | "trabalhando" | "testando" | "aplicando" | "reiniciando";
export type Fim = "aplicado" | "vencido" | "parcial" | "sem_efeito" | "revertido" | "reprovado" | "sem_mudanca" | "esperando" | "erro";
export type Monstro = { tipo: string; nome: string; erro: string; quem: string; pontos: number; estado: "vivo" | "lutando" | "vencido" | "ferido"; motivo: string };
export type Luta = {
  modo: "ao_vivo" | "replay" | "pronto" | "vazio";
  chave: string;
  etapa: Etapa | null;
  fim: Fim | null;
  alvo: Monstro | null;              // o monstro de agora (ou o da última luta, ou o próximo)
  doze: Monstro[];                   // os 12 trabalhos: as famílias que mais pesam + as vencidas
  vencidos: number;
  causa: string; mudanca: string; erro: string;
  abertos: number; ocorrencias: number; elogios: number; perguntas: number;
  desde: number;
  /** quem trabalha: "n1" (NVIDIA) ou "n2" (Claude, ajuda) */
  motor: "n1" | "n2" | null;
};

type O = Record<string, unknown>;
const ob = (v: unknown): O => (v && typeof v === "object" && !Array.isArray(v) ? (v as O) : {});
const arr = (v: unknown): O[] => (Array.isArray(v) ? v.map(ob) : []);
const num = (v: unknown) => (typeof v === "number" && isFinite(v) ? v : Number(v) || 0);
const txt = (v: unknown, n = 200) => String(v ?? "").replace(/\s+/g, " ").trim().slice(0, n);
const NOMES: Record<string, string> = { socrates: "Sócrates", hestia: "Héstia", cerbero: "Cérbero", nemesis: "Nêmesis", mnemosine: "Mnemósine", demeter: "Deméter", egide: "Égide", investigador: "Investigador", atlas: "Atlas", hermes: "Hermes", prometeu: "Prometeu", odisseu: "Odisseu", argos: "Argos", arquimedes: "Arquimedes" };
export const quemDe = (agente: string, origem: string) => NOMES[agente] ?? (agente ? agente.charAt(0).toUpperCase() + agente.slice(1) : origem);
const ETAPAS: Etapa[] = ["testando_antes", "trabalhando", "testando", "aplicando", "reiniciando"];
const FINS: Fim[] = ["aplicado", "vencido", "parcial", "sem_efeito", "revertido", "reprovado", "sem_mudanca", "esperando", "erro"];

const monstro = (f: O, estado: Monstro["estado"]): Monstro => {
  const tipo = String(f.categoria ?? "desconhecido"), ficha = MORADORES[tipo] ?? MORADORES.desconhecido;
  return { tipo, nome: ficha.nome, erro: ficha.erro, quem: quemDe(String(f.agente ?? ""), String(f.origem ?? "")), pontos: num(f.ordem ?? f.pontos), estado, motivo: txt(f.motivo, 90) };
};
const chaveF = (f: O) => `${f.categoria}|${f.origem}|${f.agente}`;

export function lutaDe(estado: unknown, agora: number): Luta {
  const e = ob(estado), and = ob(e.andamento), tart = ob(e.tartaro), soc = ob(e.socrates);
  const trabs = arr(e.trabalhos).filter((t) => t.trabalho_id && t.categoria), fams = arr(e.familias).filter((f) => f.categoria);
  const ult = trabs[0] ?? null, prox = e.proximo ? ob(e.proximo) : null;
  // os 12: primeiro os vencidos (troféus), depois os que mais pesam
  const venc = new Map<string, O>(); for (const t of trabs) if (t.status === "vencido" && !venc.has(chaveF(t))) venc.set(chaveF(t), t);
  const etapa = ETAPAS.includes(and.etapa as Etapa) ? (and.etapa as Etapa) : null;
  const alvoVivo = etapa ? ob(and.familia) : null;
  const doze: Monstro[] = [...[...venc.values()].map((t) => monstro(t, "vencido"))];
  for (const f of fams) { if (doze.length >= 12) break; if (venc.has(chaveF(f))) continue; doze.push(monstro(f, alvoVivo && chaveF(alvoVivo) === chaveF(f) ? "lutando" : "vivo")); }
  const res = ob(ult?.resumo);
  const base: Luta = { modo: "vazio", chave: "vazio", etapa: null, fim: null, alvo: prox ? monstro(prox, "vivo") : null, doze: doze.slice(0, 12), vencidos: venc.size,
    causa: "", mudanca: "", erro: "", abertos: num(tart.abertos), ocorrencias: num(tart.ocorrencias), elogios: num(soc.elogios), perguntas: num(soc.perguntas), desde: 0, motor: null };
  if (etapa && alvoVivo && alvoVivo.categoria) return { ...base, modo: "ao_vivo", chave: `vivo:${and.trabalho_id}`, etapa, alvo: monstro(alvoVivo, "lutando"), desde: Math.max(0, agora - num(and.desde)), motor: and.motor === "claude" ? "n2" : and.motor ? "n1" : null };
  if (ult) {
    const fim = FINS.includes(ult.status as Fim) ? (ult.status as Fim) : "erro";
    const est: Monstro["estado"] = fim === "vencido" ? "vencido" : fim === "aplicado" || fim === "parcial" ? "ferido" : "vivo";
    return { ...base, modo: "replay", chave: `luta:${ult.trabalho_id}:${fim}`, fim, alvo: monstro(ult, est), causa: txt(res.causa), mudanca: txt(res.o_que_mudei), erro: txt(ult.erro), motor: ult.motor === "claude" ? "n2" : ult.motor ? "n1" : null };
  }
  return prox ? { ...base, modo: "pronto", chave: `pronto:${chaveF(prox)}` } : base;
}
