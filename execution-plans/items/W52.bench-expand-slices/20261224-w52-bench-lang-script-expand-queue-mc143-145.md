# 2026-12-24: Queue mc143 first reads and three specialist packs

Queueing only, `$0` API. Standing item stays open. All finished Colab jobs were already scored.

- `ext_colab_batch.py autoqueue --apply` (upkeep is still refused by macOS): `mc143` PaddleOCR-VL-1.6 `r100`, job `6d6ab5` (`N254`, `N256`, `N238`, `N240`, `N241`, `N242`, `N237`, `N243`; 165p).
- Specialists, `r200`: QARI `mc144` `29be97` (`N234`, `N250`, `N252`, `N256`; 46p); Indic-OCR `47f841` (`N237`, `N251`; 45p); Honkoku-OCR `mc145` `df5eb9` (`N236`; 40p).
- Not queued: `N222`/`N246` Urdu-Nastaliq reader (waits on `326a8b`), `N229` (held for Sherlock).
- `ext_colab_batch.py build` with fewer than three default pilot strata needs three `--pilot STRATUM:RANK` (0-based), and a failed build leaves `source/` behind, so the retry needs that folder moved away.
