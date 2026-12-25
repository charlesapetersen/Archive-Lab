#!/usr/bin/env python3
"""Stage N320: Awadhi early 20th-c. letterpress epic verse (Padmavat, 1924).

Source:
  Malik Muhammad Jayasi (c. 1477-1542), Jayasi Granthavali (Padmavat), edited by
  Ramchandra Shukla. Varanasi: Nagari Pracharini Sabha, 1924.
  Digitized scan on Wikimedia Commons: File:जायसी ग्रंथावली.djvu (Public domain).
  Human-proofread (q=3) transcription on Hindi Wikisource:
  https://hi.wikisource.org/wiki/विषयसूची:जायसी_ग्रंथावली.djvu

12 crisp, spread-out Awadhi chaupai-doha verse pages (DjVu pp. 186, 192, 198,
200, 210, 216, 222, 228, 234, 240, 246, 252; printed pp. 4-70), with 960px-wide
RGB JPEGs from Wikimedia Commons DjVu. Classic secular epic romance (Padmavat),
non-scriptural.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import unicodedata

from PIL import Image

STRATUM = "N320"
SOURCE = "padmavat-1924"
SELECTED_PAGES = [186, 192, 198, 200, 210, 216, 222, 228, 234, 240, 246, 252]
DEFAULT_RAW = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/awadhi-padmavat-1924/raw"
DEFAULT_STAGE = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/awadhi-padmavat-1924/stage"
DEV_DIGITS = str.maketrans("0123456789", "०१२३४५६७८९")

# Check 5 visually verified transcription fixes against the 960px Commons scans
# (applied deterministically to base hi.wikisource ProofreadPage q=3 revisions).
PAGE_FIXES: dict[int, list[tuple[str, str]]] = {
    186: [
        ("जौ न होत पुरुष उजारा", "जौ न होत अस पुरुष उजारा"),
        ("दुइ जग तरा नावँ जहि लीन्हा", "दुइ जग तरा नावँ जेहि लीन्हा"),
        ("लिखा कुरान जो आायत सुनी॥.", "लिखा कुरान जो आयत सुनी॥"),
        ("जो पुरान विधि पटवा सोई पढ़त गरंथ", "जो पुरान विधि पठवा सोई पढ़त गरंथ"),
    ],
    192: [
        ("देखी सब राउन अमराऊ", "देखा सब राउन अमराऊ"),
        ("हारिल बनवै आपन हारा", "हारिल बिनवै आपन हारा"),
        ("पैग पैग पर कुआँ बाबरी", "पैग पैग पर कुआँ बावरी"),
        ("मठ मंडप चहँ पास सँवारे", "मठ मंडप चहुँ पास सँवारे"),
        ("भरा समद अस अति अवगाहा", "भरा समुद अस अति अवगाहा"),
        ("उतरह चढ़हि लोग चहुँ फेरी", "उतरहिं चढ़हिं लोग चहुँ फेरी"),
        ("जड़ के पास की पेडी।", "जड़ के पास की पेड़ी।"),
    ],
    198: [
        ("सुगंध बास भरी रही अपूरी", "सुगंध बास भरि रही अपूरी"),
        ("चित्र कोरि कै पाँतिहि पाँती", "चित्र कोरि कै पाँतिहिं पाँती"),
        ("निसि दिन रहरिं दीप जनु बरे", "निसि दिन रहहिं दीप जनु बरे"),
    ],
    200: [
        ("भैं पदमावति पंडित गुनी", "भै पदमावति पंडित गुनी"),
        ("अहौ इंद्र सिवलोक", "अहौं इंद्र सिवलोक"),
        ("कासौं करौं बरीक॥४॥", "कासौं करौं बरोक॥४॥"),
        ("सुथा एक पदमावति ठाऊँ", "सुआ एक पदमावति ठाऊँ"),
        ("भैं उनंत पदमावति बारी", "भै उनंत पदमावति बारी"),
        ("ससि माथे हाइ दूइज बैठी", "ससि माथे होइ दूइज बैठी"),
        ("नासिक कौर, कँवल मुख सोहा", "नासिक कीर, कँवल मुख सोहा"),
    ],
    210: [
        ("औ जानहिं तन हाइहि नासू", "औ जानहिं तन होइहि नासू"),
        ("बाम्हन एक सुआ लइ आवा", "बाम्हन एक सुआ लेइ आवा"),
        ("कंचनबरन अनूप सोहाबा", "कंचनबरन अनूप सोहावा"),
        ("विप्र असीस विनति औधारा", "विप्र असीस बिनति औधारा"),
        ("सुआ जोउ नहिं करों निनारा", "सुआ जीउ नहिं करों निनारा"),
    ],
    216: [
        ("राजै कहा सत्य कह सूआ", "राजै कहा सत्य कहु सूआ"),
        ("होइ मुख रात सत्य के बीता", "होइ मुख रात सत्य के बाता"),
        ("असत न भाखड़ काउ", "असत न भाखहु काउ"),
        ("दहँ काकर अनियाउ", "दहुँ काकर अनियाउ"),
        ("हौं सत लइ निसरेउँ एहि बूते", "हौं सत लेइ निसरेउँ एहि बूते"),
        ("पदुम गंध ससि बिधि औतारी", "पदुम गंध ससि विधि औतारी"),
        ("तत हटियर, दुहूँ जगत लेइ जावँ", "तत हरियर, दुहूँ जगत लेइ जावँ"),
        ("घर घर सब होइ जो हानी", "घर घर सब के होइ जो हानी"),
        ("सवै बखान तहाँ कर, कहत सो मौसौं आव", "सबै बखान तहाँ कर, कहत सो मोसौं आव"),
        ("चहाँ दीप वह देखा", "चहौं दीप वह देखा"),
    ],
    222: [
        ("रिग, जजु, साम, अथरवन साहाँ", "रिग, जजु, साम, अथरवन माहाँ"),
        ("स्रवन सीप दृढ़ दीप सँवारे", "स्रवन सीप दुइ दीप सँवारे"),
        ("जनौ भरी कचपचिआ सीपी", "जनौ भरी कचपचिया सीपी"),
        ("खन खिन जबहिं कीर सिर गहे", "खिन खिन जबहिं कीर सिर गहे"),
        ("काँपति बीज दुऔ बिसि रहै", "काँपति बीजु दुऔ बिसि रहै"),
        ("साँवे = साने, गूंधे।", "साँधे = साने, गूंधे।"),
        ("खुरौरा = खाँड़ के", "खरौरा = खाँड़ के"),
        ("कपचिया = कृत्तिका नक्षत्र", "कचपचिया = कृत्तिका नक्षत्र"),
    ],
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def dev_num(n: int) -> str:
    return str(n).translate(DEV_DIGITS)


def strip_templates(text: str) -> str:
    """Unwrap simple Wikisource wrapper templates while preserving inner text."""
    # Remove decorative horizontal rules / dividers
    text = re.sub(r"\{\{(?:rule|dhr)(?:\|[^{}]*)?\}\}", "", text, flags=re.I)
    text = re.sub(r"\{\{gap(?:\|[^{}]*)?\}\}", " ", text, flags=re.I)
    # Iteratively unwrap {{Block center|...}}, {{center|...}}, {{c|...}}, {{larger|...}}
    for _ in range(8):
        prev = text
        text = re.sub(
            r"\{\{(?:[Bb]lock\s+cent(?:er|re)|[Cc]ent(?:er|re)|[Cc]|larger|smaller|Outdent)\|([^{}]*)\}\}",
            r"\1",
            text,
        )
        if text == prev:
            break
    # Remove any remaining bare templates
    text = re.sub(r"\{\{[^{}]*\}\}", "", text)
    return text


def parse_wikisource_page(wiki: str, page_num: int) -> str:
    """Extract clean page text: verse body followed by printed bottom footnotes."""
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wiki, flags=re.S)
    body = body.replace("</poem>", "").replace("<poem>", "")
    body = body.replace("<br>", "\n").replace("<br/>", "\n").replace("<br />", "\n")
    body = body.replace("&nbsp;", " ")
    body = strip_templates(body)
    body = re.sub(r"'{2,3}", "", body)

    # Collapse tabs/multiple spaces per line, drop empty leading/trailing lines,
    # keeping at most a single blank line before the footnote block.
    raw_lines = [re.sub(r"\s+", " ", ln).strip() for ln in body.splitlines()]
    lines: list[str] = []
    prev_blank = False
    for ln in raw_lines:
        if not ln:
            if lines and not prev_blank:
                lines.append("")
                prev_blank = True
        else:
            lines.append(ln)
            prev_blank = False
    while lines and not lines[-1]:
        lines.pop()

    text = "\n".join(lines) + "\n"
    text = unicodedata.normalize("NFC", text)

    for old, new in PAGE_FIXES.get(page_num, []):
        if old not in text:
            raise ValueError(f"page {page_num}: expected fix target not found: {old!r}")
        text = text.replace(old, new, 1)

    return text


def build_stage(raw_dir: Path, stage_dir: Path) -> None:
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    for p in SELECTED_PAGES:
        wiki_path = raw_dir / f"p{p:03d}.wiki"
        img_path = raw_dir / f"p{p:03d}.jpg"
        if not wiki_path.is_file():
            raise FileNotFoundError(f"missing wikitext: {wiki_path}")
        if not img_path.is_file():
            raise FileNotFoundError(f"missing image: {img_path}")

        wiki_raw = wiki_path.read_text(encoding="utf-8")
        if 'pagequality level="3"' not in wiki_raw and 'pagequality level="4"' not in wiki_raw:
            raise ValueError(f"page {p} is not Wikisource q=3/4 proofread")

        truth_text = parse_wikisource_page(wiki_raw, p)
        if not truth_text.strip():
            raise ValueError(f"empty text parsed for page {p}")
        for bad in ("{{", "}}", "<ref", "<poem", "<noinclude", "<pagequality"):
            if bad in truth_text:
                raise ValueError(f"unstripped markup {bad!r} in page {p}")

        page_id = f"p{p:03d}"
        stem = f"{SOURCE}__{page_id}"
        out_img = pages_dir / f"{stem}.jpg"
        out_txt = pages_dir / f"{stem}.txt"

        img_bytes = img_path.read_bytes()
        truth_bytes = truth_text.encode("utf-8")
        out_img.write_bytes(img_bytes)
        out_txt.write_bytes(truth_bytes)

        with Image.open(out_img) as im:
            width, height = im.size

        img_sha = sha256_bytes(img_bytes)
        txt_sha = sha256_bytes(truth_bytes)
        ref_url = f"https://hi.wikisource.org/wiki/पृष्ठ:जायसी_ग्रंथावली.djvu/{dev_num(p)}"
        img_url = f"https://commons.wikimedia.org/wiki/File:जायसी_ग्रंथावली.djvu#page={p}"

        rows.append({
            "collection": (
                "Wikimedia Commons / Hindi Wikisource — Malik Muhammad Jayasi, "
                "Jayasi Granthavali (Padmavat), ed. Ramchandra Shukla (Varanasi: "
                "Nagari Pracharini Sabha, 1924; Wikisource ProofreadPage q=3 "
                "human-proofread edition with Check 5 scan-verified corrections)"
            ),
            "contamination": (
                "Clean of CHURRO-DS cbeaba69 (107 shards / 99,491 rows; 0 Awadhi records, "
                "0 metadata hits, 0 passage hits across 439 anchors, 0 image SHA-256 hits, "
                "0 intradraw matches across 66 pairs [0 borderline], 0 held-out perceptual "
                "matches across 28,080 pairs [0 borderline], 20 benign text_identifier_hits "
                "[19 French laliberte + 1 jayadeva1926_004]; 61.67 MB peak RSS). Audit: "
                "execution-plans/items/W52.bench-expand-slices/n320-awadhi-padmavat-1924-churro-audit.json."
            ),
            "convention": (
                "12 clean, spread-out Awadhi chaupai-doha letterpress pages (DjVu pp. "
                "186, 192, 198, 200, 210, 216, 222, 228, 234, 240, 246, 252; printed "
                "pp. 4-70) with 960px-wide RGB JPEG scans from Commons DjVu. Ground "
                "truth extracted deterministically by n320_awadhi_padmavat_1924.py from "
                "Hindi Wikisource ProofreadPage q=3 revisions with visually verified "
                "Check 5 typo fixes: running headers (<noinclude>{{rh|...}}</noinclude>) "
                "and decorative rules stripped, verse body preserved top-to-bottom "
                "followed by printed bottom footnotes, NFC-normalized. Secular epic "
                "romance (Padmavat, non-scriptural; Check 1 pass)."
            ),
            "document_date": "1924",
            "document_type": "Printed Awadhi epic verse (chaupai-doha with footnotes)",
            "era": "1924 print edition (early 20th-century Varanasi letterpress, Awadhi verse)",
            "era_bucket": "1900_1950",
            "height": height,
            "image_sha256": img_sha,
            "image_url": img_url,
            "item_url": "https://hi.wikisource.org/wiki/विषयसूची:जायसी_ग्रंथावली.djvu",
            "kind": "20th-century printed book (Awadhi Devanagari letterpress verse, 1924)",
            "language": "Awadhi",
            "licence": "Public domain (1924 print; Wikimedia Commons PD tag; hi.wikisource q=3 text CC BY-SA 4.0)",
            "licence_permits_images": True,
            "page_id": page_id,
            "printed_page": p - 182,
            "publication_city": "Varanasi",
            "publication_country": "India",
            "publish_image": False,
            "reference_url": ref_url,
            "script": "Deva",
            "source": SOURCE,
            "source_filename": f"File:जायसी ग्रंथावली.djvu#page={p}",
            "stratum": STRATUM,
            "track": "breadth",
            "truth_chars": len(truth_text),
            "truth_lines": len(truth_text.splitlines()),
            "truth_sha256": txt_sha,
            "width": width,
            "work_url": "https://hi.wikisource.org/wiki/विषयसूची:जायसी_ग्रंथावली.djvu",
        })

    pairs_path = stage_dir / "source-pairs.jsonl"
    pairs_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in rows) + "\n",
        encoding="utf-8",
    )
    print(f"Staged {len(rows)} pages into {stage_dir}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW)
    ap.add_argument("--stage-dir", type=Path, default=DEFAULT_STAGE)
    args = ap.parse_args()
    build_stage(args.raw_dir, args.stage_dir)


if __name__ == "__main__":
    main()
