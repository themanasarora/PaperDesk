"""Every issue that belongs to a paragraph says which one (0-based index into doc.paragraphs)."""
import re

import pytest
from docx import Document

import checker
from rules import get_ruleset
from test_real_paper_quirks import IEEE, Paper, words


def _check(doc, tmp_path, rules=IEEE):
    path = tmp_path / "p.docx"
    doc.save(path)
    return checker.check(str(path), rules)


def _index_of(doc, text_start):
    return next(i for i, p in enumerate(doc.paragraphs) if p.text.startswith(text_start))


def test_every_issue_whose_where_names_a_paragraph_carries_that_index():
    issues = checker.check("samples/test_paper_flawed.docx", get_ruleset("ieee_conference"))
    named = [(i, int(m.group(1))) for i in issues if (m := re.match(r"paragraph (\d+)", i.where))]
    assert named, "sample should have paragraph-level issues"
    assert all(i.para == n - 1 for i, n in named)


def test_paragraph_level_rules_on_a_built_paper_all_carry_their_index(tmp_path):
    p = Paper()
    p.heading("Methodology", style="Heading 1")                       # unnumbered heading
    p.body("Cited [1] and [9]. Fig. 2 and TABLE III are mentioned.  Two spaces. " + words(15))
    p.body("A small one " + words(14), size=8)                       # body text style
    p.references(2)
    issues = _check(p.doc, tmp_path)
    rules_seen = {i.rule for i in issues}
    assert {"Heading numbering", "Citation without reference", "Body text style", "Double space",
            "Figure referenced but missing"} <= rules_seen
    for i in issues:
        m = re.match(r"paragraph (\d+)", i.where)
        if m:
            assert i.para == int(m.group(1)) - 1, (i.rule, i.where, i.para)


def test_page_level_issues_have_no_paragraph(tmp_path):
    doc = Document()
    for s in doc.sections:
        s.top_margin = s.top_margin * 3
    doc.add_paragraph("Title")
    issues = _check(doc, tmp_path)
    page_level = [i for i in issues if i.rule in ("Page size", "Margin", "Abstract", "Index terms")]
    assert page_level and all(i.para is None for i in page_level)


def test_never_cited_reference_points_at_its_reference_paragraph(tmp_path):
    p = Paper()
    p.body("Cited [1] and [2]. " + words(15))
    p.references(3)
    issue = next(i for i in _check(p.doc, tmp_path) if i.rule == "Reference never cited")
    assert issue.para == _index_of(p.doc, "A. Writer, Title 3")


def test_table_not_referenced_points_at_its_caption_paragraph(tmp_path):
    p = Paper()
    p.body(words(20))
    p.table_caption("TABLE I", "Results of runs")
    issue = next(i for i in _check(p.doc, tmp_path) if i.rule == "Table not referenced")
    assert issue.para == _index_of(p.doc, "TABLE I")


def test_figure_not_referenced_points_at_its_caption_paragraph(tmp_path):
    p = Paper()
    p.body(words(20))
    p.body("Fig. 1. A caption that nobody mentions")
    issue = next(i for i in _check(p.doc, tmp_path) if i.rule == "Figure not referenced")
    assert issue.para == _index_of(p.doc, "Fig. 1.")


def test_citation_issue_names_the_citation_to_highlight(tmp_path):
    p = Paper()
    p.body("Cited [1] and [9]. " + words(15))
    p.references(2)
    issue = next(i for i in _check(p.doc, tmp_path) if i.rule == "Citation without reference")
    assert issue.span == "[9]"


def test_missing_figure_issue_names_the_mention_to_highlight(tmp_path):
    p = Paper()
    p.body("As Fig. 2 shows. " + words(15))
    issue = next(i for i in _check(p.doc, tmp_path) if i.rule == "Figure referenced but missing")
    assert issue.span == "Fig. 2"


def test_double_space_issue_highlights_the_double_space(tmp_path):
    p = Paper()
    p.body("Two  spaces. " + words(15))
    issue = next(i for i in _check(p.doc, tmp_path) if i.rule == "Double space")
    assert issue.span == "  "
