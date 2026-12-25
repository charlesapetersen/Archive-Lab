# W52.bench-lang-script-expand — Score Sherlock L40S bundle `20261224b` (`ext-lo-82strata-20261224`, `ext-ov-156strata-20261224b`)

- **Date:** 2026-12-25
- **Source batch:** Sherlock `20261224-233558` (bundle `$AGENT_STATE/artifacts/sherlock-weekly-vllm-20261224b/`, imported by `b3234be9c`).
- **Cost:** `$0` (0 API spend, 0 Colab CU; 2× Sherlock L40S jobs already completed: `57014919` `01:25:02`, `57014920` `02:00:45`).
- **Scorer:** `ArchiveProcessor/scripts/segbench/colab/ext_colab_score.py` (`torch-env/bin/python`, `extension-v1`, 10,000-iter bootstrap seed 52, `--platform Sherlock --gpu L40S`). Every page's frozen manifest row, image SHA-256, truth SHA-256, and result SHA-256 verified.

## 1. `ext-lo-82strata-20261224` — `LightOnOCR-3 (Sherlock L40S)`

- **Outputs:** [`ext-lo-82strata-20261224-sherlock.json`](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-lo-82strata-20261224-sherlock.json), [`ext-lo-82strata-20261224-sherlock.md`](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-lo-82strata-20261224-sherlock.md)
- **Model / rev:** `lightonai/LightOnOCR-3-4B` (`b71010f095dc3735de7ee6b9969bff8f8f50b39a`)
- **Runtime:** `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0`
- **Manifest SHA-256:** `18db25bec62cb729d19b32c438a4f1eca35493f87c33838b813c9c4212b4b384`
- **Scale & counts:** **82 strata, 1,649 pages** (`ok: 1354`, `cap: 295`, `error: 0`; `load_s: 169.5`, `wall_s: 4877.2`)
- **Aggregate strict NES:** mean **`55.09%`**, median **`59.25%`** (`>=90%`: 15 strata; `<50%`: 36 strata)
- **Top 6:** `L131` `98.69%`, `N165` `98.60%`, `N119` `98.47%`, `L146` `98.20%`, `L160` `96.69%`, `L107` `96.27%`

## 2. `ext-ov-156strata-20261224b` — `OvisOCR3 (Sherlock L40S)`

- **Outputs:** [`ext-ov-156strata-20261224b-sherlock.json`](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-ov-156strata-20261224b-sherlock.json), [`ext-ov-156strata-20261224b-sherlock.md`](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-ov-156strata-20261224b-sherlock.md)
- **Model / rev:** `ATH-MaaS/OvisOCR3` (`5b252386ba615bd464a5a26597560eaba87dae5c`)
- **Runtime:** `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0`
- **Manifest SHA-256:** `d4845e4d8effe77b2bfcc6880b73604cf2d630bbe8b4d98ae8208c7af87b8b6c`
- **Scale & counts:** **156 strata, 3,231 pages** (`ok: 2468`, `cap: 718`, `error: 45`; `load_s: 153.0`, `wall_s: 4871.1`)
- **Aggregate strict NES:** mean **`50.52%`**, median **`55.38%`** (`>=90%`: 40 strata; `<50%`: 74 strata)
- **Top 6:** `L105` `98.69%`, `L154` `98.41%`, `N189` `98.40%`, `L129` `98.31%`, `N243` `98.28%`, `L113` `97.92%`

## Notes

- Not touched here: `ovisocr3-max-pixels-retry-20261224` (718p, handed off to `W52.ovis-max-pixels-retry-capped`) and `n229-bandit-ocr-r200-20261224b` (pilot 0/3 repetition loops, already documented in `W52.sherlock-weekly-vllm-batch.md`).
- Standing item `W52.bench-lang-script-expand` stays `[ ]`.
