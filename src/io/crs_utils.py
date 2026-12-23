"""Utilidades de CRS y operaciones métricas para mapas de emergencia.

Provee:
- estimate_utm_crs: CRS UTM local para operaciones métricas
- CRS de fallback para áreas cuando cruza varias zonas UTM
- Funciones métricas (buffer, área) en metros, nunca en grados
"""

from __future__ import annotations

from typing import Any

import geopandas as gpd
from shapely.geometry import Point


def estimate_utm_crs(gdf: gpd.GeoDataFrame) -> str:
    """Estimar CRS UTM local para un GeoDataFrame.

    Usa GeoDataFrame.estimate_utm_crs(). Si la extensión cruza varias zonas
    UTM (> ~6° de longitud), retorna el fallback EPSG:6933.

    Args:
        gdf: GeoDataFrame con CRS definido.

    Returns:
        String del CRS UTM estimado o el fallback EPSG:6933.
    """
    if gdf.crs is None:
        raise ValueError("GeoDataFrame no tiene CRS definido")

    utm_crs = gdf.estimate_utm_crs()

    # Verificar si la extensión cruza más de una zona UTM
    bounds = gdf.total_bounds  # minx, miny, maxx, maxy
    lon_range = bounds[2] - bounds[0]  # grados de longitud

    if lon_range > 6.0:
        return "EPSG:6933"

    return utm_crs.to_epsg() and f"EPSG:{utm_crs.to_epsg()}" or str(utm_crs)


def get_projected_crs(gdf: gpd.GeoDataFrame) -> str:
    """Obtener un CRS proyectado para operaciones métricas.

    Intenta estimar UTM local; si falla o no hay CRS, retorna el fallback
    EPSG:6933 (Mollweide, área equivalente global).

    Args:
        gdf: GeoDataFrame (puede tener CRS o no).

    Returns:
        String del CRS proyectado.
    """
    if gdf.crs is None:
        return "EPSG:6933"
    try:
        return estimate_utm_crs(gdf)
    except Exception:  # noqa: BLE001 - fallback to EPSG:6933 on error
        return "EPSG:6933"


def buffer_meters(geom, distance_m: float, gdf: gpd.GeoDataFrame | None = None) -> Any:
    """Crear un buffer en metros sobre una geometría.

    Reproyecta a CRS proyectado local, aplica el buffer, y vuelve al CRS
    original si se provee.

    Args:
        geom: Geometría shapely.
        distance_m: Distancia del buffer en metros.
        gdf: GeoDataFrame original para inferir CRS (opcional).

    Returns:
        Geometría con buffer aplicado en CRS original.
    """
    import pyproj
    from shapely.ops import transform

    if gdf is not None and gdf.crs is not None:
        src_crs = gdf.crs
        dst_crs = get_projected_crs(gdf)
    else:
        src_crs = "EPSG:4326"
        dst_crs = "EPSG:6933"

    project = pyproj.Transformer.from_crs(src_crs, dst_crs, always_xy=True).transform
    geom_proj = transform(project, geom)
    geom_buffered = geom_proj.buffer(distance_m)

    project_back = pyproj.Transformer.from_crs(dst_crs, src_crs, always_xy=True).transform
    return transform(project_back, geom_buffered)


def area_m2(geom, gdf: gpd.GeoDataFrame | None = None) -> float:
    """Calcular el área de una geometría en metros cuadrados.

    Reproyecta a CRS proyectado local antes de calcular.

    Args:
        geom: Geometría shapely.
        gdf: GeoDataFrame original para inferir CRS (opcional).

    Returns:
        Área en metros cuadrados.
    """
    import pyproj
    from shapely.ops import transform

    if gdf is not None and gdf.crs is not None:
        src_crs = gdf.crs
        dst_crs = get_projected_crs(gdf)
    else:
        src_crs = "EPSG:4326"
        dst_crs = "EPSG:6933"

    project = pyproj.Transformer.from_crs(src_crs, dst_crs, always_xy=True).transform
    geom_proj = transform(project, geom)
    return geom_proj.area


def distance_m(geom_a, geom_b, gdf: gpd.GeoDataFrame | None = None) -> float:
    """Calcular distancia geodésica en metros entre dos geometrías.

    Args:
        geom_a: Primera geometría shapely.
        geom_b: Segunda geometría shapely.
        gdf: GeoDataFrame original para inferir CRS (opcional).

    Returns:
        Distancia en metros.
    """
    import pyproj
    from shapely.ops import transform

    if gdf is not None and gdf.crs is not None:
        src_crs = gdf.crs
        dst_crs = get_projected_crs(gdf)
    else:
        src_crs = "EPSG:4326"
        dst_crs = "EPSG:6933"

    project = pyproj.Transformer.from_crs(src_crs, dst_crs, always_xy=True).transform
    geom_a_proj = transform(project, geom_a)
    geom_b_proj = transform(project, geom_b)
    return geom_a_proj.distance(geom_b_proj)


def centroid_wgs84(geom) -> Point:
    """Calcular el centroide de una geometría en EPSG:4326."""
    import pyproj
    from shapely.ops import transform

    project = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:4326", always_xy=True).transform
    return transform(project, geom).centroid