"""Tests de XLY, COM-002, MET y propiedades geométricas."""

from pathlib import Path

import geopandas as gpd
from hypothesis import given, settings
from hypothesis import strategies as st
from shapely.geometry import LineString, Point, box

from src.checks.geometry import CHECKS as GEO
from src.checks.runner import SEVERITY_ORDER, run_all_checks
from src.config import load_rules
from src.findings.model import MapBundle
from src.io.loader import load_map_bundle

CONFIG = load_rules()
FLOOD = box(-58.50, -34.60, -58.49, -34.59)
INSIDE = Point(-58.495, -34.595)
OUTSIDE = Point(-58.40, -34.50)


def _bundle(layers: dict, metadata: dict | None = None, crs: str = "EPSG:4326") -> MapBundle:
    capas = {
        role: gpd.GeoDataFrame(data, geometry=geoms, crs=crs)
        for role, (geoms, data) in layers.items()
    }
    return MapBundle(
        capas=capas,
        roles={role: role for role in capas},
        crs_original={role: crs for role in capas},
        metadatos=metadata or {},
    )


def _found(rule_id, layers, metadata=None):
    findings, _ = run_all_checks(_bundle(layers, metadata), CONFIG)
    return [f for f in findings if f.rule_id == rule_id]


def _roads(status, line):
    return {
        "flood_extent": ([FLOOD], {"id": [1]}),
        "access_roads": ([line], {"id": [1], "transit_status": [status]}),
    }


def test_xly001_passable_road_in_flood():
    crossing = LineString([(-58.51, -34.595), (-58.48, -34.595)])
    far = LineString([(-58.41, -34.5), (-58.40, -34.5)])
    finding = _found("XLY-001", _roads("passable", crossing))[0]
    assert finding.evidence["longitud_afectada_m"] > 800
    assert _found("XLY-001", _roads("blocked", crossing)) == []
    assert _found("XLY-001", _roads("passable", far)) == []


def test_xly002_infrastructure_not_marked_at_risk():
    def layers(status, point):
        return {
            "flood_extent": ([FLOOD], {"id": [1]}),
            "infrastructure": ([point], {"id": [1], "risk_status": [status]}),
        }

    assert _found("XLY-002", layers("unknown", INSIDE))
    assert _found("XLY-002", layers("at_risk", INSIDE)) == []
    assert _found("XLY-002", layers("unknown", OUTSIDE)) == []


def test_xly003_threat_outside_area_of_interest():
    layers = {"flood_extent": ([FLOOD], {"id": [1]})}
    assert _found("XLY-003", layers, {"extent": [-60, -36, -59, -35]})
    assert _found("XLY-003", layers, {"extent": [-59, -35, -58, -34]}) == []


def test_com002_missing_required_layers():
    findings = _found("COM-002", {"land_use": ([FLOOD], {"id": [1]})})
    assert len(findings) == 3
    complete = {
        "flood_extent": ([FLOOD], {"id": [1]}),
        "access_roads": ([LineString([(0, 0), (1, 1)])], {"id": [1]}),
        "infrastructure": ([INSIDE], {"id": [1]}),
    }
    assert _found("COM-002", complete) == []


def test_met001_declared_crs():
    layers = {"flood_extent": ([FLOOD], {"id": [1]})}
    assert _found("MET-001", layers, {"crs": "EPSG:32721"})
    assert _found("MET-001", layers, {"crs": "EPSG:4326"}) == []
    assert _found("MET-001", layers, {"crs": "no existe"})


def test_met002_declared_area():
    layers = {"flood_extent": ([FLOOD], {"id": [1]})}
    wrong = _found("MET-002", layers, {"superficies_ha": {"flood_extent": 1}})
    real = wrong[0].evidence["calculada_ha"]
    assert 95 < real < 110
    assert _found("MET-002", layers, {"superficies_ha": {"flood_extent": real}}) == []


def test_met003_declared_dates():
    layers = {"flood_extent": ([FLOOD], {"id": [1]})}
    bad = {"fecha_creacion": "2026-12-01", "fecha_evento": "2026-12-02"}
    good = {"fecha_creacion": "2026-12-02", "fecha_evento": "2026-12-01"}
    assert _found("MET-003", layers, bad)
    assert _found("MET-003", layers, {"fecha_creacion": "ayer"})
    assert _found("MET-003", layers, good) == []


def test_missing_data_is_reported_as_omitted():
    _, omitted = run_all_checks(_bundle({"flood_extent": ([FLOOD], {"id": [1]})}), CONFIG)
    for rule in ("XLY-001", "XLY-002", "XLY-003", "MET-001", "MET-002", "MET-003"):
        assert rule in omitted


def test_findings_are_ordered_by_severity():
    bundle = load_map_bundle(Path("data/sample/synthetic_map_errors.gpkg"))
    findings, _ = run_all_checks(bundle, CONFIG)
    order = [SEVERITY_ORDER.index(f.severity) for f in findings]
    assert order == sorted(order)
    assert len({f.finding_id for f in findings}) == len(findings)


@settings(max_examples=30, deadline=None)
@given(
    x=st.floats(-70, -54),
    y=st.floats(-50, -23),
    size=st.floats(0.001, 0.5),
)
def test_valid_boxes_never_fire_validity_rules(x, y, size):
    bundle = _bundle({"land_use": ([box(x, y, x + size, y + size)], {"id": [1]})})
    for rule in ("GEO-001", "GEO-002", "GEO-003", "GEO-005"):
        assert GEO[rule](bundle, CONFIG) == []
