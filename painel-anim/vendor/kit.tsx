import React from "react";
import { Audio, Sequence, useCurrentFrame } from "remotion";
import { SFX } from "./sfx";
import { MONO, SERIF, rampa } from "../anim";

// Kit visual dos modelos: paleta, superficies e icones proprios (nenhum logo ou mascote de terceiros).
export const C = {
  papel: "#e8e4da", tinta: "#171513", creme: "#f8f6ef", verde: "#6fae1e", petroleo: "#1d5f52", petroleoEsc: "#17483f",
  ambar: "#d39a2c", vermelho: "#b3261e", carvao: "#1b1917", cinza: "#8a867c",
};
export const SANS = "Inter, sans-serif";
export { MONO, SERIF };

/** Fundo de papel: cor chapada + vinheta + grao fino. `grade` desenha quadriculado (capitulo verde). */
export const Fundo: React.FC<{ cor: string; grade?: boolean; raios?: boolean }> = ({ cor, grade, raios }) => (
  <div style={{ position: "absolute", inset: 0, background: cor }}>
    {grade ? <div style={{ position: "absolute", inset: 0, backgroundImage: "linear-gradient(rgba(255,255,255,.07) 2px, transparent 2px), linear-gradient(90deg, rgba(255,255,255,.07) 2px, transparent 2px)", backgroundSize: "54px 54px" }} /> : null}
    {raios ? <div style={{ position: "absolute", inset: "-20%", background: "repeating-conic-gradient(from 0deg at 50% 50%, rgba(255,255,255,.035) 0deg 1deg, transparent 1deg 12deg)" }} /> : null}
    <div style={{ position: "absolute", inset: 0, background: "radial-gradient(ellipse at 50% 45%, rgba(255,255,255,.16), transparent 60%), radial-gradient(ellipse at 50% 50%, transparent 55%, rgba(0,0,0,.16))" }} />
    <svg style={{ position: "absolute", inset: 0, width: "100%", height: "100%", opacity: 0.22, mixBlendMode: "multiply" }}>
      <filter id="grao"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed="4" /><feColorMatrix values="0 0 0 0 0.5  0 0 0 0 0.5  0 0 0 0 0.5  0 0 0 0.5 0" /></filter>
      <rect width="100%" height="100%" filter="url(#grao)" />
    </svg>
  </div>
);

/** Cartao de papel: borda de tinta, fio interno e sombra dura deslocada. */
export const Cartao: React.FC<{ style?: React.CSSProperties; children?: React.ReactNode; cor?: string }> = ({ style, children, cor = C.creme }) => (
  <div style={{ background: cor, border: `4px solid ${C.tinta}`, outline: `2px solid ${C.tinta}`, outlineOffset: 5, boxShadow: "12px 12px 0 rgba(23,21,19,.2)", boxSizing: "border-box", ...style }}>{children}</div>
);

/** Rotulo em mono, caixa-alta e espacado. */
export const Mono: React.FC<{ children?: React.ReactNode; t?: number; cor?: string; style?: React.CSSProperties }> = ({ children, t = 28, cor = C.tinta, style }) => (
  <div style={{ fontFamily: MONO, fontSize: t, letterSpacing: "0.16em", textTransform: "uppercase", color: cor, ...style }}>{children}</div>
);

/** Cabecalho de capitulo: FIG no topo com fio, titulo pesado que acende, subtitulo em italico serifado. */
export const Cabecalho: React.FC<{ fig: string; titulo: string; sub?: string; cor?: string; t?: number }> = ({ fig, titulo, sub, cor = C.tinta, t = 132 }) => {
  const f = useCurrentFrame();
  const p = rampa(f, 2, 12);
  return (
    <div style={{ position: "absolute", left: 44, right: 44, top: 150, color: cor }}>
      <Mono t={24} cor={cor} style={{ opacity: 0.75, borderTop: `2px solid ${cor}`, paddingTop: 14 }}>{fig}</Mono>
      <div style={{ fontFamily: SANS, fontWeight: 900, fontSize: t, letterSpacing: "-0.045em", lineHeight: 1, marginTop: 22, whiteSpace: "pre", opacity: 0.25 + 0.75 * p, transform: `translateY(${(1 - p) * 14}px)` }}>{titulo}</div>
      {sub ? <div style={{ fontFamily: SERIF, fontStyle: "italic", fontSize: t * 0.5, lineHeight: 1.1, marginTop: 10, opacity: rampa(f, 16, 10) }}>{sub}</div> : null}
    </div>
  );
};

/** Volume geral dos efeitos sonoros (1 = normal). Com narracao por cima, use ~0.45 para nao competir com a voz. */
export const VolumeSfx = React.createContext(1);

/** Som no frame `em` da cena. */
export const Som: React.FC<{ em: number; nome: string; vol?: number }> = ({ em, nome, vol = 0.4 }) => {
  const g = React.useContext(VolumeSfx);
  const src = SFX[nome];
  if (!src || g <= 0) return null;
  return <Sequence from={Math.max(0, em)} durationInFrames={40} layout="none"><Audio src={src} volume={vol * g} /></Sequence>;
};

// ------------------------------------------------------------------ icones (desenho proprio)
type Ic = { t?: number; style?: React.CSSProperties };
const S = (t: number, style?: React.CSSProperties): React.SVGProps<SVGSVGElement> => ({ width: t, height: t, viewBox: "0 0 100 100", style: { overflow: "visible", ...style } });
const TR = { stroke: C.tinta, strokeWidth: 4, strokeLinejoin: "round" as const, strokeLinecap: "round" as const };

/** Robo: cabeca de tela com olhos, antena, corpo com painel. `olho`: 0 aberto, 1 fechado (piscar). */
export const Robo: React.FC<Ic & { olho?: number; cor?: string }> = ({ t = 200, style, olho = 0, cor = "#e9b23c" }) => (
  <svg {...S(t, style)} viewBox="0 0 100 120">
    <line x1={50} y1={14} x2={50} y2={4} {...TR} /><circle cx={50} cy={4} r={4} fill={C.vermelho} {...TR} strokeWidth={3} />
    <rect x={20} y={14} width={60} height={46} rx={10} fill={C.creme} {...TR} />
    <rect x={28} y={22} width={44} height={30} rx={6} fill={C.tinta} />
    <rect x={36} y={32 + olho * 4} width={8} height={10 - olho * 8} rx={2} fill="#5fe0c8" /><rect x={56} y={32 + olho * 4} width={8} height={10 - olho * 8} rx={2} fill="#5fe0c8" />
    <rect x={12} y={30} width={8} height={14} rx={3} fill={cor} {...TR} strokeWidth={3} /><rect x={80} y={30} width={8} height={14} rx={3} fill={cor} {...TR} strokeWidth={3} />
    <rect x={26} y={66} width={48} height={40} rx={8} fill={cor} {...TR} />
    <rect x={36} y={76} width={28} height={16} rx={3} fill={C.tinta} /><circle cx={44} cy={84} r={2.5} fill="#5fe0c8" /><circle cx={56} cy={84} r={2.5} fill="#e9b23c" />
    <rect x={14} y={70} width={12} height={22} rx={5} fill={cor} {...TR} strokeWidth={3} /><rect x={74} y={70} width={12} height={22} rx={5} fill={cor} {...TR} strokeWidth={3} />
    <rect x={34} y={106} width={12} height={10} rx={3} fill={C.tinta} /><rect x={54} y={106} width={12} height={10} rx={3} fill={C.tinta} />
  </svg>
);
export const Banco: React.FC<Ic> = ({ t = 200, style }) => (
  <svg {...S(t, style)}>
    {[62, 40, 18].map((y) => (<g key={y}><path d={`M12 ${y} v18 a38 11 0 0 0 76 0 v-18`} fill="#23806f" {...TR} /><ellipse cx={50} cy={y} rx={38} ry={11} fill="#2f9c88" {...TR} /><circle cx={76} cy={y + 14} r={2.5} fill="#e9b23c" /></g>))}
  </svg>
);
export const Alerta: React.FC<Ic> = ({ t = 90, style }) => (
  <svg {...S(t, style)}><path d="M50 10 L92 86 H8 Z" fill={C.creme} stroke={C.vermelho} strokeWidth={8} strokeLinejoin="round" /><rect x={45.5} y={38} width={9} height={26} rx={3} fill={C.tinta} /><circle cx={50} cy={74} r={5} fill={C.tinta} /></svg>
);
export const Lupa: React.FC<Ic> = ({ t = 90, style }) => (
  <svg {...S(t, style)}><line x1={62} y1={62} x2={90} y2={90} stroke="#b0612a" strokeWidth={12} strokeLinecap="round" /><circle cx={42} cy={42} r={30} fill="#cfe8f2" {...TR} strokeWidth={6} /><path d="M26 38 a18 18 0 0 1 14 -14" fill="none" stroke="#fff" strokeWidth={5} strokeLinecap="round" /></svg>
);
export const Tabela: React.FC<Ic> = ({ t = 90, style }) => (
  <svg {...S(t, style)}><rect x={10} y={12} width={80} height={76} fill={C.creme} {...TR} /><rect x={10} y={12} width={80} height={20} fill={C.petroleo} {...TR} /><rect x={10} y={46} width={80} height={14} fill="#e4c98a" />{[32, 46, 60, 74].map((y) => <line key={y} x1={10} y1={y} x2={90} y2={y} {...TR} strokeWidth={2.5} />)}{[36, 63].map((x) => <line key={x} x1={x} y1={32} x2={x} y2={88} {...TR} strokeWidth={2.5} />)}</svg>
);
export const Documento: React.FC<Ic> = ({ t = 90, style }) => (
  <svg {...S(t, style)}><rect x={16} y={8} width={58} height={80} fill={C.creme} {...TR} />{[24, 36, 48, 60].map((y, i) => <line key={y} x1={26} y1={y} x2={i % 2 ? 54 : 64} y2={y} stroke={i === 1 ? C.petroleo : C.tinta} strokeWidth={5} />)}<circle cx={72} cy={72} r={18} fill="#e9b23c" {...TR} /><path d="M72 62 v11 l8 5" fill="none" {...TR} /></svg>
);
export const Escudo: React.FC<Ic> = ({ t = 60, style }) => (
  <svg {...S(t, style)}><path d="M50 6 L88 20 V50 C88 74 70 88 50 96 C30 88 12 74 12 50 V20 Z" fill={C.petroleo} {...TR} /><path d="M32 50 L46 64 L70 36" fill="none" stroke="#fff" strokeWidth={9} strokeLinecap="round" strokeLinejoin="round" /></svg>
);
export const Livro: React.FC<Ic> = ({ t = 60, style }) => (
  <svg {...S(t, style)}><rect x={6} y={22} width={88} height={58} fill={C.creme} {...TR} /><line x1={50} y1={22} x2={50} y2={80} {...TR} />{[36, 48, 60].map((y) => <g key={y}><line x1={16} y1={y} x2={42} y2={y} {...TR} strokeWidth={3} /><line x1={58} y1={y} x2={84} y2={y} {...TR} strokeWidth={3} /></g>)}</svg>
);
export const Terminal: React.FC<Ic> = ({ t = 60, style }) => (
  <svg {...S(t, style)}><rect x={6} y={18} width={88} height={64} rx={6} fill={C.tinta} /><path d="M24 40 L38 50 L24 60" fill="none" stroke="#e9b23c" strokeWidth={6} strokeLinecap="round" strokeLinejoin="round" /><line x1={46} y1={62} x2={70} y2={62} stroke="#fff" strokeWidth={6} strokeLinecap="round" /></svg>
);
export const Estrela: React.FC<Ic> = ({ t = 60, style }) => (
  <svg {...S(t, style)}><path d="M50 6 L62 36 L94 38 L69 59 L78 91 L50 73 L22 91 L31 59 L6 38 L38 36 Z" fill="#e9b23c" {...TR} strokeWidth={5} /></svg>
);
