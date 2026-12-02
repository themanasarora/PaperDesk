import re

import pytest


@pytest.fixture
def client():
    import app as appmod
    appmod.app.config["TESTING"] = True
    return appmod.app.test_client()


@pytest.fixture
def html(client):
    return client.get("/").data.decode()


@pytest.fixture
def css(client):
    return client.get("/static/style.css").data.decode()


def demo(html):
    m = re.search(r'<div class="demo".*?<!-- /demo -->', html, re.S)
    assert m, "hero demo block missing"
    return m.group(0)


def test_hero_has_a_demo_paper_hidden_from_screen_readers_with_a_text_alternative(html):
    d = demo(html)
    assert 'aria-hidden="true"' in d
    assert 'class="sr-only"' in html and "highlighted" in html.lower()


def test_demo_marks_use_the_same_highlight_and_note_markup_as_the_real_report(html):
    d = demo(html)
    assert d.count('<mark class="hl') == 4
    assert d.count('class="note') == 4
    assert "[14]" in d and "13 references" in d


def test_demo_counter_has_a_static_fallback_number(html):
    d = demo(html)
    assert 'class="count"' in d and 'class="count-fallback"' in d


def test_front_page_loads_no_scripts_and_no_outside_resources(html):
    assert "<script" not in html.lower()
    assert not re.search(r'(src|href)="https?://', html.replace("https://link.springer.com", ""))


def test_base_styles_are_the_static_state_and_motion_is_opt_in(css):
    assert "@media(prefers-reduced-motion:no-preference)" in css.replace(" ", "")
    before, _, after = css.partition("prefers-reduced-motion")
    assert "@keyframes" not in before.split("/* ---- landing ---- */")[-1]
    assert "@keyframes" in after


def test_scroll_reveals_are_css_only_and_guarded_by_supports(css):
    assert re.search(r"@supports\s*\(animation-timeline:\s*view\(\)\)", css)
    assert "animation-timeline:view()" in css.replace(" ", "")


def test_nothing_is_hidden_outside_the_guarded_blocks(css):
    landing = css.split("/* ---- landing ---- */")[-1]
    guarded = re.split(r"@media\s*\(prefers-reduced-motion:\s*no-preference\)", landing)[0]
    assert "opacity:0" not in guarded.replace(" ", "")


def test_front_page_has_the_honest_disclaimer(html):
    t = html.lower()
    assert "not affiliated with ieee or springer" in t
    assert "no guarantee" in t


def test_front_page_still_has_core_content(html):
    assert "How it works" in html and 'href="/check"' in html and 'href="/rules"' in html
    assert "Your file is deleted right after the check and your paper is never stored." in html
