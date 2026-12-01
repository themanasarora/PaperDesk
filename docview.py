"""Turn a document and its issues into display rows for the annotated paper view."""
import re
from dataclasses import dataclass, field

from docx.oxml.ns import qn


@dataclass
class Row:
    kind: str                 # "para" or "table"
    text: str
    label: str                # checker label ("body", "heading", ...); "table" for tables
    index: int | None         # 0-based index into doc.paragraphs (None for tables)
    issues: list = field(default_factory=list)
    parts: list = field(default_factory=list)   # [(text, highlighted)] pieces that join back to `text`


def _has_image(p_el) -> bool:
    return p_el.find(".//" + qn("w:drawing")) is not None or p_el.find(".//" + qn("w:pict")) is not None


def _table_text(tbl_el) -> str:
    rows = tbl_el.findall(qn("w:tr"))
    grid = tbl_el.find(qn("w:tblGrid"))
    cols = len(grid.findall(qn("w:gridCol"))) if grid is not None else 0
    if not cols and rows:
        cols = len(rows[0].findall(qn("w:tc")))
    return f"Table: {len(rows)} rows x {cols} columns"


def _parts(text: str, issues) -> list:
    """Highlight only the named words when every issue names words found in the text; otherwise the whole text."""
    if not issues:
        return [(text, False)]
    spans = [x.span for x in issues]
    if any(not s or s not in text for s in spans):
        return [(text, True)]
    wanted = set(spans)
    pieces = re.split("(" + "|".join(re.escape(s) for s in sorted(wanted, key=len, reverse=True)) + ")", text)
    return [(piece, piece in wanted) for piece in pieces if piece]


def build(doc, labels, issues) -> list:
    """Rows in body order. Blank paragraphs are skipped; an image-only paragraph is kept."""
    index_of = {p._p: i for i, p in enumerate(doc.paragraphs)}
    by_para = {}
    for issue in issues:
        if issue.para is not None:
            by_para.setdefault(issue.para, []).append(issue)
    rows = []
    for el in doc.element.body:
        if el.tag == qn("w:p"):
            i = index_of.get(el)
            if i is None:
                continue
            text = doc.paragraphs[i].text
            if _has_image(el):
                text = "[image]" if not text.strip() else text + " [image]"
            if not text.strip():
                continue
            found = by_para.get(i, [])
            rows.append(Row("para", text, labels[i] if i < len(labels) else "body", i, found, _parts(text, found)))
        elif el.tag == qn("w:tbl"):
            text = _table_text(el)
            rows.append(Row("table", text, "table", None, [], [(text, False)]))
    return rows


def page_level(issues) -> list:
    return [x for x in issues if x.para is None]
