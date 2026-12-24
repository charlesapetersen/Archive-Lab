# Click-Through Download Triage Summary

Generated: `2026-12-24` by `ArchiveProcessor/scripts/segbench/corpus/triage_clickthroughs.py`.

## Counts by Bucket

| Bucket | Count | Action |
|---|---:|---|
| `already_frozen` | 1 | Synced JSON `status` → `"frozen"` + `frozen_stratum` |
| `ready` | 21 | Immediately extractable (scans + target-script text present) — queue for regional freeze workers |
| `needs_pair` | 2 | Missing either ≥10 photographic plates/scans OR clean Unicode target-script text (check legacy font / pair edition) |
| `drop` | 0 | Unsuitable (<10-page floor, empty/corrupt, or transliteration-only without plates) |
| **Total triaged** | **24** | |

## Already Frozen (Status Synced) (1)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `en-eebo-a54618-dublin-bills-1683` | English (Latin, 1683 tabular print on microfilm) | L83 | Already frozen as L83 (20 pp. in manifest); manifest L83 (eebo-tcp-a17158-bullein-1564) matches tokens [eebo, london, william]. |

## Ready for Immediate Extraction (21)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `aramaic-qumran-handbook-57106` | Aramaic / Hebrew (Hebrew square script, Dead Sea Scrolls) | arc-hw-qumran-scrolls (Tier 1.a Hebrew/Aramaic — depth expansion) | Scans/plates and target-script text present: 1 files (41.0 MB), 477 PDF pp. (230 pp. w/ 370 imgs), 0 img files, 1,229,834 text chars [Latin 98% (1,021,662), Hebrew 2% (17,154), Greek 0% (139)]. |
| `east-se-asia-vernacular-han-nom-smc-dg` | Chinese / Vietnamese Chữ Nôm / Sawndip (Han/Nôm script) | vi-hw-nom-cursive / zh-hw-xingshu (multi-source) | Scans/plates and target-script text present: 1 files (20.2 MB), 354 PDF pp. (65 pp. w/ 2376 imgs), 0 img files, 647,633 text chars [Latin 99% (582,240), Han 1% (7,790), Kana 0% (106)]. |
| `en-eebo-a24240-mariners-almanack-1681` | English (Latin, 1681 tabular almanac on microfilm) | en-type-17c-almanac-tables (17c nautical/calendar tables on microfilm) | Scans/plates and target-script text present: 2 files (2.8 MB), 28 PDF pp. (28 pp. w/ 28 imgs), 0 img files, 67,096 text chars [Latin 100% (60,086)]. |
| `en-si-freedmens-bureau-forms-64160` | English (Latin, 1865–1872 handwritten forms on microfilm) | en-hw-19c-forms-microfilm (19c handwritten tabular forms on microfilm) | Scans/plates and target-script text present: 22 files (19.2 MB), 175 PDF pp. (124 pp. w/ 124 imgs), 21 img files, 118,865 text chars [Latin 100% (87,873)]. |
| `fr-eebo-a21224-discours-1594` | French (Latin, 1594 early modern print) | fr-type-16c-print (Tier 1.a French — depth expansion) | Scans/plates and target-script text present: 2 files (2.1 MB), 16 PDF pp. (16 pp. w/ 16 imgs), 0 img files, 37,924 text chars [Latin 100% (36,136)]. |
| `fr-huygens-vangogh-french-letters` | French (Latin, 1888 Arles handwritten letters) | fr-hw-19c-cursive (depth expansion) | Scans/plates and target-script text present: 42 files (12.9 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 30 img files, 1,694,627 text chars [Latin 100% (1,105,752)]. |
| `greek-hieratic-demotic-plb-34861` | Greek (Greek papyri) & Coptic (Coptic) | el-hw-majuscule-late-ant (depth expansion) | Scans/plates and target-script text present: 1 files (37.3 MB), 422 PDF pp. (159 pp. w/ 645 imgs), 0 img files, 1,083,879 text chars [Latin 99% (903,757), Greek 1% (8,171), Coptic 0% (713)]. |
| `hebrew-euclid-elements-70281` | Medieval Hebrew (Hebrew script) & Arabic (Arabic script) | he-hw-medieval-semicursive / ar-hw-early-abbasid-book (multi-source) | Scans/plates and target-script text present: 1 files (5.6 MB), 712 PDF pp. (153 pp. w/ 174 imgs), 0 img files, 702,693 text chars [Hebrew 47% (212,768), Arabic 41% (186,319), Latin 11% (51,268)]. |
| `hebrew-scribal-practices-judean-72931` | Hebrew / Aramaic (Hebrew script, Judean Desert manuscripts) | he-hw-judean-desert-scrolls (Tier 1.a Hebrew — depth expansion) | Scans/plates and target-script text present: 1 files (18.1 MB), 678 PDF pp. (36 pp. w/ 110 imgs), 0 img files, 1,218,087 text chars [Latin 99% (1,000,014), Hebrew 1% (12,339), Greek 0% (1,268)]. |
| `hu-dhupla-kassak-a-tett` | Hungarian (Latin, 1915-1916 avant-garde printed periodical) | hu-type-20c-periodical (depth expansion) | Scans/plates and target-script text present: 46 files (21.1 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 30 img files, 68,962 text chars [Latin 100% (64,302)]. |
| `hu-dhupla-moricz-tukor-wwi` | Hungarian (Latin, 1914–1918 WWI handwritten diary) | hu-hw-20c-wwi-diary (Tier 1.b Hungarian — depth expansion) | Scans/plates and target-script text present: 32 files (20.5 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 30 img files, 247,288 text chars [Latin 100% (227,065)]. |
| `hu-dhupla-teleki-laszlo-18c` | Hungarian (Latin, 18th-century manuscript cursive) | hu-hw-early-modern | Scans/plates and target-script text present: 50 files (216.7 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 40 img files, 230,983 text chars [Latin 100% (218,789), Cyrillic 0% (2)]. |
| `it-eebo-a14168-ubaldini-1594` | Italian (Latin, 1594 Renaissance print) | it-type-15c-17c-print (Tier 1.a Italian) | Scans/plates and target-script text present: 2 files (4.8 MB), 24 PDF pp. (24 pp. w/ 24 imgs), 0 img files, 52,845 text chars [Latin 100% (49,974)]. |
| `la-eebo-a03836-hume-1605` | Latin (Latin, 1605 early modern print) | la-type-em-print (Tier 1.a Latin — depth expansion) | Scans/plates and target-script text present: 2 files (1.8 MB), 15 PDF pp. (15 pp. w/ 15 imgs), 0 img files, 55,341 text chars [Latin 100% (52,073)]. |
| `nl-huygens-vangogh-dutch-letters` | Dutch (Latin, 1872-1886 handwritten letters) | nl-hw-19c-cursive (depth expansion) | Scans/plates and target-script text present: 35 files (11.7 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 22 img files, 2,142,798 text chars [Latin 100% (1,371,915)]. |
| `oceania-kusaiean-lee-1976` | Kosraean (Latin) with English definitions | unassigned | Scans/plates and target-script text present: 1 files (20.7 MB), 340 PDF pp. (80 pp. w/ 240 imgs), 0 img files, 781,603 text chars [Latin 100% (689,839)]. |
| `sco-eebo-a07656-montgomerie-1597` | Older Scots (Latin, 1597 early modern print) | sco-type-16c-print (Tier 3 Germanic / Older Scots) | Scans/plates and target-script text present: 2 files (57.6 MB), 17 PDF pp. (17 pp. w/ 17 imgs), 0 img files, 27,086 text chars [Latin 100% (25,671)]. |
| `syriac-abdiso-gazarta-72262` | Classical Syriac (Syriac script) | syc-hw-serto-west (unassigned) | Scans/plates and target-script text present: 1 files (7.9 MB), 311 PDF pp. (14 pp. w/ 16 imgs), 0 img files, 516,015 text chars [Latin 91% (391,012), Syriac 6% (24,610), Han 2% (8,917)]. |
| `tenek-quiros-1711-hurch` | Tének (Huastec) / Spanish (Latin) | unassigned | Scans/plates and target-script text present: 1 files (33.9 MB), 254 PDF pp. (252 pp. w/ 252 imgs), 0 img files, 235,319 text chars [Latin 100% (204,747)]. |
| `xinka-zeeje-rogers` | Xinka and Spanish (Latin) | Tier 3 Americas colonial bilingual handwriting | Scans/plates and target-script text present: 2 files (21.7 MB), 66 PDF pp. (20 pp. w/ 20 imgs), 0 img files, 94,149 text chars [Latin 100% (88,217), Modifier 0% (7), Superscript 0% (1)]. |
| `yucatec-xiu-bolles` | Yucatec Maya (Latin) | unassigned | Scans/plates and target-script text present: 2 files (34.0 MB), 332 PDF pp. (80 pp. w/ 182 imgs), 0 img files, 600,463 text chars [Latin 100% (545,185), Greek 0% (13)]. |

## Needs Pair (Scans-Only, Text-Only, or Legacy Font) (2)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `africa-isixit-isigidimi-sama-xosa` | isiXhosa (Latin) | new (Southern Africa / 1870s isiXhosa Lovedale newspaper print) | Scan-only or minimal text layer (0 target chars); needs paired digital transcript: 41 files (21.3 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 40 img files, 0 text chars [none]. |
| `syriac-hatch-dated-mss-1946` | Syriac (Estrangela, Serto / West Syriac, East Syriac / Nestorian, Melkite) | unassigned | Has >=10 scan/plate pages but 0 Unicode target-script chars (legacy font or transliteration-only; needs Unicode transcript pair or drop): 1 files (631.2 MB), 500 PDF pp. (500 pp. w/ 1363 imgs), 0 img files, 368,106 text chars [Latin 97% (299,906), Halfwidth 2% (4,759), Fullwidth 1% (3,732)]. |

## Drop Candidates (<10 Pages or Unsuitable) (0)

_None._
