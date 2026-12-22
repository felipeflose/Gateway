// ⚕️ Templo de Asclépio: GET /v1/admin/cura -> o que a cena mostra. Funções puras (testes/cura.test.tsx).
// Asclépio analisa, Palamedes confirma e Mentor reescreve o manual (.md) do agente que mais erra, pelo agy.

export type Etapa = "asclepio" | "palamedes" | "mentor";
export type Desfecho = "aplicada" | "mantida" | "revertida" | "piorou" | "recusada" | "erro";
export type Modo = "ao_vivo" | "replay" | "sem_cota" | "vazio";

export type Consulta = {
  modo: Modo;
  /** quem responde: "NVIDIA" (principal) ou "agy" */
  motor: string;
  chave: string;                 // muda quando a história muda: a cena recomeça
  paciente: string | null;       // id do agente na maca
  etapa: Etapa | null;           // ao vivo: quem está trabalhando agora
  desfecho: Desfecho | null;     // replay: como terminou a última consulta
  etapaErro: Etapa | null;
  diagnostico: string;
  provas: string[];              // causas com prova (Asclépio)
  regras: string[];              // o que Palamedes aprovou
  motivo: string;                // por que Palamedes aprovou ou recusou
  resumo: string;                // o que Mentor mudou
  erro: string;                  // a mensagem, quando deu erro
  fora: string[];                // o que não se resolve no manual
  pontos: number | null;         // placar do Zeus do paciente
  pontosDepois: number | null;
  proximo: { agente: string; pontos: number } | null;
  semCotaAte: number | null;
  desde: number;                 // segundos desde o começo da consulta ao vivo
};

export const NOMES_CURA: Record<string, string> = {
  cerbero: "Cérbero", atlas: "Atlas", odisseu: "Odisseu", hestia: "Héstia", egide: "Égide", hermes: "Hermes", argos: "Argos",
  mnemosine: "Mnemósine", nemesis: "Nêmesis", arquimedes: "Arquimedes", demeter: "Deméter", prometeu: "Prometeu",
  socrates: "Sócrates", olimpo: "Zeus", semideus: "Semideus", semideuses: "Semideus",
};
export const nomeDe = (id: string | null) => (id ? NOMES_CURA[id] ?? id.charAt(0).toUpperCase() + id.slice(1) : "");

type Obj = Record<string, unknown>;
const ob = (v: unknown): Obj => (v && typeof v === "object" && !Array.isArray(v) ? (v as Obj) : {});
const txt = (v: unknown, n = 220) => String(v ?? "").replace(/\s+/g, " ").trim().slice(0, n);
const lista = (v: unknown, n = 6): string[] => (Array.isArray(v) ? v : []).map((x) => (typeof x === "string" ? x : txt(ob(x).causa ?? ob(x).regra ?? ""))).map((s) => txt(s, 140)).filter(Boolean).slice(0, n);
const num = (v: unknown) => (typeof v === "number" && isFinite(v) ? v : v != null && v !== "" && isFinite(Number(v)) ? Number(v) : null);
const ETAPAS: Etapa[] = ["asclepio", "palamedes", "mentor"];
const etapa = (v: unknown): Etapa | null => (ETAPAS.includes(v as Etapa) ? (v as Etapa) : null);
const DESFECHOS: Desfecho[] = ["aplicada", "mantida", "revertida", "piorou", "recusada", "erro"];

export function consultaDe(estado: unknown, agora: number): Consulta {
  const e = ob(estado), and = ob(e.andamento), cota = ob(e.cota);
  const curas = Array.isArray(e.curas) ? e.curas.map(ob).filter((x) => x.cura_id && x.agente) : [];
  const ult = curas[0] ?? null;
  const prox = ob(e.proximo), proximo = prox.agente ? { agente: String(prox.agente), pontos: num(prox.pontos) ?? 0 } : null;
  const ate = num(cota.sem_cota_ate), semCotaAte = ate && ate > agora && e.nvidia !== true ? ate : null;   // com a NVIDIA, a falta de cota do agy não para nada
  const placar = Array.isArray(e.placar) ? e.placar.map(ob) : [];
  const pontosDe = (ag: string | null) => num(placar.find((p) => p.agente === ag || (ag === "semideus" && p.agente === "semideuses"))?.pontos);
  const base: Consulta = { modo: "vazio", motor: e.nvidia === true ? "NVIDIA" : "agy", chave: "vazio", paciente: proximo?.agente ?? null, etapa: null, desfecho: null, etapaErro: null, diagnostico: "",
    provas: [], regras: [], motivo: "", resumo: "", erro: "", fora: [], pontos: proximo?.pontos ?? null, pontosDepois: null, proximo, semCotaAte, desde: 0 };

  const et = etapa(and.etapa);
  if (et && and.agente) {
    const ag = String(and.agente);
    return { ...base, modo: "ao_vivo", chave: `vivo:${and.cura_id ?? ag}`, paciente: ag, etapa: et, pontos: pontosDe(ag), desde: Math.max(0, agora - (num(and.desde) ?? agora)) };
  }
  const daCura = (c: Obj): Partial<Consulta> => {
    const diag = ob(c.diagnostico), conf = ob(c.confirmacao);
    return {
      paciente: String(c.agente ?? ""), desfecho: DESFECHOS.includes(c.status as Desfecho) ? (c.status as Desfecho) : "erro",
      etapaErro: etapa(c.etapa_erro) ?? (c.status === "erro" ? (Object.keys(diag).length ? (Object.keys(conf).length ? "mentor" : "palamedes") : "asclepio") : null),
      diagnostico: txt(diag.diagnostico || c.erro), provas: lista(diag.causas, 4), regras: lista(conf.regras_aprovadas, 5),
      motivo: txt(conf.motivo || c.resumo), resumo: txt(c.resumo), erro: txt(c.erro), fora: lista(c.fora_do_manual, 3),
      pontos: num(c.pontos_antes), pontosDepois: num(c.pontos_depois),
    };
  };
  if (semCotaAte) return { ...base, ...(ult ? daCura(ult) : {}), modo: "sem_cota", chave: `cota:${Math.round(semCotaAte / 600)}`, paciente: proximo?.agente ?? (ult ? String(ult.agente) : null), desfecho: null };
  if (ult) return { ...base, ...daCura(ult), modo: "replay", chave: `cura:${ult.cura_id}:${ult.status}` };
  return base;
}

/** "sáb 08:00" */
export function quando(ts: number): string {
  const d = new Date(ts * 1000), dias = ["dom", "seg", "ter", "qua", "qui", "sex", "sáb"];
  return `${dias[d.getDay()]} ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

export const milhar = (n: number) => Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ".");
