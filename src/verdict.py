"""Veredicto explícito a partir de hallazgos y cobertura (ARCHITECTURE.md §5)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from src.findings.model import Finding

ACCEPTABLE_NOTE = (
    "No se detectaron errores con las reglas ejecutadas en las capas analizadas. "
    "No certifica que el mapa sea correcto."
)


@dataclass(frozen=True)
class Verdict:
    estado: str
    motivos: tuple[str, ...]


def decide(
    findings: list[Finding], coverage: list[dict[str, Any]], minor_threshold: int
) -> Verdict:
    """Aplicar la precedencia. Los hallazgos descartados por el revisor no cuentan."""
    active = [f for f in findings if f.review_status != "dismissed"]
    by_severity = {
        level: [f for f in active if f.severity == level]
        for level in ("critical", "major", "minor")
    }

    def rules(level: str) -> str:
        return ", ".join(sorted({f.rule_id for f in by_severity[level]}))

    if by_severity["critical"]:
        count = len(by_severity["critical"])
        return Verdict("RECHAZADO", (f"{count} hallazgo(s) crítico(s): {rules('critical')}",))

    gaps = [row for row in coverage if row["estado"] in ("no_analizada", "parcial")]
    if gaps:
        return Verdict(
            "INCOMPLETO",
            tuple(f"{r['capa'] or r['rol']}: {r['estado']} ({r['detalle']})" for r in gaps),
        )

    reasons = []
    if by_severity["major"]:
        reasons.append(f"{len(by_severity['major'])} hallazgo(s) mayor(es): {rules('major')}")
    if len(by_severity["minor"]) >= minor_threshold:
        reasons.append(f"{len(by_severity['minor'])} hallazgos menores: {rules('minor')}")
    if reasons:
        return Verdict("CON_OBSERVACIONES", tuple(reasons))

    return Verdict(
        "ACEPTABLE",
        (ACCEPTABLE_NOTE,),
    )
