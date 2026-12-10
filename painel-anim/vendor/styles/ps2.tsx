import React, { useLayoutEffect, useRef } from "react";
import type { EstiloDef, SceneProps } from "../types";
import { hash, outro, prog, rng, safe, stripMarks, tempoItens } from "../util";
import { mesh, render, type Cam, type Face, type V3 } from "../soft3d";
import { wrap } from "./quadroNegro";

// Estilo PS2: low-poly com flat shading, fog, render em baixa resolucao
// ampliado com pixelated, "jitter" de vertice (posicoes quantizadas) e
// UI de menu de console (paineis azuis, fonte VT323).
// O 3D e desenhado em Canvas 2D pela CPU (src/soft3d.ts), sem WebGL:
// renderiza em qualquer servidor, inclusive sem GPU (ex.: Video Hub).
const FONT = "VT323, monospace";
const AMBAR = "#FFA400";
const RES = 3.2; // fator de reducao de resolucao do 3D
const q = (v: number, s = 0.04) => Math.round(v / s) * s; // jitter PS1/PS2

const CORES = ["#4cc9f0", AMBAR, "#80ed99", "#f15bb5", "#b388ff"];

/** monta camera + faces da cena 3D para o frame atual */
const RITMO = { base: 6, fator: 0.55, min: 8 };

const mundo = (cena: SceneProps["cena"], frame: number, dur: number, vertical: boolean): { cam: Cam; faces: Face[] } => {
  const seed = hash(cena.id);
  const r = rng(seed);
  const itens = (cena.tipo === "fluxo" ? cena.nos : cena.tipo === "lista" ? cena.itens : []) ?? [];
  const n = itens.length;
  const ts = tempoItens(n, dur, RITMO);
  const t = frame / 30;

  let pos: V3 = [q(Math.sin(t * 0.4) * 2), 2.2, 9];
  let look: V3 = [0, 0.8, 0];
  if (cena.tipo === "fluxo") {
    const meio = -(n - 1) * 1.5;
    const d = prog(frame, 0, dur) * 2.5;
    pos = [q(Math.sin(t * 0.5) * 1.5), 7.5, q(7 - d)];
    look = [0, vertical ? -2.2 : 0, q(meio)];
  }
  if (cena.tipo === "encerramento") pos = [q(Math.sin(t * 0.3) * 4), 3 + prog(frame, 0, dur) * 2, q(10 + prog(frame, 0, dur) * 4)];
  if (vertical) pos = [pos[0], pos[1] + 0.6, pos[2] + (cena.tipo === "fluxo" ? 4 : 3)];

  const faces: Face[] = [];
  for (let i = 0; i < 14; i++) {
    const x = (r() - 0.5) * 30;
    const z = -r() * 40 + 4;
    const y = 1.5 + r() * 5 + Math.sin(t + i) * 0.3;
    const rr = 0.35 + r() * 0.3;
    faces.push(...mesh.octa([q(x), q(y), q(z)], rr, t * 0.5 + i, t * 0.7, i % 3 ? "#7aa2ff" : AMBAR, i % 3 ? 0.08 : 0.15));
  }

  itens.forEach((_, i) => {
    const s = ts[i];
    const p = prog(frame, s, 12);
    if (p <= 0.001) return;
    const x = cena.tipo === "fluxo" ? (i % 2 ? 1.2 : -1.2) : 0;
    const z = cena.tipo === "fluxo" ? -i * 3 : 0;
    const y = cena.tipo === "fluxo" ? 0.7 : 0.45 + i * 1.0;
    const size: V3 = cena.tipo === "fluxo" ? [1.4, 1.4, 1.4] : [2.6 - i * 0.25, 0.8, 2.6 - i * 0.25];
    faces.push(...mesh.box([q(x), q(y - (1 - p) * 3), q(z)], size, q(t * 0.6 + i, 0.1), CORES[i % CORES.length], p));
    if (cena.tipo === "fluxo" && i > 0 && p > 0.2) {
      const a: V3 = [i % 2 ? -1.2 : 1.2, 0.7, -(i - 1) * 3];
      faces.push(...mesh.beam(a, [x, 0.7, z], 0.09, AMBAR, prog(frame, s, 10)));
    }
  });

  if (cena.tipo === "titulo" || cena.tipo === "numero") {
    const sc = prog(frame, 0, 18);
    if (sc > 0.01) {
      const c: V3 = [0, q(1.4 + Math.sin(t * 2) * 0.15), 0];
      const rx = q(t * 0.6, 0.08);
      const ry = q(t, 0.08);
      faces.push(...(cena.tipo === "titulo" ? mesh.ico(c, 1.5 * sc, rx, ry, AMBAR, 0.12) : mesh.octa(c, 1.5 * sc, rx, ry, AMBAR, 0.12)));
    }
  }
  return { cam: { pos, look, fov: 55 }, faces };
};

/** canvas de baixa resolucao redesenhado a cada frame */
const Tela3D: React.FC<{ cena: SceneProps["cena"]; frame: number; dur: number; vertical: boolean; cw: number; ch: number; W: number; H: number }> = ({ cena, frame, dur, vertical, cw, ch, W, H }) => {
  const ref = useRef<HTMLCanvasElement>(null);
  useLayoutEffect(() => {
    const ctx = ref.current?.getContext("2d");
    if (!ctx) return;
    ctx.imageSmoothingEnabled = false;
    const { cam, faces } = mundo(cena, frame, dur, vertical);
    render(ctx, cw, ch, cam, {
      fundo: "#0a1240",
      fog: { color: "#1b2a78", near: 6, far: 34 },
      luz: [4, 8, 5],
      grade: { y: 0, x0: -40, x1: 40, z0: -55, z1: 25, passo: 2, cor: "#3f57d6", chao: "#141c55" },
      faces,
    });
  }, [cena, frame, dur, vertical, cw, ch]);
  return <canvas ref={ref} width={cw} height={ch} style={{ position: "absolute", left: 0, top: 0, width: W, height: H, imageRendering: "pixelated" }} />;
};

const Painel: React.FC<{ style?: React.CSSProperties; children: React.ReactNode; u: number }> = ({ style, children, u }) => (
  <div
    style={{
      position: "absolute",
      background: "linear-gradient(180deg, rgba(40,70,190,0.82), rgba(10,20,90,0.88))",
      border: `${Math.max(2, u * 0.35)}px solid rgba(190,210,255,0.85)`,
      borderRadius: u * 1.2,
      boxShadow: `0 0 ${u * 3}px rgba(80,140,255,0.5), inset 0 0 ${u * 2}px rgba(255,255,255,0.15)`,
      color: "#eef3ff",
      fontFamily: FONT,
      textShadow: `0 0 ${u * 0.8}px rgba(160,200,255,0.9)`,
      padding: `${u * 1.6}px ${u * 3}px`,
      ...style,
    }}
  >
    {children}
  </div>
);

const Scene: React.FC<SceneProps> = ({ cena, frame, dur, W, H, legenda }) => {
  const { u, top, bottom } = safe(W, H, legenda);
  const vertical = H > W * 1.1;
  const fade = outro(frame, dur);
  const itens = (cena.tipo === "fluxo" ? cena.nos : cena.tipo === "lista" ? cena.itens : []) ?? [];
  const ts = tempoItens(itens.length, dur, RITMO);
  const ativo = itens.reduce((acc, _, i) => (frame >= ts[i] ? i : acc), -1);
  const fs = u * (vertical ? 6.4 : 5.2);
  const pin = (s: number) => prog(frame, s, 10);

  const cw = Math.round(W / RES);
  const ch = Math.round(H / RES);

  let ui: React.ReactNode = null;
  if (cena.tipo === "titulo") {
    ui = (
      <>
        <div style={{ position: "absolute", left: 0, right: 0, top: H * 0.6, textAlign: "center", fontFamily: FONT, color: "#fff", fontSize: fs * 1.9, lineHeight: 1, textShadow: `0 0 ${u * 2}px ${AMBAR}, 0 ${u * 0.6}px 0 #1b2a78`, opacity: pin(10), letterSpacing: u * 0.3 }}>
          {stripMarks(cena.titulo)}
        </div>
        {cena.subtitulo ? (
          <div style={{ position: "absolute", left: 0, right: 0, top: H * 0.6 + fs * 2.2, textAlign: "center", fontFamily: FONT, color: "#cfe0ff", fontSize: fs * 0.9, opacity: pin(22) }}>{stripMarks(cena.subtitulo)}</div>
        ) : null}
      </>
    );
  }
  if (cena.tipo === "fluxo" || cena.tipo === "lista") {
    ui = (
      <Painel u={u} style={{ left: W * 0.05, right: vertical ? W * 0.05 : W * 0.55, top: vertical ? H * 0.6 : H * 0.5, opacity: pin(0), fontSize: fs }}>
        <div style={{ color: AMBAR, fontSize: fs * 1.05, marginBottom: u }}>{stripMarks(cena.titulo)}</div>
        {itens.map((l, i) => (
          <div key={i} style={{ opacity: i <= ativo ? 1 : 0.28, display: "flex", gap: u * 2, lineHeight: 1.05 }}>
            <span style={{ width: fs * 0.7, color: AMBAR }}>{i === ativo ? "▶" : ""}</span>
            <span>{String(i + 1).padStart(2, "0")}  {stripMarks(l)}</span>
          </div>
        ))}
      </Painel>
    );
  }
  if (cena.tipo === "numero") {
    ui = (
      <Painel u={u} style={{ left: W * 0.12, right: W * 0.12, top: H * 0.58, textAlign: "center", opacity: pin(8) }}>
        <div style={{ fontSize: fs * 3.4, lineHeight: 0.9, color: "#fff", textShadow: `0 0 ${u * 2}px ${AMBAR}` }}>{stripMarks(cena.valor)}</div>
        <div style={{ fontSize: fs * 1.05, color: "#cfe0ff" }}>{stripMarks(cena.rotulo)}</div>
      </Painel>
    );
  }
  if (cena.tipo === "encerramento") {
    const linhas = wrap(stripMarks(cena.frase), vertical ? 20 : 36);
    ui = (
      <Painel u={u} style={{ left: W * 0.08, right: W * 0.08, top: H * 0.34, textAlign: "center", opacity: pin(4) }}>
        <div style={{ fontSize: fs * 0.75, color: "#80ed99", marginBottom: u }}>MEMORY CARD (8MB) · DADOS SALVOS</div>
        {linhas.map((l, i) => (
          <div key={i} style={{ fontSize: fs * 1.35, lineHeight: 1.05, color: "#fff", opacity: pin(10 + i * 6) }}>{l}</div>
        ))}
        {cena.assinatura ? <div style={{ fontSize: fs * 0.85, color: AMBAR, marginTop: u * 2, opacity: pin(26) }}>{cena.assinatura}</div> : null}
      </Painel>
    );
  }

  return (
    <div style={{ position: "absolute", inset: 0, background: "#0a1240" }}>
      <Tela3D cena={cena} frame={frame} dur={dur} vertical={vertical} cw={cw} ch={ch} W={W} H={H} />
      {/* scanlines + vinheta de CRT */}
      <div style={{ position: "absolute", inset: 0, background: "repeating-linear-gradient(0deg, rgba(0,0,0,0.16) 0 2px, transparent 2px 4px)", pointerEvents: "none" }} />
      <div style={{ position: "absolute", inset: 0, background: "radial-gradient(ellipse at center, transparent 55%, rgba(0,0,20,0.6))" }} />
      <div style={{ position: "absolute", inset: 0, opacity: fade }}>{ui}</div>
    </div>
  );
};

export const ps2: EstiloDef = {
  id: "ps2",
  nome: "Estilo PS2",
  Scene,
  logo: "dark",
  tema: { font: FONT, escala: 1.25, texto: "#ffffff", acento: AMBAR, painelBg: "linear-gradient(180deg, rgba(40,70,190,0.86), rgba(10,20,90,0.92))", painelTexto: "#eef3ff", borda: "3px solid rgba(190,210,255,0.85)", raio: 12, sombra: "0 0 30px rgba(80,140,255,0.5)", textShadow: "0 0 10px rgba(160,200,255,0.9)" },
  ritmo: RITMO,
  som: { cena: "whoosh", item: "blip" },
  contador: true,
  legenda: { font: FONT, color: "#eef3ff", accent: AMBAR, bg: "linear-gradient(180deg, rgba(40,70,190,0.85), rgba(10,20,90,0.9))", border: "3px solid rgba(190,210,255,0.85)", radius: 10, size: 1.35 },
};
