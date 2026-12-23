#!/usr/bin/env python3
"""Filter initial 8:1:1 split CSV files using automatic quality-control results."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path


def read_valid_ids(qc_manifest: Path) -> set[str]:
    """Return sample IDs marked automatic_valid in a quality_control.py manifest."""
    with qc_manifest.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        missing = {"sample_id", "automatic_valid"} - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"QC manifest misses columns: {sorted(missing)}")
        valid: set[str] = set()
        for row in reader:
            sample_id = str(row.get("sample_id", "")).strip()
            flag = str(row.get("automatic_valid", "")).strip().lower()
            if sample_id and flag in {"true", "1", "yes"}:
                valid.add(sample_id)
    return valid


def filter_split(source: Path, target: Path, valid_ids: set[str]) -> tuple[int, int]:
    """Copy a split CSV keeping rows whose sample_id passed automatic QC."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with source.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        fieldnames = list(reader.fieldnames or [])
        if "sample_id" not in fieldnames:
            raise ValueError(f"{source} misses sample_id column")
        rows = list(reader)
    kept_rows = [row for row in rows if str(row.get("sample_id", "")).strip() in valid_ids]
    with target.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(kept_rows)
    return len(kept_rows), len(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Filter split CSV files with automatic QC results")
    parser.add_argument("--qc-manifest", required=True, type=Path)
    parser.add_argument("--input-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--splits", default="train,val,test", help="Comma-separated split names")
    args = parser.parse_args()

    valid_ids = read_valid_ids(args.qc_manifest)
    names = [name.strip() for name in args.splits.split(",") if name.strip()]
    for name in names:
        source = args.input_dir / f"{name}.csv"
        target = args.output_dir / f"{name}.csv"
        kept, total = filter_split(source, target, valid_ids)
        print(f"{name}: {kept} / {total} samples kept -> {target}")


if __name__ == "__main__":
    main()
