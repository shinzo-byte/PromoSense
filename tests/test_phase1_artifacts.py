"""Fast, offline checks for important committed Phase 1 assets."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import nbformat
import pytest


ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "script",
    [
        "scripts/download_dataset.py",
        "scripts/build_dataset_inventory.py",
        "scripts/validate_phase1.py",
    ],
)
def test_phase1_cli_help_is_executable(script: str) -> None:
    result = subprocess.run(
        [sys.executable, script, "--help"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert "usage:" in result.stdout.lower()


def test_notebook_is_valid_and_executed() -> None:
    path = ROOT / "notebooks" / "01_dataset_understanding.ipynb"
    notebook = nbformat.read(path, as_version=4)
    nbformat.validate(notebook)
    assert any(cell.cell_type == "markdown" for cell in notebook.cells)
    assert any(cell.cell_type == "code" for cell in notebook.cells)
    for cell in notebook.cells:
        if cell.cell_type == "code":
            assert cell.execution_count is not None
            assert all(output.output_type != "error" for output in cell.outputs)


def test_raw_data_ignore_rule_when_gitignore_present() -> None:
    gitignore = ROOT / ".gitignore"
    if not gitignore.exists():
        pytest.skip("Root agent has not created .gitignore yet")
    text = gitignore.read_text(encoding="utf-8")
    assert "data/raw" in text
    assert ".env" in text
    assert "kaggle.json" in text
