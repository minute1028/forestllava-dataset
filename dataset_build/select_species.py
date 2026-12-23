#!/usr/bin/env python3
"""从 GlobalGeoTree 原始记录构建 US-50 或 US-200 的点位清单。

该脚本只负责记录筛选和按物种均衡抽样。影像下载、三模态质量控制和
训练/验证/测试划分分别由同目录的脚本完成。
"""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Iterable

import pandas as pd

REQUIRED = {
    "sample_id", "country_code", "level1_family", "level2_genus",
    "level3_species", "level0", "growth_form", "year", "longitude", "latitude",
}


def read_us_records(path: Path, chunksize: int = 200_000) -> pd.DataFrame:
    """读取原始 GGT，并保留 country_code=US 且标签、坐标和年份完整的记录。"""
    parts: list[pd.DataFrame] = []
    for chunk in pd.read_csv(path, chunksize=chunksize, low_memory=False):
        chunk.columns = [str(c).strip() for c in chunk.columns]
        missing = REQUIRED - set(chunk.columns)
        if missing:
            raise ValueError(f"输入 CSV 缺少必要字段: {sorted(missing)}")
        chunk["country_code"] = chunk["country_code"].astype(str).str.strip().str.upper()
        for col in ("longitude", "latitude", "year"):
            chunk[col] = pd.to_numeric(chunk[col], errors="coerce")
        for col in ("level0", "level1_family", "level2_genus", "level3_species", "growth_form"):
            chunk[col] = chunk[col].astype("string").str.strip()
        mask = (
            (chunk["country_code"] == "US")
            & chunk["longitude"].notna()
            & chunk["latitude"].notna()
            & chunk["year"].notna()
            & chunk["level3_species"].notna()
            & chunk["level1_family"].notna()
            & chunk["level2_genus"].notna()
        )
        parts.append(chunk.loc[mask].copy())
    if not parts:
        raise RuntimeError("没有找到满足 country_code=US 筛选条件的记录")
    return pd.concat(parts, ignore_index=True)


def parse_forms(value: str) -> set[str]:
    return {item.strip() for item in value.split(",") if item.strip()}


def select_records(
    records: pd.DataFrame,
    top_k: int,
    samples_per_species: int,
    seed: int,
    growth_forms: set[str],
    species_list: list[str] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    if growth_forms:
        candidates = records[records["growth_form"].isin(growth_forms)].copy()
    else:
        candidates = records.copy()
    counts = candidates["level3_species"].value_counts().sort_values(ascending=False)
    if species_list is not None:
        expected = list(dict.fromkeys(species_list))
        if len(expected) != top_k:
            raise ValueError(f"物种清单包含 {len(expected)} 个物种，和 top_k={top_k} 不一致")
        missing = sorted(set(expected) - set(counts.index))
        if missing:
            raise ValueError(f"物种清单中的记录在输入数据中不存在: {missing[:10]}")
        selected = counts.reindex(expected)
    else:
        if len(counts) < top_k:
            raise ValueError(f"候选物种只有 {len(counts)} 个，无法选择前 {top_k} 个")
        selected = counts.head(top_k)
    insufficient = selected[selected < samples_per_species]
    if not insufficient.empty:
        raise ValueError(
            "以下入选物种的记录数少于目标抽样数 "
            f"{samples_per_species}: {insufficient.to_dict()}"
        )
    sampled = (
        candidates[candidates["level3_species"].isin(selected.index)]
        .groupby("level3_species", group_keys=False, sort=False)
        .sample(n=samples_per_species, random_state=seed)
        .sort_values(["level3_species", "sample_id"])
        .reset_index(drop=True)
    )
    summary = (
        selected.rename("us_records")
        .rename_axis("level3_species")
        .reset_index()
        .assign(rank=lambda x: range(1, len(x) + 1))
    )
    summary = summary[["rank", "level3_species", "us_records"]]
    return sampled, summary


def main() -> None:
    parser = argparse.ArgumentParser(description="按美国出现记录数构建 US-50 或 US-200 点位清单")
    parser.add_argument("--input", required=True, type=Path, help="GlobalGeoTree 原始 CSV")
    parser.add_argument("--output-dir", required=True, type=Path, help="输出目录")
    parser.add_argument("--top-k", type=int, choices=(50, 200), required=True)
    parser.add_argument("--samples-per-species", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--growth-forms", default="乔木,灌木",
        help="保留的 growth_form，逗号分隔。默认保留乔木和灌木",
    )
    parser.add_argument(
        "--species-list", type=Path, default=None,
        help="可选的正式物种清单 CSV，包含 dataset、level3_species 两列。提供后按清单复现正式类别集合",
    )
    args = parser.parse_args()
    if not args.input.exists():
        raise FileNotFoundError(args.input)
    records = read_us_records(args.input)
    species_list = None
    if args.species_list is not None:
        table = pd.read_csv(args.species_list)
        required = {"dataset", "level3_species"}
        if not required.issubset(table.columns):
            raise ValueError("--species-list 必须包含 dataset 和 level3_species 两列")
        tag = f"US-{args.top_k}"
        species_list = table.loc[table["dataset"] == tag, "level3_species"].astype(str).tolist()
    sampled, summary = select_records(
        records, args.top_k, args.samples_per_species, args.seed, parse_forms(args.growth_forms), species_list
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    tag = f"US-{args.top_k}"
    sampled.to_csv(args.output_dir / f"{tag}_records.csv", index=False)
    summary.to_csv(args.output_dir / f"{tag}_species.csv", index=False)
    print(f"美国记录候选物种: {records['level3_species'].nunique()}")
    print(f"入选物种: {args.top_k}，每种抽样: {args.samples_per_species}")
    print(f"点位记录: {len(sampled)}")
    print(f"输出目录: {args.output_dir}")


if __name__ == "__main__":
    main()
