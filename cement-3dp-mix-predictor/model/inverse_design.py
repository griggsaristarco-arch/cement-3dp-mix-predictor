"""inverse_design.py — 逆向反求配比脚本（通用版）

不另建模型：载入 predict.py 训练好的正向模型当“打分器”，
在各特征取值范围与等式约束（如某比例固定）内随机搜索候选配比，
保留预测性能落入目标区间、且与目标最接近的配比。

依赖: numpy, joblib
用法:
    python inverse_design.py -m model.joblib --meta processed/meta.json \\
        --targets '[[40,50]]' --bounds '[[200,800],[0,200],[0,300]]' --fixed '{"2":0.32}'

参数:
    --targets  各目标性能的区间, 顺序与 meta.json 的 targets 一致
    --bounds   各特征(标准化前)取值范围, 顺序与 meta.json 的 feature_cols 一致
    --fixed    固定特征, 键为特征下标(字符串), 值为固定取值
"""
from __future__ import annotations

import argparse
import json
import sys

import joblib
import numpy as np


def sample(bounds, rng, fixed):
    x = np.array([rng.uniform(lo, hi) for lo, hi in bounds], dtype=float)
    for idx, val in fixed.items():
        x[idx] = val
    return x


def main():
    ap = argparse.ArgumentParser(description="逆向反求配比（通用版）")
    ap.add_argument("-m", "--model", required=True, help="predict.py 保存的正向模型")
    ap.add_argument("--meta", required=True, help="preprocess 的 meta.json")
    ap.add_argument("--targets", required=True, type=json.loads, help='目标区间, 如 [[40,50]]')
    ap.add_argument("--bounds", required=True, type=json.loads, help='各特征取值范围')
    ap.add_argument("--fixed", default="{}", type=json.loads, help='固定特征, 如 {"2":0.32}')
    ap.add_argument("--n-iter", type=int, default=20000)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    model = joblib.load(args.model)
    with open(args.meta, encoding="utf-8") as f:
        meta = json.load(f)
    mean = np.array(meta["scaler_mean"])
    scale = np.array(meta["scaler_scale"])
    fixed = {int(k): v for k, v in args.fixed.items()}
    rng = np.random.default_rng(args.seed)

    best, best_gap = None, np.inf
    for _ in range(args.n_iter):
        x = sample(args.bounds, rng, fixed)
        xs = (x - mean) / scale
        pred = np.atleast_1d(np.asarray(model.predict(xs.reshape(1, -1))).ravel())
        in_range = all(lo <= pred[j] <= hi for j, (lo, hi) in enumerate(args.targets) if j < len(pred))
        gap = sum(abs(pred[j] - (lo + hi) / 2) for j, (lo, hi) in enumerate(args.targets) if j < len(pred))
        if in_range and gap < best_gap:
            best, best_gap = (x, pred), gap

    if best is None:
        print("未找到满足目标区间的配比，建议放宽约束或区间。", file=sys.stderr)
        sys.exit(1)

    x, pred = best
    result = {
        "mix": {meta["feature_cols"][i]: round(float(v), 4) for i, v in enumerate(x)},
        "predicted": {meta["targets"][j]: round(float(p), 4) for j, p in enumerate(pred) if j < len(meta["targets"])},
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
