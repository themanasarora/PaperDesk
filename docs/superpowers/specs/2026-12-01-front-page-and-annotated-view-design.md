# Front page, rules page and annotated paper view: design

Date: 2026-12-01. Status: approved in conversation ("let's try it build it").

## Intent and why
Manas is looking for the first paying PaperDesk customers by posting online (Reddit and similar). A stranger
arrives from a post and must, within seconds, understand what PaperDesk does, believe it ("which rules?"), and
try it. Today `/` is the checker itself and the report is a plain list of problems. Two changes:

1. A front page plus a rules page that earns trust by showing exactly what is checked, against which official
   source, and when it was last verified.
2. A report that looks like a resume checker: the paper's text in reading order with problem spots highlighted
   in red and a green suggestion beside each one.

## Goals
- `/` front page, `/rules` rules page, `/check` the checker (GET form, POST report), existing POST behaviour kept.
- The rules page is generated from `rules/*.py` (name, `verified`, `last_verified`, `source`, values), so it can
  never claim more than the code knows. Unverified sets are labelled "Draft".
- Report page: summary counts, a page-level panel (margins, page size, no abstract...), the paper view with
  highlighted paragraphs and notes beside them, a "what we did not check" list, and a download of the user's own
  .docx with the same notes as Word comments.
- Works with JavaScript off. No cookies, no analytics, nothing stored.

## Non-goals and anti-goals
- No in-browser editor, no auto-fix (the editor was considered and rejected: see Approaches). A "fix formatting
  for me" download is a later feature.
- Not an exact picture of the Word page. Two columns show as one flow; equations, images and tables show as
  placeholders. The page says so. Anti-goal: a view that looks broken or implies it is the real layout.
- Never claim publisher endorsement. Never claim more verification than `verified` says.

## Approaches considered
- A. Return the user's file with problems as Word comments. Cheap, keeps their formatting. Chosen as the download.
- B. Read-only annotated view in the browser. Chosen as the main result (the look Manas asked for).
- C. Full in-browser Word editor. Rejected: needs a heavy hosted engine (cost) and risks corrupting two-column
  layout and equations, the very thing the product promises to protect.
- D. "Fix it for me" for formatting-only problems. Later, built on A.

## Design
- `Issue` gains `para: int | None` (0-based index into `doc.paragraphs`). Set wherever the problem belongs to a
  paragraph (including the reference or caption paragraph for "never cited" and "not referenced"); `None` means
  page-level or whole-document and goes to the top panel. `where` text stays for the Markdown report.
- `docview.build(doc, labels, issues)` returns rows in body order: paragraph rows (text, label, issues),
  table placeholder rows ("Table: R rows x C columns"), and image markers inside paragraph text. Blank paragraphs
  are skipped. All text is rendered through Jinja autoescape; user text is never treated as HTML.
- Each row is a two-cell grid: paragraph on the left, notes on the right; below 700 px the notes sit under the
  paragraph. A highlighted paragraph has an anchor id and its note links back to it.
- `annotate.build(path, issues)` copies the upload in memory, adds one Word comment per issue to the first run of
  its paragraph (author "PaperDesk"), and returns bytes. Embedded in the report as a `data:` link when at most
  3 MB, so the server stores nothing; larger files omit the download and say why. Paragraphs with no runs get no
  comment (the note stays in the page).
- Rules page lists, per rule set: name, "Verified against the official template on DATE" or "Draft rules",
  source link, and the values it checks (page size, margins, font and size, heading style, table numbering,
  reference style, abstract range). A fixed "not checked yet" list: two-column layout, equations, text boxes,
  tracked changes, LaTeX and PDF input.
- Privacy copy (kept): the file is deleted right after the check; nothing is stored.
- Deployment is a separate step after the build: `requirements.txt`, a production server command, README
  notes. It needs Manas's hosting account.

## Left to the builder
Visual styling within the existing indigo theme; exact wording of notes beyond each issue's existing `detail`
and `fix`; the mobile layout details.

## Test focus
Every issue with a paragraph lands on that paragraph's row; page-level issues never appear in the paper view;
HTML in a paper's text is escaped; tables and images show placeholders; the commented .docx opens with python-docx
and carries one comment per anchored issue; the rules page never shows "Verified" for an unverified set; old
routes and flows keep working; JavaScript-off pages work.
