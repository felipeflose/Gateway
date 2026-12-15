import re
import time
from pathlib import Path
from .sdlc import preparar, testar, diff, escrever, SdlcErro
from . import sdlc_tolerante, sdlc_trecho, sdlc_marcas, sdlc_fechar, sdlc_skill, sdlc_grande, sdlc_perfil
from . import db

NIVEIS = {
    "junior": ["qwen2.5-coder:3b"],
    "pleno": ["qwen2.5-coder:7b"],
    "senior": ["qwen2.5-coder:14b", "phi4:14b"],
}
ORDEM = ["junior", "pleno", "senior"]
LIDER = "qwen2.5-coder:14b"

MAX_VOLTAS_POR_NIVEL = 2
MAX_VOLTAS_TOTAL = 6
TEMPERATURAS = [0.2, 0.6, 0.9]


def _modelos_disponiveis():
    """Modelos que a fila conhece agora. Só consulta a rede quando a esteira executa (nunca no import)."""
    try:
        from . import config
        url = f"http://{config.HOST}:{config.PORT}/v1/ai/models"
        headers = {"Authorization": f"Bearer {config.env('ADMIN_TOKEN')}"}
        import urllib.request, json
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.load(r)
        return [m["name"] for m in data.get("models", [])]
    except Exception:
        return []


def _filtrar_modelos_ativos(niveis_dict):
    """Filtra modelos que estão disponíveis na fila."""
    disponiveis = set(_modelos_disponiveis())
    resultado = {}
    for nivel, modelos in niveis_dict.items():
        ativos = [m for m in modelos if m in disponiveis]
        if ativos:
            resultado[nivel] = ativos
    # Garante que pelo menos o nível senior tenha o líder
    if "senior" not in resultado and LIDER in disponiveis:
        resultado["senior"] = [LIDER]
    return resultado or dict(niveis_dict)


def _modelos():
    """Coder e revisor padrão (compatibilidade com a ficha técnica e a tela)."""
    return "qwen2.5-coder:7b", LIDER


def _prompt_coder(spec, base, erro, nivel="pleno"):
    prompt = sdlc_skill.texto() + "\n\n# CARD\n" + f"Spec:\n{spec}\n\n"
    prompt += f"Nível esperado: {nivel}\n\n"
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


def _tentar_modelo(modelo, prompt, temperatura, perguntar, w, card, base, log, volta, pasta_app=None):
    """Tenta um modelo específico com uma temperatura. Retorna (ok, resposta, erro, novo_erro)."""
    resposta = perguntar(modelo, prompt, temperatura=temperatura)
    
    # Registra perfil do modelo (aprendizado)
    if "formato" in resposta.lower() and "erro" in resposta.lower():
        sdlc_perfil.avisar(modelo, "resposta_fora_formato", resposta[:200])
    
    try:
        blocos = _blocos(resposta, base)
        escrever(w, card["arquivos"], blocos)
    except SdlcErro as e:
        erro = str(e)
        log.append(f"--- {modelo} · volta {volta} · temp {temperatura}: formato inválido ---\n{erro}\n{resposta[-500:]}")
        return False, resposta, erro, erro
    
    t = testar(w, card["aceite"], pasta_app=pasta_app)
    if not t["ok"]:
        erro = t["saida"][-3000:]
        log.append(f"--- {modelo} · volta {volta} · temp {temperatura}: teste falhou ---\n{t['saida']}")
        return False, resposta, erro, erro
    
    return True, resposta, "", ""


def _revisar(card, spec, w, coder, perguntar, pasta_app=None):
    d = diff(w)
    if coder == LIDER:
        return {"status": "aprovado", "diff": d, "motivo": "feito pelo tech lead; o teste é o portão"}
    atuais = {c: (w / c).read_text() if (w / c).exists() else "" for c in card["arquivos"]}
    r = perguntar(LIDER, _prompt_revisor(spec, d, atuais), temperatura=0.2)
    if "=== EDITAR " in r:
        try:
            escrever(w, card["arquivos"], _blocos(r, atuais))
            t = testar(w, card["aceite"], pasta_app=pasta_app)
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


def executar(card, pasta_app, perguntar):
    """Executa o card na esteira com retry automático e rotação de modelos."""
    w = preparar(pasta_app, card["key"])
    if card["spec"].strip().lower() == "card":
        spec = card.get("descricao", "")
    else:
        spec = (Path(w) / card["spec"]).read_text()
    base = {c: (w / c).read_text() if (w / c).exists() else "" for c in card["arquivos"]}
    
    nivel_inicial = card.get("nivel") if card.get("nivel") in ORDEM else "pleno"
    erro, volta = "", 0
    log = []
    modelos_tentados = set()
    
    # Atualiza modelos ativos a cada execução (caso tenham subido/baixado)
    ativos = _filtrar_modelos_ativos(NIVEIS)
    
    for n in ORDEM[ORDEM.index(nivel_inicial):]:
        modelos_nivel = ativos.get(n, NIVEIS.get(n, []))
        volta_nivel = volta
        for coder in modelos_nivel:
            if coder in modelos_tentados:
                continue
            if volta - volta_nivel >= MAX_VOLTAS_POR_NIVEL:
                break
            modelos_tentados.add(coder)
            
            for temp_idx, temp in enumerate(TEMPERATURAS):
                if volta >= MAX_VOLTAS_TOTAL or volta - volta_nivel >= MAX_VOLTAS_POR_NIVEL:
                    break
                volta += 1
                
                prompt = _prompt_coder(spec, base, erro, n)
                inicio_tentativa = time.time()
                ok, resposta, erro_tentativa, novo_erro = _tentar_modelo(
                    coder, prompt, temp, perguntar, w, card, base, log, volta, pasta_app=pasta_app
                )
                try:
                    from . import sdlc_parte
                    sdlc_parte.registrar_tentativa(card.get("key", ""), coder, n, volta, ok,
                                                   time.time() - inicio_tentativa, spec,
                                                   "" if ok else (novo_erro or erro_tentativa or ""))
                except Exception:
                    pass  # métrica não pode derrubar a esteira
                
                if ok:
                    # Teste passou! Vai para revisão
                    res = _revisar(card, spec, w, coder, perguntar, pasta_app=pasta_app)
                    res.update(voltas=volta, nivel=n, modelo=coder)
                    
                    # Registra sucesso no perfil
                    sdlc_perfil.tirar(coder, "resposta_fora_formato")
                    
                    return res
                
                erro = novo_erro
                
                # Se errou formato, tenta mesma temperatura de novo (máx 1 retry)
                if "formato" in erro.lower() and temp_idx == 0:
                    continue  # tenta próxima temperatura
            
            # Se chegou aqui, todas as temperaturas falharam para este modelo
            # Registra falha no perfil para aprendizado
            if "teste falhou" in erro.lower():
                sdlc_perfil.avisar(coder, "teste_falhou", erro[:200])
    
    # Todos os modelos falharam
    return {"status": "falhou", "voltas": volta, "diff": "", "motivo": erro[:500], "nivel": n, "modelo": coder,
            "log": "\n\n".join(log), "modelos_tentados": list(modelos_tentados)}


def health_check_modelos():
    """Verifica quais modelos estão respondendo na fila."""
    from .sdlc_parte import pedir
    disponiveis = _modelos_disponiveis()
    resultados = {}
    for modelo in disponiveis:
        try:
            inicio = time.time()
            r = pedir(modelo, "Responda apenas: OK", 0.1)
            resultados[modelo] = {"ok": "OK" in r.upper(), "latencia": round(time.time() - inicio, 2)}
        except Exception as e:
            resultados[modelo] = {"ok": False, "erro": str(e)[:100]}
    return resultados