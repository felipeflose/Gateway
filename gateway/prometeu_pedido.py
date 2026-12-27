"""Monta o motivo de um modelo para o Prometeu e pede a vez ao Zeus."""
import logging

log = logging.getLogger("gateway.prometeu_pedido")


def pedir_vez(model, faltam, pesquisar=None, pedir=None):
    if not faltam:
        return None
    try:
        if pesquisar is None:
            from .modelo_pesquisa import pesquisar
        achado = pesquisar(model)
    except Exception:
        log.exception("pesquisa de %s falhou", model)
        achado = {"resumo": "", "fontes": []}
    motivo = f"testar {model}: faltam {len(faltam)} de 6 provas ({', '.join(faltam)}). "
    if achado["resumo"]:
        motivo += f"Sobre ele: {achado['resumo']} Fonte: {', '.join(achado['fontes'])}"
    else:
        motivo += "Nada encontrado sobre ele na internet."
    try:
        if pedir is None:
            from .zeus_pedido import pedir
        pedir("prometeu", motivo)
    except Exception:
        log.exception("pedido de %s ao Zeus falhou", model)
        return None
    return motivo
