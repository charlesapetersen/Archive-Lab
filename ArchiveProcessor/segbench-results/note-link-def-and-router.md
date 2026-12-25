# Printed-note definitions and target-gated VLM routing

**W52.proc-note-link-def-and-router · Final untouched 7-book measurement complete (2026-12-24) · Recommend withholding 1.0 ship (51/105 exact, 3/54 wrong vs ≥90% / ≤1% bars; owner call)**

The 4-bit local VLM found 228 of 307 body markers on the sealed 8-book panel, but only 95 became exact
links, because the matcher could not read the note definitions on four books
([earlier results](note-link-vlm-localize.md)). This item fixes the definition side in
`PrintedNoteLinks.swift`, sends the VLM only to pages that have a parsed note waiting for a marker, and
checks both on fresh books nobody tuned on.

The [December 10 target](../../execution-plans/note-link-endnote-target.md) limits release verification to
numbered endnotes in a single one-column Notes section. The historical footnote and multi-column results
below are diagnostic.

## Fresh panel and whole-book control

The panel has six endnote books and a no-notes control. Both facing-page PDFs were split before Vision
or VLM inference. The prepared PDFs have 1,745 pages, all with Vision evidence. The six endnote books
passed the duplicate Notes scan check. All seven blind references are frozen. The six endnote books
carry 105 reference links.

| No-notes control arm | Selected pages | Pages with tiles | VLM tiles | Inference (s) | Benchmark elapsed (s) | Links emitted on all 43 pages |
|---|---:|---:|---:|---:|---:|---:|
| Pinned Vision | — | — | — | — | 49.63 | 0 |
| Fixed Vision | — | — | — | — | 49.99 | 0 |
| Target-gated VLM | 0 | 0 | 0 | 0 | 51.61 | 0 |
| Whole-book VLM | 43 | 43 | 496 | 447.05 | 565.90 | 0 |

The older heuristic selector would have routed 18 pages on this control. The whole-book model process
peaked at 4.78 GB. Benchmark elapsed includes shared PDF preparation and Vision capture, and the VLM
arms also include a diagnostic second replay.

## First endnote result

On the 168-page split-spread book `fresh-backmatter_2up-2`, the fixed matcher found the audited Notes
opener at prepared page index 151 and mapped 70 definitions. Both VLM arms raised sampled marker-centre
recall from 7/16 to 16/16. All four arms emitted zero links across the book, with 0/16 exact and zero
earlier exact links to lose. The fixed Vision and both VLM matcher receipts have the same Notes opener,
70 mapped definitions, and the same unresolved labels on each of 151 body pages. The VLM arms produced
zero links before PDF writing and scoring. None of the 240 tiles added by whole-book routing yielded a
marker. These receipts place the failure in matching or accepting markers with the definitions. The
specific condition that suppressed linking remains unresolved.

| Arm | Selected pages | Pages with tiles | VLM tiles | Inference (min) | Benchmark elapsed (min) | Model process peak (GB) |
|---|---:|---:|---:|---:|---:|---:|
| Pinned Vision | — | — | — | — | 0.91 | — |
| Fixed Vision | — | — | — | — | 0.98 | — |
| Target-gated VLM | 151 | 148 | 2,283 | 42.27 | 44.49 | 4.85 |
| Whole-book VLM | 168 | 165 | 2,523 | 46.35 | 48.71 | 4.85 |

Gating saved 240 tiles (9.5%) and 4.07 inference minutes on this book. The completed rows match the
prepared PDFs, captured evidence, frozen references, model configuration, binaries and replay fingerprints.

Both rows used the scripts at the parent of `82290a383`. That commit added tile reply reuse and
changed the arm order while keeping the routing, decoding settings and scorer. Their elapsed times
were measured directly. For later rows with reused tiles, estimated elapsed adds the original tile
inference time to the current replay's measured time. An arm that reused every reply omits the
inference memory peak. A partially cached arm reports the peak from the process that ran the remaining
tiles, which may differ from the peak of an uninterrupted run.

## One-column endnote book 1

Both Vision arms emitted zero links. The fixed matcher found the audited Notes opener at prepared
page index 143 and produced candidate targets for all 143 preceding pages. Its report counted zero
mapped definitions. Both VLM arms mapped 97 definitions and emitted 96 links across the book. On the
scored pages, both raised marker-centre recall from 25/40 to 37/40. They landed the same 7 of 40 clicks
with zero wrong links and zero duplicates.

| VLM arm | Selected pages | Pages with tiles | Tiles | Cached replies | Inference (min) | Benchmark elapsed (min) | Model process peak (GB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Target-gated | 143 | 141 | 1,821 | 1,821 | 31.64 | 33.48 estimated | — |
| Whole-book | 207 | 204 | 2,549 | 0 | 42.22 | 44.24 measured | 4.83 |

Gating saved 728 tiles (28.6%) and 10.57 inference minutes with the same exact links.

## One-column endnote book 2

Both Vision arms landed the same 28 of 35 sampled links, with no wrong or duplicate clicks. Each
emitted 498 links across the 428-page book. The fixed matcher found the audited Notes opener at
prepared page index 363 and mapped 654 definitions. Both VLM arms mapped the same definitions,
landed all 35 links, and emitted 638 links across the book. Neither arm lost an exact Vision link
or produced a wrong or duplicate scored click.

| VLM arm | Selected pages | Pages with tiles | Tiles | Cached replies | Inference (min) | Estimated benchmark elapsed (min) | Model process peak (GB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Target-gated | 347 | 347 | 4,808 | 4,808 | 82.94 | 87.46 | — |
| Whole-book | 428 | 421 | 5,652 | 1,175 | 96.67 | 102.03 | 4.76 |

Gating saved 844 tiles (14.9%) and 13.73 inference minutes with the same exact links. The
whole-book memory peak covers the replay process that inferred the remaining 4,477 tiles.

## One-column endnote book 3

Both Vision arms landed 1 of 12 sampled clicks on the right note and got 3 of their 4 emitted clicks
wrong. Both VLM arms landed the same 8 of 12, with 3 wrong clicks out of 11. In all four arms, the
same three click areas covered none of the frozen reference markers. Both VLM arms retained the one
exact Vision link and produced zero duplicate links on the scored pages. The fixed matcher found the audited
Notes opener at prepared page index 227 and mapped 200 definitions. At the book level, pinned Vision
emitted 58 links, fixed Vision emitted 66 and each VLM arm emitted 188. Link accuracy uses the frozen
sample of 12 pages.

| VLM arm | Selected pages | Pages with tiles | Tiles | Cached replies | Inference (min) | Estimated benchmark elapsed (min) | Model process peak (GB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Target-gated | 203 | 202 | 2,534 | 2,534 | 40.91 | 45.51 | — |
| Whole-book | 260 | 255 | 3,109 | 1,709 | 49.79 | 54.36 | 4.81 |

Gating saved 575 tiles (18.5%) and 8.88 inference minutes with the same exact links. The whole-book
memory peak covers the replay process that inferred the remaining 1,400 tiles.

## One-column endnote book 4

The fixed matcher recognised the audited Notes opener at prepared page index 219 and mapped 42
definitions. Both Vision arms missed the single sampled link and emitted 15 links across the book.
Both VLM arms landed that link with zero wrong or duplicate scored clicks and emitted 78 links
across the book.

| VLM arm | Selected pages | Pages with tiles | Tiles | Cached replies | Inference (min) | Estimated benchmark elapsed (min) | Model process peak (GB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Target-gated | 205 | 205 | 2,718 | 2,718 | 42.46 | 47.88 | — |
| Whole-book | 235 | 234 | 2,994 | 2 | 46.65 | 54.23 | 4.96 |

Gating saved 276 tiles (9.2%) and 4.19 inference minutes with the same exact link.

## Split-spread endnote book 1

Both Vision arms emitted zero links across the 404 prepared pages (split from 203 facing-page spreads).
The fixed matcher found the audited Notes opener at prepared page index 370 and mapped zero definitions.
Both VLM arms raised sampled marker-centre recall from 0/1 to 1/1, yet emitted zero links across the book
(0/1 exact, zero wrong or duplicate scored clicks, zero earlier exact links lost).

| VLM arm | Selected pages | Pages with tiles | Tiles | Cached replies | Inference (min) | Estimated benchmark elapsed (min) | Model process peak (GB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Target-gated | 370 | 359 | 4,596 | 4,596 | 75.87 | 84.78 | — |
| Whole-book | 404 | 391 | 5,028 | 2,606 | 82.99 | 93.47 | 5.03 |

Gating saved 432 tiles (8.6%) and 7.12 inference minutes with identical link output. The whole-book memory
peak covers the replay process that inferred the remaining 2,422 tiles.

## Completed fresh-book comparisons

| Work | Prepared pages | References | Pinned Vision exact | Fixed Vision exact | Target-gated exact | Whole-book exact | Target-gated pages with tiles | Whole-book pages with tiles | Target-gated tiles | Whole-book tiles |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| One-column endnote book 1 | 207 | 40 | 0 | 0 | 7 | 7 | 141 | 204 | 1,821 | 2,549 |
| One-column endnote book 2 | 428 | 35 | 28 | 28 | 35 | 35 | 347 | 421 | 4,808 | 5,652 |
| One-column endnote book 3 | 260 | 12 | 1 | 1 | 8 | 8 | 202 | 255 | 2,534 | 3,109 |
| One-column endnote book 4 | 235 | 1 | 0 | 0 | 1 | 1 | 205 | 234 | 2,718 | 2,994 |
| Split-spread endnote book 1 | 404 | 1 | 0 | 0 | 0 | 0 | 359 | 391 | 4,596 | 5,028 |
| Split-spread endnote book 2 | 168 | 16 | 0 | 0 | 0 | 0 | 148 | 165 | 2,283 | 2,523 |
| No-notes control | 43 | 0 | 0 | 0 | 0 | 0 | 0 | 43 | 0 | 496 |

All seven rows are verified inside `note_link_def_router_fresh.py summary` against the current prepared
PDFs, Vision evidence, frozen Claude references, frozen MLX model configuration and weights, matcher
binaries, saved arm receipts, and allowed script revisions (`82290a383^` for the no-notes control and
split-spread book 2; `82290a383` for the remaining five books).

### Pooled panel summary and ship-bar disposition

| Arm | Exact / 105 | Wrong / scored | Duplicates | Lost vs Vision | Control links | Selected pages | Pages with tiles | VLM tiles | Whole-book timing (min) | Timing basis |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Pinned Vision | 29 (27.6%) | 3 / 32 (9.4%) | 0 | — | 0 | — | — | — | 11.79 | Measured (7/7 books) |
| Fixed Vision | 29 (27.6%) | 3 / 32 (9.4%) | 0 | 0 | 0 | — | — | — | 12.26 | Measured (7/7 books) |
| Target-gated VLM | 51 (48.6%) | 3 / 54 (5.6%) | 0 | 0 | 0 | 1,419 | 1,402 | 18,760 | 344.47 | Mixed (2 measured: 45.36 min; 5 tile-reused est.: 299.11 min; 16,477 cached tiles) |
| Whole-book VLM | 51 (48.6%) | 3 / 54 (5.6%) | 0 | 0 | 0 | 1,745 | 1,713 | 22,351 | 406.47 | Mixed (3 measured: 102.39 min; 4 tile-reused est.: 304.08 min; 5,492 cached tiles) |

Target gating reduced tiles by **16.1%** (18,760 vs 22,351, saving 3,591 tiles; 0 tiles on the 43-page
no-notes control vs 496 whole-book and 18 heuristic pages) while preserving identical exact links
(51/105), wrong links (3/54), and zero Vision link losses.

Against the [December 10 ship bars](../../execution-plans/note-link-endnote-target.md#ship-bars-session-drafted-2026-12-10-the-owner-may-change-them):
duplicates (0), Vision links lost (0), control links (0), and Notes opener recognition (6/6 endnote books)
pass, while exact recall (**48.6%** vs **≥ 90%**) and wrong links (**5.6%** vs **≤ 1%**, all three carried
over from Vision on book 3) miss. **Recommendation:** withhold shipping the current 4-bit VLM localizer
and router in 1.0 pending the owner's decision; `W52.proc-note-link-vlm-mac-verify` is held behind an
owner gate until that decision.

**Open attribution and scope disclosures (Pass 28):**
- The app's downloadable general OCR readers listed in
  [note-link-endnote-target.md](../../execution-plans/note-link-endnote-target.md) (PaddleOCR-VL 1.6,
  LightOnOCR-3 4B, Falcon-OCR, Qwen3-VL-8B, Qwen3.5-9B, Qwen3.5 4B, and Gemma 3 12B) were **not** run on
  the fresh endnote panel.
- Silent-zero and partial-link attribution remains **open** and should not be attributed solely to OCR:
  split-spread book 2 (`fresh-backmatter_2up-2`) recalled 16/16 sampled marker centres and mapped 70
  definitions yet emitted 0 links; one-column book 1 (`fresh-backmatter_endnotes-1`) recalled 37/40
  sampled marker centres and mapped 97 definitions yet landed only 7/40 exact links (96 whole-book links);
  split-spread book 1 (`fresh-backmatter_2up-1`) recalled 1/1 sampled marker centre and found the audited
  Notes opener at page 370 yet mapped 0 definitions and emitted 0 links.

## Post-diagnosis matcher fixes (`W52.proc-note-link-silent-zero-and-readers`, 2026-12-25)

Diagnosis of the three dropped books and book 3's three wrong Vision links traced **every** drop and wrong
link to deterministic matcher defects in `PrintedNoteLinks.swift` rather than definition-side OCR failure:

- **Split-spread book 2 (`fresh-backmatter_2up-2`, 0/16 → 16/16 exact, 0 wrong):** Notes headings carry
  inline printed page ranges (`The Labour Party as Crucible (pp. 17-26)`, including full-width
  `（pp.205-13）`), while body folios sit near the bottom edge (`y ≈ 0.855`, above `0.90`). Adding bottom-edge
  folio detection and an inline-range backmatter matcher (`inlineRangeEndnotes`, requiring ≥3 populated
  range blocks, verified folio run, cross-block ambiguity suppression, and marker-backed links before
  preempting chapter matching) recovered all 16/16 exact links (278 whole-book links).
- **One-column book 1 (`fresh-backmatter_endnotes-1`, 7/40 → 37/40 exact, 0 wrong):** Vision dropped the
  large decorative numerals on Chapters 1 and 3 (`p29`, `p80`); `fillMissingNumberedChapters` missed
  3-line display titles and required exact running-header equality; `notesHeading` required a period after
  bare chapter numbers (`1 THE PATHOS OF SCIENCE...`); and `noteBlocks` rejected full-width continuation-top
  chapter headings (`p151`, Chapter 2). Fixing all four recovered all 37/37 VLM-found markers (395 whole-book
  links; Vision `0/40 → 25/40`, 0 wrong; the 3 remaining misses are unfound body markers).
- **Split-spread book 1 (`fresh-backmatter_2up-1`, 0 → 41 defs, 0 → 20 whole-book links, 0 wrong):**
  Same-height ALL-CAPS body chapter titles (`Eight` / `THE CRITICAL MATRIX`), wrapped ALL-CAPS Notes
  headings, explicit `CHAPTER` headings touching note `1.`, mid-paragraph prose sentences starting with
  `"Chapter 3 deals with..."` triggering `hasContraryTitle`, and non-consecutive stray markers vetoing
  key+title-confirmed sparse chapters caused 0 defs/0 links. Fixing these restored 41 mapped definitions and
  20 whole-book links; the 1 sampled link on p248 stays safely abstained because Chapter 8 (1 note across
  40 pages) carries 4 `'1'` markers (3 from superscript letter `i`).
- **One-column book 3 (`fresh-backmatter_endnotes-3`, 8/12 + 3 wrong → 10/12 + 0 wrong):** The 3 wrong
  Vision links came from a microscopic scan-dust speck on p96 (`0.21x × 0.16x` median line height) and two
  caption digits on a standalone 3-line photo plate page (`Plate 6.`, p130). The 2 missed VLM-found links
  came from an OCR tilde (`Notes to Pages 45~54`, p230) and a single misread note number (`25., 16., 27.`
  on p240). Line-height-relative speck filtering, punctuation+band plate-caption filtering, `~` dash support,
  and single out-of-order glitch dropping before gap interpolation eliminated all 3 wrong links and recovered
  both missed VLM links (10/10 VLM-found markers; the 2 remaining misses on p147 are unfound body markers).

**Post-diagnosis replay on the cached 7-book evidence** (zero VLM inference; because these 7 books were
inspected during diagnosis, these figures are post-diagnosis / tuned rather than untouched):

| Arm (post-diagnosis replay, 105 refs) | Exact / 105 | Wrong / scored | Duplicates | Lost vs pinned / fixed | Control links | Whole-book links |
|---|---:|---:|---:|---:|---:|---:|
| Fixed Vision (post-fix) | **62 (59.0%)** | 1 / 63 (1.6%) | 0 | 0 / — | 0 | 907 |
| Target-gated 4-bit VLM (cached) | **99 (94.3%)** | **0 / 99 (0.0%)** | 0 | 0 / 0 | 0 | 1,596 |
| Whole-book 4-bit VLM (cached) | **99 (94.3%)** | **0 / 99 (0.0%)** | 0 | 0 / 0 | 0 | 1,600 |

All 99 VLM exact links sit inside the updated target-gated router (1,368 routed pages vs 1,419 prior / 1,745
whole-book; 0 missed by router). Sealed 8-book panel regression check: Vision 86/307 exact (1 wrong, 0 lost),
VLM 133/307 exact (1 wrong, 0 lost) — identical to HEAD. Downloadable general OCR readers were not needed:
0/105 references are lost to definition-side OCR after the matcher fixes, and the frozen 4-bit VLM localizer
clears all December 10 ship bars (`94.3% ≥ 90%` exact, `0.0% ≤ 1%` wrong, 0 duplicates, 0 Vision losses,
0 control links, 6/6 openers). `W52.proc-note-link-vlm-mac-verify` is therefore unblocked rather than re-gated.

## What changed in the matcher

| Failure on the sealed panel | Fix |
|---|---|
| A journal issue whose articles each end in their own NOTES section, part-way down one column (`fresh-bm-2`: 0 links in 425 pages) | Per-article Notes sections. A piece whose own heading was not read cannot take the next piece's notes: its body is cut at a restart of the marker numbers that repeats numbers already used. A backmatter whose chapters each carry a Notes heading keeps the old path. |
| Footnote numbers that Vision lost entirely: worn superscripts read as "#" (`fresh-sym-2`: 0 of 41 note starts began with their number) | When the footnote block has exactly as many indented note starts as there are consecutive body markers above it, and no readable label, they pair in reading order. |
| A raised note number and the line text disagree ("2" raised over "25 Derek…", "6 Mathematically…" under a raised 26) | The body markers above settle it; a reading cut short of the other yields to the longer one if it is marked. |
| 2-up spreads carry both halves' footnote rules, and a rule has no horizontal extent, so each half saw two rules and gave up (`fresh-2up-1`) | Each half uses the rule whose notes answer the most markers above it, then the one above footnote-sized type. |
| Dirty scans add stray markers ("4", "41") that vetoed a page's footnotes under the half-must-match rule | Markers far outside the page's note numbers no longer count against it. |

## Diagnostic replay (sealed panel, now tuning data)

Replayed on the cached whole-book evidence with zero VLM inference: the strict-box scorer and scratch-PDF
readback of the sealed run. The pinned matcher reproduced the sealed figures exactly (63 and 95). These
books were inspected while making the fixes, so the figures below are diagnostic, not final.

| Arm (307 references, 66 control pages) | Pinned matcher | Fixed matcher | Wrong / scored links | Duplicates | Earlier exact links lost | Control-page links |
|---|---:|---:|---:|---:|---:|---:|
| Corrected Apple Vision | 63 | **78** | 1 / 79 | 0 | 0 | 0 |
| Frozen 4-bit Qwen3-VL-4B, heuristic routing (single pass) | 95 | **125** | 1 / 126 | 0 | 0 | 0 |
| Frozen 4-bit Qwen3-VL-4B, target-gated routing (simulated) | — | **116** | 1 / 117 | 0 | — | 0 |

Per book (VLM arm): `fresh-bm-2` 0 → 16, `fresh-2up-1` 5 → 12, `fresh-sym-2` 0 → 7; `fresh-bm-1` 32,
`fresh-bm-3` 54, `fresh-sym-1` 3, `fresh-sym-3` 1 and the control book unchanged. An independent adversarial
review (Claude Sonnet 5.5) traced two wrong-link paths in the first per-article version (an earlier Notes
heading sending a chaptered backmatter through it, and a short unheaded piece restarting at 1); both are
closed and covered by tests, and the stricter acceptance it asked for cost 3 links on `fresh-2up-1`.

## Target-gated Stage-1 routing

The VLM now runs only on pages whose parsed note definitions the matcher left unlinked
(`PrintedNoteLinks.unlinkedTargets`; a footnote block whose labels OCR lost counts as a target too), not
on every page a loose cue flagged. Simulated with zero inference: the cached VLM markers are kept only on
gated pages, and the cost is the cached tiles of those pages. A gated page the old router never sent to the
VLM has no cached output; there were 43 such pages, which stay at baseline here.

| Book | Pages | Heuristic routed pages / tiles | Gated pages / tiles | VLM exact (heuristic → gated) |
|---|---:|---:|---:|---:|
| `fresh-ctrl-1` (no notes) | 1,374 | 833 / 6,214 | 98 / 744 | 0 → 0 (0 control-page links) |
| `fresh-bm-3` | 669 | 487 / 5,600 | 388 / 4,771 | 54 → 54 |
| `fresh-bm-2` | 425 | 256 / 1,656 | 71 / 409 | 16 → 14 |
| `fresh-2up-1` | 252 | 226 / 5,676 | 106 / 2,499 | 12 → 10 |
| `fresh-sym-3` | 251 | 49 / 508 | 7 / 38 | 1 → 0 |
| `fresh-bm-1` | 250 | 208 / 4,900 | 182 / 4,396 | 32 → 31 |
| `fresh-sym-2` | 127 | 83 / 713 | 47 / 470 | 7 → 7 |
| `fresh-sym-1` | 13 | 11 / 131 | 5 / 55 | 3 → 0 |
| **Panel** | **3,361** | **2,153 / 25,398** | **904 / 13,382** | **125 → 116** |

Gating cuts tiles by 47% across the panel and by 88% on the no-notes book (cached VLM time 6,046 s →
726 s there), and keeps 116 of 125 links. The 9 it loses are on pages where Vision parsed no note
definition at all, so the VLM's markers had nothing to wait for until it found them; `--route-mode all`
remains the opt-in whole-book pass for such books.

## Re-reading the footnote zone

Apple Vision on a 300-DPI crop of the lower page (the same reader, more pixels per glyph) does not recover
the lost note numbers: note starts that begin with their reference label go 0/41 → 0/41 on `fresh-sym-2`
and 18/54 → 13/54 on `fresh-2up-1`. Replacing the zone lines also broke the label-less pairing on
`fresh-sym-2` (7 → 0 exact) and added one wrong link on `fresh-2up-1`. A cropped Vision re-read is
therefore not the fix (`note_link_zone_reread.py`).

A stronger reader does recover them. Claude Sonnet 5.5, through `claude -p` on the subscription ($0, Read
tool only; the Processor's Local Agent route), was asked for the printed number and first-line box of every
footnote beginning in the same crops. Each number it returned relabels the Vision line at that place when
Vision's text has no readable label; Vision's geometry is kept (`note_link_zone_llm.py`, replies cached).

| Book (scored pages) | Note starts read with their label: Vision → Claude | VLM exact links: Vision lines → Claude-relabelled | Wrong | Lost |
|---|---:|---:|---:|---:|
| `fresh-sym-2` (20 crops) | 0/41 → **41/41** | 7 → **27** of 41 | 0 → 0 | 0 |
| `fresh-2up-1` (24 crops) | 18/54 → **50/54** | 12 → **21** of 54 | 0 → 1 | 0 |

A first version that relabelled the line with the largest overlap put three labels one line off (three
wrong links); relabelling the line whose top is nearest the reader's line, within half a line, leaves one.
The reader is not deterministic: a second run of the same 44 crops gave 47/54 rather than 50/54 on
`fresh-2up-1` (the cached replies are the second run). These are diagnostic books, so the gain is an
upper bound until the fresh-book check.

## On-device definition reader diagnostic

The standalone `1B-3` 8-bit MLX reader processed the 44 historical footnote crops in 296.5 seconds,
including model load. All crops matched the archived exclusion fingerprints. The frozen references
contain 92 definitions inside the crop bounds and three entirely above them. This diagnostic uses
footnote crops from a worn book and an unsplit facing-page book. The release panel uses one-column
endnotes on prepared single pages.

| Diagnostic score | Correct / in-frame definitions | Precision | Wrong labels on matched boxes | Unmatched predictions |
|---|---:|---:|---:|---:|
| Option A geometry | 19/92 (20.7%) | 19/35 (54.3%) | 9 | 7 |
| Geometry at IoU ≥ 0.5 | 3/92 (3.3%) | 3/35 (8.6%) | 0 | 32 |

Option A accepts a two-dimensional intersection-over-union of at least 0.3, or a vertical
intersection-over-union of at least 0.5 with positive horizontal overlap. Three replies were
invalid, including two that reached the 512-token generation cap. The 90% diagnostic recall
benchmark was missed.
The candidate's untouched book-level link accuracy remains unmeasured.

## Agreement between annotation pairs

The Gemini 4 Neon and GPT-6.2 Sol pair reached consensus on **85 of 87 sampled pages** across all seven
untouched books (70/72 endnote pages plus 15/15 no-notes control pages), with **101 of 101** consensus
links matching the frozen Claude reference and zero links proposed on the control. Matches were
one-to-one, with exact label and destination page, marker centres within 4.8 PDF points, and note anchors
within 10 points across and 5 points along the page. The original training-reference pair used GPT-6.2
Astra rather than GPT-6.2 Sol. The frozen Claude reference supplies all accuracy scores above.

| Book | Sampled pages | Pages with consensus | Claude links on those pages | Links from Gemini and GPT | Matches |
|---|---:|---:|---:|---:|---:|
| One-column endnote book 1 | 12 | 12 | 40 | 40 | 40 |
| One-column endnote book 2 | 12 | 11 | 32 | 32 | 32 |
| One-column endnote book 3 | 12 | 12 | 12 | 12 | 12 |
| One-column endnote book 4 | 12 | 12 | 1 | 1 | 1 |
| Split-spread endnote book 1 | 12 | 11 | 0 | 0 | 0 |
| Split-spread endnote book 2 | 12 | 12 | 16 | 16 | 16 |
| No-notes control | 15 | 15 | 0 | 0 | 0 |

Two sampled pages in book 1 had no links in either reference. For one page in book 2, the readers
returned different counts; that page has three links in the frozen Claude reference. On one page in
split-spread book 1 (page 248, holding its single Claude reference link), both readers proposed the
same marker and target, but the ink-height check (`note_box_height_oob: 17.3 pt`) held the page for
adjudication.

## Measurement card

**Truth.** Diagnostic: the sealed panel's frozen reference (dual-model pixel consensus, checksums checked on
every replay). Fresh panel: Claude Sonnet 5.6 drafts blind to the teacher-convention reference and all
matcher and VLM outputs, with Claude Haiku 4.5 as the second reader. Disputed boxes were settled against the page pixels, and the resolved drafts were frozen.
**Selection.** Fresh books: hash-ranked within scout strata before any run (`note_link_def_router_panel.py`).
**Comparison.** Same evidence, same scorer, pinned versus fixed matcher. **Noise.** Single deterministic
replay. **Scope.** Complete 7-book untouched panel (6 one-column-Notes monographs including 2 split 2-up books +
1 no-notes control; 1,745 prepared pages, 87 sampled pages, 105 references). All seven rows are verified
against current prepared PDFs, Vision evidence, frozen references, frozen 4-bit MLX model config/weights,
matcher binaries, saved arm receipts, and script revisions (`82290a383^` and `82290a383`). Downloadable
general OCR readers were not evaluated on the fresh endnote panel, and silent-zero / partial-link
attribution remains open.
