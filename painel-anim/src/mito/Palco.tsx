import React, { useId, useRef } from "react";
import { useCurrentFrame } from "remotion";

// Cenário comum das cenas mitológicas, no formato da Fila de IA do Gateway: tudo é função do quadro do Player.
// Traço grosso e sombra chapada, como o Cérbero da fila.

export const W = 1280, H = 400, FPS = 30;
export const PISO = 352;                       // linha do chão (pés dos personagens)
export const LINHA = "#06030c";
export const OURO = "#f2c94c";
export const MARMORE = "#efe6d6", MARMORE_SOMBRA = "#cbbfa9";
export const PX = '"Press Start 2P", ui-monospace, monospace';
export const SANS = 'Inter, ui-sans-serif, system-ui, sans-serif';

export type Humor = "dia" | "tarde" | "noite" | "tempestade";
const CEUS: Record<Humor, [string, string]> = {
  dia: ["#7cc4f2", "#d9f0ff"],
  tarde: ["#f29a6b", "#ffe1b8"],
  noite: ["#141238", "#3a2d6b"],
  tempestade: ["#2b2f3c", "#59607a"],
};

/** Quadros desde que `chave` mudou. Guarda o quadro da mudança; se o Player der a volta, recomeça. */
export function useDesde(chave: string | number | boolean): number {
  const f = useCurrentFrame();
  const r = useRef<{ chave: string | number | boolean; em: number } | null>(null);
  if (r.current === null || r.current.chave !== chave || f < r.current.em) r.current = { chave, em: f };
  return f - r.current.em;
}

const suave = (k: number) => { const c = Math.min(1, Math.max(0, k)); return c * c * (3 - 2 * c); };

/** Anda até `alvo` em vez de pular: guarda de onde saiu e quando; devolve a posição, se está andando e para onde olha. */
export function useAndar(alvo: number, pxPorQuadro = 6): { x: number; andando: boolean; esquerda: boolean } {
  const f = useCurrentFrame();
  const r = useRef<{ de: number; para: number; em: number; dur: number } | null>(null);
  const pos = (s: { de: number; para: number; em: number; dur: number }) => s.de + (s.para - s.de) * suave((f - s.em) / s.dur);
  if (r.current === null || f < r.current.em) r.current = { de: alvo, para: alvo, em: f, dur: 1 };
  else if (r.current.para !== alvo) {
    const de = pos(r.current);
    r.current = { de, para: alvo, em: f, dur: Math.max(12, Math.abs(alvo - de) / pxPorQuadro) };
  }
  const s = r.current;
  return { x: pos(s), andando: f - s.em < s.dur && s.de !== s.para, esquerda: s.para < s.de };
}

export const Ceu: React.FC<{ humor: Humor }> = ({ humor }) => {
  const id = "ceu" + useId().replace(/[^a-zA-Z0-9]/g, "");
  const [a, b] = CEUS[humor];
  const f = useCurrentFrame();
  return (
    <g>
      <defs>
        <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={a} />
          <stop offset="1" stopColor={b} />
        </linearGradient>
      </defs>
      <rect x={0} y={0} width={W} height={H} fill={`url(#${id})`} />
      {humor === "noite" ? Array.from({ length: 28 }, (_, k) => (
        <circle key={k} cx={(k * 157) % W} cy={18 + ((k * 61) % 150)} r={k % 3 ? 1.4 : 2.2} fill="#fff"
          opacity={0.35 + 0.45 * Math.abs(Math.sin(f / 25 + k))} />
      )) : null}
      {humor === "tempestade" && f % 150 < 4 ? <rect x={0} y={0} width={W} height={H} fill="#fff" opacity={0.35} /> : null}
    </g>
  );
};

export const Nuvens: React.FC<{ cor?: string; n?: number }> = ({ cor = "#fff", n = 4 }) => {
  const f = useCurrentFrame();
  return (
    <g opacity={0.85}>
      {Array.from({ length: n }, (_, k) => {
        const x = ((k * 340 + f * (0.25 + k * 0.08)) % (W + 260)) - 130;
        const y = 40 + ((k * 53) % 90);
        const s = 0.7 + (k % 3) * 0.25;
        return (
          <g key={k} transform={`translate(${x} ${y}) scale(${s})`}>
            <ellipse cx={0} cy={0} rx={56} ry={20} fill={cor} />
            <ellipse cx={-30} cy={-10} rx={30} ry={20} fill={cor} />
            <ellipse cx={22} cy={-16} rx={34} ry={24} fill={cor} />
          </g>
        );
      })}
    </g>
  );
};

/** Chão de mármore, com o rejunte em perspectiva. */
export const Chao: React.FC<{ cor?: string }> = ({ cor = MARMORE }) => (
  <g>
    <rect x={0} y={PISO} width={W} height={H - PISO} fill={cor} />
    <rect x={0} y={PISO} width={W} height={6} fill={MARMORE_SOMBRA} />
    {Array.from({ length: 17 }, (_, k) => {
      const x = k * 80;
      return <line key={k} x1={x} y1={PISO + 6} x2={x + (x - W / 2) * 0.25} y2={H} stroke={MARMORE_SOMBRA} strokeWidth={2} />;
    })}
    <line x1={0} y1={PISO} x2={W} y2={PISO} stroke={LINHA} strokeWidth={3} />
  </g>
);

/** Coluna grega com os pés no chão. */
export const Coluna: React.FC<{ x: number; h?: number; quebrada?: boolean }> = ({ x, h = 230, quebrada = false }) => {
  const topo = PISO - h;
  return (
    <g>
      <rect x={x - 20} y={topo + 16} width={40} height={h - 28} fill={MARMORE} stroke={LINHA} strokeWidth={3} />
      {[-10, 0, 10].map((d) => <line key={d} x1={x + d} y1={topo + 20} x2={x + d} y2={PISO - 14} stroke={MARMORE_SOMBRA} strokeWidth={3} />)}
      <rect x={x + 6} y={topo + 16} width={14} height={h - 28} fill={MARMORE_SOMBRA} opacity={0.5} />
      <rect x={x - 28} y={PISO - 14} width={56} height={14} fill={MARMORE} stroke={LINHA} strokeWidth={3} />
      {quebrada
        ? <polygon points={`${x - 20},${topo + 16} ${x - 6},${topo + 4} ${x + 4},${topo + 14} ${x + 20},${topo + 2} ${x + 20},${topo + 16}`} fill={MARMORE} stroke={LINHA} strokeWidth={3} strokeLinejoin="round" />
        : <g>
            <rect x={x - 32} y={topo} width={64} height={16} fill={MARMORE} stroke={LINHA} strokeWidth={3} />
            <circle cx={x - 26} cy={topo + 8} r={6} fill="none" stroke={LINHA} strokeWidth={2} />
            <circle cx={x + 26} cy={topo + 8} r={6} fill="none" stroke={LINHA} strokeWidth={2} />
          </g>}
    </g>
  );
};

/** Coroa de louro (centro em x,y; raio r). */
export const Louro: React.FC<{ x: number; y: number; r?: number; cor?: string }> = ({ x, y, r = 30, cor = "#3f9b5a" }) => (
  <g transform={`translate(${x} ${y})`}>
    {Array.from({ length: 14 }, (_, k) => {
      const lado = k < 7 ? -1 : 1, i = k % 7;
      const a = Math.PI / 2 + lado * (0.35 + i * 0.36);
      return <ellipse key={k} cx={Math.cos(a) * r} cy={Math.sin(a) * r} rx={r * 0.26} ry={r * 0.11} fill={cor} stroke={LINHA} strokeWidth={1.5}
        transform={`rotate(${(a * 180) / Math.PI + 90 * lado} ${Math.cos(a) * r} ${Math.sin(a) * r})`} />;
    })}
  </g>
);

/** Placa do personagem, no alto à esquerda: nome do mito e o papel dele no Falador. */
export const Placa: React.FC<{ nome: string; papel: string; cor: string; x?: number }> = ({ nome, papel, cor, x = 24 }) => (
  <g transform={`translate(${x} 22)`}>
    <rect x={0} y={0} width={Math.max(260, papel.length * 9 + 40)} height={62} rx={10} fill="#fffaf0" stroke={LINHA} strokeWidth={3} />
    <rect x={0} y={0} width={10} height={62} rx={4} fill={cor} stroke={LINHA} strokeWidth={3} />
    <text x={24} y={28} fontFamily={PX} fontSize={15} fill={LINHA}>{nome.toUpperCase()}</text>
    <text x={24} y={50} fontFamily={SANS} fontSize={15} fill="#4b4453">{papel}</text>
  </g>
);

/** Balão de fala que se escreve letra a letra desde que a frase mudou. */
export const Fala: React.FC<{ texto: string; x: number; y: number; largura?: number; cor?: string }> = ({ texto, x, y, largura = 420, cor = "#fffaf0" }) => {
  const d = useDesde(texto);
  const n = Math.min(texto.length, Math.floor(d * 1.6));
  const visivel = texto.slice(0, n);
  const porLinha = Math.floor(largura / 9.2);
  const linhas: string[] = [];
  let atual = "";
  for (const p of visivel.split(" ")) {
    if ((atual + " " + p).trim().length > porLinha) { linhas.push(atual); atual = p; } else atual = (atual + " " + p).trim();
  }
  if (atual) linhas.push(atual);
  const h = 22 + Math.max(1, Math.ceil(texto.length / porLinha)) * 20;
  return (
    <g transform={`translate(${x} ${y})`}>
      <rect x={0} y={0} width={largura} height={h} rx={14} fill={cor} stroke={LINHA} strokeWidth={3} />
      <polygon points={`30,${h - 2} 54,${h - 2} 26,${h + 22}`} fill={cor} stroke={LINHA} strokeWidth={3} strokeLinejoin="round" />
      <rect x={28} y={h - 5} width={28} height={6} fill={cor} />
      {linhas.map((l, k) => <text key={k} x={16} y={30 + k * 20} fontFamily={SANS} fontSize={16} fill={LINHA}>{l}</text>)}
    </g>
  );
};

/** Número grande com rótulo (canto de baixo), para os dados reais da aba. */
export const Numero: React.FC<{ x: number; y: number; valor: string; rotulo: string; cor?: string }> = ({ x, y, valor, rotulo, cor = LINHA }) => (
  <g transform={`translate(${x} ${y})`}>
    <rect x={-10} y={-34} width={Math.max(120, valor.length * 22, rotulo.length * 6.8) + 20} height={58} rx={10} fill="#fffaf0" stroke={LINHA} strokeWidth={3} opacity={0.95} />
    <text x={0} y={0} fontFamily={PX} fontSize={22} fill={cor}>{valor}</text>
    <text x={0} y={18} fontFamily={SANS} fontSize={12} fill="#4b4453">{rotulo}</text>
  </g>
);
