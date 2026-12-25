# OvisOCR3 Option-C `max_pixels=2880x2880` retry on errored/capped above-limit pages

Owner decision (2026-12-24 walkthrough, Option C): keep the uncapped OvisOCR3 default, and retry only errored/capped above-limit pages (`width * height > 8,294,400 px`) with flat `mm_processor_kwargs.max_pixels=8294400`. Aggregate data: [`ovisocr3-max-pixels-retry-20261224.json`](ovisocr3-max-pixels-retry-20261224.json).

## Paired summary on the 718 retried pages

| Subset | Pages | Baseline status | Retry status | Baseline NES | Retry NES | Delta NES (95% CI) | Median prompt token delta |
| --- | ---: | --- | --- | ---: | ---: | ---: | ---: |
| All retried | 718 | cap: 611, error: 107 | cap: 403, ok: 315 | 5.85% | 27.84% | **+21.99 pp** (+19.74–+24.31) | -8,182 |
| Baseline error | 107 | error: 107 | cap: 36, ok: 71 | 0.00% | 43.74% | **+43.74 pp** (+37.14–+50.60) | — |
| Baseline cap | 611 | cap: 611 | cap: 367, ok: 244 | 6.87% | 25.05% | **+18.18 pp** (+15.94–+20.48) | -8,182 |

## Updated pack/stratum rows (41 rows across 26 reports / 40 strata)

| Pack | Stratum | Pages | Retried | Cap (old→new) | Err (old→new) | Uncapped NES | Fallback NES | Delta NES |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `b12-ov-20261217` | N27 | 23 | 1 | 5→4 | 0→0 | 49.26% | **51.85%** | +2.59 pp |
| `b14-ovl-20261217` | N10 | 40 | 12 | 19→13 | 2→0 | 20.70% | **26.87%** | +6.18 pp |
| `b158b-ov-n84-20261219` | N84 | 32 | 26 | 17→16 | 9→0 | 1.76% | **2.30%** | +0.54 pp |
| `b176b-ov-n90-20261220` | N90 | 34 | 8 | 9→9 | 3→0 | 9.99% | **11.15%** | +1.16 pp |
| `b186b-ov-l58-n93-20261220` | L58 | 40 | 4 | 4→2 | 0→0 | 54.05% | **56.93%** | +2.88 pp |
| `b1a-ov-20261216` | E16 | 40 | 18 | 23→20 | 0→0 | 32.00% | **31.12%** | -0.87 pp |
| `b1a-ov-20261216` | N15 | 40 | 38 | 38→36 | 0→0 | 2.82% | **3.05%** | +0.24 pp |
| `b202d-ov-l59-20261220` | L59 | 40 | 5 | 5→0 | 0→0 | 85.59% | **95.60%** | +10.01 pp |
| `b3-ovlo-20261216` | E3 | 40 | 2 | 2→1 | 0→0 | 89.40% | **90.64%** | +1.25 pp |
| `b51-ov-n55-n59-n65-20261219` | N55 | 22 | 14 | 14→12 | 0→0 | 3.10% | **2.59%** | -0.51 pp |
| `l75-l77-n107-n108-n110-n111-n112-ovis-r300-20261222` | L75 | 20 | 15 | 15→11 | 0→0 | 9.57% | **9.63%** | +0.06 pp |
| `l75-l77-n107-n108-n110-n111-n112-ovis-r300-20261222` | L77 | 20 | 4 | 4→1 | 0→0 | 55.34% | **63.78%** | +8.44 pp |
| `l75-l77-n107-n108-n110-n111-n112-ovis-r300-20261222` | N108 | 40 | 38 | 38→31 | 0→0 | 3.06% | **4.18%** | +1.12 pp |
| `l75-l77-n107-n108-n110-n111-n112-ovis-r300-20261222` | N110 | 21 | 4 | 6→4 | 0→0 | 20.65% | **22.95%** | +2.30 pp |
| `mc02-ov-r100-20261219` | L42 | 32 | 30 | 21→7 | 9→0 | 8.55% | **58.19%** | +49.64 pp |
| `mc02-ov-r100-20261219` | N73 | 40 | 40 | 40→40 | 0→0 | 5.97% | **5.88%** | -0.09 pp |
| `mc06-ov-r300-20261219` | E2 | 39 | 6 | 3→1 | 3→0 | 81.40% | **94.70%** | +13.31 pp |
| `mc06-ov-r300-20261219` | E21 | 30 | 5 | 0→1 | 5→0 | 65.28% | **74.52%** | +9.24 pp |
| `mc15-ov-r400-20261219` | N68 | 40 | 40 | 40→2 | 0→0 | 10.33% | **50.94%** | +40.60 pp |
| `mc15-ov-r400-20261219` | N78 | 40 | 40 | 32→5 | 8→0 | 3.75% | **51.17%** | +47.43 pp |
| `mc18-ov-n86-n88-l55-l56-20261219` | N87 | 21 | 1 | 10→9 | 0→0 | 7.62% | **7.93%** | +0.31 pp |
| `mc28-ov-r300-20261220` | L15 | 40 | 34 | 34→32 | 0→0 | 8.21% | **8.25%** | +0.04 pp |
| `mc28-ov-r300-20261220` | L31 | 40 | 31 | 24→10 | 7→0 | 18.33% | **45.70%** | +27.37 pp |
| `mc37e-ov-l65-n99-rp105-20261221` | L65 | 40 | 1 | 3→3 | 0→0 | 27.18% | **27.17%** | -0.00 pp |
| `mc37e-ov-l65-n99-rp105-20261221` | N99 | 40 | 24 | 16→19 | 8→0 | 5.57% | **4.68%** | -0.89 pp |
| `mc44-ov-r300-20261221` | N45 | 40 | 24 | 24→13 | 0→0 | 9.74% | **13.86%** | +4.12 pp |
| `mc45-ov-r300-r400-20261221` | E24 | 28 | 4 | 3→0 | 1→0 | 81.72% | **91.04%** | +9.31 pp |
| `mc49-ov-r400-20261221` | N63 | 28 | 20 | 21→21 | 5→0 | 6.97% | **17.96%** | +10.99 pp |
| `mc49-ov-r400-20261221` | N95 | 23 | 1 | 7→7 | 0→0 | 13.50% | **13.06%** | -0.45 pp |
| `mc54-ov-r400-20261221` | E11 | 40 | 33 | 33→29 | 0→0 | 9.08% | **10.86%** | +1.78 pp |
| `mc54-ov-r400-20261221` | N101 | 21 | 21 | 15→14 | 6→0 | 2.19% | **2.74%** | +0.55 pp |
| `mc54-ov-r400-20261221` | N96 | 24 | 12 | 13→13 | 3→0 | 3.40% | **2.89%** | -0.52 pp |
| `mc57-ov-r400-20261221` | N61 | 21 | 20 | 17→18 | 3→0 | 1.13% | **1.55%** | +0.42 pp |
| `mc60-ov-r400-20261221` | N56 | 40 | 28 | 19→3 | 9→0 | 24.12% | **61.12%** | +37.00 pp |
| `mc62-ov-r400-20261221` | N42 | 40 | 9 | 20→17 | 0→0 | 8.59% | **8.41%** | -0.18 pp |
| `mc70-ov-r300-20261221` | L69 | 24 | 9 | 7→0 | 2→0 | 54.59% | **78.95%** | +24.36 pp |
| `mc70-ov-r300-20261221` | L71 | 33 | 31 | 23→16 | 8→0 | 6.82% | **32.56%** | +25.74 pp |
| `mc70-ov-r300-20261221` | N103 | 30 | 28 | 22→22 | 6→0 | 5.62% | **35.25%** | +29.63 pp |
| `mc82-ov-r300-20261222` | L59 | 40 | 35 | 30→6 | 10→0 | 4.47% | **81.18%** | +76.71 pp |
| `mc82-ov-r300-20261222` | L73 | 34 | 1 | 1→1 | 0→0 | 82.05% | **82.07%** | +0.01 pp |
| `n109-n105-ovis-r400-20261222` | N105 | 22 | 1 | 2→2 | 0→0 | 4.59% | **4.50%** | -0.09 pp |

## Measurement card

- **Retry pack and batch:** `ovisocr3-max-pixels-retry-20261224` (Sherlock batch `20261224-233558`, L40S job `57014920`), model `ATH-MaaS/OvisOCR3` revision `5b252386ba615bd464a5a26597560eaba87dae5c`, flat `chat_kwargs.mm_processor_kwargs.max_pixels=8294400`.
- **Runtime:** `load_s=40.9`, `wall_s=1865.1`, terminal counts `{'ok': 315, 'cap': 403, 'error': 0}`, real API spend `$0`.
- **Scoring:** `ocr_panel_score.score(..., 'extension-v1')` with 10,000-iteration page bootstrap CIs (seed 52). Each updated `ext-*.json` row preserves its original uncapped figures under `uncapped_baseline` and records `max_pixels_fallback` provenance.
- **Note on minor baseline differences:** 23/26 source packs match `max_model_len=16384` and default greedy sampling identically; `b202d-ov-l59-20261220` and `mc44-ov-r300-20261221` used `max_model_len=32768`; `mc37e-ov-l65-n99-rp105-20261221` used `repetition_penalty=1.05`. Unretried pages retain their original baseline replies.
