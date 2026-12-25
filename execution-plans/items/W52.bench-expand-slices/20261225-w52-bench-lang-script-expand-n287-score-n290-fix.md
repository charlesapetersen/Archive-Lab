# 2026-12-25 — Score `N287` Qari (`1398dd`, `max_side=2800`) & rebuild `N290` Qari (`a7b2c2`) as `vllm-ocr-ext`

- **Date:** 2026-12-25
- **Cost:** `$0` (Colab balance `2189.37 CU` after `82d1d7` `0.18 CU` delta)

## 1. Scored `1398dd` (`n287-qari-ms2800-r200-20261225b`)

Offline scoring via `ext_colab_score.py` (`torch-env/bin/python`, all frozen manifest rows, image SHA-256, truth SHA-256, and result SHA-256 verified):

| Pack | Reader | Stratum | OCR replies | Cap | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| `n287-qari-ms2800-r200-20261225b` (`1398dd`) | QARI-OCR v0.3 2B (Colab T4, `max_side=2800`) | `N287` | 5/5 | 0 | **52.31%** (48.57%–56.02%) | **30.23%** (26.32%–33.89%) | 52.31% | Tier 1 |

- **Measurement card:** [`ext-n287-qari-ms2800-r200-20261225b.md`](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-n287-qari-ms2800-r200-20261225b.md) (`input_manifest_sha256: cf32cfe679065379154468b6b294adf370b00714146fa2a387c0ca3819e79ecb`; `load 227.1 s`, `wall 79.1 s`, `ok 5`, `cap 0`, `error 0`).
- **Outcome:** `max_side=2800` resolved the `a6d93e` prompt-token budget overflow (`16304–16342/16384` tokens, `0/3` pilot) completely: `3/3` pilot passed, `5/5` replies `ok`, `0` capped, `0` errors.

## 2. Diagnosed `82d1d7` (`n290-qari-r200-20261225b`, `rc=1`) & rebuilt as `a7b2c2`

- **Failed job:** `20261225-024311769-W52.bench-lang-script-expand-82d1d7` (`rc=1`, `0.18 CU`, 51 s on T4 `--high-mem`).
- **Root cause:** Not a timeout — the staged pack `n290-qari-r200-20261225b` had `pack-type.json = {"pack_type": "peft-vlm-ocr-ext"}` (wrong runner for `qari-ocr-v03-2b`), crashing immediately inside `peft_vlm_ocr_ext_run.py` with `KeyError: 'base_model'`.
- **Fix / requeue:** Rebuilt cleanly as `n290-qari-r200-20261225e` (`--pack-type vllm-ocr-ext`, `b6-spec-qari.candidates.json`, `--pilot N290:1 --pilot N290:6 --pilot N290:12`, verified `pack-type.json = {"pack_type": "vllm-ocr-ext"}`, 13p, `5,425,045` bytes, `manifest_sha256: 7833e03231271b2ba60e78073e41ee7a083f1d10be4fb8fab8c552c16d664517`).
- **Submitted:** `20261225-025234807-W52.bench-lang-script-expand-a7b2c2` (`T4 --high-mem`, fallback `L4`, `p3 r200`, cwd primary checkout).
