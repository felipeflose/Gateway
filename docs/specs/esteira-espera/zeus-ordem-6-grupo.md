# Resposta no grupo admin (24/12/2026)

**Depois de:** `zeus-ordem-4-libera.md`

Felipe (24/12/2026): o Zeus autoriza tudo e aciona o Felipe o mínimo possível. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — Resposta no grupo admin
**Arquivos:** gateway/whatsapp.py, tests/test_zeus_grupo.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/zeus_libera.py && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_zeus_grupo.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/zeus-ordem-6-grupo-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_zeus_grupo.py']).returncode or (subprocess.run(['git','hash-object','tests/test_zeus_grupo.py'],capture_output=True,text=True).stdout.strip()!='f78e50d2ca418f8184959a1c2e5343339445883a'))"`
**Nível:** pleno
**O QUE:** Em `inbound`, mensagem do grupo admin com ordem ao Zeus é tratada ali.
**ASSINATURA:** `inbound(...)` não muda; com ordem, devolve `{"routed": 0, "zeus": True}`.
**EXEMPLOS:**
- grupo admin, "Zeus libera argos" → liberado e o grupo recebe a confirmação
- outro grupo, mesma frase → nada muda
**CASOS-LIMITE:** mensagem sem texto (foto, áudio) → segue como hoje
**PASSOS:**
1. Faça só esta troca:
=== EDITAR gateway/whatsapp.py ===
<<<<
    message = unwrap(raw.get("message") or {})
    mtype = msg_type(raw.get("message") or {})
====
    message = unwrap(raw.get("message") or {})
    mtype = msg_type(raw.get("message") or {})
    if chat == admin_group():
        from . import zeus_libera
        resposta = zeus_libera.ouvir(message.get("conversation") or (message.get("extendedTextMessage") or {}).get("text"))
        if resposta:
            notify_admin(resposta, key=f"zeus-libera:{mid}")
            return {"routed": 0, "zeus": True}
>>>>
=== fim ===
**NÃO FAÇA:** não mexa em outra função de `whatsapp.py`.
