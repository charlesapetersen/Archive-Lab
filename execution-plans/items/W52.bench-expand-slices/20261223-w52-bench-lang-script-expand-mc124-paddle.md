# Consolidate eight first PaddleOCR reads in mc124

Agent Manager atomically replaced jobs ending `78bcd7` and `cfa009` with
`20261223-093803638-W52.bench-lang-script-expand-36d410` for
`mc124-paddle-r100-20261223`. The replacement covers 156 frozen pages
(169,108,559 image bytes) across L114, N146, L118, N150, L115, N147, L121
and N152. One T4 Standard runtime with L4 fallback shares model startup
across the eight strata. Priority 3 and rank 100 carry over. The pack uses
existing Colab compute units and incurs $0 in API charges.

Verified all 156 staged image hashes against the frozen manifest and the
exact union of the two source packs. Verified three distinct pilot strata,
the unchanged PaddleOCR-VL-1.6 revision `c5630abae1d940eafe0697512a0325494b02ab42`
and image-only manifests. The reference transcriptions stay local. The
staged manifest SHA-256 is
`48a752a069297e5c4d330292d92a938ffdfad813ab172156b461f90b899ebaf9`.

Both source jobs are recorded as consolidated. The replacement was queued
when checked. Collect only the replacement results, verify the pilot and
each terminal reply against the frozen page identities, then score locally.
The next planned PaddleOCR batch covers L117, N153, N156, N159, L124 and
L127 (135 pages). The Coptic cache-fix job ending `c44173` is also pending.
