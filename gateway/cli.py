"""CLI do Gateway:  scripts/gw <comando>

  init                     cria o .env com ADMIN_TOKEN e INTERNAL_TOKEN (não sobrescreve)
  register <manifesto>     registra/atualiza uma app (gateway.app.json) e mostra o token novo
  rotate <app>             gera token novo (o antigo para de valer)
  apps                     lista as apps
  status                   resumo (apps, fila, WhatsApp, catálogo, alertas)
  invite-info <link>       JID e nome de um grupo pelo link de convite
  admin-group [jid]        cria o grupo admin (sem jid) ou define um grupo existente
  install-launchd          instala e liga com.flose.gateway e com.flose.gateway-whatsapp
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
