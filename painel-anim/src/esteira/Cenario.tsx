import React from "react";

const BX = [120, 560, 980];
const BY = [90, 60, 120];

export function xNuvem(k: number, f: number): number {
    return ((BX[k] + f * 0.4) % 1480) - 100;
}

export const Nuvens: React.FC<{ f: number }> = ({ f }) => (
    <>
        {BX.map((bx, k) => (
            <g key={k} className="nuvem" transform={`translate(${xNuvem(k, f)} ${BY[k]})`}>
                <g transform="translate(0 6)" opacity={0.06}>
                    <circle cx={0} cy={0} r={28} fill="#000" />
                    <circle cx={30} cy={-12} r={34} fill="#000" />
                    <circle cx={62} cy={0} r={26} fill="#000" />
                    <rect x={-20} y={0} width={100} height={24} rx={12} fill="#000" />
                </g>
                <circle cx={0} cy={0} r={28} fill="#ffffff" />
                <circle cx={30} cy={-12} r={34} fill="#ffffff" />
                <circle cx={62} cy={0} r={26} fill="#ffffff" />
                <rect x={-20} y={0} width={100} height={24} rx={12} fill="#ffffff" />
            </g>
        ))}
    </>
);

export const Esteira: React.FC<{ f: number }> = ({ f }) => (
    <>
        <rect x={40} y={504} width={1200} height={16} rx={8} fill="#3b3b3b" />
        <line x1={48} y1={506} x2={1232} y2={506} stroke="#777777" strokeWidth={2} strokeDasharray="12 10" strokeDashoffset={-f * 2} />
        {Array.from({ length: 30 }, (_, i) => (
            <g key={i} className="rolo" transform={`translate(${60 + i * 40} 512) rotate(${(f * 6) % 360})`}>
                <circle cx={0} cy={0} r={6} fill="#888888" stroke="#2b2b2b" strokeWidth={1.5} />
                <line x1={-5} y1={0} x2={5} y2={0} stroke="#2b2b2b" strokeWidth={1.5} />
            </g>
        ))}
    </>
);
