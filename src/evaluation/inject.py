"""Errores conocidos para inyectar en un mapa limpio.

`development` son los tipos previstos al diseñar las reglas (ARCHITECTURE.md §7).
`heldout` son variantes que las reglas no contemplaron a propósito: miden el límite.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import geopandas as gpd
import pandas as pd
import shapely
from shapely.geometry import LineString, Polygon, box

Layers = dict[str, gpd.GeoDataFrame]


@dataclass(frozen=True)
class Injection:
    name: str
    group: str
    category: str
    rule: str
    layer: str
    apply: Callable[[Layers], None]


def _set_geometry(layers: Layers, name: str, geom: object) -> None:
    layers[name].loc[0, "geometry"] = geom


def _set_value(layers: Layers, name: str, column: str, value: object) -> None:
    layers[name][column] = layers[name][column].astype(object)
    layers[name].loc[0, column] = value


def _add(layers: Layers, name: str, geom: object, new_id: int = 2) -> None:
    row = layers[name].iloc[[0]].copy()
    row["id"] = new_id
    row["geometry"] = [geom]
    layers[name] = pd.concat([layers[name], row], ignore_index=True)


def _geom(layers: Layers, name: str) -> shapely.Geometry:
    return layers[name].geometry.iloc[0]


def _bowtie(layers: Layers) -> None:
    w, s, e, n = _geom(layers, "fire_perimeter").bounds
    _set_geometry(layers, "fire_perimeter", Polygon([(w, s), (e, n), (e, s), (w, n)]))


def _empty(layers: Layers) -> None:
    _set_geometry(layers, "land_use", Polygon())


def _sliver(layers: Layers) -> None:
    w, _, _, n = _geom(layers, "land_use").bounds
    _add(layers, "land_use", box(w - 0.01, n + 0.01, w - 0.0099999, n + 0.0100001))


def _duplicate(layers: Layers) -> None:
    _add(layers, "land_use", _geom(layers, "land_use"))


def _overlap(layers: Layers) -> None:
    _add(layers, "land_use", shapely.affinity.translate(_geom(layers, "land_use"), 0.002))


def _drop_crs(layers: Layers) -> None:
    layers["hydrography"] = layers["hydrography"].set_crs(None, allow_override=True)


def _bad_category(layers: Layers) -> None:
    _set_value(layers, "access_roads", "transit_status", "abierta")


def _null_required(layers: Layers) -> None:
    _set_value(layers, "infrastructure", "nombre", None)


def _wrong_type(layers: Layers) -> None:
    _set_value(layers, "land_use", "id", "uno")


def _duplicate_id(layers: Layers) -> None:
    w, s, e, n = _geom(layers, "critical_areas").bounds
    _add(layers, "critical_areas", box(e + 0.01, s, e + 0.01 + (e - w), n), new_id=1)


def _passable_in_flood(layers: Layers) -> None:
    _set_value(layers, "access_roads", "transit_status", "passable")


def _not_at_risk(layers: Layers) -> None:
    _set_value(layers, "infrastructure", "risk_status", "not_at_risk")


def _cut_road(layers: Layers) -> None:
    road = _geom(layers, "access_roads")
    half = shapely.ops.substring(road, 0, 0.6, normalized=True)
    _set_geometry(layers, "access_roads", LineString(half))


def _swap_latlon(layers: Layers) -> None:
    point = _geom(layers, "infrastructure")
    _set_geometry(layers, "infrastructure", shapely.Point(point.y, point.x))


def _near_duplicate(layers: Layers) -> None:
    _add(layers, "land_use", shapely.affinity.translate(_geom(layers, "land_use"), 1e-7))


def _blank_name(layers: Layers) -> None:
    _set_value(layers, "infrastructure", "nombre", "   ")


def _placeholder_name(layers: Layers) -> None:
    _set_value(layers, "infrastructure", "nombre", "sin datos")


def _small_cut(layers: Layers) -> None:
    road = _geom(layers, "access_roads")
    part = shapely.ops.substring(road, 0, 0.97, normalized=True)
    _set_geometry(layers, "access_roads", LineString(part))


DEV = "development"
HELD = "heldout"
INJECTIONS = [
    Injection("autointersección", DEV, "geometry", "GEO-002", "fire_perimeter", _bowtie),
    Injection("geometría vacía", DEV, "geometry", "GEO-003", "land_use", _empty),
    Injection("sliver", DEV, "geometry", "GEO-004", "land_use", _sliver),
    Injection("duplicado exacto", DEV, "geometry", "GEO-005", "land_use", _duplicate),
    Injection("solapamiento", DEV, "geometry", "GEO-006", "land_use", _overlap),
    Injection("pérdida de CRS", DEV, "geometry", "GEO-009", "hydrography", _drop_crs),
    Injection("categoría inválida", DEV, "attribute", "ATT-003", "access_roads", _bad_category),
    Injection("nulo obligatorio", DEV, "attribute", "ATT-002", "infrastructure", _null_required),
    Injection("tipo erróneo", DEV, "attribute", "ATT-004", "land_use", _wrong_type),
    Injection("id duplicado", DEV, "attribute", "ATT-005", "critical_areas", _duplicate_id),
    Injection("vía transitable inundada", DEV, "cross_layer", "XLY-001", "access_roads",
              _passable_in_flood),
    Injection("infraestructura mal clasificada", DEV, "cross_layer", "XLY-002",
              "infrastructure", _not_at_risk),
    Injection("vía omitida", DEV, "completeness", "COM-001", "access_roads", _cut_road),
    Injection("lat/lon invertidas sin extensión", HELD, "geometry", "GEO-008",
              "infrastructure", _swap_latlon),
    Injection("casi duplicado (1 cm)", HELD, "geometry", "GEO-005", "land_use", _near_duplicate),
    Injection("nombre en blanco", HELD, "attribute", "ATT-002", "infrastructure", _blank_name),
    Injection("nombre de relleno", HELD, "attribute", "ATT-002", "infrastructure",
              _placeholder_name),
    Injection("omisión corta (~165 m)", HELD, "completeness", "COM-001", "access_roads",
              _small_cut),
]
