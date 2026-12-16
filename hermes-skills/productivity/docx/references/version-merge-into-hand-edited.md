# Folding a newer version into the user's hand-edited .docx

Use when two versions of the same document exist — the user opened one and edited it by hand,
and you generated a richer one — and the ask is "把 2.0 融进 1.0" / "merge the new version into
my edited copy". The deliverable is a **new version number** (never an overwrite), built on the
user's file, and proven not to have dropped a single hand edit.

## Rule 0 — never regenerate the deliverable from an older snapshot

The hand edits exist only in the user's file. Any script that rebuilds the document from the
template it came from silently reverts them. Deliverable = `shutil.copyfile(user_file, next_ver)`,
reopen that copy, edit in place. Leave v1.0 / v1.1 / v1.2 files untouched and report their byte
sizes and mtimes as evidence.

## Step 1 — dump both files before deciding anything

Write a dump script to a scratch file and run it with `/usr/bin/python3`, output to a file you
then read (long inline heredocs lose their stdout). Walk `doc.element.body.iterchildren()` so
paragraphs and tables come out in true document order, one line per element:

- `w:p` → `P%03d [style|align|font|size|bold] <text>`
- `w:tbl` → `== TABLE n rows=m ==` then each row's cells joined by ` | `

Paragraph/table/row counts tell you which version is larger and roughly where the difference is
before you read any prose.

## Step 2 — establish whether the "new" version already contains the hand edits

If the newer file was generated **after** the user saved, their edits are already inside it and
the "merge" is a rename. Do not guess — prove it. Character-level diff: for every paragraph of
the base, find the best match in the new file with
`difflib.SequenceMatcher(None, a, b).quick_ratio()`, accept `ratio > 0.6`, mark used, then split
the match into plus/minus opcodes.

Report the outcome in one sentence: "every base paragraph appears inside the new file with
additions only" — or the explicit list of sentences rewritten wholesale. A whole-sentence rewrite
must be named to the user, never absorbed silently.

## Step 3 — merge with explicit anchored operations, never diff replay

The tempting implementation — `SequenceMatcher` over element keys, then replay opcodes with
`replace` = delete base blocks + insert new blocks at the anchor — **reorders the document**:
every replacement anchors at the same element and the blocks it was supposed to replace stay
where they were, so new chapters land after the closing tables. It runs without error and the
result looks plausible, which is why it must be banned outright.

Instead, four operations and nothing else, against the copied base file:

1. `find(doc, 'text fragment', nth=0)` returning the paragraph or table, with
   `assert len(hits) > nth` so a stale anchor fails loudly instead of editing the wrong place.
2. **Replace text in place**: `p.runs[0].text = new`, then delete remaining runs
   (`r._element.getparent().remove(r._element)`). Never `p.text = ...`.
3. **Insert a block**: `copy.deepcopy(src_p._p)` from the *source file* (keeps its fonts, indent,
   line spacing), then `anchor.addprevious(clone)` for each block in order against the same
   captured anchor element; `anchor.addnext` + `anchor = anchor.getnext()` when appending after
   an anchor.
4. **Append a table row**: clone a row of the *target* table, `addnext`, then rebind the table and
   write cells (see `references/inplace-chapter-insert.md`).

Log one line per operation (`REPL 13项→14项`, `INS 7 blocks before 四、效能提升`) to a log file.
Whole-sentence rewrites need an explicit one-string-each whitelist; nothing else may be replaced
in bulk.

## Step 4 — two-way verification gate

Build the content sequence of each file: `P\t<text>` for body paragraphs plus `R\t<cell>|<cell>…`
for every table row. Then assert both directions:

1. **merged vs the generated source** — diff blocks must be **0** (no increment lost).
2. **merged vs the hand-edited base** — enumerate every difference and classify each as
   append / renumber / whitelisted rewrite. Any unclassified difference is a dropped hand edit.

Legitimate renumbering (captions shifting 表2→表4, 13项→14项, chapter numbers) will show up here;
keep the exception list short enough for a human to read and print it as a table.

Then check shape and formatting: `[len(t.rows) for t in d.tables]`, every caption's number is
unique and ascending, cloned blocks carry the same `size / line_spacing / first_line_indent` as
their neighbours, new table cells use the same size as the other tables (header bold, centred),
and `zipfile.ZipFile(path).testzip() is None`.

## Step 5 — report honestly

State which file was the base, that prior versions were not touched (sizes + mtimes), what was
merged as a numbered list, and the verification results as a table. If no renderer exists (no Word,
no LibreOffice), say the layout check is the user's to do in WPS — never claim visual verification
you did not perform.

## Pitfalls

- **Hand-entered figures revert quietly.** The user may have corrected a count or an amount in
  their copy that your version carries differently. Grep the base for hand-typed numbers and
  confirm which value survives; a merge that reverts a corrected figure looks perfect in a diff.
- **`doc.paragraphs` / `doc.tables` are rebuilt on each access** — capture objects, not indices,
  and rebind after any insertion.
- **Cross-table `w:tr` clones drag `w:tcW`** — clone a row of the target table, then check widths.
- **CJK font names need `w:eastAsia`** on every run, or WPS silently substitutes 宋体.
- **A same-bytes-size result is not suspicious by itself** when the merged file legitimately equals
the source in content; confirm with the sequence diff rather than a size comparison.
