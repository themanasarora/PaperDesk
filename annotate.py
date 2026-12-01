"""A copy of the user's .docx with every issue added as a Word comment (the text is never changed)."""
import io

from docx import Document

AUTHOR, INITIALS = "PaperDesk", "PD"


def build(path: str, issues) -> bytes:
    doc = Document(path)
    paragraphs = doc.paragraphs
    for issue in issues:
        if issue.para is None or not 0 <= issue.para < len(paragraphs):
            continue
        runs = paragraphs[issue.para].runs
        if not runs:
            continue
        doc.add_comment(runs=runs[0], text=f"{issue.rule}: {issue.detail} Fix: {issue.fix}",
                        author=AUTHOR, initials=INITIALS)
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()
