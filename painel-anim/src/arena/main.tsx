// A Arena das provas em movimento (Felipe, 30/12/2026): uma cena por função, com o pódio subindo e o DNA do campeão.
import React from "react";
import { createRoot } from "react-dom/client";
import { Player, type PlayerRef } from "@remotion/player";
import { AbsoluteFill, interpolate, Sequence, spring, useCurrentFrame, useVideoConfig } from "remotion";

type Lugar = { m: string; a: number; t: number; itens: boolean[] };
type Funcao = { id: string; nome: string; top: Lugar[]; cheios: number };
type Dados = { funcoes: Funcao[] };

const FPS = 30, W = 1200, H = 520, CENA = 135;   // 4,5 s por função
const COLUNA = [1, 0, 2];                        // na tela: 2º, 1º, 3º
const ENTRA = [34, 20, 8];                       // o campeão sobe por último

const Cena: React.FC<{ f: Funcao }> = ({ f }) => {
  const q = useCurrentFrame(), { fps } = useVideoConfig();
  const some = interpolate(q, [CENA - 12, CENA], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const titulo = spring({ frame: q, fps, config: { damping: 14 } });
  const campeao = f.top[0];
  return (
    <AbsoluteFill style={{ opacity: some, color: "var(--text)", fontFamily: "inherit" }}>
      <div style={{ textAlign: "center", fontSize: 40, fontWeight: 800, marginTop: 14, transform: `translateY(${(1 - titulo) * -50}px)`, opacity: titulo }}>{f.nome}</div>
      <div style={{ textAlign: "center", fontSize: 17, color: "var(--muted)", opacity: titulo }}>{f.cheios > 3 ? `${f.cheios} modelos acertaram tudo` : "quem mais acerta nas provas"}</div>
      <div style={{ position: "absolute", left: 0, right: 0, bottom: 118, height: 290, display: "flex", justifyContent: "center", alignItems: "flex-end", gap: 22 }}>
        {COLUNA.map((pos) => {
          const l = f.top[pos];
          if (!l) return <div key={pos} style={{ width: 250 }} />;
          const s = spring({ frame: q - ENTRA[pos], fps, config: { damping: 11, mass: 0.8 } });
          const conta = Math.round(interpolate(q - ENTRA[pos], [0, 30], [0, l.a], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }));
          const coroa = spring({ frame: q - ENTRA[0] - 18, fps, config: { damping: 8 } });
          return (
            <div key={pos} style={{ width: 250, textAlign: "center" }}>
              {pos === 0 && <div style={{ fontSize: 46, lineHeight: 1, opacity: coroa, transform: `translateY(${(1 - coroa) * -70}px) rotate(${(1 - coroa) * -25}deg)` }}>👑</div>}
              <div style={{ fontSize: 20, fontWeight: 700, opacity: s, whiteSpace: "nowrap" }}>{l.m.replace(/:latest$/, "")}</div>
              <div style={{ marginTop: 8, height: Math.max(0, s) * (40 + (l.a / l.t) * (pos === 0 ? 170 : pos === 1 ? 135 : 105)), borderRadius: "12px 12px 0 0",
                background: "var(--accent)", opacity: [1, 0.65, 0.45][pos], color: "var(--bg)", overflow: "hidden", fontWeight: 800 }}>
                <div style={{ fontSize: 40, paddingTop: 6 }}>{pos + 1}º</div>
                <div style={{ fontSize: 22 }}>{conta}/{l.t}</div>
              </div>
            </div>
          );
        })}
      </div>
      {campeao && (
        <div style={{ position: "absolute", left: 40, right: 40, bottom: 62, display: "flex", justifyContent: "center", gap: 8, flexWrap: "wrap" }}>
          {campeao.itens.map((ok, i) => {
            const s = spring({ frame: q - 50 - i * 2, fps, config: { damping: 9 } });
            return <div key={i} style={{ width: 26, height: 26, borderRadius: 7, boxSizing: "border-box", transform: `scale(${s})`,
              background: ok ? "var(--ok)" : "transparent", border: `2px solid ${ok ? "var(--ok)" : "var(--bad)"}` }} />;
          })}
        </div>
      )}
    </AbsoluteFill>
  );
};

const Arena: React.FC<{ d: Dados }> = ({ d }) => {
  const q = useCurrentFrame(), qual = Math.floor(q / CENA) % d.funcoes.length;
  return (
    <AbsoluteFill>
      {d.funcoes.map((f, i) => <Sequence key={f.id} from={i * CENA} durationInFrames={CENA}><Cena f={f} /></Sequence>)}
      <div style={{ position: "absolute", left: 0, right: 0, bottom: 40, display: "flex", justifyContent: "center", gap: 6 }}>
        {d.funcoes.map((f, i) => <div key={f.id} style={{ width: i === qual ? 34 : 10, height: 8, borderRadius: 4, background: i === qual ? "var(--accent)" : "var(--line)" }} />)}
      </div>
    </AbsoluteFill>
  );
};

let casa: HTMLDivElement | null = null, player: PlayerRef | null = null, mostrar: ((d: Dados) => void) | null = null;

const Tela: React.FC<{ inicial: Dados }> = ({ inicial }) => {
  const [d, setD] = React.useState(inicial);
  mostrar = setD;
  return <Player ref={(p) => { player = p; }} component={Arena} inputProps={{ d }} durationInFrames={CENA * Math.max(1, d.funcoes.length)} fps={FPS}
    compositionWidth={W} compositionHeight={H} style={{ width: "100%" }} autoPlay loop controls showVolumeControls={false} acknowledgeRemotionLicense />;
};

// O painel redesenha a aba a cada poucos segundos: a mesma caixa volta para o lugar, e a animação não recomeça.
export const por = (el: HTMLElement, d: Dados) => {
  if (!casa) {
    casa = document.createElement("div");
    el.appendChild(casa);
    createRoot(casa).render(<Tela inicial={d} />);
    return;
  }
  if (casa.parentElement !== el) { el.appendChild(casa); player?.play(); }
  mostrar?.(d);
};
export const ir = (id: string, funcoes: { id: string }[]) => {
  const i = funcoes.findIndex((f) => f.id === id);
  if (i >= 0) { player?.seekTo(i * CENA); player?.play(); }
};
// para conferir um quadro parado (captura de tela)
export const parar = (quadro: number) => { player?.pause(); player?.seekTo(quadro); };
