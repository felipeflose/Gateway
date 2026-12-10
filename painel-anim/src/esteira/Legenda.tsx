import React from "react";

export function letras(frase: string, t: number): string {
  return frase.slice(0, Math.floor(t / 1.5));
}

export const Legenda: React.FC<{ frase: string; t: number; feed: string[]; tema: { painelBg: string; painelTexto: string; texto: string; acento: string; font: string } }> = ({ frase, t, feed, tema }) => {
  const letrasFrase = letras(frase, t);

  return (
    <g>
      <rect x={680} y={560} width={576} height={44} rx={10} fill={tema.painelBg} stroke={tema.texto} strokeWidth={3} />
      <text x={700} y={589} fontFamily={tema.font} fontSize={19} fill={tema.painelTexto}>{letrasFrase}</text>
      <rect className="cursor" x={1236} y={572} width={3} height={20} fill={tema.acento} />
      {feed.length > 0 && (
        <g className="feed">
          <rect x={24} y={552} width={400} height={52} rx={8} fill={tema.painelBg} stroke={tema.texto} strokeWidth={2} opacity={0.92} />
          {feed.slice(0, 2).map((l, k) => (
            <text key={k} x={36} y={573 + 20 * k} fontFamily="'JetBrains Mono', monospace" fontSize={13} fill={tema.painelTexto} opacity={k ? 0.6 : 1}>{l}</text>
          ))}
        </g>
      )}
    </g>
  );
};
