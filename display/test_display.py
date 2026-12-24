import unittest
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import calendars as c
import screen as s

TZ = ZoneInfo("Europe/Madrid")
WORK = c.Source("work", "https://x/ical/me%40example.com/private-1/basic.ics", "line1")
HOME = c.Source("personal", "https://x/ical/abc%40group/private-1/basic.ics", "line2")
DAY = date(2027, 1, 12)


def ics(*events):
    return "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:t\r\n" + "".join(
        "BEGIN:VEVENT\r\nDTSTAMP:20270101T000000Z\r\n" + "\r\n".join(e.split("|")) + "\r\nEND:VEVENT\r\n" for e in events) + "END:VCALENDAR\r\n"


def got(src, *events, day=DAY):
    full = c.day_events(c.icalendar.Calendar.from_ical(ics(*events)), src, day, TZ)
    timed, whole = c.day_events(c.icalendar.Calendar.from_ical(c.relevant(ics(*events), day)), src, day, TZ)
    assert (timed, whole) == full, "skipping old events changed the result"
    return [(f"{e.start:%H:%M}", f"{e.end:%H:%M}", e.title, e.place) for e in c.merge(timed)], whole


def at(h, m=0):
    return datetime(2027, 1, 12, h, m, tzinfo=TZ)


def ev(a, b, title="x", cal="work"):
    return c.Event(a, b, title, "", cal, title)


class Calendars(unittest.TestCase):
    def test_utc_converted_to_madrid(self):
        self.assertEqual(got(WORK, "UID:1|DTSTART:20270112T083000Z|DTEND:20270112T090000Z|SUMMARY:A")[0], [("09:30", "10:00", "A", "")])

    def test_weekly_with_moved_and_removed(self):
        base = "UID:1|DTSTART;TZID=Europe/Madrid:20270105T100000|DTEND;TZID=Europe/Madrid:20270105T103000|RRULE:FREQ=WEEKLY|SUMMARY:W"
        moved = "UID:1|RECURRENCE-ID;TZID=Europe/Madrid:20270112T100000|DTSTART;TZID=Europe/Madrid:20270112T150000|DTEND;TZID=Europe/Madrid:20270112T153000|SUMMARY:W"
        self.assertEqual(got(WORK, base)[0], [("10:00", "10:30", "W", "")])
        self.assertEqual(got(WORK, base, moved)[0], [("15:00", "15:30", "W", "")])
        self.assertEqual(got(WORK, base + "|EXDATE;TZID=Europe/Madrid:20270112T100000")[0], [])

    def test_summer_time_keeps_local_hour(self):
        base = "UID:1|DTSTART;TZID=Europe/Madrid:20270105T100000|DTEND;TZID=Europe/Madrid:20270105T103000|RRULE:FREQ=WEEKLY|SUMMARY:W"
        self.assertEqual(got(WORK, base, day=date(2027, 7, 13))[0], [("10:00", "10:30", "W", "")])

    def test_cancelled_and_declined_hidden(self):
        t = "UID:1|DTSTART:20270112T083000Z|DTEND:20270112T090000Z|SUMMARY:A|"
        self.assertEqual(got(WORK, t + "STATUS:CANCELLED")[0], [])
        self.assertEqual(got(WORK, t + "ATTENDEE;PARTSTAT=DECLINED:mailto:me@example.com")[0], [])
        self.assertEqual(len(got(WORK, t + "ATTENDEE;PARTSTAT=DECLINED:mailto:other@example.com")[0]), 1)

    def test_all_day_and_past_midnight(self):
        self.assertEqual(got(HOME, "UID:1|DTSTART;VALUE=DATE:20270112|DTEND;VALUE=DATE:20270113|SUMMARY:Holiday"), ([], ["Holiday"]))
        self.assertEqual(got(HOME, "UID:1|DTSTART:20270112T210000Z|DTEND:20270113T010000Z|SUMMARY:P")[0], [("22:00", "00:00", "P", "")])

    def test_moved_from_far_away_and_old_events_skipped(self):
        base = "UID:1|DTSTART;TZID=Europe/Madrid:20260105T100000|DTEND;TZID=Europe/Madrid:20260105T103000|RRULE:FREQ=MONTHLY|SUMMARY:M"
        far = "UID:1|RECURRENCE-ID;TZID=Europe/Madrid:20270205T100000|DTSTART;TZID=Europe/Madrid:20270112T170000|DTEND;TZID=Europe/Madrid:20270112T173000|SUMMARY:M"
        old = "UID:2|DTSTART:20200112T083000Z|DTEND:20200112T090000Z|SUMMARY:Old"
        ended = "UID:3|DTSTART:20200107T083000Z|DTEND:20200107T090000Z|RRULE:FREQ=WEEKLY;UNTIL=20210101T000000Z|SUMMARY:Ended"
        long = "UID:4|DTSTART;VALUE=DATE:20261220|DTEND;VALUE=DATE:20270201|SUMMARY:Leave"
        self.assertEqual(got(WORK, base, far, old, ended, long), ([("17:00", "17:30", "M", "")], ["Leave"]))
        small = c.relevant(ics(base, far, old, ended, long), DAY)
        self.assertEqual([small.count(x) for x in ("SUMMARY:M", "Old", "Ended", "Leave", "END:VCALENDAR")], [2, 0, 0, 1, 1])

    def test_place(self):
        t = "UID:1|DTSTART:20270112T083000Z|DTEND:20270112T090000Z|SUMMARY:A|"
        self.assertEqual(got(WORK, t + "X-GOOGLE-CONFERENCE:https://meet.google.com/abc")[0][0][3], "Google Meet")
        self.assertEqual(got(WORK, t + "LOCATION:Main Street 12\\, Town")[0][0][3], "Main Street 12")

    def test_same_invitation_shown_once(self):
        a = ev(at(9), at(10), "A", "personal")
        self.assertEqual([e.cal for e in c.merge([a, a._replace(cal="work")])], ["work"])


class Screen(unittest.TestCase):
    def test_pick(self):
        a, b = ev(at(9), at(10), "a"), ev(at(10), at(11), "b")
        self.assertEqual(s.pick([a, b], at(9, 30))[0].title, "a")
        self.assertEqual(s.pick([a, b], at(9, 52))[0].title, "b")
        self.assertEqual(s.pick([a, b], at(11)), (None, []))

    def test_lanes(self):
        a, b, d = ev(at(9), at(11), "a"), ev(at(10), at(12), "b"), ev(at(12), at(13), "d")
        self.assertEqual([(e.title, i, n) for e, i, n in s.lanes([a, b, d])], [("a", 0, 2), ("b", 1, 2), ("d", 0, 1)])

    def test_catalan(self):
        self.assertEqual([s.ca_date(datetime(2027, m, 12)) for m in (1, 4, 8, 10)],
                         ["Dimarts 12 de gener", "Dilluns 12 d’abril", "Dijous 12 d’agost", "Dimarts 12 d’octubre"])
        self.assertEqual([s.ca_until(at(h)) for h in (1, 15)], ["fins a la 01:00", "fins a les 15:00"])
        self.assertEqual([s.ca_left(m) for m in (1, 40, 80, 150)], ["queda 1 min", "queden 40 min", "queda 1 h 20", "queden 2 h 30"])

    def test_clean(self):
        self.assertEqual(s.clean("🎉 Reunió  d’equip ñ"), "Reunió d’equip ñ")

    def test_renders_awkward_days(self):
        late = [ev(at(6), at(7), "🎉"), ev(at(22), at(22) + timedelta(hours=2), "Supercalifragilisticexpialidocious" * 2)]
        busy = [ev(at(9 + i // 2), at(11 + i // 2), f"M{i}", "personal") for i in range(9)]
        for events in ([], late, busy):
            for h in (0, 9, 23):
                self.assertEqual(s.render(events, at(h), at(h), ["All day thing"], late[0]).size, (800, 600))


if __name__ == "__main__":
    unittest.main()
