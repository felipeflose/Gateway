import React from "react";

export const Bancada: React.FC<{ x: number; status: "rodando" | "ok" | "falha" | "parada"; f: number }> = ({ x, status, f }) => {
    const cor = { rodando: "#4a90c2", ok: "#3aa76d", falha: "#d9534f", parada: "#c9c2b4" }[status];

    return (
        <g transform={`translate(${x} 498)`}>
            <rect x={-80} y={-40} width={160} height={14} rx={4} fill="#8a5a3b" stroke="#2b2b2b" strokeWidth={2} />
            <rect x={-70} y={-26} width={8} height={26} fill="#6b4329" />
            <rect x={62} y={-26} width={8} height={26} fill="#6b4329" />
            {Array.from({ length: 3 }, (_, k) => (
                <g className="tubo" key={k}>
                    <rect x={-45 + 45 * k - 10} y={-100} width={20} height={60} rx={10} fill="#ffffff" opacity={0.7} stroke="#2b2b2b" strokeWidth={2} />
                    <rect x={-45 + 45 * k - 8} y={-42 - (status === "rodando" ? 20 + 18 * Math.abs(Math.sin(f / 9 + k)) : 38)} width={16} height={status === "rodando" ? 20 + 18 * Math.abs(Math.sin(f / 9 + k)) : 38} rx={8} fill={cor} />
                    {status === "rodando" && <circle cx={-45 + 45 * k} cy={-50 - ((f * 2 + k * 15) % 40)} r={3} fill="#ffffff" opacity={0.8} />}
                </g>
            ))}
            {(status === "ok" || status === "falha") && (
                <g>
                    <rect x={-45} y={-120} width={90} height={20} rx={10} fill="#ffffff" opacity={0.7} stroke="#2b2b2b" strokeWidth={2} />
                    <text x={0} y={-115} textAnchor="middle" fontSize={22} fill={status === "ok" ? "#3aa76d" : "#d9534f"}>{status === "ok" ? "✓" : "✗"}</text>
                </g>
            )}
        </g>
    );
};
