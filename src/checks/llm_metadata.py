"""MET-004: contrasta la memoria técnica con el mapa.

El LLM propone afirmaciones; el código verifica que la cita exista en la memoria,
que contenga el número y recién entonces calcula el valor real y compara.
"""

from __future__ import annotations

import re

import requests

from src.checks.common import Config, Result, layers_of, make_finding, metric_area_ha
from src.findings.model import MapBundle
from src.llm.client import LLMClient

POLYGON_ROLES = {"fire_perimeter", "flood_extent", "critical_areas", "land_use"}


def _numbers(text: str) -> list[float]:
    """Números de un texto en formato español (1.234,5) o con punto decimal."""
    values = []
    for token in re.findall(r"\d+(?:[.,]\d+)*", text):
        if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", token):
            token = token.replace(".", "")
        try:
            values.append(float(token.replace(",", ".")))
        except ValueError:
            continue
    return values


def _squash(text: str) -> str:
    return " ".join(text.split()).lower()


def _actual(bundle: MapBundle, kind: str, role: str) -> float | None:
    layers = layers_of(bundle, role)
    if not layers:
        return None
    if kind == "conteo":
        return float(sum(len(gdf) for gdf in layers.values()))
    has_crs = all(gdf.crs is not None for gdf in layers.values())
    if kind == "superficie_ha" and role in POLYGON_ROLES and has_crs:
        return sum(metric_area_ha(gdf) for gdf in layers.values())
    return None


def run_llm_check(
    bundle: MapBundle, config: Config, memo: str | None, client: LLMClient | None
) -> Result:
    if not config["rules"]["MET-004"]["habilitada"]:
        return [], {"MET-004": "deshabilitada"}
    if client is None:
        return [], {"MET-004": "IA no activada"}
    if not memo or not memo.strip():
        return [], {"MET-004": "no se aportó memoria técnica"}
    try:
        claims = client.extract_claims(memo)
    except (requests.RequestException, ValueError, KeyError, IndexError) as error:
        status = getattr(getattr(error, "response", None), "status_code", None)
        detail = f"HTTP {status}" if status else type(error).__name__
        return [], {"MET-004": f"el proveedor de IA falló ({detail})"}

    tolerance = config["rules"]["MET-002"]["tolerancia_pct"] / 100
    findings = []
    discarded = 0
    for claim in claims:
        try:
            kind, role, quote = claim["tipo"], claim["rol"], str(claim["cita"])
            value = float(claim["valor"])
        except (KeyError, TypeError, ValueError):
            discarded += 1
            continue
        grounded = _squash(quote) in _squash(memo) and value in _numbers(quote)
        actual = _actual(bundle, kind, role) if grounded else None
        if actual is None:
            discarded += 1
            continue
        allowed = 0 if kind == "conteo" else abs(actual) * tolerance
        if abs(actual - value) <= allowed:
            continue
        findings.append(
            make_finding(
                config, "MET-004", "metadata", role, ",".join(layers_of(bundle, role)),
                "La memoria técnica no coincide con el mapa",
                {
                    "campo": f"{kind}:{role}",
                    "cita": quote,
                    "declarado": value,
                    "calculado": round(actual, 2),
                },
                detector="llm", confidence=0.5, confidence_basis="uncalibrated",
            )
        )
    omitted = {}
    if discarded:
        omitted["MET-004-descartadas"] = f"{discarded} afirmación(es) sin verificación posible"
    return findings, omitted
