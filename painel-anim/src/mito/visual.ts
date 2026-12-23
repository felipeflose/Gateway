import type { Atributo, Coroa, Pose } from "./Deus";

// Traje de cada guardião quando aparece como figura menor (medalhões e parceiros na stoa do Sócrates).
export type Visual = { atributo: Atributo; toga: string; cabelo?: string; barba?: boolean; coroa?: Coroa; cemOlhos?: boolean; pose?: Pose };
export const VISUAL: Record<string, Visual> = {
  odisseu: { atributo: "bussola", toga: "#38bdf8", barba: true, cabelo: "#5a3210" },
  atlas: { atributo: "globo", toga: "#34d399", barba: true, pose: "erguendo" },
  hestia: { atributo: "nenhum", toga: "#f59e0b", cabelo: "#7c2d12", coroa: "louro" },
  egide: { atributo: "escudo", toga: "#a855f7", cabelo: "#1d1d2b", coroa: "raios" },
  hermes: { atributo: "caduceu", toga: "#06b6d4", cabelo: "#3a2a20" },
  prometeu: { atributo: "tocha", toga: "#ef4444", barba: true, cabelo: "#5a3210" },
  argos: { atributo: "nenhum", toga: "#10b981", cabelo: "#1d1d2b", cemOlhos: true, pose: "apontando" },
  mnemosine: { atributo: "pergaminho", toga: "#8b5cf6", cabelo: "#2a1646", coroa: "estrelas" },
  jano: { atributo: "nenhum", toga: "#d97706", barba: true, cabelo: "#5a3210", coroa: "louro", pose: "apontando" },
  nemesis: { atributo: "balanca", toga: "#ec4899", cabelo: "#1d1d2b", coroa: "louro" },
  arquimedes: { atributo: "compasso", toga: "#0ea5e9", barba: true, cabelo: "#cbd5e1", pose: "apontando" },
  demeter: { atributo: "trigo", toga: "#16a34a", cabelo: "#a16207", coroa: "louro" },
  socrates: { atributo: "lanterna", toga: "#f43f5e", barba: true, cabelo: "#cbd5e1" },
};
