# Animações: specs e plano

Cópias para consulta. Os originais ficam em `docs/specs/` (de onde a esteira lê).

## Organização do código de animação (ordem de execução)
1. `anim-1-executor.md`: cria `painel-anim/testar.sh`, o executor de testes no lugar certo.
2. `anim-2-remover-v2.md` (depende da 1): remove a cena v2 (`painel-anim/src/esteira/`, `esteira_anim.js`) e aponta a checagem de maturidade para `mito_anim.js`.

## Esteira ao Vivo (Atlas)
- `ESTEIRA_ANIM_V2.md`: histórico da animação da esteira (10/12/2026), já substituída pela cena do palco.
- `atlas-origem-1-dados.md` (depende da `anim-1`): campo `origem` na cena (quem pediu o card e quem o criou). Sem efeito visual.
- `atlas-origem-2-visual.md` (depende da 1): o Atlas espera e mostra o selo "PEDIDO DE CARD".

## Olimpo Vivo
- `olimpo-vivo/FASE_0_INVENTARIO.md`, `FASE_6_VERIFICACAO.md`, `FASE_7.md` (animações lidas dos endpoints), `FASE_8.md` (cada tela vira cena do tamanho da janela).
