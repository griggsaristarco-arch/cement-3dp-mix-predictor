"""preprocess.py — 数据集预处理脚本（通用版）

对配比—性能数据集执行：数据清洗、标准化(Z-Score)、训练/验证集划分。
目标列通过 --targets 指定；其余可转为数值的列作为特征。不绑定具体列名。

输出 dataset.npz（Xtr/Xte/ytr/yte）与 meta.json（特征列、目标列、标准化参数），
供 predict.py / inverse_design.py 使用。

依赖: pandas, numpy, scikit-learn
用法:
    python preprocess.py -i dataset.csv -o processed --targets 抗压强度 弹性模量
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler


def coerce_numeric(df, cols):
    for c in cols:
        df[c] = pd.to_numeric(
            df[c].astype(str).str.extract(r"(-?\d+\.?\d*)", expand=False),
            errors="coerce",
        )
    return df


def main():
    ap = argparse.ArgumentParser(description="数据集预处理（通用版）")
    ap.add_argument("-i", "--input", required=True, help="原始数据集 (csv/xlsx)")
    ap.add_argument("-o", "--outdir", default="processed", help="输出目录")
    ap.add_argument("--targets", required=True, nargs="+", help="目标列名(可多个)")
    ap.add_argument("--test-size", type=float, default=0.2)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    os.makedirs(args.outdir, exist_ok=True)
    df = pd.read_excel(args.input) if args.input.endswith((".xlsx", ".xls")) else pd.read_csv(args.input)

    feature_cols = [c for c in df.columns if c not in args.targets]
    df = coerce_numeric(df, feature_cols + args.targets)

    # 清洗：丢弃目标缺失行、去重
    df = df.dropna(subset=args.targets, how="any").drop_duplicates().reset_index(drop=True)
    feature_cols = [c for c in feature_cols if pd.api.types.is_numeric_dtype(df[c])]
    df[feature_cols] = df[feature_cols].fillna(0)

    X = df[feature_cols].values
    y = df[args.targets].values
    scaler = StandardScaler().fit(X)
    Xs = scaler.transform(X)

    Xtr, Xte, ytr, yte = train_test_split(Xs, y, test_size=args.test_size, random_state=args.seed)
    np.savez(os.path.join(args.outdir, "dataset.npz"), Xtr=Xtr, Xte=Xte, ytr=ytr, yte=yte)

    meta = {
        "feature_cols": feature_cols,
        "targets": list(args.targets),
        "scaler_mean": scaler.mean_.tolist(),
        "scaler_scale": scaler.scale_.tolist(),
        "n_total": int(len(df)),
        "n_train": int(len(Xtr)),
        "n_test": int(len(Xte)),
    }
    with open(os.path.join(args.outdir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print(f"[preprocess] {len(df)} rows, {len(feature_cols)} features -> {args.outdir}", file=sys.stderr)


if __name__ == "__main__":
    main()
