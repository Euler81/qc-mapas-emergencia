"""Revisión humana: aplicar decisiones y recalcular el veredicto."""

from __future__ import annotations

from typing import Any

from src.findings.model import FindingStatus
from src.verdict import decide


def apply_decisions(result: dict[str, Any], decisions: dict[str, dict]) -> dict[str, Any]:
    """Copia del resultado con las decisiones `{finding_id: {status, note}}` aplicadas."""
    findings = [
        f.model_copy(
            update={
                "review_status": FindingStatus(decisions[f.finding_id]["status"]),
                "reviewer_note": decisions[f.finding_id]["note"] or None,
            }
        )
        if f.finding_id in decisions
        else f
        for f in result["hallazgos"]
    ]
    threshold = result["trazabilidad"]["umbrales"]["minor_warn_threshold"]
    verdict = decide(findings, result["cobertura"], threshold)
    return {
        **result,
        "hallazgos": findings,
        "veredicto_automatico": result["veredicto"],
        "veredicto": {"estado": verdict.estado, "motivos": list(verdict.motivos)},
    }
