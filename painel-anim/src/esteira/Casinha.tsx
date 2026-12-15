import React from "react";

export const Casinha: React.FC<{
  x: number;
  nome: string;
  cor: string;
  ativa: boolean;
  f: number;
  escala: number;
  children?: React.ReactNode;
  icone?: string;
  nomeCompleto?: string;
}> = ({ x, nome, cor, ativa, f, escala, children, icone, nomeCompleto }) => {
  const id = "jan" + Math.round(x);
  return (
    <g transform={`translate(${x} 498) scale(${escala})`}>
      <defs>
        <clipPath id={id}>
          <rect x={-75} y={-150} width={150} height={90} rx={6} />
        </clipPath>
      </defs>
      <ellipse cx={0} cy={4} rx={112} ry={8} fill="#000" opacity={0.15} />
      <rect x={-95} y={-170} width={190} height={170} rx={6} fill={cor} stroke="#2b2b2b" strokeWidth={3} />
      {Array.from({ length: 5 }, (_, k) => (
        <line key={k} x1={-95} x2={95} y1={-170 + 30 * k} y2={-170 + 30 * k} stroke="#000" opacity={0.08} />
      ))}
      <path d="M -115 -165 L 0 -235 L 115 -165 Z" fill="#7a3b2e" stroke="#2b2b2b" strokeWidth={3} strokeLinejoin="round" />
      
      {/* Faixa superior com ícone e nome curto */}
      <rect x={-62} y={-222} width={124} height={30} rx={8} fill="#fffaf0" stroke="#2b2b2b" strokeWidth={2.5} />
      <text x={-40} y={-201} textAnchor="start" fontFamily="Georgia, serif" fontSize={20} fill="#2b2b2b">{icone || ""}</text>
      <text x={10} y={-201} textAnchor="middle" fontFamily="Georgia, serif" fontSize={16} fontWeight={700} fill="#2b2b2b">{nome}</text>
      
      {/* Tooltip com nome completo quando hover - simulado com opacity */}
      {nomeCompleto && ativa && (
        <g opacity={0.8 + 0.2 * Math.abs(Math.sin(f / 10))}>
          <rect x={-90} y={-255} width={180} height={28} rx={6} fill="#2b2b2b" opacity={0.9} />
          <text x={0} y={-236} textAnchor="middle" fontFamily="Georgia, serif" fontSize={12} fill="#fffaf0">{nomeCompleto}</text>
        </g>
      )}
      
      <rect x={-22} y={-62} width={44} height={62} rx={20} fill="#8a5a3b" stroke="#2b2b2b" strokeWidth={2.5} />
      <circle cx={12} cy={-30} r={3} fill="#f2c14e" />
      <rect x={-75} y={-150} width={150} height={90} rx={6} fill="#fdf6e3" />
      <g clipPath={`url(#${id})`}>
        <g transform="translate(0 -105)">
          {children}
        </g>
      </g>
      <rect x={-75} y={-150} width={150} height={90} rx={6} fill="none" stroke="#2b2b2b" strokeWidth={3} />
      {ativa && (
        <circle className="lampada" cx={78} cy={-182} r={7} fill="#f2c14e" opacity={0.6 + 0.4 * Math.abs(Math.sin(f / 6))} />
      )}
    </g>
  );
};

export default Casinha;