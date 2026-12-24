# Apple Vision on 95 frozen extension strata

December 24, 2026 · 2,021 frozen pages · macOS 27.2.1 · $0

Apple Vision returned text on 1,840 of 2,021 pages. 65 strata could be paired page by page with cached PaddleOCR-VL-1.6: on character similarity PaddleOCR led on 24, Vision led on 14 and 27 were inconclusive because the 95% paired interval included zero. Establishing equivalence would require a prespecified tolerance and an interval entirely within it. Strata differ in language, script and size, so no pooled average is given.

| Stratum | Tier | Pages (with text) | Vision character similarity | Vision exact-word F1 | PaddleOCR character similarity | Vision minus PaddleOCR, points (95%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| L125 | 2 | 11 (11) | 94.46% | 92.16% | 87.60% | +6.86 (-0.96 to +21.80) |
| N155 | 2 | 10 (3) | 0.51% | 0.00% | 1.00% | -0.49 (-1.32 to +0.20) |
| N156 | 1 | 20 (20) | 57.94% | 31.91% | 73.98% | -16.04 (-28.42 to -1.48) |
| N154 | 2 | 10 (10) | 69.78% | 22.85% | 50.41% | +19.37 (+14.37 to +27.22) |
| L126 | 2 | 10 (10) | 86.97% | 93.49% | 87.56% | -0.60 (-1.41 to +0.19) |
| N157 | 1 | 14 (14) | 37.38% | 5.96% | 47.40% | -10.01 (-20.29 to +2.82) |
| L127 | 1 | 30 (30) | 94.17% | 79.43% | 96.26% | -2.09 (-3.13 to -1.01) |
| N159 | 1 | 20 (19) | 28.22% | 2.09% | 11.01% | +17.22 (+10.49 to +23.97) |
| N158 | 1 | 10 (10) | 45.65% | 10.98% | 65.39% | -19.73 (-23.32 to -16.07) |
| N160 | 1 | 30 (30) | 88.83% | 44.76% | 89.55% | -0.72 (-4.09 to +5.46) |
| L128 | 2 | 12 (12) | 60.12% | 77.27% | 51.02% | +9.10 (+0.12 to +21.64) |
| N161 | 1 | 16 (16) | 61.48% | 15.05% | 41.90% | +19.58 (+13.92 to +26.43) |
| L129 | 1 | 30 (30) | 97.51% | 90.26% | 95.25% | +2.26 (-0.22 to +6.93) |
| N162 | 1 | 15 (15) | 34.31% | 5.83% | 17.15% | +17.17 (+8.88 to +25.41) |
| L130 | 1 | 30 (30) | 87.40% | 50.18% | 80.97% | +6.43 (+1.28 to +13.52) |
| N163 | 1 | 10 (7) | 3.44% | 0.53% | 3.91% | -0.47 (-6.04 to +3.74) |
| L132 | 1 | 30 (30) | 96.10% | 88.50% | 95.68% | +0.42 (-0.43 to +1.14) |
| L133 | 1 | 32 (32) | 72.87% | 29.08% | 67.55% | +5.32 (-3.95 to +15.71) |
| N165 | 1 | 25 (25) | 93.25% | 94.70% | 93.93% | -0.68 (-1.42 to +0.02) |
| L134 | 1 | 12 (12) | 45.78% | 14.42% | 55.95% | -10.18 (-14.55 to -6.72) |
| N167 | 1 | 30 (30) | 24.30% | 0.00% | 69.25% | -44.95 (-46.38 to -43.49) |
| N164 | 2 | 40 (7) | 0.34% | 0.00% | 1.49% | -1.15 (-2.30 to -0.15) |
| L135 | 2 | 16 (16) | 71.63% | 25.73% | 79.90% | -8.27 (-9.04 to -7.49) |
| L136 | 1 | 40 (40) | 70.07% | 23.17% | 68.86% | +1.21 (-3.96 to +7.72) |
| N168 | 1 | 15 (15) | 94.41% | 79.05% | 96.41% | -2.01 (-2.91 to -1.14) |
| N171 | 1 | 13 (13) | 65.20% | 79.12% | 24.84% | +40.36 (+27.65 to +53.33) |
| N172 | 2 | 11 (11) | 59.00% | 68.39% | 78.54% | -19.54 (-43.17 to +6.28) |
| N169 | 2 | 31 (31) | 27.37% | 88.13% | 68.18% | -40.81 (-49.38 to -31.69) |
| N173 | 1 | 10 (10) | 4.63% | 14.30% | 5.91% | -1.28 (-3.34 to +1.02) |
| L137 | 2 | 34 (34) | 91.53% | 92.00% | 94.44% | -2.91 (-6.74 to +1.50) |
| L138 | 2 | 16 (16) | 53.46% | 78.39% | 77.83% | -24.36 (-36.21 to -11.03) |
| N174 | 2 | 30 (30) | 60.94% | 42.22% | 60.18% | +0.76 (-1.98 to +4.96) |
| L139 | 1 | 10 (9) | 19.06% | 6.21% | 29.40% | -10.33 (-26.94 to +8.05) |
| N175 | 1 | 10 (10) | 92.13% | 96.44% | 85.74% | +6.39 (-6.14 to +27.28) |
| N176 | 1 | 11 (11) | 57.28% | 7.11% | 37.38% | +19.90 (+13.50 to +28.45) |
| N177 | 1 | 10 (1) | 0.17% | 0.42% | 15.32% | -15.15 (-30.54 to -2.45) |
| N178 | 1 | 10 (6) | 40.16% | 55.62% | 83.07% | -42.91 (-64.61 to -20.40) |
| N179 | 1 | 11 (10) | 1.06% | 0.00% | 2.16% | -1.09 (-2.32 to -0.00) |
| L140 | 1 | 36 (36) | 34.85% | 36.37% | 33.56% | +1.29 (-4.23 to +6.50) |
| N180 | 1 | 20 (20) | 71.19% | 51.46% | not paired |  |
| N181 | 2 | 27 (26) | 19.80% | 3.10% | 22.32% | -2.52 (-9.51 to +4.54) |
| L131 | 2 | 16 (16) | 95.45% | 93.99% | 96.28% | -0.83 (-1.25 to -0.41) |
| N182 | 1 | 17 (17) | 8.33% | 0.00% | 8.25% | +0.07 (-1.07 to +1.08) |
| N183 | 2 | 27 (27) | 41.44% | 19.59% | 50.59% | -9.15 (-15.03 to -3.50) |
| N184 | 1 | 20 (2) | 0.07% | 0.00% | 1.34% | -1.27 (-2.05 to -0.56) |
| L141 | 1 | 20 (20) | 95.06% | 81.83% | 97.17% | -2.11 (-2.76 to -1.51) |
| L142 | 1 | 20 (20) | 83.44% | 48.05% | 91.80% | -8.37 (-11.00 to -4.11) |
| N185 | 1 | 36 (36) | 84.50% | 49.93% | 91.00% | -6.50 (-7.08 to -5.89) |
| N186 | 1 | 14 (13) | 0.82% | 0.09% | 6.94% | -6.12 (-8.77 to -3.51) |
| L143 | 2 | 15 (15) | 95.28% | 96.70% | 97.04% | -1.75 (-4.33 to -0.35) |
| N187 | 2 | 24 (24) | 5.24% | 2.99% | 10.23% | -4.99 (-7.05 to -2.87) |
| N189 | 1 | 36 (36) | 98.58% | 96.70% | 95.19% | +3.40 (+0.61 to +7.44) |
| N190 | 1 | 36 (36) | 92.93% | 79.19% | 81.90% | +11.04 (+4.43 to +19.45) |
| N191 | 2 | 24 (11) | 1.73% | 4.38% | 88.93% | -87.20 (-91.17 to -82.92) |
| N192 | 2 | 36 (36) | 71.94% | 70.16% | 88.61% | -16.67 (-25.33 to -8.65) |
| L144 | 1 | 36 (36) | 94.07% | 96.69% | 92.29% | +1.79 (-2.59 to +6.62) |
| N193 | 1 | 13 (13) | 23.59% | 1.22% | 5.76% | +17.83 (+13.72 to +21.80) |
| L145 | 2 | 16 (16) | 83.48% | 95.66% | 89.60% | -6.11 (-19.34 to +4.14) |
| N194 | 1 | 26 (21) | 9.77% | 2.04% | not paired |  |
| N195 | 1 | 10 (10) | 48.29% | 14.56% | not paired |  |
| N196 | 1 | 35 (3) | 0.30% | 0.19% | not paired |  |
| N198 | 1 | 13 (1) | 0.02% | 0.00% | not paired |  |
| N197 | 2 | 36 (36) | 96.29% | 81.79% | not paired |  |
| L146 | 1 | 25 (25) | 98.19% | 98.57% | not paired |  |
| L147 | 2 | 11 (11) | 46.62% | 58.71% | 64.11% | -17.49 (-39.29 to +7.95) |
| N200 | 1 | 30 (26) | 1.27% | 0.95% | not paired |  |
| N199 | 1 | 10 (10) | 89.77% | 71.43% | not paired |  |
| L148 | 2 | 12 (12) | 83.19% | 89.13% | not paired |  |
| N201 | 1 | 35 (35) | 54.10% | 6.78% | 42.34% | +11.76 (+7.99 to +16.25) |
| N202 | 2 | 27 (27) | 27.98% | 12.16% | 31.65% | -3.67 (-12.57 to +5.40) |
| N203 | 2 | 24 (24) | 36.64% | 15.24% | 29.84% | +6.80 (-0.83 to +14.26) |
| N204 | 2 | 16 (16) | 65.36% | 29.98% | 52.24% | +13.11 (-1.68 to +28.63) |
| N207 | 2 | 10 (10) | 9.44% | 2.46% | 9.34% | +0.11 (-1.77 to +1.97) |
| N205 | 1 | 30 (30) | 95.52% | 88.06% | 85.92% | +9.60 (+6.58 to +15.04) |
| L149 | 1 | 40 (40) | 91.36% | 57.71% | not paired |  |
| N206 | 2 | 15 (15) | 48.42% | 30.82% | 21.24% | +27.18 (+21.64 to +32.95) |
| L150 | 2 | 18 (18) | 61.58% | 77.02% | not paired |  |
| N208 | 2 | 10 (10) | 12.81% | 23.82% | not paired |  |
| N209 | 2 | 35 (35) | 36.68% | 2.66% | not paired |  |
| N210 | 1 | 20 (20) | 21.52% | 13.78% | not paired |  |
| N211 | 2 | 13 (13) | 67.27% | 43.49% | not paired |  |
| N212 | 1 | 32 (7) | 0.02% | 0.00% | not paired |  |
| L151 | 1 | 13 (13) | 85.18% | 57.61% | not paired |  |
| N213 | 1 | 11 (11) | 4.03% | 0.00% | not paired |  |
| N214 | 2 | 12 (12) | 10.29% | 4.15% | not paired |  |
| L152 | 2 | 16 (16) | 52.36% | 95.21% | not paired |  |
| L153 | 1 | 40 (40) | 39.69% | 17.85% | not paired |  |
| N215 | 1 | 15 (9) | 0.27% | 0.00% | not paired |  |
| N217 | 1 | 20 (20) | 93.70% | 74.31% | not paired |  |
| N216 | 1 | 40 (39) | 3.10% | 0.00% | not paired |  |
| N218 | 1 | 25 (21) | 1.74% | 0.00% | not paired |  |
| N219 | 2 | 15 (15) | 25.25% | 7.75% | not paired |  |
| N220 | 1 | 12 (12) | 15.38% | 0.00% | not paired |  |
| N221 | 1 | 25 (25) | 14.49% | 0.00% | not paired |  |
| N222 | 2 | 30 (30) | 28.50% | 9.17% | not paired |  |

[Aggregate scores, settings and comparator files](ext-vision-20261224.json). [Runner](../../scripts/segbench/corpus/ext_vision_sweep.py).

## Measurement card

- **Truth.** Pinned external human references, Tier 1 or Tier 2 as listed (`gt_review.json`). No model authored or corrected them. Each score records the fingerprint of its reviewed draw.
- **Selection.** Every frozen extension stratum that had no Apple Vision result, whole draws only. Skipped for missing hash-verified inputs: none. Images and references matched their registered SHA-256.
- **Comparison.** Accurate whole-page recognition, language correction, automatic language detection. PaddleOCR used its recorded Colab T4 runs on the same image bytes, scored by the same extension scorer; a pair is shown only where the cached receipts reproduce the published mean.
- **Noise.** Vision ran once. Intervals resample paired pages 10,000 times (seed 52) within a stratum; they are not corrected for the number of strata compared.
- **Speed.** Not measured. The run shared the Mac with other work; the per-stratum wall times in the JSON are not reader speed.
- **Scope.** Whole-page text only. A low score can reflect reading order or transcription convention as well as character recognition. No layout or per-language breakdown within a stratum.
