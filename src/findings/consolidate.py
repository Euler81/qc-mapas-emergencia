"""Consolidación de hallazgos y cobertura por rol de capa (ARCHITECTURE.md §5)."""

from __future__ import annotations

from typing import Any

from src.findings.model import Finding, MapBundle

SEVERITY_ORDER = ("critical", "major", "minor", "info")


def consolidate(findings: list[Finding]) -> list[Finding]:
    """Quitar repetidos por `finding_id` y ordenar de forma determinista."""
    unique = {finding.finding_id: finding for finding in findings}
    return sorted(
        unique.values(),
        key=lambda f: (
            SEVERITY_ORDER.index(f.severity),
            f.layer_role,
            f.rule_id,
            f.feature_id or "",
            f.finding_id,
        ),
    )


def _layer_status(name: str, bundle: MapBundle, omitted: dict[str, str]) -> tuple[str, str]:
    gdf = bundle.capas[name]
    if gdf.empty:
        return "no_analizada", "capa vacía"
    if gdf.crs is None:
        return "no_analizada", "sin CRS"
    # Las omisiones propias de una capa tienen la forma "REGLA:capa".
    skipped = [f"{key.split(':')[0]}: {why}" for key, why in omitted.items()
               if key.partition(":")[2] == name]
    return ("parcial", "; ".join(skipped)) if skipped else ("analizada", "")


def coverage(
    bundle: MapBundle, required: dict[str, list[str]], omitted: dict[str, str]
) -> list[dict[str, Any]]:
    """Estado de cada capa con rol, de las capas sin rol y de los roles ausentes."""
    rows = []
    for name in bundle.capas:
        role = bundle.roles.get(name)
        if role:
            status, detail = _layer_status(name, bundle, omitted)
        else:
            status, detail = "sin_rol", "no se revisa"
        rows.append({"rol": role or "", "capa": name, "estado": status, "detalle": detail})

    present = {role for role in bundle.roles.values() if role}
    missing = [[role] for role in required.get("all_of", []) if role not in present]
    any_of = required.get("any_of", [])
    if any_of and not present.intersection(any_of):
        missing.append(any_of)
    rows += [
        {
            "rol": " o ".join(roles),
            "capa": "",
            "estado": "no_analizada",
            "detalle": "capa requerida ausente",
        }
        for roles in missing
    ]
    return rows
