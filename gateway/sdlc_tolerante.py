import json
import re

CAB = re.compile(r"^=== (EDITAR )?(?!fim ===)\S+ ===$")


def normalizar(resposta):
    texto = resposta or ""
    final = texto.endswith("\n")
    
    # JSON
    linhas = texto.strip().splitlines()
    if linhas and linhas[0].startswith("```"):
        linhas.pop(0)
    if linhas and linhas[-1].startswith("```"):
        linhas.pop()
    try:
        json_dict = json.loads("\n".join(linhas))
        if isinstance(json_dict, dict):
            for value in json_dict.values():
                if isinstance(value, str) and "=== " in value:
                    texto = value
                    final = texto.endswith("\n")
                    break
    except ValueError:
        pass
    
    # Crases
    ls = texto.splitlines()
    saida = []
    dentro = False
    for i, l in enumerate(ls):
        if l.startswith("```"):
            if not dentro or (len(saida) > 0 and CAB.match(saida[-1])) or (i + 1 < len(ls) and ls[i + 1] == "=== fim ==="):
                continue
            else:
                saida.append(l)
        elif CAB.match(l):
            dentro = True
            saida.append(l)
        elif l == "=== fim ===":
            dentro = False
            saida.append(l)
        else:
            saida.append(l)
    
    # EDITAR sem trecho
    for i in range(len(saida)):
        if saida[i].startswith("=== EDITAR ") and (i + 1 >= len(saida) or not saida[i + 1].startswith("<<<<")):
            saida[i] = saida[i].replace("EDITAR ", "")
    
    return "\n".join(saida) + ("\n" if final else "")
