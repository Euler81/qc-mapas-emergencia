"""Tests de la interfaz y de la revisión humana."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

from src.reporting.report import write_reports
from src.review import review_map
from src.review_state import apply_decisions

ERRORS = Path("data/sample/synthetic_map_errors.gpkg")


def test_dismissing_critical_findings_changes_verdict(tmp_path):
    result = review_map(ERRORS)
    decisions = {
        f.finding_id: {"status": "dismissed", "note": "revisado"}
        for f in result["hallazgos"]
        if f.severity == "critical"
    }
    updated = apply_decisions(result, decisions)
    assert updated["veredicto"]["estado"] != "RECHAZADO"
    assert updated["veredicto_automatico"]["estado"] == "RECHAZADO"
    assert result["veredicto"]["estado"] == "RECHAZADO"
    target = write_reports(updated, tmp_path)
    assert "Revisión: dismissed." in (target / "report.html").read_text("utf-8")


def test_clean_sample_is_not_rejected():
    result = review_map(Path("data/sample/synthetic_map_clean.gpkg"))
    assert result["hallazgos"] == []
    assert result["veredicto"]["estado"] == "ACEPTABLE"


def test_app_runs_and_accepts_a_finding():
    app = AppTest.from_file("../app/main.py", default_timeout=60).run()
    assert not app.exception
    assert "RECHAZADO" in app.error[0].value
    next(b for b in app.button if b.label == "Aceptar").click().run()
    assert not app.exception
    assert app.session_state["decisions"]
