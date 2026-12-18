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
11. **EDITAR copiado letra por letra, com a linha inteira no trecho antigo.** O modelo não vê arquivo grande e inventa o
    trecho. (Na Parte 18, o 3b reescreveu o `ai_queue.py` de 1221 para 12 linhas; a Parte 20 barra arquivo que encolhe.)
12. **Só os arquivos que ele edita vão no prompt.** Arquivo só de consulta não entra: o que ele precisa saber vai
    dentro da spec. (Na Parte 25 mandei o `panel.html` junto. O prompt foi a 51 mil caracteres e o 7b copiou um
    pedaço do painel em vez do pedido.)
13. **O teste confere a estrutura, não só a presença:** contar `<main>`/`</main>`, o tamanho mínimo do arquivo e que o
    resto continua inteiro. (Na Parte 8, a tela foi regravada inteira e o teste fraco passou.)

14. **Nomes parecidos ganham aviso.** Quando dois campos quase iguais convivem (`voltas` do card e `volta` da parte), a spec diz que são diferentes de propósito. (Na Parte 29 o 7b "padronizou" e a métrica deu 0.)
15. **Cada parte termina com `---`.** A ferramenta corta a parte nesse separador. (Esqueci da Parte 24 à 33: cada prompt
    levava todas as partes seguintes, chegou a 67 mil caracteres, e os modelos misturaram as partes.)
16. **Arquivo de linhas longas também é grande.** O `panel.html` tem 254 linhas e 60 mil caracteres. Passe-o em
    `--grandes` (só EDITAR), senão ele vai inteiro no prompt.
17. **Zero não é vazio.** Filtro de campo numérico usa `is not None`, não `if x`. (Na Parte 29 a spec filtrava
    `inicio` com `e.get(...)`, e o teste com `inicio: 0` derrubou a entrega certa do 7b. O erro era meu.)
18. **Não escreva o código na spec.** Spec diz o quê, os textos exatos, as âncoras (código que JÁ existe) e o teste.
    Código novo pronto na spec quer dizer que o Claude programou e o modelo só copiou: gasta a cota do Felipe duas
    vezes e não conta no ROI (selo "copiado", Parte 45). A partir da Parte 45 é a regra.
19. **Uma resposta cabe em ~6 mil caracteres** (num_predict 2.500). Arquivo novo maior que isso nasce em partes.
    (A Parte 32 pedia 12 mil e o 7b era cortado no meio; 2 falhas, 21 min de fila, culpa minha.)
20. **Pedido enxuto: até ~15 mil caracteres.** A fila aumenta a janela sozinha, mas o modelo pequeno se perde em pedido
    longo. Parte de cópia com âncora manda os arquivos em `--grandes` (sem conteúdo). (Parte 35: pedido de 22,9 mil;
    o 7b devolveu 680 caracteres com código inventado; 3 modelos falharam, culpa minha.)
21. **Mudou o formato do resultado? Ache os testes antigos que comparam o dicionário inteiro** (`assert res == {...}`)
    e troque por comparação das chaves que importam, na mesma parte. (Parte 35 acrescentou `nivel` e `modelo`; dois
    testes antigos com `==` derrubaram a entrega certa do 7b.)
22. **Código que fala com outro robô confunde o modelo.** Texto como "Devolva {...}" ou "responda só JSON" dentro do
    código vira ordem para o coder, que responde em JSON. Avise que é texto do robô e ponha esse código numa parte
    pequena, só dele. Não misture arquivo novo inteiro com EDITAR em arquivo grande na mesma parte. (Parte 37.)
23. **Parte sem código pronto = 1 arquivo e formato fechado.** Arquivo pequeno (até ~4 mil): peça o arquivo inteiro.
    Arquivo grande: peça N blocos EDITAR e dê o trecho ATUAL de cada um na spec (é código que já existe, não código
    novo). Formato livre em vários arquivos faz o 7b pôr o código novo no lado `<<<<`. (Parte 45.)
24. **`--grandes` só para cópia.** Quando o modelo escreve código, ele precisa VER o arquivo (até ~7 mil vai inteiro).
    Sem ver, o 7b reinventa a função inteira. E diga o que NÃO muda (regra que já existe, o resto da função). (55, 45.)
25. **Placeholder é lido ao pé da letra.** "`=== caminho ===`" virou a string "caminho". Dê exemplo real ao lado.
26. **Quando o modelo escreve código, peça o arquivo inteiro.** EDITAR fica só para cópia com âncora. O 7b, escrevendo,
    esquece o `====` (igual à pesquisa do aider). Por isso a resposta cabe 4096 tokens (Parte 58).
27. **"A resposta nunca é JSON" fica no cabeçalho da spec**, que vai em todo pedido: arquivo com JSON (fila, Jira)
    faz o 7b responder `{"response": ...}`.
31. **Molde único do card + skill do coder** (Felipe, 10/12: "padroniza"). O card sempre tem ARQUIVOS, ACEITE,
    NÍVEL, O QUE, ASSINATURA, EXEMPLOS, CASOS-LIMITE, PASSOS, NÃO FAÇA; o coder recebe `docs/sdlc/SKILL_CODER.md`
    na frente e responde só com arquivos inteiros. Ensaio: 1.5b, 3b e 7b passaram as 2 tarefas do `esteira-demo` de
    primeira (antes, a mesma demanda em prosa nem chegou a rodar). Molde para o Claude: skill `spec-sdlc`.
29. **Arquivo grande: âncora descartável.** Mudar um arquivo grande pede 3 partes: (1) cola copiada que põe uma
    linha-marca, (2) o modelo SUBSTITUI a marca (a spec dá literalmente as primeiras linhas da resposta, com a marca e
    o `====`), (3) cola que liga. Nunca "repita a âncora no ====" e nunca âncora que é pedaço de linha. O teste da
    marca é temporário: sai depois que a parte (2) passa. (Partes 51/52/48/50, 72 a 76.)
30. **A ferramenta perdoa a embalagem** (60, 65, 68, 70): JSON, crases, EDITAR de arquivo novo, espaços na âncora,
    `>>>`/`>>>> `, `>>>>` no lugar de `====`, `>>>>` esquecido. Resposta sem bloco vira erro explicado (69).
28. **O 14b tem teto de 8192 tokens na GPU** (pedido + resposta de 4096). Pedido acima de ~11 mil caracteres é
    recusado pela fila e o tech lead some sem aviso. Lógica nova vai num arquivo NOVO e pequeno (o modelo escreve
    inteiro); no arquivo grande entra só a cola, copiada com âncora. (Partes 55/59, 56.)
32. **Âncora que outra parte põe: a marca tem de estar no arquivo real antes da parte que a usa.** A Parte 48 (cartões
    no `panel.html`), a 50 (cartão da nota) e a 52 (função `cenario` no `esteira.js`) partem de marcas que as Partes
    75, 76 e 73 colocam. Nas rodadas registradas, as três caíram em "trecho não encontrado" nas 2 voltas (partes
    48, 50, 52; a 50 e a 52 passaram depois, na volta 1 de uma nova rodada). Hoje `grep` por `PERFIS:`, `NOTA:` e `CENARIO2` em `gateway/panel.html` e
    `gateway/static/esteira.js` dá zero. Antes de mandar uma parte de cola, confira com `grep` que a marca existe no
    arquivo do repositório. Se não existe, aplique antes a parte que a põe, nunca a parte que depende dela.
33. **O teste não é tarefa do modelo: o Aceite traz o teste.** O worker cria o worktree do HEAD do checkout
    principal, então teste de outra branch não chega. Grave o teste como objeto do git
    (`git hash-object -w teste.py` e `git update-ref refs/sdlc/<KAN>-teste <blob>`) e comece o Aceite com
    `git cat-file -p refs/sdlc/<KAN>-teste > tests/x.py && pytest ... && test "$(git hash-object tests/x.py)" = <blob>`.
    O modelo só escreve o código e o teste não pode ser afrouxado. (A técnica vale; a prova antiga, o KAN-2003, não:
    naquelas 4 voltas os modelos nunca receberam o card, ver item 35.)
34. **O Aceite cabe numa linha só.** `sdlc_quebrar.tarefas` e `sdlc._campo` leem o campo até o fim da linha: um
    `python3 -c "` com o código nas linhas de baixo vira só `python3 -c "`, e o shell responde `unexpected EOF while
    looking for matching`. Nenhum modelo passa, porque o comando nem roda. Verificação de várias linhas vai num
    arquivo de teste, e o Aceite chama `pytest -q tests/test_x.py` (o teste chega como no item 33). Antes de mandar,
    rode o Aceite copiado do card: ele tem de falhar por causa do código, não do shell. (Investigador
    `fix-filtro-veredito-testes.md`, 13/12: 6 cards, KAN-1899, 1903, 1915, 1923, 1928 e 1938; 34 falhas, 216 min.)
35. **Antes de culpar a spec, confira se o modelo rodou.** Quando a fila não atende, `pedir()` devolve `(a fila falhou: …)`,
    nada é escrito e o Aceite roda assim mesmo: "file or directory not found" no teste novo, com ~670 s em toda volta.
    Veja em `ai_tasks` (categoria `sdlc`, no horário da volta): `started_at` vazio = ninguém leu o card. Aí não mude a
    spec nem mande de novo; espere a fila andar. Se a spec mudar e o card passar, essas falhas viram `falhas_claude`
    sem a spec ter culpa. (14 a 16/12: 27 cards, KAN-79 a 2004; 106 de 107 voltas sem nenhum pedido iniciado, ~1.200 min.)

## Como falar com cada modelo (pesquisa de 10/12/2026)
- **qwen2.5-coder 3b/7b:** são bons para copiar blocos prontos. Erram ao inventar o trecho antigo de um EDITAR. A
  comunidade (aider) diz que modelos locais pequenos quebram o formato de busca e troca e acertam mais com o
  arquivo inteiro. Por isso: em arquivo pequeno (≤300 linhas), a spec pode pedir o arquivo inteiro. Em arquivo grande,
  a spec traz o EDITAR pronto. Prompt curto: a qualidade cai quando o contexto incha.
- **qwen2.5-coder:14b:** é o melhor modelo local de código desta família nas medições do aider (formato "whole"
  maior que o do 7b). Lento (~130 s por resposta) e pesado (~9 GB). Por isso é o tech lead (Parte 27): aprova ou arruma
  depois que o teste passa, em vez de codar tudo.
- **Temperatura:** a Qwen recomenda 0,7 (top_p 0,8) no uso geral. Para copiar blocos, 0,2 é melhor. A escada sobe
  a temperatura a cada volta (0,2 → 0,6 → 0,9).
- **Auditor:** dá falso alarme quando a spec manda mudar algo (data no comentário, fechamento de tag). A auditoria é um
  aviso, não uma reprovação. Eu confiro no arquivo antes de mudar a spec.

## Time de modelos e microtarefas (Felipe, 10/12/2026)
Cada modelo é uma pessoa do time. Quanto menor, mais júnior, e a tarefa tem o tamanho de quem vai fazer.

| Nível | Quem (pela fila) | Tarefa | O que o card traz |
|---|---|---|---|
| júnior | coders ≤ ~1,5 GB (qwen2.5-coder 0.5b/1.5b/3b, deepseek-coder 1.3b, opencoder 1.5b, yi-coder 1.5b…) | 1 arquivo, 1 mudança, ≤ 40 linhas | o código quase pronto: EDITAR com trecho antigo e novo; o júnior só copia e encaixa |
| pleno | `qwen2.5-coder:7b` | 1–2 arquivos, ≤ 150 linhas | assinaturas, exemplos, teste pronto; o código ele escreve |
| sênior | `qwen2.5-coder:14b` (tech lead) | 2–3 arquivos, lógica nova | o comportamento, as bordas e o teste; o teste é o portão (ele não se aprova) |

**Fluxo sem volta:** o card começa no nível dele. Se falhar nas voltas, **sobe de nível sozinho** (júnior → pleno
→ sênior), sem voltar ao Jira. Teste passou → tech lead: **APROVADO ou ajusta e sobe** (não reprova). Aprovado →
merge, commit e card em Concluído. Só volta para "Tarefas pendentes" se o sênior falhar, e aí o defeito é da spec:
eu corrijo.

**Spec completa no repositório, microtarefa no Jira:** a demanda vira `docs/specs/<tema>.md` com o todo (objetivo,
desenho, decisões) e uma seção `## Tarefas`. Cada `### T<n> — <título>` traz Nível, Arquivos, Aceite e o bloco
de código do tamanho do nível. Uma ferramenta lê essa seção e cria um card por tarefa (filho do épico, na ordem, com
"depende de"). O `phi4:14b` é o gestor: confere se cada tarefa cabe no nível, sobe o nível quando não cabe, e cuida
da ordem e do status no Jira.

**Sistema gigante → Mac Mini de 16 GB:** uma demanda feita com modelo de 80B/32 GB é quebrada assim:
1. Mapa do sistema (módulos, dados, telas) na spec .md. Cada módulo é um épico.
2. Cada módulo em tarefas que caibam no contexto do nível: o júnior vê só o trecho que muda, o pleno vê ≤ 2
   arquivos pequenos, o sênior vê ≤ 3. Arquivo > 300 linhas ou > 20 mil caracteres nunca vai inteiro: só EDITAR.
3. Um modelo por vez na memória (a fila garante). O 14b é o maior que roda bem no Mac (~9 GB).
4. A ordem das tarefas segue as dependências (dados → lógica → API → tela), e cada merge deixa o sistema rodando.

**Métricas de controle (nota por épico):** nota = tarefas aprovadas sem subir de nível ÷ tarefas × 10. Com 10/10 a
spec está boa. Com 9/10 ou menos, olho a tarefa que subiu ou falhou e corrijo a spec (e o checklist acima ganha um
item). Também por nível e por modelo: % que passa de primeira. Um modelo júnior que fica abaixo de 50% sai do time.
