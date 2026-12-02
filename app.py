"""PaperDesk web app: upload a .docx, get a check report.

Run:  python3 app.py     (then open http://127.0.0.1:5000)
The uploaded file is read from a temporary file that is deleted right after the
check. The paper is never stored and its text is never logged. If DATABASE_URL is set,
storage.py keeps anonymous counts and, only when a person asks, their email.
"""
import base64
import datetime
import hmac
import os
import re
import tempfile
import zipfile

from flask import Flask, abort, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge

import annotate
import checker
import docview
import numbering
import rules_view
import storage
import suggest
import template_rules
from rules import DEFAULT, RULESETS, get_ruleset, rules_notice

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10 MB

DOWNLOAD_LIMIT = 3 * 1024 * 1024   # the marked-up copy travels inside the page, so keep it small

CUSTOM = "custom"
CUSTOM_LABEL = "Custom (read rules from the journal's template)"


def render(report=None, error=None, status=200, ruleset=DEFAULT, rules=None):
    if rules is None:
        rules = ({"name": "Custom template", "verified": True,
                  "last_verified": datetime.date.today().isoformat()}
                 if ruleset == CUSTOM else get_ruleset(ruleset))
    return render_template(
        "check.html", report=report, error=error, ai=suggest.available(), rules=rules["name"],
        notice=rules_notice(rules), current=ruleset,
        rulesets=[(k, get_ruleset(k)["name"]) for k in RULESETS] + [(CUSTOM, CUSTOM_LABEL)]), status


def is_zip(f) -> bool:
    head = f.stream.read(4)
    f.stream.seek(0)
    return head == b"PK\x03\x04"  # .docx is a zip file


def rules_from_upload(tpl):
    """Rules read from an uploaded template; the temporary copy is always deleted."""
    tmp = tempfile.NamedTemporaryFile(suffix=".docx", delete=False)
    try:
        tpl.save(tmp)
        tmp.close()
        name = "Custom template (" + os.path.basename(tpl.filename)[:60] + ")"
        return template_rules.rules_from_template(tmp.name, name=name)
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass


@app.errorhandler(413)
def too_large(_e):
    return render(error="File is larger than 10 MB.", status=413)


STRICT_MESSAGE = ("This file uses Word's \"Strict Open XML\" format, which this checker cannot read. "
                  "In Word choose File > Save As > Word Document (*.docx) and upload the new file.")


def is_strict_open_xml(path: str) -> bool:
    try:
        with zipfile.ZipFile(path) as z:
            return b"purl.oclc.org/ooxml" in z.read("_rels/.rels")
    except Exception:
        return False


def build_view(path, rules, issues) -> dict:
    """Rows for the annotated paper view and the marked-up download; nothing is kept on the server."""
    from docx import Document
    doc = Document(path)
    labels = checker.classify(doc.paragraphs, rules, numbering.rendered_labels(doc))
    view = {"rows": docview.build(doc, labels, issues), "page_issues": docview.page_level(issues),
            "download": None, "download_note": None, "not_checked": rules_view.NOT_CHECKED}
    try:
        marked = annotate.build(path, issues)
    except Exception:
        marked = None
    if marked is None:
        view["download_note"] = "The marked-up copy could not be made for this file."
    elif len(marked) > DOWNLOAD_LIMIT:
        view["download_note"] = "The marked-up copy is too large to offer here; use the notes on this page."
    else:
        view["download"] = ("data:application/vnd.openxmlformats-officedocument.wordprocessingml.document;base64,"
                            + base64.b64encode(marked).decode("ascii"))
    return view


BOT_WORDS = ("bot", "crawl", "spider", "slurp", "monitor", "uptime", "health", "curl", "python-requests", "headless")


@app.context_processor
def storage_context():
    src = current_src()
    return {"store_on": storage.enabled(), "consent": storage.CONSENT, "src": src,
            "with_src": lambda path: f"{path}?src={src}" if src else path}


_SRC = re.compile(r"[a-z0-9-]{1,24}")


def clean_src(value):
    """A campaign tag such as 'reddit-phd' from ?src=. Anything else is ignored."""
    return value if value and _SRC.fullmatch(value) else None


def current_src():
    try:
        return clean_src(request.values.get("src"))
    except RequestEntityTooLarge:          # body too big to read: fall back to the address bar
        return clean_src(request.args.get("src"))


def is_bot(user_agent: str) -> bool:
    ua = (user_agent or "").lower()
    return not ua or any(w in ua for w in BOT_WORDS)


@app.get("/")
def landing():
    if not is_bot(request.headers.get("User-Agent")):
        storage.record("visit", src=current_src())
    return render_template("landing.html", sets=rules_view.describe_all(RULESETS))


@app.get("/rules")
def rules_page():
    return render_template("rules.html", sets=rules_view.describe_all(RULESETS), not_checked=rules_view.NOT_CHECKED)


@app.get("/check")
def check_form():
    return render()


@app.post("/check")
def check_upload():
    key = request.form.get("ruleset") or DEFAULT
    if key not in RULESETS and key != CUSTOM:
        return render(error="Unknown template.", status=400)
    if key == CUSTOM:
        tpl = request.files.get("template")
        if not tpl or not tpl.filename:
            return render(error="Custom needs a template .docx.", status=400, ruleset=key)
        if not tpl.filename.lower().endswith(".docx") or not is_zip(tpl):
            return render(error="The template file does not look like a valid .docx.", status=400, ruleset=key)
        try:
            rules = rules_from_upload(tpl)
        except Exception:
            return render(error="Could not read the template. Try re-saving it as .docx from Word.",
                          status=400, ruleset=key)
    else:
        rules = get_ruleset(key)
    f = request.files.get("paper")
    if not f or not f.filename:
        return render(error="Please choose a .docx file.", status=400, ruleset=key)
    if not f.filename.lower().endswith(".docx"):
        return render(error="Only Word .docx files are supported.", status=400, ruleset=key)
    if not is_zip(f):
        return render(error="That file does not look like a valid .docx.", status=400, ruleset=key)

    tmp = tempfile.NamedTemporaryFile(suffix=".docx", delete=False)
    try:
        f.save(tmp)
        tmp.close()
        try:
            issues = checker.check(tmp.name, rules)
            view = build_view(tmp.name, rules, issues)
            wording = []
            if request.form.get("wording") and suggest.available():
                from docx import Document
                doc = Document(tmp.name)
                labels = checker.classify(doc.paragraphs, rules, numbering.rendered_labels(doc))
                body = [(i + 1, p.text.strip()) for i, (p, l) in enumerate(zip(doc.paragraphs, labels))
                        if l == "body" and len(p.text.split()) >= 15]
                try:
                    wording = suggest.suggest(body)
                except Exception:
                    wording = []  # suggestions are optional; the check result still shows
        except Exception:
            if is_strict_open_xml(tmp.name):
                return render(error=STRICT_MESSAGE, status=400, ruleset=key)
            return render(error="Could not read this document. Try re-saving it as .docx from Word.",
                          status=400, ruleset=key)
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass

    storage.record("check", key, sum(x.severity == "ERROR" for x in issues),
                   sum(x.severity == "WARN" for x in issues), src=current_src())
    report = {
        "errors": [x for x in issues if x.severity == "ERROR"],
        "warns": [x for x in issues if x.severity == "WARN"],
        "suggestions": wording,
        **view,
    }
    return render(report=report, ruleset=key, rules=rules)


SUBSCRIBE_REPLIES = {
    "ok": (200, "Thanks. You're on the list.", "We'll only email you about new templates and checks."),
    "duplicate": (200, "You're already on the list.", "Nothing more to do."),
    "invalid": (400, "Please enter a valid email address.", "Go back and try again."),
    "off": (200, "Sign-ups are not open right now.", "Please try again later."),
    "error": (503, "We could not save that right now.", "Please try again in a few minutes."),
}


@app.post("/subscribe")
def subscribe():
    template = request.form.get("template")
    template = template if template in RULESETS or template == CUSTOM else None
    if request.form.get("website"):          # hidden field only bots fill in: pretend it worked, store nothing
        result = "ok"
    else:
        result = storage.add_signup(request.form.get("email"), template, current_src())
    status, title, detail = SUBSCRIBE_REPLIES[result]
    return render_template("subscribed.html", title=title, detail=detail), status


@app.get("/stats/<key>")
def stats_page(key):
    secret = os.environ.get("STATS_KEY", "")
    if not secret or not hmac.compare_digest(key.encode(), secret.encode()):
        abort(404)
    names = {k: get_ruleset(k)["name"] for k in RULESETS}
    resp = app.make_response(render_template("stats.html", s=storage.stats(), names=names))
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["X-Robots-Tag"] = "noindex, nofollow"
    return resp


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
