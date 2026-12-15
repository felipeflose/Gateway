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
import { Voltas } from "./Voltas";
import { BarraProgresso } from "./BarraProgresso";

// Novos nomes das etapas mais descritivos
export const ETAPAS_NOMES = [
  { id: "card", nome: "1. Spec + Testes", curto: "Spec", icone: "📋" },
  { id: "coder", nome: "2. Coder escreve", curto: "Coder", icone: "⌨️" },
  { id: "testes", nome: "3. Roda testes", curto: "Testes", icone: "🧪" },
  { id: "tech_lead", nome: "4. Tech Lead revisa", curto: "TL", icone: "👁️" },
  { id: "pronto", nome: "5. Aplicado", curto: "✅", icone: "✅" },
] as const;

export const ETAPAS = ETAPAS_NOMES.map(e => e.id);

export const CenaEsteira: React.FC<{
  f: number;
  estilo: string;
  etapa: string;
  de: number;
  t: number;
  chave: string;
  titulo: string;
  modelo: string;
  nota: number | null;
  frase: string;
  feed: string[];
  feitos: number;
  voltas?: number;
  motivo?: string;
}> = ({
  f,
  estilo,
  etapa,
  de,
  t,
  chave,
  titulo,
  modelo,
  nota,
  frase,
  feed,
  feitos,
  voltas = 0,
  motivo = "",
}) => {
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

  // Encontrar a etapa atual para exibir info
  const etapaAtual = ETAPAS_NOMES.find(e => e.id === etapa) || ETAPAS_NOMES[0];
  const etapaAnterior = de < ETAPAS_NOMES.length ? ETAPAS_NOMES[de] : ETAPAS_NOMES[0];

  return (
    <svg width={1280} height={620} viewBox="0 0 1280 620">
      <defs>{P.defs?.(ctx)}</defs>
      {P.fundo(ctx)}
      {/* Céu com cor baseada na nota */}
      <rect x={0} y={0} width={1280} height={498} fill={corDoCeu(ceuDaNota(nota)).topo} opacity={0.15} />
      {/* Linha do chão */}
      <rect x={0} y={498} width={1280} height={10} fill={E.tema.texto} opacity={0.18} />
      <Nuvens f={f} />

      {/* 5 Casas/Etapas do SDLC */}
      {ETAPAS_NOMES.map((et, k) => (
        <Casinha
          key={et.id}
          x={XS[k]}
          nome={et.curto}
          cor={cor(k)}
          ativa={k === i}
          f={f}
          escala={escalaCasa(k, i, t)}
          icone={et.icone}
          nomeCompleto={et.nome}
        >
          <Janela tipo={JAN[k]} f={f} ativa={k === i} n={feitos} />
        </Casinha>
      ))}

      {/* Setas entre as casas indicando o fluxo */}
      {ETAPAS_NOMES.slice(0, -1).map((_, k) => (
        <SetaFluxo
          key={k}
          x1={XS[k] + 75}
          x2={XS[k + 1] - 75}
          y={320}
          ativa={k === i - 1 || (etapa === "falhou" && k === 1)}
          f={f}
          cor={E.tema.acento}
        />
      ))}

      <Esteira f={f} />
      <Bancada x={XS[2]} status={status} f={f} />
      <Boneco model={modelo || "qwen2.5-coder:7b"} f={f} x={XS[1] + 125} y={498} estado={coderHumor} />
      <Boneco model="qwen2.5-coder:14b" f={f + 13} x={XS[3] + 125} y={498} estado={techLeadHumor} />

      {/* Card Jira movendo-se */}
      <CartaoJira
        x={c.x}
        y={c.y}
        chave={chave}
        titulo={titulo}
        cor={cor(1)}
        rot={Math.round(Math.sin(f / 10) * 3)}
        voltas={voltas}
        etapa={etapa}
      />

      {/* Selos de resultado */}
      {etapa === "pronto" && <Selo x={XS[4]} y={250} texto="APLICADO" cor="#1f7a4d" t={t} />}
      {etapa === "aprovado" && <Selo x={XS[3]} y={250} texto="APROVADO" cor="#1f7a4d" t={t} />}
      {etapa === "falhou" && (
        <>
          <Selo x={XS[2]} y={250} texto="FALHOU NOS TESTES" cor="#c0392b" t={t} />
          {motivo && <MotivoFalha x={XS[2]} y={300} motivo={motivo} t={t} tema={E.tema} />}
        </>
      )}

      {/* Painel de progresso da etapa atual */}
      <BarraProgresso
        x={XS[i]}
        y={210}
        etapa={etapaAtual.nome}
        modelo={modelo}
        voltas={voltas}
        f={f}
        t={t}
        tema={E.tema}
        ativo={etapa !== "card" && etapa !== "pronto" && etapa !== "falhou"}
      />

      {/* Contador de voltas (iterações) */}
      {voltas > 0 && (
        <Voltas
          x={XS[i] + 100}
          y={170}
          voltas={voltas}
          tema={E.tema}
          f={f}
        />
      )}

      <Legenda frase={frase} t={t} feed={feed} tema={{ ...E.tema, font: E.tema.font }} />
    </svg>
  );
};

// Seta animada entre as etapas
const SetaFluxo: React.FC<{
  x1: number;
  x2: number;
  y: number;
  ativa: boolean;
  f: number;
  cor: string;
}> = ({ x1, x2, y, ativa, f, cor }) => {
  const centro = (x1 + x2) / 2;
  const pulsar = ativa ? Math.abs(Math.sin(f / 15)) * 3 : 0;
  const opacidade = ativa ? 0.9 : 0.3;

  return (
    <g opacity={opacidade}>
      {/* Linha da seta */}
      <line
        x1={x1}
        x2={x2}
        y1={y}
        y2={y}
        stroke={cor}
        strokeWidth={3 + pulsar}
        strokeDasharray="8 4"
        strokeDashoffset={-f * 0.5}
      />
      {/* Ponta da seta */}
      <polygon
        points={`${x2},${y - 8 - pulsar} ${x2 - 16 - pulsar},${y} ${x2},${y + 8 + pulsar}`}
        fill={cor}
      />
      {/* Círculos pulsando quando ativa */}
      {ativa && Array.from({ length: 3 }, (_, k) => (
        <circle
          key={k}
          cx={centro + Math.sin(f / 10 + k * 2) * 20}
          cy={y + Math.cos(f / 10 + k * 2) * 5}
          r={4 + Math.abs(Math.sin(f / 8 + k)) * 3}
          fill={cor}
          opacity={0.6}
        />
      ))}
    </g>
  );
};

// Painel mostrando motivo da falha
const MotivoFalha: React.FC<{
  x: number;
  y: number;
  motivo: string;
  t: number;
  tema: any;
}> = ({ x, y, motivo, t, tema }) => {
  if (t < 0) return null;
  const p = Math.min(1, t / 8);
  const curto = motivo.length > 60 ? motivo.slice(0, 57) + "…" : motivo;

  return (
    <g transform={`translate(${x} ${y}) scale(${0.8 + 0.2 * p})`} opacity={p}>
      <rect x={-180} y={-20} width={360} height={80} rx={8} fill={tema.painelBg} stroke="#c0392b" strokeWidth={3} />
      <text x={0} y={-8} textAnchor="middle" fontFamily="Georgia, serif" fontSize={14} fontWeight={700} fill="#c0392b">
        Por que falhou:
      </text>
      <text x={0} y={16} textAnchor="middle" fontFamily="'JetBrains Mono', monospace" fontSize={11} fill={tema.painelTexto}>
        {curto}
      </text>
      <text x={0} y={38} textAnchor="middle" fontFamily="Georgia, serif" fontSize={10} fill="#b54708">
        ⚠ Corrija a spec/teste e reenvie o card
      </text>
    </g>
  );
};

export default CenaEsteira;