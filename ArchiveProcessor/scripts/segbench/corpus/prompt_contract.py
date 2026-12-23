#!/usr/bin/env python3
"""Canonical ArchiveOCR-Index v1.0 prompt contract.

Implements Section 4.1 of `execution-plans/archiveocr-index-v1-plan.md`:
- One neutral prompt template sent identically to every evaluated model.
- Parameterized strictly by explicit boolean `convention_flags`.
- Strictly forbids "US archive" wording and any language, date, place, script,
  or work-title hints.

Historical frozen runs (`ocr_truth.PROMPT`, `ocr_panel.PROMPT`) remain untouched
so existing SHA-256 locks (`farmshare_incremental.py`, etc.) keep passing.
"""
from __future__ import annotations

import hashlib
import re
from typing import Mapping

PROMPT_CONTRACT_VERSION = "archiveocr-index-prompt-v1"
OUTPUT_MODES: tuple[str, ...] = ("plain_text", "html_table")
DEFAULT_OUTPUT_MODE = "plain_text"
ALLOWED_HTML_TABLE_TAGS: tuple[str, ...] = (
    "table",
    "thead",
    "tbody",
    "tfoot",
    "tr",
    "th",
    "td",
)
ALLOWED_HTML_TABLE_ATTRS: tuple[str, ...] = ("rowspan", "colspan")

CONVENTION_FLAG_KEYS: tuple[str, ...] = (
    "include_running_heads",
    "include_folios",
    "include_marginalia",
    "include_footnotes",
    "join_line_wrap_hyphens",
    "expand_abbreviations",
    "include_deletions",
)

# Canonical baseline with all optional paratext/normalization flags explicitly False.
# Stage P2 (strata_index_meta.json) attaches the verified per-cluster flags.
DEFAULT_CONVENTION_FLAGS: dict[str, bool] = {k: False for k in CONVENTION_FLAG_KEYS}

# Presets for convenience / smoke testing.
PRESET_ALL_VISIBLE: dict[str, bool] = {
    "include_running_heads": True,
    "include_folios": True,
    "include_marginalia": True,
    "include_footnotes": True,
    "join_line_wrap_hyphens": False,
    "expand_abbreviations": False,
    "include_deletions": False,
}

# Forbidden-hint patterns enforced on rendered canonical prompts (and testable
# against legacy stratum prompts to verify the anti-drift guard actually fires).
_FORBIDDEN_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("us_archive", re.compile(r"\b(?:u\.?s\.?|united states|american)\s+archive\b", re.I)),
    ("year_hint", re.compile(r"\b(?:1[0-9]{3}|20[0-2][0-9])\b")),
    (
        "century_hint",
        re.compile(
            r"\b(?:\d+(?:st|nd|rd|th)|first|second|third|fourth|fifth|sixth|seventh|"
            r"eighth|ninth|tenth|eleventh|twelfth|thirteenth|fourteenth|fifteenth|"
            r"sixteenth|seventeenth|eighteenth|nineteenth|twentieth|twenty-first)"
            r"[- ]century\b",
            re.I,
        ),
    ),
    (
        "language_or_script_hint",
        re.compile(
            r"\b(?:english|french|german|spanish|portuguese|italian|dutch|danish|"
            r"norwegian|swedish|icelandic|welsh|latin|greek|coptic|gothic|slavonic|"
            r"russian|ukrainian|polish|romanian|arabic|maghrebi|hebrew|yiddish|"
            r"aramaic|syriac|persian|farsi|ottoman|turkish|armenian|georgian|"
            r"sanskrit|hindi|bengali|tamil|telugu|kannada|malayalam|odia|gurmukhi|"
            r"punjabi|sinhala|tibetan|chinese|japanese|korean|vietnamese|thai|"
            r"javanese|balinese|tagalog|hawaiian|maori|wolof|swahili|amharic|"
            r"geez|cyrillic|devanagari|ajami|quoc ngu|quốc ngữ|fraktur|kurrent|"
            r"sütterlin|naskh|nastaliq)\b",
            re.I,
        ),
    ),
    (
        "place_hint",
        re.compile(
            r"\b(?:london|paris|lahore|cairo|baghdad|istanbul|beijing|tokyo|"
            r"sri lanka|india|china|japan|korea|egypt|england|scotland|ireland|"
            r"wales|france|germany|russia|ukraine|italy|spain|portugal|australia|"
            r"new zealand|united states|america|africa|asia|europe)\b",
            re.I,
        ),
    ),
    (
        "work_title_hint",
        re.compile(
            r"\b(?:fornander collection|pentagon papers|gospel manuscript|"
            r"wikisource|wikisumber|by the people|hassall letterbook)\b",
            re.I,
        ),
    ),
)


def validate_convention_flags(flags: Mapping[str, object]) -> dict[str, bool]:
    """Validate that `flags` has exactly `CONVENTION_FLAG_KEYS`, each a real bool."""
    if not isinstance(flags, Mapping):
        raise TypeError(f"convention_flags must be a mapping, got {type(flags).__name__}")
    actual = set(flags.keys())
    expected = set(CONVENTION_FLAG_KEYS)
    missing = sorted(expected - actual)
    extra = sorted(actual - expected)
    if missing or extra:
        parts = []
        if missing:
            parts.append(f"missing={missing}")
        if extra:
            parts.append(f"unexpected={extra}")
        raise ValueError("Invalid convention_flags keys: " + ", ".join(parts))
    out: dict[str, bool] = {}
    for key in CONVENTION_FLAG_KEYS:
        val = flags[key]
        if type(val) is not bool:
            raise TypeError(f"convention_flags[{key!r}] must be bool, got {type(val).__name__}")
        out[key] = val
    return out


def _flag_line(key: str, value: bool) -> str:
    if key == "include_running_heads":
        return (
            "Include running heads (repeated top headers)."
            if value
            else "Omit running heads (repeated top headers)."
        )
    if key == "include_folios":
        return (
            "Include page numbers and folio numbers."
            if value
            else "Omit page numbers and folio numbers."
        )
    if key == "include_marginalia":
        return (
            "Include marginalia and side notes, placed in natural reading order."
            if value
            else "Omit marginalia and side notes."
        )
    if key == "include_footnotes":
        return (
            "Include footnotes after the main text they belong to."
            if value
            else "Omit footnotes."
        )
    if key == "join_line_wrap_hyphens":
        return (
            "Join words split by a line-wrap hyphen at the end of a line."
            if value
            else "Keep original line-wrap hyphens and line breaks as printed or written."
        )
    if key == "expand_abbreviations":
        return (
            "Expand standard scribal or typographic abbreviations into full words."
            if value
            else "Keep abbreviations exactly as written; do not expand them."
        )
    if key == "include_deletions":
        return (
            "Include crossed-out or deleted text where legible."
            if value
            else "Omit crossed-out or deleted text."
        )
    raise AssertionError(f"Unhandled convention flag: {key}")


def validate_output_mode(output_mode: object) -> str:
    """Validate that `output_mode` is a supported canonical output mode."""
    if not isinstance(output_mode, str):
        raise TypeError(f"output_mode must be str, got {type(output_mode).__name__}")
    if output_mode not in OUTPUT_MODES:
        raise ValueError(
            f"Invalid output_mode {output_mode!r}; expected one of {OUTPUT_MODES}"
        )
    return output_mode


def render_prompt(
    convention_flags: Mapping[str, object],
    *,
    output_mode: str = DEFAULT_OUTPUT_MODE,
) -> str:
    """Render the canonical neutral prompt for `convention_flags` and `output_mode`."""
    flags = validate_convention_flags(convention_flags)
    mode = validate_output_mode(output_mode)
    if mode == "plain_text":
        lines = [
            "Transcribe all visible text on this historical document page accurately.",
            "",
            "Rules:",
            "- Follow natural reading order (for multi-column pages, read column by column).",
            "- Keep the original spelling, capitalization, and punctuation. Do not correct, modernize, translate, or summarize.",
        ]
        for key in CONVENTION_FLAG_KEYS:
            lines.append(f"- {_flag_line(key, flags[key])}")
        lines.extend(
            [
                "- For a word you cannot read, or one hidden or cut off, write [illegible].",
                "- Omit text from any neighboring page visible at the edge of the image, and omit modern rulers, color bars, or labels not belonging to the document itself.",
                "- Output only the plain-text transcription, with no commentary and no Markdown formatting.",
            ]
        )
        return "\n".join(lines)

    tags_list = ", ".join(f"<{tag}>" for tag in ALLOWED_HTML_TABLE_TAGS)
    attrs_list = " and ".join(ALLOWED_HTML_TABLE_ATTRS)
    lines = [
        "Transcribe all visible tables and ledger grids on this historical document page accurately as restricted HTML.",
        "",
        "Rules:",
        "- Follow natural reading order; if the page contains multiple tables, output each as a separate <table>...</table> element in order. Do not nest tables.",
        f"- Use only these HTML tags: {tags_list}. Use only {attrs_list} integer attributes on <th> or <td> for merged cells.",
        "- Preserve exact row and column structure, including empty cells as empty <td></td> or <th></th> elements.",
        "- Keep the original spelling, capitalization, punctuation, numbers, symbols, and units. Do not correct, modernize, translate, calculate, or summarize.",
        '- Keep ditto marks (such as ", \'\', 〃, do., or idem) literally as written; do not expand them.',
    ]
    for key in CONVENTION_FLAG_KEYS:
        lines.append(f"- {_flag_line(key, flags[key])}")
    lines.extend(
        [
            "- For a word or value you cannot read, or one hidden or cut off, write [illegible].",
            "- Omit text from any neighboring page visible at the edge of the image, and omit modern rulers, color bars, or labels not belonging to the document itself.",
            "- Output only the restricted HTML table markup, with no commentary and no Markdown code fences or formatting.",
        ]
    )
    return "\n".join(lines)


def find_forbidden_hints(prompt_text: str) -> list[tuple[str, str]]:
    """Return list of `(rule_name, matched_text)` hints found in `prompt_text`."""
    hits: list[tuple[str, str]] = []
    for name, pattern in _FORBIDDEN_PATTERNS:
        for match in pattern.finditer(prompt_text or ""):
            hits.append((name, match.group(0)))
    return hits


def prompt_sha256(prompt_text: str) -> str:
    return hashlib.sha256(prompt_text.encode("utf-8")).hexdigest()


def prompt_bundle(
    convention_flags: Mapping[str, object],
    *,
    output_mode: str = DEFAULT_OUTPUT_MODE,
) -> dict[str, object]:
    """Return the complete immutable prompt record suitable for run manifests."""
    flags = validate_convention_flags(convention_flags)
    mode = validate_output_mode(output_mode)
    text = render_prompt(flags, output_mode=mode)
    hints = find_forbidden_hints(text)
    if hints:
        raise ValueError(f"Canonical prompt triggered forbidden-hint guard: {hints}")
    return {
        "version": PROMPT_CONTRACT_VERSION,
        "output_mode": mode,
        "convention_flags": flags,
        "text": text,
        "sha256": prompt_sha256(text),
    }
