# Esteira SDLC

A esteira saiu do Gateway em 22/12/2026 e mora no repo próprio **[sdlc](https://github.com/felipeflose/sdlc)** (`~/sdlc`).

- Como funciona: `~/sdlc/docs/ESTEIRA_SDLC.md`
- Skill do coder: `~/sdlc/docs/sdlc/SKILL_CODER.md`
- Skill de spec (fonte): `~/sdlc/skill/spec-sdlc/`

O Gateway continua rodando a esteira: instala o pacote (`requirements.txt`) e mantém `gateway/sdlc*.py` como
apelidos, para `from gateway import sdlc_laco` e `python -m gateway.sdlc_parte` seguirem valendo. Mudança no
motor é card do app `sdlc` (specs em `~/sdlc/docs/specs/esteira/`), não do Gateway. A tela (painel, animações)
continua no Gateway.
