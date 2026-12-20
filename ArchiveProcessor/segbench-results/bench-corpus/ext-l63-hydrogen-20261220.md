# Gemini 4 Hydrogen Low on 19th-century Andean literature / London imprint (1871) Quechua (Quichua) / English Printed bilingual Indigenous verse drama (L63)

20261220 · L63 · Quechua (Quichua) / English (`Latn`) · 19th-century Andean literature / London imprint (1871) · Printed bilingual Indigenous verse drama (40 pages)

Gemini 4 Hydrogen Low returned parseable text on **40/40** frozen L63 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **80.17% strict NES** (95% CI 73.77%–86.08%, median **90.30%**, range 31.69%–96.34%), **96.20% strict word F1** (95% CI 95.74%–96.64%), **93.43% chrF**, and **20.89% CER**. [Aggregate data](ext-l63-hydrogen-20261220.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 40/40 | **80.17%** (73.77%–86.08%) | **96.20%** (95.74%–96.64%) | 93.43% | 20.89% |

## Measurement card

- **Truth and selection:** All 40 frozen L63 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 62e445135e132c1d049e1cef8866daac18635783221d9ceda4f624c6e3ccb37a`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 40 OCR requests (0 cached reused, 40 new, 0 transport retries, 0 image-read retries, median 14.86s/page, 47,063 output tokens; quota checks: 2, delta: weekly -0.3%, 5h +0.2%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
