# Inserting a chapter into an existing .docx without reflowing it

Use when a document is already laid out (custom fonts, 1.5 line spacing, first-line indent,
fixed-width tables) and the user asks to "add a section / 补一章 / 再优化一下" — the output must
look like it was always part of the document, and the untouched pages must not change.

## Core technique: clone a neighbour, never rebuild

- **Paragraph template**: `new_p = copy.deepcopy(tpl._p)` then wrap it and change text.
  The clone carries `w:pPr` (first-line indent, line spacing, space before/after, alignment)
  and `w:rPr` (font, size, eastAsia font) — exactly what hand-setting a style gets wrong.
- **Text change that keeps formatting**: set `p.runs[0].text = text` and delete the remaining
  runs (`r._element.getparent().remove(r._element)`); if there are no runs, `p.add_run(text)`.
  Assigning `p.text = ...` (or `cell.text = ...`) resets the run to default formatting.
- **Placement**: `anchor_p.addprevious(new_p)`. Capture the anchor paragraph **once**, then
  call `addprevious` on it for every new paragraph in order — the anchor element stays valid,
  paragraph indices do not (see below).
- Pick one template per role: H1 from an existing H1, H2 from an existing H2, body from a
  normal body paragraph, table caption from an existing caption. One template per role is
  what keeps the new block visually identical.
- Locate anchors by exact paragraph text (`p.text.strip() == "四、改善方案"`), not by index.

## Renumbering is part of the edit

Inserting a chapter in the middle shifts everything downstream. Before saving, rewrite the
later headings (`四、五、六` → `五、六、七`) and grep the whole body for cross-references that
name them (`第X部分`, `见表N`, `对应表N序号`, `（五）`), plus table captions when a new table
is inserted before existing ones. Miss the references and the document contradicts itself
while every heading looks right.

## Pitfall: `doc.paragraphs` / `doc.tables` are rebuilt on every access

They are computed properties. Any index captured before an insertion points at a different
object afterwards — a row appended to `tables[1]` after inserting a new table landed inside
the new table instead of the intended one. Rules:

- Bind objects, not indices, within one script: `t0, t1 = doc.tables[0], doc.tables[1]`,
  then insert.
- Or split the work: script A inserts and saves; script B reopens with `Document(path)` and
  resolves tables by their header-row text (`t.rows[0].cells[0].text == "编号"`). Header
  matching is the only stable table locator.
- After any structural edit, re-print `[len(t.rows) for t in doc.tables]` and each table's
  first column — the wrong-table failure is silent otherwise.

## Copying a row between tables

Deep-copying a `w:tr` from another table drags that table's cell widths (`w:tcW`) with it, so
the new row's columns do not line up with its neighbours. Clone a row of the **target** table
instead, save, reopen, then write the cells:

```python
tpl_tr = target.rows[-1]._tr
new_tr = copy.deepcopy(tpl_tr)
tpl_tr.addnext(new_tr)
doc.save(path)

# reopen, then per cell: keep paragraphs[0], drop the rest
for ci, value in enumerate(values):
    cell = target.rows[-1].cells[ci]
    p = cell.paragraphs[0]
    runs = p.runs
    if runs:
        runs[0].text = value
        for r in runs[1:]:
            r._element.getparent().remove(r._element)
    else:
        p.add_run(value)
    for extra in cell.paragraphs[1:]:
        extra._p.getparent().remove(extra._p)
```

Cell widths must be uniform inside a table: `[[c.width for c in r.cells] for r in t.rows]`
should return the same list for every row, summing to the content width (page width minus
left/right margins).

## Verification without a renderer

1. **Ordered dump** — walk `doc.element.body.iterchildren()`: print `P: <text>` for `w:p`
   and `TABLE n rows cols` + first 34 chars of each cell for `w:tbl`. Write it to a file and
   read the file back; this one view proves section order, table placement, and cell text.
2. **Outline filter** — print only paragraphs whose `runs[0].font.size >= 12.5pt`; the
   numbering (`一 → 七`) must be continuous.
3. **Format parity** — dump `style.name`, `alignment`, `first_line_indent`, `space_before`,
   `line_spacing`, `runs[0].font.size/bold` for one new and one old paragraph; they must be
   identical.
4. **Package diff** — `diff <(unzip -Z1 a.docx | sort) <(unzip -Z1 b.docx | sort)` may differ
   only in bare directory entries; a missing `word/media/*` or `styles.xml` means content was
   dropped. A smaller byte size alone proves nothing (a rewritten zip compresses better).
5. A thumbnail (`qlmanage -t -s 1400 -o /tmp/ql file.docx`) proves the file opens; it is not a
   layout review.

## Execution pattern for the scripts

Write the edit script to a scratch file and run it with an interpreter that has python-docx
(on macOS, `/usr/bin/python3` ships with it), sending output to a file you then read — long
heredoc-style inline scripts lose their output and you cannot tell a silent failure from a
successful run. Always print `saved <path>` plus the structural counts before finishing.
