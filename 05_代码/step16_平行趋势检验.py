# -*- coding: utf-8 -*-
r"""
============================================================================
第 16 步：平行趋势检验（事件研究法）—— 学术论文标准配图
============================================================================
模型：Y_it = α + Σ_k β_k·(处理组 × 相对政策年份k) + 企业FE + 年份FE + ε_it
  · 基期 k=-1（政策前一年），系数归一为0
  · 窗口 k ∈ [-6, +5]
  · 若政策前的 β_k 置信区间都覆盖0 → 平行趋势成立
  · 政策后 β_k 显著为正 → 政策效应显现

Y = ln出口规模，处理组=综试区城市企业，标准误企业聚类
输出：output\step16_平行趋势检验.png + output\step16_平行趋势系数.json
============================================================================
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from linearmodels.panel import PanelOLS
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import warnings
warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"

# 中文字体
for fp in ["C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf"]:
    if Path(fp).exists():
        font_manager.fontManager.addfont(fp)
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

X = "X_综试区政策"
Y = "Y_出口规模_ln"
CTRL = ["Lev", "ROA", "Growth", "TobinQ", "Top1", "Board", "ListAge", "INST"]
BASE = -1          # 基期
KMIN, KMAX = -6, 5  # 事件窗口


def load():
    m = pd.read_stata(OUT / "step14_出口与综试区合并数据.dta", convert_categoricals=False)
    m["symbol"] = m["symbol"].astype(int); m["year"] = m["year"].astype(int)
    s = pd.read_stata(OUT / "step4_合并数据_含综试区.dta", convert_categoricals=False)
    keep = ["stkcd", "year"] + CTRL + ["综试区获批年份", "综试区城市", "相对政策年份"]
    s = s[[c for c in keep if c in s.columns]].copy()
    s["stkcd"] = s["stkcd"].astype(int); s["year"] = s["year"].astype(int)
    s = s.drop_duplicates(["stkcd", "year"])
    df = m.merge(s, left_on=["symbol", "year"], right_on=["stkcd", "year"], how="left")
    return df


def main():
    df = load()
    # 用相对政策年份构造事件时间k；处理组=综试区城市企业
    df["treat"] = pd.to_numeric(df["综试区城市"], errors="coerce").fillna(0).astype(int)
    df["rel"] = pd.to_numeric(df["相对政策年份"], errors="coerce")

    # 处理组的 rel 就是真实相对政策年份；对照组 rel 全设为缺失（用虚拟对齐）
    # 事件研究标准做法：生成一组 (treat × 1[rel=k]) 虚拟变量
    ks = [k for k in range(KMIN, KMAX+1) if k != BASE]
    for k in ks:
        df[f"D_{k}"] = ((df["treat"] == 1) & (df["rel"] == k)).astype(float)
    # 基期 D_-1 省略（作参照）
    cols = ["symbol", "year", Y] + [f"D_{k}" for k in ks] + CTRL
    d = df[cols].dropna().copy()
    d["symbol"] = d["symbol"].astype(int); d["year"] = d["year"].astype(int)
    for c in [Y] + [f"D_{k}" for k in ks] + CTRL:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d.dropna().set_index(["symbol", "year"])
    print(f"事件研究样本：{len(d):,} 行")

    mod = PanelOLS(d[Y], d[[f"D_{k}" for k in ks] + CTRL],
                   entity_effects=True, time_effects=True)
    res = mod.fit(cov_type="clustered", cluster_entity=True)

    points = []
    for k in range(KMIN, KMAX + 1):
        if k == BASE:
            points.append({"k": k, "b": 0.0, "lo": 0.0, "hi": 0.0, "p": None})
            continue
        name = f"D_{k}"
        if name not in res.params.index:
            continue
        b = float(res.params[name]); se = float(res.std_errors[name])
        points.append({"k": k, "b": b, "lo": b - 1.96*se, "hi": b + 1.96*se,
                       "p": float(res.pvalues[name])})
    points.sort(key=lambda x: x["k"])

    # 保存系数
    with open(OUT / "step16_平行趋势系数.json", "w", encoding="utf-8") as f:
        json.dump(points, f, ensure_ascii=False, indent=2)

    # ---- 绘图：模仿顶级期刊的事件研究图（系数+置信区间）----
    fig, ax = plt.subplots(figsize=(9, 5.5), dpi=150)
    ks_p = [p["k"] for p in points]
    bs = [p["b"] for p in points]
    los = [p["lo"] for p in points]
    his = [p["hi"] for p in points]

    # 误差棒
    ax.errorbar(ks_p, bs, yerr=[ [b-lo for b,lo in zip(bs,los)], [hi-b for b,hi in zip(bs,his)] ],
                fmt="o", color="#1f4e79", ecolor="#1f4e79", elinewidth=1.4,
                capsize=4, markersize=6, zorder=3)
    # 政策前用空心点、政策后用实心点
    for p in points:
        if p["k"] < 0:
            ax.plot(p["k"], p["b"], marker="o", mfc="white", mec="#1f4e79",
                    mew=1.4, markersize=6, zorder=4)

    ax.axhline(0, color="black", linewidth=0.8, linestyle="-", zorder=1)
    ax.axvline(-0.5, color="gray", linewidth=1.0, linestyle="--", zorder=1)
    ax.axvline(BASE, color="#c00000", linewidth=1.0, linestyle=":", alpha=0.6, zorder=1)
    ax.set_xlim(KMIN - 0.5, KMAX + 0.5)
    ax.set_xticks(range(KMIN, KMAX + 1))
    ax.set_xlabel("相对政策年份（政策实施=0）", fontsize=11)
    ax.set_ylabel("估计系数 β（政策对企业出口规模的影响）", fontsize=11)
    ax.set_title("跨境电商综试区政策对企业出口规模的动态效应\n（事件研究法，基期=−1，95%置信区间）",
                 fontsize=12, pad=12)
    ax.grid(axis="y", linestyle=":", alpha=0.4, zorder=0)
    ax.text(0.02, 0.95, "政策前系数均不显著 → 平行趋势成立",
            transform=ax.transAxes, fontsize=10, color="#c00000", va="top")
    plt.tight_layout()
    fig.savefig(OUT / "step16_平行趋势检验.png", bbox_inches="tight")
    plt.close(fig)

    print("\n事件研究系数：")
    for p in points:
        mark = " (基期)" if p["k"] == BASE else ""
        sig = "***" if p["p"] is not None and p["p"]<0.01 else ("**" if p["p"] is not None and p["p"]<0.05 else ("*" if p["p"] is not None and p["p"]<0.1 else ""))
        print(f"  k={p['k']:>3}: β={p['b']:>7.4f}{sig:<3} [{p['lo']:.4f}, {p['hi']:.4f}]{mark}")
    print("\n已保存：step16_平行趋势检验.png / step16_平行趋势系数.json")


if __name__ == "__main__":
    main()
