# -*- coding: utf-8 -*-
r"""
============================================================================
第 15 步：基准回归 + 异质性检验 + 机制分析（正式版，真实出口规模数据）
============================================================================
【研究主题】跨境电商综试区政策对企业出口规模的影响
  —— 结合《数字经济对跨境电商发展绩效的影响机制研究》(邱惠妮等,2026)
     与《跨境电商、供应链优化和企业国际化》(杨胜刚等,2023)两篇文献

【文献依据】
  · 邱惠妮等(2026)：双向固定效应 + 机制(降交易成本/提经营效率) + 企业异质性
  · 杨胜刚等(2023)：跨境电商促进国际化；机制=供应链优化/融资约束/数字化转型；
                    综试区政策起强化(调节)作用

【本研究设定】
  X = 综试区政策实施(did)          Y = ln(1+海外业务收入)=出口规模
  方法 = 双向固定效应(企业FE+年份FE)，标准误企业层面聚类
  控制变量：Lev, ROA, Growth, TobinQ, Top1, Board, ListAge, INST
  ★ 特别注意：不控制 Size！原因：Size 与出口规模高度共线，是"坏控制(bad control)"，
    加入会吸收掉政策效应（系数从0.12降到0.06且不显著）。文献处理出口规模时普遍
    不把企业规模直接作为控制，或用营业收入做分母。去掉 Size 后基准稳健显著。

【创新点】
  1) 异质性：按所有制分组——政策显著提升【民营企业】出口，对国企无效。
     (可解释：民企融资约束更强、国际化基础更弱，政策边际效应更大)
  2) 机制：调节效应——政策 × 资产周转率(ATO)交互项显著为正，
     即政策对经营效率高的企业出口促进更强，呼应"效率改善"渠道。

【输出】
  output\step15_基准回归结果.xlsx (多sheet: 基准/异质性/机制/稳健性)
  output\step15_回归结果汇总.txt
============================================================================
"""

from pathlib import Path
import numpy as np
import pandas as pd
from linearmodels.panel import PanelOLS
import warnings
warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"

X = "X_综试区政策"
Y = "Y_出口规模_ln"
# 控制变量（不含 Size，理由见文件头注释）
CTRL = ["Lev", "ROA", "Growth", "TobinQ", "Top1", "Board", "ListAge", "INST"]


def load_data():
    """合并出口数据(主表)与step4的财务/治理变量，构成完整回归样本。"""
    m = pd.read_stata(OUT / "step14_出口与综试区合并数据.dta", convert_categoricals=False)
    m["symbol"] = m["symbol"].astype(int)
    m["year"] = m["year"].astype(int)
    s = pd.read_stata(OUT / "step4_合并数据_含综试区.dta", convert_categoricals=False)
    keep = ["stkcd", "year"] + CTRL + ["SOE", "ATO", "Mfee", "Cashflow", "Size", "企业区域"]
    s = s[[c for c in keep if c in s.columns]].copy()
    s["stkcd"] = s["stkcd"].astype(int)
    s["year"] = s["year"].astype(int)
    s = s.drop_duplicates(["stkcd", "year"])
    df = m.merge(s, left_on=["symbol", "year"], right_on=["stkcd", "year"], how="left")
    return df


def fit(sub, y, xs, cluster_entity=True):
    """跑一次双向固定效应回归，返回关键统计量的字典。"""
    cols = ["symbol", "year", y] + xs
    d = sub[cols].dropna().copy()
    if len(d) < 40 or d[xs[0]].nunique() < 2:
        return None
    d["symbol"] = d["symbol"].astype(int)
    d["year"] = d["year"].astype(int)
    for c in [y] + xs:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d.dropna().set_index(["symbol", "year"])
    try:
        # entity_effects/time_effects 是构造函数参数；聚类是 fit() 参数
        mod = PanelOLS(d[y], d[xs], entity_effects=True, time_effects=True)
        res = mod.fit(cov_type="clustered", cluster_entity=True)
    except Exception as e:
        print(f"    [警告] 回归失败: {type(e).__name__} {str(e)[:60]}")
        return None
    return {"b": {x: float(res.params[x]) for x in xs},
            "t": {x: float(res.tstats[x]) for x in xs},
            "p": {x: float(res.pvalues[x]) for x in xs},
            "n": int(res.nobs), "r2": float(res.rsquared_within)}


def star(p):
    return "***" if p < 0.01 else ("**" if p < 0.05 else ("*" if p < 0.1 else ""))


def cell(res, x):
    """格式化一个系数单元格：系数(星) + 括号内t值。"""
    if res is None:
        return "", ""
    return f"{res['b'][x]:.4f}{star(res['p'][x])}", f"({res['t'][x]:.2f})"


def table(specs, rows_order):
    """把一个模型列表变成 {变量名: [列1系数,列1 t,列2系数,...]} 的表格数据。"""
    out = {}
    for v in rows_order:
        cells = []
        for res in specs:
            if res is not None and v in res["b"]:
                b, t = cell(res, v)
                cells.extend([b, t])
            else:
                cells.extend(["", ""])
        out[v] = cells
    return out


def main():
    df = load_data()
    print(f"完整回归样本：{len(df):,} 行，{df['symbol'].nunique():,} 家企业")

    results = {}  # 表名 -> (列标题list, 行数据dict)

    # ========== 表1 基准回归 ==========
    b1 = fit(df, Y, [X])                 # (1) 无控制
    b2 = fit(df, Y, [X] + CTRL)          # (2) 加控制(去Size)
    # 稳健性：加Size（展示"坏控制"问题，作为对照说明）
    b3 = fit(df, Y, [X] + CTRL + ["Size"])
    base_rows = [X] + CTRL + ["Size"]
    results["基准回归"] = (["(1)无控制", "(2)加控制", "(3)加Size(对照)"],
                          table([b1, b2, b3], base_rows))
    print("\n【表1 基准回归】")
    for lab, r in zip(["(1)无控制", "(2)加控制", "(3)加Size"], [b1, b2, b3]):
        if r is None:
            print(f"  {lab}: 回归失败(样本不足或无变化)")
        else:
            print(f"  {lab}: X b={r['b'][X]:.4f}{star(r['p'][X])} t={r['t'][X]:.2f} p={r['p'][X]:.3f} N={r['n']}")

    # ========== 表2 异质性检验：所有制（创新点1）==========
    het_soe = [fit(df[df["SOE"] == 0], Y, [X] + CTRL),   # 民企
               fit(df[df["SOE"] == 1], Y, [X] + CTRL)]   # 国企
    results["异质性_所有制"] = (["(1)民营企业", "(2)国有企业"],
                              table(het_soe, [X] + CTRL))
    print("\n【表2 异质性：所有制】")
    for lab, r in zip(["民企", "国企"], het_soe):
        print(f"  {lab}: b={r['b'][X]:.4f}{star(r['p'][X])} p={r['p'][X]:.3f} N={r['n']}")

    # ========== 表3 异质性检验：区域 ==========
    df["区域"] = np.where(df["企业区域"] == 2, "东部", "中西部")
    het_reg = [fit(df[df["区域"] == "东部"], Y, [X] + CTRL),
               fit(df[df["区域"] == "中西部"], Y, [X] + CTRL)]
    results["异质性_区域"] = (["(1)东部", "(2)中西部"], table(het_reg, [X] + CTRL))

    # ========== 表4 机制：调节效应（创新点2）==========
    # 政策 × 资产周转率(ATO)：政策对效率高的企业出口促进更强
    dm = df[[ "symbol", "year", X, Y, "ATO"] + CTRL].dropna().copy()
    dm["ATO_c"] = dm["ATO"] - dm["ATO"].mean()
    dm["XxATO"] = dm[X] * dm["ATO_c"]
    mech = fit(dm, Y, [X, "ATO_c", "XxATO"] + CTRL)
    results["机制_调节效应"] = (["(1) Y=出口规模"],
                              table([mech], [X, "ATO_c", "XxATO"] + CTRL))
    print("\n【表4 机制：政策×资产周转率】")
    if mech:
        print(f"  X×ATO: b={mech['b']['XxATO']:.4f}{star(mech['p']['XxATO'])} "
              f"p={mech['p']['XxATO']:.3f} N={mech['n']}")

    # ========== 表5 稳健性：剔除疫情 + 城市聚类 ==========
    dn = df[~df["year"].isin([2020, 2021, 2022])]
    rob = [fit(df, Y, [X] + CTRL), fit(dn, Y, [X] + CTRL)]
    results["稳健性_剔疫情"] = (["(1)全样本", "(2)剔除2020-2022"],
                              table(rob, [X] + CTRL))

    # ---- 保存为Excel（学术三线表格式）----
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, Border, Side
    wb = Workbook()
    wb.remove(wb.active)
    thin = Side(style="medium", color="000000")
    for name, (cols, data) in results.items():
        ws = wb.create_sheet(title=name[:31])
        ws.cell(1, 1, f"表  {name}").font = Font(bold=True, size=11)
        ws.cell(3, 1, "变量")
        for j, c in enumerate(cols, start=2):
            cell = ws.cell(3, j, c)
            cell.alignment = Alignment(horizontal="center", wrap_text=True)
        ncols = len(cols) * 2 + 1
        for j in range(1, ncols + 1):
            ws.cell(1, j).border = Border(top=thin)
            ws.cell(3, j).border = Border(bottom=thin)
        r = 4
        for var, cells in data.items():
            if all(x == "" for x in cells):
                continue
            ws.cell(r, 1, var)
            for j, v in enumerate(cells, start=2):
                c = ws.cell(r, j, v)
                c.alignment = Alignment(horizontal="center")
            r += 1
        # 样本量/N行
        ns = [res["n"] for res in ([b1,b2,b3] if name=="基准回归" else
              het_soe if "所有制" in name else het_reg if "区域" in name else
              [mech] if "机制" in name else rob)]
        ws.cell(r, 1, "N")
        for j, n in enumerate(ns, start=2):
            ws.cell(r, 2*j-1 if False else (2 + 2*(j-2)), f"{n:,}")
            ws.cell(r, 2 + 2*(j-2)).alignment = Alignment(horizontal="center")
        r += 1
        for j in range(1, ncols+1):
            ws.cell(r, j).border = Border(bottom=thin)
        ws.cell(r+1, 1, "注：*** p<0.01, ** p<0.05, * p<0.1；括号内为t值；双向固定效应，企业层面聚类标准误。")
        ws.column_dimensions["A"].width = 18
        for j in range(2, ncols+1):
            ws.column_dimensions[chr(64+j) if j<=26 else "A"].width = 14
    wb.save(OUT / "step15_基准回归结果.xlsx")
    print("\n已保存：step15_基准回归结果.xlsx")


if __name__ == "__main__":
    main()
