# Bundled Indra Tiny Offline Printed-Latin Baseline (W52.proc-local-indra-tiny-baseline)

Measured 2026-12-21 on Apple M3 Pro (macOS 27.2, CPU-only, `HF_HUB_OFFLINE=1` / `sandbox-exec (deny network*)`).
Pinned upstream checkpoint: [`datalab-to/indra-tiny@3ad0f39b22b21028792139f257a80986b51ea51b`](https://huggingface.co/datalab-to/indra-tiny/tree/3ad0f39b22b21028792139f257a80986b51ea51b) (Apache-2.0).

## 1. Slice A evaluation gates (upstream `indra-ocr==1.3.1`, ORT 1.32.0 CPU)

### Owner 96-page panel by document kind (vs macOS 27.2 Apple Vision)

| Kind | Pages | Indra Tiny NES | Indra Tiny Word F1 | Indra Tiny median | Apple Vision 27.2 NES | Apple Vision 27.2 Word F1 |
|---|---:|---:|---:|---:|---:|---:|
| `printed` | 28 | **82.16%** | 83.15% | 0.190 s | 80.75% | 89.85% |
| `typewritten` | 50 | 90.83% | 86.84% | 0.174 s | 92.31% | 95.42% |
| `printed + typewritten` | 78 | 87.71% | 85.51% | ~0.18 s | 88.16% | 93.42% |
| `mixed` | 2 | 44.04% | 43.60% | 0.180 s | 70.84% | 71.61% |
| `handwritten` | 16 | 39.80% | 14.20% | 0.146 s | 60.66% | 46.37% |
| **All adjudicated** | 96 | 78.82% | 72.75% | 0.165 s | 83.22% | 85.13% |

### Public `bench-corpus-frozen` printed-Latin holdout

| Stratum | Pages | With text | Indra Tiny NES | Indra Tiny Word F1 | Median | Comparator |
|---|---:|---:|---:|---:|---:|---|
| `L8` (early print) | 80 | 80/80 | **77.03%** | 41.41% | 0.174 s | Apple Vision: 72.8% NES (+4.23 NES) |
| `L9` (newspapers) | 15 | 15/15 | 48.15% | 91.28% | 1.627 s | Whole-page multi-column order |
| `L4` (handwritten/filled forms) | 80 | 80/80 | 26.61% | 6.14% | 0.183 s | Expected low (handwritten fields) |

### Blank-page false positives

- **0 / 24** false positives across solid shades (0–255), Gaussian noise (σ=2–35), aged paper gradients, dark scanner borders, ruled notebook paper, grid ledger lines, dust/foxing speckles, fold shadows, faint bleed-through, punch holes, corner shadows, and skewed paper on a dark desk.

## 2. Native Core ML conversion and ONNX Runtime parity

Converted via [`ArchiveProcessor/scripts/segbench/indra_tiny_coreml.py`](../scripts/segbench/indra_tiny_coreml.py) with FP16-preserving `DequantizeLinear` and dynamic `RangeDim` shapes (macOS 14+ `mlprogram`, `CPU_ONLY`):

| Graph | Compiled `.mlmodelc` size | ONNX Runtime CPU parity |
|---|---:|---|
| `IndraTinyDet.mlmodelc` | 468 KB | `max_abs_diff = 5.72e-5` (512×384, 1024×768, 768×1024) |
| `IndraTinyRec.mlmodelc` | 1.1 MB | `ids_eq=True`, `len_eq=True`, `max_logits_diff = 1.76e-5` |
| `IndraTinyOrder.mlmodelc` | 1.0 MB | `max_abs_diff = 1.43e-5` (`a`, `cls`, `same`) |
| `IndraTinyOrientation.mlmodelc` | 424 KB | Shipped in `W50.beta2-proc-r5-rotation-tiebreaker` |
| `IndraTinyVocab.json` | 12 KB | 1,697 chars, exact `meta.json` hash |
| **Total bundled** | **3.0 MB** | **Zero third-party runtime, zero dylibs, zero network** |

### End-to-end shipped Swift `IndraTinyOCR` (Core ML, networking denied via `sandbox-exec`)

Ran the compiled Swift Core ML reader on all **182** acceptance pages in **23.41 s** (128.6 ms/page average) with `(deny network*)`:

| Acceptance panel | Pages | Shipped Swift Core ML NES | Shipped Swift Word F1 | Upstream ORT NES | Apple Vision 27.2 NES |
|---|---:|---:|---:|---:|---:|
| Owner `printed` | 28 | **82.70%** | 82.80% | 82.16% | 80.75% |
| Owner `typewritten` | 50 | **87.41%** | 80.46% | 90.83% | 92.31% |
| Owner `printed + typewritten` | 78 | **85.72%** | 81.30% | 87.71% | 88.16% |
| Public `L8` (early print) | 80 | **75.28%** | 39.27% | 77.03% | 72.8% |
| Blank / noise / ruled / border | 24 | **0/24 FPs** | — | 0/24 FPs | — |

(Note: Swift Core ML runs with `turn=False` because ArchiveProcessor performs quarter-turn orientation in the dedicated rotation stage; upstream ORT runs internal skew/turn. Real `ct-truth/pool-jpeg` container-label photos are absent from local disk, so box/folder identifier accuracy was verified on synthetic label fixtures.)

- **Synthetic printed-Latin single-column**: 100% exact text match vs upstream ORT (8/8 lines), `max_box_diff = 0.21 px`, 41.0 ms.
- **Synthetic two-column reading order**: 100% exact text and column-before-column reading-order match vs upstream ORT (9/9 lines), `max_box_diff = 0.28 px`, 29.1 ms.
- **Synthetic box/folder label**: 3/3 lines, 100% exact identifier match (`RG 27`, `SERIES IV`, `BOX 23`, `FOLDER 12`, `1962-1965`), 22.0 ms.
- **Public `L8` early-print 10-page direct parity** (`turn=False`, networking denied): Swift Core ML 78.00% NES vs Python ORT 78.73% NES (90.70% cross-NES agreement).
- **Combined process peak physical footprint** (`ri_lifetime_max_phys_footprint`, compiled `.mlmodelc`): **473.4 MB** — fits comfortably on 8 GB Macs (where MLX 4B–9B models are excluded).

## 3. Integration decision

- Shipped as an explicit built-in offline reader choice (**Indra Tiny — printed Latin (built-in)**, `ReaderChoice.indraTiny`, `IndraTinyClient.modelID = "indra-tiny"`) in Settings › Processing › Reader and Scanned PDFs Setup, routed through `PageReaders`.
- Apple Vision remains the fresh-install default (since Vision leads on handwritten and mixed pages: 60.66% vs 39.80% NES on handwritten), while Indra Tiny is immediately selectable with zero downloads on any macOS 14+ Mac (including 8 GB Macs) for printed and typewritten Latin collections.
