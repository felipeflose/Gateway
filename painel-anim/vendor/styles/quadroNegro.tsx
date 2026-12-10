import React from "react";
import { Easing } from "remotion";
import type { EstiloDef, SceneProps } from "../types";
import { edge, flowLayout, hash, outro, prog, quebra, rng, safe, stripMarks, tempoItens } from "../util";

const RITMO = { base: 14, fator: 0.6, min: 10 };

// Quadro-negro: giz sobre lousa verde, moldura de madeira, tudo "sendo desenhado".
const LOUSA = "#2c4637";
const GIZ = "#f4f1e8";
const GIZ_AMARELO = "#ffd36b"; // ambar de acento em giz
const FONT = "Caveat, cursive";

/** retangulo tremido de giz */
const roughRect = (x: number, y: number, w: number, h: number, seed: number) => {
  const r = rng(seed);
  const j = () => (r() - 0.5) * Math.min(w, h) * 0.06;
  const pts = [
    [x + j(), y + j()],
    [x + w + j(), y + j()],
    [x + w + j(), y + h + j()],
    [x + j(), y + h + j()],
    [x + j() + w * 0.04, y + j()],
  ];
  return "M" + pts.map((p) => p.join(",")).join(" L");
};

const roughLine = (x1: number, y1: number, x2: number, y2: number, seed: number) => {
  const r = rng(seed);
  const mx = (x1 + x2) / 2 + (r() - 0.5) * 18;
  const my = (y1 + y2) / 2 + (r() - 0.5) * 18;
  return `M${x1},${y1} Q${mx},${my} ${x2},${y2}`;
};

const arrowHead = (x1: number, y1: number, x2: number, y2: number, s: number) => {
  const a = Math.atan2(y2 - y1, x2 - x1);
  const p = (d: number) => `${x2 - s * Math.cos(a + d)},${y2 - s * Math.sin(a + d)}`;
  return `M${p(0.5)} L${x2},${y2} L${p(-0.5)}`;
};

const Draw: React.FC<{ d: string; p: number; color?: string; w?: number }> = ({ d, p, color = GIZ, w = 5 }) => (
  <path
    d={d}
    pathLength={1}
    strokeDasharray={1}
    strokeDashoffset={1 - p}
    fill="none"
    stroke={color}
    strokeWidth={w}
    strokeLinecap="round"
    strokeLinejoin="round"
    filter="url(#giz)"
  />
);

/** texto escrito da esquerda pra direita */
const Escrita: React.FC<{
  x: number; y: number; size: number; p: number; children: string; color?: string; anchor?: "middle" | "start"; weight?: number; id: string;
}> = ({ x, y, size, p, children, color = GIZ, anchor = "middle", weight = 700, id }) => {
  const wEst = size * 0.48 * children.length;
  const x0 = anchor === "middle" ? x - wEst / 2 : x;
  return (
    <g>
      <clipPath id={id}>
        <rect x={x0 - size} y={y - size * 1.2} width={(wEst + size * 2) * p} height={size * 1.8} />
      </clipPath>
      <text
        x={x} y={y} fontFamily={FONT} fontWeight={weight} fontSize={size} fill={color}
        textAnchor={anchor} clipPath={`url(#${id})`} filter="url(#giz)"
      >
        {children}
      </text>
    </g>
  );
};

const Scene: React.FC<SceneProps> = ({ cena, frame, dur, W, H, legenda }) => {
  const { u, top, bottom } = safe(W, H, legenda);
  const seed = hash(cena.id);
  const fade = outro(frame, dur);
  const vertical = H > W * 1.1;
  const tSize = u * (vertical ? 11.5 : 9);
  const body: React.ReactNode[] = [];

  if (cena.tipo === "titulo") {
    const p1 = prog(frame, 4, 28, Easing.linear);
    const p2 = prog(frame, 30, 22, Easing.linear);
    const y = H * 0.42;
    // titulo longo quebra em 2 linhas e encolhe pra caber na lousa
    const lt = quebra(stripMarks(cena.titulo), vertical ? 13 : 30);
    const maior = Math.max(...lt.map((l) => l.length));
    const sz = Math.min(tSize * 1.5, (W * 0.8) / (0.43 * Math.max(6, maior)));
    const yFim = y + (lt.length - 1) * sz * 1.05;
    lt.forEach((l, i) =>
      body.push(<Escrita key={`t${i}`} id={`t-${cena.id}-${i}`} x={W / 2} y={y + i * sz * 1.05} size={sz} p={prog(frame, 4 + i * 14, 22, Easing.linear)}>{l}</Escrita>),
    );
    body.push(<Draw key="u" d={roughLine(W * 0.2, yFim + sz * 0.3, W * 0.8, yFim + sz * 0.26, seed)} p={prog(frame, 26, 14)} color={GIZ_AMARELO} w={u * 0.8} />);
    if (cena.subtitulo) {
      const st = stripMarks(cena.subtitulo);
      const ss = Math.min(tSize * 0.72, (W * 0.8) / (0.43 * Math.max(6, st.length)));
      body.push(<Escrita key="s" id={`s-${cena.id}`} x={W / 2} y={yFim + sz * 0.3 + ss * 1.6} size={ss} p={p2} weight={400}>{st}</Escrita>);
    }
    void p1;
  }

  if (cena.tipo === "fluxo" || cena.tipo === "lista") {
    const itens = (cena.tipo === "fluxo" ? cena.nos : cena.itens) ?? [];
    const pT = prog(frame, 2, 18, Easing.linear);
    body.push(<Escrita key="t" id={`t-${cena.id}`} x={W / 2} y={top + tSize * 0.9} size={tSize} p={pT}>{stripMarks(cena.titulo)}</Escrita>);
    const pts = flowLayout(itens.length, W, H, top + tSize * 1.6, bottom);
    const ts = tempoItens(itens.length, dur, RITMO);
    const xL = W * (vertical ? 0.16 : 0.22);
    const maiorItem = Math.max(1, ...itens.map((it) => stripMarks(it).length));
    const fzLista = Math.min(u * (vertical ? 8.6 : 6.5), (W - xL - u * 9 - W * 0.08) / (0.48 * maiorItem));
    itens.forEach((label, i) => {
      const s = ts[i];
      const b = pts[i];
      if (cena.tipo === "fluxo") {
        body.push(<Draw key={`r${i}`} d={roughRect(b.x - b.w / 2, b.y - b.h / 2, b.w, b.h, seed + i)} p={prog(frame, s, 14)} w={u * 0.55} />);
        const ls = quebra(stripMarks(label), vertical ? 22 : 10);
        const longest = Math.max(...ls.map((l) => l.length));
        const fz = Math.min((b.h * 0.5) / ls.length * 1.3, u * 8, (b.w / Math.max(4, longest)) * 1.9);
        ls.forEach((l, k) =>
          body.push(<Escrita key={`l${i}-${k}`} id={`l-${cena.id}-${i}-${k}`} x={b.x} y={b.y + fz * 0.32 + (k - (ls.length - 1) / 2) * fz * 1.05} size={fz} p={prog(frame, s + 8 + k * 6, 12, Easing.linear)}>{l}</Escrita>),
        );
        if (i > 0) {
          const a = edge(pts[i - 1], b, u);
          const c = edge(b, pts[i - 1], u);
          const pa = prog(frame, s - 4, 10);
          body.push(<Draw key={`a${i}`} d={roughLine(a.x, a.y, c.x, c.y, seed + 40 + i)} p={pa} color={GIZ_AMARELO} w={u * 0.5} />);
          body.push(<Draw key={`h${i}`} d={arrowHead(a.x, a.y, c.x, c.y, u * 2.4)} p={prog(frame, s + 4, 4)} color={GIZ_AMARELO} w={u * 0.5} />);
        }
      } else {
        const x = xL;
        const y = b.y;
        const cs = u * 3;
        body.push(<Draw key={`c${i}`} d={`M${x - cs},${y - cs * 0.1} L${x - cs * 0.3},${y + cs * 0.6} L${x + cs},${y - cs}`} p={prog(frame, s, 8)} color={GIZ_AMARELO} w={u * 0.7} />);
        body.push(<Escrita key={`l${i}`} id={`l-${cena.id}-${i}`} x={x + cs * 2} y={y + u * 2} size={fzLista} p={prog(frame, s + 6, 16, Easing.linear)} anchor="start" weight={400}>{stripMarks(label)}</Escrita>);
      }
    });
  }

  if (cena.tipo === "numero") {
    const cy = H * 0.44;
    const big = u * (vertical ? 30 : 26);
    body.push(<Escrita key="v" id={`v-${cena.id}`} x={W / 2} y={cy + big * 0.32} size={big} p={prog(frame, 4, 22, Easing.linear)} color={GIZ_AMARELO}>{stripMarks(cena.valor)}</Escrita>);
    const r = rng(seed);
    const rx = big * 0.5 * Math.max(2, (cena.valor ?? "").length) * 0.55 + u * 6;
    const ry = big * 0.62;
    let d = "";
    for (let k = 0; k <= 40; k++) {
      const a = (k / 36) * Math.PI * 2 - 0.6;
      const j = 1 + (r() - 0.5) * 0.05;
      d += `${k ? "L" : "M"}${W / 2 + Math.cos(a) * rx * j},${cy + Math.sin(a) * ry * j}`;
    }
    body.push(<Draw key="c" d={d} p={prog(frame, 22, 18)} w={u * 0.6} />);
    body.push(<Escrita key="r" id={`r-${cena.id}`} x={W / 2} y={cy + ry + tSize * 1.1} size={tSize * 0.75} p={prog(frame, 34, 18, Easing.linear)} weight={400}>{stripMarks(cena.rotulo)}</Escrita>);
  }

  if (cena.tipo === "encerramento") {
    const y = H * 0.42;
    const linhas = wrap(stripMarks(cena.frase), vertical ? 18 : 30);
    linhas.forEach((l, i) =>
      body.push(<Escrita key={`f${i}`} id={`f-${cena.id}-${i}`} x={W / 2} y={y + i * tSize * 1.1} size={tSize} p={prog(frame, 4 + i * 16, 18, Easing.linear)}>{l}</Escrita>),
    );
    const yA = y + linhas.length * tSize * 1.1 + tSize * 0.6;
    if (cena.assinatura) {
      body.push(<Draw key="b" d={roughRect(W * 0.14, yA - tSize * 0.7, W * 0.72, tSize * 1.1, seed)} p={prog(frame, 30, 16)} color={GIZ_AMARELO} w={u * 0.45} />);
      body.push(<Escrita key="a" id={`a-${cena.id}`} x={W / 2} y={yA} size={tSize * 0.55} p={prog(frame, 40, 20, Easing.linear)} color={GIZ_AMARELO} weight={700}>{cena.assinatura}</Escrita>);
    } else {
      // sem assinatura: sublinhado duplo de giz fecha a frase
      const yU = yA - tSize * 0.75;
      body.push(<Draw key="b1" d={roughLine(W * 0.24, yU, W * 0.76, yU - u * 0.4, seed)} p={prog(frame, 30, 14)} color={GIZ_AMARELO} w={u * 0.7} />);
      body.push(<Draw key="b2" d={roughLine(W * 0.3, yU + u * 2.2, W * 0.7, yU + u * 1.9, seed + 5)} p={prog(frame, 38, 12)} color={GIZ_AMARELO} w={u * 0.5} />);
    }
  }

  // po de giz caindo
  const r = rng(seed + 7);
  const po = Array.from({ length: 26 }, (_, i) => {
    const x = r() * W;
    const y0 = r() * H;
    const y = (y0 + frame * (0.4 + r())) % H;
    return <circle key={i} cx={x} cy={y} r={r() * u * 0.25 + 0.5} fill={GIZ} opacity={0.08 + r() * 0.12} />;
  });

  const frameW = u * 2.4;
  return (
    <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute", inset: 0 }}>
      <defs>
        <filter id="giz" filterUnits="userSpaceOnUse" x={0} y={0} width={W} height={H}>
          <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves={2} seed={3} result="n" />
          <feDisplacementMap in="SourceGraphic" in2="n" scale={2.4} result="d" />
          <feColorMatrix in="n" type="matrix" values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 -1.6 1.3" result="g" />
          <feComposite in="d" in2="g" operator="in" />
        </filter>
        <filter id="manchas">
          <feTurbulence type="fractalNoise" baseFrequency="0.006" numOctaves={3} seed={9} />
          <feColorMatrix type="matrix" values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 0.09 0" />
        </filter>
        <radialGradient id="vinheta" cx="50%" cy="45%" r="75%">
          <stop offset="60%" stopColor="#000" stopOpacity={0} />
          <stop offset="100%" stopColor="#000" stopOpacity={0.55} />
        </radialGradient>
        <linearGradient id="madeira" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#8a5a33" />
          <stop offset="50%" stopColor="#6b4325" />
          <stop offset="100%" stopColor="#8f6038" />
        </linearGradient>
      </defs>
      <rect width={W} height={H} fill="url(#madeira)" />
      <rect x={frameW} y={frameW} width={W - frameW * 2} height={H - frameW * 2} fill={LOUSA} />
      <rect x={frameW} y={frameW} width={W - frameW * 2} height={H - frameW * 2} filter="url(#manchas)" />
      <rect x={frameW} y={frameW} width={W - frameW * 2} height={H - frameW * 2} fill="url(#vinheta)" />
      <g opacity={fade}>{body}</g>
      {po}
      {/* bandeja de giz */}
      <rect x={W * 0.1} y={H - frameW * 1.6} width={W * 0.8} height={frameW * 0.7} fill="#5a381f" />
      <rect x={W * 0.62} y={H - frameW * 2.05} width={u * 5} height={u * 0.9} rx={u * 0.4} fill={GIZ} opacity={0.9} />
      <rect x={W * 0.7} y={H - frameW * 2.05} width={u * 3.5} height={u * 0.9} rx={u * 0.4} fill={GIZ_AMARELO} opacity={0.9} />
    </svg>
  );
};

export const wrap = (t: string, max: number) => {
  const out: string[] = [];
  let cur = "";
  t.split(/\s+/).forEach((w) => {
    if ((cur + " " + w).trim().length > max && cur) {
      out.push(cur);
      cur = w;
    } else cur = (cur + " " + w).trim();
  });
  if (cur) out.push(cur);
  return out;
};

export const quadroNegro: EstiloDef = {
  id: "quadro-negro",
  nome: "Quadro-negro",
  Scene,
  logo: "dark",
  tema: { font: FONT, peso: 700, texto: GIZ, acento: GIZ_AMARELO, painelBg: "rgba(16,28,21,0.55)", painelTexto: GIZ, borda: `3px dashed rgba(244,241,232,0.7)`, raio: 10, escala: 1.25 },
  ritmo: RITMO,
  som: { cena: "chalk", item: "chalk" },
  legenda: { font: FONT, color: GIZ, accent: GIZ_AMARELO, bg: "rgba(20,32,25,0.72)", radius: 10, size: 1.25 },
};
