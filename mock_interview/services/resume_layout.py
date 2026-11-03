"""Reference-style resume layout shared by the preview, PDF and DOCX exports.

The layout is derived from the deterministic sections built by
``resume_generator.build_sections``; nothing here invents content.  One layout
dict feeds all three outputs, so the edit form, the preview and the downloads
can never disagree.
"""

from __future__ import annotations

import io
import re

NAVY = "1F3A5F"
TINT = "DCE6F1"
BODY = "222222"
MUTED = "444444"

TITLE_BY_KEY = {
    "summary": "PROFESSIONAL SUMMARY",
    "skills": "TECHNICAL SKILLS",
    "experience": "PROFESSIONAL EXPERIENCE",
    "projects": "PROJECTS",
    "education": "EDUCATION",
    "certifications": "CERTIFICATIONS",
    "achievements": "ACHIEVEMENTS",
    "additional": "ADDITIONAL INFORMATION",
}
ORDER = tuple(TITLE_BY_KEY)
ENTRY_KEYS = frozenset(("experience", "projects", "education"))
LIST_KEYS = frozenset(("certifications", "achievements", "additional"))

_MONTHS = (
    "jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec"
)
_DATE_RE = re.compile(
    rf"\b(?:(?:{_MONTHS})[a-z]*\.?\s*\d{{4}}|(?:19|20)\d{{2}})\s*[-–—]\s*"
    rf"(?:(?:{_MONTHS})[a-z]*\.?\s*\d{{4}}|(?:19|20)\d{{2}}|present|current)\b",
    re.IGNORECASE,
)
_SINGLE_YEAR_RE = re.compile(r"(?:19|20)\d{2}")
_TAGS_PREFIX = ("tech stack:", "technologies:", "technology:", "tech:", "stack:")
_BULLET_PREFIX = re.compile(r"^\s*(?:[-•·▪]|\d+[.)])\s+")


def _clean(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _item_text(item):
    return item["text"] if isinstance(item, dict) else str(item)


def _item_kind(item):
    return item.get("kind", "plain") if isinstance(item, dict) else "plain"


def _looks_like_tags(value):
    low = value.lower()
    if not value or len(value) > 120:
        return False
    if re.search(r"\b(?:at|for|with|from)\b", low):
        return False
    if _SINGLE_YEAR_RE.search(value):
        return False
    return "," in value or len(value.split()) <= 4


def _split_title(line, *, allow_tags):
    """Return (title, dates, tags) with the right-aligned parts removed."""
    text = _clean(line)
    dates = ""
    match = _DATE_RE.search(text)
    if match:
        dates = _clean(match.group(0))
        text = _clean(f"{text[:match.start()]} {text[match.end():]}").strip(
            " -–—|,"
        )
    tags = ""
    if allow_tags and " | " in text:
        head, tail = text.rsplit(" | ", 1)
        if _looks_like_tags(tail.strip()):
            text, tags = head.strip(), tail.strip()
    return text.strip(" -–—|,"), dates, tags


def _parse_entries(items, *, allow_tags):
    entries = []
    for item in items:
        text = _clean(_item_text(item)).strip()
        if not text:
            continue
        if _item_kind(item) == "bullet" or len(text) > 90:
            if not entries:
                entries.append({"title": "", "meta": [], "dates": "", "tags": "", "bullets": []})
            entries[-1]["bullets"].append(text)
            continue
        low = text.lower()
        if entries and low.startswith(_TAGS_PREFIX):
            entries[-1]["tags"] = text.split(":", 1)[1].strip()
            continue
        if not entries or entries[-1]["bullets"] or len(entries[-1]["meta"]) >= 2:
            title, dates, tags = _split_title(text, allow_tags=allow_tags)
            entries.append({
                "title": title,
                "meta": [],
                "dates": dates,
                "tags": tags,
                "bullets": [],
            })
        else:
            entries[-1]["meta"].append(text)
    return entries


def _skills_rows(items):
    rows = []
    for item in items:
        text = _clean(_item_text(item))
        text = _BULLET_PREFIX.sub("", text).strip()
        if not text:
            continue
        if ":" in text:
            label, value = text.split(":", 1)
            rows.append({"label": label.strip(), "value": value.strip()})
        else:
            rows.append({"label": "", "value": text})
    return rows


def _additional_items(extras, role):
    items = []
    for key, title in (
        ("languages", "Languages"),
        ("interests", "Interests"),
        ("activities", "Activities"),
        ("publications", "Publications"),
        ("coursework", "Coursework"),
    ):
        values = [_clean(_item_text(item)) for item in extras.get(key, [])]
        values = [_BULLET_PREFIX.sub("", value).strip() for value in values if value]
        if values:
            items.append(f"{title}: {', '.join(values)}")
    if role:
        items.append(f"Preferred Roles: {role}")
    return items


def _section(key, **values):
    return {"key": key, "title": TITLE_BY_KEY[key], **values}


def build_layout(sections):
    """Turn flat generator sections into the reference block structure."""
    header_section = sections[0] if sections and sections[0].get("is_contact") else {}
    role = _clean(header_section.get("headline") or "")
    contacts = [
        part.strip()
        for part in re.split(r"\s*\|\s*", header_section.get("contact") or "")
        if part.strip()
    ]
    header = {
        "name": (header_section.get("name") or "").strip(),
        "headline": role.upper(),
        "role": role,
        "contacts": contacts,
    }

    by_key = {}
    extras = {}
    for section in sections[1:]:
        key = section.get("key")
        if key in ("real_projects", "academic_projects"):
            by_key.setdefault("projects", []).extend(section.get("items", []))
        elif key in ("projects", "experience", "education", "certifications",
                     "achievements", "skills", "summary"):
            by_key.setdefault(key, []).extend(section.get("items", []))
        elif key in ("languages", "interests", "activities", "publications",
                     "coursework"):
            extras[key] = section.get("items", [])

    blocks = []
    summary = _clean(" ".join(_item_text(i) for i in by_key.get("summary", [])))
    if summary:
        blocks.append(_section("summary", type="text", paragraphs=[summary]))

    rows = _skills_rows(by_key.get("skills", []))
    if rows:
        blocks.append(_section("skills", type="skills", rows=rows))

    for key, allow_tags in (("experience", False), ("projects", True),
                            ("education", False)):
        entries = _parse_entries(by_key.get(key, []), allow_tags=allow_tags)
        if key == "education":
            # A lone trailing year ("B.Tech CSE, RIT, 2026") is the date.
            for entry in entries:
                if not entry["dates"]:
                    match = _SINGLE_YEAR_RE.search(entry["title"])
                    if match and match.end() == len(entry["title"]):
                        entry["dates"] = match.group(0)
                        entry["title"] = entry["title"][:match.start()].strip(
                            " ,-–—"
                        )
        if entries:
            blocks.append(_section(key, type="entries", entries=entries))

    for key in ("certifications", "achievements"):
        items = [
            _clean(_item_text(item))
            for item in by_key.get(key, [])
            if _clean(_item_text(item))
        ]
        if items:
            blocks.append(_section(key, type="list", items=items))

    additional = _additional_items(extras, role)
    if additional:
        blocks.append(_section("additional", type="list", items=additional))

    return {"header": header, "sections": blocks}


# ── edit-form text format ──────────────────────────────────────────────────
def entries_to_text(entries):
    blocks = []
    for entry in entries:
        first = entry.get("title") or ""
        if entry.get("tags"):
            first = f"{first} | {entry['tags']}" if first else entry["tags"]
        if entry.get("dates"):
            first = f"{first}    {entry['dates']}" if first else entry["dates"]
        lines = [first] if first else []
        lines.extend(entry.get("meta") or [])
        lines.extend(f"- {bullet}" for bullet in entry.get("bullets") or [])
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def entries_from_text(text):
    entries = []
    for block in re.split(r"\n\s*\n", str(text or "")):
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        entry = {"title": "", "meta": [], "dates": "", "tags": "", "bullets": []}
        for line in lines:
            if _BULLET_PREFIX.match(line):
                entry["bullets"].append(_BULLET_PREFIX.sub("", line).strip())
            elif not entry["title"]:
                title, dates, tags = _split_title(line, allow_tags=" | " in line)
                entry.update(title=title, dates=dates, tags=tags)
            else:
                entry["meta"].append(line)
        entries.append(entry)
    return entries


def _block_text(block):
    kind = block.get("type")
    if kind == "text":
        return "\n".join(block.get("paragraphs") or [])
    if kind == "skills":
        return "\n".join(
            f"{row['label']}: {row['value']}" if row.get("label") else row["value"]
            for row in block.get("rows") or []
        )
    if kind == "entries":
        return entries_to_text(block.get("entries") or [])
    return "\n".join(block.get("items") or [])


def section_form_rows(layout):
    by_key = {section["key"]: section for section in layout.get("sections", [])}
    # Keep the saved order; sections the user hid come back listed at the end.
    keys = list(by_key) + [key for key in ORDER if key not in by_key]
    rows = []
    for key in keys:
        block = by_key.get(key)
        kind = (
            "skills" if key == "skills"
            else "text" if key == "summary"
            else "entries" if key in ENTRY_KEYS
            else "list"
        )
        rows.append({
            "key": key,
            "title": TITLE_BY_KEY[key],
            "type": kind,
            "text": _block_text(block) if block else "",
            "visible": bool(block),
        })
    return rows


def layout_from_form(data, base):
    """Rebuild a layout from the edit form, keeping the base when reset."""
    base_by_key = {section["key"]: section for section in base.get("sections", [])}
    role = _clean(data.get("headline") or "")[:120]
    contacts = [
        part.strip()
        for part in re.split(r"\s*\|\s*", data.get("contact") or "")
        if part.strip()
    ]
    header = {
        "name": _clean(data.get("name") or "")[:120] or base["header"].get("name", ""),
        "headline": role.upper(),
        "role": role,
        "contacts": contacts,
    }

    requested = [
        key for key in (data.get("order") or "").split(",") if key in TITLE_BY_KEY
    ]
    order = requested + [key for key in ORDER if key not in requested]

    sections = []
    for key in order:
        if not data.get(f"show_{key}"):
            continue
        kind = (
            "skills" if key == "skills"
            else "text" if key == "summary"
            else "entries" if key in ENTRY_KEYS
            else "list"
        )
        if data.get(f"reset_{key}") and key in base_by_key:
            sections.append(base_by_key[key])
            continue
        text = str(data.get(f"section_{key}") or "").strip()
        if not text:
            continue
        if kind == "text":
            paragraphs = [_clean(line) for line in text.splitlines() if line.strip()]
            if paragraphs:
                sections.append(_section(key, type="text", paragraphs=paragraphs))
        elif kind == "skills":
            rows = []
            for line in text.splitlines():
                line = line.strip()
                if not line:
                    continue
                if ":" in line:
                    label, value = line.split(":", 1)
                    rows.append({"label": label.strip(), "value": value.strip()})
                else:
                    rows.append({"label": "", "value": line})
            if rows:
                sections.append(_section(key, type="skills", rows=rows))
        elif kind == "entries":
            entries = [entry for entry in entries_from_text(text) if entry["title"] or entry["bullets"]]
            if entries:
                sections.append(_section(key, type="entries", entries=entries))
        else:
            items = [
                _BULLET_PREFIX.sub("", line).strip()
                for line in text.splitlines()
                if line.strip()
            ]
            if items:
                sections.append(_section(key, type="list", items=items))

    return {"header": header, "sections": sections}


def use_two_columns(first, second):
    """Side-by-side bottom sections only while the text still fits."""
    if not first or not second:
        return False
    items = list(first.get("items") or []) + list(second.get("items") or [])
    return bool(items) and len(items) <= 6 and max(len(item) for item in items) <= 90


# ── PDF ────────────────────────────────────────────────────────────────────
def _escape(value):
    return (
        str(value or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def render_pdf(layout):
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import (
        HRFlowable,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    stream = io.BytesIO()
    doc = SimpleDocTemplate(
        stream,
        pagesize=A4,
        topMargin=0.5 * inch,
        bottomMargin=0.55 * inch,
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
        title=f"{layout['header'].get('name') or 'Resume'} - Resume",
    )
    width = A4[0] - 1.2 * inch
    styles = getSampleStyleSheet()
    name_style = ParagraphStyle(
        "RefName", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=21, leading=24, textColor=colors.HexColor("#111111"),
    )
    headline_style = ParagraphStyle(
        "RefHeadline", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=9.5, leading=13, textColor=colors.HexColor("#" + MUTED),
        spaceBefore=2,
    )
    contact_style = ParagraphStyle(
        "RefContact", parent=styles["Normal"], fontName="Helvetica",
        fontSize=8.8, leading=12, textColor=colors.HexColor("#" + MUTED),
        spaceBefore=3,
    )
    heading_style = ParagraphStyle(
        "RefHeading", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=10.5, leading=13, textColor=colors.HexColor("#" + NAVY),
    )
    body_style = ParagraphStyle(
        "RefBody", parent=styles["Normal"], fontName="Helvetica",
        fontSize=9.2, leading=12.4, textColor=colors.HexColor("#" + BODY),
        spaceAfter=1.5,
    )
    meta_style = ParagraphStyle(
        "RefMeta", parent=body_style, textColor=colors.HexColor("#" + MUTED),
        fontSize=8.9, leading=12,
    )
    bullet_style = ParagraphStyle(
        "RefBullet", parent=body_style, leftIndent=13,
        firstLineIndent=-9, spaceAfter=1.2,
    )
    title_style = ParagraphStyle(
        "RefTitle", parent=body_style, fontName="Helvetica-Bold",
        fontSize=9.8, leading=12.6, spaceAfter=0,
    )
    right_style = ParagraphStyle(
        "RefRight", parent=body_style, fontName="Helvetica-Bold",
        fontSize=8.8, leading=12.4, alignment=TA_RIGHT,
        textColor=colors.HexColor("#" + MUTED),
    )
    tag_style = ParagraphStyle(
        "RefTag", parent=right_style, fontName="Helvetica",
        fontSize=8.2, textColor=colors.HexColor("#" + NAVY),
    )
    label_style = ParagraphStyle(
        "RefLabel", parent=body_style, fontName="Helvetica-Bold",
        fontSize=9.2, leading=12.4,
    )
    label_col = 1.75 * inch

    def heading(title, inner_width):
        table = Table(
            [["", Paragraph(_escape(title), heading_style)]],
            colWidths=[3, inner_width - 3],
        )
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, 0), colors.HexColor("#" + NAVY)),
            ("BACKGROUND", (1, 0), (1, 0), colors.HexColor("#" + TINT)),
            ("LEFTPADDING", (0, 0), (0, 0), 0),
            ("RIGHTPADDING", (0, 0), (0, 0), 0),
            ("LEFTPADDING", (1, 0), (1, 0), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        table.keepWithNext = 1
        return table

    def bullets(items):
        return [Paragraph(f"-&nbsp;{_escape(item)}", bullet_style) for item in items]

    def entry_flowables(entries):
        story = []
        for entry in entries:
            right = _clean(entry.get("tags") or entry.get("dates") or "")
            style = tag_style if entry.get("tags") else right_style
            if entry.get("title") or right:
                header = Table(
                    [[
                        Paragraph(_escape(entry.get("title") or ""), title_style),
                        Paragraph(_escape(right), style),
                    ]],
                    colWidths=[width * 0.66, width * 0.34],
                )
                header.setStyle(TableStyle([
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]))
                header.keepWithNext = 1
                story.append(header)
            for line in entry.get("meta") or []:
                story.append(Paragraph(_escape(line), meta_style))
            story.extend(bullets(entry.get("bullets") or []))
            story.append(Spacer(1, 3))
        return story

    story = [Paragraph(_escape(layout["header"].get("name") or "Resume"), name_style)]
    if layout["header"].get("headline"):
        story.append(Paragraph(_escape(layout["header"]["headline"]), headline_style))
    if layout["header"].get("contacts"):
        story.append(Paragraph(
            _escape("   |   ".join(layout["header"]["contacts"])), contact_style
        ))
    story.append(HRFlowable(
        width="100%", thickness=1.2, color=colors.HexColor("#" + NAVY),
        spaceBefore=5, spaceAfter=2,
    ))

    sections = layout.get("sections") or []
    certs = next((s for s in sections if s["key"] == "certifications"), None)
    achievements = next((s for s in sections if s["key"] == "achievements"), None)
    paired = use_two_columns(certs, achievements)
    paired_first = (
        next(
            s["key"]
            for s in sections
            if s["key"] in ("certifications", "achievements")
        )
        if paired
        else ""
    )

    def pair_table():
        half = width / 2
        column_width = half - 10
        return Table(
            [[
                [heading(certs["title"], column_width)]
                + bullets(certs.get("items") or []),
                [heading(achievements["title"], column_width)]
                + bullets(achievements.get("items") or []),
            ]],
            colWidths=[half, half],
            style=TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (0, 0), 0),
                ("RIGHTPADDING", (0, 0), (0, 0), 12),
                ("LEFTPADDING", (1, 0), (1, 0), 12),
                ("RIGHTPADDING", (1, 0), (1, 0), 0),
                ("LINEBEFORE", (1, 0), (1, 0), 0.6, colors.HexColor("#C9D6E6")),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]),
        )

    first_heading = True
    for section in sections:
        if paired and section["key"] in ("certifications", "achievements"):
            if section["key"] != paired_first:
                continue
            if not first_heading:
                story.append(Spacer(1, 4))
            first_heading = False
            story.append(pair_table())
            continue
        if not first_heading:
            story.append(Spacer(1, 4))
        first_heading = False
        story.append(heading(section["title"], width))
        if section["type"] == "text":
            for paragraph in section.get("paragraphs") or []:
                story.append(Paragraph(_escape(paragraph), body_style))
        elif section["type"] == "skills":
            rows = [
                [
                    Paragraph(_escape(row["label"]), label_style) if row.get("label") else "",
                    Paragraph(_escape(row["value"]), body_style),
                ]
                for row in section.get("rows") or []
            ]
            table = Table(rows, colWidths=[label_col, width - label_col])
            table.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 1),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]))
            story.append(table)
        elif section["type"] == "entries":
            story.extend(entry_flowables(section.get("entries") or []))
        else:
            story.extend(bullets(section.get("items") or []))

    doc.build(story)
    return stream.getvalue()


# ── DOCX ───────────────────────────────────────────────────────────────────
def render_docx(layout):
    from docx import Document
    from docx.enum.text import WD_TAB_ALIGNMENT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor

    document = Document()
    page = document.sections[0]
    page.top_margin = Inches(0.5)
    page.bottom_margin = Inches(0.55)
    page.left_margin = Inches(0.6)
    page.right_margin = Inches(0.6)
    right_tab = page.page_width - page.left_margin - page.right_margin

    normal = document.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(9.5)
    normal.paragraph_format.space_after = Pt(0)
    normal.paragraph_format.space_before = Pt(0)

    def border(paragraph, edge, color, size):
        p_pr = paragraph._p.get_or_add_pPr()
        p_bdr = p_pr.find(qn("w:pBdr"))
        if p_bdr is None:
            p_bdr = OxmlElement("w:pBdr")
            p_pr.append(p_bdr)
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), str(size))
        element.set(qn("w:space"), "4")
        element.set(qn("w:color"), color)
        p_bdr.append(element)

    def shade(paragraph, fill):
        p_pr = paragraph._p.get_or_add_pPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), fill)
        p_pr.append(shd)

    def right_tab_stop(paragraph, position):
        paragraph.paragraph_format.tab_stops.add_tab_stop(
            position, WD_TAB_ALIGNMENT.RIGHT
        )

    def heading(title):
        paragraph = document.add_paragraph()
        paragraph.paragraph_format.space_before = Pt(8)
        paragraph.paragraph_format.space_after = Pt(3)
        paragraph.paragraph_format.keep_with_next = True
        shade(paragraph, TINT)
        border(paragraph, "left", NAVY, 18)
        run = paragraph.add_run(title)
        run.bold = True
        run.font.size = Pt(10.5)
        run.font.color.rgb = RGBColor.from_string(NAVY)
        paragraph.paragraph_format.left_indent = Pt(5)

    def bullets(items):
        for item in items:
            paragraph = document.add_paragraph(item, style="List Bullet")
            paragraph.paragraph_format.space_after = Pt(1)
            for run in paragraph.runs:
                run.font.size = Pt(9.2)

    def entry_flowables(entries):
        for entry in entries:
            right = _clean(entry.get("tags") or entry.get("dates") or "")
            if entry.get("title") or right:
                paragraph = document.add_paragraph()
                paragraph.paragraph_format.space_before = Pt(3)
                paragraph.paragraph_format.keep_with_next = True
                right_tab_stop(paragraph, right_tab)
                title_run = paragraph.add_run(entry.get("title") or "")
                title_run.bold = True
                title_run.font.size = Pt(9.8)
                if right:
                    paragraph.add_run("\t")
                    right_run = paragraph.add_run(right)
                    right_run.font.size = Pt(8.6)
                    right_run.font.color.rgb = RGBColor.from_string(
                        NAVY if entry.get("tags") else MUTED
                    )
                    if entry.get("tags"):
                        right_run.italic = True
            for line in entry.get("meta") or []:
                paragraph = document.add_paragraph(line)
                for run in paragraph.runs:
                    run.font.size = Pt(8.9)
                    run.font.color.rgb = RGBColor.from_string(MUTED)
            bullets(entry.get("bullets") or [])

    header = layout["header"]
    name = document.add_paragraph()
    name_run = name.add_run(header.get("name") or "Resume")
    name_run.bold = True
    name_run.font.size = Pt(21)
    if header.get("headline"):
        headline = document.add_paragraph()
        run = headline.add_run(header["headline"])
        run.bold = True
        run.font.size = Pt(9.5)
        run.font.color.rgb = RGBColor.from_string(MUTED)
    contact = document.add_paragraph()
    if header.get("contacts"):
        run = contact.add_run("   |   ".join(header["contacts"]))
        run.font.size = Pt(8.8)
        run.font.color.rgb = RGBColor.from_string(MUTED)
    contact.paragraph_format.space_after = Pt(6)
    border(contact, "bottom", NAVY, 12)

    sections = layout.get("sections") or []

    for section in sections:
        kind = section["type"]
        # ATS-safe fallback: the two bottom sections stack instead of using a
        # table, so the DOCX never relies on side-by-side positioning.
        heading(section["title"])
        if kind == "text":
            for paragraph_text in section.get("paragraphs") or []:
                paragraph = document.add_paragraph(paragraph_text)
                for run in paragraph.runs:
                    run.font.size = Pt(9.2)
        elif kind == "skills":
            for row in section.get("rows") or []:
                paragraph = document.add_paragraph()
                paragraph.paragraph_format.tab_stops.add_tab_stop(Inches(1.75))
                if row.get("label"):
                    label = paragraph.add_run(f"{row['label']}:")
                    label.bold = True
                    label.font.size = Pt(9.2)
                    paragraph.add_run("\t")
                value = paragraph.add_run(row.get("value") or "")
                value.font.size = Pt(9.2)
                paragraph.paragraph_format.space_after = Pt(1)
        elif kind == "entries":
            entry_flowables(section.get("entries") or [])
        else:
            bullets(section.get("items") or [])

    stream = io.BytesIO()
    document.save(stream)
    return stream.getvalue()
