import React from "react";

export const CartaoJira: React.FC<{
  x: number;
  y: number;
  chave: string;
  titulo: string;
  cor: string;
  rot: number;
  voltas?: number;
  etapa?: string;
}> = ({ x, y, chave, titulo, cor, rot, voltas = 0, etapa }) => {
  const curto = titulo.length > 18 ? titulo.slice(0, 18) + "…" : titulo;
  const ETAPAS_LABELS: Record<string, string> = {
    card: "📋 Spec",
    coder: "⌨️ Codando",
    testes: "🧪 Testando",
    tech_lead: "👁️ Revisão",
    pronto: "✅ Pronto",
    falhou: "❌ Falhou",
    aprovado: "✅ Aprovado",
  };

  return (
    <g transform={`translate(${x} ${y}) rotate(${rot})`}>
      {/* Sombra */}
      <rect x={-58} y={-34} width={120} height={72} rx={8} fill="#000" opacity={0.18} />
      {/* Card principal */}
      <rect x={-62} y={-38} width={120} height={72} rx={8} fill="#fffdf7" stroke="#2b2b2b" strokeWidth={2} />
      {/* Cabeçalho colorido */}
      <rect x={-62} y={-38} width={120} height={12} rx={4} fill={cor} />
      
      {/* Badge da etapa atual */}
      {etapa && ETAPAS_LABELS[etapa] && (
        <g>
          <rect x={-60} y={-34} width={116} height={18} rx={3} fill={cor} opacity={0.9} />
          <text x={0} y={-22} textAnchor="middle" fontFamily="'JetBrains Mono', monospace" fontSize={9} fill="#fff" fontWeight={600}>
            {ETAPAS_LABELS[etapa]}
          </text>
        </g>
      )}
      
      {/* Chave do card (ex: KAN-1869) */}
      <text x={-52} y={-2} fontFamily="Georgia, serif" fontSize={15} fontWeight={700} fill="#2b2b2b">{chave}</text>
      
      {/* Título */}
      <text x={-52} y={16} fontFamily="Georgia, serif" fontSize={11} fill="#555">{curto}</text>

      {/* Badge de voltas (iterações) */}
      {voltas > 0 && (
        <g transform="translate(50 -34)">
          <circle cx={0} cy={0} r={12} fill="#c0392b" />
          <text x={0} y={4} textAnchor="middle" fontFamily="'JetBrains Mono', monospace" fontSize={11} fontWeight={700} fill="#fff">
            {voltas > 9 ? "9+" : voltas}
          </text>
        </g>
      )}

      {/* Indicador de movimento */}
      <line x1={-50} y1={30} x2={-30} y2={30} stroke={cor} strokeWidth={3} strokeDasharray="4 2" strokeDashoffset={-Date.now() / 50} />
      <line x1={30} y1={30} x2={50} y2={30} stroke={cor} strokeWidth={3} strokeDasharray="4 2" strokeDashoffset={-Date.now() / 50} />
    </g>
  );
};

export default CartaoJira;