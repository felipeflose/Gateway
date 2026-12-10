import React from "react";
import { perfil, tamanhoPorParams } from "../avatares";
import { montar } from "../corpos";

export function maos(estado: "trabalhando" | "feliz" | "susto" | "esperando", f: number): { maoD: { x: number; y: number }; maoE: { x: number; y: number }; olhos: "foco" | "fechados" | "susto" | "abertos"; boca: number } {
    if (estado === "trabalhando") {
        return {
            maoD: { x: 42, y: -60 + Math.round(Math.sin(f / 2) * 6) + 0 },
            maoE: { x: -42, y: -60 + Math.round(Math.cos(f / 2) * 6) + 0 },
            olhos: "foco",
            boca: 0
        };
    } else if (estado === "feliz") {
        return {
            maoD: { x: 66, y: -215 + Math.round(Math.sin(f / 3) * 12) + 0 },
            maoE: { x: -66, y: -215 + Math.round(Math.cos(f / 3) * 12) + 0 },
            olhos: "fechados",
            boca: 0.8
        };
    } else if (estado === "susto") {
        return {
            maoD: { x: 30, y: -170 + 0 },
            maoE: { x: -30, y: -170 + 0 },
            olhos: "susto",
            boca: 0.6
        };
    } else if (estado === "esperando") {
        return {
            maoD: { x: 42, y: -36 + Math.round(Math.sin(f / 9) * 6) + 0 },
            maoE: { x: -42, y: -36 - Math.round(Math.sin(f / 9) * 6) + 0 },
            olhos: "abertos",
            boca: 0.15
        };
    }
}

export const Boneco: React.FC<{ model: string; f: number; x: number; y: number; estado: "trabalhando" | "feliz" | "susto" | "esperando" }> = ({ model, f, x, y, estado }) => {
    const p = perfil(model);
    const esc = Math.round(0.55 * tamanhoPorParams(p.params) / tamanhoPorParams(7) * 100) / 100;
    const pulo = estado === "feliz" ? -Math.abs(Math.sin(f / 3.5)) * 10 : 0;
    const m = maos(estado, f);
    const B = montar({ p, f, x: 0, chao: 0, pulo, maoD: m.maoD, maoE: m.maoE, olhos: m.olhos, boca: m.boca, olhar: { x: 0, y: -400 } });

    return (
        <g transform={`translate(${x} ${y}) scale(${esc})`}>
            <ellipse cx={0} cy={2} rx={60} ry={10} fill="#000" opacity={0.18} />
            {B.costas}
            {B.corpo}
            {B.frente}
        </g>
    );
};
