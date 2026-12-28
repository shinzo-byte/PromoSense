#!/usr/bin/env python3
"""Fail-fast validation for the reproducible Phase 1 deliverables."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path
from typing import List, Tuple

import nbformat
import pandas as pd

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from src.data_loader import EXPECTED_FILES, validate_expected_files


REQUIRED_PROJECT_FILES = (
    "README.md",
    "PROJECT_PROGRESS.md",
    "requirements.txt",
    ".gitignore",
    ".env.example",
    "scripts/download_dataset.py",
    "scripts/build_dataset_inventory.py",
    "scripts/create_phase1_notebook.py",
    "src/data_loader.py",
    "docs/business_problem.md",
    "docs/dataset_inventory.md",
    "docs/data_dictionary.md",
    "docs/database_schema.md",
    "notebooks/01_dataset_understanding.ipynb",
    "reports/dataset_inventory.csv",
    "reports/data_dictionary.csv",
    "reports/dataset_profile.json",
    "reports/relationship_checks.csv",
    ".github/workflows/tests.yml",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate PromoSense Phase 1 artifacts.")
    parser.add_argument(
        "--allow-missing-data",
        action="store_true",
        help="Validate committed artifacts on CI, where licensed raw files are intentionally absent.",
    )
    return parser.parse_args()


def _check_notebook(path: Path) -> List[str]:
    failures: List[str] = []
    try:
        notebook = nbformat.read(path, as_version=4)
        nbformat.validate(notebook)
    except Exception as exc:
        return [f"Notebook is not valid nbformat JSON: {exc}"]
    if not notebook.cells:
        failures.append("Notebook contains no cells")
    if not any(cell.cell_type == "markdown" for cell in notebook.cells):
        failures.append("Notebook has no teaching Markdown cells")
    if not any(cell.cell_type == "code" for cell in notebook.cells):
        failures.append("Notebook has no executable code cells")
    for index, cell in enumerate(notebook.cells):
        if cell.cell_type != "code":
            continue
        if cell.get("execution_count") is None:
            failures.append(f"Notebook cell {index} has no recorded execution")
        for output in cell.get("outputs", []):
            if output.get("output_type") == "error":
                failures.append(
                    f"Notebook cell {index} contains stored error: {output.get('ename')}"
                )
    return failures


def _check_reports(root: Path) -> List[str]:
    failures: List[str] = []
    inventory = pd.read_csv(root / "reports" / "dataset_inventory.csv")
    dictionary = pd.read_csv(root / "reports" / "data_dictionary.csv")
    relationships = pd.read_csv(root / "reports" / "relationship_checks.csv")
    expected_tables = {Path(name).stem for name in EXPECTED_FILES}
    actual_tables = set(inventory["table"])
    if actual_tables != expected_tables:
        failures.append(
            f"Inventory tables differ: expected {sorted(expected_tables)}, got {sorted(actual_tables)}"
        )
    if len(dictionary) != int(inventory["columns"].sum()):
        failures.append("Dictionary row count does not equal the inventory column total")
    if (inventory["rows"] <= 0).any():
        failures.append("One or more inventory tables has no rows")
    if relationships.empty:
        failures.append("Relationship checks are empty")
    return failures


def _check_git_safety(root: Path) -> List[str]:
    failures: List[str] = []
    if not (root / ".git").exists():
        return failures
    result = subprocess.run(
        ["git", "ls-files"], cwd=root, check=False, capture_output=True, text=True
    )
    tracked = set(result.stdout.splitlines())
    unsafe = [
        path
        for path in tracked
        if (
            path.startswith(("data/raw/", "data/.kagglehub-cache/", "data/complete-journey-"))
            and not path.endswith(".gitkeep")
        )
    ]
    secret_names = {".env", "kaggle.json"}
    unsafe.extend(path for path in tracked if Path(path).name in secret_names)
    if unsafe:
        failures.append(f"Sensitive/raw files are tracked by Git: {sorted(set(unsafe))}")
    return failures


def main() -> int:
    args = parse_args()
    failures: List[str] = []
    for relative_path in REQUIRED_PROJECT_FILES:
        path = REPOSITORY_ROOT / relative_path
        if not path.is_file() or path.stat().st_size == 0:
            failures.append(f"Missing or empty required artifact: {relative_path}")

    raw_dir = REPOSITORY_ROOT / "data" / "raw"
    _, missing = validate_expected_files(raw_dir)
    if missing and not args.allow_missing_data:
        failures.append("Missing/empty raw source files: " + ", ".join(missing))

    notebook_path = REPOSITORY_ROOT / "notebooks" / "01_dataset_understanding.ipynb"
    if notebook_path.is_file():
        failures.extend(_check_notebook(notebook_path))
    report_paths = [
        REPOSITORY_ROOT / "reports" / "dataset_inventory.csv",
        REPOSITORY_ROOT / "reports" / "data_dictionary.csv",
        REPOSITORY_ROOT / "reports" / "relationship_checks.csv",
    ]
    if all(path.is_file() for path in report_paths):
        try:
            failures.extend(_check_reports(REPOSITORY_ROOT))
        except Exception as exc:
            failures.append(f"Generated report validation failed: {exc}")
    failures.extend(_check_git_safety(REPOSITORY_ROOT))

    if failures:
        print("Phase 1 validation FAILED:")
        for failure in failures:
            print(f"  - {failure}")
        return 1
    print("Phase 1 validation PASSED")
    print(f"  Required artifacts: {len(REQUIRED_PROJECT_FILES)}")
    print(f"  Raw-data requirement: {'skipped for CI' if args.allow_missing_data else 'verified'}")
    print("  Notebook structure, measured reports, and Git safety checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
