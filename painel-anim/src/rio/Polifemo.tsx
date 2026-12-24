// A estada em Polifemo (o DEV), contada em seis atos que se repetem. Tudo sai do quadro `f`.
import React from "react";

export const ATO = 300;                       // cada cena dura 10 s a 30 fps
export const JANELA = 1800;                   // o DEV fica aberto 30 min: 5 min por ato, a cena do ato repetindo
const LINHA = "#0f172a";
const L = { stroke: LINHA, strokeWidth: 2, strokeLinejoin: "round", strokeLinecap: "round" } as const;
const PELE = "#e8b48a";

const prende = (v: number) => Math.min(1, Math.max(0, v));
const vai = (t: number, de: number, ate: number) => { const p = prende((t - de) / (ate - de)); return p * p * (3 - 2 * p); };
const mix = (a: number, b: number, p: number) => a + (b - a) * p;

// um grego inteiro: pernas que andam, braços que mudam conforme o que faz
type Gesto = "anda" | "parado" | "come" | "treme" | "empurra";
const Grego: React.FC<{ x: number; y: number; f: number; gesto?: Gesto; esc?: number; chefe?: boolean }> = ({ x, y, f, gesto = "parado", esc = 1, chefe }) => {
  const passo = gesto === "anda" || gesto === "empurra" ? Math.sin(f / 4) * 6 : 0;
  const tremor = gesto === "treme" ? Math.sin(f * 2.2) * 1.4 : 0;
  const braco = { stroke: PELE, strokeWidth: 3.5, strokeLinecap: "round", fill: "none" } as const;
  const mao = Math.abs(Math.sin(f / 8));
  return (
    <g transform={`translate(${x + tremor},${y - Math.abs(passo) * 0.25}) scale(${esc})`}>
      <path d={`M-3,-8 L${-3 - passo},0 M3,-8 L${3 + passo},0`} stroke="#7c4a21" strokeWidth={3.5} strokeLinecap="round" />
      <path d="M-6,-21 L-8,-7 H8 L6,-21 Z" fill={chefe ? "#1d4ed8" : "#b45309"} {...L} />
      {gesto === "come" ? <><path d={`M-5,-18 L-10,-12 M5,-18 L9,-18 L4,${-23 - mao * 4}`} {...braco} /><path d={`M1,${-25 - mao * 4} l9,-2 l-2,7 Z`} fill="#fde047" {...L} strokeWidth={1.2} /></>
        : gesto === "treme" ? <path d="M-5,-18 L-10,-25 L-4,-28 M5,-18 L10,-25 L4,-28" {...braco} />
        : gesto === "empurra" ? <path d="M-4,-18 L12,-19 M4,-17 L13,-15" {...braco} />
        : <path d={`M-5,-18 L${-10 + passo * 0.6},-10 M5,-18 L${10 - passo * 0.6},-10`} {...braco} />}
      <circle cy={-27} r={6} fill={PELE} {...L} />
      <path d="M-6.5,-28 C-6.5,-37 6.5,-37 6.5,-28 Z" fill="#fbbf24" {...L} />
      <path d="M-4,-35 C-2,-43 7,-42 8,-33" fill="none" stroke={chefe ? "#2563eb" : "#ef4444"} strokeWidth={3} strokeLinecap="round" />
      <circle cx={-2} cy={-26} r={0.9} fill={LINHA} /><circle cx={2.5} cy={-26} r={0.9} fill={LINHA} />
    </g>
  );
};

const Ovelha: React.FC<{ x: number; y: number; f: number; anda?: boolean; carrega?: boolean }> = ({ x, y, f, anda, carrega }) => {
  const p = anda ? Math.sin(f / 4 + x) * 4 : 0;
  return (
    <g transform={`translate(${x},${y - Math.abs(p) * 0.3})`}>
      {carrega ? (                                            // o grego agarrado por baixo
        <g>
          <circle cx={-17} cy={-5} r={5} fill={PELE} {...L} /><path d="M-22,-6 C-22,-13 -12,-13 -12,-6 Z" fill="#fbbf24" {...L} />
          <path d="M-12,-3 H9 L17,2" stroke="#b45309" strokeWidth={6} strokeLinecap="round" fill="none" />
          <path d="M-8,-5 L-10,-16 M5,-5 L8,-16" stroke={PELE} strokeWidth={3} strokeLinecap="round" />
        </g>
      ) : null}
      <path d={`M-10,-8 L${-10 - p},3 M-3,-8 L${-3 + p},3 M6,-8 L${6 - p},3 M12,-8 L${12 + p},3`} stroke={LINHA} strokeWidth={2.6} strokeLinecap="round" />
      {[[-11, -15], [-3, -20], [7, -19], [13, -13], [3, -12], [-7, -10]].map(([cx, cy], k) => <circle key={k} cx={cx} cy={cy} r={8.5} fill="#f8fafc" />)}
      <ellipse cx={19} cy={-20} rx={6.5} ry={7.5} fill="#334155" {...L} />
      <circle cx={21} cy={-22} r={1.3} fill="#f8fafc" />
    </g>
  );
};

// o ciclope: olho aberto, bêbado (pesado), dormindo ou cego
type Olho = "aberto" | "pesado" | "fechado" | "cego";
const Ciclope: React.FC<{ x: number; y: number; f: number; olho?: Olho; gira?: number; bravo?: boolean; braco?: number }> = ({ x, y, f, olho = "aberto", gira = 0, bravo, braco = 0 }) => (
  <g transform={`translate(${x},${y + Math.sin(f / 14) * 1.2}) rotate(${gira})`}>
    <path d="M-22,0 L-26,-26 M22,0 L26,-26" stroke="#a8765a" strokeWidth={17} strokeLinecap="round" />
    <path d="M-34,-24 C-44,-70 -28,-92 0,-92 C28,-92 44,-70 34,-24 Z" fill="#c4977a" {...L} />
    <path d="M-30,-42 L30,-30 L32,-22 H-33 Z" fill="#7c4a21" {...L} />
    <path d={`M-30,-78 Q-52,-58 ${-46 - braco},${-34 - braco}`} fill="none" stroke="#c4977a" strokeWidth={14} strokeLinecap="round" />
    <path d={`M30,-78 Q52,-58 ${46 + braco},${-34 - braco}`} fill="none" stroke="#c4977a" strokeWidth={14} strokeLinecap="round" />
    <circle cy={-108} r={28} fill="#c4977a" {...L} />
    <path d="M-28,-114 C-24,-142 24,-142 28,-114 C16,-130 -16,-130 -28,-114 Z" fill="#4a2f1d" {...L} />
    {olho === "aberto" || olho === "pesado" ? (
      <>
        <ellipse cy={-113} rx={12} ry={olho === "pesado" ? 5 : 10} fill="#f8fafc" {...L} />
        <circle cx={Math.sin(f / 20) * 3} cy={-113} r={olho === "pesado" ? 3 : 4.5} fill={LINHA} />
      </>
    ) : olho === "fechado" ? <path d="M-12,-112 Q0,-104 12,-112" fill="none" stroke={LINHA} strokeWidth={3} strokeLinecap="round" />
      : <path d="M-9,-120 L9,-105 M9,-120 L-9,-105" stroke="#b91c1c" strokeWidth={5} strokeLinecap="round" />}
    <path d={bravo ? "M-13,-92 Q0,-80 13,-92 Z" : "M-9,-93 Q0,-88 9,-93"} fill={bravo ? "#450a0a" : "none"} stroke={LINHA} strokeWidth={2.5} />
    {olho === "pesado" ? <><circle cx={-17} cy={-101} r={5} fill="#f87171" opacity={0.7} /><circle cx={17} cy={-101} r={5} fill="#f87171" opacity={0.7} /></> : null}
  </g>
);

const Balao: React.FC<{ x: number; y: number; texto: string; ver: boolean }> = ({ x, y, texto, ver }) => ver ? (
  <g transform={`translate(${x},${y})`}>
    <rect x={-texto.length * 3.4 - 7} y={-14} width={texto.length * 6.8 + 14} height={20} rx={9} fill="#fef3c7" {...L} />
    <text textAnchor="middle" fontSize={11} fontWeight={700} fill={LINHA}>{texto}</text>
  </g>
) : null;

const Fogo: React.FC<{ x: number; y: number; f: number }> = ({ x, y, f }) => (
  <g transform={`translate(${x},${y})`}>
    <ellipse cy={-6} rx={30 + Math.sin(f / 3) * 3} ry={20} fill="#f97316" opacity={0.18} />
    <path d="M-13,0 L13,-5 M-13,-5 L13,0" stroke="#7c4a21" strokeWidth={5} strokeLinecap="round" />
    <path d={`M-9,-4 Q-12,${-16 - Math.sin(f / 3) * 4} -2,-13 Q0,${-30 - Math.sin(f / 4) * 5} 4,-14 Q13,${-20 + Math.sin(f / 2) * 3} 9,-4 Z`} fill="#fb923c" />
    <path d={`M-4,-4 Q0,${-19 - Math.sin(f / 2.5) * 4} 5,-4 Z`} fill="#fde047" />
  </g>
);

// o fundo de dentro da caverna: estalactites, queijos e o cercado
const Caverna: React.FC<{ f: number; porta?: number }> = ({ f, porta = 0 }) => (
  <g>
    <rect width={340} height={220} fill="#2b1d16" />
    <path d="M0,0 H340 V40 L312,18 L292,54 L262,20 L230,34 L208,12 L170,44 L150,16 L112,30 L88,58 L66,18 L34,42 L0,22 Z" fill="#17100c" />
    <path d="M262,196 V104 Q298,62 334,104 V196 Z" fill="#7dd3fc" />
    <circle cx={mix(372, 298, porta)} cy={152} r={48} fill="#8b7d6b" {...L} />
    <rect y={194} width={340} height={26} fill="#3f2d20" />
    {[0, 1].map((n) => <path key={n} d={`M10,${62 + n * 30} H96`} stroke="#7c4a21" strokeWidth={4} />)}
    {[[22, 54], [46, 54], [72, 54], [30, 84], [62, 84]].map(([x, y], k) => <g key={k}><ellipse cx={x} cy={y} rx={10} ry={7} fill="#fde047" {...L} /><circle cx={x - 3} cy={y} r={1.6} fill="#ca8a04" /><circle cx={x + 4} cy={y - 2} r={1.2} fill="#ca8a04" /></g>)}
    <Fogo x={120} y={196} f={f} />
  </g>
);

const atos: [string, (t: number, f: number) => React.ReactNode][] = [
  ["Desembarcam e exploram a ilha", (t, f) => (
    <g>
      <rect width={340} height={220} fill="#f59e0b" /><rect width={340} height={96} fill="#fb923c" />
      <circle cx={70} cy={mix(70, 96, t / ATO)} r={24} fill="#fde047" />
      <rect y={150} width={78} height={70} fill="#0ea5e9" />
      <path d="M56,152 C110,132 170,160 230,140 C270,128 310,140 340,132 V220 H46 Z" fill="#65a30d" {...L} />
      <path d="M4,166 C16,184 58,184 72,166 Z" fill="#9a5b2e" {...L} /><path d="M38,166 V118 L64,150 H38" fill="#fef3c7" {...L} />
      {[150, 196].map((x) => <g key={x}><path d={`M${x},150 V118`} stroke="#7c4a21" strokeWidth={6} /><circle cx={x} cy={108} r={17} fill="#3f6212" {...L} /></g>)}
      <path d="M250,190 V104 Q295,52 340,92 V190 Z" fill="#78716c" {...L} />
      <path d="M272,190 V140 Q295,108 318,140 V190 Z" fill="#1c1917" />
      {[0, 1, 2, 3].map((k) => { const p = vai(t, 20 + k * 22, 230 + k * 18); return <Grego key={k} x={mix(50, 262 - k * 24, p)} y={mix(176, 192 - k * 2, p)} f={f + k * 5} gesto={p > 0 && p < 1 ? "anda" : "parado"} chefe={k === 0} />; })}
      <Balao x={222} y={104} texto="uma caverna!" ver={t > 225} />
    </g>
  )],
  ["Na caverna: queijo e ovelhas", (t, f) => (
    <g>
      <Caverna f={f} />
      {[0, 1, 2].map((k) => <Ovelha key={k} x={172 + k * 40} y={194 - (k % 2) * 8} f={f} />)}
      {[0, 1, 2].map((k) => { const p = vai(t, 10 + k * 20, 90 + k * 20); return <Grego key={k} x={mix(300, 34 + k * 30, p)} y={194} f={f + k * 9} gesto={p < 1 ? "anda" : "come"} chefe={k === 0} />; })}
      <Balao x={96} y={140} texto="que queijo bom" ver={t > 130 && t < 260} />
    </g>
  )],
  ["Polifemo chega e fecha a porta", (t, f) => {
    const chega = vai(t, 0, 110);
    return (
      <g>
        <Caverna f={f} porta={vai(t, 120, 190)} />
        <g transform={`translate(0,${t < 110 ? Math.abs(Math.sin(f / 5)) * -5 : 0})`}><Ciclope x={mix(380, 206, chega)} y={198} f={f} bravo={t > 190} braco={t > 120 && t < 190 ? 14 : 0} /></g>
        {[0, 1, 2].map((k) => <Grego key={k} x={mix(150 - k * 24, 26 + k * 20, vai(t, 70, 130))} y={195} f={f + k * 9} gesto={t > 70 && t < 130 ? "anda" : "treme"} chefe={k === 0} />)}
        <Balao x={214} y={34} texto="QUEM ESTÁ AÍ?" ver={t > 195} />
      </g>
    );
  }],
  ["Odisseu oferece o vinho", (t, f) => {
    const bebe = vai(t, 80, 130), dorme = vai(t, 210, 260);
    return (
      <g>
        <Caverna f={f} porta={1} />
        <Ciclope x={212} y={198 + dorme * 16} f={f} olho={t > 245 ? "fechado" : t > 130 ? "pesado" : "aberto"} gira={dorme * 24} braco={bebe * (1 - dorme) * 10} />
        <Grego x={mix(36, 140, vai(t, 0, 60))} y={196} f={f} gesto={t < 60 ? "anda" : "empurra"} chefe />
        {t < 210 ? (
          <g transform={`translate(${mix(mix(54, 156, vai(t, 0, 60)), 172, bebe)},${mix(176, 118, bebe)}) rotate(${bebe * -40})`}>
            <path d="M-9,-10 H9 L6,4 Q0,9 -6,4 Z" fill="#d97706" {...L} /><ellipse cy={-10} rx={9} ry={3} fill="#7f1d1d" {...L} />
          </g>
        ) : null}
        {[0, 1].map((k) => <Grego key={k} x={24 + k * 22} y={195} f={f + k * 9} />)}
        <Balao x={214} y={26} texto="qual é o teu nome?" ver={t > 120 && t < 165} />
        <Balao x={126} y={140} texto="Ninguém" ver={t > 165 && t < 225} />
        {t > 245 ? [0, 1, 2].map((k) => { const s = ((t + k * 18) % 54) / 54; return <text key={k} x={262 + s * 26} y={96 - s * 46} fontSize={11 + s * 10} fill="#e0f2fe" fontWeight={700} opacity={1 - s}>Z</text>; }) : null}
      </g>
    );
  }],
  ["A estaca no olho", (t, f) => {
    const ergue = vai(t, 70, 130), fura = vai(t, 150, 172), cego = t > 172;
    const x = mix(mix(96, 92, ergue), 150, fura), y = mix(mix(184, 118, ergue), 92, fura);
    return (
      <g transform={cego && t < 240 ? `translate(${Math.sin(f * 1.9) * 4},0)` : undefined}>
        <Caverna f={f} porta={1} />
        <Ciclope x={232} y={cego ? 198 : 212} f={f} olho={cego ? "cego" : "fechado"} gira={cego ? 0 : 20} bravo={cego} braco={cego ? 16 + Math.sin(f / 3) * 8 : 0} />
        <g transform={`translate(${x + (cego ? -vai(t, 190, 230) * 60 : 0)},${y + (cego ? vai(t, 190, 230) * 70 : 0)}) rotate(${mix(0, -8, ergue)})`}>
          <path d="M-52,0 H34" stroke="#a16207" strokeWidth={8} strokeLinecap="round" />
          <path d="M30,-5 L52,0 L30,5 Z" fill={t > 30 ? "#f97316" : "#a16207"} {...L} />
          {t > 30 && !cego ? <circle cx={46} r={9 + Math.sin(f / 2) * 2} fill="#fde047" opacity={0.45} /> : null}
        </g>
        {[0, 1, 2].map((k) => <Grego key={k} x={mix(44 + k * 24, 80 + k * 24, fura) - (cego ? vai(t, 180, 230) * 55 : 0)} y={196} f={f + k * 7} gesto={t < 180 ? "empurra" : "treme"} chefe={k === 2} />)}
        {cego && t < 186 ? <path d="M222,82 l-20,-12 M224,96 l-24,4 M238,76 l2,-22" stroke="#fde047" strokeWidth={4} strokeLinecap="round" /> : null}
        <Balao x={232} y={34} texto="NINGUÉM me cegou!" ver={t > 200} />
      </g>
    );
  }],
  ["Fogem agarrados às ovelhas", (t, f) => (
    <g>
      <Caverna f={f} porta={1 - vai(t, 0, 50)} />
      {[0, 1, 2, 3].map((k) => { const p = vai(t, 50 + k * 34, 180 + k * 34); return <Ovelha key={k} x={mix(30 + k * 34, 372, p)} y={198 - (k % 2) * 5} f={f} anda={p > 0 && p < 1} carrega />; })}
      <Ciclope x={292} y={214} f={f} olho="cego" braco={-8 + Math.sin(f / 9) * 8} />
      <Balao x={222} y={60} texto="passa, ovelhinha..." ver={t > 90 && t < 230} />
    </g>
  )],
];

export const CenaPolifemo: React.FC<{ f: number; dev: number; ambiente: string; aberto?: boolean; resta?: number; x: number; y: number }> = ({ f, dev, ambiente, aberto, resta, x, y }) => {
  // com o DEV aberto o ato segue o cronômetro; fechado, a história passa em 1 min
  const n = resta === undefined ? Math.floor(f / ATO) % atos.length : Math.min(atos.length - 1, Math.max(0, Math.floor(((JANELA - resta) * atos.length) / JANELA)));
  const t = f % ATO;
  const [titulo, cena] = atos[n];
  return (
    <g transform={`translate(${x},${y})`}>
      <rect x={-5} y={-26} width={350} height={272} rx={14} fill="#0b1224" stroke="#d6c3a0" strokeWidth={3} />
      <text x={6} y={-9} fill="#fb923c" fontSize={12} fontWeight={700}>POLIFEMO · {dev.toLocaleString("pt-BR")} em dev</text>
      <text x={334} y={-9} textAnchor="end" fill={aberto ? "#4ade80" : "#f87171"} fontSize={11} fontWeight={700} fontFamily="ui-monospace, monospace">{ambiente}</text>
      <clipPath id="cena-polifemo"><rect width={340} height={220} rx={8} /></clipPath>
      <g clipPath="url(#cena-polifemo)">
        {cena(t, f)}
        <rect width={340} height={220} fill="#0b1224" opacity={1 - Math.min(prende(t / 12), prende((ATO - t) / 12))} />
      </g>
      <text x={6} y={237} fill="#f8fafc" fontSize={12} fontWeight={700}>{n + 1}. {titulo}</text>
      {atos.map((_, k) => <circle key={k} cx={264 + k * 14} cy={233} r={4.5} fill={k === n ? "#fbbf24" : "#334155"} />)}
    </g>
  );
};
