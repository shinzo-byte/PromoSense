#!/usr/bin/env python3
"""Create the reproducible Phase 2 Parquet/CSV snapshot and aggregate reports."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.preprocessing import clean_dataset
from src.utils import atomic_write_json


def write_report(audit: dict, reports_dir: Path) -> None:
    reports_dir.mkdir(parents=True, exist_ok=True)
    atomic_write_json(reports_dir / "phase2_quality.json", audit)
    columns = [
        "table", "raw_rows", "cleaned_rows", "rows_removed", "raw_null_cells",
        "cleaned_null_cells", "raw_memory_bytes", "cleaned_memory_bytes",
        "parquet_bytes", "csv_bytes", "key_duplicates_after",
    ]
    pd.DataFrame(audit["tables"])[columns].to_csv(
        reports_dir / "phase2_quality_summary.csv", index=False
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data" / "raw")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data" / "processed" / "phase2")
    parser.add_argument("--reports-dir", type=Path, default=ROOT / "reports")
    parser.add_argument("--chunk-size", type=int, default=250_000)
    parser.add_argument("--parquet-only", action="store_true", help="Skip CSV export")
    args = parser.parse_args()
    baseline = {
        Path(name).name: checksum
        for checksum, name in (
            line.split(maxsplit=1)
            for line in (ROOT / "reports" / "source_checksums.sha256").read_text().splitlines()
        )
    }
    audit = clean_dataset(
        args.data_dir,
        args.output_dir,
        chunk_size=args.chunk_size,
        csv_output=not args.parquet_only,
        expected_checksums=baseline,
    )
    write_report(audit, args.reports_dir)
    print(f"Snapshot ready at {args.output_dir}")


if __name__ == "__main__":
    main()
