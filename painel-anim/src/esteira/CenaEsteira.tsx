import React from "react";
import { ESTILOS } from "../FilaAoVivo";
import { corDoCeu } from "../../vendor/anim";
import { XS, indice, posCartao, estadoDaNota, ceuDaNota, escalaCasa } from "./logica";
import { Casinha } from "./Casinha";
import { CartaoJira } from "./CartaoJira";
import { Bancada } from "./Bancada";
import { Selo } from "./Selo";
import { Boneco } from "./Boneco";
import { Janela } from "./Janela";
import { Nuvens, Esteira } from "./Cenario";
import { Legenda } from "./Legenda";

export const CenaEsteira: React.FC<{ f: number; estilo: string; etapa: string; de: number; t: number; chave: string; titulo: string; modelo: string; nota: number | null; frase: string; feed: string[]; feitos: number }> = ({ f, estilo, etapa, de, t, chave, titulo, modelo, nota, frase, feed, feitos }) => {
    const E = ESTILOS[estilo] ?? ESTILOS["recorte-papel"];
    const P = E.P;
    const ctx: any = { frame: f, f, W: 1280, H: 620, u: 1, seed: 7, dur: 999999, vertical: false };
    const i = indice(etapa);
    const cor = (k: number) => P.cores[k % P.cores.length];

    const status = etapa === "falhou" ? "falha" : i === 2 ? "rodando" : i > 2 ? "ok" : "parada";
    const humor = estadoDaNota(nota);
    const coderHumor = etapa === "coder" ? "trabalhando" : etapa === "falhou" ? "susto" : humor === "trabalhando" ? "esperando" : humor;
    const techLeadHumor = etapa === "tech_lead" ? "trabalhando" : etapa === "pronto" ? "feliz" : "esperando";
    const c = posCartao(de, i, t);

    const JAN = ["quadro", "editor", "testes", "lupa", "pilha"] as const;

    return (
        <svg width={1280} height={620} viewBox="0 0 1280 620">
            <defs>{P.defs?.(ctx)}</defs>
            {P.fundo(ctx)}
            <rect x={0} y={0} width={1280} height={498} fill={corDoCeu(ceuDaNota(nota)).topo} opacity={0.15} />
            <rect x={0} y={498} width={1280} height={10} fill={E.tema.texto} opacity={0.18} />
            <Nuvens f={f} />
            {["Jira", "Coder", "Testes", "Tech lead", "Pronto"].map((n, k) => (
                <Casinha key={n} x={XS[k]} nome={n} cor={cor(k)} ativa={k === i} f={f} escala={escalaCasa(k, i, t)}>
                    <Janela tipo={JAN[k]} f={f} ativa={k === i} n={feitos} />
                </Casinha>
            ))}
            <Esteira f={f} />
            <Bancada x={XS[2]} status={status} f={f} />
            <Boneco model={modelo || "qwen2.5-coder:7b"} f={f} x={XS[1] + 125} y={498} estado={coderHumor} />
            <Boneco model="qwen2.5-coder:14b" f={f + 13} x={XS[3] + 125} y={498} estado={techLeadHumor} />
            <CartaoJira x={c.x} y={c.y} chave={chave} titulo={titulo} cor={cor(1)} rot={Math.round(Math.sin(f / 10) * 3)} />
            {etapa === "pronto" && <Selo x={XS[3]} y={250} texto="APROVADO" cor="#1f7a4d" t={t} />}
            {etapa === "falhou" && <Selo x={XS[2]} y={250} texto="FALHOU" cor="#c0392b" t={t} />}
            <Legenda frase={frase} t={t} feed={feed} tema={{ ...E.tema, font: E.tema.font }} />
        </svg>
    );
}
