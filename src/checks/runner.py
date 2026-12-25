"""Ejecuta todos los controles y ordena los hallazgos por severidad."""

from __future__ import annotations

from src.checks.attributes import run_attribute_checks
from src.checks.common import Config, Result
from src.checks.completeness import run_completeness_checks
from src.checks.cross_layer import run_cross_layer_checks
from src.checks.geometry import run_geometry_checks
from src.checks.metadata import run_metadata_checks
from src.checks.omissions import check_omitted_roads
from src.findings.model import MapBundle

SEVERITY_ORDER = ("critical", "major", "minor", "info")


def run_all_checks(bundle: MapBundle, config: Config) -> Result:
    findings: list = []
    omitted: dict[str, str] = {}
    for run in (
        run_geometry_checks,
        run_attribute_checks,
        run_cross_layer_checks,
        run_completeness_checks,
        check_omitted_roads,
        run_metadata_checks,
    ):
        found, skipped = run(bundle, config)
        findings += found
        omitted |= skipped
    findings.sort(
        key=lambda f: (
            SEVERITY_ORDER.index(f.severity),
            f.layer_role,
            f.rule_id,
            f.feature_id or "",
        )
    )
    return findings, omitted
