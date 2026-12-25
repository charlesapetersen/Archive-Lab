# W52.bench-lang-script-expand — Diagnose `a6d93e` (`n287-qari-r200-20261225c`) & requeue with `max_side=2800`

- **Date:** 2026-12-25
- **Cost:** `$0` (Colab account delta: `1.3 CU` for `a6d93e`, balance `2190.1 CU`)
- **Failed job:** `20261225-013339284-W52.bench-lang-script-expand-a6d93e` (`n287-qari-r200-20261225c`, `rc=1`, T4:high-mem, `load_s=229.2`, `wall_s=161.21` per pilot page)
- **Root cause:** Image-dimension / prompt-token budget overflow, **not** a model-quality failure. `b6-spec-qari.candidates.json` leaves `max_side=null` with `max_model_len=16384`. All 5 `N287` images exceed the 16k vision-token budget:
  - `acku-pashto-dataset__bp173-pg001.png` (`3136x4807`, ~19,152 raw vision tokens): `prompt_tokens=16342`, `completion_tokens=42`, `finish=length`, `status=cap`
  - `acku-pashto-dataset__bp173-pg002.png` (`3136x4807`, ~19,152 raw vision tokens): `prompt_tokens=16342`, `completion_tokens=42`, `finish=length`, `status=cap`
  - `acku-pashto-dataset__bp189-pg011.png` (`6163x10202`, ~80,080 raw vision tokens): `prompt_tokens=16304`, `completion_tokens=80`, `finish=length`, `status=cap`
  - (`bp173-pg003.png` and `bp173-pg004.png` are also `3136x4807`.)
- **Also checked queued `n290-qari-r200-20261225b` (`33ee9f`):** All 13 images are `1107x1550` to `1920x1280` (~2,067–3,060 vision tokens each), safe under `max_model_len=16384`.
- **Fix / requeue:** Staged `n287-qari-ms2800-r200-20261225b` (5p, `1,640,049` image bytes, `manifest_sha256=1d0922f650d81545a46ca6834044dfde8e52da776b44985a034c9caf9a5279fb`, `candidates_sha256=1b1d0cbb891eed6ade7df45bedc4f91541ee3ed58886097add8ba1f6da3fca33`) using the existing `ArchiveProcessor/scripts/segbench/corpus/ext-batches/qari-n45-max-side-2800.candidates.json` (`max_side=2800`, keeping the same model, revision, prompt, and `reduce=plain`). Submitted to Colab as `20261225-022723510-W52.bench-lang-script-expand-1398dd` (`T4:high-mem`, fallback `L4`, `priority=3`, `rank=200`).
- **Pilot:** `acku-pashto-dataset__bp173-pg004`, `acku-pashto-dataset__bp173-pg001`, `acku-pashto-dataset__bp173-pg003`.
- **Next:** Score `1398dd` once it finishes with `rc=0`. Note: `qari-n45-max-side-2800.candidates.json` sets `pilot_min_ok=3`; if `N287` gets `2/3` or `1/3` valid non-capped replies on `max_side=2800`, decide whether to lower `pilot_min_ok` to `1` or add `('N287', 'qari-ocr-v03-2b')` to `SPECIALIST_PILOT_HOLDS`.
