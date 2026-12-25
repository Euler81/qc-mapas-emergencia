"""Escritura de informes a partir del resultado de `review_map`."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

from jinja2 import Environment

CSV_FIELDS = (
    "finding_id", "rule_id", "category", "severity", "layer_role", "source_layer",
    "feature_id", "message", "evidence", "confidence", "confidence_basis", "review_status",
)

TEMPLATE = """<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Control de calidad: {{ producto }}</title>
<style>
body{font-family:system-ui,sans-serif;max-width:960px;margin:auto;padding:1rem;color:#1a1a1a}
table{border-collapse:collapse;width:100%;font-size:.9rem}
th,td{border:1px solid #ccc;padding:.35rem .5rem;text-align:left;vertical-align:top}
.wide{overflow-x:auto}
.verdict{padding:1rem;border-left:8px solid;background:#f4f4f4}
.RECHAZADO{border-color:#b00020}.INCOMPLETO{border-color:#8a5a00}
.CON_OBSERVACIONES{border-color:#b58900}.ACEPTABLE{border-color:#1b7f3b}
.synthetic{background:#ffe58f;padding:.6rem;font-weight:bold}
code{word-break:break-all}
</style></head><body>
<h1>Control de calidad: {{ producto }}</h1>
{% if sintetico %}
<p class="synthetic">DATOS SINTÉTICOS: no representan un evento real.</p>
{% endif %}
<div class="verdict {{ veredicto.estado }}"><h2>{{ veredicto.estado }}</h2>
<ul>{% for motivo in veredicto.motivos %}<li>{{ motivo }}</li>{% endfor %}</ul>
<p>Propuesta automática. La decisión final es de una persona.</p></div>

<h2>Cobertura</h2><div class="wide"><table>
<tr><th>Rol</th><th>Capa</th><th>Estado</th><th>Detalle</th></tr>
{% for r in cobertura %}
<tr><td>{{ r.rol }}</td><td>{{ r.capa }}</td><td>{{ r.estado }}</td><td>{{ r.detalle }}</td></tr>
{% endfor %}
</table></div>

<h2>Hallazgos ({{ hallazgos|length }})</h2>
<p>{% for nivel, n in resumen.items() %}{{ nivel }}: {{ n }} · {% endfor %}</p>
<div class="wide"><table>
<tr><th>Severidad</th><th>Regla</th><th>Capa y elemento</th><th>Hallazgo</th><th>Evidencia</th></tr>
{% for f in hallazgos %}
<tr><td>{{ f.severity.value }}</td><td>{{ f.rule_id }}</td>
<td>{{ f.source_layer or f.layer_role }}{% if f.feature_id %} #{{ f.feature_id }}{% endif %}</td>
<td>{{ f.message }}{% if f.confidence_basis == "uncalibrated" %}
 <em>(heurística sin calibrar)</em>{% endif %}</td>
<td>{% if f.review_status.value != "open" %}<strong>Revisión: {{ f.review_status.value }}.
 {{ f.reviewer_note or "" }}</strong><br>{% endif %}{% for k, v in f.evidence.items() %}{{ k }}: {{ v }}<br>{% endfor %}</td></tr>
{% endfor %}
</table></div>

<h2>Controles omitidos</h2>
<ul>{% for regla, motivo in omitidos.items() %}<li>{{ regla }}: {{ motivo }}</li>{% endfor %}</ul>

<h2>Limitaciones</h2>
<ul>
<li>Solo detecta lo que cubren las reglas ejecutadas; no compara el mapa con el terreno.</li>
<li>Esquemas, umbrales y severidades son provisionales, sin validar por un experto.</li>
<li>Las omisiones de vías dependen de la referencia usada, que puede estar incompleta
o desactualizada. Vías © colaboradores de OpenStreetMap (ODbL).</li>
</ul>

<h2>Trazabilidad</h2>
<p>Revisado (UTC): {{ t.fecha_revision_utc }} · reglas {{ t.ruleset_version }} ·
herramienta {{ t.version_herramienta }}</p>
<p>Reglas ejecutadas: {{ t.reglas_ejecutadas|join(", ") }}</p>
<ul>{% for archivo, digest in t.sha256.items() %}
<li>{{ archivo }}: <code>{{ digest }}</code></li>{% endfor %}</ul>
</body></html>
"""


def _safe_cell(value: str) -> str:
    """Evitar que una planilla interprete como fórmula un texto del mapa."""
    return "'" + value if value.startswith(("=", "+", "-", "@")) else value


def write_reports(result: dict[str, Any], out_dir: Path) -> Path:
    """Escribir los cuatro informes en `out_dir/<producto>/` y devolver la carpeta."""
    target = Path(out_dir) / result["producto"]
    target.mkdir(parents=True, exist_ok=True)
    findings = result["hallazgos"]

    data = {**result, "hallazgos": [f.model_dump(mode="json") for f in findings]}
    (target / "findings.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )

    features = [f.to_geojson() for f in findings]
    geojson = {"type": "FeatureCollection", "features": features}
    (target / "findings.geojson").write_text(
        json.dumps(geojson, ensure_ascii=False, default=str), encoding="utf-8"
    )

    with open(target / "findings.csv", "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for finding in findings:
            writer.writerow({k: _safe_cell(v) for k, v in finding.to_csv_row().items()})

    summary = Counter(f.severity.value for f in findings)
    html = Environment(autoescape=True).from_string(TEMPLATE).render(
        **result, resumen=summary, t=result["trazabilidad"]
    )
    (target / "report.html").write_text(html, encoding="utf-8")
    return target
