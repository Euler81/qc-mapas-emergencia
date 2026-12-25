"""Descarga de vías de OpenStreetMap (Overpass). © colaboradores de OpenStreetMap, ODbL."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import geopandas as gpd
import requests
from shapely.geometry import LineString

from src.config import get_env, load_rules
from src.io.loader import load_map_bundle

DEFAULT_URL = "https://overpass-api.de/api/interpreter"
THREATS = ("fire_perimeter", "flood_extent")


def bounding_box(path: Path, buffer_km: float) -> tuple[float, float, float, float]:
    """(sur, oeste, norte, este) de las amenazas, ampliado en `buffer_km`."""
    bundle = load_map_bundle(path)
    bounds = [
        gdf.to_crs(4326).total_bounds
        for role in THREATS
        for gdf in bundle.get_layers(role).values()
        if gdf.crs is not None and not gdf.empty
    ]
    if not bounds:
        raise ValueError("el mapa no tiene amenazas con CRS para delimitar la búsqueda")
    margin = buffer_km / 100  # margen en grados, holgado: el recorte exacto es métrico
    return (
        min(b[1] for b in bounds) - margin,
        min(b[0] for b in bounds) - margin,
        max(b[3] for b in bounds) + margin,
        max(b[2] for b in bounds) + margin,
    )


def fetch_roads(path: Path, out_dir: Path = Path("data/reference")) -> Path:
    """Consultar Overpass y guardar la referencia. Envía solo el rectángulo de búsqueda."""
    limits = load_rules()["thresholds"]
    south, west, north, east = bounding_box(path, limits["road_check_buffer_km"])
    classes = "|".join(limits["ref_road_classes"])
    query = (
        f'[out:json][timeout:90];way["highway"~"^({classes})$"]'
        f"({south},{west},{north},{east});out geom;"
    )
    response = requests.post(
        get_env("OVERPASS_URL") or DEFAULT_URL,
        data={"data": query},
        headers={"User-Agent": "qc-mapas-emergencia/0.1"},
        timeout=120,
    )
    response.raise_for_status()
    today = datetime.now(UTC).date().isoformat()
    rows = [
        {
            "osm_id": way["id"],
            "clase": way["tags"]["highway"],
            "fecha_referencia": today,
            "geometry": LineString([(p["lon"], p["lat"]) for p in way["geometry"]]),
        }
        for way in response.json()["elements"]
        if len(way.get("geometry", [])) > 1
    ]
    if not rows:
        raise ValueError("OpenStreetMap no devolvió vías para esa zona")
    target = Path(out_dir) / f"{Path(path).stem}_osm.gpkg"
    target.parent.mkdir(parents=True, exist_ok=True)
    gpd.GeoDataFrame(rows, crs="EPSG:4326").to_file(target, driver="GPKG")
    return target
