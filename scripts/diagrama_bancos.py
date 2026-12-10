"""Desenha o diagrama das ligações reais de cada banco. Virou ferramenta do agente de banco (gateway/dba.py);
este script só chama ele.    .venv/bin/python scripts/diagrama_bancos.py gateway_db falador_db"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gateway import dba  # noqa: E402

for banco in sys.argv[1:] or ["gateway_db"]:
    r = dba.diagrama(banco)
    print(f"{banco}: {r['tabelas']} tabelas, {r['ligacoes']} ligações → {r['png']}")
