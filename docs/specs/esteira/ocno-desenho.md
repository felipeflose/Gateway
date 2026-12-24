# Desenho do Ocno no palco

## Causa (24/12/2026)
Caronte é agente do Panteão e também era o vilão da queda de rede no Tártaro. Felipe pediu para resolver.
O agente continua; o vilão passa a ser Ocno.

## Tarefas

### T1 — Desenho do Ocno no palco
**Arquivos:** painel-anim/src/mito/tartaro/Moradores.tsx, tests/test_ocno_desenho.py (novo)
**Aceite:** `git cat-file -p refs/sdlc/ocno-desenho-teste > tests/test_ocno_desenho.py && .venv/bin/python -m pytest -q tests/test_ocno_desenho.py && test "$(git hash-object tests/test_ocno_desenho.py)" = "a763e972f0163bbab06ab740741d28f1ad83976b"`
**Nível:** pleno
**O QUE:** componente novo `Ocno` (velho trançando uma corda que um burro come) para `rede_http`.
**ASSINATURA:** nenhuma função muda de assinatura
**EXEMPLOS:**
- `<Morador tipo="rede_http" f={30} v={1} a={1} />` desenha a placa `queda de rede`
**CASOS-LIMITE:** nenhum
**PASSOS:**
1. Troque a linha `const TODOS` pelo componente `Ocno` seguido dela, dentro de um único bloco EDITAR.
2. `const Ocno: React.FC<P> = ({ f, v, a }) => (<g>...</g>);`
3. Dentro do `<g>`: o velho é `<Gente f={f} x={-70} s={0.8} tr={{ ...CONDENADO, cabelo: "#b8b0a0" }} a={{ mao: { x: 90, y: -90 + a * 20 } }} />`.
4. A corda é um `<path>` de `M-20,-80` até `M70,-60`, `fill="none"`, `stroke="#c8a165"`, `strokeWidth={9}`, ondulando com `Math.sin(f / 9)`.
5. O burro é feito de `<ellipse>` (corpo e cabeça) e dois `<path>` de orelhas, à direita (x entre 60 e 150), com `{...L}`.
6. Termine com `<Placa x={0} y={-222} t="queda de rede" tam={13} />`.
7. Na linha `TODOS`, troque só `rede_http: Caronte` por `rede_http: Ocno`. A linha atual é:

```
const TODOS: Record<string, React.FC<P>> = { ssd_disco: Cronos, ram_oom: Tifao, timeout: Sisifo, loop_repeticao: Ixion, download_modelo: Tantalo, modelo_incompativel_400: Piritoo, auth_permissao: Campe, escalonamento_bloqueado: Aloadas, contexto_estouro: Danaides, json_invalido: Quimera, git_worktree: Hidra, codigo_teste: Furias, rede_http: Caronte, gateway_reinicio: Ticio, desconhecido: Nix };
```

**NÃO FAÇA:** não apague outro componente; não importe nada novo; não edite o teste.
