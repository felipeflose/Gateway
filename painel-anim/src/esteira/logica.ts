export const ETAPAS = ["card", "coder", "testes", "tech_lead", "pronto"] as const;
export const XS = [140, 390, 640, 890, 1140];

export function indice(etapa: string): number {
    if (etapa === "falhou") return 2;
    const i = ETAPAS.indexOf(etapa as any);
    return i < 0 ? 0 : i;
}

export function posCartao(de: number, ate: number, t: number): { x: number; y: number } {
    const p = Math.min(1, Math.max(0, t / 20));
    const e = 1 - Math.pow(1 - p, 3);
    const x = XS[de] + (XS[ate] - XS[de]) * e;
    const y = Math.round((470 - Math.sin(p * Math.PI) * 12) * 1000) / 1000;
    return { x, y };
}

export function escalaCasa(k: number, i: number, t: number): number {
    if (k !== i) return 0.88;
    return Math.round((0.88 + 0.12 * Math.min(1, t / 12)) * 100) / 100;
}

export function estadoDaNota(nota: number | null): "feliz" | "trabalhando" | "susto" {
    if (nota === null) return "trabalhando";
    if (nota >= 8) return "feliz";
    if (nota < 4) return "susto";
    return "trabalhando";
}

export function ceuDaNota(nota: number | null): number {
    if (nota === null) return 0.5;
    return Math.round(Math.min(1, Math.max(0, 1 - nota / 10)) * 100) / 100;
}

