# 2026-12-24: diagnose `840963` (`N45` QARI pilot cap), fix Surya Ethiopic classification, and queue 3 `r200` specialist packs

No model calls, uploads, or real spend ($0 local). Standing `W52.bench-lang-script-expand` remains `[ ]`.

## 1. Diagnosed `840963` (`n45-qari-max-side-2800-20261222`, `rc=1`)

- Checked downloaded pilot results under `~/Library/Application Support/Archive Suite/ArchiveSuite-Colab/results/n45-qari-max-side-2800-20261222/ext/qari-ocr-v03-2b/`.
- `status.json`: `"Pilot failed (2/3 pilot pages answered, 3 needed); no full run"`.
  - `ajami-htr-serigne-mor-kayre__p010.json`: `status=ok`
  - `ajami-htr-serigne-mor-kayre__p037.json`: `status=ok`
  - `ajami-htr-serigne-mor-kayre__p062.json`: `status=cap`, `finish=length`, `prompt_tokens=6668`, `completion_tokens=8192` (9,909 chars; repetition loop `مْدْدَدْ د <b>وَرْ</b> بَلَهُ د <b>مَتْ</b>`).
- Pilot gate exited cleanly without running the full 40-page draw.

## 2. Fixed `ext_colab_batch.py` specialist planning & pilot holds

- Added `('N45', 'qari-ocr-v03-2b')` and `('N153', 'qari-ocr-v03-2b')` to `SPECIALIST_PILOT_HOLDS` so `plan` stops re-offering both pilot-capped pairs unchanged.
- Fixed `_classify_reader()` so `'Surya Fidel/HHD Ethiopic (Colab T4)'` classifies as `('specialist', 'surya-fidel-hhd-ethiopic')` instead of matching generic `'surya'` in `_CHALL_KEYS` (which was re-offering already-scored `N14`, `N41`, and `N67` from `ext-b206b-surya-ethi-20261221.json`).
- Updated and added unit tests in `ArchiveProcessor/scripts/segbench/corpus/test_ext_colab_batch_plan.py` (`test_ext_colab_batch_plan` + `test_ext_colab_autoqueue`: 22/22 passing).

## 3. Staged and queued 3 ready `r200` specialist packs (`--priority 3 --rank 200 --fallback-gpu L4 --no-release`)

All 7 newly eligible specialist strata passed `ext_colab_batch.py scan` (`ready`). Queued 3 proven-runner packs (left `honkoku-ocr` on `N175`/`N178` waiting until already-queued `mc112r` / `e829a5` verifies the `det_input_size: 1024` fix):

| Job ID | Pack | Strata | Pages | Runner / GPU | `manifest_sha256` |
| --- | --- | --- | ---: | --- | --- |
| `b7797b` | `l142-n176-n193-qari-r200-20261224b` | `L142, N176, N193` | 44 | `qari-ocr-v03-2b` (`T4-hm`, fb `L4`) | `d171d8916244c0b27cd5d4a2956bc32a2a29d4ebcd311d650b06d37b83df521e` |
| `208869` | `n180-indic-r200-20261224` | `N180` | 20 | `indic-ocr-09b` (`T4-std`, fb `L4`) | `38ed697d1c6899301dd7a22a6e254d82803ace64750099a13c2f1cca66233427` |
| `bf377a` | `n182-coptic-calamari-r200-20261224` | `N182` | 17 | `coptic-all-calamari` (`T4-std`, fb `L4`) | `25ea925406756f87bfeb5ac743b9363a23187f70281b59b4eb64e4b5bd19c65a` |

- Note: when `mc106` finishes, score only `N48`, `N52`, `N118`, and `N120` (as noted in the earlier partial snapshot slice).
- Note: once `e829a5` (`mc112r-honkoku-ocr-r200-20261224`) confirms `det_input_size: 1024`, queue `honkoku-ocr` on `N175` + `N178` (20p).
- Note: `ext_colab_batch.py consolidate` reported no eligible small queued packs.
