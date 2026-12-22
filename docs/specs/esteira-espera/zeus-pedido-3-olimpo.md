# Zeus atende pedido, parte 3: o Olimpo leva o pedido ao Zeus (22/12/2026)

**Espera:** só vai para a caixa depois que `zeus-pedido-2-atender.md`, `zeus-haiku-1-liberar.md` e `zeus-haiku-2-julgar.md` forem aplicadas.
O Haiku julga o pedido pela necessidade (Felipe, 22/12/2026); só o aprovado é guardado.
O agente pede, com motivo, e o Zeus dá prioridade na fila de IA (Felipe, 22/12/2026: "Zeus precisa dar prioridade
quando um agente pede"). Hoje o Zeus só olha o placar do Sócrates e do Tártaro; o pedido feito no Olimpo às 19:52 de
22/12 ficou sem resposta dele. Pedido aprovado é prioridade máxima: vai ao -1, na frente até do 0, sem freio, por 6 h (Felipe, 22/12/2026: "esses
pedidos são prioridade máxima, passa por tudo").
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — pedido de prioridade no Olimpo
**Arquivos:** gateway/olimpo.py, tests/test_zeus_olimpo.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_zeus_olimpo.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/zeus-pedido-3-olimpo-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_zeus_olimpo.py','tests/test_zeus_pedido.py','tests/test_olimpo_arsenal.py']).returncode or (subprocess.run(['git','hash-object','tests/test_zeus_olimpo.py'],capture_output=True,text=True).stdout.strip()!='226a7e1c956782fb132304da15f3bed0dfbdfc98'))"`
**Nível:** junior
**O QUE:** Três trocas em `gateway/olimpo.py` (só EDITAR): "Zeus, … prioridade" passa pelo Haiku, guarda o pedido aprovado e responde pelo Zeus.
**ASSINATURA:** nenhuma função nova
**EXEMPLOS:**
- "Zeus, as provas do Prometeu podem passar na frente da esteira?" → ação `prioridade_zeus`, alvo `prometeu`; o Haiku aprova → pedido guardado
- o Haiku nega → nada guardado, e a resposta traz o porquê
- "Prometeu, rode a arena" → roda o Prometeu, como hoje
**CASOS-LIMITE:** texto com Zeus mas sem pedido de prioridade → segue como hoje
**PASSOS:** responda com estes três blocos `=== EDITAR ===`, iguais, e nada depois do último `=== fim ===`:

```
=== EDITAR gateway/olimpo.py ===
<<<<
    socrates,
)

log = logging.getLogger("gateway.olimpo")
====
    socrates,
    zeus_haiku,
    zeus_pedido,
)

log = logging.getLogger("gateway.olimpo")
>>>>
=== fim ===
=== EDITAR gateway/olimpo.py ===
<<<<
        return {"acao": "relatorio", "alvo": "olimpo", "motivo": "pedido vazio -> status geral"}
====
        return {"acao": "relatorio", "alvo": "olimpo", "motivo": "pedido vazio -> status geral"}
    quem_pede = zeus_pedido.agente_do_texto(low)
    if quem_pede:
        return {"acao": "prioridade_zeus", "alvo": quem_pede, "motivo": "pedido de prioridade ao Zeus"}
>>>>
=== fim ===
=== EDITAR gateway/olimpo.py ===
<<<<
    elif acao == "delegar_n2":
        d = atlas.criar_delegacao(
====
    elif acao == "prioridade_zeus":
        resultado_exec = zeus_haiku.julgar(alvo, msg)
        if resultado_exec["aprova"]:
            ate = time.strftime("%d/%m %H:%M", time.localtime(zeus_pedido.pedir(alvo, msg)["ate"]))
            resposta = f"⚡ **Zeus** deu prioridade máxima na fila a `{alvo}` até {ate}. Motivo: {resultado_exec['porque']}"
        else:
            resposta = f"⚡ **Zeus** não deu prioridade a `{alvo}`. Motivo: {resultado_exec['porque']}"

    elif acao == "delegar_n2":
        d = atlas.criar_delegacao(
>>>>
=== fim ===
```
**NÃO FAÇA:** não mande o arquivo inteiro; não mude outra linha; não escreva o arquivo de teste.
