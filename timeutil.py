"""
Time helpers.  Everything is shown in America/Chicago (CST/CDT) except the
UTC clock in the top right corner of the workstation.
"""

from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    CHICAGO = ZoneInfo("America/Chicago")
except Exception:                                   # pragma: no cover
    CHICAGO = timezone(timedelta(hours=-6))

UTC = timezone.utc

_WORDS = ["one", "two", "three", "four", "five", "six", "seven", "eight",
          "nine", "ten", "eleven", "twelve", "thirteen", "fourteen",
          "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
_TENS = {2: "twenty", 3: "thirty", 4: "forty", 5: "fifty"}


def central_time():
    """Now, in America/Chicago."""
    return datetime.now(CHICAGO)


def utc_time():
    return datetime.now(UTC)


def to_central(dt):
    """Convert an aware datetime to Chicago; naive is assumed already local."""
    if dt is None:
        return central_time()
    if dt.tzinfo is None:
        return dt.replace(tzinfo=CHICAGO)
    return dt.astimezone(CHICAGO)


def utc_stamp(dt=None):
    """Year-Month-Day HH:MM:SS UTC - the clock in the top right corner."""
    return (dt or utc_time()).astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")


def zulu(dt=None):
    return (dt or utc_time()).astimezone(UTC).strftime("%d%H%MZ")


def jjjhhmm(dt=None):
    return (dt or utc_time()).astimezone(UTC).strftime("%j%H%M")


def tz_abbr(dt=None):
    """CST or CDT (zoneinfo gives the right one for the date)."""
    dt = to_central(dt)
    name = dt.tzname() or ""
    return "CDT" if name in ("CDT", "UTC-05:00") else "CST"


def fmt_time(dt=None):
    """'3:37 PM CDT'."""
    dt = to_central(dt)
    return f"{dt.strftime('%I:%M %p').lstrip('0')} {tz_abbr(dt)}"


def fmt_time_utc(dt=None):
    dt = (dt or utc_time()).astimezone(UTC)
    return dt.strftime("%H:%M UTC")


def fmt_date(dt=None):
    dt = to_central(dt)
    return dt.strftime("%A, %B %d, %Y").replace(" 0", " ")


def fmt_stamp(dt=None):
    dt = to_central(dt)
    return f"{dt.strftime('%m/%d/%Y').replace('/0', '/')} {dt.strftime('%I:%M %p').lstrip('0')}"


def fmt_product_time(dt=None):
    """'337 PM CST Sun Dec 01 2026' - the AWIPS product time line."""
    dt = to_central(dt)
    return (f"{dt.strftime('%I%M').lstrip('0')} {dt.strftime('%p')} "
            f"{tz_abbr(dt)} {dt.strftime('%a %b %d %Y')}")


def speakable_time(dt=None):
    """'three thirty seven PM' - what VoiceText Paul reads."""
    dt = to_central(dt)
    hour = dt.hour % 12 or 12
    minute = dt.minute
    if minute == 0:
        mins = "o'clock"
    elif minute < 10:
        mins = f"oh {_WORDS[minute - 1]}"
    elif minute < 20:
        mins = _WORDS[minute - 1]
    else:
        mins = _TENS[minute // 10] + ("" if minute % 10 == 0
                                      else f" {_WORDS[minute % 10 - 1]}")
    return f"{_WORDS[hour - 1]} {mins} {dt.strftime('%p')}"


def speakable_minutes(minutes):
    """'forty five minutes' for a duration."""
    minutes = int(minutes)
    if minutes < 20:
        return f"{_WORDS[minutes - 1]} minutes" if minutes != 1 else "one minute"
    tens, ones = divmod(minutes, 10)
    if ones == 0:
        return f"{_TENS[tens]} minutes"
    return f"{_TENS[tens]} {_WORDS[ones - 1]} minutes"


def parse_hhmm(text, base=None):
    """Parse '337 PM', '1537', '3:37 PM' into a Chicago datetime today."""
    base = to_central(base)
    text = (text or "").strip().upper().replace("CST", "").replace("CDT", "").strip()
    if not text:
        raise ValueError("empty time")
    pm = text.endswith("PM")
    am = text.endswith("AM")
    core = text.replace("PM", "").replace("AM", "").strip().replace(":", "")
    if len(core) == 3:
        hour, minute = int(core[0]), int(core[1:])
    elif len(core) == 4:
        hour, minute = int(core[:2]), int(core[2:])
    else:
        raise ValueError(f"bad time {text!r}")
    if pm and hour < 12:
        hour += 12
    if am and hour == 12:
        hour = 0
    return base.replace(hour=hour % 24, minute=minute, second=0, microsecond=0)


def add_minutes(dt, minutes):
    return to_central(dt) + timedelta(minutes=int(minutes))


def countdown(target):
    """'in 42 min' style countdown to an aware datetime."""
    if target is None:
        return ""
    delta = to_central(target) - central_time()
    total = int(delta.total_seconds() // 60)
    if total < 0:
        return f"expired {abs(total)} min ago"
    if total < 60:
        return f"in {total} min"
    hours, mins = divmod(total, 60)
    return f"in {hours}h {mins:02d}m"
