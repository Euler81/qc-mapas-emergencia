"""Tests for generate-sample CLI command."""
from pathlib import Path

from src.sample_data.generate import (
    generate_clean_map,
    generate_map_with_errors,
    generate_reference_roads,
)


def test_generate_clean_map():
    """Test generating a clean sample map."""
    output_dir = Path("tests/output_clean")
    try:
        if output_dir.exists():
            import shutil
            shutil.rmtree(output_dir)
        generate_clean_map(output_dir)
        assert output_dir.exists()
        # Check that gpkg file was created
        gpkg_files = list(output_dir.glob("*.gpkg"))
        assert len(gpkg_files) > 0
    finally:
        if output_dir.exists():
            import shutil
            shutil.rmtree(output_dir)


def test_generate_map_with_errors():
    """Test generating a sample map with errors."""
    output_dir = Path("tests/output_errors")
    try:
        if output_dir.exists():
            import shutil
            shutil.rmtree(output_dir)
        generate_map_with_errors(output_dir)
        assert output_dir.exists()
        gpkg_files = list(output_dir.glob("*.gpkg"))
        assert len(gpkg_files) > 0
    finally:
        if output_dir.exists():
            import shutil
            shutil.rmtree(output_dir)


def test_generate_reference_roads():
    """Test generating reference roads data."""
    output_dir = Path("tests/output_roads")
    try:
        if output_dir.exists():
            import shutil
            shutil.rmtree(output_dir)
        generate_reference_roads(output_dir)
        assert output_dir.exists()
        gpkg_files = list(output_dir.glob("*.gpkg"))
        assert len(gpkg_files) > 0
    finally:
        if output_dir.exists():
            import shutil
            shutil.rmtree(output_dir)


def test_generate_sample_integration():
    """Test the full generate-sample workflow."""
    from src.cli import cmd_generate_sample
    output_dir = Path("tests/output_integration")
    try:
        if output_dir.exists():
            import shutil
            shutil.rmtree(output_dir)
        args = type("Args", (), {"dir": str(output_dir)})()
        result = cmd_generate_sample(args)
        assert result == 0
        # Check that files were created
        assert output_dir.exists()
        gpkg_clean = output_dir / "synthetic_map_clean.gpkg"
        gpkg_errors = output_dir / "synthetic_map_errors.gpkg"
        gpkg_roads = output_dir / "reference_roads.gpkg"
        assert gpkg_clean.exists()
        assert gpkg_errors.exists()
        assert gpkg_roads.exists()
    finally:
        if output_dir.exists():
            import shutil
            shutil.rmtree(output_dir)