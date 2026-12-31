# 🔦 Linceu ↔ 🪶 Tirésias: a caça aos bugs

Linceu, o argonauta, enxergava através da terra e das paredes. Tirésias, o vidente cego de Tebas, dizia o que era
verdade quando ninguém queria ouvir. Aqui (Felipe, 31/12/2026):

| | quem | motor | faz |
|---|---|---|---|
| N1 | 🔦 Linceu | Claude Code, só `Read`/`Grep`/`Glob` | lê o código e acusa o bug |
| N2 | 🪶 Tirésias | `agy`, pela fila | tenta derrubar a acusação |

**Onde procura:** perguntas do Sócrates, estado dos agentes e as relações (`gateway/relacoes.py`), erros do Tártaro e
as apps ligadas (sdlc, Falador, Investigador, obsidian-graph, pilulas).

**Portões antes do card:** o arquivo e o trecho existem; Tirésias confirmou; `odisseu.auditar_card` aprova o molde.

**Horários (Hórai):** caça às 05:20 (hora mais fria, fora da subida do Jano e antes do N2 das 08:00). O card nasce
sem `pronto-para-ia`; o Odisseu revisa de dia e marca `formato-novo`; às 21:20 (janela Noite, até 20 cards codados)
o Linceu libera para o Atlas, as severidades altas primeiro.

Página: `http://127.0.0.1:3050/linceu` · Código: `gateway/linceu.py`, `gateway/linceu_painel.py` ·
Agenda: `launchd/com.flose.gateway-linceu.plist` · Log: `logs/linceu.log` · Estado: `kv` `linceu_bugs`/`linceu_estado`.

```
python -m gateway.linceu cacar --ver              # mostra os cards sem gravar
python -m gateway.linceu cacar --frentes socrates,agentes
python -m gateway.linceu liberar
```
