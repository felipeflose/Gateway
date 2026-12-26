SECOES = [
    "O mito",
    "Aparência",
    "Personalidade e voz",
    "Aqui no Gateway",
    "Relações",
    "Conflitos e fraquezas",
    "Episódios",
    "Ganchos para histórias",
]


def montar_prompt(nome: str, fatos: dict[str, str]) -> str:
    secoes_md = "\n".join(f"## {s}" for s in SECOES)
    texto = (
        f"Escreva uma ficha longa em Markdown (pelo menos 800 palavras) sobre o personagem {nome}.\n\n"
        "Fatos conhecidos:\n"
        f"- Mito: {fatos.get('mito', '')}\n"
        f"- Papel: {fatos.get('papel', '')}\n"
        f"- Relações: {fatos.get('relacoes', '')}\n"
        f"- Números: {fatos.get('numeros', '')}\n\n"
        "Use exatamente os títulos abaixo, nesta ordem:\n"
        f"{secoes_md}\n\n"
        "Regras:\n"
        "- Não invente fatos sobre o sistema: use só os fatos e números dados.\n"
        "- Separe o mito do papel no Gateway.\n"
    )
    return texto.replace("Felipe", "o dono")


def faltando(texto: str) -> list[str]:
    return [s for s in SECOES if f"## {s}" not in texto]
