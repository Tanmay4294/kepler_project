"""Generate downloadable PDF pre-submission review reports without storing them."""
from __future__ import annotations

import textwrap
from datetime import datetime
from typing import Any

import pymupdf


PAGE_W = 595.0  # A4 portrait (pt)
PAGE_H = 842.0
MARGIN_X = 40.0
CONTENT_W = PAGE_W - 2 * MARGIN_X
FOOTER_Y = PAGE_H - 28.0
TOP_CONTENT_Y = 48.0
MAX_Y = PAGE_H - 48.0

NAVY = (16 / 255, 42 / 255, 58 / 255)
TEAL = (13 / 255, 110 / 255, 110 / 255)
TEXT = (24 / 255, 47 / 255, 59 / 255)
MUTED = (86 / 255, 108 / 255, 120 / 255)
BORDER = (212 / 255, 224 / 255, 228 / 255)
PANEL_BG = (244 / 255, 248 / 255, 247 / 255)
WARN_BG = (254 / 255, 246 / 255, 232 / 255)
WARN_BORDER = (217 / 255, 155 / 255, 38 / 255)

STATUS_ORDER = (
    "needs_attention",
    "insufficient_information",
    "manual_review",
    "passed",
    "not_applicable",
)

STATUS_LABELS: dict[str, str] = {
    "needs_attention": "Needs attention",
    "insufficient_information": "Missing information",
    "manual_review": "Manual review",
    "passed": "Passed",
    "not_applicable": "Not applicable",
}

STATUS_COLORS: dict[str, tuple[float, float, float]] = {
    "needs_attention": (168 / 255, 38 / 255, 38 / 255),
    "insufficient_information": (153 / 255, 102 / 255, 0 / 255),
    "manual_review": (15 / 255, 92 / 255, 122 / 255),
    "passed": (18 / 255, 112 / 255, 67 / 255),
    "not_applicable": (96 / 255, 112 / 255, 120 / 255),
}

CATEGORY_LABELS: dict[str, str] = {
    "marksheet": "Class XII marksheet",
    "income_certificate": "Family income certificate",
    "category_certificate": "Category certificate",
    "disability_certificate": "Disability certificate",
}


def _safe_text(value: object) -> str:
    """Normalize text to printable characters supported by PDF base-14 fonts."""
    if value is None:
        return ""
    raw = str(value).replace("\r", " ").replace("\n", " ").replace("\t", " ")
    replacements = {
        "\u2013": "-",
        "\u2014": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "*",
        "\u20b9": "INR ",
    }
    for src, dst in replacements.items():
        raw = raw.replace(src, dst)
    return raw.encode("latin-1", "replace").decode("latin-1").strip()


def _wrap(text: str, width_chars: int) -> list[str]:
    cleaned = _safe_text(text)
    if not cleaned:
        return []
    return textwrap.wrap(cleaned, width=width_chars, break_long_words=True, break_on_hyphens=False) or [cleaned]


def _format_timestamp(iso_value: object) -> str:
    if isinstance(iso_value, str):
        try:
            dt = datetime.fromisoformat(iso_value.replace("Z", "+00:00"))
            return dt.strftime("%d %b %Y %H:%M UTC")
        except ValueError:
            pass
    return _safe_text(iso_value) or "Unknown"


def _evidence_references(finding: dict[str, Any]) -> list[str]:
    """Summarize non-sensitive evidence references (document category/page) only."""
    refs: list[str] = []
    seen: set[str] = set()
    for item in finding.get("evidence", []):
        if not isinstance(item, dict):
            continue
        kind = item.get("kind")
        candidate = None
        if kind == "confirmed_candidate":
            candidate = item.get("candidate")
        elif kind == "corrected_candidate":
            candidate = item.get("original_candidate")
        if isinstance(candidate, dict):
            page_num = candidate.get("page_number")
            field_label = _safe_text(item.get("label") or candidate.get("field_key") or "Document field")
            method = _safe_text(candidate.get("extraction_method"))
            label = f"{field_label}"
            if isinstance(page_num, int):
                label += f", page {page_num}"
            if method:
                label += f" ({method})"
            if kind == "corrected_candidate":
                label += " [attested correction]"
            if label not in seen:
                seen.add(label)
                refs.append(label)
        elif kind == "document_status":
            cat = CATEGORY_LABELS.get(str(item.get("category", "")), _safe_text(item.get("category")))
            status = _safe_text(item.get("status"))
            label = f"{cat or 'Document'} ({status or 'status checked'})"
            if label not in seen:
                seen.add(label)
                refs.append(label)
        elif kind == "official_deadline":
            local_date = _safe_text(item.get("local_date"))
            tz = _safe_text(item.get("timezone"))
            if local_date:
                label = f"Published date: {local_date}" + (f" ({tz})" if tz else "")
                if label not in seen:
                    seen.add(label)
                    refs.append(label)
        elif kind == "questionnaire":
            field_label = _safe_text(item.get("label") or item.get("field"))
            if field_label:
                label = f"Questionnaire: {field_label}"
                if label not in seen:
                    seen.add(label)
                    refs.append(label)
    return refs


def _source_references(finding: dict[str, Any], sources_by_id: dict[str, dict[str, Any]]) -> list[str]:
    refs: list[str] = []
    for source_id in finding.get("source_ids", []):
        source = sources_by_id.get(source_id)
        if not source:
            refs.append(_safe_text(source_id))
            continue
        title = _safe_text(source.get("title") or source_id)
        locator = _safe_text(source.get("locator"))
        ay_label = _safe_text(source.get("ay_label") or source.get("academic_year"))
        basis = _safe_text(source.get("applicability_basis")).replace("_", " ")
        parts = [title]
        if locator:
            parts.append(locator)
        if ay_label:
            parts.append(f"AY {ay_label}")
        if basis:
            parts.append(basis)
        refs.append(" | ".join(parts))
    return refs


class _PdfBuilder:
    def __init__(self) -> None:
        self.doc = pymupdf.open()
        self.page = self.doc.new_page(width=PAGE_W, height=PAGE_H)
        self.y = 0.0

    def new_page(self) -> None:
        self.page = self.doc.new_page(width=PAGE_W, height=PAGE_H)
        self.y = TOP_CONTENT_Y

    def ensure_space(self, needed_height: float) -> None:
        if self.y + needed_height > MAX_Y:
            self.new_page()

    def draw_header(self, report: dict[str, Any]) -> None:
        # Top navy banner
        self.page.draw_rect(pymupdf.Rect(0, 0, PAGE_W, 88), color=NAVY, fill=NAVY)
        self.page.draw_rect(pymupdf.Rect(0, 88, PAGE_W, 92), color=TEAL, fill=TEAL)
        self.page.insert_text(
            pymupdf.Point(MARGIN_X, 38),
            "FormGuard",
            fontsize=22,
            fontname="hebo",
            color=(1, 1, 1),
        )
        self.page.insert_text(
            pymupdf.Point(MARGIN_X, 58),
            "PM-USP CSSS Pre-Submission Review Report",
            fontsize=11,
            fontname="helv",
            color=(215 / 255, 235 / 255, 231 / 255),
        )
        verification_id = str(report.get("verification_id", ""))
        short_ref = verification_id[:8].upper() if verification_id else "LOCAL"
        self.page.insert_text(
            pymupdf.Point(PAGE_W - MARGIN_X - 150, 38),
            f"Report ref: FG-{short_ref}",
            fontsize=9.5,
            fontname="hebo",
            color=(1, 1, 1),
        )
        self.page.insert_text(
            pymupdf.Point(PAGE_W - MARGIN_X - 150, 56),
            f"Generated: {_format_timestamp(report.get('verified_at'))}",
            fontsize=8.5,
            fontname="helv",
            color=(215 / 255, 235 / 255, 231 / 255),
        )
        self.y = 108.0

        # Non-official disclaimer banner
        banner_rect = pymupdf.Rect(MARGIN_X, self.y, PAGE_W - MARGIN_X, self.y + 34)
        self.page.draw_rect(banner_rect, color=WARN_BORDER, fill=WARN_BG, width=0.8)
        self.page.insert_text(
            pymupdf.Point(MARGIN_X + 10, self.y + 14),
            "NOT AN OFFICIAL SCHOLARSHIP APPROVAL OR VERIFICATION.",
            fontsize=8.5,
            fontname="hebo",
            color=(122 / 255, 75 / 255, 0),
        )
        self.page.insert_text(
            pymupdf.Point(MARGIN_X + 10, self.y + 26),
            "This report summarizes local pre-submission checks only. The institute and state decide eligibility and payment.",
            fontsize=8,
            fontname="helv",
            color=TEXT,
        )
        self.y += 46.0

        # Metadata box
        rulepack = report.get("rulepack") or {}
        meta_rect = pymupdf.Rect(MARGIN_X, self.y, PAGE_W - MARGIN_X, self.y + 36)
        self.page.draw_rect(meta_rect, color=BORDER, fill=PANEL_BG, width=0.6)
        ay = _safe_text(rulepack.get("academic_year") or "2026-27")
        track = _safe_text(rulepack.get("application_track") or "fresh")
        rp_ver = _safe_text(rulepack.get("version") or "unknown")
        dl_rev = _safe_text(report.get("deadline_revision") or "n/a")
        in_rev = _safe_text(report.get("input_revision") if report.get("input_revision") is not None else "n/a")
        self.page.insert_text(
            pymupdf.Point(MARGIN_X + 10, self.y + 14),
            f"Academic year: {ay}    |    Track: {track}    |    Rulepack: {rp_ver}",
            fontsize=8.5,
            fontname="hebo",
            color=NAVY,
        )
        self.page.insert_text(
            pymupdf.Point(MARGIN_X + 10, self.y + 27),
            f"Schedule revision: {dl_rev}    |    Input revision: {in_rev}    |    No uploaded documents embedded",
            fontsize=8,
            fontname="helv",
            color=MUTED,
        )
        self.y += 48.0

    def draw_summary_counts(self, counts: dict[str, int]) -> None:
        self.page.insert_text(
            pymupdf.Point(MARGIN_X, self.y + 10),
            "Summary of Check Outcomes",
            fontsize=11,
            fontname="hebo",
            color=NAVY,
        )
        self.y += 18.0
        gap = 8.0
        box_w = (CONTENT_W - gap * (len(STATUS_ORDER) - 1)) / len(STATUS_ORDER)
        box_h = 44.0
        for idx, status in enumerate(STATUS_ORDER):
            x0 = MARGIN_X + idx * (box_w + gap)
            rect = pymupdf.Rect(x0, self.y, x0 + box_w, self.y + box_h)
            accent = STATUS_COLORS[status]
            self.page.draw_rect(rect, color=BORDER, fill=(1, 1, 1), width=0.6)
            self.page.draw_rect(pymupdf.Rect(x0, self.y, x0 + box_w, self.y + 3.5), color=accent, fill=accent)
            self.page.insert_text(
                pymupdf.Point(x0 + 8, self.y + 22),
                str(counts.get(status, 0)),
                fontsize=15,
                fontname="hebo",
                color=accent,
            )
            self.page.insert_text(
                pymupdf.Point(x0 + 8, self.y + 35),
                STATUS_LABELS[status],
                fontsize=7.2,
                fontname="helv",
                color=MUTED,
            )
        self.y += box_h + 18.0

    def draw_finding_card(self, finding: dict[str, Any], sources_by_id: dict[str, dict[str, Any]]) -> None:
        status = str(finding.get("status", "manual_review"))
        accent = STATUS_COLORS.get(status, MUTED)
        rule_id = _safe_text(finding.get("rule_id", ""))
        title = _safe_text(finding.get("title", ""))
        message_lines = _wrap(str(finding.get("message", "")), 94)
        next_lines = _wrap(f"Next step: {finding.get('next_step', '')}", 94)
        ev_refs = _evidence_references(finding)
        ev_lines = _wrap(f"Evidence: {'; '.join(ev_refs)}", 98) if ev_refs else []
        src_refs = _source_references(finding, sources_by_id)
        src_lines: list[str] = []
        if src_refs:
            src_lines = _wrap(f"Sources: {'; '.join(src_refs)}", 98)

        line_h = 11.0
        card_h = 26.0 + len(message_lines) * line_h + len(next_lines) * line_h
        if ev_lines:
            card_h += len(ev_lines) * 9.8 + 2.0
        if src_lines:
            card_h += len(src_lines) * 9.8 + 2.0
        card_h += 8.0

        self.ensure_space(card_h + 8.0)
        rect = pymupdf.Rect(MARGIN_X, self.y, PAGE_W - MARGIN_X, self.y + card_h)
        self.page.draw_rect(rect, color=BORDER, fill=(1, 1, 1), width=0.6)
        self.page.draw_rect(pymupdf.Rect(MARGIN_X, self.y, MARGIN_X + 3.5, self.y + card_h), color=accent, fill=accent)

        header_y = self.y + 15.0
        status_label = STATUS_LABELS.get(status, status)
        self.page.insert_text(
            pymupdf.Point(MARGIN_X + 10, header_y),
            f"{rule_id}  [{status_label}]",
            fontsize=8.5,
            fontname="hebo",
            color=accent,
        )
        title_x = MARGIN_X + 128
        self.page.insert_text(
            pymupdf.Point(title_x, header_y),
            title[:72],
            fontsize=9.2,
            fontname="hebo",
            color=NAVY,
        )

        cursor = header_y + 14.0
        for line in message_lines:
            self.page.insert_text(pymupdf.Point(MARGIN_X + 10, cursor), line, fontsize=8.3, fontname="helv", color=TEXT)
            cursor += line_h
        for line in next_lines:
            self.page.insert_text(pymupdf.Point(MARGIN_X + 10, cursor), line, fontsize=8.1, fontname="helv", color=TEAL)
            cursor += line_h
        if ev_lines:
            cursor += 2.0
            for line in ev_lines:
                self.page.insert_text(pymupdf.Point(MARGIN_X + 10, cursor), line, fontsize=7.5, fontname="helv", color=MUTED)
                cursor += 9.8
        if src_lines:
            cursor += 2.0
            for line in src_lines:
                self.page.insert_text(pymupdf.Point(MARGIN_X + 10, cursor), line, fontsize=7.5, fontname="helv", color=MUTED)
                cursor += 9.8

        self.y += card_h + 7.0

    def draw_group_heading(self, status: str, count: int) -> None:
        self.ensure_space(48.0)
        accent = STATUS_COLORS.get(status, NAVY)
        self.page.insert_text(
            pymupdf.Point(MARGIN_X, self.y + 11),
            f"{STATUS_LABELS.get(status, status)} ({count})",
            fontsize=10.5,
            fontname="hebo",
            color=accent,
        )
        self.y += 17.0

    def add_footers(self) -> None:
        total = len(self.doc)
        for index, page in enumerate(self.doc, start=1):
            page.draw_line(
                pymupdf.Point(MARGIN_X, FOOTER_Y - 12),
                pymupdf.Point(PAGE_W - MARGIN_X, FOOTER_Y - 12),
                color=BORDER,
                width=0.5,
            )
            page.insert_text(
                pymupdf.Point(MARGIN_X, FOOTER_Y),
                "FormGuard pre-submission check  |  Not an official scholarship approval or verification",
                fontsize=7.5,
                fontname="helv",
                color=MUTED,
            )
            page.insert_text(
                pymupdf.Point(PAGE_W - MARGIN_X - 58, FOOTER_Y),
                f"Page {index} of {total}",
                fontsize=7.5,
                fontname="helv",
                color=MUTED,
            )

    def to_bytes(self) -> bytes:
        try:
            self.add_footers()
            return self.doc.tobytes(deflate=True)
        finally:
            self.doc.close()


def build_review_pdf(report: dict[str, Any]) -> bytes:
    """Build a multi-page PDF review summary from a live verification report.

    The report never embeds uploaded documents, bearer tokens, or full session IDs.
    """
    builder = _PdfBuilder()
    builder.draw_header(report)
    counts = report.get("status_counts") or {}
    builder.draw_summary_counts(counts)

    sources_by_id: dict[str, dict[str, Any]] = {
        str(src.get("id")): src
        for src in report.get("sources", [])
        if isinstance(src, dict) and src.get("id")
    }
    findings: list[dict[str, Any]] = [
        item for item in report.get("findings", []) if isinstance(item, dict)
    ]

    for status in STATUS_ORDER:
        group = [f for f in findings if f.get("status") == status]
        if not group:
            continue
        builder.draw_group_heading(status, len(group))
        for finding in group:
            builder.draw_finding_card(finding, sources_by_id)

    return builder.to_bytes()
