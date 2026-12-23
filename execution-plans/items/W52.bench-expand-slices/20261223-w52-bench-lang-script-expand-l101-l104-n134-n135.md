# Queue L101–L104 and N134/N135 non-vLLM Colab reads

Queued first reads for strata that had no non-Sherlock Colab job: PaddleOCR-VL-1.6 on `L101`, `L102`, `L103`,
`L104`, `N134`, `N135` (with the waiting `N132` pack, 138p, 441.7 MB, one consolidated r100 job), Coptic
Calamari on `N134` (merged into `mc97`'s successor, 77p) and Honkoku on `L103` (merged with `E13,E18,N7`,
139p). Sherlock-lane vLLM families stayed off Colab (owner, 2026-12-22).

`plan --batches` hides rows past its default `--limit 25`, so new rows appear as others are queued. Use
`--limit 2000` when checking that the backlog is empty. After these submissions it shows no non-vLLM entries
across 229 active extension strata (pilot holds `N38` Sinhala Pali and `N40` Qari remain).

Duplicate check: 27 queued packs with a readable `batch.json`, no `(stratum, reader)` pair twice. Three older
packs (`l92-n131-paddle`, `n122-n128-qari`, `b165b-paddle-l54`) have none and predate these strata.

Queue: 1 running / 29 queued. Cost: $0 API spend (Colab subscription units only).
