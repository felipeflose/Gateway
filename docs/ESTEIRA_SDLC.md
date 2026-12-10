# Esteira SDLC com IA local (Felipe, 08/12/2026)

> "Você precisa ter uma esteira SDLC, usando IAs locais para code. O Claude só gera a spec e os modelos precisam
> fazer tudo."

## Quem faz o quê
- **Claude**: entende o pedido do Felipe e escreve a **spec** e o **card do Jira**. Não escreve o código.
- **Modelos locais, pela fila do Gateway**:
  1. o **coder** (o melhor de código pela ficha técnica/garimpo; hoje `qwen2.5-coder:7b`) escreve o teste e o código;
  2. o **sandbox** roda os testes;
  3. o coder corrige até passar, com no máximo 3 voltas;
  4. o **revisor** (outro modelo) confere o diff contra a spec.
- **Gateway**: move o card, registra tudo na auditoria e reinicia o que mudou.
  Se não passar, devolve o card com o erro para o Claude refazer a spec, menor ou mais clara.

## Card do Jira (filho do épico da app)
- **Título**: verbo + o quê (ex.: "Reconectar o WhatsApp quando o socket fica mudo").
- **Labels**: `sdlc`, o nome da app. Quando a spec estiver pronta, também `pronto-para-ia`.
- **Descrição**, nesta ordem:
  - **Pedido**: as palavras do Felipe, entre aspas, e a data.
  - **Spec**: o caminho do arquivo (`docs/specs/KAN-xxx.md`).
  - **Aceite**: o comando de teste que falha antes e passa depois.
  - **Arquivos**: os caminhos que podem ser tocados. Nada fora deles.
- **Status**:
  - A fazer;
  - Em andamento (o modelo pegou);
  - Em revisão (testes passaram e o revisor está olhando);
  - Concluído.
  - Falhou → volta para A fazer, com o motivo num comentário.

## Spec (`docs/specs/KAN-xxx.md` no repositório da app)
Pequena o bastante para um modelo de 7B: até 3 arquivos e cerca de 150 linhas de mudança. Se passar disso, divida em
mais cards.

```
# KAN-xxx — <título>
## Objetivo            (1–3 linhas: o problema e o resultado esperado)
## Comportamento       (entradas → saídas, com 1–3 exemplos concretos)
## Onde mudar          (arquivo:função de cada mudança; o que NÃO tocar)
## Teste               (o código do teste que deve falhar antes, completo, e o arquivo onde ele fica)
## Rodar               (o comando exato, ex.: .venv/bin/python -m pytest -q tests/test_x.py)
## Regras              (as leis do CLAUDE.md da app que valem aqui)
## Pronto quando       (lista verificável)
```

## Regras da esteira
- Tudo que é modelo passa pela fila do Gateway, com prioridade de fundo (P4/P5): cede a vez a vídeo.
- O código vai para um branch/worktree, nunca direto no `main`. Commit e merge só com o OK do Felipe.
- Sem segredo na spec, nem no prompt, nem no log.

## Checklist da spec (cada item nasceu de um erro de modelo local no bootstrap de 09/12/2026)
Quando o modelo erra, a spec estava errada ou faltava algo. Antes de pôr `pronto-para-ia`, a spec tem:
1. **Teste pronto e completo**, que o coder não escreve. (Sem isso, o modelo escreveu um teste que não testava nada.)
2. **Assinaturas exatas** das funções que ele vai usar, com tipos e retorno. (Ele chamou `preparar` com 3 argumentos.)
3. **Cabeçalho de imports** pronto para copiar. (Esqueceu `Path`.)
4. **Passo a passo de cada laço**, só com `for`, sem `while`. (Um `while` travou os testes 3 vezes.)
5. **Bordas explícitas:** `\n` no fim, `None`, vazio, nome do campo. (Sobrou um `\n`.)
6. **Formato exato da entrada externa:** cabeçalhos HTTP, chaves do JSON, tipo dos argumentos (caminho ou texto).
   (Faltou `Content-Type`; passou o caminho no lugar do texto.)
7. **Regex escrita na spec**, com o caso que não pode cortar. (`---` no meio cortou a parte.)
8. **O que não pode:** `os.system`, `git checkout`, escrever fora do worktree, engolir exceção calado.
9. **Arquivo grande:** só EDITAR com o trecho exato; arquivo novo e pequeno sempre que der.
10. **Um teste por comportamento**, inclusive a linha de comando.
