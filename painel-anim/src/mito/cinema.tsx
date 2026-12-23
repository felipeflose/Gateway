import React from "react";
import { LINHA, PX, SANS } from "./Palco";

// Peças de cinema dos palcos, pela receita de motion design guardada no Investigador (aceleração, câmera que segue e
// recua, paralaxe, carimbo com impacto, foco de luz). Tudo é função do quadro: nada guarda estado.

export type Pt = { x: number; y: number };
/** A fonte de pixel não tem maiúscula acentuada ("SóCRATES"): com acento, usa a fonte comum bem pesada. */
export const fonteDe = (texto: string, tam: number) => (/[^\x00-\x7F]/.test(texto) ? { fontFamily: SANS, fontWeight: 900, fontSize: tam * 1.25, letterSpacing: tam * 0.06 } : { fontFamily: PX, fontSize: tam });
export const entre = (a: number, b: number, k: number) => a + (b - a) * k;
/** 0..1 do quadro `a` ao quadro `b`. */
export const fase = (t: number, a: number, b: number) => Math.min(1, Math.max(0, (t - a) / Math.max(1, b - a)));
export const suave = (k: number) => (k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2);
export const freia = (k: number) => 1 - Math.pow(1 - k, 3);
/** passa do ponto e volta (entrada com mola) */
export const estala = (k: number) => (k <= 0 ? 0 : k >= 1 ? 1 : 1 + 2.7 * Math.pow(k - 1, 3) + 1.7 * Math.pow(k - 1, 2));

// ---------------------------------------------------------------- câmera
export type Camera = { x: number; y: number; z: number };
export type Tomada = Camera & { t: number };
/** Ponto da tela para onde a câmera olha (à direita do personagem do primeiro plano, acima da legenda). */
export const FOCO: Pt = { x: 770, y: 165 };

export function camera(t: number, tomadas: Tomada[]): Camera {
  const i = tomadas.findIndex((q) => q.t > t);
  if (i === 0) return tomadas[0];
  if (i < 0) return tomadas[tomadas.length - 1];
  const a = tomadas[i - 1], b = tomadas[i], k = suave(fase(t, a.t, b.t));
  return { x: entre(a.x, b.x, k), y: entre(a.y, b.y, k), z: entre(a.z, b.z, k) };
}
/** Transform da camada; `prof` 1 = plano da ação, menor que 1 = mais longe (mexe menos). */
export const enquadra = (c: Camera, prof = 1) => {
  const z = 1 + (c.z - 1) * prof;
  return `translate(${FOCO.x} ${FOCO.y}) scale(${z}) translate(${-entre(FOCO.x, c.x, prof)} ${-entre(FOCO.y, c.y, prof)})`;
};
export const naTela = (c: Camera, p: Pt): Pt => ({ x: FOCO.x + (p.x - c.x) * c.z, y: FOCO.y + (p.y - c.y) * c.z });
/** Tremor que morre em `dur` quadros depois do impacto. */
export const tremor = (t: number, em: number, forca = 7, dur = 12): Pt => {
  const d = t - em;
  if (d < 0 || d > dur) return { x: 0, y: 0 };
  const a = forca * (1 - d / dur);
  return { x: Math.sin(d * 2.9) * a, y: Math.cos(d * 3.7) * a };
};

// ---------------------------------------------------------------- peças
/** Fio frouxo entre dois alfinetes, que se estica de `a` até `b` conforme k vai de 0 a 1. */
export const Barbante: React.FC<{ a: Pt; b: Pt; cor: string; k?: number; larg?: number; op?: number; f?: number }> = ({ a, b, cor, k = 1, larg = 2.2, op = 1, f = 0 }) => {
  if (k <= 0) return null;
  const barriga = Math.min(26, Math.hypot(b.x - a.x, b.y - a.y) * 0.1) + Math.sin(f / 22 + a.x) * 1.5;
  const d = `M${a.x},${a.y} Q${(a.x + b.x) / 2},${(a.y + b.y) / 2 + barriga} ${b.x},${b.y}`;
  const traco = { pathLength: 1, strokeDasharray: "1 1", strokeDashoffset: 1 - k, fill: "none", strokeLinecap: "butt" as const };
  return (
    <g opacity={op}>
      <path d={d} {...traco} stroke="#000" strokeOpacity={0.35} strokeWidth={larg + 1.4} transform="translate(1.5 2.5)" />
      <path d={d} {...traco} stroke={cor} strokeWidth={larg} />
    </g>
  );
};

export const Alfinete: React.FC<{ p: Pt; cor?: string; r?: number }> = ({ p, cor = "#b8863b", r = 4 }) => (
  <g>
    <ellipse cx={p.x + 2} cy={p.y + 3} rx={r} ry={r * 0.7} fill="#000" opacity={0.35} />
    <circle cx={p.x} cy={p.y} r={r} fill={cor} stroke={LINHA} strokeWidth={1.2} />
    <circle cx={p.x - r * 0.3} cy={p.y - r * 0.35} r={r * 0.3} fill="#fff" opacity={0.85} />
  </g>
);

/** Selo de cera: cai grande, bate, espirra e assenta. */
export const Selo: React.FC<{ texto: string; cor: string; t: number; x: number; y: number; tam?: number; giro?: number }> = ({ texto, cor, t, x, y, tam = 14, giro = -9 }) => {
  if (t < 0) return null;
  const k = fase(t, 0, 5), s = t < 5 ? entre(2.6, 0.92, k * k) : entre(0.92, 1, estala(fase(t, 5, 12)));
  const w = texto.length * tam * 1.02 + tam * 2, h = tam * 2.5, n = Math.max(4, Math.round(w / (tam * 1.5)));
  const gotas = (cy: number) => Array.from({ length: n }, (_, j) => <circle key={cy + "-" + j} cx={-w / 2 + tam * 0.7 + (j * (w - tam * 1.4)) / (n - 1)} cy={cy} r={tam * (0.62 + (j % 3) * 0.14)} />);
  return (
    <g transform={`translate(${x} ${y})`}>
      {t >= 5 && t < 22 ? Array.from({ length: 10 }, (_, j) => {
        const a = (j / 10) * Math.PI * 2, d = freia(fase(t, 5, 22));
        return <circle key={j} cx={Math.cos(a) * (w * 0.5 + d * tam * 1.6)} cy={Math.sin(a) * (tam + d * tam * 1.4)} r={tam * 0.32 * (1 - d)} fill={cor} />;
      }) : null}
      <g transform={`rotate(${giro}) scale(${s})`} opacity={Math.min(1, 0.3 + k)}>
        <g fill={LINHA} stroke={LINHA} strokeWidth={tam * 0.3}>{gotas(-h * 0.36)}{gotas(h * 0.36)}<rect x={-w / 2} y={-h / 2} width={w} height={h} rx={h / 2} /></g>
        <g fill={cor}>{gotas(-h * 0.36)}{gotas(h * 0.36)}<rect x={-w / 2} y={-h / 2} width={w} height={h} rx={h / 2} /></g>
        <rect x={-w / 2 + tam * 0.45} y={-h / 2 + tam * 0.35} width={w - tam * 0.9} height={h - tam * 0.7} rx={h / 2} fill="#000" fillOpacity={0.16} stroke="#fff" strokeOpacity={0.35} strokeWidth={tam * 0.1} />
        <text y={tam * 0.42} textAnchor="middle" {...fonteDe(texto, tam)} fill="#fff7e0">{texto}</text>
      </g>
    </g>
  );
};

/** Escurece tudo menos o ponto de interesse (na tela); `forca` 0 = só a vinheta leve das bordas. */
export const Foco: React.FC<{ id: string; p: Pt; raio: number; forca: number }> = ({ id, p, raio, forca }) => (
  <g pointerEvents="none">
    <defs>
      <radialGradient id={id} gradientUnits="userSpaceOnUse" cx={p.x} cy={p.y} r={raio}>
        <stop offset="0" stopColor="#030712" stopOpacity={0} />
        <stop offset="0.42" stopColor="#030712" stopOpacity={0.04} />
        <stop offset="1" stopColor="#030712" stopOpacity={entre(0.3, 0.82, forca)} />
      </radialGradient>
    </defs>
    <rect x={0} y={0} width={1280} height={400} fill={`url(#${id})`} />
  </g>
);

export function quebra(texto: string, porLinha: number, max = 3): string[] {
  const linhas: string[] = [];
  let atual = "";
  for (const p of texto.split(" ")) {
    if (atual && (atual + " " + p).length > porLinha) { linhas.push(atual); atual = p; } else atual = atual ? atual + " " + p : p;
  }
  if (atual) linhas.push(atual);
  if (linhas.length > max) { linhas.length = max; linhas[max - 1] = linhas[max - 1].replace(/.{0,2}$/, "…"); }
  return linhas;
}

/** Legenda de filme na base: quem fala e a frase, que se escreve sozinha. As linhas já nascem quebradas (nada pula). */
export const Legenda: React.FC<{ quem: string; cor: string; texto: string; t: number; x?: number; largura?: number }> = ({ quem, cor, texto, t, x = 300, largura = 950 }) => {
  // frase longa não é cortada: a letra diminui e ganha a terceira linha
  const cabe = quebra(texto, Math.floor(largura / 10), 99).length <= 2, tam = cabe ? 19 : 15.5, linhas = quebra(texto, Math.floor(largura / (cabe ? 10 : 8.1)), cabe ? 2 : 3);
  let resta = Math.floor(t * 1.8);
  const wq = quem.length * 11 + 26;
  return (
    <g>
      <rect x={0} y={326} width={1280} height={74} fill="#05070f" opacity={0.97} />
      <rect x={0} y={326} width={1280} height={2} fill={cor} opacity={0.8} />
      <g transform={`translate(${x} 320) scale(${estala(fase(t, 0, 10))})`}>
        <rect x={0} y={-11} width={wq} height={23} rx={5} fill={cor} stroke={LINHA} strokeWidth={2} />
        <text x={wq / 2} y={5} textAnchor="middle" {...fonteDe(quem, 11)} fill="#fff">{quem}</text>
      </g>
      {linhas.map((l, k) => {
        const v = l.slice(0, Math.max(0, resta)); resta -= l.length;
        return <text key={k} x={x} y={cabe ? 357 + k * 25 : 351 + k * 19.5} fontFamily={SANS} fontSize={tam} fontWeight={500} fill="#f8fafc">{v}</text>;
      })}
    </g>
  );
};
