// O mundo vivo da arena (Felipe, 30/12/2026: "eu quero tipo um jogo"): cada modelo é um herói que anda pelo mapa
// conforme o banco diz onde ele está. Clicar num herói abre a ficha.
import React from "react";
import { AbsoluteFill, interpolate, random, useCurrentFrame } from "remotion";
import { curto, H, L, Monstro, MONSTROS, OURO, SERIFA, Tribuna, W, type Heroi, type Mundo } from "./main";
import { corDe, DE_PE, Fogo, Gladiador } from "../mito/prometeu/Lutadores";
import { armaDe } from "../mito/prometeu/dados";
import { Arma, matiz } from "./Armas";

const PERGAMINHO = "#f4e7c5", TINTA = "#1b1408";
const LUGARES: Record<string, { nome: string; faz: string; x: number; y: number; rx: number; cor: string; col: number }> = {
  acampamento: { nome: "Arsenal", faz: "no disco · ? = sem teste", x: 205, y: 450, rx: 175, cor: "#8aa15c", col: 3 },
  portao: { nome: "Portão das Provas", faz: "esperando pela arma", x: 215, y: 215, rx: 130, cor: "#c9a86a", col: 3 },
  arena: { nome: "Coliseu", faz: "o Prometeu testa", x: 600, y: 285, rx: 230, cor: "#d8b877", col: 1 },
  campanha: { nome: "Campo de Batalha", faz: "empunhada por quem chamou", x: 985, y: 185, rx: 155, cor: "#b5754a", col: 3 },
  tartaro: { nome: "Tártaro", faz: "acorrentada", x: 600, y: 505, rx: 130, cor: "#7a2e22", col: 3 },
  hades: { nome: "Hades", faz: "apagada do disco", x: 990, y: 455, rx: 175, cor: "#4a4a63", col: 3 },
};
const PASSOS = 75;       // 2,5 s para atravessar

const vaga = (lugar: string, i: number, n: number): [number, number] => {
  const l = LUGARES[lugar];
  if (lugar === "arena") return [l.x - 110 - i * 60, l.y + 15];
  const col = Math.min(l.col, Math.max(1, n)), lin = Math.floor(i / col), nesta = Math.min(col, n - lin * col);
  const linhas = Math.ceil(n / col), desvio = linhas > 1 ? (lin % 2 ? 27 : -27) : 0;       // a 2ª fileira fica entre os nomes
  return [l.x + (i % col - (nesta - 1) / 2) * 108 + desvio, l.y - 8 + lin * 92 - (linhas - 1) * 76];
};

const Mapa: React.FC<{ q: number }> = ({ q }) => (
  <g>
    <rect width={W} height={H} fill="#12344a" />
    {Array.from({ length: 34 }, (_, i) => {
      const x = random("mx" + i) * W, y = random("my" + i) * H;
      return <path key={i} d={`M${x + Math.sin(q / 25 + i) * 14},${y} q14,-9 28,0 q14,9 28,0`} fill="none" stroke="#5f9bb5" strokeWidth={3} opacity={0.3} />;
    })}
    <path d="M40,130 Q140,40 420,90 Q620,30 830,80 Q1090,50 1165,170 Q1190,330 1150,450 Q1180,590 990,590 Q800,620 660,600 Q440,625 280,585 Q60,610 35,450 Q10,300 40,130 Z" fill="#7d8f56" stroke="#e3cf97" strokeWidth={9} />
    <path d="M190,450 Q330,330 215,215 M215,215 Q380,190 600,285 Q780,210 985,185 M600,285 L620,520 M985,185 Q1060,330 995,470 M190,450 Q380,420 600,285" fill="none" stroke="#e3cf97" strokeWidth={10} strokeDasharray="4 16" strokeLinecap="round" opacity={0.75} />
    {Object.entries(LUGARES).map(([id, l]) => (
      <g key={id}>
        <ellipse cx={l.x} cy={l.y + 30} rx={l.rx} ry={l.rx * 0.36} fill={l.cor} stroke={TINTA} strokeWidth={3} opacity={0.93} />
      </g>
    ))}
    {/* o Coliseu */}
    <g transform="translate(600,215)">
      {Array.from({ length: 11 }, (_, i) => { const x = -200 + i * 40; return (
        <g key={i} transform={`translate(${x},${Math.abs(i - 5) * 6 - 40})`}><rect x={-7} y={-8} width={14} height={62} fill={PERGAMINHO} {...L} strokeWidth={2} /><rect x={-12} y={-16} width={24} height={9} fill={PERGAMINHO} {...L} strokeWidth={2} /></g>); })}
    </g>
    {/* o portão */}
    <g transform="translate(215,150)"><path d="M-55,60 V0 H55 V60 M-70,0 H70 L0,-34 Z" fill={PERGAMINHO} {...L} /></g>
    {/* a fogueira do acampamento */}
    <path d="M60,425 H350 M60,500 H350" stroke="#7a4f2b" strokeWidth={9} strokeLinecap="round" />
    <g transform="translate(55,505) scale(.55)"><Fogo f={q} /></g>
    {/* a lava */}
    {Array.from({ length: 9 }, (_, i) => <circle key={i} cx={530 + i * 22} cy={575 - ((q + i * 17) % 40)} r={4 + (i % 3)} fill="#ff6a2a" opacity={0.8} />)}
    {/* a boca do Hades */}
    <path d="M1070,500 Q1070,420 1105,420 Q1140,420 1140,500 Z" fill="#0b0912" {...L} />
  </g>
);

export const MundoVivo: React.FC<{ mundo: Mundo }> = ({ mundo }) => {
  const q = useCurrentFrame();
  const [aberto, setAberto] = React.useState<string>("");
  const rotas = React.useRef(new Map<string, { de: [number, number]; para: [number, number]; ini: number }>());
  const golpe = React.useRef({ n: -1, quando: -99 });
  const onde: Record<string, Heroi[]> = {};
  mundo.herois.forEach((h) => (onde[h.lugar] = onde[h.lugar] || []).push(h));

  const posicoes = mundo.herois.map((h) => {
    const para = vaga(h.lugar, onde[h.lugar].indexOf(h), onde[h.lugar].length);
    let r = rotas.current.get(h.modelo);
    const em = (x: typeof r): [number, number] => {
      const t = interpolate(q - x!.ini, [0, PASSOS], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }), e = t * t * (3 - 2 * t);
      return [x!.de[0] + (x!.para[0] - x!.de[0]) * e, x!.de[1] + (x!.para[1] - x!.de[1]) * e];
    };
    if (!r) r = { de: para, para, ini: q - PASSOS };
    else if (r.para[0] !== para[0] || r.para[1] !== para[1]) r = { de: em(r), para, ini: q };
    rotas.current.set(h.modelo, r);
    const [x, y] = em(r);
    return { h, x, y, andando: q - r.ini < PASSOS };
  }).sort((a, b) => a.y - b.y);

  const luta = mundo.luta;
  if (luta && luta.golpes !== golpe.current.n) golpe.current = { n: luta.golpes, quando: q };
  const fase = q - golpe.current.quando, ataca = luta && (fase < 14 || q % 45 < 14);
  const f = fase < 14 ? fase : q % 45;
  const ficha = mundo.herois.find((h) => h.modelo === aberto);
  const vazio = !mundo.herois.length;

  return (
    <AbsoluteFill style={{ fontFamily: SERIFA }} onClick={() => setAberto("")}>
      <svg viewBox={`0 0 ${W} ${H}`}>
        <Mapa q={q} />
        {luta && (
          <g transform={`translate(${700 + (ataca && f > 4 && f < 9 ? (f % 2 ? 7 : -7) : 0)},325) scale(.85)`}>
            <Monstro f={luta.funcao} mortas={0} golpe={ataca ? f - 4 : -1} />
            {ataca && f > 3 && f < 10 && <g transform="translate(-95,-10)" stroke="#fff6d5" strokeWidth={7} strokeLinecap="round">{[0, 45, 90, 135, 180, 225, 270, 315].map((a) => <line key={a} x1={20} x2={55} transform={`rotate(${a})`} />)}</g>}
          </g>
        )}
        <Tribuna x={385} y={290} s={0.55} />
        {posicoes.map(({ h, x, y, andando }) => {
          const lutando = h.lugar === "arena" && !andando, morto = h.lugar === "hades" && !andando;
          const pulo = andando ? Math.abs(Math.sin(q / 4)) * 9 : Math.sin(q / 14 + matiz(h.modelo)) * 2;
          const avanca = lutando && ataca ? interpolate(f, [0, 5, 13], [0, 62, 0], { extrapolateRight: "clamp" }) : 0;
          return (
            <g key={h.modelo} data-heroi={h.modelo} transform={`translate(${x + avanca},${y - pulo})`} style={{ cursor: "pointer" }} onClick={(e) => { e.stopPropagation(); setAberto(h.modelo); }}>
              <ellipse cy={34 + pulo} rx={26} ry={6} fill="#000" opacity={0.3} />
              {aberto === h.modelo && <ellipse cy={34 + pulo} rx={38} ry={11} fill="none" stroke={OURO} strokeWidth={4} />}
              <rect x={-36} y={-62} width={72} height={104} fill="transparent" />
              {lutando || (h.lugar === "campanha" && !andando) ? (
                <g transform={`translate(0,34) scale(${lutando ? 0.72 : 0.56})`}>
                  <Gladiador f={q + matiz(h.modelo)} arma={armaDe(h.arma.nome)} cor={corDe(h.modelo)}
                    l={{ ...DE_PE, ang: lutando && ataca ? interpolate(f, [0, 5, 8, 14], [-105, 70, 70, 18], { extrapolateRight: "clamp" }) : 18 }} />
                </g>
              ) : (
                <g transform={`translate(-6,4) rotate(${andando ? -30 : -68}) scale(.62)`}><Arma nome={h.arma.nome} cinza={morto || h.lugar === "portao"} /></g>
              )}
              {h.empunha && !andando && <text y={-62} textAnchor="middle" fontSize={11} fontWeight={800} fill={PERGAMINHO} stroke={TINTA} strokeWidth={4} paintOrder="stroke">{h.lugar === "portao" ? "pedida por" : "com"} {h.empunha}</text>}
              {!h.notas.length && !lutando && <g transform="translate(-30,-46)"><circle r={11} fill={PERGAMINHO} stroke={TINTA} strokeWidth={2} /><text y={5} textAnchor="middle" fontSize={15} fontWeight={800} fill="#9c2f27">?</text></g>}
              {h.na_fila > 0 && <g transform="translate(24,-48)"><circle r={13} fill="#d9534f" stroke={TINTA} strokeWidth={2} /><text y={5} textAnchor="middle" fontSize={14} fontWeight={800} fill="#fff">{h.na_fila}</text></g>}
              {h.lugar === "tartaro" && <path d="M-30,6 Q0,26 30,6" fill="none" stroke="#b9b9c4" strokeWidth={6} strokeDasharray="10 5" />}
            </g>
          );
        })}
        {posicoes.map(({ h, x, y }) => (   // os nomes numa camada por cima: ninguém tapa o nome do vizinho
          <text key={"n" + h.modelo} x={x} y={y + 52} textAnchor="middle" fontSize={10.5} fontWeight={800} fill={PERGAMINHO} stroke={TINTA} strokeWidth={4} paintOrder="stroke" pointerEvents="none">
            <tspan x={x} fill={OURO}>{h.arma.nome.split(" · ")[0]}</tspan><tspan x={x} dy={12}>{curto(h.modelo)}</tspan></text>
        ))}
        {Object.entries(LUGARES).map(([id, l]) => (
          <g key={id} transform={`translate(${l.x},${l.y + 30 + l.rx * 0.36 + 2})`}>
            <rect x={-112} y={-14} width={224} height={34} rx={7} fill="#140c04" opacity={0.86} stroke={OURO} strokeWidth={1.5} />
            <text textAnchor="middle" fontSize={15} fontWeight={800} fill={OURO}>{l.nome.toUpperCase()} · {(onde[id] || []).length}</text>
            <text y={14} textAnchor="middle" fontSize={10.5} fill={PERGAMINHO}>{l.faz}</text>
          </g>
        ))}
      </svg>
      <div style={{ position: "absolute", top: 10, left: 0, right: 0, textAlign: "center", color: PERGAMINHO, fontSize: 22, fontWeight: 800, textShadow: "0 2px 8px #000", pointerEvents: "none" }}>
        {luta ? `Prometeu testa ${mundo.herois.find((h) => h.modelo === luta.modelo)?.arma.nome || curto(luta.modelo)} contra ${MONSTROS[luta.funcao]?.nome} · golpe ${luta.golpes + 1} de ${luta.total}` : vazio ? "O mundo está vazio" : "A forja aguarda a próxima arma"}
      </div>
      {ficha && (
        <div onClick={(e) => e.stopPropagation()} style={{ position: "absolute", top: 50, right: 16, width: 300, background: PERGAMINHO, color: TINTA, border: `4px double ${OURO}`, borderRadius: 8, padding: "12px 16px", boxShadow: "0 10px 30px #000c" }}>
          <div style={{ fontSize: 20, fontWeight: 800 }}>{ficha.arma.icone} {ficha.arma.nome}</div>
          <div style={{ fontSize: 14, fontFamily: "monospace" }}>{curto(ficha.modelo)}</div>
          <div style={{ fontSize: 14 }}>{LUGARES[ficha.lugar].nome}: {LUGARES[ficha.lugar].faz}{ficha.na_fila ? ` · ${ficha.na_fila} pedido(s) na fila` : ""}</div>
          {!ficha.notas.length && <div style={{ marginTop: 8, fontSize: 15 }}>Ainda não passou por nenhuma prova.</div>}
          {ficha.notas.map((n) => (
            <div key={n.funcao} style={{ marginTop: 7 }}>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 14 }}><span>{n.funcao}</span><b>{n.acertos}/{n.total}</b></div>
              <div style={{ height: 8, background: "#d8c79a", borderRadius: 4 }}><div style={{ height: 8, borderRadius: 4, width: `${(n.acertos / n.total) * 100}%`, background: "#8a6420" }} /></div>
            </div>
          ))}
          <div style={{ marginTop: 10, fontSize: 12, textAlign: "right", cursor: "pointer" }} onClick={() => setAberto("")}>fechar ✕</div>
        </div>
      )}
    </AbsoluteFill>
  );
};
