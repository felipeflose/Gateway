import React from "react";

// Cada modelo de LLM vira um personagem: o mascote (ou o símbolo) que a família já tem, desenhado aqui sem copiar
// logo de ninguém; cor pela família, tamanho pelo número de parâmetros e um objeto na mão conforme a ação.
//   llama (Meta) / Ollama / codellama / tinyllama / vicuna / llava → lhama        deepseek → baleia (o símbolo dele)
//   mistral / mixtral / codestral / devstral / magistral… → gato (o "Le Chat")    dolphin* → golfinho   orca* → orca
//   gemma / codegemma / medgemma / shieldgemma… → golem de cristal (gema)          granite (IBM) → golem de granito
//   phi / athene → coruja (sabedoria)   falcon → falcão   qwen / qwq → dragãozinho
//   embeddings (nomic, bge, mxbai…) → polvo arquivista de escafandro: mergulha no significado e guarda com 8 braços
//   smollm ("smol" = pequenininho) → pintinho saindo do ovo   whisper (ouve e transcreve) → fantasminha de fone
//   lfm (Liquid) → gota d'água (corpo do fantasma)   bonsai → bonsai no vaso   olmo (é uma árvore) → olmo
//   o resto → robô de lata (cor pela família; nemotron no verde)

export type Arquetipo = "sabio" | "cristal" | "mergulhador" | "bibliotecario" | "dragao" | "ovelha" | "robo" | "gato" | "cetaceo" | "pintinho" | "fantasma" | "arvore";
// var: variação dentro da espécie (falcão no corpo da coruja, granito no do cristal, orca/golfinho no da baleia)
export type Perfil = { familia: string; nome: string; params: number; arq: Arquetipo; var?: string; cor: string; escuro: string; claro: string };

const hashS = (s: string) => { let h = 0; for (const c of s) h = (h * 31 + c.charCodeAt(0)) >>> 0; return h; };

// ordem importa: dolphin-mistral é golfinho, llava-phi3 é lhama, mistral-openorca é orca
const MASCOTES: [RegExp, Arquetipo, string | undefined, number][] = [
  [/embed|^nomic|^bge|^mxbai|^snowflake-arctic|minilm/, "mergulhador", undefined, 172],
  [/dolphin/, "cetaceo", "golfinho", 200],
  [/orca/, "cetaceo", "orca", 220],
  [/^deepseek|^r1-1776/, "cetaceo", "baleia", 222],
  [/llama|^llava|^bakllava|vicuna/, "ovelha", undefined, 48],
  [/stral|^mixtral|^mistral/, "gato", undefined, 24],
  [/gemma/, "cristal", undefined, 205],
  [/^granite/, "cristal", "granito", 30],
  [/^phi|^athene/, "sabio", undefined, 265],
  [/^falcon/, "sabio", "falcao", 28],
  [/^qwen|^qwq|^codeqwen/, "dragao", undefined, 262],
  [/^nemotron/, "robo", undefined, 88],
  [/^smollm/, "pintinho", undefined, 48],
  [/^whisper/, "fantasma", undefined, 250],
  [/^lfm/, "fantasma", "gota", 200],
  [/^bonsai/, "arvore", undefined, 120],
  [/^olmo/, "arvore", "olmo", 100],
];

export const perfil = (model: string): Perfil => {
  const m = (model || "?").toLowerCase();
  const base = m.split(":")[0];
  const tag = m.split(":")[1] || "";
  const familia = base.replace(/[\d.]+$/, "").replace(/-?(coder|instruct|text|embed.*)$/, "") || base;
  const pm = /(\d+(?:\.\d+)?)\s*([bm])\b/.exec(tag) || /(\d+(?:\.\d+)?)([bm])\b/.exec(base);
  const params = pm ? parseFloat(pm[1]) / (pm[2] === "m" ? 1000 : 1) : m.includes("embed") ? 0.3 : 7;
  const achado = MASCOTES.find(([re]) => re.test(base));
  const arq: Arquetipo = achado ? achado[1] : "robo";
  // mesma espécie, tom diferente por tamanho: o de 7B tem a cor da família, os menores puxam para um lado do
  // círculo de cores e os maiores para o outro (qwen: 0.5B verde-água, 3B anil, 7B roxo, 14B magenta)
  const hue = ((achado ? achado[3] : hashS(base) % 360) + tomPorParams(params) + 360) % 360;
  // granito e orca não são coloridos: cinza de pedra e preto e branco
  const sat = achado?.[2] === "granito" ? 8 : achado?.[2] === "orca" ? 10 : 62;
  return { familia, nome: base, params, arq, var: achado?.[2], cor: `hsl(${hue} ${sat}% ${achado?.[2] === "orca" ? 22 : 56}%)`,
    escuro: `hsl(${hue} ${Math.min(sat, 55)}% ${achado?.[2] === "orca" ? 10 : 30}%)`, claro: `hsl(${hue} ${achado?.[2] === "orca" ? 10 : 80}% ${achado?.[2] === "orca" ? 96 : 82}%)` };
};

/** escala do corpo pelo tamanho: 0.3b ~0.62, 1.3b ~0.75, 7b ~0.95, 14b ~1.08 */
/** quanto o tom gira com o tamanho (0 no 7B) */
export const tomPorParams = (b: number) => Math.max(-90, Math.min(60, Math.round(Math.log2(Math.max(0.05, b) / 7) * 24)));
/** altura do bonequinho na cena pelo tamanho: 0.5B nanico (0,6), 7B normal (~1), 14B grandão (1,1) */
export const tamanhoPorParams = (b: number) => Math.max(0.6, Math.min(1.2, 0.62 + 0.13 * Math.log2(Math.max(0.05, b))));
export const escalaPorParams = (b: number) => Math.max(0.6, Math.min(1.15, 0.72 + Math.log10(Math.max(0.2, b)) * 0.32));

const PX = '"Press Start 2P", monospace';

/** Só a cabeça (para os cartões da fila). */
export const CabecaModelo: React.FC<{ model: string; s?: number }> = ({ model, s = 1 }) => {
  const p = perfil(model);
  return <g transform={`scale(${s})`}><Cabeca p={p} f={0} olhos="abertos" /></g>;
};

export type Olhos = "abertos" | "fechados" | "foco" | "susto";
export const Cabeca: React.FC<{ p: Perfil; f: number; olhos: Olhos; olhar?: { dx: number; dy: number }; boca?: number }> = ({ p, f, olhos, olhar = { dx: 0, dy: 0 }, boca = 0 }) => {
  const pisca = f % 90 > 85 || olhos === "fechados";
  const olho = (x: number) => olhos === "susto" ? <circle cx={x} cy={-2} r={4.5} fill="#fff" stroke="#111" strokeWidth={2} />
    : pisca ? <rect x={x - 4} y={-2} width={8} height={2.5} rx={1} fill="#111" />
    : <g><ellipse cx={x} cy={-2} rx={6} ry={6.5} fill="#fff" stroke="#111" strokeWidth={1.5} /><circle cx={x + olhar.dx * 2.6} cy={-2 + olhar.dy * 2.6} r={3.4} fill="#111" /><circle cx={x + olhar.dx * 2.6 + 1} cy={-3 + olhar.dy * 2.6} r={1.1} fill="#fff" /></g>;
  const cabeca = p.arq === "cristal"
    ? <polygon points="0,-26 22,-10 18,16 -18,16 -22,-10" fill={p.cor} stroke={p.escuro} strokeWidth={3} />
    : p.arq === "ovelha"
      ? <g>{[[-16, -14], [0, -22], [16, -14], [-20, 2], [20, 2], [-12, 14], [12, 14]].map(([x, y], k) => <circle key={k} cx={x} cy={y} r={11} fill="#fffaf0" stroke={p.escuro} strokeWidth={2} />)}<rect x={-15} y={-14} width={30} height={30} rx={12} fill={p.claro} stroke={p.escuro} strokeWidth={2.5} /></g>
      : <rect x={-20} y={-20} width={40} height={36} rx={p.arq === "robo" ? 6 : 12} fill={p.cor} stroke={p.escuro} strokeWidth={3} />;
  return (
    <g>
      {p.arq === "dragao" ? <g><polygon points="-16,-18 -10,-34 -6,-18" fill={p.escuro} /><polygon points="16,-18 10,-34 6,-18" fill={p.escuro} /></g> : null}
      {p.arq === "robo" ? <g><rect x={-1.5} y={-32} width={3} height={12} fill={p.escuro} /><circle cy={-34} r={4} fill={f % 30 < 15 ? "#ffd84a" : p.claro} /></g> : null}
      {cabeca}
      {p.arq === "cristal" ? <g opacity={0.45}><polygon points="0,-26 8,-10 0,16 -8,-10" fill="#fff" /></g> : null}
      {olho(-8)}{olho(8)}
      {boca > 0.05 ? <ellipse cx={0} cy={10} rx={5} ry={1.5 + boca * 5} fill="#3a1a1a" /> : <rect x={-5} y={8} width={10} height={3} rx={1.5} fill="#111" opacity={0.8} />}
      {p.arq === "sabio" ? <g>
        <circle cx={-8} cy={-2} r={7} fill="none" stroke="#111" strokeWidth={2} /><circle cx={8} cy={-2} r={7} fill="none" stroke="#111" strokeWidth={2} /><rect x={-1} y={-3} width={2} height={2} fill="#111" />
        <polygon points="-26,-22 0,-34 26,-22 0,-12" fill="#222" /><rect x={-12} y={-24} width={24} height={6} fill="#222" />
        <line x1={20} y1={-24} x2={26} y2={-8} stroke="#f2a541" strokeWidth={2} /><circle cx={26} cy={-7} r={2.5} fill="#f2a541" />
      </g> : null}
      {p.arq === "mergulhador" ? <g>
        <rect x={-18} y={-9} width={36} height={15} rx={6} fill="#bfe6ff" fillOpacity={0.55} stroke="#222" strokeWidth={2.5} />
        <path d="M19,-2 q8,0 8,-10 v-14" fill="none" stroke="#f2a541" strokeWidth={4} strokeLinecap="round" />
      </g> : null}
      {p.arq === "bibliotecario" ? <g>
        {[0, 1, 2].map((k) => <rect key={k} x={-14 + k * 2} y={-26 - k * 6} width={26} height={6} rx={1} fill={["#e4572e", "#3a7ca5", "#2f6f5e"][k]} stroke="#222" strokeWidth={1.5} />)}
        <polygon points="-7,18 0,14 7,18 0,22" fill="#e4572e" /><polygon points="-7,18 -12,14 -12,22" fill="#e4572e" /><polygon points="7,18 12,14 12,22" fill="#e4572e" />
      </g> : null}
    </g>
  );
};

// objeto na mão + ângulo do braço por ação
const objeto = (acao: string, f: number): { ang: number; el: React.ReactNode } => {
  const t = f % 36;
  switch (acao) {
    case "julgar": { const a = t < 14 ? -70 + t * 6 : 14 - (t - 14) * 3.8; return { ang: a, el: <g><rect x={-2.5} y={0} width={5} height={30} fill="#5a3a1e" /><rect x={-12} y={26} width={24} height={12} rx={3} fill="#7a4a24" stroke="#222" strokeWidth={2} /></g> }; }
    case "escrever": case "fazer_prova": return { ang: -20 + Math.sin(f / 3) * 14, el: <g><rect x={-3} y={4} width={6} height={26} fill="#f2a541" stroke="#222" strokeWidth={1.5} /><polygon points="-3,30 3,30 0,37" fill="#222" /></g> };
    case "narrar": return { ang: -55 + Math.sin(f / 9) * 6, el: <g><rect x={-2} y={8} width={4} height={18} fill="#333" /><circle cy={4} r={8} fill="#555" stroke="#222" strokeWidth={2} /></g> };
    case "vetorizar": return { ang: -40 + Math.sin(f / 5) * 25, el: <g><rect x={-2} y={0} width={4} height={30} fill="#3a2a5e" /><polygon points="0,30 4,36 0,42 -4,36" fill="#ffd84a" />{f % 12 < 6 ? <circle cx={8} cy={40} r={3} fill="#ffd84a" /> : null}</g> };
    case "diagnosticar": case "analisar": return { ang: -30 + Math.sin(f / 7) * 18, el: <g><rect x={-2} y={0} width={4} height={18} fill="#333" /><circle cy={28} r={11} fill="#bfe6ff" fillOpacity={0.6} stroke="#222" strokeWidth={3} /></g> };
    case "jogar": return { ang: -10, el: <g><rect x={-16} y={18} width={32} height={16} rx={7} fill="#333" /><circle cx={-8} cy={26} r={3} fill={f % 10 < 5 ? "#e4572e" : "#fff"} /><circle cx={8} cy={26} r={3} fill="#43b04a" /></g> };
    case "dirigir": return { ang: -75 + Math.sin(f / 6) * 5, el: <g><polygon points="-6,0 6,0 14,26 -14,26" fill="#e4572e" stroke="#222" strokeWidth={2} /></g> };
    case "conversar": return { ang: -60 + Math.sin(f / 5) * 20, el: <g /> };
    case "traduzir": case "resumir": return { ang: -15, el: <g><rect x={-14} y={12} width={28} height={22} fill="#3a7ca5" stroke="#222" strokeWidth={2} /><line x1={0} y1={12} x2={0} y2={34} stroke="#fff" strokeWidth={2} /></g> };
    case "classificar": return { ang: -25 + Math.sin(f / 6) * 15, el: <g><rect x={-11} y={18} width={22} height={18} rx={2} fill="#f2a541" stroke="#222" strokeWidth={2} /></g> };
    default: return { ang: -125 + Math.sin(f / 14) * 4, el: <g /> }; // pensar: mão no queixo
  }
};

/** Personagem inteiro (altura ~130 antes da escala). estado: trabalhando | dormindo | feliz | susto */
export const AvatarModelo: React.FC<{ model: string; acao: string; f: number; estado?: "trabalhando" | "dormindo" | "feliz" | "susto"; mostrarNome?: boolean; tinta?: string }> = ({ model, acao, f, estado = "trabalhando", mostrarNome = true, tinta = "#222" }) => {
  const p = perfil(model);
  const esc = escalaPorParams(p.params);
  const pula = estado === "feliz" ? -Math.abs(Math.sin(f / 4)) * 12 : 0;
  const balanca = estado === "dormindo" ? Math.sin(f / 22) * 1.5 : Math.sin(f / 7) * 2.5;
  const ob = estado === "trabalhando" ? objeto(acao, f) : estado === "feliz" ? { ang: -150 + Math.sin(f / 3) * 20, el: <g /> } : { ang: 10, el: <g /> };
  const olhos: Olhos = estado === "dormindo" ? "fechados" : estado === "susto" ? "susto" : estado === "feliz" ? "fechados" : "foco";
  return (
    <g>
      <ellipse cx={0} cy={66 * esc} rx={34 * esc} ry={6} fill="#000" opacity={0.2} />
      <g transform={`translate(0 ${pula}) scale(${esc})`}>
        <g transform={`rotate(${balanca * 0.4})`}>
          {/* pernas */}
          <rect x={-14} y={40} width={10} height={24} rx={4} fill={p.escuro} /><rect x={4} y={40} width={10} height={24} rx={4} fill={p.escuro} />
          {/* corpo */}
          <rect x={-22} y={4} width={44} height={42} rx={12} fill={p.cor} stroke={p.escuro} strokeWidth={3} />
          <rect x={-10} y={14} width={20} height={16} rx={4} fill={p.claro} opacity={0.9} />
          <text y={26} textAnchor="middle" fontFamily={PX} fontSize={7} fill={p.escuro}>{p.params >= 1 ? `${p.params}B` : "EMB"}</text>
          {/* braço esquerdo */}
          <g transform={`translate(-22 12) rotate(${estado === "feliz" ? 150 - Math.sin(f / 3) * 20 : 20 + Math.sin(f / 8) * 4})`}><rect x={-5} y={0} width={10} height={26} rx={5} fill={p.cor} stroke={p.escuro} strokeWidth={2.5} /></g>
          {/* braço direito com objeto */}
          <g transform={`translate(22 12) rotate(${ob.ang})`}>
            <rect x={-5} y={0} width={10} height={26} rx={5} fill={p.cor} stroke={p.escuro} strokeWidth={2.5} />
            <g transform="translate(0 24)">{ob.el}</g>
          </g>
          {/* cabeça */}
          <g transform={`translate(0 ${-18 + balanca})`}><Cabeca p={p} f={f} olhos={olhos} /></g>
        </g>
      </g>
      {estado === "dormindo" ? [0, 1].map((k) => { const z = (f + k * 40) % 80; return <text key={k} x={26 + z * 0.4} y={-60 - z * 0.5} fontFamily={PX} fontSize={11 + k * 3} fill={tinta} opacity={Math.sin((z / 80) * Math.PI)}>Z</text>; }) : null}
      {mostrarNome ? <text y={84 * esc + 10} textAnchor="middle" fontFamily={PX} fontSize={10} fill={tinta}>{p.nome}</text> : null}
    </g>
  );
};
