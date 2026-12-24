"""Utilidades compartidas por los controles entre capas, completitud y metadatos."""

from __future__ import annotations

from typing import Any

import geopandas as gpd
import pandas as pd
import shapely
from shapely.geometry.base import BaseGeometry

from src.findings.model import Finding, MapBundle

Config = dict[str, Any]
Result = tuple[list[Finding], dict[str, str]]


def layers_of(bundle: MapBundle, role: str) -> dict[str, gpd.GeoDataFrame]:
    """Capas no vacías de un rol."""
    return {name: gdf for name, gdf in bundle.get_layers(role).items() if not gdf.empty}


def usable(gdf: gpd.GeoDataFrame) -> list[tuple[int, BaseGeometry]]:
    """Geometrías en EPSG:4326, reparadas solo para calcular (la entrada no cambia)."""
    series = gdf.geometry.to_crs(4326)
    return [
        (pos, geom if geom.is_valid else shapely.make_valid(geom))
        for pos, geom in enumerate(series)
        if geom is not None and not geom.is_empty
    ]


def feature_id(gdf: gpd.GeoDataFrame, pos: int) -> str:
    for column in ("feature_id", "id"):
        if column in gdf.columns and pd.notna(gdf[column].iloc[pos]):
            return str(gdf[column].iloc[pos])
    return f"fila-{pos}"


def metric_length(geom: BaseGeometry) -> float:
    series = gpd.GeoSeries([geom], crs=4326)
    return float(series.to_crs(series.estimate_utm_crs()).length.iloc[0])


def metric_area_ha(gdf: gpd.GeoDataFrame) -> float:
    """Superficie de la unión de los polígonos, en hectáreas (proyección equivalente)."""
    union = shapely.union_all([geom for _, geom in usable(gdf)])
    return float(gpd.GeoSeries([union], crs=4326).to_crs("EPSG:6933").area.iloc[0]) / 10_000


def make_finding(
    config: Config,
    rule_id: str,
    category: str,
    role: str,
    layer: str,
    message: str,
    evidence: dict[str, Any],
    **extra: Any,
) -> Finding:
    return Finding(
        rule_id=rule_id,
        category=category,
        severity=config["rules"][rule_id]["severidad_default"],
        layer_role=role,
        source_layer=layer,
        message=message,
        evidence=evidence,
        ruleset_version=config["ruleset_version"],
        **extra,
    )


def enabled(config: Config, rule_id: str, omitted: dict[str, str]) -> bool:
    if config["rules"][rule_id]["habilitada"]:
        return True
    omitted[rule_id] = "deshabilitada"
    return False
