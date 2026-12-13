"""Controles de segurança DevSecOps para o SDLC: SAST, SCA, Secrets, IaC, SBOM, SLSA.

Princípio fail-closed: se os scanners obrigatórios (SAST / Secrets) não estiverem
disponíveis ou falharem ao rodar sobre os arquivos-alvo, o gate bloqueia o merge.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from . import audit

IGNORAR_DIRS = {
    ".git", ".venv", "venv", "venv312", "node_modules", "__pycache__",
    ".pytest_cache", ".mypy_cache", ".ruff_cache", "dist", "build",
}


def _binario(nome: str) -> Optional[str]:
    """Localiza o binário primeiro no mesmo venv do Python em execução, depois no PATH."""
    candidato = Path(sys.executable).parent / nome
    if candidato.is_file():
        return str(candidato)
    return shutil.which(nome)


@dataclass
class Vulnerabilidade:
    """Representa uma vulnerabilidade encontrada."""
    id: str
    severidade: str  # critical, high, medium, low
    titulo: str
    descricao: str
    arquivo: str
    linha: int
    cwe: Optional[str] = None
    cvss: Optional[float] = None
    ferramenta: str = ""
    corrigivel: bool = False


@dataclass
class Dependencia:
    """Representa uma dependência do projeto."""
    nome: str
    versao: str
    ecossistema: str  # pypi, npm, etc.
    vulnerabilidades: List[Vulnerabilidade] = field(default_factory=list)
    licenca: Optional[str] = None
    direta: bool = True


@dataclass
class Segredo:
    """Representa um segredo detectado."""
    tipo: str  # api_key, password, token, private_key, etc.
    arquivo: str
    linha: int
    trecho: str
    entropia: float = 0.0
    ferramenta: str = ""


@dataclass
class ResultadoSeguranca:
    """Resultado completo de uma varredura de segurança."""
    timestamp: str
    pasta: str
    vulnerabilidades: List[Vulnerabilidade] = field(default_factory=list)
    dependencias: List[Dependencia] = field(default_factory=list)
    segredos: List[Segredo] = field(default_factory=list)
    iac_issues: List[Vulnerabilidade] = field(default_factory=list)
    sbom: Optional[Dict] = None
    slsa_nivel: int = 0
    scanners_executados: List[str] = field(default_factory=list)
    erros_scanner: List[str] = field(default_factory=list)
    resumo: Dict[str, int] = field(default_factory=dict)


class ScannerSeguranca:
    """Scanner unificado de segurança para o SDLC."""

    def __init__(self, pasta_projeto: Path, arquivos: Optional[List[str]] = None):
        self.pasta = Path(pasta_projeto)
        self.arquivos = list(arquivos) if arquivos is not None else None
        self.resultado = ResultadoSeguranca(
            timestamp=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            pasta=str(pasta_projeto),
        )

    def _arquivos_alvo(self, sufixos: Optional[tuple[str, ...]] = None) -> List[Path]:
        """Retorna os arquivos a analisar (escopo do card se informado, senão o projeto ignorando venv/.git)."""
        if self.arquivos is not None:
            lista = []
            for rel in self.arquivos:
                p = self.pasta / rel
                if p.is_file() and (sufixos is None or p.suffix in sufixos):
                    lista.append(p)
            return lista
        encontrados: List[Path] = []
        for p in self.pasta.rglob("*"):
            if any(parte in IGNORAR_DIRS for parte in p.relative_to(self.pasta).parts):
                continue
            if p.is_file() and (sufixos is None or p.suffix in sufixos):
                encontrados.append(p)
        return encontrados

    def _req_files_alvo(self) -> List[Path]:
        """Arquivos de dependências Python no escopo."""
        candidatos = self._arquivos_alvo()
        return [
            p for p in candidatos
            if (p.name.startswith("requirements") and p.suffix == ".txt") or p.name == "pyproject.toml"
        ]

    def executar_tudo(self) -> ResultadoSeguranca:
        """Executa os controles de segurança aplicáveis ao escopo."""
        self._scan_sast()
        self._scan_sca()
        self._scan_segredos()
        self._scan_iac()
        self._gerar_sbom()
        self._verificar_slsa()
        self._calcular_resumo()
        return self.resultado

    def _scan_sast(self):
        """SAST - Análise Estática de Segurança (Bandit para Python; Semgrep se instalado)."""
        py_files = self._arquivos_alvo((".py",))
        rodou_algum = False
        if _binario("semgrep"):
            rodou_algum = self._executar_semgrep(py_files) or rodou_algum
        if py_files:
            rodou_algum = self._executar_bandit(py_files) or rodou_algum
            if not rodou_algum:
                self.resultado.erros_scanner.append("sast_indisponivel: nenhum scanner SAST (bandit/semgrep) rodou")

    def _executar_semgrep(self, alvos: List[Path]) -> bool:
        exe = _binario("semgrep")
        if not exe:
            return False
        try:
            alvo_args = [str(f) for f in alvos] if self.arquivos is not None and alvos else [str(self.pasta)]
            cmd = [exe, "scan", "--config=p/ci", "--json", "--quiet", *alvo_args]
            resultado = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            if resultado.returncode in (0, 1) and resultado.stdout.strip():
                self.resultado.scanners_executados.append("semgrep")
                data = json.loads(resultado.stdout)
                for achado in data.get("results", []):
                    vuln = Vulnerabilidade(
                        id=achado.get("check_id", ""),
                        severidade=self._mapear_severidade_semgrep(achado.get("extra", {}).get("severity", "INFO")),
                        titulo=achado.get("extra", {}).get("message", ""),
                        descricao=achado.get("extra", {}).get("metadata", {}).get("description", ""),
                        arquivo=achado.get("path", ""),
                        linha=achado.get("start", {}).get("line", 0),
                        cwe=achado.get("extra", {}).get("metadata", {}).get("cwe"),
                        ferramenta="semgrep",
                    )
                    self.resultado.vulnerabilidades.append(vuln)
                return True
        except Exception as e:
            audit.record("sdlc", "sast_semgrep_erro", error=str(e)[:200])
        return False

    def _executar_bandit(self, py_files: List[Path]) -> bool:
        exe = _binario("bandit")
        if not exe:
            self.resultado.erros_scanner.append("bandit não encontrado no ambiente")
            return False
        try:
            cmd = [exe, "-f", "json", "-q", *[str(f) for f in py_files]]
            resultado = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
            if resultado.returncode in (0, 1) and resultado.stdout.strip():
                self.resultado.scanners_executados.append("bandit")
                data = json.loads(resultado.stdout)
                prefixo = str(self.pasta).rstrip("/") + "/"
                for achado in data.get("results", []):
                    cwe_raw = achado.get("issue_cwe")
                    cwe = str(cwe_raw.get("id")) if isinstance(cwe_raw, dict) and cwe_raw.get("id") else None
                    vuln = Vulnerabilidade(
                        id=achado.get("test_id", ""),
                        severidade=self._mapear_severidade_bandit(achado.get("issue_severity", "LOW")),
                        titulo=achado.get("test_name", ""),
                        descricao=achado.get("issue_text", ""),
                        arquivo=achado.get("filename", "").replace(prefixo, ""),
                        linha=achado.get("line_number", 0),
                        cwe=cwe,
                        ferramenta="bandit",
                    )
                    self.resultado.vulnerabilidades.append(vuln)
                return True
            self.resultado.erros_scanner.append(f"bandit falhou (rc={resultado.returncode}): {resultado.stderr[:150]}")
        except Exception as e:
            self.resultado.erros_scanner.append(f"bandit erro: {str(e)[:150]}")
            audit.record("sdlc", "sast_bandit_erro", error=str(e)[:200])
        return False

    def _scan_sca(self):
        """SCA - Análise de Composição de Software (pip-audit; osv-scanner se instalado)."""
        req_files = self._req_files_alvo()
        if req_files:
            self._executar_pip_audit(req_files)
        if _binario("osv-scanner") and (self.arquivos is None or req_files):
            self._executar_osv_scanner()

    def _executar_pip_audit(self, req_files: List[Path]):
        exe = _binario("pip-audit")
        if not exe:
            self.resultado.erros_scanner.append("pip-audit não encontrado para validar dependências alteradas")
            return
        for req_file in req_files:
            if req_file.name == "pyproject.toml":
                continue  # pip-audit -r aceita requirements.txt
            try:
                cmd = [exe, "-r", str(req_file), "-f", "json", "--progress-spinner=off"]
                resultado = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
                if resultado.returncode in (0, 1) and resultado.stdout.strip():
                    if "pip-audit" not in self.resultado.scanners_executados:
                        self.resultado.scanners_executados.append("pip-audit")
                    data = json.loads(resultado.stdout)
                    for dep_data in data.get("dependencies", []):
                        vulns_dep = dep_data.get("vulns") or []
                        dep = Dependencia(
                            nome=dep_data.get("name", ""),
                            versao=dep_data.get("version", ""),
                            ecossistema="pypi",
                        )
                        for v in vulns_dep:
                            vuln = Vulnerabilidade(
                                id=v.get("id", ""),
                                severidade="high",
                                titulo=f"{dep.nome}@{dep.versao}: {v.get('id', '')}",
                                descricao=v.get("description", ""),
                                arquivo=str(req_file.relative_to(self.pasta)),
                                linha=0,
                                ferramenta="pip-audit",
                                corrigivel=bool(v.get("fix_versions")),
                            )
                            dep.vulnerabilidades.append(vuln)
                            self.resultado.vulnerabilidades.append(vuln)
                        self.resultado.dependencias.append(dep)
                else:
                    self.resultado.erros_scanner.append(
                        f"pip-audit falhou em {req_file.name} (rc={resultado.returncode}): {resultado.stderr[:150]}"
                    )
            except Exception as e:
                self.resultado.erros_scanner.append(f"pip-audit erro: {str(e)[:150]}")
                audit.record("sdlc", "sca_pip_audit_erro", error=str(e)[:200])

    def _executar_osv_scanner(self):
        exe = _binario("osv-scanner")
        if not exe:
            return
        try:
            cmd = [exe, "scan", "--format=json", str(self.pasta)]
            resultado = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            if resultado.returncode in (0, 1) and resultado.stdout.strip():
                self.resultado.scanners_executados.append("osv-scanner")
                data = json.loads(resultado.stdout)
                for resultado_scan in data.get("results", []):
                    for pkg in resultado_scan.get("packages", []):
                        dep = Dependencia(
                            nome=pkg.get("package", {}).get("name", ""),
                            versao=pkg.get("package", {}).get("version", ""),
                            ecossistema=pkg.get("package", {}).get("ecosystem", "").lower(),
                        )
                        for vuln_data in pkg.get("vulnerabilities", []):
                            vuln = Vulnerabilidade(
                                id=vuln_data.get("id", ""),
                                severidade=str(vuln_data.get("severity", "medium")).lower(),
                                titulo=vuln_data.get("summary", ""),
                                descricao=vuln_data.get("details", ""),
                                arquivo="",
                                linha=0,
                                cwe=vuln_data.get("cwes", [None])[0] if vuln_data.get("cwes") else None,
                                ferramenta="osv-scanner",
                                corrigivel=bool(vuln_data.get("fixed_versions")),
                            )
                            dep.vulnerabilidades.append(vuln)
                        self.resultado.dependencias.append(dep)
        except Exception as e:
            audit.record("sdlc", "sca_osv_erro", error=str(e)[:200])

    def _scan_segredos(self):
        """Detecção de segredos (detect-secrets obrigatório; trufflehog se instalado)."""
        alvos = self._arquivos_alvo()
        if not alvos:
            return
        rodou = False
        if _binario("trufflehog"):
            rodou = self._executar_trufflehog() or rodou
        rodou = self._executar_detect_secrets(alvos) or rodou
        if not rodou:
            self.resultado.erros_scanner.append("segredos_indisponivel: nenhum scanner de segredos rodou")

    def _executar_trufflehog(self) -> bool:
        exe = _binario("trufflehog")
        if not exe:
            return False
        try:
            cmd = [exe, "filesystem", "--json", "--no-verification", str(self.pasta)]
            resultado = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            if resultado.returncode in (0, 1):
                self.resultado.scanners_executados.append("trufflehog")
                for linha in resultado.stdout.strip().split("\n"):
                    if not linha.strip():
                        continue
                    try:
                        data = json.loads(linha)
                        segredo = Segredo(
                            tipo=data.get("DetectorType", "unknown"),
                            arquivo=data.get("SourceMetadata", {}).get("Data", {}).get("Filesystem", {}).get("file", ""),
                            linha=data.get("SourceMetadata", {}).get("Data", {}).get("Filesystem", {}).get("line", 0),
                            trecho=data.get("Raw", "")[:40],
                            entropia=float(data.get("Entropy", 5.0)),
                            ferramenta="trufflehog",
                        )
                        self.resultado.segredos.append(segredo)
                    except Exception:
                        pass
                return True
        except Exception as e:
            audit.record("sdlc", "segredos_trufflehog_erro", error=str(e)[:200])
        return False

    def _executar_detect_secrets(self, alvos: List[Path]) -> bool:
        exe = _binario("detect-secrets")
        if not exe:
            self.resultado.erros_scanner.append("detect-secrets não encontrado no ambiente")
            return False
        try:
            rel_alvos = [str(f.relative_to(self.pasta)) for f in alvos]
            cmd = [exe, "scan", "--all-files", *rel_alvos]
            resultado = subprocess.run(cmd, cwd=self.pasta, capture_output=True, text=True, timeout=180)
            if resultado.returncode in (0, 1) and resultado.stdout.strip():
                self.resultado.scanners_executados.append("detect-secrets")
                data = json.loads(resultado.stdout)
                prefixo = str(self.pasta).rstrip("/") + "/"
                for arquivo, segredos in data.get("results", {}).items():
                    for segredo_data in segredos:
                        segredo = Segredo(
                            tipo=segredo_data.get("type", "unknown"),
                            arquivo=arquivo.replace(prefixo, ""),
                            linha=segredo_data.get("line_number", 0),
                            trecho=segredo_data.get("hashed_secret", "")[:16],
                            entropia=5.0,  # detect-secrets já filtra por detector/entropia
                            ferramenta="detect-secrets",
                        )
                        self.resultado.segredos.append(segredo)
                return True
            self.resultado.erros_scanner.append(
                f"detect-secrets falhou (rc={resultado.returncode}): {resultado.stderr[:150]}"
            )
        except Exception as e:
            self.resultado.erros_scanner.append(f"detect-secrets erro: {str(e)[:150]}")
            audit.record("sdlc", "segredos_detect_secrets_erro", error=str(e)[:200])
        return False

    def _scan_iac(self):
        """IaC Scanning (opcional: roda se checkov/kics estiverem instalados)."""
        if _binario("checkov"):
            self._executar_checkov()
        if _binario("kics"):
            self._executar_kics()

    def _executar_checkov(self):
        exe = _binario("checkov")
        if not exe:
            return
        try:
            cmd = [exe, "-d", str(self.pasta), "-o", "json", "--quiet"]
            resultado = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            if resultado.returncode in (0, 1) and resultado.stdout.strip():
                self.resultado.scanners_executados.append("checkov")
                data = json.loads(resultado.stdout)
                for achado in data.get("results", {}).get("failed_checks", []):
                    vuln = Vulnerabilidade(
                        id=achado.get("check_id", ""),
                        severidade=self._mapear_severidade_checkov(achado.get("severity", "MEDIUM")),
                        titulo=achado.get("check_name", ""),
                        descricao=achado.get("check_name", ""),
                        arquivo=achado.get("file_path", "").replace(str(self.pasta) + "/", ""),
                        linha=achado.get("file_line_range", [0, 0])[0],
                        ferramenta="checkov",
                    )
                    self.resultado.iac_issues.append(vuln)
        except Exception as e:
            audit.record("sdlc", "iac_checkov_erro", error=str(e)[:200])

    def _executar_kics(self):
        exe = _binario("kics")
        if not exe:
            return
        try:
            with tempfile.TemporaryDirectory(prefix="kics_out_") as tmpdir:
                cmd = [exe, "scan", "-p", str(self.pasta), "-o", tmpdir, "--output-format", "json", "--no-progress"]
                resultado = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
                if resultado.returncode in (0, 1):
                    out_file = Path(tmpdir) / "results.json"
                    if out_file.exists():
                        self.resultado.scanners_executados.append("kics")
                        data = json.loads(out_file.read_text())
                        for query in data.get("queries", []):
                            for arquivo in query.get("files", []):
                                vuln = Vulnerabilidade(
                                    id=query.get("query_id", ""),
                                    severidade=self._mapear_severidade_kics(query.get("severity", "MEDIUM")),
                                    titulo=query.get("query_name", ""),
                                    descricao=query.get("description", ""),
                                    arquivo=arquivo.get("file_name", "").replace(str(self.pasta) + "/", ""),
                                    linha=arquivo.get("line", 0),
                                    ferramenta="kics",
                                )
                                self.resultado.iac_issues.append(vuln)
        except Exception as e:
            audit.record("sdlc", "iac_kics_erro", error=str(e)[:200])

    def _gerar_sbom(self):
        """Gera SBOM CycloneDX a partir de requirements.txt quando há dependências no escopo."""
        req_files = [p for p in self._req_files_alvo() if p.suffix == ".txt"]
        if not req_files:
            return
        exe = _binario("cyclonedx-py")
        if not exe:
            return
        try:
            cmd = [exe, "requirements", "--of", "JSON", "-o", "-", str(req_files[0])]
            resultado = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
            if resultado.returncode == 0 and resultado.stdout.strip():
                self.resultado.scanners_executados.append("cyclonedx-py")
                self.resultado.sbom = json.loads(resultado.stdout)
        except Exception as e:
            audit.record("sdlc", "sbom_cyclonedx_erro", error=str(e)[:200])

    def _verificar_slsa(self):
        """Verifica nível real de SLSA (sem superestimar)."""
        nivel_slsa = 0
        if self._verificar_proveniencia():
            nivel_slsa = 1
            if self._verificar_assinatura_build():
                nivel_slsa = 2
                if self._verificar_build_isolado():
                    nivel_slsa = 3
        self.resultado.slsa_nivel = nivel_slsa

    def _verificar_proveniencia(self) -> bool:
        try:
            prov_files = list(self.pasta.rglob("*.provenance")) + list(self.pasta.rglob("*.intoto.jsonl"))
            return len(prov_files) > 0
        except Exception:
            return False

    def _verificar_assinatura_build(self) -> bool:
        try:
            sig_files = list(self.pasta.rglob("*.sig")) + list(self.pasta.rglob("*.cosign.bundle"))
            return len(sig_files) > 0
        except Exception:
            return False

    def _verificar_build_isolado(self) -> bool:
        try:
            for indicator in ("bazel", "nix", "docker", "buildkit", "kaniko", "buildpacks"):
                if list(self.pasta.rglob(f"*{indicator}*")):
                    return True
            return False
        except Exception:
            return False

    def _calcular_resumo(self):
        """Calcula resumo estatístico do scan."""
        self.resultado.resumo = {
            "total_vulnerabilidades": len(self.resultado.vulnerabilidades),
            "criticas": sum(1 for v in self.resultado.vulnerabilidades if v.severidade == "critical"),
            "altas": sum(1 for v in self.resultado.vulnerabilidades if v.severidade == "high"),
            "medias": sum(1 for v in self.resultado.vulnerabilidades if v.severidade == "medium"),
            "baixas": sum(1 for v in self.resultado.vulnerabilidades if v.severidade == "low"),
            "total_dependencias": len(self.resultado.dependencias),
            "deps_vulneraveis": sum(1 for d in self.resultado.dependencias if d.vulnerabilidades),
            "total_segredos": len(self.resultado.segredos),
            "iac_issues": len(self.resultado.iac_issues),
            "slsa_nivel": self.resultado.slsa_nivel,
            "tem_sbom": self.resultado.sbom is not None,
            "scanners_ok": len(self.resultado.scanners_executados),
            "erros_scanner": len(self.resultado.erros_scanner),
        }

    def _mapear_severidade_semgrep(self, sev: str) -> str:
        return {"ERROR": "high", "WARNING": "medium", "INFO": "low"}.get(sev.upper(), "medium")

    def _mapear_severidade_bandit(self, sev: str) -> str:
        return {"HIGH": "high", "MEDIUM": "medium", "LOW": "low"}.get(sev.upper(), "medium")

    def _mapear_severidade_checkov(self, sev: str) -> str:
        return {"HIGH": "high", "MEDIUM": "medium", "LOW": "low", "CRITICAL": "critical"}.get(sev.upper(), "medium")

    def _mapear_severidade_kics(self, sev: str) -> str:
        return {"HIGH": "high", "MEDIUM": "medium", "LOW": "low", "CRITICAL": "critical"}.get(sev.upper(), "medium")


def scan_seguranca_completo(pasta: Path, arquivos: Optional[List[str]] = None) -> ResultadoSeguranca:
    """Executa o scan de segurança na pasta (ou apenas nos arquivos alterados pelo card)."""
    scanner = ScannerSeguranca(pasta, arquivos=arquivos)
    return scanner.executar_tudo()


def bloquear_merge_se_inseguro(
    resultado: ResultadoSeguranca,
    limite_critico: int = 0,
    limite_alto: int = 0,
    fail_closed: bool = True,
) -> bool:
    """Determina se o merge deve ser bloqueado (fail-closed por padrão).

    Bloqueia se:
    - fail_closed=True e algum scanner obrigatório falhou ou não rodou;
    - houver vulnerabilidades críticas > limite_critico ou altas > limite_alto;
    - houver QUALQUER segredo detectado (detect-secrets ou trufflehog).
    """
    if fail_closed and resultado.erros_scanner:
        return True

    criticas = sum(1 for v in resultado.vulnerabilidades if v.severidade == "critical")
    altas = sum(1 for v in resultado.vulnerabilidades if v.severidade == "high")

    if criticas > limite_critico:
        return True
    if altas > limite_alto:
        return True
    if resultado.segredos:
        return True

    return False


def gerar_relatorio_seguranca(resultado: ResultadoSeguranca, formato: str = "markdown") -> str:
    """Gera relatório de segurança em markdown ou JSON."""
    if formato == "json":
        return json.dumps({
            "timestamp": resultado.timestamp,
            "pasta": resultado.pasta,
            "resumo": resultado.resumo,
            "scanners_executados": resultado.scanners_executados,
            "erros_scanner": resultado.erros_scanner,
            "vulnerabilidades": [vars(v) for v in resultado.vulnerabilidades],
            "dependencias": [
                {
                    "nome": d.nome,
                    "versao": d.versao,
                    "ecossistema": d.ecossistema,
                    "vulnerabilidades": [vars(v) for v in d.vulnerabilidades],
                }
                for d in resultado.dependencias
            ],
            "segredos": [vars(s) for s in resultado.segredos],
            "iac_issues": [vars(v) for v in resultado.iac_issues],
            "slsa_nivel": resultado.slsa_nivel,
        }, ensure_ascii=False, indent=2)

    scanners_txt = ", ".join(resultado.scanners_executados) or "nenhum"
    md = f"""# Relatório de Segurança SDLC

**Data:** {resultado.timestamp}
**Pasta:** {resultado.pasta}
**Scanners executados:** {scanners_txt}
**Nível SLSA:** {resultado.slsa_nivel}/3

## Resumo
- **Vulnerabilidades:** {resultado.resumo.get('total_vulnerabilidades', 0)} (🔴 {resultado.resumo.get('criticas', 0)} | 🟠 {resultado.resumo.get('altas', 0)} | 🟡 {resultado.resumo.get('medias', 0)} | 🟢 {resultado.resumo.get('baixas', 0)})
- **Dependências:** {resultado.resumo.get('total_dependencias', 0)} (Vulneráveis: {resultado.resumo.get('deps_vulneraveis', 0)})
- **Segredos:** {resultado.resumo.get('total_segredos', 0)}
- **IaC Issues:** {resultado.resumo.get('iac_issues', 0)}
- **Erros de scanner:** {len(resultado.erros_scanner)}
- **SBOM:** {'✅' if resultado.resumo.get('tem_sbom') else '—'}
"""

    if resultado.erros_scanner:
        md += "\n## Erros de Scanner (fail-closed)\n"
        for erro in resultado.erros_scanner:
            md += f"- {erro}\n"

    if resultado.vulnerabilidades:
        md += "\n## Vulnerabilidades (Top 10)\n"
        for vuln in resultado.vulnerabilidades[:10]:
            md += f"- **{vuln.severidade.upper()}** [{vuln.ferramenta}] {vuln.titulo} ({vuln.arquivo}:{vuln.linha})\n"

    if resultado.segredos:
        md += f"\n## Segredos Detectados ({len(resultado.segredos)})\n"
        for segredo in resultado.segredos[:10]:
            md += f"- **{segredo.tipo}** em `{segredo.arquivo}:{segredo.linha}` [{segredo.ferramenta}]\n"

    deps_vuln = [d for d in resultado.dependencias if d.vulnerabilidades]
    if deps_vuln:
        md += f"\n## Dependências Vulneráveis ({len(deps_vuln)})\n"
        for dep in deps_vuln[:10]:
            md += f"- **{dep.nome}@{dep.versao}** ({dep.ecossistema}) - {len(dep.vulnerabilidades)} vulns\n"

    if resultado.iac_issues:
        md += f"\n## IaC Issues ({len(resultado.iac_issues)})\n"
        for issue in resultado.iac_issues[:10]:
            md += f"- **{issue.severidade.upper()}** [{issue.ferramenta}] {issue.titulo} ({issue.arquivo}:{issue.linha})\n"

    return md
