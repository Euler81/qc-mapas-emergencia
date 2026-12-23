"""Carga y normalización de paquetes de mapas vectoriales."""

import hashlib
from pathlib import Path
from typing import Any

import geopandas as gpd
import yaml

from src.config import load_layer_roles, load_rules

CANONICAL_ROLES = (
    "fire_perimeter",
    "flood_extent",
    "critical_areas",
    "access_roads",
    "hydrography",
    "land_use",
    "infrastructure",
)
SHAPEFILE_SIDECARS = (".shx", ".dbf", ".prj", ".cpg")


def compute_hash(filepath: Path) -> str:
    """Calcular hash SHA-256 de un archivo."""
    sha256 = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def detect_crs(gdf: gpd.GeoDataFrame) -> str:
    """Informar el CRS de un GeoDataFrame."""
    if gdf.crs is None:
        return "unknown"
    epsg = gdf.crs.to_epsg()
    return f"EPSG:{epsg}" if epsg is not None else str(gdf.crs)


def map_layer_to_role(layer_name: str, layer_roles: dict[str, Any]) -> str | None:
    """Mapear un nombre de capa a un rol canónico."""
    name = layer_name.lower()
    if name in CANONICAL_ROLES and name not in layer_roles:
        return name
    if name in layer_roles:
        matches = [name]
    else:
        matches = [p for p in layer_roles if p.lower() in name]
    if not matches:
        return None
    info = layer_roles[matches[0]]
    return info.get("role", matches[0]) if isinstance(info, dict) else info


def _is_synthetic(filepath: Path) -> bool:
    """Leer la marca `synthetic` del metadata.yaml contiguo al archivo."""
    metadata_path = filepath.parent / "metadata.yaml"
    if not metadata_path.exists():
        return False
    data = yaml.safe_load(metadata_path.read_text(encoding="utf-8")) or {}
    return data.get("synthetic") is True


def _input_files(filepath: Path) -> list[Path]:
    """Archivos que componen la entrada (un Shapefile son varios)."""
    files = [filepath]
    if filepath.suffix.lower() == ".shp":
        sidecars = (filepath.with_suffix(s) for s in SHAPEFILE_SIDECARS)
        files += [p for p in sidecars if p.exists()]
    return files


def load_map_bundle(
    filepath: Path,
    layer_roles: dict[str, Any] | None = None,
    assume_crs: str | None = None,
) -> dict[str, Any]:
    """Cargar todas las capas de un paquete de mapa."""
    if layer_roles is None:
        layer_roles = load_layer_roles()

    filepath = Path(filepath)
    if not filepath.exists():
        raise FileNotFoundError(f"No existe el archivo: {filepath}")

    layers: dict[str, gpd.GeoDataFrame] = {}
    crs_originales: dict[str, str] = {}
    roles: dict[str, str | None] = {}

    for name in gpd.list_layers(filepath)["name"]:
        gdf = gpd.read_file(filepath, layer=name)
        crs_originales[name] = detect_crs(gdf)
        if gdf.crs is None and assume_crs:
            gdf = gdf.set_crs(assume_crs)
        layers[name] = gdf
        roles[name] = map_layer_to_role(name, layer_roles)

    required = load_rules().get("required_roles", {})
    found = set(roles.values())
    any_of = required.get("any_of", [])
    has_required = (not any_of or bool(found & set(any_of))) and set(
        required.get("all_of", [])
    ) <= found

    hashes = {p.name: compute_hash(p) for p in _input_files(filepath)}

    return {
        "path": filepath,
        "hash_sha256": hashes[filepath.name],
        "hashes": hashes,
        "layers": layers,
        "crs_originales": crs_originales,
        "roles": roles,
        "metadata": {"source_file": str(filepath), "crs_original": crs_originales},
        "has_required_roles": has_required,
        "synthetic": _is_synthetic(filepath),
    }
