"""Interfaz de revisión. Ejecutar con: python -m streamlit run app/main.py"""

import html
import io
import json
import tempfile
import zipfile
from pathlib import Path

import folium
import streamlit as st
from streamlit_folium import st_folium

from src.io.loader import load_map_bundle
from src.llm.client import configured_client
from src.reporting.report import write_reports
from src.review import review_map
from src.review_state import apply_decisions

LABELS = {
    "critical": "Cr\u00edtico", "major": "Mayor", "minor": "Menor", "info": "Info",
    "geometry": "Geometr\u00eda", "attribute": "Atributos",
    "cross_layer": "Entre capas", "completeness": "Completitud",
    "metadata": "Metadatos", "open": "Pendiente", "accepted": "Aceptado",
    "dismissed": "Descartado",
}
SAMPLES = {
    "Ejemplo con errores": Path("data/sample/synthetic_map_errors.gpkg"),
    "Ejemplo limpio": Path("data/sample/synthetic_map_clean.gpkg"),
}
SEVERITY_COLORS = {"critical": "#b00020", "major": "#e67700", "minor": "#b58900", "info": "#555"}
LAYER_COLORS = {
    "fire_perimeter": "#d9480f", "flood_extent": "#1c7ed6", "access_roads": "#f2c94c",
    "hydrography": "#74c0fc", "land_use": "#8ce99a", "critical_areas": "#fd7e14",
    "infrastructure": "#845ef7",
}


def analyze(path: Path, memo: str | None, client):
    """Revisión y geometrías para dibujar (solo las capas con CRS)."""
    bundle = load_map_bundle(path)
    layers = {}
    for name, gdf in bundle.capas.items():
        if gdf.crs is not None:
            shapes = gdf.geometry.dropna()
            layers[name] = (bundle.roles.get(name), shapes[~shapes.is_empty].to_crs(4326))
    return review_map(path, memo=memo, llm=client), layers


def build_map(layers, findings):
    fmap = folium.Map(tiles="OpenStreetMap")
    bounds = []
    for name, (role, shapes) in layers.items():
        if shapes.empty:
            continue
        color = LAYER_COLORS.get(role, "#777")
        folium.GeoJson(
            shapes.to_json(),
            name=html.escape(name),
            style_function=lambda _, c=color: {"color": c, "weight": 3, "fillOpacity": 0.25},
            marker=folium.CircleMarker(radius=6, color=color, fill=True),
        ).add_to(fmap)
        bounds.append(shapes.total_bounds)
    for f in findings:
        if f.location is None or f.review_status == "dismissed":
            continue
        color = SEVERITY_COLORS[f.severity.value]
        if f.rule_id == "COM-001":
            folium.PolyLine(
                [(y, x) for x, y in f.geometry.coords], color=color, weight=5, dash_array="8"
            ).add_to(fmap)
        folium.CircleMarker(
            [f.location.y, f.location.x], radius=9, color=color, fill=True, fill_opacity=0.9,
            tooltip=html.escape(f"{f.rule_id}: {f.message}"),
        ).add_to(fmap)
    if bounds:
        fmap.fit_bounds([
            [min(b[1] for b in bounds), min(b[0] for b in bounds)],
            [max(b[3] for b in bounds), max(b[2] for b in bounds)],
        ])
    folium.LayerControl().add_to(fmap)
    return fmap


def export_zip(result, decisions) -> bytes:
    """Informes y review_state.json en un zip."""
    buffer = io.BytesIO()
    with tempfile.TemporaryDirectory() as folder:
        target = write_reports(result, Path(folder))
        with zipfile.ZipFile(buffer, "w") as archive:
            for file in sorted(target.iterdir()):
                archive.write(file, file.name)
            archive.writestr("review_state.json", json.dumps(decisions, ensure_ascii=False))
    return buffer.getvalue()


st.set_page_config(page_title="Control de calidad de mapas de emergencia", layout="wide")
st.title("Control de calidad de mapas de emergencia")

choice = st.sidebar.selectbox("Mapa de muestra", list(SAMPLES))
upload = st.sidebar.file_uploader("O subí un mapa", type=["gpkg", "geojson"])
map_key = f"{upload.name}:{upload.size}:{upload.file_id}" if upload else choice

client = configured_client()
memo = None
if client:
    memo_file = st.sidebar.file_uploader("Memoria técnica (IA)", type=["txt", "md"])
    st.sidebar.caption(f"El texto de la memoria se envía a Google ({client.name}).")
    if memo_file and st.sidebar.checkbox("Autorizo el envío y quiero revisarla"):
        memo = memo_file.getvalue().decode("utf-8-sig", errors="replace")[:20000]
else:
    st.sidebar.caption("IA desactivada (ver .env).")
key = f"{map_key}:{hash(memo)}"

if st.session_state.get("key") != key:
    try:
        if upload:
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / Path(upload.name).name
                path.write_bytes(upload.getvalue())
                analysis = analyze(path, memo, client)
        else:
            analysis = analyze(SAMPLES[choice], memo, client)
    except Exception as error:  # noqa: BLE001 - un archivo ajeno puede fallar de muchas formas
        st.error(f"No se pudo revisar el archivo: {error}")
        st.stop()
    st.session_state.update(key=key, analysis=analysis, decisions={})

original, layers = st.session_state.analysis
decisions = st.session_state.decisions
result = apply_decisions(original, decisions)
verdict = result["veredicto"]

if result["sintetico"]:
    st.warning("DATOS SINTÉTICOS: no representan un evento real.")
box = {"RECHAZADO": st.error, "ACEPTABLE": st.success}.get(verdict["estado"], st.warning)
box(f"**{verdict['estado']}**\n\n" + "\n".join(f"- {m}" for m in verdict["motivos"]))
if decisions:
    st.caption(f"Veredicto automático: {result['veredicto_automatico']['estado']}")

findings = result["hallazgos"]
filters = st.sidebar.multiselect("Severidad", list(SEVERITY_COLORS),
    list(SEVERITY_COLORS), format_func=LABELS.get)
categories = sorted({f.category.value for f in findings})
selected = st.sidebar.multiselect("Categoría", categories, categories,
    format_func=LABELS.get)
layer_names = sorted({f.source_layer or f.layer_role for f in findings})
chosen = st.sidebar.multiselect("Capa", layer_names, layer_names)
visible = [
    f for f in findings
    if f.severity.value in filters
    and f.category.value in selected
    and (f.source_layer or f.layer_role) in chosen
]

st_folium(build_map(layers, visible), height=480, use_container_width=True, returned_objects=[])

st.subheader(f"Hallazgos ({len(visible)} de {len(findings)})")
for f in visible:
    title = f"{LABELS[f.severity.value]} · {f.rule_id} · {f.message} [{LABELS[f.review_status.value]}]"
    with st.expander(title):
        st.write(f"Capa: {f.source_layer or f.layer_role} · Elemento: {f.feature_id or '-'}")
        st.json(f.evidence)
        note = st.text_input("Nota del revisor", f.reviewer_note or "", key=f"{key}{f.finding_id}")
        columns = st.columns(3)
        for column, label, status in zip(
            columns, ("Aceptar", "Descartar", "Reabrir"),
            ("accepted", "dismissed", "open"), strict=True,
        ):
            if column.button(label, key=f"{key}{status}{f.finding_id}"):
                if status == "dismissed" and f.severity == "critical" and not note:
                    st.error("Para descartar un hallazgo crítico escribí una nota.")
                else:
                    decisions[f.finding_id] = {"status": status, "note": note}
                    st.rerun()

with st.expander("Cobertura y controles omitidos"):
    st.table(result["cobertura"])
    for rule, reason in result["omitidos"].items():
        st.write(f"- {rule}: {reason}")

st.download_button(
    "Descargar informe (zip)", export_zip(result, decisions), f"{result['producto']}.zip"
)
st.caption("Propuesta automática: la decisión final es de una persona.")
