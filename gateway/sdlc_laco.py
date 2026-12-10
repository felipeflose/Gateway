import re
from pathlib import Path
from .sdlc import preparar, testar, diff, escrever, SdlcErro
from . import sdlc_tolerante, sdlc_trecho, sdlc_marcas, sdlc_fechar, sdlc_skill, sdlc_grande

NIVEIS = {"junior": ["qwen2.5-coder:3b"], "pleno": ["qwen2.5-coder:7b"], "senior": ["qwen2.5-coder:14b"]}
ORDEM = ["junior", "pleno", "senior"]
LIDER = "qwen2.5-coder:14b"


def _modelos():
    try:
        coder = "qwen2.5-coder:7b"
        revisor = "qwen2.5-coder:14b"
        return coder, revisor
    except Exception:
        return "qwen2.5-coder:7b", "qwen2.5:3b"

def _prompt_coder(spec, base, erro):
    prompt = sdlc_skill.texto() + "\n\n# CARD\n" + f"Spec:\n{spec}\n\n"
    prompt += "Arquivos atuais:\n"
    for caminho, conteudo in base.items():
        if conteudo.count("\n") > 300:
            prompt += f"=== {caminho} === (arquivo grande: não vem inteiro; responda só com EDITAR usando o trecho antigo exato que a spec traz)\n\n"
            continue
        prompt += f"=== {caminho} ===\n{conteudo}=== fim ===\n\n"
    if erro:
        prompt += f"A sua última tentativa FALHOU. Erro: {erro}\n"
    prompt += "Escreva os arquivos de novo, do zero."
    return prompt

def _prompt_revisor(spec, d, atuais=None):
    prompt = f"Spec:\n{spec}\n\n"
    prompt += f"Diff:\n{d}\n\n"
    for caminho, conteudo in (atuais or {}).items():
        if conteudo.count("\n") <= 300:
            prompt += f"=== {caminho} ===\n{conteudo}=== fim ===\n\n"
    prompt += ("Você é o tech lead. Se algo do diff precisa de ajuste para obedecer à spec, NÃO reprove: responda só "
               "com blocos EDITAR que arrumam (=== EDITAR caminho ===, <<<<, trecho atual exato, ====, trecho novo, "
               ">>>>, === fim ===).\n")
    prompt += ("O teste de aceite JÁ PASSOU: o código funciona. Se o diff obedece à spec, responda só APROVADO.\n"
               "Se falta algo ou algo está errado, responda só com os blocos EDITAR que arrumam. Nunca reprove.")
    return prompt

def _blocos(resposta, atuais):
    resposta = sdlc_fechar.fechar(sdlc_trecho.consertar(sdlc_marcas.limpar(sdlc_tolerante.normalizar(resposta))))
    achados = {}
    EDIT = r"^=== EDITAR (\S+) ===\n<<<<\n(.*?)\n====\n(.*?)\n>>>>\n=== fim ==="
    for caminho, antigo, novo in re.findall(EDIT, resposta, flags=re.M | re.S):
        base = achados.get(caminho, atuais.get(caminho))
        lugar = sdlc_trecho.achar(base or "", antigo)
        if base is None or lugar is None:
            raise SdlcErro(f"trecho não encontrado em {caminho}")
        achados[caminho] = base[:lugar[0]] + novo + "\n" + base[lugar[1]:]
    resto = re.sub(EDIT, "", resposta, flags=re.M | re.S)
    for caminho, conteudo in re.findall(r"^=== (?!EDITAR )(?!fim ===)(\S+) ===\n(.*?)^=== fim ===", resto, flags=re.M | re.S):
        linhas_c = conteudo.splitlines()
        if linhas_c and linhas_c[0].startswith("```"):
            linhas_c = linhas_c[1:]
            if linhas_c and linhas_c[-1].startswith("```"):
                linhas_c = linhas_c[:-1]
            conteudo = "\n".join(linhas_c) + "\n"
        achados[caminho] = conteudo
    if achados:
        return sdlc_grande.conferir(achados, atuais)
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
    return sdlc_grande.conferir(achados, atuais)

def _reprovacao_valida(spec, resposta):
    texto = resposta.strip()
    if not texto.upper().startswith("REPROVADO"):
        return False
    frase = re.split(r"\s+[—–-]\s+", texto[len("REPROVADO"):].lstrip(" :"), maxsplit=1)[0]
    frase = frase.strip().strip("\"'`“”").strip()
    normal = lambda s: " ".join(s.split()).lower()
    return len(frase) >= 10 and normal(frase) in normal(spec)


def executar(card, pasta_app, perguntar):
    w = preparar(pasta_app, card["key"])
    if card["spec"].strip().lower() == "card":
        spec = card.get("descricao", "")
    else:
        spec = (Path(w) / card["spec"]).read_text()
    base = {c: (w / c).read_text() if (w / c).exists() else "" for c in card["arquivos"]}
    nivel = card.get("nivel") if card.get("nivel") in ORDEM else "pleno"
    erro, volta, n, coder = "", 0, nivel, NIVEIS[nivel][0]
    log = []
    for n in ORDEM[ORDEM.index(nivel):]:
        for coder in NIVEIS[n]:
            for temp in (0.2, 0.6):
                volta += 1
                resposta = perguntar(coder, _prompt_coder(spec, base, erro), temperatura=temp)
                try:
                    escrever(w, card["arquivos"], _blocos(resposta, base))
                except SdlcErro as e:
                    erro = str(e)
                    log.append(f"--- {coder} · volta {volta} · temperatura {temp}: resposta fora do formato ---\n{erro}\n{resposta}")
                    continue
                t = testar(w, card["aceite"])
                if not t["ok"]:
                    erro = t["saida"][-3000:]
                    log.append(f"--- {coder} · volta {volta} · temperatura {temp}: teste falhou ---\n{t['saida']}")
                    continue
                res = _revisar(card, spec, w, coder, perguntar)
                res.update(voltas=volta, nivel=n, modelo=coder)
                return res
    return {"status": "falhou", "voltas": volta, "diff": "", "motivo": erro[:500], "nivel": n, "modelo": coder,
            "log": "\n\n".join(log)}


def _revisar(card, spec, w, coder, perguntar):
    d = diff(w)
    if coder == LIDER:
        return {"status": "aprovado", "diff": d, "motivo": "feito pelo tech lead; o teste é o portão"}
    atuais = {c: (w / c).read_text() if (w / c).exists() else "" for c in card["arquivos"]}
    r = perguntar(LIDER, _prompt_revisor(spec, d, atuais), temperatura=0.2)
    if "=== EDITAR " in r:
        try:
            escrever(w, card["arquivos"], _blocos(r, atuais))
            t = testar(w, card["aceite"])
        except SdlcErro as e:
            t = {"ok": False, "saida": str(e)}
        if t["ok"]:
            return {"status": "aprovado", "diff": diff(w), "motivo": "tech lead ajustou"}
        escrever(w, card["arquivos"], atuais)
        return {"status": "aprovado", "diff": d,
                "motivo": "ajuste do tech lead não passou no teste; ficou a entrega do coder: " + t["saida"][-200:]}
    if r.strip().upper().startswith("APROVADO"):
        return {"status": "aprovado", "diff": d, "motivo": ""}
    return {"status": "aprovado", "diff": d, "motivo": "tech lead comentou sem ajustar: " + r.strip()[:300]}
