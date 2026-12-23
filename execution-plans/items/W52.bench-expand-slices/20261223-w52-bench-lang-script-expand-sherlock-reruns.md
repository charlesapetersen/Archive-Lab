# Sherlock reruns for BANDIT OCR and OvisOCR3

The three previously imported packs from Sherlock L40S job `56851176`
contain 440 terminal replies across 15 frozen extension strata. Each
reply matched its staged page ID, stratum, image SHA-256, and the copy
imported from the rerun. The offline scorer rechecks each staged row
against the tracked manifest and looks up the frozen image and reference by
hash. The same 40 N9 image and reference pairs were used in the earlier
PaddleOCR T4 comparison, which scored 31.43% mean normalized edit similarity
with 23 capped replies.

| Imported pack | Candidate | Pages | Normal | Capped | Errors |
| --- | --- | ---: | ---: | ---: | ---: |
| `b204b-spec-bandit-n9-20261220` | `bandit-ocr` | 40 | 29 | 11 | 0 |
| `mc54-ov-r400-20261221` | `ovisocr3` | 218 | 126 | 83 | 9 |
| `l75-l77-n107-n108-n110-n111-n112-ovis-r300-20261222` | `ovisocr3` | 182 | 101 | 81 | 0 |

The original run ledger records that the rerun disabled the pilot gate
so it could retain terminal responses for every page. Score this as an
all-page result including capped and failed replies. The rerun used the
pinned BANDIT weights with a processor compatibility patch and native
OvisOCR3. Both runners used an 8,192-token generation cap. The nine
blank OvisOCR3 errors occurred on N96 (three) and N101 (six). The
Sherlock ledger attributes them to prompts exceeding the 16,384-token
context. The imported per-page records carry the error status with an
empty error-message field.

For reproduction, run
[`ext_colab_score.py`](../../../ArchiveProcessor/scripts/segbench/colab/ext_colab_score.py)
on each named pack and candidate with `--platform Sherlock --gpu L40S` and
point `--artifact-dir` at the private imported results directory. The
work-directory defaults select the original staged manifests. The runtime
label reflects the machine that read the pages. BANDIT appears with the
other open-weight readers on the public map. The source images, references
and raw replies stay in private storage. This scoring pass involves no
new model calls, uploads, API charges or Colab units.

[Original Sherlock rerun and import ledger](../W52.sherlock-weekly-vllm-batch.md#rerun-packs-imported-owner-session-2026-12-23).

The runtime-label change passed an end-to-end check with a synthetic page.
The default Colab path and the explicit Sherlock path produced identical
scores and the expected GPU labels. ArchiveOCRBench validated its public
map and metadata for 291 strata. The three measured packs await offline
scoring under the shared memory lock.

The memory lock stayed occupied through this slice. Offline scoring did
not start and the queue entry remains open. Resume with the three packs
above, then publish their aggregate JSON and measurement cards together.

## Scored on 2026-12-23

The next slice ran the canonical offline scorer under the shared memory
lock. All 15 scores use the complete frozen strata. The scorer checked the
staged manifests against the tracked manifest, verified the local scan and
reference hashes, and bound replies to their frozen page IDs and image
hashes. The strict scores include all 175 capped and nine failed replies.

| Pack | Strata | Strict mean normalized edit similarity | Measurement card |
| --- | ---: | --- | --- |
| BANDIT OCR | 1 | N9 24.05% (95% CI 19.92%–28.28%) | [BANDIT on N9](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-b204b-spec-bandit-n9-20261220-sherlock.md) |
| OvisOCR3 mc54 | 7 | 2.19% (N101) to 98.24% (L27) | [OvisOCR3 mc54](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc54-ov-r400-20261221-sherlock.md) |
| OvisOCR3 L75–N112 | 7 | 3.06% (N108) to 62.11% (N111) | [OvisOCR3 L75–N112](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-l75-l77-n107-n108-n110-n111-n112-ovis-r300-20261222-sherlock.md) |

On the matched N9 draw, BANDIT averaged 7.38 percentage points lower
than [PaddleOCR-VL-1.6](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-b172-paddle-n9-n16-20261220.md)
on strict normalized edit similarity. It had 12 fewer capped replies
and higher word F1 (41.48% vs. 36.00%). This one draw gives mixed
evidence for changing the reader roster. N101 lost six replies to errors
and capped its other 15. N108 hit the output limit on 38 of 40 pages.

Kept the private inputs and imported replies for reproduction. No new
inference, upload or spend was needed for scoring. Other previously
imported Sherlock packs remain in the standing scoring backlog.
