"""Tests de Finding y MapBundle."""

import json
from dataclasses import FrozenInstanceError

import pytest
from pydantic import ValidationError
from shapely.geometry import Point

from src.findings.model import Finding, MapBundle


def _finding(**changes) -> Finding:
    data = {
        "rule_id": "GEO-001",
        "category": "geometry",
        "severity": "major",
        "layer_role": "land_use",
        "source_layer": "land_use",
        "feature_id": "1",
        "evidence": {"reason": "prueba"},
        "location": Point(1, 2),
        "geometry": Point(1, 2),
    }
    return Finding(**(data | changes))


def test_same_input_gives_same_output():
    assert _finding().to_json() == _finding().to_json()


def test_id_changes_with_feature():
    assert _finding().finding_id != _finding(feature_id="2").finding_id


def test_evidence_is_required():
    with pytest.raises(ValidationError):
        _finding(evidence={})


def test_json_serializes_geometry():
    data = json.loads(_finding().to_json())
    assert data["geometry"] == {"type": "Point", "coordinates": [1.0, 2.0]}


def test_geojson_geometry_is_an_object():
    feature = _finding(geometry=None).to_geojson()
    assert feature["geometry"]["type"] == "Point"
    assert "geometry" not in feature["properties"]
    json.dumps(feature)


def test_csv_evidence_is_json():
    assert json.loads(_finding().to_csv_row()["evidence"]) == {"reason": "prueba"}


def test_map_bundle_layers_by_role():
    bundle = MapBundle(
        capas={"a": 1, "b": 2},
        roles={"a": "land_use", "b": "land_use"},
        crs_original={},
    )
    assert bundle.get_layers("land_use") == {"a": 1, "b": 2}
    assert not bundle.has_layer("hydrography")


def test_map_bundle_is_frozen():
    bundle = MapBundle(capas={}, roles={}, crs_original={})
    with pytest.raises(FrozenInstanceError):
        bundle.synthetic = True
