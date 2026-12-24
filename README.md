# Kindle meeting display

Turns a jailbroken Kindle 4 (non-touch, 600x800) into a desk display that shows your next
meeting and the rest of the day, drawn like a 1984 Macintosh. The interface is in Catalan.

![Render of the display in its case on a desk](housing/case-render.jpg)

*A computer render from the case files, with made-up meetings. The case has not been printed yet.*

## Which Kindle

Built for one model, and tested only on it:

| | |
|---|---|
| Model | Kindle 4 non-touch, silver (2011), D01100 |
| Firmware | 4.1.3, jailbroken, with NiLuJe's USBNetwork for SSH |
| Screen | 600x800, 16 greys |

Other Kindles have not been tried. The picture size, the status bar position, the `eips` and
`/dev/fb0` handling and the refresh limits are all specific to this one. The case fits its dimensions
and buttons, but has not been printed yet.

## How it works

![Sample screen with made-up meetings](display/sample.png)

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
| `housing/` | 3D-printable case |

## Setup

You need the [Kindle above](#which-kindle), jailbroken and with SSH access, and Home Assistant with local
add-ons on a 64-bit ARM machine (`aarch64`), such as a Raspberry Pi.

1. Run `addon/build.sh <absolute path of an empty folder>` and copy the result to
   `/addons/kindle_display` on Home Assistant. Install the add-on.
2. On the Kindle, create `/var/local/display/` with:
   - `tick.sh`: a copy of `display/kindle-tick.sh`, made executable
   - `key`: a Dropbear private key
   - `pi.conf`: `HOST=display@<Home Assistant address>` and `PORT=2233`
   - `.ssh/known_hosts`: the add-on's host key, printed in its log
3. In the add-on's options, enter the Kindle's public key and your calendars (see
   [Adding calendars](#adding-calendars)). Then restart the add-on.
4. Add this line to `/etc/crontab/root` on the Kindle and restart cron:

   ```
   * * * * * /var/local/display/tick.sh
   ```

To pause the display, create `/var/local/display/OFF`. Delete it to resume.

## Adding calendars

The display reads calendars through their secret iCal links. For Google Calendar:

1. On a computer, open Google Calendar's settings and choose the calendar in the left column.
2. Under "Integrate calendar", copy the "Secret address in iCal format". If a work account does not
   show it, its administrator may have turned it off.
3. In Home Assistant, open the add-on's configuration and add an entry under `calendars`:

   ```yaml
   calendars:
     - type: work
       url: https://calendar.google.com/calendar/ical/.../basic.ics
     - type: personal
       url: https://calendar.google.com/calendar/ical/.../basic.ics
   ```

4. Save and restart the add-on. Its log shows how many events it found, never their titles.

`type` sets the pattern: diagonal lines for `work`, dots for `personal`. You can add several of each. An
event that is in more than one calendar appears once. Cancelled events are left out, and so are
invitations you declined.

Other calendar services should work if they offer an `https` iCal link, but only Google Calendar has
been used. Google can take hours to update these links, so a last-minute meeting may not appear in time.

**Keep the links secret:** anyone with one can read that calendar. Never commit them. If one leaks, press
"Reset" beside it in Google Calendar and enter the new link in the add-on.

The time zone is Europe/Madrid, set in `addon/Dockerfile` and `display/update.py`.

## Case

`housing/` has a two-part case styled after an early Mac. It hides everything but the screen and holds the
Kindle sideways, with the charging port on the left. It is about 192 x 140 x 72 mm.

| File | Part |
|---|---|
| `kindle4-housing-shell.stl` | Front and body |
| `kindle4-housing-cover.stl` | Clip-on rear cover |

It is meant for PLA, with 3 walls and 20% infill. **It has not been printed yet.** The window position was
measured from a photo and may be off by about 0.7 mm, so print the first 5 mm of the shell and check it
against your Kindle before printing the rest.

## Tests

```bash
cd display
uv run --with icalendar --with recurring-ical-events --with pillow --python 3.13 python -m unittest test_display
```

## Licence

The code and the case are under the [MIT licence](LICENSE). It does not cover the lettering in
`display/glyphs.json`, which is traced from Apple's Geneva font.
