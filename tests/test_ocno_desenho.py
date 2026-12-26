"""Caronte é agente; o vilão da queda de rede é Ocno (painel-anim/src/mito/tartaro/Moradores.tsx)."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
S = (RAIZ / "painel-anim/src/mito/tartaro/Moradores.tsx").read_text(encoding="utf-8")


import shutil
import subprocess


def test_mapa_usa_ocno():
    assert "const Ocno: React.FC<P>" in S and "rede_http: Ocno" in S
    assert "desconhecido: Nix" in S and "const Nix: React.FC<P>" in S


def test_ocno_desenha():
    nm = Path.home() / ".cache/video-design-estilos/node_modules"
    assert shutil.which("node") and (nm / ".bin/esbuild").exists()
    prog = ('import React from "react"; import { renderToStaticMarkup } from "react-dom/server"; import { Morador } from "./Moradores";'
            'for (const v of [1, 4]) { const s = renderToStaticMarkup(<svg><Morador tipo="rede_http" f={30} v={v} a={1} /></svg>);'
            'if (!s.includes("queda de rede") || !s.toLowerCase().includes("<path") || s.includes("NaN") || s.includes("undefined")) throw new Error(s); }')
    env = {"PATH": str(Path(shutil.which("node")).parent) + ":/usr/bin:/bin", "NODE_PATH": str(nm)}
    pasta = RAIZ / "painel-anim/src/mito/tartaro"
    js = subprocess.run([str(nm / ".bin/esbuild"), "--bundle", "--platform=node", "--jsx=automatic", "--loader=tsx", "--log-level=error"],
                        input=prog, cwd=pasta, env=env, capture_output=True, text=True)
    assert js.returncode == 0, js.stderr
    r = subprocess.run(["node"], input=js.stdout, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]
