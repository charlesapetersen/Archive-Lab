"""Restore 28 clean printed Victorian Aboriginal language pages (1878) from Brough Smyth Vol. II."""
import argparse
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import subprocess
import time
import unicodedata
import urllib.parse
import urllib.request

SOURCE = "en-wikisource-aboriginesofvictoria02"
DJVU_FILENAME = "Aboriginesofvictoria02.djvu"
DJVU_URL = "https://upload.wikimedia.org/wikipedia/commons/1/19/Aboriginesofvictoria02.djvu"
DJVU_SHA1 = "fa0f0b76d488b7f04e497d6b832e58f086c5a6a3"
USER_AGENT = "ArchiveSuiteBench/1.0 (https://github.com/cp1; research)"

# 26 clean q3 proofread pages from the Language section (pp. 8–48 in book pagination; DjVu leaves 24–64).
# Excluded: p. 52 (Wikisource typo "Mam bawja" for "Mam banya"), p. 55 ("Haqenauer" for "Hagenauer"),
# p. 68 (Wikisource running-header typo "TASMANIA"), pages with <ref> footnotes or [[File: images,
# and pages with editorial brackets.
SELECTED_PAGES = (
    24, 25, 26, 28, 29, 30,          # Comparative dialect vocabulary tables (4-6 cols)
    32, 33, 35, 36, 37,              # Numerals, pronouns, dialect prose & interjections
    41, 42, 43, 44, 46, 47,          # Vocabulary, pronouns, phrases & numerals
    53,                              # Murray / Gippsland sentences
    54, 57, 58, 59,                  # Flora/fauna wordlists & verb tenses
    61, 62, 63, 64,                  # Two-column Aboriginal-English vocabulary (column-major)
)

TWO_COL_PAIR_PAGES = frozenset({61, 62, 63, 64})
RENDER_SIZE = "1600x2600"


def _norm(s: str) -> str:
    s = s.replace("\xa0", " ")
    s = re.sub(r"[ \t\r\n]+", " ", s).strip()
    return unicodedata.normalize("NFC", s)


class _PageExtractor(HTMLParser):
    """Extract clean reading-order text from Wikisource action=parse HTML."""

    def __init__(self, two_col_pairs: bool = False) -> None:
        super().__init__(convert_charrefs=True)
        self.two_col_pairs = two_col_pairs
        self.in_pagetext = False
        self.pagetext_depth = 0
        self.skip_depth = 0
        self.in_rh = False
        self.rh_depth = 0
        self.rh_parts: list[str] = []
        self.in_table = 0
        self.in_row = False
        self.in_cell = False
        self.cell_buf: list[str] = []
        self.row_cells: list[str] = []
        self.table_rows: list[list[str]] = []
        self.para_buf: list[str] = []
        self.lines: list[str] = []

    def _flush_para(self) -> None:
        txt = _norm("".join(self.para_buf))
        self.para_buf.clear()
        if txt:
            self.lines.append(txt)

    def _flush_table(self) -> None:
        rows = self.table_rows
        self.table_rows = []
        if not rows:
            return
        if self.two_col_pairs and sum(1 for r in rows if len(r) == 4) >= 10:
            left_lines: list[str] = []
            right_lines: list[str] = []
            for r in rows:
                if len(r) == 4:
                    l_txt = " ".join(c for c in r[:2] if c)
                    r_txt = " ".join(c for c in r[2:] if c)
                    if l_txt:
                        left_lines.append(l_txt)
                    if r_txt:
                        right_lines.append(r_txt)
                else:
                    merged = " ".join(c for c in r if c)
                    if merged:
                        left_lines.append(merged)
            self.lines.extend(left_lines)
            self.lines.extend(right_lines)
        else:
            for r in rows:
                merged = " ".join(c for c in r if c)
                if merged:
                    self.lines.append(merged)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        ad = dict(attrs)
        cls = (ad.get("class") or "").split()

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

        if tag in ("style", "script") or "prp-page-qualityheader" in cls:
            self.skip_depth = 1
            return

        if tag == "div" and "wst-rh" in cls:
            self._flush_para()
            self.in_rh = True
            self.rh_depth = 1
            self.rh_parts.clear()
            return

        if self.in_rh:
            if tag == "div":
                self.rh_depth += 1
            return

        if tag == "table":
            if self.in_table == 0:
                self._flush_para()
            self.in_table += 1
            return

        if self.in_table > 0:
            if tag == "tr":
                self.in_row = True
                self.row_cells = []
            elif tag in ("td", "th"):
                self.in_cell = True
                self.cell_buf = []
            elif tag == "br" and self.in_cell:
                self.cell_buf.append(" ")
            return

        if tag == "br":
            self.para_buf.append(" ")
        elif tag in ("p", "h1", "h2", "h3", "h4", "h5", "h6", "li"):
            self._flush_para()

    def handle_endtag(self, tag: str) -> None:
        if not self.in_pagetext:
            return

        if self.skip_depth > 0:
            if tag in ("style", "script", "div", "span"):
                self.skip_depth -= 1
            return

        if self.in_rh:
            if tag == "div":
                self.rh_depth -= 1
                if self.rh_depth == 0:
                    self.in_rh = False
                    rh = _norm(" ".join(p for p in self.rh_parts if p))
                    if rh:
                        self.lines.append(rh)
            return

        if self.in_table > 0:
            if tag in ("td", "th") and self.in_cell:
                self.in_cell = False
                self.row_cells.append(_norm("".join(self.cell_buf)))
                self.cell_buf.clear()
            elif tag == "tr" and self.in_row:
                self.in_row = False
                if any(self.row_cells):
                    self.table_rows.append(self.row_cells)
                self.row_cells = []
            elif tag == "table":
                self.in_table -= 1
                if self.in_table == 0:
                    self._flush_table()
            return

        if tag in ("p", "h1", "h2", "h3", "h4", "h5", "h6", "li"):
            self._flush_para()
        elif tag == "div":
            self.pagetext_depth -= 1
            if self.pagetext_depth == 0:
                self._flush_para()
                self.in_pagetext = False

    def handle_data(self, data: str) -> None:
        if not self.in_pagetext or self.skip_depth > 0:
            return
        if self.in_rh:
            t = data.strip()
            if t:
                self.rh_parts.append(t)
        elif self.in_cell:
            self.cell_buf.append(data)
        elif self.in_table == 0:
            self.para_buf.append(data)

    def text(self) -> str:
        self._flush_para()
        if self.table_rows:
            self._flush_table()
        return "\n".join(self.lines) + "\n"


def extract_page_text(html: str, page_num: int) -> bytes:
    """Convert Wikisource action=parse HTML for one page to clean NFC UTF-8 plain text."""
    # Drop MediaWiki parser report / HTML comments
    html = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    ext = _PageExtractor(two_col_pairs=(page_num in TWO_COL_PAIR_PAGES))
    ext.feed(html)
    out = ext.text()
    for bad in ("{{", "}}", "{|", "|}", "<table", "</table>", "<div", "</div>", "[["):
        if bad in out:
            raise ValueError(f"p.{page_num}: leftover markup {bad!r}")
    if len(out.strip()) < 200:
        raise ValueError(f"p.{page_num}: unexpectedly short text ({len(out.strip())} chars)")
    return out.encode("utf-8")


def fetch_parse_html(page_num: int) -> tuple[str, int]:
    title = f"Page:{DJVU_FILENAME}/{page_num}"
    url = (
        "https://en.wikisource.org/w/api.php?action=parse&page="
        + urllib.parse.quote(title)
        + "&prop=text|revid&disableeditsection=1&format=json"
    )
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.loads(r.read().decode("utf-8"))
    if "error" in payload:
        raise ValueError(f"p.{page_num}: API error {payload['error']}")
    return payload["parse"]["text"]["*"], int(payload["parse"]["revid"])


def ensure_djvu(cache_dir: Path) -> Path:
    djvu = cache_dir / DJVU_FILENAME
    if djvu.exists() and hashlib_sha1(djvu.read_bytes()) == DJVU_SHA1:
        return djvu
    cache_dir.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(DJVU_URL, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
    got = hashlib_sha1(data)
    if got != DJVU_SHA1:
        raise ValueError(f"DjVu SHA-1 mismatch: got {got}, expected {DJVU_SHA1}")
    djvu.write_bytes(data)
    return djvu


def hashlib_sha1(data: bytes) -> str:
    from hashlib import sha1
    return sha1(data).hexdigest()


def render_page_png(djvu_path: Path, page_num: int, out_png: Path) -> None:
    if not shutil.which("ddjvu"):
        raise RuntimeError("ddjvu is required to render Aboriginesofvictoria02.djvu pages")
    from PIL import Image
    ppm = out_png.with_suffix(".ppm")
    try:
        subprocess.run(
            ["ddjvu", "-format=ppm", f"-page={page_num}", f"-size={RENDER_SIZE}", str(djvu_path), str(ppm)],
            check=True,
        )
        with Image.open(ppm) as im:
            im.save(out_png, format="PNG")
    finally:
        if ppm.exists():
            ppm.unlink()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--djvu", type=Path, default=None)
    ap.add_argument("--sleep", type=float, default=0.35)
    args = ap.parse_args()

    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)
    djvu = args.djvu if args.djvu and args.djvu.exists() else ensure_djvu(out / "_djvu")

    rows = []
    for pnum in SELECTED_PAGES:
        html, revid = fetch_parse_html(pnum)
        txt = extract_page_text(html, pnum)
        pid = f"l50-abvic2-{pnum:03d}"
        png_path = out / f"{pid}.png"
        txt_path = out / f"{pid}.txt"
        render_page_png(djvu, pnum, png_path)
        txt_path.write_bytes(txt)
        img_bytes = png_path.read_bytes()
        rows.append({
            "page_id": pid,
            "djvu_page": pnum,
            "wikisource_revid": revid,
            "source_url": f"https://en.wikisource.org/wiki/Page:{DJVU_FILENAME}/{pnum}",
            "image_path": str(png_path),
            "truth_path": str(txt_path),
            "image_sha256": sha256(img_bytes).hexdigest(),
            "truth_sha256": sha256(txt).hexdigest(),
            "chars": len(txt.decode("utf-8")),
        })
        print(f"OK {pid} rev={revid} chars={rows[-1]['chars']:4d} png={len(img_bytes)//1024}KB")
        time.sleep(args.sleep)

    meta_path = out / "staged-meta.json"
    meta_path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")
    print(f"Staged {len(rows)} pages, {sum(r['chars'] for r in rows):,} chars -> {meta_path}")


if __name__ == "__main__":
    main()
