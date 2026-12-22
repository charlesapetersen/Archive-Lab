# Bundled Indra Tiny Offline Printed-Latin Baseline (W52.proc-local-indra-tiny-baseline & W46.p26-indra-tiny-parity-and-bench-reg)

Measured 2026-12-21 on Apple M3 Pro (18 GB, macOS 27.2, CPU-only, `HF_HUB_OFFLINE=1` / `sandbox-exec (deny network*)`).
Pinned upstream checkpoint: [`datalab-to/indra-tiny@3ad0f39b22b21028792139f257a80986b51ea51b`](https://huggingface.co/datalab-to/indra-tiny/tree/3ad0f39b22b21028792139f257a80986b51ea51b) (Apache-2.0).
Machine-readable receipt: [`indra-tiny-baseline-20261221.json`](indra-tiny-baseline-20261221.json) (registered in [`ArchiveOCRBench/data/indra-tiny-baseline-20261221.json`](../../ArchiveOCRBench/data/indra-tiny-baseline-20261221.json) and [`settings-routes.json`](settings-routes.json)).

## 1. Shipped Swift Core ML `IndraTinyOCR` (with Accelerate deskew, `gutterCuts`, `tidyLines`)

All 271 pages (Owner 96 + Public `L8`, `L9`, `L4`) were run through the compiled native Swift Core ML engine (`IndraTinyOCR.swift`) under `sandbox-exec -p '(version 1)(allow default)(deny network*)'`.

### Owner 96-page panel by document kind (vs macOS 27.2 Apple Vision)

| Kind | Pages | Shipped Swift NES | Shipped Swift Word F1 | Median | Mean | Apple Vision 27.2 NES | Apple Vision 27.2 Word F1 | Paired Δ NES (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `printed` | 28 | **81.45%** | 83.53% | 0.186 s | 0.186 s | 80.75% | 89.85% | +0.70 pp [−5.70, +7.62] |
| `typewritten` | 50 | **90.24%** | 86.30% | 0.170 s | 0.172 s | 92.31% | 95.42% | −2.07 pp [−6.70, +2.78] |
| `printed + typewritten` | 78 | **87.08%** | 85.31% | 0.173 s | 0.177 s | 88.16% | 93.42% | −1.08 pp [−4.80, +2.74] |
| `mixed` | 2 | 45.89% | 44.61% | 0.118 s | 0.118 s | 70.84% | 71.61% | −24.96 pp [−43.15, −6.76] |
| `handwritten` | 16 | 40.28% | 14.95% | 0.114 s | 0.116 s | 60.66% | 46.37% | −20.38 pp [−28.49, −11.55] |
| **All adjudicated** | **96** | **78.43%** | **72.73%** | **0.149 s** | **0.165 s** | **83.22%** | **85.13%** | **−4.79 pp [−8.61, −0.88]** |

### Public `bench-corpus-frozen` printed-Latin & form holdouts

| Stratum | Pages | With text | Shipped Swift strict NES | Shipped Swift Word F1 | Median | Mean | Comparator / Notes |
|---|---:|---:|---:|---:|---:|---:|---|
| `L8` (early print) | 80 | 80/80 | **75.80%** (76.99% S0; 77.18% mapped) | 38.68% | 0.159 s | 0.168 s | Apple Vision 27.2: 72.8% NES (+3.00 pp strict) |
| `L9` (newspapers, whole page) | 15 | 15/15 | 35.58% | **91.04%** | **1.160 s** | **1.174 s** | 8/15 pages exceed 512-line Core ML order `RangeDim` cap (XY-cut fallback); app uses layout stage first |
| `L4` (handwritten/filled forms) | 80 | 80/80 | 26.16% | 6.04% | 0.150 s | 0.156 s | Expected low (handwritten fields) |

### Blank-page false positives & resource footprint

- **0 / 24** false positives across solid shades (0–255), Gaussian noise (σ=2–35), aged paper gradients, dark scanner borders, ruled notebook paper, grid ledger lines, dust/foxing speckles, fold shadows, faint bleed-through, punch holes, corner shadows, and skewed paper on a dark desk.
- **Combined process peak physical footprint** (`ri_lifetime_max_phys_footprint`, compiled `.mlmodelc`): **473.4 MB (0.46 GB)** — fits comfortably on 8 GB Macs (where MLX 4B–9B models are excluded).

## 2. Swift-vs-ORT parity diagnosis (`W46.p26-indra-tiny-parity-and-bench-reg`)

Pre-fix Swift (`c94f83f51`) trailed upstream `indra-ocr==1.3.1` (ORT 1.32.0 CPU) on Owner `typewritten` (`87.41%`/`80.46%` vs `90.83%`/`86.84%`, `−3.42` NES / `−6.38` WF1) and `L8` (`75.28%` vs `77.03%` S0, `−1.75` NES).

**Root cause:** `c94f83f51` omitted upstream `estimate_skew`/`rotate_page` (deskewing tilts `≥ 0.3°`), `gutter_cuts`, and `tidy_lines`. On 0.7°–1.5° tilted typewritten photographs (`p041` +1.1°, `p060` +1.5°, `p039` +1.2°, `p017` +1.2°, `p097` +0.9°), a horizontal line crop spans 25–47 px vertically and clips adjacent rows. Deskewing those 12 worst typewritten pages alone recovered `+3.01 pp` NES and `+4.73 pp` Word F1 on the 50-page mean (e.g., `p041` `54.24% → 86.39%`, `p060` `72.11% → 97.31%`, `p039` `77.66% → 99.49%`).

| Panel | Pre-fix Swift (`c94f83f51`) | **Shipped Swift (with deskew/gutters/tidy)** | Upstream ORT 1.32.0 | Residual Δ (Swift − ORT) |
|---|---:|---:|---:|---:|
| Owner `all` (96) | 76.41% / 68.95% | **78.43% / 72.73%** | 78.82% / 72.75% | −0.39 / −0.02 pp |
| Owner `printed` (28) | 82.70% / 82.80% | **81.45% / 83.53%** | 82.16% / 83.15% | −0.71 / +0.38 pp |
| Owner `typewritten` (50) | 87.41% / 80.46% | **90.24% / 86.30%** | 90.83% / 86.84% | −0.59 / −0.54 pp |
| Owner `mixed` (2) | 35.30% / 36.76% | **45.89% / 44.61%** | 44.04% / 43.60% | +1.85 / +1.01 pp |
| Owner `handwritten` (16) | 36.16% / 12.80% | **40.28% / 14.95%** | 39.80% / 14.20% | +0.48 / +0.75 pp |
| Public `L8` (S0 / strict) | 75.28% / 74.17% | **76.99% / 75.80%** | 77.03% / — | −0.04 pp (S0) |
| Public `L9` (15) | 30.92% / 87.93% | **35.58% / 91.04%** | 48.15% / 91.28% | −12.57 NES / −0.24 WF1 (512-line cap) |
| Public `L4` (80) | 27.55% / 6.39% | **26.16% / 6.04%** | 26.61% / 6.14% | −0.45 / −0.10 pp |

## 3. Native Core ML conversion and ONNX Runtime parity

Converted via [`ArchiveProcessor/scripts/segbench/indra_tiny_coreml.py`](../scripts/segbench/indra_tiny_coreml.py) with FP16-preserving `DequantizeLinear` and dynamic `RangeDim` shapes (macOS 14+ `mlprogram`, `CPU_ONLY`):

| Graph | Compiled `.mlmodelc` size | ONNX Runtime CPU parity |
|---|---:|---|
| `IndraTinyDet.mlmodelc` | 468 KB | `max_abs_diff = 5.72e-5` (512×384, 1024×768, 768×1024) |
| `IndraTinyRec.mlmodelc` | 1.1 MB | `ids_eq=True`, `len_eq=True`, `max_logits_diff = 1.76e-5` |
| `IndraTinyOrder.mlmodelc` | 1.0 MB | `max_abs_diff = 1.43e-5` (`a`, `cls`, `same`; `RangeDim` upper bound 512 lines) |
| `IndraTinyOrientation.mlmodelc` | 424 KB | Shipped in `W50.beta2-proc-r5-rotation-tiebreaker` |
| `IndraTinyVocab.json` | 12 KB | 1,697 chars, exact `meta.json` hash |
| **Total bundled** | **3.0 MB** | **Zero third-party runtime, zero dylibs, zero network** |

## 4. Integration decision

- Shipped as an explicit built-in offline reader choice (**Indra Tiny — printed Latin (built-in)**, `ReaderChoice.indraTiny`, `IndraTinyClient.modelID = "indra-tiny"`) in Settings › Processing › Reader and Scanned PDFs Setup, routed through `PageReaders`.
- Apple Vision remains the fresh-install default (Vision leads overall `83.22%` vs `78.43%` NES and strongly on handwritten `60.66%` vs `40.28%` and mixed `70.84%` vs `45.89%`), while Indra Tiny is immediately selectable with zero downloads on any macOS 14+ Mac (including 8 GB Macs) for printed/early-print Latin collections (`L8` `75.80%` strict vs Vision `72.8%`).

## Measurement card

- **Truth:** Owner 96 adjudicated ground truth (`ocr-truth/truth`, human-adjudicated from dual-family drafts; neither Indra Tiny nor Apple Vision drafted the truth) and frozen public `bench-corpus-frozen` strata `L8` (early print, 80 pp, strict preserves `ſ`/ligatures), `L9` (NewsBench newspapers, 15 pp), and `L4` (handwritten/filled forms, 80 pp).
- **Selection:** Complete frozen Owner 96 panel (all 96 adjudicated pages: 28 printed, 50 typewritten, 2 mixed, 16 handwritten; excludes the 3 agreement pages `p086`, `p094`, `p096`) and complete frozen `L8`, `L9`, `L4` strata. Owner 96 was originally drawn through a 20-word Apple Vision filter (`ocr-truth.md`), which slightly favors Vision on very sparse pages.
- **Comparison:** Identical frozen images (`ocr-panel-local/images/*-original.jpg` and `bench-corpus/pages/`), identical `ocr_panel_score.py` scorer, CPU-only Apple M3 Pro (macOS 27.2), `sandbox-exec (deny network*)`. Quarter-turn orientation is omitted in `IndraTinyOCR` (`turn=False`) because ArchiveProcessor runs `RotationDetector` upstream.
- **Noise:** Deterministic CPU inference (zero sampling variance). Paired bootstrap 95% CIs (4,000 resamples) vs Apple Vision 27.2 on Owner 96: overall `−4.79 pp [−8.61, −0.88]` (Vision ahead), `printed` `+0.70 pp [−5.70, +7.62]` (tie), `typewritten` `−2.07 pp [−6.70, +2.78]` (tie), `printed+typewritten` `−1.08 pp [−4.80, +2.74]` (tie), `handwritten` `−20.38 pp [−28.49, −11.55]` (Vision ahead). Word F1 favors Vision across all Owner kinds (`−6.33` to `−31.42 pp`).
- **Scope:** Covers printed/typewritten Latin, early print (`L8`), whole-page newspapers (`L9`), forms (`L4`), and Owner handwritten/mixed pages. Does **not** measure non-Latin scripts (`N1`–`N6`, unsupported by `indra-tiny`), `L1`–`L3`/`L5`–`L7` (handwriting/chancery, out of scope for a printed-Latin model), or `L9` newspapers routed through the app's layout stage (which splits columns into `<512`-line regions and avoids the Core ML order `RangeDim` cap). Timing `0.15–0.19 s/p` applies to typical archival pages; dense multi-column newspapers take `~1.16 s/p`.
