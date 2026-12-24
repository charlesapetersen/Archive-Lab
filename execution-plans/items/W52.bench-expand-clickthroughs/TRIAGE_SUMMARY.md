# Click-Through Download Triage Summary

Generated: `2026-12-24` by `ArchiveProcessor/scripts/segbench/corpus/triage_clickthroughs.py`.

## Counts by Bucket

| Bucket | Count | Action |
|---|---:|---|
| `already_frozen` | 2 | Synced JSON `status` → `"frozen"` + `frozen_stratum` |
| `ready` | 8 | Immediately extractable (scans + target-script text present) — queue for regional freeze workers |
| `needs_pair` | 2 | Missing either ≥10 photographic plates/scans OR clean Unicode target-script text (check legacy font / pair edition) |
| `drop` | 0 | Unsuitable (<10-page floor, empty/corrupt, or transliteration-only without plates) |
| **Total triaged** | **12** | |

## Already Frozen (Status Synced) (2)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `ko-aks-choseo-joseon-letters` | Korean Hanja, semi-cursive and cursive (Hani) | N229 | Already frozen as N229 (23 pp. in manifest); manifest N229 (ko-aks-eongan) matches tokens [academy, database, korean, studies]. |
| `western-nahuatl-yanez-rosales` | Colonial Nahuatl (Latin) | L139 | Already frozen as L139 (10 pp. in manifest); manifest L139 shares exact URL (www.researchgate.net/publication/370899732_escribiendo_desde_el_occidente_colonial). |

## Ready for Immediate Extraction (8)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `africa-isixit-isigidimi-sama-xosa` | isiXhosa (Latin) | new (Southern Africa / 1870s isiXhosa Lovedale newspaper print) | Scans/plates and target-script text present: 41 files (21.3 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 40 img files, 6,916 text chars [Latin 100% (3,495)]. |
| `americas-ailla-ocr` | Chuj (cac, Latin) & Sharanahua (mcd, Latin) — also Mam (mam), Tzeltal (tzh), Zoque (zoh), Miskito (miq), Quechua (quh/quch) | TBD | Scans/plates and target-script text present: 8 files (97.3 MB), 2600 PDF pp. (127 pp. w/ 127 imgs), 0 img files, 2,087,677 text chars [Latin 100% (1,655,073), Greek 0% (10)]. |
| `hu-dhupla-kiss-moricz-correspondence` | Hungarian (Latin) | hu-hw-19c-20c-cursive | Scans/plates and target-script text present: 52 files (44.8 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 36 img files, 39,521 text chars [Latin 100% (32,651)]. |
| `hy-dulaurier-gallica-microfilm` | Armenian (hy/xcl), 19th-century cursive / notrgir-adjacent hand (Armn), scanned microfilm | hy-hw-notrgir-17c-19c | Scans/plates and target-script text present: 72 files (12.0 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 30 img files, 112,548 text chars [Armenian 100% (102,506), Latin 0% (254)]. |
| `oceania-kusaiean-lee-1976` | Kosraean (Latin) with English definitions | unassigned | Scans/plates and target-script text present: 1 files (20.7 MB), 340 PDF pp. (80 pp. w/ 240 imgs), 0 img files, 781,603 text chars [Latin 100% (689,839)]. |
| `sk-skriptor-sspt1` | Slovak, Czech, Upper Sorbian, German, Latin and Hungarian (Latin, including blackletter) | Slovak, Czech and Upper Sorbian historical print (open ground truth) | Scans/plates and target-script text present: 3 files (830.3 MB), 484 PDF pp. (483 pp. w/ 483 imgs), 0 img files, 1,208,188 text chars [Latin 100% (1,087,021)]. |
| `tenek-quiros-1711-hurch` | Tének (Huastec) / Spanish (Latin) | unassigned | Scans/plates and target-script text present: 1 files (33.9 MB), 254 PDF pp. (252 pp. w/ 252 imgs), 0 img files, 235,319 text chars [Latin 100% (204,747)]. |
| `yucatec-xiu-bolles` | Yucatec Maya (Latin) | unassigned | Scans/plates and target-script text present: 1 files (1.2 MB), 183 PDF pp. (21 pp. w/ 22 imgs), 0 img files, 381,045 text chars [Latin 100% (339,403)]. |

## Needs Pair (Scans-Only, Text-Only, or Legacy Font) (2)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `syriac-hatch-dated-mss-1946` | Syriac (Estrangela, Serto / West Syriac, East Syriac / Nestorian, Melkite) | unassigned | Has >=10 scan/plate pages but 0 Unicode target-script chars (legacy font or transliteration-only; needs Unicode transcript pair or drop): 1 files (631.2 MB), 500 PDF pp. (500 pp. w/ 1363 imgs), 0 img files, 368,106 text chars [Latin 97% (299,906), Halfwidth 2% (4,759), Fullwidth 1% (3,732)]. |
| `xinka-zeeje-rogers` | Xinka and Spanish (Latin) | Tier 3 Americas colonial bilingual handwriting | Scan-only or minimal text layer (0 target chars); needs paired digital transcript: 1 files (20.6 MB), 16 PDF pp. (16 pp. w/ 16 imgs), 0 img files, 0 text chars [none]. |

## Drop Candidates (<10 Pages or Unsuitable) (0)

_None._
