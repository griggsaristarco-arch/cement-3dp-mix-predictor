"""clean_index.py — 元数据索引表清洗脚本（通用版）

按“清洗-回填-校验-固化”流程对跨库检索得到的元数据索引表做规范化：
统一字段、规范化 DOI、查重去重、缺失标记，输出规范化索引表与清洗日志。

由 metaclean.txt 提示词驱动生成 / 调整。列名与查重键、摘要长度阈值均可在
CONFIG 中修改，不绑定任何具体研究主题。

用法:
    python clean_index.py -i index_raw.csv -o index_clean.csv --log clean_log.csv
"""
from __future__ import annotations

import argparse
import re
import sys

import pandas as pd

CONFIG = {
    "columns": ["title", "abstract", "authors", "year", "doi", "oa_status", "source"],
    "min_abstract_words": 40,  # 摘要过短阈值（按需调整）
}


def norm_text(s):
    if pd.isna(s):
        return ""
    s = re.sub(r"\s+", " ", str(s).strip().lower())
    return re.sub(r"[^\w\s]", "", s)


def norm_doi(s):
    if pd.isna(s):
        return ""
    s = str(s).strip().lower()
    return re.sub(r"^https?://(dx\.)?doi\.org/", "", s).strip()


def first_author(s):
    if pd.isna(s):
        return ""
    return norm_text(re.split(r"[;,]", str(s))[0])


def abstract_words(s):
    return 0 if pd.isna(s) else len(str(s).split())


def clean(df):
    cols = CONFIG["columns"]
    for c in cols:
        if c not in df.columns:
            df[c] = pd.NA
    df = df[cols].copy()
    df["doi"] = df["doi"].map(norm_doi)
    df["title_norm"] = df["title"].map(norm_text)
    df["first_author"] = df["authors"].map(first_author)
    return df


def dedup(df):
    df["_key"] = df.apply(
        lambda r: r["doi"] if r["doi"] else f'{r["title_norm"]}|{r["year"]}|{r["first_author"]}',
        axis=1,
    )
    agg = {c: "first" for c in df.columns if c not in ("_key", "source")}
    agg["source"] = lambda s: ";".join(sorted({str(x) for x in s.dropna()}))
    out = df.groupby("_key", as_index=False).agg(agg)
    return out.drop(columns=["_key"])


def finalize(df):
    df["missing_fields_count"] = df[CONFIG["columns"]].isna().sum(axis=1)

    def status(r):
        if pd.isna(r["title"]) or (not r["doi"] and pd.isna(r["abstract"])):
            return "missing"
        if r["missing_fields_count"] > 0 or abstract_words(r["abstract"]) < CONFIG["min_abstract_words"]:
            return "needs_check"
        return "valid"

    df["record_status"] = df.apply(status, axis=1)
    df.insert(0, "record_id", [f"R{i:05d}" for i in range(1, len(df) + 1)])
    return df


def _read(path):
    return pd.read_excel(path) if path.endswith((".xlsx", ".xls")) else pd.read_csv(path)


def _save(df, path):
    if path.endswith((".xlsx", ".xls")):
        df.to_excel(path, index=False)
    else:
        df.to_csv(path, index=False)


def main():
    ap = argparse.ArgumentParser(description="元数据索引表清洗（通用版）")
    ap.add_argument("-i", "--input", required=True, help="原始索引表 index_raw (csv/xlsx)")
    ap.add_argument("-o", "--output", default="index_clean.csv", help="清洗后索引表")
    ap.add_argument("--log", default="clean_log.csv", help="清洗日志")
    args = ap.parse_args()

    df = _read(args.input)
    n0 = len(df)
    df = finalize(dedup(clean(df)))
    _save(df, args.output)

    pd.DataFrame(
        {
            "metric": ["input_rows", "after_dedup", "valid", "needs_check", "missing"],
            "value": [
                n0,
                len(df),
                int((df.record_status == "valid").sum()),
                int((df.record_status == "needs_check").sum()),
                int((df.record_status == "missing").sum()),
            ],
        }
    ).to_csv(args.log, index=False)
    print(f"[clean_index] {n0} -> {len(df)} rows; saved {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
