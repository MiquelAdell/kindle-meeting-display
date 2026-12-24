"""Read today's events from secret iCal links. Never logs or raises with a link in it."""
import gzip
import os
import re
import time
import urllib.request
from collections import namedtuple
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import unquote

import icalendar
import recurring_ical_events

# Fail quickly when the network drops, instead of 20 s per lookup. This process only.
os.environ.setdefault("RES_OPTIONS", "timeout:2 attempts:1")

Event = namedtuple("Event", "start end title place cal uid")
Source = namedtuple("Source", "cal url name")


def sources(conf):
    """Lines of: work|personal [any name] https://..."""
    out = []
    for n, line in enumerate(Path(conf).read_text().splitlines(), 1):
        words = line.split()
        if not words or words[0].startswith("#"):
            continue
        cal = words[0].lower()
        if cal not in ("work", "personal") or not words[-1].startswith("https://"):
            raise ValueError(f"calendars.conf line {n}: expected 'work' or 'personal' first and an https link last")
        out.append(Source(cal, words[-1], f"line{n}"))
    return out


def fetch(src, cache, tries=3, max_age=540):
    """(ics text, time fetched, problem). Reuses a copy under 9 min old, or any copy if offline."""
    copy, why = Path(cache) / f"{src.name}.ics", ""
    if copy.exists() and 0 <= time.time() - copy.stat().st_mtime < max_age and copy.stat().st_mtime > Path(cache).parent.joinpath("calendars.conf").stat().st_mtime:
        return copy.read_text(), copy.stat().st_mtime, ""
    for i in range(tries):
        try:
            req = urllib.request.Request(src.url, headers={"Accept-Encoding": "gzip", "User-Agent": "kindle-display (gzip)"})
            with urllib.request.urlopen(req, timeout=12) as res:
                raw = res.read()
                raw = gzip.decompress(raw) if res.headers.get("Content-Encoding") == "gzip" else raw
            body = raw.decode("utf-8", "replace")
            if not body.startswith("BEGIN:VCALENDAR"):
                raise ValueError("not a calendar")
            tmp = copy.with_suffix(".tmp")
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                f.write(body)
            tmp.replace(copy)
            return body, time.time(), ""
        except Exception as e:
            why = f"{src.name} ({src.cal}): {type(e).__name__} {getattr(e, 'code', '')}".strip()
            time.sleep(1 + i)
    if copy.exists():
        return copy.read_text(), copy.stat().st_mtime, why + ", using saved copy"
    return None, None, why + ", no saved copy"


def relevant(ics, day, margin=3):
    """Drop events that cannot touch the days around `day`, before the slow parsing.

    Works on plain text and keeps anything it is unsure about.
    """
    lo = (day - timedelta(days=margin)).strftime("%Y%m%d")
    hi = (day + timedelta(days=margin)).strftime("%Y%m%d")

    def first(name, block):
        m = re.search(rf"^{name}[^:\r\n]*:(\d{{8}})", block, re.M)
        return m[1] if m else None

    def keep(block):
        start = first("DTSTART", block)
        if start is None:
            return True
        moved = first("RECURRENCE-ID", block)
        if moved:
            return "RANGE=" in block or lo <= moved <= hi or (start <= hi and (first("DTEND", block) or hi) >= lo)
        if start > hi:
            return False
        if re.search(r"^(RRULE|RDATE)", block, re.M):
            until = re.search(r"^RRULE[^\r\n]*UNTIL=(\d{8})", block, re.M)
            return not until or until[1] >= lo or "\nRDATE" in block
        end = first("DTEND", block)
        return (end or start) >= lo or (end is None and "\nDURATION" in block)

    head, *blocks = re.split(r"(?m)^(?=BEGIN:VEVENT)", ics)
    if not blocks:
        return ics
    last, sep, tail = blocks[-1].partition("END:VEVENT")
    blocks[-1] = last + sep + "\r\n"
    return head + "".join(b for b in blocks if keep(b)) + tail.lstrip("\r\n")


def owner(url):
    m = re.search(r"/ical/([^/]+)/", url)
    return unquote(m[1]).lower() if m else ""


def declined(ev, me):
    people = ev.get("ATTENDEE", [])
    for a in people if isinstance(people, list) else [people]:
        if str(a).lower().replace("mailto:", "") == me:
            return str(a.params.get("PARTSTAT", "")).upper() == "DECLINED"
    return False


def place(ev):
    where = str(ev.get("LOCATION", "")).strip()
    blob = " ".join(str(ev.get(k, "")) for k in ("LOCATION", "X-GOOGLE-CONFERENCE", "DESCRIPTION"))
    if where and "://" not in where:
        return re.split(r"[,\n]", where)[0].strip()
    for pat, name in ((r"meet\.google\.com", "Google Meet"), (r"zoom\.us", "Zoom"), (r"teams\.(microsoft|live)\.com", "Teams")):
        if re.search(pat, blob):
            return name
    return ""


def day_events(cal, src, day, tz):
    """(timed events clipped to the day, all-day titles)."""
    start = datetime(day.year, day.month, day.day, tzinfo=tz)
    nxt = day + timedelta(days=1)
    stop = datetime(nxt.year, nxt.month, nxt.day, tzinfo=tz)
    timed, whole = [], []
    for ev in recurring_ical_events.of(cal).between(start, stop):
        if str(ev.get("STATUS", "")).upper() == "CANCELLED" or declined(ev, owner(src.url)):
            continue
        a, title = ev["DTSTART"].dt, str(ev.get("SUMMARY", "")).strip()
        if not isinstance(a, datetime):
            whole.append(title)
            continue
        b = ev["DTEND"].dt if "DTEND" in ev else a + (ev["DURATION"].dt if "DURATION" in ev else timedelta(0))
        a, b = (t.replace(tzinfo=tz) if t.tzinfo is None else t.astimezone(tz) for t in (a, b))
        if b <= start or a >= stop or b <= a:
            continue
        if a <= start and b >= stop:
            whole.append(title)
            continue
        timed.append(Event(max(a, start), min(b, stop), title, place(ev), src.cal, str(ev.get("UID", ""))))
    return timed, whole


def merge(events):
    """Sorted, with an invitation that sits in several calendars shown once (work wins)."""
    seen = {}
    for e in sorted(events, key=lambda e: e.cal != "work"):
        seen.setdefault((e.uid or e.title, e.start), e)
    return sorted(seen.values(), key=lambda e: (e.start, e.end))


def load(conf, cache, now):
    """(today, all-day titles, first event tomorrow, oldest fetch time, problems)."""
    srcs = sources(conf)
    Path(cache).mkdir(mode=0o700, exist_ok=True)
    with ThreadPoolExecutor(max(len(srcs), 1)) as pool:
        got = list(pool.map(lambda s: fetch(s, cache), srcs))
    today, tomorrow, whole, stamps, problems = [], [], [], [], []
    for src, (ics, stamp, why) in zip(srcs, got):
        if why:
            problems.append(why)
        if ics is None:
            continue
        stamps.append(stamp)
        cal = icalendar.Calendar.from_ical(relevant(ics, now.date()))
        t, w = day_events(cal, src, now.date(), now.tzinfo)
        today += t
        whole += w
        tomorrow += day_events(cal, src, now.date() + timedelta(days=1), now.tzinfo)[0]
    if not stamps:
        raise RuntimeError("no calendar could be read: " + "; ".join(problems))
    tomorrow = merge(tomorrow)
    updated = datetime.fromtimestamp(min(stamps), now.tzinfo)
    return merge(today), list(dict.fromkeys(filter(None, whole))), tomorrow[0] if tomorrow else None, updated, problems
