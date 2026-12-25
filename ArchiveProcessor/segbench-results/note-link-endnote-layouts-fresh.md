# Two-column Notes and per-essay Notes on fresh books

**W52.note-link-endnote-layouts-fresh · 2026-12-24 · Fresh-book blind evaluation.** Scored the current matcher (`970df682e`, after `W52.note-link-endnote-layouts`) against the [target bars](../../execution-plans/note-link-endnote-target.md) (at least 90% exact links, at most 1% wrong links, 0 duplicates, 0 Vision links lost, Notes recognised in every book) on two completely untouched books: one monograph with a two-column numbered Notes section (`fresh-two_column_notes-1`, 336 pages, 22 blind references) and one edited volume with 11 per-essay numbered Notes sections (`fresh-per_essay_notes-1`, 274 pages, 40 blind references).

**Verdict: MISSES ALL TARGET BARS, WITH A REGRESSION ON PER-ESSAY NOTES.** The current matcher emits **0/62 exact links (0.0%)** across both books with Vision, with the frozen 4-bit `Qwen3-VL-4B-Instruct` local model (which recalled **61/62 = 98.4%** of the reference markers with 0 control-page false positives), and even with a 100% body-marker oracle. On the fresh edited volume, `W52.note-link-endnote-layouts` regressed from **13/40 exact (247 reopened PDF links, 0 wrong)** with Vision and **23/40 exact (257 reopened PDF links, 0 wrong)** with the local model in the immediately preceding matcher (`75f6e1cb8^`) down to **0/40 exact (0 links)** in `970df682e`.

## Scores by book and arm

All arms ran on the identical prepared PDFs and whole-book Apple Vision evidence, scored against the frozen blind references with strict click-box geometry (`<= 18×14 pt`) and scratch-PDF write and reopen (`note_link_exact_replay.score(..., strict_box=True, reopen=True)`). Local-model (`V2`) arms ran the frozen 4-bit `Qwen3-VL-4B-Instruct` localizer on each book's 12 deterministically sampled scored pages (24 pages total, 332 tiles, 0 control-page false positives) using the frozen replay config (`b0567d9c06f9c5476ad1357465d9cd2fc8995ca20b2f15c8c7ee7010b3e9643d`).

| Book | Arm | Exact | Wrong | Duplicates | Lost vs pre-layouts | Whole-book PDF links | Notes opener / mapped defs |
|---|---|---:|---:|---:|---:|---:|---|
| `fresh-two_column_notes-1` (336p, 22 refs) | Pinned Vision (`55edf6f25`) | 0/22 (0.0%) | 0 | 0 | 0 | 0 | `None` / `None` |
| `fresh-two_column_notes-1` | Pre-layouts Vision (`75f6e1cb8^`) | 0/22 (0.0%) | 0 | 0 | 0 | 0 | p.285 / 0 |
| `fresh-two_column_notes-1` | Current Vision (`970df682e`) | 0/22 (0.0%) | 0 | 0 | 0 | 0 | p.285 / 0 |
| `fresh-two_column_notes-1` | Pre-layouts + V2 (scored pages) | 0/22 (0.0%) | 0 | 0 | 0 | 0 | p.285 / 0 |
| `fresh-two_column_notes-1` | Current + V2 (scored pages) | 0/22 (0.0%) | 0 | 0 | 0 | 0 | p.285 / 0 |
| `fresh-two_column_notes-1` | Current + Body oracle | 0/22 (0.0%) | 0 | 0 | 0 | 0 | p.285 / 0 |
| `fresh-per_essay_notes-1` (274p, 40 refs) | Pinned Vision (`55edf6f25`) | 0/40 (0.0%) | 0 | 0 | 0 | 0 | `None` / `None` |
| `fresh-per_essay_notes-1` | Pre-layouts Vision (`75f6e1cb8^`) | 13/40 (32.5%) | 0 | 0 | 0 | 247 | `None` (per-essay) / 0 |
| `fresh-per_essay_notes-1` | Current Vision (`970df682e`) | 0/40 (0.0%) | 0 | 0 | **13** | 0 | p.138 (wrong) / 81 |
| `fresh-per_essay_notes-1` | Pre-layouts + V2 (scored pages) | 23/40 (57.5%) | 0 | 0 | 0 | 257 | `None` (per-essay) / 0 |
| `fresh-per_essay_notes-1` | Current + V2 (scored pages) | 0/40 (0.0%) | 0 | 0 | **23** | 0 | p.138 (wrong) / 81 |
| `fresh-per_essay_notes-1` | Pre-layouts + Body oracle | 23/40 (57.5%) | 0 | 0 | 0 | 257 | `None` (per-essay) / 0 |
| `fresh-per_essay_notes-1` | Current + Body oracle | 0/40 (0.0%) | 0 | 0 | **23** | 0 | p.138 (wrong) / 81 |
| **Pooled (610p, 62 refs)** | **Pre-layouts Vision (`75f6e1cb8^`)** | **13/62 (21.0%)** | **0** | **0** | **0** | **247** | |
| **Pooled (610p, 62 refs)** | **Current Vision (`970df682e`)** | **0/62 (0.0%)** | **0** | **0** | **13** | **0** | |
| **Pooled (610p, 62 refs)** | **Pre-layouts + V2 (scored pages)** | **23/62 (37.1%)** | **0** | **0** | **0** | **257** | |
| **Pooled (610p, 62 refs)** | **Current + V2 (scored pages)** | **0/62 (0.0%)** | **0** | **0** | **23** | **0** | |

## Attribution and failure diagnosis

Marker detection is **not** the bottleneck on either book:

- **Vision marker recall** on scored pages: `7/22` on `fresh-two_column_notes-1`, `24/40` on `fresh-per_essay_notes-1` (`31/62` pooled).
- **Local model (`Qwen3-VL-4B-Instruct`) marker recall** on scored pages: **`21/22` (95.5%)** on `fresh-two_column_notes-1` (168 tiles, 174.8s inference, 4.27 GB peak footprint) and **`40/40` (100.0%)** on `fresh-per_essay_notes-1` (164 tiles, 180.8s inference, 4.45 GB peak footprint), with **0 false positives on the 4 control pages**.
- **Body oracle confirmation:** Substituting 100% of the frozen reference body markers yields `0/22` and `0/40` for `970df682e`, proving the 0% exact rate is entirely in `PrintedNoteLinks`.

Two concrete matcher failures explain the 0/62 score (filed as `W52.note-link-endnote-layouts-fix`, baseline `970df682e`):

1. **Per-essay regression (`PrintedNoteLinks.articleEndnotes`):** In `75f6e1cb8^`, `articleEndnotes` linked 6 of the 7 sampled essays on `fresh-per_essay_notes-1` with **23/23 (100%) exact** under V2 (`0/17` only on one essay) and 247/257 whole-book links with 0 wrong. In `970df682e`, `articleEndnotes` aborts and returns `nil` for the entire volume (a single section hitting the whole-book restart/overlap abort cancels all 11 essays), falling through to `backmatterEndnotes`, which falsely treats Essay 5's mid-book `Notes` heading (page 138 of 274) as a book-wide backmatter opener and emits 0 links.
2. **Two-column Notes unmapped (`PrintedNoteLinks.pageRangeEndnotes` / `backmatterEndnotes`):** On `fresh-two_column_notes-1`, the Notes section runs 37 two-column portrait pages (pages 285–321) with `Notes to Pages <start>–<end>` running headers and chapter subheadings inside the columns. `findBackmatterOpener` locates page 285, but `pageRangeEndnotes` emits 0 links and `backmatterEndnotes` maps 0 chapter-scoped definitions, producing 0 links across the book.

## Saved PDF verification

All 18 reopened scratch PDFs (6 Vision replays across `pinned`, `pre_layouts`, `fixed` plus 12 V2 single-pass/two-pass/baseline replays) passed `qpdf --check` with exit code `0`. Annotation counts in the reopened PDFs matched emitted counts exactly (`0` in all `970df682e` PDFs; `247` in `pre_layouts` Vision and `257` in `pre_layouts` V2 on `fresh-per_essay_notes-1`, with 0 wrong destinations and 0 duplicate annotations on scored pages). Note: the source PDF for `fresh-per_essay_notes-1` carries a benign missing xref-stream self-entry warning (`qpdf` exit 3 on read), which `qpdf --warning-exit-0` handled cleanly and which disappeared in all reopened output PDFs (`qpdf --check` exit 0).

## Measurement card

- **Truth.** Blind pixel-only references drafted by Claude Sonnet 5.6 + Claude Haiku 4.5 (`note_link_fresh_ref_builder.py annotate-pages --annotators claude`, `$0` subscription, no Vision/matcher/VLM input), visually adjudicated on 300-DPI body + Notes crop sheets, audited for zero duplicate Notes scans (`audit-notes` PASS on both books), and frozen with oracle strict-box self-checks (`22/22` and `40/40` exact, 0 wrong) before any matcher ran.
  - Disjointness audit (`DISJOINT_OK`, 0 collisions across 66 train, 29 val, 295 diagnostic keys): `ea5446c41ce0e5cb53dbce1a55aeb9c5ae83133dc9f9ca58d8b2fa6134c6162c`.
  - `fresh-two_column_notes-1`: 12 scored pages (2 control), 22 references, ref SHA-256 `c80ad3418454fbabe79cee53689467f2516c75fe5960eed5c2ffd1f21f682c22`, PDF SHA-256 `609befed98ae8db6e4a267a2db55d2d46ced84a5b5f2ea7b4278f9a73cb6066d`, notes audit SHA-256 `9e5f071475586224e0a1e2ad7c5b33c4ee0da2c44c758a580c2f4f0ff5e2b387`.
  - `fresh-per_essay_notes-1`: 12 scored pages (2 control), 40 references, ref SHA-256 `2cc8af063f9e80c4d0e62b08f54620e727bdc362824f4dcc227a6d0bf9bb3b82`, PDF SHA-256 `4b330539297b9681ec9bc2122a5f0b9581913d71f93a96925b169413f142b360`, notes audit SHA-256 `0b3527c246b59099f0c6b4ba0f6543789ec50385533eacbc8ac17c3b6ac1e332`.
- **Selection.** Deterministic `sha256("W52.note-link-endnote-layouts-fresh:" + key)` ranking over Zotero books strictly disjoint from every prior note-link set (V2 train/val, reserved holdouts, sealed 8-book panel, W49 diagnostic books, `final`, `numbered-endnotes`, `untouched-2026-12-20`), screened purely for portrait 1-up layout and target Notes structure (two-column numbered Notes; edited volume with per-essay numbered Notes) without running Vision, the matcher, or any VLM. Scored body pages were sampled deterministically by `sha256(seed:key:page)` (12 per book).
- **Comparison.** Identical prepared PDFs, Apple Vision evidence, frozen references, and strict reopened-PDF scorer across `55edf6f25` (pinned), `75f6e1cb8^` (pre-layouts), and `970df682e` (current). V2 tiles were shared between `pre_layouts` and `current` via tile cache.
- **Noise.** Deterministic replay on two books (one per layout); no rerun spread and no cross-book confidence interval.
- **Scope.** Evaluates the matcher and frozen 4-bit localizer on two fresh books (one two-column Notes monograph, one edited volume with per-essay Notes) through scratch-PDF write and reopen; V2 ran on the 24 scored pages rather than all 610 pages (whole-book oracle and Vision arms confirm `970df682e` emits 0 links book-wide on both books).

## Repair replay (W52.note-link-endnote-layouts-fix)

The repaired matcher recognises both Notes layouts. With exact body markers supplied, all 62 reference links
reach the correct entries. The two-column book now opens Notes at scan 285 and maps 707 numbered definitions
using the printed page ranges. The folio reader accepts colons between titles and page numbers and uses a
separately corroborated run for Roman-numbered front matter. A Notes running head can span the transition to
Arabic numbering.

In the edited volume, a running folio read between notes 1 and 2 had triggered a whole-book restart check.
The matcher now requires repeated note numbers to corroborate a restart and confines an ambiguous section
to its own essay. It also preserves the earlier body pages of a long essay when the markers briefly drop from
three digits to two and then return to the same sequence.

| Book | Body-marker evidence | Exact | Wrong | Duplicates | Whole-book PDF links |
|---|---|---:|---:|---:|---:|
| Two-column Notes | Apple Vision | 7/22 | 1 | 0 | 250 |
| Two-column Notes | Saved V2 detections | 21/22 | 1 | 0 | 264 |
| Two-column Notes | Reference markers | 22/22 | 0 | 0 | 264 |
| Per-essay Notes | Apple Vision | 24/40 | 0 | 0 | 335 |
| Per-essay Notes | Saved V2 detections | 40/40 | 0 | 0 | 351 |
| Per-essay Notes | Reference markers | 40/40 | 0 | 0 | 351 |
| **Both books** | **Apple Vision** | **31/62** | **1** | **0** | **585** |
| **Both books** | **Saved V2 detections** | **61/62** | **1** | **0** | **615** |
| **Both books** | **Reference markers** | **62/62** | **0** | **0** | **615** |

All 13 Vision links and all 23 V2 links scored exact before the regression still score exact. The four control
pages have zero links. Each wrong link follows a separate misread body marker on the two-column book. Vision
read 37 as 47, and V2 read 1 as 11. The V2 replay reaches 98.4% exact, with 1 of 62 scored clicks (1.6%)
going to the wrong entry.

This is a diagnostic rescore on the original two books after inspecting their failures. It reuses the frozen
references, whole-book Vision evidence and saved V2 detections from the measurement card above. The six
scratch PDFs were rescored after reopening with strict click geometry, and all six passed `qpdf --check`.

The earlier eight-book panel provides a separate regression check against `970df682e`. On identical saved
evidence, Vision remained at 86/307 exact and V2 at 133/307 exact. Each arm retained the same single wrong
link, with zero duplicates, control-page links or exact links lost.
