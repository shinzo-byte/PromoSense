#!/usr/bin/env python3
"""Download the real Dunnhumby Complete Journey dataset reproducibly.

The downloader tries KaggleHub first and falls back to Kaggle's public dataset
archive endpoint. It never reads, prints, or stores API tokens. Raw data remains
under ``data/raw`` and is intentionally excluded from Git.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import requests

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from src.data_loader import DATASET_HANDLE, EXPECTED_FILES, validate_expected_files
from src.utils import atomic_write_json, human_bytes, sha256_file


PUBLIC_DOWNLOAD_URL = f"https://www.kaggle.com/api/v1/datasets/download/{DATASET_HANDLE}"
PUBLIC_METADATA_URL = f"https://www.kaggle.com/api/v1/datasets/view/{DATASET_HANDLE}"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download and verify the Complete Journey source CSVs.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=REPOSITORY_ROOT / "data" / "raw",
        help="Directory for extracted raw CSV files.",
    )
    parser.add_argument(
        "--method",
        choices=("auto", "kagglehub", "public-api"),
        default="auto",
        help="Acquisition method. auto tries KaggleHub, then the public API.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-download and replace the eight known source files.",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Validate existing files without accessing the network.",
    )
    parser.add_argument("--timeout", type=int, default=120, help="HTTP timeout in seconds.")
    return parser.parse_args()


def _copy_expected_files(source_dir: Path, output_dir: Path, force: bool) -> None:
    """Copy known CSVs from a KaggleHub cache directory using atomic replacements."""

    source_by_name = {path.name: path for path in source_dir.rglob("*.csv")}
    absent = [name for name in EXPECTED_FILES if name not in source_by_name]
    if absent:
        raise RuntimeError(f"KaggleHub download is missing expected files: {absent}")
    output_dir.mkdir(parents=True, exist_ok=True)
    for name in EXPECTED_FILES:
        destination = output_dir / name
        if destination.exists() and destination.stat().st_size > 0 and not force:
            continue
        with tempfile.NamedTemporaryFile(
            prefix=f".{name}.", suffix=".part", dir=str(output_dir), delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)
        try:
            shutil.copy2(source_by_name[name], temporary_path)
            if temporary_path.stat().st_size == 0:
                raise RuntimeError(f"Downloaded file is empty: {name}")
            os.replace(temporary_path, destination)
        finally:
            try:
                temporary_path.unlink()
            except FileNotFoundError:
                pass


def download_with_kagglehub(output_dir: Path, force: bool) -> None:
    """Use KaggleHub's cache, then copy the verified source files locally."""

    cache_dir = output_dir.parent / ".kagglehub-cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    previous_cache = os.environ.get("KAGGLEHUB_CACHE")
    os.environ["KAGGLEHUB_CACHE"] = str(cache_dir)
    try:
        import kagglehub

        downloaded = Path(
            kagglehub.dataset_download(DATASET_HANDLE, force_download=force)
        ).resolve()
        _copy_expected_files(downloaded, output_dir, force=force)
    finally:
        if previous_cache is None:
            os.environ.pop("KAGGLEHUB_CACHE", None)
        else:
            os.environ["KAGGLEHUB_CACHE"] = previous_cache


def _safe_zip_members(archive: zipfile.ZipFile) -> List[zipfile.ZipInfo]:
    """Select expected top-level files and reject archive path traversal."""

    expected = set(EXPECTED_FILES)
    selected: Dict[str, zipfile.ZipInfo] = {}
    for member in archive.infolist():
        member_path = Path(member.filename)
        if member_path.is_absolute() or ".." in member_path.parts:
            raise RuntimeError(f"Unsafe archive member: {member.filename}")
        if member.is_dir():
            continue
        name = member_path.name
        if name in expected:
            if name in selected or member.file_size == 0:
                raise RuntimeError(f"Duplicate or empty archive member: {name}")
            selected[name] = member
    missing = sorted(expected.difference(selected))
    if missing:
        raise RuntimeError(f"Kaggle archive is missing expected files: {missing}")
    return [selected[name] for name in EXPECTED_FILES]


def download_with_public_api(output_dir: Path, force: bool, timeout: int) -> None:
    """Stream Kaggle's public ZIP and atomically extract the expected CSVs."""

    output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix="complete-journey-", dir=str(output_dir.parent)
    ) as download_dir:
        archive_path = Path(download_dir) / "dataset.zip"
        with requests.get(
            PUBLIC_DOWNLOAD_URL, stream=True, timeout=timeout
        ) as response, archive_path.open("wb") as temporary:
            response.raise_for_status()
            for block in response.iter_content(chunk_size=1024 * 1024):
                if block:
                    temporary.write(block)
        if not zipfile.is_zipfile(archive_path):
            raise RuntimeError("Kaggle response was not a valid ZIP archive")
        with zipfile.ZipFile(archive_path) as archive:
            for member in _safe_zip_members(archive):
                destination = output_dir / Path(member.filename).name
                if destination.exists() and destination.stat().st_size > 0 and not force:
                    continue
                with tempfile.NamedTemporaryFile(
                    prefix=f".{destination.name}.",
                    suffix=".part",
                    dir=str(output_dir),
                    delete=False,
                ) as temporary_output:
                    partial_path = Path(temporary_output.name)
                try:
                    with archive.open(member) as source, partial_path.open("wb") as target:
                        shutil.copyfileobj(source, target, length=1024 * 1024)
                    if partial_path.stat().st_size != member.file_size:
                        raise RuntimeError(f"Extracted size differs: {destination.name}")
                    os.replace(partial_path, destination)
                finally:
                    try:
                        partial_path.unlink()
                    except FileNotFoundError:
                        pass


def fetch_public_metadata(timeout: int) -> Dict[str, Any]:
    """Fetch non-sensitive Kaggle metadata; return an error field if unavailable."""

    try:
        response = requests.get(PUBLIC_METADATA_URL, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
        return {
            "dataset_id": payload.get("id"),
            "title": payload.get("title"),
            "current_version_number": payload.get("currentVersionNumber"),
            "last_updated": payload.get("lastUpdated"),
            "license_name": payload.get("licenseName")
            or (payload.get("licenses") or [{}])[0].get("name"),
            "total_bytes": payload.get("totalBytes"),
        }
    except Exception as exc:  # metadata failure must not invalidate verified files
        return {"metadata_error": f"{type(exc).__name__}: {exc}"}


def build_manifest(
    output_dir: Path,
    source_method: str,
    timeout: int,
    fetch_metadata: bool = True,
) -> Dict[str, Any]:
    """Build a local provenance manifest with sizes and SHA-256 checksums."""

    files = []
    for name in EXPECTED_FILES:
        path = output_dir / name
        files.append(
            {
                "name": name,
                "bytes": path.stat().st_size,
                "size": human_bytes(path.stat().st_size),
                "sha256": sha256_file(path),
            }
        )
    return {
        "dataset_handle": DATASET_HANDLE,
        "dataset_url": f"https://www.kaggle.com/datasets/{DATASET_HANDLE}",
        "source_method": source_method,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "raw_data_committed_to_git": False,
        "metadata": (
            fetch_public_metadata(timeout)
            if fetch_metadata
            else {"status": "network metadata lookup skipped by --check-only"}
        ),
        "files": files,
    }


def main() -> int:
    args = parse_args()
    output_dir = args.output_dir.expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    _, missing = validate_expected_files(output_dir)
    source_method = "existing verified files"

    if args.check_only:
        if missing:
            print(f"Validation failed; missing or empty: {', '.join(missing)}", file=sys.stderr)
            return 1
    elif not missing and not args.force:
        print("All eight source files already exist; skipping download.")
    else:
        errors: List[str] = []
        if args.method in {"auto", "kagglehub"}:
            try:
                print("Downloading with KaggleHub...")
                download_with_kagglehub(output_dir, force=args.force)
                source_method = "kagglehub"
            except Exception as exc:
                errors.append(f"KaggleHub: {type(exc).__name__}")
                if args.method == "kagglehub":
                    raise RuntimeError(errors[-1]) from None
                print(f"KaggleHub was unavailable ({errors[-1]}). Trying public API.")
        _, still_missing = validate_expected_files(output_dir)
        if args.method == "public-api" or still_missing or errors:
            try:
                print("Downloading from Kaggle's public dataset API...")
                download_with_public_api(output_dir, force=args.force, timeout=args.timeout)
                source_method = "kaggle public API"
            except Exception as exc:
                errors.append(f"Public API: {type(exc).__name__}")
                raise RuntimeError("Dataset download failed. " + " | ".join(errors)) from None

    _, missing = validate_expected_files(output_dir)
    if missing:
        print(f"Validation failed; missing or empty: {', '.join(missing)}", file=sys.stderr)
        return 1

    manifest_path = output_dir / "dataset_manifest.json"
    manifest = build_manifest(
        output_dir,
        source_method,
        args.timeout,
        fetch_metadata=not args.check_only,
    )
    if args.check_only and manifest_path.is_file():
        try:
            prior_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if prior_manifest.get("metadata"):
                manifest["metadata"] = prior_manifest["metadata"]
            if prior_manifest.get("source_method"):
                manifest["source_method"] = prior_manifest["source_method"]
        except (OSError, ValueError, TypeError):
            # File verification has already succeeded; replace a malformed local
            # manifest with a fresh, explicitly offline one.
            pass
    atomic_write_json(manifest_path, manifest)
    print(f"Verified {len(EXPECTED_FILES)} CSV files in {output_dir}")
    for record in manifest["files"]:
        print(f"  {record['name']}: {record['size']} | sha256={record['sha256'][:12]}...")
    print(f"Local manifest: {manifest_path}")
    print("Raw files and this local manifest must remain excluded from Git.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
