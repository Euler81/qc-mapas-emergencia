"""Tests de ATT-001 a ATT-006: cada regla con un caso que dispara y otro que no.

También incluye dos tests con mapas reales de muestra:
- el mapa limpio no produce hallazgos de atributos;
- el mapa con errores produce ATT-001 en infrastructure por risk_status ausente.
"""

from pathlib import Path

import geopandas as gpd
import pytest
from shapely.geometry import box

from src.checks.attributes import CHECKS, run_attribute_checks
from src.config import load_rules
from src.findings.model import MapBundle
from src.io.loader import load_map_bundle

CONFIG = load_rules()
SQUARE = box(-58.500, -34.600, -58.499, -34.599)
EXTENT = [-58.6, -34.7, -58.4, -34.5]


def _bundle(gdf: gpd.GeoDataFrame, role="land_use", metadatos=None) -> MapBundle:
    return MapBundle(
        capas={"capa": gdf},
        roles={"capa": role},
        crs_original={},
        metadatos=metadatos or {},
    )


CASES = [
    # ATT-001: campo obligatorio ausente (id es obligatorio en land_use)
    (
        "ATT-001",
        {"nombre": ["A"]},  # falta id (obligatorio)
        {"id": [1], "nombre": ["A"]},
        {"role": "land_use"},
    ),
    # ATT-002: valor nulo en campo obligatorio (id)
    (
        "ATT-002",
        {"id": [1, None], "nombre": ["A", "B"]},
        {"id": [1, 2], "nombre": ["A", "B"]},
        {"role": "land_use"},
    ),
    # ATT-003: valor fuera del catálogo (transit_status)
    (
        "ATT-003",
        {"id": [1], "transit_status": ["inexistente"]},
        {"id": [1], "transit_status": ["passable"]},
        {"role": "access_roads"},
    ),
    # ATT-004: tipo incorrecto (id debe ser integer, se pasa string)
    (
        "ATT-004",
        {"id": ["uno", 2], "nombre": ["A", "B"]},
        {"id": [1, 2], "nombre": ["A", "B"]},
        {"role": "land_use"},
    ),
    # ATT-005: identificador duplicado
    (
        "ATT-005",
        {"id": [1, 1], "nombre": ["A", "B"]},
        {"id": [1, 2], "nombre": ["A", "B"]},
        {"role": "land_use"},
    ),
    # ATT-006: fecha posterior a fecha_creacion
    (
        "ATT-006",
        {"id": [1], "fecha": ["2026-12-24"]},
        {"id": [1], "fecha": ["2026-12-22"]},
        {"role": "land_use", "metadatos": {"fecha_creacion": "2026-12-23"}},
    ),
]


@pytest.mark.parametrize(("rule_id", "bad", "good", "kwargs"), CASES)
def test_attribute_rule(rule_id, bad, good, kwargs):
    n_bad = len(next(iter(bad.values())))
    n_good = len(next(iter(good.values())))
    df_bad = gpd.GeoDataFrame(bad, geometry=[SQUARE] * n_bad, crs="EPSG:4326")
    df_good = gpd.GeoDataFrame(good, geometry=[SQUARE] * n_good, crs="EPSG:4326")
    role = kwargs.pop("role", "land_use")
    metadatos = kwargs.pop("metadatos", None)
    findings_bad = CHECKS[rule_id](_bundle(df_bad, role=role, metadatos=metadatos), CONFIG)
    findings_good = CHECKS[rule_id](_bundle(df_good, role=role, metadatos=metadatos), CONFIG)
    assert [f.rule_id for f in findings_bad] == [rule_id] * len(findings_bad)
    assert all(f.evidence for f in findings_bad)
    assert findings_good == []


def test_att001_infrastructure_missing_risk_status():
    """Mapa con errores: infrastructure carece de la columna obligatoria risk_status."""
    bundle = load_map_bundle(Path("data/sample/synthetic_map_errors.gpkg"))
    findings, _omitted = run_attribute_checks(bundle, CONFIG)
    att001 = [f for f in findings if f.rule_id == "ATT-001"]
    assert any(
        f.source_layer == "infrastructure" and "risk_status" in f.evidence.get("campo", "")
        for f in att001
    ), f"Esperaba ATT-001 en infrastructure por risk_status. Hallazgos: {[f.message for f in findings]}"


def test_att_clean_sample_no_attribute_findings():
    """Mapa limpio: no debe haber hallazgos de atributos."""
    bundle = load_map_bundle(Path("data/sample/synthetic_map_clean.gpkg"))
    findings, _ = run_attribute_checks(bundle, CONFIG)
    assert findings == []