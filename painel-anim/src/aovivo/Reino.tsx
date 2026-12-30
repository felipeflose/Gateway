// O reino (Felipe, 30/12/2026): um mini Olimpo, um mini Tártaro, uma mini arena do Prometeu… cada agente no seu lugar,
// fazendo as coisas dele. Os desenhos são os das abas; o log decide quem age.
import React from "react";
import { random } from "remotion";
import { Deus, type Atributo, type Coroa } from "../mito/Deus";
import { Aguia, corDe, DE_PE, Fogo, Gladiador, Golem, Prometeu } from "../mito/prometeu/Lutadores";
import { Furia, Morador } from "../mito/tartaro/Moradores";
import { Globo, Tita } from "../mito/esteira/CenaEsteira";
import { Cerbero } from "../fila/cerbero";

export const MAPA_W = 940, CEL_W = 313, CEL_H = 228;
type Lugar = { nome: string; col: number; lin: number; ceu: string; chao: string };
export const LUGARES: Record<string, Lugar> = {
  olimpo: { nome: "Olimpo", col: 0, lin: 0, ceu: "#5c8fd6", chao: "#f2ead8" },
  arena: { nome: "Arena do Prometeu", col: 1, lin: 0, ceu: "#8a3f2a", chao: "#d9a566" },
  portao: { nome: "Portão do Cérbero · Fila de IA", col: 2, lin: 0, ceu: "#2c2450", chao: "#4a3b5c" },
  esteira: { nome: "Esteira do Atlas", col: 0, lin: 1, ceu: "#3d6b63", chao: "#8a6a45" },
  vila: { nome: "Vila das apps", col: 1, lin: 1, ceu: "#7aa6b8", chao: "#8aa15c" },
  tartaro: { nome: "Tártaro", col: 2, lin: 1, ceu: "#2a0d0d", chao: "#52190f" },
  biblioteca: { nome: "Biblioteca", col: 0, lin: 2, ceu: "#4a3a2a", chao: "#8b6b4a" },
  muralha: { nome: "Muralha", col: 1, lin: 2, ceu: "#27384f", chao: "#5d6470" },
  porto: { nome: "Porto do Estige", col: 2, lin: 2, ceu: "#14222e", chao: "#3b4a52" },
};

type Morada = { lugar: string; x: number; y: number; toga?: string; atributo?: Atributo; coroa?: Coroa; barba?: boolean; s?: number };
const M = (lugar: string, x: number, y: number, toga?: string, atributo?: Atributo, mais: Partial<Morada> = {}): Morada => ({ lugar, x, y, toga, atributo, ...mais });
// x, y dentro do lugar (os pés)
export const MORADAS: Record<string, Morada> = {
  zeus: M("olimpo", 156, 180, "#f2c94c", "raio", { coroa: "raios", barba: true, s: 0.46 }), olimpo: M("olimpo", 62, 196, "#c9b037", "globo", { coroa: "estrelas" }),
  socrates: M("olimpo", 252, 196, "#e7e0cd", "pergaminho", { barba: true }),
  prometeu: M("arena", 52, 196), cerbero: M("portao", 156, 186),
  odisseu: M("esteira", 46, 196, "#2f6f8f", "bussola", { barba: true }), atlas: M("esteira", 160, 196), iris: M("esteira", 272, 196, "#db6fa8", "lira"),
  investigador: M("vila", 40, 146, "#8b7bb8", "escudo", { s: 0.3 }), falador: M("vila", 118, 146, "#c2726a", "lira", { s: 0.3 }),
  pilulas: M("vila", 196, 146, "#93c5fd", "nenhum", { s: 0.3 }), obsidian: M("vila", 272, 146, "#374151", "compasso", { s: 0.3 }),
  semideus: M("vila", 58, 210, "#b08d57", "escudo", { s: 0.3 }), hestia: M("vila", 156, 210, "#d97706", "tocha", { s: 0.32 }), hermes: M("vila", 254, 210, "#38a3a5", "caduceu", { s: 0.32 }),
  tartaro: M("tartaro", 156, 120), hercules: M("tartaro", 200, 202, "#b45309", "nenhum", { barba: true }), cura: M("tartaro", 276, 202, "#e2f0e4", "caduceu", { barba: true }),
  mnemosine: M("biblioteca", 56, 196, "#7c6fb0", "pergaminho", { coroa: "estrelas" }), demeter: M("biblioteca", 156, 196, "#65a30d", "trigo"),
  arquimedes: M("biblioteca", 256, 196, "#4a6fa5", "compasso", { barba: true }),
  argos: M("muralha", 46, 200, "#4d7c5f", "lanterna"), egide: M("muralha", 120, 200, "#64748b", "escudo"),
  nemesis: M("muralha", 194, 200, "#6b2d5c", "balanca"), talos: M("muralha", 266, 200, "#a16207", "escudo", { s: 0.4 }),
  caronte: M("porto", 70, 176, "#3f3f55", "lanterna"), jano: M("porto", 208, 184, "#57534e", "lanterna"),
  gateway: M("porto", 274, 184, "#94846a", "pergaminho", { barba: true }),
};
const origem = (l: string): [number, number] => [LUGARES[l].col * CEL_W, LUGARES[l].lin * CEL_H];
/** Onde o agente está no mapa (à altura do peito), para o fio e o balão. */
export const ondeEsta = (id: string): [number, number] => { const m = MORADAS[id], [x, y] = origem(m.lugar); return [x + m.x, y + m.y - 40]; };

export type Cena = { q: number; de: string; para: string; erro: boolean; fase: number; ativo: { model?: string; app?: string; title?: string; category?: string } | null;
  naFila: number; modeloDaArena: string; ir: (id: string) => void };

const curto = (m: string) => m.replace(/:latest$/, "").split("/").pop() as string;

const Cenario: React.FC<{ id: string; q: number; aceso: boolean; cor: string; erro: boolean }> = ({ id, q, aceso, cor, erro }) => {
  const l = LUGARES[id];
  return (
    <g>
      <rect width={CEL_W} height={CEL_H} fill={l.ceu} />
      {id === "olimpo" && <>
        {[0, 1, 2].map((k) => <g key={k} transform={`translate(${((q * (0.3 + k * 0.12) + k * 130) % 420) - 60},${50 + k * 24})`} fill="#fff" opacity={0.75}><ellipse rx={36} ry={11} /><ellipse cx={16} cy={-7} rx={20} ry={11} /></g>)}
        {[22, 96, 216, 290].map((x) => <g key={x} fill="#f7f0de" stroke="#8b7d5e" strokeWidth={2}><rect x={x - 8} y={70} width={16} height={118} /><rect x={x - 13} y={62} width={26} height={9} /></g>)}
      </>}
      {id === "arena" && <>{Array.from({ length: 6 }, (_, k) => <path key={k} d={`M${k * 56 + 6},150 V100 Q${k * 56 + 27},70 ${k * 56 + 48},100 V150 Z`} fill="#5a2418" stroke="#e0b477" strokeWidth={4} />)}</>}
      {id === "portao" && <>
        {Array.from({ length: 30 }, (_, k) => <circle key={k} cx={random("p" + k) * CEL_W} cy={random("r" + k) * 90} r={1.2} fill="#fff" opacity={0.3 + 0.5 * Math.abs(Math.sin(q / 20 + k))} />)}
        {[26, 286].map((x) => <g key={x}><rect x={x - 16} y={50} width={32} height={140} fill="#6d5a7e" stroke="#1b1020" strokeWidth={3} /><g transform={`translate(${x},50) scale(.35)`}><Fogo f={q + x} /></g></g>)}
      </>}
      {id === "esteira" && <>{[0, 1, 2].map((k) => <path key={k} d={`M${k * 130 - 40},160 l70,-80 l70,80 Z`} fill="#2f534d" />)}</>}
      {id === "vila" && <>{[20, 100, 180, 262].map((x, k) => <g key={x} stroke="#3b2a1a" strokeWidth={2.5}><rect x={x - 2} y={62} width={44} height={34} fill={["#f4e7c5", "#e9c7a1", "#d8e2c2", "#f0d3d3"][k]} /><path d={`M${x - 8},62 L${x + 20},40 L${x + 48},62 Z`} fill="#a4492f" /><rect x={x + 14} y={76} width={12} height={20} fill="#6b4a2a" /></g>)}</>}
      {id === "tartaro" && <>{[[30, 40], [284, 30]].map(([x, y], k) => <path key={k} d={`M${x},0 Q${x + Math.sin(q / 30 + k) * 14},${y + 40} ${x},${y + 110}`} fill="none" stroke="#8d8d96" strokeWidth={6} strokeDasharray="10 6" />)}</>}
      {id === "biblioteca" && <>{[34, 74, 114].map((y, r) => <g key={y}><rect x={10} y={y + 26} width={292} height={6} fill="#2e2015" />{Array.from({ length: 24 }, (_, k) => <rect key={k} x={14 + k * 12} y={y + random(`b${r}-${k}`) * 6} width={9} height={26 - random(`b${r}-${k}`) * 6} fill={["#a4492f", "#4a6fa5", "#65804a", "#c9a227"][(k + r) % 4]} />)}</g>)}</>}
      {id === "muralha" && <>
        <rect y={92} width={CEL_W} height={80} fill="#79808c" />{Array.from({ length: 11 }, (_, k) => <rect key={k} x={k * 30} y={76} width={18} height={18} fill="#79808c" />)}
        {Array.from({ length: 18 }, (_, k) => <path key={k} d={`M${(k % 9) * 36 + (k > 8 ? 18 : 0)},${104 + Math.floor(k / 9) * 30} h30`} stroke="#4c525c" strokeWidth={3} />)}
      </>}
      {id === "porto" && <>
        <circle cx={260} cy={46} r={18} fill="#e9e2c4" opacity={0.8} />
        {[0, 1, 2].map((k) => <path key={k} d={`M-20,${150 + k * 16} ` + Array.from({ length: 9 }, (_, i) => `q22,${(i % 2 ? 8 : -8) * Math.sin(q / 18 + k)} 44,0`).join(" ")} fill="none" stroke="#4f8593" strokeWidth={5} opacity={0.8 - k * 0.2} />)}
        <rect x={170} y={186} width={143} height={12} fill="#6b4a2a" />
      </>}
      {id !== "porto" && <rect y={CEL_H - 46} width={CEL_W} height={46} fill={l.chao} />}
      {id === "tartaro" && Array.from({ length: 14 }, (_, k) => <circle key={k} cx={random("l" + k) * CEL_W} cy={CEL_H - 6 - ((q * (0.5 + random("v" + k)) + random("h" + k) * 70) % (aceso && erro ? 190 : 70))} r={2 + random("t" + k) * 4} fill="#ff6a2a" opacity={0.85} />)}
      <rect width={CEL_W} height={CEL_H} fill="none" stroke={aceso ? cor : "#140c1c"} strokeWidth={aceso ? 7 : 3} />
    </g>
  );
};

const Nome: React.FC<{ x: number; y: number; t: string; aceso: boolean; cor: string }> = ({ x, y, t, aceso, cor }) => (
  <text x={x} y={y} textAnchor="middle" fontSize={aceso ? 14 : 11.5} fontWeight={800} fill={aceso ? cor : "#f4ecd8"} stroke="#120c06" strokeWidth={4} paintOrder="stroke">{t}</text>
);

export const Reino: React.FC<{ c: Cena; nomes: Record<string, string> }> = ({ c, nomes }) => {
  const { q, de, para, erro, fase, ativo, naFila } = c, cor = erro ? "#ff6b5e" : "#ffd36b";
  const acesos = new Set([de, para].filter(Boolean)), lugarAceso = new Set([...acesos].map((a) => MORADAS[a].lugar));
  const golpe = fase < 24 || (Boolean(ativo) && q % 50 < 24), f = fase < 24 ? fase : q % 50;
  const luta = golpe && (acesos.has("prometeu") || Boolean(ativo));
  const modelo = c.modeloDaArena, codigo = ativo?.category === "sdlc";

  const figura = (id: string) => {
    const m = MORADAS[id], faz = id === de, recebe = id === para && fase > 18, aceso = faz || recebe;
    // cada um tem as suas duas coisas: trabalha um pouco, anda um pouco; no log, aponta (ou ergue, se deu erro)
    const turno = Math.floor((q + random(id) * 400) / 120) % 2;
    const andando = !aceso && turno === 1;
    const vai = andando ? Math.sin((q + random(id) * 400) / 120 * Math.PI) * 14 : 0;
    const pose = faz ? (erro ? "erguendo" : "apontando") : recebe ? "festa" : andando ? "andando" : id === "zeus" ? "sentado" : "segurando";
    const s = (m.s ?? 0.38) * (aceso ? 1.18 : 1);
    return (
      <g key={id} style={{ cursor: "pointer" }} onClick={() => c.ir(id)}>
        <rect x={m.x - 30} y={m.y - 80} width={60} height={95} fill="transparent" />
        <ellipse cx={m.x + vai} cy={m.y + 2} rx={aceso ? 34 : 22} ry={6} fill={aceso ? cor : "#000"} opacity={aceso ? 0.7 : 0.3} />
        <g transform={`translate(${m.x + vai},${m.y}) scale(${s})`}>
          <Deus f={q + Math.floor(random(id) * 200)} pose={pose as any} atributo={m.atributo!} toga={m.toga!} coroa={m.coroa || "louro"} barba={m.barba} olhos={faz && erro ? "susto" : "abertos"} />
        </g>
        <Nome x={m.x} y={m.y + 15} t={nomes[id]} aceso={aceso} cor={cor} />
      </g>
    );
  };

  const especial: Record<string, React.ReactNode> = {
    olimpo: acesos.has("zeus") && fase < 20 ? <path d="M180,0 L150,70 L170,72 L128,140" fill="none" stroke="#fff6b0" strokeWidth={8} /> : null,
    arena: (
      <g>
        <g transform="translate(52,196) scale(.4)" style={{ cursor: "pointer" }} onClick={() => c.ir("prometeu")}>
          <Prometeu f={q} a={{ mao: { x: acesos.has("prometeu") ? 150 : 96, y: -196 }, maoE: { x: -70, y: -92 }, testa: 0, boca: acesos.has("prometeu") ? 0.6 : 0, inclina: 0, olhar: 1, chama: 1 }} />
        </g>
        <rect x={6} y={166} width={96} height={12} rx={3} fill="#fff3da" stroke="#1b1408" strokeWidth={3} />
        <g transform="translate(16,166) scale(.36)"><Aguia f={q} susto={erro && lugarAceso.has("arena") ? 1 : 0} bica={0} /></g>
        <g transform="translate(152,198) scale(.55)"><Gladiador f={q} arma="espada" cor={corDe(modelo || "nenhum")} l={{ ...DE_PE, ang: luta ? (f < 6 ? -105 : f < 12 ? 70 : 18) : 18 }} /></g>
        <g transform={`translate(${250 + (luta && f > 8 && f < 16 ? (f % 2 ? 4 : -4) : 0)},198) scale(.52)`}><Golem f={q} runa={codigo ? "</>" : "IA"} lado={-1} e={{ dano: 0.3, partiu: -1, golpe: luta ? f - 8 : -1, soco: 0, vence: 0 }} /></g>
        <Nome x={52} y={212} t="Prometeu" aceso={acesos.has("prometeu")} cor={cor} />
        <Nome x={180} y={212} t={modelo ? curto(modelo) : "sem arma"} aceso={luta} cor={cor} />
      </g>
    ),
    portao: (
      <g>
        <g transform="translate(156,190) scale(.6)" style={{ cursor: "pointer" }} onClick={() => c.ir("cerbero")}>
          <Cerbero pose={erro && acesos.has("cerbero") ? "susto" : ativo || acesos.has("cerbero") ? "normal" : "dormindo"} f={q} tp={q % 90} late={acesos.has("cerbero")} placa={{ cor: "#a16207", texto: String(naFila), esc: 1, bal: Math.sin(q / 20) * 3 }} />
        </g>
        <Nome x={156} y={208} t={ativo ? `Cérbero · ${curto(ativo.model || "")}` : "Cérbero · fila ociosa"} aceso={acesos.has("cerbero")} cor={cor} />
        <Nome x={156} y={222} t={ativo ? `${ativo.app} · ${naFila} esperando` : ""} aceso={false} cor={cor} />
      </g>
    ),
    esteira: (
      <g>
        {Array.from({ length: 12 }, (_, k) => <path key={k} d={`M${((k * 30 + q * (codigo ? 2.4 : 0.6)) % 360) - 30},202 l12,14`} stroke="#3b2a1a" strokeWidth={5} />)}
        <g transform={`translate(${160 + Math.sin(q / 60) * 26},196) scale(.42)`} style={{ cursor: "pointer" }} onClick={() => c.ir("atlas")}>
          <Tita f={q} andar={1} carrega curva={codigo || acesos.has("atlas") ? 1 : 0.3} />
          <Globo x={0} y={-258} r={46} f={q} texto={codigo ? (String(ativo?.title || "").match(/KAN-\d+/)?.[0] ?? "card") : "cards"} giro={Math.sin(q / 25) * 5} brilho={acesos.has("atlas") || codigo ? 1 : 0} />
        </g>
        <Nome x={160} y={212} t="Atlas" aceso={acesos.has("atlas")} cor={cor} />
      </g>
    ),
    tartaro: (
      <g>
        <g transform="translate(64,196) scale(.42)"><Morador tipo="timeout" f={q} v={1} a={lugarAceso.has("tartaro") ? 1 : 0.3} /></g>
        <g transform={`translate(${156 + Math.sin(q / 37) * 60},${96 + Math.sin(q / 23) * 18})`} style={{ cursor: "pointer" }} onClick={() => c.ir("tartaro")}>
          <Furia f={q} qual={1} s={acesos.has("tartaro") || (erro && fase < 40) ? 0.75 : 0.5} bate={erro && fase < 30 ? fase / 30 : 0} />
        </g>
        <Nome x={156} y={142} t="Tártaro" aceso={acesos.has("tartaro")} cor={cor} />
      </g>
    ),
    porto: (
      <g>
        <g transform={`translate(${70 + Math.sin(q / 90) * 34},${168 + Math.sin(q / 14) * 4})`}>
          <path d="M-56,8 Q-40,38 0,38 Q42,38 62,4 Q30,18 0,18 Q-34,18 -56,8 Z" fill="#4a3424" stroke="#120c06" strokeWidth={3} />
        </g>
      </g>
    ),
  };
  const proprio = new Set(["prometeu", "cerbero", "atlas", "tartaro"]);

  return (
    <g>
      {Object.entries(LUGARES).map(([id, l]) => {
        const [x, y] = origem(id);
        return (
          <g key={id} transform={`translate(${x},${y})`}>
            <clipPath id={`lug-${id}`}><rect width={CEL_W} height={CEL_H} /></clipPath>
            <g clipPath={`url(#lug-${id})`}>
              <Cenario id={id} q={q} aceso={lugarAceso.has(id)} cor={cor} erro={erro} />
              {especial[id]}
              {Object.keys(MORADAS).filter((a) => MORADAS[a].lugar === id && !proprio.has(a)).map((a) => a === "caronte"
                ? <g key={a} transform={`translate(${Math.sin(q / 90) * 34},${Math.sin(q / 14) * 4})`}>{figura(a)}</g> : figura(a))}
            </g>
            <rect x={5} y={5} width={l.nome.length * 7.4 + 18} height={21} rx={6} fill="#140c04" opacity={0.85} />
            <text x={14} y={20} fontSize={12.5} fontWeight={800} fill="#e8b84b">{l.nome}</text>
          </g>
        );
      })}
    </g>
  );
};
