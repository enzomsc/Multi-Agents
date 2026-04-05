"""Date/time helpers used by the Calendar agent."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional


def parse_natural_date(text: str) -> Optional[datetime]:
    """
    Very lightweight natural-language date parser.
    For production, replace with `dateparser` or `duckling`.
    """
    import re

    now = datetime.now(tz=timezone.utc)
    text = text.lower().strip()

    if "tomorrow" in text:
        base = now + timedelta(days=1)
    elif "today" in text:
        base = now
    elif "next monday" in text:
        days_ahead = (0 - now.weekday() + 7) % 7 or 7
        base = now + timedelta(days=days_ahead)
    elif "next" in text and (m := re.search(r"next (\w+)", text)):
        weekdays = {
            "monday": 0, "tuesday": 1, "wednesday": 2,
            "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6,
        }
        if (day := weekdays.get(m.group(1))) is not None:
            days_ahead = (day - now.weekday() + 7) % 7 or 7
            base = now + timedelta(days=days_ahead)
        else:
            base = now
    else:
        base = now

    time_match = re.search(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", text)
    if time_match:
        hour = int(time_match.group(1))
        minute = int(time_match.group(2) or 0)
        period = time_match.group(3)
        if period == "pm" and hour < 12:
            hour += 12
        elif period == "am" and hour == 12:
            hour = 0
        return base.replace(hour=hour, minute=minute, second=0, microsecond=0)

    return base.replace(hour=9, minute=0, second=0, microsecond=0)


def parse_duration_minutes(text: str) -> int:
    """Extract duration in minutes from a natural language string."""
    import re

    text = text.lower()
    hours = re.search(r"(\d+)\s*h(?:our)?", text)
    mins = re.search(r"(\d+)\s*m(?:in)?", text)

    total = 0
    if hours:
        total += int(hours.group(1)) * 60
    if mins:
        total += int(mins.group(1))
    return total or 60 