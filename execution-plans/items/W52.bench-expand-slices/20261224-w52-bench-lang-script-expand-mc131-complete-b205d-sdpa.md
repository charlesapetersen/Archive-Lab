# W52.bench-lang-script-expand — Complete `mc131` PaddleOCR-VL-1.6 scoring & queue `b205d` Urdu Nastaliq (`sdpa`)

## 1. `mc131-paddle-r100-auto-20261224` complete (remaining 5 strata, 88 pages)

Colab job `28cea4` (`mc131-paddle-r100-auto-20261224`, Google Colab T4) completed cleanly (`state=completed_raw`, `168/168` terminal: `117 ok, 51 cap, 0 error`, load `84.7` s, wall `1673.3` s; `$0`). Scored the remaining 5 strata offline with `ext_colab_score.py` against `manifest-ext-v1.jsonl` (`input_manifest_sha256: cc7c27c76b0a07468d7feda79e72f9b1ab415365b8070b9e924a1dabe1de779b`):

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L147 | 11 | 11/11 | 1 | 0 | **64.11%** (46.49%–79.31%) | **85.87%** (78.70%–90.67%) | 69.91% | Tier 2 |
| N202 | 27 | 27/27 | 11 | 0 | **31.65%** (22.47%–40.78%) | **14.78%** (9.72%–19.90%) | 50.90% | Tier 2 |
| N203 | 24 | 24/24 | 7 | 0 | **29.84%** (22.32%–37.41%) | **17.25%** (12.46%–22.25%) | 40.11% | Tier 2 |
| N204 | 16 | 16/16 | 3 | 0 | **52.24%** (36.58%–67.16%) | **25.06%** (16.30%–33.00%) | 62.31% | Tier 2 |
| N207 | 10 | 10/10 | 10 | 0 | **9.34%** (8.22%–10.79%) | **0.24%** (0.03%–0.52%) | 0.00% | Tier 2 |

Combined with `d98b992f7` (N201, N205) and `fb79758c4` (N206), `mc131` is now **100% scored (168/168 pages)**.
[Measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc131-paddle-r100-auto-20261224-l147-n202-n203-n204-n207.md).
`ArchiveOCRBench/build.py --validate` passed for 361 strata. The published copy is behind.

## 2. Fix `peft-vlm` attention OOM and queue `b205d-urdu-n10-r200-20261224b`

Prior Urdu Nastaliq (`N10`, 40p) job `154456` (`b205c-urdu-n10-20261223`) failed its pilot on T4 (`15.63 GiB`) trying to allocate 6.37–9.26 GiB tensors (`free: 4.02 GiB`) even with `max_long_edge: 2048`. Added optional `attn_implementation` support to `ArchiveProcessor/scripts/segbench/colab/peft_vlm_ocr_ext_run.py` (passed to `from_pretrained` for both `transformers` and `peft-vlm` adapters and recorded in `status["settings"]["settings"]`), set `"attn_implementation": "sdpa"` in `b6-spec-urdu-nastaliq.candidates.json` (keeping `max_long_edge: 2048` to preserve Nastaliq diacritics), and added a unit test in `test_peft_vlm_ocr_ext.py` (9/9 tests pass).

Staged `b205d-urdu-n10-r200-20261224b` (`peft-vlm-ocr-ext`, 40/40 images hash-verified, 33.2 MB, `candidates_sha256: 42088e7ed4e75790d637567dbd274270f31bdaf5494f334a7b9f198ae1adefd6`) and queued job **`326a8b`** (`p3 r200`, `--gpu L4`, no T4 fallback).
