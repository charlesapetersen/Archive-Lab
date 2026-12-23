# W52.colab-jan15-p2-surplus — 2C-2 Quarantined Segmentation Teacher Cache

**Date:** 2026-12-23
**Status:** COMPLETE (`3,600 / 3,600` requests returned; `3,594 ok` = `99.83%`, `6` `ParseError` = `0.17%`)
**Pack:** `seg-2c2-teacher-20261217` (`NON_HOLDOUT_TRAIN_ONLY_VERIFIED`)
**Purpose:** Offline teacher distillation (`Qwen/Qwen3.6-27B-FP8`, `c1` + `c3`) for 2.0 2B laptop segmenter training (exempt from the Dec 16 laptop OCR model-size rule).

## Execution

After repeated Colab G4/A100 allocation refusals (all unallocated, `0.00 CU` spent on 2C-2), `seg-2c2-teacher-20261217` completed on Sherlock via the W49 G4 fallback bundle (`out-g4-fallback.tar`, SHA-256 verified OK):

- **Model:** `Qwen/Qwen3.6-27B-FP8` (`a56219b8202864dc6d3e565be5ff1eea01f54cb4`), vLLM `0.31.0+cu129`
- **GPU:** `NVIDIA H100 80GB HBM3`
- **Slurm job `56772611`** (`sh04-01n09`, 2026-12-22): `sent: 2129`, `ok: 2101`, `failed: 6`, `left: 1493`, `wall_s: 14204.6`
- **Slurm job `56793740`** (`sh04-01n01`, 2026-12-22): `sent: 1493`, `ok: 1493`, `failed: 0`, `left: 0`, `wall_s: 1650.6`, `load_s: 270`, `run_s: 1660`, `rc: 0`

## Verification

- Exact bijection verified against `packs/seg-2c2-teacher-20261217/colab-qwen3.6-27b-c3/windows.jsonl` and `selection/quarantine_manifest.json`:
  - `3,600` unique `cache_key` entries (`0` missing, `0` extra)
  - `1,800` unique `(box, window)` pairs × `2` prompts (`c1`, `c3`) = `3,600` distinct tuples
  - `c1`: `1,797 ok`, `3 failed`
  - `c3`: `1,797 ok`, `3 failed`
  - All `3,600` rows have `finish: "stop"`.
  - All `6` failures are `ParseError` (model omitted the 6th boundary in a 6-page window; `attempt: 1`).
- Quarantine verified (`NON_HOLDOUT_TRAIN_ONLY_VERIFIED`):
  - `21` holdout collections excluded (`2,436` windows)
  - `0` holdout collection overlap, `0` holdout page SHA-256 overlap, `0` eval page SHA-256 overlap, `0` exact W47 window overlap
  - `20` non-holdout collections (`21` boxes) covered; `1,782 / 1,800` windows share at least one page with overlapping W47 training windows (full ancestry in `quarantine_manifest.json`).
- `answers.jsonl` SHA-256: `2c2addb630dc063063908d0439336e56c62f3a00072692578144aff6a4ead3a8`
- `selected.jsonl` SHA-256: `99251d3caebfcc1acec0257a57c8d2b81a3892e9ef3d09bcf227a5ba7878ea63`
- `quarantine_manifest.json` SHA-256: `295b3efe26f588897c0d231fddf2c576a277030c624da8cff321bb38a09bb279`

## Two-Zone Archive

Verified byte-for-byte with `SHA256SUMS.txt` (10 files hashed + verified in both zones):
- `~/Models/archive-suite/seg-2c2-teacher-20261217/` (CrashPlan-backed)
- `/Volumes/Archive Test/ModelArchive-202612/2C-2/`

## Spend Summary (Full W52.colab-jan15-p2-surplus)

- **2C-1 (`<= 20.00 CU` cap):** `<= 15.32 CU` upper bound (Surya OCR 2.5 full `truth99`+`public895` complete at `95b76a233`; Unlimited-OCR-2 early-stopped after 6+12 pages).
- **2C-2 (`<= 30.00 CU` cap):** `0.00 CU` (ran on Sherlock H100 fallback after unallocated Colab retries).
- **Total item Colab spend:** `<= 15.32 CU` of `50.00 CU` cap.
