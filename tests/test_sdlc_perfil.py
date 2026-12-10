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
