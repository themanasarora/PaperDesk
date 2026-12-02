"""Anonymous usage counts and the optional email list, kept in Postgres (Neon).

Switched on only when DATABASE_URL is set; otherwise every function here does nothing.
What is stored, and nothing more:
  events:  when, kind ('visit' or 'check'), the template key, number of errors and warnings.
  signups: when, the email the person typed into the box, template key, the wording they agreed to.
No file, file name, paper text, IP address or user agent is ever written. A database problem must never
break a page, so every function swallows errors and logs only the error type.
"""
import logging
import os
import re
import threading

import psycopg

log = logging.getLogger("paperdesk.storage")

BACKGROUND = True            # writes run on a thread so a sleeping database never slows a page; tests turn it off
CONSENT = ("Email me when PaperDesk adds new templates or checks. "
           "No other emails; I can unsubscribe by replying to any of them.")
_EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s.]+(\.[^@\s.]+)+$")
_lock = threading.Lock()
_ready = False

SCHEMA = """
create table if not exists events (
  id bigserial primary key,
  ts timestamptz not null default now(),
  kind text not null,
  template text,
  errors int,
  warns int,
  src text
);
create index if not exists events_kind_ts on events (kind, ts);
create table if not exists signups (
  id bigserial primary key,
  ts timestamptz not null default now(),
  email text not null unique,
  template text,
  consent text not null,
  src text
);
alter table events add column if not exists src text;
alter table signups add column if not exists src text;
"""


def enabled() -> bool:
    return bool(os.environ.get("DATABASE_URL"))


def _connect():
    return psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=5, autocommit=True)


def ensure_schema():
    global _ready
    if _ready:
        return
    with _lock:
        if _ready:
            return
        with _connect() as c:
            c.execute(SCHEMA)
        _ready = True


def _write_event(kind, template, errors, warns, src):
    try:
        ensure_schema()
        with _connect() as c:
            c.execute("insert into events (kind, template, errors, warns, src) values (%s, %s, %s, %s, %s)",
                      (kind, template, errors, warns, src))
    except Exception as e:
        log.warning("could not record %s: %s", kind, type(e).__name__)


def record(kind, template=None, errors=None, warns=None, src=None):
    if not enabled():
        return
    if BACKGROUND:
        threading.Thread(target=_write_event, args=(kind, template, errors, warns, src), daemon=True).start()
    else:
        _write_event(kind, template, errors, warns, src)


def add_signup(email, template=None, src=None) -> str:
    """'ok', 'duplicate', 'invalid', 'off' (no database) or 'error'."""
    if not enabled():
        return "off"
    email = (email or "").strip().lower()
    if len(email) > 254 or not _EMAIL.match(email):
        return "invalid"
    try:
        ensure_schema()
        with _connect() as c:
            row = c.execute("insert into signups (email, template, consent, src) values (%s, %s, %s, %s) "
                            "on conflict (email) do nothing returning id", (email, template, CONSENT, src)).fetchone()
        return "ok" if row else "duplicate"
    except Exception as e:
        log.warning("could not save signup: %s", type(e).__name__)
        return "error"


def stats():
    """Totals for the private stats page, or None when there is no (working) database."""
    if not enabled():
        return None
    try:
        ensure_schema()
        with _connect() as c:
            one = lambda sql: c.execute(sql).fetchone()[0]
            s = {
                "visits": one("select count(*) from events where kind='visit'"),
                "checks": one("select count(*) from events where kind='check'"),
                "clean": one("select count(*) from events where kind='check' and errors=0 and warns=0"),
                "signups": one("select count(*) from signups"),
                "visits_7d": one("select count(*) from events where kind='visit' and ts > now() - interval '7 days'"),
                "checks_7d": one("select count(*) from events where kind='check' and ts > now() - interval '7 days'"),
                "avg_errors": round(float(one("select coalesce(avg(errors), 0) from events where kind='check'")), 1),
            }
            s["by_template"] = c.execute("select coalesce(template, 'unknown'), count(*) from events "
                                         "where kind='check' group by 1 order by 2 desc, 1").fetchall()
            s["per_day"] = [(d.isoformat(), n) for d, n in c.execute(
                "select d::date, count(e.id) from generate_series(current_date - 13, current_date, '1 day') d "
                "left join events e on e.kind='check' and e.ts::date = d::date group by 1 order by 1").fetchall()]
            by = {}
            for tag, visits, checks in c.execute(
                    "select coalesce(src, '(no tag)'), count(*) filter (where kind='visit'), "
                    "count(*) filter (where kind='check') from events group by 1").fetchall():
                by[tag] = {"src": tag, "visits": visits, "checks": checks, "signups": 0}
            for tag, n in c.execute("select coalesce(src, '(no tag)'), count(*) from signups group by 1").fetchall():
                by.setdefault(tag, {"src": tag, "visits": 0, "checks": 0, "signups": 0})["signups"] = n
            s["by_source"] = sorted(by.values(), key=lambda r: (-r["visits"], r["src"]))
            s["emails"] = [{"email": e, "template": t, "ts": ts.strftime("%Y-%m-%d %H:%M")} for e, t, ts in c.execute(
                "select email, template, ts from signups order by ts desc limit 500").fetchall()]
        return s
    except Exception as e:
        log.warning("could not read stats: %s", type(e).__name__)
        return None
