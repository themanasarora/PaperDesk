# Front Page, Rules Page and Annotated Paper View Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A front page and rules page that earn trust, and a report that shows the paper's text with problems highlighted and a suggestion beside each, plus a download of the user's own .docx with the same notes as Word comments.

**Architecture:** `Issue` gets a paragraph index. `docview.py` turns a document plus its issues into display rows; `annotate.py` writes the Word-comments copy; `rules_view.py` describes rule sets for the rules page. Flask routes `/`, `/rules`, `/check` render Jinja templates that extend one `base.html`.

**Tech Stack:** Flask 3.1 + Jinja autoescape, python-docx 1.2 (comments), pytest, Playwright for screenshots.

**Spec:** `docs/superpowers/specs/2026-12-01-front-page-and-annotated-view-design.md`

## Global Constraints

- Nothing is stored server-side; the commented file travels only inside the page as a `data:` link, only when at most 3 MB (3 * 1024 * 1024 bytes).
- No cookies, no analytics, no external fonts or scripts; pages work with JavaScript off.
- Rules page: "Verified against the official template on DATE" only when `verified` is True, otherwise "Draft rules"; never imply publisher endorsement.
- All paper text is rendered through Jinja autoescape; never `|safe` on user text.
- Privacy line stays: "Your file is deleted right after the check. Nothing is stored."
- Commit trailers on every commit: `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>` and `Claude-Session: https://claude.ai/code/session_017hEwxetgSup47PgW1p4csX`.
- Keep the existing test suite passing; update tests only where a route or wording intentionally moves.

## Review Focus

- A paper with `<script>alert(1)</script>` in its text: shown as text, never executed (Task 5 test).
- A paper with 600 paragraphs and a table: report renders, rows in body order (Task 2, Task 5 tests).
- Paragraphs with no runs (empty-run paragraphs) cannot take a Word comment: no crash, note stays in the page (Task 3 test).
- A document that already has Word comments: ours are added, theirs stay (Task 3 test).
- Result file over 3 MB: no download link, a sentence says why (Task 5 test).

---

### Task 1: Issues know their paragraph

**Files:**
- Modify: `checker.py` (the `Issue` dataclass and every `add(...)` that has a paragraph)
- Test: `test_issue_paragraphs.py`

**Interfaces:**
- Produces: `Issue(severity, rule, where, detail, fix, para: int | None = None)`; `para` is a 0-based index into `doc.paragraphs`, `None` for page-level or whole-document issues.

- [ ] **Step 1: Write failing tests** in `test_issue_paragraphs.py`: `test_every_issue_whose_where_names_a_paragraph_carries_that_index` (run `checker.check` on `samples/test_paper_flawed.docx` and the real-quirk builder paper; for each issue with `where` starting `paragraph N`, assert `para == N - 1`); `test_page_level_issues_have_no_paragraph` (Page size, Margin, "Abstract" missing, "Index terms" missing have `para is None`); `test_never_cited_reference_points_at_its_reference_paragraph`; `test_table_not_referenced_points_at_its_caption_paragraph`; `test_figure_not_referenced_points_at_its_caption_paragraph`.
- [ ] **Step 2: Run** `python -m pytest -q test_issue_paragraphs.py`. Expected: FAIL (`para` missing).
- [ ] **Step 3: Implement** the new field (default `None`) and pass `para=` at each call site that belongs to a paragraph; for "Reference never cited" and "Figure/Table not referenced" record the reference or caption paragraph index while collecting them.
- [ ] **Step 4: Run** the full suite. Expected: all pass.
- [ ] **Step 5: Commit** `git commit -m "Issues carry the paragraph they belong to"` (with trailers).

### Task 2: Document rows

**Files:**
- Create: `docview.py`
- Test: `test_docview.py`

**Interfaces:**
- Consumes: `Issue` from Task 1; `checker.classify` labels.
- Produces: `@dataclass Row(kind: str, text: str, label: str, index: int | None, issues: list[Issue])` with `kind` `"para"` or `"table"`; `build(doc, labels, issues) -> list[Row]` in body order; `page_level(issues) -> list[Issue]` (those with `para is None`).

- [ ] **Step 1: Write failing tests**: `test_rows_follow_body_order_with_tables_in_place` (paragraph, table, paragraph), `test_blank_paragraphs_are_skipped`, `test_table_row_says_rows_and_columns` (text `"Table: 2 rows x 3 columns"`), `test_paragraph_with_an_image_shows_an_image_marker`, `test_issues_attach_to_their_paragraph_row_only`, `test_page_level_returns_only_issues_without_a_paragraph`, `test_six_hundred_paragraphs_keep_order`.
- [ ] **Step 2: Run** `python -m pytest -q test_docview.py`. Expected: FAIL (no module).
- [ ] **Step 3: Implement** `Row`, `build`, `page_level` in `docview.py`: iterate `doc.element.body` children, map `w:p` elements to `doc.paragraphs` indexes, `w:tbl` to a table row; an image is any `w:drawing` or `w:pict` inside the paragraph, appended as `" [image]"`.
- [ ] **Step 4: Run** the new tests, then the full suite. Expected: pass.
- [ ] **Step 5: Commit** `git commit -m "Add document rows for the annotated view"`.

### Task 3: Word comments copy

**Files:**
- Create: `annotate.py`
- Test: `test_annotate.py`

**Interfaces:**
- Consumes: `Issue` (Task 1).
- Produces: `build(path: str, issues) -> bytes` (a .docx with one comment per issue that has a `para` and a run to attach to; author `"PaperDesk"`, initials `"PD"`; comment text `"{rule}: {detail} Fix: {fix}"`).

- [ ] **Step 1: Write failing tests**: `test_one_comment_per_anchored_issue`, `test_original_text_is_unchanged`, `test_empty_run_paragraph_gets_no_comment_and_no_crash`, `test_existing_comments_are_kept`, `test_page_level_issues_get_no_comment`, `test_upload_file_on_disk_is_not_modified` (bytes equal before and after).
- [ ] **Step 2: Run** `python -m pytest -q test_annotate.py`. Expected: FAIL.
- [ ] **Step 3: Implement** `build` with `Document(path)`, `doc.add_comment(runs=<first run>, text=..., author="PaperDesk", initials="PD")`, save to `io.BytesIO`.
- [ ] **Step 4: Run** the new tests, then the full suite. Expected: pass.
- [ ] **Step 5: Commit** `git commit -m "Add Word-comments copy of the paper"`.

### Task 4: Front page, rules page, shared layout

**Files:**
- Create: `templates/base.html`, `templates/landing.html`, `templates/rules.html`, `templates/check.html` (the current form and report, moved), `rules_view.py`
- Modify: `app.py` (routes), `templates/index.html` (removed in favour of the above), `static/style.css`
- Test: `test_site_pages.py`; update the existing tests that fetch `/` for the form to fetch `/check`

**Interfaces:**
- Produces: routes `GET /` (landing), `GET /rules`, `GET /check` (form), `POST /check` unchanged; `rules_view.describe(key: str) -> dict` with keys `name, status ("verified"|"draft"), status_text, last_verified, source, checks (list[str])`; `rules_view.NOT_CHECKED: list[str]`.

- [ ] **Step 1: Write failing tests**: `test_landing_has_headline_how_it_works_and_links` (`/` 200; links to `/rules` and `/check`; contains "never writes"), `test_rules_page_lists_every_rule_set_with_its_source_link`, `test_unverified_set_says_draft_and_never_verified`, `test_verified_set_shows_its_date` (monkeypatch `rules.RULESETS`), `test_rules_page_lists_what_is_not_checked`, `test_check_page_has_the_template_cards_and_upload` (the old GET `/` assertions moved here), `test_post_check_behaviour_unchanged` (existing tests keep passing), `test_pages_need_no_cookies` (no `Set-Cookie` header on any page).
- [ ] **Step 2: Run** `python -m pytest -q test_site_pages.py`. Expected: FAIL.
- [ ] **Step 3: Implement** `rules_view.describe` from `get_ruleset(key)` (page size, margins, font and size, heading style, table numbering, reference style, abstract range or "not checked"), `NOT_CHECKED` (two-column layout, equations, text boxes, tracked changes, LaTeX and PDF input), the three pages extending `base.html` (header nav Home, Rules, Check; footer with the privacy line), and the routes. Landing sections: headline, three-step how it works, "The rules we follow" summary linking to `/rules`, privacy, button to `/check`.
- [ ] **Step 4: Run** the full suite. Expected: pass (after moving the old `/` form tests to `/check`).
- [ ] **Step 5: Commit** `git commit -m "Add front page, rules page and shared layout"`.

### Task 5: Annotated paper view and download

**Files:**
- Modify: `app.py` (`check_upload` builds rows, page-level list, download link), `templates/check.html` (report section), `static/style.css`
- Test: `test_report_view.py`

**Interfaces:**
- Consumes: `docview.build`, `docview.page_level`, `annotate.build`, `rules_view.NOT_CHECKED`.
- Produces: report markup: `.summary` counts kept (`data-count="errors|warnings"`); panel `#page-issues` for page-level issues; `.paper` containing one `.row` per row with `.hl` on highlighted paragraphs and a `.note` beside each issue; `a#download-marked` with a `data:` href when the file is at most 3 MB; a "What we did not check" list.

- [ ] **Step 1: Write failing tests**: `test_flawed_paper_shows_highlighted_paragraph_with_note_beside_it`, `test_page_level_issues_only_in_the_page_panel`, `test_script_in_paper_text_is_escaped`, `test_table_shows_a_placeholder`, `test_download_link_decodes_to_a_docx_with_comments` (decode base64, open with python-docx, count comments), `test_download_omitted_over_three_megabytes_with_a_reason` (monkeypatch the limit or the size), `test_clean_paper_shows_no_highlights_and_the_clean_message`, `test_counts_cards_unchanged`, `test_report_says_this_is_a_text_view_not_the_page_layout`.
- [ ] **Step 2: Run** `python -m pytest -q test_report_view.py`. Expected: FAIL.
- [ ] **Step 3: Implement** the report: after `checker.check`, open the temp file once more for `docview.build` and `annotate.build` (inside the same try/finally that deletes the temp file); base64 the bytes into the `data:` URL; render rows with Jinja loops; notes link back to the paragraph anchor.
- [ ] **Step 4: Run** the full suite. Expected: pass.
- [ ] **Step 5: Commit** `git commit -m "Show the paper with highlighted problems and notes beside them"`.

### Task 6: Look, mobile, deploy files, docs

**Files:**
- Modify: `static/style.css`, `README.md`
- Create: `requirements.txt`, `Procfile`
- Test: `test_deploy_files.py`

**Interfaces:**
- Produces: `requirements.txt` listing `flask`, `python-docx`, `gunicorn` (and `anthropic`); `Procfile` with `web: gunicorn app:app`.

- [ ] **Step 1: Write failing tests**: `test_requirements_lists_what_the_app_imports` (every third-party import in `app.py`, `checker.py`, `docview.py`, `annotate.py` appears in `requirements.txt`), `test_procfile_runs_gunicorn_on_the_flask_app`.
- [ ] **Step 2: Run** `python -m pytest -q test_deploy_files.py`. Expected: FAIL.
- [ ] **Step 3: Implement** the files, the CSS for the two-cell rows (notes under the paragraph below 700 px), and update `README.md` (routes, annotated view, running with gunicorn, honest "what's verified" from the 2026-12-01 template check). Take Playwright screenshots of `/`, `/rules` and a report at 1280 px and 390 px and look at them.
- [ ] **Step 4: Run** the full suite. Expected: all pass.
- [ ] **Step 5: Commit** `git commit -m "Style the new pages and add deploy files"`.
