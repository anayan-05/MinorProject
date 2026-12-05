"""Unit tests for NCRB Crime in India 2023 extraction using synthetic .xlsx fixtures."""

from __future__ import annotations

import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import pandas as pd

from geospatial.crime import extract_ncrb_crime


def _idx_to_col(idx: int) -> str:
    res = ""
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        res = chr(65 + rem) + res
    return res


def _write_minimal_xlsx(
    path: Path,
    rows: dict[int, dict[int, object]],
    merges: list[str] | None = None,
) -> Path:
    """Write a minimal valid .xlsx workbook using only stdlib zipfile."""
    strings: list[str] = []
    str_idx: dict[str, int] = {}

    def intern(s: str) -> int:
        if s not in str_idx:
            str_idx[s] = len(strings)
            strings.append(s)
        return str_idx[s]

    row_xml_parts: list[str] = []
    for r in sorted(rows):
        cells: list[str] = []
        for c in sorted(rows[r]):
            val = rows[r][c]
            ref = f"{_idx_to_col(c)}{r}"
            if isinstance(val, (int, float)):
                cells.append(f'<c r="{ref}"><v>{val}</v></c>')
            else:
                idx = intern(str(val))
                cells.append(f'<c r="{ref}" t="s"><v>{idx}</v></c>')
        row_xml_parts.append(f'<row r="{r}">{"".join(cells)}</row>')

    merge_xml = ""
    if merges:
        tags = "".join(f'<mergeCell ref="{m}"/>' for m in merges)
        merge_xml = f'<mergeCells count="{len(merges)}">{tags}</mergeCells>'

    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<sheetData>{"".join(row_xml_parts)}</sheetData>{merge_xml}</worksheet>'
    )
    ss_items = "".join(f"<si><t>{escape(s)}</t></si>" for s in strings)
    ss_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="{len(strings)}" uniqueCount="{len(strings)}">{ss_items}</sst>'
    )

    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)
        zf.writestr("xl/sharedStrings.xml", ss_xml)
    return path


def _make_synthetic_3b1(path: Path) -> Path:
    rows = {
        1: {1: "TABLE 3B.1"},
        3: {1: "SL", 2: "City", 3: "2021", 4: "2022", 5: "2023", 6: "Actual Population (in Lakhs) (2011)+", 7: "Rate", 8: "Chargesheeting"},
        6: {1: 12, 2: "Kolkata\n(West Bengal)", 3: 100, 4: 110, 5: 120, 6: 67.9, 7: 1.8, 8: 95.0},
    }
    return _write_minimal_xlsx(path, rows)


def _make_synthetic_3b2(path: Path, total_i: int = 120) -> Path:
    rows = {
        1: {1: "TABLE 3B.2 (i)", 10: "TABLE 3B.2 (ii)"},
        2: {1: "IPC Crimes against Women", 10: "SLL Crimes against Women"},
        3: {
            1: "SL",
            2: "City",
            3: "Cruelty by Husband",
            6: "Total IPC Crimes against Women",
            9: "SL",
            10: "City",
            11: "Total SLL Crimes against Women",
            14: "Total Crime against Women (IPC+SLL)",
        },
        6: {3: "I", 4: "V", 5: "R", 6: "I", 7: "V", 8: "R", 11: "I", 12: "V", 13: "R", 14: "I", 15: "V", 16: "R"},
        7: {1: "[1]", 2: "[2]", 3: "[3]", 4: "[4]", 5: "[5]", 6: "[6]", 7: "[7]", 8: "[8]", 9: "[1]", 10: "[2]", 11: "[9]", 12: "[10]", 13: "[11]", 14: "[12]", 15: "[13]", 16: "[14]"},
        10: {1: 12, 2: "Kolkata\n(West Bengal)", 3: 90, 4: 91, 5: 1.3, 6: 90, 7: 91, 8: 1.3, 9: 12, 10: "Kolkata\n(West Bengal)", 11: 30, 12: 30, 13: 0.4, 14: total_i, 15: 121, 16: 1.8},
    }
    merges = ["A1:H1", "J1:P1", "A2:H2", "J2:P2", "C3:E3", "F3:H3", "K3:M3", "N3:P3"]
    return _write_minimal_xlsx(path, rows, merges=merges)


class TestNcrbCrimeExtraction(unittest.TestCase):
    def test_extract_3b1_and_3b2_preserves_i_v_r(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            p1 = _make_synthetic_3b1(tmp_path / "t3b1.xlsx")
            p2 = _make_synthetic_3b2(tmp_path / "t3b2.xlsx")

            t3b1 = extract_ncrb_crime.extract_table_3b1(p1)
            self.assertEqual(t3b1["cases_2021"], 100)
            self.assertEqual(t3b1["cases_2022"], 110)
            self.assertEqual(t3b1["cases_2023"], 120)

            recs = extract_ncrb_crime.extract_table_3b2(p2)
            self.assertEqual(len(recs), 4)
            by_name = {r["ncrb_category_name"]: r for r in recs}
            self.assertEqual(by_name["Total IPC Crimes against Women"]["incidences_cases_i"], 90)
            self.assertEqual(by_name["Total IPC Crimes against Women"]["female_victims_v"], 91)
            self.assertEqual(by_name["Total Crime against Women (IPC+SLL)"]["law_type"], "IPC+SLL")

    def test_consistency_mismatch_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            p1 = _make_synthetic_3b1(tmp_path / "t3b1.xlsx")
            p2 = _make_synthetic_3b2(tmp_path / "t3b2.xlsx", total_i=999)
            t3b1 = extract_ncrb_crime.extract_table_3b1(p1)
            recs = extract_ncrb_crime.extract_table_3b2(p2)
            with self.assertRaises(ValueError):
                extract_ncrb_crime.validate_consistency(t3b1, recs)


if __name__ == "__main__":
    unittest.main()
