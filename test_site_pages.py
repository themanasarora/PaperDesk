import pytest
from markupsafe import escape

import rules
import rules_view
from rules import RULESETS, get_ruleset


@pytest.fixture
def client():
    import app as appmod
    appmod.app.config["TESTING"] = True
    return appmod.app.test_client()


def page(client, url):
    r = client.get(url)
    assert r.status_code == 200
    return r.data.decode()


def test_landing_has_headline_how_it_works_and_links(client):
    html = page(client, "/")
    assert "<h1" in html and "never writes" in html.lower()
    assert "How it works" in html
    assert 'href="/rules"' in html and 'href="/check"' in html


def test_landing_does_not_show_the_checker_form(client):
    assert 'name="paper"' not in page(client, "/")


def test_every_page_has_the_nav_and_privacy_line(client):
    for url in ("/", "/rules", "/check"):
        html = page(client, url)
        assert 'href="/rules"' in html and 'href="/check"' in html
        assert "Your file is deleted right after the check and your paper is never stored." in html


def test_rules_page_lists_every_rule_set_with_its_source_link(client):
    html = page(client, "/rules")
    for key in RULESETS:
        r = get_ruleset(key)
        assert r["name"] in html
        assert f'href="{r["source"]}"' in html


def test_unverified_set_says_draft_and_never_verified(client, monkeypatch):
    monkeypatch.setitem(rules.RULESETS, "ieee_journal", {**rules.RULESETS["ieee_journal"], "verified": False})
    d = rules_view.describe("ieee_journal")
    assert d["status"] == "draft" and "Draft" in d["status_text"] and "Verified" not in d["status_text"]


def test_verified_set_shows_its_date(client, monkeypatch):
    monkeypatch.setitem(rules.RULESETS, "ieee_journal",
                        {**rules.RULESETS["ieee_journal"], "verified": True, "last_verified": "2026-12-01"})
    d = rules_view.describe("ieee_journal")
    assert d["status"] == "verified" and "2026-12-01" in d["status_text"]
    assert "2026-12-01" in page(client, "/rules")


def test_describe_lists_what_is_checked_from_the_rule_values():
    checks = " ".join(rules_view.describe("springer_lncs")["checks"])
    assert "A4" in checks and "2.05" in checks and "Times New Roman" in checks and "10 pt" in checks


def test_not_checked_values_are_left_out_not_invented():
    assert "Abstract length" not in " ".join(rules_view.describe("springer_lncs")["checks"])   # abstract_words is None
    ieee = " ".join(rules_view.describe("ieee_conference")["checks"])
    assert "150" in ieee and "250" in ieee


def test_rules_page_lists_what_is_not_checked(client):
    html = page(client, "/rules")
    for item in rules_view.NOT_CHECKED:
        assert str(escape(item)) in html
    assert "equations" in html.lower() and "two-column" in html.lower()


def test_rules_page_never_claims_publisher_endorsement(client):
    html = page(client, "/rules").lower()
    assert "endorsed" not in html and "approved by" not in html and "official partner" not in html


def test_check_page_has_the_template_cards_and_upload(client):
    html = page(client, "/check")
    assert 'name="ruleset" value="ieee_conference_a4"' in html and 'name="paper"' in html


def test_pages_set_no_cookies(client):
    for url in ("/", "/rules", "/check"):
        assert "Set-Cookie" not in client.get(url).headers
