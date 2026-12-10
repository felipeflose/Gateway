# Rotina de melhoria do Gateway — toda terça, na janela de manutenção

Pedido do Felipe (28/11/2026): "todo sábado dentro da janela você vai olhar o que tem de novo lá no épico do
investigador, ver o que serve e o que não serve, e vai ajustar. Pode fazer reinício, tudo que for necessário pra
poder tudo funcionar."

- **Janela**: terça 04:00 até 07:00 (Brasília; Felipe, 08/12/2026: a do fim de semana se perdia). Nela não se gera
  vídeo. A rotina roda na terça às 05:00 (o Investigador aplica as dele às 04:00).
- **Quem faz o Falador** é outra rotina (`~/Falador/sdlc/PLAYBOOK.md`, job `com.flose.falador-janela-melhoria`).
  Esta aqui cuida do **Gateway** (`~/Gateway`) e do que é comum às apps (fila, catálogo, WhatsApp, Jira, disco, memória).
- Regras do código: `~/Gateway/CLAUDE.md`. Leia antes de mexer.

## 1. Conferir a janela
`date`. Se não for terça entre 04:00 e 07:00, pare sem mexer em nada. Às 06:45 pare de começar coisa nova.

## 2. Saúde do Gateway antes de tudo
- `curl -s 127.0.0.1:3050/health`, `curl -s 127.0.0.1:3051/status` (WhatsApp).
- Testes: `cd ~/Gateway && .venv/bin/python -m pytest -q tests`. Anote quantos passam (é a linha de base).
- Auditoria dos últimos 7 dias, para achar o problema da semana (script Python com `from gateway import db`):
  `select module, action, app, error, count(*) from audit_events where ts > now-7d and status in ('error','failed','denied') group by ...`.
  O que mais falha é candidato a melhoria, mesmo que o Investigador não tenha falado dele.
- `logs/gateway.log`: tracebacks novos (`grep -c Traceback`).

## 3. Coletar o que o Investigador trouxe
- Pelo Gateway: `GET /v1/jira/fontes` (admin) → épico do Investigador (hoje KAN-24).
- No Jira (site feelipflose.atlassian.net, conector Atlassian), só leitura:
  `project = KAN AND parent = KAN-24 AND created >= -7d` e os épicos novos com label `investigador`.
  Leia inteiros os cards "Pedido:", "Análise:" e "Oportunidade:" (a conclusão "é real / nas nossas apps" está lá).
- Pule o que já foi triado: procure cards de triagem anteriores (`parent = KAN-1 AND summary ~ "triagem"`) e a
  triagem do Falador da semana (`labels = "janela-<semana>"`).

## 4. Triagem (serve para o Gateway?)
Para cada item: serve? em qual arquivo? valor, risco, esforço. Só entra o que é pequeno, reversível e testável hoje.
Nunca entra: executar trade ou mexer com dinheiro; criar conta, aceitar termos, instalar pacote de fonte não confiável;
mandar dado do Felipe para fora; tirar proteção (fila, guardião de memória, faxineiro, pins, realpath).
Ideia boa mas grande vira card "para o Felipe decidir", sem implementar.

## 5. Aplicar
- Antes de editar, `git -C ~/Gateway status`: arquivo modificado por outra sessão → não mexa, registre como bloqueado.
- Mudança mínima + teste que falha sem ela. Rode a suíte inteira. Teste vermelho que antes passava = desfaça a mudança.
- Não faça commit nem push (decisão do Felipe), a não ser que ele tenha pedido.

## 6. Reiniciar e conferir
- Espere `GET /v1/admin/ocioso` (admin, token lido de `config.env("ADMIN_TOKEN")`, nunca impresso) dar
  `{"ocioso": true}`; então `launchctl kickstart -k gui/$UID/com.flose.gateway`. Espere até 30 min; se não ficar
  ocioso, não force: registre que ficou para a próxima terça.
- Depois: `/health`, a rota que mudou, `/v1/jira/fontes`, e um minuto de auditoria sem falha nova.
- Se mexeu em código de outra app (raro; só com motivo forte), reinicie essa app só se estiver ociosa
  (Falador: `GET 127.0.0.1:8051/api/pipeline/status` com `busy=false` e Copa sem rodar).

## 7. Registrar no Jira
Um card no épico do Gateway (KAN-1): "Gateway: melhoria da janela de terça <dd/mm>", com:
saúde (testes antes/depois, falhas da semana), triagem (aplicado / não serve com motivo / para o Felipe decidir,
sempre com as chaves KAN do Investigador), arquivos mudados, como foi conferido no ar. Status "Concluído".

## 8. Fechar
Sem aviso no WhatsApp (o grupo admin é só para problema que pede ação). Se algo ficou quebrado e você não conseguiu
consertar, aí sim: `POST /v1/whatsapp/admin-notice` com uma frase.
