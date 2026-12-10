import re
from pathlib import Path
from .sdlc import preparar, testar, diff, escrever, SdlcErro

def _modelos():
    try:
        coder = "qwen2.5-coder:7b"
        revisor = "llama3.1:8b"
        return coder, revisor
    except Exception:
        return "qwen2.5-coder:7b", "qwen2.5:3b"

def _prompt_coder(spec, base, erro):
    prompt = f"Spec:\n{spec}\n\n"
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

def _prompt_revisor(spec, d):
    prompt = f"Spec:\n{spec}\n\n"
    prompt += f"Diff:\n{d}\n\n"
    prompt += ("O teste de aceite JÁ PASSOU: o código funciona. Você só confere se o diff obedece à spec.\n"
               "REPROVE só se: (1) o diff mexe em algo que a spec manda não mexer, ou (2) faltou algo que a spec pede.\n"
               "Para reprovar, cite a frase exata da spec que foi violada. Sem frase da spec para citar, APROVE.\n"
               "Responda só APROVADO, ou REPROVADO: <frase da spec> — <o que o diff fez de errado>")
    return prompt

def _blocos(resposta, atuais):
    achados = {}
    EDIT = r"^=== EDITAR (\S+) ===\n<<<<\n(.*?)\n====\n(.*?)\n>>>>\n=== fim ==="
    for caminho, antigo, novo in re.findall(EDIT, resposta, flags=re.M | re.S):
        base = achados.get(caminho, atuais.get(caminho))
        if base is None or antigo + "\n" not in base:
            raise SdlcErro(f"trecho não encontrado em {caminho}")
        achados[caminho] = base.replace(antigo + "\n", novo + "\n", 1)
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
        return achados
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
    return achados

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
    coder, revisor = _modelos()
    base = {c: (w / c).read_text() if (w / c).exists() else "" for c in card["arquivos"]}
    erro = ""
    for volta, temp in enumerate([0.2, 0.6, 0.9], start=1):
        resposta = perguntar(coder, _prompt_coder(spec, base, erro), temperatura=temp)
        try:
            escrever(w, card["arquivos"], _blocos(resposta, base))
        except SdlcErro as e:
            erro = str(e)
            continue
        t = testar(w, card["aceite"])
        if not t["ok"]:
            erro = t["saida"][-3000:]
            continue
        d = diff(w)
        r = perguntar(revisor, _prompt_revisor(spec, d), temperatura=0.2)
        if r.strip().upper().startswith("APROVADO"):
            return {"status": "aprovado", "voltas": volta, "diff": d, "motivo": ""}
        if not _reprovacao_valida(spec, r):
            return {"status": "aprovado", "voltas": volta, "diff": d,
                    "motivo": "revisor reprovou sem citar a spec: " + r.strip()[:300]}
        return {"status": "reprovado", "voltas": volta, "diff": d, "motivo": r.strip()[:500]}
    return {"status": "falhou", "voltas": 3, "diff": "", "motivo": erro[:500]}
