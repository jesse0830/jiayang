# Reading specific questions/lines out of a rendered page image

For pulling *exact* text (a question, an equation, one row) out of a scanned page, OCR of the whole page is the wrong tool — dense small print (fractions, signs, exponents) arrives garbled. Render, then read bands.

## 1. Render once at 2-3x

```python
import pymupdf
page = doc[i]
page.get_pixmap(matrix=pymupdf.Matrix(3, 3)).save(f"p{i+1}.png")
```

Record the pixel size per page (`1786x2526` style). Page sizes differ between pages of the same PDF — never assume page N+1 matches page N.

## 2. Read in vertical bands, one band per 2-3 questions

Use the image reader's `region=[x1, y1, x2, y2]` in **original** pixels. Practical band height: 600-1000 px of a 3x render covers about two questions plus their option lines; a full-page read of a dense exam page silently drops small text.

- The tool reports the scale it applied back to you (e.g. "downscaled from 1718x940 to 859x470, multiply coordinates by 2.00"). Any coordinate you report afterwards must be in original pixels — multiply by that factor yourself, do not eyeball it.
- Crop starting ~60 px below the page top margin and stop ~60 px above the footer; band boundaries that cut through an option row produce half-transcribed options.

## 3. Vision probe, then OCR fallback

One `vision_analyze` call is the probe. Judge it by the **returned text**: a transcription means the path works; "Image loaded into your context" / "screenshot removed" / "stripped after compression" with no body means it did not, and you fall back to the local OCR chain (`scripts/extract_macos_vision_ocr.swift`, or tesseract with `chi_sim`). Vision availability is per model/backend and can return between sessions — re-probe, never assume either way.

## 4. Verify every equation against the answer key

Signs, `±`, `-` vs `+`, and exponents are what OCR and downscaling lose first, and a single flipped sign silently changes an answer choice. For a question booklet with a separate answer/solution file:

1. Transcribe the stem.
2. Derive the answer yourself from the transcription.
3. Compare with the authoritative key. **Match → the transcription is confirmed.** Mismatch → the transcription is suspect, not the key: re-crop that equation at tighter zoom (e.g. only the condition line, ~150 px tall) before writing anything into the notes. "My derivation gives D but the key says A" almost always means a garbled `+`/`-` or a missing exponent.

This gate also catches cases where the solution file's own reasoning text is the garbled copy — the choice letter is the more reliable witness.

## 5. Assemble in one write, read back in slices

- Build the entire output document in memory and land it with a single `write_file`. Repeated appends and long `print()` dumps of document text get truncated mid-way and lose work.
- To extend a document that already exists on disk, read it back in **small slices** (`read_file` limit of ~14 lines walks cleanly; a limit of 60 returns nothing usable) with offsets 1, 15, 29, ... and re-emit the whole file — that preserves the finished sections while you append the new ones.
