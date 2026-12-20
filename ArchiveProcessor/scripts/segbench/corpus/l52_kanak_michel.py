"""Restore 21 clean printed Kanak-French vocabulary and numeral pages (1885) from Louise Michel."""
import argparse
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import time
import unicodedata
import urllib.parse
import urllib.request

SOURCE = "fr-wikisource-michel-canaques-1885"
DJVU_FILENAME = "Michel_-_Légendes_et_chants_de_gestes_canaques,_1885.djvu"
DJVU_URL = "https://upload.wikimedia.org/wikipedia/commons/2/22/Michel_-_L%C3%A9gendes_et_chants_de_gestes_canaques%2C_1885.djvu"
DJVU_SHA1 = "c50cc1de8e5ddbb8bc06baff1b9fdfccd6eba9b2"
USER_AGENT = "ArchiveSuiteBenchResearch/1.0 (https://github.com/charlesapetersen/Archive-Lab)"

# 21 clean q3 proofread pages from "Fragments de Vocabulaires" and "Numérations diverses"
# (DjVu leaves 171-200; New Caledonia / Melanesia Kanak-French bilingual wordlists & numerals).
# Excluded: p. 166 (curly brace spanning 3 lines), p. 167-170/172/174-175/182/184/201 (coquille templates),
# p. 179/185/188 (< 200 chars), p. 194 (Arabic-numeral comparison rather than Kanak).
SELECTED_PAGES = (
    171, 173, 176,          # II: Grande Terre / Canala, Ouroué, Dotio, Neheli
    177, 178,               # III: Balade
    180, 181,               # IV: Honaïlou (Houaïlou / Ajië)
    183,                    # V: Pouébo
    186, 187,               # VI: Hinguiene (Hienghène)
    189, 190, 191, 192, 193,# VII: Île des Pins
    195, 196, 197, 198, 199, 200,  # Numérations diverses (Houaïlou, Kanala, Île Maré, Balade, Thio)
)

RENDER_SIZE = "1600x2600"


def _norm(s: str) -> str:
    s = s.replace("\xa0", " ")
    s = re.sub(r"[ \t\r\n]+", " ", s).strip()
    return unicodedata.normalize("NFC", s)


class _PageExtractor(HTMLParser):
    """Extract clean reading-order body text from fr.wikisource action=parse HTML."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_pagetext = False
        self.pagetext_depth = 0
        self.skip_depth = 0
        self.in_table = 0
        self.in_cell = False
        self.cell_buf: list[str] = []
        self.row_cells: list[str] = []
        self.para_buf: list[str] = []
        self.lines: list[str] = []

    def _flush_para(self) -> None:
        txt = _norm("".join(self.para_buf))
        self.para_buf.clear()
        if txt:
            self.lines.append(txt)

    def _append(self, text: str) -> None:
        if self.in_cell:
            self.cell_buf.append(text)
        else:
            self.para_buf.append(text)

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

        if tag == "table":
            if self.in_table == 0:
                self._flush_para()
            self.in_table += 1
            return

        if self.in_table > 0:
            if tag == "tr":
                self.row_cells = []
            elif tag in ("td", "th"):
                self.in_cell = True
                self.cell_buf = []
            elif tag == "br" and self.in_cell:
                self.cell_buf.append(" ")
            return

        if tag == "br":
            self._append("\n")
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

        if self.in_table > 0:
            if tag in ("td", "th") and self.in_cell:
                c = _norm("".join(self.cell_buf))
                if c:
                    self.row_cells.append(c)
                self.in_cell = False
                self.cell_buf = []
            elif tag == "tr":
                if self.row_cells:
                    self.lines.append(" ".join(self.row_cells))
                self.row_cells = []
            elif tag == "table":
                self.in_table -= 1
            return

        if tag in ("p", "h1", "h2", "h3", "h4", "h5", "h6", "div"):
            self._flush_para()

    def handle_data(self, data: str) -> None:
        if self.in_pagetext and self.skip_depth == 0:
            self._append(data)


def extract_page_text(html: str) -> str:
    ext = _PageExtractor()
    ext.feed(html)
    # Clean stray spaces around newlines inside flushed headings like "III\n\nBalade."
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
    title = f"Page:Michel - Légendes et chants de gestes canaques, 1885.djvu/{page}"
    params = urllib.parse.urlencode({
        "action": "parse",
        "page": title,
        "prop": "text|revid|categories",
        "format": "json",
        "formatversion": 2,
    })
    url = f"https://fr.wikisource.org/w/api.php?{params}"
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


def build_stage(djvu_path: Path, html_dir: Path, out_dir: Path, pages: tuple[int, ...] = SELECTED_PAGES) -> list[dict]:
    from PIL import Image

    out_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    for page in pages:
        png_path = out_dir / f"{page:03d}.png"
        if not png_path.exists():
            ppm_path = out_dir / f"{page:03d}.ppm"
            subprocess.run(
                ["ddjvu", "-format=ppm", "-page", str(page), "-size", RENDER_SIZE, str(djvu_path), str(ppm_path)],
                check=True,
            )
            with Image.open(ppm_path) as im:
                im.save(png_path, format="PNG")
            ppm_path.unlink()

        with Image.open(png_path) as im:
            width, height = im.size

        parse_path = html_dir / f"{page:03d}.json"
        if parse_path.exists():
            data = json.loads(parse_path.read_text(encoding="utf-8"))
        else:
            data = fetch_parse_json(page)
            parse_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            time.sleep(0.8)

        parse = data["parse"]
        revid = int(parse["revid"])
        text = extract_page_text(parse["text"])
        txt_path = out_dir / f"{page:03d}.txt"
        txt_path.write_text(text + "\n", encoding="utf-8")

        rows.append({
            "stratum": "L52",
            "source": SOURCE,
            "page_id": f"{page:03d}",
            "djvu_page": page,
            "kind": "print",
            "language": "Kanak languages (New Caledonia) / French",
            "script": "Latn",
            "era": "19th century (1885)",
            "tier": 2,
            "wikisource_quality": "q3",
            "wikisource_revid": revid,
            "item_url": f"https://fr.wikisource.org/wiki/Page:Michel_-_L%C3%A9gendes_et_chants_de_gestes_canaques,_1885.djvu/{page}?oldid={revid}",
            "work_url": "https://fr.wikisource.org/wiki/Livre:Michel_-_L%C3%A9gendes_et_chants_de_gestes_canaques,_1885.djvu",
            "edition_url": "https://commons.wikimedia.org/wiki/File:Michel_-_L%C3%A9gendes_et_chants_de_gestes_canaques,_1885.djvu",
            "collection": "Louise Michel — Légendes et chants de gestes canaques, Fragments de Vocabulaires & Numérations diverses (Paris, 1885, Gallica / French Wikisource)",
            "width": width,
            "height": height,
            "image_path": str(png_path),
            "truth_path": str(txt_path),
            "image_sha256": sha256_file(png_path),
            "truth_sha256": sha256_text(text + "\n"),
            "truth_chars": len(text),
            "licence": "Public domain book (Paris, 1885; Louise Michel, d. 1905; Gallica / Wikimedia Commons DjVu); French Wikisource ProofreadPage transcriptions (CC BY-SA 4.0). publish_image: false.",
            "licence_permits_images": True,
            "publish_image": False,
        })
    pairs_path = out_dir / "source-pairs.jsonl"
    pairs_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("djvu", type=Path)
    ap.add_argument("html_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--verify-manifest", type=Path, default=None)
    args = ap.parse_args()

    rows = build_stage(args.djvu, args.html_dir, args.out_dir)
    print(f"Wrote {len(rows)} rows to {args.out_dir / 'source-pairs.jsonl'} ({sum(r['truth_chars'] for r in rows)} chars)")
    if args.verify_manifest:
        expected = {}
        for line in args.verify_manifest.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("stratum") == "L52":
                expected[r["page_id"]] = r
        assert len(expected) == len(rows), f"count mismatch: {len(expected)} vs {len(rows)}"
        for r in rows:
            exp = expected[r["page_id"]]
            assert r["image_sha256"] == exp["image_sha256"], f"img mismatch {r['page_id']}"
            assert r["truth_sha256"] == exp["truth_sha256"], f"txt mismatch {r['page_id']}"
        print("Verified 100% SHA-256 match against manifest.")


if __name__ == "__main__":
    main()
