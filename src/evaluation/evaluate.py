"""Inyecta un error por vez en mapas limpios y mide qué detecta la revisión."""

from __future__ import annotations

import json
import random
import tempfile
import time
import warnings
from pathlib import Path

import geopandas as gpd
import yaml

from src.evaluation.inject import INJECTIONS, Injection
from src.review import review_map

SAMPLE = Path("data/sample")


def _write(folder: Path, layers: dict, reference: gpd.GeoDataFrame) -> Path:
    folder.mkdir(parents=True)
    path = folder / "map.gpkg"
    for name, gdf in layers.items():
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)  # capas sin CRS a propósito
            gdf.to_file(path, layer=name, driver="GPKG")
    reference.to_file(folder / "reference_roads.gpkg", driver="GPKG")
    (folder / "metadata.yaml").write_text(yaml.safe_dump({"synthetic": True}), encoding="utf-8")
    return path


def _variant(seed_offset: tuple[float, float]) -> tuple[dict, gpd.GeoDataFrame]:
    """El mapa limpio trasladado. No son mapas independientes."""
    path = SAMPLE / "synthetic_map_clean.gpkg"
    layers = {name: gpd.read_file(path, layer=name) for name in gpd.list_layers(path)["name"]}
    reference = gpd.read_file(SAMPLE / "reference_roads.gpkg")
    for gdf in [*layers.values(), reference]:
        gdf["geometry"] = gdf.geometry.translate(*seed_offset)
    return layers, reference


def _matches(finding: object, injection: Injection) -> bool:
    layer = finding.source_layer or finding.layer_role
    return finding.category == injection.category and layer == injection.layer


def _ratio(num: int, den: int) -> float | None:
    return round(num / den, 3) if den else None


def _summary(cases: list[dict]) -> dict:
    detected = sum(c["detectado"] for c in cases)
    new = sum(c["hallazgos_nuevos"] for c in cases)
    hits = sum(c["hallazgos_correctos"] for c in cases)
    recall, precision = _ratio(detected, len(cases)), _ratio(hits, new)
    f1 = None
    if recall is not None and precision is not None and recall + precision:
        f1 = round(2 * precision * recall / (precision + recall), 3)
    return {
        "errores": len(cases), "detectados": detected,
        "recall": recall, "precision": precision, "f1": f1,
    }


def evaluate(out_dir: Path = Path("outputs/eval"), maps: int = 5, seed: int = 42) -> dict:
    rng = random.Random(seed)
    offsets = [(0.0, 0.0)] + [
        (rng.uniform(-1, 1), rng.uniform(-1, 1)) for _ in range(maps - 1)
    ]
    cases, clean_findings, start = [], 0, time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        for index, offset in enumerate(offsets):
            layers, reference = _variant(offset)
            clean = review_map(_write(Path(tmp) / f"{index}-clean", layers, reference))
            baseline = {f.finding_id for f in clean["hallazgos"]}
            clean_findings += len(baseline)
            for number, injection in enumerate(INJECTIONS):
                layers, reference = _variant(offset)
                injection.apply(layers)
                result = review_map(
                    _write(Path(tmp) / f"{index}-{number}", layers, reference)
                )
                new = [f for f in result["hallazgos"] if f.finding_id not in baseline]
                hits = [f for f in new if _matches(f, injection)]
                cases.append({
                    "mapa": index, "error": injection.name, "grupo": injection.group,
                    "categoria": injection.category, "regla_esperada": injection.rule,
                    "capa": injection.layer, "detectado": bool(hits),
                    "reglas_disparadas": sorted({f.rule_id for f in new}),
                    "hallazgos_nuevos": len(new), "hallazgos_correctos": len(hits),
                })
    categories = sorted({c["categoria"] for c in cases})
    groups = ("development", "heldout")
    metrics = {
        "advertencia": (
            "Errores sintéticos sobre traslaciones de un único mapa sintético. "
            "No es desempeño en mapas reales."
        ),
        "mapas": maps,
        "semilla": seed,
        "por_grupo": {g: _summary([c for c in cases if c["grupo"] == g]) for g in groups},
        "por_categoria": {
            g: {
                cat: _summary([c for c in cases if c["grupo"] == g and c["categoria"] == cat])
                for cat in categories
                if any(c["grupo"] == g and c["categoria"] == cat for c in cases)
            }
            for g in groups
        },
        "hallazgos_por_mapa_limpio": clean_findings / maps,
    }
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, data in (("metrics.json", metrics), ("ground_truth.json", cases)):
        (out_dir / name).write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    metrics["casos"] = cases
    metrics["segundos"] = round(time.perf_counter() - start, 1)
    return metrics
