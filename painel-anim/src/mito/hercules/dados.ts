// 💪 Hércules: GET /v1/admin/hercules -> o que a cena mostra. Funções puras (testes/hercules.test.tsx).
import { MORADORES } from "../tartaro/dados";

export type Etapa = "testando_antes" | "trabalhando" | "testando" | "aplicando" | "reiniciando";
export type Fim = "aplicado" | "vencido" | "parcial" | "sem_efeito" | "revertido" | "reprovado" | "sem_mudanca" | "esperando" | "erro";
export type Monstro = { tipo: string; nome: string; erro: string; quem: string; pontos: number; estado: "vivo" | "lutando" | "vencido" | "ferido"; motivo: string };
export type Rodada = {
  motor: string;
  papel: "n1" | "n2" | "iolau";
  status: "pronto" | "erro" | "reprovado" | "sem_mudanca";
  erro: string;
  duracaoS: number | null;
};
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
  /** quem trabalha: "n1" (NVIDIA) ou "n2" (Claude/Iolau, ajuda) */
  motor: "n1" | "n2" | null;
  motorNome: string | null;
  rodadas: Rodada[];
  testesAntes: number | null;
  testesDepois: number | null;
  linhas: number;
  arquivos: number;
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

export const motorCurto = (raw: unknown): string => {
  const s = String(raw ?? "").trim();
  if (!s) return "";
  if (s === "claude") return "Claude";
  if (s.startsWith("iolau:")) return `Iolau (${s.slice(6)})`;
  return s.replace("nvidia/", "").split("/").pop() || s;
};
const papelDe = (raw: string): Rodada["papel"] => (raw === "claude" ? "n2" : raw.startsWith("iolau:") ? "iolau" : "n1");
const statusRod = (s: string): Rodada["status"] => (s === "pronto" || s === "ok" ? "pronto" : s === "reprovado" ? "reprovado" : s === "sem_mudanca" ? "sem_mudanca" : "erro");

function rodadasDe(t: O): Rodada[] {
  const out: Rodada[] = [];
  const rawTent = Array.isArray(t.tentativas) ? t.tentativas : [];
  for (const item of rawTent) {
    const x = ob(item);
    const mRaw = String(x.motor ?? "").trim();
    const st = String(x.status ?? "erro");
    const errRaw = String(x.erro ?? "");
    if (st === "erro" && /\s+\|\s+(?:nvidia\/|claude:|iolau:)/.test(errRaw)) {
      for (const part of errRaw.split(/\s+\|\s+(?=(?:nvidia\/|claude:|iolau:))/)) {
        const m = part.match(/^([^:]+):\s*([\s\S]+)$/);
        if (m) {
          const rm = m[1].trim();
          out.push({ motor: motorCurto(rm), papel: papelDe(rm), status: "erro", erro: txt(m[2], 180), duracaoS: null });
          continue;
        }
      }
      if (out.length) continue;
    }
    if (!mRaw && !errRaw) continue;
    out.push({
      motor: motorCurto(mRaw || "NVIDIA"),
      papel: papelDe(mRaw),
      status: statusRod(st),
      erro: txt(errRaw, 180),
      duracaoS: x.duracao_s != null && isFinite(Number(x.duracao_s)) ? Number(x.duracao_s) : null,
    });
  }
  if (!out.length && t.motor) {
    const mRaw = String(t.motor);
    const st = String(t.status ?? "erro");
    out.push({
      motor: motorCurto(mRaw),
      papel: papelDe(mRaw),
      status: st === "reprovado" ? "reprovado" : st === "sem_mudanca" ? "sem_mudanca" : st === "erro" ? "erro" : "pronto",
      erro: txt(t.erro, 180),
      duracaoS: null,
    });
  }
  for (const a of arr(t.acoes_iolau)) {
    if (a.tipo === "braco_reserva") continue;
    const am = String(a.motor ?? "iolau");
    out.push({
      motor: am.startsWith("iolau") ? motorCurto(am) : `Iolau (${motorCurto(am)})`,
      papel: "iolau",
      status: a.status === "aplicado" ? "pronto" : a.status === "reprovado" ? "reprovado" : "erro",
      erro: txt(a.erro, 160),
      duracaoS: null,
    });
  }
  return out;
}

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
  const famAnd = ob(and.familia);
  const trabAnd = and.trabalho_id ? trabs.find((t) => t.trabalho_id === and.trabalho_id) ?? null : null;
  const alvoVivo = etapa ? (famAnd.categoria ? famAnd : trabAnd) : null;
  const doze: Monstro[] = [...[...venc.values()].map((t) => monstro(t, "vencido"))];
  for (const f of fams) { if (doze.length >= 12) break; if (venc.has(chaveF(f))) continue; doze.push(monstro(f, alvoVivo && chaveF(alvoVivo) === chaveF(f) ? "lutando" : "vivo")); }
  const res = ob(ult?.resumo);
  const base: Luta = { modo: "vazio", chave: "vazio", etapa: null, fim: null, alvo: prox ? monstro(prox, "vivo") : null, doze: doze.slice(0, 12), vencidos: venc.size,
    causa: "", mudanca: "", erro: "", abertos: num(tart.abertos), ocorrencias: num(tart.ocorrencias), elogios: num(soc.elogios), perguntas: num(soc.perguntas),
    desde: 0, motor: null, motorNome: null, rodadas: [], testesAntes: null, testesDepois: null, linhas: 0, arquivos: 0 };
  if (etapa && alvoVivo && alvoVivo.categoria) {
    const mot = and.motor ?? trabAnd?.motor;
    const motStr = String(mot ?? "");
    return {
      ...base,
      modo: "ao_vivo",
      chave: `vivo:${and.trabalho_id}`,
      etapa,
      alvo: monstro(alvoVivo, "lutando"),
      desde: Math.max(0, agora - num(and.desde)),
      motor: motStr === "claude" || motStr.startsWith("iolau:") ? "n2" : motStr ? "n1" : null,
      motorNome: motStr ? motorCurto(motStr) : null,
    };
  }
  if (ult) {
    const fim = FINS.includes(ult.status as Fim) ? (ult.status as Fim) : "erro";
    const est: Monstro["estado"] = fim === "vencido" ? "vencido" : fim === "aplicado" || fim === "parcial" ? "ferido" : "vivo";
    const motStr = String(ult.motor ?? "");
    const rodadas = rodadasDe(ult);
    return {
      ...base,
      modo: "replay",
      chave: `luta:${ult.trabalho_id}:${fim}`,
      fim,
      alvo: monstro(ult, est),
      causa: txt(res.causa),
      mudanca: txt(res.o_que_mudei),
      erro: txt(ult.erro),
      motor: motStr === "claude" || motStr.startsWith("iolau:") || rodadas.some((r) => r.papel !== "n1") ? "n2" : motStr ? "n1" : null,
      motorNome: motStr ? motorCurto(motStr) : null,
      rodadas,
      testesAntes: Array.isArray(ult.testes_antes) ? ult.testes_antes.length : null,
      testesDepois: Array.isArray(ult.testes_depois) ? ult.testes_depois.length : null,
      linhas: num(ult.linhas),
      arquivos: Array.isArray(ult.arquivos) ? ult.arquivos.length : 0,
    };
  }
  return prox ? { ...base, modo: "pronto", chave: `pronto:${chaveF(prox)}` } : base;
}