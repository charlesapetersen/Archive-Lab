"""Restore 20 clean printed Mota–English grammar, dictionary & index pages (1896) from Codrington & Palmer."""
import argparse
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import unicodedata
import urllib.parse

SOURCE = "en-wikisource-codrington-mota-1896"
DJVU_FILENAME = (
    "A dictionary of the language of Mota, Sugarloaf Island, Banks' Islands; "
    "Robert Henry Codrington, John Palmer; 1896; London, Society for Promoting Christian Knowledge.djvu"
)
DJVU_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/2/29/"
    "A_dictionary_of_the_language_of_Mota%2C_Sugarloaf_Island%2C_Banks%27_Islands%3B_"
    "Robert_Henry_Codrington%2C_John_Palmer%3B_1896%3B_London%2C_Society_for_Promoting_Christian_Knowledge.djvu"
)
DJVU_SHA1 = "0d794a262583171ce21129b5ac2410736c9daf91"
DJVU_SHA256 = "6fc1c7a34161de55c869e889cdaaab7f57d9f9332b4ad7d883109a445a13a72a"

# 20 clean q3 ProofreadPage leaves (Slgrandson & Womtelo only; Melanesia / Vanuatu, Banks Islands, 1896):
# - Front-matter linguistic keys (2 pp.): 12 (References to Places and Languages), 13 (Abbreviations)
# - Short Grammar, single-column (11 pp.): 14-23, 25
# - Mota Dictionary, 2-column (5 pp.): 36, 118, 130, 160, 297
# - English-Mota Index, 2-column (2 pp.): 315, 319
# Excluded: p. 7, 8, 9, 11, 127 (CharlesSpencer pages with OCR typos such as 'clanger' for 'danger',
# 'woe' for 'we', 'no-granagana' for 'no-ganagana'), p. 10 (<ref> footnote), p. 24 ('vamei' for
# 'varuei'), p. 27 ('mine'/'aha' typos).
# Note: p. 18 retains the single verbatim Wikisource typo 'oieia' (scan: 'neia') with zero LLM edits.
SELECTED_PAGES = (
    12, 13,
    14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 25,
    36, 118, 130, 160, 297,
    315, 319,
)

PINNED_REVIDS = {
    12: 15978807,
    13: 15978808,
    14: 15978809,
    15: 15978810,
    16: 15978811,
    17: 15978812,
    18: 15978813,
    19: 15978814,
    20: 15978815,
    21: 15978816,
    22: 15978817,
    23: 15978819,
    25: 15978822,
    36: 15978828,
    118: 15978830,
    130: 15978832,
    160: 15978833,
    297: 15978834,
    315: 15978835,
    319: 15978838,
}


def _norm(s: str) -> str:
    s = s.replace("\xa0", " ")
    s = re.sub(r"[ \t\r\n]+", " ", s).strip()
    return unicodedata.normalize("NFC", s)


class _PageExtractor(HTMLParser):
    """Extract clean reading-order body text from en.wikisource action=parse HTML.

    Preserves column 1 then column 2 top-to-bottom on {{multicol}} HTML tables,
    omits ProofreadPage quality header, <style>, and empty spacer nodes.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_pagetext = False
        self.pagetext_depth = 0
        self.skip_depth = 0
        self.in_table = 0
        self.in_tr = False
        self.in_cell = False
        self.cell_lines: list[str] = []
        self.para_buf: list[str] = []
        self.lines: list[str] = []
        self.table_is_multicol = False
        self.row_cells: list[list[str]] = []
        self.table_rows: list[list[list[str]]] = []

    def _active_buf(self) -> list[str]:
        return self.para_buf

    def _emit_line(self, txt: str) -> None:
        txt = _norm(txt)
        if not txt:
            return
        if self.in_cell:
            self.cell_lines.append(txt)
        else:
            self.lines.append(txt)

    def _flush_para(self) -> None:
        if self.para_buf:
            self._emit_line("".join(self.para_buf))
            self.para_buf.clear()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        amap = dict(attrs)
        cls = (amap.get("class") or "").split()

        if not self.in_pagetext:
            if tag == "div" and "pagetext" in cls:
                self.in_pagetext = True
                self.pagetext_depth = 1
            return

        if tag == "div":
            self.pagetext_depth += 1

        if self.skip_depth > 0:
            self.skip_depth += 1
            return

        if tag in ("style", "script") or "prp-page-qualityheader" in cls or "wst-nop" in cls or "mw-editsection" in cls:
            self.skip_depth = 1
            return

        if tag == "table":
            self._flush_para()
            self.in_table += 1
            if self.in_table == 1:
                self.table_rows = []
                style = (amap.get("style") or "") + " " + " ".join(cls)
                self.table_is_multicol = "multicol" in style
            return

        if self.in_table == 1 and tag == "tr":
            self.in_tr = True
            self.row_cells = []
            return

        if self.in_table == 1 and tag in ("td", "th"):
            self._flush_para()
            self.in_cell = True
            self.cell_lines = []
            return

        if tag in ("p", "div", "li", "dl", "dt", "dd", "h1", "h2", "h3", "h4", "hr"):
            self._flush_para()
        elif tag == "br":
            self._flush_para()

    def handle_endtag(self, tag: str) -> None:
        if not self.in_pagetext:
            return

        if self.skip_depth > 0:
            self.skip_depth -= 1
            if tag == "div":
                self.pagetext_depth -= 1
                if self.pagetext_depth == 0:
                    self.in_pagetext = False
            return

        if self.in_table == 1 and tag in ("td", "th") and self.in_cell:
            self._flush_para()
            self.in_cell = False
            self.row_cells.append(self.cell_lines)
            self.cell_lines = []
            return

        if self.in_table == 1 and tag == "tr" and self.in_tr:
            self.in_tr = False
            if self.row_cells:
                self.table_rows.append(self.row_cells)
                self.row_cells = []
            return

        if tag == "table" and self.in_table > 0:
            if self.in_table == 1:
                # For 1-row multicol layout tables, emit column 1 lines then column 2 lines.
                if len(self.table_rows) == 1 and len(self.table_rows[0]) >= 2:
                    for col in self.table_rows[0]:
                        self.lines.extend(col)
                else:
                    for row in self.table_rows:
                        joined = " ".join(" ".join(cell) for cell in row if cell)
                        if joined:
                            self.lines.append(_norm(joined))
                self.table_rows = []
                self.table_is_multicol = False
            self.in_table -= 1
            return

        if tag in ("p", "div", "li", "dl", "dt", "dd", "h1", "h2", "h3", "h4"):
            self._flush_para()

        if tag == "div":
            self.pagetext_depth -= 1
            if self.pagetext_depth == 0:
                self._flush_para()
                self.in_pagetext = False

    def handle_data(self, data: str) -> None:
        if self.in_pagetext and self.skip_depth == 0:
            self.para_buf.append(data)

    def extract(self, html: str) -> str:
        self.feed(html)
        self._flush_para()
        return "\n".join(self.lines)


def sha256_file(path: Path) -> str:
    h = sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


def png_dimensions(path: Path) -> tuple[int, int]:
    out = subprocess.check_output(["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(path)], text=True)
    w = int(re.search(r"pixelWidth:\s+(\d+)", out).group(1))
    h = int(re.search(r"pixelHeight:\s+(\d+)", out).group(1))
    return w, h


def build_stage(djvu_path: Path, html_dir: Path, out_dir: Path) -> list[dict]:
    out_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    slug = urllib.parse.quote(DJVU_FILENAME.replace(" ", "_"), safe="',;()")
    for page in SELECTED_PAGES:
        revid = PINNED_REVIDS[page]
        html_path = html_dir / f"{page:03d}.html"
        if not html_path.exists():
            raise FileNotFoundError(f"Missing cached HTML: {html_path}")
        html = html_path.read_text(encoding="utf-8")
        text = _PageExtractor().extract(html)
        assert len(text) >= 200, f"p.{page} unexpectedly short: {len(text)} chars"

        png_path = out_dir / f"{page:03d}.png"
        if not png_path.exists():
            tiff_path = out_dir / f"{page:03d}.tiff"
            subprocess.run(
                ["ddjvu", "-format=tiff", f"-page={page}", "-mode=color", str(djvu_path), str(tiff_path)],
                check=True,
            )
            subprocess.run(
                ["sips", "-s", "format", "png", str(tiff_path), "--out", str(png_path)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            tiff_path.unlink()

        width, height = png_dimensions(png_path)
        txt_path = out_dir / f"{page:03d}.txt"
        txt_path.write_text(text + "\n", encoding="utf-8")

        rows.append({
            "stratum": "L61",
            "source": SOURCE,
            "page_id": f"{page:03d}",
            "djvu_page": page,
            "kind": "print",
            "language": "Mota / English",
            "script": "Latn",
            "era": "19th century (1896)",
            "tier": 2,
            "wikisource_quality": "q3",
            "wikisource_revid": revid,
            "item_url": f"https://en.wikisource.org/wiki/Page:{slug}/{page}?oldid={revid}",
            "work_url": f"https://en.wikisource.org/wiki/Index:{slug}",
            "edition_url": f"https://commons.wikimedia.org/wiki/File:{slug}",
            "collection": (
                "Robert Henry Codrington & John Palmer — A Dictionary of the Language of Mota, "
                "Sugarloaf Island, Banks' Islands (London: SPCK, 1896; Wikimedia Commons DjVu / English Wikisource)"
            ),
            "width": width,
            "height": height,
            "image_path": str(png_path),
            "truth_path": str(txt_path),
            "image_sha256": sha256_file(png_path),
            "truth_sha256": sha256_text(text + "\n"),
            "truth_chars": len(text),
            "licence": (
                "Public domain book (London: Society for Promoting Christian Knowledge, 1896; "
                "R. H. Codrington d. 1922, J. Palmer d. 1902; Wikimedia Commons DjVu); "
                "English Wikisource ProofreadPage transcriptions (CC BY-SA 4.0). publish_image: false."
            ),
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
            if r.get("stratum") == "L61":
                expected[r["page_id"]] = r
        assert len(expected) == len(rows), f"count mismatch: {len(expected)} vs {len(rows)}"
        for r in rows:
            exp = expected[r["page_id"]]
            assert r["image_sha256"] == exp["image_sha256"], f"img mismatch {r['page_id']}"
            assert r["truth_sha256"] == exp["truth_sha256"], f"txt mismatch {r['page_id']}"
        print("Verified 100% SHA-256 match against manifest.")


if __name__ == "__main__":
    main()
