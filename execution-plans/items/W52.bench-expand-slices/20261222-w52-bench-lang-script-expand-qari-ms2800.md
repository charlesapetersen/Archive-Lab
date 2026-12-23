# Restage and submit Qari-OCR-v0.3-2B Arabic-script specialist packs (`max_side: 2800`)

Audited the 12 unqueued `qari-ocr-v03-2b` (`r200`) extension strata reported by `ext_colab_batch.py plan --batches` against local `ArchiveSuite-Colab/results/`, cached `source/images/`, and existing queued jobs (`n45-qari-max-side-2800-20261222` `d7c9d5`, `mc20c-qari-n81-n87-20261220` `389c92`, `mc74-qari-n102-20261222` `0f486b`).

## Root cause of prior `mc03`/`mc04`/`mc65` caps and errors

Measured `max(width, height)` across the 12 unqueued strata (all 361 pages verified `ready` via `ext_colab_batch.py scan`):

- `N15` (40p): all **40/40** pages exceed `3500` px (`max=4167`, `median=4167`). In `mc03-qari-r200-20261219`, `ajami-htr-infiraji-4__infiraji-4-038` consumed `14,819` prompt tokens out of `max_model_len=16,384`, leaving only `1,565` completion tokens.
- `N49` (22p): all **22/22** pages exceed `3500` px (`max=3868`, `median=3832`).
- `N8` (37p): **1/37** page exceeds `2800` px (`max=2888`).
- `N48` (40p), `N52` (40p), `N53` (20p), `N54` (40p), `N59` (21p), `N69` (20p), `N74` (21p), `N77` (20p): all pages `<= 2800` px.

Previous partial runs had only `1`–`2` replied pages in those strata (`N15`: 1/40, `N48`: 1/40, `N77`: 2/20, `N8`: 1/37), all run without `max_side`. Matching the existing `n45-qari-max-side-2800-20261222` fix, we restaged with `"max_side": 2800` and `"pilot_min_ok": 1` (keeping `NAMAA-Space/Qari-OCR-v0.3-VL-2B-Instruct` pinned at `dabe11e3990176858b26eacfef3ee16fff1d5970`, `max_num_seqs=8`).

## Submitted packs (321 pages, 11 strata)

Built via `ext_colab_batch.py build` with full SHA-256 verification against `manifest-ext-v1.jsonl`, then submitted from the primary checkout (`cwd: /Users/cp1/Claude/Archive Suite`) at priority 3, rank 200 on `T4 --high-mem` (`--max-wall-s 5400` outer / `3600` inner, `--snapshot-interval-s 600`):

| Pack | Reader | Strata | Pages | Image Bytes | GPU | Priority / Rank | Job ID | Manifest SHA-256 | Candidates SHA-256 |
| --- | --- | --- | ---: | ---: | --- | --- | --- | --- | --- |
| `mc94-qari-ms2800-r200-20261222` | `qari-ocr-v03-2b` | N15 (40), N49 (22), N8 (37), N48 (40), N52 (40) | 179 | 247,115,028 | `T4:high-mem` | p3 r200 | `20261222-201953038-W52.bench-lang-script-expand-9d2717` | `01a3c8b9f6ff6be1c103419ee4bb446f2d8da98758194b9f151580aa27b04686` | `e5b324fab6d494cb10d205ffddafbb0fa353687e1d76e31d713b4a6142b4e47b` |
| `mc95-qari-ms2800-r200-20261222` | `qari-ocr-v03-2b` | N53 (20), N54 (40), N59 (21), N69 (20), N74 (21), N77 (20) | 142 | 498,073,454 | `T4:high-mem` | p3 r200 | `20261222-201953100-W52.bench-lang-script-expand-7848c8` | `a1f920a3d4092efd67fbf5fb61181e4414ad18947c9b2fef7a7682e5fd75fedc` | `e5b324fab6d494cb10d205ffddafbb0fa353687e1d76e31d713b4a6142b4e47b` |

Pilots:
- `mc94-qari-ms2800-r200-20261222`: `donnelly-jaafari-r__p020` (`N52:0`), `touba-ubbiteg-fooraas-bi__p001` (`N48:0`), `fa-wikisource-verified-qajar__kalameh-023` (`N8:0`).
- `mc95-qari-ms2800-r200-20261222`: `commons-malay-kings-customs-1837__leaf019` (`N54:0`), `pgp-cudl-geniza-arb__pgpid16257_1r` (`N59:0`), `zenodo-agapet-sinai-423__sin423-0226` (`N69:0`).

Queue moved from **0 running / 74 queued** to **0 running / 76 queued** for `W52.bench-lang-script-expand`.

## Remaining `ext_colab_batch.py plan --batches` entries (pilot holds, not resubmitted unchanged)

- `N40` (40p, `qari-ocr-v03-2b`): held out so its pilot failure cannot block the other 11 strata (`mc23` and `mc23b` both failed pilot `0/3`, looping Arabic HTML even at `repetition_penalty=1.05`).
- `N38` (40p, `sinhala-pali-lightonocr-1b`): `b203b` failed pilot `0/3`, looping `"locklocklock..."` (24 KB; Sinhala-script Pali model vs. modern Sinhala legal acts).

Zero Colab CU spent during staging/submission; $0 API spend; 0 subscription OCR calls; 0 heavy-lock use. Standing item stays open.
