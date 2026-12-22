# Prometeu testa e oferece Nemotron 3 Ultra

O operador pediu incluir o Nemotron 3 Ultra na Forja NVIDIA. Identificador oficial
`nvidia/nemotron-3-ultra-550b-a55b` (NVIDIA NIM).
O Hércules recebe modelos para código e o Asclépio para JSON. Ambos usam a fila do Gateway.
Falhas de prova e de uso precisam continuar registradas no Tártaro, sem duplicar
falhas que a fila já registrou.

## Tarefas

### T1 — Incluir o Nemotron na Forja e provar a oferta
**Arquivos:** gateway/forja_nvidia.py, tests/test_forja_nvidia.py
**Aceite:** `.venv/bin/python -m pytest -q tests/test_forja_nvidia.py`
**Nível:** pleno
**O QUE:** Incluir o modelo solicitado na rodada de provas de código e JSON e na lista oferecida a Hércules e Asclépio.
**ASSINATURA:** Preservar `provar_todos()`, `armas(necessidade, quem, agora=None)` e `relatar(...)`.
**EXEMPLOS:**
- Nemotron aprovado em código e JSON → disponível em ambas as necessidades.
- Nemotron falha em código e passa em JSON → resultados independentes.
- Falha de uso pelo Hércules → resultado negativo em código e registro no Tártaro pela via existente.
**CASOS-LIMITE:**
- Sem chave NVIDIA → nenhuma prova, comportamento atual.
- Prova com mais de duas horas → tratar como sem prova, conforme regra atual.
- Erro já registrado pela fila → não duplicar no Tártaro.
**PASSOS:**
1. Em `CANDIDATOS`, acrescente o identificador oficial do Nemotron na primeira posição para priorizá-lo entre candidatos na mesma categoria de resultado.
2. Reutilize `provar_todos` e `_provar` para testar as duas necessidades pela fila. Preserve a periodicidade e o registro existente.
3. Preserve a ordenação por aprovado, sem prova e reprovado. Com aprovação recente o Nemotron deve ficar em primeiro. Com falha recente ele deve ficar atrás de aprovados e de modelos sem prova.
4. Ajuste os testes que desempacotam os três candidatos antigos para usar nomes explícitos. Mantenha os cenários antigos independentes da posição na lista.
5. Acrescente testes com chamadas simuladas para provar que o novo modelo recebe as duas provas, que a aprovação o coloca no topo e que a falha o rebaixa. Verifique o registro da falha por `relatar` e a ausência de duplicação quando a fila já registrou a falha.
6. Execute o aceite. Os testes não devem chamar a NVIDIA real.
**NÃO FAÇA:** Não altere os nomes dos outros modelos, o acesso de outros agentes ou o caminho da fila. Não apague o histórico de provas. Não altere o Hércules nem o esquema do banco.
