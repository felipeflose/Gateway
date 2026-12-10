import re

def copiado(texto):
    if not texto:
        return False
    pattern = re.compile(r'^=== (?!fim ===).*? ===$', re.MULTILINE)
    return bool(pattern.search(texto))

def porque_fim(ok):
    return "passou nos testes da spec" if ok else "falhou em todas as voltas; o log está no resultado"
