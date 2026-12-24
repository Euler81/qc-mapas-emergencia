"""Controles de metadatos MET-001 a MET-003: lo declarado contra el contenido."""

from __future__ import annotations

from datetime import date

from pyproj import CRS
from pyproj.exceptions import CRSError

from src.checks.common import (
    Config,
    Result,
    enabled,
    layers_of,
    make_finding,
    metric_area_ha,
)
from src.findings.model import MapBundle


def _date(value: object) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _crs(bundle: MapBundle, config: Config) -> Result:
    declared = bundle.metadatos.get("crs")
    if not declared:
        return [], {"MET-001": "metadata.yaml no declara crs"}
    try:
        expected = CRS.from_user_input(declared)
    except CRSError:
        finding = make_finding(
            config, "MET-001", "metadata", "metadatos", "",
            "El CRS declarado no se reconoce", {"campo": "crs", "declarado": str(declared)},
        )
        return [finding], {}
    findings = [
        make_finding(
            config, "MET-001", "metadata", bundle.roles[name] or "sin_rol", name,
            "El CRS declarado no coincide con el de la capa",
            {"campo": "crs", "declarado": str(declared), "capa": actual},
        )
        for name, actual in bundle.crs_original.items()
        if actual != "unknown" and not CRS.from_user_input(actual).equals(expected)
    ]
    return findings, {}


def _areas(bundle: MapBundle, config: Config) -> Result:
    declared = bundle.metadatos.get("superficies_ha")
    if not declared:
        return [], {"MET-002": "metadata.yaml no declara superficies_ha"}
    tolerance = config["rules"]["MET-002"]["tolerancia_pct"]
    findings = []
    omitted: dict[str, str] = {}
    for role, value in declared.items():
        layers = layers_of(bundle, role)
        if not layers or any(g.crs is None for g in layers.values()):
            omitted[f"MET-002:{role}"] = "sin capa analizable para ese rol"
            continue
        actual = sum(metric_area_ha(gdf) for gdf in layers.values())
        if abs(actual - value) > abs(value) * tolerance / 100:
            findings.append(
                make_finding(
                    config, "MET-002", "metadata", role, ",".join(layers),
                    "La superficie declarada difiere de la calculada",
                    {
                        "campo": role,
                        "declarada_ha": value,
                        "calculada_ha": round(actual, 2),
                        "tolerancia_pct": tolerance,
                    },
                )
            )
    return findings, omitted


def _dates(bundle: MapBundle, config: Config) -> Result:
    keys = ("fecha_creacion", "fecha_evento")
    declared = {k: bundle.metadatos[k] for k in keys if k in bundle.metadatos}
    if not declared:
        return [], {"MET-003": "metadata.yaml no declara fechas"}
    parsed = {k: _date(v) for k, v in declared.items()}
    problems = [(k, "fecha ilegible") for k, v in parsed.items() if v is None]
    created, event = parsed.get("fecha_creacion"), parsed.get("fecha_evento")
    if created and event and event > created:
        problems.append(("fecha_evento", "el evento es posterior a la creación del mapa"))
    findings = [
        make_finding(
            config, "MET-003", "metadata", "metadatos", "",
            f"Fecha declarada incoherente: {reason}",
            {"campo": key, "declarado": str(declared[key])},
        )
        for key, reason in problems
    ]
    return findings, {}


def run_metadata_checks(bundle: MapBundle, config: Config) -> Result:
    findings: list = []
    omitted: dict[str, str] = {}
    for rule_id, check in (("MET-001", _crs), ("MET-002", _areas), ("MET-003", _dates)):
        if enabled(config, rule_id, omitted):
            found, skipped = check(bundle, config)
            findings += found
            omitted |= skipped
    return findings, omitted
