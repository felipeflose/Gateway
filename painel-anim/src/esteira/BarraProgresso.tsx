import React from "react";

export const BarraProgresso: React.FC<{
  x: number;
  y: number;
  etapa: string;
  modelo: string;
  voltas: number;
  f: number;
  t: number;
  tema: any;
  ativo: boolean;
}> = ({ x, y, etapa, modelo, voltas, f, t, tema, ativo }) => {
  // Progresso baseado no tempo na etapa atual (simulado)
  const progressoBase = ativo ? (Math.sin(t / 3) * 0.3 + 0.5) : (etapa === "pronto" || etapa === "aprovado" ? 1 : 0);
  const progresso = Math.min(1, Math.max(0, progressoBase));
  const largura = 200;

  return (
    <g transform={`translate(${x - 100} ${y})`} opacity={ativo || etapa === "pronto" || etapa === "aprovado" ? 1 : 0.4}>
      {/* Fundo do painel */}
      <rect x={0} y={-30} width={largura} height={50} rx={8} fill={tema.painelBg} stroke={tema.texto} strokeWidth={2} opacity={0.95} />
      
      {/* Título da etapa */}
      <text
        x={10}
        y={-10}
        fontFamily="Georgia, serif"
        fontSize={13}
        fontWeight={700}
        fill={tema.painelTexto}
      >
        {etapa}
      </text>
      
      {/* Modelo */}
      {modelo && (
        <text
          x={10}
          y={8}
          fontFamily="'JetBrains Mono', monospace"
          fontSize={10}
          fill={tema.acento}
        >
          {modelo.length > 20 ? modelo.slice(0, 18) + "…" : modelo}
        </text>
      )}

      {/* Barra de progresso */}
      <rect
        x={10}
        y={22}
        width={largura - 20}
        height={10}
        rx={5}
        fill={tema.texto}
        opacity={0.2}
      />
      <rect
        x={10}
        y={22}
        width={(largura - 20) * progresso}
        height={10}
        rx={5}
        fill={tema.acento}
        opacity={ativo ? 0.9 : 0.6}
      />
      
      {/* Porcentagem */}
      <text
        x={largura - 10}
        y={30}
        textAnchor="end"
        fontFamily="'JetBrains Mono', monospace"
        fontSize={10}
        fill={tema.painelTexto}
      >
        {Math.round(progresso * 100)}%
      </text>

      {/* Indicador de atividade */}
      {ativo && (
        <circle
          cx={largura - 8}
          cy={-18}
          r={6}
          fill={tema.ok}
          opacity={0.5 + 0.5 * Math.abs(Math.sin(f / 10))}
        />
      )}

      {/* Check quando completo */}
      {(etapa === "pronto" || etapa === "aprovado") && (
        <g transform={`translate(${largura - 18} ${-18})`}>
          <circle cx={0} cy={0} r={8} fill={tema.ok} />
          <text x={0} y={4} textAnchor="middle" fontSize={12} fill={tema.painelBg} fontWeight={700}>✓</text>
        </g>
      )}
    </g>
  );
};

export default BarraProgresso;