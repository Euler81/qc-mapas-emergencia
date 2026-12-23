"""Generador de mapas sintéticos para datos de muestra.

Genera un GeoPackage limpio con las capas de los roles canónicos
definidos en ARCHITECTURE.md §2.2, marcado como `synthetic: true`.
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import yaml
from shapely.geometry import LineString, Point, Polygon


def _clean_gpkg(path: Path) -> None:
    """Eliminar archivo si existe."""
    if path.exists():
        path.unlink()


def generate_clean_map(output_dir: Path = Path("data/sample")) -> Path:
    """Generar mapa sintético limpio con las capas de roles canónicos.

    Returns:
        Ruta al archivo generado.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    gpkg_path = output_dir / "synthetic_map_clean.gpkg"
    _clean_gpkg(gpkg_path)

    crs = "EPSG:4326"
    base_lon = -58.5
    base_lat = -34.6

    # 1. fire_perimeter - Polígono
    fire_poly = Polygon([
        (base_lon - 0.02, base_lat - 0.02),
        (base_lon + 0.02, base_lat - 0.02),
        (base_lon + 0.02, base_lat + 0.02),
        (base_lon - 0.02, base_lat + 0.02),
    ])
    gdf_fire = gpd.GeoDataFrame(
        [{"id": 1, "nombre": "Perímetro Incendio 1", "sintetico": True}],
        geometry=[fire_poly],
        crs=crs,
    )
    gdf_fire.to_file(gpkg_path, layer="fire_perimeter", driver="GPKG")

    # 2. flood_extent - Polígono
    flood_poly = Polygon([
        (base_lon - 0.01, base_lat - 0.01),
        (base_lon + 0.01, base_lat - 0.01),
        (base_lon + 0.01, base_lat + 0.01),
        (base_lon - 0.01, base_lat + 0.01),
    ])
    gdf_flood = gpd.GeoDataFrame(
        [{"id": 1, "nombre": "Zona Inundación 1", "sintetico": True}],
        geometry=[flood_poly],
        crs=crs,
    )
    gdf_flood.to_file(gpkg_path, layer="flood_extent", driver="GPKG")

    # 3. critical_areas - Polígono
    crit_poly = Polygon([
        (base_lon - 0.005, base_lat - 0.005),
        (base_lon + 0.005, base_lat - 0.005),
        (base_lon + 0.005, base_lat + 0.005),
        (base_lon - 0.005, base_lat + 0.005),
    ])
    gdf_crit = gpd.GeoDataFrame(
        [{"id": 1, "nombre": "Área Crítica 1", "sintetico": True}],
        geometry=[crit_poly],
        crs=crs,
    )
    gdf_crit.to_file(gpkg_path, layer="critical_areas", driver="GPKG")

    # 4. access_roads - Línea
    road_line = LineString([
        (base_lon - 0.03, base_lat),
        (base_lon + 0.03, base_lat),
    ])
    gdf_roads = gpd.GeoDataFrame(
        [{"id": 1, "nombre": "Ruta Principal 1", "transit_status": "passable", "sintetico": True}],
        geometry=[road_line],
        crs=crs,
    )
    gdf_roads.to_file(gpkg_path, layer="access_roads", driver="GPKG")

    # 5. hydrography - Línea / polígono
    hydro_line = LineString([
        (base_lon - 0.02, base_lat - 0.015),
        (base_lon + 0.02, base_lat - 0.015),
    ])
    gdf_hydro = gpd.GeoDataFrame(
        [{"id": 1, "nombre": "Río 1", "sintetico": True}],
        geometry=[hydro_line],
        crs=crs,
    )
    gdf_hydro.to_file(gpkg_path, layer="hydrography", driver="GPKG")

    # 6. land_use - Polígono
    land_poly = Polygon([
        (base_lon - 0.015, base_lat - 0.015),
        (base_lon + 0.015, base_lat - 0.015),
        (base_lon + 0.015, base_lat + 0.015),
        (base_lon - 0.015, base_lat + 0.015),
    ])
    gdf_land = gpd.GeoDataFrame(
        [{"id": 1, "nombre": "Uso Suelo 1", "sintetico": True}],
        geometry=[land_poly],
        crs=crs,
    )
    gdf_land.to_file(gpkg_path, layer="land_use", driver="GPKG")

    # 7. infrastructure - Punto
    infra_point = Point(base_lon, base_lat)
    gdf_infra = gpd.GeoDataFrame(
        [{"id": 1, "nombre": "Hospital Central", "risk_status": "at_risk", "sintetico": True}],
        geometry=[infra_point],
        crs=crs,
    )
    gdf_infra.to_file(gpkg_path, layer="infrastructure", driver="GPKG")

    # 8. metadata.yaml
    metadata = {
        "synthetic": True,
        "nombre": "Mapa sintético de muestra",
        "descripcion": "Mapa generado sintéticamente para pruebas de control de calidad",
        "crs": crs,
        "fecha_creacion": "2026-12-23",
        "capas": [
            "fire_perimeter", "flood_extent", "critical_areas",
            "access_roads", "hydrography", "land_use", "infrastructure"
        ],
        "area_total_m2": 0.0,
    }
    metadata_path = output_dir / "metadata.yaml"
    with open(metadata_path, "w", encoding="utf-8") as f:
        yaml.dump(metadata, f, allow_unicode=True, default_flow_style=False)

    return gpkg_path


def generate_map_with_errors(output_dir: Path = Path("data/sample")) -> Path:
    """Generar mapa sintético con errores inyectados para pruebas.

    Returns:
        Ruta al archivo generado.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    gpkg_path = output_dir / "synthetic_map_errors.gpkg"
    _clean_gpkg(gpkg_path)

    crs = "EPSG:4326"
    base_lon = -58.5
    base_lat = -34.6

    # fire_perimeter con geometría inválida (autointersección)
    fire_poly_invalid = Polygon([
        (base_lon - 0.02, base_lat - 0.02),
        (base_lon + 0.02, base_lat + 0.02),
        (base_lon + 0.02, base_lat - 0.02),
        (base_lon - 0.02, base_lat + 0.02),
    ])
    gdf_fire = gpd.GeoDataFrame(
        [{"id": 1, "nombre": "Perímetro Incendio Inválido", "sintetico": True}],
        geometry=[fire_poly_invalid],
        crs=crs,
    )
    gdf_fire.to_file(gpkg_path, layer="fire_perimeter", driver="GPKG")

    # flood_extent válido
    flood_poly = Polygon([
        (base_lon - 0.01, base_lat - 0.01),
        (base_lon + 0.01, base_lat - 0.01),
        (base_lon + 0.01, base_lat + 0.01),
        (base_lon - 0.01, base_lat + 0.01),
    ])
    gdf_flood = gpd.GeoDataFrame(
        [{"id": 1, "nombre": "Zona Inundación 1", "sintetico": True}],
        geometry=[flood_poly],
        crs=crs,
    )
    gdf_flood.to_file(gpkg_path, layer="flood_extent", driver="GPKG")

    # critical_areas
    crit_poly = Polygon([
        (base_lon - 0.005, base_lat - 0.005),
        (base_lon + 0.005, base_lat - 0.005),
        (base_lon + 0.005, base_lat + 0.005),
        (base_lon - 0.005, base_lat + 0.005),
    ])
    gdf_crit = gpd.GeoDataFrame(
        [{"id": 1, "nombre": "Área Crítica 1", "sintetico": True}],
        geometry=[crit_poly],
        crs=crs,
    )
    gdf_crit.to_file(gpkg_path, layer="critical_areas", driver="GPKG")

    # access_roads con transit_status passable que intersecta inundación
    road_line = LineString([
        (base_lon - 0.03, base_lat),
        (base_lon + 0.03, base_lat),
    ])
    gdf_roads = gpd.GeoDataFrame(
        [{"id": 1, "nombre": "Ruta Principal 1", "transit_status": "passable", "sintetico": True}],
        geometry=[road_line],
        crs=crs,
    )
    gdf_roads.to_file(gpkg_path, layer="access_roads", driver="GPKG")

    # hydrography
    hydro_line = LineString([
        (base_lon - 0.02, base_lat - 0.015),
        (base_lon + 0.02, base_lat - 0.015),
    ])
    gdf_hydro = gpd.GeoDataFrame(
        [{"id": 1, "nombre": "Río 1", "sintetico": True}],
        geometry=[hydro_line],
        crs=crs,
    )
    gdf_hydro.to_file(gpkg_path, layer="hydrography", driver="GPKG")

    # land_use
    land_poly = Polygon([
        (base_lon - 0.015, base_lat - 0.015),
        (base_lon + 0.015, base_lat - 0.015),
        (base_lon + 0.015, base_lat + 0.015),
        (base_lon - 0.015, base_lat + 0.015),
    ])
    gdf_land = gpd.GeoDataFrame(
        [{"id": 1, "nombre": "Uso Suelo 1", "sintetico": True}],
        geometry=[land_poly],
        crs=crs,
    )
    gdf_land.to_file(gpkg_path, layer="land_use", driver="GPKG")

    # infrastructure sin risk_status (at_risk faltante)
    infra_point = Point(base_lon, base_lat)
    gdf_infra = gpd.GeoDataFrame(
        [{"id": 1, "nombre": "Hospital Central", "sintetico": True}],
        geometry=[infra_point],
        crs=crs,
    )
    gdf_infra.to_file(gpkg_path, layer="infrastructure", driver="GPKG")

    # metadata.yaml
    metadata = {
        "synthetic": True,
        "nombre": "Mapa sintético con errores",
        "descripcion": "Mapa generado sintéticamente con errores inyectados para pruebas",
        "crs": crs,
        "fecha_creacion": "2026-12-23",
        "capas": [
            "fire_perimeter", "flood_extent", "critical_areas",
            "access_roads", "hydrography", "land_use", "infrastructure"
        ],
    }
    metadata_path = output_dir / "metadata.yaml"
    with open(metadata_path, "w", encoding="utf-8") as f:
        yaml.dump(metadata, f, allow_unicode=True, default_flow_style=False)

    return gpkg_path


def generate_reference_roads(output_dir: Path = Path("data/sample")) -> Path:
    """Generar referencia de vías sintética para COM-001."""
    output_dir.mkdir(parents=True, exist_ok=True)
    gpkg_path = output_dir / "reference_roads.gpkg"
    _clean_gpkg(gpkg_path)

    crs = "EPSG:4326"
    base_lon = -58.5
    base_lat = -34.6

    road_line = LineString([
        (base_lon - 0.04, base_lat + 0.03),
        (base_lon + 0.04, base_lat + 0.03),
    ])
    gdf_ref = gpd.GeoDataFrame(
        [{"id": 100, "nombre": "Ruta Referencia 1", "clase": "primary", "sintetico": True}],
        geometry=[road_line],
        crs=crs,
    )
    gdf_ref.to_file(gpkg_path, layer="reference_roads", driver="GPKG")

    return gpkg_path


if __name__ == "__main__":
    import sys
    output_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/sample")
    clean = generate_clean_map(output_dir)
    errors = generate_map_with_errors(output_dir)
    ref = generate_reference_roads(output_dir)
    print(f"Mapa limpio: {clean}")
    print(f"Mapa con errores: {errors}")
    print(f"Referencia vías: {ref}")