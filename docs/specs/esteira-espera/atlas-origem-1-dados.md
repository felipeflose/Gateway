# Atlas mostra quem pediu e quem criou o card: dados da cena

**Depois de:** `anim-1-executor.md`

## Causa (23/12/2026)
A cena da esteira (Atlas) só sabe o que o Atlas carrega. Falta a origem: qual semideus pediu o card e qual o Odisseu
criou. Esta parte só prepara os dados: campo `origem` opcional e um episódio novo, sem mudar a aparência. O backend
ainda não manda `origem` em `/v1/sdlc`; até lá a cena segue igual.

## Tarefas

### T1 — Campo `origem` e episódio "origem" em cenaEsteiraDe
**Arquivos:** painel-anim/src/mito/esteira/dados.ts, painel-anim/src/mito/testes/esteira.test.tsx
**Aceite:** `bash painel-anim/testar.sh src/mito/testes/esteira.test.tsx && grep -q 'tipo: "origem"' painel-anim/src/mito/esteira/dados.ts && grep -q 'origem: { semideus' painel-anim/src/mito/esteira/dados.ts`
**Nível:** pleno
**O QUE:** cenaEsteiraDe lê `estado.origem` (objeto com `semideus`, `odisseu`, `alvo`) e, se houver `alvo`, devolve `origem` preenchido e põe um episódio tipo "origem" como primeiro da lista. Sem `origem`, o resultado é igual ao de hoje.
**ASSINATURA:** `cenaEsteiraDe(estado: unknown, agoraS: number): CenaEsteiraDados` (sem mudança de assinatura). `CenaEsteiraDados` ganha `origem: { semideus: string; odisseu: string; alvo: string } | null`. `Tipo` ganha `"origem"`.
**EXEMPLOS:**
- `cenaEsteiraDe({ ...estado(), origem: { semideus: "investigador", alvo: "KAN-3053" } }, AGORA).origem` → `{ semideus: "investigador", odisseu: "Odisseu", alvo: "KAN-3053" }`
- o mesmo sem `odisseu` → `odisseu` é `"Odisseu"`
- estado sem `origem` → `origem` é `null` e a lista de episódios é `["agora", "fila", "resultado", "metricas"]`
- estado com `origem` → a lista começa com `"origem"`: `["origem", "agora", "fila", "resultado", "metricas"]`
**CASOS-LIMITE:** `origem` com `alvo` vazio ou ausente → `null`. `semideus` ausente → texto do episódio usa "Um semideus".
**PASSOS:**
1. EDITAR `painel-anim/src/mito/esteira/dados.ts`, exatamente:
   ```
   <<<<
   export type Tipo = "agora" | "fila" | "resultado" | "metricas";
   ====
   export type Tipo = "agora" | "fila" | "resultado" | "metricas" | "origem";
   >>>>
   ```
2. EDITAR `painel-anim/src/mito/esteira/dados.ts`, exatamente (o tipo do retorno):
   ```
   <<<<
     aplicados: number; cards: number;
     episodios: Episodio[];
   };
   ====
     aplicados: number; cards: number;
     /** quem pediu o card (semideus) e quem o criou (Odisseu); null quando o backend não diz */
     origem: { semideus: string; odisseu: string; alvo: string } | null;
     episodios: Episodio[];
   };
   >>>>
   ```
3. EDITAR `painel-anim/src/mito/esteira/dados.ts`: antes de `const episodios: Episodio[] = [];` monte a origem e, se houver, o primeiro episódio. Trecho exato a trocar:
   ```
   <<<<
     const episodios: Episodio[] = [];
     if (parado) episodios.push(
   ====
     const og = ob(e.origem), origem = s(og.alvo) ? { semideus: s(og.semideus), odisseu: s(og.odisseu) || "Odisseu", alvo: s(og.alvo) } : null;
     const episodios: Episodio[] = [];
     if (origem) episodios.push({ tipo: "origem", quem: "PEDIDO", texto: `${origem.semideus || "Um semideus"} pediu o card ${origem.alvo}. ${origem.odisseu} criou o card e entregou ao Atlas.` });
     if (parado) episodios.push(
   >>>>
4. EDITAR `painel-anim/src/mito/esteira/dados.ts`, no retorno, acrescentar `origem` depois de `cards: execs.length,`:
   ```
   <<<<
       card, fila, ultima, aplicados, cards: execs.length, episodios,
   ====
       card, fila, ultima, aplicados, cards: execs.length, origem, episodios,
   >>>>
   ```
5. EDITAR `painel-anim/src/mito/testes/esteira.test.tsx`, logo depois da linha `assert.match(d.episodios[1].texto, /espera a vez há 3 min.*40% das chamadas falharam/);`, acrescentar:
   ```
   const com = cenaEsteiraDe({ ...estado(), origem: { semideus: "investigador", alvo: "KAN-3053" } }, AGORA);
   assert.deepEqual(com.origem, { semideus: "investigador", odisseu: "Odisseu", alvo: "KAN-3053" });
   assert.deepEqual(com.episodios.map((e) => e.tipo), ["origem", "agora", "fila", "resultado", "metricas"]);
   assert.match(com.episodios[0].texto, /investigador pediu o card KAN-3053.*Odisseu criou/);
   assert.equal(d.origem, null);
   assert.equal(cenaEsteiraDe({ ...estado(), origem: { alvo: "" } }, AGORA).origem, null);
   console.log("ok - cenaEsteiraDe: origem do card vira episódio; sem origem, igual a antes");
   ```
**NÃO FAÇA:** não mude os quatro episódios que já existem nem a ordem deles. Não mexa em `CenaEsteira.tsx`, `Widget.tsx` nem no backend. Não crie campo novo em `estado` além de `origem`.
**A RESPOSTA NÃO É JSON**

## Notas para o tech lead
- Esta parte não tem efeito visual; a animação vem em `docs/specs/esteira-espera/atlas-origem-2-visual.md`.
- Falta a fonte do backend (`/v1/sdlc` mandar `origem`). Fica para outra spec, depois de confirmar onde o pedido do semideus é gravado.
