// A estada em Polifemo (o DEV): uma história só, do começo ao fim, repartida pelo tempo que o DEV ficar aberto.
import React from "react";

export const JANELA = 1800;                   // segundos do DEV quando o Zeus ainda não disse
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

// ── o roteiro ── cada momento diz só o que muda; o resto continua como estava
type Elenco = [number, number, Gesto][];                 // os 4 gregos (o primeiro é Odisseu): x, y, o que faz
type Estado = {
  g: Elenco;
  praia: boolean;
  c: [number, number, number, number];                   // ciclope: x, y, inclinação, braço
  olho: Olho; bravo: boolean; porta: number;
  estaca?: [number, number]; brasa: boolean; vinho?: [number, number];
  ov: [number, number][]; levam: boolean; barco: number;
};
type Momento = [string, Partial<Estado>, string?, number?, number?];   // legenda, mudança, fala, x e y da fala

const em = (y: number, gesto: Gesto, ...xs: number[]): Elenco => xs.map((x, k) => [x, y - (k % 2) * 3, gesto]);
const FORA = 420;                                        // fora do palco

const INICIO: Estado = { g: em(178, "parado", 18, 30, 42, 54), praia: true, c: [FORA, 198, 0, 0], olho: "aberto", bravo: false, porta: 0, brasa: false, ov: [[FORA, 194], [FORA, 186], [FORA, 194]], levam: false, barco: 0 };

const ROTEIRO: [string, Momento[]][] = [
  ["A ilha dos ciclopes", [
    ["O navio encosta na praia", { barco: 1, g: em(176, "parado", 30, 46, 58, 20) }, "terra!", 60, 140],
    ["Saltam na areia", { g: em(188, "anda", 108, 90, 74, 58) }],
    ["Sobem pelo bosque", { g: em(186, "anda", 176, 152, 130, 104) }, "que ilha verde", 150, 120],
    ["Param à sombra para descansar", { g: em(188, "come", 184, 158, 130, 108) }],
    ["Acham pegadas enormes", { g: em(190, "treme", 214, 188, 164, 140) }, "que pé é esse?", 190, 130],
    ["Descobrem uma caverna", { g: em(192, "parado", 268, 242, 218, 194) }, "uma caverna!", 230, 104],
  ]],
  ["Dentro da caverna", [
    ["Entram devagar", { praia: false, g: em(194, "anda", 236, 262, 284, 304), ov: [[180, 194], [222, 186], [160, 184]] }],
    ["Olham as prateleiras", { g: em(194, "parado", 40, 70, 100, 130) }, "quanto queijo!", 90, 130],
    ["Acendem o fogo", { g: em(194, "empurra", 86, 66, 150, 40) }],
    ["Comem o queijo do dono", { g: em(194, "come", 86, 58, 160, 30) }, "que queijo bom", 90, 140],
    ["Brincam com as ovelhas", { g: em(194, "parado", 156, 196, 236, 60), ov: [[196, 194], [244, 186], [136, 184]] }],
    ["Odisseu quer conhecer o dono", { g: em(194, "parado", 120, 70, 48, 26) }, "vamos esperar", 122, 140],
  ]],
  ["Polifemo chega", [
    ["O chão treme", { g: em(194, "treme", 100, 70, 48, 26) }, "BUM... BUM...", 280, 120],
    ["Um gigante aparece na porta", { c: [300, 198, 0, 0], ov: [[232, 194], [262, 186], [200, 184]] }],
    ["Ele rola a pedra e fecha a saída", { porta: 1, c: [258, 198, 0, 16] }],
    ["Vai ordenhar as ovelhas", { c: [196, 206, 8, 0], ov: [[150, 194], [244, 186], [176, 184]] }],
    ["Enxerga os visitantes", { c: [206, 198, 0, 0], bravo: true, g: em(194, "treme", 62, 44, 30, 16) }, "QUEM ESTÁ AÍ?", 214, 34],
    ["Odisseu responde com cuidado", { bravo: false, g: [[104, 194, "parado"], [44, 191, "treme"], [30, 194, "treme"], [16, 191, "treme"]] }, "viemos em paz", 110, 140],
  ]],
  ["O vinho", [
    ["Odisseu busca o odre", { g: [[40, 194, "anda"], [62, 191, "parado"], [30, 194, "parado"], [16, 191, "parado"]], vinho: [56, 176], c: [214, 198, 0, 0] }],
    ["Oferece a primeira taça", { g: [[142, 196, "empurra"], [62, 191, "parado"], [30, 194, "parado"], [16, 191, "parado"]], vinho: [160, 172] }, "prove este vinho", 140, 140],
    ["O ciclope bebe e pede mais", { vinho: [180, 118], c: [214, 198, 0, 8], olho: "pesado" }, "mais!", 214, 34],
    ["Pergunta o nome do visitante", { vinho: [160, 172] }, "qual é o teu nome?", 214, 34],
    ["“Ninguém”, responde Odisseu", {}, "Ninguém", 126, 140],
    ["O gigante cai no sono", { c: [220, 214, 24, 0], olho: "fechado", vinho: undefined }, "Z z z...", 270, 60],
  ]],
  ["A estaca", [
    ["Acham um tronco de oliveira", { estaca: [70, 186], g: [[96, 194, "empurra"], [44, 191, "empurra"], [30, 194, "parado"], [16, 191, "parado"]] }],
    ["Afiam a ponta", { g: [[128, 194, "empurra"], [44, 191, "empurra"], [76, 196, "empurra"], [16, 191, "parado"]] }, "afiem bem", 90, 140],
    ["Endurecem a ponta no fogo", { estaca: [82, 182], brasa: true, g: em(196, "empurra", 40, 56, 72, 26) }],
    ["Erguem a estaca juntos", { estaca: [104, 112], g: em(196, "empurra", 90, 68, 112, 46) }, "um, dois, três...", 100, 76],
    ["Cravam no olho", { estaca: [172, 96], olho: "cego", bravo: true, c: [232, 198, 0, 22], g: em(196, "empurra", 156, 134, 178, 112) }, "AAAH!", 232, 34],
    ["Os vizinhos perguntam quem foi", { estaca: undefined, brasa: false, c: [240, 198, -8, 18], g: em(194, "treme", 70, 52, 88, 34) }, "NINGUÉM me cegou!", 232, 34],
  ]],
  ["A fuga", [
    ["Escondem-se e esperam o dia", { bravo: false, c: [248, 210, 10, 0], g: em(194, "parado", 62, 46, 30, 14) }, "amanhã, nas ovelhas", 92, 140],
    ["Amarram-se por baixo delas", { levam: true, g: em(194, "parado", -40, -40, -40, -40), ov: [[60, 194], [102, 188], [144, 194]] }],
    ["O ciclope abre a porta", { porta: 0, c: [292, 214, 0, -8] }, "vão pastar", 250, 60],
    ["Passam por baixo da mão dele", { ov: [[222, 194], [266, 188], [310, 194]] }, "passa, ovelhinha...", 222, 60],
    ["Correm para a praia", { praia: true, levam: false, c: [FORA, 198, 0, 0], ov: [[FORA, 194], [FORA, 188], [FORA, 194]], g: em(188, "anda", 130, 108, 86, 64) }, "corram!", 130, 130],
    ["Zarpam: a ilha ficou para trás", { g: em(176, "parado", 30, 46, 58, 20), barco: 0 }, "Ninguém manda lembranças", 120, 100],
  ]],
];

export const MOMENTOS = ROTEIRO.flatMap(([ato, ms], n) => ms.map((m) => ({ ato, n, m })));
// o estado no fim de cada momento, acumulando as mudanças
const ESTADOS = MOMENTOS.reduce<Estado[]>((lista, { m }) => [...lista, { ...lista[lista.length - 1], ...m[1] }], [INICIO]);
const PASSO = 150;                            // em 5 s todos chegam ao lugar; depois vivem o momento

const Palco: React.FC<{ i: number; t: number; f: number }> = ({ i, t, f }) => {
  const de = ESTADOS[i], para = ESTADOS[i + 1], p = vai(t, 0, PASSO);
  const trocou = de.praia !== para.praia;                // mudou de cenário: ninguém desliza de um para o outro
  const q = trocou ? 1 : p;
  const par = (a: [number, number] | undefined, b: [number, number]) => [mix((a ?? b)[0], b[0], q), mix((a ?? b)[1], b[1], q)];
  const cx = mix(de.c[0], para.c[0], q), cy = mix(de.c[1], para.c[1], q);
  const rebanho = (frente: boolean) => para.praia || para.levam !== frente ? null : para.ov.map((o, k) => { const [x, y] = par(de.ov[k], o); const anda = q < 1 && x !== o[0];
        return <Ovelha key={k} x={x + (anda ? 0 : Math.sin(f / 40 + k * 2) * 4)} y={y} f={f} anda={anda} carrega={para.levam} />; });
  return (
    <g>
      {para.praia ? (
        <g>
          <rect width={340} height={220} fill="#f59e0b" /><rect width={340} height={96} fill="#fb923c" />
          <circle cx={70} cy={60 + (i < 6 ? i * 7 : 0)} r={24} fill="#fde047" />
          <rect y={150} width={78} height={70} fill="#0ea5e9" />
          <path d="M56,152 C110,132 170,160 230,140 C270,128 310,140 340,132 V220 H46 Z" fill="#65a30d" {...L} />
          <g transform={`translate(${mix(de.barco, para.barco, p) * 50 - 50},${Math.sin(f / 12) * 2})`}><path d="M4,166 C16,184 58,184 72,166 Z" fill="#9a5b2e" {...L} /><path d="M38,166 V118 L64,150 H38" fill="#fef3c7" {...L} /></g>
          {[150, 196].map((x) => <g key={x}><path d={`M${x},150 V118`} stroke="#7c4a21" strokeWidth={6} /><circle cx={x + Math.sin(f / 30 + x) * 2} cy={108} r={17} fill="#3f6212" {...L} /></g>)}
          <path d="M250,190 V104 Q295,52 340,92 V190 Z" fill="#78716c" {...L} />
          <path d="M272,190 V140 Q295,108 318,140 V190 Z" fill="#1c1917" />
          {[0, 1, 2].map((k) => { const x = (f * 0.5 + k * 130) % 380 - 20; return <path key={k} d={`M${x},${34 + k * 12} q5,${-4 - Math.sin(f / 5 + k) * 3} 10,0 q5,${-4 - Math.sin(f / 5 + k) * 3} 10,0`} fill="none" stroke={LINHA} strokeWidth={1.6} />; })}
          {i === 4 ? [110, 140, 172, 204].map((x, k) => <ellipse key={x} cx={x} cy={202 + (k % 2) * 8} rx={11} ry={5} fill="#3f6212" />) : null}
        </g>
      ) : <Caverna f={f} porta={mix(de.porta, para.porta, q)} />}
      {rebanho(false)}
      {para.c[0] < FORA || de.c[0] < FORA ? (
        <Ciclope x={cx} y={cy} f={f} olho={p > 0.7 ? para.olho : de.olho} bravo={para.bravo} gira={mix(de.c[2], para.c[2], q)} braco={mix(de.c[3], para.c[3], q) + (para.bravo ? Math.sin(f / 3) * 6 : 0)} />
      ) : null}
      {rebanho(true)}
      {para.g.map((g, k) => {
        const [x, y] = par([de.g[k][0], de.g[k][1]], [g[0], g[1]]);
        const andando = q < 1 && Math.abs(de.g[k][0] - g[0]) > 3;
        return <Grego key={k} x={x} y={y} f={f + k * 7} gesto={andando ? "anda" : g[2] === "anda" ? "parado" : g[2]} chefe={k === 0} />;
      })}
      {para.estaca ? (() => { const [x, y] = par(de.estaca, para.estaca); return (
        <g transform={`translate(${x},${y + Math.sin(f / 6) * 1.5})`}>
          <path d="M-52,0 H34" stroke="#a16207" strokeWidth={8} strokeLinecap="round" />
          <path d="M30,-5 L52,0 L30,5 Z" fill={para.brasa ? "#f97316" : "#a16207"} {...L} />
          {para.brasa ? <circle cx={46} r={9 + Math.sin(f / 2) * 2} fill="#fde047" opacity={0.45} /> : null}
        </g>); })() : null}
      {para.vinho ? (() => { const [x, y] = par(de.vinho, para.vinho); return (
        <g transform={`translate(${x},${y}) rotate(${para.vinho![1] < 140 ? -40 + Math.sin(f / 8) * 8 : 0})`}>
          <path d="M-9,-10 H9 L6,4 Q0,9 -6,4 Z" fill="#d97706" {...L} /><ellipse cy={-10} rx={9} ry={3} fill="#7f1d1d" {...L} />
        </g>); })() : null}
    </g>
  );
};

// `q` é o quadro dentro da história e `cada` quantos quadros dura um momento
export const CenaPolifemo: React.FC<{ f: number; q: number; cada: number; dev: number; leva?: number; ambiente: string; aberto?: boolean; x: number; y: number }> = ({ f, q, cada, dev, leva, ambiente, aberto, x, y }) => {
  const i = Math.min(MOMENTOS.length - 1, Math.max(0, Math.floor(q / cada))), t = Math.max(0, q - i * cada);
  const { ato, n, m: [legenda, , fala, fx = 170, fy = 40] } = MOMENTOS[i];
  return (
    <g transform={`translate(${x},${y})`}>
      <rect x={-5} y={-26} width={350} height={276} rx={14} fill="#0b1224" stroke="#d6c3a0" strokeWidth={3} />
      <text x={6} y={-9} fill="#fb923c" fontSize={12} fontWeight={700}>POLIFEMO · {leva === undefined ? `${dev.toLocaleString("pt-BR")} em dev` : `Zeus liberou ${leva}`}</text>
      <text x={334} y={-9} textAnchor="end" fill={aberto ? "#4ade80" : "#f87171"} fontSize={11} fontWeight={700} fontFamily="ui-monospace, monospace">{ambiente}</text>
      <clipPath id="cena-polifemo"><rect width={340} height={220} rx={8} /></clipPath>
      <g clipPath="url(#cena-polifemo)">
        <Palco i={i} t={t} f={f} />
        {/* a fala volta de tempos em tempos enquanto o momento dura */}
        {fala ? <Balao x={fx} y={fy} texto={fala} ver={t > 60 && (t - 60) % 450 < 210} /> : null}
      </g>
      <text x={2} y={235} fill="#94a3b8" fontSize={10}>Ato {n + 1} · {ato}</text>
      <text x={2} y={247} fill="#f8fafc" fontSize={11} fontWeight={700}>{legenda}</text>
      <rect x={244} y={232} width={96} height={6} rx={3} fill="#334155" />
      <rect x={244} y={232} width={96 * prende((q + 1) / (cada * MOMENTOS.length))} height={6} rx={3} fill="#fbbf24" />
    </g>
  );
};
