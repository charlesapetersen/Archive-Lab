# Gemini 4 Hydrogen Low on 1st–4th century CE (Roman-period documentary Greek papyri) Greek (Ancient) Documentary Greek papyrus (TM 9074 (bgu;1;350)) (N99)

20261221 · N99 · Greek (Ancient) (`Grek`) · 1st–4th century CE (Roman-period documentary Greek papyri) · Documentary Greek papyrus (TM 9074 (bgu;1;350)) (40 pages)

Gemini 4 Hydrogen Low returned parseable text on **40/40** frozen N99 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **8.15% strict NES** (95% CI 5.58%–11.67%, median **5.54%**, range 0.35%–64.47%), **1.20% strict word F1** (95% CI 0.37%–2.26%), **2.77% chrF**, and **100.12% CER**. [Aggregate data](ext-n99-hydrogen-20261221.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 40/40 | **8.15%** (5.58%–11.67%) | **1.20%** (0.37%–2.26%) | 2.77% | 100.12% |

## Measurement card

- **Truth and selection:** All 40 frozen N99 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: a2f0e9d053267d3d67e083009e24ca2fad5c7199c289a58fe00a6821dd53da30`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 40 OCR requests (0 cached reused, 40 new, 0 transport retries, 0 image-read retries, median 25.86s/page, 27,388 output tokens; quota checks: 2, delta: weekly -1.1%, 5h -4.3%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
