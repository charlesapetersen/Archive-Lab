# OvisOCR3 on Caroline Minuscule Latin manuscripts

Scored the complete N58 stratum from the saved `mc44-ov-r300-20261221` snapshot. Verified 40 staged scan hashes, matched each saved reply to its frozen page and checked all local reference hashes using the established offline scorer. The scored fingerprint matches PaddleOCR-VL-1.6 on the same draw.

OvisOCR3 returned text for 40/40 pages, with 21 output-limit caps and zero page errors. Mean normalized edit similarity was 34.93% (95% interval 27.06%–43.16%) and word F1 was 10.37%. The [measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc44-ov-r300-20261221-n58.md) records the pinned reader settings and matched PaddleOCR comparison. Offline scoring used zero additional Colab units and $0 in API charges.

Job `20261221-182031371-W52.bench-lang-script-expand-5c0c23` ended during Travel mode. The retained snapshot also has 25/40 N62, 1/40 L17, 1/40 N89 and 0/40 N45 replies. Before resuming, check live reader coverage for those four strata and reuse the saved replies where matching. Keep the staged pack, snapshot and frozen inputs for resumption and reproduction.
