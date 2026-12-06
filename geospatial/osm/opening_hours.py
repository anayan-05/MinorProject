"""Conservative evaluator for OpenStreetMap `opening_hours` strings in Asia/Kolkata."""

from __future__ import annotations

import datetime as dt
import re
from typing import Any
from zoneinfo import ZoneInfo

KOLKATA_TZ = ZoneInfo("Asia/Kolkata")
SOURCE_NAME = "osm_opening_hours"

VALID_STATUSES = ("reported_open", "reported_closed", "unknown")

# Weekday indices matching Python's datetime.weekday() (Mo=0 .. Su=6)
DAY_ALIASES: dict[str, int] = {
    "mo": 0,
    "mon": 0,
    "monday": 0,
    "tu": 1,
    "tue": 1,
    "tues": 1,
    "tuesday": 1,
    "we": 2,
    "wed": 2,
    "wednesday": 2,
    "th": 3,
    "thu": 3,
    "thur": 3,
    "thurs": 3,
    "thursday": 3,
    "fr": 4,
    "fri": 4,
    "friday": 4,
    "sa": 5,
    "sat": 5,
    "saturday": 5,
    "su": 6,
    "sun": 6,
    "sunday": 6,
}

_TIME_RANGE_RE = re.compile(r"^(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})$")
_DAY_SPEC_RE = re.compile(r"^[A-Za-z,\-\s]+$")


def _make_result(status: str, reason: str, evaluated_at: str) -> dict[str, Any]:
    if status not in VALID_STATUSES:
        raise ValueError(f"Invalid status: {status}")
    return {
        "status": status,
        "reason": reason,
        "evaluated_at": evaluated_at,
        "source": SOURCE_NAME,
        "is_live_confirmation": False,
    }


def _parse_minutes(hour_str: str, minute_str: str, allow_24: bool = False) -> int | None:
    hour = int(hour_str)
    minute = int(minute_str)
    if minute < 0 or minute > 59:
        return None
    if hour == 24 and minute == 0 and allow_24:
        return 24 * 60
    if hour < 0 or hour > 23:
        return None
    return hour * 60 + minute


def _parse_days(day_expr: str) -> set[int] | None:
    """Parse a comma-separated day/range expression (e.g. 'Mo-Fr', 'Tu-Su', 'Mo,We,Fr')."""
    days: set[int] = set()
    for part in day_expr.split(","):
        token = part.strip()
        if not token:
            return None
        if "-" in token:
            pieces = [p.strip().lower() for p in token.split("-")]
            if len(pieces) != 2 or pieces[0] not in DAY_ALIASES or pieces[1] not in DAY_ALIASES:
                return None
            start_d = DAY_ALIASES[pieces[0]]
            end_d = DAY_ALIASES[pieces[1]]
            d = start_d
            while True:
                days.add(d)
                if d == end_d:
                    break
                d = (d + 1) % 7
        else:
            key = token.lower()
            if key not in DAY_ALIASES:
                return None
            days.add(DAY_ALIASES[key])
    return days if days else None


def _parse_time_ranges(time_expr: str) -> list[tuple[int, int]] | None:
    """Parse comma-separated HH:MM-HH:MM intervals; returns None if malformed or ambiguous."""
    ranges: list[tuple[int, int]] = []
    for part in time_expr.split(","):
        token = part.strip()
        if not token:
            return None
        match = _TIME_RANGE_RE.match(token)
        if not match:
            return None
        start_min = _parse_minutes(match.group(1), match.group(2), allow_24=False)
        end_min = _parse_minutes(match.group(3), match.group(4), allow_24=True)
        if start_min is None or end_min is None:
            return None
        if start_min == end_min:
            # Ambiguous zero-length range (e.g. 00:00-00:00 or 10:00-10:00)
            return None
        if end_min == 0 and start_min > 0:
            # e.g. 08:00-00:00 means 08:00 to 24:00 (midnight at end of day)
            end_min = 24 * 60
        ranges.append((start_min, end_min))
    return ranges if ranges else None


def _normalize_schedule(raw: str) -> str:
    text = raw.strip()
    # Strip trailing timezone annotation like "(IST)" safely
    text = re.sub(r"\(\s*IST\s*\)$", "", text, flags=re.IGNORECASE).strip()
    return text


def _parse_clause(clause: str) -> tuple[set[int], list[tuple[int, int]], bool] | None:
    """Parse a single semicolon-delimited clause into (days, intervals, is_off)."""
    clause = clause.strip()
    if not clause:
        return None

    # Check if clause starts with a day specification followed by whitespace and time/off
    # e.g. "Mo-Fr 10:00-19:00", "We off", "10:00 - 19:30"
    if re.match(r"^\d{1,2}:\d{2}", clause):
        days = set(range(7))
        rest = clause
    else:
        parts = clause.split(None, 1)
        if len(parts) != 2:
            return None
        day_part, rest = parts[0].strip(), parts[1].strip()
        if not _DAY_SPEC_RE.match(day_part):
            return None
        parsed_days = _parse_days(day_part)
        if parsed_days is None:
            return None
        days = parsed_days

    if rest.lower() == "off":
        return days, [], True

    intervals = _parse_time_ranges(rest)
    if intervals is None:
        return None
    return days, intervals, False


def evaluate_opening_hours(
    opening_hours: str | None,
    eta: dt.datetime,
) -> dict[str, Any]:
    """Evaluate an OSM `opening_hours` string at a timezone-aware ETA in Asia/Kolkata.

    Returns a dict with keys: `status`, `reason`, `evaluated_at`, `source`,
    and `is_live_confirmation` (always False). Rejects naive `eta` datetimes.
    """
    if not isinstance(eta, dt.datetime) or eta.tzinfo is None or eta.utcoffset() is None:
        raise ValueError("eta must be a timezone-aware datetime.")

    local_eta = eta.astimezone(KOLKATA_TZ)
    evaluated_at = local_eta.isoformat()

    if opening_hours is None or not isinstance(opening_hours, str) or not opening_hours.strip():
        return _make_result(
            "unknown",
            "Missing or blank OSM opening_hours schedule.",
            evaluated_at,
        )

    normalized = _normalize_schedule(opening_hours)
    if normalized == "24/7":
        return _make_result(
            "reported_open",
            "OSM schedule is 24/7.",
            evaluated_at,
        )

    # Conservative handling for Public Holiday (PH) rules without a holiday calendar
    if re.search(r"\bPH\b", normalized, flags=re.IGNORECASE):
        return _make_result(
            "unknown",
            "Schedule includes public-holiday (PH) rules and no holiday calendar is configured.",
            evaluated_at,
        )

    # Parse all semicolon-separated clauses upfront; if any clause is unsupported/malformed,
    # return unknown rather than risking a false closed result.
    clauses: list[tuple[set[int], list[tuple[int, int]], bool]] = []
    for raw_clause in normalized.split(";"):
        parsed = _parse_clause(raw_clause)
        if parsed is None:
            return _make_result(
                "unknown",
                f"Unsupported or malformed OSM opening_hours syntax: '{opening_hours}'.",
                evaluated_at,
            )
        clauses.append(parsed)

    # Build effective intervals per weekday (OSM semicolon rule: later matching rules override earlier ones)
    day_schedule: dict[int, list[tuple[int, int]]] = {d: [] for d in range(7)}
    for days, intervals, is_off in clauses:
        for d in days:
            day_schedule[d] = [] if is_off else list(intervals)

    today = local_eta.weekday()
    yesterday = (today - 1) % 7
    eta_minutes = local_eta.hour * 60 + local_eta.minute

    # 1. Check yesterday's overnight intervals crossing midnight into today
    for start_min, end_min in day_schedule[yesterday]:
        if end_min < start_min and eta_minutes < end_min:
            return _make_result(
                "reported_open",
                "ETA falls within previous day's overnight opening interval.",
                evaluated_at,
            )

    # 2. Check today's intervals (both standard and overnight start)
    today_intervals = day_schedule[today]
    if not today_intervals:
        return _make_result(
            "reported_closed",
            "ETA falls on a day with no scheduled opening hours.",
            evaluated_at,
        )

    for start_min, end_min in today_intervals:
        if end_min < start_min:
            if eta_minutes >= start_min:
                return _make_result(
                    "reported_open",
                    "ETA falls within today's overnight opening interval.",
                    evaluated_at,
                )
        else:
            if start_min <= eta_minutes < end_min:
                return _make_result(
                    "reported_open",
                    "ETA falls within today's scheduled opening interval.",
                    evaluated_at,
                )

    return _make_result(
        "reported_closed",
        "ETA falls outside today's scheduled opening intervals.",
        evaluated_at,
    )
