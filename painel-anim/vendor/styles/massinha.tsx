import React from "react";
import type { EstiloDef } from "../types";
import { hash, rng } from "../util";
import { criarScene, type Pincel } from "./fabrica";

// Massinha de modelar: formas arredondadas e imperfeitas com textura de dedo, sombra macia, fundo de papel-cartao.
// Stop-motion a 12 fps: a silhueta "ferve" (3 variacoes ciclando) e as entradas fazem squash and stretch.
const COR = { bg: "#E9C79A", laranja: "#E4572E", amarelo: "#F2B134", verde: "#6BA368", azul: "#4F8FC0", rosa: "#E58BA5", marrom: "#3a2a20", creme: "#FFF1D0" };
const FONT = '"Baloo 2", "Fredoka", sans-serif';

/** curva suave (Catmull-Rom) por pontos fechados */
const suave = (p: [number, number][]) => {
  const n = p.length;
  let d = `M${p[0][0]},${p[0][1]}`;
  for (let i = 0; i < n; i++) {
    const a = p[(i - 1 + n) % n], b = p[i], c = p[(i + 1) % n], e = p[(i + 2) % n];
    d += `C${b[0] + (c[0] - a[0]) / 6},${b[1] + (c[1] - a[1]) / 6} ${c[0] - (e[0] - b[0]) / 6},${c[1] - (e[1] - b[1]) / 6} ${c[0]},${c[1]}`;
  }
  return d + "Z";
};
/** blob "quadrado arredondado" imperfeito */
export const blob = (w: number, h: number, seed: number, jit = 0.05) => {
  const rr = rng(seed);
  const n = 16;
  const pts: [number, number][] = [];
  for (let i = 0; i < n; i++) {
    const a = (i / n) * Math.PI * 2;
    const c = Math.cos(a), s = Math.sin(a);
    const k = 1 + (rr() - 0.5) * jit * 2;
    pts.push([Math.sign(c) * Math.pow(Math.abs(c), 0.42) * (w / 2) * k, Math.sign(s) * Math.pow(Math.abs(s), 0.42) * (h / 2) * k]);
  }
  return suave(pts);
};
const elastico = (t: number) => (t <= 0 ? 0 : 1 - Math.exp(-t / 3.2) * Math.cos(t * 0.85));

export const P: Pincel = {
  passo: 2.5,
  cores: [COR.laranja, COR.amarelo, COR.verde, COR.azul, COR.rosa],
  texto: { font: FONT, peso: 800, fill: (c) => (c === COR.amarelo || c === COR.verde ? COR.marrom : "#fff8ea"), larg: 20 },
  defs: ({ seed }) => (
    <>
      <filter id="clay" x="-10%" y="-10%" width="120%" height="120%">
        <feTurbulence type="fractalNoise" baseFrequency="0.75" numOctaves="3" seed={seed % 50} result="n" />
        <feDiffuseLighting in="n" lightingColor="#ffffff" surfaceScale="2.4" result="l"><feDistantLight azimuth="225" elevation="58" /></feDiffuseLighting>
        <feComposite in="l" in2="SourceGraphic" operator="in" result="lc" />
        <feBlend in="SourceGraphic" in2="lc" mode="multiply" />
      </filter>
      <filter id="grao" x="0" y="0" width="100%" height="100%">
        <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed="4" />
        <feColorMatrix type="matrix" values="0 0 0 0 0.25  0 0 0 0 0.15  0 0 0 0 0.05  0 0 0 0.5 -0.12" />
      </filter>
      <filter id="suave"><feGaussianBlur stdDeviation="14" /></filter>
      <radialGradient id="vinheta" cx="50%" cy="50%" r="75%"><stop offset="60%" stopColor="#000" stopOpacity="0" /><stop offset="100%" stopColor="#5a3a1a" stopOpacity="0.35" /></radialGradient>
    </>
  ),
  fundo: ({ W, H }) => (
    <g>
      <rect width={W} height={H} fill={COR.bg} />
      <rect width={W} height={H} filter="url(#grao)" />
      <rect width={W} height={H} fill="url(#vinheta)" />
    </g>
  ),
  card: ({ w, h, cor, f, seed, i, u }) => {
    const v = Math.floor(f / 2.5) % 3;
    const d = blob(w, h, seed + i * 7 + v * 131, 0.045);
    return (
      <g>
        <ellipse cx={u * 0.8} cy={h / 2 + u * 1.2} rx={w * 0.46} ry={u * 1.6} fill="#5a3a1a" opacity={0.34} filter="url(#suave)" />
        <path d={d} fill={cor} filter="url(#clay)" />
        <path d={d} fill="none" stroke="#fff" strokeOpacity={0.16} strokeWidth={u * 0.5} transform="scale(0.96)" />
        {[0.3, 0.52, 0.74].map((k, n) => <path key={n} d={`M${-w * 0.4 + w * k * 0.9},${-h * 0.36} q${u * 0.8},${u * 0.5} ${u * 1.8},0`} stroke="#000" strokeOpacity={0.12} strokeWidth={u * 0.35} fill="none" strokeLinecap="round" />)}
      </g>
    );
  },
  entra: (t, { u }) => {
    const s = elastico(t);
    const sq = Math.max(0, 1 - s) * 0.3;
    return { tx: 0, ty: -Math.max(0, 1 - s) * u * 6, sx: Math.max(0.01, s * (1 + sq)), sy: Math.max(0.01, s * (1 - sq)), rot: t < 14 ? (Math.floor(t / 2.5) % 2 ? 1.6 : -1.6) * Math.max(0, 1 - t / 14) : 0, op: t < 0 ? 0 : 1 };
  },
  conector: ({ a, b, p, u, f }) => {
    const dx = b.x - a.x, dy = b.y - a.y, L = Math.hypot(dx, dy) || 1;
    const nx = -dy / L, ny = dx / L;
    const m = (k: number) => `${a.x + dx * k + nx * Math.sin(k * 9 + f * 0.05) * u * 1.4},${a.y + dy * k + ny * Math.sin(k * 9 + f * 0.05) * u * 1.4}`;
    const d = `M${a.x},${a.y} L${m(0.2)} L${m(0.4)} L${m(0.6)} L${m(0.8)} L${b.x},${b.y}`;
    return (
      <g>
        <path d={d} stroke="#5a3a1a" strokeOpacity={0.3} strokeWidth={u * 2} strokeLinecap="round" strokeLinejoin="round" fill="none" pathLength={1} strokeDasharray={`${p} 1`} transform={`translate(${u * 0.5} ${u * 0.7})`} />
        <path d={d} stroke={COR.laranja} strokeWidth={u * 1.7} strokeLinecap="round" strokeLinejoin="round" fill="none" pathLength={1} strokeDasharray={`${p} 1`} filter="url(#clay)" />
      </g>
    );
  },
  decorTitulo: ({ f, W, u, seed }) => {
    const v = Math.floor(f / 2.5) % 3;
    return (
      <g>
        <g transform={`translate(${W * 0.8} ${u * 18})`}>
          <path d={blob(u * 14, u * 14, seed + v * 5, 0.04)} fill={COR.amarelo} filter="url(#clay)" />
        </g>
        <g transform={`translate(${W * 0.2} ${u * 20})`}>
          {[[-4, 0, 6], [2, -2, 7], [8, 1, 5]].map(([x, y, r], k) => <path key={k} transform={`translate(${x * u} ${y * u})`} d={blob(r * u * 1.5, r * u * 1.2, seed + k + v * 9, 0.05)} fill="#fff8ea" filter="url(#clay)" />)}
        </g>
      </g>
    );
  },
  titulo: ({ f, linhas, tS, cx, y, seed }) => (
    <g>
      {linhas.map((l, i) => {
        const t = f - (4 + i * 4);
        if (t < 0) return null;
        const s = Math.max(0.01, elastico(t));
        return (
          <g key={i} transform={`translate(${cx} ${y + (i - (linhas.length - 1) / 2) * tS * 1.05}) scale(${s * (1 + (1 - s) * 0.2)} ${s * (1 - (1 - s) * 0.2)})`}>
            <text x={tS * 0.05} y={tS * 0.42} textAnchor="middle" fontFamily={FONT} fontWeight={800} fontSize={tS} fill="#5a3a1a" fillOpacity={0.4}>{l}</text>
            <text x={0} y={tS * 0.35} textAnchor="middle" fontFamily={FONT} fontWeight={800} fontSize={tS} fill={COR.creme} stroke={COR.marrom} strokeWidth={tS * 0.09} strokeLinejoin="round" paintOrder="stroke" filter="url(#clay)" style={{ transform: `rotate(${((seed + i) % 3) - 1}deg)` }}>{l}</text>
          </g>
        );
      })}
    </g>
  ),
  decorNumero: ({ f, cx, cy, r, seed }) => {
    const s = Math.max(0.01, elastico(f - 1));
    const v = Math.floor(f / 2.5) % 3;
    return (
      <g transform={`translate(${cx} ${cy}) scale(${s})`}>
        <path d={blob(r * 1.6, r * 1.45, seed + v * 3, 0.05)} fill={COR.laranja} filter="url(#clay)" />
      </g>
    );
  },
  selo: ({ f, cx, cy, u, seed }) => {
    const t = Math.max(0, f - 26);
    const ach = Math.min(1, t / 10);
    return <g transform={`translate(${cx} ${cy}) scale(${1 + ach * 0.5} ${1 - ach * 0.45})`}><path d={blob(u * 11, u * 11, seed + 3, 0.05)} fill={COR.rosa} filter="url(#clay)" /></g>;
  },
};
void hash;

export const massinha: EstiloDef = {
  id: "massinha",
  nome: "Massinha",
  Scene: criarScene(P),
  logo: "dark",
  tema: { font: FONT, peso: 800, texto: COR.marrom, acento: COR.laranja, painelBg: "#F6E7C1", painelTexto: COR.marrom, raio: 28, sombra: "0 10px 18px rgba(90,58,26,.35)", passo: 2 },
  ritmo: { base: 8, fator: 0.55, min: 8 },
  som: { cena: "pop", item: "tick" },
  contador: true,
  legenda: { font: FONT, color: COR.marrom, accent: COR.laranja, bg: "#F6E7C1", border: `4px solid ${COR.marrom}`, radius: 26, size: 1.0 },
};
