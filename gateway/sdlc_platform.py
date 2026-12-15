"""Engenharia de Plataforma / IDP / GitOps para o SDLC."""
import os
import json
import subprocess
import yaml
import time
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import asyncio

from . import db, audit, config, registry


class Ambiente(str, Enum):
    DESENVOLVIMENTO = "desenvolvimento"
    STAGING = "staging"
    PRODUCAO = "producao"


class EstrategiaDeploy(str, Enum):
    BLUE_GREEN = "blue_green"
    CANARY = "canary"
    ROLLING = "rolling"
    RECREATE = "recreate"


@dataclass
class Servico:
    """Representa um serviço no catálogo da IDP."""
    nome: str
    dono: str
    repositorio: str
    linguagem: str
    framework: str
    porta: int
    health_check: str
    dependencias: List[str] = field(default_factory=list)
    variaveis_ambiente: Dict[str, str] = field(default_factory=dict)
    recursos: Dict[str, str] = field(default_factory=dict)  # cpu, memoria
    replicas: int = 1
    estrategia_deploy: EstrategiaDeploy = EstrategiaDeploy.ROLLING
    feature_flags: List[str] = field(default_factory=list)
    sla: Dict[str, Any] = field(default_factory=dict)  # availability, latency, etc.
    labels: Dict[str, str] = field(default_factory=dict)
    anotacoes: Dict[str, str] = field(default_factory=dict)


@dataclass
class PipelineGitOps:
    """Define um pipeline GitOps para um serviço."""
    servico: str
    repo_infra: str
    caminho_manifestos: str
    ambientes: List[Ambiente] = field(default_factory=lambda: [Ambiente.DESENVOLVIMENTO, Ambiente.STAGING, Ambiente.PRODUCAO])
    estrategia: EstrategiaDeploy = EstrategiaDeploy.ROLLING
    aprovacao_manual: bool = False
    testes_pre_deploy: List[str] = field(default_factory=list)
    testes_pos_deploy: List[str] = field(default_factory=list)
    rollback_automatico: bool = True
    metricas_slo: Dict[str, float] = field(default_factory=dict)  # error_rate, latency_p99, etc.


class CatalogoServicos:
    """Catálogo de serviços da IDP (Internal Developer Platform)."""
    
    def __init__(self):
        self.servicos: Dict[str, Servico] = {}
        self.pipelines: Dict[str, PipelineGitOps] = {}
    
    def registrar_servico(self, servico: Servico) -> None:
        self.servicos[servico.nome] = servico
        audit.record("idp", "servico_registrado", app=servico.nome, target=servico.nome)
    
    def obter_servico(self, nome: str) -> Optional[Servico]:
        return self.servicos.get(nome)
    
    def listar_servicos(self) -> List[Servico]:
        return list(self.servicos.values())
    
    def registrar_pipeline(self, pipeline: PipelineGitOps) -> None:
        self.pipelines[pipeline.servico] = pipeline
        audit.record("idp", "pipeline_registrado", app=pipeline.servico, target=pipeline.servico)
    
    def obter_pipeline(self, servico: str) -> Optional[PipelineGitOps]:
        return self.pipelines.get(servico)


class GeradorManifestosK8s:
    """Gera manifestos Kubernetes padronizados (Golden Paths)."""
    
    TEMPLATE_DEPLOYMENT = """
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{servico}}
  namespace: {{namespace}}
  labels:
    app: {{servico}}
    version: "{{versao}}"
    managed-by: idp
spec:
  replicas: {{replicas}}
  strategy:
    type: {{estrategia}}
  selector:
    matchLabels:
      app: {{servico}}
  template:
    metadata:
      labels:
        app: {{servico}}
        version: "{{versao}}"
      annotations:
        prometheus.io/scrape: "true"
        prometheus.io/port: "{{porta}}"
        prometheus.io/path: "/metrics"
    spec:
      containers:
      - name: {{servico}}
        image: "{{imagem}}:{{versao}}"
        ports:
        - containerPort: {{porta}}
          name: http
        env:
        {% for item in env %}
        - name: {{item.key}}
          value: "{{item.value}}"
        {% endfor %}
        resources:
          requests:
            cpu: "{{cpu_request}}"
            memory: "{{memoria_request}}"
          limits:
            cpu: "{{cpu_limit}}"
            memory: "{{memoria_limit}}"
        livenessProbe:
          httpGet:
            path: {{health_check}}
            port: {{porta}}
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: {{health_check}}
            port: {{porta}}
          initialDelaySeconds: 10
          periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: {{servico}}
  namespace: {{namespace}}
spec:
  selector:
    app: {{servico}}
  ports:
  - port: 80
    targetPort: {{porta}}
    name: http
  type: ClusterIP
---
apiVersion: v1
kind: ServiceMonitor
metadata:
  name: {{servico}}
  namespace: {{namespace}}
spec:
  selector:
    matchLabels:
      app: {{servico}}
  endpoints:
  - port: http
    path: /metrics
    interval: 30s
"""

    def __init__(self):
        self.template = self.TEMPLATE_DEPLOYMENT
    
    def gerar(self, servico: Servico, namespace: str, versao: str, imagem: str) -> str:
        """Gera manifestos K8s para um serviço."""
        from jinja2 import Template
        template = Template(self.template)
        
        env_vars = []
        for k, v in servico.variaveis_ambiente.items():
            env_vars.append({"key": k, "value": v})
        
        return template.render(
            servico=servico.nome,
            namespace=namespace,
            versao=versao,
            imagem=imagem,
            replicas=servico.replicas,
            estrategia=servico.estrategia_deploy.value,
            porta=servico.porta,
            health_check=servico.health_check,
            env=env_vars,
            cpu_request=servico.recursos.get("cpu_request", "100m"),
            memoria_request=servico.recursos.get("memoria_request", "128Mi"),
            cpu_limit=servico.recursos.get("cpu_limit", "500m"),
            memoria_limit=servico.recursos.get("memoria_limit", "512Mi"),
        )


class GeradorArgoCD:
    """Gera Applications ArgoCD para GitOps."""
    
    TEMPLATE_APP = """
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: {{servico}}-{{ambiente}}
  namespace: argocd
  labels:
    app: {{servico}}
    ambiente: {{ambiente}}
  annotations:
    argocd.argoproj.io/sync-wave: "{{wave}}"
spec:
  project: {{projeto}}
  source:
    repoURL: {{repo_infra}}
    targetRevision: {{revisao}}
    path: {{caminho_manifestos}}/{{ambiente}}
    helm:
      valueFiles:
        - values-{{ambiente}}.yaml
      parameters:
        - name: image.tag
          value: "{{versao}}"
        - name: replicaCount
          value: "{{replicas}}"
  destination:
    server: https://kubernetes.default.svc
    namespace: {{namespace}}
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
      allowEmpty: false
    syncOptions:
      - CreateNamespace=true
      - PrunePropagationPolicy=foreground
      - PruneLast=true
    retry:
      limit: 5
      backoff:
        duration: 5s
        factor: 2
        maxDuration: 3m
"""

    def gerar_application(self, pipeline: PipelineGitOps, ambiente: Ambiente, versao: str, wave: int = 0) -> Dict:
        """Gera manifest Application do ArgoCD."""
        from jinja2 import Template
        template = Template(self.TEMPLATE_APP)
        
        return yaml.safe_load(template.render(
            servico=pipeline.servico,
            ambiente=ambiente.value,
            versao=versao,
            wave=wave,
            projeto=pipeline.servico,
            repo_infra=pipeline.repo_infra,
            revisao="main",
            caminho_manifestos=pipeline.caminho_manifestos,
            namespace=f"{pipeline.servico}-{ambiente.value}",
            replicas=pipeline.servico.replicas if hasattr(pipeline, 'servico') else 1,
        ))


class GitOpsEngine:
    """Motor GitOps para deploy contínuo via ArgoCD/Flux."""
    
    def __init__(self):
        self.gerador_manifestos = GeradorManifestosK8s()
        self.gerador_argocd = GeradorArgoCD()
    
    def gerar_manifestos_completos(self, servico: Servico, namespace: str, versao: str, imagem: str) -> Dict[str, str]:
        """Gera todos os manifestos K8s para um serviço."""
        deployment = self.gerador_manifestos.gerar(servico, namespace, versao, imagem)
        return {
            "deployment.yaml": deployment
        }
    
    def sincronizar_argocd(self, pipeline: PipelineGitOps) -> bool:
        """Sincroniza aplicações ArgoCD."""
        try:
            for ambiente in pipeline.ambientes:
                app_name = f"{pipeline.servico}-{ambiente.value}"
                cmd = ["argocd", "app", "sync", app_name, "--prune", "--auto-prune"]
                resultado = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
                if resultado.returncode != 0:
                    audit.record("gitops", "argocd_sync_falhou", app=pipeline.servico, target=ambiente.value, error=resultado.stderr[:200])
                    return False
            return True
        except Exception as e:
            audit.record("gitops", "argocd_sync_erro", error=str(e)[:200])
            return False


class FeatureFlagManager:
    """Gerenciador de Feature Flags para desacoplamento deploy/release."""
    
    def __init__(self):
        self.flags: Dict[str, Dict] = {}
    
    def criar_flag(self, nome: str, descricao: str, padrao: bool = False, 
                   regras: Optional[List[Dict]] = None) -> None:
        """Cria uma nova feature flag."""
        self.flags[nome] = {
            "descricao": descricao,
            "padrao": padrao,
            "regras": regras or [],
            "criada_em": datetime.utcnow().isoformat() + "Z",
            "ativa": True
        }
        audit.record("feature_flag", "criada", target=nome)
    
    def avaliar(self, nome: str, contexto: Dict[str, Any]) -> bool:
        """Avalia uma feature flag para um contexto."""
        flag = self.flags.get(nome)
        if not flag or not flag["ativa"]:
            return flag.get("padrao", False) if flag else False
        
        # Avalia regras de targeting
        for regra in flag.get("regras", []):
            if self._avaliar_regra(regra, contexto):
                return regra.get("valor", flag.get("padrao", False))
        
        return flag.get("padrao", False)
    
    def _avaliar_regra(self, regra: Dict, contexto: Dict) -> bool:
        """Avalia uma regra de targeting."""
        # regra esperado: {"atributo": "campo", "operador": "==", "valor": "valor_esperado", "valor_flag": true/false}
        # Suporta operadores: ==, !=, in, not_in, contains
        atributo = regra.get("atributo")
        operador = regra.get("operador", "==")
        valor_esperado = regra.get("valor")
        
        if atributo not in contexto:
            return False
        
        valor_atual = contexto[atributo]
        
        if operador == "==":
            return valor_atual == valor_esperado
        elif operador == "!=":
            return valor_atual != valor_esperado
        elif operador == "in":
            return valor_atual in valor_esperado if isinstance(valor_esperado, (list, tuple, set)) else False
        elif operador == "not_in":
            return valor_atual not in valor_esperado if isinstance(valor_esperado, (list, tuple, set)) else False
        elif operador == "contains":
            return valor_esperado in str(valor_atual) if isinstance(valor_atual, str) else False
        else:
            return False
    
    def toggle(self, nome: str, ativo: bool) -> None:
        if nome in self.flags:
            self.flags[nome]["ativa"] = ativo
            audit.record("feature_flag", "toggle", target=nome, status="ativado" if ativo else "desativado")


class CanaryDeployer:
    """Implementa Canary Deployments com análise automática de métricas."""
    
    def __init__(self):
        self.analises_ativas: Dict[str, Dict] = {}
    
    def iniciar_canary(self, servico: str, versao_nova: str, versao_atual: str,
                       percentual_inicial: int = 10, 
                       passos: List[int] = [10, 25, 50, 100],
                       metricas_slo: Dict[str, float] = None) -> str:
        """Inicia um deployment canary."""
        import uuid
        canary_id = str(uuid.uuid4())[:8]
        
        self.analises_ativas[canary_id] = {
            "servico": servico,
            "versao_nova": versao_nova,
            "versao_atual": versao_atual,
            "percentual_atual": percentual_inicial,
            "passos": passos,
            "passo_atual": 0,
            "metricas_slo": metricas_slo or {
                "error_rate": 0.01,
                "latency_p99": 2000,  # ms
                "throughput_drop": 0.10  # 10%
            },
            "status": "em_andamento",
            "iniciado_em": datetime.utcnow().isoformat() + "Z",
            "historico": []
        }
        
        # Aplica primeiro passo via ArgoCD/Flag
        self._aplicar_percentual(servico, percentual_inicial)
        
        audit.record("deploy", "canary_iniciado", app=servico, target=canary_id)
        return canary_id
    
    def _aplicar_percentual(self, servico: str, percentual: int) -> None:
        """Aplica percentual de tráfego via feature flag ou service mesh."""
        # Implementação depende da infraestrutura (Istio, Linkerd, Argo Rollouts, etc.)
        pass
    
    def avaliar_passo(self, canary_id: str, metricas_atuais: Dict[str, float]) -> bool:
        """Avalia se o canary pode prosseguir para o próximo passo."""
        analise = self.analises_ativas.get(canary_id)
        if not analise or analise["status"] != "em_andamento":
            return False
        
        slo = analise["metricas_slo"]
        for metrica, limite in slo.items():
            valor_atual = metricas_atuais.get(metrica, 0)
            if metrica == "error_rate" and valor_atual > limite:
                return False
            if metrica == "latency_p99" and valor_atual > limite:
                return False
            if metrica == "throughput_drop" and valor_atual > limite:
                return False
        
        # Registra passo bem-sucedido
        analise["historico"].append({
            "percentual": analise["passos"][analise["passo_atual"]],
            "metricas": metricas_atuais,
            "timestamp": datetime.utcnow().isoformat() + "Z"
        })
        
        analise["passo_atual"] += 1
        if analise["passo_atual"] >= len(analise["passos"]):
            analise["status"] = "concluido"
            return True
        
        # Aplica próximo passo
        proximo = analise["passos"][analise["passo_atual"]]
        self._aplicar_percentual(analise["servico"], proximo)
        analise["percentual_atual"] = proximo
        return True
    
    def rollback(self, canary_id: str) -> bool:
        """Faz rollback do canary."""
        analise = self.analises_ativas.get(canary_id)
        if not analise:
            return False
        
        self._aplicar_percentual(analise["servico"], 0)
        analise["status"] = "rollback"
        audit.record("deploy", "canary_rollback", app=analise["servico"], target=canary_id)
        return True


class DORAMetricsCollector:
    """Coleta métricas DORA (Deployment Frequency, Lead Time, MTTR, Change Fail Rate, Rework Rate)."""
    
    def __init__(self):
        self.eventos: List[Dict] = []
    
    def registrar_deploy(self, servico: str, status: str, 
                         commit_sha: str, timestamp: float = None) -> None:
        """Registra um evento de deploy."""
        self.eventos.append({
            "tipo": "deploy",
            "servico": servico,
            "status": status,  # success, failed
            "commit_sha": commit_sha,
            "timestamp": timestamp or time.time()
        })
    
    def registrar_incidente(self, servico: str, severidade: str,
                            timestamp_inicio: float, timestamp_fim: float = None) -> None:
        """Registra um incidente em produção."""
        self.eventos.append({
            "tipo": "incidente",
            "servico": servico,
            "severidade": severidade,
            "inicio": timestamp_inicio,
            "fim": timestamp_fim
        })
    
    def calcular_metricas(self, periodo_dias: int = 30) -> Dict:
        """Calcula métricas DORA para o período."""
        agora = time.time()
        inicio = agora - (periodo_dias * 86400)
        
        eventos_periodo = [e for e in self.eventos if e.get("timestamp", 0) >= inicio]
        
        deploys = [e for e in eventos_periodo if e["tipo"] == "deploy"]
        deploys_sucesso = [e for e in deploys if e["status"] == "success"]
        deploys_falha = [e for e in deploys if e["status"] == "failed"]
        incidentes = [e for e in eventos_periodo if e["tipo"] == "incidente"]
        
        # Deployment Frequency
        freq_deploy = len(deploys_sucesso) / periodo_dias
        
        # Change Lead Time (média)
        lead_times = []
        for deploy in deploys_sucesso:
            # Simplificado: assume que o commit foi feito pouco antes do deploy
            pass
        
        # Change Fail Rate
        cfr = len(deploys_falha) / max(1, len(deploys)) * 100
        
        # MTTR
        mttrs = []
        for inc in incidentes:
            if inc.get("fim"):
                mttrs.append(inc["fim"] - inc["inicio"])
        mttr_medio = sum(mttrs) / len(mttrs) if mttrs else 0
        
        # Deployment Rework Rate
        retrabalho = 0
        # Simplificado
        
        return {
            "deployment_frequency": round(freq_deploy, 2),
            "change_lead_time_medio_horas": 0,  # Placeholder
            "mttr_medio_minutos": round(mttr_medio / 60, 1),
            "change_fail_rate_pct": round(cfr, 1),
            "deployment_rework_rate_pct": round(retrabalho, 1),
            "total_deploys": len(deploys),
            "deploys_sucesso": len(deploys_sucesso),
            "deploys_falha": len(deploys_falha),
            "incidentes": len(incidentes),
            "periodo_dias": periodo_dias
        }


# Instâncias globais
catalogo_servicos = CatalogoServicos()
gitops_engine = GitOpsEngine()
feature_flags = FeatureFlagManager()
canary_deployer = CanaryDeployer()
dora_collector = DORAMetricsCollector()


def registrar_servico_padrao(nome: str, dono: str, repo: str, **kwargs) -> Servico:
    """Registra um serviço com configurações padrão."""
    servico = Servico(
        nome=nome,
        dono=dono,
        repositorio=repo,
        **kwargs
    )
    catalogo_servicos.registrar_servico(servico)
    return servico


def configurar_pipeline_gitops(servico: str, repo_infra: str, caminho: str,
                               ambientes: List[Ambiente] = None,
                               estrategia: EstrategiaDeploy = EstrategiaDeploy.ROLLING) -> PipelineGitOps:
    """Configura pipeline GitOps para um serviço."""
    pipeline = PipelineGitOps(
        servico=servico,
        repo_infra=repo_infra,
        caminho_manifestos=caminho,
        ambientes=ambientes or [Ambiente.DESENVOLVIMENTO, Ambiente.STAGING, Ambiente.PRODUCAO],
        estrategia=estrategia
    )
    catalogo_servicos.registrar_pipeline(pipeline)
    return pipeline