import base64
import io

import checker
import docview
from checker import Issue
from docx import Document

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")


def _rows(doc, issues=()):
    return docview.build(doc, checker.classify(doc.paragraphs), list(issues))


def _doc():
    d = Document()
    d.add_paragraph("Title")
    d.add_paragraph("Body one")
    return d


def test_rows_follow_body_order_with_tables_in_place():
    d = _doc()
    t = d.add_table(rows=2, cols=3)
    d.add_paragraph("After the table")
    rows = _rows(d)
    assert [(r.kind, r.text) for r in rows] == [
        ("para", "Title"), ("para", "Body one"), ("table", "Table: 2 rows x 3 columns"), ("para", "After the table")]


def test_blank_paragraphs_are_skipped_and_indexes_stay_true():
    d = Document()
    d.add_paragraph("Title")
    d.add_paragraph("")
    d.add_paragraph("   ")
    d.add_paragraph("Last")
    rows = _rows(d)
    assert [(r.text, r.index) for r in rows] == [("Title", 0), ("Last", 3)]


def test_paragraph_with_an_image_shows_an_image_marker():
    d = _doc()
    d.add_paragraph("See this ").add_run().add_picture(io.BytesIO(PNG))
    assert any(r.text == "See this  [image]" for r in _rows(d))


def test_image_only_paragraph_is_not_dropped_as_blank():
    d = _doc()
    d.add_paragraph().add_run().add_picture(io.BytesIO(PNG))
    assert "[image]" in [r.text.strip() for r in _rows(d)]


def test_issues_attach_to_their_paragraph_row_only():
    d = _doc()
    issue = Issue("ERROR", "X", "paragraph 2", "bad", "fix", para=1)
    rows = _rows(d, [issue])
    assert [len(r.issues) for r in rows] == [0, 1]
    assert rows[1].issues == [issue]


def test_page_level_returns_only_issues_without_a_paragraph():
    a, b = Issue("ERROR", "Margin", "document", "m", "f"), Issue("ERROR", "X", "paragraph 1", "d", "f", para=0)
    assert docview.page_level([a, b]) == [a]


def test_rows_carry_the_paragraph_label():
    d = Document()
    d.add_paragraph("Title")
    d.add_paragraph("Author")
    d.add_paragraph("Abstract— words here")
    assert [r.label for r in _rows(d)] == ["title", "author", "abstract"]


def test_six_hundred_paragraphs_keep_order():
    d = Document()
    for i in range(600):
        d.add_paragraph(f"para {i}")
        if i == 300:
            d.add_table(rows=1, cols=1)
    rows = _rows(d)
    assert len(rows) == 601
    assert [r.index for r in rows if r.kind == "para"] == list(range(600))
    assert rows[301].kind == "table"
