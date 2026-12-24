"""Controles de atributos ATT-001 a ATT-006.

Cada control es una función pura `(MapBundle, config) -> list[Finding]`.
Solo se analizan las capas con rol. Los campos obligatorios, tipos y
catálogos se leen de config/schemas/<rol>.yaml.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import date, datetime
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
import yaml
from shapely.geometry.base import BaseGeometry

from src.config import get_base_dir
from src.findings.model import Finding, MapBundle

Config = dict[str, Any]
SCHEMAS_DIR = get_base_dir() / "config" / "schemas"


def _tipo_pandas_ok(dtype, tipo_yaml: str) -> bool:
    """Verificar si el dtype de pandas coincide con el tipo declarado en YAML."""
    if tipo_yaml == "integer":
        return pd.api.types.is_integer_dtype(dtype)
    if tipo_yaml == "string":
        return pd.api.types.is_string_dtype(dtype) or dtype == object
    if tipo_yaml == "boolean":
        return pd.api.types.is_bool_dtype(dtype)
    if tipo_yaml == "date":
        return pd.api.types.is_datetime64_any_dtype(dtype) or dtype == object
    return True


def _values_ok(column: pd.Series, tipo_yaml: str) -> bool:
    """Verificar el tipo de los valores no nulos (los nulos son de ATT-002)."""
    values = column.dropna()
    if values.empty:
        return True
    if tipo_yaml == "integer" and pd.api.types.is_float_dtype(column.dtype):
        # pandas convierte a float una columna entera que tiene nulos
        return bool((values % 1 == 0).all())
    if tipo_yaml == "date":
        return all(_parse_fecha(v) is not None for v in values)
    return _tipo_pandas_ok(column.dtype, tipo_yaml)


def _parse_fecha(valor: Any) -> date | None:
    """Parsear un valor a fecha, o None si no se puede."""
    if pd.isna(valor):
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    try:
        return datetime.strptime(str(valor)[:10], "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def _load_schema(role: str) -> dict[str, Any]:
    """Cargar el esquema de campos para un rol desde config/schemas/."""
    path = SCHEMAS_DIR / f"{role}.yaml"
    if not path.exists():
        return {"campos": [], "catalogo_valores": {}}
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {"campos": [], "catalogo_valores": {}}


def _layers(bundle: MapBundle) -> Iterator[tuple[str, str, gpd.GeoDataFrame]]:
    for name, gdf in bundle.capas.items():
        role = bundle.roles.get(name)
        if role:
            yield name, role, gdf


def _feature_id(gdf: gpd.GeoDataFrame, pos: int | None) -> str | None:
    if pos is None:
        return None
    for column in ("feature_id", "id"):
        if column in gdf.columns and pd.notna(gdf[column].iloc[pos]):
            return str(gdf[column].iloc[pos])
    return f"fila-{pos}"


def _wgs84(gdf: gpd.GeoDataFrame, geom: BaseGeometry | None) -> BaseGeometry | None:
    """Geometría en EPSG:4326, o None si no hay CRS o geometría."""
    if gdf.crs is None or geom is None or geom.is_empty:
        return None
    return gpd.GeoSeries([geom], crs=gdf.crs).to_crs(4326).iloc[0]


def _finding(
    config: Config,
    rule_id: str,
    layer: tuple[str, str, gpd.GeoDataFrame],
    pos: int | None,
    message: str,
    evidence: dict[str, Any],
    point: BaseGeometry | None = None,
    **extra: Any,
) -> Finding:
    name, role, gdf = layer
    rule = config["rules"][rule_id]
    severity = rule["severidad_default"]
    geom = gdf.geometry.iloc[pos] if pos is not None and pos < len(gdf) else None
    if point is None and geom is not None and not geom.is_empty:
        point = geom.representative_point() if geom.is_valid else geom.envelope.centroid
    return Finding(
        rule_id=rule_id,
        category="attribute",
        severity=severity,
        layer_role=role,
        source_layer=name,
        feature_id=_feature_id(gdf, pos),
        message=message,
        evidence=evidence,
        location=_wgs84(gdf, point) if point else None,
        geometry=_wgs84(gdf, geom) if geom else None,
        ruleset_version=config["ruleset_version"],
        **extra,
    )


def check_missing_field(bundle: MapBundle, config: Config) -> list[Finding]:
    """ATT-001: campo obligatorio ausente en la capa (la columna no existe)."""
    findings = []
    for layer in _layers(bundle):
        _name, role, gdf = layer
        schema = _load_schema(role)
        for campo in schema.get("campos", []):
            if campo.get("obligatorio") and campo["nombre"] not in gdf.columns:
                findings.append(
                    _finding(
                        config,
                        "ATT-001",
                        layer,
                        None,
                        f"Campo obligatorio ausente: {campo['nombre']}",
                        {"campo": campo["nombre"], "rol": role},
                    )
                )
    return findings


def check_null_value(bundle: MapBundle, config: Config) -> list[Finding]:
    """ATT-002: valor nulo en campo obligatorio."""
    findings = []
    for layer in _layers(bundle):
        _name, role, gdf = layer
        schema = _load_schema(role)
        for campo in schema.get("campos", []):
            if not campo.get("obligatorio"):
                continue
            col = campo["nombre"]
            if col not in gdf.columns:
                continue
            for pos in np.flatnonzero(gdf[col].isna()):
                findings.append(
                    _finding(
                        config,
                        "ATT-002",
                        layer,
                        pos,
                        f"Valor nulo en campo obligatorio: {col}",
                        {"campo": col, "fila": _feature_id(gdf, pos)},
                    )
                )
    return findings


def check_catalog_value(bundle: MapBundle, config: Config) -> list[Finding]:
    """ATT-003: valor fuera del catálogo permitido."""
    findings = []
    for layer in _layers(bundle):
        _name, role, gdf = layer
        schema = _load_schema(role)
        catalogo_valores = schema.get("catalogo_valores", {})
        for campo in schema.get("campos", []):
            catalogo = campo.get("catalogo")
            if not catalogo:
                continue
            col = campo["nombre"]
            if col not in gdf.columns:
                continue
            permitidos = catalogo_valores.get(catalogo, [])
            for pos, valor in enumerate(gdf[col]):
                if pd.isna(valor):
                    continue
                if str(valor) not in permitidos:
                    findings.append(
                        _finding(
                            config,
                            "ATT-003",
                            layer,
                            pos,
                            f"Valor fuera del catálogo {catalogo}: {valor} en campo {col}",
                            {
                                "campo": col,
                                "catalogo": catalogo,
                                "valor": str(valor),
                                "permitidos": permitidos,
                            },
                        )
                    )
    return findings


def check_wrong_type(bundle: MapBundle, config: Config) -> list[Finding]:
    """ATT-004: tipo de dato incorrecto."""
    findings = []
    for layer in _layers(bundle):
        _name, role, gdf = layer
        schema = _load_schema(role)
        for campo in schema.get("campos", []):
            col = campo["nombre"]
            tipo_esperado = campo.get("tipo")
            if not tipo_esperado or col not in gdf.columns:
                continue
            if not _values_ok(gdf[col], tipo_esperado):
                findings.append(
                    _finding(
                        config,
                        "ATT-004",
                        layer,
                        None,
                        f"Tipo incorrecto en campo {col}: {gdf[col].dtype}, se esperaba {tipo_esperado}",
                        {
                            "campo": col,
                            "tipo_esperado": tipo_esperado,
                            "tipo_actual": str(gdf[col].dtype),
                        },
                    )
                )
    return findings


def check_duplicate_id(bundle: MapBundle, config: Config) -> list[Finding]:
    """ATT-005: identificador duplicado."""
    findings = []
    for layer in _layers(bundle):
        _name, role, gdf = layer
        schema = _load_schema(role)
        for campo in schema.get("campos", []):
            if not campo.get("es_identificador"):
                continue
            col = campo["nombre"]
            if col not in gdf.columns:
                continue
            repeated = gdf[col].duplicated(keep=False) & gdf[col].notna()
            for pos in np.flatnonzero(repeated):
                findings.append(
                    _finding(
                        config,
                        "ATT-005",
                        layer,
                        pos,
                        f"Identificador duplicado: {gdf[col].iloc[pos]} en campo {col}",
                        {"campo": col, "valor": str(gdf[col].iloc[pos])},
                    )
                )
    return findings


def check_incoherent_date(bundle: MapBundle, config: Config) -> list[Finding]:
    """ATT-006: fecha incoherente (posterior a fecha_creacion de metadatos)."""
    fecha_creacion_str = bundle.metadatos.get("fecha_creacion")
    if fecha_creacion_str is None:
        return []
    try:
        fecha_creacion = datetime.strptime(str(fecha_creacion_str)[:10], "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return []

    findings = []
    for layer in _layers(bundle):
        _name, role, gdf = layer
        schema = _load_schema(role)
        for campo in schema.get("campos", []):
            if campo.get("tipo") != "date":
                continue
            col = campo["nombre"]
            if col not in gdf.columns:
                continue
            for pos, valor in enumerate(gdf[col]):
                if pd.isna(valor):
                    continue
                fecha_valor = _parse_fecha(valor)
                if fecha_valor is None:
                    continue
                if fecha_valor > fecha_creacion:
                    findings.append(
                        _finding(
                            config,
                            "ATT-006",
                            layer,
                            pos,
                            f"Fecha incoherente: {fecha_valor} es posterior a fecha_creacion {fecha_creacion}",
                            {
                                "campo": col,
                                "valor": str(fecha_valor),
                                "fecha_creacion": str(fecha_creacion),
                            },
                        )
                    )
    return findings


CHECKS: dict[str, Callable[[MapBundle, Config], list[Finding]]] = {
    "ATT-001": check_missing_field,
    "ATT-002": check_null_value,
    "ATT-003": check_catalog_value,
    "ATT-004": check_wrong_type,
    "ATT-005": check_duplicate_id,
    "ATT-006": check_incoherent_date,
}


def _date_check_unavailable(bundle: MapBundle) -> str | None:
    """Motivo por el que ATT-006 no puede evaluarse, o None."""
    if _parse_fecha(bundle.metadatos.get("fecha_creacion")) is None:
        return "no hay fecha_creacion válida en metadatos"
    for _, role, gdf in _layers(bundle):
        for campo in _load_schema(role).get("campos", []):
            if campo.get("tipo") == "date" and campo["nombre"] in gdf.columns:
                return None
    return "ninguna capa tiene un campo de fecha"


def run_attribute_checks(
    bundle: MapBundle, config: Config
) -> tuple[list[Finding], dict[str, str]]:
    """Ejecutar las reglas de atributos habilitadas.

    Devuelve hallazgos y controles omitidos.
    """
    findings: list[Finding] = []
    omitted: dict[str, str] = {}
    for rule_id, check in CHECKS.items():
        if not config["rules"][rule_id]["habilitada"]:
            omitted[rule_id] = "deshabilitada"
            continue
        if rule_id == "ATT-006":
            reason = _date_check_unavailable(bundle)
            if reason:
                omitted[rule_id] = reason
                continue
        findings.extend(check(bundle, config))
    findings.sort(key=lambda f: (f.severity, f.layer_role, f.rule_id, f.feature_id or ""))
    return findings, omitted