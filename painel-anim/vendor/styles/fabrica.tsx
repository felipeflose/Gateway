import React from "react";
import type { SceneProps } from "../types";
import { edge, flowLayout, hash, outro, prog, quebra, safe, stripMarks, tempoItens } from "../util";
import { wrap } from "./quadroNegro";

// FABRICA DE ESTILOS: a parte que nao muda entre estilos "artesanais" (layout das 5 cenas, tempos, texto,
// conectores). Cada estilo entrega um Pincel: como desenhar o fundo, o cartao, o conector, a entrada e os enfeites.
// Assim um estilo novo sao ~100 linhas de visual, sem repetir layout. Ver references/novo-estilo.md.

export type Ctx = { frame: number; f: number; W: number; H: number; u: number; seed: number; dur: number; vertical: boolean };
export type Entrada = { tx: number; ty: number; sx: number; sy: number; rot: number; op: number };
export type CardCtx = Ctx & { w: number; h: number; cor: string; i: number; t: number };
export type Pt = { x: number; y: number };

export type Pincel = {
  /** quantizacao do frame: 1 = 30 fps, 2.5 = 12 fps (animacao "feita a mao") */
  passo?: number;
  cores: string[];
  texto: {
    font: string; peso?: number; upper?: boolean; escala?: number;
    /** cor do texto sobre o cartao de cor `cor`; senao a cor fixa */
    fill: string | ((cor: string) => string);
    stroke?: string; sw?: number;
    sombra?: { dx: number; dy: number; cor: string };
    /** caracteres por linha nos rotulos (vertical) */
    larg?: number;
  };
  defs?: (c: Ctx) => React.ReactNode;
  fundo: (c: Ctx) => React.ReactNode;
  frente?: (c: Ctx) => React.ReactNode;
  /** desenha o cartao centrado em (0,0), sem texto */
  card: (c: CardCtx) => React.ReactNode;
  /** transformacao de entrada; t = frames desde que o elemento entrou */
  entra: (t: number, c: Ctx & { w: number; h: number; i: number }) => Entrada;
  conector?: (c: Ctx & { a: Pt; b: Pt; p: number; t: number }) => React.ReactNode;
  decorTitulo?: (c: Ctx & { cx: number; cy: number; r: number }) => React.ReactNode;
  decorNumero?: (c: Ctx & { cx: number; cy: number; r: number }) => React.ReactNode;
  selo?: (c: Ctx & { cx: number; cy: number }) => React.ReactNode;
  /** titulo customizado (ex.: letras de colagem); senao o texto simples */
  titulo?: (c: Ctx & { linhas: string[]; tS: number; cx: number; y: number }) => React.ReactNode;
  /** deslocamento do corpo da cena (tremor de camera) */
  tremor?: (c: Ctx) => Pt;
};

export const Txt: React.FC<{ P: Pincel; x?: number; y?: number; s: number; cor?: string; children: string; anchor?: "middle" | "start"; extra?: React.CSSProperties }> = ({ P, x = 0, y = 0, s, cor, children, anchor = "middle", extra }) => {
  const T = P.texto;
  const fill = cor ?? (typeof T.fill === "string" ? T.fill : T.fill("#fff"));
  const txt = T.upper ? children.toUpperCase() : children;
  const common = { fontFamily: T.font, fontWeight: T.peso ?? 400, fontSize: s, textAnchor: anchor, style: extra } as const;
  return (
    <g>
      {T.sombra ? <text x={x + T.sombra.dx} y={y + T.sombra.dy} {...common} fill={T.sombra.cor} stroke={T.sombra.cor} strokeWidth={T.sw ? T.sw * s : 0} strokeLinejoin="round">{txt}</text> : null}
      <text x={x} y={y} {...common} fill={fill} stroke={T.stroke} strokeWidth={T.stroke ? (T.sw ?? 0.08) * s : 0} strokeLinejoin="round" paintOrder="stroke">{txt}</text>
    </g>
  );
};

const SEM_ENTRADA: Entrada = { tx: 0, ty: 0, sx: 1, sy: 1, rot: 0, op: 1 };

export const criarScene = (P: Pincel): React.FC<SceneProps> => ({ cena, frame, dur, W, H, legenda }) => {
  const passo = P.passo ?? 1;
  const f = Math.floor(frame / passo) * passo;
  const { u, top, bottom } = safe(W, H, legenda);
  const vertical = H > W * 1.1;
  const cx = W / 2;
  const ctx: Ctx = { frame, f, W, H, u, seed: hash(cena.id), dur, vertical };
  const fade = outro(f, dur, 6);
  const tS = u * (vertical ? 10 : 8.5) * (P.texto.escala ?? 1);
  const lar = P.texto.larg ?? 24;
  const body: React.ReactNode[] = [];
  const corTxt = (cor: string) => (typeof P.texto.fill === "string" ? P.texto.fill : P.texto.fill(cor));

  const cartao = (key: string, x: number, y: number, w: number, h: number, i: number, start: number, linhas: string[], fzMax: number, rot = 0) => {
    const t = f - start;
    if (t < 0) return null;
    const e = P.entra(t, { ...ctx, w, h, i });
    const cor = P.cores[i % P.cores.length];
    const n = linhas.length;
    const longest = Math.max(1, ...linhas.map((l) => l.length));
    const fz = Math.min(((h * 0.5) / n) * 1.25, (w / Math.max(4, longest)) * 1.75, fzMax);
    return (
      <g key={key} transform={`translate(${x + e.tx} ${y + e.ty}) rotate(${rot + e.rot}) scale(${e.sx} ${e.sy})`} opacity={e.op}>
        {P.card({ ...ctx, w, h, cor, i, t })}
        {linhas.map((l, k) => (
          <Txt key={k} P={P} x={0} y={fz * 0.34 + (k - (n - 1) / 2) * fz * 1.02} s={fz} cor={corTxt(cor)}>{l}</Txt>
        ))}
      </g>
    );
  };

  if (cena.tipo === "titulo") {
    const y = H * 0.42;
    const r = Math.min(W, H) * 0.34;
    if (P.decorTitulo) body.push(<g key="dt">{P.decorTitulo({ ...ctx, cx, cy: y, r })}</g>);
    const linhas = wrap(stripMarks(cena.titulo), vertical ? 11 : 20);
    if (P.titulo) body.push(<g key="tt">{P.titulo({ ...ctx, linhas, tS, cx, y })}</g>);
    else
      linhas.forEach((l, i) => {
        const t = f - (4 + i * 3);
        if (t < 0) return;
        const e = P.entra(t, { ...ctx, w: W * 0.8, h: tS, i });
        body.push(
          <g key={`t${i}`} transform={`translate(${cx + e.tx} ${y + (i - (linhas.length - 1) / 2) * tS * 1.02 + e.ty}) rotate(${e.rot}) scale(${e.sx} ${e.sy})`} opacity={e.op}>
            <Txt P={P} s={tS} cor={typeof P.texto.fill === "string" ? P.texto.fill : P.texto.fill(P.cores[0])}>{l}</Txt>
          </g>,
        );
      });
    if (cena.subtitulo) {
      const ls = quebra(stripMarks(cena.subtitulo), vertical ? 26 : 44);
      const h = tS * (0.55 + 0.42 * ls.length);
      body.push(cartao("sub", cx, y + Math.min(W, H) * 0.34 + h * 0.6 + u * 3, W * 0.78, h, 1, 18, ls, tS * 0.42));
    }
  }

  if (cena.tipo === "fluxo" || cena.tipo === "lista") {
    const itens = (cena.tipo === "fluxo" ? cena.nos : cena.itens) ?? [];
    const ritmo = { base: 8, fator: 0.55, min: 8 };
    const ts = tempoItens(itens.length, dur, ritmo, passo);
    body.push(cartao("cab", cx, top + tS * 0.5, W * 0.84, tS * 0.95, 3, 0, quebra(stripMarks(cena.titulo), vertical ? 22 : 40), tS * 0.55));
    const pts = flowLayout(itens.length, W, H, top + tS * 1.5, bottom);
    itens.forEach((label, i) => {
      const b = pts[i];
      const bw = cena.tipo === "lista" ? W * 0.8 : b.w;
      const bx = cena.tipo === "lista" ? cx : b.x;
      body.push(cartao(`c${i}`, bx, b.y, bw, b.h, i, ts[i], quebra(stripMarks(label), cena.tipo === "lista" || vertical ? lar : 10), b.h * 0.5, (i % 2 ? 1.2 : -1.2) * (cena.tipo === "fluxo" ? 1 : 0.4)));
      if (cena.tipo === "fluxo" && i > 0) {
        const a = edge(pts[i - 1], b, u * 1.2);
        const c = edge(b, pts[i - 1], u * 1.2);
        const t0 = ts[i] - 4;
        if (f >= t0) {
          const p = prog(f, t0, 8);
          body.push(<g key={`k${i}`}>{P.conector ? P.conector({ ...ctx, a, b: c, p, t: f - t0 }) : <line x1={a.x} y1={a.y} x2={a.x + (c.x - a.x) * p} y2={a.y + (c.y - a.y) * p} stroke="#222" strokeWidth={u * 0.8} strokeLinecap="round" />}</g>);
        }
      }
    });
  }

  if (cena.tipo === "numero") {
    const y = H * 0.44;
    const r = Math.min(W, H) * 0.36;
    if (P.decorNumero) body.push(<g key="dn">{P.decorNumero({ ...ctx, cx, cy: y, r })}</g>);
    const t = f - 5;
    if (t >= 0) {
      const v = stripMarks(cena.valor);
      const e = P.entra(t, { ...ctx, w: W * 0.7, h: tS * 1.6, i: 1 });
      const s = tS * (v.length > 6 ? 1.35 : 1.8);
      body.push(
        <g key="v" transform={`translate(${cx + e.tx} ${y + s * 0.34 + e.ty}) rotate(${e.rot}) scale(${e.sx} ${e.sy})`} opacity={e.op}>
          <Txt P={P} s={s} cor={typeof P.texto.fill === "string" ? P.texto.fill : P.texto.fill(P.cores[1])}>{v}</Txt>
        </g>,
      );
    }
    body.push(cartao("rot", cx, y + r + tS * 0.5, W * 0.8, tS * 0.9, 2, 16, quebra(stripMarks(cena.rotulo), vertical ? 26 : 44), tS * 0.5));
  }

  if (cena.tipo === "encerramento") {
    const linhas = wrap(stripMarks(cena.frase), vertical ? 15 : 28);
    const fz = tS * 0.62;
    const h = linhas.length * fz * 1.1 + tS * 1.3;
    const y = H * 0.38;
    body.push(cartao("fr", cx, y + h / 2, W * 0.84, h, 0, 2, linhas, fz));
    if (cena.assinatura) body.push(cartao("as", cx, y + h + tS * 0.75, W * 0.72, tS * 0.8, 3, 20, [stripMarks(cena.assinatura)], tS * 0.42));
    if (P.selo) body.push(<g key="selo">{P.selo({ ...ctx, cx, cy: y + h + tS * 2.2 })}</g>);
  }

  const tr = P.tremor ? P.tremor(ctx) : { x: 0, y: 0 };
  return (
    <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute", inset: 0 }}>
      <defs>{P.defs?.(ctx)}</defs>
      {P.fundo(ctx)}
      <g opacity={fade} transform={`translate(${tr.x} ${tr.y})`}>{body}</g>
      {P.frente?.(ctx)}
    </svg>
  );
};

export { SEM_ENTRADA };
