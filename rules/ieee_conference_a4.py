"""IEEE conference rule set, A4 version (the official A4 Word template: 595.3 x 841.9 pt, body
margins top 54 pt, bottom 72 pt, sides 44.65 pt; its title block uses a smaller top margin, which
the checker ignores because it reads the section that holds most of the paper).
Same as the US Letter set except page and margins.

IEEE conference rule set. Page setup checked against the official Word template on 2026-12-01; still `verified: False`
only because of the abstract range below.

Confirmed from IEEE-hosted conference template instructions (ewh.ieee.org example paper;
current Word templates at the `source` page): US Letter; margins top 0.75 in, bottom 1 in,
sides 0.625 in; Times New Roman preferred (the template says "preferred", not required);
main text 10 pt; Roman-numeral section headings (optional in the template); tables
numbered with Roman numerals ("TABLE I"); figures labelled "Fig. 1"; numeric [1]
references; current template keyword line reads "Keywords".

NOT confirmed: the abstract word range. The conference template states no limit
(150-250 is the IEEE Transactions rule and a common conference convention), so check it
against your conference's own call for papers.

To mark this rule set verified: confirm the abstract range, set `verified` to True and
`last_verified` to the date (YYYY-MM-DD).
"""

RULES = {
    "name": "IEEE conference (A4)",
    "page_name": "A4",
    # Page setup, in inches (A4: 8.27 x 11.69)
    "page_width_in": 8.27,
    "page_height_in": 11.69,
    "margins_in": {"top": 0.75, "bottom": 1.0, "left": 0.62, "right": 0.62},
    "margin_tolerance_in": 0.05,
    # Text
    "body_font": "Times New Roman",
    "body_size_pt": 10,
    # Abstract
    "abstract_words": (150, 250),
    "require_index_terms": True,
    "keywords_label": "Keywords",
    # Section headings: "roman" = I., II., III. ...; "numeric" = 1, 1.1, 2 ...
    "heading_style": "roman",
    # References
    "reference_style": "bracket",  # [1], [2], ...
    # Extra checks
    "flag_double_spaces": True,
    # Not yet checked against the official template; see rules/__init__.py
    "verified": False,
    "source": "https://www.ieee.org/conferences/publishing/templates.html",
    "last_verified": None,
    "require_figure_table_references": True,
}
