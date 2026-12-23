# Esteira ao Vivo v2 — a animação da esteira com a qualidade da Fila ao Vivo (10/12/2026)

Felipe (10/12): "a animação feita está muito ruim!! olha a animação da fila de IA e tenta fazer pelo menos igual na
questão da qualidade". A Fila ao Vivo (`painel-anim/`) é uma cena Remotion desenhada com os Pincéis da skill
video-design-estilos e com bonecos de verdade (`AvatarModelo`). A esteira v2 usa as MESMAS peças, numa cena nova em
`painel-anim/src/esteira/`. Cada peça é um arquivo pequeno, SVG puro e função do frame `f` (sem hook do Remotion), para o
teste rodar em Node. Molde de cada tarefa: `docs/sdlc/SKILL_CODER.md`. **Sem código pronto nesta spec.**

Cena de 1280 × 620, chão em `y = 498`. Cinco casinhas da esquerda para a direita: Jira (x 150), Coder (430),
Testes (700), Tech lead (960), Pronto (1180). O cartão do Jira anda de casinha em casinha.

## Rodada 2 — chegar na qualidade da Fila (10/12/2026)

O frame da rodada 1 ficou com casinhas iguais e janelas vazias, céu vazio, sem legenda e as duas últimas casas
encostando. A Fila ganha pelo que acontece DENTRO da casa e pela legenda. Nesta rodada: janela grande com uma cena
dentro de cada casa, esteira de verdade com rolos, nuvens, legenda que se digita, a casa ativa cresce.

## Tarefas

### T1 — lógica da cena em `src/esteira/logica.ts`
**Nível:** junior
**Arquivos:** src/esteira/logica.ts (novo)
**Aceite:** `bash src/esteira/testar.sh src/esteira/testes/logica.test.tsx`

**O QUE:** funções puras que dizem onde o cartão está e o clima da cena.
**ASSINATURA:**
- `export const ETAPAS = ["card", "coder", "testes", "tech_lead", "pronto"] as const`
- `export const XS = [150, 430, 700, 960, 1180]`
- `export function indice(etapa: string): number`
- `export function posCartao(de: number, ate: number, t: number): { x: number; y: number }`
- `export function estadoDaNota(nota: number | null): "feliz" | "trabalhando" | "susto"`
- `export function ceuDaNota(nota: number | null): number`
**EXEMPLOS:**
- `indice("coder")` → `1`; `indice("pronto")` → `4`; `indice("falhou")` → `2`; `indice("qualquer")` → `0`
- `posCartao(0, 1, 0)` → `{ x: 150, y: 470 }`; `posCartao(0, 1, 20)` → `{ x: 430, y: 470 }`; `posCartao(0, 1, 99)` → `{ x: 430, y: 470 }`
- `posCartao(0, 1, 10)` → `{ x: 150 + 280 * (1 - 0.5 ** 3), y: 410 }`
- `estadoDaNota(null)` → `"trabalhando"`; `estadoDaNota(8)` → `"feliz"`; `estadoDaNota(5)` → `"trabalhando"`; `estadoDaNota(3.9)` → `"susto"`
- `ceuDaNota(null)` → `0.5`; `ceuDaNota(10)` → `0`; `ceuDaNota(0)` → `1`; `ceuDaNota(7)` → `0.3`; `ceuDaNota(15)` → `0`
**CASOS-LIMITE:**
- `indice`: `"falhou"` → `2` (falhou nos testes); etapa que não está em `ETAPAS` → `0`.
- `estadoDaNota` e `ceuDaNota`: `null` primeiro (`"trabalhando"` e `0.5`).
**PASSOS:**
1. `indice`: se `"falhou"`, devolva `2`; `const i = ETAPAS.indexOf(etapa as any)`; devolva `i < 0 ? 0 : i`.
2. `posCartao`: `const p = Math.min(1, Math.max(0, t / 20))`; `const e = 1 - Math.pow(1 - p, 3)`;
   `x = XS[de] + (XS[ate] - XS[de]) * e`; `y = 470 - Math.sin(p * Math.PI) * 60`, arredondado com
   `Math.round(y * 1000) / 1000` (para `sin(π)` virar 0); devolva `{ x, y }`.
3. `estadoDaNota`: `null` → `"trabalhando"`; `>= 8` → `"feliz"`; `< 4` → `"susto"`; senão `"trabalhando"`.
4. `ceuDaNota`: `null` → `0.5`; senão `Math.round(Math.min(1, Math.max(0, 1 - nota / 10)) * 100) / 100`.
**NÃO FAÇA:** nenhum import.

### T2 — a casinha de cada etapa em `src/esteira/Casinha.tsx`
**Nível:** pleno
**Arquivos:** src/esteira/Casinha.tsx (novo)
**Aceite:** `bash src/esteira/testar.sh src/esteira/testes/casinha.test.tsx`

**O QUE:** uma casinha ilustrada (parede, telhado, placa com o nome, porta, janela) no estilo da casa OLLAMA da Fila.
**ASSINATURA:** `export const Casinha: React.FC<{ x: number; nome: string; cor: string; ativa: boolean; f: number }>`
**EXEMPLOS:**
- `<Casinha x={430} nome="Coder" cor="#4a90c2" ativa={true} f={10} />` → um `<g transform="translate(430 498)">` com a
  parede `fill="#4a90c2"`, um telhado `<path>`, a placa com o texto `Coder` e uma `<circle class="lampada">`
- `ativa={false}` → igual, mas SEM a `class="lampada"`
**CASOS-LIMITE:** nenhum.
**PASSOS:** (tudo dentro do `<g transform={`translate(${x} 498)`}>`; o chão é y 0 e para cima é negativo)
1. Sombra: `<ellipse cx={0} cy={4} rx={112} ry={8} fill="#000" opacity={0.15} />`.
2. Parede: `<rect x={-95} y={-170} width={190} height={170} rx={6} fill={cor} stroke="#2b2b2b" strokeWidth={3} />`.
3. Tábuas: 5 linhas horizontais `<line x1={-95} x2={95} y1={-170 + 30 * k} y2={-170 + 30 * k} stroke="#000" opacity={0.08} />` para k de 1 a 5.
4. Telhado: `<path d="M -115 -165 L 0 -235 L 115 -165 Z" fill="#7a3b2e" stroke="#2b2b2b" strokeWidth={3} strokeLinejoin="round" />`.
5. Placa: `<rect x={-62} y={-222} width={124} height={30} rx={8} fill="#fffaf0" stroke="#2b2b2b" strokeWidth={2.5} />` e
   `<text x={0} y={-201} textAnchor="middle" fontFamily="Georgia, serif" fontSize={19} fill="#2b2b2b">{nome}</text>`.
6. Porta: `<rect x={-22} y={-62} width={44} height={62} rx={20} fill="#8a5a3b" stroke="#2b2b2b" strokeWidth={2.5} />` e a maçaneta `<circle cx={12} cy={-30} r={3} fill="#f2c14e" />`.
7. Janela: `<rect x={-70} y={-130} width={140} height={58} rx={6} fill="#fdf6e3" stroke="#2b2b2b" strokeWidth={2.5} />`.
8. Se `ativa`: `<circle className="lampada" cx={78} cy={-182} r={7} fill="#f2c14e" opacity={0.6 + 0.4 * Math.abs(Math.sin(f / 6))} />`.
**NÃO FAÇA:** não use `useCurrentFrame` nem nada do Remotion; só `import React from "react"`.

### T3 — o cartão do Jira em `src/esteira/CartaoJira.tsx`
**Nível:** junior
**Arquivos:** src/esteira/CartaoJira.tsx (novo)
**Aceite:** `bash src/esteira/testar.sh src/esteira/testes/cartao.test.tsx`

**O QUE:** o cartão do Jira que anda pela esteira: papel branco, faixa com a cor da app, a chave e o título.
**ASSINATURA:** `export const CartaoJira: React.FC<{ x: number; y: number; chave: string; titulo: string; cor: string; rot: number }>`
**EXEMPLOS:**
- `x={200} y={300} rot={4}` → `<g transform="translate(200 300) rotate(4)">`
- `titulo="média em calc.py com lista vazia"` → texto `média em calc.py c…` (18 letras + `…`)
- `titulo="curto"` → texto `curto`
**CASOS-LIMITE:** título com até 18 letras fica igual; com mais, as 18 primeiras + `…`.
**PASSOS:** (tudo dentro de `<g transform={`translate(${x} ${y}) rotate(${rot})`}>`)
1. Sombra: `<rect x={-58} y={-34} width={120} height={72} rx={8} fill="#000" opacity={0.18} />`.
2. Papel: `<rect x={-62} y={-38} width={120} height={72} rx={8} fill="#fffdf7" stroke="#2b2b2b" strokeWidth={2} />`.
3. Faixa: `<rect x={-62} y={-38} width={120} height={12} rx={4} fill={cor} />`.
4. Chave: `<text x={-52} y={-6} fontFamily="Georgia, serif" fontSize={15} fontWeight={700} fill="#2b2b2b">{chave}</text>`.
5. Título: `<text x={-52} y={16} fontFamily="Georgia, serif" fontSize={11} fill="#555">{curto}</text>`, com
   `curto = titulo.length > 18 ? titulo.slice(0, 18) + "…" : titulo`.
**NÃO FAÇA:** nada do Remotion; só `import React from "react"`.

### T4 — a bancada de testes em `src/esteira/Bancada.tsx`
**Nível:** pleno
**Arquivos:** src/esteira/Bancada.tsx (novo)
**Aceite:** `bash src/esteira/testar.sh src/esteira/testes/bancada.test.tsx`

**O QUE:** três tubos de ensaio na frente da casinha Testes; o líquido sobe e borbulha enquanto roda, fica verde (✓)
ou vermelho (✗) no fim.
**ASSINATURA:** `export const Bancada: React.FC<{ x: number; status: "rodando" | "ok" | "falha" | "parada"; f: number }>`
**EXEMPLOS:**
- `status="rodando"` → 3 elementos com `className="tubo"`, líquido `#4a90c2`, e o desenho muda com `f`
- `status="ok"` → líquido `#3aa76d` e uma placa com `✓`; `status="falha"` → `#d9534f` e `✗`; `status="parada"` → `#c9c2b4`
**CASOS-LIMITE:** só `"ok"` e `"falha"` têm placa (`✓`/`✗`).
**PASSOS:** (tudo dentro de `<g transform={`translate(${x} 498)`}>`)
1. `const cor = { rodando: "#4a90c2", ok: "#3aa76d", falha: "#d9534f", parada: "#c9c2b4" }[status]`.
2. Mesa: `<rect x={-80} y={-40} width={160} height={14} rx={4} fill="#8a5a3b" stroke="#2b2b2b" strokeWidth={2} />` e
   duas pernas `<rect x={-70} y={-26} width={8} height={26} fill="#6b4329" />`, `<rect x={62} y={-26} width={8} height={26} fill="#6b4329" />`.
3. Para k de 0 a 2: `const tx = -45 + 45 * k`; `const nivel = status === "rodando" ? 20 + 18 * Math.abs(Math.sin(f / 9 + k)) : 38`;
   desenhe `<g className="tubo">` com o vidro `<rect x={tx - 10} y={-100} width={20} height={60} rx={10} fill="#ffffff" opacity={0.7} stroke="#2b2b2b" strokeWidth={2} />`
   e o líquido `<rect x={tx - 8} y={-42 - nivel} width={16} height={nivel} rx={8} fill={cor} />`.
4. Se `"rodando"`: uma bolha por tubo `<circle cx={-45 + 45 * k} cy={-50 - ((f * 2 + k * 15) % 40)} r={3} fill="#ffffff" opacity={0.8} />`.
5. Se `"ok"` ou `"falha"`: placa `<circle cx={0} cy={-128} r={18} fill={cor} stroke="#2b2b2b" strokeWidth={2.5} />` e
   `<text x={0} y={-121} textAnchor="middle" fontSize={22} fill="#fff">{status === "ok" ? "✓" : "✗"}</text>`.
**NÃO FAÇA:** nada do Remotion; só `import React from "react"`.

### T5 — o carimbo do tech lead em `src/esteira/Selo.tsx`
**Nível:** junior
**Arquivos:** src/esteira/Selo.tsx (novo)
**Aceite:** `bash src/esteira/testar.sh src/esteira/testes/selo.test.tsx`

**O QUE:** carimbo que cai grande e bate no lugar (`APROVADO` verde, `AJUSTE` vermelho), como o Carimbo da skill.
**ASSINATURA:** `export const Selo: React.FC<{ x: number; y: number; texto: string; cor: string; t: number }>`
**EXEMPLOS:**
- `t={-1}` → não desenha nada (`null`)
- `t={0}` → escala `2.4`; `t={5}` e `t={50}` → escala `1`
- `texto="APROVADO" cor="#1f7a4d"` → texto `APROVADO` e borda `stroke="#1f7a4d"`, girado `rotate(-8)`
**CASOS-LIMITE:** `t < 0` → `return null`.
**PASSOS:**
1. Se `t < 0`, devolva `null`.
2. `const p = Math.min(1, t / 5)`; `const s = Math.round((2.4 - 1.4 * p) * 100) / 100`.
3. `<g transform={`translate(${x} ${y}) rotate(-8) scale(${s})`} opacity={0.4 + 0.6 * p}>` com duas bordas
   `<rect x={-70} y={-22} width={140} height={44} rx={6} fill="none" stroke={cor} strokeWidth={4} />` e
   `<rect x={-64} y={-16} width={128} height={32} rx={4} fill="none" stroke={cor} strokeWidth={2} />` e o texto
   `<text x={0} y={8} textAnchor="middle" fontFamily="'Courier New', monospace" fontSize={22} fontWeight={700} letterSpacing={3} fill={cor}>{texto}</text>`.
**NÃO FAÇA:** nada do Remotion; só `import React from "react"`.

### T6 — o boneco do modelo em `src/esteira/Boneco.tsx`
**Nível:** pleno
**Arquivos:** src/esteira/Boneco.tsx (novo)
**Aceite:** `bash src/esteira/testar.sh src/esteira/testes/boneco.test.tsx`

**O QUE:** o MESMO boneco da Fila ao Vivo (corpo de verdade, por espécie do modelo), com 4 jeitos: trabalhando
(digitando), feliz (braços para cima), susto (mãos na cabeça) e esperando.
**ASSINATURA:**
- `export function maos(estado: "trabalhando" | "feliz" | "susto" | "esperando", f: number): { maoD: { x: number; y: number }; maoE: { x: number; y: number }; olhos: "foco" | "fechados" | "susto" | "abertos"; boca: number }`
- `export const Boneco: React.FC<{ model: string; f: number; x: number; y: number; estado: "trabalhando" | "feliz" | "susto" | "esperando" }>`
**EXEMPLOS:**
- `maos("trabalhando", 0)` → `{ maoD: { x: 42, y: -60 }, maoE: { x: -42, y: -54 }, olhos: "foco", boca: 0 }`
- `maos("feliz", 0).maoD` → `{ x: 66, y: -215 }`
- `maos("susto", 5)` → `{ maoD: { x: 30, y: -170 }, maoE: { x: -30, y: -170 }, olhos: "susto", boca: 0.6 }`
- `maos("esperando", 0)` → `{ maoD: { x: 42, y: -36 }, maoE: { x: -42, y: -36 }, olhos: "abertos", boca: 0.15 }`
- `<Boneco model="qwen2.5-coder:7b" f={20} x={545} y={498} estado="trabalhando" />` → `<g transform="translate(545 498) scale(0.55)">`
**CASOS-LIMITE:** nenhum.
**PASSOS:**
1. Imports: `import React from "react"`, `import { perfil, tamanhoPorParams } from "../avatares"`, `import { montar } from "../corpos"`.
2. `maos(estado, f)`:
   - `"trabalhando"`: `maoD = { x: 42, y: -60 + Math.round(Math.sin(f / 2) * 6) }`, `maoE = { x: -42, y: -60 + Math.round(Math.cos(f / 2) * 6) }`, olhos `"foco"`, boca `0`;
   - `"feliz"`: `maoD = { x: 66, y: -215 + Math.round(Math.sin(f / 3) * 12) }`, `maoE = { x: -66, y: -215 + Math.round(Math.cos(f / 3) * 12) }`, olhos `"fechados"`, boca `0.8`;
   - `"susto"`: `maoD = { x: 30, y: -170 }`, `maoE = { x: -30, y: -170 }`, olhos `"susto"`, boca `0.6`;
   - `"esperando"`: `maoD = { x: 42, y: -36 + Math.round(Math.sin(f / 9) * 6) }`, `maoE = { x: -42, y: -36 - Math.round(Math.sin(f / 9) * 6) }`, olhos `"abertos"`, boca `0.15`.
   Use `+ 0` no fim de cada conta (`Math.round(...) + 0`) para não sair `-0`.
3. `Boneco`: `const p = perfil(model)`; `const esc = Math.round(0.55 * tamanhoPorParams(p.params) / tamanhoPorParams(7) * 100) / 100`;
   `const pulo = estado === "feliz" ? -Math.abs(Math.sin(f / 3.5)) * 10 : 0`; `const m = maos(estado, f)`;
   `const B = montar({ p, f, x: 0, chao: 0, pulo, maoD: m.maoD, maoE: m.maoE, olhos: m.olhos, boca: m.boca, olhar: { x: 0, y: -400 } })`.
4. Devolva `<g transform={`translate(${x} ${y}) scale(${esc})`}>` com a sombra `<ellipse cx={0} cy={2} rx={60} ry={10} fill="#000" opacity={0.18} />`
   e depois `{B.costas}{B.corpo}{B.frente}`.
**NÃO FAÇA:** nada do Remotion (sem `useCurrentFrame`); não mude `avatares` nem `corpos`.

### T7 — a cena inteira em `src/esteira/CenaEsteira.tsx`
**Nível:** senior
**Arquivos:** src/esteira/CenaEsteira.tsx (novo)
**Aceite:** `bash src/esteira/testar.sh src/esteira/testes/cena.test.tsx`

**O QUE:** junta tudo numa cena de 1280 × 620 com o fundo do Pincel escolhido: céu, chão, as 5 casinhas, a bancada,
o boneco do coder e o do tech lead, o cartão andando e o carimbo no fim.
**ASSINATURA:** `export const CenaEsteira: React.FC<{ f: number; estilo: string; etapa: string; de: number; t: number; chave: string; titulo: string; modelo: string; nota: number | null }>`
(`etapa` é a etapa atual; `de` é o índice da etapa anterior; `t` são os frames desde que mudou.)
**EXEMPLOS:**
- `etapa="coder" de={0} t={30}` → o cartão em `translate(430 470)`, só a casinha Coder com `lampada`, bancada cinza `#c9c2b4`
- `etapa="testes"` → bancada `#4a90c2`; `etapa="tech_lead"` → bancada `#3aa76d`
- `etapa="falhou"` → bancada `#d9534f` e o carimbo `FALHOU`; `etapa="pronto"` → carimbo `APROVADO`
- `estilo="nao-existe"` → usa o `"recorte-papel"`
**CASOS-LIMITE:**
- `estilo` fora de `ESTILOS` → `ESTILOS["recorte-papel"]`.
- `nota` `null` funciona (as funções da T1 tratam).
**PASSOS:**
1. Imports, EXATAMENTE estas linhas (todos são export com nome, nenhum é `default`):
   `import React from "react";`
   `import { ESTILOS } from "../FilaAoVivo";`
   `import { corDoCeu } from "../../vendor/anim";`
   `import { XS, indice, posCartao, estadoDaNota, ceuDaNota } from "./logica";`
   `import { Casinha } from "./Casinha";` `import { CartaoJira } from "./CartaoJira";` `import { Bancada } from "./Bancada";`
   `import { Selo } from "./Selo";` `import { Boneco } from "./Boneco";`
2. `const E = ESTILOS[estilo] ?? ESTILOS["recorte-papel"]`; `const P = E.P`;
   `const ctx: any = { frame: f, f, W: 1280, H: 620, u: 1, seed: 7, dur: 999999, vertical: false }`;
   `const i = indice(etapa)`; `const cor = (k: number) => P.cores[k % P.cores.length]`.
3. `const status = etapa === "falhou" ? "falha" : i === 2 ? "rodando" : i > 2 ? "ok" : "parada"`.
4. `const humor = estadoDaNota(nota)`; estado do coder: `etapa === "coder" ? "trabalhando" : etapa === "falhou" ? "susto" : humor === "trabalhando" ? "esperando" : humor`;
   estado do tech lead: `etapa === "tech_lead" ? "trabalhando" : etapa === "pronto" ? "feliz" : "esperando"`.
5. `const c = posCartao(de, i, t)`.
6. Devolva, NESTA ordem, dentro de `<svg width={1280} height={620} viewBox="0 0 1280 620">`:
   `<defs>{P.defs?.(ctx)}</defs>`; `{P.fundo(ctx)}`;
   o céu do humor `<rect x={0} y={0} width={1280} height={498} fill={corDoCeu(ceuDaNota(nota)).topo} opacity={0.15} />`;
   o chão `<rect x={0} y={498} width={1280} height={10} fill={E.tema.texto} opacity={0.18} />`;
   as 5 casinhas `["Jira", "Coder", "Testes", "Tech lead", "Pronto"].map((n, k) => <Casinha key={n} x={XS[k]} nome={n} cor={cor(k)} ativa={k === i} f={f} />)`;
   `<Bancada x={700} status={status} f={f} />`;
   `<Boneco model={modelo || "qwen2.5-coder:7b"} f={f} x={545} y={498} estado={<do passo 4>} />`;
   `<Boneco model="qwen2.5-coder:14b" f={f + 13} x={1072} y={498} estado={<do passo 4>} />`;
   `<CartaoJira x={c.x} y={c.y} chave={chave} titulo={titulo} cor={cor(1)} rot={Math.round(Math.sin(f / 10) * 3)} />`;
   se `etapa === "pronto"`: `<Selo x={960} y={250} texto="APROVADO" cor="#1f7a4d" t={t} />`;
   se `etapa === "falhou"`: `<Selo x={700} y={250} texto="FALHOU" cor="#c0392b" t={t} />`.
**NÃO FAÇA:** nada de hook do Remotion (`useCurrentFrame`): tudo vem de `f` e `t`. Não mude os outros arquivos.

### T8 — lógica nova em `src/esteira/logica.ts`
**Nível:** junior
**Arquivos:** src/esteira/logica.ts
**Aceite:** `bash src/esteira/testar.sh src/esteira/testes/logica.test.tsx`

**O QUE:** mudar o espaçamento das casas, o pulo do cartão (agora ele anda NA esteira) e criar `escalaCasa`.
**ASSINATURA:** as mesmas de antes, mais `export function escalaCasa(k: number, i: number, t: number): number`.
**EXEMPLOS:**
- `XS` → `[140, 390, 640, 890, 1140]`
- `posCartao(0, 1, 0)` → `{ x: 140, y: 470 }`; `posCartao(0, 1, 20)` → `{ x: 390, y: 470 }`
- `posCartao(0, 1, 10)` → `{ x: 140 + 250 * (1 - 0.5 ** 3), y: 458 }`
- `escalaCasa(0, 1, 50)` → `0.88`; `escalaCasa(1, 1, 0)` → `0.88`; `escalaCasa(1, 1, 6)` → `0.94`; `escalaCasa(1, 1, 12)` → `1`; `escalaCasa(1, 1, 99)` → `1`
**CASOS-LIMITE:** `escalaCasa` com `k !== i` → sempre `0.88`.
**PASSOS:**
1. Troque a linha do `XS` por `export const XS = [140, 390, 640, 890, 1140];`.
2. Em `posCartao`, troque o `60` do pulo por `12` (`y = 470 - Math.sin(p * Math.PI) * 12`, ainda arredondado).
3. No fim do arquivo, `escalaCasa`: se `k !== i` devolva `0.88`; senão
   `Math.round((0.88 + 0.12 * Math.min(1, t / 12)) * 100) / 100`.
**NÃO FAÇA:** não mude `ETAPAS`, `indice`, `estadoDaNota` nem `ceuDaNota`.

### T9 — casinha com janela grande em `src/esteira/Casinha.tsx`
**Nível:** pleno
**Arquivos:** src/esteira/Casinha.tsx
**Aceite:** `bash src/esteira/testar.sh src/esteira/testes/casinha.test.tsx`

**O QUE:** a casinha ganha escala, uma janela de 150 × 90 e desenha `children` (a cena de dentro) recortada pela janela.
**ASSINATURA:** `export const Casinha: React.FC<{ x: number; nome: string; cor: string; ativa: boolean; f: number; escala: number; children?: React.ReactNode }>`
**EXEMPLOS:**
- `<Casinha x={390} ... escala={0.94}><rect id="dentro" /></Casinha>` → `<g transform="translate(390 498) scale(0.94)">`,
  um `<clipPath id="jan390">`, e `<g clip-path="url(#jan390)"><g transform="translate(0 -105)"><rect id="dentro"/>…`
**CASOS-LIMITE:** sem `children` funciona igual. O id do recorte é `"jan" + Math.round(x)`.
**PASSOS:** (reescreva o arquivo inteiro; a ordem dentro do `<g transform={`translate(${x} 498) scale(${escala})`}>` é esta)
1. `const id = "jan" + Math.round(x);` e `<defs><clipPath id={id}><rect x={-75} y={-150} width={150} height={90} rx={6} /></clipPath></defs>`.
2. Sombra, parede, tábuas e telhado iguais aos de hoje.
3. Fundo da janela: `<rect x={-75} y={-150} width={150} height={90} rx={6} fill="#fdf6e3" />`.
4. A cena de dentro: `<g clipPath={`url(#${id})`}><g transform="translate(0 -105)">{children}</g></g>`.
5. Moldura da janela por cima: `<rect x={-75} y={-150} width={150} height={90} rx={6} fill="none" stroke="#2b2b2b" strokeWidth={3} />`.
6. Placa igual à de hoje.
7. Porta menor: `<rect x={-20} y={-52} width={40} height={52} rx={18} fill="#8a5a3b" stroke="#2b2b2b" strokeWidth={2.5} />` e maçaneta `<circle cx={11} cy={-26} r={3} fill="#f2c14e" />`.
8. Lâmpada igual à de hoje, só se `ativa`, por último.
**NÃO FAÇA:** não use `useCurrentFrame`; a lâmpada continua com `className="lampada"`. A janela antiga (`width={140} height={58}`) SAI: não pode sobrar nenhum `<rect>` de 140 × 58, senão ela tampa a cena de dentro.

### T10 — tubos sempre visíveis em `src/esteira/Bancada.tsx`
**Nível:** junior
**Arquivos:** src/esteira/Bancada.tsx
**Aceite:** `bash src/esteira/testar.sh src/esteira/testes/bancada.test.tsx`

**O QUE:** hoje, no `"ok"` e na `"falha"`, os tubos somem. Eles têm que aparecer nos 4 status (cheios, com a cor).
**ASSINATURA:** a mesma.
**EXEMPLOS:** `status="ok"` → 3 `className="tubo"` com líquido `#3aa76d` E a placa `✓`.
**CASOS-LIMITE:** a placa só no `"ok"` e na `"falha"`.
**PASSOS:**
1. Um `return` só: mesa, pernas, os 3 tubos (como no `return` de baixo de hoje) e, depois deles,
   `{(status === "ok" || status === "falha") && (<g>…placa de hoje…</g>)}`.
2. Apague o `if (status === "ok" || status === "falha") { return … }` de cima.
**NÃO FAÇA:** não mude as cores nem as medidas.

### T11 — a cena dentro da janela em `src/esteira/Janela.tsx`
**Nível:** pleno
**Arquivos:** src/esteira/Janela.tsx (novo)
**Aceite:** `bash src/esteira/testar.sh src/esteira/testes/janela.test.tsx`

**O QUE:** o que se vê pela janela de cada casa (área de 150 × 90 centrada em 0,0: x de -75 a 75, y de -45 a 45).
**ASSINATURA:**
- `export function larguraLinha(k: number, f: number, ativa: boolean): number`
- `export const Janela: React.FC<{ tipo: "quadro" | "editor" | "testes" | "lupa" | "pilha"; f: number; ativa: boolean; n?: number }>`
**EXEMPLOS:**
- `larguraLinha(0, 0, true)` → `0`; `larguraLinha(0, 10, true)` → `30`; `larguraLinha(1, 10, true)` → `0`;
  `larguraLinha(1, 40, true)` → `60`; `larguraLinha(3, 119, true)` → `40`; `larguraLinha(0, 130, true)` → `30`;
  `larguraLinha(2, 5, false)` → `100`
- `tipo="pilha" n={9}` → 5 `className="feito"`; `n={0}` → nenhum
**CASOS-LIMITE:** `n` sem valor vale `3`; a pilha mostra no máximo 5.
**PASSOS:**
1. `const BASE = [90, 60, 100, 40]`. `larguraLinha`: se `!ativa` devolva `BASE[k]`; senão
   `Math.min(BASE[k], Math.max(0, (f % 120) * 3 - k * 60))`.
2. `Janela` devolve um `<g>` conforme o `tipo`:
   - `"quadro"`: fundo `<rect x={-75} y={-45} width={150} height={90} fill="#c8955a" />`; para k de 0 a 2 um
     `<g className="nota" transform={`translate(${-45 + 45 * k} -5) rotate(${Math.round(Math.sin(f / 20 + k) * 4)})`}>` com
     `<rect x={-16} y={-14} width={32} height={28} fill={["#f7d154", "#8fd3f4", "#f49ac1"][k]} stroke="#2b2b2b" strokeWidth={1.5} />`
     e um alfinete `<circle cx={0} cy={-12} r={3} fill="#c0392b" />`.
   - `"editor"`: fundo `<rect x={-75} y={-45} width={150} height={90} fill="#1e1e2e" />`; 3 bolinhas da barra
     `<circle cx={-66 + 8 * k} cy={-37} r={2.5} fill={["#ff5f56", "#ffbd2e", "#27c93f"][k]} />`; para k de 0 a 3
     `<rect className="linha" x={-62 + (k === 1 || k === 2 ? 10 : 0)} y={-26 + 14 * k} width={larguraLinha(k, f, ativa)} height={6} rx={3} fill={["#c792ea", "#82aaff", "#c3e88d", "#f78c6c"][k]} />`;
     se `ativa`, o cursor `<rect className="cursor" x={-60} y={34} width={6} height={8} fill="#ffffff" opacity={Math.floor(f / 8) % 2} />`.
   - `"testes"`: fundo `<rect x={-75} y={-45} width={150} height={90} fill="#2b2b2b" />`; para k de 0 a 2
     `<circle className="luz" cx={-40 + 40 * k} cy={0} r={14} fill={ativa && Math.floor(f / 10) % 3 === k ? "#f2c14e" : "#555555"} stroke="#111" strokeWidth={2} />`.
   - `"lupa"`: fundo `<rect x={-75} y={-45} width={150} height={90} fill="#fffdf7" />`; para k de 0 a 4
     `<rect x={-60} y={-32 + 14 * k} width={[110, 80, 100, 60, 90][k]} height={5} rx={2} fill="#bbbbbb" />`; a lupa
     `<g className="lupa" transform={`translate(${ativa ? Math.round(Math.sin(f / 15) * 40) : 0} 0)`}>` com
     `<circle cx={0} cy={0} r={16} fill="#ffffff" fillOpacity={0.4} stroke="#2b2b2b" strokeWidth={3} />` e o cabo
     `<line x1={11} y1={11} x2={26} y2={26} stroke="#2b2b2b" strokeWidth={5} strokeLinecap="round" />`.
   - `"pilha"`: fundo `<rect x={-75} y={-45} width={150} height={90} fill="#eef6ee" />`; `const q = Math.min(5, n ?? 3)`;
     para k de 0 a q - 1 `<rect className="feito" x={-30} y={28 - 9 * k} width={60} height={10} rx={2} fill="#fffdf7" stroke="#2b2b2b" strokeWidth={1.5} />`;
     e um `<text x={45} y={10} fontSize={26} textAnchor="middle" fill="#3aa76d">✓</text>`.
**NÃO FAÇA:** nada do Remotion; só `import React from "react"`.

### T12 — nuvens e a esteira de rolos em `src/esteira/Cenario.tsx`
**Nível:** junior
**Arquivos:** src/esteira/Cenario.tsx (novo)
**Aceite:** `bash src/esteira/testar.sh src/esteira/testes/cenario.test.tsx`

**O QUE:** três nuvens fofas que andam devagar e a esteira (lona com rolos que giram) por onde o cartão passa.
**ASSINATURA:**
- `export function xNuvem(k: number, f: number): number`
- `export const Nuvens: React.FC<{ f: number }>`
- `export const Esteira: React.FC<{ f: number }>`
**EXEMPLOS:**
- `xNuvem(0, 0)` → `20`; `xNuvem(0, 100)` → `60`; `xNuvem(2, 0)` → `880`; `xNuvem(0, 3700)` → `20`
- `<Nuvens f={0} />` → 3 `className="nuvem"`, a primeira em `translate(20 90)`
- `<Esteira f={0} />` → 30 `className="rolo"`, a lona com `y={504}` e uma faixa com `strokeDasharray="12 10"`
**CASOS-LIMITE:** nenhum.
**PASSOS:**
1. `const BX = [120, 560, 980], BY = [90, 60, 120]`; `xNuvem(k, f)` = `((BX[k] + f * 0.4) % 1480) - 100`.
2. `Nuvens`: para k de 0 a 2, `<g className="nuvem" transform={`translate(${xNuvem(k, f)} ${BY[k]})`}>` com a sombra
   `<g transform="translate(0 6)" opacity={0.06}>` (os 4 pedaços abaixo, todos `fill="#000"`) e depois os 4 pedaços
   brancos `fill="#ffffff"`: `<circle cx={0} cy={0} r={28} />`, `<circle cx={30} cy={-12} r={34} />`,
   `<circle cx={62} cy={0} r={26} />`, `<rect x={-20} y={0} width={100} height={24} rx={12} />`.
3. `Esteira`: a lona `<rect x={40} y={504} width={1200} height={16} rx={8} fill="#3b3b3b" />`; a faixa que anda
   `<line x1={48} y1={506} x2={1232} y2={506} stroke="#777777" strokeWidth={2} strokeDasharray="12 10" strokeDashoffset={-f * 2} />`;
   para cada `rx` de 60 a 1220 de 40 em 40, `<g className="rolo" transform={`translate(${rx} 512) rotate(${(f * 6) % 360})`}>`
   com `<circle cx={0} cy={0} r={6} fill="#888888" stroke="#2b2b2b" strokeWidth={1.5} />` e
   `<line x1={-5} y1={0} x2={5} y2={0} stroke="#2b2b2b" strokeWidth={1.5} />`.
**NÃO FAÇA:** nada do Remotion; só `import React from "react"`.

### T13 — legenda e feed em `src/esteira/Legenda.tsx`
**Nível:** junior
**Arquivos:** src/esteira/Legenda.tsx (novo)
**Aceite:** `bash src/esteira/testar.sh src/esteira/testes/legenda.test.tsx`

**O QUE:** como na Fila: no canto de baixo à direita, a frase que se digita sozinha; à esquerda, as 2 últimas linhas do feed.
**ASSINATURA:**
- `export function letras(frase: string, t: number): string`
- `export const Legenda: React.FC<{ frase: string; t: number; feed: string[]; tema: { painelBg: string; painelTexto: string; texto: string; acento: string; font: string } }>`
**EXEMPLOS:**
- `letras("abcdef", 0)` → `""`; `letras("abcdef", 3)` → `"ab"`; `letras("abcdef", 99)` → `"abcdef"`
- `feed={["a", "b", "c"]}` → mostra `a` e `b`
**CASOS-LIMITE:** `feed` vazio → não desenha a caixa do feed (nada com `className="feed"`).
**PASSOS:**
1. `letras` = `frase.slice(0, Math.floor(t / 1.5))`.
2. Caixa da frase: `<rect x={680} y={560} width={576} height={44} rx={10} fill={tema.painelBg} stroke={tema.texto} strokeWidth={3} />`,
   `<text x={700} y={589} fontFamily={tema.font} fontSize={19} fill={tema.painelTexto}>{letras(frase, t)}</text>`
   e o cursor `<rect className="cursor" x={1236} y={572} width={3} height={20} fill={tema.acento} />`.
3. Se `feed.length > 0`: `<g className="feed">` com `<rect x={24} y={552} width={400} height={52} rx={8} fill={tema.painelBg} stroke={tema.texto} strokeWidth={2} opacity={0.92} />`
   e, para cada uma das 2 primeiras linhas `l` (índice k), `<text key={k} x={36} y={573 + 20 * k} fontFamily="'JetBrains Mono', monospace" fontSize={13} fill={tema.painelTexto} opacity={k ? 0.6 : 1}>{l}</text>`.
**NÃO FAÇA:** nada do Remotion; só `import React from "react"`.

### T14 — a cena nova em `src/esteira/CenaEsteira.tsx`
**Nível:** senior
**Arquivos:** src/esteira/CenaEsteira.tsx
**Aceite:** `bash src/esteira/testar.sh src/esteira/testes/cena.test.tsx`

**O QUE:** a cena usa as peças novas: nuvens, esteira de rolos, janelas com cena, casa ativa maior, legenda.
**ASSINATURA:** a de hoje com 3 props a mais: `frase: string; feed: string[]; feitos: number`.
**EXEMPLOS:**
- `etapa="coder" de={0} t={30}` → a casa do Coder em `translate(390 498) scale(1)`, as outras em `scale(0.88)`;
  o cartão em `translate(390 470)`; o coder em `translate(515 498) scale(0.55)`; o tech lead em `translate(1015 498) scale(0.6…`
- `feitos={2}` → 2 `className="feito"` na janela do Pronto
**CASOS-LIMITE:** os de hoje (estilo desconhecido, `nota` `null`).
**PASSOS:** (mude só o que está aqui; o resto fica como está)
1. Imports novos: `escalaCasa` junto do `./logica`; `import { Janela } from "./Janela";`,
   `import { Nuvens, Esteira } from "./Cenario";`, `import { Legenda } from "./Legenda";`.
2. `const JAN = ["quadro", "editor", "testes", "lupa", "pilha"] as const;`
3. Logo depois do retângulo do céu: `<Nuvens f={f} />`.
4. As casinhas viram
   `<Casinha key={n} x={XS[k]} nome={n} cor={cor(k)} ativa={k === i} f={f} escala={escalaCasa(k, i, t)}><Janela tipo={JAN[k]} f={f} ativa={k === i} n={feitos} /></Casinha>`.
5. Logo depois das casinhas e da bancada, ANTES dos bonecos e do cartão: `<Esteira f={f} />`.
6. Os bonecos mudam de x: o coder em `x={XS[1] + 125}`, o tech lead em `x={XS[3] + 125}`.
7. Os selos mudam de x: `APROVADO` em `x={XS[3]}`, `FALHOU` em `x={XS[2]}`; a bancada em `x={XS[2]}`.
8. Por último, dentro do `<svg>`: `<Legenda frase={frase} t={t} feed={feed} tema={{ ...E.tema, font: E.tema.font }} />`.
**NÃO FAÇA:** não use hooks do Remotion; não mude os outros arquivos.

### T15 — da API para a cena em `src/esteira/api.ts`
**Nível:** pleno
**Arquivos:** src/esteira/api.ts (novo)
**Aceite:** `bash src/esteira/testar.sh src/esteira/testes/api.test.tsx`

**O QUE:** transforma a resposta de `GET /v1/admin/sdlc` (campos `agora`, `passos`, `metricas`, `execucoes`) nos dados da cena.
**ASSINATURA:** `export function daApi(d: any, agoraSeg: number): { etapa: string; de: number; seg: number; chave: string; titulo: string; modelo: string; nota: number | null; frase: string; feed: string[]; feitos: number }`
**EXEMPLOS:**
- `d.agora = { app: "esteira-demo", alvo: "KAN-1514", etapa: "testes", modelo: "qwen2.5-coder:7b", quando: 1000 }`, os
  `passos` do KAN-1514 `card` (950), `coder` (960), `testes` (1000), `metricas.nota.valor = 3.9`, `execucoes` com status
  `aplicado`, `falhou`, `aprovado`, e `agoraSeg = 1004` →
  `{ etapa: "testes", de: 1, seg: 4, chave: "KAN-1514", titulo: "esteira-demo", modelo: "qwen2.5-coder:7b", nota: 3.9, frase: "KAN-1514 está nos testes · qwen2.5-coder:7b", feed: ["KAN-1514 · está escrevendo o código", "KAN-1514 · chegou um card novo"], feitos: 2 }`
- `daApi(null, 5)` → `{ etapa: "card", de: 0, seg: 999, chave: "—", titulo: "", modelo: "", nota: null, frase: "a esteira está esperando um card", feed: [], feitos: 0 }`
**CASOS-LIMITE:**
- `d` ou `d.agora` vazio → o objeto do segundo exemplo.
- `seg` nunca é negativo: `Math.max(0, Math.round(agoraSeg - agora.quando))`.
- Sem `metricas` (ou sem `nota`) → `nota: null`. Sem `passos` → `[]`. Sem `execucoes` → `feitos: 0`.
- Sem `modelo` → a frase não leva o `" · modelo"`.
- `etapa: "falhou"` sem passo anterior do mesmo card → `de: 2`.
**PASSOS:**
1. `import { indice } from "./logica";`
2. `const FRASES: Record<string, string> = { card: "chegou um card novo", coder: "está escrevendo o código", testes: "está nos testes", tech_lead: "está com o tech lead", pronto: "foi entregue!", falhou: "falhou nos testes" };`
   e `const fr = (e: string) => FRASES[e] ?? e;`
3. Se `!d || !d.agora`, devolva o objeto vazio do exemplo. Senão `const a = d.agora`, `const passos = d.passos ?? []`.
4. `de`: pegue os passos com `alvo === a.alvo`; se o PENÚLTIMO deles existe, `de = indice(penultimo.etapa)`; senão
   `de = a.etapa === "falhou" ? 2 : Math.max(0, indice(a.etapa) - 1)` (quem falhou fica parado nos Testes).
5. `feed`: os passos do mesmo `alvo`, tirando o último, os 2 mais recentes primeiro, cada um `` `${p.alvo} · ${fr(p.etapa)}` ``.
6. `frase` = `` `${a.alvo} ${fr(a.etapa)}` `` e, se `a.modelo`, mais `` ` · ${a.modelo}` ``.
7. `nota = d.metricas?.nota?.valor ?? null`; `feitos` = quantas `execucoes` têm `status` `"aplicado"` ou `"aprovado"`.
8. `titulo = a.app ?? ""`, `modelo = a.modelo ?? ""`, `chave = a.alvo`.
**NÃO FAÇA:** não faça fetch aqui; só a conta.

### T16 — o build da animação em `build_esteira.sh`
**Nível:** junior
**Arquivos:** build_esteira.sh (novo)
**Aceite:** `chmod +x build_esteira.sh && grep -q "src/esteira/Widget.tsx" build_esteira.sh && grep -q "global-name=EsteiraAnim" build_esteira.sh && grep -q "esteira_anim.js" build_esteira.sh`

**O QUE:** igual ao `build.sh` da Fila, mas gera `../gateway/static/esteira_anim.js` a partir de `src/esteira/Widget.tsx`.
**ASSINATURA:** um script bash.
**EXEMPLOS:** `bash build_esteira.sh` → cria `../gateway/static/esteira_anim.js` e mostra o tamanho.
**CASOS-LIMITE:** nenhum.
**PASSOS:** o arquivo tem exatamente estas linhas, nesta ordem:
1. `#!/bin/bash`
2. `# Gera ../gateway/static/esteira_anim.js (a Esteira ao Vivo v2) com o mesmo node_modules da Fila.`
3. `set -e`
4. `cd "$(dirname "$0")"`
5. `NM="${VIDEO_WORKDIR:-$HOME/.cache/video-design-estilos}/node_modules"`
6. `NODE_PATH="$NM" "$NM/.bin/esbuild" src/esteira/Widget.tsx --bundle --format=iife --global-name=EsteiraAnim \`
7. `  --jsx=automatic --loader:.tsx=tsx --minify --target=es2020 --define:process.env.NODE_ENV='"production"' \`
8. `  --outfile=../gateway/static/esteira_anim.js`
9. `ls -lh ../gateway/static/esteira_anim.js`
**NÃO FAÇA:** não mude o `build.sh` da Fila.

### T17 — o widget do painel em `src/esteira/Widget.tsx`
**Nível:** senior
**Arquivos:** src/esteira/Widget.tsx (novo)
**Aceite:** `bash src/esteira/testar.sh src/esteira/testes/widget.test.tsx && bash build_esteira.sh && grep -q "gw_esteira_estilo" ../gateway/static/esteira_anim.js && grep -q "/v1/admin/sdlc" ../gateway/static/esteira_anim.js`

**O QUE:** o widget da aba Esteira: busca `/v1/admin/sdlc` a cada 3 s, passa por `daApi` e mostra a `CenaEsteira` num
Player do Remotion, com o seletor dos 7 estilos (o mesmo da Fila). Economiza como a Fila: só roda com a aba
`#esteira` aberta, a janela visível e o widget na tela.
**ASSINATURA:** a primeira linha do `mount` é exatamente
`export function mount(el: HTMLElement, opts: { api: (path: string) => Promise<any> }): () => void {`
(ele monta NA HORA e devolve a função que desmonta).
**EXEMPLOS:** o painel chama `window.EsteiraAnim.mount(el, { api })` e guarda a função que desmonta.
**CASOS-LIMITE:**
- `api` deu erro → mantém o último estado (não quebra).
- Card e etapa iguais aos da última busca → o cartão NÃO volta a andar (o `t0` só muda quando `chave + etapa` muda).
**PASSOS:**
1. Imports, exatamente:
   `import React, { useEffect, useRef, useState } from "react";`
   `import { createRoot } from "react-dom/client";`
   `import { Player, type PlayerRef } from "@remotion/player";`
   `import { useCurrentFrame } from "remotion";`
   `import { ESTILOS } from "../FilaAoVivo";`
   `import { CenaEsteira } from "./CenaEsteira";`
   `import { daApi } from "./api";`
2. `const Animada: React.FC<any> = (p) => { const f = useCurrentFrame(); const t = Math.max(0, Math.round(((Date.now() - p.t0) / 1000) * 30)); return <CenaEsteira {...p.d} estilo={p.estilo} f={f} t={t} />; };`
   (`p.d` é o objeto do `daApi`; as props da cena com nome igual vêm dele.)
3. `const Widget: React.FC<{ api: (p: string) => Promise<any>; estiloInicial: string }>`:
   - estados: `const [d, setD] = useState(() => daApi(null, Date.now() / 1000));`, `const [estilo, setEstilo] = useState(estiloInicial);`, `const [t0, setT0] = useState(Date.now() - 999000);`
   - `const chave = useRef("")`, `const player = useRef<PlayerRef>(null)`, `const caixa = useRef<HTMLDivElement>(null)`, `const naTela = useRef(true)`.
   - `useEffect` da busca: `const buscar = async () => { if (document.hidden || !location.hash.startsWith("#esteira")) return; try { const r = daApi(await api("/v1/admin/sdlc"), Date.now() / 1000); const k = r.chave + r.etapa; if (k !== chave.current) { chave.current = k; setT0(Date.now() - r.seg * 1000); } setD(r); } catch { /* fica o último */ } };`
     chame `buscar()` uma vez, depois `const id = setInterval(buscar, 3000)`; devolva `() => clearInterval(id)`.
   - `useEffect` da economia: `const ajustar = () => { const p = player.current; if (!p) return; const rodar = !document.hidden && naTela.current && location.hash.startsWith("#esteira"); if (rodar && !p.isPlaying()) p.play(); else if (!rodar && p.isPlaying()) p.pause(); };`
     um `IntersectionObserver(([e]) => { naTela.current = e.isIntersecting; ajustar(); })` observando `caixa.current`,
     `document.addEventListener("visibilitychange", ajustar)`, `window.addEventListener("hashchange", ajustar)`,
     `const id = setInterval(ajustar, 1000)`; a limpeza desfaz os quatro.
   - Devolva: um `<div>` com a linha do seletor
     `<div style={{ display: "flex", gap: 8, alignItems: "center", margin: "0 0 8px" }}><span style={{ fontSize: 12, color: "var(--muted)" }}>Estilo da animação</span><select value={estilo} onChange={(e) => { setEstilo(e.target.value); try { localStorage.setItem("gw_esteira_estilo", e.target.value); } catch {} }} style={{ font: "inherit", padding: "4px 8px", borderRadius: 8 }}>{Object.entries(ESTILOS).map(([id, e]: any) => <option key={id} value={id}>{e.nome}</option>)}</select></div>`
     e a caixa `<div ref={caixa} style={{ borderRadius: 14, overflow: "hidden", border: "1px solid var(--line)", aspectRatio: "1280 / 620" }}>` com
     `<Player ref={player} component={Animada} inputProps={{ d, estilo, t0 }} durationInFrames={30 * 60 * 60 * 6} fps={30} compositionWidth={1280} compositionHeight={620} style={{ width: "100%", height: "100%" }} autoPlay loop controls={false} clickToPlay={false} doubleClickToFullscreen={false} spaceKeyToPlayOrPause={false} />`.
4. `mount` (uma `function`, NÃO `const mount = (...) => () => {`): `let estilo = "recorte-papel"; try { estilo = localStorage.getItem("gw_esteira_estilo") || estilo; } catch {}`
   `const root = createRoot(el); root.render(<Widget api={opts.api} estiloInicial={estilo} />); return () => root.unmount();`
**NÃO FAÇA:** não importe nada de `../main`; não mude a `FilaAoVivo`.

### T18 — o painel carrega a animação nova em `gateway/panel.html`
**Nível:** junior
**Arquivos:** gateway/panel.html
**Aceite:** `"$HOME/Gateway/.venv/bin/python" -m pytest -q tests/test_sdlc_aba_animacao.py`

**O QUE:** a função `montarEsteira` do painel passa a carregar `/static/esteira_anim.js` e montar `window.EsteiraAnim`.
O `panel.html` é grande: responda só com UM bloco EDITAR com o trecho abaixo.
**ASSINATURA:** nenhuma.
**EXEMPLOS:** depois da troca, o painel tem `sc.src="/static/esteira_anim.js?v="` e `window.EsteiraAnim.mount(el,{api})`.
**CASOS-LIMITE:** nenhum.
**PASSOS:**
1. Trecho atual exato (2 linhas):
```
 _esteiraJs=_esteiraJs||new Promise((ok,erro)=>{const sc=document.createElement("script");sc.src="/static/esteira.js?v="+Date.now();sc.onload=ok;sc.onerror=erro;document.head.appendChild(sc)});
 _esteiraJs.then(()=>{if(el._desmontar)el._desmontar();el._desmontar=window.EsteiraAoVivo.mount(el,{api})}).catch(()=>{el.innerHTML='<div class="alert">Não carregou a animação (/static/esteira.js).</div>'})}
```
2. Trecho novo (2 linhas):
```
 _esteiraJs=_esteiraJs||new Promise((ok,erro)=>{const sc=document.createElement("script");sc.src="/static/esteira_anim.js?v="+Date.now();sc.onload=ok;sc.onerror=erro;document.head.appendChild(sc)});
 _esteiraJs.then(()=>{if(el._desmontar)el._desmontar();el._desmontar=window.EsteiraAnim.mount(el,{api})}).catch(()=>{el.innerHTML='<div class="alert">Não carregou a animação (/static/esteira_anim.js). Rode painel-anim/build_esteira.sh.</div>'})}
```
**NÃO FAÇA:** não mude nenhuma outra linha do painel.
