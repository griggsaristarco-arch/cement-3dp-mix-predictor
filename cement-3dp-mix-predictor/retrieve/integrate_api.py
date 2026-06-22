"""integrate_api.py — 开源文献全文自动下载脚本（通用版）

输入：经筛选的元数据索引表（含 doi、oa_status 等字段）。
对其中开源(OA)条目，通过 Unpaywall 解析开源 PDF 地址并下载到本地语料目录；
非开源条目汇总为 nonOA.csv 清单，供人工凭机构权限登录数据库下载。

需配置 Unpaywall 邮箱（环境变量 UNPAYWALL_EMAIL）。不绑定具体研究主题。

用法:
    UNPAYWALL_EMAIL=you@example.com python integrate_api.py -i index_screened.csv -o corpus
"""
from __future__ import annotations

import argparse
import os
import sys
import time

import pandas as pd
import requests

EMAIL = os.environ.get("UNPAYWALL_EMAIL", "your_email@example.com")
UNPAYWALL = "https://api.unpaywall.org/v2/{doi}?email={email}"
HEADERS = {"User-Agent": "Mozilla/5.0 (skill-retriever)"}
OA_TRUE = {"1", "true", "oa", "open", "yes", "gold", "green", "hybrid"}


def oa_pdf_url(doi):
    try:
        r = requests.get(UNPAYWALL.format(doi=doi, email=EMAIL), headers=HEADERS, timeout=30)
        if r.status_code != 200:
            return None
        loc = (r.json() or {}).get("best_oa_location") or {}
        return loc.get("url_for_pdf")
    except requests.RequestException:
        return None


def download(url, path):
    try:
        r = requests.get(url, headers=HEADERS, timeout=60, stream=True)
        if r.status_code == 200:
            with open(path, "wb") as f:
                for chunk in r.iter_content(8192):
                    f.write(chunk)
            return os.path.getsize(path) > 0
    except requests.RequestException:
        pass
    return False


def clean_cell(value):
    if pd.isna(value):
        return ""
    return str(value).strip()


def main():
    ap = argparse.ArgumentParser(description="开源文献全文下载（通用版）")
    ap.add_argument("-i", "--input", required=True, help="筛选后索引表 (csv/xlsx)")
    ap.add_argument("-o", "--outdir", default="corpus", help="PDF 保存目录")
    ap.add_argument("--doi-col", default="doi")
    ap.add_argument("--oa-col", default="oa_status")
    ap.add_argument("--nonoa", default="nonOA.csv", help="非开源条目清单(供人工凭权限下载)")
    ap.add_argument("--sleep", type=float, default=1.0, help="请求间隔(秒)")
    args = ap.parse_args()

    os.makedirs(args.outdir, exist_ok=True)
    df = pd.read_excel(args.input) if args.input.endswith((".xlsx", ".xls")) else pd.read_csv(args.input)

    ok = fail = no_doi = 0
    nonoa_rows = []
    for _, row in df.iterrows():
        doi = clean_cell(row.get(args.doi_col, ""))
        is_oa = clean_cell(row.get(args.oa_col, "")).lower() in OA_TRUE
        if not is_oa:
            nonoa_rows.append(row)              # 非开源：留给人工
            continue
        if not doi:
            no_doi += 1                          # 标记开源但无 DOI，无法自动解析
            continue
        path = os.path.join(args.outdir, doi.replace("/", "_") + ".pdf")
        if os.path.exists(path):
            ok += 1
            continue
        url = oa_pdf_url(doi)
        if url and download(url, path):
            ok += 1
        else:
            fail += 1
        time.sleep(args.sleep)

    if nonoa_rows:
        pd.DataFrame(nonoa_rows).to_csv(args.nonoa, index=False)

    print(
        f"[integrate_api] downloaded={ok} failed={fail} oa_no_doi={no_doi} "
        f"nonOA={len(nonoa_rows)} -> {args.nonoa if nonoa_rows else '(none)'}",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
