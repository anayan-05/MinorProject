# Kolkata Crimes Against Women (NCRB Crime in India 2023)

## Overview
This directory contains **Dataset C** for the PathPilot geospatial project: official **National Crime Records Bureau (NCRB)** statistics on crimes against women for **Kolkata Metropolitan City** extracted from **Crime in India 2023**.

## Source Attribution & Provenance
- **Official Source**: National Crime Records Bureau (NCRB), Ministry of Home Affairs, Government of India
- **Report Name**: *Crime in India 2023* (Published 2025)
- **Source Tables & Files**:
  - **TABLE 3B.1**: *Crime against Women (IPC+SLL) in Metropolitan Cities - 2021-2023* (`TABLE3B12.xlsx`)
  - **TABLE 3B.2 (i) & (ii)**: *IPC & SLL Crimes against Women (Crime Head-wise & City-wise) - 2023* (`TABLE3B22.xlsx`)
- **Reporting Geography**: Kolkata Metropolitan City (`SL = 12`, `Kolkata (West Bengal)`)
- **Reporting Years**: `2021`, `2022`, `2023` (annual totals) and `2023` (crime-head breakdown)
- **Extraction Date**: `2026-12-05`

## Outputs in This Directory
- `kolkata_crimes_against_women_2021_2023.csv`: Annual registered cases (`2021`: `1,783`; `2022`: `1,890`; `2023`: `1,746`), 2011 Census population (`67.9` Lakhs), 2023 crime rate (`25.7` per Lakh), 2023 chargesheeting rate (`95.9%`), and 2023 IPC (`1,552`) vs. SLL (`194`) breakdown (`1,747` female victims).
- `kolkata_crimes_against_women_by_category_2023.csv`: All `54` crime-head and sub-head records for Kolkata in 2023 (`33` IPC, `20` SLL, plus `Total Crime against Women (IPC+SLL)`), preserving hierarchy (`category_group`, `subcategory`, `sub_subcategory`, `hierarchy_level`, `is_summary_total`) and `(I, V, R)` metrics.
- `kolkata_crime_metadata.json`: Machine-readable provenance, SHA-256 source checksums, definitions, limitations, and consistency-check results.

## Definitions
- **`I` (`incidences_cases_i`)**: Number of Incidences / Registered Cases (FIRs).
- **`V` (`female_victims_v`)**: Number of Female Victims (can exceed `I` when a single case involves multiple victims, e.g., `Human Trafficking`: `I = 2`, `V = 3`).
- **`R` (`crime_rate_per_lakh_r`)**: Crime Rate per `100,000` (`1 Lakh`) population, computed by NCRB using the 2011 Census population (`67.9` Lakhs).
- **`IPC` / `SLL`**: Indian Penal Code / Special & Local Laws.
- **`is_summary_total`**: `True` for parent/section total rows so downstream aggregations do not double-count sub-categories.

## Limitations & Appropriate Use
- **Registered Police Cases Only**: These figures represent **officially registered police cases**, not actual crime prevalence or unreported incidents.
- **City-Level Aggregation Only**: Statistics apply to **Kolkata Metropolitan City** as a whole and **must not** be converted into street-level, ward-level, or coordinate-based incident locations.
- **Population Denominator**: NCRB computes 2023 crime rates using 2011 Census actual population (`67.9` Lakhs).
- **Cross-City Comparisons**: Per NCRB notes, cities should not be compared solely on raw crime figures due to differences in reporting and registration practices.

## Reproducibility
```powershell
C:\Users\amisa\Downloads\PathPilot_GIS\.venv\Scripts\python.exe -m geospatial.crime.extract_ncrb_crime
C:\Users\amisa\Downloads\PathPilot_GIS\.venv\Scripts\python.exe -m unittest tests/geospatial/test_crime_extraction.py -v
```
