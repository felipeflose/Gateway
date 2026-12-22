# Esteira não abandona pedido na fila (22/12/2026)

Medido em 22/12/2026 (06:30): desde 21/12 08:51 nenhum card passou. Os pedidos `sdlc` (prioridade 5) esperam
80–160 min na fila, atrás de vídeos, Hércules, Prometeu e Odisseu (P0/P1). `pedir()` espera bloqueado 30 min, o socket
estoura ("timed out"), o card vira `infra_adiada` e o worker manda outro pedido igual 32 min depois. O antigo fica
órfão: roda horas depois e ninguém lê a resposta (4 órfãos na fila às 06:30; KAN-2373 com 191 comentários).
Com prioridade 3 (igual ao Investigador) a espera medida foi de 4 min.

Provado em 22/12/2026 numa cópia: hoje o teste dá 6 falhas; com os cinco blocos abaixo, 27 passam.
Ensaio com o `qwen2.5-coder:7b`: com a âncora `def pedir(...) -> str:` ele seguiu escrevendo um corpo novo para
`pedir` (âncora trocada pelo fim de `_eh_erro_infra`). A segunda rodada foi bloqueada antes de rodar.
**Ovo e galinha:** a esteira não consegue entregar este card sozinha, porque é o defeito dela que segura o pedido.
Precisa de uma rodada com prioridade alta, pedida pelo operador, ou de o operador aplicar os blocos.

## Parte 1 — pedir sem bloquear e acompanhar a tarefa

**Arquivos:** gateway/sdlc_parte.py, tests/test_sdlc_espera_fila.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_sdlc_espera_fila.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/espera-fila-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_sdlc_espera_fila.py','tests/test_sdlc_parte.py','tests/test_sdlc_perfil_parte.py','tests/test_sdlc_num_predict.py','tests/test_sdlc_estrutura.py']).returncode or (subprocess.run(['git','hash-object','tests/test_sdlc_espera_fila.py'],capture_output=True,text=True).stdout.strip()!='0ba66c8e08f43878f7762e4b7f9be53f41345816'))"`
**Nível:** pleno
**O QUE:** `pedir()` manda o pedido com `wait: False`, acompanha a tarefa até ela acabar e, se passar de `PRAZO_FILA_S`, cancela a tarefa antes de desistir.
**ASSINATURA:** `_prioridade()` → int; `_acompanhar(task_id, headers)` → texto da resposta (ou levanta `InfraFilaErro`)
**EXEMPLOS:**
- POST devolve `{"task_id": "ai_x", "status": "queued"}`; GETs devolvem queued, running, completed com `"response": "CODIGO"` → `pedir` devolve `"CODIGO"`
- banco sem `ai_category_priorities` → `"priority": 3`; com `{"sdlc": 2}` → `"priority": 2`
- GET devolve `{"status": "cancelled", "error": "Cérbero: tarefa zumbi"}` → levanta `InfraFilaErro`
- GET devolve `{"status": "failed", "error": "modelo devolveu lixo"}` → devolve `"(a fila falhou: modelo devolveu lixo)"`
**CASOS-LIMITE:** GET com `URLError` → espera 10 s e consulta de novo (não desiste); POST que já traz `"response"` → devolve direto (como hoje)
**PASSOS:** o arquivo `gateway/sdlc_parte.py` é grande: responda SÓ com estes cinco blocos EDITAR, copiados como estão (o trecho entre `<<<<` e `====` existe hoje no arquivo, igual). Cada bloco termina em `>>>>` e `=== fim ===`: não escreva nada depois do último `=== fim ===` e não reescreva o corpo de `pedir`.

=== EDITAR gateway/sdlc_parte.py ===
<<<<
from . import config, sdlc, sdlc_selo, sdlc_perfil
====
from . import config, sdlc, sdlc_selo, sdlc_perfil, db
>>>>
=== fim ===

=== EDITAR gateway/sdlc_parte.py ===
<<<<
    low = (msg or "").lower()
    return any(h in low for h in _INFRA_HINTS)
====
    low = (msg or "").lower()
    return any(h in low for h in _INFRA_HINTS)


PRAZO_FILA_S = 3 * 3600
PRIORIDADE_PADRAO = 3


def _prioridade() -> int:
    try:
        return int((db.kv_get("ai_category_priorities", {}) or {}).get("sdlc", PRIORIDADE_PADRAO))
    except Exception:
        return PRIORIDADE_PADRAO


def _acompanhar(task_id, headers) -> str:
    url = f"http://127.0.0.1:3050/v1/ai/tasks/{task_id}"
    auth = {"Authorization": headers["Authorization"]}
    for _ in range(int(PRAZO_FILA_S // 10) + 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=auth), timeout=30) as r:
                t = json.load(r)
        except (urllib.error.URLError, TimeoutError, OSError):
            time.sleep(10)
            continue
        st = t.get("status")
        if st == "completed":
            return t.get("response", "")
        if st == "cancelled":
            raise InfraFilaErro(str(t.get("error") or "tarefa cancelada na fila")[:400])
        if st == "failed":
            msg = str(t.get("error") or "falhou")[:400]
            if _eh_erro_infra(msg):
                raise InfraFilaErro(msg)
            return f"(a fila falhou: {msg})"
        time.sleep(10)
    try:
        urllib.request.urlopen(urllib.request.Request(url, headers=auth, method="DELETE"), timeout=5)
    except Exception:
        pass
    raise InfraFilaErro(f"esperou {PRAZO_FILA_S} s na fila sem a vez (tarefa {task_id} cancelada)")
>>>>
=== fim ===

=== EDITAR gateway/sdlc_parte.py ===
<<<<
        "priority": 5,
        "wait": True,
====
        "priority": _prioridade(),
        "wait": False,
>>>>
=== fim ===

=== EDITAR gateway/sdlc_parte.py ===
<<<<
            body_resp = json.load(response)
====
            body_resp = json.load(response)
            if "response" not in body_resp and body_resp.get("task_id"):
                return _acompanhar(body_resp["task_id"], headers)
>>>>
=== fim ===

=== EDITAR gateway/sdlc_parte.py ===
<<<<
    except (urllib.error.URLError, TimeoutError) as e:
====
    except InfraFilaErro:
        raise
    except (urllib.error.URLError, TimeoutError) as e:
>>>>
=== fim ===

**NÃO FAÇA:** não mexa em `montar`, `rodar`, `_eh_erro_infra`, `_INFRA_HINTS` nem no cálculo de `num_predict`; não use `while`; não mude o tratamento do `HTTPError` (o 504 continua cancelando a tarefa); não toque em outro arquivo.
