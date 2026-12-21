"""Validação automática de spec antes de criar cards (ensaio + checklist anti-erro)."""
import os
import re
from pathlib import Path
from . import sdlc, sdlc_parte, db


# Checklists com lógica: (codigo, padrao, descricao, tipo)
# tipo: "deve_ter" = padrão deve existir | "condicional" = só verifica se gatilho existe
CHECKLIST_CARD = [
    ("teste_pronto", r"(?:^|\n)\s*\*\*ACEITE:\*\*", "Falta seção **ACEITE:** com comando de teste", "deve_ter"),
    ("assinaturas_exatas", r"(?:^|\n)\s*\*\*ASSINATURA:\*\*", "Falta **ASSINATURA:** exata das funções", "deve_ter"),
    ("lacos_for", r"(?:^|\n)\s*\*\*PASSOS:\*\*.*?\b(?:for|while)\b", "PASSOS: se usa laço, deve ser 'for' (built-ins como sum/max são OK)", "condicional"),
    ("bordas_explicitas", r"(?:^|\n)\s*\*\*CASOS-LIMITE:\*\*", "Falta **CASOS-LIMITE:** explícitos (vazio, None, bordas)", "deve_ter"),
    ("formato_entrada", r"(?:^|\n)\s*\*\*EXEMPLOS:\*\*", "Falta **EXEMPLOS:** com formato exato de entrada/saída", "deve_ter"),
    ("o_que_nao_pode", r"(?:^|\n)\s*\*\*NÃO FAÇA:\*\*", "Falta **NÃO FAÇA:** (os.system, git checkout, etc.)", "deve_ter"),
    ("arquivo_grande_edit", r"(?:arquivo grande)", "Se menciona 'arquivo grande', precisa de bloco EDITAR", "condicional"),
    ("editar_exato", r"(?:arquivo grande).*?(<<<<.*?====.*?>>>>)", "Se arquivo grande, EDITAR precisa ter trecho antigo EXATO", "condicional"),
    ("nao_producao", r"(?:worktree|~/\.sdlc)", "Spec deve deixar claro que não aplica em produção (worktree isolada)", "deve_ter"),
    ("minimo_preguicoso", r"(?:MENOR|menor|preguiçoso|preguicoso)", "Spec deve pedir o mínimo (programador preguiçoso)", "deve_ter"),
    ("resposta_nao_json", r"(?:não é JSON|A resposta nunca)", '"A resposta nunca é JSON" no cabeçalho da spec', "deve_ter"),
]

CHECKLIST_PARTE = [
    ("regex_escrita", r"(?:^|\n)\s*(?:REGEX|Regex):", "Regex usada na spec deve estar escrita com caso que não pode cortar", "deve_ter"),
    ("parte_termina_com_sep", r"\n---\n", "Cada parte deve terminar com '---' separador", "deve_ter"),
    ("linhas_longas_grande", r"(?:linhas longas|> 20 mil|arquivo grande)", "Arquivo de linhas longas também é 'grande' (use --grandes)", "condicional"),
    ("zero_nao_vazio", r"is not None", "Filtro numérico deve usar 'is not None', não 'if x'", "condicional"),
    ("nao_codigo_na_spec", r"(?:^|\n)\s*```(?:python)?\n", "Não escreva código pronto na spec (só assinaturas, exemplos, testes)", "deve_ter"),
    ("resposta_cabe_6k", r"(?:~6 mil|6000|num_predict)", "Uma resposta deve caber em ~6 mil caracteres", "deve_ter"),
    ("pedido_enxuto", r"(?:~15 mil|15000|pedido enxuto)", "Pedido enxuto: até ~15 mil caracteres", "deve_ter"),
    ("testes_antigos_chaves", r"(?:assert res ==|comparação das chaves)", "Testes que comparam dicionário inteiro devem comparar só chaves que importam", "condicional"),
    ("codigo_fala_com_robo", r"(?:Devolva|responda só|JSON)", "Texto 'responda JSON' dentro do código confunde o modelo", "condicional"),
    ("parte_sem_codigo_fechado", r"(?:formato fechado|arquivo inteiro)", "Parte sem código pronto = 1 arquivo e formato fechado", "condicional"),
    ("grandes_so_copia", r"--grandes", "--grandes só para cópia; quando escreve, modelo precisa VER o arquivo", "condicional"),
    ("placeholder_exemplo_real", r"(?:===|exemplo real)", "Placeholder '=== caminho ===' vira string literal; dê exemplo real", "condicional"),
    ("arquivo_inteiro_quando_escreve", r"(?:arquivo inteiro|escreve código)", "Quando modelo ESCREVE, peça arquivo inteiro; EDITAR só para cópia", "condicional"),
    ("ancora_descartavel", r"(?:marca|âncora|PERFIS:|NOTA:|CENARIO2)", "Âncora descartável: marca tem de estar no arquivo ANTES da parte que usa", "condicional"),
    ("ferramenta_perdoa_embalagem", r"(?:JSON|crase|EDITAR|espaços)", "Ferramenta perdoa embalagem (JSON, crases, espaços na âncora)", "deve_ter"),
    ("teto_14b", r"(?:8192|11 mil|teto)", "14b tem teto de 8192 tokens; pedido >11 mil é recusado", "condicional"),
    ("ancora_existe_antes", r"(?:grep|existe no arquivo)", "Âncora que outra parte põe: confira com grep que existe antes de mandar", "condicional"),
]


def validar_spec(spec_txt: str, spec_path: str) -> dict:
    """Roda checklist anti-erro na spec. Retorna dict com problemas encontrados."""
    eh_multiparte = "## Parte" in spec_txt
    
    checklist = CHECKLIST_CARD + (CHECKLIST_PARTE if eh_multiparte else [])
    
    problemas = []
    for codigo, padrao, descricao, tipo in checklist:
        match = re.search(padrao, spec_txt, re.IGNORECASE | re.MULTILINE | re.DOTALL)
        
        if tipo == "deve_ter":
            # Deve ter o padrão
            if not match:
                problemas.append({"codigo": codigo, "descricao": descricao, "padrao_esperado": padrao})
        elif tipo == "condicional":
            # Só verifica se o gatilho (primeira parte do padrão) existe
            # Para padrões condicionais, extrai o gatilho (parte antes de .*? ou similar)
            gatilho = padrao.split(".*?")[0].split("|")[0].replace("(?:", "").replace(")", "").strip()
            if gatilho and re.search(gatilho, spec_txt, re.IGNORECASE):
                if not match:
                    problemas.append({"codigo": codigo, "descricao": descricao, "padrao_esperado": padrao})
    
    # Verifica se tem molde único do card (seções obrigatórias) - sempre obrigatório
    secoes_obrigatorias = ["ARQUIVOS:", "ACEITE:", "NÍVEL:", "O QUE:", "ASSINATURA:", "EXEMPLOS:", "CASOS-LIMITE:", "PASSOS:", "NÃO FAÇA:"]
    for secao in secoes_obrigatorias:
        if f"**{secao}**" not in spec_txt and secao not in spec_txt:
            problemas.append({"codigo": "molde_unico_falta_" + secao.replace(":", "").lower(), "descricao": f"Seção obrigatória do card faltando: {secao}"})
    
    return {
        "spec": spec_path,
        "ok": len(problemas) == 0,
        "problemas": problemas,
        "total_checks": len(checklist) + len(secoes_obrigatorias),
        "passou": len(checklist) + len(secoes_obrigatorias) - len(problemas),
        "multiparte": eh_multiparte,
    }


def validar_card_entrada(card: dict, pasta: Path) -> tuple[bool, str]:
    """Portão estrutural rápido (zero LLM) antes de gastar GPU com um card na esteira."""
    import shlex
    arqs = card.get("arquivos") or []
    if not arqs:
        return False, "campo Arquivos vazio"
    if len(arqs) > 6:
        return False, f"card grande demais ({len(arqs)} arquivos; limite 6)"
    for a in arqs:
        low = str(a).strip().lower()
        if not low or "(" in a or ")" in a or "vem do git" in low or low in ("tests/test_x.py", "test_x.py", "arquivo.py"):
            return False, f"caminho de arquivo inválido ou placeholder: {a}"
        if os.path.isabs(a) or ".." in Path(a).parts:
            return False, f"caminho inseguro fora do repo: {a}"
    aceite = (card.get("aceite") or "").strip().strip("`")
    if not aceite or len(aceite) < 4:
        return False, "campo Aceite vazio ou curto demais"
    try:
        toks = shlex.split(aceite)
    except ValueError as e:
        return False, f"sintaxe inválida no Aceite: {e}"
    if "pytest" in aceite:
        for t in toks:
            if t.endswith(".py") and ("test_" in t or t.startswith("tests/")):
                if t in ("tests/test_x.py", "test_x.py"):
                    return False, f"Aceite referencia placeholder: {t}"
                if not (pasta / t).is_file() and t not in arqs:
                    return False, f"Aceite cita '{t}', que não existe no repo nem está listado em Arquivos"
    spec = (card.get("spec") or "").strip()
    if not spec:
        return False, "campo Spec vazio"
    if spec.lower() != "card" and not (pasta / spec).is_file():
        return False, f"spec '{spec}' não encontrada em {pasta}"
    desc = card.get("descricao") or ""
    if "texto completo do card contendo obrigatoriamente:" in desc.lower():
        return False, "card contém texto vazado do prompt do Odisseu (refinar especificação)"
    m_arq = re.search(r"^(?:\*\*)?Arquivos(?:\*\*)?:\s*(.+)$", desc, flags=re.I | re.M)
    if m_arq:
        for parte in m_arq.group(1).split(","):
            if "(novo)" in parte.lower():
                arq_limpo = re.sub(r"\s*\([^)]*\)", "", parte).strip().strip("`")
                if arq_limpo and not os.path.isabs(arq_limpo) and ".." not in Path(arq_limpo).parts:
                    if (pasta / arq_limpo).exists():
                        return False, f"card marca '{arq_limpo} (novo)', mas arquivo já existe no repositório"
    return True, "ok"


def ensaiar_tarefa(tarefa: dict, spec_txt: str, worktree: Path, modelo: str | None = None) -> dict:
    """Roda ensaio automático: manda skill + card para modelo pequeno instalado e roda o aceite."""
    from .sdlc import preparar, testar, escrever
    from .sdlc_laco import _armas_da_esteira, _blocos
    import re
    import shutil

    if not modelo:
        armas = _armas_da_esteira()
        cands = armas.get("junior") or armas.get("pleno") or armas.get("senior") or ["qwen2.5-coder:7b"]
        modelo = cands[0]
    
    # Sanitiza nome do branch para ensaio
    titulo_seguro = re.sub(r'[^\w\-]', '-', tarefa['titulo'][:30]).strip('-')
    # Prepara worktree temporária para ensaio
    pasta_ensaio = preparar(worktree, f"ensaio-{titulo_seguro}")
    
    # Copia arquivos de teste existentes para a worktree (para que pytest os encontre)
    for teste_arq in worktree.glob("tests/*.py"):
        dest = pasta_ensaio / teste_arq.relative_to(worktree)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(teste_arq, dest)
    
    # Monta prompt com skill do coder
    skill_coder = (Path(__file__).parent.parent / "docs" / "sdlc" / "SKILL_CODER.md").read_text()
    prompt = skill_coder + "\n\n# CARD\n" + f"Spec:\n{spec_txt}\n\n"
    
    # Arquivos atuais (vazios para ensaio) - divide respeitando parênteses
    arquivos_limpos = sdlc.dividir_arquivos(tarefa["arquivos"])
    base = {arq: "" for arq in arquivos_limpos}
    for caminho, conteudo in base.items():
        prompt += f"=== {caminho} ===\n{conteudo}=== fim ===\n\n"
    
    prompt += "Escreve os arquivos de novo, do zero."
    
    # Manda para o modelo
    resposta = sdlc_parte.pedir(modelo, prompt, 0.2)
    
    try:
        blocos = _blocos(resposta, base)
        escrever(pasta_ensaio, arquivos_limpos, blocos)
        
        # Garante que diretórios Python tenham __init__.py para imports funcionarem
        for arq in arquivos_limpos:
            dir_path = (pasta_ensaio / arq).parent
            if dir_path != pasta_ensaio and not (dir_path / "__init__.py").exists():
                (dir_path / "__init__.py").write_text("")
    except Exception as e:
        return {"ok": False, "erro": f"formato resposta: {e}", "resposta": resposta[-1000:]}
    
    # Roda o teste de aceite
    t = testar(pasta_ensaio, tarefa["aceite"])
    if not t["ok"]:
        return {"ok": False, "erro": "teste falhou", "saida": t["saida"][-2000:], "resposta": resposta[-1000:]}
    
    return {"ok": True, "modelo": modelo, "teste": "passou"}


def validar_e_ensaiar_spec(spec_path: str, worktree: Path) -> dict:
    """Valida spec completa: checklist + ensaio de cada tarefa."""
    spec_txt = Path(spec_path).read_text()
    
    # 1. Checklist anti-erro
    validacao = validar_spec(spec_txt, spec_path)
    if not validacao["ok"]:
        return {"ok": False, "fase": "checklist", "validacao": validacao}
    
    # 2. Extrai tarefas e ensaia cada uma
    from .sdlc_quebrar import tarefas
    lista_tarefas = tarefas(spec_txt)
    
    resultados_ensaio = []
    for t in lista_tarefas:
        ensaio = ensaiar_tarefa(t, spec_txt, worktree)
        resultados_ensaio.append({"tarefa": t["titulo"], "ok": ensaio["ok"], "erro": ensaio.get("erro")})
        if not ensaio["ok"]:
            return {"ok": False, "fase": "ensaio", "tarefa": t["titulo"], "erro": ensaio["erro"], "ensaio": ensaio}
    
    return {"ok": True, "validacao": validacao, "ensaios": resultados_ensaio}