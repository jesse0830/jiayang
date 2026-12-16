# CJK typography and fixed table layout (python-docx)

生成中文正式文档（行动计划、汇报、作业、公文）时的两处硬坑：字体不生效、表格列宽被 Word/WPS 重算。两处都不报错，只在打开文件时露出来。

## 1. 中文字体必须写到 `w:eastAsia`

`run.font.name` / `style.font.name` 只写 `w:ascii` 与 `w:hAnsi`；中日韩字形走 `w:eastAsia`。缺了它，Word/WPS 用默认宋体回退，指定的仿宋/黑体全部不生效。

```python
from docx.oxml.ns import qn

def set_font(run, name="仿宋", size=12, bold=False):
    run.font.name = name
    run.font.size = Pt(size)
    run.font.bold = bold
    rFonts = run._element.get_or_add_rPr().get_or_add_rFonts()
    rFonts.set(qn("w:eastAsia"), name)   # 关键一行
```

同时把 `Normal` 样式也设一遍，让没有显式 run 的段落继承：`doc.styles["Normal"].element.rPr.rFonts.set(qn("w:eastAsia"), "仿宋")`。

中文正式文档默认版式（本用户口径）：A4 21.0×29.7cm；上下 2.54cm、左 2.6cm、右 2.4cm；正文仿宋 12pt、行距 1.5、段前段后 0；大标题黑体居中、18pt 上下——标题超过约 22 个汉字在 A4 上就换行，先降字号再考虑拆行。

## 2. 只设 `cell.width` 不生效 → 必须 fixed layout

Word 默认 autofit，打开时按内容重算列宽，`cell.width` 的值被丢弃：窄列被挤、宽列被撑，8.5pt 的密集表格（6 列以上）尤其容易糊成一列。三件事都要写：

```python
from docx.shared import Cm
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

TWIPS_PER_CM = 567

def fix_table(table, widths_cm):
    table.autofit = False
    tblPr = table._tbl.tblPr

    layout = OxmlElement("w:tblLayout"); layout.set(qn("w:type"), "fixed")
    tblPr.append(layout)

    tblW = OxmlElement("w:tblW")
    tblW.set(qn("w:type"), "dxa")
    tblW.set(qn("w:w"), str(int(sum(widths_cm) * TWIPS_PER_CM)))
    tblPr.append(tblW)

    for gc, w in zip(table._tbl.tblGrid.findall(qn("w:gridCol")), widths_cm):
        gc.set(qn("w:w"), str(int(w * TWIPS_PER_CM)))

    for row in table.rows:
        for cell, w in zip(row.cells, widths_cm):
            cell.width = Cm(w)
```

- `gridCol` 与 `cell.width` 必须一致（以 `gridCol` 为准）。
- 列宽合计 ≤ 版心：A4 左右边距 2.6/2.4cm 时版心 16.0cm，取 15.8cm 以内留余量。
- 表格宽度放不下时先缩字号（8.5pt 仍可读），再考虑拆表，不要缩到 8pt 以下。

## 3. 写完必须反查实际写入值

```python
for t in doc.tables:
    print([gc.get(qn("w:w")) for gc in t._tbl.tblGrid.findall(qn("w:gridCol"))])
```

值应等于 `int(cm*567)`。不等说明 patch 没落盘，或被后写的 autofit 覆盖。

## 4. 首屏视觉自检（无 LibreOffice 时）

```bash
mkdir -p /tmp/qlout && qlmanage -t -s 1400 -o /tmp/qlout "文件.docx"
# → /tmp/qlout/文件.docx.png
```

用 `vision_analyze` 看图，逐项确认：标题有没有换行/被裁、封面键值表有没有多余表头（`项目|内容` 这种表头在封面里是噪音，改成纯两列键值表）、首屏表格有没有文字溢出。

`qlmanage` 只出第 1 页，不是完整版式评审——内页表格要么临时提到文首单出一版截图，要么交用户用 WPS 确认（WPS 与 Word 列宽表现一致，比缩略图准）。
