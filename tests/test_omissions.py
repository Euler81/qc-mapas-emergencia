"""COM-001 y descarga de referencia. Sin red."""

from pathlib import Path

import geopandas as gpd
import pytest
from shapely.geometry import LineString, box

from src.checks.omissions import check_omitted_roads
from src.config import load_rules
from src.findings.model import MapBundle
from src.reference import osm
from src.review import review_map

CONFIG = load_rules()
FULL = LineString([(-58.53, -34.6), (-58.47, -34.6)])
HALF = LineString([(-58.53, -34.6), (-58.50, -34.6)])


def _bundle(road, road_class="primary", reference=True) -> MapBundle:
    ref = gpd.GeoDataFrame({"id": [7], "clase": [road_class]}, geometry=[FULL], crs=4326)
    return MapBundle(
        capas={
            "access_roads": gpd.GeoDataFrame(geometry=[road], crs=4326),
            "flood_extent": gpd.GeoDataFrame(
                geometry=[box(-58.51, -34.61, -58.49, -34.59)], crs=4326
            ),
        },
        roles={"access_roads": "access_roads", "flood_extent": "flood_extent"},
        crs_original={},
        referencia=ref if reference else None,
    )


def test_missing_stretch_is_a_candidate():
    findings, _ = check_omitted_roads(_bundle(HALF), CONFIG)
    assert len(findings) == 1
    assert 2600 < findings[0].evidence["longitud_m"] < 2800
    assert findings[0].severity == "major"
    assert findings[0].evidence["ids_referencia"] == ["7"]


def test_complete_road_and_other_classes():
    assert check_omitted_roads(_bundle(FULL), CONFIG)[0] == []
    assert check_omitted_roads(_bundle(HALF, "tertiary"), CONFIG)[0][0].severity == "minor"
    assert check_omitted_roads(_bundle(HALF, "footway"), CONFIG)[0] == []


def test_without_reference_it_is_omitted():
    _, omitted = check_omitted_roads(_bundle(HALF, reference=False), CONFIG)
    assert "COM-001" in omitted


def test_samples():
    clean = review_map(Path("data/sample/synthetic_map_clean.gpkg"))
    errors = review_map(Path("data/sample/synthetic_map_errors.gpkg"))
    assert clean["veredicto"]["estado"] == "ACEPTABLE"
    assert [f.rule_id for f in errors["hallazgos"]].count("COM-001") == 1


def test_fetch_roads_with_fake_server(tmp_path, monkeypatch):
    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            points = [{"lon": -58.5, "lat": -34.6}, {"lon": -58.49, "lat": -34.6}]
            return {"elements": [{"id": 1, "tags": {"highway": "primary"}, "geometry": points}]}

    monkeypatch.setattr(osm.requests, "post", lambda *a, **k: Response())
    target = osm.fetch_roads(Path("data/sample/synthetic_map_clean.gpkg"), tmp_path)
    assert list(gpd.read_file(target)["clase"]) == ["primary"]


def test_fetch_needs_a_threat(tmp_path):
    path = tmp_path / "land_use.geojson"
    gpd.GeoDataFrame(geometry=[box(0, 0, 1, 1)], crs=4326).to_file(path)
    with pytest.raises(ValueError, match="amenazas"):
        osm.bounding_box(path, 5)
