import React from "react";
import { LINHA, SANS } from "../Palco";
import { entre, estala, fase, freia, suave, type Pt } from "../cinema";
import { detalhe, meta, SEV } from "../dados";
import { T, type Oficio, type Props } from "./CenaOficio";
import { arr, num, obj, str } from "./logs";
import { Anfora, Ceu, Chamas, Coluna, corDaApp, curto, Interroga, L, Nuvem, OURO, Papiro, Rocha, Rotulo, semente, Templo } from "./pecas";
import { TRAJES } from "./rostos";

const CHAO = 302;
const sevDe = (p: Props, id: string) => p.g?.slos.find((s) => s.id === id)?.sev ?? "ok";
const v0 = (n: number | null, pad: number) => (n === null ? pad : n);
/** As apps reais do Gateway; enquanto o Panteão não chega, templos sem nome. */
const apps6 = (p: Props) => (p.apps.length ? p.apps.slice(0, 6) : ["", "", "", "", ""]);
const daApp = (p: Props) => { const l = apps6(p), s = `${p.e?.app ?? ""} ${p.e?.alvo ?? ""} ${p.e?.fato ?? ""}`, i = l.findIndex((a) => a !== "" && s.includes(a)); return i < 0 ? Math.min(2, l.length - 1) : i; };
const lado = (k: number, n: number, a = 360, b = 1200) => (n <= 1 ? (a + b) / 2 : a + (k * (b - a)) / (n - 1));
const ilumina = (p: Props, x: number) => (p.m.varre > 0 && p.m.varre < 1 ? Math.max(0, 1 - Math.abs(x - entre(330, 1240, p.m.varre)) / 90) : 0);

// ---------------------------------------------------------------- Hermes: correio entre as ilhas das apps
const Carta: React.FC<{ f: number; asas?: boolean; cor?: string }> = ({ f, asas = true, cor = "#fff7e0" }) => <g {...L} strokeWidth={2.8}>{asas ? [-1, 1].map((d) => <path key={d} d={`M${d * 18},-4 q${d * 20},${-24 + Math.sin(f / 2) * 12} ${d * 42},-6 q${-d * 8},6 ${-d * 16},6 q${-d * 8},4 ${-d * 26},8 Z`} fill="#fff" />) : null}<rect x={-22} y={-15} width={44} height={30} rx={2} fill={cor} /><path d="M-22,-15 L0,5 L22,-15" fill="none" /><circle cy={5} r={5} fill="#dc2626" strokeWidth={2} /></g>;
const hermes: Oficio = {
  placa: "correio do Olimpo", ocioso: "As rotas estão livres. Nenhuma notícia do correio ainda.",
  heroi: TRAJES.hermes,
  mao: ({ f }) => <g {...L}><line x1={0} y1={34} x2={0} y2={-60} stroke={LINHA} strokeWidth={9} strokeLinecap="round" /><line x1={0} y1={34} x2={0} y2={-60} stroke={OURO} strokeWidth={5} strokeLinecap="round" />{[-1, 1].map((d) => <g key={d}><path d={`M0,22 C${d * 18},10 ${-d * 18},-6 0,-18 C${d * 15},-28 ${-d * 8},-38 ${d * 10},-44`} fill="none" stroke="#0e7490" strokeWidth={4.5} /><path d={`M0,-54 q${d * 16},${-18 + Math.sin(f / 4) * 5} ${d * 32},-4 q${-d * 12},5 ${-d * 32},12 Z`} fill="#fff" strokeWidth={2.4} /></g>)}</g>,
  voa: ({ f }) => <Carta f={f} />, alvo: () => ({ x: 770, y: 206 }),
  Fundo: ({ f }) => <g><Ceu id="her-c" f={f} cores={["#2b7fc4", "#8fd0f2", "#fde9c4"]} /><circle cx={1010} cy={64} r={40} fill="#fff3b0" />{[0, 1, 2, 3, 4].map((k) => <Nuvem key={k} x={((k * 330 + f * (0.3 + k * 0.07)) % 1700) - 180} y={50 + (k * 67) % 190} s={0.8 + (k % 3) * 0.3} op={0.75} />)}</g>,
  Mundo: (p) => {
    const { f, t, m, e, g } = p, l = apps6(p), pos = (k: number): Pt => ({ x: lado(k, l.length), y: k % 2 ? 250 : 150 }), falhos = g ? meta(g, "wh_falhos") : null, parada = detalhe(g, "apps_disponiveis");
    const quebrada = m.mal > 0.05 && m.b < 0, destino = pos(Math.min(l.length - 1, 4)), voa = m.ok ? suave(fase(m.b, 10, 70)) : 0, cai = e?.desfecho === "falhou" ? fase(m.b, 6, 50) : 0;
    return (
      <g>
        {l.slice(1).map((_, k) => { const a = pos(k), b = pos(k + 1), q = ((f + k * 37) % 150) / 150; return <g key={k}><path d={`M${a.x},${a.y - 50} Q${(a.x + b.x) / 2},${Math.min(a.y, b.y) - 120} ${b.x},${b.y - 50}`} fill="none" stroke="#fff" strokeWidth={3} strokeDasharray="3 10" strokeLinecap="round" opacity={0.85} />{p.m.mal < 0.1 ? <g transform={`translate(${(1 - q) ** 2 * a.x + 2 * q * (1 - q) * ((a.x + b.x) / 2) + q * q * b.x} ${(1 - q) ** 2 * (a.y - 50) + 2 * q * (1 - q) * (Math.min(a.y, b.y) - 120) + q * q * (b.y - 50)}) scale(0.55)`}><Carta f={f + k * 9} /></g> : null}</g>; })}
        {l.map((a, k) => { const q = pos(k), b = ilumina(p, q.x); return <g key={k} transform={`translate(0 ${Math.sin(f / 24 + k) * 5})`}><Nuvem x={q.x} y={q.y + 12} s={1.15} /><Templo x={q.x} y={q.y} s={0.86 + b * 0.16} cor={a ? corDaApp(a) : "#94a3b8"} f={f} /><g opacity={1}><Rotulo x={q.x} y={q.y + 22} texto={a || "app"} tam={12} /></g>{b > 0.4 ? <text x={q.x} y={q.y - 92} textAnchor="middle" fontSize={26 * b} fill="#16a34a" stroke="#fff" strokeWidth={2} paintOrder="stroke">✓</text> : null}</g>; })}
        {e && e.desfecho !== "ronda" && m.ve > 0 ? <g opacity={1 - m.sai}>
          <g opacity={m.ve * (1 - (m.ok ? m.pos : 0))}><Nuvem x={770} y={176} s={1.7} cor="#475569" /><Nuvem x={748} y={160} s={1.2} cor="#64748b" />{f % 46 < 7 ? <polygon points="790,190 812,190 800,214 818,214 780,262 792,226 776,226" fill="#fde047" {...L} strokeWidth={2.5} /> : null}</g>
          <g transform={`translate(${entre(770, destino.x, voa)} ${entre(212, destino.y - 60, voa) - Math.sin(Math.PI * voa) * 60 + cai * 150 + Math.sin(f / 10) * 4}) rotate(${quebrada ? Math.sin(f / 4) * 14 : cai * 240}) scale(${1.7 * m.ve * (1 - voa * 0.6)})`}><Carta f={f} asas={m.ok && m.b > 0} cor={m.ok && m.b > 0 ? "#fff7e0" : "#fecaca"} />{!(m.ok && m.b > 0) ? <path d="M-12,-10 L10,12 M12,-10 L-10,12" stroke="#dc2626" strokeWidth={5} strokeLinecap="round" /> : null}</g>
          {falhos ? <Rotulo x={860} y={172} texto={`${Math.round(falhos)} sem entregar`} tam={12} cor="#b91c1c" /> : null}
        </g> : null}
        {parada ? <Rotulo x={1160} y={78} texto={`apps ${parada}`} tam={12} /> : null}
      </g>
    );
  },
};

// ---------------------------------------------------------------- Héstia: a casa, a lareira e as três ânforas de armazenamento
const qualAnfora = (p: Props) => (/postgres|pg/.test(p.e?.tipo ?? "") ? 1 : /backup/.test(p.e?.tipo ?? "") ? 2 : 0);
const XA = [560, 780, 1000];
const hestia: Oficio = {
  placa: "guardiã da despensa", ocioso: "A lareira está acesa. Esperando a medição do disco.",
  heroi: TRAJES.hestia,
  mao: ({ f }) => <g {...L}><path d="M-20,-8 H20 Q16,12 0,12 Q-16,12 -20,-8 Z" fill="#b8863b" /><g transform="translate(0 -6)"><Chamas f={f} s={0.62} /></g></g>,
  voa: ({ f }) => <g><circle r={20} fill="#fbbf24" opacity={0.4} /><g transform="translate(0 14)"><Chamas f={f} s={0.6} /></g></g>, alvo: (p) => ({ x: XA[qualAnfora(p)], y: 206 }), zoom: 1.36,
  Fundo: ({ f }) => <g><rect x={-300} y={-200} width={1900} height={800} fill="#7c3f24" />{Array.from({ length: 44 }, (_, k) => <rect key={k} x={-120 + (k % 11) * 130 + (Math.floor(k / 11) % 2) * 60} y={-20 + Math.floor(k / 11) * 70} width={118} height={58} rx={5} fill={k % 3 ? "#8b4a2b" : "#965533"} />)}<circle cx={330} cy={230} r={240 + Math.sin(f / 6) * 8} fill="#fbbf24" opacity={0.16} /></g>,
  Mundo: (p) => {
    const { f, m, e, g } = p, qual = e && e.desfecho !== "ronda" ? qualAnfora(p) : -1;
    const ssd = g ? meta(g, "ssd_uso_pct") : null, livre = g ? meta(g, "ssd_livre_gb") : null, pg = g ? meta(g, "pg_total_mb") : null, bk = g ? meta(g, "backup_idade_h") : null, porSev = (id: string) => ({ ok: 0.5, warn: 0.82, bad: 0.97 })[sevDe(p, id)];
    const dados = [{ n: "DISCO", v: ssd === null ? "sem medida" : `${Math.round(ssd)}% usado`, q: ssd === null ? 0.4 : ssd / 100, c: "#0ea5e9", d: livre === null ? "" : `${Math.round(livre)} GB livres` }, { n: "BANCOS", v: pg === null ? "sem medida" : `${(pg / 1024).toFixed(1).replace(".", ",")} GB`, q: porSev("pg_total_mb"), c: "#8b5cf6", d: "PostgreSQL" }, { n: "BACKUP", v: bk === null ? "sem medida" : /sem registro/.test(detalhe(g, "backup_idade_h")) ? "sem registro" : bk < 1 ? "menos de 1 h" : `há ${Math.round(bk)} h`, q: /sem registro/.test(detalhe(g, "backup_idade_h")) ? 0.08 : porSev("backup_idade_h"), c: "#22c55e", d: "última cópia" }];
    return (
      <g>
        <rect x={-100} y={CHAO - 10} width={1600} height={200} fill="#c98e58" {...L} />{Array.from({ length: 14 }, (_, k) => <line key={k} x1={k * 110} y1={CHAO - 8} x2={k * 110 - 40} y2={CHAO + 70} stroke="#a06a3c" strokeWidth={3} />)}
        <g {...L}><rect x={430} y={62} width={700} height={14} fill="#5b3417" />{[460, 1100].map((x) => <path key={x} d={`M${x},76 l0,26 l-18,-26 Z`} fill="#5b3417" />)}{Array.from({ length: 9 }, (_, k) => <g key={k} transform={`translate(${470 + k * 78} 62)`}>{k % 3 === 0 ? <path d="M-14,0 V-22 Q0,-34 14,-22 V0 Z" fill="#c2622d" /> : k % 3 === 1 ? <g><rect x={-18} y={-12} width={36} height={12} rx={6} fill="#f4e2b4" /><rect x={-14} y={-24} width={30} height={12} rx={6} fill="#e9cf94" /></g> : <path d="M-12,0 L-16,-18 H16 L12,0 Z" fill="#65a30d" />}</g>)}</g>
        {/* lareira */}
        <g transform={`translate(372 ${CHAO})`} {...L}><path d="M-58,0 V-92 H58 V0 Z" fill="#78716c" /><path d="M-40,0 V-60 Q0,-92 40,-60 V0 Z" fill="#1c0f0a" /><g transform="translate(0 -4)"><Chamas f={f} s={1.05} /></g><rect x={-66} y={-106} width={132} height={16} fill="#a8a29e" /></g>
        {dados.map((d, k) => {
          const eu = k === qual, cheia = eu && m.ve > 0 ? entre(d.q, m.ok ? Math.max(0.3, d.q - 0.25) : Math.max(d.q, 0.97), m.ok ? m.pos * (1 - m.sai) : m.ve * (1 - m.sai)) : d.q, b = ilumina(p, XA[k]);
          return <g key={k}><ellipse cx={XA[k]} cy={CHAO + 4} rx={58} ry={9} fill="#000" opacity={0.25} /><Anfora id={`hes-${k}`} x={XA[k]} y={CHAO} s={1.02 + b * 0.06} nivel={cheia} cor={d.c} f={f + k * 13} treme={eu ? m.mal * (m.b > 30 ? 0.3 : 1) : 0} /><Rotulo x={XA[k]} y={CHAO - 178} texto={d.n} tam={13} claro cor={d.c === "#0ea5e9" ? "#0369a1" : d.c === "#8b5cf6" ? "#6d28d9" : "#15803d"} /><Rotulo x={XA[k]} y={CHAO - 40} texto={d.v} tam={12} />{d.d ? <text x={XA[k]} y={CHAO + 20} textAnchor="middle" fontFamily={SANS} fontWeight={700} fontSize={11} fill="#4a2a10">{d.d}</text> : null}</g>;
        })}
        {qual >= 0 && m.mal > 0.15 ? <Interroga p={{ x: XA[qual] + 66, y: 112 }} f={f} /> : null}
        {m.ok && m.b > 0 && m.b < 60 ? Array.from({ length: 7 }, (_, k) => { const q = fase(m.b, k * 4, 40 + k * 3); return <circle key={k} cx={XA[Math.max(0, qual)] + Math.sin(k * 2 + q * 4) * 24} cy={130 - q * 90} r={10 + q * 16} fill="#fff" opacity={(1 - q) * 0.6} />; }) : null}
      </g>
    );
  },
};

// ---------------------------------------------------------------- Égide: a muralha da cidade e o escudo
const Escudo: React.FC<{ f: number; gira?: boolean }> = ({ f, gira }) => <g transform={gira ? `rotate(${f * 24})` : ""} {...L}><circle r={34} fill="#7e22ce" /><circle r={24} fill="#c084fc" strokeWidth={2.6} /><circle r={12} fill={OURO} strokeWidth={2.6} />{[0, 60, 120, 180, 240, 300].map((a) => <path key={a} d="M0,-13 L4,-23 H-4 Z" fill={OURO} strokeWidth={1.8} transform={`rotate(${a})`} />)}<path d="M-24,-16 A29 29 0 0 1 2,-29" stroke="#f3e8ff" strokeWidth={4} fill="none" strokeLinecap="round" /></g>;
const egide: Oficio = {
  placa: "muralha da cidade", ocioso: "A muralha está de pé. Esperando a próxima varredura.",
  heroi: TRAJES.egide, mao: ({ f }) => <g transform="translate(8 4)"><Escudo f={f} /></g>, voa: ({ f }) => <Escudo f={f} gira />, volta: true, zoom: 1.4,
  alvo: (p) => ({ x: lado(daApp(p), apps6(p).length, 400, 1170), y: 186 }),
  Fundo: ({ f }) => <g><Ceu id="egi-c" f={f} cores={["#1e1b4b", "#6d28d9", "#f0abfc"]} estrelas={20} /><path d="M-60,330 Q180,170 420,250 T880,200 T1400,260 V420 H-60 Z" fill="#3b1d6b" /></g>,
  Mundo: (p) => {
    const { f, t, m, e, g } = p, l = apps6(p), i = daApp(p), x = (k: number) => lado(k, l.length, 400, 1170), ev = e && e.desfecho !== "ronda", sbom = /sbom|escaneando/.test(e?.tipo ?? ""), portas = g ? meta(g, "portas_publicas") : null, seg = g ? meta(g, "criticas_segredos") : null;
    return (
      <g>
        <rect x={-100} y={CHAO - 6} width={1600} height={200} fill="#8a7a5c" {...L} />
        {l.map((a, k) => { const b = ilumina(p, x(k)), eu = ev && k === i, selado = eu && sbom && m.b >= 0 && e!.desfecho !== "falhou"; return (
          <g key={k}>
            <Templo x={x(k)} y={CHAO - 52} s={1.08} cor={a ? corDaApp(a) : "#94a3b8"} f={f} />
            {eu && sbom && m.ve > 0 && m.b < 30 ? <g transform={`translate(${x(k)} ${entre(60, 124, m.ve)})`} opacity={(1 - m.pos) * m.ve}><Papiro giro={Math.sin(f / 12) * 5} s={0.95} texto="?" /></g> : null}
            {selado ? <g transform={`translate(${x(k)} 214) scale(${estala(fase(m.b, 0, 14)) * (1 - m.sai)})`} opacity={0.95}><circle r={50 + Math.sin(f / 8) * 3} fill="#c084fc" opacity={0.28} /><circle r={50 + Math.sin(f / 8) * 3} fill="none" stroke="#e9d5ff" strokeWidth={4} /></g> : null}
            {b > 0.2 ? <circle cx={x(k)} cy={206} r={58 * b} fill="none" stroke="#e9d5ff" strokeWidth={5} opacity={b} /> : null}
          </g>); })}
        {/* muralha na frente das casas, com ameias */}
        <g {...L}><rect x={290} y={CHAO - 50} width={1010} height={56} fill="#b9aa8a" />{Array.from({ length: 21 }, (_, k) => <rect key={k} x={290 + k * 49} y={CHAO - 66} width={28} height={20} fill="#cbbd9d" />)}</g>{Array.from({ length: 26 }, (_, k) => <path key={k} d={`M${300 + k * 40},${CHAO - 42 + (k % 2) * 22} h24`} stroke="#8f8163" strokeWidth={3} />)}
        {l.map((a, k) => <Rotulo key={k} x={x(k)} y={CHAO - 22} texto={a || "app"} tam={12} />)}
        {/* invasores: porta pública ou vulnerabilidade */}
        {ev && !sbom && m.ve > 0 ? <g opacity={1 - m.sai} transform={`translate(${x(i)} 0)`}><path d={`M0,${CHAO - 50} l-14,20 l16,12 l-10,24`} stroke={LINHA} strokeWidth={7} fill="none" opacity={1 - (m.ok ? m.pos : 0)} />{[0, 1, 2].map((k) => { const q = m.ok ? m.pos : 0; return <g key={k} transform={`translate(${(k - 1) * 60 + (k - 1) * q * 260} ${entre(30, 128 + k * 10, m.ve) - q * 190 + Math.sin(f / 5 + k) * 5}) rotate(${q * 300})`} {...L}><path d="M-20,12 Q-24,-22 0,-24 Q24,-22 20,12 L10,6 L0,14 L-10,6 Z" fill="#7f1d1d" /><path d="M-14,-20 l-8,-14 l14,6 M14,-20 l8,-14 l-14,6" fill="#450a0a" /><circle cx={-7} cy={-6} r={4} fill="#fde047" strokeWidth={1.6} /><circle cx={7} cy={-6} r={4} fill="#fde047" strokeWidth={1.6} /></g>; })}</g> : null}
        {portas !== null && seg !== null ? <Rotulo x={1090} y={66} texto={`${portas} portas abertas, ${seg} brechas`} tam={12} cor={portas + seg ? "#b91c1c" : "#15803d"} /> : null}
      </g>
    );
  },
};

// ---------------------------------------------------------------- Nêmesis: a balança dos acessos
const Mascara: React.FC<{ x: number; y: number; giro?: number; cor?: string }> = ({ x, y, giro = 0, cor = "#e11d48" }) => <g transform={`translate(${x} ${y}) rotate(${giro})`} {...L} strokeWidth={2.6}><path d="M-14,-14 Q0,-20 14,-14 Q16,8 0,17 Q-16,8 -14,-14 Z" fill={cor} /><path d="M-9,-5 l7,2 l-7,3 Z M9,-5 l-7,2 l7,3 Z" fill={LINHA} stroke="none" /><path d="M-6,9 Q0,4 6,9" fill="none" strokeWidth={2.2} /></g>;
const nemesis: Oficio = {
  placa: "juíza dos acessos", ocioso: "O tribunal está vazio. Esperando a próxima auditoria.",
  heroi: TRAJES.nemesis,
  mao: () => <g {...L} transform="rotate(12)"><polygon points="-6,-8 6,-8 5,-84 0,-96 -5,-84" fill="#e2e8f0" /><line x1={0} y1={-14} x2={0} y2={-80} stroke="#94a3b8" strokeWidth={2.4} /><rect x={-17} y={-12} width={34} height={8} rx={3} fill={OURO} /><rect x={-4} y={-5} width={8} height={20} fill="#7a4a20" /></g>,
  voa: () => <g><path d="M-30,44 Q46,0 -30,-44 Q10,0 -30,44 Z" fill="#fff" stroke="#f9a8d4" strokeWidth={5} /></g>, alvo: () => ({ x: 960, y: 196 }), zoom: 1.22,
  Fundo: ({ f }) => <g><rect x={-300} y={-200} width={1900} height={800} fill="#4a1238" />{Array.from({ length: 9 }, (_, k) => <g key={k} opacity={0.75}><Coluna x={k * 170 - 20} y={340} h={330} w={54} cor="#8c4a72" /></g>)}<polygon points="560,-60 980,-60 1180,420 360,420" fill="#fbcfe8" opacity={0.1 + 0.02 * Math.sin(f / 20)} /></g>,
  Mundo: (p) => {
    const { f, m, e, g, bruto } = p, neg = g ? meta(g, "acessos_negados") : null, s = obj(obj(bruto).saude), okN = num(s.ok_24h), ev = e && e.desfecho !== "ronda", peso = ev ? m.mal : 0, base = neg === null ? 0 : neg > 10 ? 6 : -6, ang = base + peso * 11 + Math.sin(f / 22) * 1.4 - (ev && m.b > 0 ? Math.sin(m.b / 3) * 7 * Math.exp(-m.b / 18) : 0), r = (ang * Math.PI) / 180, C: Pt = { x: 770, y: 112 }, R = 190;
    const prato = (d: number) => ({ x: C.x + Math.cos(r) * R * d, y: C.y + Math.sin(r) * R * d + 96 }), E = prato(-1), D = prato(1), q = m.ok ? m.pos : 0, n = Math.min(14, Math.max(neg ? 4 : 0, Math.round(v0(neg, 0) / 9)));
    return (
      <g>
        <rect x={-100} y={CHAO - 8} width={1600} height={200} fill="#d9b8c9" {...L} />{Array.from({ length: 18 }, (_, k) => <line key={k} x1={k * 84} y1={CHAO - 6} x2={k * 84 + (k - 9) * 14} y2={CHAO + 60} stroke="#a8788f" strokeWidth={3} />)}
        <g {...L}><path d={`M710,${CHAO} h120 l-16,-22 h-88 Z`} fill={OURO} /><rect x={761} y={100} width={18} height={182} fill={OURO} /><line x1={C.x - Math.cos(r) * R} y1={C.y - Math.sin(r) * R} x2={C.x + Math.cos(r) * R} y2={C.y + Math.sin(r) * R} stroke={LINHA} strokeWidth={17} strokeLinecap="round" /><line x1={C.x - Math.cos(r) * R} y1={C.y - Math.sin(r) * R} x2={C.x + Math.cos(r) * R} y2={C.y + Math.sin(r) * R} stroke={OURO} strokeWidth={10} strokeLinecap="round" /><circle cx={C.x} cy={C.y} r={17} fill="#be185d" /></g>
        {[E, D].map((P, k) => <g key={k} {...L} strokeWidth={3}><path d={`M${P.x},${P.y - 96} L${P.x - 62},${P.y} M${P.x},${P.y - 96} L${P.x + 62},${P.y}`} fill="none" stroke="#7a5a12" /><path d={`M${P.x - 76},${P.y} H${P.x + 76} Q${P.x + 50},${P.y + 34} ${P.x},${P.y + 34} Q${P.x - 50},${P.y + 34} ${P.x - 76},${P.y} Z`} fill={OURO} /></g>)}
        {/* aceitos: louros; negados: máscaras empilhadas */}
        {Array.from({ length: 6 }, (_, k) => <g key={k} transform={`translate(${E.x - 45 + (k % 4) * 30} ${E.y - 12 - Math.floor(k / 4) * 24})`}><circle r={11} fill="#22c55e" {...L} strokeWidth={2.6} /><path d="M-5,0 l4,4 l6,-8" stroke="#fff" strokeWidth={3} fill="none" /></g>)}
        {Array.from({ length: n }, (_, k) => { const lin = Math.floor(k / 5), novo = ev && k >= n - 5, cai = novo ? 1 - m.ve : 0, fx = q * (60 + semente(k) * 260) * (k % 2 ? 1 : -0.6); return <g key={k} opacity={1 - q}><Mascara x={D.x - 52 + (k % 5) * 26 + (lin % 2) * 8 + fx} y={D.y - 14 - lin * 25 - cai * (240 + k * 20) - q * 140} giro={(semente(k) - 0.5) * 40 + q * 360} cor={["#e11d48", "#9f1239", "#be185d"][k % 3]} /></g>; })}
        <Rotulo x={E.x} y={E.y + 52} texto={okN === null ? "aceitos" : `${okN.toLocaleString("pt-BR")} aceitos`} tam={13} cor="#15803d" />{neg !== null ? <Rotulo x={D.x} y={Math.min(286, D.y + 52)} texto={`${Math.round(neg)} negados em 24 h`} tam={13} cor="#b91c1c" /> : null}
        {p.m.varre > 0 ? <circle cx={entre(E.x, D.x, p.m.varre)} cy={186} r={46} fill="none" stroke="#fff" strokeWidth={5} opacity={0.7} /> : null}
      </g>
    );
  },
};

export const OFICIOS_A: Record<string, Oficio> = { hermes, hestia, egide, nemesis };
export { SEV, apps6, daApp, ilumina, lado, sevDe, v0, CHAO, arr, str };
