"""🚪 Jano abre os ramos: quem vai mexer em código pede aqui e recebe o ramo (da main) já numa cópia de trabalho.

python -m gateway.jano_ramo abrir atlas/<delegacao_id>    → mostra a pasta onde trabalhar
python -m gateway.jano_ramo fechar atlas/<delegacao_id>   → tira a cópia; o ramo fica
Entregar continua em `python -m gateway.jano entregar <ramo>`.
Mexer na esteira (`~/sdlc`)? Mesmos comandos com o ramo `sdlc:quem/pedido`.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from . import audit, jano

OBRA = Path.home() / ".sdlc" / "ramos"
NOME = re.compile(r"[a-z0-9]+/[A-Za-z0-9_][A-Za-z0-9_.-]*")      # quem/pedido


def _repo(ramo: str) -> tuple[Path, str, Path]:
    """(repositório, ramo sem o prefixo, pasta de trabalho)."""
    esteira, nome = ramo.startswith("sdlc:"), ramo.removeprefix("sdlc:")
    if not NOME.fullmatch(nome):
        raise ValueError(f"nome de ramo inválido: {ramo!r} (use quem/pedido, ex.: atlas/1234)")
    pasta = OBRA / (("sdlc-" if esteira else "") + nome.replace("/", "-"))
    return (jano.sdlc_prod() if esteira else jano.PROD), nome, pasta


def abrir(ramo: str) -> Path:
    """Cria o ramo a partir da main e a cópia dele. Pedir de novo devolve a mesma cópia, com o que já foi feito."""
    repo, nome, pasta = _repo(ramo)
    if pasta.is_dir():
        return pasta
    existe = jano._git(repo, "rev-parse", "--verify", "-q", f"refs/heads/{nome}").returncode == 0
    r = jano._git(repo, "worktree", "add", *([str(pasta), nome] if existe else ["-b", nome, str(pasta), "main"]))
    if r.returncode != 0:
        raise RuntimeError(f"não abri {ramo}: {r.stderr.strip()[-300:]}")
    audit.record("jano", "ramo_aberto", target=ramo, status="ok")
    return pasta


def fechar(ramo: str) -> bool:
    """Tira a cópia de trabalho. Com mudança não commitada o git recusa, e ela fica."""
    repo, _, pasta = _repo(ramo)
    return jano._git(repo, "worktree", "remove", str(pasta)).returncode == 0


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] not in ("abrir", "fechar"):
        print(__doc__)
        return 2
    if argv[0] == "abrir":
        print(abrir(argv[1]))
        return 0
    return 0 if fechar(argv[1]) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
