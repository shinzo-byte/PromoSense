"""Unit tests for Phase 1 data loading and profiling logic."""

from __future__ import annotations

import zipfile
from io import BytesIO
from pathlib import Path

import pandas as pd
import pytest

from scripts.download_dataset import _safe_zip_members, download_with_public_api
from src.data_loader import (
    EXPECTED_FILES,
    discover_csv_files,
    profile_csv,
    read_csv_sample,
    validate_expected_files,
)


def test_discovery_and_sample_read_are_deterministic(tmp_path: Path) -> None:
    second = tmp_path / "z.csv"
    first = tmp_path / "a.csv"
    pd.DataFrame({"value": [1, 2, 3]}).to_csv(second, index=False)
    pd.DataFrame({"value": [4, 5]}).to_csv(first, index=False)

    assert [path.name for path in discover_csv_files(tmp_path)] == ["a.csv", "z.csv"]
    assert read_csv_sample(second, rows=2)["value"].tolist() == [1, 2]
    with pytest.raises(ValueError, match="positive"):
        read_csv_sample(first, rows=0)


def test_validate_expected_files_reports_missing_and_empty(tmp_path: Path) -> None:
    first = tmp_path / EXPECTED_FILES[0]
    first.write_text("CAMPAIGN\n1\n", encoding="utf-8")
    (tmp_path / EXPECTED_FILES[1]).touch()

    present, missing = validate_expected_files(tmp_path)

    assert present == [first]
    assert EXPECTED_FILES[1] in missing
    assert len(missing) == len(EXPECTED_FILES) - 1


def test_profile_csv_counts_rows_missing_and_duplicates(tmp_path: Path) -> None:
    path = tmp_path / "campaign_desc.csv"
    frame = pd.DataFrame(
        {
            "DESCRIPTION": ["Type A", "Type B", "Type B"],
            "CAMPAIGN": [1, 2, 2],
            "START_DAY": [10, 20, 20],
            "END_DAY": [15, None, None],
        }
    )
    frame.to_csv(path, index=False)

    profile, dictionary = profile_csv(path, chunk_size=2, temporary_dir=tmp_path)

    assert profile.rows == 3
    assert profile.columns == 4
    assert profile.missing_values == 2
    assert profile.duplicate_records == 1
    assert profile.candidate_key_duplicates == "CAMPAIGN: 1"
    assert "START_DAY=10..20" in profile.time_coverage
    assert len(dictionary) == 4
    campaign_row = next(row for row in dictionary if row["column"] == "CAMPAIGN")
    assert campaign_row["unique_count"] == 2
    assert campaign_row["example_format"] == "<anonymized identifier>"
    assert not list(tmp_path.glob("*.uint64"))


def test_zip_member_validation_rejects_path_traversal(tmp_path: Path) -> None:
    archive_path = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("../campaign_desc.csv", "CAMPAIGN\n1\n")

    with zipfile.ZipFile(archive_path) as archive:
        with pytest.raises(RuntimeError, match="Unsafe archive member"):
            _safe_zip_members(archive)


def test_public_downloader_extracts_expected_members_without_network(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    archive_bytes = BytesIO()
    with zipfile.ZipFile(archive_bytes, mode="w") as archive:
        for name in EXPECTED_FILES:
            archive.writestr(name, "field\nvalue\n")

    class DownloadResponse:
        def __enter__(self):
            return self

        def __exit__(self, *exception):
            return False

        def raise_for_status(self):
            return None

        def iter_content(self, chunk_size):
            yield archive_bytes.getvalue()

    monkeypatch.setattr(
        "scripts.download_dataset.requests.get", lambda *args, **kwargs: DownloadResponse()
    )
    output_dir = tmp_path / "raw"
    download_with_public_api(output_dir, force=False, timeout=10)
    assert not validate_expected_files(output_dir)[1]
    assert (output_dir / "product.csv").read_text() == "field\nvalue\n"
    assert not list(tmp_path.glob("complete-journey-*"))
