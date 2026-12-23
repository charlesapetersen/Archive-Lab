#!/usr/bin/env python3
"""Canonical Table & Ledger scorer for ArchiveOCR-Index v1.0 (Category 3).

Implements Section 4.2 of `execution-plans/archiveocr-index-v1-plan.md`:
- Canonical Cell-JSON schema: `(row, col, rowspan, colspan, text, is_blank)`.
- Deterministic canonical parser for restricted HTML `<table>` outputs.
- Primary [0, 1] metric: Monotonically Aligned Nonempty-Cell F1
    F1_cell = 2 * sum_{(r,c) in M} NES(ref_{r,c}, pred_{r,c})
              / (|nonempty ref cells| + |nonempty pred cells|)
  with zero weight for blank-blank matches.
- Mandatory diagnostics:
  - `(row_label, col_header, value)` triple accuracy / F1
  - `grits_topology` (factored 2D monotonic span-IoU similarity)
  - `teds` (Tree-Edit-Distance-based Similarity via pure-Python Zhang-Shasha)
  - `exact_numeric_cell_accuracy`
  - `nonempty_cell_recall`

Design conventions (documented for Fixture 6 determinism):
- Logical anchor counting: A merged cell with `(rowspan, colspan)` is counted
  ONCE at its top-left anchor `(row, col)` in `|nonempty ref cells|`,
  `|nonempty pred cells|`, and text NES sums. Expanded occupancy slots are used
  for HTML grid placement and `grits_topology` span geometry.
- Ditto marks (`"`, `''`, `〃`, `do.`, `idem`): Scored literally as nonempty
  text; never auto-expanded.
- Repeated headers: Treated as ordinary logical rows in document order; the
  monotonic alignment preserves distinct header occurrences.
- Multi-table pages: Tables are aligned monotonically in page order via 1D DP
  maximizing pooled F1 numerator; unmatched tables contribute their nonempty
  cell counts to the pooled denominator.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from html import escape as html_escape
from html.parser import HTMLParser
import re
from typing import Any, Mapping, Sequence
import unicodedata

TABLE_SCORER_VERSION = "archiveocr-table-scorer-v1"

_BIDI_RE = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]")
_WS_RE = re.compile(r"\s+")
_NUMERIC_CELL_RE = re.compile(r"^[+-]?[\d£$€¥¢%,./:\-–—−\s]+$")
_HAS_DIGIT_RE = re.compile(r"\d")
_CHAR_TRANS = str.maketrans({
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2013": "-",
    "\u2014": "-",
    "\u2212": "-",
})

_GRAPH_MOD = None
try:
    import regex as _regex  # type: ignore[import-not-found]
    _GRAPH_MOD = _regex.compile(r"\X")
except ImportError:
    _GRAPH_MOD = None


def normalize_cell_text(text: str) -> str:
    """Normalize cell text deterministically (NFC, bidi strip, quote/dash fold, ws)."""
    if not text:
        return ""
    s = unicodedata.normalize("NFC", text)
    s = _BIDI_RE.sub("", s).translate(_CHAR_TRANS)
    return _WS_RE.sub(" ", s).strip()


def _split_graphemes(text: str) -> list[str]:
    """Split text into grapheme clusters (`\\X` via regex if present, else stdlib)."""
    if _GRAPH_MOD is not None:
        return _GRAPH_MOD.findall(text)
    if not text:
        return []
    clusters: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        cur = [ch]
        i += 1
        while i < n:
            nxt = text[i]
            cat = unicodedata.category(nxt)
            if cat in ("Mn", "Mc", "Me") or nxt in ("\u200d", "\ufe0f"):
                cur.append(nxt)
                i += 1
                if nxt == "\u200d" and i < n:
                    cur.append(text[i])
                    i += 1
            else:
                break
        clusters.append("".join(cur))
    return clusters


def _levenshtein(a: Sequence[str], b: Sequence[str]) -> int:
    """Exact Levenshtein distance using O(min(|a|,|b|)) memory."""
    if a == b:
        return 0
    la, lb = len(a), len(b)
    if la == 0:
        return lb
    if lb == 0:
        return la
    if la < lb:
        a, b = b, a
        la, lb = lb, la
    prev = list(range(lb + 1))
    for i in range(1, la + 1):
        ai = a[i - 1]
        cur = [i] + [0] * lb
        for j in range(1, lb + 1):
            cost = 0 if ai == b[j - 1] else 1
            v_del = prev[j] + 1
            v_ins = cur[j - 1] + 1
            v_sub = prev[j - 1] + cost
            cur[j] = v_del if (v_del <= v_ins and v_del <= v_sub) else (v_ins if v_ins <= v_sub else v_sub)
        prev = cur
    return prev[lb]


def nes(ref: str, pred: str) -> float:
    """Normalized Edit Similarity (1 - Levenshtein / max_len) on grapheme clusters."""
    a = _split_graphemes(ref)
    b = _split_graphemes(pred)
    if len(a) == len(ref) and len(b) == len(pred):
        # Fast path when each code point is its own cluster.
        max_len = max(len(ref), len(pred))
        if max_len == 0:
            return 1.0
        return 1.0 - _levenshtein(ref, pred) / max_len
    max_len = max(len(a), len(b))
    if max_len == 0:
        return 1.0
    return 1.0 - _levenshtein(a, b) / max_len


def is_numeric_cell(text: str) -> bool:
    """Return True if normalized cell text represents a numeric/monetary/date-like value."""
    norm = normalize_cell_text(text)
    if not norm or not _HAS_DIGIT_RE.search(norm):
        return False
    return bool(_NUMERIC_CELL_RE.match(norm))


@dataclass(frozen=True)
class Cell:
    """Canonical logical table cell."""
    row: int
    col: int
    rowspan: int = 1
    colspan: int = 1
    text: str = ""
    is_blank: bool = True
    is_header: bool = False

    def __post_init__(self) -> None:
        if self.row < 0 or self.col < 0:
            raise ValueError(f"Negative cell coordinate: ({self.row}, {self.col})")
        if self.rowspan < 1 or self.colspan < 1:
            raise ValueError(f"Invalid span: ({self.rowspan}, {self.colspan})")
        norm = normalize_cell_text(self.text)
        object.__setattr__(self, "text", norm)
        object.__setattr__(self, "is_blank", (norm == ""))

    def to_json_dict(self) -> dict[str, Any]:
        """Serialize to canonical Cell-JSON record."""
        return {
            "row": self.row,
            "col": self.col,
            "rowspan": self.rowspan,
            "colspan": self.colspan,
            "text": self.text,
            "is_blank": self.is_blank,
        }


@dataclass(frozen=True)
class CanonicalTable:
    """Canonical logical table representation."""
    cells: tuple[Cell, ...]
    n_rows: int
    n_cols: int
    table_id: str = ""

    @classmethod
    def from_cells(cls, cells: Sequence[Cell], table_id: str = "") -> "CanonicalTable":
        sorted_cells = tuple(sorted(cells, key=lambda c: (c.row, c.col, c.rowspan, c.colspan)))
        n_rows = max((c.row + c.rowspan for c in sorted_cells), default=0)
        n_cols = max((c.col + c.colspan for c in sorted_cells), default=0)
        return cls(cells=sorted_cells, n_rows=n_rows, n_cols=n_cols, table_id=table_id)

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> "CanonicalTable":
        raw_cells = data.get("cells", [])
        cells: list[Cell] = []
        for entry in raw_cells:
            text = str(entry.get("text", ""))
            is_blank = bool(entry.get("is_blank", normalize_cell_text(text) == ""))
            # Blank cells always normalize text to "".
            if is_blank and normalize_cell_text(text) != "":
                raise ValueError(f"Cell marked is_blank=True has non-empty text: {text!r}")
            cells.append(Cell(
                row=int(entry["row"]),
                col=int(entry["col"]),
                rowspan=int(entry.get("rowspan", 1)),
                colspan=int(entry.get("colspan", 1)),
                text="" if is_blank else text,
                is_blank=is_blank,
                is_header=bool(entry.get("is_header", False)),
            ))
        return cls.from_cells(cells, table_id=str(data.get("table_id", "")))

    def to_json_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "n_rows": self.n_rows,
            "n_cols": self.n_cols,
            "cells": [c.to_json_dict() for c in self.cells],
        }
        if self.table_id:
            out["table_id"] = self.table_id
        return out

    def anchor_map(self) -> dict[tuple[int, int], Cell]:
        return {(c.row, c.col): c for c in self.cells}

    def nonempty_cells(self) -> tuple[Cell, ...]:
        return tuple(c for c in self.cells if not c.is_blank)

    def occupancy_grid(self) -> list[list[Cell | None]]:
        grid: list[list[Cell | None]] = [[None] * self.n_cols for _ in range(self.n_rows)]
        for c in self.cells:
            for dr in range(c.rowspan):
                for dc in range(c.colspan):
                    r, col = c.row + dr, c.col + dc
                    if 0 <= r < self.n_rows and 0 <= col < self.n_cols:
                        if grid[r][col] is None:
                            grid[r][col] = c
        return grid

    def to_html(self) -> str:
        """Render canonical restricted HTML `<table>` markup."""
        by_row: dict[int, list[Cell]] = {}
        for c in self.cells:
            by_row.setdefault(c.row, []).append(c)
        lines = ["<table>"]
        for r in range(self.n_rows):
            row_cells = sorted(by_row.get(r, []), key=lambda c: c.col)
            parts: list[str] = []
            for c in row_cells:
                attrs: list[str] = []
                if c.rowspan > 1:
                    attrs.append(f'rowspan="{c.rowspan}"')
                if c.colspan > 1:
                    attrs.append(f'colspan="{c.colspan}"')
                attr_str = (" " + " ".join(attrs)) if attrs else ""
                tag = "th" if c.is_header else "td"
                parts.append(f"<{tag}{attr_str}>{html_escape(c.text)}</{tag}>")
            lines.append("<tr>" + "".join(parts) + "</tr>")
        lines.append("</table>")
        return "\n".join(lines)


def _parse_span(raw: str | None) -> int:
    if raw is None:
        return 1
    try:
        val = int(raw.strip())
    except ValueError:
        return 1
    if val < 1:
        return 1
    return min(val, 1000)


class _RestrictedTableHTMLParser(HTMLParser):
    """Deterministic parser for restricted HTML `<table>` output."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[CanonicalTable] = []
        self._table_depth = 0
        self._in_caption = 0
        self._in_section: str = "tbody"
        self._in_row = False
        self._in_cell = False
        self._cur_row_idx = 0
        self._cur_col_idx = 0
        self._cur_cell_tag = "td"
        self._cur_cell_rs = 1
        self._cur_cell_cs = 1
        self._cur_cell_buf: list[str] = []
        self._cur_cells: list[Cell] = []
        self._occupied: set[tuple[int, int]] = set()
        self._row_has_cell = False

    def _finish_cell(self) -> None:
        if not self._in_cell:
            return
        while (self._cur_row_idx, self._cur_col_idx) in self._occupied:
            self._cur_col_idx += 1
        r = self._cur_row_idx
        c = self._cur_col_idx
        rs = self._cur_cell_rs
        cs = self._cur_cell_cs
        text = normalize_cell_text("".join(self._cur_cell_buf))
        is_header = (self._cur_cell_tag == "th" or self._in_section == "thead")
        self._cur_cells.append(Cell(
            row=r,
            col=c,
            rowspan=rs,
            colspan=cs,
            text=text,
            is_blank=(text == ""),
            is_header=is_header,
        ))
        for dr in range(rs):
            for dc in range(cs):
                self._occupied.add((r + dr, c + dc))
        self._cur_col_idx = c + cs
        self._in_cell = False
        self._cur_cell_buf = []
        self._row_has_cell = True

    def _finish_row(self) -> None:
        if self._in_cell:
            self._finish_cell()
        if self._in_row:
            if self._row_has_cell or any(r == self._cur_row_idx for r, _ in self._occupied):
                self._cur_row_idx += 1
            self._in_row = False
            self._cur_col_idx = 0
            self._row_has_cell = False

    def _finish_table(self) -> None:
        self._finish_row()
        if self._cur_cells:
            self.tables.append(CanonicalTable.from_cells(self._cur_cells))
        self._cur_cells = []
        self._occupied = set()
        self._cur_row_idx = 0
        self._cur_col_idx = 0
        self._in_section = "tbody"
        self._in_row = False
        self._in_cell = False
        self._row_has_cell = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if tag == "table":
            self._table_depth += 1
            if self._table_depth == 1:
                self._cur_cells = []
                self._occupied = set()
                self._cur_row_idx = 0
                self._cur_col_idx = 0
                self._in_section = "tbody"
            return
        if self._table_depth != 1:
            return
        if tag == "caption":
            self._in_caption += 1
            return
        if self._in_caption > 0:
            return
        if tag in ("thead", "tbody", "tfoot"):
            self._finish_row()
            self._in_section = tag
            return
        if tag == "tr":
            self._finish_row()
            self._in_row = True
            self._cur_col_idx = 0
            self._row_has_cell = False
            return
        if tag in ("td", "th"):
            if not self._in_row:
                self._in_row = True
                self._cur_col_idx = 0
                self._row_has_cell = False
            if self._in_cell:
                self._finish_cell()
            self._in_cell = True
            self._cur_cell_tag = tag
            self._cur_cell_rs = _parse_span(attr_map.get("rowspan"))
            self._cur_cell_cs = _parse_span(attr_map.get("colspan"))
            self._cur_cell_buf = []
            return
        if tag == "br" and self._in_cell:
            self._cur_cell_buf.append(" ")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "table" and self._table_depth > 0:
            if self._table_depth == 1:
                self._finish_table()
            self._table_depth -= 1
            return
        if self._table_depth != 1:
            return
        if tag == "caption" and self._in_caption > 0:
            self._in_caption -= 1
            return
        if self._in_caption > 0:
            return
        if tag in ("td", "th"):
            self._finish_cell()
        elif tag == "tr":
            self._finish_row()
        elif tag in ("thead", "tbody", "tfoot"):
            self._finish_row()
            self._in_section = "tbody"

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t == "br" and self._table_depth == 1 and self._in_cell and self._in_caption == 0:
            self._cur_cell_buf.append(" ")
            return
        if t in ("td", "th"):
            self.handle_starttag(t, attrs)
            self.handle_endtag(t)

    def handle_data(self, data: str) -> None:
        if self._table_depth == 1 and self._in_cell and self._in_caption == 0:
            self._cur_cell_buf.append(data)

    def close(self) -> None:
        super().close()
        if self._table_depth >= 1:
            self._finish_table()
            self._table_depth = 0


def parse_html_tables(html_text: str) -> list[CanonicalTable]:
    """Parse one or more HTML `<table>` blocks deterministically."""
    parser = _RestrictedTableHTMLParser()
    parser.feed(html_text)
    parser.close()
    return parser.tables


def _lcs_dp(weights: list[list[float]]) -> tuple[float, list[tuple[int, int]]]:
    """Exact 1D monotonic weighted alignment between two sequences."""
    n = len(weights)
    m = len(weights[0]) if n > 0 else 0
    if n == 0 or m == 0:
        return 0.0, []
    dp = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        row_w = weights[i - 1]
        prev = dp[i - 1]
        cur = dp[i]
        for j in range(1, m + 1):
            best = prev[j] if prev[j] >= cur[j - 1] else cur[j - 1]
            cand = prev[j - 1] + row_w[j - 1]
            cur[j] = cand if cand >= best else best
    # Backtrack deterministically (prefer diagonal on exact match > 0, then up, then left).
    pairs: list[tuple[int, int]] = []
    i, j = n, m
    eps = 1e-12
    while i > 0 and j > 0:
        w = weights[i - 1][j - 1]
        if w > eps and abs(dp[i][j] - (dp[i - 1][j - 1] + w)) <= eps:
            pairs.append((i - 1, j - 1))
            i -= 1
            j -= 1
        elif dp[i - 1][j] >= dp[i][j - 1]:
            i -= 1
        else:
            j -= 1
    pairs.reverse()
    return dp[n][m], pairs


def _factored_2d_align(
    n_r: int,
    m_r: int,
    n_p: int,
    m_p: int,
    pair_score,
    max_iters: int = 5,
) -> tuple[float, list[tuple[int, int]], list[tuple[int, int]]]:
    """Factored 2D monotonic alignment (GriTS-style alternating LCS DP)."""
    if n_r == 0 or m_r == 0 or n_p == 0 or m_p == 0:
        return 0.0, [], []

    # Step 1: initial row-pair weights via per-row column LCS.
    w_row = [[0.0] * n_p for _ in range(n_r)]
    for r in range(n_r):
        for rp in range(n_p):
            col_mat = [[pair_score(r, c, rp, cp) for cp in range(m_p)] for c in range(m_r)]
            val, _ = _lcs_dp(col_mat)
            w_row[r][rp] = val

    _, row_pairs = _lcs_dp(w_row)
    col_pairs: list[tuple[int, int]] = []
    best_total = -1.0

    for _ in range(max_iters):
        # Optimize columns given current row alignment.
        w_col = [[0.0] * m_p for _ in range(m_r)]
        for c in range(m_r):
            for cp in range(m_p):
                s = 0.0
                for r, rp in row_pairs:
                    s += pair_score(r, c, rp, cp)
                w_col[c][cp] = s
        total_c, new_col_pairs = _lcs_dp(w_col)

        # Optimize rows given updated column alignment.
        w_row2 = [[0.0] * n_p for _ in range(n_r)]
        for r in range(n_r):
            for rp in range(n_p):
                s = 0.0
                for c, cp in new_col_pairs:
                    s += pair_score(r, c, rp, cp)
                w_row2[r][rp] = s
        total_r, new_row_pairs = _lcs_dp(w_row2)

        if total_r >= total_c:
            total, row_pairs_cand, col_pairs_cand = total_r, new_row_pairs, new_col_pairs
        else:
            total, row_pairs_cand, col_pairs_cand = total_c, row_pairs, new_col_pairs

        if total > best_total + 1e-12:
            best_total = total
            row_pairs = row_pairs_cand
            col_pairs = col_pairs_cand
        else:
            break

    return max(0.0, best_total), row_pairs, col_pairs


def _relative_span_iou(
    r: int,
    c: int,
    rs_cell: Cell,
    rp: int,
    cp: int,
    ps_cell: Cell,
) -> float:
    """GriTS-Topology relative span IoU at matched grid slot `(r, c)` vs `(rp, cp)`."""
    top_r = r - rs_cell.row
    bot_r = (rs_cell.row + rs_cell.rowspan) - r
    left_r = c - rs_cell.col
    right_r = (rs_cell.col + rs_cell.colspan) - c

    top_p = rp - ps_cell.row
    bot_p = (ps_cell.row + ps_cell.rowspan) - rp
    left_p = cp - ps_cell.col
    right_p = (ps_cell.col + ps_cell.colspan) - cp

    inter_h = min(top_r, top_p) + min(bot_r, bot_p)
    inter_w = min(left_r, left_p) + min(right_r, right_p)
    inter_area = inter_h * inter_w
    area_r = rs_cell.rowspan * rs_cell.colspan
    area_p = ps_cell.rowspan * ps_cell.colspan
    union = area_r + area_p - inter_area
    return (inter_area / union) if union > 0 else 0.0


def grits_topology(ref: CanonicalTable, pred: CanonicalTable) -> float:
    """Factored 2D monotonic GriTS-Topology F1."""
    if ref.n_rows == 0 or ref.n_cols == 0:
        return 1.0 if (pred.n_rows == 0 or pred.n_cols == 0) else 0.0
    if pred.n_rows == 0 or pred.n_cols == 0:
        return 0.0
    g_ref = ref.occupancy_grid()
    g_pred = pred.occupancy_grid()

    def pair_score(r: int, c: int, rp: int, cp: int) -> float:
        cr = g_ref[r][c]
        cp_cell = g_pred[rp][cp]
        if cr is None or cp_cell is None:
            return 0.0
        return _relative_span_iou(r, c, cr, rp, cp, cp_cell)

    matched, _, _ = _factored_2d_align(ref.n_rows, ref.n_cols, pred.n_rows, pred.n_cols, pair_score)
    n_ref_occ = sum(1 for row in g_ref for cell in row if cell is not None)
    n_pred_occ = sum(1 for row in g_pred for cell in row if cell is not None)
    denom = n_ref_occ + n_pred_occ
    return (2.0 * matched / denom) if denom > 0 else 1.0


def extract_triples(table: CanonicalTable) -> Counter[tuple[str, str, str]]:
    """Extract `(row_label, col_header, value)` triples for nonempty data cells.

    Header rows are rows where `is_header=True` appears (defaulting to row 0 if
    the table has >=2 rows and no explicit header row). Row label is column 0
    occupancy text. Spanned headers/labels propagate via the occupancy grid.
    """
    if table.n_rows < 2 or table.n_cols < 2:
        return Counter()
    grid = table.occupancy_grid()
    explicit_header_rows = {c.row for c in table.cells if c.is_header and c.row < table.n_rows}
    if explicit_header_rows:
        # Take leading contiguous block of header rows.
        header_end = 0
        while header_end in explicit_header_rows:
            header_end += 1
        if header_end == 0:
            header_end = 1
    else:
        header_end = 1

    col_headers: list[str] = []
    for col in range(table.n_cols):
        parts: list[str] = []
        seen: set[str] = set()
        for r in range(header_end):
            cell = grid[r][col]
            if cell and cell.text and cell.text not in seen:
                parts.append(cell.text)
                seen.add(cell.text)
        col_headers.append(" / ".join(parts))

    triples: Counter[tuple[str, str, str]] = Counter()
    for c in table.cells:
        if c.is_blank or c.row < header_end or c.col == 0:
            continue
        rl_cell = grid[c.row][0]
        row_label = rl_cell.text if rl_cell else ""
        ch = col_headers[c.col] if c.col < len(col_headers) else ""
        triples[(row_label, ch, c.text)] += 1
    return triples


def triple_metrics(ref: CanonicalTable, pred: CanonicalTable) -> dict[str, float]:
    """Compute multiset F1 / accuracy for `(row_label, col_header, value)` triples."""
    r_triples = extract_triples(ref)
    p_triples = extract_triples(pred)
    n_ref = sum(r_triples.values())
    n_pred = sum(p_triples.values())
    if n_ref == 0 and n_pred == 0:
        return {"triple_f1": 1.0, "triple_recall": 1.0, "triple_precision": 1.0, "n_ref_triples": 0, "n_pred_triples": 0}
    matched = sum((r_triples & p_triples).values())
    rec = (matched / n_ref) if n_ref > 0 else 0.0
    prec = (matched / n_pred) if n_pred > 0 else 0.0
    f1 = (2.0 * matched / (n_ref + n_pred)) if (n_ref + n_pred) > 0 else 0.0
    return {
        "triple_f1": f1,
        "triple_recall": rec,
        "triple_precision": prec,
        "n_ref_triples": n_ref,
        "n_pred_triples": n_pred,
    }


# --- Pure-Python Zhang-Shasha Tree Edit Distance for TEDS ---

@dataclass
class _DOMNode:
    label: str
    children: list["_DOMNode"]


def _table_to_dom(table: CanonicalTable) -> _DOMNode:
    by_row: dict[int, list[Cell]] = {}
    for c in table.cells:
        by_row.setdefault(c.row, []).append(c)
    row_nodes: list[_DOMNode] = []
    for r in range(table.n_rows):
        cell_nodes: list[_DOMNode] = []
        for c in sorted(by_row.get(r, []), key=lambda x: x.col):
            lbl = f"cell:{c.rowspan}x{c.colspan}:{c.text}"
            cell_nodes.append(_DOMNode(label=lbl, children=[]))
        row_nodes.append(_DOMNode(label="tr", children=cell_nodes))
    return _DOMNode(label="table", children=row_nodes)


def _node_relabel_cost(a: str, b: str) -> float:
    if a == b:
        return 0.0
    if a.startswith("cell:") and b.startswith("cell:"):
        _, spa, txta = a.split(":", 2)
        _, spb, txtb = b.split(":", 2)
        if spa == spb:
            return 1.0 - nes(txta, txtb)
        return 0.5 + 0.5 * (1.0 - nes(txta, txtb))
    return 1.0


def _zhang_shasha(root1: _DOMNode, root2: _DOMNode) -> tuple[float, int, int]:
    """Compute Zhang-Shasha tree edit distance (pure Python)."""
    def index_tree(root: _DOMNode):
        nodes: list[_DOMNode] = []
        lmds: list[int] = []

        def post(node: _DOMNode) -> int:
            child_lmds = [post(ch) for ch in node.children]
            idx = len(nodes)
            nodes.append(node)
            lmds.append(child_lmds[0] if child_lmds else idx)
            return lmds[idx]

        post(root)
        # Keyroots: highest index node for each leftmost leaf descendant.
        kr_map: dict[int, int] = {}
        for i, lm in enumerate(lmds):
            kr_map[lm] = i
        keyroots = sorted(kr_map.values())
        return nodes, lmds, keyroots

    n1, l1, kr1 = index_tree(root1)
    n2, l2, kr2 = index_tree(root2)
    sz1, sz2 = len(n1), len(n2)
    td = [[0.0] * sz2 for _ in range(sz1)]

    for x in kr1:
        lx = l1[x]
        for y in kr2:
            ly = l2[y]
            rows = x - lx + 2
            cols = y - ly + 2
            fd = [[0.0] * cols for _ in range(rows)]
            for i in range(1, rows):
                fd[i][0] = fd[i - 1][0] + 1.0
            for j in range(1, cols):
                fd[0][j] = fd[0][j - 1] + 1.0
            for i in range(1, rows):
                ni = lx + i - 1
                li = l1[ni]
                for j in range(1, cols):
                    nj = ly + j - 1
                    lj = l2[nj]
                    if li == lx and lj == ly:
                        cost = _node_relabel_cost(n1[ni].label, n2[nj].label)
                        v = min(
                            fd[i - 1][j] + 1.0,
                            fd[i][j - 1] + 1.0,
                            fd[i - 1][j - 1] + cost,
                        )
                        fd[i][j] = v
                        td[ni][nj] = v
                    else:
                        di = li - lx
                        dj = lj - ly
                        fd[i][j] = min(
                            fd[i - 1][j] + 1.0,
                            fd[i][j - 1] + 1.0,
                            fd[di][dj] + td[ni][nj],
                        )
    return td[sz1 - 1][sz2 - 1], sz1, sz2


def teds_score(ref: CanonicalTable, pred: CanonicalTable) -> float:
    """Tree-Edit-Distance-based Similarity (TEDS) in [0, 1]."""
    dist, sz1, sz2 = _zhang_shasha(_table_to_dom(ref), _table_to_dom(pred))
    denom = max(sz1, sz2)
    return max(0.0, 1.0 - dist / denom) if denom > 0 else 1.0


def score_table(ref: CanonicalTable, pred: CanonicalTable) -> dict[str, Any]:
    """Score a single predicted CanonicalTable against a reference CanonicalTable."""
    ref_anchors = ref.anchor_map()
    pred_anchors = pred.anchor_map()
    n_ref_nonempty = len(ref.nonempty_cells())
    n_pred_nonempty = len(pred.nonempty_cells())

    def cell_nes_score(r: int, c: int, rp: int, cp: int) -> float:
        rc = ref_anchors.get((r, c))
        pc = pred_anchors.get((rp, cp))
        if rc is None or pc is None:
            return 0.0
        # Zero weight for blank-blank or blank-nonempty matches.
        if rc.is_blank or pc.is_blank:
            return 0.0
        return nes(rc.text, pc.text)

    if n_ref_nonempty == 0 and n_pred_nonempty == 0:
        f1_cell = 1.0
        matched_nes = 0.0
        recall = 1.0
        row_pairs: list[tuple[int, int]] = []
        col_pairs: list[tuple[int, int]] = []
    elif n_ref_nonempty == 0 or n_pred_nonempty == 0:
        f1_cell = 0.0
        matched_nes = 0.0
        recall = 0.0 if n_ref_nonempty > 0 else 1.0
        row_pairs = []
        col_pairs = []
    else:
        matched_nes, row_pairs, col_pairs = _factored_2d_align(
            ref.n_rows, ref.n_cols, pred.n_rows, pred.n_cols, cell_nes_score
        )
        denom = n_ref_nonempty + n_pred_nonempty
        f1_cell = (2.0 * matched_nes / denom) if denom > 0 else 1.0
        recall = matched_nes / n_ref_nonempty

    # Exact numeric-cell accuracy over aligned nonempty numeric ref cells.
    row_map = dict(row_pairs)
    col_map = dict(col_pairs)
    num_total = 0
    num_exact = 0
    for rc in ref.nonempty_cells():
        if not is_numeric_cell(rc.text):
            continue
        num_total += 1
        rp = row_map.get(rc.row)
        cp = col_map.get(rc.col)
        if rp is not None and cp is not None:
            pc = pred_anchors.get((rp, cp))
            if pc is not None and not pc.is_blank and pc.text == rc.text:
                num_exact += 1
    num_acc = (num_exact / num_total) if num_total > 0 else None

    triples = triple_metrics(ref, pred)
    topo = grits_topology(ref, pred)
    teds = teds_score(ref, pred)

    return {
        "scorer_version": TABLE_SCORER_VERSION,
        "f1_cell": f1_cell,
        "matched_nes_sum": matched_nes,
        "n_ref_nonempty": n_ref_nonempty,
        "n_pred_nonempty": n_pred_nonempty,
        "nonempty_cell_recall": recall,
        "exact_numeric_cell_accuracy": num_acc,
        "n_ref_numeric": num_total,
        "grits_topology": topo,
        "teds": teds,
        "triple_f1": triples["triple_f1"],
        "triple_recall": triples["triple_recall"],
        "triple_precision": triples["triple_precision"],
        "n_ref_triples": triples["n_ref_triples"],
        "n_pred_triples": triples["n_pred_triples"],
        "aligned_rows": row_pairs,
        "aligned_cols": col_pairs,
    }


def score_tables(
    ref_tables: Sequence[CanonicalTable],
    pred_tables: Sequence[CanonicalTable],
) -> dict[str, Any]:
    """Score a single-table or multi-table page deterministically.

    Aligns tables monotonically in document order maximizing pooled matched NES
    sum. Pooled `f1_cell` counts unmatched tables' nonempty cells in the
    denominator so dropped or hallucinated tables are properly penalized.
    """
    if len(ref_tables) == 0 and len(pred_tables) == 0:
        return {
            "scorer_version": TABLE_SCORER_VERSION,
            "f1_cell": 1.0,
            "matched_nes_sum": 0.0,
            "n_ref_nonempty": 0,
            "n_pred_nonempty": 0,
            "nonempty_cell_recall": 1.0,
            "grits_topology": 1.0,
            "teds": 1.0,
            "triple_f1": 1.0,
            "exact_numeric_cell_accuracy": None,
            "n_ref_tables": 0,
            "n_pred_tables": 0,
            "table_pairs": [],
        }

    n_ref = len(ref_tables)
    n_pred = len(pred_tables)
    total_ref_ne = sum(len(t.nonempty_cells()) for t in ref_tables)
    total_pred_ne = sum(len(t.nonempty_cells()) for t in pred_tables)

    if n_ref == 1 and n_pred == 1:
        res = score_table(ref_tables[0], pred_tables[0])
        res["n_ref_tables"] = 1
        res["n_pred_tables"] = 1
        res["table_pairs"] = [(0, 0)]
        return res

    # Compute pairwise table scores and monotonically align tables.
    pair_results: dict[tuple[int, int], dict[str, Any]] = {}
    w_mat = [[0.0] * n_pred for _ in range(n_ref)]
    for i, rt in enumerate(ref_tables):
        for j, pt in enumerate(pred_tables):
            r = score_table(rt, pt)
            pair_results[(i, j)] = r
            w_mat[i][j] = r["matched_nes_sum"]

    matched_nes, table_pairs = _lcs_dp(w_mat)
    denom = total_ref_ne + total_pred_ne
    f1_cell = (2.0 * matched_nes / denom) if denom > 0 else 1.0
    recall = (matched_nes / total_ref_ne) if total_ref_ne > 0 else (1.0 if total_pred_ne == 0 else 0.0)

    # Aggregate diagnostics over matched table pairs (weighted by ref count).
    n_pairs = len(table_pairs)
    topo = (sum(pair_results[p]["grits_topology"] for p in table_pairs) / max(n_ref, n_pred)) if n_pairs else 0.0
    teds = (sum(pair_results[p]["teds"] for p in table_pairs) / max(n_ref, n_pred)) if n_pairs else 0.0

    # Pool triple counts across page.
    r_tr = Counter()
    p_tr = Counter()
    for t in ref_tables:
        r_tr.update(extract_triples(t))
    for t in pred_tables:
        p_tr.update(extract_triples(t))
    t_match = sum((r_tr & p_tr).values())
    t_denom = sum(r_tr.values()) + sum(p_tr.values())
    triple_f1 = (2.0 * t_match / t_denom) if t_denom > 0 else 1.0

    num_total = 0
    num_exact = 0
    for i, j in table_pairs:
        pr = pair_results[(i, j)]
        nt = pr["n_ref_numeric"]
        if nt > 0 and pr["exact_numeric_cell_accuracy"] is not None:
            num_total += nt
            num_exact += round(pr["exact_numeric_cell_accuracy"] * nt)
    for i, rt in enumerate(ref_tables):
        if i not in {p[0] for p in table_pairs}:
            num_total += sum(1 for c in rt.nonempty_cells() if is_numeric_cell(c.text))
    num_acc = (num_exact / num_total) if num_total > 0 else None

    return {
        "scorer_version": TABLE_SCORER_VERSION,
        "f1_cell": f1_cell,
        "matched_nes_sum": matched_nes,
        "n_ref_nonempty": total_ref_ne,
        "n_pred_nonempty": total_pred_ne,
        "nonempty_cell_recall": recall,
        "exact_numeric_cell_accuracy": num_acc,
        "n_ref_numeric": num_total,
        "grits_topology": topo,
        "teds": teds,
        "triple_f1": triple_f1,
        "n_ref_tables": n_ref,
        "n_pred_tables": n_pred,
        "table_pairs": table_pairs,
    }


def score_html_against_json(
    ref_json: Mapping[str, Any] | Sequence[Mapping[str, Any]],
    pred_html: str,
) -> dict[str, Any]:
    """Score model HTML output against canonical Cell-JSON ground truth."""
    if isinstance(ref_json, Mapping):
        if "tables" in ref_json:
            ref_tables = [CanonicalTable.from_json(t) for t in ref_json["tables"]]
        else:
            ref_tables = [CanonicalTable.from_json(ref_json)]
    else:
        ref_tables = [CanonicalTable.from_json(t) for t in ref_json]
    pred_tables = parse_html_tables(pred_html)
    return score_tables(ref_tables, pred_tables)


__all__ = [
    "TABLE_SCORER_VERSION",
    "Cell",
    "CanonicalTable",
    "normalize_cell_text",
    "nes",
    "is_numeric_cell",
    "parse_html_tables",
    "score_table",
    "score_tables",
    "score_html_against_json",
    "grits_topology",
    "teds_score",
    "extract_triples",
    "triple_metrics",
]
