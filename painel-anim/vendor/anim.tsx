import React from "react";
import { Easing, Img, OffthreadVideo, interpolate, interpolateColors, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";

// Biblioteca de blocos de animacao. Cada bloco reproduz um movimento visto nos videos
// de referencia e e independente de estilo: receba cores e fontes por props.
// Regra de ouro: tudo deriva de useCurrentFrame(). Nada de Math.random(), Date ou CSS animation.
// Guia de uso: references/animacao.md. Demonstracao: composicao "Laboratorio".

const CL = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

// ---------------------------------------------------------------- fundamentos
/** 0 -> 1 entre ini e ini+dur, com easing (padrao: desacelera no fim) */
export const rampa = (f: number, ini: number, dur: number, ease: (n: number) => number = Easing.out(Easing.cubic)) =>
  interpolate(f, [ini, ini + dur], [0, 1], { ...CL, easing: ease });
/** 0 -> 1 com mola (passa um pouco do alvo e volta): entradas "pop" */
export const mola = (f: number, ini: number, fps = 30, damping = 11, stiffness = 170) =>
  spring({ frame: f - ini, fps, config: { damping, stiffness, mass: 0.7 } });
/** quantiza o frame: emPassos(f, 3) = 10 fps (pixel art), emPassos(f, 2.5) = 12 fps (stop-motion) */
export const emPassos = (f: number, n: number) => Math.floor(f / n) * n;
/** pseudo-aleatorio deterministico 0..1 */
export const ruido = (seed: number) => {
  const x = Math.sin(seed * 127.1 + 311.7) * 43758.5453;
  return x - Math.floor(x);
};
/** "texto com **destaque**" -> [{t, hi}] por palavra */
export const emPalavras = (s: string) =>
  s.split(/(\*\*[^*]+\*\*)/g).filter(Boolean).flatMap((p) => {
    const hi = p.startsWith("**");
    return (hi ? p.slice(2, -2) : p).split(/\s+/).filter(Boolean).map((t) => ({ t, hi }));
  });
export const SERIF = '"Instrument Serif", Georgia, serif';
export const MONO = '"JetBrains Mono", "Courier New", monospace';
type Filhos = { children?: React.ReactNode };
type Estilo = { style?: React.CSSProperties };

// ---------------------------------------------------------------- entradas
/** Entrada com mola. de: de onde vem. Base de quase tudo que "aparece". */
export const Pop: React.FC<Filhos & Estilo & { inicio?: number; de?: "escala" | "baixo" | "cima" | "esq" | "dir"; dist?: number }> = ({ children, inicio = 0, de = "escala", dist = 60, style }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = mola(f, inicio, fps);
  const d = (1 - p) * dist;
  const t = de === "escala" ? `scale(${0.6 + 0.4 * p})` : de === "baixo" ? `translateY(${d}px)` : de === "cima" ? `translateY(${-d}px)` : de === "esq" ? `translateX(${-d}px)` : `translateX(${d}px)`;
  return <div style={{ opacity: Math.min(1, rampa(f, inicio, 5) * 1.2), transform: t, ...style }}>{children}</div>;
};

/** Entrada escalonada: cada filho entra `passo` frames depois do anterior (grade de cartoes, passos numerados). */
export const Escalonado: React.FC<Filhos & Estilo & { inicio?: number; passo?: number; de?: "escala" | "baixo" | "cima" | "esq" | "dir" }> = ({ children, inicio = 0, passo = 6, de = "baixo", style }) => (
  <div style={style}>
    {React.Children.map(children, (c, i) => <Pop inicio={inicio + i * passo} de={de} dist={40}>{c}</Pop>)}
  </div>
);

/** Flutuacao parada (mascote, cartao, celular): sobe e desce em seno. */
export const Flutuar: React.FC<Filhos & { amp?: number; periodo?: number; giro?: number }> = ({ children, amp = 10, periodo = 70, giro = 1.5 }) => {
  const f = useCurrentFrame();
  const a = (f / periodo) * Math.PI * 2;
  return <div style={{ transform: `translateY(${Math.sin(a) * amp}px) rotate(${Math.sin(a * 0.5) * giro}deg)` }}>{children}</div>;
};

/** Pendulo amortecido: cracha ou placa que cai pendurada e balanca ate parar. */
export const Pendulo: React.FC<Filhos & { inicio?: number; angulo?: number }> = ({ children, inicio = 0, angulo = 14 }) => {
  const f = useCurrentFrame();
  const t = Math.max(0, f - inicio);
  const queda = rampa(f, inicio, 8, Easing.out(Easing.quad));
  const rot = angulo * Math.exp(-t / 16) * Math.cos(t / 3.2);
  return <div style={{ transformOrigin: "50% 0%", transform: `translateY(${(queda - 1) * 120}%) rotate(${rot}deg)`, opacity: f >= inicio ? 1 : 0 }}>{children}</div>;
};

/** Tremida de camera curta (impacto, carimbo, onomatopeia). */
export const Tremor: React.FC<Filhos & { inicio?: number; dur?: number; forca?: number }> = ({ children, inicio = 0, dur = 8, forca = 10 }) => {
  const f = useCurrentFrame();
  const k = f >= inicio && f < inicio + dur ? (1 - (f - inicio) / dur) * forca : 0;
  return <div style={{ position: "absolute", inset: 0, transform: `translate(${(ruido(f) - 0.5) * 2 * k}px, ${(ruido(f + 9) - 0.5) * 2 * k}px)` }}>{children}</div>;
};

/** Flash branco de corte (troca de estilo, mergulho de zoom). */
export const Flash: React.FC<{ em: number; dur?: number; cor?: string }> = ({ em, dur = 5, cor = "#fff" }) => {
  const f = useCurrentFrame();
  return <div style={{ position: "absolute", inset: 0, background: cor, opacity: interpolate(f, [em - 1, em, em + dur], [0, 0.9, 0], CL), pointerEvents: "none" }} />;
};

// ---------------------------------------------------------------- texto
/** Legenda palavra a palavra: cada frase acumula as palavras no ritmo da fala e some quando a proxima comeca.
 *  frases: [{ texto: "essa **semana**", inicio: 30, fim: 62 }] em frames. Destaque = italico serifado na cor de acento. */
export const LegendaPalavra: React.FC<Estilo & { frases: { texto: string; inicio: number; fim: number }[]; cor?: string; acento?: string; tamanho?: number; fonte?: string; serifaNoDestaque?: boolean }> = ({ frases, cor = "#fff", acento = "#ffb020", tamanho = 54, fonte = "Inter, sans-serif", serifaNoDestaque = true, style }) => {
  const f = useCurrentFrame();
  const fr = frases.find((x) => f >= x.inicio && f < x.fim);
  if (!fr) return null;
  const ps = emPalavras(fr.texto);
  const passo = (fr.fim - fr.inicio) * 0.75 / ps.length;
  return (
    <div style={{ textAlign: "center", fontFamily: fonte, fontWeight: 800, fontSize: tamanho, lineHeight: 1.15, color: cor, textShadow: "0 3px 14px rgba(0,0,0,.55)", ...style }}>
      {ps.map((p, i) => {
        const s = fr.inicio + i * passo;
        if (f < s) return null;
        const e = rampa(f, s, 4);
        return (
          <span key={i} style={{ display: "inline-block", marginRight: "0.26em", opacity: e, transform: `translateY(${(1 - e) * 10}px)`, ...(p.hi ? { color: acento, ...(serifaNoDestaque ? { fontFamily: SERIF, fontStyle: "italic", fontWeight: 500 } : {}) } : {}) }}>{p.t}</span>
        );
      })}
    </div>
  );
};

/** Frase que cresce palavra por palavra, com a ULTIMA palavra na cor de acento e cursor em bloco (tipografia cinetica). */
export const FraseCursor: React.FC<Estilo & { texto: string; inicio?: number; passo?: number; cor?: string; acento?: string; tamanho?: number }> = ({ texto, inicio = 0, passo = 7, cor = "#fff", acento = "#ff6a1a", tamanho = 84, style }) => {
  const f = useCurrentFrame();
  const ps = texto.split(/\s+/);
  const n = Math.max(0, Math.min(ps.length, Math.floor((f - inicio) / passo) + 1));
  const fim = f > inicio + ps.length * passo + 6;
  return (
    <div style={{ fontFamily: "Inter, sans-serif", fontWeight: 800, fontSize: tamanho, lineHeight: 1.1, color: cor, ...style }}>
      {ps.slice(0, n).map((p, i) => <span key={i} style={{ color: i === n - 1 ? acento : cor }}>{p}{i < n - 1 ? " " : ""}</span>)}
      {!fim || Math.floor(f / 8) % 2 === 0 ? <span style={{ display: "inline-block", width: tamanho * 0.14, height: tamanho * 0.85, background: acento, marginLeft: tamanho * 0.08, verticalAlign: "-10%" }} /> : null}
    </div>
  );
};

/** Texto sendo digitado, caractere por caractere, com cursor de linha. */
export const Digitando: React.FC<Estilo & { texto: string; inicio?: number; cps?: number; cursor?: string }> = ({ texto, inicio = 0, cps = 12, cursor = "#fff", style }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const n = Math.max(0, Math.min(texto.length, Math.floor(((f - inicio) / fps) * cps)));
  return (
    <span style={style}>
      {texto.slice(0, n)}
      <span style={{ opacity: Math.floor(f / 10) % 2 === 0 ? 1 : 0, borderLeft: `0.06em solid ${cursor}`, marginLeft: "0.04em" }}>&#8203;</span>
    </span>
  );
};

/** Numero que conta de `de` ate `ate`. Use fonte de digitos (VT323) para o efeito de placar. */
export const Contador: React.FC<Estilo & { de?: number; ate: number; inicio?: number; dur?: number; casas?: number; prefixo?: string; sufixo?: string }> = ({ de = 0, ate, inicio = 0, dur = 30, casas = 0, prefixo = "", sufixo = "", style }) => {
  const f = useCurrentFrame();
  const v = de + (ate - de) * rampa(f, inicio, dur, Easing.out(Easing.poly(4))); // poly chega exatamente em 1; Easing.exp para em 0,999
  return <span style={{ fontVariantNumeric: "tabular-nums", ...style }}>{prefixo}{v.toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas })}{sufixo}</span>;
};

/** Texto-adesivo: contorno branco grosso, sombra dura, entra "colando" com mola e leve giro. */
export const Adesivo: React.FC<Estilo & { texto: string; inicio?: number; cor?: string; fundo?: string; giro?: number; tamanho?: number }> = ({ texto, inicio = 0, cor = "#1a1a1a", fundo = "#ffb020", giro = -5, tamanho = 64, style }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = mola(f, inicio, fps, 9, 200);
  return (
    <div style={{ display: "inline-block", padding: "0.18em 0.5em", background: fundo, color: cor, fontFamily: "Inter, sans-serif", fontWeight: 900, fontSize: tamanho, borderRadius: tamanho * 0.3, border: `${tamanho * 0.09}px solid #fff`, boxShadow: "0 10px 0 rgba(0,0,0,.25)", transform: `rotate(${giro}deg) scale(${1.7 - 0.7 * p}) perspective(600px) rotateX(${(1 - p) * 40}deg)`, opacity: Math.min(1, p * 2), ...style }}>{texto}</div>
  );
};

/** Carimbo: cai grande, bate, treme e deixa a marca inclinada (CERTIFICADO, APROVADO, licenca). */
export const Carimbo: React.FC<Estilo & { texto: string; inicio?: number; cor?: string; giro?: number; tamanho?: number }> = ({ texto, inicio = 0, cor = "#1f7a4d", giro = -7, tamanho = 44, style }) => {
  const f = useCurrentFrame();
  const p = rampa(f, inicio, 5, Easing.in(Easing.cubic));
  const tr = f >= inicio + 5 && f < inicio + 10 ? (ruido(f) - 0.5) * 6 : 0;
  return (
    <div style={{ display: "inline-block", padding: "0.25em 0.7em", border: `${tamanho * 0.1}px double ${cor}`, color: cor, fontFamily: MONO, fontSize: tamanho, letterSpacing: "0.12em", textTransform: "uppercase", opacity: f < inicio ? 0 : 0.35 + 0.65 * p, transform: `translate(${tr}px, ${tr}px) rotate(${giro}deg) scale(${2.4 - 1.4 * p})`, ...style }}>{texto}</div>
  );
};

// ---------------------------------------------------------------- desenho
/** Traco que se desenha (seta, sublinhado, contorno). d em coordenadas do viewBox. */
export const Traco: React.FC<{ d: string; inicio?: number; dur?: number; cor?: string; larg?: number; viewBox: string; tracejado?: boolean } & Estilo> = ({ d, inicio = 0, dur = 14, cor = "#111", larg = 4, viewBox, tracejado, style }) => {
  const f = useCurrentFrame();
  const p = rampa(f, inicio, dur);
  const id = `tr-${d.length}-${inicio}`;
  return (
    <svg viewBox={viewBox} style={{ position: "absolute", inset: 0, width: "100%", height: "100%", overflow: "visible", ...style }}>
      {tracejado ? (
        // tracejado nao combina com dashoffset: revela com mascara que se desenha
        <>
          <mask id={id} maskUnits="userSpaceOnUse" x={-10000} y={-10000} width={20000} height={20000}><path d={d} fill="none" stroke="#fff" strokeWidth={larg * 3} pathLength={1} strokeDasharray={1} strokeDashoffset={1 - p} /></mask>
          <path d={d} fill="none" stroke={cor} strokeWidth={larg} strokeDasharray={`${larg * 2.5} ${larg * 2}`} mask={`url(#${id})`} />
        </>
      ) : (
        <path d={d} fill="none" stroke={cor} strokeWidth={larg} strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - p} />
      )}
    </svg>
  );
};

/** Selo de check: circulo enche e o "v" se desenha (itens certificados, checklist). */
export const Check: React.FC<{ inicio?: number; cor?: string; tamanho?: number }> = ({ inicio = 0, cor = "#1f7a4d", tamanho = 48 }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = mola(f, inicio, fps);
  return (
    <svg width={tamanho} height={tamanho} viewBox="0 0 48 48" style={{ transform: `scale(${p})`, flexShrink: 0 }}>
      <circle cx={24} cy={24} r={22} fill={cor} />
      <path d="M13 25 L21 33 L36 16" fill="none" stroke="#fff" strokeWidth={5} strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - rampa(f, inicio + 4, 8)} />
    </svg>
  );
};

/** Rabisco tremido: contorno a mao que "ferve" (troca de forma a cada 3 frames) em volta de uma area.
 *  larg em unidades do viewBox 0..100 (1.4 = traco medio). Posicione com style={{ inset: ... }}. */
export const Rabisco: React.FC<{ inicio?: number; cor?: string; larg?: number; voltas?: number } & Estilo> = ({ inicio = 0, cor = "#ffd24a", larg = 1.4, voltas = 1.15, style }) => {
  const f = useCurrentFrame();
  const seed = Math.floor(f / 3);
  const N = 40;
  const pts = Array.from({ length: Math.round(N * voltas) + 1 }, (_, i) => {
    const a = (i / N) * Math.PI * 2 - Math.PI / 2;
    const r = 44 + (ruido(i * 3.1 + seed) - 0.5) * 7;
    return `${50 + Math.cos(a) * r},${50 + Math.sin(a) * r * 0.92}`;
  });
  return (
    <svg viewBox="0 0 100 100" preserveAspectRatio="none" style={{ position: "absolute", inset: 0, width: "100%", height: "100%", overflow: "visible", ...style }}>
      <polyline points={pts.join(" ")} fill="none" stroke={cor} strokeWidth={larg} strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - rampa(f, inicio, 12)} />
    </svg>
  );
};

/** Borda de destaque que acende em volta de um item (o 1o do ranking) e pulsa uma vez. */
export const Destaque: React.FC<Filhos & { inicio?: number; cor?: string; larg?: number; raio?: number }> = ({ children, inicio = 0, cor = "#76b900", larg = 6, raio = 0 }) => {
  const f = useCurrentFrame();
  const p = rampa(f, inicio, 6);
  const pulso = interpolate(f, [inicio + 6, inicio + 12, inicio + 20], [0, 10, 0], CL);
  return <div style={{ position: "relative", borderRadius: raio, boxShadow: `0 0 0 ${larg * p}px ${cor}, 0 0 0 ${larg * p + pulso}px ${cor}55` }}>{children}</div>;
};

// ---------------------------------------------------------------- interface
/** Lista numerada com o item atual aceso. revelar=true mostra os nomes so ate o item atual (lista que vai se revelando). */
export const ListaProgresso: React.FC<Estilo & { itens: string[]; tempos: number[]; colunas?: number; revelar?: boolean; cor?: string; acento?: string; tamanho?: number }> = ({ itens, tempos, colunas = 2, revelar = false, cor = "rgba(255,255,255,.75)", acento = "#ffb020", tamanho = 26, style }) => {
  const f = useCurrentFrame();
  const ativo = tempos.reduce((a, t, i) => (f >= t ? i : a), -1);
  const porCol = Math.ceil(itens.length / colunas);
  return (
    <div style={{ display: "grid", gridTemplateColumns: `repeat(${colunas}, 1fr)`, gridAutoFlow: "column", gridTemplateRows: `repeat(${porCol}, auto)`, columnGap: tamanho, rowGap: tamanho * 0.28, fontFamily: "Inter, sans-serif", fontWeight: 700, fontSize: tamanho, ...style }}>
      {itens.map((t, i) => (
        <div key={i} style={{ color: i === ativo ? acento : cor, display: "flex", gap: "0.5em", transform: `translateX(${i === ativo ? rampa(f, tempos[i], 5) * 6 : 0}px)` }}>
          <span style={{ opacity: 0.6, fontSize: "0.7em", alignSelf: "center" }}>{String(i + 1).padStart(2, "0")}</span>
          <span style={{ opacity: revelar && i > ativo ? 0 : 1 }}>{t}</span>
        </div>
      ))}
    </div>
  );
};

/** Troca de cartao: cada filho fica visivel do seu tempo ate o proximo, entrando com pop (exemplo ao lado do rosto, card do comparativo). */
export const TrocaCartao: React.FC<Filhos & Estilo & { tempos: number[] }> = ({ children, tempos, style }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const ativo = tempos.reduce((a, t, i) => (f >= t ? i : a), -1);
  const c = React.Children.toArray(children)[ativo];
  if (!c) return null;
  const p = mola(f, tempos[ativo], fps, 13, 200);
  return <div style={{ transform: `scale(${0.85 + 0.15 * p})`, opacity: Math.min(1, p * 2), ...style }}>{c}</div>;
};

/** Janela de navegador desenhada (sem marca): barra com tres bolinhas e endereco. */
export const JanelaNavegador: React.FC<Filhos & Estilo & { url?: string }> = ({ children, url = "", style }) => (
  <div style={{ background: "#fff", border: "4px solid #1a1a1a", boxShadow: "8px 8px 0 rgba(0,0,0,.25)", ...style }}>
    <div style={{ display: "flex", alignItems: "center", gap: 8, padding: "10px 14px", borderBottom: "4px solid #1a1a1a", background: "#eeeae0" }}>
      {["#e0564a", "#e8b339", "#58a55c"].map((c) => <div key={c} style={{ width: 16, height: 16, borderRadius: 99, background: c }} />)}
      <div style={{ flex: 1, marginLeft: 8, padding: "4px 12px", border: "2px solid #1a1a1a", background: "#fff", fontFamily: MONO, fontSize: 22 }}>{url}</div>
    </div>
    <div style={{ padding: 14 }}>{children}</div>
  </div>
);

/** Celular desenhado (sem marca) com conteudo dentro; entra girando de lado e fica flutuando. */
export const Celular: React.FC<Filhos & Estilo & { inicio?: number; largura?: number }> = ({ children, inicio = 0, largura = 300, style }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = mola(f, inicio, fps, 14, 120);
  return (
    <div style={{ width: largura, aspectRatio: "9 / 19", borderRadius: largura * 0.14, border: `${largura * 0.035}px solid #111`, background: "#fff", overflow: "hidden", boxShadow: "0 30px 60px rgba(0,0,0,.45)", transform: `perspective(1200px) translateX(${(1 - p) * 60}%) rotateY(${-28 + 18 * p}deg) translateY(${Math.sin(f / 22) * 8}px)`, opacity: Math.min(1, p * 2), ...style }}>
      <div style={{ width: "34%", height: largura * 0.06, background: "#111", borderRadius: 99, margin: `${largura * 0.03}px auto 0` }} />
      {children}
    </div>
  );
};

/** Conteudo rolando dentro de uma moldura (pagina, README, feed). dist em px. */
export const Rolagem: React.FC<Filhos & Estilo & { inicio?: number; dur?: number; dist: number }> = ({ children, inicio = 0, dur = 90, dist, style }) => {
  const f = useCurrentFrame();
  return (
    <div style={{ overflow: "hidden", ...style }}>
      <div style={{ transform: `translateY(${-dist * rampa(f, inicio, dur, Easing.inOut(Easing.quad))}px)` }}>{children}</div>
    </div>
  );
};

/** Campo de comentario: digita o texto, o botao e apertado e a resposta aparece (CTA "comenta X"). */
export const CampoComentario: React.FC<Estilo & { texto: string; inicio?: number; botao?: string; resposta?: string; acento?: string }> = ({ texto, inicio = 0, botao = "Publicar", resposta, acento = "#ff6a1a", style }) => {
  const f = useCurrentFrame();
  const fimDigita = inicio + Math.ceil((texto.length / 10) * 30);
  const aperto = interpolate(f, [fimDigita + 6, fimDigita + 9, fimDigita + 13], [1, 0.9, 1], CL);
  return (
    <div style={{ fontFamily: "Inter, sans-serif", ...style }}>
      <div style={{ display: "flex", gap: 12, alignItems: "stretch" }}>
        <div style={{ flex: 1, padding: "16px 22px", border: "2px solid rgba(255,255,255,.25)", borderRadius: 10, color: "#fff", fontSize: 44, fontWeight: 700 }}>
          <Digitando texto={texto} inicio={inicio} cps={10} />
        </div>
        <div style={{ display: "flex", alignItems: "center", padding: "0 26px", background: acento, color: "#111", fontWeight: 800, fontSize: 26, borderRadius: 10, transform: `scale(${aperto})`, opacity: f >= inicio ? 1 : 0.4 }}>{botao}</div>
      </div>
      {resposta ? <div style={{ marginTop: 14, color: "rgba(255,255,255,.75)", fontSize: 24, opacity: rampa(f, fimDigita + 16, 8) }}>{resposta}</div> : null}
    </div>
  );
};

/** Balao de comentario (desenho proprio, nao imita app): sobe com mola, inclina um pouco, digita o texto. */
export const BalaoComentario: React.FC<Estilo & { nome: string; texto: string; inicio?: number }> = ({ nome, texto, inicio = 0, style }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = mola(f, inicio, fps);
  return (
    <div style={{ display: "inline-flex", gap: 16, alignItems: "flex-start", padding: "18px 24px", background: "#fff", borderRadius: 26, boxShadow: "0 16px 40px rgba(0,0,0,.35)", fontFamily: "Inter, sans-serif", transform: `translateY(${(1 - p) * 120}px) rotate(${-3 * p}deg)`, opacity: Math.min(1, p * 2), ...style }}>
      <div style={{ width: 56, height: 56, borderRadius: 99, background: "#c9c2ff", display: "flex", alignItems: "center", justifyContent: "center", fontWeight: 800, fontSize: 28, color: "#3b2fa8" }}>{nome[0]?.toUpperCase()}</div>
      <div>
        <div style={{ fontWeight: 800, fontSize: 24, color: "#555" }}>{nome}</div>
        <div style={{ fontWeight: 600, fontSize: 32, color: "#111", maxWidth: 560 }}><Digitando texto={texto} inicio={inicio + 8} cps={26} cursor="transparent" /></div>
      </div>
    </div>
  );
};

/** Onda sonora / barras de audio animadas (linha do tempo de edicao, "mundo de interface"). */
export const OndaSonora: React.FC<Estilo & { barras?: number; cor?: string; altura?: number }> = ({ barras = 48, cor = "#3ddc97", altura = 80, style }) => {
  const f = useCurrentFrame();
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 3, height: altura, ...style }}>
      {Array.from({ length: barras }, (_, i) => {
        const h = 0.15 + 0.85 * Math.abs(Math.sin(i * 0.7 + f * 0.18) * (0.4 + 0.6 * ruido(i)));
        return <div key={i} style={{ flex: 1, height: `${h * 100}%`, background: cor, borderRadius: 2 }} />;
      })}
    </div>
  );
};

// ---------------------------------------------------------------- camera e cena
/** Zoom de soco: corte seco de aproximacao para enfatizar uma palavra, e volta. origem = ponto de interesse. */
export const ZoomSoco: React.FC<Filhos & { em: number; dur?: number; escala?: number; origem?: string }> = ({ children, em, dur = 24, escala = 1.25, origem = "50% 32%" }) => {
  const f = useCurrentFrame();
  const s = f >= em && f < em + dur ? interpolate(f, [em, em + 3, em + 6], [1, escala + 0.06, escala], CL) : 1;
  return <div style={{ position: "absolute", inset: 0, transform: `scale(${s})`, transformOrigin: origem }}>{children}</div>;
};

/** Mergulho de zoom: a cena acelera para dentro de um ponto (use com <Flash> e a cena seguinte entrando de 0.2 a 1). */
export const ZoomMergulho: React.FC<Filhos & { inicio: number; dur?: number; origem?: string; ate?: number }> = ({ children, inicio, dur = 14, origem = "50% 50%", ate = 30 }) => {
  const f = useCurrentFrame();
  const p = rampa(f, inicio, dur, Easing.in(Easing.exp));
  return <div style={{ position: "absolute", inset: 0, transform: `scale(${1 + (ate - 1) * p})`, transformOrigin: origem, filter: `blur(${p * 6}px)` }}>{children}</div>;
};

/** Recuo que revela: a cena em tela cheia encolhe ate caber num retangulo (a "tela" de um objeto desenhado ao redor). */
export const RecuoRevela: React.FC<Filhos & { inicio: number; dur?: number; alvo: { x: number; y: number; escala: number }; moldura?: React.ReactNode }> = ({ children, inicio, dur = 24, alvo, moldura }) => {
  const f = useCurrentFrame();
  const p = rampa(f, inicio, dur, Easing.inOut(Easing.cubic));
  return (
    <>
      <div style={{ position: "absolute", inset: 0, opacity: rampa(f, inicio, 8) }}>{moldura}</div>
      <div style={{ position: "absolute", inset: 0, transformOrigin: "0 0", transform: `translate(${alvo.x * p}px, ${alvo.y * p}px) scale(${1 - (1 - alvo.escala) * p})`, overflow: "hidden" }}>{children}</div>
    </>
  );
};

/** Antes e depois: uma cortina varre da direita pra esquerda revelando `depois` sobre `antes`. */
export const AntesDepois: React.FC<{ antes: React.ReactNode; depois: React.ReactNode; inicio?: number; dur?: number; cor?: string }> = ({ antes, depois, inicio = 0, dur = 30, cor = "#fff" }) => {
  const f = useCurrentFrame();
  const x = 100 - 100 * rampa(f, inicio, dur, Easing.inOut(Easing.cubic));
  const pilula = (t: string, lado: "left" | "right"): React.ReactNode => (
    <div style={{ position: "absolute", bottom: 24, [lado]: 24, padding: "6px 18px", borderRadius: 99, background: "rgba(0,0,0,.6)", color: "#fff", fontFamily: "Inter, sans-serif", fontWeight: 700, fontSize: 26 }}>{t}</div>
  );
  return (
    <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
      <div style={{ position: "absolute", inset: 0 }}>{antes}{pilula("antes", "left")}</div>
      <div style={{ position: "absolute", inset: 0, clipPath: `inset(0 0 0 ${x}%)` }}>{depois}{pilula("depois", "right")}</div>
      <div style={{ position: "absolute", top: 0, bottom: 0, left: `${x}%`, width: 5, background: cor, transform: "translateX(-50%)", opacity: x > 0.5 && x < 99.5 ? 1 : 0 }} />
    </div>
  );
};

/** Parede de manchetes: grade inclinada de recortes rolando; a manchete `foco` cresce e as outras escurecem. */
export const ParedeManchetes: React.FC<{ manchetes: string[]; foco?: number; inicioFoco?: number }> = ({ manchetes, foco = 0, inicioFoco = 20 }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = mola(f, inicioFoco, fps, 14, 120);
  return (
    <div style={{ position: "absolute", inset: "-15%", display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 22, alignContent: "center", transform: `perspective(1400px) rotateX(16deg) rotateZ(-5deg) translateY(${-f * 0.6}px)` }}>
      {manchetes.map((m, i) => (
        <div key={i} style={{ padding: "20px 22px", background: "#f3ecdc", color: "#1a1a1a", fontFamily: SERIF, fontWeight: 700, fontSize: 34, lineHeight: 1.1, boxShadow: "0 8px 20px rgba(0,0,0,.35)", transform: `rotate(${(ruido(i) - 0.5) * 5}deg) scale(${i === foco ? 1 + 0.4 * p : 1})`, filter: i === foco ? "none" : `brightness(${1 - 0.5 * p}) blur(${2.5 * p}px)`, zIndex: i === foco ? 2 : 1, position: "relative" }}>{m}</div>
      ))}
    </div>
  );
};

/** Fundo que troca de cor por capitulo (cada capitulo do explicador tem a sua). capitulos em ordem de inicio. */
export const FundoCapitulo: React.FC<{ capitulos: { inicio: number; cor: string }[]; transicao?: number }> = ({ capitulos, transicao = 10 }) => {
  const f = useCurrentFrame();
  const i = capitulos.reduce((a, c, k) => (f >= c.inicio ? k : a), 0);
  const ant = capitulos[Math.max(0, i - 1)].cor;
  const cor = i === 0 ? capitulos[0].cor : interpolateColors(f, [capitulos[i].inicio, capitulos[i].inicio + transicao], [ant, capitulos[i].cor]);
  return <div style={{ position: "absolute", inset: 0, background: cor }} />;
};

/** Rotulo pequeno de capitulo no topo: "FIG. 03 · O PROBLEMA". */
export const EtiquetaFig: React.FC<Estilo & { n: number; texto: string; cor?: string }> = ({ n, texto, cor = "#1a1a1a", style }) => (
  <div style={{ fontFamily: MONO, fontSize: 24, letterSpacing: "0.14em", textTransform: "uppercase", color: cor, opacity: 0.7, ...style }}>FIG. {String(n).padStart(2, "0")} · {texto}</div>
);

/** Ceu que vai do entardecer a noite ao longo da cena (dialogo no terraco). p: 0 = entardecer, 1 = noite. */
export const corDoCeu = (p: number) => ({
  topo: interpolateColors(p, [0, 0.5, 1], ["#f7b24a", "#7a4f9a", "#141a3a"]),
  base: interpolateColors(p, [0, 0.5, 1], ["#f26b3a", "#c05a7a", "#3a2f6b"]),
});

// ---------------------------------------------------------------- narracao (modo esteira)
export type PalavraFalada = { word: string; start: number; end: number };

/** agrupa as palavras do Whisper em frases curtas: quebra em pontuacao, em pausa longa ou a cada `max` palavras */
export const emFrasesFaladas = (words: PalavraFalada[], max = 5) => {
  const frases: PalavraFalada[][] = [];
  let atual: PalavraFalada[] = [];
  words.forEach((w, i) => {
    atual.push(w);
    const prox = words[i + 1];
    const pontua = /[.!?;:]$/.test(w.word.trim());
    const pausa = prox ? prox.start - w.end > 0.45 : true;
    if (atual.length >= max || pontua || pausa || !prox) { frases.push(atual); atual = []; }
  });
  return frases;
};

/** Legenda sincronizada com a fala real (palavras com tempo, em segundos). Cada palavra aparece quando e dita;
 *  a palavra do momento ganha a cor de acento. `destaque(palavra)` marca termos que ficam em italico serifado. */
export const LegendaFala: React.FC<Estilo & { words: PalavraFalada[]; cor?: string; acento?: string; tamanho?: number; fonte?: string; destaque?: (w: string) => boolean }> = ({ words, cor = "#fff", acento = "#ffb020", tamanho = 54, fonte = "Inter, sans-serif", destaque, style }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = f / fps;
  const frases = React.useMemo(() => emFrasesFaladas(words), [words]);
  const fr = frases.find((x) => t >= x[0].start - 0.08 && t < x[x.length - 1].end + 0.25) ?? null;
  if (!fr) return null;
  return (
    <div style={{ textAlign: "center", fontFamily: fonte, fontWeight: 800, fontSize: tamanho, lineHeight: 1.15, color: cor, ...style }}>
      {fr.map((w, i) => {
        if (t < w.start - 0.04) return null;
        const e = rampa(f, Math.round((w.start - 0.04) * fps), 4);
        const agora = t >= w.start - 0.04 && t <= w.end + 0.06;
        const hi = destaque?.(w.word) ?? false;
        return (
          <span key={i} style={{ display: "inline-block", marginRight: "0.26em", opacity: e, transform: `translateY(${(1 - e) * 10}px)`, color: agora ? acento : cor, ...(hi ? { fontFamily: SERIF, fontStyle: "italic", fontWeight: 500 } : {}) }}>{w.word.trim()}</span>
        );
      })}
    </div>
  );
};

/** Avatar circular (apresentadora) com anel que pulsa enquanto ha fala. `video` ou `imagem` sao caminhos em public/ ou URLs. */
export const AvatarPip: React.FC<Estilo & { video?: string; imagem?: string; words?: PalavraFalada[]; tamanho?: number; anel?: string }> = ({ video, imagem, words = [], tamanho = 188, anel = "#ffb020", style }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = f / fps;
  const falando = words.length ? words.some((w) => t >= w.start - 0.05 && t <= w.end + 0.08) : true;
  const url = (u?: string) => (!u ? undefined : /^(https?:|data:|\/)/.test(u) ? u : staticFile(u));
  const v = url(video), im = url(imagem);
  if (!v && !im) return null;
  const midia: React.CSSProperties = { width: "100%", height: "100%", objectFit: "cover", objectPosition: "center 16%" };
  return (
    <div style={{ width: tamanho, height: tamanho, borderRadius: "50%", boxShadow: `0 0 0 ${falando ? 5 + Math.sin(f * 0.35) * 2 : 3}px ${anel}, 0 12px 30px rgba(0,0,0,.45)`, overflow: "hidden", background: "#111", ...style }}>
      {v ? <OffthreadVideo src={v} muted style={midia} /> : <Img src={im as string} style={midia} />}
    </div>
  );
};
