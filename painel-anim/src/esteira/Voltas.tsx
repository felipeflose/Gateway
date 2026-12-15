import React from "react";

export const Voltas: React.FC<{
  x: number;
  y: number;
  voltas: number;
  tema: any;
  f: number;
}> = ({ x, y, voltas, tema, f }) => {
  const pulsar = Math.abs(Math.sin(f / 8)) * 2;

  return (
    <g transform={`translate(${x} ${y})`}>
      <circle
        cx={0}
        cy={0}
        r={22 + pulsar}
        fill={tema.acento}
        opacity={0.15}
      />
      <circle
        cx={0}
        cy={0}
        r={18}
        fill={tema.acento}
        opacity={0.9}
      />
      <text
        x={0}
        y={6}
        textAnchor="middle"
        fontFamily="'JetBrains Mono', monospace"
        fontSize={18}
        fontWeight={700}
        fill={tema.painelBg}
      >
        {voltas > 9 ? "9+" : voltas}
      </text>
      <text
        x={0}
        y={26}
        textAnchor="middle"
        fontFamily="Georgia, serif"
        fontSize={10}
        fill={tema.texto}
        opacity={0.8}
      >
        voltas
      </text>
    </g>
  );
};

export default Voltas;