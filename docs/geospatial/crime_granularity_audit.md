# Official Crime-Data Granularity Audit (Kolkata)

## Purpose
Documents the source-by-source investigation of official Indian crime statistics for **Kolkata** to determine geographic/temporal granularity and whether any source can legitimately support road-segment-level risk scoring.

## Source-by-Source Findings

### 1. National Crime Records Bureau (NCRB) — *Verified & Extracted*
- **Official Source**: National Crime Records Bureau, Ministry of Home Affairs, Government of India (`https://ncrb.gov.in/`).
- **Data Found**: *Crime in India 2023* (published 2025), downloaded official Excel workbooks `TABLE3B12.xlsx` (*Table 3B.1: Crime against Women (IPC+SLL) in Metropolitan Cities - 2021-2023*) and `TABLE3B22.xlsx` (*Table 3B.2 (i) & (ii): Crime Head-wise & City-wise - 2023*).
- **Geographic Granularity**: **Kolkata Metropolitan City** (`SL = 12`, city-wide aggregate only; not ward-level or district-subdivision level).
- **Temporal Granularity**: Annual totals (`2021`: `1,783`; `2022`: `1,890`; `2023`: `1,746`) and annual `2023` category breakdown (`54` crime-head/sub-head rows).
- **Geocoded / Spatially Attributable?**: **No.** Aggregated to a single metropolitan city row.
- **Road-Segment Suitability**: **No.** Must remain city-level context metadata only (`spatial_granularity = "metropolitan_city"`).
- **Access / Limitations**: Publicly downloadable; represents registered police cases (FIRs), not actual prevalence, and uses 2011 Census population (`67.9` Lakhs) for crime rates.

### 2. Kolkata Police (`kolkatapolice.gov.in`) — *No Granular Open Dataset Found*
- **Official Source Checked**: `https://kolkatapolice.gov.in/` (public portal search).
- **Data Found**: Citizen services, helplines, notifications, and press releases. **No** downloadable, machine-readable, geocoded, or street-level annual crime-against-women dataset was found on the public portal.
- **Geographic / Temporal Granularity**: Not available as a structured public dataset.
- **Geocoded / Spatially Attributable?**: **No / Unverified** (police-station-level or incident-level FIR coordinates are not publicly released).
- **Road-Segment Suitability**: **No.**
- **Access Restrictions**: Incident-level/station-level crime records are not published as open data (would require formal RTI/official data-sharing approval).

### 3. West Bengal Police (`wbpolice.gov.in`) — *No Granular Open Dataset Found*
- **Official Source Checked**: `https://wbpolice.gov.in/` (public portal search).
- **Data Found**: Organizational links, helplines, women police station directories, and advisories. **No** downloadable, geocoded, or road-level crime-against-women dataset was found.
- **Geographic / Temporal Granularity**: Not available as a structured public dataset.
- **Geocoded / Spatially Attributable?**: **No / Unverified.**
- **Road-Segment Suitability**: **No.**
- **Access Restrictions**: Granular state/district crime tables are consolidated into annual NCRB *Crime in India* publications rather than published as open geocoded records.

### 4. Open Government Data Platform India (`data.gov.in`) — *No Geocoded Kolkata Street-Level Dataset Found*
- **Official Source Checked**: `https://data.gov.in/` (OGD India search for Kolkata / West Bengal crime against women).
- **Data Found**: Mirrors/archives of **NCRB** state-level and metropolitan-city-level *Crime in India* aggregate tables. **No** geocoded, ward-level, or street-level Kolkata crime dataset was found.
- **Geographic / Temporal Granularity**: State/UT and Metropolitan City annual aggregates (matching NCRB).
- **Geocoded / Spatially Attributable?**: **No.**
- **Road-Segment Suitability**: **No.**

## Epistemic Summary
| Source | Status | Geographic Granularity | Geocoded? | Road-Segment Usable? |
|---|---|---|---|---|
| **NCRB** | Verified & Extracted | Kolkata Metropolitan City | No | **No** (metadata context only) |
| **Kolkata Police** | Checked; no open dataset found | Unavailable publicly | No | **No** |
| **West Bengal Police** | Checked; no open dataset found | Unavailable publicly | No | **No** |
| **data.gov.in** | Checked; mirrors NCRB aggregates | State / City aggregates | No | **No** |
