import React from "react";

export function larguraLinha(k: number, f: number, ativa: boolean): number {
    const BASE = [90, 60, 100, 40];
    if (!ativa) {
        return BASE[k];
    }
    return Math.min(BASE[k], Math.max(0, (f % 120) * 3 - k * 60));
}

export const Janela: React.FC<{ tipo: "quadro" | "editor" | "testes" | "lupa" | "pilha"; f: number; ativa: boolean; n?: number }> = ({ tipo, f, ativa, n }) => {
    const q = Math.min(5, n ?? 3);

    return (
        <g>
            {tipo === "quadro" && (
                <>
                    <rect x={-75} y={-45} width={150} height={90} fill="#c8955a" />
                    {Array.from({ length: 3 }, (_, k) => (
                        <g key={k} className="nota" transform={`translate(${-45 + 45 * k} -5) rotate(${Math.round(Math.sin(f / 20 + k) * 4)})`}>
                            <rect x={-16} y={-14} width={32} height={28} fill={["#f7d154", "#8fd3f4", "#f49ac1"][k]} stroke="#2b2b2b" strokeWidth={1.5} />
                            <circle cx={0} cy={-12} r={3} fill="#c0392b" />
                        </g>
                    ))}
                </>
            )}
            {tipo === "editor" && (
                <>
                    <rect x={-75} y={-45} width={150} height={90} fill="#1e1e2e" />
                    {Array.from({ length: 3 }, (_, k) => (
                        <circle key={k} cx={-66 + 8 * k} cy={-37} r={2.5} fill={["#ff5f56", "#ffbd2e", "#27c93f"][k]} />
                    ))}
                    {Array.from({ length: 4 }, (_, k) => (
                        <rect key={k} className="linha" x={-62 + (k === 1 || k === 2 ? 10 : 0)} y={-26 + 14 * k} width={larguraLinha(k, f, ativa)} height={6} rx={3} fill={["#c792ea", "#82aaff", "#c3e88d", "#f78c6c"][k]} />
                    ))}
                    {ativa && <rect className="cursor" x={-60} y={34} width={6} height={8} fill="#ffffff" opacity={Math.floor(f / 8) % 2} />}
                </>
            )}
            {tipo === "testes" && (
                <>
                    <rect x={-75} y={-45} width={150} height={90} fill="#2b2b2b" />
                    {Array.from({ length: 3 }, (_, k) => (
                        <circle key={k} className="luz" cx={-40 + 40 * k} cy={0} r={14} fill={ativa && Math.floor(f / 10) % 3 === k ? "#f2c14e" : "#555555"} stroke="#111" strokeWidth={2} />
                    ))}
                </>
            )}
            {tipo === "lupa" && (
                <>
                    <rect x={-75} y={-45} width={150} height={90} fill="#fffdf7" />
                    {Array.from({ length: 5 }, (_, k) => (
                        <rect key={k} x={-60} y={-32 + 14 * k} width={[110, 80, 100, 60, 90][k]} height={5} rx={2} fill="#bbbbbb" />
                    ))}
                    <g className="lupa" transform={`translate(${ativa ? Math.round(Math.sin(f / 15) * 40) : 0} 0)`}>
                        <circle cx={0} cy={0} r={16} fill="#ffffff" fillOpacity={0.4} stroke="#2b2b2b" strokeWidth={3} />
                        <line x1={11} y1={11} x2={26} y2={26} stroke="#2b2b2b" strokeWidth={5} strokeLinecap="round" />
                    </g>
                </>
            )}
            {tipo === "pilha" && (
                <>
                    <rect x={-75} y={-45} width={150} height={90} fill="#eef6ee" />
                    {Array.from({ length: q }, (_, k) => (
                        <rect key={k} className="feito" x={-30} y={28 - 9 * k} width={60} height={10} rx={2} fill="#fffdf7" stroke="#2b2b2b" strokeWidth={1.5} />
                    ))}
                    <text x={45} y={10} fontSize={26} textAnchor="middle" fill="#3aa76d">✓</text>
                </>
            )}
        </g>
    );
};
