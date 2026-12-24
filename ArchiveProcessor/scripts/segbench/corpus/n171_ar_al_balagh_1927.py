#!/usr/bin/env python3
"""Stage 13 scan/reference pairs from Jaridat al-Balagh al-usbui (Cairo, 7 & 14 Jan 1927)."""

import argparse
import hashlib
from pathlib import Path
import re
import unicodedata

from bs4 import BeautifulSoup

import extension_manifest as ext


STRATUM = "N171"
SOURCE = "ar-al-balagh-al-usbui-1927"
PROJECT_URL = "https://fromthepage.lib.utexas.edu/djcorrea/jaridatalbalagh"
ISSUE_SLUGS = {
    7: "al-balaagh-al-usbui-no7-7january1927",
    8: "al-balaagh-al-usbui-no8-14january1927",
}
ISSUE_DATES = {
    7: "1927-01-07",
    8: "1927-01-14",
}

# (stem, issue_no, page_num, latest_version_id, rev_count, jpg_sha256, html_sha256)
PAGES = (
    ("no7-page_0002", 7, 2, 193274, 12, "38a06195ff2d79ded74c1b0ebb820e203cd983f1f475ccbf772b7ed64b7f1a34", "cc5d37380810ba6b325c9277ed91ce79b97146b6ced1f2261126c33955266c7e"),
    ("no7-page_0003", 7, 3, 153595, 7, "2d38a566048b1ee84971e1d38445188c7f1724fd0a4f2751a6cb74f464baa118", "be9c55f697d2480709b8ce63617d772e00d6d39f865b1fc95e0b95354350fc95"),
    ("no7-page_0004", 7, 4, 106165, 7, "5b7aa528c33e16fcfba51e9d19d345f27510a3ff6e3e1a5e5673ea6d74b10c4c", "283e2f13cf24f9c77f0307de9c598e8f097a264cb6cec25345891fea5c99035d"),
    ("no7-page_0005", 7, 5, 107224, 7, "1f1434b074afa71a61ed0b734c68fad88aeda04ac8e69747e564a5feaea09d7a", "d3d0b66f2aaf4fc5158f7cb94656fd016da2a51a7738c20afe0cb7603ef6574e"),
    ("no7-page_0006", 7, 6, 165999, 9, "4551e1743c14fa0de5607523c9b3929b8baef80d141e3d5c538f0ec3afe62049", "66653ae8a6a06adcf0102ed78902c6671a49dde17b8309373099474336c8d4dc"),
    ("no7-page_0007", 7, 7, 176924, 6, "d871ba5df3b117c2d6075231c13db4f69604adb07b92a875949c4270c638694b", "7bd447ad824518869118fe05d01aba7fcafe2561acbce5f9a16480b995ee2916"),
    ("no7-page_0008", 7, 8, 165626, 6, "802397b18f667b5e4b9e5b47c09d9f5402904bf7b56137a31aa8c89947cd78fe", "5b79dff676dfbf488306217703c203e5c3c401895ce706e4e0442b02c54b13af"),
    ("no7-page_0010", 7, 10, 177170, 7, "17e22089ad44afe2219f7796bcc6307af7674fa843a9d2c50e15155ff518e68f", "f3a5fa6616e31cba9909f049e1d26ff110efb14fd233c3a4c5781c5f14886dc5"),
    ("no7-page_0011", 7, 11, 193281, 10, "9c582407e047ec1553d5adf7bd0cafc11ee79af0c27c64c726bf6b4b3b472495", "55525bf29c6762b448789d1e3fc63acc786cd80daf7faf134a5d28f97a10aa20"),
    ("no7-page_0012", 7, 12, 193893, 8, "aa6b59b05fd4b190b602a6904f82cd35c4e6d8b5bb7dc18338340cf13a408444", "eeee530e4da501ef39066a46dce5df3ff8a388f97805e7f8ba5c025546dc0afd"),
    ("no8-page_0003", 8, 3, 164411, 6, "283bb3598203e3cbd6e4be124dfda8eb52aaf11ecaa0ab76c3c1bd153c7d3406", "c7fbdfce00bce021b1aae897726861168173ed919a505b49fca907e63381a435"),
    ("no8-page_0007", 8, 7, 175811, 7, "890b70c26149939d6ceee767e268ffe6c625a1ce4aeb6db6104191de9666805e", "449f257e494aea4bebfa58f3985395fb26dec7aafc28a227a6fefbaf3ee6c08d"),
    ("no8-page_0008", 8, 8, 193299, 8, "b76538ea77849e432cbcae607433623c019116c5d38ddc30b39490c205a4e7c8", "618522ca1545464526c54f500f0a0b0f48d433e948488a5a2a6a664c8e68f3c8"),
)

CONVENTION = (
    "Use the UT Libraries FromThePage Complete-status transcription from the pinned latest "
    "revision. Strip only the UI page-label heading (page_XXXX) and invisible bidi format mark "
    "U+200F (RLM); collapse horizontal whitespace inside lines while preserving line breaks. "
    "Preserve all original-script Arabic letters, diacritics, Arabic-Indic numerals, punctuation, "
    "guillemets, masthead, running headers, ads, captions, and inline Latin phrases unchanged. "
    "Normalize to Unicode NFC."
)


def extract_reference(html_bytes, expected_vid, expected_revs):
    soup = BeautifulSoup(html_bytes, "html.parser")
    table = soup.find("table")
    if table is None:
        raise ValueError("Missing FromThePage versions table")
    rows = table.find_all("tr")
    if len(rows) < 2:
        raise ValueError("Incomplete FromThePage versions table")
    tds = rows[1].find_all("td")
    if len(tds) < 2:
        raise ValueError("Expected at least two table cells in version row")
    if tds[1].find_all(["del", "ins"]):
        raise ValueError("Unexpected diff markup (<del>/<ins>) in latest version cell")

    links = tds[0].find_all("a")
    if len(links) != expected_revs:
        raise ValueError(f"Expected {expected_revs} revisions, found {len(links)}")
    href = links[0].get("href", "")
    match = re.search(r"page_version_id=(\d+)", href)
    if not match or int(match.group(1)) != expected_vid:
        raise ValueError(f"Latest version mismatch: expected {expected_vid}, got {href!r}")

    authors = []
    for a in links:
        label = a.get_text(" ", strip=True)
        who = re.sub(r"^[A-Z][a-z]{2}\s+\d{1,2},\s+\d{4}\s*", "", label).strip()
        if who and who not in authors:
            authors.append(who)
    if len(authors) < 3:
        raise ValueError(f"Expected 3 distinct contributors, found {authors}")

    cell = tds[1]
    h4 = cell.find("h4")
    if h4 is not None:
        if not h4.get_text(strip=True).startswith("page_"):
            raise ValueError(f"Unexpected h4 label: {h4.get_text(strip=True)!r}")
        h4.decompose()

    for br in cell.find_all("br"):
        br.replace_with("\n")
    for block in cell.find_all(["p", "div"]):
        block.insert_before("\n")
        block.insert_after("\n")

    text = cell.get_text()
    text = text.replace("\u200f", "")
    text = unicodedata.normalize("NFC", text)
    lines = [" ".join(line.split()) for line in text.splitlines()]
    result = "\n".join(line for line in lines if line)
    if len(result) < 2000:
        raise ValueError(f"Expected dense full-page transcription, got {len(result)} chars")
    if not re.search(r"[\u0600-\u06FF]", result):
        raise ValueError("Expected Arabic script characters in reference text")
    return result, authors


def stage(source, output):
    fields = dict(
        stratum=STRATUM,
        source=SOURCE,
        collection="Jaridat al-Balagh al-usbui, Cairo, 7 and 14 January 1927 (UT Libraries FromThePage)",
        item_url=PROJECT_URL,
        language="Arabic",
        script="Arab",
        era="1927",
        kind="Printed multi-column newspaper (Nahda weekly)",
        iso_639_3="ara",
        convention=CONVENTION,
        licence=(
            "Published in Cairo, 7 & 14 January 1927 (pre-1931 US public domain; Bonn ULB records "
            "No Known Copyright for its parallel digitization). Scans and transcriptions sourced from "
            "University of Texas Libraries FromThePage correction project; image redistribution withheld "
            "pending explicit UT licence confirmation."
        ),
        licence_permits_images=False,
        publish_image=False,
        over_cap=False,
        contamination=(
            "Public UT Libraries FromThePage correction project and Bonn ULB parallel facsimile. "
            "Exclude Transkribus 'Early 20th Century Arabic Periodicals v2.0' (same project lead; "
            "80 training pages, inventory unpublished). See pinned CHURRO-DS audit and slice record."
        ),
    )

    staged = []
    for stem, issue_no, page_num, vid, nrevs, jpg_sha, html_sha in PAGES:
        jpg_path = source / f"{stem}.jpg"
        html_path = source / f"{stem}.html"
        jpg_bytes = jpg_path.read_bytes()
        html_bytes = html_path.read_bytes()
        actual_jpg_sha = hashlib.sha256(jpg_bytes).hexdigest()
        actual_html_sha = hashlib.sha256(html_bytes).hexdigest()
        if actual_jpg_sha != jpg_sha:
            raise ValueError(f"{stem}.jpg: SHA-256 mismatch ({actual_jpg_sha} != {jpg_sha})")
        if actual_html_sha != html_sha:
            raise ValueError(f"{stem}.html: SHA-256 mismatch ({actual_html_sha} != {html_sha})")

        reference, authors = extract_reference(html_bytes, vid, nrevs)
        slug = ISSUE_SLUGS[issue_no]
        page_fields = dict(
            issue_number=issue_no,
            issue_date=ISSUE_DATES[issue_no],
            source_page=page_num,
            fromthepage_version_id=vid,
            fromthepage_revision_count=nrevs,
            fromthepage_contributors=authors,
            reference_html_sha256=html_sha,
            reference_url=f"{PROJECT_URL}/{slug}/page_version/show?page_version_id={vid}",
        )
        page_id = f"ar-balagh-no{issue_no}-p{page_num:02d}"
        staged.append(ext.StagedPage(page_id, jpg_bytes, reference, fields=page_fields, suffix=".jpg"))

    output.mkdir(parents=True, exist_ok=True)
    return ext.stage_stratum(
        output,
        staged,
        fields=fields,
        image_checks={"fmt": "JPEG", "min_side": 1500, "portrait": True},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    stage(**vars(parser.parse_args()))
