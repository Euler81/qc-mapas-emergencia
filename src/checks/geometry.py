"""Controles de geometría GEO-001 a GEO-009.

Cada control es una función pura `(MapBundle, config) -> list[Finding]`. Solo se
analizan las capas con rol. Las capas sin CRS omiten los controles métricos.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from typing import Any

import geopandas as gpd
import shapely
from shapely.geometry import Point, box
from shapely.geometry.base import BaseGeometry
from shapely.validation import explain_validity

from src.findings.model import Finding, MapBundle

Config = dict[str, Any]
THREAT_ROLES = {"fire_perimeter", "flood_extent"}
SELF_INTERSECTION = ("Self-intersection", "Ring Self-intersection")


def _layers(bundle: MapBundle) -> Iterator[tuple[str, str, gpd.GeoDataFrame]]:
    for name, gdf in bundle.capas.items():
        role = bundle.roles.get(name)
        if role:
            yield name, role, gdf


def _present(geom: BaseGeometry | None) -> bool:
    return geom is not None and not geom.is_empty


def _feature_id(gdf: gpd.GeoDataFrame, pos: int) -> str:
    for column in ("feature_id", "id"):
        if column in gdf.columns:
            return str(gdf[column].iloc[pos])
    return str(pos)


def _wgs84(gdf: gpd.GeoDataFrame, geom: BaseGeometry | None) -> BaseGeometry | None:
    """Geometría en EPSG:4326, o None si no hay CRS o geometría."""
    if gdf.crs is None or not _present(geom):
        return None
    return gpd.GeoSeries([geom], crs=gdf.crs).to_crs(4326).iloc[0]


def _metric(gdf: gpd.GeoDataFrame) -> gpd.GeoSeries:
    """Geometrías en un CRS métrico: UTM local o equivalente en áreas."""
    series = gdf.geometry
    bounds = series.to_crs(4326).total_bounds
    local = bounds[2] - bounds[0] <= 6
    return series.to_crs(series.estimate_utm_crs() if local else "EPSG:6933")


def _finding(
    config: Config,
    rule_id: str,
    layer: tuple[str, str, gpd.GeoDataFrame],
    pos: int,
    message: str,
    evidence: dict[str, Any],
    point: BaseGeometry | None = None,
    **extra: Any,
) -> Finding:
    name, role, gdf = layer
    rule = config["rules"][rule_id]
    severity = rule["severidad_default"]
    if role not in THREAT_ROLES:
        severity = rule.get("severidad_otras_capas", severity)
    geom = gdf.geometry.iloc[pos]
    if point is None and _present(geom):
        point = geom.representative_point() if geom.is_valid else geom.envelope.centroid
    return Finding(
        rule_id=rule_id,
        category="geometry",
        severity=severity,
        layer_role=role,
        source_layer=name,
        feature_id=_feature_id(gdf, pos),
        message=message,
        evidence=evidence,
        location=_wgs84(gdf, point),
        geometry=_wgs84(gdf, geom),
        ruleset_version=config["ruleset_version"],
        **extra,
    )


def _invalid(bundle: MapBundle) -> Iterator[tuple[tuple, int, str]]:
    for layer in _layers(bundle):
        for pos, geom in enumerate(layer[2].geometry):
            if _present(geom) and not geom.is_valid:
                yield layer, pos, explain_validity(geom)


def check_invalid(bundle: MapBundle, config: Config) -> list[Finding]:
    """GEO-001: geometría inválida por un motivo distinto de autointersección."""
    return [
        _finding(config, "GEO-001", layer, pos, "Geometría inválida", {"motivo": reason})
        for layer, pos, reason in _invalid(bundle)
        if not reason.startswith(SELF_INTERSECTION)
    ]


def check_self_intersection(bundle: MapBundle, config: Config) -> list[Finding]:
    """GEO-002: autointersección o anillo mal formado."""
    findings = []
    for layer, pos, reason in _invalid(bundle):
        if reason.startswith(SELF_INTERSECTION):
            match = re.search(r"\[(\S+) (\S+)\]", reason)
            point = Point(float(match[1]), float(match[2])) if match else None
            findings.append(
                _finding(
                    config, "GEO-002", layer, pos, "Autointersección en la geometría",
                    {"motivo": reason}, point,
                )
            )
    return findings


def check_empty(bundle: MapBundle, config: Config) -> list[Finding]:
    """GEO-003: geometría nula o vacía."""
    return [
        _finding(
            config, "GEO-003", layer, pos, "Geometría nula o vacía",
            {"estado": "nula" if geom is None else "vacía"},
        )
        for layer in _layers(bundle)
        for pos, geom in enumerate(layer[2].geometry)
        if not _present(geom)
    ]


def check_sliver(bundle: MapBundle, config: Config) -> list[Finding]:
    """GEO-004: polígono válido con área menor que el umbral."""
    minimum = config["thresholds"]["geom_sliver_min_area_m2"]
    findings = []
    for layer in _layers(bundle):
        gdf = layer[2]
        if gdf.crs is None or gdf.empty:
            continue
        for pos, geom in enumerate(_metric(gdf)):
            is_polygon = _present(geom) and "Polygon" in geom.geom_type
            if is_polygon and geom.is_valid and geom.area < minimum:
                findings.append(
                    _finding(
                        config, "GEO-004", layer, pos, "Polígono de área despreciable",
                        {"area_m2": round(geom.area, 4), "minimo_m2": minimum},
                    )
                )
    return findings


def check_duplicates(bundle: MapBundle, config: Config) -> list[Finding]:
    """GEO-005: geometrías repetidas en una capa o vértices consecutivos repetidos."""
    findings = []
    for layer in _layers(bundle):
        gdf = layer[2]
        seen: dict[bytes, str] = {}
        for pos, geom in enumerate(gdf.geometry):
            if not _present(geom):
                continue
            key = shapely.normalize(geom).wkb
            if key in seen:
                findings.append(
                    _finding(
                        config, "GEO-005", layer, pos, "Geometría duplicada",
                        {"duplica_a": seen[key]},
                    )
                )
                continue
            seen[key] = _feature_id(gdf, pos)
            repeated = shapely.get_num_coordinates(geom) - shapely.get_num_coordinates(
                shapely.remove_repeated_points(geom)
            )
            if repeated > 0:
                findings.append(
                    _finding(
                        config, "GEO-005", layer, pos, "Vértices consecutivos repetidos",
                        {"vertices_repetidos": int(repeated)},
                    )
                )
    return findings


def check_overlap(bundle: MapBundle, config: Config) -> list[Finding]:
    """GEO-006: solapamiento en capas cuyos polígonos no deben superponerse."""
    roles = set(config["rules"]["GEO-006"]["capas_sin_solape"])
    minimum = config["thresholds"]["geom_sliver_min_area_m2"]
    findings = []
    for layer in _layers(bundle):
        _, role, gdf = layer
        if role not in roles or gdf.crs is None or gdf.empty:
            continue
        geoms = [
            g if _present(g) and g.is_valid and "Polygon" in g.geom_type else None
            for g in _metric(gdf)
        ]
        tree = shapely.STRtree(geoms)
        for i, geom in enumerate(geoms):
            if geom is None:
                continue
            for j in sorted(tree.query(geom, predicate="intersects")):
                area = geom.intersection(geoms[j]).area if j > i else 0
                if area > minimum:
                    other = _feature_id(gdf, j)
                    findings.append(
                        _finding(
                            config, "GEO-006", layer, i,
                            f"Solapamiento con el elemento {other}",
                            {"otro_elemento": other, "area_m2": round(area, 1)},
                        )
                    )
    return findings


def _declared_extent(bundle: MapBundle) -> BaseGeometry | None:
    """Extensión `[oeste, sur, este, norte]` en EPSG:4326 declarada en los metadatos."""
    extent = bundle.metadatos.get("extent")
    return box(*extent) if extent else None


def _swapped(geom: BaseGeometry) -> BaseGeometry:
    return shapely.transform(geom, lambda coords: coords[:, ::-1])


def _is_swapped(geom: BaseGeometry, gdf: gpd.GeoDataFrame, extent: Any) -> str | None:
    """Motivo por el que se sospecha inversión lat/lon, o None."""
    if gdf.crs is None or not gdf.crs.is_geographic or not _present(geom):
        return None
    minx, miny, maxx, maxy = geom.bounds
    if max(abs(miny), abs(maxy)) > 90 >= max(abs(minx), abs(maxx)):
        return "latitud fuera de rango"
    outside = extent is not None and not extent.intersects(geom)
    if outside and extent.intersects(_swapped(geom)):
        return "al invertirla cae dentro de la extensión declarada"
    return None


def check_extent(bundle: MapBundle, config: Config) -> list[Finding]:
    """GEO-007: elemento fuera de la extensión declarada (si la hay)."""
    extent = _declared_extent(bundle)
    if extent is None:
        return []
    findings = []
    for layer in _layers(bundle):
        gdf = layer[2]
        for pos, geom in enumerate(gdf.geometry):
            projected = _wgs84(gdf, geom)
            if projected is None or _is_swapped(geom, gdf, extent):
                continue
            if not extent.intersects(projected):
                findings.append(
                    _finding(
                        config, "GEO-007", layer, pos, "Elemento fuera de la extensión",
                        {"limites": list(projected.bounds), "extension": list(extent.bounds)},
                    )
                )
    return findings


def check_swapped(bundle: MapBundle, config: Config) -> list[Finding]:
    """GEO-008: sospecha de coordenadas invertidas. Heurística sin calibrar."""
    extent = _declared_extent(bundle)
    findings = []
    for layer in _layers(bundle):
        gdf = layer[2]
        for pos, geom in enumerate(gdf.geometry):
            reason = _is_swapped(geom, gdf, extent)
            if reason:
                findings.append(
                    _finding(
                        config, "GEO-008", layer, pos,
                        "Posibles coordenadas invertidas (lat/lon)",
                        {"motivo": reason, "limites": list(geom.bounds)},
                        confidence=0.8, confidence_basis="uncalibrated",
                    )
                )
    return findings


def check_crs(bundle: MapBundle, config: Config) -> list[Finding]:
    """GEO-009: CRS ausente o incompatible con las coordenadas (una vez por capa)."""
    findings = []
    for layer in _layers(bundle):
        gdf = layer[2]
        if gdf.empty:
            continue
        if gdf.crs is None:
            message, evidence = "La capa no declara CRS", {"crs": "ausente"}
        elif gdf.crs.is_geographic:
            minx, miny, maxx, maxy = (float(v) for v in gdf.total_bounds)
            out_x = max(abs(minx), abs(maxx)) > 180
            out_y = max(abs(miny), abs(maxy)) > 90 and max(abs(minx), abs(maxx)) > 90
            if not (out_x or out_y):
                continue
            message = "Coordenadas incompatibles con el CRS geográfico declarado"
            evidence = {"crs": str(gdf.crs), "limites": [minx, miny, maxx, maxy]}
        else:
            continue
        name, role, _ = layer
        findings.append(
            Finding(
                rule_id="GEO-009",
                category="geometry",
                severity=config["rules"]["GEO-009"]["severidad_default"],
                layer_role=role,
                source_layer=name,
                message=message,
                evidence=evidence,
                ruleset_version=config["ruleset_version"],
            )
        )
    return findings


CHECKS: dict[str, Callable[[MapBundle, Config], list[Finding]]] = {
    "GEO-001": check_invalid,
    "GEO-002": check_self_intersection,
    "GEO-003": check_empty,
    "GEO-004": check_sliver,
    "GEO-005": check_duplicates,
    "GEO-006": check_overlap,
    "GEO-007": check_extent,
    "GEO-008": check_swapped,
    "GEO-009": check_crs,
}
METRIC_RULES = ("GEO-004", "GEO-006", "GEO-007", "GEO-008")


def run_geometry_checks(
    bundle: MapBundle, config: Config
) -> tuple[list[Finding], dict[str, str]]:
    """Ejecutar las reglas habilitadas. Devuelve hallazgos y controles omitidos."""
    findings: list[Finding] = []
    omitted: dict[str, str] = {}
    for rule_id, check in CHECKS.items():
        if not config["rules"][rule_id]["habilitada"]:
            omitted[rule_id] = "deshabilitada"
            continue
        findings.extend(check(bundle, config))
    if _declared_extent(bundle) is None:
        omitted.setdefault("GEO-007", "no hay extensión declarada en metadata.yaml")
    for name, _, gdf in _layers(bundle):
        if gdf.crs is None:
            omitted[f"métricos:{name}"] = f"sin CRS, se omiten {', '.join(METRIC_RULES)}"
    findings.sort(key=lambda f: (f.severity, f.layer_role, f.rule_id, f.feature_id or ""))
    return findings, omitted
