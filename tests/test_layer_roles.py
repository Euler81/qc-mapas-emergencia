"""Tests del mapeo de capas a roles."""

from src.config import load_layer_roles
from src.io.loader import map_layer_to_role


def test_real_file_maps_alias():
    roles = load_layer_roles()
    assert roles
    assert map_layer_to_role("vias_principales", roles) == "access_roads"


def test_unknown_layer_has_no_role():
    assert map_layer_to_role("otra_cosa", load_layer_roles()) is None
