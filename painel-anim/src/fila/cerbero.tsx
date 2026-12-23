import React from "react";

// O guardião da cancela: um Cérbero em estilo anime (pedido do Felipe, 03/12/2026: "esse foguinho não dá medo pra
// ninguém na fila"). Diferente de propósito dos bonequinhos fofos: traço grosso, sombra chapada (cel shading),
// olhos vermelhos brilhando, crina espetada, coleira de espinhos e cauda de fogo roxo.
// Origem nos pés (0,0), y para cima negativo. A placa (SIGA/AGUARDE/PARE/LIVRE) fica no chão, entre as patas.

export type PoseCerbero = "normal" | "oculos" | "feliz" | "dormindo" | "susto";

const PELO = "#33264d", SOMBRA = "#170f27", LUZ = "#5a4686", BRILHO = "#a68cf0", LINHA = "#06030c";
const OLHO = "#ff2448", COLEIRA = "#b3132b", ESPETO = "#f2c94c";
const FOGO = ["#8a2be2", "#ff2f7d", "#ffd6f2"];
const PX = '"Press Start 2P", monospace';

type Expr = { olhos: "bravo" | "feliz" | "dormindo" | "susto"; boca: "fechada" | "rosna" | "lingua"; oculos?: boolean };

// cabeça de lobo de frente, ~70 de largura, centro no meio da cara
const Cabeca: React.FC<{ e: Expr; f: number; brilho: number }> = ({ e, f, brilho }) => {
  const crina = Array.from({ length: 11 }, (_, k) => {
    const a = Math.PI * (0.92 + (k / 10) * 1.16), r = k % 2 ? 34 : 50;
    return `${Math.cos(a) * r},${Math.sin(a) * r - 4}`;
  }).join(" ");
  const olho = (d: number) => {
    if (e.olhos === "dormindo") return <path d={`M${d * 24},-4 q${-d * 8},6 ${-d * 16},0`} fill="none" stroke={LINHA} strokeWidth={3.5} strokeLinecap="round" />;
    if (e.olhos === "feliz") return <path d={`M${d * 24},-1 l${-d * 8},-8 l${-d * 8},8`} fill="none" stroke={LINHA} strokeWidth={4} strokeLinecap="round" strokeLinejoin="round" />;
    if (e.olhos === "susto") return <g><ellipse cx={d * 16} cy={-5} rx={8} ry={9} fill="#fff" stroke={LINHA} strokeWidth={2.5} /><circle cx={d * 16} cy={-5} r={2.6} fill={OLHO} /></g>;
    // bravo: olho rasgado de anime, brilhando, pupila em fenda
    const pts = `${d * 27},-11 ${d * 8},-5 ${d * 11},3 ${d * 25},0`;
    return (
      <g>
        <polygon points={pts} fill={OLHO} opacity={0.35 * brilho} transform={`translate(${d * 17} -3) scale(1.7) translate(${-d * 17} 3)`} />
        <polygon points={pts} fill={OLHO} stroke={LINHA} strokeWidth={2} strokeLinejoin="round" />
        <polygon points={`${d * 22},-8 ${d * 13},-5 ${d * 14},-2 ${d * 21},-3`} fill="#ffd84a" opacity={0.85} />
        <line x1={d * 17} y1={-8} x2={d * 17} y2={1} stroke={LINHA} strokeWidth={2.6} strokeLinecap="round" />
        <circle cx={d * 21} cy={-7} r={1.8} fill="#fff" />
      </g>
    );
  };
  return (
    <g>
      <polygon points={crina} fill={SOMBRA} stroke={LINHA} strokeWidth={3} strokeLinejoin="round" />
      {/* orelhas */}
      {[-1, 1].map((d) => <g key={d}>
        <polygon points={`${d * 30},-10 ${d * 40},${-62 + (e.olhos === "susto" ? -8 : 0)} ${d * 10},-28`} fill={PELO} stroke={LINHA} strokeWidth={3} strokeLinejoin="round" />
        <polygon points={`${d * 28},-16 ${d * 35},-50 ${d * 16},-28`} fill={FOGO[1]} opacity={0.75} />
      </g>)}
      {/* tufos das bochechas */}
      {[-1, 1].map((d) => <polygon key={`b${d}`} points={`${d * 30},-8 ${d * 46},2 ${d * 30},4 ${d * 42},16 ${d * 24},14`} fill={PELO} stroke={LINHA} strokeWidth={2.5} strokeLinejoin="round" />)}
      {/* crânio + sombra chapada + brilho */}
      <polygon points="-32,-8 -24,-30 0,-36 24,-30 32,-8 26,14 0,22 -26,14" fill={PELO} stroke={LINHA} strokeWidth={3.5} strokeLinejoin="round" />
      <polygon points="0,-36 24,-30 32,-8 26,14 0,22 6,-6" fill={SOMBRA} opacity={0.55} />
      <polygon points="-20,-28 -5,-34 -14,-22" fill={BRILHO} />
      <path d="M-31,-9 L-24,-29 L-4,-35" fill="none" stroke={BRILHO} strokeWidth={2.5} strokeLinecap="round" opacity={0.9} />
      {/* marca na testa */}
      <polygon points="0,-30 4,-20 0,-14 -4,-20" fill={FOGO[1]} opacity={0.9} />
      {/* focinho */}
      <polygon points="-13,2 13,2 11,24 0,30 -11,24" fill={LUZ} stroke={LINHA} strokeWidth={2.5} strokeLinejoin="round" />
      <polygon points="-6,19 6,19 0,26" fill={LINHA} /><circle cx={-2} cy={20.5} r={1.3} fill="#fff" />
      {/* sobrancelhas bravas */}
      {e.olhos === "bravo" ? [-1, 1].map((d) => <polygon key={`s${d}`} points={`${d * 30},-20 ${d * 5},-12 ${d * 7},-7 ${d * 29},-14`} fill={LINHA} />) : null}
      {olho(-1)}{olho(1)}
      {e.oculos ? <g>
        {[-1, 1].map((d) => <polygon key={`o${d}`} points={`${d * 34},-14 ${d * 3},-10 ${d * 5},3 ${d * 28},2`} fill="#0b0b10" stroke="#333" strokeWidth={1.5} />)}
        <rect x={-4} y={-11} width={8} height={3} fill="#0b0b10" />
        <line x1={-30 + ((f * 2) % 70)} y1={-12} x2={-26 + ((f * 2) % 70)} y2={1} stroke="#fff" strokeWidth={2} opacity={0.8} />
      </g> : null}
      {/* boca */}
      {e.boca === "fechada"
        ? <g><path d="M-10,28 L0,31 L10,28" fill="none" stroke={LINHA} strokeWidth={2.5} strokeLinejoin="round" />
            <polygon points="-8,28 -4,29 -6,35" fill="#fff" stroke={LINHA} strokeWidth={1} /><polygon points="4,29 8,28 6,35" fill="#fff" stroke={LINHA} strokeWidth={1} /></g>
        : <g>
            <polygon points="-12,24 12,24 8,42 0,47 -8,42" fill="#5a0f1e" stroke={LINHA} strokeWidth={2.5} strokeLinejoin="round" />
            <polygon points="-11,24 -6,24 -8.5,32" fill="#fff" /><polygon points="6,24 11,24 8.5,32" fill="#fff" />
            <polygon points="-6,45 -2,38 2,45" fill="#fff" opacity={0.9} />
            {e.boca === "lingua" ? <ellipse cx={3} cy={48} rx={6} ry={10} fill="#ff7aa8" stroke={LINHA} strokeWidth={2} /> : null}
          </g>}
      {e.olhos === "susto" ? <path d="M34,-30 q5,8 0,12 q-5,-4 0,-12 Z" fill="#9fd8ff" stroke={LINHA} strokeWidth={1.5} /> : null}
    </g>
  );
};

export const Cerbero: React.FC<{ pose: PoseCerbero; f: number; tp: number; placa: { cor: string; texto: string; esc: number; bal: number }; /** as três cabeças latem, bravas */ late?: boolean; /** para onde as cabeças olham: -1..1 */ mira?: number }> = ({ pose, f, tp, placa, late = false, mira = 0 }) => {
  const SC = 0.78;
  const brilho = 0.55 + 0.45 * Math.sin(f / 8);
  const rosna = late || (pose === "normal" && f % 170 < 24);           // de vez em quando a cabeça do meio rosna e solta fumaça
  const dorme = pose === "dormindo", feliz = pose === "feliz", susto = pose === "susto";
  const expr = (k: number): Expr => ({
    olhos: dorme ? "dormindo" : feliz ? "feliz" : susto ? "susto" : "bravo",
    boca: feliz ? "lingua" : susto || (late && Math.sin(f / 2.1 + k * 2) > -0.35) || (rosna && !late && k === 1) ? "rosna" : "fechada",
    oculos: pose === "oculos" && k === 1,
  });
  // cada cabeça mexe no seu ritmo; trabalhando, as dos lados olham para a máquina; dormindo, caem de lado
  const cab = [
    { x: -68, y: -146, sc: 0.95, rot: -16 + Math.sin(f / 23) * 5 + (dorme ? -22 : 0) + (pose === "oculos" ? 14 : 0), dy: dorme ? 12 : 0 },
    { x: 0, y: -172, sc: 1.12, rot: Math.sin(f / 31) * 3 + (pose === "oculos" ? Math.sin(f / 5) * 4 : 0), dy: dorme ? 14 : 0 },
    { x: 68, y: -146, sc: 0.95, rot: 16 + Math.sin(f / 19 + 1) * 5 + (dorme ? 22 : 0), dy: dorme ? 12 : 0 },
  ];
  const fogo = dorme ? 0.55 : feliz ? 1.35 : 1;
  const chama = (w: number, h: number, cor: string, fase: number) => {
    const sway = Math.sin(f / 5 + fase) * w * 0.5;
    return <path d={`M0,0 C${w},${-h * 0.3} ${w * 0.6},${-h * 0.7} ${sway},${-h} C${-w * 0.6},${-h * 0.7} ${-w},${-h * 0.3} 0,0 Z`} fill={cor} />;
  };
  const colar = (x: number, y: number, rot: number) => (
    <g transform={`translate(${x} ${y}) rotate(${rot})`}>
      <rect x={-19} y={-6} width={38} height={12} rx={3} fill={COLEIRA} stroke={LINHA} strokeWidth={2.5} />
      {[-12, 0, 12].map((dx) => <polygon key={dx} points={`${dx - 4},-6 ${dx + 4},-6 ${dx},-16`} fill={ESPETO} stroke={LINHA} strokeWidth={1.5} strokeLinejoin="round" />)}
    </g>
  );
  return (
    <g>
      {/* sombra e névoa no chão */}
      <ellipse cx={0} cy={2} rx={84} ry={8} fill="#000" opacity={0.28} />
      {[0, 1, 2].map((k) => <ellipse key={k} cx={Math.sin(f / 40 + k * 2) * 50} cy={-4} rx={40} ry={7} fill={FOGO[0]} opacity={0.16} />)}
      {/* linhas de impacto de anime: susto, festa ou rosnado */}
      {susto || feliz || rosna ? <g opacity={0.55}>{Array.from({ length: 12 }, (_, k) => {
        const a = (k / 12) * Math.PI * 2 + f / 30, r0 = 92 + ((f * 3 + k * 9) % 20);
        return <line key={k} x1={Math.cos(a) * r0} y1={-100 + Math.sin(a) * r0 * 0.8} x2={Math.cos(a) * (r0 + 26)} y2={-100 + Math.sin(a) * (r0 + 26) * 0.8} stroke={susto ? "#fff" : FOGO[1]} strokeWidth={3} strokeLinecap="round" />;
      })}</g> : null}
      <g transform={`scale(${SC})`}>
        {/* cauda de fogo */}
        <path d="M58,-40 q30,-4 34,-26" fill="none" stroke={LINHA} strokeWidth={18} strokeLinecap="round" />
        <path d="M58,-40 q30,-4 34,-26" fill="none" stroke={PELO} strokeWidth={12} strokeLinecap="round" />
        <g transform={`translate(94 -64) rotate(22) scale(${fogo})`}>
          {chama(30, 100, FOGO[0], 0)}{chama(20, 72, FOGO[1], 1.3)}{chama(10, 42, FOGO[2], 2.1)}
        </g>
        {[0, 1, 2, 3].map((k) => { const t = ((f * 1.4 + k * 22) % 88) / 88; return <circle key={k} cx={100 + Math.sin(f / 7 + k) * 14 + t * 20} cy={-120 - t * 90} r={4 * (1 - t) + 1} fill={k % 2 ? FOGO[1] : FOGO[2]} opacity={(1 - t) * fogo} />; })}
        {/* pata de trás */}
        <ellipse cx={46} cy={-36} rx={44} ry={34} fill={PELO} stroke={LINHA} strokeWidth={4} />
        <path d="M46,-2 A44 34 0 0 0 88,-36 L60,-30 Z" fill={SOMBRA} opacity={0.5} />
        <ellipse cx={70} cy={-7} rx={22} ry={9} fill={PELO} stroke={LINHA} strokeWidth={3} />
        {/* tronco com espinhos nas costas */}
        {[0, 1, 2, 3, 4].map((k) => { const x = 4 + k * 14, y = -118 + k * 13; return <polygon key={k} points={`${x - 8},${y + 4} ${x + 10},${y - 16} ${x + 8},${y + 8}`} fill={SOMBRA} stroke={LINHA} strokeWidth={2} strokeLinejoin="round" />; })}
        <path d="M-46,-6 C-56,-60 -40,-108 -4,-118 C40,-118 66,-86 66,-40 L60,-6 Z" fill={PELO} stroke={LINHA} strokeWidth={4} strokeLinejoin="round" />
        <path d="M20,-114 C52,-104 66,-80 66,-40 L60,-6 L22,-6 C40,-40 38,-80 20,-114 Z" fill={SOMBRA} opacity={0.5} />
        <path d="M-40,-60 C-42,-84 -30,-104 -12,-112" fill="none" stroke={BRILHO} strokeWidth={4} strokeLinecap="round" opacity={0.8} />
        {/* peito de pelo espetado */}
        <polygon points="-32,-104 30,-104 22,-82 14,-92 8,-66 0,-84 -8,-62 -14,-90 -22,-76" fill={LUZ} stroke={LINHA} strokeWidth={2.5} strokeLinejoin="round" />
        {/* patas da frente com garras */}
        {[-31, -1].map((x) => <g key={x}>
          <polygon points={`${x - 10},-74 ${x + 9},-74 ${x + 11},-8 ${x - 11},-8`} fill={PELO} stroke={LINHA} strokeWidth={3.5} strokeLinejoin="round" />
          <line x1={x - 4} y1={-66} x2={x - 5} y2={-20} stroke={BRILHO} strokeWidth={2.5} opacity={0.6} />
          <ellipse cx={x} cy={-7} rx={16} ry={8} fill={PELO} stroke={LINHA} strokeWidth={3} />
          {[-9, -1, 7].map((dx) => <polygon key={dx} points={`${x + dx},-3 ${x + dx + 4},-3 ${x + dx + 2},5`} fill="#fff" stroke={LINHA} strokeWidth={1} />)}
        </g>)}
        {/* pescoços */}
        <polygon points="-30,-104 -8,-112 -50,-140 -72,-130" fill={PELO} stroke={LINHA} strokeWidth={3.5} strokeLinejoin="round" />
        <polygon points="8,-112 34,-102 72,-130 52,-140" fill={PELO} stroke={LINHA} strokeWidth={3.5} strokeLinejoin="round" />
        <polygon points="-15,-112 15,-112 11,-154 -11,-154" fill={PELO} stroke={LINHA} strokeWidth={3.5} strokeLinejoin="round" />
        {colar(-50, -128, 38)}{colar(50, -128, -38)}{colar(0, -140, 0)}
        {/* cabeças: as dos lados primeiro, a do meio na frente */}
        {[0, 2, 1].map((k) => { const c = cab[k]; return (
          <g key={k} transform={`translate(${c.x + mira * 9 + (late ? Math.abs(Math.sin(f / 2.1 + k * 2)) * 9 : 0)} ${c.y + c.dy + Math.sin(f / 13 + k * 2) * 2}) rotate(${c.rot + mira * 7}) scale(${c.sc})`}>
            <Cabeca e={expr(k)} f={f + k * 20} brilho={brilho} />
          </g>
        ); })}
        {/* fumaça do rosnado */}
        {rosna ? [0, 1, 2].map((k) => { const t = (f % 170) / 24; return <circle key={k} cx={-8 + k * 8 + t * (k - 1) * 14} cy={-150 - t * 30 - k * 6} r={5 + t * 8} fill="#8a7aa8" opacity={0.5 * (1 - t)} />; }) : null}
      </g>
      {/* placa no chão, apoiada nas patas da frente */}
      <g transform={`translate(${-12 * SC} ${-20}) rotate(${placa.bal * 0.25}) scale(${placa.esc * 0.8})`}>
        <rect x={-50} y={-22} width={100} height={42} rx={8} fill={placa.cor} stroke={LINHA} strokeWidth={4} />
        <circle cx={-38} cy={-12} r={3} fill={LINHA} /><circle cx={38} cy={-12} r={3} fill={LINHA} />
        <text y={7} textAnchor="middle" fontFamily={PX} fontSize={13} fill="#fff">{placa.texto}</text>
      </g>
      {dorme ? [0, 1, 2].map((k) => {
        const z = (f + k * 30) % 90;
        return <text key={k} x={-60 + k * 60 + z * 0.3} y={-150 - z * 0.6} fontFamily={PX} fontSize={12 + k * 2} fill={LUZ} opacity={Math.sin((z / 90) * Math.PI)}>Z</text>;
      }) : null}
      {susto && tp < 30 ? <text x={0} y={-176} textAnchor="middle" fontFamily={PX} fontSize={22} fill={OLHO} stroke={LINHA} strokeWidth={1} opacity={1 - tp / 30}>!!</text> : null}
    </g>
  );
};
