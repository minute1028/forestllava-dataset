#!/usr/bin/env python3
"""按物种将已抽样点位划分为训练、验证和测试集合。"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


def split_by_species(df: pd.DataFrame, ratios: tuple[float, float, float], seed: int):
    if "sample_id" not in df or "level3_species" not in df:
        raise ValueError("输入 CSV 必须包含 sample_id 和 level3_species")
    if abs(sum(ratios) - 1.0) > 1e-8:
        raise ValueError("三个比例之和必须等于 1")
    out = [[], [], []]
    for _, group in df.groupby("level3_species", sort=True):
        group = group.sample(frac=1.0, random_state=seed).reset_index(drop=True)
        n = len(group)
        n_train = int(n * ratios[0])
        n_val = int(n * ratios[1])
        out[0].append(group.iloc[:n_train])
        out[1].append(group.iloc[n_train:n_train + n_val])
        out[2].append(group.iloc[n_train + n_val:])
    return tuple(pd.concat(items, ignore_index=True) for items in out)


def main() -> None:
    parser = argparse.ArgumentParser(description="生成按物种分层的 8:1:1 数据划分")
    parser.add_argument("--input", required=True, type=Path, help="select_species.py 生成的记录 CSV")
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--train-ratio", type=float, default=0.8)
    parser.add_argument("--val-ratio", type=float, default=0.1)
    parser.add_argument("--test-ratio", type=float, default=0.1)
    args = parser.parse_args()
    df = pd.read_csv(args.input)
    splits = split_by_species(
        df, (args.train_ratio, args.val_ratio, args.test_ratio), args.seed
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, part in zip(("train", "val", "test"), splits):
        part.to_csv(args.output_dir / f"{name}.csv", index=False)
        print(f"{name}: {len(part)} 条，{part['level3_species'].nunique()} 个物种")
    print(f"输出目录: {args.output_dir}")


if __name__ == "__main__":
    main()
