"""Configuración y carga de reglas para el proyecto IA Control Calidad Mapas.

Lee variables de entorno del archivo .env y carga el catálogo de reglas
desde config/rules.yaml. También gestiona el mapeo de capas a roles canónicos.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml


def get_base_dir() -> Path:
    """Directorio base del proyecto (directorio donde está este archivo)."""
    return Path(__file__).parent.parent


def get_env(key: str, default: str | None = None) -> str | None:
    """Obtener variable de entorno, preferiblemente desde .env."""
    env_path = get_base_dir() / ".env"
    if env_path.exists():
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip('"').strip("'")
                    if k == key:
                        return v
    return os.environ.get(key, default)


def get_rules_path() -> Path:
    """Ruta al archivo de configuración de reglas."""
    rules_path_str = get_env("RULESET_PATH", "config/rules.yaml")
    return Path(rules_path_str)


def load_rules(rules_path: Path | None = None) -> dict[str, Any]:
    """Cargar el catálogo de reglas desde el archivo YAML.

    Returns:
        Diccionario con la configuración de reglas completo.
    """
    if rules_path is None:
        rules_path = get_rules_path()

    if not rules_path.exists():
        raise FileNotFoundError(f"No se encontró el archivo de reglas: {rules_path}")

    with open(rules_path, "r", encoding="utf-8") as f:
        rules = yaml.safe_load(f)

    if "ruleset_version" not in rules:
        rules["ruleset_version"] = "0.1.0"

    return rules


def get_required_roles() -> list[str]:
    """Obtener la lista de roles requeridos según config/rules.yaml."""
    rules = load_rules()
    required = rules.get("required_roles", [])
    if isinstance(required, dict):
        result = []
        any_of = required.get("any_of", [])
        all_of = required.get("all_of", [])
        if any_of:
            result.extend(any_of)
        if all_of:
            result.extend(all_of)
        return result
    return list(required) if required else []


def get_thresholds() -> dict[str, Any]:
    """Obtener los umbrales de configuración."""
    rules = load_rules()
    return rules.get("thresholds", {})


def get_config_value(key: str, default: Any = None) -> Any:
    """Obtener un valor de configuración por clave anidada (punto notación)."""
    rules = load_rules()
    keys = key.split(".")
    val = rules
    for k in keys:
        if isinstance(val, dict) and k in val:
            val = val[k]
        else:
            return default
    return val


def load_layer_roles() -> dict[str, str]:
    """Cargar mapeo de nombres de capa a roles canónicos.

    Busca en config/layer_roles.yaml si existe, otherwise retorna vacío.
    """
    layer_roles_path = Path(__file__).parent.parent / "config" / "layer_roles.yaml"
    if not layer_roles_path.exists():
        return {}

    with open(layer_roles_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    if data is None:
        return {}

    result = {}
    if isinstance(data, dict):
        for k, v in data.items():
            if isinstance(v, str):
                result[k.lower()] = v
            elif isinstance(v, dict):
                result[k.lower()] = v.get("role", k)
    elif isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                for k, v in item.items():
                    if isinstance(v, str):
                        result[k.lower()] = v

    return result