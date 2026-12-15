import React from "react";

export const Selo: React.FC<{ x: number; y: number; texto: string; cor: string; t: number }> = ({ x, y, texto, cor, t }) => {
  if (t < 0) {
    return null;
  }
  const p = Math.min(1, t / 5);
  const s = Math.round((2.4 - 1.4 * p) * 100) / 100;
  return (
    <g transform={`translate(${x} ${y}) rotate(-8) scale(${s})`} opacity={0.4 + 0.6 * p}>
      <rect x={-70} y={-22} width={140} height={44} rx={6} fill="none" stroke={cor} strokeWidth={4} />
      <rect x={-64} y={-16} width={128} height={32} rx={4} fill="none" stroke={cor} strokeWidth={2} />
      <text x={0} y={8} textAnchor="middle" fontFamily="'Courier New', monospace" fontSize={22} fontWeight={700} letterSpacing={3} fill={cor}>{texto}</text>
    </g>
  );
};
