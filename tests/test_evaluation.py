"""Evaluación: corre sobre un mapa y no modifica la muestra."""

import json
from pathlib import Path

from src.evaluation.evaluate import evaluate
from src.evaluation.inject import INJECTIONS
from src.io.loader import compute_hash

SAMPLE = Path("data/sample/synthetic_map_clean.gpkg")


def test_evaluate_one_map(tmp_path):
    before = compute_hash(SAMPLE)
    metrics = evaluate(tmp_path, maps=1)
    assert compute_hash(SAMPLE) == before
    assert metrics["hallazgos_por_mapa_limpio"] == 0
    assert metrics["por_grupo"]["development"]["recall"] == 1.0
    cases = json.loads((tmp_path / "ground_truth.json").read_text(encoding="utf-8"))
    assert len(cases) == len(INJECTIONS)
    saved = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))
    assert "heldout" in saved["por_grupo"]
