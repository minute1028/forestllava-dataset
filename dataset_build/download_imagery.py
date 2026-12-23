#!/usr/bin/env python3
"""使用 Google Earth Engine 下载与 GGT 点位时空对应的三模态影像。

每个样本以 NAIP 的实际获取年月作为 Sentinel 时间窗口的锚点。三类影像
均导出到同一 60 m patch，并将下载状态和失败原因写入 manifest。
"""
from __future__ import annotations

import argparse
import csv
import math
import os
import random
import re
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from threading import Lock

import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer

try:
    import ee
except ImportError as exc:  # pragma: no cover - depends on local GEE installation
    raise SystemExit("请先安装 earthengine-api: pip install earthengine-api") from exc

PATCH_METERS = 60.0
NAIP_SIZE = 100
SENTINEL_SIZE = 6
MODALITY_DIRS = {"optical": "光学", "msi": "多光谱", "sar": "SAR"}
S2_BANDS = ["B1", "B2", "B3", "B4", "B5", "B6", "B7", "B8", "B8A", "B9", "B11", "B12"]
WRITE_LOCK = Lock()


def utm_epsg(lon: float, lat: float) -> str:
    zone = int(math.floor((lon + 180.0) / 6.0) + 1)
    return f"EPSG:{32700 + zone if lat < 0 else 32600 + zone}"


def patch_region(lon: float, lat: float):
    return ee.Geometry.Point([lon, lat]).buffer(PATCH_METERS / 2).bounds()


def month_shift(year: int, month: int, offset: float) -> tuple[int, int]:
    """偏移月份并处理跨年边界。"""
    value = month + offset
    while value <= 0:
        value += 12
        year -= 1
    while value > 12:
        value -= 12
        year += 1
    shifted = int(value)
    shifted = max(1, min(12, shifted))
    return year, shifted


def get_naip(point, year: int):
    # Earth Engine includes the start date and excludes the end date.
    windows = (
        (f"{year}-06-01", f"{year}-09-30"),
        (f"{year - 1}-06-01", f"{year + 1}-09-30"),
        (f"{year - 1}-03-01", f"{year + 1}-11-30"),
    )
    for start, end in windows:
        collection = (
            ee.ImageCollection("USDA/NAIP/DOQQ")
            .filterDate(start, end)
            .filterBounds(point)
            .sort("system:time_start", False)
        )
        if int(collection.size().getInfo()) == 0:
            continue
        image = ee.Image(collection.first())
        info = ee.Dictionary({
            "year": ee.Date(image.get("system:time_start")).get("year"),
            "month": ee.Date(image.get("system:time_start")).get("month"),
        }).getInfo()
        return image.select(["R", "G", "B", "N"]), int(info["year"]), int(info["month"])
    raise RuntimeError("NAIP 在所有检索窗口内均无覆盖")


def sentinel_window(year: int, month: int) -> tuple[str, str]:
    sy, sm = month_shift(year, month, -1.5)
    ey, em = month_shift(year, month, 1.5)
    return f"{sy:04d}-{sm:02d}-01", f"{ey:04d}-{em:02d}-28"


def get_s2(point, year: int, month: int):
    start, end = sentinel_window(year, month)
    collection = (
        ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
        .filterDate(start, end)
        .filterBounds(point)
        .select(S2_BANDS)
    )
    if int(collection.size().getInfo()) == 0:
        raise RuntimeError(f"Sentinel-2 时间窗口无有效影像: {start} 至 {end}")
    return collection.median()


def get_s1(point, year: int, month: int):
    start, end = sentinel_window(year, month)
    collection = (
        ee.ImageCollection("COPERNICUS/S1_GRD")
        .filterDate(start, end)
        .filterBounds(point)
        .filter(ee.Filter.eq("instrumentMode", "IW"))
        .filter(ee.Filter.listContains("transmitterReceiverPolarisation", "VV"))
        .filter(ee.Filter.listContains("transmitterReceiverPolarisation", "VH"))
        .select(["VV", "VH"])
    )
    if int(collection.size().getInfo()) == 0:
        raise RuntimeError(f"Sentinel-1 时间窗口无 IW VV/VH 影像: {start} 至 {end}")
    linear = collection.map(lambda image: ee.Image(10).pow(image.divide(10)))
    return linear.mean().log10().multiply(10)


def validate_tif(path: Path, bands: int, dim: int) -> None:
    with rasterio.open(path) as ds:
        if (ds.count, ds.width, ds.height) != (bands, dim, dim):
            raise RuntimeError(f"影像尺寸或波段数不符: {path.name}")
        data = ds.read()
        if not np.isfinite(data).all():
            raise RuntimeError(f"影像含非有限像素: {path.name}")
        if any(np.all(channel == 0) for channel in data):
            raise RuntimeError(f"影像含全零波段: {path.name}")
        if all(float(channel.std()) == 0.0 for channel in data):
            raise RuntimeError(f"影像所有波段为常数: {path.name}")


def download_image(image, path: Path, region, crs: str, dim: int, bands: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(prefix=path.stem + "_", suffix=".part", dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
    try:
        url = image.getDownloadURL({
            "region": region,
            "dimensions": f"{dim}x{dim}",
            "crs": crs,
            "format": "GEO_TIFF",
            "filePerBand": False,
        })
        import requests
        response = requests.get(url, stream=True, timeout=180)
        response.raise_for_status()
        with temporary.open("wb") as handle:
            for chunk in response.iter_content(chunk_size=1024 * 64):
                if chunk:
                    handle.write(chunk)
        validate_tif(temporary, bands, dim)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def process_row(row: dict[str, object], roots: dict[str, Path], retries: int) -> dict[str, object]:
    sid = int(row["sample_id"])
    species = str(row["level3_species"]).strip()
    species_cn = row.get("species_cn")
    if pd.isna(species_cn) or not str(species_cn).strip():
        species_cn = species
    prefix = re.sub(r'[\\/:*?"<>|\s]', "_", f"{sid}_{species}_{str(species_cn).strip()}")
    paths = {
        "optical": roots["optical"] / f"{prefix}_US_光学.tif",
        "msi": roots["msi"] / f"{prefix}_US_多光谱.tif",
        "sar": roots["sar"] / f"{prefix}_US_SAR.tif",
    }
    if all(path.exists() and path.stat().st_size > 0 for path in paths.values()):
        return {"sample_id": sid, "status": "cached", "stage": "complete", "reason": ""}
    lon, lat = float(row["longitude"]), float(row["latitude"])
    year = int(row["year"])
    point = ee.Geometry.Point([lon, lat])
    region = patch_region(lon, lat)
    crs = utm_epsg(lon, lat)
    last_error = ""
    stage = "naip"
    for attempt in range(retries):
        try:
            stage = "naip"
            optical, ref_year, ref_month = get_naip(point, year)
            stage = "sentinel"
            s2 = get_s2(point, ref_year, ref_month)
            s1 = get_s1(point, ref_year, ref_month)
            stage = "export"
            download_image(optical, paths["optical"], region, crs, NAIP_SIZE, 4)
            download_image(s2, paths["msi"], region, crs, SENTINEL_SIZE, 12)
            download_image(s1, paths["sar"], region, crs, SENTINEL_SIZE, 2)
            return {
                "sample_id": sid, "status": "downloaded", "stage": "complete", "reason": "",
                "naip_year": ref_year, "naip_month": ref_month,
            }
        except Exception as exc:  # keep a per-record failure so other records continue
            last_error = f"{type(exc).__name__}: {exc}"
            for path in paths.values():
                if path.suffix == ".part":
                    path.unlink(missing_ok=True)
            if attempt + 1 < retries:
                time.sleep(min(30.0, 2.0 ** attempt + random.random()))
    return {"sample_id": sid, "status": "failed", "stage": stage, "reason": last_error}


def main() -> None:
    parser = argparse.ArgumentParser(description="下载与 GGT 点位对应的 NAIP、Sentinel-2 和 Sentinel-1 影像")
    parser.add_argument("--csv", required=True, type=Path, help="包含 sample_id、year、longitude、latitude、level3_species 的 CSV")
    parser.add_argument("--imagery-root", required=True, type=Path, help="输出影像根目录")
    parser.add_argument("--split", default="all", help="清单名称，例如 train、val 或 test")
    parser.add_argument("--ee-project", required=True, help="Google Earth Engine Cloud Project ID")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--retries", type=int, default=2)
    args = parser.parse_args()
    df = pd.read_csv(args.csv)
    required = {"sample_id", "year", "longitude", "latitude", "level3_species"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"输入 CSV 缺少字段: {sorted(missing)}")
    species_names = pd.read_csv(Path(__file__).parent / "configs" / "formal_species_lists.csv")
    chinese_names = species_names.drop_duplicates("level3_species").set_index("level3_species")["species_cn"]
    mapped_names = df["level3_species"].str.strip().map(chinese_names)
    if "species_cn" in df.columns:
        df["species_cn"] = df["species_cn"].replace(r"^\s*$", np.nan, regex=True).fillna(mapped_names)
    else:
        df["species_cn"] = mapped_names
    df = df.iloc[args.start:]
    if args.limit is not None:
        df = df.iloc[:args.limit]
    roots = {name: args.imagery_root / MODALITY_DIRS[name] for name in ("optical", "msi", "sar")}
    for path in roots.values():
        path.mkdir(parents=True, exist_ok=True)
    manifest_dir = args.imagery_root / "manifests"
    manifest_dir.mkdir(parents=True, exist_ok=True)
    ee.Initialize(project=args.ee_project)
    rows = df.to_dict("records")
    results: list[dict[str, object]] = []
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = [pool.submit(process_row, row, roots, max(1, args.retries)) for row in rows]
        for index, future in enumerate(as_completed(futures), start=1):
            result = future.result()
            results.append(result)
            with WRITE_LOCK:
                print(f"[{index}/{len(futures)}] {result['sample_id']} {result['status']} {result.get('reason', '')}")
    manifest = pd.DataFrame(results).sort_values("sample_id")
    manifest.to_csv(manifest_dir / f"{args.split}_download_manifest.csv", index=False)
    manifest.loc[manifest["status"] == "failed"].to_csv(
        manifest_dir / f"{args.split}_failed.csv", index=False
    )
    print(f"完成: {len(manifest)} 条，成功或缓存 {int(manifest.status.isin(['downloaded', 'cached']).sum())} 条，失败 {int((manifest.status == 'failed').sum())} 条")


if __name__ == "__main__":
    main()
