import React from "react";
import { useCurrentFrame } from "remotion";
import { LINHA, OURO, PX, SANS, useDesde } from "../Palco";
import { Legenda, Selo, entre, estala, fase } from "../cinema";
import { Heroi, type Atuacao, type Traje } from "../oficios/Heroi";
import type { CenaIrisDados } from "./dados";

// 🌈 Íris: mensageira externa (Muse, WhatsApp do Felipe) levando cards `iris/prioridade-total` pela Ponte do Arco-Íris
// direto até o portão do Zeus (confirma prioridade máxima) e o carril expresso do Odisseu (topo da fila, SLA 1 ciclo).

export type PropsIris = { i: CenaIrisDados; inicio?: number };

const CHAO = 314;
const TRAJE_IRIS: Traje = { manto: "#7c3aed", cabelo: "#f59e0b", cabeca: "diadema", tunica: "#fef08a", pele: "#f2c6a0" };
const TRAJE_ZEUS: Traje = { manto: "#b45309", cabelo: "#f8fafc", barba: true, cabeca: "coroa", tunica: "#fffbeb", pele: "#e5b892" };
const ARCO = ["#ef4444", "#f97316", "#eab308", "#22c55e", "#06b6d4", "#3b82f6", "#8b5cf6"];

export const CenaIris: React.FC<PropsIris> = ({ i, inicio }) => {
  const f = useCurrentFrame();
  const d0 = useDesde(i.chave);
  const desde = inicio == null ? d0 : Math.max(0, f - inicio);

  const vivo = i.modo === "ao_vivo";
  const passos = desde % 240;
  const xCorre = vivo ? 320 + Math.sin(f / 14) * 32 : entre(270, 560, fase(passos, 10, 150));

  const atuIris: Atuacao = {
    mao: { x: 64, y: -158 + Math.sin(f / 9) * 8 },
    maoE: { x: -50, y: -102 },
    testa: i.etapa === "erro" ? 0.7 : 0,
    boca: vivo ? Math.abs(Math.sin(f / 5)) * 0.45 : 0,
    inclina: vivo ? 6 : 3,
    olhar: 1,
    feliz: i.coberturaSlaPct >= 99 && i.etapa !== "erro",
  };
  const temRebaixado = i.rebaixadosZeus > 0;
  const atuZeus: Atuacao = {
    mao: { x: -58, y: -162 + (temRebaixado ? 10 : Math.sin(f / 16) * 4) },
    maoE: { x: 52, y: -115 },
    testa: temRebaixado ? 0.8 : 0.1,
    boca: 0,
    inclina: 0,
    olhar: -1,
    feliz: !temRebaixado,
  };

  let quem = "ÍRIS · MUSE";
  let cor = "#7c3aed";
  let fala = i.detalhe;
  if (i.rebaixadosZeus > 0) {
    quem = "ZEUS · PRIORIDADE";
    cor = "#b91c1c";
    fala = `${i.rebaixadosZeus} card(s) rebaixado(s) com justificativa registrada no Jira (${i.topo ? `${i.topo.key}` : i.epico}).`;
  } else if (i.topo) {
    quem = i.topo.assumido ? "ODISSEU · TOPO" : "ÍRIS · PRIORIDADE TOTAL";
    cor = i.topo.assumido ? "#0f766e" : "#7c3aed";
    fala = `${i.epico} -> topo: ${i.topo.key} (${i.topo.app}) · ${i.topo.plano || i.detalhe}`;
  } else if (i.modo === "vazio") {
    fala = `Épico ${i.epico} sem pendências fora do SLA · aguardando próximo card iris/prioridade-total.`;
  }

  return (
    <svg viewBox="0 0 1280 400" width="100%" height="100%" style={{ display: "block" }}>
      <defs>
        <linearGradient id="irisCeu" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#1e1b4b" />
          <stop offset="55%" stopColor="#312e81" />
          <stop offset="100%" stopColor="#4c1d95" />
        </linearGradient>
      </defs>

      {/* Céu estrelado & arco-íris */}
      <rect width={1280} height={400} fill="url(#irisCeu)" />
      {[0, 1, 2, 3, 4, 5, 6].map((idx) => (
        <path
          key={idx}
          d={`M 110 ${316 - idx * 9} Q 640 ${42 - idx * 14} 1170 ${316 - idx * 9}`}
          fill="none"
          stroke={ARCO[idx]}
          strokeWidth={8}
          strokeOpacity={0.72}
        />
      ))}

      {/* Piso das nuvens */}
      <rect x={0} y={CHAO} width={1280} height={90} fill="#1e1b4b" />
      <line x1={0} y1={CHAO} x2={1280} y2={CHAO} stroke={OURO} strokeWidth={3} />

      {/* Placa Muse / WhatsApp (esquerda) */}
      <g transform="translate(115 110)">
        <rect x={-82} y={-40} width={164} height={74} rx={12} fill="#064e3b" stroke={LINHA} strokeWidth={3} />
        <text y={-10} textAnchor="middle" fontFamily={PX} fontSize={8} fill="#a7f3d0">MUSE · WHATSAPP</text>
        <text y={10} textAnchor="middle" fontFamily={SANS} fontSize={13} fontWeight={700} fill="#fff">{i.epico}</text>
        <text y={26} textAnchor="middle" fontFamily={SANS} fontSize={11} fill="#6ee7b7">sem commit local</text>
      </g>

      {/* HUD Superior Direito */}
      <g transform="translate(1055 44)">
        <rect x={-165} y={-22} width={365} height={46} rx={10} fill="#0f172a" fillOpacity={0.88} stroke={OURO} strokeWidth={2} />
        <text x={-150} y={6} fontFamily={SANS} fontSize={13} fontWeight={700} fill="#fde047">
          SLA {i.coberturaSlaPct}% · SLOs {i.notaSlosPct}% · Nível {i.maturidadeNivel}/5 ({i.maturidadePct}%)
        </text>
      </g>

      {/* Mensageira Íris atravessando o arco-íris */}
      <g transform={`translate(${xCorre} ${CHAO - 4}) scale(0.74)`}>
        <ellipse cx={0} cy={4} rx={48} ry={8} fill="#000" opacity={0.35} />
        <Heroi
          f={f}
          tr={TRAJE_IRIS}
          a={atuIris}
          naMao={
            <g>
              <line x1={0} y1={14} x2={0} y2={-62} stroke={OURO} strokeWidth={4} />
              <circle cx={0} cy={-66} r={10} fill="#c084fc" stroke={LINHA} strokeWidth={2.5} />
            </g>
          }
        />
      </g>

      {/* Zeus no Portão Dourado (centro-direita) */}
      <g transform={`translate(730 ${CHAO - 2}) scale(0.76)`}>
        <ellipse cx={0} cy={4} rx={48} ry={8} fill="#000" opacity={0.35} />
        <Heroi
          f={f}
          tr={TRAJE_ZEUS}
          a={atuZeus}
          naMao={
            <path d="M0,10 L10,-28 L-4,-28 L8,-64 L-12,-20 L2,-20 Z" fill="#facc15" stroke={LINHA} strokeWidth={2} />
          }
        />
      </g>
      <Selo
        texto={temRebaixado ? "REBAIXADA" : "ZEUS OK"}
        cor={temRebaixado ? "#b91c1c" : "#ca8a04"}
        t={Math.min(20, desde + 6)}
        x={730}
        y={98}
        tam={11}
      />

      {/* Fila Expressa no Odisseu (direita) */}
      <g transform="translate(865 86)">
        <rect x={0} y={0} width={375} height={212} rx={12} fill="#0f172a" fillOpacity={0.92} stroke="#38bdf8" strokeWidth={2.5} />
        <text x={14} y={24} fontFamily={PX} fontSize={8} fill="#38bdf8">TOPO DO ODISSEU (SLA 1 CICLO)</text>
        {(i.cards.length ? i.cards.slice(0, 4) : []).map((c, idx) => {
          const y = 40 + idx * 42;
          const ok = c.assumido && c.zeus !== "rebaixado";
          return (
            <g key={c.key} transform={`translate(14 ${y})`}>
              <rect x={0} y={0} width={347} height={35} rx={7} fill="#1e293b" stroke={c.zeus === "rebaixado" ? "#ef4444" : ok ? "#22c55e" : "#f59e0b"} strokeWidth={1.8} />
              <text x={10} y={22} fontFamily={SANS} fontSize={13} fontWeight={800} fill="#f8fafc">
                #{c.ordem} {c.key} · {c.app}
              </text>
              <text x={336} y={22} textAnchor="end" fontFamily={SANS} fontSize={11} fontWeight={700} fill={ok ? "#4ade80" : "#fde047"}>
                {c.zeus === "rebaixado" ? "REBAIXADO" : c.concluido ? "CONCLUÍDO" : c.assumido ? "ASSUMIDO" : "NA FILA"}
              </text>
            </g>
          );
        })}
        {!i.cards.length ? (
          <text x={18} y={96} fontFamily={SANS} fontSize={14} fill="#94a3b8">
            Nenhum card pendente na fila prioritária.
          </text>
        ) : null}
      </g>

      <Legenda quem={quem} cor={cor} texto={fala} t={desde + 30} x={24} largura={1230} />
    </svg>
  );
};
