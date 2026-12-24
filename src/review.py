"""Revisión completa de un mapa: controles, consolidación, cobertura y veredicto."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from src.checks.runner import run_all_checks
from src.config import load_rules
from src.findings.consolidate import consolidate, coverage
from src.io.loader import load_map_bundle
from src.verdict import decide

TOOL_VERSION = "0.1.0"


def review_map(
    path: Path, config: dict[str, Any] | None = None, reviewed_at: str | None = None
) -> dict[str, Any]:
    """Revisar un mapa. No modifica los archivos de entrada."""
    config = config or load_rules()
    bundle = load_map_bundle(path)
    findings, omitted = run_all_checks(bundle, config)
    findings = consolidate(findings)
    rows = coverage(bundle, config["required_roles"], omitted)
    verdict = decide(findings, rows, config["thresholds"]["minor_warn_threshold"])
    executed = sorted(
        rule_id
        for rule_id, rule in config["rules"].items()
        if rule["habilitada"] and rule_id not in omitted and not rule_id.startswith("MET-004")
    )
    return {
        "producto": Path(path).stem,
        "sintetico": bundle.synthetic,
        "veredicto": {"estado": verdict.estado, "motivos": list(verdict.motivos)},
        "cobertura": rows,
        "hallazgos": findings,
        "omitidos": omitted,
        "trazabilidad": {
            "sha256": bundle.hashes,
            "ruleset_version": config["ruleset_version"],
            "version_herramienta": TOOL_VERSION,
            "fecha_revision_utc": reviewed_at or datetime.now(UTC).isoformat(timespec="seconds"),
            "crs_originales": bundle.crs_original,
            "reglas_ejecutadas": executed,
            "umbrales": config["thresholds"],
        },
    }
