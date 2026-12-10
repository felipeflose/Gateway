def limpar(resposta):
    linhas = resposta.split("\n")
    nova_resposta = []
    for linha in linhas:
        s = linha.strip()
        if s == "<<<" or s == "<<<<":
            nova_resposta.append("<<<<")
        elif s == "====":
            nova_resposta.append("====")
        elif s == ">>>" or s == ">>>>":
            nova_resposta.append(">>>>")
        elif s.startswith("=== ") and s.endswith(" ==="):
            nova_resposta.append(s)
        else:
            nova_resposta.append(linha)
    return "\n".join(nova_resposta)
