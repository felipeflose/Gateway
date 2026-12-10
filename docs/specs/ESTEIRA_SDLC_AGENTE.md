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
