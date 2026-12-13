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
                        '[{"key": ..., "fields": {"summary": ..., "labels": [...], "parent": {"key": ...}, "description": <descrição em ADF>}}]')
        return r if isinstance(r, list) else []

    def ler(self, key):
        return self._pedir(f'leia a issue {key} e devolva {{"key": "{key}", "fields": {{"summary": ..., "labels": [...], "parent": {{"key": ...}}, "description": <descrição>}}}}') or {}

    def atualizar_card(self, key, descricao, add_labels=()):
        extra = f" e adicione as labels {json.dumps(list(add_labels), ensure_ascii=False)}" if add_labels else ""
        self._pedir(f"atualize a descrição de {key} para exatamente (markdown): {json.dumps(descricao, ensure_ascii=False)}{extra}. Devolva {{\"ok\": true}}")

    def mover(self, key, status):
        self._pedir(f'mude o status de {key} para "{status}" (use a transição que leva a ele). Devolva {{"ok": true}}')

    def comentar(self, key, texto):
        pedacos = [texto[i:i + 4000] for i in range(0, len(texto), 4000)] or [""]
        for n, p in enumerate(pedacos, 1):
            if len(pedacos) > 1:
                p = f"({n}/{len(pedacos)})\n" + p
            self._pedir(f"comente em {key} exatamente: {json.dumps(p, ensure_ascii=False)}. Devolva {{\"ok\": true}}")

    def tirar_label(self, key, label):
        self._pedir(f'tire a label "{label}" de {key}. Devolva {{"ok": true}}')

    def criar(self, epico, titulo, descricao, labels):
        r = self._pedir(f"crie uma issue do tipo Tarefa no projeto KAN, filha do épico {epico}, com o título "
                        f"{json.dumps(titulo, ensure_ascii=False)}, as labels {json.dumps(labels)} e a descrição "
                        f"exatamente (markdown): {json.dumps(descricao, ensure_ascii=False)}. Devolva {{\"key\": \"KAN-...\"}}")
        return (r or {}).get("key")
