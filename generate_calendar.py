
import os
import json
import urllib.request
import urllib.parse
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from pathlib import Path

LONDON = ZoneInfo("Europe/London")
UTC = timezone.utc
API_KEY = os.environ["LPT_API_KEY"]
API_URL = "https://www.londonprayertimes.com/api/times/"

today = datetime.now(LONDON).date()
first_day = today - timedelta(days=7)
last_day = today + timedelta(days=30)

data = {}

# Retrieve each required month.
month = first_day.replace(day=1)

while month <= last_day + timedelta(days=1):
    params = urllib.parse.urlencode({
        "format": "json",
        "key": API_KEY,
        "year": month.year,
        "month": month.month,
        "24hours": "true",
        "city": "london"
    })

    try:
        with urllib.request.urlopen(
            API_URL + "?" + params, timeout=30
        ) as response:
            result = json.load(response)

        data.update(result["times"])
    except Exception:
        raise SystemExit(
            f"Could not retrieve prayer data for "
            f"{month:%Y-%m}. Previous calendar retained."
        ) from None

    month = (
        month.replace(day=28) + timedelta(days=4)
    ).replace(day=1)


def prayer_time(day, field):
    value = data[day.isoformat()][field]
    clock = datetime.strptime(value, "%H:%M").time()
    return datetime.combine(
        day, clock, tzinfo=LONDON
    ).astimezone(UTC)


def ical_time(value):
    return value.astimezone(UTC).strftime(
        "%Y%m%dT%H%M%SZ"
    )


stamp = ical_time(datetime.now(UTC))

lines = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//Personal ELM Salah Calendar//EN",
    "CALSCALE:GREGORIAN",
    "METHOD:PUBLISH",
    "X-WR-CALNAME:ELM Salah Windows",
    "X-WR-TIMEZONE:Europe/London",
    "X-PUBLISHED-TTL:PT24H"
]


def add_event(day, name, start, end):
    if end <= start:
        raise ValueError(
            f"Invalid prayer window: {day} {name}"
        )

    uid = f"{day}-{name.lower()}@elm-salah-calendar"

    lines.extend([
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{stamp}",
        f"DTSTART:{ical_time(start)}",
        f"DTEND:{ical_time(end)}",
        f"SUMMARY:{name} | Salah",
        "DESCRIPTION:ELM times via London Prayer Times.",
        "URL:https://www.londonprayertimes.com/",
        "TRANSP:TRANSPARENT",
        "STATUS:CONFIRMED",
        "BEGIN:VALARM",
        "TRIGGER:PT0M",
        "ACTION:DISPLAY",
        f"DESCRIPTION:Time for {name}",
        "END:VALARM",
        "END:VEVENT"
    ])


day = first_day

while day <= last_day:
    fajr = prayer_time(day, "fajr")
    sunrise = prayer_time(day, "sunrise")
    dhuhr = prayer_time(day, "dhuhr")
    asr = prayer_time(day, "asr_2")
    maghrib = prayer_time(day, "magrib")
    isha = prayer_time(day, "isha")

    next_fajr = prayer_time(
        day + timedelta(days=1), "fajr"
    )

    if isha < maghrib:
        isha += timedelta(days=1)

    midnight = maghrib + (
        next_fajr - maghrib
    ) / 2

    if not (
        fajr < sunrise < dhuhr < asr
        < maghrib < isha < next_fajr
    ):
        raise ValueError(
            f"Unexpected prayer time order on {day}"
        )

    add_event(day, "Fajr", fajr, sunrise)
    add_event(day, "Dhuhr", dhuhr, asr)
    add_event(day, "Asr", asr, maghrib)
    add_event(day, "Maghrib", maghrib, isha)
    add_event(day, "Isha", isha, midnight)

    if day == today:
        print("Today's prayer windows:")
        for name, start, end in [
            ("Fajr", fajr, sunrise),
            ("Dhuhr", dhuhr, asr),
            ("Asr", asr, maghrib),
            ("Maghrib", maghrib, isha),
            ("Isha", isha, midnight)
        ]:
            print(
                name,
                start.astimezone(LONDON).strftime("%H:%M"),
                "-",
                end.astimezone(LONDON).strftime("%H:%M")
            )

    day += timedelta(days=1)

lines.append("END:VCALENDAR")

Path("salah.ics").write_bytes(
    ("\r\n".join(lines) + "\r\n").encode("utf-8")
)

print("Salah calendar generated successfully.")
