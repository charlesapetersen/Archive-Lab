# ArchiveOCRBench Coverage Plan Overview (Horizon: 2027-01-15)

Readable companion to [`bench_coverage_plan.json`](bench_coverage_plan.json). Re-evaluates all **152 active strata** (15 baseline + 137 extension) from first principles under the owner-approved **70% Tier 1 / 15% Tier 2 / 15% Tier 3** effort split ([`execution-plans/bench-expand-goals-plan.md`](../../execution-plans/bench-expand-goals-plan.md)).

- **Primary material axis:** Handwriting vs. Type (books, newspapers, typescripts all count as Type; no box-ticking all three).
- **Rollover order:** `1.a → 1.b → 2 → 3` (stop adding strata to completed Tier 1.a languages and roll capacity forward).
- **Hard-script stop rule:** when a script/hand is demonstrably hard (e.g. Greek papyri, Arabic papyrus/Genizah, Edo kuzushiji, degraded 1960s Indonesian newspaper), stop adding redundant strata just to prove it is hard.
- **Exclusions:** ledgers/forms/tables deferred to 2.0 (legacy `L4` baseline retained only); `W52.bench-expand-showcase` deferred behind `W50.v2-release`; `N70` withdrawn.
- **Live status & next-slot selection:** `python3 ArchiveProcessor/scripts/segbench/corpus/bench_progress.py --summary`

## Tier 1.a — Core Major Scholarly Languages (18)

| Language | Scripts | Covered / Total Slots | Hard Stop | Open Gaps |
|---|---|---|---|---|
| English | Latn | 7/7 | No | Complete |
| German | Latn | 5/6 | No | 19c–20c Fraktur newspaper (multi-column) |
| French | Latn | 4/5 | No | 16c–18c French archival handwriting (secrétaire/bâtarde) |
| Spanish | Latn | 3/4 | No | 16c–17c Golden Age printed book (long-s/ligatures) |
| Italian | Latn | 2/4 | No | 19c Italian newspaper or pre-unification print; 19c Italian private correspondence/diaries |
| Latin | Latn | 4/5 | No | Late antique uncial / half-uncial Latin MS |
| Greek (Ancient / Byzantine / Modern) | Grek | 3/4 | Yes | 20c Modern Greek newspaper (Katharevousa/Demotic) |
| Russian | Cyrl, Cyrs | 3/5 | No | 19c–early 20c Russian civil cursive letters; Post-1918 Soviet-era degraded print/typescript |
| Arabic | Arab | 6/7 | Yes | 19c Bulaq / lithographed Arabic print |
| Hebrew (+ Aramaic / Judaeo-Arabic) | Hebr | 4/5 | No | Early modern / 19c Rashi script commentary print |
| Chinese (Classical / Modern) | Hans, Hant, Hani | 3/5 | No | Ming/Qing woodblock classical Chinese (xylograph); Qing/Republican semi-cursive Chinese manuscript/letters |
| Japanese | Jpan | 3/4 | Yes | Edo/early-Meiji woodblock print with furigana/hentaigana |
| Persian | Arab, Aran | 1/4 | No | 19c–early 20c Persian lithograph or early press; 20c printed Persian book (Naskh/Zar font); Pre-Qajar classical Nastaliq manuscript |
| Ottoman / Turkish | Arab, Latn | 1/4 | No | Ottoman Turkish Arabic-script print (pre-1928); Ottoman Turkish handwritten rika/divani manuscript; Mid-20c Turkish newspaper (Latin script) |
| Bengali | Beng | 1/3 | No | 19c–20c Bengali handwritten manuscript/letters; Early 20c Bengali newspaper/periodical |
| Sanskrit / Hindi (Devanagari) | Deva | 2/4 | No | Sanskrit Devanagari handwritten pothi manuscript; 19c–20c Hindi handwritten letters/essays |
| Portuguese | Latn | 3/3 | No | Complete |
| Dutch | Latn | 3/4 | No | 17c–18c Dutch blackletter/gothic print |

## Tier 1.b — Secondary Scholarly Traditions (21)

| Language | Subgroup | Scripts | Covered / Total Slots | Open Gaps |
|---|---|---|---|---|
| Armenian | owner_specified | Armn | 2/2 | Complete |
| Classical Syriac | owner_specified | Syrc | 0/2 | Non-scriptural Classical Syriac manuscript (chronicle/homily/grammar); 19c–20c printed Classical Syriac scholarly text |
| Tibetan | owner_specified | Tibt | 1/2 | Tibetan umé (cursive) manuscript or xylograph print |
| Urdu | owner_specified | Aran | 1/2 | 19c–20c Urdu handwritten Nastaliq letters/drafts |
| Tamil | owner_specified | Taml | 1/3 | 19c–early 20c monolingual Tamil printed book; Tamil palm-leaf manuscript (ōlai) |
| Polish | owner_specified | Latn | 2/3 | 19c–20c Polish handwritten correspondence/diaries |
| Vietnamese (Quốc ngữ & Chữ Nôm) | owner_specified | Latn, Hani | 2/3 | 20c Vietnamese handwritten letters/notes |
| Indonesian / Malay (incl. Jawi) | owner_specified | Latn, Arab | 2/3 | Early 20c clean Indonesian/Malay Latin book |
| Swahili (incl. Ajami) | owner_specified | Latn, Arab | 2/2 | Complete |
| Korean | recommended_scholarly | Kore, Hang | 1/2 | Joseon/early-20c Korean manuscript or modern Hangul book |
| Yiddish | recommended_scholarly | Hebr | 1/2 | 20c Eastern Yiddish printed book/newspaper |
| Georgian | recommended_scholarly | Geor | 0/2 | 19c–early 20c Georgian Mkhedruli printed book; Medieval/early-modern Georgian manuscript |
| Ukrainian | recommended_scholarly | Cyrl | 2/2 | Complete |
| Czech | recommended_scholarly | Latn | 1/2 | 19c Czech printed book (diacritics) or handwriting |
| Hungarian | recommended_scholarly | Latn | 1/2 | 19c–early 20c Hungarian printed book |
| Romanian | recommended_scholarly | Latn | 1/2 | Pre-1860 Romanian Cyrillic print (optional) |
| Swedish | recommended_scholarly | Latn | 2/2 | Complete |
| Danish | recommended_scholarly | Latn | 2/2 | Complete |
| Classical Ethiopic (Ge'ez) / Amharic | recommended_scholarly | Ethi | 2/3 | 20c Amharic printed book |
| Coptic | recommended_scholarly | Copt | 2/2 | Complete |
| Thai | recommended_scholarly | Thai | 1/2 | 19c–20c Thai handwritten manuscript/folding book (samut thai) |

## Tier 2 — World's 40 Largest Languages & UN National Languages

- **World's 40 Largest Languages:** 36/40 covered (target 36/40 by 2027-01-15).
- **Other UN-recognized national/official languages (not in Top 40 / Tier 1):** 10/39 covered (target 14 by 2027-01-15).

### Remaining Open Top-40 Languages

- #31 **Yoruba** (Latn, Africa) — Open: Nigerian historical Yoruba newspapers / Lagos imprints / Internet Archive
- #32 **Igbo** (Latn, Africa) — Open: Igbo archival pamphlets / British Library EAP / Internet Archive
- #38 **Uzbek** (Cyrl/Latn/Arab, Central Asia) — Open: Chagatai/early Uzbek printed books / Soviet-era Uzbek Cyrillic Wikisource
- #39 **Pashto** (Arab, Central & South Asia) — Open: Internet Archive / Library of Congress Pashto monographs

### Covered Non-Tier-1 UN National Languages

- **Finnish** (Finland) — N88
- **Norwegian** (Norway) — N56
- **Estonian** (Estonia) — N82
- **Belarusian** (Belarus) — N76
- **Croatian** (Croatia, Bosnia and Herzegovina) — N72
- **Sinhala** (Sri Lanka) — N38
- **Malagasy** (Madagascar) — L37
- **Māori** (New Zealand) — L55
- **Southern Bantu official (Zulu/Xhosa/Sotho/Tswana)** (South Africa, Lesotho, Botswana) — L17
- **Welsh (sub-national official UK)** (United Kingdom (Wales)) — N34

## Tier 3 — Smaller & Very Small World Languages (Global Breadth)

- **Active Tier 3 strata:** 25
- **Unique languages:** 21 (target 25)
- **Distinct countries/territories:** 14 (target 18)
- **Distinct scripts:** Arab, Bali, Cher, Latn, Newa
