import React from "react";
import type { EstiloDef, SceneProps } from "../types";
import { flowLayout, hash, quebra, rng, safe, stripMarks, tempoItens } from "../util";

const RITMO = { base: 6, fator: 0.55, min: 9 };
import { wrap } from "./quadroNegro";

// Pixel art: tudo alinhado a uma grade, animacao a ~10 fps, paleta limitada,
// ceu de por do sol em faixas, skyline, HUD de fliperama.
const FONT = "'Press Start 2P', monospace";
const PAL = {
  ceu: ["#140c2e", "#24124a", "#3b1863", "#5c1f73", "#8a2a72", "#c2406a", "#ec6a5e", "#ffa14f"],
  preto: "#0d0b14",
  branco: "#fff7e6",
  ambar: "#FFA400",
  ambarClaro: "#ffd166",
  ciano: "#4cc9f0",
  verde: "#5ad45a",
  predio: "#1d1438",
  janela: "#ffd166",
};

/** cabe o texto na largura (Press Start 2P ~ 1em por caractere) */
const fit = (t: string, maxW: number, base: number) => Math.min(base, maxW / Math.max(1, t.length));

const PText: React.FC<{ x: number; y: number; s: number; c?: string; sh?: string; children: string; anchor?: "middle" | "start"; o?: number }> = ({
  x, y, s, c = PAL.branco, sh = PAL.preto, children, anchor = "middle", o = 1,
}) => (
  <g opacity={o}>
    <text x={x + s * 0.18} y={y + s * 0.18} fontFamily={FONT} fontSize={s} fill={sh} textAnchor={anchor}>{children}</text>
    <text x={x} y={y} fontFamily={FONT} fontSize={s} fill={c} textAnchor={anchor}>{children}</text>
  </g>
);

const Scene: React.FC<SceneProps> = ({ cena, frame: f0, dur, W, H, legenda }) => {
  const frame = Math.floor(f0 / 3) * 3; // ~10 fps
  const { top, bottom } = safe(W, H, legenda);
  const px = Math.max(4, Math.round(W / 96)); // tamanho do "pixel"
  const snap = (v: number) => Math.round(v / px) * px;
  const fsz = (v: number) => Math.max(px, Math.floor(v / px) * px); // fonte nunca arredonda pra cima
  const seed = hash(cena.id);
  const vertical = H > W * 1.1;
  const cx = snap(W / 2);
  const body: React.ReactNode[] = [];
  const vis = (start: number) => frame >= start;
  const fadeOut = f0 > dur - 6 ? 0 : 1;

  // pula de cima com quique em degraus
  const drop = (start: number) => {
    const t = frame - start;
    if (t < 0) return -9999;
    const seq = [-px * 10, -px * 4, 0, -px * 2, 0];
    return seq[Math.min(seq.length - 1, Math.floor(t / 3))];
  };

  const caixa = (x: number, y: number, w: number, h: number, fill: string, k: string) => {
    x = snap(x); y = snap(y); w = snap(w); h = snap(h);
    return (
      <g key={k}>
        <rect x={x - px} y={y - px} width={w + px * 2} height={h + px * 2} fill={PAL.preto} />
        <rect x={x} y={y} width={w} height={h} fill={fill} />
        <rect x={x} y={y} width={w} height={px} fill="#ffffff" opacity={0.45} />
        <rect x={x} y={y + h - px} width={w} height={px} fill="#000" opacity={0.3} />
        <rect x={x + px} y={y + h + px} width={w + px} height={px} fill={PAL.preto} opacity={0.5} />
      </g>
    );
  };

  if (cena.tipo === "titulo") {
    const lt = quebra(stripMarks(cena.titulo), vertical ? 11 : 24);
    const s = fsz(fit("x".repeat(Math.max(...lt.map((l) => l.length))), W * 0.86, px * (vertical ? 8 : 6)));
    const y0 = snap(H * 0.38) + drop(3);
    if (vis(3)) lt.forEach((l, i) => body.push(<PText key={`t${i}`} x={cx} y={y0 + i * snap(s * 1.5)} s={s} c={PAL.ambarClaro}>{l}</PText>));
    const y = y0 + (lt.length - 1) * snap(s * 1.5);
    if (cena.subtitulo && vis(18)) {
      const st = stripMarks(cena.subtitulo);
      body.push(<PText key="s" x={cx} y={y + s * 2.2} s={fsz(fit(st, W * 0.86, px * 3.4))}>{st}</PText>);
    }
    if (vis(26) && Math.floor(frame / 9) % 2 === 0) body.push(<PText key="ps" x={cx} y={y + s * 4.4} s={px * 2.8} c={PAL.ciano}>▶ PRESS START</PText>);
  }

  if (cena.tipo === "fluxo" || cena.tipo === "lista") {
    const itens = (cena.tipo === "fluxo" ? cena.nos : cena.itens) ?? [];
    const tt = stripMarks(cena.titulo);
    const ts = fsz(fit(tt, vertical ? W * 0.84 : W * 0.56, px * 3.6));
    if (vis(0)) body.push(<PText key="t" x={cx} y={snap(top + ts * 1.5)} s={ts} c={PAL.ambarClaro}>{tt}</PText>);
    const pts = flowLayout(itens.length, W, H, top + ts * 3, bottom);
    const tsI = tempoItens(itens.length, dur, RITMO, 3);
    // lista: mesmo tamanho em todos os itens, quebrando em 2 linhas pra ficar legivel no celular
    const lsLista = Math.min(...itens.map((it) => fsz(fit("x".repeat(Math.max(...quebra(stripMarks(it), 15).map((x) => x.length))), W * 0.7, px * 3.4))));
    itens.forEach((label, i) => {
      const b = pts[i];
      const s = tsI[i];
      if (!vis(s)) return;
      const l = stripMarks(label);
      if (cena.tipo === "fluxo") {
        const dy = drop(s);
        const cores = [PAL.ciano, PAL.ambar, PAL.verde, "#ef476f", "#b388ff"];
        body.push(caixa(b.x - b.w / 2, b.y - b.h / 2 + dy, b.w, b.h, cores[i % cores.length], `b${i}`));
        const linhas = quebra(l, vertical ? 20 : 9);
        // mesmo tamanho de fonte em todas as caixas (o da caixa mais apertada)
        const ls = Math.min(
          ...itens.map((it) => {
            const q2 = quebra(stripMarks(it), vertical ? 20 : 9);
            const lg = Math.max(...q2.map((x) => x.length));
            return fsz(Math.min(fit("x".repeat(lg), b.w * 0.86, px * 3.4), (b.h * 0.7) / q2.length / 1.4));
          }),
        );
        linhas.forEach((ln, k) =>
          body.push(<PText key={`l${i}-${k}`} x={snap(b.x)} y={snap(b.y + ls / 2 + dy + (k - (linhas.length - 1) / 2) * ls * 1.5)} s={ls} c={PAL.preto} sh="#ffffff55">{ln}</PText>),
        );
        if (i > 0) {
          // trilha de moedinhas entre as caixas
          const a = pts[i - 1];
          const n = 4;
          for (let k = 1; k <= n; k++) {
            if (!vis(s - 6 + k)) continue;
            const t = k / (n + 1);
            const x = vertical ? b.x : a.x + a.w / 2 + (b.x - b.w / 2 - (a.x + a.w / 2)) * t;
            const y = vertical ? a.y + a.h / 2 + (b.y - b.h / 2 - (a.y + a.h / 2)) * t : b.y;
            body.push(<rect key={`m${i}${k}`} x={snap(x - px)} y={snap(y - px)} width={px * 2} height={px * 2} fill={PAL.ambarClaro} />);
          }
        }
      } else {
        const x = snap(W * 0.12);
        const ql = quebra(l, 15);
        const dy = drop(s);
        body.push(caixa(x, b.y - px * 4 + dy, px * 8, px * 8, PAL.ambar, `q${i}`));
        body.push(<PText key={`qm${i}`} x={x + px * 4} y={snap(b.y + px * 2.5 + dy)} s={px * 5} c={PAL.preto} sh="transparent">?</PText>);
        ql.forEach((ln, k) =>
          vis(s + 3) && body.push(<PText key={`l${i}-${k}`} x={x + px * 12} y={snap(b.y + lsLista / 2 + (k - (ql.length - 1) / 2) * lsLista * 1.7)} s={lsLista} anchor="start">{ln}</PText>),
        );
      }
    });
  }

  if (cena.tipo === "numero") {
    const v = stripMarks(cena.valor);
    const s = fsz(fit(v, W * 0.8, px * (vertical ? 14 : 12)));
    const y = snap(H * 0.46) + drop(4);
    // moeda girando
    const fases = [1, 0.7, 0.25, 0.7];
    const k = fases[Math.floor(frame / 3) % 4];
    const r = px * 6;
    if (vis(0)) {
      const cw = Math.max(px, snap(r * 2 * k));
      const x0 = snap(cx - cw / 2);
      const y0 = snap(y - s * 2.2 - r);
      body.push(
        <g key="co">
          <rect x={x0 + px} y={y0} width={Math.max(px, cw - px * 2)} height={r * 2} fill={PAL.preto} />
          <rect x={x0} y={y0 + px} width={cw} height={r * 2 - px * 2} fill={PAL.preto} />
          <rect x={x0 + px} y={y0 + px} width={Math.max(0, cw - px * 2)} height={r * 2 - px * 2} fill={PAL.ambarClaro} />
          {k > 0.5 ? <rect x={snap(cx - px / 2)} y={y0 + px * 3} width={px} height={r * 2 - px * 6} fill={PAL.ambar} /> : null}
        </g>,
      );
    }
    if (vis(4)) body.push(<PText key="v" x={cx} y={y} s={s} c={PAL.ambarClaro}>{v}</PText>);
    if (vis(14)) {
      const q2 = quebra(stripMarks(cena.rotulo), 16);
      const rs = fsz(fit("x".repeat(Math.max(...q2.map((x) => x.length))), W * 0.86, px * 4.4));
      q2.forEach((ln, k) => body.push(<PText key={`r${k}`} x={cx} y={y + s * 1.1 + k * rs * 1.7} s={rs}>{ln}</PText>));
    }
  }

  if (cena.tipo === "encerramento") {
    const linhas = wrap(stripMarks(cena.frase), vertical ? 13 : 26);
    const s = snap(px * (vertical ? 4.4 : 3));
    const y0 = snap(H * 0.36);
    if (vis(0)) body.push(<PText key="sc" x={cx} y={y0 - s * 2.6} s={s * 1.1} c={PAL.verde}>STAGE CLEAR!</PText>);
    linhas.forEach((l, i) => vis(6 + i * 6) && body.push(<PText key={`f${i}`} x={cx} y={y0 + i * s * 1.9} s={s}>{l}</PText>));
    const ass = cena.assinatura ?? "";
    if (ass && vis(24)) body.push(<PText key="a" x={cx} y={y0 + linhas.length * s * 1.9 + s * 1.6} s={fsz(fit(ass, W * 0.86, px * 1.8))} c={PAL.ambarClaro}>{ass}</PText>);
  }

  // cenario
  const r = rng(seed);
  const faixa = H / PAL.ceu.length;
  const estrelas = Array.from({ length: 30 }, (_, i) => {
    const on = (Math.floor(frame / 6) + i) % 5 !== 0;
    return on ? <rect key={i} x={snap(r() * W)} y={snap(r() * H * 0.45)} width={px} height={px} fill={PAL.branco} opacity={0.8} /> : null;
  });
  const chao = snap(H * 0.86);
  const predios: React.ReactNode[] = [];
  let x = 0;
  let k = 0;
  while (x < W) {
    const w = snap(px * (6 + Math.floor(r() * 8)));
    const h = snap(H * (0.08 + r() * 0.16));
    predios.push(<rect key={`p${k}`} x={x} y={chao - h} width={w} height={h} fill={PAL.predio} />);
    for (let wy = chao - h + px * 2; wy < chao - px * 2; wy += px * 3)
      for (let wx = x + px; wx < x + w - px; wx += px * 3)
        if (r() > 0.55) predios.push(<rect key={`j${k}-${wx}-${wy}`} x={wx} y={wy} width={px} height={px} fill={PAL.janela} opacity={0.75} />);
    x += w + px;
    k++;
  }

  return (
    <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} shapeRendering="crispEdges" style={{ position: "absolute", inset: 0 }}>
      {PAL.ceu.map((c, i) => <rect key={c} x={0} y={snap(i * faixa * 0.86)} width={W} height={snap(faixa + px)} fill={c} />)}
      {estrelas}
      {predios}
      <rect x={0} y={chao} width={W} height={H - chao} fill="#2b1d4f" />
      {Array.from({ length: Math.ceil(W / (px * 4)) }, (_, i) => (
        <rect key={`c${i}`} x={i * px * 4 - ((frame / 3) % 4) * px} y={chao} width={px * 2} height={px} fill="#4b3a7a" />
      ))}
      {/* HUD (canto superior esquerdo; o direito e do logo) */}
      <text x={px * 4} y={px * 6} fontFamily={FONT} fontSize={px * 2} fill={PAL.branco}>1UP</text>
      <text x={px * 4} y={px * 9} fontFamily={FONT} fontSize={px * 2} fill={PAL.ambarClaro}>{String(frame * 10).padStart(6, "0")}</text>
      <g opacity={fadeOut}>{body}</g>
    </svg>
  );
};

export const pixelArt: EstiloDef = {
  id: "pixel-art",
  nome: "Pixel art",
  Scene,
  logo: "dark",
  tema: { font: FONT, escala: 0.66, upper: false, texto: PAL.branco, acento: PAL.ambarClaro, painelBg: PAL.preto, painelTexto: PAL.branco, borda: `6px solid ${PAL.branco}`, raio: 0, textShadow: `4px 4px 0 ${PAL.preto}`, passo: 3 },
  ritmo: RITMO,
  som: { cena: "coin", item: "blip" },
  contador: true,
  legenda: { font: FONT, color: "#fff7e6", accent: "#ffd166", bg: "#0d0b14", border: "4px solid #fff7e6", radius: 0, upper: true, size: 0.62 },
};
