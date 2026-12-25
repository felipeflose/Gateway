// A página do Zeus: a cena do Olimpo, a pergunta sobre o código, o lance esperado, as decisões e as medidas.
import React from "react";
import { createRoot } from "react-dom/client";
import { Player, type PlayerRef } from "@remotion/player";
import { duracao, H, INTRO, Olimpo, W, type Dados, type Lance, type Peca } from "./Olimpo";

type Api = (p: string, o?: RequestInit) => Promise<any>;
type Item = { nome: string; valor: number | string; unidade: string; explica: string };
type Pag = { agora: number; total_metricas: number; metricas: { grupo: string; icone: string; itens: Item[] }[]; decisoes: { ts: number; agente: string; quem: string; aprova: boolean; pergunta: string; porque: string }[]; tabuleiro: { casas: string[]; pecas: Peca[]; lances: Lance[] }; liberacoes: { agente: string; resta_s: number }[] };
type Resp = { ok: boolean; resposta: string; fontes: { arquivo: string; linha: number; funcao: string; ifs: { linha: number; se: string }[] }[] };

const CSS = `
.zs{--z-ouro:#c8961e;display:flex;flex-direction:column;gap:14px}
.zs-palco{border-radius:16px;overflow:hidden;border:2px solid var(--z-ouro);background:#140f26;box-shadow:0 14px 44px rgba(40,20,90,.35)}
.zs h3{margin:0 0 10px}
.zs-topo{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px}
.zs-big{background:linear-gradient(150deg,#1d1740,#3a2a7c);color:#f6efe0;border-radius:14px;padding:14px;border:1px solid var(--z-ouro)}
.zs-big b{display:block;font-size:32px;color:#ffd96b;line-height:1.15}.zs-big span{font-size:12px;opacity:.85}
.zs-grupos{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:12px}
.zs-med{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.zs-med div{border:1px solid var(--line);border-radius:10px;padding:8px;min-width:0}.zs-med b{display:block;font-size:19px}.zs-med span{font-size:11px;color:var(--muted)}
.zs-ask{display:flex;gap:8px}.zs-ask input{flex:1;padding:12px 14px;border-radius:10px;border:2px solid var(--z-ouro);background:var(--card);color:var(--fg);font-size:15px}
.zs pre{white-space:pre-wrap;font:12.5px/1.5 ui-monospace,Menlo,monospace;margin:8px 0 0}
.zs details{font-size:12px;margin-top:4px}.zs code{font-size:11.5px}
.zs-cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(440px,1fr));gap:12px}
.zs-rol{max-height:330px;overflow:auto}
`;
const hora = (ts: number) => new Date(ts * 1000).toLocaleTimeString("pt-BR");
const tempo = (s: number | null) => s == null ? "–" : s < 90 ? `${s}s` : s < 5400 ? `${Math.round(s / 60)} min` : `${Math.round(s / 3600)} h`;
const achar = (p: Pag, nome: string) => p.metricas.flatMap((g) => g.itens).find((i) => i.nome === nome)?.valor ?? 0;

const Perguntar: React.FC<{ api: Api }> = ({ api }) => {
  const [q, setQ] = React.useState(""), [r, setR] = React.useState<Resp | null>(null), [indo, setIndo] = React.useState(false);
  const vai = async () => {
    if (!q.trim() || indo) return;
    setIndo(true); setR(null);
    try { setR(await api("/v1/zeus/codigo", { method: "POST", body: JSON.stringify({ pergunta: q }) })); }
    catch (e) { setR({ ok: false, resposta: (e as Error).message, fontes: [] }); }
    setIndo(false);
  };
  return (
    <div className="card">
      <h3>🔮 Pergunte ao Zeus sobre o código</h3>
      <div className="zs-ask">
        <input value={q} placeholder="ex.: quando o Zeus nega um pedido? o que acontece se a fila cair?" onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === "Enter" && vai()} />
        <button className="primary" onClick={vai} disabled={indo}>{indo ? "Lendo o código…" : "Perguntar"}</button>
      </div>
      {r ? <>
        <pre>{r.resposta}</pre>
        {r.fontes.map((f) => <details key={f.arquivo + f.linha}><summary><code>{f.arquivo}:{f.linha}</code> — {f.funcao} ({f.ifs.length} if)</summary>{f.ifs.map((i) => <div key={i.linha}><code>{i.linha}: if {i.se}</code></div>)}</details>)}
      </> : null}
    </div>
  );
};

const Pagina: React.FC<{ api: Api; quadro?: number }> = ({ api, quadro }) => {
  const [p, setP] = React.useState<Pag | null>(null), [erro, setErro] = React.useState("");
  const [vel, setVel] = React.useState(1), [cena, setCena] = React.useState<Dados | null>(null);
  const player = React.useRef<PlayerRef>(null), assinatura = React.useRef("");
  React.useEffect(() => {
    let vivo = true;
    const ler = async () => {
      if (document.hidden) return;
      try {
        const d: Pag = await api("/v1/zeus/pagina");
        if (!vivo) return;
        setP(d); setErro("");
        const nova: Dados = { ...d.tabuleiro, sim: Number(achar(d, "Autorizados")), nao: Number(achar(d, "Negados")), skill: Number(achar(d, "Pela skill")) };
        const marca = JSON.stringify([nova.pecas.map((x) => [x.id, x.casa, x.falhou, x.atrasada]), nova.lances.filter((l) => l.peca).map((l) => l.ts)]);
        // a cena só recomeça quando uma peça muda: ordens novas do Zeus entram na próxima volta
        if (marca !== assinatura.current) { assinatura.current = marca; setCena(nova); player.current?.seekTo(quadro ?? INTRO); }
      } catch (e) { if (vivo) setErro((e as Error).message); }
    };
    ler();
    const id = window.setInterval(ler, 6000);
    return () => { vivo = false; window.clearInterval(id); };
  }, [api]);

  if (!p || !cena) return <p className="muted">{erro || "Subindo o Olimpo…"}</p>;
  const topo: [string, string | number, string][] = [
    ["Pedidos julgados hoje", achar(p, "Pedidos julgados"), "tudo que perguntou a ele"],
    ["Aprovação", `${achar(p, "Aprovação")}%`, `${achar(p, "Negados")} negados`],
    ["Sem gastar IA", `${achar(p, "Sem gastar IA")}%`, "resposta pronta"],
    ["Ifs que ele conhece", achar(p, "Ifs"), `${achar(p, "Linhas")} linhas lidas`],
    ["Peças atrasadas", cena.pecas.filter((x) => x.atrasada).length, `de ${cena.pecas.length} no tabuleiro`],
  ];
  return (
    <div className="zs">
      <style>{CSS}</style>
      <div className="zs-palco">
        <Player ref={player} component={Olimpo as any} inputProps={cena as any} durationInFrames={duracao(cena)} compositionWidth={W} compositionHeight={H} fps={30} playbackRate={vel} initialFrame={quadro ?? INTRO} autoPlay={quadro == null} loop controls style={{ width: "100%" }} acknowledgeRemotionLicense />
      </div>
      <div className="muted small">Cada peça é um card e anda pelos passos registrados. Seta amarela: o lance esperado. Vermelha: atrasado. Peça deitada: caiu. Torre Gateway · cavalo Investigador · bispo Falador · rainha: chegou à prod. Velocidade: {[0.5, 1, 2, 4].map((x) => <button key={x} className={"small" + (vel === x ? " primary" : "")} onClick={() => setVel(x)}>{x}×</button>)}{erro ? ` · sem atualizar: ${erro}` : ""}</div>
      <div className="zs-topo">{topo.map(([n, v, e]) => <div className="zs-big" key={n}><span>{n}</span><b>{v}</b><span>{e}</span></div>)}</div>
      <Perguntar api={api} />
      <div className="zs-cols">
        <div className="card">
          <h3>♟️ O lance esperado</h3>
          <div className="tbl zs-rol"><table><tbody>
            <tr><th>Peça</th><th>App</th><th>Está em</th><th>Espera-se</th><th>Parada há</th><th>De costume</th></tr>
            {cena.pecas.map((x) => <tr key={x.id}><td><b>{x.id}</b></td><td>{x.app}</td><td>{cena.casas[x.casa]}{x.falhou ? " (caiu)" : ""}</td><td>{x.proxima == null ? "–" : cena.casas[x.proxima]}</td><td style={{ color: x.atrasada ? "var(--bad)" : undefined }}>{tempo(x.parado_s)}</td><td>{tempo(x.esperado_s)}</td></tr>)}
          </tbody></table></div>
        </div>
        <div className="card" style={{ gridColumn: "1 / -1" }}>
          <h3>⚡ O que ele decidiu {p.liberacoes.map((l) => <span className="chip" key={l.agente}>{l.agente} liberado · {tempo(l.resta_s)}</span>)}</h3>
          <div className="tbl zs-rol"><table><tbody>
            <tr><th>Hora</th><th>Quem pediu</th><th>O que pediu</th><th>Ordem</th><th>Justificativa</th></tr>
            {p.decisoes.map((x, i) => <tr key={i}><td>{hora(x.ts)}</td><td>{x.agente}</td><td>{x.pergunta || "–"}</td><td style={{ color: x.aprova ? "var(--ok)" : "var(--bad)" }}>{x.aprova ? "autorizado" : "negado"}</td><td>{x.porque}<div className="muted small">{x.quem}</div></td></tr>)}
          </tbody></table></div>
        </div>
      </div>
      <h3 style={{ margin: "4px 0 0" }}>📏 {p.total_metricas} medidas</h3>
      <div className="zs-grupos">{p.metricas.map((g) => <div className="card" key={g.grupo}><h3>{g.icone} {g.grupo}</h3><div className="zs-med">{g.itens.map((i) => <div key={i.nome} title={i.explica}><span>{i.nome}</span><b>{i.valor}{i.unidade ? <span> {i.unidade}</span> : null}</b></div>)}</div></div>)}</div>
    </div>
  );
};

(window as any).ZeusPagina = {
  mount(el: HTMLElement, o: { api: Api; quadro?: number }) {      // quadro: parar num ponto, para fotografar
    const raiz = createRoot(el);
    raiz.render(<Pagina api={o.api} quadro={o.quadro} />);
    return () => raiz.unmount();
  },
};
