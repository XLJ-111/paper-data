# -*- coding: utf-8 -*-
r"""
============================================================================
第 15b 步：把 step15 的回归结果整理成"直接能看"的正式三线表
============================================================================
【为什么有这个脚本】
  step15_基准回归正式.py 已经把 5 张回归表写进 step15_基准回归结果.xlsx，
  但它们分散在多个 sheet 里、文件名也不叫"三线表"，不方便直接查看/放进论文。
  本脚本只读取那份现成结果（不重跑回归），整理输出三份可直接使用的三线表：
    1) output\step15_正式三线表.html  —— 浏览器打开即见的学术三线表（推荐先看这个）
    2) output\step15_正式三线表_全部.txt —— 纯文本版，方便复制
    3) output\step15_正式三线表.docx —— Word 版（若装了 python-docx 才生成）

【下次重做】
  先跑 step15 出 Excel，再跑本脚本即可刷新三线表。变量名中文映射见下方 VAR_CN。
============================================================================
"""
from pathlib import Path
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"
SRC = OUT / "step15_基准回归结果.xlsx"

# 变量名 -> 论文里显示的中文名（可按需改）
VAR_CN = {
    "X_综试区政策": "综试区政策",
    "Lev": "资产负债率",
    "ROA": "资产收益率",
    "Growth": "营收增长率",
    "TobinQ": "托宾Q值",
    "Top1": "第一大股东持股",
    "Board": "董事会规模",
    "ListAge": "上市年限",
    "INST": "机构持股比例",
    "Size": "企业规模",
    "ATO_c": "资产周转率(中心化)",
    "XxATO": "综试区政策×资产周转率",
}
TITLE_CN = {
    "基准回归": "表1  基准回归结果",
    "异质性_所有制": "表2  异质性检验：按所有制分组",
    "异质性_区域": "表3  异质性检验：按区域分组",
    "机制_调节效应": "表4  机制检验：调节效应（政策×经营效率）",
    "稳健性_剔疫情": "表5  稳健性检验：剔除疫情年份",
}
NOTE = "注：*** p<0.01, ** p<0.05, * p<0.1；括号内为 t 值；双向固定效应模型，标准误在企业层面聚类。"
ORDER = ["基准回归", "异质性_所有制", "异质性_区域", "机制_调节效应", "稳健性_剔疫情"]


def read_sheet(ws):
    """把一个 sheet 解析成 (模型列表, [(变量名, [ (系数,t), ... ]), ...], N列表)。"""
    rows = [list(r) for r in ws.iter_rows(values_only=True)]
    # 自动定位以"变量"开头的表头行（表标题与表头之间可能隔了空行）
    hdr_idx = None
    for i, row in enumerate(rows):
        first = "" if not row or row[0] is None else str(row[0]).strip()
        if first == "变量":
            hdr_idx = i
            break
    if hdr_idx is None:
        raise ValueError(f"{ws.title}: 找不到表头行")
    header = [("" if c is None else str(c).strip()) for c in rows[hdr_idx]]
    models = [c for c in header[1:] if c != ""]
    n_model = len(models)

    entries = []  # (var, [(coef, t), ...])
    ns = [""] * n_model
    for row in rows[hdr_idx + 1:]:
        cells = [("" if c is None else str(c).strip()) for c in row]
        if not cells or cells[0] == "":
            continue
        if cells[0].startswith("注："):
            break
        var = cells[0]
        vals = []
        for k in range(n_model):
            coef = cells[1 + 2 * k] if 1 + 2 * k < len(cells) else ""
            t = cells[2 + 2 * k] if 2 + 2 * k < len(cells) else ""
            # Excel 里 t 值本身已带括号，这里去掉，显示层统一加，避免出现 ((2.31))
            t = t.strip().strip("()")
            vals.append((coef, t))
        if var == "N":
            ns = [v[0] for v in vals]
        else:
            entries.append((var, vals))
    return models, entries, ns


def cn(var):
    return VAR_CN.get(var, var)


# ---------- 纯文本版 ----------
def build_text(all_tables):
    lines = []
    for name in ORDER:
        models, entries, ns = all_tables[name]
        lines.append(TITLE_CN[name])
        lines.append("=" * 62)
        # 表头：变量 + 各模型名（模型名占两列宽，居中近似）
        head = f"{'变量':<18}" + "".join(f"{m:^21}" for m in models)
        lines.append(head)
        lines.append("-" * 62)
        for var, vals in entries:
            label = cn(var)
            row = f"{label:<18}"
            for coef, t in vals:
                cell = (coef + "  ") if coef else "  "
                row += f"{cell:^21}"
            lines.append(row)
            # t 值单独一行
            trow = f"{'':<18}"
            for coef, t in vals:
                trow += f"{('(' + t + ')') if t else '':^21}"
            lines.append(trow)
        lines.append("-" * 62)
        nrow = f"{'N':<18}" + "".join(f"{(n or ''):^21}" for n in ns)
        lines.append(nrow)
        lines.append("=" * 62)
        lines.append(NOTE)
        lines.append("")
    return "\n".join(lines)


# ---------- HTML 版（学术三线表样式）----------
def build_html(all_tables):
    css = """
<style>
  body{font-family:"Times New Roman","宋体",SimSun,serif;color:#000;background:#fff;margin:32px 40px;}
  h1{font-size:20px;text-align:center;font-weight:bold;margin-bottom:6px;}
  .sub{text-align:center;font-size:12px;color:#555;margin-bottom:26px;}
  table{border-collapse:collapse;width:100%;margin:22px 0 4px;font-size:14px;}
  caption{caption-side:top;text-align:left;font-weight:bold;font-size:15px;padding-bottom:8px;}
  th,td{padding:5px 8px;text-align:center;}
  thead th{border-top:2.2px solid #000;border-bottom:1.1px solid #000;}
  tbody tr:last-child td{border-bottom:2.2px solid #000;}
  td.var{text-align:left;}
  .note{font-size:12px;text-align:left;margin:6px 0 20px;}
  .grp{border-top:1.1px solid #000;}
</style>
"""
    h = ["<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'>",
         "<title>跨境电商综试区政策——正式实证三线表</title>", css, "</head><body>",
         "<h1>跨境电商综试区政策对企业出口规模的影响</h1>",
         "<div class='sub'>正式实证回归结果（双向固定效应）· 三线表</div>"]
    for name in ORDER:
        models, entries, ns = all_tables[name]
        h.append("<table><caption>" + TITLE_CN[name] + "</caption>")
        h.append("<thead><tr><th style='text-align:left'>变量</th>")
        for m in models:
            h.append(f"<th colspan='2'>{m}</th>")
        h.append("</tr></thead><tbody>")
        for var, vals in entries:
            h.append(f"<tr><td class='var'>{cn(var)}</td>")
            for coef, t in vals:
                h.append(f"<td>{coef}</td><td>({t})</td>")
            h.append("</tr>")
        h.append("<tr><td class='var'>N</td>")
        for n in ns:
            h.append(f"<td colspan='2'>{n or ''}</td>")
        h.append("</tr></tbody></table>")
        h.append(f"<div class='note'>{NOTE}</div>")
    h.append("</body></html>")
    return "\n".join(h)


# ---------- Word 版（可选）----------
def build_docx(all_tables):
    try:
        from docx import Document
        from docx.shared import Pt
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
    except Exception:
        return False

    def set_border(cell, edge, sz, val="single"):
        tcPr = cell._tc.get_or_add_tcPr()
        borders = tcPr.find(qn("w:tcBorders"))
        if borders is None:
            borders = OxmlElement("w:tcBorders")
            tcPr.append(borders)
        el = borders.find(qn(f"w:{edge}"))
        if el is None:
            el = OxmlElement(f"w:{edge}")
            borders.append(el)
        el.set(qn("w:val"), val)
        el.set(qn("w:sz"), str(sz))
        el.set(qn("w:color"), "000000")

    doc = Document()
    doc.add_heading("跨境电商综试区政策对企业出口规模的影响", 0)
    for name in ORDER:
        models, entries, ns = all_tables[name]
        doc.add_heading(TITLE_CN[name], level=2)
        ncol = 1 + 2 * len(models)
        tab = doc.add_table(rows=2, cols=ncol)
        tab.autofit = True
        # 表头
        tab.cell(0, 0).text = "变量"
        for j, m in enumerate(models):
            c = tab.cell(0, 1 + 2 * j)
            c.text = m
            c.merge(tab.cell(0, 2 + 2 * j))
            c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = 1
        for var, vals in entries:
            row = tab.add_row()
            row.cells[0].text = cn(var)
            for j, (coef, t) in enumerate(vals):
                row.cells[1 + 2 * j].text = coef
                row.cells[2 + 2 * j].text = f"({t})" if t else ""
            r += 1
        nrow = tab.add_row()
        nrow.cells[0].text = "N"
        for j, n in enumerate(ns):
            c = nrow.cells[1 + 2 * j]
            c.text = n or ""
            c.merge(nrow.cells[2 + 2 * j])
        # 三线表边框：顶线粗、表头下细、底线粗，其余无
        for j in range(ncol):
            set_border(tab.cell(0, j), "top", 18)
            set_border(tab.cell(0, j), "bottom", 8)
        for j in range(ncol):
            set_border(tab.cell(len(tab.rows) - 1, j), "bottom", 18)
        note = doc.add_paragraph(NOTE)
        for run in note.runs:
            run.font.size = Pt(9)
    doc.save(OUT / "step15_正式三线表.docx")
    return True


def main():
    wb = load_workbook(SRC, data_only=True)
    all_tables = {}
    for name in ORDER:
        all_tables[name] = read_sheet(wb[name])

    txt = build_text(all_tables)
    (OUT / "step15_正式三线表_全部.txt").write_text(txt, encoding="utf-8-sig")
    print("已生成：step15_正式三线表_全部.txt")

    html = build_html(all_tables)
    (OUT / "step15_正式三线表.html").write_text(html, encoding="utf-8")
    print("已生成：step15_正式三线表.html")

    if build_docx(all_tables):
        print("已生成：step15_正式三线表.docx")
    else:
        print("（未安装 python-docx，跳过 Word 版）")

    print("\n" + txt[:1200])


if __name__ == "__main__":
    main()
