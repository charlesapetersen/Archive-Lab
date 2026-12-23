# Recovery of failed and cancelled extension jobs

Collection check first: every complete saved reply set (20 pages or more per stratum) already has a score, apart from the withdrawn N70. No new scores.

Nine jobs queued at priority 3 for pages that no queued or running job covered. Ranks match the originals.

| Job | Pack | Original end | Saved replies reused | Missing |
| --- | --- | --- | --- | --- |
| `7a3a3c` | `mc29-ov-r300-20261220` | connection lost | none | L38, N16, N34, N94, L14 |
| `7f56d7` | `b202d-ov-l59-20261220` | job lost | none | L59 |
| `c17768` | `mc38-paddle-r300-20261220` | job lost, T4 allocation refused | yes | N97 (21), N99 (40) |
| `1d099c` | `mc41-lo-r100-20261221` | connection lost | yes | N33, N95, N100 |
| `17b9d7` | `mc44-ov-r300-20261221` | Travel-mode stop | yes | N62, L17, N89, N45 |
| `f6ac4c` | `mc01c-lo-n63-n77-n78-20261221` | Travel-mode stop | yes | N63, N77, N78 |
| `389c92` | `mc20c-qari-n81-n87-20261220` | connection lost | yes | N81 (6), N87 (20) |
| `c11637` | `b209e-calamari-fix-20261221` | connection lost | yes | N26, N50 (pilots passed) |
| `0f486b` | `mc74-qari-n102-20261222` (new, N102 only) | split from `mc65` | none | N102 (25) |

Not resubmitted:

- `mc65` (N45 + N102): it stops on N45 prompts longer than the 16,384-token limit. N45 has its own 2,800-pixel retry pack; N102 is now `mc74`.
- `mc23b` (N40 Qari, repetition penalty 1.05): the pilot answered 0 of 3 pages. Do not resubmit these settings.

Next: collect and score the jobs above as they finish, using the saved-reply offline scorer.
