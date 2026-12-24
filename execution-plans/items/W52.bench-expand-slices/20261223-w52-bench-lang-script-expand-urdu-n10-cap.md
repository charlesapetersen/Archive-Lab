# Cap page size for the Urdu Nastaliq specialist (N10)

The `b205b` pilot ran out of memory on T4 High-RAM; N10 scans reach 5103×6976 px and `peft_vlm_ocr_ext_run.py` only enlarged small images. The runner now accepts `max_long_edge` (2048 for this reader), shrinks larger pages and records the cap in the run settings. 8 runner tests pass.

Rebuilt the pack as `b205c-urdu-n10-20261223` (same 40 images and pilot pages; image hashes rechecked) and queued job `154456` (p3, r200, T4 High-RAM, L4 fallback). Pilot and scores are pending; score from the `W52.bench-lang-script-expand-b205c-urdu-n10-20261223` work folder and disclose the 2048 px cap on the card. No spend.
