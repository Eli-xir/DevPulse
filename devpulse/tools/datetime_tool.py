"""Date and time tool: current date, time and weekday for any IANA time zone."""

from __future__ import annotations

import calendar
import os
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DEFAULT_TIMEZONE = "UTC"

# Friendly names people actually type, mapped to IANA zones.
_ALIASES = {
    "pkt": "Asia/Karachi",
    "pakistan": "Asia/Karachi",
    "karachi": "Asia/Karachi",
    "islamabad": "Asia/Karachi",
    "lahore": "Asia/Karachi",
    "ist": "Asia/Kolkata",
    "india": "Asia/Kolkata",
    "gmt": "Etc/GMT",
    "utc": "UTC",
    "est": "America/New_York",
    "new york": "America/New_York",
    "pst": "America/Los_Angeles",
    "california": "America/Los_Angeles",
    "london": "Europe/London",
    "uk": "Europe/London",
    "dubai": "Asia/Dubai",
    "uae": "Asia/Dubai",
    "tokyo": "Asia/Tokyo",
    "japan": "Asia/Tokyo",
    "sydney": "Australia/Sydney",
}


def _resolve_zone(timezone: str | None) -> ZoneInfo:
    name = (timezone or os.getenv("DEVPULSE_TIMEZONE") or DEFAULT_TIMEZONE).strip()
    name = _ALIASES.get(name.lower(), name)
    return ZoneInfo(name)


def get_datetime(timezone: str | None = None, now: datetime | None = None) -> dict:
    """Return the current date/time details in the given time zone.

    ``now`` exists only so tests can pin the clock.
    """
    try:
        tz = _resolve_zone(timezone)
    except (ZoneInfoNotFoundError, ValueError):
        return {
            "error": f"Unknown time zone '{timezone}'. Use an IANA name such as "
            "'Asia/Karachi', 'Europe/London' or 'America/New_York'."
        }

    current = now.astimezone(tz) if now else datetime.now(tz)
    days_in_month = calendar.monthrange(current.year, current.month)[1]

    return {
        "timezone": str(tz),
        "iso": current.isoformat(timespec="seconds"),
        "date": current.strftime("%Y-%m-%d"),
        "time": current.strftime("%H:%M:%S"),
        "weekday": current.strftime("%A"),
        "utc_offset": current.strftime("%z"),
        "year": current.year,
        "month": current.month,
        "month_name": current.strftime("%B"),
        "day_of_month": current.day,
        "days_in_month": days_in_month,
    }


SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_datetime",
        "description": (
            "Get the current date, time and weekday for any time zone. Also returns "
            "day_of_month and days_in_month, which you can pass to the calculator to work "
            "out how many days are left in the month."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "timezone": {
                    "type": "string",
                    "description": (
                        "IANA time zone like 'Asia/Karachi' or 'Europe/London', or a common "
                        "name like 'Pakistan' or 'UTC'. Defaults to the user's configured zone."
                    ),
                }
            },
            "required": [],
        },
    },
}

run = get_datetime
