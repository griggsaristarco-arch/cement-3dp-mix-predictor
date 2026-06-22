"""textprep.py — 文献文本预处理脚本（通用版）

将 PDF、XML 等格式的文献统一解析为 TXT，并清洗水印、脚注、页眉页脚、链接等噪声。
PDF 用 PyMuPDF(fitz) 分页解析；XML/HTML 用 ElementTree 遍历节点取正文。
每篇文献输出一个 .txt，保留段落分隔，供后续段落划分(paraseg.txt)使用。

依赖: PyMuPDF(fitz)
用法:
    python textprep.py -i corpus -o txt
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import xml.etree.ElementTree as ET

NOISE_PATTERNS = [
    r"^\s*\d+\s*$",                 # 纯页码行
    r"(?i)downloaded from .*",       # 下载水印
    r"(?i)this content downloaded.*",
    r"(?i)all rights reserved.*",
    r"(?i)https?://\S+",             # 链接
]
NOISE_RE = [re.compile(p) for p in NOISE_PATTERNS]


def clean_lines(text):
    kept = [ln.rstrip() for ln in text.splitlines() if not any(p.search(ln) for p in NOISE_RE)]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()


def parse_pdf(path):
    import fitz  # PyMuPDF

    doc = fitz.open(path)
    return "\n".join(page.get_text("text") for page in doc)


def parse_xml(path):
    tree = ET.parse(path)
    return "\n".join((el.text or "").strip() for el in tree.iter() if (el.text or "").strip())


def parse(path):
    ext = path.lower().rsplit(".", 1)[-1]
    if ext == "pdf":
        return parse_pdf(path)
    if ext in ("xml", "html", "htm"):
        return parse_xml(path)
    with open(path, encoding="utf-8", errors="ignore") as f:
        return f.read()


def main():
    ap = argparse.ArgumentParser(description="文献文本预处理（通用版）")
    ap.add_argument("-i", "--indir", required=True, help="原始文献目录(pdf/xml)")
    ap.add_argument("-o", "--outdir", default="txt", help="输出 TXT 目录")
    args = ap.parse_args()

    os.makedirs(args.outdir, exist_ok=True)
    n = 0
    for name in sorted(os.listdir(args.indir)):
        src = os.path.join(args.indir, name)
        if not os.path.isfile(src):
            continue
        try:
            text = clean_lines(parse(src))
        except Exception as e:  # noqa: BLE001
            print(f"[textprep] skip {name}: {e}", file=sys.stderr)
            continue
        with open(os.path.join(args.outdir, os.path.splitext(name)[0] + ".txt"), "w", encoding="utf-8") as f:
            f.write(text)
        n += 1
    print(f"[textprep] parsed {n} files -> {args.outdir}", file=sys.stderr)


if __name__ == "__main__":
    main()
