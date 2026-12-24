# 2026-12-24: hold QARI-OCR on N195

The planner offered `qari-ocr-v03-2b` on N195, but its freeze record keeps Arabic and Genizah specialists with
incomplete training inventories out of independent scoring until the ten PGP shelfmarks are cleared. Added
`('N195', 'qari-ocr-v03-2b')` to `COLAB_EXPOSURE_HOLDS`; the 22 planner and autoqueue tests pass.

Also ran `autoqueue --apply`: nothing submitted (N194 and N195, 36 pages, wait for more pages or age).
No finished result was waiting to be scored; `mc127` (`46f6ad`) had only just loaded its model. $0, no CU.
