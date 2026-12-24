"""Controles entre capas XLY-001 a XLY-003. Las condiciones están en config/rules.yaml."""

from __future__ import annotations

import pandas as pd
import shapely
from shapely.geometry import box

from src.checks.common import (
    Config,
    Result,
    enabled,
    feature_id,
    layers_of,
    make_finding,
    metric_length,
    usable,
)
from src.findings.model import MapBundle


def _targets(bundle: MapBundle, roles: list[str]) -> list:
    """Geometrías de las capas de destino que tienen CRS."""
    return [
        geom
        for role in roles
        for gdf in layers_of(bundle, role).values()
        if gdf.crs is not None
        for _, geom in usable(gdf)
    ]


def _relation(bundle: MapBundle, config: Config, rule_id: str) -> Result:
    """Elementos de la capa de origen que cruzan el destino y cumplen la condición."""
    rule = config["rules"][rule_id]
    findings: list = []
    omitted: dict[str, str] = {}
    targets = _targets(bundle, rule["destino"])
    sources = layers_of(bundle, rule["origen"])
    if not targets or not sources:
        return findings, {rule_id: "faltan capas de origen o destino con CRS"}
    area = shapely.union_all(targets)
    field = rule["campo"]
    for name, gdf in sources.items():
        if gdf.crs is None or field not in gdf.columns:
            omitted[f"{rule_id}:{name}"] = f"sin CRS o sin el campo {field}"
            continue
        for pos, geom in usable(gdf):
            value = gdf[field].iloc[pos]
            listed = value in rule["valores"]
            # "incluye": dispara con esos valores. "excluye": con cualquier otro.
            if listed != (rule["condicion"] == "incluye") or not geom.intersects(area):
                continue
            inside = geom.intersection(area)
            evidence = {"campo": field, "valor": None if pd.isna(value) else str(value)}
            if "Line" in geom.geom_type:
                length = metric_length(inside)
                if length <= 0:
                    continue
                evidence["longitud_afectada_m"] = round(length, 1)
            findings.append(
                make_finding(
                    config, rule_id, "cross_layer", rule["origen"], name,
                    rule["descripcion"], evidence,
                    feature_id=feature_id(gdf, pos),
                    location=inside.representative_point(),
                    geometry=geom,
                )
            )
    return findings, omitted


def _outside_area(bundle: MapBundle, config: Config) -> Result:
    """XLY-003: amenaza fuera del área de interés declarada (`extent`)."""
    extent = bundle.metadatos.get("extent")
    if not extent:
        return [], {"XLY-003": "no hay extensión declarada en metadata.yaml"}
    area = box(*extent)
    findings = []
    for role in ("fire_perimeter", "flood_extent"):
        for name, gdf in layers_of(bundle, role).items():
            if gdf.crs is None:
                continue
            findings += [
                make_finding(
                    config, "XLY-003", "cross_layer", role, name,
                    "Amenaza fuera del área de interés declarada",
                    {"limites": list(geom.bounds), "area_de_interes": list(extent)},
                    feature_id=feature_id(gdf, pos),
                    location=geom.representative_point(),
                    geometry=geom,
                )
                for pos, geom in usable(gdf)
                if not geom.intersects(area)
            ]
    return findings, {}


def run_cross_layer_checks(bundle: MapBundle, config: Config) -> Result:
    findings: list = []
    omitted: dict[str, str] = {}
    for rule_id in ("XLY-001", "XLY-002", "XLY-003"):
        if not enabled(config, rule_id, omitted):
            continue
        if rule_id == "XLY-003":
            found, skipped = _outside_area(bundle, config)
        else:
            found, skipped = _relation(bundle, config, rule_id)
        findings += found
        omitted |= skipped
    return findings, omitted
