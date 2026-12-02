"""Anonymous counts, optional email box and the private stats page.

These run against a real Postgres (TEST_DATABASE_URL, default: a local throwaway one) and skip if there is none.
"""
import io
import os

import psycopg
import pytest
from docx import Document

import app as appmod
import storage

TEST_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://postgres@127.0.0.1:55432/paperdesk_test")
KEY = "k" * 24
PRIVACY = "Your file is deleted right after the check and your paper is never stored."


def _db_up():
    try:
        psycopg.connect(TEST_URL, connect_timeout=2).close()
        return True
    except Exception:
        return False


needs_db = pytest.mark.skipif(not _db_up(), reason="no test Postgres reachable")


@pytest.fixture
def db(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", TEST_URL)
    monkeypatch.setattr(storage, "BACKGROUND", False)
    monkeypatch.setattr(storage, "_ready", False)
    storage.ensure_schema()
    with psycopg.connect(TEST_URL, autocommit=True) as c:
        c.execute("truncate events, signups restart identity")
    return TEST_URL


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(storage, "BACKGROUND", False)
    appmod.app.config["TESTING"] = True
    return appmod.app.test_client()


def rows(sql):
    with psycopg.connect(TEST_URL) as c:
        return c.execute(sql).fetchall()


def docx_bytes():
    d = Document()
    d.add_paragraph("A title")
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()


def upload(client, data=None, name="my-secret-thesis-draft.docx", ruleset="springer_lncs"):
    return client.post("/check", data={"ruleset": ruleset, "paper": (io.BytesIO(data or docx_bytes()), name)},
                       content_type="multipart/form-data")


# ---- storage on its own ----
def test_everything_is_a_noop_when_no_database_is_set(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert storage.enabled() is False
    storage.record("visit")                       # must not raise
    assert storage.add_signup("a@b.co", "springer_lncs") == "off"
    assert storage.stats() is None


def test_a_broken_database_never_raises_into_the_request(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://nobody@127.0.0.1:1/none")
    monkeypatch.setattr(storage, "BACKGROUND", False)
    monkeypatch.setattr(storage, "_ready", False)
    storage.record("visit")
    assert storage.add_signup("a@b.co", None) == "error"


@needs_db
def test_tables_hold_only_anonymous_columns(db):
    ev = {r[0] for r in rows("select column_name from information_schema.columns where table_name='events'")}
    su = {r[0] for r in rows("select column_name from information_schema.columns where table_name='signups'")}
    assert ev == {"id", "ts", "kind", "template", "errors", "warns", "src"}
    assert su == {"id", "ts", "email", "template", "consent", "src"}


@needs_db
def test_signup_validates_dedupes_and_lowercases(db):
    assert storage.add_signup("not-an-email", None) == "invalid"
    assert storage.add_signup("a b@x.co", None) == "invalid"
    assert storage.add_signup("x" * 250 + "@a.co", None) == "invalid"            # local part too long
    assert storage.add_signup("a@" + ("b" * 60 + ".") * 5 + "com", None) == "invalid"   # over 254 characters overall
    assert storage.add_signup("Ada@Uni.EDU", "springer_lncs") == "ok"
    assert storage.add_signup("ada@uni.edu", "springer_lncs") == "duplicate"
    assert rows("select email, template from signups") == [("ada@uni.edu", "springer_lncs")]
    assert "email me" in rows("select consent from signups")[0][0].lower()


@needs_db
def test_stats_totals(db):
    storage.record("visit"); storage.record("visit")
    storage.record("check", "springer_lncs", 4, 1)
    storage.record("check", "springer_lncs", 0, 0)
    storage.record("check", "ieee_conference", 2, 2)
    storage.add_signup("a@b.co", "springer_lncs")
    s = storage.stats()
    assert s["visits"] == 2 and s["checks"] == 3 and s["clean"] == 1 and s["signups"] == 1
    assert s["avg_errors"] == 2.0
    assert dict(s["by_template"]) == {"springer_lncs": 2, "ieee_conference": 1}
    assert s["emails"][0]["email"] == "a@b.co"
    assert sum(n for _d, n in s["per_day"]) == 3        # checks per day, today included


# ---- the app ----
@needs_db
def test_home_page_counts_a_visit_but_bots_do_not(db, client):
    client.get("/")
    client.get("/", headers={"User-Agent": "Googlebot/2.1"})
    client.get("/rules")
    assert rows("select kind from events") == [("visit",)]


@needs_db
def test_a_check_is_counted_with_template_and_counts_and_nothing_else(db, client):
    assert upload(client).status_code == 200
    (kind, template, errors, warns), = rows("select kind, template, errors, warns from events")
    assert (kind, template) == ("check", "springer_lncs") and errors >= 0 and warns >= 0
    dump = str(rows("select * from events")) + str(rows("select * from signups"))
    assert "my-secret-thesis-draft" not in dump and "A title" not in dump


@needs_db
def test_failed_uploads_are_not_counted(db, client):
    upload(client, data=b"not a docx", name="x.docx")
    upload(client, name="x.pdf")
    assert rows("select * from events") == []


@needs_db
def test_report_offers_the_email_box_with_the_consent_wording(db, client):
    html = upload(client).data.decode()
    assert 'action="/subscribe"' in html and 'name="email"' in html
    assert "Email me" in html and "unsubscribe" in html.lower()


def test_report_hides_the_email_box_when_nothing_can_be_stored(monkeypatch, client):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert 'action="/subscribe"' not in upload(client).data.decode()


@needs_db
def test_subscribe_stores_and_thanks(db, client):
    r = client.post("/subscribe", data={"email": "ada@uni.edu", "template": "springer_lncs"})
    assert r.status_code == 200 and "Thanks" in r.data.decode()
    assert rows("select email from signups") == [("ada@uni.edu",)]


@needs_db
def test_subscribe_bad_email_and_duplicate_are_friendly(db, client):
    bad = client.post("/subscribe", data={"email": "nope"})
    assert bad.status_code == 400 and "valid email" in bad.data.decode()
    client.post("/subscribe", data={"email": "ada@uni.edu"})
    again = client.post("/subscribe", data={"email": "ADA@uni.edu"})
    assert again.status_code == 200 and "already" in again.data.decode().lower()
    assert len(rows("select * from signups")) == 1


@needs_db
def test_subscribe_honeypot_stores_nothing(db, client):
    r = client.post("/subscribe", data={"email": "bot@x.co", "website": "http://spam"})
    assert r.status_code == 200 and rows("select * from signups") == []


@needs_db
def test_subscribe_unknown_template_is_dropped_not_stored(db, client):
    client.post("/subscribe", data={"email": "a@b.co", "template": "<script>"})
    assert rows("select template from signups") == [(None,)]


def test_stats_page_is_404_when_no_key_is_configured(monkeypatch, client):
    monkeypatch.delenv("STATS_KEY", raising=False)
    assert client.get(f"/stats/{KEY}").status_code == 404
    assert client.get("/stats/").status_code == 404


@needs_db
def test_stats_page_needs_the_exact_key(db, client, monkeypatch):
    monkeypatch.setenv("STATS_KEY", KEY)
    assert client.get("/stats/wrong").status_code == 404
    assert client.get(f"/stats/{KEY}x").status_code == 404
    assert client.get(f"/stats/{KEY}").status_code == 200


@needs_db
def test_stats_page_shows_numbers_and_emails_escaped_and_is_private(db, client, monkeypatch):
    monkeypatch.setenv("STATS_KEY", KEY)
    client.get("/"); upload(client)
    storage.add_signup("ada@uni.edu", "springer_lncs")
    with psycopg.connect(TEST_URL, autocommit=True) as c:
        c.execute("insert into signups(email, template, consent) values ('<b>x</b>@y.co', null, 'c')")
    r = client.get(f"/stats/{KEY}")
    html = r.data.decode()
    assert "ada@uni.edu" in html and "&lt;b&gt;x&lt;/b&gt;@y.co" in html and "<b>x</b>@y.co" not in html
    assert "Springer LNCS" in html or "springer_lncs" in html
    assert "no-store" in r.headers["Cache-Control"] and "noindex" in r.headers["X-Robots-Tag"]


@needs_db
def test_stats_page_without_a_database_says_so(monkeypatch, client):
    monkeypatch.setenv("STATS_KEY", KEY)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    r = client.get(f"/stats/{KEY}")
    assert r.status_code == 200 and "not connected" in r.data.decode().lower()


def test_privacy_copy_is_truthful_everywhere(client):
    for url in ("/", "/rules", "/check"):
        html = client.get(url).data.decode()
        assert PRIVACY in html and "Nothing is stored" not in html
        assert "anonymous counts" in html.lower()
    assert "no cookies" in client.get("/").data.decode().lower()


@needs_db
def test_no_cookies_are_set_by_any_page_or_action(db, client, monkeypatch):
    monkeypatch.setenv("STATS_KEY", KEY)
    for r in (client.get("/"), upload(client), client.post("/subscribe", data={"email": "a@b.co"}),
              client.get(f"/stats/{KEY}")):
        assert "Set-Cookie" not in r.headers


# ---- campaign tags (?src=...) ----
@needs_db
def test_src_tag_follows_a_visitor_from_visit_to_check_to_signup(db, client):
    client.get("/?src=reddit-phd")
    page = client.get("/check?src=reddit-phd").data.decode()
    assert 'name="src" value="reddit-phd"' in page
    report = client.post("/check", data={"ruleset": "springer_lncs", "src": "reddit-phd",
                                         "paper": (io.BytesIO(docx_bytes()), "p.docx")},
                         content_type="multipart/form-data").data.decode()
    assert 'name="src" value="reddit-phd"' in report            # the email box carries it on
    client.post("/subscribe", data={"email": "ada@uni.edu", "src": "reddit-phd"})
    assert rows("select kind, src from events order by id") == [("visit", "reddit-phd"), ("check", "reddit-phd")]
    assert rows("select email, src from signups") == [("ada@uni.edu", "reddit-phd")]


@needs_db
def test_src_tag_is_kept_on_internal_links(db, client):
    html = client.get("/?src=reddit-phd").data.decode()
    assert 'href="/check?src=reddit-phd"' in html and 'href="/rules?src=reddit-phd"' in html
    assert 'href="/check"' in client.get("/").data.decode()      # no tag, no change


@pytest.mark.parametrize("bad", ["", "A B", "x" * 25, "<script>", "a;drop", "ünï", "../x"])
@needs_db
def test_odd_src_values_are_ignored_not_stored_or_echoed(db, client, bad):
    html = client.get("/", query_string={"src": bad}).data.decode()
    assert rows("select src from events") == [(None,)]
    assert "<script>alert" not in html and 'name="src"' not in html and "?src=" not in html


@needs_db
def test_stats_page_breaks_numbers_down_by_source(db, client, monkeypatch):
    monkeypatch.setenv("STATS_KEY", KEY)
    storage.record("visit", src="reddit-phd"); storage.record("visit", src="reddit-phd"); storage.record("visit")
    storage.record("check", "springer_lncs", 1, 0, src="reddit-phd")
    storage.add_signup("a@b.co", None, src="reddit-phd")
    by = {r["src"]: r for r in storage.stats()["by_source"]}
    assert by["reddit-phd"] == {"src": "reddit-phd", "visits": 2, "checks": 1, "signups": 1}
    assert by["(no tag)"]["visits"] == 1
    html = client.get(f"/stats/{KEY}").data.decode()
    assert "reddit-phd" in html and "(no tag)" in html


@needs_db
def test_existing_tables_without_src_are_upgraded_in_place(db, monkeypatch):
    with psycopg.connect(TEST_URL, autocommit=True) as c:
        c.execute("alter table events drop column src; alter table signups drop column src")
    monkeypatch.setattr(storage, "_ready", False)
    storage.record("visit", src="x")
    assert rows("select src from events") == [("x",)]
