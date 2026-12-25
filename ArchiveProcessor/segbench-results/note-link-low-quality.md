# Note links on worn or low-quality scans and poor text layers

**W52.note-link-low-quality · 2026-12-24 · Fresh-book blind baseline + diagnostic post-fix rescore.** Measured printed note linking separately from the well-scanned target case ([target](../../execution-plans/note-link-endnote-target.md)) on three strictly disjoint books chosen purely for scan degradation and poor/missing embedded text layers:

1. **`fresh-worn_no_text-1`** (368 pages, 12 scored pages including 5 controls, 15 numbered references): blurry, tightly-cropped Google Books scan with **zero embedded text layer** (`0 chars/page`) and old-style numerals in one-column chapter-grouped `NOTES`.
2. **`fresh-worn_annotated-1`** (308 pages, 11 scored pages including 8 controls, 4 references: 2 numbered endnotes + 2 `*` footnotes): dark yellowed library paperback scan with **heavy pencil underlining, brackets, and marginalia** and a poor embedded text layer (`52%` clean-word ratio), one-column `Notes`/`NOTES`.
3. **`fresh-poor_text_layer-1`** (295 pages, 12 scored pages, 0 controls, 57 numbered references): speckled 1-bit scan with a **severely fragmented/garbled embedded text layer** (`52%` clean-word ratio, broken words and misread note prefixes such as `6j.` / `in.`), tiny old-style numerals, one-column `Notes`.

**Headline result:**
- **Blind baseline (`1bef5d94d`):** **0/76 exact links (0.0%)** across all three books under Pinned Vision (`55edf6f25`), Current Vision, frozen 4-bit `Qwen3-VL-4B-Instruct` (`v2`, which nonetheless achieved **73/74 = 98.6%** body-marker recall on numbered endnotes with **0 control-page false positives**), and a 100% body-marker oracle.
- **Root causes (all in `PrintedNoteLinks.swift`, not marker localization or PDF text layers):** Archive Processor's note-link pipeline already ignores poor embedded PDF text layers by running Apple Vision directly on rendered page rasters (`PDFNoteLinkWriter.swift` / `PrintedNoteLinks.read`). The 0/76 failure came from four concrete low-quality/noisy-OCR defects in `PrintedNoteLinks.swift`:
  1. **Tightly-cropped top margins:** `findBackmatterOpener` (`y >= 0.05`) missed the centered `NOTES` opener at `y = 0.045` on `fresh-worn_no_text-1`; `detectBodyChapters` (`y >= 0.06` + `isolated`) missed all nine `CHAPTER ONE..NINE` openers at `y = 0.038..0.049` on `fresh-worn_annotated-1`; `noteBlocks` (`minY = 0.08` + `isolated`) dropped top-of-page notes at `y = 0.074` and tight-gap `Chapter 4` / `Chapter One..Two` headings.
  2. **Unbounded outlier penalty in `chapterBlockScore`:** A single noisy Vision `.fast` false-positive marker (`967`–`998`) in a chapter subtracted `-0.5 * (bMax - nMax - 3) ≈ -390` from an explicit `+10.0` `Chapter N == Chapter N` match, driving every chapter of `fresh-poor_text_layer-1` to `-inf` (0/57 links).
  3. **OCR heading & note-start confusions:** `notesHeading` did not strip `"the "` in `NOTES TO THE INTRODUCTION` / `NOTES TO THE CONCLUSION`; `sectionHeading` rejected `NOTES TO CHAPTER S` (OCR `5 → S`); `anchor` / `noteBlocks` missed leading `I58.` (`158.`) and `I.` (`1.`, confirmed only when note `2` follows); and `detectBodyChapters` treated `Introduction | 3` running headers as separate chapters.
  4. **Dropped decorative chapter numerals:** On `fresh-worn_no_text-1`, Vision dropped the lone decorative numeral above 7 of 13 chapter titles (`Complex Equality`, `Membership`, etc.); `fillMissingNumberedChapters` recovers them only when isolated display-title openers corroborated by following running headers (strictly before the next chapter) match the exact gap count.
- **Post-fix diagnostic rescore (same frozen references, Vision evidence, and cached V2 detections):**
  - **Vision:** **33/76 exact (43.4% overall; 33/74 = 44.6% of numbered endnotes)**, **0 wrong (0.0%)**, 0 duplicates, 0 control links, 560 whole-book links.
  - **Frozen V2 4-bit (`Qwen3-VL-4B-Instruct`):** **70/76 exact (92.1% overall; 70/74 = 94.6% of numbered endnotes)**, **1/71 wrong (1.4% — `source_ambiguity` on `9*` 1.4 pt apart whose click lands on the exact target note; 0 wrong-destination clicks)**, 0 duplicates, 0 control links, 598 whole-book links.
  - **Body-marker oracle:** **71/76 exact (93.4% overall; 71/74 = 95.9% of numbered endnotes)**, 1/72 wrong (same `source_ambiguity`), 0 duplicates, 0 control links, 599 whole-book links.

## Blind baseline vs. post-fix diagnostic rescore

All arms ran on identical prepared PDFs and whole-book Apple Vision evidence, scored against the frozen blind references with strict click-box geometry (`<= 18×14 pt`) and scratch-PDF write and reopen (`note_link_exact_replay.replay(..., strict_box=True, reopen=True)`). Every reopened scratch PDF passed `qpdf --check` (exit `0`).

| Book | Arm | Exact | Wrong | Duplicates | Control links | Whole-book PDF links | Marker recall |
|---|---|---:|---:|---:|---:|---:|---:|
| `fresh-worn_no_text-1` (368p, 15 refs, 5 ctrl) | Baseline Pinned Vision (`55edf6f25`) | 0/15 | 0 | 0 | 0 | 2 | 13/15 |
| `fresh-worn_no_text-1` | Baseline Current Vision (`1bef5d94d`) | 0/15 | 0 | 0 | 0 | 2 | 13/15 |
| `fresh-worn_no_text-1` | Baseline Current + V2 (4-bit) | 0/15 | 0 | 0 | 0 | 2 | 14/15 |
| `fresh-worn_no_text-1` | Baseline Current + Oracle | 0/15 | 0 | 0 | 0 | 2 | 15/15 |
| `fresh-worn_no_text-1` | **Post-fix Vision** | **12/15 (80.0%)** | **0** | 0 | 0 | 269 | 13/15 |
| `fresh-worn_no_text-1` | **Post-fix V2 (4-bit)** | **13/15 (86.7%)** | **0** | 0 | 0 | 270 | 14/15 |
| `fresh-worn_no_text-1` | **Post-fix Oracle** | **14/15 (93.3%)** | **0** | 0 | 0 | 271 | 15/15 |
| `fresh-worn_annotated-1` (308p, 4 refs [2 num, 2 `*`], 8 ctrl) | Baseline Pinned / Current Vision | 0/4 | 0 | 0 | 0 | 0 | 0/4 |
| `fresh-worn_annotated-1` | Baseline Current + V2 (4-bit) | 0/4 | 0 | 0 | 0 | 0 | 2/4 (2/2 num) |
| `fresh-worn_annotated-1` | Baseline Current + Oracle | 0/4 | 2 | 0 | 0 | 4 | 4/4 |
| `fresh-worn_annotated-1` | **Post-fix Vision** | **0/4** | **0** | 0 | 0 | 0 | 0/4 |
| `fresh-worn_annotated-1` | **Post-fix V2 (4-bit)** | **1/4 (1/2 num)** | **1**\* | 0 | 0 | 2 | 2/4 (2/2 num) |
| `fresh-worn_annotated-1` | **Post-fix Oracle** | **1/4 (1/2 num)** | **1**\* | 0 | 0 | 2 | 4/4 |
| `fresh-poor_text_layer-1` (295p, 57 refs, 0 ctrl) | Baseline Pinned / Current Vision | 0/57 | 0 | 0 | 0 | 0 | 21/57 |
| `fresh-poor_text_layer-1` | Baseline Current + V2 (4-bit) | 0/57 | 0 | 0 | 0 | 0 | 57/57 |
| `fresh-poor_text_layer-1` | Baseline Current + Oracle | 0/57 | 0 | 0 | 0 | 0 | 57/57 |
| `fresh-poor_text_layer-1` | **Post-fix Vision** | **21/57 (36.8%)** | **0** | 0 | 0 | 291 | 21/57 |
| `fresh-poor_text_layer-1` | **Post-fix V2 (4-bit)** | **56/57 (98.2%)** | **0** | 0 | 0 | 326 | 57/57 |
| `fresh-poor_text_layer-1` | **Post-fix Oracle** | **56/57 (98.2%)** | **0** | 0 | 0 | 326 | 57/57 |
| **Pooled (971p, 76 refs [74 num, 2 `*`], 13 ctrl)** | **Baseline (all arms)** | **0/76 (0.0%)** | **0–2** | **0** | **0** | **2–6** | **34/76 V · 73/76 V2** |
| **Pooled** | **Post-fix Vision** | **33/76 (43.4% · 44.6% num)** | **0 (0.0%)** | **0** | **0** | **560** | **34/76 (45.9% num)** |
| **Pooled** | **Post-fix V2 (4-bit)** | **70/76 (92.1% · 94.6% num)** | **1/71 (1.4%)**\* | **0** | **0** | **598** | **73/76 (98.6% num)** |
| **Pooled** | **Post-fix Oracle** | **71/76 (93.4% · 95.9% num)** | **1/72 (1.4%)**\* | **0** | **0** | **599** | **76/76 (100.0%)** |

\* On `fresh-worn_annotated-1` page 216, numbered endnote `9` and asterisk footnote `*` sit 1.4 pt apart (`9*`). The emitted link lands on the exact target note (page 280), but the 10×10 pt clickable rectangle covers both adjacent glyphs, so `exact_replay.score` classifies it as `source_ambiguity` (`0` wrong-destination clicks across the entire panel).

V2 4-bit inference peak physical footprints on the 18 GB M3 Pro: `4.834 GB` (`fresh-worn_no_text-1`), `4.711 GB` (`fresh-worn_annotated-1`), `4.729 GB` (`fresh-poor_text_layer-1`).

## Regression checks and cross-family review

- **Cross-family adversarial review (`codex / gpt-6.2-sol` via `Agent Manager/bin/review-diff`):** Flagged four medium edge cases in the initial patch — (1) `detectBodyChapters` discarding a genuine chapter opener at `y < 0.11` with a large display title when the same text repeats as a running header, (2) confirming `ocrLeadingOneAnchor` (`I.` → `1.`) only when the next accepted anchor in the same block is note `2`, (3) bounding `fillMissingNumberedChapters`'s running-header corroboration strictly before the next detected chapter, and (4) joining two-line display titles before comparing to running headers. All four were fixed and covered by unit tests before final verification.
- **Unit & app tests:** `swift test --package-path ArchiveProcessor/ProcessorCore` — **140/140 passed** (including 4 new tests in `PrintedNoteLinkLowQualityTests.swift`); `xcodebuild -scheme ArchiveProcessor -configuration Debug test -only-testing:ArchiveProcessorTests/PrintedNoteLinksTests` — **14/14 passed**, 0 new warnings.
- **Prior panels (zero regressions):**
  - 8-book diagnostic panel (`note_link_def_router_replay.py`): Vision `86/307` exact (`1` wrong, `0` lost), V2 `133/307` exact (`1` wrong, `0` lost) — identical to `dff89ec4c`.
  - 2-book `W52.note-link-endnote-layouts-fresh` panel: Vision `7/22` (`250` whole-book) + `24/40` (`335` whole-book) = `31/62`, `0` lost — identical to `dff89ec4c`.

## Measurement card

- **Truth.** Blind pixel-only references drafted by dual-model `agy+codex` consensus (`note_link_fresh_ref_builder.py annotate-pages --annotators agy+codex`, `$0` subscription, zero Vision/matcher/VLM input; 35/36 pages agreed on first pass, 1 page with an unboxed `*` footnote excluded on freeze), verified with oracle strict-box self-checks (`15/15`, `2/2` non-symbol, `57/57` PASS) before any matcher ran.
  - Disjointness audit (`DISJOINT_OK`, 0 collisions across 66 train, 29 val, 297 diagnostic keys including `W52.note-link-endnote-layouts-fresh`): `c558ffcce65d5d01eef1ff2e6f4e6d833cd1b7dd347d3b55bad01b5130ad699f`.
  - `fresh-worn_no_text-1`: ref SHA-256 `95c96b9a9d9d23ba100c30e1c08f8513a040469ce427e5ce9ee3e07881631351`, PDF SHA-256 `111bec9521299297ded279f7b0bf4f336ffd6964747504b3bd69e8c1a4042541`, `audit-notes` PASS (`0` duplicate pairs; 2 blank endpapers visually verified).
  - `fresh-worn_annotated-1`: ref SHA-256 `610b4538bcd49d3f6648d44f8e344ca899df498f840a6599a5f5838e33d609db`, PDF SHA-256 `c0450603b68870731cfa27ac9786cbe7f894f06439157206ddd5885a7a82e0b7`, `audit-notes` PASS (`0` duplicate pairs; 10 blank endpapers visually verified).
  - `fresh-poor_text_layer-1`: ref SHA-256 `a0aa6d007acaf7127ba4e8fdebd531492e2bd1e73fa4a0b30cbda12b15cb5ed1`, PDF SHA-256 `70ec37c91717f663fd562cc4c61b54a6247b90dd310cc67a4f30f2de32ed0ddc` (sole `audit-notes` candidate pair `[283, 293]` visually confirmed as two identical Project MUSE download cover sheets, not duplicate Notes pages).
- **Selection.** Deterministic `sha256("W52.note-link-low-quality:" + key)` screening over Zotero books strictly disjoint from all prior note-link sets, filtering purely on portrait layout, page count (120–380), and poor/missing embedded text layer + visual scan wear before running Vision, the matcher, or V2. Scored pages were sampled deterministically by `sha256("W52.note-link-low-quality:" + key + ":" + page)` (12 per book).
- **Comparison.** Identical prepared PDFs, whole-book Apple Vision evidence, frozen references, frozen 4-bit V2 weights (`~/Models/archive-suite/note-link-v2-frozen/mlx-4bit-local`), and strict reopened-PDF scorer across baseline (`55edf6f25`, `1bef5d94d`) and post-fix matcher binaries.
- **Noise.** Deterministic replay on three books; no rerun spread or cross-book confidence interval.
- **Scope.** The baseline (`0/76`) is strictly blind; the post-fix rescore (`70/76` V2, `33/76` Vision) is a diagnostic rescore on the same three books after inspecting their failures. V2 ran on the 35 scored pages rather than all 971 pages; Vision and oracle ran whole-book.
