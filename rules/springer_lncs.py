"""Springer LNCS rule set. Checked against the official Word template (splnproc2510) on 2026-12-01.

Confirmed from Springer's proceedings author guidelines: Word templates use Times; only the
first two heading levels are numbered ("1 Introduction", "2.1 ..."); table captions go above
the table and the guidelines' example numbers them with Arabic numerals ("Table 1."); figure
captions go below; citations are numbered in square brackets. Body size 10 pt comes from the
older LNCS instructions and a conference LNCS Word template (medium confidence). The
reference LIST is numbered "1. Author: Title ..." in the Word template, hence "dotted".

Read from the official Word template's own page setup (2026-12-01): A4 (8.27 x 11.69 in),
margins top/bottom 52 mm (2.05 in), left/right 44 mm (1.73 in) = a 122 x 193 mm text block;
Normal style Times New Roman 10 pt; abstract and captions 9 pt; "Abstract." and "Keywords:"
run-in labels; Heading 1 12 pt; table captions "Table 1." above, figure captions "Fig. 1." below.

Deliberately NOT checked (`abstract_words` is None): the template's own abstract sample says
"15-250 words", a typo of 150-250 that Springer's online guidance does not settle.
"""

RULES = {
    "name": "Springer LNCS",
    "page_name": "A4",
    "page_width_in": 8.27,
    "page_height_in": 11.69,
    "margins_in": {"top": 2.05, "bottom": 2.05, "left": 1.73, "right": 1.73},
    "margin_tolerance_in": 0.05,
    "body_font": "Times New Roman",
    "body_size_pt": 10,
    "abstract_words": None,
    "require_index_terms": True,
    "keywords_label": "Keywords",
    "heading_style": "numeric",
    "table_numbering": "arabic",
    "reference_style": "dotted",
    "flag_double_spaces": True,
    "require_figure_table_references": True,
    "verified": True,
    "source": "https://link.springer.com/series/558/information-for-authors-and-editors",
    "last_verified": "2026-12-01",
}
