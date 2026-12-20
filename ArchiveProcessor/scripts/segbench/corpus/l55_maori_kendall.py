"""Restore 40 clean printed Maori-English vocabulary pages (1820) from Kendall & Lee."""
import argparse
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

SOURCE = "en-wikisource-kendall-maori-1820"
PDF_FILENAME = "A Grammar and Vocabulary of the Language of New Zealand.pdf"
PDF_URL = "https://upload.wikimedia.org/wikipedia/commons/6/65/A_Grammar_and_Vocabulary_of_the_Language_of_New_Zealand.pdf"
PDF_SHA1 = "2752d69b5cf918da56fcf47f5de8ce1c3c3c7e31"
PDF_SHA256 = "602642e73c9c71f33da72001059315ff4127a6375b0f6cd5734d1468f686ff63"
USER_AGENT = "ArchiveSuiteBenchResearch/1.0 (https://github.com/charlesapetersen/Archive-Lab)"

# 40 clean single-column Maori-English vocabulary pages (PDF leaves 153-244, printed pp. 136-227):
# 8 note/table/bracket-free q4 (Validated) pages + 32 evenly spaced clean q3 (Proofread) pages
# covering A through W/NG. Excluded: catechism/questions (p. 146-148), p. 150 (gutter fragments on left),
# p. 213 (unclosed Wikisource {{outdent| template), p. 245 (handwritten pencil gloss "Seven"),
# p. 247 (Rhodes House Oxford Library stamp over FINIS.), and pages with <ref>/sic/brackets.
Q4_PAGES = frozenset({214, 215, 216, 222, 223, 240, 241, 244})
SELECTED_PAGES = (
    # q4 (8) + evenly spaced q3 (32) = 40 pages, sorted by PDF leaf order
    153, 154, 156, 159, 161, 164, 166, 169, 172, 175,
    177, 180, 183, 185, 188, 190, 193, 196, 198, 201,
    204, 206, 209, 211, 212, 214, 215, 216, 219, 222,
    223, 225, 228, 231, 234, 235, 238, 240, 241, 244,
)


def _norm(s: str) -> str:
    s = s.replace("\xa0", " ")
    s = re.sub(r"[ \t\r\n]+", " ", s).strip()
    return unicodedata.normalize("NFC", s)


class _PageExtractor(HTMLParser):
    """Extract clean reading-order body text from en.wikisource action=parse HTML."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_pagetext = False
        self.pagetext_depth = 0
        self.skip_depth = 0
        self.para_buf: list[str] = []
        self.lines: list[str] = []

    def _flush_para(self) -> None:
        txt = _norm("".join(self.para_buf))
        self.para_buf.clear()
        if txt:
            self.lines.append(txt)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        ad = dict(attrs)
        cls = (ad.get("class") or "").split()
        style = (ad.get("style") or "").replace(" ", "").lower()

        if not self.in_pagetext:
            if tag == "div" and "pagetext" in cls:
                self.in_pagetext = True
                self.pagetext_depth = 1
            return

        if tag == "div":
            self.pagetext_depth += 1

        if self.skip_depth > 0:
            if tag in ("style", "script", "div", "span"):
                self.skip_depth += 1
            return

        if tag in ("style", "script") or "prp-page-qualityheader" in cls or "visibility:hidden" in style:
            if tag not in ("br", "hr"):
                self.skip_depth = 1
            return

        if tag == "br":
            self.para_buf.append("\n")
        elif tag in ("p", "h1", "h2", "h3", "h4", "h5", "h6", "div"):
            self._flush_para()

    def handle_endtag(self, tag: str) -> None:
        if not self.in_pagetext:
            return

        if self.skip_depth > 0:
            if tag in ("style", "script", "div", "span"):
                self.skip_depth -= 1
            return

        if tag == "div":
            self.pagetext_depth -= 1
            if self.pagetext_depth == 0:
                self._flush_para()
                self.in_pagetext = False
                return

        if tag in ("p", "h1", "h2", "h3", "h4", "h5", "h6", "div"):
            self._flush_para()

    def handle_data(self, data: str) -> None:
        if self.in_pagetext and self.skip_depth == 0:
            self.para_buf.append(data)


def extract_page_text(html: str) -> str:
    ext = _PageExtractor()
    ext.feed(html)
    cleaned: list[str] = []
    for line in ext.lines:
        for sub in line.splitlines():
            s = _norm(sub)
            if s:
                cleaned.append(s)
    return "\n".join(cleaned)


def sha256_file(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def sha256_text(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


def fetch_parse_json(page: int) -> dict:
    title = f"Page:{PDF_FILENAME}/{page}"
    params = urllib.parse.urlencode({
        "action": "parse",
        "page": title,
        "prop": "text|revid|categories",
        "format": "json",
        "formatversion": 2,
    })
    url = f"https://en.wikisource.org/w/api.php?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(int(e.headers.get("Retry-After", "8")) + 2)
            else:
                raise
    raise RuntimeError(f"429 retries exhausted for page {page}")


def extract_pdf_page_image(pdf_path: Path, page: int, out_png: Path, tmp_prefix: Path) -> None:
    """Extract the native 600 DPI 1-bit page scan (image 0), omitting Google's footer overlay."""
    subprocess.run(
        ["pdfimages", "-png", "-f", str(page), "-l", str(page), str(pdf_path), str(tmp_prefix)],
        check=True,
    )
    candidates = sorted(tmp_prefix.parent.glob(f"{tmp_prefix.name}-*.png"))
    if not candidates:
        raise RuntimeError(f"No embedded images extracted for PDF page {page}")
    # Main scan is always the first/largest image; remove extra watermark overlays.
    main_img = candidates[0]
    main_img.replace(out_png)
    for extra in candidates[1:]:
        extra.unlink()


def build_stage(pdf_path: Path, html_dir: Path, out_dir: Path, pages: tuple[int, ...] = SELECTED_PAGES) -> list[dict]:
    from PIL import Image

    out_dir.mkdir(parents=True, exist_ok=True)
    html_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    for page in pages:
        png_path = out_dir / f"{page:03d}.png"
        if not png_path.exists():
            extract_pdf_page_image(pdf_path, page, png_path, out_dir / f"_tmp_{page:03d}")

        with Image.open(png_path) as im:
            width, height = im.size

        parse_path = html_dir / f"{page:03d}.json"
        if parse_path.exists():
            data = json.loads(parse_path.read_text(encoding="utf-8"))
        else:
            data = fetch_parse_json(page)
            parse_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            time.sleep(0.5)

        parse = data["parse"]
        revid = int(parse["revid"])
        text = extract_page_text(parse["text"])
        txt_path = out_dir / f"{page:03d}.txt"
        txt_path.write_text(text + "\n", encoding="utf-8")

        quality = "q4" if page in Q4_PAGES else "q3"
        tier = 1 if quality == "q4" else 2
        rows.append({
            "stratum": "L55",
            "source": SOURCE,
            "page_id": f"{page:03d}",
            "pdf_page": page,
            "kind": "print",
            "language": "Māori / English",
            "script": "Latn",
            "era": "19th century (1820)",
            "tier": tier,
            "wikisource_quality": quality,
            "wikisource_revid": revid,
            "item_url": f"https://en.wikisource.org/wiki/Page:A_Grammar_and_Vocabulary_of_the_Language_of_New_Zealand.pdf/{page}?oldid={revid}",
            "work_url": "https://en.wikisource.org/wiki/Index:A_Grammar_and_Vocabulary_of_the_Language_of_New_Zealand.pdf",
            "edition_url": "https://commons.wikimedia.org/wiki/File:A_Grammar_and_Vocabulary_of_the_Language_of_New_Zealand.pdf",
            "collection": "Thomas Kendall & Samuel Lee — A Grammar and Vocabulary of the Language of New Zealand (London: Church Missionary Society / R. Watts, 1820; Google Books e9ANAAAAQAAJ / English Wikisource)",
            "width": width,
            "height": height,
            "image_path": str(png_path),
            "truth_path": str(txt_path),
            "image_sha256": sha256_file(png_path),
            "truth_sha256": sha256_text(text + "\n"),
            "truth_chars": len(text),
            "licence": "Public domain book (London, 1820; Thomas Kendall d. 1832, Samuel Lee d. 1852; Google Books / Wikimedia Commons PDF); English Wikisource ProofreadPage transcriptions (CC BY-SA 4.0). publish_image: false.",
            "licence_permits_images": True,
            "publish_image": False,
        })
    pairs_path = out_dir / "source-pairs.jsonl"
    pairs_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf", type=Path)
    ap.add_argument("html_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--verify-manifest", type=Path, default=None)
    args = ap.parse_args()

    rows = build_stage(args.pdf, args.html_dir, args.out_dir)
    print(f"Wrote {len(rows)} rows to {args.out_dir / 'source-pairs.jsonl'} ({sum(r['truth_chars'] for r in rows)} chars)")
    if args.verify_manifest:
        expected = {}
        for line in args.verify_manifest.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("stratum") == "L55":
                expected[r["page_id"]] = r
        assert len(expected) == len(rows), f"count mismatch: {len(expected)} vs {len(rows)}"
        for r in rows:
            exp = expected[r["page_id"]]
            assert r["image_sha256"] == exp["image_sha256"], f"img mismatch {r['page_id']}"
            assert r["truth_sha256"] == exp["truth_sha256"], f"txt mismatch {r['page_id']}"
        print("Verified 100% SHA-256 match against manifest.")


if __name__ == "__main__":
    main()
