"""COM-002: capa requerida ausente o vacía. COM-001 corresponde a la Fase 4."""

from __future__ import annotations

from src.checks.common import Config, Result, enabled, layers_of, make_finding
from src.findings.model import MapBundle


def run_completeness_checks(bundle: MapBundle, config: Config) -> Result:
    omitted = {"COM-001": "pendiente (Fase 4)"}
    if not enabled(config, "COM-002", omitted):
        return [], omitted
    required = config["required_roles"]
    groups = [[role] for role in required.get("all_of", [])]
    if required.get("any_of"):
        groups.append(required["any_of"])
    findings = [
        make_finding(
            config, "COM-002", "completeness", "|".join(roles), "",
            f"Falta una capa requerida: {' o '.join(roles)}",
            {"roles_requeridos": roles},
        )
        for roles in groups
        if not any(layers_of(bundle, role) for role in roles)
    ]
    return findings, omitted
