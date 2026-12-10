"""CLI do Gateway:  scripts/gw <comando>

  init                     cria o .env com ADMIN_TOKEN e INTERNAL_TOKEN (não sobrescreve)
  register <manifesto>     registra/atualiza uma app (gateway.app.json) e mostra o token novo
  rotate <app>             gera token novo (o antigo para de valer)
  apps                     lista as apps
  status                   resumo (apps, fila, WhatsApp, catálogo, alertas)
  invite-info <link>       JID e nome de um grupo pelo link de convite
  admin-group [jid]        cria o grupo admin (sem jid) ou define um grupo existente
  install-launchd          instala e liga com.flose.gateway e com.flose.gateway-whatsapp
  check <app>              confere se a app nasceu certa (catálogo, fila, WhatsApp, painel, auditoria, épico, banco)
  db-create <app>          cria o banco da app no PostgreSQL (<app>_db) e mostra a URL para o .env dela
  db-auditar [banco]       agente de banco: sem chave primária, colunas sem ligação, órfãos (todos os bancos)
  db-ensaio <banco> <sql>  aplica o arquivo .sql numa CÓPIA do banco e mostra o que mudou (o banco não é tocado)
  db-diagrama <banco>      desenha o diagrama das ligações em docs/diagramas/<banco>.png
"""
from __future__ import annotations

import json
import secrets
import subprocess
import sys
from pathlib import Path

import httpx

from . import config

ROOT = config.ROOT


def _api(method: str, path: str, body=None, timeout=60):
    r = httpx.request(method, f"http://{config.HOST}:{config.PORT}{path}", json=body, timeout=timeout,
                      headers={"Authorization": f"Bearer {config.ADMIN_TOKEN}"})
    try:
        data = r.json()
    except Exception:  # noqa: BLE001
        data = {"raw": r.text}
    if r.status_code >= 400:
        print(f"erro HTTP {r.status_code}: {json.dumps(data, ensure_ascii=False)}", file=sys.stderr)
        sys.exit(1)
    return data


def cmd_init():
    env = ROOT / ".env"
    if env.exists() and "ADMIN_TOKEN=" in env.read_text() and "troque" not in env.read_text():
        print(".env já existe com tokens; nada mudou.")
        return
    text = (ROOT / ".env.example").read_text()
    text = text.replace("ADMIN_TOKEN=troque-por-um-token-forte", f"ADMIN_TOKEN=gwadm_{secrets.token_urlsafe(32)}")
    text = text.replace("INTERNAL_TOKEN=troque-tambem", f"INTERNAL_TOKEN=gwint_{secrets.token_urlsafe(32)}")
    env.write_text(text)
    env.chmod(0o600)
    print(f"criado {env} (permissão 600). O ADMIN_TOKEN abre o painel.")


def cmd_register(path: str, *rest):
    m = json.loads(Path(path).read_text())
    rotate = "--rotate" in rest
    d = _api("POST", f"/v1/apps/register{'?rotate_token=true' if rotate else ''}", m)
    print(f"✅ app '{d['app']['name']}' registrada · catálogo: {'ok' if d['catalog_synced'] else d['catalog_error']}")
    if d.get("token"):
        print(f"\nTOKEN (guarde no .env da app como GATEWAY_TOKEN; não aparece de novo):\n{d['token']}")


def cmd_rotate(name: str):
    print(_api("POST", f"/v1/apps/{name}/rotate-token")["token"])


def cmd_apps():
    for a in _api("GET", "/v1/apps")["apps"]:
        print(f"{a['name']:<16} {a['status']:<8} catálogo={'ok' if a['catalog_synced'] else 'pendente'}  "
              f"{a['manifest'].get('description', '')[:60]}")


def cmd_status():
    o = _api("GET", "/v1/overview")
    print(json.dumps({k: o[k] for k in ("ai", "whatsapp", "catalog", "admin_group", "alerts")}, indent=2,
                     ensure_ascii=False))
    for a in o["apps"]:
        print(f"  {'●' if a['running'] else '○'} {a['name']} ({a['status']})")


def cmd_invite_info(link: str):
    print(json.dumps(_api("GET", f"/v1/whatsapp/invite-info?invite={link}"), indent=2, ensure_ascii=False))


def cmd_admin_group(jid: str = ""):
    print(json.dumps(_api("POST", "/v1/whatsapp/admin-group", {"jid": jid} if jid else {}), indent=2,
                     ensure_ascii=False))


def cmd_check(name: str):
    """Checklist de uma app: sai com código 1 se algum item obrigatório falhar."""
    a = _api("GET", f"/v1/apps/{name}")
    m = a["manifest"]
    ev = _api("GET", f"/v1/audit?app_name={name}&limit=2000")["events"]
    by_mod: dict[str, int] = {}
    for e in ev:
        by_mod[e["module"]] = by_mod.get(e["module"], 0) + 1
    ai, wa = m.get("ai", {}), m.get("whatsapp", {})
    procs = a["health"]["items"]
    checks = [
        ("registrada e ativa", a["status"] == "active", a["status"]),
        ("catálogo (gw_<app> no OpenMetadata)", a["catalog_synced"], a["catalog_error"] or f"gw_{name}"),
        ("pipelines declarados", bool(m.get("catalog", {}).get("pipelines")),
         ", ".join(p["name"] for p in m.get("catalog", {}).get("pipelines", [])) or "nenhum"),
        ("processo no launchd (botão Desligar no painel)", any(p.get("label") for p in procs),
         ", ".join(f"{p.get('label') or p.get('match')}={'rodando' if p['running'] else 'parado'}" for p in procs)
         or "nenhum processo declarado"),
        ("processo rodando", any(p["running"] for p in procs), ""),
        ("IA declarada", bool(ai.get("providers")), ", ".join(ai.get("providers", [])) or "não usa IA"),
        ("IA usada pela fila (auditoria)", by_mod.get("ai", 0) > 0 or not ai.get("providers"),
         f"{by_mod.get('ai', 0)} evento(s)"),
        ("grupo do WhatsApp", bool(wa.get("group")), wa.get("group") or "sem grupo"),
        ("WhatsApp usado (auditoria)", by_mod.get("whatsapp", 0) > 0, f"{by_mod.get('whatsapp', 0)} evento(s)"),
        ("épico no Jira (jira_epic no manifesto)", bool(m.get("jira_epic")), m.get("jira_epic") or "faltando"),
        ("aparece na auditoria", len(ev) > 0, f"{len(ev)} evento(s): " + ", ".join(f"{k}={v}" for k, v in by_mod.items())),        _check_banco(m),
    ]
    ok_all = True
    for label, ok, detail in checks:
        ok_all &= bool(ok)
        print(f"{'✅' if ok else '❌'} {label}" + (f" — {detail}" if detail else ""))
    sys.exit(0 if ok_all else 1)


def _check_banco(m: dict) -> tuple:
    from . import bancos
    nome = bancos.nome_do_banco(m)
    if nome is None:
        return ("dados no PostgreSQL", True, "a app declarou que não guarda dados (database: false)")
    try:
        if not bancos.existe(nome):
            return ("dados no PostgreSQL", False, f"banco {nome} não existe: scripts/gw db-create {m['name']}")
        n = bancos.tabelas(nome)
        return ("dados no PostgreSQL", n > 0, f"{nome}: {n} tabela(s)" if n else f"{nome} sem tabelas ainda")
    except Exception as e:  # noqa: BLE001
        return ("dados no PostgreSQL", False, f"PostgreSQL indisponível: {type(e).__name__}")


def cmd_db_create(name: str):
    """Cria o banco da app no PostgreSQL. Usa o manifesto registrado (database.name) ou <app>_db."""
    from . import bancos
    try:
        m = _api("GET", f"/v1/apps/{name}")["manifest"]
    except SystemExit:
        m = {"name": name}
    nome = bancos.nome_do_banco(m) or f"{name.replace('-', '_')}_db"
    criou = bancos.criar(nome)
    print(f"{'✅ criado' if criou else 'ℹ️ já existia'}: {nome}")
    print(f"Ponha no .env da app:  DATABASE_URL={bancos.url(nome)}")


def cmd_db_auditar(banco: str = ""):
    """Agente de banco (gateway/dba.py): mostra o retrato de um banco ou de todos."""
    from . import dba
    for b in ([banco] if banco else dba.bancos()):
        a = dba.auditar(b)
        print(f"\n{b}: {a['tabelas']} tabelas, {a['ligacoes']} ligações")
        for t in a["sem_chave_primaria"]:
            print(f"  ⚠️ {t}: sem chave primária")
        for x in a["sem_ligacao"]:
            print(f"  → {x['tabela']}.{x['coluna']} aponta para {x['pai']} sem ligação ({x['orfaos']} órfãos)")


def cmd_db_ensaio(banco: str, arquivo: str):
    """Aplica o .sql numa cópia do banco e mostra o que mudou."""
    import json
    from pathlib import Path
    from . import dba
    print(json.dumps(dba.ensaiar(banco, Path(arquivo).read_text()), ensure_ascii=False, indent=2))


def cmd_db_diagrama(banco: str):
    from . import dba
    r = dba.diagrama(banco)
    print(f"{banco}: {r['tabelas']} tabelas, {r['ligacoes']} ligações → {r['png']}")


def cmd_install_launchd():
    agents = Path.home() / "Library" / "LaunchAgents"
    for name in ("com.flose.gateway", "com.flose.gateway-whatsapp"):
        src = ROOT / "launchd" / f"{name}.plist"
        dst = agents / f"{name}.plist"
        dst.write_text(src.read_text())
        subprocess.run(["launchctl", "bootout", f"gui/{__import__('os').getuid()}/{name}"], capture_output=True)
        r = subprocess.run(["launchctl", "bootstrap", f"gui/{__import__('os').getuid()}", str(dst)],
                           capture_output=True, text=True)
        print(f"{name}: {'ligado' if r.returncode == 0 else r.stderr.strip()}")


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return
    cmd, args = argv[0].replace("-", "_"), argv[1:]
    fn = globals().get(f"cmd_{cmd}")
    if not fn:
        print(__doc__)
        sys.exit(2)
    fn(*args)


if __name__ == "__main__":
    main()
