import React from "react";
import { Easing } from "remotion";
import type { EstiloDef } from "../types";
import { prog, rng } from "../util";
import { criarScene, type Ctx, type Pincel } from "./fabrica";

// Blocos de montar: pecas de plastico com pinos, placa-base cheia de pinos, tudo encaixando em stop-motion (12 fps).
// Generico: nenhuma marca, nenhum boneco. Receita em references/catalogo-estilos.md.
const COR = { vermelho: "#E3000B", amarelo: "#FFD500", azul: "#0B5ED7", verde: "#1E9E4A", branco: "#F4F5F4", laranja: "#FF8A1F", preto: "#1a1a1a", base: "#1458b8" };
const FONT = "Inter, sans-serif";
const escurece = (hex: string, k: number) => {
  const n = parseInt(hex.slice(1), 16);
  const c = (v: number) => Math.max(0, Math.min(255, Math.round(v * k)));
  return `rgb(${c((n >> 16) & 255)},${c((n >> 8) & 255)},${c(n & 255)})`;
};
const claro = (cor: string) => cor === COR.amarelo || cor === COR.branco || cor === COR.laranja;

/** pino: cilindro curto com tampa clara */
const Pino: React.FC<{ x: number; y: number; r: number; cor: string }> = ({ x, y, r, cor }) => (
  <g>
    <rect x={x - r} y={y - r * 0.55} width={r * 2} height={r * 0.9} fill={escurece(cor, 0.82)} />
    <ellipse cx={x} cy={y + r * 0.35} rx={r} ry={r * 0.42} fill={escurece(cor, 0.82)} />
    <ellipse cx={x} cy={y - r * 0.55} rx={r} ry={r * 0.42} fill={cor} />
    <ellipse cx={x - r * 0.25} cy={y - r * 0.62} rx={r * 0.45} ry={r * 0.16} fill="#fff" opacity={0.45} />
  </g>
);

/** peca centrada em (0,0): corpo, faixa de sombra na base, brilho no topo, pinos */
export const Peca: React.FC<{ w: number; h: number; cor: string; u: number; pinos?: boolean }> = ({ w, h, cor, u, pinos = true }) => {
  const n = Math.max(1, Math.round(w / (u * 4.2)));
  const pr = Math.min(u * 1.15, (w / n) * 0.3);
  return (
    <g>
      {pinos ? Array.from({ length: n }, (_, k) => <Pino key={k} x={-w / 2 + (w / n) * (k + 0.5)} y={-h / 2} r={pr} cor={cor} />) : null}
      <rect x={-w / 2} y={-h / 2} width={w} height={h} rx={u * 0.5} fill={cor} />
      <rect x={-w / 2} y={h / 2 - h * 0.17} width={w} height={h * 0.17} rx={u * 0.4} fill={escurece(cor, 0.78)} />
      <rect x={-w / 2 + u * 0.4} y={-h / 2 + u * 0.3} width={w - u * 0.8} height={Math.max(2, u * 0.45)} rx={u * 0.2} fill="#fff" opacity={0.38} />
    </g>
  );
};

export const P: Pincel = {
  passo: 2.5,
  cores: [COR.vermelho, COR.amarelo, COR.verde, COR.azul, COR.laranja],
  texto: { font: FONT, peso: 900, fill: (c) => (claro(c) ? COR.preto : "#fff"), larg: 22 },
  defs: ({ u }) => (
    <pattern id="studs" width={u * 4.4} height={u * 4.4} patternUnits="userSpaceOnUse">
      <circle cx={u * 2.2} cy={u * 2.5} r={u * 1.35} fill="#0d4590" />
      <circle cx={u * 2.2} cy={u * 2.2} r={u * 1.35} fill="#2a78d6" />
      <circle cx={u * 1.8} cy={u * 1.8} r={u * 0.55} fill="#5aa0ec" opacity={0.7} />
    </pattern>
  ),
  fundo: ({ W, H, u }) => (
    <g>
      <rect width={W} height={H} fill={COR.base} />
      <rect width={W} height={H} fill="url(#studs)" />
      <rect width={W} height={H} fill="#000" opacity={0.1} />
    </g>
  ),
  card: ({ w, h, cor, u }) => (
    <g>
      <ellipse cx={u * 0.6} cy={h / 2 + u * 0.9} rx={w * 0.48} ry={u * 1.1} fill="#000" opacity={0.28} />
      <Peca w={w} h={h} cor={cor} u={u} />
    </g>
  ),
  // cai de cima, encaixa e comprime 2 frames
  entra: (t, { H }) => {
    const queda = 7.5;
    const q = Math.min(1, t / queda);
    const ty = -(1 - q * q) * H * 0.35;
    const aterrissa = t >= queda && t < queda + 5;
    return { tx: 0, ty, sx: aterrissa ? 1.05 : 1, sy: aterrissa ? 0.9 : 1, rot: 0, op: t < 0 ? 0 : 1 };
  },
  // ponte: fileira de pecas finas com pinos entre duas torres
  conector: ({ a, b, p, u }: Ctx & { a: { x: number; y: number }; b: { x: number; y: number }; p: number }) => {
    const ang = (Math.atan2(b.y - a.y, b.x - a.x) * 180) / Math.PI;
    const len = Math.hypot(b.x - a.x, b.y - a.y) * p;
    const n = Math.max(1, Math.floor(len / (u * 2.6)));
    return (
      <g transform={`translate(${a.x} ${a.y}) rotate(${ang})`}>
        {Array.from({ length: n }, (_, k) => <g key={k} transform={`translate(${k * u * 2.6 + u * 1.3} 0)`}><Peca w={u * 2.3} h={u * 1.5} cor={k === n - 1 ? COR.vermelho : COR.amarelo} u={u * 0.5} /></g>)}
        {p > 0.9 ? <path d={`M${len - u * 0.5},${-u * 1.6} L${len + u * 2.2},0 L${len - u * 0.5},${u * 1.6}Z`} fill={COR.vermelho} stroke={COR.preto} strokeWidth={u * 0.3} /> : null}
      </g>
    );
  },
  // parede de pecas montada de baixo pra cima atras do titulo
  decorTitulo: ({ f, W, H, u, cy, r, seed }) => {
    const rr = rng(seed);
    const cores = [COR.vermelho, COR.amarelo, COR.verde, COR.azul, COR.laranja, COR.branco];
    const linhas = 4;
    const bw = u * 8.4;
    const out: React.ReactNode[] = [];
    for (let l = 0; l < linhas; l++) {
      const y = H * 0.855 + l * u * 6.2;
      const off = (l % 2) * bw * 0.5;
      for (let k = -1; k < Math.ceil(W / bw) + 1; k++) {
        const t = f - (2 + l * 3 + (k % 3));
        if (t < 0) continue;
        const q = Math.min(1, t / 6);
        const cor = cores[Math.floor(rr() * cores.length)];
        out.push(<g key={`${l}-${k}`} transform={`translate(${k * bw + off + bw / 2} ${y - (1 - q * q) * H * 0.25})`}><Peca w={bw - u * 0.3} h={u * 5.6} cor={cor} u={u} /></g>);
      }
    }
    return <g opacity={0.95}>{out}</g>;
  },
  titulo: ({ f, W, H, u, linhas, tS, cx, y }) => (
    <g>
      {linhas.map((l, i) => {
        const t = f - (4 + i * 4);
        if (t < 0) return null;
        const q = Math.min(1, t / 7.5);
        const w = Math.min(W * 0.92, l.length * tS * 0.6 + u * 8);
        const h = tS * 1.12;
        const cor = [COR.vermelho, COR.amarelo, COR.verde, COR.azul][i % 4];
        const aterra = t >= 7.5 && t < 12.5;
        return (
          <g key={i} transform={`translate(${cx} ${y + (i - (linhas.length - 1) / 2) * h * 1.12 - (1 - q * q) * H * 0.35}) scale(${aterra ? 1.05 : 1} ${aterra ? 0.9 : 1})`}>
            <ellipse cx={u * 0.6} cy={h / 2 + u * 0.9} rx={w * 0.48} ry={u * 1.1} fill="#000" opacity={0.28} />
            <Peca w={w} h={h} cor={cor} u={u} />
            <text x={0} y={tS * 0.35} fontFamily={FONT} fontWeight={900} fontSize={tS} textAnchor="middle" fill={claro(cor) ? COR.preto : "#fff"}>{l}</text>
          </g>
        );
      })}
    </g>
  ),
  decorNumero: ({ f, cx, cy, r, u }) => {
    const q = Math.min(1, Math.max(0, f - 1) / 7);
    return (
      <g transform={`translate(${cx} ${cy - (1 - q * q) * r})`}>
        <ellipse cx={0} cy={r * 0.62} rx={r * 0.85} ry={u * 1.4} fill="#000" opacity={0.28} />
        <Peca w={r * 1.7} h={r * 1.15} cor={COR.amarelo} u={u * 1.7} />
      </g>
    );
  },
  selo: ({ f, cx, cy, u }) => {
    const t = f - 24;
    if (t < 0) return null;
    const q = Math.min(1, t / 6);
    return <g transform={`translate(${cx} ${cy - (1 - q * q) * u * 20})`}><Peca w={u * 14} h={u * 5.5} cor={COR.vermelho} u={u} /></g>;
  },
};

export const blocos: EstiloDef = {
  id: "blocos",
  nome: "Blocos de montar",
  Scene: criarScene(P),
  logo: "dark",
  tema: { font: FONT, peso: 900, texto: "#fff", acento: COR.amarelo, painelBg: COR.amarelo, painelTexto: COR.preto, borda: `5px solid ${COR.preto}`, raio: 8, sombra: `0 8px 0 ${escurece(COR.amarelo, 0.75)}`, passo: 2 },
  ritmo: { base: 8, fator: 0.55, min: 8 },
  som: { cena: "pop", item: "tick" },
  contador: true,
  legenda: { font: FONT, color: COR.preto, accent: COR.vermelho, bg: COR.amarelo, border: `4px solid ${COR.preto}`, radius: 8, size: 0.95 },
};
void Easing; void prog;
