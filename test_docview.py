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


# ---- exact-word highlighting ----

def _issue(span, para=1):
    return Issue("ERROR", "X", "paragraph 2", "d", "f", para=para, span=span)


def _doc_with(text):
    d = Document()
    d.add_paragraph("Title")
    d.add_paragraph(text)
    return d


def test_row_without_issues_is_one_plain_part():
    rows = _rows(_doc_with("Plain text"))
    assert rows[1].parts == [("Plain text", False)]


def test_span_issue_highlights_only_those_words():
    rows = _rows(_doc_with("As shown in [14], it works."), [_issue("[14]")])
    assert rows[1].parts == [("As shown in ", False), ("[14]", True), (", it works.", False)]


def test_every_occurrence_of_the_span_is_highlighted():
    rows = _rows(_doc_with("See [14] and again [14]."), [_issue("[14]")])
    assert [t for t, hot in rows[1].parts if hot] == ["[14]", "[14]"]


def test_two_span_issues_highlight_both_spans():
    rows = _rows(_doc_with("Use [14] and Fig. 3 here."), [_issue("[14]"), _issue("Fig. 3")])
    assert [t for t, hot in rows[1].parts if hot] == ["[14]", "Fig. 3"]


def test_span_not_found_in_the_text_falls_back_to_the_whole_paragraph():
    rows = _rows(_doc_with("As shown in [14-16]."), [_issue("[14]")])
    assert rows[1].parts == [("As shown in [14-16].", True)]


def test_issue_without_a_span_highlights_the_whole_paragraph_even_next_to_span_issues():
    rows = _rows(_doc_with("Cites [14] here."), [_issue("[14]"), _issue(None)])
    assert rows[1].parts == [("Cites [14] here.", True)]


def test_parts_always_join_back_to_the_original_text():
    text = "A [1] b [1] c [22] d"
    rows = _rows(_doc_with(text), [_issue("[1]"), _issue("[22]")])
    assert "".join(t for t, _ in rows[1].parts) == text


def test_a_span_that_starts_another_span_does_not_split_the_longer_one():
    rows = _rows(_doc_with("See Fig. 12 and Fig. 1."), [_issue("Fig. 1"), _issue("Fig. 12")])
    assert [t for t, hot in rows[1].parts if hot] == ["Fig. 12", "Fig. 1"]
