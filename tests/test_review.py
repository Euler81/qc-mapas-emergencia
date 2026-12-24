"""Tests de consolidación, cobertura, veredicto, informes, determinismo y no modificación."""

import csv
import json
from pathlib import Path

import geopandas as gpd
import pytest
from shapely.geometry import box

from src.findings.consolidate import consolidate
from src.findings.model import Finding
from src.io.loader import compute_hash
from src.reporting.report import write_reports
from src.review import review_map
from src.verdict import decide

ERRORS = Path("data/sample/synthetic_map_errors.gpkg")
DATE = "2026-12-24T00:00:00+00:00"
OK = [{"rol": "land_use", "capa": "a", "estado": "analizada", "detalle": ""}]
GAP = [{"rol": "land_use", "capa": "a", "estado": "parcial", "detalle": "falta un campo"}]


def _finding(severity, feature="1", status="open"):
    return Finding(
        rule_id="GEO-001", category="geometry", severity=severity, layer_role="land_use",
        source_layer="a", feature_id=feature, evidence={"x": 1}, review_status=status,
    )


@pytest.mark.parametrize(
    ("findings", "rows", "expected"),
    [
        ([_finding("critical")], GAP, "RECHAZADO"),
        ([_finding("major")], GAP, "INCOMPLETO"),
        ([_finding("major")], OK, "CON_OBSERVACIONES"),
        ([_finding("minor", str(i)) for i in range(10)], OK, "CON_OBSERVACIONES"),
        ([_finding("minor")], OK, "ACEPTABLE"),
        ([], OK, "ACEPTABLE"),
        ([], GAP, "INCOMPLETO"),
        ([_finding("critical", status="dismissed")], OK, "ACEPTABLE"),
        ([_finding("critical", status="accepted")], OK, "RECHAZADO"),
    ],
)
def test_verdict_precedence(findings, rows, expected):
    assert decide(findings, rows, 10).estado == expected


def test_consolidate_removes_repeated_and_orders_by_severity():
    result = consolidate([_finding("minor", "2"), _finding("critical"), _finding("critical")])
    assert [f.severity.value for f in result] == ["critical", "minor"]


def _write(path, layers, crs="EPSG:4326"):
    for name, data in layers.items():
        gdf = gpd.GeoDataFrame(data, geometry=[box(-58.5, -34.6, -58.49, -34.59)], crs=crs)
        gdf.to_file(path, layer=name, driver="GPKG")


def test_missing_required_layers_is_incomplete(tmp_path):
    path = tmp_path / "solo_uso.gpkg"
    _write(path, {"land_use": {"id": [1], "nombre": ["a"]}})
    result = review_map(path)
    assert result["veredicto"]["estado"] == "INCOMPLETO"
    assert any(r["detalle"] == "capa requerida ausente" for r in result["cobertura"])


def test_layer_without_crs_is_not_analyzed(tmp_path):
    path = tmp_path / "land_use.shp"
    data = {"id": [1], "nombre": ["a"]}
    with pytest.warns(UserWarning):
        gpd.GeoDataFrame(data, geometry=[box(0, 0, 1, 1)]).to_file(path)
    result = review_map(path)
    assert result["cobertura"][0]["estado"] == "no_analizada"
    assert result["veredicto"]["estado"] == "RECHAZADO"
    write_reports(result, tmp_path / "out")


def test_reports_and_inputs_untouched(tmp_path):
    before = compute_hash(ERRORS)
    target = write_reports(review_map(ERRORS, reviewed_at=DATE), tmp_path)
    assert compute_hash(ERRORS) == before
    data = json.loads((target / "findings.json").read_text(encoding="utf-8"))
    assert data["veredicto"]["estado"] == "RECHAZADO"
    geo = json.loads((target / "findings.geojson").read_text(encoding="utf-8"))
    with open(target / "findings.csv", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == len(geo["features"]) == len(data["hallazgos"]) > 0
    html = (target / "report.html").read_text(encoding="utf-8")
    assert "RECHAZADO" in html
    assert "DATOS SINTÉTICOS" in html


def test_same_input_gives_identical_reports(tmp_path):
    first = write_reports(review_map(ERRORS, reviewed_at=DATE), tmp_path / "a")
    second = write_reports(review_map(ERRORS, reviewed_at=DATE), tmp_path / "b")
    for name in ("findings.json", "findings.geojson", "findings.csv", "report.html"):
        assert (first / name).read_bytes() == (second / name).read_bytes()


def test_html_escapes_text_from_the_map(tmp_path):
    result = review_map(ERRORS, reviewed_at=DATE)
    result["omitidos"] = {"X": "<script>alert(1)</script>"}
    html = (write_reports(result, tmp_path) / "report.html").read_text(encoding="utf-8")
    assert "<script>" not in html
