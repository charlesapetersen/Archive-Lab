# Item fields against worker peak for smaller on-Mac image requests, 17–18 December 2026

`W52.proc-mac-item-fields-peak-tradeoff`, the follow-up to [processor-interactive-memory.md](processor-interactive-memory.md),
which found that no setting leaving the request unchanged lowers the tagging worker's ten-page peak of 10.2–10.6 GB.
Fewer tokens per request is what lowers it, through a smaller long edge or fewer pages. This report measures what each
of those costs in item-field accuracy. Qwen3-VL 8B 4-bit on the 18 GB M3 Pro, $0, every run through the heavy lock.

## What was compared

Three requests, each with the same model, prompt, temperature 0, thinking off and 1,024-token cap
(`scripts/segbench/item_fields_peak.py`):

- **Shipped:** the app's request (`ItemFieldExtractor.macImageLongSide` 1280 px, the first 8 and last 2 pages), using
  `item_fields_mac.py`'s existing `image` readings of the 299 item-field documents.
- **1024 px:** the same pages at a 1024 px long edge. All 299 documents read again.
- **6 pages:** 1280 px, the first 4 and last 2 pages. Images and Vision text are cut together, as the app cuts them, and
  the prompt's opening says so. Only the 12 documents over six pages change (five of 7 pages, three of 8, two of 10, one
  of 11, one of 32). The other 287 keep the shipped reading.

The bench cache's upload copies had been cleared, so they were remade read-only from the corpus originals with the same
code and recorded turns. A rerun of the shipped request on 12 remade documents gave back the stored replies byte for
byte (12 of 12), so the stored readings are a fair baseline.

## Accuracy

Precision and recall at the loose level (ed2) on the drafted truth over the 292 scoreable documents. Owner-checked pairs
are in brackets. Each field is scored on its own kinds of document (`item_fields.SCOPE`).

| Field | Shipped right / filled, recall | 1024 px | 6 pages |
|---|---|---|---|
| kind | 252/292 0.86 [58/76] | 251/292 0.86 [58/76] | 252/292 0.86 [58/76] |
| title | 115/148, 0.76 [115/137] | 120/153, 0.79 [120/141] | 116/148, 0.76 [116/137] |
| byline | 72/79, 0.84 [38/42] | 72/81, 0.84 [37/42] | 72/79, 0.84 [38/42] |
| publication | 81/121, 0.87 [57/70] | **73/120, 0.79 [51/68]** | 81/121, 0.87 [57/70] |
| publication date | 21/34, 0.23 [9/17] | 18/30, 0.20 [7/14] | 21/34, 0.23 [9/17] |
| recipient place | 52/78, 0.85 [39/48] | 51/79, 0.84 [38/49] | 52/78, 0.85 [39/48] |

The same documents paired: how many were right in one request only, then an exact two-sided sign test. "Right" means
the value matches at ed2, or both the reading and the truth are empty.

| Field | 1024 px: right only shipped / only 1024 (p) drafted | owner-checked | 6 pages: drafted | owner-checked |
|---|---|---|---|---|
| kind | 8 / 7 (1.0) | 3 / 3 (1.0) | 0 / 0 | 0 / 0 |
| title | 5 / 9 (0.42) | 4 / 9 (0.27) | 0 / 1 | 0 / 1 |
| byline | 5 / 4 (1.0) | 3 / 2 (1.0) | 0 / 0 | 0 / 0 |
| publication | **16 / 4 (0.012)** | **8 / 1 (0.039)** | 0 / 0 | 0 / 0 |
| publication date | 7 / 6 (1.0) | 3 / 1 (0.63) | 0 / 0 | 0 / 0 |
| recipient place | 6 / 2 (0.29) | 4 / 0 (0.13) | 0 / 0 | 0 / 0 |

- **1024 px loses the publication (not filled on Mac) and ties on the two filled fields (`kind`, `byline`).** On
  `publication`, 16 documents are right only in the shipped request against 4 for 1024 px (8 against 1 owner-checked);
  of the 16, 1024 px names a publication where the truth has none on 7 (6 in the base part), gives a different name on 5
  (3 clippings) and drops the publication on 4. However, `ItemFieldPolicy.macFields` fills only `kind` and `byline`
  from `Qwen3-VL 8B` — never `publication` (Pass 25, P25-6). On those two filled fields, `1024 px` ties `1280 px`
  (`kind` 251/292 vs 252/292, owner 58/76 vs 58/76, paired 8/7 and 3/3, both `p = 1.0`; `byline` ungated 72/81 vs
  72/79, owner 37/42 vs 38/42, paired 5/4 and 3/2, both `p = 1.0`; `macFields`-gated `byline` 69/78 precision 0.885 /
  recall 0.802 vs 68/75 precision 0.907 / recall 0.791, owner 36/41 vs 37/41). Title leans to 1024 px (9 against 5) and
  recipient place leans to shipped (6 against 2); neither is filled on Mac and neither is significant.
- **6 pages changes nothing measured on `Qwen3-VL 8B` or `Qwen3.5-4B`.** On the 12 documents it touches, every `8B`
  field but one title gives the same verdict (`kind` and `byline` 0/0 discordant; `macFields`-gated `byline` identical
  to shipped). On `Qwen3.5-4B` text-only (`pages6_4b`, measured 2026-12-19 under `W46.p25-mac-item-fields-resolution-and-cap`),
  `publication_date` is **12/12 identical** to the `8 + 2` text baseline (both raw and `macFields`-gated; full-set
  `publication_date` unchanged at `60/70`, precision `0.857`, recall `0.652` drafted and `27/31`, precision `0.871`,
  recall `0.574` owner-checked, `0/0` discordant), and `kind` is `11/12` identical (the single change, `7756cadc985238d8`,
  moves from `magazine article` to truth `newspaper article`, keeping `publication_date` `1975-04-20` gated-in). The
  fields are read from a document's first pages, which both caps keep. Twelve documents cannot show a small loss,
  though: it is not proof that none exists.

## Memory and time

`worker_peak.py` (the app's own `LocalModelWorker.py`, mlx-vlm 0.7.4, model revision `defcdea7`) with one request of
synthetic pages at the given long edge. The worker's `ri_lifetime_max_phys_footprint` in decimal MB, two fresh workers
each. The weights alone load at 6,077 MB.
`LocalModelSupervisor.memoryCeilingGB` is 10.0 GiB (10,737 MB).

| Request | Peak MB, run 1 / run 2 (GiB) | Below shipped | Request s |
|---|---:|---:|---:|
| 10 pages, 1280 px (shipped cap) | 10,596 / 10,596 (9.87) | | 83.0 / 82.5 |
| 10 pages, 1024 px | 9,651 / 9,637 (8.98) | 0.95 GB | 57.3 / 58.0 |
| 6 pages, 1280 px | 9,363 / 9,371 (8.73) | 1.23 GB | 51.5 / 51.9 |
| 6 pages, 1024 px | 8,622 / 8,638 (8.03–8.04) | 1.96 GB | 37.8 / 52.3 (run 2 under swap) |

The runs repeat within 15 MB. The shipped ten-page request is 141 MB under the worker's ceiling. Either smaller request
leaves about 1.1–1.4 GB of room. The 6-page cap lowers the peak only for documents of seven pages or more. A document
of six pages or fewer peaks where it does today, at most the 6-page row. The 1024 px edge lowers every document's peak.

On the bench itself (MLX's own peak in-process, so lower than the worker's footprint): the largest request reached
9.01 GiB shipped, 8.18 GiB at 1024 px and 8.13 GiB at 6 pages. Median prompt 3,244 tokens shipped against 2,499
at 1024 px. On the 12 long documents it was 12,832 shipped against 9,746 at 6 pages (largest 17,080 against 12,192).
Median request 15.5 s shipped against 12.8 s at 1024 px, and 62.3 s against 50.2 s on the 12 long documents.

## What this means for the default

- **6 pages (`1280 px`, current shipped):** brings the worst case down by 1.23 GB, to 9.37 GB (`9,366 MB` in-app), and
  cuts the longest requests from 83 s to 52 s. On the 12 documents over six pages, it changed no `Qwen3-VL 8B` field
  verdict and no `Qwen3.5-4B` `publication_date` reading (12/12 identical). Its cost is reading only the first 4 and
  last 2 pages of a long document (12 documents cannot rule out a small loss on long reports or bound volumes).
- **1024 px (reconciled on filled fields, Pass 25 P25-6):** lowers peak and latency on every document (median 12.8 s vs
  15.5 s, −17%). At 10 pages it peaks at 9.64–9.65 GB (`8.98 GiB`, −0.95 GB); combined with the 6-page cap (`6 pages,
  1024 px`) it peaks at **8.62–8.64 GB (`8.03–8.04 GiB`, −1.96 GB)** and 37.8 s in a quiet run. Its only significant
  accuracy loss (`publication`, `p = 0.012` drafted, `p = 0.039` owner-checked) is on a field `ItemFieldPolicy.macFields`
  never fills; on the two fields `8B` actually fills (`kind` and `byline`), `1024 px` ties `1280 px` at `p = 1.0`. The
  earlier "not recommended" verdict therefore overstated the live-app cost; keeping `1280 px` only preserves accuracy on
  unshipped `publication` (and +2 precision on `byline`, `72/79` vs `72/81`, within noise).
- Neither is needed to stay under the ceiling today (the shipped peak is 141 MB under it). What a smaller request
  buys is room: less swap on 18 GB, and no need to close other apps on 16 GB.

A cap that reads fewer pages of a document is the owner's call (owner rule 2026-11-18), so the 6-page cap was asked
in the Daemon Report with these figures (`W52.proc-mac-item-fields-peak-tradeoff`). **The owner adopted it on
2026-12-18 (Option 1), for the on-Mac call only** (`W52.proc-mac-item-fields-six-page-cap`): `ItemFieldExtractor.macHeadPages`
is 4, and the gateway call and the Cost Estimate keep 8 + 2. `ItemFieldExtractor.macCost` was updated on 2026-12-19 to
report `9.4 GB peak` (the measured `9,366–9,371 MB` worker peak, replacing the stale `9.0 GB` in-process MLX figure),
and the reconciled 3-way choice (`1280 px 4+2` vs `1024 px 4+2` vs `1024 px 8+2`) was surfaced in the Daemon Report
(`W46.p25-mac-item-fields-resolution-and-cap`).

**In the app (18 December 2026):** the app's own `ItemFieldExtractor.extract(via: .mac)`, in a fresh worker from a
fresh managed install (`test-local-models.sh` with `LOCALMODELS_SCRATCH_ITEM_DOC`), on a real ten-page document
(`09cc41a1a21865a7`: its upright pages at 1,600 px and their Vision text, remade read-only from the corpus), sent the
first 4 and last 2 pages. The worker peaked at 9,366 MB (8.72 GiB), within 5 MB of the synthetic 6-page row above.
The call took 63 s, including the model load, and the reply was answered. One run.

## How to repeat

```bash
V=~/.local/share/visionocr-ocrlab/venv/bin/python
python3 ops/autonomous/heavy-run.py run -- $V ArchiveProcessor/scripts/segbench/item_fields_peak.py pages   # if the cache was cleared
python3 ops/autonomous/heavy-run.py run -- $V ArchiveProcessor/scripts/segbench/item_fields_peak.py run --arm side1024
python3 ops/autonomous/heavy-run.py run -- $V ArchiveProcessor/scripts/segbench/item_fields_peak.py run --arm pages6
python3 ops/autonomous/heavy-run.py run -- $V ArchiveProcessor/scripts/segbench/item_fields_peak.py run --arm pages6_4b
python3 ArchiveProcessor/scripts/segbench/item_fields_peak.py score
PY="$HOME/Library/Application Support/ArchiveProcessor/Local Models/v1/env/bin/python"
python3 ops/autonomous/heavy-run.py run -- "$PY" ArchiveProcessor/scripts/segbench/worker_peak.py --pages 10 [--side 1024]
python3 ops/autonomous/heavy-run.py run -- "$PY" ArchiveProcessor/scripts/segbench/worker_peak.py --pages 6 6 --side 1024
```

## Measurement card

- **Truth:** the item-field truth from `W47.item-fields-retruth`. It was drafted by Gemini 3.7 and GPT 5.6 Luna and
  adjudicated, with the owner's four sheets folded in (`item_fields_score.load`/`fold`). Its error from the random
  controls is in [item-fields-score.md](item-fields-score.md) (upper bound 0.27). Owner-checked pairs are reported
  beside the drafted truth. No drafter is from the Qwen family. The comparison is paired, so an error in the truth
  shared by both requests cancels out.
- **Selection:** the 299 documents of `W47.item-fields-retruth`, chosen before any of these requests ran. The 6-page
  arm's 12 documents are all those over six pages, chosen by page count alone.
- **Comparison:** same model and revision, prompt, settings and Vision text. Only the long edge or the page cap
  differs. The baseline was reproduced byte for byte on 12 documents.
- **Noise:** generation is deterministic at temperature 0 (the 12-document rerun repeated exactly), so the spread
  between requests comes from the input alone. Exact sign tests on the discordant documents. Only publication at
  1024 px is outside chance (p 0.012 drafted, 0.039 owner-checked). Worker peaks: two runs per request. Earlier runs put
  the rerun spread at about ±0.4 GB.
- **Scope:** `Qwen3-VL 8B` (`side1024`, `pages6`, worker peak) and `Qwen3.5-4B` (`pages6_4b`, text-only), on the 299
  documents' mix (157 of 299 one page, 12 over six pages). `6 pages, 1024 px` worker peak is measured on synthetic
  pages; `1024 px` accuracy on the 12 long docs under `4 + 2` was not separately re-run (287 of 299 documents are ≤ 6
  pages and identical to `side1024`). Documents over six pages make up only 4% of the set, so the 6-page cap's cost on
  a box of long reports is not measured. The synthetic worker-peak pages match the request's token count, not a real
  document's reply length. This is not an OCR or segmentation result, so ArchiveOCRBench is unchanged. The 895-page
  public set has no item-field truth, so only the owner's documents apply.
