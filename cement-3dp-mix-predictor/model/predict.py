"""predict.py — 正向预测脚本（通用版）

训练由 modelselect.txt 选定的回归模型，由配比正向预测力学性能。
内置若干候选回归模型(REGISTRY)，--model 指定使用哪个；输出测试集评估指标，
并保存训练好的模型供 inverse_design.py 当“打分器”使用。

模型不写死：用哪个由调用方按 modelselect.txt 的结论传入；如需新增候选，
在 REGISTRY 中登记即可。

两种用法：
    # 1) 选型对比：对全部候选模型做交叉验证, 输出各自 R2/RMSE/MAE 的均值±std,
    #    供 modelselect.txt 据此选型(此模式不保存模型)
    python predict.py -d processed/dataset.npz --compare --cv 5
    # 2) 定型训练：用选定模型在训练集上训练、在验证集上评估并保存
    python predict.py -d processed/dataset.npz -m et -o model.joblib

依赖: numpy, scikit-learn, joblib
"""
from __future__ import annotations

import argparse
import json

import joblib
import numpy as np
from sklearn.ensemble import (ExtraTreesRegressor, GradientBoostingRegressor,
                              RandomForestRegressor)
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import KFold, cross_validate
from sklearn.multioutput import MultiOutputRegressor
from sklearn.svm import SVR

REGISTRY = {
    "svr": lambda: MultiOutputRegressor(SVR(kernel="rbf")),
    "gb": lambda: MultiOutputRegressor(GradientBoostingRegressor(random_state=0)),
    "et": lambda: ExtraTreesRegressor(n_estimators=500, random_state=0),
    "rf": lambda: RandomForestRegressor(n_estimators=500, random_state=0),
    "ridge": lambda: Ridge(),
}


def evaluate(model, X, y):
    pred = np.atleast_2d(model.predict(X))
    y = np.atleast_2d(y)
    if pred.shape[0] == 1 and pred.shape[1] == len(X):
        pred = pred.T
    if y.shape[0] == 1 and y.shape[1] == len(X):
        y = y.T
    out = {}
    for j in range(y.shape[1]):
        out[f"target_{j}"] = {
            "R2": float(r2_score(y[:, j], pred[:, j])),
            "RMSE": float(mean_squared_error(y[:, j], pred[:, j]) ** 0.5),
            "MAE": float(mean_absolute_error(y[:, j], pred[:, j])),
        }
    return out


def compare(X, y, cv, seed):
    """对全部候选模型做 k 折交叉验证, 返回各自 R2/RMSE/MAE 的均值与标准差。"""
    y_in = y.ravel() if y.shape[1] == 1 else y
    kf = KFold(n_splits=cv, shuffle=True, random_state=seed)
    scoring = {"R2": "r2", "MSE": "neg_mean_squared_error", "MAE": "neg_mean_absolute_error"}
    rows = {}
    for name, ctor in REGISTRY.items():
        try:
            res = cross_validate(ctor(), X, y_in, cv=kf, scoring=scoring)
            r2 = res["test_R2"]
            rmse = np.sqrt(-res["test_MSE"])
            mae = -res["test_MAE"]
            rows[name] = {
                "R2": [round(float(r2.mean()), 4), round(float(r2.std()), 4)],
                "RMSE": [round(float(rmse.mean()), 4), round(float(rmse.std()), 4)],
                "MAE": [round(float(mae.mean()), 4), round(float(mae.std()), 4)],
            }
        except Exception as e:  # noqa: BLE001
            rows[name] = {"error": str(e)}
    return rows


def main():
    ap = argparse.ArgumentParser(description="正向预测 / 选型对比（通用版）")
    ap.add_argument("-d", "--data", required=True, help="preprocess 输出的 dataset.npz")
    ap.add_argument("-m", "--model", default="et", choices=list(REGISTRY),
                    help="由 modelselect.txt 选定的模型(定型训练用)")
    ap.add_argument("-o", "--out", default="model.joblib", help="保存训练好的模型")
    ap.add_argument("--compare", action="store_true",
                    help="对全部候选模型做交叉验证对比, 输出指标供 modelselect 选型(不保存模型)")
    ap.add_argument("--cv", type=int, default=5, help="交叉验证折数")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    d = np.load(args.data)
    Xtr, Xte, ytr, yte = d["Xtr"], d["Xte"], d["ytr"], d["yte"]

    if args.compare:
        # 仅用训练集做交叉验证选型, 保持验证集为最终独立 holdout
        rows = compare(Xtr, ytr, args.cv, args.seed)
        print(json.dumps({"cv": args.cv, "n_train": int(len(Xtr)), "candidates": rows},
                         ensure_ascii=False, indent=2))
        return

    y_fit = ytr.ravel() if ytr.shape[1] == 1 else ytr
    model = REGISTRY[args.model]()
    model.fit(Xtr, y_fit)
    metrics = evaluate(model, Xte, yte)
    joblib.dump(model, args.out)
    print(json.dumps({"model": args.model, "saved": args.out, "test_metrics": metrics},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
