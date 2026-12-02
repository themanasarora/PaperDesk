# PaperDesk (prototype)

Pre-submission checker for research manuscripts. Reports formatting, structure and
citation problems. Never writes or rewrites the author's content.

## Run
    pip install python-docx flask anthropic
    python3 app.py            # open http://127.0.0.1:5000
    python3 checker.py samples/test_paper_flawed.docx      # command line
    python3 test_app.py       # automated checks of the app

## Files
- rules/         one rule file per template (ieee_conference, ieee_journal, springer_lncs); see "Choosing a template"
- checker.py     reads .docx, finds problems
- suggest.py     optional wording suggestions (needs ANTHROPIC_API_KEY); language only,
                 dropped if numbers, [n] citations or capitalised terms change
- app.py         upload page + report page; temp files deleted right after the check
- make_sample.py builds the clean and flawed test papers

## Known limits
- Rules marked Verified were compared with the official Word template (see "What is verified"); Draft ones were not.
- .docx only (no LaTeX, no PDF). Two-column layout, equations, text boxes and tracked
  changes are not checked.
- Wording suggestions were not tested against the live API in this build.
- Add a privacy note and terms before real users upload unpublished manuscripts.

## Choosing a template
The upload page has a Template dropdown. Each entry is a file in `rules/` listed in `rules/__init__.py`.
To add one: copy a rule file, change the values, and register it in `RULESETS`.
Every rule file has `verified`, `source` (official URL) and `last_verified` (ISO date). While `verified` is False,
reports show "Unverified draft rules"; after 180 days without re-verifying they show a stale-rules warning.
Command line: `python3 checker.py paper.docx --ruleset springer_lncs`.

### What is verified (checked 2026-12-01 against the official Word templates)
- Springer LNCS: A4, margins 52 mm top/bottom and 44 mm sides, Times New Roman 10 pt, numeric headings, Arabic table numbers.
  Verified. Abstract range is deliberately NOT checked (the template's own sample says "15-250 words", a typo).
- IEEE conference, US Letter and A4: page, margins (A4 body 0.75/1.0/0.62/0.62 in; its title block uses a smaller top margin, so the
  section holding most of the paper is read), 10 pt Times, Roman headings, "TABLE I", "Fig. 1". Still Draft only because the
  150-250 word abstract range is a common convention, not in the template.
- IEEE journal: Draft, no official Word template has been compared yet.
A value of `None` means "not checked", never "guess".

## Pages
- `/` front page, `/rules` what is checked per template (generated from `rules/`, so it cannot claim more than the code knows),
  `/check` the checker. The report shows the paper's text with problems highlighted in red and a green note beside each, plus a
  download of the user's own .docx with the same notes as Word comments. The download is built in memory and sent inside the
  page, so nothing is stored; it is skipped above 3 MB.
- The paper view is a text view, not the Word page layout.

## Deploy
    pip install -r requirements.txt
    gunicorn app:app --bind 0.0.0.0:8000 --workers 2 --timeout 60      # or use the Procfile on Render/Railway
Set `ANTHROPIC_API_KEY` only if wording suggestions should be on. Files over 10 MB are refused by the app. Put a free
host in front for HTTPS (Render and Railway both do this).

### Custom option
Choose "Custom" and upload the journal's own blank template (.docx). `template_rules.rules_from_template()` reads its page
size, margins and body font/size, and the paper is checked against those only (plus citation/reference consistency).
This is the most reliable way to get exact layout numbers for any journal, including the unchecked ones above.

## Look and feel

The page is one Jinja template (`templates/index.html`) with `static/style.css` and a small `static/app.js` for the step rail. With JavaScript off, every step stays visible and the form still posts to `/check`. The check logic does not depend on the page; `test_frontend.py` covers the page itself.

## Anonymous stats and the optional email list

Off by default. Set these on the server (on Render: Environment tab) to switch it on:

- `DATABASE_URL`: a Postgres connection string (Neon's free plan works; use the pooled string with `sslmode=require`).
- `STATS_KEY`: a long random string. Your private stats page is then at `/stats/<STATS_KEY>`. If it is unset the page does not exist.

What is stored: when, a front-page view or a check, the template key, the number of errors and warnings.
If a person types their email into the box after a report, that email plus the wording they agreed to.
Never stored: the file, its name, any paper text, IP addresses, user agents, cookies. Tables are created on first use.
Tests need a Postgres (`TEST_DATABASE_URL`, default `postgresql://postgres@127.0.0.1:55432/paperdesk_test`) and skip without one.

### Tracking where people come from

Give each place its own link: `/?src=reddit-phd`, `/?src=reddit-gradschool`, `/?src=friend-whatsapp` (lowercase letters, digits and dashes, up to 24 characters; anything else is ignored).
The tag rides along links and forms (no cookies) and is stored with the view, the check and the email, so the stats page can show views, checks and emails per source.
