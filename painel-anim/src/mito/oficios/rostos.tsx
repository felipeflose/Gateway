import React from "react";
import { Cerbero } from "../../fila/cerbero";
import { LINHA } from "../Palco";
import { Busto, type Traje } from "./Heroi";

// O rosto de cada agente, o mesmo em todas as cenas.
export const TRAJES: Record<string, Traje> = {
  atlas: { manto: "#059669", cabelo: "#5a3210", barba: true, nu: true, pele: "#e8b48a", cabeca: "diadema" },
  odisseu: { manto: "#0369a1", cabelo: "#5a3210", barba: true, cabeca: "louro", tunica: "#e0f2fe" },
  hestia: { manto: "#d97706", cabelo: "#7c2d12", estilo: "coque", cabeca: "veu", tunica: "#fff3da" },
  egide: { manto: "#7e22ce", cabelo: "#1d1d2b", estilo: "longo", cabeca: "elmo", tunica: "#e9d5ff" },
  hermes: { manto: "#0891b2", cabelo: "#a16207", cabeca: "petaso", tunica: "#f8fafc" },
  argos: { manto: "#047857", cabelo: "#1d1d2b", cemOlhos: true, cabeca: "diadema", tunica: "#d1fae5" },
  jano: { manto: "#b45309", cabelo: "#5a3210", estilo: "curto", cabeca: "louro", tunica: "#fef3c7" },
  mnemosine: { manto: "#6d28d9", cabelo: "#2a1646", estilo: "longo", cabeca: "estrelas", tunica: "#ede9fe" },
  nemesis: { manto: "#be185d", cabelo: "#1d1d2b", estilo: "longo", cabeca: "louro", tunica: "#fce7f3" },
  arquimedes: { manto: "#0284c7", cabelo: "#cbd5e1", barba: true, cabeca: "diadema", tunica: "#f0f9ff" },
  demeter: { manto: "#15803d", cabelo: "#a16207", estilo: "longo", cabeca: "espigas", tunica: "#fef9c3" },
  prometeu: { manto: "#dc2626", cabelo: "#7c2d12", barba: true, nu: true, pele: "#e8b48a", cabeca: "chamas" },
  socrates: { manto: "#b45309", cabelo: "#e5e7eb", barba: true, tunica: "#f3ead6" },
  olimpo: { manto: "#b45309", cabelo: "#f1f5f9", barba: true, nu: true, cabeca: "louro" },
  semideuses: { manto: "#4f46e5", cabelo: "#1d1d2b", cabeca: "elmo", tunica: "#e0e7ff" },
  conselho_n2: { manto: "#1d4ed8", cabelo: "#94a3b8", barba: true, cabeca: "raios", tunica: "#dbeafe" },
};
export const trajeDo = (id: string): Traje => TRAJES[id] ?? { manto: "#a16207", cabelo: "#4b3621", cabeca: "louro" };
export type Humor = { olhar?: number; testa?: number; boca?: number; feliz?: boolean; dorme?: boolean };
/** Busto do agente: cabeça em 0,0, base em y = 62. `id` de clip único por cena. */
export const Rosto: React.FC<{ id: string; f: number; h?: Humor; clip: string }> = ({ id, f, h = {}, clip }) => (id === "cerbero"
  ? <g><clipPath id={`${clip}-cer`}><rect x={-90} y={-90} width={180} height={152} /></clipPath><g clipPath={`url(#${clip}-cer)`}><g transform="translate(0 96) scale(0.86)"><Cerbero f={f} tp={99} pose={h.dorme ? "dormindo" : h.feliz ? "feliz" : "normal"} mira={h.olhar ?? 0} late={(h.boca ?? 0) > 0.5} placa={{ cor: LINHA, texto: "", esc: 0.0001, bal: 0 }} /></g></g></g>
  : <Busto f={f} tr={trajeDo(id)} a={{ olhar: h.olhar ?? 0, testa: h.testa ?? 0, boca: h.boca ?? 0, feliz: h.feliz, dorme: h.dorme }} />);
