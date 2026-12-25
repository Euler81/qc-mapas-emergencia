"""Test del comando review."""

from argparse import Namespace

from src.cli import cmd_review


def test_review_sample(tmp_path, capsys):
    args = Namespace(input="data/sample/synthetic_map_clean.gpkg", out=str(tmp_path), memo=None, referencia=None)
    assert cmd_review(args) == 0
    output = capsys.readouterr().out
    assert "SINTÉTICOS" in output
    assert "flood_extent" in output
