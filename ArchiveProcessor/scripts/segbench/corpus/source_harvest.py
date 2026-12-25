#!/usr/bin/env python3
"""Search whole archives for candidate sources and match them to every open benchmark gap at once.

This only nominates. It reads catalogue records, never page text or images, and a match on language,
period and medium is a guess from those records. Every pre-freeze check still applies.

  --harvest [--portal P ...]    Query the archives and rewrite the local candidate list.
  --portals                     Per archive: how many open gaps its unseen candidates might fill.
  --batch P [--limit N] [--take]
                                Best candidates from one archive, spread over different gaps, 1.a first and
                                then 1.b, 2 and 3. --take hides them from other sessions for six hours.
  --gap ID                      Candidates from every archive for one slot or language.

The list stays in the local cache, never in Git, and leaves out sources reserved for the private validation set.
Gaps and earlier use are read live, so a filled gap or a logged dead end drops out without a new harvest.
"""

from __future__ import annotations

import argparse
import collections
import concurrent.futures
import datetime
import fcntl
import html
import json
import pathlib
import re
import ssl
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Iterable
from xml.etree import ElementTree

import certifi

import bench_progress as bp

sys.path.insert(0, str(bp.REPO_ROOT / "ops" / "autonomous"))
import private_val_guard  # noqa: E402

ITEMS = bp.REPO_ROOT / "execution-plans" / "items"
CACHE = pathlib.Path.home() / "Library" / "Caches" / "ArchiveSuiteRehearsal" / "source-harvest"
DEFAULT_OUT = CACHE / "source-candidates.jsonl"
TAKE_SECONDS = 6 * 3600
HEADERS = {"User-Agent": "ArchiveSuite-Bench/1.0"}
TLS = ssl.create_default_context(cafile=certifi.where())  # python.org builds ship no root certificates
TIER_RANK = {"1.a": 0, "1.b": 1, "2": 2, "3": 3}

# Plan language id -> (names looked for in catalogue text, ISO codes, Wikisource editions).
LANGUAGES: dict[str, tuple[str, str, str]] = {
    "la": ("latin", "la lat", "la"), "el": ("greek", "el ell gre grc", "el"),
    "ru": ("russian|church slavonic", "ru rus chu", "ru"), "ar": ("arabic", "ar ara arb", "ar"),
    "he": ("hebrew|aramaic|judaeo-arabic|judeo-arabic|ladino", "he heb arc jrb lad", "he"),
    "zh": ("chinese", "zh zho chi lzh cmn", "zh"), "ja": ("japanese|kuzushiji", "ja jpn", "ja"),
    "fa": ("persian|farsi", "fa fas per pes", "fa"), "tr": ("ottoman|turkish", "tr tur ota", "tr"),
    "bn": ("bengali|bangla", "bn ben", "bn"), "sa-hi": ("sanskrit|hindi|devanagari", "sa san hi hin", "sa hi"),
    "pt": ("portuguese", "pt por", "pt"), "nl": ("dutch", "nl nld dut dum", "nl"),
    "en": ("english", "en eng enm ang", "en"), "fr": ("french", "fr fra fre fro frm", "fr"),
    "de": ("german", "de deu ger gmh goh", "de"), "it": ("italian", "it ita", "it"),
    "es": ("spanish|castilian", "es spa", "es"),
    "hy": ("armenian", "hy hye arm xcl", "hy"), "syc": ("syriac", "syc syr", ""),
    "bo": ("tibetan", "bo bod tib xct", ""), "ur": ("urdu", "ur urd", "ur"), "ta": ("tamil", "ta tam", "ta"),
    "pl": ("polish", "pl pol", "pl"), "vi": ("vietnamese|nôm|nom script", "vi vie", "vi"),
    "id-ms": ("indonesian|malay|jawi", "id ind ms msa may zsm", "id"), "sw": ("swahili", "sw swa swh", ""),
    "ko": ("korean", "ko kor", "ko"), "yi": ("yiddish", "yi yid", "yi"), "ka": ("georgian", "ka kat geo", "ka"),
    "uk": ("ukrainian", "uk ukr", "uk"), "cs": ("czech", "cs ces cze", "cs"), "hu": ("hungarian", "hu hun", "hu"),
    "ro": ("romanian", "ro ron rum", "ro"), "sv": ("swedish", "sv swe", "sv"), "da": ("danish", "da dan", "da"),
    "gez-am": ("ethiopic|ge'ez|geez|amharic", "gez am amh", ""), "cop": ("coptic", "cop", ""),
    "th": ("thai", "th tha", "th"), "yo": ("yoruba", "yo yor", ""), "ig": ("igbo", "ig ibo", ""),
    "uz": ("uzbek|chagatai", "uz uzb chg", ""), "ps": ("pashto", "ps pus", ""), "ky": ("kyrgyz", "ky kir", ""),
    "tg": ("tajik", "tg tgk", ""), "tk": ("turkmen", "tk tuk", ""), "az": ("azerbaijani", "az aze", "az"),
    "mn": ("mongolian", "mn mon", ""), "lo": ("lao", "lo lao", ""), "dz": ("dzongkha", "dz dzo", ""),
    "dv": ("dhivehi|maldivian", "dv div", ""), "so": ("somali", "so som", ""),
    "rw": ("kinyarwanda|kirundi", "rw kin rn run", ""), "ti": ("tigrinya", "ti tir", ""),
    "ht": ("haitian", "ht hat", ""), "gn": ("guarani|guaraní", "gn grn", ""),
    "qu": ("quechua|aymara", "qu que ay aym", ""), "sm-to-fj": ("samoan|tongan|fijian", "sm smo to ton fj fij", ""),
    "cu": ("church slavonic|old church slavonic|glagolitic", "cu chu", ""),
    "ca-oc": ("catalan|occitan|provençal|provencal", "ca cat oc oci pro", "ca oc"),
    "is-non": ("icelandic|old norse|norse", "is isl ice non", "is"),
    "ga-cy": ("irish|gaelic|welsh", "ga gle sga mga cy cym wel wlm", "ga cy"),
    "my": ("burmese|myanmar", "my mya bur", "my"),
    "km": ("khmer|cambodian", "km khm", "km"),
    "jv": ("javanese", "jv jav", "jv"),
    "chg-ug": ("chaghatay|chagatai|old uyghur|uyghur|uighur", "chg ug uig oui", ""),
    "mr-gu": ("marathi|gujarati|modi", "mr mar gu guj", "mr gu"),
    "te-kn": ("telugu|kannada", "te tel kn kan", "te kn"),
}
ISO_TO_PLAN = {code: lid for lid, (_, codes, _w) in LANGUAGES.items() for code in codes.split()}
# Three-letter codes of other Tier 2 languages, so a covered one is recognised instead of looking new.
ISO3 = dict(pair.split("=") for pair in (
    "fin=fi nor=no nob=no nno=no nb=no nn=no slk=sk slo=sk slv=sl hrv=hr srp=sr bos=bs bul=bg mkd=mk lit=lt lav=lv est=et sqi=sq "
    "alb=sq bel=be isl=is ice=is gle=ga mlt=mt ltz=lb cat=ca cym=cy wel=cy eus=eu baq=eu mal=ml tel=te kan=kn mar=mr guj=gu "
    "pan=pa ori=or mya=my bur=my khm=km sin=si nep=ne jav=jv sun=su tgl=tl fil=tl hau=ha mlg=mg kaz=kk zul=zu xho=xh afr=af mri=mi mao=mi").split())
NAME_RE = {lid: re.compile(rf"(?<!\w)(?:{names})(?!\w)", re.I) for lid, (names, _, _w) in LANGUAGES.items()}

HAND_RE = re.compile(r"handwrit|manuscript|\bHTR\b|cursive|\bletters\b|diar(?:y|ies)|paleograph|palaeograph|codex|charters?\b", re.I)
TYPE_RE = re.compile(r"\bprint(?:ed|s|ing)?\b|newspaper|typewrit|typescript|periodical|\bpress\b|incunab|fraktur|lithograph|mimeograph|xylograph|woodblock", re.I)
TRUTH_RE = re.compile(r"transcri|ground[ -]?truth|page[ -]?xml|\balto\b|diplomatic edition|\bHTR\b|\bOCR\b", re.I)
HISTORIC_RE = re.compile(r"histor|archiv|medieval|ancient|manuscript|early modern|century|palaeo|paleo|incunab|periodical|old books?|classical|rare books?", re.I)
REJECT_RE = re.compile(r"synthetic|medical|handwritten characters?|speech|audio|\basr\b|spoken|phonetic|genom|clinical|protein|sheet music|handwritten digits?|license plate", re.I)
# A four-digit year, but not an image size, a decimal, an id or a count such as "1200 pages".
YEAR_RE = re.compile(r"(?<![\w./])(1(?!000)[0-9]{3})(?![\dx×]|[.,]\d|\s+(?:\w+\s+)?(?:pages?|images?|lines?|words?|samples?|documents?|items?|files?|characters?|px|dpi)\b)", re.I)
MODEL_ONLY = re.compile(r"\.(?:mlmodel|safetensors|ckpt|pt|pth|h5|traineddata)$", re.I)


# --- reading catalogue text -------------------------------------------------------------------------

def plain(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()


def languages_in(text: str) -> list[str]:
    return [lid for lid, rx in NAME_RE.items() if rx.search(text)]


def languages_from_codes(codes: Iterable[str]) -> list[str]:
    """Plan ids for known codes; an unknown code is kept as `other:<code>`, a possible Tier 3 language."""
    out = []
    for code in codes:
        code = str(code).lower().split("-")[0]
        if code and code not in ("mul", "und", "zxx", "multilingual"):
            out.append(ISO_TO_PLAN.get(code, f"other:{ISO3.get(code, code)}"))
    return sorted(set(out))


def years_in(text: str) -> list[int] | None:
    """Earliest and latest CE year named, reading '19th century' as 1800-1899. None when undated."""
    text = "".join(str(unicodedata.digit(c)) if c.isdigit() and not c.isascii() and unicodedata.digit(c, None) is not None else c for c in text)
    spans = [(int(y), int(y)) for y in YEAR_RE.findall(text)]
    for a, b in re.findall(r"\b(\d{1,2})(?:st|nd|rd|th)?\s*(?:[-–—/]|to|and)\s*(\d{1,2})(?:st|nd|rd|th)\s*(?:c\.|centur)", text, re.I):
        spans.append(((int(a) - 1) * 100, int(b) * 100 - 1))
    spans += [((int(c) - 1) * 100, int(c) * 100 - 1) for c in re.findall(r"\b(\d{1,2})(?:st|nd|rd|th)[\s-]*(?:c\.|centur)", text, re.I)]
    spans = [(a, b) for a, b in spans if 0 <= a <= b <= 1999]
    return [min(a for a, _ in spans), max(b for _, b in spans)] if spans else None


def modality_in(text: str) -> str:
    hand, typed = bool(HAND_RE.search(text)), bool(TYPE_RE.search(text))
    return "handwriting" if hand and not typed else "type" if typed and not hand else ""


# --- matching to gaps --------------------------------------------------------------------------------

def period_years(period: str) -> tuple[int, int] | None:
    if "BCE" in period:
        return None
    found = [int(y) for y in re.findall(r"\d{3,4}", period)]
    return (min(found), max(found)) if found else None


def open_gaps(state: dict[str, Any]) -> list[dict[str, Any]]:
    """Every open gap, in plan order. Set-aside gaps stay in, because a new source is what would reopen them.
    So do gaps held for the owner's work sheet or a library request: a source that can be downloaded now is
    better than waiting, and two sources for one gap are fine (owner, 2026-12-23)."""
    gaps = []
    for lang in state["tier1"]["languages"]:
        for sl in lang["slots"]:
            if sl["status"] == "open":
                gaps.append({"id": sl["slot_id"], "tier": lang["tier"], "language": lang["id"], "title": sl["title"],
                             "modality": sl["modality"], "script": sl["script"], "years": period_years(sl["period"]),
                             "held": bool(sl.get("held"))})
    for group in ("top_40_languages", "un_national_languages"):
        for e in state["tier2"][group]:
            if not e["covered"]:
                gaps.append({"id": f"tier2:{e['id']}", "tier": "2", "language": e["id"], "title": e["name"],
                             "modality": "", "script": "", "years": None, "held": bool(e.get("held"))})
    return gaps


def match(cand: dict[str, Any], gaps: list[dict[str, Any]]) -> list[tuple[str, str, bool]]:
    """(gap id, tier, whether the dates were known and overlap), best first."""
    out = []
    languages = cand.get("languages", [])
    for gap in gaps:
        if gap["language"] not in languages:
            continue
        if gap["modality"] and cand.get("modality") and gap["modality"] != cand["modality"]:
            continue
        if gap["script"] and cand.get("scripts") and not set(re.split(r"\W+", gap["script"])) & set(cand["scripts"]):
            continue
        dated = False
        if gap["years"] and cand.get("years"):
            if cand["years"][1] < gap["years"][0] or cand["years"][0] > gap["years"][1]:
                continue
            dated = True
        out.append((gap["id"], gap["tier"], dated))
    others = sorted(x for x in languages if x.startswith("other:"))
    out += [(f"tier3:{x[6:]}", "3", False) for x in others]
    return sorted(out, key=lambda m: (TIER_RANK[m[1]], not m[2]))


# --- what the project has already seen ------------------------------------------------------------------

def _norm(text: str) -> str:
    return urllib.parse.unquote(text).replace("_", " ").lower()


class Seen:
    """Whether a source is already frozen, ruled out, or merely mentioned in the project's records."""

    def __init__(self, out: pathlib.Path = DEFAULT_OUT) -> None:
        def read(paths: Iterable[pathlib.Path]) -> str:
            return _norm("\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in paths if p.is_file() and p != out))
        slices = ITEMS / "W52.bench-expand-slices"
        self.used = read(sorted(bp.DEFAULT_BENCH_DIR.glob("manifest*.jsonl")))
        self.dead = read([slices / "dead-ends.jsonl"])
        self.noted = read([*slices.glob("*.md"), *bp.DEFAULT_CLICKTHROUGHS_DIR.glob("*"), bp.DEFAULT_PLAN,
                           ITEMS / "W52.bench-lang-script-expand.md"])

    def status(self, keys: Iterable[str]) -> str:
        wanted_keys = [_norm(k) for k in keys if len(k) >= 5]
        for name, text in (("used", self.used), ("ruled-out", self.dead), ("mentioned", self.noted)):
            # The plain substring test comes first: these records run to many megabytes.
            if any(k in text and re.search(rf"(?<!\w){re.escape(k)}(?!\w)", text) for k in wanted_keys):
                return name
        return "new"


# --- archives -----------------------------------------------------------------------------------------

class Throttled(RuntimeError):
    pass


class Client:
    """One polite, serial client per archive. Two 429 replies in a row end that archive's run."""

    def __init__(self, delay: float) -> None:
        self.delay, self.limited = delay, 0

    def text(self, url: str) -> str:
        for attempt in range(3):
            time.sleep(self.delay)
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=45, context=TLS) as reply:
                    self.limited = 0
                    return reply.read().decode("utf-8", "replace")
            except urllib.error.HTTPError as exc:
                if exc.code == 429:
                    self.limited += 1
                    if self.limited >= 2:
                        raise Throttled(url) from exc
                    time.sleep(min(60, int(exc.headers.get("Retry-After") or 20)))
                elif exc.code < 500 or attempt == 2:
                    raise
            except (urllib.error.URLError, TimeoutError):
                if attempt == 2:
                    raise
        raise RuntimeError(f"no reply from {url}")

    def json(self, url: str, **params: Any) -> Any:
        return json.loads(self.text(url + ("?" + urllib.parse.urlencode(params) if params else "")))


def record(portal: str, key: str, title: str, url: str, text: str, *, languages: list[str], keys: list[str], **extra: Any) -> dict[str, Any]:
    row = {"id": f"{portal}:{key}", "portal": portal, "title": plain(title)[:160], "url": url, "keys": keys,
           "languages": languages, "modality": modality_in(text), "years": years_in(text), "about": plain(text)[:220],
           "historical": bool(HISTORIC_RE.search(text)) or None}
    row.update(extra)
    return {**{k: v for k, v in row.items() if v not in (None, "", [])}, "_text": text}


def wanted(text: str) -> bool:
    return bool(TRUTH_RE.search(text)) and not REJECT_RE.search(text)


GENERIC = ("handwritten text recognition ground truth", "OCR ground truth historical", "PAGE XML transcription",
           "ALTO XML transcription manuscript", "historical newspapers ground truth", "manuscript transcription images",
           "Transkribus ground truth", "eScriptorium ground truth")


def language_names() -> list[str]:
    return [names.split("|")[0] for names, _, _w in LANGUAGES.values()]


def harvest_zenodo(client: Client) -> Iterable[dict[str, Any]]:
    searches = [(q, page) for q in GENERIC for page in (1, 2, 3, 4)]
    searches += [(f'+{name} +(manuscript OR handwritten OR OCR OR HTR) +(transcription OR "ground truth")', 1) for name in language_names()]
    for query, page in searches:
        try:
            hits = client.json("https://zenodo.org/api/records", q=query, page=page, size=25, type="dataset")["hits"]["hits"]
        except urllib.error.HTTPError as exc:
            if exc.code == 400:  # past the last page, or a query the search will not parse
                continue
            raise
        for h in hits:
            meta, files = h["metadata"], h.get("files") or []
            text = f"{meta['title']}. {plain(meta.get('description', ''))} {' '.join(meta.get('keywords') or [])}"
            if meta.get("access_right") != "open" or not wanted(text) or (files and all(MODEL_ONLY.search(f["key"]) for f in files)):
                continue
            concept = str(h.get("conceptrecid") or h["id"])
            yield record("zenodo", concept, meta["title"], f"https://zenodo.org/records/{h['id']}", text,
                         languages=sorted(set(languages_in(text)) | set(languages_from_codes([meta.get("language") or ""]))),
                         keys=[str(h["id"]), concept], licence=(meta.get("license") or {}).get("id"),
                         size_mb=round(sum(f.get("size") or 0 for f in files) / 1e6))


def harvest_htr_united(client: Client) -> Iterable[dict[str, Any]]:
    import yaml
    for d in yaml.safe_load(client.text("https://raw.githubusercontent.com/HTR-United/htr-united/master/htr-united.yml")):
        url = str(d.get("url") or "")
        text = f"{d.get('title')}. {plain(str(d.get('description') or ''))}"
        when = d.get("time") or {}
        years = [int(m) for m in re.findall(r"\d{3,4}", f"{when.get('notBefore')} {when.get('notAfter')}")]
        volume = {v.get("metric"): v.get("count") for v in d.get("volume") or []}
        zen = re.search(r"zenodo\.(?:org/records?/)?(\d+)", url)
        repo = re.search(r"github\.com/([\w.-]+/[\w.-]+?)(?:\.git)?/?$", url)
        key = zen.group(1) if zen else repo.group(1) if repo else url
        yield record("htr-united", key, str(d.get("title")), url if url.startswith("http") else f"https://doi.org/{url}", text,
                     languages=languages_from_codes(d.get("language") or []), keys=[key],
                     scripts=[s["iso"] for s in d.get("script") or [] if s.get("iso")],
                     modality={"only-manuscript": "handwriting", "only-typed": "type"}.get(str(d.get("script-type")), ""),
                     years=[min(years), max(years)] if years else None,
                     pages=volume.get("pages") or volume.get("files") or volume.get("images"),
                     licence=(d.get("license") or {}).get("name") if isinstance(d.get("license"), dict) else None)


def harvest_huggingface(client: Client) -> Iterable[dict[str, Any]]:
    terms = ["htr", "ocr ground truth", "historical handwritten", "manuscript", "historical ocr", "historical newspaper", "handwritten"]
    terms += [f"{name} {kind}" for name in language_names() for kind in ("ocr", "handwritten")]
    for term in terms:
        for d in client.json("https://huggingface.co/api/datasets", search=term, limit=100, full="true"):
            tags = d.get("tags") or []
            text = f"{d['id'].replace('_', ' ').replace('-', ' ')}. {plain(d.get('description') or '')} {' '.join(t for t in tags if ':' not in t)}"
            if d.get("private") or not wanted(text):
                continue
            codes = [t.split(":", 1)[1] for t in tags if t.startswith("language:")]
            yield record("huggingface", d["id"], d["id"], f"https://huggingface.co/datasets/{d['id']}", text,
                         languages=sorted(set(languages_in(text)) | set(languages_from_codes(codes))), keys=[d["id"]],
                         licence=next((t.split(":", 1)[1] for t in tags if t.startswith("license:")), None))


def harvest_github(client: Client) -> Iterable[dict[str, Any]]:
    terms = ["htr ground truth", "ocr ground truth", "htr dataset", "historical ocr dataset", "manuscript transcription alto",
             "page xml ground truth", "htr-united", "escriptorium transcription"]
    for term in terms:
        for d in client.json("https://api.github.com/search/repositories", q=term, per_page=100)["items"]:
            text = f"{d['name'].replace('-', ' ').replace('_', ' ')}. {d.get('description') or ''} {' '.join(d.get('topics') or [])}"
            if d.get("fork") or not wanted(text):
                continue
            yield record("github", d["full_name"], d["full_name"], d["html_url"], text, languages=languages_in(text),
                         keys=[d["full_name"]], licence=(d.get("license") or {}).get("spdx_id"), size_mb=round(d["size"] / 1000))


def harvest_heidata(client: Client) -> Iterable[dict[str, Any]]:
    for term in ('"ground truth"', "transcription manuscript", "HTR model", "OCR"):
        for start in (0, 100):
            for d in client.json("https://heidata.uni-heidelberg.de/api/search", q=term, type="dataset", per_page=100, start=start)["data"]["items"]:
                text = f"{d['name']}. {plain(d.get('description') or '')} {' '.join(d.get('keywords') or [])}"
                if wanted(text):
                    yield record("heidata", d["global_id"], d["name"], d["url"], text, languages=languages_in(text),
                                 keys=[d["global_id"].split("/")[-1]])


# "Transcription" and "manuscript" are also the words of biology papers and their supplements.
LAB_RE = re.compile(r"western blot|\bRNA\b|\bgenes?\b|\bcells?\b|polymerase|transcription factor|transcriptom|supplementa|replication (?:data|package|code)|source code|simulation", re.I)
DOI_VERSION = re.compile(r"\.v\d+$|(?<=^10\.17632/.{10})\.\d+$")  # Figshare .v2; Mendeley .2


def datacite_row(d: dict[str, Any]) -> dict[str, Any] | None:
    """One DataCite record, or None when it is not old material with a human text. Versions share one id."""
    a = d["attributes"]
    title = plain(next((t.get("title") or "" for t in a.get("titles") or []), ""))
    subjects = " ".join(x.get("subject") or "" for x in a.get("subjects") or [])
    text = f"{title}. {plain(' '.join(x.get('description') or '' for x in a.get('descriptions') or []))} {subjects}"
    if not wanted(text) or LAB_RE.search(title + text[:600]) or not HISTORIC_RE.search(text) or not (HAND_RE.search(text) or TYPE_RE.search(text)):
        return None
    doi = d["id"].lower()
    if doi.startswith("10.5281/zenodo."):  # communities there can name another publisher
        return None
    if doi.startswith("10.7910/dvn/"):  # Dataverse also registers each file, below its dataset
        doi = "/".join(doi.split("/")[:3])
    doi = DOI_VERSION.sub("", doi)
    number = doi.rsplit("figshare.", 1)[-1]
    rights = next((r.get("rightsIdentifier") or r.get("rights") for r in a.get("rightsList") or []), None)
    return record("datacite", doi, title, f"https://doi.org/{doi}", text,
                  languages=sorted(set(languages_in(text)) | set(languages_from_codes([a.get("language") or ""]))),
                  keys=[doi] + ([number] if number.isdigit() else []), licence=rights)


def harvest_datacite(client: Client) -> Iterable[dict[str, Any]]:
    """Dataset records from every DOI repository except the ones searched directly. The words must be in the
    title: the same search over descriptions returns eleven thousand records, nearly all of them biology."""
    text = 'HTR OR OCR OR transcription OR transcriptions OR transcribed OR "ground truth" OR "handwritten text"'
    old = "manuscript OR manuscripts OR handwritten OR handwriting OR historical OR newspaper OR newspapers OR archival OR medieval"
    queries = [f"titles.title:({text}) AND (titles.title:({old}) OR descriptions.description:({old}))",
               f"titles.title:(manuscript OR manuscripts OR handwritten OR handwriting OR newspaper OR newspapers) AND descriptions.description:({text})"]
    for query in queries:
        for page in range(1, 11):
            reply = client.json("https://api.datacite.org/dois", **{
                "query": query + " AND types.resourceTypeGeneral:Dataset AND NOT publisher:(Zenodo OR PARADISEC OR heiDATA)",
                "page[size]": 100, "page[number]": page, "disable-facets": "true",
                "fields[dois]": "titles,descriptions,subjects,language,rightsList"})
            yield from filter(None, map(datacite_row, reply["data"]))
            if page >= (reply["meta"].get("totalPages") or 1):
                break


# Kaggle records are a title and a subtitle, so this looks for old text images, not for the word "transcription".
KAGGLE_REJECT = re.compile(r"mnist|\bcharacters?\b|\bdigits?\b|\bletters? (?:data|recog|image|and)|alphabets?|glyphs?|signature|translation|sentiment|\bnews (?:articles|headlines|classif)", re.I)


KAGGLE_OLD = re.compile(r"census|scribe|katib|calligraph|palm[ -]?lea[fv]", re.I)


def kaggle_row(d: dict[str, Any]) -> dict[str, Any] | None:
    slug = d["ref"].split("/")[-1].replace("-", " ").replace("_", " ")
    text = f"{d.get('title')}. {d.get('subtitle') or ''} {plain(d.get('description') or '')} {slug}"
    text_images = HAND_RE.search(text) or TYPE_RE.search(text) or re.search(r"\bOCR\b|\bHTR\b", text)
    old = HISTORIC_RE.search(text) or KAGGLE_OLD.search(text) or years_in(text)  # most sets are modern forms and receipts
    if d.get("isPrivate") or not text_images or not old or REJECT_RE.search(text) or KAGGLE_REJECT.search(text):
        return None
    return record("kaggle", d["ref"], d["title"], d["url"], text, languages=languages_in(text), keys=[d["ref"]],
                  licence=d.get("licenseName"), size_mb=round((d.get("totalBytes") or 0) / 1e6))


def harvest_kaggle(client: Client) -> Iterable[dict[str, Any]]:
    """Public list; public files also download without an account (checked 2026-12-23)."""
    terms = ["historical handwritten", "historical ocr", "manuscript ocr", "manuscript transcription", "palm leaf manuscript",
             "handwritten text recognition", "old newspaper ocr", "ancient manuscript", "historical documents"]
    terms += [f"{name} {kind}" for name in language_names() for kind in ("ocr", "handwritten", "manuscript")]
    for term in terms:
        yield from filter(None, map(kaggle_row, client.json("https://www.kaggle.com/api/v1/datasets/list", search=term)))


VALIDATED_PAGES_PER_RUN = 20  # category requests of 500 pages, per edition


def wikisource_works(titles: Iterable[str], floor: int = 10) -> dict[str, int]:
    """Validated pages per scanned work, from titles such as 'Page:Work.djvu/12'."""
    works = collections.Counter(t.split(":", 1)[-1].rsplit("/", 1)[0] for t in titles if "/" in t and ":" in t)
    return {w: n for w, n in works.items() if n >= floor}


def title_blocks(works: list[tuple[str, int]], limit: int = 5000) -> Iterable[dict[str, int]]:
    """Up to 50 titles per request, fewer when percent-encoding would make the address too long."""
    block: dict[str, int] = {}
    size = 0
    for work, n in works:
        cost = len(urllib.parse.quote(work)) + 60
        if block and (len(block) == 50 or size + cost > limit):
            yield block
            block, size = {}, 0
        block[work] = n
        size += cost
    if block:
        yield block


def harvest_wikisource(client: Client) -> Iterable[dict[str, Any]]:
    """Works with at least ten Validated pages: a second contributor checked each one against its scan."""
    needed = {g["language"] for g in open_gaps(bp.build_state())}
    editions = [(lid, w) for lid, (_, _c, wikis) in LANGUAGES.items() if lid in needed for w in wikis.split()] + [("mul", "mul")]
    for lid, wiki in editions:
        host = "wikisource.org" if wiki == "mul" else f"{wiki}.wikisource.org"
        api = f"https://{host}/w/api.php"
        try:
            messages = client.json(api, action="query", meta="allmessages", ammessages="proofreadpage_quality4_category",
                                   amlang="en" if wiki == "mul" else wiki, format="json")["query"]["allmessages"]
            info = client.json(api, action="query", meta="siteinfo", siprop="namespaces", format="json")["query"]["namespaces"]
        except (urllib.error.HTTPError, json.JSONDecodeError, KeyError) as exc:
            print(f"  wikisource {wiki}: skipped ({type(exc).__name__})", file=sys.stderr)
            continue
        index_ns = next((n["*"] for n in info.values() if n.get("canonical") == "Index"), None)
        if not messages or not messages[0].get("*") or not index_ns:
            continue
        # The message is a bare category name; some names contain a colon of their own.
        category = "Category:" + messages[0]["*"]
        titles, cont = [], {}
        for _ in range(VALIDATED_PAGES_PER_RUN):
            got = client.json(api, action="query", list="categorymembers", cmtitle=category, cmlimit=500, format="json", **cont)
            titles += [m["title"] for m in got.get("query", {}).get("categorymembers", [])]
            cont = got.get("continue") or {}
            if not cont:
                break
        works = sorted(wikisource_works(titles).items(), key=lambda w: -w[1])[:400]
        for block in title_blocks(works):
            pages = client.json(api, action="query", prop="revisions", rvprop="content", rvslots="main", format="json",
                                titles="|".join(f"{index_ns}:{w}" for w in block))["query"]["pages"].values()
            bodies = {p["title"].split(":", 1)[-1]: p["revisions"][0]["slots"]["main"].get("*", "") for p in pages if p.get("revisions")}
            for work, n in block.items():
                # Arabic-script editions often give Hijri years, which would read as medieval CE dates.
                years = years_in(work + " " + bodies.get(work, "")[:1500])
                if years and lid in ("ar", "fa", "ur", "tr") and years[0] < 1500:
                    years = None
                yield record("wikisource", f"{wiki}:{work}", work, f"https://{host}/wiki/{urllib.parse.quote(f'{index_ns}:{work}')}", work,
                             languages=[lid] if lid != "mul" else ["other:mul"], keys=[work], modality="type", years=years,
                             pages=n, about="", partial=bool(cont) or None)


WRITTEN_RE = re.compile(r"notebook|manuscript|field ?notes?|\bletters\b|typescript|handwrit|written texts?", re.I)  # "transcription" there usually means of audio


def paradisec_rows(xml: str) -> tuple[list[dict[str, Any]], str]:
    """(collections that describe written material, resumption token) from one OAI reply."""
    root = ElementTree.fromstring(xml)
    r = "{http://ands.org.au/standards/rif-cs/registryObjects}"
    rows = []
    for coll in root.iter(f"{r}collection"):
        name = " ".join(e.text or "" for e in coll.iter(f"{r}namePart"))
        about = " ".join(e.text or "" for e in coll.findall(f"{r}description"))
        url = next((e.text for e in coll.findall(f"{r}identifier") if e.text), "")
        text = f"{name}. {about}"
        if not url or not WRITTEN_RE.search(text):
            continue
        codes = [e.text or "" for e in coll.findall(f"{r}subject") if e.get("type") == "iso639"]
        dates = [int(m.group()) for e in coll.findall(f"{r}coverage/{r}temporal/{r}date") if (m := re.match(r"1\d{3}", e.text or ""))]
        rows.append(record("paradisec", url.rsplit("/", 1)[-1], name, url, text,
                           # Collections also tag contact languages (Hindi, Indonesian); keep the region's own.
                           languages=[x for x in languages_from_codes(codes) if x.startswith("other:") or x == "sm-to-fj"],
                           keys=[url.split("//")[-1]], years=[min(dates), max(dates)] if dates else years_in(text)))
    token = root.find(".//{http://www.openarchives.org/OAI/2.0/}resumptionToken")
    return rows, (token.text or "") if token is not None else ""


def harvest_paradisec(client: Client) -> Iterable[dict[str, Any]]:
    """Collection descriptions are public; the scans need the owner's login."""
    base = "https://catalog.paradisec.org.au/oai/collection?verb=ListRecords"
    url = base + "&metadataPrefix=rif"
    while url:
        rows, token = paradisec_rows(client.text(url))
        yield from rows
        url = f"{base}&resumptionToken={urllib.parse.quote(token)}" if token else ""


# Archives whose scans need the owner's login: a batch goes to the work sheet as one entry, for one login.
LOGIN = frozenset({"paradisec"})
HARVESTERS: dict[str, tuple[float, Callable[[Client], Iterable[dict[str, Any]]]]] = {
    "zenodo": (1.5, harvest_zenodo), "htr-united": (1.0, harvest_htr_united), "huggingface": (1.0, harvest_huggingface),
    "github": (7.0, harvest_github), "heidata": (2.0, harvest_heidata), "wikisource": (0.5, harvest_wikisource),
    "paradisec": (1.0, harvest_paradisec), "datacite": (1.0, harvest_datacite), "kaggle": (0.5, harvest_kaggle),
}


def drop_reserved(rows: Iterable[dict[str, Any]], private_dir: pathlib.Path | None = None) -> Iterable[dict[str, Any]]:
    """Leave out anything the private validation guard matches. An unreadable denylist raises, as in the guard."""
    _, denylist = private_val_guard.load_denylist(private_dir)
    for row in rows:
        text = row.pop("_text", "")
        if not private_val_guard.match_text(json.dumps(row, ensure_ascii=False) + "\n" + text, denylist):
            yield row


def run_harvester(name: str) -> tuple[str, dict[str, dict[str, Any]], str]:
    """Rows found before a failure are kept; the note says the run was cut short."""
    delay, fn = HARVESTERS[name]
    rows: dict[str, dict[str, Any]] = {}
    try:
        for row in drop_reserved(fn(Client(delay))):
            rows.setdefault(row["id"], row)
    except Exception as exc:  # noqa: BLE001 - one archive's failure must not lose the others
        return name, rows, f"stopped early: {type(exc).__name__}: {str(exc)[:160]}"
    return name, rows, "complete"


# --- the candidate file -----------------------------------------------------------------------------------

def load(out: pathlib.Path) -> dict[str, dict[str, Any]]:
    if not out.is_file():
        return {}
    return {r["id"]: r for r in map(json.loads, out.read_text(encoding="utf-8").splitlines()) if r}


def merge(old: dict[str, dict[str, Any]], name: str, rows: dict[str, dict[str, Any]], complete: bool, today: str) -> dict[str, dict[str, Any]]:
    """Replace one archive's rows, keeping first-seen dates. A run cut short only adds."""
    kept = {k: v for k, v in old.items() if v["portal"] != name or not complete}
    for k, row in rows.items():
        kept[k] = {**row, "first_seen": old.get(k, {}).get("first_seen", today)}
    return kept


def save(rows: dict[str, dict[str, Any]], out: pathlib.Path) -> None:
    text = "".join(json.dumps(rows[k], ensure_ascii=False, sort_keys=True) + "\n" for k in sorted(rows))
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(out)


def dedupe(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """The same deposit can be listed by HTR-United and by its host; keep the first by shared key."""
    seen: set[str] = set()
    out = []
    for r in sorted(rows, key=lambda r: (r["portal"] != "htr-united", r["id"])):
        if not seen & set(r["keys"]):
            out.append(r)
        seen |= set(r["keys"])
    return out


def taken(path: pathlib.Path, add: Iterable[str] = (), now: float | None = None) -> set[str]:
    """Candidates another session took in the last six hours; `add` records new ones under the same lock."""
    now = time.time() if now is None else now
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+", encoding="utf-8") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        fh.seek(0)
        raw = fh.read()
        live = {k: t for k, t in (json.loads(raw) if raw.strip() else {}).items() if now - t < TAKE_SECONDS}
        before = set(live)
        fresh = {k: now for k in add if k not in live}
        if fresh:
            live.update(fresh)
            fh.seek(0)
            fh.truncate()
            json.dump(live, fh)
    return before


def covered_languages(state: dict[str, Any]) -> set[str]:
    """Codes of covered Tier 2 languages, so another source for one is not offered as a new Tier 3 language."""
    return {e["id"] for group in ("top_40_languages", "un_national_languages") for e in state["tier2"][group] if e["covered"]}


def nominate(rows: Iterable[dict[str, Any]], gaps: list[dict[str, Any]], seen: Seen, hidden: set[str] = frozenset(),
             covered: set[str] = frozenset()) -> list[dict[str, Any]]:
    """Candidates not yet used or ruled out that match an open gap, best gap first."""
    out = []
    held = {g["id"] for g in gaps if g.get("held")}
    for r in dedupe(rows):
        found = [m for m in match(r, gaps) if m[0].removeprefix("tier3:") not in covered]
        if not found or r["id"] in hidden or (r.get("pages") or 10) < 10:
            continue
        status = seen.status(r["keys"])
        if status in ("new", "mentioned"):
            out.append({**r, "gaps": found, "seen": status, "held": sorted(held & {g for g, _, _ in found})})
    # A record with no date and no sign of old material is usually a modern dataset that names the language.
    out.sort(key=lambda r: (not (r.get("historical") or r.get("years")), TIER_RANK[r["gaps"][0][1]], not r["gaps"][0][2], r["seen"] != "new", -int(r.get("pages") or 0), r["id"]))
    return out


def spread(nominees: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    """Take one candidate per best gap in turn, so a batch covers many gaps instead of one well-supplied one."""
    queues: dict[str, collections.deque[dict[str, Any]]] = {}
    for r in nominees:
        queues.setdefault(r["gaps"][0][0], collections.deque()).append(r)
    out: list[dict[str, Any]] = []
    while queues and len(out) < limit:
        for gap in list(queues):
            out.append(queues[gap].popleft())
            if not queues[gap]:
                del queues[gap]
            if len(out) == limit:
                break
    return out


def describe(r: dict[str, Any]) -> str:
    facts = [f"{r['pages']} pages" if r.get("pages") else "", "-".join(map(str, r["years"])) if r.get("years") else "undated",
             r.get("modality", ""), r.get("licence") or "", "already mentioned in our notes" if r["seen"] == "mentioned" else ""]
    shown = [f"{g} [{t}{'' if dated else ', dates unchecked'}{', also on the work sheet' if g in r['held'] else ''}]" for g, t, dated in r["gaps"][:6]]
    more = f" +{len(r['gaps']) - 6} more" if len(r["gaps"]) > 6 else ""
    return f"- {r['title']}\n    {r['url']}\n    {'; '.join(f for f in facts if f)}\n    may fill: {', '.join(shown)}{more}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--harvest", action="store_true")
    ap.add_argument("--portal", action="append", choices=sorted(HARVESTERS))
    ap.add_argument("--portals", action="store_true")
    ap.add_argument("--batch", choices=sorted(HARVESTERS))
    ap.add_argument("--take", action="store_true")
    ap.add_argument("--gap")
    ap.add_argument("--limit", type=int, default=12)
    ap.add_argument("--out", type=pathlib.Path, default=DEFAULT_OUT)
    args = ap.parse_args(argv)

    if args.harvest:
        today = datetime.date.today().isoformat()
        with concurrent.futures.ThreadPoolExecutor(len(HARVESTERS)) as pool:
            jobs = [pool.submit(run_harvester, name) for name in args.portal or list(HARVESTERS)]
            for job in concurrent.futures.as_completed(jobs):
                name, found, note = job.result()
                # Read again each time, so a second harvest of other archives is not overwritten.
                save(merge(load(args.out), name, found, note == "complete", today), args.out)
                print(f"{name}: {len(found)} records, {note}", flush=True)
        return 0

    rows = load(args.out)
    if not rows:
        print("No candidate file yet; run --harvest first.")
        return 1
    state = bp.build_state()
    gaps = open_gaps(state)
    claims = CACHE / "taken.json"
    nominees = nominate(rows.values(), gaps, Seen(args.out), taken(claims), covered_languages(state))
    if args.portals:
        age = (time.time() - args.out.stat().st_mtime) / 86400
        print(f"List refreshed {age:.0f} days ago" + ("; run --harvest" if age > 14 else ""))
        print(f"{len(gaps)} open gaps; {len(nominees)} unseen candidates that may fill one.")
        for name in HARVESTERS:
            mine = [r for r in nominees if r["portal"] == name]
            covered = {(g, t) for r in mine for g, t, _ in r["gaps"]}
            tiers = collections.Counter(t for _, t in covered)
            unplaced = sum(1 for r in rows.values() if r["portal"] == name and not r.get("languages"))
            print(f"  {name:12s} {len(mine):4d} candidates (another {unplaced} name no language); gaps they may fill: " + ", ".join(f"{t} {tiers[t]}" for t in TIER_RANK if tiers[t]))
        return 0
    if args.gap:
        nominees = [r for r in nominees if any(args.gap in (g, g.split(":")[-1]) for g, _, _ in r["gaps"])][:args.limit]
    elif args.batch:
        nominees = spread([r for r in nominees if r["portal"] == args.batch], args.limit)
        if args.take:
            lost = taken(claims, [r["id"] for r in nominees])
            nominees = [r for r in nominees if r["id"] not in lost]
    else:
        ap.error("choose --harvest, --portals, --batch or --gap")
    if args.batch in LOGIN and nominees:
        print("These need the owner's login. Screen the descriptions, then put the good ones on the work sheet as one entry.")
    print("\n".join(map(describe, nominees)) or "No unseen candidates.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
