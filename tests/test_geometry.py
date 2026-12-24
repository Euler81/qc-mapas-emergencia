"""Tests de GEO-001 a GEO-009: cada regla con un caso que dispara y otro que no."""

from pathlib import Path

import geopandas as gpd
import pytest
from shapely.geometry import LineString, Point, Polygon, box

from src.checks.geometry import CHECKS, run_geometry_checks
from src.config import load_rules
from src.findings.model import MapBundle
from src.io.loader import load_map_bundle

CONFIG = load_rules()
# Cuadrado de unos 100 m en el área de Buenos Aires.
SQUARE = box(-58.500, -34.600, -58.499, -34.599)
EXTENT = [-58.6, -34.7, -58.4, -34.5]
BOWTIE = Polygon([(-58.5, -34.6), (-58.499, -34.599), (-58.499, -34.6), (-58.5, -34.599)])
# Agujero fuera del contorno: inválido, pero no es una autointersección.
HOLE_OUTSIDE = Polygon(
    SQUARE.exterior.coords,
    [list(box(-58.49, -34.59, -58.489, -34.589).exterior.coords)],
)


def _bundle(geoms, role="land_use", crs="EPSG:4326", extent=None) -> MapBundle:
    return MapBundle(
        capas={"capa": gpd.GeoDataFrame(geometry=geoms, crs=crs)},
        roles={"capa": role},
        crs_original={},
        metadatos={"extent": extent} if extent else {},
    )


def _run(rule_id, geoms, **kwargs):
    return CHECKS[rule_id](_bundle(geoms, **kwargs), CONFIG)


CASES = [
    ("GEO-001", [HOLE_OUTSIDE], [SQUARE], {}),
    ("GEO-002", [BOWTIE], [SQUARE], {}),
    ("GEO-003", [Polygon()], [SQUARE], {}),
    ("GEO-003", [None, SQUARE], [SQUARE], {}),
    ("GEO-004", [box(-58.5, -34.6, -58.499999, -34.599999)], [SQUARE], {}),
    ("GEO-005", [SQUARE, SQUARE], [SQUARE], {}),
    (
        "GEO-005",
        [LineString([(-58.5, -34.6), (-58.5, -34.6), (-58.4, -34.6)])],
        [LineString([(-58.5, -34.6), (-58.4, -34.6)])],
        {},
    ),
    (
        "GEO-006",
        [SQUARE, box(-58.4995, -34.600, -58.498, -34.599)],
        [SQUARE, box(-58.499, -34.600, -58.498, -34.599)],
        {},
    ),
    ("GEO-007", [Point(-60, -36)], [SQUARE], {"extent": EXTENT}),
    ("GEO-008", [Point(-34.6, -58.5)], [Point(-58.5, -34.6)], {"extent": EXTENT}),
    ("GEO-008", [Point(-34.6, -100)], [Point(-100, -34.6)], {}),
    ("GEO-009", [Point(500000, 6000000)], [SQUARE], {}),
]


@pytest.mark.parametrize(("rule_id", "bad", "good", "kwargs"), CASES)
def test_rule(rule_id, bad, good, kwargs):
    findings = _run(rule_id, bad, **kwargs)
    assert [f.rule_id for f in findings] == [rule_id]
    assert findings[0].evidence
    assert _run(rule_id, good, **kwargs) == []


def test_self_intersection_is_not_reported_twice():
    assert _run("GEO-001", [BOWTIE]) == []


def test_severity_depends_on_layer():
    assert _run("GEO-002", [BOWTIE], role="flood_extent")[0].severity == "critical"
    assert _run("GEO-002", [BOWTIE], role="land_use")[0].severity == "major"


def test_missing_crs():
    findings, omitted = run_geometry_checks(_bundle([SQUARE], crs=None), CONFIG)
    assert [f.rule_id for f in findings] == ["GEO-009"]
    assert "métricos:capa" in omitted
    assert "GEO-007" in omitted


def test_projected_crs_gives_locations_in_wgs84():
    projected = gpd.GeoSeries([BOWTIE], crs=4326).to_crs(32721)
    finding = _run("GEO-002", list(projected), crs=projected.crs)[0]
    assert -59 < finding.location.x < -58


def test_clean_sample_has_no_geometry_findings():
    bundle = load_map_bundle(Path("data/sample/synthetic_map_clean.gpkg"))
    findings, _ = run_geometry_checks(bundle, CONFIG)
    assert findings == []
