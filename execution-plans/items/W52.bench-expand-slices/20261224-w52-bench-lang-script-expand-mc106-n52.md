# 2026-12-24: Score N52 from running `mc106` QARI snapshot

Offline, `$0` API, 0 subscription OCR calls, 0 heavy-lock use. Standing item stays open.

## Actions taken

1. **Scored `N52` (40p, Tier 1) from running `mc106` (`9fb68f`) QARI snapshot** using `ext_colab_score.py` (all 40 frozen manifest rows, image/truth/result SHA-256 verified):
   - Strict NES **12.73%** (9.77%–15.65%)
   - Word F1 **1.03%** (0.54%–1.63%)
   - Non-cap NES **20.15%**
   - 16/40 cap, 0 err, wall `1966.87` s, load `250.4` s, `$0`
   - `ArchiveOCRBench/build.py --validate` passed for **385** strata.
2. **Checked `mc106` (`9fb68f`) remaining progress:** `N118` `16/24`, `N120` `0/23` (`N8`, `N15`, `N48`, `N49`, `N52` all complete and scored; `195/226` total snapshotted).
3. **Audited Colab queue & maintenance:**
   - 2 running (`9fb68f` `mc106` QARI at `96/127` in resume, `44dc04` `n223-n224-indic` retrying T4 alloc attempt 11), 11 queued.
   - All 11 queued packs verified: matching `pack-type.json`, `adapter`, and GPU settings.
   - `ext_colab_batch.py consolidate` reports no small queued packs eligible (noting `7da84d` `n145-bdrc` 18p and `dbb53b` `mc109-bdrc` 41p share identical `candidates.json`/`peft-vlm-ocr-ext`/`L4` but were not merged by `consolidate`; `107845` `qari` 59p lacks `fb=L4`).
   - `ext_colab_batch.py autoqueue` dry-run confirms no pack ready yet (`r100` `156p` waiting, `r300` `40p` waiting).

## Next steps

- Score remaining `mc106` strata (`N118`, `N120`) once `9fb68f` finishes/snapshots.
- Follow `44dc04` (Indic Tamil) and queued `r100`/`r200` packs as they finish.
- Check whether `ext_colab_batch.py consolidate` should also merge identical `peft-vlm-ocr-ext` BDRC packs (`7da84d` + `dbb53b`).
