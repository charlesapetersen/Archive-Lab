# PaddleOCR-VL-1.6 on L20, L37, L40, L44, L46 (partial Colab batch `mc10-paddle-r300-20261219`, part 1)

December 20, 2026 · L20, L37, L40, L44, L46 · 133 frozen pages · Google Colab T4 Standard (`vllm-ocr-ext`)

**PaddleOCR-VL-1.6** (`PaddlePaddle/PaddleOCR-VL-1.6`, revision `c5630abae1d940eafe0697512a0325494b02ab42`) ran under vLLM on Colab T4 Standard over consolidated pack
`mc10-paddle-r300-20261219` (job `7d5135`, `1.175` T4h, `concurrent_jobs: 3`, `account_delta_cu: 2.19`,
`balance_after_cu: 2375.00`). After a lost WebSocket connection (`rc=1`, no new results for 1,800s during post-disconnect polling), the post-disconnect snapshot recovered **151 terminal page results** locally, including **all pages** of 5 complete strata (**133/133 pages**: 118 ok, 15 at the 8,192-token cap, 0 errors; `load_seconds: 148.3`, `wall_seconds: 624.46` across scored pages):

- **L20** (20 pages): 1888 Mauritian Creole (*Baissac*) (`Latn`)
- **L37** (20 pages): 1925–1928 Malagasy poetry (*Rabearivelo*) (`Latn`)
- **L40** (32 pages): 1941–1944 Danish diplomatic archival typescripts (`Latn`)
- **L44** (21 pages): 1836–1850 Hawaiian *aliʻi* letters (`Latn`)
- **L46** (40 pages): 18th-century German archival manuscripts (`Latn`)

The remaining 5 strata in `mc10` were incomplete or unstarted in the snapshot (`L47`: 11/23, `L50`: 7/26, `L51`: 0/40, `N20`: 0/36, `N24`: 0/40) and are excluded from this report; `mc10` is resumed separately via `--upload-results`.

| Stratum | Material | N | PaddleOCR-VL-1.6 T4 NES (95% CI) | WF1 (95% CI) | Caps | Err | Median NES | Non-cap NES | Other readers NES |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| **L20** | Mauritian Creole 1888 (`Latn`) | 20 | 92.23% (90.28–94.02%) | 92.73% (91.39–93.95%) | 0 | 0 | 94.11% | 92.23% | OvisOCR3 T4: 92.94%; Gemini 4 Hydrogen Low: 89.79%; Gemini Helium Low: 88.33% |
| **L37** | Malagasy 1925–1928 (`Latn`) | 20 | 85.29% (75.57–91.02%) | 77.27% (66.89–84.80%) | 1 | 0 | 89.96% | 89.70% | Gemini 4 Hydrogen Low: 94.72%; Gemini Helium Low: 92.33%; OvisOCR3 T4: 86.06% |
| **L40** | Danish 1941–1944 typescripts (`Latn`) | 32 | 95.54% (94.49–96.52%) | 86.35% (84.48–88.13%) | 0 | 0 | 97.09% | 95.54% | OvisOCR3 T4: 96.67%; Gemini Helium Low: 96.37%; Gemini 4 Hydrogen Low: 96.29% |
| **L44** | Hawaiian 1836–1850 letters (`Latn`) | 21 | 84.18% (80.75–87.45%) | 63.34% (57.04–69.15%) | 0 | 0 | 85.85% | 84.18% | Gemini 4 Hydrogen Low: 97.48%; Gemini Helium Low: 97.09%; OvisOCR3 T4: 85.08% |
| **L46** | German 18th-c. manuscripts (`Latn`) | 40 | 38.85% (31.20–46.39%) | 17.32% (13.85–20.74%) | 14 | 0 | 53.09% | 56.41% | Gemini 4 Hydrogen Low: 89.10%; Gemini Helium Low: 88.65%; OvisOCR3 L4: 12.70% |

Aggregate scores: [PaddleOCR-VL-1.6 (Colab T4), L20/L37/L40/L44/L46](ext-mc10-paddle-r300-part1-20261219.json).

## Notes

- **Mauritian Creole 1888 (L20):** **11,683** read vs **11,174** truth chars (**104.6%**), 0 caps; slightly behind `OvisOCR3` T4 (**−0.71 pts NES**, **−1.38 pts WF1**) and ahead of Gemini 4 Hydrogen Low (**+2.44 pts NES**).
- **Malagasy 1925–1928 (L37):** **25,906** read vs **18,231** truth chars (**142.1%**), 1/20 cap; non-cap **89.70% NES** / **81.19% WF1**.
- **Danish 1941–1944 typescripts (L40):** **42,330** read vs **42,079** truth chars (**100.6%**), 0 caps; **−1.13 pts NES** vs `OvisOCR3` T4 (**96.67%**).
- **Hawaiian 1836–1850 letters (L44):** **6,772** read vs **6,821** truth chars (**99.3%**), 0 caps; **−0.90 pts NES** vs `OvisOCR3` T4 (**85.08%**).
- **German 18th-c. manuscripts (L46):** **163,196** read vs **65,773** truth chars (**248.1%**), 14/40 caps; non-cap **56.41% NES** / **23.95% WF1**. Outperforms `OvisOCR3` L4 (**12.70% NES**, 32/40 caps) by **+26.15 pts NES**, though still far below Gemini 4 Hydrogen Low (**89.10% NES**).
