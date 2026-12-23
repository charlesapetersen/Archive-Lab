# Hold N38 and N40 specialist pilot failures out of `ext_colab_batch.py plan`

Checked `colab-job status --item W52.bench-lang-script-expand` (`0 running / 76 queued`: `7 r100`, `14 r200`, `23 r300`, `32 r400`), `colab_cli_run.py check` (`2280.01 CU`, `1` active assignment at `2.17 CU/hr`), and `ext_colab_batch.py consolidate` (no small queued packs eligible for consolidation). Two `p2` Colab jobs are running on the shared lane (`indom-ch-hands-a-20261222` on T4, `seg-2c2-teacher-20261217` on A100); `L4` and `T4:standard` are in backoff.

Confirmed recovered manifest `20261221-144252-wt_w52-spec-20261220-115715-fpgfkfi0/info.json` (`2cede79ef`) has empty `status.txt` and `staged.patch` and is already superseded on `origin/main`.

## Pilot failure diagnosis

Inspected the saved pilot replies in `ArchiveSuite-Colab/results/` for the only two remaining entries in `ext_colab_batch.py plan --batches`:

- **`N38` (`sinhala-pali-lightonocr-1b`, `b203b-spec-sinhala-n38-20261220`):** all 3/3 pilot pages (`1981_1_45`, `1987_1_38`, `1988_1_29`, sizes `1655..1688 × 2800..2871`, `prompt_tokens` `1772–1827`) collapsed into a repeating `"locklocklock..."` loop (`completion_tokens=6144`, `raw_len=24576`, `finish=length`). Domain mismatch: Sinhala-script Pali Buddhist edition model vs. modern Sinhala legal acts.
- **`N40` (`qari-ocr-v03-2b`, `mc23b-qari-n40-rp105-20261221`):** all 3/3 pilot pages (`rasam-bulac-ms-ara-609__p0012`, `p0049`, `p0105`, sizes already `1800 × 2292..2328`, `prompt_tokens` `5316–5380`) looped Arabic HTML until `completion_tokens=8192` (`finish=length`) even with `repetition_penalty=1.05`. Not a resolution/context overrun issue.

## Change

- Added `SPECIALIST_PILOT_HOLDS` in `ArchiveProcessor/scripts/segbench/corpus/ext_colab_batch.py` holding `('N38', 'sinhala-pali-lightonocr-1b')` and `('N40', 'qari-ocr-v03-2b')` out of `compute_plan()` so future sessions are not repeatedly prompted to resubmit unchanged failing pilots.
- Reported `pilot_holds` and `pilot_hold_pairs` in `summary` and printed a one-line summary in `ext_colab_batch.py plan` text output.
- Added `test_compute_plan_skips_specialist_pilot_holds` in `test_ext_colab_batch_plan.py` and patched `SPECIALIST_PILOT_HOLDS` in `test_specialist_fallback_gpu_and_group_planned_batches` so fallback coverage for `Sinh` remains tested.

## Verification

- `python3 -m unittest ArchiveProcessor/scripts/segbench/corpus/test_ext_colab_batch_plan.py -v`: **13/13 OK** (`0.115s`).
- `python3 ArchiveProcessor/scripts/segbench/corpus/ext_colab_batch.py plan --batches`: reports `Active extension strata: 188 (0-local: 14, 1-local: 51, 2-local: 64, 3+: 59, specialists: 13)` and `Pilot holds (excluded from plan): N38:sinhala-pali-lightonocr-1b, N40:qari-ocr-v03-2b`, with **0** remaining unqueued batches.

## Local results audit

Scanned recent `ArchiveSuite-Colab/results/` packs against `manifest-ext-v1.jsonl` and `bench_progress.load_scores()`. The 4 packs not matched by normalized key (`b28-lo-n54-n57-20261218`, `mc02-ov-r100-20261219`, `mc06-ov-r300-20261219`, `mc41-lo-r100-20261221`) all already have scored JSON and Markdown reports in `ArchiveProcessor/segbench-results/bench-corpus/`.

Zero Colab CU spent during this slice; $0 API spend; 0 subscription OCR calls; 0 heavy-lock use. Standing item stays open.
