import React from "react";
import { interpolate, spring } from "remotion";
import { perfil, type Perfil } from "./avatares";
import { montar as montarModelo } from "./corpos";
import { coresDoAgente, montarAgente, type ArmaReal } from "./agentes";

// O modelo de LLM ATUANDO: esqueleto com braços em cinemática inversa (ombro → cotovelo → mão), corpo que se
// inclina para alcançar, olhar que segue a ferramenta. Cada cena define onde a ferramenta trabalha e o resto segue.
// Caixa da cena: 430 x 300 (coordenadas locais).

export const CENA_W = 430, CENA_H = 300;
const PX = '"Press Start 2P", monospace';
const MONO = '"JetBrains Mono", monospace';
const cl = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
const suave = (t: number) => t * t * (3 - 2 * t);
type Pt = { x: number; y: number };
type Quem = Perfil & { agente?: { id: string; model: string; mapa?: Record<string, ArmaReal> } };
const quem = (model: string, agente?: string, mapa?: Record<string, ArmaReal>): Quem =>
  agente ? { ...perfil(model), ...coresDoAgente(agente), agente: { id: agente, model, mapa } } : perfil(model);
const montar = ({ p, ...o }: Omit<Parameters<typeof montarModelo>[0], "p"> & { p: Quem }) => (p.agente ? montarAgente({ ...p.agente, ...o }) : montarModelo({ p, ...o }));

const Mesa: React.FC<{ y: number; x0?: number; x1?: number }> = ({ y, x0 = 20, x1 = 420 }) => (
  <g>
    <rect x={x0} y={y} width={x1 - x0} height={14} rx={4} fill="#b07a4a" stroke="#4a2e18" strokeWidth={3} />
    <rect x={x0 + 12} y={y + 14} width={x1 - x0 - 24} height={CENA_H - y - 14} fill="#8a5a34" stroke="#4a2e18" strokeWidth={3} />
    <rect x={x0 + 24} y={y + 26} width={x1 - x0 - 48} height={6} rx={3} fill="#4a2e18" opacity={0.35} />
  </g>
);

export type Vivo = { task_id?: string; tail: string; chars: number; prevChars: number; t: number; entradas?: string[] };
type Props = { model: string; /** quem trabalha: o agente, com o modelo de arma; sem agente, o bichinho do modelo */ agente?: string; armas?: Record<string, ArmaReal>; f: number; a: string; tinta: string; estado: "trabalhando" | "feliz" | "susto"; vivo?: Vivo };
const HAND = '"Caveat", "Comic Sans MS", cursive';
/** texto que o modelo já gerou, revelado suavemente entre uma leitura e outra (o painel lê a cada ~0,8 s) */
const textoVisivel = (v?: Vivo) => {
  if (!v || !v.tail) return "";
  const mostrados = v.prevChars + (v.chars - v.prevChars) * Math.min(1, (Date.now() - v.t) / 800);
  const ocultos = Math.max(0, Math.round(v.chars - mostrados));
  return v.tail.slice(0, Math.max(0, v.tail.length - ocultos)).replace(/[{}"\\[\]]/g, " ").replace(/\s+/g, " ").trimStart();
};
const quebrar = (txt: string, n: number) => {
  const linhas: string[] = []; let atual = "";
  for (const w of txt.split(" ")) { if ((atual + " " + w).trim().length > n) { if (atual) linhas.push(atual); atual = w.length > n ? w.slice(0, n) : w; } else atual = (atual + " " + w).trim(); }
  if (atual) linhas.push(atual);
  return linhas;
};
const notaDe = (txt: string) => { const m = [...txt.matchAll(/(?:nota|score|pontua\w*)\D{0,12}(\d{1,2}(?:[.,]\d+)?)/gi)].pop() || [...txt.matchAll(/\b(\d{1,2}[.,]\d)\s*(?:\/\s*10)?\b/g)].pop(); return m ? m[1].replace(",", ".") : null; };

// ---------------------------------------------------------------- ESCREVER (também resumir, traduzir)
const LINHAS = [196, 222, 248, 274];
const Escrever: React.FC<Props & { modo?: "escrever" | "resumir" | "traduzir" | "prova" }> = (props) => {
  const real = textoVisivel(props.vivo);
  if (real && props.modo !== "prova") return <EscreverReal {...props} texto={real} />;
  return <EscreverRabisco {...props} />;
};

/** Escreve o texto REAL que o modelo está gerando: as últimas linhas na prancheta, o lápis na ponta da última letra. */
const EscreverReal: React.FC<Props & { texto: string; modo?: string }> = ({ model, agente, armas, f, a, tinta, texto, modo }) => {
  const p = quem(model, agente, armas);
  const LS = LINHAS.map((y) => y - (agente ? 70 : 0));   // o agente é mais alto: folha mais em cima, o braço vem por baixo do texto
  const x0 = 192, x1 = 376, cw = 8.4;
  const linhas = quebrar(texto, 21).slice(-4);
  const k = linhas.length - 1;
  const ult = linhas[k] || "";
  const tip = { x: x0 + 8 + ult.length * cw + Math.sin(f / 2) * 1.2, y: LS[Math.max(0, k)] + 4 + Math.sin(f / 1.6) * 1.6 };
  // mão apoiada abaixo da linha (como quem escreve de verdade): o braço não cobre o que já foi escrito
  const mao = { x: tip.x - 26, y: agente ? tip.y + 34 : Math.max(tip.y + 26, 268) };
  const lean = Math.max(0, Math.min(34, (tip.x - 210) * 0.32));
  const R = montar({ p, f, x: 104, chao: CENA_H, lean, maoD: mao, maoE: { x: 186, y: 262 }, olhar: tip });
  return (
    <g>
      {R.costas}{R.corpo}
      <Mesa y={276} />
      <polygon points={`${x0 - 14},${LS[0] - 36} ${x1 + 18},${LS[0] - 30} ${x1 + 26},286 ${x0 - 22},288`} fill="#fffdf6" stroke={tinta} strokeWidth={3} />
      {LS.map((y, i) => <line key={i} x1={x0} y1={y + 8} x2={x1} y2={y + 8} stroke="#9ec5e8" strokeWidth={1.2} />)}
      {modo === "traduzir" ? <text x={x1 - 6} y={LS[0] - 16} textAnchor="end" fontFamily={PX} fontSize={9} fill={a}>→ PT</text> : null}
      {linhas.map((l, i) => <text key={i} x={x0 + 8} y={LS[i] + 5} fontFamily={HAND} fontSize={19} fontWeight={700} fill="#1e2a4a">{l}</text>)}
      {[0, 1, 2].map((i) => <rect key={i} x={392 - i * 3} y={262 - i * 4} width={30} height={10} fill="#fffdf6" stroke={tinta} strokeWidth={1.5} />)}
      {R.frente}
      <line x1={R.maoD.x} y1={R.maoD.y} x2={tip.x} y2={tip.y} stroke={tinta} strokeWidth={11} strokeLinecap="round" />
      <line x1={R.maoD.x} y1={R.maoD.y} x2={lerp(R.maoD.x, tip.x, 0.82)} y2={lerp(R.maoD.y, tip.y, 0.82)} stroke="#f2a541" strokeWidth={7} strokeLinecap="round" />
      <circle cx={R.maoD.x} cy={R.maoD.y} r={8} fill={p.claro} stroke={p.escuro} strokeWidth={2.5} />
    </g>
  );
};

const EscreverRabisco: React.FC<Props & { modo?: "escrever" | "resumir" | "traduzir" | "prova" }> = ({ model, agente, armas, f, a, tinta, modo = "escrever" }) => {
  const p = quem(model, agente, armas);
  // folha inclinada (prancheta) à direita do personagem
  const x0 = 196, x1 = 372, por = 44, volta = 10, folhaT = LINHAS.length * (por + volta) + 26;
  const t = f % folhaT;
  const k = Math.min(LINHAS.length - 1, Math.floor(t / (por + volta)));
  const tl = t - k * (por + volta);
  const larg = modo === "resumir" ? [150, 104, 64, 30] : modo === "prova" ? [24, 24, 24, 24] : [160, 150, 156, 92];
  const escrevendo = tl < por && t < LINHAS.length * (por + volta);
  const prog = escrevendo ? tl / por : 1;
  const ponta = (kk: number, pr: number): Pt => {
    const xx = x0 + 6 + larg[kk] * pr;
    return { x: modo === "prova" ? x0 + 128 + Math.sin(pr * Math.PI * 1.5) * 8 : xx, y: LINHAS[kk] + Math.sin(pr * larg[kk] * 0.45) * 3.2 - (modo === "prova" ? pr * 10 : 0) };
  };
  let tip: Pt;
  if (escrevendo) tip = ponta(k, prog);
  else if (t < LINHAS.length * (por + volta)) { // levanta e volta ao começo da próxima linha
    const r = suave((tl - por) / volta); const de = ponta(k, 1), ate = ponta(Math.min(k + 1, LINHAS.length - 1), 0);
    tip = { x: lerp(de.x, ate.x, r), y: lerp(de.y, ate.y, r) - Math.sin(r * Math.PI) * 18 };
  } else { const r = (t - LINHAS.length * (por + volta)) / 26; tip = { x: lerp(ponta(3, 1).x, x0 + 6, suave(r)), y: LINHAS[0] - 30 * Math.sin(r * Math.PI) }; }
  const fimPagina = t >= LINHAS.length * (por + volta);
  const desliza = fimPagina ? interpolate(t - LINHAS.length * (por + volta), [0, 26], [0, 1], cl) : 0;
  const penAng = -55 * (Math.PI / 180);
  const mao = { x: tip.x + Math.cos(penAng + Math.PI) * -6 - 12, y: tip.y - 30 };
  const lean = Math.max(0, Math.min(34, (tip.x - 210) * 0.32));
  const R = montar({ p, f, x: 104, chao: CENA_H, lean, maoD: mao, maoE: { x: 186, y: 262 }, olhar: tip });
  // traços: cada linha é uma polilinha ondulada até onde a ponta já passou
  const traco = (kk: number, pr: number) => {
    const pts: string[] = [];
    for (let i = 0; i <= 40; i++) { const q = (i / 40) * pr; const pt = ponta(kk, q); pts.push(`${pt.x},${pt.y}`); }
    return pts.join(" ");
  };
  return (
    <g>
      {R.costas}
      {R.corpo}
      <Mesa y={276} />
      <g transform={`translate(${desliza * 260} ${desliza * 10}) rotate(${desliza * 14} 290 230)`} opacity={1 - desliza * 0.6}>
        <polygon points={`${x0 - 14},${LINHAS[0] - 36} ${x1 + 18},${LINHAS[0] - 30} ${x1 + 26},286 ${x0 - 22},288`} fill="#fffdf6" stroke={tinta} strokeWidth={3} />
        {modo === "prova" ? LINHAS.map((y, i) => (
          <g key={i}><text x={x0 - 2} y={y + 4} fontFamily={MONO} fontSize={12} fill={tinta}>{i + 1}.</text>
            <rect x={x0 + 18} y={y - 3} width={92} height={6} rx={3} fill={tinta} opacity={0.3} />
            <rect x={x0 + 120} y={y - 10} width={18} height={18} rx={3} fill="none" stroke={tinta} strokeWidth={2} /></g>
        )) : LINHAS.map((y, i) => <line key={i} x1={x0} y1={y + 8} x2={x1} y2={y + 8} stroke="#9ec5e8" strokeWidth={1.2} />)}
        {modo === "traduzir" ? <text x={x1 - 10} y={LINHAS[0] - 14} textAnchor="end" fontFamily={PX} fontSize={10} fill={a}>EN → PT</text> : null}
        {LINHAS.map((_, i) => (i < k || (fimPagina) ? <polyline key={i} points={traco(i, 1)} fill="none" stroke={modo === "prova" ? (i === 2 ? "#e4572e" : "#2f8f4e") : "#1e2a4a"} strokeWidth={modo === "prova" ? 4 : 2.6} strokeLinecap="round" strokeLinejoin="round" />
          : i === k ? <polyline key={i} points={traco(i, prog)} fill="none" stroke={modo === "prova" ? (i === 2 ? "#e4572e" : "#2f8f4e") : "#1e2a4a"} strokeWidth={modo === "prova" ? 4 : 2.6} strokeLinecap="round" strokeLinejoin="round" /> : null))}
        {modo === "prova" && fimPagina ? <g transform={`translate(${x1 - 20} ${LINHAS[3] + 6}) rotate(-12) scale(${spring({ frame: t - LINHAS.length * (por + volta), fps: 30, config: { damping: 9 } })})`}><circle r={22} fill={a} stroke={tinta} strokeWidth={3} /><text y={6} textAnchor="middle" fontFamily={PX} fontSize={13} fill="#fff">7.5</text></g> : null}
      </g>
      {/* pilha de páginas prontas */}
      {[0, 1, 2].map((i) => <rect key={i} x={392 - i * 3} y={262 - i * 4} width={30} height={10} fill="#fffdf6" stroke={tinta} strokeWidth={1.5} />)}
      {R.frente}
      {/* lápis: da mão até a ponta */}
      <g>
        <line x1={R.maoD.x} y1={R.maoD.y} x2={tip.x} y2={tip.y} stroke={tinta} strokeWidth={11} strokeLinecap="round" />
        <line x1={R.maoD.x} y1={R.maoD.y} x2={lerp(R.maoD.x, tip.x, 0.82)} y2={lerp(R.maoD.y, tip.y, 0.82)} stroke="#f2a541" strokeWidth={7} strokeLinecap="round" />
        <circle cx={R.maoD.x} cy={R.maoD.y} r={8} fill={p.claro} stroke={p.escuro} strokeWidth={2.5} />
      </g>
    </g>
  );
};

// ---------------------------------------------------------------- JULGAR
const Julgar: React.FC<Props> = ({ model, agente, armas, f, a, tinta, vivo }) => {
  const parecer = textoVisivel(vivo);
  const p = quem(model, agente, armas);
  const ciclo = 44, t = f % ciclo, golpe = Math.floor(f / ciclo);
  // sobe devagar (0-30), desce rápido (30-36), bate (36), quica
  const alt = t < 30 ? suave(t / 30) : t < 36 ? 1 - Math.pow((t - 30) / 6, 2) : Math.max(0, Math.sin((t - 36) / 8 * Math.PI) * 0.12);
  const bloco = { x: 300, y: 236 };
  const ang = lerp(-8, -110, alt) * (Math.PI / 180); // ângulo do martelo
  const cabo = 64;
  const maoAlvo = { x: bloco.x - Math.cos(ang) * cabo - 6, y: bloco.y - 18 - Math.sin(-ang) * cabo * 0.15 - alt * 40 };
  const bateu = t >= 36 && t < 44;
  const R = montar({ p, f, x: 140, chao: CENA_H, lean: 10 - alt * 6, maoD: maoAlvo, maoE: { x: 120, y: 232 }, olhar: bloco, olhos: bateu ? "fechados" : "foco" });
  const cabeca = { x: R.maoD.x + Math.cos(ang) * cabo, y: R.maoD.y + Math.sin(ang) * cabo };
  const notaReal = notaDe(parecer);
  const nota = notaReal ? parseFloat(notaReal) : [8.5, 7.0, 9.0, 6.5][golpe % 4];
  return (
    <g>
      {R.costas}{R.corpo}
      {parecer ? (
        <g transform={agente ? "translate(150 24)" : "translate(56 54)"}>
          <rect x={0} y={0} width={250} height={62} rx={6} fill="#fffdf6" stroke={tinta} strokeWidth={3} />
          <rect x={-2} y={-6} width={70} height={14} rx={3} fill={a} /><text x={33} y={5} textAnchor="middle" fontFamily={PX} fontSize={7} fill="#fff">PARECER</text>
          {quebrar(parecer, agente ? 27 : 34).slice(-2).map((l, i) => <text key={i} x={10} y={28 + i * 20} fontFamily={HAND} fontSize={18} fontWeight={700} fill="#1e2a4a">{l}</text>)}
        </g>
      ) : null}
      {/* bancada do juiz */}
      <rect x={30} y={244} width={390} height={56} rx={6} fill="#5a3a22" stroke="#2a180c" strokeWidth={3} />
      <rect x={44} y={256} width={362} height={10} fill="#7a4a2a" />
      {/* bloco de som (amassa no impacto) */}
      <g transform={`translate(${bloco.x} ${bloco.y + 8}) scale(${bateu ? 1.12 : 1} ${bateu ? 0.78 : 1})`}>
        <ellipse cx={0} cy={0} rx={34} ry={9} fill="#3a2414" /><rect x={-30} y={-10} width={60} height={10} fill="#6a4226" /><ellipse cx={0} cy={-10} rx={30} ry={8} fill="#8a5a34" stroke="#2a180c" strokeWidth={2} />
      </g>
      {bateu ? <g>{[-1, 0, 1].map((k) => <line key={k} x1={bloco.x + k * 30} y1={bloco.y - 20} x2={bloco.x + k * 52} y2={bloco.y - 44 - (k === 0 ? 10 : 0)} stroke={a} strokeWidth={5} strokeLinecap="round" />)}
        <text x={bloco.x + 34} y={bloco.y - 52} fontFamily={PX} fontSize={16} fill={a}>TOC!</text></g> : null}
      {/* placa de nota na mão de trás */}
      <g transform={`translate(${R.maoE.x - (agente ? 52 : 30)} ${R.maoE.y - (agente ? 44 : 76)})`}>
        <rect x={0} y={0} width={60} height={50} rx={6} fill="#fff" stroke={tinta} strokeWidth={3} />
        <text x={30} y={18} textAnchor="middle" fontFamily={PX} fontSize={7} fill={tinta}>NOTA</text>
        <text x={30} y={40} textAnchor="middle" fontFamily={PX} fontSize={15} fill={a}>{notaReal || parecer ? (notaReal ? nota.toFixed(1) : "…") : nota.toFixed(1)}</text>
      </g>
      {R.frente}
      {/* martelo preso na mão */}
      <g>
        <line x1={R.maoD.x} y1={R.maoD.y} x2={cabeca.x} y2={cabeca.y} stroke="#4a2e18" strokeWidth={9} strokeLinecap="round" />
        <g transform={`translate(${cabeca.x} ${cabeca.y}) rotate(${(ang * 180) / Math.PI + 90})`}>
          <rect x={-22} y={-12} width={44} height={24} rx={6} fill="#7a4a24" stroke="#2a180c" strokeWidth={3} />
          <rect x={-26} y={-12} width={6} height={24} rx={2} fill="#c9a14a" /><rect x={20} y={-12} width={6} height={24} rx={2} fill="#c9a14a" />
        </g>
        <circle cx={R.maoD.x} cy={R.maoD.y} r={8} fill={p.claro} stroke={p.escuro} strokeWidth={2.5} />
      </g>
    </g>
  );
};

// ---------------------------------------------------------------- VETORIZAR (também classificar)
const PALAVRAS = ["tabela", "coluna", "linha", "chave", "nome", "data", "valor", "id"];
const Vetorizar: React.FC<Props> = ({ model, agente, armas, f, a, tinta, vivo }) => {
  const ents = (vivo?.entradas || []).map((x) => x.replace(/\s+/g, " ").trim()).filter(Boolean);
  const p = quem(model, agente, armas);
  const livro = { x: 150, y: 226 };
  const grade = { x: 300, y: 92 }; // 3x3 células de 26px
  const ciclo = 36, n = Math.floor(f / ciclo), t = f % ciclo;
  const varinha = { x: 252 + Math.sin(f / 6) * 10, y: 150 + Math.cos(f / 7) * 8 };
  const R = montar({ p, f, x: 96, chao: CENA_H, lean: 12, maoD: { x: varinha.x - 26, y: varinha.y + 26 }, maoE: { x: livro.x - 10, y: livro.y + 6 }, olhar: varinha });
  const cel = (i: number) => ({ x: grade.x + (i % 3) * 30, y: grade.y + Math.floor(i / 3) * 30 });
  const preenchidas = Math.min(9, n % 12);
  // palavra atual: sai do livro → passa pela varinha → vira quadradinho na célula
  const fonte = ents.length ? ents[n % ents.length] : "";
  const w = fonte ? (fonte.split(" ").find((x) => x.length > 3) || fonte.split(" ")[0]).slice(0, 10) : PALAVRAS[n % PALAVRAS.length];
  const fase1 = interpolate(t, [0, 16], [0, 1], cl), fase2 = interpolate(t, [16, 34], [0, 1], cl);
  const alvo = cel(preenchidas % 9);
  const px = t < 16 ? lerp(livro.x + 20, varinha.x, suave(fase1)) : lerp(varinha.x, alvo.x + 13, suave(fase2));
  const py = t < 16 ? lerp(livro.y - 20, varinha.y, suave(fase1)) - Math.sin(fase1 * Math.PI) * 30 : lerp(varinha.y, alvo.y + 13, suave(fase2)) - Math.sin(fase2 * Math.PI) * 24;
  return (
    <g>
      {R.costas}{R.corpo}
      <Mesa y={262} />
      {/* grade do vetor */}
      <rect x={grade.x - 10} y={grade.y - 24} width={110} height={124} rx={8} fill="#fff" stroke={tinta} strokeWidth={3} />
      <text x={grade.x + 45} y={grade.y - 8} textAnchor="middle" fontFamily={PX} fontSize={7} fill={tinta}>VETOR</text>
      {Array.from({ length: 9 }, (_, i) => { const c = cel(i); const cheio = i < preenchidas; return <rect key={i} x={c.x} y={c.y} width={26} height={26} rx={4} fill={cheio ? (i % 2 ? a : "#3a7ca5") : "#eee"} stroke={tinta} strokeWidth={1.5} opacity={cheio ? 0.35 + ((i * 37) % 60) / 100 : 1} />; })}
      <text x={grade.x + 45} y={grade.y + 112} textAnchor="middle" fontFamily={MONO} fontSize={11} fill={tinta}>[{(0.12 + (n % 5) * 0.07).toFixed(2)}, -0.8, …]</text>
      {fonte ? <g transform="translate(60 58)"><rect x={0} y={0} width={196} height={46} rx={8} fill="#fff" stroke={tinta} strokeWidth={2} /><text x={8} y={16} fontFamily={PX} fontSize={7} fill={a}>{`TRECHO ${(n % ents.length) + 1}/${vivo?.entradas?.length}`}</text>
        <text x={8} y={36} fontFamily={MONO} fontSize={11} fill={tinta}>{fonte.slice(0, 26)}{fonte.length > 26 ? "…" : ""}</text></g> : null}
      {/* livro aberto */}
      <g transform={`translate(${livro.x} ${livro.y})`}>
        <polygon points="-36,0 0,-8 0,18 -36,26" fill="#fffdf6" stroke={tinta} strokeWidth={2.5} />
        <polygon points="36,0 0,-8 0,18 36,26" fill="#fffdf6" stroke={tinta} strokeWidth={2.5} />
        {[0, 1, 2].map((k) => <line key={k} x1={-30} y1={4 + k * 6} x2={-6} y2={-2 + k * 6} stroke={tinta} strokeWidth={1.5} opacity={0.5} />)}
      </g>
      {/* palavra / quadradinho em voo */}
      {t < 16 ? <g transform={`translate(${px} ${py})`}><rect x={-30} y={-12} width={60} height={22} rx={6} fill="#fff" stroke={tinta} strokeWidth={2} /><text y={4} textAnchor="middle" fontFamily={MONO} fontSize={12} fill={tinta}>{w}</text></g>
        : <rect x={px - 9} y={py - 9} width={18} height={18} rx={4} fill={a} stroke={tinta} strokeWidth={2} />}
      {t > 12 && t < 22 ? [0, 1, 2, 3, 4].map((k) => <circle key={k} cx={varinha.x + Math.cos(k * 1.3) * (t - 12) * 2.4} cy={varinha.y + Math.sin(k * 1.3) * (t - 12) * 2.4} r={3} fill="#ffd84a" />) : null}
      {R.frente}
      <g>
        <line x1={R.maoD.x} y1={R.maoD.y} x2={varinha.x} y2={varinha.y} stroke="#3a2a5e" strokeWidth={6} strokeLinecap="round" />
        <polygon points={`${varinha.x},${varinha.y - 9} ${varinha.x + 4},${varinha.y} ${varinha.x},${varinha.y + 9} ${varinha.x - 4},${varinha.y}`} fill="#ffd84a" stroke={tinta} strokeWidth={1.5} />
        <circle cx={R.maoD.x} cy={R.maoD.y} r={8} fill={p.claro} stroke={p.escuro} strokeWidth={2.5} />
      </g>
    </g>
  );
};

// ---------------------------------------------------------------- DIAGNOSTICAR (também analisar)
const Diagnosticar: React.FC<Props> = ({ model, agente, armas, f, a, tinta, vivo }) => {
  const logReal = quebrar(textoVisivel(vivo), 30).slice(-8);
  const p = quem(model, agente, armas);
  const doc = { x: 190, y: 70, w: 210, h: 180 };
  const linhas = Array.from({ length: 8 }, (_, i) => ({ y: doc.y + 26 + i * 19, w: [170, 150, 176, 120, 168, 140, 160, 96][i] }));
  const ciclo = 150, t = f % ciclo;
  const k = Math.floor(t / (ciclo / 8)), q = (t % (ciclo / 8)) / (ciclo / 8);
  const lupa = { x: doc.x + 22 + (k % 2 ? 1 - q : q) * 150, y: linhas[k].y };
  const bug = 5; const achou = k === bug && q > 0.45;
  const R = montar({ p, f, x: 108, chao: CENA_H, lean: Math.max(0, (lupa.x - 240) * 0.25), maoD: { x: lupa.x - 30, y: lupa.y + 30 }, maoE: { x: 150, y: 262 }, olhar: lupa, olhos: achou ? "susto" : "foco" });
  return (
    <g>
      {R.costas}{R.corpo}
      <Mesa y={268} />
      <defs><clipPath id="lente"><circle cx={lupa.x} cy={lupa.y} r={24} /></clipPath></defs>
      <rect x={doc.x} y={doc.y} width={doc.w} height={doc.h} rx={6} fill="#fff" stroke={tinta} strokeWidth={3} />
      <text x={doc.x + 12} y={doc.y + 16} fontFamily={PX} fontSize={7} fill={tinta}>LOG · DIAGNÓSTICO</text>
      {logReal.length ? logReal.map((l, i) => <text key={i} x={doc.x + 12} y={linhas[i].y + 3} fontFamily={MONO} fontSize={10} fill={i === logReal.length - 1 ? "#e4572e" : tinta}>{l}</text>)
        : linhas.map((l, i) => <rect key={i} x={doc.x + 14} y={l.y - 3} width={l.w} height={6} rx={3} fill={i === bug ? "#e4572e" : tinta} opacity={i === bug ? 0.55 : 0.3} />)}
      {/* conteúdo ampliado dentro da lente */}
      <g clipPath="url(#lente)">
        <circle cx={lupa.x} cy={lupa.y} r={24} fill="#fff" />
        <g transform={`translate(${lupa.x} ${lupa.y}) scale(2) translate(${-lupa.x} ${-lupa.y})`}>
          {logReal.length ? logReal.map((l, i) => <text key={i} x={doc.x + 12} y={linhas[i].y + 3} fontFamily={MONO} fontSize={10} fill={i === logReal.length - 1 ? "#e4572e" : tinta}>{l}</text>)
            : linhas.map((l, i) => <rect key={i} x={doc.x + 14} y={l.y - 3} width={l.w} height={6} rx={3} fill={i === bug ? "#e4572e" : tinta} opacity={i === bug ? 0.9 : 0.5} />)}
        </g>
      </g>
      {achou ? <g transform={`translate(${lupa.x + 34} ${lupa.y - 40}) scale(${spring({ frame: Math.floor((q - 0.45) * (ciclo / 8)), fps: 30, config: { damping: 8 } })})`}><circle r={16} fill="#e4572e" stroke={tinta} strokeWidth={2.5} /><text y={7} textAnchor="middle" fontFamily={PX} fontSize={16} fill="#fff">!</text></g> : null}
      {R.frente}
      <g>
        <line x1={R.maoD.x} y1={R.maoD.y} x2={lupa.x - 16} y2={lupa.y + 16} stroke="#333" strokeWidth={8} strokeLinecap="round" />
        <circle cx={lupa.x} cy={lupa.y} r={24} fill="none" stroke={tinta} strokeWidth={6} />
        <circle cx={lupa.x} cy={lupa.y} r={24} fill="#bfe6ff" opacity={0.15} />
        <circle cx={R.maoD.x} cy={R.maoD.y} r={8} fill={p.claro} stroke={p.escuro} strokeWidth={2.5} />
      </g>
    </g>
  );
};

// ---------------------------------------------------------------- NARRAR (também conversar)
const Narrar: React.FC<Props & { conversar?: boolean }> = ({ model, agente, armas, f, a, tinta, conversar, vivo }) => {
  const fala = textoVisivel(vivo);
  const p = quem(model, agente, armas);
  const boca = Math.max(0, Math.sin(f / 2.6) * Math.sin(f / 7.3)) * 1.2;
  const mic = { x: 212, y: 116 };
  const R = montar({ p, f, x: 150, chao: CENA_H, lean: 6, maoD: { x: mic.x - 4, y: mic.y + 40 }, maoE: { x: 110 + Math.sin(f / 9) * 10, y: 190 + Math.cos(f / 11) * 12 }, olhar: { x: 330, y: 120 }, boca, olhos: "abertos" });
  return (
    <g>
      {R.costas}{R.corpo}
      {/* pedestal do microfone */}
      <line x1={mic.x} y1={mic.y + 10} x2={mic.x + 10} y2={CENA_H - 6} stroke="#333" strokeWidth={5} />
      <ellipse cx={mic.x + 10} cy={CENA_H - 4} rx={30} ry={5} fill="#333" />
      <rect x={mic.x - 9} y={mic.y - 22} width={18} height={30} rx={9} fill="#555" stroke="#111" strokeWidth={2.5} />
      {[0, 1, 2].map((k) => { const r = ((f * 1.6 + k * 26) % 78); return <path key={k} d={`M${mic.x + 20 + r * 0.4},${mic.y - 34 - r * 0.2} a${20 + r},${20 + r} 0 0 1 0,${46 + r * 0.6}`} fill="none" stroke={a} strokeWidth={4} opacity={(1 - r / 78) * (boca > 0.1 ? 1 : 0.35)} />; })}
      {conversar ? (
        <g transform="translate(292 70)">
          <rect x={-10} y={-34} width={130} height={60} rx={18} fill="#fff" stroke={tinta} strokeWidth={3} />
          <polygon points="0,20 -16,40 18,24" fill="#fff" stroke={tinta} strokeWidth={3} />
          {[0, 1, 2].map((k) => <circle key={k} cx={24 + k * 28} cy={-4} r={8} fill={tinta} opacity={0.25 + 0.75 * Math.abs(Math.sin(f / 5 - k))} />)}
        </g>
      ) : (
        <g transform="translate(290 170)">
          <rect x={0} y={-60} width={120} height={84} rx={8} fill="#1b1b1f" stroke={tinta} strokeWidth={3} />
          <text x={10} y={-44} fontFamily={PX} fontSize={7} fill="#e4572e">● REC</text>
          {fala ? <g><rect x={-170} y={34} width={290} height={30} rx={6} fill="#111" opacity={0.85} /><text x={-25} y={54} textAnchor="middle" fontFamily={HAND} fontSize={17} fontWeight={700} fill="#fff">{fala.slice(-38)}</text></g> : null}
          {Array.from({ length: 10 }, (_, i) => { const h = 6 + Math.abs(Math.sin(f / 3 + i * 0.8)) * 40 * (0.3 + boca); return <rect key={i} x={10 + i * 10.5} y={-10 - h / 2} width={6} height={h} rx={3} fill={a} />; })}
        </g>
      )}
      {R.frente}
    </g>
  );
};

// ---------------------------------------------------------------- JOGAR
const Jogar: React.FC<Props> = ({ model, agente, armas, f, a, tinta }) => {
  const p = quem(model, agente, armas);
  const tv = { x: 250, y: 60, w: 170, h: 120 };
  const ciclo = 70, t = f % ciclo, ida = t < 35;
  const bx = tv.x + 16 + (ida ? t / 35 : 1 - (t - 35) / 35) * (tv.w - 32), by = tv.y + 20 + Math.abs(Math.sin(f / 9)) * (tv.h - 40);
  const ponto = t > 66;
  const polegar = Math.sin(f / 2) * 4;
  const R = montar({ p, f, x: 110, chao: CENA_H, lean: 8, maoD: { x: 176 + polegar, y: 222 }, maoE: { x: 140 - polegar, y: 226 }, olhar: { x: bx, y: by }, pulo: ponto ? -8 : 0 });
  return (
    <g>
      {R.costas}{R.corpo}
      <rect x={tv.x - 8} y={tv.y - 8} width={tv.w + 16} height={tv.h + 16} rx={10} fill="#222" stroke={tinta} strokeWidth={3} />
      <rect x={tv.x} y={tv.y} width={tv.w} height={tv.h} fill="#0f1a2a" />
      <rect x={tv.x + tv.w / 2 - 1} y={tv.y + 6} width={2} height={tv.h - 12} fill="#fff" opacity={0.3} />
      <rect x={tv.x + 8} y={by - 16} width={6} height={32} fill="#fff" />
      <rect x={tv.x + tv.w - 14} y={tv.y + tv.h - by + tv.y - 16 + 20} width={6} height={32} fill="#fff" />
      <rect x={bx - 5} y={by - 5} width={10} height={10} fill={a} />
      <text x={tv.x + tv.w / 2 - 30} y={tv.y + 22} fontFamily={PX} fontSize={12} fill="#fff">{Math.floor(f / ciclo) % 10}</text>
      <text x={tv.x + tv.w / 2 + 18} y={tv.y + 22} fontFamily={PX} fontSize={12} fill="#fff">{Math.floor(f / (ciclo * 1.6)) % 10}</text>
      <rect x={tv.x + tv.w / 2 - 8} y={tv.y + tv.h + 8} width={16} height={60} fill="#333" />
      {ponto ? <text x={tv.x + 40} y={tv.y - 16} fontFamily={PX} fontSize={14} fill={a}>PONTO!</text> : null}
      {R.frente}
      {/* controle nas duas mãos */}
      <g transform={`translate(${(R.maoD.x + R.maoE.x) / 2} ${(R.maoD.y + R.maoE.y) / 2})`}>
        <rect x={-36} y={-12} width={72} height={26} rx={12} fill="#333" stroke={tinta} strokeWidth={2.5} />
        <circle cx={-18} cy={0} r={4} fill="#ddd" /><circle cx={16} cy={-4} r={4} fill={f % 8 < 4 ? "#e4572e" : "#fff"} /><circle cx={24} cy={4} r={4} fill="#43b04a" />
      </g>
    </g>
  );
};

// ---------------------------------------------------------------- DIRIGIR
const Dirigir: React.FC<Props> = ({ model, agente, armas, f, a, tinta }) => {
  const p = quem(model, agente, armas);
  const ciclo = 60, t = f % ciclo, clac = t >= 40 && t < 46;
  const claq = { x: 300, y: 190 };
  const R = montar({ p, f, x: 120, chao: CENA_H, lean: 4, maoD: { x: 168, y: 100 }, maoE: { x: claq.x - 40, y: claq.y - 6 }, olhar: { x: claq.x, y: claq.y - 40 }, boca: t < 40 ? Math.abs(Math.sin(f / 3)) : 0.2 });
  const angTampa = t < 34 ? -32 : t < 40 ? lerp(-32, 0, (t - 34) / 6) : 0;
  return (
    <g>
      {R.costas}{R.corpo}
      {/* cadeira de diretor */}
      <rect x={60} y={230} width={120} height={10} fill="#4a2e18" /><line x1={70} y1={240} x2={170} y2={298} stroke="#4a2e18" strokeWidth={6} /><line x1={170} y1={240} x2={70} y2={298} stroke="#4a2e18" strokeWidth={6} />
      {/* claquete na mão de trás */}
      <g transform={`translate(${claq.x} ${claq.y})`}>
        <rect x={-50} y={0} width={110} height={70} rx={4} fill="#1b1b1f" stroke={tinta} strokeWidth={3} />
        <text x={-38} y={28} fontFamily={PX} fontSize={9} fill="#fff">CENA {Math.floor(f / ciclo) % 9 + 1}</text>
        <text x={-38} y={52} fontFamily={PX} fontSize={9} fill={a}>TAKE {Math.floor(f / (ciclo * 2)) % 5 + 1}</text>
        <g transform={`translate(-50 0) rotate(${angTampa})`}>
          <rect x={0} y={-18} width={110} height={18} fill="#fff" stroke={tinta} strokeWidth={3} />
          {[0, 1, 2, 3].map((k) => <polygon key={k} points={`${8 + k * 26},-18 ${22 + k * 26},-18 ${14 + k * 26},0 ${0 + k * 26},0`} fill={tinta} />)}
        </g>
      </g>
      {clac ? <text x={claq.x + 30} y={claq.y - 30} fontFamily={PX} fontSize={14} fill={a}>CLAC!</text> : null}
      {t < 40 ? <text x={200} y={70} fontFamily={PX} fontSize={11} fill={tinta}>{["AÇÃO!", "CORTA!", "DE NOVO!"][Math.floor(f / ciclo) % 3]}</text> : null}
      {R.frente}
      {/* megafone */}
      <g transform={`translate(${R.maoD.x} ${R.maoD.y}) rotate(-20)`}>
        <polygon points="0,-10 0,10 46,26 46,-26" fill="#e4572e" stroke={tinta} strokeWidth={3} />
        <rect x={-10} y={-7} width={12} height={14} rx={3} fill="#333" />
      </g>
    </g>
  );
};

// ---------------------------------------------------------------- PENSAR (fallback)
const Pensar: React.FC<Props> = ({ model, agente, armas, f, a, tinta, vivo }) => {
  const ideia = quebrar(textoVisivel(vivo), 22).slice(-3);
  const p = quem(model, agente, armas);
  const R = montar({ p, f, x: 150, chao: CENA_H, lean: 0, maoD: agente ? { x: 160, y: 162 } : { x: 168, y: 128 }, maoE: { x: 120, y: 206 }, olhar: { x: 280, y: 60 } });
  return (
    <g>
      {R.costas}{R.corpo}
      <ellipse cx={300} cy={74} rx={92} ry={52} fill="#fff" stroke={tinta} strokeWidth={3} />
      <circle cx={208} cy={124} r={12} fill="#fff" stroke={tinta} strokeWidth={3} />
      <circle cx={190} cy={146} r={6} fill="#fff" stroke={tinta} strokeWidth={3} />
      {ideia.length ? ideia.map((l, i) => <text key={i} x={300} y={60 + i * 18} textAnchor="middle" fontFamily={HAND} fontSize={17} fontWeight={700} fill="#1e2a4a">{l}</text>) : [0, 1, 2].map((k) => (
        <g key={k} transform={`translate(${262 + k * 38} 74) rotate(${(f * (k % 2 ? -4 : 4)) % 360})`}>
          {Array.from({ length: 8 }, (_, j) => <rect key={j} x={-3} y={-15} width={6} height={8} fill={k === 1 ? a : tinta} transform={`rotate(${j * 45})`} />)}
          <circle r={10} fill={k === 1 ? a : tinta} /><circle r={4} fill="#fff" />
        </g>
      ))}
      {R.frente}
    </g>
  );
};

// ---------------------------------------------------------------- PROGRAMAR (num PC, com o código de verdade na tela)
/** o código que o modelo já gerou, com quebras de linha e símbolos (sem a limpeza do texto de prancheta) */
const codigoVisivel = (v?: Vivo) => {
  if (!v || !v.tail) return "";
  const mostrados = v.prevChars + (v.chars - v.prevChars) * Math.min(1, (Date.now() - v.t) / 800);
  const ocultos = Math.max(0, Math.round(v.chars - mostrados));
  return v.tail.slice(0, Math.max(0, v.tail.length - ocultos)).replace(/\t/g, "  ");
};
/** o texto ao vivo parece código? (cerca ```, palavras-chave, muitas chaves e ponto e vírgula) */
export const pareceCodigo = (txt?: string) => {
  if (!txt) return false;
  if (/```/.test(txt)) return true;
  const sinais = (txt.match(/\b(def|function|const|let|import|from|class|return|public|static|async|await|elif|lambda)\b|=>|\);|\{\s*$|^\s{2,}\S/gm) || []).length;
  return sinais >= 4;
};
// enquanto o texto real não chega, ele digita um trechinho genérico
const CODIGO_DEMO = ["def resolver(tarefa):", "    passos = planejar(tarefa)", "    for passo in passos:", "        if passo.pronto:", "            continue", "        passo.executar()", "    return passos.resultado", "", "# testes", "assert resolver(t) is not None"];
const TOKENS = /(#.*$|\/\/.*$)|("(?:[^"\\]|\\.)*"?|'(?:[^'\\]|\\.)*'?|`[^`]*`?)|\b(def|return|if|else|elif|for|while|import|from|class|const|let|var|function|async|await|try|except|catch|finally|new|in|of|and|or|not|is|with|as|export|public|private|static|void|lambda|yield|raise|throw|pass|continue|break|self|this)\b|\b(True|False|None|null|true|false|undefined|\d+(?:\.\d+)?)\b/g;
const CORES_COD = { comentario: "#7f8c98", texto: "#a6e3a1", chave: "#f38ba8", valor: "#fab387", normal: "#e6e9ef" };
const LinhaCodigo: React.FC<{ txt: string; x: number; y: number; tam: number }> = ({ txt, x, y, tam }) => {
  const partes: React.ReactNode[] = []; let i = 0, k = 0; let m: RegExpExecArray | null;
  TOKENS.lastIndex = 0;
  while ((m = TOKENS.exec(txt))) {
    if (m.index > i) partes.push(<tspan key={k++} fill={CORES_COD.normal}>{txt.slice(i, m.index)}</tspan>);
    const cor = m[1] ? CORES_COD.comentario : m[2] ? CORES_COD.texto : m[3] ? CORES_COD.chave : CORES_COD.valor;
    partes.push(<tspan key={k++} fill={cor}>{m[0]}</tspan>);
    i = m.index + m[0].length;
    if (m[0].length === 0) TOKENS.lastIndex++;
  }
  if (i < txt.length) partes.push(<tspan key={k++} fill={CORES_COD.normal}>{txt.slice(i)}</tspan>);
  return <text x={x} y={y} fontFamily={MONO} fontSize={tam} xmlSpace="preserve">{partes}</text>;
};
const Programar: React.FC<Props> = ({ model, agente, armas, f, a, tinta, vivo }) => {
  const p = quem(model, agente, armas);
  const real = codigoVisivel(vivo);
  const MAXC = 31, NL = 9, LH = 12.6, CW = 6.0;
  // linhas: as do código real (sem as cercas ```) ou o trecho de demonstração sendo digitado
  let linhas: string[];
  if (real) linhas = real.split("\n").filter((l) => !/^\s*```/.test(l));
  else {
    const n = Math.floor(f / 2) % (CODIGO_DEMO.join("\n").length + 40);
    linhas = CODIGO_DEMO.join("\n").slice(0, n).split("\n");
  }
  const total = linhas.length;
  const vis = linhas.slice(-NL).map((l) => (l.length > MAXC ? l.slice(0, MAXC - 1) + "…" : l));
  const ultima = vis[vis.length - 1] || "";
  const S = { x: 156, y: 76, w: 220, h: 140 };                       // tela do monitor (cabe na janela, com o zoom do palco)
  const cursor = { x: S.x + 30 + ultima.length * CW, y: S.y + 28 + (vis.length - 1) * LH };
  const digita = Math.floor(f / 3) % 2;                                 // mãos alternando no teclado
  const tecla = (k: number) => (Math.floor(f / 3) + k * 5) % 13 === 0;
  const R = montar({ p, f, x: 92, chao: CENA_H + 20, lean: 18,
    maoD: { x: 282 + (digita ? 10 : -6), y: 246 - (digita ? 6 : 0) }, maoE: { x: 232 + (digita ? -8 : 6), y: 246 - (digita ? 0 : 6) },
    olhar: { x: cursor.x, y: cursor.y }, olhos: "foco", boca: 0.1 });
  return (
    <g>
      {R.costas}{R.corpo}
      <Mesa y={252} x0={10} x1={426} />
      {/* monitor */}
      <rect x={S.x + S.w / 2 - 12} y={S.y + S.h + 12} width={24} height={26} fill="#3a3a44" stroke={tinta} strokeWidth={2.5} />
      <rect x={S.x + S.w / 2 - 44} y={250} width={88} height={8} rx={3} fill="#3a3a44" stroke={tinta} strokeWidth={2.5} />
      <rect x={S.x - 10} y={S.y - 10} width={S.w + 20} height={S.h + 22} rx={10} fill="#2b2b33" stroke={tinta} strokeWidth={3} />
      <rect x={S.x} y={S.y} width={S.w} height={S.h} rx={4} fill="#1e1e2e" />
      {/* barra do editor */}
      <rect x={S.x} y={S.y} width={S.w} height={14} rx={4} fill="#313244" />
      {["#f38ba8", "#f9e2af", "#a6e3a1"].map((c, k) => <circle key={k} cx={S.x + 10 + k * 11} cy={S.y + 7} r={3.5} fill={c} />)}
      <text x={S.x + S.w - 8} y={S.y + 10.5} textAnchor="end" fontFamily={MONO} fontSize={8.5} fill="#9399b2">{real ? `${total} linhas · ao vivo` : "editor"}</text>
      <clipPath id="tela-codigo"><rect x={S.x} y={S.y + 14} width={S.w} height={S.h - 14} /></clipPath>
      <g clipPath="url(#tela-codigo)">
        {vis.map((l, k) => <g key={k}>
          <text x={S.x + 24} y={S.y + 28 + k * LH} textAnchor="end" fontFamily={MONO} fontSize={9} fill="#585b70">{total - vis.length + k + 1}</text>
          <LinhaCodigo txt={l} x={S.x + 30} y={S.y + 28 + k * LH} tam={10} />
        </g>)}
        {f % 20 < 12 ? <rect x={cursor.x} y={cursor.y - 9} width={6} height={11} fill={a} /> : null}
      </g>
      {/* brilho da tela no rosto */}
      <rect x={S.x - 10} y={S.y - 10} width={S.w + 20} height={S.h + 22} rx={10} fill="none" stroke="#89b4fa" strokeWidth={1.5} opacity={0.4} />
      {/* caneca de café com fumacinha */}
      <g transform="translate(352 238)"><rect x={-11} y={-16} width={22} height={18} rx={4} fill="#fffaf2" stroke={tinta} strokeWidth={2.5} /><path d="M11,-12 q8,0 8,6 q0,6 -8,6" fill="none" stroke={tinta} strokeWidth={2.5} />
        {[0, 1].map((k) => { const z = (f + k * 20) % 40; return <path key={k} d={`M${-4 + k * 8},${-20 - z * 0.6} q4,-5 0,-10`} fill="none" stroke="#b8b0c0" strokeWidth={2} opacity={1 - z / 40} />; })}</g>
      {/* teclado */}
      <rect x={206} y={236} width={110} height={18} rx={4} fill="#3a3a44" stroke={tinta} strokeWidth={2.5} />
      {Array.from({ length: 3 }, (_, r) => Array.from({ length: 10 }, (_, c) => <rect key={`${r}-${c}`} x={210 + c * 10.4} y={239 + r * 5} width={8.5} height={3.6} rx={1} fill={tecla(r * 10 + c) ? a : "#d7d7e0"} />))}
      {R.frente}
    </g>
  );
};

export const ATUACOES: Record<string, React.FC<Props>> = {
  escrever: (p) => <Escrever {...p} />, resumir: (p) => <Escrever {...p} modo="resumir" />, traduzir: (p) => <Escrever {...p} modo="traduzir" />,
  fazer_prova: (p) => <Escrever {...p} modo="prova" />, julgar: Julgar, vetorizar: Vetorizar, classificar: Vetorizar,
  diagnosticar: Diagnosticar, analisar: Diagnosticar, narrar: Narrar, conversar: (p) => <Narrar {...p} conversar />,
  jogar: Jogar, dirigir: Dirigir, pensar: Pensar, programar: Programar,
};

/** Pose de fim: comemora (feliz) ou leva susto, sem ferramenta. */
export const Reacao: React.FC<Props> = ({ model, agente, armas, f, tinta, estado }) => {
  const p = quem(model, agente, armas);
  const feliz = estado !== "susto";
  const R = montar({ p, f, x: 200, chao: CENA_H, maoD: feliz ? { x: 250, y: 40 + Math.sin(f / 3) * 10 } : { x: 236, y: 120 }, maoE: feliz ? { x: 150, y: 40 + Math.cos(f / 3) * 10 } : { x: 164, y: 120 },
    olhos: feliz ? "fechados" : "susto", boca: feliz ? 0.8 : 0.5, pulo: feliz ? -Math.abs(Math.sin(f / 4)) * 16 : Math.sin(f * 2) * 2, olhar: { x: 200, y: 200 } });
  return <g>{R.costas}{R.corpo}{R.frente}<text x={300} y={60} fontFamily={PX} fontSize={16} fill={feliz ? "#2f8f4e" : "#e4572e"}>{feliz ? "PRONTO!" : "OPS!"}</text></g>;
};
