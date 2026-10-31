#!/usr/bin/env python3
"""Markdown -> Word(.docx)，中文公文排版。用 SKILL 里的脚本而不是现拼一份。

用法:
    PYTHONPATH= python3 md2docx.py <in.md> <out.docx> [表格字号, 默认8.5]

为什么要有它:
- pandoc 常常没装；python-docx 一般可用，别在 pandoc 上耗时间。
- 中文字体必须同时设 w:eastAsia，否则 Word 里显示为宋体/等线。
- 表格必须显式解析（含分隔行剔除、单元格不等长补齐），否则 md 里的 | 会原样打印。
- 走 terminal 跑本文件，不要走 execute_code 沙箱（沙箱可能没有 python-docx/openpyxl）。
"""
import re
import sys

from docx import Document
from docx.shared import Mm, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn

HEAD_COLOR = RGBColor(0x1F, 0x3B, 0x63)
FONT = "微软雅黑"


def _set_font(run, size=None, bold=None):
    run.font.name = FONT
    if run._element.rPr is None:
        run._element.get_or_add_rPr()
    rfonts = run._element.rPr.get_or_add_rFonts()
    rfonts.set(qn("w:eastAsia"), FONT)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold


def add_runs(p, text, size=None, bold=False):
    """把 **加粗** 拆成 run；其余原样输出。"""
    for part in re.split(r"(\*\*.+?\*\*)", text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            _set_font(p.add_run(part[2:-2]), size, True)
        else:
            _set_font(p.add_run(part), size, bold or None)


def convert(src, out, table_font=8.5):
    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(10.5)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    for s in doc.sections:
        s.page_width, s.page_height = Mm(210), Mm(297)
        s.top_margin = s.bottom_margin = Cm(1.9)
        s.left_margin = s.right_margin = Cm(1.8)

    lines = open(src, encoding="utf-8").read().split("\n")
    i = 0
    while i < len(lines):
        ln = lines[i].rstrip()
        if not ln.strip() or ln.strip() == "---":
            i += 1
            continue

        # 表格：连续 | 行成块
        if ln.lstrip().startswith("|"):
            block = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                block.append(lines[i].strip())
                i += 1
            rows = []
            for r in block:
                if re.fullmatch(r"\|[\s\-:|]+\|", r):  # 分隔行
                    continue
                rows.append([c.strip() for c in r.strip("|").split("|")])
            if not rows:
                continue
            ncol = max(len(r) for r in rows)
            tb = doc.add_table(rows=0, cols=ncol)
            tb.style = "Table Grid"
            tb.alignment = WD_TABLE_ALIGNMENT.CENTER
            for ri, row in enumerate(rows):
                cells = tb.add_row().cells
                for ci in range(ncol):
                    cp = cells[ci].paragraphs[0]
                    cp.paragraph_format.space_before = Pt(1)
                    cp.paragraph_format.space_after = Pt(1)
                    add_runs(cp, row[ci] if ci < len(row) else "",
                             table_font, ri == 0)
            doc.add_paragraph()
            continue

        m = re.match(r"^(#{1,4})\s+(.*)$", ln)
        if m:
            lvl = len(m.group(1))
            h = doc.add_heading(level=min(lvl, 4))
            size = 19 if lvl == 1 else (13 if lvl == 2 else 11.5)
            _set_font(h.add_run(m.group(2)), size)
            h.runs[-1].font.color.rgb = HEAD_COLOR
            if lvl == 1:
                h.alignment = WD_ALIGN_PARAGRAPH.CENTER
            i += 1
            continue

        m = re.match(r"^(\d+)\.\s+(.*)$", ln)
        if m:
            add_runs(doc.add_paragraph(style="List Number"), m.group(2))
            i += 1
            continue

        m = re.match(r"^[-*>]\s+(.*)$", ln)
        if m:
            add_runs(doc.add_paragraph(style="List Bullet"), m.group(1))
            i += 1
            continue

        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(3)
        add_runs(p, ln.strip())
        i += 1

    doc.save(out)
    print("saved", out)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    convert(sys.argv[1], sys.argv[2],
            float(sys.argv[3]) if len(sys.argv) > 3 else 8.5)
