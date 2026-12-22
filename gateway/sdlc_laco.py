import re
import time
from pathlib import Path
from .sdlc import InfraFilaErro, preparar, testar, diff, escrever, SdlcErro
from . import sdlc, sdlc_tolerante, sdlc_trecho, sdlc_marcas, sdlc_fechar, sdlc_skill, sdlc_grande, sdlc_perfil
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
    """Modelos instalados na fila agora. Só consulta a rede quando a esteira executa (nunca no import)."""
    try:
        from . import config
        url = f"http://{config.HOST}:{config.PORT}/v1/ai/models"
        headers = {"Authorization": f"Bearer {config.env('ADMIN_TOKEN')}"}
        import urllib.request, json
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.load(r)
        lista = data.get("installed") if "installed" in data else data.get("models", [])
        return [m["name"] for m in lista if isinstance(m, dict) and m.get("name")]
    except Exception:
        return []


def _armas_da_esteira():
    """Cada nível pede a sua arma ao Prometeu; garante 100% modelos locais instalados quando a fila está ativa."""
    from . import arena_prometeu
    armas = {n: [m for m in arena_prometeu.armas_por_nivel(n, NIVEIS[n]) if not str(m).startswith("nvidia/")] for n in ORDEM}
    disponiveis = set(_modelos_disponiveis())
    if disponiveis:
        for n in ORDEM:
            armas[n] = [m for m in armas[n] if m in disponiveis]
        if not armas["junior"]:
            for cand in ("qwen2.5-coder:3b", "qwen2.5-coder:1.5b", "qwen2.5:1.5b"):
                if cand in disponiveis:
                    armas["junior"] = [cand]
                    break
        if not armas["pleno"]:
            armas["pleno"] = [m for m in ("qwen2.5-coder:7b", "qwen2.5-coder:14b") if m in disponiveis]
        if not armas["senior"]:
            armas["senior"] = [m for m in ("qwen2.5-coder:14b", "phi4:14b") if m in disponiveis] or list(armas["pleno"])
    armas["senior"] = armas["senior"] or [LIDER]     # o último degrau nunca fica vazio
    return armas


def _modelos():
    """Coder e revisor padrão (compatibilidade com a ficha técnica e a tela). O revisor é a arma sênior do Prometeu."""
    from . import arena_prometeu
    return "qwen2.5-coder:7b", (arena_prometeu.armas_por_nivel("senior", (LIDER,)) or [LIDER])[0]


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


def _apenas_ruido_removido(removidas: list[str]) -> bool:
    """True se todas as linhas removidas são vazias, comentários (#) ou docstrings ('''/\"\"\")."""
    doc_delim = None
    for s in removidas:
        st = s.strip()
        if not st:
            continue
        if doc_delim:
            if doc_delim in st:
                doc_delim = None
            continue
        if st.startswith("#"):
            continue
        for delim in ('"""', "'''"):
            if st.startswith(delim):
                resto = st[len(delim):]
                if delim not in resto:
                    doc_delim = delim
                break
        else:
            return False
    return True


def _diff_valido(d: str) -> tuple[bool, str]:
    """Recusa diff vazio ou que apenas apaga docstrings/comentários/linhas em branco sem implementar código."""
    if not (d or "").strip():
        return False, "nenhuma alteração gerada no worktree (diff vazio)"
    adicionadas: list[str] = []
    removidas: list[str] = []
    for ln in d.splitlines():
        if ln.startswith("+++") or ln.startswith("---"):
            continue
        if ln.startswith("+"):
            adicionadas.append(ln[1:])
        elif ln.startswith("-"):
            removidas.append(ln[1:])
    rem_set = {s.strip() for s in removidas if s.strip()}
    novas_reais = [s.strip() for s in adicionadas if s.strip() and s.strip() not in rem_set]
    if not novas_reais and _apenas_ruido_removido(removidas):
        return False, "diff apenas apagou docstrings/linhas em branco sem implementar código"
    return True, ""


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

    ok_d, erro_d = _diff_valido(diff(w))
    if not ok_d:
        log.append(f"--- {modelo} · volta {volta} · temp {temperatura}: diff inválido ---\n{erro_d}")
        return False, resposta, erro_d, erro_d

    return True, resposta, "", ""


def _revisar(card, spec, w, coder, perguntar, pasta_app=None):
    d = diff(w)
    lider = _modelos()[1]
    if coder == lider:
        return {"status": "aprovado", "diff": d, "motivo": "feito pelo tech lead; o teste é o portão"}
    atuais = {c: (w / c).read_text() if (w / c).exists() else "" for c in card["arquivos"]}
    try:
        r = perguntar(lider, _prompt_revisor(spec, d, atuais), temperatura=0.2)
    except InfraFilaErro as e:
        return {"status": "aprovado", "diff": d, "motivo": f"aprovado no aceite (revisor indisponível: {str(e)[:120]})"}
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
    
    nivel_raw = sdlc.normalizar_nivel(card.get("nivel")) if hasattr(sdlc, "normalizar_nivel") else card.get("nivel")
    nivel_inicial = nivel_raw if nivel_raw in ORDEM else "pleno"
    erro, volta = "", 0
    log = []
    modelos_tentados = set()
    ultimo_n, ultimo_coder = nivel_inicial, LIDER
    
    # Atualiza modelos ativos a cada execução (caso tenham subido/baixado)
    ativos = _armas_da_esteira()

    sug = str(card.get("modelo_sugerido") or "").strip()
    if sug and not sug.startswith("nvidia/"):
        for n_match in ORDEM[ORDEM.index(nivel_inicial):]:
            lista_n = ativos.get(n_match, [])
            if sug in lista_n:
                nivel_inicial = n_match
                ativos[n_match] = [sug] + [m for m in lista_n if m != sug]
                break
    
    for n in ORDEM[ORDEM.index(nivel_inicial):]:
        modelos_nivel = ativos.get(n, [])
        volta_nivel = volta
        for coder in modelos_nivel:
            if coder in modelos_tentados:
                continue
            if volta - volta_nivel >= MAX_VOLTAS_POR_NIVEL:
                break
            modelos_tentados.add(coder)
            ultimo_n, ultimo_coder = n, coder
            
            for temp_idx, temp in enumerate(TEMPERATURAS):
                if volta >= MAX_VOLTAS_TOTAL or volta - volta_nivel >= MAX_VOLTAS_POR_NIVEL:
                    break
                volta += 1
                
                prompt = _prompt_coder(spec, base, erro, n)
                inicio_tentativa = time.time()
                try:
                    ok, resposta, erro_tentativa, novo_erro = _tentar_modelo(
                        coder, prompt, temp, perguntar, w, card, base, log, volta, pasta_app=pasta_app
                    )
                except InfraFilaErro as e:
                    msg_inf = str(e)[:500]
                    log.append(f"--- {coder} · volta {volta} · infra: {msg_inf} ---")
                    return {
                        "status": "infra_adiada",
                        "voltas": volta,
                        "diff": "",
                        "motivo": msg_inf,
                        "nivel": n,
                        "modelo": coder,
                        "log": "\n\n".join(log),
                        "modelos_tentados": list(modelos_tentados),
                    }
                try:
                    from . import sdlc_parte as _sp
                    _sp.registrar_tentativa(card.get("key", ""), coder, n, volta, ok,
                                            time.time() - inicio_tentativa, spec,
                                            "" if ok else (novo_erro or erro_tentativa or ""))
                except Exception:
                    pass  # métrica não pode derrubar a esteira
                
                if ok:
                    # Teste passou! Vai para revisão
                    res = _revisar(card, spec, w, coder, perguntar, pasta_app=pasta_app)
                    ok_rev, erro_rev = _diff_valido(res.get("diff") or "")
                    if not ok_rev:
                        erro = erro_rev
                        log.append(f"--- {coder} · volta {volta}: revisão produziu diff inválido ---\n{erro_rev}")
                        continue
                    res.update(voltas=volta, nivel=n, modelo=coder, log="\n\n".join(log))
                    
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
    return {"status": "falhou", "voltas": volta, "diff": "", "motivo": erro[:500], "nivel": ultimo_n, "modelo": ultimo_coder,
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