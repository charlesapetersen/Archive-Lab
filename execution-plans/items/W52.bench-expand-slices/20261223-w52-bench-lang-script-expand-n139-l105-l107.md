# Queue N139, L105, L106 and L107 non-vLLM Colab reads

Queued PaddleOCR-VL-1.6 for `N139`, `L105`, `L106` and `L107` (108p, job ending `fa016a`) and Qari-OCR for `N139`
(consolidated with `N122`, `N124`, `N127`, `N128`; 77p, job ending `2fea71`). Afterwards no active stratum lacks a
PaddleOCR score or queued read, and 30 running or queued jobs hold 133 `(reader, stratum)` pairs with no duplicates.
Both finished jobs (mc75, mc105) were already scored. Reader scores are pending. `$0` API spend (Colab units only).

`plan --batches` rotates each unread stratum among three core readers, two of them Sherlock-lane, so filtering its
output for non-Sherlock rows misses strata (L106 and L107 appeared only after other strata were queued). To find
unqueued PaddleOCR reads, compare the manifest strata with `extension_manifest.read_scores` and
`_load_inflight_pairs()` directly.
