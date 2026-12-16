# 由分年源文件重建 vault 合并稿与分年稿；改完源文件直接重跑，不要手改合并稿
import glob, os, re

MD  = "/tmp/mba_md"          # 源：00_intro.md + 20XX.md
OUT = os.path.expanduser("~/Documents/work/jiayang/obsidian-vault/JesseYoung/MBA/分析")
YR  = os.path.join(OUT, "分年")
TAG = "20261214"

os.makedirs(YR, exist_ok=True)
intro = open(os.path.join(MD, "00_intro.md")).read()
parts = [intro]
for f in sorted(glob.glob(os.path.join(MD, "20*.md"))):
    y = os.path.basename(f)[:4]
    body = open(f).read().rstrip()
    parts.append(body)
    head = f"""---
title: 管综数学 {y} 年第 1–25 题
tags: [MBA, 管综, 数学, {y}]
version: v1.0
---

# {y} 年 管综数学 第 1–25 题（逐题整理）

> 题干按原卷 OCR 校对，公式以原卷 PDF 为准。七年合集见 [[管综数学_2020-2026_七年逐题整理_{TAG}_v1.0|七年逐题整理]]。

"""
    nb = re.sub(r"^## \d{4} 年（[^）]*）", "", body, count=1).lstrip("\n")
    open(os.path.join(YR, f"管综数学_{y}_逐题_{TAG}_v1.0.md"), "w").write(head + nb)

merged = "\n\n---\n\n".join(parts)
merged += """

---

## 附：考点分析

七年考点分布、高频排行、模块规律、条件充分性判断专项、考前必背结论，见同目录：

- `2020-2026管综数学前25题考点分析_20261214.md`
"""
mp = os.path.join(OUT, f"管综数学_2020-2026_七年逐题整理_{TAG}_v1.0.md")
open(mp, "w").write(merged)

q = len(re.findall(r"(?m)^\*\*\d{1,2}\.\*\*", merged))
a = merged.count("→ **答案")
s = merged.count("> **解析**")
print(f"merged {len(merged)}B q={q} ans={a} solve={s}")
