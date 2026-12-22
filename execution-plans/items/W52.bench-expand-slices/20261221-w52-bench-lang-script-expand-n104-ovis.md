# OvisOCR3 on 1865 Slovenian print

Colab job `20261221-211659289-W52.bench-lang-script-expand-e7a1a3` completed pack `b233-ov-n104-20261221` on T4 High-RAM. All three pilot pages passed. The full run returned text for all 23 pages, with zero output-limit caps or runtime errors. The launcher recovered the complete pack after a connection loss.

Offline scoring matched each result to its frozen image and human-proofread reference by SHA-256. The first local-scale score for N104 was **98.28%** mean normalized edit similarity (95% CI 97.85%–98.65%) and **94.49%** word F1 (95% CI 93.47%–95.47%). The reference is Tier 2 because it has one proofreader. The result covers this volume and settings. Keep the pack and its private scoring artifacts for reproducibility. This scoring step used $0 in API spend. [Measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-b233-ov-n104-20261221.md).

PaddleOCR-VL-1.6 and LightOnOCR-3-4B comparisons were already queued. The standing item remains open.
