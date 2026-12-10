export const CartaoJira: React.FC<{ x: number; y: number; chave: string; titulo: string; cor: string; rot: number }> = ({ x, y, chave, titulo, cor, rot }) => {
  const curto = titulo.length > 18 ? titulo.slice(0, 18) + "…" : titulo;

  return (
    <g transform={`translate(${x} ${y}) rotate(${rot})`}>
      <rect x={-58} y={-34} width={120} height={72} rx={8} fill="#000" opacity={0.18} />
      <rect x={-62} y={-38} width={120} height={72} rx={8} fill="#fffdf7" stroke="#2b2b2b" strokeWidth={2} />
      <rect x={-62} y={-38} width={120} height={12} rx={4} fill={cor} />
      <text x={-52} y={-6} fontFamily="Georgia, serif" fontSize={15} fontWeight={700} fill="#2b2b2b">{chave}</text>
      <text x={-52} y={16} fontFamily="Georgia, serif" fontSize={11} fill="#555">{curto}</text>
    </g>
  );
};
