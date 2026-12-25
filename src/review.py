"""Revisión completa de un mapa: controles, consolidación, cobertura y veredicto."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import geopandas as gpd

from src.checks.llm_metadata import run_llm_check
from src.checks.runner import run_all_checks
from src.config import load_rules
from src.findings.consolidate import consolidate, coverage
from src.io.loader import compute_hash, load_map_bundle
from src.llm.client import LLMClient
from src.verdict import decide

TOOL_VERSION = "0.1.0"


def review_map(
    path: Path,
    config: dict[str, Any] | None = None,
    reviewed_at: str | None = None,
    memo: str | None = None,
    llm: LLMClient | None = None,
    reference: Path | None = None,
) -> dict[str, Any]:
    """Revisar un mapa. No modifica los archivos de entrada."""
    config = config or load_rules()
    bundle = load_map_bundle(path)
    # La referencia sintética de muestra solo se usa con mapas sintéticos.
    sample = Path(path).parent / "reference_roads.gpkg"
    if reference is None and bundle.synthetic and sample.exists():
        reference = sample
    hashes = dict(bundle.hashes)
    if reference is not None:
        bundle = replace(bundle, referencia=gpd.read_file(reference))
        hashes[Path(reference).name] = compute_hash(Path(reference))
    findings, omitted = run_all_checks(bundle, config)
    llm_findings, llm_omitted = run_llm_check(bundle, config, memo, llm)
    findings = consolidate(findings + llm_findings)
    omitted |= llm_omitted
    rows = coverage(bundle, config["required_roles"], omitted)
    verdict = decide(findings, rows, config["thresholds"]["minor_warn_threshold"])
    executed = sorted(
        rule_id
        for rule_id, rule in config["rules"].items()
        if rule["habilitada"] and rule_id not in omitted
    )
    return {
        "producto": Path(path).stem,
        "sintetico": bundle.synthetic,
        "veredicto": {"estado": verdict.estado, "motivos": list(verdict.motivos)},
        "cobertura": rows,
        "hallazgos": findings,
        "omitidos": omitted,
        "trazabilidad": {
            "sha256": hashes,
            "ruleset_version": config["ruleset_version"],
            "version_herramienta": TOOL_VERSION,
            "fecha_revision_utc": reviewed_at or datetime.now(UTC).isoformat(timespec="seconds"),
            "crs_originales": bundle.crs_original,
            "reglas_ejecutadas": executed,
            "umbrales": config["thresholds"],
            "modelo_ia": llm.name if llm and "MET-004" not in omitted else None,
        },
    }
