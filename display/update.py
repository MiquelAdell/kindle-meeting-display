#!/usr/bin/env python3
"""Fetch the calendars and write kindle.png for the panel. Prints counts only, never titles."""
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import calendars
import screen

HERE = Path(os.environ.get("DISPLAY_DIR", Path(__file__).parent))


def save(img, name):
    tmp = HERE / f".{name}.tmp"
    img.save(tmp, "PNG")
    os.chmod(tmp, 0o600)
    tmp.replace(HERE / name)


if __name__ == "__main__":
    now = datetime.now(ZoneInfo("Europe/Madrid"))
    if calendars.sources(HERE / "calendars.conf"):
        today, whole, tomorrow, updated, problems = calendars.load(HERE / "calendars.conf", HERE / "cache", now)
    else:
        today, whole, tomorrow, updated, problems = [], ["Sense calendaris"], None, now, ["no calendars set yet"]
    img = screen.render(today, now, updated, whole, tomorrow)
    save(img.rotate(screen.ROTATE, expand=True), "kindle.png")
    print(f"today={len(today)} all-day={len(whole)} tomorrow={'yes' if tomorrow else 'no'} updated={updated:%H:%M}")
    for p in problems:
        print("problem:", p, file=sys.stderr)
