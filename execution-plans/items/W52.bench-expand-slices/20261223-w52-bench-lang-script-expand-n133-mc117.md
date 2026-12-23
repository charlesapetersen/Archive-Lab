# Queue the N133 PaddleOCR read (`mc117`)

`N133` (19p Bulgarian Pop Punčov Sbornik 1796, frozen `1fe00b73f`) was the only frozen stratum with no
non-Sherlock Colab read. Built `n133-paddle-r100-20261223` (`paddle-vl16`, candidates `fb0e9c8f...`, 2.7 MB,
job `20261223-033415926-W52.bench-lang-script-expand-9a1199`) and consolidated it with the waiting 138p pack
into **`mc117-paddle-r100-20261223`** (157p, 444.2 MB, job `20261223-033433148-W52.bench-lang-script-expand-d5be59`,
p3 r100, `T4:standard`, fallback `L4`).

`ext_colab_batch.py plan --batches --limit 2000` then shows no non-vLLM entries across 232 active strata
(pilot holds `N38` Sinhala Pali and `N40` Qari remain). Queue: 1 running / 30 queued. No finished job needed
collecting. Reader scores are pending. Cost: $0 API spend (Colab subscription units only).
