"""Draw the 1984 Macintosh next-meeting screen: 400x300 1-bit, doubled to 800x600."""
import json
import unicodedata
from datetime import timedelta
from pathlib import Path
from PIL import Image, ImageDraw

W, H = 400, 300
ROTATE = 90  # charging port on the left; use 270 for the right
GLYPHS = {int(k): v for k, v in json.loads(Path(__file__).with_name("glyphs.json").read_text()).items()}
SOON = timedelta(minutes=10)


def clean(s):
    """Keep what the lettering can draw: drops emoji, simplifies the rest."""
    known = GLYPHS[12]
    out = "".join(c if c in known else unicodedata.normalize("NFKD", c)[0] for c in s if c)
    return " ".join("".join(c for c in out if c in known or c.isspace()).split())


def advance(c, size, bold):
    return GLYPHS[size][c][0] + bold + (c == "j")


def width(s, size=12, bold=False, k=1):
    return sum(advance(c, size, bold) for c in s) * k


def text(img, xy, s, size=12, bold=False, k=1, anchor="l", ink=0):
    total = width(s, size, bold)
    m = Image.new("1", (total + 4, size * 2), 0)
    x = 1
    for c in s:
        for dx, dy in GLYPHS[size][c][1]:
            for b in range(bold + 1):
                px = x + dx + b - (c == "j")
                if 0 <= px < m.width:
                    m.putpixel((px, dy), 1)
        x += advance(c, size, bold)
    m = m.resize((m.width * k, m.height * k), Image.NEAREST)
    x0 = xy[0] - {"l": 0, "m": total * k // 2, "r": total * k}[anchor] - k
    img.paste(ink, (int(x0), int(xy[1])), m)


def fit(s, w, **kw):
    if width(s, **kw) <= w:
        return s
    while s and width(s + "…", **kw) > w:
        s = s[:-1]
    return s.rstrip() + "…"


def wrap2(s, w, **kw):
    first, words = [], s.split()
    while words and width(" ".join(first + words[:1]), **kw) <= w:
        first.append(words.pop(0))
    if not first:
        return [fit(s, w, **kw)]
    return [" ".join(first)] + ([fit(" ".join(words), w, **kw)] if words else [])


def pattern(img, box, cal):
    """Diagonal lines = work, dots = personal."""
    x0, y0, x1, y1 = map(int, box)
    x1 = max(x1, x0 + 2)
    px = img.load()
    for y in range(y0, y1):
        for x in range(x0, x1):
            on = (x + y) % 4 == 0 if cal == "work" else (x % 4, y % 4) in ((0, 0), (2, 2))
            px[x, y] = 0 if on else 1
    ImageDraw.Draw(img).rectangle((x0, y0, x1, y1), outline=0)


def window(img, box, title):
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = box
    d.rectangle((x0 + 2, y0 + 2, x1 + 2, y1 + 2), fill=0)
    d.rectangle(box, fill=1, outline=0)
    for i in range(6):
        d.line((x0 + 2, y0 + 4 + i * 2, x1 - 2, y0 + 4 + i * 2), fill=0)
    d.line((x0, y0 + 18, x1, y0 + 18), fill=0)
    d.rectangle((x0 + 7, y0 + 3, x0 + 19, y0 + 15), fill=1)
    d.rectangle((x0 + 8, y0 + 4, x0 + 18, y0 + 14), outline=0)
    w, cx = width(title, bold=True), (x0 + x1) // 2
    d.rectangle((cx - w // 2 - 5, y0 + 2, cx + w // 2 + 5, y0 + 16), fill=1)
    text(img, (cx, y0 + 1), title, bold=True, anchor="m")


def compact_mac(img, x, y):
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((x, y, x + 60, y + 72), 4, fill=1, outline=0, width=2)
    d.rounded_rectangle((x + 8, y + 8, x + 52, y + 42), 3, outline=0, width=2)
    for ex in (x + 22, x + 37):
        d.rectangle((ex, y + 17, ex + 1, y + 21), fill=0)
    d.line((x + 30, y + 18, x + 30, y + 26, x + 28, y + 26), fill=0)
    d.line((x + 22, y + 30, x + 25, y + 33, x + 34, y + 33, x + 37, y + 30), fill=0)
    d.line((x + 32, y + 54, x + 50, y + 54), fill=0, width=2)
    d.rectangle((x + 4, y + 72, x + 56, y + 78), fill=1, outline=0, width=2)


DAYS = "Dilluns Dimarts Dimecres Dijous Divendres Dissabte Diumenge".split()
MONTHS = "gener febrer març abril maig juny juliol agost setembre octubre novembre desembre".split()


def ca_date(t):
    month = MONTHS[t.month - 1]
    return f"{DAYS[t.weekday()]} {t.day} " + (f"d’{month}" if month[0] in "ao" else f"de {month}")


def ca_until(t):
    return f"fins a {'la' if t.hour == 1 else 'les'} {t:%H:%M}"


def ca_left(minutes):
    one = minutes == 1 or 60 <= minutes < 120
    return f"{'queda' if one else 'queden'} {human(minutes)}"


def human(minutes):
    return f"{minutes} min" if minutes < 60 else f"{minutes // 60} h {minutes % 60:02d}"


def pick(events, now):
    """(main event, the rest). A meeting about to start beats the one running."""
    up = [e for e in events if e.end > now]
    if not up:
        return None, []
    running = [e for e in up if e.start <= now]
    coming = [e for e in up if e.start > now]
    if running and not (coming and coming[0].start - now <= SOON):
        main = max(running, key=lambda e: e.start)
    else:
        main = coming[0]
    return main, [e for e in up if e is not main]


def lanes(events):
    """[(event, lane, lanes in its cluster)] so overlapping meetings share the height."""
    out, cluster, ends = [], [], []
    def flush():
        out.extend((e, lane, len(ends)) for e, lane in cluster)
    for e in sorted(events, key=lambda e: (e.start, e.end)):
        if ends and e.start >= max(ends):
            flush()
            cluster, ends = [], []
        lane = next((i for i, t in enumerate(ends) if t <= e.start), len(ends))
        ends[lane:lane + 1] = [e.end]
        cluster.append((e, lane))
    flush()
    return out


def render(events, now, updated, all_day=(), tomorrow=None):
    img = Image.new("1", (W, H), 1)
    d = ImageDraw.Draw(img)
    px = img.load()
    for y in range(18, H):
        for x in range(W):
            px[x, y] = (x + y) % 2
    d.line((0, 18, W, 18), fill=0)
    date = ca_date(now)
    stamp = f"actualitzat {updated:%H:%M}" if updated.date() == now.date() else f"actualitzat {updated.day}/{updated.month}"
    text(img, (12, 1), date, bold=True)
    text(img, (W - 12, 1), stamp, anchor="r")
    if all_day:
        x0 = 12 + width(date, bold=True) + 14
        text(img, (x0, 1), fit("• " + clean(all_day[0]), W - 26 - width(stamp) - x0))

    main, later = pick(events, now)
    running = main is not None and main.start <= now
    window(img, (12, 28, 250, 198), "Ara" if running else "Propera cita" if main else "Tot fet")
    if main:
        title = clean(main.title) or "Ocupat"
        text(img, (22, 44), f"{main.start:%H:%M}", size=16, bold=True, k=4)
        if width(title, bold=True, k=2) <= 216:
            text(img, (24, 113), title, bold=True, k=2)
        else:
            for i, line in enumerate(wrap2(title, 216, size=14, bold=True)):
                text(img, (24, 114 + i * 16), line, size=14, bold=True)
        pattern(img, (24, 152, 38, 166), main.cal)
        place, until = clean(main.place), ca_until(main.end)
        if place:
            until = ", " + until
            text(img, (44, 150), fit(place, 196 - width(until)) + until)
        else:
            text(img, (44, 150), until)
        span = (main.end - main.start).total_seconds() / 60 if running else 60
        left = int(-(-((main.end if running else main.start) - now).total_seconds() // 60))
        label = ca_left(left) if running else f"d’aquí a {human(left)}"
        bar = 242 - width(label, bold=True) - 8 - 24
        d.rectangle((24, 175, 24 + bar, 187), outline=0)
        fill = int(bar * (1 - min(left / max(span, 1), 1)))
        if fill > 1:
            pattern(img, (24, 175, 24 + fill, 187), "work")
        text(img, (242, 172), label, bold=True, anchor="r")
    else:
        compact_mac(img, 100, 54)
        text(img, (131, 142), "Avui ja no tens res més", bold=True, anchor="m")
        if tomorrow:
            line = f"Demà {tomorrow.start:%H:%M}, {clean(tomorrow.title) or 'Ocupat'}"
            text(img, (131, 166), fit(line, 218), anchor="m")

    window(img, (262, 28, 386, 198), "Més tard")
    shown = later[:3] if len(later) <= 3 else later[:2]
    for i, e in enumerate(shown):
        y = 51 + i * 49
        pattern(img, (270, y + 1, 284, y + 15), e.cal)
        clash = main and e.start < main.end and main.start < e.end
        label = f"{e.start:%H:%M}"
        if clash:  # white on black: overlaps the main meeting
            d.rectangle((287, y - 1, 292 + width(label, 14, True), y + 14), fill=0)
        text(img, (290, y - 3), label, size=14, bold=True, ink=1 if clash else 0)
        text(img, (270, y + 15), fit(clean(e.title) or "Ocupat", 110))
        text(img, (270, y + 29), fit(clean(e.place) or ca_until(e.end), 110))
    if len(later) > 3:
        text(img, (324, 160), f"i {len(later) - 2} més", bold=True, anchor="m")
    if not later:
        text(img, (324, 104), "Res més", anchor="m")

    window(img, (12, 210, 386, 288), "Avui")
    x0, x1 = 28, 370
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    hour = lambda t: (t.replace(tzinfo=None) - midnight.replace(tzinfo=None)).total_seconds() / 3600
    lo = min([8] + [int(hour(e.start)) // 2 * 2 for e in events])
    hi = max([20] + [-(-hour(e.end) // 2) * 2 for e in events])
    pos = lambda h: x0 + (x1 - x0) * min(max((h - lo) / (hi - lo), 0), 1)
    for e, lane, n in lanes(events):
        h = 22 / n
        pattern(img, (pos(hour(e.start)), 243 + lane * h, pos(hour(e.end)) - 1, 243 + (lane + 1) * h), e.cal)
    d.line((x0, 265, x1, 265), fill=0)
    for h in range(int(lo), int(hi) + 1, 2):
        text(img, (pos(h), 268), str(h), size=10, anchor="m")
    n = int(pos(hour(now)))
    d.polygon(((n - 4, 234), (n + 4, 234), (n, 239)), fill=0)
    return img.convert("L").resize((W * 2, H * 2), Image.NEAREST)
