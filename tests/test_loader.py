"""Tests del cargador de mapas."""

import hashlib
from pathlib import Path

import geopandas as gpd
import pytest
from shapely.geometry import Point

from src.io.loader import compute_hash, detect_crs, load_map_bundle


def _points(crs: str | None = "EPSG:4326") -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame({"geometry": [Point(0, 0)]}, crs=crs)


def test_compute_hash(tmp_path):
    path = tmp_path / "a.bin"
    path.write_bytes(b"uno")
    assert compute_hash(path) == hashlib.sha256(b"uno").hexdigest()


def test_compute_hash_different_content(tmp_path):
    a, b = tmp_path / "a.bin", tmp_path / "b.bin"
    a.write_bytes(b"uno")
    b.write_bytes(b"dos")
    assert compute_hash(a) != compute_hash(b)


def test_detect_crs():
    assert detect_crs(_points()) == "EPSG:4326"
    assert detect_crs(_points(None)) == "unknown"


def test_load_gpkg_reads_every_layer(tmp_path):
    path = tmp_path / "map.gpkg"
    names = ["fire_perimeter", "access_roads", "infrastructure"]
    for name in names:
        _points().to_file(path, layer=name, driver="GPKG")
    bundle = load_map_bundle(path)
    assert sorted(bundle["layers"]) == sorted(names)
    assert all(bundle["roles"][name] == name for name in names)
    assert bundle["has_required_roles"] is True


def test_load_missing_required_role(tmp_path):
    path = tmp_path / "map.gpkg"
    _points().to_file(path, layer="fire_perimeter", driver="GPKG")
    assert load_map_bundle(path)["has_required_roles"] is False


def test_load_sample_has_seven_layers():
    bundle = load_map_bundle(Path("data/sample/synthetic_map_clean.gpkg"))
    assert len(bundle["layers"]) == 7
    assert bundle["synthetic"] is True


def test_load_geojson(tmp_path):
    path = tmp_path / "access_roads.geojson"
    _points().to_file(path, driver="GeoJSON")
    bundle = load_map_bundle(path)
    assert bundle["crs_originales"] == {"access_roads": "EPSG:4326"}


def test_load_shapefile_hashes_sidecars(tmp_path):
    path = tmp_path / "infrastructure.shp"
    _points().to_file(path)
    bundle = load_map_bundle(path)
    assert bundle["roles"] == {"infrastructure": "infrastructure"}
    assert {"infrastructure.shp", "infrastructure.dbf", "infrastructure.prj"} <= set(
        bundle["hashes"]
    )


def test_load_file_without_crs(tmp_path):
    path = tmp_path / "flood_extent.shp"
    with pytest.warns(UserWarning):
        _points(None).to_file(path)
    bundle = load_map_bundle(path)
    assert bundle["crs_originales"] == {"flood_extent": "unknown"}
    assert bundle["layers"]["flood_extent"].crs is None
