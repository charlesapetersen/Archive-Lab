# Gemini 4 Hydrogen Low on 1st–2nd century CE (Roman-period documentary Greek ostraca) Greek (Ancient) Documentary Greek ostracon (P. 316: Kopfsteuerquittung) (N97)

20261220 · N97 · Greek (Ancient) (`Grek`) · 1st–2nd century CE (Roman-period documentary Greek ostraca) · Documentary Greek ostracon (P. 316: Kopfsteuerquittung) (40 pages)

Gemini 4 Hydrogen Low returned parseable text on **40/40** frozen N97 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **8.26% strict NES** (95% CI 7.96%–8.53%, median **8.45%**, range 5.33%–9.46%), **0.00% strict word F1** (95% CI 0.00%–0.00%), **0.34% chrF**, and **153.12% CER**. [Aggregate data](ext-n97-hydrogen-20261220.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 40/40 | **8.26%** (7.96%–8.53%) | **0.00%** (0.00%–0.00%) | 0.34% | 153.12% |

## Measurement card

- **Truth and selection:** All 40 frozen N97 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 3e73b7edb41e3f38d93d4f6e26ce392611f215a40cfcd2988037c41630ef75da`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 40 OCR requests (0 cached reused, 40 new, 0 transport retries, 0 image-read retries, median 19.77s/page, 19,044 output tokens; quota checks: 2, delta: weekly -0.1%, 5h -0.4%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
