from .sdlc import SdlcErro

def conferir(achados, atuais):
    for caminho, novo in achados.items():
        antes = (atuais.get(caminho) or "").count("\n")
        if antes > 300 and novo.count("\n") < antes // 2:
            raise SdlcErro(f"arquivo grande {caminho}: responda com EDITAR (o trecho antigo exato), não reescreva o arquivo inteiro")
    return achados
