# -*- coding: utf-8 -*-
r"""
============================================================================
第 14 步：合并「上市公司出口数据」与「地级市综试区政策数据」
============================================================================

【这次要合并的两份数据】
  A. 上市公司出口数据（企业层面）
     文件：『109』上市公司出口指数与海外业务收入数据2010-2024年\exports_cleaned.xlsx
     标签变量：symbol（股票代码）+ year（年份）→ 锁定"某企业某年"
     内容：businessincome（营业收入）、overseasincome（海外业务收入）、exports_rate（出口率）
     规模：10,788 行，899 家企业，2012-2023 年

  B. 跨境电商综试区政策数据（城市层面）
     文件：39.地级市跨境电子商务综合试验区\地级市跨境电子商务综合试验区数据.dta
     标签变量：城市代码 + 年份 → 锁定"某城市某年"
     内容：treat（是否综试区城市）、post（政策后）、did（treat×post 交乘项）、设定政策年份
     规模：8,190 行，315 个城市，2000-2025 年

【★ 核心难点：两份数据的"代码"不是同一种东西 ★】
  A 的标签是【股票代码】（企业），B 的标签是【城市代码】（城市）。
  直接按"代码+年份"合并 → 股票代码 12 会被当成城市代码 12，完全对不上！

  正确做法需要一座【桥梁】：企业 → 所在城市。
  桥梁来自之前合并的 step4 数据（step4_合并数据_含综试区.dta），里面有
  stkcd（股票代码）↔ 城市代码 的对照关系。

  合并链路：
    出口数据(企业×年) ──按 symbol=stkcd──> 桥梁(企业→城市代码)
                       ──按 城市代码+year──> 综试区政策(城市×年)
  最终得到：企业×年 面板，每行 = 某企业某年的【出口指标 + 政策变量】

【X 和 Y 的选择（选一个解释变量、一个被解释变量）】
  X = did（综试区政策实施）= treat × post。理由：
      ① 它是政策冲击，相对外生，适合做因果识别；
      ② 与之前整个研究的主线一致（之前一直用"综试区政策实施"做 X）。
  Y = ln(1 + overseasincome)（出口规模，取对数）。理由：
      ① overseasincome 海外业务收入是"出口规模"的直接度量，正是你一直想要的变量；
      ② 金额右偏严重，取对数 ln(1+x) 是文献标准处理（王雄元、卜落凡 2019 等）；
      ③ 另保留 exports_rate（出口率）作为备用 Y，但它有极端值(max 25.6)，已缩尾。

【下次自己重做，四步走】
  1. 读数据：pd.read_excel 读出口表；pd.read_stata(..., convert_categoricals=False)
     读综试区 dta（防止 Stata 值标签把数字变文字）
  2. 建桥梁：从 step4 数据提取 stkcd→城市代码 对照；一家企业对应多城市时取众数
  3. 两次合并：先按 股票代码 并桥梁，再按 城市代码+年份 并政策；都指定 how='left'
     并用 validate 防止行数悄悄膨胀
  4. 造 X/Y + 检查质量 + 存 Excel/dta

【输出】
  output\step14_出口与综试区合并数据.xlsx / .dta   （主数据）
  output\step14_合并说明.txt                        （合并报告）
============================================================================
"""

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"

# 三个输入文件的路径
F_EXPORT = ROOT / "『109』上市公司出口指数与海外业务收入数据2010-2024年" / "exports_cleaned.xlsx"
F_POLICY = ROOT / "39.地级市跨境电子商务综合试验区" / "地级市跨境电子商务综合试验区数据.dta"
F_BRIDGE = OUT / "step4_合并数据_含综试区.dta"   # 桥梁：企业→城市


def log(lines, msg):
    """同时打印并收集到报告里的工具函数。"""
    print(msg)
    lines.append(msg)


def main():
    lines = []
    log(lines, "=" * 64)
    log(lines, "第14步  出口数据 × 综试区政策数据 合并报告")
    log(lines, "=" * 64)

    # ---------- 第 1 步：读入三份数据 ----------
    # 出口表：用清理好的 exports_cleaned（已算好出口率、无重复）
    ex = pd.read_excel(F_EXPORT)
    # 政策表：convert_categoricals=False 很关键——否则 Stata 值标签会把数字变文字
    pol = pd.read_stata(F_POLICY, convert_categoricals=False)
    # 桥梁表：只读需要的三列，省内存
    bri = pd.read_stata(F_BRIDGE, convert_categoricals=False,
                        columns=["stkcd", "城市", "城市代码"])
    log(lines, f"\n[1] 读入数据：出口 {len(ex):,} 行 / 政策 {len(pol):,} 行 / 桥梁 {len(bri):,} 行")

    # ---------- 第 2 步：统一"键"的类型 ----------
    # 合并前必须保证两边键的类型一致，否则整数对浮点会匹配失败。
    # 股票代码：symbol 和 stkcd 都转成整数
    ex["symbol"] = ex["symbol"].astype(int)
    bri["stkcd"] = bri["stkcd"].astype(int)
    # 城市代码：dta 里是浮点(如 110000.0)。政策表无缺失，可直接转整数；
    # 桥梁表有缺失(NaN)，先不转——后面 dropna 后在 mode_city 里逐个转，
    # 否则 astype(int) 遇到 NaN 会报 IntCastingNaNError。
    pol["城市代码"] = pol["城市代码"].astype(int)
    # 年份统一叫 year
    pol = pol.rename(columns={"年份": "year"})
    pol["year"] = pol["year"].astype(int)

    # ---------- 第 3 步：建桥梁（企业 → 城市代码，取众数） ----------
    # 一家企业理论上注册地固定，但数据里 239 家对应多个城市代码（变更/分公司等）。
    # 取众数（出现次数最多的城市）作为该企业的主要城市，保证"一企一城市"，
    # 这样后面合并才是一对一/多对一，不会让行数膨胀。
    def mode_city(s):
        m = s.mode()
        return int(m.iloc[0]) if len(m) else int(s.iloc[0])

    bridge = (bri.dropna(subset=["城市代码"])
                .groupby("stkcd")["城市代码"]
                .apply(mode_city)
                .reset_index()
                .rename(columns={"stkcd": "symbol"}))  # 改名为 symbol 以便和出口表对齐
    log(lines, f"[2] 桥梁：{len(bridge):,} 家企业有城市代码"
               f"（原始 {bri['stkcd'].nunique():,} 家中，"
               f"{(bri.groupby('stkcd')['城市代码'].nunique()>1).sum()} 家曾对应多城市，已取众数）")

    # ---------- 第 4 步：第一次合并 —— 出口数据并上"城市代码" ----------
    # how='left'：保留全部出口观测；validate='m:1' 保证桥梁里 symbol 唯一，防止行数变多
    m1 = ex.merge(bridge, on="symbol", how="left", validate="m:1")
    hit_city = m1["城市代码"].notna().mean()
    log(lines, f"[3] 第一次合并（出口+城市）：{len(m1):,} 行，"
               f"城市匹配率 {hit_city*100:.1f}%")

    # ---------- 第 5 步：第二次合并 —— 按 城市代码+年份 并上政策变量 ----------
    # 政策表是"城市×年"唯一（前面探查过无重复），所以 validate='m:1'
    pol_keep = pol[["城市代码", "year", "treat", "post", "did", "设定政策年份"]]
    df = m1.merge(pol_keep, on=["城市代码", "year"], how="left", validate="m:1")
    log(lines, f"[4] 第二次合并（+政策）：{len(df):,} 行（与合并前一致 ✓，未膨胀）")
    hit_pol = df["did"].notna().mean()
    log(lines, f"    政策变量匹配率 {hit_pol*100:.1f}%"
               f"（未匹配的多为：企业城市不在综试区名单，或年份在名单外）")

    # ---------- 第 6 步：构造 X 和 Y ----------
    # X = did：综试区政策实施（缺失填 0，视为未受政策影响）
    df["X_综试区政策"] = df["did"].fillna(0).astype(int)
    # Y1（主）= ln(1+海外收入)：出口规模，取对数压缩右偏
    df["Y_出口规模_ln"] = np.log1p(df["overseasincome"])
    # Y2（备）= 出口率，1%/99% 缩尾后备用（原始 max=25.6 是异常值）
    lo, hi = df["exports_rate"].quantile(0.01), df["exports_rate"].quantile(0.99)
    df["Y_出口率_缩尾"] = df["exports_rate"].clip(lo, hi)

    log(lines, "\n[5] 生成变量：")
    log(lines, "    X_综试区政策 = did（政策交乘项，1=当年该城市已实施政策）")
    log(lines, "    Y_出口规模_ln = ln(1+海外业务收入)   ← 主用被解释变量")
    log(lines, f"    Y_出口率_缩尾 = exports_rate 缩尾[{lo:.3f}, {hi:.3f}]  ← 备用")

    # ---------- 第 7 步：合并质量检查 ----------
    log(lines, "\n[6] 合并质量检查：")
    log(lines, f"    最终形状：{df.shape[0]:,} 行 × {df.shape[1]} 列")
    log(lines, f"    企业数：{df['symbol'].nunique():,}  年份：{int(df['year'].min())}–{int(df['year'].max())}")
    log(lines, f"    政策组(X=1)观测：{int(df['X_综试区政策'].sum()):,} 行")
    # 检查主键是否唯一（企业×年不应重复）
    dup = df.duplicated(["symbol", "year"]).sum()
    log(lines, f"    symbol+year 重复：{dup} 行" + (" ✓" if dup == 0 else " ⚠需检查"))
    # X/Y 的取值概览
    log(lines, f"    Y_出口规模_ln 均值={df['Y_出口规模_ln'].mean():.2f}，"
               f"标准差={df['Y_出口规模_ln'].std():.2f}")
    # 分组均值（政策组 vs 对照组）——直观看看 X 和 Y 的关系方向
    g = df.groupby("X_综试区政策")["Y_出口规模_ln"].mean()
    log(lines, f"    分组均值：对照组(X=0)={g.get(0, float('nan')):.2f}，"
               f"政策组(X=1)={g.get(1, float('nan')):.2f}")

    # ---------- 第 8 步：保存 ----------
    # 整理列顺序：标识键 → X/Y → 出口原始指标 → 政策变量
    front = ["symbol", "shortname", "year", "城市代码",
             "X_综试区政策", "Y_出口规模_ln", "Y_出口率_缩尾"]
    rest = [c for c in df.columns if c not in front]
    df = df[front + rest]

    xlsx = OUT / "step14_出口与综试区合并数据.xlsx"
    dta = OUT / "step14_出口与综试区合并数据.dta"
    df.to_excel(xlsx, index=False)
    # 中文列名写 dta：Stata 14+ 支持；version=118 兼容 Stata 13
    df.to_stata(dta, write_index=False, version=118)
    log(lines, "\n[7] 已保存：")
    log(lines, f"    {xlsx.name}  ({xlsx.stat().st_size/1024/1024:.2f} MB)")
    log(lines, f"    {dta.name}  ({dta.stat().st_size/1024/1024:.2f} MB)")

    with open(OUT / "step14_合并说明.txt", "w", encoding="utf-8-sig") as f:
        f.write("\n".join(lines))


if __name__ == "__main__":
    main()
