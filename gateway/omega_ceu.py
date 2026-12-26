"""Monta os dados da constelação do Ω e marca quais métricas são novas."""


def montar(omega: dict, vistas: dict) -> tuple[dict, dict]:
    """Enxuga o resultado do Ω para a tela da constelação e atualiza o histórico de métricas vistas."""
    atuais = {m["codigo"] for r in omega.get("ranking", []) for m in r.get("metricas", [])}
    if not vistas:
        novas = {c for c in atuais if "-V-" in c}
    else:
        frescas = atuais - set(vistas["codigos"])
        novas = frescas if frescas else set(vistas["novas"])
    vistas_novas = {
        "codigos": sorted(atuais | set(vistas.get("codigos", []))),
        "novas": sorted(novas),
    }
    pilares = [
        {"id": p["id"], "nome": p["nome"], "ordem": p["ordem"], "cor": p["cor"]}
        for p in omega.get("pilares", [])
    ]
    ranking = []
    for r in omega.get("ranking", []):
        dims = {d["id"]: d["nome"] for d in r.get("dimensoes", [])}
        metricas = [
            {
                "codigo": m["codigo"],
                "nome": m["nome"],
                "valor": m["valor"],
                "meta": m["meta"],
                "ok": m["ok"],
                "pontos": m["pontos"],
                "peso": m["peso_global_pct"],
                "ganho": m["ganho_max_omega_pct"],
                "dim": dims.get(m["dimensao"], m["dimensao"]),
                "oque": m.get("o_que_e"),
                "porque": m.get("por_que_importa"),
                "como": m.get("como_subir"),
                "nova": m["codigo"] in novas,
            }
            for m in r.get("metricas", [])
        ]
        ranking.append(
            {
                "id": r["id"],
                "nome": r["nome"],
                "pilar": r["pilar"],
                "nota_pct": r["nota_pct"],
                "peso_exato_pct": r["peso_exato_pct"],
                "metricas": metricas,
            }
        )
    dados = {
        "omega_pct": omega["omega_pct"],
        "calculado_em": omega["calculado_em"],
        "pilares": pilares,
        "ranking": ranking,
    }
    return dados, vistas_novas
