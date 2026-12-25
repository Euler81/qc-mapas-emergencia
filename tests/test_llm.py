"""MET-004 con cliente simulado: sin red ni clave."""

from pathlib import Path

import requests

from src.llm.client import configured_client
from src.review import review_map

MAP = Path("data/sample/synthetic_map_clean.gpkg")
MEMO = Path("data/sample/memoria_ejemplo.txt").read_text(encoding="utf-8")
ROADS = "Se relevaron 3 vías de acceso en el área afectada."


class Fake:
    name = "simulado"

    def __init__(self, claims=None, error=None):
        self.claims, self.error = claims or [], error

    def extract_claims(self, text):
        if self.error:
            raise self.error
        return self.claims


def _claim(value=3, quote=ROADS):
    return {"tipo": "conteo", "rol": "access_roads", "valor": value, "cita": quote}


def _met004(client, memo=MEMO):
    result = review_map(MAP, memo=memo, llm=client)
    return [f for f in result["hallazgos"] if f.rule_id == "MET-004"], result


def test_verified_discrepancy_is_reported_but_does_not_reject():
    findings, result = _met004(Fake([_claim()]))
    assert findings[0].evidence["calculado"] == 1
    assert findings[0].detector == "llm"
    assert findings[0].severity == "info"
    assert result["veredicto"]["estado"] == "ACEPTABLE"
    assert result["trazabilidad"]["modelo_ia"] == "simulado"


def test_invented_quote_or_number_is_discarded():
    claims = [_claim(quote="Hay 3 caminos."), _claim(value=7)]
    findings, result = _met004(Fake(claims))
    assert findings == []
    assert result["omitidos"]["MET-004-descartadas"].startswith("2")


def test_provider_error_does_not_break_the_review():
    findings, result = _met004(Fake(error=requests.ConnectionError()))
    assert findings == []
    assert "falló" in result["omitidos"]["MET-004"]


def test_disabled_by_default(monkeypatch):
    monkeypatch.setattr("src.llm.client.get_env", lambda key, default=None: default)
    assert configured_client() is None
    assert _met004(None)[1]["omitidos"]["MET-004"] == "IA no activada"
