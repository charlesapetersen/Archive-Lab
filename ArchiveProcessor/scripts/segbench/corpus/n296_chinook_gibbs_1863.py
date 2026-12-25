#!/usr/bin/env python3
"""Deterministic builder for N296 — Dictionary of the Chinook Jargon (George Gibbs, 1863).

Slices 12 crisp, footnote-free, single-column Chinook Jargon–English
(ISO 639-3: chn, Pacific Northwest trade language) dictionary pages (printed pp. 1–12) from:
  - Public-domain scan: Internet Archive `dictionaryofchin00gibb_0.pdf`
    (Shea's Library of American Linguistics, Vol. XII; New York: Cramoisy Press, 1863;
     Library of Congress copy; offset PDF page = printed page + 22;
     300 DPI -> 2,000 px long edge RGB JPEG q=92;
     PDF SHA-256 f17633c246ce8f9184a118658f1cdc92a39dd84ccdd551a11c39bd733d7ed46a)
  - Human-proofread transcription: Project Gutenberg #15672 (PGDP;
    HTML SHA-256 printed in pack_meta.json)

Ground-truth convention per page:
  - Running headers and page numbers excluded ("DICTIONARY OF THE CHINOOK JARGON.",
    "PART I. CHINOOK—ENGLISH.", page digits); p. 1 opening title block included.
  - PGDP `~` bold/small-caps markers stripped cleanly; HTML tags stripped; NFC normalized.
  - Visually verified Check 1 restorations against the 1863 Cramoisy Press scans:
    acute/circumflex phonetic accents, `æ` ligatures, and verified PG typos
    (e.g. `Kwah'-nioe` -> `Kwáh-nice`, `a slick or stone` -> `a stick or stone`).
  - Kept conservatively at Tier 2 (external-human-unreviewed) even after visual
    diacritic/typo audit of all 12 pages.
"""

from __future__ import annotations

import hashlib
import html as htmllib
import json
import re
import subprocess
import unicodedata
from pathlib import Path

from PIL import Image

SCRATCH = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-chinook-gibbs1863"
PDF_PATH = SCRATCH / "dictionaryofchin00gibb_0.pdf"
HTML_PATH = SCRATCH / "pg15672-images.html"
PACK_DIR = SCRATCH / "pack" / "N296"
PDF_OFFSET = 22

# Exact contiguous PG #15672 element ranges per printed page (pp. 1–12).
PAGE_RANGES: list[tuple[int, int, int]] = [
    (1, 0, 17),     # Title/Part I + A. Ah-ha .. B. Bloom
    (2, 17, 37),    # Boat .. C. Chuk-kin
    (3, 37, 55),    # Close .. E. Ee'-na
    (4, 55, 74),    # Ee'-na-poo .. H. Hóol-hool
    (5, 74, 87),    # House .. Hy'-kwa
    (6, 87, 103),   # I. Ik'-kik .. Its'-woot
    (7, 103, 120),  # K. Kah .. Kau'-py
    (8, 120, 140),  # Ka-wák .. Klah-hanie'
    (9, 140, 157),  # Kla'-how-ya .. Klik'-wal-lie
    (10, 157, 173), # Klim-in'-a-whit .. Kok'-shut
    (11, 173, 183), # Kon'-a-way .. Kun'-sih
    (12, 183, 205), # Kush'-is .. Kwutl
]

# Visually verified Check 1 accent, ligature, spacing, and typo restorations
# against the 1863 Cramoisy Press letterpress scans (PDF pp. 23–34).
CHECK1_FIXES: dict[int, list[tuple[str, str]]] = {
    1: [
        ("PART I. CHINOOK-ENGLISH.", "A DICTIONARY\nOF THE\nCHINOOK JARGON.\nPART I. CHINOOK—ENGLISH."),
        ("E-EH.", "E-ÉH."),
        ("Al-ah,", "Al-áh,"),
        ("KLABOTE.", "KLABOTÉ."),
        ("An-ah,", "An-áh,"),
        ("Ad-de-dah.", "Ad-de-dáh."),
        ("A-yah-whul,", "A-yáh-whul,"),
        ("Ay-keh-nam.See EH-KAH-NAM.", "Ay-kéh-nam. See EH-KAH-NAM."),
        ("Be-be,", "Bé-be,"),
    ],
    2: [
        ("Kansik mika chahko?", "Kansih mika chahko?"),
        ("Chah'-ko,", "Chah′-ko,"),
        ("Chak chak,", "Chák-chak,"),
        ("Chihalia,", "Chihalis,"),
        ("TSUKAEN.", "TSUKÆN."),
    ],
    3: [
        ("Coo'-ley,", "Coo′-ley,"),
        ("De-late, or De-lett,", "De-láte, or De-létt,"),
        ("Di-aub,", "Di-áub,"),
        ("Dol'-la, or Tah-la,", "Dól′-la, or Táh-la,"),
        ("dolla siaghost,", "dolla siághost,"),
        ("Eh-kah-nam,", "Eh-káh-nam,"),
        ("EKOLI.", "ÉKOLI."),
    ],
    4: [
        ("YELAAN.", "YÈLAÁN."),
        ("E-lann,", "E-lánn,"),
        ("E-salt'h, or Ye-salt'h,", "E-sált′h, or Ye-sált′h,"),
        ("GREASE, fat, grease, or oil.", "GREASE. Fat, grease, or oil."),
        ("Hah-lakl,", "Háh-lakl,"),
        ("chahko hallakl", "chahko hahlakl"),
        ("Haht-haht,", "Háht-haht,"),
        ("Hak-at-shum,", "Hák-at-shum,"),
        ("Quaere u. d.", "Quære u. d."),
        ("Hee'-hee,", "Hee′-hee,"),
        ("Hoh-hoh,", "Hóh-hoh,"),
        ("Ho-ku-melh,", "Hó-ku-melh,"),
        ("Hool-hool,", "Hóol-hool,"),
        ("Klikatat. KHOILKHOIL.", "Klikatat, KHOILKHOIL."),
    ],
    5: [
        ("Hul-o-i-ma,", "Hul-ó-i-ma,"),
        ("Hy-iu,", "Hy-iú,"),
    ],
    6: [
        ("IKKIK.A fish-hook.", "IKKIK. A fish-hook."),
    ],
    7: [
        ("Kah'-kwa,", "Káh-kwa,"),
        ("T'KANAWE.", "T′KANAWÉ."),
        ("Kahp-ho,", "Káhp-ho,"),
        ("Kah-ta,", "Káh-ta,"),
        ("KATA.", "KÁTA."),
        ("Kal-ak-a-lah'-ma,", "Kal-ak-a-láh-ma,"),
        ("Kal-a-kwah'-tie,", "Kal-a-kwáh-tie,"),
        ("KALAKALA.", "KALÁKALA."),
        ("Kam-ass, or La-kam-ass,", "Kám-ass, or Lá-kam-ass,"),
        ("Kam-ooks,", "Kám-ooks,"),
        ("KLKABOKES.", "KLKÁBOKES."),
        ("Kap-su-al-la.", "Kap-su-ál-la."),
        ("Quaere u. d.", "Quære u. d."),
        ("Kat-suk, or Kot-suk,", "Kát-suk, or Kót-suk,"),
    ],
    8: [
        ("Ka-wak,", "Ka-wák,"),
        ("KAUAK.", "KÁUAK."),
        ("Kaw-ka-wak,", "Káw-ka-wak,"),
        ("KAKAWAK.", "KÁKAWAK."),
        ("Kee-kwil-lie,", "Keé-kwil-lie,"),
        ("OKWEPOWA;", "OKWÉPOWA;"),
        ("EKESO.", "EKÉSO."),
        ("Keh-wa,", "Kéh-wa,"),
        ("Quaere u. d.", "Quære u. d."),
        ("Ka-la-pi,", "Ká-la-pi,"),
        ("Keh-tsie.", "Kéh-tsie."),
        ("Kim'-ta, or Kim-tah',", "Kim′-ta, or Kim-tah′,"),
        ("Ki'-nootl, or Ki'-noos,", "Ki′-nootl, or Ki′-noos,"),
        ("Kish-kish,", "Kísh-kish,"),
    ],
    9: [
        ("Kla-how'-yum,", "Kla-hów-yum,"),
        ("KLAHAUIA.", "KLAHÂUIA."),
        ("Klah'-wa,", "Kláh-wa,"),
        ("Klak'-sta,", "Klák-sta,"),
        ("Klak'-wun, or Kleh-kwan,", "Klák-wun, or Kléh-kwan,"),
        ("Klas'-ka,", "Klás-ka,"),
        ("KLAT-OUKH.", "KLAT-ÖUKH."),
        ("teahwit,", "teáhwit,"),
        ("Kla-whap,", "Kla-wháp,"),
    ],
    10: [
        ("Klogh-klogh,", "Klógh-klogh,"),
        ("OKLOKHKLO.", "OKLÓKHKLO."),
        ("Klo-nass,", "Klo-náss,"),
        ("teahwit,", "teáhwit,"),
        ("KWACHITL.", "KWÁCHITL."),
    ],
    11: [
        ("KANAWE.", "KÁNAWÉ."),
        ("Ko-sah,", "Kó-sah,"),
        ("EKOSAKH.", "EKÓSAKH."),
        ("Kopah.", "Kopáh."),
        ("Kame-taks,", "Káme-taks,"),
        ("KUNSEUKH.", "KUNSÉUKH."),
    ],
    12: [
        ("KWANISUM;", "KWÁNISUM;"),
        ("KWALISIM.", "KWÁLISIM."),
        ("Kwah'-nice,", "Kwáh-nice,"),
        ("Kwah'-nioe,", "Kwáh-nice,"),
        ("Kwahta,", "Kwáhta,"),
        ("Kweh-kweh,", "Kwéh-kweh,"),
        ("OKWEKWE", "OKWÉKWE"),
        ("Kwek-wi-ens,", "Kwék-wi-ens,"),
        ("Kweo-kweo,", "Kwéo-kwéo,"),
        ("KWOLAN;", "KWOLÁN;"),
        ("a slick or stone", "a stick or stone"),
        ("To push or squeeze,", "To pusk or squeeze,"),
    ],
}

# Characters distinctive of Gibbs's 1863 phonetic orthography.
PHONETIC_MARKERS = set("áéíóúàèâöæÁÉÍÓÚÀÈÂÖÆ′")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_elements() -> list[str]:
    raw = HTML_PATH.read_text(encoding="utf-8", errors="replace")
    start = raw.find('id="id00075"')
    end = raw.find("PART II. ENGLISH-CHINOOK.")
    assert start != -1 and end != -1 and start < end, "Could not locate Part I boundaries"
    chunk = raw[start:end]
    els = re.findall(r"<(?:p|h[2-5])[^>]*>(.*?)</(?:p|h[2-5])>", chunk, re.S)
    out: list[str] = []
    for e in els:
        # Remove line breaks inside paragraphs and strip tags + PGDP ~ markers
        t = re.sub(r"<br\s*/?>", " ", e, flags=re.I)
        t = re.sub(r"<[^>]+>", "", t)
        t = htmllib.unescape(t).replace("~", "").replace("\xa0", " ")
        t = " ".join(t.split())
        out.append(t)
    return out


def render_page(printed_page: int, out_jpg: Path) -> tuple[int, int]:
    pdf_page = printed_page + PDF_OFFSET
    tmp_prefix = out_jpg.with_suffix("")
    subprocess.run(
        [
            "pdftoppm",
            "-png",
            "-r",
            "200",
            "-f",
            str(pdf_page),
            "-l",
            str(pdf_page),
            "-singlefile",
            str(PDF_PATH),
            str(tmp_prefix),
        ],
        check=True,
    )
    png_path = tmp_prefix.with_suffix(".png")
    with Image.open(png_path) as im:
        im = im.convert("RGB")
        w, h = im.size
        long_edge = max(w, h)
        if long_edge > 2000:
            scale = 2000.0 / long_edge
            im = im.resize((round(w * scale), round(h * scale)), Image.Resampling.LANCZOS)
        im.save(out_jpg, format="JPEG", quality=92, optimize=True)
        size = im.size
    png_path.unlink()
    return size


def main() -> None:
    assert PDF_PATH.exists(), f"Missing PDF: {PDF_PATH}"
    assert HTML_PATH.exists(), f"Missing HTML: {HTML_PATH}"

    img_dir = PACK_DIR / "images"
    out_gt = PACK_DIR / "gt"
    img_dir.mkdir(parents=True, exist_ok=True)
    out_gt.mkdir(parents=True, exist_ok=True)

    els = extract_elements()
    assert len(els) >= 205, f"Unexpected element count: {len(els)}"

    pdf_sha = sha256_file(PDF_PATH)
    html_sha = sha256_file(HTML_PATH)

    manifest_rows: list[dict] = []
    digest_h = hashlib.sha256()
    total_chars = 0
    total_markers = 0

    for printed_page, s_idx, e_idx in PAGE_RANGES:
        page_id = f"p{printed_page:02d}"
        text = "\n".join(els[s_idx:e_idx])
        for old, new in CHECK1_FIXES.get(printed_page, []):
            if old in text:
                text = text.replace(old, new, 1)
        text = unicodedata.normalize("NFC", text).strip() + "\n"

        gt_path = out_gt / f"{page_id}.txt"
        gt_path.write_text(text, encoding="utf-8")

        img_path = img_dir / f"{page_id}.jpg"
        w, h = render_page(printed_page, img_path)

        img_sha = sha256_file(img_path)
        gt_sha = sha256_file(gt_path)
        markers = sum(1 for c in text if c in PHONETIC_MARKERS)
        total_chars += len(text)
        total_markers += markers

        digest_h.update(f"{page_id}:{img_sha}:{gt_sha}\n".encode("utf-8"))

        manifest_rows.append(
            {
                "stratum": "N296",
                "page_id": page_id,
                "printed_page": printed_page,
                "pdf_page": printed_page + PDF_OFFSET,
                "image": f"images/{page_id}.jpg",
                "image_sha256": img_sha,
                "width": w,
                "height": h,
                "gt": f"gt/{page_id}.txt",
                "gt_sha256": gt_sha,
                "chars": len(text),
                "phonetic_markers": markers,
                "source_id": "dictionaryofchin00gibb_0",
                "source_pdf_sha256": pdf_sha,
                "gt_source": "pg15672",
                "gt_source_sha256": html_sha,
                "publish_image": False,
            }
        )

    draw_digest = digest_h.hexdigest()

    (PACK_DIR / "manifest.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in manifest_rows),
        encoding="utf-8",
    )

    pack_meta = {
        "stratum": "N296",
        "title": "Dictionary of the Chinook Jargon, or, Trade Language of Oregon (George Gibbs, 1863)",
        "language": "Chinook Jargon (ISO 639-3: chn)",
        "script": "Latin (19c Cramoisy Press phonetic dictionary)",
        "pages": len(manifest_rows),
        "printed_pages": "1-12",
        "pdf_pages": "23-34",
        "total_chars": total_chars,
        "total_phonetic_markers": total_markers,
        "draw_digest": draw_digest,
        "source_pdf": "dictionaryofchin00gibb_0.pdf",
        "source_pdf_url": "https://archive.org/download/dictionaryofchin00gibb_0/dictionaryofchin00gibb_0.pdf",
        "source_pdf_sha256": pdf_sha,
        "gt_source": "pg15672-images.html",
        "gt_source_url": "https://www.gutenberg.org/cache/epub/15672/pg15672-images.html",
        "gt_source_sha256": html_sha,
        "license": "Public domain (1863 publication; Library of Congress copy; PG #15672)",
        "publish_image": False,
    }
    (PACK_DIR / "pack_meta.json").write_text(
        json.dumps(pack_meta, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print(
        f"Staged N296: {len(manifest_rows)} pages, {total_chars} chars, "
        f"{total_markers} phonetic markers, draw_digest={draw_digest}"
    )


if __name__ == "__main__":
    main()
