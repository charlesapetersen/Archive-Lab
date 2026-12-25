# 2026-12-24: Score mc147 & n237-n251 Indic, hold QARI N201/N206, queue mc148/mc149/mc150

Offline scoring, `$0`. Standing item stays open.

- **Scored `mc147-paddle-r100-auto-20261224`** (`0fc718`, `rc=0`, T4, 144p, 0.44 CU / 0.31 h): `L156` 94.63%, `L157` 46.63% (2 cap), `N244` 97.76%, `N245` 1.73% (11/11 cap), `N251` 59.24% (1 cap), `N255` 93.53%, `N257` 1.42% (11/14 cap), `N259` 37.34% (2 cap). Card: `ext-mc147-paddle-r100-auto-20261224.md`.
- **Scored `n237-n251-indic-r200-20261224`** (`47f841`, `rc=0`, T4, 45p, 0.11 CU / 0.124 h): `N237` 78.97% (0 cap, WF1 48.62%), `N251` 46.19% (4 cap, WF1 40.03%; non-cap NES 54.66%). Card: `ext-n237-n251-indic-r200-20261224.md`.
- **QARI `mc141-qari-r200-20261224`** (`7616fe`, `rc=1`, 1.41 CU / 0.83 h) failed pilot 1/3: `N205` passed (`ok stop`, 549 tokens), while `N201` (`nezam-0030`) and `N206` (`ettelaat-13050527-1`) looped HTML to the 8192-token cap. Added `N201` and `N206` to `SPECIALIST_PILOT_HOLDS` in `ext_colab_batch.py`. (`test_ext_colab_batch_plan.py` + `test_ext_colab_autoqueue.py`: 22/22 pass.)
- **Queued:**
  - `mc148-paddle-r100-auto-20261224` (`autoqueue --apply`, `p3 r100`, T4-std): 163p (`L160,L162,L163,L159,L161,N260,N262,N263`).
  - `mc149-qari-r200-20261224c` (`cc20e8`, `p3 r200`, T4-hm, fb L4): 91p (`N205,N264,N267,N270`; pilot on `N264:0, N267:0, N270:0`).
  - `mc150-sinhala-pali-r200-20261224c` (`95dd8f`, `p3 r200`, L4, fb T4-hm): 30p (`N266` held-out BJT test split).
- Note: `ArchiveOCRBench` generated copy is behind until next `rebuild_generated.py` publish commit.
