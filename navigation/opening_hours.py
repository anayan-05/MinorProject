"""Deterministic OSM opening_hours parser evaluated at route ETA.

Strict truthfulness semantics (PathPilot Handbook Sections 4, 7, 9):
- Evaluates listed OSM schedule at a target timestamp (converted to Asia/Kolkata).
- Returns strictly one of: "reported_open", "reported_closed", "unknown".
- Missing, null, empty, or unparseable expressions ALWAYS return "unknown"
  (never "reported_closed" and never "reported_open").
- Schedule-based only; never claims live business confirmation.
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from typing import List, Literal, Optional, Sequence, Tuple
from zoneinfo import ZoneInfo

from navigation.config import KOLKATA_TIMEZONE

OpeningStatus = Literal["reported_open", "reported_closed", "unknown"]

_IST = ZoneInfo(KOLKATA_TIMEZONE)

_DAY_INDEX = {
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

_TIME_RANGE_RE = re.compile(
    r"^(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})$"
)
_DAY_TOKEN_RE = re.compile(r"^[A-Za-z]{2,9}(?:-[A-Za-z]{2,9})?$")


@dataclass(frozen=True)
class OpeningHoursEvaluation:
    """Structured result of evaluating an OSM opening_hours expression at an ETA."""

    status: OpeningStatus
    raw_opening_hours: Optional[str]
    evaluated_at_local: str
    schedule_basis: str = "osm_listed_schedule_not_live"
    reason: Optional[str] = None


def _to_local_datetime(at_time: Optional[dt.datetime]) -> dt.datetime:
    if at_time is None:
        return dt.datetime.now(_IST)
    if at_time.tzinfo is None:
        return at_time.replace(tzinfo=_IST)
    return at_time.astimezone(_IST)


def _expand_day_spec(spec: str) -> Optional[set[int]]:
    """Parse day selector like 'Mo-Sa', 'Fr-We', 'Mo,We,Fr', 'Mo-Su,PH'."""
    days: set[int] = set()
    saw_day_or_ph = False
    for part in spec.split(","):
        token = part.strip().lower()
        if not token:
            continue
        if token in {"ph", "sh"}:
            saw_day_or_ph = True
            continue
        if "-" in token:
            pieces = token.split("-", 1)
            start_d = _DAY_INDEX.get(pieces[0].strip())
            end_d = _DAY_INDEX.get(pieces[1].strip())
            if start_d is None or end_d is None:
                return None
            saw_day_or_ph = True
            cur = start_d
            while True:
                days.add(cur)
                if cur == end_d:
                    break
                cur = (cur + 1) % 7
        else:
            d = _DAY_INDEX.get(token)
            if d is None:
                return None
            saw_day_or_ph = True
            days.add(d)
    if not saw_day_or_ph:
        return None
    return days


def _parse_hhmm_minutes(hh_str: str, mm_str: str, allow_24: bool = True) -> Optional[int]:
    hh = int(hh_str)
    mm = int(mm_str)
    if mm < 0 or mm >= 60:
        return None
    if hh == 24 and mm == 0 and allow_24:
        return 1440
    if 0 <= hh < 24:
        return hh * 60 + mm
    return None


def _parse_time_ranges(expr: str) -> Optional[Tuple[bool, List[Tuple[int, int]]]]:
    """Parse comma-separated HH:MM-HH:MM spans. Returns (is_explicit_closed, intervals)."""
    cleaned = expr.strip().lower()
    if cleaned in {"off", "closed"}:
        return (True, [])
    if cleaned == "open":
        return (False, [(0, 1440)])

    intervals: List[Tuple[int, int]] = []
    for raw_part in expr.split(","):
        part = raw_part.strip()
        if not part:
            continue
        m = _TIME_RANGE_RE.match(part)
        if not m:
            return None
        start_min = _parse_hhmm_minutes(m.group(1), m.group(2), allow_24=False)
        end_min = _parse_hhmm_minutes(m.group(3), m.group(4), allow_24=True)
        if start_min is None or end_min is None:
            return None
        if start_min == 0 and end_min == 0:
            # OSM convention e.g. 'Su 00:00-00:00' means closed on that day
            return (True, [])
        if start_min > 0 and end_min == 0:
            # e.g. 'Sa 21:00-00:00' means until midnight (24:00)
            end_min = 1440
        if start_min == end_min:
            # Ambiguous e.g. '10:00-10:00'
            return None
        intervals.append((start_min, end_min))

    if not intervals:
        return None
    return (False, intervals)


def _split_rule_days_and_times(rule: str) -> Optional[Tuple[set[int], str]]:
    """Split a single OSM rule into (applicable_weekdays, time_expression)."""
    rule = rule.strip()
    if not rule:
        return None
    # Check if starts with day selector
    tokens = rule.split(None, 1)
    first = tokens[0].strip()
    # Handle 'Mo-Su,PH 10:00-20:00' vs 'Mo-Su 10:00-20:00' vs '10:00-20:00'
    day_candidate = first.rstrip(",")
    if any(ch.isalpha() for ch in day_candidate) and not day_candidate.lower().startswith(
        ("open", "off", "closed")
    ):
        days = _expand_day_spec(day_candidate)
        if days is None:
            return None
        if len(tokens) == 1:
            return None
        return (days, tokens[1].strip())
    # No day selector -> applies to all 7 days
    return ({0, 1, 2, 3, 4, 5, 6}, rule)


def _normalize_raw_expression(raw: str) -> str:
    s = raw.strip()
    # Strip trailing timezone notes like '(IST)' found in Kolkata OSM tags
    s = re.sub(r"\(\s*IST\s*\)\s*$", "", s, flags=re.IGNORECASE).strip()
    return s


def evaluate_opening_hours(
    opening_hours: Optional[str],
    at_time: Optional[dt.datetime] = None,
) -> OpeningHoursEvaluation:
    """Evaluate an OSM opening_hours string at `at_time` (defaults to now in IST)."""
    local_dt = _to_local_datetime(at_time)
    local_iso = local_dt.isoformat()

    if opening_hours is None or not isinstance(opening_hours, str):
        return OpeningHoursEvaluation(
            status="unknown",
            raw_opening_hours=None,
            evaluated_at_local=local_iso,
            reason="missing_opening_hours",
        )

    cleaned = _normalize_raw_expression(opening_hours)
    if not cleaned:
        return OpeningHoursEvaluation(
            status="unknown",
            raw_opening_hours=opening_hours,
            evaluated_at_local=local_iso,
            reason="empty_opening_hours",
        )

    if cleaned.lower() in {"24/7", "24x7", "mo-su 00:00-24:00", "00:00-24:00"}:
        return OpeningHoursEvaluation(
            status="reported_open",
            raw_opening_hours=opening_hours,
            evaluated_at_local=local_iso,
            reason="listed_24_7",
        )

    # Parse semicolon-separated rules
    parsed_rules: List[Tuple[set[int], bool, List[Tuple[int, int]]]] = []
    saw_any_day_rule = False
    for raw_rule in cleaned.split(";"):
        rule = raw_rule.strip()
        if not rule:
            continue
        # Ignore standalone public-holiday modifier like 'PH open' when paired with main schedule
        if rule.lower() in {"ph open", "ph off"}:
            continue
        split = _split_rule_days_and_times(rule)
        if split is None:
            return OpeningHoursEvaluation(
                status="unknown",
                raw_opening_hours=opening_hours,
                evaluated_at_local=local_iso,
                reason="unparseable_rule",
            )
        days, time_expr = split
        parsed_times = _parse_time_ranges(time_expr)
        if parsed_times is None:
            return OpeningHoursEvaluation(
                status="unknown",
                raw_opening_hours=opening_hours,
                evaluated_at_local=local_iso,
                reason="unparseable_time_range",
            )
        is_closed, intervals = parsed_times
        if days:
            saw_any_day_rule = True
        parsed_rules.append((days, is_closed, intervals))

    if not parsed_rules or not saw_any_day_rule:
        return OpeningHoursEvaluation(
            status="unknown",
            raw_opening_hours=opening_hours,
            evaluated_at_local=local_iso,
            reason="no_applicable_schedule_rules",
        )

    weekday = local_dt.weekday()  # 0=Mo .. 6=Su
    prev_weekday = (weekday - 1) % 7
    minute_of_day = local_dt.hour * 60 + local_dt.minute

    def _intervals_for_day(target_day: int) -> Optional[List[Tuple[int, int]]]:
        """Resolve effective intervals for `target_day` (later specific/all rules override)."""
        matched = False
        effective: List[Tuple[int, int]] = []
        # Check rules in order; explicit 'off' or day-specific rule overrides prior broad rule
        for days, is_closed, intervals in parsed_rules:
            if target_day in days:
                matched = True
                if is_closed:
                    effective = []
                else:
                    # If this rule has narrower day set than Mo-Su or follows Mo-Su as override, replace;
                    # if previous rules were disjoint days, replace is also safe.
                    effective = list(intervals)
        return effective if matched else None

    today_intervals = _intervals_for_day(weekday)
    prev_intervals = _intervals_for_day(prev_weekday)

    # Check today's intervals: [start, end) for normal spans, [start, 1440) for overnight spans
    if today_intervals:
        for start_m, end_m in today_intervals:
            if end_m > start_m:
                if start_m <= minute_of_day < end_m:
                    return OpeningHoursEvaluation(
                        status="reported_open",
                        raw_opening_hours=opening_hours,
                        evaluated_at_local=local_iso,
                        reason="within_listed_hours",
                    )
            else:
                # Overnight span e.g. 09:00-01:30 or 12:00-01:00
                if minute_of_day >= start_m:
                    return OpeningHoursEvaluation(
                        status="reported_open",
                        raw_opening_hours=opening_hours,
                        evaluated_at_local=local_iso,
                        reason="within_listed_overnight_hours",
                    )

    # Check yesterday's overnight spill into today [0, end_m)
    if prev_intervals:
        for start_m, end_m in prev_intervals:
            if end_m < start_m and 0 <= minute_of_day < end_m:
                return OpeningHoursEvaluation(
                    status="reported_open",
                    raw_opening_hours=opening_hours,
                    evaluated_at_local=local_iso,
                    reason="within_previous_day_overnight_hours",
                )

    return OpeningHoursEvaluation(
        status="reported_closed",
        raw_opening_hours=opening_hours,
        evaluated_at_local=local_iso,
        reason="outside_listed_hours",
    )
