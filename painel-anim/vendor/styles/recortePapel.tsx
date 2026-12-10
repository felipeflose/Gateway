import React from "react";
import type { EstiloDef } from "../types";
import { prog, rng } from "../util";
import { criarScene, type Pincel } from "./fabrica";

// Recorte de papel: camadas de papel com sombra projetada, bordas irregulares, fibra, cores chapadas, 12 fps.
const COR = { ambar: "#F2A541", vermelho: "#E4572E", azul: "#3A7CA5", celeste: "#81C3D7", verde: "#2F6F5E", papel: "#FFFAF0", tinta: "#22303c", rosa: "#F28AA0" };
const FONT = '"Alfa Slab One", Georgia, serif';

/** poligono de papel com bordas levemente irregulares */
const papel = (w: number, h: number, seed: number, j = 0.012) => {
  const rr = rng(seed);
  const pts: string[] = [];
  const nx = 6, ny = 3;
  const jit = () => (rr() - 0.5) * Math.min(w, h) * j * 2;
  for (let i = 0; i <= nx; i++) pts.push(`${-w / 2 + (w * i) / nx + jit()},${-h / 2 + jit()}`);
  for (let i = 1; i <= ny; i++) pts.push(`${w / 2 + jit()},${-h / 2 + (h * i) / ny + jit()}`);
  for (let i = nx - 1; i >= 0; i--) pts.push(`${-w / 2 + (w * i) / nx + jit()},${h / 2 + jit()}`);
  for (let i = ny - 1; i >= 1; i--) pts.push(`${-w / 2 + jit()},${-h / 2 + (h * i) / ny + jit()}`);
  return `M${pts.join("L")}Z`;
};
const colina = (W: number, y: number, amp: number, k: number, off: number) => {
  let d = `M${-W * 0.2},${y + amp * 4}`;
  for (let x = -W * 0.2; x <= W * 1.2; x += W / 14) d += `L${x},${y + Math.sin((x + off) * k) * amp}`;
  return d + `L${W * 1.2},${y + amp * 4}Z`;
};

export const P: Pincel = {
  passo: 2.5,
  cores: [COR.ambar, COR.celeste, COR.rosa, COR.verde, COR.vermelho],
  texto: { font: FONT, peso: 400, fill: (c) => (c === COR.verde || c === COR.vermelho || c === COR.azul ? "#fffaf0" : COR.tinta), larg: 20 },
  defs: () => (
    <>
      <filter id="sombra" x="-20%" y="-20%" width="140%" height="150%"><feDropShadow dx="0" dy="7" stdDeviation="5" floodColor="#1b2833" floodOpacity="0.32" /></filter>
      <filter id="fibra" x="0" y="0" width="100%" height="100%">
        <feTurbulence type="fractalNoise" baseFrequency="0.035 0.6" numOctaves="4" seed="9" />
        <feColorMatrix type="matrix" values="0 0 0 0 0.3  0 0 0 0 0.25  0 0 0 0 0.15  0 0 0 0.9 -0.28" />
      </filter>
    </>
  ),
  fundo: ({ W, H, f, u }) => (
    <g>
      <rect width={W} height={H} fill={COR.papel} />
      <circle cx={W * 0.8} cy={H * 0.17} r={u * 9} fill={COR.ambar} filter="url(#sombra)" />
      {[[0.2, 0.2], [0.55, 0.12]].map(([x, y], k) => (
        <g key={k} transform={`translate(${((x * W + f * 0.5 * (k + 1)) % (W * 1.3)) - W * 0.15} ${y * H})`} filter="url(#sombra)">
          <circle r={u * 3.6} cx={0} fill="#fff" /><circle r={u * 4.6} cx={u * 4} cy={-u} fill="#fff" /><circle r={u * 3.4} cx={u * 8} cy={u * 0.5} fill="#fff" /><rect x={-u * 3} y={0} width={u * 14} height={u * 3.4} fill="#fff" />
        </g>
      ))}
      <path d={colina(W, H * 0.74, u * 3, 0.006, f * 0.6)} fill={COR.celeste} filter="url(#sombra)" />
      <path d={colina(W, H * 0.82, u * 3.4, 0.008, f * 1.2 + 200)} fill={COR.azul} filter="url(#sombra)" />
      <path d={colina(W, H * 0.9, u * 3, 0.007, f * 2 + 90)} fill={COR.verde} filter="url(#sombra)" />
    </g>
  ),
  frente: ({ W, H }) => <rect width={W} height={H} filter="url(#fibra)" style={{ mixBlendMode: "multiply" }} opacity={0.55} />,
  card: ({ w, h, cor, i, seed, u }) => (
    <g filter="url(#sombra)">
      <path d={papel(w + u * 1.2, h + u * 1.2, seed + i, 0.01)} fill="#fff" />
      <path d={papel(w, h, seed + i + 50)} fill={cor} />
      <rect x={-u * 3} y={-h / 2 - u * 0.9} width={u * 6} height={u * 1.8} fill="#fff" opacity={0.55} transform={`rotate(${(i % 2 ? 4 : -4)} 0 ${-h / 2})`} />
    </g>
  ),
  // desliza por tras de outra camada e "dobra" abrindo
  entra: (t, { w, i }) => {
    const q = prog(t, 0, 9);
    const dir = i % 2 ? 1 : -1;
    return { tx: (1 - q) * w * 0.35 * dir, ty: 0, sx: 1, sy: Math.max(0.02, q), rot: 0, op: t < 0 ? 0 : 1 };
  },
  conector: ({ a, b, p, u }) => (
    <g filter="url(#sombra)">
      <line x1={a.x} y1={a.y} x2={a.x + (b.x - a.x) * p} y2={a.y + (b.y - a.y) * p} stroke={COR.tinta} strokeWidth={u * 0.5} strokeDasharray={`${u * 1.6} ${u * 1.1}`} strokeLinecap="round" />
      <circle cx={a.x} cy={a.y} r={u * 0.9} fill={COR.vermelho} />
      {p > 0.95 ? <circle cx={b.x} cy={b.y} r={u * 0.9} fill={COR.vermelho} /> : null}
    </g>
  ),
  // titulo de colagem: cada letra num pedaco de papel
  titulo: ({ f, W, linhas, tS, cx, y, seed, u }) => {
    const cores = [COR.ambar, COR.celeste, COR.rosa, COR.verde, COR.vermelho, COR.azul];
    const rr = rng(seed);
    const maxLen = Math.max(...linhas.map((l) => l.length));
    const cw = Math.min(tS * 0.78, (W * 0.9) / maxLen);
    let n = 0;
    return (
      <g>
        {linhas.map((l, li) => (
          <g key={li}>
            {l.split("").map((ch, ci) => {
              const k = n++;
              const x = cx + (ci - (l.length - 1) / 2) * cw;
              const yy = y + (li - (linhas.length - 1) / 2) * cw * 1.2;
              const rot = (rr() - 0.5) * 12;
              if (ch === " ") return null;
              const t = f - (3 + k * 1.3);
              if (t < 0) return null;
              const q = prog(t, 0, 6);
              const cor = cores[k % cores.length];
              return (
                <g key={ci} transform={`translate(${x} ${yy - (1 - q) * u * 8}) rotate(${rot})`} opacity={q} filter="url(#sombra)">
                  <path d={papel(cw * 0.95, cw * 1.08, seed + k, 0.02)} fill={cor} />
                  <text y={cw * 0.33} textAnchor="middle" fontFamily={FONT} fontSize={cw * 0.82} fill={cor === COR.celeste || cor === COR.ambar || cor === COR.rosa ? COR.tinta : "#fffaf0"}>{ch.toUpperCase()}</text>
                </g>
              );
            })}
          </g>
        ))}
      </g>
    );
  },
  decorNumero: ({ f, cx, cy, r, u }) => {
    const q = prog(f, 0, 9);
    const n = 18;
    const d = Array.from({ length: n * 2 }, (_, k) => { const a = (k / (n * 2)) * Math.PI * 2; const rr = k % 2 ? r * 0.8 : r * 0.9; return `${Math.cos(a) * rr},${Math.sin(a) * rr}`; }).join("L");
    return <g transform={`translate(${cx} ${cy}) scale(${q}) rotate(${f * 0.2})`} filter="url(#sombra)"><path d={`M${d}Z`} fill={COR.ambar} /><circle r={r * 0.7} fill={COR.rosa} opacity={0.0} /><circle r={u * 0.1} /></g>;
  },
  decorTitulo: ({ f, W, H, u }) => {
    const q = prog(f, 0, 12);
    return <g opacity={q} filter="url(#sombra)">{[0.12, 0.88].map((x, k) => <path key={k} d={`M${x * W - u * 4},${H * 0.62} l${u * 4},${-u * 14 - k * u * 4} l${u * 4},${u * 14 + k * u * 4}Z`} fill={k ? COR.azul : COR.verde} />)}</g>;
  },
};

export const recortePapel: EstiloDef = {
  id: "recorte-papel",
  nome: "Recorte de papel",
  Scene: criarScene(P),
  logo: "dark",
  tema: { font: FONT, peso: 400, texto: COR.tinta, acento: COR.vermelho, painelBg: COR.papel, painelTexto: COR.tinta, raio: 4, sombra: "0 8px 0 rgba(0,0,0,.18)", passo: 2 },
  ritmo: { base: 8, fator: 0.55, min: 8 },
  som: { cena: "chalk", item: "pop" },
  contador: true,
  legenda: { font: FONT, color: COR.tinta, accent: COR.vermelho, bg: COR.papel, border: `3px solid ${COR.tinta}`, radius: 4, size: 0.85 },
};
