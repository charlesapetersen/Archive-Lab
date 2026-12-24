# W52.bench-lang-script-expand — Rebuild `ArchiveOCRBench` (`mc112r`) & specialist queue audit (2026-12-24)

## Summary

- **Rebuilt & published `ArchiveOCRBench` generated outputs** via `python3 ArchiveOCRBench/rebuild_generated.py` → `810784195` (from `origin/main` `7b6ff8a79`), incorporating the newly scored `mc112r` Honkoku-OCR results (`E13`, `E18`, `L103`, `N7` from `8da06bec2`): `141` routes, `4` charts, `15` segmentation approaches, `5` handwriting readers, `19,953` cascades.
- **Colab queue state (1 W52 running, 9 W52 queued; plus 2 running `p2` W46 jobs):**
  - Running: `5a5c85` (`mc136-qari-ocr-v03-2b-r200-20261224`, 134p, `T4:high-mem`) — CUDA graphs captured, KV cache ready (202,080 tokens), running inference.
  - Queued (`r100` `paddle-vl16`, autoqueue): `59aa98` (173p), `a62ecf` (160p), `5ab715` (195p), `caeb29` (176p).
  - Queued (`r200` specialists): `326a8b` (`urdu-nastaliq-qwen3vl-2b` on `N10`, L4), `44dc04` (`indic-ocr-09b` on `N223/N224`, 28p, fb:L4), `330f96` (`bdrc-tibetan-ocr` on `N145/N103/N123`, 59p, L4), `52e046` (`qari-ocr-v03-2b` `mc138`, 132p, fb:L4), `5f4b41` (`honkoku-ocr` `mc140`, 98p, L4).
- **Consolidate & autoqueue dry-runs:** no packs eligible for consolidation; `autoqueue` waiting on `L149` (`r300` `paddle-vl16`, 40p, 40.8 MB).
- **Specialist eligibility (`ext_colab_batch.py plan`):**
  - `N222` (`urdu-nastaliq-qwen3vl-2b`, 30p, L4) remains gated until queued `326a8b` validates `sdpa + max_long_edge 2048` on L4.
  - `N229` (`bandit-ocr`, 23p, L4) held because `bandit-ocr` is reserved for Sherlock (and `N229` is brush-written Joseon Hangul letters with old Hangul conjoining jamo, whereas `bandit-ocr` targets historical Hanja columns).
- **API spend:** `$0`.
