#!/usr/bin/env python3
"""Stage N422: Willem Piso & Georg Marcgrave, Historia Naturalis Brasiliae (1648).

Slot: la-type-17c-18c-scholarly (Tier 1.a Latin; type, Latn, 1500–1750).
Source: Public Domain Wikimedia Commons PDF (sha1 e87b866f8f7ec2a0fdbd213eecf7589c2654c8a9)
paired with human-proofread la.wikisource.org ProofreadPage quality=3 transcriptions.

Selection: 12 pure-prose folio pages spanning the prefatory dedication (PDF pp. 12–13)
and Book I of De Medicina Brasiliensi (PDF pp. 21, 22, 23, 24, 25, 27, 29, 31, 34, 35),
preserving literal long-s (ſ), ligatures (æ/œ/Æ), ampersand (&), inline Greek phrases,
and New World botanical/medical Neo-Latin terminology. Zero illustrations/tables.
"""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata

from PIL import Image

import extension_manifest as ext

STRATUM = "N422"
SOURCE = "wikisource-la-piso-historia-naturalis-1648"
PDF_SHA256 = "f854d49da24b95228a1c26afad81059dd0d8fdf237e78f03960489ebef3b6aa2"
COMMONS_URL = "https://commons.wikimedia.org/wiki/File:Historia_Naturalis_Brasiliae_(1648).pdf"
WIKI_FILE = "Historia Naturalis Brasiliae (1648).pdf"

# 12 pure-prose folio pages (level=3 human-proofread on la.wikisource.org)
SELECTED_PAGES: tuple[tuple[int, str, str], ...] = (
    (12, "dedication", "Dedication f. [)(4]v"),
    (13, "dedication", "Dedication f. [)(5]r"),
    (21, "lib1-p03", "De Medicina Brasil. Lib. I, p. 3"),
    (22, "lib1-p04", "De Medicina Brasil. Lib. I, p. 4"),
    (23, "lib1-p05", "De Medicina Brasil. Lib. I, p. 5"),
    (24, "lib1-p06", "De Medicina Brasil. Lib. I, p. 6"),
    (25, "lib1-p07", "De Medicina Brasil. Lib. I, p. 7"),
    (27, "lib1-p09", "De Medicina Brasil. Lib. I, p. 9"),
    (29, "lib1-p11", "De Medicina Brasil. Lib. I, p. 11"),
    (31, "lib1-p13", "De Medicina Brasil. Lib. I, p. 13"),
    (34, "lib1-p16", "De Medicina Brasil. Lib. I, p. 16"),
    (35, "lib1-p17", "De Medicina Brasil. Lib. I, p. 17"),
)

SIMPLE_TEMPLATES = {
    "s": "\u017f",  # long s ſ
    "ae": "æ",
    "AE": "Æ",
    "oe": "œ",
    "OE": "Œ",
    "et": "&",
    "dhr": "\n\n",
}


def expand_templates(text: str) -> str:
    """Deterministically expand la.wikisource ProofreadPage templates from inside out."""
    # Iteratively expand innermost {{...}} pairs.
    pattern = re.compile(r"\{\{([^{}]*)\}\}")
    for _ in range(16):
        def _repl(match: re.Match[str]) -> str:
            inner = match.group(1)
            parts = inner.split("|")
            name = parts[0].strip()
            args = parts[1:]
            if name in SIMPLE_TEMPLATES and not args:
                return SIMPLE_TEMPLATES[name]
            if name == "pt":
                # {{pt|displayed_on_page|transcluded_full_word}} -> page-visible text
                return args[0] if args else ""
            if name in ("larger", "Larger", "sc", "c", "Gothica", "Is", "small"):
                return args[0] if args else ""
            if name in ("rh", "Rh"):
                return ""
            raise ValueError(f"Unhandled wikitext template: {{{{{inner}}}}}")

        new_text, count = pattern.subn(_repl, text)
        if count == 0:
            return new_text
        text = new_text
    raise ValueError("Template expansion exceeded max iterations")


def clean_wikitext(raw: str) -> str:
    """Extract NFC diplomatic body text from a la.wikisource ProofreadPage revision."""
    # Remove <noinclude>...</noinclude> (pagequality tags, running headers, catchwords).
    text = re.sub(r"<noinclude>.*?</noinclude>", "", raw, flags=re.S)
    # Remove <section .../> markers.
    text = re.sub(r"<section\b[^>]*/?>", "", text)
    # Expand templates deterministically.
    text = expand_templates(text)
    # Strip wiki italics/bold markers.
    text = text.replace("'''", "").replace("''", "")
    # Guard against residual markup.
    for tok in ("{{", "}}", "[[", "]]", "<", ">"):
        if tok in text:
            raise ValueError(f"Residual markup token {tok!r} in extracted text")
    # Normalize paragraph breaks and intra-paragraph whitespace.
    paras = []
    for block in re.split(r"\n\s*\n+", text.strip()):
        joined = " ".join(block.split())
        if joined:
            paras.append(joined)
    out = unicodedata.normalize("NFC", "\n\n".join(paras))
    if not out or "\u017f" not in out:
        raise ValueError("Extracted text is empty or unexpectedly lacks long-s")
    return out


def stage(source_dir: Path, stage_dir: Path, stratum: str) -> dict:
    meta_path = source_dir / "candidate_pages.json"
    pages_raw = json.loads(meta_path.read_text(encoding="utf-8"))
    pages_out_dir = stage_dir / "pages"
    pages_out_dir.mkdir(parents=True, exist_ok=True)

    records = []
    for pdf_page, slug, label in SELECTED_PAGES:
        entry = pages_raw[str(pdf_page)]
        if entry["level"] < 3:
            raise ValueError(f"PDF p.{pdf_page} has quality level {entry['level']} < 3")
        text = clean_wikitext(entry["wikitext"])
        png_path = source_dir / "pages" / f"p{pdf_page:03d}-{pdf_page:03d}.png"
        if not png_path.exists():
            raise FileNotFoundError(f"Missing rendered page image: {png_path}")

        stem = f"piso-1648-p{pdf_page:03d}-{slug}"
        jpg_path = pages_out_dir / f"{stem}.jpg"
        with Image.open(png_path) as im:
            rgb = im.convert("RGB")
            rgb.save(jpg_path, format="JPEG", quality=92, optimize=True)
            width, height = rgb.size

        img_bytes = jpg_path.read_bytes()
        rev_id = entry["revid"]
        wiki_url = f"https://la.wikisource.org/w/index.php?title={entry['title'].replace(' ', '_')}&oldid={rev_id}"
        records.append(
            ext.StagedPage(
                stem,
                img_bytes,
                text,
                {
                    "work": "Willem Piso & Georg Marcgrave, Historia Naturalis Brasiliae (1648)",
                    "work_id": "piso-historia-naturalis-brasiliae-1648",
                    "printer": "Franciscus Hackius & Ludovicus Elzevirius (Leiden & Amsterdam)",
                    "label": label,
                    "pdf_page": pdf_page,
                    "item_url": COMMONS_URL,
                    "reference_url": wiki_url,
                    "wikisource_page": entry["title"],
                    "wikisource_revid": rev_id,
                    "wikisource_url": wiki_url,
                    "commons_url": COMMONS_URL,
                    "source_pdf_sha256": PDF_SHA256,
                    "reference_source_sha256": sha256(entry["wikitext"].encode("utf-8")).hexdigest(),
                    "reference_page_id": f"p{pdf_page:03d}",
                    "proofread_level": entry["level"],
                    "proofreader": entry.get("user"),
                    "width": width,
                    "height": height,
                    "image_sha256": sha256(img_bytes).hexdigest(),
                    "long_s_count": text.count("\u017f"),
                    "cluster_id": f"{stratum}:piso-1648",
                    "era": "1648",
                },
            )
        )

    return ext.stage_stratum(
        stage_dir,
        records,
        fields={
            "stratum": stratum,
            "source": SOURCE,
            "collection": "Wikimedia Commons / la.wikisource.org",
            "edition_id": SOURCE,
            "language": "Latin",
            "script": "Latn",
            "acquisition_medium": "direct_scan",
            "modality": "print",
            "kind": (
                "17c Neo-Latin scientific, medical & natural-history folio treatise "
                "(Elzevier roman & italic print, literal long-s, ligatures, inline Greek)"
            ),
            "licence": (
                "Public domain (1648 printed book; Wikimedia Commons PD scan). "
                "Human-proofread transcriptions from la.wikisource.org (CC BY-SA 4.0)."
            ),
            "convention": (
                "Diplomatic printed body text from la.wikisource.org ProofreadPage quality=3 "
                "revisions: preserves literal long-s ({{s}} -> ſ U+017F), ligatures "
                "({{ae}}->æ, {{AE}}->Æ, {{oe}}->œ), ampersand ({{et}}->&), inline Greek, "
                "and page-visible fragments ({{pt|displayed|...}}). Running headers, "
                "signatures, and catchwords inside <noinclude> omitted. Italics/bold markup "
                "removed; paragraph breaks and Unicode NFC normalized."
            ),
            "contamination": (
                "Public Wikimedia Commons scan and Wikisource text. Opaque LLM pretraining "
                "exposure is unknown; exclude any reader explicitly trained on Wikisource "
                "Latin or Historia Naturalis Brasiliae. Exclude julioalonzom/lector-4b-v2 "
                "from independent evaluation only if its training includes Piso 1648."
            ),
            "gt_origin": "external-human-verified",
            "track": "depth",
            "publish_image": True,
            "licence_permits_images": True,
        },
        image_checks={"fmt": "JPEG", "min_side": 1000},
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    stage(args.source, args.stage, args.stratum)


if __name__ == "__main__":
    main()
