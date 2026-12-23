import React, { useEffect, useMemo, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { Player, type PlayerRef } from "@remotion/player";
import { ENTRAR_MS, ESTILOS, FilaAoVivo, H, MAX_FILA, NINAR_NOME, W, gerundio, ninarDe, verbo, type Cartao, type Paraquedas, type PropsFila } from "./FilaAoVivo";
import { VISITA_MS, agenteDe, armasDaArena, type ArmaReal } from "./agentes";

// Widget do painel: busca o estado da fila no Gateway, transforma mudanças em "momentos" (ms) e entrega ao Player.
type Api = (path: string) => Promise<any>;
type Tarefa = { task_id: string; app: string; model: string; acao?: string; title?: string; priority: number; duration_s?: number; category?: string; caller?: string; zeus?: { antes?: number; depois?: number; motivo?: string } };
type Ev = { id: number; ts: number; app?: string; action: string; target?: string; kind?: string; ref?: string; latency_ms?: number };

// o Zeus dá a prioridade (gateway/zeus.py): quando ele adiantou a tarefa, a fila mostra o raio e o motivo
const zeusDe = (t: { zeus?: { antes?: number; depois?: number; motivo?: string } }) =>
  t.zeus && (t.zeus.depois ?? 9) < (t.zeus.antes ?? 0) ? `P${t.zeus.antes}→P${t.zeus.depois}, ${t.zeus.motivo}` : undefined;
const titulo = (t?: string, m?: string) => {
  let s = String(t || "").replace(/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\u{FE0F}\u{200D}]/gu, "").trim().replace(/^\[[^\]]*\]\s*/, "").replace(/\s+-\s+Tentativa\s+\d+$/i, "");
  if (m) s = s.replace(`(${m})`, "");
  s = s.replace(/\s{2,}/g, " ").trim();
  return s.length > 60 ? s.slice(0, 58) + "…" : s;
};
const acaoDoKind = (k?: string) => (k || "").split(":")[1] || "pensar";
const fala = (e: Ev, quem?: string) => {
  const a = quem || (e.app === "admin" ? "o Gateway" : e.app) || "alguém", t = e.target || "", v = verbo(acaoDoKind(e.kind)), s = e.latency_ms ? ` em ${(e.latency_ms / 1000).toFixed(1)}s` : "";
  return ({
    queued: `${a} entrou na fila com ${t} para ${v}`, executed: `${a} terminou de ${v} com ${t}${s}`, failed: `${a} falhou ao ${v} com ${t}`,
    denied_heavy_model: `${t} é grande demais para o Mac: barrado`, cancelled: `tarefa de ${a} cancelada`, paused: "fila pausada", resumed: "fila liberada",
    control_evict: `${a} pediu para esvaziar a máquina`, control_pause: `${a} mandou fechar a cancela`, control_resume: `${a} mandou abrir a cancela`,
  } as Record<string, string>)[e.action] ?? `${e.action.replace(/_/g, " ")} ${t}`;
};

const Widget: React.FC<{ api: Api; estiloInicial: string; onEstilo: (e: string) => void }> = ({ api, estiloInicial, onEstilo }) => {
  const t0 = useRef(Date.now()).current;
  const [estilo, setEstilo] = useState(estiloInicial);
  const st = useRef({
    cartoes: new Map<string, Cartao>(), lastEv: 0, feed: [] as string[], ativo: null as string | null,
    placa: "LIVRE" as PropsFila["placa"], tPlaca: Date.now(), aberta: false, tCancela: Date.now(),
    frase: "Abrindo a cancela…", tFrase: Date.now(), falaAte: 0, pose: "normal" as PropsFila["pose"], tPose: Date.now(),
    seg: { base: 0, desde: Date.now(), on: false }, modelo: "livre",
    vivo: undefined as undefined | { task_id: string; tail: string; chars: number; prevChars: number; t: number; entradas?: string[] },
    pqs: new Map<string, Paraquedas>(), mais: 0, armas: {} as Record<string, ArmaReal>, donos: new Map<string, string>(),
  });
  const [, render] = useState(0);
  // Economia: o Player só roda com a aba visível, o widget na tela e algo acontecendo (parado → congela no último quadro).
  const player = useRef<PlayerRef>(null), caixa = useRef<HTMLDivElement>(null);
  const vis = useRef({ naTela: true, mudou: Date.now() });
  const ajustar = () => {
    const p = player.current; if (!p) return;
    const s = st.current, quieto = !s.seg.on && s.cartoes.size === 0 && !s.pqs.size && Date.now() - vis.current.mudou > 8000;
    const rodar = !document.hidden && vis.current.naTela && location.hash.startsWith("#ai") && !quieto;
    if (rodar && !p.isPlaying()) p.play(); else if (!rodar && p.isPlaying()) p.pause();
  };
  useEffect(() => {
    const io = new IntersectionObserver(([e]) => { vis.current.naTela = e.isIntersecting; ajustar(); });
    if (caixa.current) io.observe(caixa.current);
    const f = () => ajustar();
    document.addEventListener("visibilitychange", f); window.addEventListener("hashchange", f);
    const id = setInterval(f, 1000);
    return () => { io.disconnect(); document.removeEventListener("visibilitychange", f); window.removeEventListener("hashchange", f); clearInterval(id); };
  }, []);

  useEffect(() => {
    let vivo = true;
    const dizer = (txt: string, segurar = 0) => {
      const s = st.current;
      if (Date.now() < s.falaAte && !segurar) return;
      if (txt !== s.frase) { s.frase = txt; s.tFrase = Date.now(); }
      if (segurar) s.falaAte = Date.now() + segurar;
    };
    const pose = (p: PropsFila["pose"]) => { const s = st.current; if (s.pose !== p) { s.pose = p; s.tPose = Date.now(); } };
    const placa = (p: PropsFila["placa"]) => { const s = st.current; if (s.placa !== p) { s.placa = p; s.tPlaca = Date.now(); } };
    const passo = async () => {
      try {
        const [stt, au] = await Promise.all([api("/v1/ai/status"), api("/v1/audit?module=ai&limit=15")]);
        const s = st.current, agora = Date.now();
        const q: Tarefa[] = stt.queue || [], act: Tarefa | null = stt.active || null;
        // quem é o dono de cada tarefa (a auditoria só diz a app; a fila diz o agente)
        for (const t of [...q, ...(act ? [act] : [])]) s.donos.set(t.task_id, agenteDe(t).nome);
        while (s.donos.size > 300) s.donos.delete(s.donos.keys().next().value!);
        const dizEv = (e: Ev) => fala(e, e.ref ? s.donos.get(e.ref) : undefined);
        // eventos
        const evs: Ev[] = (au.events || []).slice().reverse().filter((e: Ev) => e.id > s.lastEv);
        const primeira = s.lastEv === 0, resultado: Record<string, string> = {};
        for (const e of evs) { s.lastEv = Math.max(s.lastEv, e.id); s.feed.unshift(`${new Date(e.ts * 1000).toLocaleTimeString("pt-BR")}  ${dizEv(e)}`); if (e.ref) resultado[e.ref] = e.action; }
        s.feed = s.feed.slice(0, 3);
        // um boneco por AGENTE na fila: tarefas do mesmo agente viram um só, com "×N"; a arma é a da próxima tarefa dele
        // (pedido do Felipe, 17/12/2026; antes era um boneco por modelo)
        const naEspera = new Set([...s.cartoes.values()].filter((c) => c.fase === "fila").map((c) => c.agente));
        const grupos: (Tarefa & { n: number; apps: Set<string>; ag: ReturnType<typeof agenteDe> })[] = [];
        for (const t of q) {
          const ag = agenteDe(t), g = grupos.find((x) => x.ag.id === ag.id);
          if (!g) grupos.push({ ...t, task_id: `a:${ag.id}`, n: 1, apps: new Set([t.app]), ag });
          else { g.n++; g.priority = Math.min(g.priority, t.priority); g.apps.add(t.app); }
        }
        for (const g of grupos) if (g.apps.size > 1) g.app = `${g.app} +${g.apps.size - 1}`;
        const vivos = new Set(grupos.map((t) => t.task_id)); if (act) vivos.add(act.task_id);
        // quem saiu
        for (const [id, c] of s.cartoes) {
          if (vivos.has(id) || c.fase === "saida" || c.fase === "cai") continue;
          if (c.fase === "maquina") {
            // terminou de verdade, mas na cena ele ainda pode estar passando pelo Cérbero: primeiro entra na oficina,
            // trabalha um pouco lá dentro, e só depois sai pela porta da direita (tarefa de embedding acaba em < 1 s)
            if (c.pend === undefined) c.pend = resultado[id] !== "failed";
            if (agora - c.tMov < ENTRAR_MS) continue;
            c.fase = "saida"; c.tFase = agora; c.tMov = agora; c.ok = c.pend;
            if (c.ok) { pose("feliz"); dizer(`${c.nome} terminou de ${verbo(c.acao)} com ${c.model}. Próximo!`, 3500); }
            else { pose("susto"); dizer(`${c.nome} falhou ao ${verbo(c.acao)} com ${c.model}`, 3500); }
          } else if (act && c.agente === agenteDe(act).id) s.cartoes.delete(id);   // foi ele que entrou na máquina
          else { c.fase = "cai"; c.tFase = agora; }
        }
        for (const [id, c] of s.cartoes) if ((c.fase === "saida" || c.fase === "cai") && agora - c.tFase > 2600) s.cartoes.delete(id);
        // fila (a próxima encostada na cancela)
        const velhos = new Map<string, number>(); for (const c of s.cartoes.values()) if (c.fase === "fila") velhos.set(c.id, c.slot);
        grupos.slice(0, MAX_FILA).forEach((t, i) => {
          let c = s.cartoes.get(t.task_id);
          if (c) { c.n = t.n; c.app = t.app; c.prio = t.priority; c.model = t.model; c.acao = t.acao || "pensar"; c.titulo = titulo(t.title, t.model); }
          if (!c) {
            c = { id: t.task_id, agente: t.ag.id, nome: t.ag.nome, app: t.app, model: t.model, acao: t.acao || "pensar", titulo: titulo(t.title, t.model), prio: t.priority, zeus: zeusDe(t), fase: "fila", slot: i, deSlot: -1, tMov: agora, tEntra: agora, tFase: agora, n: t.n };
            if ([...velhos.values()].some((j) => j >= i) && !primeira) { c.vip = agora; if (c.zeus) dizer(`⚡ Zeus põe ${c.nome} na frente`, 2600); }
            if (!primeira && t.ag.guardiao && t.ag.id !== "prometeu") { c.tForja = agora; delete c.vip; dizer(`Prometeu entrega ${t.model} para ${t.ag.nome}`, 2200); }
            s.cartoes.set(t.task_id, c);
          } else if (c.slot !== i) { if (!primeira && i < c.slot && [...velhos.entries()].some(([o, j]) => o !== c!.id && j < c!.slot && j >= i)) c.vip = agora; c.deSlot = c.slot; c.slot = i; c.tMov = agora; }
        });
        for (const t of grupos.slice(MAX_FILA)) s.cartoes.delete(t.task_id);
        s.mais = grupos.slice(MAX_FILA).reduce((a, t) => a + t.n, 0);
        // a ativa atravessa a cancela
        if (act) {
          let c = s.cartoes.get(act.task_id), novato = false;
          if (!c) { const ag = agenteDe(act); novato = !primeira && ag.guardiao && ag.id !== "prometeu" && !naEspera.has(ag.id); c = { id: act.task_id, agente: ag.id, nome: ag.nome, app: act.app, model: act.model, acao: act.acao || "pensar", titulo: titulo(act.title, act.model), prio: act.priority, zeus: zeusDe(act), fase: "fila", slot: 0, deSlot: 0, tMov: agora, tEntra: agora - 2000, tFase: agora }; s.cartoes.set(act.task_id, c); }
          if (c.fase !== "maquina") {
            // fila vazia: ele nem esperou, mas passou no Prometeu; mostra a entrega da arma antes do Cérbero
            const atraso = novato ? VISITA_MS : 0;
            if (novato) c.tForja = agora;
            c.fase = "maquina"; c.tMov = agora + atraso; c.tFase = agora + atraso;
            const cc = c;
            // a cancela só abre com o Cérbero já dormindo, e fecha depois que ele passou (PASSE em FilaAoVivo: ~1,1 s a ~2,8 s)
            setTimeout(() => { st.current.aberta = true; st.current.tCancela = Date.now(); render((n) => n + 1); }, atraso + 1150);
            setTimeout(() => { st.current.aberta = false; st.current.tCancela = Date.now(); render((n) => n + 1); }, atraso + 2800);
            placa("SIGA");
            if (novato) dizer(`Prometeu entrega ${act.model} para ${c.nome}`, atraso);
            const passa = () => { dizer(`${cc.nome} ${NINAR_NOME[ninarDe(cc.agente)]} e passa na ponta dos pés`, 2800); render((n) => n + 1); };
            if (atraso) setTimeout(passa, atraso); else passa();
            const tit = titulo(act.title, act.model);
            // depois de passar pelo Cérbero, diz QUAL é a tarefa (se ela ainda não acabou)
            if (tit) setTimeout(() => { if (cc.pend !== undefined) return; dizer(`${cc.nome} vai ${verbo(cc.acao)} com ${act.model}: ${tit}`, 4000); render((n) => n + 1); }, atraso + 2900);
          }
          s.seg = { base: act.duration_s || 0, desde: agora, on: true }; s.modelo = act.model;
        } else { s.seg = { base: 0, desde: agora, on: false }; s.modelo = stt.ollama_online ? "livre" : "fora do ar"; }
        // download de modelo: cai de paraquedas até a fila
        // (todos os downloads ao mesmo tempo, não só o último: baixando_todos; baixando fica para Gateway antigo)
        const bxs: any[] = (stt.baixando_todos ?? (stt.baixando ? [stt.baixando] : [])).filter((b: any) => b && b.model);
        for (const bx of bxs) {
          const p = s.pqs.get(bx.model);
          if (!p || p.fim) { s.pqs.set(bx.model, { model: bx.model, pct: bx.pct || 0, gb: bx.gb, t: agora }); pose("susto"); }
          else { p.pct = bx.pct || 0; p.gb = bx.gb; }
        }
        const descendo = new Set(bxs.map((b) => b.model));
        for (const [m, p] of s.pqs) {
          if (!descendo.has(m) && !p.fim) { p.pct = 100; p.fim = agora; pose("feliz"); dizer(`Arma nova na forja do Prometeu: ${m}`, 3500); }
          else if (p.fim && agora - p.fim > 3200) s.pqs.delete(m);
        }
        if (bxs.length === 1) dizer(`${bxs[0].model} vem de paraquedas: ${Math.floor(bxs[0].pct || 0)}%${bxs[0].gb ? ` de ${Number(bxs[0].gb).toFixed(1)} GB` : ""}`, 2100);
        else if (bxs.length > 1) dizer(`${bxs.length} armas vêm de paraquedas: ${bxs.map((b) => b.model).join(", ")}`, 2100);   // o % fica na vela de cada um
        // placa, pose e fala de estado
        const pare = stt.paused || stt.vram_frozen || !stt.ollama_online;
        if (pare) placa("PARE"); else if (!s.aberta) placa(act ? "AGUARDE" : q.length ? "SIGA" : "LIVRE");
        if (agora - s.tPose > 1800 || !["feliz", "susto"].includes(s.pose)) pose(pare ? "normal" : act ? "oculos" : q.length ? "normal" : "dormindo");
        if (stt.paused) dizer("Fila pausada. A cancela fica fechada até mandarem seguir");
        else if (stt.vram_frozen) dizer("VRAM congelada. Ninguém passa");
        else if (!stt.ollama_online) dizer("A máquina não responde. Cancela fechada");
        else if (evs.length && !primeira && !act) dizer(dizEv(evs[evs.length - 1]));
        else if (act) { const c = s.cartoes.get(act.task_id)!; dizer(`${c.nome} está ${gerundio(c.acao)} com ${act.model}: ${c.titulo || act.category}`); }
        else if (!q.length) dizer("Ninguém na fila. Cochilando na cancela");
        else dizer(`${agenteDe(q[0]).nome} é o próximo: vai ${verbo(q[0].acao || "pensar")} com ${q[0].model}`);
        if (vivo) render((n) => n + 1);
      } catch { /* painel mostra erros nas outras partes */ }
    };
    // o que o modelo está gerando agora (só memória no Gateway; só admin)
    const lerVivo = async () => {
      const s = st.current;
      if (!s.seg.on || document.hidden) return;
      try {
        const r = await api("/v1/ai/ao-vivo"); const av = r && r.ao_vivo;
        if (!av) return;
        const mesma = s.vivo && s.vivo.task_id === av.task_id;
        const chars = av.chars || 0;
        if (!mesma || chars !== s.vivo!.chars || (av.entradas && !s.vivo!.entradas)) {
          s.vivo = { task_id: av.task_id, tail: av.tail || "", chars, prevChars: mesma ? s.vivo!.chars : Math.max(0, chars - 40), t: Date.now(), entradas: av.entradas };
          if (vivo) render((n) => n + 1);
        }
      } catch { /* sem permissão ou fora do ar: a cena segue sem o texto real */ }
    };
    // que arma é cada modelo (placar da arena); sem ela a cena segue com a espada padrão
    const lerArmas = async () => { try { const m = armasDaArena(await api("/v1/prometeu/arena")); if (Object.keys(m).length && vivo) { st.current.armas = m; render((n) => n + 1); } } catch { /* sem placar */ } };
    lerArmas();
    const ida = setInterval(() => { if (!document.hidden && location.hash.startsWith("#ai")) lerArmas(); }, 300000);
    passo();
    const id = setInterval(() => { if (!document.hidden && location.hash.startsWith("#ai")) passo(); }, 2000);
    const idv = setInterval(lerVivo, 800);
    return () => { vivo = false; clearInterval(id); clearInterval(idv); clearInterval(ida); };
  }, [api]);

  const s = st.current;
  const props: PropsFila = useMemo(() => (vis.current.mudou = Date.now(), {
    t0, estilo, cartoes: [...s.cartoes.values()].map((c) => ({ ...c })), placa: s.placa, tPlaca: s.tPlaca, cancelaAberta: s.aberta, tCancela: s.tCancela,
    frase: s.frase, tFrase: s.tFrase, feed: [...s.feed], pose: s.pose, tPose: s.tPose, segundos: { ...s.seg }, maquinaModelo: s.modelo, vivo: s.vivo ? { ...s.vivo } : undefined,
    paraquedas: [...s.pqs.values()].map((p) => ({ ...p })), mais: s.mais, armas: s.armas,
  }), [s.armas, [...s.pqs.values()].map((p) => `${p.model}${p.pct}${p.fim}`).join(), s.mais, s.vivo?.t, estilo, s.tFrase, s.tPlaca, s.tCancela, s.tPose, s.feed[0], s.modelo, s.seg.on, s.seg.desde, s.aberta, [...s.cartoes.values()].map((c) => `${c.id}${c.fase}${c.slot}${c.tMov}${c.n}${c.app}${c.model}${c.prio}`).join()]);

  return (
    <div>
      <div style={{ display: "flex", gap: 8, alignItems: "center", margin: "0 0 8px", flexWrap: "wrap" }}>
        <span style={{ fontSize: 12, color: "var(--muted)" }}>Estilo da animação</span>
        <select value={estilo} onChange={(e) => { setEstilo(e.target.value); onEstilo(e.target.value); }} style={{ font: "inherit", padding: "4px 8px", borderRadius: 8 }}>
          {Object.entries(ESTILOS).map(([id, e]) => <option key={id} value={id}>{e.nome}</option>)}
        </select>
      </div>
      <div ref={caixa} style={{ borderRadius: 14, overflow: "hidden", border: "1px solid var(--line)", aspectRatio: `${W} / ${H}`, background: "#000" }}>
        <Player ref={player} component={FilaAoVivo as any} inputProps={props} durationInFrames={30 * 60 * 60 * 6} fps={30} compositionWidth={W} compositionHeight={H}
          style={{ width: "100%", height: "100%" }} autoPlay loop controls={false} clickToPlay={false} doubleClickToFullscreen={false} spaceKeyToPlayOrPause={false} />
      </div>
    </div>
  );
};

export const mount = (el: HTMLElement, opts: { api: Api; estilo?: string }) => {
  let estilo = opts.estilo || "recorte-papel";
  try { estilo = localStorage.getItem("gw_fila_estilo") || estilo; } catch { /* sem storage */ }
  const root = createRoot(el);
  root.render(<Widget api={opts.api} estiloInicial={estilo} onEstilo={(e) => { try { localStorage.setItem("gw_fila_estilo", e); } catch { /* ok */ } }} />);
  return () => root.unmount();
};
