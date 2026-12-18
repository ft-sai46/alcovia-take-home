"""Date and time helpers. All data is Asia/Kolkata (IST); input may arrive in any offset."""
import re
from datetime import date, datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))

_ISO = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})"
    r"(?:[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?)?"
    r"\s*(Z|[+-]\d{2}(?::?\d{2})?)?$"
)
_DMY = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")


class MissingTime(ValueError):
    """A date with no time of day."""


class MissingTimezone(ValueError):
    """A date and time with no UTC offset."""


def _offset(text):
    if text == "Z":
        return timezone.utc
    sign = 1 if text[0] == "+" else -1
    digits = text[1:].replace(":", "")
    hours, minutes = int(digits[:2]), int(digits[2:4] or 0)
    return timezone(sign * timedelta(hours=hours, minutes=minutes))


def parse_datetime(text):
    """Parse an ISO-8601 timestamp that carries an offset. Raises a ValueError subclass otherwise."""
    m = _ISO.match((text or "").strip())
    if not m:
        raise ValueError("not an ISO-8601 date-time")
    y, mo, d, hh, mm, ss, tz = m.groups()
    if hh is None:
        raise MissingTime("date has no time of day")
    if tz is None:
        raise MissingTimezone("date-time has no UTC offset")
    return datetime(int(y), int(mo), int(d), int(hh), int(mm), int(ss or 0), tzinfo=_offset(tz))


def parse_date(text):
    """Parse YYYY-MM-DD (strict) into a date."""
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", (text or "").strip())
    if not m:
        raise ValueError("expected YYYY-MM-DD")
    return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))


def normalise_log_date(text):
    """Progress logs mix YYYY-MM-DD and DD/MM/YYYY. Return YYYY-MM-DD, or None if unreadable."""
    text = (text or "").strip()
    try:
        return parse_date(text).isoformat()
    except ValueError:
        pass
    m = _DMY.match(text)
    if m:
        try:
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat()
        except ValueError:
            return None
    return None


def iso_ist(dt):
    return dt.astimezone(IST).isoformat()
