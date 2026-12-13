# 🛡️ Égide — O Escudo DevSecOps Contínuo

- **Parceiro N2:** **⚡ Zeus** *(Soberano do Raio Corretivo)*
- **Prioridade na fila de IA:** `P3` (`category="egide"`) · **Módulo:** `gateway/egide.py`

## Contexto Histórico (para o Panteão e Animação)
Na *Ilíada* de Homero, a **Égide** (*Aigís*) é o escudo impenetrável forjado para **⚡ Zeus** (e emprestado a Atena), capaz de aparar qualquer golpe e proteger quem caminha sob sua sombra. No Gateway, a Égide bloqueia vulnerabilidades, segredos vazados e portas abertas; quando um risco crítico atravessa, Zeus intervém no N2 com o raio corretivo.
- **Cena sugerida (animação):** escudo púrpura (`#a855f7`) projetando ondas de radar sobre os repositórios; relâmpagos de Zeus caem ao receber uma delegação crítica.

## Autonomia & Delegação
- **Autocura:** gera e atualiza SBOM CycloneDX das apps registradas e calcula a pontuação de postura de segurança (`postura_pct`).
- **Delegação → ⚡ Zeus:** portas públicas expostas na rede (`0.0.0.0`), segredos detectados (`detect-secrets`) ou vulnerabilidades críticas/altas (`bandit`).
- **LLM local (P3):** plano priorizado de remediação DevSecOps (`POST /v1/admin/panteao/egide/diagnosticar`).
- **Métricas:** `egide_solucao_pct`, `egide_delegacao_n2_pct`, `egide_solucao_n2_pct`.
