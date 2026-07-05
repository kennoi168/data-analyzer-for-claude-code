"""
Render a Markdown report to PDF.

Self-contained renderer built on fpdf2 + Pillow. No CSS, no headless browser.
See .claude/skills/pdf-renderer/SKILL.md for the layout contract.

Usage:
    python scripts/render_pdf.py <source.md> <output.pdf> [<charts_dir>]
"""
from __future__ import annotations

import math
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import cast

from fpdf import FPDF
from fpdf.enums import MethodReturnValue, XPos, YPos


# ---------------------------------------------------------------------------
# Theme & fonts
# ---------------------------------------------------------------------------

THEME = {
    "primary":   (33, 64, 95),     # deep navy
    "accent":    (199, 91, 18),    # burnt orange
    "muted":     (110, 110, 110),
    "rule":      (210, 210, 210),
    "text":      (30, 30, 30),
    "table_hdr": (33, 64, 95),
    "table_row": (248, 249, 251),
    "table_grid": (150, 160, 175),  # column/row dividers — deliberately visible
}

FONT_FAMILY = "report"
MONO_FAMILY = "reportmono"

# Fonts resolve cross-platform. For each style we take the first that exists
# from: an explicit env override, then the OS-native Unicode TTF, then
# matplotlib's bundled DejaVu. matplotlib is a hard dependency, so a
# Unicode-capable fallback is ALWAYS present — register_fonts can't crash the
# way the old hardcoded C:\Windows\Fonts paths did off-Windows / when Arial
# was absent. Override any style with PIPELINE_PDF_FONT_{REGULAR,BOLD,ITALIC,
# BOLDITALIC,MONO}.


def _dejavu_dir() -> Path:
    import matplotlib  # lazy: heavy import, only needed at render time

    return Path(matplotlib.get_data_path()) / "fonts" / "ttf"


def _first_existing(*candidates) -> Path | None:
    for c in candidates:
        if not c:
            continue
        p = Path(c)
        if p.is_file():
            return p
    return None


def _resolve_fonts() -> dict[str, Path]:
    dj = _dejavu_dir()
    win = Path(r"C:\Windows\Fonts")
    mac = Path("/Library/Fonts")
    macs = Path("/System/Library/Fonts/Supplemental")
    env = os.environ.get

    regular = _first_existing(
        env("PIPELINE_PDF_FONT_REGULAR"),
        win / "arial.ttf", mac / "Arial.ttf", macs / "Arial.ttf",
        dj / "DejaVuSans.ttf",
    )
    bold = _first_existing(
        env("PIPELINE_PDF_FONT_BOLD"),
        win / "arialbd.ttf", macs / "Arial Bold.ttf",
        dj / "DejaVuSans-Bold.ttf",
    )
    italic = _first_existing(
        env("PIPELINE_PDF_FONT_ITALIC"),
        win / "ariali.ttf", macs / "Arial Italic.ttf",
        dj / "DejaVuSans-Oblique.ttf",
    )
    bolditalic = _first_existing(
        env("PIPELINE_PDF_FONT_BOLDITALIC"),
        win / "arialbi.ttf", macs / "Arial Bold Italic.ttf",
        dj / "DejaVuSans-BoldOblique.ttf",
    )
    mono = _first_existing(
        env("PIPELINE_PDF_FONT_MONO"),
        win / "consola.ttf",
        dj / "DejaVuSansMono.ttf",
    )
    if not (regular and bold and italic and mono):  # pragma: no cover
        raise FileNotFoundError(
            "No usable TTF fonts found, and matplotlib's bundled DejaVu is "
            "missing. Set PIPELINE_PDF_FONT_REGULAR (and _BOLD/_ITALIC/_MONO) "
            "to valid .ttf paths."
        )
    return {"": regular, "B": bold, "I": italic,
            "BI": bolditalic or bold, "mono": mono}


def register_fonts(pdf: FPDF) -> None:
    f = _resolve_fonts()
    pdf.add_font(FONT_FAMILY, "",   str(f[""]))
    pdf.add_font(FONT_FAMILY, "B",  str(f["B"]))
    pdf.add_font(FONT_FAMILY, "I",  str(f["I"]))
    pdf.add_font(FONT_FAMILY, "BI", str(f["BI"]))
    pdf.add_font(MONO_FAMILY, "",   str(f["mono"]))


# ---------------------------------------------------------------------------
# PDF class — header, footer, cover, TOC
# ---------------------------------------------------------------------------

class ReportPDF(FPDF):
    def __init__(self, cover_title: str, run_hash: str, page_size: str = "Letter"):
        super().__init__(orientation="P", unit="mm", format=page_size)
        self.cover_title = cover_title
        self.run_hash = run_hash
        self.set_auto_page_break(auto=True, margin=20)
        self.set_margins(left=18, top=22, right=18)
        self.in_cover = False
        register_fonts(self)
        self.set_font(FONT_FAMILY, "", 11)

    # -- header/footer (rendered on every non-cover page) -------------------
    def header(self):
        if self.in_cover:
            return
        # Truncate the running title so it can't collide with the run-hash on the right.
        max_title_w = self.w - 18 - 65
        title = self.cover_title
        self.set_font(FONT_FAMILY, "", 8)
        while title and self.get_string_width(title) > max_title_w:
            title = title[:-1]
        if title != self.cover_title and title:
            title = title.rstrip() + "…"

        self.set_xy(18, 8)
        self.set_text_color(*THEME["muted"])
        self.cell(max_title_w, 5, title, align="L")
        self.set_xy(self.w - 18 - 50, 8)
        self.cell(50, 5, f"run {self.run_hash}", align="R")
        self.set_draw_color(*THEME["rule"])
        self.set_line_width(0.2)
        self.line(18, 15, self.w - 18, 15)
        self.set_text_color(*THEME["text"])
        # Critical: reset cursor below the header band so content doesn't overlap.
        self.set_xy(self.l_margin, self.t_margin)

    def footer(self):
        if self.in_cover:
            return
        self.set_y(-14)
        self.set_font(FONT_FAMILY, "", 8)
        self.set_text_color(*THEME["muted"])
        self.set_draw_color(*THEME["rule"])
        self.line(18, self.h - 16, self.w - 18, self.h - 16)
        self.cell(0, 5, f"Generated {datetime.now():%Y-%m-%d}", align="L")
        self.set_xy(-30, -14)
        self.cell(20, 5, f"Page {self.page_no()}", align="R")
        self.set_text_color(*THEME["text"])

    # -- cover --------------------------------------------------------------
    def render_cover(self, subtitle: str, meta: dict):
        self.in_cover = True
        # Disable auto-break so the footer line never spills onto a blank page 2.
        self.set_auto_page_break(auto=False)
        self.add_page()

        # Navy header band + orange accent rule
        self.set_fill_color(*THEME["primary"])
        self.rect(0, 0, self.w, 55, style="F")
        self.set_fill_color(*THEME["accent"])
        self.rect(0, 55, self.w, 3, style="F")

        self.set_xy(18, 22)
        self.set_text_color(255, 255, 255)
        self.set_font(FONT_FAMILY, "B", 11)
        self.cell(0, 6, "DATA ANALYSIS PIPELINE",
                  new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_font(FONT_FAMILY, "", 9)
        self.cell(0, 5, "Phase 7 — Report Generation",
                  new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        # Title + subtitle
        self.set_xy(18, 90)
        self.set_text_color(*THEME["primary"])
        self.set_font(FONT_FAMILY, "B", 26)
        self.multi_cell(0, 11, self.cover_title)
        self.ln(4)
        self.set_font(FONT_FAMILY, "", 13)
        self.set_text_color(*THEME["muted"])
        self.multi_cell(0, 7, subtitle)

        # Meta key/value list
        self.set_y(170)
        self.set_draw_color(*THEME["rule"])
        self.set_line_width(0.3)
        self.line(18, 168, self.w - 18, 168)
        self.set_text_color(*THEME["text"])
        for k, v in meta.items():
            self.set_x(18)
            self.set_font(FONT_FAMILY, "B", 10)
            self.set_text_color(*THEME["primary"])
            self.cell(45, 7, k)
            self.set_font(FONT_FAMILY, "", 10)
            self.set_text_color(*THEME["text"])
            self.cell(0, 7, str(v), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        # Footer block
        self.set_y(-30)
        self.set_draw_color(*THEME["accent"])
        self.set_line_width(0.6)
        self.line(18, self.h - 28, self.w - 18, self.h - 28)
        self.set_font(FONT_FAMILY, "", 9)
        self.set_text_color(*THEME["muted"])
        self.set_x(18)
        self.cell(0, 6, "Confidential — internal analysis artifact",
                  new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_x(18)
        self.cell(0, 6,
                  f"Generated {datetime.now():%Y-%m-%d %H:%M} | run {self.run_hash}")

        self.in_cover = False
        self.set_auto_page_break(auto=True, margin=20)

    # -- TOC ----------------------------------------------------------------
    def render_toc(self, headings: list[tuple[int, str, int]]):
        self.add_page()
        self.set_xy(self.l_margin, self.t_margin)
        self.set_font(FONT_FAMILY, "B", 20)
        self.set_text_color(*THEME["primary"])
        self.cell(0, 10, "Contents",
                  new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_draw_color(*THEME["accent"])
        self.set_line_width(0.5)
        self.line(18, self.get_y() + 1, 50, self.get_y() + 1)
        self.ln(8)

        self.set_text_color(*THEME["text"])
        for level, title, page in headings:
            indent = (level - 2) * 8
            self.set_x(18 + indent)
            if level == 2:
                self.set_font(FONT_FAMILY, "B", 11)
            else:
                self.set_font(FONT_FAMILY, "", 10)
                self.set_text_color(*THEME["muted"])

            avail = self.w - 18 - (18 + indent) - 12
            title_w = self.get_string_width(title)
            self.cell(title_w + 2, 8, title)
            dots_w = avail - title_w - 2
            if dots_w > 0:
                dot_w = self.get_string_width(".")
                dots = "." * max(3, int(dots_w / dot_w)) if dot_w else "..."
                self.set_text_color(*THEME["rule"])
                self.cell(dots_w, 8, dots)
            self.set_text_color(*THEME["primary"]) if level == 2 \
                else self.set_text_color(*THEME["muted"])
            self.cell(10, 8, str(page), align="R",
                      new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            self.set_text_color(*THEME["text"])
            if level == 2:
                self.ln(1)


# ---------------------------------------------------------------------------
# Markdown parsing
# ---------------------------------------------------------------------------

_IMG_LINE_RE   = re.compile(r"^\s*!\[([^\]]*)\]\(([^)]+)\)\s*$")
_TABLE_DIV_RE  = re.compile(r"^\s*\|[\s\-:|]+\|\s*$")
_OL_ITEM_RE    = re.compile(r"^\s*\d+\.\s")


def parse_markdown(md_text: str) -> list[tuple]:
    """Tokenize markdown into typed blocks. Each block is a tuple whose first
    element is the kind: h1/h2/h3/p/list/table/image/code/hr."""
    lines = md_text.splitlines()
    blocks: list[tuple] = []
    i = 0
    while i < len(lines):
        ln = lines[i].rstrip()

        if not ln.strip():
            i += 1
            continue

        # Fenced code block (```lang ... ```). Captured verbatim — line breaks
        # and indentation preserved — so e.g. a Mermaid ERD renders as a clean
        # monospace listing instead of being flowed into a run-on paragraph.
        if ln.lstrip().startswith("```"):
            lang = ln.lstrip()[3:].strip()
            code_lines: list[str] = []
            i += 1
            while i < len(lines) and not lines[i].lstrip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1  # consume the closing fence (if present)
            blocks.append(("code", lang, "\n".join(code_lines)))
            continue

        # Headings
        if ln.startswith("# "):
            blocks.append(("h1", ln[2:].strip())); i += 1; continue
        if ln.startswith("## "):
            blocks.append(("h2", ln[3:].strip())); i += 1; continue
        if ln.startswith("### "):
            blocks.append(("h3", ln[4:].strip())); i += 1; continue
        if ln.strip() == "---":
            blocks.append(("hr",)); i += 1; continue

        # Standalone image
        m_img = _IMG_LINE_RE.match(ln)
        if m_img:
            blocks.append(("image", m_img.group(1).strip(), m_img.group(2).strip()))
            i += 1
            continue

        # Pipe table: header row immediately followed by a divider row
        if (ln.lstrip().startswith("|") and i + 1 < len(lines)
                and _TABLE_DIV_RE.match(lines[i + 1])):
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                rows.append(cells)
                i += 1
            header = rows[0]
            body = [r for r in rows[2:] if r]
            blocks.append(("table", header, body))
            continue

        # Unordered / ordered list
        if ln.lstrip().startswith(("- ", "* ")) or _OL_ITEM_RE.match(ln):
            items = []
            while i < len(lines):
                l2 = lines[i]
                if l2.lstrip().startswith(("- ", "* ")):
                    items.append(("ul", l2.lstrip()[2:].rstrip())); i += 1
                elif _OL_ITEM_RE.match(l2):
                    items.append(("ol", _OL_ITEM_RE.sub("", l2).rstrip())); i += 1
                elif not l2.strip() or l2.startswith("#") or l2.startswith("|"):
                    break
                else:
                    break
            blocks.append(("list", items))
            continue

        # Paragraph — accumulate continuation lines until a block boundary
        para = [ln]
        i += 1
        while i < len(lines):
            l2 = lines[i].rstrip()
            if (not l2.strip()
                    or l2.startswith(("#", "|", "- ", "* ", "---", "![", "```"))
                    or _OL_ITEM_RE.match(l2)):
                break
            para.append(l2)
            i += 1

        # An image embedded at the end (or middle) of a paragraph still needs
        # to render as a real image, not as literal `![alt](path)` text. Split.
        text = " ".join(para)
        parts = re.split(r"(!\[[^\]]*\]\([^)]+\))", text)
        for part in parts:
            chunk = part.strip()
            if not chunk:
                continue
            m_inline = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", chunk)
            if m_inline:
                blocks.append(
                    ("image", m_inline.group(1).strip(), m_inline.group(2).strip())
                )
            else:
                blocks.append(("p", chunk))

    return blocks


# ---------------------------------------------------------------------------
# Inline formatting helpers
# ---------------------------------------------------------------------------

def strip_inline(text: str) -> str:
    """Remove markdown emphasis markers so they don't appear as literal text."""
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)             # **bold**
    text = re.sub(r"\*([^*]+)\*", r"\1", text)                 # *italic*
    text = re.sub(r"(?<!\w)_([^_\n]+)_(?!\w)", r"\1", text)    # _italic_
    text = re.sub(r"`([^`]+)`", r"\1", text)                   # `code`
    text = re.sub(r"\s*[\*_]+\s*$", "", text)                  # trailing strays
    text = re.sub(r"^\s*[\*_]+\s*", "", text)                  # leading strays
    return text


def _count_wrap_lines(pdf: FPDF, text: str, w: float) -> int:
    """Estimate how many lines `text` will wrap to inside width `w`.

    Mirrors fpdf2's `multi_cell` wrapping, including the part that bites in
    tables: a single token wider than the column (long IDs, big numbers, URLs)
    is hard-broken at the character level, not left to bleed sideways. The
    plain space-split version undercounted those, so the row rectangle came
    out too short and the text spilled into the next row / off the page.
    Rounding is deliberately conservative — overestimating height only costs a
    little whitespace, underestimating causes the overflow we're fixing."""
    if not text:
        return 1
    # fpdf2 wraps inside `w` MINUS its internal cell margin on each side
    # (`pdf.c_margin`, ~1 mm by default). The old `w - 0.5` allowed ~1.5 mm
    # more width than fpdf2 actually uses, so long rows were under-measured
    # and still spilled. Subtract the real margin instead.
    avail = max(1.0, w - 2 * pdf.c_margin)
    space_w = pdf.get_string_width(" ")
    lines = 0
    for paragraph in text.split("\n"):
        words = paragraph.split()
        if not words:
            lines += 1
            continue
        line_w = 0.0
        line_started = False
        for word in words:
            ww = pdf.get_string_width(word)
            if ww > avail:
                # Token can't fit on any line — fpdf2 splits it per character.
                if line_started:
                    lines += 1
                    line_w = 0.0
                    line_started = False
                lines += max(1, math.ceil(ww / avail))
                continue
            need = ww if not line_started else space_w + ww
            if line_started and line_w + need > avail:
                lines += 1
                line_w = ww
            else:
                line_w += need
            line_started = True
        if line_started:
            lines += 1
    return max(1, lines)


def _wrapped_line_count(pdf: FPDF, text: str, w: float) -> int:
    """EXACT number of lines fpdf2 will wrap `text` to inside a multi_cell of
    width `w` — measured with fpdf2's own splitter (`dry_run`), so the height
    a table row reserves is the height that actually renders. No estimate,
    therefore no estimate-vs-render drift and no residual overflow.

    The caller must have the intended font set; wrapping is font-dependent.
    `dry_run=True` neither draws nor advances the page/cursor."""
    text = (text or "").strip()
    if not text:
        return 1
    try:
        lines = pdf.multi_cell(
            w, 5, text, dry_run=True, output=MethodReturnValue.LINES
        )
        # output=LINES always yields a sequence of wrapped line strings.
        return max(1, len(cast(list, lines)))
    except Exception:
        # Defensive: fall back to the heuristic if fpdf2 ever rejects input.
        return _count_wrap_lines(pdf, text, w)


def _looks_numeric(s: str) -> bool:
    s = s.replace(",", "").replace("**", "").strip()
    if not s:
        return False
    if s.endswith("%"):
        s = s[:-1]
    try:
        float(s)
        return True
    except ValueError:
        return False


_FIGURE_CAPTION_RE = re.compile(
    r"^(figure|fig\.?|chart|plot)\s+\d+[\.\:]?\s+\S", re.IGNORECASE
)


def _is_figure_caption(text: str) -> bool:
    return bool(_FIGURE_CAPTION_RE.match(strip_inline(text).strip()))


def _estimate_paragraph_height(pdf: FPDF, text: str) -> float:
    page_w = pdf.w - pdf.l_margin - pdf.r_margin
    pdf.set_font(FONT_FAMILY, "", 11)
    n = _count_wrap_lines(pdf, strip_inline(text), page_w)
    return n * 5.8 + 2.5


_CODE_FONT_SIZE = 8.5
_CODE_LINE_H = 4.6
_CODE_PAD = 2.0


def _estimate_code_height(pdf: FPDF, code: str) -> float:
    page_w = pdf.w - pdf.l_margin - pdf.r_margin
    inner_w = page_w - 2 * _CODE_PAD - 1.2
    pdf.set_font(MONO_FAMILY, "", _CODE_FONT_SIZE)
    lines = code.split("\n") or [""]
    total = sum(max(1, _count_wrap_lines(pdf, ln if ln.strip() else " ", inner_w))
                for ln in lines)
    return total * _CODE_LINE_H + 2 * _CODE_PAD + 3


def _estimate_list_height(pdf: FPDF, items) -> float:
    page_w = pdf.w - pdf.l_margin - pdf.r_margin
    text_w = page_w - 10
    line_h = 5.5
    pdf.set_font(FONT_FAMILY, "", 11)
    total = 0.0
    for _kind, txt in items:
        n = _count_wrap_lines(pdf, strip_inline(txt), text_w)
        total += max(line_h, n * line_h) + 0.5
    return total + 1


def _estimate_table_height(pdf: FPDF, header, body) -> float:
    page_w = pdf.w - pdf.l_margin - pdf.r_margin
    n = len(header)
    if n <= 2:
        widths = [page_w * 0.42, page_w * 0.58]
    else:
        first = page_w * 0.30
        rest = (page_w - first) / (n - 1)
        widths = [first] + [rest] * (n - 1)
    line_h = 5.0
    pad_y = 1.2
    pdf.set_font(FONT_FAMILY, "B", 9.5)
    head_clean = [strip_inline(h) for h in header]
    head_lines = max(
        _wrapped_line_count(pdf, t, widths[i] - 3.0)
        for i, t in enumerate(head_clean)
    )
    total = head_lines * line_h + 2 * pad_y
    pdf.set_font(FONT_FAMILY, "", 9.5)
    for row in body:
        cells = [strip_inline(c) for c in row[:n]]
        while len(cells) < n:
            cells.append("")
        max_lines = max(
            _wrapped_line_count(pdf, t, widths[i] - 3.0)
            for i, t in enumerate(cells)
        )
        total += max_lines * line_h + 2 * pad_y
    return total + 4


def _keep_together_if_small_overflow(pdf: FPDF, full_h: float,
                                     threshold: float = 0.30) -> None:
    """If the block would overflow the current page by less than `threshold`
    of its own height, page-break first so the whole block sits on a fresh
    page. Skipped when the block is too tall to fit on a single page anyway."""
    bottom = pdf.h - 25
    remaining = bottom - pdf.get_y()
    if full_h <= remaining:
        return
    page_usable = pdf.h - pdf.t_margin - 25
    if full_h > page_usable * 0.95:
        return  # too tall — let the natural page break handle it
    overflow = full_h - remaining
    if overflow / full_h < threshold:
        pdf.add_page()


# ---------------------------------------------------------------------------
# Block renderers
# ---------------------------------------------------------------------------

def render_h2(pdf: FPDF, text: str):
    """Renders the H2 banner. The caller is responsible for the page break;
    keeping the break out of here means TOC page-number capture stays accurate."""
    page_w = pdf.w - pdf.l_margin - pdf.r_margin
    y0 = pdf.get_y()
    pdf.set_fill_color(*THEME["accent"])
    pdf.rect(pdf.l_margin, y0, 2.5, 11, style="F")
    pdf.set_xy(pdf.l_margin + 6, y0)
    pdf.set_font(FONT_FAMILY, "B", 18)
    pdf.set_text_color(*THEME["primary"])
    pdf.multi_cell(page_w - 6, 9.5, strip_inline(text), align="L")
    pdf.ln(2)
    pdf.set_draw_color(*THEME["rule"])
    pdf.set_line_width(0.2)
    y_rule = pdf.get_y()
    pdf.line(pdf.l_margin, y_rule, pdf.w - pdf.r_margin, y_rule)
    pdf.ln(5)
    pdf.set_text_color(*THEME["text"])


def render_h3(pdf: FPDF, text: str):
    page_w = pdf.w - pdf.l_margin - pdf.r_margin
    if pdf.get_y() > pdf.t_margin + 4:
        pdf.ln(3)
    pdf.set_font(FONT_FAMILY, "B", 12.5)
    pdf.set_text_color(*THEME["primary"])
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(page_w, 6.5, strip_inline(text), align="L")
    pdf.ln(2)
    pdf.set_text_color(*THEME["text"])


def render_paragraph(pdf: FPDF, text: str):
    pdf.set_font(FONT_FAMILY, "", 11)
    pdf.set_text_color(*THEME["text"])
    page_w = pdf.w - pdf.l_margin - pdf.r_margin
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(page_w, 5.8, strip_inline(text), align="L")
    pdf.ln(2.5)


def render_list(pdf: FPDF, items):
    """Bullet/numbered list with hanging indent. Won't orphan a bullet on a
    different page from its text."""
    pdf.set_font(FONT_FAMILY, "", 11)
    pdf.set_text_color(*THEME["text"])
    line_h = 5.5
    page_w = pdf.w - pdf.l_margin - pdf.r_margin
    bullet_indent = 2
    text_indent = 8
    text_w = page_w - text_indent - bullet_indent

    for idx, (kind, txt) in enumerate(items, start=1):
        bullet = f"{idx}." if kind == "ol" else "•"
        clean = strip_inline(txt)
        pdf.set_font(FONT_FAMILY, "", 11)
        n_lines = _count_wrap_lines(pdf, clean, text_w)
        item_h = max(line_h, n_lines * line_h)
        if pdf.get_y() + item_h > pdf.h - 25:
            pdf.add_page()

        y0 = pdf.get_y()
        pdf.set_xy(pdf.l_margin + bullet_indent, y0)
        pdf.set_font(FONT_FAMILY, "B", 11)
        pdf.set_text_color(*THEME["accent"])
        pdf.cell(6, line_h, bullet)
        pdf.set_font(FONT_FAMILY, "", 11)
        pdf.set_text_color(*THEME["text"])
        pdf.set_xy(pdf.l_margin + bullet_indent + text_indent, y0)
        pdf.multi_cell(text_w, line_h, clean, align="L")
        pdf.ln(0.5)
    pdf.ln(1)


def render_code_block(pdf: FPDF, lang: str, code: str):
    """Monospace code listing on a tinted panel with a left accent bar, line
    breaks and indentation preserved. Renders per-line so a block longer than
    one page paginates cleanly. Used for fenced ``` blocks (e.g. the Mermaid
    ERD source), which must NOT be flowed as a paragraph."""
    page_w = pdf.w - pdf.l_margin - pdf.r_margin
    bar_w = 1.2
    inner_w = page_w - 2 * _CODE_PAD - bar_w
    lines = code.split("\n") or [""]
    pdf.ln(1)
    for raw in lines:
        pdf.set_font(MONO_FAMILY, "", _CODE_FONT_SIZE)
        n = max(1, _count_wrap_lines(pdf, raw if raw.strip() else " ", inner_w))
        seg_h = n * _CODE_LINE_H + (1.0 if n == 1 else 0)
        if pdf.get_y() + seg_h > pdf.h - 25:
            pdf.add_page()
            pdf.set_font(MONO_FAMILY, "", _CODE_FONT_SIZE)
        y0 = pdf.get_y()
        pdf.set_fill_color(245, 246, 248)
        pdf.rect(pdf.l_margin, y0, page_w, seg_h, style="F")
        pdf.set_fill_color(*THEME["accent"])
        pdf.rect(pdf.l_margin, y0, bar_w, seg_h, style="F")
        pdf.set_text_color(*THEME["text"])
        pdf.set_xy(pdf.l_margin + bar_w + _CODE_PAD, y0 + 0.5)
        pdf.multi_cell(inner_w, _CODE_LINE_H, raw if raw.strip() else " ", align="L")
        pdf.set_y(y0 + seg_h)
    pdf.ln(2.5)


def _table_geometry(pdf: FPDF, header, body) -> tuple[list[float], float, float]:
    """Column widths, header-band height, and the *start-cramped preview*
    height (header + first up to 3 body rows) for a table — all measured with
    fpdf2's own line splitter.

    This is the single source of truth shared by two decisions that MUST
    agree, or a heading gets orphaned:

      1. `render_table`'s "don't start the table cramped" check, and
      2. the H3 keep-heading-with-its-table check in `_build_body`.

    When those used different numbers, the H3 check thought a table needed
    only a couple of cm and rendered the heading at the bottom of the page,
    then `render_table` measured the real preview, found it too cramped, and
    jumped the table to the next page — stranding the heading alone. Sharing
    one measurement makes the heading and table page-break as a unit.

    Geometry constants here MUST match the ones in `render_table`."""
    page_w = pdf.w - pdf.l_margin - pdf.r_margin
    n = len(header)
    if n <= 2:
        widths = [page_w * 0.42, page_w * 0.58]
    else:
        first = page_w * 0.30
        rest = (page_w - first) / (n - 1)
        widths = [first] + [rest] * (n - 1)
    line_h, pad_x, pad_y = 5.0, 1.5, 1.2

    pdf.set_font(FONT_FAMILY, "B", 9.5)
    head_clean = [strip_inline(h) for h in header]
    head_lines = max(
        _wrapped_line_count(pdf, t, widths[i] - 2 * pad_x)
        for i, t in enumerate(head_clean)
    )
    head_h = head_lines * line_h + 2 * pad_y

    pdf.set_font(FONT_FAMILY, "", 9.5)  # body font drives row wrapping
    preview_h = head_h
    for row in body[:3]:
        cells = [strip_inline(c) for c in row[:n]]
        while len(cells) < n:
            cells.append("")
        max_lines = max(
            _wrapped_line_count(pdf, t, widths[i] - 2 * pad_x)
            for i, t in enumerate(cells)
        )
        preview_h += max_lines * line_h + 2 * pad_y
    return widths, head_h, preview_h


def render_table(pdf: FPDF, header, body):
    """Table with dynamic row heights, visible column/row dividers, and
    self-managed pagination.

    - Every column boundary gets a vertical rule and every row a full border,
      so columns read as distinct cells instead of free-floating text.
    - Cells wrap (and hard-break over-long tokens) inside their column; the
      row height is measured with fpdf2's OWN line splitter, so the space
      reserved is exactly what renders — no estimate drift, no overflow.
    - When a table spans pages the header row is redrawn at the top of each
      continuation page, so the column titles travel with the data.
    - fpdf2's own auto page-break is disabled for the duration: a break in the
      middle of a `multi_cell` would desync the background fills and the grid
      lines (text on page N, rectangle on page N+1). We break only at row
      boundaries instead.
    - A table won't *start* crammed against the bottom of a page: if the
      header plus the first few rows can't fit in the space left, and they
      would fit on a fresh page, the whole table moves to the next page."""
    n = len(header)
    # widths / head_h / preview_h come from the shared helper so the
    # start-cramped check below matches the H3 keep-with-table decision.
    widths, head_h, preview_h = _table_geometry(pdf, header, body)
    table_w = sum(widths)

    line_h = 5.0   # MUST match _table_geometry
    pad_x = 1.5    # MUST match _table_geometry
    pad_y = 1.2    # MUST match _table_geometry
    bottom = pdf.h - 25
    fresh_usable = pdf.h - pdf.t_margin - 25

    def _measure(raw_cells) -> tuple[float, list[str]]:
        cells = [strip_inline(c) for c in raw_cells[:n]]
        while len(cells) < n:
            cells.append("")
        pdf.set_font(FONT_FAMILY, "", 9.5)  # body font drives wrapping
        max_lines = max(
            _wrapped_line_count(pdf, t, widths[i] - 2 * pad_x)
            for i, t in enumerate(cells)
        )
        return max_lines * line_h + 2 * pad_y, cells

    def _grid(x0: float, y0: float, h: float, *, is_header: bool):
        """Vertical column dividers + a full border for one row band."""
        pdf.set_line_width(0.2)
        # White on the navy header, mid-grey on the body — both clearly visible.
        pdf.set_draw_color(*((255, 255, 255) if is_header
                             else THEME["table_grid"]))
        for k in range(1, n):
            x = x0 + sum(widths[:k])
            pdf.line(x, y0, x, y0 + h)
        pdf.rect(x0, y0, table_w, h, style="D")

    # header_clean for _draw_header; head_h already measured by _table_geometry.
    header_clean = [strip_inline(h) for h in header]

    def _draw_header():
        """Draw the header band at the current Y. Called at the top of the
        table and again after every page break, so a table that spans pages
        always carries its column titles."""
        pdf.set_font(FONT_FAMILY, "B", 9.5)
        hx = pdf.l_margin
        hy = pdf.get_y()
        pdf.set_fill_color(*THEME["table_hdr"])
        pdf.rect(hx, hy, table_w, head_h, style="F")
        pdf.set_text_color(255, 255, 255)
        for i, t in enumerate(header_clean):
            cx = hx + sum(widths[:i])
            pdf.set_xy(cx + pad_x, hy + pad_y)
            pdf.multi_cell(widths[i] - 2 * pad_x, line_h, t, align="L")
        _grid(hx, hy, head_h, is_header=True)
        # Accent rule under the header so the band reads as a header.
        pdf.set_draw_color(*THEME["accent"])
        pdf.set_line_width(0.5)
        pdf.line(hx, hy + head_h, hx + table_w, hy + head_h)
        pdf.set_xy(hx, hy + head_h)

    # ---- don't start the table cramped at the bottom of a page ----
    # preview_h (header + first up to 3 rows) was measured by _table_geometry,
    # the SAME value the H3 keep-with-table check uses — so when this moves
    # the table to a fresh page, the heading has already moved with it.
    at_page_top = pdf.get_y() <= pdf.t_margin + 2
    if (not at_page_top
            and pdf.get_y() + preview_h > bottom
            and preview_h <= fresh_usable):
        pdf.add_page()

    # Take over pagination so fpdf2 never breaks inside a cell.
    prev_auto = pdf.auto_page_break
    pdf.set_auto_page_break(False)

    # ---- header row (repeats on every continuation page) ----
    _draw_header()

    # ---- body rows ----
    pdf.set_text_color(*THEME["text"])
    for ridx, row in enumerate(body):
        row_h, cells = _measure(row)
        if pdf.get_y() + row_h > bottom and pdf.get_y() > pdf.t_margin + 2:
            pdf.add_page()
            _draw_header()  # carry the column titles onto the new page
        rx = pdf.l_margin
        ry = pdf.get_y()
        if ridx % 2 == 0:
            pdf.set_fill_color(*THEME["table_row"])
            pdf.rect(rx, ry, table_w, row_h, style="F")
        pdf.set_font(FONT_FAMILY, "", 9.5)
        pdf.set_text_color(*THEME["text"])
        for i, t in enumerate(cells):
            cx = rx + sum(widths[:i])
            align = "R" if i > 0 and _looks_numeric(t) else "L"
            pdf.set_xy(cx + pad_x, ry + pad_y)
            pdf.multi_cell(widths[i] - 2 * pad_x, line_h, t, align=align)
        _grid(rx, ry, row_h, is_header=False)
        pdf.set_xy(rx, ry + row_h)

    pdf.set_auto_page_break(prev_auto, margin=20)
    pdf.set_text_color(*THEME["text"])
    pdf.ln(4)


def render_image_block(pdf: FPDF, path: str, caption: str = ""):
    """Embed an image, capping its size so portrait charts don't overflow."""
    if not Path(path).exists():
        raise FileNotFoundError(f"Chart not found: {path}")
    page_w = pdf.w - pdf.l_margin - pdf.r_margin
    page_h = pdf.h - pdf.t_margin - 25
    max_w = page_w * 0.78
    max_h = page_h * 0.55

    from PIL import Image
    with Image.open(path) as im:
        ratio = im.size[1] / im.size[0]
    img_w = max_w
    img_h = img_w * ratio
    if img_h > max_h:
        img_h = max_h
        img_w = img_h / ratio

    if pdf.get_y() + img_h + 14 > pdf.h - 25:
        pdf.add_page()
    x = pdf.l_margin + (page_w - img_w) / 2
    pdf.image(path, x=x, y=pdf.get_y(), w=img_w, h=img_h)
    pdf.set_y(pdf.get_y() + img_h + 2)

    if caption:
        pdf.set_font(FONT_FAMILY, "I", 9)
        pdf.set_text_color(*THEME["muted"])
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(page_w, 5, caption, align="C")
        pdf.set_text_color(*THEME["text"])
    pdf.ln(4)


# ---------------------------------------------------------------------------
# Main render
# ---------------------------------------------------------------------------

# Metadata key/value pattern: matches `**Key:** Value`, `_Key: Value_`, `Key: Value`.
_META_KEY_RE = re.compile(
    r"^\s*(?:\*\*|_)?([A-Za-z][A-Za-z0-9 _/-]{1,30}):(?:\*\*|_)?\s+(.+?)\s*_?\s*$"
)
# Paragraphs whose first word matches one of these are treated as metadata
# (and hidden from the body — they belong on the cover, not in the prose).
_META_DROP_PREFIXES = (
    "Date", "Generated", "Dataset", "Pipeline", "Quality",
    "Rows", "Columns", "Memory",
)


def _extract_cover_meta(md_text: str) -> dict:
    """Collect `Key: Value` pairs from the area before the first H2."""
    meta: dict[str, str] = {}
    for raw_line in md_text.splitlines():
        line = raw_line.strip()
        if line.startswith("## "):
            break
        if not line or line.startswith("#"):
            continue
        m = _META_KEY_RE.match(line)
        if m:
            key = m.group(1).strip()
            val = strip_inline(m.group(2)).strip()
            if key and val:
                meta.setdefault(key, val)
    return meta


def _choose_subtitle(blocks: list[tuple]) -> str:
    """Pick the first non-metadata paragraph's first sentence as the subtitle."""
    for b in blocks:
        if b[0] != "p":
            continue
        cleaned = strip_inline(b[1]).strip()
        if not cleaned:
            continue
        if cleaned.startswith(_META_DROP_PREFIXES) or _META_KEY_RE.match(cleaned):
            continue
        first_sentence = re.split(r"(?<=[.!?])\s+", cleaned, maxsplit=1)[0]
        return first_sentence[:220]
    return ""


def _peek_anchor_height(pdf: FPDF, blk, md_dir: Path, charts_dir: Path) -> float:
    """Estimate the minimum height of `blk`'s first chunk. Used to decide
    whether an H3 should page-break before rendering so its content stays
    on the same page."""
    kind = blk[0]
    page_w = pdf.w - pdf.l_margin - pdf.r_margin
    if kind == "image":
        try:
            from PIL import Image as _Img
            rel = blk[2]
            cand = (md_dir / rel).resolve()
            if not cand.exists():
                cand = (charts_dir / Path(rel).name).resolve()
            with _Img.open(str(cand)) as im:
                ratio = im.size[1] / im.size[0]
            page_h = pdf.h - pdf.t_margin - 25
            img_w = page_w * 0.78
            img_h = img_w * ratio
            if img_h > page_h * 0.55:
                img_h = page_h * 0.55
            return img_h + 8
        except Exception:
            return 70
    if kind == "table":
        # Use the table's OWN start-cramped preview (header + first 3 wrapped
        # rows). Must match render_table's check exactly, or the heading lands
        # on one page and the table jumps to the next.
        _, _, preview_h = _table_geometry(pdf, blk[1], blk[2])
        return preview_h
    if kind == "p":
        return 18  # ~3 lines
    if kind == "list":
        return 16  # ~2 items
    if kind == "code":
        return min(_estimate_code_height(pdf, blk[2]), (pdf.h - pdf.t_margin - 25) * 0.5)
    if kind in ("h2", "h3"):
        return 14
    return 10


def _estimate_block_full_height(pdf: FPDF, blk, md_dir: Path,
                                charts_dir: Path) -> float:
    """Estimate the FULL rendered height of a block. Used by the subsection
    keep-together check so an H3 stays on the same page as everything that
    belongs to it — table, prose, AND chart."""
    kind = blk[0]
    if kind == "p":
        return _estimate_paragraph_height(pdf, blk[1])
    if kind == "table":
        return _estimate_table_height(pdf, blk[1], blk[2])
    if kind == "list":
        return _estimate_list_height(pdf, blk[1])
    if kind == "image":
        try:
            from PIL import Image as _Img
            rel = blk[2]
            cand = (md_dir / rel).resolve()
            if not cand.exists():
                cand = (charts_dir / Path(rel).name).resolve()
            with _Img.open(str(cand)) as im:
                ratio = im.size[1] / im.size[0]
            page_w = pdf.w - pdf.l_margin - pdf.r_margin
            page_h = pdf.h - pdf.t_margin - 25
            img_w = page_w * 0.78
            img_h = img_w * ratio
            if img_h > page_h * 0.55:
                img_h = page_h * 0.55
            return img_h + 14  # image + caption + spacing
        except Exception:
            return 80
    if kind == "code":
        return _estimate_code_height(pdf, blk[2])
    if kind == "hr":
        return 5
    return 10


def render(md_path: Path, pdf_path: Path, charts_dir: Path) -> dict:
    md_text = md_path.read_text(encoding="utf-8")
    blocks = parse_markdown(md_text)

    # Mermaid source is kept in the .md (it renders as a diagram in
    # Mermaid-aware viewers and is the portable source of truth), but fpdf2
    # has no Mermaid engine, so in the PDF it would only ever be raw source
    # sitting next to the rendered ERD PNG. Drop it from the PDF specifically;
    # other fenced code blocks still render as monospace panels.
    blocks = [b for b in blocks
              if not (b[0] == "code" and b[1].strip().lower() == "mermaid")]

    # Title from first H1.
    title = "Report"
    for b in blocks:
        if b[0] == "h1":
            title = b[1]
            break

    meta = _extract_cover_meta(md_text)
    subtitle = _choose_subtitle(blocks) or "Pipeline analysis output."
    run_hash = datetime.now().strftime("%Y%m%d-%H%M")

    chart_count = 0

    def _build_body(target_pdf: ReportPDF, *, collect_toc: bool) -> list[tuple[int, str, int]]:
        nonlocal chart_count
        toc_capture: list[tuple[int, str, int]] = []
        target_pdf.add_page()
        skipped_first_h1 = False
        seen_real_content = False

        i = 0
        while i < len(blocks):
            b = blocks[i]
            kind = b[0]

            # Drop the document H1 (it's already the cover title).
            if kind == "h1":
                if not skipped_first_h1:
                    skipped_first_h1 = True
                    i += 1
                    continue

            # Suppress leading metadata so it doesn't print at the top of the body.
            if kind == "p" and not seen_real_content:
                cleaned = strip_inline(b[1]).strip()
                if cleaned.startswith(_META_DROP_PREFIXES) or _META_KEY_RE.match(cleaned):
                    i += 1
                    continue
                seen_real_content = True
            elif kind == "hr" and not seen_real_content:
                i += 1
                continue
            elif kind == "hr":
                # The H2 page break already provides separation — skip a
                # decorative HR that sits right before an H2.
                next_kind = blocks[i + 1][0] if i + 1 < len(blocks) else None
                if next_kind == "h2":
                    i += 1
                    continue
            elif kind in ("h2", "h3", "table", "list", "image"):
                seen_real_content = True

            # Figure caption fold: "Figure N. ..." paragraph followed by an
            # image becomes a single figure with the caption rendered centered
            # under the image.
            if (kind == "p"
                    and i + 1 < len(blocks)
                    and blocks[i + 1][0] == "image"
                    and _is_figure_caption(b[1])):
                rel = blocks[i + 1][2]
                cand = (md_path.parent / rel).resolve()
                if not cand.exists():
                    cand = (charts_dir / Path(rel).name).resolve()
                if not cand.exists():
                    raise FileNotFoundError(
                        f"Chart referenced but not found: {rel} (looked in {cand})"
                    )
                caption = strip_inline(b[1]).strip()
                render_image_block(target_pdf, str(cand), caption)
                if not collect_toc:
                    chart_count += 1
                seen_real_content = True
                i += 2
                continue

            # ---- dispatch ----
            if kind == "h2":
                # Page break BEFORE TOC capture so the recorded page matches
                # where the heading actually renders.
                if target_pdf.get_y() > target_pdf.t_margin + 2:
                    target_pdf.add_page()
                if collect_toc:
                    toc_capture.append((2, b[1], target_pdf.page_no()))
                render_h2(target_pdf, b[1])

            elif kind == "h3":
                heading_h = 14
                page_usable_h = target_pdf.h - target_pdf.t_margin - 25

                # Estimate the FULL subsection — heading + every block until
                # the next H2/H3. If the whole subsection (including any
                # related chart) fits on a single fresh page but won't fit on
                # the current page, page-break so heading + content + chart
                # stay together.
                section_h = heading_h
                j = i + 1
                while j < len(blocks):
                    if blocks[j][0] in ("h2", "h3"):
                        break
                    section_h += _estimate_block_full_height(
                        target_pdf, blocks[j], md_path.parent, charts_dir
                    )
                    j += 1

                if (section_h <= page_usable_h * 0.95
                        and target_pdf.get_y() + section_h
                            > target_pdf.h - 25):
                    target_pdf.add_page()
                else:
                    # Subsection is too tall to keep whole. Fall back to the
                    # narrower keep-with-next: heading + first chunk only.
                    anchor_h = (
                        _peek_anchor_height(target_pdf, blocks[i + 1],
                                            md_path.parent, charts_dir)
                        if i + 1 < len(blocks) else 0
                    )
                    needed = min(heading_h + anchor_h, page_usable_h)
                    if target_pdf.get_y() + needed > target_pdf.h - 25:
                        target_pdf.add_page()

                if collect_toc:
                    toc_capture.append((3, b[1], target_pdf.page_no()))
                render_h3(target_pdf, b[1])

            elif kind == "p":
                cleaned = strip_inline(b[1]).strip()
                # Label-for-list: a short paragraph ending in ":" is a label
                # for the list that follows. Keep them on the same page.
                is_label_for_list = (
                    i + 1 < len(blocks)
                    and blocks[i + 1][0] == "list"
                    and cleaned.endswith(":")
                    and "\n" not in cleaned
                    and len(cleaned) <= 80
                )
                if is_label_for_list:
                    combined_h = (
                        _estimate_paragraph_height(target_pdf, b[1])
                        + _estimate_list_height(target_pdf, blocks[i + 1][1])
                    )
                    page_usable = target_pdf.h - target_pdf.t_margin - 25
                    if (combined_h <= page_usable
                            and target_pdf.get_y() + combined_h
                                > target_pdf.h - 25):
                        target_pdf.add_page()
                else:
                    p_h = _estimate_paragraph_height(target_pdf, b[1])
                    _keep_together_if_small_overflow(target_pdf, p_h)
                render_paragraph(target_pdf, b[1])

            elif kind == "list":
                l_h = _estimate_list_height(target_pdf, b[1])
                _keep_together_if_small_overflow(target_pdf, l_h)
                render_list(target_pdf, b[1])

            elif kind == "table":
                t_h = _estimate_table_height(target_pdf, b[1], b[2])
                _keep_together_if_small_overflow(target_pdf, t_h)
                render_table(target_pdf, b[1], b[2])

            elif kind == "image":
                rel = b[2]
                cand = (md_path.parent / rel).resolve()
                if not cand.exists():
                    cand = (charts_dir / Path(rel).name).resolve()
                if not cand.exists():
                    raise FileNotFoundError(
                        f"Chart referenced but not found: {rel} (looked in {cand})"
                    )
                render_image_block(target_pdf, str(cand), "")
                if not collect_toc:
                    chart_count += 1

            elif kind == "code":
                c_h = _estimate_code_height(target_pdf, b[2])
                _keep_together_if_small_overflow(target_pdf, c_h)
                render_code_block(target_pdf, b[1], b[2])

            elif kind == "hr":
                target_pdf.set_draw_color(*THEME["rule"])
                target_pdf.set_line_width(0.3)
                y = target_pdf.get_y() + 1
                target_pdf.line(target_pdf.l_margin, y,
                                target_pdf.w - target_pdf.r_margin, y)
                target_pdf.ln(4)

            i += 1

        return toc_capture

    # Pass 1: scratch render to learn TOC page numbers.
    scratch = ReportPDF(cover_title=title, run_hash=run_hash)
    scratch.render_cover(subtitle, meta)
    scratch.add_page()  # placeholder TOC page
    toc = _build_body(scratch, collect_toc=True)
    toc_pages = 1 if len(toc) <= 32 else 2

    if toc_pages > 1:
        scratch2 = ReportPDF(cover_title=title, run_hash=run_hash)
        scratch2.render_cover(subtitle, meta)
        for _ in range(toc_pages):
            scratch2.add_page()
        toc = _build_body(scratch2, collect_toc=True)

    # Pass 2: real PDF.
    pdf = ReportPDF(cover_title=title, run_hash=run_hash)
    pdf.render_cover(subtitle, meta)
    pdf.render_toc(toc)
    _build_body(pdf, collect_toc=False)

    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(pdf_path))

    return {
        "pages":   pdf.page_no(),
        "charts":  chart_count,
        "size_mb": round(pdf_path.stat().st_size / 1024 / 1024, 2),
        "path":    str(pdf_path),
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str]) -> None:
    if len(argv) < 3:
        print("usage: render_pdf.py <source.md> <output.pdf> [<charts_dir>]")
        sys.exit(1)
    md_path = Path(argv[1])
    pdf_path = Path(argv[2])
    charts_dir = Path(argv[3]) if len(argv) > 3 else md_path.parent.parent / "charts"
    info = render(md_path, pdf_path, charts_dir)
    print(f"PDF:    {info['path']}")
    print(f"Pages:  {info['pages']}")
    print(f"Charts: {info['charts']}")
    print(f"Size:   {info['size_mb']} MB")


if __name__ == "__main__":
    main(sys.argv)
