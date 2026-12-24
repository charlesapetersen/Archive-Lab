# 2026-12-24: score mc130 PaddleOCR (8 strata), N209 Indic-OCR and N182 Coptic Calamari

Offline, `$0`, `ext_colab_score.py` (frozen manifest rows and image/reference hashes checked). Jobs `77b133`, `4e04f8`, `75e68c`.

- **mc130** (185 pages, 162 ok, 23 cap, 0 error): strict NES L146 98.13%, N197 97.24% (Tier 2), N199 62.39%,
  N196 33.23%, N194 29.34% (9 cap), N195 25.83% (3 cap), N198 22.87%, N200 14.21%. Others Tier 1.
- **N209** Indic-OCR 0.9B (35 pages, 11 cap, Tier 2): strict NES 12.57% (7.27–18.44%), non-cap 18.12%.
- **N182** CopticScriptorium Calamari (17 pages, 0 cap): strict NES 5.91% (3.78–8.14%); a Coptic-trained reader on Old Nubian, a cross-language comparison.

The published `ArchiveOCRBench` copy is behind.
