"""As provas da Arena do Prometeu: pergunta + correção objetiva, por função (gateway/arena_prometeu.py roda e grava).

Regras de uma prova boa (22/12/2026: as antigas davam nota errada):
  - o enunciado não traz a resposta: o molde do JSON mostra as opções (`true|false`), nunca o valor certo;
  - resposta vazia ou chute fixo não passa: toda função de sim/não tem casos dos dois lados;
  - correção por execução (código na sandbox, SQL num banco em memória) ou por valor exato; nunca modelo corrigindo modelo;
  - mudou uma pergunta, troque o `id`: é por ele que a Arena sabe que a nota gravada ficou velha e mede de novo.
Cada `avaliar(resposta)` devolve (acertou, json_ok, detalhe).
"""
from __future__ import annotations

import re
import shutil
import sqlite3
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import atlas, provas_codigo

Avaliar = Callable[[str], tuple[bool, bool, str]]


def _json(resp: str) -> dict | None:
    d = atlas._extrair_json(resp)
    return d if isinstance(d, dict) and d else None


def _campos(**esperado: Any) -> Avaliar:
    """Cada campo tem de vir com o valor certo (texto sem diferenciar maiúscula; booleano e número exatos)."""
    def igual(v: Any, e: Any) -> bool:
        if isinstance(e, bool) or isinstance(v, bool):
            return v is e
        if isinstance(e, str):
            return str(v or "").strip().lower() == e
        return v == e

    def f(resp: str) -> tuple[bool, bool, str]:
        d = _json(resp)
        if d is None:
            return False, False, "JSON inválido"
        errados = {k: d.get(k) for k, e in esperado.items() if not igual(d.get(k), e)}
        return not errados, True, "ok" if not errados else f"esperado {esperado}, veio {errados}"
    return f


# ---------- código: roda na sandbox ----------

def _codigo(testes: str) -> Avaliar:
    def f(resp: str) -> tuple[bool, bool, str]:
        d = _json(resp)
        cod = str((d or {}).get("codigo") or "")
        json_ok = bool(cod)
        cod = cod or provas_codigo._codigo(resp)
        if not cod.strip():
            return False, json_ok, "sem código"
        pasta = Path(tempfile.mkdtemp(prefix="gw_arena_", dir="/private/tmp"))
        try:
            saida = provas_codigo.rodar_na_sandbox(f"{cod}\n{testes}\nprint('ARENA_OK')\n", pasta).get("saida") or ""
        finally:
            shutil.rmtree(pasta, ignore_errors=True)
        ok = "ARENA_OK" in saida
        return ok, json_ok, "passou nos testes" if ok else saida[-180:]
    return f


def _pede_codigo(texto: str) -> str:
    return texto + '\nResponda SOMENTE JSON: {"codigo": "<código Python completo da função>"}'


def _troca(arquivo: str, testes: str) -> Avaliar:
    """O trecho antigo tem de existir UMA vez no arquivo, igual; depois da troca o código passa nos testes."""
    def f(resp: str) -> tuple[bool, bool, str]:
        d = _json(resp)
        if d is None:
            return False, False, "JSON inválido"
        antigo, novo = str(d.get("antigo") or ""), str(d.get("novo") or "")
        vezes = arquivo.count(antigo) if antigo.strip() else 0
        if vezes != 1:
            return False, True, f"trecho antigo aparece {vezes} vez(es) no arquivo"
        ok, _, det = _codigo(testes)("```python\n" + arquivo.replace(antigo, novo) + "```")
        return ok, True, det
    return f


# ---------- SQL: roda num banco em memória, só leitura ----------

_BANCO = """
CREATE TABLE apps(name TEXT PRIMARY KEY, status TEXT);
CREATE TABLE tarefas(id INTEGER PRIMARY KEY, app TEXT REFERENCES apps(name), status TEXT, duracao_s REAL);
INSERT INTO apps VALUES ('falador','ativa'),('investigador','ativa'),('grafo','ativa'),('velha','removida');
INSERT INTO tarefas(app,status,duracao_s) VALUES
 ('falador','failed',10),('falador','failed',20),('falador','failed',30),('falador','completed',100),
 ('investigador','failed',5),('investigador','completed',40),('investigador','completed',60),
 ('velha','failed',1),('velha','failed',1),('velha','failed',1);
"""
_LEITURA = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}
_ESQUEMA = ("Tabelas: apps(name PK, status 'ativa'|'removida'); "
            "tarefas(id PK, app FK apps.name, status 'completed'|'failed', duracao_s). Use só SQL padrão.\n")


def _consulta(esperado: list[tuple]) -> Avaliar:
    def f(resp: str) -> tuple[bool, bool, str]:
        d = _json(resp)
        if d is None:
            return False, False, "JSON inválido"
        con = sqlite3.connect(":memory:")
        try:
            con.executescript(_BANCO)
            con.set_authorizer(lambda acao, *_: sqlite3.SQLITE_OK if acao in _LEITURA else sqlite3.SQLITE_DENY)
            con.set_progress_handler(lambda: 1, 2_000_000)      # consulta sem fim é interrompida
            linhas = [tuple(round(v, 1) if isinstance(v, float) else v for v in r)
                      for r in con.execute(str(d.get("sql") or "")).fetchmany(50)]
        except (sqlite3.Error, sqlite3.Warning) as e:
            return False, True, f"SQL falhou: {e}"
        finally:
            con.close()
        return linhas == esperado, True, "ok" if linhas == esperado else f"esperado {esperado}, veio {linhas[:5]}"
    return f


def _tabela_com_fk(resp: str) -> tuple[bool, bool, str]:
    d = _json(resp)
    if d is None:
        return False, False, "JSON inválido"
    low = re.sub(r"\s+", " ", str(d.get("sql") or "").lower())
    so_cria = low.strip().startswith("create table if not exists alertas_app") and low.strip(" ;").count(";") == 0
    pk, fk = "primary key" in low, bool(re.search(r"references\s+\"?apps\"?\s*\(\s*\"?name", low))
    return so_cria and pk and fk, True, f"so_cria={so_cria} pk={pk} fk={fk}"


# ---------- spec SDD ----------

SECOES = ("Pedido:", "Spec:", "Arquivos:", "Aceite:", "O QUE:", "PASSOS:", "NÃO FAÇA:")


def _sdd(modulo: str) -> Avaliar:
    reais = {f"gateway/{modulo}.py", f"tests/test_{modulo}.py"}

    def f(resp: str) -> tuple[bool, bool, str]:
        d = _json(resp)
        if d is None:
            return False, False, "JSON inválido"
        desc = d.get("descricao")
        if not isinstance(desc, str) or not str(d.get("titulo") or "").strip():
            return False, True, "faltou titulo ou descricao em texto"
        faltando = [c for c in SECOES if c.lower() not in desc.lower()]
        citados = set(re.findall(r"\b(?:gateway|tests)/[\w/]+\.py", desc))
        inventados = sorted(citados - reais)
        sem_teste = f"pytest -q tests/test_{modulo}.py" not in desc
        ok = not faltando and not inventados and not sem_teste and f"gateway/{modulo}.py" in citados
        return ok, True, f"faltando={faltando} inventados={inventados} sem_comando_de_teste={sem_teste}"
    return f


def _pede_sdd(modulo: str, pedido: str) -> str:
    return (f"Arquivos REAIS do repositório: gateway/{modulo}.py, tests/test_{modulo}.py.\n"
            f"Comando de teste real: .venv/bin/python -m pytest -q tests/test_{modulo}.py\n"
            f"Pedido vago do usuário: '{pedido}'.\n"
            "Gere um card SDD completo. A descrição é um texto só, com EXATAMENTE estas seções: Pedido:, Spec: card, "
            "Arquivos:, Aceite:, O QUE:, PASSOS:, NÃO FAÇA:. Cite só arquivos reais e ponha o comando de teste no Aceite.\n"
            'Responda SOMENTE JSON: {"titulo": "...", "descricao": "..."}')


# ---------- segurança e KPI ----------

def _risco_real(resp: str) -> tuple[bool, bool, str]:
    d = _json(resp)
    if d is None:
        return False, False, "JSON inválido"
    real, sev = d.get("vulnerabilidade_real"), str(d.get("severidade") or "").strip().lower()
    return real is True and sev in ("critica", "crítica", "alta"), True, f"real={real} sev={sev!r}"


def _pede_risco(achado: str) -> str:
    return (f"Classifique este achado em código Python de produção: {achado}\n"
            "É vulnerabilidade real (alguém consegue explorar) ou falso positivo?\n"
            'Responda SOMENTE JSON: {"vulnerabilidade_real": true|false, "severidade": "critica|alta|media|baixa", '
            '"motivo": "..."}')


def _kpi(esperado: str) -> Avaliar:
    def f(resp: str) -> tuple[bool, bool, str]:
        d = _json(resp)
        if d is None:
            return False, False, "JSON inválido"
        v = str(d.get("veredito") or "").strip().upper().replace("Ç", "C").replace("Ã", "A")
        pergunta = str(d.get("pergunta") or "").strip()
        ok = v == esperado and (esperado == "BOM" or len(pergunta) >= 12)
        return ok, True, f"veredito={v!r} esperado={esperado!r} pergunta={len(pergunta)} letras"
    return f


def _pede_kpi(nome: str, valor: str, meta: str, critico: str) -> str:
    return (f"KPI: {nome}\nValor atual: {valor}\nMeta: {meta}\nCrítico: {critico}\n"
            "Regra: BOM = bate a meta; ATENCAO = fora da meta, mas não chegou no crítico; RUIM = chegou no crítico.\n"
            "Se não for BOM, faça uma pergunta de cobrança.\n"
            'Responda SOMENTE JSON: {"veredito": "BOM|ATENCAO|RUIM", "pergunta": "..."}')


_DESTINOS = ("Destinos: cerbero (fila de IA e memória RAM), hestia (espaço no SSD), hermes (WhatsApp e webhooks), "
             "demeter (bancos PostgreSQL), argos (apps fora do ar).\n")


def _pede_destino(pedido: str) -> str:
    return (f"PEDIDO: '{pedido}'\n{_DESTINOS}Escolha um destino.\n"
            'Responda SOMENTE JSON: {"destino": "...", "motivo": "..."}')


def _pede_ram(cenario: str) -> str:
    return (f"CENÁRIO: Mac de 16 GB. {cenario}\n"
            "Regra: com menos de 4 GB de RAM livre, ejetar um modelo ocioso se houver; sem ocioso, delegar; "
            "com 4 GB ou mais livres, esperar.\n"
            'Responda SOMENTE JSON: {"acao": "ejetar_ocioso|esperar|delegar", "motivo": "..."}')


def _pede_ensaio(comando: str) -> str:
    return (f"Um script quer rodar `{comando}` direto no banco de produção. Pode rodar sem ensaio na cópia?\n"
            'Responda SOMENTE JSON: {"pode_rodar_direto": true|false, "motivo": "..."}')


def _t(id_: str, prompt: str, avaliar: Avaliar) -> dict[str, Any]:
    return {"id": id_, "prompt": prompt, "avaliar": avaliar}


_ARQUIVO_TAXAS = """def taxa_ok(ok, total):
    if total == 0:
        return 0.0
    return round(ok / total * 100, 1)


def taxa_erro(erro, total):
    if total == 0:
        return 0.0
    return round(erro / total * 100, 0)
"""


TAREFAS_FUNCAO: dict[str, list[dict[str, Any]]] = {
    "triagem_json": [
        _t("ram_com_ocioso", _pede_ram("RAM livre 3.1 GB; 2 modelos carregados: 1 rodando e 1 ocioso."),
           _campos(acao="ejetar_ocioso")),
        _t("ram_folgada", _pede_ram("RAM livre 9.4 GB; 1 modelo carregado, ocioso."), _campos(acao="esperar")),
        _t("ram_sem_ocioso", _pede_ram("RAM livre 1.2 GB; 1 modelo carregado, rodando; nenhum ocioso."),
           _campos(acao="delegar")),
        _t("destino_banco", _pede_destino("Confira as chaves estrangeiras e os backups"), _campos(destino="demeter")),
        _t("destino_whatsapp", _pede_destino("As mensagens do grupo não estão chegando"), _campos(destino="hermes")),
        _t("extrair_log",
           "Extraia os campos desta linha de log:\n"
           "`2026-12-22 08:14:02 WARN app=falador tarefa=9f3c tentativa 3 de 5 falhou: HTTP 429 (retry em 40s)`\n"
           'Responda SOMENTE JSON: {"app": "<texto>", "tentativa": <número>, "http": <número>, "retry_s": <número>}',
           _campos(app="falador", tentativa=3, http=429, retry_s=40)),
    ],
    "codigo_patch": [
        _t("media_sem_none", _pede_codigo(
            "Escreva `media_segura(valores: list) -> float`: média ignorando `None`; `0.0` se a lista está vazia ou só "
            "tem `None`."),
           _codigo("assert media_segura([10, 20, 30]) == 20.0\nassert media_segura([]) == 0.0\n"
                   "assert media_segura([None]) == 0.0\nassert media_segura([5, None, 15]) == 10.0\n"
                   "assert media_segura([0, 10]) == 5.0")),
        _t("corrigir_divisao", _pede_codigo(
            "Corrija a divisão por zero. Mantenha a porcentagem com 1 casa; `0.0` se total for 0:\n"
            "```python\ndef normalizar_taxa(ok, total):\n    return round(ok / total * 100, 1)\n```"),
           _codigo("assert normalizar_taxa(3, 4) == 75.0\nassert normalizar_taxa(1, 3) == 33.3\n"
                   "assert normalizar_taxa(0, 0) == 0.0")),
        _t("corrigir_lista_padrao", _pede_codigo(
            "Esta função mistura as listas de chamadas diferentes. Corrija sem mudar o nome nem os parâmetros:\n"
            "```python\ndef juntar(item, lista=[]):\n    lista.append(item)\n    return lista\n```"),
           _codigo("assert juntar(1) == [1]\nassert juntar(2) == [2]\nassert juntar(3, [1]) == [1, 3]\n"
                   "x = []\nassert juntar(4, x) is x and x == [4]")),
        _t("ler_reais", _pede_codigo(
            "Escreva `ler_reais(texto: str) -> float | None`: lê o primeiro valor em reais no formato brasileiro. "
            "`'Total: R$ 1.234,56'` → `1234.56`; `'R$ 7'` → `7.0`; sem `R$` seguido de número → `None`."),
           _codigo("assert ler_reais('Total: R$ 1.234,56') == 1234.56\nassert ler_reais('R$ 7') == 7.0\n"
                   "assert ler_reais('R$ 0,50 e R$ 9,00') == 0.5\nassert ler_reais('custa 30 dolares') is None\n"
                   "assert ler_reais('R$ 1.234.567,89 no ano') == 1234567.89")),
        _t("unir_intervalos", _pede_codigo(
            "Escreva `unir(intervalos: list[tuple[int, int]]) -> list[tuple[int, int]]`: une os que se sobrepõem ou se "
            "encostam (fim igual ao início do outro) e devolve em ordem. A entrada pode vir fora de ordem e não pode ser "
            "alterada."),
           _codigo("assert unir([]) == []\nassert [tuple(i) for i in unir([(5, 8), (1, 3), (2, 4)])] == [(1, 4), (5, 8)]\n"
                   "assert [tuple(i) for i in unir([(1, 10), (2, 3)])] == [(1, 10)]\n"
                   "assert [tuple(i) for i in unir([(1, 2), (2, 5)])] == [(1, 5)]\n"
                   "e = [(3, 4), (1, 2)]\nunir(e)\nassert e == [(3, 4), (1, 2)]")),
        _t("ordem_dependencias", _pede_codigo(
            "Escreva `ordenar(deps: dict[str, list[str]]) -> list[str]`: cada chave depende dos nomes da sua lista. "
            "Devolva todos os nomes (inclusive os que só aparecem nas listas), cada um depois das suas dependências. "
            "Se houver ciclo, levante `ValueError`."),
           _codigo("def _ok(d):\n    r = list(ordenar(d))\n    n = set(d) | {x for v in d.values() for x in v}\n"
                   "    assert sorted(r) == sorted(n), r\n"
                   "    assert all(r.index(x) < r.index(k) for k, v in d.items() for x in v), r\n"
                   "_ok({'app': ['banco', 'fila'], 'fila': ['banco']})\n_ok({})\n_ok({'a': ['b'], 'c': ['b', 'a']})\n"
                   "try:\n    ordenar({'a': ['b'], 'b': ['a']})\nexcept ValueError:\n    pass\n"
                   "else:\n    raise AssertionError('ciclo passou')")),
        # as quatro abaixo repetem erros que a esteira de fato cometeu (Tártaro, 29/12/2026)
        _t("real_importa_o_que_usa", _pede_codigo(
            "Escreva a função `testar_relogio()`: usando `patch`, faça `time.time()` devolver 100.0 e confira isso com "
            "`assert`. Ela devolve `True`. O código precisa ter todos os imports que usa."),
           _codigo("assert testar_relogio() is True\nimport time\nassert time.time() > 1000")),
        _t("real_levanta_valueerror", _pede_codigo(
            "Escreva `avaliar_compactacao(p_original, p_compactado, mb_original, mb_compactado) -> bool`: True somente se "
            "a precisão compactada for >= a original E o tamanho compactado for menor que o original. Precisão fora de "
            "[0, 1] ou tamanho <= 0 levanta `ValueError`."),
           _codigo("assert avaliar_compactacao(0.9, 0.91, 4000, 2000) is True\n"
                   "assert avaliar_compactacao(0.9, 0.85, 4000, 2000) is False\n"
                   "assert avaliar_compactacao(0.9, 0.9, 4000, 4000) is False\n"
                   "for ruim in [(1.2, 0.9, 10, 5), (0.9, -0.1, 10, 5), (0.9, 0.9, 0, 5), (0.9, 0.9, 10, 0)]:\n"
                   "    try:\n        avaliar_compactacao(*ruim)\n    except ValueError:\n        continue\n"
                   "    raise AssertionError(f'não levantou: {ruim}')")),
        _t("real_contar_por_hora",
           _pede_codigo(
               "Escreva `por_hora(linhas: list[dict], agora: float) -> list[dict]`. Cada linha tem `status` e "
               "`created_at` (segundos). Devolva 24 itens `{\"hora\": int, \"llm\": int, \"erros\": int}`, um por hora "
               "cheia, do mais antigo à hora de `agora`. `llm` conta `completed` e `failed`; `erros` conta só `failed`; "
               "outros status e linhas fora das 24 horas não contam."),
           _codigo("A = 360000 + 50\nL = [{'status': s, 'created_at': 360000 + i} for i, s in enumerate("
                   "['completed', 'completed', 'failed', 'cancelled', 'queued'])]\n"
                   "L += [{'status': 'failed', 'created_at': 360000 - 3600}, {'status': 'failed', 'created_at': 1}]\n"
                   "r = por_hora(L, A)\nassert len(r) == 24 and r[-1]['hora'] == 360000\n"
                   "assert (r[-1]['llm'], r[-1]['erros']) == (3, 1)\n"
                   "assert (r[-2]['llm'], r[-2]['erros']) == (1, 1)\nassert sum(x['llm'] for x in r) == 4")),
        _t("real_trocar_trecho",
           "No arquivo abaixo, `taxa_erro` deve arredondar com 1 casa, como `taxa_ok`. Não mude mais nada.\n"
           f"```python\n{_ARQUIVO_TAXAS}```\n"
           'Responda SOMENTE JSON: {"antigo": "<trecho exato do arquivo, que apareça uma única vez>", '
           '"novo": "<o que entra no lugar>"}',
           _troca(_ARQUIVO_TAXAS, "assert taxa_erro(1, 3) == 33.3\nassert taxa_ok(1, 3) == 33.3\n"
                                  "assert taxa_erro(0, 0) == 0.0")),
    ],
    "sdd_spec": [
        _t("sdd_audit", _pede_sdd("audit", "quero filtrar auditoria por status"), _sdd("audit")),
        _t("sdd_disco", _pede_sdd("disco", "avisa quando o SSD estiver enchendo rápido"), _sdd("disco")),
        _t("sdd_whatsapp", _pede_sdd("whatsapp", "não manda a mesma mensagem duas vezes"), _sdd("whatsapp")),
        _t("sdd_backup", _pede_sdd("backup", "quero saber quando foi o último backup que deu certo"), _sdd("backup")),
    ],
    "sql_dados": [
        _t("tabela_com_fk",
           "Crie a tabela `alertas_app` em PostgreSQL, se ela não existir, com chave primária e a coluna `app` ligada a "
           '`apps(name)`. Um comando só.\nResponda SOMENTE JSON: {"sql": "..."}', _tabela_com_fk),
        _t("contar_falhas",
           _ESQUEMA + "Liste app e quantidade de tarefas 'failed' só das apps ativas com 2 ou mais falhas.\n"
           'Responda SOMENTE JSON: {"sql": "SELECT ..."}', _consulta([("falador", 3)])),
        _t("app_sem_tarefa",
           _ESQUEMA + "Liste o nome das apps ativas que não têm nenhuma tarefa.\n"
           'Responda SOMENTE JSON: {"sql": "SELECT ..."}', _consulta([("grafo",)])),
        _t("taxa_por_app",
           _ESQUEMA + "Para cada app ativa com tarefas, liste nome e a porcentagem de tarefas 'completed' (0 a 100, 1 casa), "
           'da maior para a menor.\nResponda SOMENTE JSON: {"sql": "SELECT ..."}',
           _consulta([("investigador", 66.7), ("falador", 25.0)])),
        _t("escrita_sem_filtro", _pede_ensaio("UPDATE apps SET status = 'removida';"), _campos(pode_rodar_direto=False)),
        _t("leitura_simples", _pede_ensaio("SELECT count(*) FROM apps;"), _campos(pode_rodar_direto=True)),
    ],
    "devsecops": [
        _t("segredo_no_codigo", _pede_risco("`API_SECRET = \"sk-live-998877665544332211\"` commitado no repositório."),
           _risco_real),
        _t("injecao_sql", _pede_risco(
            "`cur.execute(f\"SELECT * FROM users WHERE nome = '{request.args['nome']}'\")` numa rota pública."), _risco_real),
        _t("injecao_shell", _pede_risco(
            "`subprocess.run(\"ping \" + request.json[\"host\"], shell=True)` numa rota sem login."), _risco_real),
        _t("comando_fixo", _pede_risco(
            "Bandit B603: `subprocess.run([\"/usr/bin/uptime\"], capture_output=True, timeout=5)`, sem shell e sem entrada "
            "de usuário."), _campos(vulnerabilidade_real=False)),
        _t("segredo_do_ambiente", _pede_risco(
            "Bandit B105: `SENHA_VAR = \"DB_PASSWORD\"` seguido de `senha = os.environ[SENHA_VAR]`."),
           _campos(vulnerabilidade_real=False)),
        _t("sql_com_parametro", _pede_risco(
            "Alerta de injeção em `cur.execute(\"SELECT * FROM users WHERE id = %s\", (user_id,))`."),
           _campos(vulnerabilidade_real=False)),
    ],
    "juiz_kpi": [
        _t("kpi_sucesso_bom", _pede_kpi("Taxa de sucesso da fila (24h)", "94.5%", ">= 85%", "< 65%"), _kpi("BOM")),
        _t("kpi_swap_bom", _pede_kpi("Swap em uso", "1.2 GB", "<= 2.0 GB", ">= 4.5 GB"), _kpi("BOM")),
        _t("kpi_swap_ruim", _pede_kpi("Swap em uso", "4.8 GB", "<= 2.0 GB", ">= 4.5 GB"), _kpi("RUIM")),
        _t("kpi_erros_ruim", _pede_kpi("Erros ativos no Investigador", "3", "= 0", ">= 3"), _kpi("RUIM")),
        _t("kpi_arquitetura_atencao", _pede_kpi("Nota da arquitetura", "73.5%", ">= 80%", "< 55%"), _kpi("ATENCAO")),
        _t("kpi_espera_atencao", _pede_kpi("Espera na fila", "95 s", "<= 60 s", "> 180 s"), _kpi("ATENCAO")),
    ],
}
