"""Carga y normalización de paquetes de mapas vectoriales."""

import hashlib
from pathlib import Path
from typing import Any

import geopandas as gpd

from src.config import load_layer_roles, load_rules


def compute_hash(filepath: Path) -> str:
    """Calcular hash SHA-256 de un archivo."""
    sha256 = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def detect_crs(gdf: gpd.GeoDataFrame) -> str:
    """Detectar e informar el CRS de un GeoDataFrame."""
    if gdf.crs is None:
        return "unknown"
    if gdf.crs.to_epsg() is not None:
        return f"EPSG:{gdf.crs.to_epsg()}"
    return str(gdf.crs)


def map_layer_to_role(layer_name: str, layer_roles: dict[str, str]) -> str | None:
    """Mapear un nombre de capa a un rol canónico."""
    name_lower = layer_name.lower()
    if name_lower in layer_roles:
        return layer_roles[name_lower]
    for pattern, role_info in layer_roles.items():
        if pattern.lower() in name_lower:
            if isinstance(role_info, dict):
                return role_info.get("role", pattern)
            return role_info
    return None


def load_map_bundle(
    filepath: Path,
    layer_roles: dict[str, str] | None = None,
    assume_crs: str | None = None,
) -> dict[str, Any]:
    """Cargar un paquete de mapa y crear un MapBundle normalizado."""
    if layer_roles is None:
        layer_roles = load_layer_roles()

    filepath = Path(filepath)
    if not filepath.exists():
        raise FileNotFoundError(f"No existe el archivo: {filepath}")

    gdf = gpd.read_file(filepath)

    layers_dict: dict[str, Any] = {}
    crs_originales: dict[str, str] = {}
    roles: dict[str, str | None] = {}

    layer_name = filepath.stem.replace(".", "_")
    crs = detect_crs(gdf)
    layers_dict[layer_name] = gdf
    crs_originales[layer_name] = crs
    roles[layer_name] = map_layer_to_role(layer_name, layer_roles)

    file_hash = compute_hash(filepath)

    rules = load_rules()
    required_roles = []
    req = rules.get("required_roles", {})
    any_of = req.get("any_of", [])
    all_of = req.get("all_of", [])
    required_roles = any_of + all_of

    has_required = any(
        role is not None and role in required_roles
        for role in roles.values()
    )

    metadata = {
        "file_hash": file_hash,
        "source_file": str(filepath),
        "crs_original": crs_originales,
    }

    bundle = {
        "path": filepath,
        "hash_sha256": file_hash,
        "layers": layers_dict,
        "crs_originales": crs_originales,
        "roles": roles,
        "metadata": metadata,
        "has_required_roles": has_required,
        "synthetic": False,
    }

    return bundle