"""Describe each rule set in plain words for the rules page. Generated from the rule files, so the page can
never claim more than the code knows."""
from rules import get_ruleset

NOT_CHECKED = [
    "Two-column layout (the paper is read as one flow of text)",
    "Equations, images and text boxes",
    "Tracked changes and comments",
    "LaTeX and PDF files (Word .docx only)",
    "Whether your reference entries follow the publisher's citation style",
]


def _margins(m: dict) -> str:
    return (f"Margins: top {m['top']} in, bottom {m['bottom']} in, "
            f"left {m['left']} in, right {m['right']} in")


def describe(key: str) -> dict:
    r = get_ruleset(key)
    checks = []
    if r["page_width_in"] is not None:
        checks.append(f"Page size: {r['page_name']} ({r['page_width_in']} x {r['page_height_in']} in)")
    if r["margins_in"]:
        checks.append(_margins(r["margins_in"]))
    if r["body_font"] or r["body_size_pt"]:
        checks.append("Body text: " + " ".join(str(x) for x in (r["body_font"], f"{r['body_size_pt']} pt"
                                                               if r["body_size_pt"] else None) if x))
    if r["abstract_words"]:
        lo, hi = r["abstract_words"]
        checks.append(f"Abstract length: {lo} to {hi} words")
    if r["require_index_terms"]:
        checks.append(f"A \"{r['keywords_label']}\" line after the abstract")
    if r["heading_style"] in ("roman", "numeric"):
        checks.append("Section headings: " +
                      ("Roman numerals (I, II, III)" if r["heading_style"] == "roman" else "numbers (1, 1.1, 2)"))
    checks.append("Table numbers: " + ("Roman (TABLE I)" if r["table_numbering"] == "roman" else "Arabic (Table 1)"))
    checks.append("Citations: " + ("[1] style matched to a numbered reference list"
                                    if r["reference_style"] == "bracket"
                                    else "[1] style matched to the numbered reference list (1. 2. 3.)"))
    if r["require_figure_table_references"]:
        checks.append("Every figure and table is mentioned in the text, and every mention has a caption")
    if r["flag_double_spaces"]:
        checks.append("Double spaces")
    if r["verified"]:
        last = r.get("last_verified")
        status, text = "verified", (f"Verified against the official template on {last}" if last
                                    else "Verified against the official template (date not recorded)")
    else:
        status, text = "draft", "Draft rules: not yet fully checked against the official template"
    return {"key": key, "name": r["name"], "status": status, "status_text": text,
            "last_verified": r.get("last_verified"), "source": r["source"], "checks": checks}


def describe_all(keys) -> list:
    return [describe(k) for k in keys]
