# Gemini Helium Low on 1923 Korean Printed translated novella (N9)

20261220 · N9 · Korean (`Kore`) · 1923 · Printed translated novella (40 pages)

Gemini Helium Low returned parseable text on **40/40** frozen N9 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **62.28% strict NES** (95% CI 56.31%–68.32%, median **59.54%**, range 30.46%–90.86%), **89.83% strict word F1** (95% CI 87.75%–91.83%), **58.81% chrF**, and **48.57% CER**. [Aggregate data](ext-n9-helium-20261220.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini Helium (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 40/40 | **62.28%** (56.31%–68.32%) | **89.83%** (87.75%–91.83%) | 58.81% | 48.57% |

## Measurement card

- **Truth and selection:** All 40 frozen N9 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 83c469cf36b87f4c8eb17cdf60d03f07518890ba5f25592c93ebd8743b48caa1`).
- **Reader and prompt:** Exact `gemini-helium-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 40 OCR requests (0 cached reused, 40 new, 0 transport retries, 0 image-read retries, median 17.71s/page, 46,213 output tokens; quota checks: 2, delta: weekly -0.1%, 5h -0.7%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
