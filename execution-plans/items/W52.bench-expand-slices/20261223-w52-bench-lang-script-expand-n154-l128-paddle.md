# First PaddleOCR reads for N154, N160, N155, L126 and L128

The 72-page batch gives five frozen extension strata their first general OCR
comparison. Sharing one runtime amortizes PaddleOCR setup across Persian
Naskh (N154, 10 pages), Kazakh Cyrillic verse (N160, 30), Lycian inscriptions
(N155, 10), Gamilaraay and Darkinyung historical print (L126, 10), and
Turrubul historical print (L128, 12). Use PaddleOCR-VL-1.6 at revision
`c5630abae1d940eafe0697512a0325494b02ab42`, priority 3 rank 100 on T4
Standard with L4 fallback. The run uses existing Colab compute units and
costs zero dollars in API charges. The private Colab payload includes page
images, identifiers, configurations and runner files. Reference
transcriptions stay local. Nyingarn Kaytetye (L124) stays local under its
conditions of access.

Verified all 72 image and reference hashes against the frozen manifest in
both Models and Archive Test. The staged `n154-l128-paddle-r100-20261223`
pack holds 128,888,463 image bytes. Its candidate matches the tracked pinned
configuration, and all staged image hashes match. The pilot draws one
page each from N154, N155 and L128. The selected frozen manifest SHA-256 is
`994d4e6c5a2b98d6ac4d726f3ed8b1482470e46d6b3c9effc1dd321b8b90e35e`.

Agent Manager accepted job `2cc9b7` and then atomically replaced it and the
waiting 51-page L123/N158/N149 job `9c2419` with
`20261223-095925473-W52.bench-lang-script-expand-5b6033`. The replacement,
`mc125-paddle-r100-20261223`, contains 123 images (164,515,615 bytes) across
eight strata. Verified all staged image hashes, the exact union of both
input manifests, the pinned candidate, and the three replacement pilot
pages (L123, N158 and N149). The selected frozen manifest SHA-256 is
`fc644a692ee059528349655e822119a7f8abc5b3a8d797b80f92998880c66732`.
Both original jobs are marked consolidated. The replacement is queued.
All 13 planner tests and six extension-manifest tests passed.

When the replacement finishes, verify pilot outcomes and match the returned
page identities to the frozen manifest before scoring. Report output caps
and errors per stratum. Use the pinned Tier 2 reference disclosures for N149,
N154, N155, L126 and L128 and the Tier 1 disclosures for L123, N158 and N160.
Each new draw represents a single source cluster. Keep the staged pack and
its receipt until result collection. Leave the standing benchmark item open.
