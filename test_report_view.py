import base64
import io
import re

import pytest
from docx import Document
from docx.shared import Pt

import app as appmod


@pytest.fixture
def client():
    appmod.app.config["TESTING"] = True
    return appmod.app.test_client()


def docx_bytes(doc):
    b = io.BytesIO()
    doc.save(b)
    return b.getvalue()


def run_check(client, data, ruleset="ieee_conference"):
    r = client.post("/check", data={"ruleset": ruleset, "paper": (io.BytesIO(data), "paper.docx")},
                    content_type="multipart/form-data")
    assert r.status_code == 200
    return r.data.decode()


def rows(html):
    """The .row blocks inside the paper view."""
    paper = html.split('class="paper"', 1)[1]
    return re.split(r'<div class="row', paper)[1:]


def small_body_paper(extra=()):
    doc = Document()
    doc.styles["Normal"].font.name, doc.styles["Normal"].font.size = "Times New Roman", Pt(10)
    for t in ("Title", "Author", "Abstract— " + "word " * 160, "Index Terms—a, b"):
        doc.add_paragraph(t)
    p = doc.add_paragraph("This paragraph is set in the wrong size on purpose.")
    p.runs[0].font.size = Pt(8)
    doc.add_paragraph("A normal paragraph that is fine.")
    for t in extra:
        doc.add_paragraph(t)
    return doc


def test_flawed_paper_shows_highlighted_paragraph_with_note_beside_it(client):
    html = run_check(client, docx_bytes(small_body_paper()))
    hit = [r for r in rows(html) if "wrong size on purpose" in r]
    assert len(hit) == 1
    assert '<mark class="hl">' in hit[0] and 'class="note' in hit[0] and "Body text style" in hit[0]
    assert "Fix:" in hit[0]


def test_paragraph_without_problems_has_no_highlight_or_note(client):
    html = run_check(client, docx_bytes(small_body_paper()))
    ok = [r for r in rows(html) if "A normal paragraph that is fine." in r]
    assert len(ok) == 1 and "<mark" not in ok[0] and 'class="note note-' not in ok[0]


def test_every_row_has_an_anchor_the_note_links_back_to(client):
    html = run_check(client, docx_bytes(small_body_paper()))
    hit = [r for r in rows(html) if "wrong size on purpose" in r][0]
    anchor = re.search(r'id="(p\d+)"', hit).group(1)
    assert f'href="#{anchor}"' in hit


def test_page_level_issues_only_in_the_page_panel(client):
    doc = small_body_paper()
    doc.sections[0].top_margin = doc.sections[0].top_margin * 3
    html = run_check(client, docx_bytes(doc))
    panel = html.split('id="page-issues"', 1)[1].split('class="paper"', 1)[0]
    assert "Top margin" in panel
    assert "Top margin" not in html.split('class="paper"', 1)[1]


def test_script_in_paper_text_is_escaped(client):
    html = run_check(client, docx_bytes(small_body_paper(["<script>alert(1)</script> <b>bold</b> end"])))
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "<script>alert(1)" not in html and "<b>bold</b>" not in html


def test_table_shows_a_placeholder(client):
    doc = small_body_paper()
    doc.add_table(rows=2, cols=3)
    html = run_check(client, docx_bytes(doc))
    assert "Table: 2 rows x 3 columns" in html


def test_download_link_decodes_to_a_docx_with_comments(client):
    html = run_check(client, docx_bytes(small_body_paper()))
    m = re.search(r'id="download-marked"[^>]*href="data:application/vnd\.openxmlformats-officedocument\.wordprocessingml\.document;base64,([A-Za-z0-9+/=]+)"', html) \
        or re.search(r'href="data:application/vnd\.openxmlformats-officedocument\.wordprocessingml\.document;base64,([A-Za-z0-9+/=]+)"[^>]*id="download-marked"', html)
    assert m, "download link with data URL expected"
    doc = Document(io.BytesIO(base64.b64decode(m.group(1))))
    assert len(list(doc.comments)) >= 1
    assert 'download="' in html


def test_download_omitted_over_the_limit_with_a_reason(client, monkeypatch):
    monkeypatch.setattr(appmod, "DOWNLOAD_LIMIT", 10)
    html = run_check(client, docx_bytes(small_body_paper()))
    assert 'id="download-marked"' not in html and "too large" in html.lower()


def test_clean_paper_shows_no_highlights_and_the_clean_message(client):
    html = run_check(client, open("samples/test_paper_clean.docx", "rb").read())
    assert "No problems found" in html and "<mark" not in html


def test_count_cards_and_summary_are_kept(client):
    html = run_check(client, docx_bytes(small_body_paper()))
    assert 'data-count="errors"' in html and 'data-count="warnings"' in html


def test_report_says_it_is_a_text_view_not_the_page_layout(client):
    html = run_check(client, docx_bytes(small_body_paper()))
    assert "text view" in html.lower() and "not your page layout" in html.lower()


def test_report_lists_what_was_not_checked(client):
    html = run_check(client, docx_bytes(small_body_paper()))
    assert "What we did not check" in html and "equations" in html.lower()


def test_six_hundred_paragraph_paper_renders(client):
    doc = small_body_paper(["Filler paragraph number %d with some words." % i for i in range(600)])
    html = run_check(client, docx_bytes(doc))
    assert len(rows(html)) >= 600


def test_script_inside_a_highlighted_paragraph_is_escaped_too(client):
    doc = small_body_paper()
    p = doc.add_paragraph("<script>alert(2)</script> in the wrong size")
    p.runs[0].font.size = Pt(8)
    html = run_check(client, docx_bytes(doc))
    hit = [r for r in rows(html) if "alert(2)" in r][0]
    assert '<mark class="hl">&lt;script&gt;alert(2)&lt;/script&gt;' in hit
    assert "<script>alert(2)" not in html
