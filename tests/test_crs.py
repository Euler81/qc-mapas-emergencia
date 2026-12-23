"""Tests for CRS, distance, and area calculations."""
import geopandas as gpd
from shapely.geometry import Point

from src.io.crs_utils import area_m2, buffer_meters, distance_m, estimate_utm_crs


def test_estimate_utm_crs():
    """Test CRS estimation with a known point."""
    gdf = gpd.GeoDataFrame({"geometry": [Point(0, 0)]}, crs="EPSG:4326")
    crs = estimate_utm_crs(gdf)
    assert crs is not None
    assert "EPSG:" in crs


def test_buffer_meters():
    """Test buffer calculation in meters."""
    gdf = gpd.GeoDataFrame({"geometry": [Point(0, 0)]}, crs="EPSG:4326")
    buf = buffer_meters(Point(0, 0), 100, gdf)
    assert buf is not None
    # Buffer should have positive area
    assert buf.area > 0


def test_area_m2():
    """Test area calculation in square meters."""
    gdf = gpd.GeoDataFrame({"geometry": [Point(0, 0)]}, crs="EPSG:4326")
    # Small square area
    square = Point(0, 0).buffer(0.0001)  # ~11m side
    area = area_m2(square, gdf)
    assert area > 0
    assert area < 15000  # Reasonable bound for small area


def test_distance_m():
    """Test distance calculation in meters."""
    gdf = gpd.GeoDataFrame(
        {"geometry": [Point(0, 0), Point(1, 1)]}, crs="EPSG:4326"
    )
    # With EPSG:4326, 1 degree ~111km, but we test the function runs
    dist = distance_m(Point(0, 0), Point(0.001, 0.001), gdf)
    assert dist > 0