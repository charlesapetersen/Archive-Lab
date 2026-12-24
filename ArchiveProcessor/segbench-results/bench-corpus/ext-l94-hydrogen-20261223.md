# Gemini 4 Hydrogen Low on 1847–1850 Hawaiian Printed Hawaiian legal award forms with cursive handwritten fill-ins and fee ledger tables (plus one pure cursive manuscript claim) (L94)

20261223 · L94 · Hawaiian (`Latn`) · 1847–1850 · Printed Hawaiian legal award forms with cursive handwritten fill-ins and fee ledger tables (plus one pure cursive manuscript claim) (20 pages)

Gemini 4 Hydrogen Low returned parseable text on **20/20** frozen L94 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **67.92% strict NES** (95% CI 65.70%–71.52%, median **65.80%**, range 64.22%–96.05%), **99.25% strict word F1** (95% CI 98.77%–99.66%), **64.14% chrF**, and **32.08% CER**. [Aggregate data](ext-l94-hydrogen-20261223.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 20/20 | **67.92%** (65.70%–71.52%) | **99.25%** (98.77%–99.66%) | 64.14% | 32.08% |

## Measurement card

- **Truth and selection:** All 20 frozen L94 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: b6847db0ab7b1a118492c1296b3c1bea84d697d0748ad3473e1429e3d0d2b4ec`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 20 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 20 OCR requests (0 cached reused, 20 new, 0 transport retries, 0 image-read retries, median 13.97s/page, 22,309 output tokens; quota checks: 2, delta: weekly -0.7%, 5h -1.5%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
- **Ground-truth tier:** **Tier 1** (`external-human-verified`).
