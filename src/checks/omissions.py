"""COM-001: candidatas a omisión de vías frente a una referencia (ARCHITECTURE.md §4.1)."""

from __future__ import annotations

import geopandas as gpd
import shapely

from src.checks.common import Config, Result, enabled, layers_of, make_finding
from src.findings.model import MapBundle

PRINCIPAL = {"motorway", "trunk", "primary", "secondary"}
THREATS = ("fire_perimeter", "flood_extent")


def _geoms(bundle: MapBundle, roles: tuple[str, ...], crs: object) -> list:
    return [
        geom
        for role in roles
        for gdf in layers_of(bundle, role).values()
        if gdf.crs is not None
        for geom in shapely.make_valid(gdf.geometry.dropna().to_crs(crs).to_numpy())
        if not geom.is_empty
    ]


def check_omitted_roads(bundle: MapBundle, config: Config) -> Result:
    omitted: dict[str, str] = {}
    if not enabled(config, "COM-001", omitted):
        return [], omitted
    reference = bundle.referencia
    if reference is None or reference.empty:
        return [], {"COM-001": "sin referencia de vías"}
    if reference.crs is None or "clase" not in reference.columns:
        return [], {"COM-001": "la referencia necesita CRS y la columna 'clase'"}
    crs = reference.estimate_utm_crs()
    threats = _geoms(bundle, THREATS, crs)
    if not threats:
        return [], {"COM-001": "no hay amenazas con CRS para delimitar la búsqueda"}
    roads = _geoms(bundle, ("access_roads",), crs)
    if not roads:
        return [], {"COM-001": "no hay capa de vías analizable"}

    limits = config["thresholds"]
    area = shapely.union_all(threats).buffer(limits["road_check_buffer_km"] * 1000)
    covered = shapely.union_all(roads).buffer(limits["road_match_tol_m"])
    ref = reference.to_crs(crs)
    ref = ref[ref["clase"].isin(limits["ref_road_classes"])]
    findings = []
    for road_class, group in ref.groupby("clase", sort=True):
        missing = shapely.union_all(group.geometry.to_numpy()).intersection(area)
        missing = missing.difference(covered)
        if missing.is_empty:
            continue
        if missing.geom_type == "MultiLineString":
            missing = shapely.line_merge(missing)
        for part in shapely.get_parts(missing):
            if part.length <= limits["road_min_missing_m"]:
                continue
            near = group[group.intersects(part.buffer(1))]
            wgs = gpd.GeoSeries([part], crs=crs).to_crs(4326).iloc[0]
            column = "osm_id" if "osm_id" in near.columns else "id"
            evidence = {
                "longitud_m": round(part.length, 1),
                "clase": str(road_class),
                "ids_referencia": [str(v) for v in near.get(column, [])],
                "fecha_referencia": str(near["fecha_referencia"].iloc[0])
                if "fecha_referencia" in near.columns and not near.empty
                else "no declarada",
                "tolerancia_m": limits["road_match_tol_m"],
            }
            finding = make_finding(
                config, "COM-001", "completeness", "access_roads", "",
                "Candidata a omisión de vía: confirmar en el terreno o con otra fuente",
                evidence,
                geometry=wgs,
                location=wgs.interpolate(0.5, normalized=True),
                detector="diff", confidence=0.5, confidence_basis="uncalibrated",
            )
            if road_class not in PRINCIPAL:
                finding = finding.model_copy(
                    update={"severity": type(finding.severity)("minor")}
                )
            findings.append(finding)
    return findings, omitted
