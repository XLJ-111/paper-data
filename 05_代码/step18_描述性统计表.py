# -*- coding: utf-8 -*-
r"""
============================================================================
第 18 步：正式回归样本的描述性统计表（大纲第2章要求）
============================================================================
【用途】补齐"大数据统计"课程论文第2章「描述性统计」所需的基础表。
  注意：早期 step2_描述性统计表 只针对旧数据算了 Size/Lev/ROA 三个变量，
        与正式出口实证样本无关，本表才是论文应使用的描述性统计。

【样本口径】与 step15 主设定回归完全一致：
  step14(出口×综试区) 按 symbol+year 并 step4(财务/治理控制变量)，
  取 X、Y 与 8 个控制变量全部非空的观测（即主回归有效样本 N=10,411）。

【统计量】N、均值、标准差、最小值、中位数、最大值（学术描述性统计标准六项）
【输出】
  output\step18_描述性统计表.xlsx   三线表样式
  output\step18_描述性统计表.txt    纯文本版，便于复制进论文
============================================================================
"""
from pathlib import Path
import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, Border, Side

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"

X, Y = "X_综试区政策", "Y_出口规模_ln"
CTRL = ["Lev", "ROA", "Growth", "TobinQ", "Top1", "Board", "ListAge", "INST"]

# 变量 -> 中文含义（按论文表格顺序）
VAR_LABEL = {
    Y: "企业出口规模（ln(1+海外业务收入)）",
    X: "综试区政策实施（DID）",
    "Lev": "资产负债率",
    "ROA": "总资产收益率",
    "Growth": "营业收入增长率",
    "TobinQ": "托宾Q值",
    "Top1": "第一大股东持股比例",
    "Board": "董事会规模",
    "ListAge": "上市年限",
    "INST": "机构持股比例",
    "SOE": "所有制（1=国有，0=民营）",
    "ATO": "资产周转率（调节机制变量）",
    "Size": "企业规模（ln总资产，对照）",
}


def load_sample():
    m = pd.read_stata(OUT / "step14_出口与综试区合并数据.dta", convert_categoricals=False)
    s = pd.read_stata(OUT / "step4_合并数据_含综试区.dta", convert_categoricals=False)
    keep = ["stkcd", "year"] + list(VAR_LABEL.keys())
    s = s[[c for c in keep if c in s.columns]].drop_duplicates(["stkcd", "year"]).copy()
    m["symbol"] = m["symbol"].astype(int); m["year"] = m["year"].astype(int)
    s["stkcd"] = s["stkcd"].astype(int); s["year"] = s["year"].astype(int)
    df = m.merge(s, left_on=["symbol", "year"], right_on=["stkcd", "year"], how="left")
    # 主设定有效样本：X、Y 与 8 个控制变量全非空
    valid = df[[X, Y] + CTRL].dropna().index
    return df.loc[valid].copy()


def main():
    df = load_sample()
    cols = list(VAR_LABEL.keys())
    rows = []
    for v in cols:
        s = pd.to_numeric(df[v], errors="coerce").dropna()
        rows.append({
            "变量": v,
            "变量含义": VAR_LABEL[v],
            "N": int(len(s)),
            "均值": round(float(s.mean()), 4),
            "标准差": round(float(s.std()), 4),
            "最小值": round(float(s.min()), 4),
            "中位数": round(float(s.median()), 4),
            "最大值": round(float(s.max()), 4),
        })
    tab = pd.DataFrame(rows)

    # ---- 文本版 ----
    lines = ["表  主要变量描述性统计", "=" * 88]
    head = f"{'变量':<18}{'含义':<30}{'N':>7}{'均值':>10}{'标准差':>10}{'最小值':>10}{'中位数':>10}{'最大值':>10}"
    lines.append(head)
    lines.append("-" * 88)
    for r in rows:
        lines.append(f"{r['变量']:<18}{r['变量含义']:<30}{r['N']:>7}"
                     f"{r['均值']:>10.4f}{r['标准差']:>10.4f}{r['最小值']:>10.4f}"
                     f"{r['中位数']:>10.4f}{r['最大值']:>10.4f}")
    lines.append("=" * 88)
    lines.append(f"注：样本为 step15 主设定回归有效样本（N={len(df):,}，"
                 "899 家企业，2012—2023 年）；连续变量已按主回归口径处理，Size 仅作对照展示。")
    txt = "\n".join(lines)
    (OUT / "step18_描述性统计表.txt").write_text(txt, encoding="utf-8-sig")
    print(txt)

    # ---- Excel 三线表 ----
    wb = Workbook()
    ws = wb.active
    ws.title = "描述性统计"
    thin = Side(style="medium", color="000000")
    ws.cell(1, 1, "表  主要变量描述性统计").font = Font(bold=True, size=11)
    headers = ["变量", "变量含义", "N", "均值", "标准差", "最小值", "中位数", "最大值"]
    for j, h in enumerate(headers, start=1):
        c = ws.cell(3, j, h)
        c.alignment = Alignment(horizontal="center", wrap_text=True)
        c.font = Font(bold=True)
    for j in range(1, len(headers) + 1):
        ws.cell(1, j).border = Border(top=thin)
        ws.cell(3, j).border = Border(bottom=thin)
    r = 4
    for item in rows:
        for j, h in enumerate(headers, start=1):
            c = ws.cell(r, j, item[h])
            c.alignment = Alignment(horizontal="center" if j != 2 else "left")
        r += 1
    for j in range(1, len(headers) + 1):
        ws.cell(r, j).border = Border(bottom=thin)
    ws.cell(r + 1, 1, f"注：主设定回归有效样本 N={len(df):,}（899 家企业，2012—2023 年）；Size 仅作对照展示。")
    ws.column_dimensions["A"].width = 18
    ws.column_dimensions["B"].width = 34
    for col in "CDEFGH":
        ws.column_dimensions[col].width = 12
    wb.save(OUT / "step18_描述性统计表.xlsx")
    print("\n已保存：step18_描述性统计表.xlsx / .txt")


if __name__ == "__main__":
    main()
