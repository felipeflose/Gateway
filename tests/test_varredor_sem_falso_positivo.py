"""O varredor de repositório acusa o que o código faz, não o que um texto cita."""
from gateway.maturidade.base import varrer_repo


def _repo(tmp_path, codigo):
    (tmp_path / "m.py").write_text(codigo, encoding="utf-8")
    return varrer_repo(tmp_path)


def test_citar_nao_e_fazer(tmp_path):
    r = _repo(tmp_path, 'RX = r"(?:ATATT3xFfGF0|sk-ant-api03-)"\n'
                        'ok = "11434/api/generate" not in txt\n'
                        'P = "rode com shell=True"   # shell=True\n')
    assert not (r["segredo_hardcoded"] or r["chama_ollama_direto"] or r["padrao_perigoso"])


def test_o_de_verdade_continua_acusando(tmp_path):
    token = "sk-ant-api03-" + "a" * 30          # montado aqui para o próprio teste não parecer segredo
    r = _repo(tmp_path, f'K = "{token}"\n'
                        'U = "http://127.0.0.1:11434/api/generate"\n'
                        'requests.post(U, json={})\n'
                        'subprocess.run(cmd, shell=True)\n')
    assert r["segredo_hardcoded"] and r["chama_ollama_direto"] and r["padrao_perigoso"]


def test_url_entregue_ao_cliente_da_fila_nao_e_chamada_direta(tmp_path):
    r = _repo(tmp_path, 'OLLAMA_URL = "http://localhost:11434/api/generate"\n'
                        'gateway_llm.post(OLLAMA_URL, json={}, timeout=1)\n'
                        'queue_agent.direct_post("http://127.0.0.1:11434/api/generate", {})\n')
    assert not r["chama_ollama_direto"]


def test_url_guardada_em_variavel_ou_importada_continua_acusando(tmp_path):
    assert _repo(tmp_path, 'U = "http://localhost:11434/api/generate"\nrequests.post(U, json={})\n')["chama_ollama_direto"]
    assert _repo(tmp_path, 'from a import OLLAMA_URL\nrequests.post(self.ollama_url, json={})\n')["chama_ollama_direto"]


def test_biblioteca_de_terceiro_dentro_da_app_nao_conta(tmp_path):
    sub = tmp_path / "terceiro"
    (sub / ".git").mkdir(parents=True)
    (sub / "x.py").write_text("subprocess.run(c, shell=True)\n", encoding="utf-8")
    assert not _repo(tmp_path, "x = 1\n")["padrao_perigoso"]


def test_consultar_estado_e_uso_com_licenca_nao_sao_chamada_direta(tmp_path):
    assert not _repo(tmp_path, 'urllib.request.urlopen(f"{OLLAMA_URL}/api/tags", timeout=1)\n')["chama_ollama_direto"]
    assert not _repo(tmp_path, 'p = threading.Thread(target=queue_agent.request_permit)\nclient.post(OLLAMA_URL, json={})\n')["chama_ollama_direto"]
