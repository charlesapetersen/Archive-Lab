# 2026-12-24: Merge two queued QARI packs; complete the Tatar request record

`$0`. Standing item stays open. All finished Colab jobs were already scored.

- `ext_colab_batch.py consolidate --apply`: the two queued QARI packs (46p and 119p) became one 165p `r200` job, `dc2573` (`N154`, `N159`, `N161`, `N171`, `N217`, `L155`, `N234`, `N250`, `N252`, `N256`).
- `autoqueue` had nothing ready: `paddle-vl16` `r100` (107p) and `L149` (`r300`, 40p) wait for more pages or age.
- Running: `a62ecf` (PaddleOCR `mc134`); `7616fe` (QARI) still waiting for a T4 High-RAM slot.
- `tatar-yasalma-ocr-benchmark.json` had an empty `request.numbers`; the Hugging Face access request has no order number, so the dataset id stands in. `test_bench_progress.py` 33/33 pass.
