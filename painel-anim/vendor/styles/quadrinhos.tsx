import React from "react";
import { Easing, spring } from "remotion";
import type { EstiloDef, SceneProps } from "../types";
import { edge, flowLayout, hash, outro, prog, quebra, rng, safe, stripMarks, tempoItens } from "../util";

const RITMO = { base: 8, fator: 0.55, min: 8 };
import { wrap } from "./quadroNegro";

// Quadrinhos: retícula Ben-Day, contorno preto grosso, onomatopeias, quadros
// inclinados e entradas com "soco" (overshoot).
const FONT = "Bangers, Impact, sans-serif";
const C = { preto: "#111", branco: "#fff", amarelo: "#FFD23F", ambar: "#FFA400", vermelho: "#E63946", azul: "#1D6FD8", ciano: "#8ED1FC" };
const ONOMATOPEIAS = ["POW!", "ZOOM!", "BAM!", "WHOOSH!", "KAPOW!"];

const starburst = (cx: number, cy: number, r: number, n: number, seed: number) => {
  const rr = rng(seed);
  let d = "";
  for (let i = 0; i < n * 2; i++) {
    const a = (i / (n * 2)) * Math.PI * 2;
    const k = i % 2 === 0 ? 1 + (rr() - 0.5) * 0.25 : 0.62;
    d += `${i ? "L" : "M"}${cx + Math.cos(a) * r * k * 1.25},${cy + Math.sin(a) * r * k}`;
  }
  return d + "Z";
};

const Balao: React.FC<{ x: number; y: number; s: number; children: string; c?: string; rot?: number; sc?: number }> = ({ x, y, s, children, c = C.branco, rot = -4, sc = 1 }) => (
  <g transform={`translate(${x} ${y}) rotate(${rot}) scale(${sc})`}>
    <text x={0} y={0} fontFamily={FONT} fontSize={s} textAnchor="middle" fill={C.preto} stroke={C.preto} strokeWidth={s * 0.16} strokeLinejoin="round" transform={`translate(${s * 0.06} ${s * 0.08})`}>{children}</text>
    <text x={0} y={0} fontFamily={FONT} fontSize={s} textAnchor="middle" fill={c} stroke={C.preto} strokeWidth={s * 0.07} strokeLinejoin="round" paintOrder="stroke">{children}</text>
  </g>
);

const Scene: React.FC<SceneProps> = ({ cena, frame, dur, W, H, legenda }) => {
  const { u, top, bottom } = safe(W, H, legenda);
  const seed = hash(cena.id);
  const fade = outro(frame, dur, 6);
  const vertical = H > W * 1.1;
  const cx = W / 2;
  const pop = (start: number) => spring({ frame: frame - start, fps: 30, config: { damping: 9, stiffness: 180, mass: 0.6 } });
  const body: React.ReactNode[] = [];
  const tS = u * (vertical ? 11 : 9);

  if (cena.tipo === "titulo") {
    const y = H * 0.43;
    const p = pop(2);
    body.push(<path key="sb" d={starburst(cx, y - tS * 0.3, Math.min(W, H) * 0.38 * p, 14, seed)} fill={C.amarelo} stroke={C.preto} strokeWidth={u * 0.9} strokeLinejoin="round" />);
    const linhas = wrap(stripMarks(cena.titulo), vertical ? 12 : 22);
    linhas.forEach((l, i) => body.push(<Balao key={`t${i}`} x={cx} y={y + (i - (linhas.length - 1) / 2) * tS * 0.95} s={tS} c={C.vermelho} sc={pop(6 + i * 3)}>{l.toUpperCase()}</Balao>));
    if (cena.subtitulo) {
      const ps = prog(frame, 18, 10);
      const by = y + Math.min(W, H) * 0.38 + u * 4;
      body.push(
        <g key="cx" opacity={ps}>
          <rect x={W * 0.12} y={by} width={W * 0.76} height={tS * 0.75} fill={C.amarelo} stroke={C.preto} strokeWidth={u * 0.6} />
          <text x={cx} y={by + tS * 0.52} fontFamily={FONT} fontSize={tS * 0.45} textAnchor="middle" fill={C.preto}>{stripMarks(cena.subtitulo).toUpperCase()}</text>
        </g>,
      );
    }
  }

  if (cena.tipo === "fluxo" || cena.tipo === "lista") {
    const itens = (cena.tipo === "fluxo" ? cena.nos : cena.itens) ?? [];
    // caixa de narrador no topo
    const p0 = prog(frame, 0, 8);
    body.push(
      <g key="nar" transform={`translate(0 ${(1 - p0) * -40})`} opacity={p0}>
        <rect x={W * 0.08} y={top} width={W * 0.84} height={tS * 0.9} fill={C.amarelo} stroke={C.preto} strokeWidth={u * 0.7} transform={`rotate(-1.5 ${cx} ${top})`} />
        <text x={cx} y={top + tS * 0.64} fontFamily={FONT} fontSize={tS * 0.55} textAnchor="middle" fill={C.preto}>{stripMarks(cena.titulo).toUpperCase()}</text>
      </g>,
    );
    const pts = flowLayout(itens.length, W, H, top + tS * 1.5, bottom);
    const ts = tempoItens(itens.length, dur, RITMO);
    itens.forEach((label, i) => {
      const b = pts[i];
      const s = ts[i];
      const p = pop(s);
      const rot = (i % 2 ? 2 : -2) * (cena.tipo === "fluxo" ? 1 : 0.5);
      const cores = [C.ciano, C.branco, "#FFB4A2", C.amarelo, "#B5E48C"];
      const bw = cena.tipo === "lista" ? W * 0.8 : b.w;
      const bx = cena.tipo === "lista" ? cx : b.x;
      body.push(
        <g key={`q${i}`} transform={`translate(${bx} ${b.y}) rotate(${rot}) scale(${p})`}>
          <rect x={-bw / 2 + u} y={-b.h / 2 + u} width={bw} height={b.h} fill={C.preto} />
          <rect x={-bw / 2} y={-b.h / 2} width={bw} height={b.h} fill={cores[i % cores.length]} stroke={C.preto} strokeWidth={u * 0.8} />
          <rect x={-bw / 2} y={-b.h / 2} width={bw} height={b.h} fill="url(#dots)" opacity={0.35} />
          {(() => {
            const ls = quebra(stripMarks(label).toUpperCase(), cena.tipo === "lista" || vertical ? 24 : 10);
            const longest = Math.max(...ls.map((l) => l.length));
            const fz = Math.min((b.h * 0.5) / ls.length * 1.25, (bw / Math.max(4, longest)) * 1.7);
            return ls.map((l, k) => (
              <text key={k} x={0} y={fz * 0.35 + (k - (ls.length - 1) / 2) * fz * 1.0} fontFamily={FONT} fontSize={fz} textAnchor="middle" fill={C.preto}>{l}</text>
            ));
          })()}
        </g>,
      );
      if (cena.tipo === "fluxo" && i > 0) {
        const a = edge(pts[i - 1], b, u * 1.2);
        const c = edge(b, pts[i - 1], u * 1.2);
        const pa = prog(frame, s - 4, 6, Easing.out(Easing.back(2)));
        const ex = a.x + (c.x - a.x) * pa;
        const ey = a.y + (c.y - a.y) * pa;
        const ang = (Math.atan2(c.y - a.y, c.x - a.x) * 180) / Math.PI;
        body.push(
          <g key={`a${i}`}>
            <line x1={a.x} y1={a.y} x2={ex} y2={ey} stroke={C.preto} strokeWidth={u * 2.2} strokeLinecap="round" />
            <line x1={a.x} y1={a.y} x2={ex} y2={ey} stroke={C.vermelho} strokeWidth={u * 1.1} strokeLinecap="round" />
            <path d={`M0,${-u * 2.4} L${u * 3.2},0 L0,${u * 2.4}Z`} transform={`translate(${ex} ${ey}) rotate(${ang})`} fill={C.vermelho} stroke={C.preto} strokeWidth={u * 0.5} opacity={pa > 0.05 ? 1 : 0} />
          </g>,
        );
      }
    });
    // onomatopeia
    const so = (ts[ts.length - 1] ?? 8) + 10;
    if (frame > so) {
      const last = pts[pts.length - 1];
      const oy = vertical ? last.y - last.h * 0.55 : top + tS * 1.9;
      body.push(<Balao key="ono" x={vertical ? W * 0.17 : W * 0.86} y={oy} s={tS * 0.8} c={C.amarelo} rot={-12} sc={pop(so)}>{ONOMATOPEIAS[seed % ONOMATOPEIAS.length]}</Balao>);
    }
  }

  if (cena.tipo === "numero") {
    const y = H * 0.45;
    const p = pop(2);
    body.push(<path key="sb" d={starburst(cx, y, Math.min(W, H) * 0.42 * p, 16, seed)} fill={C.vermelho} stroke={C.preto} strokeWidth={u * 1} strokeLinejoin="round" />);
    body.push(<path key="sb2" d={starburst(cx, y, Math.min(W, H) * 0.3 * p, 12, seed + 1)} fill={C.amarelo} stroke={C.preto} strokeWidth={u * 0.7} strokeLinejoin="round" />);
    body.push(<Balao key="v" x={cx} y={y + tS * 0.55} s={tS * 1.7} c={C.branco} rot={-6} sc={pop(6)}>{stripMarks(cena.valor)}</Balao>);
    const pr = prog(frame, 16, 8);
    const by = y + Math.min(W, H) * 0.44;
    body.push(
      <g key="r" opacity={pr} transform={`translate(0 ${(1 - pr) * 30})`}>
        <rect x={W * 0.1} y={by} width={W * 0.8} height={tS * 0.9} fill={C.branco} stroke={C.preto} strokeWidth={u * 0.7} />
        <text x={cx} y={by + tS * 0.63} fontFamily={FONT} fontSize={tS * 0.55} textAnchor="middle" fill={C.preto}>{stripMarks(cena.rotulo).toUpperCase()}</text>
      </g>,
    );
  }

  if (cena.tipo === "encerramento") {
    const linhas = wrap(stripMarks(cena.frase), vertical ? 16 : 28);
    const y = H * 0.36;
    // balao de fala
    const bh = linhas.length * tS * 0.8 + tS * 0.8;
    const p = pop(2);
    body.push(
      <g key="bal" transform={`translate(${cx} ${y + bh / 2}) scale(${p})`}>
        <ellipse cx={0} cy={0} rx={W * 0.42} ry={bh * 0.75} fill={C.branco} stroke={C.preto} strokeWidth={u * 0.9} />
        <path d={`M${-W * 0.1},${bh * 0.6} L${-W * 0.2},${bh * 1.15} L${W * 0.02},${bh * 0.7}`} fill={C.branco} stroke={C.preto} strokeWidth={u * 0.9} strokeLinejoin="round" />
        {linhas.map((l, i) => (
          <text key={i} x={0} y={(i - (linhas.length - 1) / 2) * tS * 0.8 + tS * 0.25} fontFamily={FONT} fontSize={tS * 0.7} textAnchor="middle" fill={C.preto}>{l.toUpperCase()}</text>
        ))}
      </g>,
    );
    const pa = prog(frame, 22, 10);
    if (cena.assinatura) body.push(
      <g key="a" opacity={pa}>
        <rect x={W * 0.1} y={y + bh * 1.7} width={W * 0.8} height={tS * 0.8} fill={C.amarelo} stroke={C.preto} strokeWidth={u * 0.6} />
        <text x={cx} y={y + bh * 1.7 + tS * 0.56} fontFamily={FONT} fontSize={tS * 0.42} textAnchor="middle" fill={C.preto}>{cena.assinatura}</text>
      </g>,
    );
  }

  // linhas de acao (speed lines) no fundo
  const rr = rng(seed + 3);
  const speed = Array.from({ length: 22 }, (_, i) => {
    const a = rr() * Math.PI * 2;
    const r1 = Math.max(W, H) * (0.35 + rr() * 0.1);
    const r2 = Math.max(W, H) * 0.9;
    return <line key={i} x1={cx + Math.cos(a) * r1} y1={H / 2 + Math.sin(a) * r1} x2={cx + Math.cos(a) * r2} y2={H / 2 + Math.sin(a) * r2} stroke={C.preto} strokeWidth={u * (0.3 + rr() * 0.6)} opacity={0.18} />;
  });
  const shake = frame < 6 ? Math.sin(frame * 3) * u * 0.6 : 0;

  return (
    <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute", inset: 0 }}>
      <defs>
        <pattern id="dots" width={u * 1.6} height={u * 1.6} patternUnits="userSpaceOnUse" patternTransform="rotate(20)">
          <circle cx={u * 0.8} cy={u * 0.8} r={u * 0.42} fill={C.preto} />
        </pattern>
        <pattern id="dotsBg" width={u * 2.2} height={u * 2.2} patternUnits="userSpaceOnUse" patternTransform="rotate(15)">
          <circle cx={u * 1.1} cy={u * 1.1} r={u * 0.5} fill={C.ambar} />
        </pattern>
      </defs>
      <rect width={W} height={H} fill={C.ciano} />
      <rect width={W} height={H} fill="url(#dotsBg)" opacity={0.45} />
      {speed}
      <g opacity={fade} transform={`translate(${shake} 0)`}>{body}</g>
      {/* moldura de quadro */}
      <rect x={u * 1.2} y={u * 1.2} width={W - u * 2.4} height={H - u * 2.4} fill="none" stroke={C.preto} strokeWidth={u * 1.2} />
    </svg>
  );
};

export const quadrinhos: EstiloDef = {
  id: "quadrinhos",
  nome: "Quadrinhos",
  Scene,
  logo: "light",
  tema: { font: FONT, upper: true, escala: 1.12, texto: C.preto, acento: C.vermelho, painelBg: C.branco, painelTexto: C.preto, borda: `7px solid ${C.preto}`, raio: 0, sombra: `10px 10px 0 ${C.preto}` },
  ritmo: RITMO,
  som: { cena: "impact", item: "pop" },
  contador: true,
  legenda: { font: FONT, color: "#111", accent: "#E63946", bg: "#fff", border: "4px solid #111", radius: 0, upper: true, size: 1.05 },
};
