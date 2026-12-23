#!/usr/bin/env python3
"""导出三模态预览图册和 sample_id 索引。

预览图使用模态专用的显示拉伸，不改变原始影像数据。
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio

MODALITY_DIRS = {"optical": "光学", "msi": "多光谱", "sar": "SAR"}


def normalize(image: np.ndarray) -> np.ndarray:
    image = image.astype(np.float32)
    finite = image[np.isfinite(image)]
    if finite.size == 0:
        return np.zeros_like(image, dtype=np.float32)
    lo, hi = np.percentile(finite, [2, 98])
    if hi <= lo:
        return np.zeros_like(image, dtype=np.float32)
    return np.clip((image - lo) / (hi - lo), 0, 1)


def read_preview(path: Path, mode: str) -> np.ndarray:
    with rasterio.open(path) as ds:
        data = ds.read()
    if mode == "optical":
        return np.moveaxis(normalize(data[:3]), 0, -1)
    if mode == "msi":
        # B8/B4/B3, zero-based indices 7, 3, 2
        return np.moveaxis(normalize(data[[7, 3, 2]]), 0, -1)
    sar = normalize(data[0])
    return np.repeat(sar[..., None], 3, axis=-1)


def find(root: Path, modality: str, sid: int) -> Path:
    matches = sorted((root / MODALITY_DIRS[modality]).glob(f"{sid}_*.tif"))
    if not matches:
        raise FileNotFoundError(f"{modality} 缺少 sample_id={sid}")
    return matches[0]


def main() -> None:
    parser = argparse.ArgumentParser(description="生成三模态预览图册和 sample_id 索引")
    parser.add_argument("--qc-manifest", required=True, type=Path)
    parser.add_argument("--imagery-root", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--batch-size", type=int, default=30)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    manifest = pd.read_csv(args.qc_manifest)
    if "sample_id" not in manifest:
        raise ValueError("qc_manifest 缺少 sample_id")
    if "automatic_valid" in manifest:
        manifest = manifest[manifest["automatic_valid"] == True].copy()  # noqa: E712
    if args.limit is not None:
        manifest = manifest.head(args.limit)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    index = pd.DataFrame({"sample_id": manifest["sample_id"].astype(int)})
    index.to_csv(args.output_dir / "preview_index.csv", index=False)
    ids = index["sample_id"].tolist()
    for batch_start in range(0, len(ids), args.batch_size):
        batch = ids[batch_start:batch_start + args.batch_size]
        cols = 3
        rows = len(batch)
        fig, axes = plt.subplots(rows, cols, figsize=(9, max(2, rows * 2.2)))
        axes = np.atleast_2d(axes)
        for row_index, sid in enumerate(batch):
            for col_index, modality in enumerate(("optical", "msi", "sar")):
                ax = axes[row_index, col_index]
                try:
                    ax.imshow(read_preview(find(args.imagery_root, modality, sid), modality))
                except Exception as exc:
                    ax.text(0.5, 0.5, type(exc).__name__, ha="center", va="center")
                ax.set_title(f"{sid} · {modality}", fontsize=8)
                ax.axis("off")
        fig.tight_layout()
        fig.savefig(args.output_dir / f"preview_{batch_start // args.batch_size:04d}.png", dpi=150)
        plt.close(fig)
    print(f"已生成 {len(ids)} 个样本的预览图和索引: {args.output_dir}")


if __name__ == "__main__":
    main()
