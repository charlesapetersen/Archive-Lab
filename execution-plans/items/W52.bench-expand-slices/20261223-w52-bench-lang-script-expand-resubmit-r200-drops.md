# Resubmit four dropped r200 Colab jobs

1. **Colab health and live run:** `colab_cli_run.py check` reported `2248.73` compute units, `1.32/hr`, and 1 active assignment. Running job `20261222-194633172-W52.bench-lang-script-expand-ec2689` (`l75-l77-n103-n112-l17-n107-n110-n30-paddle-r400-20261222`, `T4:std`, `r400`) was actively progressing (`paddle-vl16 160 / 209`, 145/212 JSON replies snapshotted: `L17` 40/40, `L75` 20/20, `L77` 20/20, `N103` 30/30, `N112` 21/21 complete; `N107` 2/20, `N110` 11/21, `N30` 1/40 remaining). Left running untouched; score all 8 strata together once it finishes.

2. **Resubmitted four dropped `r200` jobs (`p3`, `r200`, `--fallback-gpu L4`, `$0` API spend):**
   - `mc20c-qari-n81-n87-20261220` (`T4 --high-mem --upload-results`, `max_wall_s=5400`) — prior `389c92` exited `rc=1` on transient DNS failure (`Failed to resolve 'colab.research.google.com'`). Resubmitted as **`20261223-181214047-W52.bench-lang-script-expand-af642e`** to resume the remaining 26/61 pages (`N81`: 34/40 saved, `N87`: 1/21 saved).
   - `mc74-qari-n102-20261222` (`T4 --high-mem`, `max_wall_s=5400`) — prior `0f486b` exited `rc=1` on the same transient DNS failure. Resubmitted as **`20261223-181214110-W52.bench-lang-script-expand-0f5c39`** (`N102`-only Qari first read, 25p).
   - `n45-qari-max-side-2800-20261222` (`T4 --high-mem`, `max_wall_s=2700`) — prior `d7c9d5` exited `rc=1` after L4 fallback allocation was refused (22 attempts). Resubmitted as **`20261223-181214171-W52.bench-lang-script-expand-840963`** (40p).
   - `b240-coptic-calamari-cachefix-20261223` (`T4 --no-high-mem --upload-results`, `max_wall_s=14400`) — prior `c44173` ended `rc=lost` with 4 strata scored (`N26, N50, N109, N112`). Resubmitted as **`20261223-181214239-W52.bench-lang-script-expand-b52f37`** to resume the remaining 16 pages (`N116`: 15/20 saved, `N134`: 0/11 saved).

3. **Recovered worktrees checked:** `20261221-144252-wt_w52-spec-20261220-115715-fpgfkfi0` and `20261223-152023-wt_w52-score-20261223-140411-65979-wqkmtrf2` are older than subsequent `origin/main` commits (`e84b1a4f4`, `77fbca49a`); no unlanded work needed re-applying.

**Next:** Once `ec2689` finishes, score all 8 PaddleOCR strata (`L17, L75, L77, N103, N107, N110, N112, N30`). Once `b52f37` finishes, score `N116` and `N134` Coptic Calamari strata.
