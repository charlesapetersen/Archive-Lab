# First PaddleOCR reads for L120, N151, N157 and L125

Add 48 frozen pages to the waiting 116-page PaddleOCR batch. The new pages
cover Italian documentary cursive (L120, 10), Indo-Persian Nastaliq and
Shikasta (N151, 13), Latin Gothic textualis (N157, 14) and Samoan journal
print (L125, 11). The planned 164-page pack shares model startup and uses
the pinned PaddleOCR-VL-1.6 revision
`c5630abae1d940eafe0697512a0325494b02ab42`. Use T4 Standard with L4 fallback,
priority 3 and rank 100. The job uses existing Colab compute units and
incurs $0 in API charges. The private Colab runtime receives frozen page
images and runner files. Reference transcriptions stay on the Mac.

Verified the image and reference hashes for all 48 new pages in the
private Models store and its Archive Test mirror. The 895-page baseline
and the private validation set are outside this draw. The earlier Qari
job covers N151 with a different model and remains a separate comparison.

Agent Manager atomically replaced waiting job `fd7d20` with
`20261223-095001936-W52.bench-lang-script-expand-232a1a`. The new pack is
`l117-n159-paddle-r100-20261223c`, with 164 images (359,614,463 bytes).
Its selected frozen manifest SHA-256 is
`d7d90acb8b8289bb0a36552198b28b0dd13b5ed374db902139e955eab49d9fd0`.
The 116 carried-over rows match the prior pack exactly. Verified every
staged image hash, the pinned candidate, the three distinct pilot strata,
and the absence of other queued or running PaddleOCR jobs for these strata.
The queue showed the replacement waiting at rank 100 with L4 fallback,
and the previous job marked consolidated.

Results are pending. Collect the replacement pack, verify its pilots and
match every terminal reply against the frozen page identities before scoring.
Report the reference tiers and source exposure, including the Tier 2
reference for Samoan print. The completed result needs a measurement card
and the corresponding ArchiveOCRBench data update. The preceding mc124
batch was still waiting for GPU allocation. The planner's next PaddleOCR
batch after this replacement covers L123, N158 and N149.
