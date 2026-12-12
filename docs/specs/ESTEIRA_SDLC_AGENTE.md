# Agente da esteira SDLC (KAN-1420 a KAN-1423)

Pedido do Felipe, 08/12/2026: "o claude só gera a spec e os modelos precisam fazer tudo". O padrão de card e de spec
está em `docs/ESTEIRA_SDLC.md`.

## Decisões (valem para todas as apps)
- **Git obrigatório**: toda app na esteira tem git, só local (sem remoto). O trabalho de cada card fica num worktree
  `~/.sdlc/<app>/<KAN-xxx>`, no branch `sdlc/KAN-xxx`. O merge no `main` só acontece com o OK do Felipe, pelo botão
  "aplicar" da aba SDLC.
- **Como a app pede**: basta o card filho do épico da app (o mesmo de `/v1/jira/fontes`) com a label `pronto-para-ia`
  e o status "Tarefas pendentes". O agente procura de 5 em 5 min. Não há rota nem mensagem.
- **Quem escreve o quê**: a app escreve a spec em `<app>/docs/specs/KAN-xxx.md`, commitada no `main`, e abre o card.
- **Manifesto**: a app declara no `gateway.app.json` o bloco
  `"sdlc": {"pasta": "~/Investigador", "testes": ".venv/bin/python -m pytest -q"}`.
  Sem esse bloco, o agente comenta no card "app sem bloco sdlc no manifesto" e não executa.
- **Modelos**:
  - coder = `provas_codigo.melhor("funcao")["model"]`, com reserva `qwen2.5-coder:7b`;
  - revisor = `provas_codigo.melhor("corrigir")["model"]`; se for o próprio coder, usa `qwen2.5:3b`;
  - tudo pela fila, `category="sdlc"`, prioridade 5.
- **Um card por vez** no Mac inteiro.

---


### Escada de modelos (Felipe, 09/12/2026)
- Não existe "o modelo da esteira". Qualquer modelo do Ollama serve; a fila baixa sob demanda.
- Quanto melhor a spec (passo a passo, assinaturas, teste pronto), menor o modelo que dá conta. A spec é escrita para
  o menor modelo possível.
- Cada card sobe uma **escada**: começa no menor e só sobe quando falha. Cada degrau tem 2 voltas. Lista padrão:
  `qwen2.5-coder:1.5b` → `qwen2.5-coder:3b` → `qwen2.5-coder:7b` → `phi4:14b` → `qwen2.5-coder:14b`.
  O card pode trocar a lista (campo `modelos:`).
- O revisor é sempre de outra família que o coder que escreveu.
- Cada execução grava qual degrau passou; com isso a ficha técnica aprende onde começar para cada tipo de card.

### Como responder (vale para TODA parte; lição de 10/12/2026)
- A resposta NUNCA é JSON e nunca vem dentro de `{"response": ...}`. O código que fala com a fila ou com o Jira tem
  JSON e "Devolva {...}": isso é texto do programa, não ordem para você.
- A resposta são só os blocos `=== caminho ===` … `=== fim ===` ou `=== EDITAR caminho ===` … `=== fim ===`, sem crases
  em volta e sem explicação.

## Parte 1 — KAN-1420: ler os cards prontos
### Objetivo
Achar os cards `pronto-para-ia` e transformar cada um em um dicionário que as outras partes usam.
### Comportamento
`cards_prontos(buscar=None) -> list[dict]`:
- Faz a busca com a JQL `labels = "pronto-para-ia" AND statusCategory = "To Do" ORDER BY created`.
- `buscar(jql)` devolve a lista crua de issues do Jira. Quando é None, usa a REST `/rest/api/3/search/jql` com
  `GATEWAY_JIRA_EMAIL` e `GATEWAY_JIRA_TOKEN`, como faz o `jira._via_token`.

Cada card vira:
`{"key", "app", "spec", "aceite", "arquivos": [...], "pedido"}`
- `app`: a label que não é `sdlc` nem `pronto-para-ia`.
- Os outros campos saem da descrição, das linhas `**Spec:**`, `**Aceite:**`, `**Arquivos:**` e `**Pedido:**`.
- `arquivos`: separados por vírgula, sem o "(novo)".

Card sem Spec, sem Aceite ou sem Arquivos vira `{"key", "erro": "falta <campo>"}`.

Detalhes que não podem errar:
- `issue["fields"]["labels"]` é uma lista de **strings** (ex.: `["sdlc", "investigador"]`), não de dicionários.
- `_campo(descricao, nome)`:
  - usa `re.search(rf"\*\*{nome}:\*\*\s*(.+)", descricao)` e devolve o grupo 1 sem espaços nas pontas, ou `None`;
  - no Aceite, tire as crases das pontas (`.strip("`")`).
- Arquivos: `[a.replace("(novo)", "").strip() for a in valor.split(",") if a.strip()]`.
- Descrição em ADF (um dict): junte recursivamente todo `"text"` dos nós `content`, com `"\n"` entre os parágrafos.
- A busca padrão faz `requests.get(base + "/rest/api/3/search/jql", params={"jql": jql, "fields": "labels,description"},
  auth=(email, token), timeout=30)`:
  - `base` = `os.environ.get("GATEWAY_JIRA_URL", "https://feelipflose.atlassian.net")`;
  - `email` e `token` vêm de `GATEWAY_JIRA_EMAIL` e `GATEWAY_JIRA_TOKEN`;
  - devolve `r.json()["issues"]`.

Exemplo: a descrição `**Arquivos:** app/x.py (novo), tests/test_x.py` dá `["app/x.py", "tests/test_x.py"]`.
### Onde mudar
`gateway/sdlc.py` (novo): `cards_prontos`, `_campo(descricao, nome)`. Não tocar em `gateway/jira.py`.
### Teste
Em `tests/test_sdlc_cards.py`:
```python
from gateway import sdlc

def _issue(key, labels, desc):
    return {"key": key, "fields": {"labels": labels, "description": desc}}

def test_cards_le_campos_e_aponta_o_que_falta():
    d = ("**Pedido:** \"x\"\n**Spec:** docs/specs/KAN-9.md\n**Aceite:** `pytest -q tests/t.py`\n"
         "**Arquivos:** app/x.py (novo), tests/t.py")
    cs = sdlc.cards_prontos(buscar=lambda jql: [_issue("KAN-9", ["sdlc", "investigador", "pronto-para-ia"], d),
                                                 _issue("KAN-8", ["sdlc", "falador", "pronto-para-ia"], "sem nada")])
    assert cs[0] == {"key": "KAN-9", "app": "investigador", "spec": "docs/specs/KAN-9.md",
                     "aceite": "pytest -q tests/t.py", "arquivos": ["app/x.py", "tests/t.py"], "pedido": "\"x\""}
    assert cs[1]["key"] == "KAN-8" and "falta" in cs[1]["erro"]
```
A descrição pode chegar em ADF (o JSON do Jira). Nesse caso, junte o texto dos nós antes de ler os campos.
### Rodar
`.venv/bin/python -m pytest -q tests/test_sdlc_cards.py`
### Pronto quando
- O teste passa.
- Nenhuma chamada real ao Jira nos testes.

---

## Parte 2 — KAN-1421: worktree por card e testes na sandbox
### Objetivo
Dar a cada card uma cópia isolada do código e rodar o teste do card sem tocar a pasta de verdade.
### Comportamento
- `preparar(pasta_app, key) -> Path`:
  - roda `git -C <pasta> worktree add -B sdlc/<key> ~/.sdlc/<app>/<key> main`;
  - se o worktree já existe, reaproveita;
  - pasta sem `.git` → `SdlcErro("app sem git")`.
- `testar(worktree, comando) -> {"ok", "saida", "segundos"}`:
  - roda o comando do Aceite dentro do worktree, com timeout de 600 s;
  - `saida` = os últimos 3000 caracteres de stdout + stderr;
  - `ok` = código de saída 0.
- `diff(worktree) -> str`: `git diff main` no worktree.
- `limpar(pasta_app, key)`: `git worktree remove --force` + `git branch -D sdlc/<key>`.
- **Só os arquivos permitidos**: `escrever(worktree, arquivos_permitidos, {caminho: conteudo})` recusa caminho fora da
  lista, com `..`, absoluto ou link simbólico.
Detalhes que não podem errar:
- No topo do módulo: `from pathlib import Path`, `import subprocess, os`,
  `RAIZ = Path.home() / ".sdlc"` e `class SdlcErro(Exception): pass`.
  Use sempre `RAIZ` lida na hora, porque o teste troca `sdlc.RAIZ`.
- O worktree fica em `RAIZ / Path(pasta_app).name / key`. Crie `RAIZ / nome` com `mkdir(parents=True, exist_ok=True)`.
  Para saber se tem git, veja se `Path(pasta_app) / ".git"` existe.
- `escrever(worktree, permitidos, arquivos)`: para cada `caminho, conteudo`:
  - recuse (`raise SdlcErro`) se `caminho not in permitidos`, se `os.path.isabs(caminho)` ou se `".." in Path(caminho).parts`;
  - faça `alvo = Path(worktree) / caminho`;
  - recuse se `alvo.is_symlink()`;
  - crie a pasta-mãe e faça `alvo.write_text(conteudo)`.
  - "a.py" com permitidos `["a.py"]` é PERMITIDO.
- `testar` roda com `subprocess.run(comando, shell=True, cwd=worktree, capture_output=True, text=True, timeout=600)`.
  Em `TimeoutExpired`, devolve `ok=False`.
- `diff(worktree)` = `subprocess.run(["git", "diff", "main"], cwd=worktree, ...)`.stdout. Arquivos novos não aparecem
  nesse diff, então rode antes `git add -A` no worktree.
- `limpar`: `git -C pasta_app worktree remove --force <w>` e depois `git -C pasta_app branch -D sdlc/<key>`, ignorando
  erro do branch.

### Onde mudar
`gateway/sdlc.py`: `preparar`, `testar`, `diff`, `limpar`, `escrever`, `SdlcErro`, `RAIZ`. Mantenha `cards_prontos` e
`_campo` da parte 1 como estão.
### Teste
Em `tests/test_sdlc_worktree.py`:
```python
import subprocess, pytest
from gateway import sdlc

def _repo(tmp_path):
    r = tmp_path / "app"; r.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(r)], check=True, capture_output=True)
    (r / "a.py").write_text("X = 1\n")
    subprocess.run(["git", "-C", str(r), "add", "."], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "i"],
                   check=True, capture_output=True)
    return r

def test_worktree_isola_testa_e_limpa(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    w = sdlc.preparar(r, "KAN-9")
    sdlc.escrever(w, ["a.py"], {"a.py": "X = 2\n"})
    assert (r / "a.py").read_text() == "X = 1\n"                  # a pasta de verdade não muda
    assert "+X = 2" in sdlc.diff(w)
    assert sdlc.testar(w, "python3 -c 'import a; assert a.X == 2'")["ok"] is True
    with pytest.raises(sdlc.SdlcErro):
        sdlc.escrever(w, ["a.py"], {"../fora.py": "x"})
    sdlc.limpar(r, "KAN-9")
    assert not w.exists()
```
### Rodar
`.venv/bin/python -m pytest -q tests/test_sdlc_worktree.py`
### Pronto quando
- O teste passa.
- Nada é escrito fora de `RAIZ` (padrão `~/.sdlc`) nem do worktree.

---

## Parte 3 — KAN-1422: coder escreve, testa e corrige; revisor aprova
### Objetivo
O laço que faz o trabalho de programador, só com modelo local.
### Comportamento
Arquivo NOVO `gateway/sdlc_laco.py` (não mexa em `gateway/sdlc.py`; importe dele: `from .sdlc import preparar, testar, diff, escrever, SdlcErro`).

`executar(card, pasta_app, perguntar) -> {"status", "voltas", "diff", "motivo"}`, em que
`perguntar(modelo, prompt) -> str` chama a fila. Nos testes, `perguntar` é falso.

1. `w = preparar(...)`. O prompt do coder leva:
   - a spec inteira (lida do worktree);
   - o conteúdo atual de cada arquivo permitido (vazio se for novo);
   - a regra "devolva cada arquivo inteiro entre linhas `=== caminho ===` e `=== fim ===`".
2. Lê os blocos da resposta, aplica com `escrever` e roda `testar`.
3. Se falhar, manda de volta ao coder a spec, os arquivos atuais e a saída do teste. São no máximo 3 voltas.
4. Se passar, pede ao revisor: a spec + o `diff` + "responda APROVADO ou REPROVADO: <motivo>".
5. Status final:
   - `"aprovado"`: testes ok + APROVADO;
   - `"reprovado"`: revisor recusou;
   - `"falhou"`: 3 voltas sem passar, ou resposta sem nenhum bloco válido.

`motivo` traz a última saída do teste ou a frase do revisor, com até 500 caracteres.

Cabeçalho obrigatório de `gateway/sdlc_laco.py` (copie igual):
```
import re
from pathlib import Path
from .sdlc import preparar, testar, diff, escrever, SdlcErro
from .sdlc_blocos import _blocos
```

Funções prontas em `gateway/sdlc.py` (só use, não reescreva), com as assinaturas exatas:
- `preparar(pasta_app, key) -> Path` (o worktree);
- `testar(worktree, comando) -> {"ok": bool, "saida": str, "segundos": float}`;
- `diff(worktree) -> str`;
- `escrever(worktree, permitidos: list, arquivos: dict)`;
- `class SdlcErro(Exception)`.

Detalhes que não podem errar (aprendidos no bootstrap):
- `_blocos(resposta, atuais)`: o código exato está logo abaixo.
- "Conteúdo atual" no prompt = o arquivo como estava no worktree ANTES da primeira volta, guardado numa variável.
  Nunca mande a tentativa quebrada como "atual": o modelo copia de volta.
- O erro de volta vai para o coder assim: "A sua última tentativa FALHOU. Erro: <últimos 3000 caracteres da saída>.
  Escreva os arquivos de novo, do zero."
- A cada volta, troque a temperatura (0.2, 0.6, 0.9). `perguntar` recebe `(modelo, prompt)`: a temperatura vai num
  terceiro parâmetro opcional `temperatura=0.2`, e o falso do teste aceita `lambda m, p, **k: ...`.
- `_blocos` NÃO é escrito aqui: importe `from .sdlc_blocos import _blocos` (Parte 7).
- `executar` é exatamente este laço (não devolva na primeira falha):
  ```
  w = preparar(pasta_app, card["key"]); spec = ...; coder, revisor = _modelos()
  base = {c: (w / c).read_text() if (w / c).exists() else "" for c in card["arquivos"]}   # guardado uma vez
  erro = ""
  for volta, temp in enumerate([0.2, 0.6, 0.9], start=1):
      resposta = perguntar(coder, _prompt_coder(spec, base, erro), temperatura=temp)
      try:
          escrever(w, card["arquivos"], _blocos(resposta, base))
      except SdlcErro as e:
          erro = str(e); continue
      t = testar(w, card["aceite"])
      if not t["ok"]:
          erro = t["saida"][-3000:]; continue
      d = diff(w)
      r = perguntar(revisor, _prompt_revisor(spec, d), temperatura=0.2)
      if r.strip().upper().startswith("APROVADO"):
          return {"status": "aprovado", "voltas": volta, "diff": d, "motivo": ""}
      return {"status": "reprovado", "voltas": volta, "diff": d, "motivo": r.strip()[:500]}
  return {"status": "falhou", "voltas": 3, "diff": "", "motivo": erro[:500]}
  ```
- Revisor aprova quando `resposta.strip().upper().startswith("APROVADO")`.
- Modelos: `_modelos()` devolve `(coder, revisor)` pela regra das Decisões. Em qualquer erro, devolve
  `("qwen2.5-coder:7b", "qwen2.5:3b")`.
- A spec vem de `(Path(w) / card["spec"]).read_text()`.
- Testes passam quando `testar(w, card["aceite"])["ok"]`.

### Onde mudar
`gateway/sdlc_laco.py` (novo): `executar`, `_blocos`, `_prompt_coder`, `_prompt_revisor`, `_modelos`. Não tocar em
`gateway/sdlc.py`.
### Teste
`tests/test_sdlc_executar.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import subprocess
from gateway import sdlc, sdlc_laco

M = "=" * 3      # o marcador dos blocos, montado aqui para não confundir o leitor de blocos


def _bloco(caminho, conteudo):
    return f"{M} {caminho} {M}\n{conteudo}{M} fim {M}"


def _repo(tmp_path):
    r = tmp_path / "app"; r.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(r)], check=True, capture_output=True)
    (r / "a.py").write_text("X = 1\n")
    (r / "docs/specs").mkdir(parents=True); (r / "docs/specs/KAN-9.md").write_text("X deve ser 3")
    subprocess.run(["git", "-C", str(r), "add", "."], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "i"],
                   check=True, capture_output=True)
    return r


CARD = {"key": "KAN-9", "app": "demo", "spec": "docs/specs/KAN-9.md",
        "aceite": "python3 -c 'import a; assert a.X == 3'", "arquivos": ["a.py"]}


def test_executar_corrige_na_segunda_volta_e_revisor_aprova(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    respostas = iter([_bloco("a.py", "X = 2\n"), _bloco("a.py", "X = 3\n"), "APROVADO"])
    res = sdlc_laco.executar(CARD, r, perguntar=lambda m, p, **k: next(respostas))
    assert res["status"] == "aprovado" and res["voltas"] == 2 and "+X = 3" in res["diff"]
    assert (r / "a.py").read_text() == "X = 1\n"                  # só o worktree mudou


def test_executar_falha_depois_de_3_voltas(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    res = sdlc_laco.executar(CARD, r, perguntar=lambda m, p, **k: _bloco("a.py", "X = 2\n"))
    assert res["status"] == "falhou" and res["voltas"] == 3


def test_revisor_reprova(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    respostas = iter([_bloco("a.py", "X = 3\n"), "REPROVADO: faltou comentário"])
    res = sdlc_laco.executar(CARD, r, perguntar=lambda m, p, **k: next(respostas))
    assert res["status"] == "reprovado" and "comentário" in res["motivo"]

```
### Rodar
`.venv/bin/python -m pytest -q tests/test_sdlc_executar.py`
### Pronto quando
- Os dois testes passam.
- O prompt nunca leva conteúdo de `.env` nem de arquivo fora da lista.

---

## Parte 4 — KAN-1423: o agente roda sozinho, mexe no Jira e aplica pelo botão

Arquivo NOVO `gateway/sdlc_agente.py` e uma edição pequena em `gateway/sdlc_painel.py`. Não mexa em mais nada.

### `gateway/sdlc_agente.py` — é exatamente isto (copie; só complete o que está marcado)
```
import os, json, time, threading, subprocess, base64, urllib.request
from pathlib import Path
from . import db, audit, registry, sdlc, sdlc_laco, sdlc_parte
from .sdlc import SdlcErro

INTERVALO = 300


class Jira:
    """Fala com o Jira de verdade. Token só por variável de ambiente; nunca imprimir."""
    def __init__(self):
        self.base = os.environ.get("GATEWAY_JIRA_URL", "https://feelipflose.atlassian.net")
        cred = f'{os.environ.get("GATEWAY_JIRA_EMAIL", "")}:{os.environ.get("GATEWAY_JIRA_TOKEN", "")}'
        self.cab = {"Authorization": "Basic " + base64.b64encode(cred.encode()).decode(),
                    "Content-Type": "application/json", "Accept": "application/json"}

    def _req(self, metodo, caminho, corpo=None):
        dados = json.dumps(corpo).encode() if corpo is not None else None
        req = urllib.request.Request(self.base + caminho, data=dados, headers=self.cab, method=metodo)
        with urllib.request.urlopen(req, timeout=30) as r:
            txt = r.read()
            return json.loads(txt) if txt else {}

    def mover(self, key, status):
        ts = self._req("GET", f"/rest/api/3/issue/{key}/transitions")["transitions"]
        t = next((t for t in ts if t["to"]["name"].lower() == status.lower()), None)
        if t:
            self._req("POST", f"/rest/api/3/issue/{key}/transitions", {"transition": {"id": t["id"]}})

    def comentar(self, key, texto):
        corpo = {"body": {"type": "doc", "version": 1, "content": [
            {"type": "paragraph", "content": [{"type": "text", "text": texto[:3000]}]}]}}
        self._req("POST", f"/rest/api/3/issue/{key}/comment", corpo)

    def tirar_label(self, key, label):
        self._req("PUT", f"/rest/api/3/issue/{key}", {"update": {"labels": [{"remove": label}]}})


def _pasta(app):
    a = registry.get(app)
    if not a or "sdlc" not in a["manifest"]:
        raise SdlcErro(f"app {app} sem bloco sdlc no manifesto")
    return Path(os.path.expanduser(a["manifest"]["sdlc"]["pasta"]))


def _salvar(ex):
    lista = [e for e in (db.kv_get("sdlc_execucoes") or []) if e["key"] != ex["key"]]
    db.kv_set("sdlc_execucoes", (lista + [ex])[-50:])


def _perguntar(modelo, prompt, temperatura=0.2, **_):
    return sdlc_parte.pedir(modelo, prompt, temperatura)


def _rodada(jira, cards=sdlc.cards_prontos):
    prontos = [c for c in cards() if not c.get("erro")]
    if not prontos:
        return None
    card = prontos[0]
    key = card["key"]
    try:                                        # app sem esteira configurada: pula SEM mexer no card (é de outra sessão)
        _pasta(card["app"])
        spec_ok = (_pasta(card["app"]) / card["spec"]).is_file()
    except SdlcErro:
        spec_ok = False
    if not spec_ok:
        audit.record("sdlc", "pulado", app=card.get("app"), target=key, status="pulado")
        return {"key": key, "status": "pulado"}
    jira.mover(key, "Em andamento")
    inicio = time.time()
    try:
        pasta = _pasta(card["app"])
        res = sdlc_laco.executar(card, pasta, _perguntar)
    except Exception as e:
        res = {"status": "falhou", "voltas": 0, "diff": "", "motivo": str(e)[:500]}
    ex = {"key": key, "app": card.get("app"), "status": res["status"], "voltas": res["voltas"],
          "motivo": res.get("motivo", ""), "diff": res.get("diff", "")[:20000], "inicio": inicio, "fim": time.time()}
    if ex["status"] == "aprovado":
        # COMPLETE: commit no worktree (sdlc.preparar(pasta, key) devolve o caminho dele):
        #   git -C <worktree> add -A
        #   git -C <worktree> -c user.name=esteira -c user.email=esteira@local commit -m "<key>: esteira sdlc"
        # (subprocess.run com check=True e capture_output=True)
        jira.mover(key, "Em revisão")
        jira.comentar(key, f"Esteira: aprovado em {ex['voltas']} volta(s). Falta clicar em aplicar.")
    else:
        jira.mover(key, "Tarefas pendentes")
        jira.tirar_label(key, "pronto-para-ia")
        jira.comentar(key, f"Esteira: {ex['status']}. Motivo: {ex['motivo']}")
    _salvar(ex)
    audit.record("sdlc", ex["status"], app=card.get("app"), target=key)
    return ex


def aplicar(key, jira):
    ex = next((e for e in (db.kv_get("sdlc_execucoes") or []) if e["key"] == key), None)
    if not ex or ex["status"] != "aprovado":
        raise SdlcErro(f"{key} não está aprovado")
    pasta = _pasta(ex["app"])
    # COMPLETE, nesta ordem:
    #   1. subprocess.run(["git", "-C", str(pasta), "merge", "--ff-only", f"sdlc/{key}"], check=True, capture_output=True)
    #   2. sdlc.limpar(pasta, key)
    #   3. jira.mover(key, "Concluído")
    #   4. ex["status"] = "aplicado"; _salvar(ex); audit.record("sdlc", "aplicado", app=ex["app"], target=key)
    #   5. return ex


def start_worker():
    if os.environ.get("GATEWAY_SDLC", "1") == "0":
        return None
    def laco():
        while True:
            try:
                _rodada(Jira())
            except Exception as e:
                audit.record("sdlc", "erro", status="erro", error=str(e)[:300])
            time.sleep(INTERVALO)
    t = threading.Thread(target=laco, name="sdlc-agente", daemon=True)
    t.start()
    return t
```

### `gateway/sdlc_painel.py`: acrescente no FIM do arquivo (use EDITAR com o trecho da última linha `return {"tarefas": tarefas, "execucoes": execucoes}`)
```
    return {"tarefas": tarefas, "execucoes": execucoes}


@router.post("/v1/admin/sdlc/{key}/aplicar")
def sdlc_aplicar(key: str, _: str = Depends(auth.require_admin)):
    from . import sdlc_agente
    from .sdlc import SdlcErro
    try:
        return sdlc_agente.aplicar(key, sdlc_agente.Jira())
    except SdlcErro as e:
        raise HTTPException(409, str(e))


@router.on_event("startup")
def _ligar_agente():
    from . import sdlc_agente
    sdlc_agente.start_worker()
```
e troque a primeira linha `from fastapi import APIRouter, Depends` por `from fastapi import APIRouter, Depends, HTTPException`.
A resposta tem TRÊS blocos: `=== gateway/sdlc_agente.py ===` com o arquivo INTEIRO (o código acima, completo)
e mais estes dois blocos de edição para `gateway/sdlc_painel.py` (sem eles a rota dá 404):
```
=== EDITAR gateway/sdlc_painel.py ===
<<<<
from fastapi import APIRouter, Depends
====
from fastapi import APIRouter, Depends, HTTPException
>>>>
=== fim ===
=== EDITAR gateway/sdlc_painel.py ===
<<<<
    return {"tarefas": tarefas, "execucoes": execucoes}
====
    return {"tarefas": tarefas, "execucoes": execucoes}


@router.post("/v1/admin/sdlc/{key}/aplicar")
def sdlc_aplicar(key: str, _: str = Depends(auth.require_admin)):
    from . import sdlc_agente
    from .sdlc import SdlcErro
    try:
        return sdlc_agente.aplicar(key, sdlc_agente.Jira())
    except SdlcErro as e:
        raise HTTPException(409, str(e))


@router.on_event("startup")
def _ligar_agente():
    from . import sdlc_agente
    sdlc_agente.start_worker()
>>>>
=== fim ===
```
`tests/conftest.py` já precisa ter `os.environ["GATEWAY_SDLC"] = "0"` (vem pronto, junto com o teste).

### Teste
`tests/test_sdlc_agente.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import subprocess
import pytest
from fastapi.testclient import TestClient
from gateway import db, main, sdlc, sdlc_agente


class JiraFalso:
    def __init__(self):
        self.mov, self.com, self.tirou = [], [], []

    def mover(self, k, st):
        self.mov.append((k, st))

    def comentar(self, k, t):
        self.com.append((k, t))

    def tirar_label(self, k, l):
        self.tirou.append((k, l))


CARD = {"key": "KAN-9", "app": "demo", "spec": "docs/specs/KAN-9.md", "aceite": "true", "arquivos": ["a.py"]}


def _git(*a):
    subprocess.run(["git", *a], check=True, capture_output=True)


def _repo(tmp_path):
    r = tmp_path / "app"; r.mkdir()
    _git("init", "-b", "main", str(r))
    (r / "a.py").write_text("X = 1\n")
    _git("-C", str(r), "add", ".")
    _git("-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "i")
    return r


def test_rodada_aprovado_commita_e_vai_para_revisao(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    (r / "docs/specs").mkdir(parents=True); (r / "docs/specs/KAN-9.md").write_text("x")
    monkeypatch.setattr(sdlc_agente, "_pasta", lambda app: r)

    def executar(card, pasta, perguntar):
        w = sdlc.preparar(pasta, card["key"])
        (w / "a.py").write_text("X = 3\n")
        return {"status": "aprovado", "voltas": 1, "diff": "+X = 3", "motivo": ""}

    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar", executar)
    j = JiraFalso()
    ex = sdlc_agente._rodada(j, cards=lambda: [CARD])
    assert ex["status"] == "aprovado"
    assert j.mov == [("KAN-9", "Em andamento"), ("KAN-9", "Em revisão")]
    assert db.kv_get("sdlc_execucoes")[0]["key"] == "KAN-9"
    log = subprocess.run(["git", "-C", str(r), "log", "--oneline", "sdlc/KAN-9"], capture_output=True, text=True).stdout
    assert "KAN-9" in log                                             # o worktree foi commitado

    sdlc_agente.aplicar("KAN-9", j)                                   # o botão
    assert (r / "a.py").read_text() == "X = 3\n"
    assert j.mov[-1] == ("KAN-9", "Concluído")
    assert db.kv_get("sdlc_execucoes")[0]["status"] == "aplicado"
    with pytest.raises(sdlc.SdlcErro):
        sdlc_agente.aplicar("KAN-9", j)                               # já aplicado: recusa


def test_rodada_que_falha_devolve_o_card(tmp_path, monkeypatch):
    (tmp_path / "docs/specs").mkdir(parents=True); (tmp_path / "docs/specs/KAN-9.md").write_text("x")
    monkeypatch.setattr(sdlc_agente, "_pasta", lambda app: tmp_path)
    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar",
                        lambda card, pasta, perguntar: {"status": "falhou", "voltas": 3, "diff": "", "motivo": "x"})
    j = JiraFalso()
    assert sdlc_agente._rodada(j, cards=lambda: [CARD])["status"] == "falhou"
    assert j.mov == [("KAN-9", "Em andamento"), ("KAN-9", "Tarefas pendentes")]
    assert j.tirou == [("KAN-9", "pronto-para-ia")]


def test_card_de_app_sem_esteira_e_pulado_sem_mexer_no_jira():
    j = JiraFalso()
    assert sdlc_agente._rodada(j, cards=lambda: [dict(CARD, app="semesteira")])["status"] == "pulado"
    assert j.mov == [] and j.tirou == [] and j.com == []


def test_sem_card_nao_faz_nada():
    assert sdlc_agente._rodada(JiraFalso(), cards=lambda: [{"key": "KAN-1", "erro": "falta app"}]) is None


def test_rota_aplicar_pede_admin_e_recusa_nao_aprovado():
    cl = TestClient(main.app)
    assert cl.post("/v1/admin/sdlc/KAN-7/aplicar").status_code == 401
    r = cl.post("/v1/admin/sdlc/KAN-7/aplicar", headers={"Authorization": "Bearer admin-test"})
    assert r.status_code == 409


def test_agente_desligado_nos_testes():
    assert sdlc_agente.start_worker() is None
```
---

## Parte 5 — ver a esteira no painel (http://127.0.0.1:3050/static/esteira.html)

O Felipe quer ver a esteira andando. Dois arquivos NOVOS e uma linha em `gateway/main.py`.

### `gateway/sdlc_painel.py` (novo)
```python
from fastapi import APIRouter, Depends
from . import auth, db

router = APIRouter()

@router.get("/v1/admin/sdlc")
def sdlc_status(_: str = Depends(auth.require_admin)):
    ...
```
Devolve `{"tarefas": [...], "execucoes": [...]}`:
- `tarefas`: `db.query("SELECT task_id AS id, model, status, created_at, started_at, finished_at FROM ai_tasks WHERE category = ? ORDER BY created_at DESC LIMIT 40", ("sdlc",))`, cada linha virando dict com
  essas chaves mais `"segundos"` = `round((finished_at or started_at or created_at) - (started_at or created_at))`
  (números; `None` conta como o `created_at`).
- `execucoes`: `db.kv_get("sdlc_execucoes")` ou `[]` se for `None` (a parte 4 grava lá).
`db.query` devolve lista de dicts (use `dict(linha)`).

### `gateway/static/esteira.html` (novo, página sozinha, sem biblioteca)
- Lê o token com `localStorage.getItem("gw_admin")`; sem token, mostra "Entre no painel primeiro" com link para `/`.
- A cada 5 s faz `fetch("/v1/admin/sdlc", {headers: {Authorization: "Bearer " + token}})`.
- Mostra 4 colunas lado a lado (flex), títulos: **Fila** (status `queued`), **Rodando** (`running`),
  **Feito** (`completed`), **Falhou** (`failed` ou `canceled`). Cada tarefa é um cartão com `model`, a hora de
  `created_at` (`new Date(x*1000).toLocaleTimeString("pt-BR")`) e `segundos` + " s".
- Abaixo, a tabela **Execuções** com `key`, `status`, `voltas`, `motivo` de cada item de `execucoes`
  (vazia mostra "nenhuma execução ainda").
- Visual simples: fundo `#111`, texto `#eee`, cartões `#222` com borda arredondada; Rodando em verde `#2d6`,
  Falhou em vermelho `#e55`. Título "Esteira SDLC (IA local)".

### `gateway/main.py`: uma linha
Logo depois da linha `app.mount("/static", StaticFiles(directory=STATIC), name="static")`, acrescente:
`from .sdlc_painel import router as _sdlc_router; app.include_router(_sdlc_router)` — use o formato EDITAR
(o trecho antigo é exatamente a linha do `app.mount`), nunca reescreva `main.py` inteiro.
Na resposta, inclua EXATAMENTE este bloco (além dos dois arquivos novos), senão a rota dá 404:
```
=== EDITAR gateway/main.py ===
<<<<
app.mount("/static", StaticFiles(directory=STATIC), name="static")
====
app.mount("/static", StaticFiles(directory=STATIC), name="static")
from .sdlc_painel import router as _sdlc_router; app.include_router(_sdlc_router)
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_painel.py` (vem pronto da spec):
```python
from fastapi.testclient import TestClient
from gateway import main, db

ADMIN = {"Authorization": "Bearer admin-test"}


def test_sdlc_status_lista_tarefas_da_esteira():
    cl = TestClient(main.app)
    assert cl.get("/v1/admin/sdlc").status_code == 401
    r = cl.get("/v1/admin/sdlc", headers=ADMIN)
    assert r.status_code == 200 and r.json()["tarefas"] == [] and r.json()["execucoes"] == []
    db.kv_set("sdlc_execucoes", [{"key": "KAN-9", "status": "aprovado", "voltas": 1, "motivo": ""}])
    assert cl.get("/v1/admin/sdlc", headers=ADMIN).json()["execucoes"][0]["key"] == "KAN-9"


def test_pagina_da_esteira_existe():
    r = TestClient(main.app).get("/static/esteira.html")
    assert r.status_code == 200 and "Esteira SDLC" in r.text and "/v1/admin/sdlc" in r.text
```

---

## Parte 6 — a ferramenta do bootstrap vira do Gateway (`gateway/sdlc_parte.py`)

O transporte (montar o pedido, chamar a fila, aplicar, testar) vira ferramenta do repositório. **Nunca** usa
`os.system`, `git checkout` nem escreve fora do worktree que recebeu. (A 1ª tentativa fez `git checkout -b` na pasta
de produção e um teste que não testava nada: por isso o teste agora vem pronto.)

Arquivo novo `gateway/sdlc_parte.py`, cabeçalho obrigatório:
```
import re, subprocess, json, urllib.request
from pathlib import Path
from . import config
from .sdlc_laco import _blocos
from .sdlc import escrever
TEMPS = [0.2, 0.6, 0.9, 1.0]
```
Funções:
- `FORMATO` é a constante de texto abaixo (sem ela o modelo responde só com ```python sem dizer o arquivo):
  ```
  FORMATO = """
  RESPONDA SÓ COM OS ARQUIVOS, sem explicação. Para cada arquivo, escreva:
  === caminho/do/arquivo.py ===
  (o arquivo inteiro)
  === fim ===
  Para arquivo grande, mude só um trecho:
  === EDITAR caminho/do/arquivo.py ===
  <<<<
  (trecho exato que existe hoje)
  ====
  (trecho novo)
  >>>>
  === fim ===
  Arquivos que você pode escrever: {arquivos}
  """
  ```
  - `montar` é exatamente:
  ```
  def montar(spec_txt, n, worktree, arquivos, grandes, tentativa, erro) -> str:
      decisoes = spec_txt.split("## Parte 1")[0]
      parte = re.search(rf"^## Parte {n} .*?(?=\n---\n|\Z)", spec_txt, flags=re.S | re.M).group(0)   # ^: só título de verdade
      txt = decisoes + "\n" + parte + "\n"
      for a in arquivos:
          if a in grandes:
              txt += f"--- {a}: arquivo grande, use só EDITAR ---\n"
              continue
          p = Path(worktree) / a
          txt += f"--- {a} (versão atual) ---\n" + (p.read_text() if p.exists() else "(arquivo novo)\n") + "--- fim ---\n"
      if erro:
          txt += "SUA TENTATIVA ANTERIOR:\n" + tentativa + "\nERRO:\n" + erro[-1200:] + "\n"
      return txt + FORMATO.format(arquivos=", ".join(arquivos))
  ```
- `pedir(modelo, prompt, temperatura) -> str`: POST `http://127.0.0.1:3050/v1/ai/generate` com
  `Authorization: Bearer ` + `config.env("ADMIN_TOKEN")` (nunca imprimir), JSON
  `{"model": modelo, "prompt": prompt, "category": "sdlc", "priority": 5, "wait": True,
    "options": {"temperature": temperatura, "num_ctx": 8192, "num_predict": 2500}}`; timeout 1800 s;
  cabeçalhos `Authorization` e **`Content-Type: application/json`** (sem ele a fila recusa); devolve
  `json["response"]`. Se der erro, devolve `f"(a fila falhou: {e})"` — nunca engolir o erro calado.
- `rodar(spec_txt, n, worktree, modelos, voltas, testes, arquivos, grandes=(), pedir=pedir) -> dict`:
  ```
  worktree = Path(worktree)
  originais = {a: (worktree / a).read_text() if (worktree / a).exists() else None for a in arquivos}
  for modelo in modelos:                      # a escada: começa do zero em cada degrau
      erro, tentativa = "", ""
      for volta in range(1, voltas + 1):
          for a, txt in originais.items():          # cada volta parte do original (EDITAR não acumula)
              if txt is None: (worktree / a).unlink(missing_ok=True)
              else: (worktree / a).write_text(txt)
          atuais = {a: txt or "" for a, txt in originais.items()}
          prompt = montar(spec_txt, n, worktree, arquivos, grandes, tentativa, erro)
          resposta = pedir(modelo, prompt, TEMPS[min(volta, len(TEMPS)) - 1])
          tentativa = resposta[-3000:]
          try:
              escrever(worktree, list(arquivos), _blocos(resposta, atuais))
          except Exception as e:
              erro = str(e); continue
          try:
              t = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:warnings", "--tb=short", *testes], cwd=worktree,
                                 capture_output=True, text=True, timeout=180)
              ok, erro = t.returncode == 0, (t.stdout + t.stderr)   # sem avisos: o erro de verdade cabe nos 1200 finais
          except subprocess.TimeoutExpired:
              ok, erro = False, "travou: passou de 180 s"
          if ok:
              return {"ok": True, "modelo": modelo, "volta": volta}
  for a, txt in originais.items():              # falhou tudo: devolve os arquivos como estavam
      if txt is None: (worktree / a).unlink(missing_ok=True)
      else: (worktree / a).write_text(txt)
  return {"ok": False, "modelo": modelos[-1], "volta": voltas, "erro": erro[-1200:]}
  ```
  (Sem isso, uma falha deixou `sdlc_laco.py` quebrado e a própria ferramenta parou de importar.)
  (acrescente `import sys` no cabeçalho).
- `principal(argv, rodar=rodar)` lê argumentos com argparse (`spec n worktree --modelos --voltas --testes --arquivos
  --grandes`, listas com `nargs="+"`), chama `rodar(Path(args.spec).read_text(), args.n, ...)` (o argumento `spec` é o CAMINHO do arquivo; `n` é `int`)
  imprime só `json.dumps(resultado)` e devolve o resultado.
- `principal` é exatamente:
  ```
  def principal(argv, rodar=rodar):
      ap = argparse.ArgumentParser()
      ap.add_argument("spec"); ap.add_argument("n", type=int); ap.add_argument("worktree")
      for nome in ("--modelos", "--testes", "--arquivos"):
          ap.add_argument(nome, nargs="+", required=True)
      ap.add_argument("--grandes", nargs="+", default=[])
      ap.add_argument("--voltas", type=int, default=2)
      a = ap.parse_args(argv)
      r = rodar(Path(a.spec).read_text(), a.n, Path(a.worktree), a.modelos, a.voltas, a.testes, a.arquivos, a.grandes)
      print(json.dumps(r))
      return r
  ```
  (acrescente `import argparse` no cabeçalho).
- `if __name__ == "__main__": principal(sys.argv[1:])`.

### Teste
`tests/test_sdlc_parte.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from gateway import sdlc_parte

M = "=" * 3
SPEC = "Decisões\n## Parte 1 — a\nx\n---\n## Parte 97 — b\nfaça m.py --- sem cortar aqui\nfim da 97\n---\n## Parte 98 — c\n"


def test_montar_pega_decisoes_e_so_a_parte_pedida(tmp_path):
    p = sdlc_parte.montar(SPEC, 97, tmp_path, ["m.py"], [], "", "")
    assert "Decisões" in p and "fim da 97" in p and "=== fim ===" in p and "m.py" in p.split("Arquivos que você pode escrever")[-1] and "Parte 98" not in p and "(arquivo novo)" in p


def test_rodar_sobe_a_escada_e_escreve_so_no_worktree(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_m.py").write_text("import m\ndef test_m():\n    assert m.X == 3\n")
    pedidos = []

    def pedir(modelo, prompt, temperatura):
        pedidos.append(modelo)
        valor = 3 if modelo == "grande" else 2
        return f"{M} m.py {M}\nX = {valor}\n{M} fim {M}"

    r = sdlc_parte.rodar(SPEC, 97, tmp_path, ["pequeno", "grande"], 2, ["tests/test_m.py"], ["m.py"], pedir=pedir)
    assert r == {"ok": True, "modelo": "grande", "volta": 1}
    assert pedidos == ["pequeno", "pequeno", "grande"]
    assert (tmp_path / "m.py").read_text() == "X = 3\n"


def test_rodar_parte_do_original_em_cada_volta(tmp_path):
    (tmp_path / "g.py").write_text("A = 1\n")
    (tmp_path / "t.py").write_text("import g\ndef test_g():\n    assert g.A == 9\n")
    edit = f"{M} EDITAR g.py {M}\n<<<<\nA = 1\n====\nA = 1\nB = 2\n>>>>\n{M} fim {M}"
    sdlc_parte.rodar(SPEC, 97, tmp_path, ["x"], 3, ["t.py"], ["g.py"], pedir=lambda m, p, t: edit)
    assert (tmp_path / "g.py").read_text() == "A = 1\n"          # falhou: voltou ao original


def test_pedir_manda_json_e_nao_engole_erro(monkeypatch):
    import io, json as _json
    visto = {}

    def urlopen(req, timeout=0):
        visto["tipo"] = req.get_header("Content-type")
        return io.BytesIO(_json.dumps({"response": "oi"}).encode())

    monkeypatch.setattr(sdlc_parte.urllib.request, "urlopen", urlopen)
    assert sdlc_parte.pedir("m", "p", 0.2) == "oi" and visto["tipo"] == "application/json"

    def quebra(req, timeout=0):
        raise OSError("caiu")

    monkeypatch.setattr(sdlc_parte.urllib.request, "urlopen", quebra)
    assert "caiu" in sdlc_parte.pedir("m", "p", 0.2)


def test_principal_le_o_arquivo_da_spec(tmp_path):
    (tmp_path / "s.md").write_text(SPEC)
    visto = {}

    def rodar(spec_txt, n, worktree, modelos, voltas, testes, arquivos, grandes=()):
        visto.update(spec=spec_txt, n=n, modelos=modelos, grandes=list(grandes))
        return {"ok": True}

    argv = [str(tmp_path / "s.md"), "97", str(tmp_path), "--modelos", "a", "b", "--voltas", "2",
            "--testes", "t.py", "--arquivos", "m.py", "--grandes", "g.py"]
    assert sdlc_parte.principal(argv, rodar=rodar) == {"ok": True}
    assert visto == {"spec": SPEC, "n": 97, "modelos": ["a", "b"], "grandes": ["g.py"]}
```

---

## Parte 7 — ler a resposta do modelo (`gateway/sdlc_blocos.py`)

Arquivo NOVO e pequeno, só com `_blocos`. Cabeçalho obrigatório:
```
import re
from .sdlc import SdlcErro
```
`_blocos` é exatamente (copie):
  ```
  def _blocos(resposta, atuais):
      achados = {}
      EDIT = r"^=== EDITAR (\S+) ===\n<<<<\n(.*?)\n====\n(.*?)\n>>>>\n=== fim ==="
      for caminho, antigo, novo in re.findall(EDIT, resposta, flags=re.M | re.S):
          base = achados.get(caminho, atuais.get(caminho))      # 2 edições no mesmo arquivo: a 2ª parte da 1ª
          if base is None or antigo + "\n" not in base:
              raise SdlcErro(f"trecho não encontrado em {caminho}")
          achados[caminho] = base.replace(antigo + "\n", novo + "\n", 1)
      resto = re.sub(EDIT, "", resposta, flags=re.M | re.S)      # tira as edições antes (o "=== fim ===" delas não é arquivo)
      for caminho, conteudo in re.findall(r"^=== (?!EDITAR )(?!fim ===)(\S+) ===\n(.*?)^=== fim ===", resto, flags=re.M | re.S):
          linhas_c = conteudo.splitlines()
          if linhas_c and linhas_c[0].startswith("```"):           # modelo pôs ``` dentro do bloco: tira
              linhas_c = linhas_c[1:]
              if linhas_c and linhas_c[-1].startswith("```"):
                  linhas_c = linhas_c[:-1]
              conteudo = "\n".join(linhas_c) + "\n"
          achados[caminho] = conteudo
      if achados:
          return achados
      linhas = resposta.splitlines()
      dentro, caminho, buf = False, None, []
      for n, linha in enumerate(linhas):
          if linha.startswith("```"):
              if dentro:
                  if caminho:
                      achados[caminho] = "\n".join(buf) + "\n"
                  dentro, buf = False, []
              else:
                  dentro = True
                  antes = [l for l in linhas[:n] if l.strip()]
                  caminho = antes[-1].split()[-1].strip("#*`:") if antes else None
                  if caminho not in atuais:
                      caminho = None
          elif dentro:
              buf.append(linha)
      return achados
  ```

### Teste
`tests/test_sdlc_blocos.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from gateway import sdlc_blocos

M = "=" * 3


def _bloco(caminho, conteudo):
    return f"{M} {caminho} {M}\n{conteudo}{M} fim {M}"


def test_blocos_inteiro_editar_e_tolerante():
    atuais = {"m.py": "a = 1\nb = 2\n"}
    editar = f"{M} EDITAR m.py {M}\n<<<<\nb = 2\n====\nb = 3\n>>>>\n{M} fim {M}"
    assert sdlc_blocos._blocos(editar, atuais) == {"m.py": "a = 1\nb = 3\n"}
    assert sdlc_blocos._blocos(_bloco("n.py", "x = 1\n"), atuais) == {"n.py": "x = 1\n"}
    assert sdlc_blocos._blocos(_bloco("n.py", "```python\nx = 1\n```\n"), atuais) == {"n.py": "x = 1\n"}
    duas = editar + "\n" + f"{M} EDITAR m.py {M}\n<<<<\na = 1\n====\na = 0\n>>>>\n{M} fim {M}"
    assert sdlc_blocos._blocos(duas, atuais) == {"m.py": "a = 0\nb = 3\n"}       # as duas edições valem
    junto = editar + "\n" + _bloco("n.py", "x = 1\n")                 # edição seguida de arquivo inteiro
    assert sdlc_blocos._blocos(junto, atuais) == {"m.py": "a = 1\nb = 3\n", "n.py": "x = 1\n"}
    assert sdlc_blocos._blocos("### m.py\n```python\nx = 1\n```\n", atuais) == {"m.py": "x = 1\n"}
    assert sdlc_blocos._blocos("veja execucoes}\n```js\nx\n```\n", atuais) == {}     # caminho desconhecido: ignora
```

---

## Parte 8 — botão "aplicar" na tela da esteira (`gateway/static/esteira.html`)

Nas execuções com `status` igual a `"aprovado"`, a linha ganha um botão **aplicar**. O clique faz
`POST /v1/admin/sdlc/<key>/aplicar` com o token e, depois, chama `fetchStatus()` para atualizar. Se a resposta não for
ok, mostra `alert("não aplicou: " + texto)`. Só edição: a resposta tem EXATAMENTE estes dois blocos.
```
=== EDITAR gateway/static/esteira.html ===
<<<<
                row.innerHTML = `<td>${execucao.key}</td><td>${execucao.status}</td><td>${execucao.voltas}</td><td>${execucao.motivo}</td>`;
====
                row.innerHTML = `<td>${execucao.key}</td><td>${execucao.status}</td><td>${execucao.voltas}</td><td>${execucao.motivo}</td>`
                    + (execucao.status === "aprovado" ? `<td><button onclick="aplicar('${execucao.key}')">aplicar</button></td>` : "<td></td>");
>>>>
=== fim ===
=== EDITAR gateway/static/esteira.html ===
<<<<
        setInterval(fetchStatus, 5000);
====
        async function aplicar(key) {
            const token = localStorage.getItem("gw_admin");
            const r = await fetch(`/v1/admin/sdlc/${key}/aplicar`, { method: "POST", headers: { Authorization: "Bearer " + token } });
            if (!r.ok) { alert("não aplicou: " + await r.text()); }
            fetchStatus();
        }
        setInterval(fetchStatus, 5000);
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_botao.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from pathlib import Path

PAGINA = Path(__file__).resolve().parent.parent / "gateway/static/esteira.html"


def test_pagina_tem_botao_aplicar_so_para_aprovado():
    t = PAGINA.read_text()
    assert "async function aplicar(key)" in t and 'method: "POST"' in t
    assert "/aplicar`" in t and 'execucao.status === "aprovado"' in t
    assert t.count("setInterval(fetchStatus, 5000);") == 1
```

---

## Parte 9 — Jira pelo MCP do Atlassian quando não há token (`gateway/sdlc_jira_mcp.py`)

Felipe (09/12): o Gateway não tem token do Jira; o acesso é pelo MCP do Atlassian, via `claude -p` (o mesmo caminho de
`gateway/jira.py`). Custa cota do Claude, então: modelo `haiku`, e a leitura de cards a cada 30 min (não 5).

### `gateway/sdlc_jira_mcp.py` (novo) — é exatamente isto
```
import os, json, re, subprocess
from pathlib import Path
from .jira import _claude_bin, SITE

ROTEIRO = """Você é um robô do Jira (site {site}). Use só as ferramentas do Atlassian. Faça EXATAMENTE isto e
responda SÓ com um JSON, sem texto: {tarefa}"""


class JiraMcp:
    intervalo = 1800

    def __init__(self, rodar=subprocess.run):
        self.rodar = rodar

    def _pedir(self, tarefa):
        exe = _claude_bin()
        if not exe:
            raise RuntimeError("Claude Code não encontrado neste Mac")
        cwd = Path(os.environ.get("GATEWAY_DATA_DIR", "data")) / "claude_jira"
        cwd.mkdir(parents=True, exist_ok=True)
        r = self.rodar([exe, "-p", ROTEIRO.format(site=SITE, tarefa=tarefa),
                        "--allowedTools", "mcp__claude_ai_Atlassian_MCP", "--output-format", "json",
                        "--max-turns", "8", "--model", os.environ.get("GATEWAY_JIRA_MODEL_SDLC", "haiku")],
                       capture_output=True, text=True, timeout=600, cwd=cwd)
        d = json.loads(r.stdout or "{}")
        if d.get("is_error"):
            raise RuntimeError(str(d.get("result"))[:300])
        m = re.search(r"[\[{].*[\]}]", str(d.get("result") or ""), re.S)
        return json.loads(m.group(0)) if m else None

    def buscar(self, jql):
        r = self._pedir(f'busque as issues com o JQL `{jql}` e devolva a lista '
                        '[{"key": ..., "fields": {"labels": [...], "description": <descrição em ADF>}}]')
        return r if isinstance(r, list) else []

    def mover(self, key, status):
        self._pedir(f'mude o status de {key} para "{status}" (use a transição que leva a ele). Devolva {{"ok": true}}')

    def comentar(self, key, texto):
        self._pedir(f"comente em {key} exatamente: {json.dumps(texto[:1500], ensure_ascii=False)}. Devolva {{\"ok\": true}}")

    def tirar_label(self, key, label):
        self._pedir(f'tire a label "{label}" de {key}. Devolva {{"ok": true}}')
```

### `gateway/sdlc_agente.py`: três edições (EXATAMENTE estes blocos)
```
=== EDITAR gateway/sdlc_agente.py ===
<<<<
def _rodada(jira, cards=sdlc.cards_prontos):
    prontos = [c for c in cards() if not c.get("erro")]
====
def _jira():
    if os.environ.get("GATEWAY_JIRA_TOKEN"):
        return Jira()
    from .sdlc_jira_mcp import JiraMcp
    return JiraMcp()


def _rodada(jira, cards=None):
    if cards is None:
        cards = lambda: sdlc.cards_prontos(buscar=getattr(jira, "buscar", None))
    prontos = [c for c in cards() if not c.get("erro")]
>>>>
=== fim ===
=== EDITAR gateway/sdlc_agente.py ===
<<<<
                _rodada(Jira())
====
                j = _jira()
                _rodada(j)
>>>>
=== fim ===
=== EDITAR gateway/sdlc_agente.py ===
<<<<
            time.sleep(INTERVALO)
====
            time.sleep(getattr(j, "intervalo", INTERVALO) if "j" in locals() else INTERVALO)
>>>>
=== fim ===
```
E este quarto bloco, EXATAMENTE (a rota de aplicar):
```
=== EDITAR gateway/sdlc_painel.py ===
<<<<
        return sdlc_agente.aplicar(key, sdlc_agente.Jira())
====
        return sdlc_agente.aplicar(key, sdlc_agente._jira())
>>>>
=== fim ===
```
A resposta tem CINCO blocos: `=== gateway/sdlc_jira_mcp.py ===` inteiro, os três EDITAR de `sdlc_agente.py` e este.

### Teste
`tests/test_sdlc_jira_mcp.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import json
from types import SimpleNamespace
from gateway import sdlc_agente, sdlc_jira_mcp


def _falso(resposta):
    pedidos = []

    def rodar(cmd, **k):
        pedidos.append(cmd)
        return SimpleNamespace(stdout=json.dumps({"is_error": False, "result": resposta}), returncode=0)
    return rodar, pedidos


def test_buscar_devolve_issues_e_usa_so_o_mcp(monkeypatch):
    monkeypatch.setattr(sdlc_jira_mcp, "_claude_bin", lambda: "/bin/claude")
    issues = [{"key": "KAN-5", "fields": {"labels": ["sdlc", "demo", "pronto-para-ia"], "description": "x"}}]
    rodar, pedidos = _falso("aqui: " + json.dumps(issues))
    j = sdlc_jira_mcp.JiraMcp(rodar=rodar)
    assert j.buscar("labels = x") == issues
    cmd = pedidos[0]
    assert cmd[cmd.index("--allowedTools") + 1] == "mcp__claude_ai_Atlassian_MCP"
    assert cmd[cmd.index("--model") + 1] == "haiku" and j.intervalo == 1800


def test_sem_token_o_agente_usa_o_mcp(monkeypatch):
    monkeypatch.delenv("GATEWAY_JIRA_TOKEN", raising=False)
    assert type(sdlc_agente._jira()).__name__ == "JiraMcp"
    monkeypatch.setenv("GATEWAY_JIRA_TOKEN", "t")
    assert type(sdlc_agente._jira()).__name__ == "Jira"


def test_rodada_le_cards_pelo_buscar_do_jira():
    class J:
        def buscar(self, jql):
            return []
    assert sdlc_agente._rodada(J()) is None
```

---

## Parte 10 — pular card de app sem esteira, sem mexer no Jira (`gateway/sdlc_agente.py`)

Card de outra app pode estar `pronto-para-ia` sem a app ter o bloco `sdlc` no manifesto, ou com `Spec:` que não é
arquivo. O agente NÃO pode mexer nesse card (é de outra sessão): só registra "pulado". A resposta tem EXATAMENTE
este bloco:
```
=== EDITAR gateway/sdlc_agente.py ===
<<<<
    card = prontos[0]
    key = card["key"]
    jira.mover(key, "Em andamento")
====
    card = prontos[0]
    key = card["key"]
    try:
        spec_ok = (_pasta(card["app"]) / card["spec"]).is_file()
    except SdlcErro:
        spec_ok = False
    if not spec_ok:
        audit.record("sdlc", "pulado", app=card.get("app"), target=key, status="pulado")
        return {"key": key, "status": "pulado"}
    jira.mover(key, "Em andamento")
>>>>
=== fim ===
```
Teste: o de `tests/test_sdlc_agente.py` (Parte 4), `test_card_de_app_sem_esteira_e_pulado_sem_mexer_no_jira`.

---

## Parte 11 — cada rodada deixa rastro, e card pulado não trava a fila de cards (`gateway/sdlc_agente.py`)

Hoje: rodada sem card não deixa rastro nenhum (não dá para saber se o agente está vivo), e o agente sempre pega o
1º card; se ele é pulado, os outros nunca rodam. A resposta tem EXATAMENTE este bloco:
```
=== EDITAR gateway/sdlc_agente.py ===
<<<<
    prontos = [c for c in cards() if not c.get("erro")]
    if not prontos:
        return None
    card = prontos[0]
    key = card["key"]
    try:
        spec_ok = (_pasta(card["app"]) / card["spec"]).is_file()
    except SdlcErro:
        spec_ok = False
    if not spec_ok:
        audit.record("sdlc", "pulado", app=card.get("app"), target=key, status="pulado")
        return {"key": key, "status": "pulado"}
    jira.mover(key, "Em andamento")
====
    prontos = [c for c in cards() if not c.get("erro")]
    pulados, card = [], None
    for c in prontos:
        try:
            ok = (_pasta(c["app"]) / c["spec"]).is_file()
        except SdlcErro:
            ok = False
        if ok:
            card = c
            break
        pulados.append(c["key"])
    db.kv_set("sdlc_ultima_rodada", {"quando": time.time(), "cards": [c["key"] for c in prontos], "pulados": pulados,
                                     "escolhido": card["key"] if card else None})
    for k in pulados:
        audit.record("sdlc", "pulado", target=k, status="pulado")
    if card is None:
        return {"key": pulados[0], "status": "pulado"} if pulados else None
    key = card["key"]
    jira.mover(key, "Em andamento")
>>>>
=== fim ===
```
E em `gateway/sdlc_painel.py`, a rota GET devolve também a última rodada (EXATAMENTE este bloco):
```
=== EDITAR gateway/sdlc_painel.py ===
<<<<
    return {"tarefas": tarefas, "execucoes": execucoes}
====
    return {"tarefas": tarefas, "execucoes": execucoes, "ultima_rodada": db.kv_get("sdlc_ultima_rodada")}
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_rodada.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from gateway import db, sdlc_agente


class J:
    def __init__(self):
        self.mov = []

    def mover(self, k, st):
        self.mov.append((k, st))

    def comentar(self, k, t):
        pass

    def tirar_label(self, k, l):
        pass


def test_pula_o_primeiro_e_roda_o_segundo(tmp_path, monkeypatch):
    (tmp_path / "s.md").write_text("x")
    monkeypatch.setattr(sdlc_agente, "_pasta", lambda app: tmp_path if app == "boa" else tmp_path / "nada")
    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar",
                        lambda card, pasta, perguntar: {"status": "falhou", "voltas": 1, "diff": "", "motivo": "x"})
    cards = [{"key": "KAN-1", "app": "ruim", "spec": "s.md"}, {"key": "KAN-2", "app": "boa", "spec": "s.md"}]
    j = J()
    assert sdlc_agente._rodada(j, cards=lambda: cards)["key"] == "KAN-2"
    assert ("KAN-1", "Em andamento") not in j.mov
    r = db.kv_get("sdlc_ultima_rodada")
    assert r["pulados"] == ["KAN-1"] and r["escolhido"] == "KAN-2" and r["cards"] == ["KAN-1", "KAN-2"]


def test_rodada_vazia_deixa_rastro():
    assert sdlc_agente._rodada(J(), cards=lambda: []) is None
    assert db.kv_get("sdlc_ultima_rodada")["cards"] == []
```

---

## Parte 12 — revisor que não inventa (`gateway/sdlc_laco.py`)

No 1º card real (KAN-1447, 09/12) o aceite passou e o revisor `qwen2.5:3b` reprovou com motivo falso ("dobro não foi
definida antes de ser chamada"). Furo da spec: o revisor não sabia que o aceite já passou nem o que pode reprovar, e
3B é pequeno demais para julgar. Agora: revisor de outra família e maior (`llama3.1:8b`), e prompt fechado.
A resposta tem EXATAMENTE estes dois blocos:
```
=== EDITAR gateway/sdlc_laco.py ===
<<<<
        revisor = "qwen2.5:3b"
====
        revisor = "llama3.1:8b"
>>>>
=== fim ===
=== EDITAR gateway/sdlc_laco.py ===
<<<<
    prompt += "Responda APROVADO ou REPROVADO: <motivo>"
====
    prompt += ("O teste de aceite JÁ PASSOU: o código funciona. Você só confere se o diff obedece à spec.\n"
               "REPROVE só se: (1) o diff mexe em algo que a spec manda não mexer, ou (2) faltou algo que a spec pede.\n"
               "Para reprovar, cite a frase exata da spec que foi violada. Sem frase da spec para citar, APROVE.\n"
               "Responda só APROVADO, ou REPROVADO: <frase da spec> — <o que o diff fez de errado>")
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_revisor.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from gateway import sdlc_laco


def test_revisor_de_outra_familia_e_maior():
    coder, revisor = sdlc_laco._modelos()
    assert revisor == "llama3.1:8b" and coder.split(":")[0] != revisor.split(":")[0]


def test_prompt_do_revisor_diz_que_o_aceite_passou_e_exige_citar_a_spec():
    p = sdlc_laco._prompt_revisor("faça X", "+X")
    assert "JÁ PASSOU" in p and "cite a frase exata da spec" in p and "APROVE" in p
```

---

## Parte 13 — reprovação só vale com justificativa (`gateway/sdlc_laco.py`)

Felipe (09/12): "só reprova com justificativa". Justificativa = o revisor cita um trecho que existe na spec
(Parte 12 manda o formato `REPROVADO: <frase da spec> — <o que o diff fez de errado>`). Reprovação sem trecho da spec
(ou com trecho que não está na spec) não vale: o card sai `aprovado`, com o motivo guardado para quem quiser ler.
A resposta tem EXATAMENTE estes dois blocos (`re` já está importado no arquivo):
```
=== EDITAR gateway/sdlc_laco.py ===
<<<<
def executar(card, pasta_app, perguntar):
====
def _reprovacao_valida(spec, resposta):
    texto = resposta.strip()
    if not texto.upper().startswith("REPROVADO"):
        return False
    frase = re.split(r"\s+[—–-]\s+", texto[len("REPROVADO"):].lstrip(" :"), maxsplit=1)[0]
    frase = frase.strip().strip("\"'`“”").strip()
    normal = lambda s: " ".join(s.split()).lower()
    return len(frase) >= 10 and normal(frase) in normal(spec)


def executar(card, pasta_app, perguntar):
>>>>
=== fim ===
=== EDITAR gateway/sdlc_laco.py ===
<<<<
            return {"status": "aprovado", "voltas": volta, "diff": d, "motivo": ""}
====
            return {"status": "aprovado", "voltas": volta, "diff": d, "motivo": ""}
        if not _reprovacao_valida(spec, r):
            return {"status": "aprovado", "voltas": volta, "diff": d,
                    "motivo": "revisor reprovou sem citar a spec: " + r.strip()[:300]}
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_justificativa.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from gateway import sdlc_laco as l

SPEC = "Em `calc.py`, acrescente no fim, sem mexer em `soma`:\ndef dobro(x)"


def test_reprovacao_sem_trecho_da_spec_nao_vale():
    assert not l._reprovacao_valida(SPEC, "REPROVADO: a função dobro não foi definida antes de ser chamada")
    assert not l._reprovacao_valida(SPEC, "REPROVADO: ok")
    assert not l._reprovacao_valida(SPEC, "APROVADO")


def test_reprovacao_citando_a_spec_vale():
    assert l._reprovacao_valida(SPEC, 'REPROVADO: "acrescente no fim, sem mexer em `soma`" — o diff mudou soma')
    assert l._reprovacao_valida(SPEC, "REPROVADO: acrescente no fim,   sem mexer - mudou soma")
```

---

## Parte 14 — estado da esteira sem login (`gateway/sdlc_painel.py`)

Felipe (09/12): a tela "não precisa de login". Ler o estado fica aberto (o Gateway só escuta em 127.0.0.1);
o botão aplicar (que faz merge) continua pedindo admin. A resposta tem EXATAMENTE este bloco:
```
=== EDITAR gateway/sdlc_painel.py ===
<<<<
@router.get("/v1/admin/sdlc")
def sdlc_status(_: str = Depends(auth.require_admin)):
====
@router.get("/v1/sdlc")
def sdlc_publico():
    return _estado()


@router.get("/v1/admin/sdlc")
def sdlc_status(_: str = Depends(auth.require_admin)):
    return _estado()


def _estado():
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_publico.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from fastapi.testclient import TestClient
from gateway import main, db


def test_estado_da_esteira_sem_login():
    db.kv_set("sdlc_execucoes", [{"key": "KAN-7", "status": "aplicado", "voltas": 1, "motivo": ""}])
    r = TestClient(main.app).get("/v1/sdlc")
    assert r.status_code == 200 and r.json()["execucoes"][0]["key"] == "KAN-7" and r.json()["tarefas"] == []


def test_aplicar_continua_pedindo_admin():
    assert TestClient(main.app).post("/v1/admin/sdlc/KAN-7/aplicar").status_code == 401
```

---

## Parte 15 — a tela da esteira de volta (`gateway/static/esteira.html`)

A Parte 8 regravou a página e perdeu as colunas; além disso percorria a resposta como lista, mas a rota devolve
`{"tarefas", "execucoes", "ultima_rodada"}`, então a tabela ficava vazia. A resposta é o arquivo INTEIRO, exatamente:
```
=== gateway/static/esteira.html ===
<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<title>Esteira SDLC</title>
<style>
body{font-family:-apple-system,sans-serif;margin:20px;background:#111;color:#eee}
.colunas{display:flex;gap:12px;margin-bottom:20px}
.coluna{flex:1;background:#1c1c1c;border-radius:8px;padding:10px}
.coluna h2{font-size:14px;margin:0 0 8px}
.cartao{background:#2a2a2a;border-radius:6px;padding:6px;margin-bottom:6px;font-size:12px}
table{width:100%;border-collapse:collapse;font-size:13px}
td,th{border-bottom:1px solid #333;padding:6px;text-align:left;vertical-align:top}
#rodada{font-size:12px;color:#aaa;margin-bottom:12px}
</style>
</head>
<body>
<h1>Esteira SDLC</h1>
<div id="rodada"></div>
<div class="colunas">
<div class="coluna"><h2>Fila</h2><div id="queued"></div></div>
<div class="coluna"><h2>Rodando</h2><div id="running"></div></div>
<div class="coluna"><h2>Feito</h2><div id="completed"></div></div>
<div class="coluna"><h2>Falhou</h2><div id="failed"></div></div>
</div>
<table id="esteira">
<thead><tr><th>Key</th><th>Status</th><th>Voltas</th><th>Motivo</th><th>Ação</th></tr></thead>
<tbody id="tbody"></tbody>
</table>
<script>
function esc(s) {
    return String(s ?? "").replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
}
async function fetchStatus() {
    const r = await fetch("/v1/sdlc");
    const data = await r.json();
    for (const col of ["queued", "running", "completed", "failed"]) {
        document.getElementById(col).innerHTML = data.tarefas
            .filter(t => t.status === col)
            .map(t => `<div class="cartao">${esc(t.model)} · ${esc(t.segundos)}s</div>`).join("");
    }
    const u = data.ultima_rodada;
    document.getElementById("rodada").textContent = u ? `Última rodada: ${new Date(u.quando * 1000).toLocaleString("pt-BR")} · cards: ${u.cards.join(", ") || "nenhum"} · escolhido: ${u.escolhido || "nenhum"}` : "";
    const tbody = document.getElementById("tbody");
    tbody.innerHTML = "";
    for (const execucao of data.execucoes.slice().reverse()) {
        const row = document.createElement("tr");
        let acao = "";
        if (execucao.status === "aprovado") {
            acao = `<button onclick="aplicar('${esc(execucao.key)}')">aplicar</button>`;
        }
        row.innerHTML = `<td>${esc(execucao.key)}</td><td>${esc(execucao.status)}</td><td>${esc(execucao.voltas)}</td><td>${esc(execucao.motivo)}</td><td>${acao}</td>`;
        tbody.appendChild(row);
    }
}
async function aplicar(key) {
    const token = localStorage.getItem("gw_admin");
    const r = await fetch(`/v1/admin/sdlc/${key}/aplicar`, { method: "POST", headers: { Authorization: "Bearer " + token } });
    if (!r.ok) { alert("não aplicou (entre no painel do Gateway como admin): " + await r.text()); }
    fetchStatus();
}
fetchStatus();
setInterval(fetchStatus, 5000);
</script>
</body>
</html>
=== fim ===
```

### Teste
`tests/test_sdlc_tela.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from pathlib import Path

T = (Path(__file__).resolve().parent.parent / "gateway/static/esteira.html").read_text()


def test_tela_le_o_estado_sem_login_e_tem_as_colunas():
    assert 'fetch("/v1/sdlc")' in T and "data.execucoes" in T and "data.tarefas" in T
    for col in ("queued", "running", "completed", "failed", "Fila", "Rodando", "Feito", "Falhou"):
        assert col in T
    assert "function esc(" in T and T.count("setInterval(fetchStatus, 5000);") == 1
```

---

## Parte 16 — diff contra a base do worktree (`gateway/sdlc.py`)

Furo achado pela sessão Falador (09/12): `diff()` faz `git diff main`, mas a app pode rodar de outro ramo (o ~/Falador
está em `feat/spa-shorts-ao-vivo`, muito à frente do `main`), e o revisor recebia um diff gigante. O worktree nasce do
HEAD da app; o diff certo é o que está preparado contra esse HEAD. A resposta tem EXATAMENTE este bloco:
```
=== EDITAR gateway/sdlc.py ===
<<<<
    result = subprocess.run(["git", "diff", "main"], cwd=worktree, capture_output=True, text=True)
====
    result = subprocess.run(["git", "diff", "--cached", "HEAD"], cwd=worktree, capture_output=True, text=True)
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_diff_base.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import subprocess
from gateway import sdlc


def _git(r, *a):
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)


def test_diff_so_mostra_a_mudanca_do_card_mesmo_em_ramo_a_frente_do_main(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = tmp_path / "app"; r.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(r)], check=True, capture_output=True)
    (r / "a.py").write_text("X = 1\n"); _git(r, "add", "."); _git(r, "commit", "-m", "i")
    _git(r, "checkout", "-b", "feat")
    (r / "b.py").write_text("Y = 1\n"); _git(r, "add", "."); _git(r, "commit", "-m", "feat")
    w = sdlc.preparar(r, "KAN-8")
    sdlc.escrever(w, ["a.py"], {"a.py": "X = 2\n"})
    d = sdlc.diff(w)
    assert "+X = 2" in d and "b.py" not in d
    sdlc.limpar(r, "KAN-8")
```

---

## Parte 17 — arquivo grande não vai inteiro para o coder (`gateway/sdlc_laco.py`)

Furo achado pela sessão Falador (09/12): `_prompt_coder` cola cada arquivo inteiro; com `num_ctx` 8192, um arquivo
de 27 mil caracteres empurra a spec para fora do contexto. Arquivo com mais de 300 linhas vai só com o aviso; a spec
do card traz o trecho antigo exato de cada EDITAR. O `base` continua com o arquivo inteiro (o EDITAR é aplicado nele).
A resposta tem EXATAMENTE este bloco:
```
=== EDITAR gateway/sdlc_laco.py ===
<<<<
    for caminho, conteudo in base.items():
        prompt += f"=== {caminho} ===\n{conteudo}=== fim ===\n\n"
====
    for caminho, conteudo in base.items():
        if conteudo.count("\n") > 300:
            prompt += f"=== {caminho} === (arquivo grande: não vem inteiro; responda só com EDITAR usando o trecho antigo exato que a spec traz)\n\n"
            continue
        prompt += f"=== {caminho} ===\n{conteudo}=== fim ===\n\n"
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_grandes.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from gateway import sdlc_laco


def test_arquivo_grande_nao_vai_inteiro_e_o_pequeno_vai():
    grande = "".join(f"linha_{i} = {i}\n" for i in range(400))
    p = sdlc_laco._prompt_coder("SPEC-AQUI", {"g.py": grande, "p.py": "Z = 1\n"}, "")
    assert "SPEC-AQUI" in p and "linha_399" not in p and "arquivo grande" in p and "g.py" in p
    assert "Z = 1" in p
```

---

## Parte 18 — os modelos da esteira ficam no SSD (`gateway/ai_queue.py`)

Felipe (09/12): o qwen estava sendo baixado de novo; os modelos da esteira têm que estar no SSD. A faxina do disco
apagou o `qwen2.5-coder:3b` e a esteira baixou duas vezes em minutos. Ficam fixos o primeiro degrau da escada (`qwen2.5-coder:3b`), o coder
do laço (`qwen2.5-coder:7b`) e o revisor (`llama3.1:8b`, que tem 8B e não é dos de 14B) (≈ 11,5 GB juntos); os de 14B (≈ 9 GB cada) continuam sob demanda, porque o disco tem ~13 GB livres.
O arquivo é grande e você NÃO o vê: copie o bloco abaixo letra por letra, sem inventar outro trecho.
A resposta tem EXATAMENTE este bloco:
```
=== EDITAR gateway/ai_queue.py ===
<<<<
PROTECTED_CORE_MODELS = {"qwen2.5:0.5b", "nomic-embed-text:latest", "nomic-embed-text",
                         "qwen2.5-coder:7b"}  # 09/12/2026: o coder da esteira SDLC fica no SSD (nunca sai na faxina)
====
PROTECTED_CORE_MODELS = {"qwen2.5:0.5b", "nomic-embed-text:latest", "nomic-embed-text",
                         "qwen2.5-coder:7b", "qwen2.5-coder:3b", "llama3.1:8b"}  # 09/12/2026: modelos da esteira SDLC ficam no SSD (nunca saem na faxina)
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_core.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from gateway import ai_queue


def test_modelos_da_esteira_nunca_saem_na_faxina():
    assert {"qwen2.5-coder:3b", "qwen2.5-coder:7b", "llama3.1:8b"} <= ai_queue.PROTECTED_CORE_MODELS
    assert "qwen2.5:0.5b" in ai_queue.PROTECTED_CORE_MODELS


def test_o_resto_da_fila_continua_inteiro():
    # 09/12: o 3b reescreveu o ai_queue.py inteiro com 12 linhas e o teste acima passou; o auditor pegou.
    from pathlib import Path
    assert len(Path(ai_queue.__file__).read_text().splitlines()) > 1000
    assert hasattr(ai_queue, "MAX_ALLOWED_MODEL_SIZE_GB")
```

---

## Parte 19 — cada entrega passa por um auditor local (`gateway/sdlc_parte.py`)

Felipe (09/12): "valide cada parte com essa llm, e ajuste a spec para ele melhorar". Quando os testes da parte passam,
um modelo local de outra família (`phi4:14b`) lê a parte da spec e o diff entregue e diz onde o código saiu da spec e
o que a spec deixou ambíguo. A resposta vai no resultado (`"auditoria"`); quem escreve a spec lê e corrige a spec.
Erro do auditor não derruba a entrega. A resposta tem EXATAMENTE estes três blocos:
```
=== EDITAR gateway/sdlc_parte.py ===
<<<<
import sys
import argparse
====
import sys
import argparse
import difflib
>>>>
=== fim ===
=== EDITAR gateway/sdlc_parte.py ===
<<<<
                return {"ok": True, "modelo": modelo, "volta": volta}
====
                return {"ok": True, "modelo": modelo, "volta": volta,
                        "auditoria": auditar(spec_txt, n, worktree, originais, pedir)}
>>>>
=== fim ===
=== EDITAR gateway/sdlc_parte.py ===
<<<<
def principal(argv, rodar=rodar):
====
AUDITOR = "phi4:14b"


def auditar(spec_txt, n, worktree, originais, pedir=pedir) -> str:
    parte = re.search(rf"^## Parte {n} .*?(?=\n---\n|\Z)", spec_txt, flags=re.S | re.M).group(0)
    d = ""
    for a, antes in originais.items():
        depois = (Path(worktree) / a).read_text()
        d += "".join(difflib.unified_diff((antes or "").splitlines(True), depois.splitlines(True), a, a))
    prompt = (f"Você audita a entrega de um modelo local. Parte da spec:\n{parte}\n\nDiff entregue:\n{d[-9000:]}\n\n"
              "Os testes da parte já passaram. Responda em pt-BR, até 8 linhas:\n"
              "1. O que o código fez diferente da spec, ou a mais do que ela pede.\n"
              "2. O que a spec deixou ambíguo ou faltando, e que fez ou poderia fazer o modelo errar.\n"
              "Se estiver tudo certo, responda só: OK")
    try:
        return pedir(AUDITOR, prompt, 0.2).strip()
    except Exception as e:
        return f"auditoria falhou: {e}"


def principal(argv, rodar=rodar):
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_auditor.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from gateway import sdlc_parte

M = "=" * 3
SPEC = "Decisões\n---\n## Parte 97 — b\nX deve ser 3\n---\n## Parte 98 — c\n"


def test_entrega_aprovada_volta_com_a_auditoria_do_modelo_auditor(tmp_path):
    (tmp_path / "t.py").write_text("import m\ndef test_m():\n    assert m.X == 3\n")
    vistos = []

    def pedir(modelo, prompt, temperatura):
        vistos.append((modelo, prompt))
        if modelo == sdlc_parte.AUDITOR:
            return "OK"
        return f"{M} m.py {M}\nX = 3\n{M} fim {M}"

    r = sdlc_parte.rodar(SPEC, 97, tmp_path, ["c"], 1, ["t.py"], ["m.py"], pedir=pedir)
    assert r["ok"] is True and r["auditoria"] == "OK"
    assert sdlc_parte.AUDITOR == "phi4:14b"
    prompt_auditor = vistos[-1][1]
    assert "X deve ser 3" in prompt_auditor and "+X = 3" in prompt_auditor and "Parte 98" not in prompt_auditor


def test_auditor_que_falha_nao_derruba_a_entrega(tmp_path):
    (tmp_path / "t.py").write_text("import m\ndef test_m():\n    assert m.X == 3\n")

    def pedir(modelo, prompt, temperatura):
        if modelo == sdlc_parte.AUDITOR:
            raise RuntimeError("fila cheia")
        return f"{M} m.py {M}\nX = 3\n{M} fim {M}"

    r = sdlc_parte.rodar(SPEC, 97, tmp_path, ["c"], 1, ["t.py"], ["m.py"], pedir=pedir)
    assert r["ok"] is True and r["auditoria"].startswith("auditoria falhou")
```

---

## Parte 20 — arquivo grande não pode encolher (`gateway/sdlc_parte.py`)

O auditor achou (09/12): na Parte 18 o `qwen2.5-coder:3b` mandou o `ai_queue.py` INTEIRO com 12 linhas (eram 1221),
apesar do aviso "arquivo grande, use só EDITAR". Regra da ferramenta: depois de escrever, arquivo de `grandes` que
ficou com menos de 80% do tamanho original é erro da volta (volta ao original e tenta de novo).
A resposta tem EXATAMENTE este bloco:
```
=== EDITAR gateway/sdlc_parte.py ===
<<<<
                erro = str(e); continue
            try:
====
                erro = str(e); continue
            encolheu = [a for a in grandes if originais.get(a) and len((worktree / a).read_text()) < 0.8 * len(originais[a])]
            if encolheu:
                erro = "arquivo grande reescrito pela metade: " + ", ".join(encolheu) + ". Use só EDITAR com o trecho exato."
                continue
            try:
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_encolheu.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from gateway import sdlc_parte

M = "=" * 3
SPEC = "Decisões\n---\n## Parte 97 — b\nmude A\n---\n"


def test_grande_reescrito_pela_metade_e_recusado_e_volta_ao_original(tmp_path):
    grande = "".join(f"L{i} = {i}\n" for i in range(200))
    (tmp_path / "g.py").write_text(grande)
    (tmp_path / "t.py").write_text("def test_ok():\n    assert True\n")
    r = sdlc_parte.rodar(SPEC, 97, tmp_path, ["c"], 1, ["t.py"], ["g.py"], grandes=["g.py"],
                         pedir=lambda m, p, t: f"{M} g.py {M}\nA = 1\n{M} fim {M}")
    assert r["ok"] is False and "reescrito pela metade" in r["erro"]
    assert (tmp_path / "g.py").read_text() == grande
```

---

## Parte 21 — auditor sem falso alarme (`gateway/sdlc_parte.py`)

O auditor (09/12) reclamou do que a própria parte mandava fazer (Partes 14 e 15), leu o teste da parte como se fosse o
pedido (Parte 19) e passou de 8 linhas. O teste não vai para o auditor (ele só confere o pedido), e o prompt diz que o
pedido da parte não é erro. A resposta tem EXATAMENTE estes dois blocos:
```
=== EDITAR gateway/sdlc_parte.py ===
<<<<
    parte = re.search(rf"^## Parte {n} .*?(?=\n---\n|\Z)", spec_txt, flags=re.S | re.M).group(0)
====
    parte = re.search(rf"^## Parte {n} .*?(?=\n---\n|\Z)", spec_txt, flags=re.S | re.M).group(0).split("### Teste")[0]
>>>>
=== fim ===
=== EDITAR gateway/sdlc_parte.py ===
<<<<
              "Os testes da parte já passaram. Responda em pt-BR, até 8 linhas:\n"
====
              "A parte da spec acima É o pedido: o que ela manda mudar não é erro. "
              "Os testes da parte já passaram. Responda em pt-BR, até 8 linhas, sem repetir o diff:\n"
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_auditor_prompt.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from gateway import sdlc_parte

SPEC = "Decisões\n---\n## Parte 97 — b\nX deve ser 3\n### Teste\nTESTE-SECRETO\n---\n"


def test_auditor_nao_ve_o_teste_e_sabe_que_a_parte_e_o_pedido(tmp_path):
    (tmp_path / "m.py").write_text("X = 3\n")
    vistos = []
    sdlc_parte.auditar(SPEC, 97, tmp_path, {"m.py": "X = 1\n"}, pedir=lambda m, p, t: vistos.append(p) or "OK")
    assert "X deve ser 3" in vistos[0] and "TESTE-SECRETO" not in vistos[0] and "É o pedido" in vistos[0]
```

---

## Parte 22 — spec dentro do card (`gateway/sdlc.py`, `gateway/sdlc_laco.py`, `gateway/sdlc_agente.py`)

KAN-1431 / sessão Falador (09/12): o card pode trazer a spec no próprio texto, com `**Spec:** card`. Aí a spec é a
descrição inteira do card (não um arquivo do repositório). A app continua precisando do bloco `sdlc` no manifesto.
Os três arquivos são grandes e você NÃO os vê: copie os blocos abaixo letra por letra, sem inventar outro trecho.
A resposta tem EXATAMENTE estes três blocos:
```
=== EDITAR gateway/sdlc.py ===
<<<<
        cards.append({"key": issue["key"], "app": app, "spec": spec, "aceite": aceite.strip("`"), "arquivos": [a.replace("(novo)", "").strip() for a in arquivos.split(",") if a.strip()], "pedido": pedido})
====
        cards.append({"key": issue["key"], "app": app, "spec": spec, "aceite": aceite.strip("`"), "arquivos": [a.replace("(novo)", "").strip() for a in arquivos.split(",") if a.strip()], "pedido": pedido, "descricao": desc})
>>>>
=== fim ===
=== EDITAR gateway/sdlc_laco.py ===
<<<<
    spec = (Path(w) / card["spec"]).read_text()
====
    if card["spec"].strip().lower() == "card":
        spec = card.get("descricao", "")
    else:
        spec = (Path(w) / card["spec"]).read_text()
>>>>
=== fim ===
=== EDITAR gateway/sdlc_agente.py ===
<<<<
            ok = (_pasta(c["app"]) / c["spec"]).is_file()
====
            pasta = _pasta(c["app"])
            ok = c["spec"].strip().lower() == "card" or (pasta / c["spec"]).is_file()
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_spec_card.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import subprocess
from gateway import sdlc, sdlc_laco, sdlc_agente

M = "=" * 3
DESC = "Mude X.\n**Spec:** card\n**Aceite:** `python3 -c 'import a; assert a.X == 3'`\n**Arquivos:** a.py\nX deve ser 3"


def test_card_guarda_a_descricao():
    issues = [{"key": "KAN-5", "fields": {"labels": ["sdlc", "demo", "pronto-para-ia"], "description": DESC}}]
    c = sdlc.cards_prontos(buscar=lambda jql: issues)[0]
    assert c["spec"] == "card" and "X deve ser 3" in c["descricao"]


def test_executar_usa_a_descricao_como_spec(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = tmp_path / "app"; r.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(r)], check=True, capture_output=True)
    (r / "a.py").write_text("X = 1\n")
    subprocess.run(["git", "-C", str(r), "add", "."], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "i"], check=True, capture_output=True)
    prompts = []

    def perguntar(m, p, **k):
        prompts.append(p)
        return f"{M} a.py {M}\nX = 3\n{M} fim {M}" if len(prompts) == 1 else "APROVADO"

    card = {"key": "KAN-5", "spec": "card", "descricao": DESC, "aceite": "python3 -c 'import a; assert a.X == 3'", "arquivos": ["a.py"]}
    res = sdlc_laco.executar(card, r, perguntar)
    assert res["status"] == "aprovado" and "X deve ser 3" in prompts[0]


def test_rodada_nao_pula_card_com_spec_no_card(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc_agente, "_pasta", lambda app: tmp_path)
    vistos = []
    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar",
                        lambda card, pasta, perguntar: vistos.append(card["key"]) or {"status": "falhou", "voltas": 1, "diff": "", "motivo": "x"})

    class J:
        def mover(self, k, s): pass
        def comentar(self, k, t): pass
        def tirar_label(self, k, l): pass

    sdlc_agente._rodada(J(), cards=lambda: [{"key": "KAN-5", "app": "demo", "spec": "card", "descricao": DESC}])
    assert vistos == ["KAN-5"]
```

---

## Parte 23 — vários EDITAR no mesmo arquivo se somam (`gateway/sdlc_laco.py`)

Furo achado pela sessão Falador (09/12): no `_blocos` do laço, cada EDITAR parte do arquivo ORIGINAL, então só o
último vale. Por isso o KAN-1469 (3 EDITAR no mesmo arquivo) falhou em todos os modelos, e a ferramenta
`sdlc_parte` (que usa este `_blocos`) reprovou partes com 2 EDITAR que estavam certas. Cada EDITAR parte do que os
anteriores já editaram. A resposta tem EXATAMENTE este bloco:
```
=== EDITAR gateway/sdlc_laco.py ===
<<<<
        if caminho not in atuais or antigo + "\n" not in atuais[caminho]:
            raise SdlcErro(f"trecho não encontrado em {caminho}")
        achados[caminho] = atuais[caminho].replace(antigo + "\n", novo + "\n", 1)
====
        base = achados.get(caminho, atuais.get(caminho))
        if base is None or antigo + "\n" not in base:
            raise SdlcErro(f"trecho não encontrado em {caminho}")
        achados[caminho] = base.replace(antigo + "\n", novo + "\n", 1)
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_editar_soma.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from gateway import sdlc_laco

M = "=" * 3


def _ed(antigo, novo):
    return f"{M} EDITAR a.py {M}\n<<<<\n{antigo}\n====\n{novo}\n>>>>\n{M} fim {M}\n"


def test_tres_editar_no_mesmo_arquivo_valem_todos():
    atuais = {"a.py": "A = 1\nB = 1\nC = 1\n"}
    r = sdlc_laco._blocos(_ed("A = 1", "A = 2") + _ed("B = 1", "B = 2") + _ed("C = 1", "C = 2"), atuais)
    assert r["a.py"] == "A = 2\nB = 2\nC = 2\n"


def test_editar_pode_usar_o_que_o_anterior_escreveu():
    r = sdlc_laco._blocos(_ed("A = 1", "A = 2") + _ed("A = 2", "A = 3"), {"a.py": "A = 1\n"})
    assert r["a.py"] == "A = 3\n"
```

---

## Parte 24 — demandas na tela, com a situação de cada card (`gateway/sdlc_agente.py`, `gateway/static/esteira.html`)

O Felipe (10/12) abriu a tela e quis ver as demandas. A tela mostra só as tarefas dos modelos, e o card pulado
(KAN-1468, Falador sem bloco `sdlc`) aparece sem motivo. Agora a rodada guarda `demandas`: uma linha por card, com
app e situação (`card incompleto: ...`, `pulado: <motivo>`, `escolhido` ou `na fila`). A tela mostra essa lista.
A resposta tem EXATAMENTE estes 4 blocos (copie letra por letra):
```
=== EDITAR gateway/sdlc_agente.py ===
<<<<
    prontos = [c for c in cards() if not c.get("erro")]
    pulados, card = [], None
====
    todos = cards()
    prontos = [c for c in todos if not c.get("erro")]
    demandas = [{"key": c["key"], "app": c.get("app", ""), "situacao": "card incompleto: " + c["erro"]}
                for c in todos if c.get("erro")]
    pulados, card = [], None
>>>>
=== fim ===
=== EDITAR gateway/sdlc_agente.py ===
<<<<
            ok = c["spec"].strip().lower() == "card" or (pasta / c["spec"]).is_file()
        except SdlcErro:
            ok = False
        if ok:
            card = c
            break
        pulados.append(c["key"])
    db.kv_set("sdlc_ultima_rodada", {"quando": time.time(), "cards": [c["key"] for c in prontos], "pulados": pulados,
                                     "escolhido": card["key"] if card else None})
====
            ok = c["spec"].strip().lower() == "card" or (pasta / c["spec"]).is_file()
            motivo = f"spec {c['spec']} não existe em {pasta}"
        except SdlcErro as e:
            ok, motivo = False, str(e)
        if ok:
            card = c
            break
        pulados.append(c["key"])
        demandas.append({"key": c["key"], "app": c["app"], "situacao": "pulado: " + motivo})
    if card:
        demandas.append({"key": card["key"], "app": card["app"], "situacao": "escolhido"})
    vistos = set(pulados) | ({card["key"]} if card else set())
    demandas += [{"key": c["key"], "app": c["app"], "situacao": "na fila"} for c in prontos if c["key"] not in vistos]
    db.kv_set("sdlc_ultima_rodada", {"quando": time.time(), "cards": [c["key"] for c in prontos], "pulados": pulados,
                                     "escolhido": card["key"] if card else None, "demandas": demandas})
>>>>
=== fim ===
=== EDITAR gateway/static/esteira.html ===
<<<<
<table id="esteira">
====
<h2>Demandas</h2>
<table><thead><tr><th>Card</th><th>App</th><th>Situação</th></tr></thead><tbody id="demandas"></tbody></table>
<h2>Execuções</h2>
<table id="esteira">
>>>>
=== fim ===
=== EDITAR gateway/static/esteira.html ===
<<<<
    const tbody = document.getElementById("tbody");
====
    document.getElementById("demandas").innerHTML = ((u && u.demandas) || [])
        .map(d => `<tr><td><a href="https://feelipflose.atlassian.net/browse/${esc(d.key)}" target="_blank">${esc(d.key)}</a></td><td>${esc(d.app)}</td><td>${esc(d.situacao)}</td></tr>`).join("");
    const tbody = document.getElementById("tbody");
>>>>
=== fim ===
```
(São 4 blocos: 2 no `sdlc_agente.py` e 2 no `esteira.html`.)

### Teste
`tests/test_sdlc_demandas.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from pathlib import Path

from gateway import db, sdlc_agente
from gateway.sdlc import SdlcErro


class J:
    def mover(self, k, st):
        pass

    def comentar(self, k, t):
        pass

    def tirar_label(self, k, l):
        pass


def test_rodada_guarda_demandas_com_situacao(tmp_path, monkeypatch):
    (tmp_path / "s.md").write_text("x")

    def pasta(app):
        if app == "sem":
            raise SdlcErro("app sem sem bloco sdlc no manifesto")
        return tmp_path

    monkeypatch.setattr(sdlc_agente, "_pasta", pasta)
    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar",
                        lambda card, pasta, perguntar: {"status": "falhou", "voltas": 1, "diff": "", "motivo": "x"})
    cards = [{"key": "KAN-0", "erro": "falta app"},
             {"key": "KAN-1", "app": "sem", "spec": "s.md"},
             {"key": "KAN-2", "app": "boa", "spec": "nao.md"},
             {"key": "KAN-3", "app": "boa", "spec": "s.md"},
             {"key": "KAN-4", "app": "boa", "spec": "s.md"}]
    sdlc_agente._rodada(J(), cards=lambda: cards)
    d = {x["key"]: x["situacao"] for x in db.kv_get("sdlc_ultima_rodada")["demandas"]}
    assert d["KAN-0"] == "card incompleto: falta app"
    assert d["KAN-1"] == "pulado: app sem sem bloco sdlc no manifesto"
    assert d["KAN-2"].startswith("pulado: spec nao.md não existe")
    assert d["KAN-3"] == "escolhido" and d["KAN-4"] == "na fila"


def test_tela_mostra_demandas():
    t = (Path(__file__).resolve().parent.parent / "gateway/static/esteira.html").read_text()
    assert 'id="demandas"' in t and "u.demandas" in t and "esc(d.situacao)" in t
    assert 'id="esteira"' in t and t.count("setInterval(fetchStatus, 5000);") == 1
```

---

## Parte 25 — a tela segue o modelo do painel do Gateway (`gateway/static/esteira.html`)

O Felipe (10/12): a tela da esteira não seguiu o modelo do Gateway (cores e formato). Ela passa a usar as mesmas
variáveis de cor do painel (`--bg`, `--card`, `--line`, `--accent`, claro e escuro), o mesmo cabeçalho fixo com
"🛰️ Gateway" e link para o painel (`/`), e o conteúdo dentro de `<main>`. Cada tabela fica numa caixa `.tbl`.
A resposta tem EXATAMENTE estes 5 blocos (copie letra por letra):
```
=== EDITAR gateway/static/esteira.html ===
<<<<
<style>
body{font-family:-apple-system,sans-serif;margin:20px;background:#111;color:#eee}
.colunas{display:flex;gap:12px;margin-bottom:20px}
.coluna{flex:1;background:#1c1c1c;border-radius:8px;padding:10px}
.coluna h2{font-size:14px;margin:0 0 8px}
.cartao{background:#2a2a2a;border-radius:6px;padding:6px;margin-bottom:6px;font-size:12px}
table{width:100%;border-collapse:collapse;font-size:13px}
td,th{border-bottom:1px solid #333;padding:6px;text-align:left;vertical-align:top}
#rodada{font-size:12px;color:#aaa;margin-bottom:12px}
</style>
====
<style>
:root{--bg:#f6f7f9;--card:#fff;--fg:#14171c;--muted:#667085;--line:#e4e7ec;--accent:#2563eb;--ok:#12805c;--warn:#b54708;--bad:#c01048;--chip:#eef2f6}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#0f1115;--card:#171a21;--fg:#e8eaee;--muted:#98a2b3;--line:#2a2f3a;--accent:#60a5fa;--ok:#34d399;--warn:#fbbf24;--bad:#fb7185;--chip:#222733}}
:root[data-theme=dark]{--bg:#0f1115;--card:#171a21;--fg:#e8eaee;--muted:#98a2b3;--line:#2a2f3a;--accent:#60a5fa;--ok:#34d399;--warn:#fbbf24;--bad:#fb7185;--chip:#222733}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
header{display:flex;align-items:center;gap:12px;padding:10px 16px;border-bottom:1px solid var(--line);background:var(--card);position:sticky;top:0;z-index:2;flex-wrap:wrap}
header b{font-size:16px}nav{display:flex;gap:4px;flex-wrap:wrap}
nav a{padding:6px 10px;border-radius:8px;color:var(--muted);text-decoration:none;cursor:pointer}nav a.on{background:var(--chip);color:var(--fg);font-weight:600}
main{max-width:1180px;margin:0 auto;padding:16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px}
.card h3{margin:0 0 6px;font-size:15px;display:flex;justify-content:space-between;align-items:center;gap:8px}
.muted{color:var(--muted)}.small{font-size:12px}
.colunas{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:16px}
.coluna{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px}
.coluna h2{font-size:15px;margin:0 0 8px}
.cartao{background:var(--chip);border-radius:8px;padding:6px 8px;margin-bottom:6px;font-size:12px}
.tbl{border:1px solid var(--line);border-radius:10px;background:var(--card);margin-bottom:16px;overflow:auto}
button{font:inherit;border:1px solid var(--line);background:var(--card);color:var(--fg);padding:5px 10px;border-radius:8px;cursor:pointer}
button:hover{border-color:var(--accent)}button.primary{background:var(--accent);border-color:var(--accent);color:#fff}button.danger{color:var(--bad);border-color:var(--bad)}
table{width:100%;border-collapse:collapse;font-size:13px}th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);vertical-align:top}th{color:var(--muted);font-weight:500;position:sticky;top:0;background:var(--card)}
h2{font-size:15px}a{color:var(--accent)}
#rodada{margin-bottom:12px}
</style>
>>>>
=== fim ===
=== EDITAR gateway/static/esteira.html ===
<<<<
<body>
<h1>Esteira SDLC</h1>
<div id="rodada"></div>
====
<body>
<header>
  <b>🛰️ Gateway</b>
  <nav><a href="/">Painel</a><a class="on">Esteira SDLC</a></nav>
</header>
<main>
<div id="rodada" class="muted small"></div>
>>>>
=== fim ===
=== EDITAR gateway/static/esteira.html ===
<<<<
<table><thead><tr><th>Card</th><th>App</th><th>Situação</th></tr></thead><tbody id="demandas"></tbody></table>
====
<div class="tbl"><table><thead><tr><th>Card</th><th>App</th><th>Situação</th></tr></thead><tbody id="demandas"></tbody></table></div>
>>>>
=== fim ===
=== EDITAR gateway/static/esteira.html ===
<<<<
</tbody>
</table>
<script>
====
</tbody>
</table>
</div>
</main>
<script>
>>>>
=== fim ===
```
E o 5º bloco:
```
=== EDITAR gateway/static/esteira.html ===
<<<<
<table id="esteira">
====
<div class="tbl"><table id="esteira">
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_tela_modelo.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from pathlib import Path

R = Path(__file__).resolve().parent.parent / "gateway"
T = (R / "static/esteira.html").read_text()
P = (R / "panel.html").read_text()


def test_tela_usa_as_cores_do_painel():
    raiz = next(l for l in P.splitlines() if l.startswith(":root{"))
    assert raiz in T and "prefers-color-scheme:dark" in T
    assert "#111" not in T and "#1c1c1c" not in T


def test_tela_tem_cabecalho_e_main_do_gateway():
    assert "<header>" in T and "🛰️ Gateway" in T and 'href="/"' in T
    assert T.count("<main>") == 1 and T.count("</main>") == 1
    assert T.count('class="tbl"') == 2 and T.count("</div>\n</main>") == 1
    assert 'id="demandas"' in T and 'id="esteira"' in T and T.count("setInterval(fetchStatus, 5000);") == 1
```

---

## Parte 26 — o coder 14b também fica no SSD (`gateway/ai_queue.py`)

Felipe (10/12): "Fixa só o coder 14b". Na Parte 25 a escada subiu para o `qwen2.5-coder:14b` e ele foi baixado de
novo (≈ 9 GB). Ele entra nos modelos fixos; o `phi4:14b` (auditor) continua sob demanda, por falta de espaço.
O arquivo é grande e você NÃO o vê: copie o bloco abaixo letra por letra, sem inventar outro trecho.
A resposta tem EXATAMENTE este bloco:
```
=== EDITAR gateway/ai_queue.py ===
<<<<
                         "qwen2.5-coder:7b", "qwen2.5-coder:3b", "llama3.1:8b"}  # 09/12/2026: modelos da esteira SDLC ficam no SSD (nunca saem na faxina)
====
                         "qwen2.5-coder:7b", "qwen2.5-coder:3b", "llama3.1:8b",
                         "qwen2.5-coder:14b"}  # 09-10/12/2026: modelos da esteira SDLC ficam no SSD (nunca saem na faxina)
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_core14.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from pathlib import Path

from gateway import ai_queue


def test_coder_14b_fica_no_ssd_e_o_auditor_nao():
    assert "qwen2.5-coder:14b" in ai_queue.PROTECTED_CORE_MODELS
    assert "phi4:14b" not in ai_queue.PROTECTED_CORE_MODELS
    assert {"qwen2.5-coder:3b", "qwen2.5-coder:7b", "llama3.1:8b", "qwen2.5:0.5b"} <= ai_queue.PROTECTED_CORE_MODELS
    assert len(Path(ai_queue.__file__).read_text().splitlines()) > 1000
```

---

## Parte 27 — o qwen2.5-coder:14b é o tech lead: aprova ou arruma (`gateway/sdlc_laco.py`, `gateway/sdlc_parte.py`)

Felipe (10/12): "o 14b vem como tech lead e aprova ou arruma o q precisa". O coder pequeno (3b/7b) escreve; quando
o teste de aceite passa, o `qwen2.5-coder:14b` (fixo no SSD desde a Parte 26) lê a spec, o diff e os arquivos e
responde APROVADO ou blocos EDITAR que arrumam. O ajuste dele é aplicado e testado de novo: passou, fica; quebrou,
volta a entrega do coder (aprovada, com o motivo guardado). Reprovar com citação da spec continua valendo. O
auditor da ferramenta `sdlc_parte` também passa a ser o 14b (o `phi4:14b` não fica no SSD).
A resposta tem EXATAMENTE estes 4 blocos (copie letra por letra):
```
=== EDITAR gateway/sdlc_laco.py ===
<<<<
        revisor = "llama3.1:8b"
====
        revisor = "qwen2.5-coder:14b"
>>>>
=== fim ===
=== EDITAR gateway/sdlc_laco.py ===
<<<<
def _prompt_revisor(spec, d):
    prompt = f"Spec:\n{spec}\n\n"
    prompt += f"Diff:\n{d}\n\n"
====
def _prompt_revisor(spec, d, atuais=None):
    prompt = f"Spec:\n{spec}\n\n"
    prompt += f"Diff:\n{d}\n\n"
    for caminho, conteudo in (atuais or {}).items():
        if conteudo.count("\n") <= 300:
            prompt += f"=== {caminho} ===\n{conteudo}=== fim ===\n\n"
    prompt += ("Você é o tech lead. Se algo do diff precisa de ajuste para obedecer à spec, NÃO reprove: responda só "
               "com blocos EDITAR que arrumam (=== EDITAR caminho ===, <<<<, trecho atual exato, ====, trecho novo, "
               ">>>>, === fim ===).\n")
>>>>
=== fim ===
=== EDITAR gateway/sdlc_laco.py ===
<<<<
        d = diff(w)
        r = perguntar(revisor, _prompt_revisor(spec, d), temperatura=0.2)
        if r.strip().upper().startswith("APROVADO"):
            return {"status": "aprovado", "voltas": volta, "diff": d, "motivo": ""}
====
        d = diff(w)
        atuais = {c: (w / c).read_text() if (w / c).exists() else "" for c in card["arquivos"]}
        r = perguntar(revisor, _prompt_revisor(spec, d, atuais), temperatura=0.2)
        if r.strip().upper().startswith("APROVADO"):
            return {"status": "aprovado", "voltas": volta, "diff": d, "motivo": ""}
        if "=== EDITAR " in r:
            try:
                escrever(w, card["arquivos"], _blocos(r, atuais))
                t = testar(w, card["aceite"])
            except SdlcErro as e:
                t = {"ok": False, "saida": str(e)}
            if t["ok"]:
                return {"status": "aprovado", "voltas": volta, "diff": diff(w), "motivo": "tech lead ajustou"}
            escrever(w, card["arquivos"], atuais)
            return {"status": "aprovado", "voltas": volta, "diff": d,
                    "motivo": "ajuste do tech lead não passou no teste; ficou a entrega do coder: " + t["saida"][-200:]}
>>>>
=== fim ===
=== EDITAR gateway/sdlc_parte.py ===
<<<<
AUDITOR = "phi4:14b"
====
AUDITOR = "qwen2.5-coder:14b"
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_tech_lead.py` (vem pronto da spec; o coder NÃO escreve este arquivo). E nos testes antigos:
`test_sdlc_revisor.py` espera `revisor == "qwen2.5-coder:14b"` e `test_sdlc_auditor.py` espera
`AUDITOR == "qwen2.5-coder:14b"`.
```python
import subprocess

from gateway import sdlc, sdlc_laco, sdlc_parte

M = "=" * 3


def _repo(tmp_path):
    r = tmp_path / "app"; r.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(r)], check=True, capture_output=True)
    (r / "a.py").write_text("X = 1\nY = 1\n")
    (r / "docs/specs").mkdir(parents=True); (r / "docs/specs/KAN-9.md").write_text("X deve ser 3 e Y deve ser 5")
    subprocess.run(["git", "-C", str(r), "add", "."], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "i"],
                   check=True, capture_output=True)
    return r


CARD = {"key": "KAN-9", "app": "demo", "spec": "docs/specs/KAN-9.md",
        "aceite": "python3 -c 'import a; assert a.X == 3'", "arquivos": ["a.py"]}
CODER = f"{M} a.py {M}\nX = 3\nY = 1\n{M} fim {M}"


def _ed(antigo, novo):
    return f"{M} EDITAR a.py {M}\n<<<<\n{antigo}\n====\n{novo}\n>>>>\n{M} fim {M}\n"


def _rodar(tmp_path, monkeypatch, resposta_tl):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    vistos = []

    def perguntar(modelo, prompt, **k):
        vistos.append((modelo, prompt))
        return resposta_tl if modelo == "qwen2.5-coder:14b" else CODER

    res = sdlc_laco.executar(CARD, r, perguntar)
    return res, vistos, sdlc.preparar(r, "KAN-9")


def test_tech_lead_arruma_e_o_ajuste_fica(tmp_path, monkeypatch):
    res, vistos, w = _rodar(tmp_path, monkeypatch, _ed("Y = 1", "Y = 5"))
    assert res["status"] == "aprovado" and res["motivo"] == "tech lead ajustou"
    assert (w / "a.py").read_text() == "X = 3\nY = 5\n" and "+Y = 5" in res["diff"]
    modelo, prompt = vistos[-1]
    assert modelo == "qwen2.5-coder:14b" and "tech lead" in prompt and "=== a.py ===\nX = 3\nY = 1\n" in prompt


def test_ajuste_que_quebra_o_teste_volta_a_entrega_do_coder(tmp_path, monkeypatch):
    res, _, w = _rodar(tmp_path, monkeypatch, _ed("X = 3", "X = 9"))
    assert res["status"] == "aprovado" and res["motivo"].startswith("ajuste do tech lead não passou")
    assert (w / "a.py").read_text() == "X = 3\nY = 1\n"


def test_tech_lead_aprova(tmp_path, monkeypatch):
    res, _, _ = _rodar(tmp_path, monkeypatch, "APROVADO")
    assert {k: res[k] for k in ("status", "voltas", "motivo")} == {"status": "aprovado", "voltas": 1, "motivo": ""}


def test_auditor_da_ferramenta_e_o_14b():
    assert sdlc_parte.AUDITOR == "qwen2.5-coder:14b"
```

---

## Parte 28 — a esteira vira uma aba do painel do Gateway (`gateway/panel.html`)

> **Substituída pela Parte 30** (Felipe, 10/12: "não está no mesmo padrão da fila de IA"). Não rode esta parte.

Felipe (10/12): "eu quero ver no gateway a esteira, o html precisa estar la". A esteira ganha a aba "Esteira SDLC"
no painel (`/`), no mesmo formato das outras abas: lê `/v1/admin/sdlc` (o painel já está logado como admin) e mostra
a última rodada, as demandas (Parte 24), as tarefas dos modelos por situação e as execuções, com o botão aplicar.
A página `/static/esteira.html` continua existindo (sem login). Mexa só nestas duas linhas do painel.
A resposta tem EXATAMENTE estes 2 blocos (copie letra por letra):
```
=== EDITAR gateway/panel.html ===
<<<<
const TABS=[["overview","Visão geral"],["apps","Apps"],["procs","Processos do Mac"],["ai","Fila de IA"],["modelos","Modelos"],["disco","Disco"],["whatsapp","WhatsApp"],["catalog","Catálogo"],["jira","Jira"],["audit","Auditoria"]];
====
const TABS=[["overview","Visão geral"],["apps","Apps"],["procs","Processos do Mac"],["ai","Fila de IA"],["modelos","Modelos"],["disco","Disco"],["whatsapp","WhatsApp"],["catalog","Catálogo"],["jira","Jira"],["esteira","Esteira SDLC"],["audit","Auditoria"]];
>>>>
=== fim ===
=== EDITAR gateway/panel.html ===
<<<<
const VIEWS={
====
const VIEWS={
async esteira(v){const d=await api("/v1/admin/sdlc");const u=d.ultima_rodada||{};
 const col=s=>d.tarefas.filter(t=>t.status===s).map(t=>`<span class="chip">${esc(t.model)} · ${esc(t.segundos)}s</span>`).join("")||'<span class="muted small">—</span>';
 v.innerHTML=`<div class="muted small" style="margin-bottom:8px">Última rodada: ${u.quando?new Date(u.quando*1000).toLocaleString("pt-BR"):"—"} · escolhido: ${esc(u.escolhido||"nenhum")}</div>
 <div class="card" style="margin-bottom:12px"><h3>Demandas</h3><div class="tbl"><table><tr><th>Card</th><th>App</th><th>Situação</th></tr>${(u.demandas||[]).map(x=>`<tr><td><a href="https://feelipflose.atlassian.net/browse/${esc(x.key)}" target="_blank">${esc(x.key)}</a></td><td>${esc(x.app)}</td><td>${esc(x.situacao)}</td></tr>`).join("")||'<tr><td colspan="3" class="muted">Nenhuma demanda na última rodada.</td></tr>'}</table></div></div>
 <div class="grid" style="margin-bottom:12px">${[["queued","Fila"],["running","Rodando"],["completed","Feito"],["failed","Falhou"]].map(([s,n])=>`<div class="card"><h3>${n}</h3>${col(s)}</div>`).join("")}</div>
 <div class="card"><h3>Execuções</h3><div class="tbl"><table><tr><th>Card</th><th>App</th><th>Status</th><th>Voltas</th><th>Motivo</th><th></th></tr>${d.execucoes.slice().reverse().map(e=>`<tr><td>${esc(e.key)}</td><td>${esc(e.app)}</td><td>${esc(e.status)}</td><td>${esc(e.voltas)}</td><td class="small">${esc(e.motivo)}</td><td>${e.status==="aprovado"?`<button class="primary" onclick="act('Aplicar ${esc(e.key)}',()=>post('/v1/admin/sdlc/${esc(e.key)}/aplicar'))">aplicar</button>`:""}</td></tr>`).join("")||'<tr><td colspan="6" class="muted">Nenhuma execução ainda.</td></tr>'}</table></div></div>`},
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_aba_painel.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from pathlib import Path

P = (Path(__file__).resolve().parent.parent / "gateway/panel.html").read_text()


def test_painel_tem_a_aba_da_esteira():
    assert '["esteira","Esteira SDLC"]' in P and '["audit","Auditoria"]];' in P
    assert 'async esteira(v){const d=await api("/v1/admin/sdlc")' in P
    assert "u.demandas" in P and "d.execucoes" in P and "/v1/admin/sdlc/${esc(e.key)}/aplicar" in P


def test_o_resto_do_painel_continua_inteiro():
    assert P.count("const VIEWS={") == 1 and 'async overview(v){const o=await api("/v1/overview");' in P
    assert len(P.splitlines()) > 250 and P.rstrip().endswith("</html>")
```

---

## Parte 29 — métricas de controle da esteira (`gateway/sdlc_parte.py`, `gateway/sdlc_painel.py`)

Felipe (10/12): o Claude é o dono da esteira e precisa de "métricas de controle". Cada rodada da ferramenta
`sdlc_parte` passa a ficar gravada no banco (kv `sdlc_partes`, as últimas 200), e `/v1/sdlc` ganha `metricas`:
cards (quantos terminaram, % aprovados, % na primeira volta, ajustes do tech lead, minutos em média) e partes
(quantas, % ok, % ok na primeira volta, quantas cada modelo entregou). Use `r.get(...)`: o resultado pode vir sem
alguma chave.
**Atenção aos nomes, que são diferentes de propósito:** execução de card usa `voltas` (com s); parte usa `volta`
(sem s). Não troque um pelo outro (na 1ª rodada o 7b trocou `voltas` por `volta` e a métrica deu 0). A resposta tem EXATAMENTE estes 4 blocos (copie letra por letra):
```
=== EDITAR gateway/sdlc_parte.py ===
<<<<
import difflib
====
import difflib
import time
>>>>
=== fim ===
=== EDITAR gateway/sdlc_parte.py ===
<<<<
def principal(argv, rodar=rodar):
====
def registrar(n, r, segundos):
    from . import db
    item = {"parte": n, "ok": bool(r.get("ok")), "modelo": r.get("modelo", ""), "volta": r.get("volta", 0),
            "segundos": round(segundos), "quando": time.time(),
            "auditoria": (r.get("auditoria") or "")[:300], "erro": (r.get("erro") or "")[-300:]}
    db.kv_set("sdlc_partes", ((db.kv_get("sdlc_partes") or []) + [item])[-200:])
    return item


def principal(argv, rodar=rodar):
>>>>
=== fim ===
=== EDITAR gateway/sdlc_parte.py ===
<<<<
    r = rodar(Path(a.spec).read_text(), a.n, Path(a.worktree), a.modelos, a.voltas, a.testes, a.arquivos, a.grandes)
====
    inicio = time.time()
    r = rodar(Path(a.spec).read_text(), a.n, Path(a.worktree), a.modelos, a.voltas, a.testes, a.arquivos, a.grandes)
    registrar(a.n, r, time.time() - inicio)
>>>>
=== fim ===
=== EDITAR gateway/sdlc_painel.py ===
<<<<
    return {"tarefas": tarefas, "execucoes": execucoes, "ultima_rodada": db.kv_get("sdlc_ultima_rodada")}
====
    return {"tarefas": tarefas, "execucoes": execucoes, "ultima_rodada": db.kv_get("sdlc_ultima_rodada"),
            "metricas": _metricas(execucoes, db.kv_get("sdlc_partes") or [])}


def _metricas(execucoes, partes):
    fim = [e for e in execucoes if e.get("status") in ("aprovado", "aplicado", "reprovado", "falhou")]
    ok = [e for e in fim if e["status"] in ("aprovado", "aplicado")]
    pct = lambda a, b: round(100 * a / b) if b else None
    por_modelo = {}
    for p in partes:
        if p.get("ok"):
            por_modelo[p["modelo"]] = por_modelo.get(p["modelo"], 0) + 1
    tempos = [e["fim"] - e["inicio"] for e in fim if e.get("fim") is not None and e.get("inicio") is not None]
    return {"cards": len(fim), "cards_aprovados_pct": pct(len(ok), len(fim)),
            "cards_primeira_volta_pct": pct(sum(1 for e in ok if e.get("voltas") == 1), len(fim)),
            "cards_tech_lead_ajustou": sum(1 for e in execucoes if e.get("motivo") == "tech lead ajustou"),
            "cards_minutos_medio": round(sum(tempos) / 60 / len(tempos), 1) if tempos else None,
            "partes": len(partes), "partes_ok_pct": pct(sum(1 for p in partes if p.get("ok")), len(partes)),
            "partes_primeira_volta_pct": pct(sum(1 for p in partes if p.get("ok") and p.get("volta") == 1), len(partes)),
            "partes_por_modelo": por_modelo}
>>>>
=== fim ===
```
(São 4 blocos: 3 no `sdlc_parte.py` e 1 no `sdlc_painel.py`.)

### Teste
`tests/test_sdlc_metricas.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from gateway import db, sdlc_painel, sdlc_parte


def test_registrar_guarda_a_parte_no_banco():
    sdlc_parte.registrar(24, {"ok": True, "modelo": "qwen2.5-coder:7b", "volta": 1, "auditoria": "OK"}, 61.4)
    sdlc_parte.registrar(25, {"ok": False, "modelo": "qwen2.5-coder:14b", "volta": 2, "erro": "x" * 999}, 300)
    p = db.kv_get("sdlc_partes")
    assert [x["parte"] for x in p] == [24, 25] and p[0]["segundos"] == 61 and p[0]["ok"] is True
    assert len(p[1]["erro"]) == 300 and p[1]["auditoria"] == ""


def test_principal_registra(tmp_path):
    spec = tmp_path / "s.md"; spec.write_text("x")
    argv = [str(spec), "7", str(tmp_path), "--modelos", "m", "--testes", "t.py", "--arquivos", "a.py"]
    sdlc_parte.principal(argv, rodar=lambda *a: {"ok": True})
    assert db.kv_get("sdlc_partes")[-1]["parte"] == 7


def test_metricas():
    ex = [{"status": "aplicado", "voltas": 1, "motivo": "", "inicio": 0, "fim": 120},
          {"status": "aprovado", "voltas": 2, "motivo": "tech lead ajustou", "inicio": 0, "fim": 240},
          {"status": "falhou", "voltas": 3, "motivo": "x", "inicio": 0, "fim": 360},
          {"status": "rodando", "voltas": 0}]
    partes = [{"ok": True, "modelo": "a", "volta": 1}, {"ok": True, "modelo": "a", "volta": 2},
              {"ok": False, "modelo": "b", "volta": 2}, {"ok": True, "modelo": "b", "volta": 1}]
    m = sdlc_painel._metricas(ex, partes)
    assert m["cards"] == 3 and m["cards_aprovados_pct"] == 67 and m["cards_primeira_volta_pct"] == 33
    assert m["cards_tech_lead_ajustou"] == 1 and m["cards_minutos_medio"] == 4.0
    assert m["partes"] == 4 and m["partes_ok_pct"] == 75 and m["partes_primeira_volta_pct"] == 50
    assert m["partes_por_modelo"] == {"a": 2, "b": 1}
    assert sdlc_painel._metricas([], []) ["cards_aprovados_pct"] is None


def test_estado_traz_metricas():
    assert "metricas" in sdlc_painel._estado()
```

---

## Parte 30 — aba "Esteira SDLC" no painel, no padrão da aba Fila de IA (`gateway/panel.html`)

Felipe (10/12): "não está no mesmo padrão da fila de IA". A aba segue o mesmo padrão: KPIs no topo
(`.kpis` / `.card kpi` / `.v`), depois cartões `.card` com `<h3>` e tabelas, e "Modelos trabalhando" em linhas como a
`taskRow` da fila. Usa `metricas` da Parte 29. Os auxiliares `api`, `esc`, `dot`, `ago`, `act` e `post` já existem no painel.
Mexa só nestas duas linhas. A resposta tem EXATAMENTE estes 2 blocos (copie letra por letra):
```
=== EDITAR gateway/panel.html ===
<<<<
const TABS=[["overview","Visão geral"],["apps","Apps"],["procs","Processos do Mac"],["ai","Fila de IA"],["modelos","Modelos"],["disco","Disco"],["whatsapp","WhatsApp"],["catalog","Catálogo"],["jira","Jira"],["audit","Auditoria"]];
====
const TABS=[["overview","Visão geral"],["apps","Apps"],["procs","Processos do Mac"],["ai","Fila de IA"],["esteira","Esteira SDLC"],["modelos","Modelos"],["disco","Disco"],["whatsapp","WhatsApp"],["catalog","Catálogo"],["jira","Jira"],["audit","Auditoria"]];
>>>>
=== fim ===
=== EDITAR gateway/panel.html ===
<<<<
const VIEWS={
====
const VIEWS={
async esteira(v){const d=await api("/v1/admin/sdlc");const u=d.ultima_rodada||{};const m=d.metricas||{};const pc=x=>x==null?"-":x+"%";
 const rod=d.tarefas.filter(t=>t.status==="running"),esp=d.tarefas.filter(t=>t.status==="queued");
 const cor={aprovado:"var(--ok)",aplicado:"var(--ok)",reprovado:"var(--warn)",falhou:"var(--bad)"};
 v.innerHTML=`<div class="kpis"><div class="card kpi"><div class="muted small">Agente</div><div class="v">${dot(!!u.quando)}${u.quando?"rodou há "+ago(u.quando):"sem rodada"}</div></div>
 <div class="card kpi"><div class="muted small">Cards aprovados</div><div class="v">${pc(m.cards_aprovados_pct)} <span class="muted small">de ${m.cards??0}</span></div></div>
 <div class="card kpi"><div class="muted small">Na primeira volta</div><div class="v">${pc(m.cards_primeira_volta_pct)}</div></div>
 <div class="card kpi"><div class="muted small">Tempo médio por card</div><div class="v">${m.cards_minutos_medio??"-"} min</div></div>
 <div class="card kpi"><div class="muted small">Partes ok</div><div class="v">${pc(m.partes_ok_pct)} <span class="muted small">de ${m.partes??0}</span></div></div></div>
 <div class="card"><h3>Demandas <span class="muted small">escolhido: ${esc(u.escolhido||"nenhum")}</span></h3><table><tr><th>Card</th><th>App</th><th>Situação</th></tr>${(u.demandas||[]).map(x=>`<tr><td><a href="https://feelipflose.atlassian.net/browse/${esc(x.key)}" target="_blank">${esc(x.key)}</a></td><td>${esc(x.app)}</td><td>${esc(x.situacao)}</td></tr>`).join("")||'<tr><td colspan="3" class="muted">Nenhuma demanda na última rodada.</td></tr>'}</table></div>
 <div class="card" style="margin-top:10px"><h3>Modelos trabalhando (${rod.length} rodando · ${esp.length} esperando)</h3>${[...rod,...esp].map(t=>`<div class="row" style="justify-content:space-between;border-top:1px solid var(--line);padding-top:6px"><div><b>${esc(t.model)}</b> <span class="muted small">${t.status==="running"?"rodando há "+ago(t.started_at):"entrou "+ago(t.created_at)}</span></div></div>`).join("")||'<span class="muted">nada</span>'}</div>
 <div class="grid" style="margin-top:10px"><div class="card"><h3>Execuções</h3><table><tr><th>Card</th><th>App</th><th>Status</th><th>Voltas</th><th>Motivo</th><th></th></tr>${d.execucoes.slice().reverse().map(e=>`<tr><td>${esc(e.key)}</td><td>${esc(e.app)}</td><td><span class="chip" style="color:${cor[e.status]||"var(--muted)"}">${esc(e.status)}</span></td><td>${esc(e.voltas)}</td><td class="small">${esc(e.motivo)}</td><td>${e.status==="aprovado"?`<button class="primary small" onclick="act('Aplicar ${esc(e.key)}',()=>post('/v1/admin/sdlc/${esc(e.key)}/aplicar'))">aplicar</button>`:""}</td></tr>`).join("")||'<tr><td colspan="6" class="muted">Nenhuma execução ainda.</td></tr>'}</table></div>
 <div class="card"><h3>Partes entregues por modelo</h3><table><tr><th>Modelo</th><th>Entregas</th></tr>${Object.entries(m.partes_por_modelo||{}).map(([k,n])=>`<tr><td>${esc(k)}</td><td>${n}</td></tr>`).join("")||'<tr><td colspan="2" class="muted">nada ainda</td></tr>'}</table></div></div>`},
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_aba_painel.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from pathlib import Path

P = (Path(__file__).resolve().parent.parent / "gateway/panel.html").read_text()


def test_aba_da_esteira_logo_depois_da_fila_de_ia():
    assert '["ai","Fila de IA"],["esteira","Esteira SDLC"],["modelos","Modelos"]' in P


def test_aba_no_padrao_da_fila_de_ia():
    assert 'async esteira(v){const d=await api("/v1/admin/sdlc")' in P
    corpo = P.split("async esteira(v){", 1)[1].split("\nasync overview(v){", 1)[0]
    assert corpo.count('<div class="card kpi">') >= 5 and '<div class="kpis">' in corpo
    for txt in ("u.demandas", "d.execucoes", "m.partes_por_modelo", "Modelos trabalhando", "/v1/admin/sdlc/${esc(e.key)}/aplicar"):
        assert txt in corpo


def test_o_resto_do_painel_continua_inteiro():
    assert P.count("const VIEWS={") == 1 and 'async overview(v){const o=await api("/v1/overview");' in P
    assert len(P.splitlines()) > 250 and P.rstrip().endswith("</html>")
```

---

## Parte 31 — a esteira conta ao vivo o que está fazendo (`gateway/sdlc_agora.py` novo, `gateway/sdlc_agente.py`, `gateway/sdlc_parte.py`, `gateway/sdlc_painel.py`)

Felipe (10/12): a esteira precisa mostrar "o nome da app-spec-modelo", bem visual e ao vivo. O Gateway passa a
gravar o agora da esteira (kv `sdlc_agora`: app, alvo (card ou "Parte N"), spec, etapa, modelo, volta, nota,
quando) e os últimos 30 passos (kv `sdlc_passos`). As etapas são `card`, `coder`, `testes`, `tech_lead`, `pronto`
e `falhou`. O `vivo()` embrulha a função que chama o modelo: antes do coder marca `coder` (volta +1), depois dele
marca `testes`, e antes do tech lead marca `tech_lead`. `/v1/sdlc` ganha `agora` e `passos`.
A resposta tem EXATAMENTE estes blocos (copie letra por letra). O primeiro é um arquivo novo inteiro:
```
=== gateway/sdlc_agora.py ===
import time
from . import db

ETAPAS = ["card", "coder", "testes", "tech_lead", "pronto", "falhou"]


def marcar(app, alvo, spec, etapa, modelo="", volta=0, nota=""):
    agora = {"app": app, "alvo": alvo, "spec": spec, "etapa": etapa, "modelo": modelo, "volta": volta,
             "nota": nota, "quando": time.time()}
    db.kv_set("sdlc_agora", agora)
    db.kv_set("sdlc_passos", ((db.kv_get("sdlc_passos") or []) + [agora])[-30:])
    return agora


def vivo(app, alvo, spec, pedir, lider):
    volta = {"n": 0}

    def embrulhado(modelo, prompt, temperatura=0.2, **_):
        if modelo == lider and volta["n"] > 0:
            marcar(app, alvo, spec, "tech_lead", modelo, volta["n"])
            return pedir(modelo, prompt, temperatura)
        volta["n"] += 1
        marcar(app, alvo, spec, "coder", modelo, volta["n"])
        r = pedir(modelo, prompt, temperatura)
        marcar(app, alvo, spec, "testes", modelo, volta["n"])
        return r
    return embrulhado
=== fim ===
=== EDITAR gateway/sdlc_agente.py ===
<<<<
from . import db, audit, registry, sdlc, sdlc_laco, sdlc_parte
====
from . import db, audit, registry, sdlc, sdlc_laco, sdlc_parte, sdlc_agora
>>>>
=== fim ===
=== EDITAR gateway/sdlc_agente.py ===
<<<<
        res = sdlc_laco.executar(card, pasta, _perguntar)
====
        sdlc_agora.marcar(card["app"], key, card["spec"], "card")
        vivo = sdlc_agora.vivo(card["app"], key, card["spec"], _perguntar, sdlc_laco._modelos()[1])
        res = sdlc_laco.executar(card, pasta, vivo)
>>>>
=== fim ===
=== EDITAR gateway/sdlc_agente.py ===
<<<<
    _salvar(ex)
    audit.record("sdlc", ex["status"], app=card.get("app"), target=key)
====
    _salvar(ex)
    sdlc_agora.marcar(card["app"], key, card["spec"], "pronto" if ex["status"] == "aprovado" else "falhou",
                      nota=(ex["motivo"] or "")[:200])
    audit.record("sdlc", ex["status"], app=card.get("app"), target=key)
>>>>
=== fim ===
=== EDITAR gateway/sdlc_parte.py ===
<<<<
    inicio = time.time()
    r = rodar(Path(a.spec).read_text(), a.n, Path(a.worktree), a.modelos, a.voltas, a.testes, a.arquivos, a.grandes)
    registrar(a.n, r, time.time() - inicio)
====
    from . import sdlc_agora
    alvo, nome = f"Parte {a.n}", Path(a.spec).name
    sdlc_agora.marcar("gateway", alvo, nome, "card")
    inicio = time.time()
    r = rodar(Path(a.spec).read_text(), a.n, Path(a.worktree), a.modelos, a.voltas, a.testes, a.arquivos, a.grandes,
              pedir=sdlc_agora.vivo("gateway", alvo, nome, pedir, AUDITOR))
    registrar(a.n, r, time.time() - inicio)
    sdlc_agora.marcar("gateway", alvo, nome, "pronto" if r.get("ok") else "falhou", r.get("modelo", ""),
                      r.get("volta", 0), (r.get("erro") or "")[-200:])
>>>>
=== fim ===
=== EDITAR gateway/sdlc_painel.py ===
<<<<
            "metricas": _metricas(execucoes, db.kv_get("sdlc_partes") or [])}
====
            "metricas": _metricas(execucoes, db.kv_get("sdlc_partes") or []),
            "agora": db.kv_get("sdlc_agora"), "passos": db.kv_get("sdlc_passos") or []}
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_agora.py` (vem pronto da spec; o coder NÃO escreve este arquivo). Nos testes antigos, o `rodar`
falso de `principal` passa a aceitar `pedir` (`test_sdlc_parte.py`: `grandes=(), pedir=None`; `test_sdlc_metricas.py`:
`lambda *a, **k`).
```python
from gateway import db, sdlc_agente, sdlc_agora, sdlc_painel, sdlc_parte


def test_vivo_marca_coder_testes_e_tech_lead():
    vistos = []
    pedir = lambda m, p, t: vistos.append(db.kv_get("sdlc_agora")["etapa"]) or "ok"
    f = sdlc_agora.vivo("falador", "KAN-9", "card", pedir, "lider")
    f("qwen2.5-coder:7b", "p", temperatura=0.2)
    assert db.kv_get("sdlc_agora")["etapa"] == "testes"
    f("lider", "p", 0.2)
    f("qwen2.5-coder:7b", "p", 0.6)
    a = db.kv_get("sdlc_agora")
    assert vistos == ["coder", "tech_lead", "coder"]
    assert a["app"] == "falador" and a["alvo"] == "KAN-9" and a["modelo"] == "qwen2.5-coder:7b" and a["volta"] == 2
    assert [p["etapa"] for p in db.kv_get("sdlc_passos")] == ["coder", "testes", "tech_lead", "coder", "testes"]


def test_lider_como_primeiro_coder_conta_como_coder():
    f = sdlc_agora.vivo("gateway", "Parte 1", "s.md", lambda m, p, t: "ok", "lider")
    f("lider", "p", 0.2)
    assert db.kv_get("sdlc_agora")["etapa"] == "testes"


def test_passos_guardam_so_30():
    for i in range(40):
        sdlc_agora.marcar("a", f"K{i}", "s", "card")
    p = db.kv_get("sdlc_passos")
    assert len(p) == 30 and p[-1]["alvo"] == "K39"


def test_principal_marca_card_e_pronto(tmp_path):
    spec = tmp_path / "s.md"; spec.write_text("x")
    argv = [str(spec), "31", str(tmp_path), "--modelos", "m", "--testes", "t.py", "--arquivos", "a.py"]
    sdlc_parte.principal(argv, rodar=lambda *a, **k: {"ok": True, "modelo": "m", "volta": 1})
    etapas = [(p["alvo"], p["etapa"]) for p in db.kv_get("sdlc_passos")]
    assert etapas[-2:] == [("Parte 31", "card"), ("Parte 31", "pronto")]


def test_agente_marca_o_card(tmp_path, monkeypatch):
    (tmp_path / "s.md").write_text("x")
    monkeypatch.setattr(sdlc_agente, "_pasta", lambda app: tmp_path)
    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar",
                        lambda card, pasta, perguntar: {"status": "falhou", "voltas": 1, "diff": "", "motivo": "x"})

    class J:
        mover = comentar = tirar_label = lambda *a: None

    sdlc_agente._rodada(J(), cards=lambda: [{"key": "KAN-5", "app": "boa", "spec": "s.md"}])
    assert [(p["alvo"], p["etapa"]) for p in db.kv_get("sdlc_passos")][-2:] == [("KAN-5", "card"), ("KAN-5", "falhou")]


def test_estado_traz_agora_e_passos():
    sdlc_agora.marcar("a", "K", "s", "coder", "m", 1)
    e = sdlc_painel._estado()
    assert e["agora"]["etapa"] == "coder" and e["passos"][-1]["alvo"] == "K"
```

---

## Parte 32 — animação da esteira ao vivo: a base (`gateway/static/esteira.js`, novo)

Felipe (10/12): "precisa ter uma forma bem visual de ver o que está acontecendo... ao vivo... uma animação fácil de
entender, tipo a da fila de IA". As ideias vêm da pesquisa: o mapa de metrô do CI/CD, as cores de status verde,
amarelo, vermelho e cinza, e o caminho tracejado de volta quando o teste falha. São 5 estações (Card → Coder → Testes
→ Tech lead → Pronto), e o card anda por elas com o modelo embaixo da estação. A base desenha os estilos Metrô e Mini.
Os outros estilos (Fábrica, Escritório, Kanban) caem no Mini até as Partes 40–42. É JS puro, sem `import`.
Lição (10/12): o arquivo inteiro da animação tem 12 mil caracteres e não cabe numa resposta (o limite de saída é
2.500 tokens, uns 6 mil caracteres). O 7b copiava certo e era cortado na linha 87. Por isso a animação nasce em 5
microtarefas: base (32), CSS e montagem (39), Fábrica (40), Escritório (41) e Kanban (42). Cada uma cabe numa resposta.
A resposta é EXATAMENTE este arquivo novo, inteiro (copie letra por letra):
```
=== gateway/static/esteira.js ===
// Esteira SDLC ao vivo (Parte 32): card → coder → testes → tech lead → pronto. Três estilos: Metrô, Fábrica, Mini.
(function () {
  const ETAPAS = [["card", "Card", "📋"], ["coder", "Coder", "🤖"], ["testes", "Testes", "🧪"], ["tech_lead", "Tech lead", "🧑‍✈️"], ["pronto", "Pronto", "✅"]];
  const FRASE = { card: "pegou a demanda", coder: "escrevendo o código", testes: "rodando os testes", tech_lead: "tech lead revisando", pronto: "entregue", falhou: "falhou" };
  const ESTILOS = [["metro", "Metrô"], ["fabrica", "Fábrica"], ["mini", "Mini"], ["escritorio", "Escritório"], ["kanban", "Kanban"]];
  const MESAS = [["gestor", "Gestor", "🧭"], ["junior", "Júnior", "🐣"], ["pleno", "Pleno", "🧑‍💻"], ["lider", "Tech lead", "🧑‍✈️"]];
  const COLUNAS = ["A fazer", "Coder", "Testes", "Tech lead", "Concluído"];
  const W = 900, X0 = 90, PASSO = 180, Y = 95;
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const hora = t => new Date(t * 1000).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit", second: "2-digit" });

  function posicao(a) {
    if (!a) return 0;
    if (a.etapa === "falhou") return 2;
    return Math.max(0, ETAPAS.findIndex(e => e[0] === a.etapa));
  }

  function cor(i, pos, a) {
    if (!a) return "var(--muted)";
    if (a.etapa === "falhou" && i === pos) return "var(--bad)";
    if (i < pos || a.etapa === "pronto") return "var(--ok)";
    if (i === pos) return "var(--warn)";
    return "var(--muted)";
  }

  function mesa(a) {
    if (!a || a.etapa === "card") return 0;
    if (a.etapa === "tech_lead" || /14b|32b|70b/.test(a.modelo || "")) return 3;
    if (/7b|8b|9b/.test(a.modelo || "")) return 2;
    return 1;
  }

  function desenhar(estilo, a, ativo, dados) {
    const pos = posicao(a), x = i => X0 + i * PASSO;
    let fundo = "", trem = "", mover = "";
    if (estilo === "metro") {
      fundo += `<line x1="${x(0)}" y1="${Y}" x2="${x(4)}" y2="${Y}" stroke="var(--line)" stroke-width="10" stroke-linecap="round"/>`;
      fundo += `<line x1="${x(0)}" y1="${Y}" x2="${x(pos)}" y2="${Y}" stroke="var(--accent)" stroke-width="10" stroke-linecap="round"/>`;
      if (a && a.volta > 1) fundo += `<path d="M${x(2)} ${Y + 18} Q${(x(1) + x(2)) / 2} ${Y + 60} ${x(1)} ${Y + 18}" fill="none" stroke="var(--bad)" stroke-width="2" stroke-dasharray="5 5"/>`;
      ETAPAS.forEach((e, i) => {
        if (i === pos && ativo) fundo += `<circle class="est-pulso" cx="${x(i)}" cy="${Y}" r="16" fill="${cor(i, pos, a)}"/>`;
        fundo += `<circle cx="${x(i)}" cy="${Y}" r="16" fill="var(--card)" stroke="${cor(i, pos, a)}" stroke-width="5"/>`;
        fundo += `<text x="${x(i)}" y="${Y + 45}" text-anchor="middle" font-size="13" fill="var(--fg)">${e[1]}</text>`;
        if (i === pos && a && a.modelo) fundo += `<text x="${x(i)}" y="${Y + 63}" text-anchor="middle" font-size="11" fill="var(--muted)">${esc(a.modelo)}</text>`;
      });
      trem = `<rect width="120" height="34" rx="10" fill="var(--accent)"/><text x="60" y="22" text-anchor="middle" font-size="12" fill="#fff">${esc(a ? a.alvo : "parada")}</text>`;
      mover = `translate(${x(pos) - 60}px,${Y - 62}px)`;
    } else {
      ETAPAS.forEach((e, i) => {
        if (i < 4) fundo += `<line x1="${x(i) + 14}" y1="${Y}" x2="${x(i + 1) - 14}" y2="${Y}" stroke="${i < pos ? "var(--ok)" : "var(--line)"}" stroke-width="3"/>`;
        if (i === pos && ativo) fundo += `<circle class="est-pulso" cx="${x(i)}" cy="${Y}" r="12" fill="${cor(i, pos, a)}"/>`;
        fundo += `<circle cx="${x(i)}" cy="${Y}" r="12" fill="${cor(i, pos, a)}"/>`;
        fundo += `<text x="${x(i)}" y="${Y + 32}" text-anchor="middle" font-size="12" fill="var(--muted)">${e[1]}</text>`;
        if (i === pos && a && a.modelo) fundo += `<text x="${x(i)}" y="${Y + 50}" text-anchor="middle" font-size="11" fill="var(--fg)">${esc(a.modelo)}</text>`;
      });
    }
    return { fundo, trem, mover };
  }

  window.EsteiraAoVivo = { desenhar, posicao, mesa, ETAPAS, ESTILOS };
})();
=== fim ===
```

### Teste
`tests/test_sdlc_animacao_base.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import json, shutil, subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parent.parent / "gateway/static/esteira.js"
NODE = shutil.which("node")


def _node(codigo):
    prog = "global.window={};require(%s);const E=window.EsteiraAoVivo;%s" % (json.dumps(str(JS)), codigo)
    r = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=20)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_base_desenha_metro_e_mini():
    t = JS.read_text()
    assert 'desenhar, posicao, mesa, ETAPAS, ESTILOS };' in t and "import " not in t
    d = _node('const a={etapa:"coder",volta:2,alvo:"KAN-1",modelo:"qwen2.5-coder:7b"};console.log(JSON.stringify({m:E.desenhar("metro",a,true),n:E.desenhar("mini",a,true),'
              'p:[E.posicao(null),E.posicao({etapa:"falhou"}),E.posicao({etapa:"pronto"})],e:E.ESTILOS.length}))')
    assert d["p"] == [0, 2, 4] and d["e"] == 5
    assert "KAN-1" in d["m"]["trem"] and d["m"]["mover"] == "translate(210px,33px)" and 'stroke-dasharray="5 5"' in d["m"]["fundo"]
    assert "qwen2.5-coder:7b" in d["n"]["fundo"] and "est-pulso" in d["n"]["fundo"]
```

---

## Parte 33 — a animação no topo da aba Esteira SDLC (`gateway/panel.html`)

Igual à aba Fila de IA: a animação é montada uma vez num cartão no topo (`#esteira-anim`), e o resto da aba
(`#esteira-rest`) é redesenhado a cada 8 s sem remontar a animação. `montarEsteira` carrega `/static/esteira.js`
uma vez, como o `montarFila`. A resposta tem EXATAMENTE estes 2 blocos (copie letra por letra):
```
=== EDITAR gateway/panel.html ===
<<<<
 v.innerHTML=`<div class="kpis"><div class="card kpi"><div class="muted small">Agente</div><div class="v">${dot(!!u.quando)}${u.quando?"rodou há "+ago(u.quando):"sem rodada"}</div></div>
====
 if(!v.querySelector("#esteira-rest")){v.innerHTML='<div id="esteira-anim" class="card" style="margin-bottom:12px"></div><div id="esteira-rest"></div>';montarEsteira(v.querySelector("#esteira-anim"))}
 v.querySelector("#esteira-rest").innerHTML=`<div class="kpis"><div class="card kpi"><div class="muted small">Agente</div><div class="v">${dot(!!u.quando)}${u.quando?"rodou há "+ago(u.quando):"sem rodada"}</div></div>
>>>>
=== fim ===
=== EDITAR gateway/panel.html ===
<<<<
start();
====
// Esteira SDLC ao vivo (Parte 32): JS puro em /static/esteira.js, montado uma vez no topo da aba
let _esteiraJs=null;
function montarEsteira(el){if(!el)return;
 _esteiraJs=_esteiraJs||new Promise((ok,erro)=>{const sc=document.createElement("script");sc.src="/static/esteira.js?v="+Date.now();sc.onload=ok;sc.onerror=erro;document.head.appendChild(sc)});
 _esteiraJs.then(()=>{if(el._desmontar)el._desmontar();el._desmontar=window.EsteiraAoVivo.mount(el,{api})}).catch(()=>{el.innerHTML='<div class="alert">Não carregou a animação (/static/esteira.js).</div>'})}
start();
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_aba_animacao.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from pathlib import Path

P = (Path(__file__).resolve().parent.parent / "gateway/panel.html").read_text()


def test_aba_monta_a_animacao_uma_vez_no_topo():
    corpo = P.split("async esteira(v){", 1)[1].split("\nasync overview(v){", 1)[0]
    assert 'if(!v.querySelector("#esteira-rest"))' in corpo and 'montarEsteira(v.querySelector("#esteira-anim"))' in corpo
    assert 'v.querySelector("#esteira-rest").innerHTML=`<div class="kpis">' in corpo
    assert "v.innerHTML=`<div class=\"kpis\">" not in corpo


def test_montar_esteira_carrega_o_js_uma_vez():
    assert "function montarEsteira(el)" in P and 'sc.src="/static/esteira.js?v="' in P
    assert "window.EsteiraAoVivo.mount(el,{api})" in P
    assert P.count("\nstart();\n") == 1 and P.rstrip().endswith("</html>") and "function montarFila(el)" in P
```

---

## Parte 34 — ramo só da esteira: `esteira/KAN-x` (`gateway/sdlc.py`, `gateway/sdlc_agente.py`)

O KAN-1468 (10/12) falhou antes de chegar a um modelo: `git worktree add -B sdlc/KAN-1468` deu erro 128 porque a
sessão Falador tinha aberto o ramo `sdlc/KAN-1468` num worktree de teste dela. A esteira passa a usar um prefixo só
dela, `esteira/<key>`, e roda `git worktree prune` antes (limpa worktree apagado à mão). A checagem de `.git` também
estava errada (`pasta_app / ".git"` é sempre verdadeiro): passa a ser `.exists()`.
A resposta tem EXATAMENTE estes 3 blocos (copie letra por letra):
```
=== EDITAR gateway/sdlc.py ===
<<<<
    if not pasta_app / ".git":
        raise SdlcErro("app sem git")
    if not pasta_worktree.exists():
        subprocess.run(["git", "-C", str(pasta_app), "worktree", "add", "-B", f"sdlc/{key}", str(pasta_worktree)], check=True)
====
    if not (pasta_app / ".git").exists():
        raise SdlcErro("app sem git")
    if not pasta_worktree.exists():
        subprocess.run(["git", "-C", str(pasta_app), "worktree", "prune"], check=False)
        subprocess.run(["git", "-C", str(pasta_app), "worktree", "add", "-B", f"esteira/{key}", str(pasta_worktree)], check=True)
>>>>
=== fim ===
=== EDITAR gateway/sdlc.py ===
<<<<
    subprocess.run(["git", "-C", str(pasta_app), "branch", "-D", f"sdlc/{key}"], check=False)
====
    subprocess.run(["git", "-C", str(pasta_app), "branch", "-D", f"esteira/{key}"], check=False)
>>>>
=== fim ===
=== EDITAR gateway/sdlc_agente.py ===
<<<<
    subprocess.run(["git", "-C", str(pasta), "merge", "--ff-only", f"sdlc/{key}"], check=True, capture_output=True)
====
    subprocess.run(["git", "-C", str(pasta), "merge", "--ff-only", f"esteira/{key}"], check=True, capture_output=True)
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_ramo.py` (vem pronto da spec; o coder NÃO escreve este arquivo). Em `test_sdlc_agente.py` o log
confere o ramo `esteira/KAN-9`.
```python
import subprocess

import pytest

from gateway import sdlc


def _repo(tmp_path):
    r = tmp_path / "app"; r.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(r)], check=True, capture_output=True)
    (r / "a.py").write_text("X = 1\n")
    subprocess.run(["git", "-C", str(r), "add", "."], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "i"],
                   check=True, capture_output=True)
    return r


def test_ramo_da_esteira_nao_bate_com_ramo_sdlc_de_outra_sessao(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    subprocess.run(["git", "-C", str(r), "worktree", "add", "-B", "sdlc/KAN-1", str(tmp_path / "outra")],
                   check=True, capture_output=True)
    w = sdlc.preparar(r, "KAN-1")
    ramo = subprocess.run(["git", "-C", str(w), "branch", "--show-current"], capture_output=True, text=True).stdout
    assert ramo.strip() == "esteira/KAN-1"
    sdlc.limpar(r, "KAN-1")
    ramos = subprocess.run(["git", "-C", str(r), "branch", "--list", "esteira/*"], capture_output=True, text=True).stdout
    assert ramos.strip() == ""


def test_app_sem_git(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    (tmp_path / "semgit").mkdir()
    with pytest.raises(sdlc.SdlcErro):
        sdlc.preparar(tmp_path / "semgit", "KAN-2")
```

---

## Parte 35 — o card tem nível e sobe de nível em vez de voltar; o tech lead não reprova (`gateway/sdlc_laco.py`, `gateway/sdlc.py`)

Felipe (10/12): cada modelo é uma pessoa do time (júnior, pleno, sênior), e "eu não quero que fique voltando". O card
ganha o campo `**Nível:** júnior|pleno|sênior` (sem campo = pleno). O laço começa no nível do card, 2 voltas por
modelo (temperatura 0,2 e 0,6), e, se falhar, **sobe de nível sozinho** até o sênior. Teste passou: se quem fez foi
o tech lead (`LIDER`), está aprovado (o teste é o portão, ele não se aprova). Senão o tech lead responde APROVADO ou
EDITAR que arrumam, e **nunca reprova**: qualquer outra resposta vira aprovado, com o comentário guardado no motivo.
O resultado ganha `nivel` e `modelo`. `NIVEIS` começa só com o Qwen; a Parte 37 põe os outros júniores medidos.
A resposta tem EXATAMENTE estes 4 blocos (copie letra por letra):
```
=== EDITAR gateway/sdlc_laco.py ===
<<<<
def _modelos():
====
NIVEIS = {"junior": ["qwen2.5-coder:3b"], "pleno": ["qwen2.5-coder:7b"], "senior": ["qwen2.5-coder:14b"]}
ORDEM = ["junior", "pleno", "senior"]
LIDER = "qwen2.5-coder:14b"


def _modelos():
>>>>
=== fim ===
=== EDITAR gateway/sdlc_laco.py ===
<<<<
    prompt += ("O teste de aceite JÁ PASSOU: o código funciona. Você só confere se o diff obedece à spec.\n"
               "REPROVE só se: (1) o diff mexe em algo que a spec manda não mexer, ou (2) faltou algo que a spec pede.\n"
               "Para reprovar, cite a frase exata da spec que foi violada. Sem frase da spec para citar, APROVE.\n"
               "Responda só APROVADO, ou REPROVADO: <frase da spec> — <o que o diff fez de errado>")
====
    prompt += ("O teste de aceite JÁ PASSOU: o código funciona. Se o diff obedece à spec, responda só APROVADO.\n"
               "Se falta algo ou algo está errado, responda só com os blocos EDITAR que arrumam. Nunca reprove.")
>>>>
=== fim ===
=== EDITAR gateway/sdlc_laco.py ===
<<<<
    coder, revisor = _modelos()
    base = {c: (w / c).read_text() if (w / c).exists() else "" for c in card["arquivos"]}
    erro = ""
    for volta, temp in enumerate([0.2, 0.6, 0.9], start=1):
        resposta = perguntar(coder, _prompt_coder(spec, base, erro), temperatura=temp)
        try:
            escrever(w, card["arquivos"], _blocos(resposta, base))
        except SdlcErro as e:
            erro = str(e)
            continue
        t = testar(w, card["aceite"])
        if not t["ok"]:
            erro = t["saida"][-3000:]
            continue
        d = diff(w)
        atuais = {c: (w / c).read_text() if (w / c).exists() else "" for c in card["arquivos"]}
        r = perguntar(revisor, _prompt_revisor(spec, d, atuais), temperatura=0.2)
        if r.strip().upper().startswith("APROVADO"):
            return {"status": "aprovado", "voltas": volta, "diff": d, "motivo": ""}
        if "=== EDITAR " in r:
            try:
                escrever(w, card["arquivos"], _blocos(r, atuais))
                t = testar(w, card["aceite"])
            except SdlcErro as e:
                t = {"ok": False, "saida": str(e)}
            if t["ok"]:
                return {"status": "aprovado", "voltas": volta, "diff": diff(w), "motivo": "tech lead ajustou"}
            escrever(w, card["arquivos"], atuais)
            return {"status": "aprovado", "voltas": volta, "diff": d,
                    "motivo": "ajuste do tech lead não passou no teste; ficou a entrega do coder: " + t["saida"][-200:]}
        if not _reprovacao_valida(spec, r):
            return {"status": "aprovado", "voltas": volta, "diff": d,
                    "motivo": "revisor reprovou sem citar a spec: " + r.strip()[:300]}
        return {"status": "reprovado", "voltas": volta, "diff": d, "motivo": r.strip()[:500]}
    return {"status": "falhou", "voltas": 3, "diff": "", "motivo": erro[:500]}
====
    base = {c: (w / c).read_text() if (w / c).exists() else "" for c in card["arquivos"]}
    nivel = card.get("nivel") if card.get("nivel") in ORDEM else "pleno"
    erro, volta, n, coder = "", 0, nivel, NIVEIS[nivel][0]
    for n in ORDEM[ORDEM.index(nivel):]:
        for coder in NIVEIS[n]:
            for temp in (0.2, 0.6):
                volta += 1
                resposta = perguntar(coder, _prompt_coder(spec, base, erro), temperatura=temp)
                try:
                    escrever(w, card["arquivos"], _blocos(resposta, base))
                except SdlcErro as e:
                    erro = str(e)
                    continue
                t = testar(w, card["aceite"])
                if not t["ok"]:
                    erro = t["saida"][-3000:]
                    continue
                res = _revisar(card, spec, w, coder, perguntar)
                res.update(voltas=volta, nivel=n, modelo=coder)
                return res
    return {"status": "falhou", "voltas": volta, "diff": "", "motivo": erro[:500], "nivel": n, "modelo": coder}


def _revisar(card, spec, w, coder, perguntar):
    d = diff(w)
    if coder == LIDER:
        return {"status": "aprovado", "diff": d, "motivo": "feito pelo tech lead; o teste é o portão"}
    atuais = {c: (w / c).read_text() if (w / c).exists() else "" for c in card["arquivos"]}
    r = perguntar(LIDER, _prompt_revisor(spec, d, atuais), temperatura=0.2)
    if "=== EDITAR " in r:
        try:
            escrever(w, card["arquivos"], _blocos(r, atuais))
            t = testar(w, card["aceite"])
        except SdlcErro as e:
            t = {"ok": False, "saida": str(e)}
        if t["ok"]:
            return {"status": "aprovado", "diff": diff(w), "motivo": "tech lead ajustou"}
        escrever(w, card["arquivos"], atuais)
        return {"status": "aprovado", "diff": d,
                "motivo": "ajuste do tech lead não passou no teste; ficou a entrega do coder: " + t["saida"][-200:]}
    if r.strip().upper().startswith("APROVADO"):
        return {"status": "aprovado", "diff": d, "motivo": ""}
    return {"status": "aprovado", "diff": d, "motivo": "tech lead comentou sem ajustar: " + r.strip()[:300]}
>>>>
=== fim ===
=== EDITAR gateway/sdlc.py ===
<<<<
        cards.append({"key": issue["key"], "app": app, "spec": spec, "aceite": aceite.strip("`"), "arquivos": [a.replace("(novo)", "").strip() for a in arquivos.split(",") if a.strip()], "pedido": pedido, "descricao": desc})
====
        nivel = (_campo(desc, "Nível") or "pleno").strip().lower().replace("ú", "u").replace("ê", "e")
        cards.append({"key": issue["key"], "app": app, "spec": spec, "aceite": aceite.strip("`"), "arquivos": [a.replace("(novo)", "").strip() for a in arquivos.split(",") if a.strip()], "pedido": pedido, "descricao": desc, "nivel": nivel})
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_niveis.py` (vem pronto da spec; o coder NÃO escreve este arquivo). Nos testes antigos:
`test_sdlc_executar.py` (falha depois de 4 voltas = pleno 2 + sênior 2; o "REPROVADO" do tech lead vira aprovado
com o comentário no motivo) e `test_sdlc_revisor.py` (o prompt diz "JÁ PASSOU", "APROVADO" e "Nunca reprove").
```python
import subprocess

from gateway import sdlc, sdlc_laco

M = "=" * 3


def _repo(tmp_path):
    r = tmp_path / "app"; r.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(r)], check=True, capture_output=True)
    (r / "a.py").write_text("X = 1\n")
    subprocess.run(["git", "-C", str(r), "add", "."], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "i"],
                   check=True, capture_output=True)
    return r


def _card(nivel):
    return {"key": "KAN-9", "app": "demo", "spec": "card", "descricao": "X deve ser 3",
            "aceite": "python3 -c 'import a; assert a.X == 3'", "arquivos": ["a.py"], "nivel": nivel}


def _bloco(x):
    return f"{M} a.py {M}\nX = {x}\n{M} fim {M}"


def test_junior_falha_e_sobe_para_pleno_sem_voltar(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    vistos = []

    def perguntar(modelo, prompt, **k):
        vistos.append(modelo)
        if modelo == sdlc_laco.LIDER:
            return "APROVADO"
        return _bloco(3 if modelo == "qwen2.5-coder:7b" else 2)

    res = sdlc_laco.executar(_card("junior"), _repo(tmp_path), perguntar)
    assert res["status"] == "aprovado" and res["nivel"] == "pleno" and res["modelo"] == "qwen2.5-coder:7b"
    assert vistos == ["qwen2.5-coder:3b", "qwen2.5-coder:3b", "qwen2.5-coder:7b", sdlc_laco.LIDER]
    assert res["voltas"] == 3


def test_senior_e_o_tech_lead_e_nao_se_aprova(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    vistos = []
    res = sdlc_laco.executar(_card("senior"), _repo(tmp_path),
                             lambda m, p, **k: vistos.append(m) or _bloco(3))
    assert res["status"] == "aprovado" and res["nivel"] == "senior" and vistos == [sdlc_laco.LIDER]
    assert "o teste é o portão" in res["motivo"]


def test_tech_lead_nunca_reprova(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    res = sdlc_laco.executar(_card("pleno"), _repo(tmp_path),
                             lambda m, p, **k: "REPROVADO: não gostei" if m == sdlc_laco.LIDER else _bloco(3))
    assert res["status"] == "aprovado" and res["motivo"].startswith("tech lead comentou sem ajustar")


def test_falha_em_todos_os_niveis(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    res = sdlc_laco.executar(_card("junior"), _repo(tmp_path), lambda m, p, **k: _bloco(2))
    assert res["status"] == "falhou" and res["voltas"] == 6 and res["nivel"] == "senior"


def test_card_le_o_nivel(monkeypatch):
    issue = {"key": "KAN-1", "fields": {"labels": ["sdlc", "demo", "pronto-para-ia"], "description":
             "**Spec:** card\n**Aceite:** `true`\n**Arquivos:** a.py\n**Nível:** Júnior\n**Pedido:** x"}}
    c = sdlc.cards_prontos(buscar=lambda jql: [issue])[0]
    assert c["nivel"] == "junior"
    issue["fields"]["description"] = issue["fields"]["description"].replace("**Nível:** Júnior\n", "")
    assert sdlc.cards_prontos(buscar=lambda jql: [issue])[0]["nivel"] == "pleno"
```

---

## Parte 36 — merge automático e fila de cards sem espera (`gateway/sdlc_agente.py`)

Felipe (10/12): "a esteira vai estar entupida de tarefas pequenininhas e aí vai dando merge... vai subindo e vai
comitando". Card aprovado pelo tech lead → merge na hora (`aplicar`) e card em Concluído, sem botão. A app pode
desligar com `"auto_aplicar": false` no bloco `sdlc` do manifesto. Se o merge falhar, o card fica aprovado, com o motivo
guardado, e o botão aplicar continua ali. Depois de um card processado, o agente pega o próximo em 10 s; só espera o
intervalo longo quando não tinha card. A execução guarda `nivel` e `modelo` (Parte 35). Esta parte vem DEPOIS da
Parte 31 (a linha do `sdlc_agora.marcar` já existe).
A resposta tem EXATAMENTE estes 5 blocos (copie letra por letra):
```
=== EDITAR gateway/sdlc_agente.py ===
<<<<
def _pasta(app):
====
def _sdlc_cfg(app):
    a = registry.get(app)
    return ((a or {}).get("manifest") or {}).get("sdlc") or {}


def _pasta(app):
>>>>
=== fim ===
=== EDITAR gateway/sdlc_agente.py ===
<<<<
          "motivo": res.get("motivo", ""), "diff": res.get("diff", "")[:20000], "inicio": inicio, "fim": time.time()}
====
          "motivo": res.get("motivo", ""), "diff": res.get("diff", "")[:20000], "inicio": inicio, "fim": time.time(),
          "nivel": res.get("nivel", ""), "modelo": res.get("modelo", "")}
>>>>
=== fim ===
=== EDITAR gateway/sdlc_agente.py ===
<<<<
        jira.mover(key, "Em revisão")
        jira.comentar(key, f"Esteira: aprovado em {ex['voltas']} volta(s). Falta clicar em aplicar.")
====
        jira.mover(key, "Em revisão")
        if _sdlc_cfg(card["app"]).get("auto_aplicar", True):
            jira.comentar(key, f"Esteira: aprovado em {ex['voltas']} volta(s) ({ex['nivel']} · {ex['modelo']}). Merge automático.")
            _salvar(ex)
            try:
                ex = aplicar(key, jira)
            except Exception as e:
                ex["motivo"] = (ex["motivo"] + " | merge automático falhou: " + str(e)[:200]).strip(" |")
        else:
            jira.comentar(key, f"Esteira: aprovado em {ex['voltas']} volta(s). Falta clicar em aplicar.")
>>>>
=== fim ===
=== EDITAR gateway/sdlc_agente.py ===
<<<<
    sdlc_agora.marcar(card["app"], key, card["spec"], "pronto" if ex["status"] == "aprovado" else "falhou",
====
    sdlc_agora.marcar(card["app"], key, card["spec"], "pronto" if ex["status"] in ("aprovado", "aplicado") else "falhou",
>>>>
=== fim ===
=== EDITAR gateway/sdlc_agente.py ===
<<<<
                j = _jira()
                _rodada(j)
            except Exception as e:
                audit.record("sdlc", "erro", status="erro", error=str(e)[:300])
            time.sleep(getattr(j, "intervalo", INTERVALO) if "j" in locals() else INTERVALO)
====
                j = _jira()
                r = _rodada(j)
            except Exception as e:
                r = None
                audit.record("sdlc", "erro", status="erro", error=str(e)[:300])
            if r and r.get("status") != "pulado":
                time.sleep(10)
            else:
                time.sleep(getattr(j, "intervalo", INTERVALO) if "j" in locals() else INTERVALO)
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_auto_merge.py` (vem pronto da spec; o coder NÃO escreve este arquivo). Em `test_sdlc_agente.py`, o
teste do botão desliga o merge automático (`_sdlc_cfg` → `{"auto_aplicar": False}`).
```python
import subprocess

from gateway import db, sdlc, sdlc_agente


class J:
    def __init__(self):
        self.mov = []

    def mover(self, k, st):
        self.mov.append((k, st))

    def comentar(self, k, t):
        pass

    def tirar_label(self, k, l):
        pass


def _repo(tmp_path):
    r = tmp_path / "app"; r.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(r)], check=True, capture_output=True)
    (r / "a.py").write_text("X = 1\n")
    subprocess.run(["git", "-C", str(r), "add", "."], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "i"],
                   check=True, capture_output=True)
    return r


def test_aprovado_faz_merge_sozinho_e_conclui(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    monkeypatch.setattr(sdlc_agente, "_pasta", lambda app: r)
    monkeypatch.setattr(sdlc_agente, "_sdlc_cfg", lambda app: {})

    def executar(card, pasta, perguntar):
        (sdlc.preparar(pasta, card["key"]) / "a.py").write_text("X = 3\n")
        return {"status": "aprovado", "voltas": 1, "diff": "+X = 3", "motivo": "", "nivel": "junior",
                "modelo": "qwen2.5-coder:3b"}

    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar", executar)
    j = J()
    ex = sdlc_agente._rodada(j, cards=lambda: [{"key": "KAN-9", "app": "demo", "spec": "card", "aceite": "true",
                                                "arquivos": ["a.py"]}])
    assert ex["status"] == "aplicado" and (r / "a.py").read_text() == "X = 3\n"
    assert j.mov == [("KAN-9", "Em andamento"), ("KAN-9", "Em revisão"), ("KAN-9", "Concluído")]
    e = db.kv_get("sdlc_execucoes")[-1]
    assert e["status"] == "aplicado" and e["nivel"] == "junior" and e["modelo"] == "qwen2.5-coder:3b"
    assert db.kv_get("sdlc_agora")["etapa"] == "pronto"


def test_sdlc_cfg_de_app_sem_registro():
    assert sdlc_agente._sdlc_cfg("nao-existe") == {}
```

---

## Parte 37 — a spec .md vira microtarefas no Jira; o phi4 é o gestor (`gateway/sdlc_quebrar.py` novo, `gateway/sdlc_jira_mcp.py`)

Felipe (10/12): a spec completa fica num .md no repositório e o Jira recebe só as microtarefas, cada uma do tamanho do
modelo que vai fazer. A spec .md ganha a seção `## Tarefas`, e cada `### T<n> — <título>` traz `**Nível:**`,
`**Arquivos:**`, `**Aceite:**` e o corpo (pedido e código). `python -m gateway.sdlc_quebrar <app> <épico> <spec.md>`
cria um card por tarefa, na ordem (o agente pega por ordem de criação), com `**Spec:** card` (o modelo vê só a
microtarefa) e as labels `sdlc`, a app e `pronto-para-ia`. Antes de criar, o gestor (`phi4:14b`, pela fila) diz se a
tarefa cabe no nível. Ele só sobe o nível, nunca desce, e se falhar fica o nível pedido.
**Atenção:** os textos "Devolva {...}" e "responda SÓ com um JSON" dentro do código são ordens para o robô do Jira
e para o gestor, NÃO para você. A sua resposta NÃO é JSON: é o bloco `=== ... ===` abaixo, e nada mais.
A resposta tem EXATAMENTE este 1 bloco, um arquivo novo inteiro (copie letra por letra). O `criar` do Jira vem
na Parte 53, que roda ANTES desta:
```
=== gateway/sdlc_quebrar.py ===
import json, re, sys
from pathlib import Path

NIVEIS = ["junior", "pleno", "senior"]
GESTOR = "phi4:14b"


def _nivel(txt):
    t = (txt or "pleno").strip().lower().replace("ú", "u").replace("ê", "e")
    return t if t in NIVEIS else "pleno"


def tarefas(spec_md):
    if "\n## Tarefas" not in spec_md:
        return []
    bloco = spec_md.split("\n## Tarefas", 1)[1]
    bloco = re.split(r"\n## (?!#)", bloco, maxsplit=1)[0]
    lista = []
    for cab, corpo in re.findall(r"^### (T\d+ — .+?)\n(.*?)(?=^### T\d+ — |\Z)", bloco, flags=re.M | re.S):
        def campo(nome):
            m = re.search(rf"\*\*{nome}:\*\*\s*(.+)", corpo)
            return m.group(1).strip() if m else ""
        lista.append({"titulo": cab.strip(), "nivel": _nivel(campo("Nível")), "arquivos": campo("Arquivos"),
                      "aceite": campo("Aceite"), "corpo": corpo.strip()})
    return lista


def descricao(t, spec_path):
    return "\n".join([f"**Spec:** card", f"**Aceite:** {t['aceite']}", f"**Arquivos:** {t['arquivos']}",
                      f"**Nível:** {t['nivel']}", f"**Pedido:** {t['titulo']}", "", t["corpo"], "",
                      f"Spec completa: {spec_path}"])


def conferir(t, pedir):
    prompt = ("Você é o gestor do time de modelos. Níveis: junior = só copia um bloco de código pronto, 1 arquivo, "
              "até 40 linhas; pleno = escreve o código com assinaturas e teste prontos, até 2 arquivos; "
              "senior = lógica nova, até 3 arquivos.\n"
              f"Tarefa (nível pedido: {t['nivel']}):\n{t['corpo'][:4000]}\n\n"
              "Responda só uma palavra: junior, pleno ou senior.")
    try:
        r = (pedir(GESTOR, prompt, 0.1) or "").strip().lower().replace("ú", "u").replace("ê", "e")
    except Exception:
        r = ""
    achado = next((n for n in NIVEIS if n in r), t["nivel"])
    return NIVEIS[max(NIVEIS.index(achado), NIVEIS.index(t["nivel"]))]


def criar_cards(app, epico, spec_path, jira, pedir):
    cards = []
    for t in tarefas(Path(spec_path).read_text()):
        t["nivel"] = conferir(t, pedir)
        key = jira.criar(epico, f"[{app}] {t['titulo']}", descricao(t, spec_path), ["sdlc", app, "pronto-para-ia"])
        cards.append({"key": key, "titulo": t["titulo"], "nivel": t["nivel"]})
    return cards


def principal(argv):
    from . import sdlc_agente, sdlc_parte
    app, epico, spec_path = argv[:3]
    r = criar_cards(app, epico, spec_path, sdlc_agente._jira(), sdlc_parte.pedir)
    print(json.dumps(r, ensure_ascii=False))
    return r


if __name__ == "__main__":
    principal(sys.argv[1:])
=== fim ===
```

### Teste
`tests/test_sdlc_quebrar.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import json
from types import SimpleNamespace

from gateway import sdlc, sdlc_jira_mcp, sdlc_quebrar

SPEC = '''# Tema
Texto do todo.

## Tarefas

### T1 — função triplo
**Nível:** júnior
**Arquivos:** calc.py
**Aceite:** `python3 -c 'import calc; assert calc.triplo(2) == 6'`
Acrescente no fim de calc.py:
    def triplo(x):
        return x * 3

### T2 — rota nova
**Nível:** Sênior
**Arquivos:** api.py, rotas.py
**Aceite:** `pytest -q`
Lógica nova.

## Depois
fim
'''


def test_le_as_tarefas_da_spec():
    t = sdlc_quebrar.tarefas(SPEC)
    assert [x["titulo"] for x in t] == ["T1 — função triplo", "T2 — rota nova"]
    assert t[0]["nivel"] == "junior" and t[1]["nivel"] == "senior" and t[1]["arquivos"] == "api.py, rotas.py"
    assert "def triplo(x):" in t[0]["corpo"] and "fim" not in t[1]["corpo"]
    assert sdlc_quebrar.tarefas("# sem tarefas") == []


def test_gestor_so_sobe_o_nivel():
    t = {"nivel": "pleno", "corpo": "x"}
    assert sdlc_quebrar.conferir(t, lambda m, p, temp: "Júnior") == "pleno"
    assert sdlc_quebrar.conferir(t, lambda m, p, temp: "senior, é grande") == "senior"
    assert sdlc_quebrar.conferir(t, lambda m, p, temp: 1 / 0) == "pleno"


def test_cria_um_card_por_tarefa_que_a_esteira_entende(tmp_path):
    (tmp_path / "s.md").write_text(SPEC)
    criados = []

    class J:
        def criar(self, epico, titulo, descricao, labels):
            criados.append((epico, titulo, descricao, labels))
            return f"KAN-{100 + len(criados)}"

    vistos = []
    pedir = lambda m, p, t: vistos.append(m) or "junior"
    r = sdlc_quebrar.criar_cards("demo", "KAN-1", tmp_path / "s.md", J(), pedir)
    assert [c["key"] for c in r] == ["KAN-101", "KAN-102"] and r[1]["nivel"] == "senior"
    assert vistos == ["phi4:14b", "phi4:14b"]
    epico, titulo, desc, labels = criados[0]
    assert epico == "KAN-1" and titulo == "[demo] T1 — função triplo" and labels == ["sdlc", "demo", "pronto-para-ia"]
    issue = {"key": "KAN-101", "fields": {"labels": labels, "description": desc}}
    c = sdlc.cards_prontos(buscar=lambda jql: [issue])[0]
    assert c["spec"] == "card" and c["arquivos"] == ["calc.py"] and c["aceite"].startswith("python3 -c")
    assert c["nivel"] == "junior" and "def triplo(x):" in c["descricao"]
```

---

## Parte 38 — o modelo de resposta usa o nome real do arquivo (`gateway/sdlc_parte.py`)

Na prova de júnior (10/12), o `qwen2.5-coder:3b` copiou o exemplo do formato, `=== caminho/do/arquivo.py ===`, como se
fosse um arquivo, e a entrega caiu em "caminho inválido". O exemplo passa a usar o primeiro arquivo permitido, e o
texto pede para não repetir o modelo. A resposta tem EXATAMENTE este bloco (copie letra por letra):
```
=== EDITAR gateway/sdlc_parte.py ===
<<<<
    FORMATO = """
    RESPONDA SÓ COM OS ARQUIVOS, sem explicação. Para cada arquivo, escreva:
    === caminho/do/arquivo.py ===
    (o arquivo inteiro)
    === fim ===
    Para arquivo grande, mude só um trecho:
    === EDITAR caminho/do/arquivo.py ===
    <<<<
    (trecho exato que existe hoje)
    ====
    (trecho novo)
    >>>>
    === fim ===
    Arquivos que você pode escrever: {arquivos}
    """
    return txt + FORMATO.format(arquivos=", ".join(arquivos))
====
    FORMATO = """
    RESPONDA SÓ COM OS BLOCOS, sem explicação e sem repetir este modelo. Arquivo inteiro:
    === {um} ===
    (o arquivo inteiro)
    === fim ===
    Só um trecho:
    === EDITAR {um} ===
    <<<<
    (trecho exato que existe hoje)
    ====
    (trecho novo)
    >>>>
    === fim ===
    Arquivos que você pode escrever: {arquivos}
    """
    return txt + FORMATO.format(um=arquivos[0], arquivos=", ".join(arquivos))
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_formato.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from pathlib import Path

from gateway import sdlc_parte

SPEC = "Decisões\n## Parte 1 — a\nfaça\n---\n"


def test_formato_usa_o_arquivo_real(tmp_path):
    p = sdlc_parte.montar(SPEC, 1, tmp_path, ["calc.py", "b.py"], [], "", "")
    assert "caminho/do/arquivo" not in p
    assert "=== calc.py ===" in p and "=== EDITAR calc.py ===" in p and "sem repetir este modelo" in p
    assert "Arquivos que você pode escrever: calc.py, b.py" in p

---

## Parte 39 — animação: CSS e montagem na tela (`gateway/static/esteira.js`)

A base (Parte 32) ganha o CSS das animações (pulso, correia, robô que balança, balão) e a função `mount(el, opts)`.
Ela lê `/v1/admin/sdlc` a cada 2 s e redesenha só quando o estado muda. O card anda com `transition`, e embaixo fica o
histórico dos últimos passos. Lição (10/12): o arquivo inteiro da animação tem 12 mil caracteres e não cabe numa resposta (o limite de saída é
A resposta tem EXATAMENTE estes 2 blocos (copie letra por letra):
```
=== EDITAR gateway/static/esteira.js ===
<<<<
  function posicao(a) {
====
  const CSS = `
.est-topo{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px}
.est-titulo{font-size:16px;font-weight:600}
.est-svg{width:100%;height:auto;display:block}
.est-trem{transition:transform 1.2s ease-in-out}
.est-pulso{animation:estPulso 1.4s ease-out infinite;transform-box:fill-box;transform-origin:center}
@keyframes estPulso{from{transform:scale(1);opacity:.7}to{transform:scale(2.2);opacity:0}}
.est-correia{stroke-dasharray:14 10}
.est-correia.on{animation:estCorreia .6s linear infinite}
@keyframes estCorreia{to{stroke-dashoffset:-24}}
.est-robo.on{animation:estRobo .5s ease-in-out infinite alternate;transform-box:fill-box;transform-origin:center bottom}
@keyframes estRobo{from{transform:rotate(-8deg)}to{transform:rotate(8deg)}}
.est-feed{font-size:12px;margin-top:6px;max-height:140px;overflow:auto}
.est-feed div{border-top:1px solid var(--line);padding:3px 0}
.est-balao{animation:estBalao 1.2s ease-in-out infinite alternate}
@keyframes estBalao{from{opacity:.55}to{opacity:1}}`;

  function posicao(a) {
>>>>
=== fim ===
=== EDITAR gateway/static/esteira.js ===
<<<<
  window.EsteiraAoVivo = { desenhar, posicao, mesa, ETAPAS, ESTILOS };
====
  function mount(el, opts) {
    if (!document.getElementById("est-css")) {
      const st = document.createElement("style"); st.id = "est-css"; st.textContent = CSS; document.head.appendChild(st);
    }
    let estilo = localStorage.getItem("est_estilo") || "metro", ultimo = "", dados = null;
    el.innerHTML = `<div class="est-topo"><div><div class="est-titulo"></div><div class="muted small est-sub"></div></div>
<label class="muted small">Estilo da animação <select class="est-estilo">${ESTILOS.map(([k, n]) => `<option value="${k}"${k === estilo ? " selected" : ""}>${n}</option>`).join("")}</select></label></div>
<svg class="est-svg" viewBox="0 0 ${W} 170"><g class="est-fundo"></g><g class="est-trem"></g></svg><div class="est-feed"></div>`;
    const q = c => el.querySelector(c);
    q(".est-estilo").onchange = e => { estilo = e.target.value; localStorage.setItem("est_estilo", estilo); ultimo = ""; atualizar(); };

    function atualizar() {
      const a = dados && dados.agora, agora = Date.now() / 1000;
      const ativo = !!a && !["pronto", "falhou"].includes(a.etapa) && agora - a.quando < 900;
      q(".est-titulo").textContent = a ? `${a.app} · ${a.alvo} · spec ${a.spec}` : "Esteira parada: esperando demanda";
      q(".est-sub").textContent = a ? `${a.modelo || "—"} · volta ${a.volta || 0} · ${FRASE[a.etapa] || a.etapa} há ${Math.max(0, Math.round(agora - a.quando))}s${a.nota ? " · " + a.nota : ""}` : "";
      const chave = [estilo, posicao(a), a && a.etapa, a && a.volta, a && a.alvo, a && a.modelo, ativo, ((dados && dados.execucoes) || []).length].join("|");
      if (chave !== ultimo) {
        ultimo = chave;
        const r = desenhar(estilo, a, ativo, dados);
        q(".est-fundo").innerHTML = r.fundo;
        const t = q(".est-trem"); t.innerHTML = r.trem; t.style.transform = r.mover;
      }
      q(".est-feed").innerHTML = ((dados && dados.passos) || []).slice(-8).reverse().map(p =>
        `<div><span class="muted">${hora(p.quando)}</span> <b>${esc(p.app)}</b> · ${esc(p.alvo)} · ${esc(p.modelo || "")} ${esc(FRASE[p.etapa] || p.etapa)}${p.volta ? " (volta " + p.volta + ")" : ""}</div>`).join("") || '<div class="muted">nada ainda</div>';
    }

    async function buscar() {
      try { dados = await opts.api("/v1/admin/sdlc"); } catch (e) { dados = null; }
      atualizar();
    }
    buscar();
    const id = setInterval(() => { if (!el.isConnected) return clearInterval(id); if (!document.hidden) buscar(); }, 2000);
    return () => clearInterval(id);
  }

  window.EsteiraAoVivo = { mount, desenhar, posicao, mesa, ETAPAS, ESTILOS };
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_animacao_mount.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import json, shutil, subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parent.parent / "gateway/static/esteira.js"
NODE = shutil.which("node")


def _node(codigo):
    prog = "global.window={};require(%s);const E=window.EsteiraAoVivo;%s" % (json.dumps(str(JS)), codigo)
    r = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=20)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_mount_e_css():
    t = JS.read_text()
    assert 'window.EsteiraAoVivo = { mount, desenhar, posicao, mesa, ETAPAS, ESTILOS };' in t
    assert 'opts.api("/v1/admin/sdlc")' in t and "dados.agora" in t and "dados.passos" in t
    assert "@keyframes estPulso" in t and "@keyframes estBalao" in t and "setInterval" in t
    assert _node('console.log(JSON.stringify(typeof E.mount))') == "function"
```

---

## Parte 40 — animação: estilo Fábrica (`gateway/static/esteira.js`)

Uma esteira de fábrica: a correia anda (tracejado animado) enquanto a esteira trabalha, cada estação tem o seu
emoji (📋 🤖 🧪 🧑‍✈️ ✅) e a caixa 📦 vai de estação em estação. O robô da estação atual balança.
A resposta tem EXATAMENTE este bloco (copie letra por letra):
```
=== EDITAR gateway/static/esteira.js ===
<<<<
    } else {
      ETAPAS.forEach((e, i) => {
        if (i < 4) fundo += `<line x1="${x(i) + 14}" y1="${Y}" x2="${x(i + 1) - 14}" y2="${Y}" stroke="${i < pos ? "var(--ok)" : "var(--line)"}" stroke-width="3"/>`;
====
    } else if (estilo === "fabrica") {
      fundo += `<rect x="${x(0) - 50}" y="${Y + 10}" width="${x(4) - x(0) + 100}" height="22" rx="11" fill="var(--chip)"/>`;
      fundo += `<line class="est-correia${ativo ? " on" : ""}" x1="${x(0) - 40}" y1="${Y + 21}" x2="${x(4) + 40}" y2="${Y + 21}" stroke="var(--muted)" stroke-width="4"/>`;
      ETAPAS.forEach((e, i) => {
        fundo += `<text class="est-robo${i === pos && ativo ? " on" : ""}" x="${x(i)}" y="${Y - 30}" text-anchor="middle" font-size="30">${e[2]}</text>`;
        fundo += `<text x="${x(i)}" y="${Y + 55}" text-anchor="middle" font-size="13" fill="${cor(i, pos, a)}">${e[1]}</text>`;
        if (i === pos && a && a.modelo) fundo += `<text x="${x(i)}" y="${Y + 72}" text-anchor="middle" font-size="11" fill="var(--muted)">${esc(a.modelo)}</text>`;
      });
      trem = `<text x="18" y="26" text-anchor="middle" font-size="28">📦</text>`;
      mover = `translate(${x(pos) - 18}px,${Y - 18}px)`;
    } else {
      ETAPAS.forEach((e, i) => {
        if (i < 4) fundo += `<line x1="${x(i) + 14}" y1="${Y}" x2="${x(i + 1) - 14}" y2="${Y}" stroke="${i < pos ? "var(--ok)" : "var(--line)"}" stroke-width="3"/>`;
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_animacao_fabrica.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import json, shutil, subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parent.parent / "gateway/static/esteira.js"
NODE = shutil.which("node")


def _node(codigo):
    prog = "global.window={};require(%s);const E=window.EsteiraAoVivo;%s" % (json.dumps(str(JS)), codigo)
    r = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=20)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_fabrica():
    d = _node('const a={etapa:"coder",volta:2,alvo:"KAN-1",modelo:"qwen2.5-coder:7b"};console.log(JSON.stringify(E.desenhar("fabrica",a,true)))')
    assert "est-correia on" in d["fundo"] and "est-robo on" in d["fundo"] and "📦" in d["trem"]
    assert d["mover"] == "translate(252px,77px)" and "qwen2.5-coder:7b" in d["fundo"]
```

---

## Parte 41 — animação: estilo Escritório (`gateway/static/esteira.js`)

O time de modelos desenhado (ideia de escritórios de agentes ao vivo, como o Munder Difflin): cada nível tem uma
mesa com o seu avatar (gestor 🧭 phi4:14b, júnior 🐣, pleno 🧑‍💻, tech lead 🧑‍✈️) e o último modelo que sentou ali.
O card 📄 vai até a mesa de quem trabalha; o avatar balança e mostra um balão com o que está fazendo. No fim, o
arquivo 🗄️ (ou ❌ se falhou).
A resposta tem EXATAMENTE este bloco (copie letra por letra):
```
=== EDITAR gateway/static/esteira.js ===
<<<<
    } else {
      ETAPAS.forEach((e, i) => {
        if (i < 4) fundo += `<line x1="${x(i) + 14}" y1="${Y}" x2="${x(i + 1) - 14}" y2="${Y}" stroke="${i < pos ? "var(--ok)" : "var(--line)"}" stroke-width="3"/>`;
====
    } else if (estilo === "escritorio") {
      const m = mesa(a), passos = (dados && dados.passos) || [];
      MESAS.forEach((e, i) => {
        const ultimo = passos.slice().reverse().find(p => mesa(p) === i && p.modelo);
        const aqui = i === m && ativo;
        fundo += `<rect x="${x(i) - 70}" y="${Y + 10}" width="140" height="16" rx="4" fill="var(--chip)" stroke="var(--line)"/>`;
        fundo += `<text class="est-robo${aqui ? " on" : ""}" x="${x(i)}" y="${Y + 2}" text-anchor="middle" font-size="34">${e[2]}</text>`;
        fundo += `<text x="${x(i)}" y="${Y + 46}" text-anchor="middle" font-size="13" fill="${aqui ? "var(--warn)" : "var(--fg)"}">${e[1]}</text>`;
        fundo += `<text x="${x(i)}" y="${Y + 63}" text-anchor="middle" font-size="11" fill="var(--muted)">${esc(i === 0 ? "phi4:14b" : ultimo ? ultimo.modelo : "—")}</text>`;
        if (aqui) fundo += `<g class="est-balao"><rect x="${x(i) - 88}" y="${Y - 82}" width="176" height="26" rx="13" fill="var(--card)" stroke="var(--warn)"/><text x="${x(i)}" y="${Y - 64}" text-anchor="middle" font-size="12" fill="var(--fg)">${esc((FRASE[a.etapa] || a.etapa) + (a.volta ? " · volta " + a.volta : ""))}</text></g>`;
      });
      const fim = a && a.etapa === "pronto", erro = a && a.etapa === "falhou";
      fundo += `<text x="${x(4)}" y="${Y + 2}" text-anchor="middle" font-size="34">${erro ? "❌" : "🗄️"}</text><text x="${x(4)}" y="${Y + 46}" text-anchor="middle" font-size="13" fill="${fim ? "var(--ok)" : erro ? "var(--bad)" : "var(--fg)"}">Concluído</text>`;
      trem = `<rect width="90" height="22" rx="5" fill="var(--accent)"/><text x="45" y="15" text-anchor="middle" font-size="11" fill="#fff">📄 ${esc(a ? a.alvo : "—")}</text>`;
      mover = `translate(${(fim ? x(4) : x(m)) - 45}px,${Y + 14}px)`;
    } else {
      ETAPAS.forEach((e, i) => {
        if (i < 4) fundo += `<line x1="${x(i) + 14}" y1="${Y}" x2="${x(i + 1) - 14}" y2="${Y}" stroke="${i < pos ? "var(--ok)" : "var(--line)"}" stroke-width="3"/>`;
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_animacao_escritorio.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import json, shutil, subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parent.parent / "gateway/static/esteira.js"
NODE = shutil.which("node")


def _node(codigo):
    prog = "global.window={};require(%s);const E=window.EsteiraAoVivo;%s" % (json.dumps(str(JS)), codigo)
    r = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=20)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_escritorio():
    d = _node('const a={etapa:"coder",volta:2,alvo:"KAN-1",modelo:"qwen2.5-coder:7b"};const dd={passos:[{etapa:"coder",modelo:"deepseek-coder:1.3b"}]};'
              'console.log(JSON.stringify({e:E.desenhar("escritorio",a,true,dd),m:[E.mesa(null),'
              'E.mesa({etapa:"coder",modelo:"qwen2.5-coder:1.5b"}),E.mesa(a),E.mesa({etapa:"tech_lead"})]}))')
    assert d["m"] == [0, 1, 2, 3]
    assert "deepseek-coder:1.3b" in d["e"]["fundo"] and "est-robo on" in d["e"]["fundo"] and "est-balao" in d["e"]["fundo"]
    assert "KAN-1" in d["e"]["trem"] and d["e"]["mover"] == "translate(405px,109px)"
```

---

## Parte 42 — animação: estilo Kanban (`gateway/static/esteira.js`)

Colunas A fazer → Coder → Testes → Tech lead → Concluído (ideia do VisualAgents: ver quem passa o trabalho para
quem). O card atual anda entre as colunas com o modelo; a fila (demandas "na fila") fica em A fazer e os últimos
entregues em Concluído.
A resposta tem EXATAMENTE este bloco (copie letra por letra):
```
=== EDITAR gateway/static/esteira.js ===
<<<<
    } else {
      ETAPAS.forEach((e, i) => {
        if (i < 4) fundo += `<line x1="${x(i) + 14}" y1="${Y}" x2="${x(i + 1) - 14}" y2="${Y}" stroke="${i < pos ? "var(--ok)" : "var(--line)"}" stroke-width="3"/>`;
====
    } else if (estilo === "kanban") {
      const col = !a ? 0 : a.etapa === "pronto" ? 4 : a.etapa === "falhou" ? 0 : Math.min(3, Math.max(1, pos));
      const ex = ((dados && dados.execucoes) || []).slice(-4).reverse();
      const fila = (((dados && dados.ultima_rodada) || {}).demandas || []).filter(d => d.situacao === "na fila").slice(0, 3);
      COLUNAS.forEach((n, i) => {
        fundo += `<rect x="${x(i) - 82}" y="8" width="164" height="156" rx="8" fill="var(--chip)"/><text x="${x(i)}" y="26" text-anchor="middle" font-size="12" fill="var(--muted)">${n}</text>`;
      });
      fila.forEach((d, k) => { fundo += `<rect x="${x(0) - 74}" y="${70 + k * 28}" width="148" height="22" rx="5" fill="var(--card)" stroke="var(--line)"/><text x="${x(0)}" y="${85 + k * 28}" text-anchor="middle" font-size="11" fill="var(--fg)">${esc(d.key)}</text>`; });
      ex.filter(e => e.status === "aplicado" || e.status === "aprovado").slice(0, 3).forEach((e, k) => { fundo += `<rect x="${x(4) - 74}" y="${70 + k * 28}" width="148" height="22" rx="5" fill="var(--card)" stroke="var(--ok)"/><text x="${x(4)}" y="${85 + k * 28}" text-anchor="middle" font-size="11" fill="var(--ok)">✓ ${esc(e.key)}</text>`; });
      trem = `<rect width="148" height="24" rx="5" fill="${a && a.etapa === "falhou" ? "var(--bad)" : "var(--accent)"}"/><text x="74" y="16" text-anchor="middle" font-size="11" fill="#fff">${esc(a ? a.alvo + (a.modelo ? " · " + a.modelo.split(":")[1] : "") : "—")}</text>`;
      mover = `translate(${x(col) - 74}px,38px)`;
    } else {
      ETAPAS.forEach((e, i) => {
        if (i < 4) fundo += `<line x1="${x(i) + 14}" y1="${Y}" x2="${x(i + 1) - 14}" y2="${Y}" stroke="${i < pos ? "var(--ok)" : "var(--line)"}" stroke-width="3"/>`;
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_animacao_kanban.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import json, shutil, subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parent.parent / "gateway/static/esteira.js"
NODE = shutil.which("node")


def _node(codigo):
    prog = "global.window={};require(%s);const E=window.EsteiraAoVivo;%s" % (json.dumps(str(JS)), codigo)
    r = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=20)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_kanban():
    d = _node('const a={etapa:"coder",volta:2,alvo:"KAN-1",modelo:"qwen2.5-coder:7b"};const dd={execucoes:[{key:"KAN-7",status:"aplicado"}],ultima_rodada:{demandas:[{key:"KAN-8",situacao:"na fila"}]}};'
              'console.log(JSON.stringify(E.desenhar("kanban",a,true,dd)))')
    assert "KAN-8" in d["fundo"] and "✓ KAN-7" in d["fundo"] and d["mover"] == "translate(196px,38px)"
    assert "KAN-1 · 7b" in d["trem"]
```

---

## Parte 43 — toda falha vai para o Jira com o log completo (`sdlc_laco`, `sdlc_agente`, `sdlc_jira_mcp`)

Felipe (10/12): "toda falha precisa estar no comentário do Jira, o log completo". Hoje o comentário de falha leva só o
motivo cortado em 500 caracteres, e o comentário inteiro é cortado em 3.000 (REST) ou 1.500 (MCP). Agora:
- o `testar` guarda até 50 mil caracteres da saída (antes eram 3 mil);
- o `executar` guarda um `log` com TODAS as tentativas: modelo, volta, temperatura e a saída INTEIRA do teste (ou a
  resposta fora do formato);
- erro inesperado no `_rodada` guarda o traceback inteiro (`traceback.format_exc()`) no `log`;
- a execução guarda o `log` (até 100 mil caracteres) e o comentário de falha leva "Log completo:" com ele;
- o `comentar` nunca corta: quebra em pedaços (30 mil caracteres no REST, num bloco de código; 4 mil no MCP),
  numerados "(1/3)", "(2/3)"...
Vem depois das Partes 35 e 36 (os trechos antigos abaixo já têm `nivel` e `modelo`).
A resposta tem EXATAMENTE estes 10 blocos (copie letra por letra):
```
=== EDITAR gateway/sdlc.py ===
<<<<
        return {"ok": result.returncode == 0, "saida": result.stdout[-3000:] + result.stderr[-3000:], "segundos": time.time() - start_time}
====
        return {"ok": result.returncode == 0, "saida": result.stdout[-50000:] + result.stderr[-50000:], "segundos": time.time() - start_time}
>>>>
=== fim ===
=== EDITAR gateway/sdlc_laco.py ===
<<<<
    erro, volta, n, coder = "", 0, nivel, NIVEIS[nivel][0]
====
    erro, volta, n, coder = "", 0, nivel, NIVEIS[nivel][0]
    log = []
>>>>
=== fim ===
=== EDITAR gateway/sdlc_laco.py ===
<<<<
                except SdlcErro as e:
                    erro = str(e)
                    continue
                t = testar(w, card["aceite"])
                if not t["ok"]:
                    erro = t["saida"][-3000:]
                    continue
====
                except SdlcErro as e:
                    erro = str(e)
                    log.append(f"--- {coder} · volta {volta} · temperatura {temp}: resposta fora do formato ---\n{erro}\n{resposta}")
                    continue
                t = testar(w, card["aceite"])
                if not t["ok"]:
                    erro = t["saida"][-3000:]
                    log.append(f"--- {coder} · volta {volta} · temperatura {temp}: teste falhou ---\n{t['saida']}")
                    continue
>>>>
=== fim ===
=== EDITAR gateway/sdlc_laco.py ===
<<<<
    return {"status": "falhou", "voltas": volta, "diff": "", "motivo": erro[:500], "nivel": n, "modelo": coder}
====
    return {"status": "falhou", "voltas": volta, "diff": "", "motivo": erro[:500], "nivel": n, "modelo": coder,
            "log": "\n\n".join(log)}
>>>>
=== fim ===
=== EDITAR gateway/sdlc_agente.py ===
<<<<
import os, json, time, threading, subprocess, base64, urllib.request
====
import os, json, time, threading, subprocess, base64, urllib.request, traceback
>>>>
=== fim ===
=== EDITAR gateway/sdlc_agente.py ===
<<<<
    def comentar(self, key, texto):
        corpo = {"body": {"type": "doc", "version": 1, "content": [
            {"type": "paragraph", "content": [{"type": "text", "text": texto[:3000]}]}]}}
        self._req("POST", f"/rest/api/3/issue/{key}/comment", corpo)
====
    def comentar(self, key, texto):
        pedacos = [texto[i:i + 30000] for i in range(0, len(texto), 30000)] or [""]
        for n, p in enumerate(pedacos, 1):
            if len(pedacos) > 1:
                p = f"({n}/{len(pedacos)})\n" + p
            corpo = {"body": {"type": "doc", "version": 1, "content": [
                {"type": "codeBlock", "content": [{"type": "text", "text": p}]}]}}
            self._req("POST", f"/rest/api/3/issue/{key}/comment", corpo)
>>>>
=== fim ===
=== EDITAR gateway/sdlc_agente.py ===
<<<<
        res = {"status": "falhou", "voltas": 0, "diff": "", "motivo": str(e)[:500]}
====
        res = {"status": "falhou", "voltas": 0, "diff": "", "motivo": str(e)[:500], "log": traceback.format_exc()}
>>>>
=== fim ===
=== EDITAR gateway/sdlc_agente.py ===
<<<<
          "nivel": res.get("nivel", ""), "modelo": res.get("modelo", "")}
====
          "nivel": res.get("nivel", ""), "modelo": res.get("modelo", ""), "log": res.get("log", "")[-100000:]}
>>>>
=== fim ===
=== EDITAR gateway/sdlc_agente.py ===
<<<<
        jira.comentar(key, f"Esteira: {ex['status']}. Motivo: {ex['motivo']}")
====
        jira.comentar(key, f"Esteira: {ex['status']}. Motivo: {ex['motivo']}"
                      + (f"\n\nLog completo:\n{ex['log']}" if ex.get("log") else ""))
>>>>
=== fim ===
=== EDITAR gateway/sdlc_jira_mcp.py ===
<<<<
    def comentar(self, key, texto):
        self._pedir(f"comente em {key} exatamente: {json.dumps(texto[:1500], ensure_ascii=False)}. Devolva {{\"ok\": true}}")
====
    def comentar(self, key, texto):
        pedacos = [texto[i:i + 4000] for i in range(0, len(texto), 4000)] or [""]
        for n, p in enumerate(pedacos, 1):
            if len(pedacos) > 1:
                p = f"({n}/{len(pedacos)})\n" + p
            self._pedir(f"comente em {key} exatamente: {json.dumps(p, ensure_ascii=False)}. Devolva {{\"ok\": true}}")
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_log_falha.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import subprocess, sys

from gateway import db, sdlc, sdlc_agente, sdlc_laco
from gateway.sdlc_jira_mcp import JiraMcp

M = "=" * 3


def _repo(tmp_path):
    r = tmp_path / "app"; r.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(r)], check=True, capture_output=True)
    (r / "a.py").write_text("X = 1\n")
    subprocess.run(["git", "-C", str(r), "add", "."], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "i"],
                   check=True, capture_output=True)
    return r


def test_laco_guarda_o_log_inteiro_de_cada_volta(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    grande = "x" * 5000
    card = {"key": "KAN-1", "spec": "card", "arquivos": ["a.py"], "nivel": "senior",
            "aceite": f"{sys.executable} -c \"print('{grande}'); raise SystemExit(1)\""}
    res = sdlc_laco.executar(card, r, lambda m, p, **k: f"{M} a.py {M}\nX = 2\n{M} fim {M}")
    assert res["status"] == "falhou"
    assert "volta 1" in res["log"] and "volta 2" in res["log"] and "teste falhou" in res["log"]
    assert res["log"].count(grande) == 2


class J:
    def __init__(self):
        self.coments = []

    def mover(self, k, st):
        pass

    def comentar(self, k, t):
        self.coments.append(t)

    def tirar_label(self, k, l):
        pass


def test_falha_vai_para_o_jira_com_o_log_completo(tmp_path, monkeypatch):
    log = "linha do pytest\n" * 3000
    monkeypatch.setattr(sdlc_agente, "_pasta", lambda app: tmp_path)
    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar", lambda c, p, f: {
        "status": "falhou", "voltas": 4, "diff": "", "motivo": "teste falhou", "nivel": "senior",
        "modelo": "qwen2.5-coder:14b", "log": log})
    j = J()
    ex = sdlc_agente._rodada(j, cards=lambda: [{"key": "KAN-9", "app": "demo", "spec": "card", "aceite": "true",
                                                "arquivos": ["a.py"]}])
    assert ex["status"] == "falhou" and ex["log"] == log
    assert log in j.coments[-1] and "Log completo" in j.coments[-1]
    assert db.kv_get("sdlc_execucoes")[-1]["log"] == log


def test_erro_inesperado_manda_o_traceback(tmp_path, monkeypatch):
    def quebra(card, pasta, perguntar):
        raise RuntimeError("pasta sumiu")
    monkeypatch.setattr(sdlc_agente, "_pasta", lambda app: tmp_path)
    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar", quebra)
    j = J()
    sdlc_agente._rodada(j, cards=lambda: [{"key": "KAN-8", "app": "demo", "spec": "card", "aceite": "true",
                                           "arquivos": ["a.py"]}])
    assert "Traceback" in j.coments[-1] and "pasta sumiu" in j.coments[-1]


def test_jira_rest_quebra_comentario_grande_sem_cortar(monkeypatch):
    j = sdlc_agente.Jira()
    feitos = []
    monkeypatch.setattr(j, "_req", lambda metodo, caminho, corpo=None: feitos.append(corpo))
    texto = "".join(str(i % 10) for i in range(70000))
    j.comentar("KAN-1", texto)
    assert len(feitos) == 3
    partes = [c["body"]["content"][0]["content"][0]["text"] for c in feitos]
    assert feitos[0]["body"]["content"][0]["type"] == "codeBlock"
    assert partes[0].startswith("(1/3)\n") and "".join(p.split("\n", 1)[1] for p in partes) == texto


def test_jira_mcp_quebra_comentario_grande_sem_cortar(monkeypatch):
    j = JiraMcp()
    pedidos = []
    monkeypatch.setattr(j, "_pedir", lambda t: pedidos.append(t))
    j.comentar("KAN-1", "a" * 9000)
    assert len(pedidos) == 3 and all("KAN-1" in p for p in pedidos)
    assert sum(p.count("a") for p in pedidos) >= 9000
```

---

## Parte 44 — KPIs: falhas do modelo e falhas do Claude (`sdlc_parte`, `sdlc_painel`, `panel.html`)

Felipe (10/12): "nos KPIs conte as falhas do modelo e as falhas do Claude". O Claude escreve a spec; se o modelo
falha, a culpa é da spec. Toda falha ganha um dono:
- cada parte rodada guarda a impressão (sha1, 12 letras) do texto dela na spec (`spec`);
- falhou e depois passou com a MESMA spec: **falha do modelo**;
- falhou e só passou depois que a spec mudou: **falha do Claude** (a spec estava errada);
- ainda não passou: **em aberto**. Cards: falhou e depois aprovou é do modelo (card não guarda impressão);
- a aba Esteira ganha o KPI "Falhas: modelo · Claude" com as em aberto ao lado.
Vem depois das Partes 29, 30 e 31.
A resposta tem EXATAMENTE estes 5 blocos (copie letra por letra):
```
=== EDITAR gateway/sdlc_parte.py ===
<<<<
def registrar(n, r, segundos):
    from . import db
    item = {"parte": n, "ok": bool(r.get("ok")), "modelo": r.get("modelo", ""), "volta": r.get("volta", 0),
====
def registrar(n, r, segundos, texto=""):
    import hashlib
    from . import db
    item = {"parte": n, "ok": bool(r.get("ok")), "modelo": r.get("modelo", ""), "volta": r.get("volta", 0),
            "spec": hashlib.sha1(texto.encode()).hexdigest()[:12] if texto else "",
>>>>
=== fim ===
=== EDITAR gateway/sdlc_parte.py ===
<<<<
    registrar(a.n, r, time.time() - inicio)
====
    achou = re.search(rf"## Parte {a.n} .*?(?=\n---\n|\Z)", Path(a.spec).read_text(), flags=re.S)
    registrar(a.n, r, time.time() - inicio, achou.group(0) if achou else "")
>>>>
=== fim ===
=== EDITAR gateway/sdlc_painel.py ===
<<<<
def _metricas(execucoes, partes):
====
def _culpa(itens, chave):
    """Cada falha ganha um dono. Passou depois com a MESMA spec: falha do modelo. Só passou depois que a spec
    mudou: falha do Claude (a spec estava errada). Ainda não passou: em aberto."""
    modelo = claude = aberto = 0
    for i, p in enumerate(itens):
        if p.get("ok"):
            continue
        depois = next((q for q in itens[i + 1:] if q.get(chave) == p.get(chave) and q.get("ok")), None)
        if depois is None:
            aberto += 1
        elif depois.get("spec", "") != p.get("spec", ""):
            claude += 1
        else:
            modelo += 1
    return modelo, claude, aberto


def _metricas(execucoes, partes):
>>>>
=== fim ===
=== EDITAR gateway/sdlc_painel.py ===
<<<<
            "partes_por_modelo": por_modelo}
====
            "partes_por_modelo": por_modelo, **_falhas(execucoes, partes)}


def _falhas(execucoes, partes):
    cards = [{"key": e.get("key"), "ok": e.get("status") in ("aprovado", "aplicado")} for e in execucoes
             if e.get("status") in ("aprovado", "aplicado", "reprovado", "falhou")]
    pm, pc_, pa = _culpa(partes, "parte")
    cm, cc, ca = _culpa(cards, "key")
    return {"falhas_modelo": pm + cm, "falhas_claude": pc_ + cc, "falhas_abertas": pa + ca}
>>>>
=== fim ===
=== EDITAR gateway/panel.html ===
<<<<
 <div class="card kpi"><div class="muted small">Partes ok</div><div class="v">${pc(m.partes_ok_pct)} <span class="muted small">de ${m.partes??0}</span></div></div></div>
====
 <div class="card kpi"><div class="muted small">Partes ok</div><div class="v">${pc(m.partes_ok_pct)} <span class="muted small">de ${m.partes??0}</span></div></div>
 <div class="card kpi"><div class="muted small">Falhas: modelo · Claude</div><div class="v">${m.falhas_modelo??0} · ${m.falhas_claude??0} <span class="muted small">${m.falhas_abertas??0} em aberto</span></div></div></div>
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_falhas.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from pathlib import Path

from gateway import db, sdlc_painel, sdlc_parte


def test_culpa_de_cada_falha():
    partes = [
        {"parte": 1, "ok": False, "spec": "a"}, {"parte": 1, "ok": True, "spec": "a"},   # modelo errou
        {"parte": 2, "ok": False, "spec": "a"}, {"parte": 2, "ok": False, "spec": "a"},
        {"parte": 2, "ok": True, "spec": "b"},                                          # 2 do Claude
        {"parte": 3, "ok": False, "spec": "a"},                                         # em aberto
    ]
    assert sdlc_painel._culpa(partes, "parte") == (1, 2, 1)


def test_metricas_tem_as_falhas():
    ex = [{"key": "K1", "status": "falhou"}, {"key": "K1", "status": "aplicado"}, {"key": "K2", "status": "falhou"}]
    m = sdlc_painel._metricas(ex, [{"parte": 5, "ok": False, "spec": "x", "modelo": "m"},
                                   {"parte": 5, "ok": True, "spec": "y", "modelo": "m"}])
    assert (m["falhas_modelo"], m["falhas_claude"], m["falhas_abertas"]) == (1, 1, 1)


def test_registrar_guarda_a_impressao_da_spec():
    a = sdlc_parte.registrar(7, {"ok": False}, 1, "## Parte 7 — x")
    b = sdlc_parte.registrar(7, {"ok": True}, 1, "## Parte 7 — x (corrigida)")
    assert a["spec"] and b["spec"] and a["spec"] != b["spec"] and len(a["spec"]) == 12
    assert db.kv_get("sdlc_partes")[-1]["spec"] == b["spec"]


def test_principal_passa_o_texto_da_parte(tmp_path, monkeypatch):
    spec = tmp_path / "s.md"
    spec.write_text("# S\n\n## Parte 1 — um\ntexto um\n\n---\n\n## Parte 2 — dois\n")
    vistos = []
    monkeypatch.setattr(sdlc_parte, "registrar", lambda n, r, s, texto="": vistos.append(texto))
    sdlc_parte.principal([str(spec), "1", str(tmp_path), "--modelos", "m", "--testes", "t", "--arquivos", "a"],
                         rodar=lambda *a, **k: {"ok": True})
    assert vistos == ["## Parte 1 — um\ntexto um\n"]


def test_painel_mostra_as_falhas():
    t = (Path(__file__).resolve().parent.parent / "gateway/panel.html").read_text()
    assert "Falhas: modelo · Claude" in t and "m.falhas_modelo" in t and "m.falhas_claude" in t
```

---

## Parte 45 — explicabilidade 1/3: cada passo diz o porquê (`gateway/sdlc_agora.py`)

Felipe (10/12): "a esteira precisa ter explicabilidade!" e "quero saber quando os seus erros ferem o meu bolso".
**Sem código pronto**: aqui está o que fazer e o teste; o código é seu.
Lição (10/12): pedir 3 arquivos de uma vez, com formato livre, fez o 7b quebrar o EDITAR. Agora são 3 microtarefas
(45, 54, 55), cada uma com um arquivo e o formato fechado.

O arquivo é pequeno: responda com o **arquivo inteiro** `gateway/sdlc_agora.py` (formato `=== caminho ===` … `=== fim ===`).

1. `marcar` ganha o parâmetro nomeado `porque=""` (depois de `nota`) e guarda a chave `"porque"` no dicionário salvo.
2. `vivo`: cada `marcar` que ela faz passa um `porque`, com EXATAMENTE estes textos:
   - coder, primeira volta: `primeiro da escada`;
   - coder, volta seguinte com o MESMO modelo da volta anterior: `a volta anterior falhou; tenta de novo com outra temperatura`;
   - coder, volta seguinte com OUTRO modelo: `subiu de <modelo anterior> para <modelo novo>: o anterior falhou`
     (guarde o último modelo coder no dicionário `volta`, ao lado do `n`, começando em `""`);
   - a ordem no caminho do coder é: 1) `volta["n"] += 1`; 2) escolher o texto: `volta["n"] == 1` → primeiro da escada;
     senão, `modelo == volta["ultimo"]` → outra temperatura; senão → subiu de…; 3) `volta["ultimo"] = modelo`;
     4) `marcar(..., porque=<texto>)`. Ex.: 3b, 3b, 7b dão: primeiro da escada; outra temperatura; subiu de 3b para 7b;
   - testes: `a resposta chegou; os testes da spec decidem`;
   - tech_lead: `os testes passaram; o tech lead confere com a spec`.
`marcar` é chamado com argumentos por posição em outros arquivos; `porque` entra por último e com valor padrão.
**Não mude o resto do `vivo`:** a condição `if modelo == lider and volta["n"] > 0` continua igual (o líder só é
tech lead DEPOIS de uma volta de coder; se ele é o primeiro a responder, ele é coder), a ordem coder → `pedir` →
testes continua, e o `return` de cada caminho também. Só os `marcar` ganham o `porque` e o dicionário `volta`
ganha o último modelo. Os testes antigos `tests/test_sdlc_agora.py` também rodam.

### Teste
`tests/test_sdlc_porque.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import json

from gateway import db, sdlc_agora, sdlc_painel, sdlc_parte


def test_marcar_guarda_o_porque():
    a = sdlc_agora.marcar("demo", "KAN-1", "card", "coder", "m", 1, porque="primeiro da escada")
    assert a["porque"] == "primeiro da escada" and db.kv_get("sdlc_passos")[-1]["porque"] == "primeiro da escada"
    assert sdlc_agora.marcar("demo", "KAN-1", "card", "card")["porque"] == ""


def test_vivo_explica_cada_passo():
    vivo = sdlc_agora.vivo("demo", "KAN-1", "card", lambda m, p, t: "ok", "lider")
    vivo("a:3b", "p")
    passos = db.kv_get("sdlc_passos")
    assert passos[-2]["etapa"] == "coder" and passos[-2]["porque"] == "primeiro da escada"
    assert passos[-1]["etapa"] == "testes" and passos[-1]["porque"] == "a resposta chegou; os testes da spec decidem"
    vivo("a:3b", "p", temperatura=0.6)
    assert db.kv_get("sdlc_passos")[-2]["porque"] == "a volta anterior falhou; tenta de novo com outra temperatura"
    vivo("b:7b", "p")
    assert db.kv_get("sdlc_passos")[-2]["porque"] == "subiu de a:3b para b:7b: o anterior falhou"
    vivo("lider", "p")
    p = db.kv_get("sdlc_passos")[-1]
    assert p["etapa"] == "tech_lead" and p["porque"] == "os testes passaram; o tech lead confere com a spec"
```

---

## Parte 46 — explicabilidade e ROI na tela (`panel.html`)

Continua a Parte 45. **Sem código pronto**: o que fazer, as âncoras e o teste. O arquivo é grande: responda
só com blocos EDITAR, copiando a âncora letra por letra no lado `<<<<`.

Só `gateway/panel.html` (o histórico com o porquê é a Parte 67), aba Esteira: depois do KPI "Falhas: modelo · Claude" entra o KPI **"ROI da esteira"**, no
   mesmo formato `<div class="card kpi">` dos outros. Mostra, de `m.roi` (pode não existir: use `(m.roi||{})`):
   `pct_tempo_em_falha` em % com o texto "do tempo em falha", `minutos_modelo` em minutos de modelo, e
   "`partes_do_modelo` do modelo · `partes_copiadas` copiadas". A âncora é esta linha (o `</div>` final fecha a fileira
   de KPIs e tem que continuar no fim, depois do card novo). O lado `====` é: a MESMA linha da âncora SEM o último
   `</div>`, depois o card novo, depois o `</div>` (o KPI de falhas continua lá; nada some). Ou seja, a PRIMEIRA
   linha do lado `====` é exatamente esta (copie):
```
 <div class="card kpi"><div class="muted small">Falhas: modelo · Claude</div><div class="v">${m.falhas_modelo??0} · ${m.falhas_claude??0} <span class="muted small">${m.falhas_abertas??0} em aberto</span></div></div>
```
   A âncora (lado `<<<<`) é esta:
```
 <div class="card kpi"><div class="muted small">Falhas: modelo · Claude</div><div class="v">${m.falhas_modelo??0} · ${m.falhas_claude??0} <span class="muted small">${m.falhas_abertas??0} em aberto</span></div></div></div>
```
### Teste
`tests/test_sdlc_porque_tela.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def test_painel_mostra_o_roi():
    t = (RAIZ / "gateway/panel.html").read_text()
    assert "ROI da esteira" in t and "m.roi" in t and "pct_tempo_em_falha" in t
    assert "partes_do_modelo" in t and "partes_copiadas" in t and "minutos_modelo" in t
```

---

## Parte 47 — a spec fala o dialeto de cada modelo 1/3 (`gateway/sdlc_perfil.py`, novo)

Felipe (10/12): "com o valor do ROI, ajuste a forma que você faz a spec com base nos erros e veja qual modelo performa
melhor com base no que você escreve, a ponto da spec ser escrita de forma personalizada para cada LLM".
A spec continua UMA só. O que muda por modelo é um **perfil**: avisos aprendidos com as falhas dele, cada um com a
prova (a parte ou o card onde ele errou). Todo pedido que vai para a fila leva o perfil do modelo que vai responder.
O Claude ajusta os perfis pela linha de comando; o ROI por modelo e estilo mostra se o aviso ajudou.
**Sem código pronto**: o que fazer e o teste; o código é seu.

Lição (10/12): 3 arquivos de uma vez quebram o formato dos modelos pequenos; são 3 microtarefas (47, 56, 57).
A resposta é o **arquivo novo inteiro** `gateway/sdlc_perfil.py` (formato `=== caminho ===` … `=== fim ===`).

Novo `gateway/sdlc_perfil.py` (curto; guarda tudo no kv `sdlc_perfis` via `db.kv_get`/`db.kv_set`, um dicionário
   modelo → perfil):
   - `perfil(modelo)` devolve `{"avisos": [...]}` (lista vazia se o modelo não tem perfil);
   - `avisar(modelo, aviso, prova)` acrescenta `{"aviso", "prova", "quando": time.time()}`; aviso com o MESMO texto
     não entra de novo;
   - `tirar(modelo, aviso)` remove o aviso com esse texto;
   - `texto(modelo)`: `""` sem avisos; senão `"\n--- Perfil de <modelo> (erros que você já cometeu; não repita) ---\n"`
     seguido de uma linha `"- <aviso>\n"` por aviso;
   - `estilo(texto_da_parte)`: `"copiado"` quando `sdlc_selo.copiado(texto_da_parte)` é verdadeiro (a função já
     existe, Parte 55: importe `from . import db, sdlc_selo`); senão `"livre-grande"` se o texto passa de 6000
     caracteres; senão `"livre"`. Texto vazio ou `None` é `"livre"`;
   - linha de comando `python -m gateway.sdlc_perfil ver | avisar <modelo> <aviso> <prova> | tirar <modelo> <aviso>`;
     `ver` imprime o kv inteiro em JSON (`{}` se vazio).
### Teste
`tests/test_sdlc_perfil.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import io, json, subprocess, sys

from gateway import db, sdlc_painel, sdlc_parte, sdlc_perfil


def test_perfil_vazio_e_avisos_sem_repetir():
    assert sdlc_perfil.perfil("m:7b") == {"avisos": []}
    assert sdlc_perfil.texto("m:7b") == ""
    sdlc_perfil.avisar("m:7b", "não troque voltas por volta", "Parte 29")
    sdlc_perfil.avisar("m:7b", "não troque voltas por volta", "Parte 30")
    sdlc_perfil.avisar("m:7b", "responda com o arquivo inteiro", "Parte 31")
    av = sdlc_perfil.perfil("m:7b")["avisos"]
    assert [a["aviso"] for a in av] == ["não troque voltas por volta", "responda com o arquivo inteiro"]
    assert av[0]["prova"] == "Parte 29" and av[0]["quando"] > 0
    t = sdlc_perfil.texto("m:7b")
    assert t.startswith("\n--- Perfil de m:7b") and "- não troque voltas por volta\n" in t
    assert sdlc_perfil.perfil("outro") == {"avisos": []}


def test_tirar_aviso():
    sdlc_perfil.avisar("m:3b", "x", "p")
    sdlc_perfil.tirar("m:3b", "x")
    assert sdlc_perfil.perfil("m:3b") == {"avisos": []}


def test_estilo_da_spec():
    M = "=" * 3
    assert sdlc_perfil.estilo(f"## Parte 1\n{M} a.py {M}\nx\n{M} fim {M}\n") == "copiado"
    assert sdlc_perfil.estilo("## Parte 1\nFaça a soma.\n") == "livre"
    assert sdlc_perfil.estilo("## Parte 1\n" + "x" * 7000) == "livre-grande"
    assert sdlc_perfil.estilo("") == "livre"


def test_cli(tmp_path):
    env = {"PATH": "/usr/bin:/bin", "GATEWAY_DATA_DIR": str(tmp_path)}
    import os
    env.update({k: v for k, v in os.environ.items() if k.startswith("GATEWAY") or k in ("HOME", "PYTHONPATH")})
    r = subprocess.run([sys.executable, "-m", "gateway.sdlc_perfil", "ver"], capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    json.loads(r.stdout)
```

---

## Parte 48 — modelo × estilo e perfis na tela (`panel.html`)

Continua a Parte 47. **Sem código pronto.** O `panel.html` é grande: responda só com EDITAR, âncora copiada letra por
letra no lado `<<<<`.

Na aba Esteira entram dois cartões `<div class="card">` no lugar da marca que a Parte 75 pôs. A resposta é UM
bloco EDITAR e COMEÇA EXATAMENTE com estas 4 linhas (copie; a marca aparece UMA vez só):
```
=== EDITAR gateway/panel.html ===
<<<<
<!-- PERFIS: os cartoes da Parte 48 entram aqui, no lugar desta linha -->
====
```
Depois do `====` vêm os dois cartões, depois `>>>>` e `=== fim ===`. Sem crases. A marca está DENTRO do template
string (crase) da função `esteira(v)`, onde já existem `d` (a resposta da API), `m = d.metricas||{}` e `esc`: escreva
HTML puro com `${...}` para as partes dinâmicas, igual à linha do cartão "Partes entregues por modelo", que é assim:
`<div class="card"><h3>Partes entregues por modelo</h3><table><tr><th>Modelo</th><th>Entregas</th></tr>${Object.entries(m.partes_por_modelo||{}).map(([k,n])=>`<tr><td>${esc(k)}</td><td>${n}</td></tr>`).join("")||'<tr><td colspan="2" class="muted">nada ainda</td></tr>'}</table></div>`.
Os cartões:
1. **"Modelo × estilo da spec"**: uma tabela com uma linha por chave de `m.modelo_estilo` (pode não existir: use
   `(m.modelo_estilo||{})`), colunas Modelo · estilo, Rodadas, Passou (`ok_pct` %), Na primeira volta
   (`primeira_volta_pct` %), Minutos. Sem dados: uma linha "nada ainda".
2. **"Perfil de cada modelo"**: para cada modelo de `d.perfis` (use `(d.perfis||{})`), o nome e a lista dos
   `.avisos`, cada um com o texto do aviso e, em `muted small`, a `.prova`. Tudo passado por `esc(...)`.

### Teste
`tests/test_sdlc_perfil_tela.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from pathlib import Path

T = (Path(__file__).resolve().parent.parent / "gateway/panel.html").read_text()


def test_tabela_modelo_por_estilo():
    assert "Modelo × estilo da spec" in T and "m.modelo_estilo" in T
    assert "primeira_volta_pct" in T and "ok_pct" in T


def test_perfis_na_tela():
    assert "Perfil de cada modelo" in T and "d.perfis" in T and ".avisos" in T and ".prova" in T
```

---

## Parte 49 — a nota da esteira: o KPI que o Claude persegue (`gateway/sdlc_nota.py`, novo)

Felipe (10/12): "a ideia é ter um KPI para você usar como base para melhorar… eu não quero ficar olhando essa esteira e
o único jeito é KPI". Uma nota de 0 a 10, dos últimos 7 dias, feita de 4 itens com meta. O item de menor nota é o
`pior`: é onde o Claude mexe primeiro (spec, perfil do modelo ou microtarefa). **Sem código pronto.**

A lógica vai num arquivo NOVO e pequeno, `gateway/sdlc_nota.py`; a Parte 62 liga ele no painel. A resposta é o
**arquivo novo inteiro** (formato `=== gateway/sdlc_nota.py ===` … `=== fim ===`), com `import datetime`, `import time`,
`from . import db` e duas funções:

**`nota(partes, agora=None)`** (`agora` padrão `time.time()`; para contar as falhas do Claude use
`from .sdlc_painel import _culpa` DENTRO da função, para não dar import circular). Considere só as
partes com `quando >= agora - 7 dias` (parte sem `quando` fica de fora). Devolve
`{"valor", "pior", "itens": [...]}`; cada item é `{"nome", "valor", "meta", "nota", "ok"}`, nesta ordem:

| nome | valor | meta (texto exato) | nota (0 a 10, 1 casa) | ok |
|---|---|---|---|---|
| `primeira_volta` | % das partes com `ok` e `volta == 1` sobre todas | `>= 80%` | valor ÷ 10 | valor >= 80 |
| `falhas_claude` | `_culpa(recentes, "parte")[1]`, chamado UMA vez com a LISTA inteira das partes dos 7 dias (`_culpa` devolve a tupla `(modelo, claude, aberto)`; o item do meio é do Claude) | `0` | máx(0, 10 − 2 × valor) | valor == 0 |
| `tempo_em_falha` | % dos `segundos` em partes com `ok` falso | `<= 20%` | 10 − valor ÷ 10 | valor <= 20 |
| `codigo_do_modelo` | % das partes ok com `copiado` falso, sobre as partes ok | `100%` | valor ÷ 10 | valor == 100 |

- Fórmulas exatas (`pct(a, b)` = `round(100 * a / b)` se `b` senão `None`; `ok_` = partes com `p["ok"]`):
  - `primeira_volta` = `pct(len([p for p in recentes if p["ok"] and p["volta"] == 1]), len(recentes))`
  - `falhas_claude` = `_culpa(recentes, "parte")[1]`
  - `tempo_em_falha` = `pct(sum(p["segundos"] for p in recentes if not p["ok"]), sum(p["segundos"] for p in recentes))`
  - `codigo_do_modelo` = `pct(len([p for p in ok_ if not p.get("copiado")]), len(ok_))` (um NÚMERO, nunca `True`/`False`)
  - notas: `valor / 10`, `max(0, 10 - 2 * valor)`, `round(10 - valor / 10, 1)`, `valor / 10`; `None` quando `valor` é `None`.
- Percentuais inteiros: `round(100 * a / b)`, `None` se `b == 0`. Sem dados para o item: `valor` e `nota` `None`, `ok` `False`.
- `valor` da nota: média das notas que não são `None`, 1 casa; `None` se nenhuma.
- **PRIMEIRA coisa depois de filtrar os 7 dias**: `if not recentes:` devolva já
  `{"valor": None, "pior": None, "itens": [{"nome": n, "valor": None, "meta": m, "nota": None, "ok": False} for n, m in ...]}`
  com os 4 nomes e metas da tabela (até `falhas_claude` fica `None` aqui; `_culpa` de lista vazia daria 0, e 0 é nota 10).
- `pior`: `ruins = [i for i in itens if not i["ok"] and i["nota"] is not None]`; `pior = min(ruins, key=lambda i: i["nota"])["nome"]`
  se `ruins`, senão `None`.
- Exemplo (é o teste): notas 5.0, 8.0, 4.3, 6.7 → `valor` 6.0 e `pior` `"tempo_em_falha"` (4.3 é a menor).

**`guardar(metricas)`**: pega `metricas["nota"]`, guarda no kv `sdlc_nota_hist` um item por dia
`{"dia": "AAAA-MM-DD", "valor", "pior"}` (`datetime.date.today().isoformat()`); se o último item já é de hoje, ele é
trocado (não acrescentado); guarde os últimos 90. Devolve o próprio `metricas`.

### Teste
`tests/test_sdlc_nota.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import time

from gateway import db, sdlc_painel

AGORA = time.time()


def _p(parte, ok, volta=1, seg=60, copiado=False, spec="a", dias=0):
    return {"parte": parte, "ok": ok, "volta": volta, "segundos": seg, "copiado": copiado, "spec": spec,
            "modelo": "m", "quando": AGORA - dias * 86400}


def test_nota_dez_quando_tudo_bate_a_meta():
    n = sdlc_painel._nota([_p(1, True), _p(2, True)], agora=AGORA)
    assert n["valor"] == 10.0 and n["pior"] is None
    assert [i["nome"] for i in n["itens"]] == ["primeira_volta", "falhas_claude", "tempo_em_falha", "codigo_do_modelo"]
    assert all(i["ok"] for i in n["itens"])


def test_nota_mostra_o_pior():
    partes = [_p(1, False, seg=240, spec="a"), _p(1, True, spec="b"), _p(2, True, copiado=True), _p(3, True, volta=2)]
    n = sdlc_painel._nota(partes, agora=AGORA)
    it = {i["nome"]: i for i in n["itens"]}
    assert it["primeira_volta"]["valor"] == 50 and it["primeira_volta"]["nota"] == 5.0
    assert it["falhas_claude"]["valor"] == 1 and it["falhas_claude"]["nota"] == 8.0
    assert it["tempo_em_falha"]["valor"] == 57 and it["tempo_em_falha"]["nota"] == 4.3
    assert it["codigo_do_modelo"]["valor"] == 67 and it["codigo_do_modelo"]["nota"] == 6.7
    assert n["valor"] == 6.0 and n["pior"] == "tempo_em_falha"
    assert not it["primeira_volta"]["ok"] and it["primeira_volta"]["meta"] == ">= 80%"


def test_so_os_ultimos_sete_dias():
    n = sdlc_painel._nota([_p(1, False, dias=8), _p(2, True)], agora=AGORA)
    assert n["valor"] == 10.0


def test_sem_dados():
    n = sdlc_painel._nota([], agora=AGORA)
    assert n["valor"] is None and n["pior"] is None and all(i["nota"] is None for i in n["itens"])


def test_estado_guarda_uma_nota_por_dia():
    db.kv_set("sdlc_partes", [_p(1, True)])
    e = sdlc_painel._estado()
    assert e["metricas"]["nota"]["valor"] == 10.0
    sdlc_painel._estado()
    h = db.kv_get("sdlc_nota_hist")
    assert len(h) == 1 and h[0]["valor"] == 10.0 and len(h[0]["dia"]) == 10
```


### Teste do arquivo novo
`tests/test_sdlc_nota_mod.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import time

from gateway import db, sdlc_nota

AGORA = time.time()


def _p(parte, ok, volta=1, seg=60, copiado=False, spec="a", dias=0):
    return {"parte": parte, "ok": ok, "volta": volta, "segundos": seg, "copiado": copiado, "spec": spec,
            "modelo": "m", "quando": AGORA - dias * 86400}


def test_nota_dez_quando_tudo_bate_a_meta():
    n = sdlc_nota.nota([_p(1, True), _p(2, True)], agora=AGORA)
    assert n["valor"] == 10.0 and n["pior"] is None
    assert [i["nome"] for i in n["itens"]] == ["primeira_volta", "falhas_claude", "tempo_em_falha", "codigo_do_modelo"]
    assert all(i["ok"] for i in n["itens"])


def test_nota_mostra_o_pior():
    partes = [_p(1, False, seg=240, spec="a"), _p(1, True, spec="b"), _p(2, True, copiado=True), _p(3, True, volta=2)]
    n = sdlc_nota.nota(partes, agora=AGORA)
    it = {i["nome"]: i for i in n["itens"]}
    assert it["primeira_volta"]["valor"] == 50 and it["primeira_volta"]["nota"] == 5.0
    assert it["falhas_claude"]["valor"] == 1 and it["falhas_claude"]["nota"] == 8.0
    assert it["tempo_em_falha"]["valor"] == 57 and it["tempo_em_falha"]["nota"] == 4.3
    assert it["codigo_do_modelo"]["valor"] == 67 and it["codigo_do_modelo"]["nota"] == 6.7
    assert n["valor"] == 6.0 and n["pior"] == "tempo_em_falha"
    assert not it["primeira_volta"]["ok"] and it["primeira_volta"]["meta"] == ">= 80%"


def test_so_os_ultimos_sete_dias():
    n = sdlc_nota.nota([_p(1, False, dias=8), _p(2, True)], agora=AGORA)
    assert n["valor"] == 10.0


def test_sem_dados():
    n = sdlc_nota.nota([], agora=AGORA)
    assert n["valor"] is None and n["pior"] is None and all(i["nota"] is None for i in n["itens"])


def test_guardar_uma_nota_por_dia():
    m = {"nota": sdlc_nota.nota([_p(1, True)], agora=AGORA)}
    assert sdlc_nota.guardar(m) is m
    sdlc_nota.guardar(m)
    h = db.kv_get("sdlc_nota_hist")
    assert len(h) == 1 and h[0]["valor"] == 10.0 and h[0]["pior"] is None and len(h[0]["dia"]) == 10
```
---

## Parte 50 — a nota na tela (`panel.html`)

Continua a Parte 49. **Sem código pronto.** A resposta é UM bloco EDITAR (a Parte 76 já pôs a marca) e COMEÇA
EXATAMENTE com estas 4 linhas (copie; a marca aparece UMA vez só):
```
=== EDITAR gateway/panel.html ===
<<<<
<!-- NOTA: o cartao da Parte 50 entra aqui, no lugar desta linha -->
====
```
Depois do `====` vem o cartão, depois `>>>>` e `=== fim ===`. Sem crases. A marca está DENTRO do template string
(crase) da função `esteira(v)`, onde já existem `d`, `m = d.metricas||{}`, `esc` e `dot`: escreva HTML com `${...}`,
como os cartões vizinhos.
O cartão é um `<div class="card">` **"Nota da esteira"**: o `valor` de `m.nota` grande (ou `-`), o `pior`
em destaque ("pior: …") e uma tabela com os `.itens`: nome, valor, `.meta`, nota, e um ponto verde/vermelho pelo `ok`
(use o `dot(...)` que o painel já tem). `m.nota` pode não existir: use `(m.nota||{})` e `((m.nota||{}).itens||[])`.

### Teste
`tests/test_sdlc_nota_tela.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from pathlib import Path

T = (Path(__file__).resolve().parent.parent / "gateway/panel.html").read_text()


def test_nota_na_tela():
    assert "Nota da esteira" in T and "m.nota" in T and ".itens" in T and ".pior" in T and ".meta" in T
```

---

## Parte 51 — KPI vira cenário: céu, humor e ritmo (`gateway/static/esteira.js`)

Felipe (10/12): "ver número, KPI, tá meio do passado… é só bater o olho e entender, não precisa nem olhar número…
às vezes uma cor… se no escritório o ROI tá menor, as pessoas estão com uma cara mais fechada… pensa fora da caixa".
A nota da esteira (Parte 49) vira cenário. Esta parte cria só as 3 funções puras; a Parte 52 as usa no desenho.
**Sem código pronto.** O arquivo é grande: responda só com EDITAR (âncoras copiadas letra por letra).

Em `gateway/static/esteira.js`, dentro do `(function () { ... })()`, crie:
- `clima(nota)` → `{icone, cor, frase}`:
  `null`/`undefined` → `🌫️`, `var(--muted)`, `sem dados ainda`; `>= 8` → `☀️`, `var(--ok)`, `céu limpo`;
  `>= 6` → `🌤️`, `var(--warn)`, `algumas nuvens`; `>= 4` → `🌧️`, `var(--warn)`, `chovendo falha`;
  abaixo de 4 → `⛈️`, `var(--bad)`, `tempestade: olhe o pior KPI`.
- `humor(nota)` → `null`/`undefined` `😶`; `>= 8` `😄`; `>= 6` `🙂`; `>= 4` `😐`; abaixo `😟`.
- `ritmo(pct)` → segundos da viagem do trem: `null`/`undefined` → `3`; senão `1 + (100 − pct) ÷ 25`, com 1 casa
  (100% → 1 s, rápido; 0% → 5 s, lento).

A resposta é UM bloco EDITAR (a Parte 72 já pôs a marca no arquivo). O lado `<<<<` é EXATAMENTE esta linha
(copie; o arquivo não vem no pedido):
```
  // CENARIO: as funcoes da Parte 51 entram aqui, no lugar desta linha
```
O lado `====` NÃO repete a marca: são só as 3 funções (`function clima(nota) {…}`, `function humor(nota) {…}`,
`function ritmo(pct) {…}`, com 2 espaços de recuo) e, por último, a linha
`  Object.assign(window.EsteiraAoVivo, { clima, humor, ritmo });`. Feche com `>>>>` e `=== fim ===`. Sem crases.

### Teste
`tests/test_sdlc_cenario.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import json, shutil, subprocess
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "gateway/static/esteira.js"
NODE = shutil.which("node")


def _node(codigo):
    prog = "global.window={};require(%s);const E=window.EsteiraAoVivo;%s" % (json.dumps(str(JS)), codigo)
    r = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=20)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_clima_humor_ritmo():
    d = _node('console.log(JSON.stringify({c:[null,9,7,5,2].map(E.clima),h:[null,8,6,4,3.9].map(E.humor),'
              'r:[null,100,0,50].map(E.ritmo)}))')
    assert [c["icone"] for c in d["c"]] == ["🌫️", "☀️", "🌤️", "🌧️", "⛈️"]
    assert [c["cor"] for c in d["c"]] == ["var(--muted)", "var(--ok)", "var(--warn)", "var(--warn)", "var(--bad)"]
    assert d["c"][0]["frase"] == "sem dados ainda" and d["c"][4]["frase"] == "tempestade: olhe o pior KPI"
    assert d["h"] == ["😶", "😄", "🙂", "😐", "😟"]
    assert d["r"] == [3, 1, 5, 3]


def test_export_antigo_continua():
    t = JS.read_text()
    assert "window.EsteiraAoVivo = { mount, desenhar, posicao, mesa, ETAPAS, ESTILOS };" in t
```

---

## Parte 52 — o cenário: a função `cenario` (`gateway/static/esteira.js`)

Continua a Parte 51. **Sem código pronto.** Lição (10/12): vários EDITAR num arquivo grande falham; agora a lógica
toda vai numa função só, `cenario(estilo, dados, r)`, que recebe o que `desenhar` já montou (`r` = `{fundo, trem,
mover}`) e devolve um objeto NOVO `{...r, fundo: r.fundo + <extras>, duracao}`. A Parte 74 liga ela no `desenhar`.

A resposta é UM bloco EDITAR (a Parte 73 já pôs a marca). O lado `<<<<` é EXATAMENTE esta linha (copie):
```
  // CENARIO2: a funcao cenario da Parte 52 entra aqui, no lugar desta linha
```
A resposta COMEÇA EXATAMENTE com estas 5 linhas (copie; a marca aparece UMA vez só, e logo depois vem `====`):
```
=== EDITAR gateway/static/esteira.js ===
<<<<
  // CENARIO2: a funcao cenario da Parte 52 entra aqui, no lugar desta linha
====
  function cenario(estilo, dados, r) {
```
Depois do `====` vem a função `cenario` inteira (2 espaços de recuo) e, por último, a linha
`  Object.assign(window.EsteiraAoVivo, { cenario });`. Feche com `>>>>` e `=== fim ===`. Sem crases.

Dentro de `cenario` (as funções `clima`, `humor`, `ritmo` e as constantes `W`, `X0`, `PASSO`, `Y` já existem no arquivo;
`x` NÃO existe fora do `desenhar`):
- a PRIMEIRA linha da função é `const x = i => X0 + i * PASSO;`;
- `const m = (dados && dados.metricas) || {}`, `const nt = m.nota || {}`, `const itens = nt.itens || []`,
  `const item = nome => (itens.find(i => i.nome === nome) || {}).valor` (dá `undefined` se não há);
- `let extra = ""`;
- **céu (todo estilo):** `const c = clima(nt.valor)`; `extra +=` um `<text class="est-clima" x="${W - 30}" y="30"
  text-anchor="end" font-size="26">` com `${c.icone}` e dentro um `<title>${c.frase}</title>`, fechando `</text>`;
- **escritório** (`estilo === "escritorio"`): para `i` de 0 a 3, `extra +=` `<text class="est-humor" x="${x(i) + 26}"
  y="${Y - 22}" font-size="18">${humor(nt.valor)}</text>`; e se `item("codigo_do_modelo")` não é `undefined`/`null`,
  `extra +=` um `<text x="${x(4)}" y="${Y - 40}" text-anchor="middle" font-size="16">` com `"💰".repeat(Math.round(
  item("codigo_do_modelo") / 20))` e `</text>`;
- **fábrica** (`estilo === "fabrica"`): `const n = Math.min(5, (m.falhas_modelo || 0) + (m.falhas_claude || 0))`;
  se `n > 0`, `extra +=` `<text x="${x(2)}" y="${Y + 90}" text-anchor="middle" font-size="16">${"🗑️".repeat(n)}</text>`;
- devolve `Object.assign({}, r, { fundo: r.fundo + extra, duracao: ritmo(item("primeira_volta")) })`. ATENÇÃO:
  `ritmo` trata `null`/`undefined`; passe o valor como está.

### Teste
`tests/test_sdlc_cenario_func.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import json, shutil, subprocess
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "gateway/static/esteira.js"
NODE = shutil.which("node")


def _node(codigo):
    prog = "global.window={};require(%s);const E=window.EsteiraAoVivo;%s" % (json.dumps(str(JS)), codigo)
    r = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=20)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


R = 'const r={fundo:"F",trem:"T",mover:"M"};'
D = ('const d=(nota,v1,cm,fm,fc)=>({passos:[],metricas:{falhas_modelo:fm,falhas_claude:fc,nota:{valor:nota,itens:['
     '{nome:"primeira_volta",valor:v1},{nome:"codigo_do_modelo",valor:cm}]}}});')


def test_mantem_o_que_veio_e_poe_o_ceu():
    x = _node(R + D + 'console.log(JSON.stringify(E.cenario("metro",d(9,100,100,0,0),r)))')
    assert x["fundo"].startswith("F") and x["trem"] == "T" and x["mover"] == "M"
    assert "est-clima" in x["fundo"] and "☀️" in x["fundo"] and "céu limpo" in x["fundo"]
    assert "🌫️" in _node(R + 'console.log(JSON.stringify(E.cenario("mini",{passos:[]},r)))')["fundo"]
    assert "🌫️" in _node(R + 'console.log(JSON.stringify(E.cenario("mini",undefined,r)))')["fundo"]


def test_duracao():
    x = _node(R + D + 'console.log(JSON.stringify([E.cenario("metro",d(9,100,100,0,0),r),'
              'E.cenario("kanban",d(3,0,0,0,0),r),E.cenario("metro",{passos:[]},r)]))')
    assert [y["duracao"] for y in x] == [1, 5, 3]


def test_escritorio_e_fabrica():
    x = _node(R + D + 'console.log(JSON.stringify([E.cenario("escritorio",d(9,100,100,0,0),r),'
              'E.cenario("escritorio",d(3,10,40,0,0),r),E.cenario("fabrica",d(5,50,50,2,1),r),'
              'E.cenario("fabrica",d(5,50,50,9,9),r),E.cenario("metro",d(5,50,100,9,9),r)]))')
    assert x[0]["fundo"].count("est-humor") == 4 and x[0]["fundo"].count("😄") == 4 and x[0]["fundo"].count("💰") == 5
    assert x[1]["fundo"].count("😟") == 4 and x[1]["fundo"].count("💰") == 2
    assert [y["fundo"].count("🗑️") for y in x[2:4]] == [3, 5]
    assert "💰" not in x[4]["fundo"] and "🗑️" not in x[4]["fundo"] and "est-humor" not in x[4]["fundo"]
```
---

## Parte 53 — o robô do Jira cria card (`gateway/sdlc_jira_mcp.py`)

Antes da Parte 37: o `JiraMcp` ganha `criar(epico, titulo, descricao, labels)`, que pede ao robô do Jira uma Tarefa
filha do épico e devolve a key. **Atenção:** o "Devolva {...}" dentro do código é ordem para o robô do Jira, NÃO
para você; a sua resposta NÃO é JSON. O arquivo é grande: a resposta é EXATAMENTE este 1 bloco (copie letra por letra):
```
=== EDITAR gateway/sdlc_jira_mcp.py ===
<<<<
    def tirar_label(self, key, label):
        self._pedir(f'tire a label "{label}" de {key}. Devolva {{"ok": true}}')
====
    def tirar_label(self, key, label):
        self._pedir(f'tire a label "{label}" de {key}. Devolva {{"ok": true}}')

    def criar(self, epico, titulo, descricao, labels):
        r = self._pedir(f"crie uma issue do tipo Tarefa no projeto KAN, filha do épico {epico}, com o título "
                        f"{json.dumps(titulo, ensure_ascii=False)}, as labels {json.dumps(labels)} e a descrição "
                        f"exatamente (markdown): {json.dumps(descricao, ensure_ascii=False)}. Devolva {{\"key\": \"KAN-...\"}}")
        return (r or {}).get("key")
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_jira_criar.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import json
from types import SimpleNamespace

from gateway import sdlc_jira_mcp


def test_jira_mcp_cria_e_devolve_a_key(monkeypatch):
    monkeypatch.setattr(sdlc_jira_mcp, "_claude_bin", lambda: "/bin/claude")
    pedidos = []

    def rodar(cmd, **k):
        pedidos.append(cmd)
        return SimpleNamespace(stdout=json.dumps({"is_error": False, "result": '{"key": "KAN-77"}'}), returncode=0)

    j = sdlc_jira_mcp.JiraMcp(rodar=rodar)
    assert j.criar("KAN-1", "[demo] T1", "**Spec:** card", ["sdlc", "demo", "pronto-para-ia"]) == "KAN-77"
    assert "filha do épico KAN-1" in pedidos[0][2] and "pronto-para-ia" in pedidos[0][2]
```

---

## Parte 54 — explicabilidade 2/3: o ROI nas métricas (`gateway/sdlc_painel.py`)

Continua a Parte 45. **Sem código pronto.** Responda com o **arquivo inteiro** `gateway/sdlc_painel.py`, igual ao
atual mais a mudança abaixo (não tire nada do que já existe).

Em `_metricas`, o resultado ganha a chave `"roi"` com:
- `minutos_modelo`: soma de `segundos` de todas as partes ÷ 60, arredondada com 1 casa;
- `minutos_em_falha`: o mesmo, só das partes com `ok` falso;
- `pct_tempo_em_falha`: inteiro, 100 × em_falha ÷ total, com o `pct` que já existe (`None` se o total é 0);
- `partes_copiadas`: partes com `ok` e `copiado` verdadeiros;
- `partes_do_modelo`: partes com `ok` verdadeiro e `copiado` falso ou ausente.
Parte sem `segundos` conta 0 (use `p.get("segundos", 0)`).

### Teste
`tests/test_sdlc_porque_roi.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import json

from gateway import db, sdlc_agora, sdlc_painel, sdlc_parte


def test_metricas_tem_o_roi():
    partes = [
        {"parte": 1, "ok": False, "modelo": "m", "segundos": 600, "spec": "a", "copiado": True},
        {"parte": 1, "ok": True, "modelo": "m", "segundos": 120, "spec": "b", "copiado": True},
        {"parte": 2, "ok": True, "modelo": "m", "segundos": 180, "spec": "c", "copiado": False},
        {"parte": 3, "ok": True, "modelo": "m", "segundos": 0, "spec": "d"},
    ]
    r = sdlc_painel._metricas([], partes)["roi"]
    assert r == {"minutos_modelo": 15.0, "minutos_em_falha": 10.0, "pct_tempo_em_falha": 67,
                 "partes_copiadas": 1, "partes_do_modelo": 2}
    assert sdlc_painel._metricas([], [])["roi"]["pct_tempo_em_falha"] is None
```

---

## Parte 55 — explicabilidade 3/3: o selo "copiado" e o porquê do fim (`gateway/sdlc_selo.py`, novo)

Continua a Parte 45. **Sem código pronto.** Lição (10/12): o 7b erra EDITAR escrevendo código, e o 14b não aceita
pedido grande (teto de 8192 tokens na GPU). Por isso a lógica nova vai num arquivo NOVO e pequeno, que você escreve
inteiro; a Parte 59 liga ele no `sdlc_parte.py`.

A resposta é o **arquivo novo inteiro** `gateway/sdlc_selo.py` (formato `=== gateway/sdlc_selo.py ===` … `=== fim ===`),
só com `import re` e duas funções:
1. `copiado(texto)` → `True` quando o texto tem alguma linha que é, inteira, `=== <arquivo> ===` ou
   `=== EDITAR <arquivo> ===`, onde `<arquivo>` é um nome de arquivo sem espaço (ex.: `=== gateway/x.py ===`,
   `=== EDITAR a.py ===`). A linha `=== fim ===` NÃO conta. Texto vazio ou `None` → `False`. Dica: `re.search` com
   `re.M`, âncoras `^` e `$`, e `(?!fim ===)` para pular o fim.
2. `porque_fim(ok)` → `"passou nos testes da spec"` se `ok`, senão `"falhou em todas as voltas; o log está no resultado"`.

### Teste
`tests/test_sdlc_selo.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from gateway import sdlc_selo

M = "=" * 3


def test_copiado():
    assert sdlc_selo.copiado(f"## Parte 9\n```\n{M} EDITAR a.py {M}\n<<<<\nx\n====\ny\n>>>>\n{M} fim {M}\n```\n") is True
    assert sdlc_selo.copiado(f"## Parte 9\n{M} gateway/x.py {M}\nX\n{M} fim {M}\n") is True
    assert sdlc_selo.copiado(f"## Parte 9\nFaça a soma. No fim escreva {M} fim {M}.\n{M} fim {M}\n") is False
    assert sdlc_selo.copiado("## Parte 9\nFaça a função soma.\n") is False
    assert sdlc_selo.copiado("") is False and sdlc_selo.copiado(None) is False


def test_porque_fim():
    assert sdlc_selo.porque_fim(True) == "passou nos testes da spec"
    assert sdlc_selo.porque_fim(False) == "falhou em todas as voltas; o log está no resultado"
```
---

## Parte 56 — dialeto 2/3: o pedido leva o perfil (`gateway/sdlc_parte.py`, cola copiada)

Continua a Parte 47 (a lógica está no `sdlc_perfil.py`, escrito pelo modelo). Aqui só a cola no arquivo grande.
A resposta é EXATAMENTE estes 3 blocos (copie letra por letra):
```
=== EDITAR gateway/sdlc_parte.py ===
<<<<
from . import config, sdlc_selo
====
from . import config, sdlc_selo, sdlc_perfil
>>>>
=== fim ===
=== EDITAR gateway/sdlc_parte.py ===
<<<<
        "prompt": prompt,
====
        "prompt": prompt + sdlc_perfil.texto(modelo),
>>>>
=== fim ===
=== EDITAR gateway/sdlc_parte.py ===
<<<<
            "segundos": round(segundos), "quando": time.time(),
====
            "segundos": round(segundos), "quando": time.time(),
            "estilo": sdlc_perfil.estilo(texto),
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_perfil_parte.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import io, json, subprocess, sys

from gateway import db, sdlc_painel, sdlc_parte, sdlc_perfil


def test_pedir_junta_o_perfil_do_modelo(monkeypatch):
    sdlc_perfil.avisar("m:7b", "use o nome real do arquivo", "Parte 38")
    enviados = []

    class R(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): pass

    def abrir(req, timeout=None):
        enviados.append(json.loads(req.data))
        return R(json.dumps({"response": "ok"}).encode())
    monkeypatch.setattr(sdlc_parte.urllib.request, "urlopen", abrir)
    assert sdlc_parte.pedir("m:7b", "PEDIDO", 0.2) == "ok"
    assert enviados[0]["prompt"].startswith("PEDIDO") and "use o nome real do arquivo" in enviados[0]["prompt"]
    sdlc_parte.pedir("m:3b", "PEDIDO", 0.2)
    assert enviados[1]["prompt"] == "PEDIDO"


def test_registrar_guarda_o_estilo():
    assert sdlc_parte.registrar(5, {"ok": True}, 1, "## Parte 5\nFaça.\n")["estilo"] == "livre"
    assert sdlc_parte.registrar(5, {"ok": True}, 1)["estilo"] == "livre"
```

---

## Parte 57 — dialeto 3/3: a tabela modelo × estilo (`gateway/sdlc_tabela.py`, novo)

Continua a Parte 47. **Sem código pronto.** Lição (10/12): o 7b devolve pedaço solto quando o arquivo é grande; a
lógica nova vai num arquivo NOVO e pequeno e a Parte 62 liga ele no painel.
A resposta é o **arquivo novo inteiro** `gateway/sdlc_tabela.py` (formato `=== gateway/sdlc_tabela.py ===` … `=== fim ===`),
com uma função `modelo_estilo(partes)`:
- agrupe as partes pela chave `"<modelo> · <estilo>"` (`p.get("modelo")`; estilo ausente ou vazio vira `?`);
- para cada grupo devolva `{"rodadas", "ok_pct", "primeira_volta_pct", "minutos"}`: `rodadas` = quantas partes;
  `ok_pct` = inteiro `round(100 * <com ok> / rodadas)`; `primeira_volta_pct` = o mesmo para `ok` E `volta == 1`;
  `minutos` = `round(soma de p.get("segundos", 0) / 60, 1)`.
Sem dependência de outro módulo do Gateway.

### Teste
`tests/test_sdlc_tabela.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from gateway import sdlc_tabela


def test_modelo_estilo():
    partes = [
        {"parte": 1, "ok": False, "modelo": "a", "volta": 2, "segundos": 60, "estilo": "livre"},
        {"parte": 1, "ok": True, "modelo": "a", "volta": 1, "segundos": 120, "estilo": "livre"},
        {"parte": 2, "ok": True, "modelo": "a", "volta": 1, "segundos": 30, "estilo": "copiado"},
        {"parte": 3, "ok": True, "modelo": "b", "volta": 2, "segundos": 60},
    ]
    t = sdlc_tabela.modelo_estilo(partes)
    assert t["a · livre"] == {"rodadas": 2, "ok_pct": 50, "primeira_volta_pct": 50, "minutos": 3.0}
    assert t["a · copiado"] == {"rodadas": 1, "ok_pct": 100, "primeira_volta_pct": 100, "minutos": 0.5}
    assert t["b · ?"] == {"rodadas": 1, "ok_pct": 100, "primeira_volta_pct": 0, "minutos": 1.0}
    assert sdlc_tabela.modelo_estilo([]) == {}
```
---

## Parte 58 — a resposta cabe um arquivo inteiro (`gateway/sdlc_parte.py`)

Lição (10/12, pesquisa do aider confirmada aqui): escrevendo código, o 7b erra o formato EDITAR (esquece o `====`) e
acerta o arquivo inteiro. Arquivo de até ~10 mil caracteres precisa caber numa resposta: o limite sobe de 2500 para
4096 tokens. A resposta é EXATAMENTE este bloco (copie letra por letra):
```
=== EDITAR gateway/sdlc_parte.py ===
<<<<
            "num_predict": 2500
====
            "num_predict": 4096
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_num_predict.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import io, json

from gateway import sdlc_parte


def test_resposta_cabe_um_arquivo_inteiro(monkeypatch):
    enviados = []

    class R(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): pass

    def abrir(req, timeout=None):
        enviados.append(json.loads(req.data))
        return R(json.dumps({"response": "ok"}).encode())
    monkeypatch.setattr(sdlc_parte.urllib.request, "urlopen", abrir)
    sdlc_parte.pedir("m", "P", 0.2)
    assert enviados[0]["options"]["num_predict"] == 4096
```

---

## Parte 59 — liga o selo no `sdlc_parte.py` (cola, copiada)

Vem depois da Parte 55. Só a cola: 3 linhas no arquivo grande. A resposta é EXATAMENTE estes 3 blocos (copie letra
por letra):
```
=== EDITAR gateway/sdlc_parte.py ===
<<<<
from . import config
====
from . import config, sdlc_selo
>>>>
=== fim ===
=== EDITAR gateway/sdlc_parte.py ===
<<<<
            "spec": hashlib.sha1(texto.encode()).hexdigest()[:12] if texto else "",
====
            "spec": hashlib.sha1(texto.encode()).hexdigest()[:12] if texto else "",
            "copiado": sdlc_selo.copiado(texto),
>>>>
=== fim ===
=== EDITAR gateway/sdlc_parte.py ===
<<<<
                      r.get("volta", 0), (r.get("erro") or "")[-200:])
====
                      r.get("volta", 0), (r.get("erro") or "")[-200:], porque=sdlc_selo.porque_fim(r.get("ok")))
>>>>
=== fim ===
```

### Teste
Rodam `tests/test_sdlc_porque_parte.py` e `tests/test_sdlc_parte.py` (já existem).

---

## Parte 60 — a ferramenta perdoa a embalagem (`gateway/sdlc_tolerante.py`, novo)

Lição (10/12): três entregas com código BOM foram recusadas só pela embalagem: resposta em JSON
(`{"response": "..."}`), crases (```` ```python ````) em volta do bloco e arquivo novo marcado como `=== EDITAR x ===`
sem `<<<<`. Isso vale para toda app da esteira. **Sem código pronto.** A resposta é o **arquivo novo inteiro**
`gateway/sdlc_tolerante.py` (formato `=== gateway/sdlc_tolerante.py ===` … `=== fim ===`), só com `import json`,
`import re`, a constante `CAB = re.compile(r"^=== (EDITAR )?(?!fim ===)\S+ ===$")` ("cabeçalho": linha
`=== <arquivo> ===` ou `=== EDITAR <arquivo> ===`, nunca `=== fim ===`) e a função `normalizar(resposta)`. Passo a passo:
1. `texto = resposta or ""` e `final = texto.endswith("\n")`.
2. **JSON:** `linhas = texto.strip().splitlines()`; se a primeira começa com ```` ``` ```` tire-a; se a última começa
   com ```` ``` ```` tire-a. Tente `json.loads("\n".join(linhas))` (erro `ValueError`: ignore). Se deu um `dict` e algum
   valor é texto que contém `=== `, faça `texto` = esse valor e `final = texto.endswith("\n")`.
3. **Crases:** `ls = texto.splitlines()`, `saida = []`, `dentro = False`. Para cada posição `i` e linha `l` de `ls`:
   - se `l` começa com ```` ``` ````: PULE a linha (não põe em `saida`) quando `not dentro`, OU a última linha já
     posta em `saida` casa com `CAB`, OU a próxima linha `ls[i + 1]` (se existe) é `=== fim ===`. Senão, ponha;
   - senão, se `CAB.match(l)`: `dentro = True` e ponha `l`;
   - senão, se `l == "=== fim ==="`: `dentro = False` e ponha `l`;
   - senão, ponha `l` (o cabeçalho e todo conteúdo SEMPRE vão para `saida`).
4. **EDITAR sem trecho:** para cada posição `i` de `saida`, se `saida[i]` é `=== EDITAR <arquivo> ===` e não existe
   `saida[i + 1]` ou ela não é `<<<<`, troque `saida[i]` por `=== <arquivo> ===`.
5. Devolva `"\n".join(saida)`, mais `"\n"` se `final`.
Resposta que já está certa volta igual, letra por letra.

### Teste
`tests/test_sdlc_tolerante.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import json

from gateway import sdlc_tolerante as t

M = "=" * 3


def test_resposta_certa_nao_muda():
    r = f"{M} a.py {M}\nX = 1\n{M} fim {M}\n{M} EDITAR b.py {M}\n<<<<\nY = 1\n====\nY = 2\n>>>>\n{M} fim {M}\n"
    assert t.normalizar(r) == r


def test_tira_crases_em_volta_e_dentro_do_bloco():
    r = f"```python\n{M} a.py {M}\n```python\nX = 1\n```\n{M} fim {M}\n```\n"
    assert t.normalizar(r) == f"{M} a.py {M}\nX = 1\n{M} fim {M}\n"


def test_editar_sem_trecho_vira_arquivo_inteiro():
    r = f"{M} EDITAR novo.py {M}\n```python\nimport os\n```\n{M} fim {M}\n"
    assert t.normalizar(r) == f"{M} novo.py {M}\nimport os\n{M} fim {M}\n"


def test_desembrulha_json():
    dentro = f"{M} a.py {M}\nX = 1\n{M} fim {M}\n"
    r = "```json\n" + json.dumps({"response": dentro}) + "\n```"
    assert t.normalizar(r) == dentro
    assert t.normalizar(json.dumps({"ok": True})) == json.dumps({"ok": True})


def test_crase_no_meio_do_codigo_fica():
    r = f"{M} README.md {M}\ntexto\n```\ncodigo\n```\nfim do texto\n{M} fim {M}\n"
    assert t.normalizar(r) == r
```

---

## Parte 61 — liga a tolerância no leitor de respostas (cola, copiada)

Vem depois da Parte 60. A resposta é EXATAMENTE estes 2 blocos (copie letra por letra):
```
=== EDITAR gateway/sdlc_laco.py ===
<<<<
from .sdlc import preparar, testar, diff, escrever, SdlcErro
====
from .sdlc import preparar, testar, diff, escrever, SdlcErro
from . import sdlc_tolerante
>>>>
=== fim ===
=== EDITAR gateway/sdlc_laco.py ===
<<<<
def _blocos(resposta, atuais):
    achados = {}
====
def _blocos(resposta, atuais):
    resposta = sdlc_tolerante.normalizar(resposta)
    achados = {}
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_tolerante_liga.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from gateway.sdlc_laco import _blocos

M = "=" * 3


def test_blocos_aceita_embalagem_errada():
    r = f"```python\n{M} EDITAR novo.py {M}\n```python\nX = 1\n```\n{M} fim {M}\n```"
    assert _blocos(r, {"novo.py": ""})["novo.py"] == "X = 1\n"
```

---

## Parte 62 — liga tabela, nota e perfis no painel (cola, copiada)

Vem depois das Partes 57 e 49. Só a cola no `sdlc_painel.py`. A resposta é EXATAMENTE estes 4 blocos (copie letra por
letra):
```
=== EDITAR gateway/sdlc_painel.py ===
<<<<
from . import auth, db
====
from . import auth, db, sdlc_tabela
>>>>
=== fim ===
=== EDITAR gateway/sdlc_painel.py ===
<<<<
def _metricas(execucoes, partes):
====
def _nota(partes, agora=None):
    from . import sdlc_nota  # aqui dentro: sdlc_nota importa _culpa deste arquivo
    return sdlc_nota.nota(partes, agora)


def _guardar(metricas):
    from . import sdlc_nota
    return sdlc_nota.guardar(metricas)


def _metricas(execucoes, partes):
>>>>
=== fim ===
=== EDITAR gateway/sdlc_painel.py ===
<<<<
            "partes_por_modelo": por_modelo, **_falhas(execucoes, partes),
====
            "partes_por_modelo": por_modelo, **_falhas(execucoes, partes),
            "modelo_estilo": sdlc_tabela.modelo_estilo(partes), "nota": _nota(partes),
>>>>
=== fim ===
=== EDITAR gateway/sdlc_painel.py ===
<<<<
            "metricas": _metricas(execucoes, db.kv_get("sdlc_partes") or []),
            "agora": db.kv_get("sdlc_agora"), "passos": db.kv_get("sdlc_passos") or []}
====
            "metricas": _guardar(_metricas(execucoes, db.kv_get("sdlc_partes") or [])),
            "agora": db.kv_get("sdlc_agora"), "passos": db.kv_get("sdlc_passos") or [],
            "perfis": db.kv_get("sdlc_perfis") or {}}
>>>>
=== fim ===
```

### Teste
Rodam `tests/test_sdlc_perfil_painel.py`, `tests/test_sdlc_nota.py` e os testes de métricas (já existem).

---

## Parte 63 — a resposta encolhe para o pedido caber no 14b (`gateway/sdlc_parte.py`, cola copiada)

Lição (10/12): a fila recusa no 14b pedido + resposta acima de 8192 tokens (teto da GPU). Com a resposta fixa em 4096
(Parte 58), a 2ª volta (que leva o erro e a tentativa anterior) passava do teto e o tech lead nunca tentava. Agora a
resposta é `max(1500, min(4096, 8192 - 400 - int(len(prompt) / 2.7)))` (a fila conta 2,7 caracteres por token no Qwen). A resposta é EXATAMENTE este bloco (copie letra por letra):
```
=== EDITAR gateway/sdlc_parte.py ===
<<<<
            "num_predict": 4096
====
            "num_predict": max(1500, min(4096, 8192 - 400 - int(len(prompt) / 2.7)))
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_num_predict.py` (vem pronto da spec; troca o da Parte 58):
```python
import io, json

from gateway import sdlc_parte


def _enviado(monkeypatch, prompt):
    enviados = []

    class R(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): pass

    def abrir(req, timeout=None):
        enviados.append(json.loads(req.data))
        return R(json.dumps({"response": "ok"}).encode())
    monkeypatch.setattr(sdlc_parte.urllib.request, "urlopen", abrir)
    sdlc_parte.pedir("m", prompt, 0.2)
    return enviados[0]["options"]["num_predict"]


def test_resposta_cabe_um_arquivo_inteiro(monkeypatch):
    assert _enviado(monkeypatch, "P") == 4096


def test_pedido_grande_encolhe_a_resposta_para_caber_em_8192(monkeypatch):
    n = _enviado(monkeypatch, "x" * 12000)
    assert n == 8192 - 400 - int(12000 / 2.7) and n + int(12000 / 2.7) + 256 <= 8192
    assert _enviado(monkeypatch, "x" * 40000) == 1500
```

---

## Parte 64 — a 2ª volta sabe que a 1ª foi desfeita (`gateway/sdlc_parte.py`, cola copiada)

Lição (10/12, Parte 49): antes de cada volta a ferramenta devolve os arquivos ao original; o modelo via a tentativa
anterior e mandava EDITAR em cima dela num arquivo que não existia mais, e nada era aplicado. A resposta é EXATAMENTE
este bloco (copie letra por letra):
```
=== EDITAR gateway/sdlc_parte.py ===
<<<<
        txt += "SUA TENTATIVA ANTERIOR:\n" + tentativa + "\nERRO:\n" + erro[-1200:] + "\n"
====
        txt += "SUA TENTATIVA ANTERIOR:\n" + tentativa + "\nERRO:\n" + erro[-1200:] + "\n"
        txt += ("A TENTATIVA ANTERIOR FOI DESFEITA: os arquivos estão como na versão atual acima. "
                "Arquivo novo vai INTEIRO de novo (=== caminho ===), nunca EDITAR.\n")
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_volta_desfeita.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from gateway import sdlc_parte


def test_segunda_volta_avisa_que_a_tentativa_foi_desfeita(tmp_path):
    spec = "cab\n## Parte 1 — x\nfaça\n"
    p = sdlc_parte.montar(spec, 1, tmp_path, ["novo.py"], (), "=== novo.py ===\nX\n=== fim ===", "deu erro")
    assert "A TENTATIVA ANTERIOR FOI DESFEITA" in p and "nunca EDITAR" in p
    assert "DESFEITA" not in sdlc_parte.montar(spec, 1, tmp_path, ["novo.py"], (), "", "")
```

---

## Parte 65 — o trecho do EDITAR é achado mesmo com espaço diferente (`gateway/sdlc_trecho.py`, novo)

Lição (10/12, Parte 46): o 7b copiou a âncora sem o espaço do começo da linha e usou `>>>>` no lugar de `====`;
o código estava certo e nada foi aplicado. **Sem código pronto.** A resposta é o **arquivo novo inteiro**
`gateway/sdlc_trecho.py` (formato `=== gateway/sdlc_trecho.py ===` … `=== fim ===`), sem import, com duas funções:

1. `achar(base, antigo)` → `(inicio, fim)`, posições de caracteres em `base`, ou `None`:
   - se `antigo.strip() == ""`: `None`;
   - `linhas = base.splitlines(keepends=True)` e `alvo = antigo.splitlines()`; compare sempre LINHAS INTEIRAS (nunca
     procure `antigo` no meio de uma linha), em duas passadas, e devolva a primeira janela que bater:
     1ª passada: `[l.rstrip("\n") for l in linhas[k:k + len(alvo)]] == alvo`;
     2ª passada: `[l.strip() for l in linhas[k:k + len(alvo)]] == [l.strip() for l in alvo]`;
     com `k` de `0` a `len(linhas) - len(alvo)`; a janela vira `(inicio, fim)` com
     `inicio = len("".join(linhas[:k]))` e `fim = len("".join(linhas[:k + len(alvo)]))`;
   - nada bateu: `None`.
2. `consertar(resposta)`, passo a passo:
   - `ls = resposta.splitlines()`, `saida = []`, `i = 0`.
   - Enquanto `i < len(ls)`:
     - se `ls[i]` começa com `"=== EDITAR "`: ache `j` = a primeira posição depois de `i` com `ls[j] == "=== fim ==="`
       (se não há, `j = len(ls)`). `bloco = ls[i + 1:j]` (as linhas ENTRE o cabeçalho e o fim, na ordem).
       `setas` = posições em `bloco` cuja linha `.strip()` é `">>>>"`; `tem_igual` = alguma linha de `bloco` tem
       `.strip() == "===="` (bloco certo: NÃO mexa). Só quando as QUATRO condições valem —
       `"<<<<" in bloco`, `not tem_igual`, `len(setas) == 1` e `j < len(ls)` — faça `bloco[setas[0]] = "===="` e
       `bloco.append(">>>>")`. Depois `saida += [ls[i]] + bloco` e `i = j` (o `=== fim ===` entra na volta seguinte
       pelo caso de baixo).
     - senão: `saida.append(ls[i])` e `i += 1`.
   - Devolva `"\n".join(saida)`, mais `"\n"` se `resposta` terminava com `"\n"`.
   Bloco certo, e tudo fora de blocos EDITAR, sai igual, letra por letra, NA MESMA ORDEM.

### Teste
`tests/test_sdlc_trecho.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from gateway import sdlc_trecho as t

M = "=" * 3


def test_achar_exato_e_sem_espacos():
    base = "a\n  <div>x</div>\nb\n"
    assert t.achar(base, "  <div>x</div>") == (2, 17)
    assert t.achar(base, "<div>x</div>") == (2, 17)
    assert t.achar(base, "<div>x</div>  \nb") == (2, 19)
    assert t.achar(base, "nada") is None and t.achar(base, "") is None and t.achar(base, "  ") is None


def test_consertar_editar_com_setas_no_lugar_do_igual():
    r = f"{M} EDITAR a.py {M}\n<<<<\nX\n>>>> \nY\n{M} fim {M}\n"
    assert t.consertar(r) == f"{M} EDITAR a.py {M}\n<<<<\nX\n====\nY\n>>>>\n{M} fim {M}\n"


def test_consertar_nao_mexe_no_que_esta_certo():
    r = f"{M} EDITAR a.py {M}\n<<<<\nX\n====\nY\n>>>>\n{M} fim {M}\n{M} b.py {M}\n>>>>\n{M} fim {M}\n"
    assert t.consertar(r) == r
```

---

## Parte 66 — liga o `sdlc_trecho` no leitor de respostas (cola, copiada)

Vem depois da Parte 65. A resposta é EXATAMENTE estes 3 blocos (copie letra por letra):
```
=== EDITAR gateway/sdlc_laco.py ===
<<<<
from . import sdlc_tolerante
====
from . import sdlc_tolerante, sdlc_trecho
>>>>
=== fim ===
=== EDITAR gateway/sdlc_laco.py ===
<<<<
    resposta = sdlc_tolerante.normalizar(resposta)
====
    resposta = sdlc_trecho.consertar(sdlc_tolerante.normalizar(resposta))
>>>>
=== fim ===
=== EDITAR gateway/sdlc_laco.py ===
<<<<
        if base is None or antigo + "\n" not in base:
            raise SdlcErro(f"trecho não encontrado em {caminho}")
        achados[caminho] = base.replace(antigo + "\n", novo + "\n", 1)
====
        lugar = sdlc_trecho.achar(base or "", antigo)
        if base is None or lugar is None:
            raise SdlcErro(f"trecho não encontrado em {caminho}")
        achados[caminho] = base[:lugar[0]] + novo + "\n" + base[lugar[1]:]
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_trecho_liga.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from gateway.sdlc_laco import _blocos

M = "=" * 3


def test_blocos_acha_trecho_sem_espaco_e_conserta_setas():
    r = f"{M} EDITAR p.html {M}\n<<<<\n<b>x</b>\n>>>>\n<b>y</b>\n{M} fim {M}\n"
    assert _blocos(r, {"p.html": "a\n <b>x</b>\nc\n"})["p.html"] == "a\n<b>y</b>\nc\n"
```

---

## Parte 67 — o porquê no histórico da animação (`static/esteira.js`)

Continua a Parte 46. **Sem código pronto.** O arquivo é grande e não vem no pedido: responda só com UM bloco EDITAR.

`gateway/static/esteira.js`, histórico embaixo da animação: cada linha do histórico, quando `p.porque` existe,
   termina com ` — ` e o porquê num `<span class="muted">`, passado por `esc(p.porque)` (sem `p.porque`, nada muda).
   Faça um EDITAR cujo lado `<<<<` são EXATAMENTE estas 2 linhas (copie letra por letra; o arquivo não vem no pedido)
   e o lado `====` são as mesmas 2 linhas com a mudança logo antes do `</div>` da segunda:
```
      q(".est-feed").innerHTML = ((dados && dados.passos) || []).slice(-8).reverse().map(p =>
        `<div><span class="muted">${hora(p.quando)}</span> <b>${esc(p.app)}</b> · ${esc(p.alvo)} · ${esc(p.modelo || "")} ${esc(FRASE[p.etapa] || p.etapa)}${p.volta ? " (volta " + p.volta + ")" : ""}</div>`).join("") || '<div class="muted">nada ainda</div>';
```

### Teste
`tests/test_sdlc_porque_feed.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def test_animacao_mostra_o_porque_no_historico():
    t = (RAIZ / "gateway/static/esteira.js").read_text()
    linha = next(l for l in t.splitlines() if "est-feed" in l and "innerHTML =" in l)
    bloco = t[t.index(linha):t.index(linha) + 700]
    assert "p.porque" in bloco and "esc(p.porque)" in bloco
```

---

## Parte 68 — marcas quase certas viram certas (`gateway/sdlc_marcas.py`, novo)

Lição (10/12, Parte 46): código certo, nada aplicado: o 7b escreveu `>>>> ` (com espaço no fim) e o 14b escreveu `>>>`.
**Sem código pronto.** A resposta é o **arquivo novo inteiro** `gateway/sdlc_marcas.py` (formato
`=== gateway/sdlc_marcas.py ===` … `=== fim ===`), sem import, com a função `limpar(resposta)`:
- trabalhe linha a linha (`resposta.split("\n")` e junte de volta com `"\n"`: assim o `"\n"` do fim se mantém);
- para cada linha, `s = linha.strip()`: se `s` é `"<<<"` ou `"<<<<"` a linha vira `"<<<<"`; se `s` é `"===="` vira
  `"===="`; se `s` é `">>>"` ou `">>>>"` vira `">>>>"`; se `s` começa com `"=== "` e termina com `" ==="` a linha vira `s`;
- qualquer outra linha fica IGUAL, letra por letra (com os espaços dela).

### Teste
`tests/test_sdlc_marcas.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from gateway import sdlc_marcas as t

M = "=" * 3


def test_marcas_tortas_viram_certas():
    r = f"{M} EDITAR a.py {M}\n<<< \nX\n==== \nY\n>>> \n{M} fim {M}   \n"
    assert t.limpar(r) == f"{M} EDITAR a.py {M}\n<<<<\nX\n====\nY\n>>>>\n{M} fim {M}\n"


def test_resto_fica_igual():
    r = "  x = 1  \n<<<<\n    >>> a\nsem fim"
    assert t.limpar(r) == r
```

---

## Parte 69 — liga as marcas e explica a resposta sem bloco (cola, copiada)

Vem depois da Parte 68. Antes, resposta sem nenhum bloco reconhecido rodava os testes com nada aplicado e o erro
não dizia o motivo. A resposta é EXATAMENTE estes 3 blocos (copie letra por letra):
```
=== EDITAR gateway/sdlc_laco.py ===
<<<<
from . import sdlc_tolerante, sdlc_trecho
====
from . import sdlc_tolerante, sdlc_trecho, sdlc_marcas
>>>>
=== fim ===
=== EDITAR gateway/sdlc_laco.py ===
<<<<
    resposta = sdlc_trecho.consertar(sdlc_tolerante.normalizar(resposta))
====
    resposta = sdlc_trecho.consertar(sdlc_marcas.limpar(sdlc_tolerante.normalizar(resposta)))
>>>>
=== fim ===
=== EDITAR gateway/sdlc_parte.py ===
<<<<
                escrever(worktree, list(arquivos), _blocos(resposta, atuais))
====
                blocos = _blocos(resposta, atuais)
                if not blocos:
                    raise ValueError("nenhum bloco reconhecido na resposta: use === caminho === ... === fim === "
                                     "ou === EDITAR caminho === com <<<<, ====, >>>> e === fim ===")
                escrever(worktree, list(arquivos), blocos)
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_marcas_liga.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import pytest

from gateway import sdlc_parte
from gateway.sdlc_laco import _blocos

M = "=" * 3


def test_blocos_aceita_marca_torta():
    r = f"{M} EDITAR p.html {M}\n<<<<\n<b>x</b>\n>>> \n<b>y</b>\n{M} fim {M}\n"
    assert _blocos(r, {"p.html": "a\n<b>x</b>\n"})["p.html"] == "a\n<b>y</b>\n"


def test_resposta_sem_bloco_vira_erro_explicado(tmp_path):
    (tmp_path / "t.py").write_text("def test_x():\n    assert False\n")
    r = sdlc_parte.rodar("cab\n## Parte 1 — x\nfaça\n", 1, tmp_path, ["m"], 1, ["t.py"], ["a.py"],
                         pedir=lambda m, p, t: "não sei")
    assert not r["ok"] and "nenhum bloco reconhecido" in r["erro"]
```

---

## Parte 70 — fecha o EDITAR que esqueceu o `>>>>` (`gateway/sdlc_fechar.py`, novo)

Lição (10/12, Parte 46): o 14b mandou o código certo, com `<<<<` e `====`, mas sem a linha `>>>>` antes do
`=== fim ===`, e nada foi aplicado. **Sem código pronto.** A resposta é o **arquivo novo inteiro**
`gateway/sdlc_fechar.py` (formato `=== gateway/sdlc_fechar.py ===` … `=== fim ===`), sem import, com `fechar(resposta)`,
passo a passo:
- `ls = resposta.split("\n")`, `saida = []`, `dentro = False`, `viu_igual = False`, `viu_setas = False`.
- Para cada linha `l` de `ls`, nesta ordem:
  - se `l` começa com `"=== EDITAR "`: `dentro = True`, `viu_igual = False`, `viu_setas = False`;
  - senão, se `dentro` e `l == "===="`: `viu_igual = True`;
  - senão, se `dentro` e `l == ">>>>"`: `viu_setas = True`;
  - senão, se `l == "=== fim ==="`: se `dentro and viu_igual and not viu_setas`, ponha `">>>>"` em `saida`;
    depois `dentro = False`;
  - em TODOS os casos, no fim, ponha `l` em `saida`.
- Devolva `"\n".join(saida)` (o `"\n"` do fim se mantém sozinho por causa do `split`).

### Teste
`tests/test_sdlc_fechar.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from gateway import sdlc_fechar as t

M = "=" * 3


def test_fecha_editar_sem_setas():
    r = f"{M} EDITAR a.py {M}\n<<<<\nX\n====\nY\n{M} fim {M}\n"
    assert t.fechar(r) == f"{M} EDITAR a.py {M}\n<<<<\nX\n====\nY\n>>>>\n{M} fim {M}\n"


def test_bloco_certo_e_arquivo_inteiro_ficam_iguais():
    r = f"{M} EDITAR a.py {M}\n<<<<\nX\n====\nY\n>>>>\n{M} fim {M}\n{M} b.py {M}\n====\n{M} fim {M}"
    assert t.fechar(r) == r
```

---

## Parte 71 — liga o `fechar` no leitor de respostas (cola, copiada)

Vem depois da Parte 70. A resposta é EXATAMENTE estes 2 blocos (copie letra por letra):
```
=== EDITAR gateway/sdlc_laco.py ===
<<<<
from . import sdlc_tolerante, sdlc_trecho, sdlc_marcas
====
from . import sdlc_tolerante, sdlc_trecho, sdlc_marcas, sdlc_fechar
>>>>
=== fim ===
=== EDITAR gateway/sdlc_laco.py ===
<<<<
    resposta = sdlc_trecho.consertar(sdlc_marcas.limpar(sdlc_tolerante.normalizar(resposta)))
====
    resposta = sdlc_fechar.fechar(sdlc_trecho.consertar(sdlc_marcas.limpar(sdlc_tolerante.normalizar(resposta))))
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_fechar_liga.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from gateway.sdlc_laco import _blocos

M = "=" * 3


def test_blocos_fecha_editar_sem_setas():
    r = f"{M} EDITAR p.html {M}\n<<<<\n<b>x</b>\n====\n<b>y</b>\n{M} fim {M}\n"
    assert _blocos(r, {"p.html": "a\n<b>x</b>\n"})["p.html"] == "a\n<b>y</b>\n"
```

---

## Parte 72 — âncora descartável para o cenário (`static/esteira.js`, cola copiada)

Lição (10/12, Parte 51): pedir "repita a âncora no lado ====" falha: o modelo some com a linha do export. Agora
a ferramenta põe uma linha-marca que o modelo SUBSTITUI (não precisa repetir nada). A resposta é EXATAMENTE este
bloco (copie letra por letra):
```
=== EDITAR gateway/static/esteira.js ===
<<<<
  window.EsteiraAoVivo = { mount, desenhar, posicao, mesa, ETAPAS, ESTILOS };
====
  window.EsteiraAoVivo = { mount, desenhar, posicao, mesa, ETAPAS, ESTILOS };
  // CENARIO: as funcoes da Parte 51 entram aqui, no lugar desta linha
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_cenario_marca.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "gateway/static/esteira.js"


def test_marca_depois_do_export():
    t = JS.read_text()
    assert "window.EsteiraAoVivo = { mount, desenhar, posicao, mesa, ETAPAS, ESTILOS };\n  // CENARIO:" in t
```

---

## Parte 73 — âncora descartável para a função do cenário (`static/esteira.js`, cola copiada)

Vem antes da Parte 52. A resposta é EXATAMENTE este bloco (copie letra por letra):
```
=== EDITAR gateway/static/esteira.js ===
<<<<
  Object.assign(window.EsteiraAoVivo, { clima, humor, ritmo });
====
  Object.assign(window.EsteiraAoVivo, { clima, humor, ritmo });
  // CENARIO2: a funcao cenario da Parte 52 entra aqui, no lugar desta linha
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_cenario_marca2.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "gateway/static/esteira.js"


def test_marca_do_cenario2():
    assert "{ clima, humor, ritmo });\n  // CENARIO2:" in JS.read_text()
```

---

## Parte 74 — liga o cenário no desenho e na velocidade do trem (cola, copiada)

Vem depois da Parte 52. A resposta é EXATAMENTE estes 2 blocos (copie letra por letra):
```
=== EDITAR gateway/static/esteira.js ===
<<<<
    return { fundo, trem, mover };
====
    return cenario(estilo, dados, { fundo, trem, mover });
>>>>
=== fim ===
=== EDITAR gateway/static/esteira.js ===
<<<<
        const t = q(".est-trem"); t.innerHTML = r.trem; t.style.transform = r.mover;
====
        const t = q(".est-trem"); t.innerHTML = r.trem; t.style.transform = r.mover; t.style.transitionDuration = r.duracao + "s";
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_cenario_desenho.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
import json, shutil, subprocess
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "gateway/static/esteira.js"
NODE = shutil.which("node")


def _node(codigo):
    prog = "global.window={};require(%s);const E=window.EsteiraAoVivo;%s" % (json.dumps(str(JS)), codigo)
    r = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=20)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


A = 'const a={etapa:"coder",volta:1,alvo:"KAN-1",modelo:"qwen2.5-coder:7b"};'
D = ('const d=(nota,v1,cm,fm,fc)=>({passos:[],metricas:{falhas_modelo:fm,falhas_claude:fc,nota:{valor:nota,itens:['
     '{nome:"primeira_volta",valor:v1},{nome:"codigo_do_modelo",valor:cm}]}}});')


def test_ceu_em_todos_os_estilos():
    r = _node(A + D + 'console.log(JSON.stringify(E.ESTILOS.map(s=>E.desenhar(s[0],a,true,d(9,100,100,0,0)))))')
    for x in r:
        assert "est-clima" in x["fundo"] and "☀️" in x["fundo"]
    r = _node(A + 'console.log(JSON.stringify(E.desenhar("metro",a,true,{passos:[]})))')
    assert "🌫️" in r["fundo"]


def test_metro_velocidade_e_a_primeira_volta():
    r = _node(A + D + 'console.log(JSON.stringify([E.desenhar("metro",a,true,d(9,100,100,0,0)),'
              'E.desenhar("metro",a,true,d(3,0,0,0,0)),E.desenhar("metro",a,true,{passos:[]})]))')
    assert [x["duracao"] for x in r] == [1, 5, 3]


def test_escritorio_humor_e_salario():
    r = _node(A + D + 'console.log(JSON.stringify([E.desenhar("escritorio",a,true,d(9,100,100,0,0)),'
              'E.desenhar("escritorio",a,true,d(3,10,40,0,0))]))')
    assert r[0]["fundo"].count("est-humor") == 4 and "😄" in r[0]["fundo"] and r[0]["fundo"].count("💰") == 5
    assert "😟" in r[1]["fundo"] and r[1]["fundo"].count("💰") == 2


def test_fabrica_pilha_de_sucata():
    r = _node(A + D + 'console.log(JSON.stringify([E.desenhar("fabrica",a,true,d(5,50,50,2,1)),'
              'E.desenhar("fabrica",a,true,d(5,50,50,9,9)),E.desenhar("fabrica",a,true,d(9,100,100,0,0))]))')
    assert [x["fundo"].count("🗑️") for x in r] == [3, 5, 0]


def test_mount_aplica_a_velocidade():
    t = JS.read_text()
    assert "transitionDuration" in t and "r.duracao" in t
```

---

## Parte 75 — âncora descartável para os cartões de perfil (`panel.html`, cola copiada)

Vem antes da Parte 48. A resposta é EXATAMENTE este bloco (copie letra por letra):
```
=== EDITAR gateway/panel.html ===
<<<<
 <div class="card"><h3>Partes entregues por modelo</h3><table><tr><th>Modelo</th><th>Entregas</th></tr>${Object.entries(m.partes_por_modelo||{}).map(([k,n])=>`<tr><td>${esc(k)}</td><td>${n}</td></tr>`).join("")||'<tr><td colspan="2" class="muted">nada ainda</td></tr>'}</table></div></div>`},
====
<!-- PERFIS: os cartoes da Parte 48 entram aqui, no lugar desta linha -->
 <div class="card"><h3>Partes entregues por modelo</h3><table><tr><th>Modelo</th><th>Entregas</th></tr>${Object.entries(m.partes_por_modelo||{}).map(([k,n])=>`<tr><td>${esc(k)}</td><td>${n}</td></tr>`).join("")||'<tr><td colspan="2" class="muted">nada ainda</td></tr>'}</table></div></div>`},
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_perfil_marca.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from pathlib import Path

P = Path(__file__).resolve().parent.parent / "gateway/panel.html"


def test_marca_dos_perfis():
    t = P.read_text()
    assert "<!-- PERFIS:" in t and t.index("<!-- PERFIS:") < t.index("Partes entregues por modelo")
```

---

## Parte 76 — âncora descartável para o cartão da nota (`panel.html`, cola copiada)

Vem antes da Parte 50. A resposta é EXATAMENTE este bloco (copie letra por letra):
```
=== EDITAR gateway/panel.html ===
<<<<
 <div class="card"><h3>Partes entregues por modelo</h3><table><tr><th>Modelo</th><th>Entregas</th></tr>${Object.entries(m.partes_por_modelo||{}).map(([k,n])=>`<tr><td>${esc(k)}</td><td>${n}</td></tr>`).join("")||'<tr><td colspan="2" class="muted">nada ainda</td></tr>'}</table></div></div>`},
====
<!-- NOTA: o cartao da Parte 50 entra aqui, no lugar desta linha -->
 <div class="card"><h3>Partes entregues por modelo</h3><table><tr><th>Modelo</th><th>Entregas</th></tr>${Object.entries(m.partes_por_modelo||{}).map(([k,n])=>`<tr><td>${esc(k)}</td><td>${n}</td></tr>`).join("")||'<tr><td colspan="2" class="muted">nada ainda</td></tr>'}</table></div></div>`},
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_nota_marca.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from pathlib import Path

P = Path(__file__).resolve().parent.parent / "gateway/panel.html"


def test_marca_da_nota():
    t = P.read_text()
    assert "<!-- NOTA:" in t and t.index("<!-- NOTA:") < t.index("Partes entregues por modelo")
```

---

## Parte 77 — a skill do coder (`gateway/sdlc_skill.py`, novo)

Felipe (10/12): "cria uma skill para o modelo entender o que você escreve no Jira, padroniza". A skill é o texto
`docs/sdlc/SKILL_CODER.md` (como ler cada seção do card e como responder). Ensaio: com ela, o 1.5b, o 3b e o 7b
passaram as duas tarefas do `esteira-demo` de primeira. **Sem código pronto.** A resposta é o **arquivo novo
inteiro** `gateway/sdlc_skill.py` (formato `=== gateway/sdlc_skill.py ===` … `=== fim ===`), com `from pathlib import
Path`, a constante `ARQUIVO = Path(__file__).resolve().parent.parent / "docs" / "sdlc" / "SKILL_CODER.md"` e a função
`texto(caminho=None)`:
- `caminho` padrão é `ARQUIVO` (`caminho = caminho or ARQUIVO`);
- se o arquivo não existe, devolve `""`;
- senão devolve o conteúdo (`Path(caminho).read_text()`), sem mudar nada.

### Teste
`tests/test_sdlc_skill.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from pathlib import Path

from gateway import sdlc_skill


def test_le_a_skill_do_coder():
    t = sdlc_skill.texto()
    assert t.startswith("# COMO VOCÊ TRABALHA NA ESTEIRA") and "=== fim ===" in t


def test_sem_arquivo_devolve_vazio(tmp_path):
    assert sdlc_skill.texto(tmp_path / "nada.md") == ""
    (tmp_path / "s.md").write_text("oi\n")
    assert sdlc_skill.texto(tmp_path / "s.md") == "oi\n"
```

---

## Parte 78 — todo card vai para o coder com a skill na frente (cola, copiada)

Vem depois da Parte 77. A resposta é EXATAMENTE estes 2 blocos (copie letra por letra):
```
=== EDITAR gateway/sdlc_laco.py ===
<<<<
from . import sdlc_tolerante, sdlc_trecho, sdlc_marcas, sdlc_fechar
====
from . import sdlc_tolerante, sdlc_trecho, sdlc_marcas, sdlc_fechar, sdlc_skill
>>>>
=== fim ===
=== EDITAR gateway/sdlc_laco.py ===
<<<<
    prompt = f"Spec:\n{spec}\n\n"
====
    prompt = sdlc_skill.texto() + "\n\n# CARD\n" + f"Spec:\n{spec}\n\n"
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_skill_liga.py` (vem pronto da spec; o coder NÃO escreve este arquivo):
```python
from gateway.sdlc_laco import _prompt_coder


def test_prompt_do_coder_comeca_pela_skill():
    p = _prompt_coder("**O QUE:** x", {"a.py": ""}, "")
    assert p.startswith("# COMO VOCÊ TRABALHA NA ESTEIRA") and "# CARD" in p
    assert p.index("# CARD") < p.index("**O QUE:** x")
```

## Parte 79 — arquivo grande não pode ser reescrito (`gateway/sdlc_grande.py`, novo)

Por quê (10/12/2026): no card que trocava 2 linhas do `panel.html` (46 mil caracteres), o 7b e o 14b mandaram o
arquivo inteiro só com as 2 linhas. A leitura aceitou e o painel virou 2 linhas; só o teste segurou. Agora a esteira
recusa: arquivo grande (mais de 300 linhas) que encolhe para menos da metade é erro, e a volta seguinte recebe o motivo.

**Nível:** junior
**Arquivos:** gateway/sdlc_grande.py (novo)
**Aceite:** `.venv/bin/python -m pytest -q tests/test_sdlc_grande.py`

**O QUE:** uma função que confere os arquivos lidos da resposta antes de serem escritos.
**ASSINATURA:** `def conferir(achados, atuais)` → devolve o próprio `achados` (dict caminho → conteúdo) ou levanta `SdlcErro`.
**EXEMPLOS:**
- `conferir({"a.py": "y\n"}, {"a.py": "x\n"})` → `{"a.py": "y\n"}`
- `conferir({"n.py": "x\n"}, {})` → `{"n.py": "x\n"}` (arquivo novo)
- atual com 400 linhas e novo com 1 linha → `SdlcErro("arquivo grande g.html: responda com EDITAR (o trecho antigo exato), não reescreva o arquivo inteiro")`
- atual com 400 linhas e novo com 200 linhas → passa (metade exata passa); com 199 → erro
- atual com 300 linhas e novo com 1 → passa (300 ainda não é grande)
**CASOS-LIMITE:** caminho que não está em `atuais`, ou está com `""`, passa sempre.
**PASSOS:**
1. `from .sdlc import SdlcErro`
2. Para cada `caminho, novo` em `achados.items()`: `antes = (atuais.get(caminho) or "").count("\n")`; se `antes > 300` e
   `novo.count("\n") < antes // 2`, levante
   `SdlcErro(f"arquivo grande {caminho}: responda com EDITAR (o trecho antigo exato), não reescreva o arquivo inteiro")`.
3. Devolva `achados`.
**NÃO FAÇA:** não importe `sdlc_laco` (ele é que vai importar este arquivo).

### Teste
`tests/test_sdlc_grande.py` (vem pronto; o coder NÃO escreve este arquivo).

## Parte 80 — a leitura da resposta passa pela conferência (cola, copiada)

Vem depois da Parte 79. A resposta é EXATAMENTE estes 3 blocos (copie letra por letra):
```
=== EDITAR gateway/sdlc_laco.py ===
<<<<
from . import sdlc_tolerante, sdlc_trecho, sdlc_marcas, sdlc_fechar, sdlc_skill
====
from . import sdlc_tolerante, sdlc_trecho, sdlc_marcas, sdlc_fechar, sdlc_skill, sdlc_grande
>>>>
=== fim ===
=== EDITAR gateway/sdlc_laco.py ===
<<<<
    if achados:
        return achados
====
    if achados:
        return sdlc_grande.conferir(achados, atuais)
>>>>
=== fim ===
=== EDITAR gateway/sdlc_laco.py ===
<<<<
    return achados

def _reprovacao_valida(spec, resposta):
====
    return sdlc_grande.conferir(achados, atuais)

def _reprovacao_valida(spec, resposta):
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_grande_liga.py` (vem pronto; o coder NÃO escreve este arquivo).

## Parte 81 — o NÃO FAÇA do card vira lista de conferência (`gateway/sdlc_nao_faca.py`, novo)

> **NÃO APLICADA (medido 10/12/2026):** replay do KAN-1514 no 14b com a lista: 0/3 acharam o erro (respondeu APROVADO);
> pedindo SIM/NÃO por item: 1/3. O tech lead (modelo) não é portão confiável para o NÃO FAÇA. Vale a regra da skill
> spec-sdlc: NÃO FAÇA que dá para testar vai no Aceite. Partes 81 e 82 ficam só como registro.

Por quê (10/12/2026): no KAN-1514 o card dizia "a função nova vai no fim do arquivo"; o 7b pôs no começo e o tech lead
aprovou sem comentar. O tech lead recebe a spec inteira e não confere o NÃO FAÇA item por item. Agora ele recebe os
itens separados, como lista.

**Nível:** junior
**Arquivos:** gateway/sdlc_nao_faca.py (novo)
**Aceite:** `.venv/bin/python -m pytest -q tests/test_sdlc_nao_faca.py`

**O QUE:** tira do texto do card os itens do NÃO FAÇA e monta a lista de conferência do tech lead.
**ASSINATURA:**
- `def itens(spec)` → lista de textos
- `def checklist(spec)` → texto (vazio se não há itens)
**EXEMPLOS:**
- `itens("**NÃO FAÇA:** não mexa em `soma` nem em `dobro`; a função nova vai no fim do arquivo.\n")` →
  `["não mexa em `soma` nem em `dobro`", "a função nova vai no fim do arquivo."]`
- `itens("**NÃO FAÇA:**\n- nada de import\n- sem print\n\n**Aceite:** ok\n")` → `["nada de import", "sem print"]`
- `itens("**O QUE:** x\n")` → `[]`; `checklist("**O QUE:** x\n")` → `""`
- `checklist(...)` com itens → `"CONFIRA, UM POR UM, O NÃO FAÇA DO CARD (se algum foi desobedecido, responda com EDITAR que arruma):\n- item 1\n- item 2\n\n"`
**CASOS-LIMITE:**
- Vários `**NÃO FAÇA:**` no texto: junte os itens de todos, na ordem.
- Item vazio (depois de `strip()`) é ignorado.
**PASSOS:**
1. `linhas = spec.splitlines()`; `saida = []`; percorra com o índice `i`.
2. Se `linhas[i].strip().startswith("**NÃO FAÇA:**")`: `resto = linhas[i].strip()[len("**NÃO FAÇA:**"):].strip()`.
   - Se `resto` não é vazio: `saida += [p.strip() for p in resto.split(";") if p.strip()]`.
   - Se é vazio: para as linhas seguintes `j = i + 1, i + 2, …` enquanto `linhas[j].strip().startswith("- ")`,
     acrescente `linhas[j].strip()[2:].strip()`.
3. `itens` devolve `saida`.
4. `checklist`: `lista = itens(spec)`; se vazia devolva `""`; senão
   `"CONFIRA, UM POR UM, O NÃO FAÇA DO CARD (se algum foi desobedecido, responda com EDITAR que arruma):\n" + "".join(f"- {x}\n" for x in lista) + "\n"`.
**NÃO FAÇA:** nenhum import.

### Teste
`tests/test_sdlc_nao_faca.py` (vem pronto; o coder NÃO escreve este arquivo).

## Parte 82 — o tech lead recebe a lista (cola, copiada)

Vem depois da Parte 81. A resposta é EXATAMENTE estes 2 blocos (copie letra por letra):
```
=== EDITAR gateway/sdlc_laco.py ===
<<<<
from . import sdlc_tolerante, sdlc_trecho, sdlc_marcas, sdlc_fechar, sdlc_skill, sdlc_grande
====
from . import sdlc_tolerante, sdlc_trecho, sdlc_marcas, sdlc_fechar, sdlc_skill, sdlc_grande, sdlc_nao_faca
>>>>
=== fim ===
=== EDITAR gateway/sdlc_laco.py ===
<<<<
    prompt += f"Diff:\n{d}\n\n"
====
    prompt += f"Diff:\n{d}\n\n"
    prompt += sdlc_nao_faca.checklist(spec)
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_nao_faca_liga.py` (vem pronto; o coder NÃO escreve este arquivo).

## Parte 83 — o diff não leva `__pycache__` (cola, copiada)

Por quê (10/12/2026): o commit do KAN-1514 no esteira-demo levou `__pycache__/calc.cpython-314.pyc`, criado quando o
aceite roda o Python. `diff()` faz `git add -A` e pega tudo. Agora pega tudo menos `__pycache__` e `.pyc`.

A resposta é EXATAMENTE este bloco (copie letra por letra):
```
=== EDITAR gateway/sdlc.py ===
<<<<
def diff(worktree):
    subprocess.run(["git", "add", "-A"], cwd=worktree, check=True)
====
def diff(worktree):
    subprocess.run(["git", "add", "-A", "--", ".", ":(exclude,glob)**/__pycache__/**", ":(exclude,glob)**/*.pyc"], cwd=worktree, check=True)
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_diff_lixo.py` (vem pronto; o coder NÃO escreve este arquivo).

## Parte 84 — caixa de specs: o Gateway transforma spec em cards sozinho (`gateway/sdlc_caixa.py`, novo)

Por quê (10/12/2026, meta do Felipe: "esteira 100% agêntica; só a criação de spec e delegando para a LLM local codar,
usando a fila de IA"): hoje quebrar a spec em cards é um comando à mão (`python -m gateway.sdlc_quebrar`). Agora o
Claude só salva a spec em `<pasta da app>/docs/specs/esteira/<nome>.md`; a cada rodada o worker acha as specs novas,
quebra em cards (o gestor local confere o nível) e cria no Jira. O resto (coder, testes, tech lead, merge) já é sozinho.

**Nível:** pleno
**Arquivos:** gateway/sdlc_caixa.py (novo)
**Aceite:** `.venv/bin/python -m pytest -q tests/test_sdlc_caixa.py tests/test_sdlc_caixa_passar.py`

**O QUE:** acha as specs novas na caixa de cada app e manda criar os cards; lembra o que já fez no banco.
**ASSINATURA:**
- `def pendentes(apps, feitas)` → lista de `{"app", "epico", "caminho", "assinatura"}`
- `def rodar(apps, feitas, criar)` → `(feitas_novas, resultados)`
- `def passar(jira, apps=None, criar=None)` → `resultados`
**EXEMPLOS:**
- app `{"name": "app1", "manifest": {"jira_epic": "KAN-9", "sdlc": {"pasta": P}}}` com `P/docs/specs/esteira/a.md`
  (texto `"A"`) e `b.md` → `pendentes([app], [])` devolve a.md e depois b.md, cada um com
  `assinatura = "app1:a.md:" + hashlib.sha1(<bytes do arquivo>).hexdigest()[:12]`
- `rodar([app], ["velha"], criar)` em que `criar("app1", "KAN-9", <caminho de a.md>)` devolve `[{"key": "KAN-100"}]` e o
  de b.md levanta `RuntimeError("jira caiu")` → `(["velha", <assinatura de a.md>], [{"app": "app1", "spec": "a.md", "cards": ["KAN-100"], "erro": ""}, {"app": "app1", "spec": "b.md", "cards": [], "erro": "jira caiu"}])`
- nada pendente → `rodar(...)` devolve `(feitas, [])` sem chamar `criar`
**CASOS-LIMITE:**
- App sem `sdlc` no manifesto, sem `jira_epic` (ou vazio) ou sem a pasta `docs/specs/esteira` → ignorada.
- Só arquivos `*.md`, em ordem alfabética do nome.
- Assinatura já em `feitas` → não é pendente. Se o texto da spec muda, a assinatura muda e ela volta a ser pendente.
- `criar` deu erro → a spec NÃO entra em `feitas` (tenta de novo na próxima rodada) e o resultado leva o erro em texto.
**PASSOS:**
1. Imports: `import hashlib, os` e `from pathlib import Path`. Nada do Gateway no topo (evita import circular).
2. `pendentes`: para cada `a` em `apps`: `m = a.get("manifest") or {}`; `s = m.get("sdlc") or {}`; `epico = m.get("jira_epic") or ""`;
   se não há `s.get("pasta")` ou `epico` está vazio, pule. `caixa = Path(os.path.expanduser(s["pasta"])) / "docs" / "specs" / "esteira"`;
   se `caixa` não é pasta, pule. Para cada `c` em `sorted(caixa.glob("*.md"))`:
   `ass = f"{a['name']}:{c.name}:" + hashlib.sha1(c.read_bytes()).hexdigest()[:12]`; se `ass` não está em `feitas`,
   acrescente `{"app": a["name"], "epico": epico, "caminho": str(c), "assinatura": ass}`.
3. `rodar`: `novas = list(feitas)`, `res = []`; para cada `p` em `pendentes(apps, feitas)`: tente
   `cards = criar(p["app"], p["epico"], p["caminho"])`, acrescente `p["assinatura"]` em `novas` e
   `{"app": p["app"], "spec": Path(p["caminho"]).name, "cards": [c["key"] for c in cards], "erro": ""}` em `res`;
   se der `Exception as e`, acrescente `{"app": ..., "spec": ..., "cards": [], "erro": str(e)}`. Devolva `(novas, res)`.
4. `passar`: dentro da função, `from . import db, registry, sdlc_quebrar, sdlc_parte`. Se `apps is None`:
   `apps = registry.all_apps()`. Se `criar is None`:
   `criar = lambda app, epico, caminho: sdlc_quebrar.criar_cards(app, epico, caminho, jira, sdlc_parte.pedir)`.
   `feitas = db.kv_get("sdlc_specs_feitas") or []`; `novas, res = rodar(apps, feitas, criar)`;
   `db.kv_set("sdlc_specs_feitas", novas)`; se `res`, `db.kv_set("sdlc_caixa_ultima", res)`. Devolva `res`.
**NÃO FAÇA:** não apague nem mova o arquivo da spec; não chame o Jira nem modelo direto (só pelo `criar`).

### Teste
`tests/test_sdlc_caixa.py` e `tests/test_sdlc_caixa_passar.py` (vêm prontos; o coder NÃO escreve estes arquivos).

## Parte 85 — o worker passa pela caixa a cada rodada (cola, copiada)

Vem depois da Parte 84. A resposta é EXATAMENTE estes 2 blocos (copie letra por letra):
```
=== EDITAR gateway/sdlc_agente.py ===
<<<<
from . import db, audit, registry, sdlc, sdlc_laco, sdlc_parte, sdlc_agora
====
from . import db, audit, registry, sdlc, sdlc_laco, sdlc_parte, sdlc_agora, sdlc_caixa
>>>>
=== fim ===
=== EDITAR gateway/sdlc_agente.py ===
<<<<
                j = _jira()
                r = _rodada(j)
====
                j = _jira()
                sdlc_caixa.passar(j)
                r = _rodada(j)
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_caixa_liga.py` (vem pronto; o coder NÃO escreve este arquivo).

## Parte 86 — ler a descrição ADF de verdade do Jira (`gateway/sdlc.py`, `adf_to_text`)

Por quê (10/12/2026): `adf_to_text` trata cada parágrafo como lista; com o ADF real do Jira (parágrafo é um objeto)
quebra com "string indices must be integers" (erro da rodada das 18:08). Sem isso o worker não lê card pela API REST.

**Nível:** pleno
**Arquivos:** gateway/sdlc.py
**Aceite:** `.venv/bin/python -m pytest -q tests/test_sdlc_adf.py tests/test_sdlc_cards.py tests/test_sdlc_niveis.py tests/test_sdlc_quebrar.py tests/test_sdlc_spec_card.py`

**O QUE:** reescrever só a função `adf_to_text` (o resto do arquivo fica igual), de forma recursiva.
**ASSINATURA:** `def adf_to_text(adf)` → texto
**EXEMPLOS:**
- `{"type": "doc", "content": [<parágrafo "**Spec:** card">, <parágrafo com os textos "**Aceite:** " e "python3 x.py">]}` → `"**Spec:** card\n**Aceite:** python3 x.py"`
- parágrafo com `texto "a"`, `{"type": "hardBreak"}`, `texto "b"` → `"a\nb"`
- `{"content": [[texto "a", texto "b"], [texto "c"]]}` (formato antigo) → `"a\nb\nc"`
- `"**Spec:** card"` → ele mesmo; `None` → `""`
**CASOS-LIMITE:** nó sem `content` (ex.: `{"type": "rule"}`) → `""`.
**PASSOS:** (responda com EDITAR; o trecho antigo é exatamente este)
```
def adf_to_text(adf):
    def _junte_textos(nodos):
        return "\n".join(node["text"] for node in nodos if node["type"] == "text")
    if isinstance(adf, dict):
        return adf_to_text(adf["content"])
    elif isinstance(adf, list):
        return "\n".join(_junte_textos(nodo) for nodo in adf)
    return adf
```
e o novo segue estas regras, nesta ordem:
1. `adf is None` → `""`. `isinstance(adf, str)` → `adf`.
2. lista → `"\n".join(adf_to_text(x) for x in adf)`.
3. dicionário: `tipo = adf.get("type")`. `tipo == "text"` → `adf.get("text", "")`. `tipo == "hardBreak"` → `"\n"`.
   `filhos = adf.get("content") or []`. Se `tipo in ("paragraph", "heading", "codeBlock")` →
   `"".join(adf_to_text(x) for x in filhos)`; senão → `"\n".join(adf_to_text(x) for x in filhos)`.
4. qualquer outra coisa → `str(adf)`.
**NÃO FAÇA:** não mexa em outra função do arquivo; nada de import novo.

### Teste
`tests/test_sdlc_adf.py` (vem pronto; o coder NÃO escreve este arquivo).

## Parte 87 — criar card pela API REST do Jira (`gateway/sdlc_agente.py`, classe `Jira`)

Por quê (10/12/2026, meta "esteira 100% agêntica"): com o token do Jira no `.env` o worker fala com o Jira direto, sem
o Claude no meio (hoje só a versão pelo Claude, `JiraMcp`, sabe criar card; sem ela a caixa de specs não cria cards).

**Nível:** pleno
**Arquivos:** gateway/sdlc_agente.py
**Aceite:** `.venv/bin/python -m pytest -q tests/test_sdlc_jira_criar.py tests/test_sdlc_agente.py tests/test_sdlc_adf.py`

**O QUE:** acrescentar o método `criar` na classe `Jira`, logo depois de `tirar_label`.
**ASSINATURA:** `def criar(self, epico, titulo, descricao, labels)` → a key do card criado (texto)
**EXEMPLOS:** `criar("KAN-9", "[app1] T1", "linha1\n\nlinha2", ["sdlc", "app1", "pronto-para-ia"])` faz UM
`self._req("POST", "/rest/api/3/issue", corpo)` e devolve o `"key"` da resposta, com
`corpo = {"fields": {"project": {"key": "KAN"}, "issuetype": {"name": "Tarefa"}, "parent": {"key": "KAN-9"}, "summary": "[app1] T1", "labels": ["sdlc", "app1", "pronto-para-ia"], "description": {"type": "doc", "version": 1, "content": [<parágrafo "linha1">, <parágrafo "linha2">]}}}`
onde `<parágrafo "x">` é `{"type": "paragraph", "content": [{"type": "text", "text": "x"}]}`.
**CASOS-LIMITE:** linha vazia (ou só espaços) da descrição não vira parágrafo.
**PASSOS:** a resposta é EXATAMENTE este bloco (copie letra por letra; ele põe `criar` antes de `_sdlc_cfg` e não toca
em `tirar_label`, que tem que continuar existindo):
```
=== EDITAR gateway/sdlc_agente.py ===
<<<<
def _sdlc_cfg(app):
====
def _criar_card(self, epico, titulo, descricao, labels):
    paragrafos = [{"type": "paragraph", "content": [{"type": "text", "text": linha}]}
                  for linha in descricao.split("\n") if linha.strip()]
    corpo = {"fields": {"project": {"key": "KAN"}, "issuetype": {"name": "Tarefa"}, "parent": {"key": epico},
                        "summary": titulo, "labels": list(labels),
                        "description": {"type": "doc", "version": 1, "content": paragrafos}}}
    return self._req("POST", "/rest/api/3/issue", corpo)["key"]


Jira.criar = _criar_card


def _sdlc_cfg(app):
>>>>
=== fim ===
```
**NÃO FAÇA:** não mexa em outros métodos; não leia nem imprima token; nada de import novo.

### Teste
`tests/test_sdlc_jira_criar.py` (vem pronto; o coder NÃO escreve este arquivo).

## Parte 88 — o worker da esteira liga uma vez só (cola, copiada)

Por quê (11/12/2026): o FastAPI 0.165 roda o `startup` de um router incluído no app DUAS vezes (medido: 2 chamadas),
então `start_worker` ligava 2 laços: cada spec da caixa virava cards em dobro (KAN-1604/1605, KAN-1606/1607), cada
card era feito duas vezes e o segundo merge falhava (não era fast-forward). Agora a segunda chamada devolve o mesmo fio.

**Nível:** junior
**Arquivos:** gateway/sdlc_agente.py
**Aceite:** `.venv/bin/python -m pytest -q tests/test_sdlc_worker_unico.py tests/test_sdlc_agente.py tests/test_sdlc_caixa_liga.py`

A resposta é EXATAMENTE estes 2 blocos (copie letra por letra):
```
=== EDITAR gateway/sdlc_agente.py ===
<<<<
def start_worker():
    if os.environ.get("GATEWAY_SDLC", "1") == "0":
        return None
====
_worker = None


def start_worker():
    global _worker
    if os.environ.get("GATEWAY_SDLC", "1") == "0":
        return None
    if _worker is not None and _worker.is_alive():
        return _worker
>>>>
=== fim ===
=== EDITAR gateway/sdlc_agente.py ===
<<<<
    t = threading.Thread(target=laco, name="sdlc-agente", daemon=True)
    t.start()
    return t
====
    _worker = threading.Thread(target=laco, name="sdlc-agente", daemon=True)
    _worker.start()
    return _worker
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_worker_unico.py` (vem pronto; o coder NÃO escreve este arquivo).

## Parte 89 — achar o campo do card com ou sem negrito (cola, copiada)

Por quê (11/12/2026): card criado pelo Claude/MCP guarda o negrito como marca do ADF, então o texto vem "Spec: card"
sem `**` e `_campo` não achava nada (KAN-1553…1583 apareciam "card incompleto"). Mesmo conserto que a spec
`gateway-esteira-revisao-2.md` (sessão do Falador) pediu no KAN-1583, que ficava pulado porque a app `gateway` não tem
bloco `sdlc`.

**Nível:** junior
**Arquivos:** gateway/sdlc.py
**Aceite:** `.venv/bin/python -m pytest -q tests/test_sdlc_campo_negrito.py tests/test_sdlc_cards.py tests/test_sdlc_jira_criar.py tests/test_sdlc_adf.py`

A resposta é EXATAMENTE este bloco (copie letra por letra):
```
=== EDITAR gateway/sdlc.py ===
<<<<
    match = re.search(rf"\*\*{nome}:\*\*\s*(.+)", descricao)
====
    match = re.search(rf"^\s*(?:\*\*)?{nome}:(?:\*\*)?[ \t]*(.+)$", descricao, re.M)
>>>>
=== fim ===
```

### Teste
`tests/test_sdlc_campo_negrito.py` (vem pronto; o coder NÃO escreve este arquivo).
