"""Regression tests on real papers kept only on the developer's machine.

The papers live in real_papers/ (git-ignored: they are other people's unpublished
work). On any machine without the file these tests are skipped.
"""
import collections
import os

import pytest

import checker
from rules import get_ruleset

FRIEND = "real_papers/friend.docx"
needs_friend = pytest.mark.skipif(not os.path.exists(FRIEND), reason="real paper not on this machine")


@needs_friend
def test_two_column_ieee_style_paper_gives_only_real_findings():
    issues = checker.check(FRIEND, get_ruleset("ieee_conference"))
    assert dict(collections.Counter(i.rule for i in issues)) == {
        "Margin": 4,                       # 0.64/0.19/0.5/0.5 in against 0.75/1.0/0.625/0.625
        "Abstract length": 1,              # 104 words
        "Heading numbering": 3,            # two headings with no number; Arabic instead of Roman
        "Citation without reference": 9,   # cites [1]-[22], the list has 13 entries
        "Body text style": 1,              # stray 8 pt fragment "r [21]."
    }
    missing = sorted(i.detail for i in issues if i.rule == "Citation without reference")
    assert [d.split("]")[0] for d in missing] == sorted(f"Citation [{n}" for n in range(14, 23))


@needs_friend
def test_no_false_alarms_from_word_numbering_captions_or_small_text():
    issues = checker.check(FRIEND, get_ruleset("ieee_conference"))
    rules = {i.rule for i in issues}
    assert not rules & {"Table referenced but missing", "Table not referenced", "Reference never cited"}
    for i in issues:
        if i.rule == "Body text style":
            assert "Introduction" not in i.where and "References" not in i.where and "TABLE" not in i.where


# ---- the publishers' own blank Word templates, converted to plain .docx with LibreOffice ----
# A correct template must come back clean. What may remain is only its placeholder content:
# sample references nobody cites, sample tables nobody mentions, sample text with double spaces, and a short
# sample abstract.

TPL = "real_papers/tpl/conv/out/"
PLACEHOLDER_ONLY = {"Reference never cited", "Double space", "Table not referenced", "Abstract length"}


def _template_rules_found(name, ruleset):
    path = TPL + name
    if not os.path.exists(path):
        pytest.skip("official template not on this machine")
    return {i.rule for i in checker.check(path, get_ruleset(ruleset))}


def test_official_ieee_letter_template_has_no_format_findings():
    assert _template_rules_found("ieee_letter.docx", "ieee_conference") <= PLACEHOLDER_ONLY


def test_official_ieee_a4_template_has_no_format_findings_except_flattened_margins():
    # LibreOffice flattens the A4 file's per-section margins (the original body section is 0.75 in), so a
    # top-margin finding is a conversion artefact here; dominant_section() is covered by synthetic tests.
    assert _template_rules_found("ieee_a4.docx", "ieee_conference_a4") <= PLACEHOLDER_ONLY | {"Margin"}


def test_official_ieee_a4_template_is_not_accepted_as_us_letter():
    assert "Page size" in _template_rules_found("ieee_a4.docx", "ieee_conference")


def test_official_springer_lncs_template_has_no_format_findings():
    assert _template_rules_found("lncs.docx", "springer_lncs") <= {"Table not referenced"}
