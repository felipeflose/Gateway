# Zeus atende pedido, parte 3: o Olimpo leva o pedido ao Zeus (22/12/2026)

**Espera:** só vai para a caixa depois que `zeus-pedido-1-guardar.md` e `zeus-pedido-2-atender.md` forem aplicadas.
O agente pede, com motivo, e o Zeus dá prioridade na fila de IA (Felipe, 22/12/2026: "Zeus precisa dar prioridade
quando um agente pede"). Hoje o Zeus só olha o placar do Sócrates e do Tártaro; o pedido feito no Olimpo às 19:52 de
22/12 ficou sem resposta dele. O pedido sobe ao 1 (o 0 continua do operador e do roteiro), vale 6 h e respeita os freios.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — pedido de prioridade no Olimpo
**Arquivos:** gateway/olimpo.py, tests/test_zeus_olimpo.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_zeus_olimpo.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/zeus-pedido-3-olimpo-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_zeus_olimpo.py','tests/test_zeus_pedido.py','tests/test_olimpo_arsenal.py']).returncode or (subprocess.run(['git','hash-object','tests/test_zeus_olimpo.py'],capture_output=True,text=True).stdout.strip()!='79709c31224c069a578471cdd0b4b5012487e830'))"`
**Nível:** junior
**O QUE:** Três trocas em `gateway/olimpo.py` (só EDITAR): "Zeus, … prioridade" guarda o pedido e responde pelo Zeus.
**ASSINATURA:** nenhuma função nova
**EXEMPLOS:**
- "Zeus, as provas do Prometeu podem passar na frente da esteira?" → ação `prioridade_zeus`, alvo `prometeu`, pedido guardado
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
        resultado_exec = zeus_pedido.pedir(alvo, msg)
        ate = time.strftime("%d/%m %H:%M", time.localtime(resultado_exec["ate"]))
        resposta = (f"⚡ **Zeus** deu prioridade 1 na fila a `{alvo}` até {ate}.\n"
                    "- Freios: não adianta se metade das tarefas dele falhar ou se já tiver 2 esperando.")

    elif acao == "delegar_n2":
        d = atlas.criar_delegacao(
>>>>
=== fim ===
```
**NÃO FAÇA:** não mande o arquivo inteiro; não mude outra linha; não escreva o arquivo de teste.
