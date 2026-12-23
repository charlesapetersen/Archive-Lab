# First PaddleOCR reads for L129 and L130

Combine the two 30-page Russian print draws with the waiting 15-page Arabic
correspondence draw (N162) for PaddleOCR-VL-1.6 at revision
`c5630abae1d940eafe0697512a0325494b02ab42`. L129 and L130 cover different
historical print traditions and both use independently validated references.
The two Russian strata get their first compact OCR comparison. Combining the
three draws reuses one runtime setup while keeping one pilot per stratum.
Use priority 3, rank 100, T4 Standard and L4 fallback. The run uses existing
Colab compute units and costs zero dollars in API charges.

Verified all 75 image hashes and 75 reference hashes in each preserved input
copy. Total image payload is 27,294,098 bytes. References stay local. The
candidate file matches the waiting N162 pack byte for byte. The 895-page
baseline is outside this run.

After import, verify that all three pilots passed and match all terminal
replies to the frozen manifest. Score locally and retain capped, empty or
failed replies in the strict score.

Agent Manager queued `20261223-125433587-W52.bench-lang-script-expand-62af0d`
as `l129-l130-n162-paddle-r100-20261223`. It atomically replaced
`20261223-122829041-W52.bench-lang-script-expand-737b85`, so the 15 Arabic
pages are scheduled once. The frozen subset manifest SHA-256 is
`41198eadabe940dc0e8ec9bcab7d36d0501cf4bf9ada06b5fa4ed49f115f8e77`.
The staged candidate and all 75 staged image digests matched, and each
stratum had one distinct pilot. All 15 batch planner tests passed.
Keep the staged pack and frozen subset manifest for collection.
