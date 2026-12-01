import hashlib
import io

import annotate
from checker import Issue
from docx import Document


def _file(tmp_path, paras=("Title", "Some body text here", "More body text")):
    d = Document()
    for t in paras:
        d.add_paragraph(t)
    path = tmp_path / "p.docx"
    d.save(path)
    return str(path)


def _open(b):
    return Document(io.BytesIO(b))


def test_one_comment_per_anchored_issue(tmp_path):
    issues = [Issue("ERROR", "Body text style", "paragraph 2", "Found size 8", "Use 10 pt", para=1),
              Issue("WARN", "Double space", "paragraph 3", "1 double space", "Fix it", para=2)]
    doc = _open(annotate.build(_file(tmp_path), issues))
    comments = list(doc.comments)
    assert len(comments) == 2
    assert comments[0].author == "PaperDesk" and comments[0].initials == "PD"
    assert "Body text style" in comments[0].text and "Found size 8" in comments[0].text and "Use 10 pt" in comments[0].text


def test_original_text_is_unchanged(tmp_path):
    path = _file(tmp_path)
    before = [p.text for p in Document(path).paragraphs]
    out = annotate.build(path, [Issue("ERROR", "X", "paragraph 2", "d", "f", para=1)])
    assert [p.text for p in _open(out).paragraphs] == before


def test_page_level_issues_get_no_comment(tmp_path):
    out = annotate.build(_file(tmp_path), [Issue("ERROR", "Margin", "document", "m", "f")])
    assert len(list(_open(out).comments)) == 0


def test_empty_run_paragraph_gets_no_comment_and_no_crash(tmp_path):
    d = Document()
    d.add_paragraph("Title")
    d.add_paragraph("")           # no runs
    path = tmp_path / "e.docx"
    d.save(path)
    out = annotate.build(str(path), [Issue("ERROR", "X", "paragraph 2", "d", "f", para=1)])
    assert len(list(_open(out).comments)) == 0


def test_existing_comments_are_kept(tmp_path):
    d = Document()
    p = d.add_paragraph("Reviewer wrote on this")
    d.add_comment(runs=p.runs[0], text="Reviewer note", author="Alice", initials="A")
    d.add_paragraph("Other paragraph")
    path = tmp_path / "c.docx"
    d.save(path)
    out = annotate.build(str(path), [Issue("ERROR", "X", "paragraph 2", "d", "f", para=1)])
    texts = [c.text for c in _open(out).comments]
    assert len(texts) == 2 and any("Reviewer note" in t for t in texts)


def test_upload_file_on_disk_is_not_modified(tmp_path):
    path = _file(tmp_path)
    before = hashlib.sha256(open(path, "rb").read()).hexdigest()
    annotate.build(path, [Issue("ERROR", "X", "paragraph 2", "d", "f", para=1)])
    assert hashlib.sha256(open(path, "rb").read()).hexdigest() == before


def test_out_of_range_paragraph_index_is_ignored(tmp_path):
    out = annotate.build(_file(tmp_path), [Issue("ERROR", "X", "paragraph 99", "d", "f", para=98)])
    assert len(list(_open(out).comments)) == 0
