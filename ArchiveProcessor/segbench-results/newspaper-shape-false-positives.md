# The newspaper plan on pages the shape rule wrongly calls newspapers (W46.p24-newspaper-shape-false-positives)

Measurement review pass 24 (P24-2): since `W52.newspaper-clipping-column-gate` (cec7a723a) a printed page with 60–199 lines whose widest lines reach 0.15 to under 0.31 of the page is called a newspaper, and `page-kinds.json` (W49.proc-s297-verify) pins 17 of 104 ordinary pages, 5 of 11 clippings and 5 of 31 owner printed pages that way. A page called a newspaper (at the region floor) is read in regions: PP-DocLayoutV3 finds them and the reader reads each crop (`NewspaperPageReader`); any other printed page is read whole. These 27 pages were read both ways with the same Apple Vision request (`VisionClient`'s defaults), the regions being the exact images the app's own plan hands a reader (`newspaper_shape_reads.sh`).

## What the newspaper plan does to them

- **3 of the 27 are read whole anyway**: p003, p083, f17, photographed owner pages whose plan cannot be prepared (no page outline found: `NewspaperPagePlan.Failure.geometry`), so the app falls back to the whole-page read. Their reading does not change.
- **24 are read in regions** (17 other, 5 clippings, 2 owner printed), 18.0 Vision requests a page at the median.

| Pages | n | Text similarity, median (range) | Words in common, median | Lines both reads hold | Of those, out of the other's order | Hyphen joins kept, whole → regions |
|---|---:|---:|---:|---:|---:|---:|
| other | 17 | 88.4 (9.5–99.3) | 99.0 | 2102 | 204 | 256/382 → 284/401 |
| clippings | 5 | 74.8 (62.7–81.6) | 95.1 | 482 | 57 | 54/87 → 58/99 |
| printed | 2 | 97.8 (96.4–99.3) | 97.0 | 204 | 0 | 36/58 → 39/68 |
| all | 24 | 87.3 (9.5–99.3) | 98.6 | 2788 | 261 | 346/527 → 381/568 |

Text similarity is 1 − the edit distance between the two reads over the longer one (spacing collapsed); "words in common" is the order-free word F1 between them, so the gap between the two is reading order. A hyphen join is a line ending in a word broken by a hyphen whose next line completes a dictionary word: a read that jumps between columns breaks them.

**Recognition is the same; the order differs, and the regions' order is the column order.** Word F1 between the reads is 91.6–99.8 on every page but one, while text similarity falls to 35–77 on the pages whose whole-page read Vision orders across the columns (xm05, xm19, s42, s41, xm09, xn09, s17, s11). On the three pages looked at against their images (xm19, xm05, s65), the whole read interleaves the two columns line by line and the region read follows each column down. The region read keeps more hyphen joins in total and loses one or more only on s41 and s42 (clippings). One page differs in recognition, in the regions' favour: on **s65** Vision's whole-page read returned 296 characters of a clean two-column page, and the region read about 3,100.

## Against truth

| Page | Character error, whole | Character error, regions | Word F1, whole | Word F1, regions | Truth lines out of order, whole / regions |
|---|---:|---:|---:|---:|---:|
| p072 | 1.4% | 2.9% | 99.2 | 96.6 | 0 / 0 |
| p084 | 0.8% | 0.8% | 97.8 | 97.5 | 0 / 0 |

Only 2 of the region-read pages have truth text (the owner's OCR truth set; p003 and p083 have it too but are read whole). The region read is +0.75 points of character error at the median, none worse by 2 points or more: p072 loses 1.5 points (misreadings inside its crops, which are cut from the perspective-corrected photograph, not words lost at crop edges; its word F1 down 2.6), p084 ties. Neither has a line out of the truth's order. Read as character error over the truth pages, the item's bar (a fix item if the banded read is 2 points or more worse on these pages) is not met, so no fix is filed; on one page and one metric (p072's word F1) the gap passes 2, which is a single photographed page.

## Time

Whole page: median 0.29 s of Vision (the first page, s10, 16.2 s, carries Vision's first load). Regions: median 0.69 s of Vision over the crops, plus 3.23 s at the median to prepare the plan (the detector), so about 3.8 s a page against 0.29 s: the plan's cost on these pages is time, about 4 s a page, on an M3 Pro 18 GB beside other sessions.

## Non-Vision reader (`LightOnOCR-3-4B-MLX` 8-bit, `W46.p25-newspaper-false-pos-and-box-4turn`)

Pass 25 (P25-8) noted that `NewspaperPageReader.wholePageReaderIDs` only bypasses the detector for `qwen/qwen3.6-27b`, so every other local MLX, CLI, and paid-API reader issues a median of `18` (`11–31`) crop requests per false-call page (`453` crops total across the 24 region-read pages). `scripts/segbench/newspaper_shape_reads_local.py` ran the app's shipped local MLX reader (`prithivMLmods/LightOnOCR-3-4B-MLX/8bit`, `mlx-vlm`, M3 Pro 18 GB, `$0`) on the same 24 frozen whole pages and exact PP-DocLayoutV3 region crops from `W46.p24-newspaper-shape-false-positives`:

| Pages | n | Requests, median (range) | Whole → regions + detect, median | Time ratio (with detect), median (range) | Prompt token ratio, median (range) | Total token ratio, median (range) | Similarity / Word F1, median | Char delta, median (range) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| other | 17 | 17 (11–22) | 49.2 s → 64.1 s | 1.23× (1.04–1.42×) | 1.10× (0.71–1.50×) | 1.12× (0.82–1.42×) | 87.7 / 94.1 | +1.3% (−0.2% to +18.5%) |
| clippings | 5 | 26 (19–31) | 51.9 s → 73.9 s | 1.35× (1.19–2.03×) | 2.24× (1.42–4.39×) | 1.86× (1.35–2.50×) | 69.5 / 90.3 | +13.1% (−9.2% to +78.8%) |
| printed | 2 | 22 (22–22) | 49.1 s → 64.0 s | 1.32× (1.26–1.39×) | 1.38× (1.16–1.60×) | 1.31× (1.19–1.44×) | 96.9 / 93.8 | +1.8% (−0.1% to +3.6%) |
| **all** | **24** | **18.0 (11–31)** | **50.2 s → 64.9 s** | **1.25× (1.04–2.03×)** | **1.17× (0.71–4.39×)** | **1.17× (0.82–2.50×)** | **85.7 / 93.0** | **+1.4% (−9.2% to +78.8%)** |

* **Token and latency cost on local MLX is ~1.2×, not 18×.** Because each region crop is smaller than the full page, the sum of prompt tokens across all 18 crops is `1.17×` the whole-page prompt (median `2,079` vs `1,802.5` prompt tokens; total tokens `1.17×`). Read-only wall time rises from `50.15 s` to `61.82 s` (`1.17×`), or `64.89 s` (`1.25×`, `+14.7 s/p` median) including PP-DocLayoutV3 prepare time (`3.23 s` median).
* **Truth pages and edge cases.** On the 2 owner truth pages, regions **improved** Word F1 on both: `p072` CER `2.1% → 3.0%` (`+0.9 pp`), WF1 `92.7 → 97.5` (`+4.8 pp`); `p084` CER `2.3% → 0.3%` (`−2.0 pp`), WF1 `95.5 → 99.1` (`+3.6 pp`), both `0 / 0` truth lines out of order. On clipping `s42`, whole-page LightOnOCR stopped early (`2,583` chars) while regions recovered `4,619` chars (`+78.8%`, `2.03×` time). Across all `453` crops, `1` crop (`0.22%`, `xn12/region-4.png`, `166 × 54 px`) triggered the period-1 repetition loop detector (`576` completion tokens, `21.2 s`, `0` chars), contributing to `xn12`'s `−7.5%` character delta (word F1 `95.5` vs whole); `0/453` hit `max_tokens`.
* **Per-request routes vs token-scaled routes.** On local MLX and token-priced APIs, the measured overhead is `1.17×` tokens / `1.25×` wall time. On per-request or high-per-turn-overhead routes (subscription CLIs such as `agy`/`claude`/`codex`, or fixed-per-image API pricing), `18` (`11–31`) separate requests per false-call page remains a direct request-count multiplier (not separately run here).
* **Decision.** No change to the shape rule or `NewspaperPageReader.wholePageReaderIDs` here: local MLX region-reading improved truth WF1 and recovered missed text on `s42` at `+14.7 s/p` (`1.25×`), and bypassing the detector for other readers without a measured tie on true newspaper pages (`L9`) is barred by owner call 5.

## Bounds for the human re-fit (`W46.newspaper-recheck-human`)

The 22 false calls in the newspaper set have 63–197 lines and widest lines 0.222–0.309 (page-kinds' cache, the run behind the pin); the owner's five 99–181 lines and 0.257–0.287. The 32 whole newspaper pages need the rule; the shape edge that admits these pages is the 60–199-line, 0.15–0.31 addition alone. On this evidence the cost of a false call is: (a) for Vision, about `4 s/p` and a column-ordered reading rather than a worse one (though clipping `xn12` dropped to `0.83` coverage and lost `6.1%` of characters, and `p072`'s CER rose `1.4% → 2.9%`); (b) for local MLX (`LightOnOCR-3-4B-MLX`), `1.25×` wall time (`+14.7 s/p`) and `1.17×` tokens with improved truth WF1 (`+3.6` to `+4.8` pp) and `1/453` loop crop (`xn12/region-4.png`, `−7.5%` chars); (c) for per-request CLI/API readers other than `qwen/qwen3.6-27b`, `18` (`11–31`) separate crop requests per false-call page. A re-fit that drops them trades that for the clippings the addition was made to catch.

## Measurement card

- **Truth.** Character truth only for p072 and p084: the owner's OCR truth set (`ocr-truth/truth`, adjudicated, not drafted by either read compared here). The column-order judgement on xm19, xm05 and s65 is a session's look at the page images, not truth; the hyphen-join count is a proxy that needs none.
- **Selection.** Every page page-kinds' cache (the run behind the regenerated pin, 2026-12-16) calls a newspaper whose truth is not a whole newspaper page: chosen by the call under study, not by either read.
- **Comparison.** Apple Vision arm: one Vision request (accurate, language correction, en-US, no confidence floor) on the same image both ways; the region images are those the Debug Processor's `NewspaperPagePlan.prepare` makes (`NEWSPAPER_PLAN_DUMP`), joined as `NewspaperPageReader.combine` joins them. LightOnOCR arm (`W46.p25-newspaper-false-pos-and-box-4turn`): `prithivMLmods/LightOnOCR-3-4B-MLX/8bit` (`temperature=0.0`, `max_tokens=4096`, `MAX_SIDE=2048`, period-`1..256` loop guard) on the exact same frozen whole pages and region crops (`newspaper_shape_reads_local.py`). PDF pages rendered as `PDFToImageConverter.renderPageImage` does (PNG here). The detector ran the lab's PP-DocLayoutV3 MLX weights (tensors equal to the app's pin) under the lab venv's mlx_vlm, because the shared runtime is not on this Mac; an mlx_vlm version difference could move region boxes slightly.
- **Noise.** Vision is deterministic on one Mac and OS; LightOnOCR ran one greedy (`temperature=0.0`) pass per page on an M3 Pro 18 GB under normal background load. With two truth pages there is no interval, and `p072`/`p084` are single-page figures.
- **Scope.** Apple Vision and local `LightOnOCR-3-4B-MLX` only; subscription CLIs (`agy`/`claude`/`codex`) and paid APIs were not run here, so their per-request latency/quota multiplier is reported only as the measured request count (`18` median, `11–31`). Whether these pages should be called newspapers is `W46.newspaper-recheck-human`'s question. The three photographed owner pages fall back because no page outline was found; that is the app's behaviour, not settled here as right.

Data: `newspaper-shape-false-positives.json` (Vision per page; its `tolerance` lists are the pin's named tolerance, read by `page_kinds.py pin`) and `newspaper-shape-false-positives-lightonocr.json` (LightOnOCR-3-4B-MLX per page). Page ids and aggregates only: the repo is public.
