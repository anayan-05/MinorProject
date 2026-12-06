"""Unit tests for the OSM opening_hours evaluator."""

from __future__ import annotations

import datetime as dt
import unittest
from zoneinfo import ZoneInfo

from geospatial.osm.opening_hours import KOLKATA_TZ, evaluate_opening_hours


def _ist(year: int, month: int, day: int, hour: int, minute: int = 0) -> dt.datetime:
    return dt.datetime(year, month, day, hour, minute, tzinfo=KOLKATA_TZ)


class TestOpeningHoursEvaluator(unittest.TestCase):
    def test_24_7_open(self) -> None:
        res = evaluate_opening_hours("24/7", _ist(2025, 1, 5, 3, 15))
        self.assertEqual(res["status"], "reported_open")
        self.assertEqual(res["source"], "osm_opening_hours")
        self.assertFalse(res["is_live_confirmation"])

    def test_within_and_outside_daily_intervals_and_ist_annotation(self) -> None:
        sched = "10:00 - 19:30 (IST)"
        self.assertEqual(evaluate_opening_hours(sched, _ist(2025, 1, 6, 14, 0))["status"], "reported_open")
        self.assertEqual(evaluate_opening_hours(sched, _ist(2025, 1, 6, 20, 0))["status"], "reported_closed")

    def test_boundary_times_opening_inclusive_closing_exclusive(self) -> None:
        sched = "10:00-20:00"
        self.assertEqual(evaluate_opening_hours(sched, _ist(2025, 1, 6, 10, 0))["status"], "reported_open")
        self.assertEqual(evaluate_opening_hours(sched, _ist(2025, 1, 6, 19, 59))["status"], "reported_open")
        self.assertEqual(evaluate_opening_hours(sched, _ist(2025, 1, 6, 20, 0))["status"], "reported_closed")

    def test_weekday_and_weekend_rules_and_aliases(self) -> None:
        sched = "Mo-Fr 10:00-19:00; Sa 10:00-18:00"
        # 2025-01-06 is Monday, 2025-01-11 is Saturday, 2025-01-12 is Sunday
        self.assertEqual(evaluate_opening_hours(sched, _ist(2025, 1, 6, 18, 30))["status"], "reported_open")
        self.assertEqual(evaluate_opening_hours(sched, _ist(2025, 1, 11, 18, 30))["status"], "reported_closed")
        self.assertEqual(evaluate_opening_hours(sched, _ist(2025, 1, 12, 12, 0))["status"], "reported_closed")
        self.assertEqual(evaluate_opening_hours("Mo-Fri 13:00-15:30", _ist(2025, 1, 10, 14, 0))["status"], "reported_open")

    def test_overnight_intervals_and_midnight_end(self) -> None:
        # Sunday night 09:00-01:30 crosses into Monday morning 01:00
        sched = "Mo-Sa 09:00-20:00; Su 09:00-01:30"
        self.assertEqual(evaluate_opening_hours(sched, _ist(2025, 1, 12, 23, 30))["status"], "reported_open")
        self.assertEqual(evaluate_opening_hours(sched, _ist(2025, 1, 13, 1, 0))["status"], "reported_open")
        self.assertEqual(evaluate_opening_hours(sched, _ist(2025, 1, 13, 2, 0))["status"], "reported_closed")

        # 08:00-00:00 ends at midnight
        self.assertEqual(evaluate_opening_hours("Mo-Su 08:00-00:00", _ist(2025, 1, 6, 23, 45))["status"], "reported_open")
        self.assertEqual(evaluate_opening_hours("Mo-Su 08:00-00:00", _ist(2025, 1, 7, 0, 0))["status"], "reported_closed")

    def test_wrapping_weekday_ranges(self) -> None:
        # Fr-We excludes Thursday (2025-01-09)
        sched = "Fr-We 09:00-22:00"
        self.assertEqual(evaluate_opening_hours(sched, _ist(2025, 1, 10, 12, 0))["status"], "reported_open")  # Fri
        self.assertEqual(evaluate_opening_hours(sched, _ist(2025, 1, 6, 12, 0))["status"], "reported_open")   # Mon
        self.assertEqual(evaluate_opening_hours(sched, _ist(2025, 1, 9, 12, 0))["status"], "reported_closed") # Thu

    def test_explicit_off_days(self) -> None:
        sched = "Th-Tu 07:00-23:00; We off"
        # 2025-01-08 is Wednesday
        self.assertEqual(evaluate_opening_hours(sched, _ist(2025, 1, 8, 12, 0))["status"], "reported_closed")
        self.assertEqual(evaluate_opening_hours(sched, _ist(2025, 1, 9, 12, 0))["status"], "reported_open")

    def test_multiple_time_intervals(self) -> None:
        sched = "Mo-Su 06:00-11:30, 16:30-19:30"
        self.assertEqual(evaluate_opening_hours(sched, _ist(2025, 1, 6, 9, 0))["status"], "reported_open")
        self.assertEqual(evaluate_opening_hours(sched, _ist(2025, 1, 6, 14, 0))["status"], "reported_closed")
        self.assertEqual(evaluate_opening_hours(sched, _ist(2025, 1, 6, 18, 0))["status"], "reported_open")

    def test_missing_and_malformed_and_ambiguous_schedules_return_unknown(self) -> None:
        eta = _ist(2025, 1, 6, 12, 0)
        for bad in (None, "", "   ", "by appointment", "Mo-Su 25:00-26:00", "Mo-Su 10:00-10:00", "Mo-Sa 10:00-20:00; Su 00:00-00:00"):
            res = evaluate_opening_hours(bad, eta)
            self.assertEqual(res["status"], "unknown", msg=f"Failed for {bad!r}")
            self.assertFalse(res["is_live_confirmation"])

    def test_ph_holiday_uncertainty_returns_unknown(self) -> None:
        eta = _ist(2025, 1, 26, 12, 0)
        for ph_sched in ("Mo-Su,PH 10:00-22:00", "10:00-22:00; PH open"):
            res = evaluate_opening_hours(ph_sched, eta)
            self.assertEqual(res["status"], "unknown")
            self.assertIn("PH", res["reason"])

    def test_naive_eta_rejected_and_utc_converted_to_ist(self) -> None:
        with self.assertRaises(ValueError):
            evaluate_opening_hours("24/7", dt.datetime(2025, 1, 6, 12, 0))

        # 05:00 UTC == 10:30 IST -> open for 10:00-20:00
        utc_eta = dt.datetime(2025, 1, 6, 5, 0, tzinfo=ZoneInfo("UTC"))
        res = evaluate_opening_hours("10:00-20:00", utc_eta)
        self.assertEqual(res["status"], "reported_open")
        self.assertIn("+05:30", res["evaluated_at"])


if __name__ == "__main__":
    unittest.main()
