# Score the Surya Ethiopic specialist on N14, N41 and N67

Scored 100 verified replies from `b206b-surya-ethi-20261221` offline (`ext_colab_score.py`, torch-env). No errors or capped replies. Strict NES: N14 19.69%, N41 18.89%, N67 19.78%; word F1 under 0.4%. The replies are Ethiopic script that repeats stock phrases. The published copy of ArchiveOCRBench is behind. No spend.

[Measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-b206b-surya-ethi-20261221.md).

## Two other finished jobs still unhandled

- `b205b-urdu-n10-20261221` (`3fa5bb`): pilot failed out of memory on T4 High-RAM (single allocations of 24 to 270 GB), 0 of 40 pages. The runner (`peft_vlm_ocr_ext_run.py`) only enlarges small images; it needs a long-edge cap before a new submission.
- `mc95-qari-ms2800-r200-20261222` (`7848c8`): the remote step timed out after 3,720 s under `--max-wall-s 3600`, with 67 of 142 pages saved. Resubmitted as `915301` to resume (`--upload-results`, 10,800 s).
