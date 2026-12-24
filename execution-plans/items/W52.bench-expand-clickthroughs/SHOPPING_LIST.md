# ArchiveOCRBench Provider-Grouped Shopping List (Stanford Library, ILL, Databases & Open Hubs)

Last updated: `2026-12-23`. Unified, provider-grouped download list so the owner can batch acquisitions in 5-minute passes. Folds in **all 35 existing `"pending"` leads** (`*.json` in this directory) alongside verified high-ROI multi-stratum paleography albums, scholarly editions, and Stanford-subscribed databases targeting the highest-priority open **Tier 1.a**, **Tier 1.b**, and **Tier 2** gaps from [`ArchiveOCRBench/data/BENCH_COVERAGE_PLAN.md`](../../../ArchiveOCRBench/data/BENCH_COVERAGE_PLAN.md).

> [!IMPORTANT]
> **Pre-Download Verification Gate (every item before downloading or requesting ILL; 10-page floor updated 2026-12-23):**
> 1. **≥10 photographic plates/facsimiles** (20–40 preferred when abundant; not line drawings or text-only editions — matches `ArchiveOCR-Index v1.0`'s 10-page cluster size and lets single Stanford ILL ≤10% scan requests freeze directly),
> 2. **Original-script transcription** (no Latin-only transliterations or translations; non-scriptural Check 1 applies),
> 3. **Clean extractable Unicode text layer** (prefer native digital PDF/EPUB/XML/HTML over scan-only ILL; when submitting ILL scan-on-demand, specify an exact **12–35 page** plate + transcription range within Stanford's ≤10% cap).

---

## Candidates Rechecked Under the 10-Page Floor (2026-12-23)

The 10-page floor (owner, 2026-12-23) reopened candidates previously screened at 20 pages. The table records the result of each subsequent eligibility check.

| Priority / Open Slot | Source | Pages | Access / Immediate Next Action |
|---|---|---:|---|
| **Already Downloaded (`ready`) · Nepali handwriting** | `nepalica-e2730-0028` — Documenta Nepalica `E_2730_0028` (1793 Sino-Nepalese War report, Bajracharya/Khatiwoda/Michaels, CC BY-SA) | **14** | **Un-dropped → `ready` locally** (`~/Library/Caches/ArchiveSuiteRehearsal/clickthroughs/nepalica-e2730-0028/`, 14 PNG scans + 5,674-token diplomatic Devanagari HTML). Freeze directly. |
| **Top-40 #39 Pashto (OPEN)** | Han & Rychlik, `Pashto-Dataset` (`d9be05c704ec43c20dbecec4968d69784452ae61`) | **5 or fewer** | Eight of 13 non-Qur’an full-image/sheet pairs lack a keyed entry for a released crop. Reopen with publisher evidence of complete page coverage. [Audit](../W52.bench-expand-slices/20261223-W52.bench-expand-strata-asia-mena-pashto-pair-audit.md). |
| **Top-40 #32 Igbo (OPEN)** | Multilingual Wikisource `Igbo Akuko Ife` (1946, Ogbalu) | **11** Igbo (`18` total) | **Checked 2026-12-23:** `pp. 4–14` are 11 pure-Igbo folktale pages (`10 q=3, 1 q=4`; `pp. 15–17` English, `pp. 1, 3, 19` cover/title). **Rejected 2026-12-23:** the transcription drops sub-dots and changes words against its own scan; do not freeze. [Note](../W52.bench-expand-slices/20261223-W52.bench-expand-strata-africa-igbo-akuko-ife.md). |
| **Top-40 #31 Yoruba (OPEN)** | English Wikisource `Crowther 1843` (`Page:` entries) | **7** `q=3/4` | **Ruled out 2026-12-23:** only 7 of 13 `Page:` entries are `q=3/4` (`pp. 7–9, 13–16`), and all 7 are English introductory remarks. |
| **Tier 2 UN National · Azerbaijani (OPEN)** | Azerbaijani Wikisource, *Aşıq Ələsgər* (1934) | **11 level-3 pages** | Excluded. The earlier audit documents spelling modernization and glosses, and the work is widely reprinted. [Audit](../W52.bench-expand-slices/20261223-W52.bench-expand-strata-asia-mena-pashto-pair-audit.md). |
| **Tier 1.b · Malay Jawi handwriting (DONE: N139)** | `WM ID 010 0031 Majmū'ah Khutbah` (West Sumatra pencil Jawi notebook, CC0, Indonesian Wikisource / Commons) | **12** | Frozen 2026-12-23 as N139, Tier 1, from the two-contributor Validated pages. |
| **Tier 1.a · Italian handwriting** | `vedph/episearch-htr` — Astori letters to Muratori (ALTO XML + scans) | **13–14** | Open GitHub (`https://github.com/vedph/episearch-htr`, `dead-ends.jsonl` L64 reopened). Extract the 13 strict (`>=10` lines, `>=300` chars) or 14 (`>=5` lines) ALTO+image pairs via `extract_pagexml.py`. |
| **Tier 1.b · Polish handwriting/print** | `FloChiff/ehri-dataset` (`data/polish`, TIFF + XML) | **15** | Open GitHub (`https://github.com/FloChiff/ehri-dataset/tree/main/data/polish`, `dead-ends.jsonl` L67 reopened). Extract via `extract_pagexml.py`. |
| **Tier 2 · Slovak** | `FloChiff/ehri-dataset` (`data/slovak`, TIFF + XML) | **15** | Open GitHub (`https://github.com/FloChiff/ehri-dataset/tree/main/data/slovak`, `dead-ends.jsonl` L68 reopened). Extract via `extract_pagexml.py`. |
| **Tier 3 Africa · Fulfulde Ajami (`N124` FROZEN)** | Zenodo `20392539` (`Ajami HTR v2`, `Fulfulde.zip` — *Gandal Fii Rewugol Alla*) | **11** | **FROZEN 2026-12-23 as `N124`** (11 handwritten bilingual Arabic/Fulfulde Ajami pp., 200 lines, 10,543 chars, CC BY 4.0; CHURRO-DS clean). Remaining 7 non-Arabic manual pp. across 3 smaller mss. not frozen. |
| **Tier 1.a · Arabic manuscript** | Zenodo `15473122` — `Agapet BnF Arabe 76 pp 68-78.zip` (sibling zips already frozen as `N69`, `N81`) | **11** | **Not frozen 2026-12-24:** Christian Arabic manuscript is already covered twice (`ar-hw-christian-ms`). [Note](../W52.bench-expand-slices/20261224-W52.bench-expand-strata-africa-north-sahel-bohairic-arabe76.md). |
| **Tier 1.a · Maghrebi Arabic** | Arabic Wikisource — *Miraj al-suud* (`WDL9661.pdf`) | **0 transcribed** (16 scan pp.) | **Ruled out 2026-12-23:** `فهرس:The Ladder of Ascent...WDL9661.pdf` has `الحالة=X` and 0 `صفحة:` (`Page:`) entries on `ar.wikisource.org`. [Note](../W52.bench-expand-slices/20261223-W52.bench-expand-strata-africa-north-sahel-n174-foucauld-tuareg.md). |
| **Tier 3 Africa · Setswana newspaper** | Volz & Mgadla, *Grappling with the Beast* (Brill, 2010) — *Mokaeri oa Becuana* | **14 source locations for selections** | Rechecked 2026-12-23. The chapter does not supply full-page pairings and documents modernized name spelling. Seek original scans and a complete diplomatic reference before placing a request. [Audit](../W52.bench-expand-slices/20261223-W52.bench-expand-strata-africa-indian-ocean-setswana.md). |
| **Tier 3 Africa · Malagasy manuscript** | EMAN Rabearivelo TEI — `traduit-de-la-nuit.xml` | **17 bilingual image links** | Rechecked 2026-12-23. The scholarly reading represents the definitive text with draft changes in notes. Reopen with a published diplomatic layer keyed to the notebook sides. [Audit](../W52.bench-expand-slices/20261223-W52.bench-expand-strata-africa-indian-ocean-setswana.md). |
| **Tier 3 Oceania · Chamorro (1799)** | Garrido proclamation (Guam), Library of Congress item 11 | **14 file leaves, eligible sides unverified** | Locate reel 3 and an extractable historical-spelling edition. The standalone journal PDF rasterizes the comparison tables. [Source audit](../W52.bench-expand-slices/20261223-W52.bench-expand-strata-oceania-pacific-chamorro-witnesses.md). |
| **Tier 1.b · Coptic documentary** | `P.Brux.Bawit` (Alain Delattre, 2007) — monolingual Coptic papyri | **16** | Reopened (`dead-ends.jsonl` L136). 16 single-part XML editions ≥80% Coptic (pair with plates; check dedup vs. `N112`). |
| **Tier 1.a · Dutch Gothic print (OPEN)** | KB IMPACT project (`lab.kb.nl/dataset/ground-truth-impact-project`) | **10–19?** | Reopened (`dead-ends.jsonl` L104). Re-check exact count of literal long-`ſ` pages without PUA/replacement chars; freeze if ≥10. |
| **Tier 3 Europe · Upper Sorbian print** | *Łužica* 1909, SSPT1 (Zenodo `11218527`), already downloaded | **31** | Reopened. Rebuild the documented draw, freeze as `N169` with CHURRO-DS-trained models excluded. [Note](../W52.bench-expand-slices/20261223-W52.bench-expand-reopen-overlap-and-floor.md). |
| **Tier 1.b · Romanian transitional script (OPEN)** | RTS-OCR (Kaggle `mariuspenteliuc/rts-ocr`) | **154 page images in CHURRO-DS** | Reopened. Confirm page scans, page-level human text and dates upstream. [Note](../W52.bench-expand-slices/20261223-W52.bench-expand-reopen-overlap-and-floor.md). |
| **Tier 3 Americas · Haida** | Swanton, *Haida Texts and Myths*, Skidegate, 1905 (Gutenberg `74172`) | **unverified** | Reopened. Confirm page-aligned human text and exposure; exclude the Haida Tesseract model. [Note](../W52.bench-expand-slices/20261223-W52.bench-expand-reopen-overlap-and-floor.md). |
| **Tier 2 · Maltese handwriting** | MLRS Miktub `6f0b578e`, corrected pages | **35 before screening** | Reopened. Needs 10 or more non-canonical, non-devotional pages identified by work. [Note](../W52.bench-expand-slices/20261223-W52.bench-expand-reopen-overlap-and-floor.md). |

---

## Click-Through Session (2026-12-23): Results and One New Hub

- **Downloaded:** `oceania-palauan-josephs-1990` (EPUB with original page markers, plus the scan) and `xinka-zeeje-rogers` (16 manuscript scans). `africa-umbundu-chronicles-bailundo` now has its reference text and still needs the Houghton scans.
- **Blocked today, retry later:** Harvard Dataverse (offline over the winter break), the Ibero-Amerikanisches Institut publication server and TACT (both timed out).
- **Not licensed at Stanford:** the De Gruyter Brill copies of `oceania-pohnpeian-rehg-sohl-1979`, `oceania-rapanui-manuscript-e` and `tenek-conversacion-hurch-melendez` (owner-supplied born-digital copy of `tenek-conversacion-hurch-melendez` received and surveyed 2026-12-23; `status: downloaded`). Section B's proxy download route does not work for the first two.
- **New hub, University of Hawaiʻi Press open books** (https://manifold.uhpress.hawaii.edu/projects/all?keyword=dictionary): the Woleaian (L96) and Palauan EPUBs from this program carry original print page markers. The same search lists Mokilese, Kusaiean (Kosraean) and Carolinian dictionaries for Oceania, and Bikol, Ilokano, Hiligaynon, Pangasinan and Kapampangan dictionaries for the Philippines. Their EPUBs, licences and page markers are unchecked, and each still needs a scan of the original printing and the full five checks. **Closed 2026-12-23 (owner):** these EPUBs are conversions of scans with no documented proofreading, so they do not qualify as reference text. L96 and N170 are withdrawn; do not freeze another title from this program on its EPUB.

**Second round, same day**

- **Library requests placed:** Stanford scan #459965 (`ancient-ravenna-tjader-pital`), and interlibrary scans #459966 (`africa-north-magribi-o778`) and #459967 (`lt-avizonis-hectograph`). The reference texts for all three are digital already. Twelve requests from 22 December are also still with staff.
- **Borrow, not scan:** `ancient-zoumalou-wooden-contracts`. Stanford's copy can only be picked up. Volume 1 is requested for Green Library, from 5 January 2027; slips 4.1-4.20 and their captions then need photographing.
- **Downloaded:** `mixtec-monterrey-durr-2025`, from the Wayback Machine while the Berlin server is down, and the reference text for `lt-avizonis-hectograph`.
- **New lead:** `sk-skriptor-sspt1`, 483 openly licensed ground-truth pages of Slovak, Czech and Upper Sorbian print.
- **Still blocked:** Harvard Dataverse and TACT are offline. `sk-kmet-skriptor` is embargoed until May 2028 unless the project agrees to share it.

**Third round, same day**

- **Downloaded, three microfiche books** with free 400 dpi scans and page-marked publisher EPUBs: `bikol-mintz-1971-microfiche`, `hiligaynon-motus-lessons-1971-microfiche` and `cebuano-bunye-yap-1971-microfiche`. They may help the empty Degraded & Microfilm category.
- **Reference caution for every University of Hawaiʻi Press EPUB:** the text looks like corrected OCR. Compare each page with its scan before use.
- **Other books from that hub need a scan:** Kusaiean, Kapampangan, Ilokano, Pangasinan and Hiligaynon dictionaries appear on the Internet Archive as original printings, but whether they can be downloaded is unchecked. No Mokilese or Carolinian scan was found there.

**Fourth round, same day: Stanford's subscriptions**

- **Downloaded, for the open slot `yi-hw-early-modern`:** `yiddish-arnheim-turniansky`, from EBSCO. It has 23 letters of 1666 and 1678, each with a facsimile and an original-script transcription.
- **Brill works through Stanford on `brill.com`, not on `degruyterbrill.com`.** Five books opened. The Edessa, Hatra, Pelevin and Rabghuzi volumes have no usable original-script text (see `dead-ends.jsonl`). Barber's *Print Culture and the First Yoruba Novel* has the Yoruba text, but no scan of the 1957 printing was found.
- **Not licensed at Stanford:** Akehurst's Agen customs on Brepols; Young's *Fables* on the Meiner e-library; Honemann & Palmer and the 1964 *Dukus Horant* on De Gruyter.
- **Seven Stanford scan requests placed:** Young's *Fables* pp. 10-20 (111098), the 1953 Navajo pre-primer (111099, Special Collections — **still needed** for page scans; PG #37829 EPUB confirmed matching 3rd ed. Sept 1953 & DP credits, 2026-12-23), and part of the Kusaiean (111100 — **now unnecessary**; owner-supplied full 1976 IA scan saved 2026-12-23, though human-checked ref text is still missing; do not cancel yet), Kapampangan (111101), Carolinian (111102), Mokilese (111103) and Ilokano (111104) dictionaries. See the lead files. All but the Navajo are due 5 January 2027.
- **Stanford's scan limit is 10% of a work or 50 pages, whichever is less.** Check a book's length before planning a request.
- **Open question on the University of Hawaiʻi Press e-books:** their text looks like corrected OCR, which the reference rule excludes. The open Kapampangan PDF on Project MUSE is newly set type with no page images. For Pangasinan and the Hiligaynon dictionary one query found only the online text.
- **Downloaded, two Pacific articles from the *Journal of the Polynesian Society*:** `oceania-tongan-collocott-jps-1925` and `oceania-yasawa-raven-hart-jps-1953`. The scans are from JSTOR and the page-marked text is Auckland's, recovered from the Wayback Machine. The owner gave standing permission on 23 December 2026 to accept JSTOR's terms.
- **Text only:** Medina García's dissertation on Nahuatl petitions is in the clickthroughs cache under `nahuatl-petitions-medina-garcia`. It has no manuscript photographs.
- **Stanford print copies, found by one SearchWorks query each (no request placed unless a lead file says so).** A printed transcription still needs a checked digital text before it can serve as a reference.
  - An Album of Dated Syriac Manuscripts (Syriac): Green Library · The 1946 original is in SAL3. https://searchworks.stanford.edu/view/12143602
  - Tratado de paleografía española, vols. 1–3 (Spanish/Latin): SAL3 storage. https://searchworks.stanford.edu/view/1675927 — **Surveyed 2026-12-23** (vols. 1 & 3 from owner inbox, `20261223-w52-bench-expand-book-survey-paleography.md`): Spanish is 10/10 covered (`L104`/`L110`/`L112`) and scanned OCR transcriptions with italic expansions are not a reference. Do not request as a standalone pack; vol. 1 *Repertorio I* (pp. 323–342) and vol. 3 figure list (figs. 79–101) serve as pointers for `la-hw-precaroline-national` (Visigothic).
  - Russkaia paleografiia (Russian, 11th–19th c.): SAL3 storage · 1966 edition; the 1982 edition is there too. https://searchworks.stanford.edu/view/693231
  - An Introduction to Chaghatay (Chaghatay): Green Library. https://searchworks.stanford.edu/view/14022710
  - Specimens of Mediaeval Hebrew Scripts, vols. 1–3 (Hebrew, medieval): Green Library · Hebrew edition; which volumes is not checked. https://searchworks.stanford.edu/view/216352
  - The Book of Hebrew Script (Hebrew): Green Library · 2002 edition. https://searchworks.stanford.edu/view/5330049
  - Greek Bookhands of the Early Byzantine Period (Greek, 4th–9th c.): Green Library. https://searchworks.stanford.edu/view/9263452 — **Surveyed 2026-12-23** (`20261223-w52-bench-expand-book-survey-paleography.md`): 127 excerpts (2–3/page), partial 10–12 line transcriptions, garbled Greek OCR; do not request. Use as pointer for non-scriptural codices (`Cod. Vindob. Med. Gr. 1`, `Vat. gr. 2200`, `Vat. gr. 1666`, `Helmst. 75a`, `Codex Nitriensis`, `Cod. Crypt. L.a XXXIV`).
  - Dated Greek Manuscripts, Italy (1972) and Great Britain (1980) (Greek, 13th–14th c.): SAL3 storage · Italy volume, 1972. The Great Britain volume is there too. https://searchworks.stanford.edu/view/850581 — **Surveyed 2026-12-23** (`20261223-w52-bench-expand-book-survey-paleography.md`): Italy PDF is Vol. 1 Text only (no plates); Great Britain has full-page plates 1–96A + colophon transcriptions only. Both cover 1200–1399 (already covered by `N3`/`N73`/`N135`); do not request.
  - Codices Latini Antiquiores (Latin, before 800): Green Library. https://searchworks.stanford.edu/view/2212003 — **Surveyed 2026-12-23** (Part VIII Germany, `20261223-w52-bench-expand-book-survey-paleography.md`): 3–7 dim snippets/page, no transcriptions, no Visigothic. Do not request as a standalone pack; use as pointer for `la-hw-uncial-late-ant` (CLA 1028, 1031, 1049, 1053, 1139, 1162, 1167, 1199, 1212, 1221) and `la-hw-precaroline-national` (CLA 1029).
  - Deutsche Handschriften 1100–1400 (German, 1100–1400): SAL3 storage. https://searchworks.stanford.edu/view/1324683
  - Hebrew and Hebrew-Latin Documents from Medieval England (Hebrew and Latin): Green Library. https://searchworks.stanford.edu/view/11404891
  - Documentos de época visigoda (Latin, Visigothic): SAL3 storage. https://searchworks.stanford.edu/view/4666368
  - Sol T. Plaatje: A Life in Letters (Setswana): SAL3 storage. https://searchworks.stanford.edu/view/13869441
  - La tradition arabico-malgache vue à travers le manuscrit A-6 d'Oslo (Malagasy (Arabic script)): SAL3 storage. https://searchworks.stanford.edu/view/1526243
  - Chronicles from Gonja (Arabic, Ghana): Green Library. https://searchworks.stanford.edu/view/1249822
  - Fables de La Fontaine (Seychelles Creole): SAL3 storage. https://searchworks.stanford.edu/view/1510889
  - Twi Mmebusem, with Lange's edition (Twi): SAL3 storage · Lange, 1990. The 1879 scan is already online. https://searchworks.stanford.edu/view/154282
  - Kikongo Catechism of 1624 (Kikongo): SAL3 storage. https://searchworks.stanford.edu/view/186731
  - Recueil des inscriptions de l'Éthiopie, vols. 1–2 (Geʽez and South Arabian): Green Library. https://searchworks.stanford.edu/view/13455608
  - Samarkandskie dokumenty XV–XVI vv. (Persian and Old Uzbek): Green Library. https://searchworks.stanford.edu/view/1432967
  - Kusaiean-English Dictionary (Kosraean): SAL3 storage. https://searchworks.stanford.edu/view/883107
  - Kapampangan Dictionary (Kapampangan): SAL3 storage. https://searchworks.stanford.edu/view/531610
  - Ilokano Dictionary (Ilokano): SAL3 storage. https://searchworks.stanford.edu/view/531608
  - Mokilese-English and Carolinian-English Dictionaries (Mokilese; Carolinian): SAL3 storage · Mokilese; the Carolinian is there too. https://searchworks.stanford.edu/view/919343
  - Han wooden slips from Juyan (Classical Chinese): East Asia Library · 2014 edition; an older 1957 one is there too. https://searchworks.stanford.edu/view/11612298
  - Becerro Gótico de Valpuesta, vol. 1 (Latin, Visigothic): SAL3 storage · 2010. https://searchworks.stanford.edu/view/9155935
  - Le Petit Thalamus de Montpellier (Old Occitan): SAL3 storage · 2023. https://searchworks.stanford.edu/view/in00000081238
  - Dukus Horant (Old Yiddish): SAL3 storage · Fuks, 1957; another copy is in Green. https://searchworks.stanford.edu/view/2181183
  - Ringelblum's Warsaw Ghetto notes (Yiddish): SAL3 storage · The printed Yiddish edition, 1985. The manuscript scans are still missing. https://searchworks.stanford.edu/view/4477070
  - Dictionnaire caraïbe-français (Island Carib): Green Library · 1999 edition. https://searchworks.stanford.edu/view/4108014
  - Early Suriname Creole Texts (Sranan and Saramaccan): SAL3 storage · 1995. https://searchworks.stanford.edu/view/3044271
  - Cartas mapuche: siglo XIX (Spanish, some Mapudungun): Green Library · 2008. https://searchworks.stanford.edu/view/8123474
  - Libro de los guardianes y gobernadores de Cuauhtinchan (Nahuatl): SAL3 storage · 1995. https://searchworks.stanford.edu/view/3132700
  - Little Man's Family (1953) and two other readers (Navajo): Special Collections · 1953 pre-primer. https://searchworks.stanford.edu/view/3042178
  - Big Wok: Storian blong Wol Wo Tu long Vanuatu (Bislama): SAL3 storage · 1998. https://searchworks.stanford.edu/view/4310137
  - Words of Batswana: Letters to Mahoko a Becwana, 1883–1896 (Setswana): SAL3 storage · 2006. https://searchworks.stanford.edu/view/6779967
  - Conversación en lengua huasteca (Tének (Huastec)): Green Library. https://searchworks.stanford.edu/view/13602017
- **Not found at Stanford by one query, or only in another edition:** Vocabulario en lengua de Mechuacan; Kala Shairi and Liyongo Songs; Àwọn aròfọ̀ orin Ṣobọ Arobiodu; Album of Armenian Paleography; Pashto Reader: Originals; A Pashto Newspaper Reader; Specimina codicum Graecorum Vaticanorum; Chartae Latinae Antiquiores, part 100: Sankt Gallen I; Arabic Palaeography; Mongolic Copies in Chaghatay; Geografija; Códice de Calkiní; Les manuscrits grecs datés, vol. 2; Voici l'histoire de nos ancêtres Anakara; BnF Malayo-polynésien 26, facsimile and commentary; Sorabe manuscript editions; Chronicle of Abdel Ghafur Jumbe Fumu, Grande Comore; Writing Yoruba with Arabic Letters for Islamic Nursery and Primary Schools; Bemba Cultural Data, vol. 1; Potopot: 1937 Boy Scout reports; Ngum a Jemea; Childhood memoir of Bonifatius Foli; Fesseha Giyorgis: travelogue (1895) and Storia d'Etiopia; Consuetudini giuridiche del Seraé; Anthology of Eritrean Weekly News articles; Studi etiopici I: Harar, pp. 284–303; A Reader of the Classical Mongolian Script; The Old Georgian Palimpsest; Antemoro chronicle HB2; Print Culture and the First Yoruba Novel, with the 1957 Ṣẹgilọla; Pangasinan Dictionary; Hiligaynon Dictionary; Dastar-nama; Qānūn, London newspaper; Naples Dioscurides, facsimile and commentary; Register of Ioannis Olokalos, Ierapetra; Livre des coutumes d'Agen (MS 42); Othoi çato etchera; Svabos færøske visehaandskrifter; Il quaderno della Fraternita di Santa Maria di Tricesimo; Wendisches Noth- und Hülfsbüchlein; Jeannot et Thérèse; Jalostotitlán petitions of 1618; The Camarão letters; A Grammar of the Feejeean Language; The manuscripts of Mohi Ruatapu; Marũa Ma Maitũ, in Mũtiiri; Memoir of Phoui Sananikone; Colonial Quechua letters; East Cree Conversation Manual; De eerste Emsinger codex; Duvu Muya, literacy primer; Ancestral Voices (Kamela, 1940); Juliohs Siza; Litaba Tsa Basutu, 1858; Myanmar parabaik catalogue.

---

## Click-Through Session (2026-12-24)

- **Downloaded (pass 1):** Dunhuang *Guanxin lun* (`ancient-dunhuang-chan-texts`, images and TEI) and the Community Rule scroll (`ancient-qumran-1qs-columns`, images only; private research use, no republication).
- **Downloaded (pass 2, debug Chrome):**
  - Armenian BnF Fonds Dulaurier (`hy-dulaurier-gallica-microfilm`): all 30 recommended Gallica IIIF microfilm scans + 42 PageXML files staged.
  - Hungarian dHUpla correspondence (`hu-dhupla-kiss-moricz-correspondence`): 36 high-resolution facsimile JPEGs + 15 full HTML/TEI transcriptions across 15 correspondents from `kiss-jozsef-levelezes`.
  - isiXhosa *Isigidimi sama-Xosa* (`africa-isixit-isigidimi-sama-xosa`): 40 high-resolution IIIF scans across 5 complete 8-page issues (1874-02-03, 1874-08-01, 1876-01-01, 1876-05-01, 1877-02-01) from NLSA CONTENTdm (`ibali.uct.ac.za` transiently refused connections; ingest worker can pull open `.docx` transcripts from Ibali item set 14536).
  - Korean AKS Choseo (`ko-aks-choseo-joseon-letters`): 19 full-resolution (~4000×2900 px) stitched DeepZoom Joseon Hanja cursive letters (1570–1890, 19 writers) + matching `docSegmentList.aspx` character-level XMLs.
- **Downloaded (pass 3, Stanford Libraries proxy & `needs_pair` upgrades — all triaged `ready`):**
  - Hebrew / Aramaic / Syriac (Brill): `he-brill-aramaic-bowl-spells-v1` (95 img pp., 55k Hebrew chars), `he-brill-aramaic-bowl-spells-v2` (91 img pp., 39k Hebrew chars), `he-brill-aramaic-bowls-museums` (141 img pp., 49k Hebrew + 6.2k Syriac chars).
  - Arabic / Persian / Coptic (Brill & De Gruyter): `arabic-arab-traders-own-words-brill` (46 img pp., 258k Arabic chars), `arabic-bawit-to-marw-2015` (34 img pp., 4.4k Arabic + 4.1k Coptic chars), `arabic-persian-haram-al-sharif-dg-2024` (21 img pp., 39k Arabic/Persian chars).
  - Greek / Coptic / Latin papyri (Brill *Papyrologica Lugduno-Batava* & Cambridge Core): `greek-coptic-leiden-papyri-63020` (95 img pp., 61k Greek chars), `greek-latin-coptic-papyri-58703` (76 img pp., 42k Greek + 6.7k Coptic chars), `greek-coptic-sixty-five-papyri-15106` (77 img pp., 17.5k Greek chars), `latin-dura-europos-military-papyri-cup` (262 img pp., 1,478 imgs, 792k Latin chars).
  - Upgraded from `needs_pair` → `ready`: `xinka-zeeje-rogers` (`Zeeje_analysis.pdf` paired) and `yucatec-xiu-bolles` (Bolles 149-pp. `Xiu_Chronicles_Bolles.pdf` downloaded).
  - Requested on Hugging Face (pending manual author approval): `tatar-yasalma-ocr-benchmark`.
  - Checked & discarded as non-original-script / transliteration-only / <10 plates: Pelevin *Love, Honour and God* (Brill, 2 imgs / 0 Pashto), Moriggi *Syriac Incantation Bowls* (0 Unicode Syriac), *Treasures of Knowledge* Ottoman Palace Library (transliteration-only), Kołodziejczyk *Ottoman-Polish Diplomatic Relations* (0 Arabic text), *Ibn al-Akfānī Bloodletting* (6 imgs), *Ethiopian Homily on the Ark of the Covenant* (6 imgs), `asparius/ottoman-ocr-8k` (Latin Turkish line crops).
- **Checked, not downloadable online:** Czech Janáček correspondence (`cs-janacek-correspondence-musicologica`: site states digital images are viewable only in the MZM Brno reading room or by emailing `hudebni@mzm.cz`); Shakespeare's World IVT (`en-shakespeares-world-ivt`: Harvard Dataverse still offline for winter break).
- **Blocked in the browser too:** the Wu Xinrong diary (`zh-tdk-wu-xinrong-diary`, site firewall). Do not retry.
- **Needs an account from the owner:** the Miami-Illinois archive (`americas-miami-illinois-ilda`).
- **Print at Stanford, nothing requested yet:** the two Ethiopian letter volumes (`africa-amharic-rulers-letters`) and the Tian contracts (`zh-tian-contract-documents`).
- **Not licensed at Stanford:** the Oldendorp Creole dictionary eBook (`americas-carriols-oldendorp-1767`); no manuscript scans are known either.

## 0. Owner Login Portals (Multi-Stratum Mining)

The owner already has active accounts / sessions at these repositories. Future workers should mine these first before opening new paywalled hunts:

| Portal | URL | Open Slots / Regions to Mine | Notes |
|---|---|---|---|
| **PARADISEC** | https://catalog.paradisec.org.au/ | **Oceania, Australia, Melanesia, Micronesia, Polynesia, SE Asia** (Tier 2 & Tier 3 archival field notebooks, historical letters, vernacular texts + human transcripts) | Confirmed active owner login. Huge multi-stratum archive; target collections with ≥10 page scans (20–40 preferred when abundant) paired with human transcripts (avoid scan-only or audio-only items). |
| **AILLA** | https://ailla.utexas.org/ | **Mesoamerica, Andes, Amazonia, Central America** (Tier 3 Indigenous Latin American languages: Chuj, Zoque, Sharanahua, Mam, Tzeltal, Quechua, Aymara, Mixtec, Zapotec, Mayan) | Confirmed active owner login. Already yielded 8 PDFs (`americas-ailla-ocr`); mine additional text collections with paired page scans + human transcriptions. |
| **ProQuest EEBO / Stanford SSO** | https://www.proquest.com/eebo | **16c–17c English, Latin, French, Welsh, Scots early print** (Tier 1.a `fr-pr-early`, `la-pr-early`, English blackletter) | Already yielded `L83` cleanly. Pair EEBO page scans with CC0 **EEBO-TCP** human-keyed TEI XML (`github.com/textcreationpartnership`). |
| **CrossAsia (SBB Berlin)** | https://crossasia.org/ · https://iiif.crossasia.org/ | **Tibetan, Chinese, Japanese, Korean, Manchu, Mongolian, South/SE Asian** historical corpora (Tier 1.a/1.b) | Already yielded `n21-dtab-tibetan` (31 IIIF scans + Unicode Tibetan). Mine for Tibetan umé/xylograph, Qing Chinese, Japanese komonjo/woodblock, Korean Hanja/Hangul. |
| **Academia.edu & ResearchGate** | https://www.academia.edu/ · https://www.researchgate.net/ | Direct author-uploaded scholarly critical editions, paleography articles, and plate volumes across all tiers | Already yielded `africa-north-coptic-tt29` and `western-nahuatl-yanez-rosales`. Always check embedded Unicode script before downloading. |
| **Transkribus / Read-Coop** | https://www.transkribus.org/ | Public human-verified HTR ground-truth collections (Arabic periodicals, Slovak, German, French, Dutch, Spanish) | Verify human-verified GT (not raw HTR output) before freezing. |
| **Harvard Dataverse & HathiTrust (Stanford SSO)** | https://dataverse.harvard.edu/ · https://www.hathitrust.org/ | Early Modern English (`en-shakespeares-world-ivt`), historical print facsimiles paired with external human TEI/Wikisource/TCP text | Use HathiTrust for clean scans paired with independent human-keyed text (never HathiTrust raw OCR). |

---

## Stanford-Accessible High-Yield Databases (Scouting Entry Points)

Primary Stanford discovery URLs for workers:
- **Stanford Library Databases directory:** https://searchworks.stanford.edu/databases
- **Stanford LibGuides database search:** https://guides.library.stanford.edu/srch.php?q=databases
- **Regional LibGuides:** [Middle East & North Africa](https://library.stanford.edu/guides/middle-eastern-studies) · [Medieval Studies](https://library.stanford.edu/guides/medieval-studies) · [East Asia Library](https://library.stanford.edu/libraries/east-asia-library) · [Archival Collections](https://archives.stanford.edu/)

| Database / Platform (Stanford Proxy) | Unlocks Open Slots | Text Layer / Hygiene Rule |
|---|---|---|
| **ProQuest EEBO** + **EEBO-TCP** (GitHub CC0) | Tier 1.a Early Modern French, Latin, English; Welsh, Scots (1475–1700 print) | **Human-keyed TEI XML** (TCP) + EEBO scans. Never use raw ProQuest OCR. |
| **Gale ECCO** + **ECCO-TCP** (GitHub CC0) | Tier 1.a 18c English, French, Latin, Italian, Spanish print | **Human-keyed TEI XML** (ECCO-TCP subset only) + ECCO scans. Avoid non-TCP raw OCR. |
| **De Gruyter Brill** (`degruyterbrill.com`) | Tier 1.a/1.b/2 Arabic, Persian, Ottoman, Syriac, Hebrew, Greek, Coptic, Pashto, Chagatai/Uzbek, Chinese, Japanese, Oceania | Native born-digital scholarly e-books (*Papyrologica Lugduno-Batava*, *Handbuch der Orientalistik*, *Iran and the Caucasus Monographs*). Verify ≥10 plates (20–40 preferred) + Unicode script in PDF. |
| **Brepols Online / Brepolis** (`brepols.net`) | Tier 1.a/1.b Latin, French, Italian, Spanish, German, Greek, Hebrew, Georgian, Syriac, Coptic | *Monumenta Palaeographica Medii Aevi* (facsimiles + transcriptions), *Catalogue des manuscrits notés*. (Note: *Library of Latin Texts* / *MGH* are text-only — pair with IIIF scans.) |
| **Oxford Academic / OSEO & Cambridge Core** | Tier 1.a/1.b/2 English, Greek, Latin, Semitic, African & Asian critical editions | Native digital e-books & journals (e.g., CUP *Africa*, Oxford classical/medieval editions). Check plate count before download. |
| **Peeters Online & Harrassowitz** | Tier 1.b Syriac, Georgian, Armenian (*CSCO*), Ottoman (*Archivum Ottomanicum*), Central Asian (*Turcologica*) | Scholarly editions; verify photographic plates (many CSCO volumes are text-only and need paired IIIF MS scans). |
| **JSTOR Books, Project MUSE & ProQuest Ebook Central** | Cross-regional university press monographs & documentary editions (Latin America, Africa, East Asia, Europe) | Native born-digital PDFs; verify ≥10 plates (20–40 preferred) + original script in TOC before downloading. |
| **Open Book Publishers** (Open Access) | Tier 1.a/1.b Arabic, Syriac, Hebrew, Judaeo-Arabic (*Cambridge Semitic Languages & Cultures*) | Free born-digital PDFs with high-res plates + Unicode text (already yielded Khan 2024 Nubia Arabic). |
| **Early European Books (ProQuest)** | Tier 1.a 15c–17c Italian, French, Spanish, German, Dutch, Latin print | High-res scans; pair with human-keyed TEI/Wikisource/OCR-D text (do not use raw OCR). |
| **Menota & Trismegistos / Papyri.info / APD** | Tier 1.a/1.b Old Norse/Norwegian, Greek, Latin, Coptic, Arabic papyri | Human-encoded XML/Unicode transcripts; pair with institutional IIIF scans or printed plate volumes. |
| **Raw-OCR Commercial Databases (DO NOT USE AS GT)** | *ProQuest Historical Newspapers, Readex, Gale non-TCP, East View Global Press Archive, Adam Matthew (unless explicitly human-transcribed)* | **Fail Gate 5** unless a specific collection explicitly provides human-keyed transcriptions (e.g., Adam Matthew collections with named-editor transcripts). |

---

## A. Multi-Stratum Paleography Albums (Highest ROI: 1 Volume → 3–6 Open Handwriting Slots)

| Target Open Slots | Verified Publication (Author, Year, Publisher, ISBN) | Verification / Action |
|---|---|---|
| **Syriac (Tier 1.b — 0/5 covered!):** Estrangela, Serto, Madnhaya MSS | W. H. P. Hatch, *An Album of Dated Syriac Manuscripts* (Boston 1946; Gorgias Press reprint, ISBN `978-1-61143-661-7` / `978-1-4632-3315-0`, 200 plates) | **Downloaded & surveyed 2026-12-23 (`syriac-hatch-dated-mss-1946`).** 200 plates (94 Estrangela, 65 Serto, 24 East Syriac, 14 Melkite, 3 CPA ruled out); no printed transcriptions (OCR only). Route 2/3: pair with outside human-checked text or digitized BL Add. MSS. |
| **Armenian (Tier 1.b):** Erkat'agir, Notrgir, Shghagir MSS | M. E. Stone, D. Kouymjian & H. Lehmann, *Album of Armenian Paleography* (Aarhus University Press, 2002, ISBN `978-87-7288-556-8`, ~200 dated color plates 862–1911 + transcriptions) | **Verified.** Highest-ROI Armenian source (1 book → 3 open Tier 1.b slots). Check Stanford SearchWorks / ILL (filter non-scriptural plates). |
| **Hebrew (Tier 1.a):** Oriental, Sephardic, Ashkenazic semi-cursive & cursive MSS | M. Beit-Arié, E. Engel & A. Yardeni, *Specimens of Mediaeval Hebrew Scripts* (Israel Academy of Sciences): Vol. 1 Oriental/Yemenite (`978-965-208-081-3`), Vol. 2 Sefardic (`978-965-208-158-2`), Vol. 3 Ashkenazic (`978-965-208-187-2`); also A. Yardeni, *The Book of Hebrew Script* (Carta, 2010, `978-965-220-811-8`; 2002 BL/Oak Knoll ed. **surveyed & ruled out 2026-12-23**: 1-bit charts/details, no transcriptions; see `dead-ends.jsonl`) | **Verified (Beit-Arié et al. only).** Check Stanford Holdings / ILL for Vol. 2 & Vol. 3 (filter non-scriptural plates; confirm full-page Hebrew transcriptions). |
| **Greek (Tier 1.a):** Late Antique Majuscule (4c–9c), Late Byzantine / Palaeologan (13c–15c) | G. Cavallo & H. Maehler, *Greek Bookhands of the Early Byzantine Period, A.D. 300–800* (ICS Suppl. 47, 1987, ISBN `978-0-900587-51-1`); A. Turyn, *Dated Greek Manuscripts of the Thirteenth and Fourteenth Centuries in the Libraries of Italy* (1972, `978-0-252-00083-6`) & *Great Britain* (Dumbarton Oaks, 1980, `978-0-88402-077-6`); Franchi de' Cavalieri & Lietzmann, *Specimina codicum Graecorum Vaticanorum* (1929) | **Surveyed 2026-12-23 (no standalone pack).** Cavallo & Maehler: pointer only (127 small excerpts, partial transcriptions, garbled OCR). Turyn Italy (Vol. 1 text only, no plates) & GB (plates 1–96A, colophons only): 1200–1399 already covered by `N3`/`N73`/`N135`. Only Franchi de' Cavalieri & Lietzmann remains unsurveyed. |
| **Latin (Tier 1.a):** 0–1000 CE charters, Late Antique uncial, Pre-Caroline / national hands | `ancient-st-gall-chla100.json` — *Chartae Latinae Antiquiores* (ChLA), Series II, Part 100 (St. Gallen I) & Parts 106–107 (`978-3-85951-251-1`, `978-3-85951-252-8`); E. A. Lowe, *Codices Latini Antiquiores* (Clarendon Press, 1934–1971, Part 2 `0198182228`) | **Pending lead (`ancient-st-gall-chla100.json`); CLA VIII surveyed 2026-12-23 (pointer only).** CLA VIII (Germany) has dim snippet facsimiles and no transcriptions; use it as a pointer for `la-hw-uncial-late-ant` and `la-hw-precaroline-national` (CLA 1029). |
| **Spanish (Tier 1.a):** Medieval Castilian, Letra cortesana, Letra procesal (12c–17c) | A. Millares Carlo & J. M. Ruiz Asencio, *Tratado de paleografía española* (3 vols., Espasa-Calpe, 1983, ISBN `978-84-239-4986-1`; Vols. II–III plates + transcriptions) | **Surveyed 2026-12-23 (Vols. I & III; Spanish 10/10 covered).** Do not request for Spanish slots (`L104`/`L110`/`L112` filled; OCR text with italic expansions). Vol. I *Repertorio I* is a pointer for Visigothic Latin (`la-hw-precaroline-national`). |
| **Russian (Tier 1.a):** Muscovite Poluustav (14c–16c), Skoropis (15c–17c), 19c civil cursive | M. N. Tikhomirov & A. V. Muravyov, *Русская палеография (Russkaia paleografiia)* (Moscow: Vysshaya Shkola, 1966 / 2nd ed. 1982; ~104 plates + transcriptions) | **Verified.** Covers 11c–19c *ustav*, *poluustav*, *skoropis'*, and cursive. Check Stanford / HathiTrust / ILL (verify full Cyrillic transcriptions per plate). |
| **Arabic (Tier 1.a):** 8c–11c Early Abbasid / New Style MS & Khurasan documentary | G. Khan, *Arabic Documents from Early Islamic Khurasan* (Khalili Collection Vol. V, 2007, ISBN `978-1-874780-71-7`); B. Moritz, *Arabic Palaeography* (1905; Gorgias reprint `978-1-61719-005-6`) | **Verified.** Khan 2007 pairs photographic plates with Arabic-script transcriptions (note: Moritz 1905 is plate-heavy; verify transcription coverage). |
| **German (Tier 1.a):** 14c–15c Late Medieval German Bastarda / Kursive | V. Honemann & N. F. Palmer (eds.), *Deutsche Handschriften 1100–1400* (Niemeyer/De Gruyter, 1988, ISBN `978-3-484-10578-2`) | **Verified.** Check De Gruyter Brill proxy for e-book PDF + plate count/transcriptions before downloading. |

---

## B. De Gruyter Brill Online (Stanford Proxy — `degruyterbrill.com`)

| Lead / Open Slot | Title / Citation | Status & Download Notes |
|---|---|---|
| `oceania-pohnpeian-rehg-sohl-1979.json` | K. L. Rehg & D. G. Sohl, *Ponapean–English Dictionary* (Univ. Press of Hawaii, 1979, DOI `10.1515/9780824843069`) | **Pending lead.** Download born-digital PDF/EPUB via Stanford De Gruyter Brill proxy → `clickthroughs/oceania-pohnpeian-rehg-sohl-1979/`. |
| `oceania-rapanui-manuscript-e.json` | T. S. Barthel, *The Eighth Land* (1978, Appendix II, DOI `10.1515/9780824887186-014`) + Rapanui Press 2021 facsimile (`978-956-9337-56-7`) | **Pending lead.** Download Barthel Appendix II via De Gruyter Brill proxy + check facsimile pairing. |
| **Pashto (Tier 2 Top-40 #39 — OPEN!)** | M. Pelevin, *Love, Honour and God: Pashto Writings of Early Modern Times* (Brill, *Iran and the Caucasus Monographs* Vol. 5, e-book ISBN `978-90-04-73735-8`) | **Verified new lead.** Check TOC via Stanford Brill proxy for ≥20 Pashto manuscript plates + original Arabic-script Pashto transcriptions. |
| **Uzbek / Chagatai (Tier 2 Top-40 #38 — OPEN!)** | H. E. Boeschoten & J. O'Kane (eds.), *Al-Rabghūzī: The Stories of the Prophets (Qiṣaṣ al-Anbiyāʾ): An Eastern Turkish Version* (2nd ed., Brill, e-book ISBN `978-90-04-29483-7`) | **Verified new lead.** Check TOC via Brill proxy for manuscript plates + non-scriptural eligibility (note: prophets' stories — verify Check 1 boundary before freezing). |
| **Yoruba (Tier 2 Top-40 #31 — OPEN!)** | K. Barber, *Print Culture and the First Yoruba Novel: I.B. Thomas's 'Life Story of Me, Segilola' and Other Texts* (Brill, *African Sources for African History*, ISBN `978-9004229150`) | **Verified new lead.** Caution: `dead-ends.jsonl` notes Ibadan *Akede Eko* holdings miss 1929–30 and Barber used the 1957 book — check via Brill proxy whether Barber's volume includes ≥20 facsimile pages of the 1957 Yoruba book or whether the 1957 book scan is available via ILL. |
| **Greek / Coptic / Arabic Papyri (Tier 1.a/1.b)** | *Papyrologica Lugduno-Batava* (Brill series) | **Verified series.** Browse recent volumes (post-2010 for native Unicode Greek/Coptic) on `degruyterbrill.com` for ≥20 documentary plates + transcriptions. |

---

## C. Brepols / Peeters / Harrassowitz / Koeppe (Stanford Proxy)

| Lead / Open Slot | Title / Citation | Status & Download Notes |
|---|---|---|
| `africa-aam12-rewriting-yusuf.json` | *Rewriting Yusuf: A Philological and Intertextual Study of a Swahili Islamic Manuscript Poem* (Rüdiger Köppe Verlag, `koeppe.de`) | **Pending lead.** Check Stanford SearchWorks / ILL (Swahili Ajami). |
| `africa-aam9-muhamadi-kijuma.json` | *Muhamadi Kijuma: Texts from the Dammann Papers and other Collections* (Rüdiger Köppe Verlag, `koeppe.de`) | **Pending lead.** Check Stanford SearchWorks / ILL (Swahili Ajami). |
| **Georgian (Tier 1.b — 0/5 covered!)** | J. Gippert, Z. Sarjveladze & L. Kajaia, *The Old Georgian Palimpsest: Codex Vindobonensis georgicus 2* (Brepols, *Monumenta Palaeographica Medii Aevi: Series Ibero-Caucasica*) | **Verified new lead.** High-res plates + Asomtavruli/Mkhedruli transcriptions (check Check 1 non-scriptural leaves in TOC). |
| **Hebrew / Greek / Spanish (Tier 1.a)** | Brepols *Monumenta Palaeographica Medii Aevi*: *Series Hebraica: Hebrew and Hebrew-Latin Documents from Medieval England* (`978-2-503-55101-2`); *Series Graeca: Les manuscrits grecs datés*, Tome II (`978-2-503-51641-7`); *Series Hispanica: Documentos de época visigoda* (`978-2-503-50972-3`) | **Verified series.** Full-size facsimiles + diplomatic transcriptions; check Stanford Brepols access or ILL. |
| **Ottoman Turkish (Tier 1.a — 1/9 covered)** | Harrassowitz *Archivum Ottomanicum* & *Turcologica* (e.g., É. Kincses-Nagy, *Mongolic Copies in Chaghatay*, `978-3-447-10875-1`) | **Verified series.** Check Stanford proxy for Ottoman documentary articles/monographs pairing ≥20 photographic plates with Arabic-script Ottoman (not Latin-only transliteration!). |
| **Syriac / Georgian (Tier 1.b)** | Peeters *Corpus Scriptorum Christianorum Orientalium (CSCO)* — *Scriptores Syri* & *Scriptores Iberici* | **Verified series.** Pair Peeters born-digital critical text with open IIIF manuscript scans (e.g., HMML / BnF / BL) where volumes lack plates. |

---

## D. EEBO-TCP / ECCO-TCP / OUP / CUP / JSTOR / Project MUSE / Open Book Publishers

| Lead / Open Slot | Title / Citation | Status & Download Notes |
|---|---|---|
| `africa-umbundu-chronicles-bailundo.json` | I. Dulley (ed.), *Chronicles of Bailundo*, *Africa* 91(5), 2021, pp. 713–741, DOI `10.1017/S0001972021000553` (Cambridge Core) + Harvard ABCFM scans | **Pending lead.** Download CUP article PDF via Stanford proxy + check Harvard ABCFM archive scans. |
| **Early Modern French / Latin / English / Welsh Print (Tier 1.a)** | **ProQuest EEBO** + **EEBO-TCP** (`github.com/textcreationpartnership`) & **Gale ECCO** + **ECCO-TCP** | **Verified multi-stratum workflow (proven by `L83`).** Pick non-canonical 16c–18c French, Latin, or Welsh TCP works with clean TEI XML and download matching EEBO/ECCO page PDFs via Stanford SSO. |
| **Arabic / Judaeo-Arabic / Syriac (Tier 1.a/1.b)** | **Open Book Publishers** — *Cambridge Semitic Languages and Cultures* (ed. G. Khan et al., open access at `openbookpublishers.com`): e.g., P. W. Stokes, *A Multipolar Approach to Early Christian Arabic (Vatican Arabic MS 13)*; A. Hornkohl & G. Khan, *Studies in Semitic Vocalisation* | **Verified open series** (already yielded Khan 2024 Nubia Arabic). Verify ≥20 non-scriptural plates + original-script text per volume. |
| **Uzbek / Chagatai (Tier 2 Top-40 #38 — OPEN!)** | E. Schluessel, *An Introduction to Chaghatay: A Graded Textbook for Reading Central Asian Sources* (Michigan Publishing Services, ISBN `978-1-60785-495-1`) | **Downloaded & surveyed 2026-12-23 (`central-asia-chaghatay-schluessel`).** Ch. 11–12 & 14–16 pair high-res manuscript excerpts with born-digital Arabic-script text (check ToUnicode ligatures visually!). Ch. 10 is altered (pointer to Lund `Jarring Prov. 1`). Also points to `Jarring Prov. 328`, `Prov. 431`, Uppsala `MS O Vet. 60`, Hyderabad *Bāburnāma*. |

---

## E. Stanford ILL / Scan-on-Demand & Archive Requests (Specify 25–40 Page Plate + Text Ranges!)

All 17 remaining library/archive `"pending"` leads are grouped here. **Before submitting ILL**, confirm TOC plate count ≥20 and request only the exact 25–40 page range containing plates + original-script transcriptions:

| Pending Lead JSON | Language / Script | Target Publication / Archive | Action Needed |
|---|---|---|---|
| `africa-kikongo-vocabularium-congense.json` | Kikongo / Latin / Spanish (Latn) | *Vocabularium Latinum, Hispanicum, e Congense* (1652, BNCR) | Request BNCR manuscript scans to pair with existing Zenodo `7760773` text. |
| `africa-krio-juliohs-siza.json` | Krio (Latn) | T. Decker, *Juliohs Siza*, ed. Shrimpton & Sulayman (Umeå, 1988) | Check Stanford ILL / Umeå Krio Corpus Project. |
| `africa-north-old-nubian-ibrim.json` | Old Nubian (Coptic/Nubian) | *The Bishop, the Eparch, and the King: Old Nubian Texts from Qasr Ibrim (P.QI. IV)* | Check Stanford SearchWorks / Fairfield DigitalCommons / ILL (confirm Unicode Coptic/Nubian text layer). |
| `africa-north-tifinagh-galand.json` | Ahaggar Tamahaq (Tifinagh) | L. Galand, *Lettres au Marabout: messages touaregs au père de Foucauld* | Check Stanford ILL; verify traditional Tifinagh script transcriptions (not Latin-only!). |
| `africa-plaatje-setswana-letters.json` | Setswana (Latn) | *Sol T. Plaatje: A Life in Letters* (HIPSA) | Check Stanford ILL / HIPSA; verify ≥20 Setswana letter facsimiles + transcriptions. |
| `africa-xitsonga-ancestral-voices.json` | Xitsonga (Latn) | D. E. Kamela, *Spelonken agriculture, fishing and industries* (1940, SA Heritage) | Check Stanford ILL / SA Heritage Publishers. |
| `ancient-masada-i.json` | Aramaic / Hebrew (Aramaic/Hebr) | Y. Yadin & J. Naveh, *Masada I: The Aramaic and Hebrew Ostraca and Jar Inscriptions* (1989) | Check Stanford SearchWorks / ILL (specify 30-page plate+transcription range; verify original script). |
| `ancient-mokkan-shipping-tags.json` | Old Japanese (Hani) | *評制下荷札木簡集成* (7th-c. Japanese shipping-label wooden tablets, CiNii `BA77042594`) | Check Stanford East Asia Library / ILL. |
| `lt-avizonis-gramatikele-2022.json` | Lithuanian (Latn, hectograph) | P. Avižonis, *Lietuviška Gramatikėlė (1898–1899)* (2022 critical ed., `lituanistika.lt/content/106657`) | Download via browser / Stanford ILL. |
| `lt-avizonis-hectograph.json` | Lithuanian (Latn) | *Trumpas lietuviškos gramatikos konspektas* (LNB) | Check LNB digital reading room / ILL. |
| `lt-pabreza-geografija-2019.json` | Samogitian Lithuanian (Latn) | J. A. Pabrėža, *Geografija*, ed. R. Šepetytė (2019, `lituanistika.lt/content/78432`) | Download via browser / Stanford ILL. |
| `no-simensen-diplom.json` | Old Norwegian (Latn) | E. Simensen (ed.), *Norske diplom 1301–1310* (Menota) | Pair Menota XML transcription with Digitalarkivet / National Archives of Norway charter scans. |
| `oceania-chamorro-topping-1975.json` | Chamorro (Latn) | D. Topping, P. Ogo & B. Dungca, *Chamorro–English Dictionary* (1975, DOI `10.4225/72/56FFE38A3D269`) | Check UH Press / Stanford proxy / ILL (note: check cache dir `oceania-chamorro-topping-1975/` for any partial files). |
| `oceania-rarotongan-jps-iro.json` | Rarotongan Cook Islands Māori (Latn) | Tamuera Te Rei, *Ko to Rarotonga are-korero teia no Iro-nui-ma-oata* (JPS, 1916–1917) | Check Wayback / Auckland JPS archive + JSTOR/IA scans (same clean workflow as `L85`). |
| `oceania-rau-report-aitutakian.json` | Aitutakian Cook Islands Māori (Latn) | Raukōpū Tāria, *Rau's Report on the Work of the Cook Islands 'Orometua in Papua* (1872–1877) | Check National Library of NZ (`22764289`) / Stanford ILL. |
| `tg-ayni-intellectual-revolution.json` | Tajik Persian (Arab) | S. Ayni, *History of the Intellectual Revolution in Bukhara* (1918 MS + 2003 Tehran ed., CiNii `BA71560053`) | Check Stanford ILL / Tokyo Univ. of Foreign Studies digital archive. |
| `yucatec-calkini-okoshi.json` | Yucatec Maya (Latn) | T. Okoshi Harada (ed.), *Códice de Calkiní* (UNAM, 2009, WorldCat `521894814`) | Check Stanford Green Library / ILL (verify ≥20 facsimile plates + diplomatic Maya transcription). |

---

## F. Open / WAF Bulk Ground-Truth Hubs & Browser Click-Throughs (Fastest Batch)

All 12 WAF/open `"pending"` leads are ready for quick browser grab in one 5-minute pass (many are Zenodo/GitHub/open hubs with bundled PAGE-XML + images):

| Pending Lead JSON | Language / Script | Target Hub / URL | Why High-ROI |
|---|---|---|---|
| `index-cat2-openiti-makhzan-arab-19861912.json` | **Arabic / Persian / Ottoman / Urdu (Arab)** | OpenITI MAKHZAN (`doi.org/10.5281/zenodo.19861912`) | **Multi-stratum goldmine!** Single Zenodo grab can unlock open Tier 1.a Arabic, Persian, Ottoman, and Urdu print/MS slots. |
| `index-cat5-syriac-smmj36-18157525.json` | **Syriac (Estrangelo)** | HTR Winter School 2025 — St. Mark's Monastery 36 (`doi.org/10.5281/zenodo.18157525`) | Unlocks **Tier 1.b Syriac (currently 0/5!)**; verify non-scriptural Check 1 & ≥20 pages. |
| `index-cat5-greek-vat2228-phil130-22850225.json` | **Greek (14c Byzantine MS)** | Vat. gr. 2228 & Phil. gr. 130 (`doi.org/10.5281/zenodo.22850225`) | Directly fills open Tier 1.a **Late Byzantine / Palaeologan Greek** slot. |
| `index-cat2-heocr-hebrew-periodicals.json` | **Hebrew (Hebr)** | HeOCR Historical Hebrew Print & Periodicals (`heocr.org`) | Directly fills open Tier 1.a **Hebrew multi-column newspaper** / Rashi print slots. |
| `index-cat2-reid-bengali-print.json` | **Bengali (Beng)** | British Library REID — Early Indian Printed Documents 1713–1914 (`bl.iro.bl.uk`) | Directly fills open Tier 1.a **Early Bengali print** slot. |
| `index-cat2-utaustin-arabic-periodicals.json` | **Arabic (Arab)** | UT Austin Early 20c Arabic Periodicals (Transkribus PAGE-XML) | Directly fills open Tier 1.a **20c multi-column Arabic newspaper** slot. |
| `index-cat1-ndl-pdmocr-vertical-jpan.json` | **Japanese (Jpan)** | NDL Lab `pdmocrdataset-part1` (`github.com/ndl-lab/pdmocrdataset-part1`) | Large vertical historical Japanese print set (Meiji+). |
| `index-cat1-mcgill-18c-marginalia-18597235.json` | **English / French (Latn)** | McGill 18c Marginalia & Footnotes (`doi.org/10.5281/zenodo.18597235`) | Directly supports Category 1 + Early Modern print. |
| `en-shakespeares-world-ivt.json` | **English (Latn, 17c–18c MS)** | Shakespeare's World IVT (`doi.org/10.7910/DVN/PNTOAF`) | Harvard Dataverse; pair with Folger/LUNA scans for open Tier 1.a English slot. |
| `africa-north-magribi-o778.json` | **Egyptian Arabic (Arab, 1606 MS)** | *Dafʿ al-iṣr ʿan kalām ahl Miṣr* autograph MS O.778 (`tantawi.ru/cards.php?lang=eng`) | Fills Tier 1.a Ottoman-era Arabic scholarly MS. |
| `oceania-tahiti-te-vea-concordance.json` | **Tahitian (Latn, 1851 print)** | *Te Vea no Tahiti* (`tact.demarre-shs.fr/project/6`) | Tier 3 Polynesia gap. |
| `sk-kmet-skriptor.json` | **Slovak (Latn, 19c MS)** | Andrej Kmeť correspondence — KMEŤ-SKRIPTOR (Transkribus / SVKBB) | Tier 2 Slovak handwriting gap. |

**Additional Bulk Open Hubs to Sweep Continuously (Zero Paywall):**
- **HTR-United** (`htr-united.github.io`), **CREMMA**, **Gallicorpora**, **SBB OCR-D** (verify non-PUA Level 2 exports — see `dead-ends.jsonl`), **BDRC** (Tibetan), **Library of Congress *By the People*** (`crowd.loc.gov`), **Delpher / KB Netherlands**, **National Library of Israel**, **International Dunhuang Programme** (`idp.bl.uk` — Chinese/Tibetan/Central Asian MSS), and **British Library Endangered Archives Programme (EAP)** (`eap.bl.uk` — rich Yoruba/Igbo/Nigerian scans, e.g. Kaduna/Enugu archives; note scan-only unless paired with a published human transcription).
