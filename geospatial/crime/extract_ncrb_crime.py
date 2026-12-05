"""Extract official NCRB Crime in India 2023 (Tables 3B.1 & 3B.2) statistics for Kolkata."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TABLE_3B1_PATH = Path(r"C:\Users\amisa\Downloads\TABLE3B12.xlsx")
DEFAULT_TABLE_3B2_PATH = Path(r"C:\Users\amisa\Downloads\TABLE3B22.xlsx")
DEFAULT_OUTPUT_DIR = REPO_ROOT / "data" / "geospatial" / "crime"

TARGET_CITY_KEYWORD = "Kolkata"
REPORT_NAME = "Crime in India 2023"
PUBLISHER = "National Crime Records Bureau (NCRB), Ministry of Home Affairs, Government of India"
REPORTING_GEOGRAPHY = "Kolkata Metropolitan City (Kolkata, West Bengal)"
MAIN_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"


def _col_to_idx(col: str) -> int:
    num = 0
    for ch in col:
        num = num * 26 + (ord(ch) - 64)
    return num


def _parse_cell_ref(ref: str) -> tuple[int, int]:
    match = re.match(r"^([A-Z]+)(\d+)$", ref)
    if not match:
        raise ValueError(f"Invalid Excel cell reference: {ref}")
    return int(match.group(2)), _col_to_idx(match.group(1))


def _clean_text(val: Any) -> str:
    if val is None:
        return ""
    return re.sub(r"\s+", " ", str(val).replace("\n", " ")).strip()


def _parse_number(val: Any) -> int | float | None:
    if val is None:
        return None
    text = str(val).strip()
    if not text:
        return None
    num = float(text)
    if num.is_integer():
        return int(num)
    return round(num, 4)


def file_sha256(path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def read_xlsx_sheet_with_merges(
    xlsx_path: Path,
) -> tuple[dict[int, dict[int, str]], list[tuple[int, int, int, int]]]:
    """Read sheet1 cell values and merged cell ranges from an .xlsx file without modifying it."""
    if not xlsx_path.is_file():
        raise FileNotFoundError(f"NCRB source file not found: {xlsx_path}")

    with zipfile.ZipFile(xlsx_path, "r") as zf:
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in ss_root.findall(f"{{{MAIN_NS}}}si"):
                text = "".join(t.text or "" for t in si.iter(f"{{{MAIN_NS}}}t"))
                shared_strings.append(text)

        sheet_root = ET.fromstring(zf.read("xl/worksheets/sheet1.xml"))
        rows: dict[int, dict[int, str]] = {}
        for row_el in sheet_root.findall(f".//{{{MAIN_NS}}}row"):
            r_idx = int(row_el.attrib["r"])
            row_vals: dict[int, str] = {}
            for cell in row_el.findall(f"{{{MAIN_NS}}}c"):
                ref = cell.attrib.get("r", "")
                _, c_idx = _parse_cell_ref(ref)
                cell_type = cell.attrib.get("t")
                v_el = cell.find(f"{{{MAIN_NS}}}v")
                if v_el is None or v_el.text is None:
                    continue
                raw = v_el.text
                if cell_type == "s":
                    raw = shared_strings[int(raw)]
                row_vals[c_idx] = raw
            rows[r_idx] = row_vals

        merges: list[tuple[int, int, int, int]] = []
        for mc in sheet_root.findall(f".//{{{MAIN_NS}}}mergeCell"):
            ref = mc.attrib["ref"]
            start_ref, end_ref = ref.split(":")
            r1, c1 = _parse_cell_ref(start_ref)
            r2, c2 = _parse_cell_ref(end_ref)
            merges.append((r1, c1, r2, c2))

    return rows, merges


def _expand_header_grid(
    rows: dict[int, dict[int, str]],
    merges: list[tuple[int, int, int, int]],
    header_rows: tuple[int, ...],
) -> dict[tuple[int, int], str]:
    """Build a (row, col) -> cleaned text lookup that propagates merged header spans."""
    grid: dict[tuple[int, int], str] = {}
    for r in header_rows:
        for c, val in rows.get(r, {}).items():
            grid[(r, c)] = _clean_text(val)

    for r1, c1, r2, c2 in merges:
        if any(r1 <= r <= r2 for r in header_rows):
            val = _clean_text(rows.get(r1, {}).get(c1, ""))
            if val:
                for r in range(r1, r2 + 1):
                    if r in header_rows:
                        for c in range(c1, c2 + 1):
                            grid[(r, c)] = val
    return grid


def extract_table_3b1(
    xlsx_path: Path, city_keyword: str = TARGET_CITY_KEYWORD
) -> dict[str, Any]:
    """Extract Kolkata's 2021-2023 annual totals and rates from NCRB Table 3B.1."""
    rows, _ = read_xlsx_sheet_with_merges(xlsx_path)

    target_row: dict[int, str] | None = None
    for r_idx in sorted(rows):
        city_val = _clean_text(rows[r_idx].get(2, ""))
        if city_keyword.lower() in city_val.lower():
            target_row = rows[r_idx]
            break

    if target_row is None:
        raise ValueError(f"City '{city_keyword}' not found in Table 3B.1: {xlsx_path}")

    return {
        "sl": int(_parse_number(target_row[1])),
        "city": _clean_text(target_row[2]),
        "cases_2021": int(_parse_number(target_row[3])),
        "cases_2022": int(_parse_number(target_row[4])),
        "cases_2023": int(_parse_number(target_row[5])),
        "actual_population_lakhs_2011": float(_parse_number(target_row[6])),
        "crime_rate_2023": float(_parse_number(target_row[7])),
        "chargesheeting_rate_2023": float(_parse_number(target_row[8])),
    }


def extract_table_3b2(
    xlsx_path: Path, city_keyword: str = TARGET_CITY_KEYWORD
) -> list[dict[str, Any]]:
    """Extract all 54 crime-head/sub-head (I, V, R) records for Kolkata from NCRB Table 3B.2."""
    rows, merges = read_xlsx_sheet_with_merges(xlsx_path)
    header_grid = _expand_header_grid(rows, merges, header_rows=(1, 2, 3, 4, 5, 6, 7))

    target_row: dict[int, str] | None = None
    for r_idx in sorted(rows):
        city_val = _clean_text(rows[r_idx].get(2, ""))
        if city_keyword.lower() in city_val.lower():
            target_row = rows[r_idx]
            break

    if target_row is None:
        raise ValueError(f"City '{city_keyword}' not found in Table 3B.2: {xlsx_path}")

    max_col = max(rows[7].keys())
    records: list[dict[str, Any]] = []
    col = 1
    while col <= max_col - 2:
        if (
            header_grid.get((6, col)) == "I"
            and header_grid.get((6, col + 1)) == "V"
            and header_grid.get((6, col + 2)) == "R"
        ):
            table_part = header_grid.get((1, col), "")
            r2_title = header_grid.get((2, col), "")
            h3 = header_grid.get((3, col), "")
            h4 = header_grid.get((4, col), "")
            h5 = header_grid.get((5, col), "")

            # Deduplicate identical vertically merged levels
            levels: list[str] = []
            for h in (h3, h4, h5):
                if h and h not in levels:
                    levels.append(h)

            if not levels:
                raise ValueError(f"Missing category header at column {col}")

            leaf_name = levels[-1]
            category_group = levels[0]
            subcategory = levels[1] if len(levels) >= 2 else ""
            sub_subcategory = levels[2] if len(levels) >= 3 else ""

            if "Total Crime against Women (IPC+SLL)" in leaf_name:
                law_type = "IPC+SLL"
            elif "TABLE 3B.2 (i)" in table_part or "IPC Crimes" in r2_title:
                law_type = "IPC"
            else:
                law_type = "SLL"

            is_summary_total = "(Total)" in leaf_name or leaf_name.startswith("Total ")
            if leaf_name in (
                "Total IPC Crimes against Women",
                "Total SLL Crimes against Women",
                "Total Crime against Women (IPC+SLL)",
            ):
                hierarchy_level = "section_total"
            elif len(levels) == 1:
                hierarchy_level = "major_head"
            elif len(levels) == 2:
                hierarchy_level = "sub_head"
            else:
                hierarchy_level = "sub_sub_head"

            col_num = header_grid.get((7, col), "").strip("[]")
            inc = int(_parse_number(target_row.get(col)))
            vic = int(_parse_number(target_row.get(col + 1)))
            rate = float(_parse_number(target_row.get(col + 2)))

            records.append(
                {
                    "ncrb_col_index": int(col_num) if col_num.isdigit() else col_num,
                    "table_part": table_part,
                    "law_type": law_type,
                    "category_group": category_group,
                    "subcategory": subcategory,
                    "sub_subcategory": sub_subcategory,
                    "ncrb_category_name": leaf_name,
                    "hierarchy_level": hierarchy_level,
                    "is_summary_total": is_summary_total,
                    "incidences_cases_i": inc,
                    "female_victims_v": vic,
                    "crime_rate_per_lakh_r": rate,
                }
            )
            col += 3
        else:
            col += 1

    return records


def validate_consistency(
    t3b1: dict[str, Any], records_3b2: list[dict[str, Any]]
) -> dict[str, Any]:
    """Verify internal consistency between Table 3B.1 and Table 3B.2 and sub-category rollups."""
    by_name = {rec["ncrb_category_name"]: rec for rec in records_3b2}

    total_ipc = by_name["Total IPC Crimes against Women"]
    total_sll = by_name["Total SLL Crimes against Women"]
    total_all = by_name["Total Crime against Women (IPC+SLL)"]

    if t3b1["cases_2023"] != total_all["incidences_cases_i"]:
        raise ValueError(
            f"2023 total mismatch: Table 3B.1={t3b1['cases_2023']} vs "
            f"Table 3B.2={total_all['incidences_cases_i']}"
        )
    if t3b1["crime_rate_2023"] != total_all["crime_rate_per_lakh_r"]:
        raise ValueError(
            f"2023 rate mismatch: Table 3B.1={t3b1['crime_rate_2023']} vs "
            f"Table 3B.2={total_all['crime_rate_per_lakh_r']}"
        )
    if total_ipc["incidences_cases_i"] + total_sll["incidences_cases_i"] != total_all["incidences_cases_i"]:
        raise ValueError("IPC + SLL incidences do not sum to Total Crime against Women.")
    if total_ipc["female_victims_v"] + total_sll["female_victims_v"] != total_all["female_victims_v"]:
        raise ValueError("IPC + SLL female victims do not sum to Total Crime against Women.")

    # Verify multi-part parent totals equal sum of their direct children
    rollup_checks = [
        (
            "Kidnapping & Abduction of Women (Total)",
            [
                "Kidnapping and Abduction (Sec. 363 IPC)",
                "Kidnapping and Abduction in order to Murder (Sec.364 IPC)",
                "Kidnapping for Ransom (Sec. 364A IPC)",
                "K&A of Women to compel her for marriage (Total)",
                "Procuration of Minor Girls (Sec. 366A IPC)",
                "Importation of Girls from Foreign Country (Sec. 366B IPC)",
                "Kidnapping and Abduction of Women – Others (Sec.363A, 365, 367, 368, 369 IPC)",
            ],
        ),
        (
            "K&A of Women to compel her for marriage (Total)",
            ["a) Women (Above 18 yrs)", "b) Girls (Below 18 yrs)"],
        ),
        (
            "Immoral Traffic (Prevention) Act, 1956 (Total)",
            [
                "A) Procuring, inducing Children for the sake of prostitution (Section 5)",
                "B) Detaining a person in premises where prostitution is carried on (Sec. 6)",
                "C) Prostitution in or in the vicinity of public places(Section 7)",
                "D) Seducing or soliciting for purpose of prostitution (Section 8)",
                "E) Other Sections under ITP Act",
            ],
        ),
        (
            "Protection of Children from Sexual Offences Act (Girl Child Victims only) (Total)",
            [
                "A) Child Rape (Sec. 4 & 6 of POCSO Act) / Sec. 376 IPC)",
                "B) Sexual Assault of Children (Sec.8 & 10 of POCSO Act) / Sec.354 IPC)",
                "C) Sexual Harassment (Sec. 12 of POCSO Act) / Sec. 509 IPC)",
                "D) Use of Child for Pornography/ Storing Child Pornography Material (Sec.14 & 15 of POCSO Act)",
                "E) POCSO Act (Sections 17 to 22) / Other offences of POCSO Act",
                "F) POCSO Act r/w Section 377 IPC / Unnatural Offences",
            ],
        ),
    ]
    for parent_name, child_names in rollup_checks:
        parent = by_name[parent_name]
        sum_i = sum(by_name[c]["incidences_cases_i"] for c in child_names)
        sum_v = sum(by_name[c]["female_victims_v"] for c in child_names)
        if sum_i != parent["incidences_cases_i"] or sum_v != parent["female_victims_v"]:
            raise ValueError(f"Rollup mismatch for {parent_name}: {sum_i}/{sum_v} vs {parent}")

    return {
        "table_3b1_2023_matches_table_3b2_total_incidences": True,
        "table_3b1_2023_rate_matches_table_3b2_total_rate": True,
        "ipc_plus_sll_matches_total_incidences": True,
        "ipc_plus_sll_matches_total_victims": True,
        "subcategory_rollups_verified": len(rollup_checks),
        "total_categories_extracted": len(records_3b2),
    }


def run_extraction(
    table_3b1_path: Path = DEFAULT_TABLE_3B1_PATH,
    table_3b2_path: Path = DEFAULT_TABLE_3B2_PATH,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
) -> dict[str, Any]:
    """Run full extraction, consistency validation, and write Dataset C CSV/JSON/README."""
    t3b1 = extract_table_3b1(table_3b1_path)
    records_3b2 = extract_table_3b2(table_3b2_path)
    checks = validate_consistency(t3b1, records_3b2)

    by_name = {rec["ncrb_category_name"]: rec for rec in records_3b2}
    total_ipc = by_name["Total IPC Crimes against Women"]
    total_sll = by_name["Total SLL Crimes against Women"]
    total_all = by_name["Total Crime against Women (IPC+SLL)"]

    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Annual 2021-2023 CSV
    annual_rows = [
        {
            "year": 2021,
            "city": t3b1["city"],
            "registered_cases_i": t3b1["cases_2021"],
            "female_victims_v": None,
            "ipc_cases_i": None,
            "sll_cases_i": None,
            "actual_population_lakhs_2011": t3b1["actual_population_lakhs_2011"],
            "crime_rate_per_lakh_r": None,
            "chargesheeting_rate_pct": None,
            "source_table": "TABLE 3B.1",
        },
        {
            "year": 2022,
            "city": t3b1["city"],
            "registered_cases_i": t3b1["cases_2022"],
            "female_victims_v": None,
            "ipc_cases_i": None,
            "sll_cases_i": None,
            "actual_population_lakhs_2011": t3b1["actual_population_lakhs_2011"],
            "crime_rate_per_lakh_r": None,
            "chargesheeting_rate_pct": None,
            "source_table": "TABLE 3B.1",
        },
        {
            "year": 2023,
            "city": t3b1["city"],
            "registered_cases_i": t3b1["cases_2023"],
            "female_victims_v": total_all["female_victims_v"],
            "ipc_cases_i": total_ipc["incidences_cases_i"],
            "sll_cases_i": total_sll["incidences_cases_i"],
            "actual_population_lakhs_2011": t3b1["actual_population_lakhs_2011"],
            "crime_rate_per_lakh_r": t3b1["crime_rate_2023"],
            "chargesheeting_rate_pct": t3b1["chargesheeting_rate_2023"],
            "source_table": "TABLE 3B.1 & TABLE 3B.2",
        },
    ]
    annual_csv_path = output_dir / "kolkata_crimes_against_women_2021_2023.csv"
    annual_df = pd.DataFrame(annual_rows)
    for int_col in ("registered_cases_i", "female_victims_v", "ipc_cases_i", "sll_cases_i"):
        annual_df[int_col] = annual_df[int_col].astype("Int64")
    annual_df.to_csv(annual_csv_path, index=False)

    # 2. Category breakdown 2023 CSV
    category_csv_path = output_dir / "kolkata_crimes_against_women_by_category_2023.csv"
    pd.DataFrame(records_3b2).to_csv(category_csv_path, index=False)

    # 3. Metadata JSON
    extraction_utc = dt.datetime.now(dt.timezone.utc).isoformat()
    metadata = {
        "dataset": "PathPilot Dataset C - Kolkata Crimes Against Women (2021-2023)",
        "official_source": PUBLISHER,
        "report_name": REPORT_NAME,
        "publication_year": 2025,
        "reporting_geography": REPORTING_GEOGRAPHY,
        "reporting_years": [2021, 2022, 2023],
        "extraction_date_utc": extraction_utc,
        "source_tables": [
            {
                "table_number": "TABLE 3B.1",
                "title": "Crime against Women (IPC+SLL) in Metropolitan Cities - 2021-2023",
                "source_filename": table_3b1_path.name,
                "sha256": file_sha256(table_3b1_path),
                "kolkata_sl": t3b1["sl"],
            },
            {
                "table_number": "TABLE 3B.2 (i) & (ii)",
                "title": "IPC & SLL Crimes against Women (Crime Head-wise & City-wise) - 2023",
                "source_filename": table_3b2_path.name,
                "sha256": file_sha256(table_3b2_path),
                "kolkata_sl": t3b1["sl"],
            },
        ],
        "definitions": {
            "I": "Number of Incidences / Registered Cases",
            "V": "Number of Female Victims",
            "R": "Crime Rate per Lakh (100,000) Population based on 2011 Census Actual Population (67.9 Lakhs for Kolkata)",
            "chargesheeting_rate": "Percentage of cases chargesheeted out of cases disposed of by police (2023: 95.9%)",
            "IPC": "Indian Penal Code",
            "SLL": "Special & Local Laws",
            "is_summary_total": "True for subtotal/total rows (e.g., Kidnapping & Abduction Total, POCSO Total, Total IPC, Total SLL, Total IPC+SLL) to prevent double counting.",
        },
        "limitations": [
            "Figures represent officially registered police cases (FIRs), not actual crime prevalence or unreported incidents.",
            "Statistics are aggregated at the Kolkata Metropolitan City level and do not represent street-level, ward-level, or coordinate-based incident locations.",
            "Crime rates (R) are computed by NCRB using 2011 Census population (67.9 Lakhs) rather than 2023 projected population.",
            "Per NCRB footnotes, States/UTs/Cities should not be compared purely on raw registered crime figures due to differences in reporting behavior and registration practices.",
        ],
        "consistency_checks": checks,
        "outputs": {
            "annual_csv": annual_csv_path.name,
            "category_csv": category_csv_path.name,
        },
    }
    metadata_path = output_dir / "kolkata_crime_metadata.json"
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    return {
        "annual_csv": annual_csv_path,
        "category_csv": category_csv_path,
        "metadata_json": metadata_path,
        "checks": checks,
        "t3b1": t3b1,
        "records_3b2": records_3b2,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Extract NCRB 2023 crime statistics for Kolkata.")
    parser.add_argument("--table-3b1", type=Path, default=DEFAULT_TABLE_3B1_PATH)
    parser.add_argument("--table-3b2", type=Path, default=DEFAULT_TABLE_3B2_PATH)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args(argv)

    res = run_extraction(
        table_3b1_path=args.table_3b1,
        table_3b2_path=args.table_3b2,
        output_dir=args.output_dir,
    )
    print(f"Wrote annual CSV   : {res['annual_csv']}")
    print(f"Wrote category CSV : {res['category_csv']}")
    print(f"Wrote metadata JSON: {res['metadata_json']}")
    print(f"Consistency checks : {json.dumps(res['checks'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
