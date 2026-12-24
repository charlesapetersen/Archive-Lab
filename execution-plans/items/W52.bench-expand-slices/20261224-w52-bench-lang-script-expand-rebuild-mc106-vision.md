# 2026-12-24 — Rebuild `ArchiveOCRBench` (mc106 complete + 95 Vision strata) & Colab queue check

- **Item:** `W52.bench-lang-script-expand` (standing; `$0` API spend)
- **Built & validated:** `python3 ArchiveOCRBench/build.py` && `python3 ArchiveOCRBench/build.py --validate`
  - Updated 6 generated outputs (`data/panel-data.json`, `site/index.html`, `public/index.html`, `public/global.html`, `public/collections.html`, `public/appendix.html`).
  - Output summary: `141 routes, 4 charts, 15 segmentation approaches, 5 handwriting readers, 19,953 cascades`; `validated world-era metadata and public map for 386 strata`.
  - Incorporates `mc106` QARI completion (`N118`, `N120` from `f57c196b6`) and Apple Vision on 95 extension strata (`d6b6800ca`).
- **Colab queue state:** 1 W52 job running (`4ca912`, `mc112r-honkoku-ocr-r200-20261224b` on `T4:high-mem`, weights loaded 550/550), 9 queued (`59aa98`, `a62ecf`, `5ab715`, `caeb29`, `326a8b`, `44dc04`, `5a5c85`, `330f96`, `52e046`).
- **Recent `colab/done` check:** all recent Dec 24 W52 jobs are already collected/consolidated/scored; no unscored completed packs remaining.
- **Dry-runs:**
  - `ext_colab_batch.py autoqueue`: no packs ready; `L149` (`paddle-vl16`, 40p, 40.8 MB, `T4-std`, `oldest_h=0.8`) waiting at `r300` (note: `ext_colab_batch.py plan` still lists `L149` at `r100` while `ext-vision-20261224.json` already has 1 local Vision read).
  - `ext_colab_batch.py consolidate`: no small queued packs eligible for consolidation.
- **Next session:** monitor `4ca912` (`honkoku-ocr-ext` gate for `N200,N198,N196,N178,N175`) and `326a8b` (`urdu-nastaliq-qwen3vl-2b` gate for `N222`), and collect/score newly completed `paddle-vl16`/`mc136`/`mc137`/`mc138` packs.
