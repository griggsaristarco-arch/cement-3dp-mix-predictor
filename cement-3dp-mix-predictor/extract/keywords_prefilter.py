"""keywords_prefilter.py — 关键段落初筛脚本（通用版）

按“配比类”与“性能类”两组关键词扫描段落并分级标记：
- 两类关键词同时命中 -> high      （高相关）
- 仅命中一类         -> candidate （候选）
- 均未命中           -> drop      （不进入抽取）

关键词词表由外部 JSON 配置传入（含 mix / performance 两组），不绑定具体材料体系；
未提供时使用内置示例词表（仅作占位，实际请按目标体系替换）。

用法:
    python keywords_prefilter.py -i txt -o candidates.jsonl --keywords kw.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys

DEFAULT_KEYWORDS = {
    "mix": [
        "water-cement", "water-binder", "w/c", "w/b", "ratio", "binder",
        "fly ash", "silica", "admixture", "superplasticizer", "aggregate",
        "水灰比", "水胶比", "胶凝", "粉煤灰", "外加剂", "减水剂", "配合比", "掺量",
    ],
    "performance": [
        "compressive strength", "flexural strength", "elastic modulus",
        "tensile strength", "strain", "density", "failure mode",
        "抗压强度", "抗折强度", "弹性模量", "抗拉强度", "密度",
    ],
}


def split_paragraphs(text):
    return [p.strip() for p in text.split("\n\n") if p.strip()]


def hit(paragraph, words):
    low = paragraph.lower()
    return any(w.lower() in low for w in words)


def label(paragraph, kw):
    m, p = hit(paragraph, kw["mix"]), hit(paragraph, kw["performance"])
    if m and p:
        return "high"
    if m or p:
        return "candidate"
    return "drop"


def main():
    ap = argparse.ArgumentParser(description="关键段落初筛（通用版）")
    ap.add_argument("-i", "--indir", required=True, help="TXT 目录")
    ap.add_argument("-o", "--output", default="candidates.jsonl", help="候选段落输出(jsonl)")
    ap.add_argument("--keywords", help="关键词词表 JSON（含 mix / performance 两组）")
    args = ap.parse_args()

    kw = DEFAULT_KEYWORDS
    if args.keywords:
        with open(args.keywords, encoding="utf-8") as f:
            kw = json.load(f)

    n = 0
    with open(args.output, "w", encoding="utf-8") as out:
        for name in sorted(os.listdir(args.indir)):
            if not name.endswith(".txt"):
                continue
            with open(os.path.join(args.indir, name), encoding="utf-8") as f:
                for idx, para in enumerate(split_paragraphs(f.read())):
                    lab = label(para, kw)
                    if lab == "drop":
                        continue
                    out.write(
                        json.dumps({"doc": name, "para_id": idx, "label": lab, "text": para},
                                   ensure_ascii=False) + "\n"
                    )
                    n += 1
    print(f"[keywords_prefilter] kept {n} candidate paragraphs -> {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
