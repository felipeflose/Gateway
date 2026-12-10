import React from "react";
import { Easing, interpolate } from "remotion";
import type { EstiloDef, SceneProps } from "../types";
import { edge, flowLayout, hash, outro, prog, rng, safe, stripMarks, tempoItens } from "../util";

const RITMO = { base: 10, fator: 0.55, min: 8 };
import { wrap } from "./quadroNegro";

// Wireframe brilhante: traco fino luminoso sobre preto, circulos de construcao,
// cone de luz ambar e pontos de luz percorrendo as conexoes.
const FUNDO = "#030305";
const LINHA = "#f5f2ea";
const AMBAR = "#FFA400";
const AMBAR_CLARO = "#FFC04D";
const FONT = "Inter, sans-serif";

const Line: React.FC<{ d: string; p: number; c?: string; w?: number; glow?: boolean }> = ({ d, p, c = LINHA, w = 1.6, glow = true }) => (
  <path d={d} pathLength={1} strokeDasharray={1} strokeDashoffset={1 - p} fill="none" stroke={c} strokeWidth={w} strokeLinecap="round" filter={glow ? "url(#glow)" : undefined} />
);

const Txt: React.FC<{ x: number; y: number; s: number; p: number; children?: string; c?: string; w?: number; ls?: number; up?: boolean }> = ({
  x, y, s, p, children = "", c = LINHA, w = 300, ls = 0.18, up = true,
}) => (
  <text
    x={x} y={y + (1 - p) * s * 0.4} fontFamily={FONT} fontWeight={w} fontSize={s} fill={c} textAnchor="middle"
    letterSpacing={s * ls} opacity={p} filter="url(#glowSoft)"
  >
    {up ? children.toUpperCase() : children}
  </text>
);

const circlePath = (cx: number, cy: number, r: number) => `M${cx + r},${cy} A${r},${r} 0 1,1 ${cx - r},${cy} A${r},${r} 0 1,1 ${cx + r},${cy}`;

const Scene: React.FC<SceneProps> = ({ cena, frame, dur, W, H, legenda }) => {
  const { u, top, bottom } = safe(W, H, legenda);
  const seed = hash(cena.id);
  const fade = outro(frame, dur);
  const vertical = H > W * 1.1;
  const tS = u * (vertical ? 5.9 : 4.4);
  const body: React.ReactNode[] = [];
  const rot = frame * 0.15;

  // circulos de construcao de fundo
  const cx = W / 2;
  const cy = H * 0.46;
  const R = Math.min(W, H) * 0.42;
  const bg = (
    <g opacity={0.22 * prog(frame, 0, 20)} transform={`rotate(${rot} ${cx} ${cy})`}>
      {[1, 0.72, 0.46].map((k, i) => (
        <path key={i} d={circlePath(cx, cy, R * k)} fill="none" stroke={LINHA} strokeWidth={0.8} strokeDasharray={i === 1 ? "4 10" : undefined} />
      ))}
      <line x1={cx - R} y1={cy} x2={cx + R} y2={cy} stroke={LINHA} strokeWidth={0.6} />
      <line x1={cx} y1={cy - R} x2={cx} y2={cy + R} stroke={LINHA} strokeWidth={0.6} />
      {Array.from({ length: 12 }, (_, i) => {
        const a = (i / 12) * Math.PI * 2;
        return <circle key={i} cx={cx + Math.cos(a) * R} cy={cy + Math.sin(a) * R} r={2.2} fill={LINHA} />;
      })}
    </g>
  );

  // cone de luz (desenho que brilha)
  const luz = interpolate(frame, [0, 24], [0, 1], { extrapolateRight: "clamp" });
  const cone = (
    <polygon
      points={`${W * 0.44},0 ${W * 0.56},0 ${W * 0.86},${H * 0.75} ${W * 0.14},${H * 0.75}`}
      fill="url(#cone)" opacity={0.55 * luz}
    />
  );

  if (cena.tipo === "titulo") {
    const p = prog(frame, 6, 30);
    const y = H * 0.44;
    // forma-heroi: losango de construcao desenhado
    const s = Math.min(W, H) * 0.16;
    const d = `M${cx},${y - s * 2.4} L${cx + s},${y - s * 1.4} L${cx},${y - s * 0.4} L${cx - s},${y - s * 1.4} Z M${cx},${y - s * 2.4} L${cx},${y - s * 0.4} M${cx - s},${y - s * 1.4} L${cx + s},${y - s * 1.4}`;
    body.push(<Line key="h" d={d} p={prog(frame, 0, 34, Easing.inOut(Easing.cubic))} c={AMBAR_CLARO} w={2} />);
    body.push(<Txt key="t" x={cx} y={y + tS * 0.8} s={tS * 1.2} p={p} w={200}>{stripMarks(cena.titulo)}</Txt>);
    if (cena.subtitulo) body.push(<Txt key="s" x={cx} y={y + tS * 2.2} s={tS * 0.5} p={prog(frame, 24, 20)} c={AMBAR_CLARO} w={400} ls={0.35}>{stripMarks(cena.subtitulo)}</Txt>);
  }

  if (cena.tipo === "fluxo" || cena.tipo === "lista") {
    const itens = (cena.tipo === "fluxo" ? cena.nos : cena.itens) ?? [];
    body.push(<Txt key="t" x={cx} y={top + tS} s={tS * 0.95} p={prog(frame, 0, 18)} w={300}>{stripMarks(cena.titulo)}</Txt>);
    const pts = flowLayout(itens.length, W, H, top + tS * 1.8, bottom);
    const ts = tempoItens(itens.length, dur, RITMO);
    itens.forEach((label, i) => {
      const b = pts[i];
      const s = ts[i];
      const r = Math.min(b.h, b.w) * 0.32;
      const nx = cena.tipo === "fluxo" ? (vertical ? W * 0.22 : b.x) : W * 0.16;
      const ny = cena.tipo === "fluxo" && !vertical ? b.y - b.h * 0.1 : b.y;
      body.push(<Line key={`c${i}`} d={circlePath(nx, ny, r)} p={prog(frame, s, 16)} w={1.8} />);
      body.push(<Line key={`c2${i}`} d={circlePath(nx, ny, r * 0.55)} p={prog(frame, s + 6, 14)} c={AMBAR} w={1.4} />);
      body.push(<circle key={`d${i}`} cx={nx} cy={ny} r={u * 0.6} fill={AMBAR_CLARO} opacity={prog(frame, s + 10, 6)} filter="url(#glow)" />);
      const lx = cena.tipo === "fluxo" && !vertical ? nx : nx + r + u * 3;
      const ly = cena.tipo === "fluxo" && !vertical ? ny + r + u * 5 : ny + u * 1.4;
      body.push(
        <text key={`l${i}`} x={lx} y={ly} fontFamily={FONT} fontWeight={400} fontSize={u * (vertical ? 4.7 : 3)} fill={LINHA}
          textAnchor={cena.tipo === "fluxo" && !vertical ? "middle" : "start"} letterSpacing={u * 0.4} opacity={prog(frame, s + 8, 12)} filter="url(#glowSoft)">
          {stripMarks(label).toUpperCase()}
        </text>,
      );
      if (cena.tipo === "fluxo" && i > 0) {
        const prev = vertical ? { x: W * 0.22, y: pts[i - 1].y, w: r * 2, h: r * 2 } : { x: pts[i - 1].x, y: ny, w: r * 2, h: r * 2 };
        const cur = { x: nx, y: ny, w: r * 2, h: r * 2 };
        const a = edge(prev, cur, u * 0.6);
        const c = edge(cur, prev, u * 0.6);
        const pl = prog(frame, s - 6, 12);
        body.push(<Line key={`a${i}`} d={`M${a.x},${a.y} L${c.x},${c.y}`} p={pl} c={AMBAR} w={1.4} />);
        // ponto de luz percorrendo a conexao
        const t = ((frame - s) % 30) / 30;
        if (frame > s + 6) body.push(<circle key={`p${i}`} cx={a.x + (c.x - a.x) * t} cy={a.y + (c.y - a.y) * t} r={u * 0.55} fill="#fff" filter="url(#glow)" />);
      }
    });
  }

  if (cena.tipo === "numero") {
    const y = H * 0.47;
    const big = u * (vertical ? 26 : 22);
    body.push(
      <text key="v" x={cx} y={y} fontFamily={FONT} fontWeight={200} fontSize={big} textAnchor="middle" fill="none" stroke={AMBAR_CLARO} strokeWidth={2}
        strokeDasharray={`${big * 4} ${big * 4}`} strokeDashoffset={big * 4 * (1 - prog(frame, 0, 34, Easing.inOut(Easing.cubic)))} filter="url(#glow)">
        {stripMarks(cena.valor)}
      </text>,
    );
    body.push(
      <text key="vf" x={cx} y={y} fontFamily={FONT} fontWeight={200} fontSize={big} textAnchor="middle" fill={AMBAR_CLARO} opacity={0.18 * prog(frame, 30, 20)}>
        {stripMarks(cena.valor)}
      </text>,
    );
    body.push(<Txt key="r" x={cx} y={y + tS * 1.6} s={tS * 0.6} p={prog(frame, 24, 18)} w={400} ls={0.3}>{stripMarks(cena.rotulo)}</Txt>);
  }

  if (cena.tipo === "encerramento") {
    const linhas = wrap(stripMarks(cena.frase), vertical ? 20 : 34);
    const y = H * 0.42;
    linhas.forEach((l, i) => body.push(<Txt key={`f${i}`} x={cx} y={y + i * tS * 1.3} s={tS} p={prog(frame, 4 + i * 10, 18)} w={200} ls={0.08} up={false}>{l}</Txt>));
    const yA = y + linhas.length * tS * 1.3 + tS * 0.8;
    body.push(<Line key="sep" d={`M${cx - W * 0.2},${yA - tS * 0.5} L${cx + W * 0.2},${yA - tS * 0.5}`} p={prog(frame, 20, 16)} c={AMBAR} />);
    if (cena.assinatura) body.push(<Txt key="a" x={cx} y={yA + tS * 0.3} s={tS * 0.45} p={prog(frame, 28, 18)} c={AMBAR_CLARO} w={400} ls={0.2} up={false}>{cena.assinatura}</Txt>);
  }

  // estrelas / pontos-no
  const r = rng(seed);
  const pontos = Array.from({ length: 40 }, (_, i) => {
    const tw = 0.3 + 0.7 * Math.abs(Math.sin(frame / 14 + i));
    return <circle key={i} cx={r() * W} cy={r() * H} r={r() * 1.4 + 0.4} fill={LINHA} opacity={0.25 * tw} />;
  });

  return (
    <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute", inset: 0 }}>
      <defs>
        <filter id="glow" filterUnits="userSpaceOnUse" x={0} y={0} width={W} height={H}>
          <feGaussianBlur stdDeviation={3.5} result="b1" />
          <feGaussianBlur in="SourceGraphic" stdDeviation={10} result="b2" />
          <feMerge>
            <feMergeNode in="b2" />
            <feMergeNode in="b1" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
        <filter id="glowSoft" filterUnits="userSpaceOnUse" x={0} y={0} width={W} height={H}>
          <feGaussianBlur stdDeviation={2.5} result="b" />
          <feMerge>
            <feMergeNode in="b" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
        <linearGradient id="cone" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={AMBAR_CLARO} stopOpacity={0.55} />
          <stop offset="100%" stopColor={AMBAR} stopOpacity={0} />
        </linearGradient>
      </defs>
      <rect width={W} height={H} fill={FUNDO} />
      {pontos}
      {cone}
      {bg}
      <g opacity={fade}>{body}</g>
      {/* piso de pontos */}
      <g opacity={0.5}>
        {Array.from({ length: 14 }, (_, i) => (
          <circle key={i} cx={(W / 13) * i} cy={H * 0.93} r={u * 0.35} fill={LINHA} opacity={0.3 + 0.7 * Math.abs(Math.sin(frame / 10 + i * 0.7))} filter="url(#glowSoft)" />
        ))}
      </g>
    </svg>
  );
};

export const wireframe: EstiloDef = {
  id: "wireframe",
  nome: "Wireframe brilhante",
  Scene,
  logo: "dark",
  tema: { font: FONT, peso: 300, upper: true, espaco: 0.12, escala: 0.8, texto: LINHA, acento: AMBAR_CLARO, painelBg: "rgba(3,3,5,0.55)", painelTexto: LINHA, borda: "1.5px solid rgba(245,242,234,0.55)", raio: 6, textShadow: "0 0 12px rgba(255,192,77,0.55)", sombra: "0 0 28px rgba(255,164,0,0.18)" },
  ritmo: RITMO,
  som: { cena: "shimmer", item: "tick" },
  legenda: { font: FONT, color: "#f5f2ea", accent: AMBAR_CLARO, bg: "rgba(3,3,5,0.6)", border: "1px solid rgba(255,192,77,0.35)", radius: 4, size: 0.9 },
};
