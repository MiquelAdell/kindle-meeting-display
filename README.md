# Kindle meeting display

Turns a jailbroken Kindle 4 (non-touch, 600x800) into a desk display that shows your next
meeting and the rest of the day, drawn like a 1984 Macintosh. The interface is in Catalan.

![Sample screen with made-up meetings](display/sample.png)

## How it works

1. A Home Assistant add-on reads your calendars from their secret iCal links and draws a
   black and white picture every 5 minutes, from 06:00 to midnight.
2. The Kindle runs a script every minute. Every 5 minutes it fetches the picture over SSH, with a
   key that can only read that picture, and shows it with `eips`.
3. In the other minutes it only repairs the top 60 rows, where the Kindle draws its status bar.

### Avoiding the e-ink flash

A full refresh flashes the whole panel. A partial one does not, but leaves traces that build up.
Tests on one Kindle 4 showed traces after 24 partial refreshes of any kind, almost none after 6, and
traces after a single one where a fine grey pattern had been covered. So the script uses partial
refreshes, and a full one only:

- after 6 partial refreshes, or
- when something covered more than the status bar area, such as the Home screen.

`/tmp/display/draws` on the Kindle logs each refresh.

## Files

| Path | What it is |
|---|---|
| `display/kindle-tick.sh` | Script that runs on the Kindle |
| `display/calendars.py` | Reads today's events from the iCal links |
| `display/screen.py` | Draws the screen |
| `display/update.py` | Fetches the calendars and saves the picture |
| `display/sample.py` | Draws sample screens with made-up meetings |
| `display/make_glyphs.py` | Makes `glyphs.json` from the Geneva font on a Mac |
| `addon/` | The Home Assistant add-on; `build.sh` collects its files |

## Setup

You need a jailbroken Kindle 4 with SSH access and Home Assistant with local add-ons.

1. Run `addon/build.sh <absolute path of an empty folder>` and copy the result to
   `/addons/kindle_display` on Home Assistant. Install the add-on.
2. On the Kindle, create `/var/local/display/` with:
   - `tick.sh`: a copy of `display/kindle-tick.sh`, made executable
   - `key`: a Dropbear private key
   - `pi.conf`: `HOST=display@<Home Assistant address>` and `PORT=2233`
   - `.ssh/known_hosts`: the add-on's host key, printed in its log
3. In the add-on's options, enter the Kindle's public key and each calendar's secret iCal link,
   marked `work` or `personal`. Then restart the add-on.
4. Add this line to `/etc/crontab/root` on the Kindle and restart cron:

   ```
   * * * * * /var/local/display/tick.sh
   ```

To pause the display, create `/var/local/display/OFF`. Delete it to resume.

Anyone with a secret iCal link can read that calendar, so keep the links out of this repository.

The time zone is Europe/Madrid, set in `addon/Dockerfile` and `display/update.py`.

## Tests

```bash
cd display
uv run --with icalendar --with recurring-ical-events --with pillow --python 3.13 python -m unittest test_display
```

## Licence

The code is under the [MIT licence](LICENSE). It does not cover the lettering in
`display/glyphs.json`, which is traced from Apple's Geneva font.
