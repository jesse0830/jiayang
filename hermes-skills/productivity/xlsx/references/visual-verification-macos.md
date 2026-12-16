# Visual verification of .xlsx on macOS (no LibreOffice)

Use when you must confirm a workbook *looks* right — long Chinese text in
merged cells not clipped, row heights not overflowing, checkbox rows aligned —
and `soffice` is not installed. macOS QuickLook renders .xlsx natively.

## Render

```bash
# whole sheet as PNG (high res)
rm -rf /tmp/ql1 && mkdir -p /tmp/ql1 && qlmanage -t -s 1800 -o /tmp/ql1 out.xlsx
#   -> /tmp/ql1/out.xlsx.png   (load with vision_analyze)

# HTML preview page (text layer is selectable)
rm -rf /tmp/ql2 && mkdir -p /tmp/ql2 && qlmanage -p -o /tmp/ql2 out.xlsx
#   -> /tmp/ql2/out.xlsx.qlpreview/Preview.html
```

`Preview.html` opens with `browser_exec` (`new_tab("file://…")`), then
`js("document.body.innerText")` gives the text layer — the fastest way to check
character completeness without vision at all.

## Zoom into one region

Hiding the rows above it is more reliable than `print_area` + `fitToPage`
(which rescales unpredictably and often shrinks the text into illegibility):

```python
shutil.copy(target, "/tmp/pv.xlsx")
wb = openpyxl.load_workbook("/tmp/pv.xlsx"); ws = wb.active
for r in range(1, 30):          # rows above the region of interest
    ws.row_dimensions[r].hidden = True
wb.save("/tmp/pv.xlsx")
```

Then `qlmanage -t -s 2000` on that copy: the remaining rows move to the top and
render large.

## Sizing rows for wrapped long text

- Put `Alignment(wrap_text=True, vertical="top", horizontal="left")` on the
  **top-left cell of the merged range**, and set width/height on the
  `row_dimensions` of that same row.
- Height is not automatic in openpyxl; estimate then calibrate:

```python
from unicodedata import east_asian_width
w = lambda s: sum(2 if east_asian_width(ch) in "WF" else 1 for ch in s)
lines = sum(max(1, math.ceil(w(seg) / CAP)) for seg in text.split("\n"))
h = min(409, round(lines * PT_PER_LINE + PAD, 1))
```

  Starting point for 微软雅黑 10pt over ~6 merged default-width columns:
  `CAP = 32` half-width units per line, `PT_PER_LINE = 13.5`, `PAD = 10`.
  Tighter rows → smaller CAP, larger PT_PER_LINE. Excel caps row height at 409.5;
  past that, split the text across two cells.
- **Calibrate instead of guessing:** build a scratch workbook with the same
  column widths / merge / font and exactly known content (e.g. 50 汉字), render
  with `qlmanage`, count characters per line in the image, back out CAP and
  PT_PER_LINE. Three blind parameter tweaks cost more than one calibration.

## Rules that keep this honest

- **Screenshot verdicts die on context compaction.** Immediately after
  `vision_analyze`, write what you concluded to a file
  (`write_file("/tmp/vision_notes.txt", …)`) — otherwise the next turn knows it
  looked but not what it saw. Better yet, verify by reading cell values back and
  treat the image as a supplement.
- **`qlmanage -p` sizing is not the sheet.** Its `scrollWidth/scrollHeight` is a
  generic preview viewport (e.g. 1280x659); never infer column widths or print
  scale from it.
- If a script's printed output does not come back through the tool wrapper, do
  not shrink the print. Have the script `open("/tmp/x.txt","w").write(...)` and
  read that file — it survives any output-length limit.
