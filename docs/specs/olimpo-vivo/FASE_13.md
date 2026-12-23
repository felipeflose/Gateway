# Fase 13: Íris, a mensageira

## Imagem
O pacote de imagens não traz a Íris (ver `FASE_0_INVENTARIO.md`, item 2). Ela é um desenho próprio em `iris.js`, com os traços que o sistema já usa em `painel-anim/src/mito/iris`: manto violeta, cabelo dourado, diadema e túnica clara. Nenhuma outra figura do pacote foi usada com o nome dela. Se chegar um retrato, a troca é em `window.Iris.figura()`.

## Conversar (`conversa.js`)
De baixo para cima: Felipe escreve, Íris no centro (36vh), o panteão em arco. Quem tem conversa direta fica perto do meio.

| O que acontece | O que se vê |
|---|---|
| Felipe digita | Íris inclina e escuta; volta 2,5 s depois da última tecla |
| Mensagem enviada | ela voa, pulso até o destinatário, segundos de espera contando |
| Resposta chegou | pulso do agente até ela e o pergaminho abre; se o Olimpo acionou alguém, outro pulso vai até esse agente |
| Mensagem por outro canal | Olimpo: o log avisa e o histórico é relido. Semideus: releitura a cada 10 s |
| Agente escolhido | linha luminosa de Íris até ele |

- Parada, ela mostra o estado real de `/v1/admin/iris`.
- Selo "Ao vivo" no pergaminho: fala que chegou com a tela aberta, nos últimos 2 min. Histórico leva só a hora.
- Guardião sem canal continua dizendo isso e oferecendo o Olimpo.

## Ômega (`omega_cena.js`)
Íris saiu do texto da faixa de cima e virou nó entre Felipe e o anel dos guardiões, com a ponte de arco-íris e a conta de cards. Card novo entre duas leituras vira um pulso de Felipe até ela.
