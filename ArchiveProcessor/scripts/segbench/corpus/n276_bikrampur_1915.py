#!/usr/bin/env python3
"""Stage N276: Bikrampur (বিক্রমপুর), Vol. 3, No. 1 (Baishakh 1322 BS / April-May 1915 CE).

19 consecutive proofread (ProofreadPage level 3) pages (PDF pp. 9-27, issue pp. 1-19)
from the Bengali monthly literary and cultural periodical *Bikrampur*, edited by
Jogendranath Gupta (যোগেন্দ্রনাথ গুপ্ত) and published in Dhaka.

Sources (Public Domain, PD-old-60-1923):
  - Scan: Wikimedia Commons `File:বিক্রমপুর - তৃতীয় বর্ষ.pdf` (from Digital Library of India,
    uploaded by Jayanta Nath; 557 pages, 2481x3508 px; Wikidata Q117068592).
    SHA-256: 4378245cc1ff7c3c1ecb50453212f2235e534f9c838921a4b658301e5714761b
  - Ground truth: Bengali Wikisource (`bn.wikisource.org`) ProofreadPage level-3
    human-proofread pages (`পাতা:বিক্রমপুর - তৃতীয় বর্ষ.pdf/৯` through `/২৭`).
    Human proofreaders: `Integrity2020`, `Ghazilenin`, reviewed by `Bodhisattwa`
    (with automated typography cleanup by `Bodhisattwa-bot`).

Ground-truth note (Tier 2: external-human-proofread, level 3 not double-validated):
  Spot-check of PDF p. 9 against scan revealed ~3 minor human proofreader typos on
  that page (e.g. `দাড়াইয়াছিল` vs `দাঁড়াইয়াছিল`, `খার।` vs `দ্বারা`, `ধন` vs `সাধন`),
  consistent with Wikisource level-3 proofread text. ProofreadPage `<noinclude>`
  headers/footers (running headers and page numbers) are stripped per repo convention
  (see `n260_santali_wikisource.py`).
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path

STRATUM = "N276"
SOURCE = "bn-wikisource-bikrampur-1915"
PDF_SHA256 = "4378245cc1ff7c3c1ecb50453212f2235e534f9c838921a4b658301e5714761b"
PDF_PAGES = list(range(9, 28))  # 19 consecutive pages (issue pp. 1-19)

COMMONS_URL = (
    "https://commons.wikimedia.org/wiki/"
    "File:%E0%A6%AC%E0%A6%BF%E0%A6%95%E0%A7%8D%E0%A6%B0%E0%A6%AE%E0%A6%AA%E0%A7%81%E0%A6%B0_"
    "-_%E0%A6%A4%E0%A7%83%E0%A6%A4%E0%A7%80%E0%A6%AF%E0%A6%BC_%E0%A6%AC%E0%A6%B0%E0%A7%8D%E0%A6%B7.pdf"
)
BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")

DROP_TEMPLATES = {"rule", "custom rule", "dhr", "nop", "bc/s", "bc/e", "***", "gap", "ফাঁক"}
UNWRAP_TEMPLATES = {
    "c", "bc", "center", "left", "right", "l",
    "larger", "x-larger", "xx-larger", "xxxx-larger", "smaller",
    "em",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _unwrap_once(text: str) -> tuple[str, bool]:
    """Expand one innermost {{template|...}} occurrence."""
    # Find the last '{{' that has a matching '}}' with no nested '{{' inside.
    for m in re.finditer(r"\{\{([^{}]*)\}\}", text):
        inner = m.group(1)
        parts = inner.split("|")
        name = parts[0].strip().lower()
        if name in DROP_TEMPLATES:
            if name in {"gap", "ফাঁক"}:
                rep = ""
            else:
                rep = "\n"
        elif name in UNWRAP_TEMPLATES:
            # First positional arg that is not key=value
            pos = [p for p in parts[1:] if "=" not in p.split("\n", 1)[0][:15]]
            rep = pos[0] if pos else ""
        else:
            # Unexpected template: raise so we never silently drop content
            raise ValueError(f"Unhandled template: {{{{{inner[:80]}}}}}")
        return text[: m.start()] + rep + text[m.end() :], True
    return text, False


def clean_wikitext(wt: str) -> str:
    # 1. Strip <noinclude>...</noinclude> (pagequality tag + running header/footer)
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wt, flags=re.S)
    # 2. Convert <br/> / <br> to newline
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    # 2b. Strip <section .../> and <poem> / </poem> tags
    text = re.sub(r"<section\s+[^>]*/>", "", text, flags=re.I)
    text = re.sub(r"</?poem>", "", text, flags=re.I)
    # 2c. Extract <ref>...</ref> footnotes and append at bottom of page
    refs: list[str] = []
    def _collect_ref(m: re.Match[str]) -> str:
        refs.append(m.group(1).strip())
        return ""
    text = re.sub(r"<ref(?:\s+[^>]*)?>(.*?)</ref>", _collect_ref, text, flags=re.S | re.I)
    if refs:
        text = text.rstrip() + "\n\n" + "\n".join(refs)
    # 3. Iteratively unwrap templates from inside out
    for _ in range(200):
        text, changed = _unwrap_once(text)
        if not changed:
            break
    # 4. Strip wiki bold/italic markers
    text = text.replace("'''", "").replace("''", "")
    # 5. Strip leftover HTML comments if any
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    # 6. Normalize Unicode NFC and clean whitespace per line
    text = unicodedata.normalize("NFC", text)
    lines = [re.sub(r"[ \t\u00a0]+", " ", ln).strip() for ln in text.splitlines()]
    # Collapse multiple blank lines to a single blank line
    out_lines: list[str] = []
    for ln in lines:
        if ln == "":
            if out_lines and out_lines[-1] != "":
                out_lines.append("")
        else:
            out_lines.append(ln)
    return "\n".join(out_lines).strip() + "\n"


def stage(cache_dir: Path, out_dir: Path) -> None:
    pdf_path = cache_dir / "bikrampur_vol3.pdf"
    raw_path = cache_dir / "raw_pages.json"
    if not pdf_path.is_file():
        raise FileNotFoundError(f"Missing PDF: {pdf_path}")
    got_sha = sha256_file(pdf_path)
    if got_sha != PDF_SHA256:
        raise ValueError(f"PDF SHA-256 mismatch: got {got_sha}, expected {PDF_SHA256}")

    raw_pages = json.loads(raw_path.read_text(encoding="utf-8"))
    raw_sha = sha256_file(raw_path)
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    # Reuse already-rendered PNGs in cache_dir/pages if present, else render via pdftoppm
    pre_dir = cache_dir / "pages"
    rows = []
    for pn in PDF_PAGES:
        issue_p = pn - 8  # PDF p.9 = issue p.1
        page_id = f"p{pn:03d}"
        png_out = pages_dir / f"{SOURCE}__{page_id}.png"
        pre_png = pre_dir / f"p-{pn:03d}.png"
        if pre_png.is_file():
            shutil.copy2(pre_png, png_out)
        else:
            prefix = pages_dir / f"_tmp_{pn:03d}"
            subprocess.run(
                ["pdftoppm", "-png", "-r", "150", "-singlefile", "-f", str(pn), "-l", str(pn), str(pdf_path), str(prefix)],
                check=True,
            )
            (pages_dir / f"_tmp_{pn:03d}.png").rename(png_out)

        # Read PNG dimensions from IHDR header
        with png_out.open("rb") as pf:
            hdr = pf.read(24)
        width = int.from_bytes(hdr[16:20], "big")
        height = int.from_bytes(hdr[20:24], "big")

        rec = raw_pages[str(pn)]
        if rec.get("quality") not in (3, 4):
            raise ValueError(f"Page {pn} quality is {rec.get('quality')}, expected 3 or 4")
        gt_text = clean_wikitext(rec["wikitext"])
        if "{{" in gt_text or "}}" in gt_text or "<noinclude" in gt_text:
            raise ValueError(f"Leftover markup on page {pn}: {gt_text[:200]}")
        gt_out = pages_dir / f"{SOURCE}__{page_id}.txt"
        gt_out.write_text(gt_text, encoding="utf-8")

        bn_pn = str(pn).translate(BN_DIGITS)
        ref_url = f"https://bn.wikisource.org/w/index.php?oldid={rec['revid']}"
        item_url = (
            "https://bn.wikisource.org/wiki/"
            f"%E0%A6%AA%E0%A6%BE%E0%A6%A4%E0%A6%BE:"
            "%E0%A6%AC%E0%A6%BF%E0%A6%95%E0%A7%8D%E0%A6%B0%E0%A6%AE%E0%A6%AA%E0%A7%81%E0%A6%B0_"
            f"-_%E0%A6%A4%E0%A7%83%E0%A6%A4%E0%A7%80%E0%A6%AF%E0%A6%BC_%E0%A6%AC%E0%A6%B0%E0%A7%8D%E0%A6%B7.pdf/{bn_pn}"
        )
        truth_bytes = gt_text.encode("utf-8")
        rows.append(
            {
                "stratum": STRATUM,
                "source": SOURCE,
                "page_id": page_id,
                "source_page": pn,
                "source_metadata_sha256": raw_sha,
                "collection": (
                    "Bikrampur (বিক্রমপুর), Vol. 3, No. 1 (Baishakh 1322 BS / April-May 1915 CE), "
                    "ed. Jogendranath Gupta, Dhaka; Digital Library of India scan via Wikimedia Commons "
                    f"(PDF p. {pn}, issue p. {issue_p}); Bengali Wikisource ProofreadPage level-3 "
                    f"(oldid {rec['revid']})"
                ),
                "language": "Bengali",
                "script": "Beng",
                "era": "1915",
                "kind": "monthly literary and cultural periodical (letterpress print)",
                "item_url": item_url,
                "image_url": f"{COMMONS_URL}#page={pn}",
                "reference_url": ref_url,
                "licence": (
                    "Public domain (PD-old-60-1923, printed 1915); scan via Wikimedia Commons / "
                    "Digital Library of India; transcription via Bengali Wikisource (CC BY-SA 4.0)"
                ),
                "licence_permits_images": True,
                "publish_image": False,
                "convention": (
                    "19 consecutive ProofreadPage level-3 proofread pages (PDF pp. 9-27, issue pp. 1-19). "
                    "ProofreadPage <noinclude> headers/footers (running headers and page numbers) are stripped. "
                    "Footnotes from <ref> tags are moved to the bottom of the page. Layout templates unwrapped; "
                    "original spelling and punctuation kept verbatim; Unicode NFC normalized."
                ),
                "contamination": (
                    "Public DLI scan on Wikimedia Commons and public Bengali Wikisource proofread pages; "
                    "general VLM/LLM training exposure is unknown."
                ),
                "width": width,
                "height": height,
                "image_sha256": sha256_file(png_out),
                "truth_sha256": hashlib.sha256(truth_bytes).hexdigest(),
                "truth_chars": len(gt_text),
                "truth_lines": gt_text.count("\n"),
            }
        )

    pairs_path = out_dir / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    total_chars = sum(r["truth_chars"] for r in rows)
    print(f"Staged {len(rows)} pages for {STRATUM} ({total_chars} GT chars) -> {pairs_path}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--cache-dir",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-bikrampur",
    )
    ap.add_argument(
        "--out-dir",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-bikrampur/staged",
    )
    args = ap.parse_args()
    stage(args.cache_dir, args.out_dir)


if __name__ == "__main__":
    main()
