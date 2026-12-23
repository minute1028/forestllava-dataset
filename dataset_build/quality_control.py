#!/usr/bin/env python3
"""检查三模态影像、标签字段和 sample_id 关联。

脚本检查文件可读性、波段数量、空间尺寸、像素有效性和必要的标签字段。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

MODALITY_DIRS = {"optical": "光学", "msi": "多光谱", "sar": "SAR"}
EXPECTED = {"optical": (4, 100), "msi": (12, 6), "sar": (2, 6)}
REQUIRED_RECORD_FIELDS = {
    "sample_id", "level0", "level1_family", "level2_genus", "level3_species",
    "year", "longitude", "latitude",
}
GEO_FIELDS = (
    "longitude", "latitude", "elevation", "slope", "aspect",
    "soil_moisture_0_5cm", "soil_moisture_5_15cm", "soil_moisture_15_30cm",
    *(f"bio{i:02d}" for i in range(1, 20)),
)


def find_image(root: Path, modality: str, sid: int) -> Path | None:
    """按 sample_id 查找一个模态的影像文件。"""
    directory = root / MODALITY_DIRS[modality]
    matches = sorted(directory.glob(f"{sid}_*.tif"))
    return matches[0] if matches else None


def check_image(path: Path, bands: int, dim: int) -> str | None:
    """检查单个 GeoTIFF，返回可读的失败原因。"""
    if not path.exists() or path.stat().st_size == 0:
        return "missing_or_empty_file"
    try:
        with rasterio.open(path) as ds:
            if ds.count != bands:
                return f"unexpected_band_count:{ds.count}"
            if ds.width != dim or ds.height != dim:
                return f"unexpected_size:{ds.width}x{ds.height}"
            data = ds.read()
            if not np.isfinite(data).all():
                return "non_finite_pixel"
            if any(np.all(channel == 0) for channel in data):
                return "all_zero_band"
            if all(float(channel.std()) == 0.0 for channel in data):
                return "all_constant_image"
    except Exception as exc:
        return f"unreadable_tif:{type(exc).__name__}"
    return None


def check_labels(labels_root: Path | None, sid: int) -> str | None:
    """检查文本标签、辅助地理记录和 sample_id 关联。"""
    if labels_root is None:
        return None
    text_path = next(
        (path for path in (labels_root / f"{sid}.text.json", labels_root / f"{sid}.text")
         if path.exists()),
        labels_root / f"{sid}.text.json",
    )
    aux_path = next(
        (path for path in (labels_root / f"{sid}.auxiliary.json", labels_root / f"{sid}.auxiliary")
         if path.exists()),
        labels_root / f"{sid}.auxiliary.json",
    )
    if not text_path.exists() or not aux_path.exists():
        return "missing_label_json"
    try:
        text = json.loads(text_path.read_text(encoding="utf-8"))
        aux = json.loads(aux_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return f"invalid_label_json:{type(exc).__name__}"
    required_text = {"level0", "level1_family", "level2_genus", "level3_species"}
    required_aux = set(GEO_FIELDS)
    if not required_text.issubset(text) or not required_aux.issubset(aux):
        return "incomplete_label_json"
    try:
        if int(aux.get("sample_id", sid)) != sid:
            return "label_sample_id_mismatch"
    except (TypeError, ValueError):
        return "label_sample_id_mismatch"
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="三模态影像和标签的自动质量核验")
    parser.add_argument("--records", required=True, type=Path, help="点位记录 CSV")
    parser.add_argument(
        "--imagery-root", required=True, type=Path,
        help="包含 光学/多光谱/SAR 三个目录的根目录",
    )
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--labels-root", type=Path, default=None)
    args = parser.parse_args()

    records = pd.read_csv(args.records)
    missing_columns = REQUIRED_RECORD_FIELDS - set(records.columns)
    if missing_columns:
        raise ValueError(f"records 缺少必要字段: {sorted(missing_columns)}")
    if records["sample_id"].isna().any() or records["sample_id"].duplicated().any():
        raise ValueError("records 中的 sample_id 必须存在且唯一")

    rows: list[dict[str, object]] = []
    for row in records.itertuples(index=False):
        sid = int(row.sample_id)
        paths: dict[str, Path | None] = {}
        errors: list[str] = []
        for field in REQUIRED_RECORD_FIELDS - {"sample_id"}:
            value = getattr(row, field, None)
            if pd.isna(value) or (isinstance(value, str) and not value.strip()):
                errors.append(f"record:missing_{field}")
        for modality, (bands, dim) in EXPECTED.items():
            path = find_image(args.imagery_root, modality, sid)
            paths[modality] = path
            if path is None:
                errors.append(f"{modality}:missing_modality_file")
            else:
                reason = check_image(path, bands, dim)
                if reason:
                    errors.append(f"{modality}:{reason}")
        label_reason = check_labels(args.labels_root, sid)
        if label_reason:
            errors.append(f"labels:{label_reason}")

        rows.append({
            "sample_id": sid,
            "automatic_valid": not errors,
            "automatic_reasons": "|".join(errors),
            "optical_file": paths["optical"].name if paths["optical"] else "",
            "msi_file": paths["msi"].name if paths["msi"] else "",
            "sar_file": paths["sar"].name if paths["sar"] else "",
        })

    result = pd.DataFrame(rows)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    result.to_csv(args.output_dir / "qc_manifest.csv", index=False)
    invalid = result.loc[~result["automatic_valid"], "automatic_reasons"]
    reason_counts: dict[str, int] = {}
    for value in invalid:
        for reason in str(value).split("|"):
            if reason:
                reason_counts[reason] = reason_counts.get(reason, 0) + 1
    summary = {
        "input": len(result),
        "automatic_valid": int(result["automatic_valid"].sum()),
        "automatic_invalid": int((~result["automatic_valid"]).sum()),
        "reasons": reason_counts,
    }
    (args.output_dir / "qc_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
