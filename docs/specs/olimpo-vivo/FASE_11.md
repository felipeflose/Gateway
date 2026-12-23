# Fase 11: sistema de design único

Pedido: todas as telas com o mesmo menu, tokens, tipografia, componentes e moldura; o Tártaro só troca valores.

## Contrato
- `gateway/static/olimpo/tokens.css` é a única definição de valores, menu, moldura e componentes. `olimpo_vivo.css` importa o arquivo e guarda só o que é de cada cena.
- Menu: barra de 56 px e faixa de submenu de 40 px, sempre as duas, em qualquer aba e largura. Selo AO VIVO e Sair na ponta direita da faixa; Conversar em bronze à direita da barra.
- Tema: `data-tema="escuro"` no `<html>` quando a aba é o Tártaro. O bloco só redefine cores e sombras (teste confere).
- Letra: 32, 24, 18, 14, 12 e 10 px; 13 px só no item do menu. Número grande em Cinzel 32 (24 no celular) com sombra de pedra.
- Rodapé de 64 px (`cenas.js`): `window.hud(aba, [[valor, rótulo, "bom"|"ruim", explicação]])` e o botão Registros, no mesmo canto. Valor nulo vira "sem dados ainda".
- Componentes: medalhão de 48 px com anel na cor do estado, pílula de estado, `window.barra(0..1)`, `window.hud`.
- Fila e Apps viraram cena: as abas do `panel.html` seguem iguais, embrulhadas por `vestirCenas()`; tabelas e cartões ficam em Registros.
- Troca de tela: fade de 300 ms; a tela anterior sai no clique.

## Exceções
- `#b08d57` tem contraste baixo como texto no mármore: texto em bronze usa `--destaque` (`#7A4D0E` no claro, `#ffd98a` no escuro).
- Panteão, Semideuses e a parede do Conversar mostram retratos em nicho, não medalhões. Felipe, no centro do Ômega, segue maior.
- As letras dentro das animações Remotion (Fila, Apps e palcos das abas) não seguem a escala: vêm dos pacotes compilados.

## Conflito com o main do Mac Mini
- `gateway/static/fila.js` e `mito_anim.js` são gerados e mudaram dos dois lados. Aqui voltaram à versão de `605405a`, a base comum: o merge fica com os do Mac Mini.
- `cenas.js` deixa cada pacote rodar com a própria versão do Remotion (o par de `605405a` é 4.0.549 e 4.0.542 e um derrubava o outro).
- As melhorias da fase 10 dentro das animações (um só Prometeu na fila, farol por app, letreiro sem corte) seguem em `painel-anim/src` e voltam à tela quando os dois pacotes forem recompilados com as fontes dos dois lados juntas.
